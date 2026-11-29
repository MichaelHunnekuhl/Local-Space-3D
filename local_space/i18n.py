"""Bilingual localization (German default & American English) for Local Space 3D Simulation."""

from __future__ import annotations

from typing import Dict, Tuple

SUPPORTED_LANGUAGES: Tuple[str, ...] = ("de", "en")
_CURRENT_LANGUAGE: str = "de"


def get_language() -> str:
    return _CURRENT_LANGUAGE


def set_language(lang: str) -> str:
    global _CURRENT_LANGUAGE
    code = (lang or "de").strip().lower()
    _CURRENT_LANGUAGE = code if code in SUPPORTED_LANGUAGES else "de"
    return _CURRENT_LANGUAGE


def tr(key: str, **kwargs) -> str:
    table = TRANSLATIONS.get(_CURRENT_LANGUAGE, TRANSLATIONS["de"])
    text = table.get(key)
    if text is None:
        text = TRANSLATIONS["de"].get(key, TRANSLATIONS["en"].get(key, key))
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def fmt_int(value: int) -> str:
    s = f"{int(value):,}"
    return s.replace(",", ".") if _CURRENT_LANGUAGE == "de" else s


def fmt_float(value: float, decimals: int = 1, thousands: bool = False) -> str:
    s = f"{value:,.{decimals}f}" if thousands else f"{value:.{decimals}f}"
    if _CURRENT_LANGUAGE == "de":
        return s.replace(",", "_").replace(".", ",").replace("_", ".")
    return s


def fmt_year(year: float) -> str:
    """Format astronomical epoch year readably (e.g., '2026 n. Chr.', '+27.700 J.', '-70.000 J.')."""
    y = round(float(year))
    if _CURRENT_LANGUAGE == "de":
        if 0 <= y <= 4000:
            return f"{y} n. Chr."
        if y < 0 and y >= -4000:
            return f"{abs(y)} v. Chr."
        sign = "+" if y > 0 else "-"
        return f"{sign}{fmt_int(abs(y))} J."
    else:
        if 0 <= y <= 4000:
            return f"{y} AD"
        if y < 0 and y >= -4000:
            return f"{abs(y)} BC"
        sign = "+" if y > 0 else "-"
        return f"{sign}{fmt_int(abs(y))} yr"


TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "de": {
        "app_name": "Lokale Stellare Umgebung 3D-Simulation",
        "panel_title": "LOKALE UMGEBUNG 3D",
        "panel_subtitle": "{stars} Sterne (≤ {rad} Lj)  •  {rv} mit 3D-RV  •  {exo} Exoplaneten",
        "lang_de": "Deutsch",
        "lang_en": "English (US)",

        # Tabs
        "tab_stars": "Sterne",
        "tab_exo": "Exoplaneten",
        "tab_time": "Zeit",
        "tab_view": "Ansicht",
        "tab_spacemouse": "3D-Maus",

        # Menus
        "menu_file": "&Datei",
        "menu_save_state": "Zustand speichern (JSON)...",
        "menu_load_state": "Zustand laden (JSON)...",
        "menu_screenshot": "3D-Screenshot speichern (PNG)...",
        "menu_record_start": "● MP4-Videoaufzeichnung starten",
        "menu_record_stop": "■ Videoaufzeichnung stoppen ({mm:02d}:{ss:02d})",
        "menu_record_mode": "Video-Aufnahmemodus",
        "menu_open_data": "Daten- & Cache-Ordner öffnen",
        "menu_exit": "Beenden",

        "menu_view": "&Ansicht",
        "menu_cam_reset": "Kamera auf Fokus zurücksetzen",
        "menu_focus_sun": "Fokus auf Sonne setzen",
        "menu_clear_selection": "Auswahl & Hervorhebung aufheben",
        "menu_preset_150": "150-Lj-Übersicht",
        "menu_preset_100": "100-Lj-Übersicht",
        "menu_preset_25": "25-Lj-Sonnenumgebung",
        "menu_preset_50": "50-Lj-Nachbarschaft",
        "menu_preset_top": "Draufsicht (Galaktischer Nordpol)",
        "menu_preset_side": "Seitenansicht (Galaktische Ebene)",
        "menu_toggle_fly": "Flug- / Orbit-Modus umschalten",
        "menu_disp_settings": "Darstellungseinstellungen (Farben & Linien)...",
        "menu_labels": "Sternbeschriftungen anzeigen",
        "menu_grid": "Galaktisches Referenzgitter anzeigen",
        "menu_shells": "Entfernungskugeln (50 / 100 / 150 Lj) anzeigen",
        "menu_stems": "Höhenlinien zur Galaktischen Ebene",
        "menu_trails": "3D-Bewegungsspuren anzeigen",
        "menu_vectors": "3D-Geschwindigkeitsvektoren anzeigen",
        "menu_exo_markers": "Exoplaneten-Sterne markieren",
        "menu_class_symbols": "Klassifizierungssymbole (RG / D ◇ / NS ✦)",
        "menu_hud": "HUD-Einblendungen anzeigen",
        "menu_legend": "Spektralklassen-Legende anzeigen",
        "menu_fullscreen": "Vollbildmodus (Randlos)",
        "btn_exit_fullscreen": "✕ Vollbild verlassen (Esc / F11)",

        "menu_data": "&Sterne && Daten",
        "menu_gaia_expand": "Sternkatalog erweitern (Gaia DR3 & Import)...",
        "menu_exo_sync": "Exoplaneten aktualisieren (NASA Exoplanet Archive)...",
        "menu_filter_exo_only": "Nur Sterne mit bestätigten Exoplaneten",

        "menu_time": "&Zeit",
        "menu_play_pause": "Zeitevolution starten / pausieren",
        "menu_jump_now": "Auf Gegenwart (2026) setzen",
        "menu_jump_j2000": "Auf Epoche J2000.0 setzen",
        "menu_encounters": "Nahe Sternbegegnungen (Presets)",

        "menu_ctrl": "&Steuerung",
        "menu_sm_reconn": "3Dconnexion SpaceMouse neu verbinden",
        "menu_cam_fly": "Freier Flug (6DOF)",
        "menu_cam_orbit": "Orbit um Fokus-Stern",

        "menu_language": "&Sprache / Language",
        "menu_help": "&Hilfe",
        "menu_help_controls": "Steuerung & Programmübersicht...",
        "menu_about": "Über Lokale Stellare Umgebung 3D...",

        # Recording
        "btn_record_idle": "● Video aufnehmen",
        "btn_record_stop": "■ Stopp {mm:02d}:{ss:02d}",
        "btn_record_saving": "Speichert...",
        "tip_record": "Gesamte GUI inklusive 3D-Ansicht & HUD als MP4-Video aufzeichnen (Strg+R)",
        "lbl_record_mode": "Aufnahme:",
        "rec_mode_realtime": "Echtzeit (1:1 Geschwindigkeit)",
        "rec_mode_smooth": "Flüssig 25 FPS (Beschleunigt)",
        "tip_record_mode": "Echtzeit = reale Wiedergabedauer; Flüssig 25 FPS = jeder Frame 1:1 ohne Standbilder.",
        "rec_no_backend": "Kein MP4-Backend gefunden (imageio-ffmpeg erforderlich)",
        "rec_already": "Es läuft bereits eine Videoaufzeichnung.",
        "rec_need_pkg": "Für die MP4-Videoaufzeichnung wird imageio-ffmpeg benötigt.",
        "rec_started": "Videoaufzeichnung gestartet ({w}×{h} @ {fps} FPS, {desc})",
        "rec_no_frames": "Es konnten keine Video-Frames aufgezeichnet werden.",
        "rec_saved": "Video erfolgreich gespeichert: {dest}",
        "rec_save_err": "Fehler beim Speichern des Videos: {err}",
        "rec_cv_err": "OpenCV VideoWriter konnte nicht geöffnet werden.",
        "rec_enc_err": "Fehler beim Video-Encoding: {err}",
        "dlg_rec_unavail": "Videoaufzeichnung nicht verfügbar",
        "dlg_rec_title": "Videoaufzeichnung",
        "dlg_rec_fail": "Die Aufzeichnung konnte nicht abgeschlossen werden.",
        "dlg_rec_save_title": "MP4-Video speichern",
        "dlg_rec_discarded": "Videoaufzeichnung verworfen.",
        "dlg_rec_saved_title": "MP4-Video gespeichert",
        "dlg_rec_saved_msg": "{msg}\n\nGeschriebene Frames: {frames}",
        "dlg_rec_save_err_title": "Speicherfehler",

        # Tab 1: Stars
        "search_star_placeholder": "Stern suchen (Name, HIP, HD, GJ, Gaia, Typ)...",
        "lbl_sort_by": "Sortieren:",
        "sort_distance": "Entfernung (nah → fern)",
        "sort_brightness": "Helligkeit (hell → schwach)",
        "sort_name": "Name (A → Z)",
        "sort_exoplanets": "Exoplaneten (meiste zuerst)",
        "sort_radius": "Radius (groß → klein)",
        "sort_speed": "Raumgeschwindigkeit (schnellste)",
        "chk_exo_only": "Nur Sterne mit Exoplaneten ({n} Sterne)",
        "col_star_name": "Stern",
        "col_star_sp": "Typ",
        "col_star_dist": "Entf. (Lj)",
        "col_star_exo": "Plan.",
        "btn_fly_to_star": "🚀 Zu Stern fliegen",
        "btn_expand_catalog": "🌐 Katalog erweitern (Gaia DR3 / Import)...",
        "grp_star_info": "Stern-Informationen",
        "lbl_star_count_shown": "{shown} von {total} Sternen in Liste",

        # Star Info HTML labels
        "info_no_star": "<i>Kein Stern ausgewählt. Klicken Sie links in die Liste oder direkt auf einen Stern in der 3D-Ansicht.</i>",
        "info_ids": "Katalog-IDs",
        "info_spectral": "Spektraltyp",
        "info_dist_now": "Aktuelle Entfernung",
        "info_dist_j2000": "Entfernung (J2000)",
        "info_mag": "Scheinb. / Abs. Helligkeit",
        "info_phys": "Radius / Masse / Leuchtkraft",
        "info_teff": "Effektivtemperatur",
        "info_pos_gal": "Galaktisch (X, Y, Z)",
        "info_vel_gal": "Raumgeschw. (U, V, W)",
        "info_kinematics": "Eigenbew. / Radialgeschw.",
        "info_rv_missing": "nicht gemessen (0 angenommen)",
        "info_closest": "Nächste Annäherung",
        "info_source": "Datenquelle",
        "info_exo_header": "Bestätigte Exoplaneten ({n})",
        "info_exo_none": "Keine bestätigten Exoplaneten im geladenen Katalog verzeichnet.",

        # Tab 2: Exoplanets
        "search_exo_placeholder": "Exoplanet oder Stern suchen...",
        "chk_exo_habitable": "Nur potenziell habitable Zone (temperiert)",
        "exo_summary_badge": "🪐 {n_pl} bestätigte Exoplaneten um {n_st} Sterne geladen",
        "btn_sync_exo": "🔄 NASA Exoplanet Archive aktualisieren...",
        "col_exo_planet": "Planet",
        "col_exo_host": "Stern",
        "col_exo_dist": "Lj",
        "col_exo_rad": "R (R⊕)",
        "grp_exo_detail": "Planetensystem-Details (Gewählter Stern / Planet)",
        "exo_detail_placeholder": "Wählen Sie einen Exoplaneten oder einen Stern mit Planeten, um Umlaufzeit, Abstand, Radius, Masse, Gleichgewichtstemperatur und Entdeckungsmethode anzuzeigen.",
        "exo_hab_badge": "★ Potenziell habitabel",

        # Tab 3: Time & Evolution
        "grp_epoch": "Simulations-Epoche",
        "lbl_epoch_year": "Jahr:",
        "btn_now": "Heute (2026)",
        "btn_j2000": "J2000.0",
        "cmb_enc_prompt": "— Nahe Sternbegegnungen (Zeit-Preset) —",
        "enc_now": "Gegenwart (2026)",
        "enc_barnard": "Barnards Pfeilstern (+9.800 J., ~3,8 Lj)",
        "enc_alphacen": "Alpha Centauri (+27.700 J., ~3,0 Lj)",
        "enc_ross248": "Ross 248 (+36.000 J., ~3,0 Lj)",
        "enc_gliese445": "Gliese 445 (+44.000 J., ~3,5 Lj)",
        "enc_sirius": "Sirius (+60.000 J., ~7,8 Lj)",
        "enc_scholz": "Scholz' Stern (-70.000 J., ~0,8 Lj Oort-Wolke!)",
        "enc_gliese710": "Gliese 710 (+1.290.000 J., ~0,16 Lj Oort-Wolke!)",

        "grp_anim": "Zeitevolution & Geschwindigkeit",
        "btn_play": "▶ Abspielen",
        "btn_pause": "⏸ Pause",
        "tip_play_rev": "Rückwärts in die Vergangenheit abspielen",
        "tip_step_back": "1 Zeiteinheit zurückspringen",
        "tip_step_fwd": "1 Zeiteinheit vorspringen",
        "lbl_unit": "Einheit:",
        "lbl_factor": "Faktor:",
        "unit_yr": "Jahre / s",
        "unit_100yr": "Jahrhunderte / s",
        "unit_kyr": "Jahrtausende (kyr) / s",
        "unit_10kyr": "10.000 Jahre / s",
        "unit_100kyr": "100.000 Jahre / s",
        "lbl_kin_mode": "Dynamik:",
        "kin_linear": "Linear (Exakte 3D-Raumbewegung)",
        "kin_epicyclic": "Galaktisches Potenzial (Epizykel + Z-Oszillation)",
        "spd_fwd": "Richtung: Vorwärts (Zukunft) — {val} {unit}",
        "spd_rev": "Richtung: Rückwärts (Vergangenheit) — {val} {unit}",

        "grp_trails": "3D-Bewegungsspuren & Vektoren",
        "chk_show_trails": "3D-Spuren anzeigen",
        "lbl_trail_scope": "Spuren für:",
        "trail_scope_sel": "Nur ausgewählter Stern",
        "trail_scope_bright": "Bekannte & helle Nachbarn (~60 Sterne)",
        "trail_scope_exo": "Alle Exoplaneten-Sterne",
        "lbl_trail_span": "Spur-Zeitspanne (± kyr):",
        "chk_show_vectors": "3D-Geschwindigkeitsvektoren",

        "grp_range": "Zeitraum & Loop-Animation",
        "chk_use_range": "Animation auf Zeitraum begrenzen",
        "lbl_start": "Start (Jahr):",
        "lbl_end": "Ende (Jahr):",
        "chk_loop_range": "Endlos wiederholen (Loop)",
        "btn_start_range": "Zeitraum-Animation starten",

        # Tab 4: View
        "grp_nav_lang": "Sprache & Navigation",
        "lbl_language": "Sprache:",
        "lbl_cam_mode": "Steuerung:",
        "cam_mode_fly": "Freier Flug (6DOF)",
        "cam_mode_orbit": "Orbit um Fokus-Stern",
        "lbl_fly_speed": "Fluggeschwindigkeit:",
        "lbl_mouse_zoom": "Maus-Zoomstärke:",
        "grp_star_vis": "Sterndarstellung & Filter",
        "lbl_size_mode": "Größen-Maßstab:",
        "size_mode_radius": "Physikalischer Radius (R / R☉)",
        "size_mode_lum": "Leuchtkraft / Abs. Helligkeit (M)",
        "lbl_star_size": "Sterngröße:",
        "lbl_star_glow": "Korona / Leuchtkraft:",
        "lbl_max_dist": "Anzeigeradius:",
        "lbl_max_mag": "Grenzgröße (mag):",
        "grp_spectral_filter": "Spektralklassen-Filter",
        "spec_rg": "RG (Rote Riesen)",
        "spec_d": "◇ D (Weiße Zwerge)",
        "spec_ns": "✦ NS (Neutronensterne)",
        "cls_label_rg": "Roter Riese",
        "cls_label_d": "◇ Weißer Zwerg",
        "cls_label_ns": "✦ Neutronenstern",
        "cls_label_bd": "Brauner Zwerg",
        "grp_overlays": "Einblendungen & Orientierung",
        "chk_grid": "Galaktisches Referenzgitter (XZ-Ebene)",
        "grp_grid_settings": "Galaktisches Gitter (Abstände && Fläche)",
        "lbl_grid_radial": "Kreisabstand (Lj):",
        "lbl_grid_angle": "Winkelabstand (°):",
        "lbl_grid_surface_trans": "Flächen-Transparenz:",
        "lbl_grid_surface_color": "Flächenfarbe:",
        "chk_shells": "Entfernungskugeln (50 / 100 / 150+ Lj)",
        "chk_stems": "Höhenlinien zur Galaktischen Ebene",
        "chk_labels": "Sternbeschriftungen",
        "chk_class_symbols": "Klassifizierungssymbole (RG / D ◇ / NS ✦)",
        "chk_exo_rings": "Exoplaneten-Sterne hervorheben (Ringe)",
        "chk_exo_orbits": "Exoplaneten-Orbits im Nahbereich (schematisch)",
        "chk_bg_sky": "Tiefer Hintergrund-Sternenhimmel",
        "chk_hud": "HUD-Info-Einblendung",
        "chk_legend": "Spektralklassen-Legende (Farbe & Größe)",
        "btn_disp_settings": "Darstellungseinstellungen (Farben & Linien)...",
        "grp_cam_presets": "Kamera-Ansichten",
        "btn_cam_150": "150-Lj-Übersicht",
        "btn_cam_100": "100-Lj-Übersicht",
        "btn_cam_25": "25-Lj-Nahbereich",
        "btn_cam_top": "Gal. Nordpol",
        "btn_cam_side": "Gal. Ebene",

        # Tab 5: SpaceMouse
        "grp_sm_conn": "3Dconnexion SpaceMouse Status",
        "chk_sm_enabled": "3D-Maus aktivieren",
        "btn_sm_reconn": "Neu verbinden",
        "grp_sm_cfg": "Achsen & Empfindlichkeit",
        "lbl_mode": "Modus:",
        "sm_mode_fly": "Freier Flug (6DOF Raumflug)",
        "sm_mode_orbit": "Orbit (Um Fokus-Stern kreisen)",
        "lbl_sm_zoom_axis": "Zoom-Achse:",
        "sm_zoom_vertical": "Vertikal (Ziehen/Drücken = Zoom)",
        "sm_zoom_depth": "Tiefe (Vor/Zurück = Zoom)",
        "lbl_sm_cable": "Kabel-Richtung:",
        "sm_cable_toward": "Kabel zum Benutzer",
        "sm_cable_away": "Kabel vom Benutzer weg",
        "lbl_sm_rot": "Rotation:",
        "lbl_sm_zoom": "Zoom / Schub:",
        "lbl_sm_pan": "Flug / Verschieben:",
        "lbl_sm_dz": "Totzone:",
        "grp_sm_opt": "Optionen",
        "chk_sm_dom": "Dominante Achse (nur stärkste Achse)",
        "chk_sm_hor": "Horizont fixieren (kein Rollen)",
        "chk_sm_iz": "Vorwärts / Zoom invertieren",
        "chk_sm_ir": "Rotation invertieren",
        "chk_sm_ip": "Verschieben / Strafe invertieren",
        "grp_sm_tel": "Live-6DOF-Telemetrie",
        "tel_tx": "TX (Links/Rechts):",
        "tel_ty": "TY (Vor/Zurück):",
        "tel_tz": "TZ (Hoch/Runter):",
        "tel_rx": "RX (Nicken):",
        "tel_ry": "RY (Rollen):",
        "tel_rz": "RZ (Gieren):",
        "grp_mouse_help": "Maus- & Tastatursteuerung",
        "lbl_mouse_help": (
            "• <b>Freier Flug (F):</b> Linke Maustaste ziehen = Blickrichtung steuern<br>"
            "• <b>Mausrad:</b> Vorwärts / rückwärts fliegen (Orbit: Zoom)<br>"
            "• <b>Rechte Maustaste / Umschalt+Links:</b> Seitwärts/vertikal schweben (Strafe)<br>"
            "• <b>W / A / S / D + Q / E:</b> Sanfter 3D-Raumflug (Umschalt = Turbo)<br>"
            "• <b>Linksklick auf Stern:</b> Stern auswählen & Daten/Exoplaneten abrufen<br>"
            "• <b>Doppelklick auf Stern:</b> Direkt zum Stern fliegen (Fokus)"
        ),
        "sm_init": "Initialisiere hidapi.dll...",
        "sm_dll_loaded_word": "geladen",
        "sm_dll_missing": "hidapi.dll nicht gefunden in {dir}",
        "sm_hid_init_fail": "hid_init() fehlgeschlagen.",
        "sm_dll_ready": "hidapi.dll ({ver}) bereit — suche 3D-Maus...",
        "sm_dll_load_err": "Fehler beim Laden von hidapi.dll: {err}",
        "sm_init_err": "SpaceMouse-Initialisierungsfehler: {err}",
        "sm_connected": "Verbunden: {name}",
        "sm_not_found": "Keine 3Dconnexion SpaceMouse erkannt (hidapi{ver} bereit).",
        "sm_disconnected": "3D-Maus getrennt — suche erneut...",

        # Status bar & HUD
        "status_epoch": "Epoche: {ep}",
        "status_focus": "Fokus: {name} ({dist} Lj)",
        "status_visible": "Sichtbar: {vis} / {tot} Sterne",
        "status_fps": "FPS: {fps}",
        "status_sm_search": "3D-Maus: Suche...",
        "status_sm_conn": "3D-Maus: {name}",
        "status_sm_disc": "3D-Maus: Nicht verbunden (Standardmaus aktiv)",

        "hud_anim": "▶ LÄUFT",
        "hud_paused": "⏸ PAUSIERT",
        "hud_speed": "Tempo: {speed}",
        "hud_focus": "Fokus: {name}",
        "hud_stars": "{vis} Sterne (≤ {rad} Lj)",
        "hud_cam_pos": "Kamera: {dist} Lj von Sonne  |  {mode}",
        "hud_sm_active": "3D-Maus aktiv: {name}   (F = Flug/Orbit, R = Reset, Doppelklick = Anfliegen)",
        "hud_mouse_hint": "Maus: Links=Steuern/Drehen, Rad=Fliegen/Zoom, Rechts=Strafe, W/A/S/D=Flug, Klick=Sterninfo",
        "legend_title": "Spektralklassen & Symbole (Farbe & Größe)",

        # Dialogs
        "dlg_gaia_title": "Sternkatalog erweitern (Gaia DR3 / SIMBAD / Import)",
        "dlg_gaia_info": (
            "Laden Sie zusätzliche Sterne direkt aus dem offiziellen <b>ESA Gaia DR3</b> Archiv "
            "(z. B. Erweiterung über 100 Lj hinaus bis 500 Lj), suchen Sie gezielt einzelne Sterne "
            "per Name/ID oder importieren Sie eigene CSV/JSON-Sternkataloge."
        ),
        "grp_gaia_batch": "Gaia DR3 Erweiterungs-Abruf (TAP ADQL)",
        "lbl_gaia_radius": "Max. Entfernung (Lj):",
        "lbl_gaia_mag": "Max. Helligkeit (Gaia G mag):",
        "lbl_gaia_rows": "Max. Sternanzahl:",
        "chk_gaia_rv": "Nur Sterne mit gemessener Radialgeschwindigkeit (exakte 3D-Kinematik)",
        "btn_gaia_fetch": "⬇ Von Gaia DR3 herunterladen & einbinden",
        "btn_gaia_reset": "Gaia-Cache zurücksetzen (Standard 150 Lj)",
        "grp_single_star": "Einzelnen Stern nachladen (SIMBAD / Gaia DR3)",
        "txt_single_ph": "z. B. Betelgeuse, Rigel, HD 189733, HIP 70890, Gaia DR3 ...",
        "btn_single_fetch": "Suchen & Hinzufügen",
        "grp_local_import": "Lokalen Sternkatalog importieren (CSV / JSON / HYG / Gaia)",
        "btn_import_file": "📂 Datei auswählen & importieren...",
        "dlg_exo_title": "NASA Exoplanet Archive synchronisieren",
        "dlg_exo_info": (
            "Lädt alle bestätigten Exoplaneten (Tabelle <code>pscomppars</code>) vom "
            "<b>NASA Exoplanet Archive</b> herunter und verknüpft sie automatisch mit den geladenen Sternen."
        ),
        "lbl_exo_radius": "Abruf-Radius (Lj):",
        "btn_exo_start": "⬇ Bestätigte Exoplaneten herunterladen",
        "dlg_disp_title": "Darstellungseinstellungen (Farben & Linienstärken)",
        "btn_close": "Schließen",
        "btn_apply": "Übernehmen",
        "btn_defaults": "Standardwerte",
        "btn_save_profile": "Profil speichern...",
        "btn_load_profile": "Profil laden...",
        "dlg_help_title": "Hilfe & Steuerung — Lokale Stellare Umgebung 3D",
        "dlg_about_title": "Über {app}",
        "dlg_shot_title": "3D-Screenshot speichern",
        "dlg_shot_saved": "Screenshot gespeichert: {path}",
        "msg_notice": "Hinweis",
        "msg_error": "Fehler",
        "msg_done": "Fertig",
        "msg_open_dir_err": "Ordner konnte nicht geöffnet werden: {err}",
    },
    "en": {
        "app_name": "Local Stellar Neighborhood 3D Simulation",
        "panel_title": "LOCAL SPACE 3D",
        "panel_subtitle": "{stars} stars (≤ {rad} ly)  •  {rv} with 3D RV  •  {exo} exoplanets",
        "lang_de": "Deutsch",
        "lang_en": "English (US)",

        # Tabs
        "tab_stars": "Stars",
        "tab_exo": "Exoplanets",
        "tab_time": "Time",
        "tab_view": "View",
        "tab_spacemouse": "3D Mouse",

        # Menus
        "menu_file": "&File",
        "menu_save_state": "Save State (JSON)...",
        "menu_load_state": "Load State (JSON)...",
        "menu_screenshot": "Save 3D Screenshot (PNG)...",
        "menu_record_start": "● Start MP4 Video Recording",
        "menu_record_stop": "■ Stop Video Recording ({mm:02d}:{ss:02d})",
        "menu_record_mode": "Video Recording Mode",
        "menu_open_data": "Open Data & Cache Folder",
        "menu_exit": "Exit",

        "menu_view": "&View",
        "menu_cam_reset": "Reset Camera to Focus",
        "menu_focus_sun": "Set Focus to Sun",
        "menu_clear_selection": "Clear Selection & Highlight",
        "menu_preset_150": "150 ly Overview",
        "menu_preset_100": "100 ly Overview",
        "menu_preset_25": "25 ly Solar Neighborhood",
        "menu_preset_50": "50 ly Region",
        "menu_preset_top": "Top View (North Galactic Pole)",
        "menu_preset_side": "Side View (Galactic Plane)",
        "menu_toggle_fly": "Toggle Flight / Orbit Mode",
        "menu_disp_settings": "Display Settings (Colors & Lines)...",
        "menu_labels": "Show Star Labels",
        "menu_grid": "Show Galactic Reference Grid",
        "menu_shells": "Show Distance Shells (50 / 100 / 150 ly)",
        "menu_stems": "Height Stems to Galactic Plane",
        "menu_trails": "Show 3D Motion Trails",
        "menu_vectors": "Show 3D Velocity Vectors",
        "menu_exo_markers": "Highlight Exoplanet Host Stars",
        "menu_class_symbols": "Classification Symbols (RG / D ◇ / NS ✦)",
        "menu_hud": "Show HUD Overlay",
        "menu_legend": "Show Spectral Class Legend",
        "menu_fullscreen": "Fullscreen Mode (Borderless)",
        "btn_exit_fullscreen": "✕ Exit Fullscreen (Esc / F11)",

        "menu_data": "&Stars && Data",
        "menu_gaia_expand": "Expand Star Catalog (Gaia DR3 & Import)...",
        "menu_exo_sync": "Update Exoplanets (NASA Exoplanet Archive)...",
        "menu_filter_exo_only": "Show Only Exoplanet Host Stars",

        "menu_time": "&Time",
        "menu_play_pause": "Play / Pause Time Evolution",
        "menu_jump_now": "Set to Present (2026)",
        "menu_jump_j2000": "Set to Epoch J2000.0",
        "menu_encounters": "Close Stellar Encounters (Presets)",

        "menu_ctrl": "&Controls",
        "menu_sm_reconn": "Reconnect 3Dconnexion SpaceMouse",
        "menu_cam_fly": "Free Flight (6DOF)",
        "menu_cam_orbit": "Orbit Around Focus Star",

        "menu_language": "&Language / Sprache",
        "menu_help": "&Help",
        "menu_help_controls": "Controls & Program Overview...",
        "menu_about": "About Local Space 3D...",

        # Recording
        "btn_record_idle": "● Record Video",
        "btn_record_stop": "■ Stop {mm:02d}:{ss:02d}",
        "btn_record_saving": "Saving...",
        "tip_record": "Record the entire GUI including 3D viewport & HUD as an MP4 video (Ctrl+R)",
        "lbl_record_mode": "Record:",
        "rec_mode_realtime": "Real-time (1:1 Speed)",
        "rec_mode_smooth": "Smooth 25 FPS (Accelerated)",
        "tip_record_mode": "Real-time matches wall-clock duration; Smooth 25 FPS writes every frame 1:1.",
        "rec_no_backend": "No MP4 backend found (imageio-ffmpeg required)",
        "rec_already": "Video recording is already active.",
        "rec_need_pkg": "imageio-ffmpeg is required for MP4 video recording.",
        "rec_started": "Video recording started ({w}×{h} @ {fps} FPS, {desc})",
        "rec_no_frames": "No video frames were captured.",
        "rec_saved": "Video saved successfully: {dest}",
        "rec_save_err": "Failed to save video: {err}",
        "rec_cv_err": "Could not open OpenCV VideoWriter.",
        "rec_enc_err": "Video encoding error: {err}",
        "dlg_rec_unavail": "Video Recording Unavailable",
        "dlg_rec_title": "Video Recording",
        "dlg_rec_fail": "Recording could not be finalized.",
        "dlg_rec_save_title": "Save MP4 Video",
        "dlg_rec_discarded": "Video recording discarded.",
        "dlg_rec_saved_title": "MP4 Video Saved",
        "dlg_rec_saved_msg": "{msg}\n\nFrames written: {frames}",
        "dlg_rec_save_err_title": "Save Error",

        # Tab 1: Stars
        "search_star_placeholder": "Search star (Name, HIP, HD, GJ, Gaia, Type)...",
        "lbl_sort_by": "Sort by:",
        "sort_distance": "Distance (nearest first)",
        "sort_brightness": "Brightness (brightest first)",
        "sort_name": "Name (A → Z)",
        "sort_exoplanets": "Exoplanets (most first)",
        "sort_radius": "Radius (largest first)",
        "sort_speed": "Space Velocity (fastest)",
        "chk_exo_only": "Only exoplanet hosts ({n} stars)",
        "col_star_name": "Star",
        "col_star_sp": "Type",
        "col_star_dist": "Dist (ly)",
        "col_star_exo": "Pl.",
        "btn_fly_to_star": "🚀 Fly to Star",
        "btn_expand_catalog": "🌐 Expand Catalog (Gaia DR3 / Import)...",
        "grp_star_info": "Star Information",
        "lbl_star_count_shown": "{shown} of {total} stars listed",

        # Star Info HTML
        "info_no_star": "<i>No star selected. Click a star in the list or directly in the 3D viewport.</i>",
        "info_ids": "Catalog IDs",
        "info_spectral": "Spectral Type",
        "info_dist_now": "Current Distance",
        "info_dist_j2000": "Distance (J2000)",
        "info_mag": "App. / Abs. Magnitude",
        "info_phys": "Radius / Mass / Luminosity",
        "info_teff": "Effective Temp.",
        "info_pos_gal": "Galactic (X, Y, Z)",
        "info_vel_gal": "Space Vel. (U, V, W)",
        "info_kinematics": "Proper Motion / Radial Vel.",
        "info_rv_missing": "not measured (0 assumed)",
        "info_closest": "Closest Approach",
        "info_source": "Data Source",
        "info_exo_header": "Confirmed Exoplanets ({n})",
        "info_exo_none": "No confirmed exoplanets listed in the loaded catalog.",

        # Tab 2: Exoplanets
        "search_exo_placeholder": "Search exoplanet or host star...",
        "chk_exo_habitable": "Potentially habitable zone only (temperate)",
        "exo_summary_badge": "🪐 {n_pl} confirmed exoplanets around {n_st} stars loaded",
        "btn_sync_exo": "🔄 Update NASA Exoplanet Archive...",
        "col_exo_planet": "Planet",
        "col_exo_host": "Host Star",
        "col_exo_dist": "ly",
        "col_exo_rad": "R (R⊕)",
        "grp_exo_detail": "Planetary System Details (Selected Star / Planet)",
        "exo_detail_placeholder": "Select an exoplanet or host star to inspect orbital period, semi-major axis, radius, mass, equilibrium temperature, and discovery method.",
        "exo_hab_badge": "★ Potentially Habitable",

        # Tab 3: Time & Evolution
        "grp_epoch": "Simulation Epoch",
        "lbl_epoch_year": "Year:",
        "btn_now": "Present (2026)",
        "btn_j2000": "J2000.0",
        "cmb_enc_prompt": "— Close Stellar Encounters (Time Preset) —",
        "enc_now": "Present (2026)",
        "enc_barnard": "Barnard's Star (+9,800 yr, ~3.8 ly)",
        "enc_alphacen": "Alpha Centauri (+27,700 yr, ~3.0 ly)",
        "enc_ross248": "Ross 248 (+36,000 yr, ~3.0 ly)",
        "enc_gliese445": "Gliese 445 (+44,000 yr, ~3.5 ly)",
        "enc_sirius": "Sirius (+60,000 yr, ~7.8 ly)",
        "enc_scholz": "Scholz's Star (-70,000 yr, ~0.8 ly Oort Cloud!)",
        "enc_gliese710": "Gliese 710 (+1,290,000 yr, ~0.16 ly Oort Cloud!)",

        "grp_anim": "Time Evolution & Speed",
        "btn_play": "▶ Play",
        "btn_pause": "⏸ Pause",
        "tip_play_rev": "Play backward into the past",
        "tip_step_back": "Step backward by 1 time unit",
        "tip_step_fwd": "Step forward by 1 time unit",
        "lbl_unit": "Unit:",
        "lbl_factor": "Factor:",
        "unit_yr": "Years / s",
        "unit_100yr": "Centuries / s",
        "unit_kyr": "Millennia (kyr) / s",
        "unit_10kyr": "10,000 yr / s",
        "unit_100kyr": "100,000 yr / s",
        "lbl_kin_mode": "Dynamics:",
        "kin_linear": "Linear (Exact 3D Space Velocity)",
        "kin_epicyclic": "Galactic Potential (Epicyclic + Vertical Osc.)",
        "spd_fwd": "Direction: Forward (Future) — {val} {unit}",
        "spd_rev": "Direction: Backward (Past) — {val} {unit}",

        "grp_trails": "3D Motion Trails & Vectors",
        "chk_show_trails": "Show 3D Motion Trails",
        "lbl_trail_scope": "Trails for:",
        "trail_scope_sel": "Selected star only",
        "trail_scope_bright": "Famous & bright neighbors (~60 stars)",
        "trail_scope_exo": "All exoplanet host stars",
        "lbl_trail_span": "Trail span (± kyr):",
        "chk_show_vectors": "3D Velocity Vectors",

        "grp_range": "Time Range & Loop Animation",
        "chk_use_range": "Limit animation to time range",
        "lbl_start": "Start (Year):",
        "lbl_end": "End (Year):",
        "chk_loop_range": "Loop continuously",
        "btn_start_range": "Start Range Animation",

        # Tab 4: View
        "grp_nav_lang": "Language & Navigation",
        "lbl_language": "Language:",
        "lbl_cam_mode": "Control:",
        "cam_mode_fly": "Free Flight (6DOF)",
        "cam_mode_orbit": "Orbit Around Focus Star",
        "lbl_fly_speed": "Flight Speed:",
        "lbl_mouse_zoom": "Mouse Zoom Strength:",
        "grp_star_vis": "Star Rendering & Filters",
        "lbl_size_mode": "Size Scale:",
        "size_mode_radius": "Physical Radius (R / R☉)",
        "size_mode_lum": "Luminosity / Abs. Magnitude (M)",
        "lbl_star_size": "Star Size:",
        "lbl_star_glow": "Corona / Glow:",
        "lbl_max_dist": "Display Radius:",
        "lbl_max_mag": "Mag. Limit:",
        "grp_spectral_filter": "Spectral Class Filter",
        "spec_rg": "RG (Red Giants)",
        "spec_d": "◇ D (White Dwarfs)",
        "spec_ns": "✦ NS (Neutron Stars)",
        "cls_label_rg": "Red Giant",
        "cls_label_d": "◇ White Dwarf",
        "cls_label_ns": "✦ Neutron Star",
        "cls_label_bd": "Brown Dwarf",
        "grp_overlays": "Overlays & Orientation",
        "chk_grid": "Galactic Reference Grid (XZ Plane)",
        "grp_grid_settings": "Galactic Grid (Spacing && Surface)",
        "lbl_grid_radial": "Ring spacing (ly):",
        "lbl_grid_angle": "Angle spacing (°):",
        "lbl_grid_surface_trans": "Surface transparency:",
        "lbl_grid_surface_color": "Surface color:",
        "chk_shells": "Distance Shells (50 / 100 / 150+ ly)",
        "chk_stems": "Height Stems to Galactic Plane",
        "chk_labels": "Star Labels",
        "chk_class_symbols": "Classification Symbols (RG / D ◇ / NS ✦)",
        "chk_exo_rings": "Highlight Exoplanet Host Stars (Rings)",
        "chk_exo_orbits": "Exoplanet Orbits Close-Up (Schematic)",
        "chk_bg_sky": "Deep Background Starfield",
        "chk_hud": "HUD Info Overlay",
        "chk_legend": "Spectral Class Legend (Color & Size)",
        "btn_disp_settings": "Display Settings (Colors & Lines)...",
        "grp_cam_presets": "Camera Presets",
        "btn_cam_150": "150 ly Overview",
        "btn_cam_100": "100 ly Overview",
        "btn_cam_25": "25 ly Close-Up",
        "btn_cam_top": "Gal. North Pole",
        "btn_cam_side": "Gal. Plane",

        # Tab 5: SpaceMouse
        "grp_sm_conn": "3Dconnexion SpaceMouse Status",
        "chk_sm_enabled": "Enable 3D Mouse",
        "btn_sm_reconn": "Reconnect",
        "grp_sm_cfg": "Axes & Sensitivity",
        "lbl_mode": "Mode:",
        "sm_mode_fly": "Free Flight (6DOF Space Flight)",
        "sm_mode_orbit": "Orbit (Around Focus Star)",
        "lbl_sm_zoom_axis": "Zoom Axis:",
        "sm_zoom_vertical": "Vertical (Pull/Push = Zoom)",
        "sm_zoom_depth": "Depth (Forward/Back = Zoom)",
        "lbl_sm_cable": "Cable Direction:",
        "sm_cable_toward": "Cable toward user",
        "sm_cable_away": "Cable away from user",
        "lbl_sm_rot": "Rotation:",
        "lbl_sm_zoom": "Zoom / Thrust:",
        "lbl_sm_pan": "Flight / Pan:",
        "lbl_sm_dz": "Deadzone:",
        "grp_sm_opt": "Options",
        "chk_sm_dom": "Dominant axis (strongest axis only)",
        "chk_sm_hor": "Lock horizon (no roll)",
        "chk_sm_iz": "Invert forward / zoom",
        "chk_sm_ir": "Invert rotation",
        "chk_sm_ip": "Invert pan / strafe",
        "grp_sm_tel": "Live 6DOF Telemetry",
        "tel_tx": "TX (Left/Right):",
        "tel_ty": "TY (Fwd/Back):",
        "tel_tz": "TZ (Up/Down):",
        "tel_rx": "RX (Pitch):",
        "tel_ry": "RY (Roll):",
        "tel_rz": "RZ (Yaw):",
        "grp_mouse_help": "Mouse & Keyboard Controls",
        "lbl_mouse_help": (
            "• <b>Free Flight (F):</b> Left-drag = steer look direction<br>"
            "• <b>Mouse wheel:</b> Fly forward / backward (Orbit: zoom)<br>"
            "• <b>Right-drag / Shift+Left:</b> Strafe / pan laterally & vertically<br>"
            "• <b>W / A / S / D + Q / E:</b> Smooth 3D thrusters (Shift = boost)<br>"
            "• <b>Left-click star:</b> Select star & view info / exoplanets<br>"
            "• <b>Double-click star:</b> Warp smoothly to star (focus)"
        ),
        "sm_init": "Initializing hidapi.dll...",
        "sm_dll_loaded_word": "loaded",
        "sm_dll_missing": "hidapi.dll not found in {dir}",
        "sm_hid_init_fail": "hid_init() failed.",
        "sm_dll_ready": "hidapi.dll ({ver}) ready — searching for 3D mouse...",
        "sm_dll_load_err": "Failed to load hidapi.dll: {err}",
        "sm_init_err": "SpaceMouse initialization error: {err}",
        "sm_connected": "Connected: {name}",
        "sm_not_found": "No 3Dconnexion SpaceMouse detected (hidapi{ver} ready).",
        "sm_disconnected": "3D mouse disconnected — searching again...",

        # Status bar & HUD
        "status_epoch": "Epoch: {ep}",
        "status_focus": "Focus: {name} ({dist} ly)",
        "status_visible": "Visible: {vis} / {tot} stars",
        "status_fps": "FPS: {fps}",
        "status_sm_search": "3D Mouse: Searching...",
        "status_sm_conn": "3D Mouse: {name}",
        "status_sm_disc": "3D Mouse: Not connected (Standard mouse active)",

        "hud_anim": "▶ PLAYING",
        "hud_paused": "⏸ PAUSED",
        "hud_speed": "Speed: {speed}",
        "hud_focus": "Focus: {name}",
        "hud_stars": "{vis} stars (≤ {rad} ly)",
        "hud_cam_pos": "Camera: {dist} ly from Sun  |  {mode}",
        "hud_sm_active": "3D Mouse active: {name}   (F = Fly/Orbit, R = Reset, Double-click = Warp)",
        "hud_mouse_hint": "Mouse: Left=Steer/Orbit, Wheel=Fly/Zoom, Right=Strafe, W/A/S/D=Fly, Click=Star Info",
        "legend_title": "Spectral Classes & Symbols (Color & Size)",

        # Dialogs
        "dlg_gaia_title": "Expand Star Catalog (Gaia DR3 / SIMBAD / Import)",
        "dlg_gaia_info": (
            "Download additional stars directly from official <b>ESA Gaia DR3</b> archives "
            "(e.g. expand beyond 100 ly up to 500 ly), look up individual stars by name/ID, "
            "or import custom CSV/JSON star catalogs."
        ),
        "grp_gaia_batch": "Gaia DR3 Catalog Expansion (TAP ADQL)",
        "lbl_gaia_radius": "Max Distance (ly):",
        "lbl_gaia_mag": "Max Magnitude (Gaia G mag):",
        "lbl_gaia_rows": "Max Star Count:",
        "chk_gaia_rv": "Only stars with measured radial velocity (exact 3D kinematics)",
        "btn_gaia_fetch": "⬇ Download from Gaia DR3 & Merge",
        "btn_gaia_reset": "Reset Gaia Cache (Default 150 ly)",
        "grp_single_star": "Add Single Star (SIMBAD / Gaia DR3)",
        "txt_single_ph": "e.g. Betelgeuse, Rigel, HD 189733, HIP 70890, Gaia DR3 ...",
        "btn_single_fetch": "Lookup & Add",
        "grp_local_import": "Import Local Star Catalog (CSV / JSON / HYG / Gaia)",
        "btn_import_file": "📂 Choose File & Import...",
        "dlg_exo_title": "Sync NASA Exoplanet Archive",
        "dlg_exo_info": (
            "Downloads all confirmed exoplanets (table <code>pscomppars</code>) from the "
            "<b>NASA Exoplanet Archive</b> and links them automatically to loaded stars."
        ),
        "lbl_exo_radius": "Fetch Radius (ly):",
        "btn_exo_start": "⬇ Download Confirmed Exoplanets",
        "dlg_disp_title": "Display Settings (Colors & Line Widths)",
        "btn_close": "Close",
        "btn_apply": "Apply",
        "btn_defaults": "Defaults",
        "btn_save_profile": "Save Profile...",
        "btn_load_profile": "Load Profile...",
        "dlg_help_title": "Help & Controls — Local Space 3D Simulation",
        "dlg_about_title": "About {app}",
        "dlg_shot_title": "Save 3D Screenshot",
        "dlg_shot_saved": "Screenshot saved: {path}",
        "msg_notice": "Notice",
        "msg_error": "Error",
        "msg_done": "Done",
        "msg_open_dir_err": "Could not open folder: {err}",
    },
}
