LOCAL SPACE 3D SIMULATION
=========================
Build 2026_11_29 (v1.0.0) | Windows / Linux / macOS (desktop and laptop)
CPython 3.10 or newer, 64-bit
German README: README_GER.txt

Author: Michael Hunnekuhl
Contact: michael_hunnekuhl@web.de
Date: 29 November 2026
Copyright (c) 2026 Michael Hunnekuhl


PURPOSE
Local Space 3D Simulation is an interactive, hardware-accelerated 3D flight
simulation of our Solar System's local interstellar neighborhood. The
bundled dataset covers a 150 light-year radius around the Sun based on real
astronomical catalogs (ESA Gaia DR3, Hipparcos / HYG v4.0, curated nearby
stars, and the NASA Exoplanet Archive) and can be expanded dynamically to
larger distances via live ESA Gaia DR3 TAP downloads, single-star lookups,
or local CSV/JSON catalog imports.

Key capabilities at a glance:
- 39,765 real stars within 150 light-years (including the Sun; 23,054 with
  measured 3D radial velocity, 134 Red Giants, 6,306 White Dwarfs).
- 931 confirmed exoplanets linked directly to 589 host stars within 150 ly
  (1,380 confirmed exoplanets bundled out to 250 ly for catalog expansion).
- Distinct spectral colors, selectable physical-radius or luminosity size
  scaling, and dedicated 3D/2D classification symbols for Red Giants (RG),
  White Dwarfs (D), and Neutron Stars (NS).
- 6D stellar time evolution using either exact linear space motion or a
  Milky Way Galactic potential (epicyclic + vertical disk oscillation),
  with 3D motion trails, velocity vectors, and close-encounter presets.
- Intuitive 3D navigation with standard mouse/keyboard (Free Flight or
  Orbit mode) or a 3Dconnexion SpaceMouse (6DOF, Windows).
- Customizable Galactic reference grid (ring spacing, angular spacing,
  translucent circular disk surface with adjustable transparency & color).
- Full-GUI native-resolution MP4 video recording and PNG screenshots.
- Bilingual user interface (German and US English), switchable live.


RELEASE FILES
main.py                           program entry point
setup_venv.bat                    Windows installation file (creates .venv)
start_local_space.bat             Windows start file
requirements.txt                  list of required Python packages
hidapi.dll                        HIDAPI 0.15.0 (64-bit Windows) for
                                  3Dconnexion SpaceMouse (BSD-3-Clause)
local_space\                      application package (astrometry, catalog,
                                  camera, fetchers, gl_widget, main_window,
                                  dialogs, recorder, spacemouse, styles,
                                  i18n, visual_settings)
data\local_stars_150ly.json.gz    bundled 150 ly real star catalog
data\exoplanets_local.json.gz     bundled confirmed exoplanets (<= 250 ly)
README_EN.txt                     this file (English)
README_GER.txt                    German README
CITATION.cff                      citation metadata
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
  installation, the simulation works fully offline with the bundled 150 ly
  catalog. Internet access is only needed for optional live Gaia DR3 /
  SIMBAD / NASA Exoplanet Archive updates.
- Python packages (see requirements.txt): PySide6, PyOpenGL, NumPy, Pillow,
  and imageio-ffmpeg. pip installs further indirect packages they depend on.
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
   origin of the 150 light-year neighborhood (epoch 2026).
2. Switch language at any time via the top menu "Sprache / Language" or in
   the "View" tab ("Deutsch" / "English (US)").
3. Drag with the left mouse button to rotate/steer the 3D view; scroll the
   mouse wheel to zoom or fly forward/backward; drag with the right mouse
   button (or middle button) to pan/strafe.
4. Left-click any star in the 3D viewport (or in the "Stars" list) to view
   its astrophysical data and confirmed exoplanets and smoothly transfer
   the movement focus to that star. Double-click a star (or click
   "Fly to Star") to fly smoothly right up to it.
