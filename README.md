# Local Space 3D Simulation / Lokale Stellare Umgebung 3D

**Language / Sprache:** [English](#english) | [Deutsch](#deutsch)

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20(64--bit)-3776AB.svg)](https://www.python.org/downloads/)
[![Platform: Windows | Linux | macOS](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-informational.svg)](#installation)
[![Release v1.2.0](https://img.shields.io/badge/Release-v1.2.0-brightgreen.svg)](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest)

---

<a id="english"></a>
## English

An interactive, hardware-accelerated Python 3D flight simulation and astrophysical analysis suite of our Solar System's local interstellar neighborhood up to **200 light-years** (expandable via ESA Gaia DR3 TAP with automatic astrometry quality filtering, SIMBAD lookup, and custom CSV/JSON catalog imports).

### Download (Ready-to-Install Package)

* **Direct ZIP Download:** [**`local_space_v1.2.0.zip` (Latest Release v1.2.0)**](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest/download/local_space_v1.2.0.zip)
* **All Releases & Notes:** [GitHub Releases](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest)

> The ZIP archive contains all application files, bundled quality-filtered 200 ly astronomical catalogs (`data/`), Windows setup/start scripts, documentation (incl. the test report), regression tests (`tests/`), the catalog cleanup script with reference data and change log (`tools/`), and `hidapi.dll` for 3Dconnexion SpaceMouse on Windows — everything except the local Python `.venv` environment created automatically on installation.

### What's New in v1.2.0 (Compared to v1.1.0)

> **Note:** Version v1.1.0 is an unpublished test version.

* **Revised 200 ly Catalog:** **73,189 stars plus the Sun**. Main criterion is now membership in the **Gaia Catalogue of Nearby Stars (GCNS)**: 1,098 objects added, 44 removed. About 1,000 duplicates merged, wrong HIP/Gaia identifications corrected, literature and Gaia data no longer mixed in one star.
* **Corrected Galactic Potential:** Hill/epicycle equations for star-to-star separations with the correct transformation to the rotating frame. The v1.1.0 implementation was wrong (Gliese 710: 2.1 ly instead of 0.17 ly).
* **Corrected Classification:** New temperature calibration (Pecaut & Mamajek; red supergiants Levesque et al. 2005). Several hundred objects without colour are no longer classified as white dwarfs, and late M dwarfs no longer as L dwarfs.
* **HRD / CMD in Three Variants:** Observed ($M_G$ vs. BP−RP [default] or $M_G$ vs. G−RP from quality-checked Gaia photometry) or derived (luminosity vs. $T_{\text{eff}}$ with one colour relation per kind of star).
* **Encounters:** Complete evaluation of all pairs; Monte Carlo with Gaia correlations, 2,000 samples and a reproducible seed; warnings for doubtful radial velocities.
* **Wide Binaries:** Projected separations, test for consistency with gravitational binding, stars without RV included; the table lists all pairs found (previously at most 600).
* **Gaia Download:** Filter on the server, nearest stars first, warning when the row limit truncates the result.
* **Further:** β Pictoris and AB Doradus are separate groups (9 in total), halo from 180 km/s everywhere, controversial planets marked, side view on key `V` (`E` is a thruster), (U, V) diagram with all 9 groups, number fields accept "." and "," and follow the UI language.

### Review by Claude Opus 5.5 and Test Report

Version v1.1.0 (unpublished test version) was reviewed on 2 December 2026 by **Claude Opus 5.5 (Claude Code)**. The review covers program functions, sample comparisons with original data and peer-reviewed literature (stellar parameters, stellar encounters with error analysis, stellar positions, exoplanets), the cleaning of the Gaia catalog, and a comparison with similar free programs. It produced 14 findings (F1 to F14). Addressing them with the same AI system led to v1.2.0; implemented corrections, remaining limitations, and open points are listed in the addenda. The report does not replace a review by human experts.

* **Test report (English translation):** [`TEST_REPORT_v1.1.0_EN.md`](TEST_REPORT_v1.1.0_EN.md)
* **Test report (German original):** [`PRUEFBERICHT_v1.1.0.md`](PRUEFBERICHT_v1.1.0.md)

### What Was New in v1.1.0 (Compared to v1.0.0; Figures as of That Time)

> **Note:** Version v1.1.0 is an unpublished test version.

* **200 Light-Year Quality-Filtered Catalog:** Expanded from 150 ly (39,765 stars / 931 exoplanets) to **200 ly** (**73,258 quality-filtered stars**, **49,454 with 3D RV**, **1,156 exoplanets** around **757 host stars**) with automatic Gaia DR3 crowding-artifact filtering (`passes_gaia_astrometry_quality`, incl. `RUWE`) applied both to the bundled dataset and all live Gaia DR3 downloads.
* **New Analysis Tab (Tab 6):**
  * **Close Star-to-Star Encounters** (target star or all-pairs space scan) with **6D Monte Carlo uncertainty propagation** ($\pm 1\sigma$ and 90% CI for closest distance & epoch).
  * **Stellar Streams & Moving Groups** (8 predefined groups + pure-NumPy **3D `(U, V, W)` DBSCAN clustering** + spectral-class enrichment vs. field).
  * **6D Wide-Binary & Multiple-System Finder** with 3D connecting lines and Keplerian period estimates.
  * **Interactive 2D Astrophysics Diagrams & Large Window:** **HRD / CMD** (dynamic luminosity & $T_{\text{eff}}$ axes for supergiants like Canopus/Betelgeuse/Rigel), **Galactic `(U, V)` Plane** (high-contrast red moving-group boundaries), **Toomre**, **AVR**, and volume-corrected **Vertical Z-Height Profile** with 2-way 3D selection sync and a dedicated **PNG Screenshot** button.
* **Remnant Progenitors & 3D Color Modes:** Highlight or isolate **Neutron Star** and **Black Hole** progenitor candidates for both single stars and interacting close binaries (mass transfer / AIC / DWD merger — identifying **Achernar**, **IK Pegasi**, and **WDJ181058.67+311940.94** within 200 ly), plus 5 switchable 3D star color modes.
* **Usability, Backups & Documentation:** Mouse-wheel changes disabled on all GUI sliders, `200 ly Overview` preset (`5`), automatic UTC backups (`exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json`) and JSON download logs for Gaia DR3 & NASA Exoplanet updates, plus bilingual technical companion documents (`DETAILS_LOCAL_SPACE_3D_EN.pdf` & `DETAILS_LOCAL_SPACE_3D.pdf`).

### Key Features (v1.2.0)

* **Quality-Filtered 200 Light-Year Catalog:** **73,190 objects** (including the Sun; **48,989 with radial velocity**, **268 Red Giants**, **3,973 White Dwarfs**, **1,121 L/T/Y objects**) compiled from **ESA Gaia DR3** (members of the GCNS), **Hipparcos / HYG v4.0**, and curated nearby stars. Downloads beyond 200 ly use a separate astrometry filter, which loses genuine faint objects (GCNS test: 17 % at G = 19, 92 % at G = 20–21).
* **Confirmed Exoplanets (NASA Exoplanet Archive):** **1,157 exoplanets** linked to **758 host stars** within 200 ly (29 marked as controversial in the bundled list) (1,380 bundled out to 250 ly), with habitable-zone filtering, detailed planetary cards, close-up animated schematic orbits, and live NASA TAP sync (with automatic UTC backup `exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json` and JSON download logging).
* **Astrophysical Analysis Suite (Tab 6 — Analysis):**
  * **Close Star-to-Star Encounters:** Search close flybys for any target star or across all star pairs in a custom distance shell & time window, with **Monte Carlo uncertainty propagation** ($\pm 1\sigma$ for distance and epoch, median and 90% interval of the distance) from the errors of parallax, proper motion (with Gaia correlations) and RV. Parallax zero point and RV corrections are not applied.
  * **Stellar Streams & Moving Groups:** Analyze classic moving groups (Hyades, Pleiades, Ursa Major, Coma Berenices, β Pictoris, AB Doradus, Hercules, Arcturus, Halo) or run automatic **3D `(U, V, W)` DBSCAN clustering** (pure NumPy) with spectral-class enrichment statistics and synchronized 3D motion trails & vectors.
  * **Wide-Binary & Multiple-System Finder:** Find co-moving pairs from projected separations and tangential velocities and test whether they are consistent with gravitational binding (a necessary condition, not a proof); 6,054 pairs with default settings (whole catalog to 200 ly), all listed in the table. 3D connecting lines and orbital period estimates.
  * **Interactive 2D Astrophysics Diagrams & Large Window:** **HRD / CMD** (observed: $M_G$ vs. BP−RP or G−RP; derived: luminosity vs. $T_{\text{eff}}$; axes adapt to the loaded stars), **Galactic `(U, V)` Plane** (high-contrast red moving-group boundaries), **Toomre Diagram**, **Age-Velocity-Dispersion Relation (AVR)**, and volume-corrected **Vertical Z-Height Profile** — with two-way 3D selection coupling (`HRD + UV + Toomre`, `AVR + Z`, or single-plot views) and a dedicated **PNG Screenshot** button.
* **Remnant Progenitors (Single Stars & Interacting Binaries):** Highlight or isolate **Neutron Star** ($8\text{–}20\,M_\odot$ or interacting close binaries via mass transfer, AIC, or super-Chandrasekhar DWD merger — highlighting **Achernar**, **IK Pegasi**, and **WDJ181058.67+311940.94** within 200 ly) and **Black Hole** ($\ge 20\,M_\odot$ or massive interacting binaries) candidates, complete with concentric double-ring binary markers and clickable quick-jump links.
* **5 Dynamic 3D Color Modes & Classification Symbols:** Switch 3D star coloring live between *Spectral / Temperature*, *3D Space Speed*, *Galactic Population (Thin/Thick Disk/Halo)*, *Vertical Velocity $W$*, and *Active Stream*, plus dedicated symbols for Red Giants (`RG`), White Dwarfs (`◇ D`), and Neutron Stars (`✦ NS`).
* **Time Evolution & Navigation (±5 Myr):** Linear space motion or **Milky Way Galactic Potential** (local Hill/epicycle approximation), Orbit or Free Flight (6DOF) modes, mouse/keyboard + direct Windows 64-bit **3Dconnexion SpaceMouse** (`hidapi.dll`), customizable Galactic reference grid, native full-GUI H.264 MP4 video recording (`Ctrl+R`), PNG screenshots of the whole window (`Ctrl+P`) & diagram canvas, and live bilingual **German / English (US)** switching.

<a id="installation"></a>
### Installation (Python 3.10+ 64-bit)

* **Windows (recommended):**
  1. Install 64-bit [Python 3.10 or newer](https://www.python.org/downloads/windows/) (with `py` launcher).
  2. Extract `local_space.zip` into a short folder path (e.g., `%USERPROFILE%\Local_Space`).
  3. Double-click **`setup_venv.bat`** (creates `.venv` and installs all packages from `requirements.txt`).
  4. Launch with **`start_local_space.bat`**.
* **Linux / macOS:**
  ```bash
  mkdir -p "$HOME/Local_Space" && cd "$HOME/Local_Space"
  # Extract local_space.zip into this folder, then run:
  python3 -m venv .venv
  ./.venv/bin/python -m pip install --upgrade pip
  ./.venv/bin/python -m pip install -r requirements.txt
  ./.venv/bin/python main.py
  ```
  *(On Debian/Ubuntu Linux, if Qt reports a missing `xcb` or OpenGL library, install `sudo apt install libxcb-cursor0 libgl1 libegl1`. On Linux/macOS, navigation uses standard mouse & keyboard; `hidapi.dll` is Windows-only.)*

Full documentation and controls are provided in [**`README_EN.txt`**](README_EN.txt). For deeper technical and astrophysical background (Gaia DR3 quality filtering, astrometric error budgets, prediction horizons, Monte Carlo encounter uncertainties, and analysis algorithms), see the technical companion document [**`DETAILS_LOCAL_SPACE_3D_EN.pdf`**](DETAILS_LOCAL_SPACE_3D_EN.pdf).

### License, Data Credits & Citation

* **Code & Support Files:** [Apache License 2.0](LICENSE), including `local_space/icons/`, `tests/`, and `tools/clean_catalog.py` — see [`NOTICE`](NOTICE).
* **Bundled `hidapi.dll` (v0.15.0):** Redistributed under **BSD-3-Clause** — see [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Bundled Astronomical Data (`data/`):** Compiled from **ESA Gaia DR3 / GCNS**, **Hipparcos-2**, **HYG Database v4.0** (**CC BY-SA 4.0**), and **NASA Exoplanet Archive** — see [`NOTICE`](NOTICE) and [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Reference Data (`tools/reference/`) and Cleanup Log (`tools/catalog_cleanup_log.csv`):** Reference tables from **ESA Gaia DR3 / GCNS**, **Hipparcos-2**, and **SIMBAD**; the log documents the changes to the star catalog in `data/` and is subject to the same attributions and terms — see [`NOTICE`](NOTICE) and [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Citation:** Use GitHub's *"Cite this repository"* button or [`CITATION.cff`](CITATION.cff).

---

<a id="deutsch"></a>
## Deutsch

Eine interaktive, hardwarebeschleunigte Python-3D-Flugsimulation und astrophysikalische Analyseumgebung für die lokale stellare Nachbarschaft unseres Sonnensystems bis **200 Lichtjahre** (direkt erweiterbar über ESA Gaia DR3 TAP inkl. automatischer Astrometrie-Qualitätsbereinigung, SIMBAD-Einzelsternsuche und lokale CSV-/JSON-Katalogimporte).

### Download (Fertiges Installationspaket)

* **Direkter ZIP-Download:** [**`local_space_v1.2.0.zip` (Aktuelles Release v1.2.0)**](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest/download/local_space_v1.2.0.zip)
* **Alle Releases & Hinweise:** [GitHub Releases](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest)

> Das ZIP-Archiv enthält alle Programmdateien, die mitgelieferten qualitätsbereinigten 200-Lj-Stern- und Exoplanetenkataloge (`data/`), Windows-Installations- und Startdateien, die Dokumentation (inkl. Prüfbericht), Regressionstests (`tests/`), das Skript der Katalogbereinigung mit Referenzdaten und Änderungsprotokoll (`tools/`) sowie `hidapi.dll` für die 3Dconnexion SpaceMouse unter Windows – alles bis auf die lokale Python-Umgebung `.venv`, die bei der Installation automatisch angelegt wird.

### Neuerungen in v1.2.0 (gegenüber v1.1.0)

> **Hinweis:** Version v1.1.0 ist eine nicht veröffentlichte Testversion.

* **Überarbeiteter 200-Lj-Katalog:** **73.189 Sterne und die Sonne**. Hauptkriterium ist jetzt die Mitgliedschaft im **Gaia Catalogue of Nearby Stars (GCNS)**: 1.098 Objekte aufgenommen, 44 entfernt. Rund 1.000 Doppelungen zusammengeführt, falsche HIP-/Gaia-Zuordnungen berichtigt, Literatur- und Gaia-Daten werden nicht mehr in einem Stern gemischt.
* **Galaktisches Potenzial berichtigt:** Hill-/Epizykelgleichungen für Abstände zwischen Sternen mit korrekter Umrechnung ins rotierende System. Die Umsetzung in v1.1.0 war falsch (Gliese 710: 2,1 Lj statt 0,17 Lj).
* **Klassifikation berichtigt:** Neue Temperaturkalibrierung (Pecaut & Mamajek; Rote Überriesen Levesque et al. 2005). Mehrere hundert Objekte ohne Farbmessung gelten nicht mehr als Weiße Zwerge, späte M-Zwerge nicht mehr als L-Zwerge.
* **HRD / CMD in drei Darstellungen:** Beobachtet ($M_G$ über BP−RP [Vorgabe] oder $M_G$ über G−RP aus geprüfter Gaia-Photometrie) oder abgeleitet (Leuchtkraft über $T_{\text{eff}}$ mit einer Farbbeziehung je Sterntyp).
* **Begegnungen:** Vollständige Auswertung aller Paare; Monte-Carlo mit Gaia-Korrelationen, 2.000 Stichproben und reproduzierbarem Startwert; Warnungen bei fraglichen Radialgeschwindigkeiten.
* **Doppelsterne:** Projizierte Abstände, Prüfung auf Verträglichkeit mit Bindung, Sterne ohne RV einbezogen; die Tabelle listet alle gefundenen Paare (bisher höchstens 600).
* **Gaia-Abruf:** Filter auf dem Server, nächste Sterne zuerst, Warnung bei abgeschnittenem Ergebnis.
* **Weiteres:** β Pictoris und AB Doradus sind getrennte Gruppen (insgesamt 9), Halo einheitlich ab 180 km/s, umstrittene Planeten gekennzeichnet, Seitenansicht auf Taste `V` (`E` ist ein Triebwerk), (U, V)-Diagramm mit allen 9 Gruppen, Zahlenfelder nehmen „.“ und „,“ an und folgen der Programmsprache.

### Review durch Claude Opus 5.5 und Prüfbericht

Version v1.1.0 (nicht veröffentlichte Testversion) wurde am 2. Dezember 2026 von **Claude Opus 5.5 (Claude Code)** geprüft. Das Review umfasst Programmfunktionen, Stichprobenvergleiche mit Originaldaten und begutachteter Fachliteratur (Sternparameter, Sternbegegnungen mit Fehlerrechnung, Sternpositionen, Exoplaneten), die Bereinigung des Gaia-Katalogs und einen Vergleich mit ähnlichen kostenlosen Programmen. Es ergab 14 Befunde (F1 bis F14). Ihre Bearbeitung durch dasselbe KI-System führte zu v1.2.0; umgesetzte Korrekturen, verbleibende Grenzen und offene Punkte stehen in den Nachträgen. Der Bericht ersetzt keine Begutachtung durch Fachleute.

* **Prüfbericht (deutsches Original):** [`PRUEFBERICHT_v1.1.0.md`](PRUEFBERICHT_v1.1.0.md)
* **Prüfbericht (englische Übersetzung):** [`TEST_REPORT_v1.1.0_EN.md`](TEST_REPORT_v1.1.0_EN.md)

### Neuerungen in v1.1.0 (gegenüber v1.0.0; Zahlen nach damaligem Stand)

> **Hinweis:** Version v1.1.0 ist eine nicht veröffentlichte Testversion.

* **Qualitätsbereinigter 200-Lj-Katalog:** Erweiterung von 150 Lj (39.765 Sterne / 931 Exoplaneten) auf **200 Lj** (**73.258 qualitätsbereinigte Sterne**, **49.454 mit 3D-RV**, **1.156 Exoplaneten** um **757 Wirtssterne**) inklusive automatischer Gaia-DR3-Crowding-Bereinigung (`passes_gaia_astrometry_quality`, inkl. `RUWE`) im Standardkatalog und bei allen Live-Abrufen.
* **Neuer Analyse-Tab (Tab 6):**
  * **Stern-zu-Stern-Begegnungen** (Zielstern oder Raum-Scan) mit **6D-Monte-Carlo-Fehleranalyse** ($\pm 1\sigma$ und 90-%-Konfidenzintervalle für Abstand & Zeitpunkt).
  * **Sternströme & Bewegungsgruppen** (8 vordefinierte Gruppen + reines NumPy-**3D-`(U, V, W)`-DBSCAN-Clustering** + Spektralklassen-Anreicherung gegenüber dem Feld).
  * **6D-Doppelstern- & Mehrfachsystem-Suche** mit 3D-Verbindungslinien und geschätzten Kepler-Umlaufzeiten.
  * **Interaktive 2D-Diagramme & Großes Fenster:** **HRD / CMD** (dynamische Leuchtkraft- und $T_{\text{eff}}$-Achsen für Überriesen wie Canopus/Beteigeuze/Rigel), **Galaktische `(U, V)`-Ebene** (kontrastreiche rote Gruppenkonturen), **Toomre**, **AVR** und volumenkorrigiertes **Z-Höhenprofil** mit bidirektionaler 3D-Kopplung und eigenem **PNG-Screenshot-Button**.
* **Endstadien-Vorläufer & 3D-Farbmodi:** Hervorheben oder Alleindarstellen von **Neutronenstern-** und **Schwarze-Loch-Kandidaten** sowohl für Einzelsterne als auch für wechselwirkende Binärsysteme (Massentransfer / AIC / DWD-Merger — im 200-Lj-Raum **Achernar**, **IK Pegasi** und **WDJ181058.67+311940.94**), sowie 5 umschaltbare 3D-Farbmodi.
* **Bedienung, Backups & Dokumentation:** Mausrad auf allen GUI-Slidern deaktiviert, Kamera-Preset `200-Lj-Übersicht` (`5`), automatisches UTC-Backup (`exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json`) und JSON-Download-Protokolle für Gaia-DR3- & NASA-Exoplaneten-Abrufe sowie zweisprachige technische Begleitdokumente (`DETAILS_LOCAL_SPACE_3D.pdf` & `DETAILS_LOCAL_SPACE_3D_EN.pdf`).

### Funktionsumfang (v1.2.0)

* **Qualitätsbereinigter 200-Lichtjahre-Sternkatalog:** **73.190 Objekte** (inkl. Sonne; **48.989 mit Radialgeschwindigkeit**, **268 Rote Riesen**, **3.973 Weiße Zwerge**, **1.121 L/T/Y-Objekte**) aus **ESA Gaia DR3** (Mitglieder des GCNS), **Hipparcos / HYG v4.0** und kuratierten Nachbarsternen. Für Abrufe über 200 Lj hinaus gilt ein eigener Astrometriefilter, der echte lichtschwache Objekte verliert (GCNS-Test: 17 % bei G = 19, 92 % bei G = 20–21).
* **Bestätigte Exoplaneten (NASA Exoplanet Archive):** **1.157 Exoplaneten** verknüpft mit **758 Wirtssternen** bis 200 Lj (in der mitgelieferten Liste 29 als umstritten gekennzeichnet) (1.380 bis 250 Lj im Paket), mit Filter für potenziell habitable Planeten, System-Detailkarten, animierten schematischen Nahbereichs-Orbits und Live-Aktualisierung per NASA TAP (inkl. automatischem UTC-Backup `exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json` und JSON-Download-Protokoll).
* **Astrophysikalische Analyse-Suite (Tab 6 — Analyse):**
  * **Nahe Sternbegegnungen (Stern-zu-Stern):** Suche enger Vorbeiflüge für frei wählbare Zielsterne oder paarweise über beliebige Entfernungsbereiche und Zeitfenster — inklusive **Monte-Carlo-Fehleranalyse** ($\pm 1\sigma$ für Abstand und Zeitpunkt, Median und 90-%-Intervall des Abstands) aus den Fehlern von Parallaxe, Eigenbewegung (mit Gaia-Korrelationen) und RV. Parallaxen-Nullpunkt und RV-Korrekturen werden nicht angewandt.
  * **Sternströme & Bewegungsgruppen:** Analyse bekannter Bewegungsgruppen (Hyaden, Plejaden, Ursa Major, Coma Berenices, β Pictoris, AB Doradus, Herkules, Arcturus, Halo) sowie automatisches **3D-`(U, V, W)`-DBSCAN-Clustering** (reines NumPy) mit Spektralklassen-Anreicherung und synchronisierten 3D-Spuren & Vektoren.
  * **Doppelstern- & Mehrfachsystem-Suche:** Gemeinsam bewegte Paare aus projizierten Abständen und Tangentialgeschwindigkeiten, mit Prüfung auf Verträglichkeit mit Bindung (notwendige Bedingung, kein Beweis); 6.054 Paare mit den Vorgabewerten (gesamter Katalog bis 200 Lj), alle in der Tabelle gelistet. 3D-Verbindungslinien und geschätzte Umlaufperioden.
  * **Interaktive 2D-Diagramme & Großes Fenster:** **HRD / CMD** (beobachtet: $M_G$ über BP−RP oder G−RP; abgeleitet: Leuchtkraft über $T_{\text{eff}}$; Achsen passen sich den geladenen Sternen an), **Galaktische `(U, V)`-Ebene** (kontrastreiche rote Gruppenbegrenzungen), **Toomre-Diagramm**, **Age-Velocity-Dispersion Relation (AVR)** und volumenkorrigiertes **vertikales Z-Höhenprofil** — mit bidirektionaler 3D-Kopplung (`HRD + UV + Toomre`, `AVR + Z`, Einzelansichten) und eigenem **PNG-Screenshot-Button**.
* **Endstadien-Kandidaten (Einzelsterne & wechselwirkende Binärsysteme):** Hervorhebung oder Alleindarstellung von **Neutronenstern-** ($8\text{–}20\,M_\odot$ sowie enge Binärsysteme mit Massentransfer, AIC oder Über-Chandrasekhar-DWD-Verschmelzung — im 200-Lj-Raum **Achernar**, **IK Pegasi** und **WDJ181058.67+311940.94**) und **Schwarze-Loch-Vorläufern** ($\ge 20\,M_\odot$ bzw. massereiche Binärsysteme) mit Doppelring-Markierungen und klickbaren Direktlinks.
* **5 dynamische 3D-Farbmodi & Klassifizierungssymbole:** Umschaltbare 3D-Einfärbung nach *Spektraltyp / Temperatur*, *3D-Raumgeschwindigkeit*, *Galaktischer Population*, *Vertikalgeschwindigkeit $W$* und *Aktivem Sternstrom* sowie eigene Symbole für Rote Riesen (`RG`), Weiße Zwerge (`◇ D`) und Neutronensterne (`✦ NS`).
* **Zeitevolution & Steuerung (±5 Mio. J.):** Lineare Raumbewegung oder **Galaktisches Potenzial** (lokale Hill-/Epizykelnäherung), Orbit- und Freier-Flug-Modus (6DOF), Maus/Tastatur + direkte Windows-64-Bit-**3Dconnexion-SpaceMouse**-Unterstützung (`hidapi.dll`), anpassbares Galaktisches Gitter, native Full-GUI-H.264-MP4-Aufzeichnung (`Strg+R`), PNG-Screenshots des gesamten Programmfensters (`Strg+P`) & Diagrammfenster und Live-Umschaltung **Deutsch / English (US)**.

### Installation (Python 3.10+ 64-Bit)

* **Windows (empfohlen):**
  1. 64-Bit-[Python 3.10 oder neuer](https://www.python.org/downloads/windows/) installieren (mit `py`-Launcher).
  2. `local_space.zip` in einen kurzen Ordnerpfad entpacken (z. B. `%USERPROFILE%\Local_Space`).
  3. **`setup_venv.bat`** per Doppelklick ausführen (legt `.venv` an und installiert alle Pakete aus `requirements.txt`).
  4. Programm mit **`start_local_space.bat`** starten.
* **Linux / macOS:**
  ```bash
  mkdir -p "$HOME/Local_Space" && cd "$HOME/Local_Space"
  # local_space.zip in diesen Ordner entpacken, danach ausführen:
  python3 -m venv .venv
  ./.venv/bin/python -m pip install --upgrade pip
  ./.venv/bin/python -m pip install -r requirements.txt
  ./.venv/bin/python main.py
  ```
  *(Unter Debian/Ubuntu ggf. `sudo apt install libxcb-cursor0 libgl1 libegl1` installieren, falls Qt fehlende Grafikbibliotheken meldet. Unter Linux/macOS erfolgt die Steuerung per Maus & Tastatur; `hidapi.dll` ist nur für Windows.)*

Die vollständige Beschreibung aller Funktionen und Steuerungshinweise findet sich in [**`README_GER.txt`**](README_GER.txt). Weiterführende technische und astrophysikalische Hintergründe (Gaia-DR3-Qualitätsbereinigung, astrometrische Fehlerbudgets, Vorhersage-Zeithorizonte, Monte-Carlo-Fehleranalyse und Überblick über alle Analysemethoden) enthält das ergänzende technische Begleitdokument [**`DETAILS_LOCAL_SPACE_3D.pdf`**](DETAILS_LOCAL_SPACE_3D.pdf).

### Lizenz, Datenquellen & Zitation

* **Programmcode & Hilfsdateien:** [Apache License 2.0](LICENSE), einschließlich `local_space/icons/`, `tests/` und `tools/clean_catalog.py` — siehe [`NOTICE`](NOTICE).
* **Mitgelieferte `hidapi.dll` (v0.15.0):** Weitergegeben unter **BSD-3-Clause** — siehe [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Astronomische Katalogdaten (`data/`):** Abgeleitet aus **ESA Gaia DR3 / GCNS**, **Hipparcos-2**, **HYG Database v4.0** (**CC BY-SA 4.0**) und **NASA Exoplanet Archive** — vollständige Angaben in [`NOTICE`](NOTICE) und [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Referenzdaten (`tools/reference/`) und Bereinigungsprotokoll (`tools/catalog_cleanup_log.csv`):** Referenztabellen aus **ESA Gaia DR3 / GCNS**, **Hipparcos-2** und **SIMBAD**; das Protokoll dokumentiert die Änderungen am Sternkatalog in `data/` und unterliegt denselben Quellenangaben und Bedingungen — siehe [`NOTICE`](NOTICE) und [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Zitation:** Über den GitHub-Button *„Cite this repository“* oder [`CITATION.cff`](CITATION.cff).

---

*Author / Autor: Michael Hunnekuhl (`michael_hunnekuhl@web.de`)*
