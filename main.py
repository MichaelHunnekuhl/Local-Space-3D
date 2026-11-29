"""Entry point for the interactive 3D Local Stellar Neighborhood Simulation."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication

from local_space import __app_name__
from local_space.main_window import MainWindow
from local_space.styles import DARK_SPACE_QSS


def main() -> int:
    app_dir = Path(__file__).resolve().parent

    # Register working directory early so hidapi.dll can be discovered on Windows
    if hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(app_dir))
    os.environ["PATH"] = str(app_dir) + os.pathsep + os.environ.get("PATH", "")

    # OpenGL surface format: 24-bit depth buffer + 4x MSAA
    fmt = QSurfaceFormat()
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    fmt.setSamples(4)
    fmt.setSwapBehavior(QSurfaceFormat.SwapBehavior.DoubleBuffer)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_SPACE_QSS)

    window = MainWindow(app_dir=app_dir)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
