"""Star & exoplanet catalog model, caching, cross-matching, and vectorized kinematics arrays."""

from __future__ import annotations

import gzip
import json
import math
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np

from .astrometry import (
    PC_TO_LY,
    SPECTRAL_CANONICAL_TEFF,
    SPECTRAL_CLASSES,
    bp_rp_to_teff,
    colour_teff,
    gaia_photometry_quality,
    bv_to_teff,
    compute_closest_approach,
    compute_visual_radius_ly,
    estimate_stellar_parameters,
    galactic_to_gl,
    icrs_astrometry_to_galactic,
    is_giant_luminosity_class,
    legacy_bp_rp_to_teff,
    propagate_positions_gal,
    teff_to_rgb,
    v110_bp_rp_to_teff,
)

SPECTRAL_TO_IDX: Dict[str, int] = {ch: i for i, ch in enumerate(SPECTRAL_CLASSES)}
_CANONICAL_FALLBACK_TEFFS: Tuple[float, ...] = tuple(set(SPECTRAL_CANONICAL_TEFF.values()) | {5772.0})

# Classes written by finalize_derived() for stars without a literature spectral type
_DERIVED_TYPES = frozenset(SPECTRAL_CLASSES) - {"NS"}
# Sources whose stored Teff fallbacks, R, M and L were derived by this program
_BUNDLED_SOURCES = frozenset({"Gaia DR3", "Gaia DR3 + Hipparcos", "Hipparcos", "Hipparcos (HYG)"})

# Enrich well-known nearby White Dwarfs already present in Gaia DR3 with proper names & specs
KNOWN_SPECIAL_BY_GAIA: Dict[str, Dict] = {
    "3195919254111315712": {
        "name": "40 Eridani B",
        "name_de": "40 Eridani B",
        "bayer_flamsteed": "o² Eri B",
        "gj_id": "GJ 166 B",
        "spectral_type": "DA4",
        "teff_k": 16500.0,
        "radius_solar": 0.014,
        "mass_solar": 0.573,
        "is_famous": True,
        "notes_en": "One of the brightest and easiest-to-observe white dwarfs (16.3 ly), companion to 40 Eridani A.",
        "notes_de": "Einer der hellsten und am besten beobachtbaren Weißen Zwerge (16,3 Lj), Begleiter von 40 Eridani A.",
    },
    "470826482637310848": {
        "name": "Stein 2051 B",
        "name_de": "Stein 2051 B",
        "gj_id": "GJ 169.1 B",
        "spectral_type": "DC5",
        "teff_k": 7122.0,
        "radius_solar": 0.0114,
        "mass_solar": 0.675,
        "is_famous": True,
        "notes_en": "Nearby white dwarf (18.0 ly) whose mass was directly measured via relativistic gravitational microlensing (Hubble, 2017).",
        "notes_de": "Naher Weißer Zwerg (18,0 Lj), dessen Masse 2017 erstmals direkt per gravitativer Mikrolinse (Hubble) bestimmt wurde.",
    },
    "5544743925212648320": {
        "bayer_flamsteed": "WD 0810-353",
        "spectral_type": "DAH",
        "notes_en": (
            "Also known as WD 0810-353 (UPM J0812-3529) — strongly magnetic white dwarf (~30–45 MG, 36.5 ly). "
            "Note: The Gaia DR3 radial velocity (-373.7 km/s, implying a close flyby around year ~31,220) is a "
            "Zeeman-shift measurement artifact caused by its magnetic field; the revised radial velocity is "
            "~+83 ± 140 km/s, so no close Solar System encounter will occur "
            "(Source: Landstreet, Villaver & Bagnulo 2023, ApJ 952, 129, DOI: 10.3847/1538-4357/acdac8)."
        ),
        "notes_de": (
            "Auch bekannt als WD 0810-353 (UPM J0812-3529) — stark magnetischer Weißer Zwerg (~30–45 MG, 36,5 Lj). "
            "Hinweis: Die in Gaia DR3 angegebene Radialgeschwindigkeit (-373,7 km/s, rechnerische Annäherung im "
            "Jahr ~31.220) ist ein Zeeman-Messartefakt des Magnetfelds; die revidierte Radialgeschwindigkeit "
            "beträgt ca. +83 ± 140 km/s — es findet keine nahe Begegnung mit der Sonne statt "
            "(Quelle: Landstreet, Villaver & Bagnulo 2023, ApJ 952, 129, DOI: 10.3847/1538-4357/acdac8)."
        ),
    },
}


def _norm_star_name(name: str) -> str:
    """Normalize star/host names for cross-matching (case/whitespace/prefix tolerant)."""
    s = (name or "").strip().lower()
    s = re.sub(r"^gliese\s+", "gj ", s)
    s = re.sub(r"^gl\s+", "gj ", s)
    s = re.sub(r"\s+", " ", s)
    return s


def _extract_gaia_digits(gaia_str: str) -> str:
    """Extract numeric Gaia DR3 source_id digits from strings like 'Gaia DR3 5853498713190525696'."""
    if not gaia_str:
        return ""
    m = re.search(r"(\d{10,20})", str(gaia_str))
    return m.group(1) if m else ""


def _extract_hip_int(hip_val) -> int:
    if isinstance(hip_val, int):
        return max(0, hip_val)
    if not hip_val:
        return 0
    m = re.search(r"(\d+)", str(hip_val))
    return int(m.group(1)) if m else 0


