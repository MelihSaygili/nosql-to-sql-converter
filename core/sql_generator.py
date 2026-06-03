"""
core/sql_generator.py
----------------------
DDL (CREATE TABLE) ve DML (INSERT INTO) sorgularını dinamik üretir.
Transaction yönetimi ile hata durumunda rollback sağlar.
"""

from typing import List, Dict, Any, Tuple
from core.models import SchemaRegistry, SchemaTable


class SQLGenerator:
    """
    SchemaRegistry'den SQL sorgularını üretir.

    Kullanım:
        gen = SQLGenerator(registry)
        ddl = gen.generate_all_create()
        inserts = gen.generate_all_inserts()
    """

    def __init__(self, registry: SchemaRegistry):
        self.registry = registry

    # ── DDL ───────────────────────────────────────────────────────────────────

    def generate_create_table(self, table: SchemaTable) -> str:
        """Tek tablonun CREATE TABLE sorgusunu üretir."""
        return table.to_create_sql()

    def generate_all_create(self) -> List[str]:
        """
        Tüm tablolar için CREATE TABLE sorgularını topological sıraya göre üretir.
        Parent tablolar child tablolardan önce oluşturulur (FK kısıtı).
        """
        order = self.registry.topological_order()
        sqls = []
        for name in order:
            table = self.registry.get(name)
            if table:
                sqls.append(table.to_create_sql())
        return sqls

    def generate_drop_all(self) -> List[str]:
        """
        Tüm tabloları silen DROP TABLE sorgularını üretir.
        Child tablolar önce silinmeli (FK kısıtı nedeniyle ters sıra).
        """
        order = self.registry.topological_order()
        sqls = []
        for name in reversed(order):  # Ters sıra: child önce
            sqls.append(f"DROP TABLE IF EXISTS {name};")
        return sqls

    # ── DML ───────────────────────────────────────────────────────────────────

    def generate_inserts_for_table(self, table: SchemaTable) -> List[Tuple[str, List]]:
        """
        Tek tablonun INSERT sorgularını (sql, params) tuple listesi olarak döndürür.
        PK (id) ve FK sütunları parametre listesine dahil edilmez
        (id AUTOINCREMENT, FK parent insert'ten sonra doldurulacak).
        """
        results = []
        # id ve parent FK sütunlarını hariç tut
        skip_cols = {"id"}
        # parent FK sütunu da atlanır (insert sırasında doldurulacak)
        if table.parent_fk_col:
            skip_cols.add(table.parent_fk_col)

        for row in table.rows:
            # Sadece tabloda var olan ve skip_cols dışındaki sütunlar
            cols = [
                c.name for c in table.columns
                if c.name not in skip_cols and c.name in row
            ]
            if not cols:
                continue

            values = [row[c] for c in cols]
            placeholders = ", ".join(["?"] * len(cols))
            col_str = ", ".join(cols)
            sql = f"INSERT INTO {table.name} ({col_str}) VALUES ({placeholders});"
            results.append((sql, values))

        return results

    def generate_all_inserts(self) -> List[Tuple[str, List]]:
        """
        Tüm tablolar için INSERT sorgularını topological sırada üretir.
        Parent tabloların insert'leri child'lardan önce gelir.
        NOT: Parent FK değerleri insert sırasında db_manager tarafından doldurulur.
        """
        order = self.registry.topological_order()
        results = []
        for name in order:
            table = self.registry.get(name)
            if table:
                results.extend(self.generate_inserts_for_table(table))
        return results

    def get_schema_summary(self) -> str:
        """Şemanın insan okunabilir özetini döndürür (debug/log için)."""
        lines = ["=== SCHEMA SUMMARY ==="]
        order = self.registry.topological_order()
        for name in order:
            table = self.registry.get(name)
            if not table:
                continue
            lines.append(f"\nTable: {name}")
            if table.parent_table:
                lines.append(f"  Parent: {table.parent_table} (FK: {table.parent_fk_col})")
            for col in table.columns:
                fk_info = f" → {col.fk_table}" if col.is_fk else ""
                pk_info = " [PK]" if col.is_pk else ""
                lines.append(f"  {col.name}: {col.sql_type}{pk_info}{fk_info}")
            lines.append(f"  Rows: {len(table.rows)}")
        return "\n".join(lines)
