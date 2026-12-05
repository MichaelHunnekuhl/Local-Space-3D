LOKALE STELLARE UMGEBUNG 3D-SIMULATION (LOCAL SPACE 3D)
=======================================================
Build 2026_12_02 (v1.2.0) | Windows / Linux / macOS (Desktop und Laptop)
CPython 3.10 oder neuer, 64-Bit
Englische README: README_EN.txt
Technische & Astrophysikalische Details (Deutsch): DETAILS_LOCAL_SPACE_3D.pdf
  (Englisch: DETAILS_LOCAL_SPACE_3D_EN.pdf)
Prüfbericht (Review durch Claude Opus 5.5): PRUEFBERICHT_v1.1.0.md
  (Englisch: TEST_REPORT_v1.1.0_EN.md)

Autor: Michael Hunnekuhl
Kontakt: michael_hunnekuhl@web.de
Datum: 2. Dezember 2026
Copyright (c) 2026 Michael Hunnekuhl


ZWECK
Die Lokale Stellare Umgebung 3D-Simulation (Local Space 3D Simulation) ist
eine interaktive, hardwarebeschleunigte 3D-Flugsimulation und
astrophysikalische Analyseumgebung für die lokale stellare Nachbarschaft
unseres Sonnensystems. Der mitgelieferte qualitätsbereinigte Datensatz
umfasst einen Radius von 200 Lichtjahren um die Sonne auf Grundlage echter
astronomischer Kataloge (ESA Gaia DR3, Hipparcos / HYG v4.0, kuratierte
Nachbarsterne sowie NASA Exoplanet Archive) und lässt sich direkt aus dem
Programm heraus über ESA Gaia DR3 TAP (inkl. automatischer Astrometrie-
Qualitätsbereinigung), SIMBAD-Einzelsternsuche oder lokale CSV-/JSON-
Importe beliebig erweitern.

Wichtigste Funktionen im Überblick (v1.2.0):
- 73.190 Objekte bis 200 Lichtjahre Entfernung (inkl. Sonne; davon 48.989
  mit Radialgeschwindigkeit, 268 Rote Riesen, 3.973 Weiße Zwerge und 1.121
  L/T/Y-Objekte). Datenstand: Gaia DR3; Hauptkriterium ist die
  Mitgliedschaft im Gaia Catalogue of Nearby Stars (GCNS).
- 1.157 Exoplaneten direkt verknüpft mit 758 Wirtssternen im 200-Lj-Bereich
  (insgesamt 1.380 bis 250 Lj im Paket; 29 als umstritten gekennzeichnet).
- Physikalisch fundierte Spektralfarben, 5 umschaltbare 3D-Farbmodi
  (Spektraltyp/Temperatur, 3D-Geschwindigkeit, Galaktische Population,
  Vertikalgeschwindigkeit W, Aktiver Sternstrom), wählbarer Größen-Maßstab
  (physikalischer Radius oder Leuchtkraft) sowie eigene 3D-/2D-Symbole für
  Rote Riesen (RG), Weiße Zwerge (D) und Neutronensterne (NS).
- Zeitevolution (±5 Mio. Jahre) wahlweise mit linearer 3D-Raumbewegung oder im
  Galaktischen Potenzial der Milchstraße (lokale Hill-/Epizykelnäherung
  + vertikale Oszillation), mit 3D-Bewegungsspuren, Geschwindigkeitsvektoren
  und Presets für berühmte nahe Sternbegegnungen.
- Integrierte Astrophysik-Analyse-Suite (Tab 6):
  * Stern-zu-Stern-Begegnungssuche mit Monte-Carlo-Fehleranalyse
    (± 1 Sigma, Median und 90-%-Intervall des Abstands).
  * Sternstrom- & Bewegungsgruppen-Analyse (klassische Gruppen + reines
    NumPy-3D-(U, V, W)-DBSCAN-Clustering + Spektralklassen-Anreicherung).
  * Doppelstern- & Mehrfachsystem-Suche mit 3D-Verbindungslinien.
  * Interaktive 2D-Diagramme (HRD/CMD mit dynamischen Achsen, Galaktische
    (U, V)-Ebene, Toomre-Diagramm, Age-Velocity-Dispersion Relation AVR und
    volumenkorrigiertes vertikales Z-Höhenprofil) mit bidirektionaler
    3D-Kopplung und eigenem PNG-Screenshot-Export.
- Einzelstern- & Binärsystem-Endstadien-Filter (Neutronenstern- und
  Schwarze-Loch-Vorläufer inkl. Massentransfer, AIC & DWD-Verschmelzung;
  identifiziert im 200-Lj-Raum Achernar, IK Pegasi und
  WDJ181058.67+311940.94).
- Intuitive 3D-Steuerung mit Standardmaus und Tastatur (Orbit oder Freier
  Flug) sowie alternativ mit einer 3Dconnexion SpaceMouse (6DOF, Windows).
- Einstellbares Galaktisches Referenzgitter (Kreisabstand, Winkelabstand,
  durchscheinende Kreisfläche mit einstellbarer Transparenz und Farbe).
- MP4-Videoaufzeichnung der gesamten GUI in nativer Auflösung sowie
  PNG-Screenshots (gesamtes Programmfenster und 2D-Diagrammfenster).
- Zweisprachige Benutzeroberfläche (Deutsch & Englisch), live umschaltbar.


NEUERUNGEN IN v1.2.0 (GEGENÜBER v1.1.0)
Hinweis: Version v1.1.0 ist eine nicht veröffentlichte Testversion.
- Katalog: Auswahl nach GCNS (1.098 Objekte aufgenommen, 44 entfernt), rund
  1.000 Doppelungen zusammengeführt, falsche HIP-/Gaia-Zuordnungen und
  Epochen berichtigt, Quellen von Astrometrie und RV getrennt angegeben.