@dataclass
class ExoplanetRecord:
    """Confirmed exoplanet record (NASA Exoplanet Archive pscomppars schema)."""

    planet_name: str
    host_name: str
    gaia_id: str = ""
    hip_id: int = 0
    hd_name: str = ""
    distance_ly: float = 0.0
    ra_deg: float = 0.0
    dec_deg: float = 0.0
    orbital_period_days: Optional[float] = None
    semi_major_axis_au: Optional[float] = None
    eccentricity: Optional[float] = None
    radius_earth: Optional[float] = None
    radius_jupiter: Optional[float] = None
    mass_earth: Optional[float] = None
    mass_jupiter: Optional[float] = None
    eq_temp_k: Optional[float] = None
    insolation_earth: Optional[float] = None
    discovery_year: Optional[int] = None
    discovery_method: str = ""
    discovery_facility: str = ""
    host_star_id: str = ""
    controversial: bool = False  # NASA pl_controv_flag
    mass_type: str = ""  # NASA pl_bmassprov: "Mass", "Msini", "M-R relationship", ...
    radius_calculated: bool = False  # radius from a mass-radius relation, not measured

    @property
    def is_potentially_habitable(self) -> bool:
        """Conservative temperate rocky/super-Earth indicator."""
        r_ok = self.radius_earth is not None and 0.4 <= self.radius_earth <= 2.4
        m_ok = self.mass_earth is not None and 0.1 <= self.mass_earth <= 10.0
        size_ok = r_ok or (self.radius_earth is None and m_ok)
        if not size_ok:
            return False
        if self.eq_temp_k is not None and 175.0 <= self.eq_temp_k <= 325.0:
            return True
        if self.insolation_earth is not None and 0.22 <= self.insolation_earth <= 1.85:
            return True
        return False

    def to_dict(self) -> Dict:
        return {
            "planet_name": self.planet_name,
            "host_name": self.host_name,
            "gaia_id": self.gaia_id,
            "hip_id": self.hip_id,
            "hd_name": self.hd_name,
            "distance_ly": round(self.distance_ly, 3),
            "ra_deg": round(self.ra_deg, 6),
            "dec_deg": round(self.dec_deg, 6),
            "orbital_period_days": self.orbital_period_days,
            "semi_major_axis_au": self.semi_major_axis_au,
            "eccentricity": self.eccentricity,
            "radius_earth": self.radius_earth,
            "radius_jupiter": self.radius_jupiter,
            "mass_earth": self.mass_earth,
            "mass_jupiter": self.mass_jupiter,
            "eq_temp_k": self.eq_temp_k,
            "insolation_earth": self.insolation_earth,
            "discovery_year": self.discovery_year,
            "discovery_method": self.discovery_method,
            "discovery_facility": self.discovery_facility,
            "controversial": self.controversial,
            "mass_type": self.mass_type,
            "radius_calculated": self.radius_calculated,
        }

    @classmethod
    def from_dict(cls, d: Dict) -> "ExoplanetRecord":
        def _opt_f(k: str) -> Optional[float]:
            v = d.get(k)
            if v is None or v == "":
                return None
            try:
                f = float(v)
                return f if math.isfinite(f) else None
            except (TypeError, ValueError):
                return None

        def _opt_i(k: str) -> Optional[int]:
            v = d.get(k)
            if v is None or v == "":
                return None
            try:
                return int(float(v))
            except (TypeError, ValueError):
                return None

        return cls(
            planet_name=str(d.get("planet_name") or "").strip(),
            host_name=str(d.get("host_name") or "").strip(),
            gaia_id=_extract_gaia_digits(str(d.get("gaia_id") or "")),
            hip_id=_extract_hip_int(d.get("hip_id")),
            hd_name=str(d.get("hd_name") or "").strip(),
            distance_ly=_opt_f("distance_ly") or 0.0,
            ra_deg=_opt_f("ra_deg") or 0.0,
            dec_deg=_opt_f("dec_deg") or 0.0,
            orbital_period_days=_opt_f("orbital_period_days"),
            semi_major_axis_au=_opt_f("semi_major_axis_au"),
            eccentricity=_opt_f("eccentricity"),
            radius_earth=_opt_f("radius_earth"),
            radius_jupiter=_opt_f("radius_jupiter"),
            mass_earth=_opt_f("mass_earth"),
            mass_jupiter=_opt_f("mass_jupiter"),
            eq_temp_k=_opt_f("eq_temp_k"),
            insolation_earth=_opt_f("insolation_earth"),
            discovery_year=_opt_i("discovery_year"),
            discovery_method=str(d.get("discovery_method") or "").strip(),
            discovery_facility=str(d.get("discovery_facility") or "").strip(),
            controversial=bool(d.get("controversial", False)),
            mass_type=str(d.get("mass_type") or ""),
            radius_calculated=bool(d.get("radius_calculated", False)),
        )