5. Open the "Time" tab (or press Space) to animate the 6D stellar motions
   forward into the future or backward into the past, or select a famous
   close stellar encounter preset (such as Alpha Centauri or Gliese 710).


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
- 4 / 1 / 3 / 2: 150 ly / 100 ly / 50 ly / 25 ly camera overview presets.
- T / E: North Galactic Pole (top view) / Galactic Plane (side view).
- Ctrl+R: Start / Stop full-GUI MP4 video recording.
- Ctrl+P: Save 3D viewport screenshot as PNG.
- Ctrl+S / Ctrl+O: Save / Load simulation state (JSON).
- F11 / Esc: Toggle borderless fullscreen mode (outside fullscreen, Esc
  clears the current star selection).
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


USER INTERFACE AND THE 5 CONTROL TABS
The main window consists of a top menu bar (fully interactive in normal and
borderless fullscreen mode), a resizable left control panel with permanent
MP4 video recording controls and 5 tabs, a hardware-accelerated 3D OpenGL
viewport with 2D HUD & spectral legend, and a bottom status bar showing
epoch, focus star & camera distance, visible star count, FPS, and 3D mouse
status.

1. Stars Tab:
   - Live search across star names (EN/DE), Bayer/Flamsteed, HIP, HD, GJ,
     Gaia DR3 IDs, spectral types, and class shortcuts ("RG" for Red
     Giants, "WD" for White Dwarfs, "NS" for Neutron Stars, or aliases such
     as "WD 0810-353").
   - 6 sorting criteria: Distance (nearest first), Brightness, Name (A-Z),
     Exoplanet count, Physical radius, and 3D space velocity.
   - Checkbox "Only exoplanet hosts" filters both the list and the 3D scene.
   - Button "Fly to Star" (rocket icon) flies smoothly to the selected star;
     "Expand Catalog" opens the Gaia DR3 / SIMBAD / Import dialog.
   - "Star Information" card shows catalog IDs, spectral type & object
     class, effective temperature, current distance at the active epoch and
     reference distance (J2000), apparent & absolute magnitude, radius /
     mass / luminosity, Galactic coordinates (X, Y, Z) in light-years,
     space velocity (U, V, W) in km/s, proper motion & radial velocity,
     closest linear approach to the Sun, data source, astrophysical notes,
     and confirmed exoplanets.

2. Exoplanets Tab:
   - Displays all confirmed exoplanets linked to loaded stars (931 planets
     around 589 host stars within 150 ly) with search by planet, host star,
     method, or facility.
   - Filter "Potentially habitable zone only (temperate)" highlights
     temperate Earth-to-super-Earth candidates (marked with a star icon).
   - Clicking a planet focuses its host star and displays orbital period,
     semi-major axis (AU), eccentricity, radius (Earth & Jupiter radii),
     mass, equilibrium temperature (K & C), and discovery metadata.
   - When zoomed close to an exoplanet host star, animated schematic orbits
     are drawn around the star (logarithmically scaled from measured
     semi-major axes and animated relative to measured orbital periods;
     potentially habitable orbits are colored emerald green).
   - "Update NASA Exoplanet Archive..." downloads the latest confirmed
     planets live from Caltech/NASA TAP.

