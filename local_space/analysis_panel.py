"""PySide6 UI panel (Tab 6: Analysis) for Star-to-Star Close Encounters & Stellar Streams."""

from __future__ import annotations

import html as html_lib
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .analysis import (
    EncounterEvent,
    EncounterSearchResult,
    StellarStreamGroup,
    StreamAnalysisResult,
    WideBinaryPair,
    WideBinarySearchResult,
    analyze_stellar_streams,
    find_close_encounters,
    find_wide_binaries,
    rv_warning_reason,
)
from .catalog import LocalSpaceCatalog
from .diagrams import HRD_MODES, AstrophysicsPlotWidget, make_hrd_mode_combo, retranslate_hrd_mode_combo
from .gl_widget import LocalSpaceGLWidget
from .i18n import fmt_float, fmt_int, fmt_year, get_language, tr
from .visual_settings import rgb_to_hex


class _NumericRow(QTreeWidgetItem):
    def __lt__(self, other: QTreeWidgetItem) -> bool:
        tree = self.treeWidget()
        col = tree.sortColumn() if tree else 0
        v1 = self.data(col, Qt.ItemDataRole.UserRole + 1)
        v2 = other.data(col, Qt.ItemDataRole.UserRole + 1)
        if v1 is not None and v2 is not None:
            return v1 < v2
        return self.text(col).casefold() < other.text(col).casefold()


class _EncounterWorker(QThread):
    status_msg = Signal(str)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, catalog: LocalSpaceCatalog, kwargs: dict) -> None:
        super().__init__()
        self._catalog = catalog
        self._kwargs = dict(kwargs)

    def run(self) -> None:
        try:
            res = find_close_encounters(
                self._catalog,
                progress_cb=lambda m: self.status_msg.emit(m),
                **self._kwargs,
            )
            self.finished_ok.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


class _StreamWorker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, catalog: LocalSpaceCatalog, kwargs: dict) -> None:
        super().__init__()
        self._catalog = catalog
        self._kwargs = dict(kwargs)

    def run(self) -> None:
        try:
            res = analyze_stellar_streams(self._catalog, **self._kwargs)
            self.finished_ok.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


# Safety limit for the binary table; with the default settings about 2,800 pairs are found.
BINARY_LIST_LIMIT = 50_000


class _BinaryWorker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, catalog: LocalSpaceCatalog, kwargs: dict) -> None:
        super().__init__()
        self._catalog = catalog
        self._kwargs = dict(kwargs)

    def run(self) -> None:
        try:
            res = find_wide_binaries(self._catalog, **self._kwargs)
            self.finished_ok.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


