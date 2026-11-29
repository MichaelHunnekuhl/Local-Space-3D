"""3Dconnexion SpaceMouse driver via local hidapi.dll (ctypes, 64-bit).

Supports all common 3Dconnexion models (SpaceMouse Compact, Wireless, Pro,
Pro Wireless, Enterprise, SpaceNavigator, SpaceExplorer, SpacePilot, Universal
Receiver, and Bluetooth models) directly via the hidapi.dll located in the
working directory without requiring additional C extensions.
"""

from __future__ import annotations

import ctypes
import os
import struct
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

from .i18n import tr

# Known 3Dconnexion / Logitech Vendor and Product IDs
KNOWN_VENDORS = {0x046D, 0x256F}

KNOWN_DEVICES: Dict[Tuple[int, int], str] = {
    (0x046D, 0xC623): "3Dconnexion SpaceTraveler",
    (0x046D, 0xC625): "3Dconnexion SpacePilot",
    (0x046D, 0xC626): "3Dconnexion SpaceNavigator",
    (0x046D, 0xC627): "3Dconnexion SpaceExplorer",
    (0x046D, 0xC628): "3Dconnexion SpaceNavigator for Notebooks",
    (0x046D, 0xC629): "3Dconnexion SpacePilot Pro",
    (0x046D, 0xC62B): "3Dconnexion SpaceMouse Pro",
    (0x256F, 0xC62E): "3Dconnexion SpaceMouse Wireless (Wired)",
    (0x256F, 0xC62F): "3Dconnexion SpaceMouse Wireless (Receiver)",
    (0x256F, 0xC631): "3Dconnexion SpaceMouse Pro Wireless (Wired)",
    (0x256F, 0xC632): "3Dconnexion SpaceMouse Pro Wireless (Receiver)",
    (0x256F, 0xC633): "3Dconnexion SpaceMouse Enterprise",
    (0x256F, 0xC635): "3Dconnexion SpaceMouse Compact",
    (0x256F, 0xC636): "3Dconnexion SpaceMouse Module",
    (0x256F, 0xC638): "3Dconnexion SpaceMouse Wireless BT",
    (0x256F, 0xC63A): "3Dconnexion SpaceMouse Wireless BT (USB)",
    (0x256F, 0xC652): "3Dconnexion Universal Receiver",
    (0x256F, 0xC654): "3Dconnexion SpaceMouse Universal Receiver",
}


class HidDeviceInfo(ctypes.Structure):
    """C struct hid_device_info matching hidapi.h (ABI-compatible 0.10 - 0.15+)."""


HidDeviceInfo._fields_ = [
    ("path", ctypes.c_char_p),
    ("vendor_id", ctypes.c_ushort),
    ("product_id", ctypes.c_ushort),
    ("serial_number", ctypes.c_wchar_p),
    ("release_number", ctypes.c_ushort),
    ("manufacturer_string", ctypes.c_wchar_p),
    ("product_string", ctypes.c_wchar_p),
    ("usage_page", ctypes.c_ushort),
    ("usage", ctypes.c_ushort),
    ("interface_number", ctypes.c_int),
    ("next", ctypes.POINTER(HidDeviceInfo)),
]


@dataclass
class SpaceMouseState:
    """Normalized 6DOF axis readings (-1.0 to +1.0) and button bitmask."""

    tx: float = 0.0    # Left / Right
    ty: float = 0.0    # Forward / Backward (depth)
    tz: float = 0.0    # Up / Down
    rx: float = 0.0    # Pitch
    ry: float = 0.0    # Roll
    rz: float = 0.0    # Yaw
    buttons: int = 0
    timestamp: float = 0.0