- Galaktisches Potenzial: Die Umsetzung in v1.1.0 war falsch (Gliese 710:
  2,1 Lj statt 0,17 Lj) und ist durch die Hill-/Epizykelgleichungen für
  Abstände zwischen Sternen ersetzt.
- Klassifikation: neue Temperaturkalibrierung (Pecaut & Mamajek; Rote
  Überriesen Levesque et al. 2005); weniger falsche Weiße Zwerge und
  L-Zwerge; Leuchtkraft kuratierter Sterne berichtigt.
- HRD/CMD in drei Darstellungen: beobachtet (M_G über BP-RP [Vorgabe] oder
  über G-RP aus geprüfter Gaia-Photometrie) oder abgeleitet (Leuchtkraft
  über T_eff mit einer Farbbeziehung je Sterntyp).
- Begegnungen: vollständige Auswertung aller Paare; Monte-Carlo mit Gaia-
  Korrelationen, 2.000 Stichproben und reproduzierbarem Startwert;
  Warnungen bei fraglichen RV; „nicht bestimmbar“ ohne RV oder
  Eigenbewegung.
- Doppelsterne: projizierte Abstände, Prüfung auf Verträglichkeit mit
  Bindung, Sterne ohne RV einbezogen; die Tabelle listet alle Paare
  (bisher höchstens 600).
- Gaia-Abruf: Filter auf dem Server, nächste Sterne zuerst, Warnung bei
  abgeschnittenem Ergebnis, Vorgabe 100.000 Sterne.
- Außerdem: 9 Bewegungsgruppen, Halo einheitlich ab 180 km/s, umstrittene
  Planeten und geschätzte Radien gekennzeichnet, Seitenansicht auf Taste V,
  (U, V)-Diagramm mit allen 9 Gruppen, Zahlenfelder nehmen „.“ und „,“ an
  und folgen der Programmsprache.


REVIEW DURCH CLAUDE OPUS 5.5 UND PRÜFBERICHT
Version v1.1.0 (nicht veröffentlichte Testversion) wurde am 2. Dezember 2026
von Claude Opus 5.5 (Claude Code) geprüft. Das Review umfasst
Programmfunktionen, Stichprobenvergleiche mit Originaldaten und
begutachteter Fachliteratur (Sternparameter, Sternbegegnungen mit
Fehlerrechnung, Sternpositionen, Exoplaneten), die Bereinigung des
Gaia-Katalogs und einen Vergleich mit ähnlichen kostenlosen Programmen. Es
ergab 14 Befunde (F1 bis F14). Ihre Bearbeitung durch dasselbe KI-System
führte zu v1.2.0; umgesetzte Korrekturen, verbleibende Grenzen und offene
Punkte stehen in den Nachträgen. Der Bericht ersetzt keine Begutachtung
durch Fachleute.
- Prüfbericht (Deutsch):  PRUEFBERICHT_v1.1.0.md
- Prüfbericht (Englisch): TEST_REPORT_v1.1.0_EN.md


NEUERUNGEN IN v1.1.0 (GEGENÜBER v1.0.0; ZAHLEN NACH DAMALIGEM STAND)
Hinweis: Version v1.1.0 ist eine nicht veröffentlichte Testversion.
Gegenüber dem ersten GitHub-Release v1.0.0 (150 Lj / 39.765 Sterne /
931 Exoplaneten) bringt Version v1.1.0 folgende funktionale Erweiterungen:
- Erweiterter & qualitätsbereinigter 200-Lj-Katalog: 73.258 Sterne (49.454
  mit 3D-RV) und 1.156 bestätigte Exoplaneten um 757 Wirtssterne; durch
  Crowding verfälschte Gaia-DR3-Scheinparallaxen (z. B. Galaktischer Bulge)
  werden sowohl im Standardkatalog als auch bei Live-Gaia-Abrufen (inkl.
  RUWE-Prüfung) automatisch ausgefiltert.
- Neuer Analyse-Tab (Tab 6) mit 4 integrierten Modulen:
  1. Stern-zu-Stern-Begegnungssuche (Zielstern oder Raum-Scan) mit
     vektorisierter 6D-Monte-Carlo-Fehleranalyse (± 1 Sigma und 90-%-KI
     für Minimalabstand und Zeitpunkt).
  2. Sternstrom- & Bewegungsgruppen-Analyse (8 vordefinierte Gruppen +
     reines NumPy-3D-(U, V, W)-DBSCAN-Clustering + Spektralklassen-
     Anreicherung).
  3. 6D-Doppelstern- & Mehrfachsystem-Suche mit 3D-Verbindungslinien.
  4. Interaktive 2D-Astrophysik-Diagramme & Großes Fenster („HRD + UV +
     Toomre“, „AVR + Z“ und Einzelansichten): HRD mit dynamischen
     Leuchtkraft- & T_eff-Achsen (für Überriesen wie Canopus/Beteigeuze/
     Rigel bis zu kühlen Zwergen),
     kontrastreiche rote (U, V)-Gruppenkonturen, Toomre-Diagramm, AVR,
     volumenkorrigiertes Z-Höhenprofil, bidirektionale 3D-Kopplung und
     PNG-Screenshot-Export.
- Endstadien-Vorläufer & 5 3D-Farbmodi: Hervorheben oder Alleindarstellen
  von Neutronenstern- und Schwarze-Loch-Vorläufern für Einzelsterne UND
  wechselwirkende Binärsysteme (Achernar, IK Pegasi,
  WDJ181058.67+311940.94 im 200-Lj-Raum) sowie 5 umschaltbare 3D-Farbmodi
  mit dynamischer 2D-Legende.
- Bedienung, Protokollierung & technische Dokumentation: Mausrad auf allen
  GUI-Slidern deaktiviert, 200-Lj-Übersicht (Taste 5), „Gaia-Cache
  zurücksetzen (Standard 200 Lj)“, automatisches UTC-Backup
  (exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json) und JSON-
  Download-Protokolle für Gaia-DR3- & NASA-Exoplaneten-Abrufe sowie
  zweisprachige technische Begleitdokumente (DETAILS_LOCAL_SPACE_3D.pdf
  & DETAILS_LOCAL_SPACE_3D_EN.pdf).