class AnalysisPanel(QWidget):
    """Tab 6 widget hosting Close Encounters, Stellar Streams, Wide Binaries, and Interactive Diagrams."""

    open_diagrams_window_requested = Signal()

    def __init__(
        self,
        catalog: LocalSpaceCatalog,
        gl_widget: LocalSpaceGLWidget,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.gl_widget = gl_widget

        self._enc_worker: Optional[_EncounterWorker] = None
        self._stream_worker: Optional[_StreamWorker] = None
        self._bin_worker: Optional[_BinaryWorker] = None
        self._enc_results: List[EncounterEvent] = []
        self._last_enc_res: Optional[EncounterSearchResult] = None
        self._last_stream_res: Optional[StreamAnalysisResult] = None
        self._last_bin_res: Optional[WideBinarySearchResult] = None
        self._bin_results: List[WideBinaryPair] = []
        self._active_stream_id: str = ""  # group_id or "__all__"
        self._target_star_id: str = "sun"

        root = QVBoxLayout(self)
        root.setContentsMargins(4, 6, 4, 4)
        root.setSpacing(6)

        self.subtabs = QTabWidget()
        self.subtabs.addTab(self._build_encounters_tab(), tr("subtab_encounters"))
        self.subtabs.addTab(self._build_streams_tab(), tr("subtab_streams"))
        self.subtabs.addTab(self._build_binaries_tab(), tr("subtab_binaries"))
        self.subtabs.addTab(self._build_diagrams_tab(), tr("subtab_diagrams"))
        root.addWidget(self.subtabs, 1)

        self._update_enc_mode_ui()
        self._update_stream_mode_ui()

    def show_subtab(self, index: int) -> None:
        self.subtabs.setCurrentIndex(max(0, min(3, int(index))))

    def on_selected_star_changed(self, star_id: str) -> None:
        if star_id and star_id in self.catalog.star_map:
            self._target_star_id = star_id
        s = self.catalog.star_map.get(self._target_star_id) or self.catalog.star_map.get("sun")
        name = s.display_name(get_language()) if s is not None else "Sonne"
        self.lbl_enc_target.setText(tr("enc_target_lbl", name=name))
        if hasattr(self, "inline_plot"):
            self.inline_plot.update()

    def on_catalog_updated(self, max_dist_ly: float) -> None:
        cap = max(150.0, float(max_dist_ly))
        prev_st_max = self.spn_st_dmax.maximum()
        prev_bin_max = self.spn_bin_dmax.maximum()
        self.spn_enc_dmin.setMaximum(cap)
        self.spn_enc_dmax.setMaximum(cap)
        self.spn_st_dmin.setMaximum(cap)
        self.spn_st_dmax.setMaximum(cap)
        self.spn_bin_dmin.setMaximum(cap)
        self.spn_bin_dmax.setMaximum(cap)
        # Auto-expand full-volume defaults if catalog grew (e.g. 150 -> 200 ly)
        if self.spn_st_dmax.value() >= min(150.0, prev_st_max) - 1.0 and cap > prev_st_max:
            self.spn_st_dmax.setValue(cap)
        if self.spn_bin_dmax.value() >= min(150.0, prev_bin_max) - 1.0 and cap > prev_bin_max:
            self.spn_bin_dmax.setValue(cap)
        if hasattr(self, "inline_plot"):
            self.inline_plot.invalidate_catalog()

    def refresh_diagrams(self) -> None:
        if hasattr(self, "inline_plot"):
            self.inline_plot.update()

    # =========================================================================
    # Sub-Tab 1: Star-to-Star Close Encounters
    # =========================================================================
    def _build_encounters_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(4, 6, 4, 4)
        lay.setSpacing(6)

        form = QFormLayout()
        form.setSpacing(5)

        self.lbl_enc_mode = QLabel(tr("lbl_enc_mode"))
        self.cmb_enc_mode = QComboBox()
        self.cmb_enc_mode.addItems([tr("enc_mode_all"), tr("enc_mode_target")])
        self.cmb_enc_mode.currentIndexChanged.connect(self._update_enc_mode_ui)
        form.addRow(self.lbl_enc_mode, self.cmb_enc_mode)

        self.lbl_enc_target = QLabel(tr("enc_target_lbl", name="Sonne (Sonnensystem)"))
        self.lbl_enc_target.setStyleSheet("color: #7dd3fc; font-size: 8.2pt;")
        form.addRow("", self.lbl_enc_target)

        # Distance shell min .. max
        self.lbl_enc_dist = QLabel(tr("lbl_enc_dist"))
        d_row = QHBoxLayout()
        d_row.setContentsMargins(0, 0, 0, 0)
        d_row.setSpacing(4)
        max_cap = max(150.0, float(self.catalog.max_loaded_distance_ly))
        self.spn_enc_dmin = QDoubleSpinBox()
        self.spn_enc_dmin.setRange(0.0, max_cap)
        self.spn_enc_dmin.setDecimals(0)
        self.spn_enc_dmin.setSingleStep(10.0)
        self.spn_enc_dmin.setValue(10.0)
        d_row.addWidget(self.spn_enc_dmin, 1)
        d_row.addWidget(QLabel("–"))
        self.spn_enc_dmax = QDoubleSpinBox()
        self.spn_enc_dmax.setRange(1.0, max_cap)
        self.spn_enc_dmax.setDecimals(0)
        self.spn_enc_dmax.setSingleStep(10.0)
        self.spn_enc_dmax.setValue(50.0)
        d_row.addWidget(self.spn_enc_dmax, 1)
        form.addRow(self.lbl_enc_dist, d_row)

        # Time window start .. end
        self.lbl_enc_time = QLabel(tr("lbl_enc_time"))
        t_row = QHBoxLayout()
        t_row.setContentsMargins(0, 0, 0, 0)
        t_row.setSpacing(4)
        self.spn_enc_t0 = QDoubleSpinBox()
        self.spn_enc_t0.setRange(-5_000_000.0, 5_000_000.0)
        self.spn_enc_t0.setDecimals(0)
        self.spn_enc_t0.setSingleStep(25000.0)
        self.spn_enc_t0.setValue(-100000.0)
        t_row.addWidget(self.spn_enc_t0, 1)
        t_row.addWidget(QLabel("–"))
        self.spn_enc_t1 = QDoubleSpinBox()
        self.spn_enc_t1.setRange(-5_000_000.0, 5_000_000.0)
        self.spn_enc_t1.setDecimals(0)
        self.spn_enc_t1.setSingleStep(25000.0)
        self.spn_enc_t1.setValue(100000.0)
        t_row.addWidget(self.spn_enc_t1, 1)
        form.addRow(self.lbl_enc_time, t_row)

        # Max closest-approach distance
        self.lbl_enc_max_d = QLabel(tr("lbl_enc_max_d"))
        self.spn_enc_max_d = QDoubleSpinBox()
        self.spn_enc_max_d.setRange(0.01, 15.0)
        self.spn_enc_max_d.setDecimals(2)
        self.spn_enc_max_d.setSingleStep(0.10)
        self.spn_enc_max_d.setValue(0.50)
        self.spn_enc_max_d.setSuffix(" Lj" if get_language() == "de" else " ly")
        form.addRow(self.lbl_enc_max_d, self.spn_enc_max_d)

        # Encounter category (Flyby / Binary / All)
        self.lbl_enc_cat = QLabel(tr("lbl_enc_cat"))
        self.cmb_enc_cat = QComboBox()
        self.cmb_enc_cat.addItems([
            tr("enc_cat_flyby"),
            tr("enc_cat_binary"),
            tr("enc_cat_all"),
        ])
        form.addRow(self.lbl_enc_cat, self.cmb_enc_cat)

        # Outlier speed guard
        self.lbl_enc_max_v = QLabel(tr("lbl_enc_max_v"))
        self.spn_enc_max_v = QSpinBox()
        self.spn_enc_max_v.setRange(30, 600)
        self.spn_enc_max_v.setSingleStep(25)
        self.spn_enc_max_v.setValue(200)
        self.spn_enc_max_v.setSuffix(" km/s")
        form.addRow(self.lbl_enc_max_v, self.spn_enc_max_v)

        lay.addLayout(form)

        self.chk_enc_exo = QCheckBox(tr("chk_enc_exo_only"))
        lay.addWidget(self.chk_enc_exo)

        btn_row = QHBoxLayout()
        self.btn_enc_search = QPushButton(tr("btn_enc_search"))
        self.btn_enc_search.setObjectName("PrimaryButton")
        self.btn_enc_search.clicked.connect(self._start_encounter_search)
        btn_row.addWidget(self.btn_enc_search, 1)

        self.btn_enc_clear = QPushButton(tr("btn_enc_clear"))
        self.btn_enc_clear.clicked.connect(self._clear_encounter_highlight)
        btn_row.addWidget(self.btn_enc_clear)
        lay.addLayout(btn_row)

        self.lbl_enc_status = QLabel(tr("enc_status_idle"))
        self.lbl_enc_status.setWordWrap(True)
        self.lbl_enc_status.setStyleSheet("font-size: 8.1pt; color: #93c5fd;")
        lay.addWidget(self.lbl_enc_status)

        self.tree_enc = QTreeWidget()
        self.tree_enc.setHeaderLabels([
            tr("col_enc_a"),
            tr("col_enc_b"),
            tr("col_enc_d"),
            tr("col_enc_yr"),
            tr("col_enc_dv"),
        ])
        self.tree_enc.setAlternatingRowColors(True)
        self.tree_enc.setRootIsDecorated(False)
        self.tree_enc.setSortingEnabled(True)
        self.tree_enc.setColumnWidth(0, 78)
        self.tree_enc.setColumnWidth(1, 78)
        self.tree_enc.setColumnWidth(2, 82)
        self.tree_enc.setColumnWidth(3, 86)
        self.tree_enc.setColumnWidth(4, 38)
        self.tree_enc.itemClicked.connect(self._on_enc_item_clicked)
        self.tree_enc.itemDoubleClicked.connect(self._on_enc_item_double_clicked)
        lay.addWidget(self.tree_enc, 1)

        self.btn_enc_jump = QPushButton(tr("btn_enc_jump"))
        self.btn_enc_jump.setEnabled(False)
        self.btn_enc_jump.clicked.connect(self._jump_to_selected_encounter)
        lay.addWidget(self.btn_enc_jump)

        return tab

    def _update_enc_mode_ui(self) -> None:
        is_target = self.cmb_enc_mode.currentIndex() == 1
        self.lbl_enc_target.setVisible(is_target)
        self.spn_enc_dmin.setEnabled(not is_target)
        self.spn_enc_dmax.setEnabled(not is_target)
        self.on_selected_star_changed(self._target_star_id)

    def _start_encounter_search(self) -> None:
        if self._enc_worker is not None and self._enc_worker.isRunning():
            return
        mode = "target" if self.cmb_enc_mode.currentIndex() == 1 else "all_pairs"
        cat_idx = self.cmb_enc_cat.currentIndex()
        category = ("flyby", "binary", "all")[max(0, min(2, cat_idx))]
        target_id = self._target_star_id or self.gl_widget.selected_id or "sun"

        if mode == "target":
            dmin_ly = 0.0
            dmax_ly = max(150.0, float(self.catalog.max_loaded_distance_ly))
        else:
            dmin_ly = float(min(self.spn_enc_dmin.value(), self.spn_enc_dmax.value()))
            dmax_ly = float(max(self.spn_enc_dmin.value(), self.spn_enc_dmax.value()))

        kwargs = dict(
            mode=mode,
            target_star_id=target_id,
            min_dist_ly=dmin_ly,
            max_dist_ly=dmax_ly,
            start_year=float(self.spn_enc_t0.value()),
            end_year=float(self.spn_enc_t1.value()),
            max_approach_ly=float(self.spn_enc_max_d.value()),
            category=category,
            min_rel_speed_kms=5.0,
            max_rel_speed_kms=float(self.spn_enc_max_v.value()),
            only_exoplanet_involved=self.chk_enc_exo.isChecked(),
            kinematics_mode=self.gl_widget.kinematics_mode,
            max_results=400,
            lang=get_language(),
        )
        self.btn_enc_search.setEnabled(False)
        self.btn_enc_search.setText(tr("btn_enc_running"))
        self.lbl_enc_status.setText(tr("btn_enc_running"))

        w = _EncounterWorker(self.catalog, kwargs)
        w.status_msg.connect(self.lbl_enc_status.setText)
        w.finished_ok.connect(self._on_enc_search_done)
        w.failed.connect(self._on_enc_search_failed)
        self._enc_worker = w
        w.start()

    def _on_enc_search_done(self, res: EncounterSearchResult) -> None:
        self.btn_enc_search.setEnabled(True)
        self.btn_enc_search.setText(tr("btn_enc_search"))
        self._last_enc_res = res
        self._enc_results = res.events
        self._populate_encounter_tree()

    def _on_enc_search_failed(self, err: str) -> None:
        self.btn_enc_search.setEnabled(True)
        self.btn_enc_search.setText(tr("btn_enc_search"))
        self.lbl_enc_status.setText(f"{tr('msg_error')}: {err}")

    def _populate_encounter_tree(self) -> None:
        res = self._last_enc_res
        if res is None:
            return
        lang = get_language()
        self.lbl_enc_status.setText(
            tr(
                "enc_status_done",
                found=fmt_int(res.total_found),
                shown=fmt_int(len(res.events)),
                stars=fmt_int(res.stars_scanned),
                sec=fmt_float(res.elapsed_sec, 2),
            )
        )
        self.tree_enc.setSortingEnabled(False)
        self.tree_enc.setUpdatesEnabled(False)
        self.tree_enc.clear()

        for row_i, ev in enumerate(res.events):
            na = self.catalog.stars[ev.idx_a].display_name(lang)
            nb = self.catalog.stars[ev.idx_b].display_name(lang)
            warn_a = rv_warning_reason(self.catalog.stars[ev.idx_a])
            warn_b = rv_warning_reason(self.catalog.stars[ev.idx_b])
            rv_tip = "".join(
                f"\n⚠ {n}: {tr('rv_warn_' + r)}" for n, r in ((na, warn_a), (nb, warn_b)) if r
            )
            if warn_a:
                na = f"⚠ {na}"
            if warn_b:
                nb = f"⚠ {nb}"
            if ev.has_exoplanet:
                na = f"🪐 {na}"
            pm_sym = "±" if ev.errors_measured else "~±"
            d_txt = fmt_float(ev.min_dist_ly, 3)
            if ev.min_dist_err_ly > 1e-4:
                d_txt = f"{d_txt} {pm_sym}{fmt_float(ev.min_dist_err_ly, 3)}"
            yr_txt = fmt_year(ev.year_min)
            if ev.year_min_err_yr >= 1000.0:
                yr_txt = f"{yr_txt} {pm_sym}{fmt_float(ev.year_min_err_yr / 1000.0, 1)}k"
            elif ev.year_min_err_yr >= 1.0:
                yr_txt = f"{yr_txt} {pm_sym}{fmt_int(int(round(ev.year_min_err_yr)))}"

            item = _NumericRow([
                na,
                nb,
                d_txt,
                yr_txt,
                fmt_float(ev.rel_speed_kms, 1),
            ])
            unit_ly = "Lj" if lang == "de" else "ly"
            err_src = (
                "Messfehler aus Parallaxe, Eigenbewegung und RV (Monte-Carlo)"
                if (ev.errors_measured and lang == "de")
                else ("Measured errors of parallax, proper motion and RV (Monte Carlo)" if ev.errors_measured else (
                    "Konservative Katalog-Fehlerschätzung (Monte-Carlo)"
                    if lang == "de"
                    else "Conservative catalog error estimate (Monte Carlo)"
                ))
            )
            tip = (
                f"{na}  ↔  {nb}\n"
                f"d_min = {fmt_float(ev.min_dist_ly, 3)} {pm_sym} {fmt_float(ev.min_dist_err_ly, 3)} {unit_ly}  "
                f"(Median {fmt_float(ev.dist_p50_ly, 3)}, 90%: {fmt_float(ev.dist_p05_ly, 3)} – {fmt_float(ev.dist_p95_ly, 3)} {unit_ly})\n"
                f"Epoche = {fmt_year(ev.year_min)} {pm_sym} {fmt_int(int(round(ev.year_min_err_yr)))} {'J.' if lang == 'de' else 'yr'}\n"
                f"Δv = {fmt_float(ev.rel_speed_kms, 1)} km/s  |  {err_src}"
                f"{rv_tip}"
            )
            for ci in range(5):
                item.setToolTip(ci, tip)
            item.setData(0, Qt.ItemDataRole.UserRole, row_i)
            item.setData(2, Qt.ItemDataRole.UserRole + 1, ev.min_dist_ly)
            item.setData(3, Qt.ItemDataRole.UserRole + 1, ev.year_min)
            item.setData(4, Qt.ItemDataRole.UserRole + 1, ev.rel_speed_kms)
            if ev.rv_warning:
                for ci, r in ((0, warn_a), (1, warn_b)):
                    if r:
                        item.setForeground(ci, QColor(255, 195, 105))
            elif ev.is_wide_binary:
                item.setForeground(2, QColor(145, 215, 255))
            else:
                item.setForeground(2, QColor(110, 248, 195))
            self.tree_enc.addTopLevelItem(item)

        self.tree_enc.setUpdatesEnabled(True)
        self.tree_enc.setSortingEnabled(True)
        self.tree_enc.sortByColumn(2, Qt.SortOrder.AscendingOrder)
        self.btn_enc_jump.setEnabled(len(res.events) > 0)

    def _get_selected_encounter(self) -> Optional[EncounterEvent]:
        item = self.tree_enc.currentItem()
        if item is None:
            return None
        row_i = item.data(0, Qt.ItemDataRole.UserRole)
        if row_i is None or not (0 <= int(row_i) < len(self._enc_results)):
            return None
        return self._enc_results[int(row_i)]

    def _on_enc_item_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        ev = self._get_selected_encounter()
        if ev is not None:
            self.btn_enc_jump.setEnabled(True)
            self.gl_widget.set_encounter_highlight(
                ev.idx_a,
                ev.idx_b,
                ev.year_min,
                ev.min_dist_ly,
                jump=False,
                min_dist_err_ly=ev.min_dist_err_ly,
                year_min_err_yr=ev.year_min_err_yr,
                errors_measured=ev.errors_measured,
            )

    def _on_enc_item_double_clicked(self, _item: QTreeWidgetItem, _col: int) -> None:
        self._jump_to_selected_encounter()

    def _jump_to_selected_encounter(self) -> None:
        ev = self._get_selected_encounter()
        if ev is None and self._enc_results:
            ev = self._enc_results[0]
        if ev is not None:
            self.gl_widget.set_encounter_highlight(
                ev.idx_a,
                ev.idx_b,
                ev.year_min,
                ev.min_dist_ly,
                jump=True,
                min_dist_err_ly=ev.min_dist_err_ly,
                year_min_err_yr=ev.year_min_err_yr,
                errors_measured=ev.errors_measured,
            )

    def _clear_encounter_highlight(self) -> None:
        self.gl_widget.clear_encounter_highlight()

    # =========================================================================
    # Sub-Tab 2: Stellar Streams & Moving Groups
    # =========================================================================
    def _build_streams_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(4, 6, 4, 4)
        lay.setSpacing(6)

        form = QFormLayout()
        form.setSpacing(5)

        self.lbl_stream_mode = QLabel(tr("lbl_stream_mode"))
        self.cmb_stream_mode = QComboBox()
        self.cmb_stream_mode.addItems([
            tr("stream_mode_known"),
            tr("stream_mode_dbscan"),
        ])
        self.cmb_stream_mode.currentIndexChanged.connect(self._update_stream_mode_ui)
        form.addRow(self.lbl_stream_mode, self.cmb_stream_mode)

        self.lbl_stream_dist = QLabel(tr("lbl_stream_dist"))
        d_row = QHBoxLayout()
        d_row.setContentsMargins(0, 0, 0, 0)
        d_row.setSpacing(4)
        max_cap = max(200.0, float(self.catalog.max_loaded_distance_ly))
        self.spn_st_dmin = QDoubleSpinBox()
        self.spn_st_dmin.setRange(0.0, max_cap)
        self.spn_st_dmin.setDecimals(0)
        self.spn_st_dmin.setSingleStep(10.0)
        self.spn_st_dmin.setValue(0.0)
        d_row.addWidget(self.spn_st_dmin, 1)
        d_row.addWidget(QLabel("–"))
        self.spn_st_dmax = QDoubleSpinBox()
        self.spn_st_dmax.setRange(5.0, max_cap)
        self.spn_st_dmax.setDecimals(0)
        self.spn_st_dmax.setSingleStep(10.0)
        self.spn_st_dmax.setValue(min(200.0, max_cap))
        d_row.addWidget(self.spn_st_dmax, 1)
        form.addRow(self.lbl_stream_dist, d_row)

        self.lbl_stream_eps = QLabel(tr("lbl_stream_eps"))
        self.spn_stream_eps = QDoubleSpinBox()
        self.spn_stream_eps.setRange(1.0, 12.0)
        self.spn_stream_eps.setDecimals(1)
        self.spn_stream_eps.setSingleStep(0.5)
        self.spn_stream_eps.setValue(2.5)
        self.spn_stream_eps.setSuffix(" km/s")
        form.addRow(self.lbl_stream_eps, self.spn_stream_eps)

        self.lbl_stream_minpts = QLabel(tr("lbl_stream_minpts"))
        self.spn_stream_minpts = QSpinBox()
        self.spn_stream_minpts.setRange(5, 100)
        self.spn_stream_minpts.setSingleStep(5)
        self.spn_stream_minpts.setValue(25)
        form.addRow(self.lbl_stream_minpts, self.spn_stream_minpts)
        lay.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        self.btn_stream_run = QPushButton(tr("btn_stream_run"))
        self.btn_stream_run.setObjectName("PrimaryButton")
        self.btn_stream_run.clicked.connect(self._start_stream_analysis)
        btn_row.addWidget(self.btn_stream_run, 1)

        self.btn_stream_all = QPushButton(tr("btn_stream_all3d"))
        self.btn_stream_all.setEnabled(False)
        self.btn_stream_all.clicked.connect(self._highlight_all_streams_3d)
        btn_row.addWidget(self.btn_stream_all)

        self.btn_stream_clear = QPushButton(tr("btn_stream_clear"))
        self.btn_stream_clear.clicked.connect(self._clear_stream_highlight)
        btn_row.addWidget(self.btn_stream_clear)
        lay.addLayout(btn_row)

        self.lbl_stream_summary = QLabel(tr("stream_summary_idle"))
        self.lbl_stream_summary.setWordWrap(True)
        self.lbl_stream_summary.setStyleSheet(
            "font-size: 8.1pt; padding: 5px 7px; border-radius: 5px; "
            "background-color: #10243d; color: #93c5fd; border: 1px solid #2563eb;"
        )
        lay.addWidget(self.lbl_stream_summary)

        opt_row = QHBoxLayout()
        opt_row.setContentsMargins(0, 0, 0, 0)
        self.chk_stream_dim = QCheckBox(tr("chk_stream_dim"))
        self.chk_stream_dim.setChecked(True)
        self.chk_stream_dim.toggled.connect(self._reapply_active_stream_3d)
        opt_row.addWidget(self.chk_stream_dim)

        self.chk_stream_trails = QCheckBox(tr("chk_stream_trails"))
        self.chk_stream_trails.setChecked(True)
        self.chk_stream_trails.toggled.connect(self._reapply_active_stream_3d)
        opt_row.addWidget(self.chk_stream_trails)

        self.chk_stream_vecs = QCheckBox(tr("chk_stream_vecs"))
        self.chk_stream_vecs.setChecked(True)
        self.chk_stream_vecs.toggled.connect(self._reapply_active_stream_3d)
        opt_row.addWidget(self.chk_stream_vecs)
        lay.addLayout(opt_row)

        self.tree_streams = QTreeWidget()
        self.tree_streams.setHeaderLabels([
            tr("col_stream_name"),
            tr("col_stream_n"),
            tr("col_stream_sig"),
            tr("col_stream_enr"),
        ])
        self.tree_streams.setAlternatingRowColors(True)
        self.tree_streams.setRootIsDecorated(False)
        self.tree_streams.setColumnWidth(0, 158)
        self.tree_streams.setColumnWidth(1, 56)
        self.tree_streams.setColumnWidth(2, 46)
        self.tree_streams.setColumnWidth(3, 64)
        self.tree_streams.itemClicked.connect(self._on_stream_item_clicked)
        lay.addWidget(self.tree_streams, 1)

        self.txt_stream_detail = QTextEdit()
        self.txt_stream_detail.setReadOnly(True)
        self.txt_stream_detail.setMinimumHeight(185)
        self.txt_stream_detail.setMaximumHeight(260)
        self.txt_stream_detail.setPlaceholderText(tr("stream_detail_placeholder"))
        lay.addWidget(self.txt_stream_detail)

        return tab

    def _update_stream_mode_ui(self) -> None:
        is_db = self.cmb_stream_mode.currentIndex() == 1
        self.spn_stream_eps.setEnabled(is_db)
        self.spn_stream_minpts.setEnabled(is_db)

    def _start_stream_analysis(self) -> None:
        if self._stream_worker is not None and self._stream_worker.isRunning():
            return
        mode = "dbscan" if self.cmb_stream_mode.currentIndex() == 1 else "known"
        kwargs = dict(
            mode=mode,
            min_dist_ly=float(min(self.spn_st_dmin.value(), self.spn_st_dmax.value())),
            max_dist_ly=float(max(self.spn_st_dmin.value(), self.spn_st_dmax.value())),
            eps_kms=float(self.spn_stream_eps.value()),
            min_samples=int(self.spn_stream_minpts.value()),
        )
        self.btn_stream_run.setEnabled(False)
        self.lbl_stream_summary.setText(tr("btn_enc_running"))

        w = _StreamWorker(self.catalog, kwargs)
        w.finished_ok.connect(self._on_stream_analysis_done)
        w.failed.connect(self._on_stream_analysis_failed)
        self._stream_worker = w
        w.start()

    def _on_stream_analysis_done(self, res: StreamAnalysisResult) -> None:
        self.btn_stream_run.setEnabled(True)
        self._last_stream_res = res
        self._active_stream_id = ""
        self._populate_stream_tree()
        if res.groups:
            # Automatically highlight the top group so user gets immediate visual feedback
            first = self.tree_streams.topLevelItem(0)
            if first is not None:
                self.tree_streams.setCurrentItem(first)
                self._on_stream_item_clicked(first, 0)
        else:
            self._clear_stream_highlight()

    def _on_stream_analysis_failed(self, err: str) -> None:
        self.btn_stream_run.setEnabled(True)
        self.lbl_stream_summary.setText(f"{tr('msg_error')}: {err}")

    def _populate_stream_tree(self) -> None:
        res = self._last_stream_res
        if res is None:
            return
        lang = get_language()
        self.lbl_stream_summary.setText(
            tr(
                "stream_summary_done",
                gpct=fmt_float(res.grouped_pct, 1),
                ng=fmt_int(len(res.groups)),
                gn=fmt_int(res.grouped_unique_count),
                fpct=fmt_float(res.field_pct, 1),
                tot=fmt_int(res.total_rv_stars),
                sec=fmt_float(res.elapsed_sec, 2),
            )
        )
        self.btn_stream_all.setEnabled(len(res.groups) > 0)

        self.tree_streams.setUpdatesEnabled(False)
        self.tree_streams.clear()
        for g in res.groups:
            item = _NumericRow([
                f"● {g.display_name(lang)}",
                fmt_int(len(g.member_indices)),
                fmt_float(g.sigma_3d_kms, 1),
                g.top_enrichment_text,
            ])
            item.setData(0, Qt.ItemDataRole.UserRole, g.group_id)
            r, gr, b = g.color_rgb
            item.setForeground(0, QColor(int(r * 255), int(gr * 255), int(b * 255)))
            if g.top_enrichment_text and g.top_enrichment_text != "—":
                item.setForeground(3, QColor(110, 245, 190))
            self.tree_streams.addTopLevelItem(item)
        self.tree_streams.setUpdatesEnabled(True)

    def _find_group(self, gid: str) -> Optional[StellarStreamGroup]:
        if self._last_stream_res is None:
            return None
        for g in self._last_stream_res.groups:
            if g.group_id == gid:
                return g
        return None

    def _on_stream_item_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        gid = str(item.data(0, Qt.ItemDataRole.UserRole) or "")
        grp = self._find_group(gid)
        if grp is None:
            return
        self._active_stream_id = gid
        self._render_stream_detail_html(grp)
        self._apply_stream_3d({int(i): grp.color_rgb for i in grp.member_indices})

    def _highlight_all_streams_3d(self) -> None:
        if self._last_stream_res is None or not self._last_stream_res.groups:
            return
        self._active_stream_id = "__all__"
        cmap: Dict[int, Tuple[float, float, float]] = {}
        # Apply in reverse order so largest/primary groups keep priority on overlapping members
        for g in reversed(self._last_stream_res.groups):
            for i in g.member_indices:
                cmap[int(i)] = g.color_rgb
        self._apply_stream_3d(cmap)
        self._render_overview_html()

    def _reapply_active_stream_3d(self) -> None:
        if not self._active_stream_id or self._last_stream_res is None:
            return
        if self._active_stream_id == "__all__":
            self._highlight_all_streams_3d()
        else:
            grp = self._find_group(self._active_stream_id)
            if grp is not None:
                self._apply_stream_3d({int(i): grp.color_rgb for i in grp.member_indices})

    def _apply_stream_3d(self, cmap: Dict[int, Tuple[float, float, float]]) -> None:
        self.gl_widget.set_stream_highlight(
            cmap,
            dim_field=self.chk_stream_dim.isChecked(),
            show_trails=self.chk_stream_trails.isChecked(),
            show_vectors=self.chk_stream_vecs.isChecked(),
        )

    def _clear_stream_highlight(self) -> None:
        self._active_stream_id = ""
        self.gl_widget.clear_stream_highlight()

    def _render_stream_detail_html(self, g: StellarStreamGroup) -> None:
        lang = get_language()
        is_de = lang == "de"
        hex_c = rgb_to_hex(g.color_rgb)
        u, v, w = g.mean_uvw_kms
        su, sv, sw = g.sigma_uvw_kms
        unit_ly = "Lj" if is_de else "ly"

        sp_rows_html = []
        for r in g.spectral_rows:
            if r.stream_count == 0:
                continue
            hl = "color:#6ee7b7; font-weight:700;" if (r.stream_count >= 3 and r.enrichment >= 1.5) else "color:#cbd5e1;"
            sp_rows_html.append(
                f"<tr>"
                f"<td><b>{html_lib.escape(r.spectral_class)}</b></td>"
                f"<td align='right'>{fmt_int(r.stream_count)} ({fmt_float(r.stream_pct, 1)}%)</td>"
                f"<td align='right'>{fmt_float(r.field_pct, 1)}%</td>"
                f"<td align='right' style='{hl}'>{fmt_float(r.enrichment, 1)}×</td>"
                f"</tr>"
            )

        avr_html = self._build_avr_mini_table(is_de)

        html = f"""
        <div style='font-size:8.4pt; line-height:1.32;'>
          <div style='font-size:9.8pt; font-weight:700; color:{hex_c};'>● {html_lib.escape(g.display_name(lang))}</div>
          <p style='color:#cbd5e1; margin:3px 0 5px 0;'>{html_lib.escape(g.description(lang))}</p>
          <div style='color:#93c5fd; margin-bottom:4px;'>
            <b>{'Mitglieder' if is_de else 'Members'}:</b> {fmt_int(len(g.member_indices))}
            &nbsp;|&nbsp; <b>{'Ø Entf.' if is_de else 'Mean Dist.'}:</b> {fmt_float(g.mean_dist_ly, 1)} {unit_ly}
            &nbsp;|&nbsp; <b>🪐 Exo:</b> {fmt_int(g.exo_host_count)}<br>
            <b>(U, V, W):</b> ({fmt_float(u, 1)}, {fmt_float(v, 1)}, {fmt_float(w, 1)}) km/s
            &nbsp;|&nbsp; <b>σ₃D:</b> {fmt_float(g.sigma_3d_kms, 1)} km/s (σW={fmt_float(sw, 1)})
          </div>
          <div style='font-weight:700; color:#7dd3fc; margin-top:4px;'>
            {'Spektralklassen: Strom vs. Feld (Anreicherung)' if is_de else 'Spectral Classes: Stream vs. Field (Enrichment)'}
          </div>
          <table cellspacing='1' cellpadding='2' style='width:100%; border-collapse:collapse;'>
            <tr style='color:#93c5fd; border-bottom:1px solid #334155;'>
              <th align='left'>{'Kl.' if is_de else 'Cls'}</th>
              <th align='right'>{'Strom' if is_de else 'Stream'}</th>
              <th align='right'>{'Feld' if is_de else 'Field'}</th>
              <th align='right'>{'Faktor' if is_de else 'Factor'}</th>
            </tr>
            {''.join(sp_rows_html)}
          </table>
          {avr_html}
        </div>
        """
        self.txt_stream_detail.setHtml(html)

    def _render_overview_html(self) -> None:
        res = self._last_stream_res
        if res is None:
            return
        is_de = get_language() == "de"
        avr_html = self._build_avr_mini_table(is_de)
        html = f"""
        <div style='font-size:8.4pt; line-height:1.35;'>
          <div style='font-size:9.8pt; font-weight:700; color:#7dd3fc;'>
            {'Alle erkannten Sternströme in 3D aktiv' if is_de else 'All Detected Stellar Streams Active in 3D'}
          </div>
          <p style='color:#cbd5e1; margin:4px 0;'>
            {('Geordnete Gruppen: ' if is_de else 'Ordered groups: ')}<b>{fmt_float(res.grouped_pct, 1)} %</b>
            ({fmt_int(res.grouped_unique_count)} {'Sterne' if is_de else 'stars'}) &nbsp;|&nbsp;
            {('Durchmischtes Feld: ' if is_de else 'Mixed field: ')}<b>{fmt_float(res.field_pct, 1)} %</b>.
          </p>
          {avr_html}
        </div>
        """
        self.txt_stream_detail.setHtml(html)

    def _build_avr_mini_table(self, is_de: bool) -> str:
        res = self._last_stream_res
        if res is None or not res.avr_rows:
            return ""
        rows_h = []
        for r in res.avr_rows:
            rows_h.append(
                f"<tr><td><b>{r.spectral_class}</b></td>"
                f"<td align='right'>{fmt_int(r.count)}</td>"
                f"<td align='right'>{fmt_float(r.sigma_w, 1)}</td>"
                f"<td align='right'><b>{fmt_float(r.sigma_3d, 1)}</b></td></tr>"
            )
        title = (
            "Alters-Geschwindigkeitsdispersion (AVR, km/s — jung → alt)"
            if is_de
            else "Age-Velocity-Dispersion Relation (AVR, km/s — young → old)"
        )
        return (
            f"<div style='font-weight:700; color:#7dd3fc; margin-top:7px;'>{title}</div>"
            f"<table cellspacing='1' cellpadding='2' style='width:100%;'>"
            f"<tr style='color:#93c5fd;'>"
            f"<th align='left'>{'Kl.' if is_de else 'Cls'}</th>"
            f"<th align='right'>N</th>"
            f"<th align='right'>σW</th>"
            f"<th align='right'>σ₃D</th></tr>"
            f"{''.join(rows_h)}</table>"
        )

    # =========================================================================
    # Sub-Tab 3: Wide Binaries & Multiple Systems (6D Co-Moving Pairs, Paket 3)
    # =========================================================================
    def _build_binaries_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(4, 6, 4, 4)
        lay.setSpacing(6)

        form = QFormLayout()
        form.setSpacing(5)

        max_cap = max(150.0, float(self.catalog.max_loaded_distance_ly))
        self.lbl_bin_dist = QLabel(tr("lbl_bin_dist"))
        d_row = QHBoxLayout()
        d_row.setContentsMargins(0, 0, 0, 0)
        d_row.setSpacing(4)
        self.spn_bin_dmin = QDoubleSpinBox()
        self.spn_bin_dmin.setRange(0.0, max_cap)
        self.spn_bin_dmin.setDecimals(0)
        self.spn_bin_dmin.setSingleStep(10.0)
        self.spn_bin_dmin.setValue(0.0)
        d_row.addWidget(self.spn_bin_dmin, 1)
        d_row.addWidget(QLabel("–"))
        self.spn_bin_dmax = QDoubleSpinBox()
        self.spn_bin_dmax.setRange(5.0, max_cap)
        self.spn_bin_dmax.setDecimals(0)
        self.spn_bin_dmax.setSingleStep(10.0)
        self.spn_bin_dmax.setValue(max_cap)
        d_row.addWidget(self.spn_bin_dmax, 1)
        form.addRow(self.lbl_bin_dist, d_row)

        self.lbl_bin_sep = QLabel(tr("lbl_bin_sep"))
        self.spn_bin_sep = QDoubleSpinBox()
        self.spn_bin_sep.setRange(0.05, 5.0)
        self.spn_bin_sep.setDecimals(2)
        self.spn_bin_sep.setSingleStep(0.25)
        self.spn_bin_sep.setValue(1.50)
        self.spn_bin_sep.setSuffix(" Lj" if get_language() == "de" else " ly")
        form.addRow(self.lbl_bin_sep, self.spn_bin_sep)

        self.lbl_bin_dv = QLabel(tr("lbl_bin_dv"))
        self.spn_bin_dv = QDoubleSpinBox()
        self.spn_bin_dv.setRange(0.2, 10.0)
        self.spn_bin_dv.setDecimals(1)
        self.spn_bin_dv.setSingleStep(0.5)
        self.spn_bin_dv.setValue(3.0)
        self.spn_bin_dv.setSuffix(" km/s")
        form.addRow(self.lbl_bin_dv, self.spn_bin_dv)

        self.lbl_bin_mult = QLabel(tr("lbl_bin_mult"))
        self.cmb_bin_mult = QComboBox()
        self.cmb_bin_mult.addItems([tr("bin_mult_all"), tr("bin_mult_triples")])
        form.addRow(self.lbl_bin_mult, self.cmb_bin_mult)
        lay.addLayout(form)

        chk_row = QHBoxLayout()
        chk_row.setSpacing(6)
        self.chk_bin_exo = QCheckBox(tr("chk_bin_exo"))
        chk_row.addWidget(self.chk_bin_exo)
        self.chk_bin_bound = QCheckBox(tr("chk_bin_bound"))
        self.chk_bin_bound.setChecked(True)
        chk_row.addWidget(self.chk_bin_bound)
        self.chk_bin_dim = QCheckBox(tr("chk_bin_dim"))
        self.chk_bin_dim.setChecked(True)
        chk_row.addWidget(self.chk_bin_dim)
        lay.addLayout(chk_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(5)
        self.btn_bin_search = QPushButton(tr("btn_bin_search"))
        self.btn_bin_search.setObjectName("PrimaryButton")
        self.btn_bin_search.clicked.connect(self._start_binary_search)
        btn_row.addWidget(self.btn_bin_search, 1)

        self.btn_bin_all = QPushButton(tr("btn_bin_all3d"))
        self.btn_bin_all.setEnabled(False)
        self.btn_bin_all.clicked.connect(self._link_all_binaries_3d)
        btn_row.addWidget(self.btn_bin_all)

        self.btn_bin_clear = QPushButton(tr("btn_enc_clear"))
        self.btn_bin_clear.clicked.connect(self._clear_binary_links)
        btn_row.addWidget(self.btn_bin_clear)
        lay.addLayout(btn_row)

        self.lbl_bin_status = QLabel(tr("bin_status_idle"))
        self.lbl_bin_status.setWordWrap(True)
        self.lbl_bin_status.setStyleSheet(
            "font-size: 8.1pt; color: #93c5fd; background: #0f172a; "
            "border: 1px solid #1e3a5f; border-radius: 5px; padding: 4px 6px;"
        )
        lay.addWidget(self.lbl_bin_status)

        self.tree_bin = QTreeWidget()
        self.tree_bin.setHeaderLabels([
            tr("col_bin_a"),
            tr("col_bin_b"),
            tr("col_bin_sep"),
            tr("col_bin_dv"),
            tr("col_bin_mult"),
        ])
        self.tree_bin.setAlternatingRowColors(True)
        self.tree_bin.setRootIsDecorated(False)
        self.tree_bin.setSortingEnabled(True)
        self.tree_bin.setColumnWidth(0, 90)
        self.tree_bin.setColumnWidth(1, 90)
        self.tree_bin.setColumnWidth(2, 68)
        self.tree_bin.setColumnWidth(3, 42)
        self.tree_bin.setColumnWidth(4, 38)
        self.tree_bin.itemClicked.connect(self._on_bin_item_clicked)
        self.tree_bin.itemDoubleClicked.connect(self._on_bin_item_double_clicked)
        lay.addWidget(self.tree_bin, 1)

        self.btn_bin_fly = QPushButton(tr("btn_bin_fly"))
        self.btn_bin_fly.setEnabled(False)
        self.btn_bin_fly.clicked.connect(self._fly_to_selected_binary)
        lay.addWidget(self.btn_bin_fly)

        return tab

    def _start_binary_search(self) -> None:
        if self._bin_worker is not None and self._bin_worker.isRunning():
            return
        kwargs = dict(
            min_dist_ly=float(min(self.spn_bin_dmin.value(), self.spn_bin_dmax.value())),
            max_dist_ly=float(max(self.spn_bin_dmin.value(), self.spn_bin_dmax.value())),
            max_sep_ly=float(self.spn_bin_sep.value()),
            max_dv_kms=float(self.spn_bin_dv.value()),
            min_multiplicity=3 if self.cmb_bin_mult.currentIndex() == 1 else 2,
            only_exoplanet_involved=self.chk_bin_exo.isChecked(),
            only_bound=self.chk_bin_bound.isChecked(),
            max_results=BINARY_LIST_LIMIT,
            lang=get_language(),
        )
        self.btn_bin_search.setEnabled(False)
        self.lbl_bin_status.setText(tr("btn_enc_running"))

        w = _BinaryWorker(self.catalog, kwargs)
        w.finished_ok.connect(self._on_binary_search_done)
        w.failed.connect(self._on_binary_search_failed)
        self._bin_worker = w
        w.start()

    def _on_binary_search_done(self, res: WideBinarySearchResult) -> None:
        self.btn_bin_search.setEnabled(True)
        self._last_bin_res = res
        self._bin_results = res.pairs
        self._populate_binary_tree()
        if res.pairs:
            self._link_all_binaries_3d()
        else:
            self._clear_binary_links()

    def _on_binary_search_failed(self, err: str) -> None:
        self.btn_bin_search.setEnabled(True)
        self.lbl_bin_status.setText(f"{tr('msg_error')}: {err}")

    def _populate_binary_tree(self) -> None:
        res = self._last_bin_res
        if res is None:
            return
        lang = get_language()
        is_de = lang == "de"
        trips = sum(cnt for m, cnt in res.system_counts.items() if m >= 3)
        self.lbl_bin_status.setText(
            tr(
                "bin_status_done",
                pairs=fmt_int(res.total_pairs),
                bound=fmt_int(res.bound_pairs),
                stars=fmt_int(res.unique_stars_in_systems),
                trips=fmt_int(trips),
                scanned=fmt_int(res.stars_scanned),
                sec=fmt_float(res.elapsed_sec, 2),
            )
            + (tr("bin_status_listed", shown=fmt_int(len(res.pairs))) if len(res.pairs) < res.total_pairs else "")
        )
        self.btn_bin_all.setEnabled(len(res.pairs) > 0)
        self.btn_bin_fly.setEnabled(len(res.pairs) > 0)

        self.tree_bin.setSortingEnabled(False)
        self.tree_bin.setUpdatesEnabled(False)
        self.tree_bin.clear()
        for row_i, bp in enumerate(res.pairs):
            na = self.catalog.stars[bp.idx_a].display_name(lang)
            nb = self.catalog.stars[bp.idx_b].display_name(lang)
            if bp.has_exoplanet:
                na = f"🪐 {na}"
            if bp.sep_ly < 0.05:
                sep_str = f"{fmt_int(int(round(bp.sep_au)))} {'AE' if is_de else 'AU'}"
            else:
                sep_str = f"{fmt_float(bp.sep_ly, 3)} {'Lj' if is_de else 'ly'}"
            item = _NumericRow([
                na,
                nb,
                sep_str,
                fmt_float(bp.rel_speed_kms, 2),
                f"{bp.multiplicity}×" + ("" if bp.bound else " ?"),
            ])
            tip = (
                ("Mit Bindung verträglich (notwendige Bedingung, kein Beweis)" if bp.bound else "Nur mitbewegt, Bindung nicht belegt")
                if is_de
                else ("Consistent with binding (necessary condition, no proof)" if bp.bound else "Co-moving only, binding not shown")
            )
            for ci in range(5):
                item.setToolTip(ci, tip)
            item.setData(0, Qt.ItemDataRole.UserRole, row_i)
            item.setData(2, Qt.ItemDataRole.UserRole + 1, bp.sep_ly)
            item.setData(3, Qt.ItemDataRole.UserRole + 1, bp.rel_speed_kms)
            item.setData(4, Qt.ItemDataRole.UserRole + 1, bp.multiplicity)
            if bp.multiplicity >= 3:
                item.setForeground(4, QColor(255, 206, 86))
                item.setForeground(2, QColor(255, 214, 118))
            else:
                item.setForeground(4, QColor(110, 232, 255))
                item.setForeground(2, QColor(135, 232, 250))
            self.tree_bin.addTopLevelItem(item)

        self.tree_bin.setUpdatesEnabled(True)
        self.tree_bin.setSortingEnabled(True)
        self.tree_bin.sortByColumn(2, Qt.SortOrder.AscendingOrder)

    def _get_selected_binary(self) -> Optional[WideBinaryPair]:
        item = self.tree_bin.currentItem()
        if item is None:
            return None
        row_i = item.data(0, Qt.ItemDataRole.UserRole)
        if row_i is None or not (0 <= int(row_i) < len(self._bin_results)):
            return None
        return self._bin_results[int(row_i)]

    def _link_all_binaries_3d(self) -> None:
        if not self._bin_results:
            return
        pairs = [(bp.idx_a, bp.idx_b, bp.multiplicity) for bp in self._bin_results]
        self.gl_widget.set_binary_links(pairs, dim_field=self.chk_bin_dim.isChecked(), focus_pair=None, fly_to_focus=False)

    def _on_bin_item_clicked(self, _item: QTreeWidgetItem, _col: int) -> None:
        bp = self._get_selected_binary()
        if bp is None:
            return
        pairs = [(p.idx_a, p.idx_b, p.multiplicity) for p in self._bin_results]
        self.gl_widget.set_binary_links(
            pairs,
            dim_field=self.chk_bin_dim.isChecked(),
            focus_pair=(bp.idx_a, bp.idx_b, bp.sep_ly, bp.multiplicity),
            fly_to_focus=False,
        )

    def _on_bin_item_double_clicked(self, _item: QTreeWidgetItem, _col: int) -> None:
        self._fly_to_selected_binary()

    def _fly_to_selected_binary(self) -> None:
        bp = self._get_selected_binary()
        if bp is None:
            return
        pairs = [(p.idx_a, p.idx_b, p.multiplicity) for p in self._bin_results]
        self.gl_widget.set_binary_links(
            pairs,
            dim_field=self.chk_bin_dim.isChecked(),
            focus_pair=(bp.idx_a, bp.idx_b, bp.sep_ly, bp.multiplicity),
            fly_to_focus=True,
        )

    def _clear_binary_links(self) -> None:
        self.gl_widget.clear_binary_links()
        self.gl_widget.clear_stream_highlight()

    # =========================================================================
    # Sub-Tab 4: Interactive Diagrams (HRD, U-V, Toomre, AVR, Z-Profile)
    # =========================================================================
    def _build_diagrams_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(4, 6, 4, 4)
        lay.setSpacing(6)

        # Plot selector rows (Row 1: Scatter diagrams, Row 2: Galactic Disk statistics)
        mode_row1 = QHBoxLayout()
        mode_row1.setSpacing(4)
        mode_row2 = QHBoxLayout()
        mode_row2.setSpacing(4)
        self._diag_btn_group = QButtonGroup(self)
        self._diag_btns: Dict[str, QPushButton] = {}
        for row_lay, items in [
            (mode_row1, [("hrd", "diag_btn_hrd"), ("uv", "diag_btn_uv"), ("toomre", "diag_btn_toomre")]),
            (mode_row2, [("avr", "diag_btn_avr"), ("zprofile", "diag_btn_zprof")]),
        ]:
            for ptype, k_lbl in items:
                b = QPushButton(tr(k_lbl))
                b.setCheckable(True)
                if ptype == "hrd":
                    b.setChecked(True)
                b.setStyleSheet("padding: 4px 6px; font-size: 8.2pt;")
                self._diag_btn_group.addButton(b)
                b.clicked.connect(lambda _=False, p=ptype: self._set_inline_plot_type(p))
                row_lay.addWidget(b, 1)
                self._diag_btns[ptype] = b
        lay.addLayout(mode_row1)
        lay.addLayout(mode_row2)

        # Toggle checkboxes
        opt_row = QHBoxLayout()
        opt_row.setSpacing(6)
        self.chk_diag_exo = QCheckBox(tr("diag_chk_exo"))
        self.chk_diag_exo.setChecked(True)
        self.chk_diag_exo.toggled.connect(self._sync_inline_plot_flags)
        opt_row.addWidget(self.chk_diag_exo)

        self.chk_diag_stream = QCheckBox(tr("diag_chk_stream"))
        self.chk_diag_stream.setChecked(True)
        self.chk_diag_stream.toggled.connect(self._sync_inline_plot_flags)
        opt_row.addWidget(self.chk_diag_stream)

        self.chk_diag_guides = QCheckBox(tr("diag_chk_guides"))
        self.chk_diag_guides.setChecked(True)
        self.chk_diag_guides.toggled.connect(self._sync_inline_plot_flags)
        opt_row.addWidget(self.chk_diag_guides)
        lay.addLayout(opt_row)

        self.cmb_diag_hrd = make_hrd_mode_combo()
        self.cmb_diag_hrd.currentIndexChanged.connect(lambda i: self.inline_plot.set_hrd_mode(HRD_MODES[max(0, i)]))
        lay.addWidget(self.cmb_diag_hrd)

        # Embedded interactive plot canvas
        self.inline_plot = AstrophysicsPlotWidget(self.catalog, self.gl_widget, "hrd", compact=True, parent=self)
        self.inline_plot.hover_info_changed.connect(self._on_diag_hover)
        self.inline_plot.selection_applied.connect(self._on_diag_selection_applied)
        lay.addWidget(self.inline_plot, 1)

        # Live readout + hint
        self.lbl_diag_readout = QLabel(tr("diag_hint_compact"))
        self.lbl_diag_readout.setWordWrap(True)
        self.lbl_diag_readout.setStyleSheet(
            "font-size: 8.0pt; color: #93c5fd; background: #0f172a; "
            "border: 1px solid #1e3a5f; border-radius: 5px; padding: 4px 6px;"
        )
        lay.addWidget(self.lbl_diag_readout)

        # Pop-out large window + Clear selection
        btn_row = QHBoxLayout()
        btn_row.setSpacing(5)
        self.btn_diag_popout = QPushButton(tr("diag_btn_popout"))
        self.btn_diag_popout.setObjectName("PrimaryButton")
        self.btn_diag_popout.clicked.connect(self.open_diagrams_window_requested.emit)
        btn_row.addWidget(self.btn_diag_popout, 1)

        self.btn_diag_clear = QPushButton(tr("btn_enc_clear"))
        self.btn_diag_clear.clicked.connect(self._clear_inline_diag_selection)
        btn_row.addWidget(self.btn_diag_clear)
        lay.addLayout(btn_row)

        return tab

    def _set_inline_plot_type(self, ptype: str) -> None:
        self.inline_plot.set_plot_type(ptype)
        self.cmb_diag_hrd.setVisible(ptype == "hrd")
        self.lbl_diag_readout.setText(tr("diag_hint_compact"))

    def _sync_inline_plot_flags(self) -> None:
        self.inline_plot.show_exoplanets = self.chk_diag_exo.isChecked()
        self.inline_plot.show_active_stream = self.chk_diag_stream.isChecked()
        self.inline_plot.show_guides = self.chk_diag_guides.isChecked()
        self.inline_plot.update()

    def _on_diag_hover(self, txt: str) -> None:
        self.lbl_diag_readout.setText(txt)

    def _on_diag_selection_applied(self, count: int, desc: str) -> None:
        self.lbl_diag_readout.setText(desc if count > 0 else tr("diag_hint_compact"))

    def _clear_inline_diag_selection(self) -> None:
        self.inline_plot.clear_box_rect()
        self._clear_stream_highlight()
        self.lbl_diag_readout.setText(tr("diag_hint_compact"))

    def shutdown_workers(self) -> None:
        """Cleanly wait for any running background analysis threads on window close."""
        for attr in ("_enc_worker", "_stream_worker", "_bin_worker"):
            w = getattr(self, attr, None)
            if w is not None and w.isRunning():
                w.wait(2500)

    def clear_all_highlights(self) -> None:
        """Clear encounter, stream, and wide-binary 3D highlights."""
        self.gl_widget.clear_encounter_highlight()
        self.gl_widget.clear_binary_links()
        self._clear_stream_highlight()
        if hasattr(self, "inline_plot"):
            self.inline_plot.clear_box_rect()
            self.inline_plot.update()

    # =========================================================================
    # Live Bilingual Retranslation
    # =========================================================================
    def retranslate_ui(self) -> None:
        is_de = get_language() == "de"
        self.subtabs.setTabText(0, tr("subtab_encounters"))
        self.subtabs.setTabText(1, tr("subtab_streams"))
        self.subtabs.setTabText(2, tr("subtab_binaries"))
        self.subtabs.setTabText(3, tr("subtab_diagrams"))

        # Encounters sub-tab
        self.lbl_enc_mode.setText(tr("lbl_enc_mode"))
        self.cmb_enc_mode.setItemText(0, tr("enc_mode_all"))
        self.cmb_enc_mode.setItemText(1, tr("enc_mode_target"))
        self.on_selected_star_changed(self.gl_widget.selected_id or self.gl_widget.focus_id or "sun")
        self.lbl_enc_dist.setText(tr("lbl_enc_dist"))
        self.lbl_enc_time.setText(tr("lbl_enc_time"))
        self.lbl_enc_max_d.setText(tr("lbl_enc_max_d"))
        self.spn_enc_max_d.setSuffix(" Lj" if is_de else " ly")
        self.lbl_enc_cat.setText(tr("lbl_enc_cat"))
        self.cmb_enc_cat.setItemText(0, tr("enc_cat_flyby"))
        self.cmb_enc_cat.setItemText(1, tr("enc_cat_binary"))
        self.cmb_enc_cat.setItemText(2, tr("enc_cat_all"))
        self.lbl_enc_max_v.setText(tr("lbl_enc_max_v"))
        self.chk_enc_exo.setText(tr("chk_enc_exo_only"))
        self.btn_enc_search.setText(tr("btn_enc_search"))
        self.btn_enc_clear.setText(tr("btn_enc_clear"))
        self.btn_enc_jump.setText(tr("btn_enc_jump"))
        self.tree_enc.setHeaderLabels([
            tr("col_enc_a"), tr("col_enc_b"), tr("col_enc_d"), tr("col_enc_yr"), tr("col_enc_dv")
        ])
        if self._last_enc_res is not None:
            self._populate_encounter_tree()
        else:
            self.lbl_enc_status.setText(tr("enc_status_idle"))

        # Streams sub-tab
        self.lbl_stream_mode.setText(tr("lbl_stream_mode"))
        self.cmb_stream_mode.setItemText(0, tr("stream_mode_known"))
        self.cmb_stream_mode.setItemText(1, tr("stream_mode_dbscan"))
        self.lbl_stream_dist.setText(tr("lbl_stream_dist"))
        self.lbl_stream_eps.setText(tr("lbl_stream_eps"))
        self.lbl_stream_minpts.setText(tr("lbl_stream_minpts"))
        self.btn_stream_run.setText(tr("btn_stream_run"))
        self.btn_stream_all.setText(tr("btn_stream_all3d"))
        self.btn_stream_clear.setText(tr("btn_stream_clear"))
        self.chk_stream_dim.setText(tr("chk_stream_dim"))
        self.chk_stream_trails.setText(tr("chk_stream_trails"))
        self.chk_stream_vecs.setText(tr("chk_stream_vecs"))
        self.tree_streams.setHeaderLabels([
            tr("col_stream_name"), tr("col_stream_n"), tr("col_stream_sig"), tr("col_stream_enr")
        ])
        self.txt_stream_detail.setPlaceholderText(tr("stream_detail_placeholder"))
        if self._last_stream_res is not None:
            self._populate_stream_tree()
            if self._active_stream_id == "__all__":
                self._render_overview_html()
            elif self._active_stream_id:
                grp = self._find_group(self._active_stream_id)
                if grp is not None:
                    self._render_stream_detail_html(grp)
        else:
            self.lbl_stream_summary.setText(tr("stream_summary_idle"))

        # Binaries sub-tab
        self.lbl_bin_dist.setText(tr("lbl_bin_dist"))
        self.lbl_bin_sep.setText(tr("lbl_bin_sep"))
        self.spn_bin_sep.setSuffix(" Lj" if is_de else " ly")
        self.lbl_bin_dv.setText(tr("lbl_bin_dv"))
        self.lbl_bin_mult.setText(tr("lbl_bin_mult"))
        self.cmb_bin_mult.setItemText(0, tr("bin_mult_all"))
        self.cmb_bin_mult.setItemText(1, tr("bin_mult_triples"))
        self.chk_bin_exo.setText(tr("chk_bin_exo"))
        self.chk_bin_bound.setText(tr("chk_bin_bound"))
        self.chk_bin_dim.setText(tr("chk_bin_dim"))
        self.btn_bin_search.setText(tr("btn_bin_search"))
        self.btn_bin_all.setText(tr("btn_bin_all3d"))
        self.btn_bin_clear.setText(tr("btn_enc_clear"))
        self.btn_bin_fly.setText(tr("btn_bin_fly"))
        self.tree_bin.setHeaderLabels([
            tr("col_bin_a"), tr("col_bin_b"), tr("col_bin_sep"), tr("col_bin_dv"), tr("col_bin_mult")
        ])
        if self._last_bin_res is not None:
            self._populate_binary_tree()
        else:
            self.lbl_bin_status.setText(tr("bin_status_idle"))

        # Diagrams sub-tab
        for ptype, k_lbl in [
            ("hrd", "diag_btn_hrd"),
            ("uv", "diag_btn_uv"),
            ("toomre", "diag_btn_toomre"),
            ("avr", "diag_btn_avr"),
            ("zprofile", "diag_btn_zprof"),
        ]:
            self._diag_btns[ptype].setText(tr(k_lbl))
        retranslate_hrd_mode_combo(self.cmb_diag_hrd)
        self.chk_diag_exo.setText(tr("diag_chk_exo"))
        self.chk_diag_stream.setText(tr("diag_chk_stream"))
        self.chk_diag_guides.setText(tr("diag_chk_guides"))
        self.btn_diag_popout.setText(tr("diag_btn_popout"))
        self.btn_diag_clear.setText(tr("btn_enc_clear"))
        self.lbl_diag_readout.setText(tr("diag_hint_compact"))
        self.inline_plot.update()
