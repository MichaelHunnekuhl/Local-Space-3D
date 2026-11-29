"""Real-time video recording of the entire GUI window to MP4 (wall-clock synchronized CFR encoder)."""

from __future__ import annotations

import os
import queue
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, Union
import numpy as np
from PIL import Image
from PySide6.QtGui import QImage

from .i18n import tr


@dataclass(frozen=True)
class _RawFramePacket:
    """Immutable snapshot of raw QImage bytes taken on the GUI thread for off-thread encoding."""

    timestamp_sec: float
    raw_bytes: bytes
    width: int
    height: int
    bytes_per_line: int
    pixel_layout: str  # "bgra32" or "rgb888"


@dataclass(frozen=True)
class _CompositedFramePacket:
    """Async OpenGL PBO 3D viewport + 2D HUD overlay + cached Qt chrome for off-thread compositing."""

    timestamp_sec: float
    win_w: int
    win_h: int
    gl_raw_bottom_up: bytes
    gl_w: int
    gl_h: int
    gl_x: int
    gl_y: int
    overlay_snap: Optional[Tuple[bytes, int, int, int]]
    chrome_packet: Optional[_RawFramePacket]


_AnyPacket = Union[_RawFramePacket, _CompositedFramePacket]


def detect_video_backend() -> Tuple[Optional[str], str]:
    """Check available MP4 video backends (imageio-ffmpeg direct pipe preferred, OpenCV fallback)."""
    try:
        import imageio_ffmpeg  # noqa: F401
        return "imageio", "MP4 (H.264 via ffmpeg)"
    except Exception:
        pass
    try:
        import cv2  # noqa: F401
        return "opencv", "MP4 (MPEG-4 via OpenCV)"
    except Exception:
        pass
    return None, tr("rec_no_backend")


def _snapshot_qimage(qimg: QImage, timestamp_sec: float) -> _RawFramePacket:
    """Copy raw pixel bytes quickly on the GUI thread, deferring conversion & resize to the worker."""
    fmt = qimg.format()
    if fmt in (QImage.Format.Format_RGB32, QImage.Format.Format_ARGB32, QImage.Format.Format_ARGB32_Premultiplied):
        w = qimg.width()
        h = qimg.height()
        bpl = qimg.bytesPerLine()
        raw = bytes(memoryview(qimg.constBits())[: h * bpl])
        return _RawFramePacket(
            timestamp_sec=timestamp_sec,
            raw_bytes=raw,
            width=w,
            height=h,
            bytes_per_line=bpl,
            pixel_layout="bgra32",
        )

    rgb = qimg if fmt == QImage.Format.Format_RGB888 else qimg.convertToFormat(QImage.Format.Format_RGB888)
    w = rgb.width()
    h = rgb.height()
    bpl = rgb.bytesPerLine()
    raw = bytes(memoryview(rgb.constBits())[: h * bpl])
    return _RawFramePacket(
        timestamp_sec=timestamp_sec,
        raw_bytes=raw,
        width=w,
        height=h,
        bytes_per_line=bpl,
        pixel_layout="rgb888",
    )


def _decode_packet_to_rgb(packet: _RawFramePacket, target_size: Tuple[int, int]) -> np.ndarray:
    w, h, bpl = packet.width, packet.height, packet.bytes_per_line
    buf = np.frombuffer(packet.raw_bytes, dtype=np.uint8, count=h * bpl).reshape((h, bpl))
    if packet.pixel_layout == "bgra32":
        bgra = buf[:, : w * 4].reshape((h, w, 4))
        arr = np.ascontiguousarray(bgra[:, :, 2::-1])
    else:
        arr = np.ascontiguousarray(buf[:, : w * 3].reshape((h, w, 3)))

    tw, th = target_size
    if w != tw or h != th:
        pil = Image.fromarray(arr, mode="RGB").resize((tw, th), Image.Resampling.BILINEAR)
        arr = np.asarray(pil, dtype=np.uint8)
    return arr


