"""
gui/styles.py
-------------
Uygulama genelinde kullanilan QSS (Qt Style Sheet) stilleri.
Modern, koyu tema. Premium goruntu.
"""

MAIN_STYLE = """
/* ── Genel ───────────────────────────────────────── */
QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}

/* ── Ana Pencere ─────────────────────────────────── */
QMainWindow {
    background-color: #1e1e2e;
}

/* ── Toolbar / Butonlar ──────────────────────────── */
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 7px 18px;
    font-weight: 600;
    font-size: 13px;
    min-width: 110px;
}
QPushButton:hover {
    background-color: #45475a;
    border-color: #89b4fa;
    color: #89b4fa;
}
QPushButton:pressed {
    background-color: #89b4fa;
    color: #1e1e2e;
}
QPushButton:disabled {
    background-color: #2a2a3d;
    color: #6c7086;
    border-color: #313244;
}

/* Dönüştür butonu – vurgulu */
QPushButton#btn_convert {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
}
QPushButton#btn_convert:hover {
    background-color: #b4d0ff;
}
QPushButton#btn_convert:disabled {
    background-color: #313244;
    color: #6c7086;
}

/* PDF Aktar butonu - yesil ton */
QPushButton#btn_export {
    background-color: #a6e3a1;
    color: #1e1e2e;
    border: none;
}
QPushButton#btn_export:hover {
    background-color: #c2f0be;
}
QPushButton#btn_export:disabled {
    background-color: #313244;
    color: #6c7086;
}

/* Sıfırla butonu – kırmızı ton */
QPushButton#btn_reset {
    background-color: #f38ba8;
    color: #1e1e2e;
    border: none;
}
QPushButton#btn_reset:hover {
    background-color: #f5a9c0;
}
QPushButton#btn_reset:disabled {
    background-color: #313244;
    color: #6c7086;
}

/* ── Araç Çubuğu ─────────────────────────────────── */
QFrame#toolbar {
    background-color: #181825;
    border-bottom: 1px solid #313244;
    padding: 6px 10px;
}

/* ── Etiketler ───────────────────────────────────── */
QLabel {
    color: #cdd6f4;
}
QLabel#lbl_section {
    color: #89b4fa;
    font-weight: 700;
    font-size: 12px;
    padding: 4px 0px 2px 0px;
}

/* ── JSON Tree ───────────────────────────────────── */
QTreeWidget {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 6px;
    color: #cdd6f4;
    padding: 4px;
    alternate-background-color: #1e1e2e;
    selection-background-color: #313244;
}
QTreeWidget::item {
    padding: 3px 4px;
    border-radius: 4px;
}
QTreeWidget::item:hover {
    background-color: #2a2a3d;
}
QTreeWidget::item:selected {
    background-color: #313244;
    color: #89b4fa;
}
QTreeWidget::branch {
    background-color: transparent;
}

/* ── Tablo (DataGrid) ────────────────────────────── */
QTableWidget {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 6px;
    gridline-color: #313244;
    selection-background-color: #313244;
    alternate-background-color: #1e1e2e;
}
QTableWidget::item {
    padding: 5px 8px;
}
QTableWidget::item:selected {
    background-color: #313244;
    color: #89b4fa;
}
QHeaderView::section {
    background-color: #24273a;
    color: #89b4fa;
    border: none;
    border-right: 1px solid #313244;
    border-bottom: 1px solid #45475a;
    padding: 6px 10px;
    font-weight: 700;
    font-size: 12px;
}

/* ── ComboBox ────────────────────────────────────── */
QComboBox {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 5px 10px;
    color: #cdd6f4;
    min-width: 160px;
}
QComboBox:hover {
    border-color: #89b4fa;
}
QComboBox::drop-down {
    border: none;
    padding-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #313244;
    border: 1px solid #45475a;
    selection-background-color: #45475a;
    color: #cdd6f4;
    outline: none;
}

/* ── Durum Çubuğu ────────────────────────────────── */
QStatusBar {
    background-color: #181825;
    color: #a6adc8;
    border-top: 1px solid #313244;
    font-size: 12px;
    padding: 3px 8px;
}

/* ── Splitter ────────────────────────────────────── */
QSplitter::handle {
    background-color: #313244;
    width: 4px;
}
QSplitter::handle:hover {
    background-color: #89b4fa;
}

/* ── ScrollBar ───────────────────────────────────── */
QScrollBar:vertical {
    background: #1e1e2e;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #45475a;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #89b4fa;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: #1e1e2e;
    height: 8px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #45475a;
    border-radius: 4px;
    min-width: 20px;
}
QScrollBar::handle:horizontal:hover {
    background: #89b4fa;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* ── Panel başlık çerçeveleri ─────────────────────── */
QFrame#panel_left, QFrame#panel_right {
    background-color: #1e1e2e;
    border-radius: 8px;
}

/* ── İlerleme çubuğu ─────────────────────────────── */
QProgressBar {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 4px;
    text-align: center;
    color: #cdd6f4;
    font-size: 11px;
    max-height: 14px;
}
QProgressBar::chunk {
    background-color: #89b4fa;
    border-radius: 4px;
}

/* ── MessageBox ──────────────────────────────────── */
QMessageBox {
    background-color: #1e1e2e;
}
QMessageBox QPushButton {
    min-width: 80px;
}
"""
