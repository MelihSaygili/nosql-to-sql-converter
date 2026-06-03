"""
core/txt_exporter.py
---------------------
Donusum sonucunu TXT raporu olarak disa aktirir.
Harici kutuphane gerektirmez.
"""

import datetime
import os
from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from core.db_manager import DBManager
    from core.models import SchemaRegistry


class TXTExporter:
    """
    Veritabani tablolarini duzgun bicimlenmis TXT dosyasina yazar.
    Her tablo ayri bir bolum olarak raporlanir.
    """

    def __init__(self, db_manager: "DBManager", registry: Optional["SchemaRegistry"] = None):
        self.db = db_manager
        self.registry = registry

    def export(self, output_path: str,
               title: str = "NoSQL -> SQL Donusum Raporu",
               json_file: str = "") -> str:
        """
        TXT dosyasini olusturur ve yolunu dondurur.
        """
        if not output_path.lower().endswith(".txt"):
            output_path += ".txt"

        lines: List[str] = []

        # ── Baslik ──────────────────────────────────────────────────────────
        sep = "=" * 72
        lines.append(sep)
        lines.append(f"  {title}")
        lines.append(f"  Tarih   : {datetime.datetime.now():%d.%m.%Y %H:%M:%S}")
        if json_file:
            lines.append(f"  Kaynak  : {os.path.basename(json_file)}")
        lines.append(sep)
        lines.append("")

        table_names = self.db.get_table_names()
        lines.append(f"  Toplam tablo: {len(table_names)}")
        lines.append("")

        # ── Ozet tablosu ────────────────────────────────────────────────────
        lines.append("OZET")
        lines.append("-" * 50)
        for tname in table_names:
            cols, rows = self.db.fetch_table(tname)
            ttype = "Lookup (3NF)" if tname.startswith("lookup_") else "Ana/Child"
            lines.append(f"  {tname:<45} {len(rows):>4} satir | {len(cols):>2} sutun | {ttype}")
        lines.append("")

        # ── Her tablo icin detay ─────────────────────────────────────────────
        for tname in table_names:
            cols, rows = self.db.fetch_table(tname)
            lines.append("=" * 72)
            lines.append(f"TABLO: {tname}")
            lines.append(f"       {len(rows)} satir | {len(cols)} sutun")
            lines.append("-" * 72)

            if not rows:
                lines.append("  (Veri yok)")
                lines.append("")
                continue

            # Sutun genisliklerini hesapla
            col_widths = []
            for i, col in enumerate(cols):
                max_w = len(str(col))
                for row in rows[:100]:
                    val = row[i]
                    max_w = max(max_w, len("NULL" if val is None else str(val)[:60]))
                col_widths.append(min(max_w, 60))

            # Header satiri
            header = "  " + " | ".join(
                str(c).ljust(col_widths[i]) for i, c in enumerate(cols)
            )
            lines.append(header)
            lines.append("  " + "-+-".join("-" * w for w in col_widths))

            # Veri satirlari
            MAX_ROWS = 200
            for row in rows[:MAX_ROWS]:
                parts = []
                for i, val in enumerate(row):
                    cell = "NULL" if val is None else str(val)[:60]
                    parts.append(cell.ljust(col_widths[i]))
                lines.append("  " + " | ".join(parts))

            if len(rows) > MAX_ROWS:
                lines.append(f"  ... (+{len(rows) - MAX_ROWS} satir daha gosterilmedi)")

            lines.append("")

        lines.append("=" * 72)
        lines.append("  Rapor sonu.")
        lines.append("=" * 72)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        return output_path
