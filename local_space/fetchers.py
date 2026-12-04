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
        "source_id, ra, dec, parallax, parallax_error, parallax_over_error, pmra, pmra_error, pmdec, pmdec_error, radial_velocity, radial_velocity_error, phot_g_mean_mag, bp_rp, phot_bp_mean_mag, phot_rp_mean_mag, phot_bp_mean_flux_over_error, phot_rp_mean_flux_over_error, phot_bp_rp_excess_factor, ruwe, parallax_pmra_corr, parallax_pmdec_corr, pmra_pmdec_corr",
        "parallax",
    ),
    (
        "ESA Gaia DR3 Archive",
        "https://gea.esac.esa.int/tap-server/tap/sync",
        "gaiadr3.gaia_source",
        "source_id, ra, dec, parallax, parallax_error, parallax_over_error, pmra, pmra_error, pmdec, pmdec_error, radial_velocity, radial_velocity_error, phot_g_mean_mag, bp_rp, phot_bp_mean_mag, phot_rp_mean_mag, phot_bp_mean_flux_over_error, phot_rp_mean_flux_over_error, phot_bp_rp_excess_factor, ruwe, parallax_pmra_corr, parallax_pmdec_corr, pmra_pmdec_corr",
        "parallax",
    ),
    (
        "CDS VizieR Gaia DR3 (Strasbourg)",
        "https://tapvizier.cds.unistra.fr/TAPVizieR/tap/sync",
        '"I/355/gaiadr3"',
        'Source AS source_id, RA_ICRS AS ra, DE_ICRS AS dec, Plx AS parallax, e_Plx AS parallax_error, RPlx AS parallax_over_error, pmRA AS pmra, e_pmRA AS pmra_error, pmDE AS pmdec, e_pmDE AS pmdec_error, RV AS radial_velocity, e_RV AS radial_velocity_error, Gmag AS phot_g_mean_mag, "BP-RP" AS bp_rp, BPmag AS phot_bp_mean_mag, RPmag AS phot_rp_mean_mag, RFBP AS phot_bp_mean_flux_over_error, RFRP AS phot_rp_mean_flux_over_error, "E(BP/RP)" AS phot_bp_rp_excess_factor, RUWE AS ruwe, PlxpmRAcor AS parallax_pmra_corr, PlxpmDEcor AS parallax_pmdec_corr, pmRApmDEcor AS pmra_pmdec_corr',
        "Plx",
    ),
]
GAIA_TAP_URL = GAIA_TAP_MIRRORS[0][1]
NASA_EXO_TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
SIMBAD_TAP_URL = "https://simbad.cds.unistra.fr/simbad/sim-tap/sync"
SIMBAD_TAP_MIRROR_URL = "https://simbad.cfa.harvard.edu/simbad/sim-tap/sync"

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


def passes_gaia_astrometry_quality(
    parallax_mas: float,
    parallax_err_mas: Optional[float],
    g_mag: float,
    *,
    has_rv: bool = False,
    ruwe: Optional[float] = None,
    parallax_over_error: Optional[float] = None,
) -> bool:
    """Filter out spurious crowded-field Gaia DR3 parallaxes (e.g. Galactic Bulge ghosts).

    In crowded fields just above/below the Galactic midplane (e.g. Baade's Window),
    Gaia DR3 astrometry can assign spurious 16-60 mas parallaxes with 1.0-3.5 mas
    uncertainties to faint (G ~ 18-21 mag) background bulge stars, projecting them
    into the local 200-ly volume as artificial M-dwarfs and fake "White Dwarfs"
    (Fabricius et al. 2021; Smart et al. 2021 GCNS; Rybizki et al. 2022).

    The bundled 200-ly catalog uses membership in the Gaia Catalogue of Nearby Stars (GCNS, Smart et al.
    2021) instead. This filter is the fallback for downloads beyond it. It is strict for G >= 17.5:
    genuine brown dwarfs and cool white dwarfs are lost (GCNS test: 17 % at G = 19, 92 % at G = 20-21).

    Quality criteria:
      - Bright stars (G < 17.5) or stars with Gaia RVS radial velocity:
        SNR >= 10 and parallax_error <= 1.50 mas (preserves genuine nearby bright
        unresolved binaries whose orbital motion naturally elevates RUWE > 1.4).
      - Faint stars (G >= 17.5):
        (ruwe <= 1.6 if provided) AND either:
          (a) parallax_error <= 0.50 mas and SNR >= 30, OR
          (b) very nearby genuine brown/white dwarfs: parallax >= 50 mas (< 65 ly),
              parallax_error <= 1.00 mas, and SNR >= 60.
    """
    if not math.isfinite(parallax_mas) or parallax_mas <= 0.0:
        return False
    err = parallax_err_mas
    if err is None or not math.isfinite(err) or err <= 0.0:
        if parallax_over_error is not None and math.isfinite(parallax_over_error) and parallax_over_error > 0.0:
            err = parallax_mas / parallax_over_error
        else:
            return False
    snr = (
        parallax_over_error
        if (parallax_over_error is not None and math.isfinite(parallax_over_error) and parallax_over_error > 0.0)
        else (parallax_mas / err)
    )

    if has_rv or g_mag < 17.5:
        return (snr >= 10.0) and (err <= 1.50)

    if ruwe is not None and math.isfinite(ruwe) and ruwe > 1.60:
        return False
    if err <= 0.50 and snr >= 30.0:
        return True
    if parallax_mas >= 50.0 and err <= 1.00 and snr >= 60.0:
        return True
    return False


