# -*- coding: utf-8 -*-
"""
tests/test_core.py
------------------
Motor birim testleri: T1-T6 senaryoları.
GUI olmadan çalıştırılabilir. Her test sonucu konsola yazdırılır.

Çalıştır: python tests/test_core.py
"""

import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.json_parser import load_json, detect_sql_type, get_json_summary
from core.schema_builder import SchemaBuilder
from core.normalizer import Normalizer
from core.sql_generator import SQLGenerator
from core.db_manager import DBManager


SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "json_samples")

PASS = "[PASS]"
FAIL = "[FAIL]"


def run_pipeline(file_path: str, root_name: str = "root",
                 apply_3nf: bool = False) -> tuple:
    """
    Tam pipeline: JSON oku → Schema → 3NF → SQL → SQLite insert.
    Döndürür: (registry, db, summary_str)
    """
    data = load_json(file_path)

    builder = SchemaBuilder()
    registry = builder.build(data, root_table_name=root_name)

    if apply_3nf:
        norm = Normalizer(registry)
        norm.apply_3nf()

    gen = SQLGenerator(registry)
    summary = gen.get_schema_summary()

    db = DBManager(":memory:")
    db.create_tables(registry)
    total = db.insert_all(registry)

    return registry, db, summary, total


def print_result(test_name: str, passed: bool, detail: str = ""):
    status = PASS if passed else FAIL
    print(f"  {status}  {test_name}")
    if detail:
        print(f"         {detail}")


def test_type_detection():
    print("\n[TIP TESPİTİ]")
    cases = [
        (None,  "TEXT",        "None → TEXT"),
        (True,  "INTEGER",     "bool → INTEGER"),
        (42,    "INTEGER",     "int → INTEGER"),
        (3.14,  "REAL",        "float → REAL"),
        ("hi",  "VARCHAR(255)","str → VARCHAR"),
    ]
    for val, expected, desc in cases:
        result = detect_sql_type(val)
        print_result(desc, result == expected, f"Beklenen: {expected}, Alınan: {result}")


def test_t1_flat():
    print("\n[T1 - DÜZ OBJE]")
    path = os.path.join(SAMPLE_DIR, "t1_flat.json")
    reg, db, summary, total = run_pipeline(path, "person")

    tables = db.get_table_names()
    print_result("1 tablo oluşturuldu", len(tables) == 1, f"Tablolar: {tables}")
    print_result("1 satır eklendi", total == 1, f"Toplam: {total}")

    cols, rows = db.fetch_table("person")
    print_result("Sütunlar doğru", "name" in cols and "age" in cols, f"Sütunlar: {cols}")
    print(f"         Veri: {dict(zip(cols, rows[0]))}")


def test_t2_nested():
    print("\n[T2 - İÇ İÇE OBJE / FLATTENING]")
    path = os.path.join(SAMPLE_DIR, "t2_nested_object.json")
    reg, db, summary, total = run_pipeline(path, "person")

    tables = db.get_table_names()
    print_result("1 tablo (flatten)", len(tables) == 1, f"Tablolar: {tables}")

    cols, rows = db.fetch_table("person")
    has_city = "address_city" in cols
    has_zip  = "address_zip"  in cols
    print_result("address_city sütunu var", has_city, f"Sütunlar: {cols}")
    print_result("address_zip sütunu var",  has_zip,  f"Sütunlar: {cols}")
    if rows:
        print(f"         Veri: {dict(zip(cols, rows[0]))}")


def test_t3_array():
    print("\n[T3 - DİZİ (1:N)]")
    path = os.path.join(SAMPLE_DIR, "t3_array.json")
    reg, db, summary, total = run_pipeline(path, "sale")

    tables = db.get_table_names()
    print_result("2+ tablo oluşturuldu", len(tables) >= 2, f"Tablolar: {tables}")

    # orders child tablosu
    orders_table = next((t for t in tables if "orders" in t), None)
    print_result("orders child tablosu var", orders_table is not None,
                 f"Bulunan: {orders_table}")

    if orders_table:
        cols, rows = db.fetch_table(orders_table)
        print_result("FK sütunu mevcut", any("_id" in c for c in cols),
                     f"Sütunlar: {cols}")
        print_result("3 order satırı", len(rows) == 3, f"Satır sayısı: {len(rows)}")


def test_t4_null_tags():
    print("\n[T4 - NULL & SKALER DİZİ]")
    path = os.path.join(SAMPLE_DIR, "t4_null_tags.json")
    reg, db, summary, total = run_pipeline(path, "person")

    tables = db.get_table_names()
    print_result("2 tablo (person + tags)", len(tables) >= 2, f"Tablolar: {tables}")

    tags_table = next((t for t in tables if "tags" in t), None)
    if tags_table:
        cols, rows = db.fetch_table(tags_table)
        print_result("3 tag satırı", len(rows) == 3, f"Satır sayısı: {len(rows)}")


def test_t5_deep_nested():
    print("\n[T5 - 5 KATMAN DERİNLİK]")
    path = os.path.join(SAMPLE_DIR, "t5_deep_nested.json")
    reg, db, summary, total = run_pipeline(path, "data")

    tables = db.get_table_names()
    print_result("1 tablo (tüm flatten)", len(tables) == 1, f"Tablolar: {tables}")

    cols, rows = db.fetch_table("data")
    deep_col = any("level1" in c and "value" in c for c in cols)
    print_result("Derin sütun adı doğru", deep_col, f"Sütunlar: {cols}")
    if rows:
        print(f"         Veri: {dict(zip(cols, rows[0]))}")


def test_t6_3nf():
    print("\n[T6 - 3NF (ŞEHİR→İLÇE BAĞIMLILIĞI)]")
    path = os.path.join(SAMPLE_DIR, "t6_3nf_city.json")
    reg, db, summary, total = run_pipeline(path, "person", apply_3nf=True)

    tables = db.get_table_names()
    print(f"         Oluşan tablolar: {tables}")

    lookup_tables = [t for t in tables if "lookup" in t]
    print_result("En az 1 lookup tablosu oluştu", len(lookup_tables) >= 1,
                 f"Lookup tablolar: {lookup_tables}")

    print_result("6 satır eklendi (person)", total >= 6, f"Toplam insert: {total}")


def main():
    print("=" * 55)
    print("  NoSQL->SQL Donusum Motoru -- Core Birim Testleri")
    print("=" * 55)

    test_type_detection()
    test_t1_flat()
    test_t2_nested()
    test_t3_array()
    test_t4_null_tags()
    test_t5_deep_nested()
    test_t6_3nf()

    print("\n" + "=" * 55)
    print("  Testler tamamlandi.")
    print("=" * 55)


if __name__ == "__main__":
    main()
