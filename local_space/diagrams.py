"""Interactive 2D Astrophysics Diagrams (HRD/CMD, U-V Velocity Plane, Toomre) with 2-way 3D coupling."""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .analysis import (
    GALACTIC_HALO_KMS,
    KNOWN_MOVING_GROUPS,
    AvrRow,
    ZProfileResult,
    compute_avr_statistics,
    compute_lsr_velocities,
    compute_z_height_profile,
)
from .catalog import LocalSpaceCatalog
from .gl_widget import LocalSpaceGLWidget
from .i18n import fmt_float, fmt_int, get_language, tr

# Plot axis bounds
# Variants of the HR diagram: default axis limits (left, right, top, bottom), widened to the loaded stars
HRD_MODES = ("bprp", "grp", "derived")
HRD_LIMITS: Dict[str, Tuple[float, float, float, float]] = {
    "bprp": (-0.75, 5.40, -3.0, 18.0),                              # BP-RP, M_G
    "grp": (-0.45, 1.90, -3.0, 20.5),                               # G-RP, M_G
    "derived": (math.log10(35000.0), math.log10(2300.0), 4.0, -5.2),  # log Teff, log L/Lsun
}

UV_U_MIN, UV_U_MAX = -125.0, 115.0
UV_V_MIN, UV_V_MAX = -125.0, 60.0

TOOMRE_V_MIN, TOOMRE_V_MAX = -245.0, 95.0
TOOMRE_UW_MIN, TOOMRE_UW_MAX = 0.0, 215.0