def _encode_packet_to_bgr0(
    packet: _RawFramePacket, target_size: Tuple[int, int]
) -> Union[bytes, np.ndarray]:
    tw, th = target_size
    w, h, bpl = packet.width, packet.height, packet.bytes_per_line

    if packet.pixel_layout == "bgra32":
        if w == tw and h == th and bpl == tw * 4:
            return packet.raw_bytes

        buf = np.frombuffer(packet.raw_bytes, dtype=np.uint8, count=h * bpl).reshape((h, bpl))
        if w >= tw and h >= th and (w - tw) <= 1 and (h - th) <= 1:
            return np.ascontiguousarray(buf[:th, : tw * 4])

        tight = np.ascontiguousarray(buf[:, : w * 4])
        pil = Image.frombuffer("RGBX", (w, h), tight, "raw", "RGBX", 0, 1)
        pil_res = pil.resize((tw, th), Image.Resampling.BILINEAR)
        return pil_res.tobytes("raw", "RGBX", 0, 1)

    rgb = _decode_packet_to_rgb(packet, target_size)
    bgr0 = np.empty((th, tw, 4), dtype=np.uint8)
    bgr0[:, :, 0] = rgb[:, :, 2]
    bgr0[:, :, 1] = rgb[:, :, 1]
    bgr0[:, :, 2] = rgb[:, :, 0]
    bgr0[:, :, 3] = 255
    return bgr0


def _blit_chrome_onto_canvas(canvas: np.ndarray, chrome: _RawFramePacket) -> None:
    th, tw = canvas.shape[0], canvas.shape[1]
    cw, ch, bpl = chrome.width, chrome.height, chrome.bytes_per_line
    buf = np.frombuffer(chrome.raw_bytes, dtype=np.uint8, count=ch * bpl).reshape((ch, bpl))
    if chrome.pixel_layout == "bgra32":
        src = buf[:, : cw * 4].reshape((ch, cw, 4))
        copy_h = min(th, ch)
        copy_w = min(tw, cw)
        canvas[:copy_h, :copy_w] = src[:copy_h, :copy_w]
    else:
        src = buf[:, : cw * 3].reshape((ch, cw, 3))
        copy_h = min(th, ch)
        copy_w = min(tw, cw)
        canvas[:copy_h, :copy_w, 0] = src[:copy_h, :copy_w, 2]
        canvas[:copy_h, :copy_w, 1] = src[:copy_h, :copy_w, 1]
        canvas[:copy_h, :copy_w, 2] = src[:copy_h, :copy_w, 0]
        canvas[:copy_h, :copy_w, 3] = 255


def _blend_premul_overlay(
    dst_region: np.ndarray,
    overlay_snap: Tuple[bytes, int, int, int],
) -> None:
    ov_raw, ov_w, ov_h, ov_bpl = overlay_snap
    oh = min(dst_region.shape[0], ov_h)
    ow = min(dst_region.shape[1], ov_w)
    if oh <= 0 or ow <= 0:
        return

    ov_buf = np.frombuffer(ov_raw, dtype=np.uint8, count=ov_h * ov_bpl).reshape((ov_h, ov_bpl))
    ov = ov_buf[:oh, : ow * 4].reshape((oh, ow, 4))
    alpha = ov[:, :, 3]

    nz_rows = np.flatnonzero(alpha.any(axis=1))
    if nz_rows.size == 0:
        return

    ov_rows = ov[nz_rows]
    dst_rows = dst_region[nz_rows, :ow]
    mask = ov_rows[:, :, 3] > 0
    ov_m = ov_rows[mask].astype(np.uint16)
    dst_m = dst_rows[mask].astype(np.uint16)
    inv_a = 255 - ov_m[:, 3:4]
    out_m = ov_m[:, :3] + ((dst_m[:, :3] * inv_a + 127) >> 8)
    dst_rows[mask, :3] = np.minimum(out_m, 255).astype(np.uint8)
    dst_region[nz_rows, :ow] = dst_rows


