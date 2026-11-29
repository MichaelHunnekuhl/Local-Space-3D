"""3D interstellar camera supporting true 6DOF Free Flight, Orbit mode, mouse/keyboard & SpaceMouse."""

from __future__ import annotations

import math
from typing import Optional, Set, Tuple
import numpy as np

from .spacemouse import SpaceMouseConfig, SpaceMouseState


class SpaceCamera:
    """Interactive 3D camera in light-year world units supporting seamless Free Flight and Orbit modes.

    World units: 1.0 OpenGL unit = 1.0 light-year (Galactic frame mapped to OpenGL: X=GC, Y=NGP, Z=-Rot).
    """

    MODE_FLY = "fly"
    MODE_ORBIT = "orbit"

    def __init__(self) -> None:
        self.mode: str = self.MODE_ORBIT

        # Orbit anchor (world position of focused star + user pan offset)
        self.focus_world = np.zeros(3, dtype=np.float64)
        self.pan_offset = np.zeros(3, dtype=np.float64)

        # Shared orientation (yaw, pitch, roll in degrees) & orbit distance [ly]
        self.yaw_deg: float = -35.0
        self.pitch_deg: float = 24.0
        self.roll_deg: float = 0.0
        self.distance: float = 205.0

        # Direct eye position in Free Flight mode [ly]
        self._fly_eye = np.zeros(3, dtype=np.float64)
        self._fly_velocity = np.zeros(3, dtype=np.float64)
        self.flight_speed_ly_s: float = 22.0  # Adjustable cruise speed [ly/s]
        self.mouse_zoom_sensitivity: float = 1.0  # Adjustable mouse-wheel zoom strength (0.2 .. 3.5)
        self._sync_fly_eye_from_orbit()

        # Smooth transition state (warp to star / camera preset / focus glide)
        self._anim_active: bool = False
        self._focus_glide_active: bool = False
        self._target_yaw: float = self.yaw_deg
        self._target_pitch: float = self.pitch_deg
        self._target_roll: float = self.roll_deg
        self._target_distance: float = self.distance
        self._target_pan = np.zeros(3, dtype=np.float64)
        self._target_fly_eye = self._fly_eye.copy()

        # Projection bounds (0.05 ly close-up up to 4,000 ly expansion!)
        self.fov_deg: float = 48.0
        self.min_distance: float = 0.25
        self.max_distance: float = 2500.0

    # ------------------------------------------------------------------
    # Mode switching & basis vectors
    # ------------------------------------------------------------------
    def _sync_fly_eye_from_orbit(self) -> None:
        eye, _, _, _ = self._orbit_basis()
        self._fly_eye = eye.copy()

    def set_mode(self, mode: str) -> None:
        new_mode = self.MODE_ORBIT if mode == self.MODE_ORBIT else self.MODE_FLY
        if new_mode == self.mode:
            return
        if new_mode == self.MODE_FLY:
            self._sync_fly_eye_from_orbit()
            self._fly_velocity[:] = 0.0
        else:
            # Keep exact same viewpoint when switching Fly -> Orbit
            eye, forward, _, _ = self.get_basis_vectors()
            # Project focus distance smoothly along current view
            to_focus = self.focus_world - eye
            dist_focus = float(np.linalg.norm(to_focus))
            if dist_focus < self.min_distance:
                dist_focus = 8.0
            self.distance = max(self.min_distance, min(self.max_distance, dist_focus))
            # Re-center pan so eye doesn't jump
            _, f_dir, _, _ = self._orientation_vectors()
            target_now = eye + f_dir * self.distance
            self.pan_offset = target_now - self.focus_world
        self.mode = new_mode
        self._sync_targets()

    @property
    def target_point(self) -> np.ndarray:
        return self.focus_world + self.pan_offset

    def _orientation_vectors(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Compute (offset_dir_from_target, forward, right, up) from (yaw, pitch, roll)."""
        yaw = math.radians(self.yaw_deg)
        pitch = math.radians(self.pitch_deg)
        roll = math.radians(self.roll_deg)

        cos_p = math.cos(pitch)
        # Direction pointing from target toward camera (same convention as Solar_System)
        offset_dir = np.array(
            [
                cos_p * math.sin(yaw),
                math.sin(pitch),
                cos_p * math.cos(yaw),
            ],
            dtype=np.float64,
        )
        forward = -offset_dir
        f_norm = float(np.linalg.norm(forward))
        if f_norm > 1e-12:
            forward /= f_norm

        world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        right = np.cross(forward, world_up)
        r_norm = float(np.linalg.norm(right))
        if r_norm < 1e-6:
            right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        else:
            right /= r_norm

        up = np.cross(right, forward)
        u_norm = float(np.linalg.norm(up))
        if u_norm > 1e-12:
            up /= u_norm

        if abs(roll) > 1e-5:
            cr = math.cos(roll)
            sr = math.sin(roll)
            new_right = right * cr + up * sr
            new_up = -right * sr + up * cr
            right, up = new_right, new_up

        return offset_dir, forward, right, up

    def _orbit_basis(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        offset_dir, forward, right, up = self._orientation_vectors()
        eye = self.target_point + offset_dir * self.distance
        return eye, forward, right, up

    def get_basis_vectors(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return (eye_pos, forward, right, up) in OpenGL light-year coordinates."""
        offset_dir, forward, right, up = self._orientation_vectors()
        if self.mode == self.MODE_FLY:
            return self._fly_eye.copy(), forward, right, up
        eye = self.target_point + offset_dir * self.distance
        return eye, forward, right, up

    @property
    def eye_position(self) -> np.ndarray:
        eye, _, _, _ = self.get_basis_vectors()
        return eye

    @property
    def distance_to_focus(self) -> float:
        return float(np.linalg.norm(self.eye_position - self.focus_world))

    # ------------------------------------------------------------------
    # Standard mouse controls (works intuitively in both Fly & Orbit modes)
    # ------------------------------------------------------------------
    def _finish_pending_focus_glide(self) -> None:
        if self._focus_glide_active:
            self.pan_offset[:] = 0.0
            self._focus_glide_active = False

    def drag_primary_mouse(self, dx_px: float, dy_px: float) -> None:
        self._anim_active = False
        self._finish_pending_focus_glide()
        if self.mode == self.MODE_FLY:
            # Free-flight steering: look around smoothly
            sens = 0.22
            self.yaw_deg = (self.yaw_deg - dx_px * sens) % 360.0
            self.pitch_deg = max(-89.0, min(89.0, self.pitch_deg + dy_px * sens))
        else:
            sens = 0.28
            self.yaw_deg = (self.yaw_deg - dx_px * sens) % 360.0
            self.pitch_deg = max(-89.0, min(89.0, self.pitch_deg + dy_px * sens))
        self._sync_targets()

    def drag_secondary_mouse(self, dx_px: float, dy_px: float, viewport_height: int) -> None:
        self._anim_active = False
        self._focus_glide_active = False
        _, _, right, up = self.get_basis_vectors()
        h = max(viewport_height, 1)
        if self.mode == self.MODE_FLY:
            ref_d = max(6.0, min(200.0, self.distance_to_focus))
            scale = (1.6 * ref_d * math.tan(math.radians(self.fov_deg * 0.5))) / h
            self._fly_eye = self._fly_eye - right * (dx_px * scale) + up * (dy_px * scale)
        else:
            scale = (2.0 * self.distance * math.tan(math.radians(self.fov_deg * 0.5))) / h
            self.pan_offset = self.pan_offset - right * (dx_px * scale) + up * (dy_px * scale)
        self._sync_targets()

    def drag_middle_mouse_thrust(self, dy_px: float) -> None:
        """Smooth forward/backward flight impulse with middle-button vertical drag."""
        self._anim_active = False
        self._finish_pending_focus_glide()
        if self.mode == self.MODE_FLY:
            _, forward, _, _ = self.get_basis_vectors()
            step = -dy_px * max(0.08, self.flight_speed_ly_s * 0.012)
            self._fly_eye = self._fly_eye + forward * step
        else:
            factor = math.exp(dy_px * 0.008)
            self.distance = max(self.min_distance, min(self.max_distance, self.distance * factor))
        self._sync_targets()

    def zoom_by_wheel(self, delta_steps: float) -> None:
        self._anim_active = False
        self._finish_pending_focus_glide()
        z_sens = max(0.15, min(4.0, float(self.mouse_zoom_sensitivity)))
        if self.mode == self.MODE_FLY:
            # Scroll forward/backward smoothly along current flight heading!
            _, forward, _, _ = self.get_basis_vectors()
            # Adaptive thrust step scaled by user-configurable mouse zoom strength
            ref_speed = max(1.2, min(45.0, self.flight_speed_ly_s * 0.30)) * z_sens
            impulse = forward * (delta_steps * ref_speed)
            self._fly_velocity = self._fly_velocity + impulse * 2.2
        else:
            factor = 0.87 ** (delta_steps * z_sens)
            self.distance = max(self.min_distance, min(self.max_distance, self.distance * factor))
        self._sync_targets()

    # ------------------------------------------------------------------
    # Keyboard flight controls (W/A/S/D, Q/E, Shift boost)
    # ------------------------------------------------------------------
    def apply_keyboard_flight(self, keys: Set[int], shift_boost: bool, dt_sec: float) -> bool:
        if not keys:
            return False
        from PySide6.QtCore import Qt

        _, forward, right, up = self.get_basis_vectors()
        move = np.zeros(3, dtype=np.float64)
        if Qt.Key.Key_W in keys or Qt.Key.Key_Up in keys:
            move += forward
        if Qt.Key.Key_S in keys or Qt.Key.Key_Down in keys:
            move -= forward
        if Qt.Key.Key_D in keys or Qt.Key.Key_Right in keys:
            move += right
        if Qt.Key.Key_A in keys or Qt.Key.Key_Left in keys:
            move -= right
        if Qt.Key.Key_E in keys or Qt.Key.Key_PageUp in keys:
            move += up
        if Qt.Key.Key_Q in keys or Qt.Key.Key_PageDown in keys:
            move -= up

        n = float(np.linalg.norm(move))
        if n < 1e-6:
            return False

        self._anim_active = False
        move /= n
        boost = 2.8 if shift_boost else 1.0
        speed = self.flight_speed_ly_s * boost
        if self.mode == self.MODE_FLY:
            self._fly_velocity = self._fly_velocity + move * (speed * 7.0 * dt_sec)
        else:
            self.pan_offset = self.pan_offset + move * (speed * dt_sec)
        self._sync_targets()
        return True

    # ------------------------------------------------------------------
    # 3Dconnexion SpaceMouse 6DOF controls
    # ------------------------------------------------------------------
    def apply_spacemouse(self, state: SpaceMouseState, cfg: SpaceMouseConfig, dt_sec: float) -> bool:
        if (
            state.tx == 0.0
            and state.ty == 0.0
            and state.tz == 0.0
            and state.rx == 0.0
            and state.ry == 0.0
            and state.rz == 0.0
        ):
            return False

        self._anim_active = False
        self._finish_pending_focus_glide()
        dt = min(max(dt_sec, 0.001), 0.1)

        ori = 1.0 if cfg.cable_orientation == "toward_user" else -1.0
        tx = state.tx * ori
        ty = state.ty * ori
        tz = state.tz
        rx = state.rx * ori
        ry = state.ry * ori
        rz = state.rz

        s_pan = -1.0 if cfg.invert_pan else 1.0
        s_zoom = -1.0 if cfg.invert_zoom else 1.0
        s_rot = -1.0 if cfg.invert_rotation else 1.0

        rot_speed = 90.0 * cfg.rotation_sensitivity * dt
        zoom_speed = 2.0 * cfg.zoom_sensitivity * dt

        _, forward, right, up = self.get_basis_vectors()

        if cfg.mode == "orbit" and self.mode == self.MODE_ORBIT:
            pan_speed = max(2.0, self.distance * 0.85) * cfg.translation_sensitivity * dt
            self.yaw_deg = (self.yaw_deg + rz * rot_speed * s_rot) % 360.0
            self.pitch_deg = max(-89.0, min(89.0, self.pitch_deg - rx * rot_speed * s_rot))
            if cfg.lock_horizon:
                self.roll_deg = 0.0
            else:
                # Tilt cap left -> CCW around monitor-focus axis; tilt cap right -> CW
                self.roll_deg = (self.roll_deg + ry * rot_speed * s_rot) % 360.0

            if cfg.zoom_axis == "vertical":
                zoom_factor = math.exp(tz * zoom_speed * s_zoom)
                self.distance = max(self.min_distance, min(self.max_distance, self.distance * zoom_factor))
                self.pan_offset = (
                    self.pan_offset
                    + right * (tx * pan_speed * s_pan)
                    - up * (ty * pan_speed * s_pan)
                )
            else:
                zoom_factor = math.exp(-ty * zoom_speed * s_zoom)
                self.distance = max(self.min_distance, min(self.max_distance, self.distance * zoom_factor))
                self.pan_offset = (
                    self.pan_offset
                    + right * (tx * pan_speed * s_pan)
                    + up * (tz * pan_speed * s_pan)
                )
        else:
            # True 6DOF spaceship flight through the local star neighborhood!
            if self.mode != self.MODE_FLY:
                self.set_mode(self.MODE_FLY)
            self.yaw_deg = (self.yaw_deg + rz * rot_speed * s_rot) % 360.0
            self.pitch_deg = max(-89.0, min(89.0, self.pitch_deg - rx * rot_speed * s_rot))
            if cfg.lock_horizon:
                self.roll_deg = 0.0
            else:
                self.roll_deg = (self.roll_deg + ry * rot_speed * s_rot) % 360.0

            # Forward/back along view axis + lateral/vertical strafe
            fwd_speed = self.flight_speed_ly_s * 1.45 * cfg.zoom_sensitivity * dt
            pan_fly_speed = self.flight_speed_ly_s * 1.45 * cfg.translation_sensitivity * dt
            if cfg.zoom_axis == "vertical":
                # Push cap down (tz>0) -> zoom out (-forward); pull up (tz<0) -> zoom in (+forward)
                # Push cap away (ty<0) -> shift view up (+up); pull toward user (ty>0) -> shift view down (-up)
                fwd_in = -tz * s_zoom
                up_in = -ty * s_pan
            else:
                # Depth zoom axis: push away/toward moves forward/back; pull up/down moves up/down
                fwd_in = -ty * s_zoom
                up_in = -tz * s_pan

            self._fly_eye = (
                self._fly_eye
                + forward * (fwd_in * fwd_speed)
                + right * (tx * pan_fly_speed * s_pan)
                + up * (up_in * pan_fly_speed)
            )
            self._fly_velocity *= 0.85

        self._sync_targets()
        return True

    # ------------------------------------------------------------------
    # Animated transitions (fly-to-star / camera presets)
    # ------------------------------------------------------------------
    def _sync_targets(self) -> None:
        self._target_yaw = self.yaw_deg
        self._target_pitch = self.pitch_deg
        self._target_roll = self.roll_deg
        self._target_distance = self.distance
        self._target_pan = self.pan_offset.copy()
        self._target_fly_eye = self._fly_eye.copy()

    def animate_to(
        self,
        *,
        focus_world: Optional[np.ndarray] = None,
        distance: Optional[float] = None,
        yaw_deg: Optional[float] = None,
        pitch_deg: Optional[float] = None,
        reset_pan: bool = True,
        preserve_roll: bool = False,
        smooth_focus_transfer: bool = False,
    ) -> None:
        if focus_world is not None:
            new_focus = np.asarray(focus_world, dtype=np.float64).copy()
            if smooth_focus_transfer and self.mode == self.MODE_ORBIT:
                # Compensate pan_offset momentarily so the camera glides smoothly onto the new focus without jumping
                old_target = self.target_point.copy()
                self.focus_world = new_focus
                self.pan_offset = old_target - new_focus
                self._focus_glide_active = True
            else:
                self.focus_world = new_focus
                self._focus_glide_active = False
        else:
            self._focus_glide_active = False

        tgt_dist = self.distance if distance is None else max(self.min_distance, min(self.max_distance, distance))
        tgt_yaw = self.yaw_deg if yaw_deg is None else yaw_deg
        tgt_pitch = self.pitch_deg if pitch_deg is None else max(-89.0, min(89.0, pitch_deg))
        tgt_pan = np.zeros(3, dtype=np.float64) if reset_pan else self.pan_offset.copy()

        self._target_distance = tgt_dist
        self._target_yaw = tgt_yaw
        self._target_pitch = tgt_pitch
        self._target_roll = self.roll_deg if preserve_roll else 0.0
        self._target_pan = tgt_pan

        # Compute exact matching target eye position for Free Flight warp!
        yr = math.radians(tgt_yaw)
        pr = math.radians(tgt_pitch)
        cp = math.cos(pr)
        off = np.array([cp * math.sin(yr), math.sin(pr), cp * math.cos(yr)], dtype=np.float64)
        self._target_fly_eye = (self.focus_world + tgt_pan) + off * tgt_dist
        self._fly_velocity[:] = 0.0
        self._anim_active = True

    def update(self, dt_sec: float) -> None:
        """Apply smooth flight inertia damping or animated camera warp transitions."""
        dt = min(max(dt_sec, 0.001), 0.1)

        if self._anim_active:
            alpha = 1.0 - math.exp(-dt * 6.5)
            dyaw = ((self._target_yaw - self.yaw_deg + 180.0) % 360.0) - 180.0
            self.yaw_deg = (self.yaw_deg + dyaw * alpha) % 360.0
            self.pitch_deg += (self._target_pitch - self.pitch_deg) * alpha
            self.roll_deg += (self._target_roll - self.roll_deg) * alpha

            log_cur = math.log(max(self.distance, 1e-4))
            log_tgt = math.log(max(self._target_distance, 1e-4))
            self.distance = math.exp(log_cur + (log_tgt - log_cur) * alpha)
            self.pan_offset = self.pan_offset + (self._target_pan - self.pan_offset) * alpha
            self._fly_eye = self._fly_eye + (self._target_fly_eye - self._fly_eye) * alpha

            pan_err = float(np.linalg.norm(self._target_pan - self.pan_offset))
            eye_err = float(np.linalg.norm(self._target_fly_eye - self._fly_eye))
            done_pos = pan_err < 0.01 if self.mode == self.MODE_ORBIT else eye_err < 0.01
            if (
                abs(dyaw) < 0.05
                and abs(self._target_pitch - self.pitch_deg) < 0.05
                and abs(log_tgt - log_cur) < 0.004
                and done_pos
            ):
                self.yaw_deg = self._target_yaw
                self.pitch_deg = self._target_pitch
                self.roll_deg = self._target_roll
                self.distance = self._target_distance
                self.pan_offset = self._target_pan.copy()
                self._fly_eye = self._target_fly_eye.copy()
                self._anim_active = False
                self._focus_glide_active = False
            return

        # Smooth momentum/inertia in Free Flight mode
        if self.mode == self.MODE_FLY:
            speed = float(np.linalg.norm(self._fly_velocity))
            if speed > 1e-4:
                self._fly_eye = self._fly_eye + self._fly_velocity * dt
                damp = math.exp(-dt * 6.0)
                self._fly_velocity *= damp
                if speed * damp < 1e-3:
                    self._fly_velocity[:] = 0.0

    # ------------------------------------------------------------------
    # OpenGL Matrices (row-major, uploaded with transpose=GL_TRUE)
    # ------------------------------------------------------------------
    def get_clip_planes(self) -> Tuple[float, float]:
        near = 0.04
        far = 8000.0
        return near, far

    def view_matrix(self) -> np.ndarray:
        eye, forward, right, up = self.get_basis_vectors()
        m = np.eye(4, dtype=np.float32)
        m[0, 0:3] = right
        m[1, 0:3] = up
        m[2, 0:3] = -forward
        m[0, 3] = -float(np.dot(right, eye))
        m[1, 3] = -float(np.dot(up, eye))
        m[2, 3] = float(np.dot(forward, eye))
        return m

    def projection_matrix(self, aspect: float) -> np.ndarray:
        near, far = self.get_clip_planes()
        f = 1.0 / math.tan(math.radians(self.fov_deg) * 0.5)
        m = np.zeros((4, 4), dtype=np.float32)
        m[0, 0] = f / max(aspect, 1e-4)
        m[1, 1] = f
        m[2, 2] = (far + near) / (near - far)
        m[2, 3] = (2.0 * far * near) / (near - far)
        m[3, 2] = -1.0
        return m

    def project_points_batch(
        self, world_pts: np.ndarray, vp_matrix: np.ndarray, width: int, height: int
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Vectorized projection of (N, 3) points -> (sx, sy, depth_ndc, valid_mask)."""
        n = world_pts.shape[0]
        if n == 0:
            empty = np.zeros(0, dtype=np.float64)
            return empty, empty, empty, np.zeros(0, dtype=bool)
        vp = vp_matrix.astype(np.float64)
        pts = world_pts.astype(np.float64)
        cx = pts[:, 0] * vp[0, 0] + pts[:, 1] * vp[0, 1] + pts[:, 2] * vp[0, 2] + vp[0, 3]
        cy = pts[:, 0] * vp[1, 0] + pts[:, 1] * vp[1, 1] + pts[:, 2] * vp[1, 2] + vp[1, 3]
        cz = pts[:, 0] * vp[2, 0] + pts[:, 1] * vp[2, 1] + pts[:, 2] * vp[2, 2] + vp[2, 3]
        cw = pts[:, 0] * vp[3, 0] + pts[:, 1] * vp[3, 1] + pts[:, 2] * vp[3, 2] + vp[3, 3]
        valid = cw > 1e-5
        inv_w = np.where(valid, 1.0 / np.where(valid, cw, 1.0), 0.0)
        nx = cx * inv_w
        ny = cy * inv_w
        nz = cz * inv_w
        valid &= (nz >= -1.0) & (nz <= 1.0)
        sx = (nx * 0.5 + 0.5) * width
        sy = (1.0 - (ny * 0.5 + 0.5)) * height
        return sx, sy, nz, valid
