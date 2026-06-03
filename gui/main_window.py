"""
gui/main_window.py
------------------
Ana uygulama penceresi.
PDF gereksinimlerine gore:
  - Dosya Secici (JSON yukle)
  - JSON Tree View (sol panel)
  - DataGrid (sag panel) + Tablo ComboBox
  - Donustur butonu
  - Sifirla butonu (DROP TABLE)
  - Durum cubugu
"""

import os
from PyQt6.QtWidgets import (  # type: ignore
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QSplitter,
    QStatusBar, QFrame, QProgressBar, QMessageBox
)
from PyQt6.QtCore import Qt    # type: ignore
from PyQt6.QtGui import QFont  # type: ignore

from gui.tree_view  import JsonTreeWidget
from gui.table_view import TableViewWidget
from gui.worker     import ConversionWorker
from gui.styles     import MAIN_STYLE
from core.txt_exporter import TXTExporter


class MainWindow(QMainWindow):
    """Ana uygulama penceresi."""

    def __init__(self):
        super().__init__()
        self._registry = None
        self._db       = None
        self._worker   = None
        self._json_path = None

        self.setWindowTitle("NoSQL → SQL Donusum Sistemi")
        self.setMinimumSize(1200, 750)
        self.resize(1400, 820)
        self.setStyleSheet(MAIN_STYLE)

        self._build_ui()
        self._update_buttons()

    # ── UI Kurulumu ───────────────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Araç çubuğu
        root_layout.addWidget(self._build_toolbar())

        # 2. İçerik alanı (sol ağaç | sağ tablo)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(10, 10, 10, 6)
        content_layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)

        # Sol panel: JSON Tree
        left_panel = self._build_left_panel()
        splitter.addWidget(left_panel)

        # Sağ panel: DataGrid
        right_panel = self._build_right_panel()
        splitter.addWidget(right_panel)

        splitter.setSizes([420, 780])
        content_layout.addWidget(splitter)

        # İlerleme çubuğu
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)   # belirsiz mod
        self.progress_bar.setVisible(False)
        content_layout.addWidget(self.progress_bar)

        root_layout.addWidget(content)

        # 3. Durum çubuğu
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self._set_status("Hazır. JSON dosyası seçiniz.")

    def _build_toolbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("toolbar")
        bar.setFixedHeight(60)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(10)

        # Logo / başlık
        title = QLabel("⚡ NoSQL → SQL")
        title.setStyleSheet(
            "color: #89b4fa; font-size: 16px; font-weight: 800; "
            "letter-spacing: 1px;"
        )
        layout.addWidget(title)

        layout.addSpacing(20)

        # Dosya etiketi
        self.lbl_file = QLabel("Dosya seçilmedi")
        self.lbl_file.setStyleSheet("color: #6c7086; font-size: 12px;")
        self.lbl_file.setMaximumWidth(380)
        layout.addWidget(self.lbl_file)

        layout.addStretch()

        # Butonlar
        self.btn_open = QPushButton("📂  JSON Seç")
        self.btn_open.clicked.connect(self._on_open)

        self.btn_convert = QPushButton("▶  Dönüştür")
        self.btn_convert.setObjectName("btn_convert")
        self.btn_convert.clicked.connect(self._on_convert)

        self.btn_export = QPushButton("📄  TXT Aktar")
        self.btn_export.setObjectName("btn_export")
        self.btn_export.clicked.connect(self._on_export)

        self.btn_reset = QPushButton("🗑  Sıfırla")
        self.btn_reset.setObjectName("btn_reset")
        self.btn_reset.clicked.connect(self._on_reset)

        for btn in [self.btn_open, self.btn_convert, self.btn_export, self.btn_reset]:
            layout.addWidget(btn)

        return bar

    def _build_left_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel_left")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 4, 0)
        layout.setSpacing(4)

        header = QLabel("JSON Yapısı")
        header.setObjectName("lbl_section")
        layout.addWidget(header)

        self.tree = JsonTreeWidget()
        layout.addWidget(self.tree)

        return panel

    def _build_right_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel_right")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 0, 0, 0)
        layout.setSpacing(4)

        header = QLabel("SQL Tabloları")
        header.setObjectName("lbl_section")
        layout.addWidget(header)

        self.table_view = TableViewWidget()
        self.table_view.table_selected.connect(self._on_table_selected)
        layout.addWidget(self.table_view)

        return panel

    # ── Buton İşlemleri ───────────────────────────────────────────────────────

    def _on_open(self):
        """JSON dosyası seçimi."""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "JSON Dosyası Seç",
            "",
            "JSON Dosyaları (*.json);;Tüm Dosyalar (*)"
        )
        if not path:
            return

        self._json_path = path
        filename = os.path.basename(path)
        self.lbl_file.setText(f"📄 {filename}")
        self.lbl_file.setToolTip(path)

        # Ağacı hemen göster
        try:
            from core.json_parser import load_json, get_json_summary
            data = load_json(path)
            summary = get_json_summary(data)
            self.tree.load(data, root_name=filename)
            self._set_status(
                f"{filename} yüklendi | "
                f"Derinlik: {summary['max_depth']} | "
                f"Düğüm: {summary['total_nodes']}"
            )
        except Exception as e:
            self._show_error("JSON Okuma Hatası", str(e))
            self._json_path = None

        self._update_buttons()

    def _on_convert(self):
        """Dönüşüm işlemini başlatır (arka thread)."""
        if not self._json_path:
            return

        # Önceki DB'yi temizle
        if self._db:
            self._db.close()
            self._db = None
        self._registry = None
        self.table_view.clear_all()

        # Progress göster
        self.progress_bar.setVisible(True)
        self._set_status("Dönüşüm başlatıldı...")
        self.btn_convert.setEnabled(False)
        self.btn_reset.setEnabled(False)
        self.btn_open.setEnabled(False)

        # Worker başlat
        self._worker = ConversionWorker(
            file_path=self._json_path,
            apply_3nf=True,
            db_path=":memory:"
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_convert_done)
        self._worker.error.connect(self._on_convert_error)
        self._worker.start()

    def _on_reset(self):
        """Veritabanını ve ekranı temizler (DROP TABLE)."""
        reply = QMessageBox.question(
            self,
            "Sıfırla",
            "Tüm tablolar silinecek. Emin misiniz?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if self._db and self._registry:
            try:
                self._db.drop_all_tables(self._registry)
            except Exception as e:
                self._show_error("Sıfırlama Hatası", str(e))

        # Ekranı temizle
        self.table_view.clear_all()
        self.tree.clear()
        self.lbl_file.setText("Dosya seçilmedi")
        self._json_path = None
        self._registry = None
        if self._db:
            self._db.close()
            self._db = None

        self._set_status("Sıfırlandı. Yeni JSON dosyası seçiniz.")
        self._update_buttons()

    # ── Worker Sinyalleri ─────────────────────────────────────────────────────

    def _on_progress(self, msg: str):
        self._set_status(msg)

    def _on_convert_done(self, result: dict):
        """Dönüşüm başarılı."""
        self.progress_bar.setVisible(False)
        self._registry  = result["registry"]
        self._db        = result["db"]
        total_rows      = result["total_rows"]
        summary         = result["json_summary"]

        # Tabloları yükle
        table_names = self._db.get_table_names()
        self.table_view.load_tables(table_names)

        n_tables = len(table_names)
        self._set_status(
            f"✅ Tamamlandı | {n_tables} tablo | {total_rows} satır | "
            f"JSON derinliği: {summary['max_depth']}"
        )
        self._update_buttons()

    def _on_export(self):
        """Gunceli DB'yi TXT raporu olarak disa aktar."""
        if not self._db:
            QMessageBox.information(self, "TXT Aktar",
                                    "Once bir JSON dosyasi donusturun.")
            return

        default_name = os.path.splitext(
            os.path.basename(self._json_path or "rapor")
        )[0] + ".txt"

        path, _ = QFileDialog.getSaveFileName(
            self, "TXT Raporu Kaydet", default_name,
            "Metin Dosyasi (*.txt);;Tum Dosyalar (*)"
        )
        if not path:
            return

        try:
            exporter = TXTExporter(self._db, self._registry)
            saved = exporter.export(
                path,
                title="NoSQL -> SQL Donusum Raporu",
                json_file=self._json_path or ""
            )
            QMessageBox.information(
                self, "Basarili",
                f"Rapor kaydedildi:\n{saved}"
            )
        except Exception as e:
            self._show_error("TXT Aktar Hatasi", str(e))

    def _on_convert_error(self, msg: str):
        """Donusum hatasi."""
        self.progress_bar.setVisible(False)
        self._show_error("Donusum Hatasi", msg)
        self._set_status(f"Hata: {msg}")
        self._update_buttons()

    # ── Tablo Seçimi ──────────────────────────────────────────────────────────

    def _on_table_selected(self, table_name: str):
        """Kullanıcı combo'dan tablo seçtiğinde DataGrid'i güncelle."""
        if not self._db or not table_name:
            return
        try:
            columns, rows = self._db.fetch_table(table_name)
            self.table_view.show_data(columns, rows)
        except Exception as e:
            self._show_error("Tablo Görüntüleme Hatası", str(e))

    # ── Yardımcılar ───────────────────────────────────────────────────────────

    def _update_buttons(self):
        has_file  = self._json_path is not None
        has_db    = self._db is not None
        running   = self._worker is not None and self._worker.isRunning()

        self.btn_open.setEnabled(not running)
        self.btn_convert.setEnabled(has_file and not running)
        self.btn_export.setEnabled(has_db and not running)
        self.btn_reset.setEnabled(has_db and not running)

    def _set_status(self, msg: str):
        self.status_bar.showMessage(msg)

    def _show_error(self, title: str, msg: str):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Icon.Critical)
        box.setText(msg)
        box.exec()
