"""
gui/table_view.py
-----------------
Donusum sonrasi SQL tablolarini DataGrid seklinde gosteren widget.
Tablo secimi icin ComboBox + icerik gosterimi icin QTableWidget.
"""

from PyQt6.QtWidgets import (  # type: ignore
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox,
    QTableWidget, QTableWidgetItem, QLabel, QHeaderView
)
from PyQt6.QtCore import Qt, pyqtSignal  # type: ignore
from PyQt6.QtGui import QColor           # type: ignore


class TableViewWidget(QWidget):
    """
    Uretilen SQL tablolarini gosteren panel.

    Sinyal:
        table_selected(str): kullanici combobox'tan tablo sectiginde yayinlanir.
    """

    table_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # ── Tablo seçici satiri ──
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        lbl = QLabel("Tablo:")
        lbl.setObjectName("lbl_section")
        lbl.setFixedWidth(50)

        self.combo = QComboBox()
        self.combo.setPlaceholderText("-- Tablo seciniz --")
        self.combo.currentTextChanged.connect(self._on_table_changed)
        self.combo.setMinimumWidth(200)

        self.lbl_info = QLabel("")
        self.lbl_info.setStyleSheet("color: #6c7086; font-size: 12px;")

        top_bar.addWidget(lbl)
        top_bar.addWidget(self.combo)
        top_bar.addWidget(self.lbl_info)
        top_bar.addStretch()

        layout.addLayout(top_bar)

        # ── DataGrid ──
        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSortingEnabled(True)
        h_header = self.table.horizontalHeader()
        assert h_header is not None
        h_header.setStretchLastSection(True)
        v_header = self.table.verticalHeader()
        assert v_header is not None
        v_header.setDefaultSectionSize(28)
        v_header.setVisible(False)

        layout.addWidget(self.table)

    # ── Veri ──────────────────────────────────────────────────────────────────

    def load_tables(self, table_names: list):
        """
        Tablo isimlerini ComboBox'a yukler.
        Onceki icerigi temizler.
        setCurrentIndex sinyal bloku icinde yapilir; boylece
        currentTextChanged tetiklenmez, tek bir explicit emit kalir.
        """
        self.combo.blockSignals(True)
        self.combo.clear()
        for name in table_names:
            self.combo.addItem(name)
        if table_names:
            self.combo.setCurrentIndex(0)   # sinyal bloklu → currentTextChanged tetiklenmez
        self.combo.blockSignals(False)

        if table_names:
            self.table_selected.emit(table_names[0])   # tam olarak 1 kez emit

    def show_data(self, columns: list, rows: list):
        """
        Secili tablonun sutun ve satirlarini DataGrid'e yukler.
        columns: ['id', 'name', ...] listesi
        rows: [(1, 'Ali', ...), ...] listesi
        """
        self.table.setRowCount(0)
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)

        # Renk skalasi: PK ve FK sutunlari vurgula
        pk_color    = QColor("#89b4fa")   # mavi - PK
        fk_color    = QColor("#a6e3a1")   # yesil - FK
        null_color  = QColor("#6c7086")   # gri - NULL

        for r_idx, row in enumerate(rows):
            self.table.insertRow(r_idx)
            for c_idx, value in enumerate(row):
                text = "" if value is None else str(value)
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

                # PK sutunu (genellikle index 0 = id)
                if c_idx == 0:
                    item.setForeground(pk_color)
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                # FK sutunu (_id ile bitenler)
                elif columns[c_idx].endswith("_id"):
                    item.setForeground(fk_color)
                # NULL deger
                elif value is None:
                    item.setText("NULL")
                    item.setForeground(null_color)

                self.table.setItem(r_idx, c_idx, item)

        self.table.resizeColumnsToContents()
        # Son sutunu esnet
        header = self.table.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(
            len(columns) - 1, QHeaderView.ResizeMode.Stretch
        )

        self.lbl_info.setText(f"{len(rows)} satir | {len(columns)} sutun")

    def clear_all(self):
        """Combo ve tabloyu temizler."""
        self.combo.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self.lbl_info.setText("")

    # ── Sinyaller ─────────────────────────────────────────────────────────────

    def _on_table_changed(self, table_name: str):
        if table_name:
            self.table_selected.emit(table_name)