class _FrameCompositor:
    """Stateful background-thread compositor assembling PBO GL + HUD + cached chrome at native resolution."""

    def __init__(self, target_size: Tuple[int, int]) -> None:
        self.tw, self.th = target_size
        self._canvas = np.zeros((self.th, self.tw, 4), dtype=np.uint8)
        self._canvas[:, :, 0] = 26
        self._canvas[:, :, 1] = 15
        self._canvas[:, :, 2] = 10
        self._canvas[:, :, 3] = 255
        self._last_chrome_id: int = -1

    def to_bgr0(self, packet: _AnyPacket) -> Union[bytes, np.ndarray]:
        if isinstance(packet, _RawFramePacket):
            self._last_chrome_id = -1
            return _encode_packet_to_bgr0(packet, (self.tw, self.th))

        same_size = abs(packet.win_w - self.tw) <= 1 and abs(packet.win_h - self.th) <= 1
        if same_size:
            canvas = self._canvas
            if packet.chrome_packet is not None:
                cid = id(packet.chrome_packet)
                if cid != self._last_chrome_id:
                    _blit_chrome_onto_canvas(canvas, packet.chrome_packet)
                    self._last_chrome_id = cid
        else:
            canvas = np.zeros((max(2, packet.win_h), max(2, packet.win_w), 4), dtype=np.uint8)
            canvas[:, :, 0] = 26
            canvas[:, :, 1] = 15
            canvas[:, :, 2] = 10
            canvas[:, :, 3] = 255
            if packet.chrome_packet is not None:
                _blit_chrome_onto_canvas(canvas, packet.chrome_packet)
            self._last_chrome_id = -1

        gw, gh = packet.gl_w, packet.gl_h
        gx, gy = max(0, packet.gl_x), max(0, packet.gl_y)
        ch = min(gh, canvas.shape[0] - gy)
        cw = min(gw, canvas.shape[1] - gx)
        if cw > 0 and ch > 0:
            gl_arr = np.frombuffer(packet.gl_raw_bottom_up, dtype=np.uint8, count=gh * gw * 4).reshape(
                (gh, gw, 4)
            )
            dst_view = canvas[gy : gy + ch, gx : gx + cw]
            dst_view[:] = gl_arr[::-1][:ch, :cw]
            if packet.overlay_snap is not None:
                _blend_premul_overlay(dst_view, packet.overlay_snap)

        if same_size:
            return canvas

        pil = Image.frombuffer("RGBX", (canvas.shape[1], canvas.shape[0]), canvas, "raw", "RGBX", 0, 1)
        pil_res = pil.resize((self.tw, self.th), Image.Resampling.BILINEAR)
        return pil_res.tobytes("raw", "RGBX", 0, 1)