DATEIEN DES PROGRAMMPAKETS
main.py                           Programmstart
setup_venv.bat                    Windows-Installationsdatei (erstellt .venv)
start_local_space.bat             Windows-Startdatei
requirements.txt                  Liste der benötigten Python-Pakete
hidapi.dll                        HIDAPI 0.15.0 (Windows 64-Bit) für die
                                  3Dconnexion SpaceMouse (BSD-3-Clause)
local_space\                      Programmpaket (analysis, analysis_panel,
                                  astrometry, camera, catalog, diagrams,
                                  dialogs, fetchers, gl_widget, i18n,
                                  main_window, recorder, spacemouse,
                                  styles, visual_settings)
local_space\icons\                Pfeilsymbole der Zahlenfelder (SVG)
data\local_stars_200ly.json.gz    bereinigter 200-Lj-Sternkatalog
data\exoplanets_local.json.gz     mitgelieferte Exoplaneten (<= 250 Lj)
tests\                            Regressionstests (Python unittest)
tools\clean_catalog.py            Skript der Katalogbereinigung
tools\catalog_cleanup_log.csv     Protokoll aller Katalogänderungen
tools\reference\                  Referenzdaten (Gaia DR3/GCNS, Hipparcos-2,
                                  SIMBAD) für Bereinigung und Tests
README.md                         GitHub-Übersicht (Englisch & Deutsch)
README_GER.txt                    diese Datei (Deutsch)
README_EN.txt                     englische README
DETAILS_LOCAL_SPACE_3D.pdf        technischer & astrophysikalischer
                                  Überblick (Deutsch)
DETAILS_LOCAL_SPACE_3D_EN.pdf     technischer & astrophysikalischer
                                  Überblick (Englisch)
PRUEFBERICHT_v1.1.0.md            Prüfbericht zu v1.1.0 (nicht veröffent-
                                  lichte Testversion) mit Nachträgen zur
                                  Überarbeitung bis v1.2.0 (Deutsch)
TEST_REPORT_v1.1.0_EN.md          Prüfbericht (englische Übersetzung)
CITATION.cff                      Zitations-Metadaten (v1.2.0)
LICENSE                           Apache License 2.0 (Code & Hilfsdateien)
NOTICE                            Urheberrecht, Lizenzumfang & Datenquellen
THIRD_PARTY_NOTICES.txt           Hinweise zu Drittsoftware, hidapi & Daten

Das Programmpaket enthält keinen Python-Interpreter, keine virtuelle
Umgebung (.venv) und keine vorinstallierten Python-Pakete. Diese werden wie
unten beschrieben auf dem Zielrechner eingerichtet. Laufzeitordner (.venv,
cache, screenshots, videos) werden bei Bedarf automatisch im
Programmordner angelegt. Belassen Sie alle Dateien des Pakets gemeinsam in
einem eigenen, beschreibbaren Ordner (dem „Programmordner“).


SYSTEMVORAUSSETZUNGEN
- Desktop- oder Laptop-Computer mit Windows 10/11, Linux-Desktop oder macOS
  sowie OpenGL-2.1+-fähigem Grafiktreiber. Die Oberfläche ist nicht für
  Smartphones oder Tablets ausgelegt.
- 64-Bit-CPython 3.10 oder neuer (entwickelt und getestet mit Python
  3.11.4). Empfohlen werden Python 3.10, 3.11, 3.12 oder 3.13 (64-Bit).
- Internetzugang während der Installation (zum Herunterladen der Python-
  Pakete). Nach der Installation arbeitet das Programm mit dem 200-Lj-
  Katalog vollständig offline. Internet wird nur für optionale Live-
  Erweiterungen (Gaia DR3, SIMBAD, NASA Exoplanet Archive) benötigt.
- Python-Pakete (siehe requirements.txt): PySide6, PyOpenGL, NumPy, Pillow
  und imageio-ffmpeg. Alle Analysemodule laufen in reinem NumPy
  und PySide6 ohne zusätzliche Drittpakete.
  Getestet mit PySide6 6.12.0, PyOpenGL 3.1.10, NumPy 2.4.6, Pillow 13.0.0,
  imageio-ffmpeg 0.8.1.
- Optionale Hardware: 3Dconnexion SpaceMouse (Compact, Wireless, Pro,
  Enterprise, SpaceNavigator usw.). Unter Windows (64-Bit) ist hidapi.dll
  bereits im Paket enthalten, sodass die 3D-Maus direkt ohne Zusatz-SDK
  funktioniert. Unter Linux und macOS läuft das Programm mit Standardmaus-
  und Tastatursteuerung (hidapi.dll ist eine Windows-Bibliothek).

In allen drei unten beschriebenen Installationsvarianten wird die virtuelle
Umgebung im Unterordner .venv innerhalb des Programmordners erstellt. Die
Programmdateien bleiben neben .venv, nicht darin. Es sind weder eine
manuelle Aktivierung noch Administratorrechte erforderlich.


INSTALLATION UNTER WINDOWS
1. Installieren Sie 64-Bit-Python 3.10 oder neuer inklusive „py“-Launcher:
   https://www.python.org/downloads/windows/
   (Die Option „Add python.exe to PATH“ bei der Python-Installation ist
   hilfreich.)
2. Kopieren oder entpacken Sie alle Paketdateien in einen neuen, möglichst
   kurzen Ordnerpfad, zum Beispiel:
   %USERPROFILE%\Local_Space
   Verwenden Sie keinen tief verschachtelten Pfad: PySide6 installiert
   Dateien mit sehr langen Pfadnamen, was ohne aktivierte Windows-Langpfad-
   Unterstützung bei pip zu „No such file or directory“ führen kann.
