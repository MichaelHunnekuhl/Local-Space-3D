"""Hardware-accelerated 3D OpenGL viewport (PySide6 QOpenGLWidget) for Local Stellar Space."""

from __future__ import annotations

import ctypes
import math
import time
from typing import Callable, Dict, List, Optional, Set, Tuple
import numpy as np
import OpenGL

OpenGL.ERROR_CHECKING = False
OpenGL.ERROR_LOGGING = False

from OpenGL.GL import (
    GL_ARRAY_BUFFER,
    GL_BGRA,
    GL_BLEND,
    GL_COLOR_ATTACHMENT0,
    GL_COLOR_BUFFER_BIT,
    GL_COMPILE_STATUS,
    GL_DEPTH_BUFFER_BIT,
    GL_DEPTH_TEST,
    GL_DRAW_FRAMEBUFFER,
    GL_DYNAMIC_DRAW,
    GL_ELEMENT_ARRAY_BUFFER,
    GL_FALSE,
    GL_FLOAT,
    GL_FRAGMENT_SHADER,
    GL_FRAMEBUFFER,
    GL_LINE_LOOP,
    GL_LINE_SMOOTH,
    GL_LINE_SMOOTH_HINT,
    GL_LINE_STRIP,
    GL_LINES,
    GL_LINK_STATUS,
    GL_NEAREST,
    GL_NICEST,
    GL_ONE,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_PACK_ALIGNMENT,
    GL_PIXEL_PACK_BUFFER,
    GL_POINTS,
    GL_PROGRAM_POINT_SIZE,
    GL_READ_FRAMEBUFFER,
    GL_READ_ONLY,
    GL_RENDERBUFFER,
    GL_RGBA8,
    GL_SAMPLES,
    GL_SRC_ALPHA,
    GL_STATIC_DRAW,
    GL_STREAM_READ,
    GL_TRIANGLE_FAN,
    GL_TRIANGLES,
    GL_TRUE,
    GL_UNSIGNED_BYTE,
    GL_UNSIGNED_INT,
    GL_VERTEX_SHADER,
    glAttachShader,
    glBindAttribLocation,
    glBindBuffer,
    glBindFramebuffer,
    glBindRenderbuffer,
    glBlendFunc,
    glBlitFramebuffer,
    glBufferData,
    glClear,
    glClearColor,
    glColorMask,
    glCompileShader,
    glCreateProgram,
    glCreateShader,
    glDeleteBuffers,
    glDeleteFramebuffers,
    glDeleteProgram,
    glDeleteRenderbuffers,
    glDeleteShader,
    glDepthMask,
    glDisable,
    glDisableVertexAttribArray,
    glDrawArrays,
    glDrawElements,
    glEnable,
    glEnableVertexAttribArray,
    glFramebufferRenderbuffer,
    glGenBuffers,
    glGenFramebuffers,
    glGenRenderbuffers,
    glGetIntegerv,
    glGetProgramInfoLog,
    glGetProgramiv,
    glGetShaderInfoLog,
    glGetShaderiv,
    glGetUniformLocation,
    glHint,
    glLineWidth,
    glLinkProgram,
    glMapBuffer,
    glPixelStorei,
    glReadPixels,
    glRenderbufferStorage,
    glShaderSource,
    glUniform1f,
    glUniform1i,
    glUniform3f,
    glUniform4f,
    glUniformMatrix4fv,
    glUnmapBuffer,
    glUseProgram,
    glVertexAttribPointer,
    glViewport,
)
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QWidget

from .analysis import (
    BH_CANDIDATE_MIN_MASS,
    COLOR_MODES,
    NS_CANDIDATE_MIN_MASS,
    PROGENITOR_MODES,
    classify_remnant_candidates,
    compute_color_mode_rgb,
)
from .astrometry import SPECTRAL_CLASSES, teff_to_rgb
from .camera import SpaceCamera
from .catalog import SPECTRAL_TO_IDX, LocalSpaceCatalog, StarRecord
from .i18n import fmt_float, fmt_int, fmt_year, get_language, tr
from .spacemouse import SpaceMouseController, SpaceMouseState
from .visual_settings import VisualSettings


# =============================================================================
# GLSL 120 Shaders (broad Windows driver compatibility + QPainter safety)
# =============================================================================
# Batched perspective billboard shader for local 3D stars:
# Distinct limb-darkened photosphere core + spectral corona halo + subtle diffraction spikes
STAR_QUAD_VERT_SRC = """
#version 120
attribute vec3 a_center;
attribute vec2 a_corner;
attribute vec3 a_color;
attribute float a_radius;
attribute float a_meta;   // encoded: frac = brightness boost (0..1), floor = style (0=normal, 1=giant, 2=wd)

uniform mat4 u_vp;
uniform vec3 u_cam_pos;
uniform vec3 u_cam_right;
uniform vec3 u_cam_up;
uniform float u_size_mult;
uniform float u_min_ang_rad;

varying vec2 v_uv;
varying vec3 v_color;
varying float v_meta;

void main() {
    vec3 to_star = a_center - u_cam_pos;
    float dist = max(length(to_star), 0.05);

    // Physical/luminosity world radius with delicate angular floor so distant dwarfs stay crisp
    float base_r = a_radius * u_size_mult;
    float floor_r = dist * u_min_ang_rad * (0.45 + 0.95 * clamp(a_radius * 2.2, 0.10, 1.5));
    float final_r = max(base_r, floor_r);

    // Quad extends to 2.4x photosphere radius to hold rich spectral corona halo without excess overdraw
    float quad_half = final_r * 2.4;
    vec3 wp = a_center + (u_cam_right * a_corner.x + u_cam_up * a_corner.y) * quad_half;

    v_uv = a_corner;
    v_color = a_color;
    v_meta = a_meta;
    gl_Position = u_vp * vec4(wp, 1.0);
}
"""

STAR_QUAD_FRAG_SRC = """
#version 120
varying vec2 v_uv;
varying vec3 v_color;
varying float v_meta;

uniform float u_glow_strength;
uniform float u_time;
uniform int u_show_symbols;

void main() {
    float r = length(v_uv);
    if (r > 1.0) discard;

    // Style codes: 0=main-sequence/brown-dwarf, 1=bright O/B/A/F, 2=Red Giant (RG),
    //              3=White Dwarf (D), 4=Neutron Star (NS)
    float style = floor(v_meta + 0.001);
    float bright = fract(v_meta);

    // Style 3: White Dwarf (D) — compact brilliant ice-cyan core + diamond classification symbol
    if (style > 2.5 && style < 3.5) {
        float disk = 1.0 - smoothstep(0.16, 0.26, r);
        float halo = exp(-r * 5.2) * (1.0 - r) * 0.55 * u_glow_strength;
        float sym = 0.0;
        if (u_show_symbols == 1) {
            float d_manh = abs(v_uv.x) + abs(v_uv.y);
            sym = (1.0 - smoothstep(0.03, 0.075, abs(d_manh - 0.64))) * 0.88;
        }
        vec3 core_col = mix(v_color, vec3(1.0, 1.0, 1.0), 0.72);
        vec3 sym_col = vec3(0.56, 0.90, 1.00);
        vec3 col = mix(v_color, core_col, disk);
        col = mix(col, sym_col, clamp(sym, 0.0, 1.0));
        float alpha = clamp(disk * 0.98 + halo * 0.65 + sym * 0.90, 0.0, 1.0);
        if (alpha < 0.015) discard;
        gl_FragColor = vec4(col, alpha);
        return;
    }

    // Style 4: Neutron Star (NS) — electric violet-cyan core + pulsar ring + twin magnetic beams
    if (style > 3.5) {
        float pulse = 0.82 + 0.18 * sin(u_time * 6.0);
        float disk = 1.0 - smoothstep(0.14, 0.22, r);
        float halo = exp(-r * 4.5) * (1.0 - r) * 0.65 * u_glow_strength * pulse;
        float sym = 0.0;
        if (u_show_symbols == 1) {
            float ring = 1.0 - smoothstep(0.028, 0.065, abs(r - 0.44));
            // Diagonal bipolar pulsar jet beams at 45 deg
            float along = (v_uv.x + v_uv.y) * 0.70710678;
            float perp = abs(v_uv.x - v_uv.y) * 0.70710678;
            float beam = (1.0 - smoothstep(0.025, 0.075, perp)) * smoothstep(0.32, 0.46, abs(along)) * (1.0 - smoothstep(0.75, 0.98, abs(along)));
            sym = max(ring * 0.90, beam * 0.95 * pulse);
        }
        vec3 core_col = vec3(0.95, 0.92, 1.00);
        vec3 sym_col = vec3(0.76, 0.62, 1.00);
        vec3 col = mix(v_color * 1.15, core_col, disk);
        col = mix(col, sym_col, clamp(sym, 0.0, 1.0));
        float alpha = clamp(disk * 0.99 + halo * 0.72 + sym * 0.92, 0.0, 1.0);
        if (alpha < 0.015) discard;
        gl_FragColor = vec4(col, alpha);
        return;
    }

    // Standard stars (0, 1) and Red Giants (2)
    float core_r = (style > 1.5) ? 0.42 : 0.36;
    float disk = 1.0 - smoothstep(core_r - 0.10, core_r + 0.03, r);
    float mu = sqrt(max(0.0, 1.0 - clamp(r / core_r, 0.0, 1.0) * clamp(r / core_r, 0.0, 1.0)));
    // Preserve deep reddish hue for Red Giants (less white center wash)
    float center_white = (style > 1.5) ? 0.24 : 0.44;
    vec3 core_col = mix(v_color * 1.08, vec3(1.0, 0.97, 0.93), pow(mu, 1.7) * center_white);

    float halo_decay = (style > 1.5) ? 3.1 : 3.8;
    float halo = exp(-r * halo_decay) * (1.0 - r) * (0.62 + 0.32 * bright) * u_glow_strength;

    // Subtle 4-point diffraction spikes for bright O/B/A/F stars (1) and Red Giants (2)
    float spike = 0.0;
    if (style > 0.5) {
        float sx = exp(-abs(v_uv.y) * 28.0) * exp(-abs(v_uv.x) * 3.8);
        float sy = exp(-abs(v_uv.x) * 28.0) * exp(-abs(v_uv.y) * 3.8);
        spike = (sx + sy) * 0.36 * u_glow_strength * (1.0 - r);
    }

    // Subtle warm outer classification ring for Red Giants (RG) when symbols enabled
    float rg_ring = 0.0;
    if (style > 1.5 && u_show_symbols == 1) {
        rg_ring = (1.0 - smoothstep(0.022, 0.055, abs(r - 0.72))) * 0.58;
    }

    vec3 col = mix(v_color * (1.05 + 0.30 * bright), core_col, disk);
    col += v_color * (spike * 0.85 + rg_ring * 0.95);
    float alpha = clamp(disk * 0.98 + halo * 0.74 + spike * 0.82 + rg_ring * 0.75, 0.0, 1.0);
    if (alpha < 0.015) discard;
    gl_FragColor = vec4(col, alpha);
}
"""

# 3D animated photosphere sphere shader (used for close-up / focused star & Sun)
STAR_SPHERE_VERT_SRC = """
#version 120
attribute vec3 a_pos;
attribute vec3 a_normal;

uniform mat4 u_mvp;
uniform mat4 u_model;

varying vec3 v_local;
varying vec3 v_world_pos;
varying vec3 v_world_normal;

void main() {
    v_local = a_pos;
    vec4 wp = u_model * vec4(a_pos, 1.0);
    v_world_pos = wp.xyz;
    v_world_normal = normalize((u_model * vec4(a_normal, 0.0)).xyz);
    gl_Position = u_mvp * vec4(a_pos, 1.0);
}
"""

STAR_SPHERE_FRAG_SRC = """
#version 120
varying vec3 v_local;
varying vec3 v_world_pos;
varying vec3 v_world_normal;

uniform vec3 u_cam_pos;
uniform vec3 u_color;
uniform float u_time;

float hash3(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float star_noise3(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash3(i + vec3(0.0, 0.0, 0.0));
    float n100 = hash3(i + vec3(1.0, 0.0, 0.0));
    float n010 = hash3(i + vec3(0.0, 1.0, 0.0));
    float n110 = hash3(i + vec3(1.0, 1.0, 0.0));
    float n001 = hash3(i + vec3(0.0, 0.0, 1.0));
    float n101 = hash3(i + vec3(1.0, 0.0, 1.0));
    float n011 = hash3(i + vec3(0.0, 1.0, 1.0));
    float n111 = hash3(i + vec3(1.0, 1.0, 1.0));
    return mix(
        mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y),
        mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y),
        f.z
    );
}

void main() {
    vec3 N = normalize(v_world_normal);
    vec3 V = normalize(u_cam_pos - v_world_pos);
    float ndotv = clamp(dot(N, V), 0.0, 1.0);

    // Subtle animated stellar convection granulation
    vec3 p = normalize(v_local) * 6.5 + vec3(u_time * 0.08, -u_time * 0.05, u_time * 0.06);
    float g = star_noise3(p) * 0.65 + star_noise3(p * 2.2) * 0.35;
    float gran = 0.88 + 0.26 * g;

    vec3 limb_col = u_color * 0.85;
    vec3 center_col = mix(u_color, vec3(1.0, 0.99, 0.96), 0.52);
    vec3 col = mix(limb_col, center_col, pow(ndotv, 0.55)) * gran * 1.15;
    gl_FragColor = vec4(col, 1.0);
}
"""

SIMPLE_VERT_SRC = """
#version 120
attribute vec3 a_pos;
attribute vec4 a_color;

uniform mat4 u_mvp;
uniform int u_use_vertex_color;
uniform vec4 u_solid_color;
uniform float u_point_size;

varying vec4 v_color;

void main() {
    v_color = (u_use_vertex_color == 1) ? vec4(a_color.rgb, a_color.a * u_solid_color.a) : u_solid_color;
    gl_PointSize = u_point_size;
    gl_Position = u_mvp * vec4(a_pos, 1.0);
}
"""

SIMPLE_FRAG_SRC = """
#version 120
varying vec4 v_color;
void main() {
    gl_FragColor = v_color;
}
"""

BG_STAR_VERT_SRC = """
#version 120
attribute vec3 a_pos;
attribute vec3 a_color;
attribute float a_size;

uniform mat4 u_mvp;
uniform float u_alpha;

varying vec3 v_color;
varying float v_alpha;

void main() {
    v_color = a_color;
    v_alpha = u_alpha;
    gl_PointSize = a_size;
    gl_Position = u_mvp * vec4(a_pos, 1.0);
}
"""

BG_STAR_FRAG_SRC = """
#version 120
varying vec3 v_color;
varying float v_alpha;

void main() {
    vec2 d = gl_PointCoord - vec2(0.5);
    float r = length(d) * 2.0;
    if (r > 1.0) discard;
    float a = exp(-r * r * 3.2) * v_alpha;
    gl_FragColor = vec4(v_color, a);
}
"""


def _compile_shader(src: str, shader_type: int) -> int:
    sh = glCreateShader(shader_type)
    glShaderSource(sh, src)
    glCompileShader(sh)
    if not glGetShaderiv(sh, GL_COMPILE_STATUS):
        log = glGetShaderInfoLog(sh)
        raise RuntimeError(f"OpenGL shader compile error: {log}")
    return sh


def _link_program(vert_src: str, frag_src: str, attrib_locs: Dict[int, str]) -> int:
    vs = _compile_shader(vert_src, GL_VERTEX_SHADER)
    fs = _compile_shader(frag_src, GL_FRAGMENT_SHADER)
    prog = glCreateProgram()
    glAttachShader(prog, vs)
    glAttachShader(prog, fs)
    for loc, name in attrib_locs.items():
        glBindAttribLocation(prog, loc, name)
    glLinkProgram(prog)
    if not glGetProgramiv(prog, GL_LINK_STATUS):
        log = glGetProgramInfoLog(prog)
        raise RuntimeError(f"OpenGL program link error: {log}")
    glDeleteShader(vs)
    glDeleteShader(fs)
    return prog


def _build_sphere_mesh(stacks: int = 24, slices: int = 36) -> Tuple[np.ndarray, np.ndarray]:
    verts = []
    indices = []
    for i in range(stacks + 1):
        phi = math.pi * i / stacks
        sp = math.sin(phi)
        cp = math.cos(phi)
        for j in range(slices + 1):
            theta = 2.0 * math.pi * j / slices
            x = sp * math.cos(theta)
            y = cp
            z = sp * math.sin(theta)
            verts.append((x, y, z, x, y, z))
    for i in range(stacks):
        for j in range(slices):
            a = i * (slices + 1) + j
            b = a + slices + 1
            c = a + 1
            d = b + 1
            indices.extend([a, b, c, c, b, d])
    return np.asarray(verts, dtype=np.float32), np.asarray(indices, dtype=np.uint32)


