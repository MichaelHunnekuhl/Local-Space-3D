# Test Report: Local Space 3D Simulation v1.1.0

Test date: 2 December 2026. Tester: Claude (Opus 5.5, Claude Code).
Subject: Program copy of version v1.1.0 (unpublished test version) in `D:\Claude-Work\Local_Space`. No program or data files were changed during the test (Chapters 1 to 7); the only new files were this report and automatically generated `__pycache__` files. The subsequent revision to version v1.2.0 is documented in Chapter 8.

This is a translation of the German report `PRUEFBERICHT_v1.1.0.md`.

## Definition of the Test

*(Translation of the German original)*

> In the folder D:\Claude-Work\Local_Space, to which you have access, I have placed a Python program, including documentation, that displays the local environment of our Solar System in three dimensions out to a distance of 200 ly. This program was developed entirely by the LLM Gemini 4 Neon, operated in the Antigravity app on my computer, under my guidance.
>
> Users of the program can not only display the region of space around our Solar System statically, but also move virtually through 3D space, start animations, and perform analyses. For example, it is possible to search the entire region under consideration for close stellar encounters in the past and future. The program contains more than 70,000 individual stars from a quality-corrected version of the Gaia DR3 catalog and more than 1,000 currently known exoplanets in the region under consideration.
>
> The program (version v1.1.0) is an update to version v1.0.0, which has already been published in the following GitHub repository.
>
> Link to this GitHub repository: https://github.com/MichaelHunnekuhl/Local-Space-3D
>
> In several qualitative tests that I carried out after completing version v1.1.0, no obvious errors occurred any more.
>
> Task:
>
> As part of the quality check, please look at the program and check whether you can still find errors. Where possible for you and relevant for tests, you may operate the program in the folder mentioned. The virtual environment for the Python program has already been set up in this folder.
>
> At the end of your analysis, please write a test report (in German) in which you describe the errors you identified and make suggestions for correcting them. In this first step, do not change any files yet if you identify errors.
>
> The program version stored in the folder is a copy of the original. Should files in this folder be changed unintentionally during your tests, this is not critical.
>
> In addition to checking the program functions, your test should also compare, on a sample basis, data derived from the simulation program with data from the (peer-reviewed) literature. For this, please consider, among other things, the analysis of close stellar encounters and the error analysis implemented for it in the program, as well as the prediction of stellar positions for the past and future. For a small sample, please check whether the parameters displayed for stars (e.g. mass, size, distance, spectral class, etc.) agree with data in the Gaia DR3 catalog.
>
> Please note that the program uses data from a cleaned version of the Gaia DR3 catalog. Please also check whether the cleaning applied corresponds to the currently customary scientific use of the Gaia DR3 data. Please carry out a further sample check for the exoplanets in which you check whether implemented exoplanets are really contained in the original source. Please document the sample checks traceably in your test report.
>
> Following your quality check, please check whether there are currently comparable, publicly accessible, and free programs for the dynamic, three-dimensional display of the local environment of our Solar System.

## Introduction

Chapters 1 to 7 present the test of the unpublished test version v1.1.0 with its results at that time. Line numbers and figures there refer to that state; later findings are marked as such. Chapter 8 follows chronologically.

- **Chapter 1, Overall Assessment:** summarizes the result and lists the 14 findings F1 to F14 with their severity.
- **Chapter 2, Procedure and Limits of the Test:** names the program parts tested, the reference data used, and what could not be tested.
- **Chapter 3, Findings and Proposed Corrections:** describes each finding with location, evidence, and proposed correction.
- **Chapter 4, Sample Checks:** documents the comparisons with original data and literature: stellar parameters, cleaning of the Gaia catalog, stellar encounters, stellar positions in the past and future, and exoplanets.
- **Chapter 5, Comparable Free Programs:** compares publicly accessible programs with a similar purpose.
- **Chapter 6, Recommended Order of Corrections:** arranges the findings for the revision.
- **Chapter 7, Sources:** names the sources consulted and marks statements made without retrieving a source.
- **Chapter 8, Revision after the Test:** contains Addenda 1 to 8, which document the path from v1.1.0 to v1.2.0.

## 1. Overall Assessment

The program starts and runs stably. In the automated operating test no unhandled error occurred, except with a deliberately defective state entry. The Gaia astrometry was adopted exactly in the sample, and all exoplanets are contained in the original source. The linear stellar motion is correct.

Some errors, however, produce results that look plausible but are wrong. I recommend publishing v1.1.0 only after F1 to F5 have been corrected.

| No. | Severity | Finding |
|---|---|---|
| F1 | critical | The "Galactic Potential" model is wrong and considerably less accurate than linear motion |
| F2 | critical | The encounter search in "Galactic Potential" mode is inconsistent; the error calculation remains linear |
| F3 | high | About 1,000 stars appear twice in the catalog, plus 14 invalid Gaia IDs |
| F4 | high | Luminosity 1.000 L☉ for 71 of the 75 curated stars |
| F5 | high | Wrong classes: 464 "White Dwarfs" and 823 "G stars" without color measurement; late M dwarfs as L; `dM`/`dK` as White Dwarfs |
| F6 | high | Gaia batch download returns an arbitrary subset |
| F7 | high | Spatial scan loses encounters in long time windows without notice |
| F8 | medium | Monte Carlo error calculation: correlations missing, not reproducible, statements on Bailer-Jones untenable |
| F9 | medium | Spurious encounters with the Sun (proper motion 0) and unmarked values without RV |
| F10 | medium | RV artifact list contains only one star |
| F11 | medium | Curated data mix sources under the label "Gaia DR3" |
| F12 | medium | Binary search: most pairs are not demonstrably bound |
| F13 | medium | Gaia filter removes 92 % of the GCNS objects with G = 20–21 |
| F14 | low | Further points (presets, limits, documentation) |

## 2. Procedure and Limits of the Test

The following were tested:
- **Code:** `astrometry`, `catalog`, `fetchers`, and `analysis` completely; `main_window` and `dialogs` in essential parts. `gl_widget`, `diagrams`, `camera`, `recorder`, `spacemouse`, and `analysis_panel` only via searches and the operating test.
- **Operation:** real main window in a temporary copy, controlled via Qt. Tested were language, color and size modes, keys, all presets, time flow, four analysis modules, diagrams, search, filters, saving/loading state, CSV import, screenshot, and MP4 (0.8 MB generated).
- **Numerics:** comparison with my own Runge-Kutta integration and a complete pair search.
- **Reference data:** Gaia DR3 (NOIRLab), GCNS (VizieR mirror CfA), Bailer-Jones 2022 (VizieR `J/ApJ/935/L9`), NASA `pscomppars` (retrieved on the test date).

