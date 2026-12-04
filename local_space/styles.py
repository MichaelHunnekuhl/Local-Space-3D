"""Modern dark-theme QSS stylesheet for the PySide6 interface (matching Solar System 3D)."""

from pathlib import Path

_ICON_DIR = (Path(__file__).resolve().parent / "icons").as_posix()

DARK_SPACE_QSS = """
QMainWindow, QDialog {
    background-color: #0e131f;
    color: #e2eaf5;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9.5pt;
}

QWidget {
    color: #e2eaf5;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9.5pt;
}

/* Top Windows menu bar */
QMenuBar {
    background-color: #131a2a;
    color: #dbe6f5;
    border-bottom: 1px solid #22304a;
    padding: 3px 6px;
    spacing: 4px;
}

QMenuBar::item {
    background: transparent;
    padding: 5px 10px;
    border-radius: 5px;
}

QMenuBar::item:selected {
    background-color: #213250;
    color: #ffffff;
}

QMenu {
    background-color: #151d2e;
    color: #e2eaf5;
    border: 1px solid #2a3b5c;
    border-radius: 6px;
    padding: 5px;
}

QMenu::item {
    padding: 6px 26px 6px 14px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #25406b;
    color: #ffffff;
}

QMenu::separator {
    height: 1px;
    background: #25344f;
    margin: 4px 8px;
}

/* Splitter between left control panel and right 3D viewport */
QSplitter::handle {
    background-color: #1e2a42;
    width: 3px;
}

QSplitter::handle:hover {
    background-color: #38bdf8;
}

/* Left control panel */
#LeftControlPanel {
    background-color: #111827;
    border-right: 1px solid #1f2d45;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #1f2e47;
    border-radius: 6px;
    background-color: #131b2b;
    top: -1px;
}

QTabBar::tab {
    background-color: #162033;
    color: #9cb0cc;
    border: 1px solid #1f2e47;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 6px 6px;
    margin-right: 1px;
    font-weight: 600;
    font-size: 8.3pt;
}

QTabBar::tab:selected {
    background-color: #1d2c46;
    color: #7dd3fc;
    border-color: #2e4a73;
}

QTabBar::tab:hover:!selected {
    background-color: #1b2840;
    color: #d7e4f5;
}

/* Group boxes */
QGroupBox {
    border: 1px solid #233350;
    border-radius: 7px;
    margin-top: 12px;
    padding: 10px 8px 8px 8px;
    background-color: #162033;
    font-weight: 600;
    color: #93c5fd;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 5px;
    background-color: #162033;
    border-radius: 3px;
}

/* Buttons */
QPushButton {
    background-color: #1d2c46;
    color: #e6effa;
    border: 1px solid #2e4469;
    border-radius: 6px;
    padding: 6px 11px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #263b5e;
    border-color: #38bdf8;
    color: #ffffff;
}

QPushButton:pressed {
    background-color: #17243b;
}

QPushButton:disabled {
    background-color: #171f30;
    color: #627490;
    border-color: #202c42;
}

QPushButton#PrimaryButton {
    background-color: #0284c7;
    border: 1px solid #38bdf8;
    color: #ffffff;
}

QPushButton#PrimaryButton:hover {
    background-color: #0ea5e9;
}

QPushButton#PlayButtonActive {
    background-color: #059669;
    border: 1px solid #34d399;
    color: #ffffff;
}

QPushButton#PlayButtonActive:hover {
    background-color: #10b981;
}

QPushButton#RecordButtonActive {
    background-color: #b91c1c;
    border: 1px solid #f87171;
    color: #ffffff;
}

QPushButton#RecordButtonActive:hover {
    background-color: #dc2626;
}

/* Input fields, date pickers, spin boxes, combo boxes */
QLineEdit, QDateTimeEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #0d1422;
    color: #eef5ff;
    border: 1px solid #283a59;
    border-radius: 5px;
    padding: 5px 8px;
    selection-background-color: #0284c7;
}

QLineEdit:focus, QDateTimeEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #38bdf8;
}

/* Clearly visible up/down buttons of spin boxes */
QAbstractSpinBox {
    padding-right: 20px;
}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    subcontrol-origin: border;
    width: 18px;
    background-color: #1d2c46;
    border-left: 1px solid #283a59;
}
QAbstractSpinBox::up-button {
    subcontrol-position: top right;
    border-top-right-radius: 5px;
    border-bottom: 1px solid #283a59;
}
QAbstractSpinBox::down-button {
    subcontrol-position: bottom right;
    border-bottom-right-radius: 5px;
}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {
    background-color: #263b5e;
}
QAbstractSpinBox::up-arrow {
    image: url(@ICONS@/spin_up.svg);
    width: 10px;
    height: 7px;
}
QAbstractSpinBox::down-arrow {
    image: url(@ICONS@/spin_down.svg);
    width: 10px;
    height: 7px;
}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {
    image: url(@ICONS@/spin_up_off.svg);
}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {
    image: url(@ICONS@/spin_down_off.svg);
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: #151e30;
    color: #e2eaf5;
    border: 1px solid #2d4266;
    selection-background-color: #0284c7;
}

/* Tree, list, and table views */
QTreeWidget, QListWidget, QTableWidget {
    background-color: #0d1422;
    alternate-background-color: #111a2c;
    color: #e2eaf5;
    border: 1px solid #233350;
    border-radius: 6px;
    outline: none;
}

QTreeWidget::item, QListWidget::item {
    padding: 3px 4px;
    border-radius: 3px;
}

QTreeWidget::item:selected, QListWidget::item:selected, QTableWidget::item:selected {
    background-color: #1f4878;
    color: #ffffff;
}

QTreeWidget::item:hover:!selected, QListWidget::item:hover:!selected {
    background-color: #18253c;
}

QHeaderView::section {
    background-color: #172236;
    color: #a9c0de;
    padding: 5px 8px;
    border: none;
    border-bottom: 1px solid #253654;
    font-weight: 600;
}

/* Checkboxes */
QCheckBox {
    spacing: 7px;
    padding: 2px 0;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #354c73;
    background-color: #0d1422;
}

QCheckBox::indicator:checked {
    background-color: #0284c7;
    border-color: #38bdf8;
}

/* Horizontal sliders */
QSlider:horizontal {
    min-height: 24px;
}

QSlider::groove:horizontal {
    height: 6px;
    background: #1f2d45;
    border-radius: 3px;
    margin: 0 2px;
}

QSlider::sub-page:horizontal {
    background: #0ea5e9;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #e0f2fe;
    border: 2px solid #0284c7;
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 9px;
}

QSlider::handle:horizontal:hover {
    background: #ffffff;
    border-color: #38bdf8;
}

/* Progress bars */
QProgressBar {
    background-color: #0d1422;
    border: 1px solid #243554;
    border-radius: 4px;
    text-align: center;
    color: #cfe4fa;
    height: 14px;
    font-size: 8pt;
}

QProgressBar::chunk {
    background-color: #0ea5e9;
    border-radius: 3px;
}

/* Info text panels */
QTextEdit, QPlainTextEdit, QTextBrowser {
    background-color: #0d1422;
    color: #d6e3f5;
    border: 1px solid #233350;
    border-radius: 6px;
    padding: 6px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: #0f1626;
    width: 10px;
    margin: 0;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background: #2b3f63;
    min-height: 24px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: #3d5b8e;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollArea {
    border: none;
    background: transparent;
}

/* Status bar */
QStatusBar {
    background-color: #131a2a;
    color: #a9bed8;
    border-top: 1px solid #22304a;
    font-size: 8.8pt;
}

QStatusBar::item {
    border: none;
}

QLabel#BadgeConnected {
    background-color: #064e3b;
    color: #6ee7b7;
    border: 1px solid #10b981;
    border-radius: 5px;
    padding: 4px 8px;
    font-weight: 600;
}

QLabel#BadgeDisconnected {
    background-color: #1e293b;
    color: #94a3b8;
    border: 1px solid #334155;
    border-radius: 5px;
    padding: 4px 8px;
}
""".replace("@ICONS@", _ICON_DIR)