3. Erstellen Sie die virtuelle Umgebung und installieren Sie die Pakete
   entweder mit setup_venv.bat (Variante A, empfohlen) oder manuell
   (Variante B).

   Variante A - Installationsdatei (empfohlen):
   Doppelklicken Sie auf setup_venv.bat im Programmordner. Die Datei sucht
   automatisch die neueste installierte 64-Bit-Python-Version ab 3.10 (über
   den py-Launcher, python.exe im PATH oder Standard-Installationspfade),
   legt .venv im Programmordner an, aktualisiert pip, installiert alle
   Pakete aus requirements.txt und prüft sie mit pip check.
   Um eine bestimmte Python-Installation vorzugeben, starten Sie
   setup_venv.bat in der Eingabeaufforderung mit dem Pfad zur python.exe,
   zum Beispiel:

   setup_venv.bat "C:\Program Files\Python312\python.exe"

   Existiert .venv bereits, werden die Pakete darin aktualisiert. Für eine
   komplette Neuinstallation löschen Sie zuerst den Ordner .venv.

   Variante B - manuell:
   Öffnen Sie die Eingabeaufforderung (cmd.exe) und führen Sie aus:

   cd /d "%USERPROFILE%\Local_Space"
   py -3.11 -m venv .venv
   .venv\Scripts\python.exe -m pip install --upgrade pip
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   .venv\Scripts\python.exe -m pip check

   Ersetzen Sie py -3.11 bei Bedarf durch eine andere installierte Version
   ab 3.10 (z. B. py -3.10 oder py -3.12). „py --list“ zeigt alle
   installierten Versionen an.
4. Starten Sie das Programm per Doppelklick auf start_local_space.bat oder
   in der Eingabeaufforderung mit:

   .venv\Scripts\python.exe main.py

   Meldet start_local_space.bat, dass .venv fehlt, wiederholen Sie Schritt 3.

Falls pip mit „CERTIFICATE_VERIFY_FAILED“ abbricht: Einige
Antivirenprogramme und Firmennetze prüfen HTTPS-Verbindungen mit einem
eigenen Stammzertifikat, dem Windows vertraut, pip jedoch nicht. Pausieren
Sie den HTTPS-Scan während der Installation vorübergehend oder geben Sie
pip ein Zertifikatsbündel mit diesem Stammzertifikat an (Option --cert oder
pip.ini in .venv). Schalten Sie die Zertifikatsprüfung nicht pauschal ab.


INSTALLATION UNTER LINUX
Verwenden Sie eine grafische Desktop-Sitzung mit OpenGL-2.1+-Unterstützung.
Installieren Sie 64-Bit-Python 3.10 oder neuer inklusive venv-Unterstützung
über die Paketverwaltung Ihrer Distribution (unter Debian/Ubuntu z. B.
python3 und python3-venv bzw. python3.11 und python3.11-venv). Öffnen Sie
anschließend ein Terminal:

   mkdir -p "$HOME/Local_Space"
   cd "$HOME/Local_Space"
   python3 --version
   python3 -m venv .venv

Falls „python3 --version“ älter als 3.10 ist, verwenden Sie stattdessen die
installierte 3.10+-Version (z. B. python3.11). Kopieren oder entpacken Sie
alle Paketdateien in "$HOME/Local_Space" neben .venv und führen Sie aus:

   ./.venv/bin/python -m pip install --upgrade pip
   ./.venv/bin/python -m pip install -r requirements.txt
   ./.venv/bin/python -m pip check
   ./.venv/bin/python main.py

Für spätere Starts wechseln Sie in den Programmordner und führen nur den
letzten Befehl aus. setup_venv.bat, start_local_space.bat und hidapi.dll
sind Windows-Dateien und werden unter Linux nicht verwendet.

Qt und OpenGL benötigen Grafikbibliotheken des Betriebssystems. Falls der
Start mit einer Meldung zum „xcb“-Plattform-Plugin oder fehlenden
GL-Bibliotheken scheitert, installieren Sie die genannte Bibliothek; unter
Debian/Ubuntu meist:
   sudo apt install libxcb-cursor0 libgl1 libegl1
Qt-Anforderungen unter Linux: https://doc.qt.io/qt-6/linux-requirements.html


INSTALLATION UNTER MACOS
Installieren Sie 64-Bit-Python 3.10 oder neuer, z. B. mit dem offiziellen
Installer von https://www.python.org/downloads/macos/ (unterstützt Apple
Silicon und Intel). Öffnen Sie die Terminal-App:

   mkdir -p "$HOME/Local_Space"
   cd "$HOME/Local_Space"
   python3 --version
   python3 -m venv .venv

Verwenden Sie bei Bedarf die konkret installierte Version ab 3.10 anstelle
von python3. Kopieren oder entpacken Sie alle Paketdateien in
"$HOME/Local_Space" neben .venv (der Finder blendet Ordner mit führendem
Punkt wie .venv standardmäßig aus; das ist normal). Fahren Sie im Terminal
fort:

   ./.venv/bin/python -m pip install --upgrade pip
   ./.venv/bin/python -m pip install -r requirements.txt
   ./.venv/bin/python -m pip check
   ./.venv/bin/python main.py

Für spätere Starts wechseln Sie in den Programmordner und führen nur den
letzten Befehl aus. setup_venv.bat, start_local_space.bat und hidapi.dll
sind Windows-Dateien und werden unter macOS nicht verwendet. Eine auf einem
anderen Rechner oder Betriebssystem erstellte .venv-Umgebung kann nicht
übernommen werden; legen Sie sie immer direkt auf dem Zielrechner an.


SCHNELLSTART
1. Starten Sie das Programm. Beim Start ist der Fokus auf die Sonne im
   Ursprung der 200-Lj-Umgebung gesetzt (Epoche 2026).
2. Die Sprache lässt sich jederzeit über das Menü „Sprache / Language“ oder
   im Tab „Ansicht“ zwischen Deutsch und English (US) umschalten.