Not tested or not possible:
- The ESA archive responded with HTTP 429 throughout; CDS Strasbourg was unreachable. According to press reports, Gaia DR4 was released on the test date. A connection is plausible but not proven.
- **Mass, radius, and luminosity could therefore not be compared with Gaia DR3 (FLAME/GSP-Phot).** I checked them only for internal consistency.
- I could not reproduce the documented figure of 105,928 raw records; the published GCNS was used for checking instead.
- RUWE is not stored in the catalog. The RUWE condition can therefore not be verified on the package.
- 3D mouse only detected, not operated. Linux, macOS, installation, and NASA synchronization in the GUI not tested.

## 3. Findings and Proposed Corrections

### F1 (critical): Galactic potential
Location: `astrometry.py`, `propagate_positions_gal` (lines 205–229). Three errors:
1. The sign of the term `(1 − cos κt)` in `x_t` is wrong.
2. The sign of `c1` in `y_t` is wrong.
3. The velocities are not converted into the co-rotating system (`Ω × r` is missing), and the result is not rotated back.

Comparison with the numerical integration of an axisymmetric potential (same Oort constants, 120 random stars, median):

| Time | Distance error program | Distance error linear | Vector error program | Vector error linear |
|---|---|---|---|---|
| 0.1 Myr | 0.012 ly | 0.001 ly | 0.035 ly | 0.002 ly |
| 1 Myr | 0.94 ly | 0.12 ly | 3.5 ly | 0.22 ly |
| 5 Myr | 8.2 ly | 3.1 ly | 86.8 ly | 7.8 ly |

Example Gliese 710, minimum distance: program 2.14 ly, reference calculation 0.174 ly, linear 0.166 ly. The "Gliese 710" preset shows 2.18 ly in potential mode. The documentation recommends this mode precisely for long periods.

Correction (X toward the center, Y in the direction of rotation, quantities relative to the LSR):
```python
u = u0 - om * y0;  v = v0 + om * x0            # into the rotating system
xe  = (v - 2*om*x0) / (2*b_oort)
x_t = xe + (x0 - xe)*ck + (u/k)*sk
y_t = y0 + 2*a_oort*xe*t + (2*om/k)*((x0 - xe)*sk + (u/k)*(1 - ck))
z_t = z0*cn + (w0/nu)*sn
# form the difference star - Sun, then rotate back with a = om*t:
X =  dx*cos(a) + dy*sin(a);   Y = -dx*sin(a) + dy*cos(a)
```
This version was tested (60 stars): vector error 0.0002 / 0.001 / 0.02 ly at 1 / 2 / 5 Myr (linear: 0.18 / 0.72 / 7.1 ly). Gliese 710 gives 0.170 ly.

### F2 (critical): Encounter search in potential mode
Location: `analysis.py`, lines 604–635.
- The linear value remains as soon as the potential value is larger. Gliese 710 is therefore listed with 0.166 ly, while the 3D view shows 2.15 ly.
- Candidates are preselected only linearly; the grid has 11 points. For Gliese 710 this is about 20,000 years or about 1 ly per step.
- The Monte Carlo calculation is always linear, although the documentation names the selected model. Example: Gaia DR3 3600338081985998080 shows 1.204 ly with a 90 % range of 1.81–2.21 ly.
- The distance of the midpoint from the Sun is also calculated linearly.

Proposal: After F1, always adopt the potential value, refine it by golden-section search, apply the filters again, and perform the preselection with a larger threshold. Run the Monte Carlo calculation with the same model.

