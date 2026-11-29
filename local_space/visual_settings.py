"""Customizable visual display settings (colors, line widths, JSON profile save/load)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Tuple

ColorRGB = Tuple[float, float, float]

# Integer divisors of 360 degrees available for Galactic Grid radial spoke spacing
GRID_ANGLE_DIVISORS: Tuple[int, ...] = (
    5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
)


def sanitize_grid_angle_deg(val: int, default: int = 30) -> int:
    try:
        iv = int(round(float(val)))
    except (TypeError, ValueError):
        return default
    if iv in GRID_ANGLE_DIVISORS:
        return iv
    # Pick closest valid integer divisor of 360
    return min(GRID_ANGLE_DIVISORS, key=lambda d: abs(d - iv))


def rgb_to_hex(rgb: ColorRGB) -> str:
    r = max(0, min(255, int(round(rgb[0] * 255))))
    g = max(0, min(255, int(round(rgb[1] * 255))))
    b = max(0, min(255, int(round(rgb[2] * 255))))
    return f"#{r:02x}{g:02x}{b:02x}"


def hex_to_rgb(hex_str: str, fallback: ColorRGB = (0.3, 0.6, 0.9)) -> ColorRGB:
    s = (hex_str or "").strip().lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)
    except ValueError:
        return fallback


@dataclass
class VisualSettings:
    """User-customizable colors, widths, and style options for the 3D Local Space viewport."""

    grid_color_rgb: ColorRGB = (0.24, 0.52, 0.85)
    grid_line_width: float = 1.0
    grid_radial_step_ly: float = 25.0
    grid_angle_step_deg: int = 30
    grid_surface_color_rgb: ColorRGB = (1.0, 1.0, 1.0)
    grid_surface_transparency: int = 95
    shell_color_rgb: ColorRGB = (0.22, 0.45, 0.78)
    shell_line_width: float = 1.0
    stem_color_rgb: ColorRGB = (0.32, 0.56, 0.82)
    stem_line_width: float = 1.0
    trail_color_rgb: ColorRGB = (0.35, 0.78, 1.00)
    trail_line_width: float = 1.5
    trail_selected_color_rgb: ColorRGB = (1.00, 0.82, 0.25)
    vector_color_rgb: ColorRGB = (0.98, 0.58, 0.26)
    vector_line_width: float = 1.4
    exo_ring_color_rgb: ColorRGB = (0.18, 0.92, 0.72)
    exo_ring_line_width: float = 1.6
    selection_color_rgb: ColorRGB = (0.30, 0.90, 1.00)
    bg_color_rgb: ColorRGB = (0.012, 0.016, 0.030)

    def copy(self) -> "VisualSettings":
        return VisualSettings(
            grid_color_rgb=tuple(self.grid_color_rgb),
            grid_line_width=float(self.grid_line_width),
            grid_radial_step_ly=float(self.grid_radial_step_ly),
            grid_angle_step_deg=int(self.grid_angle_step_deg),
            grid_surface_color_rgb=tuple(self.grid_surface_color_rgb),
            grid_surface_transparency=int(self.grid_surface_transparency),
            shell_color_rgb=tuple(self.shell_color_rgb),
            shell_line_width=float(self.shell_line_width),
            stem_color_rgb=tuple(self.stem_color_rgb),
            stem_line_width=float(self.stem_line_width),
            trail_color_rgb=tuple(self.trail_color_rgb),
            trail_line_width=float(self.trail_line_width),
            trail_selected_color_rgb=tuple(self.trail_selected_color_rgb),
            vector_color_rgb=tuple(self.vector_color_rgb),
            vector_line_width=float(self.vector_line_width),
            exo_ring_color_rgb=tuple(self.exo_ring_color_rgb),
            exo_ring_line_width=float(self.exo_ring_line_width),
            selection_color_rgb=tuple(self.selection_color_rgb),
            bg_color_rgb=tuple(self.bg_color_rgb),
        )

    def to_dict(self) -> Dict:
        return {
            "grid_color": rgb_to_hex(self.grid_color_rgb),
            "grid_line_width": self.grid_line_width,
            "grid_radial_step_ly": self.grid_radial_step_ly,
            "grid_angle_step_deg": int(self.grid_angle_step_deg),
            "grid_surface_color": rgb_to_hex(self.grid_surface_color_rgb),
            "grid_surface_transparency": int(self.grid_surface_transparency),
            "shell_color": rgb_to_hex(self.shell_color_rgb),
            "shell_line_width": self.shell_line_width,
            "stem_color": rgb_to_hex(self.stem_color_rgb),
            "stem_line_width": self.stem_line_width,
            "trail_color": rgb_to_hex(self.trail_color_rgb),
            "trail_line_width": self.trail_line_width,
            "trail_selected_color": rgb_to_hex(self.trail_selected_color_rgb),
            "vector_color": rgb_to_hex(self.vector_color_rgb),
            "vector_line_width": self.vector_line_width,
            "exo_ring_color": rgb_to_hex(self.exo_ring_color_rgb),
            "exo_ring_line_width": self.exo_ring_line_width,
            "selection_color": rgb_to_hex(self.selection_color_rgb),
            "bg_color": rgb_to_hex(self.bg_color_rgb),
        }

    @classmethod
    def from_dict(cls, d: Dict) -> "VisualSettings":
        base = cls()
        if not isinstance(d, dict):
            return base
        base.grid_color_rgb = hex_to_rgb(d.get("grid_color", ""), base.grid_color_rgb)
        base.grid_line_width = max(0.5, min(5.0, float(d.get("grid_line_width", base.grid_line_width))))
        base.grid_radial_step_ly = max(5.0, min(150.0, float(d.get("grid_radial_step_ly", base.grid_radial_step_ly))))
        base.grid_angle_step_deg = sanitize_grid_angle_deg(d.get("grid_angle_step_deg", base.grid_angle_step_deg), 30)
        base.grid_surface_color_rgb = hex_to_rgb(d.get("grid_surface_color", ""), base.grid_surface_color_rgb)
        base.grid_surface_transparency = max(0, min(100, int(round(float(d.get("grid_surface_transparency", base.grid_surface_transparency))))))
        base.shell_color_rgb = hex_to_rgb(d.get("shell_color", ""), base.shell_color_rgb)
        base.shell_line_width = max(0.5, min(5.0, float(d.get("shell_line_width", base.shell_line_width))))
        base.stem_color_rgb = hex_to_rgb(d.get("stem_color", ""), base.stem_color_rgb)
        base.stem_line_width = max(0.5, min(5.0, float(d.get("stem_line_width", base.stem_line_width))))
        base.trail_color_rgb = hex_to_rgb(d.get("trail_color", ""), base.trail_color_rgb)
        base.trail_line_width = max(0.5, min(5.0, float(d.get("trail_line_width", base.trail_line_width))))
        base.trail_selected_color_rgb = hex_to_rgb(d.get("trail_selected_color", ""), base.trail_selected_color_rgb)
        base.vector_color_rgb = hex_to_rgb(d.get("vector_color", ""), base.vector_color_rgb)
        base.vector_line_width = max(0.5, min(5.0, float(d.get("vector_line_width", base.vector_line_width))))
        base.exo_ring_color_rgb = hex_to_rgb(d.get("exo_ring_color", ""), base.exo_ring_color_rgb)
        base.exo_ring_line_width = max(0.5, min(5.0, float(d.get("exo_ring_line_width", base.exo_ring_line_width))))
        base.selection_color_rgb = hex_to_rgb(d.get("selection_color", ""), base.selection_color_rgb)
        base.bg_color_rgb = hex_to_rgb(d.get("bg_color", ""), base.bg_color_rgb)
        return base

    def save_json(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load_json(cls, path: Path) -> "VisualSettings":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