3. Ziehen Sie mit gedrückter linker Maustaste, um die Ansicht zu drehen bzw.
   zu lenken; drehen Sie das Mausrad zum Zoomen/Vorwärtsfliegen; ziehen Sie
   mit der rechten Maustaste (oder dem Mausrad) zum Verschieben in der
   Ansichtsebene. (Schieberegler in der GUI reagieren bewusst nicht auf das
   Mausrad, damit beim Scrollen des Panels nichts versehentlich verstellt
   wird.)
4. Klicken Sie einen beliebigen Stern in der 3D-Ansicht oder in der
   Sternliste an, um alle astrophysikalischen Daten, Begegnungsfehler,
   Endstadien-Hinweise und Exoplaneten anzuzeigen und den Fokus sanft auf
   diesen Stern zu übertragen. Doppelklick (oder „Zu Stern fliegen“) fliegt
   direkt zum Stern.
5. Öffnen Sie den Tab „Zeit“ (oder drücken Sie die Leertaste) für die
   6D-Zeitevolution oder den Tab „Analyse“ für Sternbegegnungen,
   Sternströme, Doppelsterne und interaktive 2D-Diagramme.


STEUERUNG UND NAVIGATION
Das Programm bietet zwei Navigationsmodi (Umschaltung per Taste F, über das
Menü „Steuerung“ oder in den Tabs „Ansicht“ / „3D-Maus“):
- Orbit-Modus (Standard beim ersten Programmstart): Kreisen um den aktuell
  gewählten Fokus-Stern (Startfokus: Sonne).
- Freier Flug (6DOF): Freier Raumflug durch das 3D-Sternfeld.

Maussteuerung:
- Linke Maustaste ziehen: Ansicht um den Fokus drehen (Orbit) bzw.
  Blickrichtung lenken (Freier Flug).
- Mausrad drehen: Hinein-/Hinauszoomen (Orbit) bzw. vorwärts/rückwärts
  fliegen (Freier Flug). Die Maus-Zoomstärke ist von 20 % bis 350 % in den
  Tabs „Ansicht“ und „3D-Maus“ einstellbar. Auf GUI-Slidern ist das Mausrad
  anwendungsweit deaktiviert.
- Rechte Maustaste oder Mausrad drücken + ziehen (oder Umschalt + Links):
  Ansicht in der Ansichtsebene seitlich/vertikal verschieben (Strafe/Pan).
- Linksklick auf einen Stern: Stern auswählen, Stern-Informationen &
  Exoplaneten anzeigen und Bewegungsfokus auf den Stern übertragen. Ein
  Klick auf die Sonne (oder „Ansicht > Fokus auf Sonne setzen“) setzt den
  Fokus zurück.
- Doppelklick auf einen Stern: Sanfter Anflug direkt zum Stern.

Tastaturflug & Tastenkürzel:
- W / A / S / D und Q / E: Sanfte 3D-Flugtriebwerke (Umschalt = Turbo).
- Leertaste: Zeitevolution starten / pausieren.
- F: Zwischen Freiem Flug (6DOF) und Orbit-Modus umschalten.
- R: Kamera auf aktuellen Fokus-Stern zurücksetzen.
- 5 / 4 / 1 / 3 / 2: Kamera-Übersichten für 200 Lj / 150 Lj / 100 Lj /
  50 Lj / 25 Lj (Taste 5 / 200-Lj-Übersicht hebt den Anzeigeradius bei
  Bedarf automatisch auf 200 Lj an).
- T / V: Galaktischer Nordpol (Draufsicht) / Galaktische Ebene (Seite).
- Strg+R: MP4-Videoaufzeichnung starten / stoppen.
- Strg+P: Screenshot des Programmfensters (PNG) speichern.
- Strg+S / Strg+O: Zustand speichern / laden (JSON).
- F11 / Esc: Randlosen Vollbildmodus umschalten (außerhalb des Vollbilds
  hebt Esc Auswahl und Analyse-Hervorhebungen auf).
- F1: Hilfe & Steuerung anzeigen.

3Dconnexion SpaceMouse (6DOF, Windows):
- Wird über die mitgelieferte hidapi.dll direkt angesprochen (kein
  Zusatz-SDK erforderlich).
- Standardverhalten bei „Kabel zum Benutzer“ und Zoom-Achse „Vertikal“:
  Im Modus „Orbit“ (Standard beim ersten Programmstart):
  * Steuerknopf nach unten drücken / nach oben ziehen: Heraus- /
    Hineinzoomen.
  * Im / gegen den Uhrzeigersinn drehen: Vordergrund um den Fokus nach
    links / rechts drehen.
  * Vom Nutzer weg / zum Nutzer hin neigen: Vordergrund um den Fokus nach
    oben / unten neigen.
  * Nach links / rechts neigen: Gegen / im Uhrzeigersinn um die Achse
    durch Fokuspunkt und Monitor rollen.
  * Nach links/rechts bzw. weg/hin schieben: Ansicht in der Ansichtsebene
    verschieben.
  Im Modus „Freier Flug“ (6DOF):
  * Steuerknopf nach unten drücken / nach oben ziehen: Aus der Anzeige
    herauszoomen / in die Anzeige hineinzoomen.
  * Im / gegen den Uhrzeigersinn drehen: Gesichtsfeld dreht nach rechts /
    links.
  * Vom Nutzer weg / zum Nutzer hin neigen: Gesichtsfeld dreht nach
    unten / oben.
  * Nach links / rechts neigen: Ansicht dreht senkrecht zum Monitor gegen /
    im Uhrzeigersinn.
  * Nach rechts / links schieben: Gesichtsfeld wird nach rechts / links
    verschoben.
  * Vom Nutzer weg / zum Nutzer hin schieben: Gesichtsfeld wird nach oben /
    unten verschoben.
  (Wird im Tab „3D-Maus“ die Zoom-Achse auf „Tiefe“ umgestellt, tauschen
  Vor-/Zurückschieben und Hoch-/Runterziehen die Funktion.)
