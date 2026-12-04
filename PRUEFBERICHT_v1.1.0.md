# Prüfbericht: Local Space 3D Simulation v1.1.0

Prüfdatum: 2. Dezember 2026. Prüfer: Claude (Opus 5.5, Claude Code).
Gegenstand: Programmkopie der Version v1.1.0 (nicht veröffentlichte Testversion) in `D:\Claude-Work\Local_Space`. Während der Prüfung (Kapitel 1 bis 7) wurden keine Programm- oder Datendateien geändert; neu waren nur dieser Bericht und automatisch erzeugte `__pycache__`-Dateien. Die anschließende Überarbeitung zur Version v1.2.0 ist in Kapitel 8 dokumentiert.

## Definition der Prüfung

> Im Ordner D:\Claude-Work\Local_Space, auf den du Zugriff hast, habe ich ein Python-Programm, inklusive Dokumentation, abgelegt, mit dem die lokale Umgebung unseres Sonnensystems bis zu einer Entfernung von 200 LJ dreidimensional dargestellt wird. Dieses Programm wurde unter meiner Anleitung vollständig von dem LLM Gemini 4 Neon, betrieben in der Antigravity App auf meinem Rechner, entwickelt.
>
> Nutzer des Programms können den Raumbereich um unser Sonnensystem nicht nur statisch darstellen, sondern sich virtuell durch den 3D-Raum bewegen, Animationen starten und Analysen durchführen. So ist es z.B. möglich, im gesamten betrachteten Raum nach nahen Sternbegegnungen in der Vergangenheit und Zukunft zu suchen. Das Programm beinhaltet über 70000 Einzelsterne aus einer qualitätskorrigierten Version des Gaia DR3 Katalogs und mehr als 1000 aktuell bekannte Exoplaneten im betrachteten Raumbereich.
>
> Das Programm (Version v1.1.0) ist ein Update zur Version v1.0.0, die bereits im folgenden GitHub-Repository veröffentlicht wurde.
>
> Link zu diesem GitHub-Repository: https://github.com/MichaelHunnekuhl/Local-Space-3D
>
> In mehreren qualitativen Tests, die ich nach Fertigstellung von Version v1.1.0 durchgeführt habe, traten keine offensichtlichen Fehler mehr auf.
>
> Aufgabe:
>
> Bitte schaue dir als Teil der Qualitätsprüfung das Programm an und prüfe, ob du noch Fehler findest. Sofern für dich möglich und für Tests relevant, darfst du das Programm im genannten Ordner bedienen. Die virtuelle Umgebung für das Python-Programm ist bereits in diesem Ordner eingerichtet.
>
> Erstelle am Ende deiner Analyse bitte einen Prüfbericht (auf Deutsch), in dem du die von dir identifizierten Fehler beschreibst und Vorschläge zur Korrektur gibst. Ändere in diesem ersten Schritt noch keine Dateien, falls du Fehler identifizierst.
>
> Die im Ordner abgelegte Programmversion ist eine Kopie des Originals. Sollten Dateien in diesem Ordner während deiner Tests unbeabsichtigt verändert werden, so ist dies unkritisch.
>
> Dein Test soll neben einer Prüfung der Programmfunktionen auch stichprobenartig aus dem Simulationsprogramm abgeleitete Daten mit Daten aus der Literatur (Peer Reviewed) abgleichen. Betrachte hierzu bitte unter anderem die Analyse von nahen Sternbegegnungen und die hierfür im Programm implementierte Fehlerbetrachtung und die Vorhersage von Sternpositionen für die Vergangenheit und Zukunft. Prüfe bitte für eine kleine Stichprobe, ob die für Sterne eingeblendeten Parameter (z.B. Masse, Größe, Entfernung, Spektralklasse usw.) mit Daten im Gaia-DR3-Katalog übereinstimmen.
>
> Beachte bitte, dass das Programm Daten aus einer bereinigten Version des Gaia-DR3-Katalogs verwendet. Prüfe bitte auch, ob die angewendete Bereinigung der gegenwärtig üblichen wissenschaftlichen Nutzung der Gaia-DR3-Daten entspricht. Führe bitte eine weitere Stichprobenprüfung für die Exoplaneten durch, in der du prüfst, ob implementierte Exoplaneten in der Originalquelle wirklich enthalten sind. Bitte dokumentiere die Stichprobenprüfungen nachvollziehbar in deinem Prüfbericht.
>
> Prüfe bitte im Anschluss an deine Qualitätsprüfung, ob es aktuell vergleichbare, öffentlich zugängliche und kostenlose Programme zur dynamischen, dreidimensionalen Darstellung der lokalen Umgebung unseres Sonnensystems gibt.

## Einleitung

Die Kapitel 1 bis 7 geben die Prüfung der nicht veröffentlichten Testversion v1.1.0 in ihrem damaligen Ergebnis wieder. Zeilennummern und Zahlenangaben beziehen sich dort auf diesen Stand; spätere Erkenntnisse sind als solche gekennzeichnet. Kapitel 8 folgt zeitlich danach.

- **Kapitel 1, Gesamturteil:** fasst das Ergebnis zusammen und listet die 14 Befunde F1 bis F14 mit ihrer Schwere auf.
- **Kapitel 2, Vorgehen und Grenzen der Prüfung:** nennt die geprüften Programmteile, die verwendeten Referenzdaten und das, was nicht geprüft werden konnte.
- **Kapitel 3, Befunde und Korrekturvorschläge:** beschreibt jeden Befund mit Fundstelle, Nachweis und Vorschlag zur Korrektur.
- **Kapitel 4, Stichproben:** dokumentiert die Vergleiche mit Originaldaten und Literatur: Sternparameter, Bereinigung des Gaia-Katalogs, Sternbegegnungen, Sternpositionen in Vergangenheit und Zukunft sowie Exoplaneten.
- **Kapitel 5, Vergleichbare kostenlose Programme:** stellt öffentlich zugängliche Programme mit ähnlichem Zweck gegenüber.
- **Kapitel 6, Empfohlene Reihenfolge der Korrekturen:** ordnet die Befunde für die Überarbeitung.
- **Kapitel 7, Quellen:** nennt die herangezogenen Quellen und kennzeichnet Angaben ohne eigenen Abruf.
- **Kapitel 8, Überarbeitung nach der Prüfung:** enthält die Nachträge 1 bis 8, die den Weg von v1.1.0 zu v1.2.0 dokumentieren.

## 1. Gesamturteil

Das Programm startet und läuft stabil. Im automatisierten Bedientest trat kein unbehandelter Fehler auf, außer bei einer absichtlich defekten Zustandsangabe. Die Gaia-Astrometrie wurde in der Stichprobe exakt übernommen, und alle Exoplaneten sind in der Originalquelle enthalten. Die lineare Sternbewegung ist korrekt.

Einige Fehler liefern jedoch plausibel aussehende, aber falsche Ergebnisse. Eine Veröffentlichung von v1.1.0 empfehle ich erst nach Korrektur von F1 bis F5.

| Nr. | Schwere | Befund |
|---|---|---|
| F1 | kritisch | Das Modell „Galaktisches Potenzial“ ist falsch und deutlich ungenauer als die lineare Bewegung |
| F2 | kritisch | Die Begegnungssuche im Modus „Galaktisches Potenzial“ ist inkonsistent; Fehlerrechnung bleibt linear |
| F3 | hoch | Rund 1.000 Sterne sind doppelt im Katalog, dazu 14 ungültige Gaia-IDs |
| F4 | hoch | Leuchtkraft 1,000 L☉ bei 71 der 75 kuratierten Sterne |
| F5 | hoch | Falsche Klassen: 464 „Weiße Zwerge“ und 823 „G-Sterne“ ohne Farbmessung; späte M-Zwerge als L; `dM`/`dK` als Weiße Zwerge |
| F6 | hoch | Gaia-Batchabruf liefert einen willkürlichen Ausschnitt |
| F7 | hoch | Raum-Scan verliert bei langen Zeitfenstern Begegnungen ohne Hinweis |
| F8 | mittel | Monte-Carlo-Fehlerrechnung: Korrelationen fehlen, nicht reproduzierbar, Aussagen zu Bailer-Jones nicht haltbar |
| F9 | mittel | Scheinbegegnungen mit der Sonne (Eigenbewegung 0) und ungekennzeichnete Werte ohne RV |
| F10 | mittel | RV-Artefaktliste enthält nur einen Stern |
| F11 | mittel | Kuratierte Daten mischen Quellen unter dem Etikett „Gaia DR3“ |
| F12 | mittel | Doppelsternsuche: die meisten Paare sind nicht nachweisbar gebunden |
| F13 | mittel | Gaia-Filter entfernt 92 % der GCNS-Objekte mit G = 20–21 |
| F14 | gering | Weitere Punkte (Presets, Grenzen, Dokumentation) |

