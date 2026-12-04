"""Clean the bundled 200-ly catalog (audit findings F3 and, for single entries, F5).

1. Curated stars: replace Gaia IDs that do not exist or belong to another star, merge the duplicate.
2. HIP labels attached to the wrong Gaia source (swapped or distant components) are moved.
3. Entries without Gaia ID that repeat a Gaia entry are merged into it.

References (tools/reference):
  hip_gaia_simbad.csv  HIP -> Gaia DR3 identifiers from SIMBAD (parallax > 13 mas)
  gaia_gcns.csv.gz     Gaia DR3 solution, correlations, RUWE, GCNS membership (NOIRLab; VizieR J/A+A/649/A6)
  gaia_photometry.csv.gz  Gaia DR3 G, BP, RP, S/N of BP and RP, BP/RP flux excess (NOIRLab)
  hip2.tsv             Hipparcos, the New Reduction (van Leeuwen 2007, VizieR I/311), Plx > 13 mas

Usage:  python tools/clean_catalog.py INPUT.json.gz OUTPUT.json.gz LOG.csv
"""

import csv
import gzip
import json
import math
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REF = HERE / "reference"
DERIVED = {"O", "B", "A", "F", "G", "K", "M", "RG", "D", "L", "T", "Y"}

# Curated star_id -> Gaia DR3 source_id (SIMBAD)
CURATED_IDS = {
    "epsilon_eri": "5164707970261890560",
    "luyten_star": "3139847906307949696",
    "teegardens_star": "35227046884571776",
    "gliese_445": "1129149723913123456",
    "sigma_draconis": "2261614264931057664",
    "82_eridani": "4847957293278177024",
    "delta_pavonis": "6427464123776727168",
    "gliese_581": "6322070093095493504",
    "gliese_667c": "5975663354131618304",
    "gliese_436": "4017860992519744384",
    "zeta_reticuli_2": "4722135642226902656",
    "beta_pictoris": "4792774797545800832",
    "61_cygni_b": "1872046574983497216",
    "70_ophiuchi": "4468557611984384512",
}
# 61 Cygni A is not in the bundled Gaia selection: gaia_source values (NOIRLab Astro Data Lab)
CYG_A = dict(
    gaia_id="1872046609345556480", ra_deg=316.748479, dec_deg=38.763862, parallax_mas=285.9949,
    parallax_err_mas=0.0599, pmra_mas_yr=4164.209, pmra_err_mas_yr=0.0553, pmdec_mas_yr=3249.614,
    pmdec_err_mas_yr=0.0550, rv_km_s=-65.975, rv_err_km_s=0.117, has_rv=True, ref_epoch=2016.0, bp_rp=1.463,
)
# Masses in the Hipparcos entries that are literature values, not derived ones
LITERATURE_MASS = {"Achernar", "Alkaid", "Elnath"}
# Exoplanet hosts without proper motion (and with a placeholder magnitude): gaia_source values
# (NOIRLab Astro Data Lab). Columns: ra, dec, plx, e_plx, pmra, e_pmra, pmdec, e_pmdec, rv, e_rv, G, BP-RP
HOST_GAIA = {
    "3451908921382409472": (90.30834160, 34.77308797, 32.41726, 0.021843, -22.93424, 0.023686, -17.70951, 0.016361, -11.355, 0.377, 11.8299, 2.4267),
    "3980045523465047168": (175.57556860, 23.02703935, 32.36972, 0.024076, -204.89149, 0.017586, 41.83889, 0.018876, -0.079, 0.186, 10.8296, 1.9444),
    "5400949450924312576": (164.58653087, -36.85810967, 21.62283, 0.015651, -163.25542, 0.014780, -3.67237, 0.015318, 13.820, 0.612, 13.0733, 2.5356),
    "5514929155583865216": (125.76203305, -49.20029928, 48.19666, 0.293718, -158.69439, 0.351483, 11.13146, 0.359404, None, None, 18.5399, 4.2222),
}
ASTROMETRY = (
    "gaia_id", "ra_deg", "dec_deg", "parallax_mas", "parallax_err_mas", "pmra_mas_yr", "pmra_err_mas_yr",
    "pmdec_mas_yr", "pmdec_err_mas_yr", "ref_epoch", "bp_rp",
)
LABELS = ("name", "name_de", "bayer_flamsteed", "hip_id", "hd_id", "gj_id", "bv", "notes_en", "notes_de", "is_famous")