- Die Option „Horizont fixieren (kein Rollen)“ ist beim Start standardmäßig
  deaktiviert, sodass freies 6DOF-Rollen sofort nutzbar ist; bei Bedarf
  lässt sie sich im Tab „3D-Maus“ aktivieren.
- Hardware-Tasten der 3D-Maus: Taste 1 setzt die Kamera auf den Fokus
  zurück; Taste 2 schaltet zwischen Freiem Flug und Orbit-Modus um.


BENUTZEROBERFLÄCHE UND DIE 6 REGISTERKARTEN
Das Hauptfenster umfasst die obere Menüleiste (auch im randlosen
Vollbildmodus voll bedienbar), ein anpassbares linkes Steuerpanel mit
permanentem MP4-Aufnahme-Button, dynamischer Katalog-Kopfzeile und 6
Registerkarten, den 3D-OpenGL-Anzeigebereich mit HUD & dynamischer Legende
sowie die Statusleiste (Epoche, Fokus & Kameradistanz, sichtbare Sterne,
FPS, 3D-Maus-Status).

1. Tab „Sterne“:
   - Live-Suche nach Namen (DE/EN), Bayer/Flamsteed, HIP, HD, GJ, Gaia-DR3-
     IDs, Spektraltypen sowie Klassenkürzeln („RG“, „WD“, „NS“ oder Aliase
     wie „WD 0810-353“ oder „WDJ181058.67+311940.94“).
   - 6 Sortierkriterien: Entfernung, Helligkeit, Name (A-Z), Anzahl
     Exoplaneten, Sternradius und Raumgeschwindigkeit.
   - Filter „Nur Sterne mit Exoplaneten“ (wirkt auf Liste und 3D-Ansicht).
   - Button „Zu Stern fliegen“ fliegt direkt zum gewählten Stern; „Katalog
     erweitern“ öffnet den Gaia-DR3-/SIMBAD-/Import-Dialog.
   - Infokarte „Stern-Informationen“ mit Katalog-IDs, Spektraltyp &
     Objektklasse, Effektivtemperatur, aktueller & J2000-Entfernung,
     scheinbarer/absoluter Helligkeit, Radius/Masse/Leuchtkraft,
     galaktischen Koordinaten (X, Y, Z), Raumgeschwindigkeit (U, V, W),
     Eigenbewegung & Radialgeschwindigkeit (inkl. Gaia-DR3-RV-Fehler),
     nächster Annäherung an die Sonne samt Monte-Carlo-Unsicherheit
     (± 1 Sigma, Median & 90-%-Intervall; ohne RV oder Eigenbewegung
     „nicht bestimmbar“), RUWE und Hinweisen zu fraglichen RV, Endstadien-Infobox (bei NS/SL-Kandidaten),
     Datenquelle, Hinweisen und bestätigten Exoplaneten.

2. Tab „Exoplaneten“:
   - Listet alle mit geladenen Sternen verknüpften bestätigten Exoplaneten
     (1.157 Planeten um 758 Sterne bis 200 Lj) mit Suche nach Planet,
     Stern, Entdeckungsmethode oder Observatorium.
   - Filter „Nur potenziell habitable Zone (temperiert)“.
   - Klick auf einen Planeten fokussiert den Wirtsstern und zeigt alle
     Bahn- und Planetenparameter; im Nahbereich erscheinen animierte
     schematische Orbits (habitable Zone grün hervorgehoben).
   - „NASA Exoplanet Archive aktualisieren...“ lädt die neuesten bestätigten
     Exoplaneten live herunter, sichert zuvor die alte exoplanets_local.json
     als exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json (UTC) und
     protokolliert den Abruf in cache/exoplanet_download_log.json.

3. Tab „Zeit“:
   - Simulations-Epoche (-5.000.000 bis +5.000.000 J.), Sprung auf Heute
     (2026) / J2000.0 und Presets für bekannte Sternbegegnungen (Barnards
     Pfeilstern, Alpha Centauri, Ross 248, Gliese 445, Sirius, Scholz'
     Stern bei -78 kyr, Gliese 710 bei +1,296 Mio. J.).
   - Zeitevolution & Geschwindigkeit, Dynamikmodell (Linear oder
     Galaktisches Potenzial), 3D-Bewegungsspuren, Geschwindigkeitsvektoren
     sowie Zeitraum-/Loop-Animation.

4. Tab „Ansicht“:
   - Sprache & Navigation (Deutsch/English, Freier Flug/Orbit, Flug- und
     Maus-Zoomgeschwindigkeit).
   - Sterndarstellung & Filter:
     * Farbmodus: Spektraltyp/Temperatur, 3D-Raumgeschwindigkeit,
       Galaktische Population (Dünne/Dicke Scheibe/Halo), Vertikale
       Geschwindigkeit W oder Aktiver Sternstrom (mit passender Legende).
     * Größen-Maßstab: Physikalischer Radius (R / R_sonne) oder
       Leuchtkraft / Absolute Helligkeit (M).
     * Schieberegler für Sterngröße, Korona, Anzeigeradius (10 bis 200+ Lj)
       und scheinbare Grenzgröße (4,0 bis 20,0 mag).
   - Spektralklassen-Filter für alle 13 Klassen (O bis Y, RG, D, NS).
   - Endstadien-Kandidaten (Masse & Binärsysteme): Hervorheben oder Allein-
     darstellen von Neutronenstern- (8-20 M_sonne / Binär) und Schwarze-
     Loch-Vorläufern (>= 20 M_sonne / Binär) inkl. schaltbarer
     Binärsystem-Einbeziehung (Massentransfer / AIC / DWD-Verschmelzung),
     Doppelring-3D-Markierungen und klickbaren Direktlinks.
   - Einblendungen & Orientierung (Galaktisches Gitter mit Kreis-/Winkel-
     abstand, Transparenz & Flächenfarbe, Entfernungskugeln 50/100/150/200+
     Lj, Höhenlinien, Beschriftungen, Symbole, Exoplaneten-Ringe/-Orbits,
     Hintergrundhimmel, HUD, Legende, Darstellungseinstellungen) und
     Kamera-Ansichten (200 / 150 / 100 / 50 / 25 Lj, Nordpol, Ebene).

