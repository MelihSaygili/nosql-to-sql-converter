"""
core/schema_builder.py
-----------------------
JSON hiyerarşisini özyinelemeli olarak tarar.
Flattening + Child Table oluşturma + SchemaRegistry doldurma.

Kurallar:
  - dict  → aynı tabloda flatten (prefix_key formatı)
  - list  → yeni child table aç (1:N ilişkisi)
  - skaler → sütun ekle
  - Hardcoding YOK: anahtar ismine değil yapıya bakılır.
"""

from typing import Any, Dict, List, Optional
from core.models import SchemaColumn, SchemaTable, SchemaRegistry
from core.json_parser import detect_sql_type, detect_sql_type_from_mixed_list, python_to_sql_value


# ─── Schema Builder ───────────────────────────────────────────────────────────

class SchemaBuilder:
    """
    JSON verisini alıp SchemaRegistry'yi dolduran motor.

    Kullanım:
        builder = SchemaBuilder()
        registry = builder.build(data, root_table_name="root")
    """

    def __init__(self):
        self.registry = SchemaRegistry()
        # Her tablo icin ham satirlari ayri tut (3NF analizi icin)
        self._pending_rows: Dict[str, List[Dict[str, Any]]] = {}
        # Her parent row'a benzersiz gecici ID ata (FK propagation icin)
        self._build_counter: int = 0

    def build(self, data: Any, root_table_name: str = "root") -> SchemaRegistry:
        """
        Ana giriş noktası.
        data: JSON parse edilmiş Python nesnesi (dict veya list)
        root_table_name: Ana tablonun adı
        """
        self.registry.clear()
        self._pending_rows.clear()

        if isinstance(data, dict):
            self._ensure_table(root_table_name, parent=None, parent_fk=None)
            row = {}
            self._process_object(data, root_table_name, row, prefix="")
            self._add_row(root_table_name, row)

        elif isinstance(data, list):
            # Kök düzeyde liste → her eleman root tablosuna bir satır
            self._ensure_table(root_table_name, parent=None, parent_fk=None)
            for item in data:
                if isinstance(item, dict):
                    row: Dict[str, Any] = {}
                    # Her kök satırına benzersiz temp_id ata (child FK eşleştirmesi için)
                    self._build_counter += 1
                    row["__temp_id__"] = self._build_counter
                    self._process_object(item, root_table_name, row, prefix="")
                    self._add_row(root_table_name, row)
                else:
                    # Skaler liste elemanı
                    sql_t = detect_sql_type(item)
                    self._add_scalar_column(root_table_name, "value", sql_t or "TEXT", item is None)
                    self._add_row(root_table_name, {"value": python_to_sql_value(item)})

        # Toplanan satirlari tablolara aktar
        for tname, rows in self._pending_rows.items():
            table = self.registry.get(tname)
            if table:
                table.rows.extend(rows)

        return self.registry

    # ── İç Yardımcılar ────────────────────────────────────────────────────────

    def _ensure_table(self, name: str, parent: Optional[str], parent_fk: Optional[str]):
        """Tablo yoksa oluştur ve PK + FK sütunlarını ekle."""
        if self.registry.exists(name):
            return

        table = SchemaTable(
            name=name,
            parent_table=parent,
            parent_fk_col=parent_fk,
        )

        # PK her tabloya otomatik eklenir
        pk_col = SchemaColumn(
            name="id",
            sql_type="INTEGER",
            nullable=False,
            is_pk=True,
        )
        table.columns.append(pk_col)

        # FK: parent varsa (nullable=True: deger parent insert'ten sonra yazilir)
        if parent and parent_fk:
            fk_col = SchemaColumn(
                name=parent_fk,
                sql_type="INTEGER",
                nullable=True,
                is_fk=True,
                fk_table=parent,
            )
            table.columns.append(fk_col)

        self.registry.register(table)
        self._pending_rows[name] = []

    def _add_scalar_column(self, table_name: str, col_name: str,
                           sql_type: str, nullable: bool = True):
        """
        Tabloya yeni skaler sutun ekle (yoksa).
        Sutun zaten varsa:
          - nullable=True geldiyse nullable'ini guncelle
          - sql_type farkliysa daha kapsamli tipe yukselT (schema merging)
        """
        table = self.registry.get(table_name)
        if not table:
            return
        existing = {c.name: c for c in table.columns}
        if col_name not in existing:
            col = SchemaColumn(
                name=col_name,
                sql_type=sql_type,
                nullable=nullable,
            )
            table.add_column(col)
        else:
            if nullable:
                existing[col_name].nullable = True
            # Schema merging: çakışan tipler varsa en geniş tipe yükselt
            current = existing[col_name].sql_type
            if current != sql_type:
                existing[col_name].sql_type = _merge_sql_types(current, sql_type)

    def _add_row(self, table_name: str, row: Dict[str, Any]):
        """Tabloya ham satır ekle (3NF analizi + insert için)."""
        if table_name not in self._pending_rows:
            self._pending_rows[table_name] = []
        self._pending_rows[table_name].append(row)

    def _process_object(self, obj: dict, table_name: str,
                        current_row: Dict[str, Any], prefix: str):
        """
        dict objesini işler:
          - skaler → sütun + değer
          - dict   → özyinelemeli flatten (prefix birleştir)
          - list   → child table aç
        """
        for key, value in obj.items():
            # Sütun adını oluştur: prefix varsa prefix_key, yoksa key
            col_name = f"{prefix}_{key}" if prefix else key
            # Sütun ismi SQL uyumlu yap (boşluk, özel karakter → alt çizgi)
            col_name = _sanitize_name(col_name)

            if isinstance(value, dict):
                if len(value) == 0:
                    # Boş obje → atla (policy: sütun eklenmez)
                    continue
                # Recursive flatten: prefix uzatılır
                self._process_object(value, table_name, current_row, prefix=col_name)

            elif isinstance(value, list):
                if len(value) == 0:
                    # Boş liste → child tablo oluşturulur ama satır eklenmez
                    child_name = _child_table_name(table_name, col_name)
                    fk_col = f"{table_name}_id"
                    self._ensure_table(child_name, parent=table_name, parent_fk=fk_col)
                    continue

                # Parent satırının benzersiz __temp_id__'si olduğundan emin ol
                # Böylece _propagate_fk hangi child'ın hangi parent'a ait olduğunu bilir
                if "__temp_id__" not in current_row:
                    self._build_counter += 1
                    current_row["__temp_id__"] = self._build_counter

                child_name = _child_table_name(table_name, col_name)
                fk_col = f"{table_name}_id"
                self._ensure_table(child_name, parent=table_name, parent_fk=fk_col)
                self._process_list(value, child_name, fk_placeholder=fk_col,
                                   parent_temp_id=current_row["__temp_id__"])

            else:
                # Skaler deger - nullable her zaman True
                # (farkli satirlarda null gelebilir, guvenli taraf nullable)
                nullable = value is None
                sql_t = detect_sql_type(value) or "TEXT"
                self._add_scalar_column(table_name, col_name, sql_t, nullable=True)
                current_row[col_name] = python_to_sql_value(value)

    def _process_list(self, lst: list, table_name: str,
                      fk_placeholder: str, parent_temp_id: int = -1):
        """
        list elemanlarini isler.
        parent_temp_id: Parent row'un gecici ID'si (FK eslestirme icin).
        Her child row'a FK olarak '__TEMP_{parent_temp_id}__' marker yazilir.
        Bu marker, insert sirasinda gercek parent ID ile degistirilir.
        """
        fk_marker = f"__TEMP_{parent_temp_id}__" if parent_temp_id >= 0 else None

        has_dicts   = any(isinstance(i, dict)  for i in lst)
        has_lists   = any(isinstance(i, list)  for i in lst)

        if has_dicts:
            # dict elemanlar → her biri child table'da ayri satir
            for item in lst:
                if isinstance(item, dict):
                    row = {}
                    if fk_marker and fk_placeholder:
                        row[fk_placeholder] = fk_marker  # Gercek ID insert sirasinda yazilir
                    self._process_object(item, table_name, row, prefix="")
                    self._add_row(table_name, row)
                elif isinstance(item, list):
                    nested_name = _child_table_name(table_name, "items")
                    nested_fk   = f"{table_name}_id"
                    self._ensure_table(nested_name, parent=table_name, parent_fk=nested_fk)
                    self._process_list(item, nested_name,
                                       fk_placeholder=nested_fk,
                                       parent_temp_id=parent_temp_id)
                else:
                    sql_t = detect_sql_type(item) or "TEXT"
                    self._add_scalar_column(table_name, "value", sql_t, item is None)
                    r = {"value": python_to_sql_value(item)}
                    if fk_marker and fk_placeholder:
                        r[fk_placeholder] = fk_marker
                    self._add_row(table_name, r)

        elif has_lists:
            for item in lst:
                if isinstance(item, list):
                    nested_name = _child_table_name(table_name, "nested")
                    nested_fk   = f"{table_name}_id"
                    self._ensure_table(nested_name, parent=table_name, parent_fk=nested_fk)
                    self._process_list(item, nested_name,
                                       fk_placeholder=nested_fk,
                                       parent_temp_id=parent_temp_id)

        else:
            # Saf skaler liste: ["a","b","c"] veya [1,2,3]
            sql_t = detect_sql_type_from_mixed_list(lst)
            self._add_scalar_column(table_name, "value", sql_t)
            for item in lst:
                r = {"value": python_to_sql_value(item)}
                if fk_marker and fk_placeholder:
                    r[fk_placeholder] = fk_marker
                self._add_row(table_name, r)