class GuiVideoRecorder:
    """Asynchronously captures PySide6 GUI frames and encodes them into an MP4 video at native resolution."""

    MODE_REALTIME: str = "realtime"
    MODE_SMOOTH_ACCEL: str = "smooth_25fps"

    def __init__(self, temp_dir: Path, fps: int = 25) -> None:
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.fps = max(10, min(60, int(fps)))

        self._recording: bool = False
        self._mode: str = self.MODE_REALTIME
        self._backend: Optional[str] = None
        self._temp_path: Optional[Path] = None
        self._target_size: Optional[Tuple[int, int]] = None

        self._queue: queue.Queue[Tuple[float, Optional[_AnyPacket]]] = queue.Queue(maxsize=48)
        self._thread: Optional[threading.Thread] = None
        self._error: Optional[str] = None

        self._start_time: float = 0.0
        self._stop_elapsed: float = 0.0
        self._frames_captured: int = 0
        self._frames_written: int = 0
        self._frames_dropped: int = 0

    @property
    def is_recording(self) -> bool:
        return self._recording

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def elapsed_seconds(self) -> float:
        if self._recording:
            return max(0.0, time.monotonic() - self._start_time)
        return self._stop_elapsed

    @property
    def frames_captured(self) -> int:
        return self._frames_captured

    @property
    def frames_written(self) -> int:
        return self._frames_written

    @property
    def frames_dropped(self) -> int:
        return self._frames_dropped

    @property
    def duration_seconds(self) -> float:
        return self._frames_written / float(self.fps) if self.fps > 0 else 0.0

    @property
    def last_error(self) -> Optional[str]:
        return self._error

    def start(
        self,
        initial_width: int,
        initial_height: int,
        mode: str = MODE_REALTIME,
    ) -> Tuple[bool, str]:
        if self._recording:
            return False, tr("rec_already")

        backend, desc = detect_video_backend()
        if backend is None:
            return False, tr("rec_need_pkg")

        even_w = max(2, initial_width - (initial_width % 2))
        even_h = max(2, initial_height - (initial_height % 2))

        self._mode = mode if mode in (self.MODE_REALTIME, self.MODE_SMOOTH_ACCEL) else self.MODE_REALTIME
        self._backend = backend
        self._target_size = (even_w, even_h)
        self._temp_path = self.temp_dir / f"rec_{int(time.time())}.mp4"
        self._error = None
        self._frames_captured = 0
        self._frames_written = 0
        self._frames_dropped = 0
        self._stop_elapsed = 0.0
        self._queue = queue.Queue(maxsize=48)
        self._start_time = time.monotonic()
        self._recording = True

        self._thread = threading.Thread(
            target=self._encoder_loop,
            name="GuiVideoEncoderThread",
            daemon=True,
        )
        self._thread.start()
        return True, tr("rec_started", w=even_w, h=even_h, fps=self.fps, desc=desc)

    def _enqueue_packet(self, ts_sec: float, packet: _AnyPacket) -> None:
        try:
            self._queue.put_nowait((ts_sec, packet))
        except queue.Full:
            try:
                self._queue.get_nowait()
                self._frames_dropped += 1
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait((ts_sec, packet))
            except queue.Full:
                self._frames_dropped += 1

    def push_qimage(self, qimg: QImage, captured_at: Optional[float] = None) -> None:
        if not self._recording or self._target_size is None:
            return
        now = time.monotonic() if captured_at is None else captured_at
        ts_sec = max(0.0, now - self._start_time)
        packet = _snapshot_qimage(qimg, ts_sec)
        self._enqueue_packet(ts_sec, packet)

    def push_gl_composite(
        self,
        *,
        captured_at: float,
        win_w: int,
        win_h: int,
        gl_raw_bottom_up: bytes,
        gl_w: int,
        gl_h: int,
        gl_x: int,
        gl_y: int,
        overlay_snap: Optional[Tuple[bytes, int, int, int]],
        chrome_packet: Optional[_RawFramePacket],
    ) -> None:
        if not self._recording or self._target_size is None:
            return
        ts_sec = max(0.0, captured_at - self._start_time)
        packet = _CompositedFramePacket(
            timestamp_sec=ts_sec,
            win_w=win_w,
            win_h=win_h,
            gl_raw_bottom_up=gl_raw_bottom_up,
            gl_w=gl_w,
            gl_h=gl_h,
            gl_x=gl_x,
            gl_y=gl_y,
            overlay_snap=overlay_snap,
            chrome_packet=chrome_packet,
        )
        self._enqueue_packet(ts_sec, packet)

    def stop(self) -> Tuple[Optional[Path], Optional[str]]:
        if not self._recording:
            return None, None

        self._stop_elapsed = max(0.0, time.monotonic() - self._start_time)
        self._recording = False

        while True:
            try:
                self._queue.put((self._stop_elapsed, None), timeout=0.2)
                break
            except queue.Full:
                try:
                    self._queue.get_nowait()
                    self._frames_dropped += 1
                except queue.Empty:
                    break

        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=30.0)

        out_path = self._temp_path
        if self._error:
            self._cleanup_temp(out_path)
            return None, self._error

        if out_path is None or not out_path.exists() or self._frames_written == 0:
            self._cleanup_temp(out_path)
            return None, tr("rec_no_frames")

        return out_path, None

    def save_and_cleanup(self, temp_path: Path, destination: Path) -> Tuple[bool, str]:
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(temp_path), str(destination))
            return True, tr("rec_saved", dest=str(destination))
        except Exception as exc:
            try:
                shutil.copy2(str(temp_path), str(destination))
                self._cleanup_temp(temp_path)
                return True, tr("rec_saved", dest=str(destination))
            except Exception:
                return False, tr("rec_save_err", err=str(exc))

    def discard_temp(self, temp_path: Optional[Path]) -> None:
        self._cleanup_temp(temp_path)

    @staticmethod
    def _cleanup_temp(path: Optional[Path]) -> None:
        if path is not None and path.exists():
            try:
                path.unlink()
            except Exception:
                pass

    def _encoder_loop(self) -> None:
        assert self._temp_path is not None and self._target_size is not None
        tw, th = self._target_size
        fps = float(self.fps)
        compositor = _FrameCompositor((tw, th))

        def _process_stream(decode_fn, write_fn) -> None:
            if self._mode == self.MODE_SMOOTH_ACCEL:
                while True:
                    _ts_sec, packet = self._queue.get()
                    if packet is None:
                        break
                    frame = decode_fn(packet)
                    self._frames_captured += 1
                    write_fn(frame)
                    self._frames_written += 1
                return

            pending_frame = None

            def _emit_until(target_count: int, frame_data) -> None:
                while self._frames_written < target_count:
                    write_fn(frame_data)
                    self._frames_written += 1

            while True:
                ts_sec, packet = self._queue.get()
                if packet is None:
                    if pending_frame is not None:
                        final_count = max(1, int(round(ts_sec * fps)))
                        _emit_until(final_count, pending_frame)
                    break

                target_count = int(round(ts_sec * fps))
                if pending_frame is not None and target_count > self._frames_written:
                    _emit_until(target_count, pending_frame)

                frame = decode_fn(packet)
                self._frames_captured += 1

                if pending_frame is None and target_count > 0:
                    _emit_until(target_count, frame)
                pending_frame = frame

        try:
            if self._backend == "imageio":
                import imageio_ffmpeg

                enc_threads = max(2, min(4, (os.cpu_count() or 4) // 2))
                output_params = [
                    "-preset", "ultrafast",
                    "-crf", "20",
                    "-threads", str(enc_threads),
                    "-movflags", "+faststart",
                ]

                gen = imageio_ffmpeg.write_frames(
                    str(self._temp_path),
                    size=(tw, th),
                    pix_fmt_in="bgr0",
                    pix_fmt_out="yuv420p",
                    fps=self.fps,
                    codec="libx264",
                    quality=None,
                    macro_block_size=1,
                    output_params=output_params,
                )
                gen.send(None)
                try:
                    _process_stream(compositor.to_bgr0, gen.send)
                finally:
                    gen.close()
            else:
                import cv2

                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                writer = cv2.VideoWriter(str(self._temp_path), fourcc, float(self.fps), (tw, th))
                if not writer.isOpened():
                    raise RuntimeError(tr("rec_cv_err"))

                def _bgr0_to_bgr(pkt: _AnyPacket) -> np.ndarray:
                    b = compositor.to_bgr0(pkt)
                    arr = np.frombuffer(b, dtype=np.uint8, count=th * tw * 4).reshape((th, tw, 4))
                    return np.ascontiguousarray(arr[:, :, :3])

                try:
                    _process_stream(_bgr0_to_bgr, writer.write)
                finally:
                    writer.release()
        except Exception as exc:
            self._error = tr("rec_enc_err", err=str(exc))
            self._recording = False