5. Tab „3D-Maus“:
   - Verbindungsstatus, Modus, Zoom-Achse, Kabelrichtung, Empfindlichkeiten,
     Totzone, dominante Achse, Horizont-Sperre (standardmäßig aus),
     Achsen-Invertierungen, Live-6DOF-Telemetrie und Maus-Zoomstärke.

6. Tab „Analyse“ (4 Unter-Tabs):
   - Unter-Tab 1 — Begegnungen: Stern-zu-Stern-Passagensuche für einen
     Zielstern oder paarweise über beliebige Abstandsschalen und
     Zeitfenster. Trennt echte hyperbolische Vorbeiflüge von weiten
     Doppelsternen und kennzeichnet fragliche RV (bekannte Artefakte
     WD 0810-353 und GJ 1087, Weiße Zwerge, Fehler > 10 km/s,
     Geschwindigkeit > 160 km/s). Alle Paare werden ausgewertet. Ausgabe:
     Minimalabstand und Zeitpunkt mit Monte-Carlo-Unsicherheiten
     (± 1 Sigma, Median und 90-%-Intervall im Tooltip & 3D-Badge);
     Doppelklick springt direkt zum Begegnungszeitpunkt und zeichnet beide
     3D-Bahnen ein.
   - Unter-Tab 2 — Sternströme: Untersuchung von 9 vordefinierten
     Bewegungsgruppen & Strömen sowie automatisches 3D-(U, V, W)-DBSCAN-
     Clustering, Spektralklassen-Anreicherung gegenüber dem Feld und
     synchronisierte 3D-Hervorhebung mit Spuren & Vektoren.
   - Unter-Tab 3 — Doppelsterne: Suche nach gemeinsam bewegten weiten Doppel-
     und Mehrfachsystemen mit projizierten Abständen (AE / Lj),
     tangentialen Relativgeschwindigkeiten, Kepler-Umlaufzeit-Schätzung
     und 3D-Verbindungslinien. „Nur mit Bindung verträgliche Paare“ ist
     eine notwendige Bedingung, kein Beweis. Vorgabewerte (bis 200 Lj):
     6.054 Paare; die Tabelle listet alle gefundenen Paare.
   - Unter-Tab 4 — Diagramme (+ „Großes Fenster“):
     * Interaktive 2D-Vorschau und größenveränderbares „Großes Fenster“ mit
       Ansichtsbuttons „HRD + UV + Toomre“, „HRD / CMD“, „(U, V)-Ebene“,
       „Toomre“, „AVR + Z“, „AVR“ und „Z-Profil“.
     * Auswahlliste „HRD-Darstellung“ mit drei Varianten:
       - Beobachtet, M_G über BP-RP (Vorgabe): Gaia-Messwerte ohne Modell.
         59.854 Sterne. Es fehlen Sterne ohne Gaia-Farbe (z. B. Sirius)
         und solche mit zu schwachem (Signal/Rauschen BP < 20, RP < 30)
         oder durch Nachbarsterne verfälschtem BP/RP-Fluss.
       - Beobachtet, M_G über G-RP: 65.164 Sterne; reicht zu den
         lichtschwächsten roten und braunen Zwergen.
       - Abgeleitet, Leuchtkraft über T_eff: 63.237 Sterne. T_eff aus der
         Gaia-Farbe (Zwerge, Riesen und Weiße Zwerge mit je einer
         Beziehung) oder Literatur/B-V. Zwerge später als etwa M8
         (M_G > 15,2) fehlen fast ganz, weil die Gaia-Farben dort keine
         Temperatur liefern; ihre Infokarte zeigt einen Schätzwert.
     * Die Achsen passen sich automatisch den geladenen Sternen an.
     * Klick fokussiert den Stern in 3D; Ziehen eines Rahmens hebt alle
       eingeschlossenen Sterne in 3D hervor; „Screenshot (PNG)“ speichert
       den reinen Diagrammbereich als PNG.


GAIA-DR3-QUALITÄTSBEREINIGUNG UND ASTROPHYSIKALISCHE HINWEISE
- Gaia-DR3-Astrometrie-Qualitätsfilter: In extrem sternreichen Feldern
  knapp ober- und unterhalb der galaktischen Ebene Richtung Galaktisches
  Zentrum (u. a. Baadesches Fenster) weisen Gaia-DR3-Rohdaten bei sehr
  lichtschwachen Bulge-Hintergrundsternen (G ~ 18-21 mag) mitunter
  künstlich große Scheinparallaxen (16-60 mas bei 1,0-3,5 mas Fehler) auf,
  die diese Sterne fälschlich als M-Zwerge und „Weiße Zwerge“ in den
  200-Lj-Nahbereich projizieren. Der mitgelieferte Katalog wählt deshalb
  nach Mitgliedschaft im GCNS (Smart et al. 2021) aus; Quellen außerhalb
  des GCNS mit gemessener RV bleiben erhalten. Für Live-Abrufe gilt
  passes_gaia_astrometry_quality() (RUWE, parallax_error und SNR nach
  Helligkeit und RV-Verfügbarkeit). Dieser Ersatzfilter ist bei G >= 17,5
  streng und verliert echte Objekte (GCNS-Test: 17 % bei G = 19, 92 % bei
  G = 20-21). Details siehe DETAILS_LOCAL_SPACE_3D.pdf.