### F3 (high): Duplicates and invalid Gaia IDs
- **984 pairs** of one entry with and one without a Gaia ID lie < 2″ apart and differ by < 0.8 mag. In the great majority of cases it is the same star as a Gaia and a Hipparcos entry, such as θ Boötis, θ Persei, HD 189733, or HD 164595. Individual genuine close binaries may be included.
- The median 3D separation of the pairs is 6.8 ly because the parallaxes differ.
- **14 of 37 curated Gaia IDs exist neither at NOIRLab nor at GAVO/Heidelberg.** This looks like freely invented digits. For 13 of these stars (all except Scholz's Star) the genuine Gaia entry is also in the catalog, so they appear twice:

| Star | ID in the program (invalid) | Genuine entry in the catalog |
|---|---|---|
| Epsilon Eridani | 5164707970261630080 | 5164707970261890560 |
| 61 Cygni A | 1872046574983507456 | 1872046609345556480 (corrected; entered for 61 Cygni B in the program. The ID 1872046574983497216 first named here belongs to 61 Cygni B) |
| Luyten's Star | 3139847906304421632 | 3139847906307949696 |
| Teegarden's Star | 51614017603706240 | 35227046884571776 |
| Gliese 445 | 1129269407687924480 | 1129149723913123456 |
| Sigma Draconis | 2260715740748436608 | 2261614264931057664 |
| 82 G. Eridani | 4847957293277767680 | 4847957293278177024 |
| Delta Pavonis | 6431597101908141568 | 6427464123776727168 |
| Gliese 581 | 6317415984340072960 | 6322070093095493504 |
| Gliese 667 C | 5975663355421737344 | 5975663354131618304 |
| Gliese 436 | 4017811484210002816 | 4017860992519744384 |
| Zeta² Reticuli | 4720489964015403264 | 4722135642226902656 |
| Beta Pictoris | 4792774797545105664 | 4792774797545800832 |
| Scholz's Star | 3052222382820911744 | none in the catalog |

Consequences: The star count of 73,258 is about 1,000 (1.4 %) too high. The binary search reports "Gliese 445 – Gaia DR3 1129149723913123456, 75 AU" as a pair. 52 of 1,344 reported pairs are duplicates.

Proposal: Use the official table `gaiadr3.hipparcos2_best_neighbour`, then perform a positional match with proper motion, keep exactly one record per star, and check every ID against Gaia. Also match by position in `_ingest_star` (`catalog.py`).

### F4 (high): Luminosity of the curated stars
`from_dict` resets the placeholder L = 1.0 only for non-curated stars (`catalog.py`, lines 420–426). 71 of 75 stars are affected. Confirmed in the info card:

| Star | Display | from displayed R and T |
|---|---|---|
| Sirius A | 1.000 L☉ | 25.7 L☉ |
| Arcturus | 1.000 L☉ | 196 L☉ |
| Proxima Centauri | 1.000 L☉ | 0.0018 L☉ |

Proposal: For all stars except the Sun, treat L = 1.0 as "unknown" and calculate it from R and T.

### F5 (high): Spectral classes and temperatures
- **No color:** 1,287 stars have exactly 5,600 K (1,285 without BP−RP). 464 of them are classified as White Dwarfs (M > 9.5 and T > 4,200 K), 823 as G stars. 1,255 are fainter than M = 7 and hence not G main-sequence stars. Example from the random sample: Gaia DR3 3825820772648802688 (M ≈ 12.4) is listed as "D". The figure of 4,578 White Dwarfs is thus too high by up to about 10 %.
- **Old dwarf prefix:** Types such as `dM4`, `dK6`, `dG8` are read as White Dwarf (47 stars, e.g. Gl 867B, Gliese 12).
- **L instead of M:** Of 3,224 L objects, 2,586 are brighter than M_G = 15.2 (value of TRAPPIST-1, M8V), 677 brighter than 14. Conversely, 1,200 fainter objects are in class M. This is visible in the HRD as a backward bend at M 14–17. Cause: The color-temperature curve is too cool for M6/M7 (2,429 and 2,103 K for catalog stars of type M6/M7; about 2,800 and 2,650 K are customary). In addition, BP is systematically distorted for faint red stars.
- **Borderline cases:** HIP 23342 (`O...`, 3,746 K) as an O star; Capella with type "M1: comp", because the longer text wins in merging; GJ 4035 (`dK8`) with 11,000 K.
- **Placeholders:** 4,525 of 4,578 White Dwarfs have R = 0.012 R☉, 4,524 have 0.62 M☉. 3,062 M stars lie at the lower limit of 0.08 M☉. This should appear as an estimate in the info card.
- **Magnitudes:** Gaia G and Johnson V are mixed without marking (TRAPPIST-1: V 18.8 versus G 15.6; Gliese 710: V 9.69 versus G 9.06).

Proposal: Without color, assign class "unknown" or derive it from M_G. Handle `d[OBAFGKM]` and `sd` before the White Dwarf test. Determine White Dwarfs via a color-magnitude condition or the Gentile Fusillo et al. (2021) catalog. Classify ultracool dwarfs via M_G or G−RP instead of BP−RP.

### F6 (high): Gaia batch download
`SELECT TOP n` without `ORDER BY` and without magnitude, error, or quality condition (`fetchers.py`, lines 154–166). Only afterwards are the data filtered locally and sorted by "nearest stars".

Test via NOIRLab: 250 ly, G ≤ 14.5, at most 12,000 stars. Result **5,086** stars, although the 200 ly package alone contains 43,002 Gaia stars with G ≤ 14.5. At 1,000 ly the selection becomes even more arbitrary. The log does not show the truncation.

Further: `radius_gspphot` is read but never queried. Single lookups store no errors and do not pass through the quality filter, yet log `quality_filter_applied: true`. Betelgeuse is listed with 180 R☉ (internal upper limit) and 3,150 K (default value).

Proposal: Move the conditions into the ADQL, use `ORDER BY parallax DESC`, query in distance shells, and give a clear warning when the row count reaches the limit.

### F7 (high): Losses in the spatial scan
Cells are capped at 64 and 48 stars (`analysis.py`, lines 381–411), the time slices at 48. Comparison with a complete search:

| Window | Approach | Radius | Program | complete |
|---|---|---|---|---|
| ±0.1 Myr | 0.5 ly | 50 ly | 32 | 32 |
| ±0.1 Myr | 0.5 ly | 150 ly | 619 | 619 |
| ±1 Myr | 0.25 ly | 100 ly | 227 | 226 (rounding in the comparison) |
| ±5 Myr | 0.1 ly | 100 ly | **37** | **55** |

The loss in the longest window is 33 %, and the computing time (19 s) is longer than that of the complete search (2 s). Proposal: complete blockwise search up to about 25,000 stars (23 s for 22,831 stars), no capping.

### F8 (medium): Monte Carlo error calculation
The approach (samples in observation space, percentiles) makes sense. Limitations:
- "6D" is 4D: parallax, two proper motions, RV. Correlations are missing; Bailer-Jones (2022) uses the full covariance with 1,000 samples and a potential.
- 240–260 samples: σ for Gliese 710 varies by 6 %, the 95 % limit between 0.176 and 0.182 ly.
- `hash()` as seed (line 288) is random per program start in Python. The errors change with every start (documentation ± 20,539 yr, test ± 21,690 yr). `zlib.crc32` is better.
- The nominal value is displayed, not the median.
- Parallax zero point (Lindegren et al. 2021) and RV corrections (Katz et al. 2023; Blomme et al. 2023) are missing. In the near range this is mostly small.

### F9 (medium): Spurious encounters
- Eight stars have an RV but proper motion 0: HD 99492, ψ¹ Dra B, TOI-1801, TOI-1693, TOI-674, μ Leo, β UMi, γ¹ Leo. The info card shows an approach of 0 ly to the Sun for them. The search itself excludes them.
- For 23,804 stars without RV, today's distance is given as "closest approach" (test: 28.49 ly, year 2016), without a note on this line.

Proposal: Show "cannot be determined" in both cases and add the proper motions.

### F10 (medium): RV artifacts
Only WD 0810-353 is stored. **GJ 1087 (EGGR 290, Gaia DR3 3320184202856435840)** appears with 0.77 pc in 19,000 years. The summary of Bailer-Jones (2022) considers this RV (−414 km/s) unreliable. Gaia DR3 has no templates for White Dwarfs; in the package, 277 objects listed as "D" have an RV, five of them above 150 km/s. All RVs of White Dwarfs should be marked as uncertain. `rv_expected_sig_to_noise` and `rv_template_teff` are also helpful. 1,044 stars have an RV error above 10 km/s.

### F11 (medium): Mixing of sources
For "Gaia DR3 + Curated" entries the RV often does not come from DR3, but the error does:

| Star | RV program | RV Gaia DR3 | Error (both) |
|---|---|---|---|
| Gliese 710 | −14.53 | −14.42 | 0.256 |
| Proxima | −22.204 | −21.943 | 0.216 |
| 61 Cygni B | −64.07 | −65.97 | 0.117 |
| Gliese 832 | 13.36 | 12.72 | 0.126 |
| Gliese 876 | −1.52 | −2.09 | 0.146 |

In some cases parallax or proper motion also differ (Gliese 876: 213.867 versus 214.038 mas; 61 Cygni B: μα 4105.8 versus 4164.2). Proposal: always take value and error from the same source and state the source for each quantity.

### F12 (medium): Binary search
- 1,166 of 1,344 pairs (default 1.5 ly, 3 km/s, 150 ly) exceed the escape velocity with the displayed values. This is partly due to measurement and orbital-motion errors, but "physically bound" is not proven this way.
- The 3D separation contains the parallax error. 0.14 ly at 100 ly (figure in the documentation) are about 9,000 AU. Separation and orbital period are therefore often meaningless for close pairs. Better: projected separation and Δv limit from Kepler, as in El-Badry et al. (2021).
- Stars without RV are excluded, contrary to the documentation.

### F13 (medium): see Section 4.2

### F14 (low)
- **Scholz preset:** Jumps to −68,000, label "−70,000 yr, ~0.8 ly". At the target time the star is 3.05 ly away. −78,400 and 1.05 ly are calculated.
- **Time limit:** During playback the epoch runs beyond +5 Myr (test: 5,200,854), while the input field stays at 5,000,000.
- **Exoplanet assignment:** The comment names 18–20″, the threshold 0.99999995 corresponds to 65″. HD 41004 A b and B b are attached to the same star. For some planets the NASA distance differs from that of the star (GJ 411: 18.5 versus 8.3 ly; VHS J1256: 41.4 versus 69.0 ly). Use the stellar distance for lists.
- **Not linked** (NASA ≤ 200 ly, host star missing or not assigned): HD 184010 b, c, d; HD 6860 b (Mirach); 2MASS J01033563-5515561 AB b.
- **Exoplanet marking:** 28 linked planets carry the flag "controversial" in the NASA source (including GJ 667 C e–g, τ Cet f–h, Kapteyn c); in the program they are called "confirmed". `pscomppars` also contains calculated radii and minimum masses; this should be displayed.
- **β Pic/AB Dor group:** A common center (−10, −16, −9) with 5.5 km/s does not capture AB Doradus according to customary literature values (about −7, −28, −14).
- **Halo:** population from 120 km/s v_LSR, stream group from 120 km/s |v|, documentation "> 180 v_LSR", Toomre diagram 200. Unify.
- **Key E** is both menu shortcut and flight key (found in the code, effect not tested individually).
- **Documentation:** κ = 36.0 instead of 36.7 km/s/kpc (T ≈ 171 instead of 167 Myr); solar height 67.8 ly versus 65.2 ly in the code; the unit of k is incomplete.
- **Invalid state file:** The error is caught on manual loading, but by then some of the values have already been adopted.
- **Package:** 100 and 150 ly catalogs and LaTeX auxiliary files are in the folder. The `.gitignore` covers only the 100 ly file.
- `DBSCAN`: the comment names 160 km/s, 350 km/s are used.

## 4. Sample Checks

### 4.1 Stellar parameters versus Gaia DR3
Random selection (Python `random.seed(20261202)`): 12 × "Gaia DR3", 6 × "Gaia DR3 + Hipparcos", 2 White Dwarfs, plus Gliese 710. Source: NOIRLab `gaia_dr3.gaia_source`. Notation program / Gaia; one value = identical within rounding.

| Gaia DR3 ID | Parallax (mas) | RV (km/s) | G (mag) | BP−RP | T_eff program / GSP-Phot | Class |
|---|---|---|---|---|---|---|
| 55729541423485824 | 22.8337 | – | 15.473 | 3.087 | 3090 / 3090 | M |
| 231618931920424704 | 29.3036 | −31.329 | 8.066 | 0.962 | 5243 / 5243 | K0 |
| 328109186153130496 | 20.6433 | −22.168 | 11.739 | 1.854 | 3834 / – | K |
| 1179764607826002688 | 19.0382 | – | 16.252 | 0.158 | 8755 / – | D |
| 1422012892308493568 | 21.2411 | – | 16.142 | −0.193 | 14325 / – | D |
| 2396779703232453120 | 22.9944 | 10.320 | 6.654 | 0.618 | 6342 / 6341 | F7V |
| 2566959742157621760 | 16.6783 | 3.375 | 13.827 | 2.585 | 3177 / – | M |
| 2808854877248978304 | 45.1255 | −21.243 | 11.365 | 2.354 | 3340 / – | M4 |
| 3347826784173590656 | 44.5629 | 22.737 | 9.871 | 1.896 | 3783 / – | M0 |
| 3410154456217987584 | 20.6334 | – | 13.711 | 2.707 | 3099 / – | M |
| 3812355328621651328 | 55.0090 | 4.185 | 6.298 | 0.937 | 5366 / 5366 | G |
| 3825820772648802688 | 50.3289 | 25.421 | 13.936 | – | **5600 / –** | **D (wrong, F5)** |
| 4078292586828191872 | 23.1203 | – | 15.745 | 0.414 | 7222 / – | D |
| 4270333493893942528 | 16.3234 | −25.528 | 14.364 | 2.622 | 3153 / – | M |
| 4567274927017734400 | 62.9098 | −36.947 | 12.456 | 2.966 | 2944 / – | M |
| 4569849605289270016 | 18.6432 | −25.822 | 13.409 | 2.479 | 3247 / – | M |
| 5800968686101238272 | 19.2139 | – | 16.787 | 3.678 | 2560 / – | M |
| 6261297199214270464 | 36.5108 | −7.851 | 12.033 | 2.431 | 3181 / 3181 | M |
| 6631770869026896512 | 59.7805 | 16.219 | 9.883 | 2.087 | 3652 / 3652 | M3 |
| 6815274691072259200 | 24.5407 | −28.918 | 14.613 | 2.877 | 2995 / – | M |
| Gliese 710 (4270814637616488064) | 52.3963 | **−14.53 / −14.42** | **9.69 (V) / 9.063** | 1.694 | 4250 / – | K7V |

Result: Parallax, both proper motions, RV, G, and BP−RP agree in 20 of 20 random cases. Hence the distance 1000/π also agrees. For 14 of the 20 stars a Gaia temperature is missing: for 13 the program supplies it from the color, one (without color) receives the substitute value 5,600 K and is thereby misclassified. Spectral classes without a text entry are derived by the program itself; they are not Gaia data. Mass, radius, and luminosity are program estimates and were not checked against Gaia (Chapter 2).

### 4.2 Cleaning of the Gaia catalog
Comparison with the Gaia Catalogue of Nearby Stars (GCNS, Smart et al. 2021), π ≥ 16.308 mas:

| Quantity | Value |
|---|---|
| GCNS objects | 72,803 |
| of which in the program | 71,599 (98.3 %) |
| Program Gaia objects | 71,704 |
| of which not in the GCNS | 105 (0.15 %), including 47 as "D" |
| Loss G = 17 / 18 / 19 | 0.4 % / 1.3 % / 17 % |
| **Loss G = 20** | **812 of 879 (92 %)** |

All 71,682 Gaia entries with errors satisfy the error and SNR condition.

Assessment: The result is very pure and practically complete for bright stars. The bulge artifacts have been removed effectively. However, the procedure is **an in-house development and not the customary practice**. Customary for the solar neighborhood are the GCNS probability (> 0.38), `fidelity_v2` > 0.5 (Rybizki et al. 2022), for CNS5 a cut in `ipd_gof_harmonic_amplitude`, plus the parallax zero point. RUWE < 1.4 alone is unsuitable for nearby binaries; doing without it for bright stars is therefore well founded. The weak point is the fixed cut at G ≥ 17.5: σ_π ≤ 0.5 mas and SNR ≥ 30 rejects genuine brown dwarfs and cool White Dwarfs. Statements on completeness should mention this. For filtering on 1/π distances, SNR ≥ 10 is sufficient.

Proposal: Use `fidelity_v2` or GCNS membership as the main criterion and the present filter only as a fallback; store RUWE as well; describe G = 20–21 separately.

### 4.3 Stellar encounters
Comparison with Bailer-Jones (2022). In that table, 17 stars are within 61 pc today; all 17 are present in the program. Values of the program (linear; 90 % range with 20,000 samples) and the literature (median):

| Gaia DR3 | Program d (pc) | 90 % | t (kyr) | Literature d (pc) | t (kyr) |
|---|---|---|---|---|---|
| 4270814637616488064 (Gl 710) | 0.0508 | 0.0469–0.0550 | 1284 | **0.0636** | 1292 |
| 5544743925212648320 | 0.1135 | 0.1096–0.1177 | 29 | 0.1172 (artifact) | 29 |
| 1952802469918554368 | 0.569 | 0.567–0.571 | 83 | 0.568 | 83 |
| 3054509410098672000 | 0.598 | 0.592–0.604 | −557 | 0.616 | −557 |
| 3600338081985998080 | 0.606 | 0.547–0.675 | 1015 | 0.658 | 1008 |
| 5469802896279029504 | **4.879** | 4.42–5.44 | 12250 | **0.348** | 11119 |
| 3320184202856435840 | 0.771 | 0.741–0.804 | 19 | 0.777 (unreliable) | 19 |
| 5346007675222666752 | 0.860 | 0.852–0.867 | −284 | 0.868 | −285 |
| 3260079227925564160 | 0.862 | 0.846–0.880 | 930 | 0.862 | 929 |
| 6224087389269263488 | 0.873 | 0.791–0.959 | −1723 | 0.909 | −1722 |
| 5553958176239495040 | 0.892 | 0.837–0.956 | −308 | 0.890 | −309 |
| 3972130276695660288 | 0.925 | 0.916–0.933 | −522 | 0.900 | −522 |
| 1926461164913660160 (Ross 248) | 0.930 | 0.927–0.933 | 36 | 0.935 | 36 |
| 5853498713190525696 (Proxima) | 0.952 | 0.945–0.959 | 27 | 0.958 | 27 |
| 899893234465049216 | 0.999 | 0.797–1.332 | 1135 | 0.879 | 1122 |
| 3142271161216457472 | 1.002 | 0.920–1.099 | −455 | 0.936 | −456 |
| 6726602067616477056 | 1.013 | 0.986–1.041 | −2058 | **0.815** | −2057 |

Evaluation:
- Up to about 1 million years the linear prediction is good; the times mostly agree to 1 %. Beyond that the potential is decisive (rows with 2 and 12 Myr).
- **Gliese 710:** 0.166 ly = 0.051 pc. This matches de la Fuente Marcos (2022: 0.052 pc, 90 %: 0.048–0.056) and Bobylev & Bajkova (2022: 0.052 ± 0.002 pc), but **not** Bailer-Jones (2022: 0.0636 pc, 90 %: 0.0595–0.0678). The 90 % ranges do not overlap. The DR3 RV and a zero point of 0.035 mas change the program only to 0.0512 pc. My potential calculation gives 0.053 pc; the cause of the difference remains open.
- **Scholz's Star:** 0.322 pc, −78.4 kyr. Literature (de la Fuente Marcos 2022): 0.330 pc (0.317–0.345), −79.9 kyr (−81.1 to −78.6). Good agreement; the time lies just outside the interval. This star was not found in the Bailer-Jones table.
- The statement in `DETAILS_LOCAL_SPACE_3D.tex` that **both** values agreed "very well with Bailer-Jones (2022)" must therefore be corrected.
- The program lists 25 stars below 1 pc: 14 of them in Bailer-Jones, α Cen A/B, Scholz, and 8 spurious cases (F9).
- The error widths are plausible for short periods. For long ones the contribution of the potential is missing.

### 4.4 Positions in the past and future
Linear model, values from the program presets:

| Preset | Epoch | Distance program | Label in the program |
|---|---|---|---|
| Barnard's Star | 11,800 | 3.768 ly | ~3.8 |
| Alpha Centauri | 29,700 | 3.163 ly | ~3.0 |
| Ross 248 | 38,000 | 3.035 ly | ~3.0 |
| Gliese 445 | 46,000 | 3.333 ly | ~3.5 |
| Sirius | 62,000 | **8.215 ly** | ~7.8 |
| Scholz's Star | −68,000 | **3.053 ly** | ~0.8 |
| Gliese 710 | 1,290,000 | 0.243 ly | ~0.16 (minimum at 1,286,348) |

For the Sirius preset, the program's own minimum is 8.17 ly in the year 47,658. Presets should be fed from the calculated minima.

### 4.5 Exoplanets versus NASA Exoplanet Archive
- **Full check:** All **1,380 of 1,380** planets of the package are present in `pscomppars`. Period, semi-major axis, eccentricity, radius, mass, and equilibrium temperature agree without any deviation > 0.1 %. No planet is missing within 250 ly.
- **Individual check** (`random.seed(7)`, 20 planets; year, method, and distance compared additionally): GJ 393 b, GJ 433 b, GJ 436 b, GJ 1148 b, HD 222237 b, 55 Cnc c, HD 101581 b, HD 40307 g, HD 216520 c, HIP 57274 d, TOI-5799 b, HD 20782 b, HD 23472 f, TOI-833 b, 91 Aqr b, HD 8574 b, HIP 91258 b, TOI-1774.01, HD 183579 b, HD 70573 b. Result 20/20 in agreement. HD 40307 g is considered controversial in the source.
- 1,156 planets are linked to 757 stars, as documented. Anomalies under F14.

## 5. Comparable Free Programs

| Program | Free | Common ground | Difference from Local Space 3D |
|---|---|---|---|
| **Gaia Sky** 4.0.0 (2 December 2026, MPL 2.0) | yes | 3D flight, Gaia catalogs, proper motion and RV; closest relative | No encounter search, error calculation, or binary analysis on the pages read |
| **OpenSpace** 0.22.1 (MIT) | yes | 3D universe, NASA exoplanets | General tool; stellar motion not mentioned on the pages read |
| **Celestia** (GPL) | yes | 3D flight through stars | Project page not retrievable, functions not verified |
| **100,000 Stars** (Chrome Experiment) | yes | 3D environment in the browser, 119,617 stars according to a search result | No analysis tools mentioned on the page |
| **Stellata**, "Hail Mary" star map | yes | Browser 3D according to search results (Hail Mary: 53,800 nearest stars from Gaia DR3) | From search results only, not checked myself |
| **SpaceEngine** 0.991 | no (purchase via Steam) | 3D universe | commercial |

**Conclusion:** Freely available 3D programs exist; Gaia Sky is the most capable comparison. In the sources found, none offers the combination of interactive 3D time evolution, pairwise encounter search with Monte Carlo errors, moving groups, binaries, HRD/Toomre diagrams, and stellar end-state candidates. This is not an exhaustive market survey.

## 6. Recommended Order of Corrections

1. F1 and F2, with a regression test against a numerical integration. Deactivate the potential mode until then.
2. F3, F4, F5: regenerate the catalog, adapt figures in README, documentation, and CITATION.
3. F6, F7, F9, F10.
4. F8, F11, F12, F13, then F14.
5. Plan Gaia DR4 (released on 2 December 2026 according to the press) for v1.2. The texts should clearly name the data release "Gaia DR3".

## 7. Sources

- Bailer-Jones (2022): [arXiv 2207.06258](https://arxiv.org/abs/2207.06258), [table and notes](https://bailer-jones.www3.mpia.de/stellar_encounters_gdr3.html)
- de la Fuente Marcos (2022): [Scholz, HD 7977](https://doi.org/10.3847/2515-5172/ac842b), [Gliese 710](https://docta.ucm.es/entities/publication/aab00fb2-980e-4f00-84ae-a8a5ad8f47d1)
- Bobylev & Bajkova (2022): [arXiv 2206.14443](https://arxiv.org/abs/2206.14443)
- Rybizki et al. (2022): [arXiv 2101.11641](https://ar5iv.labs.arxiv.org/html/2101.11641); GCNS, Smart et al. (2021), A&A 649, A6, VizieR `J/A+A/649/A6`
- [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/)
- [Gaia Sky](https://gaiasky.space/), [OpenSpace](https://www.openspaceproject.com/), [SpaceEngine](https://spaceengine.org/), [100,000 Stars](https://stars.chromeexperiments.com/), [Stellata](https://awesome.ecosyste.ms/projects/github.com%2Falexmensch%2Fstellata)
- Gaia DR4 (secondary source): [Cosmic Herald](https://cosmicherald.com/article/gaia-dr4-release-dormant-black-holes-giant-planets-december-2026)

From expert knowledge without own retrieval: temperature scale M6/M7, AB Dor velocity, GCNS threshold 0.38, Katz 2023, Blomme 2023, Lindegren 2021, El-Badry 2021, Gentile Fusillo 2021, CNS5 detail from a search result. The assessment of EGGR 290 comes from a summarized text passage.

## 8. Revision after the Test

The addenda document the stepwise revision from v1.1.0 to v1.2.0 in chronological order. Each addendum gives the state at its time; figures may be superseded in later addenda.

### Addendum 1: Galactic potential and encounter search (F1, F2)

F1 and F2 have been corrected at the author's request (`astrometry.py`, `analysis.py`, display of the approach to the Sun in `main_window.py`). Regression test: `tests/test_galactic_potential.py`. Chapters 1 to 7 continue to describe the original state v1.1.0.

### Addendum 2: Catalog and spectral classes (F3 to F5)

F3, F4, and F5 have been corrected (catalog `data/local_stars_200ly.json.gz` regenerated with `tools/clean_catalog.py`, every change in `tools/catalog_cleanup_log.csv`; code in `astrometry.py`, `catalog.py`, `main_window.py`). Regression test: `tests/test_catalog_quality.py`. References: SIMBAD (HIP–Gaia), Hipparcos-2 (VizieR I/311), table of Pecaut & Mamajek, Gentile Fusillo et al. (2021). Additionally found and corrected in the process:
- **Wrong HIP/name assignment:** 188 stars carried a HIP number whose Gaia ID belongs to another star according to SIMBAD (often swapped components). All of them also lie more than 1″ from the Hipparcos position. Others without a SIMBAD assignment were recognized by position and magnitude. Example: "Dubhe" was attached to a star with G = 15.9. Moved: 189 designations, newly from Hipparcos: 19 stars, removed: 2 designations.
- **61 Cygni A/B:** Gaia ID and parallax were swapped.
- **Epoch of curated stars:** J2000 coordinates were marked as epoch 2016 (166″ for Barnard's Star). 22 stars corrected, a further 15 by adopting the Gaia data or relabeling.

Key figures: stars 73,258 → 72,144; White Dwarfs 4,578 → 3,939; L objects 3,224 → 368. Of the 3,839 White Dwarfs according to Gentile Fusillo et al. (P > 0.75) in the catalog, 3,831 are listed as such; 107 listed ones do not appear there.

### Addendum 3: Data download, spatial scan, and radial velocities (F6, F7, F9, F10)

F6, F7, F9, and F10 have been corrected. Regression test: `tests/test_fetch_and_encounters.py` (without network access).
- **F6** (`fetchers.py`, `dialogs.py`, `astrometry.py`): All conditions including the quality filter are in the ADQL; query in distance shells with `ORDER BY parallax DESC` and page-by-page continuation. If the star limit is reached, a warning appears, and the log contains `truncated` and `complete_to_ly`. Default star limit 100,000 (previously 12,000), upper limit 300,000. Test NOIRLab, 250 ly, G ≤ 14.5: with 12,000 stars now 12,000 (previously 5,086; complete to 121 ly, warning), with 100,000 stars 72,118 (complete, 114 s). All Gaia stars of the 200 ly package are included (exception: three DR2 numbers, see F9), and conversely none is missing from the package. `radius_gspphot` is no longer read (not in `gaia_source`). Single lookups store errors, are checked, and are logged truthfully; stars that do not pass the filter are adopted with a warning. SIMBAD mirror added. Red supergiants: temperature and bolometric correction according to Levesque et al. (2005), Betelgeuse 3,710 K and 516 R☉ (previously 3,150 K and 180 R☉; without extinction correction). Not tested: ESA (error 429) and CDS (unreachable).
- **F7** (`analysis.py`): The cell search with capping is replaced by a complete blockwise search of all pairs. Comparison with an independent search (cleaned catalog): ±5 Myr, 0.1 ly, 100 ly: 42 of 42 (old search 27); ±1 Myr, 0.25 ly, 100 ly: 186 of 186; ±0.1 Myr, 0.5 ly, 150 ly: 564 of 564; galactic potential ±5 Myr, 0.3 ly, 55 ly: 37 of 37. Run time: 6,985 stars 1.3 s (previously 19 s); 22,361 stars 12 s (previously 6 s); 48,983 stars (entire package) 50 s, in the potential 70–76 s (previously about 300 s).
- **F9** (`main_window.py`, `analysis.py`, catalog): Without RV or proper motion the info card shows "cannot be determined". Proper motions added for seven stars (Gaia DR3 or Hipparcos-2). Additionally found: Nine entries carried Gaia **DR2** numbers and were duplicates of existing stars, including GJ 1151, GJ 1214 (Onkaria), μ Leo, and HD 99492; they have been merged, and the planets are now attached to the correct star. No star with RV is without proper motion any more. Five entries without RV remain without proper motion (four entries of the NASA list and GJ 3418).
- **F10** (`analysis.py`, `analysis_panel.py`, `main_window.py`): GJ 1087 added. Marked with a reason in info card and encounter list: known artifacts 2, White Dwarfs 24, RV errors above 10 km/s 1,043, speed above 160 km/s 388. Correction: Of the 277 "White Dwarfs" with RV named in Chapter 3 (F10), most were misclassified stars (F5); 29 remain, only two of them with Gaia RV (both artifacts). The other RVs are literature values and mostly contain the gravitational redshift. `rv_expected_sig_to_noise` and `rv_template_teff` are not queried.

Catalog: 72,144 → 72,135 stars (9 duplicates removed).

### Addendum 4: Error calculation, sources, binaries, and further points (F8, F11 to F14)

F8 and F11 to F14 have been corrected, with the limitations named below. Regression test: `tests/test_binaries_and_sources.py`.
- **F8** (`analysis.py`): Correlations of parallax and proper motion from Gaia DR3 (72,735 stars) enter the samples; 2,000 instead of 240–260 samples; seed `zlib.crc32`, hence reproducible; the median is displayed as well; the label names the quantities actually varied instead of "6D". Not applied: parallax zero point and RV corrections (noted in the code).
- **F11:** All 43 "Gaia DR3 + Curated" stars now consistently carry the DR3 solution with its errors; values changed for 18. Where DR3 has no RV, it counts as a literature value. The info card names the source of astrometry and RV separately. Gliese 710: 0.167 ± 0.009 ly in 1.296 Myr (linear). The note text still names 1.29 million years and ~0.16 ly.
- **F12** (`find_wide_binaries`): Projected separation at common distance, parallaxes checked only for consistency, tangential Δv against escape velocity (3 σ), stars without RV allowed. Result (150 ly, 1.5 ly, 3 km/s): 2,778 pairs consistent with binding. With randomly exchanged velocities 27 (1 %) remain; the test does not cover star clusters. Without the new check box "Only pairs consistent with binding" 3,235 pairs. The condition is necessary, not proof. Limit of the method: orbital motion in close subsystems; α Cen A–Proxima is therefore listed only as "co-moving". Run time for the entire package 13 s.
- **F13:** GCNS membership is the main criterion of the package: 1,098 GCNS objects added (82 more without G magnitude not), 44 sources without GCNS entry, RV, and other designation removed. Sources outside the GCNS with RV remain. RUWE is stored and displayed. For downloads beyond 200 ly the in-house filter still applies; its losses at G ≥ 19 are named in the code. `fidelity_v2` is not used.
- **F14:** Scholz preset −78,400 years, 1.05 ly; epoch limited to ±5 Myr; planet assignment by position now really 20″, planet distance = distance of the host star; Mirach added (HD 6860 b linked); "controversial" (29 planets in the list), minimum masses, and estimated radii/masses marked; β Pic and AB Dor separated (Gagné et al. 2018); halo everywhere from 180 km/s |v_LSR|; side view on key V instead of E; an invalid state file restores the previous state; DBSCAN comment and `.gitignore` corrected. Unchanged: HD 184010 (DR3 parallax 16.294 mas = 200.2 ly, outside), 2MASS J0103 AB b (no star in the catalog), HD 41004 A b/B b, files in the package folder.

Catalog: 72,135 → 73,189 stars (without the Sun), 1,157 linked planets, 48,989 stars with RV (including the Sun). Reference file: `tools/reference/gaia_gcns.csv.gz`. The documentation followed in Addendum 5.

### Addendum 5: Documentation

The documentation has been adapted: `README.md`, `README_GER.txt`, `README_EN.txt`, both `DETAILS_…tex` (PDF regenerated with LuaLaTeX, 12 pages each at the time), `CITATION.cff`, `NOTICE`, `THIRD_PARTY_NOTICES.txt`, and the program help. Version number 1.2.0 (assumption, since catalog and methods change).
- Corrected: κ = 36.0 km/s/kpc (171 Myr; the code already calculated this way), solar height 65.2 ly, unit of k, halo threshold, Toomre circles (50 and 180 km/s), error table recalculated, Monte Carlo and binary description, statement on Bailer-Jones, key V in the help.
- Additionally found: The position errors in the table of time horizons did not match the error formula of the document (e.g. "0.05–0.5 ly" instead of 0.7–1.7 ly at 1 km/s and 0.2–0.5 Myr). A "protection of verified objects" in live downloads does not exist in the code. Canopus (310 ly) was named as part of the 200 ly catalog. IK Pegasi: 150.5 instead of 154.2 ly (parallax of the catalog).
- Gliese 710 preset set to 1,296,000 yr and ~0.17 ly (at 1,290,000 yr the star would still be about 0.34 ly away); note text in the catalog accordingly, also in `tools/clean_catalog.py`.
- Removed: the non-reproducible figure 105,928 and statements based on it. The section "New in v1.1.0" of the README files keeps the figures of that time and is marked accordingly.
- Open: ESA and CDS download, Linux and macOS, comparison with FLAME/GSP-Phot, the cause of the difference from Bailer-Jones for Gliese 710, and the excess of 15 % in the cones toward the Galactic Center.

### Addendum 6: Hertzsprung-Russell diagram

The HRD of the interim version v1.2.0 was unrealistic below about 3000 K. The cause was the correction of F5: For M_G > 13.35, T_eff was calculated from M_G alone, so that 8,558 of 10,877 Gaia stars below 3000 K lay on one line. The edge at 3000 K came from v1.1.0 (mixture of GSP-Phot and color temperatures, accumulation at the GSP-Phot limit). Corrected:
- **Photometry:** Catalog and live download now contain G, BP, RP, signal-to-noise of BP and RP, and the BP/RP flux excess (`gaia_phot`; reference `tools/reference/gaia_photometry.csv.gz`, NOIRLab). All 72,736 Gaia entries are covered.
- **Quality criterion:** signal-to-noise BP ≥ 20, RP ≥ 30; corrected flux excess within 5 σ (from G = 18: 10 σ; not applied for G < 4).
- **Temperature:** one relation per kind of star (dwarfs: smoothed table of Pecaut & Mamajek; giants: Mucciarelli et al. 2021; White Dwarfs: Gentile Fusillo et al. 2021), no GSP-Phot. G−RP replaces an uncertain BP−RP down to M_G = 15.2. Without a clean color, T_eff is estimated, marked as such in the info card ("≈ …, estimated"), and not shown in the HRD.
- **Bolometric correction BC_G:** M_bol − M_G of the same table throughout (previously a jump at 4100 K and a deviation of about 0.1 mag for G stars).
- **Diagram:** three variants: observed M_G vs. BP−RP (default, 59,854 stars), observed M_G vs. G−RP (65,164), derived log L vs. T_eff (63,237). M_V and M_G are no longer mixed; Sun at M_G = 4.67.

Check: `tests/test_hrd.py` (12 tests: scatter, no jump, no accumulation at 3000 K, median versus Pecaut & Mamajek to 80 K, BP errors, catalog round trip), all 48 tests passed; diagrams rendered and inspected. Classes: F 2,015 → 2,192, G 4,087 → 4,076, K 8,191 → 8,299, M 53,168 → 52,891, Red Giants 272 → 268; D, L, T, Y unchanged. Binary search (masses changed): 2,778 → 2,773 pairs. Live download via NOIRLab tested; the new columns of ESA and CDS/VizieR were untested because the services were unavailable (follow-up check: Addendum 7).

Limits: Metallicity and extinction are not taken into account. For dwarfs later than about M8, Gaia photometry gives no temperature; the derived main sequence therefore ends at M_G ≈ 15.2. Older records without quality data (caches, 100/150 ly files) are regarded as clean down to G = 17.

### Addendum 7: Follow-up check of the fallback archives ESA and CDS/VizieR

As of 3 December 2026. The reason is the point left open in Addendum 6: Since then, the live download has queried additional photometry columns whose names, meaning, and units at ESA and CDS/VizieR had not yet been checked. Catalog and HRD of the package are not affected; their photometry comes entirely from NOIRLab. Program and data were not changed.

**Availability:**
- **ESA:** The server is reachable but rejects queries with HTTP 429 (message: queue of anonymous users full with 50 jobs). Six further attempts at intervals of 40 s also failed.
- **CDS Strasbourg:** The TAP service `tapvizier` does not respond. The VizieR notice page (as of 9 November 2026) names a cybersecurity incident because of which systems were taken offline.
- **NOIRLab:** A first query with the new columns returned 48 stars after 77 s; a later one was aborted after 90 s. The program waits up to 300 s.

**Result:**

| Question | ESA | CDS/VizieR |
|---|---|---|
| Column names present | yes, all queried columns (column list of table `gaiadr3.gaia_source`, 154 columns) | yes, all 23 queried columns of `I/355/gaiadr3` (mirrors IDIA and CfA) |
| Meaning and unit | not checked with values; same column names as at NOIRLab | confirmed by column description and comparison of values |
| Complete TAP query | open | open |

**Comparison of values VizieR versus NOIRLab:** Field of the Hyades (α = 66.75°, δ = +15.87°, radius 7°, parallax > 16.35 mas), processed with the program routine `_gaia_row_to_star`, compared with `tools/reference/gaia_photometry.csv.gz`:

| Mirror | Rows | compared | largest deviation | different quality class |
|---|---|---|---|---|
| IDIA (South Africa) | 688 | 671 | 0.0001 mag (magnitudes), 0.32 % (signal-to-noise), 0.0005 (flux excess) | 0 |
| CfA (Harvard) | 430 | 421 | 0.0001 mag, 0.32 %, 0.0005 | 0 |

The remaining 17 and 9 rows, respectively, are not in the reference file or lack complete photometry. The deviations are within rounding. CfA returned 258 rows fewer for the same field and is therefore currently unsuitable as a complete source.

**Other servers:** No substitute for the complete query was found. Via the interface tested (`asu-tsv`), the mirrors IDIA and CfA returned data only when searching by position or Gaia number, not when searching by parallax alone. ARI Heidelberg responded with HTTP 503, AIP Potsdam with an error page or HTTP 405. GAVO Heidelberg responds; the table `gaia.dr3lite` contains the magnitudes, its quality data were not checked. The mirrors in Japan, India, China, and Canada were unreachable.

**Observation on the quality criterion (Addendum 6):** Proxima Centauri slightly exceeds the limit of the flux excess (5 σ) and is therefore missing from both observed diagrams; in the derived diagram the star is shown with literature values.

**Still open:** real download via the TAP services of ESA and CDS/VizieR.

### Addendum 8: Input fields, (U, V) diagram, and binary table

As of 4 December 2026. The reason is three observations from the author's own tests of version v1.2.0. All three were reproduced in the running program and corrected.
- **Number fields** (`main_window.py`, `styles.py`, new `local_space/icons/`): The fields used the decimal separator of the Windows setting, independently of the UI language. With German Windows settings and the English interface, for example, the input "3.5" for the tolerance ε of the DBSCAN search was rejected. Now "." and "," are accepted, and the display follows the UI language. The up/down arrows of all number fields were barely visible and are now clearly shown. Test: input "3.5" and "4,5" in both languages, click on both arrows.
- **(U, V) diagram** (`diagrams.py`): Contours and legend knew only 6 of the 9 groups. β Pictoris and AB Doradus have been added. The halo is defined by |v_LSR| ≥ 180 km/s, has no centre in (U, V), and lies outside the plotted range; the legend names it with this note.
- **Binary table** (`analysis_panel.py`, `i18n.py`): The table showed at most the 600 closest pairs, without notice. It now lists all pairs up to a safety limit of 50,000; if this is reached, the status line names the number of listed pairs. With the default settings: 6,054 pairs listed, all drawn in 3D in 0.14 s.
- **Documentation:** README files and companion documents named 2,773 pairs for the binary search with default settings. This figure applies to 150 ly; the program default is the whole catalog to 200 ly with 6,054 pairs (7,116 without the binding test). Corrected, PDF regenerated.

All 48 regression tests still pass.