def load_refs():
    xref, hip = {}, {}
    with open(REF / "hip_gaia_simbad.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            m = re.fullmatch(r"HIP\s+(\d+)", r["hip"].strip())
            if m:
                xref[int(m[1])] = r["gaia"].split()[-1]
    rows = [l for l in (REF / "hip2.tsv").read_text(encoding="utf-8").splitlines() if l and l[0] != "#"][3:]
    for l in rows:
        a = [float(x) for x in l.split("\t")]
        hip[int(a[0])] = dict(ra=a[1], de=a[2], plx=a[3], eplx=a[4], pmra=a[5], pmde=a[6], hp=a[7])
    return xref, hip


def sep_hip(h, d):
    """Separation [arcsec] of the Hipparcos position, moved to the epoch of d."""
    dt = d["ref_epoch"] - 1991.25
    ra = h["ra"] + h["pmra"] * dt / 3.6e6 / math.cos(math.radians(h["de"]))
    de = h["de"] + h["pmde"] * dt / 3.6e6
    return math.hypot((ra - d["ra_deg"]) * math.cos(math.radians(de)), de - d["dec_deg"]) * 3600.0


def abs_mag(d):
    return round(d["mag_app"] - 5.0 * (math.log10(1000.0 / d["parallax_mas"]) - 1.0), 3)


def main(src, dst, log_path):
    xref, hip = load_refs()
    with gzip.open(src, "rt", encoding="utf-8") as fh:
        stars = json.load(fh)
    log = []

    def note(action, name, detail, kept="", removed=""):
        log.append((action, name, kept, removed, detail))

    by_id = {d["star_id"]: d for d in stars}
    by_gaia = {}
    for d in stars:
        if d["gaia_id"]:
            by_gaia[d["gaia_id"]] = d
    dead = set()

    def curated(d):
        return "Curated" in d["source"]

    def take_label(target, label, with_type=True):
        """Put names, HIP/HD/GJ, B-V, literature type and catalog RV of `label` on a Gaia entry."""
        for k in LABELS:
            if label.get(k) not in (None, "", 0, False):
                target[k] = label[k]
        sp = label.get("spectral_type") or ""
        if with_type and sp and sp not in DERIVED:
            target["spectral_type"] = sp
        if label.get("has_rv") and not label.get("rv_err_km_s") and not target.get("has_rv"):
            target["rv_km_s"], target["has_rv"] = label["rv_km_s"], True
        if target["source"] == "Gaia DR3":
            target["source"] = "Gaia DR3 + Hipparcos"

    def merge_curated(d, g):
        """Curated star d takes the Gaia solution g; the separate entry g disappears."""
        for k in ASTROMETRY:
            d[k] = g.get(k)
        if g.get("has_rv"):
            d["rv_km_s"], d["rv_err_km_s"], d["has_rv"] = g["rv_km_s"], g.get("rv_err_km_s"), True
        d["mag_abs"] = abs_mag(d)
        d["source"] = "Gaia DR3 + Curated"
        for k in ("hd_id", "gj_id", "hip_id", "bv"):
            if not d.get(k) and g.get(k):
                d[k] = g[k]

    # ---- 1. curated stars
    cyg_a, cyg_b = by_id["61_cygni_a"], by_id["61_cygni_b"]
    note("curated_id", cyg_a["name"], f"{cyg_a['gaia_id']} -> {CYG_A['gaia_id']}", "61_cygni_a")
    by_gaia.pop(cyg_a["gaia_id"], None)
    by_gaia.pop(cyg_b["gaia_id"], None)
    cyg_a.update(CYG_A)
    cyg_a["mag_abs"] = abs_mag(cyg_a)
    by_gaia[CYG_A["gaia_id"]] = cyg_a
    for sid, gid in CURATED_IDS.items():
        d, g = by_id[sid], by_gaia[gid]
        old = d["gaia_id"]
        if by_gaia.get(old) is d:
            by_gaia.pop(old)
        merge_curated(d, g)
        dead.add(g["star_id"])
        by_gaia[gid] = d
        note("curated_id", d["name"], f"{old or '-'} -> {gid}", sid, g["star_id"])
    sch = by_id["scholzs_star"]
    note("curated_id", sch["name"], f"{sch['gaia_id']} -> 3048443305671969152 (no DR3 parallax; literature astrometry kept)", "scholzs_star")
    sch["gaia_id"], sch["source"] = "3048443305671969152", "Literature + Curated"
    by_id["capella_a"]["spectral_type"] = "G8III + G0III"
    note("spectral_type", "Capella", "M1: comp -> G8III + G0III", "capella_a")

    # Curated entries store J2000 coordinates but were labelled epoch 2016 (Barnard's Star: 166 arcsec)
    for d in stars:
        if d["source"] == "Gaia DR3 + Curated" and d["star_id"] not in CURATED_IDS and d["star_id"] != "61_cygni_a":
            h = hip.get(d["hip_id"])
            if h:
                at_2000 = sep_hip(h, dict(d, ref_epoch=2000.0))
                assert at_2000 < 2.5 or at_2000 < sep_hip(h, d), (d["name"], at_2000, sep_hip(h, d))
            d["ref_epoch"] = 2000.0
            note("epoch_fixed", d["name"], "ref_epoch 2016 -> 2000 (coordinates are J2000)", d["star_id"])

    # brown dwarfs of the NASA host list that had been classified from a fallback temperature
    for name, sp in (("CWISEP J193518.59-154620.3", "Y"), ("CFBDSIR J145829+101343", "T9 + Y0")):
        d = next(x for x in stars if x["name"] == name)
        d.update(spectral_type=sp, teff_k=0.0, radius_solar=0.0, mass_solar=0.0, luminosity_solar=0.0)
        note("spectral_type", name, f"fallback class -> {sp}", d["star_id"])

    # ---- position index of the Gaia entries
    cells = {}
    for d in stars:
        if d["gaia_id"] and d["star_id"] not in dead:
            cells.setdefault((int(d["ra_deg"] * 20), int(d["dec_deg"] * 20)), []).append(d)

    def near(h, radius):
        ra = h["ra"] + h["pmra"] * 24.75 / 3.6e6 / math.cos(math.radians(h["de"]))
        de = h["de"] + h["pmde"] * 24.75 / 3.6e6
        w = max(1, int(math.ceil(20 * 0.01 / max(0.02, math.cos(math.radians(de))))))
        out = []
        for i in range(-w, w + 1):
            for j in (-1, 0, 1):
                key = (int(ra * 20) + i, int(de * 20) + j)
                for d in cells.get(key, ()):
                    s = sep_hip(h, d)
                    if s < radius:
                        out.append((s, d))
        return sorted(out, key=lambda t: t[0])

    def mag_ok(d, h):  # G - Hp: red dwarfs down to about -2; a component can be fainter than the blend
        return -2.2 <= d["mag_app"] - h["hp"] <= 0.9

    # ---- 2. HIP labels on the wrong Gaia source
    wrong = []
    for d in stars:
        h = d["hip_id"]
        if not (h and d["gaia_id"]) or d["star_id"] in dead or curated(d):
            continue
        if h in xref:
            if xref[h] != d["gaia_id"]:
                wrong.append(d)
        elif h in hip:
            s = sep_hip(hip[h], d)
            if s > 20.0 or not mag_ok(d, hip[h]):
                wrong.append(d)
    moved = []
    for d in wrong:
        label = {k: d.get(k) for k in LABELS}
        label["spectral_type"] = d["spectral_type"]
        label["has_rv"] = bool(d["has_rv"] and not d.get("rv_err_km_s"))
        label["rv_km_s"] = d["rv_km_s"] if label["has_rv"] else 0.0
        moved.append((d, label))
        d.update(name=f"Gaia DR3 {d['gaia_id']}", name_de="", bayer_flamsteed="", hip_id=0, hd_id="", gj_id="",
                 bv=None, notes_en="", notes_de="", is_famous=False, spectral_type="", source="Gaia DR3")
        if label["has_rv"]:
            d["has_rv"], d["rv_km_s"], d["rv_err_km_s"] = False, 0.0, None
    for d, label in moved:
        h = label["hip_id"]
        target = by_gaia.get(xref.get(h, ""))
        if target is None and h not in xref:
            cand = [c for s, c in near(hip[h], 2.0) if mag_ok(c, hip[h]) and not c["hip_id"]]
            target = cand[0] if cand else None
        if target is not None and target["star_id"] not in dead and not target["hip_id"]:
            take_label(target, label)
            note("label_moved", label["name"], f"HIP {h}: Gaia {d['gaia_id']} -> {target['gaia_id']}", target["star_id"])
        elif h in hip and hip[h]["plx"] >= 16.3 and hip[h]["eplx"] / hip[h]["plx"] < 0.1:
            p = hip[h]
            vm = p["hp"]
            new = {k: "" for k in d}
            new.update(
                star_id=f"hip_{h}", gaia_id="", ra_deg=round(p["ra"], 6), dec_deg=round(p["de"], 6),
                parallax_mas=p["plx"], parallax_err_mas=p["eplx"], pmra_mas_yr=p["pmra"], pmdec_mas_yr=p["pmde"],
                pmra_err_mas_yr=None, pmdec_err_mas_yr=None, rv_km_s=label["rv_km_s"], rv_err_km_s=None,
                has_rv=label["has_rv"], ref_epoch=1991.25, mag_app=round(vm, 3), bp_rp=None, teff_k=0.0,
                radius_solar=0.0, mass_solar=0.0, luminosity_solar=0.0, source="Hipparcos",
                spectral_type="" if label["spectral_type"] in DERIVED else label["spectral_type"],
            )
            new.update({k: label[k] for k in LABELS})
            new["mag_abs"] = abs_mag(new)
            assert new["star_id"] not in by_id
            stars.append(new)
            by_id[new["star_id"]] = new
            note("hip_entry_created", label["name"], f"HIP {h}: label removed from Gaia {d['gaia_id']} (other star); Hipparcos data used", new["star_id"])
        else:
            note("label_removed", label["name"], f"HIP {h}: label removed from Gaia {d['gaia_id']} (other star); no usable replacement")

    # ---- 3. entries without Gaia ID that repeat a Gaia entry
    for d in stars:
        if d["gaia_id"] or d["star_id"] in dead or d["star_id"] == "sun" or not d["hip_id"]:
            continue
        h = d["hip_id"]
        target, why = None, ""
        if h in xref:
            target, why = by_gaia.get(xref[h]), "SIMBAD HIP-Gaia"
        elif h in hip:
            for s, c in near(hip[h], 2.0):
                plx_ok = abs(c["parallax_mas"] / d["parallax_mas"] - 1.0) < 0.25
                if mag_ok(c, hip[h]) and c["star_id"] not in dead and (s < 1.0 or plx_ok):
                    target, why = c, f"position {s:.2f} arcsec"
                    break
        if target is None or target["star_id"] in dead:
            continue
        if target["hip_id"] and target["hip_id"] != h:
            note("conflict_kept", d["name"], f"HIP {h} vs HIP {target['hip_id']} on {target['gaia_id']}", d["star_id"])
            continue
        if curated(target):
            dead.add(d["star_id"])
            note("merged", d["name"], why, target["star_id"], d["star_id"])
        elif curated(d):
            merge_curated(d, target)
            by_gaia[d["gaia_id"]] = d
            dead.add(target["star_id"])
            note("merged", d["name"], why, d["star_id"], target["star_id"])
        else:
            take_label(target, d)
            dead.add(d["star_id"])
            note("merged", d["name"], why, target["star_id"], d["star_id"])

    # ---- 4. exoplanet hosts without proper motion
    for d in stars:
        if d["star_id"] in dead or d["star_id"] == "sun" or d["pmra_mas_yr"] or d["pmdec_mas_yr"]:
            continue
        if d["gaia_id"] in HOST_GAIA:
            ra, de, px, epx, pa, epa, pd, epd, rv, erv, g, col = HOST_GAIA[d["gaia_id"]]
            d.update(ra_deg=ra, dec_deg=de, parallax_mas=px, parallax_err_mas=epx, pmra_mas_yr=pa, pmra_err_mas_yr=epa,
                     pmdec_mas_yr=pd, pmdec_err_mas_yr=epd, ref_epoch=2016.0, mag_app=g, bp_rp=col, teff_k=0.0,
                     radius_solar=0.0, luminosity_solar=0.0, mass_solar=0.0,
                     source="Gaia DR3 + Hipparcos" if d["hip_id"] else "Gaia DR3")
            if rv is not None:
                d.update(rv_km_s=rv, rv_err_km_s=erv, has_rv=True)
            if d["spectral_type"] in DERIVED:
                d["spectral_type"] = ""
            d["mag_abs"] = abs_mag(d)
            note("astrometry_added", d["name"], f"Gaia DR3 {d['gaia_id']}", d["star_id"])
        elif not d["gaia_id"] and d["hip_id"] in hip and d["parallax_mas"]:
            h = hip[d["hip_id"]]
            d.update(ra_deg=round(h["ra"], 6), dec_deg=round(h["de"], 6), parallax_mas=h["plx"], parallax_err_mas=h["eplx"],
                     pmra_mas_yr=h["pmra"], pmdec_mas_yr=h["pmde"], ref_epoch=1991.25)
            if d["mag_app"] == 11.0:
                d["mag_app"] = round(h["hp"], 3)
            d["mag_abs"] = abs_mag(d)
            note("astrometry_added", d["name"], f"Hipparcos-2, HIP {d['hip_id']}", d["star_id"])
        elif d["gaia_id"]:
            # Gaia DR2 identifier: merge into the DR3 entry of the same star
            near_dr3 = []
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for c in cells.get((int(d["ra_deg"] * 20) + i, int(d["dec_deg"] * 20) + j), ()):
                        s = math.hypot((c["ra_deg"] - d["ra_deg"]) * math.cos(math.radians(d["dec_deg"])),
                                       c["dec_deg"] - d["dec_deg"]) * 3600.0
                        # positions of the host list are J2000: 16 years of proper motion
                        back = math.hypot(
                            (c["ra_deg"] - d["ra_deg"]) * math.cos(math.radians(d["dec_deg"])) * 3.6e6 - 16.0 * c["pmra_mas_yr"],
                            (c["dec_deg"] - d["dec_deg"]) * 3.6e6 - 16.0 * c["pmdec_mas_yr"]) / 1000.0
                        s = min(s, back)
                        if c is not d and c["star_id"] not in dead and (c["pmra_mas_yr"] or c["pmdec_mas_yr"]) \
                                and s < 3.0 and abs(c["parallax_mas"] / d["parallax_mas"] - 1.0) < 0.25:
                            near_dr3.append((s, c))
            near_dr3.sort(key=lambda x: x[0])
            if near_dr3:
                s, c = near_dr3[0]
                if not curated(c) and not d["name"].startswith("Gaia DR3"):
                    take_label(c, d)
                dead.add(d["star_id"])
                note("merged", d["name"], f"DR2 identifier, position {s:.2f} arcsec", c["star_id"], d["star_id"])

    # ---- 5. Gaia solution, correlations and RUWE; GCNS membership
    gaia = {}
    with gzip.open(REF / "gaia_gcns.csv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            gaia[r["source_id"]] = {k: (v if k == "source_id" else float(v) if v else None) for k, v in r.items()}

    def set_quality(d, g):
        d["ruwe"] = g["ruwe"]
        c = [g[k] for k in ("parallax_pmra_corr", "parallax_pmdec_corr", "pmra_pmdec_corr")]
        d["astro_corr"] = c if None not in c else None

    for d in stars:
        g = gaia.get(d["gaia_id"])
        if d["star_id"] in dead or g is None:
            continue
        set_quality(d, g)
        if d["source"] != "Gaia DR3 + Curated":
            continue
        # curated stars: values and errors of one quantity always from the same source
        old = (d["parallax_mas"], d["pmra_mas_yr"], d["pmdec_mas_yr"], d["rv_km_s"])
        d.update(ra_deg=g["ra"], dec_deg=g["dec"], parallax_mas=g["parallax"], parallax_err_mas=g["parallax_error"],
                 pmra_mas_yr=g["pmra"], pmra_err_mas_yr=g["pmra_error"], pmdec_mas_yr=g["pmdec"],
                 pmdec_err_mas_yr=g["pmdec_error"], ref_epoch=2016.0, bp_rp=g["bp_rp"])
        if g["radial_velocity"] is not None:
            d.update(rv_km_s=g["radial_velocity"], rv_err_km_s=g["radial_velocity_error"], has_rv=True)
        elif d["has_rv"]:
            d["rv_source"] = "literature"
        d["mag_abs"] = abs_mag(d)
        new = (d["parallax_mas"], d["pmra_mas_yr"], d["pmdec_mas_yr"], d["rv_km_s"])
        if any(abs(a - b) > 0.005 for a, b in zip(old, new)):
            note("gaia_solution", d["name"], f"plx/pmra/pmdec/rv {old} -> {new}", d["star_id"])
    sch["rv_source"] = "literature"
    sch["notes_en"] = "Binary red/brown dwarf (22.2 ly) that passed through the outer Oort Cloud (~1.05 ly) about 78,400 years ago."
    sch["notes_de"] = "Roter-/Brauner-Zwerg-System (22,2 Lj), das vor etwa 78.400 Jahren in rund 1,05 Lj Entfernung die äußere Oortsche Wolke durchquerte."
    g710 = next(d for d in stars if d["star_id"] == "gliese_710")
    g710["notes_en"] = "Orange dwarf currently 62.2 ly away; with the Gaia DR3 data it passes the Sun at about 0.17 ly (~10,600 AU) in about 1.296 million years."
    g710["notes_de"] = "Oranger Zwerg in 62,2 Lj Entfernung; nach den Gaia-DR3-Daten passiert er die Sonne in etwa 1,296 Mio. Jahren in rund 0,17 Lj (~10.600 AE) Abstand."

    # 5b. objects outside the GCNS: only sources without RV and without any other identification are removed
    for d in stars:
        g = gaia.get(d["gaia_id"])
        if (d["star_id"] not in dead and g is not None and not g["gcns"] and d["source"] == "Gaia DR3"
                and not d["has_rv"] and not d["hip_id"] and d["name"].startswith("Gaia DR3") and not d["spectral_type"].strip("D")):
            dead.add(d["star_id"])
            note("not_in_gcns", d["name"], f"G={g['phot_g_mean_mag']} plx={g['parallax']} RUWE={g['ruwe']}", "", d["star_id"])

    # 5c. GCNS members that the former magnitude-dependent filter had rejected
    have = {d["gaia_id"] for d in stars if d["gaia_id"]}
    template = next(d for d in stars if d["source"] == "Gaia DR3" and d["star_id"] not in dead)
    for gid_, g in gaia.items():
        if not g["gcns"] or gid_ in have or g["parallax"] < 16.3078 or g["pmra"] is None:
            continue
        new = {k: ("" if isinstance(v, str) else None) for k, v in template.items()}
        new.update(star_id=f"gaia_{gid_}", name=f"Gaia DR3 {gid_}", gaia_id=gid_, hip_id=0, is_famous=False,
                   ra_deg=g["ra"], dec_deg=g["dec"], parallax_mas=g["parallax"], parallax_err_mas=g["parallax_error"],
                   pmra_mas_yr=g["pmra"], pmra_err_mas_yr=g["pmra_error"], pmdec_mas_yr=g["pmdec"],
                   pmdec_err_mas_yr=g["pmdec_error"], rv_km_s=g["radial_velocity"] or 0.0,
                   rv_err_km_s=g["radial_velocity_error"], has_rv=g["radial_velocity"] is not None, ref_epoch=2016.0,
                   mag_app=g["phot_g_mean_mag"], bp_rp=g["bp_rp"], teff_k=0.0, radius_solar=0.0, mass_solar=0.0,
                   luminosity_solar=0.0, source="Gaia DR3")
        new["mag_abs"] = abs_mag(new)
        set_quality(new, g)
        stars.append(new)
        note("gcns_added", new["name"], f"G={g['phot_g_mean_mag']} plx={g['parallax']}", new["star_id"])

    # 5d. exoplanet host that was missing
    if not any(d["hip_id"] == 5447 and d["star_id"] not in dead for d in stars):
        h = hip[5447]
        new = {k: ("" if isinstance(v, str) else None) for k, v in template.items()}
        new.update(star_id="hip_5447", name="Mirach", bayer_flamsteed="β Andromedae", hip_id=5447, hd_id="HD 6860", is_famous=True,
                   ra_deg=round(h["ra"], 6), dec_deg=round(h["de"], 6), parallax_mas=h["plx"], parallax_err_mas=h["eplx"],
                   pmra_mas_yr=h["pmra"], pmdec_mas_yr=h["pmde"], rv_km_s=0.609, rv_err_km_s=0.002, rv_source="literature", has_rv=True, ref_epoch=1991.25,
                   mag_app=2.05, bv=1.58, spectral_type="M0+IIIa", teff_k=0.0, radius_solar=0.0, mass_solar=0.0,
                   luminosity_solar=0.0, source="Hipparcos")
        new["mag_abs"] = abs_mag(new)
        stars.append(new)
        note("hip_entry_created", "Mirach", "HIP 5447: host of HD 6860 b", "hip_5447")

    # ---- 6. Gaia photometry with quality indicators
    phot = {}
    with gzip.open(REF / "gaia_photometry.csv.gz", "rt", encoding="utf-8") as fh:
        rows = csv.reader(fh)
        next(rows)
        for r in rows:
            phot[r[0]] = [float(v) if v else None for v in r[1:]]
    for d in stars:
        p = phot.get(d["gaia_id"])
        d["gaia_phot"] = p if p and p[0] is not None and p[2] is not None else None

    out = [d for d in stars if d["star_id"] not in dead]
    gid = [d["gaia_id"] for d in out if d["gaia_id"]]
    hid = [d["hip_id"] for d in out if d["hip_id"]]
    assert len(gid) == len(set(gid)) and len(hid) == len(set(hid)), "identifier used twice"
    assert len({d["star_id"] for d in out}) == len(out)
    # derived quantities are always recomputed by the program
    for d in out:
        if d["source"] in ("Gaia DR3", "Gaia DR3 + Hipparcos", "Hipparcos", "Hipparcos (HYG)"):
            d["radius_solar"] = d["luminosity_solar"] = 0.0
            if d["source"].startswith("Gaia DR3"):
                d["teff_k"] = 0.0  # one uniform colour relation at load time (no GSP-Phot values)
            if d["name"] not in LITERATURE_MASS:
                d["mass_solar"] = 0.0
            if d["spectral_type"] in DERIVED:
                d["spectral_type"] = ""
        elif d["star_id"] != "sun" and abs((d.get("luminosity_solar") or 0.0) - 1.0) < 1e-5:
            d["luminosity_solar"] = 0.0
    out.sort(key=lambda d: -d["parallax_mas"])
    with gzip.GzipFile(dst, "wb", compresslevel=9, mtime=0) as fh:
        fh.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    with open(log_path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["action", "name", "kept", "removed", "detail"])
        w.writerows(log)
    counts = {}
    for r in log:
        counts[r[0]] = counts.get(r[0], 0) + 1
    print(f"{len(stars)} -> {len(out)} stars", counts)


if __name__ == "__main__":
    main(*sys.argv[1:4])
