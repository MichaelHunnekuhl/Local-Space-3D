LOCAL SPACE 3D SIMULATION
=========================
Build 2026_12_02 (v1.2.0) | Windows / Linux / macOS (desktop and laptop)
CPython 3.10 or newer, 64-bit
German README: README_GER.txt
Technical & Astrophysical Details (US English): DETAILS_LOCAL_SPACE_3D_EN.pdf
  (German: DETAILS_LOCAL_SPACE_3D.pdf)
Test report (review by Claude Opus 5.5): TEST_REPORT_v1.1.0_EN.md
  (German: PRUEFBERICHT_v1.1.0.md)

Author: Michael Hunnekuhl
Contact: michael_hunnekuhl@web.de
Date: 2 December 2026
Copyright (c) 2026 Michael Hunnekuhl


PURPOSE
Local Space 3D Simulation is an interactive, hardware-accelerated 3D flight
simulation and astrophysical analysis environment for our Solar System's
local interstellar neighborhood. The bundled quality-filtered dataset covers
a 200 light-year radius around the Sun based on real astronomical catalogs
(ESA Gaia DR3, Hipparcos / HYG v4.0, curated nearby stars, and the NASA
Exoplanet Archive) and can be expanded dynamically to larger distances via
live ESA Gaia DR3 TAP downloads (with automatic astrometry quality
filtering), single-star SIMBAD lookups, or local CSV/JSON catalog imports.

Key capabilities at a glance (v1.2.0):
- 73,190 objects within 200 light-years (including the Sun; 48,989 with
  radial velocity, 268 Red Giants, 3,973 White Dwarfs, 1,121 L/T/Y objects).
  Data release: Gaia DR3; the main criterion is membership in the Gaia
  Catalogue of Nearby Stars (GCNS).
- 1,157 exoplanets linked directly to 758 host stars within 200 ly (1,380
  bundled out to 250 ly; 29 marked as controversial).
- Distinct spectral colors, 5 dynamic 3D color modes (Spectral/Temperature,
  3D Speed, Galactic Population, Vertical W, Active Stream), selectable
  physical-radius or luminosity size scaling, and dedicated 3D/2D symbols
  for Red Giants (RG), White Dwarfs (D), and Neutron Stars (NS).
- Stellar time evolution (+/-5 Myr) using either linear space motion or a
  Milky Way Galactic potential (local Hill/epicycle approximation plus
  vertical oscillation), with 3D motion trails, velocity vectors, and close-encounter presets.
- Integrated Astrophysics Analysis Suite (Tab 6):
  * Close Star-to-Star Encounter Finder with Monte Carlo uncertainties
    (+/- 1 sigma, median and 90% interval of the closest distance).
  * Stellar Stream & Moving Group Analyzer (classic groups + pure-NumPy 3D
    (U, V, W) DBSCAN clustering + spectral-class enrichment vs. field).
  * Wide-Binary & Multiple-System Finder with 3D connecting lines.
  * Interactive 2D Diagrams (dynamic-axis HRD/CMD, Galactic U-V plane,
    Toomre, Age-Velocity-Dispersion Relation AVR, volume-corrected vertical
    Z-height profile) with 2-way 3D viewport sync & PNG screenshot export.
- Single-Star & Interacting-Binary Remnant Progenitor Filter (Neutron Star
  and Black Hole candidates, incl. mass-transfer / AIC / DWD merger
  channels; highlights Achernar, IK Pegasi, and WDJ181058.67+311940.94 in
  the 200 ly volume).
- Intuitive 3D navigation with standard mouse/keyboard (Orbit or Free
  Flight) or a 3Dconnexion SpaceMouse (6DOF, Windows).
- Customizable Galactic reference grid (ring spacing, angular spacing,
  translucent circular disk surface with adjustable transparency & color).
- Full-GUI native-resolution MP4 video recording and PNG screenshots (whole
  program window and 2D diagram canvas).
- Bilingual user interface (German and US English), switchable live.


WHAT'S NEW IN v1.2.0 (COMPARED TO v1.1.0)
Note: Version v1.1.0 is an unpublished test version.
- Catalog: selection by GCNS membership (1,098 objects added, 44 removed),
  about 1,000 duplicates merged, wrong HIP/Gaia identifications and epochs
  corrected, sources of astrometry and RV listed separately.
- Galactic potential: the v1.1.0 implementation was wrong (Gliese 710:
  2.1 ly instead of 0.17 ly) and is replaced by the Hill/epicycle equations
  for star-to-star separations.
