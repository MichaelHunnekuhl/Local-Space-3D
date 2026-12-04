"""High-precision 3D astrometry, Galactic kinematics, and stellar spectral physics.

Implements:
- Exact ICRS (RA, Dec, parallax, pmRA, pmDec, RV) -> Galactic (X, Y, Z) [ly] & (U, V, W) [km/s]
- Vectorized linear heliocentric kinematics and analytical Milky Way epicyclic + vertical potential
- Analytical closest-approach calculation to the Solar System
- Spectral & object classification (O, B, A, F, G, K, M, RG [Red Giants], D [White Dwarfs],
  L, T, Y [Brown Dwarfs], NS [Neutron Stars]), surface-temperature RGB colors, and Stefan-Boltzmann radii
"""

from __future__ import annotations

import math
import re
from typing import Optional, Sequence, Tuple
import numpy as np

# Exact astronomical constants (IAU 2012 / 2015)
DEG2RAD: float = math.pi / 180.0
RAD2DEG: float = 180.0 / math.pi
PC_TO_LY: float = 3.261563777167433
LY_TO_PC: float = 1.0 / PC_TO_LY
AU_PER_LY: float = 63241.07708426628
# 1 km/s in ly/yr = 1000 / c_m_s
KM_S_TO_LY_YR: float = 1000.0 / 299792458.0
LY_YR_TO_KM_S: float = 299792.458
# Proper motion conversion constant: 1 AU / Julian year in km/s
PM_K: float = 4.740470463533349
# Solar reference parameters
SUN_TEFF_K: float = 5772.0
SUN_ABS_MAG_V: float = 4.83
SUN_ABS_MAG_G: float = 4.67

# IAU / Hipparcos / Gaia DR3 exact ICRS -> Galactic rotation matrix A_G
ICRS_TO_GALACTIC: np.ndarray = np.array(
    [
        [-0.0548755604162154, -0.8734370902348850, -0.4838350155487132],
        [0.4941094278755837, -0.4448296299600112, 0.7469822444972189],
        [-0.8676661490190047, -0.1980763734312015, 0.4559837761750669],
    ],
    dtype=np.float64,
)

# Local Galactic potential parameters (Bovy 2017 / Schönrich et al. 2010)
_KMS_KPC_TO_RAD_YR: float = 1.0227121650537077e-9
OORT_A_RAD_YR: float = 15.3 * _KMS_KPC_TO_RAD_YR
OORT_B_RAD_YR: float = -11.9 * _KMS_KPC_TO_RAD_YR
OMEGA_0_RAD_YR: float = OORT_A_RAD_YR - OORT_B_RAD_YR
KAPPA_RAD_YR: float = math.sqrt(-4.0 * OORT_B_RAD_YR * OMEGA_0_RAD_YR)
NU_Z_RAD_YR: float = 70.0 * _KMS_KPC_TO_RAD_YR
SUN_LSR_UVW_KMS: np.ndarray = np.array([11.10, 12.24, 7.25], dtype=np.float64)
SUN_Z0_LY: float = 65.2  # ~20 pc above Galactic midplane

# Canonical spectral & stellar object classes
# RG = Red Giants (Rote Riesen), D = White Dwarfs (Weiße Zwerge),
# L/T/Y = Brown Dwarfs (Braune Zwerge), NS = Neutron Stars (Neutronensterne)
SPECTRAL_CLASSES: Tuple[str, ...] = (
    "O", "B", "A", "F", "G", "K", "M", "RG", "D", "L", "T", "Y", "NS"
)

SPECTRAL_CANONICAL_TEFF = {
    "O": 35000.0,
    "B": 16000.0,
    "A": 8600.0,
    "F": 6600.0,
    "G": 5600.0,
    "K": 4500.0,
    "M": 3150.0,
    "RG": 4200.0,
    "D": 11000.0,
    "L": 1800.0,
    "T": 1000.0,
    "Y": 450.0,
    "NS": 500000.0,
}

SPECTRAL_CANONICAL_RADIUS = {
    "O": 10.0,
    "B": 4.2,
    "A": 1.8,
    "F": 1.25,
    "G": 0.98,
    "K": 0.74,
    "M": 0.32,
    "RG": 18.0,
    "D": 0.012,
    "L": 0.095,
    "T": 0.090,
    "Y": 0.088,
    "NS": 0.000016,  # ~11 km in solar radii
}

SPECTRAL_CANONICAL_MASS = {
    "O": 25.0,
    "B": 6.5,
    "A": 1.9,
    "F": 1.3,
    "G": 0.98,
    "K": 0.72,
    "M": 0.28,
    "RG": 1.6,
    "D": 0.62,
    "L": 0.06,
    "T": 0.035,
    "Y": 0.015,
    "NS": 1.44,
}


def galactic_to_gl(xyz_gal: np.ndarray) -> np.ndarray:
    """Convert Galactic Cartesian (X=GC, Y=Rotation, Z=NGP) [ly] to right-handed OpenGL (X, Z, -Y)."""
    if xyz_gal.ndim == 1:
        return np.array([xyz_gal[0], xyz_gal[2], -xyz_gal[1]], dtype=np.float64)
    out = np.empty_like(xyz_gal)
    out[..., 0] = xyz_gal[..., 0]
    out[..., 1] = xyz_gal[..., 2]
    out[..., 2] = -xyz_gal[..., 1]
    return out


def gl_to_galactic(xyz_gl: np.ndarray) -> np.ndarray:
    """Convert right-handed OpenGL (x, y, z) back to Galactic Cartesian (X=GC, Y=Rotation, Z=NGP)."""
    if xyz_gl.ndim == 1:
        return np.array([xyz_gl[0], -xyz_gl[2], xyz_gl[1]], dtype=np.float64)
    out = np.empty_like(xyz_gl)
    out[..., 0] = xyz_gl[..., 0]
    out[..., 1] = -xyz_gl[..., 2]
    out[..., 2] = xyz_gl[..., 1]
    return out


