"""Astrophysical analysis engines for Gaia DR3 6D kinematics:

1. Star-to-Star Close Encounter Finder (Target Star & All-Pairs Space Scan)
   - Vectorized analytical closest approach + time-sliced 3D spatial hashing
     for fast all-pairs scanning across the full 150+ ly catalog.
   - Clean separation of true hyperbolic flybys vs. wide co-moving binaries
     and optional radial-velocity outlier protection.

2. Stellar Stream & Moving Group Analyzer
   - Predefined nearby moving groups & dynamical streams (Hyades, Pleiades,
     Ursa Major / Sirius, Coma Berenices, Beta Pictoris / AB Doradus,
     Hercules Bar-Resonance Stream, Arcturus Stream, Galactic Halo).
   - Automatic 3D (U, V, W) velocity-space DBSCAN clustering (pure NumPy with
     3D cell hashing — zero extra dependencies).
   - Spectral-class enrichment comparison (Stream vs. Field) and
     Age-Velocity-Dispersion Relation (AVR) statistics.
"""

from __future__ import annotations

import math
import os
import time
import zlib
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple
import numpy as np

from .astrometry import (
    AU_PER_LY,
    DEG2RAD,
    ICRS_TO_GALACTIC,
    KM_S_TO_LY_YR,
    NU_Z_RAD_YR,
    PC_TO_LY,
    PM_K,
    SPECTRAL_CLASSES,
    SUN_Z0_LY,
    minimize_separation_epicyclic,
    propagate_positions_gal,
    propagate_separation_epicyclic,
)
from .catalog import SPECTRAL_TO_IDX, LocalSpaceCatalog, StarRecord, _norm_star_name

# Known erroneous / suspect Gaia DR3 RV entries (e.g. magnetic white dwarf Zeeman artifacts)
KNOWN_RV_ARTIFACT_IDS = {
    "gaia_5544743925212648320",  # WD 0810-353
    "gaia_3320184202856435840",  # GJ 1087 = EGGR 290 (Bailer-Jones 2022)
}
RV_ERR_LIMIT_KMS = 10.0
RV_SPEED_LIMIT_KMS = 160.0


def rv_warning_reason(star: StarRecord) -> str:
    """Why the radial velocity of a star is uncertain: "artifact", "wd", "error", "speed" or ""."""
    if star.star_id == "sun" or not star.has_rv:
        return ""
    if star.star_id in KNOWN_RV_ARTIFACT_IDS or f"gaia_{star.gaia_id}" in KNOWN_RV_ARTIFACT_IDS:
        return "artifact"
    # Gaia DR3 has no white-dwarf templates; catalog RVs mostly contain the gravitational redshift
    if star.spectral_class == "D" and not star._is_curated():
        return "wd"
    if star.rv_err_km_s is not None and star.rv_err_km_s > RV_ERR_LIMIT_KMS:
        return "error"
    if star.speed_kms > RV_SPEED_LIMIT_KMS:
        return "speed"
    return ""


def sun_approach_defined(star: StarRecord) -> bool:
    """The closest approach needs a complete space velocity (RV and proper motion)."""
    return star.has_rv and (abs(star.pmra_mas_yr) > 1e-5 or abs(star.pmdec_mas_yr) > 1e-5)

# Distinct vivid RGB palette for multi-stream 3D highlighting
STREAM_PALETTE: Tuple[Tuple[float, float, float], ...] = (
    (0.22, 0.88, 1.00),  # Electric Cyan
    (1.00, 0.56, 0.18),  # Amber Orange
    (0.32, 0.96, 0.58),  # Emerald Mint
    (0.96, 0.36, 0.78),  # Magenta Rose
    (0.98, 0.88, 0.24),  # Solar Gold
    (0.64, 0.48, 1.00),  # Pulsar Violet
    (1.00, 0.36, 0.36),  # Coral Red
    (0.45, 0.76, 1.00),  # Sky Blue
    (0.74, 0.96, 0.26),  # Lime
    (1.00, 0.68, 0.82),  # Soft Pink
)


@dataclass
class KnownMovingGroupDef:
    group_id: str
    name_de: str
    name_en: str
    uvw_kms: Optional[Tuple[float, float, float]]  # None -> speed threshold (Halo)
    radius_kms: float
    color_rgb: Tuple[float, float, float]
    desc_de: str
    desc_en: str
    min_speed_kms: float = 0.0
    max_speed_kms: float = 350.0


# Boundary thick disk / halo in |v_LSR| [km/s], used by all modules
GALACTIC_HALO_KMS = 180.0

KNOWN_MOVING_GROUPS: Tuple[KnownMovingGroupDef, ...] = (
    KnownMovingGroupDef(
        group_id="hyades",
        name_de="Hyaden-Strom & Gezeitenschweife",
        name_en="Hyades Stream & Tidal Tails",
        uvw_kms=(-42.0, -19.0, -2.0),
        radius_kms=6.5,
        color_rgb=(1.00, 0.62, 0.22),
        desc_de="Ausgedehnter Gezeitenstrom des ~650 Mio. J. alten Hyaden-Sternhaufens (Kern ~153 Lj), dessen Ausläufer mitten durch unsere 150-Lj-Umgebung ziehen.",
        desc_en="Extended tidal stream of the ~650 Myr Hyades open cluster (core ~153 ly) whose tidal tails sweep directly through the 150 ly solar neighborhood.",
    ),
    KnownMovingGroupDef(
        group_id="pleiades",
        name_de="Plejaden / Lokale Assoziation",
        name_en="Pleiades / Local Association",
        uvw_kms=(-12.0, -22.0, -11.0),
        radius_kms=6.5,
        color_rgb=(0.25, 0.86, 1.00),
        desc_de="Junge Bewegungsgruppe (~20–150 Mio. J., verwandt mit Plejaden, Tucana-Horologium und Carina) mit enger, kalter Geschwindigkeitsverteilung.",
        desc_en="Young co-moving association (~20–150 Myr, linked to Pleiades, Tucana-Horologium & Carina) with cold, coherent kinematics.",
    ),
    KnownMovingGroupDef(
        group_id="ursa_major",
        name_de="Ursa-Major-Gruppe (Sirius-Superhaufen)",
        name_en="Ursa Major Group (Sirius Supercluster)",
        uvw_kms=(14.0, 2.0, -9.0),
        radius_kms=6.5,
        color_rgb=(0.32, 0.96, 0.58),
        desc_de="Nächste klassische Bewegungsgruppe (~400–500 Mio. J., inkl. Merak, Alioth, Megrez, Mizar/Alkor) — stark angereichert an heißen A- und F-Sternen.",
        desc_en="Nearest classic moving group (~400–500 Myr, incl. Merak, Alioth, Megrez, Mizar/Alcor) — strongly enriched in hot A and F stars.",
    ),
    KnownMovingGroupDef(
        group_id="coma_ber",
        name_de="Coma-Berenices-Bewegungsgruppe",
        name_en="Coma Berenices Moving Group",
        uvw_kms=(-11.0, -6.0, -8.0),
        radius_kms=5.5,
        color_rgb=(0.98, 0.86, 0.28),
        desc_de="Lokale Scheiben-Bewegungsgruppe in Richtung des Coma-Berenices-Haufens mit geringer vertikaler Dispersion.",
        desc_en="Local thin-disk moving group associated with the Coma Berenices stream showing low vertical velocity dispersion.",
    ),
    KnownMovingGroupDef(
        group_id="beta_pic",
        name_de="β-Pictoris-Bewegungsgruppe",
        name_en="β Pictoris Moving Group",
        uvw_kms=(-10.9, -16.0, -9.0),  # Gagné et al. 2018 (BANYAN Σ)
        radius_kms=5.5,
        color_rgb=(0.96, 0.42, 0.80),
        desc_de="Sehr junge lokale Sternassoziation (~24 Mio. J., inkl. β Pictoris mit Trümmerscheibe & Exoplaneten) nahe der Galaktischen Ebene.",
        desc_en="Very young local stellar association (~24 Myr, incl. β Pictoris with debris disk & planets) close to the Galactic plane.",
    ),
    KnownMovingGroupDef(
        group_id="ab_dor",
        name_de="AB-Doradus-Bewegungsgruppe",
        name_en="AB Doradus Moving Group",
        uvw_kms=(-7.2, -27.6, -14.2),  # Gagné et al. 2018 (BANYAN Σ)
        radius_kms=4.5,
        color_rgb=(0.99, 0.66, 0.86),
        desc_de="Junge Bewegungsgruppe (~150 Mio. J.) um AB Doradus, kinematisch den Plejaden verwandt.",
        desc_en="Young moving group (~150 Myr) around AB Doradus, kinematically related to the Pleiades.",
    ),
    KnownMovingGroupDef(
        group_id="hercules",
        name_de="Herkules-Strom (Balken-Resonanz)",
        name_en="Hercules Stream (Bar Resonance)",
        uvw_kms=(-35.0, -50.0, 0.0),
        radius_kms=12.0,
        color_rgb=(0.70, 0.52, 1.00),
        desc_de="Kein gemeinsamer Geburtshaufen, sondern ein dynamischer Resonanzstrom durch den zentralen Balken der Milchstraße — dominiert von älteren G/K/M-Sternen.",
        desc_en="A dynamical resonance stream sculpted by the Milky Way's central bar rather than a single birth cluster — dominated by older G/K/M stars.",
    ),
    KnownMovingGroupDef(
        group_id="arcturus",
        name_de="Arktur-Strom (Dicke Scheibe)",
        name_en="Arcturus Stream (Thick Disk)",
        uvw_kms=(0.0, -100.0, 0.0),
        radius_kms=22.0,
        color_rgb=(1.00, 0.40, 0.36),
        desc_de="Alter, metallarmer Strom der Dicken Scheibe (benannt nach dem Roten Riesen Arktur), der deutlich langsamer als die Sonne um das Galaktische Zentrum rotiert.",
        desc_en="Old, metal-poor Thick Disk stream (named after Red Giant Arcturus) lagging strongly behind Galactic rotation.",
    ),
    KnownMovingGroupDef(
        group_id="halo",
        name_de="Galaktischer Halo & Schnellläufer (>180 km/s)",
        name_en="Galactic Halo & High-Velocity Stars (>180 km/s)",
        uvw_kms=None,
        radius_kms=0.0,
        color_rgb=(1.00, 0.30, 0.52),
        desc_de="Uralte, sehr schnelle Sterne der Dicken Scheibe und des Halos (|v_LSR| > 180 km/s), die auf stark geneigten, exzentrischen Bahnen durch unsere Umgebung schießen.",
        desc_en="Ancient, fast-moving Thick Disk and Halo stars (|v_LSR| > 180 km/s) plunging through the solar neighborhood on highly eccentric, inclined orbits.",
        min_speed_kms=GALACTIC_HALO_KMS,
        max_speed_kms=600.0,
    ),
)


# =============================================================================
# 1. Star-to-Star Close Encounter Finder
# =============================================================================
@dataclass
class EncounterEvent:
    """Single close passage between two stars in the catalog."""

    idx_a: int
    idx_b: int
    star_id_a: str
    star_id_b: str
    name_a: str
    name_b: str
    min_dist_ly: float
    year_min: float
    rel_speed_kms: float
    dist_now_ly: float
    sun_dist_mid_ly: float
    is_wide_binary: bool
    has_exoplanet: bool
    rv_warning: bool
    min_dist_err_ly: float = 0.0
    year_min_err_yr: float = 0.0
    dist_p05_ly: float = 0.0
    dist_p95_ly: float = 0.0
    errors_measured: bool = False
    dist_p50_ly: float = 0.0


