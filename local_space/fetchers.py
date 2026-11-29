"""Live astronomical data fetchers: ESA Gaia DR3 TAP, NASA Exoplanet Archive TAP, SIMBAD & CSV/JSON import.

Uses Python's standard urllib.request with the Windows system SSL trust store so corporate/AV
root certificates work seamlessly without external certificate overrides.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from .astrometry import PC_TO_LY
from .catalog import ExoplanetRecord, StarRecord, _extract_gaia_digits, _extract_hip_int

# Official Gaia DR3 TAP endpoints with automatic failover
# Tuple: (label, url, table, col_map_dict, plx_col, plx_snr_expr, mag_col, rv_col, pmra_col, pmdec_col)
GAIA_TAP_MIRRORS = [
    (
        "NOIRLab Astro Data Lab (Gaia DR3)",
        "https://datalab.noirlab.edu/tap/sync",
        "gaia_dr3.gaia_source",
        "source_id, ra, dec, parallax, parallax_over_error, pmra, pmdec, radial_velocity, phot_g_mean_mag, bp_rp, teff_gspphot",
        "parallax",
    ),
    (
        "ESA Gaia DR3 Archive",
        "https://gea.esac.esa.int/tap-server/tap/sync",
        "gaiadr3.gaia_source",
        "source_id, ra, dec, parallax, parallax_over_error, pmra, pmdec, radial_velocity, phot_g_mean_mag, bp_rp, teff_gspphot",
        "parallax",
    ),
    (
        "CDS VizieR Gaia DR3 (Strasbourg)",
        "https://tapvizier.cds.unistra.fr/TAPVizieR/tap/sync",
        '"I/355/gaiadr3"',
        'Source AS source_id, RA_ICRS AS ra, DE_ICRS AS dec, Plx AS parallax, RPlx AS parallax_over_error, pmRA AS pmra, pmDE AS pmdec, RV AS radial_velocity, Gmag AS phot_g_mean_mag, "BP-RP" AS bp_rp, Teff AS teff_gspphot',
        "Plx",
    ),
]
GAIA_TAP_URL = GAIA_TAP_MIRRORS[0][1]
NASA_EXO_TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
SIMBAD_TAP_URL = "https://simbad.cds.unistra.fr/simbad/sim-tap/sync"

_USER_AGENT = "LocalSpace3D-PySide6/1.0 (educational astronomy simulation)"


def _http_post_text(url: str, params: dict, timeout: int = 60) -> str:
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": _USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json, text/csv, */*",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _http_get_text(url: str, params: dict, timeout: int = 60) -> str:
    full_url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        full_url,
        headers={"User-Agent": _USER_AGENT, "Accept": "application/json, text/csv, */*"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _safe_float(val) -> Optional[float]:
    if val is None or val == "" or str(val).lower() in ("null", "nan", "none"):
        return None
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def fetch_gaia_dr3_stars(
    max_distance_ly: float = 100.0,
    max_mag_g: float = 15.0,
    only_with_rv: bool = False,
    max_rows: int = 12000,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> List[StarRecord]:
    """Query official Gaia DR3 TAP archives (indexed parallax scan + client-side quality filter)."""
    max_dist_pc = max(1.0, float(max_distance_ly) / PC_TO_LY)
    min_parallax_mas = 1000.0 / max_dist_pc
    # Fetch slightly more raw rows because we filter SNR >= 5, valid PM, mag, and optional RV locally
    raw_top_n = max(500, min(60000, int(max_rows * 2)))

    text: Optional[str] = None
    last_err = ""
    used_mirror = "Gaia DR3"

    for label, url, table, cols, plx_c in GAIA_TAP_MIRRORS:
        # Pure indexed parallax range query avoids slow full-table scans on 1.8B-row Gaia tables!
        adql = (
            f"SELECT TOP {raw_top_n} {cols} "
            f"FROM {table} "
            f"WHERE {plx_c} >= {min_parallax_mas:.5f} AND {plx_c} <= 800.0"
        )
        if progress_cb:
            progress_cb(f"{label}: query (<= {max_distance_ly:.0f} ly, G <= {max_mag_g:.1f})...")
        try:
            resp_txt = _http_post_text(
                url,
                {
                    "REQUEST": "doQuery",
                    "LANG": "ADQL",
                    "FORMAT": "csv",
                    "QUERY": adql,
                },
                timeout=90,
            )
            head = resp_txt.lstrip()[:120].lower()
            if not head or head.startswith("<!doctype") or head.startswith("<html") or head.startswith("<?xml") or head.startswith("<votable"):
                last_err = f"{label} returned non-CSV response"
                continue
            first_line = resp_txt.splitlines()[0].lower() if resp_txt else ""
            if "source_id" not in first_line or "parallax" not in first_line:
                last_err = f"{label} unexpected CSV header: {first_line[:80]}"
                continue
            text = resp_txt
            used_mirror = label
            break
        except Exception as exc:
            last_err = f"{label}: {exc}"
            continue

    if text is None:
        raise RuntimeError(f"All Gaia DR3 TAP mirrors failed. Last error: {last_err}")

    if progress_cb:
        progress_cb(f"Parsing & filtering Gaia DR3 astrometry from {used_mirror}...")

    reader = csv.DictReader(io.StringIO(text))
    stars: List[StarRecord] = []
    for row in reader:
        lrow = {str(k).strip().lower(): v for k, v in row.items() if k}
        sid = _extract_gaia_digits(lrow.get("source_id", ""))
        plx = _safe_float(lrow.get("parallax"))
        plx_snr = _safe_float(lrow.get("parallax_over_error"))
        ra = _safe_float(lrow.get("ra"))
        dec = _safe_float(lrow.get("dec"))
        pmra = _safe_float(lrow.get("pmra"))
        pmdec = _safe_float(lrow.get("pmdec"))
        gmag = _safe_float(lrow.get("phot_g_mean_mag"))

        if not sid or plx is None or plx < min_parallax_mas or plx > 800.0:
            continue
        if plx_snr is None or plx_snr < 5.0:
            continue
        if ra is None or dec is None or pmra is None or pmdec is None:
            continue
        if gmag is None or gmag > float(max_mag_g):
            continue

        rv = _safe_float(lrow.get("radial_velocity"))
        if only_with_rv and rv is None:
            continue

        bp_rp = _safe_float(lrow.get("bp_rp"))
        teff = _safe_float(lrow.get("teff_gspphot")) or 0.0
        rad_s = _safe_float(lrow.get("radius_gspphot")) or 0.0

        dist_pc = 1000.0 / plx
        abs_mag = gmag - 5.0 * (math.log10(dist_pc) - 1.0)

        rec = StarRecord(
            star_id=f"gaia_{sid}",
            name=f"Gaia DR3 {sid}",
            gaia_id=sid,
            ra_deg=ra,
            dec_deg=dec,
            parallax_mas=plx,
            pmra_mas_yr=pmra,
            pmdec_mas_yr=pmdec,
            rv_km_s=rv if rv is not None else 0.0,
            has_rv=rv is not None,
            ref_epoch=2016.0,
            mag_app=gmag,
            mag_abs=abs_mag,
            bp_rp=bp_rp,
            teff_k=teff,
            radius_solar=rad_s,
            source="Gaia DR3",
        )
        rec.finalize_derived()
        stars.append(rec)

    # Sort nearest-first and cap at max_rows
    stars.sort(key=lambda s: s.distance_ly)
    return stars[: int(max_rows)]


def fetch_nasa_exoplanets(
    max_distance_ly: float = 250.0,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> List[ExoplanetRecord]:
    """Query NASA Exoplanet Archive (pscomppars) for all confirmed exoplanets within max_distance_ly."""
    max_pc = max(1.0, float(max_distance_ly) / PC_TO_LY)
    adql = (
        "SELECT pl_name, hostname, gaia_dr2_id AS gaia_id, hip_name, hd_name, sy_dist, ra, dec, "
        "pl_orbper, pl_orbsmax, pl_orbeccen, pl_rade, pl_radj, pl_bmasse, pl_bmassj, "
        "pl_eqt, pl_insol, disc_year, discoverymethod, disc_facility "
        "FROM pscomppars "
        f"WHERE sy_dist IS NOT NULL AND sy_dist > 0 AND sy_dist <= {max_pc:.3f} "
        "ORDER BY sy_dist ASC"
    )

    if progress_cb:
        progress_cb(f"Querying NASA Exoplanet Archive (<= {max_distance_ly:.0f} ly)...")

    text = _http_get_text(
        NASA_EXO_TAP_URL,
        {"query": adql, "format": "json"},
        timeout=60,
    )
    rows = json.loads(text)
    out: List[ExoplanetRecord] = []
    for r in rows:
        pl_name = str(r.get("pl_name") or "").strip()
        host = str(r.get("hostname") or "").strip()
        sy_dist_pc = _safe_float(r.get("sy_dist"))
        if not pl_name or not host or sy_dist_pc is None:
            continue
        rec = ExoplanetRecord(
            planet_name=pl_name,
            host_name=host,
            gaia_id=_extract_gaia_digits(str(r.get("gaia_id") or "")),
            hip_id=_extract_hip_int(r.get("hip_name")),
            hd_name=str(r.get("hd_name") or "").strip(),
            distance_ly=sy_dist_pc * PC_TO_LY,
            ra_deg=_safe_float(r.get("ra")) or 0.0,
            dec_deg=_safe_float(r.get("dec")) or 0.0,
            orbital_period_days=_safe_float(r.get("pl_orbper")),
            semi_major_axis_au=_safe_float(r.get("pl_orbsmax")),
            eccentricity=_safe_float(r.get("pl_orbeccen")),
            radius_earth=_safe_float(r.get("pl_rade")),
            radius_jupiter=_safe_float(r.get("pl_radj")),
            mass_earth=_safe_float(r.get("pl_bmasse")),
            mass_jupiter=_safe_float(r.get("pl_bmassj")),
            eq_temp_k=_safe_float(r.get("pl_eqt")),
            insolation_earth=_safe_float(r.get("pl_insol")),
            discovery_year=int(r["disc_year"]) if r.get("disc_year") is not None else None,
            discovery_method=str(r.get("discoverymethod") or "").strip(),
            discovery_facility=str(r.get("disc_facility") or "").strip(),
        )
        out.append(rec)
    return out


def fetch_single_star_by_name(query_name: str) -> Optional[StarRecord]:
    """Resolve a single star by common name, HIP, HD, GJ, or Gaia DR3 ID via SIMBAD TAP / Gaia TAP."""
    q = (query_name or "").strip()
    if not q:
        return None

    # Direct Gaia DR3 numeric ID query (with mirror failover)
    gaia_digits = _extract_gaia_digits(q)
    if gaia_digits and (q.isdigit() or "gaia" in q.lower()):
        for _label, url, table, cols, _plx_c in GAIA_TAP_MIRRORS:
            id_col = "Source" if "vizier" in url else "source_id"
            adql = f"SELECT TOP 1 {cols} FROM {table} WHERE {id_col} = {gaia_digits}"
            try:
                text = _http_post_text(
                    url,
                    {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql},
                    timeout=30,
                )
                head = text.lstrip()[:60].lower()
                if head.startswith(("<!doctype", "<html", "<?xml", "<votable")):
                    continue
                rows = list(csv.DictReader(io.StringIO(text)))
                if rows:
                    row = {str(k).strip().lower(): v for k, v in rows[0].items() if k}
                    plx = _safe_float(row.get("parallax"))
                    ra = _safe_float(row.get("ra"))
                    dec = _safe_float(row.get("dec"))
                    if plx and plx > 0 and ra is not None and dec is not None:
                        rv = _safe_float(row.get("radial_velocity"))
                        gmag = _safe_float(row.get("phot_g_mean_mag")) or 10.0
                        dist_pc = 1000.0 / plx
                        rec = StarRecord(
                            star_id=f"gaia_{gaia_digits}",
                            name=f"Gaia DR3 {gaia_digits}",
                            gaia_id=gaia_digits,
                            ra_deg=ra,
                            dec_deg=dec,
                            parallax_mas=plx,
                            pmra_mas_yr=_safe_float(row.get("pmra")) or 0.0,
                            pmdec_mas_yr=_safe_float(row.get("pmdec")) or 0.0,
                            rv_km_s=rv if rv is not None else 0.0,
                            has_rv=rv is not None,
                            ref_epoch=2016.0,
                            mag_app=gmag,
                            mag_abs=gmag - 5.0 * (math.log10(dist_pc) - 1.0),
                            bp_rp=_safe_float(row.get("bp_rp")),
                            teff_k=_safe_float(row.get("teff_gspphot")) or 0.0,
                            radius_solar=_safe_float(row.get("radius_gspphot")) or 0.0,
                            source="Gaia DR3",
                        )
                        rec.finalize_derived()
                        return rec
            except Exception:
                continue

    # Query SIMBAD TAP by identifier (with CDS Sesame + Gaia cone fallback)
    safe_q = q.replace("'", "''")
    adql = (
        "SELECT TOP 1 b.main_id, b.ra, b.dec, b.plx_value, b.pmra, b.pmdec, b.rvz_radvel, "
        "b.sp_type, f.V, f.B "
        "FROM ident AS i "
        "JOIN basic AS b ON i.oidref = b.oid "
        "LEFT JOIN allfluxes AS f ON f.oidref = b.oid "
        f"WHERE i.id = '{safe_q}'"
    )
    try:
        text = _http_post_text(
            SIMBAD_TAP_URL,
            {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "json", "QUERY": adql},
            timeout=25,
        )
        payload = json.loads(text)
        data = payload.get("data") or []
    except Exception:
        data = []

    if data:
        row = data[0]
        main_id = str(row[0] or q).strip()
        ra = _safe_float(row[1])
        dec = _safe_float(row[2])
        plx = _safe_float(row[3])
        if ra is not None and dec is not None and plx is not None and plx > 0:
            pmra = _safe_float(row[4]) or 0.0
            pmdec = _safe_float(row[5]) or 0.0
            rv = _safe_float(row[6])
            sp_type = str(row[7] or "").strip()
            vmag = _safe_float(row[8])
            bmag = _safe_float(row[9])
            bv = (bmag - vmag) if (bmag is not None and vmag is not None) else None
            mag_app = vmag if vmag is not None else 10.0
            dist_pc = 1000.0 / plx
            rec = StarRecord(
                star_id=f"simbad_{main_id.lower().replace(' ', '_').replace('*', '')}",
                name=q if not q.lower().startswith(("hip", "hd", "gj", "gl")) else main_id,
                ra_deg=ra,
                dec_deg=dec,
                parallax_mas=plx,
                pmra_mas_yr=pmra,
                pmdec_mas_yr=pmdec,
                rv_km_s=rv if rv is not None else 0.0,
                has_rv=rv is not None,
                ref_epoch=2000.0,
                mag_app=mag_app,
                mag_abs=mag_app - 5.0 * (math.log10(dist_pc) - 1.0),
                bv=bv,
                spectral_type=sp_type,
                source="SIMBAD",
            )
            rec.finalize_derived()
            return rec

    # Fallback: CDS Sesame resolver (returns RA/Dec/plx/pm/rv/sp_type directly in plain text)
    try:
        sesame_url = f"https://cds.unistra.fr/cgi-bin/nph-sesame/-oI/S?{urllib.parse.quote(q)}"
        req = urllib.request.Request(sesame_url, headers={"User-Agent": _USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            stxt = resp.read().decode("utf-8", errors="replace")
        ra = dec = plx = pmra = pmdec = rv = vmag = None
        sp_type = ""
        for line in stxt.splitlines():
            ls = line.strip()
            if ls.startswith("%J "):
                toks = ls.split()
                if len(toks) >= 3:
                    ra = _safe_float(toks[1])
                    dec = _safe_float(toks[2])
            elif ls.startswith("%X "):
                toks = ls.split()
                if len(toks) >= 2:
                    plx = _safe_float(toks[1])
            elif ls.startswith("%P "):
                toks = ls.split()
                if len(toks) >= 3:
                    pmra = _safe_float(toks[1])
                    pmdec = _safe_float(toks[2])
            elif ls.startswith("%V v "):
                toks = ls.split()
                if len(toks) >= 3:
                    rv = _safe_float(toks[2])
            elif ls.startswith("%S "):
                sp_type = ls[3:].split()[0] if len(ls) > 3 else ""
            elif ls.startswith("%M.V "):
                toks = ls.split()
                if len(toks) >= 2:
                    vmag = _safe_float(toks[1])
        if ra is not None and dec is not None and plx is not None and plx > 0:
            mag_app = vmag if vmag is not None else 8.0
            dist_pc = 1000.0 / plx
            rec = StarRecord(
                star_id=f"sesame_{re_slug(q)}",
                name=q,
                ra_deg=ra,
                dec_deg=dec,
                parallax_mas=plx,
                pmra_mas_yr=pmra or 0.0,
                pmdec_mas_yr=pmdec or 0.0,
                rv_km_s=rv if rv is not None else 0.0,
                has_rv=rv is not None,
                ref_epoch=2000.0,
                mag_app=mag_app,
                mag_abs=mag_app - 5.0 * (math.log10(dist_pc) - 1.0),
                spectral_type=sp_type,
                source="CDS Sesame / SIMBAD",
            )
            rec.finalize_derived()
            return rec
    except Exception:
        pass
    return None


def import_stars_from_file(path: Path) -> Tuple[List[StarRecord], List[str]]:
    """Import custom stars from a local JSON, JSON.GZ, CSV, or CSV.GZ file (Gaia / HYG / custom schema)."""
    errors: List[str] = []
    stars: List[StarRecord] = []
    suffixes = [s.lower() for s in path.suffixes]

    if ".json" in suffixes:
        opener = gzip.open if suffixes[-1] == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, list):
            return [], ["JSON root must be a list of star objects."]
        for idx, item in enumerate(raw):
            try:
                rec = StarRecord.from_dict(item)
                if rec.source == "Gaia DR3" and "source" not in item:
                    rec.source = f"Import ({path.name})"
                stars.append(rec)
            except Exception as exc:
                errors.append(f"Row {idx + 1}: {exc}")
        return stars, errors

    # CSV / CSV.GZ (supports Gaia CSV exports, HYG CSV, and generic columns)
    opener = gzip.open if suffixes and suffixes[-1] == ".gz" else open
    with opener(path, "rt", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        for idx, row in enumerate(reader):
            lower = {str(k).strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
            ra = _safe_float(lower.get("ra_deg") or lower.get("ra"))
            dec = _safe_float(lower.get("dec_deg") or lower.get("dec"))
            plx = _safe_float(lower.get("parallax_mas") or lower.get("parallax"))
            dist_pc = _safe_float(lower.get("dist") or lower.get("distance_pc"))
            dist_ly = _safe_float(lower.get("distance_ly") or lower.get("dist_ly"))

            # HYG uses RA in hours if 'proper' and 'dist' columns exist and max RA <= 24
            if "proper" in lower and "dist" in lower and ra is not None and ra <= 24.0:
                ra = ra * 15.0

            if plx is None:
                if dist_pc is not None and dist_pc > 0:
                    plx = 1000.0 / dist_pc
                elif dist_ly is not None and dist_ly > 0:
                    plx = 1000.0 / (dist_ly / PC_TO_LY)

            if ra is None or dec is None or plx is None or plx <= 0:
                continue

            gaia_id = _extract_gaia_digits(lower.get("gaia_id") or lower.get("source_id") or "")
            hip_id = _extract_hip_int(lower.get("hip_id") or lower.get("hip") or "")
            name = (
                lower.get("name")
                or lower.get("proper")
                or lower.get("bf")
                or (f"Gaia DR3 {gaia_id}" if gaia_id else (f"HIP {hip_id}" if hip_id else f"Star {idx + 1}"))
            )
            rv = _safe_float(lower.get("rv_km_s") or lower.get("radial_velocity") or lower.get("rv"))
            mag = _safe_float(lower.get("mag_app") or lower.get("phot_g_mean_mag") or lower.get("mag") or lower.get("vmag"))
            if mag is None:
                mag = 10.0

            rec = StarRecord(
                star_id=f"imp_{gaia_id or hip_id or idx}_{re_slug(name)}",
                name=name,
                gaia_id=gaia_id,
                hip_id=hip_id,
                hd_id=str(lower.get("hd_id") or lower.get("hd") or ""),
                gj_id=str(lower.get("gj_id") or lower.get("gl") or ""),
                ra_deg=ra,
                dec_deg=dec,
                parallax_mas=plx,
                pmra_mas_yr=_safe_float(lower.get("pmra_mas_yr") or lower.get("pmra")) or 0.0,
                pmdec_mas_yr=_safe_float(lower.get("pmdec_mas_yr") or lower.get("pmdec")) or 0.0,
                rv_km_s=rv if rv is not None else 0.0,
                has_rv=rv is not None,
                ref_epoch=_safe_float(lower.get("ref_epoch")) or (2016.0 if gaia_id else 2000.0),
                mag_app=mag,
                mag_abs=_safe_float(lower.get("mag_abs") or lower.get("absmag")) or 0.0,
                bp_rp=_safe_float(lower.get("bp_rp")),
                bv=_safe_float(lower.get("bv") or lower.get("ci")),
                spectral_type=str(lower.get("spectral_type") or lower.get("spect") or ""),
                teff_k=_safe_float(lower.get("teff_k") or lower.get("teff_gspphot")) or 0.0,
                radius_solar=_safe_float(lower.get("radius_solar") or lower.get("radius_gspphot")) or 0.0,
                mass_solar=_safe_float(lower.get("mass_solar")) or 0.0,
                source=f"Import ({path.name})",
            )
            rec.finalize_derived()
            stars.append(rec)

    return stars, errors


def re_slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in (text or "").lower()).strip("_")[:24] or "star"
