LOKALE STELLARE UMGEBUNG 3D-SIMULATION (LOCAL SPACE 3D)
=======================================================
Build 2026_11_29 (v1.0.0) | Windows / Linux / macOS (Desktop und Laptop)
CPython 3.10 oder neuer, 64-Bit
Englische README: README_EN.txt

Autor: Michael Hunnekuhl
Kontakt: michael_hunnekuhl@web.de
Datum: 29. November 2026
Copyright (c) 2026 Michael Hunnekuhl


ZWECK
Die Lokale Stellare Umgebung 3D-Simulation (Local Space 3D Simulation) ist
eine interaktive, hardwarebeschleunigte 3D-Flugsimulation der lokalen
stellaren Nachbarschaft unseres Sonnensystems. Der mitgelieferte Datensatz
umfasst einen Radius von 150 Lichtjahren um die Sonne auf Grundlage echter
astronomischer Kataloge (ESA Gaia DR3, Hipparcos / HYG v4.0, kuratierte
Nachbarsterne sowie NASA Exoplanet Archive) und lässt sich direkt aus dem
Programm heraus über ESA Gaia DR3 TAP, Einzelstern-Suche oder lokale
CSV-/JSON-Importe beliebig erweitern.

Wichtigste Funktionen im Überblick:
- 39.765 reale Sterne bis 150 Lichtjahre Entfernung (inkl. Sonne; davon
  23.054 mit gemessener 3D-Radialgeschwindigkeit, 134 Rote Riesen und
  6.306 Weiße Zwerge).
- 931 bestätigte Exoplaneten direkt verknüpft mit 589 Wirtssternen im
  150-Lj-Bereich (insgesamt 1.380 Exoplaneten bis 250 Lj im Paket).
- Physikalisch fundierte Spektralfarben, wählbarer Größen-Maßstab
  (physikalischer Radius oder Leuchtkraft) sowie eigene 3D-/2D-
  Klassifizierungssymbole für Rote Riesen (RG), Weiße Zwerge (D) und
  Neutronensterne (NS).
- Präzise 6D-Zeitevolution wahlweise mit linearer 3D-Raumbewegung oder im
  Galaktischen Potenzial der Milchstraße (Epizykel + vertikale
  Scheibenoszillation), mit 3D-Bewegungsspuren, Geschwindigkeitsvektoren
  und Presets für berühmte nahe Sternbegegnungen.
- Intuitive 3D-Steuerung mit Standardmaus und Tastatur (Freier Flug oder
  Orbit-Modus) sowie alternativ mit einer 3Dconnexion SpaceMouse (6DOF
  unter Windows).
- Einstellbares Galaktisches Referenzgitter (Kreisabstand, Winkelabstand,
  durchscheinende Kreisfläche mit einstellbarer Transparenz und Farbe).
- MP4-Videoaufzeichnung der gesamten GUI in nativer Auflösung sowie
  PNG-Screenshots.
- Zweisprachige Benutzeroberfläche (Deutsch & Englisch), im laufenden
  Betrieb umschaltbar.


DATEIEN DES PROGRAMMPAKETS
main.py                           Programmstart
setup_venv.bat                    Windows-Installationsdatei (erstellt .venv)
start_local_space.bat             Windows-Startdatei
requirements.txt                  Liste der benötigten Python-Pakete
hidapi.dll                        HIDAPI 0.15.0 (Windows 64-Bit) für die
                                  3Dconnexion SpaceMouse (BSD-3-Clause)
local_space\                      Programmpaket (Astrometrie, Katalog,
                                  Kamera, Datenabruf, OpenGL-Ansicht, GUI,
                                  Dialoge, Video-Recorder, 3D-Maus, Stile,
                                  Sprachen, Darstellungseinstellungen)
data\local_stars_150ly.json.gz    mitgelieferter 150-Lj-Sternkatalog
data\exoplanets_local.json.gz     mitgelieferte Exoplaneten (<= 250 Lj)
README_GER.txt                    diese Datei (Deutsch)
README_EN.txt                     englische README
CITATION.cff                      Zitations-Metadaten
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
  Pakete). Nach der Installation arbeitet das Programm mit dem 150-Lj-
  Katalog vollständig offline. Internet wird nur für optionale Live-
  Erweiterungen (Gaia DR3, SIMBAD, NASA Exoplanet Archive) benötigt.