def _sample_star_6d_gal_mc(
    star: StarRecord,
    rng: np.random.Generator,
    n_samples: int,
) -> Tuple[np.ndarray, np.ndarray, bool]:
    """Generate (N, 3) pos0_gal [ly] and (N, 3) vel_gal [km/s] Monte-Carlo realizations.

    Sampled: parallax, both proper motions (with the Gaia correlations, if known) and RV. The position on
    the sky is practically free of errors. The zero point of the Gaia parallaxes and the RV corrections
    of Katz et al. (2023) / Blomme et al. (2023) are not applied (small within a few hundred light years).
    """
    if star.star_id == "sun" or star.parallax_mas <= 1e-6:
        p0 = np.broadcast_to(np.array(star.pos0_gal_ly, dtype=np.float64), (n_samples, 3)).copy()
        v0 = np.broadcast_to(np.array(star.vel_gal_kms, dtype=np.float64), (n_samples, 3)).copy()
        return p0, v0, True

    # Use real measured Gaia DR3 / Hipparcos errors when present; fall back to conservative estimates
    e_plx = star.parallax_err_mas
    e_pmra = star.pmra_err_mas_yr
    e_pmdec = star.pmdec_err_mas_yr
    e_rv = star.rv_err_km_s

    measured = (
        e_plx is not None and e_plx > 0.0
        and e_pmra is not None and e_pmra > 0.0
        and e_pmdec is not None and e_pmdec > 0.0
        and (not star.has_rv or (e_rv is not None and e_rv > 0.0))
    )

    sig_plx = float(e_plx) if (e_plx is not None and e_plx > 0.0) else max(0.05, 0.015 * star.parallax_mas)
    sig_pmra = float(e_pmra) if (e_pmra is not None and e_pmra > 0.0) else 0.50
    sig_pmdec = float(e_pmdec) if (e_pmdec is not None and e_pmdec > 0.0) else 0.50
    sig_rv = float(e_rv) if (e_rv is not None and e_rv > 0.0) else (2.0 if star.has_rv else 0.0)

    z = rng.standard_normal((3, n_samples))
    if star.astro_corr and e_plx and e_pmra and e_pmdec:
        c12, c13, c23 = star.astro_corr
        corr = np.array([[1.0, c12, c13], [c12, 1.0, c23], [c13, c23, 1.0]], dtype=np.float64)
        try:
            z = np.linalg.cholesky(corr) @ z
        except np.linalg.LinAlgError:
            pass
    plx_s = np.maximum(0.15, star.parallax_mas + sig_plx * z[0])
    pmra_s = star.pmra_mas_yr + sig_pmra * z[1]
    pmdec_s = star.pmdec_mas_yr + sig_pmdec * z[2]
    rv_s = rng.normal(star.rv_km_s if star.has_rv else 0.0, sig_rv, size=n_samples) if star.has_rv else np.zeros(n_samples)

    ra = star.ra_deg * DEG2RAD
    dec = star.dec_deg * DEG2RAD
    cos_a, sin_a = math.cos(ra), math.sin(ra)
    cos_d, sin_d = math.cos(dec), math.sin(dec)
    r_hat = np.array([cos_d * cos_a, cos_d * sin_a, sin_d], dtype=np.float64)
    p_hat = np.array([-sin_a, cos_a, 0.0], dtype=np.float64)
    q_hat = np.array([-sin_d * cos_a, -sin_d * sin_a, cos_d], dtype=np.float64)

    dist_ly = (1000.0 / plx_s) * PC_TO_LY
    v_ra = PM_K * pmra_s / plx_s
    v_dec = PM_K * pmdec_s / plx_s

    pos_icrs = dist_ly[:, None] * r_hat[None, :]
    vel_icrs = v_ra[:, None] * p_hat[None, :] + v_dec[:, None] * q_hat[None, :] + rv_s[:, None] * r_hat[None, :]

    pos_gal = pos_icrs @ ICRS_TO_GALACTIC.T
    vel_gal = vel_icrs @ ICRS_TO_GALACTIC.T

    dt_ref = 2000.0 - float(star.ref_epoch)
    if abs(dt_ref) > 1e-6:
        pos_gal = pos_gal + vel_gal * (KM_S_TO_LY_YR * dt_ref)

    return pos_gal, vel_gal, measured


MC_SAMPLES = 2000


@dataclass
class EncounterMC:
    """Monte-Carlo summary of one encounter."""

    sigma_d_ly: float = 0.0
    sigma_t_yr: float = 0.0
    d_p05_ly: float = 0.0
    d_p50_ly: float = 0.0
    d_p95_ly: float = 0.0
    errors_measured: bool = False


def encounter_seed(star_id_a: str, star_id_b: str) -> int:
    """Reproducible random seed (Python's hash() changes with every program start)."""
    return zlib.crc32(f"{star_id_a}|{star_id_b}".encode("utf-8"))


def compute_encounter_uncertainty_mc(star_a: StarRecord, star_b: StarRecord, **kwargs) -> Tuple[float, float, float, float, bool]:
    """(sigma_d_ly, sigma_t_yr, d_p05_ly, d_p95_ly, errors_measured), see simulate_encounter()."""
    r = simulate_encounter(star_a, star_b, **kwargs)
    return r.sigma_d_ly, r.sigma_t_yr, r.d_p05_ly, r.d_p95_ly, r.errors_measured


def simulate_encounter(
    star_a: StarRecord,
    star_b: StarRecord,
    *,
    n_samples: int = MC_SAMPLES,
    seed: Optional[int] = None,
    kinematics_mode: str = "linear",
    t_nominal_yr: Optional[float] = None,
) -> EncounterMC:
    """Monte-Carlo uncertainty of a close encounter (d_min, t_min).

    Uses the Gaia DR3 (parallax, pmRA, pmDec, RV) 1-sigma errors and the correlations of the first
    three when available, otherwise conservative estimates.
    Every realization is evaluated in the selected dynamical model. In epicyclic mode the minimum is
    searched around `t_nominal_yr` (years since J2000.0; default: median of the linear solution).
    """
    rng = np.random.default_rng(encounter_seed(star_a.star_id, star_b.star_id) if seed is None else seed)
    pa, va, ma = _sample_star_6d_gal_mc(star_a, rng, n_samples)
    pb, vb, mb = _sample_star_6d_gal_mc(star_b, rng, n_samples)

    dp = pb - pa
    dv = (vb - va) * KM_S_TO_LY_YR
    v2 = np.sum(dv * dv, axis=1)
    valid = v2 > 1e-22
    if not np.any(valid):
        return EncounterMC(errors_measured=ma and mb)

    dt = np.zeros(n_samples, dtype=np.float64)
    dt[valid] = -np.sum(dp[valid] * dv[valid], axis=1) / v2[valid]
    d_min = np.linalg.norm(dp + dv * dt[:, None], axis=1)
    if kinematics_mode == "epicyclic":
        t16, t50, t84 = np.percentile(dt[valid], [16.0, 50.0, 84.0])
        t_c = float(t50) if t_nominal_yr is None else float(t_nominal_yr)
        half = max(20000.0, 0.10 * abs(t_c), abs(t_c - float(t50)) + 4.0 * float(t84 - t16))
        half = min(half, 1.0e7)
        dt, d_min, _ = minimize_separation_epicyclic(dp, dv, t_c - half, t_c + half)
    yr_min = 2000.0 + dt

    d16, d84, d05, d50, d95 = np.percentile(d_min[valid], [16.0, 84.0, 5.0, 50.0, 95.0])
    t16, t84 = np.percentile(yr_min[valid], [16.0, 84.0])
    sig_d = float(0.5 * (d84 - d16))
    sig_t = float(0.5 * (t84 - t16))
    return EncounterMC(sig_d, sig_t, float(d05), float(d50), float(d95), ma and mb)


def simulate_sun_approach(star: StarRecord, sun_record: StarRecord, **kwargs) -> EncounterMC:
    """Monte-Carlo uncertainty of the closest approach to the Sun."""
    return simulate_encounter(sun_record, star, **kwargs)


def compute_sun_approach_uncertainty(
    star: StarRecord,
    sun_record: StarRecord,
    **kwargs,
) -> Tuple[float, float, float, float, bool]:
    """(sigma_d_ly, sigma_t_yr, d_p05, d_p95, measured) vs. Sun."""
    return compute_encounter_uncertainty_mc(sun_record, star, **kwargs)


def compute_sun_approach(star: StarRecord, kinematics_mode: str = "linear") -> Tuple[float, float]:
    """Return (year, distance [ly]) of the closest approach to the Sun in the selected model.

    Epicyclic mode searches +/-5 Myr (the program's time range), widened for approaches that the
    linear solution puts later, up to +/-20 Myr. Beyond that the linear value is returned.
    """
    t_lin = float(star.closest_year) - 2000.0
    if kinematics_mode != "epicyclic" or star.star_id == "sun" or abs(t_lin) > 2.0e7:
        return float(star.closest_year), float(star.closest_dist_ly)
    half = max(5.0e6, 1.3 * abs(t_lin))
    dp = np.array(star.pos0_gal_ly, dtype=np.float64)[None, :]
    dv = np.array(star.vel_gal_kms, dtype=np.float64)[None, :] * KM_S_TO_LY_YR
    t, d, _ = minimize_separation_epicyclic(dp, dv, -half, half, grid=129)
    return 2000.0 + float(t[0]), float(d[0])


@dataclass
class EncounterSearchResult:
    events: List[EncounterEvent]
    total_found: int
    stars_scanned: int
    pairs_evaluated: int
    elapsed_sec: float


def _epicyclic_screen(
    dp: np.ndarray,
    dv: np.ndarray,
    t_c: np.ndarray,
    t_lo: float,
    t_hi: float,
    max_approach_ly: float,
) -> np.ndarray:
    """Indices of pairs that may come within max_approach_ly in the potential (cheap, conservative).

    Pairs faster than 10 km/s have one sharp minimum near the linear epoch: Newton steps on the
    locally straight path find it. Slow or unconverged pairs always pass on to the full minimizer.
    """
    keep = np.ones(dp.shape[0], dtype=bool)
    idx = np.flatnonzero(np.einsum("ij,ij->i", dv, dv) >= (10.0 * KM_S_TO_LY_YR) ** 2)
    if idx.size == 0:
        return np.flatnonzero(keep)
    p, v, t = dp[idx], dv[idx], t_c[idx].copy()
    h = 50.0
    for it in range(3):
        r = propagate_separation_epicyclic(p, v, t)
        w = (propagate_separation_epicyclic(p, v, t + h) - propagate_separation_epicyclic(p, v, t - h)) / (2.0 * h)
        w2 = np.einsum("ij,ij->i", w, w)
        step = -np.einsum("ij,ij->i", r, w) / np.maximum(w2, 1e-22)
        t_new = np.clip(t + step, t_lo, t_hi)
        moved = np.abs(t_new - t)
        if it == 2:
            d = np.linalg.norm(r + w * (t_new - t)[:, None], axis=1)
            keep[idx] = (d <= max_approach_ly + 0.5) | (moved > 5000.0)
        t = t_new
    return np.flatnonzero(keep)


