"""
core/normalizer.py
------------------
3NF Analizi: Geçişli bağımlılıkları tespit eder ve ayrı referans tablolarına böler.

Algoritma (iki geçişli):
  Geçiş 1: SchemaRegistry'deki her tablonun row'larını tarar,
            sütunlar arası fonksiyonel bağımlılık matrisini oluşturur.
  Geçiş 2: Tespit edilen A→B bağımlılıkları için yeni lookup tabloları oluşturur,
            ana tabloda ilgili sütunun yerine FK koyar.

NOT: PDF örneği → Şehir → İlçe → Mahalle hiyerarşisi
"""

from typing import Dict, List, Any, Tuple
from core.models import SchemaColumn, SchemaTable, SchemaRegistry


class Normalizer:
    """
    3NF normalizasyonunu uygular.
    Kullanım:
        normalizer = Normalizer(registry)
        normalizer.apply_3nf()
    """

    def __init__(self, registry: SchemaRegistry):
        self.registry = registry
        # Üretilen lookup tablolarını takip et: (table, col_a, col_b) → lookup_table_name
        self._lookup_map: Dict[Tuple[str, str, str], str] = {}

    def apply_3nf(self):
        """
        Her tablo için 3NF analizini çalıştırır.
        Geçişli bağımlılık bulunursa referans tablosu oluşturur.
        """
        # Snapshot al (iterasyon sırasında registry değişebilir)
        tables_snapshot = list(self.registry.all_tables())

        for table in tables_snapshot:
            if len(table.rows) < 2:
                # Tek satırlı tablolarda bağımlılık analizi anlamsız
                continue
            self._analyze_table(table)

    def _analyze_table(self, table: SchemaTable):
        """
        Tek tablodaki tum VARCHAR sutunlari arasinda fonksiyonel bagimlilik arar.
        Prefix'e bakilmaksizin tum ciftler karsilastirilir; boylece farkli nested
        objelerden gelen sutunlar (ornek: sehir vs adres_ilce) da tespit edilir.
        PK, FK ve boolean/integer sutunlar analiz disi tutulur.
        _is_functional_dependency icindeki istatistiksel kosullar yanlis pozitifi engeller.
        """
        # Sadece VARCHAR sütunlar — boolean/int bağımlılık tespit edilmez
        varchar_cols = [
            c for c in table.columns
            if not c.is_pk and not c.is_fk
            and c.sql_type.upper().startswith("VARCHAR")
        ]

        if len(varchar_cols) < 2:
            return

        # Tum VARCHAR ciftlerini karsilastir (prefix siniri yok)
        col_names = [c.name for c in varchar_cols]
        for col_a in col_names:
            for col_b in col_names:
                if col_a == col_b:
                    continue
                if self._is_functional_dependency(col_a, col_b, table.rows):
                    key = (table.name, col_a, col_b)
                    if key not in self._lookup_map:
                        self._extract_lookup_table(table, col_a, col_b)

    def _is_functional_dependency(self, col_a: str, col_b: str,
                                   rows: List[Dict[str, Any]]) -> bool:
        """
        col_a -> col_b fonksiyonel bagimliligini kontrol eder.
        Ek kosullar:
          1. Her col_a degeri icin col_b hep ayni olmali
          2. col_a'nin en az 2 farkli degeri olmali
          3. col_a degerleri satir sayisindan daha az olmali (tekrar etmeli)
          4. col_b kardinalitesi col_a'dan kucuk olmali (B, A'dan daha az cesit)
             Ornegin ilce -> sehir: ilceler tekil, sehirler tekrarli
        """
        mapping: Dict[Any, Any] = {}

        for row in rows:
            a_val = row.get(col_a)
            b_val = row.get(col_b)
            if a_val is None or b_val is None:
                continue
            if a_val in mapping:
                if mapping[a_val] != b_val:
                    return False  # Farkli b degeri -> bagimlilk yok
            else:
                mapping[a_val] = b_val

        unique_a = len(mapping)
        if unique_a < 2:
            return False  # En az 2 farkli A degeri olmali

        # A degerleri satirlarda tekrar etmeli (her satir benzersiz A = anlamsiz)
        a_values = [row.get(col_a) for row in rows if row.get(col_a) is not None]
        total_a = len(a_values)
        if unique_a == total_a:
            return False  # Hic tekrar yok

        # B'nin kardinalitesi A'dan kucuk olmali
        # (B, A'yi "belirliyor" demek, B'de daha az cesit var demek)
        b_values = [row.get(col_b) for row in rows if row.get(col_b) is not None]
        unique_b = len(set(b_values))
        if unique_b >= unique_a:
            return False  # B, A kadar veya daha fazla cesit -> A->B degil B->A olabilir

        return True

    def _extract_lookup_table(self, table: SchemaTable, col_a: str, col_b: str):
        """
        col_a → col_b bağımlılığı için lookup tablosu oluşturur.
        Ana tabloda col_b sütununu kaldırıp yerine col_b_id FK koyar.

        Örn: 'ilce' → 'sehir' bağımlılığı için:
          - 'ilce_sehir_lookup(id, ilce, sehir)' tablosu oluşturulur
          - Ana tabloda 'sehir' sütunu → 'ilce_sehir_lookup_id' FK ile değiştirilir
        """
        lookup_name = f"lookup_{col_a}_{col_b}"[:60]

        # Lookup tablosu zaten varsa atla
        if self.registry.exists(lookup_name):
            self._lookup_map[(table.name, col_a, col_b)] = lookup_name
            return

        # Benzersiz (col_a, col_b) çiftlerini topla
        pairs: Dict[Any, Any] = {}
        for row in table.rows:
            a_val = row.get(col_a)
            b_val = row.get(col_b)
            if a_val is not None and b_val is not None:
                pairs[a_val] = b_val

        if not pairs:
            return

        # Lookup tablosunu oluştur (parent yok → topological sort'ta önce gelir)
        lookup_table = SchemaTable(name=lookup_name, parent_table=None)

        pk_col = SchemaColumn("id", "INTEGER", nullable=False, is_pk=True)
        a_col = SchemaColumn(col_a, "VARCHAR(255)", nullable=False)
        b_col = SchemaColumn(col_b, "VARCHAR(255)", nullable=False)

        lookup_table.columns = [pk_col, a_col, b_col]

        # Lookup satırları: benzersiz (col_a, col_b) çiftleri
        # id değerleri insert sırasında AUTOINCREMENT tarafından atanacak
        # a_to_id: {a_val -> sıra numarası} — sonradan gerçek id ile güncellenecek
        a_to_id: Dict[Any, int] = {}
        for idx, (a_val, b_val) in enumerate(pairs.items(), start=1):
            lookup_table.rows.append({col_a: a_val, col_b: b_val})
            a_to_id[a_val] = idx  # geçici sıra; db_manager gerçek id'yi yazacak

        self.registry.register(lookup_table)
        self._lookup_map[(table.name, col_a, col_b)] = lookup_name

        # Ana tabloda col_b sütununu kaldır, yerine FK sütunu ekle
        fk_col_name = f"{lookup_name}_id"
        self._replace_column_with_fk(table, col_b, fk_col_name, lookup_name)

        # Ana tablonun satırlarında col_b yerine geçici sıra no'yu yaz
        # (gerçek id db_manager insert sonrası _propagate_fk ile güncellenecek)
        for row in table.rows:
            a_val = row.get(col_a)
            if a_val in a_to_id:
                # Geçici olarak None bırak; db_manager lookup insert'ten sonra dolduracak
                row[fk_col_name] = None
                row.pop(col_b, None)

    def _replace_column_with_fk(self, table: SchemaTable,
                                  old_col_name: str, fk_col_name: str,
                                  fk_table: str):
        """Ana tablodaki bir sütunu FK sütunu ile değiştirir."""
        # Eski sütunu bul ve kaldır
        table.columns = [c for c in table.columns if c.name != old_col_name]

        # FK sütununu ekle (eğer yoksa)
        existing = {c.name for c in table.columns}
        if fk_col_name not in existing:
            fk_col = SchemaColumn(
                name=fk_col_name,
                sql_type="INTEGER",
                nullable=True,
                is_fk=True,
                fk_table=fk_table,
            )
            table.columns.append(fk_col)