## 2. Vorgehen und Grenzen der Prüfung

Geprüft wurden:
- **Code:** `astrometry`, `catalog`, `fetchers` und `analysis` vollständig; `main_window` und `dialogs` in wesentlichen Teilen. `gl_widget`, `diagrams`, `camera`, `recorder`, `spacemouse` und `analysis_panel` nur über Suchen und den Bedientest.
- **Bedienung:** echtes Hauptfenster in einer Temp-Kopie, per Qt gesteuert. Getestet wurden Sprache, Farb- und Größenmodi, Tasten, alle Presets, Zeitablauf, vier Analysemodule, Diagramme, Suche, Filter, Zustand speichern/laden, CSV-Import, Screenshot und MP4 (0,8 MB erzeugt).
- **Numerik:** Vergleich mit eigener Runge-Kutta-Integration und vollständiger Paarsuche.
- **Referenzdaten:** Gaia DR3 (NOIRLab), GCNS (VizieR-Spiegel CfA), Bailer-Jones 2022 (VizieR `J/ApJ/935/L9`), NASA `pscomppars` (Abruf am Prüftag).

Nicht geprüft oder nicht möglich:
- Das ESA-Archiv antwortete durchgehend mit HTTP 429, CDS Straßburg war nicht erreichbar. Laut Presseberichten erschien am Prüftag Gaia DR4. Ein Zusammenhang ist plausibel, aber nicht belegt.
- **Masse, Radius und Leuchtkraft konnten deshalb nicht gegen Gaia DR3 (FLAME/GSP-Phot) abgeglichen werden.** Geprüft habe ich sie nur auf innere Konsistenz.
- Die Dokumentationszahl 105.928 Rohdaten konnte ich nicht reproduzieren; gegen das veröffentlichte GCNS wurde ersatzweise geprüft.
- RUWE ist nicht im Katalog gespeichert. Die RUWE-Bedingung ist daher am Paket nicht nachprüfbar.
- 3D-Maus nur erkannt, nicht bedient. Linux, macOS, Installation und die NASA-Synchronisierung in der GUI nicht getestet.

## 3. Befunde und Korrekturvorschläge

### F1 (kritisch): Galaktisches Potenzial
Ort: `astrometry.py`, `propagate_positions_gal` (Zeilen 205–229). Drei Fehler:
1. Vorzeichen des Terms `(1 − cos κt)` in `x_t` ist falsch.
2. Vorzeichen von `c1` in `y_t` ist falsch.
3. Die Geschwindigkeiten werden nicht ins mitrotierende System umgerechnet (`Ω × r` fehlt), und das Ergebnis wird nicht zurückgedreht.

Vergleich mit der numerischen Integration eines achsensymmetrischen Potenzials (gleiche Oort-Konstanten, 120 Zufallssterne, Median):

| Zeit | Abstandsfehler Programm | Abstandsfehler linear | Vektorfehler Programm | Vektorfehler linear |
|---|---|---|---|---|
| 0,1 Mio. J. | 0,012 Lj | 0,001 Lj | 0,035 Lj | 0,002 Lj |
| 1 Mio. J. | 0,94 Lj | 0,12 Lj | 3,5 Lj | 0,22 Lj |
| 5 Mio. J. | 8,2 Lj | 3,1 Lj | 86,8 Lj | 7,8 Lj |

Beispiel Gliese 710, Mindestabstand: Programm 2,14 Lj, Referenzrechnung 0,174 Lj, linear 0,166 Lj. Das Preset „Gliese 710“ zeigt im Potenzialmodus 2,18 Lj. Die Dokumentation empfiehlt diesen Modus gerade für lange Zeiträume.

Korrektur (X zum Zentrum, Y in Rotationsrichtung, Größen relativ zum LSR):
```python
u = u0 - om * y0;  v = v0 + om * x0            # ins rotierende System
xe  = (v - 2*om*x0) / (2*b_oort)
x_t = xe + (x0 - xe)*ck + (u/k)*sk
y_t = y0 + 2*a_oort*xe*t + (2*om/k)*((x0 - xe)*sk + (u/k)*(1 - ck))
z_t = z0*cn + (w0/nu)*sn
# Differenz Stern - Sonne bilden, dann zurückdrehen mit a = om*t:
X =  dx*cos(a) + dy*sin(a);   Y = -dx*sin(a) + dy*cos(a)
```
Diese Fassung wurde getestet (60 Sterne): Vektorfehler 0,0002 / 0,001 / 0,02 Lj bei 1 / 2 / 5 Mio. J. (linear: 0,18 / 0,72 / 7,1 Lj). Gliese 710 ergibt 0,170 Lj.

### F2 (kritisch): Begegnungssuche im Potenzialmodus
Ort: `analysis.py`, Zeilen 604–635.
- Der lineare Wert bleibt stehen, sobald der Potenzialwert größer ist. Gliese 710 steht deshalb mit 0,166 Lj in der Liste, in der 3D-Ansicht sind es 2,15 Lj.
- Kandidaten werden nur linear vorausgewählt; das Raster hat 11 Punkte. Bei Gliese 710 sind das rund 20.000 Jahre oder etwa 1 Lj je Schritt.
- Die Monte-Carlo-Rechnung ist immer linear, obwohl die Dokumentation das gewählte Modell nennt. Beispiel: Gaia DR3 3600338081985998080 zeigt 1,204 Lj bei einem 90-%-Bereich von 1,81–2,21 Lj.
- Auch der Sonnenabstand des Mittelpunkts wird linear berechnet.

Vorschlag: Nach F1 den Potenzialwert immer übernehmen, per Goldenem Schnitt verfeinern, Filter erneut anwenden und die Vorauswahl mit größerem Schwellenwert durchführen. Die Monte-Carlo-Rechnung mit demselben Modell ausführen.