class AstrophysicsPlotWidget(QWidget):
    """Fast NumPy-rasterized interactive 2D astrophysics canvas with 2-way 3D viewport sync.

    Supports three plot types:
      - ``"hrd"``:    Hertzsprung-Russell / Color-Magnitude Diagram; ``hrd_mode``:
                    ``"bprp"`` observed M_G vs. BP-RP (default), ``"grp"`` observed M_G vs. G-RP,
                    ``"derived"`` log L vs. log Teff
      - ``"uv"``:     Galactic (U, V) velocity plane density + moving-group clumps
      - ``"toomre"``: Toomre diagram (sqrt(U_LSR^2 + W_LSR^2) vs. V_LSR) with Disk/Halo arcs

    Interactions:
      - Left-click: pick nearest star -> select & focus in 3D viewport
      - Left-drag:  draw selection rectangle -> highlight all enclosed stars in 3D viewport
      - Right-click: clear selection highlight
    """

    selection_applied = Signal(int, str)  # (count, description)
    hover_info_changed = Signal(str)

    def __init__(
        self,
        catalog: LocalSpaceCatalog,
        gl_widget: LocalSpaceGLWidget,
        plot_type: str = "hrd",
        compact: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.gl_widget = gl_widget
        self.plot_type: str = plot_type if plot_type in ("hrd", "uv", "toomre", "avr", "zprofile") else "hrd"
        self.compact: bool = compact

        self.show_exoplanets: bool = True
        self.show_active_stream: bool = True
        self.show_guides: bool = True
        self.box_dim_field: bool = True
        self.box_show_vectors: bool = True

        self._bg_img: Optional[QImage] = None
        self._bg_key: Optional[Tuple] = None
        self._avr_rows: List[AvrRow] = []
        self._z_profile: Optional[ZProfileResult] = None

        self.hrd_mode: str = "bprp"
        # Axis limits of the HR diagram (auto-expanded to encompass all loaded stars)
        self._hrd_left, self._hrd_right, self._hrd_top, self._hrd_bottom = HRD_LIMITS[self.hrd_mode]
        self._hrd_omitted: int = 0

        # Precomputed data arrays for current catalog & plot_type
        self._data_idx = np.zeros(0, dtype=np.int32)
        self._data_x = np.zeros(0, dtype=np.float64)
        self._data_y = np.zeros(0, dtype=np.float64)
        self._data_cat_len: int = -1

        # Mouse drag selection state
        self._dragging: bool = False
        self._drag_start = QPointF()
        self._drag_cur = QPointF()
        self._selection_rect_data: Optional[Tuple[float, float, float, float]] = None

        self.setMouseTracking(True)
        self.setMinimumSize(260, 220 if compact else 320)
        self.setCursor(Qt.CursorShape.CrossCursor)

        self._font_title = QFont("Segoe UI", 9 if compact else 10, QFont.Weight.Bold)
        self._font_axis = QFont("Segoe UI", 7 if compact else 8)
        self._font_lbl = QFont("Segoe UI", 7 if compact else 8, QFont.Weight.DemiBold)

        self._rebuild_data_cache()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def set_plot_type(self, plot_type: str) -> None:
        if plot_type in ("hrd", "uv", "toomre", "avr", "zprofile") and plot_type != self.plot_type:
            self.plot_type = plot_type
            self._selection_rect_data = None
            self._bg_key = None
            self._rebuild_data_cache()
            self.update()

    def set_hrd_mode(self, mode: str) -> None:
        if mode in HRD_MODES and mode != self.hrd_mode:
            self.hrd_mode = mode
            if self.plot_type == "hrd":
                self._selection_rect_data = None
                self._bg_key = None
                self._rebuild_data_cache()
                self.update()

    def invalidate_catalog(self) -> None:
        self._data_cat_len = -1
        self._bg_key = None
        self._rebuild_data_cache()
        self.update()

    def clear_box_rect(self) -> None:
        if self._selection_rect_data is not None:
            self._selection_rect_data = None
            self.update()

    # ------------------------------------------------------------------
    # Coordinate mapping & margins
    # ------------------------------------------------------------------
    def _plot_rect(self) -> QRectF:
        if self.compact:
            l, t, r, b = 42.0, 38.0, 12.0, 32.0
        else:
            b_pad = 48.0 if self.plot_type == "avr" else 38.0
            l, t, r, b = 52.0, 42.0, 18.0, b_pad
        w = max(60.0, float(self.width()) - l - r)
        h = max(60.0, float(self.height()) - t - b)
        return QRectF(l, t, w, h)

    def _data_to_px(self, x: np.ndarray, y: np.ndarray, rect: QRectF) -> Tuple[np.ndarray, np.ndarray]:
        if self.plot_type == "hrd":
            # Hot left -> cool right, bright top -> faint bottom in every variant
            u = (x - self._hrd_left) / (self._hrd_right - self._hrd_left)
            v = (y - self._hrd_top) / (self._hrd_bottom - self._hrd_top)
        elif self.plot_type == "uv":
            u = (x - UV_U_MIN) / (UV_U_MAX - UV_U_MIN)
            v = (UV_V_MAX - y) / (UV_V_MAX - UV_V_MIN)
        else:  # toomre
            u = (x - TOOMRE_V_MIN) / (TOOMRE_V_MAX - TOOMRE_V_MIN)
            v = (TOOMRE_UW_MAX - y) / (TOOMRE_UW_MAX - TOOMRE_UW_MIN)
        return rect.left() + u * rect.width(), rect.top() + v * rect.height()

    def _px_to_data(self, px: float, py: float, rect: QRectF) -> Tuple[float, float]:
        u = (px - rect.left()) / max(1.0, rect.width())
        v = (py - rect.top()) / max(1.0, rect.height())
        if self.plot_type == "hrd":
            x = self._hrd_left + u * (self._hrd_right - self._hrd_left)
            y = self._hrd_top + v * (self._hrd_bottom - self._hrd_top)
        elif self.plot_type == "uv":
            x = UV_U_MIN + u * (UV_U_MAX - UV_U_MIN)
            y = UV_V_MAX - v * (UV_V_MAX - UV_V_MIN)
        else:
            x = TOOMRE_V_MIN + u * (TOOMRE_V_MAX - TOOMRE_V_MIN)
            y = TOOMRE_UW_MAX - v * (TOOMRE_UW_MAX - TOOMRE_UW_MIN)
        return x, y

    def _hrd_x_ticks(self, rect: QRectF) -> List[Tuple[float, str]]:
        """Non-overlapping ticks (data value, label) of the horizontal HRD axis."""
        if self.hrd_mode == "derived":
            candidates = [
                (math.log10(float(tk)), lbl) for tk, lbl in (
                    (60000, "60k"), (45000, "45k"), (30000, "30k"), (20000, "20k"), (15000, "15k"), (10000, "10k"),
                    (8000, "8k"), (6000, "6k"), (5000, "5k"), (4000, "4k"), (3000, "3k"), (2500, "2.5k"), (2000, "2k"),
                    (1500, "1.5k"), (1000, "1k"), (700, "700"), (500, "500"), (300, "300"),
                )
            ]
        else:
            step = 1.0 if self.hrd_mode == "bprp" else 0.5
            k0 = math.ceil(self._hrd_left / step)
            candidates = [
                (k * step, fmt_float(k * step, 1)) for k in range(k0, int(math.floor(self._hrd_right / step)) + 1)
            ]
        min_dx = 34.0 if self.compact else 40.0
        selected: List[Tuple[float, str]] = []
        last_x = -1e9
        for xv, lbl in candidates:
            px_a, _ = self._data_to_px(np.array([xv]), np.array([0.0]), rect)
            x0 = float(px_a[0])
            if x0 < rect.left() + 3 or x0 > rect.right() - 3:
                continue
            if x0 - last_x >= min_dx:
                selected.append((xv, lbl))
                last_x = x0
        return selected

    def _hrd_y_ticks(self) -> List[float]:
        """Ticks of the vertical HRD axis (M_G or log L)."""
        lo, hi = sorted((self._hrd_top, self._hrd_bottom))
        step = 2.0 if self.hrd_mode == "derived" else 5.0
        eps = 0.02 * (hi - lo)
        return [k * step for k in range(math.ceil((lo + eps) / step), int(math.floor((hi - eps) / step)) + 1)]

    # ------------------------------------------------------------------
    # Data caching & fast pixel rasterization
    # ------------------------------------------------------------------
    def _rebuild_data_cache(self) -> None:
        n = len(self.catalog.stars)
        self._data_cat_len = n
        if n == 0:
            self._data_idx = np.zeros(0, dtype=np.int32)
            self._data_x = np.zeros(0, dtype=np.float64)
            self._data_y = np.zeros(0, dtype=np.float64)
            return

        if self.plot_type == "avr":
            self._avr_rows = compute_avr_statistics(self.catalog)
            self._data_idx = np.zeros(0, dtype=np.int32)
            return
        if self.plot_type == "zprofile":
            self._z_profile = compute_z_height_profile(self.catalog)
            self._data_idx = np.zeros(0, dtype=np.int32)
            return

        if self.plot_type == "hrd":
            cat = self.catalog
            if self.hrd_mode == "derived":
                # Only Teff from a clean colour or the literature (no canonical values, no estimates from M_G)
                with np.errstate(divide="ignore", invalid="ignore"):
                    x_all = np.log10(cat.teffs.astype(np.float64))
                    y_all = np.log10(cat.luminosities)
                ok = cat.has_measured_teff_mask & np.isfinite(x_all) & np.isfinite(y_all) & (cat.teffs > 200.0)
            else:
                x_all = cat.cmd_bp_rp if self.hrd_mode == "bprp" else cat.cmd_g_rp
                y_all = cat.cmd_mg
                ok = np.isfinite(x_all) & np.isfinite(y_all)
            idx = np.where(ok)[0].astype(np.int32)
            self._hrd_omitted = n - int(idx.size)
            self._data_idx = idx
            self._data_x = x_all[idx]
            self._data_y = y_all[idx]
            left, right, top, bottom = HRD_LIMITS[self.hrd_mode]
            if idx.size > 0:
                # a lone outlier does not compress the axis
                x_lo, x_hi = np.percentile(self._data_x, [0.005, 99.995])
                y_lo, y_hi = np.percentile(self._data_y, [0.005, 99.995])
                px = 0.03 * abs(right - left)
                py = 0.03 * abs(bottom - top)
                if right > left:
                    left, right = min(left, x_lo - px), max(right, x_hi + px)
                else:
                    left, right = max(left, x_hi + px), min(right, x_lo - px)
                if bottom > top:
                    top, bottom = min(top, y_lo - py), max(bottom, y_hi + py)
                else:
                    top, bottom = max(top, y_hi + py), min(bottom, y_lo - py)
            self._hrd_left, self._hrd_right, self._hrd_top, self._hrd_bottom = left, right, top, bottom
        elif self.plot_type == "uv":
            rv = self.catalog.has_rv_mask
            idx = np.where(rv)[0].astype(np.int32)
            self._data_idx = idx
            self._data_x = self.catalog.vel_gal[idx, 0].astype(np.float64)
            self._data_y = self.catalog.vel_gal[idx, 1].astype(np.float64)
        else:  # toomre
            rv = self.catalog.has_rv_mask
            idx = np.where(rv)[0].astype(np.int32)
            _, v_lsr, _, _, uw = compute_lsr_velocities(self.catalog.vel_gal[idx])
            self._data_idx = idx
            self._data_x = v_lsr
            self._data_y = uw

    def _ensure_bg_image(self, rect: QRectF) -> None:
        pw = max(60, int(round(rect.width())))
        ph = max(60, int(round(rect.height())))
        if self._data_cat_len != len(self.catalog.stars):
            self._rebuild_data_cache()
        key = (
            self.plot_type,
            pw,
            ph,
            len(self.catalog.stars),
            self.hrd_mode,
            round(self._hrd_left, 4),
            round(self._hrd_right, 4),
            round(self._hrd_top, 3),
            round(self._hrd_bottom, 3),
        )
        if self._bg_key == key and self._bg_img is not None:
            return
        self._bg_key = key

        # Rasterize into BGRA32 buffer (Format_RGB32 on little-endian Windows: B, G, R, A)
        buf = np.zeros((ph, pw, 4), dtype=np.uint8)
        buf[:, :, 0] = 28  # B
        buf[:, :, 1] = 17  # G
        buf[:, :, 2] = 11  # R
        buf[:, :, 3] = 255

        if self._data_idx.size > 0:
            local_rect = QRectF(0.0, 0.0, float(pw - 1), float(ph - 1))
            px_f, py_f = self._data_to_px(self._data_x, self._data_y, local_rect)
            xi = np.rint(px_f).astype(np.int32)
            yi = np.rint(py_f).astype(np.int32)
            inb = (xi >= 0) & (xi < pw) & (yi >= 0) & (yi < ph)
            xi = xi[inb]
            yi = yi[inb]
            gi = self._data_idx[inb]

            if xi.size > 0:
                flat_pos = yi * pw + xi
                counts = np.bincount(flat_pos, minlength=pw * ph).reshape(ph, pw).astype(np.float32)

                if self.plot_type == "hrd":
                    # Accumulate true star RGB per pixel and modulate brightness by log density
                    c_rgb = self.catalog.colors_rgb[gi]
                    sum_r = np.bincount(flat_pos, weights=c_rgb[:, 0], minlength=pw * ph).reshape(ph, pw)
                    sum_g = np.bincount(flat_pos, weights=c_rgb[:, 1], minlength=pw * ph).reshape(ph, pw)
                    sum_b = np.bincount(flat_pos, weights=c_rgb[:, 2], minlength=pw * ph).reshape(ph, pw)
                    nz = counts > 0
                    avg_r = np.zeros_like(counts)
                    avg_g = np.zeros_like(counts)
                    avg_b = np.zeros_like(counts)
                    avg_r[nz] = sum_r[nz] / counts[nz]
                    avg_g[nz] = sum_g[nz] / counts[nz]
                    avg_b[nz] = sum_b[nz] / counts[nz]

                    # Boost sparse bright regions while letting dense Main Sequence / WD track shine
                    d_norm = np.log1p(counts) / max(1.2, float(np.log1p(np.percentile(counts[nz], 99.2))))
                    d_norm = np.clip(d_norm, 0.0, 1.0)
                    gain = np.where(nz, 0.42 + 0.58 * np.power(d_norm, 0.65), 0.0)
                    # Add slight 1px bloom on dense core pixels
                    r_img = np.clip(11.0 + avg_r * gain * 244.0, 0, 255).astype(np.uint8)
                    g_img = np.clip(17.0 + avg_g * gain * 238.0, 0, 255).astype(np.uint8)
                    b_img = np.clip(28.0 + avg_b * gain * 227.0, 0, 255).astype(np.uint8)
                    buf[:, :, 2] = r_img
                    buf[:, :, 1] = g_img
                    buf[:, :, 0] = b_img

                elif self.plot_type == "uv":
                    # 2D density heatmap in (U, V) with mild 3x3 box blur for crisp moving-group clumps
                    smooth = counts.copy()
                    if ph > 3 and pw > 3:
                        smooth[1:-1, 1:-1] = (
                            counts[1:-1, 1:-1] * 0.52
                            + (counts[:-2, 1:-1] + counts[2:, 1:-1] + counts[1:-1, :-2] + counts[1:-1, 2:]) * 0.09
                            + (counts[:-2, :-2] + counts[:-2, 2:] + counts[2:, :-2] + counts[2:, 2:]) * 0.03
                        )
                    nz = smooth > 0.04
                    if np.any(nz):
                        hi = max(1.0, float(np.percentile(smooth[nz], 99.3)))
                        t = np.clip(np.log1p(smooth * 2.2) / math.log1p(hi * 2.2), 0.0, 1.0)
                        stops = np.array([0.0, 0.20, 0.45, 0.72, 0.90, 1.0])
                        rr = np.interp(t, stops, [11, 18, 30, 72, 240, 255])
                        gg = np.interp(t, stops, [17, 48, 122, 208, 224, 252])
                        bb = np.interp(t, stops, [28, 108, 198, 245, 118, 232])
                        buf[:, :, 2] = np.where(nz, rr, 11).astype(np.uint8)
                        buf[:, :, 1] = np.where(nz, gg, 17).astype(np.uint8)
                        buf[:, :, 0] = np.where(nz, bb, 28).astype(np.uint8)
                    # Crisp bright dots on individual sparse stars outside dense core
                    single = counts > 0
                    buf[single, 2] = np.maximum(buf[single, 2], 70)
                    buf[single, 1] = np.maximum(buf[single, 1], 130)
                    buf[single, 0] = np.maximum(buf[single, 0], 195)

                else:  # toomre
                    # Color each star by LSR speed population (Thin blue, Thick amber, Halo rose)
                    v_tot = np.hypot(self._data_x[inb], self._data_y[inb])
                    c_r = np.where(v_tot < 50.0, 0.36, np.where(v_tot < GALACTIC_HALO_KMS, 1.00, 1.00))
                    c_g = np.where(v_tot < 50.0, 0.68, np.where(v_tot < GALACTIC_HALO_KMS, 0.68, 0.28))
                    c_b = np.where(v_tot < 50.0, 1.00, np.where(v_tot < GALACTIC_HALO_KMS, 0.20, 0.48))
                    sum_r = np.bincount(flat_pos, weights=c_r, minlength=pw * ph).reshape(ph, pw)
                    sum_g = np.bincount(flat_pos, weights=c_g, minlength=pw * ph).reshape(ph, pw)
                    sum_b = np.bincount(flat_pos, weights=c_b, minlength=pw * ph).reshape(ph, pw)
                    nz = counts > 0
                    d_norm = np.log1p(counts) / max(1.2, float(np.log1p(np.percentile(counts[nz], 99.0))))
                    d_norm = np.clip(d_norm, 0.0, 1.0)
                    gain = np.where(nz, 0.50 + 0.50 * np.power(d_norm, 0.60), 0.0)
                    avg_r = np.where(nz, sum_r / np.maximum(counts, 1.0), 0.0)
                    avg_g = np.where(nz, sum_g / np.maximum(counts, 1.0), 0.0)
                    avg_b = np.where(nz, sum_b / np.maximum(counts, 1.0), 0.0)
                    buf[:, :, 2] = np.clip(11.0 + avg_r * gain * 244.0, 0, 255).astype(np.uint8)
                    buf[:, :, 1] = np.clip(17.0 + avg_g * gain * 238.0, 0, 255).astype(np.uint8)
                    buf[:, :, 0] = np.clip(28.0 + avg_b * gain * 227.0, 0, 255).astype(np.uint8)

        # Copy into QImage safely (keep ownership of bytes via .copy())
        raw_bytes = buf.tobytes()
        img = QImage(raw_bytes, pw, ph, pw * 4, QImage.Format.Format_RGB32).copy()
        self._bg_img = img

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def resizeEvent(self, event: QResizeEvent) -> None:
        self._bg_key = None
        super().resizeEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        painter.fillRect(self.rect(), QColor(12, 18, 30))
        rect = self._plot_rect()

        # Vector-drawn statistical charts (Paket 3: AVR & Vertical Z-Height Profile)
        if self.plot_type == "avr":
            if self._data_cat_len != len(self.catalog.stars):
                self._rebuild_data_cache()
            self._paint_avr_chart(painter, rect)
            painter.end()
            return
        if self.plot_type == "zprofile":
            if self._data_cat_len != len(self.catalog.stars):
                self._rebuild_data_cache()
            self._paint_zprofile_chart(painter, rect)
            painter.end()
            return

        self._ensure_bg_image(rect)

        # 1. Background rasterized plot
        if self._bg_img is not None:
            painter.drawImage(rect, self._bg_img)

        # 2. Grid lines, guides, contours (clipped to plot rect)
        painter.save()
        painter.setClipRect(rect)
        self._draw_grid_and_guides(painter, rect)
        self._draw_overlays(painter, rect)

        # Active selection rectangle (data coords or live drag)
        if self._dragging:
            r_drag = QRectF(self._drag_start, self._drag_cur).normalized().intersected(rect)
            painter.setPen(QPen(QColor(56, 224, 255, 230), 1.4, Qt.PenStyle.DashLine))
            painter.setBrush(QColor(56, 224, 255, 36))
            painter.drawRect(r_drag)
        elif self._selection_rect_data is not None:
            x0, x1, y0, y1 = self._selection_rect_data
            px, py = self._data_to_px(np.array([x0, x1]), np.array([y0, y1]), rect)
            r_sel = QRectF(QPointF(float(px[0]), float(py[0])), QPointF(float(px[1]), float(py[1]))).normalized()
            painter.setPen(QPen(QColor(56, 224, 255, 210), 1.3, Qt.PenStyle.DashLine))
            painter.setBrush(QColor(56, 224, 255, 22))
            painter.drawRect(r_sel)
        painter.restore()

        # 3. Frame, axes, ticks & titles
        painter.setPen(QPen(QColor(52, 82, 122), 1.1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)
        self._draw_axes_and_title(painter, rect)
        painter.end()

    def _paint_avr_chart(self, painter: QPainter, rect: QRectF) -> None:
        """Draw Age-Velocity-Dispersion Relation (AVR): sigma_3D & sigma_W per spectral class."""
        is_de = get_language() == "de"
        painter.fillRect(rect, QColor(11, 17, 28))

        # Title
        painter.setFont(self._font_title)
        painter.setPen(QColor(135, 212, 255))
        painter.drawText(QRectF(rect.left(), 3.0, rect.width(), 22.0), Qt.AlignmentFlag.AlignCenter, tr("diag_title_avr"))

        rows = self._avr_rows
        if not rows:
            painter.setFont(self._font_axis)
            painter.setPen(QColor(150, 170, 195))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "—")
            return

        y_max = max(60.0, math.ceil(max(r.sigma_3d for r in rows) / 10.0) * 10.0 + 5.0)

        # Horizontal grid lines & Y ticks
        painter.setFont(self._font_axis)
        step_y = 10.0 if y_max <= 70.0 else 20.0
        yv = 0.0
        while yv <= y_max + 0.1:
            py = rect.bottom() - (yv / y_max) * rect.height()
            painter.setPen(QPen(QColor(46, 70, 104, 110), 0.8, Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(rect.left(), py), QPointF(rect.right(), py))
            painter.setPen(QColor(175, 198, 224))
            painter.drawLine(QPointF(rect.left() - 4, py), QPointF(rect.left(), py))
            painter.drawText(QRectF(2, py - 7, rect.left() - 8, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{int(yv)}")
            yv += step_y

        # Grouped bars per spectral class (young -> old)
        n_cls = len(rows)
        slot_w = rect.width() / float(max(1, n_cls))
        bar_w = max(5.0, min(22.0, slot_w * 0.34))
        gap = max(2.0, bar_w * 0.16)
        trend_pts: List[QPointF] = []

        for k, r in enumerate(rows):
            cx = rect.left() + (k + 0.5) * slot_w
            h3d = (r.sigma_3d / y_max) * rect.height()
            hw = (r.sigma_w / y_max) * rect.height()
            x3d = cx - bar_w - gap * 0.5
            xw = cx + gap * 0.5
            y3d = rect.bottom() - h3d
            yw = rect.bottom() - hw

            # sigma_3D bar (cyan-sky)
            painter.setPen(QPen(QColor(125, 220, 255, 220), 0.9))
            painter.setBrush(QColor(42, 168, 238, 195))
            painter.drawRoundedRect(QRectF(x3d, y3d, bar_w, h3d), 2.5, 2.5)

            # sigma_W bar (warm amber)
            painter.setPen(QPen(QColor(255, 200, 95, 220), 0.9))
            painter.setBrush(QColor(245, 158, 11, 195))
            painter.drawRoundedRect(QRectF(xw, yw, bar_w, hw), 2.5, 2.5)

            trend_pts.append(QPointF(x3d + bar_w * 0.5, y3d))

            # Value label above sigma_3D bar
            painter.setFont(self._font_axis)
            painter.setPen(QColor(186, 232, 255))
            painter.drawText(QRectF(cx - slot_w * 0.5, y3d - 14.0, slot_w, 13.0), Qt.AlignmentFlag.AlignCenter, fmt_float(r.sigma_3d, 1))

            # Class label + count beneath X axis
            painter.setFont(self._font_lbl)
            painter.setPen(QColor(220, 235, 252))
            painter.drawText(QRectF(cx - slot_w * 0.5, rect.bottom() + 3.0, slot_w, 14.0), Qt.AlignmentFlag.AlignCenter, r.spectral_class)
            if not self.compact:
                painter.setFont(self._font_axis)
                painter.setPen(QColor(135, 160, 192))
                painter.drawText(QRectF(cx - slot_w * 0.5, rect.bottom() + 16.0, slot_w, 13.0), Qt.AlignmentFlag.AlignCenter, f"n={r.count}")

        # Connecting trend curve across sigma_3D tops
        if len(trend_pts) >= 2:
            painter.setPen(QPen(QColor(110, 245, 210, 220), 1.8))
            for k in range(len(trend_pts) - 1):
                painter.drawLine(trend_pts[k], trend_pts[k + 1])
            painter.setBrush(QColor(110, 245, 210))
            for pt in trend_pts:
                painter.drawEllipse(pt, 3.0, 3.0)

        # Inline legend top-left
        lx, ly = rect.left() + 10.0, rect.top() + 8.0
        painter.setPen(QPen(QColor(52, 82, 122, 180), 0.9))
        painter.setBrush(QColor(10, 16, 28, 205))
        leg_w = 195.0 if not self.compact else 160.0
        painter.drawRoundedRect(QRectF(lx, ly, leg_w, 34.0), 5.0, 5.0)
        painter.setFont(self._font_axis)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(42, 168, 238))
        painter.drawRect(QRectF(lx + 8.0, ly + 7.0, 10.0, 8.0))
        painter.setPen(QColor(215, 232, 250))
        painter.drawText(QPointF(lx + 23.0, ly + 15.0), "σ₃D (3D-Streuung, km/s)" if is_de else "σ₃D (3D dispersion, km/s)")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(245, 158, 11))
        painter.drawRect(QRectF(lx + 8.0, ly + 21.0, 10.0, 8.0))
        painter.setPen(QColor(245, 215, 155))
        painter.drawText(QPointF(lx + 23.0, ly + 29.0), "σW (Vertikal zur Ebene)" if is_de else "σW (Vertical to plane)")

        # Frame & axis titles
        painter.setPen(QPen(QColor(52, 82, 122), 1.1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)
        painter.setFont(self._font_axis)
        painter.setPen(QColor(175, 198, 224))
        painter.drawText(QRectF(rect.left(), self.height() - 14, rect.width(), 13), Qt.AlignmentFlag.AlignCenter, "Spektralklasse (jung → alt)" if is_de else "Spectral Class (young → old)")
        painter.save()
        painter.translate(12, rect.center().y())
        painter.rotate(-90)
        painter.drawText(QRectF(-65, -8, 130, 16), Qt.AlignmentFlag.AlignCenter, "σ (km/s)")
        painter.restore()

    def _paint_zprofile_chart(self, painter: QPainter, rect: QRectF) -> None:
        """Draw volume-corrected vertical density rho(Z)/mean for Young (O-F) vs. Older (G-M) stars."""
        is_de = get_language() == "de"
        unit_ly = "Lj" if is_de else "ly"
        painter.fillRect(rect, QColor(11, 17, 28))

        painter.setFont(self._font_title)
        painter.setPen(QColor(135, 212, 255))
        painter.drawText(QRectF(rect.left(), 3.0, rect.width(), 22.0), Qt.AlignmentFlag.AlignCenter, tr("diag_title_zprof"))

        zp = self._z_profile
        if zp is None or not zp.bins:
            return

        z_min = zp.bins[0].z_min_ly
        z_max = zp.bins[-1].z_max_ly
        y_max = max(1.45, max(max(b.young_density_rel, b.old_density_rel) for b in zp.bins) * 1.18)

        def _zx(zv: float) -> float:
            return rect.left() + ((zv - z_min) / max(1e-6, z_max - z_min)) * rect.width()

        def _zy(rv: float) -> float:
            return rect.bottom() - (rv / y_max) * rect.height()

        # Grid lines
        painter.setFont(self._font_axis)
        for rv in (0.0, 0.5, 1.0, 1.5):
            if rv > y_max + 0.01:
                continue
            py = _zy(rv)
            painter.setPen(QPen(QColor(46, 70, 104, 130 if abs(rv - 1.0) > 0.01 else 190), 0.9, Qt.PenStyle.DotLine if abs(rv - 1.0) > 0.01 else Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(rect.left(), py), QPointF(rect.right(), py))
            painter.setPen(QColor(175, 198, 224))
            painter.drawLine(QPointF(rect.left() - 4, py), QPointF(rect.left(), py))
            painter.drawText(QRectF(2, py - 7, rect.left() - 8, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, fmt_float(rv, 1) + "×")

        # Vertical reference lines: Galactic Midplane (~ -65 ly) and Sun (Z = 0)
        z_midp = zp.sun_midplane_z_ly
        if z_min < z_midp < z_max:
            px_m = _zx(z_midp)
            painter.setPen(QPen(QColor(255, 130, 110, 185), 1.2, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(px_m, rect.top()), QPointF(px_m, rect.bottom()))
            painter.setPen(QColor(255, 155, 130))
            painter.drawText(QPointF(px_m + 4.0, rect.top() + 14.0), "Gal. Ebene" if is_de else "Gal. Midplane")
        px_0 = _zx(0.0)
        painter.setPen(QPen(QColor(255, 224, 110, 170), 1.1, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(px_0, rect.top()), QPointF(px_0, rect.bottom()))
        painter.setPen(QColor(255, 228, 128))
        painter.drawText(QPointF(px_0 + 4.0, rect.top() + 14.0), "☀ Sonne" if is_de else "☀ Sun")

        # Translucent histogram bars for Young stars (O/B/A/F)
        pts_y: List[QPointF] = []
        pts_o: List[QPointF] = []
        for b in zp.bins:
            x0, x1 = _zx(b.z_min_ly), _zx(b.z_max_ly)
            xm = _zx(b.z_mid_ly)
            yy = _zy(b.young_density_rel)
            yo = _zy(b.old_density_rel)
            painter.setPen(QPen(QColor(56, 189, 248, 95), 0.7))
            painter.setBrush(QColor(56, 189, 248, 52))
            painter.drawRect(QRectF(x0 + 1.0, yy, max(2.0, x1 - x0 - 2.0), rect.bottom() - yy))
            pts_y.append(QPointF(xm, yy))
            pts_o.append(QPointF(xm, yo))

        # Older stars curve (amber)
        painter.setPen(QPen(QColor(251, 191, 36, 235), 2.1, Qt.PenStyle.DashLine))
        for k in range(len(pts_o) - 1):
            painter.drawLine(pts_o[k], pts_o[k + 1])
        painter.setBrush(QColor(251, 191, 36))
        painter.setPen(Qt.PenStyle.NoPen)
        for pt in pts_o:
            painter.drawEllipse(pt, 3.0, 3.0)

        # Young stars curve (vivid cyan)
        painter.setPen(QPen(QColor(56, 220, 255, 245), 2.3))
        for k in range(len(pts_y) - 1):
            painter.drawLine(pts_y[k], pts_y[k + 1])
        painter.setBrush(QColor(125, 238, 255))
        painter.setPen(Qt.PenStyle.NoPen)
        for pt in pts_y:
            painter.drawEllipse(pt, 3.4, 3.4)

        # Inline legend bottom-left
        lx, ly = rect.left() + 8.0, rect.bottom() - 44.0
        leg_w = 235.0 if not self.compact else 198.0
        painter.setPen(QPen(QColor(52, 82, 122, 180), 0.9))
        painter.setBrush(QColor(10, 16, 28, 212))
        painter.drawRoundedRect(QRectF(lx, ly, leg_w, 36.0), 5.0, 5.0)
        painter.setFont(self._font_axis)
        painter.setPen(QPen(QColor(56, 220, 255), 2.2))
        painter.drawLine(QPointF(lx + 8.0, ly + 11.0), QPointF(lx + 24.0, ly + 11.0))
        painter.setPen(QColor(186, 232, 255))
        painter.drawText(QPointF(lx + 29.0, ly + 15.0), f"{'Jung O–F' if is_de else 'Young O–F'} (n={fmt_int(zp.young_total)})")
        painter.setPen(QPen(QColor(251, 191, 36), 2.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(lx + 8.0, ly + 26.0), QPointF(lx + 24.0, ly + 26.0))
        painter.setPen(QColor(252, 224, 145))
        painter.drawText(QPointF(lx + 29.0, ly + 30.0), f"{'Alt G–M (M≤12)' if is_de else 'Old G–M (M≤12)'} (n={fmt_int(zp.old_total)})")

        # X ticks & Frame
        painter.setPen(QPen(QColor(52, 82, 122), 1.1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)
        painter.setPen(QColor(175, 198, 224))
        tick_step = 50 if (z_max - z_min) >= 220 else 40
        tz = -int(z_max // tick_step) * tick_step
        while tz <= z_max + 1:
            px = _zx(float(tz))
            if rect.left() <= px <= rect.right():
                painter.drawLine(QPointF(px, rect.bottom()), QPointF(px, rect.bottom() + 4))
                painter.drawText(QRectF(px - 22, rect.bottom() + 5, 44, 13), Qt.AlignmentFlag.AlignCenter, f"{tz:+d}" if tz != 0 else "0")
            tz += tick_step

        x_lbl = f"Galaktische Höhe Z ({unit_ly}: Süd ← 0 → Nord, R ≤ {int(round(zp.radius_ly))} {unit_ly})" if is_de else f"Galactic Height Z ({unit_ly}: South ← 0 → North, R ≤ {int(round(zp.radius_ly))} {unit_ly})"
        painter.drawText(QRectF(rect.left(), self.height() - 15, rect.width(), 14), Qt.AlignmentFlag.AlignCenter, x_lbl)
        painter.save()
        painter.translate(12, rect.center().y())
        painter.rotate(-90)
        painter.drawText(QRectF(-70, -8, 140, 16), Qt.AlignmentFlag.AlignCenter, "ρ(Z) / Øρ (Vol.-korr.)" if is_de else "ρ(Z) / mean (vol-corr)")
        painter.restore()

    def _draw_grid_and_guides(self, painter: QPainter, rect: QRectF) -> None:
        is_de = get_language() == "de"
        grid_pen = QPen(QColor(46, 70, 104, 110), 0.8, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)

        if self.plot_type == "hrd":
            for xv, _lbl in self._hrd_x_ticks(rect):
                px, _ = self._data_to_px(np.array([xv]), np.array([0.0]), rect)
                painter.drawLine(QPointF(float(px[0]), rect.top()), QPointF(float(px[0]), rect.bottom()))
            for yv in self._hrd_y_ticks():
                _, py = self._data_to_px(np.array([0.0]), np.array([yv]), rect)
                painter.drawLine(QPointF(rect.left(), float(py[0])), QPointF(rect.right(), float(py[0])))

            if self.show_guides:
                painter.setFont(self._font_lbl)
                # positions: main sequence, red giants, white dwarfs, supergiants
                pos = {
                    "bprp": ((1.15, 4.6), (1.75, 0.2), (-0.65, 16.6), (1.6, -4.5)),
                    "grp": ((0.62, 4.6), (0.85, 0.2), (-0.40, 17.2), (0.8, -4.5)),
                    "derived": ((math.log10(4700.0), 0.1), (math.log10(3800.0), 2.2), (math.log10(12000.0), -3.9),
                                (math.log10(5200.0), 4.2)),
                }[self.hrd_mode]
                names = (
                    ("Hauptreihe" if is_de else "Main Sequence", QColor(145, 205, 255, 195)),
                    ("Rote Riesen" if is_de else "Red Giants", QColor(255, 175, 115, 215)),
                    ("Weiße Zwerge" if is_de else "White Dwarfs", QColor(150, 232, 255, 215)),
                    ("Überriesen" if is_de else "Supergiants", QColor(255, 130, 120, 225)),
                )
                y_lo, y_hi = sorted((self._hrd_top, self._hrd_bottom))
                for (lx, ly), (txt, col) in zip(pos, names):
                    if not y_lo <= ly <= y_hi:
                        continue
                    px, py = self._data_to_px(np.array([lx]), np.array([ly]), rect)
                    painter.setPen(col)
                    painter.drawText(QPointF(float(px[0]), float(py[0])), txt)

        elif self.plot_type == "uv":
            for uv_v in (-100, -50, 0, 50, 100):
                px, _ = self._data_to_px(np.array([float(uv_v)]), np.array([0.0]), rect)
                painter.drawLine(QPointF(float(px[0]), rect.top()), QPointF(float(px[0]), rect.bottom()))
            for vv in (-100, -50, 0, 50):
                _, py = self._data_to_px(np.array([0.0]), np.array([float(vv)]), rect)
                painter.drawLine(QPointF(rect.left(), float(py[0])), QPointF(rect.right(), float(py[0])))
            # Origin crosshair (Sun at 0,0)
            ox, oy = self._data_to_px(np.array([0.0]), np.array([0.0]), rect)
            painter.setPen(QPen(QColor(110, 155, 210, 120), 0.9, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(float(ox[0]), rect.top()), QPointF(float(ox[0]), rect.bottom()))
            painter.drawLine(QPointF(rect.left(), float(oy[0])), QPointF(rect.right(), float(oy[0])))

        else:  # toomre
            for vv in (-200, -150, -100, -50, 0, 50):
                px, _ = self._data_to_px(np.array([float(vv)]), np.array([0.0]), rect)
                painter.drawLine(QPointF(float(px[0]), rect.top()), QPointF(float(px[0]), rect.bottom()))
            for uwv in (50, 100, 150, 200):
                _, py = self._data_to_px(np.array([0.0]), np.array([float(uwv)]), rect)
                painter.drawLine(QPointF(rect.left(), float(py[0])), QPointF(rect.right(), float(py[0])))

            if self.show_guides:
                # Concentric constant-speed arcs: 50 (Thin), 180 (Halo) km/s
                cx_arr, cy_arr = self._data_to_px(np.array([0.0]), np.array([0.0]), rect)
                cx, cy = float(cx_arr[0]), float(cy_arr[0])
                px_per_v = rect.width() / (TOOMRE_V_MAX - TOOMRE_V_MIN)
                px_per_uw = rect.height() / (TOOMRE_UW_MAX - TOOMRE_UW_MIN)
                arcs = [
                    (50.0, QColor(96, 180, 255, 200), "50 km/s", "Dünne Scheibe" if is_de else "Thin Disk"),
                            (GALACTIC_HALO_KMS, QColor(255, 86, 128, 190), "180 km/s", "Galaktischer Halo" if is_de else "Galactic Halo"),
                ]
                painter.setFont(self._font_lbl)
                for spd, qcol, spd_lbl, pop_lbl in arcs:
                    rx = spd * px_per_v
                    ry = spd * px_per_uw
                    painter.setPen(QPen(qcol, 1.25, Qt.PenStyle.DashLine))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(QPointF(cx, cy), rx, ry)
                    # Put label cleanly along upper-left arc
                    ang = math.radians(122.0)
                    lx = cx + math.cos(ang) * rx - 22.0
                    ly = cy - math.sin(ang) * ry - 4.0
                    painter.setPen(qcol)
                    painter.drawText(QPointF(lx, ly), f"{spd_lbl}")

                # Population titles
                tx1, ty1 = self._data_to_px(np.array([-52.0]), np.array([44.0]), rect)
                painter.setPen(QColor(145, 210, 255, 225))
                painter.drawText(QPointF(float(tx1[0]), float(ty1[0])), "Dünne" if (is_de and self.compact) else ("Dünne Scheibe" if is_de else "Thin Disk"))
                tx2, ty2 = self._data_to_px(np.array([-108.0]), np.array([70.0]), rect)
                painter.setPen(QColor(255, 205, 115, 225))
                painter.drawText(QPointF(float(tx2[0]), float(ty2[0])), "Dicke Scheibe" if is_de else "Thick Disk")
                tx3, ty3 = self._data_to_px(np.array([-225.0]), np.array([168.0]), rect)
                painter.setPen(QColor(255, 118, 152, 235))
                painter.drawText(QPointF(float(tx3[0]), float(ty3[0])), "Galaktischer Halo" if is_de else "Galactic Halo")

    def _draw_overlays(self, painter: QPainter, rect: QRectF) -> None:
        if self._data_idx.size == 0:
            return

        # 1. Exoplanet host stars (crisp amber-gold open rings so they stay distinct from stream fills)
        if self.show_exoplanets:
            exo_m = self.catalog.has_exo_mask[self._data_idx]
            if np.any(exo_m):
                ex, ey = self._data_to_px(self._data_x[exo_m], self._data_y[exo_m], rect)
                painter.setPen(QPen(QColor(251, 191, 36, 215), 1.05))
                painter.setBrush(QColor(251, 191, 36, 48))
                rad = 2.1 if self.compact else 2.6
                for x0, y0 in zip(ex, ey):
                    painter.drawEllipse(QPointF(float(x0), float(y0)), rad, rad)

        # 2. Active 3D stream / selection highlight synced live with GL widget!
        st_map = self.gl_widget.highlight_stream_colors
        if self.show_active_stream and st_map:
            # Map global index -> position in _data_idx
            # Fast lookup table
            n_tot = len(self.catalog.stars)
            in_hl = np.zeros(n_tot, dtype=bool)
            for gi in st_map.keys():
                if 0 <= gi < n_tot:
                    in_hl[gi] = True
            hl_local = np.where(in_hl[self._data_idx])[0]
            if hl_local.size > 0:
                hx, hy = self._data_to_px(self._data_x[hl_local], self._data_y[hl_local], rect)
                rad = 2.4 if self.compact else 3.2
                painter.setPen(QPen(QColor(10, 15, 24, 150), 0.6))
                # Cap individual painter calls at 3500 for smooth 60 FPS even on huge selections
                step = max(1, int(hl_local.size // 3500))
                for k in range(0, hl_local.size, step):
                    gi = int(self._data_idx[hl_local[k]])
                    r, g, b = st_map[gi]
                    painter.setBrush(QColor(int(r * 255), int(g * 255), int(b * 255), 235))
                    painter.drawEllipse(QPointF(float(hx[k]), float(hy[k])), rad, rad)

        # 2b. High-contrast red moving-group boundaries with distinct line styles in (U, V) plane
        if self.plot_type == "uv" and self.show_guides:
            self._draw_uv_red_group_guides(painter, rect)

        # 3. Sun reference marker (gold)
        sun_i = self.catalog.star_index_map.get("sun", 0)
        sun_pos = np.where(self._data_idx == sun_i)[0]
        if sun_pos.size > 0:
            k = int(sun_pos[0])
            sx, sy = self._data_to_px(np.array([self._data_x[k]]), np.array([self._data_y[k]]), rect)
            painter.setPen(QPen(QColor(255, 224, 102), 1.4))
            painter.setBrush(QColor(255, 232, 130, 180))
            painter.drawEllipse(QPointF(float(sx[0]), float(sy[0])), 4.0, 4.0)

        # 4. Currently selected star in 3D (glowing cyan crosshair + label)
        sel_id = self.gl_widget.selected_id
        if sel_id:
            sel_gi = self.catalog.star_index_map.get(sel_id, -1)
            sel_pos = np.where(self._data_idx == sel_gi)[0]
            if sel_pos.size > 0:
                k = int(sel_pos[0])
                sx_a, sy_a = self._data_to_px(np.array([self._data_x[k]]), np.array([self._data_y[k]]), rect)
                sx, sy = float(sx_a[0]), float(sy_a[0])
                painter.setPen(QPen(QColor(56, 232, 255, 135), 1.0, Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(rect.left(), sy), QPointF(rect.right(), sy))
                painter.drawLine(QPointF(sx, rect.top()), QPointF(sx, rect.bottom()))
                painter.setPen(QPen(QColor(56, 232, 255), 2.0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(sx, sy), 6.2, 6.2)

                star = self.catalog.stars[sel_gi]
                nm = star.display_name(get_language())
                painter.setFont(self._font_lbl)
                lx = sx + 9.0 if sx < rect.right() - 110 else sx - 105.0
                ly = sy - 8.0 if sy > rect.top() + 22 else sy + 16.0
                painter.setPen(QColor(8, 12, 20, 220))
                painter.drawText(QPointF(lx + 1, ly + 1), nm)
                painter.setPen(QColor(115, 244, 255))
                painter.drawText(QPointF(lx, ly), nm)

    def _draw_uv_red_group_guides(self, painter: QPainter, rect: QRectF) -> None:
        """Draw (U, V) moving-group boundaries & labels in high-contrast red with distinct line styles."""
        is_de = get_language() == "de"
        px_per_u = rect.width() / (UV_U_MAX - UV_U_MIN)
        px_per_v = rect.height() / (UV_V_MAX - UV_V_MIN)

        red_line = QColor(255, 62, 62, 240)
        red_text = QColor(255, 86, 86)
        shadow = QColor(8, 12, 20, 230)

        # Distinct pen style per group: (label, dx_px, dy_px, pen_style, custom_dashes)
        group_specs = [
            ("hyades", "Hyaden" if is_de else "Hyades", -54, -12, Qt.PenStyle.SolidLine, None),
            ("pleiades", "Plejaden" if is_de else "Pleiades", 12, 16, Qt.PenStyle.DashLine, None),
            ("ursa_major", "Ursa Maj.", 14, -12, Qt.PenStyle.DotLine, None),
            ("coma_ber", "Coma", -44, -16, Qt.PenStyle.DashDotLine, None),
            ("beta_pic", "β Pic", -58, 6, Qt.PenStyle.CustomDashLine, [2.0, 3.0]),
            ("ab_dor", "AB Dor", 10, 22, Qt.PenStyle.CustomDashLine, [7.0, 2.5, 1.5, 2.5]),
            ("hercules", "Herkules" if is_de else "Hercules", -62, 24, Qt.PenStyle.DashDotDotLine, None),
            ("arcturus", "Arcturus", 16, 4, Qt.PenStyle.CustomDashLine, [9.0, 4.0]),
        ]
        by_id = {p.group_id: p for p in KNOWN_MOVING_GROUPS if p.uvw_kms is not None}

        painter.setFont(self._font_lbl)
        for gid, txt, dx, dy, pstyle, pattern in group_specs:
            p = by_id.get(gid)
            if p is None or p.uvw_kms is None:
                continue
            cx_a, cy_a = self._data_to_px(np.array([p.uvw_kms[0]]), np.array([p.uvw_kms[1]]), rect)
            cx, cy = float(cx_a[0]), float(cy_a[0])
            rx = p.radius_kms * px_per_u
            ry = p.radius_kms * px_per_v

            pen = QPen(red_line, 1.55 if self.compact else 1.85, pstyle)
            if pattern is not None:
                pen.setDashPattern(pattern)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), rx, ry)

            # Label with dark shadow for crisp readability over dense bright core
            tx = cx + dx
            ty = cy + dy
            painter.setPen(shadow)
            painter.drawText(QPointF(tx + 1.0, ty + 1.0), txt)
            painter.drawText(QPointF(tx - 1.0, ty), txt)
            painter.setPen(red_text)
            painter.drawText(QPointF(tx, ty), txt)

        # The halo is defined by |v_LSR| >= 180 km/s (3D) and has no centre in (U, V); at W = 0 its
        # boundary would be a circle of 180 km/s around the LSR, which lies outside the plotted range.
        halo_txt = (
            f"Halo: ≥ {GALACTIC_HALO_KMS:.0f} km/s (außerhalb)" if is_de
            else f"Halo: ≥ {GALACTIC_HALO_KMS:.0f} km/s (off-scale)"
        )

        # Compact line-style key in lower-left corner (full-size window) so every pattern is unmistakable
        if not self.compact and rect.width() >= 280.0:
            row_h = 14.0
            painter.setFont(self._font_axis)
            fm = painter.fontMetrics()
            box_w = max(104.0, 46.0 + max(fm.horizontalAdvance(s[1]) for s in group_specs), 14.0 + fm.horizontalAdvance(halo_txt))
            box_h = 10.0 + (len(group_specs) + 1) * row_h
            bx = rect.left() + 8.0
            by = rect.bottom() - box_h - 8.0
            painter.setPen(QPen(QColor(90, 45, 55, 175), 0.9))
            painter.setBrush(QColor(10, 15, 26, 205))
            painter.drawRoundedRect(QRectF(bx, by, box_w, box_h), 5.0, 5.0)
            painter.setFont(self._font_axis)
            for idx, (_gid, txt, _dx, _dy, pstyle, pattern) in enumerate(group_specs):
                ry_i = by + 11.0 + idx * row_h
                pen = QPen(red_line, 1.7, pstyle)
                if pattern is not None:
                    pen.setDashPattern(pattern)
                painter.setPen(pen)
                painter.drawLine(QPointF(bx + 7.0, ry_i - 3.0), QPointF(bx + 32.0, ry_i - 3.0))
                painter.setPen(red_text)
                painter.drawText(QPointF(bx + 38.0, ry_i + 1.0), txt)
            painter.setPen(red_text)
            painter.drawText(QPointF(bx + 7.0, by + 11.0 + len(group_specs) * row_h + 1.0), halo_txt)

    def _draw_axes_and_title(self, painter: QPainter, rect: QRectF) -> None:
        is_de = get_language() == "de"
        painter.setFont(self._font_title)
        painter.setPen(QColor(135, 212, 255))

        if self.plot_type == "hrd":
            title = tr(f"diag_title_hrd_{self.hrd_mode}")
        elif self.plot_type == "uv":
            title = tr("diag_title_uv")
        else:
            title = tr("diag_title_toomre")
        painter.drawText(QRectF(rect.left(), 3.0, rect.width(), 22.0), Qt.AlignmentFlag.AlignCenter, title)

        painter.setFont(self._font_axis)
        painter.setPen(QColor(175, 198, 224))

        if self.plot_type == "hrd":
            for xv, lbl in self._hrd_x_ticks(rect):
                px, _ = self._data_to_px(np.array([xv]), np.array([0.0]), rect)
                x0 = float(px[0])
                painter.drawLine(QPointF(x0, rect.bottom()), QPointF(x0, rect.bottom() + 4))
                painter.drawText(QRectF(x0 - 18, rect.bottom() + 5, 36, 13), Qt.AlignmentFlag.AlignCenter, lbl)
            if self.hrd_mode == "derived":
                # Top spectral class labels
                last_sp_x = -1e9
                for t_k, sp in [(35000, "O"), (17000, "B"), (8800, "A"), (6600, "F"), (5600, "G"), (4400, "K"), (3100, "M"), (1700, "L/T"), (550, "Y")]:
                    px, _ = self._data_to_px(np.array([math.log10(float(t_k))]), np.array([0.0]), rect)
                    x0 = float(px[0])
                    if x0 < rect.left() + 6 or x0 > rect.right() - 6 or x0 - last_sp_x < 18.0:
                        continue
                    last_sp_x = x0
                    painter.setPen(QColor(150, 185, 220))
                    painter.drawText(QRectF(x0 - 12, rect.top() - 14, 24, 13), Qt.AlignmentFlag.AlignCenter, sp)
            painter.setPen(QColor(175, 198, 224))
            for yv in self._hrd_y_ticks():
                _, py = self._data_to_px(np.array([0.0]), np.array([yv]), rect)
                y0 = float(py[0])
                painter.drawLine(QPointF(rect.left() - 4, y0), QPointF(rect.left(), y0))
                painter.drawText(QRectF(2, y0 - 7, rect.left() - 8, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{int(round(yv))}".replace("-", "−"))
            x_lbl = {"bprp": "G_BP − G_RP (mag)", "grp": "G − G_RP (mag)", "derived": "T_eff (K)"}[self.hrd_mode]
            y_lbl = "log L / L☉" if self.hrd_mode == "derived" else "M_G (mag)"
            painter.drawText(QRectF(rect.left(), self.height() - 15, rect.width(), 14), Qt.AlignmentFlag.AlignCenter, x_lbl)
            painter.save()
            painter.translate(12, rect.center().y())
            painter.rotate(-90)
            painter.drawText(QRectF(-45, -8, 90, 16), Qt.AlignmentFlag.AlignCenter, y_lbl)
            painter.restore()
            if self.show_guides:  # method and completeness, inside the plot
                note = tr(
                    "diag_note_hrd_short" if self.compact and self.hrd_mode == "derived" else f"diag_note_hrd_{self.hrd_mode}",
                    n=fmt_int(int(self._data_idx.size)), m=fmt_int(self._hrd_omitted),
                )
                box = QRectF(rect.left() + 6, rect.top() + 4, rect.width() - 12, 60)
                painter.setPen(QColor(150, 175, 205, 220))
                painter.drawText(box, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, note)

        elif self.plot_type == "uv":
            for u_v in (-100, -50, 0, 50, 100):
                px, _ = self._data_to_px(np.array([float(u_v)]), np.array([0.0]), rect)
                x0 = float(px[0])
                painter.drawLine(QPointF(x0, rect.bottom()), QPointF(x0, rect.bottom() + 4))
                painter.drawText(QRectF(x0 - 18, rect.bottom() + 5, 36, 13), Qt.AlignmentFlag.AlignCenter, f"{u_v}")
            for v_v in (-100, -50, 0, 50):
                _, py = self._data_to_px(np.array([0.0]), np.array([float(v_v)]), rect)
                y0 = float(py[0])
                painter.drawLine(QPointF(rect.left() - 4, y0), QPointF(rect.left(), y0))
                painter.drawText(QRectF(2, y0 - 7, rect.left() - 8, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{v_v}")
            x_lbl = "U (km/s → Gal. Zentrum)" if is_de else "U (km/s → Gal. Center)"
            painter.drawText(QRectF(rect.left(), self.height() - 15, rect.width(), 14), Qt.AlignmentFlag.AlignCenter, x_lbl)
            painter.save()
            painter.translate(12, rect.center().y())
            painter.rotate(-90)
            painter.drawText(QRectF(-55, -8, 110, 16), Qt.AlignmentFlag.AlignCenter, "V (km/s)")
            painter.restore()

        else:  # toomre
            for v_v in (-200, -150, -100, -50, 0, 50):
                px, _ = self._data_to_px(np.array([float(v_v)]), np.array([0.0]), rect)
                x0 = float(px[0])
                painter.drawLine(QPointF(x0, rect.bottom()), QPointF(x0, rect.bottom() + 4))
                painter.drawText(QRectF(x0 - 18, rect.bottom() + 5, 36, 13), Qt.AlignmentFlag.AlignCenter, f"{v_v}")
            for uw_v in (0, 50, 100, 150, 200):
                _, py = self._data_to_px(np.array([0.0]), np.array([float(uw_v)]), rect)
                y0 = float(py[0])
                painter.drawLine(QPointF(rect.left() - 4, y0), QPointF(rect.left(), y0))
                painter.drawText(QRectF(2, y0 - 7, rect.left() - 8, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{uw_v}")
            painter.drawText(QRectF(rect.left(), self.height() - 15, rect.width(), 14), Qt.AlignmentFlag.AlignCenter, "V_LSR (km/s)")
            painter.save()
            painter.translate(12, rect.center().y())
            painter.rotate(-90)
            painter.drawText(QRectF(-65, -8, 130, 16), Qt.AlignmentFlag.AlignCenter, "√(U²+W²) (km/s)")
            painter.restore()

    # ------------------------------------------------------------------
    # Mouse interaction (Click -> 3D focus; Drag Box -> 3D highlight)
    # ------------------------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.plot_type in ("avr", "zprofile"):
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._selection_rect_data = None
            self.gl_widget.clear_stream_highlight()
            self.selection_applied.emit(0, "")
            self.update()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            if self._plot_rect().contains(pos):
                self._dragging = True
                self._drag_start = pos
                self._drag_cur = pos
                self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        rect = self._plot_rect()
        if self._dragging:
            self._drag_cur = pos
            self.update()
            return
        if rect.contains(pos):
            if self.plot_type == "avr" and self._avr_rows:
                slot = rect.width() / float(len(self._avr_rows))
                k = max(0, min(len(self._avr_rows) - 1, int((pos.x() - rect.left()) / max(1.0, slot))))
                r = self._avr_rows[k]
                info = (
                    f"{r.spectral_class} (n={fmt_int(r.count)})  |  "
                    f"σ₃D = {fmt_float(r.sigma_3d, 1)} km/s  |  "
                    f"σU={fmt_float(r.sigma_u, 1)}, σV={fmt_float(r.sigma_v, 1)}, σW={fmt_float(r.sigma_w, 1)}"
                )
                self.hover_info_changed.emit(info)
                return
            if self.plot_type == "zprofile" and self._z_profile and self._z_profile.bins:
                bins = self._z_profile.bins
                frac = (pos.x() - rect.left()) / max(1.0, rect.width())
                k = max(0, min(len(bins) - 1, int(frac * len(bins))))
                b = bins[k]
                is_de = get_language() == "de"
                u = "Lj" if is_de else "ly"
                info = (
                    f"Z = {b.z_min_ly:+.0f}..{b.z_max_ly:+.0f} {u}  |  "
                    f"{'Jung O–F' if is_de else 'Young O–F'}: {fmt_float(b.young_density_rel, 2)}× (n={b.young_count})  |  "
                    f"{'Alt G–M' if is_de else 'Old G–M'}: {fmt_float(b.old_density_rel, 2)}× (n={b.old_count})"
                )
                self.hover_info_changed.emit(info)
                return
            dx, dy = self._px_to_data(pos.x(), pos.y(), rect)
            if self.plot_type == "hrd":
                if self.hrd_mode == "derived":
                    lum = 10.0 ** dy
                    lum_s = fmt_float(lum, 3) if lum >= 0.01 else fmt_float(lum, 6)
                    info = f"T_eff ≈ {fmt_int(int(round(10.0 ** dx)))} K  |  L ≈ {lum_s} L☉"
                else:
                    col = "BP−RP" if self.hrd_mode == "bprp" else "G−RP"
                    info = f"{col} ≈ {fmt_float(dx, 2)}  |  M_G ≈ {fmt_float(dy, 2)} mag"
            elif self.plot_type == "uv":
                info = f"U ≈ {fmt_float(dx, 1)} km/s  |  V ≈ {fmt_float(dy, 1)} km/s"
            else:
                v_tot = math.hypot(dx, dy)
                info = f"V_LSR ≈ {fmt_float(dx, 1)}  |  √(U²+W²) ≈ {fmt_float(dy, 1)}  |  |v| ≈ {fmt_float(v_tot, 1)} km/s"
            self.hover_info_changed.emit(info)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self._dragging:
            return
        self._dragging = False
        rect = self._plot_rect()
        p0 = self._drag_start
        p1 = event.position()
        dist_px = math.hypot(p1.x() - p0.x(), p1.y() - p0.y())

        if dist_px < 6.0:
            # Single click -> pick nearest star and focus in 3D!
            self._pick_nearest_star(p1.x(), p1.y(), rect)
        else:
            # Drag box -> highlight all stars in rectangle in 3D!
            r = QRectF(p0, p1).normalized().intersected(rect)
            if r.width() >= 4.0 and r.height() >= 4.0:
                x_a, y_a = self._px_to_data(r.left(), r.top(), rect)
                x_b, y_b = self._px_to_data(r.right(), r.bottom(), rect)
                xmin, xmax = min(x_a, x_b), max(x_a, x_b)
                ymin, ymax = min(y_a, y_b), max(y_a, y_b)
                self._selection_rect_data = (xmin, xmax, ymin, ymax)
                self._apply_box_selection_3d(xmin, xmax, ymin, ymax)
        self.update()

    def _pick_nearest_star(self, mx: float, my: float, rect: QRectF) -> None:
        if self._data_idx.size == 0:
            return
        px, py = self._data_to_px(self._data_x, self._data_y, rect)
        d2 = (px - mx) ** 2 + (py - my) ** 2
        best_loc = int(np.argmin(d2))
        if d2[best_loc] <= 16.0 ** 2:
            gi = int(self._data_idx[best_loc])
            star = self.catalog.stars[gi]
            self.gl_widget.focus_on_star(star.star_id, animate=True)

    def _apply_box_selection_3d(self, xmin: float, xmax: float, ymin: float, ymax: float) -> None:
        if self._data_idx.size == 0:
            return
        m = (self._data_x >= xmin) & (self._data_x <= xmax) & (self._data_y >= ymin) & (self._data_y <= ymax)
        sel_gi = self._data_idx[m]
        if sel_gi.size == 0:
            self.gl_widget.clear_stream_highlight()
            self.selection_applied.emit(0, "")
            return

        # Vivid cyan-gold selection color (or true spectral color if HRD)
        accent = (0.24, 0.90, 1.00) if self.plot_type != "toomre" else (1.00, 0.42, 0.56)
        cmap: Dict[int, Tuple[float, float, float]] = {}
        if self.plot_type == "hrd":
            cols = self.catalog.colors_rgb[sel_gi]
            for gi, rgb in zip(sel_gi, cols):
                # Boost saturation slightly so selected HRD region pops in 3D
                cmap[int(gi)] = (
                    min(1.0, float(rgb[0]) * 0.72 + 0.28),
                    min(1.0, float(rgb[1]) * 0.78 + 0.22),
                    min(1.0, float(rgb[2]) * 0.85 + 0.15),
                )
        else:
            for gi in sel_gi:
                cmap[int(gi)] = accent

        show_vec = self.box_show_vectors and (self.plot_type in ("uv", "toomre"))
        self.gl_widget.set_stream_highlight(
            cmap,
            dim_field=self.box_dim_field,
            show_trails=show_vec and sel_gi.size <= 600,
            show_vectors=show_vec,
        )
        desc = tr("diag_sel_applied", n=fmt_int(int(sel_gi.size)))
        self.selection_applied.emit(int(sel_gi.size), desc)


def make_hrd_mode_combo() -> QComboBox:
    """Selector for the variant of the HR diagram (order of HRD_MODES)."""
    cmb = QComboBox()
    for mode in HRD_MODES:
        cmb.addItem(tr(f"diag_hrd_mode_{mode}"))
    cmb.setToolTip(tr("diag_hrd_mode_tip"))
    return cmb


def retranslate_hrd_mode_combo(cmb: QComboBox) -> None:
    for i, mode in enumerate(HRD_MODES):
        cmb.setItemText(i, tr(f"diag_hrd_mode_{mode}"))
    cmb.setToolTip(tr("diag_hrd_mode_tip"))


class DiagramsDialog(QDialog):
    """Resizable non-modal Astrophysics Diagrams Window (3-panel dashboard or single large plot)."""

    def __init__(
        self,
        catalog: LocalSpaceCatalog,
        gl_widget: LocalSpaceGLWidget,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.gl_widget = gl_widget
        self.setWindowTitle(tr("diag_win_title"))
        self.resize(1220, 680)
        self.setMinimumSize(780, 480)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        # Top toolbar: view mode buttons + options
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._mode_group = QButtonGroup(self)
        self._mode_btns: Dict[str, QPushButton] = {}
        for mid, k_lbl in [
            ("all", "diag_mode_all"),
            ("hrd", "diag_btn_hrd"),
            ("uv", "diag_btn_uv"),
            ("toomre", "diag_btn_toomre"),
            ("stats", "diag_mode_stats"),
            ("avr", "diag_btn_avr"),
            ("zprofile", "diag_btn_zprof"),
        ]:
            b = QPushButton(tr(k_lbl))
            b.setCheckable(True)
            if mid == "all":
                b.setChecked(True)
            b.setStyleSheet("padding: 4px 8px; font-size: 8.4pt;")
            self._mode_group.addButton(b)
            b.clicked.connect(lambda _=False, m=mid: self._set_layout_mode(m))
            bar.addWidget(b)
            self._mode_btns[mid] = b

        bar.addSpacing(12)
        self.chk_exo = QCheckBox(tr("diag_chk_exo"))
        self.chk_exo.setChecked(True)
        self.chk_exo.toggled.connect(self._sync_plot_flags)
        bar.addWidget(self.chk_exo)

        self.chk_stream = QCheckBox(tr("diag_chk_stream"))
        self.chk_stream.setChecked(True)
        self.chk_stream.toggled.connect(self._sync_plot_flags)
        bar.addWidget(self.chk_stream)

        self.chk_guides = QCheckBox(tr("diag_chk_guides"))
        self.chk_guides.setChecked(True)
        self.chk_guides.toggled.connect(self._sync_plot_flags)
        bar.addWidget(self.chk_guides)

        bar.addStretch()
        self.btn_screenshot = QPushButton(tr("diag_btn_shot"))
        self.btn_screenshot.setStyleSheet("padding: 4px 8px; font-size: 8.4pt;")
        self.btn_screenshot.clicked.connect(self._save_diagram_screenshot)
        bar.addWidget(self.btn_screenshot)

        self.btn_clear = QPushButton(tr("btn_enc_clear"))
        self.btn_clear.clicked.connect(self._clear_all_selections)
        bar.addWidget(self.btn_clear)
        root.addLayout(bar)

        # Variant of the HR diagram
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.lbl_hrd_mode = QLabel(tr("diag_lbl_hrd_mode"))
        self.cmb_hrd = make_hrd_mode_combo()
        self.cmb_hrd.currentIndexChanged.connect(lambda i: self.plot_hrd.set_hrd_mode(HRD_MODES[max(0, i)]))
        row2.addWidget(self.lbl_hrd_mode)
        row2.addWidget(self.cmb_hrd)
        row2.addStretch()
        root.addLayout(row2)

        # 5-panel splitter (3 scatter diagrams + 2 disk statistics charts)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.plot_hrd = AstrophysicsPlotWidget(catalog, gl_widget, "hrd", compact=False, parent=self)
        self.plot_uv = AstrophysicsPlotWidget(catalog, gl_widget, "uv", compact=False, parent=self)
        self.plot_toomre = AstrophysicsPlotWidget(catalog, gl_widget, "toomre", compact=False, parent=self)
        self.plot_avr = AstrophysicsPlotWidget(catalog, gl_widget, "avr", compact=False, parent=self)
        self.plot_zprof = AstrophysicsPlotWidget(catalog, gl_widget, "zprofile", compact=False, parent=self)
        self._plots = [self.plot_hrd, self.plot_uv, self.plot_toomre, self.plot_avr, self.plot_zprof]
        for p in self._plots:
            self.splitter.addWidget(p)
            p.hover_info_changed.connect(self._on_hover_info)
            p.selection_applied.connect(self._on_selection_applied)
        self.plot_avr.setVisible(False)
        self.plot_zprof.setVisible(False)
        self.splitter.setSizes([410, 400, 400, 0, 0])
        root.addWidget(self.splitter, 1)

        # Bottom hint & readout row
        foot = QHBoxLayout()
        self.lbl_hint = QLabel(tr("diag_hint"))
        self.lbl_hint.setStyleSheet("color: #93c5fd; font-size: 8.3pt;")
        foot.addWidget(self.lbl_hint, 1)
        self.lbl_readout = QLabel("")
        self.lbl_readout.setStyleSheet("color: #cbd5e1; font-size: 8.3pt; font-weight: 600;")
        foot.addWidget(self.lbl_readout)
        root.addLayout(foot)

    def _set_layout_mode(self, mode: str) -> None:
        self.cmb_hrd.setEnabled(mode in ("all", "hrd"))
        self.plot_hrd.setVisible(mode in ("all", "hrd"))
        self.plot_uv.setVisible(mode in ("all", "uv"))
        self.plot_toomre.setVisible(mode in ("all", "toomre"))
        self.plot_avr.setVisible(mode in ("stats", "avr"))
        self.plot_zprof.setVisible(mode in ("stats", "zprofile"))
        if mode == "all":
            self.splitter.setSizes([410, 400, 400, 0, 0])
        elif mode == "stats":
            self.splitter.setSizes([0, 0, 0, 600, 600])

    def _sync_plot_flags(self) -> None:
        for p in self._plots:
            p.show_exoplanets = self.chk_exo.isChecked()
            p.show_active_stream = self.chk_stream.isChecked()
            p.show_guides = self.chk_guides.isChecked()
            p.update()

    def _save_diagram_screenshot(self) -> None:
        """Save the visible diagram display area (splitter canvas) as a PNG image."""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        shots_dir = self.catalog.data_dir.parent / "screenshots"
        try:
            shots_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        default_path = str(shots_dir / f"local_space_diagrams_{ts}.png")
        path, _ = QFileDialog.getSaveFileName(self, tr("diag_shot_title"), default_path, "PNG (*.png)")
        if path:
            pix = self.splitter.grab()
            pix.save(path, "PNG")
            self.lbl_readout.setText(tr("diag_shot_saved", path=path))

    def _clear_all_selections(self) -> None:
        for p in self._plots:
            p.clear_box_rect()
        self.gl_widget.clear_stream_highlight()
        self.lbl_readout.setText("")

    def _on_hover_info(self, text: str) -> None:
        self.lbl_readout.setText(text)

    def _on_selection_applied(self, count: int, desc: str) -> None:
        self.lbl_readout.setText(desc if count > 0 else "")
        self.refresh_overlays()

    def refresh_overlays(self) -> None:
        for p in self._plots:
            p.update()

    def invalidate_catalog(self) -> None:
        for p in self._plots:
            p.invalidate_catalog()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("diag_win_title"))
        for mid, k_lbl in [
            ("all", "diag_mode_all"),
            ("hrd", "diag_btn_hrd"),
            ("uv", "diag_btn_uv"),
            ("toomre", "diag_btn_toomre"),
            ("stats", "diag_mode_stats"),
            ("avr", "diag_btn_avr"),
            ("zprofile", "diag_btn_zprof"),
        ]:
            self._mode_btns[mid].setText(tr(k_lbl))
        self.lbl_hrd_mode.setText(tr("diag_lbl_hrd_mode"))
        retranslate_hrd_mode_combo(self.cmb_hrd)
        self.chk_exo.setText(tr("diag_chk_exo"))
        self.chk_stream.setText(tr("diag_chk_stream"))
        self.chk_guides.setText(tr("diag_chk_guides"))
        self.btn_screenshot.setText(tr("diag_btn_shot"))
        self.btn_clear.setText(tr("btn_enc_clear"))
        self.lbl_hint.setText(tr("diag_hint"))
        self.refresh_overlays()