- Python-Pakete (siehe requirements.txt): PySide6, PyOpenGL, NumPy, Pillow
  und imageio-ffmpeg. pip installiert benötigte Unterpakete automatisch.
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
   Ursprung der 150-Lj-Umgebung gesetzt (Epoche 2026).
2. Die Sprache lässt sich jederzeit über das Menü „Sprache / Language“ oder
   im Tab „Ansicht“ zwischen Deutsch und English (US) umschalten.
3. Ziehen Sie mit gedrückter linker Maustaste, um die Ansicht zu drehen bzw.
   zu lenken; drehen Sie das Mausrad zum Zoomen/Vorwärtsfliegen; ziehen Sie
   mit der rechten Maustaste (oder dem Mausrad) zum Verschieben in der
   Ansichtsebene.
4. Klicken Sie einen beliebigen Stern in der 3D-Ansicht oder in der
   Sternliste an, um alle astrophysikalischen Daten und Exoplaneten
   anzuzeigen und den Bewegungsfokus sanft auf diesen Stern zu übertragen.
   Ein Doppelklick (oder der Button „Zu Stern fliegen“) fliegt direkt zum
   Stern.
5. Öffnen Sie den Tab „Zeit“ (oder drücken Sie die Leertaste), um die
   6D-Bewegung der Sterne in Zukunft oder Vergangenheit abzuspielen oder
   eine nahe Sternbegegnung (z. B. Alpha Centauri oder Gliese 710) direkt
   anzuwählen.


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
  Tabs „Ansicht“ und „3D-Maus“ einstellbar.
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
- 4 / 1 / 3 / 2: Kamera-Übersichten für 150 Lj / 100 Lj / 50 Lj / 25 Lj.
- T / E: Galaktischer Nordpol (Draufsicht) / Galaktische Ebene (Seite).
- Strg+R: MP4-Videoaufzeichnung starten / stoppen.
- Strg+P: 3D-Screenshot (PNG) speichern.
- Strg+S / Strg+O: Zustand speichern / laden (JSON).
- F11 / Esc: Randlosen Vollbildmodus umschalten (außerhalb des Vollbilds
  hebt Esc die Sternauswahl auf).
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


BENUTZEROBERFLÄCHE UND DIE 5 REGISTERKARTEN
Das Hauptfenster umfasst die obere Menüleiste (auch im randlosen
Vollbildmodus voll bedienbar), ein anpassbares linkes Steuerpanel mit
permanentem MP4-Aufnahme-Button und 5 Registerkarten, den 3D-OpenGL-
Anzeigebereich mit HUD & Spektralklassen-Legende sowie die Statusleiste
(Epoche, Fokus & Kameradistanz, sichtbare Sterne, FPS, 3D-Maus-Status).

1. Tab „Sterne“:
   - Live-Suche nach Namen (DE/EN), Bayer/Flamsteed, HIP, HD, GJ, Gaia-DR3-
     IDs, Spektraltypen sowie Klassenkürzeln („RG“ für Rote Riesen, „WD“
     für Weiße Zwerge, „NS“ für Neutronensterne oder Aliase wie
     „WD 0810-353“).
   - 6 Sortierkriterien: Entfernung, Helligkeit, Name (A-Z), Anzahl
     Exoplaneten, Sternradius und Raumgeschwindigkeit.
   - Filter „Nur Sterne mit Exoplaneten“ (wirkt auf Liste und 3D-Ansicht).
   - Button „Zu Stern fliegen“ (Raketensymbol) fliegt direkt zum gewählten
     Stern; „Katalog erweitern“ öffnet den Gaia-DR3-/SIMBAD-/Import-Dialog.
   - Infokarte „Stern-Informationen“ mit Katalog-IDs, Spektraltyp &
     Objektklasse, Effektivtemperatur, aktueller Entfernung zur gewählten
     Epoche sowie J2000-Entfernung, scheinbarer/absoluter Helligkeit,
     Radius/Masse/Leuchtkraft, galaktischen Koordinaten (X, Y, Z) in Lj,
     Raumgeschwindigkeit (U, V, W) in km/s, Eigenbewegung &
     Radialgeschwindigkeit, nächster linearer Annäherung an die Sonne,
     Datenquelle, Hinweisen und bestätigten Exoplaneten.

