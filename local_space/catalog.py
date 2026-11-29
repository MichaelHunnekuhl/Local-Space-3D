"""Star & exoplanet catalog model, caching, cross-matching, and vectorized kinematics arrays."""

from __future__ import annotations

import gzip
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np

from .astrometry import (
    PC_TO_LY,
    SPECTRAL_CLASSES,
    compute_closest_approach,
    compute_visual_radius_ly,
    estimate_stellar_parameters,
    galactic_to_gl,
    icrs_astrometry_to_galactic,
    is_giant_luminosity_class,
    propagate_positions_gal,
    teff_to_rgb,
)

SPECTRAL_TO_IDX: Dict[str, int] = {ch: i for i, ch in enumerate(SPECTRAL_CLASSES)}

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
    distance_ly: float = 0.0
    pmra_mas_yr: float = 0.0
    pmdec_mas_yr: float = 0.0
    rv_km_s: float = 0.0
    has_rv: bool = False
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
    exoplanets: List[ExoplanetRecord] = field(default_factory=list)

    def display_name(self, lang: str = "de") -> str:
        if lang == "de" and self.name_de:
            return self.name_de
        return self.name

    @property
    def speed_kms(self) -> float:
        vx, vy, vz = self.vel_gal_kms
        return math.sqrt(vx * vx + vy * vy + vz * vz)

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

        is_gaia_g = (self.bp_rp is not None) and ("Curated" not in self.source) and ("Hipparcos" != self.source)
        t, lum, rad, mass, sp_cls = estimate_stellar_parameters(
            abs_mag=self.mag_abs,
            teff_k=self.teff_k if self.teff_k > 200 else None,
            bp_rp=self.bp_rp,
            bv=self.bv,
            spectral_type=self.spectral_type,
            radius_solar=self.radius_solar if self.radius_solar > 0 else None,
            luminosity_solar=self.luminosity_solar if self.luminosity_solar > 0 else None,
            mass_solar=self.mass_solar if self.mass_solar > 0 else None,
            is_gaia_g=is_gaia_g,
        )
        self.teff_k = t
        self.luminosity_solar = lum
        self.radius_solar = rad
        self.mass_solar = mass
        self.spectral_class = sp_cls
        if not self.spectral_type:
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
            "pmra_mas_yr": round(self.pmra_mas_yr, 3),
            "pmdec_mas_yr": round(self.pmdec_mas_yr, 3),
            "rv_km_s": round(self.rv_km_s, 3),
            "has_rv": self.has_rv,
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
            pmra_mas_yr=_opt_f("pmra_mas_yr") or 0.0,
            pmdec_mas_yr=_opt_f("pmdec_mas_yr") or 0.0,
            rv_km_s=_opt_f("rv_km_s") or 0.0,
            has_rv=bool(d.get("has_rv", False)),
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
        if rec.gaia_id and rec.gaia_id in KNOWN_SPECIAL_BY_GAIA:
            ov = KNOWN_SPECIAL_BY_GAIA[rec.gaia_id]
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
        notes_en="Our home star at the origin of the local interstellar coordinate system (8 planets, 5 dwarf planets).",
        notes_de="Unser Heimatstern im Ursprung des lokalen interstellaren Koordinatensystems (8 Planeten, 5 Zwergplaneten).",
        is_famous=True,
    )
    sun.finalize_derived()
    return sun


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
        self.radii_solar = np.zeros(0, dtype=np.float32)
        self.abs_mags = np.zeros(0, dtype=np.float32)
        self.app_mags = np.zeros(0, dtype=np.float32)
        self.dist0_ly = np.zeros(0, dtype=np.float32)
        self.spectral_idx = np.zeros(0, dtype=np.int8)
        self.has_exo_mask = np.zeros(0, dtype=bool)
        self.exo_counts = np.zeros(0, dtype=np.int16)
        self.has_rv_mask = np.zeros(0, dtype=bool)
        self.is_famous_mask = np.zeros(0, dtype=bool)
        self.vis_radius_physical = np.zeros(0, dtype=np.float32)
        self.vis_radius_luminosity = np.zeros(0, dtype=np.float32)

        self.max_loaded_distance_ly: float = 150.0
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
                if s.spectral_type and len(s.spectral_type) > len(ex.spectral_type):
                    ex.spectral_type = s.spectral_type
                if s.notes_en and not ex.notes_en:
                    ex.notes_en = s.notes_en
                if s.notes_de and not ex.notes_de:
                    ex.notes_de = s.notes_de
                if s.is_famous:
                    ex.is_famous = True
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

        # 1. Bundled 150-ly base catalog (with fallback to legacy 100-ly file)
        for fname in (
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

        # Sort by distance from Sun (Sun first)
        self.stars = sorted(merged.values(), key=lambda s: (0 if s.star_id == "sun" else 1, s.distance_ly))
        self._load_and_link_exoplanets()
        self._rebuild_arrays()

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

        # Coordinate array for fallback matching (within 15 arcsec and 8% distance)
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
                    # Angular proximity match (< 18 arcsec) + distance agreement
                    er = math.radians(ex.ra_deg)
                    ed = math.radians(ex.dec_deg)
                    ex_x = math.cos(ed) * math.cos(er)
                    ex_y = math.cos(ed) * math.sin(er)
                    ex_z = math.sin(ed)
                    dots = ux * ex_x + uy * ex_y + uz * ex_z
                    # cos(20 arcsec) = 0.9999999953
                    cand_idx = np.where((dots > 0.99999995) & (np.abs(dists - ex.distance_ly) < max(2.5, ex.distance_ly * 0.12)))[0]
                    if cand_idx.size > 0:
                        best = int(cand_idx[np.argmax(dots[cand_idx])])
                        host_star = self.stars[best]

            if host_star is not None:
                ex.host_star_id = host_star.star_id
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

        self.pos0_gal = np.empty((n, 3), dtype=np.float64)
        self.vel_gal = np.empty((n, 3), dtype=np.float64)
        self.colors_rgb = np.empty((n, 3), dtype=np.float32)
        self.radii_solar = np.empty(n, dtype=np.float32)
        self.abs_mags = np.empty(n, dtype=np.float32)
        self.app_mags = np.empty(n, dtype=np.float32)
        self.dist0_ly = np.empty(n, dtype=np.float32)
        self.spectral_idx = np.empty(n, dtype=np.int8)
        self.has_exo_mask = np.zeros(n, dtype=bool)
        self.exo_counts = np.zeros(n, dtype=np.int16)
        self.has_rv_mask = np.zeros(n, dtype=bool)
        self.is_famous_mask = np.zeros(n, dtype=bool)
        self.vis_radius_physical = np.empty(n, dtype=np.float32)
        self.vis_radius_luminosity = np.empty(n, dtype=np.float32)

        max_d = 100.0
        for i, s in enumerate(self.stars):
            self.pos0_gal[i] = s.pos0_gal_ly
            self.vel_gal[i] = s.vel_gal_kms
            self.colors_rgb[i] = s.color_rgb
            self.radii_solar[i] = s.radius_solar
            self.abs_mags[i] = s.mag_abs
            self.app_mags[i] = s.mag_app
            self.dist0_ly[i] = s.distance_ly
            self.spectral_idx[i] = SPECTRAL_TO_IDX.get(s.spectral_class, 4)
            ec = len(s.exoplanets)
            self.exo_counts[i] = ec
            self.has_exo_mask[i] = ec > 0
            self.has_rv_mask[i] = s.has_rv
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

    def save_exoplanets_cache(self, records: Sequence[ExoplanetRecord]) -> int:
        """Save fetched NASA Exoplanet Archive records to cache/exoplanets.json.gz and re-link."""
        cache_file = self.cache_dir / "exoplanets.json.gz"
        payload = [r.to_dict() for r in records]
        self._write_json_gz(cache_file, payload)
        self._load_and_link_exoplanets()
        self._rebuild_arrays()
        return len(self.exoplanets)

    def reset_gaia_cache(self) -> None:
        """Remove cached Gaia expansion to revert cleanly to the bundled 100 ly catalog."""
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
