"""
core/db_manager.py
-------------------
SQLite bağlantı yönetimi, tablo oluşturma ve veri aktarımı.
Transaction ile hata durumunda rollback sağlar.
Parent-child insert sırası (topological) bu modülde uygulanır.
FK değerleri insert sonrası dönen lastrowid ile doldurulur.
"""

import sqlite3
from typing import List, Dict, Any, Optional, Callable
from core.models import SchemaRegistry, SchemaTable
from core.sql_generator import SQLGenerator


class DBManager:
    """
    SQLite veritabani islemlerini yonetir.

    Ornek kullanim:
      db = DBManager('veritabani.db')
      db.create_tables(registry)
      db.insert_all(registry)
      db.close()
    """

    def __init__(self, db_path: str = ":memory:"):
        """Baglanti kur. Dosya yolu ya da bellekte ':memory:' kullan."""
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self._connect()

    def _connect(self):
        # check_same_thread=False: Worker thread'inde olusturulan baglanti
        # ana thread'den okunabilsin (yazma islemleri transaction ile korunuyor)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        # FK kisitlarini etkinlestir
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.conn.commit()

    @property
    def _db(self) -> sqlite3.Connection:
        """Aktif bağlantıyı döndürür; kapalıysa RuntimeError fırlatır."""
        if self.conn is None:
            raise RuntimeError(
                "Veritabanı bağlantısı yok. "
                "DBManager kapatılmış veya hiç açılmamış olabilir. "
                "Önce _connect() / reset() çağırın."
            )
        return self.conn

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def reset(self):
        """Bağlantıyı sıfırlar (yeni dönüşüm için)."""
        self.close()
        try:
            self._connect()
        except Exception as e:
            raise RuntimeError(f"Veritabanı yeniden bağlantı hatası: {e}") from e

    # ── DDL ───────────────────────────────────────────────────────────────────

    def create_tables(self, registry: SchemaRegistry,
                      progress_cb: Optional[Callable] = None) -> List[str]:
        """
        Tüm CREATE TABLE sorgularını çalıştırır.
        progress_cb: opsiyonel ilerleme callback(mesaj: str)
        Döndürür: Çalıştırılan SQL listesi
        """
        gen = SQLGenerator(registry)
        sqls = gen.generate_all_create()

        try:
            self._db.execute("BEGIN")
            for sql in sqls:
                self._db.execute(sql)
                if progress_cb:
                    progress_cb(f"Tablo oluşturuldu: {sql[:60]}...")
            self._db.execute("COMMIT")
        except Exception as e:
            self._db.execute("ROLLBACK")
            raise RuntimeError(f"Tablo oluşturma hatası: {e}") from e

        return sqls

    def drop_all_tables(self, registry: SchemaRegistry):
        """
        Tum tablolari siler (Sifirla butonu icin).
        PRAGMA foreign_keys=OFF ile FK kisitini devre disi birakar,
        boylece herhangi bir sirada DROP yapilabilir.
        """
        try:
            # FK kisitini gecici olarak kapat
            self._db.execute("PRAGMA foreign_keys = OFF;")
            self._db.execute("BEGIN")

            # Tum user tablolarini sil (sqlite_master'dan al)
            cursor = self._db.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name != 'sqlite_sequence';"
            )
            table_names = [row[0] for row in cursor.fetchall()]
            for tname in table_names:
                self._db.execute(f"DROP TABLE IF EXISTS {tname};")

            self._db.execute("COMMIT")
        except Exception as e:
            try:
                self._db.execute("ROLLBACK")
            except Exception:
                pass
            raise RuntimeError(f"Tablo silme hatasi: {e}") from e
        finally:
            # FK'yi her durumda geri ac
            try:
                self._db.execute("PRAGMA foreign_keys = ON;")
            except Exception:
                pass

    # ── DML ───────────────────────────────────────────────────────────────────

    def insert_all(self, registry: SchemaRegistry,
                   progress_cb: Optional[Callable] = None) -> int:
        """
        Tum tablolari iki geciste insert eder:
          Gecis 1: Lookup tablolari (lookup_* ile baslayan) once insert edilir.
                   Her lookup insert sonrasi _backfill_lookup_fks ile memory row'lar guncellenir.
          Gecis 2: Ana ve child tablolar insert edilir.
                   Bu noktada FK degerleri zaten memory'de hazirdir.

        Dondurur: Toplam eklenen satir sayisi
        """
        order = registry.topological_order()

        # Gecis 1: lookup tablolari
        lookup_names = [n for n in order if n.startswith("lookup_")]
        # Gecis 2: diger tablolar (topological siraya gore)
        other_names  = [n for n in order if not n.startswith("lookup_")]

        total_rows = 0

        try:
            self._db.execute("BEGIN")

            # --- Gecis 1: Lookup tablolari ---
            for table_name in lookup_names:
                table = registry.get(table_name)
                if not table or not table.rows:
                    continue
                inserted = self._insert_table(table, registry)
                total_rows += inserted
                # Backfill: memory'deki ana/child row'lara lookup ID yaz
                self._backfill_lookup_fks(table, registry)
                if progress_cb:
                    progress_cb(f"[Lookup] {table_name}: {inserted} satir eklendi")

            # --- Gecis 2: Ana ve child tablolar ---
            for table_name in other_names:
                table = registry.get(table_name)
                if not table or not table.rows:
                    continue
                inserted = self._insert_table(table, registry)
                total_rows += inserted
                if progress_cb:
                    progress_cb(f"{table_name}: {inserted} satir eklendi")

            self._db.execute("COMMIT")

        except Exception as e:
            self._db.execute("ROLLBACK")
            raise RuntimeError(f"Veri aktarim hatasi: {e}") from e

        return total_rows


    def _insert_table(self, table: SchemaTable, registry: SchemaRegistry) -> int:
        """
        Tek tablonun tüm satırlarını insert eder.
        Parent FK değerini row'dan alır (önceden doldurulmuş olmalı).
        Döndürür: Eklenen satır sayısı
        """
        # id ve (henüz bilinmeyen) parent FK hariç sütunlar
        skip_pks = {"id"}
        count = 0

        for row in table.rows:
            # Tablodaki tüm sütunları al (id hariç)
            cols = [
                c.name for c in table.columns
                if c.name not in skip_pks and c.name in row
            ]
            if not cols:
                continue

            values = [row[c] for c in cols]
            placeholders = ", ".join(["?"] * len(cols))
            col_str = ", ".join(cols)
            sql = f"INSERT INTO {table.name} ({col_str}) VALUES ({placeholders});"

            cursor = self._db.execute(sql, values)
            inserted_id = cursor.lastrowid
            if inserted_id is None:
                continue
            count += 1

            # Bu satırın id'sini row'a geri yaz (child tablolar FK olarak kullanacak)
            row["id"] = inserted_id

            # Child tabloların parent FK'larını güncelle
            self._propagate_fk(table, inserted_id, row, registry)

        return count

    def _backfill_lookup_fks(self, lookup_table: SchemaTable, registry: SchemaRegistry):
        """
        Lookup tablosu insert edildikten sonra,
        bu lookup'a FK ile bagli olan tablolardaki None FK degerlerini gercek id ile doldurur.

        lookup_table.rows[i]["id"] = lastrowid tarafindan doldurulmus olmali.
        """
        if not lookup_table.name.startswith("lookup_"):
            return

        # Lookup tablonun hangi sutunu a_val (belirleyici)?
        # Tablo sutunlari: [id, col_a, col_b] -> col_a index 1
        non_pk_cols = [c.name for c in lookup_table.columns if not c.is_pk]
        if not non_pk_cols:
            return
        a_col_name = non_pk_cols[0]  # col_a (belirleyici sutun)

        # {a_val -> gercek_id} map'ini olustur
        a_to_real_id: Dict[Any, int] = {}
        for row in lookup_table.rows:
            real_id = row.get("id")
            a_val   = row.get(a_col_name)
            if real_id is not None and a_val is not None:
                a_to_real_id[a_val] = real_id

        # Bu lookup'u FK olarak kullanan tum tablolari bul
        fk_col_name = f"{lookup_table.name}_id"
        for table in registry.all_tables():
            has_fk = any(c.name == fk_col_name for c in table.columns)
            if not has_fk:
                continue
            for row in table.rows:
                if row.get(fk_col_name) is None:
                    # Hangi a_val ile eslesmeli?
                    a_val = row.get(a_col_name)
                    if a_val in a_to_real_id:
                        row[fk_col_name] = a_to_real_id[a_val]

    def _propagate_fk(self, parent_table: SchemaTable, parent_id: int,
                      parent_row: Dict[str, Any], registry: SchemaRegistry):
        """
        Parent insert'ten donen id'yi, SADECE bu parent'a ait child satirlarina FK olarak yazar.
        Eslesme: child_row[fk_col] == '__TEMP_{parent_temp_id}__' marker'i aranir.
        Boylece farkli parent'larin child row'lari birbirine karismiyor.
        """
        parent_temp_id = parent_row.get("__temp_id__")
        if parent_temp_id is None:
            # Eski stil (marker yok) → None olanlari guncelle (geri uyumluluk)
            for table in registry.all_tables():
                if table.parent_table != parent_table.name:
                    continue
                fk_col = table.parent_fk_col
                if not fk_col:
                    continue
                for child_row in table.rows:
                    if child_row.get(fk_col) is None:
                        child_row[fk_col] = parent_id
            return

        expected_marker = f"__TEMP_{parent_temp_id}__"
        for table in registry.all_tables():
            if table.parent_table != parent_table.name:
                continue
            fk_col = table.parent_fk_col
            if not fk_col:
                continue
            for child_row in table.rows:
                if child_row.get(fk_col) == expected_marker:
                    child_row[fk_col] = parent_id

    # ── Sorgu ─────────────────────────────────────────────────────────────────

    def fetch_table(self, table_name: str) -> tuple:
        """
        Tablonun tüm içeriğini döndürür.
        Returns: (column_names: list, rows: list of tuples)
        """
        try:
            cursor = self._db.execute(f"SELECT * FROM {table_name};")
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            return columns, [tuple(r) for r in rows]
        except Exception as e:
            raise RuntimeError(f"Tablo okunamadı ({table_name}): {e}") from e

    def get_table_names(self) -> List[str]:
        """
        Tablo isimlerini dondurur.
        Siralama: once ana/child tablolar (alfabetik), sonra lookup tablolar.
        Boylece ComboBox'ta ana tablo varsayilan olarak secilir.
        """
        cursor = self._db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name != 'sqlite_sequence' ORDER BY name;"
        )
        all_names = [row[0] for row in cursor.fetchall()]
        # lookup_ ile baslayanlar sona
        main_tables   = sorted([n for n in all_names if not n.startswith("lookup_")])
        lookup_tables = sorted([n for n in all_names if n.startswith("lookup_")])
        return main_tables + lookup_tables

    def get_row_count(self, table_name: str) -> int:
        """Tablodaki satır sayısını döndürür."""
        try:
            cursor = self._db.execute(f"SELECT COUNT(*) FROM {table_name};")
            return cursor.fetchone()[0]
        except Exception:
            return 0
