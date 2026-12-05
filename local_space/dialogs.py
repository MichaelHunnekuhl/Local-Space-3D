"""Dialogs for Gaia DR3 catalog expansion, NASA Exoplanet Archive sync, Display Settings, and Help."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QTextBrowser,
    QVBoxLayout,
)

from .catalog import LocalSpaceCatalog
from .fetchers import (
    fetch_gaia_dr3_stars,
    fetch_nasa_exoplanets,
    fetch_single_star_by_name,
    import_stars_from_file,
)
from .i18n import fmt_int, get_language, tr
from .visual_settings import GRID_ANGLE_DIVISORS, VisualSettings, rgb_to_hex


class _GaiaFetchWorker(QThread):
    status_msg = Signal(str)
    finished_ok = Signal(list)
    failed = Signal(str)

    def __init__(self, max_dist_ly: float, max_mag: float, only_rv: bool, max_rows: int) -> None:
        super().__init__()
        self.max_dist_ly = max_dist_ly
        self.max_mag = max_mag
        self.only_rv = only_rv
        self.max_rows = max_rows
        self.info: Dict = {}

    def run(self) -> None:
        try:
            stars = fetch_gaia_dr3_stars(
                max_distance_ly=self.max_dist_ly,
                max_mag_g=self.max_mag,
                only_with_rv=self.only_rv,
                max_rows=self.max_rows,
                progress_cb=lambda m: self.status_msg.emit(m),
                info=self.info,
            )
            self.finished_ok.emit(stars)
        except Exception as exc:
            self.failed.emit(str(exc))


class _SingleStarWorker(QThread):
    finished_star = Signal(object)
    failed = Signal(str)

    def __init__(self, query: str) -> None:
        super().__init__()
        self.query = query
        self.info: Dict = {}

    def run(self) -> None:
        try:
            star = fetch_single_star_by_name(self.query, info=self.info)
            self.finished_star.emit(star)
        except Exception as exc:
            self.failed.emit(str(exc))


class _ExoSyncWorker(QThread):
    status_msg = Signal(str)
    finished_ok = Signal(list)
    failed = Signal(str)

    def __init__(self, max_dist_ly: float) -> None:
        super().__init__()
        self.max_dist_ly = max_dist_ly

    def run(self) -> None:
        try:
            records = fetch_nasa_exoplanets(
                max_distance_ly=self.max_dist_ly,
                progress_cb=lambda m: self.status_msg.emit(m),
            )
            self.finished_ok.emit(records)
        except Exception as exc:
            self.failed.emit(str(exc))


class GaiaCatalogDialog(QDialog):
    """Expand star catalog via official Gaia DR3 TAP archives, SIMBAD lookup, or local CSV/JSON import."""

    catalog_updated = Signal(str)  # optional star_id to focus, or ""

    def __init__(self, catalog: LocalSpaceCatalog, parent=None) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self._worker: Optional[QThread] = None

        self.setWindowTitle(tr("dlg_gaia_title"))
        self.resize(650, 560)

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        lbl_info = QLabel(tr("dlg_gaia_info"))
        lbl_info.setWordWrap(True)
        lay.addWidget(lbl_info)

        # --- 1. Gaia DR3 Batch Expansion ---
        grp_gaia = QGroupBox(tr("grp_gaia_batch"))
        f_g = QFormLayout(grp_gaia)

        self.spn_radius = QDoubleSpinBox()
        self.spn_radius.setRange(20.0, 1000.0)
        self.spn_radius.setSingleStep(25.0)
        self.spn_radius.setDecimals(0)
        self.spn_radius.setSuffix(" Lj" if get_language() == "de" else " ly")
        self.spn_radius.setValue(max(200.0, self.catalog.max_loaded_distance_ly))
        f_g.addRow(tr("lbl_gaia_radius"), self.spn_radius)

        self.spn_mag = QDoubleSpinBox()
        self.spn_mag.setRange(6.0, 20.0)
        self.spn_mag.setSingleStep(0.5)
        self.spn_mag.setDecimals(1)
        self.spn_mag.setValue(14.5)
        f_g.addRow(tr("lbl_gaia_mag"), self.spn_mag)

        self.spn_rows = QSpinBox()
        self.spn_rows.setRange(500, 300000)
        self.spn_rows.setSingleStep(10000)
        self.spn_rows.setValue(100000)
        f_g.addRow(tr("lbl_gaia_rows"), self.spn_rows)

        self.chk_only_rv = QCheckBox(tr("chk_gaia_rv"))
        self.chk_only_rv.setChecked(False)
        f_g.addRow(self.chk_only_rv)

        row_gb = QHBoxLayout()
        self.btn_fetch_gaia = QPushButton(tr("btn_gaia_fetch"))
        self.btn_fetch_gaia.setObjectName("PrimaryButton")
        self.btn_fetch_gaia.clicked.connect(self._start_gaia_fetch)
        row_gb.addWidget(self.btn_fetch_gaia, 1)

        self.btn_reset_gaia = QPushButton(tr("btn_gaia_reset"))
        self.btn_reset_gaia.clicked.connect(self._reset_gaia_cache)
        row_gb.addWidget(self.btn_reset_gaia)
        f_g.addRow(row_gb)
        lay.addWidget(grp_gaia)

        # --- 2. Single Star Lookup ---
        grp_single = QGroupBox(tr("grp_single_star"))
        row_s = QHBoxLayout(grp_single)
        self.txt_single = QLineEdit()
        self.txt_single.setPlaceholderText(tr("txt_single_ph"))
        self.txt_single.returnPressed.connect(self._start_single_fetch)
        row_s.addWidget(self.txt_single, 1)
        self.btn_single = QPushButton(tr("btn_single_fetch"))
        self.btn_single.clicked.connect(self._start_single_fetch)
        row_s.addWidget(self.btn_single)
        lay.addWidget(grp_single)

        # --- 3. Local File Import ---
        grp_imp = QGroupBox(tr("grp_local_import"))
        row_i = QHBoxLayout(grp_imp)
        self.btn_import = QPushButton(tr("btn_import_file"))
        self.btn_import.clicked.connect(self._import_local_file)
        row_i.addWidget(self.btn_import)
        lay.addWidget(grp_imp)

        # Status & progress
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        lay.addWidget(self.progress)

        self.lbl_status = QLabel("")
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("color: #93c5fd; font-size: 8.8pt;")
        lay.addWidget(self.lbl_status)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_close = QPushButton(tr("btn_close"))
        self.btn_close.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_close)
        lay.addLayout(btn_row)

    def _set_busy(self, busy: bool) -> None:
        self.btn_fetch_gaia.setEnabled(not busy)
        self.btn_reset_gaia.setEnabled(not busy)
        self.btn_single.setEnabled(not busy)
        self.btn_import.setEnabled(not busy)
        if busy:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(100)

    def _start_gaia_fetch(self) -> None:
        self._set_busy(True)
        self.lbl_status.setText("Starte Gaia DR3 TAP-Abfrage..." if get_language() == "de" else "Starting Gaia DR3 TAP query...")
        w = _GaiaFetchWorker(
            self.spn_radius.value(),
            self.spn_mag.value(),
            self.chk_only_rv.isChecked(),
            self.spn_rows.value(),
        )
        w.status_msg.connect(self.lbl_status.setText)
        w.finished_ok.connect(self._on_gaia_done)
        w.failed.connect(self._on_worker_error)
        self._worker = w
        w.start()

    def _on_gaia_done(self, stars: list) -> None:
        w = self._worker
        info = dict(w.info) if isinstance(w, _GaiaFetchWorker) else {}
        added = self.catalog.merge_and_save_gaia_stars(stars, replace_cache=False)
        rv_n = sum(1 for s in stars if s.has_rv)
        log_path = self.catalog.log_gaia_download(
            download_type="gaia_dr3_batch",
            stars_downloaded=len(stars),
            stars_newly_cached=added,
            stars_with_rv=rv_n,
            query_params={
                "max_distance_ly": float(w.max_dist_ly),
                "max_mag_g": float(w.max_mag),
                "only_with_rv": bool(w.only_rv),
                "max_rows": int(w.max_rows),
                **info,
            },
            quality_filter_applied=True,
            target_file=self.catalog.cache_dir / "gaia_stars.json.gz",
        )
        self._set_busy(False)
        if get_language() == "de":
            msg = (
                f"Erfolgreich! {fmt_int(len(stars))} qualitätsgeprüfte Gaia-DR3-Sterne empfangen "
                f"({fmt_int(rv_n)} mit 3D-RV), {fmt_int(added)} neu im Cache. "
                f"Gesamt geladen: {fmt_int(len(self.catalog.stars))} Sterne. "
                f"Protokoll: {log_path.name}"
            )
        else:
            msg = (
                f"Success! Received {fmt_int(len(stars))} quality-filtered Gaia DR3 stars "
                f"({fmt_int(rv_n)} with 3D RV), {fmt_int(added)} newly cached. "
                f"Total loaded: {fmt_int(len(self.catalog.stars))} stars. "
                f"Log: {log_path.name}"
            )
        warn = ""
        if info.get("truncated"):
            warn = tr(
                "gaia_truncated",
                rows=fmt_int(w.max_rows),
                complete=fmt_int(int(info["complete_to_ly"])),
                wanted=fmt_int(int(w.max_dist_ly)),
            )
            msg += "\n⚠ " + warn
        self.lbl_status.setText(msg)
        self.catalog_updated.emit("")
        if warn:
            QMessageBox.warning(self, tr("msg_notice"), warn)

    def _start_single_fetch(self) -> None:
        q = self.txt_single.text().strip()
        if not q:
            return
        self._set_busy(True)
        self.lbl_status.setText(f"Suche '{q}'..." if get_language() == "de" else f"Looking up '{q}'...")
        w = _SingleStarWorker(q)
        w.finished_star.connect(self._on_single_done)
        w.failed.connect(self._on_worker_error)
        self._worker = w
        w.start()

    def _on_single_done(self, star) -> None:
        self._set_busy(False)
        if star is None:
            self.lbl_status.setText(
                "Stern nicht gefunden oder keine gültige Parallaxe vorhanden."
                if get_language() == "de"
                else "Star not found or no valid parallax available."
            )
            return
        w = self._worker
        info = dict(w.info) if isinstance(w, _SingleStarWorker) else {}
        query = w.query if isinstance(w, _SingleStarWorker) else self.txt_single.text().strip()
        added = self.catalog.add_custom_stars([star])
        log_path = self.catalog.log_gaia_download(
            download_type="single_star_lookup",
            stars_downloaded=1,
            stars_newly_cached=added,
            stars_with_rv=1 if star.has_rv else 0,
            query_params={"query": query, "star_id": star.star_id, "name": star.name, **info},
            quality_filter_applied=bool(info.get("quality_checked")),
            target_file=self.catalog.cache_dir / "custom_stars.json",
        )
        if info.get("quality_passed"):
            q_txt = ""
        else:
            q_txt = "\n⚠ " + tr("single_quality_failed" if info.get("quality_checked") else "single_quality_unknown")
        self.lbl_status.setText((
            f"Hinzugefügt: {star.name} ({star.spectral_type}, {star.distance_ly:.1f} Lj) — Protokoll: {log_path.name}"
            if get_language() == "de"
            else f"Added: {star.name} ({star.spectral_type}, {star.distance_ly:.1f} ly) — Log: {log_path.name}"
        ) + q_txt)
        self.catalog_updated.emit(star.star_id)

    def _import_local_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("btn_import_file"),
            str(self.catalog.data_dir),
            "Star Catalogs (*.csv *.csv.gz *.json *.json.gz);;All Files (*.*)",
        )
        if not path:
            return
        try:
            stars, errs = import_stars_from_file(Path(path))
            if not stars:
                QMessageBox.warning(
                    self,
                    tr("msg_notice"),
                    ("Keine gültigen Sterne mit Koordinaten & Parallaxe/Entfernung in Datei gefunden."
                     if get_language() == "de"
                     else "No valid stars with coordinates & parallax/distance found in file.")
                    + (f"\n{errs[0]}" if errs else ""),
                )
                return
            added = self.catalog.add_custom_stars(stars)
            self.lbl_status.setText(
                f"Importiert: {fmt_int(len(stars))} Sterne ({fmt_int(added)} neu). Gesamt: {fmt_int(len(self.catalog.stars))}."
                if get_language() == "de"
                else f"Imported: {fmt_int(len(stars))} stars ({fmt_int(added)} new). Total: {fmt_int(len(self.catalog.stars))}."
            )
            self.catalog_updated.emit(stars[0].star_id)
        except Exception as exc:
            QMessageBox.warning(self, tr("msg_error"), str(exc))

    def _reset_gaia_cache(self) -> None:
        self.catalog.reset_gaia_cache()
        self.lbl_status.setText(
            f"Gaia-Erweiterungscache zurückgesetzt. Aktiv: {fmt_int(len(self.catalog.stars))} Sterne."
            if get_language() == "de"
            else f"Gaia expansion cache cleared. Active: {fmt_int(len(self.catalog.stars))} stars."
        )
        self.catalog_updated.emit("")

    def _on_worker_error(self, err: str) -> None:
        self._set_busy(False)
        self.progress.setValue(0)
        self.lbl_status.setText(f"Fehler: {err}" if get_language() == "de" else f"Error: {err}")
        QMessageBox.warning(self, tr("msg_error"), err)


class ExoplanetSyncDialog(QDialog):
    """Sync confirmed exoplanets from the official NASA Exoplanet Archive TAP service."""

    exoplanets_updated = Signal()

    def __init__(self, catalog: LocalSpaceCatalog, parent=None) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self._worker: Optional[_ExoSyncWorker] = None

        self.setWindowTitle(tr("dlg_exo_title"))
        self.resize(540, 290)

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        lbl = QLabel(tr("dlg_exo_info"))
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

        form = QFormLayout()
        self.spn_radius = QDoubleSpinBox()
        self.spn_radius.setRange(50.0, 1000.0)
        self.spn_radius.setSingleStep(50.0)
        self.spn_radius.setDecimals(0)
        self.spn_radius.setSuffix(" Lj" if get_language() == "de" else " ly")
        self.spn_radius.setValue(max(250.0, self.catalog.max_loaded_distance_ly))
        form.addRow(tr("lbl_exo_radius"), self.spn_radius)
        lay.addLayout(form)

        self.btn_start = QPushButton(tr("btn_exo_start"))
        self.btn_start.setObjectName("PrimaryButton")
        self.btn_start.clicked.connect(self._start_sync)
        lay.addWidget(self.btn_start)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        lay.addWidget(self.progress)

        self.lbl_status = QLabel("")
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("color: #6ee7b7; font-size: 8.8pt;")
        lay.addWidget(self.lbl_status)

        row_b = QHBoxLayout()
        row_b.addStretch()
        btn_close = QPushButton(tr("btn_close"))
        btn_close.clicked.connect(self.accept)
        row_b.addWidget(btn_close)
        lay.addLayout(row_b)

    def _start_sync(self) -> None:
        self.btn_start.setEnabled(False)
        self.progress.setRange(0, 0)
        w = _ExoSyncWorker(self.spn_radius.value())
        w.status_msg.connect(self.lbl_status.setText)
        w.finished_ok.connect(self._on_done)
        w.failed.connect(self._on_err)
        self._worker = w
        w.start()

    def _on_done(self, records: list) -> None:
        linked, backup_path, log_path = self.catalog.save_exoplanets_cache(
            records, max_distance_ly=float(self.spn_radius.value())
        )
        self.btn_start.setEnabled(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        bk_note = f" | Backup: {backup_path.name}" if backup_path is not None else ""
        if get_language() == "de":
            self.lbl_status.setText(
                f"Synchronisiert! {fmt_int(len(records))} Planeten abgerufen, "
                f"{fmt_int(linked)} mit geladenen Sternen verknüpft.{bk_note} | Protokoll: {log_path.name}"
            )
        else:
            self.lbl_status.setText(
                f"Synced! Fetched {fmt_int(len(records))} planets, "
                f"{fmt_int(linked)} linked to loaded stars.{bk_note} | Log: {log_path.name}"
            )
        self.exoplanets_updated.emit()

    def _on_err(self, err: str) -> None:
        self.btn_start.setEnabled(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.lbl_status.setText(err)
        QMessageBox.warning(self, tr("msg_error"), err)


class DisplaySettingsDialog(QDialog):
    """Customize colors and line widths for grids, shells, motion trails, vectors, and markers."""

    settings_changed = Signal(object)

    def __init__(self, current: VisualSettings, app_dir: Path, parent=None) -> None:
        super().__init__(parent)
        self.settings = current.copy()
        self.app_dir = Path(app_dir)
        self.setWindowTitle(tr("dlg_disp_title"))
        self.resize(540, 560)

        lay = QVBoxLayout(self)
        grid = QGridLayout()
        grid.setSpacing(8)

        is_de = get_language() == "de"
        rows = [
            ("grid_color_rgb", "grid_line_width", "Galaktisches Gitter (Linien)" if is_de else "Galactic Grid (Lines)"),
            ("grid_surface_color_rgb", None, "Gitter-Flächenfarbe" if is_de else "Grid Surface Color"),
            ("shell_color_rgb", "shell_line_width", "Entfernungskugeln" if is_de else "Distance Shells"),
            ("stem_color_rgb", "stem_line_width", "Höhenlinien (Z-Achse)" if is_de else "Height Stems"),
            ("trail_color_rgb", "trail_line_width", "3D-Bewegungsspuren" if is_de else "3D Motion Trails"),
            ("trail_selected_color_rgb", None, "Spur gewählter Stern" if is_de else "Selected Star Trail"),
            ("vector_color_rgb", "vector_line_width", "Geschwindigkeitsvektoren" if is_de else "Velocity Vectors"),
            ("exo_ring_color_rgb", "exo_ring_line_width", "Exoplaneten-Ringe" if is_de else "Exoplanet Rings"),
            ("selection_color_rgb", None, "Auswahl-Fadenkreuz" if is_de else "Selection Reticle"),
            ("bg_color_rgb", None, "Weltraum-Hintergrund" if is_de else "Space Background"),
        ]

        self._color_btns: Dict[str, QPushButton] = {}
        self._width_spins: Dict[str, QDoubleSpinBox] = {}

        for r_i, (c_attr, w_attr, label) in enumerate(rows):
            grid.addWidget(QLabel(label), r_i, 0)
            btn = QPushButton()
            btn.setFixedWidth(96)
            btn.clicked.connect(lambda _=False, a=c_attr: self._pick_color(a))
            grid.addWidget(btn, r_i, 1)
            self._color_btns[c_attr] = btn

            if w_attr:
                spn = QDoubleSpinBox()
                spn.setRange(0.5, 4.5)
                spn.setSingleStep(0.2)
                spn.setDecimals(1)
                spn.setSuffix(" px")
                spn.valueChanged.connect(lambda v, a=w_attr: setattr(self.settings, a, float(v)))
                grid.addWidget(spn, r_i, 2)
                self._width_spins[w_attr] = spn

        # Extra Galactic Grid geometry & surface transparency controls
        base_r = len(rows)
        grid.addWidget(QLabel(tr("lbl_grid_radial")), base_r, 0)
        self.spn_grid_radial = QSpinBox()
        self.spn_grid_radial.setRange(5, 150)
        self.spn_grid_radial.setSingleStep(5)
        self.spn_grid_radial.setSuffix(" Lj" if is_de else " ly")
        self.spn_grid_radial.valueChanged.connect(lambda v: setattr(self.settings, "grid_radial_step_ly", float(v)))
        grid.addWidget(self.spn_grid_radial, base_r, 1, 1, 2)

        grid.addWidget(QLabel(tr("lbl_grid_angle")), base_r + 1, 0)
        self.cmb_grid_angle = QComboBox()
        for deg in GRID_ANGLE_DIVISORS:
            self.cmb_grid_angle.addItem(f"{deg}°", deg)
        self.cmb_grid_angle.currentIndexChanged.connect(self._on_grid_angle_changed)
        grid.addWidget(self.cmb_grid_angle, base_r + 1, 1, 1, 2)

        grid.addWidget(QLabel(tr("lbl_grid_surface_trans")), base_r + 2, 0)
        trans_row = QHBoxLayout()
        trans_row.setContentsMargins(0, 0, 0, 0)
        self.sld_grid_trans = QSlider(Qt.Orientation.Horizontal)
        self.sld_grid_trans.setRange(0, 100)
        self.sld_grid_trans.setSingleStep(1)
        self.sld_grid_trans.setPageStep(5)
        self.sld_grid_trans.valueChanged.connect(self._on_grid_trans_changed)
        trans_row.addWidget(self.sld_grid_trans, 1)
        self.lbl_grid_trans_val = QLabel("95 %")
        self.lbl_grid_trans_val.setFixedWidth(44)
        self.lbl_grid_trans_val.setStyleSheet("color: #93c5fd; font-weight: 600;")
        trans_row.addWidget(self.lbl_grid_trans_val)
        grid.addLayout(trans_row, base_r + 2, 1, 1, 2)

        lay.addLayout(grid)
        self._sync_widgets()

        prof_row = QHBoxLayout()
        btn_save = QPushButton(tr("btn_save_profile"))
        btn_save.clicked.connect(self._save_profile)
        prof_row.addWidget(btn_save)
        btn_load = QPushButton(tr("btn_load_profile"))
        btn_load.clicked.connect(self._load_profile)
        prof_row.addWidget(btn_load)
        btn_def = QPushButton(tr("btn_defaults"))
        btn_def.clicked.connect(self._reset_defaults)
        prof_row.addWidget(btn_def)
        lay.addLayout(prof_row)

        bot = QHBoxLayout()
        bot.addStretch()
        btn_apply = QPushButton(tr("btn_apply"))
        btn_apply.setObjectName("PrimaryButton")
        btn_apply.clicked.connect(lambda: self.settings_changed.emit(self.settings.copy()))
        bot.addWidget(btn_apply)
        btn_ok = QPushButton(tr("btn_close"))
        btn_ok.clicked.connect(self._apply_and_close)
        bot.addWidget(btn_ok)
        lay.addLayout(bot)

    def _sync_widgets(self) -> None:
        for attr, btn in self._color_btns.items():
            rgb = getattr(self.settings, attr)
            hex_c = rgb_to_hex(rgb)
            lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
            txt_c = "#0b1120" if lum >= 0.45 else "#f8fafc"
            btn.setText(hex_c.upper())
            btn.setStyleSheet(
                f"background-color: {hex_c}; color: {txt_c}; border: 1px solid #94a3b8; font-weight: 700;"
            )
        for attr, spn in self._width_spins.items():
            spn.blockSignals(True)
            spn.setValue(float(getattr(self.settings, attr)))
            spn.blockSignals(False)
        self.spn_grid_radial.blockSignals(True)
        self.spn_grid_radial.setValue(int(round(self.settings.grid_radial_step_ly)))
        self.spn_grid_radial.blockSignals(False)
        self.cmb_grid_angle.blockSignals(True)
        a_idx = self.cmb_grid_angle.findData(int(self.settings.grid_angle_step_deg))
        self.cmb_grid_angle.setCurrentIndex(a_idx if a_idx >= 0 else self.cmb_grid_angle.findData(30))
        self.cmb_grid_angle.blockSignals(False)
        self.sld_grid_trans.blockSignals(True)
        self.sld_grid_trans.setValue(int(self.settings.grid_surface_transparency))
        self.sld_grid_trans.blockSignals(False)
        self.lbl_grid_trans_val.setText(f"{int(self.settings.grid_surface_transparency)} %")

    def _on_grid_angle_changed(self, idx: int) -> None:
        deg = self.cmb_grid_angle.itemData(idx)
        if deg is not None:
            self.settings.grid_angle_step_deg = int(deg)

    def _on_grid_trans_changed(self, val: int) -> None:
        iv = max(0, min(100, int(val)))
        self.settings.grid_surface_transparency = iv
        self.lbl_grid_trans_val.setText(f"{iv} %")

    def _pick_color(self, attr: str) -> None:
        rgb = getattr(self.settings, attr)
        init = QColor(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
        col = QColorDialog.getColor(init, self)
        if col.isValid():
            setattr(self.settings, attr, (col.redF(), col.greenF(), col.blueF()))
            self._sync_widgets()

    def _reset_defaults(self) -> None:
        self.settings = VisualSettings()
        self._sync_widgets()
        self.settings_changed.emit(self.settings.copy())

    def _save_profile(self) -> None:
        p, _ = QFileDialog.getSaveFileName(self, tr("btn_save_profile"), str(self.app_dir / "display_profile.json"), "JSON (*.json)")
        if p:
            self.settings.save_json(Path(p))

    def _load_profile(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, tr("btn_load_profile"), str(self.app_dir), "JSON (*.json)")
        if p:
            try:
                self.settings = VisualSettings.load_json(Path(p))
                self._sync_widgets()
                self.settings_changed.emit(self.settings.copy())
            except Exception as exc:
                QMessageBox.warning(self, tr("msg_error"), str(exc))

    def _apply_and_close(self) -> None:
        self.settings_changed.emit(self.settings.copy())
        self.accept()


class HelpControlsDialog(QDialog):
    """Help & controls reference dialog matching Solar System 3D style."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("dlg_help_title"))
        self.resize(680, 560)

        lay = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        if get_language() == "de":
            html = """
            <h2 style='color:#7dd3fc;'>Lokale Stellare Umgebung 3D-Simulation</h2>
            <p>Interaktive 3D-Flugsimulation unserer galaktischen Nachbarschaft (initial 200 Lichtjahre,
            per <b>ESA Gaia DR3</b> und lokalem Import beliebig erweiterbar) mit Zeitevolution über ±5 Mio. Jahre
            und bestätigten Exoplaneten aus dem <b>NASA Exoplanet Archive</b>.</p>

            <h3 style='color:#93c5fd;'>Maus- &amp; Tastatursteuerung</h3>
            <ul>
              <li><b>Freier Flug (Taste F):</b> Linke Maustaste ziehen = Flugrichtung steuern;
                  Mausrad = vorwärts / rückwärts fliegen; Rechte Maustaste oder Umschalt+Links = seitlich/vertikal schweben;
                  <b>W / A / S / D</b> &amp; <b>Q / E</b> = sanfte 3D-Triebwerke (<b>Umschalt</b> = Turbo).</li>
              <li><b>Orbit-Modus (Taste F):</b> Linke Maustaste ziehen = um Fokus-Stern kreisen; Mausrad = Zoom.</li>
              <li><b>Linksklick auf Stern:</b> Stern auswählen (zeigt Spektraltyp, physikalische Daten, 3D-Kinematik &amp; Exoplaneten).</li>
              <li><b>Doppelklick auf Stern:</b> Sanfter Anflug direkt zum Stern (Fokus).</li>
            </ul>

            <h3 style='color:#93c5fd;'>3Dconnexion SpaceMouse (6DOF)</h3>
            <ul>
              <li>Direkte Ansteuerung über die im Programmordner liegende <code>hidapi.dll</code> (keine Zusatztreiber nötig).</li>
              <li>Im Tab <b>3D-Maus</b> lassen sich Flug-/Orbit-Modus, Empfindlichkeit, Kabelrichtung, Totzone,
                  Horizont-Sperre und Live-Telemetrie aller 6 Achsen einstellen.</li>
            </ul>

            <h3 style='color:#93c5fd;'>Zeitevolution (Gaia DR3 &amp; Hipparcos)</h3>
            <ul>
              <li>Berechnet 3D-Positionen und Raumgeschwindigkeiten (U, V, W) aus Parallaxe, Eigenbewegung und Radialgeschwindigkeit.</li>
              <li>Wählbar zwischen exakter linearer Kinematik und <b>Galaktischem Potenzial</b> (Hill-/Epizykelnäherung + vertikale Oszillation).</li>
              <li>Presets für berühmte Sternbegegnungen: <b>Barnards Pfeilstern</b> (+9.800 J.), <b>Alpha Centauri</b> (+27.700 J.),
                  <b>Ross 248</b> (+36.000 J.), <b>Gliese 445</b> (+44.000 J.), <b>Scholz' Stern</b> (-78.400 J.) und
                  <b>Gliese 710</b> (+1,296 Mio. J. durch die Oortsche Wolke!).</li>
            </ul>

            <h3 style='color:#93c5fd;'>Tastenkürzel</h3>
            <ul>
              <li><b>Leertaste:</b> Zeitevolution starten / pausieren</li>
              <li><b>F:</b> Zwischen Freiem Flug (6DOF) und Orbit-Modus umschalten</li>
              <li><b>R:</b> Kamera auf aktuellen Fokus-Stern zurücksetzen</li>
              <li><b>5 / 4 / 1 / 2 / 3:</b> 200-Lj- / 150-Lj- / 100-Lj-Übersicht / 25-Lj-Nahbereich / 50-Lj-Umgebung</li>
              <li><b>T / V:</b> Galaktischer Nordpol (Draufsicht) / Galaktische Ebene (Seitenansicht)</li>
              <li><b>Strg+R:</b> MP4-Videoaufzeichnung starten / stoppen</li>
              <li><b>Strg+P:</b> Screenshot des Programmfensters (PNG) speichern</li>
              <li><b>F11 / Esc:</b> Randlosen Vollbildmodus umschalten</li>
            </ul>
            """
        else:
            html = """
            <h2 style='color:#7dd3fc;'>Local Stellar Neighborhood 3D Simulation</h2>
            <p>Interactive 3D flight simulation of our local galactic neighborhood (initially 200 light-years,
            expandable via <b>ESA Gaia DR3</b> and local catalog imports) with time evolution over ±5 Myr
            and confirmed exoplanets from the <b>NASA Exoplanet Archive</b>.</p>

            <h3 style='color:#93c5fd;'>Mouse &amp; Keyboard Controls</h3>
            <ul>
              <li><b>Free Flight (Key F):</b> Left-drag = steer look direction; Mouse wheel = fly forward / backward;
                  Right-drag or Shift+Left = lateral/vertical strafe; <b>W / A / S / D</b> &amp; <b>Q / E</b> = smooth 3D thrusters (<b>Shift</b> = boost).</li>
              <li><b>Orbit Mode (Key F):</b> Left-drag = orbit around focused star; Mouse wheel = zoom.</li>
              <li><b>Left-click Star:</b> Select star and inspect spectral type, physical properties, 3D kinematics &amp; exoplanets.</li>
              <li><b>Double-click Star:</b> Smooth warp flight directly to the star.</li>
            </ul>

            <h3 style='color:#93c5fd;'>3Dconnexion SpaceMouse (6DOF)</h3>
            <ul>
              <li>Direct HID support via local <code>hidapi.dll</code> with live 6DOF telemetry, flight/orbit mode,
                  cable orientation, deadzone, and axis inversion in the <b>3D Mouse</b> tab.</li>
            </ul>

            <h3 style='color:#93c5fd;'>Shortcuts</h3>
            <ul>
              <li><b>Space:</b> Play / Pause time evolution</li>
              <li><b>F:</b> Toggle Free Flight / Orbit mode</li>
              <li><b>R:</b> Reset camera to focused star</li>
              <li><b>5 / 4 / 1 / 2 / 3:</b> 200 ly / 150 ly / 100 ly Overview / 25 ly Close-Up / 50 ly Region</li>
              <li><b>T / V:</b> North Galactic Pole (Top) / Galactic Plane (Side)</li>
              <li><b>Ctrl+R:</b> Start / Stop MP4 video recording</li>
              <li><b>Ctrl+P:</b> Save PNG screenshot of the program window</li>
              <li><b>F11 / Esc:</b> Toggle borderless fullscreen</li>
            </ul>
            """
        browser.setHtml(html)
        lay.addWidget(browser)

        btn = QPushButton(tr("btn_close"))
        btn.clicked.connect(self.accept)
        lay.addWidget(btn, alignment=Qt.AlignmentFlag.AlignRight)
