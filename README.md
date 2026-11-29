# Local Space 3D Simulation / Lokale Stellare Umgebung 3D

**Language / Sprache:** [English](#english) | [Deutsch](#deutsch)

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20(64--bit)-3776AB.svg)](https://www.python.org/downloads/)
[![Platform: Windows | Linux | macOS](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-informational.svg)](#installation)
[![Release v1.0.0](https://img.shields.io/badge/Release-v1.0.0-brightgreen.svg)](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest)

---

<a id="english"></a>
## English

An interactive, hardware-accelerated Python 3D flight simulation of our Solar System's local interstellar neighborhood up to **150 light-years** (expandable via ESA Gaia DR3 TAP, SIMBAD lookup, and custom CSV/JSON catalog imports).

### Download (Ready-to-Install Package)

* **Direct ZIP Download:** [**`local_space.zip` (Latest Release)**](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest/download/local_space.zip)
* **All Releases & Notes:** [GitHub Releases](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest)

> The ZIP archive contains all application files, bundled 150 ly astronomical catalogs (`data/`), Windows setup/start scripts, documentation, and `hidapi.dll` for 3Dconnexion SpaceMouse on Windows — everything except the local Python `.venv` environment created automatically on installation.

### Key Features

* **Real 150 Light-Year Catalog:** **39,765 real stars** (including the Sun; **23,054 with measured 3D radial velocity**, **134 Red Giants**, **6,306 White Dwarfs**) compiled from **ESA Gaia DR3**, **Hipparcos / HYG v4.0**, and curated nearby stars.
* **Confirmed Exoplanets (NASA Exoplanet Archive):** **931 confirmed exoplanets** linked to **589 host stars** within 150 ly (1,380 bundled out to 250 ly), with habitable-zone filtering, detailed planetary cards, close-up animated schematic orbits, and live NASA TAP synchronization.
* **Distinct Spectral Classes & Object Symbols:** Temperature-graded colors for `O, B, A, F, G, K, M`, `L/T/Y` Brown Dwarfs, **`RG` Red Giants** (temperature-graded reddish hues + subtle warm outer ring), **`◇ D` White Dwarfs** (ice-cyan diamond symbol, incl. Sirius B, Procyon B, 40 Eridani B, Stein 2051 B), and **`✦ NS` Neutron Stars** (pulsar ring + bipolar beams, prepared for >150 ly catalog expansions). Selectable size scale: *Physical Radius ($R/R_\odot$)* or *Luminosity / Abs. Magnitude ($M$)*.
* **6D Time Evolution:** Exact linear space motion or **Milky Way Galactic Potential** (epicyclic + vertical disk oscillation), 3D motion trails, 3D velocity vectors, time-range loop animation, and famous close-encounter presets (Barnard's Star, Alpha Centauri, Ross 248, Gliese 445, Sirius, Scholz's Star at −70 kyr, Gliese 710 at +1.29 Myr).
* **Intuitive Navigation (Mouse, Keyboard & 3Dconnexion SpaceMouse):**
  * Starts in **Orbit Mode** focused on the Sun; switch seamlessly to **Free Flight (6DOF)** (`F`).
  * Left-click any star to inspect data/exoplanets and transfer focus; double-click (or click **🚀 Fly to Star**) to warp directly to it. Adjustable mouse-wheel zoom strength (20–350%).
  * Direct 6DOF **3Dconnexion SpaceMouse** support on Windows 64-bit via bundled `hidapi.dll` (horizon lock disabled by default; full live 6DOF telemetry).
* **Customizable Galactic Grid:** Adjustable radial ring spacing (default 25 ly), angular spacing from exact integer divisors of 360° (default 30°), translucent circular disk surface (0–100% transparency in 1% steps, default 95%), and selectable surface color (default white).
* **MP4 Video Recording & Screenshots:** Full-GUI native-resolution H.264 MP4 recording (*Real-time 1:1* or *Smooth 25 FPS*, `Ctrl+R`) and 3D PNG screenshots (`Ctrl+P`).
* **Bilingual GUI:** Live switch between **German** and **English (US)**.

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

Full documentation, controls, and astrophysical notes are provided in [**`README_EN.txt`**](README_EN.txt).

### License, Data Credits & Citation

* **Code & Support Files:** [Apache License 2.0](LICENSE) — see [`NOTICE`](NOTICE).
* **Bundled `hidapi.dll` (v0.15.0):** Redistributed under **BSD-3-Clause** — see [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Bundled Astronomical Data (`data/`):** Compiled from **ESA Gaia DR3**, **HYG Database v4.0** (**CC BY-SA 4.0**), and **NASA Exoplanet Archive** — see [`NOTICE`](NOTICE) and [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Citation:** Use GitHub's *"Cite this repository"* button or [`CITATION.cff`](CITATION.cff).

---

<a id="deutsch"></a>
## Deutsch

Eine interaktive, hardwarebeschleunigte Python-3D-Flugsimulation der lokalen stellaren Umgebung unseres Sonnensystems bis **150 Lichtjahre** (direkt erweiterbar über ESA Gaia DR3 TAP, SIMBAD-Einzelsternsuche und lokale CSV-/JSON-Katalogimporte).

### Download (Fertiges Installationspaket)

* **Direkter ZIP-Download:** [**`local_space.zip` (Aktuelles Release)**](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest/download/local_space.zip)
* **Alle Releases & Hinweise:** [GitHub Releases](https://github.com/MichaelHunnekuhl/Local-Space-3D/releases/latest)

> Das ZIP-Archiv enthält alle Programmdateien, die mitgelieferten 150-Lj-Stern- und Exoplanetenkataloge (`data/`), Windows-Installations- und Startdateien, die Dokumentation sowie `hidapi.dll` für die 3Dconnexion SpaceMouse unter Windows – alles bis auf die lokale Python-Umgebung `.venv`, die bei der Installation automatisch angelegt wird.

### Funktionsumfang

* **Realer 150-Lichtjahre-Sternkatalog:** **39.765 echte Sterne** (inkl. Sonne; **23.054 mit gemessener 3D-Radialgeschwindigkeit**, **134 Rote Riesen**, **6.306 Weiße Zwerge**) aus **ESA Gaia DR3**, **Hipparcos / HYG v4.0** und kuratierten Nachbarsternen.
* **Bestätigte Exoplaneten (NASA Exoplanet Archive):** **931 bestätigte Exoplaneten** verknüpft mit **589 Wirtssternen** bis 150 Lj (1.380 bis 250 Lj im Paket), mit Filter für potenziell habitable Planeten, System-Detailkarten, animierten schematischen Nahbereichs-Orbits und Live-Aktualisierung per NASA TAP.
* **Spektralklassen & Klassifizierungssymbole:** Temperaturabhängige Farben für `O, B, A, F, G, K, M`, Braune Zwerge (`L/T/Y`), **Rote Riesen (`RG`)** in abgestuften Rottönen mit warmem Außenring, **Weiße Zwerge (`◇ D`)** mit eisblauem Rautensymbol (u. a. Sirius B, Prokyon B, 40 Eridani B, Stein 2051 B) sowie **Neutronensterne (`✦ NS`)** mit Pulsar-Symbol für Katalogerweiterungen über 150 Lj hinaus. Größen-Maßstab wählbar zwischen *Physikalischem Radius ($R/R_\odot$)* und *Leuchtkraft / Absoluter Helligkeit ($M$)*.
* **6D-Zeitevolution:** Wahlweise exakte lineare 3D-Raumbewegung oder **Galaktisches Potenzial** (Epizykel + vertikale Scheibenoszillation), 3D-Bewegungsspuren, 3D-Geschwindigkeitsvektoren, Zeitraum-/Loop-Animation sowie Presets für nahe Sternbegegnungen (Barnards Pfeilstern, Alpha Centauri, Ross 248, Gliese 445, Sirius, Scholz' Stern vor −70.000 J., Gliese 710 in +1,29 Mio. J.).
* **Intuitive Steuerung (Maus, Tastatur & 3Dconnexion SpaceMouse):**
  * Startet standardmäßig im **Orbit-Modus** mit Fokus auf der Sonne; umschaltbar auf **Freien Flug (6DOF)** (`F`).
  * Linksklick auf einen Stern zeigt alle Daten/Exoplaneten und überträgt den Fokus; Doppelklick (oder **🚀 Zu Stern fliegen**) fliegt sanft zum Stern. Maus-Zoomstärke einstellbar (20–350 %).
  * Direkte 6DOF-Unterstützung für **3Dconnexion SpaceMouse** unter Windows 64-Bit über die mitgelieferte `hidapi.dll` (Horizont-Sperre standardmäßig aus; Live-6DOF-Telemetrie).
* **Einstellbares Galaktisches Gitter:** Radialer Kreisabstand (Default 25 Lj), Winkelabstand aus ganzzahligen Teilern von 360° (Default 30°), durchscheinende Kreisfläche (Transparenz 0–100 % in 1-%-Schritten, Default 95 %) und frei wählbare Flächenfarbe (Default Weiß).
* **MP4-Videoaufzeichnung & Screenshots:** Gesamte GUI in nativer Auflösung als H.264-MP4 (*Echtzeit 1:1* oder *Flüssig 25 FPS*, `Strg+R`) und 3D-PNG-Screenshots (`Strg+P`).
* **Zweisprachige Oberfläche:** Live-Umschaltung zwischen **Deutsch** und **English (US)**.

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

Die vollständige Beschreibung aller Funktionen, Steuerungshinweise und astrophysikalischen Hintergründe finden sich in [**`README_GER.txt`**](README_GER.txt).

### Lizenz, Datenquellen & Zitation

* **Programmcode & Hilfsdateien:** [Apache License 2.0](LICENSE) — siehe [`NOTICE`](NOTICE).
* **Mitgelieferte `hidapi.dll` (v0.15.0):** Weitergegeben unter **BSD-3-Clause** — siehe [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Astronomische Katalogdaten (`data/`):** Abgeleitet aus **ESA Gaia DR3**, **HYG Database v4.0** (**CC BY-SA 4.0**) und **NASA Exoplanet Archive** — vollständige Angaben in [`NOTICE`](NOTICE) und [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt).
* **Zitation:** Über den GitHub-Button *„Cite this repository“* oder [`CITATION.cff`](CITATION.cff).

---

*Author / Autor: Michael Hunnekuhl (`michael_hunnekuhl@web.de`)*