@dataclass
class StarRecord:
    """Astrophysical and 6D kinematic record for a star in the local neighborhood."""

    star_id: str
    name: str
    name_de: str = ""
    bayer_flamsteed: str = ""
    gaia_id: str = ""
    hip_id: int = 0
    hd_id: str = ""
    gj_id: str = ""
    ra_deg: float = 0.0
    dec_deg: float = 0.0
    parallax_mas: float = 0.0
    parallax_err_mas: Optional[float] = None
    distance_ly: float = 0.0
    pmra_mas_yr: float = 0.0
    pmra_err_mas_yr: Optional[float] = None
    pmdec_mas_yr: float = 0.0
    pmdec_err_mas_yr: Optional[float] = None
    rv_km_s: float = 0.0
    rv_err_km_s: Optional[float] = None
    has_rv: bool = False
    rv_source: str = ""  # "literature" when an RV error is not from Gaia; otherwise derived (rv_origin)
    astro_corr: Optional[Tuple[float, float, float]] = None  # Gaia correlations plx-pmra, plx-pmdec, pmra-pmdec
    ruwe: Optional[float] = None
    gaia_phot: Optional[Tuple[Optional[float], ...]] = None  # G, BP, RP, S/N(BP), S/N(RP), BP/RP flux excess
    ref_epoch: float = 2000.0
    mag_app: float = 10.0
    mag_abs: float = 10.0
    bp_rp: Optional[float] = None
    bv: Optional[float] = None
    spectral_type: str = ""
    spectral_class: str = "G"
    teff_k: float = 0.0
    radius_solar: float = 0.0
    mass_solar: float = 0.0
    luminosity_solar: float = 0.0
    is_giant: bool = False
    color_rgb: Tuple[float, float, float] = (1.0, 0.95, 0.85)
    pos0_gal_ly: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    vel_gal_kms: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    closest_year: float = 2000.0
    closest_dist_ly: float = 0.0
    source: str = "Gaia DR3"
    notes_en: str = ""
    notes_de: str = ""
    is_famous: bool = False
    params_estimated: bool = True  # Teff/R/M/L derived from photometry instead of literature values
    teff_from_color: bool = False  # Teff measured or derived from a colour (not from M_abs / type)
    exoplanets: List[ExoplanetRecord] = field(default_factory=list)

    def display_name(self, lang: str = "de") -> str:
        if lang == "de" and self.name_de:
            return self.name_de
        return self.name

    @property
    def speed_kms(self) -> float:
        vx, vy, vz = self.vel_gal_kms
        return math.sqrt(vx * vx + vy * vy + vz * vz)

    @property
    def astrometry_origin(self) -> str:
        if self.star_id == "sun":
            return ""
        if self.gaia_id and self.source.startswith("Gaia DR3"):
            return "Gaia DR3"
        return "Hipparcos" if self.source.startswith("Hipparcos") else self.source

    @property
    def rv_origin(self) -> str:
        """Origin of the radial velocity: Gaia DR3 values always carry an error."""
        if not self.has_rv or self.star_id == "sun":
            return ""
        if self.gaia_id and self.rv_err_km_s is not None and self.rv_source != "literature":
            return "Gaia DR3"
        return "literature"

    def _is_curated(self) -> bool:
        return "Curated" in self.source or self.star_id == "sun"

    def photometry_quality(self) -> Tuple[int, bool]:
        """(BP-RP quality 0..2, G-RP usable); without quality data BP-RP is trusted down to G = 17."""
        if self.gaia_phot is not None:
            q, rp_ok = gaia_photometry_quality(self.gaia_phot)
            return (q if self.bp_rp is not None else 0), rp_ok
        return (2 if self.bp_rp is not None and self.mag_app < 17.0 else 0), False

    def finalize_derived(self) -> None:
        """Compute consistent Galactic 6D kinematics, spectral class, color, radius, and closest approach."""
        if self.star_id == "sun":
            self.distance_ly = 0.0
            self.pos0_gal_ly = (0.0, 0.0, 0.0)
            self.vel_gal_kms = (0.0, 0.0, 0.0)
            self.closest_year = 2000.0
            self.closest_dist_ly = 0.0
            self.spectral_type = "G2V"
            self.spectral_class = "G"
            self.teff_k = 5772.0
            self.radius_solar = 1.0
            self.mass_solar = 1.0
            self.luminosity_solar = 1.0
            self.mag_app = -26.74
            self.mag_abs = 4.83
            self.has_rv = True
            self.is_famous = True
            self.color_rgb = (1.0, 0.92, 0.62)
            return

        if self.parallax_mas > 1e-6:
            dist_pc = 1000.0 / self.parallax_mas
            self.distance_ly = dist_pc * PC_TO_LY
            if not math.isfinite(self.mag_abs) or self.mag_abs == 0.0:
                if math.isfinite(self.mag_app) and dist_pc > 0:
                    self.mag_abs = self.mag_app - 5.0 * (math.log10(dist_pc) - 1.0)
            pos_g, vel_g = icrs_astrometry_to_galactic(
                self.ra_deg,
                self.dec_deg,
                self.parallax_mas,
                self.pmra_mas_yr,
                self.pmdec_mas_yr,
                self.rv_km_s if self.has_rv else 0.0,
                ref_epoch=self.ref_epoch,
                target_epoch=2000.0,
            )
            self.pos0_gal_ly = (float(pos_g[0]), float(pos_g[1]), float(pos_g[2]))
            self.vel_gal_kms = (float(vel_g[0]), float(vel_g[1]), float(vel_g[2]))
            self.distance_ly = float(np.linalg.norm(pos_g))
            cy, cd = compute_closest_approach(pos_g, vel_g, ref_year=2000.0)
            self.closest_year = cy
            self.closest_dist_ly = cd
        else:
            pos_g = np.array(self.pos0_gal_ly, dtype=np.float64)
            vel_g = np.array(self.vel_gal_kms, dtype=np.float64)
            self.distance_ly = float(np.linalg.norm(pos_g))
            cy, cd = compute_closest_approach(pos_g, vel_g, ref_year=2000.0)
            self.closest_year = cy
            self.closest_dist_ly = cd

        bp_q, rp_ok = self.photometry_quality()
        g_rp = self.gaia_phot[0] - self.gaia_phot[2] if rp_ok else None
        is_gaia_g = bool(self.gaia_id) and ("Curated" not in self.source) and ("Hipparcos" != self.source)
        raw_teff = self.teff_k if self.teff_k > 200 else None
        # Stars with Gaia data: always one and the same colour relation (GSP-Phot temperatures are not mixed in)
        if self.source.startswith("Gaia DR3") and is_gaia_g and "teff_k" not in KNOWN_SPECIAL_BY_GAIA.get(self.gaia_id, {}):
            raw_teff = None
        # Temperatures derived from BP-RP with an older calibration are derived again
        if raw_teff is not None and self.bp_rp is not None and math.isfinite(self.bp_rp):
            if (
                abs(raw_teff - legacy_bp_rp_to_teff(self.bp_rp)) <= 2.0
                or abs(raw_teff - v110_bp_rp_to_teff(self.bp_rp)) <= 2.0
            ):
                raw_teff = None
        has_color = any(x is not None and math.isfinite(x) for x in (self.bp_rp, self.bv))
        # A class derived by an earlier finalize_derived() call must not count as a literature type
        lit_type = "" if self.spectral_type in _DERIVED_TYPES and not self._is_curated() else self.spectral_type
        t, lum, rad, mass, sp_cls = estimate_stellar_parameters(
            abs_mag=self.mag_abs,
            teff_k=raw_teff,
            bp_rp=self.bp_rp,
            bv=self.bv,
            spectral_type=lit_type,
            radius_solar=self.radius_solar if self.radius_solar > 0 else None,
            luminosity_solar=self.luminosity_solar if self.luminosity_solar > 0 else None,
            mass_solar=self.mass_solar if self.mass_solar > 0 else None,
            is_gaia_g=is_gaia_g,
            g_rp=g_rp,
            bp_quality=bp_q,
        )
        if raw_teff is not None or not is_gaia_g:
            self.teff_from_color = has_color or raw_teff is not None
        elif sp_cls == "D":
            self.teff_from_color = bp_q == 2
        else:  # only clean colours; contaminated photometry and M_G estimates do not count as measured
            self.teff_from_color = colour_teff(self.mag_abs, self.bp_rp, g_rp, 2 if bp_q == 2 else 0) is not None
        self.teff_k = t
        self.luminosity_solar = lum
        self.radius_solar = rad
        self.mass_solar = mass
        self.spectral_class = sp_cls
        if not lit_type:
            self.spectral_type = sp_cls
        self.is_giant = (sp_cls == "RG") or is_giant_luminosity_class(self.spectral_type, self.radius_solar)
        self.color_rgb = teff_to_rgb(self.teff_k, self.spectral_class)

    def to_dict(self) -> Dict:
        return {
            "star_id": self.star_id,
            "name": self.name,
            "name_de": self.name_de,
            "bayer_flamsteed": self.bayer_flamsteed,
            "gaia_id": self.gaia_id,
            "hip_id": self.hip_id,
            "hd_id": self.hd_id,
            "gj_id": self.gj_id,
            "ra_deg": round(self.ra_deg, 6),
            "dec_deg": round(self.dec_deg, 6),
            "parallax_mas": round(self.parallax_mas, 4),
            "parallax_err_mas": round(self.parallax_err_mas, 4) if self.parallax_err_mas is not None else None,
            "pmra_mas_yr": round(self.pmra_mas_yr, 3),
            "pmra_err_mas_yr": round(self.pmra_err_mas_yr, 4) if self.pmra_err_mas_yr is not None else None,
            "pmdec_mas_yr": round(self.pmdec_mas_yr, 3),
            "pmdec_err_mas_yr": round(self.pmdec_err_mas_yr, 4) if self.pmdec_err_mas_yr is not None else None,
            "rv_km_s": round(self.rv_km_s, 3),
            "rv_err_km_s": round(self.rv_err_km_s, 3) if self.rv_err_km_s is not None else None,
            "has_rv": self.has_rv,
            "rv_source": self.rv_source,
            "astro_corr": list(self.astro_corr) if self.astro_corr else None,
            "ruwe": self.ruwe,
            "gaia_phot": list(self.gaia_phot) if self.gaia_phot else None,
            "ref_epoch": self.ref_epoch,
            "mag_app": round(self.mag_app, 3),
            "mag_abs": round(self.mag_abs, 3),
            "bp_rp": round(self.bp_rp, 3) if self.bp_rp is not None else None,
            "bv": round(self.bv, 3) if self.bv is not None else None,
            "spectral_type": self.spectral_type,
            "teff_k": round(self.teff_k, 1) if self.teff_k else 0.0,
            "radius_solar": round(self.radius_solar, 4) if self.radius_solar else 0.0,
            "mass_solar": round(self.mass_solar, 4) if self.mass_solar else 0.0,
            "luminosity_solar": round(self.luminosity_solar, 6) if self.luminosity_solar else 0.0,
            "source": self.source,
            "notes_en": self.notes_en,
            "notes_de": self.notes_de,
            "is_famous": self.is_famous,
        }

    @classmethod
    def from_dict(cls, d: Dict) -> "StarRecord":
        def _opt_f(k: str) -> Optional[float]:
            v = d.get(k)
            if v is None or v == "":
                return None
            try:
                f = float(v)
                return f if math.isfinite(f) else None
            except (TypeError, ValueError):
                return None

        src_str = str(d.get("source") or "Gaia DR3")
        is_curated = ("Curated" in src_str) or (str(d.get("star_id") or "") == "sun")
        raw_teff = _opt_f("teff_k") or 0.0
        raw_rad = _opt_f("radius_solar") or 0.0
        raw_mass = _opt_f("mass_solar") or 0.0
        raw_lum = _opt_f("luminosity_solar") or 0.0
        # L = 1.0 is a placeholder for every star except the Sun (curated entries get L from R and Teff)
        if is_curated and str(d.get("star_id") or "") != "sun" and abs(raw_lum - 1.0) < 1e-5:
            raw_lum = 0.0
        is_bundled = src_str in _BUNDLED_SOURCES
        if is_bundled:
            # Gaia rows never carry measured R, M or L: everything stored was derived by this program.
            # (Cleaned Hipparcos rows hold only literature values.) Canonical temperatures are
            # fallbacks (e.g. 5600 K, 11000 K), not measurements.
            if src_str.startswith("Gaia DR3"):
                raw_lum = raw_rad = raw_mass = 0.0
            if any(abs(raw_teff - ct) < 0.25 for ct in _CANONICAL_FALLBACK_TEFFS):
                raw_teff = 0.0
        # Re-derive accurate physical L & R for non-curated Gaia/Hipparcos stars
        # (prevents legacy placeholder defaults L=1.0 / T=5772 from distorting giant/dwarf radii)
        if not is_curated:
            if abs(raw_lum - 1.0) < 1e-5:
                raw_lum = 0.0
                raw_rad = 0.0
                raw_mass = 0.0
            if abs(raw_teff - 5772.0) < 0.2 and (d.get("bv") is not None or d.get("bp_rp") is not None or d.get("spectral_type")):
                raw_teff = 0.0

        rec = cls(
            star_id=str(d.get("star_id") or "").strip(),
            name=str(d.get("name") or "").strip(),
            name_de=str(d.get("name_de") or "").strip(),
            bayer_flamsteed=str(d.get("bayer_flamsteed") or "").strip(),
            gaia_id=_extract_gaia_digits(str(d.get("gaia_id") or "")),
            hip_id=_extract_hip_int(d.get("hip_id")),
            hd_id=str(d.get("hd_id") or "").strip(),
            gj_id=str(d.get("gj_id") or "").strip(),
            ra_deg=_opt_f("ra_deg") or 0.0,
            dec_deg=_opt_f("dec_deg") or 0.0,
            parallax_mas=_opt_f("parallax_mas") or 0.0,
            parallax_err_mas=_opt_f("parallax_err_mas"),
            pmra_mas_yr=_opt_f("pmra_mas_yr") or 0.0,
            pmra_err_mas_yr=_opt_f("pmra_err_mas_yr"),
            pmdec_mas_yr=_opt_f("pmdec_mas_yr") or 0.0,
            pmdec_err_mas_yr=_opt_f("pmdec_err_mas_yr"),
            rv_km_s=_opt_f("rv_km_s") or 0.0,
            rv_err_km_s=_opt_f("rv_err_km_s"),
            has_rv=bool(d.get("has_rv", False)),
            rv_source=str(d.get("rv_source") or ""),
            astro_corr=tuple(float(x) for x in d["astro_corr"]) if d.get("astro_corr") else None,
            ruwe=_opt_f("ruwe"),
            gaia_phot=tuple(None if x is None else float(x) for x in d["gaia_phot"]) if d.get("gaia_phot") else None,
            ref_epoch=_opt_f("ref_epoch") or 2000.0,
            mag_app=_opt_f("mag_app") if _opt_f("mag_app") is not None else 10.0,
            mag_abs=_opt_f("mag_abs") if _opt_f("mag_abs") is not None else 0.0,
            bp_rp=_opt_f("bp_rp"),
            bv=_opt_f("bv"),
            spectral_type=str(d.get("spectral_type") or "").strip(),
            teff_k=raw_teff,
            radius_solar=raw_rad,
            mass_solar=raw_mass,
            luminosity_solar=raw_lum,
            source=src_str,
            notes_en=str(d.get("notes_en") or ""),
            notes_de=str(d.get("notes_de") or ""),
            is_famous=bool(d.get("is_famous", False)),
        )
        # Apply curated enrichment for well-known special stars (e.g. 40 Eridani B, Stein 2051 B)
        rec.params_estimated = not (is_curated or raw_rad > 0.0)
        if rec.gaia_id and rec.gaia_id in KNOWN_SPECIAL_BY_GAIA:
            ov = KNOWN_SPECIAL_BY_GAIA[rec.gaia_id]
            rec.params_estimated = rec.params_estimated and "radius_solar" not in ov
            for k, v in ov.items():
                setattr(rec, k, v)
        if not rec.star_id:
            if rec.gaia_id:
                rec.star_id = f"gaia_{rec.gaia_id}"
            elif rec.hip_id:
                rec.star_id = f"hip_{rec.hip_id}"
            else:
                rec.star_id = f"star_{re.sub(r'[^a-z0-9]+', '_', rec.name.lower()).strip('_')}"
        if not rec.name:
            rec.name = f"Gaia DR3 {rec.gaia_id}" if rec.gaia_id else (f"HIP {rec.hip_id}" if rec.hip_id else rec.star_id)
        rec.finalize_derived()
        return rec