2. Tab „Exoplaneten“:
   - Listet alle mit geladenen Sternen verknüpften bestätigten Exoplaneten
     (931 Planeten um 589 Sterne bis 150 Lj) mit Suche nach Planet, Stern,
     Entdeckungsmethode oder Observatorium.
   - Filter „Nur potenziell habitable Zone (temperiert)“ hebt temperierte
     Kandidaten mit Sternsymbol hervor.
   - Klick auf einen Planeten fokussiert den Wirtsstern und zeigt
     Umlaufzeit, Große Halbachse (AE), Exzentrizität, Radius (Erd- und
     Jupiterradien), Masse, Gleichgewichtstemperatur und Entdeckungsdaten.
   - Im Nahbereich um Exoplaneten-Sterne werden animierte schematische
     Orbits eingeblendet (logarithmisch aus den gemessenen Großen
     Halbachsen abgeleitet, Umlaufgeschwindigkeit relativ zur gemessenen
     Umlaufzeit; potenziell habitable Bahnen sind grün hervorgehoben).
   - „NASA Exoplanet Archive aktualisieren...“ lädt die neuesten bestätigten
     Exoplaneten live vom NASA-Archiv herunter.

3. Tab „Zeit“:
   - Simulations-Epoche: Beliebiges Jahr zwischen -5.000.000 und +5.000.000,
     Direktsprung auf Heute (2026) oder J2000.0 sowie Presets für bekannte
     Sternbegegnungen (Barnards Pfeilstern, Alpha Centauri, Ross 248,
     Gliese 445, Sirius, Scholz' Stern vor -70.000 J., Gliese 710 in
     +1,29 Mio. J.).
   - Zeitevolution & Geschwindigkeit: Vorwärts, Rückwärts, Pause,
     Einzelschritte sowie wählbare Zeiteinheit (Jahre/s bis 100.000 J./s)
     und Geschwindigkeitsfaktor.
   - Dynamikmodell: Wahlweise „Linear (Exakte 3D-Raumbewegung)“ oder
     „Galaktisches Potenzial (Epizykel + Z-Oszillation)“.
   - 3D-Bewegungsspuren & Vektoren: Ein-/Ausblenden von 3D-Spuren (Umfang:
     nur ausgewählter Stern, ~80 bekannte & helle Nachbarn oder bis zu 120
     Exoplaneten-Sterne; Zeitspanne ± kyr einstellbar) und
     3D-Geschwindigkeitsvektoren (für bis zu 350 der hellsten sichtbaren
     Sterne mit gemessener 3D-Radialgeschwindigkeit).
   - Zeitraum & Loop-Animation: Start-/Endjahr festlegen, Endlos-Loop
     aktivieren und per Timeline-Regler direkt durch den Zeitraum fahren.