def icrs_astrometry_to_galactic(
    ra_deg: float,
    dec_deg: float,
    parallax_mas: float,
    pmra_mas_yr: float = 0.0,
    pmdec_mas_yr: float = 0.0,
    rv_km_s: float = 0.0,
    ref_epoch: float = 2000.0,
    target_epoch: float = 2000.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Convert 6D ICRS astrometry into Galactic position [ly] and velocity [km/s] at target_epoch."""
    if parallax_mas <= 1e-6:
        return np.zeros(3, dtype=np.float64), np.zeros(3, dtype=np.float64)

    ra = ra_deg * DEG2RAD
    dec = dec_deg * DEG2RAD
    cos_a = math.cos(ra)
    sin_a = math.sin(ra)
    cos_d = math.cos(dec)
    sin_d = math.sin(dec)

    r_hat = np.array([cos_d * cos_a, cos_d * sin_a, sin_d], dtype=np.float64)
    p_hat = np.array([-sin_a, cos_a, 0.0], dtype=np.float64)
    q_hat = np.array([-sin_d * cos_a, -sin_d * sin_a, cos_d], dtype=np.float64)

    dist_pc = 1000.0 / parallax_mas
    dist_ly = dist_pc * PC_TO_LY

    v_ra = PM_K * pmra_mas_yr / parallax_mas
    v_dec = PM_K * pmdec_mas_yr / parallax_mas

    pos_icrs_ly = r_hat * dist_ly
    vel_icrs_kms = p_hat * v_ra + q_hat * v_dec + r_hat * rv_km_s

    pos_gal_ly = ICRS_TO_GALACTIC @ pos_icrs_ly
    vel_gal_kms = ICRS_TO_GALACTIC @ vel_icrs_kms

    if abs(target_epoch - ref_epoch) > 1e-6:
        dt = target_epoch - ref_epoch
        pos_gal_ly = pos_gal_ly + vel_gal_kms * (KM_S_TO_LY_YR * dt)

    return pos_gal_ly, vel_gal_kms


def propagate_positions_gal(
    pos0_gal_ly: np.ndarray,
    vel0_gal_kms: np.ndarray,
    dt_years: float,
    mode: str = "linear",
) -> np.ndarray:
    """Propagate (N, 3) Galactic star positions [ly] from J2000.0 by dt_years.

    Positions are relative to the moving Sun, on axes that keep their J2000.0 directions
    (non-rotating), in both kinematics modes.
    """
    if abs(dt_years) < 1e-9 or pos0_gal_ly.shape[0] == 0:
        return pos0_gal_ly.copy()

    if mode != "epicyclic":
        return pos0_gal_ly + vel0_gal_kms * (KM_S_TO_LY_YR * dt_years)

    return propagate_separation_epicyclic(
        pos0_gal_ly, vel0_gal_kms * KM_S_TO_LY_YR, float(dt_years)
    )


def propagate_separation_epicyclic(
    dpos_ly: np.ndarray,
    dvel_ly_yr: np.ndarray,
    dt_years,
) -> np.ndarray:
    """Evolve (N, 3) separation vectors in the local Galactic potential (Hill approximation).

    `dt_years` is a scalar or an (N,) array. The equations of motion are linear, so the
    separation of any two bodies (star-Sun or star-star) depends only on their initial
    separation and relative velocity; the orbit of the Sun itself cancels out.

    Frame: X towards the Galactic Centre, Y along rotation, Z to the NGP. The Galaxy then
    rotates with Omega = (0, 0, -Omega_0). The observed (non-rotating) relative velocity is
    converted to the co-rotating frame (v - Omega x r), evolved with
        x'' = 4 Omega A x - 2 Omega y',   y'' = 2 Omega x',   z'' = -nu^2 z,
    and the result is rotated back onto the fixed J2000.0 axes.
    """
    k = KAPPA_RAD_YR
    nu = NU_Z_RAD_YR
    om = OMEGA_0_RAD_YR
    a_oort = OORT_A_RAD_YR
    b_oort = OORT_B_RAD_YR
    t = np.asarray(dt_years, dtype=np.float64)

    ck, sk = np.cos(k * t), np.sin(k * t)
    cn, sn = np.cos(nu * t), np.sin(nu * t)
    ca, sa = np.cos(om * t), np.sin(om * t)

    x0, y0, z0 = dpos_ly[:, 0], dpos_ly[:, 1], dpos_ly[:, 2]
    u = dvel_ly_yr[:, 0] - om * y0
    v = dvel_ly_yr[:, 1] + om * x0
    w = dvel_ly_yr[:, 2]

    xe = (v - 2.0 * om * x0) / (2.0 * b_oort)  # guiding-centre offset
    x_t = xe + (x0 - xe) * ck + (u / k) * sk
    y_t = y0 + 2.0 * a_oort * xe * t + (2.0 * om / k) * ((x0 - xe) * sk + (u / k) * (1.0 - ck))

    out = np.empty((dpos_ly.shape[0], 3), dtype=np.float64)
    out[:, 0] = x_t * ca + y_t * sa
    out[:, 1] = -x_t * sa + y_t * ca
    out[:, 2] = z0 * cn + (w / nu) * sn
    return out


def minimize_separation_epicyclic(
    dpos_ly: np.ndarray,
    dvel_ly_yr: np.ndarray,
    t_lo: float,
    t_hi: float,
    grid: int = 33,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (t_min [yr], d_min [ly], relative speed at t_min [km/s]) for N pairs.

    Global minimum on an evenly spaced grid over [t_lo, t_hi], refined by golden-section search.
    """
    n = dpos_ly.shape[0]
    t_min = np.empty(n, dtype=np.float64)
    d_min = np.empty(n, dtype=np.float64)
    v_min = np.empty(n, dtype=np.float64)
    ts = np.linspace(float(t_lo), float(t_hi), max(3, int(grid)))
    gr = 0.5 * (math.sqrt(5.0) - 1.0)

    for i0 in range(0, n, 20000):
        sl = slice(i0, min(n, i0 + 20000))
        dp, dv = dpos_ly[sl], dvel_ly_yr[sl]

        def dist2(t):
            r = propagate_separation_epicyclic(dp, dv, t)
            return np.einsum("ij,ij->i", r, r)

        best_g = np.argmin(np.stack([dist2(t) for t in ts]), axis=0)
        lo = ts[np.maximum(best_g - 1, 0)]
        hi = ts[np.minimum(best_g + 1, ts.size - 1)]
        c = hi - gr * (hi - lo)
        d = lo + gr * (hi - lo)
        fc, fd = dist2(c), dist2(d)
        for _ in range(48):
            left = fc < fd
            lo, hi = np.where(left, lo, c), np.where(left, d, hi)
            c_new = np.where(left, hi - gr * (hi - lo), d)
            d_new = np.where(left, c, lo + gr * (hi - lo))
            f_new = dist2(np.where(left, c_new, d_new))
            fc, fd = np.where(left, f_new, fd), np.where(left, fc, f_new)
            c, d = c_new, d_new
            if float(np.max(hi - lo)) < 0.05:
                break
        t = 0.5 * (lo + hi)
        t_min[sl] = t
        d_min[sl] = np.sqrt(dist2(t))
        step = 50.0
        dr = propagate_separation_epicyclic(dp, dv, t + step) - propagate_separation_epicyclic(dp, dv, t - step)
        v_min[sl] = np.linalg.norm(dr, axis=1) / (2.0 * step) / KM_S_TO_LY_YR
    return t_min, d_min, v_min


def compute_closest_approach(
    pos0_gal_ly: np.ndarray,
    vel0_gal_kms: np.ndarray,
    ref_year: float = 2000.0,
) -> Tuple[float, float]:
    """Return (year_of_closest_approach, min_distance_ly) under linear kinematics."""
    v_ly_yr = vel0_gal_kms * KM_S_TO_LY_YR
    v2 = float(np.dot(v_ly_yr, v_ly_yr))
    if v2 < 1e-22:
        return ref_year, float(np.linalg.norm(pos0_gal_ly))
    dt = -float(np.dot(pos0_gal_ly, v_ly_yr)) / v2
    closest_pos = pos0_gal_ly + v_ly_yr * dt
    return ref_year + dt, float(np.linalg.norm(closest_pos))


# =============================================================================
# Spectral & Object Classification, Surface-Temp Color & Stefan-Boltzmann Radii
# =============================================================================
def _is_neutron_star_text(spectral_type: str) -> bool:
    sp = (spectral_type or "").strip().upper()
    if not sp:
        return False
    return (
        sp == "NS"
        or sp.startswith("PSR")
        or "NEUTRON" in sp
        or "PULSAR" in sp
        or "MAGNETAR" in sp
    )


def _has_giant_luminosity_tag(spectral_type: str) -> bool:
    sp = (spectral_type or "").strip().upper()
    if not sp or sp.startswith("D") or _is_neutron_star_text(sp):
        return False
    return ("III" in sp) or ("II" in sp) or ("IA" in sp) or ("IB" in sp)


def parse_base_spectral_letter(
    spectral_type: str, teff_k: Optional[float] = None, abs_mag: Optional[float] = None
) -> str:
    """Extract base spectral class ('O','B','A','F','G','K','M','D','L','T','Y','NS') before RG promotion."""
    raw = (spectral_type or "").strip()
    sp = raw.upper()
    if sp:
        # Old dwarf / subdwarf prefixes ("dM4", "DM4", "sdK7", "esdM3"); lower-case d before O..K is a
        # dwarf, upper-case D (DA, DB, DO, DG, DK ...) a white dwarf.
        m = re.match(r"(?:d([OBAFGKM])|DM(?=[0-9]|$)|(?:[eu]|es|us)?sd:?([OBAFGKML]))", raw)
        if m:
            return m.group(1) or m.group(2) or "M"
        if _is_neutron_star_text(sp):
            return "NS"
        if sp == "RG":
            return "RG"
        if sp.startswith("D") or "WD" in sp:
            return "D"
        if sp.startswith("SD") and len(sp) >= 3 and sp[2] in "OBAFGKM":
            return sp[2]
        for ch in sp:
            if ch in "OBAFGKMLTY":
                return ch
            if ch == "D":
                return "D"
        if sp.startswith("C") or sp.startswith("S"):
            return "M"
        if sp.startswith("W"):
            return "O"

    if teff_k is not None and teff_k > 0:
        if teff_k >= 30000.0:
            return "O"
        if teff_k >= 10000.0:
            return "B"
        if teff_k >= 7500.0:
            return "A"
        if teff_k >= 6000.0:
            return "F"
        if teff_k >= 5200.0:
            return "G"
        if teff_k >= 3890.0:
            return "K"
        if teff_k >= 2300.0:
            return "M"
        if teff_k >= 1300.0:
            return "L"
        if teff_k >= 600.0:
            return "T"
        return "Y"
    return "G"


def is_red_giant_star(
    spectral_type: str,
    base_class: str,
    teff_k: float,
    radius_solar: float,
    abs_mag: float,
) -> bool:
    """Identify Red Giants (Rote Riesen): cool K/M giants (luminosity classes I-III) or cool luminous giants."""
    if base_class == "RG":
        return True
    if base_class in ("D", "NS", "L", "T", "Y", "O", "B", "A", "F"):
        return False
    # Explicit K or M giant/supergiant luminosity class (e.g. K0III, K1.5III, K5III, M3.5III)
    if base_class in ("K", "M") and _has_giant_luminosity_tag(spectral_type):
        return True
    # HR-diagram red giant locus for Gaia stars without MK luminosity class:
    # Cool (Teff <= 5050 K), intrinsically bright (M_abs <= 2.4), large physical radius (>= 4.5 R_sun)
    if teff_k <= 5050.0 and abs_mag <= 2.4 and radius_solar >= 4.5:
        return True
    return False


def is_giant_luminosity_class(spectral_type: str, radius_solar: Optional[float] = None) -> bool:
    """Detect any giant / supergiant (red, yellow, or blue)."""
    if _has_giant_luminosity_tag(spectral_type):
        return True
    if radius_solar is not None and radius_solar >= 4.5:
        return True
    return False


# Gaia DR3 (G_BP - G_RP) -> log10(T_eff) of the main sequence. From 1.2 mag: smooth curve through the dwarfs of
# the Pecaut & Mamajek table (rms 28 K; the rounded table values themselves have steps of up to 75 K).
_BP_RP_KNOTS: Tuple[float, ...] = (
    -0.60, -0.30, 0.00, 0.25, 0.50, 0.82, 1.05, 1.20, 1.40, 1.60, 1.80, 2.00, 2.20, 2.40, 2.60, 2.80, 3.00, 3.20,
    3.40, 3.60, 3.80, 4.00, 4.20, 4.40, 4.60, 4.80, 5.00, 6.00,
)
_LOG_TEFF_KNOTS: Tuple[float, ...] = tuple(
    math.log10(t) for t in (
        32000.0, 17500.0, 10000.0, 8100.0, 6800.0, 5750.0, 5120.0, 4830.0, 4477.0, 4184.0, 3944.0, 3747.0, 3585.0,
        3452.0, 3342.0, 3250.0, 3172.0, 3104.0, 3043.0, 2986.0, 2930.0, 2873.0, 2813.0, 2750.0, 2681.0, 2606.0, 2526.0,
        2150.0,
    )
)

# Calibration of v1.1.0 (kept only to recognise temperatures derived with it in stored files)
_BP_RP_KNOTS_V110: Tuple[float, ...] = (
    -0.60, -0.30, 0.00, 0.25, 0.50, 0.82, 1.05, 1.40,
    1.80, 2.00, 2.40, 2.80, 3.30, 3.90, 4.50, 5.10, 5.80, 6.50,
)
_LOG_TEFF_KNOTS_V110: Tuple[float, ...] = tuple(
    math.log10(t) for t in (
        32000.0, 17500.0, 10000.0, 8100.0, 6800.0, 5750.0, 5100.0, 4450.0,
        3900.0, 3660.0, 3300.0, 3040.0, 2760.0, 2450.0, 2120.0, 1800.0, 1480.0, 1220.0,
    )
)

# Main sequence after Pecaut & Mamajek (2013), table version of E. Mamajek
# (EEM_dwarf_UBVIJHK_colors_Teff): absolute magnitude -> Teff, and BC = M_bol - M_G
_MS_MG: Tuple[float, ...] = (
    -1.19, 0.515, 1.00, 1.98, 2.51, 3.26, 4.195, 4.801, 5.34, 5.83, 6.53, 7.02, 7.57, 8.16, 8.82, 9.29,
    10.05, 10.87, 11.21, 12.04, 12.45, 13.35, 14.26, 14.72, 15.20, 15.90, 16.20, 16.60, 17.30, 18.10,
    18.50, 19.25, 20.00, 21.00,
)
_MS_MG_TEFF: Tuple[float, ...] = (
    17000.0, 10700.0, 9700.0, 8100.0, 7220.0, 6550.0, 5990.0, 5660.0, 5380.0, 5100.0, 4600.0, 4300.0,
    4100.0, 3850.0, 3660.0, 3560.0, 3430.0, 3270.0, 3210.0, 3110.0, 3060.0, 2930.0, 2810.0, 2680.0,
    2600.0, 2420.0, 2380.0, 2270.0, 2060.0, 1920.0, 1710.0, 1550.0, 1420.0, 1200.0,
)
_MS_MV: Tuple[float, ...] = (
    -1.20, 0.50, 0.99, 2.01, 2.57, 3.37, 4.35, 4.98, 5.55, 6.07, 6.98, 7.64, 8.16, 8.80, 9.64, 10.21,
    11.15, 12.10, 12.61, 13.58, 14.15, 15.30, 16.32, 17.70, 18.60, 19.20, 19.40, 20.00, 20.90, 21.70, 22.30,
)
_MS_MV_TEFF: Tuple[float, ...] = (
    17000.0, 10700.0, 9700.0, 8100.0, 7220.0, 6550.0, 5990.0, 5660.0, 5380.0, 5100.0, 4600.0, 4300.0,
    4100.0, 3850.0, 3660.0, 3560.0, 3430.0, 3270.0, 3210.0, 3110.0, 3060.0, 2930.0, 2810.0, 2680.0,
    2570.0, 2420.0, 2380.0, 2270.0, 2060.0, 1920.0, 1870.0,
)
# BC_G = M_bol - M_G of the same table (smoothed below 6800 K; M_bol(Sun) = 4.74 -> BC_G(Sun) = +0.08)
_BC_G_TEFF: Tuple[float, ...] = (
    1710.0, 2060.0, 2270.0, 2400.0, 2500.0, 2600.0, 2700.0, 2800.0, 2900.0, 3000.0, 3100.0, 3200.0, 3300.0, 3400.0,
    3500.0, 3600.0, 3700.0, 3800.0, 3900.0, 4000.0, 4200.0, 4400.0, 4600.0, 4800.0, 5000.0, 5400.0, 5800.0, 6200.0,
    6600.0, 7220.0, 7910.0, 8600.0, 9300.0, 9700.0, 10700.0, 12300.0, 14500.0, 17000.0,
)
_BC_G: Tuple[float, ...] = (
    -3.27, -3.02, -2.85, -2.611, -2.451, -2.268, -2.074, -1.879, -1.689, -1.507, -1.337, -1.180, -1.036, -0.906,
    -0.788, -0.682, -0.588, -0.504, -0.430, -0.364, -0.255, -0.170, -0.104, -0.052, -0.010, 0.051, 0.089, 0.105,
    0.092, 0.07, 0.04, -0.03, -0.14, -0.22, -0.44, -0.72, -1.14, -1.55,
)
_BC_G_LOG_TEFF: Tuple[float, ...] = tuple(math.log10(t) for t in _BC_G_TEFF)


def main_sequence_teff(abs_mag: float, gaia_g: bool = True) -> float:
    """Main-sequence Teff [K] for an absolute G (or V) magnitude; a mere estimate for stars without a usable colour."""
    x, y = (_MS_MG, _MS_MG_TEFF) if gaia_g else (_MS_MV, _MS_MV_TEFF)
    return float(np.interp(abs_mag, x, y))


# G-RP of the main sequence: median of well-measured catalog stars (BP and RP S/N > 100, |C*| < 3 sigma) on the
# BP-RP scale above, so both colours give the same Teff; the last three points from the M_G sequence (M7-M8.5).
# Fainter than M_G = 15.2 (about M8) G-RP hardly changes with Teff any more and is not used.
_G_RP_KNOTS: Tuple[float, ...] = (
    -0.0245, 0.0724, 0.1972, 0.3452, 0.4446, 0.5312, 0.6299, 0.7201, 0.8068, 0.8870, 0.9605, 1.0325, 1.0946, 1.1491,
    1.1953, 1.2377, 1.2764, 1.3118, 1.3456, 1.3758, 1.4012, 1.4278, 1.4543, 1.5050, 1.5330, 1.6000,
)
_G_RP_BP_RP: Tuple[float, ...] = (
    -0.0459, 0.0984, 0.3052, 0.5422, 0.7198, 0.8886, 1.0929, 1.2968, 1.5042, 1.7041, 1.9011, 2.1085, 2.3082, 2.5098,
    2.7004, 2.8942, 3.0853, 3.2722, 3.4726, 3.6783, 3.8681, 4.0684, 4.3056,
)
_G_RP_MAX = 1.60
_G_RP_MG_LIMIT = 15.2
# Later than about M8.5 neither BP-RP (turns back) nor G-RP measures the temperature
_COLOUR_MG_LIMIT = 15.9

# White dwarfs: median pure-hydrogen Teff of Gentile Fusillo et al. (2021) within 200 ly, BP S/N > 30
_WD_BP_RP: Tuple[float, ...] = (
    -0.60, -0.452, -0.340, -0.249, -0.153, -0.053, 0.053, 0.150, 0.249, 0.352, 0.450, 0.552, 0.647, 0.753, 0.850,
    0.948, 1.052, 1.145, 1.245, 1.341, 1.452, 1.531, 1.70,
)
_WD_LOG_TEFF: Tuple[float, ...] = tuple(
    math.log10(t) for t in (
        50000.0, 33211.0, 24200.0, 18983.0, 15419.0, 12987.0, 11225.0, 9973.0, 9008.0, 8151.0, 7438.0, 6872.0, 6433.0,
        6032.0, 5702.0, 5424.0, 5142.0, 4908.0, 4689.0, 4457.0, 4190.0, 3945.0, 3550.0,
    )
)


def white_dwarf_teff(bp_rp: float) -> float:
    """Teff [K] of a white dwarf from BP-RP (hydrogen atmosphere)."""
    return 10.0 ** float(np.interp(bp_rp, _WD_BP_RP, _WD_LOG_TEFF))


def g_rp_to_teff(g_rp: float) -> float:
    """Teff [K] from G-RP on the same scale as bp_rp_to_teff()."""
    return 10.0 ** float(np.interp(g_rp, _G_RP_KNOTS, _G_RP_LOG_TEFF))


def colour_teff(
    abs_mag: float, bp_rp: Optional[float], g_rp: Optional[float] = None, bp_quality: int = 2
) -> Optional[float]:
    """Teff [K] from Gaia colours alone; None if they carry no information.

    Order: clean BP-RP, clean G-RP, contaminated but well-exposed BP-RP. Giants (M_G < 3.5) use the relation of
    Mucciarelli, Bellazzini & Massari (2021) for solar metallicity, all others the main-sequence relation.
    """
    if abs_mag > _COLOUR_MG_LIMIT:
        return None
    if g_rp is not None and bp_quality < 2 and abs_mag <= _G_RP_MG_LIMIT and _G_RP_KNOTS[0] <= g_rp <= _G_RP_MAX:
        return g_rp_to_teff(g_rp)
    if bp_rp is None or bp_quality < 1:
        return None
    if abs_mag < 3.5 and 0.9 <= bp_rp <= 1.81:
        return 5040.0 / (0.5323 + 0.4775 * bp_rp - 0.0344 * bp_rp * bp_rp)
    return bp_rp_to_teff(bp_rp)


# Quality limits of Gaia photometry (one criterion for diagrams and temperatures)
PHOT_MIN_SNR_BP = 20.0
PHOT_MIN_SNR_RP = 30.0
PHOT_MAX_EXCESS_SIGMA = 5.0         # |C*| in sigma; for G >= 18 the BP flux bias of faint red stars shifts C* upwards
PHOT_MAX_EXCESS_SIGMA_FAINT = 10.0


def gaia_excess_sigma(g: float, bp: float, rp: float, snr_bp: float, snr_rp: float, excess: float) -> float:
    """Corrected BP/RP flux excess C* (Riello et al. 2021) in sigma, including the photon noise of BP and RP."""
    x = bp - rp
    if x < 0.5:
        f = 1.154360 + 0.033772 * x + 0.032277 * x * x
    elif x < 4.0:
        f = 1.162004 + 0.011464 * x + 0.049255 * x * x - 0.005879 * x**3
    else:
        f = 1.057572 + 0.140537 * x
    r_bp = 10.0 ** (-0.4 * (bp - 25.3385 - g + 25.6874))
    r_rp = 10.0 ** (-0.4 * (rp - 24.7479 - g + 25.6874))
    s = math.sqrt((0.0059898 + 8.817481e-12 * g**7.618399) ** 2 + (r_bp / snr_bp) ** 2 + (r_rp / snr_rp) ** 2)
    return (excess - f) / s


def gaia_photometry_quality(phot: Optional[Sequence[Optional[float]]]) -> Tuple[int, bool]:
    """(BP-RP quality, G-RP usable) for (G, BP, RP, BP S/N, RP S/N, flux excess).

    BP-RP quality: 2 = clean, 1 = well exposed but contaminated (neighbour, blend), 0 = too faint in BP or RP.
    """
    if phot is None or len(phot) != 6 or any(v is None or not math.isfinite(v) for v in phot):
        return 0, False
    g, bp, rp, s_bp, s_rp, exc = phot
    if s_rp < PHOT_MIN_SNR_RP or s_bp <= 0.0:
        return 0, False
    limit = PHOT_MAX_EXCESS_SIGMA if g < 18.0 else PHOT_MAX_EXCESS_SIGMA_FAINT
    clean = g < 4.0 or abs(gaia_excess_sigma(g, bp, rp, s_bp, s_rp, exc)) <= limit  # C* undefined for saturated stars
    if s_bp < PHOT_MIN_SNR_BP:
        return 0, clean
    return (2 if clean else 1), clean


def is_white_dwarf_locus(abs_mag: float, bp_rp: float) -> bool:
    """White-dwarf region of the Gaia HRD (colour-magnitude cuts of Gentile Fusillo et al. 2019)."""
    c = float(bp_rp)
    return (
        c < 1.7
        and abs_mag > 5.0
        and abs_mag > 5.93 + 5.047 * c
        and abs_mag > 6.0 * c**3 - 21.77 * c**2 + 27.91 * c + 0.897
    )


def legacy_bp_rp_to_teff(bp_rp: float) -> float:
    """Previous piecewise BP-RP->Teff formula (kept only to detect & upgrade legacy cached values)."""
    c = max(-0.5, min(5.0, float(bp_rp)))
    if c <= 0.0:
        return 10000.0 + (-c) * 28000.0
    if c <= 2.0:
        inv_t = 0.505 + 0.345 * c + 0.028 * c * c
        return max(2400.0, min(14000.0, 5040.0 / inv_t))
    t = 3850.0 * math.exp(-0.24 * (c - 1.8))
    return max(1500.0, min(3850.0, t))


def v110_bp_rp_to_teff(bp_rp: float) -> float:
    """BP-RP->Teff calibration of v1.1.0 (kept only to recognise stored derived values)."""
    return bp_rp_to_teff(bp_rp, _BP_RP_KNOTS_V110, _LOG_TEFF_KNOTS_V110)


def bp_rp_to_teff(
    bp_rp: float,
    knots_c: Tuple[float, ...] = _BP_RP_KNOTS,
    knots_lt: Tuple[float, ...] = _LOG_TEFF_KNOTS,
) -> float:
    """Smooth, monotonic effective temperature [K] from Gaia DR3 (G_BP - G_RP) color index."""
    c = float(bp_rp)
    if c <= knots_c[0]:
        # Smooth blue extrapolation (very hot O/B/WD)
        slope = (knots_lt[1] - knots_lt[0]) / (knots_c[1] - knots_c[0])
        lt = knots_lt[0] + slope * max(-0.4, c - knots_c[0])
        return min(50000.0, 10.0 ** lt)
    if c >= knots_c[-1]:
        # Smooth red extrapolation (ultra-cool L/T brown dwarfs, no hard wall at c=5.0)
        slope = (knots_lt[-1] - knots_lt[-2]) / (knots_c[-1] - knots_c[-2])
        lt = knots_lt[-1] + slope * min(2.0, c - knots_c[-1])
        return max(650.0, 10.0 ** lt)
    # Piecewise linear interpolation in log10(T_eff) (strictly continuous & monotonic)
    lo = 0
    hi = len(knots_c) - 1
    while hi - lo > 1:
        mid = (lo + hi) >> 1
        if knots_c[mid] <= c:
            lo = mid
        else:
            hi = mid
    frac = (c - knots_c[lo]) / (knots_c[hi] - knots_c[lo])
    lt = knots_lt[lo] + frac * (knots_lt[hi] - knots_lt[lo])
    return 10.0 ** lt


_G_RP_LOG_TEFF: Tuple[float, ...] = tuple(
    [math.log10(bp_rp_to_teff(c)) for c in _G_RP_BP_RP] + [math.log10(t) for t in (2670.0, 2600.0, 2400.0)]
)


def bv_to_teff(bv: float) -> float:
    """Ballesteros (2012) effective temperature [K] from Johnson B-V color index."""
    c = max(-0.4, min(2.2, float(bv)))
    return 4600.0 * (1.0 / (0.92 * c + 1.7) + 1.0 / (0.92 * c + 0.62))


def teff_to_rgb(teff_k: float, spectral_class: str = "") -> Tuple[float, float, float]:
    """Compute physically grounded, visually distinguishable RGB color for a star's surface temperature.

    - RG (Red Giants): temperature-graded rich reddish-amber (4800 K) to deep glowing crimson-red (3200 K)
    - D (White Dwarfs): crisp brilliant ice-cyan-white
    - NS (Neutron Stars): electric pulsar violet-cyan
    - L/T/Y (Brown Dwarfs): deep ruby-magenta
    - O..M: realistic blackbody progression with gentle visual saturation
    """
    sp = (spectral_class or "").upper()
    if sp == "NS":
        return (0.64, 0.56, 1.00)
    if sp == "D":
        t = max(4500.0, min(40000.0, teff_k if teff_k > 0 else 11000.0))
        if t >= 9000.0:
            return (0.72, 0.93, 1.00)
        return (0.84, 0.94, 1.00)
    if sp == "RG":
        # Red Giants: smoothly graded reddish hue by effective surface temperature (3000 K .. 5000 K)
        t = max(2800.0, min(5100.0, float(teff_k) if teff_k > 0 else 4200.0))
        frac = (t - 2800.0) / (5100.0 - 2800.0)  # 0.0 (very cool M giant) -> 1.0 (warm K0 giant)
        r = 1.00
        g = 0.22 + 0.36 * (frac ** 1.15)        # 0.22 (deep red) -> 0.58 (reddish-orange)
        b = 0.08 + 0.16 * (frac ** 1.45)        # 0.08 -> 0.24
        return (r, g, b)
    if sp in ("L", "T", "Y"):
        if sp == "L":
            return (0.84, 0.22, 0.28)
        if sp == "T":
            return (0.66, 0.18, 0.44)
        return (0.48, 0.16, 0.48)

    t = max(1800.0, min(45000.0, float(teff_k) if teff_k > 0 else 5772.0))
    t_h = t / 100.0

    if t_h <= 66.0:
        r = 1.0
        g = max(0.0, min(1.0, (99.4708025861 * math.log(max(t_h, 1.0)) - 161.1195681661) / 255.0))
        if t_h <= 19.0:
            b = 0.0
        else:
            b = max(0.0, min(1.0, (138.5177312231 * math.log(t_h - 10.0) - 305.0447927307) / 255.0))
    else:
        r = max(0.0, min(1.0, (329.698727446 * ((t_h - 60.0) ** -0.1332047592)) / 255.0))
        g = max(0.0, min(1.0, (288.1221695283 * ((t_h - 60.0) ** -0.0755148492)) / 255.0))
        b = 1.0

    sat = 1.18
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    r = max(0.0, min(1.0, lum + (r - lum) * sat))
    g = max(0.0, min(1.0, lum + (g - lum) * sat))
    b = max(0.0, min(1.0, lum + (b - lum) * sat))
    return (r, g, b)


def estimate_bolometric_correction(teff_k: float, is_gaia_g: bool = False) -> float:
    """Approximate bolometric correction (BC_V or Gaia BC_G, in magnitudes) from Teff [K]."""
    t = max(2200.0, min(40000.0, float(teff_k)))
    log_t = math.log10(t)
    if is_gaia_g:
        if t > _BC_G_TEFF[-1]:
            return _BC_G[-1] - 5.9 * (log_t - _BC_G_LOG_TEFF[-1])
        return float(np.interp(log_t, _BC_G_LOG_TEFF, _BC_G))

    if log_t >= 3.90:
        return -0.15 - 3.6 * (log_t - 3.90)
    if log_t >= 3.70:
        return -0.08 - 1.2 * ((log_t - 3.82) ** 2) * 10.0
    return max(-4.2, -0.20 - 8.0 * ((3.70 - log_t) ** 1.35))


# Effective temperatures of K/M supergiants (Levesque et al. 2005, ApJ 628, 973); x: K0 = 0, M0 = 10
_RSG_X = (1.0, 2.5, 8.0, 10.0, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 14.0, 14.5, 15.0)
_RSG_TEFF = (4100.0, 4015.0, 3840.0, 3790.0, 3745.0, 3710.0, 3660.0, 3615.0, 3605.0, 3550.0, 3535.0, 3535.0, 3450.0)


def red_supergiant_teff(spectral_type: str) -> Optional[float]:
    """Temperature of a K/M supergiant (luminosity class I) from its spectral type, otherwise None."""
    m = re.match(r"\s*([KM])(\d(?:\.\d)?)(?:\s*-\s*(?:([KM])?(\d(?:\.\d)?)))?[\s-]*I(?![IV])", spectral_type or "")
    if not m:
        return None
    x1 = float(m[2]) + (10.0 if m[1] == "M" else 0.0)
    x2 = x1 if m[4] is None else float(m[4]) + (10.0 if (m[3] or m[1]) == "M" else 0.0)
    return float(np.interp(0.5 * (x1 + x2), _RSG_X, _RSG_TEFF))


def estimate_stellar_parameters(
    abs_mag: float,
    teff_k: Optional[float] = None,
    bp_rp: Optional[float] = None,
    bv: Optional[float] = None,
    spectral_type: str = "",
    radius_solar: Optional[float] = None,
    luminosity_solar: Optional[float] = None,
    mass_solar: Optional[float] = None,
    is_gaia_g: bool = False,
    g_rp: Optional[float] = None,
    bp_quality: int = 2,
) -> Tuple[float, float, float, float, str]:
    """Compute physically consistent (teff_k, luminosity_solar, radius_solar, mass_solar, spectral_class)."""
    sp_text = (spectral_type or "").strip()
    t = teff_k if (teff_k is not None and teff_k > 200.0) else None
    c = bp_rp if (bp_rp is not None and math.isfinite(bp_rp)) else None
    b_v = bv if (bv is not None and math.isfinite(bv)) else None

    # A literature type that contradicts the Gaia colour-magnitude position (type of a companion) is ignored
    if sp_text and is_gaia_g and c is not None:
        lit_d = parse_base_spectral_letter(sp_text) == "D"
        if (is_white_dwarf_locus(abs_mag, c) and not lit_d) or (lit_d and (c > 1.7 or (c > 0.8 and abs_mag < 9.0))):
            sp_text = ""

    if sp_text:
        # 1a. Literature spectral type
        base_cls = parse_base_spectral_letter(sp_text, teff_k=t, abs_mag=abs_mag)
        rsg_t = red_supergiant_teff(sp_text) if t is None else None
        if rsg_t is not None:  # colours of supergiants are reddened and off the dwarf calibration
            t = rsg_t
        if t is None:
            if base_cls == "D" and c is not None:
                t = white_dwarf_teff(c)
            elif is_gaia_g:
                t = colour_teff(abs_mag, c, g_rp, bp_quality)
                if t is None and abs_mag > _COLOUR_MG_LIMIT and base_cls in ("M", "L"):
                    t = main_sequence_teff(abs_mag, True)
            elif c is not None:
                t = bp_rp_to_teff(c)
        if t is None:
            if b_v is not None:
                t = bv_to_teff(b_v)
            else:
                t = SPECTRAL_CANONICAL_TEFF.get(base_cls, 5772.0)
        # Early type in plain contradiction to the measured temperature (e.g. "O..." at 3700 K)
        if base_cls in ("O", "B") and t < 6000.0:
            base_cls = parse_base_spectral_letter("", teff_k=t)
    elif c is not None and is_white_dwarf_locus(abs_mag, c):
        # 1b. White dwarf from the Gaia colour-magnitude diagram
        base_cls = "D"
        if t is None:
            t = white_dwarf_teff(c)
    else:
        # 1c. Temperature from colour; an estimate from the absolute magnitude only without any usable colour
        if t is None and is_gaia_g:
            t = colour_teff(abs_mag, c, g_rp, bp_quality)
        elif t is None and c is not None:
            t = bp_rp_to_teff(c)
        if t is None:
            t = bv_to_teff(b_v) if b_v is not None else main_sequence_teff(abs_mag, is_gaia_g)
        base_cls = parse_base_spectral_letter("", teff_k=t)

    # 2. Bolometric luminosity from absolute magnitude
    lum = luminosity_solar if (luminosity_solar is not None and luminosity_solar > 0.0) else None
    if lum is None:
        if base_cls == "NS":
            lum = 0.001
        elif radius_solar is not None and radius_solar > 0.0:
            lum = radius_solar**2 * (t / SUN_TEFF_K) ** 4  # known radius: Stefan-Boltzmann
        else:
            bc = estimate_bolometric_correction(t, is_gaia_g=is_gaia_g)
            if not is_gaia_g and t <= 4300.0 and red_supergiant_teff(sp_text) is not None:
                tk = max(3.2, t / 1000.0)  # BC_V of red supergiants (Levesque et al. 2005)
                bc = -298.954 + 217.532 * tk - 53.140 * tk**2 + 4.34602 * tk**3
            m_bol = abs_mag + bc
            lum = 10.0 ** (0.4 * (4.74 - m_bol))
            lum = max(1e-6, min(1e6, lum))

    # 3. Physical stellar radius via Stefan-Boltzmann law (with degenerate-matter physics for D / NS / L-T-Y)
    rad = radius_solar if (radius_solar is not None and radius_solar > 0.0) else None
    if rad is None:
        if base_cls == "NS":
            rad = SPECTRAL_CANONICAL_RADIUS["NS"]
        elif base_cls == "D":
            rad = 0.012
        elif base_cls in ("L", "T", "Y"):
            rad = SPECTRAL_CANONICAL_RADIUS.get(base_cls, 0.09)
        else:
            rad = math.sqrt(max(lum, 1e-7)) * ((SUN_TEFF_K / max(t, 2000.0)) ** 2)
            rad = max(0.08, min(2000.0, rad))

    # 4. Promote cool giants to dedicated Red Giant class ('RG')
    sp_cls = "RG" if is_red_giant_star(spectral_type, base_cls, t, rad, abs_mag) else base_cls

    # 5. Approximate mass (physically accurate across M-dwarfs, Red Giants, and massive O/B/Supergiants)
    mass = mass_solar if (mass_solar is not None and mass_solar > 0.0) else None
    if mass is None:
        if sp_cls == "NS":
            mass = 1.44
        elif sp_cls == "D":
            mass = 0.62
        elif sp_cls in ("L", "T", "Y"):
            mass = SPECTRAL_CANONICAL_MASS.get(sp_cls, 0.05)
        elif sp_cls == "RG":
            # Normal Red Giants (RGB/clump) are ~0.9-4.5 M_sun; only luminous Red Supergiants (L >= 5000 L_sun) are massive CCSN progenitors
            if lum >= 5000.0:
                mass = max(8.0, min(35.0, (lum / 1.4) ** (1.0 / 3.5)))
            else:
                mass = max(0.9, min(4.8, (lum ** 0.22) * 0.72))
        elif sp_cls in ("O", "B"):
            # Hot massive O/B stars obey steep mass-luminosity even when evolved (rad >= 4.5 R_sun)
            if lum < 16.0:
                mass = max(1.8, lum ** 0.25)
            elif lum < 55000.0:
                mass = (lum / 1.4) ** (1.0 / 3.5)
            else:
                mass = 20.6 * ((lum / 55000.0) ** (1.0 / 2.4))
            mass = max(2.0, min(90.0, mass))
        elif rad >= 4.5 and t < 7500.0:
            # Yellow/orange giants (F/G/K III)
            if lum >= 5000.0:
                mass = max(7.0, min(30.0, (lum / 1.4) ** (1.0 / 3.5)))
            else:
                mass = max(1.0, min(5.5, (lum ** 0.23) * 0.78))
        else:
            if lum < 0.03:
                mass = max(0.08, (lum / 0.23) ** (1.0 / 2.3))
            elif lum < 16.0:
                mass = lum ** 0.25
            else:
                mass = (lum / 1.4) ** (1.0 / 3.5)
            mass = max(0.08, min(60.0, mass))

    return float(t), float(lum), float(rad), float(mass), sp_cls


def compute_visual_radius_ly(
    radius_solar: float,
    abs_mag: float,
    spectral_class: str,
    size_mode: str = "radius",
) -> float:
    """Map physical stellar radius or luminosity into crisp, clearly distinguishable 3D radii [ly].

    - Mode 'radius': compressed log/power mapping of physical R / R_sun so Red Giants (10-84 R_sun)
      clearly stand out as large reddish orbs above A/F/G/K/M main-sequence stars and tiny White Dwarfs.
    - Mode 'luminosity': scales by absolute magnitude M (brighter = larger).
    """
    if spectral_class == "NS":
        return 0.095  # Compact core with room for crisp pulsar classification symbol
    if spectral_class == "D":
        return 0.072  # Compact core with room for crisp diamond classification symbol

    if size_mode == "luminosity":
        norm = max(0.0, min(1.0, (16.5 - abs_mag) / 18.0))
        base = 0.045 + 0.56 * (norm ** 1.85)
        return max(base, 0.34) if spectral_class == "RG" else base

    r = max(0.008, float(radius_solar))
    if spectral_class in ("L", "T", "Y"):
        return 0.046
    if spectral_class == "RG":
        # Red Giants: unmistakably large glowing reddish orbs (0.34 .. 0.76 ly)
        return max(0.32, 0.20 + 0.135 * math.log1p(max(1.0, r)))
    if r >= 1.0:
        return 0.175 + 0.118 * math.log1p(r - 1.0)
    return 0.045 + 0.130 * (r ** 0.65)
