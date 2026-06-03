"""
main.py
-------
Uygulama giris noktasi.
Calistirmak icin: python main.py
"""

import sys
import os

# Windows'ta Turkce karakter sorunu icin
if sys.platform == "win32":
    import ctypes
    try:
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass

from PyQt6.QtWidgets import QApplication  # type: ignore  # noqa: F401
from PyQt6.QtGui import QFont             # type: ignore  # noqa: F401

from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NoSQL SQL Donusum Sistemi")
    app.setOrganizationName("ProLab2")

    # Global font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
