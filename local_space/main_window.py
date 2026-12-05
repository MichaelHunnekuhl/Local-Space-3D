"""Main PySide6 GUI window for Local Space 3D Simulation (matching Solar System 3D design)."""

from __future__ import annotations

import html as html_lib
import json
import math
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np

from PySide6.QtCore import QEvent, QLocale, QObject, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QColor, QImage, QKeyEvent, QKeySequence, QPainter
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .analysis import (
    COLOR_MODES,
    PROGENITOR_MODES,
    classify_remnant_candidates,
    compute_sun_approach,
    simulate_sun_approach,
    rv_warning_reason,
    sun_approach_defined,
)
from .analysis_panel import AnalysisPanel
from .astrometry import PC_TO_LY, SPECTRAL_CLASSES
from .camera import SpaceCamera
from .catalog import ExoplanetRecord, LocalSpaceCatalog, StarRecord
from .diagrams import DiagramsDialog
from .dialogs import (
    DisplaySettingsDialog,
    ExoplanetSyncDialog,
    GaiaCatalogDialog,
    HelpControlsDialog,
)
from .gl_widget import LocalSpaceGLWidget
from .i18n import fmt_float, fmt_int, fmt_year, get_language, set_language, tr
from .recorder import GuiVideoRecorder, _RawFramePacket, _snapshot_qimage
from .spacemouse import SpaceMouseController
from .visual_settings import GRID_ANGLE_DIVISORS, VisualSettings, rgb_to_hex

# Speed units: (i18n key, years per second)
SPEED_UNITS: List[Tuple[str, float]] = [
    ("unit_yr", 1.0),
    ("unit_100yr", 100.0),
    ("unit_kyr", 1000.0),
    ("unit_10kyr", 10000.0),
    ("unit_100kyr", 100000.0),
]

# Close stellar encounter presets: (i18n key, year, star_id)
ENCOUNTER_PRESETS: List[Tuple[str, float, str]] = [
    ("enc_now", 2026.0, "sun"),
    ("enc_barnard", 11800.0, "barnards_star"),
    ("enc_alphacen", 29700.0, "alpha_cen_a"),
    ("enc_ross248", 38000.0, "ross_248"),
    ("enc_gliese445", 46000.0, "gliese_445"),
    ("enc_sirius", 62000.0, "sirius_a"),
    ("enc_scholz", -78400.0, "scholzs_star"),
    ("enc_gliese710", 1296000.0, "gliese_710"),
]


class _NumericTreeItem(QTreeWidgetItem):
    """QTreeWidgetItem supporting numeric sort keys via UserRole+1."""

    def __lt__(self, other: QTreeWidgetItem) -> bool:
        tree = self.treeWidget()
        col = tree.sortColumn() if tree else 0
        v1 = self.data(col, Qt.ItemDataRole.UserRole + 1)
        v2 = other.data(col, Qt.ItemDataRole.UserRole + 1)
        if v1 is not None and v2 is not None:
            return v1 < v2
        return self.text(col).casefold() < other.text(col).casefold()


def apply_number_locale(lang: str) -> QLocale:
    """Number format of all spin boxes follows the UI language ("2.5" in English, "2,5" in German)."""
    if lang == "en":
        loc = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
    else:
        loc = QLocale(QLocale.Language.German, QLocale.Country.Germany)
    loc.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
    QLocale.setDefault(loc)
    for top in QApplication.topLevelWidgets():
        for sb in top.findChildren(QAbstractSpinBox):
            sb.setLocale(loc)
    return loc


class _NoSliderWheelFilter(QObject):
    """Application-wide event filter for two input conveniences.

    1. Mouse-wheel events never modify a QSlider. If the hovered slider sits inside a QScrollArea
       (e.g. left control panel tabs), the wheel event is forwarded to the enclosing scroll area's
       viewport so scrolling still works.
    2. In decimal spin boxes, both "." and "," are accepted as decimal separator; the key is
       replaced by the separator of the current number format.
    """

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and event.text() in (".", ","):
            box = obj if isinstance(obj, QDoubleSpinBox) else obj.parent() if isinstance(obj, QLineEdit) else None
            if isinstance(box, QDoubleSpinBox):
                dp = box.locale().decimalPoint()
                if event.text() != dp:
                    QApplication.sendEvent(obj, QKeyEvent(QEvent.Type.KeyPress, 0, event.modifiers(), dp))
                    return True
        if event.type() == QEvent.Type.Wheel and isinstance(obj, QSlider):
            parent = obj.parentWidget()
            while parent is not None:
                if isinstance(parent, QAbstractScrollArea):
                    vp = parent.viewport()
                    if vp is not None:
                        QApplication.sendEvent(vp, event)
                    break
                parent = parent.parentWidget()
            return True
        return False