- Classification: new temperature calibration (Pecaut & Mamajek; red
  supergiants Levesque et al. 2005); fewer false white dwarfs and L dwarfs;
  luminosities of curated stars corrected.
- HRD/CMD in three variants: observed (M_G vs. BP-RP [default] or vs. G-RP
  from quality-checked Gaia photometry) or derived (luminosity vs. T_eff
  with one colour relation per kind of star).
- Encounters: complete evaluation of all pairs; Monte Carlo with Gaia
  correlations, 2,000 samples and a reproducible seed; warnings for doubtful
  RVs; "not determinable" without RV or proper motion.
- Wide binaries: projected separations, test for consistency with binding,
  stars without RV included; the table lists all pairs (previously at most
  600).
- Gaia download: filter on the server, nearest stars first, warning when
  truncated, default 100,000 stars.
- Also: 9 moving groups, halo from 180 km/s everywhere, controversial
  planets and estimated radii marked, side view on key V, (U, V) diagram
  with all 9 groups, number fields accept "." and "," and follow the UI
  language.


REVIEW BY CLAUDE OPUS 5.5 AND TEST REPORT
Version v1.1.0 (unpublished test version) was reviewed on 2 December 2026 by
Claude Opus 5.5 (Claude Code). The review covers program functions, sample
comparisons with original data and peer-reviewed literature (stellar
parameters, stellar encounters with error analysis, stellar positions,
exoplanets), the cleaning of the Gaia catalog, and a comparison with similar
free programs. It produced 14 findings (F1 to F14). Addressing them with the
same AI system led to v1.2.0; implemented corrections, remaining
limitations, and open points are listed in the addenda. The report does not
replace a review by human experts.
- Test report (English): TEST_REPORT_v1.1.0_EN.md
- Test report (German):  PRUEFBERICHT_v1.1.0.md


WHAT WAS NEW IN v1.1.0 (COMPARED TO v1.0.0; FIGURES AS OF THAT TIME)
Note: Version v1.1.0 is an unpublished test version.
Compared to the initial GitHub release v1.0.0 (150 ly / 39,765 stars /
931 exoplanets), version v1.1.0 introduces the following functional upgrades:
- Expanded & Quality-Filtered 200 ly Catalog: 73,258 stars (49,454 with
  3D RV) and 1,156 confirmed exoplanets around 757 host stars; spurious
  Gaia DR3 crowded-field parallaxes (e.g., Galactic Bulge ghosts) are
  filtered automatically in both the bundled dataset and live Gaia DR3
  downloads (incl. RUWE check).