### F3 (hoch): Dubletten und ungültige Gaia-IDs
- **984 Paare** aus je einem Eintrag mit und einem ohne Gaia-ID liegen < 2″ auseinander und unterscheiden sich um < 0,8 mag. Weitaus meist ist es derselbe Stern als Gaia- und Hipparcos-Eintrag, etwa θ Boötis, θ Persei, HD 189733 oder HD 164595. Einzelne echte enge Doppelsterne können enthalten sein.
- Der Medianabstand der Paare in 3D beträgt 6,8 Lj, weil die Parallaxen verschieden sind.
- **14 von 37 kuratierten Gaia-IDs existieren weder bei NOIRLab noch bei GAVO/Heidelberg.** Das sieht nach frei ergänzten Ziffern aus. 13 dieser Sterne (alle außer Scholz' Stern) haben den echten Gaia-Eintrag zusätzlich im Katalog, sind also doppelt:

| Stern | ID im Programm (ungültig) | Echter Eintrag im Katalog |
|---|---|---|
| Epsilon Eridani | 5164707970261630080 | 5164707970261890560 |
| 61 Cygni A | 1872046574983507456 | 1872046609345556480 (berichtigt; im Programm bei 61 Cygni B eingetragen. Die zuerst hier genannte 1872046574983497216 gehört zu 61 Cygni B) |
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
| Scholz' Stern | 3052222382820911744 | keiner im Katalog |

Folgen: Die Sternzahl 73.258 ist um rund 1.000 (1,4 %) zu hoch. Die Doppelsternsuche meldet „Gliese 445 – Gaia DR3 1129149723913123456, 75 AE“ als Paar. 52 von 1.344 gemeldeten Paaren sind Dubletten.

Vorschlag: Offizielle Tabelle `gaiadr3.hipparcos2_best_neighbour` nutzen, danach einen Positionsabgleich mit Eigenbewegung durchführen, pro Stern genau einen Datensatz behalten und jede ID gegen Gaia prüfen. Auch in `_ingest_star` (`catalog.py`) nach Position abgleichen.

### F4 (hoch): Leuchtkraft der kuratierten Sterne
`from_dict` setzt den Platzhalter L = 1,0 nur bei nicht kuratierten Sternen zurück (`catalog.py`, Zeilen 420–426). Betroffen sind 71 von 75 Sternen. Bestätigt in der Infokarte:

| Stern | Anzeige | aus angezeigtem R und T |
|---|---|---|
| Sirius A | 1,000 L☉ | 25,7 L☉ |
| Arktur | 1,000 L☉ | 196 L☉ |
| Proxima Centauri | 1,000 L☉ | 0,0018 L☉ |

Vorschlag: Für alle Sterne außer der Sonne L = 1,0 als „unbekannt“ behandeln und aus R und T berechnen.

### F5 (hoch): Spektralklassen und Temperaturen
- **Keine Farbe:** 1.287 Sterne tragen genau 5.600 K (1.285 ohne BP−RP). 464 davon gelten als Weiße Zwerge (M > 9,5 und T > 4.200 K), 823 als G-Sterne. 1.255 sind schwächer als M = 7 und damit keine G-Hauptreihensterne. Beispiel aus der Zufallsstichprobe: Gaia DR3 3825820772648802688 (M ≈ 12,4) wird als „D“ geführt. Die Zahl 4.578 Weiße Zwerge ist also um bis zu etwa 10 % zu hoch.
- **Altes Zwergpräfix:** Typen wie `dM4`, `dK6`, `dG8` werden als Weißer Zwerg gelesen (47 Sterne, z. B. Gl 867B, Gliese 12).
- **L statt M:** Von 3.224 L-Objekten sind 2.586 heller als M_G = 15,2 (Wert von TRAPPIST-1, M8V), 677 heller als 14. Umgekehrt stehen 1.200 schwächere Objekte in Klasse M. Im HRD ist das als Rückknick bei M 14–17 sichtbar. Ursache: Die Farb-Temperatur-Kurve ist für M6/M7 zu kühl (2.429 bzw. 2.103 K für Katalogsterne mit Typ M6/M7; üblich sind etwa 2.800 bzw. 2.650 K). Zudem ist BP bei schwachen roten Sternen systematisch verfälscht.
- **Grenzfälle:** HIP 23342 (`O...`, 3.746 K) als O-Stern; Capella mit Typ „M1: comp“, weil beim Zusammenführen der längere Text gewinnt; GJ 4035 (`dK8`) mit 11.000 K.
- **Platzhalter:** 4.525 von 4.578 Weißen Zwergen haben R = 0,012 R☉, 4.524 haben 0,62 M☉. 3.062 M-Sterne liegen an der Untergrenze 0,08 M☉. Dies sollte in der Infokarte als Schätzwert erscheinen.
- **Helligkeiten:** Gaia-G und Johnson-V werden ohne Kennzeichnung gemischt (TRAPPIST-1: V 18,8 gegen G 15,6; Gliese 710: V 9,69 gegen G 9,06).

Vorschlag: Ohne Farbe Klasse „unbekannt“ oder aus M_G ableiten. `d[OBAFGKM]` und `sd` vor dem Weißzwergtest behandeln. Weiße Zwerge über eine Farb-Helligkeits-Bedingung oder den Katalog Gentile Fusillo et al. (2021) bestimmen. Ultrakühle Zwerge über M_G bzw. G−RP statt BP−RP einstufen.

### F6 (hoch): Gaia-Batchabruf
`SELECT TOP n` ohne `ORDER BY` und ohne Helligkeits-, Fehler- oder Qualitätsbedingung (`fetchers.py`, Zeilen 154–166). Erst danach wird lokal gefiltert und auf „nächste Sterne“ sortiert.

Test über NOIRLab: 250 Lj, G ≤ 14,5, maximal 12.000 Sterne. Ergebnis **5.086** Sterne, obwohl schon das 200-Lj-Paket 43.002 Gaia-Sterne mit G ≤ 14,5 enthält. Bei 1.000 Lj wird die Auswahl noch willkürlicher. Das Protokoll weist die Kürzung nicht aus.

Weiter: `radius_gspphot` wird gelesen, aber nie abgefragt. Einzelabrufe speichern keine Fehler und durchlaufen den Qualitätsfilter nicht, protokollieren aber `quality_filter_applied: true`. Beteigeuze wird mit 180 R☉ (interne Obergrenze) und 3.150 K (Standardwert) geführt.

Vorschlag: Bedingungen in das ADQL verlagern, `ORDER BY parallax DESC`, Abfrage in Entfernungsschalen und eine deutliche Warnung, wenn die Zeilenzahl die Grenze erreicht.

### F7 (hoch): Verluste im Raum-Scan
Zellen werden auf 64 bzw. 48 Sterne gekappt (`analysis.py`, Zeilen 381–411), die Zeitscheiben auf 48. Vergleich mit vollständiger Suche:

| Fenster | Annäherung | Radius | Programm | vollständig |
|---|---|---|---|---|
| ±0,1 Mio. J. | 0,5 Lj | 50 Lj | 32 | 32 |
| ±0,1 Mio. J. | 0,5 Lj | 150 Lj | 619 | 619 |
| ±1 Mio. J. | 0,25 Lj | 100 Lj | 227 | 226 (Rundung im Vergleich) |
| ±5 Mio. J. | 0,1 Lj | 100 Lj | **37** | **55** |

Der Verlust beträgt beim längsten Fenster 33 %, und die Rechenzeit (19 s) ist länger als die vollständige Suche (2 s). Vorschlag: Blockweise vollständige Suche bis etwa 25.000 Sterne (23 s bei 22.831 Sternen), keine Kappung.

### F8 (mittel): Monte-Carlo-Fehlerrechnung
Der Ansatz (Stichproben im Beobachtungsraum, Perzentile) ist sinnvoll. Einschränkungen:
- „6D“ ist 4D: Parallaxe, zwei Eigenbewegungen, RV. Korrelationen fehlen; Bailer-Jones (2022) nutzt die volle Kovarianz mit 1.000 Stichproben und ein Potenzial.
- 240–260 Stichproben: σ für Gliese 710 schwankt um 6 %, die 95-%-Grenze zwischen 0,176 und 0,182 Lj.
- `hash()` als Startwert (Zeile 288) ist in Python je Programmstart zufällig. Die Fehler ändern sich bei jedem Start (Dokumentation ± 20.539 J., Test ± 21.690 J.). Besser `zlib.crc32`.
- Angezeigt wird der Nominalwert, nicht der Median.
- Parallaxen-Nullpunkt (Lindegren et al. 2021) und RV-Korrekturen (Katz et al. 2023; Blomme et al. 2023) fehlen. Im Nahbereich ist das meist klein.

### F9 (mittel): Scheinbegegnungen
- Acht Sterne haben RV, aber Eigenbewegung 0: HD 99492, ψ¹ Dra B, TOI-1801, TOI-1693, TOI-674, μ Leo, β UMi, γ¹ Leo. Die Infokarte zeigt für sie eine Annäherung von 0 Lj an die Sonne. Die Suche selbst schließt sie aus.
- Bei 23.804 Sternen ohne RV wird die heutige Entfernung als „nächste Annäherung“ ausgegeben (Test: 28,49 Lj, Jahr 2016), ohne Hinweis an dieser Zeile.

Vorschlag: In beiden Fällen „nicht bestimmbar“ anzeigen und Eigenbewegungen nachtragen.

### F10 (mittel): RV-Artefakte
Nur WD 0810-353 ist hinterlegt. **GJ 1087 (EGGR 290, Gaia DR3 3320184202856435840)** erscheint mit 0,77 pc in 19.000 Jahren. Die Zusammenfassung von Bailer-Jones (2022) hält diese RV (−414 km/s) für unzuverlässig. Gaia DR3 hat keine Vorlagen für Weiße Zwerge; im Paket haben 277 als „D“ geführte Objekte eine RV, fünf davon über 150 km/s. Alle RV von Weißen Zwergen sollten als unsicher gekennzeichnet werden. Hilfreich sind zudem `rv_expected_sig_to_noise` und `rv_template_teff`. 1.044 Sterne haben einen RV-Fehler über 10 km/s.

### F11 (mittel): Quellenvermischung
Bei Einträgen „Gaia DR3 + Curated“ stammt die RV oft nicht aus DR3, der Fehler aber schon:

| Stern | RV Programm | RV Gaia DR3 | Fehler (beide) |
|---|---|---|---|
| Gliese 710 | −14,53 | −14,42 | 0,256 |
| Proxima | −22,204 | −21,943 | 0,216 |
| 61 Cygni B | −64,07 | −65,97 | 0,117 |
| Gliese 832 | 13,36 | 12,72 | 0,126 |
| Gliese 876 | −1,52 | −2,09 | 0,146 |

Teils weichen auch Parallaxe oder Eigenbewegung ab (Gliese 876: 213,867 gegen 214,038 mas; 61 Cygni B: μα 4105,8 gegen 4164,2). Vorschlag: Wert und Fehler immer aus derselben Quelle, Quelle je Größe angeben.

### F12 (mittel): Doppelsternsuche
- 1.166 von 1.344 Paaren (Standard 1,5 Lj, 3 km/s, 150 Lj) überschreiten mit den angezeigten Werten die Fluchtgeschwindigkeit. Teils liegt das an Mess- und Bahnbewegungsfehlern, aber „physikalisch gebunden“ ist so nicht belegt.
- Der 3D-Abstand enthält den Parallaxenfehler. 0,14 Lj bei 100 Lj (Angabe der Dokumentation) sind rund 9.000 AE. Abstand und Umlaufzeit sind bei engen Paaren daher oft bedeutungslos. Besser: projizierter Abstand und Δv-Grenze aus Kepler, wie bei El-Badry et al. (2021).
- Sterne ohne RV werden entgegen der Dokumentation ausgeschlossen.

### F13 (mittel): siehe Abschnitt 4.2

### F14 (gering)
- **Scholz-Preset:** Springt auf −68.000, Beschriftung „−70.000 J., ~0,8 Lj“. Am Zielzeitpunkt ist der Stern 3,05 Lj entfernt. Berechnet werden −78.400 und 1,05 Lj.
- **Zeitgrenze:** Beim Abspielen läuft die Epoche über +5 Mio. J. hinaus (Test: 5.200.854), das Eingabefeld bleibt bei 5.000.000.
- **Exoplaneten-Zuordnung:** Kommentar nennt 18–20″, der Schwellwert 0,99999995 entspricht 65″. HD 41004 A b und B b hängen am selben Stern. Bei einigen Planeten weicht die NASA-Entfernung vom Stern ab (GJ 411: 18,5 gegen 8,3 Lj; VHS J1256: 41,4 gegen 69,0 Lj). Für Listen die Sternentfernung verwenden.
- **Nicht verknüpft** (NASA ≤ 200 Lj, Wirtsstern fehlt oder wurde nicht zugeordnet): HD 184010 b, c, d; HD 6860 b (Mirach); 2MASS J01033563-5515561 AB b.
- **Exoplaneten-Kennzeichnung:** 28 verknüpfte Planeten tragen in der NASA-Quelle das Merkmal „kontrovers“ (u. a. GJ 667 C e–g, τ Cet f–h, Kapteyn c), im Programm heißen sie „bestätigt“. `pscomppars` enthält zudem rechnerisch geschätzte Radien und Mindestmassen; das sollte angezeigt werden.
- **β-Pic/AB-Dor-Gruppe:** Ein gemeinsames Zentrum (−10, −16, −9) mit 5,5 km/s erfasst AB Doradus nach üblichen Literaturwerten (etwa −7, −28, −14) nicht.
- **Halo:** Population ab 120 km/s v_LSR, Stromgruppe ab 120 km/s |v|, Dokumentation „> 180 v_LSR“, Toomre-Diagramm 200. Vereinheitlichen.
- **Taste E** ist zugleich Menükürzel und Flugtaste (im Code belegt, Wirkung nicht einzeln getestet).
- **Dokumentation:** κ = 36,0 statt 36,7 km/s/kpc (T ≈ 171 statt 167 Mio. J.); Sonnenhöhe 67,8 Lj gegen 65,2 Lj im Code; die Einheit von k ist unvollständig.
- **Ungültige Zustandsdatei:** Bei manuellem Laden wird der Fehler abgefangen, ein Teil der Werte ist dann aber schon übernommen.
- **Paket:** 100- und 150-Lj-Kataloge sowie LaTeX-Hilfsdateien liegen im Ordner. Das `.gitignore` erfasst nur die 100-Lj-Datei.
- `DBSCAN`: Kommentar nennt 160 km/s, verwendet werden 350 km/s.

## 4. Stichproben

### 4.1 Sternparameter gegen Gaia DR3
Zufallsauswahl (Python `random.seed(20261202)`): 12 × „Gaia DR3“, 6 × „Gaia DR3 + Hipparcos“, 2 Weiße Zwerge, zusätzlich Gliese 710. Quelle: NOIRLab `gaia_dr3.gaia_source`. Schreibweise Programm / Gaia; ein Wert = identisch im Rahmen der Rundung.

| Gaia DR3 ID | Parallaxe (mas) | RV (km/s) | G (mag) | BP−RP | T_eff Programm / GSP-Phot | Klasse |
|---|---|---|---|---|---|---|
| 55729541423485824 | 22,8337 | – | 15,473 | 3,087 | 3090 / 3090 | M |
| 231618931920424704 | 29,3036 | −31,329 | 8,066 | 0,962 | 5243 / 5243 | K0 |
| 328109186153130496 | 20,6433 | −22,168 | 11,739 | 1,854 | 3834 / – | K |
| 1179764607826002688 | 19,0382 | – | 16,252 | 0,158 | 8755 / – | D |
| 1422012892308493568 | 21,2411 | – | 16,142 | −0,193 | 14325 / – | D |
| 2396779703232453120 | 22,9944 | 10,320 | 6,654 | 0,618 | 6342 / 6341 | F7V |
| 2566959742157621760 | 16,6783 | 3,375 | 13,827 | 2,585 | 3177 / – | M |
| 2808854877248978304 | 45,1255 | −21,243 | 11,365 | 2,354 | 3340 / – | M4 |
| 3347826784173590656 | 44,5629 | 22,737 | 9,871 | 1,896 | 3783 / – | M0 |
| 3410154456217987584 | 20,6334 | – | 13,711 | 2,707 | 3099 / – | M |
| 3812355328621651328 | 55,0090 | 4,185 | 6,298 | 0,937 | 5366 / 5366 | G |
| 3825820772648802688 | 50,3289 | 25,421 | 13,936 | – | **5600 / –** | **D (falsch, F5)** |
| 4078292586828191872 | 23,1203 | – | 15,745 | 0,414 | 7222 / – | D |
| 4270333493893942528 | 16,3234 | −25,528 | 14,364 | 2,622 | 3153 / – | M |
| 4567274927017734400 | 62,9098 | −36,947 | 12,456 | 2,966 | 2944 / – | M |
| 4569849605289270016 | 18,6432 | −25,822 | 13,409 | 2,479 | 3247 / – | M |
| 5800968686101238272 | 19,2139 | – | 16,787 | 3,678 | 2560 / – | M |
| 6261297199214270464 | 36,5108 | −7,851 | 12,033 | 2,431 | 3181 / 3181 | M |
| 6631770869026896512 | 59,7805 | 16,219 | 9,883 | 2,087 | 3652 / 3652 | M3 |
| 6815274691072259200 | 24,5407 | −28,918 | 14,613 | 2,877 | 2995 / – | M |
| Gliese 710 (4270814637616488064) | 52,3963 | **−14,53 / −14,42** | **9,69 (V) / 9,063** | 1,694 | 4250 / – | K7V |

Ergebnis: Parallaxe, beide Eigenbewegungen, RV, G und BP−RP stimmen in 20 von 20 Zufallsfällen. Damit stimmt auch die Entfernung 1000/π. Bei 14 der 20 Sterne fehlt eine Gaia-Temperatur: 13 ergänzt das Programm aus der Farbe, einer (ohne Farbe) erhält den Ersatzwert 5.600 K und wird dadurch falsch eingestuft. Spektralklassen ohne Textangabe leitet das Programm selbst ab, sie sind keine Gaia-Angaben. Masse, Radius und Leuchtkraft sind Programmschätzungen und wurden nicht gegen Gaia geprüft (Abschnitt 2).

### 4.2 Bereinigung des Gaia-Katalogs
Vergleich mit dem Gaia Catalogue of Nearby Stars (GCNS, Smart et al. 2021), π ≥ 16,308 mas:

| Größe | Wert |
|---|---|
| GCNS-Objekte | 72.803 |
| davon im Programm | 71.599 (98,3 %) |
| Programm-Gaia-Objekte | 71.704 |
| davon nicht im GCNS | 105 (0,15 %), davon 47 als „D“ |
| Verlust G = 17 / 18 / 19 | 0,4 % / 1,3 % / 17 % |
| **Verlust G = 20** | **812 von 879 (92 %)** |

Alle 71.682 Gaia-Einträge mit Fehlerangabe erfüllen die Fehler- und SNR-Bedingung.

Bewertung: Das Ergebnis ist sehr rein und für helle Sterne praktisch vollständig. Die Bulge-Artefakte sind wirksam entfernt. Das Verfahren ist aber **eine Eigenentwicklung und nicht die übliche Praxis**. Üblich sind für die Sonnenumgebung die GCNS-Wahrscheinlichkeit (> 0,38), `fidelity_v2` > 0,5 (Rybizki et al. 2022), beim CNS5 ein Schnitt in `ipd_gof_harmonic_amplitude`, dazu der Parallaxen-Nullpunkt. RUWE < 1,4 allein ist für nahe Doppelsterne ungeeignet; der Verzicht bei hellen Sternen ist daher gut begründet. Schwachpunkt ist der feste Schnitt bei G ≥ 17,5: σ_π ≤ 0,5 mas und SNR ≥ 30 verwirft echte Braune Zwerge und kühle Weiße Zwerge. Aussagen zur Vollständigkeit sollten das nennen. Beim Filter auf 1/π-Entfernungen ist die SNR ≥ 10 ausreichend.

Vorschlag: `fidelity_v2` oder GCNS-Mitgliedschaft als Hauptkriterium nutzen, den jetzigen Filter nur als Rückfall; RUWE mitspeichern; G = 20–21 gesondert beschreiben.

### 4.3 Sternbegegnungen
Vergleich mit Bailer-Jones (2022). In dessen Tabelle liegen 17 Sterne heute innerhalb von 61 pc; alle 17 sind im Programm vorhanden. Werte Programm (linear; 90-%-Bereich mit 20.000 Stichproben) und Literatur (Median):

| Gaia DR3 | Programm d (pc) | 90 % | t (kyr) | Literatur d (pc) | t (kyr) |
|---|---|---|---|---|---|
| 4270814637616488064 (Gl 710) | 0,0508 | 0,0469–0,0550 | 1284 | **0,0636** | 1292 |
| 5544743925212648320 | 0,1135 | 0,1096–0,1177 | 29 | 0,1172 (Artefakt) | 29 |
| 1952802469918554368 | 0,569 | 0,567–0,571 | 83 | 0,568 | 83 |
| 3054509410098672000 | 0,598 | 0,592–0,604 | −557 | 0,616 | −557 |
| 3600338081985998080 | 0,606 | 0,547–0,675 | 1015 | 0,658 | 1008 |
| 5469802896279029504 | **4,879** | 4,42–5,44 | 12250 | **0,348** | 11119 |
| 3320184202856435840 | 0,771 | 0,741–0,804 | 19 | 0,777 (unzuverlässig) | 19 |
| 5346007675222666752 | 0,860 | 0,852–0,867 | −284 | 0,868 | −285 |
| 3260079227925564160 | 0,862 | 0,846–0,880 | 930 | 0,862 | 929 |
| 6224087389269263488 | 0,873 | 0,791–0,959 | −1723 | 0,909 | −1722 |
| 5553958176239495040 | 0,892 | 0,837–0,956 | −308 | 0,890 | −309 |
| 3972130276695660288 | 0,925 | 0,916–0,933 | −522 | 0,900 | −522 |
| 1926461164913660160 (Ross 248) | 0,930 | 0,927–0,933 | 36 | 0,935 | 36 |
| 5853498713190525696 (Proxima) | 0,952 | 0,945–0,959 | 27 | 0,958 | 27 |
| 899893234465049216 | 0,999 | 0,797–1,332 | 1135 | 0,879 | 1122 |
| 3142271161216457472 | 1,002 | 0,920–1,099 | −455 | 0,936 | −456 |
| 6726602067616477056 | 1,013 | 0,986–1,041 | −2058 | **0,815** | −2057 |

Auswertung:
- Bis etwa 1 Mio. Jahre ist die lineare Vorhersage gut, die Zeiten stimmen meist auf 1 %. Darüber entscheidet das Potenzial (Zeilen mit 2 und 12 Mio. J.).
- **Gliese 710:** 0,166 Lj = 0,051 pc. Das passt zu de la Fuente Marcos (2022: 0,052 pc, 90 %: 0,048–0,056) und Bobylev & Bajkova (2022: 0,052 ± 0,002 pc), **nicht** aber zu Bailer-Jones (2022: 0,0636 pc, 90 %: 0,0595–0,0678). Die 90-%-Bereiche überlappen nicht. Die DR3-RV und ein Nullpunkt von 0,035 mas ändern das Programm nur auf 0,0512 pc. Meine Potenzialrechnung ergibt 0,053 pc, die Ursache der Differenz bleibt offen.
- **Scholz' Stern:** 0,322 pc, −78,4 kyr. Literatur (de la Fuente Marcos 2022): 0,330 pc (0,317–0,345), −79,9 kyr (−81,1 bis −78,6). Gute Übereinstimmung; die Zeit liegt knapp außerhalb des Intervalls. Dieser Stern wurde in der Tabelle von Bailer-Jones nicht gefunden.
- Die Aussage in `DETAILS_LOCAL_SPACE_3D.tex`, **beide** Werte stimmten „sehr gut mit Bailer-Jones (2022) überein“, ist daher zu korrigieren.
- Das Programm listet 25 Sterne unter 1 pc: 14 davon in Bailer-Jones, α Cen A/B, Scholz und 8 Scheinfälle (F9).
- Die Fehlerbreiten sind für kurze Zeiträume plausibel. Für lange fehlt der Beitrag des Potenzials.

### 4.4 Positionen in Vergangenheit und Zukunft
Lineares Modell, Werte aus den Presets des Programms:

| Preset | Epoche | Abstand Programm | Beschriftung im Programm |
|---|---|---|---|
| Barnards Pfeilstern | 11.800 | 3,768 Lj | ~3,8 |
| Alpha Centauri | 29.700 | 3,163 Lj | ~3,0 |
| Ross 248 | 38.000 | 3,035 Lj | ~3,0 |
| Gliese 445 | 46.000 | 3,333 Lj | ~3,5 |
| Sirius | 62.000 | **8,215 Lj** | ~7,8 |
| Scholz' Stern | −68.000 | **3,053 Lj** | ~0,8 |
| Gliese 710 | 1.290.000 | 0,243 Lj | ~0,16 (Minimum bei 1.286.348) |

Beim Sirius-Preset liegt das eigene Minimum des Programms bei 8,17 Lj im Jahr 47.658. Presets sollten aus den berechneten Minima gespeist werden.

### 4.5 Exoplaneten gegen NASA Exoplanet Archive
- **Vollprüfung:** Alle **1.380 von 1.380** Planeten des Pakets sind in `pscomppars` vorhanden. Periode, Halbachse, Exzentrizität, Radius, Masse und Gleichgewichtstemperatur stimmen ohne Abweichung > 0,1 %. Innerhalb von 250 Lj fehlt kein Planet.
- **Einzelprüfung** (`random.seed(7)`, 20 Planeten; zusätzlich Jahr, Methode und Entfernung verglichen): GJ 393 b, GJ 433 b, GJ 436 b, GJ 1148 b, HD 222237 b, 55 Cnc c, HD 101581 b, HD 40307 g, HD 216520 c, HIP 57274 d, TOI-5799 b, HD 20782 b, HD 23472 f, TOI-833 b, 91 Aqr b, HD 8574 b, HIP 91258 b, TOI-1774.01, HD 183579 b, HD 70573 b. Ergebnis 20/20 übereinstimmend. HD 40307 g gilt in der Quelle als kontrovers.
- Verknüpft sind 1.156 Planeten mit 757 Sternen, wie dokumentiert. Auffälligkeiten unter F14.

## 5. Vergleichbare kostenlose Programme

| Programm | Kostenlos | Gemeinsamkeit | Unterschied zu Local Space 3D |
|---|---|---|---|
| **Gaia Sky** 4.0.0 (2.12.2026, MPL 2.0) | ja | 3D-Flug, Gaia-Kataloge, Eigenbewegung und RV; nächster Verwandter | Keine Begegnungssuche, Fehlerrechnung oder Doppelsternanalyse auf den gelesenen Seiten |
| **OpenSpace** 0.22.1 (MIT) | ja | 3D-Universum, NASA-Exoplaneten | Allgemeines Werkzeug; Sternbewegung auf den gelesenen Seiten nicht genannt |
| **Celestia** (GPL) | ja | 3D-Flug durch Sterne | Projektseite nicht abrufbar, Funktionen nicht verifiziert |
| **100,000 Stars** (Chrome Experiment) | ja | 3D-Umgebung im Browser, laut Suchtreffer 119.617 Sterne | Keine Analysewerkzeuge auf der Seite erwähnt |
| **Stellata**, „Hail Mary“-Sternkarte | ja | Browser-3D nach Suchtreffern (bei Hail Mary 53.800 nächste Sterne aus Gaia DR3) | Nur aus Suchergebnissen, nicht selbst geprüft |
| **SpaceEngine** 0.991 | nein (Kauf über Steam) | 3D-Universum | kostenpflichtig |

**Fazit:** Frei verfügbare 3D-Programme gibt es, Gaia Sky ist der leistungsfähigste Vergleich. In den gefundenen Quellen bietet keines die Kombination aus interaktiver 3D-Zeitentwicklung, paarweiser Begegnungssuche mit Monte-Carlo-Fehlern, Bewegungsgruppen, Doppelsternen, HRD-/Toomre-Diagrammen und Endstadien-Kandidaten. Das ist keine erschöpfende Marktrecherche.

## 6. Empfohlene Reihenfolge der Korrekturen

1. F1 und F2, mit Regressionstest gegen eine numerische Integration. Bis dahin den Potenzialmodus deaktivieren.
2. F3, F4, F5: Katalog neu erzeugen, Zahlen in README, Dokumentation und CITATION anpassen.
3. F6, F7, F9, F10.
4. F8, F11, F12, F13, dann F14.
5. Gaia DR4 (laut Presse am 2.12.2026 erschienen) für v1.2 einplanen. Die Texte sollten den Datenstand „Gaia DR3“ klar benennen.

## 7. Quellen

- Bailer-Jones (2022): [arXiv 2207.06258](https://arxiv.org/abs/2207.06258), [Tabelle und Hinweise](https://bailer-jones.www3.mpia.de/stellar_encounters_gdr3.html)
- de la Fuente Marcos (2022): [Scholz, HD 7977](https://doi.org/10.3847/2515-5172/ac842b), [Gliese 710](https://docta.ucm.es/entities/publication/aab00fb2-980e-4f00-84ae-a8a5ad8f47d1)
- Bobylev & Bajkova (2022): [arXiv 2206.14443](https://arxiv.org/abs/2206.14443)
- Rybizki et al. (2022): [arXiv 2101.11641](https://ar5iv.labs.arxiv.org/html/2101.11641); GCNS, Smart et al. (2021), A&A 649, A6, VizieR `J/A+A/649/A6`
- [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/)
- [Gaia Sky](https://gaiasky.space/), [OpenSpace](https://www.openspaceproject.com/), [SpaceEngine](https://spaceengine.org/), [100,000 Stars](https://stars.chromeexperiments.com/), [Stellata](https://awesome.ecosyste.ms/projects/github.com%2Falexmensch%2Fstellata)
- Gaia DR4 (Sekundärquelle): [Cosmic Herald](https://cosmicherald.com/article/gaia-dr4-release-dormant-black-holes-giant-planets-december-2026)

Aus Fachkenntnis ohne eigenen Abruf: Temperaturskala M6/M7, AB-Dor-Geschwindigkeit, GCNS-Schwelle 0,38, Katz 2023, Blomme 2023, Lindegren 2021, El-Badry 2021, Gentile Fusillo 2021, CNS5-Detail aus Suchtreffer. Die Bewertung von EGGR 290 stammt aus einer zusammengefassten Textpassage.

## 8. Überarbeitung nach der Prüfung

Die Nachträge dokumentieren die schrittweise Überarbeitung von v1.1.0 zu v1.2.0 in zeitlicher Reihenfolge. Jeder Nachtrag gibt den Stand zu seinem Zeitpunkt wieder; Zahlen können in späteren Nachträgen abgelöst sein.

### Nachtrag 1: Galaktisches Potenzial und Begegnungssuche (F1, F2)

F1 und F2 sind auf Wunsch des Autors korrigiert (`astrometry.py`, `analysis.py`, Anzeige der Sonnenannäherung in `main_window.py`). Regressionstest: `tests/test_galactic_potential.py`. Die Kapitel 1 bis 7 beschreiben weiterhin den ursprünglichen Stand v1.1.0.

### Nachtrag 2: Katalog und Spektralklassen (F3 bis F5)

F3, F4 und F5 sind korrigiert (Katalog `data/local_stars_200ly.json.gz` neu erzeugt mit `tools/clean_catalog.py`, jede Änderung in `tools/catalog_cleanup_log.csv`; Code in `astrometry.py`, `catalog.py`, `main_window.py`). Regressionstest: `tests/test_catalog_quality.py`. Referenzen: SIMBAD (HIP–Gaia), Hipparcos-2 (VizieR I/311), Tabelle Pecaut & Mamajek, Gentile Fusillo et al. (2021). Dabei zusätzlich gefunden und korrigiert:
- **Falsche HIP-/Namenszuordnung:** 188 Sterne trugen eine HIP-Nummer, deren Gaia-ID laut SIMBAD zu einem anderen Stern gehört (häufig vertauschte Komponenten). Alle liegen auch mehr als 1″ von der Hipparcos-Position entfernt. Weitere ohne SIMBAD-Zuordnung wurden über Position und Helligkeit erkannt. Beispiel: „Dubhe“ hing an einem Stern mit G = 15,9. Verschoben: 189 Bezeichnungen, neu aus Hipparcos: 19 Sterne, entfernt: 2 Bezeichnungen.
- **61 Cygni A/B:** Gaia-ID und Parallaxe waren vertauscht.
- **Epoche kuratierter Sterne:** J2000-Koordinaten waren als Epoche 2016 gekennzeichnet (bei Barnards Stern 166″). 22 Sterne berichtigt, weitere 15 durch Übernahme der Gaia-Daten bzw. Umkennzeichnung.

Kennzahlen: Sterne 73.258 → 72.144; Weiße Zwerge 4.578 → 3.939; L-Objekte 3.224 → 368. Von den 3.839 Weißen Zwergen nach Gentile Fusillo et al. (P > 0,75) im Katalog sind 3.831 als solche geführt; 107 geführte stehen dort nicht.

### Nachtrag 3: Datenabruf, Raum-Scan und Radialgeschwindigkeiten (F6, F7, F9, F10)

F6, F7, F9 und F10 sind korrigiert. Regressionstest: `tests/test_fetch_and_encounters.py` (ohne Netzzugriff).
- **F6** (`fetchers.py`, `dialogs.py`, `astrometry.py`): Alle Bedingungen einschließlich Qualitätsfilter stehen im ADQL, Abfrage in Entfernungsschalen mit `ORDER BY parallax DESC` und seitenweise Fortsetzung. Wird die Sternanzahl erreicht, erscheinen eine Warnung und im Protokoll `truncated` und `complete_to_ly`. Vorgabe der Sternanzahl 100.000 (bisher 12.000), Obergrenze 300.000. Test NOIRLab, 250 Lj, G ≤ 14,5: bei 12.000 Sternen jetzt 12.000 (vorher 5.086; vollständig bis 121 Lj, Warnung), bei 100.000 Sternen 72.118 (vollständig, 114 s). Alle Gaia-Sterne des 200-Lj-Pakets sind enthalten (Ausnahme: drei DR2-Nummern, siehe F9), und umgekehrt fehlt im Paket keiner. `radius_gspphot` wird nicht mehr gelesen (nicht in `gaia_source`). Einzelabrufe speichern Fehler, werden geprüft und wahrheitsgemäß protokolliert; Sterne, die den Filter nicht bestehen, werden mit Warnung übernommen. SIMBAD-Spiegel ergänzt. Rote Überriesen: Temperatur und bolometrische Korrektur nach Levesque et al. (2005), Beteigeuze 3.710 K und 516 R☉ (vorher 3.150 K und 180 R☉; ohne Extinktionskorrektur). Nicht geprüft: ESA (Fehler 429) und CDS (nicht erreichbar).
- **F7** (`analysis.py`): Die Zellensuche mit Kappung ist durch eine vollständige blockweise Suche aller Paare ersetzt. Vergleich mit unabhängiger Suche (bereinigter Katalog): ±5 Mio. J., 0,1 Lj, 100 Lj: 42 von 42 (alte Suche 27); ±1 Mio. J., 0,25 Lj, 100 Lj: 186 von 186; ±0,1 Mio. J., 0,5 Lj, 150 Lj: 564 von 564; galaktisches Potential ±5 Mio. J., 0,3 Lj, 55 Lj: 37 von 37. Laufzeit: 6.985 Sterne 1,3 s (vorher 19 s); 22.361 Sterne 12 s (vorher 6 s); 48.983 Sterne (gesamtes Paket) 50 s, im Potential 70–76 s (vorher etwa 300 s).
- **F9** (`main_window.py`, `analysis.py`, Katalog): Ohne RV oder Eigenbewegung zeigt die Infokarte „nicht bestimmbar“. Eigenbewegungen nachgetragen für sieben Sterne (Gaia DR3 bzw. Hipparcos-2). Dabei zusätzlich gefunden: Neun Einträge trugen Gaia-**DR2**-Nummern und waren Doppelungen vorhandener Sterne, u. a. GJ 1151, GJ 1214 (Onkaria), μ Leo und HD 99492; sie sind zusammengeführt, die Planeten hängen jetzt am richtigen Stern. Kein Stern mit RV ist mehr ohne Eigenbewegung. Ohne Eigenbewegung bleiben fünf Einträge ohne RV (vier Einträge der NASA-Liste und GJ 3418).
- **F10** (`analysis.py`, `analysis_panel.py`, `main_window.py`): GJ 1087 hinterlegt. Gekennzeichnet mit Begründung in Infokarte und Begegnungsliste: bekannte Artefakte 2, Weiße Zwerge 24, RV-Fehler über 10 km/s 1.043, Geschwindigkeit über 160 km/s 388. Berichtigung: Von den 277 in Kapitel 3 (F10) genannten „Weißen Zwergen“ mit RV waren die meisten falsch eingestufte Sterne (F5); übrig sind 29, darunter nur zwei mit Gaia-RV (beide Artefakte). Die anderen RV sind Literaturwerte und enthalten meist die Gravitationsrotverschiebung. `rv_expected_sig_to_noise` und `rv_template_teff` werden nicht abgefragt.

Katalog: 72.144 → 72.135 Sterne (9 Doppelungen entfernt).

### Nachtrag 4: Fehlerrechnung, Quellen, Doppelsterne und weitere Punkte (F8, F11 bis F14)

F8 und F11 bis F14 sind korrigiert, mit den unten genannten Einschränkungen. Regressionstest: `tests/test_binaries_and_sources.py`.
- **F8** (`analysis.py`): Korrelationen von Parallaxe und Eigenbewegung aus Gaia DR3 (72.735 Sterne) gehen in die Stichproben ein; 2.000 statt 240–260 Stichproben; Startwert `zlib.crc32`, damit reproduzierbar; Median wird mit angezeigt; die Beschriftung nennt die tatsächlich variierten Größen statt „6D“. Nicht angewandt: Parallaxen-Nullpunkt und RV-Korrekturen (im Code vermerkt).
- **F11:** Alle 43 Sterne „Gaia DR3 + Curated“ tragen jetzt durchgehend die DR3-Lösung mit deren Fehlern; bei 18 änderten sich Werte. Wo DR3 keine RV hat, gilt sie als Literaturwert. Die Infokarte nennt die Quelle von Astrometrie und RV getrennt. Gliese 710: 0,167 ± 0,009 Lj in 1,296 Mio. Jahren (linear). Der Notiztext nennt weiter 1,29 Mio. Jahre und ~0,16 Lj.
- **F12** (`find_wide_binaries`): Projizierter Abstand bei gemeinsamer Entfernung, Parallaxen nur auf Verträglichkeit geprüft, tangentiale Δv gegen Fluchtgeschwindigkeit (3 σ), Sterne ohne RV zugelassen. Ergebnis (150 Lj, 1,5 Lj, 3 km/s): 2.778 mit Bindung verträgliche Paare. Mit zufällig vertauschten Geschwindigkeiten bleiben 27 (1 %); der Test erfasst keine Sternhaufen. Ohne das neue Kästchen „Nur mit Bindung verträgliche Paare“ 3.235 Paare. Die Bedingung ist notwendig, kein Beweis. Grenze des Verfahrens: Bahnbewegung in engen Teilsystemen; α Cen A–Proxima wird deshalb nur als „mitbewegt“ geführt. Laufzeit gesamtes Paket 13 s.
- **F13:** GCNS-Mitgliedschaft ist das Hauptkriterium des Pakets: 1.098 GCNS-Objekte aufgenommen (82 weitere ohne G-Helligkeit nicht), 44 Quellen ohne GCNS-Eintrag, RV und sonstige Bezeichnung entfernt. Quellen außerhalb des GCNS mit RV bleiben. RUWE wird gespeichert und angezeigt. Für Abrufe über 200 Lj hinaus gilt weiter der eigene Filter; seine Verluste bei G ≥ 19 sind im Code genannt. `fidelity_v2` wird nicht verwendet.
- **F14:** Scholz-Preset −78.400 Jahre, 1,05 Lj; Epoche auf ±5 Mio. Jahre begrenzt; Planeten-Zuordnung über Position jetzt wirklich 20″, Planetenentfernung = Entfernung des Wirtssterns; Mirach ergänzt (HD 6860 b verknüpft); „umstritten“ (29 Planeten in der Liste), Mindestmassen und geschätzte Radien/Massen gekennzeichnet; β Pic und AB Dor getrennt (Gagné et al. 2018); Halo überall ab 180 km/s |v_LSR|; Seitenansicht auf Taste V statt E; ungültige Zustandsdatei stellt den vorherigen Zustand wieder her; DBSCAN-Kommentar und `.gitignore` berichtigt. Unverändert: HD 184010 (DR3-Parallaxe 16,294 mas = 200,2 Lj, außerhalb), 2MASS J0103 AB b (kein Stern im Katalog), HD 41004 A b/B b, Dateien im Paketordner.

Katalog: 72.135 → 73.189 Sterne (ohne Sonne), 1.157 verknüpfte Planeten, 48.989 Sterne mit RV (einschließlich Sonne). Referenzdatei: `tools/reference/gaia_gcns.csv.gz`. Die Dokumentation folgte in Nachtrag 5.

### Nachtrag 5: Dokumentation

Die Dokumentation ist angepasst: `README.md`, `README_GER.txt`, `README_EN.txt`, beide `DETAILS_…tex` (PDF mit LuaLaTeX neu erzeugt, damals je 12 Seiten), `CITATION.cff`, `NOTICE`, `THIRD_PARTY_NOTICES.txt` und die Programmhilfe. Versionsnummer 1.2.0 (Annahme, da sich Katalog und Verfahren ändern).
- Berichtigt: κ = 36,0 km/s/kpc (171 Mio. J.; der Code rechnete schon so), Sonnenhöhe 65,2 Lj, Einheit von k, Haloschwelle, Toomre-Kreise (50 und 180 km/s), Fehlertabelle neu berechnet, Monte-Carlo- und Doppelstern-Beschreibung, Aussage zu Bailer-Jones, Taste V in der Hilfe.
- Zusätzlich gefunden: Die Positionsfehler in der Tabelle der Zeithorizonte passten nicht zur Fehlerformel des Dokuments (z. B. „0,05–0,5 Lj“ statt 0,7–1,7 Lj bei 1 km/s und 0,2–0,5 Mio. J.). „Schutz verifizierter Objekte“ bei Live-Abrufen gibt es im Code nicht. Canopus (310 Lj) stand als Teil des 200-Lj-Katalogs. IK Pegasi: 150,5 statt 154,2 Lj (Parallaxe des Katalogs).
- Preset Gliese 710 auf 1.296.000 J. und ~0,17 Lj gesetzt (bei 1.290.000 J. wäre der Stern noch rund 0,34 Lj entfernt); Notiztext im Katalog entsprechend, auch in `tools/clean_catalog.py`.
- Entfernt: die nicht reproduzierbare Zahl 105.928 und Aussagen, die auf ihr beruhten. Der Abschnitt „Neuerungen in v1.1.0“ der README-Dateien behält die damaligen Zahlen und ist so gekennzeichnet.
- Offen: ESA- und CDS-Abruf, Linux und macOS, Abgleich mit FLAME/GSP-Phot, die Ursache des Unterschieds zu Bailer-Jones bei Gliese 710 sowie der Überschuss von 15 % in den Kegeln zum Galaktischen Zentrum.

### Nachtrag 6: Hertzsprung-Russell-Diagramm

Das HRD der Zwischenfassung v1.2.0 war unterhalb von etwa 3000 K unrealistisch. Ursache war die Korrektur zu F5: Für M_G > 13,35 wurde T_eff allein aus M_G berechnet, sodass 8.558 von 10.877 Gaia-Sternen unter 3000 K auf einer Linie lagen. Die Kante bei 3000 K stammte aus v1.1.0 (Mischung von GSP-Phot- und Farbtemperaturen, Häufung an der GSP-Phot-Grenze). Korrigiert:
- **Photometrie:** Katalog und Live-Abruf enthalten jetzt G, BP, RP, Signal/Rauschen von BP und RP sowie den BP/RP-Flussüberschuss (`gaia_phot`; Referenz `tools/reference/gaia_photometry.csv.gz`, NOIRLab). Alle 72.736 Gaia-Einträge sind abgedeckt.
- **Gütekriterium:** Signal/Rauschen BP ≥ 20, RP ≥ 30; korrigierter Flussüberschuss innerhalb 5 σ (ab G = 18: 10 σ; entfällt für G < 4).
- **Temperatur:** eine Beziehung je Sterntyp (Zwerge: geglättete Tabelle von Pecaut & Mamajek; Riesen: Mucciarelli et al. 2021; Weiße Zwerge: Gentile Fusillo et al. 2021), kein GSP-Phot. G−RP ersetzt ein ungenaues BP−RP bis M_G = 15,2. Ohne einwandfreie Farbe wird T_eff geschätzt, in der Infokarte so gekennzeichnet („≈ …, geschätzt“) und nicht im HRD gezeigt.
- **Bolometrische Korrektur BC_G:** durchgehend M_bol − M_G derselben Tabelle (vorher Sprung bei 4100 K und rund 0,1 mag Abweichung bei G-Sternen).
- **Diagramm:** drei Darstellungen: beobachtet M_G über BP−RP (Vorgabe, 59.854 Sterne), beobachtet M_G über G−RP (65.164), abgeleitet log L über T_eff (63.237). M_V und M_G werden nicht mehr gemischt; Sonne bei M_G = 4,67.

Prüfung: `tests/test_hrd.py` (12 Tests: Streuung, kein Sprung, keine Häufung bei 3000 K, Median gegen Pecaut & Mamajek auf 80 K, BP-Fehler, Katalog-Rundlauf), alle 48 Tests bestanden; Diagramme gerendert und angesehen. Klassen: F 2.015 → 2.192, G 4.087 → 4.076, K 8.191 → 8.299, M 53.168 → 52.891, Rote Riesen 272 → 268; D, L, T, Y unverändert. Doppelsternsuche (Massen geändert): 2.778 → 2.773 Paare. Live-Abruf über NOIRLab getestet; die neuen Spalten von ESA und CDS/VizieR waren mangels Erreichbarkeit ungetestet (Nachprüfung: Nachtrag 7).

Grenzen: Metallizität und Extinktion bleiben unberücksichtigt. Für Zwerge später als etwa M8 liefert die Gaia-Photometrie keine Temperatur; die abgeleitete Hauptreihe endet daher bei M_G ≈ 15,2. Ältere Datensätze ohne Güteangaben (Caches, 100-/150-Lj-Dateien) gelten bis G = 17 als einwandfrei.

### Nachtrag 7: Nachprüfung der Ausweicharchive ESA und CDS/VizieR

Stand: 3. Dezember 2026. Anlass ist der in Nachtrag 6 offene Punkt: Der Live-Abruf fragt seither zusätzliche Photometriespalten ab, deren Namen, Bedeutung und Einheiten bei ESA und CDS/VizieR noch nicht geprüft waren. Katalog und HRD des Pakets sind nicht betroffen, ihre Photometrie stammt vollständig von NOIRLab. Programm und Daten wurden nicht geändert.

**Erreichbarkeit:**
- **ESA:** Der Server ist erreichbar, lehnt Abfragen aber mit HTTP 429 ab (Meldung: Warteschlange anonymer Nutzer mit 50 Aufträgen voll). Sechs weitere Versuche im Abstand von 40 s scheiterten ebenfalls.
- **CDS Straßburg:** Der TAP-Dienst `tapvizier` antwortet nicht. Die Hinweisseite von VizieR (Stand 9. November 2026) nennt einen Cybersicherheitsvorfall, wegen dem Systeme vom Netz genommen wurden.
- **NOIRLab:** Eine erste Abfrage mit den neuen Spalten lieferte nach 77 s 48 Sterne; eine spätere brach nach 90 s ab. Das Programm wartet bis zu 300 s.

**Ergebnis:**

| Frage | ESA | CDS/VizieR |
|---|---|---|
| Spaltennamen vorhanden | ja, alle abgefragten Spalten (Spaltenverzeichnis der Tabelle `gaiadr3.gaia_source`, 154 Spalten) | ja, alle 23 abgefragten Spalten von `I/355/gaiadr3` (Spiegel IDIA und CfA) |
| Bedeutung und Einheit | nicht mit Werten geprüft; gleiche Spaltennamen wie bei NOIRLab | bestätigt durch Spaltenbeschreibung und Wertevergleich |
| Vollständige TAP-Abfrage | offen | offen |

**Wertevergleich VizieR gegen NOIRLab:** Feld der Hyaden (α = 66,75°, δ = +15,87°, Radius 7°, Parallaxe > 16,35 mas), verarbeitet mit der Programmroutine `_gaia_row_to_star`, verglichen mit `tools/reference/gaia_photometry.csv.gz`:

| Spiegel | Zeilen | verglichen | größte Abweichung | andere Güteeinstufung |
|---|---|---|---|---|
| IDIA (Südafrika) | 688 | 671 | 0,0001 mag (Helligkeiten), 0,32 % (Signal/Rauschen), 0,0005 (Flussüberschuss) | 0 |
| CfA (Harvard) | 430 | 421 | 0,0001 mag, 0,32 %, 0,0005 | 0 |

Die übrigen 17 bzw. 9 Zeilen stehen nicht in der Referenzdatei oder haben keine vollständige Photometrie. Die Abweichungen liegen im Rahmen der Rundung. CfA gab für dasselbe Feld 258 Zeilen weniger zurück und ist damit als vollständige Quelle derzeit ungeeignet.

**Andere Server:** Ein Ersatz für die vollständige Abfrage wurde nicht gefunden. Die Spiegel IDIA und CfA lieferten über die geprüfte Schnittstelle (`asu-tsv`) nur bei Suche nach Position oder Gaia-Nummer Daten, nicht bei Suche allein nach der Parallaxe. ARI Heidelberg antwortete mit HTTP 503, AIP Potsdam mit einer Fehlerseite bzw. HTTP 405. GAVO Heidelberg antwortet; die Tabelle `gaia.dr3lite` enthält die Helligkeiten, ihre Güteangaben wurden nicht geprüft. Die Spiegel in Japan, Indien, China und Kanada waren nicht erreichbar.

**Beobachtung zum Gütekriterium (Nachtrag 6):** Proxima Centauri überschreitet die Grenze des Flussüberschusses (5 σ) knapp und fehlt deshalb in beiden beobachteten Diagrammen; im abgeleiteten Diagramm steht der Stern mit Literaturwerten.

**Weiterhin offen:** echter Abruf über die TAP-Dienste von ESA und CDS/VizieR.

### Nachtrag 8: Eingabefelder, (U, V)-Diagramm und Doppelsterntabelle

Stand: 4. Dezember 2026. Anlass sind drei Beobachtungen des Autors aus eigenen Tests der Version v1.2.0. Alle drei wurden im laufenden Programm nachgestellt und korrigiert.
- **Zahlenfelder** (`main_window.py`, `styles.py`, neu `local_space/icons/`): Die Felder übernahmen das Dezimalzeichen der Windows-Einstellung, unabhängig von der Programmsprache. Bei deutscher Windows-Einstellung und englischer Oberfläche wurde etwa die Eingabe „3.5“ für die Toleranz ε der DBSCAN-Suche verworfen. Jetzt werden „.“ und „,“ angenommen, die Anzeige folgt der Programmsprache. Die Auf/Ab-Pfeile aller Zahlenfelder waren kaum sichtbar und sind jetzt deutlich dargestellt. Test: Eingabe „3.5“ und „4,5“ in beiden Sprachen, Klick auf beide Pfeile.
- **(U, V)-Diagramm** (`diagrams.py`): Konturen und Legende kannten nur 6 der 9 Gruppen. β Pictoris und AB Doradus sind ergänzt. Der Halo ist über |v_LSR| ≥ 180 km/s definiert, hat kein Zentrum in (U, V) und liegt außerhalb des Bildausschnitts; die Legende nennt ihn mit diesem Hinweis.
- **Doppelsterntabelle** (`analysis_panel.py`, `i18n.py`): Die Tabelle zeigte höchstens die 600 engsten Paare, ohne Hinweis. Jetzt listet sie alle Paare bis zu einer Sicherheitsgrenze von 50.000; wird diese erreicht, nennt die Statuszeile die Zahl der gelisteten Paare. Mit den Vorgabewerten: 6.054 Paare gelistet, alle in 3D in 0,14 s gezeichnet.
- **Dokumentation:** README-Dateien und Begleitdokumente nannten für die Doppelsternsuche mit Vorgabewerten 2.773 Paare. Diese Zahl gilt bis 150 Lj; die Vorgabe des Programms ist der gesamte Katalog bis 200 Lj mit 6.054 Paaren (ohne Bindungsprüfung 7.116). Berichtigt, PDF neu erzeugt.

Alle 48 Regressionstests laufen weiterhin durch.