def _all_pair_candidates(
    pos0: np.ndarray,
    vel_ly_yr: np.ndarray,
    t_start: float,
    t_end: float,
    max_approach_ly: float,
    progress_cb: Optional[Callable[[str], None]] = None,
    kinematics_mode: str = "linear",
    limit_fn: Optional[Callable] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return every pair (i, j) that comes within max_approach_ly during [t_start, t_end].

    Complete block-wise evaluation of all n (n - 1) / 2 pairs, without any cap. The linear minimum
    follows from scalar products (matrix multiplication), so about 1e9 pairs take some ten seconds.
    Epicyclic mode keeps the pairs inside limit_fn() and confirms them in the potential.
    """
    n = pos0.shape[0]
    if n < 2:
        return np.zeros(0, dtype=np.int32), np.zeros(0, dtype=np.int32)
    pos0 = np.asarray(pos0, dtype=np.float64)
    vel = np.asarray(vel_ly_yr, dtype=np.float64)
    pp = np.einsum("ij,ij->i", pos0, pos0)
    vv = np.einsum("ij,ij->i", vel, vel)
    pv = np.einsum("ij,ij->i", pos0, vel)
    epicyclic = kinematics_mode == "epicyclic"
    block = int(max(8, min(256, 1_500_000 // n)))
    tol = 1e-3  # [ly] rounding reserve; the caller recomputes every candidate exactly

    def work(i0: int) -> Tuple[np.ndarray, np.ndarray]:
        i1 = min(n, i0 + block)
        p, v = pos0[i0:i1], vel[i0:i1]
        q, u = pos0[i0:], vel[i0:]
        dp2 = np.maximum(pp[i0:i1, None] + pp[None, i0:] - 2.0 * (p @ q.T), 0.0)
        dv2 = np.maximum(vv[i0:i1, None] + vv[None, i0:] - 2.0 * (v @ u.T), 0.0)
        dot = pv[i0:i1, None] + pv[None, i0:] - p @ u.T - v @ q.T
        with np.errstate(divide="ignore", invalid="ignore"):
            t_c = np.where(dv2 > 1e-22, -dot / dv2, 0.0)
        np.clip(t_c, t_start, t_end, out=t_c)
        dm2 = dp2 + t_c * (2.0 * dot + t_c * dv2)
        if epicyclic and limit_fn is not None:
            lim = limit_fn(np.sqrt(dp2), dv2, t_c) + tol
        else:
            lim = max_approach_ly + tol
        hit = dm2 <= lim * lim
        rr, cc = np.nonzero(hit)
        sel = cc > rr
        rr, cc = rr[sel], cc[sel]
        ia, ib = i0 + rr, i0 + cc
        if epicyclic and ia.size:
            out_a, out_b = [], []
            for k0 in range(0, ia.size, 50000):
                a, b = ia[k0:k0 + 50000], ib[k0:k0 + 50000]
                dp, dv = pos0[b] - pos0[a], vel[b] - vel[a]
                k = _epicyclic_screen(
                    dp, dv, t_c[rr[k0:k0 + 50000], cc[k0:k0 + 50000]], t_start, t_end, max_approach_ly
                )
                if k.size:
                    _, d_e, _ = minimize_separation_epicyclic(dp[k], dv[k], t_start, t_end)
                    k = k[d_e <= max_approach_ly]
                    out_a.append(a[k])
                    out_b.append(b[k])
            ia = np.concatenate(out_a) if out_a else np.zeros(0, dtype=np.int64)
            ib = np.concatenate(out_b) if out_b else np.zeros(0, dtype=np.int64)
        return ia.astype(np.int32), ib.astype(np.int32)

    starts = list(range(0, n, block))
    total = n * (n - 1) // 2
    done = 0
    parts: List[Tuple[np.ndarray, np.ndarray]] = []
    workers = max(1, min(6, (os.cpu_count() or 2) - 1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for k, part in enumerate(pool.map(work, starts)):
            parts.append(part)
            m = n - starts[k]
            done += sum(m - 1 - x for x in range(min(block, m)))
            if progress_cb and (k % max(1, len(starts) // 50) == 0):
                progress_cb(f"Evaluating star pairs: {100.0 * done / total:.0f} % of {total:,}...")
    return np.concatenate([a for a, _ in parts]), np.concatenate([b for _, b in parts])


def find_close_encounters(
    catalog: LocalSpaceCatalog,
    *,
    mode: str = "all_pairs",          # "all_pairs" or "target"
    target_star_id: str = "sun",
    min_dist_ly: float = 0.0,
    max_dist_ly: float = 50.0,
    start_year: float = -100000.0,
    end_year: float = 100000.0,
    max_approach_ly: float = 0.50,
    category: str = "flyby",          # "flyby", "binary", "all"
    min_rel_speed_kms: float = 5.0,
    max_rel_speed_kms: float = 200.0,
    only_exoplanet_involved: bool = False,
    kinematics_mode: str = "linear",
    max_results: int = 400,
    lang: str = "de",
    progress_cb: Optional[Callable[[str], None]] = None,
) -> EncounterSearchResult:
    """Search for close stellar passages either for one target star or across all star pairs in a volume."""
    t0_wall = time.perf_counter()
    y_lo = float(min(start_year, end_year))
    y_hi = float(max(start_year, end_year))
    t_lo = y_lo - 2000.0
    t_hi = y_hi - 2000.0

    # Pool: stars with measured 3D-RV AND non-zero proper motion (plus Sun at index 0)
    has_rv = catalog.has_rv_mask.copy()
    has_pm = np.array(
        [(abs(s.pmra_mas_yr) > 1e-5 or abs(s.pmdec_mas_yr) > 1e-5) for s in catalog.stars],
        dtype=bool,
    )
    has_rv &= has_pm
    sun_idx = catalog.star_index_map.get("sun", -1)
    if sun_idx >= 0:
        has_rv[sun_idx] = True

    epicyclic = kinematics_mode == "epicyclic"
    t_abs_max = max(abs(t_lo), abs(t_hi))

    def _preselect_limit(d_now_arr, dv2_arr, t_c_arr):
        """Linear-distance limit that still keeps every pair approaching within max_approach_ly.

        In the potential a separation deviates from the straight line by at most about
        (nu t)^2 / 2 * d_now. Slow pairs (< 10 km/s) have no well-defined linear epoch, so the
        whole window is used for them.
        """
        if not epicyclic:
            return float(max_approach_ly)
        slow = dv2_arr < (10.0 * KM_S_TO_LY_YR) ** 2
        t_eff = np.where(slow, t_abs_max, np.abs(t_c_arr))
        return float(max_approach_ly) + 0.5 * (NU_Z_RAD_YR * t_eff) ** 2 * d_now_arr

    d0 = catalog.dist0_ly
    pool_mask = has_rv & (d0 >= float(min_dist_ly) - 0.01) & (d0 <= float(max_dist_ly) + 0.01)

    if mode == "target":
        t_idx = catalog.star_index_map.get(target_star_id, -1)
        if t_idx < 0:
            return EncounterSearchResult([], 0, 0, 0, time.perf_counter() - t0_wall)
        # Compare target against all stars in pool (excluding self)
        other_mask = pool_mask.copy()
        other_mask[t_idx] = False
        others = np.flatnonzero(other_mask).astype(np.int32)
        if others.size == 0:
            return EncounterSearchResult([], 0, 1, 0, time.perf_counter() - t0_wall)

        p_t = catalog.pos0_gal[t_idx]
        v_t = catalog.vel_gal[t_idx] * KM_S_TO_LY_YR
        v_t_kms = catalog.vel_gal[t_idx]

        dp = catalog.pos0_gal[others] - p_t[None, :]
        dv = catalog.vel_gal[others] * KM_S_TO_LY_YR - v_t[None, :]
        dv_kms = np.linalg.norm(catalog.vel_gal[others] - v_t_kms[None, :], axis=1)
        d_now = np.linalg.norm(dp, axis=1)

        dv2 = np.sum(dv * dv, axis=1)
        dot = np.sum(dp * dv, axis=1)
        t_min = np.where(dv2 > 1e-22, -dot / np.where(dv2 > 1e-22, dv2, 1.0), 0.0)
        t_clamped = np.clip(t_min, t_lo, t_hi)
        d_min = np.linalg.norm(dp + dv * t_clamped[:, None], axis=1)

        pair_a_global = np.full(others.size, t_idx, dtype=np.int32)
        pair_b_global = others
        stars_scanned = int(others.size + 1)
        pairs_eval = int(others.size)
    else:
        pool = np.flatnonzero(pool_mask).astype(np.int32)
        n = int(pool.size)
        if n < 2:
            return EncounterSearchResult([], 0, n, 0, time.perf_counter() - t0_wall)

        pos0 = catalog.pos0_gal[pool]
        vel_kms = catalog.vel_gal[pool]
        vel_ly_yr = vel_kms * KM_S_TO_LY_YR
        stars_scanned = n

        if progress_cb:
            progress_cb(f"Evaluating {n * (n - 1) // 2:,} star pairs...")
        ia_loc, ib_loc = _all_pair_candidates(
            pos0, vel_ly_yr, t_lo, t_hi, float(max_approach_ly),
            progress_cb=progress_cb, kinematics_mode=kinematics_mode, limit_fn=_preselect_limit,
        )
        pairs_eval = n * (n - 1) // 2

        if ia_loc.size == 0:
            return EncounterSearchResult([], 0, stars_scanned, pairs_eval, time.perf_counter() - t0_wall)

        dp = pos0[ib_loc] - pos0[ia_loc]
        dv = vel_ly_yr[ib_loc] - vel_ly_yr[ia_loc]
        dv_kms = np.linalg.norm(vel_kms[ib_loc] - vel_kms[ia_loc], axis=1)
        d_now = np.linalg.norm(dp, axis=1)
        dv2 = np.sum(dv * dv, axis=1)
        dot = np.sum(dp * dv, axis=1)
        t_min = np.where(dv2 > 1e-22, -dot / np.where(dv2 > 1e-22, dv2, 1.0), 0.0)
        t_clamped = np.clip(t_min, t_lo, t_hi)
        d_min = np.linalg.norm(dp + dv * t_clamped[:, None], axis=1)

        pair_a_global = pool[ia_loc]
        pair_b_global = pool[ib_loc]

    # Galactic potential: replace the linear solution by the exact minimum for every candidate pair,
    # before any filter or ranking is applied. Pairs that fail the preselection stay above the limit.
    if epicyclic and d_min.size > 0:
        if progress_cb:
            progress_cb("Refining encounters in the Galactic potential...")
        lim = _preselect_limit(d_now, dv2, t_clamped)
        cand = np.flatnonzero(d_min <= lim)
        d_min = np.full(d_min.shape, np.inf, dtype=np.float64)
        if cand.size > 0:
            t_e, d_e, v_e = minimize_separation_epicyclic(dp[cand], dv[cand], t_lo, t_hi)
            d_min[cand] = d_e
            t_clamped[cand] = t_e
            dv_kms[cand] = v_e
            # Minima on the window edge are not passages inside the window (same rule as linear mode)
            edge = (t_e <= t_lo + 1.0) | (t_e >= t_hi - 1.0)
            t_min[cand] = np.where(edge, np.inf, t_e)

    # Apply encounter filters
    mask = d_min <= float(max_approach_ly)
    is_bin = (dv_kms <= 5.0) & (d_now <= max(2.5, max_approach_ly * 2.0))

    if category == "flyby":
        # True hyperbolic flybys: independent stars (today separated by >= 0.5 ly)
        # approaching closely inside [t_lo, t_hi] with relative speed in range
        mask &= (dv_kms >= float(min_rel_speed_kms)) & (dv_kms <= float(max_rel_speed_kms))
        mask &= (t_min >= t_lo) & (t_min <= t_hi)
        mask &= (d_now >= max(0.50, float(max_approach_ly) * 1.15))
    elif category == "binary":
        mask &= (dv_kms <= 5.0)
    else:
        mask &= (dv_kms <= float(max_rel_speed_kms))

    if only_exoplanet_involved:
        mask &= (catalog.has_exo_mask[pair_a_global] | catalog.has_exo_mask[pair_b_global])

    hits = np.flatnonzero(mask)
    total_found = int(hits.size)
    if total_found == 0:
        return EncounterSearchResult([], 0, stars_scanned, pairs_eval, time.perf_counter() - t0_wall)

    # Sort by minimum distance ascending
    order = hits[np.argsort(d_min[hits])[: int(max_results)]]

    events: List[EncounterEvent] = []
    for k in order:
        ia = int(pair_a_global[k])
        ib = int(pair_b_global[k])
        sa = catalog.stars[ia]
        sb = catalog.stars[ib]
        # Skip duplicate cross-catalog entries referring to the exact same star (e.g. Gl 357 vs GJ 357)
        if _norm_star_name(sa.name) == _norm_star_name(sb.name):
            continue
        if sa.hip_id > 0 and sa.hip_id == sb.hip_id:
            continue
        yr_m = 2000.0 + float(t_clamped[k])
        dm = float(d_min[k])

        # Midpoint distance from Sun at encounter epoch
        pair_idx = np.array([ia, ib], dtype=np.int32)
        pa_t, pb_t = propagate_positions_gal(
            catalog.pos0_gal[pair_idx], catalog.vel_gal[pair_idx], yr_m - 2000.0, mode=kinematics_mode
        )
        sun_mid = float(np.linalg.norm(0.5 * (pa_t + pb_t)))

        rv_warn = bool(rv_warning_reason(sa) or rv_warning_reason(sb))
        mc = simulate_encounter(sa, sb, kinematics_mode=kinematics_mode, t_nominal_yr=yr_m - 2000.0)
        events.append(
            EncounterEvent(
                idx_a=ia,
                idx_b=ib,
                star_id_a=sa.star_id,
                star_id_b=sb.star_id,
                name_a=sa.display_name(lang),
                name_b=sb.display_name(lang),
                min_dist_ly=dm,
                year_min=yr_m,
                rel_speed_kms=float(dv_kms[k]),
                dist_now_ly=float(d_now[k]),
                sun_dist_mid_ly=sun_mid,
                is_wide_binary=bool(is_bin[k]),
                has_exoplanet=bool(sa.exoplanets or sb.exoplanets),
                rv_warning=rv_warn,
                min_dist_err_ly=mc.sigma_d_ly,
                year_min_err_yr=mc.sigma_t_yr,
                dist_p05_ly=mc.d_p05_ly,
                dist_p50_ly=mc.d_p50_ly,
                dist_p95_ly=mc.d_p95_ly,
                errors_measured=mc.errors_measured,
            )
        )

    events.sort(key=lambda e: e.min_dist_ly)
    return EncounterSearchResult(
        events=events,
        total_found=total_found,
        stars_scanned=stars_scanned,
        pairs_evaluated=pairs_eval,
        elapsed_sec=time.perf_counter() - t0_wall,
    )


# =============================================================================
# 2. Stellar Stream & Moving Group Analyzer (+ Pure NumPy 3D Velocity DBSCAN)
# =============================================================================
@dataclass
class SpectralBreakdownRow:
    spectral_class: str
    stream_count: int
    stream_pct: float
    field_pct: float
    enrichment: float  # stream_pct / field_pct


@dataclass
class StellarStreamGroup:
    group_id: str
    name_de: str
    name_en: str
    desc_de: str
    desc_en: str
    color_rgb: Tuple[float, float, float]
    member_indices: np.ndarray        # global indices into catalog.stars
    mean_uvw_kms: Tuple[float, float, float]
    sigma_uvw_kms: Tuple[float, float, float]
    sigma_3d_kms: float
    mean_dist_ly: float
    exo_host_count: int
    spectral_rows: List[SpectralBreakdownRow] = field(default_factory=list)
    top_enrichment_text: str = ""

    def display_name(self, lang: str = "de") -> str:
        return self.name_de if lang == "de" else self.name_en

    def description(self, lang: str = "de") -> str:
        return self.desc_de if lang == "de" else self.desc_en


@dataclass
class AvrRow:
    """Age-Velocity-Dispersion Relation row for one spectral class."""

    spectral_class: str
    count: int
    sigma_u: float
    sigma_v: float
    sigma_w: float
    sigma_3d: float


@dataclass
class StreamAnalysisResult:
    mode: str                         # "known" or "dbscan"
    groups: List[StellarStreamGroup]
    total_rv_stars: int
    grouped_unique_count: int
    grouped_pct: float
    field_pct: float
    avr_rows: List[AvrRow]
    elapsed_sec: float


def _compute_spectral_breakdown(
    member_sp_idx: np.ndarray,
    field_sp_counts: np.ndarray,
    field_total: int,
) -> Tuple[List[SpectralBreakdownRow], str]:
    n_m = max(1, int(member_sp_idx.size))
    n_f = max(1, int(field_total))
    rows: List[SpectralBreakdownRow] = []
    best_row: Optional[SpectralBreakdownRow] = None

    for ci, ch in enumerate(SPECTRAL_CLASSES):
        mc = int(np.sum(member_sp_idx == ci))
        fc = int(field_sp_counts[ci])
        if mc == 0 and fc == 0:
            continue
        sp_pct = 100.0 * mc / n_m
        fp_pct = 100.0 * fc / n_f
        enrich = (sp_pct / fp_pct) if fp_pct > 1e-6 else 0.0
        row = SpectralBreakdownRow(
            spectral_class=ch,
            stream_count=mc,
            stream_pct=sp_pct,
            field_pct=fp_pct,
            enrichment=enrich,
        )
        rows.append(row)
        # Highlight most statistically meaningful enrichment (at least 3 stars & >= 1.3x)
        if mc >= 3 and enrich >= 1.3:
            if best_row is None or enrich > best_row.enrichment:
                best_row = row

    rows.sort(key=lambda r: (-r.stream_count, -r.enrichment))
    top_txt = f"{best_row.spectral_class} ({best_row.enrichment:.1f}×)" if best_row is not None else "—"
    return rows, top_txt


def _compute_avr_table(vel: np.ndarray, sp_idx: np.ndarray) -> List[AvrRow]:
    """Compute 3D velocity dispersion per spectral class (Age-Velocity-Dispersion Relation)."""
    spd = np.linalg.norm(vel, axis=1)
    clean = spd < 250.0  # exclude extreme measurement outliers
    rows: List[AvrRow] = []
    for ci, ch in enumerate(SPECTRAL_CLASSES):
        m = clean & (sp_idx == ci)
        cnt = int(m.sum())
        if cnt < 10:
            continue
        v_sub = vel[m]
        sig = np.std(v_sub, axis=0)
        s3d = float(math.sqrt(float(np.sum(sig * sig))))
        rows.append(
            AvrRow(
                spectral_class=ch,
                count=cnt,
                sigma_u=float(sig[0]),
                sigma_v=float(sig[1]),
                sigma_w=float(sig[2]),
                sigma_3d=s3d,
            )
        )
    return rows


def _build_stream_group(
    catalog: LocalSpaceCatalog,
    member_global: np.ndarray,
    field_sp_counts: np.ndarray,
    field_total: int,
    *,
    group_id: str,
    name_de: str,
    name_en: str,
    desc_de: str,
    desc_en: str,
    color_rgb: Tuple[float, float, float],
) -> StellarStreamGroup:
    vel_m = catalog.vel_gal[member_global]
    mean_v = np.mean(vel_m, axis=0) if vel_m.size > 0 else np.zeros(3)
    sig_v = np.std(vel_m, axis=0) if vel_m.size > 0 else np.zeros(3)
    s3d = float(math.sqrt(float(np.sum(sig_v * sig_v))))
    mean_d = float(np.mean(catalog.dist0_ly[member_global])) if member_global.size > 0 else 0.0
    exo_n = int(np.sum(catalog.has_exo_mask[member_global]))
    sp_rows, top_txt = _compute_spectral_breakdown(
        catalog.spectral_idx[member_global], field_sp_counts, field_total
    )
    return StellarStreamGroup(
        group_id=group_id,
        name_de=name_de,
        name_en=name_en,
        desc_de=desc_de,
        desc_en=desc_en,
        color_rgb=color_rgb,
        member_indices=member_global.astype(np.int32),
        mean_uvw_kms=(float(mean_v[0]), float(mean_v[1]), float(mean_v[2])),
        sigma_uvw_kms=(float(sig_v[0]), float(sig_v[1]), float(sig_v[2])),
        sigma_3d_kms=s3d,
        mean_dist_ly=mean_d,
        exo_host_count=exo_n,
        spectral_rows=sp_rows,
        top_enrichment_text=top_txt,
    )


def _dbscan_3d_velocity(
    vel: np.ndarray,
    eps_kms: float = 4.0,
    min_samples: int = 18,
) -> np.ndarray:
    """Fast pure-NumPy 3D spatial-grid DBSCAN in (U, V, W) velocity space.

    Returns integer cluster labels (-1 = unclustered field star, 0..K-1 = detected streams).
    """
    n = vel.shape[0]
    labels = np.full(n, -1, dtype=np.int32)
    if n < min_samples or eps_kms <= 0.0:
        return labels

    inv_e = 1.0 / float(eps_kms)
    eps2 = float(eps_kms) ** 2
    ci = np.floor(vel * inv_e).astype(np.int64)

    # Map voxel (cx, cy, cz) -> list/array of point indices
    cells: Dict[Tuple[int, int, int], List[int]] = {}
    for idx in range(n):
        key = (int(ci[idx, 0]), int(ci[idx, 1]), int(ci[idx, 2]))
        lst = cells.get(key)
        if lst is None:
            cells[key] = [idx]
        else:
            lst.append(idx)

    cell_arrays: Dict[Tuple[int, int, int], np.ndarray] = {
        k: np.asarray(v, dtype=np.int32) for k, v in cells.items()
    }

    offsets = [(ox, oy, oz) for ox in (-1, 0, 1) for oy in (-1, 0, 1) for oz in (-1, 0, 1)]

    def region_query(pt_idx: int) -> np.ndarray:
        cx, cy, cz = int(ci[pt_idx, 0]), int(ci[pt_idx, 1]), int(ci[pt_idx, 2])
        cands = []
        for ox, oy, oz in offsets:
            arr = cell_arrays.get((cx + ox, cy + oy, cz + oz))
            if arr is not None:
                cands.append(arr)
        if not cands:
            return np.zeros(0, dtype=np.int32)
        cand = np.concatenate(cands)
        diff = vel[cand] - vel[pt_idx]
        d2 = np.sum(diff * diff, axis=1)
        return cand[d2 <= eps2]

    # Pre-filter core candidates quickly by counting total points in 27-neighborhood
    visited = np.zeros(n, dtype=bool)
    cluster_id = 0

    for i in range(n):
        if visited[i]:
            continue
        cx, cy, cz = int(ci[i, 0]), int(ci[i, 1]), int(ci[i, 2])
        approx_cnt = 0
        for ox, oy, oz in offsets:
            arr = cell_arrays.get((cx + ox, cy + oy, cz + oz))
            if arr is not None:
                approx_cnt += arr.size
        if approx_cnt < min_samples:
            visited[i] = True
            continue

        visited[i] = True
        neighbors = region_query(i)
        if neighbors.size < min_samples:
            continue

        labels[i] = cluster_id
        queue = list(neighbors)
        in_queue = set(int(x) for x in queue)
        q_pos = 0
        while q_pos < len(queue):
            q = int(queue[q_pos])
            q_pos += 1
            if not visited[q]:
                visited[q] = True
                nb_q = region_query(q)
                if nb_q.size >= min_samples:
                    for nb_i in nb_q:
                        ni = int(nb_i)
                        if ni not in in_queue:
                            in_queue.add(ni)
                            queue.append(ni)
            if labels[q] == -1:
                labels[q] = cluster_id
        cluster_id += 1

    return labels


def _match_known_group_name(mean_uvw: Tuple[float, float, float]) -> Optional[KnownMovingGroupDef]:
    mv = np.asarray(mean_uvw, dtype=np.float64)
    best: Optional[KnownMovingGroupDef] = None
    best_d = 999.0
    for g in KNOWN_MOVING_GROUPS:
        if g.uvw_kms is None:
            continue
        d = float(np.linalg.norm(mv - np.asarray(g.uvw_kms, dtype=np.float64)))
        if d <= max(8.0, g.radius_kms * 1.25) and d < best_d:
            best_d = d
            best = g
    return best


def analyze_stellar_streams(
    catalog: LocalSpaceCatalog,
    *,
    mode: str = "known",             # "known" or "dbscan"
    min_dist_ly: float = 0.0,
    max_dist_ly: float = 150.0,
    eps_kms: float = 2.5,
    min_samples: int = 25,
    max_speed_kms: float = 350.0,
) -> StreamAnalysisResult:
    """Identify moving groups / stellar streams and compute spectral-class enrichment & AVR."""
    t0 = time.perf_counter()

    d0 = catalog.dist0_ly
    spd = np.linalg.norm(catalog.vel_gal, axis=1)
    rv_mask = (
        catalog.has_rv_mask
        & (d0 > 0.01)
        & (d0 >= float(min_dist_ly) - 0.01)
        & (d0 <= float(max_dist_ly) + 0.01)
        & (spd < float(max_speed_kms))
    )
    rv_global = np.flatnonzero(rv_mask).astype(np.int32)
    total_rv = int(rv_global.size)

    if total_rv == 0:
        return StreamAnalysisResult(mode, [], 0, 0, 0.0, 100.0, [], time.perf_counter() - t0)

    vel = catalog.vel_gal[rv_global]
    sp_idx = catalog.spectral_idx[rv_global]
    field_sp_counts = np.bincount(
        np.clip(sp_idx, 0, len(SPECTRAL_CLASSES) - 1),
        minlength=len(SPECTRAL_CLASSES),
    )
    avr_rows = _compute_avr_table(vel, sp_idx)

    groups: List[StellarStreamGroup] = []
    grouped_mask = np.zeros(total_rv, dtype=bool)

    if mode == "known":
        v_spd = compute_lsr_velocities(vel)[3]
        for gdef in KNOWN_MOVING_GROUPS:
            if gdef.uvw_kms is None:
                m = (v_spd >= gdef.min_speed_kms) & (v_spd < gdef.max_speed_kms)
            else:
                c = np.asarray(gdef.uvw_kms, dtype=np.float64)
                m = np.linalg.norm(vel - c[None, :], axis=1) <= gdef.radius_kms
            if int(m.sum()) < 2:
                continue
            grouped_mask |= m
            groups.append(
                _build_stream_group(
                    catalog,
                    rv_global[m],
                    field_sp_counts,
                    total_rv,
                    group_id=gdef.group_id,
                    name_de=gdef.name_de,
                    name_en=gdef.name_en,
                    desc_de=gdef.desc_de,
                    desc_en=gdef.desc_en,
                    color_rgb=gdef.color_rgb,
                )
            )
    else:
        # Automatic 3D (U, V, W) DBSCAN velocity-space clustering
        # Clustering of all selected stars (|v| <= max_speed_kms, default 350 km/s)
        labels = _dbscan_3d_velocity(vel, eps_kms=float(eps_kms), min_samples=int(min_samples))
        uniq = [int(c) for c in np.unique(labels) if c >= 0]
        # Sort clusters largest-first
        uniq.sort(key=lambda c: -int(np.sum(labels == c)))
        # Keep top 20 clusters cleanly
        for rank, cid in enumerate(uniq[:20], start=1):
            m = labels == cid
            grouped_mask |= m
            mem_global = rv_global[m]
            mv = np.mean(vel[m], axis=0)
            matched = _match_known_group_name((float(mv[0]), float(mv[1]), float(mv[2])))
            if matched is not None:
                n_de = f"Strom #{rank} (≈ {matched.name_de})"
                n_en = f"Stream #{rank} (≈ {matched.name_en})"
                d_de = (
                    f"Automatisch erkannter (U,V,W)-Cluster (ε={eps_kms:.1f} km/s, min={min_samples}). "
                    f"Kinematische Übereinstimmung mit: {matched.desc_de}"
                )
                d_en = (
                    f"Automatically detected (U,V,W) cluster (ε={eps_kms:.1f} km/s, min={min_samples}). "
                    f"Kinematic match: {matched.desc_en}"
                )
                col = matched.color_rgb
            else:
                n_de = f"Geschwindigkeits-Strom #{rank}"
                n_en = f"Velocity Stream #{rank}"
                d_de = (
                    f"Automatisch erkannte kohärente Sterngruppe im (U,V,W)-Geschwindigkeitsraum "
                    f"(DBSCAN ε={eps_kms:.1f} km/s, min={min_samples})."
                )
                d_en = (
                    f"Automatically detected coherent moving group in (U,V,W) velocity space "
                    f"(DBSCAN ε={eps_kms:.1f} km/s, min={min_samples})."
                )
                col = STREAM_PALETTE[(rank - 1) % len(STREAM_PALETTE)]

            groups.append(
                _build_stream_group(
                    catalog,
                    mem_global,
                    field_sp_counts,
                    total_rv,
                    group_id=f"dbscan_{rank}",
                    name_de=n_de,
                    name_en=n_en,
                    desc_de=d_de,
                    desc_en=d_en,
                    color_rgb=col,
                )
            )

    grouped_n = int(grouped_mask.sum())
    grouped_pct = 100.0 * grouped_n / float(total_rv)
    return StreamAnalysisResult(
        mode=mode,
        groups=groups,
        total_rv_stars=total_rv,
        grouped_unique_count=grouped_n,
        grouped_pct=grouped_pct,
        field_pct=100.0 - grouped_pct,
        avr_rows=avr_rows,
        elapsed_sec=time.perf_counter() - t0,
    )


# =============================================================================
# 3. LSR Kinematics, Galactic Populations & 3D Color-Coding Helpers (Paket 2)
# =============================================================================
# Solar peculiar motion relative to Local Standard of Rest (Schönrich, Binney & Dehnen 2010)
SOLAR_MOTION_LSR: Tuple[float, float, float] = (11.1, 12.24, 7.25)

COLOR_MODES: Tuple[str, ...] = (
    "spectral",
    "speed",
    "population",
    "vertical_w",
    "stream",
)


def compute_lsr_velocities(
    vel_gal: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (u_lsr, v_lsr, w_lsr, v_tot_lsr, uw_perp_lsr) in km/s."""
    u_lsr = vel_gal[:, 0] + SOLAR_MOTION_LSR[0]
    v_lsr = vel_gal[:, 1] + SOLAR_MOTION_LSR[1]
    w_lsr = vel_gal[:, 2] + SOLAR_MOTION_LSR[2]
    uw = np.sqrt(u_lsr * u_lsr + w_lsr * w_lsr)
    v_tot = np.sqrt(u_lsr * u_lsr + v_lsr * v_lsr + w_lsr * w_lsr)
    return u_lsr, v_lsr, w_lsr, v_tot, uw


def classify_galactic_population(catalog: LocalSpaceCatalog) -> np.ndarray:
    """Classify each star by Toomre LSR speed: 0=no RV, 1=Thin Disk, 2=Thick Disk, 3=Halo."""
    n = len(catalog.stars)
    pop = np.zeros(n, dtype=np.int8)
    if n == 0:
        return pop
    _, _, _, v_tot, _ = compute_lsr_velocities(catalog.vel_gal)
    rv = catalog.has_rv_mask
    pop[rv & (v_tot < 50.0)] = 1
    pop[rv & (v_tot >= 50.0) & (v_tot < GALACTIC_HALO_KMS)] = 2
    pop[rv & (v_tot >= GALACTIC_HALO_KMS)] = 3
    # Sun is a Thin Disk star
    if n > 0:
        pop[0] = 1
    return pop


def compute_known_stream_color_map(catalog: LocalSpaceCatalog) -> Dict[int, Tuple[float, float, float]]:
    """Fast (~8 ms) assignment of known moving-group colors for 1-click 3D Stream color mode."""
    cmap: Dict[int, Tuple[float, float, float]] = {}
    if len(catalog.stars) == 0:
        return cmap
    rv_idx = np.where(catalog.has_rv_mask & (np.arange(len(catalog.stars)) > 0))[0]
    if rv_idx.size == 0:
        return cmap
    vel = catalog.vel_gal[rv_idx]
    spd = np.linalg.norm(vel, axis=1)
    # Apply in reverse order so tighter core groups take priority over broader/halo definitions
    for p in reversed(KNOWN_MOVING_GROUPS):
        if p.uvw_kms is None:
            m = (spd >= p.min_speed_kms) & (spd <= p.max_speed_kms)
        else:
            dv = vel - np.array(p.uvw_kms, dtype=np.float64)[None, :]
            m = np.sum(dv * dv, axis=1) <= (p.radius_kms * p.radius_kms)
        for gi in rv_idx[m]:
            cmap[int(gi)] = p.color_rgb
    return cmap


def compute_color_mode_rgb(
    catalog: LocalSpaceCatalog,
    color_mode: str,
    active_stream_colors: Optional[Dict[int, Tuple[float, float, float]]] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute per-star (N, 3) float32 RGB and (N,) float32 radius scale for a 3D color mode."""
    n = len(catalog.stars)
    if n == 0:
        return np.zeros((0, 3), dtype=np.float32), np.zeros(0, dtype=np.float32)

    rad_scale = np.ones(n, dtype=np.float32)
    if color_mode == "spectral" or color_mode not in COLOR_MODES:
        return catalog.colors_rgb.copy(), rad_scale

    rv = catalog.has_rv_mask
    no_rv_col = np.array([0.24, 0.28, 0.36], dtype=np.float32)

    if color_mode == "speed":
        # Perceptual ramp on space speed |v_LSR| from 0 -> 150 km/s
        _, _, _, v_tot, _ = compute_lsr_velocities(catalog.vel_gal)
        t = np.clip(v_tot / 150.0, 0.0, 1.0)
        stops = np.array([0.0, 0.16, 0.34, 0.56, 0.78, 1.0], dtype=np.float64)
        cr = np.interp(t, stops, [0.22, 0.18, 0.24, 0.98, 1.00, 1.00])
        cg = np.interp(t, stops, [0.48, 0.78, 0.92, 0.84, 0.36, 0.92])
        cb = np.interp(t, stops, [0.98, 0.98, 0.56, 0.22, 0.22, 0.96])
        cols = np.stack([cr, cg, cb], axis=1).astype(np.float32)
        cols[~rv] = no_rv_col
        rad_scale[~rv] = 0.72
        rad_scale[rv & (v_tot >= GALACTIC_HALO_KMS)] = 1.24
        cols[0] = (1.0, 0.94, 0.55)
        rad_scale[0] = 1.0
        return cols, rad_scale

    if color_mode == "population":
        pop = classify_galactic_population(catalog)
        cols = np.empty((n, 3), dtype=np.float32)
        cols[pop == 0] = no_rv_col
        cols[pop == 1] = (0.36, 0.68, 1.00)  # Thin Disk: sky blue
        cols[pop == 2] = (1.00, 0.68, 0.18)  # Thick Disk: warm amber
        cols[pop == 3] = (1.00, 0.24, 0.44)  # Galactic Halo: vivid crimson-magenta
        rad_scale[pop == 0] = 0.70
        rad_scale[pop == 2] = 1.08
        rad_scale[pop == 3] = 1.32
        cols[0] = (1.0, 0.94, 0.55)
        rad_scale[0] = 1.0
        return cols, rad_scale

    if color_mode == "vertical_w":
        # Diverging ramp on W_LSR (-50 .. +50 km/s): South (coral-orange) <-> 0 (white) <-> North (cyan-blue)
        _, _, w_lsr, _, _ = compute_lsr_velocities(catalog.vel_gal)
        t = np.clip((w_lsr + 50.0) / 100.0, 0.0, 1.0)
        stops = np.array([0.0, 0.28, 0.50, 0.72, 1.0], dtype=np.float64)
        cr = np.interp(t, stops, [1.00, 0.98, 0.86, 0.34, 0.14])
        cg = np.interp(t, stops, [0.30, 0.60, 0.88, 0.78, 0.62])
        cb = np.interp(t, stops, [0.18, 0.30, 0.92, 0.98, 1.00])
        cols = np.stack([cr, cg, cb], axis=1).astype(np.float32)
        cols[~rv] = no_rv_col
        rad_scale[~rv] = 0.70
        cols[0] = (1.0, 0.94, 0.55)
        rad_scale[0] = 1.0
        return cols, rad_scale

    if color_mode == "stream":
        cmap = active_stream_colors if active_stream_colors else compute_known_stream_color_map(catalog)
        cols = catalog.colors_rgb * np.float32(0.24)
        rad_scale[:] = 0.70
        for idx, rgb in cmap.items():
            if 0 <= idx < n:
                cols[idx] = rgb
                rad_scale[idx] = 1.30
        cols[0] = (1.0, 0.94, 0.55)
        rad_scale[0] = 1.0
        return cols.astype(np.float32), rad_scale

    return catalog.colors_rgb.copy(), rad_scale


# =============================================================================
# 4. Wide-Binary & Multiple-System Finder (co-moving pairs with Kepler test, Paket 3)
# =============================================================================
@dataclass
class WideBinaryPair:
    idx_a: int
    idx_b: int
    star_id_a: str
    star_id_b: str
    name_a: str
    name_b: str
    sep_ly: float
    sep_au: float
    rel_speed_kms: float
    dist_sun_ly: float
    multiplicity: int
    has_exoplanet: bool
    est_period_kyr: float
    bound: bool = True  # consistent with gravitational binding


@dataclass
class WideBinarySearchResult:
    pairs: List[WideBinaryPair]
    total_pairs: int
    unique_stars_in_systems: int
    stars_scanned: int
    system_counts: Dict[int, int]  # multiplicity -> count of systems
    elapsed_sec: float
    bound_pairs: int = 0


def _pm_error(star: StarRecord) -> float:
    e = [x for x in (star.pmra_err_mas_yr, star.pmdec_err_mas_yr) if x is not None and x > 0.0]
    return max(e) if len(e) == 2 else 0.5


def find_wide_binaries(
    catalog: LocalSpaceCatalog,
    *,
    min_dist_ly: float = 0.0,
    max_dist_ly: float = 150.0,
    max_sep_ly: float = 1.5,
    max_dv_kms: float = 3.0,
    min_multiplicity: int = 2,
    only_exoplanet_involved: bool = False,
    only_bound: bool = True,
    max_results: int = 600,
    lang: str = "de",
) -> WideBinarySearchResult:
    """Find co-moving pairs from projected quantities (following El-Badry et al. 2021).

    * Separation: projected on the sky at the common distance. The parallaxes only have to agree
      within 3 sigma (6 sigma below 4 arcsec); their difference never enters the separation.
    * Velocity: tangential velocity difference at the common distance, with the same radial velocity
      for both stars (perspective effect). Stars without RV therefore take part.
    * "bound" = consistent with binding: the velocity difference does not exceed the escape velocity
      at the projected separation by more than 3 sigma, and measured RVs do not contradict (3 sigma).
      This is a necessary condition, not a proof.
    """
    t0 = time.perf_counter()
    n_tot = len(catalog.stars)
    if n_tot < 2:
        return WideBinarySearchResult([], 0, 0, 0, {}, 0.0)
    d_lo = max(0.0, min(min_dist_ly, max_dist_ly))
    d_hi = max(min_dist_ly, max_dist_ly)
    sep_lim = max(0.01, float(max_sep_ly))
    dv_lim = max(0.1, float(max_dv_kms))

    idx = np.array([
        i for i, s in enumerate(catalog.stars)
        if i > 0 and (s.pmra_mas_yr or s.pmdec_mas_yr) and s.parallax_mas > 0.0 and d_lo <= catalog.dist0_ly[i] <= d_hi
    ], dtype=np.int64)
    n = int(idx.size)
    if n < 2:
        return WideBinarySearchResult([], 0, 0, n, {}, time.perf_counter() - t0)
    st = [catalog.stars[i] for i in idx]
    pos = catalog.pos0_gal[idx]
    dist = np.linalg.norm(pos, axis=1)
    unit = pos / dist[:, None]
    plx = np.array([s.parallax_mas for s in st])
    e_plx = np.array([s.parallax_err_mas if s.parallax_err_mas else max(0.05, 0.015 * s.parallax_mas) for s in st])
    e_pm = np.array([_pm_error(s) for s in st])
    has_rv = catalog.has_rv_mask[idx]
    rv = np.array([s.rv_km_s if s.has_rv else 0.0 for s in st])
    e_rv = np.array([s.rv_err_km_s if s.rv_err_km_s else 2.0 for s in st])
    mass = np.array([max(0.05, float(s.mass_solar)) for s in st])
    # tangential velocity [km/s] = component of the space velocity perpendicular to the line of sight
    vel = catalog.vel_gal[idx]
    v_tan = vel - np.sum(vel * unit, axis=1)[:, None] * unit

    # Candidate pairs: cells in (x, y, z); pairs may differ along the line of sight by the parallax errors
    cell = max(sep_lim, 8.0)
    order = np.lexsort(np.floor(pos / cell).astype(np.int64).T)
    keys = np.floor(pos / cell).astype(np.int64)
    grid: Dict[Tuple[int, int, int], np.ndarray] = {}
    k_sorted = keys[order]
    cuts = np.flatnonzero(np.any(np.diff(k_sorted, axis=0) != 0, axis=1)) + 1
    for part in np.split(order, cuts):
        grid[tuple(int(x) for x in keys[part[0]])] = part
    offsets = [
        (dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dy, dz) >= (0, 0, 0)
    ]

    found: List[Tuple[float, float, int, int, bool]] = []
    for (kx, ky, kz), la in grid.items():
        for dx, dy, dz in offsets:
            lb = grid.get((kx + dx, ky + dy, kz + dz))
            if lb is None:
                continue
            if dx == dy == dz == 0:
                if la.size < 2:
                    continue
                r_, c_ = np.triu_indices(la.size, k=1)
                a, b = la[r_], la[c_]
            else:
                a, b = np.repeat(la, lb.size), np.tile(lb, la.size)
            chord = np.linalg.norm(unit[a] - unit[b], axis=1)
            w_a, w_b = 1.0 / e_plx[a] ** 2, 1.0 / e_plx[b] ** 2
            p_c = (plx[a] * w_a + plx[b] * w_b) / (w_a + w_b)
            d_c = 1000.0 * PC_TO_LY / p_c
            sep = chord * d_c
            k = np.flatnonzero((sep <= sep_lim) & (chord > 1e-9))
            if k.size == 0:
                continue
            a, b, chord, p_c, d_c, sep = a[k], b[k], chord[k], p_c[k], d_c[k], sep[k]
            # parallaxes equal within the errors plus the depth that a separation of this size allows
            sig = np.where(chord * 206264.8 < 4.0, 6.0, 3.0) * np.hypot(e_plx[a], e_plx[b])
            depth = p_c * sep / d_c
            ok = np.abs(plx[a] - plx[b]) <= sig + depth
            # velocity difference at the common distance and with a common RV
            both = has_rv[a] & has_rv[b]
            wa, wb = np.where(has_rv[a], 1.0 / e_rv[a] ** 2, 0.0), np.where(has_rv[b], 1.0 / e_rv[b] ** 2, 0.0)
            rv_c = (rv[a] * wa + rv[b] * wb) / np.maximum(wa + wb, 1e-12)
            va = v_tan[a] * (plx[a] / p_c)[:, None] + rv_c[:, None] * unit[a]
            vb = v_tan[b] * (plx[b] / p_c)[:, None] + rv_c[:, None] * unit[b]
            los = unit[a] + unit[b]
            los /= np.linalg.norm(los, axis=1)[:, None]
            dvec = va - vb
            dvec -= np.sum(dvec * los, axis=1)[:, None] * los
            dv = np.linalg.norm(dvec, axis=1)
            s_dv = 1.4142 * PM_K * np.hypot(e_pm[a], e_pm[b]) / p_c
            # without any RV the perspective term v_r * theta stays unknown (30 km/s assumed)
            s_dv = np.where(has_rv[a] | has_rv[b], s_dv, np.hypot(s_dv, 30.0 * chord))
            v_esc = 42.12 * np.sqrt((mass[a] + mass[b]) / np.maximum(sep * AU_PER_LY, 0.1))
            bound = dv <= v_esc + 3.0 * s_dv
            bound &= ~both | (np.abs(rv[a] - rv[b]) <= v_esc + 3.0 * np.hypot(e_rv[a], e_rv[b]))
            ok &= (dv <= dv_lim) | bound
            if only_bound:
                ok &= bound
            for x in np.flatnonzero(ok):
                ga, gb = int(idx[a[x]]), int(idx[b[x]])
                sa, sb = catalog.stars[ga], catalog.stars[gb]
                # Guard against cross-catalog duplicate entries of the same star
                if sa.hip_id > 0 and sa.hip_id == sb.hip_id:
                    continue
                na_norm = _norm_star_name(sa.name)
                if na_norm and na_norm == _norm_star_name(sb.name):
                    continue
                if not (sa.gaia_id and sb.gaia_id) and chord[x] * 206264.8 < 2.0 and abs(sa.mag_app - sb.mag_app) < 0.8:
                    continue
                found.append((float(sep[x]), float(dv[x]), ga, gb, bool(bound[x])))

    if not found:
        return WideBinarySearchResult([], 0, 0, n, {}, time.perf_counter() - t0)

    # Union-Find connected components: binaries (2x), triples (3x), quadruples (4x+)
    parent: Dict[int, int] = {}

    def _find(x: int) -> int:
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    for _d, _dv, ga, gb, _bd in found:
        ra, rb = _find(ga), _find(gb)
        if ra != rb:
            parent[rb] = ra
    comp_members: Dict[int, set] = defaultdict(set)
    for _d, _dv, ga, gb, _bd in found:
        comp_members[_find(ga)].update((ga, gb))
    mult_of: Dict[int, int] = {}
    system_counts: Dict[int, int] = defaultdict(int)
    for mems in comp_members.values():
        system_counts[len(mems)] += 1
        for m in mems:
            mult_of[m] = len(mems)

    pairs_out: List[WideBinaryPair] = []
    unique_filtered: set = set()
    for d_ly, dv, ga, gb, bd in found:
        mult = mult_of.get(ga, 2)
        if mult < min_multiplicity:
            continue
        sa, sb = catalog.stars[ga], catalog.stars[gb]
        has_exo = bool(sa.exoplanets or sb.exoplanets)
        if only_exoplanet_involved and not has_exo:
            continue
        if sb.mag_abs < sa.mag_abs:  # brighter component first
            ga, gb, sa, sb = gb, ga, sb, sa
        sep_au = d_ly * AU_PER_LY
        m_tot = max(0.15, float(sa.mass_solar) + float(sb.mass_solar))
        # rough period for a semi-major axis equal to the projected separation
        p_kyr = math.sqrt((sep_au ** 3) / m_tot) / 1000.0 if bd else 0.0
        unique_filtered.update((ga, gb))
        pairs_out.append(
            WideBinaryPair(
                idx_a=ga, idx_b=gb, star_id_a=sa.star_id, star_id_b=sb.star_id,
                name_a=sa.display_name(lang), name_b=sb.display_name(lang),
                sep_ly=d_ly, sep_au=sep_au, rel_speed_kms=dv,
                dist_sun_ly=0.5 * (sa.distance_ly + sb.distance_ly),
                multiplicity=mult, has_exoplanet=has_exo, est_period_kyr=p_kyr, bound=bd,
            )
        )
    pairs_out.sort(key=lambda p: (p.sep_ly, p.dist_sun_ly))
    return WideBinarySearchResult(
        pairs=pairs_out[:max_results],
        total_pairs=len(pairs_out),
        unique_stars_in_systems=len(unique_filtered),
        stars_scanned=n,
        system_counts=dict(sorted(system_counts.items())),
        elapsed_sec=time.perf_counter() - t0,
        bound_pairs=sum(p.bound for p in pairs_out),
    )


# =============================================================================
# 5. Galactic Disk Statistics: AVR & Volume-Corrected Z-Height Profile (Paket 3)
# =============================================================================
@dataclass
class ZProfileBin:
    z_min_ly: float
    z_max_ly: float
    z_mid_ly: float
    young_count: int
    old_count: int
    young_density_rel: float  # normalized to mean = 1.0
    old_density_rel: float    # normalized to mean = 1.0
    young_density_abs: float  # stars per 10^6 ly^3
    old_density_abs: float    # stars per 10^6 ly^3


@dataclass
class ZProfileResult:
    bins: List[ZProfileBin]
    radius_ly: float
    young_total: int
    old_total: int
    young_rms_z_ly: float
    old_rms_z_ly: float
    sun_midplane_z_ly: float  # Galactic midplane lies at Z = -SUN_Z0_LY in heliocentric coords


def compute_avr_statistics(catalog: LocalSpaceCatalog) -> List[AvrRow]:
    """Compute Age-Velocity-Dispersion Relation (AVR) across all stars with 3D RV."""
    if len(catalog.stars) == 0:
        return []
    rv = catalog.has_rv_mask & (np.arange(len(catalog.stars)) > 0)
    if not np.any(rv):
        return []
    return _compute_avr_table(catalog.vel_gal[rv], catalog.spectral_idx[rv])


def compute_z_height_profile(
    catalog: LocalSpaceCatalog,
    max_radius_ly: Optional[float] = None,
    n_bins: int = 12,
) -> ZProfileResult:
    """Compute volume-corrected vertical density rho(Z) for Young (O/B/A/F) vs. Older (G/K/M) stars.

    Dividing each Z-slab count by the exact spherical-slice volume pi * integral(R^2 - z^2) dz
    removes spherical boundary geometry, and filtering M_abs <= 12.0 ensures volume completeness
    so the physical vertical scale height of the Galactic Disk becomes directly visible.
    """
    cap_r = float(max_radius_ly) if max_radius_ly is not None else max(100.0, float(catalog.max_loaded_distance_ly) - 10.0)
    z_lim = cap_r * 0.86
    edges = np.linspace(-z_lim, z_lim, max(6, int(n_bins)) + 1)

    if len(catalog.stars) == 0:
        return ZProfileResult([], cap_r, 0, 0, 0.0, 0.0, -SUN_Z0_LY)

    r = np.linalg.norm(catalog.pos0_gal, axis=1)
    z = catalog.pos0_gal[:, 2]
    sp = catalog.spectral_idx
    in_r = (r > 0.0) & (r <= cap_r) & (catalog.abs_mags <= 12.0)

    young_ids = [SPECTRAL_TO_IDX[c] for c in ("O", "B", "A", "F") if c in SPECTRAL_TO_IDX]
    old_ids = [SPECTRAL_TO_IDX[c] for c in ("G", "K", "M", "RG") if c in SPECTRAL_TO_IDX]
    young_m = in_r & np.isin(sp, young_ids)
    old_m = in_r & np.isin(sp, old_ids)

    hy, _ = np.histogram(z[young_m], bins=edges)
    ho, _ = np.histogram(z[old_m], bins=edges)

    dy_abs = np.zeros(len(hy), dtype=np.float64)
    do_abs = np.zeros(len(ho), dtype=np.float64)
    for k in range(len(hy)):
        z1, z2 = float(edges[k]), float(edges[k + 1])
        vol_mly3 = math.pi * (cap_r * cap_r * (z2 - z1) - (z2 ** 3 - z1 ** 3) / 3.0) / 1e6
        if vol_mly3 > 1e-6:
            dy_abs[k] = hy[k] / vol_mly3
            do_abs[k] = ho[k] / vol_mly3

    mean_y = float(np.mean(dy_abs)) if np.any(dy_abs > 0) else 1.0
    mean_o = float(np.mean(do_abs)) if np.any(do_abs > 0) else 1.0

    bins: List[ZProfileBin] = []
    for k in range(len(hy)):
        z1, z2 = float(edges[k]), float(edges[k + 1])
        bins.append(
            ZProfileBin(
                z_min_ly=z1,
                z_max_ly=z2,
                z_mid_ly=0.5 * (z1 + z2),
                young_count=int(hy[k]),
                old_count=int(ho[k]),
                young_density_rel=float(dy_abs[k] / max(1e-9, mean_y)),
                old_density_rel=float(do_abs[k] / max(1e-9, mean_o)),
                young_density_abs=float(dy_abs[k]),
                old_density_abs=float(do_abs[k]),
            )
        )

    y_rms = float(np.std(z[young_m])) if np.any(young_m) else 0.0
    o_rms = float(np.std(z[old_m])) if np.any(old_m) else 0.0
    return ZProfileResult(
        bins=bins,
        radius_ly=cap_r,
        young_total=int(young_m.sum()),
        old_total=int(old_m.sum()),
        young_rms_z_ly=y_rms,
        old_rms_z_ly=o_rms,
        sun_midplane_z_ly=-SUN_Z0_LY,
    )


# =============================================================================
# 6. Core-Collapse & Binary-Interaction Remnant Progenitors (NS & BH Candidates)
# =============================================================================
# Canonical solar-metallicity ZAMS mass thresholds (Heger et al. 2003; Sukhbold et al. 2016)
NS_CANDIDATE_MIN_MASS: float = 8.0   # 8 <= M < 20 M_sun -> Core-Collapse SN / Neutron Star
BH_CANDIDATE_MIN_MASS: float = 20.0  # M >= 20 M_sun -> Black Hole progenitor

# Binary-interaction thresholds (mass transfer / common-envelope merger / AIC / DWD MIC)
BINARY_INTERACTION_MAX_PERIASTRON_AU: float = 10.0  # Active+Active RLOF / CE during RGB/AGB
BINARY_AIC_MIN_WD_MASS: float = 1.05                # Massive WD near C/O <-> O-Ne-Mg boundary
BINARY_CHANDRASEKHAR_MASS: float = 1.38             # Chandrasekhar collapse threshold (M_sun)
BINARY_AIC_MAX_SEP_AU: float = 5.0                  # Donor RGB/AGB Roche-lobe overflow onto WD
BINARY_DWD_MAX_SEP_AU: float = 0.05                 # Tight GW-shrinking WD+WD binary

PROGENITOR_MODES: Tuple[str, ...] = ("none", "ns", "bh", "both")


@dataclass
class RemnantCandidateRecord:
    """Detailed classification of a Neutron Star or Black Hole progenitor candidate."""
    star_index: int
    star_id: str
    remnant_type: str             # "ns" or "bh"
    channel: str                  # "single_ccsn", "binary_mass_transfer", "binary_aic", "binary_dwd_merger"
    is_binary: bool
    primary_mass_solar: float
    companion_mass_solar: float
    total_mass_solar: float
    orbital_period_str: str = ""
    separation_au: float = 0.0
    companion_label: str = ""
    mechanism_de: str = ""
    mechanism_en: str = ""
    reference: str = ""


@dataclass(frozen=True)
class InteractingBinarySpec:
    """Published orbital & mass parameters for an unresolved close interacting binary.

    Gaia DR3 / Hipparcos record sub-arcsecond spectroscopic, eclipsing, interferometric,
    and compact double-white-dwarf binaries as a single point source. Storing their
    published component masses and periastron separation lets the exact same physical
    binary-evolution criteria identify interacting NS / BH progenitor channels.
    """
    match_ids: Tuple[str, ...]        # star_id / gaia_id / hip_id matches
    ra_deg: float                     # fallback coordinate match (deg)
    dec_deg: float                    # fallback coordinate match (deg)
    system_type: str                  # "active_active", "wd_donor", "wd_wd"
    primary_mass_solar: float
    companion_mass_solar: float
    periastron_au: float              # q = a*(1-e) in AU
    semi_major_axis_au: float         # a in AU
    orbital_period_str: str
    companion_label: str
    mechanism_de: str
    mechanism_en: str
    reference: str


# Curated published unresolved close interacting binaries (evaluated dynamically
# through _evaluate_binary_remnant_channel — only systems that actually satisfy
# the physical thresholds AND are present in the loaded catalog are returned).
KNOWN_INTERACTING_BINARIES: Tuple[InteractingBinarySpec, ...] = (
    # 1. Achernar (α Eridani, 139.4 ly): B3Vp (~6.0-6.7 M_sun) + Achernar B (A1-A3V, 2.0 M_sun)
    #    a = 7.35 AU, e = 0.726 -> periastron q = 2.01 AU, P = 7.04 yr -> M_tot = 8.0-8.7 M_sun >= 8 M_sun
    InteractingBinarySpec(
        match_ids=("hip_7588", "achernar"),
        ra_deg=24.4285,
        dec_deg=-57.2368,
        system_type="active_active",
        primary_mass_solar=6.70,
        companion_mass_solar=2.00,
        periastron_au=2.01,
        semi_major_axis_au=7.35,
        orbital_period_str="7.04 yr",
        companion_label="Achernar B (A1–A3V, 2.0 M☉)",
        mechanism_de=(
            "Massentransfer / Common-Envelope-Verschmelzung: Keiner der Einzelsterne erreicht 8 M☉ "
            "(6,0–6,7 M☉ + 2,0 M☉), aber am engen Periastron (~2,0 AE; e = 0,73) kann die Riesenexpansion "
            "von Achernar A zu Massenaustausch bzw. Verschmelzung über die ~8-M☉-Kernkollapsgrenze führen."
        ),
        mechanism_en=(
            "Mass transfer / common-envelope merger: Neither star alone reaches 8 M☉ "
            "(6.0–6.7 M☉ + 2.0 M☉), but at the tight periastron (~2.0 AU; e = 0.73), giant expansion "
            "of Achernar A can trigger mass transfer or merger above the ~8 M☉ core-collapse threshold."
        ),
        reference="Kervella et al. (2022), A&A 667, A111",
    ),
    # 2. IK Pegasi (HR 8210, 154.2 ly): A8m (1.65 M_sun) + massive DA WD (1.15 M_sun), P = 21.72 d, a = 0.21 AU
    #    Massive WD near C/O <-> O-Ne-Mg boundary: RLOF mass transfer toward M_Ch (~1.38-1.44 M_sun)
    InteractingBinarySpec(
        match_ids=("ik_pegasi", "hip_105860"),
        ra_deg=321.6109,
        dec_deg=19.3756,
        system_type="wd_donor",
        primary_mass_solar=1.65,
        companion_mass_solar=1.15,
        periastron_au=0.21,
        semi_major_axis_au=0.21,
        orbital_period_str="21.72 d",
        companion_label="IK Pegasi B (DA WD, 1.15 M☉)",
        mechanism_de=(
            "Massentransfer auf massereichen Weißen Zwerg (1,15 M☉) bis zur Chandrasekhar-Grenze (~1,4 M☉): "
            "Bei einem O-Ne-Mg-Kern (oder Off-Center-Zündung) folgt ein akkretionsinduzierter Kollaps (AIC) "
            "zum Neutronenstern; bei reinem C/O-Kern hingegen eine Typ-Ia-Supernova ohne Restobjekt."
        ),
        mechanism_en=(
            "Mass transfer onto a massive white dwarf (1.15 M☉) toward the Chandrasekhar limit (~1.4 M☉): "
            "An O-Ne-Mg core (or off-center ignition) triggers Accretion-Induced Collapse (AIC) into a "
            "neutron star; a pure C/O core instead explodes as a Type Ia supernova leaving no remnant."
        ),
        reference="Landsman et al. (1993); Wonnacott et al. (1993)",
    ),
    # 3. WDJ181058.67+311940.94 (159.6 ly, Hercules): Super-Chandrasekhar DWD (0.834 + 0.721 = 1.555 M_sun)
    #    P = 14.24 h, a = 0.013 AU — GW inspiral (~23 Gyr): primary fate SN Ia double detonation,
    #    alternative fate Merger-Induced Collapse (MIC) -> Neutron Star via off-center C-ignition.
    InteractingBinarySpec(
        match_ids=("gaia_4591184666354179584", "4591184666354179584", "wdj1810+3119"),
        ra_deg=272.7445,
        dec_deg=31.3280,
        system_type="wd_wd",
        primary_mass_solar=0.834,
        companion_mass_solar=0.721,
        periastron_au=0.013,
        semi_major_axis_au=0.013,
        orbital_period_str="14.24 h",
        companion_label="WD-Begleiter (DA, 0.721 M☉)",
        mechanism_de=(
            "Über-Chandrasekhar-Doppel-Weißer-Zwerg (0,834 + 0,721 = 1,555 M☉ > 1,38 M☉): "
            "Gravitationswellen-Verschmelzung in ~23 Mrd. Jahren. Primäres Szenario ist eine Typ-Ia-Supernova; "
            "bei Off-Center-Kohlenstoffzündung ist alternativ ein Merger-Induced Collapse (MIC) zum Neutronenstern möglich."
        ),
        mechanism_en=(
            "Super-Chandrasekhar double white dwarf (0.834 + 0.721 = 1.555 M☉ > 1.38 M☉): "
            "Gravitational-wave merger in ~23 Gyr. Primary expected outcome is a Type Ia supernova; "
            "alternatively, off-center carbon ignition can cause Merger-Induced Collapse (MIC) into a neutron star."
        ),
        reference="Munday et al. (2025), Nature Astronomy",
    ),
    # 4. Hadar / β Centauri (~390 ly — activates automatically if user expands catalog >= 400 ly!):
    #    B1III (12.0 M_sun) + B1III (10.6 M_sun), P = 357 d, e = 0.82 -> q ~ 0.53 AU -> M_tot = 22.6 M_sun >= 20 M_sun!
    #    Neither component alone >= 20 M_sun, yet binary merger/mass transfer exceeds the Black Hole threshold!
    InteractingBinarySpec(
        match_ids=("hip_68702", "hadar", "beta_centauri"),
        ra_deg=210.9559,
        dec_deg=-60.3730,
        system_type="active_active",
        primary_mass_solar=12.00,
        companion_mass_solar=10.60,
        periastron_au=0.53,
        semi_major_axis_au=2.95,
        orbital_period_str="357 d",
        companion_label="Hadar Ab (B1III, 10.6 M☉)",
        mechanism_de=(
            "Massereiches enges B-Stern-Binärsystem (12,0 + 10,6 = 22,6 M☉; Periastron ~0,53 AE): "
            "Keiner der beiden Sterne überschreitet einzeln 20 M☉, aber Massentransfer oder eine "
            "Common-Envelope-Verschmelzung kann die Schwelle zur Bildung eines Schwarzen Lochs überschreiten."
        ),
        mechanism_en=(
            "Massive tight B-star binary (12.0 + 10.6 = 22.6 M☉; periastron ~0.53 AU): "
            "Neither star alone exceeds 20 M☉, yet mass transfer or common-envelope merger "
            "can push the remnant above the ~20 M☉ black hole formation threshold."
        ),
        reference="Ausseloos et al. (2006); Pigulski et al. (2016)",
    ),
)


def _evaluate_binary_remnant_channel(
    system_type: str,
    m1: float,
    m2: float,
    periastron_au: float,
) -> Optional[Tuple[str, str]]:
    """Evaluate physical binary-evolution rules when single-star mass alone is insufficient.

    Returns (remnant_type, channel) or None:
    - Active + Active (periastron <= 10 AU):
        * max(m1, m2) < 20 and m1 + m2 >= 20 -> ("bh", "binary_mass_transfer")
        * max(m1, m2) < 8  and 8 <= m1 + m2 < 20 -> ("ns", "binary_mass_transfer")
    - Massive WD + Active Donor (periastron <= 5 AU):
        * m_wd >= 1.05 and m_wd < 1.38 and m_wd + m_donor >= 1.38 -> ("ns", "binary_aic")
    - Tight Double White Dwarf (periastron <= 0.05 AU):
        * max(m1, m2) < 1.38 and m1 + m2 >= 1.38 -> ("ns", "binary_dwd_merger")
    """
    m_tot = float(m1 + m2)
    m_max = max(float(m1), float(m2))
    if system_type == "active_active":
        if periastron_au <= BINARY_INTERACTION_MAX_PERIASTRON_AU:
            if m_max < BH_CANDIDATE_MIN_MASS and m_tot >= BH_CANDIDATE_MIN_MASS:
                return ("bh", "binary_mass_transfer")
            if m_max < NS_CANDIDATE_MIN_MASS and NS_CANDIDATE_MIN_MASS <= m_tot < BH_CANDIDATE_MIN_MASS:
                return ("ns", "binary_mass_transfer")
    elif system_type == "wd_donor":
        # Convention: m1 = donor, m2 = WD (or vice versa, handled by caller passing wd mass as m2)
        m_wd = float(m2)
        if (
            periastron_au <= BINARY_AIC_MAX_SEP_AU
            and BINARY_AIC_MIN_WD_MASS <= m_wd < BINARY_CHANDRASEKHAR_MASS
            and m_tot >= BINARY_CHANDRASEKHAR_MASS
        ):
            return ("ns", "binary_aic")
    elif system_type == "wd_wd":
        if (
            periastron_au <= BINARY_DWD_MAX_SEP_AU
            and m_max < BINARY_CHANDRASEKHAR_MASS
            and m_tot >= BINARY_CHANDRASEKHAR_MASS
        ):
            return ("ns", "binary_dwd_merger")
    return None


@dataclass
class RemnantCandidateSummary:
    ns_indices: np.ndarray        # All active NS candidates (single + binary if enabled)
    bh_indices: np.ndarray        # All active BH candidates (single + binary if enabled)
    top_massive_idx: np.ndarray   # Top 5 most massive active stars in loaded catalog
    single_ns_indices: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    binary_ns_indices: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    single_bh_indices: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    binary_bh_indices: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    records_by_idx: Dict[int, RemnantCandidateRecord] = field(default_factory=dict)
    include_binaries: bool = True


_REMNANT_CACHE: Dict[Tuple[int, int, float, bool, float], RemnantCandidateSummary] = {}


def _find_spec_star_index(catalog: LocalSpaceCatalog, spec: InteractingBinarySpec) -> int:
    """Locate the catalog index corresponding to an unresolved InteractingBinarySpec."""
    for mid in spec.match_ids:
        idx = catalog.star_index_map.get(mid)
        if idx is not None:
            return int(idx)
    # Fallback: match by gaia_id / hip_id / precise sky position (< 0.02 deg)
    id_set = {m.lower() for m in spec.match_ids}
    for i, s in enumerate(catalog.stars):
        if s.gaia_id and s.gaia_id.lower() in id_set:
            return i
        if s.hip_id and f"hip_{s.hip_id}" in id_set:
            return i
        if abs(s.ra_deg - spec.ra_deg) < 0.02 and abs(s.dec_deg - spec.dec_deg) < 0.02:
            # Verify spectral consistency for WD+WD vs active systems so optical neighbors aren't matched
            if spec.system_type == "wd_wd" and s.spectral_class != "D":
                continue
            return i
    return -1


def _scan_resolved_interacting_pairs(
    catalog: LocalSpaceCatalog,
    existing_records: Dict[int, RemnantCandidateRecord],
) -> None:
    """Dynamically check spatially resolved ultra-close pairs (sep <= 10 AU) in the catalog."""
    n = len(catalog.stars)
    if n < 2:
        return
    max_sep_ly = BINARY_INTERACTION_MAX_PERIASTRON_AU / AU_PER_LY
    pos = catalog.pos0_gal  # shape (n, 3) in ly
    masses = catalog.masses_solar.astype(np.float64)
    sp = catalog.spectral_idx
    wd_idx_code = SPECTRAL_TO_IDX["D"]
    ns_idx_code = SPECTRAL_TO_IDX["NS"]

    # Fast pre-filter: only stars that could possibly participate in an interacting pair
    # (either WD >= 0.4 M_sun, or active star >= 0.5 M_sun)
    elig = np.where((sp != ns_idx_code) & ((sp == wd_idx_code) | (masses >= 0.5)))[0]
    if elig.size < 2:
        return

    cell = max(max_sep_ly * 1.25, 1e-4)
    cells: Dict[Tuple[int, int, int], List[int]] = defaultdict(list)
    p_e = pos[elig]
    gx = np.floor(p_e[:, 0] / cell).astype(np.int64)
    gy = np.floor(p_e[:, 1] / cell).astype(np.int64)
    gz = np.floor(p_e[:, 2] / cell).astype(np.int64)
    for k in range(elig.size):
        cells[(int(gx[k]), int(gy[k]), int(gz[k]))].append(int(elig[k]))

    vel = catalog.vel_gal
    has_rv = catalog.has_rv_mask
    seen_pairs = set()
    for (cx, cy, cz), bucket in cells.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    nb = cells.get((cx + dx, cy + dy, cz + dz))
                    if not nb:
                        continue
                    for ia in bucket:
                        for ib in nb:
                            if ib <= ia:
                                continue
                            pair_key = (ia, ib)
                            if pair_key in seen_pairs:
                                continue
                            seen_pairs.add(pair_key)
                            d_ly = float(np.linalg.norm(pos[ia] - pos[ib]))
                            sep_au = d_ly * AU_PER_LY
                            if sep_au > BINARY_INTERACTION_MAX_PERIASTRON_AU or sep_au <= 1e-6:
                                continue
                            # Check rough co-moving velocities if both have RV
                            if has_rv[ia] and has_rv[ib]:
                                if float(np.linalg.norm(vel[ia] - vel[ib])) > 40.0:
                                    continue
                            ma, mb = float(masses[ia]), float(masses[ib])
                            is_wd_a = int(sp[ia]) == wd_idx_code
                            is_wd_b = int(sp[ib]) == wd_idx_code
                            if is_wd_a and is_wd_b:
                                sys_type = "wd_wd"
                                m1, m2 = max(ma, mb), min(ma, mb)
                            elif is_wd_a or is_wd_b:
                                sys_type = "wd_donor"
                                m1 = mb if is_wd_a else ma  # donor
                                m2 = ma if is_wd_a else mb  # WD
                            else:
                                sys_type = "active_active"
                                m1, m2 = max(ma, mb), min(ma, mb)

                            res = _evaluate_binary_remnant_channel(sys_type, m1, m2, sep_au)
                            if res is None:
                                continue
                            rem_type, channel = res
                            for idx_self, idx_other in ((ia, ib), (ib, ia)):
                                prev = existing_records.get(idx_self)
                                # Upgrade NS -> BH if binary interaction reaches BH, otherwise keep higher priority
                                if prev is not None and (prev.remnant_type == "bh" or rem_type == prev.remnant_type):
                                    continue
                                s_self = catalog.stars[idx_self]
                                s_other = catalog.stars[idx_other]
                                existing_records[idx_self] = RemnantCandidateRecord(
                                    star_index=idx_self,
                                    star_id=s_self.star_id,
                                    remnant_type=rem_type,
                                    channel=channel,
                                    is_binary=True,
                                    primary_mass_solar=float(masses[idx_self]),
                                    companion_mass_solar=float(masses[idx_other]),
                                    total_mass_solar=float(ma + mb),
                                    orbital_period_str="",
                                    separation_au=sep_au,
                                    companion_label=f"{s_other.name} ({masses[idx_other]:.2f} M☉)",
                                    mechanism_de=(
                                        f"Aufgelöstes enges Binärsystem ({ma:.2f} + {mb:.2f} = {ma + mb:.2f} M☉, "
                                        f"Abstand {sep_au:.2f} AE): Massentransfer / Verschmelzung möglich."
                                    ),
                                    mechanism_en=(
                                        f"Resolved close binary ({ma:.2f} + {mb:.2f} = {ma + mb:.2f} M☉, "
                                        f"separation {sep_au:.2f} AU): mass transfer / merger channel."
                                    ),
                                    reference="Gaia DR3 3D Pair",
                                )


def classify_remnant_candidates(
    catalog: LocalSpaceCatalog,
    include_binaries: bool = True,
) -> RemnantCandidateSummary:
    """Identify Neutron Star and Black Hole progenitor candidates.

    Evaluates:
      1. Single-star core-collapse mass thresholds (8 <= M < 20 M_sun -> NS; M >= 20 M_sun -> BH).
      2. If ``include_binaries=True``, interacting close binary channels where neither single
         star alone reaches the remnant threshold, yet mass transfer, common-envelope merger,
         Accretion-Induced Collapse (AIC), or super-Chandrasekhar WD merger can produce an NS/BH.
    """
    n = len(catalog.stars)
    if n == 0:
        empty = np.zeros(0, dtype=np.int32)
        return RemnantCandidateSummary(empty, empty, empty, include_binaries=include_binaries)

    masses = catalog.masses_solar.astype(np.float64)
    cache_key = (
        id(catalog),
        n,
        round(float(catalog.max_loaded_distance_ly), 2),
        bool(include_binaries),
        round(float(masses.sum()), 3),
    )
    cached = _REMNANT_CACHE.get(cache_key)
    if cached is not None:
        return cached

    sp = catalog.spectral_idx
    # Exclude already-collapsed compact remnants (White Dwarfs 'D' and Neutron Stars 'NS')
    active_star = (sp != SPECTRAL_TO_IDX["D"]) & (sp != SPECTRAL_TO_IDX["NS"])
    single_ns = np.where(active_star & (masses >= NS_CANDIDATE_MIN_MASS) & (masses < BH_CANDIDATE_MIN_MASS))[0].astype(np.int32)
    single_bh = np.where(active_star & (masses >= BH_CANDIDATE_MIN_MASS))[0].astype(np.int32)

    records: Dict[int, RemnantCandidateRecord] = {}
    for idx in single_ns:
        i = int(idx)
        s = catalog.stars[i]
        m = float(masses[i])
        records[i] = RemnantCandidateRecord(
            star_index=i,
            star_id=s.star_id,
            remnant_type="ns",
            channel="single_ccsn",
            is_binary=False,
            primary_mass_solar=m,
            companion_mass_solar=0.0,
            total_mass_solar=m,
            mechanism_de=f"Einzelstern-Kernkollaps (M = {m:.1f} M☉ im Bereich 8–20 M☉ -> Typ-II/Ib/Ic-SN -> Neutronenstern).",
            mechanism_en=f"Single-star core collapse (M = {m:.1f} M☉ in 8–20 M☉ -> Type II/Ib/Ic SN -> Neutron Star).",
            reference="Heger et al. (2003); Sukhbold et al. (2016)",
        )
    for idx in single_bh:
        i = int(idx)
        s = catalog.stars[i]
        m = float(masses[i])
        records[i] = RemnantCandidateRecord(
            star_index=i,
            star_id=s.star_id,
            remnant_type="bh",
            channel="single_ccsn",
            is_binary=False,
            primary_mass_solar=m,
            companion_mass_solar=0.0,
            total_mass_solar=m,
            mechanism_de=f"Einzelstern-Kernkollaps (M = {m:.1f} M☉ ≥ 20 M☉ -> Kernkollaps / direkter Kollaps -> Schwarzes Loch).",
            mechanism_en=f"Single-star core collapse (M = {m:.1f} M☉ ≥ 20 M☉ -> core/direct collapse -> Black Hole).",
            reference="Heger et al. (2003); Sukhbold et al. (2016)",
        )

    if include_binaries:
        # 1) Unresolved close interacting binaries from published astrophysical literature
        for spec in KNOWN_INTERACTING_BINARIES:
            idx = _find_spec_star_index(catalog, spec)
            if idx < 0:
                continue
            eval_res = _evaluate_binary_remnant_channel(
                spec.system_type,
                spec.primary_mass_solar,
                spec.companion_mass_solar,
                spec.periastron_au,
            )
            if eval_res is None:
                continue
            rem_type, channel = eval_res
            prev = records.get(idx)
            # Only add if single-star mass didn't already qualify for the same or higher remnant class
            if prev is not None and (prev.remnant_type == "bh" or prev.remnant_type == rem_type):
                continue
            s = catalog.stars[idx]
            records[idx] = RemnantCandidateRecord(
                star_index=idx,
                star_id=s.star_id,
                remnant_type=rem_type,
                channel=channel,
                is_binary=True,
                primary_mass_solar=spec.primary_mass_solar,
                companion_mass_solar=spec.companion_mass_solar,
                total_mass_solar=spec.primary_mass_solar + spec.companion_mass_solar,
                orbital_period_str=spec.orbital_period_str,
                separation_au=spec.periastron_au,
                companion_label=spec.companion_label,
                mechanism_de=spec.mechanism_de,
                mechanism_en=spec.mechanism_en,
                reference=spec.reference,
            )

        # 2) Dynamically check spatially resolved tight pairs (<= 10 AU) in the loaded catalog
        _scan_resolved_interacting_pairs(catalog, records)

    # Assemble sorted index arrays (ensuring no star appears in both NS and BH)
    s_ns = sorted(i for i, r in records.items() if r.remnant_type == "ns" and not r.is_binary)
    b_ns = sorted(i for i, r in records.items() if r.remnant_type == "ns" and r.is_binary)
    s_bh = sorted(i for i, r in records.items() if r.remnant_type == "bh" and not r.is_binary)
    b_bh = sorted(i for i, r in records.items() if r.remnant_type == "bh" and r.is_binary)

    ns_all = np.array(sorted(s_ns + b_ns), dtype=np.int32)
    bh_all = np.array(sorted(s_bh + b_bh), dtype=np.int32)

    active_idx = np.where(active_star)[0]
    if active_idx.size > 0:
        order = np.argsort(-masses[active_idx])[:5]
        top_idx = active_idx[order].astype(np.int32)
    else:
        top_idx = np.zeros(0, dtype=np.int32)

    summary = RemnantCandidateSummary(
        ns_indices=ns_all,
        bh_indices=bh_all,
        top_massive_idx=top_idx,
        single_ns_indices=np.array(s_ns, dtype=np.int32),
        binary_ns_indices=np.array(b_ns, dtype=np.int32),
        single_bh_indices=np.array(s_bh, dtype=np.int32),
        binary_bh_indices=np.array(b_bh, dtype=np.int32),
        records_by_idx=records,
        include_binaries=bool(include_binaries),
    )
    if len(_REMNANT_CACHE) > 8:
        _REMNANT_CACHE.clear()
    _REMNANT_CACHE[cache_key] = summary
    return summary
