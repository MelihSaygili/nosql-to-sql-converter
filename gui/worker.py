"""
gui/worker.py
-------------
Donusum islemini arka planda (QThread) calistiran Worker sinifi.
Buyuk JSON dosyalarinda GUI donmasini engeller.
"""

import os
import re
from PyQt6.QtCore import QThread, pyqtSignal  # type: ignore
from core.json_parser import load_json, get_json_summary
from core.schema_builder import SchemaBuilder
from core.normalizer import Normalizer
from core.sql_generator import SQLGenerator
from core.db_manager import DBManager


class ConversionWorker(QThread):
    """
    JSON -> SQL donusumunu arka thread'de calistirir.

    Sinyaller:
        progress(str)   : ilerleme mesajlari
        finished(dict)  : basarili sonuc {registry, db, summary, total_rows, json_data}
        error(str)      : hata mesaji
    """

    progress = pyqtSignal(str)
    finished = pyqtSignal(dict)
    error    = pyqtSignal(str)

    def __init__(self, file_path: str, apply_3nf: bool = True,
                 db_path: str = ":memory:"):
        super().__init__()
        self.file_path  = file_path
        self.apply_3nf  = apply_3nf
        self.db_path    = db_path

    def run(self):
        """Thread giris noktasi. Exception'lari yakalar."""
        try:
            # 1. JSON Okuma
            self.progress.emit("JSON dosyasi okunuyor...")
            data = load_json(self.file_path)
            summary = get_json_summary(data)
            self.progress.emit(
                f"JSON okundu: {summary['root_type']}, "
                f"maks derinlik={summary['max_depth']}"
            )

            # Tablo adi: dosya adından türet (uzantısız, SQL-uyumlu)
            base = os.path.splitext(os.path.basename(self.file_path))[0]
            root_table = re.sub(r"[^a-zA-Z0-9]", "_", base).lower().strip("_")[:40]
            if not root_table or root_table[0].isdigit():
                root_table = "tbl_" + root_table

            # 2. Schema olusturma (flatten + child tablolar)
            self.progress.emit("Veri yapisi analiz ediliyor...")
            builder = SchemaBuilder()
            registry = builder.build(data, root_table_name=root_table)
            self.progress.emit(
                f"Schema olusturuldu: {len(registry.names())} tablo tespit edildi"
            )

            # 3. 3NF normalizasyonu
            if self.apply_3nf:
                self.progress.emit("3NF normalizasyonu uygulanıyor...")
                norm = Normalizer(registry)
                norm.apply_3nf()
                self.progress.emit(
                    f"3NF tamamlandi: {len(registry.names())} tablo (lookup tablolar dahil)"
                )

            # 4. SQL uretimi
            self.progress.emit("SQL sorgulari uretiliyor...")
            gen = SQLGenerator(registry)
            schema_summary = gen.get_schema_summary()

            # 5. Veritabani olusturma
            self.progress.emit("Veritabani tablolari olusturuluyor...")
            db = DBManager(self.db_path)
            db.create_tables(registry, progress_cb=lambda m: self.progress.emit(m))

            # 6. Veri aktarimi
            self.progress.emit("Veriler aktariliyor...")
            total = db.insert_all(
                registry,
                progress_cb=lambda m: self.progress.emit(m)
            )

            self.progress.emit(f"Tamamlandi! Toplam {total} satir eklendi.")

            self.finished.emit({
                "registry":       registry,
                "db":             db,
                "schema_summary": schema_summary,
                "total_rows":     total,
                "json_data":      data,
                "json_summary":   summary,
            })

        except Exception as e:
            self.error.emit(str(e))
