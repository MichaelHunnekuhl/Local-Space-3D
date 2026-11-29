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
from typing import Optional, Tuple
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
    """Propagate (N, 3) Galactic star positions [ly] from J2000.0 by dt_years."""
    if abs(dt_years) < 1e-9 or pos0_gal_ly.shape[0] == 0:
        return pos0_gal_ly.copy()

    if mode != "epicyclic":
        return pos0_gal_ly + vel0_gal_kms * (KM_S_TO_LY_YR * dt_years)

    k = KAPPA_RAD_YR
    nu = NU_Z_RAD_YR
    om = OMEGA_0_RAD_YR
    a_oort = OORT_A_RAD_YR
    b_oort = OORT_B_RAD_YR

    kt = k * dt_years
    nt = nu * dt_years
    ck = math.cos(kt)
    sk = math.sin(kt)
    cn = math.cos(nt)
    sn = math.sin(nt)

    u_sun = SUN_LSR_UVW_KMS[0] * KM_S_TO_LY_YR
    v_sun = SUN_LSR_UVW_KMS[1] * KM_S_TO_LY_YR
    w_sun = SUN_LSR_UVW_KMS[2] * KM_S_TO_LY_YR

    def _lsr_pos(x0, y0, z0, u0, v0, w0):
        c1 = -u0 / k
        c2 = (v0 - 2.0 * a_oort * x0) / (2.0 * b_oort)
        x_t = x0 + (u0 / k) * sk - (v0 - 2.0 * a_oort * x0) / (2.0 * b_oort) * (1.0 - ck)
        y_t = (
            y0
            + 2.0 * a_oort * (x0 + c2) * dt_years
            + (2.0 * om / k) * (c1 * (1.0 - ck) - c2 * sk)
        )
        z_t = z0 * cn + (w0 / nu) * sn
        return x_t, y_t, z_t

    xs_t, ys_t, zs_t = _lsr_pos(0.0, 0.0, SUN_Z0_LY, u_sun, v_sun, w_sun)

    x0 = pos0_gal_ly[:, 0]
    y0 = pos0_gal_ly[:, 1]
    z0 = pos0_gal_ly[:, 2] + SUN_Z0_LY
    u0 = vel0_gal_kms[:, 0] * KM_S_TO_LY_YR + u_sun
    v0 = vel0_gal_kms[:, 1] * KM_S_TO_LY_YR + v_sun
    w0 = vel0_gal_kms[:, 2] * KM_S_TO_LY_YR + w_sun

    xt, yt, zt = _lsr_pos(x0, y0, z0, u0, v0, w0)

    out = np.empty_like(pos0_gal_ly)
    out[:, 0] = xt - xs_t
    out[:, 1] = yt - ys_t
    out[:, 2] = zt - zs_t
    return out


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
    sp = (spectral_type or "").strip().upper()
    if sp:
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

    # White dwarf locus in HR diagram (hot & intrinsically faint)
    if teff_k is not None and abs_mag is not None:
        if abs_mag > 9.5 and teff_k > 4200.0:
            return "D"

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
        if teff_k >= 3700.0:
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


def bp_rp_to_teff(bp_rp: float) -> float:
    """Estimate effective temperature [K] from Gaia DR3 (G_BP - G_RP) color index."""
    c = max(-0.5, min(5.0, float(bp_rp)))
    if c <= 0.0:
        return 10000.0 + (-c) * 28000.0
    if c <= 2.0:
        inv_t = 0.505 + 0.345 * c + 0.028 * c * c
        return max(2400.0, min(14000.0, 5040.0 / inv_t))
    t = 3850.0 * math.exp(-0.24 * (c - 1.8))
    return max(1500.0, min(3850.0, t))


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
    """Approximate bolometric correction (BC_V or Gaia BC_G, in magnitudes <= 0) from Teff [K]."""
    t = max(2200.0, min(40000.0, float(teff_k)))
    log_t = math.log10(t)
    if is_gaia_g:
        # Gaia DR3 G-band is broad and red-sensitive, so BC_G is much gentler for cool M/K stars!
        if log_t >= 3.90:
            return -0.15 - 3.4 * (log_t - 3.90)
        if log_t >= 3.68:
            return -0.04 - 0.8 * ((log_t - 3.79) ** 2) * 8.0
        return max(-2.2, -0.12 - 3.8 * ((3.68 - log_t) ** 1.25))

    if log_t >= 3.90:
        return -0.15 - 3.6 * (log_t - 3.90)
    if log_t >= 3.70:
        return -0.08 - 1.2 * ((log_t - 3.82) ** 2) * 10.0
    return max(-4.2, -0.20 - 8.0 * ((3.70 - log_t) ** 1.35))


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
) -> Tuple[float, float, float, float, str]:
    """Compute physically consistent (teff_k, luminosity_solar, radius_solar, mass_solar, spectral_class)."""
    base_cls = parse_base_spectral_letter(spectral_type, teff_k=teff_k, abs_mag=abs_mag)

    # 1. Effective temperature
    t = teff_k if (teff_k is not None and teff_k > 200.0) else None
    if t is None:
        if bp_rp is not None and math.isfinite(bp_rp):
            t = bp_rp_to_teff(bp_rp)
        elif bv is not None and math.isfinite(bv):
            t = bv_to_teff(bv)
        else:
            t = SPECTRAL_CANONICAL_TEFF.get(base_cls, 5772.0)

    if not (spectral_type or "").strip():
        base_cls = parse_base_spectral_letter("", teff_k=t, abs_mag=abs_mag)

    # 2. Bolometric luminosity from absolute magnitude
    lum = luminosity_solar if (luminosity_solar is not None and luminosity_solar > 0.0) else None
    if lum is None:
        if base_cls == "NS":
            lum = 0.001
        else:
            bc = estimate_bolometric_correction(t, is_gaia_g=is_gaia_g)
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
            rad = max(0.08, min(180.0, rad))

    # 4. Promote cool giants to dedicated Red Giant class ('RG')
    sp_cls = "RG" if is_red_giant_star(spectral_type, base_cls, t, rad, abs_mag) else base_cls

    # 5. Approximate mass
    mass = mass_solar if (mass_solar is not None and mass_solar > 0.0) else None
    if mass is None:
        if sp_cls == "NS":
            mass = 1.44
        elif sp_cls == "D":
            mass = 0.62
        elif sp_cls in ("L", "T", "Y"):
            mass = SPECTRAL_CANONICAL_MASS.get(sp_cls, 0.05)
        elif sp_cls == "RG" or rad >= 4.5:
            mass = max(0.9, min(6.0, (lum ** 0.22) * 0.72))
        else:
            if lum < 0.03:
                mass = max(0.08, (lum / 0.23) ** (1.0 / 2.3))
            elif lum < 16.0:
                mass = lum ** 0.25
            else:
                mass = (lum / 1.4) ** (1.0 / 3.5)
            mass = max(0.08, min(40.0, mass))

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