4. Tab „Ansicht“:
   - Sprache & Navigation: Deutsch/English, Freier Flug/Orbit-Modus,
     Fluggeschwindigkeit und Maus-Zoomstärke (20-350 %).
   - Sterndarstellung & Filter:
     * Größen-Maßstab: „Physikalischer Radius (R / R_sonne)“ (komprimierte
       Potenz-/Logarithmus-Skala aus Katalog-/Stefan-Boltzmann-Radien) oder
       „Leuchtkraft / Abs. Helligkeit (M)“.
     * Schieberegler für Sterngröße, Korona/Leuchtkraft, Anzeigeradius
       (10 bis 150+ Lj) und scheinbare Grenzgröße (4,0 bis 20,0 mag).
   - Spektralklassen-Filter: Einzelne Filter-Checkboxen für alle 13 Klassen:
     O, B, A, F, G, K, M, L, T, Y, RG (Rote Riesen), D (Weiße Zwerge) und
     NS (Neutronensterne).
   - Einblendungen & Orientierung: Galaktisches Referenzgitter,
     Entfernungskugeln (50 / 100 / 150+ Lj), Höhenlinien zur Galaktischen
     Ebene (bis zu 450 hellste sichtbare Sterne), Sternbeschriftungen,
     Klassifizierungssymbole (RG / D / NS), Exoplaneten-Ringe, schematische
     Exoplaneten-Orbits im Nahbereich, tiefer Hintergrund-Sternenhimmel
     (3.400 dezente, prozedurale Hintergrundsterne entlang der Milchstraße),
     HUD-Info-Einblendung und Spektralklassen-Legende. Über
     „Darstellungseinstellungen...“ lassen sich alle Farben, Linienstärken
     und JSON-Darstellungsprofile anpassen.
   - Galaktisches Gitter (Abstände & Fläche):
     * Kreisabstand: einstellbar von 5 bis 150 Lj (Default: 25 Lj).
     * Winkelabstand: Auswahl ausschließlich aus ganzzahligen Teilern von
       360° (5° bis 360°; Default: 30°).
     * Flächen-Transparenz: Slider von 0 % bis 100 % in 1-%-Schritten
       (Default: 95 % Transparenz = dezente, 5 % deckende Kreisfläche).
     * Flächenfarbe: frei über Farbwähler einstellbar (Default: Weiß
       #FFFFFF).
   - Kamera-Ansichten: 150-Lj-Übersicht, 100-Lj-Übersicht, 50-Lj-
     Nachbarschaft, 25-Lj-Nahbereich, Galaktischer Nordpol und Galaktische
     Ebene.

5. Tab „3D-Maus“:
   - Verbindungsstatus, Aktivieren-Checkbox und „Neu verbinden“.
   - Modus (Freier Flug / Orbit), Zoom-Achse (Vertikal oder Tiefe),
     Kabelrichtung, Empfindlichkeiten für Rotation, Zoom und Verschieben
     sowie Totzone.
   - Optionen: Dominante Achse, Horizont fixieren (standardmäßig aus) sowie
     Achsen-Invertierungen.
   - Live-6DOF-Telemetrie (TX, TY, TZ, RX, RY, RZ), Maus-Zoomstärke und
     Kurzübersicht zur Maus-/Tastatursteuerung.


STERNKLASSEN UND ASTROPHYSIKALISCHE HINWEISE
- Hauptreihen- & Unterriesenklassen: O, B (blau), A (blau-weiß), F
  (gelb-weiß), G (sonnengelb), K (orange), M (rot).
- RG (Rote Riesen): Entwickelte Riesensterne (Leuchtkraftklassen I-III bzw.
  große kühle Riesen; 134 im 150-Lj-Katalog, u. a. Gacrux, Aldebaran,
  Arktur, Capella, Pollux, Dubhe, Alkaid, Kochab). Darstellung in
  temperaturabhängigen Rottönen mit dezentem warmem Außenring.
- D (Weiße Zwerge, „Degenerate“): Kompakte Sternüberreste (6.306 im
  150-Lj-Katalog, inkl. Sirius B, Prokyon B, 40 Eridani B und Stein 2051 B).
  Gekennzeichnet durch ein eisblaues Rautensymbol in 3D, Beschriftung,
  Legende, Liste und Infokarte.
- L / T / Y (Braune Zwerge): Sehr kühle substellare Objekte / ultrakühle
  Zwergsterne.
- NS (Neutronensterne): Innerhalb von 150 Lj ist kein Neutronenstern
  bekannt; ein eigenes Pulsar-Symbol (violetter Ring mit bipolaren Strahlen)
  ist aber für Katalogerweiterungen über 150 Lj hinaus bereits vollständig
  vorbereitet.
- Bedeutung von „3D-RV“: Sterne mit gemessener Radialgeschwindigkeit
  (Doppler-Geschwindigkeit entlang der Sichtlinie in km/s) zusätzlich zur
  2D-Eigenbewegung, sodass der vollständige 3D-Geschwindigkeitsvektor
  (U, V, W) bekannt ist. Bei Sternen ohne gemessene RV (meist sehr
  lichtschwache Zwerge) wird vr = 0 km/s angenommen.
- Hinweis zu Gaia DR3 5544743925212648320 (WD 0810-353): Die Rohdaten aus
  Gaia DR3 führen vr = -373,7 km/s auf, was rechnerisch einen nahen
  Vorbeiflug um das Jahr ~31.220 ergibt. Spektropolarimetrische
  Nachbeobachtungen (Landstreet, Villaver & Bagnulo 2023, ApJ 952, 129)
  wiesen nach, dass dieser Wert ein Zeeman-Messartefakt seines ~30-45 MG
  starken Magnetfelds ist; eine nahe Begegnung findet nicht statt. Dieser
  Hinweis inklusive Quelle steht direkt in der Sternbeschreibung.
- Zeithorizont der Extrapolation: Mit Gaia-DR3-Daten und gemessener RV sind
  Extrapolationen bis ~1-2 Mio. Jahre sehr präzise (auch linear) und im
  Galaktischen Potenzial bis ca. ~5-6 Mio. Jahre zuverlässig (Bailer-Jones
  2022). Darüber hinaus begrenzen Unsicherheiten des Galaktischen
  Potenzials und Riesenmolekülwolken die deterministische Vorhersage.


KATALOGERWEITERUNG UND EIGENE IMPORTE
Über „Sterne & Daten > Sternkatalog erweitern...“ (oder den Button im
Tab „Sterne“) können Sie:
- Zusätzliche Sterne live von ESA Gaia DR3 TAP herunterladen (bis 1.000 Lj,
  einstellbare Grenzgröße, optional nur Sterne mit 3D-RV, automatisches
  Mirror-Failover über NOIRLab, ESA und CDS VizieR).
- Einzelne Sterne per Name oder Katalog-ID über SIMBAD / Gaia DR3 nachladen
  (z. B. Betelgeuse, Rigel, PSR J0437-4715, HD 189733).
- Eigene CSV-, CSV.GZ-, JSON- oder JSON.GZ-Sternkataloge (inkl. HYG- und
  Gaia-CSV-Dateien) importieren.
- Den Erweiterungs-Cache jederzeit auf den 150-Lj-Standard zurücksetzen.


MP4-VIDEOAUFZEICHNUNG UND SCREENSHOTS
- MP4-Videoaufzeichnung (Button oben links oder „Datei > MP4-
  Videoaufzeichnung starten“, Strg+R): Zeichnet das gesamte GUI-Fenster in
  nativer Auflösung inkl. 3D-Ansicht, HUD und Beschriftungen per
  asynchronem OpenGL-PBO und ffmpeg (H.264) auf.
  * Echtzeit (1:1 Geschwindigkeit): Entspricht der realen Wiedergabedauer.
  * Flüssig 25 FPS (Beschleunigt): Schreibt jeden gerenderten Frame 1:1
    ohne Standbilder für flüssige Zeitraffer-Videos.
  Nach dem Stoppen öffnet sich ein Speicherdialog (Standardordner:
  videos\).
- 3D-Screenshot („Datei > 3D-Screenshot speichern“, Strg+P): Speichert die
  3D-Ansicht als PNG (Standardordner: screenshots\).


EINSTELLUNGEN UND GESPEICHERTE DATEIEN
Alle Benutzereinstellungen (Sprache, Epoche, Kameramodus, Geschwindig-
keiten, Maus-Zoomstärke, Filter, Einblendungen, Galaktisches Gitter und
Darstellungsfarben) werden beim Beenden automatisch gespeichert in:
   <Programmordner>/cache/session_state.json
Komplette Simulationszustände können über „Datei > Zustand speichern /
laden“ als JSON exportiert und wieder eingelesen werden. Eigene Farb- und
Gitterprofile lassen sich in den Darstellungseinstellungen speichern/laden.


LIZENZEN, DATENQUELLEN, ZITATION UND KONTAKT
- Programmcode, Windows-Batchdateien, README-Dateien, requirements.txt und
  CITATION.cff: Apache License 2.0 (siehe LICENSE und NOTICE).
- Mitgelieferte hidapi.dll (libusb/hidapi v0.15.0): weitergegeben unter
  BSD-3-Clause (siehe THIRD_PARTY_NOTICES.txt).
- Mitgelieferte astronomische Kataloge in data/: abgeleitet aus ESA Gaia
  DR3, HYG Database v4.0 (CC BY-SA 4.0) und NASA Exoplanet Archive (voll-
  ständige Quellenangaben und Lizenzhinweise in NOTICE und
  THIRD_PARTY_NOTICES.txt).
- Python-Drittpakete behalten ihre eigenen Lizenzen (siehe
  THIRD_PARTY_NOTICES.txt).
- Für Zitationen bitte CITATION.cff verwenden.
- Kontakt: Michael Hunnekuhl, michael_hunnekuhl@web.de
