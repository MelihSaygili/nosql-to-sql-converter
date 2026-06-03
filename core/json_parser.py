"""
core/json_parser.py
-------------------
JSON dosyasını okur ve her değerin SQL tipini tespit eder.
Hardcoding yasak: anahtar ismine değil, değerin tipine bakılır.
"""

import json
import re
from typing import Any, Optional
from pathlib import Path


# ─── Tip Tespiti ──────────────────────────────────────────────────────────────

def detect_sql_type(value: Any) -> Optional[str]:
    """
    Python değerinden uygun SQL tipini döndürür.
    dict ve list için None döner (bunlar skaler değildir).

    Kenar durumlar:
      - None      → TEXT (NULLABLE olarak işaretlenecek)
      - bool      → INTEGER (SQLite'da BOOLEAN yok; True=1, False=0)
      - int       → INTEGER
      - float     → REAL
      - str       → VARCHAR(255)
      - dict/list → None  (ayrı işlem gerektirir)
    """
    if value is None:
        return "TEXT"
    if isinstance(value, bool):
        return "INTEGER"
    if isinstance(value, int):
        return "INTEGER"
    if isinstance(value, float):
        return "REAL"
    if isinstance(value, str):
        return "VARCHAR(255)"
    # dict veya list → skaler değil
    return None


def detect_sql_type_from_mixed_list(lst: list) -> str:
    """
    Karışık tip diziler için fallback VARCHAR(255) kullanır.
    Örn: [1, "text", True] → VARCHAR(255)
    Tüm elemanlar aynı tip ise o tipi döner.
    """
    if not lst:
        return "VARCHAR(255)"

    types = set()
    for item in lst:
        if item is None:
            continue
        t = detect_sql_type(item)
        if t is not None:
            types.add(t)

    if len(types) == 1:
        return types.pop()
    # Karışık veya belirsiz → güvenli fallback
    return "VARCHAR(255)"


def python_to_sql_value(value: Any) -> Any:
    """
    Python değerini SQLite'a uygun hale getirir.
    bool → 1/0, None → None (NULL), diğerleri olduğu gibi.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return 1 if value else 0
    return value


# ─── JSON Okuma ───────────────────────────────────────────────────────────────

def load_json(file_path: str) -> Any:
    """
    JSON dosyasını okur ve Python nesnesine dönüştürür.
    Hata durumunda anlamlı mesaj fırlatır.

    Returns:
        dict veya list (JSON içeriğine bağlı)

    Raises:
        FileNotFoundError: Dosya bulunamazsa
        ValueError: Geçersiz JSON formatında
        IOError: Dosya okunamıyorsa
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Dosya bulunamadı: {file_path}")

    if path.stat().st_size == 0:
        raise ValueError("JSON dosyası boş.")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Geçersiz JSON formatı: {e.msg} "
            f"(satır {e.lineno}, sütun {e.colno})"
        )
    except UnicodeDecodeError:
        # UTF-8 başarısız → latin-1 dene
        try:
            with open(file_path, "r", encoding="latin-1") as f:
                data = json.load(f)
        except Exception:
            raise IOError(f"Dosya okunamadı: {file_path}")

    return data


def get_json_summary(data: Any) -> dict:
    """
    JSON verisinin özet istatistiklerini döndürür (GUI durum çubuğu için).
    """
    def _count(obj, depth=0):
        if isinstance(obj, dict):
            total = len(obj)
            max_d = depth
            for v in obj.values():
                c, d = _count(v, depth + 1)
                total += c
                max_d = max(max_d, d)
            return total, max_d
        elif isinstance(obj, list):
            total = len(obj)
            max_d = depth
            for item in obj:
                c, d = _count(item, depth + 1)
                total += c
                max_d = max(max_d, d)
            return total, max_d
        return 0, depth

    total_nodes, max_depth = _count(data)
    root_type = "object" if isinstance(data, dict) else "array"

    return {
        "root_type": root_type,
        "total_nodes": total_nodes,
        "max_depth": max_depth,
        "top_level_keys": list(data.keys()) if isinstance(data, dict) else [],
    }