# ── Yardımcı Fonksiyonlar ─────────────────────────────────────────────────────

def _merge_sql_types(type_a: str, type_b: str) -> str:
    """
    İki SQL tipini birleştirir; en kapsamlı (genel) tipi döndürür.
    Hiyerarşi: INTEGER < REAL < TEXT < VARCHAR(255)
    Farklı kategoriler → VARCHAR(255) (her şeyi tutabilir).
    """
    if type_a == type_b:
        return type_a
    a, b = type_a.upper(), type_b.upper()
    # İkisinden biri string türündeyse VARCHAR'a yükselt
    str_types = {"VARCHAR(255)", "TEXT"}
    if type_a in str_types or type_b in str_types:
        return "VARCHAR(255)"
    # INTEGER + REAL → REAL
    if {a, b} == {"INTEGER", "REAL"}:
        return "REAL"
    # Diğer tüm uyumsuz çiftler → VARCHAR (güvenli fallback)
    return "VARCHAR(255)"


def _sanitize_name(name: str) -> str:
    """
    Sutun / tablo isimlerini SQL uyumlu hale getirir.
    SQL reserved keyword'leri col_ prefix ile kacir.
    """
    import re
    name = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    if name and name[0].isdigit():
        name = "_" + name
    name = name.lower()
    RESERVED = {
        "not", "order", "group", "select", "table", "index", "key",
        "primary", "foreign", "check", "unique", "default", "null",
        "where", "from", "join", "inner", "outer", "left", "right",
        "create", "drop", "alter", "insert", "update", "delete",
        "values", "into", "set", "on", "as", "and", "or", "in",
        "is", "by", "asc", "desc", "limit", "offset", "having",
        "union", "all", "distinct", "case", "when", "then", "else",
        "end", "exists", "between", "like", "references", "constraint",
        "column", "row", "view", "trigger", "database", "schema",
    }
    if name in RESERVED:
        name = "col_" + name
    return name


def _child_table_name(parent: str, key: str) -> str:
    """Child tablo adını oluşturur: parent_key (maks 60 karakter)."""
    name = f"{parent}_{key}"
    return _sanitize_name(name)[:60]