class MainWindow(QMainWindow):
    """Main window featuring a Windows menu bar, left 5-tab control panel, and right 3D viewport."""

    _spacemouse_button_signal = Signal(int)

    def __init__(self, app_dir: Path) -> None:
        super().__init__()
        self.app_dir = Path(app_dir)
        self._session_file = self.app_dir / "cache" / "session_state.json"

        # Prevent mouse-wheel scrolling from ever accidentally changing any QSlider across the GUI
        self._no_slider_wheel_filter = _NoSliderWheelFilter(self)
        app_inst = QApplication.instance()
        if app_inst is not None:
            app_inst.installEventFilter(self._no_slider_wheel_filter)

        # Load saved language preference (default: German)
        self._init_language_from_session()

        self.setWindowTitle(f"{tr('app_name')} v{__version__}")
        self.resize(1460, 880)
        self.setMinimumSize(1024, 640)

        # Core models & hardware controllers
        self.catalog = LocalSpaceCatalog(self.app_dir / "data", self.app_dir / "cache")
        self.recorder = GuiVideoRecorder(self.app_dir / "cache" / "recordings", fps=25)
        self.spacemouse = SpaceMouseController(
            dll_dir=self.app_dir,
            on_button_pressed=lambda btn: self._spacemouse_button_signal.emit(btn),
        )
        self._spacemouse_button_signal.connect(self._on_spacemouse_button)
        self.spacemouse.start()

        # State flags
        self._syncing_time_ui: bool = False
        self._speed_direction: float = 1.0
        self._normal_window_flags = self.windowFlags()
        self._is_borderless_fullscreen: bool = False
        self._pre_fs_was_maximized: bool = False
        self._pre_fs_geometry: Optional[QRect] = None
        self._rec_mode: str = GuiVideoRecorder.MODE_REALTIME
        self._rec_mode_menu_actions: List[QAction] = []
        self._cam_mode_menu_actions: List[QAction] = []
        self._lang_menu_actions: Dict[str, QAction] = {}
        self._menu_flag_actions: Dict[str, QAction] = {}
        self._diagrams_dialog: Optional[DiagramsDialog] = None

        # Central split layout: left control panel + right 3D OpenGL viewport
        self.gl_widget = LocalSpaceGLWidget(self.catalog, self.spacemouse, parent=self)
        self.left_panel = self._build_left_panel()

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.left_panel)
        self.splitter.addWidget(self.gl_widget)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([405, 1055])
        self.setCentralWidget(self.splitter)

        self._build_menubar()
        self._build_statusbar()

        # Connect 3D viewport signals
        self.gl_widget.star_selected.connect(self._on_gl_star_selected)
        self.gl_widget.star_focused.connect(self._on_gl_star_focused)
        self.gl_widget.epoch_updated.connect(self._on_gl_epoch_updated)
        self.gl_widget.stats_updated.connect(self._on_gl_stats_updated)
        self.gl_widget.animation_state_changed.connect(self._on_animation_state_changed)
        self.gl_widget.camera_mode_changed.connect(self._on_gl_camera_mode_changed)
        self.gl_widget.highlight_changed.connect(self._on_gl_highlight_changed)
        self.analysis_panel.open_diagrams_window_requested.connect(self._open_diagrams_dialog)

        # Populate lists & restore saved session
        self._restore_session_or_default()
        self._on_gl_camera_mode_changed(self.gl_widget.camera.mode)
        self._populate_star_list()
        self._populate_exoplanet_list()
        self._apply_speed_from_ui()
        self._update_star_info_panel(self.gl_widget.selected_id)
        self._update_exo_detail_panel(self.gl_widget.selected_id)
        self._update_header_subtitle()

        # 20 Hz SpaceMouse telemetry timer
        self._sm_ui_timer = QTimer(self)
        self._sm_ui_timer.setInterval(50)
        self._sm_ui_timer.timeout.connect(self._update_spacemouse_ui)
        self._sm_ui_timer.start()

        # 4 Hz non-GL Qt chrome capture timer for MP4 recording
        self._rec_timer = QTimer(self)
        self._rec_timer.setInterval(250)
        self._rec_timer.timeout.connect(self._on_rec_chrome_tick)
        self._rec_chrome_packet: Optional[_RawFramePacket] = None
        self._last_rec_ui_active: Optional[bool] = None
        self._last_rec_ui_sec: int = -1

    def _init_language_from_session(self) -> None:
        lang = "de"
        if self._session_file.exists():
            try:
                data = json.loads(self._session_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("language") in ("de", "en"):
                    lang = str(data["language"])
            except Exception:
                pass
        set_language(lang)
        apply_number_locale(lang)

    # =========================================================================
    # Top Windows Menu Bar
    # =========================================================================
    def _build_menubar(self) -> None:
        mb = self.menuBar()
        mb.clear()
        self._menu_flag_actions.clear()
        self._rec_mode_menu_actions.clear()
        self._cam_mode_menu_actions.clear()
        self._lang_menu_actions.clear()

        # --- FILE ---
        m_file = mb.addMenu(tr("menu_file"))
        act_save = QAction(tr("menu_save_state"), self)
        act_save.setShortcut(QKeySequence.StandardKey.Save)
        act_save.triggered.connect(self._save_state_json)
        m_file.addAction(act_save)

        act_load = QAction(tr("menu_load_state"), self)
        act_load.setShortcut(QKeySequence.StandardKey.Open)
        act_load.triggered.connect(self._load_state_json)
        m_file.addAction(act_load)

        m_file.addSeparator()
        act_shot = QAction(tr("menu_screenshot"), self)
        act_shot.setShortcut("Ctrl+P")
        act_shot.triggered.connect(self._save_screenshot)
        m_file.addAction(act_shot)

        self.act_record_video = QAction(tr("menu_record_start"), self)
        self.act_record_video.setShortcut("Ctrl+R")
        self.act_record_video.triggered.connect(self._toggle_video_recording)
        m_file.addAction(self.act_record_video)

        m_rec_mode = m_file.addMenu(tr("menu_record_mode"))
        rec_grp = QActionGroup(self)
        for idx, (m_val, k_lbl) in enumerate([
            (GuiVideoRecorder.MODE_REALTIME, "rec_mode_realtime"),
            (GuiVideoRecorder.MODE_SMOOTH_ACCEL, "rec_mode_smooth"),
        ]):
            a = QAction(tr(k_lbl), self, checkable=True, checked=(self._rec_mode == m_val))
            a.setEnabled(not self.recorder.is_recording)
            rec_grp.addAction(a)
            a.triggered.connect(lambda _=False, i=idx: self._set_record_mode_index(i))
            m_rec_mode.addAction(a)
            self._rec_mode_menu_actions.append(a)

        act_data_dir = QAction(tr("menu_open_data"), self)
        act_data_dir.triggered.connect(self._open_data_folder)
        m_file.addAction(act_data_dir)

        m_file.addSeparator()
        act_exit = QAction(tr("menu_exit"), self)
        act_exit.setShortcut("Ctrl+Q")
        act_exit.triggered.connect(self.close)
        m_file.addAction(act_exit)

        # --- VIEW ---
        m_view = mb.addMenu(tr("menu_view"))
        act_reset = QAction(tr("menu_cam_reset"), self)
        act_reset.setShortcut("R")
        act_reset.triggered.connect(lambda: self.gl_widget.set_camera_preset("reset"))
        m_view.addAction(act_reset)

        act_focus_sun = QAction(tr("menu_focus_sun"), self)
        act_focus_sun.triggered.connect(lambda: self.gl_widget.set_focus_star("sun", animate=True))
        m_view.addAction(act_focus_sun)

        act_clear = QAction(tr("menu_clear_selection"), self)
        act_clear.triggered.connect(self._clear_all_selection_and_highlights)
        m_view.addAction(act_clear)

        act_fly_tog = QAction(tr("menu_toggle_fly"), self)
        act_fly_tog.setShortcut("F")
        act_fly_tog.triggered.connect(self._toggle_camera_mode)
        m_view.addAction(act_fly_tog)

        m_view.addSeparator()
        for k_txt, preset, sc in [
            ("menu_preset_200", "overview200", "5"),
            ("menu_preset_150", "overview150", "4"),
            ("menu_preset_100", "overview", "1"),
            ("menu_preset_25", "near25", "2"),
            ("menu_preset_50", "mid50", "3"),
            ("menu_preset_top", "top", "T"),
            ("menu_preset_side", "side", "V"),
        ]:
            a = QAction(tr(k_txt), self)
            a.setShortcut(sc)
            a.triggered.connect(lambda _=False, p=preset: self._apply_camera_preset(p))
            m_view.addAction(a)

        m_view.addSeparator()
        act_disp = QAction(tr("menu_disp_settings"), self)
        act_disp.triggered.connect(self._open_display_settings)
        m_view.addAction(act_disp)

        m_view.addSeparator()
        flag_defs = [
            ("menu_labels", self.chk_labels, "show_labels"),
            ("menu_class_symbols", self.chk_class_symbols, "show_class_symbols"),
            ("menu_grid", self.chk_grid, "show_galactic_grid"),
            ("menu_shells", self.chk_shells, "show_distance_shells"),
            ("menu_stems", self.chk_stems, "show_height_stems"),
            ("menu_trails", self.chk_show_trails, "show_trails"),
            ("menu_vectors", self.chk_show_vectors, "show_velocity_vectors"),
            ("menu_exo_markers", self.chk_exo_rings, "show_exo_rings"),
            ("menu_hud", self.chk_hud, "show_hud"),
            ("menu_legend", self.chk_legend, "show_spectral_legend"),
        ]
        for k_txt, chk, attr in flag_defs:
            a = QAction(tr(k_txt), self, checkable=True, checked=chk.isChecked())
            a.toggled.connect(chk.setChecked)
            m_view.addAction(a)
            self._menu_flag_actions[attr] = a

        m_view.addSeparator()
        self.act_fullscreen = QAction(tr("menu_fullscreen"), self, checkable=True, checked=self._is_borderless_fullscreen)
        self.act_fullscreen.setShortcut("F11")
        self.act_fullscreen.toggled.connect(self._set_fullscreen)
        m_view.addAction(self.act_fullscreen)

        # --- STARS & DATA ---
        m_data = mb.addMenu(tr("menu_data"))
        act_gaia = QAction(tr("menu_gaia_expand"), self)
        act_gaia.triggered.connect(self._open_gaia_dialog)
        m_data.addAction(act_gaia)

        act_exo = QAction(tr("menu_exo_sync"), self)
        act_exo.triggered.connect(self._open_exoplanet_sync_dialog)
        m_data.addAction(act_exo)

        m_data.addSeparator()
        a_exo_only = QAction(tr("menu_filter_exo_only"), self, checkable=True, checked=self.chk_exo_only.isChecked())
        a_exo_only.toggled.connect(self.chk_exo_only.setChecked)
        m_data.addAction(a_exo_only)
        self._menu_flag_actions["only_exoplanet_hosts"] = a_exo_only

        m_data.addSeparator()
        act_find_enc = QAction(tr("menu_find_encounters"), self)
        act_find_enc.triggered.connect(lambda: self._open_analysis_subtab(0))
        m_data.addAction(act_find_enc)

        act_find_str = QAction(tr("menu_find_streams"), self)
        act_find_str.triggered.connect(lambda: self._open_analysis_subtab(1))
        m_data.addAction(act_find_str)

        act_find_bin = QAction(tr("menu_find_binaries"), self)
        act_find_bin.triggered.connect(lambda: self._open_analysis_subtab(2))
        m_data.addAction(act_find_bin)

        act_diag = QAction(tr("menu_diagrams"), self)
        act_diag.setShortcut("Ctrl+D")
        act_diag.triggered.connect(self._open_diagrams_dialog)
        m_data.addAction(act_diag)

        # --- TIME ---
        m_time = mb.addMenu(tr("menu_time"))
        act_play = QAction(tr("menu_play_pause"), self)
        act_play.setShortcut("Space")
        act_play.triggered.connect(self._play_forward_or_pause)
        m_time.addAction(act_play)

        act_now = QAction(tr("menu_jump_now"), self)
        act_now.triggered.connect(lambda: self._jump_to_epoch(2026.0))
        m_time.addAction(act_now)

        act_j2k = QAction(tr("menu_jump_j2000"), self)
        act_j2k.triggered.connect(lambda: self._jump_to_epoch(2000.0))
        m_time.addAction(act_j2k)

        m_enc = m_time.addMenu(tr("menu_encounters"))
        for k_enc, yr, sid in ENCOUNTER_PRESETS[1:]:
            a_e = QAction(tr(k_enc), self)
            a_e.triggered.connect(lambda _=False, y=yr, s=sid: self._apply_encounter_preset(y, s))
            m_enc.addAction(a_e)

        # --- CONTROLS ---
        m_ctrl = mb.addMenu(tr("menu_ctrl"))
        act_reconn = QAction(tr("menu_sm_reconn"), self)
        act_reconn.triggered.connect(self._reconnect_spacemouse)
        m_ctrl.addAction(act_reconn)

        m_ctrl.addSeparator()
        cm_grp = QActionGroup(self)
        is_fly = self.gl_widget.camera.mode == SpaceCamera.MODE_FLY
        a_fly = QAction(tr("menu_cam_fly"), self, checkable=True, checked=is_fly)
        a_orb = QAction(tr("menu_cam_orbit"), self, checkable=True, checked=not is_fly)
        cm_grp.addAction(a_fly)
        cm_grp.addAction(a_orb)
        a_fly.triggered.connect(lambda: self.gl_widget.set_camera_mode(SpaceCamera.MODE_FLY))
        a_orb.triggered.connect(lambda: self.gl_widget.set_camera_mode(SpaceCamera.MODE_ORBIT))
        m_ctrl.addAction(a_fly)
        m_ctrl.addAction(a_orb)
        self._cam_mode_menu_actions = [a_fly, a_orb]

        # --- LANGUAGE ---
        m_lang = mb.addMenu(tr("menu_language"))
        l_grp = QActionGroup(self)
        cur_lang = get_language()
        for code, k_lbl in (("de", "lang_de"), ("en", "lang_en")):
            al = QAction(tr(k_lbl), self, checkable=True, checked=(cur_lang == code))
            l_grp.addAction(al)
            al.triggered.connect(lambda _=False, c=code: self._set_ui_language(c))
            m_lang.addAction(al)
            self._lang_menu_actions[code] = al

        # --- HELP ---
        m_help = mb.addMenu(tr("menu_help"))
        act_help = QAction(tr("menu_help_controls"), self)
        act_help.setShortcut("F1")
        act_help.triggered.connect(lambda: HelpControlsDialog(self).exec())
        m_help.addAction(act_help)

        act_about = QAction(tr("menu_about"), self)
        act_about.triggered.connect(self._open_about_dialog)
        m_help.addAction(act_about)

        # Fullscreen corner exit button
        self._btn_exit_fullscreen = QPushButton(tr("btn_exit_fullscreen"))
        self._btn_exit_fullscreen.setStyleSheet(
            "QPushButton { padding: 3px 10px; margin: 2px 6px; font-size: 8.5pt; "
            "background-color: #1e3a5f; border: 1px solid #38bdf8; border-radius: 4px; }"
            "QPushButton:hover { background-color: #0284c7; color: #ffffff; }"
        )
        self._btn_exit_fullscreen.clicked.connect(lambda: self.act_fullscreen.setChecked(False))
        self._btn_exit_fullscreen.setVisible(self._is_borderless_fullscreen)
        mb.setCornerWidget(self._btn_exit_fullscreen, Qt.Corner.TopRightCorner)
        self._update_record_button_ui(force=True)

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self.lbl_status_epoch = QLabel(tr("status_epoch", ep=fmt_year(self.gl_widget.current_year)))
        self.lbl_status_focus = QLabel(tr("status_focus", name="Sonne", dist="0,0"))
        self.lbl_status_vis = QLabel(tr("status_visible", vis="--", tot="--"))
        self.lbl_status_fps = QLabel(tr("status_fps", fps="--"))
        self.lbl_status_sm = QLabel(tr("status_sm_search"))

        for w in (self.lbl_status_epoch, self.lbl_status_focus, self.lbl_status_vis, self.lbl_status_fps):
            w.setContentsMargins(6, 0, 12, 0)
            sb.addWidget(w)
        self.lbl_status_sm.setContentsMargins(6, 0, 8, 0)
        sb.addPermanentWidget(self.lbl_status_sm)

    # =========================================================================
    # Left Control Panel (6 Organized Tabs + Permanent MP4 Recorder)
    # =========================================================================
    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("LeftControlPanel")
        panel.setMinimumWidth(355)
        panel.setMaximumWidth(560)

        root = QVBoxLayout(panel)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Header row: Title + Permanent MP4 Video Record Button
        head_row = QHBoxLayout()
        head_row.setContentsMargins(0, 0, 0, 0)
        self.lbl_panel_header = QLabel(tr("panel_title"))
        self.lbl_panel_header.setStyleSheet(
            "font-size: 11.2pt; font-weight: 700; color: #7dd3fc; letter-spacing: 0.8px; padding: 2px 4px;"
        )
        head_row.addWidget(self.lbl_panel_header)
        head_row.addStretch()

        self.btn_record_video = QPushButton(tr("btn_record_idle"))
        self.btn_record_video.setToolTip(tr("tip_record"))
        self.btn_record_video.clicked.connect(self._toggle_video_recording)
        head_row.addWidget(self.btn_record_video)
        root.addLayout(head_row)

        # Recording mode selector
        rec_row = QHBoxLayout()
        rec_row.setContentsMargins(4, 0, 0, 0)
        rec_row.setSpacing(6)
        self.lbl_record_mode = QLabel(tr("lbl_record_mode"))
        self.lbl_record_mode.setStyleSheet("font-size: 8.2pt; color: #9cb3cc;")
        rec_row.addWidget(self.lbl_record_mode)
        self.cmb_record_mode = QComboBox()
        self.cmb_record_mode.addItems([tr("rec_mode_realtime"), tr("rec_mode_smooth")])
        self.cmb_record_mode.setToolTip(tr("tip_record_mode"))
        self.cmb_record_mode.setStyleSheet("font-size: 8.2pt;")
        self.cmb_record_mode.currentIndexChanged.connect(self._on_record_mode_changed)
        rec_row.addWidget(self.cmb_record_mode, 1)
        root.addLayout(rec_row)

        self.lbl_panel_subtitle = QLabel("")
        self.lbl_panel_subtitle.setStyleSheet("font-size: 8.0pt; color: #8da4c2; padding: 0 4px 4px 4px;")
        root.addWidget(self.lbl_panel_subtitle)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_tab_stars(), tr("tab_stars"))
        self.tabs.addTab(self._build_tab_exoplanets(), tr("tab_exo"))
        self.tabs.addTab(self._build_tab_time(), tr("tab_time"))
        self.tabs.addTab(self._build_tab_view(), tr("tab_view"))
        self.tabs.addTab(self._build_tab_spacemouse(), tr("tab_spacemouse"))
        self.analysis_panel = AnalysisPanel(self.catalog, self.gl_widget, parent=self)
        self.tabs.addTab(self.analysis_panel, tr("tab_analysis"))
        root.addWidget(self.tabs, 1)

        return panel

    # --- TAB 1: STARS ---
    def _build_tab_stars(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(6, 8, 6, 6)
        lay.setSpacing(6)

        self.txt_star_search = QLineEdit()
        self.txt_star_search.setPlaceholderText(tr("search_star_placeholder"))
        self.txt_star_search.setClearButtonEnabled(True)
        self.txt_star_search.textChanged.connect(self._populate_star_list)
        lay.addWidget(self.txt_star_search)

        sort_row = QHBoxLayout()
        self.lbl_sort_by = QLabel(tr("lbl_sort_by"))
        sort_row.addWidget(self.lbl_sort_by)
        self.cmb_star_sort = QComboBox()
        self.cmb_star_sort.addItems([
            tr("sort_distance"),
            tr("sort_brightness"),
            tr("sort_name"),
            tr("sort_exoplanets"),
            tr("sort_radius"),
            tr("sort_speed"),
        ])
        self.cmb_star_sort.currentIndexChanged.connect(self._populate_star_list)
        sort_row.addWidget(self.cmb_star_sort, 1)
        lay.addLayout(sort_row)

        exo_hosts_n = int(self.catalog.has_exo_mask.sum())
        self.chk_exo_only = QCheckBox(tr("chk_exo_only", n=exo_hosts_n))
        self.chk_exo_only.toggled.connect(self._on_exo_only_toggled)
        lay.addWidget(self.chk_exo_only)

        self.tree_stars = QTreeWidget()
        self.tree_stars.setHeaderLabels([
            tr("col_star_name"),
            tr("col_star_sp"),
            tr("col_star_dist"),
            tr("col_star_exo"),
        ])
        self.tree_stars.setAlternatingRowColors(True)
        self.tree_stars.setRootIsDecorated(False)
        self.tree_stars.setColumnWidth(0, 145)
        self.tree_stars.setColumnWidth(1, 68)
        self.tree_stars.setColumnWidth(2, 62)
        self.tree_stars.setColumnWidth(3, 38)
        self.tree_stars.itemClicked.connect(self._on_star_tree_clicked)
        self.tree_stars.itemDoubleClicked.connect(self._on_star_tree_double_clicked)
        lay.addWidget(self.tree_stars, 1)

        self.lbl_star_list_count = QLabel("")
        self.lbl_star_list_count.setStyleSheet("font-size: 7.9pt; color: #8da4c2;")
        lay.addWidget(self.lbl_star_list_count)

        self.btn_fly_star = QPushButton(tr("btn_fly_to_star"))
        self.btn_fly_star.setObjectName("PrimaryButton")
        self.btn_fly_star.clicked.connect(self._fly_to_selected_star)
        lay.addWidget(self.btn_fly_star)

        self.btn_expand_cat = QPushButton(tr("btn_expand_catalog"))
        self.btn_expand_cat.clicked.connect(self._open_gaia_dialog)
        lay.addWidget(self.btn_expand_cat)

        self.grp_star_info = QGroupBox(tr("grp_star_info"))
        v_inf = QVBoxLayout(self.grp_star_info)
        v_inf.setContentsMargins(6, 6, 6, 6)
        self.txt_star_info = QTextEdit()
        self.txt_star_info.setReadOnly(True)
        self.txt_star_info.setMinimumHeight(185)
        self.txt_star_info.setMaximumHeight(250)
        v_inf.addWidget(self.txt_star_info)
        lay.addWidget(self.grp_star_info)

        return tab

    # --- TAB 2: EXOPLANETS ---
    def _build_tab_exoplanets(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(6, 8, 6, 6)
        lay.setSpacing(6)

        self.lbl_exo_badge = QLabel("")
        self.lbl_exo_badge.setWordWrap(True)
        self.lbl_exo_badge.setStyleSheet(
            "font-size: 8.4pt; padding: 5px 8px; border-radius: 5px; "
            "background-color: #0d2b2b; color: #6ee7b7; border: 1px solid #10b981;"
        )
        lay.addWidget(self.lbl_exo_badge)

        self.txt_exo_search = QLineEdit()
        self.txt_exo_search.setPlaceholderText(tr("search_exo_placeholder"))
        self.txt_exo_search.setClearButtonEnabled(True)
        self.txt_exo_search.textChanged.connect(self._populate_exoplanet_list)
        lay.addWidget(self.txt_exo_search)

        self.chk_exo_hab = QCheckBox(tr("chk_exo_habitable"))
        self.chk_exo_hab.toggled.connect(self._populate_exoplanet_list)
        lay.addWidget(self.chk_exo_hab)

        self.tree_exo = QTreeWidget()
        self.tree_exo.setHeaderLabels([
            tr("col_exo_planet"),
            tr("col_exo_host"),
            tr("col_exo_dist"),
            tr("col_exo_rad"),
        ])
        self.tree_exo.setAlternatingRowColors(True)
        self.tree_exo.setRootIsDecorated(False)
        self.tree_exo.setColumnWidth(0, 125)
        self.tree_exo.setColumnWidth(1, 108)
        self.tree_exo.setColumnWidth(2, 48)
        self.tree_exo.setColumnWidth(3, 52)
        self.tree_exo.itemClicked.connect(self._on_exo_tree_clicked)
        self.tree_exo.itemDoubleClicked.connect(self._on_exo_tree_double_clicked)
        lay.addWidget(self.tree_exo, 1)

        self.btn_sync_exo = QPushButton(tr("btn_sync_exo"))
        self.btn_sync_exo.clicked.connect(self._open_exoplanet_sync_dialog)
        lay.addWidget(self.btn_sync_exo)

        self.grp_exo_detail = QGroupBox(tr("grp_exo_detail"))
        v_ed = QVBoxLayout(self.grp_exo_detail)
        v_ed.setContentsMargins(6, 6, 6, 6)
        self.txt_exo_detail = QTextEdit()
        self.txt_exo_detail.setReadOnly(True)
        self.txt_exo_detail.setMinimumHeight(170)
        self.txt_exo_detail.setMaximumHeight(245)
        self.txt_exo_detail.setPlaceholderText(tr("exo_detail_placeholder"))
        v_ed.addWidget(self.txt_exo_detail)
        lay.addWidget(self.grp_exo_detail)

        return tab

    # --- TAB 3: TIME & EVOLUTION ---
    def _build_tab_time(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(8)

        # Epoch group
        self.grp_epoch = QGroupBox(tr("grp_epoch"))
        v_ep = QVBoxLayout(self.grp_epoch)

        ep_row = QHBoxLayout()
        self.lbl_epoch_yr = QLabel(tr("lbl_epoch_year"))
        ep_row.addWidget(self.lbl_epoch_yr)
        self.spn_epoch = QDoubleSpinBox()
        self.spn_epoch.setRange(-5_000_000.0, 5_000_000.0)
        self.spn_epoch.setDecimals(0)
        self.spn_epoch.setSingleStep(1000.0)
        self.spn_epoch.setValue(2026.0)
        self.spn_epoch.valueChanged.connect(self._on_user_epoch_changed)
        ep_row.addWidget(self.spn_epoch, 1)
        v_ep.addLayout(ep_row)

        q_row = QHBoxLayout()
        self.btn_now = QPushButton(tr("btn_now"))
        self.btn_now.clicked.connect(lambda: self._jump_to_epoch(2026.0))
        q_row.addWidget(self.btn_now)
        self.btn_j2000 = QPushButton(tr("btn_j2000"))
        self.btn_j2000.clicked.connect(lambda: self._jump_to_epoch(2000.0))
        q_row.addWidget(self.btn_j2000)
        v_ep.addLayout(q_row)

        self.cmb_encounters = QComboBox()
        self.cmb_encounters.addItem(tr("cmb_enc_prompt"))
        for k_enc, _, _ in ENCOUNTER_PRESETS[1:]:
            self.cmb_encounters.addItem(tr(k_enc))
        self.cmb_encounters.currentIndexChanged.connect(self._on_encounter_combo_chosen)
        v_ep.addWidget(self.cmb_encounters)
        lay.addWidget(self.grp_epoch)

        # Playback & Speed
        self.grp_play = QGroupBox(tr("grp_anim"))
        v_play = QVBoxLayout(self.grp_play)

        ctrl_row = QHBoxLayout()
        self.btn_rev = QPushButton("◀◀")
        self.btn_rev.setToolTip(tr("tip_play_rev"))
        self.btn_rev.clicked.connect(self._play_reverse)
        ctrl_row.addWidget(self.btn_rev)

        self.btn_play_pause = QPushButton(tr("btn_play"))
        self.btn_play_pause.setObjectName("PrimaryButton")
        self.btn_play_pause.clicked.connect(self._play_forward_or_pause)
        ctrl_row.addWidget(self.btn_play_pause, 1)

        self.btn_step_back = QPushButton("-1")
        self.btn_step_back.setToolTip(tr("tip_step_back"))
        self.btn_step_back.clicked.connect(lambda: self._step_epoch(-1.0))
        ctrl_row.addWidget(self.btn_step_back)

        self.btn_step_fwd = QPushButton("+1")
        self.btn_step_fwd.setToolTip(tr("tip_step_fwd"))
        self.btn_step_fwd.clicked.connect(lambda: self._step_epoch(1.0))
        ctrl_row.addWidget(self.btn_step_fwd)
        v_play.addLayout(ctrl_row)

        f_spd = QFormLayout()
        self.lbl_speed_unit = QLabel(tr("lbl_unit"))
        self.cmb_speed_unit = QComboBox()
        for k_u, _ in SPEED_UNITS:
            self.cmb_speed_unit.addItem(tr(k_u))
        self.cmb_speed_unit.setCurrentIndex(2)  # Millennia (kyr) / s
        self.cmb_speed_unit.currentIndexChanged.connect(self._apply_speed_from_ui)
        f_spd.addRow(self.lbl_speed_unit, self.cmb_speed_unit)

        self.lbl_speed_factor = QLabel(tr("lbl_factor"))
        self.spn_speed_val = QDoubleSpinBox()
        self.spn_speed_val.setRange(0.1, 100.0)
        self.spn_speed_val.setDecimals(1)
        self.spn_speed_val.setSingleStep(0.5)
        self.spn_speed_val.setValue(2.0)
        self.spn_speed_val.valueChanged.connect(self._on_speed_spin_changed)
        f_spd.addRow(self.lbl_speed_factor, self.spn_speed_val)

        self.lbl_kin_mode = QLabel(tr("lbl_kin_mode"))
        self.cmb_kin_mode = QComboBox()
        self.cmb_kin_mode.addItems([tr("kin_linear"), tr("kin_epicyclic")])
        self.cmb_kin_mode.currentIndexChanged.connect(self._on_kinematics_mode_changed)
        f_spd.addRow(self.lbl_kin_mode, self.cmb_kin_mode)
        v_play.addLayout(f_spd)

        self.sld_speed = QSlider(Qt.Orientation.Horizontal)
        self.sld_speed.setRange(1, 200)
        self.sld_speed.setValue(20)
        self.sld_speed.valueChanged.connect(self._on_speed_slider_changed)
        v_play.addWidget(self.sld_speed)

        self.lbl_speed_dir = QLabel("")
        self.lbl_speed_dir.setStyleSheet("color: #93c5fd; font-size: 8.4pt;")
        v_play.addWidget(self.lbl_speed_dir)
        lay.addWidget(self.grp_play)

        # 3D Motion Trails & Velocity Vectors
        self.grp_trails = QGroupBox(tr("grp_trails"))
        f_tr = QFormLayout(self.grp_trails)

        self.chk_show_trails = QCheckBox(tr("chk_show_trails"))
        self.chk_show_trails.setChecked(True)
        self.chk_show_trails.toggled.connect(lambda v: self._set_gl_flag("show_trails", v, trails=True))
        f_tr.addRow(self.chk_show_trails)

        self.lbl_trail_scope = QLabel(tr("lbl_trail_scope"))
        self.cmb_trail_scope = QComboBox()
        self.cmb_trail_scope.addItems([
            tr("trail_scope_sel"),
            tr("trail_scope_bright"),
            tr("trail_scope_exo"),
        ])
        self.cmb_trail_scope.setCurrentIndex(1)
        self.cmb_trail_scope.currentIndexChanged.connect(self._on_trail_scope_changed)
        f_tr.addRow(self.lbl_trail_scope, self.cmb_trail_scope)

        self.lbl_trail_span = QLabel(tr("lbl_trail_span"))
        self.spn_trail_span = QSpinBox()
        self.spn_trail_span.setRange(5, 2000)
        self.spn_trail_span.setSingleStep(25)
        self.spn_trail_span.setValue(50)
        self.spn_trail_span.setSuffix(" kyr")
        self.spn_trail_span.valueChanged.connect(self._on_trail_span_changed)
        f_tr.addRow(self.lbl_trail_span, self.spn_trail_span)

        self.chk_show_vectors = QCheckBox(tr("chk_show_vectors"))
        self.chk_show_vectors.setChecked(False)
        self.chk_show_vectors.toggled.connect(lambda v: self._set_gl_flag("show_velocity_vectors", v))
        f_tr.addRow(self.chk_show_vectors)
        lay.addWidget(self.grp_trails)

        # Time Range & Loop
        self.grp_range = QGroupBox(tr("grp_range"))
        v_rng = QVBoxLayout(self.grp_range)

        self.chk_use_range = QCheckBox(tr("chk_use_range"))
        self.chk_use_range.toggled.connect(self._on_range_settings_changed)
        v_rng.addWidget(self.chk_use_range)

        f_rng = QFormLayout()
        self.lbl_range_start = QLabel(tr("lbl_start"))
        self.spn_range_start = QDoubleSpinBox()
        self.spn_range_start.setRange(-5_000_000.0, 5_000_000.0)
        self.spn_range_start.setDecimals(0)
        self.spn_range_start.setSingleStep(10000.0)
        self.spn_range_start.setValue(-100000.0)
        self.spn_range_start.valueChanged.connect(self._on_range_settings_changed)
        f_rng.addRow(self.lbl_range_start, self.spn_range_start)

        self.lbl_range_end = QLabel(tr("lbl_end"))
        self.spn_range_end = QDoubleSpinBox()
        self.spn_range_end.setRange(-5_000_000.0, 5_000_000.0)
        self.spn_range_end.setDecimals(0)
        self.spn_range_end.setSingleStep(10000.0)
        self.spn_range_end.setValue(100000.0)
        self.spn_range_end.valueChanged.connect(self._on_range_settings_changed)
        f_rng.addRow(self.lbl_range_end, self.spn_range_end)
        v_rng.addLayout(f_rng)

        self.chk_loop_range = QCheckBox(tr("chk_loop_range"))
        self.chk_loop_range.setChecked(True)
        self.chk_loop_range.toggled.connect(self._on_range_settings_changed)
        v_rng.addWidget(self.chk_loop_range)

        self.sld_timeline = QSlider(Qt.Orientation.Horizontal)
        self.sld_timeline.setRange(0, 1000)
        self.sld_timeline.setValue(500)
        self.sld_timeline.sliderMoved.connect(self._on_timeline_scrubbed)
        v_rng.addWidget(self.sld_timeline)

        self.btn_range_start = QPushButton(tr("btn_start_range"))
        self.btn_range_start.clicked.connect(self._start_range_animation)
        v_rng.addWidget(self.btn_range_start)
        lay.addWidget(self.grp_range)

        lay.addStretch()
        scroll.setWidget(content)
        return scroll

    # --- TAB 4: VIEW & FILTERS ---
    def _build_tab_view(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(8)

        # Language & Navigation
        self.grp_nav = QGroupBox(tr("grp_nav_lang"))
        f_nav = QFormLayout(self.grp_nav)

        self.lbl_language = QLabel(tr("lbl_language"))
        self.cmb_language = QComboBox()
        self.cmb_language.addItems([tr("lang_de"), tr("lang_en")])
        self.cmb_language.setCurrentIndex(0 if get_language() == "de" else 1)
        self.cmb_language.currentIndexChanged.connect(lambda idx: self._set_ui_language("de" if idx == 0 else "en"))
        f_nav.addRow(self.lbl_language, self.cmb_language)

        self.lbl_cam_mode = QLabel(tr("lbl_cam_mode"))
        self.cmb_cam_mode = QComboBox()
        self.cmb_cam_mode.addItems([tr("cam_mode_fly"), tr("cam_mode_orbit")])
        self.cmb_cam_mode.setCurrentIndex(0 if self.gl_widget.camera.mode == SpaceCamera.MODE_FLY else 1)
        self.cmb_cam_mode.currentIndexChanged.connect(
            lambda idx: self.gl_widget.set_camera_mode(SpaceCamera.MODE_FLY if idx == 0 else SpaceCamera.MODE_ORBIT)
        )
        f_nav.addRow(self.lbl_cam_mode, self.cmb_cam_mode)

        self.lbl_fly_speed = QLabel(tr("lbl_fly_speed"))
        self.sld_fly_speed = QSlider(Qt.Orientation.Horizontal)
        self.sld_fly_speed.setRange(5, 120)
        self.sld_fly_speed.setValue(22)
        self.sld_fly_speed.valueChanged.connect(lambda v: setattr(self.gl_widget.camera, "flight_speed_ly_s", float(v)))
        f_nav.addRow(self.lbl_fly_speed, self.sld_fly_speed)

        self.lbl_mouse_zoom = QLabel(tr("lbl_mouse_zoom"))
        mz_row = QHBoxLayout()
        mz_row.setContentsMargins(0, 0, 0, 0)
        self.sld_mouse_zoom = QSlider(Qt.Orientation.Horizontal)
        self.sld_mouse_zoom.setRange(20, 350)
        self.sld_mouse_zoom.setValue(100)
        self.sld_mouse_zoom.valueChanged.connect(self._on_mouse_zoom_changed)
        mz_row.addWidget(self.sld_mouse_zoom, 1)
        self.lbl_mouse_zoom_val = QLabel("100 %")
        self.lbl_mouse_zoom_val.setFixedWidth(44)
        self.lbl_mouse_zoom_val.setStyleSheet("color: #93c5fd; font-size: 8.2pt;")
        mz_row.addWidget(self.lbl_mouse_zoom_val)
        f_nav.addRow(self.lbl_mouse_zoom, mz_row)
        lay.addWidget(self.grp_nav)

        # Star visual scaling & distance/magnitude filter
        self.grp_star_vis = QGroupBox(tr("grp_star_vis"))
        f_sv = QFormLayout(self.grp_star_vis)

        self.lbl_color_mode = QLabel(tr("lbl_color_mode"))
        self.cmb_color_mode = QComboBox()
        self.cmb_color_mode.addItems([
            tr("color_mode_spectral"),
            tr("color_mode_speed"),
            tr("color_mode_population"),
            tr("color_mode_vertical_w"),
            tr("color_mode_stream"),
        ])
        self.cmb_color_mode.currentIndexChanged.connect(self._on_color_mode_changed)
        f_sv.addRow(self.lbl_color_mode, self.cmb_color_mode)

        self.lbl_size_mode = QLabel(tr("lbl_size_mode"))
        self.cmb_size_mode = QComboBox()
        self.cmb_size_mode.addItems([tr("size_mode_radius"), tr("size_mode_lum")])
        self.cmb_size_mode.currentIndexChanged.connect(self._on_size_mode_changed)
        f_sv.addRow(self.lbl_size_mode, self.cmb_size_mode)

        self.lbl_star_size = QLabel(tr("lbl_star_size"))
        self.sld_star_size = QSlider(Qt.Orientation.Horizontal)
        self.sld_star_size.setRange(35, 250)
        self.sld_star_size.setValue(100)
        self.sld_star_size.valueChanged.connect(self._on_star_size_changed)
        f_sv.addRow(self.lbl_star_size, self.sld_star_size)

        self.lbl_star_glow = QLabel(tr("lbl_star_glow"))
        self.sld_star_glow = QSlider(Qt.Orientation.Horizontal)
        self.sld_star_glow.setRange(25, 220)
        self.sld_star_glow.setValue(100)
        self.sld_star_glow.valueChanged.connect(self._on_star_glow_changed)
        f_sv.addRow(self.lbl_star_glow, self.sld_star_glow)

        self.lbl_max_dist_title = QLabel(tr("lbl_max_dist"))
        self.sld_max_dist = QSlider(Qt.Orientation.Horizontal)
        self.sld_max_dist.setRange(10, int(max(200, self.catalog.max_loaded_distance_ly)))
        self.sld_max_dist.setValue(200)
        self.sld_max_dist.valueChanged.connect(self._on_max_dist_changed)
        f_sv.addRow(self.lbl_max_dist_title, self.sld_max_dist)

        self.lbl_max_dist_val = QLabel("200 Lj" if get_language() == "de" else "200 ly")
        self.lbl_max_dist_val.setStyleSheet("color: #93c5fd; font-size: 8.2pt;")
        f_sv.addRow("", self.lbl_max_dist_val)

        self.lbl_max_mag_title = QLabel(tr("lbl_max_mag"))
        self.sld_max_mag = QSlider(Qt.Orientation.Horizontal)
        self.sld_max_mag.setRange(40, 200)  # 4.0 .. 20.0 mag
        self.sld_max_mag.setValue(190)
        self.sld_max_mag.valueChanged.connect(self._on_max_mag_changed)
        f_sv.addRow(self.lbl_max_mag_title, self.sld_max_mag)

        self.lbl_max_mag_val = QLabel("≤ 19,0 mag")
        self.lbl_max_mag_val.setStyleSheet("color: #93c5fd; font-size: 8.2pt;")
        f_sv.addRow("", self.lbl_max_mag_val)
        lay.addWidget(self.grp_star_vis)

        # Spectral class filter checkboxes
        self.grp_spec = QGroupBox(tr("grp_spectral_filter"))
        g_sp = QGridLayout(self.grp_spec)
        self._spec_checks: Dict[str, QCheckBox] = {}
        spec_groups = [
            ("O", "O", 0, 0, 1, 1),
            ("B", "B", 0, 1, 1, 1),
            ("A", "A", 0, 2, 1, 1),
            ("F", "F", 0, 3, 1, 1),
            ("G", "G", 1, 0, 1, 1),
            ("K", "K", 1, 1, 1, 1),
            ("M", "M", 1, 2, 1, 1),
            ("L", "L", 1, 3, 1, 1),
            ("T", "T", 2, 0, 1, 1),
            ("Y", "Y", 2, 1, 1, 1),
            ("RG", tr("spec_rg"), 3, 0, 1, 2),
            ("D", tr("spec_d"), 3, 2, 1, 2),
            ("NS", tr("spec_ns"), 4, 0, 1, 4),
        ]
        for code, lbl_txt, r, c, rs, cs in spec_groups:
            cb = QCheckBox(lbl_txt)
            cb.setChecked(True)
            cb.toggled.connect(self._on_spectral_filter_changed)
            g_sp.addWidget(cb, r, c, rs, cs)
            self._spec_checks[code] = cb
        lay.addWidget(self.grp_spec)

        # Core-Collapse Remnant Progenitors (Neutron Star / Black Hole Candidates)
        self.grp_progenitors = QGroupBox(tr("grp_progenitors"))
        v_pg = QVBoxLayout(self.grp_progenitors)
        v_pg.setSpacing(5)
        f_pg = QFormLayout()
        self.lbl_prog_mode = QLabel(tr("lbl_prog_mode"))
        self.cmb_prog_mode = QComboBox()
        self.cmb_prog_mode.addItems([
            tr("prog_mode_none"),
            tr("prog_mode_ns"),
            tr("prog_mode_bh"),
            tr("prog_mode_both"),
        ])
        self.cmb_prog_mode.currentIndexChanged.connect(self._on_progenitor_filter_changed)
        f_pg.addRow(self.lbl_prog_mode, self.cmb_prog_mode)
        v_pg.addLayout(f_pg)

        self.chk_prog_binaries = QCheckBox(tr("chk_prog_binaries"))
        self.chk_prog_binaries.setChecked(True)
        self.chk_prog_binaries.toggled.connect(self._on_progenitor_filter_changed)
        v_pg.addWidget(self.chk_prog_binaries)

        self.chk_prog_isolate = QCheckBox(tr("chk_prog_isolate"))
        self.chk_prog_isolate.setChecked(False)
        self.chk_prog_isolate.setEnabled(False)
        self.chk_prog_isolate.toggled.connect(self._on_progenitor_filter_changed)
        v_pg.addWidget(self.chk_prog_isolate)

        self.lbl_prog_info = QLabel("")
        self.lbl_prog_info.setWordWrap(True)
        self.lbl_prog_info.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_prog_info.setOpenExternalLinks(False)
        self.lbl_prog_info.linkActivated.connect(self._on_progenitor_link_clicked)
        self.lbl_prog_info.setStyleSheet(
            "font-size: 7.9pt; color: #c4b5fd; background: #131126; "
            "border: 1px solid #312e81; border-radius: 5px; padding: 5px 6px;"
        )
        v_pg.addWidget(self.lbl_prog_info)
        self._update_progenitor_summary()
        lay.addWidget(self.grp_progenitors)

        # Overlays & Orientation
        self.grp_overlays = QGroupBox(tr("grp_overlays"))
        v_ov = QVBoxLayout(self.grp_overlays)

        self.chk_grid = QCheckBox(tr("chk_grid"))
        self.chk_grid.setChecked(True)
        self.chk_grid.toggled.connect(lambda v: self._set_gl_flag("show_galactic_grid", v))
        v_ov.addWidget(self.chk_grid)

        self.chk_shells = QCheckBox(tr("chk_shells"))
        self.chk_shells.setChecked(True)
        self.chk_shells.toggled.connect(lambda v: self._set_gl_flag("show_distance_shells", v))
        v_ov.addWidget(self.chk_shells)

        self.chk_stems = QCheckBox(tr("chk_stems"))
        self.chk_stems.setChecked(False)
        self.chk_stems.toggled.connect(lambda v: self._set_gl_flag("show_height_stems", v))
        v_ov.addWidget(self.chk_stems)

        self.chk_labels = QCheckBox(tr("chk_labels"))
        self.chk_labels.setChecked(True)
        self.chk_labels.toggled.connect(lambda v: self._set_gl_flag("show_labels", v))
        v_ov.addWidget(self.chk_labels)

        self.chk_class_symbols = QCheckBox(tr("chk_class_symbols"))
        self.chk_class_symbols.setChecked(True)
        self.chk_class_symbols.toggled.connect(lambda v: self._set_gl_flag("show_class_symbols", v))
        v_ov.addWidget(self.chk_class_symbols)

        self.chk_exo_rings = QCheckBox(tr("chk_exo_rings"))
        self.chk_exo_rings.setChecked(True)
        self.chk_exo_rings.toggled.connect(lambda v: self._set_gl_flag("show_exo_rings", v))
        v_ov.addWidget(self.chk_exo_rings)

        self.chk_exo_orbits = QCheckBox(tr("chk_exo_orbits"))
        self.chk_exo_orbits.setChecked(True)
        self.chk_exo_orbits.toggled.connect(lambda v: self._set_gl_flag("show_exo_orbits", v))
        v_ov.addWidget(self.chk_exo_orbits)

        self.chk_bg_sky = QCheckBox(tr("chk_bg_sky"))
        self.chk_bg_sky.setChecked(True)
        self.chk_bg_sky.toggled.connect(lambda v: self._set_gl_flag("show_bg_sky", v))
        v_ov.addWidget(self.chk_bg_sky)

        self.chk_hud = QCheckBox(tr("chk_hud"))
        self.chk_hud.setChecked(True)
        self.chk_hud.toggled.connect(lambda v: self._set_gl_flag("show_hud", v))
        v_ov.addWidget(self.chk_hud)

        self.chk_legend = QCheckBox(tr("chk_legend"))
        self.chk_legend.setChecked(True)
        self.chk_legend.toggled.connect(lambda v: self._set_gl_flag("show_spectral_legend", v))
        v_ov.addWidget(self.chk_legend)

        self.btn_disp_settings = QPushButton(tr("btn_disp_settings"))
        self.btn_disp_settings.clicked.connect(self._open_display_settings)
        v_ov.addWidget(self.btn_disp_settings)
        lay.addWidget(self.grp_overlays)

        # Galactic Grid spacing, surface color & transparency
        self.grp_grid_cfg = QGroupBox(tr("grp_grid_settings"))
        f_gr = QFormLayout(self.grp_grid_cfg)

        self.lbl_grid_radial = QLabel(tr("lbl_grid_radial"))
        self.spn_grid_radial = QSpinBox()
        self.spn_grid_radial.setRange(5, 150)
        self.spn_grid_radial.setSingleStep(5)
        self.spn_grid_radial.setValue(25)
        self.spn_grid_radial.setSuffix(" Lj" if get_language() == "de" else " ly")
        self.spn_grid_radial.valueChanged.connect(self._on_grid_radial_changed)
        f_gr.addRow(self.lbl_grid_radial, self.spn_grid_radial)

        self.lbl_grid_angle = QLabel(tr("lbl_grid_angle"))
        self.cmb_grid_angle = QComboBox()
        for deg in GRID_ANGLE_DIVISORS:
            self.cmb_grid_angle.addItem(f"{deg}°", deg)
        self.cmb_grid_angle.setCurrentIndex(self.cmb_grid_angle.findData(30))
        self.cmb_grid_angle.currentIndexChanged.connect(self._on_grid_angle_changed)
        f_gr.addRow(self.lbl_grid_angle, self.cmb_grid_angle)

        self.lbl_grid_trans = QLabel(tr("lbl_grid_surface_trans"))
        gt_row = QHBoxLayout()
        gt_row.setContentsMargins(0, 0, 0, 0)
        self.sld_grid_trans = QSlider(Qt.Orientation.Horizontal)
        self.sld_grid_trans.setRange(0, 100)
        self.sld_grid_trans.setSingleStep(1)
        self.sld_grid_trans.setPageStep(5)
        self.sld_grid_trans.setValue(95)
        self.sld_grid_trans.valueChanged.connect(self._on_grid_trans_changed)
        gt_row.addWidget(self.sld_grid_trans, 1)
        self.lbl_grid_trans_val = QLabel("95 %")
        self.lbl_grid_trans_val.setFixedWidth(44)
        self.lbl_grid_trans_val.setStyleSheet("color: #93c5fd; font-size: 8.2pt;")
        gt_row.addWidget(self.lbl_grid_trans_val)
        f_gr.addRow(self.lbl_grid_trans, gt_row)

        self.lbl_grid_surf_color = QLabel(tr("lbl_grid_surface_color"))
        self.btn_grid_surf_color = QPushButton("#FFFFFF")
        self.btn_grid_surf_color.clicked.connect(self._pick_grid_surface_color)
        f_gr.addRow(self.lbl_grid_surf_color, self.btn_grid_surf_color)
        self._sync_grid_ui_from_settings()
        lay.addWidget(self.grp_grid_cfg)

        # Camera Presets
        self.grp_cam = QGroupBox(tr("grp_cam_presets"))
        g_cam = QGridLayout(self.grp_cam)
        self._cam_preset_btns: Dict[str, QPushButton] = {}
        for k_txt, p, r, c in [
            ("btn_cam_200", "overview200", 0, 0),
            ("btn_cam_150", "overview150", 0, 1),
            ("btn_cam_100", "overview", 1, 0),
            ("btn_cam_25", "near25", 1, 1),
            ("btn_cam_top", "top", 2, 0),
            ("btn_cam_side", "side", 2, 1),
        ]:
            b = QPushButton(tr(k_txt))
            b.clicked.connect(lambda _=False, pr=p: self._apply_camera_preset(pr))
            g_cam.addWidget(b, r, c)
            self._cam_preset_btns[k_txt] = b
        lay.addWidget(self.grp_cam)

        lay.addStretch()
        scroll.setWidget(content)
        return scroll

    # --- TAB 5: 3DCONNEXION SPACEMOUSE ---
    def _build_tab_spacemouse(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(8)

        self.grp_sm_conn = QGroupBox(tr("grp_sm_conn"))
        v_conn = QVBoxLayout(self.grp_sm_conn)
        self.lbl_sm_badge = QLabel(self.spacemouse.status_message)
        self.lbl_sm_badge.setObjectName("BadgeDisconnected")
        self.lbl_sm_badge.setWordWrap(True)
        v_conn.addWidget(self.lbl_sm_badge)

        row_c = QHBoxLayout()
        self.chk_sm_enabled = QCheckBox(tr("chk_sm_enabled"))
        self.chk_sm_enabled.setChecked(True)
        self.chk_sm_enabled.toggled.connect(lambda v: setattr(self.spacemouse.config, "enabled", v))
        row_c.addWidget(self.chk_sm_enabled)
        self.btn_sm_reconn = QPushButton(tr("btn_sm_reconn"))
        self.btn_sm_reconn.clicked.connect(self._reconnect_spacemouse)
        row_c.addWidget(self.btn_sm_reconn)
        v_conn.addLayout(row_c)
        lay.addWidget(self.grp_sm_conn)

        self.grp_sm_cfg = QGroupBox(tr("grp_sm_cfg"))
        f_cfg = QFormLayout(self.grp_sm_cfg)

        self.lbl_sm_mode = QLabel(tr("lbl_mode"))
        self.cmb_sm_mode = QComboBox()
        self.cmb_sm_mode.addItems([tr("sm_mode_fly"), tr("sm_mode_orbit")])
        self.cmb_sm_mode.setCurrentIndex(0 if self.gl_widget.camera.mode == SpaceCamera.MODE_FLY else 1)
        self.cmb_sm_mode.currentIndexChanged.connect(self._on_sm_mode_changed)
        f_cfg.addRow(self.lbl_sm_mode, self.cmb_sm_mode)

        self.lbl_sm_zoom_axis = QLabel(tr("lbl_sm_zoom_axis"))
        self.cmb_sm_zoom_axis = QComboBox()
        self.cmb_sm_zoom_axis.addItems([tr("sm_zoom_vertical"), tr("sm_zoom_depth")])
        self.cmb_sm_zoom_axis.currentIndexChanged.connect(
            lambda idx: setattr(self.spacemouse.config, "zoom_axis", "vertical" if idx == 0 else "depth")
        )
        f_cfg.addRow(self.lbl_sm_zoom_axis, self.cmb_sm_zoom_axis)

        self.lbl_sm_cable = QLabel(tr("lbl_sm_cable"))
        self.cmb_sm_cable = QComboBox()
        self.cmb_sm_cable.addItems([tr("sm_cable_toward"), tr("sm_cable_away")])
        self.cmb_sm_cable.currentIndexChanged.connect(
            lambda idx: setattr(
                self.spacemouse.config,
                "cable_orientation",
                "toward_user" if idx == 0 else "away_from_user",
            )
        )
        f_cfg.addRow(self.lbl_sm_cable, self.cmb_sm_cable)

        self.lbl_sm_rot = QLabel(tr("lbl_sm_rot"))
        self.sld_sm_rot = QSlider(Qt.Orientation.Horizontal)
        self.sld_sm_rot.setRange(20, 300)
        self.sld_sm_rot.setValue(100)
        self.sld_sm_rot.valueChanged.connect(lambda v: setattr(self.spacemouse.config, "rotation_sensitivity", v / 100.0))
        f_cfg.addRow(self.lbl_sm_rot, self.sld_sm_rot)

        self.lbl_sm_zoom = QLabel(tr("lbl_sm_zoom"))
        self.sld_sm_zoom = QSlider(Qt.Orientation.Horizontal)
        self.sld_sm_zoom.setRange(20, 300)
        self.sld_sm_zoom.setValue(100)
        self.sld_sm_zoom.valueChanged.connect(lambda v: setattr(self.spacemouse.config, "zoom_sensitivity", v / 100.0))
        f_cfg.addRow(self.lbl_sm_zoom, self.sld_sm_zoom)

        self.lbl_sm_pan = QLabel(tr("lbl_sm_pan"))
        self.sld_sm_pan = QSlider(Qt.Orientation.Horizontal)
        self.sld_sm_pan.setRange(20, 300)
        self.sld_sm_pan.setValue(100)
        self.sld_sm_pan.valueChanged.connect(lambda v: setattr(self.spacemouse.config, "translation_sensitivity", v / 100.0))
        f_cfg.addRow(self.lbl_sm_pan, self.sld_sm_pan)

        self.lbl_sm_dz = QLabel(tr("lbl_sm_dz"))
        self.sld_sm_dz = QSlider(Qt.Orientation.Horizontal)
        self.sld_sm_dz.setRange(0, 25)
        self.sld_sm_dz.setValue(6)
        self.sld_sm_dz.valueChanged.connect(lambda v: setattr(self.spacemouse.config, "deadzone", v / 100.0))
        f_cfg.addRow(self.lbl_sm_dz, self.sld_sm_dz)
        lay.addWidget(self.grp_sm_cfg)

        self.grp_sm_opt = QGroupBox(tr("grp_sm_opt"))
        v_opt = QVBoxLayout(self.grp_sm_opt)
        self.chk_sm_dom = QCheckBox(tr("chk_sm_dom"))
        self.chk_sm_dom.toggled.connect(lambda v: setattr(self.spacemouse.config, "dominant_axis", v))
        v_opt.addWidget(self.chk_sm_dom)

        self.chk_sm_hor = QCheckBox(tr("chk_sm_hor"))
        self.chk_sm_hor.setChecked(False)
        self.chk_sm_hor.toggled.connect(lambda v: setattr(self.spacemouse.config, "lock_horizon", v))
        v_opt.addWidget(self.chk_sm_hor)

        self.chk_sm_iz = QCheckBox(tr("chk_sm_iz"))
        self.chk_sm_iz.toggled.connect(lambda v: setattr(self.spacemouse.config, "invert_zoom", v))
        v_opt.addWidget(self.chk_sm_iz)

        self.chk_sm_ir = QCheckBox(tr("chk_sm_ir"))
        self.chk_sm_ir.toggled.connect(lambda v: setattr(self.spacemouse.config, "invert_rotation", v))
        v_opt.addWidget(self.chk_sm_ir)

        self.chk_sm_ip = QCheckBox(tr("chk_sm_ip"))
        self.chk_sm_ip.toggled.connect(lambda v: setattr(self.spacemouse.config, "invert_pan", v))
        v_opt.addWidget(self.chk_sm_ip)
        lay.addWidget(self.grp_sm_opt)

        self.grp_sm_tel = QGroupBox(tr("grp_sm_tel"))
        g_tel = QGridLayout(self.grp_sm_tel)
        self._sm_bars: Dict[str, QProgressBar] = {}
        self._sm_tel_labels: Dict[str, QLabel] = {}
        for idx, (ak, tk) in enumerate([
            ("tx", "tel_tx"), ("ty", "tel_ty"), ("tz", "tel_tz"),
            ("rx", "tel_rx"), ("ry", "tel_ry"), ("rz", "tel_rz"),
        ]):
            lbl_t = QLabel(tr(tk))
            g_tel.addWidget(lbl_t, idx, 0)
            self._sm_tel_labels[tk] = lbl_t
            bar = QProgressBar()
            bar.setRange(-100, 100)
            bar.setValue(0)
            bar.setFormat("%v %")
            g_tel.addWidget(bar, idx, 1)
            self._sm_bars[ak] = bar
        lay.addWidget(self.grp_sm_tel)

        self.grp_mouse = QGroupBox(tr("grp_mouse_help"))
        v_m = QVBoxLayout(self.grp_mouse)

        mz_sm_row = QHBoxLayout()
        mz_sm_row.setContentsMargins(0, 0, 0, 4)
        self.lbl_mouse_zoom_sm = QLabel(tr("lbl_mouse_zoom"))
        mz_sm_row.addWidget(self.lbl_mouse_zoom_sm)
        self.sld_mouse_zoom_sm = QSlider(Qt.Orientation.Horizontal)
        self.sld_mouse_zoom_sm.setRange(20, 350)
        self.sld_mouse_zoom_sm.setValue(100)
        self.sld_mouse_zoom_sm.valueChanged.connect(self._on_mouse_zoom_changed)
        mz_sm_row.addWidget(self.sld_mouse_zoom_sm, 1)
        self.lbl_mouse_zoom_sm_val = QLabel("100 %")
        self.lbl_mouse_zoom_sm_val.setFixedWidth(44)
        self.lbl_mouse_zoom_sm_val.setStyleSheet("color: #93c5fd; font-size: 8.2pt;")
        mz_sm_row.addWidget(self.lbl_mouse_zoom_sm_val)
        v_m.addLayout(mz_sm_row)

        self.lbl_mouse_help = QLabel(tr("lbl_mouse_help"))
        self.lbl_mouse_help.setWordWrap(True)
        self.lbl_mouse_help.setStyleSheet("color: #b4c6df; font-size: 8.5pt;")
        v_m.addWidget(self.lbl_mouse_help)
        lay.addWidget(self.grp_mouse)

        lay.addStretch()
        scroll.setWidget(content)
        return scroll

    # =========================================================================
    # Star & Exoplanet List Population + Detail Cards
    # =========================================================================
    def _update_header_subtitle(self) -> None:
        rv_n = int(self.catalog.has_rv_mask.sum())
        exo_n = len(self.catalog.exoplanets)
        exo_hosts_n = int(self.catalog.has_exo_mask.sum())
        self.lbl_panel_subtitle.setText(
            tr(
                "panel_subtitle",
                stars=fmt_int(len(self.catalog.stars)),
                rad=int(round(self.gl_widget.max_distance_ly)),
                rv=fmt_int(rv_n),
                exo=fmt_int(exo_n),
            )
        )
        self.chk_exo_only.setText(tr("chk_exo_only", n=exo_hosts_n))
        self.lbl_exo_badge.setText(tr("exo_summary_badge", n_pl=fmt_int(exo_n), n_st=fmt_int(exo_hosts_n)))

    def _populate_star_list(self) -> None:
        lang = get_language()
        query = self.txt_star_search.text().strip().lower()
        sort_idx = self.cmb_star_sort.currentIndex()
        exo_only = self.chk_exo_only.isChecked()
        max_d = self.gl_widget.max_distance_ly

        matched: List[StarRecord] = []
        for s in self.catalog.stars:
            if s.star_id != "sun" and s.distance_ly > max_d + 0.5 and not query:
                continue
            if exo_only and not s.exoplanets and s.star_id != "sun":
                continue
            if query:
                if query in ("rg", "wd", "ns"):
                    want_cls = "D" if query == "wd" else query.upper()
                    if s.spectral_class != want_cls:
                        continue
                else:
                    cls_hint = ""
                    if len(query) >= 3:
                        cls_hint = {
                            "RG": "roter riese red giant",
                            "D": "weißer zwerg weisser zwerg white dwarf",
                            "NS": "pulsar neutronenstern neutron star",
                            "L": "brauner zwerg brown dwarf",
                            "T": "brauner zwerg brown dwarf",
                            "Y": "brauner zwerg brown dwarf",
                        }.get(s.spectral_class, "")
                    hay = f"{s.name} {s.name_de} {s.bayer_flamsteed} {s.gj_id} {s.hd_id} hip {s.hip_id} gaia {s.gaia_id} {s.spectral_type} {cls_hint}".lower()
                    if query not in hay:
                        continue
            matched.append(s)

        if sort_idx == 0:
            matched.sort(key=lambda s: (0 if s.star_id == "sun" else 1, s.distance_ly))
        elif sort_idx == 1:
            matched.sort(key=lambda s: (0 if s.star_id == "sun" else 1, s.mag_app))
        elif sort_idx == 2:
            matched.sort(key=lambda s: s.display_name(lang).lower())
        elif sort_idx == 3:
            matched.sort(key=lambda s: (-len(s.exoplanets), s.distance_ly))
        elif sort_idx == 4:
            matched.sort(key=lambda s: (-s.radius_solar, s.distance_ly))
        elif sort_idx == 5:
            matched.sort(key=lambda s: (-s.speed_kms, s.distance_ly))

        # Cap rendered rows for snappy GUI scrolling (all stars remain searchable!)
        display_cap = 1500
        shown = matched[:display_cap]

        self.tree_stars.setUpdatesEnabled(False)
        self.tree_stars.clear()
        self._star_tree_items: Dict[str, QTreeWidgetItem] = {}

        for s in shown:
            dname = s.display_name(lang)
            if s.star_id == "sun":
                dname = f"☀ {dname}"
            dist_txt = fmt_float(s.distance_ly, 2)
            exo_txt = f"🪐{len(s.exoplanets)}" if s.exoplanets else ""
            raw_sp = s.spectral_type or s.spectral_class
            if s.spectral_class == "RG":
                sp_txt = f"RG {raw_sp}" if raw_sp != "RG" else "RG"
            elif s.spectral_class == "D":
                sp_txt = f"◇ {raw_sp}"
            elif s.spectral_class == "NS":
                sp_txt = f"✦ {raw_sp}"
            else:
                sp_txt = raw_sp
            item = _NumericTreeItem([dname, sp_txt, dist_txt, exo_txt])
            item.setData(0, Qt.ItemDataRole.UserRole, s.star_id)
            r, g, b = s.color_rgb
            item.setForeground(1, QColor(int(r * 255), int(g * 255), int(b * 255)))
            if s.exoplanets:
                item.setForeground(3, QColor(110, 240, 195))
            self.tree_stars.addTopLevelItem(item)
            self._star_tree_items[s.star_id] = item

        self.tree_stars.setUpdatesEnabled(True)
        self.lbl_star_list_count.setText(
            tr("lbl_star_count_shown", shown=fmt_int(len(shown)), total=fmt_int(len(matched)))
        )

    def _populate_exoplanet_list(self) -> None:
        query = self.txt_exo_search.text().strip().lower()
        hab_only = self.chk_exo_hab.isChecked()

        self.tree_exo.setUpdatesEnabled(False)
        self.tree_exo.clear()
        for pl in self.catalog.exoplanets:
            if hab_only and not pl.is_potentially_habitable:
                continue
            if query:
                hay = f"{pl.planet_name} {pl.host_name} {pl.discovery_method} {pl.discovery_facility}".lower()
                if query not in hay:
                    continue
            rad_txt = fmt_float(pl.radius_earth, 2) if pl.radius_earth is not None else "—"
            p_lbl = f"★ {pl.planet_name}" if pl.is_potentially_habitable else pl.planet_name
            item = _NumericTreeItem([p_lbl, pl.host_name, fmt_float(pl.distance_ly, 1), rad_txt])
            item.setData(0, Qt.ItemDataRole.UserRole, pl.host_star_id)
            item.setData(0, Qt.ItemDataRole.UserRole + 2, pl.planet_name)
            if pl.is_potentially_habitable:
                item.setForeground(0, QColor(110, 245, 190))
            self.tree_exo.addTopLevelItem(item)
        self.tree_exo.setUpdatesEnabled(True)

    def _update_star_info_panel(self, star_id: str) -> None:
        star = self.catalog.star_map.get(star_id)
        if star is None:
            self.txt_star_info.setHtml(tr("info_no_star"))
            return

        lang = get_language()
        name = html_lib.escape(star.display_name(lang))
        hex_c = rgb_to_hex(star.color_rgb)

        # Current distance at simulation epoch
        idx = self.catalog.star_index_map.get(star_id, -1)
        if idx >= 0 and idx < self.gl_widget.pos_gal.shape[0]:
            pos_now = self.gl_widget.pos_gal[idx]
            dist_now = float(np.linalg.norm(pos_now))
        else:
            pos_now = np.array(star.pos0_gal_ly, dtype=np.float64)
            dist_now = star.distance_ly

        ids_parts = []
        if star.bayer_flamsteed:
            ids_parts.append(star.bayer_flamsteed)
        if star.gj_id:
            ids_parts.append(star.gj_id)
        if star.hip_id:
            ids_parts.append(f"HIP {star.hip_id}")
        if star.hd_id:
            ids_parts.append(star.hd_id)
        if star.gaia_id:
            ids_parts.append(f"Gaia DR3 {star.gaia_id}")
        ids_str = html_lib.escape("  •  ".join(ids_parts) if ids_parts else "—")

        if star.has_rv:
            rv_err_part = (
                f" ± {fmt_float(star.rv_err_km_s, 2)}"
                if (star.rv_err_km_s is not None and star.rv_err_km_s > 0.0)
                else ""
            )
            rv_str = f"{fmt_float(star.rv_km_s, 2)}{rv_err_part} km/s"
            rv_reason = rv_warning_reason(star)
            if rv_reason:
                rv_str += f" <span style='color:#ffc369;'>⚠ {tr('rv_warn_' + rv_reason)}</span>"
        else:
            rv_str = tr("info_rv_missing")
        pm_str = f"μα* {fmt_float(star.pmra_mas_yr, 1)}, μδ {fmt_float(star.pmdec_mas_yr, 1)} mas/yr"
        uvw = star.vel_gal_kms
        vel_str = (
            f"({fmt_float(uvw[0], 1)}, {fmt_float(uvw[1], 1)}, {fmt_float(uvw[2], 1)}) km/s  "
            f"[|v| = {fmt_float(star.speed_kms, 1)} km/s]"
        )
        pos_str = f"({fmt_float(pos_now[0], 2)}, {fmt_float(pos_now[1], 2)}, {fmt_float(pos_now[2], 2)}) {'Lj' if lang == 'de' else 'ly'}"

        est = "≈ " if star.params_estimated else ""
        est_note = (" (geschätzt)" if lang == "de" else " (estimated)") if star.params_estimated else ""
        lum_v = star.luminosity_solar
        lum_txt = fmt_float(lum_v, 3 if lum_v >= 0.01 else 6)

        unit_ly = "Lj" if lang == "de" else "ly"
        dist_pc_now = dist_now / PC_TO_LY
        if star.star_id == "sun":
            closest_str = "—"
        elif not sun_approach_defined(star):
            closest_str = tr("info_closest_no_rv" if not star.has_rv else "info_closest_no_pm")
        elif "sun" in self.catalog.star_map:
            kin_mode = self.gl_widget.kinematics_mode
            ca_year, ca_dist = compute_sun_approach(star, kin_mode)
            # Same model for value and errors; beyond +/-20 Myr both stay linear
            mc_mode = kin_mode if abs(star.closest_year - 2000.0) <= 2.0e7 else "linear"
            mc = simulate_sun_approach(
                star, self.catalog.star_map["sun"], kinematics_mode=mc_mode, t_nominal_yr=ca_year - 2000.0
            )
            sig_d, sig_t, d05, d95, err_meas = (
                mc.sigma_d_ly, mc.sigma_t_yr, mc.d_p05_ly, mc.d_p95_ly, mc.errors_measured
            )
            pm_s = "±" if err_meas else "~±"
            d_err_part = f" {pm_s} {fmt_float(sig_d, 3)}" if sig_d > 1e-4 else ""
            t_err_part = f" {pm_s} {fmt_int(int(round(sig_t)))}" if sig_t >= 1.0 else ""
            ci_lbl = "90%-KI" if lang == "de" else "90% CI"
            closest_str = (
                f"{fmt_float(ca_dist, 3)}{d_err_part} {unit_ly} "
                f"({fmt_year(ca_year)}{t_err_part})<br>"
                f"<span style='color:#94a3b8; font-size:7.9pt;'>"
                f"Median {fmt_float(mc.d_p50_ly, 3)}, {ci_lbl}: {fmt_float(d05, 3)} – {fmt_float(d95, 3)} {unit_ly}</span>"
            )
        else:
            closest_str = f"{fmt_float(star.closest_dist_ly, 2)} {unit_ly}  ({fmt_year(star.closest_year)})"

        notes = star.notes_de if (lang == "de" and star.notes_de) else star.notes_en
        notes_html = f"<p style='color:#cbd5e1; margin:4px 0;'>{html_lib.escape(notes)}</p>" if notes else ""

        if star.exoplanets:
            p_names = ", ".join(html_lib.escape(p.planet_name) for p in star.exoplanets)
            exo_html = (
                f"<div style='margin-top:5px; padding:4px 6px; background:#0d2b2b; border:1px solid #10b981; border-radius:4px;'>"
                f"<b style='color:#6ee7b7;'>🪐 {tr('info_exo_header', n=len(star.exoplanets))}:</b> {p_names}</div>"
            )
        else:
            exo_html = f"<div style='color:#8da4c2; margin-top:4px;'>{tr('info_exo_none')}</div>"

        source_txt = star.source
        if star.star_id != "sun":
            rv_o = {"": "—", "literature": "Literatur" if lang == "de" else "literature"}.get(star.rv_origin, star.rv_origin)
            source_txt = f"{star.source} ({'Astrometrie' if lang == 'de' else 'astrometry'}: {star.astrometry_origin}; RV: {rv_o})"
            if star.ruwe is not None:
                source_txt += f" • RUWE {fmt_float(star.ruwe, 2)}"

        title_glyph = {"D": "◇", "NS": "✦"}.get(star.spectral_class, "●")
        cls_badge_map = {
            "RG": tr("cls_label_rg"),
            "D": tr("cls_label_d"),
            "NS": tr("cls_label_ns"),
            "L": tr("cls_label_bd"),
            "T": tr("cls_label_bd"),
            "Y": tr("cls_label_bd"),
        }
        cls_badge = cls_badge_map.get(star.spectral_class, "")
        sp_display = html_lib.escape(star.spectral_type or star.spectral_class)
        cls_suffix = f" — {html_lib.escape(cls_badge)}" if cls_badge else ""

        # Remnant Progenitor Box (Single-Star Core Collapse or Interacting Binary Channel)
        prog_html = ""
        rem_sum = classify_remnant_candidates(self.catalog, include_binaries=True)
        s_idx_self = self.catalog.star_index_map.get(star.star_id, -1)
        rec = rem_sum.records_by_idx.get(s_idx_self)
        if rec is not None:
            ch_key_map = {
                "single_ccsn": "prog_ch_single",
                "binary_mass_transfer": "prog_ch_mt",
                "binary_aic": "prog_ch_aic",
                "binary_dwd_merger": "prog_ch_dwd",
            }
            ch_title = tr(ch_key_map.get(rec.channel, "prog_ch_single"))
            is_bh = rec.remnant_type == "bh"
            card_title = tr("prog_card_bh") if is_bh else tr("prog_card_ns")
            border_c = "#f43f5e" if is_bh else ("#38bdf8" if rec.is_binary else "#a855f7")
            bg_c = "#261019" if is_bh else ("#0e2030" if rec.is_binary else "#1d1230")
            title_c = "#fda4af" if is_bh else ("#7dd3fc" if rec.is_binary else "#d8b4fe")
            mech = rec.mechanism_de if (lang == "de" and rec.mechanism_de) else rec.mechanism_en
            au_unit = "AE" if lang == "de" else "AU"
            if rec.is_binary:
                meta_line = (
                    f"<b>{html_lib.escape(ch_title)}</b><br>"
                    f"M₁ + M₂ = {fmt_float(rec.primary_mass_solar, 2)} + {fmt_float(rec.companion_mass_solar, 2)} "
                    f"= <b>{fmt_float(rec.total_mass_solar, 2)} M☉</b>"
                )
                if rec.companion_label:
                    meta_line += f"  •  {html_lib.escape(rec.companion_label)}"
                if rec.orbital_period_str or rec.separation_au > 0:
                    p_bits = []
                    if rec.orbital_period_str:
                        p_bits.append(f"P = {html_lib.escape(rec.orbital_period_str)}")
                    if rec.separation_au > 0:
                        p_bits.append(f"q/a ≈ {fmt_float(rec.separation_au, 2)} {au_unit}")
                    meta_line += f"<br><span style='color:#94a3b8;'>{'  •  '.join(p_bits)}</span>"
            else:
                meta_line = f"<b>{html_lib.escape(ch_title)}</b>  •  M = {fmt_float(rec.primary_mass_solar, 1)} M☉"
            ref_line = (
                f"<div style='color:#94a3b8; font-size:7.6pt; margin-top:2px;'>Ref.: {html_lib.escape(rec.reference)}</div>"
                if rec.reference
                else ""
            )
            prog_html = (
                f"<div style='margin-top:6px; padding:5px 7px; background:{bg_c}; "
                f"border:1px solid {border_c}; border-radius:4px; font-size:8.2pt;'>"
                f"<div style='color:{title_c}; font-weight:700;'>✦ {html_lib.escape(card_title)}</div>"
                f"<div style='color:#e2e8f0; margin-top:2px;'>{meta_line}</div>"
                f"<div style='color:#cbd5e1; margin-top:3px;'>{html_lib.escape(mech)}</div>"
                f"{ref_line}</div>"
            )

        teff_txt = f"{fmt_int(int(round(star.teff_k)))} K"
        if star.gaia_id and not star._is_curated() and star.source.startswith("Gaia DR3") and not star.teff_from_color:
            # no clean Gaia colour: from M_G or contaminated photometry, therefore not in the HR diagram
            teff_txt = f"≈ {teff_txt}, {'geschätzt' if lang == 'de' else 'estimated'}"

        html = f"""
        <div style='font-size:8.8pt; line-height:1.35;'>
          <div style='font-size:10.5pt; font-weight:700; color:#7dd3fc;'>
            <span style='color:{hex_c}; font-size:12pt;'>{title_glyph}</span> {name}
          </div>
          {notes_html}
          {prog_html}
          <table cellspacing='2' cellpadding='1' style='width:100%;'>
            <tr><td style='color:#93c5fd;'><b>{tr('info_ids')}:</b></td><td>{ids_str}</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_spectral')}:</b></td><td><b style='color:{hex_c};'>{sp_display}{cls_suffix}</b> ({teff_txt})</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_dist_now')}:</b></td><td>{fmt_float(dist_now, 2)} {unit_ly} ({fmt_float(dist_pc_now, 2)} pc)</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_dist_j2000')}:</b></td><td>{fmt_float(star.distance_ly, 2)} {unit_ly}</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_mag')}:</b></td><td>{fmt_float(star.mag_app, 2)} mag  /  M = {fmt_float(star.mag_abs, 2)} mag</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_phys')}:</b></td><td>{est}{fmt_float(star.radius_solar, 3 if star.radius_solar < 0.1 else 2)} R☉  /  {est}{fmt_float(star.mass_solar, 2)} M☉  /  {est}{lum_txt} L☉{est_note}</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_pos_gal')}:</b></td><td>{pos_str}</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_vel_gal')}:</b></td><td>{vel_str}</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_kinematics')}:</b></td><td>{pm_str}  |  RV: {rv_str}</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_closest')}:</b></td><td>{closest_str}</td></tr>
            <tr><td style='color:#93c5fd;'><b>{tr('info_source')}:</b></td><td>{html_lib.escape(source_txt)}</td></tr>
          </table>
          {exo_html}
        </div>
        """
        self.txt_star_info.setHtml(html)

    def _update_exo_detail_panel(self, star_id: str, highlight_planet: str = "") -> None:
        star = self.catalog.star_map.get(star_id)
        if star is None or not star.exoplanets:
            self.txt_exo_detail.setHtml(f"<i style='color:#94a3b8;'>{tr('exo_detail_placeholder')}</i>")
            return

        lang = get_language()
        is_de = lang == "de"
        blocks = [
            f"<div style='font-size:10pt; font-weight:700; color:#6ee7b7; margin-bottom:5px;'>"
            f"🪐 {html_lib.escape(star.display_name(lang))} — {len(star.exoplanets)} "
            f"{'Planeten (NASA-Liste)' if is_de else 'planets (NASA list)'} ({fmt_float(star.distance_ly, 2)} {'Lj' if is_de else 'ly'})</div>"
        ]
        for pl in star.exoplanets:
            hl = pl.planet_name == highlight_planet
            border = "#38bdf8" if hl else ("#10b981" if pl.is_potentially_habitable else "#263859")
            bg = "#142740" if hl else "#0f192b"
            hab_tag = f" <span style='color:#34d399; font-weight:700;'>{tr('exo_hab_badge')}</span>" if pl.is_potentially_habitable else ""
            per_s = f"{fmt_float(pl.orbital_period_days, 2)} d" if pl.orbital_period_days else "—"
            a_s = f"{fmt_float(pl.semi_major_axis_au, 4)} {'AE' if is_de else 'AU'}" if pl.semi_major_axis_au else "—"
            ecc_s = f"{fmt_float(pl.eccentricity, 3)}" if pl.eccentricity is not None else "—"
            rad_s = (
                f"{fmt_float(pl.radius_earth, 2)} R⊕" + (f" ({fmt_float(pl.radius_jupiter, 2)} RJ)" if pl.radius_jupiter else "")
                if pl.radius_earth
                else "—"
            )
            mass_s = (
                f"{fmt_float(pl.mass_earth, 2)} M⊕" + (f" ({fmt_float(pl.mass_jupiter, 2)} MJ)" if pl.mass_jupiter else "")
                if pl.mass_earth
                else "—"
            )
            eqt_s = f"{fmt_int(int(round(pl.eq_temp_k)))} K ({fmt_int(int(round(pl.eq_temp_k - 273.15)))} °C)" if pl.eq_temp_k else "—"
            disc_s = " • ".join(
                str(x) for x in (pl.discovery_year, pl.discovery_method, pl.discovery_facility) if x
            ) or "—"

            if pl.radius_calculated and rad_s != "—":
                rad_s += " (geschätzt)" if is_de else " (estimated)"
            if mass_s != "—":
                if pl.mass_type == "Msini":
                    mass_s = "≥ " + mass_s + (" (Mindestmasse)" if is_de else " (minimum mass)")
                elif pl.mass_type == "M-R relationship":
                    mass_s += " (geschätzt)" if is_de else " (estimated)"
            if pl.controversial:
                hab_tag += f" <span style='color:#ffc369;'>⚠ {'umstritten' if is_de else 'controversial'}</span>"

            blocks.append(
                f"<div style='background:{bg}; border:1px solid {border}; border-radius:5px; padding:5px 7px; margin-bottom:5px; font-size:8.4pt;'>"
                f"<b style='color:#e0f2fe;'>{html_lib.escape(pl.planet_name)}</b>{hab_tag}<br>"
                f"<span style='color:#93c5fd;'>{'Umlauf / Abstand / Exz.' if is_de else 'Period / Axis / Ecc'}:</span> {per_s}  |  {a_s}  |  e={ecc_s}<br>"
                f"<span style='color:#93c5fd;'>{'Radius / Masse' if is_de else 'Radius / Mass'}:</span> {rad_s}  |  {mass_s}<br>"
                f"<span style='color:#93c5fd;'>{'Gleichgew.-Temp.' if is_de else 'Eq. Temp.'}:</span> {eqt_s}<br>"
                f"<span style='color:#93c5fd;'>{'Entdeckung' if is_de else 'Discovery'}:</span> {html_lib.escape(disc_s)}"
                f"</div>"
            )
        self.txt_exo_detail.setHtml("".join(blocks))

    # =========================================================================
    # Event Handlers (Stars, Exoplanets, Time, View, SpaceMouse)
    # =========================================================================
    def _on_star_tree_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        sid = item.data(0, Qt.ItemDataRole.UserRole)
        if sid:
            self.gl_widget.set_focus_star(str(sid), animate=True)

    def _on_star_tree_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        sid = item.data(0, Qt.ItemDataRole.UserRole)
        if sid:
            self.gl_widget.focus_on_star(str(sid), animate=True)

    def _fly_to_selected_star(self) -> None:
        item = self.tree_stars.currentItem()
        sid = item.data(0, Qt.ItemDataRole.UserRole) if item else self.gl_widget.selected_id
        if sid:
            self.gl_widget.focus_on_star(str(sid), animate=True)

    def _on_exo_tree_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        sid = item.data(0, Qt.ItemDataRole.UserRole)
        pl_name = item.data(0, Qt.ItemDataRole.UserRole + 2) or ""
        if sid:
            self.gl_widget.set_focus_star(str(sid), animate=True)
            self._update_exo_detail_panel(str(sid), highlight_planet=str(pl_name))

    def _on_exo_tree_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        sid = item.data(0, Qt.ItemDataRole.UserRole)
        pl_name = item.data(0, Qt.ItemDataRole.UserRole + 2) or ""
        if sid:
            self.gl_widget.focus_on_star(str(sid), animate=True)
            self._update_exo_detail_panel(str(sid), highlight_planet=str(pl_name))

    def _on_gl_star_selected(self, star_id: str) -> None:
        self._update_star_info_panel(star_id)
        self._update_exo_detail_panel(star_id)
        if hasattr(self, "analysis_panel"):
            self.analysis_panel.on_selected_star_changed(star_id)
        if self._diagrams_dialog is not None and self._diagrams_dialog.isVisible():
            self._diagrams_dialog.refresh_overlays()
        if star_id in getattr(self, "_star_tree_items", {}):
            item = self._star_tree_items[star_id]
            self.tree_stars.blockSignals(True)
            self.tree_stars.setCurrentItem(item)
            self.tree_stars.scrollToItem(item)
            self.tree_stars.blockSignals(False)

    def _on_gl_star_focused(self, star_id: str) -> None:
        self._on_gl_star_selected(star_id)

    def _on_gl_epoch_updated(self, year: float) -> None:
        self._syncing_time_ui = True
        self.spn_epoch.setValue(year)
        if self.gl_widget.range_end_year > self.gl_widget.range_start_year:
            frac = (year - self.gl_widget.range_start_year) / (self.gl_widget.range_end_year - self.gl_widget.range_start_year)
            self.sld_timeline.setValue(max(0, min(1000, int(round(frac * 1000.0)))))
        self._syncing_time_ui = False
        self.lbl_status_epoch.setText(tr("status_epoch", ep=fmt_year(year)))
        if self.gl_widget.is_playing and self.gl_widget.selected_id:
            self._update_star_info_panel(self.gl_widget.selected_id)

    def _on_gl_stats_updated(self, fps: float, cam_dist: float, focus_name: str, vis_count: int) -> None:
        self.lbl_status_focus.setText(tr("status_focus", name=focus_name, dist=fmt_float(cam_dist, 1)))
        self.lbl_status_vis.setText(tr("status_visible", vis=fmt_int(vis_count), tot=fmt_int(len(self.catalog.stars))))
        self.lbl_status_fps.setText(tr("status_fps", fps=f"{fps:.0f}"))

    def _on_gl_camera_mode_changed(self, mode: str) -> None:
        idx = 0 if mode == SpaceCamera.MODE_FLY else 1
        self.cmb_cam_mode.blockSignals(True)
        self.cmb_cam_mode.setCurrentIndex(idx)
        self.cmb_cam_mode.blockSignals(False)
        self.cmb_sm_mode.blockSignals(True)
        self.cmb_sm_mode.setCurrentIndex(idx)
        self.cmb_sm_mode.blockSignals(False)
        for i, a in enumerate(self._cam_mode_menu_actions):
            a.blockSignals(True)
            a.setChecked(i == idx)
            a.blockSignals(False)

    def _toggle_camera_mode(self) -> None:
        nxt = SpaceCamera.MODE_ORBIT if self.gl_widget.camera.mode == SpaceCamera.MODE_FLY else SpaceCamera.MODE_FLY
        self.gl_widget.set_camera_mode(nxt)

    def _on_sm_mode_changed(self, idx: int) -> None:
        self.gl_widget.set_camera_mode(SpaceCamera.MODE_FLY if idx == 0 else SpaceCamera.MODE_ORBIT)

    # --- Time & animation handlers ---
    def _jump_to_epoch(self, year: float) -> None:
        self.gl_widget.set_epoch(year)
        self.gl_widget.mark_trails_dirty()
        self._update_star_info_panel(self.gl_widget.selected_id)

    def _on_user_epoch_changed(self, val: float) -> None:
        if self._syncing_time_ui:
            return
        self.gl_widget.set_epoch(val)
        self.gl_widget.mark_trails_dirty()
        self._update_star_info_panel(self.gl_widget.selected_id)

    def _on_encounter_combo_chosen(self, idx: int) -> None:
        if idx <= 0 or idx >= len(ENCOUNTER_PRESETS):
            return
        _k, yr, sid = ENCOUNTER_PRESETS[idx]
        self._apply_encounter_preset(yr, sid)
        self.cmb_encounters.blockSignals(True)
        self.cmb_encounters.setCurrentIndex(0)
        self.cmb_encounters.blockSignals(False)

    def _apply_encounter_preset(self, year: float, star_id: str) -> None:
        self.gl_widget.set_playing(False)
        self.gl_widget.set_epoch(year)
        self.gl_widget.mark_trails_dirty()
        if star_id in self.catalog.star_map:
            self.gl_widget.focus_on_star(star_id, animate=True)

    def _play_forward_or_pause(self) -> None:
        if self.gl_widget.is_playing and self._speed_direction > 0:
            self.gl_widget.set_playing(False)
        else:
            self._speed_direction = 1.0
            self._apply_speed_from_ui()
            self.gl_widget.set_playing(True)

    def _play_reverse(self) -> None:
        if self.gl_widget.is_playing and self._speed_direction < 0:
            self.gl_widget.set_playing(False)
        else:
            self._speed_direction = -1.0
            self._apply_speed_from_ui()
            self.gl_widget.set_playing(True)

    def _step_epoch(self, sign: float) -> None:
        _, unit_yrs = SPEED_UNITS[self.cmb_speed_unit.currentIndex()]
        step = unit_yrs * self.spn_speed_val.value() * sign
        self._jump_to_epoch(self.gl_widget.current_year + step)

    def _on_speed_spin_changed(self, val: float) -> None:
        self.sld_speed.blockSignals(True)
        self.sld_speed.setValue(max(1, min(200, int(round(val * 10.0)))))
        self.sld_speed.blockSignals(False)
        self._apply_speed_from_ui()

    def _on_speed_slider_changed(self, val: int) -> None:
        self.spn_speed_val.blockSignals(True)
        self.spn_speed_val.setValue(val / 10.0)
        self.spn_speed_val.blockSignals(False)
        self._apply_speed_from_ui()

    def _apply_speed_from_ui(self) -> None:
        k_u, unit_yrs = SPEED_UNITS[self.cmb_speed_unit.currentIndex()]
        factor = self.spn_speed_val.value()
        self.gl_widget.sim_years_per_sec = self._speed_direction * factor * unit_yrs
        k_dir = "spd_fwd" if self._speed_direction >= 0 else "spd_rev"
        self.lbl_speed_dir.setText(tr(k_dir, val=fmt_float(factor, 1), unit=tr(k_u)))

    def _on_animation_state_changed(self, playing: bool) -> None:
        self.btn_play_pause.setText(tr("btn_pause") if playing else tr("btn_play"))
        self.btn_play_pause.setObjectName("PlayButtonActive" if playing else "PrimaryButton")
        self.btn_play_pause.style().unpolish(self.btn_play_pause)
        self.btn_play_pause.style().polish(self.btn_play_pause)

    def _on_kinematics_mode_changed(self, idx: int) -> None:
        self.gl_widget.kinematics_mode = "epicyclic" if idx == 1 else "linear"
        self.gl_widget._positions_dirty = True
        self.gl_widget.mark_trails_dirty()
        self.gl_widget.refresh()
        self._update_star_info_panel(self.gl_widget.selected_id)

    def _on_trail_scope_changed(self, idx: int) -> None:
        self.gl_widget.trail_scope = ("selected", "bright", "exo")[max(0, min(2, idx))]
        self.gl_widget.mark_trails_dirty()

    def _on_trail_span_changed(self, kyr: int) -> None:
        self.gl_widget.trail_half_span_yr = float(kyr) * 1000.0
        self.gl_widget.mark_trails_dirty()

    def _on_range_settings_changed(self) -> None:
        self.gl_widget.use_time_range = self.chk_use_range.isChecked()
        self.gl_widget.range_start_year = self.spn_range_start.value()
        self.gl_widget.range_end_year = self.spn_range_end.value()
        self.gl_widget.loop_range = self.chk_loop_range.isChecked()

    def _on_timeline_scrubbed(self, val: int) -> None:
        if self._syncing_time_ui:
            return
        y0 = self.spn_range_start.value()
        y1 = self.spn_range_end.value()
        if y1 > y0:
            self.gl_widget.set_epoch(y0 + (y1 - y0) * (val / 1000.0))

    def _start_range_animation(self) -> None:
        self.chk_use_range.setChecked(True)
        self._on_range_settings_changed()
        self.gl_widget.set_epoch(self.spn_range_start.value())
        self._speed_direction = 1.0
        self._apply_speed_from_ui()
        self.gl_widget.set_playing(True)

    # --- View & filter handlers ---
    def _set_gl_flag(self, attr: str, value, trails: bool = False) -> None:
        setattr(self.gl_widget, attr, value)
        if attr in self._menu_flag_actions:
            act = self._menu_flag_actions[attr]
            act.blockSignals(True)
            act.setChecked(bool(value))
            act.blockSignals(False)
        if trails:
            self.gl_widget.mark_trails_dirty()
        else:
            self.gl_widget.refresh()

    def _on_exo_only_toggled(self, checked: bool) -> None:
        self.gl_widget.only_exoplanet_hosts = checked
        if "only_exoplanet_hosts" in self._menu_flag_actions:
            act = self._menu_flag_actions["only_exoplanet_hosts"]
            act.blockSignals(True)
            act.setChecked(checked)
            act.blockSignals(False)
        self.gl_widget.mark_filter_changed()
        self._populate_star_list()

    def _on_gl_highlight_changed(self) -> None:
        if hasattr(self, "analysis_panel"):
            self.analysis_panel.refresh_diagrams()
        if self._diagrams_dialog is not None and self._diagrams_dialog.isVisible():
            self._diagrams_dialog.refresh_overlays()

    def _on_color_mode_changed(self, idx: int) -> None:
        mode = COLOR_MODES[max(0, min(len(COLOR_MODES) - 1, int(idx)))]
        self.gl_widget.set_star_color_mode(mode)

    def _on_progenitor_filter_changed(self) -> None:
        idx = self.cmb_prog_mode.currentIndex()
        mode = PROGENITOR_MODES[max(0, min(len(PROGENITOR_MODES) - 1, int(idx)))]
        inc_bin = self.chk_prog_binaries.isChecked()
        self.chk_prog_isolate.setEnabled(mode != "none")
        self.gl_widget.set_progenitor_filter(
            mode,
            isolate=self.chk_prog_isolate.isChecked(),
            include_binaries=inc_bin,
        )
        self._update_progenitor_summary()

    def _on_progenitor_link_clicked(self, star_id: str) -> None:
        if star_id in self.catalog.star_map:
            star = self.catalog.star_map[star_id]
            if star.distance_ly > self.gl_widget.max_distance_ly and star.distance_ly <= self.sld_max_dist.maximum():
                self.sld_max_dist.setValue(int(math.ceil(star.distance_ly)))
            self.gl_widget.focus_on_star(star_id, animate=True)
            self._update_star_info_panel(star_id)

    def _update_progenitor_summary(self) -> None:
        if not hasattr(self, "lbl_prog_info"):
            return
        inc_bin = self.chk_prog_binaries.isChecked() if hasattr(self, "chk_prog_binaries") else True
        summary = classify_remnant_candidates(self.catalog, include_binaries=inc_bin)
        n_ns = int(summary.ns_indices.size)
        n_bh = int(summary.bh_indices.size)
        lang = get_language()
        if n_ns == 0 and n_bh == 0:
            if summary.top_massive_idx.size > 0:
                top_s = self.catalog.stars[int(summary.top_massive_idx[0])]
                top_name = top_s.display_name(lang)
                top_m = fmt_float(top_s.mass_solar, 1)
                top_d = fmt_float(top_s.distance_ly, 0)
            else:
                top_name, top_m, top_d = "—", "0", "0"
            self.lbl_prog_info.setText(tr("prog_info_zero", top=top_name, mass=top_m, dist=top_d))
        else:
            header = tr(
                "prog_info_found",
                ns=fmt_int(n_ns),
                s_ns=fmt_int(int(summary.single_ns_indices.size)),
                b_ns=fmt_int(int(summary.binary_ns_indices.size)),
                bh=fmt_int(n_bh),
                s_bh=fmt_int(int(summary.single_bh_indices.size)),
                b_bh=fmt_int(int(summary.binary_bh_indices.size)),
            )
            # Clickable quick-jump links for up to 6 candidates (BH first, then NS)
            ordered_idx = list(summary.bh_indices) + list(summary.ns_indices)
            unit_ly = "Lj" if lang == "de" else "ly"
            bh_tag = "SL" if lang == "de" else "BH"
            bin_tag = "Binär" if lang == "de" else "Binary"
            link_items: List[str] = []
            for ci in ordered_idx[:6]:
                s = self.catalog.stars[int(ci)]
                rec = summary.records_by_idx.get(int(ci))
                if rec is None:
                    continue
                t_lbl = bh_tag if rec.remnant_type == "bh" else "NS"
                col = "#fb923c" if (rec.remnant_type == "bh" and rec.is_binary) else (
                    "#fb7185" if rec.remnant_type == "bh" else ("#38bdf8" if rec.is_binary else "#c084fc")
                )
                extra = f"{bin_tag} {fmt_float(rec.total_mass_solar, 2)} M☉" if rec.is_binary else f"{fmt_float(rec.primary_mass_solar, 1)} M☉"
                link_items.append(
                    f"<a href='{html_lib.escape(s.star_id)}' style='color:{col}; text-decoration:none; font-weight:600;'>"
                    f"▸ {html_lib.escape(s.display_name(lang))}</a> "
                    f"<span style='color:#94a3b8;'>({t_lbl} · {extra}, {fmt_float(s.distance_ly, 0)} {unit_ly})</span>"
                )
            more = f" <span style='color:#94a3b8;'>+{len(ordered_idx) - 6}</span>" if len(ordered_idx) > 6 else ""
            links_html = f"<br><span style='color:#94a3b8;'>{tr('prog_jump_hint')}</span><br>" + "<br>".join(link_items) + more
            self.lbl_prog_info.setText(header + links_html)

    def _on_size_mode_changed(self, idx: int) -> None:
        self.gl_widget.star_size_mode = "luminosity" if idx == 1 else "radius"
        self.gl_widget._vbo_dirty = True
        self.gl_widget.refresh()

    def _on_star_size_changed(self, val: int) -> None:
        self.gl_widget.star_size_mult = val / 100.0
        self.gl_widget.refresh()

    def _on_mouse_zoom_changed(self, val: int) -> None:
        clamped = max(20, min(350, int(val)))
        self.gl_widget.camera.mouse_zoom_sensitivity = clamped / 100.0
        txt = f"{clamped} %"
        for sld, lbl in (
            (self.sld_mouse_zoom, self.lbl_mouse_zoom_val),
            (self.sld_mouse_zoom_sm, self.lbl_mouse_zoom_sm_val),
        ):
            if sld.value() != clamped:
                sld.blockSignals(True)
                sld.setValue(clamped)
                sld.blockSignals(False)
            lbl.setText(txt)

    def _on_star_glow_changed(self, val: int) -> None:
        self.gl_widget.star_glow_strength = val / 100.0
        self.gl_widget.refresh()

    def _on_max_dist_changed(self, val: int) -> None:
        self.gl_widget.max_distance_ly = float(val)
        unit = "Lj" if get_language() == "de" else "ly"
        self.lbl_max_dist_val.setText(f"{val} {unit}")
        self.gl_widget.mark_filter_changed()
        self._update_header_subtitle()
        self._populate_star_list()

    def _on_max_mag_changed(self, val: int) -> None:
        m = val / 10.0
        self.gl_widget.max_app_mag = m
        self.lbl_max_mag_val.setText(f"≤ {fmt_float(m, 1)} mag")
        self.gl_widget.mark_filter_changed()

    def _on_spectral_filter_changed(self) -> None:
        allowed = {code for code, cb in self._spec_checks.items() if cb.isChecked()}
        self.gl_widget.visible_spectral_classes = allowed
        self.gl_widget.mark_filter_changed()

    def _apply_camera_preset(self, preset: str) -> None:
        if preset == "overview200" and self.sld_max_dist.maximum() >= 200 and self.sld_max_dist.value() < 200:
            self.sld_max_dist.setValue(200)
        elif preset == "overview150" and self.sld_max_dist.maximum() >= 150 and self.sld_max_dist.value() < 150:
            self.sld_max_dist.setValue(150)
        self.gl_widget.set_camera_preset(preset)

    def _sync_grid_ui_from_settings(self) -> None:
        vs = self.gl_widget.visual_settings
        self.spn_grid_radial.blockSignals(True)
        self.spn_grid_radial.setValue(int(round(vs.grid_radial_step_ly)))
        self.spn_grid_radial.blockSignals(False)

        self.cmb_grid_angle.blockSignals(True)
        idx = self.cmb_grid_angle.findData(int(vs.grid_angle_step_deg))
        self.cmb_grid_angle.setCurrentIndex(idx if idx >= 0 else self.cmb_grid_angle.findData(30))
        self.cmb_grid_angle.blockSignals(False)

        self.sld_grid_trans.blockSignals(True)
        self.sld_grid_trans.setValue(int(vs.grid_surface_transparency))
        self.sld_grid_trans.blockSignals(False)
        self.lbl_grid_trans_val.setText(f"{int(vs.grid_surface_transparency)} %")

        rgb = vs.grid_surface_color_rgb
        hex_c = rgb_to_hex(rgb)
        lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
        txt_c = "#0b1120" if lum >= 0.45 else "#f8fafc"
        self.btn_grid_surf_color.setText(hex_c.upper())
        self.btn_grid_surf_color.setStyleSheet(
            f"background-color: {hex_c}; color: {txt_c}; border: 1px solid #94a3b8; font-weight: 700;"
        )

    def _on_grid_radial_changed(self, val: int) -> None:
        self.gl_widget.visual_settings.grid_radial_step_ly = float(max(5, min(150, int(val))))
        self.gl_widget.refresh()

    def _on_grid_angle_changed(self, idx: int) -> None:
        deg = self.cmb_grid_angle.itemData(idx)
        if deg is not None:
            self.gl_widget.visual_settings.grid_angle_step_deg = int(deg)
            self.gl_widget.refresh()

    def _on_grid_trans_changed(self, val: int) -> None:
        iv = max(0, min(100, int(val)))
        self.gl_widget.visual_settings.grid_surface_transparency = iv
        self.lbl_grid_trans_val.setText(f"{iv} %")
        self.gl_widget.refresh()

    def _pick_grid_surface_color(self) -> None:
        rgb = self.gl_widget.visual_settings.grid_surface_color_rgb
        init = QColor(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
        col = QColorDialog.getColor(init, self)
        if col.isValid():
            self.gl_widget.visual_settings.grid_surface_color_rgb = (col.redF(), col.greenF(), col.blueF())
            self._sync_grid_ui_from_settings()
            self.gl_widget.refresh()

    # --- SpaceMouse handlers ---
    def _reconnect_spacemouse(self) -> None:
        self.spacemouse.reconnect()
        self._update_spacemouse_ui()

    def _on_spacemouse_button(self, btn_bit: int) -> None:
        if btn_bit == 0:
            self.gl_widget.set_camera_preset("reset")
        elif btn_bit == 1:
            self._toggle_camera_mode()

    def _update_spacemouse_ui(self) -> None:
        connected = self.spacemouse.is_connected
        self.lbl_sm_badge.setText(self.spacemouse.status_message)
        want_obj = "BadgeConnected" if connected else "BadgeDisconnected"
        if self.lbl_sm_badge.objectName() != want_obj:
            self.lbl_sm_badge.setObjectName(want_obj)
            self.lbl_sm_badge.style().unpolish(self.lbl_sm_badge)
            self.lbl_sm_badge.style().polish(self.lbl_sm_badge)

        self.lbl_status_sm.setText(
            tr("status_sm_conn", name=self.spacemouse.device_name) if connected else tr("status_sm_disc")
        )
        st = self.spacemouse.get_state()
        for k, v in [("tx", st.tx), ("ty", st.ty), ("tz", st.tz), ("rx", st.rx), ("ry", st.ry), ("rz", st.rz)]:
            self._sm_bars[k].setValue(int(round(v * 100.0)))

    # =========================================================================
    # Dialogs (Gaia DR3 Expander, NASA Exoplanets, Display Settings, About)
    # =========================================================================
    def _open_gaia_dialog(self) -> None:
        dlg = GaiaCatalogDialog(self.catalog, parent=self)
        dlg.catalog_updated.connect(self._on_catalog_expanded)
        dlg.exec()

    def _open_diagrams_dialog(self) -> None:
        if self._diagrams_dialog is None:
            self._diagrams_dialog = DiagramsDialog(self.catalog, self.gl_widget, parent=self)
        self._diagrams_dialog.refresh_overlays()
        self._diagrams_dialog.show()
        self._diagrams_dialog.raise_()
        self._diagrams_dialog.activateWindow()

    def _open_analysis_subtab(self, sub_idx: int) -> None:
        if self._is_borderless_fullscreen:
            self.act_fullscreen.setChecked(False)
        self.tabs.setCurrentWidget(self.analysis_panel)
        self.analysis_panel.show_subtab(sub_idx)

    def _clear_all_selection_and_highlights(self) -> None:
        self.gl_widget.clear_selection()
        if hasattr(self, "cmb_prog_mode") and self.cmb_prog_mode.currentIndex() != 0:
            self.cmb_prog_mode.setCurrentIndex(0)
        if hasattr(self, "analysis_panel"):
            self.analysis_panel.clear_all_highlights()

    def _on_catalog_expanded(self, focus_star_id: str) -> None:
        max_cap = int(max(200, self.catalog.max_loaded_distance_ly))
        self.sld_max_dist.setRange(10, max_cap)
        if max_cap > self.sld_max_dist.value():
            self.sld_max_dist.setValue(max_cap)
        self.gl_widget.max_distance_ly = float(self.sld_max_dist.value())
        unit = "Lj" if get_language() == "de" else "ly"
        self.lbl_max_dist_val.setText(f"{self.sld_max_dist.value()} {unit}")
        self.gl_widget.mark_catalog_changed()
        self._update_header_subtitle()
        self._update_progenitor_summary()
        self._populate_star_list()
        self._populate_exoplanet_list()
        self._update_star_info_panel(self.gl_widget.selected_id)
        if hasattr(self, "analysis_panel"):
            self.analysis_panel.on_catalog_updated(self.catalog.max_loaded_distance_ly)
        if self._diagrams_dialog is not None:
            self._diagrams_dialog.invalidate_catalog()
        if focus_star_id and focus_star_id in self.catalog.star_map:
            self.gl_widget.focus_on_star(focus_star_id, animate=True)
        self._save_session_state()

    def _open_exoplanet_sync_dialog(self) -> None:
        dlg = ExoplanetSyncDialog(self.catalog, parent=self)
        dlg.exoplanets_updated.connect(self._on_exoplanets_synced)
        dlg.exec()

    def _on_exoplanets_synced(self) -> None:
        self.gl_widget.mark_catalog_changed()
        self._update_header_subtitle()
        self._populate_star_list()
        self._populate_exoplanet_list()
        self._update_star_info_panel(self.gl_widget.selected_id)
        self._update_exo_detail_panel(self.gl_widget.selected_id)

    def _open_display_settings(self) -> None:
        dlg = DisplaySettingsDialog(self.gl_widget.visual_settings, self.app_dir, parent=self)
        dlg.settings_changed.connect(self._on_visual_settings_changed)
        dlg.exec()

    def _on_visual_settings_changed(self, settings: VisualSettings) -> None:
        self.gl_widget.apply_visual_settings(settings)
        self._sync_grid_ui_from_settings()
        self._save_session_state()

    def _open_about_dialog(self) -> None:
        is_de = get_language() == "de"
        stars_n = fmt_int(len(self.catalog.stars))
        rv_n = fmt_int(int(self.catalog.has_rv_mask.sum()))
        exo_n = fmt_int(len(self.catalog.exoplanets))
        exo_h = fmt_int(int(self.catalog.has_exo_mask.sum()))
        rad_disp = fmt_int(int(round(self.gl_widget.max_distance_ly)))
        max_cat_d = int(round(max((s.distance_ly for s in self.catalog.stars), default=200.0)))
        max_cat_str = fmt_int(max(200, max_cat_d))
        if is_de:
            txt = (
                f"<h3>{tr('app_name')} v{__version__}</h3>"
                f"<p>Interaktive 3D-Flugsimulation der lokalen stellaren Umgebung unseres Sonnensystems "
                f"(PySide6 + OpenGL + 3Dconnexion SpaceMouse).</p>"
                f"<ul>"
                f"<li><b>Geladene Sterne:</b> {stars_n} bis {max_cat_str} Lj (aktueller Anzeigeradius: ≤ {rad_disp} Lj; "
                f"{rv_n} mit gemessener 3D-Radialgeschwindigkeit)</li>"
                f"<li><b>Bestätigte Exoplaneten:</b> {exo_n} um {exo_h} Sterne (NASA Exoplanet Archive)</li>"
                f"<li><b>Sternkatalog:</b> ESA Gaia DR3 (Auswahl nach GCNS) + Hipparcos "
                f"+ erweiterbar per TAP &amp; CSV/JSON</li>"
                f"<li><b>Analyse &amp; Diagramme:</b> Sternpassagen (inkl. Monte-Carlo-Fehler), Sternströme, "
                f"Doppelsterne, HRD / (U,V) / Toomre / AVR / Z-Profil sowie Einzel- &amp; Binär-Endstadien-Kandidaten</li>"
                f"<li><b>MP4-Videoaufnahme:</b> Echtzeit (1:1) &amp; Flüssig 25 FPS (volle GUI-Auflösung)</li>"
                f"</ul>"
                f"<p>Unter der Anleitung von Michael Hunnekuhl in Antigravity vollständig von "
                f"Gemini 4 Neon erstellt; Korrekturen in v1.2.0 mit Claude Opus 5.5 "
                f"(<a href='mailto:michael_hunnekuhl@web.de'>michael_hunnekuhl@web.de</a>)</p>"
            )
        else:
            txt = (
                f"<h3>{tr('app_name')} v{__version__}</h3>"
                f"<p>Interactive 3D flight simulation of our Solar System's local stellar neighborhood "
                f"(PySide6 + OpenGL + 3Dconnexion SpaceMouse).</p>"
                f"<ul>"
                f"<li><b>Loaded Stars:</b> {stars_n} up to {max_cat_str} ly (active display radius: ≤ {rad_disp} ly; "
                f"{rv_n} with measured 3D radial velocity)</li>"
                f"<li><b>Confirmed Exoplanets:</b> {exo_n} around {exo_h} host stars (NASA Exoplanet Archive)</li>"
                f"<li><b>Star Catalog:</b> ESA Gaia DR3 (selected by GCNS membership) + Hipparcos "
                f"+ expandable via TAP &amp; CSV/JSON</li>"
                f"<li><b>Analysis &amp; Diagrams:</b> Close encounters (with Monte Carlo uncertainties), stellar streams, "
                f"wide binaries, HRD / (U,V) / Toomre / AVR / Z-profile, plus single &amp; binary NS/BH progenitors</li>"
                f"<li><b>MP4 Video Recording:</b> Real-time (1:1) &amp; Smooth 25 FPS (full native GUI)</li>"
                f"</ul>"
                f"<p>Created completely by Gemini 4 Neon in Antigravity under the guidance of "
                f"Michael Hunnekuhl; corrections in v1.2.0 with Claude Opus 5.5 "
                f"(<a href='mailto:michael_hunnekuhl@web.de'>michael_hunnekuhl@web.de</a>)</p>"
            )
        QMessageBox.about(self, tr("dlg_about_title", app=tr("app_name")), txt)

    def _open_data_folder(self) -> None:
        try:
            os.startfile(str(self.app_dir / "data"))
        except Exception as exc:
            QMessageBox.warning(self, tr("msg_notice"), tr("msg_open_dir_err", err=exc))

    def _save_screenshot(self) -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_path = str(self.app_dir / "screenshots" / f"local_space_{ts}.png")
        path, _ = QFileDialog.getSaveFileName(self, tr("dlg_shot_title"), default_path, "PNG (*.png)")
        if path:
            # Entire program window (menu, control panel, 3D view with labels/HUD, status bar)
            pix = self.grab()
            pix.save(path, "PNG")
            self.statusBar().showMessage(tr("dlg_shot_saved", path=path), 4000)

    # =========================================================================
    # Full-GUI Native Resolution MP4 Video Recording (PBO + Qt Chrome)
    # =========================================================================
    def _set_record_mode_index(self, idx: int) -> None:
        clamped = 1 if idx == 1 else 0
        if self.cmb_record_mode.currentIndex() != clamped:
            self.cmb_record_mode.setCurrentIndex(clamped)
        else:
            self._on_record_mode_changed(clamped)

    def _on_record_mode_changed(self, idx: int) -> None:
        self._rec_mode = GuiVideoRecorder.MODE_SMOOTH_ACCEL if idx == 1 else GuiVideoRecorder.MODE_REALTIME
        for i, a in enumerate(self._rec_mode_menu_actions):
            a.blockSignals(True)
            a.setChecked(i == (1 if idx == 1 else 0))
            a.blockSignals(False)

    def _refresh_rec_chrome_snapshot(self) -> None:
        dpr = max(1.0, float(self.devicePixelRatioF()))
        win_pw = max(2, int(round(self.width() * dpr)))
        win_ph = max(2, int(round(self.height() * dpr)))
        canvas = QImage(win_pw, win_ph, QImage.Format.Format_RGB32)
        canvas.setDevicePixelRatio(dpr)
        canvas.fill(QColor(10, 15, 26))
        painter = QPainter(canvas)
        for widget in (self.menuBar(), self.left_panel, self.statusBar()):
            if widget is not None and widget.isVisible() and widget.width() > 0 and widget.height() > 0:
                pos = widget.mapTo(self, QPoint(0, 0))
                pix = widget.grab()
                if not pix.isNull():
                    painter.drawPixmap(pos, pix)
        painter.end()
        self._rec_chrome_packet = _snapshot_qimage(canvas, 0.0)

    def _on_rec_chrome_tick(self) -> None:
        if not self.recorder.is_recording:
            self.gl_widget.stop_video_capture()
            self._rec_timer.stop()
            self._rec_chrome_packet = None
            self._update_record_button_ui(force=True)
            return
        self._update_record_button_ui(force=False)
        self._refresh_rec_chrome_snapshot()

    def _on_pbo_video_frame(
        self,
        frame_ts: float,
        gl_raw: bytes,
        gl_w: int,
        gl_h: int,
        overlay_snap: Optional[Tuple[bytes, int, int, int]],
    ) -> None:
        if not self.recorder.is_recording:
            self.gl_widget.stop_video_capture()
            self._rec_timer.stop()
            self._rec_chrome_packet = None
            self._update_record_button_ui(force=True)
            return
        dpr = max(1.0, float(self.devicePixelRatioF()))
        win_pw = max(2, int(round(self.width() * dpr)))
        win_ph = max(2, int(round(self.height() * dpr)))
        if (
            self._rec_chrome_packet is None
            or self._rec_chrome_packet.width != win_pw
            or self._rec_chrome_packet.height != win_ph
        ):
            self._refresh_rec_chrome_snapshot()
        gl_origin = self.gl_widget.mapTo(self, QPoint(0, 0))
        gl_px = max(0, int(round(gl_origin.x() * dpr)))
        gl_py = max(0, int(round(gl_origin.y() * dpr)))
        self.recorder.push_gl_composite(
            captured_at=frame_ts,
            win_w=win_pw,
            win_h=win_ph,
            gl_raw_bottom_up=gl_raw,
            gl_w=gl_w,
            gl_h=gl_h,
            gl_x=gl_px,
            gl_y=gl_py,
            overlay_snap=overlay_snap,
            chrome_packet=self._rec_chrome_packet,
        )

    def _toggle_video_recording(self) -> None:
        if not self.recorder.is_recording:
            dpr = max(1.0, float(self.devicePixelRatioF()))
            win_pw = max(2, int(round(self.width() * dpr)))
            win_ph = max(2, int(round(self.height() * dpr)))
            ok, msg = self.recorder.start(win_pw, win_ph, mode=self._rec_mode)
            if not ok:
                QMessageBox.warning(self, tr("dlg_rec_unavail"), msg)
                return
            self._update_record_button_ui(force=True)
            self._refresh_rec_chrome_snapshot()
            self.gl_widget.start_video_capture(self._on_pbo_video_frame, fps=self.recorder.fps)
            self._rec_timer.start()
            self.gl_widget.refresh()
            self.statusBar().showMessage(msg, 5000)
        else:
            self._rec_timer.stop()
            self.gl_widget.stop_video_capture()
            self._rec_chrome_packet = None
            self.btn_record_video.setEnabled(False)
            self.btn_record_video.setText(tr("btn_record_saving"))
            temp_path, err = self.recorder.stop()
            self.btn_record_video.setEnabled(True)
            self._update_record_button_ui(force=True)

            if err or temp_path is None:
                QMessageBox.warning(self, tr("dlg_rec_title"), err or tr("dlg_rec_fail"))
                return

            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_mp4 = str(self.app_dir / "videos" / f"local_space_{ts}.mp4")
            dest_path, _ = QFileDialog.getSaveFileName(
                self, tr("dlg_rec_save_title"), default_mp4, "MP4 Video (*.mp4)"
            )
            if not dest_path:
                self.recorder.discard_temp(temp_path)
                self.statusBar().showMessage(tr("dlg_rec_discarded"), 4000)
                return
            if not dest_path.lower().endswith(".mp4"):
                dest_path += ".mp4"

            ok, save_msg = self.recorder.save_and_cleanup(temp_path, Path(dest_path))
            if ok:
                self.statusBar().showMessage(save_msg, 6000)
                QMessageBox.information(
                    self,
                    tr("dlg_rec_saved_title"),
                    tr("dlg_rec_saved_msg", msg=save_msg, frames=self.recorder.frames_written),
                )
            else:
                QMessageBox.warning(self, tr("dlg_rec_save_err_title"), save_msg)

    def _update_record_button_ui(self, force: bool = False) -> None:
        active = self.recorder.is_recording
        sec = int(self.recorder.elapsed_seconds) if active else -1
        state_changed = force or (active != self._last_rec_ui_active)
        sec_changed = state_changed or (sec != self._last_rec_ui_sec)

        if active:
            if sec_changed:
                mm, ss = divmod(sec, 60)
                self.btn_record_video.setText(tr("btn_record_stop", mm=mm, ss=ss))
                if hasattr(self, "act_record_video"):
                    self.act_record_video.setText(tr("menu_record_stop", mm=mm, ss=ss))
            if state_changed:
                self.btn_record_video.setObjectName("RecordButtonActive")
                self.btn_record_video.style().unpolish(self.btn_record_video)
                self.btn_record_video.style().polish(self.btn_record_video)
                self.cmb_record_mode.setEnabled(False)
                for a in self._rec_mode_menu_actions:
                    a.setEnabled(False)
        else:
            if state_changed:
                self.btn_record_video.setText(tr("btn_record_idle"))
                self.btn_record_video.setObjectName("")
                if hasattr(self, "act_record_video"):
                    self.act_record_video.setText(tr("menu_record_start"))
                self.btn_record_video.style().unpolish(self.btn_record_video)
                self.btn_record_video.style().polish(self.btn_record_video)
                self.cmb_record_mode.setEnabled(True)
                for a in self._rec_mode_menu_actions:
                    a.setEnabled(True)

        self._last_rec_ui_active = active
        self._last_rec_ui_sec = sec

    # =========================================================================
    # Live Language Switching (German / English)
    # =========================================================================
    def _set_ui_language(self, lang: str) -> None:
        code = "en" if lang == "en" else "de"
        if get_language() == code:
            return
        set_language(code)
        apply_number_locale(code)
        self._retranslate_ui()
        self._save_session_state()

    def _retranslate_ui(self) -> None:
        self.setWindowTitle(f"{tr('app_name')} v{__version__}")
        self.cmb_language.blockSignals(True)
        self.cmb_language.setCurrentIndex(0 if get_language() == "de" else 1)
        self.cmb_language.blockSignals(False)

        self._build_menubar()
        self.lbl_panel_header.setText(tr("panel_title"))
        self.lbl_record_mode.setText(tr("lbl_record_mode"))
        self.cmb_record_mode.blockSignals(True)
        self.cmb_record_mode.setItemText(0, tr("rec_mode_realtime"))
        self.cmb_record_mode.setItemText(1, tr("rec_mode_smooth"))
        self.cmb_record_mode.blockSignals(False)
        self._update_header_subtitle()

        for idx, k in enumerate(["tab_stars", "tab_exo", "tab_time", "tab_view", "tab_spacemouse", "tab_analysis"]):
            self.tabs.setTabText(idx, tr(k))

        # Tab 1
        self.txt_star_search.setPlaceholderText(tr("search_star_placeholder"))
        self.lbl_sort_by.setText(tr("lbl_sort_by"))
        for i, k in enumerate(["sort_distance", "sort_brightness", "sort_name", "sort_exoplanets", "sort_radius", "sort_speed"]):
            self.cmb_star_sort.setItemText(i, tr(k))
        self.tree_stars.setHeaderLabels([tr("col_star_name"), tr("col_star_sp"), tr("col_star_dist"), tr("col_star_exo")])
        self.btn_fly_star.setText(tr("btn_fly_to_star"))
        self.btn_expand_cat.setText(tr("btn_expand_catalog"))
        self.grp_star_info.setTitle(tr("grp_star_info"))

        # Tab 2
        self.txt_exo_search.setPlaceholderText(tr("search_exo_placeholder"))
        self.chk_exo_hab.setText(tr("chk_exo_habitable"))
        self.tree_exo.setHeaderLabels([tr("col_exo_planet"), tr("col_exo_host"), tr("col_exo_dist"), tr("col_exo_rad")])
        self.btn_sync_exo.setText(tr("btn_sync_exo"))
        self.grp_exo_detail.setTitle(tr("grp_exo_detail"))

        # Tab 3
        self.grp_epoch.setTitle(tr("grp_epoch"))
        self.lbl_epoch_yr.setText(tr("lbl_epoch_year"))
        self.btn_now.setText(tr("btn_now"))
        self.btn_j2000.setText(tr("btn_j2000"))
        self.cmb_encounters.setItemText(0, tr("cmb_enc_prompt"))
        for i, (k_enc, _, _) in enumerate(ENCOUNTER_PRESETS[1:], start=1):
            self.cmb_encounters.setItemText(i, tr(k_enc))
        self.grp_play.setTitle(tr("grp_anim"))
        self.btn_play_pause.setText(tr("btn_pause") if self.gl_widget.is_playing else tr("btn_play"))
        self.lbl_speed_unit.setText(tr("lbl_unit"))
        for i, (ku, _) in enumerate(SPEED_UNITS):
            self.cmb_speed_unit.setItemText(i, tr(ku))
        self.lbl_speed_factor.setText(tr("lbl_factor"))
        self.lbl_kin_mode.setText(tr("lbl_kin_mode"))
        self.cmb_kin_mode.setItemText(0, tr("kin_linear"))
        self.cmb_kin_mode.setItemText(1, tr("kin_epicyclic"))
        self._apply_speed_from_ui()
        self.grp_trails.setTitle(tr("grp_trails"))
        self.chk_show_trails.setText(tr("chk_show_trails"))
        self.lbl_trail_scope.setText(tr("lbl_trail_scope"))
        self.cmb_trail_scope.setItemText(0, tr("trail_scope_sel"))
        self.cmb_trail_scope.setItemText(1, tr("trail_scope_bright"))
        self.cmb_trail_scope.setItemText(2, tr("trail_scope_exo"))
        self.lbl_trail_span.setText(tr("lbl_trail_span"))
        self.chk_show_vectors.setText(tr("chk_show_vectors"))
        self.grp_range.setTitle(tr("grp_range"))
        self.chk_use_range.setText(tr("chk_use_range"))
        self.lbl_range_start.setText(tr("lbl_start"))
        self.lbl_range_end.setText(tr("lbl_end"))
        self.chk_loop_range.setText(tr("chk_loop_range"))
        self.btn_range_start.setText(tr("btn_start_range"))

        # Tab 4
        self.grp_nav.setTitle(tr("grp_nav_lang"))
        self.lbl_language.setText(tr("lbl_language"))
        self.lbl_cam_mode.setText(tr("lbl_cam_mode"))
        self.cmb_cam_mode.setItemText(0, tr("cam_mode_fly"))
        self.cmb_cam_mode.setItemText(1, tr("cam_mode_orbit"))
        self.lbl_fly_speed.setText(tr("lbl_fly_speed"))
        self.lbl_mouse_zoom.setText(tr("lbl_mouse_zoom"))
        self.lbl_mouse_zoom_sm.setText(tr("lbl_mouse_zoom"))
        self.grp_star_vis.setTitle(tr("grp_star_vis"))
        self.lbl_color_mode.setText(tr("lbl_color_mode"))
        for i, ck in enumerate([
            "color_mode_spectral",
            "color_mode_speed",
            "color_mode_population",
            "color_mode_vertical_w",
            "color_mode_stream",
        ]):
            self.cmb_color_mode.setItemText(i, tr(ck))
        self.lbl_size_mode.setText(tr("lbl_size_mode"))
        self.cmb_size_mode.setItemText(0, tr("size_mode_radius"))
        self.cmb_size_mode.setItemText(1, tr("size_mode_lum"))
        self.lbl_star_size.setText(tr("lbl_star_size"))
        self.lbl_star_glow.setText(tr("lbl_star_glow"))
        self.lbl_max_dist_title.setText(tr("lbl_max_dist"))
        self.lbl_max_dist_val.setText(f"{self.sld_max_dist.value()} {'Lj' if get_language() == 'de' else 'ly'}")
        self.lbl_max_mag_title.setText(tr("lbl_max_mag"))
        self.grp_spec.setTitle(tr("grp_spectral_filter"))
        if "RG" in self._spec_checks:
            self._spec_checks["RG"].setText(tr("spec_rg"))
        if "D" in self._spec_checks:
            self._spec_checks["D"].setText(tr("spec_d"))
        if "NS" in self._spec_checks:
            self._spec_checks["NS"].setText(tr("spec_ns"))
        self.grp_progenitors.setTitle(tr("grp_progenitors"))
        self.lbl_prog_mode.setText(tr("lbl_prog_mode"))
        for i, pk in enumerate(["prog_mode_none", "prog_mode_ns", "prog_mode_bh", "prog_mode_both"]):
            self.cmb_prog_mode.setItemText(i, tr(pk))
        self.chk_prog_binaries.setText(tr("chk_prog_binaries"))
        self.chk_prog_isolate.setText(tr("chk_prog_isolate"))
        self._update_progenitor_summary()
        self.grp_overlays.setTitle(tr("grp_overlays"))
        self.chk_grid.setText(tr("chk_grid"))
        self.chk_shells.setText(tr("chk_shells"))
        self.chk_stems.setText(tr("chk_stems"))
        self.chk_labels.setText(tr("chk_labels"))
        self.chk_class_symbols.setText(tr("chk_class_symbols"))
        self.chk_exo_rings.setText(tr("chk_exo_rings"))
        self.chk_exo_orbits.setText(tr("chk_exo_orbits"))
        self.chk_bg_sky.setText(tr("chk_bg_sky"))
        self.chk_hud.setText(tr("chk_hud"))
        self.chk_legend.setText(tr("chk_legend"))
        self.btn_disp_settings.setText(tr("btn_disp_settings"))
        self.grp_grid_cfg.setTitle(tr("grp_grid_settings"))
        self.lbl_grid_radial.setText(tr("lbl_grid_radial"))
        self.spn_grid_radial.setSuffix(" Lj" if get_language() == "de" else " ly")
        self.lbl_grid_angle.setText(tr("lbl_grid_angle"))
        self.lbl_grid_trans.setText(tr("lbl_grid_surface_trans"))
        self.lbl_grid_surf_color.setText(tr("lbl_grid_surface_color"))
        self.grp_cam.setTitle(tr("grp_cam_presets"))
        for k, b in self._cam_preset_btns.items():
            b.setText(tr(k))

        # Tab 5
        self.grp_sm_conn.setTitle(tr("grp_sm_conn"))
        self.chk_sm_enabled.setText(tr("chk_sm_enabled"))
        self.btn_sm_reconn.setText(tr("btn_sm_reconn"))
        self.grp_sm_cfg.setTitle(tr("grp_sm_cfg"))
        self.lbl_sm_mode.setText(tr("lbl_mode"))
        self.cmb_sm_mode.setItemText(0, tr("sm_mode_fly"))
        self.cmb_sm_mode.setItemText(1, tr("sm_mode_orbit"))
        self.lbl_sm_zoom_axis.setText(tr("lbl_sm_zoom_axis"))
        self.cmb_sm_zoom_axis.setItemText(0, tr("sm_zoom_vertical"))
        self.cmb_sm_zoom_axis.setItemText(1, tr("sm_zoom_depth"))
        self.lbl_sm_cable.setText(tr("lbl_sm_cable"))
        self.cmb_sm_cable.setItemText(0, tr("sm_cable_toward"))
        self.cmb_sm_cable.setItemText(1, tr("sm_cable_away"))
        self.lbl_sm_rot.setText(tr("lbl_sm_rot"))
        self.lbl_sm_zoom.setText(tr("lbl_sm_zoom"))
        self.lbl_sm_pan.setText(tr("lbl_sm_pan"))
        self.lbl_sm_dz.setText(tr("lbl_sm_dz"))
        self.grp_sm_opt.setTitle(tr("grp_sm_opt"))
        self.chk_sm_dom.setText(tr("chk_sm_dom"))
        self.chk_sm_hor.setText(tr("chk_sm_hor"))
        self.chk_sm_iz.setText(tr("chk_sm_iz"))
        self.chk_sm_ir.setText(tr("chk_sm_ir"))
        self.chk_sm_ip.setText(tr("chk_sm_ip"))
        self.grp_sm_tel.setTitle(tr("grp_sm_tel"))
        for tk, lbl in self._sm_tel_labels.items():
            lbl.setText(tr(tk))
        self.grp_mouse.setTitle(tr("grp_mouse_help"))
        self.lbl_mouse_help.setText(tr("lbl_mouse_help"))

        # Tab 6 (Analysis) + Diagrams Dialog
        if hasattr(self, "analysis_panel"):
            self.analysis_panel.retranslate_ui()
        if self._diagrams_dialog is not None:
            self._diagrams_dialog.retranslate_ui()

        self._populate_star_list()
        self._populate_exoplanet_list()
        self._update_star_info_panel(self.gl_widget.selected_id)
        self._update_exo_detail_panel(self.gl_widget.selected_id)
        self.gl_widget.refresh()

    # =========================================================================
    # State Save / Load & Borderless Fullscreen
    # =========================================================================
    def _collect_state_dict(self) -> Dict:
        return {
            "catalog_radius_version": 201,
            "language": get_language(),
            "epoch_year": self.gl_widget.current_year,
            "camera_mode": self.gl_widget.camera.mode,
            "flight_speed_ly_s": self.gl_widget.camera.flight_speed_ly_s,
            "mouse_zoom_sensitivity": self.gl_widget.camera.mouse_zoom_sensitivity,
            "star_color_mode": self.gl_widget.star_color_mode,
            "star_size_mode": self.gl_widget.star_size_mode,
            "star_size_mult": self.gl_widget.star_size_mult,
            "star_glow_strength": self.gl_widget.star_glow_strength,
            "max_distance_ly": self.gl_widget.max_distance_ly,
            "max_app_mag": self.gl_widget.max_app_mag,
            "kinematics_mode": self.gl_widget.kinematics_mode,
            "show_galactic_grid": self.gl_widget.show_galactic_grid,
            "show_distance_shells": self.gl_widget.show_distance_shells,
            "show_height_stems": self.gl_widget.show_height_stems,
            "show_labels": self.gl_widget.show_labels,
            "show_class_symbols": self.gl_widget.show_class_symbols,
            "show_exo_rings": self.gl_widget.show_exo_rings,
            "show_exo_orbits": self.gl_widget.show_exo_orbits,
            "show_trails": self.gl_widget.show_trails,
            "trail_scope": self.gl_widget.trail_scope,
            "trail_half_span_yr": self.gl_widget.trail_half_span_yr,
            "show_velocity_vectors": self.gl_widget.show_velocity_vectors,
            "show_bg_sky": self.gl_widget.show_bg_sky,
            "show_hud": self.gl_widget.show_hud,
            "show_spectral_legend": self.gl_widget.show_spectral_legend,
            "focus_id": self.gl_widget.focus_id,
            "selected_id": self.gl_widget.selected_id,
            "visual_settings": self.gl_widget.visual_settings.to_dict(),
        }

    def _apply_state_dict(self, data: Dict) -> None:
        """Apply a saved state completely; with an invalid value the previous state is restored and the error raised."""
        if not isinstance(data, dict):
            raise ValueError("invalid state file")
        before = self._collect_state_dict()
        try:
            self._apply_state_values(data)
        except Exception as exc:
            self._apply_state_values(before)
            raise ValueError(f"invalid state file: {exc}") from exc

    def _apply_state_values(self, data: Dict) -> None:
        if "visual_settings" in data:
            self.gl_widget.apply_visual_settings(VisualSettings.from_dict(data["visual_settings"]))
            self._sync_grid_ui_from_settings()
        if "epoch_year" in data:
            self.gl_widget.set_epoch(float(data["epoch_year"]))
        if "camera_mode" in data:
            self.gl_widget.set_camera_mode(str(data["camera_mode"]))
        if "flight_speed_ly_s" in data:
            self.sld_fly_speed.setValue(int(round(float(data["flight_speed_ly_s"]))))
        if "mouse_zoom_sensitivity" in data:
            self.sld_mouse_zoom.setValue(int(round(float(data["mouse_zoom_sensitivity"]) * 100)))
        if "star_color_mode" in data:
            cm = str(data["star_color_mode"])
            if cm in COLOR_MODES:
                self.cmb_color_mode.setCurrentIndex(COLOR_MODES.index(cm))
        if "star_size_mode" in data:
            self.cmb_size_mode.setCurrentIndex(1 if data["star_size_mode"] == "luminosity" else 0)
        if "star_size_mult" in data:
            self.sld_star_size.setValue(int(round(float(data["star_size_mult"]) * 100)))
        if "star_glow_strength" in data:
            self.sld_star_glow.setValue(int(round(float(data["star_glow_strength"]) * 100)))
        if "max_distance_ly" in data:
            saved_d = float(data["max_distance_ly"])
            # Upgrade legacy 100-ly / 150-ly (incl. 155/160 ly slider max) sessions cleanly to 200 ly
            if data.get("catalog_radius_version", 0) < 201 and saved_d <= 165.0 and self.sld_max_dist.maximum() >= 200:
                saved_d = 200.0
            self.sld_max_dist.setValue(min(self.sld_max_dist.maximum(), int(round(saved_d))))
        if "max_app_mag" in data:
            self.sld_max_mag.setValue(int(round(float(data["max_app_mag"]) * 10)))
        if "kinematics_mode" in data:
            self.cmb_kin_mode.setCurrentIndex(1 if data["kinematics_mode"] == "epicyclic" else 0)

        for key, chk in [
            ("show_galactic_grid", self.chk_grid),
            ("show_distance_shells", self.chk_shells),
            ("show_height_stems", self.chk_stems),
            ("show_labels", self.chk_labels),
            ("show_class_symbols", self.chk_class_symbols),
            ("show_exo_rings", self.chk_exo_rings),
            ("show_exo_orbits", self.chk_exo_orbits),
            ("show_trails", self.chk_show_trails),
            ("show_velocity_vectors", self.chk_show_vectors),
            ("show_bg_sky", self.chk_bg_sky),
            ("show_hud", self.chk_hud),
            ("show_spectral_legend", self.chk_legend),
        ]:
            if key in data:
                chk.setChecked(bool(data[key]))

        if "trail_scope" in data:
            sc_map = {"selected": 0, "bright": 1, "exo": 2}
            self.cmb_trail_scope.setCurrentIndex(sc_map.get(str(data["trail_scope"]), 1))
        if "trail_half_span_yr" in data:
            self.spn_trail_span.setValue(max(5, int(round(float(data["trail_half_span_yr"]) / 1000.0))))

        if data.get("focus_id") in self.catalog.star_map:
            self.gl_widget.focus_on_star(str(data["focus_id"]), animate=False)

    def _save_session_state(self) -> None:
        try:
            self._session_file.parent.mkdir(parents=True, exist_ok=True)
            self._session_file.write_text(json.dumps(self._collect_state_dict(), indent=2), encoding="utf-8")
        except Exception:
            pass

    def _restore_session_or_default(self) -> None:
        if self._session_file.exists():
            try:
                data = json.loads(self._session_file.read_text(encoding="utf-8"))
                self._apply_state_dict(data)
                # Always start with focus on the Sun at program startup
                self.gl_widget.focus_on_star("sun", animate=False)
                return
            except Exception:
                pass
        self.gl_widget.focus_on_star("sun", animate=False)

    def _save_state_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("menu_save_state"), str(self.app_dir / "local_space_state.json"), "JSON (*.json)")
        if path:
            Path(path).write_text(json.dumps(self._collect_state_dict(), indent=2), encoding="utf-8")

    def _load_state_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("menu_load_state"), str(self.app_dir), "JSON (*.json)")
        if path:
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
                self._apply_state_dict(data)
            except Exception as exc:
                QMessageBox.warning(self, tr("msg_error"), str(exc))

    def _set_fullscreen(self, enabled: bool) -> None:
        """Toggle a Windows DWM-safe borderless fullscreen mode.

        Background (QTBUG-41309): Sizing a frameless OpenGL window to exact screen
        dimensions puts it into Windows DWM exclusive Direct-Flip mode, causing
        QMenuBar dropdown popups to render behind the OpenGL surface and become
        unclickable. Sizing to screen height + 1 px with a 1 px bottom margin
        reliably avoids Direct-Flip while filling 100% of the monitor and keeping
        the top menu bar and all menus fully interactive.
        """
        if enabled == self._is_borderless_fullscreen:
            return
        if enabled:
            self._pre_fs_was_maximized = self.isMaximized()
            self._pre_fs_geometry = self.normalGeometry() if self._pre_fs_was_maximized else self.geometry()
            screen = self.screen()
            geo = screen.geometry() if screen is not None else self.geometry()

            self._is_borderless_fullscreen = True
            self.left_panel.setVisible(False)
            self.statusBar().setVisible(False)
            self._btn_exit_fullscreen.setVisible(True)
            self.setWindowFlags(self._normal_window_flags | Qt.WindowType.FramelessWindowHint)
            self.setContentsMargins(0, 0, 0, 1)
            self.setGeometry(geo.x(), geo.y(), geo.width(), geo.height() + 1)
            self.show()
            self.raise_()
            self.activateWindow()
        else:
            self._is_borderless_fullscreen = False
            self.left_panel.setVisible(True)
            self.statusBar().setVisible(True)
            self._btn_exit_fullscreen.setVisible(False)
            self.setContentsMargins(0, 0, 0, 0)
            self.setWindowFlags(self._normal_window_flags)
            if self._pre_fs_was_maximized:
                self.showMaximized()
            else:
                self.showNormal()
                if self._pre_fs_geometry is not None:
                    self.setGeometry(self._pre_fs_geometry)
            self.raise_()
            self.activateWindow()

        self.gl_widget.refresh()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            if self._is_borderless_fullscreen:
                self.act_fullscreen.setChecked(False)
            else:
                self._clear_all_selection_and_highlights()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._save_session_state()
        if self._diagrams_dialog is not None:
            self._diagrams_dialog.close()
        if hasattr(self, "analysis_panel"):
            self.analysis_panel.shutdown_workers()
        if self.recorder.is_recording:
            self._rec_timer.stop()
            self.gl_widget.stop_video_capture()
            temp_path, _ = self.recorder.stop()
            self.recorder.discard_temp(temp_path)
        self.spacemouse.stop()
        super().closeEvent(event)