# Rows per request; the nearest-first paging continues until a shell is exhausted
_GAIA_PAGE_ROWS = 20000
# A response this short cannot come from a server-side row cap (ESA: 2000 rows for anonymous sync queries)
_GAIA_MIN_SERVER_CAP = 1900


def build_gaia_batch_adql(
    table: str,
    cols: str,
    vizier: bool,
    plx_min: float,
    plx_max: float,
    max_mag_g: float,
    only_with_rv: bool,
    top_n: int,
) -> str:
    """ADQL for one page: the complete quality filter runs on the server, nearest stars first."""
    if vizier:
        plx, err, snr, g, rv, pra, pde, ruwe = "Plx", "e_Plx", "RPlx", "Gmag", "RV", "pmRA", "pmDE", "RUWE"
    else:
        plx, err, snr, g, rv, pra, pde, ruwe = (
            "parallax", "parallax_error", "parallax_over_error", "phot_g_mean_mag", "radial_velocity",
            "pmra", "pmdec", "ruwe",
        )
    cond = [
        f"{plx} >= {plx_min:.9f}",
        f"{plx} <= {plx_max:.9f}",
        f"{g} <= {max_mag_g:.4f}",
        f"{err} <= 1.5",
        f"{snr} >= 10",
        f"{pra} IS NOT NULL",
        f"{pde} IS NOT NULL",
    ]
    # Same limits as passes_gaia_astrometry_quality()
    if only_with_rv:
        cond.append(f"{rv} IS NOT NULL")
    elif max_mag_g >= 17.5:
        cond.append(
            f"({g} < 17.5 OR {rv} IS NOT NULL OR (({ruwe} IS NULL OR {ruwe} <= 1.6) AND "
            f"(({err} <= 0.5 AND {snr} >= 30) OR ({plx} >= 50 AND {err} <= 1.0 AND {snr} >= 60))))"
        )
    return f"SELECT TOP {int(top_n)} {cols} FROM {table} WHERE " + " AND ".join(cond) + f" ORDER BY {plx} DESC"


def _parse_gaia_csv(text: str, label: str) -> List[dict]:
    head = text.lstrip()[:120].lower()
    if not head or head.startswith(("<!doctype", "<html", "<?xml", "<votable")):
        raise RuntimeError(f"{label} returned non-CSV response")
    first_line = text.splitlines()[0].lower()
    if "source_id" not in first_line or "parallax" not in first_line:
        raise RuntimeError(f"{label} unexpected CSV header: {first_line[:80]}")
    return [
        {str(k).strip().lower(): v for k, v in row.items() if k}
        for row in csv.DictReader(io.StringIO(text))
    ]


def _gaia_phot(row: dict) -> Optional[Tuple[Optional[float], ...]]:
    """(G, BP, RP, S/N(BP), S/N(RP), BP/RP flux excess) of a Gaia row; None without RP."""
    phot = tuple(
        None if v is None else round(v, n)
        for v, n in (
            (_safe_float(row.get(k)), n)
            for k, n in (
                ("phot_g_mean_mag", 4), ("phot_bp_mean_mag", 4), ("phot_rp_mean_mag", 4),
                ("phot_bp_mean_flux_over_error", 1), ("phot_rp_mean_flux_over_error", 1), ("phot_bp_rp_excess_factor", 4),
            )
        )
    )
    return phot if phot[0] is not None and phot[2] is not None else None