def _build_background_milky_way(count: int = 3200, radius: float = 4000.0) -> np.ndarray:
    """Procedural deep background sky with subtle Milky Way band aligned to the Galactic Plane (y=0)."""
    rng = np.random.default_rng(42026)
    n_band = int(count * 0.58)
    n_iso = count - n_band

    # Galactic band concentrated near y=0
    lon_b = rng.uniform(0.0, 2.0 * np.pi, n_band)
    lat_b = rng.normal(0.0, 0.16, n_band)
    lat_b = np.clip(lat_b, -1.4, 1.4)

    # Isotropic deep sky
    lon_i = rng.uniform(0.0, 2.0 * np.pi, n_iso)
    lat_i = np.arcsin(rng.uniform(-1.0, 1.0, n_iso))

    lon = np.concatenate([lon_b, lon_i])
    lat = np.concatenate([lat_b, lat_i])

    x = radius * np.cos(lat) * np.cos(lon)
    y = radius * np.sin(lat)
    z = -radius * np.cos(lat) * np.sin(lon)

    # Subtle cool blue-white / warm tint
    tint = rng.uniform(0.0, 1.0, count)
    bright = rng.uniform(0.18, 0.65, count) ** 1.3
    r = bright * (0.76 + 0.24 * tint)
    g = bright * (0.82 + 0.16 * tint)
    b = bright * (1.0 - 0.18 * tint)
    sz = rng.uniform(1.0, 2.1, count)

    verts = np.empty((count, 7), dtype=np.float32)
    verts[:, 0] = x
    verts[:, 1] = y
    verts[:, 2] = z
    verts[:, 3] = r
    verts[:, 4] = g
    verts[:, 5] = b
    verts[:, 6] = sz
    return verts


MAX_EPOCH_YEAR: float = 5_000_000.0  # time range of the user interface


class _HudLabelOverlay(QWidget):
    """Transparent raster overlay above QOpenGLWidget for crisp 2D labels, HUD, and spectral legend."""

    def __init__(self, gl_parent: "LocalSpaceGLWidget") -> None:
        super().__init__(gl_parent)
        self._gl = gl_parent
        self._cache_img: Optional[QImage] = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def get_overlay_snapshot(self) -> Optional[Tuple[bytes, int, int, int]]:
        if not (self._gl.show_labels or self._gl.show_hud or self._gl.show_spectral_legend):
            return None
        img = self._cache_img
        if img is None or img.isNull():
            return None
        h = img.height()
        bpl = img.bytesPerLine()
        raw = bytes(memoryview(img.constBits())[: h * bpl])
        return (raw, img.width(), h, bpl)

    def paintEvent(self, event: QPaintEvent) -> None:
        if not (self._gl.show_labels or self._gl.show_hud or self._gl.show_spectral_legend):
            self._cache_img = None
            return
        w = max(1, self.width())
        h = max(1, self.height())

        if self._gl._video_capture_active:
            dpr = max(1.0, float(self.devicePixelRatioF()))
            pw = max(1, int(round(w * dpr)))
            ph = max(1, int(round(h * dpr)))
            if self._cache_img is None or self._cache_img.width() != pw or self._cache_img.height() != ph:
                self._cache_img = QImage(pw, ph, QImage.Format.Format_ARGB32_Premultiplied)
                self._cache_img.setDevicePixelRatio(dpr)
            self._cache_img.fill(Qt.GlobalColor.transparent)

            cp = QPainter(self._cache_img)
            cp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cp.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            self._gl._paint_overlay_2d(cp, w, h)
            cp.end()

            painter = QPainter(self)
            painter.drawImage(0, 0, self._cache_img)
            painter.end()
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        self._gl._paint_overlay_2d(painter, w, h)
        painter.end()