def make_sun_record() -> StarRecord:
    sun = StarRecord(
        star_id="sun",
        name="Sun (Solar System)",
        name_de="Sonne (Sonnensystem)",
        spectral_type="G2V",
        mag_app=-26.74,
        mag_abs=4.83,
        teff_k=5772.0,
        radius_solar=1.0,
        mass_solar=1.0,
        luminosity_solar=1.0,
        source="IAU Reference",
        params_estimated=False,
        notes_en="Our home star at the origin of the local interstellar coordinate system (8 planets, 5 dwarf planets).",
        notes_de="Unser Heimatstern im Ursprung des lokalen interstellaren Koordinatensystems (8 Planeten, 5 Zwergplaneten).",
        is_famous=True,
    )
    sun.finalize_derived()
    return sun


def absorb_gaia_astrometry(rec: StarRecord, gaia: StarRecord) -> None:
    """Give `rec` the Gaia solution of the same star (values and errors always from one source)."""
    for attr in (
        "gaia_id", "ra_deg", "dec_deg", "parallax_mas", "parallax_err_mas", "pmra_mas_yr", "pmra_err_mas_yr",
        "pmdec_mas_yr", "pmdec_err_mas_yr", "ref_epoch", "bp_rp", "astro_corr", "ruwe", "gaia_phot",
    ):
        setattr(rec, attr, getattr(gaia, attr))
    if gaia.has_rv:
        rec.rv_km_s, rec.rv_err_km_s, rec.has_rv = gaia.rv_km_s, gaia.rv_err_km_s, True
        rec.rv_source = gaia.rv_source
    if rec._is_curated():
        rec.mag_abs = 0.0  # V magnitude stays, absolute value follows the new parallax
        rec.source = "Gaia DR3 + Curated"
    else:
        rec.mag_app, rec.mag_abs = gaia.mag_app, gaia.mag_abs
        rec.teff_k = gaia.teff_k
        rec.radius_solar = rec.mass_solar = rec.luminosity_solar = 0.0
        rec.source = "Gaia DR3 + Hipparcos" if rec.hip_id else "Gaia DR3"