def _gaia_row_to_star(row: dict) -> Optional[StarRecord]:
    """StarRecord (values and 1-sigma errors) from one Gaia row; None without position, parallax or magnitude."""
    sid = _extract_gaia_digits(row.get("source_id", ""))
    plx = _safe_float(row.get("parallax"))
    ra = _safe_float(row.get("ra"))
    dec = _safe_float(row.get("dec"))
    gmag = _safe_float(row.get("phot_g_mean_mag"))
    if not sid or plx is None or plx <= 0.0 or ra is None or dec is None or gmag is None:
        return None
    rv = _safe_float(row.get("radial_velocity"))
    corr = tuple(_safe_float(row.get(k)) for k in ("parallax_pmra_corr", "parallax_pmdec_corr", "pmra_pmdec_corr"))
    rec = StarRecord(
        star_id=f"gaia_{sid}",
        name=f"Gaia DR3 {sid}",
        gaia_id=sid,
        ra_deg=ra,
        dec_deg=dec,
        parallax_mas=plx,
        parallax_err_mas=_safe_float(row.get("parallax_error")),
        pmra_mas_yr=_safe_float(row.get("pmra")) or 0.0,
        pmra_err_mas_yr=_safe_float(row.get("pmra_error")),
        pmdec_mas_yr=_safe_float(row.get("pmdec")) or 0.0,
        pmdec_err_mas_yr=_safe_float(row.get("pmdec_error")),
        rv_km_s=rv if rv is not None else 0.0,
        rv_err_km_s=_safe_float(row.get("radial_velocity_error")),
        has_rv=rv is not None,
        ref_epoch=2016.0,
        mag_app=gmag,
        mag_abs=gmag - 5.0 * (math.log10(1000.0 / plx) - 1.0),
        bp_rp=_safe_float(row.get("bp_rp")),
        gaia_phot=_gaia_phot(row),
        ruwe=_safe_float(row.get("ruwe")),
        astro_corr=corr if None not in corr else None,
        source="Gaia DR3",
    )
    rec.finalize_derived()
    return rec


def _gaia_row_passes(row: dict) -> bool:
    plx = _safe_float(row.get("parallax"))
    gmag = _safe_float(row.get("phot_g_mean_mag"))
    if plx is None or gmag is None:
        return False
    return passes_gaia_astrometry_quality(
        plx,
        _safe_float(row.get("parallax_error")),
        gmag,
        has_rv=_safe_float(row.get("radial_velocity")) is not None,
        ruwe=_safe_float(row.get("ruwe")),
        parallax_over_error=_safe_float(row.get("parallax_over_error")),
    )


def fetch_gaia_dr3_stars(
    max_distance_ly: float = 100.0,
    max_mag_g: float = 15.0,
    only_with_rv: bool = False,
    max_rows: int = 100000,
    progress_cb: Optional[Callable[[str], None]] = None,
    info: Optional[dict] = None,
) -> List[StarRecord]:
    """Query Gaia DR3 TAP archives in distance shells, nearest stars first, with server-side quality filter.

    The result is complete for the requested limits unless the row limit is reached. `info` (optional
    dict) receives: mirror, queries, truncated, complete_to_ly.
    """
    max_dist_ly = max(1.0 * PC_TO_LY, float(max_distance_ly))
    max_rows = max(1, int(max_rows))
    edges = [x for x in (50.0, 100.0, 150.0, 200.0, 250.0, 300.0, 350.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0)
             if x < max_dist_ly] + [max_dist_ly]

    stars: List[StarRecord] = []
    last_err = ""
    queries = 0
    truncated = False
    done = False
    used_mirror = ""

    for label, url, table, cols, _plx_c in GAIA_TAP_MIRRORS:
        stars, seen, queries, truncated = [], set(), 0, False  # every mirror starts from scratch
        plx_hi = 800.0
        try:
            for edge in edges:
                plx_lo = 1000.0 * PC_TO_LY / edge
                upper = plx_hi
                while True:
                    need = max_rows + 1 - len(stars)  # one extra row proves that the limit cuts something off
                    top = min(_GAIA_PAGE_ROWS, need + 10)
                    if progress_cb:
                        progress_cb(
                            f"{label}: <= {edge:.0f} / {max_dist_ly:.0f} ly, G <= {max_mag_g:.1f} "
                            f"({len(stars):,} stars)..."
                        )
                    adql = build_gaia_batch_adql(
                        table, cols, "vizier" in url, plx_lo, upper, float(max_mag_g), only_with_rv, top
                    )
                    text = _http_post_text(
                        url,
                        {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql,
                         "MAXREC": str(top)},
                        timeout=300,
                    )
                    queries += 1
                    rows = _parse_gaia_csv(text, label)
                    fresh = 0
                    lowest = upper
                    for row in rows:
                        plx = _safe_float(row.get("parallax"))
                        sid = _extract_gaia_digits(row.get("source_id", ""))
                        if plx is None or not sid:
                            continue
                        lowest = min(lowest, plx)
                        if sid in seen:
                            continue
                        seen.add(sid)
                        fresh += 1
                        gmag = _safe_float(row.get("phot_g_mean_mag"))
                        if gmag is None or gmag > float(max_mag_g) or plx < plx_lo * (1.0 - 1e-9):
                            continue
                        if only_with_rv and _safe_float(row.get("radial_velocity")) is None:
                            continue
                        if not _gaia_row_passes(row):
                            continue
                        rec = _gaia_row_to_star(row)
                        if rec is not None:
                            stars.append(rec)
                    if len(stars) > max_rows:
                        truncated = True
                        break
                    if len(rows) < min(top, _GAIA_MIN_SERVER_CAP) or fresh == 0:
                        break  # shell complete
                    upper = lowest  # next page (the stars on the border are recognised by their source_id)
                if truncated:
                    break
                plx_hi = plx_lo
            used_mirror = label
            done = True
            break
        except Exception as exc:
            last_err = f"{label}: {exc}"
            continue

    if not done:
        raise RuntimeError(f"All Gaia DR3 TAP mirrors failed. Last error: {last_err}")

    stars.sort(key=lambda s: -s.parallax_mas)
    complete_to = max_dist_ly
    if truncated:
        complete_to = 1000.0 / stars[max_rows].parallax_mas * PC_TO_LY
        stars = stars[:max_rows]
    if info is not None:
        info.update(mirror=used_mirror, queries=queries, truncated=truncated, complete_to_ly=round(complete_to, 2))
    return stars