- Wechselwirkende Binär-Vorläufer: Im 200-Lj-Umkreis überschreitet kein
  Einzelstern die 8-M_sonne-Kernkollapsgrenze (massereichster Einzelstern:
  Achernar mit 6,7 M_sonne), wohl aber drei enge wechselwirkende
  Binärsysteme als Neutronenstern-Kandidaten: Achernar (6,7 + 2,0 M_sonne,
  Periastron ~2,0 AE, Massentransfer/Verschmelzung), IK Pegasi (1,65
  M_sonne A8m + 1,15 M_sonne massereicher WD, AIC vs. Typ-Ia-SN) und
  WDJ181058.67+311940.94 (0,834 + 0,721 = 1,555 M_sonne Über-Chandrasekhar-
  DWD, Typ-Ia-SN vs. alternativer Merger-Induced Collapse). Alle drei
  stammen aus einer kuratierten Literaturliste.
- WD 0810-353 (Gaia DR3 5544743925212648320): Die Gaia-DR3-RV (-373,7
  km/s) ist ein magnetisches Zeeman-Artefakt (Landstreet, Villaver &
  Bagnulo 2023, ApJ 952, 129); es findet kein enger Vorbeiflug statt.
- Vorhersage-Zeithorizonte: Eine quantitative Fehler- und Zeithorizont-
  Analyse (hohe Genauigkeit, verlässlicher Bereich, Übergangsbereich)
  enthält DETAILS_LOCAL_SPACE_3D.pdf.


KATALOGERWEITERUNG, BACKUPS UND DOWNLOAD-PROTOKOLLE
Über „Sterne & Daten > Sternkatalog erweitern...“ (oder im Tab „Sterne“):
- Live-Erweiterung von ESA Gaia DR3 TAP (bis 1.000 Lj, automatisches
  Mirror-Failover über NOIRLab, ESA und CDS VizieR, mit Qualitätsfilter
  auf dem Server). Nächste Sterne zuerst; Vorgabe 100.000, höchstens
  300.000 Sterne. Wird die Grenze erreicht, nennt eine Warnung die
  Entfernung, bis zu der das Ergebnis vollständig ist.
- Einzelstern-Nachladen über SIMBAD / Gaia DR3 (z. B. Canopus, Betelgeuse,
  Rigel, PSR J0437-4715, HD 189733).
- Lokaler Import von CSV-, CSV.GZ-, JSON- oder JSON.GZ-Sternkatalogen.
- Jederzeitiges Zurücksetzen auf den bereinigten 200-Lj-Standard über
  „Gaia-Cache zurücksetzen (Standard 200 Lj)“.
- Protokollierung & Sicherungen:
  * Jeder Gaia-DR3-/SIMBAD-Download wird mit UTC-Datum, UTC-Uhrzeit,
    Abfrageparametern und Sternzahlen in cache/gaia_download_log.json
    protokolliert.
  * Jedes NASA-Exoplaneten-Update sichert die bisherige
    exoplanets_local.json zuvor als
    exoplanets_local_replaced_on_yyyy-mm-dd_hh-mm-ss.json (UTC) und
    protokolliert den Abruf in cache/exoplanet_download_log.json.


MP4-VIDEOAUFZEICHNUNG UND SCREENSHOTS
- MP4-Videoaufzeichnung (Button oben links oder Datei > MP4-
  Videoaufzeichnung starten, Strg+R): Gesamte GUI in nativer Auflösung per
  asynchronem OpenGL-PBO und ffmpeg/H.264 (Echtzeit 1:1 oder Flüssig 25
  FPS; Standardordner: videos\).
- Screenshot (Datei > Screenshot des Programmfensters speichern, Strg+P):
  Speichert das gesamte Programmfenster mit Menü, Bedienleiste, 3D-Ansicht
  und Statuszeile als PNG (Standardordner: screenshots\).
- Diagramm-Screenshot („Screenshot (PNG)“ im Großen Diagramm-Fenster):
  Speichert den reinen 2D-Diagrammbereich als PNG (Standardordner:
  screenshots\).


EINSTELLUNGEN UND GESPEICHERTE DATEIEN
Alle Benutzereinstellungen werden beim Beenden automatisch gespeichert in:
   <Programmordner>/cache/session_state.json
Komplette Simulationszustände lassen sich über „Datei > Zustand speichern /
laden“ als JSON exportieren/einlesen, eigene Darstellungsprofile in den
Darstellungseinstellungen.


LIZENZEN, DATENQUELLEN, ZITATION UND KONTAKT
- Programmcode (einschließlich local_space/icons/, tests/ und
  tools/clean_catalog.py), Windows-Batchdateien, README-Dateien,
  DETAILS_LOCAL_SPACE_3D.pdf, DETAILS_LOCAL_SPACE_3D_EN.pdf,
  requirements.txt und CITATION.cff: Apache License 2.0 (siehe LICENSE und
  NOTICE).
- Mitgelieferte hidapi.dll (libusb/hidapi v0.15.0): weitergegeben unter
  BSD-3-Clause (siehe THIRD_PARTY_NOTICES.txt).
- Mitgelieferte astronomische Kataloge in data/: abgeleitet aus ESA Gaia
  DR3 / GCNS, Hipparcos-2, HYG Database v4.0 (CC BY-SA 4.0) und NASA
  Exoplanet Archive (vollständige Angaben in NOTICE und
  THIRD_PARTY_NOTICES.txt).
- Referenzdaten in tools/reference/: Auszüge aus ESA Gaia DR3 / GCNS,
  Hipparcos-2 und SIMBAD. Das Protokoll tools/catalog_cleanup_log.csv
  dokumentiert die Änderungen am Sternkatalog in data/; es gelten dieselben
  Quellenangaben und Bedingungen (siehe NOTICE und THIRD_PARTY_NOTICES.txt).
- Python-Drittpakete behalten ihre eigenen Lizenzen (siehe
  THIRD_PARTY_NOTICES.txt).
- Für Zitationen bitte CITATION.cff verwenden (v1.2.0).
- Kontakt: Michael Hunnekuhl, michael_hunnekuhl@web.de