class LocalSpaceCatalog:
    """Manages all loaded stars, exoplanets, caching, cross-matching, and vectorized kinematics."""

    def __init__(self, data_dir: Path, cache_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.cache_dir = Path(cache_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.stars: List[StarRecord] = []
        self.star_map: Dict[str, StarRecord] = {}
        self.star_index_map: Dict[str, int] = {}
        self.exoplanets: List[ExoplanetRecord] = []

        # Vectorized arrays (synchronized by _rebuild_arrays)
        self.pos0_gal = np.zeros((0, 3), dtype=np.float64)
        self.vel_gal = np.zeros((0, 3), dtype=np.float64)
        self.colors_rgb = np.zeros((0, 3), dtype=np.float32)
        self.teffs = np.zeros(0, dtype=np.float32)
        self.radii_solar = np.zeros(0, dtype=np.float32)
        self.masses_solar = np.zeros(0, dtype=np.float32)
        self.abs_mags = np.zeros(0, dtype=np.float32)
        self.app_mags = np.zeros(0, dtype=np.float32)
        self.dist0_ly = np.zeros(0, dtype=np.float32)
        self.spectral_idx = np.zeros(0, dtype=np.int8)
        self.has_exo_mask = np.zeros(0, dtype=bool)
        self.exo_counts = np.zeros(0, dtype=np.int16)
        self.has_rv_mask = np.zeros(0, dtype=bool)
        self.has_measured_teff_mask = np.zeros(0, dtype=bool)
        self.luminosities = np.zeros(0, dtype=np.float64)
        self.cmd_mg = np.zeros(0, dtype=np.float64)
        self.cmd_bp_rp = np.zeros(0, dtype=np.float64)
        self.cmd_g_rp = np.zeros(0, dtype=np.float64)
        self.is_famous_mask = np.zeros(0, dtype=bool)
        self.vis_radius_physical = np.zeros(0, dtype=np.float32)
        self.vis_radius_luminosity = np.zeros(0, dtype=np.float32)

        self.max_loaded_distance_ly: float = 200.0
        self.load_all()

    # ------------------------------------------------------------------
    # Loading & saving
    # ------------------------------------------------------------------
    @staticmethod
    def _read_json_any(path: Path):
        if not path.exists():
            return None
        if path.suffix.lower() == ".gz":
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                return json.load(fh)
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _write_json_gz(path: Path, payload) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))

    def load_all(self) -> None:
        """Load bundled base catalog, cached Gaia expansions, custom imports, and exoplanets."""
        merged: Dict[str, StarRecord] = {}
        self._star_aliases: Dict[str, str] = {}
        gaia_lookup: Dict[str, str] = {}
        hip_lookup: Dict[int, str] = {}

        def _ingest_star(s: StarRecord, prefer_existing_names: bool = False) -> None:
            key = None
            if s.star_id in merged:
                key = s.star_id
            elif s.gaia_id and s.gaia_id in gaia_lookup:
                key = gaia_lookup[s.gaia_id]
            elif s.hip_id and s.hip_id in hip_lookup:
                key = hip_lookup[s.hip_id]

            if key is not None:
                ex = merged[key]
                # Merge richer metadata without losing curated names or Gaia kinematics
                if not prefer_existing_names:
                    if s.name and (not ex.name or ex.name.startswith(("Gaia DR3", "HIP "))):
                        ex.name = s.name
                    if s.name_de and not ex.name_de:
                        ex.name_de = s.name_de
                if s.bayer_flamsteed and not ex.bayer_flamsteed:
                    ex.bayer_flamsteed = s.bayer_flamsteed
                if s.gaia_id and not ex.gaia_id:
                    ex.gaia_id = s.gaia_id
                    gaia_lookup[s.gaia_id] = key
                if s.hip_id and not ex.hip_id:
                    ex.hip_id = s.hip_id
                    hip_lookup[s.hip_id] = key
                if s.hd_id and not ex.hd_id:
                    ex.hd_id = s.hd_id
                if s.gj_id and not ex.gj_id:
                    ex.gj_id = s.gj_id
                if s.has_rv and not ex.has_rv:
                    ex.rv_km_s = s.rv_km_s
                    ex.has_rv = True
                if s.parallax_mas > 0 and ex.parallax_mas <= 0:
                    ex.parallax_mas = s.parallax_mas
                    ex.ra_deg = s.ra_deg
                    ex.dec_deg = s.dec_deg
                    ex.pmra_mas_yr = s.pmra_mas_yr
                    ex.pmdec_mas_yr = s.pmdec_mas_yr
                    ex.ref_epoch = s.ref_epoch
                if len(s.spectral_type) > len(ex.spectral_type) and not ex._is_curated():
                    ex.spectral_type = s.spectral_type
                if s.notes_en and not ex.notes_en:
                    ex.notes_en = s.notes_en
                if s.notes_de and not ex.notes_de:
                    ex.notes_de = s.notes_de
                if s.is_famous:
                    ex.is_famous = True
                if s.star_id != key:
                    self._star_aliases[s.star_id] = key
                ex.finalize_derived()
                return

            merged[s.star_id] = s
            if s.gaia_id:
                gaia_lookup[s.gaia_id] = s.star_id
            if s.hip_id:
                hip_lookup[s.hip_id] = s.star_id

        # 0. Sun always at origin
        sun = make_sun_record()
        _ingest_star(sun)

        # 1. Bundled 200-ly base catalog (with fallback to 150-ly / 100-ly files)
        for fname in (
            "local_stars_200ly.json.gz",
            "local_stars_200ly.json",
            "local_stars_150ly.json.gz",
            "local_stars_150ly.json",
            "local_stars_100ly.json.gz",
            "local_stars_100ly.json",
        ):
            p = self.data_dir / fname
            raw = self._read_json_any(p)
            if isinstance(raw, list):
                for item in raw:
                    try:
                        _ingest_star(StarRecord.from_dict(item))
                    except Exception:
                        continue
                break

        base_ids = set(merged)

        # 2. Cached Gaia DR3 expansion (if user downloaded >100 ly or updated)
        for fname in ("gaia_stars.json.gz", "gaia_stars.json"):
            p = self.cache_dir / fname
            raw = self._read_json_any(p)
            if isinstance(raw, list):
                for item in raw:
                    try:
                        _ingest_star(StarRecord.from_dict(item), prefer_existing_names=True)
                    except Exception:
                        continue
                break

        # 3. User custom imported stars
        custom_p = self.cache_dir / "custom_stars.json"
        raw_c = self._read_json_any(custom_p)
        if isinstance(raw_c, list):
            for item in raw_c:
                try:
                    _ingest_star(StarRecord.from_dict(item))
                except Exception:
                    continue

        # Downloads and imports may repeat a bundled star under another identifier
        self._merge_positional_duplicates(merged, base_ids)

        # Enrich known close interacting binaries whose Gaia/Hipparcos rows lack notes or proper designations
        self._enrich_known_binary_metadata(merged)

        # Sort by distance from Sun (Sun first)
        self.stars = sorted(merged.values(), key=lambda s: (0 if s.star_id == "sun" else 1, s.distance_ly))
        self._load_and_link_exoplanets()
        self._rebuild_arrays()

    def _merge_positional_duplicates(self, merged: Dict[str, StarRecord], base_ids: set) -> None:
        """Merge added stars (download / import) into an existing entry of the same star.

        Same star: within 1 arcsec at J2000 (2 arcsec if the parallaxes agree within 20 %), compatible
        magnitudes, and no contradicting Gaia or HIP identifier. Bundled stars are never compared with
        each other (resolved close binaries stay resolved).
        """
        added = [s for k, s in merged.items() if k not in base_ids and s.distance_ly > 0.0]
        if not added:
            return
        others = [s for s in merged.values() if s.distance_ly > 0.0]
        pos = np.array([s.pos0_gal_ly for s in others], dtype=np.float64)
        unit = pos / np.linalg.norm(pos, axis=1)[:, None]
        cell = 5.0 / 206264.8
        grid: Dict[Tuple[int, int, int], List[int]] = {}
        for i, k in enumerate(map(tuple, np.floor(unit / cell).astype(np.int64))):
            grid.setdefault(k, []).append(i)
        near = [(a, b, e) for a in (-1, 0, 1) for b in (-1, 0, 1) for e in (-1, 0, 1)]
        for s in added:
            if s.star_id not in merged:
                continue
            u = np.array(s.pos0_gal_ly) / np.linalg.norm(s.pos0_gal_ly)
            kx, ky, kz = np.floor(u / cell).astype(np.int64)
            best, best_sep = None, 9.9
            for a, b, e in near:
                for i in grid.get((kx + a, ky + b, kz + e), ()):
                    o = others[i]
                    if o is s or o.star_id not in merged:
                        continue
                    if s.gaia_id and o.gaia_id and s.gaia_id != o.gaia_id:
                        continue
                    if s.hip_id and o.hip_id and s.hip_id != o.hip_id:
                        continue
                    sep = float(np.linalg.norm(unit[i] - u)) * 206264.8
                    plx_ok = abs(s.parallax_mas / o.parallax_mas - 1.0) < 0.2 if o.parallax_mas > 0 else False
                    if sep > (2.0 if plx_ok else 1.0) or abs(s.mag_app - o.mag_app) > 2.5 or sep >= best_sep:
                        continue
                    best, best_sep = o, sep
            if best is None:
                continue
            keep, drop = (best, s) if best.star_id in base_ids else (s, best)
            if drop.gaia_id and not keep.gaia_id:
                absorb_gaia_astrometry(keep, drop)
            for attr in ("bayer_flamsteed", "hip_id", "hd_id", "gj_id", "name_de", "notes_en", "notes_de"):
                if not getattr(keep, attr) and getattr(drop, attr):
                    setattr(keep, attr, getattr(drop, attr))
            keep.finalize_derived()
            del merged[drop.star_id]
            self._star_aliases[drop.star_id] = keep.star_id

    @staticmethod
    def _enrich_known_binary_metadata(merged: Dict[str, StarRecord]) -> None:
        """Add published designations/notes for key close interacting binaries present in the catalog."""
        dwd = merged.get("gaia_4591184666354179584")
        if dwd is not None:
            if dwd.name.startswith("Gaia DR3"):
                dwd.name = "WDJ181058.67+311940.94"
                dwd.name_de = "WDJ181058.67+311940.94"
            if not dwd.spectral_type or dwd.spectral_type == "D":
                dwd.spectral_type = "DA + DA (DWD)"
            if dwd.mass_solar < 0.75:
                dwd.mass_solar = 0.834
            if not dwd.notes_en:
                dwd.notes_en = (
                    "Closest known super-Chandrasekhar double white dwarf binary (~160 ly, Munday et al. 2025): "
                    "0.834 M☉ + 0.721 M☉ (1.555 M☉ total), P = 14.24 h. Primary fate: Type Ia SN (~23 Gyr); "
                    "alternative off-center ignition path: Merger-Induced Collapse (MIC) to a neutron star."
                )
            if not dwd.notes_de:
                dwd.notes_de = (
                    "Nächster bekannter Über-Chandrasekhar-Doppel-Weißer-Zwerg (~160 Lj, Munday et al. 2025): "
                    "0,834 M☉ + 0,721 M☉ (gesamt 1,555 M☉), P = 14,24 h. Primäres Schicksal: Typ-Ia-Supernova (~23 Mrd. J.); "
                    "alternativ bei Off-Center-Zündung: Merger-Induced Collapse (MIC) zum Neutronenstern."
                )

        ach = merged.get("hip_7588")
        if ach is not None:
            if not ach.notes_en:
                ach.notes_en = (
                    "Brightest star in Eridanus (~139 ly) and fastest-rotating bright Be star (B3Vp, ~6.0–6.7 M☉), "
                    "orbited by Achernar B (A1–A3V, 2.0 M☉; P = 7.04 yr, a = 7.35 AU, e = 0.726, periastron ~2.0 AU; "
                    "Kervella et al. 2022). Combined mass (~8.0–8.7 M☉) makes it a binary NS progenitor candidate."
                )
            if not ach.notes_de:
                ach.notes_de = (
                    "Hellster Stern im Eridanus (~139 Lj) und extrem schnell rotierender Be-Stern (B3Vp, ~6,0–6,7 M☉) "
                    "mit engem Begleiter Achernar B (A1–A3V, 2,0 M☉; P = 7,04 J., a = 7,35 AE, e = 0,726, Periastron ~2,0 AE; "
                    "Kervella et al. 2022). Gesamtmasse (~8,0–8,7 M☉) qualifiziert das System als Binär-NS-Kandidat."
                )

    def _load_and_link_exoplanets(self) -> None:
        """Load exoplanets (preferring cached live NASA sync + bundled fallback) and link to stars."""
        for s in self.stars:
            s.exoplanets.clear()

        exo_by_name: Dict[str, ExoplanetRecord] = {}
        for path in (
            self.data_dir / "exoplanets_local.json.gz",
            self.data_dir / "exoplanets_local.json",
            self.cache_dir / "exoplanets.json.gz",
            self.cache_dir / "exoplanets.json",
            self.cache_dir / "exoplanets_local.json",
        ):
            raw = self._read_json_any(path)
            if isinstance(raw, list):
                for item in raw:
                    try:
                        rec = ExoplanetRecord.from_dict(item)
                        if rec.planet_name:
                            exo_by_name[rec.planet_name.lower()] = rec
                    except Exception:
                        continue

        # Build fast lookup indices on stars
        by_gaia: Dict[str, StarRecord] = {}
        by_hip: Dict[int, StarRecord] = {}
        by_hd: Dict[str, StarRecord] = {}
        by_name: Dict[str, StarRecord] = {}

        for s in self.stars:
            if s.gaia_id:
                by_gaia[s.gaia_id] = s
            if s.hip_id:
                by_hip[s.hip_id] = s
            if s.hd_id:
                by_hd[_norm_star_name(s.hd_id)] = s
            for cand in (s.name, s.name_de, s.bayer_flamsteed, s.gj_id):
                nc = _norm_star_name(cand)
                if nc:
                    by_name[nc] = s
                    # Also index base name without component A/B if unambiguous
                    if nc.endswith(" a") and nc[:-2] not in by_name:
                        by_name[nc[:-2]] = s

        # Coordinate array for fallback matching (within 20 arcsec and 12 % distance)
        ra_rad = np.deg2rad([s.ra_deg for s in self.stars])
        dec_rad = np.deg2rad([s.dec_deg for s in self.stars])
        ux = np.cos(dec_rad) * np.cos(ra_rad)
        uy = np.cos(dec_rad) * np.sin(ra_rad)
        uz = np.sin(dec_rad)
        dists = np.array([s.distance_ly for s in self.stars], dtype=np.float64)

        linked_exoplanets: List[ExoplanetRecord] = []
        for ex in exo_by_name.values():
            host_star: Optional[StarRecord] = None
            if ex.gaia_id and ex.gaia_id in by_gaia:
                host_star = by_gaia[ex.gaia_id]
            elif ex.hip_id and ex.hip_id in by_hip:
                host_star = by_hip[ex.hip_id]
            elif ex.hd_name and _norm_star_name(ex.hd_name) in by_hd:
                host_star = by_hd[_norm_star_name(ex.hd_name)]
            else:
                nh = _norm_star_name(ex.host_name)
                if nh in by_name:
                    host_star = by_name[nh]
                elif ex.distance_ly > 0.5 and (ex.ra_deg != 0.0 or ex.dec_deg != 0.0):
                    # Angular proximity match (< 20 arcsec) + distance agreement
                    er = math.radians(ex.ra_deg)
                    ed = math.radians(ex.dec_deg)
                    ex_x = math.cos(ed) * math.cos(er)
                    ex_y = math.cos(ed) * math.sin(er)
                    ex_z = math.sin(ed)
                    dots = ux * ex_x + uy * ex_y + uz * ex_z
                    # cos(20 arcsec) = 0.9999999953
                    cand_idx = np.where((dots > 0.9999999953) & (np.abs(dists - ex.distance_ly) < max(2.5, ex.distance_ly * 0.12)))[0]
                    if cand_idx.size > 0:
                        best = int(cand_idx[np.argmax(dots[cand_idx])])
                        host_star = self.stars[best]

            if host_star is not None:
                ex.host_star_id = host_star.star_id
                ex.distance_ly = host_star.distance_ly  # one distance per system: that of the host star
                host_star.exoplanets.append(ex)
                linked_exoplanets.append(ex)

        for s in self.stars:
            if s.exoplanets:
                s.exoplanets.sort(key=lambda p: (p.semi_major_axis_au or 9999.0, p.orbital_period_days or 999999.0, p.planet_name))

        self.exoplanets = sorted(linked_exoplanets, key=lambda p: (p.distance_ly, p.host_name, p.planet_name))

    def _rebuild_arrays(self) -> None:
        n = len(self.stars)
        self.star_map = {s.star_id: s for s in self.stars}
        self.star_index_map = {s.star_id: i for i, s in enumerate(self.stars)}
        for alias, key in getattr(self, "_star_aliases", {}).items():
            key = self._star_aliases.get(key, key)
            if alias not in self.star_map and key in self.star_map:
                self.star_map[alias] = self.star_map[key]
                self.star_index_map[alias] = self.star_index_map[key]

        self.pos0_gal = np.empty((n, 3), dtype=np.float64)
        self.vel_gal = np.empty((n, 3), dtype=np.float64)
        self.colors_rgb = np.empty((n, 3), dtype=np.float32)
        self.teffs = np.empty(n, dtype=np.float32)
        self.radii_solar = np.empty(n, dtype=np.float32)
        self.masses_solar = np.empty(n, dtype=np.float32)
        self.abs_mags = np.empty(n, dtype=np.float32)
        self.app_mags = np.empty(n, dtype=np.float32)
        self.dist0_ly = np.empty(n, dtype=np.float32)
        self.spectral_idx = np.empty(n, dtype=np.int8)
        self.has_exo_mask = np.zeros(n, dtype=bool)
        self.exo_counts = np.zeros(n, dtype=np.int16)
        self.has_rv_mask = np.zeros(n, dtype=bool)
        self.has_measured_teff_mask = np.zeros(n, dtype=bool)
        self.luminosities = np.empty(n, dtype=np.float64)
        # Observed colour-magnitude diagram: M_G and clean Gaia colours (NaN = not measured or rejected)
        self.cmd_mg = np.full(n, np.nan, dtype=np.float64)
        self.cmd_bp_rp = np.full(n, np.nan, dtype=np.float64)
        self.cmd_g_rp = np.full(n, np.nan, dtype=np.float64)
        self.is_famous_mask = np.zeros(n, dtype=bool)
        self.vis_radius_physical = np.empty(n, dtype=np.float32)
        self.vis_radius_luminosity = np.empty(n, dtype=np.float32)

        max_d = 100.0
        for i, s in enumerate(self.stars):
            self.pos0_gal[i] = s.pos0_gal_ly
            self.vel_gal[i] = s.vel_gal_kms
            self.colors_rgb[i] = s.color_rgb
            self.teffs[i] = s.teff_k
            self.radii_solar[i] = s.radius_solar
            self.masses_solar[i] = s.mass_solar
            self.abs_mags[i] = s.mag_abs
            self.app_mags[i] = s.mag_app
            self.dist0_ly[i] = s.distance_ly
            self.spectral_idx[i] = SPECTRAL_TO_IDX.get(s.spectral_class, 4)
            ec = len(s.exoplanets)
            self.exo_counts[i] = ec
            self.has_exo_mask[i] = ec > 0
            self.has_rv_mask[i] = s.has_rv
            self.has_measured_teff_mask[i] = s.star_id == "sun" or s._is_curated() or s.teff_from_color
            self.luminosities[i] = s.luminosity_solar
            if s.star_id == "sun":  # Gaia passbands: Casagrande & VandenBerg (2018)
                self.cmd_mg[i], self.cmd_bp_rp[i], self.cmd_g_rp[i] = 4.67, 0.82, 0.49
            elif s.gaia_id and s.parallax_mas > 0.0:
                bp_q, rp_ok = s.photometry_quality()
                if s.gaia_phot is not None and s.gaia_phot[0] is not None:
                    self.cmd_mg[i] = s.gaia_phot[0] + 5.0 * math.log10(s.parallax_mas / 100.0)
                elif s.source.startswith("Gaia DR3") and not s._is_curated():
                    self.cmd_mg[i] = s.mag_abs
                if bp_q == 2 and math.isfinite(self.cmd_mg[i]):
                    self.cmd_bp_rp[i] = s.bp_rp
                if rp_ok:
                    self.cmd_g_rp[i] = s.gaia_phot[0] - s.gaia_phot[2]
            self.is_famous_mask[i] = s.is_famous
            self.vis_radius_physical[i] = compute_visual_radius_ly(
                s.radius_solar, s.mag_abs, s.spectral_class, "radius"
            )
            self.vis_radius_luminosity[i] = compute_visual_radius_ly(
                s.radius_solar, s.mag_abs, s.spectral_class, "luminosity"
            )
            if s.distance_ly > max_d:
                max_d = s.distance_ly

        self.max_loaded_distance_ly = math.ceil(max_d / 10.0) * 10.0

    # ------------------------------------------------------------------
    # Dynamic expansion / persistence helpers
    # ------------------------------------------------------------------
    def merge_and_save_gaia_stars(self, new_stars: Sequence[StarRecord], replace_cache: bool = False) -> int:
        """Persist newly fetched Gaia DR3 stars to cache/gaia_stars.json.gz and reload catalog."""
        cache_file = self.cache_dir / "gaia_stars.json.gz"
        existing: Dict[str, Dict] = {}
        if not replace_cache:
            raw = self._read_json_any(cache_file)
            if isinstance(raw, list):
                for item in raw:
                    sid = str(item.get("star_id") or "")
                    if sid:
                        existing[sid] = item

        added = 0
        for s in new_stars:
            if s.star_id not in existing:
                added += 1
            existing[s.star_id] = s.to_dict()

        self._write_json_gz(cache_file, list(existing.values()))
        self.load_all()
        return added

    def add_custom_stars(self, new_stars: Sequence[StarRecord]) -> int:
        """Append user-imported or single-queried stars to cache/custom_stars.json and reload."""
        custom_file = self.cache_dir / "custom_stars.json"
        existing: Dict[str, Dict] = {}
        raw = self._read_json_any(custom_file)
        if isinstance(raw, list):
            for item in raw:
                sid = str(item.get("star_id") or "")
                if sid:
                    existing[sid] = item

        added = 0
        for s in new_stars:
            if s.star_id not in existing:
                added += 1
            existing[s.star_id] = s.to_dict()

        custom_file.write_text(json.dumps(list(existing.values()), indent=2, ensure_ascii=False), encoding="utf-8")
        self.load_all()
        return added

    def _append_download_log(self, log_filename: str, entry: Dict) -> Path:
        """Append a structured UTC-timestamped download record to a JSON log file in cache/."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.cache_dir / log_filename
        entries: List[Dict] = []
        if log_path.exists():
            try:
                existing = json.loads(log_path.read_text(encoding="utf-8"))
                if isinstance(existing, list):
                    entries = existing
                elif isinstance(existing, dict):
                    entries = [existing]
            except Exception:
                entries = []
        entries.append(entry)
        log_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")
        return log_path

    def log_gaia_download(
        self,
        *,
        download_type: str,
        stars_downloaded: int,
        stars_newly_cached: int,
        stars_with_rv: int,
        query_params: Dict,
        quality_filter_applied: bool = True,
        target_file: Optional[Path] = None,
    ) -> Path:
        """Record a Gaia DR3 / SIMBAD star catalog download with UTC date & time in JSON."""
        now_utc = datetime.now(timezone.utc)
        entry = {
            "timestamp_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "date_utc": now_utc.strftime("%Y-%m-%d"),
            "time_utc": now_utc.strftime("%H:%M:%S"),
            "download_type": download_type,
            "quality_filter_applied": bool(quality_filter_applied),
            "query_params": query_params,
            "stars_downloaded": int(stars_downloaded),
            "stars_newly_cached": int(stars_newly_cached),
            "stars_with_rv": int(stars_with_rv),
            "total_catalog_stars": len(self.stars),
            "catalog_max_distance_ly": float(self.max_loaded_distance_ly),
            "target_file": str(target_file or (self.cache_dir / "gaia_stars.json.gz")),
        }
        return self._append_download_log("gaia_download_log.json", entry)

    def save_exoplanets_cache(
        self,
        records: Sequence[ExoplanetRecord],
        *,
        max_distance_ly: Optional[float] = None,
    ) -> Tuple[int, Optional[Path], Path]:
        """Back up previous exoplanets_local.json (UTC timestamped), save new JSON, log download, and re-link.

        Returns ``(linked_count, backup_path, log_path)``.
        """
        now_utc = datetime.now(timezone.utc)
        ts_utc = now_utc.strftime("%Y-%m-%d_%H-%M-%S")

        # Prefer data_dir/exoplanets_local.json (falling back to cache_dir if data_dir is read-only)
        target_dir = self.data_dir
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            probe = target_dir / ".write_probe.tmp"
            probe.write_text("", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except Exception:
            target_dir = self.cache_dir
            target_dir.mkdir(parents=True, exist_ok=True)

        target_file = target_dir / "exoplanets_local.json"
        backup_file = target_dir / f"exoplanets_local_replaced_on_{ts_utc}.json"
        created_backup: Optional[Path] = None

        # Copy previous exoplanets_local.json (or decompress bundled .json.gz on first update) BEFORE overwriting
        if target_file.exists():
            shutil.copy2(target_file, backup_file)
            created_backup = backup_file
        else:
            for prev_cand in (
                self.cache_dir / "exoplanets_local.json",
                self.cache_dir / "exoplanets.json",
                self.cache_dir / "exoplanets.json.gz",
                self.data_dir / "exoplanets_local.json.gz",
            ):
                if prev_cand.exists():
                    prev_data = self._read_json_any(prev_cand)
                    if prev_data is not None:
                        backup_file.write_text(
                            json.dumps(prev_data, indent=2, ensure_ascii=False),
                            encoding="utf-8",
                        )
                        created_backup = backup_file
                        break

        payload = [r.to_dict() for r in records]
        target_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        # Remove older legacy cache copies so the newly written exoplanets_local.json is authoritative
        for stale in (self.cache_dir / "exoplanets.json.gz", self.cache_dir / "exoplanets.json"):
            if stale.exists():
                try:
                    stale.unlink()
                except Exception:
                    pass
        if target_dir == self.data_dir:
            stale_cache_local = self.cache_dir / "exoplanets_local.json"
            if stale_cache_local.exists():
                try:
                    stale_cache_local.unlink()
                except Exception:
                    pass

        self._load_and_link_exoplanets()
        self._rebuild_arrays()

        log_entry = {
            "timestamp_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "date_utc": now_utc.strftime("%Y-%m-%d"),
            "time_utc": now_utc.strftime("%H:%M:%S"),
            "source": "NASA Exoplanet Archive (pscomppars)",
            "max_distance_ly": float(max_distance_ly) if max_distance_ly is not None else None,
            "planets_downloaded": len(records),
            "planets_linked": len(self.exoplanets),
            "host_stars_linked": int(self.has_exo_mask.sum()),
            "saved_file": str(target_file),
            "backup_file": str(created_backup) if created_backup is not None else None,
        }
        log_path = self._append_download_log("exoplanet_download_log.json", log_entry)
        return len(self.exoplanets), created_backup, log_path

    def reset_gaia_cache(self) -> None:
        """Remove cached Gaia expansion to revert cleanly to the bundled 200 ly catalog."""
        for fname in ("gaia_stars.json.gz", "gaia_stars.json"):
            p = self.cache_dir / fname
            if p.exists():
                p.unlink()
        self.load_all()

    # ------------------------------------------------------------------
    # Vectorized kinematics queries for the 3D engine
    # ------------------------------------------------------------------
    def compute_positions_at_year(self, year: float, mode: str = "linear") -> Tuple[np.ndarray, np.ndarray]:
        """Return (pos_gl (N, 3) float64, pos_gal (N, 3) float64) for all stars at epoch `year`."""
        dt = float(year) - 2000.0
        pos_gal = propagate_positions_gal(self.pos0_gal, self.vel_gal, dt, mode=mode)
        pos_gl = galactic_to_gl(pos_gal)
        return pos_gl, pos_gal

    def compute_star_trail_gl(
        self,
        star_indices: np.ndarray,
        center_year: float,
        half_span_years: float,
        steps: int = 32,
        mode: str = "linear",
    ) -> np.ndarray:
        """Return (M, steps, 3) float32 OpenGL trail vertices for the specified star indices."""
        if star_indices.size == 0 or steps < 2:
            return np.zeros((0, 0, 3), dtype=np.float32)

        p0 = self.pos0_gal[star_indices]
        v0 = self.vel_gal[star_indices]
        ts = np.linspace(center_year - half_span_years, center_year + half_span_years, steps)
        out = np.empty((len(star_indices), steps, 3), dtype=np.float32)
        for k, yr in enumerate(ts):
            pg = propagate_positions_gal(p0, v0, float(yr) - 2000.0, mode=mode)
            out[:, k, :] = galactic_to_gl(pg).astype(np.float32)
        return out