def fetch_nasa_exoplanets(
    max_distance_ly: float = 250.0,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> List[ExoplanetRecord]:
    """Query NASA Exoplanet Archive (pscomppars) for all confirmed exoplanets within max_distance_ly."""
    max_pc = max(1.0, float(max_distance_ly) / PC_TO_LY)
    adql = (
        "SELECT pl_name, hostname, gaia_dr2_id AS gaia_id, hip_name, hd_name, sy_dist, ra, dec, "
        "pl_orbper, pl_orbsmax, pl_orbeccen, pl_rade, pl_radj, pl_bmasse, pl_bmassj, "
        "pl_eqt, pl_insol, disc_year, discoverymethod, disc_facility, pl_controv_flag, pl_bmassprov, pl_rade_reflink "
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
            controversial=bool(int(r.get("pl_controv_flag") or 0)),
            mass_type=("Msini" if str(r.get("pl_bmassprov") or "").startswith("Msin") and "/" not in str(r.get("pl_bmassprov")) else str(r.get("pl_bmassprov") or "")),
            radius_calculated="CALCULATED" in str(r.get("pl_rade_reflink") or "").upper(),
        )
        out.append(rec)
    return out


def _bracket_values(line: str) -> List[float]:
    """Numbers inside the first [...] of a Sesame line (the 1-sigma errors)."""
    if "[" not in line or "]" not in line:
        return []
    vals = [_safe_float(x) for x in line.split("[", 1)[1].split("]", 1)[0].split()]
    return [v for v in vals if v is not None]


def _positive(val) -> Optional[float]:
    f = _safe_float(val)
    return f if f is not None and f > 0.0 else None


def fetch_single_star_by_name(query_name: str, info: Optional[dict] = None) -> Optional[StarRecord]:
    """Resolve a single star by common name, HIP, HD, GJ, or Gaia DR3 ID via SIMBAD TAP / Gaia TAP.

    The star is returned even if its parallax fails the quality filter. `info` (optional dict)
    receives: service, quality_checked, quality_passed.
    """

    def _report(rec: StarRecord, service: str, passed: Optional[bool] = None) -> None:
        if passed is None and rec.parallax_err_mas:  # SIMBAD / Sesame: no RUWE, catalog errors only
            passed = passes_gaia_astrometry_quality(
                rec.parallax_mas, rec.parallax_err_mas, rec.mag_app, has_rv=rec.has_rv
            )
        if info is not None:
            info.update(service=service, quality_checked=passed is not None, quality_passed=passed)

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
                rows = _parse_gaia_csv(text, _label)
                if rows:
                    rec = _gaia_row_to_star(rows[0])
                    if rec is not None:
                        _report(rec, "gaia", _gaia_row_passes(rows[0]))
                        return rec
            except Exception:
                continue

    # Query SIMBAD TAP by identifier (with CDS Sesame + Gaia cone fallback)
    safe_q = q.replace("'", "''")
    adql = (
        "SELECT TOP 1 b.main_id, b.ra, b.dec, b.plx_value, b.pmra, b.pmdec, b.rvz_radvel, "
        "b.sp_type, f.V, f.B, b.plx_err, b.pm_err_maj, b.pm_err_min, b.pm_err_angle, b.rvz_err "
        "FROM ident AS i "
        "JOIN basic AS b ON i.oidref = b.oid "
        "LEFT JOIN allfluxes AS f ON f.oidref = b.oid "
        f"WHERE i.id = '{safe_q}'"
    )
    data = []
    for simbad_url in (SIMBAD_TAP_URL, SIMBAD_TAP_MIRROR_URL):
        try:
            text = _http_post_text(
                simbad_url,
                {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "json", "QUERY": adql},
                timeout=25,
            )
            data = json.loads(text).get("data") or []
            break
        except Exception:
            continue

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
            e_maj, e_min, ang = _positive(row[11]), _positive(row[12]), _safe_float(row[13]) or 0.0
            e_pmra = e_pmdec = None
            if e_maj is not None and e_min is not None:  # error ellipse, angle from north to east
                sa, ca = math.sin(math.radians(ang)), math.cos(math.radians(ang))
                if ang in (0.0, 180.0):  # SIMBAD: catalogs with separate errors list RA first
                    sa, ca = 1.0, 0.0
                e_pmra = math.hypot(e_maj * sa, e_min * ca)
                e_pmdec = math.hypot(e_maj * ca, e_min * sa)
            dist_pc = 1000.0 / plx
            rec = StarRecord(
                star_id=f"simbad_{main_id.lower().replace(' ', '_').replace('*', '')}",
                name=q if not q.lower().startswith(("hip", "hd", "gj", "gl")) else main_id,
                ra_deg=ra,
                dec_deg=dec,
                parallax_mas=plx,
                parallax_err_mas=_positive(row[10]),
                pmra_mas_yr=pmra,
                pmra_err_mas_yr=e_pmra,
                pmdec_mas_yr=pmdec,
                pmdec_err_mas_yr=e_pmdec,
                rv_km_s=rv if rv is not None else 0.0,
                rv_err_km_s=_positive(row[14]) if rv is not None else None,
                has_rv=rv is not None,
                ref_epoch=2000.0,
                mag_app=mag_app,
                mag_abs=mag_app - 5.0 * (math.log10(dist_pc) - 1.0),
                bv=bv,
                spectral_type=sp_type,
                source="SIMBAD",
            )
            rec.finalize_derived()
            _report(rec, "simbad")
            return rec

    # Fallback: CDS Sesame resolver (returns RA/Dec/plx/pm/rv/sp_type directly in plain text)
    try:
        sesame_url = f"https://cds.unistra.fr/cgi-bin/nph-sesame/-oI/S?{urllib.parse.quote(q)}"
        req = urllib.request.Request(sesame_url, headers={"User-Agent": _USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            stxt = resp.read().decode("utf-8", errors="replace")
        ra = dec = plx = pmra = pmdec = rv = vmag = None
        sp_type = ""
        e_plx: List[float] = []
        e_pm: List[float] = []
        e_rv: List[float] = []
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
                    e_plx = _bracket_values(ls)
            elif ls.startswith("%P "):
                toks = ls.split()
                if len(toks) >= 3:
                    pmra = _safe_float(toks[1])
                    pmdec = _safe_float(toks[2])
                    e_pm = _bracket_values(ls)
            elif ls.startswith("%V v "):
                toks = ls.split()
                if len(toks) >= 3:
                    rv = _safe_float(toks[2])
                    e_rv = _bracket_values(ls)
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
                parallax_err_mas=_positive(e_plx[0]) if e_plx else None,
                pmra_mas_yr=pmra or 0.0,
                pmra_err_mas_yr=_positive(e_pm[0]) if len(e_pm) >= 2 else None,
                pmdec_mas_yr=pmdec or 0.0,
                pmdec_err_mas_yr=_positive(e_pm[1]) if len(e_pm) >= 2 else None,
                rv_km_s=rv if rv is not None else 0.0,
                rv_err_km_s=_positive(e_rv[0]) if (e_rv and rv is not None) else None,
                has_rv=rv is not None,
                ref_epoch=2000.0,
                mag_app=mag_app,
                mag_abs=mag_app - 5.0 * (math.log10(dist_pc) - 1.0),
                spectral_type=sp_type,
                source="CDS Sesame / SIMBAD",
            )
            rec.finalize_derived()
            _report(rec, "sesame")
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
                gaia_phot=_gaia_phot(lower),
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