- New Analysis Tab (Tab 6) with 4 integrated modules:
  1. Close Star-to-Star Encounter Finder (target star or all-pairs space
     scan) with vectorized 6D Monte Carlo uncertainty propagation
     (+/- 1 sigma and 90% CI for closest distance and epoch).
  2. Stellar Stream & Moving Group Analyzer (8 predefined groups + pure-
     NumPy 3D (U, V, W) DBSCAN clustering + spectral-class enrichment).
  3. 6D Wide-Binary & Multiple-System Finder with 3D connecting lines.
  4. Interactive 2D Astrophysics Diagrams & Large Window ("HRD + UV +
     Toomre", "AVR + Z", and single plots): HRD with dynamic
     luminosity & T_eff axes (for supergiants such as Canopus/Betelgeuse/
     Rigel up to faint dwarfs), high-contrast
     red (U, V) group contours, Toomre diagram, AVR, volume-corrected
     vertical Z-height profile, 2-way 3D sync, and PNG diagram export.
- Remnant Progenitors & 5 3D Color Modes: Highlight or isolate Neutron Star
  and Black Hole progenitors for single stars AND interacting close
  binaries (Achernar, IK Pegasi, WDJ181058.67+311940.94 within 200 ly),
  plus 5 dynamic 3D color modes with matching 2D legends.
- GUI Refinements, Logging & Technical Documentation: Mouse-wheel events
  disabled on all GUI sliders, 200 ly Overview camera preset (key 5),
  "Reset Gaia Cache (Default 200 ly)", automatic UTC backups
  (exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json) and JSON download
  logs for Gaia DR3 & NASA Exoplanet updates, and bilingual technical
  companion documents (DETAILS_LOCAL_SPACE_3D_EN.pdf &
  DETAILS_LOCAL_SPACE_3D.pdf).


RELEASE FILES
main.py                           program entry point
setup_venv.bat                    Windows installation file (creates .venv)
start_local_space.bat             Windows start file
requirements.txt                  list of required Python packages
hidapi.dll                        HIDAPI 0.15.0 (64-bit Windows) for
                                  3Dconnexion SpaceMouse (BSD-3-Clause)
local_space\                      application package (analysis,
                                  analysis_panel, astrometry, camera,
                                  catalog, diagrams, dialogs, fetchers,
                                  gl_widget, i18n, main_window, recorder,
                                  spacemouse, styles, visual_settings)
local_space\icons\                arrow icons of the number fields (SVG)
data\local_stars_200ly.json.gz    bundled quality-filtered 200 ly catalog
data\exoplanets_local.json.gz     bundled exoplanets (<= 250 ly)
tests\                            regression tests (Python unittest)
tools\clean_catalog.py            catalog cleanup script
tools\catalog_cleanup_log.csv     log of all catalog changes
tools\reference\                  reference data (Gaia DR3/GCNS,
                                  Hipparcos-2, SIMBAD) for cleanup and tests
README.md                         GitHub overview (English & German)
README_EN.txt                     this file (English)
README_GER.txt                    German README
DETAILS_LOCAL_SPACE_3D_EN.pdf     technical & astrophysical overview
                                  (English)
DETAILS_LOCAL_SPACE_3D.pdf        technical & astrophysical overview
                                  (German)
TEST_REPORT_v1.1.0_EN.md          test report on v1.1.0 (unpublished test
                                  version) with addenda on the revision up
                                  to v1.2.0 (English translation)
PRUEFBERICHT_v1.1.0.md            test report (German original)
CITATION.cff                      citation metadata (v1.2.0)
LICENSE                           Apache License 2.0 (code & support files)
NOTICE                            copyright, license scope, data & credits
THIRD_PARTY_NOTICES.txt           third-party software, hidapi & data notices

The release does not include a Python interpreter, a virtual environment,
or installed Python packages. These are installed on the target computer as
described below. Runtime folders (.venv, cache, screenshots, videos) are
created automatically inside the application folder when needed. Keep all
release files together in one dedicated, writable folder (the "application
folder").


REQUIREMENTS
- A desktop or laptop computer running Windows 10/11, a Linux desktop, or
  macOS, with an OpenGL 2.1+ capable graphics driver. The interface is not
  designed for phones or tablets.
- 64-bit CPython 3.10 or newer (developed and tested with Python 3.11.4).
  Python 3.10, 3.11, 3.12, or 3.13 (64-bit) is recommended.
- Internet access during installation (to download Python packages). After
  installation, the simulation works fully offline with the bundled 200 ly
  catalog. Internet access is only needed for optional live Gaia DR3 /
  SIMBAD / NASA Exoplanet Archive updates.
- Python packages (see requirements.txt): PySide6, PyOpenGL, NumPy, Pillow,
  and imageio-ffmpeg. All analysis modules run in pure NumPy and
  PySide6 without any extra third-party libraries.
  Tested with PySide6 6.12.0, PyOpenGL 3.1.10, NumPy 2.4.6, Pillow 13.0.0,
  imageio-ffmpeg 0.8.1.
- Optional hardware: 3Dconnexion SpaceMouse (Compact, Wireless, Pro,
  Enterprise, SpaceNavigator, etc.). On 64-bit Windows, hidapi.dll is
  bundled so the SpaceMouse works directly without extra SDKs. On Linux and
  macOS, the simulation runs with standard mouse and keyboard navigation
  (hidapi.dll is a Windows binary).

In all three installation variants below, the virtual environment is
created in a subfolder named .venv inside the application folder. The
program files stay next to .venv, not inside it. No manual environment
activation and no administrator rights are needed.


WINDOWS INSTALLATION
1. Install 64-bit Python 3.10 or newer including the "py" launcher:
   https://www.python.org/downloads/windows/
   (During Python setup, enabling "Add python.exe to PATH" is helpful.)
2. Copy or extract all release files into a new, short folder path, for
   example:
   %USERPROFILE%\Local_Space
   Use a short folder path. PySide6 installs files with very long paths; in
   a deeply nested folder, pip can fail with "No such file or directory"
   unless Windows long path support is enabled.
3. Create the virtual environment and install the packages, either with
   setup_venv.bat (variant A, recommended) or by hand (variant B).

   Variant A - installation batch file (recommended):
   Double-click setup_venv.bat in the application folder. It automatically
   finds the newest installed 64-bit Python 3.10 or newer (via the py
   launcher, python.exe on PATH, or standard Windows install locations),
   creates .venv next to setup_venv.bat, upgrades pip, installs the
   packages from requirements.txt, and verifies them with pip check.
   To force a specific Python installation, run setup_venv.bat from the
   Command Prompt with the path to python.exe, for example:

   setup_venv.bat "C:\Program Files\Python312\python.exe"

   If .venv already exists, setup_venv.bat updates the packages inside it.
   To start completely fresh, delete the .venv folder first.

   Variant B - manual installation:
   Open the Command Prompt (cmd.exe) and run:

   cd /d "%USERPROFILE%\Local_Space"
   py -3.11 -m venv .venv
   .venv\Scripts\python.exe -m pip install --upgrade pip
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   .venv\Scripts\python.exe -m pip check

   Replace py -3.11 with any installed Python 3.10+ version (e.g., py -3.10
   or py -3.12). Run "py --list" to see installed versions.
4. Start the program by double-clicking start_local_space.bat, or from the
   Command Prompt with:

   .venv\Scripts\python.exe main.py

   If start_local_space.bat reports that .venv is missing, repeat step 3.

If pip stops with "CERTIFICATE_VERIFY_FAILED": some antivirus programs and
corporate networks inspect HTTPS connections using a local root certificate
that Windows trusts but pip does not. Temporarily pause HTTPS scanning
during installation, or pass a certificate bundle via pip's --cert option
(or a pip.ini inside .venv). Do not disable certificate verification.


LINUX INSTALLATION
Use a graphical desktop session with OpenGL 2.1+ support. Install 64-bit
Python 3.10 or newer with venv support via your distribution's package
manager (on Debian/Ubuntu, for example, python3, python3-venv, or
python3.11 and python3.11-venv). Then open a terminal:

   mkdir -p "$HOME/Local_Space"
   cd "$HOME/Local_Space"
   python3 --version
   python3 -m venv .venv

If "python3 --version" is older than 3.10, substitute your installed 3.10+
binary (e.g., python3.11). Copy or extract all release files into
"$HOME/Local_Space", next to .venv, and run:

   ./.venv/bin/python -m pip install --upgrade pip
   ./.venv/bin/python -m pip install -r requirements.txt
   ./.venv/bin/python -m pip check
   ./.venv/bin/python main.py

For subsequent starts, change into the application folder and run only the
last command. setup_venv.bat, start_local_space.bat, and hidapi.dll are
Windows-only files and are not used on Linux.

Qt and OpenGL require system graphics libraries. If startup fails with a
message about the "xcb" platform plugin or missing GL libraries, install
the library named in the message. On Debian/Ubuntu this is typically:
   sudo apt install libxcb-cursor0 libgl1 libegl1
Qt for Linux requirements: https://doc.qt.io/qt-6/linux-requirements.html


MACOS INSTALLATION
Install 64-bit Python 3.10 or newer, for example using the official
installer from https://www.python.org/downloads/macos/ (supports both Apple
Silicon and Intel Macs). Open the Terminal app:

   mkdir -p "$HOME/Local_Space"
   cd "$HOME/Local_Space"
   python3 --version
   python3 -m venv .venv

Use the Python 3.10+ version you installed in place of python3 if needed.
Copy or extract all release files into "$HOME/Local_Space", next to .venv
(Finder hides dot-folders such as .venv by default; this is normal).
Continue in Terminal:

   ./.venv/bin/python -m pip install --upgrade pip
   ./.venv/bin/python -m pip install -r requirements.txt
   ./.venv/bin/python -m pip check
   ./.venv/bin/python main.py

For subsequent starts, change into the application folder and run only the
last command. setup_venv.bat, start_local_space.bat, and hidapi.dll are
Windows-only files and are not used on macOS. Never copy a .venv folder
between different computers or operating systems; always create .venv on
the target machine.


QUICK START
1. Launch the application. At startup, the camera focuses on the Sun at the
   origin of the 200 light-year neighborhood (epoch 2026).
2. Switch language at any time via the top menu "Sprache / Language" or in
   the "View" tab ("Deutsch" / "English (US)").
3. Drag with the left mouse button to rotate/steer the 3D view; scroll the
   mouse wheel to zoom or fly forward/backward; drag with the right mouse
   button (or middle button) to pan/strafe. (GUI sliders ignore mouse-wheel
   events so scrolling the control panel never changes settings by accident.)
4. Left-click any star in the 3D viewport (or in the "Stars" list) to view
   its astrophysical data, encounter uncertainties, remnant-progenitor
   classification, and confirmed exoplanets and smoothly transfer focus to
   that star. Double-click a star (or click "Fly to Star") to fly to it.
5. Open the "Time" tab (or press Space) to animate 6D stellar motions, or
   open the "Analysis" tab to explore close star-to-star encounters,
   stellar streams, wide binaries, and interactive 2D astrophysics diagrams.


NAVIGATION AND CONTROLS
The program supports two navigation modes (toggle with F, in the Controls
menu, or in the View / 3D Mouse tabs):
- Orbit Mode (default on first launch): Orbit around the currently focused
  star (initial focus: Sun).
- Free Flight (6DOF): Explore the 3D starfield freely like a spacecraft.

Standard Mouse Controls:
- Left-drag: Rotate foreground/background around the focus (Orbit) or steer
  look direction (Free Flight).
- Mouse wheel: Zoom in/out (Orbit) or thrust forward/backward (Free Flight).
  Wheel zoom strength is adjustable from 20% to 350% in View and 3D Mouse.
  Mouse-wheel events on GUI sliders are disabled application-wide.
- Right-drag or middle-drag (or Shift + Left-drag): Pan / strafe laterally
  and vertically in the view plane.
- Left-click on a star: Select star, display its information & exoplanets,
  and transfer the movement focus to the clicked star. Click the Sun (or
  use View > Set Focus to Sun) to return focus to the Sun.
- Double-click on a star: Smooth warp flight directly to that star.

Keyboard Flight & Shortcuts:
- W / A / S / D and Q / E: Smooth 3D flight thrusters (hold Shift for boost).
- Space: Play / Pause time evolution.
- F: Toggle Free Flight / Orbit mode.
- R: Reset camera to the current focus star.
- 5 / 4 / 1 / 3 / 2: 200 ly / 150 ly / 100 ly / 50 ly / 25 ly camera
  overview presets (pressing 5 / 200 ly Overview automatically raises the
  Display Radius to 200 ly if set lower).
- T / V: North Galactic Pole (top view) / Galactic Plane (side view).
- Ctrl+R: Start / Stop full-GUI MP4 video recording.
- Ctrl+P: Save screenshot of the program window as PNG.
- Ctrl+S / Ctrl+O: Save / Load simulation state (JSON).
- F11 / Esc: Toggle borderless fullscreen mode (outside fullscreen, Esc
  clears the current star selection and analysis highlights).
- F1: Open the in-app Help & Controls dialog.

3Dconnexion SpaceMouse (6DOF, Windows):
- Connected automatically via the bundled hidapi.dll without requiring
  extra drivers or SDKs.
- Default behavior with "Cable toward user" and "Vertical" zoom axis:
  In Orbit Mode (default at first launch):
  * Push cap down / pull cap up: Zoom out / zoom in.
  * Twist cap clockwise / counter-clockwise: Rotate foreground left / right
    around the focus star.
  * Tilt away from user / toward user: Rotate foreground up / down around
    the focus star.
  * Tilt left / right: Roll counter-clockwise / clockwise around the
    focus-monitor axis.
  * Push left / right or away / toward user: Pan horizontally / vertically
    in the view plane.
  In Free Flight Mode (6DOF):
  * Push cap down / pull cap up: Zoom out (fly backward) / zoom in (fly
    forward).
  * Twist cap clockwise / counter-clockwise: Turn field of view right /
    left.
  * Tilt away from user / toward user: Turn field of view down / up.
  * Tilt left / right: Roll view counter-clockwise / clockwise around the
    viewing axis.
  * Push cap right / left: Shift field of view right / left.
  * Push cap away from user / toward user: Shift field of view up / down.
  (If the Zoom Axis is switched to "Depth" in the 3D Mouse tab, forward/
  backward push and vertical push/pull swap roles.)
- Horizon lock ("Lock horizon (no roll)") is disabled by default so full
  6DOF roll is immediately available; it can be enabled in the 3D Mouse tab.
- SpaceMouse hardware buttons: Button 1 resets camera to focus; Button 2
  toggles Free Flight / Orbit mode.


USER INTERFACE AND THE 6 CONTROL TABS
The main window consists of a top menu bar (fully interactive in normal and
borderless fullscreen mode), a resizable left control panel with permanent
MP4 video recording controls, live catalog header summary, and 6 tabs, a
hardware-accelerated 3D OpenGL viewport with 2D HUD & dynamic legend, and a
bottom status bar showing epoch, focus star & camera distance, visible star
count, FPS, and 3D mouse status.

1. Stars Tab:
   - Live search across star names (EN/DE), Bayer/Flamsteed, HIP, HD, GJ,
     Gaia DR3 IDs, spectral types, and class shortcuts ("RG", "WD", "NS",
     or aliases such as "WD 0810-353" or "WDJ181058.67+311940.94").
   - 6 sorting criteria: Distance, Brightness, Name (A-Z), Exoplanet count,
     Physical radius, and 3D space velocity.
   - Checkbox "Only exoplanet hosts" filters both the list and the 3D scene.
   - Button "Fly to Star" flies smoothly to the selected star; "Expand
     Catalog" opens the Gaia DR3 / SIMBAD / Import dialog.
   - "Star Information" card shows catalog IDs, spectral type & object
     class, effective temperature, current & J2000 distance, apparent &
     absolute magnitude, radius / mass / luminosity, Galactic coordinates
     (X, Y, Z), space velocity (U, V, W), proper motion & radial velocity
     (with Gaia DR3 RV error), closest approach to the Sun with Monte
     Carlo uncertainties (+/- 1 sigma, median and 90% interval; "not
     determinable" without RV or proper motion), RUWE, RV warnings, remnant-progenitor card
     (when applicable), data source, astrophysical notes, and exoplanets.

2. Exoplanets Tab:
   - Displays all confirmed exoplanets linked to loaded stars (1,157 planets
     around 758 host stars within 200 ly) with search by planet, host star,
     method, or facility.
   - Filter "Potentially habitable zone only (temperate)" highlights
     temperate Earth-to-super-Earth candidates.
   - Clicking a planet focuses its host star and displays orbital period,
     semi-major axis (AU), eccentricity, radius, mass, equilibrium
     temperature, and discovery metadata.
   - Close-up animated schematic orbits around host stars (logarithmically
     scaled; habitable-zone orbits colored emerald green).
   - "Update NASA Exoplanet Archive..." downloads the latest confirmed
     planets live, backs up the previous exoplanets_local.json to
     exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json (UTC), and logs
     the download in cache/exoplanet_download_log.json.

3. Time Tab:
   - Simulation Epoch: Any year from -5,000,000 to +5,000,000, jump to
     Present (2026) or J2000.0, or pick a Close Stellar Encounter preset
     (Barnard's Star, Alpha Centauri, Ross 248, Gliese 445, Sirius,
     Scholz's Star at -78 kyr, Gliese 710 at +1.296 Myr).
   - Time Evolution & Speed: Play forward/reverse, pause, single step,
     selectable unit (Years/s up to 100,000 yr/s) and speed factor.
   - Dynamics model: "Linear (Exact 3D Space Velocity)" or "Galactic
     Potential (Epicyclic + Vertical Osc.)".
   - 3D Motion Trails & Vectors, plus Time Range & Loop Animation scrubber.

4. View Tab:
   - Language & Navigation: Switch German/English, Free Flight/Orbit mode,
     flight speed, and mouse-wheel zoom strength (20-350%).
   - Star Rendering & Filters:
     * Color Mode: Spectral / Temperature, 3D Space Speed, Galactic
       Population (Thin / Thick Disk / Halo), Vertical Velocity W, or
       Active Stream / Highlight (with synchronized dynamic 2D legend).
     * Size Scale: Physical Radius (R / R_sun) or Luminosity / M_abs.
     * Sliders for Star Size, Corona / Glow, Display Radius (10 to 200+ ly),
       and Apparent Magnitude Limit (4.0 to 20.0 mag).
   - Spectral Class Filter: Checkboxes for all 13 classes (O, B, A, F, G,
     K, M, L, T, Y, RG, D, NS).
   - Remnant Progenitors (Mass & Binaries): Highlight or isolate Neutron
     Star (8-20 M_sun / interacting binary) and Black Hole (>= 20 M_sun /
     interacting binary) candidates, with toggle for interacting binaries
     (mass transfer / AIC / DWD merger), concentric double-ring 3D markers,
     and clickable quick-jump links to each candidate.
   - Overlays & Orientation: Galactic Grid, Distance Shells (50 / 100 /
     150 / 200+ ly), Height Stems, Star Labels, Classification Symbols,
     Exoplanet Rings & Orbits, Deep Background Starfield, HUD, Legend,
     Display Settings, Galactic Grid spacing/transparency/color, and Camera
     Presets (200 / 150 / 100 / 50 / 25 ly, North Pole, Plane).

5. 3D Mouse Tab:
   - Connection status, mode, zoom axis, cable direction, axis sensitivities,
     deadzone, dominant axis, horizon lock (OFF by default), axis inversions,
     live 6DOF telemetry bars, and mouse zoom strength.

6. Analysis Tab (4 Sub-Tabs):
   - Sub-Tab 1 — Close Encounters: Search close passages for a chosen target
     star or all star pairs within a distance shell and time window. Filters
     out co-moving wide binaries and flags doubtful RVs (known artifacts
     WD 0810-353 and GJ 1087, white dwarfs, errors > 10 km/s, speeds
     > 160 km/s). All pairs are evaluated. Displays closest distance and
     epoch with Monte Carlo uncertainties (+/- 1 sigma, median and 90%
     interval; tooltip & 3D badge).
     Double-clicking jumps to the exact encounter epoch and draws both 3D
     trajectories and the closest-approach link.
   - Sub-Tab 2 — Stellar Streams: Inspect 9 predefined moving groups &
     dynamical streams or run automatic 3D (U, V, W) DBSCAN velocity-space
     clustering, compare spectral-class enrichment against the field, and
     highlight streams in 3D with synchronized trails & velocity vectors.
   - Sub-Tab 3 — Wide Binaries: Detect co-moving binary and multiple systems
     from projected separations (AU / ly) and tangential relative speeds,
     with Keplerian orbital-period estimates and 3D connecting links. "Only
     pairs consistent with binding" is a necessary condition, not a proof.
     Default settings (to 200 ly): 6,054 pairs;
     the table lists all pairs found.
   - Sub-Tab 4 — Astrophysics Diagrams (+ "Large Window"):
     * Embedded interactive canvas and resizable non-modal "Large Window"
       with layout buttons "HRD + UV + Toomre", "HRD / CMD", "(U, V) Plane",
       "Toomre", "AVR + Z", "AVR", and "Z-Profile".
     * Selector "HRD variant" with three options:
       - Observed, M_G vs. BP-RP (default): Gaia measurements without any
         model. 59,854 stars. Stars without Gaia colour (e.g. Sirius) and
         stars with too faint (signal-to-noise BP < 20, RP < 30) or
         contaminated BP/RP flux (neighbouring stars) are omitted.
       - Observed, M_G vs. G-RP: 65,164 stars; reaches the faintest red
         and brown dwarfs.
       - Derived, luminosity vs. T_eff: 63,237 stars. T_eff from the Gaia
         colour (one relation each for dwarfs, giants, and white dwarfs)
         or literature/B-V. Dwarfs later than about M8 (M_G > 15.2) are
         almost entirely missing because Gaia colours give no temperature
         there; their info card shows an estimate.
     * The axes automatically adapt to the loaded stars.
     * Click any point to focus the star in 3D; drag a box to highlight all
       enclosed stars in 3D; click "Screenshot (PNG)" in the Large Window
       to save the pure diagram display area as a PNG file.


GAIA DR3 QUALITY FILTERING AND ASTROPHYSICAL NOTES
- Gaia DR3 Astrometry Quality Filter: In crowded regions just above and
  below the Galactic midplane toward the Galactic Center (e.g., Baade's
  Window), faint (G ~ 18-21 mag) background Galactic Bulge stars can obtain
  spurious 16-60 mas parallaxes with 1.0-3.5 mas errors, projecting them
  into the local 200 ly volume as artificial M-dwarfs and fake "White
  Dwarfs". The bundled catalog therefore selects by membership in the GCNS
  (Smart et al. 2021); sources outside the GCNS with measured RV are kept.
  Live downloads use passes_gaia_astrometry_quality() (RUWE, parallax_error
  and SNR according to brightness and RV availability). This fallback is
  strict at G >= 17.5 and loses genuine objects (GCNS test: 17 % at G = 19,
  92 % at G = 20-21). See DETAILS_LOCAL_SPACE_3D_EN.pdf for details.
- Interacting-Binary Remnant Progenitors: Within 200 ly, no single star
  exceeds the 8 M_sun core-collapse threshold (most massive: Achernar at
  6.7 M_sun), yet three interacting close binaries qualify as Neutron Star
  progenitor candidates via binary evolution: Achernar (6.7 + 2.0 M_sun,
  periastron ~2.0 AU, mass transfer/merger), IK Pegasi (1.65 M_sun A8m +
  1.15 M_sun massive WD, AIC vs. Type Ia SN), and WDJ181058.67+311940.94
  (0.834 + 0.721 = 1.555 M_sun super-Chandrasekhar DWD, Type Ia SN vs.
  alternative Merger-Induced Collapse). All three come from a curated
  literature list.
- WD 0810-353 (Gaia DR3 5544743925212648320): Its Gaia DR3 radial velocity
  (-373.7 km/s) is a magnetic Zeeman-shift artifact (Landstreet, Villaver
  & Bagnulo 2023, ApJ 952, 129); no Solar System encounter occurs.
- Prediction Horizons: Detailed quantitative error budgets and prediction
  horizons (high-precision, reliable, and transitional regimes) are
  documented in DETAILS_LOCAL_SPACE_3D_EN.pdf.


CATALOG EXPANSION, BACKUPS AND DOWNLOAD LOGS
Open "Stars & Data > Expand Star Catalog..." (or the button in Tab 1) to:
- Download additional stars live from ESA Gaia DR3 TAP (up to 1,000 ly,
  automatic mirror failover across NOIRLab, ESA, and CDS VizieR, quality
  filter on the server). Nearest stars first; default 100,000, at most
  300,000 stars. If the limit is reached, a warning states the distance to
  which the result is complete.
- Look up individual stars by name/ID via SIMBAD / Gaia DR3 (e.g., Canopus,
  Betelgeuse, Rigel, PSR J0437-4715, HD 189733).
- Import local CSV, CSV.GZ, JSON, or JSON.GZ catalogs.
- Reset the Gaia expansion cache back to the bundled 200 ly default at any
  time ("Reset Gaia Cache (Default 200 ly)").
- Download Logging & Backups:
  * Every Gaia DR3 / SIMBAD download is logged with UTC date, time, query
    parameters, and star counts in cache/gaia_download_log.json.
  * Every NASA Exoplanet Archive update backs up the previous
    exoplanets_local.json to exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json
    (UTC) before overwriting, and logs the download in
    cache/exoplanet_download_log.json.


MP4 VIDEO RECORDING AND SCREENSHOTS
- MP4 Video Recording (top-left button or File > Start MP4 Video Recording,
  Ctrl+R): Captures the entire native-resolution GUI via asynchronous
  OpenGL PBO readback and ffmpeg H.264 encoding (Real-time 1:1 or Smooth
  25 FPS; default folder: videos\).
- Screenshot (File > Save Window Screenshot, Ctrl+P): Saves the whole
  program window with menu, control panel, 3D view, and status bar as PNG
  (default folder: screenshots\).
- Diagram Screenshot ("Screenshot (PNG)" button in the Large Window):
  Saves the pure 2D diagram canvas as PNG (default folder: screenshots\).


SETTINGS AND SAVED FILES
All user settings are automatically saved on exit to:
   <application folder>/cache/session_state.json
Complete simulation states can be exported/loaded via File > Save State /
Load State (JSON), and custom visual profiles inside Display Settings.


LICENSES, DATA CREDITS, CITATION AND CONTACT
- Application source code (including local_space/icons/, tests/, and
  tools/clean_catalog.py), Windows batch files, README files,
  DETAILS_LOCAL_SPACE_3D_EN.pdf, DETAILS_LOCAL_SPACE_3D.pdf,
  requirements.txt, and CITATION.cff: Apache License 2.0 (see LICENSE and
  NOTICE).
- Bundled hidapi.dll (libusb/hidapi v0.15.0): redistributed under
  BSD-3-Clause (see THIRD_PARTY_NOTICES.txt).
- Bundled astronomical catalogs in data/: derived from ESA Gaia DR3 /
  GCNS, Hipparcos-2, HYG Database v4.0 (CC BY-SA 4.0), and NASA Exoplanet
  Archive (see NOTICE and THIRD_PARTY_NOTICES.txt for full attributions and
  license terms).
- Reference data in tools/reference/: extracts from ESA Gaia DR3 / GCNS,
  Hipparcos-2, and SIMBAD. The log tools/catalog_cleanup_log.csv documents
  the changes to the star catalog in data/ and is subject to the same
  attributions and terms (see NOTICE and THIRD_PARTY_NOTICES.txt).
- Third-party Python dependencies retain their own licenses (see
  THIRD_PARTY_NOTICES.txt).
- Use CITATION.cff when citing this software (v1.2.0).
- Contact: Michael Hunnekuhl, michael_hunnekuhl@web.de
