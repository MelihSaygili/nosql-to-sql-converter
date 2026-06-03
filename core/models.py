"""
core/models.py
--------------
Proje genelinde kullanılan veri modelleri.
SchemaColumn, SchemaTable ve SchemaRegistry sınıfları.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


@dataclass
class SchemaColumn:
    """Bir tablodaki tek bir sütunu temsil eder."""
    name: str
    sql_type: str               # VARCHAR(255), INTEGER, REAL, TEXT
    nullable: bool = True
    is_pk: bool = False
    is_fk: bool = False
    fk_table: Optional[str] = None   # FK ise hangi tabloya referans

    def to_ddl(self) -> str:
        """Sütunun CREATE TABLE içindeki DDL tanımını döndürür."""
        # SQLite zorunluluğu: AUTOINCREMENT yalnızca tam olarak "INTEGER" tipinde çalışır
        effective_type = "INTEGER" if self.is_pk else self.sql_type
        parts = [self.name, effective_type]
        if self.is_pk:
            parts.append("PRIMARY KEY AUTOINCREMENT")
        if not self.nullable and not self.is_pk:
            parts.append("NOT NULL")
        if self.is_fk and self.fk_table:
            parts.append(f"REFERENCES {self.fk_table}(id)")
        return " ".join(parts)


@dataclass
class SchemaTable:
    """
    Bir SQL tablosunu temsil eder.
    columns: Bu tablodaki sütunların listesi.
    rows: Ham veri satırları (dict listesi). 3NF analizi için saklanır.
    parent_table: Bu tablo bir child ise üst tablonun adı.
    parent_fk_col: FK sütununun bu tablodaki adı.
    insert_order: Topological sort sonucu atanır.
    """
    name: str
    columns: List[SchemaColumn] = field(default_factory=list)
    parent_table: Optional[str] = None
    parent_fk_col: Optional[str] = None
    rows: List[Dict[str, Any]] = field(default_factory=list)
    insert_order: int = 0

    def add_column(self, col: SchemaColumn):
        """Sütun adı çakışmasını kontrol ederek ekler."""
        existing = {c.name for c in self.columns}
        name = col.name
        suffix = 2
        while name in existing:
            name = f"{col.name}_{suffix}"
            suffix += 1
        col.name = name
        self.columns.append(col)

    def get_column_names(self) -> List[str]:
        return [c.name for c in self.columns]

    def to_create_sql(self) -> str:
        """Tablonun tam CREATE TABLE sorgusunu döndürür."""
        col_defs = [f"  {col.to_ddl()}" for col in self.columns]
        return (
            f"CREATE TABLE IF NOT EXISTS {self.name} (\n"
            + ",\n".join(col_defs)
            + "\n);"
        )


class SchemaRegistry:
    """
    Tüm tabloları ve aralarındaki ilişkileri tutan merkezi kayıt.
    Topological sort ile insert sırasını belirler.
    """

    def __init__(self):
        self._tables: Dict[str, SchemaTable] = {}

    def register(self, table: SchemaTable):
        self._tables[table.name] = table

    def get(self, name: str) -> Optional[SchemaTable]:
        return self._tables.get(name)

    def exists(self, name: str) -> bool:
        return name in self._tables

    def all_tables(self) -> List[SchemaTable]:
        return list(self._tables.values())

    def names(self) -> List[str]:
        return list(self._tables.keys())

    def topological_order(self) -> List[str]:
        """
        Parent tabloların child'lardan önce gelmesini sağlar.
        Kahn's algoritması (BFS tabanlı topological sort).
        """
        # in-degree hesapla
        in_degree: Dict[str, int] = {name: 0 for name in self._tables}
        children: Dict[str, List[str]] = {name: [] for name in self._tables}

        for table in self._tables.values():
            if table.parent_table and table.parent_table in self._tables:
                in_degree[table.name] += 1
                children[table.parent_table].append(table.name)

        queue = [name for name, deg in in_degree.items() if deg == 0]
        order = []

        while queue:
            node = queue.pop(0)
            order.append(node)
            for child in children[node]:
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    queue.append(child)

        # Döngü varsa (normalde JSON'da olmaz) geri kalanları ekle
        for name in self._tables:
            if name not in order:
                order.append(name)

        return order

    def clear(self):
        self._tables.clear()