3. Time Tab:
   - Simulation Epoch: Set any year from -5,000,000 to +5,000,000, jump to
     Present (2026) or J2000.0, or pick a Close Stellar Encounter preset
     (Barnard's Star, Alpha Centauri, Ross 248, Gliese 445, Sirius,
     Scholz's Star at -70 kyr, Gliese 710 at +1.29 Myr).
   - Time Evolution & Speed: Play forward, play reverse, pause, or step
     single time units with selectable unit (Years/s up to 100,000 yr/s)
     and factor slider.
   - Dynamics model: Choose between "Linear (Exact 3D Space Velocity)" and
     "Galactic Potential (Epicyclic + Vertical Osc.)" modeling local Milky
     Way epicyclic motion and vertical disk oscillation.
   - 3D Motion Trails & Vectors: Toggle 3D trails (scope: selected star
     only, ~80 famous & bright neighbors, or up to 120 exoplanet hosts;
     adjustable +/- kyr span) and 3D velocity vectors (shown for up to the
     350 brightest visible stars with measured 3D radial velocity).
   - Time Range & Loop Animation: Confine playback to a custom start/end
     year range with optional continuous looping and a timeline scrubber.

4. View Tab:
   - Language & Navigation: Switch German/English, Free Flight/Orbit mode,
     flight speed, and mouse-wheel zoom strength (20-350%).
   - Star Rendering & Filters:
     * Size Scale: "Physical Radius (R / R_sun)" (compressed power/log
       scale from catalog/Stefan-Boltzmann radii) or "Luminosity / Abs.
       Magnitude (M)".
     * Sliders for Star Size, Corona / Glow, Display Radius (10 to 150+ ly),
       and Apparent Magnitude Limit (4.0 to 20.0 mag).
   - Spectral Class Filter: Individual checkboxes for all 13 classes:
     O, B, A, F, G, K, M, L, T, Y, RG (Red Giants), D (White Dwarfs), and
     NS (Neutron Stars).
   - Overlays & Orientation: Toggle Galactic Reference Grid, Distance
     Shells (50 / 100 / 150+ ly), Height Stems to the Galactic Plane (for
     up to 450 brightest visible stars), Star Labels, Classification
     Symbols (RG / D / NS), Exoplanet Host Rings, Close-Up Exoplanet
     Orbits, Deep Background Starfield (subtle procedural Milky Way
     backdrop of 3,400 faint stars), HUD Info Overlay, and Spectral Class
     Legend. "Display Settings..." opens custom colors, line widths, and
     JSON display profile save/load.
   - Galactic Grid (Spacing & Surface):
     * Ring spacing: adjustable from 5 to 150 ly (default: 25 ly).
     * Angle spacing: selectable from exact integer divisors of 360 degrees
       (5 to 360 deg; default: 30 deg).
     * Surface transparency: 0% to 100% slider in 1% steps (default: 95%,
       creating a subtle 5% opaque circular plane disk).
     * Surface color: selectable via color picker (default: white #FFFFFF).
   - Camera Presets: 150 ly Overview, 100 ly Overview, 50 ly Region, 25 ly
     Close-Up, Galactic North Pole, and Galactic Plane.

5. 3D Mouse Tab:
   - Connection status badge, enable toggle, and Reconnect button.
   - Mode (Free Flight / Orbit), Zoom Axis (Vertical or Depth), Cable
     Direction (toward or away from user), Rotation / Zoom / Pan
     sensitivities, and Deadzone.
   - Options: Dominant axis, Lock horizon (OFF by default), and individual
     axis inversions (forward/zoom, rotation, pan/strafe).
   - Live 6DOF telemetry bars (TX, TY, TZ, RX, RY, RZ) and Mouse Zoom
     Strength slider + quick mouse/keyboard reference.


STAR CLASSIFICATION AND ASTROPHYSICAL NOTES
- Main-sequence & subgiant classes: O, B (blue), A (blue-white), F (yellow-
  white), G (solar yellow), K (orange), M (red).
- RG (Red Giants): Evolved luminous giants (luminosity classes I-III or
  large cool giants; 134 in the 150 ly catalog including Gacrux, Aldebaran,
  Arcturus, Capella, Pollux, Dubhe, Alkaid, Kochab). Rendered with
  temperature-graded reddish hues and a subtle warm outer ring.
- D (White Dwarfs, "Degenerate"): Compact stellar remnants (6,306 in the
  150 ly catalog, including named nearby classics Sirius B, Procyon B,
  40 Eridani B, and Stein 2051 B). Marked with an ice-cyan diamond symbol
  in 3D, labels, legend, star list, and info card.
- L / T / Y (Brown Dwarfs): Cool substellar objects and ultra-cool dwarfs.
- NS (Neutron Stars): No neutron star is known within 150 ly, but a
  dedicated NS class with a violet pulsar ring & bipolar beams symbol is
  already built in for catalog expansions beyond 150 ly.
- Meaning of "3D-RV": Stars with a measured Radial Velocity (line-of-sight
  Doppler velocity in km/s) in addition to 2D proper motion, providing a
  complete 3D space velocity vector (U, V, W). For stars without measured
  RV (mostly faint dwarfs below Gaia's RVS limit), vr = 0 km/s is assumed.
- Note on Gaia DR3 5544743925212648320 (WD 0810-353): Raw Gaia DR3 data
  lists vr = -373.7 km/s, which mathematically produces a close flyby near
  year ~31,220. Follow-up spectropolarimetry (Landstreet, Villaver &
  Bagnulo 2023, ApJ 952, 129) proved this value is a Zeeman-shift artifact
  of its ~30-45 MG magnetic field; no close Solar System encounter occurs.
  This explanation and citation are shown directly in the star's info card.
- Time-evolution horizon: With Gaia DR3 astrometry and measured RVs,
  extrapolations are highly accurate up to ~1-2 Myr (even linearly) and
  reliable up to ~5-6 Myr using the Galactic Potential mode (Bailer-Jones
  2022). Beyond ~10-20 Myr, Galactic potential uncertainties and giant
  molecular clouds limit deterministic orbit prediction.


CATALOG EXPANSION AND CUSTOM IMPORT
Open "Stars & Data > Expand Star Catalog..." (or the button in Tab 1) to:
- Download additional stars from ESA Gaia DR3 TAP (up to 1,000 ly, custom
  magnitude limit, optional 3D-RV-only filter, automatic mirror failover
  across NOIRLab, ESA, and CDS VizieR).
- Look up and add any individual star by name or ID via SIMBAD / Gaia DR3
  (e.g., Betelgeuse, Rigel, PSR J0437-4715, HD 189733).
- Import local CSV, CSV.GZ, JSON, or JSON.GZ catalogs (including HYG and
  Gaia CSV exports) with coordinates and parallax or distance.
- Reset the expansion cache back to the bundled 150 ly default at any time.


MP4 VIDEO RECORDING AND SCREENSHOTS
- MP4 Video Recording (button in the top-left header or File > Start MP4
  Video Recording, Ctrl+R): Captures the entire native-resolution GUI
  including the 3D OpenGL viewport, 2D HUD, labels, and control panel via
  asynchronous OpenGL PBO readback and ffmpeg H.264 encoding.
  * Real-time (1:1 Speed): Matches real wall-clock playback duration.
  * Smooth 25 FPS (Accelerated): Writes every rendered frame 1:1 without
    frame duplication for smooth time-lapse recordings.
  When stopped, a Save dialog lets you choose the destination .mp4 file
  (default folder: videos\).
- 3D Screenshot (File > Save 3D Screenshot, Ctrl+P): Saves the 3D viewport
  as PNG (default folder: screenshots\).


SETTINGS AND SAVED FILES
All user settings (language, epoch, camera mode, speeds, zoom strength,
star size/glow/radius/magnitude filters, overlay flags, Galactic Grid
spacing/transparency/color, and visual style colors) are automatically
saved on exit to:
   <application folder>/cache/session_state.json
Complete simulation states can also be exported to and loaded from custom
JSON files via File > Save State / Load State. Custom color/grid display
profiles can be saved and loaded inside Display Settings.


LICENSES, DATA CREDITS, CITATION AND CONTACT
- Application source code, Windows batch files, README files,
  requirements.txt, and CITATION.cff: Apache License 2.0 (see LICENSE and
  NOTICE).
- Bundled hidapi.dll (libusb/hidapi v0.15.0): redistributed under
  BSD-3-Clause (see THIRD_PARTY_NOTICES.txt).
- Bundled astronomical catalogs in data/: derived from ESA Gaia DR3, HYG
  Database v4.0 (CC BY-SA 4.0), and NASA Exoplanet Archive (see NOTICE and
  THIRD_PARTY_NOTICES.txt for full attributions and license terms).
- Third-party Python dependencies retain their own licenses (see
  THIRD_PARTY_NOTICES.txt).
- Use CITATION.cff when citing this software.
- Contact: Michael Hunnekuhl, michael_hunnekuhl@web.de