class LocalSpaceGLWidget(QOpenGLWidget):
    """Interactive 3D OpenGL interstellar flight viewport with time evolution & PBO MP4 capture."""

    star_selected = Signal(str)
    star_focused = Signal(str)
    epoch_updated = Signal(float)
    stats_updated = Signal(float, float, str, int)  # fps, cam_dist_sun, focus_name, visible_count
    animation_state_changed = Signal(bool)
    camera_mode_changed = Signal(str)
    highlight_changed = Signal()

    def __init__(
        self,
        catalog: LocalSpaceCatalog,
        spacemouse: SpaceMouseController,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.spacemouse = spacemouse
        self.camera = SpaceCamera()
        self.visual_settings = VisualSettings()

        # Simulation epoch & animation
        self.current_year: float = 2026.0
        self.is_playing: bool = False
        self.sim_years_per_sec: float = 2000.0
        self.kinematics_mode: str = "linear"  # "linear" or "epicyclic"
        self.use_time_range: bool = False
        self.range_start_year: float = -100000.0
        self.range_end_year: float = 100000.0
        self.loop_range: bool = True

        # Selection & Focus
        self.focus_id: str = "sun"
        self.selected_id: str = "sun"

        # Star visibility filters & rendering controls
        self.star_color_mode: str = "spectral"  # "spectral", "speed", "population", "vertical_w", "stream"
        self.star_size_mode: str = "radius"  # "radius" or "luminosity"
        self.star_size_mult: float = 1.0
        self.star_glow_strength: float = 1.0
        self.max_distance_ly: float = 200.0
        self.max_app_mag: float = 19.0
        self.only_exoplanet_hosts: bool = False
        self.visible_spectral_classes: Set[str] = set(SPECTRAL_CLASSES)
        # Core-collapse & binary-interaction progenitor filter (NS / BH candidates)
        self.progenitor_filter_mode: str = "none"      # "none", "ns", "bh", "both"
        self.progenitor_isolate: bool = False          # False = highlight & dim field, True = show alone
        self.progenitor_include_binaries: bool = True  # Include interacting close binary channels

        # Overlays & visual toggles
        self.show_galactic_grid: bool = True
        self.show_distance_shells: bool = True
        self.show_height_stems: bool = False
        self.show_labels: bool = True
        self.show_exo_rings: bool = True
        self.show_exo_orbits: bool = True
        self.show_trails: bool = True
        self.trail_scope: str = "bright"  # "selected", "bright", "exo"
        self.trail_half_span_yr: float = 50000.0
        self.show_velocity_vectors: bool = False
        self.show_bg_sky: bool = True
        self.show_hud: bool = True
        self.show_spectral_legend: bool = True
        self.show_class_symbols: bool = True

        # Analysis highlights (Paket 1: Star-Star Encounters & Stellar Streams)
        # (idx_a, idx_b, year_min, min_dist_ly, min_dist_err_ly, year_min_err_yr, errors_measured)
        self.highlight_encounter: Optional[Tuple[int, int, float, float, float, float, bool]] = None
        self.highlight_stream_colors: Dict[int, Tuple[float, float, float]] = {}
        self.highlight_stream_dim_field: bool = True
        self.highlight_stream_show_trails: bool = True
        self.highlight_stream_show_vectors: bool = True
        self._analysis_dirty: bool = True
        self._enc_vbo: int = 0
        self._enc_verts: int = 0
        self._stream_trail_vbo: int = 0
        self._stream_trail_verts: int = 0
        self._stream_vec_vbo: int = 0
        self._stream_vec_verts: int = 0
        # Paket 3: 3D connecting lines for wide co-moving binaries & multiple systems
        self.highlight_binary_pairs: List[Tuple[int, int, int]] = []  # (idx_a, idx_b, multiplicity)
        self.highlight_binary_focus: Optional[Tuple[int, int, float, int]] = None  # (ia, ib, sep_ly, mult)
        self._binary_vbo: int = 0
        self._binary_verts: int = 0

        # Computed per-epoch positions & visible indices
        self.pos_gl = np.zeros((0, 3), dtype=np.float64)
        self.pos_gal = np.zeros((0, 3), dtype=np.float64)
        self.visible_indices = np.zeros(0, dtype=np.int32)
        self._positions_dirty: bool = True
        self._vbo_dirty: bool = True
        self._trails_dirty: bool = True
        self._last_pos_year: float = float("nan")
        self._last_vp = np.eye(4, dtype=np.float32)
        self._last_eye = np.zeros(3, dtype=np.float64)
        self._last_right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        self._last_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)

        # OpenGL resources
        self._gl_ready: bool = False
        self._star_quad_prog: int = 0
        self._sphere_prog: int = 0
        self._simple_prog: int = 0
        self._bg_prog: int = 0
        self._u_star_q: Dict[str, int] = {}
        self._u_sphere: Dict[str, int] = {}
        self._u_simple: Dict[str, int] = {}
        self._u_bg: Dict[str, int] = {}

        self._star_vbo: int = 0
        self._star_ibo: int = 0
        self._star_ibo_capacity: int = 0
        self._star_draw_count: int = 0
        self._sphere_vbo: int = 0
        self._sphere_ibo: int = 0
        self._sphere_index_count: int = 0
        self._bg_vbo: int = 0
        self._bg_count: int = 0
        self._dyn_vbo: int = 0
        self._trail_vbo: int = 0
        self._trail_line_verts: int = 0
        self._sel_trail_vbo: int = 0
        self._sel_trail_verts: int = 0

        # Double-buffered async OpenGL PBO video capture
        self._video_capture_active: bool = False
        self._video_capture_callback: Optional[
            Callable[[float, bytes, int, int, Optional[Tuple[bytes, int, int, int]]], None]
        ] = None
        self._video_capture_interval: float = 1.0 / 25.0
        self._video_next_capture_t: float = 0.0
        self._pbo_ids: List[int] = []
        self._pbo_resolve_fbo: int = 0
        self._pbo_resolve_rbo: int = 0
        self._pbo_size: Tuple[int, int] = (0, 0)
        self._pbo_idx: int = 0
        self._pbo_primed: bool = False
        self._pbo_pending_ts: List[float] = [0.0, 0.0]

        # Mouse & keyboard flight input
        self._last_mouse_pos: Optional[QPoint] = None
        self._press_pos: Optional[QPoint] = None
        self._mouse_button = Qt.MouseButton.NoButton
        self._mouse_moved: bool = False
        self._pressed_keys: Set[int] = set()
        self._shift_held: bool = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Fonts for 2D HUD & labels
        self._font_label_lg = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        self._font_label_sm = QFont("Segoe UI", 8)
        self._font_hud_title = QFont("Segoe UI", 10, QFont.Weight.Bold)
        self._font_hud_body = QFont("Segoe UI", 8.5)
        self._font_legend = QFont("Segoe UI", 8)

        # Overlay child widget
        self._overlay = _HudLabelOverlay(self)
        self._overlay.setGeometry(0, 0, self.width(), self.height())
        self._overlay.show()

        # Timing & 60 Hz tick
        self._t0 = time.perf_counter()
        self._last_frame_time = self._t0
        self._last_ui_notify = self._t0
        self._fps_accum_frames = 0
        self._fps_accum_time = 0.0
        self._current_fps = 60.0

        self._update_star_positions_and_filter()

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(16)
        self._tick_timer.timeout.connect(self._on_tick)
        self._tick_timer.start()

    # ------------------------------------------------------------------
    # Public control API
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self.update()
        if hasattr(self, "_overlay"):
            self._overlay.update()

    def mark_catalog_changed(self) -> None:
        self._positions_dirty = True
        self._vbo_dirty = True
        self._trails_dirty = True
        self._update_star_positions_and_filter()
        self.refresh()

    def mark_filter_changed(self) -> None:
        self._vbo_dirty = True
        self._trails_dirty = True
        self._rebuild_visible_indices()
        self.refresh()

    def mark_trails_dirty(self) -> None:
        self._trails_dirty = True
        self._analysis_dirty = True
        self.refresh()

    def set_encounter_highlight(
        self,
        idx_a: int,
        idx_b: int,
        year_min: float,
        min_dist_ly: float,
        jump: bool = False,
        min_dist_err_ly: float = 0.0,
        year_min_err_yr: float = 0.0,
        errors_measured: bool = False,
    ) -> None:
        """Highlight a close star-to-star encounter in 3D (optionally jumping to epoch & midpoint)."""
        n = len(self.catalog.stars)
        if not (0 <= idx_a < n and 0 <= idx_b < n):
            return
        self.highlight_encounter = (
            int(idx_a),
            int(idx_b),
            float(year_min),
            float(min_dist_ly),
            float(min_dist_err_ly),
            float(year_min_err_yr),
            bool(errors_measured),
        )
        self._analysis_dirty = True

        if jump:
            self.set_playing(False)
            self.current_year = float(year_min)
            self._positions_dirty = True
            self._update_star_positions_and_filter()
            self.epoch_updated.emit(self.current_year)
            # Focus smoothly on the 3D midpoint between Star A and Star B at closest approach
            mid_gl = 0.5 * (self.pos_gl[idx_a] + self.pos_gl[idx_b])
            self.selected_id = self.catalog.stars[idx_a].star_id
            self.focus_id = self.selected_id
            view_dist = max(3.5, min(35.0, float(min_dist_ly) * 10.0 + 3.2))
            self.camera.animate_to(
                focus_world=mid_gl,
                distance=view_dist,
                reset_pan=True,
                smooth_focus_transfer=True,
            )
            self.star_selected.emit(self.selected_id)
        else:
            self._rebuild_visible_indices()
        self.refresh()

    def clear_encounter_highlight(self) -> None:
        if self.highlight_encounter is not None:
            self.highlight_encounter = None
            self._analysis_dirty = True
            self._rebuild_visible_indices()
            self.refresh()

    def set_star_color_mode(self, mode: str) -> None:
        m = mode if mode in COLOR_MODES else "spectral"
        if self.star_color_mode != m:
            self.star_color_mode = m
            self._vbo_dirty = True
            self.refresh()

    def set_progenitor_filter(
        self,
        mode: str,
        isolate: bool = False,
        include_binaries: Optional[bool] = None,
    ) -> None:
        """Highlight or isolate Neutron Star / Black Hole progenitor candidates (single + binary)."""
        m = mode if mode in PROGENITOR_MODES else "none"
        iso = bool(isolate)
        inc_bin = self.progenitor_include_binaries if include_binaries is None else bool(include_binaries)
        if (
            self.progenitor_filter_mode != m
            or self.progenitor_isolate != iso
            or self.progenitor_include_binaries != inc_bin
        ):
            self.progenitor_filter_mode = m
            self.progenitor_isolate = iso
            self.progenitor_include_binaries = inc_bin
            self._rebuild_visible_indices()
            self._vbo_dirty = True
            self.refresh()

    def set_stream_highlight(
        self,
        color_map: Dict[int, Tuple[float, float, float]],
        *,
        dim_field: bool = True,
        show_trails: bool = True,
        show_vectors: bool = True,
    ) -> None:
        """Highlight one or more co-moving stellar streams in 3D with synchronized trails & vectors."""
        self.highlight_stream_colors = dict(color_map)
        self.highlight_stream_dim_field = bool(dim_field)
        self.highlight_stream_show_trails = bool(show_trails)
        self.highlight_stream_show_vectors = bool(show_vectors)
        self._analysis_dirty = True
        self._rebuild_visible_indices()
        self._vbo_dirty = True
        self.highlight_changed.emit()
        self.refresh()

    def clear_stream_highlight(self) -> None:
        if self.highlight_stream_colors:
            self.highlight_stream_colors = {}
            self._analysis_dirty = True
            self._rebuild_visible_indices()
            self._vbo_dirty = True
            self.highlight_changed.emit()
            self.refresh()

    def set_binary_links(
        self,
        pairs: List[Tuple[int, int, int]],
        *,
        dim_field: bool = False,
        focus_pair: Optional[Tuple[int, int, float, int]] = None,
        fly_to_focus: bool = False,
    ) -> None:
        """Render 3D connecting lines between wide co-moving binary & multiple systems."""
        self.highlight_binary_pairs = list(pairs)
        self.highlight_binary_focus = focus_pair
        if dim_field and pairs:
            cmap: Dict[int, Tuple[float, float, float]] = {}
            for ia, ib, mult in pairs:
                col = (1.00, 0.80, 0.25) if mult >= 3 else (0.30, 0.92, 1.00)
                cmap[int(ia)] = col
                cmap[int(ib)] = col
            self.highlight_stream_colors = cmap
            self.highlight_stream_dim_field = True
            self.highlight_stream_show_trails = False
            self.highlight_stream_show_vectors = False
            self.highlight_changed.emit()
        elif not dim_field and not self.highlight_stream_show_trails and not self.highlight_stream_show_vectors and self.highlight_stream_colors:
            self.highlight_stream_colors = {}
            self.highlight_changed.emit()

        self._analysis_dirty = True
        self._rebuild_visible_indices()
        self._vbo_dirty = True

        if fly_to_focus and focus_pair is not None and self.pos_gl.shape[0] == len(self.catalog.stars):
            ia, ib, sep_ly, _mult = focus_pair
            if 0 <= ia < len(self.catalog.stars) and 0 <= ib < len(self.catalog.stars):
                mid_gl = 0.5 * (self.pos_gl[ia] + self.pos_gl[ib])
                self.selected_id = self.catalog.stars[ia].star_id
                self.focus_id = self.selected_id
                view_dist = max(2.0, min(28.0, float(sep_ly) * 6.5 + 1.8))
                self.camera.animate_to(
                    focus_world=mid_gl,
                    distance=view_dist,
                    reset_pan=True,
                    smooth_focus_transfer=True,
                )
                self.star_selected.emit(self.selected_id)
        self.refresh()

    def clear_binary_links(self) -> None:
        if self.highlight_binary_pairs or self.highlight_binary_focus is not None:
            self.highlight_binary_pairs = []
            self.highlight_binary_focus = None
            self._analysis_dirty = True
            self._rebuild_visible_indices()
            self._vbo_dirty = True
            self.refresh()

    def apply_visual_settings(self, settings: VisualSettings) -> None:
        self.visual_settings = settings.copy()
        self._trails_dirty = True
        self.refresh()

    def set_epoch(self, year: float) -> None:
        self.current_year = max(-MAX_EPOCH_YEAR, min(MAX_EPOCH_YEAR, float(year)))
        self._positions_dirty = True
        self._vbo_dirty = True
        self._update_star_positions_and_filter()
        self.epoch_updated.emit(self.current_year)
        self.refresh()

    def set_playing(self, playing: bool) -> None:
        playing = bool(playing)
        if self.is_playing != playing:
            self.is_playing = playing
            self.animation_state_changed.emit(self.is_playing)
            self.refresh()

    def set_camera_mode(self, mode: str) -> None:
        self.camera.set_mode(mode)
        self.spacemouse.config.mode = "orbit" if self.camera.mode == SpaceCamera.MODE_ORBIT else "fly"
        self.camera_mode_changed.emit(self.camera.mode)
        self.refresh()

    def clear_selection(self) -> None:
        if self.selected_id:
            self.selected_id = ""
            self._trails_dirty = True
            self.star_selected.emit("")
            self.refresh()

    def select_star(self, star_id: str) -> None:
        if star_id in self.catalog.star_map:
            self.selected_id = star_id
            self._trails_dirty = True
            self.star_selected.emit(star_id)
            self.refresh()

    def set_focus_star(self, star_id: str, animate: bool = True) -> None:
        """Transfer movement focus (rotation & zoom pivot) to star_id without forcing a close-up zoom."""
        if star_id not in self.catalog.star_map:
            return
        self.focus_id = star_id
        self.selected_id = star_id
        self._trails_dirty = True
        if self._positions_dirty:
            self._update_star_positions_and_filter()

        idx = self.catalog.star_index_map[star_id]
        pos = self.pos_gl[idx]

        # Preserve current viewing distance so clicking a star transfers focus smoothly without zooming in
        if self.camera.mode == SpaceCamera.MODE_ORBIT:
            keep_dist = self.camera.distance
        else:
            keep_dist = max(self.camera.min_distance, min(self.camera.max_distance, float(np.linalg.norm(self.camera.eye_position - pos))))

        if animate:
            self.camera.animate_to(
                focus_world=pos,
                distance=keep_dist,
                reset_pan=True,
                preserve_roll=True,
                smooth_focus_transfer=True,
            )
        else:
            self.camera.focus_world = pos.copy()
            self.camera.distance = keep_dist
            self.camera.pan_offset[:] = 0.0
            self.camera._sync_fly_eye_from_orbit()
            self.camera._sync_targets()

        self._rebuild_visible_indices()
        self.star_selected.emit(star_id)
        self.star_focused.emit(star_id)
        self.refresh()

    def focus_on_star(self, star_id: str, animate: bool = True) -> None:
        if star_id not in self.catalog.star_map:
            return
        self.focus_id = star_id
        self.selected_id = star_id
        self._trails_dirty = True
        if self._positions_dirty:
            self._update_star_positions_and_filter()

        idx = self.catalog.star_index_map[star_id]
        pos = self.pos_gl[idx]
        star = self.catalog.stars[idx]
        if star_id == "sun":
            target_dist = min(230.0, max(35.0, self.max_distance_ly * 1.38))
        else:
            # Fly right up to a comfortable inspection distance (closer if exoplanets exist!)
            r_vis = float(
                self.catalog.vis_radius_physical[idx]
                if self.star_size_mode == "radius"
                else self.catalog.vis_radius_luminosity[idx]
            ) * self.star_size_mult
            target_dist = max(2.2, min(12.0, r_vis * (14.0 if star.exoplanets else 16.0)))

        if animate:
            self.camera.animate_to(
                focus_world=pos,
                distance=target_dist,
                reset_pan=True,
                smooth_focus_transfer=True,
            )
        else:
            self.camera.focus_world = pos.copy()
            self.camera.distance = target_dist
            self.camera.pan_offset[:] = 0.0
            self.camera._sync_fly_eye_from_orbit()
            self.camera._sync_targets()

        self._rebuild_visible_indices()
        self.star_selected.emit(star_id)
        self.star_focused.emit(star_id)
        self.refresh()

    def set_camera_preset(self, preset: str) -> None:
        sun_pos = np.zeros(3, dtype=np.float64)
        if preset == "overview200":
            self.focus_id = "sun"
            self.camera.animate_to(focus_world=sun_pos, distance=285.0, yaw_deg=-35.0, pitch_deg=24.0, reset_pan=True)
        elif preset == "overview150":
            self.focus_id = "sun"
            self.camera.animate_to(focus_world=sun_pos, distance=215.0, yaw_deg=-35.0, pitch_deg=24.0, reset_pan=True)
        elif preset == "overview":
            self.focus_id = "sun"
            dist = 145.0
            self.camera.animate_to(focus_world=sun_pos, distance=dist, yaw_deg=-35.0, pitch_deg=24.0, reset_pan=True)
        elif preset == "near25":
            self.focus_id = "sun"
            self.camera.animate_to(focus_world=sun_pos, distance=38.0, yaw_deg=-28.0, pitch_deg=22.0, reset_pan=True)
        elif preset == "mid50":
            self.focus_id = "sun"
            self.camera.animate_to(focus_world=sun_pos, distance=76.0, yaw_deg=-35.0, pitch_deg=26.0, reset_pan=True)
        elif preset == "top":
            self.camera.animate_to(pitch_deg=88.2, yaw_deg=0.0, reset_pan=True)
        elif preset == "side":
            self.camera.animate_to(pitch_deg=2.5, reset_pan=True)
        elif preset == "reset":
            self.focus_on_star(self.focus_id or "sun", animate=True)
        self.refresh()

    def start_video_capture(
        self,
        callback: Callable[[float, bytes, int, int, Optional[Tuple[bytes, int, int, int]]], None],
        fps: int = 25,
    ) -> None:
        self._video_capture_callback = callback
        self._video_capture_interval = 1.0 / max(1, int(fps))
        self._video_next_capture_t = 0.0
        self._pbo_primed = False
        self._pbo_idx = 0
        self._video_capture_active = True

    def stop_video_capture(self) -> None:
        self._video_capture_active = False
        self._video_capture_callback = None
        self._pbo_primed = False
        if hasattr(self, "_overlay"):
            self._overlay._cache_img = None

    # ------------------------------------------------------------------
    # Simulation update & filtering
    # ------------------------------------------------------------------
    def _update_star_positions_and_filter(self) -> None:
        self.pos_gl, self.pos_gal = self.catalog.compute_positions_at_year(
            self.current_year, mode=self.kinematics_mode
        )
        self._positions_dirty = False
        self._last_pos_year = self.current_year
        self._vbo_dirty = True

        # Keep orbit focus anchored to moving focused star
        if self.focus_id in self.catalog.star_index_map and self.pos_gl.shape[0] > 0:
            f_idx = self.catalog.star_index_map[self.focus_id]
            self.camera.focus_world = self.pos_gl[f_idx].copy()

        self._rebuild_visible_indices()

    def _rebuild_visible_indices(self) -> None:
        n = len(self.catalog.stars)
        if n == 0:
            self.visible_indices = np.zeros(0, dtype=np.int32)
            return

        # Distance from Sun at current epoch
        if self.pos_gal.shape[0] == n:
            dists = np.linalg.norm(self.pos_gal, axis=1)
        else:
            dists = self.catalog.dist0_ly.astype(np.float64)

        mask = dists <= (self.max_distance_ly + 0.01)
        mask &= self.catalog.app_mags <= (self.max_app_mag + 0.01)

        if self.only_exoplanet_hosts:
            mask &= self.catalog.has_exo_mask

        # Spectral class filter
        allowed_idx = np.zeros(len(SPECTRAL_CLASSES), dtype=bool)
        for i, ch in enumerate(SPECTRAL_CLASSES):
            if ch in self.visible_spectral_classes:
                allowed_idx[i] = True
        mask &= allowed_idx[np.clip(self.catalog.spectral_idx, 0, len(SPECTRAL_CLASSES) - 1)]

        # Always keep Sun, focused star, selected star, and highlighted encounter stars visible
        if "sun" in self.catalog.star_index_map:
            mask[self.catalog.star_index_map["sun"]] = True
        if self.focus_id in self.catalog.star_index_map:
            mask[self.catalog.star_index_map[self.focus_id]] = True
        if self.selected_id in self.catalog.star_index_map:
            mask[self.catalog.star_index_map[self.selected_id]] = True
        if self.highlight_encounter is not None:
            ea, eb = self.highlight_encounter[0], self.highlight_encounter[1]
            if 0 <= ea < n:
                mask[ea] = True
            if 0 <= eb < n:
                mask[eb] = True
        if self.highlight_stream_colors:
            st_idx = np.fromiter(
                (i for i in self.highlight_stream_colors.keys() if 0 <= i < n),
                dtype=np.int32,
            )
            if st_idx.size > 0:
                mask[st_idx] = True
        if self.highlight_binary_pairs:
            for ia, ib, _m in self.highlight_binary_pairs:
                if 0 <= ia < n:
                    mask[ia] = True
                if 0 <= ib < n:
                    mask[ib] = True

        # Core-collapse & binary-interaction progenitor filter (NS / BH candidates)
        if self.progenitor_filter_mode != "none":
            rem_sum = classify_remnant_candidates(
                self.catalog, include_binaries=self.progenitor_include_binaries
            )
            cand = np.zeros(n, dtype=bool)
            if self.progenitor_filter_mode in ("ns", "both") and rem_sum.ns_indices.size > 0:
                cand[rem_sum.ns_indices] = True
            if self.progenitor_filter_mode in ("bh", "both") and rem_sum.bh_indices.size > 0:
                cand[rem_sum.bh_indices] = True
            if self.progenitor_isolate:
                mask = cand & (dists <= (self.max_distance_ly + 0.01))
            else:
                mask |= cand & (dists <= (self.max_distance_ly + 0.01))

        self.visible_indices = np.flatnonzero(mask).astype(np.int32)
        self._vbo_dirty = True
        self._analysis_dirty = True

    def _on_tick(self) -> None:
        now = time.perf_counter()
        dt = min(max(now - self._last_frame_time, 0.001), 0.1)
        self._last_frame_time = now

        self._fps_accum_frames += 1
        self._fps_accum_time += dt
        if self._fps_accum_time >= 0.4:
            self._current_fps = self._fps_accum_frames / self._fps_accum_time
            self._fps_accum_frames = 0
            self._fps_accum_time = 0.0

        # 1. Advance time evolution
        if self.is_playing:
            new_yr = self.current_year + self.sim_years_per_sec * dt
            if self.use_time_range and self.range_end_year > self.range_start_year:
                if self.sim_years_per_sec >= 0.0 and new_yr >= self.range_end_year:
                    if self.loop_range:
                        span = self.range_end_year - self.range_start_year
                        new_yr = self.range_start_year + ((new_yr - self.range_start_year) % span)
                    else:
                        new_yr = self.range_end_year
                        self.set_playing(False)
                elif self.sim_years_per_sec < 0.0 and new_yr <= self.range_start_year:
                    if self.loop_range:
                        span = self.range_end_year - self.range_start_year
                        new_yr = self.range_end_year - ((self.range_start_year - new_yr) % span)
                    else:
                        new_yr = self.range_start_year
                        self.set_playing(False)
            if abs(new_yr) > MAX_EPOCH_YEAR:
                new_yr = math.copysign(MAX_EPOCH_YEAR, new_yr)
                self.set_playing(False)
            self.current_year = new_yr
            self._positions_dirty = True

        if self._positions_dirty or self._last_pos_year != self.current_year:
            self._update_star_positions_and_filter()

        # 2. Keyboard smooth flight thrusters
        if self._pressed_keys:
            self.camera.apply_keyboard_flight(self._pressed_keys, self._shift_held, dt)

        # 3. 3Dconnexion SpaceMouse 6DOF
        sm_state: SpaceMouseState = self.spacemouse.get_state()
        self.camera.apply_spacemouse(sm_state, self.spacemouse.config, dt)

        # 4. Smooth inertia & warp transitions
        self.camera.update(dt)

        # 5. Periodic UI telemetry (~10 Hz)
        if now - self._last_ui_notify >= 0.10:
            self._last_ui_notify = now
            self.epoch_updated.emit(self.current_year)
            focus_name = self._get_focus_display_name()
            cam_dist_focus = self.camera.distance_to_focus
            self.stats_updated.emit(
                self._current_fps, cam_dist_focus, focus_name, int(self.visible_indices.size)
            )

        self.update()
        self._overlay.update()

    def _get_focus_display_name(self) -> str:
        s = self.catalog.star_map.get(self.focus_id)
        if s is not None:
            return s.display_name(get_language())
        return "Sonne" if get_language() == "de" else "Sun"

    # ------------------------------------------------------------------
    # OpenGL Lifecycle & Geometry Upload
    # ------------------------------------------------------------------
    def initializeGL(self) -> None:
        self._gl_ready = False
        self._pbo_ids = []
        self._pbo_resolve_fbo = 0
        self._pbo_resolve_rbo = 0
        self._pbo_size = (0, 0)
        self._pbo_idx = 0
        self._pbo_primed = False
        self._star_ibo_capacity = 0

        bg = self.visual_settings.bg_color_rgb
        glClearColor(bg[0], bg[1], bg[2], 1.0)
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_PROGRAM_POINT_SIZE)
        try:
            glEnable(0x8861)  # GL_POINT_SPRITE
        except Exception:
            pass
        glEnable(GL_LINE_SMOOTH)
        glHint(GL_LINE_SMOOTH_HINT, GL_NICEST)

        self._star_quad_prog = _link_program(
            STAR_QUAD_VERT_SRC,
            STAR_QUAD_FRAG_SRC,
            {0: "a_center", 1: "a_corner", 2: "a_color", 3: "a_radius", 4: "a_meta"},
        )
        self._sphere_prog = _link_program(
            STAR_SPHERE_VERT_SRC,
            STAR_SPHERE_FRAG_SRC,
            {0: "a_pos", 1: "a_normal"},
        )
        self._simple_prog = _link_program(
            SIMPLE_VERT_SRC,
            SIMPLE_FRAG_SRC,
            {0: "a_pos", 1: "a_color"},
        )
        self._bg_prog = _link_program(
            BG_STAR_VERT_SRC,
            BG_STAR_FRAG_SRC,
            {0: "a_pos", 1: "a_color", 2: "a_size"},
        )

        self._u_star_q = {
            k: glGetUniformLocation(self._star_quad_prog, k)
            for k in (
                "u_vp", "u_cam_pos", "u_cam_right", "u_cam_up",
                "u_size_mult", "u_min_ang_rad", "u_glow_strength",
                "u_time", "u_show_symbols",
            )
        }
        self._u_sphere = {
            k: glGetUniformLocation(self._sphere_prog, k)
            for k in ("u_mvp", "u_model", "u_cam_pos", "u_color", "u_time")
        }
        self._u_simple = {
            k: glGetUniformLocation(self._simple_prog, k)
            for k in ("u_mvp", "u_use_vertex_color", "u_solid_color", "u_point_size")
        }
        self._u_bg = {
            k: glGetUniformLocation(self._bg_prog, k)
            for k in ("u_mvp", "u_alpha")
        }

        # Sphere mesh VBO/IBO
        s_verts, s_idx = _build_sphere_mesh(24, 36)
        self._sphere_index_count = len(s_idx)
        self._sphere_vbo = int(glGenBuffers(1))
        glBindBuffer(GL_ARRAY_BUFFER, self._sphere_vbo)
        glBufferData(GL_ARRAY_BUFFER, s_verts.nbytes, s_verts, GL_STATIC_DRAW)

        self._sphere_ibo = int(glGenBuffers(1))
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self._sphere_ibo)
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, s_idx.nbytes, s_idx, GL_STATIC_DRAW)

        # Background sky VBO
        bg_verts = _build_background_milky_way(3400, radius=4200.0)
        self._bg_count = len(bg_verts)
        self._bg_vbo = int(glGenBuffers(1))
        glBindBuffer(GL_ARRAY_BUFFER, self._bg_vbo)
        glBufferData(GL_ARRAY_BUFFER, bg_verts.nbytes, bg_verts, GL_STATIC_DRAW)

        # Star quad VBO/IBO & dynamic line VBOs
        self._star_vbo = int(glGenBuffers(1))
        self._star_ibo = int(glGenBuffers(1))
        self._dyn_vbo = int(glGenBuffers(1))
        self._trail_vbo = int(glGenBuffers(1))
        self._sel_trail_vbo = int(glGenBuffers(1))
        self._enc_vbo = int(glGenBuffers(1))
        self._stream_trail_vbo = int(glGenBuffers(1))
        self._stream_vec_vbo = int(glGenBuffers(1))
        self._binary_vbo = int(glGenBuffers(1))

        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0)

        self._vbo_dirty = True
        self._trails_dirty = True
        self._analysis_dirty = True
        self._gl_ready = True

    def resizeGL(self, w: int, h: int) -> None:
        dpr = self.devicePixelRatioF()
        glViewport(0, 0, max(1, int(w * dpr)), max(1, int(h * dpr)))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_overlay"):
            self._overlay.setGeometry(0, 0, self.width(), self.height())

    def _upload_star_billboards_if_dirty(self) -> None:
        if not self._vbo_dirty:
            return
        self._vbo_dirty = False

        idx = self.visible_indices
        n = int(idx.size)
        self._star_draw_count = n
        if n == 0:
            return

        # Grow index buffer if needed (6 uint32 indices per star quad)
        if n > self._star_ibo_capacity:
            cap = max(n, 2048)
            base = (np.arange(cap, dtype=np.uint32) * 4)[:, None]
            quad_idx = (base + np.array([0, 1, 2, 0, 2, 3], dtype=np.uint32)[None, :]).reshape(-1)
            glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self._star_ibo)
            glBufferData(GL_ELEMENT_ARRAY_BUFFER, quad_idx.nbytes, quad_idx, GL_STATIC_DRAW)
            glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0)
            self._star_ibo_capacity = cap

        pos = self.pos_gl[idx].astype(np.float32)
        if self.star_color_mode == "spectral":
            col = self.catalog.colors_rgb[idx].copy()
            r_scale = None
        else:
            all_col, all_rscale = compute_color_mode_rgb(
                self.catalog,
                self.star_color_mode,
                active_stream_colors=self.highlight_stream_colors or None,
            )
            col = all_col[idx].copy()
            r_scale = all_rscale[idx]
        rad = (
            self.catalog.vis_radius_physical[idx]
            if self.star_size_mode == "radius"
            else self.catalog.vis_radius_luminosity[idx]
        ).copy()
        if r_scale is not None:
            rad *= r_scale
        abs_m = self.catalog.abs_mags[idx]
        sp_i = self.catalog.spectral_idx[idx]
        r_sol = self.catalog.radii_solar[idx]

        # Highlight stellar stream members in vivid accent colors (and optionally dim field stars)
        if self.highlight_stream_colors and self.star_color_mode != "stream":
            st_map = self.highlight_stream_colors
            sun_i = self.catalog.star_index_map.get("sun", -1)
            in_stream = np.zeros(n, dtype=bool)
            for loc_k, glob_i in enumerate(idx):
                gi = int(glob_i)
                acc = st_map.get(gi)
                if acc is not None:
                    in_stream[loc_k] = True
                    col[loc_k, 0] = min(1.0, acc[0] * 0.82 + col[loc_k, 0] * 0.18)
                    col[loc_k, 1] = min(1.0, acc[1] * 0.82 + col[loc_k, 1] * 0.18)
                    col[loc_k, 2] = min(1.0, acc[2] * 0.82 + col[loc_k, 2] * 0.18)
                    rad[loc_k] = max(rad[loc_k] * 1.48, 0.24)
            if self.highlight_stream_dim_field:
                field_m = ~in_stream
                if sun_i >= 0:
                    field_m &= (idx != sun_i)
                col[field_m] *= 0.24
                rad[field_m] *= 0.68

        # Highlight Neutron Star & Black Hole progenitor candidates (single-star & interacting binaries)
        if self.progenitor_filter_mode != "none":
            rem_sum = classify_remnant_candidates(
                self.catalog, include_binaries=self.progenitor_include_binaries
            )
            n_cat = len(self.catalog.stars)
            is_s_ns_all = np.zeros(n_cat, dtype=bool)
            is_b_ns_all = np.zeros(n_cat, dtype=bool)
            is_s_bh_all = np.zeros(n_cat, dtype=bool)
            is_b_bh_all = np.zeros(n_cat, dtype=bool)
            if rem_sum.single_ns_indices.size > 0:
                is_s_ns_all[rem_sum.single_ns_indices] = True
            if rem_sum.binary_ns_indices.size > 0:
                is_b_ns_all[rem_sum.binary_ns_indices] = True
            if rem_sum.single_bh_indices.size > 0:
                is_s_bh_all[rem_sum.single_bh_indices] = True
            if rem_sum.binary_bh_indices.size > 0:
                is_b_bh_all[rem_sum.binary_bh_indices] = True

            s_ns_m = is_s_ns_all[idx]
            b_ns_m = is_b_ns_all[idx]
            s_bh_m = is_s_bh_all[idx]
            b_bh_m = is_b_bh_all[idx]
            if self.progenitor_filter_mode == "ns":
                match = s_ns_m | b_ns_m
                s_bh_m = np.zeros(n, dtype=bool)
                b_bh_m = np.zeros(n, dtype=bool)
            elif self.progenitor_filter_mode == "bh":
                match = s_bh_m | b_bh_m
                s_ns_m = np.zeros(n, dtype=bool)
                b_ns_m = np.zeros(n, dtype=bool)
            else:
                match = s_ns_m | b_ns_m | s_bh_m | b_bh_m

            if np.any(s_ns_m):
                col[s_ns_m] = (0.74, 0.44, 1.00)  # vivid neon violet (single-star NS)
                rad[s_ns_m] = np.maximum(rad[s_ns_m] * 1.65, 0.40)
            if np.any(b_ns_m):
                col[b_ns_m] = (0.36, 0.86, 1.00)  # vivid electric cyan (binary-interaction NS)
                rad[b_ns_m] = np.maximum(rad[b_ns_m] * 1.85, 0.48)
            if np.any(s_bh_m):
                col[s_bh_m] = (1.00, 0.18, 0.40)  # fiery crimson-magenta (single-star BH)
                rad[s_bh_m] = np.maximum(rad[s_bh_m] * 1.90, 0.48)
            if np.any(b_bh_m):
                col[b_bh_m] = (1.00, 0.50, 0.24)  # bright amber-crimson (binary-interaction BH)
                rad[b_bh_m] = np.maximum(rad[b_bh_m] * 1.95, 0.52)
            if not self.progenitor_isolate:
                sun_i = self.catalog.star_index_map.get("sun", -1)
                dim_m = ~match
                if sun_i >= 0:
                    dim_m &= (idx != sun_i)
                col[dim_m] *= 0.20
                rad[dim_m] *= 0.66

        # Encode style (0=normal, 1=bright O/B/A/F, 2=Red Giant RG, 3=White Dwarf D, 4=Neutron Star NS) + brightness frac
        bright = np.clip((14.0 - abs_m) / 16.0, 0.08, 0.94).astype(np.float32)
        style = np.zeros(n, dtype=np.float32)
        style[(r_sol >= 2.2) | (abs_m <= 1.8)] = 1.0
        style[sp_i == SPECTRAL_TO_IDX["RG"]] = 2.0
        style[sp_i == SPECTRAL_TO_IDX["D"]] = 3.0
        style[sp_i == SPECTRAL_TO_IDX["NS"]] = 4.0
        meta = style + bright

        # Pack 4 vertices per star: stride = 10 floats (center3, corner2, color3, radius1, meta1)
        verts = np.empty((n, 4, 10), dtype=np.float32)
        verts[:, :, 0:3] = pos[:, None, :]
        corners = np.array([[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]], dtype=np.float32)
        verts[:, :, 3:5] = corners[None, :, :]
        verts[:, :, 5:8] = col[:, None, :]
        verts[:, :, 8] = rad[:, None]
        verts[:, :, 9] = meta[:, None]

        flat = verts.reshape(-1)
        glBindBuffer(GL_ARRAY_BUFFER, self._star_vbo)
        glBufferData(GL_ARRAY_BUFFER, flat.nbytes, flat, GL_DYNAMIC_DRAW)
        glBindBuffer(GL_ARRAY_BUFFER, 0)

    def _upload_trails_if_dirty(self) -> None:
        if not self._trails_dirty:
            return
        self._trails_dirty = False
        self._trail_line_verts = 0
        self._sel_trail_verts = 0

        if not self.show_trails or len(self.catalog.stars) == 0:
            return

        # 1. Selected star trail (always prominent)
        sel_idx = self.catalog.star_index_map.get(self.selected_id, -1)
        if sel_idx > 0:  # skip Sun (stationary at origin)
            steps = 40
            pts = self.catalog.compute_star_trail_gl(
                np.array([sel_idx], dtype=np.int32),
                self.current_year,
                self.trail_half_span_yr,
                steps=steps,
                mode=self.kinematics_mode,
            )[0]
            # Convert polyline into GL_LINES segments with past->future alpha gradient
            tc = self.visual_settings.trail_selected_color_rgb
            seg = np.empty(((steps - 1) * 2, 7), dtype=np.float32)
            for k in range(steps - 1):
                t0 = k / float(steps - 1)
                t1 = (k + 1) / float(steps - 1)
                a0 = 0.15 + 0.85 * t0
                a1 = 0.15 + 0.85 * t1
                seg[k * 2, 0:3] = pts[k]
                seg[k * 2, 3:7] = (tc[0], tc[1], tc[2], a0)
                seg[k * 2 + 1, 0:3] = pts[k + 1]
                seg[k * 2 + 1, 3:7] = (tc[0], tc[1], tc[2], a1)
            glBindBuffer(GL_ARRAY_BUFFER, self._sel_trail_vbo)
            glBufferData(GL_ARRAY_BUFFER, seg.nbytes, seg, GL_DYNAMIC_DRAW)
            self._sel_trail_verts = len(seg)

        # 2. Group trails (if scope != "selected")
        if self.trail_scope == "selected":
            glBindBuffer(GL_ARRAY_BUFFER, 0)
            return

        if self.trail_scope == "exo":
            cand = self.visible_indices[self.catalog.has_exo_mask[self.visible_indices]]
            cand = cand[cand != 0][:120]
        else:
            # Famous & brightest nearby stars with measured velocity
            vis = self.visible_indices
            vis = vis[vis != 0]
            famous = vis[self.catalog.is_famous_mask[vis]]
            bright = vis[np.argsort(self.catalog.app_mags[vis])[:55]]
            cand = np.unique(np.concatenate([famous, bright]))[:80]

        if cand.size == 0:
            glBindBuffer(GL_ARRAY_BUFFER, 0)
            return

        steps = 22
        trails = self.catalog.compute_star_trail_gl(
            cand,
            self.current_year,
            self.trail_half_span_yr,
            steps=steps,
            mode=self.kinematics_mode,
        )
        m = trails.shape[0]
        tc = self.visual_settings.trail_color_rgb
        # Vectorized segment packing: (m, steps-1, 2, 7)
        t_frac = np.linspace(0.0, 1.0, steps, dtype=np.float32)
        alpha_arr = 0.10 + 0.65 * t_frac
        seg = np.empty((m, steps - 1, 2, 7), dtype=np.float32)
        seg[:, :, 0, 0:3] = trails[:, :-1, :]
        seg[:, :, 1, 0:3] = trails[:, 1:, :]
        seg[:, :, :, 3] = tc[0]
        seg[:, :, :, 4] = tc[1]
        seg[:, :, :, 5] = tc[2]
        seg[:, :, 0, 6] = alpha_arr[:-1][None, :]
        seg[:, :, 1, 6] = alpha_arr[1:][None, :]

        flat = seg.reshape(-1, 7)
        glBindBuffer(GL_ARRAY_BUFFER, self._trail_vbo)
        glBufferData(GL_ARRAY_BUFFER, flat.nbytes, flat, GL_DYNAMIC_DRAW)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        self._trail_line_verts = len(flat)

    # ------------------------------------------------------------------
    # Main OpenGL Render Loop (paintGL)
    # ------------------------------------------------------------------
    def paintGL(self) -> None:
        if not self._gl_ready:
            return

        bg = self.visual_settings.bg_color_rgb
        glClearColor(bg[0], bg[1], bg[2], 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        w = max(1, self.width())
        h = max(1, self.height())
        aspect = w / float(h)

        eye, forward, right, up = self.camera.get_basis_vectors()
        view = self.camera.view_matrix()
        proj = self.camera.projection_matrix(aspect)
        vp = proj @ view

        self._last_vp = vp
        self._last_eye = eye
        self._last_right = right
        self._last_up = up

        # 1. Deep background Milky Way sky
        if self.show_bg_sky:
            self._draw_background_sky(proj, view)

        # 2. Galactic reference grid & 3D distance shells
        if self.show_galactic_grid:
            self._draw_galactic_grid(vp)
        if self.show_distance_shells:
            self._draw_distance_shells(vp)

        # 3. Vertical height stems to Galactic plane
        if self.show_height_stems:
            self._draw_height_stems(vp)

        # 4. 3D motion trails, velocity vectors & analysis highlights (Encounters / Streams)
        if self.show_trails:
            self._upload_trails_if_dirty()
            self._draw_trails(vp)
        if self.show_velocity_vectors:
            self._draw_velocity_vectors(vp)
        if self.highlight_encounter is not None or self.highlight_stream_colors:
            self._upload_analysis_overlays_if_dirty()
            self._draw_analysis_overlays(vp)

        # 5. All local 3D stars (batched perspective billboards with spectral color & physical size)
        self._upload_star_billboards_if_dirty()
        self._draw_star_billboards(vp, eye, right, up)

        # 6. Close-up 3D animated star sphere for focused/selected star & Sun when nearby
        self._draw_closeup_star_spheres(vp, eye)

        # 7. Exoplanet host rings & close-up schematic exoplanet orbits
        if self.show_exo_rings:
            self._draw_exoplanet_host_rings(vp, right, up)
        if self.show_exo_orbits:
            self._draw_closeup_exoplanet_orbits(vp, eye)

        # 8. Selection targeting reticle
        self._draw_selection_reticle(vp, eye, right, up)

        # 9. Make the frame opaque: blending leaves alpha < 1 at bright stars and glows. The screen
        #    ignores alpha, but grabs (screenshots) treat such pixels as invalid premultiplied colours
        #    and showed dark artefacts. Only the alpha channel is cleared; the colours stay unchanged.
        glColorMask(GL_FALSE, GL_FALSE, GL_FALSE, GL_TRUE)
        glClearColor(0.0, 0.0, 0.0, 1.0)
        glClear(GL_COLOR_BUFFER_BIT)
        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE)

        # 10. Non-blocking async PBO video frame capture
        if self._video_capture_active:
            self._capture_video_frame_pbo()

    def _draw_background_sky(self, proj: np.ndarray, view: np.ndarray) -> None:
        v_rot = view.copy()
        v_rot[0:3, 3] = 0.0
        mvp = proj @ v_rot
        glDepthMask(GL_FALSE)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glUseProgram(self._bg_prog)
        glUniformMatrix4fv(self._u_bg["u_mvp"], 1, GL_TRUE, mvp)
        glUniform1f(self._u_bg["u_alpha"], 0.62)
        glBindBuffer(GL_ARRAY_BUFFER, self._bg_vbo)
        glEnableVertexAttribArray(0)
        glEnableVertexAttribArray(1)
        glEnableVertexAttribArray(2)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
        glVertexAttribPointer(2, 1, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(24))
        glDrawArrays(GL_POINTS, 0, self._bg_count)
        glDisableVertexAttribArray(2)
        glDisableVertexAttribArray(1)
        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_galactic_grid(self, vp: np.ndarray) -> None:
        vs = self.visual_settings
        gc = vs.grid_color_rgb
        max_r = max(10.0, float(self.max_distance_ly))

        # User-configurable concentric ring spacing (default 25 ly)
        step = max(5.0, float(vs.grid_radial_step_ly))
        rings: List[float] = []
        r = step
        while r <= max_r + 0.05:
            rings.append(r)
            r += step
        if not rings or abs(rings[-1] - max_r) > 0.5:
            rings.append(max_r)

        # User-configurable angular spoke spacing (exact integer divisor of 360, default 30°)
        ang_step = int(vs.grid_angle_step_deg)
        if ang_step <= 0 or (360 % ang_step) != 0:
            ang_step = 30

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 0)

        segs = 144
        ang = np.linspace(0.0, 2.0 * np.pi, segs, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)

        glBindBuffer(GL_ARRAY_BUFFER, self._dyn_vbo)
        glEnableVertexAttribArray(0)
        glDisableVertexAttribArray(1)

        # 0. Translucent circular grid surface disk (transparency 0..100%, default 95% -> alpha 0.05, default white)
        trans_pct = max(0, min(100, int(vs.grid_surface_transparency)))
        surface_alpha = (100 - trans_pct) / 100.0
        if surface_alpha > 0.001:
            sc = vs.grid_surface_color_rgb
            fan = np.empty((segs + 2, 3), dtype=np.float32)
            fan[0] = (0.0, 0.0, 0.0)
            fan[1:-1, 0] = (max_r * ca).astype(np.float32)
            fan[1:-1, 1] = 0.0
            fan[1:-1, 2] = (-max_r * sa).astype(np.float32)
            fan[-1] = fan[1]
            glUniform4f(self._u_simple["u_solid_color"], sc[0], sc[1], sc[2], surface_alpha)
            glBufferData(GL_ARRAY_BUFFER, fan.nbytes, fan, GL_DYNAMIC_DRAW)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
            glDrawArrays(GL_TRIANGLE_FAN, 0, segs + 2)

        # 1. Concentric radial circles
        glUniform4f(self._u_simple["u_solid_color"], gc[0], gc[1], gc[2], 0.30)
        glLineWidth(float(vs.grid_line_width))
        for rr in rings:
            pts = np.stack([rr * ca, np.zeros_like(ca), -rr * sa], axis=1).astype(np.float32)
            glBufferData(GL_ARRAY_BUFFER, pts.nbytes, pts, GL_DYNAMIC_DRAW)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
            glDrawArrays(GL_LINE_LOOP, 0, segs)

        # 2. Radial spokes every ang_step degrees (exact divisor of 360)
        spokes = []
        for deg in range(0, 360, ang_step):
            rad = math.radians(deg)
            spokes.append((0.0, 0.0, 0.0))
            spokes.append((max_r * math.cos(rad), 0.0, -max_r * math.sin(rad)))
        arr = np.asarray(spokes, dtype=np.float32)
        glUniform4f(self._u_simple["u_solid_color"], gc[0], gc[1], gc[2], 0.20)
        glBufferData(GL_ARRAY_BUFFER, arr.nbytes, arr, GL_DYNAMIC_DRAW)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
        glDrawArrays(GL_LINES, 0, len(arr))

        # 3. Highlighted Galactic Center (+X) and Galactic Rotation (-Z) reference axes
        axis_gc = np.array([[0.0, 0.0, 0.0], [max_r * 1.06, 0.0, 0.0]], dtype=np.float32)
        glUniform4f(self._u_simple["u_solid_color"], 1.0, 0.72, 0.30, 0.55)
        glLineWidth(float(vs.grid_line_width) + 0.6)
        glBufferData(GL_ARRAY_BUFFER, axis_gc.nbytes, axis_gc, GL_DYNAMIC_DRAW)
        glDrawArrays(GL_LINES, 0, 2)

        axis_rot = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, -max_r * 1.06]], dtype=np.float32)
        glUniform4f(self._u_simple["u_solid_color"], 0.35, 0.85, 1.0, 0.50)
        glBufferData(GL_ARRAY_BUFFER, axis_rot.nbytes, axis_rot, GL_DYNAMIC_DRAW)
        glDrawArrays(GL_LINES, 0, 2)

        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_distance_shells(self, vp: np.ndarray) -> None:
        vs = self.visual_settings
        sc = vs.shell_color_rgb
        max_r = max(25.0, float(self.max_distance_ly))
        if max_r >= 185.0:
            shell_radii = [50.0, 100.0, 150.0, max_r]
        elif max_r >= 135.0:
            shell_radii = [50.0, 100.0, max_r]
        elif max_r >= 80.0:
            shell_radii = [round(max_r * 0.5), max_r]
        else:
            shell_radii = [max_r]

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 0)
        glLineWidth(float(vs.shell_line_width))

        segs = 96
        ang = np.linspace(0.0, 2.0 * np.pi, segs, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)

        glBindBuffer(GL_ARRAY_BUFFER, self._dyn_vbo)
        glEnableVertexAttribArray(0)
        glDisableVertexAttribArray(1)

        for idx_s, rr in enumerate(shell_radii):
            alpha = 0.18 if idx_s == len(shell_radii) - 1 else 0.11
            glUniform4f(self._u_simple["u_solid_color"], sc[0], sc[1], sc[2], alpha)
            # Two orthogonal vertical meridians (XY and ZY planes)
            for pts in (
                np.stack([rr * ca, rr * sa, np.zeros_like(ca)], axis=1).astype(np.float32),
                np.stack([np.zeros_like(ca), rr * sa, rr * ca], axis=1).astype(np.float32),
            ):
                glBufferData(GL_ARRAY_BUFFER, pts.nbytes, pts, GL_DYNAMIC_DRAW)
                glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
                glDrawArrays(GL_LINE_LOOP, 0, segs)

        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_height_stems(self, vp: np.ndarray) -> None:
        if self.visible_indices.size == 0:
            return
        # Limit to brightest/nearest ~450 visible stars so stems stay clean and informative
        vis = self.visible_indices
        if vis.size > 450:
            order = np.argsort(self.catalog.app_mags[vis])[:450]
            vis = vis[order]

        pts = self.pos_gl[vis]
        stems = np.empty((len(vis) * 2, 3), dtype=np.float32)
        stems[0::2] = pts.astype(np.float32)
        stems[1::2, 0] = pts[:, 0].astype(np.float32)
        stems[1::2, 1] = 0.0
        stems[1::2, 2] = pts[:, 2].astype(np.float32)

        vs = self.visual_settings
        c = vs.stem_color_rgb
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 0)
        glUniform4f(self._u_simple["u_solid_color"], c[0], c[1], c[2], 0.25)
        glLineWidth(float(vs.stem_line_width))

        glBindBuffer(GL_ARRAY_BUFFER, self._dyn_vbo)
        glBufferData(GL_ARRAY_BUFFER, stems.nbytes, stems, GL_DYNAMIC_DRAW)
        glEnableVertexAttribArray(0)
        glDisableVertexAttribArray(1)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
        glDrawArrays(GL_LINES, 0, len(stems))
        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_trails(self, vp: np.ndarray) -> None:
        if self._trail_line_verts == 0 and self._sel_trail_verts == 0:
            return
        vs = self.visual_settings
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 1)
        glUniform4f(self._u_simple["u_solid_color"], 1.0, 1.0, 1.0, 1.0)

        glEnableVertexAttribArray(0)
        glEnableVertexAttribArray(1)

        if self._trail_line_verts > 0:
            glLineWidth(float(vs.trail_line_width))
            glBindBuffer(GL_ARRAY_BUFFER, self._trail_vbo)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
            glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
            glDrawArrays(GL_LINES, 0, self._trail_line_verts)

        if self._sel_trail_verts > 0:
            glLineWidth(float(vs.trail_line_width) + 1.0)
            glBindBuffer(GL_ARRAY_BUFFER, self._sel_trail_vbo)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
            glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
            glDrawArrays(GL_LINES, 0, self._sel_trail_verts)

        glDisableVertexAttribArray(1)
        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_velocity_vectors(self, vp: np.ndarray) -> None:
        if self.visible_indices.size == 0:
            return
        vis = self.visible_indices
        vis = vis[self.catalog.has_rv_mask[vis] & (vis != 0)]
        if vis.size > 350:
            order = np.argsort(self.catalog.app_mags[vis])[:350]
            vis = vis[order]
        if vis.size == 0:
            return

        # 1 km/s -> 0.08 ly arrow length (50 km/s = 4 ly vector)
        pos = self.pos_gl[vis]
        v_gal = self.catalog.vel_gal[vis]
        v_gl = np.empty_like(v_gal)
        v_gl[:, 0] = v_gal[:, 0]
        v_gl[:, 1] = v_gal[:, 2]
        v_gl[:, 2] = -v_gal[:, 1]
        end = pos + v_gl * 0.075

        lines = np.empty((len(vis) * 2, 3), dtype=np.float32)
        lines[0::2] = pos.astype(np.float32)
        lines[1::2] = end.astype(np.float32)

        vs = self.visual_settings
        c = vs.vector_color_rgb
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 0)
        glUniform4f(self._u_simple["u_solid_color"], c[0], c[1], c[2], 0.62)
        glLineWidth(float(vs.vector_line_width))

        glBindBuffer(GL_ARRAY_BUFFER, self._dyn_vbo)
        glBufferData(GL_ARRAY_BUFFER, lines.nbytes, lines, GL_DYNAMIC_DRAW)
        glEnableVertexAttribArray(0)
        glDisableVertexAttribArray(1)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
        glDrawArrays(GL_LINES, 0, len(lines))
        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _upload_analysis_overlays_if_dirty(self) -> None:
        if not self._analysis_dirty:
            return
        self._analysis_dirty = False
        self._enc_verts = 0
        self._stream_trail_verts = 0
        self._stream_vec_verts = 0
        self._binary_verts = 0

        n_stars = len(self.catalog.stars)
        if n_stars == 0 or self.pos_gl.shape[0] != n_stars:
            return

        # 1. Highlighted Star-to-Star Encounter trajectories + closest-approach bridge
        if self.highlight_encounter is not None:
            idx_a, idx_b, yr_min, _d_min = self.highlight_encounter[:4]
            if 0 <= idx_a < n_stars and 0 <= idx_b < n_stars:
                steps = 44
                span_yr = max(15000.0, self.trail_half_span_yr)
                tr = self.catalog.compute_star_trail_gl(
                    np.array([idx_a, idx_b], dtype=np.int32),
                    yr_min,
                    span_yr,
                    steps=steps,
                    mode=self.kinematics_mode,
                )
                # Pack segments: Star A (gold), Star B (magenta-cyan), plus bright bridge at yr_min (center step)
                t_frac = np.linspace(0.0, 1.0, steps, dtype=np.float32)
                alpha_arr = 0.22 + 0.78 * t_frac
                cols_ab = [(1.0, 0.82, 0.22), (0.98, 0.38, 0.90)]
                seg_chunks = []
                for pair_k, col_c in enumerate(cols_ab):
                    pts = tr[pair_k]
                    seg = np.empty((steps - 1, 2, 7), dtype=np.float32)
                    seg[:, 0, 0:3] = pts[:-1]
                    seg[:, 1, 0:3] = pts[1:]
                    seg[:, :, 3] = col_c[0]
                    seg[:, :, 4] = col_c[1]
                    seg[:, :, 5] = col_c[2]
                    seg[:, 0, 6] = alpha_arr[:-1]
                    seg[:, 1, 6] = alpha_arr[1:]
                    seg_chunks.append(seg.reshape(-1, 7))
                # Closest-approach bridge between A(yr_min) and B(yr_min)
                mid_k = steps // 2
                bridge = np.array(
                    [
                        [tr[0, mid_k, 0], tr[0, mid_k, 1], tr[0, mid_k, 2], 0.30, 1.0, 0.85, 1.0],
                        [tr[1, mid_k, 0], tr[1, mid_k, 1], tr[1, mid_k, 2], 0.30, 1.0, 0.85, 1.0],
                    ],
                    dtype=np.float32,
                )
                seg_chunks.append(bridge)
                flat_enc = np.concatenate(seg_chunks, axis=0)
                glBindBuffer(GL_ARRAY_BUFFER, self._enc_vbo)
                glBufferData(GL_ARRAY_BUFFER, flat_enc.nbytes, flat_enc, GL_DYNAMIC_DRAW)
                self._enc_verts = len(flat_enc)

        # 2. Highlighted Stellar Stream synchronized trails & velocity vectors
        if self.highlight_stream_colors:
            st_map = self.highlight_stream_colors
            st_all = np.fromiter(
                (i for i in st_map.keys() if 0 <= i < n_stars),
                dtype=np.int32,
            )
            if st_all.size > 0:
                # Prioritize brightest/nearest members when capping lines for silky 60 FPS
                if st_all.size > 450:
                    order_b = np.argsort(self.catalog.app_mags[st_all])
                    st_vec_idx = st_all[order_b[:450]]
                    st_trl_idx = st_all[order_b[:150]]
                else:
                    st_vec_idx = st_all
                    st_trl_idx = st_all[:150] if st_all.size <= 150 else st_all[np.argsort(self.catalog.app_mags[st_all])[:150]]

                if self.highlight_stream_show_trails and st_trl_idx.size > 0:
                    steps = 18
                    trails = self.catalog.compute_star_trail_gl(
                        st_trl_idx,
                        self.current_year,
                        self.trail_half_span_yr,
                        steps=steps,
                        mode=self.kinematics_mode,
                    )
                    m = trails.shape[0]
                    t_frac = np.linspace(0.0, 1.0, steps, dtype=np.float32)
                    alpha_arr = 0.14 + 0.68 * t_frac
                    c_arr = np.array([st_map[int(i)] for i in st_trl_idx], dtype=np.float32)
                    seg = np.empty((m, steps - 1, 2, 7), dtype=np.float32)
                    seg[:, :, 0, 0:3] = trails[:, :-1, :]
                    seg[:, :, 1, 0:3] = trails[:, 1:, :]
                    seg[:, :, 0, 3:6] = c_arr[:, None, :]
                    seg[:, :, 1, 3:6] = c_arr[:, None, :]
                    seg[:, :, 0, 6] = alpha_arr[:-1][None, :]
                    seg[:, :, 1, 6] = alpha_arr[1:][None, :]
                    flat_tr = seg.reshape(-1, 7)
                    glBindBuffer(GL_ARRAY_BUFFER, self._stream_trail_vbo)
                    glBufferData(GL_ARRAY_BUFFER, flat_tr.nbytes, flat_tr, GL_DYNAMIC_DRAW)
                    self._stream_trail_verts = len(flat_tr)

                if self.highlight_stream_show_vectors and st_vec_idx.size > 0:
                    pos = self.pos_gl[st_vec_idx]
                    v_gal = self.catalog.vel_gal[st_vec_idx]
                    v_gl = np.empty_like(v_gal)
                    v_gl[:, 0] = v_gal[:, 0]
                    v_gl[:, 1] = v_gal[:, 2]
                    v_gl[:, 2] = -v_gal[:, 1]
                    end = pos + v_gl * 0.11
                    c_arr = np.array([st_map[int(i)] for i in st_vec_idx], dtype=np.float32)
                    v_seg = np.empty((len(st_vec_idx), 2, 7), dtype=np.float32)
                    v_seg[:, 0, 0:3] = pos.astype(np.float32)
                    v_seg[:, 1, 0:3] = end.astype(np.float32)
                    v_seg[:, 0, 3:6] = c_arr
                    v_seg[:, 1, 3:6] = c_arr
                    v_seg[:, 0, 6] = 0.85
                    v_seg[:, 1, 6] = 0.35
                    flat_v = v_seg.reshape(-1, 7)
                    glBindBuffer(GL_ARRAY_BUFFER, self._stream_vec_vbo)
                    glBufferData(GL_ARRAY_BUFFER, flat_v.nbytes, flat_v, GL_DYNAMIC_DRAW)
                    self._stream_vec_verts = len(flat_v)

        # 3. Wide co-moving binary & multiple-system 3D connecting lines (Paket 3)
        if self.highlight_binary_pairs:
            valid_pairs = [
                (ia, ib, mult)
                for ia, ib, mult in self.highlight_binary_pairs
                if 0 <= ia < n_stars and 0 <= ib < n_stars
            ]
            if valid_pairs:
                b_seg = np.empty((len(valid_pairs), 2, 7), dtype=np.float32)
                foc = self.highlight_binary_focus
                for k, (ia, ib, mult) in enumerate(valid_pairs):
                    b_seg[k, 0, 0:3] = self.pos_gl[ia].astype(np.float32)
                    b_seg[k, 1, 0:3] = self.pos_gl[ib].astype(np.float32)
                    is_foc = foc is not None and ((foc[0] == ia and foc[1] == ib) or (foc[0] == ib and foc[1] == ia))
                    if is_foc:
                        col = (1.00, 0.94, 0.42, 0.98)
                    elif mult >= 3:
                        col = (1.00, 0.72, 0.20, 0.84)  # warm gold for triple/quadruple+ systems
                    else:
                        col = (0.28, 0.90, 1.00, 0.72)  # crisp turquoise-cyan for wide binaries
                    b_seg[k, 0, 3:7] = col
                    b_seg[k, 1, 3:7] = col
                flat_b = b_seg.reshape(-1, 7)
                glBindBuffer(GL_ARRAY_BUFFER, self._binary_vbo)
                glBufferData(GL_ARRAY_BUFFER, flat_b.nbytes, flat_b, GL_DYNAMIC_DRAW)
                self._binary_verts = len(flat_b)

        glBindBuffer(GL_ARRAY_BUFFER, 0)

    def _draw_analysis_overlays(self, vp: np.ndarray) -> None:
        if (
            self._enc_verts == 0
            and self._stream_trail_verts == 0
            and self._stream_vec_verts == 0
            and self._binary_verts == 0
        ):
            return
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 1)
        glUniform4f(self._u_simple["u_solid_color"], 1.0, 1.0, 1.0, 1.0)
        glEnableVertexAttribArray(0)
        glEnableVertexAttribArray(1)

        if self._stream_trail_verts > 0:
            glLineWidth(1.5)
            glBindBuffer(GL_ARRAY_BUFFER, self._stream_trail_vbo)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
            glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
            glDrawArrays(GL_LINES, 0, self._stream_trail_verts)

        if self._stream_vec_verts > 0:
            glLineWidth(1.8)
            glBindBuffer(GL_ARRAY_BUFFER, self._stream_vec_vbo)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
            glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
            glDrawArrays(GL_LINES, 0, self._stream_vec_verts)

        if self._binary_verts > 0:
            glLineWidth(1.9)
            glBindBuffer(GL_ARRAY_BUFFER, self._binary_vbo)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
            glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
            glDrawArrays(GL_LINES, 0, self._binary_verts)

        if self._enc_verts > 0:
            glLineWidth(2.6)
            glBindBuffer(GL_ARRAY_BUFFER, self._enc_vbo)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
            glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
            glDrawArrays(GL_LINES, 0, self._enc_verts)

        glDisableVertexAttribArray(1)
        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_star_billboards(self, vp: np.ndarray, eye: np.ndarray, right: np.ndarray, up: np.ndarray) -> None:
        if self._star_draw_count <= 0:
            return
        glEnable(GL_BLEND)
        # True alpha blending preserves vivid spectral colors even when stars overlap in dense regions!
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)

        glUseProgram(self._star_quad_prog)
        glUniformMatrix4fv(self._u_star_q["u_vp"], 1, GL_TRUE, vp)
        glUniform3f(self._u_star_q["u_cam_pos"], float(eye[0]), float(eye[1]), float(eye[2]))
        glUniform3f(self._u_star_q["u_cam_right"], float(right[0]), float(right[1]), float(right[2]))
        glUniform3f(self._u_star_q["u_cam_up"], float(up[0]), float(up[1]), float(up[2]))
        glUniform1f(self._u_star_q["u_size_mult"], float(self.star_size_mult))
        glUniform1f(self._u_star_q["u_min_ang_rad"], 0.0011)
        glUniform1f(self._u_star_q["u_glow_strength"], float(self.star_glow_strength))
        glUniform1f(self._u_star_q["u_time"], float(time.perf_counter() - self._t0))
        glUniform1i(self._u_star_q["u_show_symbols"], 1 if self.show_class_symbols else 0)

        glBindBuffer(GL_ARRAY_BUFFER, self._star_vbo)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self._star_ibo)
        stride = 40  # 10 floats
        glEnableVertexAttribArray(0)
        glEnableVertexAttribArray(1)
        glEnableVertexAttribArray(2)
        glEnableVertexAttribArray(3)
        glEnableVertexAttribArray(4)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(0))
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(12))
        glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(20))
        glVertexAttribPointer(3, 1, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(32))
        glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(36))

        glDrawElements(GL_TRIANGLES, self._star_draw_count * 6, GL_UNSIGNED_INT, ctypes.c_void_p(0))

        for loc in (4, 3, 2, 1, 0):
            glDisableVertexAttribArray(loc)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_closeup_star_spheres(self, vp: np.ndarray, eye: np.ndarray) -> None:
        """Render true 3D animated photosphere spheres for the Sun and any star within close flyby range."""
        if self.pos_gl.shape[0] == 0:
            return
        candidates = set()
        if "sun" in self.catalog.star_index_map:
            candidates.add(self.catalog.star_index_map["sun"])
        if self.selected_id in self.catalog.star_index_map:
            candidates.add(self.catalog.star_index_map[self.selected_id])
        if self.focus_id in self.catalog.star_index_map:
            candidates.add(self.catalog.star_index_map[self.focus_id])

        t_now = float(time.perf_counter() - self._t0)
        glUseProgram(self._sphere_prog)
        glUniform3f(self._u_sphere["u_cam_pos"], float(eye[0]), float(eye[1]), float(eye[2]))
        glUniform1f(self._u_sphere["u_time"], t_now)

        glBindBuffer(GL_ARRAY_BUFFER, self._sphere_vbo)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self._sphere_ibo)
        glEnableVertexAttribArray(0)
        glEnableVertexAttribArray(1)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 24, ctypes.c_void_p(0))
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, 24, ctypes.c_void_p(12))

        for idx in candidates:
            pos = self.pos_gl[idx]
            dist = float(np.linalg.norm(pos - eye))
            r_vis = float(
                self.catalog.vis_radius_physical[idx]
                if self.star_size_mode == "radius"
                else self.catalog.vis_radius_luminosity[idx]
            ) * self.star_size_mult * 0.72
            if dist > max(28.0, r_vis * 45.0):
                continue
            model = np.eye(4, dtype=np.float32)
            model[0, 0] = r_vis
            model[1, 1] = r_vis
            model[2, 2] = r_vis
            model[0:3, 3] = pos.astype(np.float32)
            mvp = vp @ model
            c = self.catalog.colors_rgb[idx]
            glUniformMatrix4fv(self._u_sphere["u_mvp"], 1, GL_TRUE, mvp)
            glUniformMatrix4fv(self._u_sphere["u_model"], 1, GL_TRUE, model)
            glUniform3f(self._u_sphere["u_color"], float(c[0]), float(c[1]), float(c[2]))
            glDrawElements(GL_TRIANGLES, self._sphere_index_count, GL_UNSIGNED_INT, ctypes.c_void_p(0))

        glDisableVertexAttribArray(1)
        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0)

    def _draw_exoplanet_host_rings(self, vp: np.ndarray, right: np.ndarray, up: np.ndarray) -> None:
        if self.visible_indices.size == 0:
            return
        exo_vis = self.visible_indices[self.catalog.has_exo_mask[self.visible_indices]]
        if exo_vis.size == 0:
            return

        vs = self.visual_settings
        c = vs.exo_ring_color_rgb
        segs = 24
        ang = np.linspace(0.0, 2.0 * np.pi, segs, endpoint=False)
        ca = np.cos(ang).astype(np.float32)
        sa = np.sin(ang).astype(np.float32)
        # Unit ring in camera plane
        ring_dirs = (
            right[None, :] * ca[:, None] + up[None, :] * sa[:, None]
        ).astype(np.float32)

        pos = self.pos_gl[exo_vis].astype(np.float32)
        rad = (
            self.catalog.vis_radius_physical[exo_vis]
            if self.star_size_mode == "radius"
            else self.catalog.vis_radius_luminosity[exo_vis]
        ) * self.star_size_mult * 1.9 + 0.16

        # Build GL_LINES ring segments for all exoplanet hosts in ONE draw call!
        m = len(exo_vis)
        p_ring = pos[:, None, :] + ring_dirs[None, :, :] * rad[:, None, None]  # (m, segs, 3)
        p_next = np.roll(p_ring, -1, axis=1)
        lines = np.empty((m, segs, 2, 3), dtype=np.float32)
        lines[:, :, 0, :] = p_ring
        lines[:, :, 1, :] = p_next
        flat = lines.reshape(-1, 3)

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 0)
        glUniform4f(self._u_simple["u_solid_color"], c[0], c[1], c[2], 0.56)
        glLineWidth(float(vs.exo_ring_line_width))

        glBindBuffer(GL_ARRAY_BUFFER, self._dyn_vbo)
        glBufferData(GL_ARRAY_BUFFER, flat.nbytes, flat, GL_DYNAMIC_DRAW)
        glEnableVertexAttribArray(0)
        glDisableVertexAttribArray(1)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
        glDrawArrays(GL_LINES, 0, len(flat))
        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_closeup_exoplanet_orbits(self, vp: np.ndarray, eye: np.ndarray) -> None:
        """When zoomed close to an exoplanet host star, draw animated schematic orbits & planet markers."""
        target_id = self.selected_id if self.selected_id in self.catalog.star_map else self.focus_id
        star = self.catalog.star_map.get(target_id)
        if star is None or not star.exoplanets:
            return
        idx = self.catalog.star_index_map[target_id]
        pos = self.pos_gl[idx]
        cam_dist = float(np.linalg.norm(pos - eye))
        if cam_dist > 26.0:
            return

        r_star = float(
            self.catalog.vis_radius_physical[idx]
            if self.star_size_mode == "radius"
            else self.catalog.vis_radius_luminosity[idx]
        ) * self.star_size_mult

        t_now = float(time.perf_counter() - self._t0)
        segs = 64
        ang = np.linspace(0.0, 2.0 * np.pi, segs, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 0)
        glBindBuffer(GL_ARRAY_BUFFER, self._dyn_vbo)
        glEnableVertexAttribArray(0)
        glDisableVertexAttribArray(1)

        planet_pts = []
        planet_cols = []
        for p_i, pl in enumerate(star.exoplanets[:12]):
            # Logarithmic schematic radius outside the visual star sphere
            a_au = pl.semi_major_axis_au or (0.05 * (p_i + 1))
            r_orb = max(r_star * 1.35 + 0.45 * (p_i + 1), r_star * 1.2 + 0.65 * math.log1p(a_au * 12.0))
            is_hab = pl.is_potentially_habitable
            if is_hab:
                glUniform4f(self._u_simple["u_solid_color"], 0.25, 0.96, 0.62, 0.72)
            else:
                glUniform4f(self._u_simple["u_solid_color"], 0.45, 0.78, 1.0, 0.48)
            glLineWidth(1.4 if is_hab else 1.0)

            pts = np.empty((segs, 3), dtype=np.float32)
            pts[:, 0] = pos[0] + r_orb * ca
            pts[:, 1] = pos[1]
            pts[:, 2] = pos[2] - r_orb * sa
            glBufferData(GL_ARRAY_BUFFER, pts.nbytes, pts, GL_DYNAMIC_DRAW)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
            glDrawArrays(GL_LINE_LOOP, 0, segs)

            # Animated planet dot on its schematic orbit
            per = max(1.5, pl.orbital_period_days or (20.0 * (p_i + 1)))
            omega = 2.2 / math.log1p(per * 0.4)
            theta = t_now * omega + p_i * 1.7
            px = pos[0] + r_orb * math.cos(theta)
            py = pos[1]
            pz = pos[2] - r_orb * math.sin(theta)
            planet_pts.append((px, py, pz))
            planet_cols.append((0.35, 1.0, 0.68, 1.0) if is_hab else (0.75, 0.90, 1.0, 1.0))

        # Draw planet markers
        if planet_pts:
            packed = np.empty((len(planet_pts), 7), dtype=np.float32)
            for k, (pt, pc) in enumerate(zip(planet_pts, planet_cols)):
                packed[k, 0:3] = pt
                packed[k, 3:7] = pc
            glUniform1i(self._u_simple["u_use_vertex_color"], 1)
            glUniform4f(self._u_simple["u_solid_color"], 1.0, 1.0, 1.0, 1.0)
            glUniform1f(self._u_simple["u_point_size"], 7.0)
            glBufferData(GL_ARRAY_BUFFER, packed.nbytes, packed, GL_DYNAMIC_DRAW)
            glEnableVertexAttribArray(1)
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(0))
            glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 28, ctypes.c_void_p(12))
            glDrawArrays(GL_POINTS, 0, len(planet_pts))
            glDisableVertexAttribArray(1)

        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    def _draw_selection_reticle(
        self, vp: np.ndarray, eye: np.ndarray, right: np.ndarray, up: np.ndarray
    ) -> None:
        if not self.selected_id or self.selected_id not in self.catalog.star_index_map:
            return
        idx = self.catalog.star_index_map[self.selected_id]
        pos = self.pos_gl[idx]
        dist = max(0.5, float(np.linalg.norm(pos - eye)))
        r_vis = float(
            self.catalog.vis_radius_physical[idx]
            if self.star_size_mode == "radius"
            else self.catalog.vis_radius_luminosity[idx]
        ) * self.star_size_mult
        ret_r = max(r_vis * 1.9, dist * 0.022)

        segs = 48
        ang = np.linspace(0.0, 2.0 * np.pi, segs, endpoint=False)
        pts = (
            pos[None, :]
            + (right[None, :] * np.cos(ang)[:, None] + up[None, :] * np.sin(ang)[:, None]) * ret_r
        ).astype(np.float32)

        # 4 outer crosshair ticks
        ticks = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            dvec = right * dx + up * dy
            ticks.append((pos + dvec * (ret_r * 1.15)).astype(np.float32))
            ticks.append((pos + dvec * (ret_r * 1.55)).astype(np.float32))
        tick_arr = np.asarray(ticks, dtype=np.float32)

        sc = self.visual_settings.selection_color_rgb
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glUseProgram(self._simple_prog)
        glUniformMatrix4fv(self._u_simple["u_mvp"], 1, GL_TRUE, vp)
        glUniform1i(self._u_simple["u_use_vertex_color"], 0)
        glUniform4f(self._u_simple["u_solid_color"], sc[0], sc[1], sc[2], 0.92)
        glLineWidth(1.8)

        glBindBuffer(GL_ARRAY_BUFFER, self._dyn_vbo)
        glEnableVertexAttribArray(0)
        glDisableVertexAttribArray(1)
        glBufferData(GL_ARRAY_BUFFER, pts.nbytes, pts, GL_DYNAMIC_DRAW)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, ctypes.c_void_p(0))
        glDrawArrays(GL_LINE_LOOP, 0, segs)

        glBufferData(GL_ARRAY_BUFFER, tick_arr.nbytes, tick_arr, GL_DYNAMIC_DRAW)
        glDrawArrays(GL_LINES, 0, len(tick_arr))

        glDisableVertexAttribArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)

    # ------------------------------------------------------------------
    # Async double-buffered OpenGL PBO capture (for MP4 video recording)
    # ------------------------------------------------------------------
    def _capture_video_frame_pbo(self) -> None:
        cb = self._video_capture_callback
        if cb is None:
            return
        now = time.monotonic()
        if now < self._video_next_capture_t:
            return
        self._video_next_capture_t = now + self._video_capture_interval

        dpr = max(1.0, float(self.devicePixelRatioF()))
        pw = max(1, int(round(self.width() * dpr)))
        ph = max(1, int(round(self.height() * dpr)))
        nbytes = pw * ph * 4

        draw_fbo = int(self.defaultFramebufferObject())
        samples = 0
        try:
            samples = int(glGetIntegerv(GL_SAMPLES))
        except Exception:
            samples = 0

        try:
            if self._pbo_size != (pw, ph) or len(self._pbo_ids) != 2:
                if self._pbo_ids:
                    glDeleteBuffers(len(self._pbo_ids), self._pbo_ids)
                if self._pbo_resolve_fbo:
                    glDeleteFramebuffers(1, [self._pbo_resolve_fbo])
                    self._pbo_resolve_fbo = 0
                if self._pbo_resolve_rbo:
                    glDeleteRenderbuffers(1, [self._pbo_resolve_rbo])
                    self._pbo_resolve_rbo = 0

                ids = glGenBuffers(2)
                self._pbo_ids = [int(ids[0]), int(ids[1])] if hasattr(ids, "__len__") else [int(ids)]
                for pid in self._pbo_ids:
                    glBindBuffer(GL_PIXEL_PACK_BUFFER, pid)
                    glBufferData(GL_PIXEL_PACK_BUFFER, nbytes, None, GL_STREAM_READ)
                glBindBuffer(GL_PIXEL_PACK_BUFFER, 0)

                if samples > 0:
                    fbo = int(glGenFramebuffers(1))
                    rbo = int(glGenRenderbuffers(1))
                    glBindRenderbuffer(GL_RENDERBUFFER, rbo)
                    glRenderbufferStorage(GL_RENDERBUFFER, GL_RGBA8, pw, ph)
                    glBindFramebuffer(GL_FRAMEBUFFER, fbo)
                    glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER, rbo)
                    glBindFramebuffer(GL_FRAMEBUFFER, draw_fbo)
                    self._pbo_resolve_fbo = fbo
                    self._pbo_resolve_rbo = rbo

                self._pbo_size = (pw, ph)
                self._pbo_primed = False

            if samples > 0 and self._pbo_resolve_fbo:
                glBindFramebuffer(GL_READ_FRAMEBUFFER, draw_fbo)
                glBindFramebuffer(GL_DRAW_FRAMEBUFFER, self._pbo_resolve_fbo)
                glBlitFramebuffer(0, 0, pw, ph, 0, 0, pw, ph, GL_COLOR_BUFFER_BIT, GL_NEAREST)
                glBindFramebuffer(GL_READ_FRAMEBUFFER, self._pbo_resolve_fbo)

            write_idx = self._pbo_idx
            read_idx = 1 - write_idx

            glBindBuffer(GL_PIXEL_PACK_BUFFER, self._pbo_ids[write_idx])
            glPixelStorei(GL_PACK_ALIGNMENT, 4)
            glReadPixels(0, 0, pw, ph, GL_BGRA, GL_UNSIGNED_BYTE, ctypes.c_void_p(0))
            self._pbo_pending_ts[write_idx] = now

            raw_gl: Optional[bytes] = None
            frame_ts = now
            if self._pbo_primed:
                glBindBuffer(GL_PIXEL_PACK_BUFFER, self._pbo_ids[read_idx])
                ptr = glMapBuffer(GL_PIXEL_PACK_BUFFER, GL_READ_ONLY)
                if ptr:
                    raw_gl = ctypes.string_at(ptr, nbytes)
                    glUnmapBuffer(GL_PIXEL_PACK_BUFFER)
                    frame_ts = self._pbo_pending_ts[read_idx]

            glBindBuffer(GL_PIXEL_PACK_BUFFER, 0)
            if samples > 0 and self._pbo_resolve_fbo:
                glBindFramebuffer(GL_FRAMEBUFFER, draw_fbo)
            self._pbo_idx = read_idx
            self._pbo_primed = True
        except Exception:
            glBindBuffer(GL_PIXEL_PACK_BUFFER, 0)
            glBindFramebuffer(GL_FRAMEBUFFER, draw_fbo)
            buf = (ctypes.c_ubyte * nbytes)()
            glPixelStorei(GL_PACK_ALIGNMENT, 4)
            glReadPixels(0, 0, pw, ph, GL_BGRA, GL_UNSIGNED_BYTE, buf)
            raw_gl = bytes(buf)
            frame_ts = now

        if raw_gl is not None:
            overlay_snap = self._overlay.get_overlay_snapshot()
            cb(frame_ts, raw_gl, pw, ph, overlay_snap)

    # ------------------------------------------------------------------
    # 2D Labels, HUD, and Spectral Legend (QPainter)
    # ------------------------------------------------------------------
    def _paint_overlay_2d(self, painter: QPainter, w: int, h: int) -> None:
        if self.show_labels:
            self._draw_labels_2d(painter, w, h)
        if self.progenitor_filter_mode != "none":
            self._draw_progenitor_markers_2d(painter, w, h)
        if self.show_hud:
            self._draw_hud_2d(painter, w, h)
        if self.show_spectral_legend:
            self._draw_spectral_legend_2d(painter, w, h)

    def _draw_progenitor_markers_2d(self, painter: QPainter, w: int, h: int) -> None:
        """Draw crisp 2D reticles (double ring for binary channels) and tags for NS/BH candidates."""
        if self._last_vp is None or self.progenitor_filter_mode == "none":
            return
        rem_sum = classify_remnant_candidates(
            self.catalog, include_binaries=self.progenitor_include_binaries
        )
        cand_list: List[int] = []
        if self.progenitor_filter_mode in ("ns", "both"):
            cand_list.extend(int(i) for i in rem_sum.ns_indices)
        if self.progenitor_filter_mode in ("bh", "both"):
            cand_list.extend(int(i) for i in rem_sum.bh_indices)
        if not cand_list:
            return

        # Restrict to candidates within current display radius
        max_r = float(self.max_distance_ly) + 0.01
        in_range = [i for i in cand_list if float(np.linalg.norm(self.pos_gl[i])) <= max_r]
        if not in_range:
            return
        pts = self.pos_gl[np.array(in_range, dtype=np.int32)]
        sx, sy, _, valid = self.camera.project_points_batch(pts, self._last_vp, w, h)
        lang = get_language()
        bin_word = "Binär" if lang == "de" else "Binary"
        bh_tag = "SL" if lang == "de" else "BH"
        painter.setFont(self._font_label_sm)

        for k, s_idx in enumerate(in_range):
            if not valid[k]:
                continue
            x, y = float(sx[k]), float(sy[k])
            if x < -12 or x > w + 12 or y < -12 or y > h + 12:
                continue
            rec = rem_sum.records_by_idx.get(s_idx)
            if rec is None:
                continue
            star = self.catalog.stars[s_idx]
            if rec.remnant_type == "bh":
                col = QColor(255, 138, 72) if rec.is_binary else QColor(255, 76, 128)
                type_lbl = bh_tag
            else:
                col = QColor(96, 224, 255) if rec.is_binary else QColor(196, 132, 255)
                type_lbl = "NS"

            painter.setBrush(Qt.BrushStyle.NoBrush)
            if rec.is_binary:
                # Concentric double ring marks an interacting binary system
                painter.setPen(QPen(col, 1.5))
                painter.drawEllipse(QPointF(x, y), 9.0, 9.0)
                pen_in = QPen(col, 1.0, Qt.PenStyle.DashLine)
                painter.setPen(pen_in)
                painter.drawEllipse(QPointF(x, y), 14.5, 14.5)
            else:
                painter.setPen(QPen(col, 1.6))
                painter.drawEllipse(QPointF(x, y), 10.5, 10.5)

            if rec.channel == "binary_aic":
                ch_tag = f"{type_lbl} · {bin_word} AIC"
            elif rec.channel == "binary_dwd_merger":
                ch_tag = f"{type_lbl} · DWD {fmt_float(rec.total_mass_solar, 2)} M☉"
            elif rec.is_binary:
                ch_tag = f"{type_lbl} · {bin_word} {fmt_float(rec.total_mass_solar, 1)} M☉"
            else:
                ch_tag = f"{type_lbl} · {fmt_float(rec.primary_mass_solar, 1)} M☉"

            tag = f"{star.display_name(lang)}  [{ch_tag}]"
            self._draw_label_shadow(painter, x + 17.0, y + 4.0, tag, col)

    def _draw_label_shadow(self, painter: QPainter, x: float, y: float, text: str, col: QColor) -> None:
        painter.setPen(QColor(0, 0, 0, 210))
        painter.drawText(QPointF(x + 1.0, y + 1.0), text)
        painter.setPen(col)
        painter.drawText(QPointF(x, y), text)

    def _draw_labels_2d(self, painter: QPainter, w: int, h: int) -> None:
        lang = get_language()
        occupied: List[Tuple[float, float]] = []

        # 1. Galactic axis / distance ring reference labels
        if self.show_galactic_grid:
            painter.setFont(self._font_label_sm)
            max_r = max(25.0, float(self.max_distance_ly))
            ref_pts = np.array(
                [
                    [max_r * 1.07, 0.0, 0.0],
                    [0.0, 0.0, -max_r * 1.07],
                    [max_r, 0.0, 0.0],
                    [max_r * 0.5, 0.0, 0.0],
                ],
                dtype=np.float64,
            )
            sx, sy, _, valid = self.camera.project_points_batch(ref_pts, self._last_vp, w, h)
            lbls = [
                ("→ Gal. Zentrum (l=0°)" if lang == "de" else "→ Galactic Center (l=0°)", QColor(255, 196, 100, 210)),
                ("→ Gal. Rotation (l=90°)" if lang == "de" else "→ Galactic Rotation (l=90°)", QColor(120, 215, 255, 200)),
                (f"{int(round(max_r))} Lj" if lang == "de" else f"{int(round(max_r))} ly", QColor(120, 175, 235, 185)),
                (f"{int(round(max_r * 0.5))} Lj" if lang == "de" else f"{int(round(max_r * 0.5))} ly", QColor(120, 175, 235, 165)),
            ]
            for k, (txt, col) in enumerate(lbls):
                if valid[k] and 10 < sx[k] < w - 120 and 18 < sy[k] < h - 18:
                    self._draw_label_shadow(painter, float(sx[k]) + 4, float(sy[k]) - 3, txt, col)

        # 1b. Highlighted Star-to-Star Encounter midpoint & star labels
        enc_labeled: set[int] = set()
        if self.highlight_encounter is not None and self.pos_gl.shape[0] == len(self.catalog.stars):
            ea, eb, yr_min, d_min, d_err, t_err, err_meas = self.highlight_encounter
            if 0 <= ea < self.pos_gl.shape[0] and 0 <= eb < self.pos_gl.shape[0]:
                enc_labeled.add(int(ea))
                enc_labeled.add(int(eb))
                # Project current positions of A, B and midpoint
                pa = self.pos_gl[ea]
                pb = self.pos_gl[eb]
                pmid = 0.5 * (pa + pb)
                pts_e = np.stack([pa, pb, pmid], axis=0)
                ex, ey, _, ev = self.camera.project_points_batch(pts_e, self._last_vp, w, h)
                painter.setFont(self._font_label_lg)
                unit_ly = "Lj" if lang == "de" else "ly"
                pm_sym = "±" if err_meas else "~±"
                if ev[2]:
                    d_err_s = f" {pm_sym}{fmt_float(d_err, 3)}" if d_err > 1e-4 else ""
                    t_err_s = f" {pm_sym}{fmt_int(int(round(t_err)))}" if t_err >= 1.0 else ""
                    tag = f"⚡ d_min = {fmt_float(d_min, 3)}{d_err_s} {unit_ly} ({fmt_year(yr_min)}{t_err_s})"
                    self._draw_label_shadow(painter, float(ex[2]) + 14, float(ey[2]) - 24, tag, QColor(90, 255, 215))
                if ev[0]:
                    self._draw_label_shadow(painter, float(ex[0]) + 14, float(ey[0]) - 5, f"★ A: {self.catalog.stars[ea].display_name(lang)}", QColor(255, 220, 90))
                    occupied.append((float(ex[0]), float(ey[0])))
                if ev[1]:
                    self._draw_label_shadow(painter, float(ex[1]) + 14, float(ey[1]) + 15, f"★ B: {self.catalog.stars[eb].display_name(lang)}", QColor(255, 130, 235))
                    occupied.append((float(ex[1]), float(ey[1])))

        # 1c. Highlighted Wide Binary / Multiple System focus label
        if self.highlight_binary_focus is not None and self.pos_gl.shape[0] == len(self.catalog.stars):
            ba, bb, sep_ly, mult = self.highlight_binary_focus
            if 0 <= ba < self.pos_gl.shape[0] and 0 <= bb < self.pos_gl.shape[0]:
                enc_labeled.add(int(ba))
                enc_labeled.add(int(bb))
                pa = self.pos_gl[ba]
                pb = self.pos_gl[bb]
                pmid = 0.5 * (pa + pb)
                pts_b = np.stack([pa, pb, pmid], axis=0)
                bx, by, _, bv = self.camera.project_points_batch(pts_b, self._last_vp, w, h)
                painter.setFont(self._font_label_lg)
                unit_ly = "Lj" if lang == "de" else "ly"
                unit_au = "AE" if lang == "de" else "AU"
                sep_au = sep_ly * 63241.077
                sep_txt = f"{fmt_int(int(round(sep_au)))} {unit_au}" if sep_ly < 0.05 else f"{fmt_float(sep_ly, 3)} {unit_ly}"
                badge_col = QColor(255, 214, 96) if mult >= 3 else QColor(102, 240, 255)
                if bv[2]:
                    tag = f"⛓ {mult}×  Δ = {sep_txt}"
                    self._draw_label_shadow(painter, float(bx[2]) + 12, float(by[2]) - 22, tag, badge_col)
                if bv[0]:
                    self._draw_label_shadow(painter, float(bx[0]) + 12, float(by[0]) - 4, f"A: {self.catalog.stars[ba].display_name(lang)}", QColor(235, 248, 255))
                    occupied.append((float(bx[0]), float(by[0])))
                if bv[1]:
                    self._draw_label_shadow(painter, float(bx[1]) + 12, float(by[1]) + 14, f"B: {self.catalog.stars[bb].display_name(lang)}", QColor(168, 232, 255))
                    occupied.append((float(bx[1]), float(by[1])))

        # Avoid duplicating labels for active progenitor candidates (drawn with dedicated reticles & tags)
        if self.progenitor_filter_mode != "none":
            rem_sum = classify_remnant_candidates(
                self.catalog, include_binaries=self.progenitor_include_binaries
            )
            if self.progenitor_filter_mode in ("ns", "both"):
                enc_labeled.update(int(i) for i in rem_sum.ns_indices)
            if self.progenitor_filter_mode in ("bh", "both"):
                enc_labeled.update(int(i) for i in rem_sum.bh_indices)

        # 2. Star labels: prioritized (Sun, Selected, Famous, Exoplanet hosts, Brightest, Closest to camera)
        vis = self.visible_indices
        if vis.size == 0 or self.pos_gl.shape[0] == 0:
            return

        # Compute priority candidates (~140 max projected for crisp, clutter-free labels)
        cam_dists = np.linalg.norm(self.pos_gl[vis] - self._last_eye[None, :], axis=1)
        priority_score = np.full(vis.size, 100.0, dtype=np.float64)
        priority_score -= self.catalog.is_famous_mask[vis].astype(np.float64) * 50.0
        priority_score -= self.catalog.has_exo_mask[vis].astype(np.float64) * 28.0
        priority_score += np.clip(self.catalog.app_mags[vis], -2.0, 18.0) * 2.5
        priority_score += np.clip(cam_dists * 0.45, 0.0, 45.0)

        sun_i = self.catalog.star_index_map.get("sun", -1)
        sel_i = self.catalog.star_index_map.get(self.selected_id, -1)
        priority_score[vis == sun_i] = -1000.0
        priority_score[vis == sel_i] = -999.0

        top_k = min(vis.size, 130)
        cand_local = np.argpartition(priority_score, top_k - 1)[:top_k]
        cand_local = cand_local[np.argsort(priority_score[cand_local])]
        cand_idx = vis[cand_local]

        sx, sy, _, valid = self.camera.project_points_batch(self.pos_gl[cand_idx], self._last_vp, w, h)
        drawn = 0
        for pos_k, s_idx in enumerate(cand_idx):
            if not valid[pos_k] or int(s_idx) in enc_labeled:
                continue
            x, y = float(sx[pos_k]), float(sy[pos_k])
            if x < 8 or x > w - 60 or y < 16 or y > h - 22:
                continue

            star = self.catalog.stars[int(s_idx)]
            is_sun = star.star_id == "sun"
            is_sel = star.star_id == self.selected_id
            # Skip unnamed faint Gaia IDs unless selected or very close (< 15 ly from camera)
            cam_d = float(np.linalg.norm(self.pos_gl[int(s_idx)] - self._last_eye))
            if not (is_sun or is_sel or star.is_famous or star.exoplanets):
                if star.name.startswith("Gaia DR3") and cam_d > 14.0:
                    continue
                if drawn >= 55:
                    continue

            if not (is_sun or is_sel):
                if any(abs(x - ox) < 76 and abs(y - oy) < 17 for ox, oy in occupied):
                    continue

            label = star.display_name(lang)
            if self.show_class_symbols:
                if star.spectral_class == "D":
                    label = f"◇ {label}"
                elif star.spectral_class == "NS":
                    label = f"✦ {label}"
            if star.exoplanets:
                label = f"{label}  🪐{len(star.exoplanets)}"
            if is_sun:
                label = f"☀ {label}"

            if is_sel:
                painter.setFont(self._font_label_lg)
                col = QColor(115, 240, 255)
            elif is_sun:
                painter.setFont(self._font_label_lg)
                col = QColor(255, 224, 118)
            elif star.exoplanets:
                painter.setFont(self._font_label_sm)
                col = QColor(110, 240, 195)
            elif star.spectral_class == "NS":
                painter.setFont(self._font_label_lg)
                col = QColor(205, 175, 255)
            elif star.spectral_class == "D" and star.is_famous:
                painter.setFont(self._font_label_sm)
                col = QColor(160, 232, 255)
            elif star.spectral_class == "RG" and star.is_famous:
                painter.setFont(self._font_label_sm)
                col = QColor(255, 185, 145)
            elif star.is_famous:
                painter.setFont(self._font_label_sm)
                col = QColor(225, 236, 252)
            else:
                painter.setFont(self._font_label_sm)
                col = QColor(168, 192, 222, 210)

            self._draw_label_shadow(painter, x + 9.0, y - 5.0, label, col)
            occupied.append((x, y))
            drawn += 1
            if drawn >= 75:
                break

    def _draw_hud_2d(self, painter: QPainter, w: int, h: int) -> None:
        lang = get_language()
        epoch_str = fmt_year(self.current_year)
        state_str = tr("hud_anim") if self.is_playing else tr("hud_paused")

        # Format speed
        abs_y = abs(self.sim_years_per_sec)
        sign = "-" if self.sim_years_per_sec < 0 else ""
        if abs_y >= 1000.0:
            spd_str = f"{sign}{fmt_float(abs_y / 1000.0, 1)} kyr/s"
        else:
            spd_str = f"{sign}{fmt_float(abs_y, 0)} {'J/s' if lang == 'de' else 'yr/s'}"

        cam_dist = float(np.linalg.norm(self.camera.eye_position))
        mode_lbl = tr("cam_mode_fly") if self.camera.mode == SpaceCamera.MODE_FLY else tr("cam_mode_orbit")

        box_w = 328
        box_h = 114
        bx = w - box_w - 14
        by = 14

        painter.setPen(QPen(QColor(70, 145, 215, 135), 1.0))
        painter.setBrush(QColor(10, 16, 28, 200))
        painter.drawRoundedRect(bx, by, box_w, box_h, 8, 8)

        painter.setFont(self._font_hud_title)
        painter.setPen(QColor(145, 225, 255))
        painter.drawText(bx + 12, by + 23, f"{tr('lbl_epoch_year')} {epoch_str}")

        painter.setFont(self._font_hud_body)
        painter.setPen(QColor(215, 225, 240))
        painter.drawText(bx + 12, by + 44, f"{state_str}   |   {tr('hud_speed', speed=spd_str)}")
        painter.drawText(
            bx + 12,
            by + 63,
            f"{tr('hud_focus', name=self._get_focus_display_name())}   |   {self._current_fps:.0f} FPS",
        )
        painter.setPen(QColor(155, 195, 230))
        painter.drawText(
            bx + 12,
            by + 82,
            tr("hud_stars", vis=fmt_int(int(self.visible_indices.size)), rad=int(round(self.max_distance_ly))),
        )
        painter.setPen(QColor(140, 175, 210))
        painter.drawText(
            bx + 12,
            by + 101,
            tr("hud_cam_pos", dist=fmt_float(cam_dist, 1), mode=mode_lbl),
        )

        # Bottom-left control status hint
        sm_connected = self.spacemouse.is_connected
        sm_txt = (
            tr("hud_sm_active", name=self.spacemouse.device_name)
            if sm_connected
            else tr("hud_mouse_hint")
        )
        painter.setFont(self._font_hud_body)
        painter.setPen(QColor(110, 235, 165, 215) if sm_connected else QColor(165, 180, 200, 180))
        painter.drawText(14, h - 14, sm_txt)

        # Top-left status badge when Neutron Star / Black Hole progenitor filter is active
        if self.progenitor_filter_mode != "none":
            rem_sum = classify_remnant_candidates(
                self.catalog, include_binaries=self.progenitor_include_binaries
            )
            max_r = float(self.max_distance_ly) + 0.01
            in_r = lambda arr: int(np.sum(np.linalg.norm(self.pos_gl[arr], axis=1) <= max_r)) if arr.size > 0 else 0
            n_s_ns = in_r(rem_sum.single_ns_indices)
            n_b_ns = in_r(rem_sum.binary_ns_indices)
            n_ns = n_s_ns + n_b_ns
            n_s_bh = in_r(rem_sum.single_bh_indices)
            n_b_bh = in_r(rem_sum.binary_bh_indices)
            n_bh = n_s_bh + n_b_bh

            if self.progenitor_filter_mode == "ns":
                b_txt = (
                    tr("hud_prog_ns_bin", n=fmt_int(n_ns), s=fmt_int(n_s_ns), b=fmt_int(n_b_ns))
                    if self.progenitor_include_binaries
                    else tr("hud_prog_ns", n=fmt_int(n_ns))
                )
                b_col = QColor(115, 224, 255) if (n_b_ns > 0 and n_s_ns == 0) else QColor(195, 130, 255)
            elif self.progenitor_filter_mode == "bh":
                b_txt = (
                    tr("hud_prog_bh_bin", n=fmt_int(n_bh), s=fmt_int(n_s_bh), b=fmt_int(n_b_bh))
                    if self.progenitor_include_binaries
                    else tr("hud_prog_bh", n=fmt_int(n_bh))
                )
                b_col = QColor(255, 138, 72) if (n_b_bh > 0 and n_s_bh == 0) else QColor(255, 92, 132)
            else:
                b_txt = tr("hud_prog_both", ns=fmt_int(n_ns), bh=fmt_int(n_bh))
                if self.progenitor_include_binaries:
                    b_txt += f"  ({tr('prog_bin_short', b=fmt_int(n_b_ns + n_b_bh))})"
                b_col = QColor(255, 165, 210)
            mode_tag = tr("prog_tag_iso") if self.progenitor_isolate else tr("prog_tag_hl")
            full_b = f"● {b_txt}  ({mode_tag})"
            painter.setFont(self._font_hud_body)
            fm = painter.fontMetrics()
            bw = min(w - 360, max(300, fm.horizontalAdvance(full_b) + 28))
            painter.setPen(QPen(b_col, 1.1))
            painter.setBrush(QColor(16, 12, 28, 212))
            painter.drawRoundedRect(14, 14, bw, 30, 7, 7)
            painter.setPen(b_col)
            painter.drawText(24, 33, full_b)

    def _draw_spectral_legend_2d(self, painter: QPainter, w: int, h: int) -> None:
        if self.star_color_mode != "spectral":
            self._draw_color_mode_legend_2d(painter, w, h)
            return

        items = [
            ("O/B", 16000.0, "B", 5.6),
            ("A", 8800.0, "A", 4.8),
            ("F", 6600.0, "F", 4.3),
            ("G", 5772.0, "G", 3.9),
            ("K", 4500.0, "K", 3.4),
            ("M", 3150.0, "M", 2.7),
            ("RG", 3900.0, "RG", 6.6),
            ("D", 11000.0, "D", 2.2),
            ("L/T", 1400.0, "L", 2.4),
            ("NS", 500000.0, "NS", 2.2),
        ]
        box_w = 368
        box_h = 62
        bx = w - box_w - 14
        by = h - box_h - 14
        if bx < 180:
            return

        painter.setPen(QPen(QColor(65, 125, 190, 120), 1.0))
        painter.setBrush(QColor(10, 16, 28, 195))
        painter.drawRoundedRect(bx, by, box_w, box_h, 7, 7)

        painter.setFont(self._font_legend)
        painter.setPen(QColor(155, 195, 235))
        painter.drawText(bx + 10, by + 16, tr("legend_title"))

        step_x = (box_w - 22) / float(len(items))
        cy = by + 35
        for i, (lbl, teff, sp, rad_px) in enumerate(items):
            cx = bx + 18 + i * step_x
            r, g, b = teff_to_rgb(teff, sp)
            qcol = QColor(int(r * 255), int(g * 255), int(b * 255))

            # Soft halo
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(qcol.red(), qcol.green(), qcol.blue(), 80))
            painter.drawEllipse(QPointF(cx, cy), rad_px * 1.55, rad_px * 1.55)
            # Core dot
            painter.setBrush(qcol)
            painter.drawEllipse(QPointF(cx, cy), rad_px, rad_px)

            # Distinct classification symbols matching the 3D shader
            if sp == "RG":
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(255, 110, 60, 185), 1.1))
                painter.drawEllipse(QPointF(cx, cy), rad_px + 2.4, rad_px + 2.4)
            elif sp == "D":
                # White Dwarf diamond symbol ◇
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(145, 232, 255, 235), 1.25))
                d = 6.2
                pts = [QPointF(cx, cy - d), QPointF(cx + d, cy), QPointF(cx, cy + d), QPointF(cx - d, cy)]
                painter.drawPolygon(pts)
            elif sp == "NS":
                # Neutron Star pulsar ring + diagonal twin beams
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(195, 160, 255, 240), 1.25))
                painter.drawEllipse(QPointF(cx, cy), 4.4, 4.4)
                painter.drawLine(QPointF(cx - 7.5, cy + 7.5), QPointF(cx - 3.2, cy + 3.2))
                painter.drawLine(QPointF(cx + 3.2, cy - 3.2), QPointF(cx + 7.5, cy - 7.5))

            # Spectral label
            painter.setPen(QColor(215, 228, 245))
            x_off = 9 if len(lbl) >= 3 else (7 if len(lbl) == 2 else 4)
            painter.drawText(QPointF(cx - x_off, by + 56), lbl)

    def _draw_color_mode_legend_2d(self, painter: QPainter, w: int, h: int) -> None:
        """Dynamic bottom-right legend matching active non-spectral 3D color mode."""
        is_de = get_language() == "de"
        box_w = 368
        box_h = 62
        bx = w - box_w - 14
        by = h - box_h - 14
        if bx < 180:
            return

        painter.setPen(QPen(QColor(65, 125, 190, 120), 1.0))
        painter.setBrush(QColor(10, 16, 28, 198))
        painter.drawRoundedRect(bx, by, box_w, box_h, 7, 7)

        painter.setFont(self._font_legend)
        painter.setPen(QColor(155, 195, 235))

        mode = self.star_color_mode
        if mode == "speed":
            painter.drawText(bx + 10, by + 16, tr("legend_mode_speed"))
            bar_x, bar_y, bar_w, bar_h = bx + 12, by + 24, box_w - 24, 12
            grad = QLinearGradient(bar_x, bar_y, bar_x + bar_w, bar_y)
            grad.setColorAt(0.00, QColor(56, 122, 250))
            grad.setColorAt(0.16, QColor(46, 199, 250))
            grad.setColorAt(0.34, QColor(61, 235, 143))
            grad.setColorAt(0.56, QColor(250, 214, 56))
            grad.setColorAt(0.78, QColor(255, 92, 56))
            grad.setColorAt(1.00, QColor(255, 235, 245))
            painter.setPen(QPen(QColor(90, 130, 175, 140), 0.8))
            painter.setBrush(grad)
            painter.drawRoundedRect(bar_x, bar_y, bar_w, bar_h, 3, 3)
            painter.setPen(QColor(215, 228, 245))
            for frac, lbl in [(0.0, "0"), (0.20, "30"), (0.40, "60"), (0.65, "100"), (0.90, "150+ km/s")]:
                painter.drawText(QPointF(bar_x + frac * (bar_w - 42), by + 53), lbl)
        elif mode == "population":
            painter.drawText(bx + 10, by + 16, tr("legend_mode_pop"))
            entries = [
                (QColor(92, 173, 255), "Dünne (<50)" if is_de else "Thin (<50)"),
                (QColor(255, 173, 46), "Dicke (50–180)" if is_de else "Thick (50–180)"),
                (QColor(255, 61, 112), "Halo (≥180)"),
                (QColor(78, 92, 118), "Ohne RV" if is_de else "No RV"),
            ]
            xs = [bx + 14, bx + 104, bx + 206, bx + 294]
            cy = by + 39
            for (qc, txt), x0 in zip(entries, xs):
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(qc)
                painter.drawEllipse(QPointF(x0 + 5, cy), 4.6, 4.6)
                painter.setPen(QColor(215, 228, 245))
                painter.drawText(QPointF(x0 + 13, cy + 4), txt)
        elif mode == "vertical_w":
            painter.drawText(bx + 10, by + 16, tr("legend_mode_w"))
            bar_x, bar_y, bar_w, bar_h = bx + 12, by + 24, box_w - 24, 12
            grad = QLinearGradient(bar_x, bar_y, bar_x + bar_w, bar_y)
            grad.setColorAt(0.00, QColor(255, 76, 46))
            grad.setColorAt(0.28, QColor(250, 153, 76))
            grad.setColorAt(0.50, QColor(220, 224, 235))
            grad.setColorAt(0.72, QColor(87, 199, 250))
            grad.setColorAt(1.00, QColor(36, 158, 255))
            painter.setPen(QPen(QColor(90, 130, 175, 140), 0.8))
            painter.setBrush(grad)
            painter.drawRoundedRect(bar_x, bar_y, bar_w, bar_h, 3, 3)
            painter.setPen(QColor(215, 228, 245))
            painter.drawText(QPointF(bar_x, by + 53), "−50 km/s (Süd)" if is_de else "−50 km/s (South)")
            painter.drawText(QPointF(bar_x + bar_w * 0.48, by + 53), "0")
            painter.drawText(QPointF(bar_x + bar_w - 98, by + 53), "+50 km/s (Nord)" if is_de else "+50 km/s (North)")
        elif mode == "stream":
            painter.drawText(bx + 10, by + 16, tr("legend_mode_stream"))
            entries = [
                (QColor(255, 173, 46), "Hyaden" if is_de else "Hyades"),
                (QColor(71, 189, 255), "Plejaden" if is_de else "Pleiades"),
                (QColor(77, 240, 148), "Ursa Maj."),
                (QColor(245, 219, 66), "Coma"),
                (QColor(255, 102, 173), "Herkules" if is_de else "Hercules"),
                (QColor(255, 66, 77), "Halo"),
            ]
            step = (box_w - 20) / float(len(entries))
            cy = by + 39
            for i, (qc, txt) in enumerate(entries):
                x0 = bx + 12 + i * step
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(qc)
                painter.drawEllipse(QPointF(x0 + 4, cy), 4.0, 4.0)
                painter.setPen(QColor(215, 228, 245))
                painter.drawText(QPointF(x0 + 11, cy + 4), txt)

    # ------------------------------------------------------------------
    # Mouse & Keyboard Interaction + 3D Star Picking
    # ------------------------------------------------------------------
    def _pick_star(self, mx: float, my: float) -> Optional[str]:
        vis = self.visible_indices
        if vis.size == 0 or self.pos_gl.shape[0] == 0:
            return None
        w = max(1, self.width())
        h = max(1, self.height())
        sx, sy, ndc_z, valid = self.camera.project_points_batch(self.pos_gl[vis], self._last_vp, w, h)
        dx = sx - mx
        dy = sy - my
        dist_px = np.hypot(dx, dy)
        hit_mask = valid & (dist_px <= 18.0)
        if not np.any(hit_mask):
            return None

        cand = np.flatnonzero(hit_mask)
        # Prefer closest to cursor, breaking ties by nearer 3D depth
        score = dist_px[cand] + (ndc_z[cand] + 1.0) * 4.0
        best_local = int(cand[np.argmin(score)])
        best_star_idx = int(vis[best_local])
        return self.catalog.stars[best_star_idx].star_id

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._last_mouse_pos = event.position().toPoint()
        self._press_pos = self._last_mouse_pos
        self._mouse_button = event.button()
        self._mouse_moved = False
        self.setFocus()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._last_mouse_pos is None or self._mouse_button == Qt.MouseButton.NoButton:
            return
        pos = event.position().toPoint()
        dx = pos.x() - self._last_mouse_pos.x()
        dy = pos.y() - self._last_mouse_pos.y()
        self._last_mouse_pos = pos

        if self._press_pos is not None:
            if abs(pos.x() - self._press_pos.x()) + abs(pos.y() - self._press_pos.y()) > 4:
                self._mouse_moved = True

        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if self._mouse_button == Qt.MouseButton.LeftButton and not shift:
            self.camera.drag_primary_mouse(dx, dy)
        elif self._mouse_button in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton) or (
            self._mouse_button == Qt.MouseButton.LeftButton and shift
        ):
            self.camera.drag_secondary_mouse(dx, dy, self.height())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if not self._mouse_moved and event.button() == Qt.MouseButton.LeftButton:
            hit_id = self._pick_star(event.position().x(), event.position().y())
            if hit_id is not None:
                # Clicking a star (or the Sun) transfers movement focus to that star
                self.set_focus_star(hit_id, animate=True)
            else:
                self.clear_selection()
        self._mouse_button = Qt.MouseButton.NoButton
        self._last_mouse_pos = None

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            hit_id = self._pick_star(event.position().x(), event.position().y())
            if hit_id is not None:
                self.focus_on_star(hit_id, animate=True)

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y() / 120.0
        if abs(delta) > 1e-4:
            self.camera.zoom_by_wheel(delta)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Shift:
            self._shift_held = True
        if key in (
            Qt.Key.Key_W, Qt.Key.Key_A, Qt.Key.Key_S, Qt.Key.Key_D,
            Qt.Key.Key_Q, Qt.Key.Key_E, Qt.Key.Key_Up, Qt.Key.Key_Down,
            Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown,
        ):
            self._pressed_keys.add(key)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Shift:
            self._shift_held = False
        self._pressed_keys.discard(key)
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event) -> None:
        self._pressed_keys.clear()
        self._shift_held = False
        super().focusOutEvent(event)