@dataclass
class SpaceMouseConfig:
    """Configurable control parameters for the 3D SpaceMouse."""

    enabled: bool = True
    mode: str = "orbit"                     # "orbit" (around focus star, default) or "fly" (free 6DOF flight)
    zoom_axis: str = "vertical"             # "vertical" (Up/Down=Zoom) or "depth" (Forward/Back=Zoom)
    cable_orientation: str = "toward_user"  # "toward_user" or "away_from_user"
    translation_sensitivity: float = 1.0
    rotation_sensitivity: float = 1.0
    zoom_sensitivity: float = 1.0
    deadzone: float = 0.06
    dominant_axis: bool = False
    invert_zoom: bool = False
    invert_pan: bool = False
    invert_rotation: bool = False
    lock_horizon: bool = False


class SpaceMouseController:
    """Manages SpaceMouse device discovery, background HID polling, and signal shaping."""

    AXIS_SCALE = 350.0

    def __init__(
        self,
        dll_dir: Path,
        on_button_pressed: Optional[Callable[[int], None]] = None,
    ) -> None:
        self.dll_dir = Path(dll_dir)
        self.dll_path = self.dll_dir / "hidapi.dll"
        self.on_button_pressed = on_button_pressed
        self.config = SpaceMouseConfig()

        self._dll: Optional[ctypes.CDLL] = None
        self._dll_version: str = ""
        self._device_handle: Optional[ctypes.c_void_p] = None
        self._connected: bool = False
        self._device_name: str = ""
        self._status_key: str = "sm_init"
        self._status_kwargs: Dict[str, str] = {}

        self._lock = threading.Lock()
        self._raw_state = SpaceMouseState()
        self._prev_buttons: int = 0
        self._stop_event = threading.Event()
        self._reconnect_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._load_dll()

    @property
    def is_dll_loaded(self) -> bool:
        return self._dll is not None

    @property
    def dll_version(self) -> str:
        return self._dll_version

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def device_name(self) -> str:
        return self._device_name

    @property
    def status_message(self) -> str:
        kwargs = dict(self._status_kwargs)
        if self._status_key == "sm_dll_ready" and not kwargs.get("ver"):
            kwargs["ver"] = tr("sm_dll_loaded_word")
        return tr(self._status_key, **kwargs)

    def _set_status(self, key: str, **kwargs: str) -> None:
        self._status_key = key
        self._status_kwargs = kwargs

    def _load_dll(self) -> None:
        if not self.dll_path.exists():
            self._set_status("sm_dll_missing", dir=str(self.dll_dir))
            return

        try:
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(str(self.dll_dir))
            os.environ["PATH"] = str(self.dll_dir) + os.pathsep + os.environ.get("PATH", "")

            dll = ctypes.CDLL(str(self.dll_path))

            dll.hid_init.argtypes = []
            dll.hid_init.restype = ctypes.c_int

            dll.hid_exit.argtypes = []
            dll.hid_exit.restype = ctypes.c_int

            dll.hid_enumerate.argtypes = [ctypes.c_ushort, ctypes.c_ushort]
            dll.hid_enumerate.restype = ctypes.POINTER(HidDeviceInfo)

            dll.hid_free_enumeration.argtypes = [ctypes.POINTER(HidDeviceInfo)]
            dll.hid_free_enumeration.restype = None

            dll.hid_open_path.argtypes = [ctypes.c_char_p]
            dll.hid_open_path.restype = ctypes.c_void_p

            dll.hid_close.argtypes = [ctypes.c_void_p]
            dll.hid_close.restype = None

            dll.hid_read_timeout.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_ubyte),
                ctypes.c_size_t,
                ctypes.c_int,
            ]
            dll.hid_read_timeout.restype = ctypes.c_int

            if hasattr(dll, "hid_version_str"):
                dll.hid_version_str.argtypes = []
                dll.hid_version_str.restype = ctypes.c_char_p
                ver = dll.hid_version_str()
                self._dll_version = ver.decode("utf-8", errors="ignore") if ver else ""

            if dll.hid_init() != 0:
                self._set_status("sm_hid_init_fail")
                return

            self._dll = dll
            self._set_status("sm_dll_ready", ver=self._dll_version)
        except OSError as exc:
            self._set_status("sm_dll_load_err", err=str(exc))
        except Exception as exc:
            self._set_status("sm_init_err", err=str(exc))

    def start(self) -> None:
        if self._dll is None:
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._poll_loop, name="SpaceMouseThread", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._reconnect_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._close_device()
        if self._dll is not None:
            try:
                self._dll.hid_exit()
            except Exception:
                pass

    def reconnect(self) -> None:
        """Trigger an immediate device scan (e.g. after plugging in the SpaceMouse)."""
        self._reconnect_event.set()

    def _find_and_open_device(self) -> bool:
        if self._dll is None:
            return False

        self._close_device()
        candidates = []

        for vid in KNOWN_VENDORS:
            head = self._dll.hid_enumerate(vid, 0)
            if not head:
                continue
            try:
                cur = head
                while cur:
                    info = cur.contents
                    pid = int(info.product_id)
                    usage_page = int(info.usage_page)
                    usage = int(info.usage)
                    path = info.path
                    prod = info.product_string or ""
                    iface = int(info.interface_number)

                    is_known = (vid, pid) in KNOWN_DEVICES
                    is_multiaxis = (usage_page == 0x0001 and usage == 0x0008)
                    is_3dx_vendor = (vid == 0x256F)

                    if path and (is_multiaxis or is_known or is_3dx_vendor):
                        priority = 0
                        if is_multiaxis:
                            priority += 100
                        if is_known:
                            priority += 50
                        if iface == 0:
                            priority += 10
                        name = KNOWN_DEVICES.get((vid, pid), prod or f"3Dconnexion HID ({vid:04X}:{pid:04X})")
                        candidates.append((priority, bytes(path), name))

                    cur = info.next
            finally:
                self._dll.hid_free_enumeration(head)

        candidates.sort(key=lambda item: item[0], reverse=True)

        for _, path_bytes, name in candidates:
            handle = self._dll.hid_open_path(path_bytes)
            if handle:
                self._device_handle = ctypes.c_void_p(handle)
                self._connected = True
                self._device_name = name
                self._set_status("sm_connected", name=name)
                return True

        self._connected = False
        self._device_name = ""
        ver_txt = f" {self._dll_version}" if self._dll_version else ""
        self._set_status("sm_not_found", ver=ver_txt)
        return False

    def _close_device(self) -> None:
        if self._dll is not None and self._device_handle:
            try:
                self._dll.hid_close(self._device_handle)
            except Exception:
                pass
        self._device_handle = None
        self._connected = False
        with self._lock:
            self._raw_state = SpaceMouseState()

    def _poll_loop(self) -> None:
        buf = (ctypes.c_ubyte * 64)()
        last_scan_time = 0.0

        while not self._stop_event.is_set():
            if self._reconnect_event.is_set():
                self._reconnect_event.clear()
                self._find_and_open_device()
                last_scan_time = time.monotonic()

            if not self._connected:
                now = time.monotonic()
                if now - last_scan_time >= 2.5:
                    self._find_and_open_device()
                    last_scan_time = now
                self._stop_event.wait(0.2)
                continue

            res = self._dll.hid_read_timeout(self._device_handle, buf, 64, 16)
            if res < 0:
                self._close_device()
                self._set_status("sm_disconnected")
                last_scan_time = time.monotonic()
                continue

            if res == 0:
                with self._lock:
                    if time.monotonic() - self._raw_state.timestamp > 0.25:
                        self._raw_state.tx = 0.0
                        self._raw_state.ty = 0.0
                        self._raw_state.tz = 0.0
                        self._raw_state.rx = 0.0
                        self._raw_state.ry = 0.0
                        self._raw_state.rz = 0.0
                continue

            data = bytes(buf[:res])
            self._parse_hid_report(data)

    def _parse_hid_report(self, data: bytes) -> None:
        if not data:
            return
        report_id = data[0]
        now = time.monotonic()

        with self._lock:
            if report_id == 0x01 and len(data) >= 13:
                tx, ty, tz, rx, ry, rz = struct.unpack_from("<hhhhhh", data, 1)
                self._raw_state.tx = max(-1.0, min(1.0, tx / self.AXIS_SCALE))
                self._raw_state.ty = max(-1.0, min(1.0, ty / self.AXIS_SCALE))
                self._raw_state.tz = max(-1.0, min(1.0, tz / self.AXIS_SCALE))
                self._raw_state.rx = max(-1.0, min(1.0, rx / self.AXIS_SCALE))
                self._raw_state.ry = max(-1.0, min(1.0, ry / self.AXIS_SCALE))
                self._raw_state.rz = max(-1.0, min(1.0, rz / self.AXIS_SCALE))
                self._raw_state.timestamp = now
            elif report_id == 0x01 and len(data) >= 7:
                tx, ty, tz = struct.unpack_from("<hhh", data, 1)
                self._raw_state.tx = max(-1.0, min(1.0, tx / self.AXIS_SCALE))
                self._raw_state.ty = max(-1.0, min(1.0, ty / self.AXIS_SCALE))
                self._raw_state.tz = max(-1.0, min(1.0, tz / self.AXIS_SCALE))
                self._raw_state.timestamp = now
            elif report_id == 0x02 and len(data) >= 7:
                rx, ry, rz = struct.unpack_from("<hhh", data, 1)
                self._raw_state.rx = max(-1.0, min(1.0, rx / self.AXIS_SCALE))
                self._raw_state.ry = max(-1.0, min(1.0, ry / self.AXIS_SCALE))
                self._raw_state.rz = max(-1.0, min(1.0, rz / self.AXIS_SCALE))
                self._raw_state.timestamp = now
            elif report_id in (0x03, 0x1C) and len(data) >= 3:
                btn_mask = int.from_bytes(data[1:min(len(data), 5)], "little")
                newly_pressed = btn_mask & ~self._prev_buttons
                self._prev_buttons = btn_mask
                self._raw_state.buttons = btn_mask
                self._raw_state.timestamp = now
                if newly_pressed and self.on_button_pressed is not None:
                    for bit in range(16):
                        if newly_pressed & (1 << bit):
                            try:
                                self.on_button_pressed(bit)
                            except Exception:
                                pass

    def _apply_deadzone(self, val: float, dz: float) -> float:
        av = abs(val)
        if av <= dz:
            return 0.0
        norm = (av - dz) / max(1.0 - dz, 1e-6)
        curved = 0.55 * norm + 0.45 * (norm * norm)
        return curved if val > 0.0 else -curved

    def get_state(self) -> SpaceMouseState:
        """Return shaped 6DOF axis readings (after deadzone and dominant-axis filtering)."""
        if not self.config.enabled or not self._connected:
            return SpaceMouseState()

        with self._lock:
            raw = SpaceMouseState(
                tx=self._raw_state.tx,
                ty=self._raw_state.ty,
                tz=self._raw_state.tz,
                rx=self._raw_state.rx,
                ry=self._raw_state.ry,
                rz=self._raw_state.rz,
                buttons=self._raw_state.buttons,
                timestamp=self._raw_state.timestamp,
            )

        dz = self.config.deadzone
        axes = [
            self._apply_deadzone(raw.tx, dz),
            self._apply_deadzone(raw.ty, dz),
            self._apply_deadzone(raw.tz, dz),
            self._apply_deadzone(raw.rx, dz),
            self._apply_deadzone(raw.ry, dz),
            self._apply_deadzone(raw.rz, dz),
        ]

        if self.config.dominant_axis:
            max_idx = max(range(6), key=lambda i: abs(axes[i]))
            axes = [axes[i] if i == max_idx else 0.0 for i in range(6)]

        return SpaceMouseState(
            tx=axes[0],
            ty=axes[1],
            tz=axes[2],
            rx=axes[3],
            ry=axes[4],
            rz=axes[5],
            buttons=raw.buttons,
            timestamp=raw.timestamp,
        )
