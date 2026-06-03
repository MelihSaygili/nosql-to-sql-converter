"""
gui/tree_view.py
----------------
JSON verisini hiyerarsik agac yapısında gosteren widget.
Her node: anahtar adi + deger tipi + (skaler ise) degeri gosterir.
Hardcoding yok: tip ve yapi JSON'dan dinamik okunur.
"""

from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem  # type: ignore
from PyQt6.QtGui import QColor                             # type: ignore
from PyQt6.QtCore import Qt                                # type: ignore
from typing import Any


# Tip renkleri (koyu tema ile uyumlu)
TYPE_COLORS = {
    "object":  "#89b4fa",   # mavi
    "array":   "#a6e3a1",   # yesil
    "string":  "#f9e2af",   # sari
    "number":  "#fab387",   # turuncu
    "boolean": "#cba6f7",   # mor
    "null":    "#6c7086",   # gri
}

TYPE_LABELS = {
    dict:       "object",
    list:       "array",
    str:        "string",
    int:        "number",
    float:      "number",
    bool:       "boolean",
    type(None): "null",
}


class JsonTreeWidget(QTreeWidget):
    """
    JSON verisini agac seklinde gosteren QTreeWidget.
    load(data) ile yeni JSON yuklenebilir.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderLabels(["Anahtar", "Tip", "Deger"])
        self.setAlternatingRowColors(True)
        self.setAnimated(True)
        self.setExpandsOnDoubleClick(True)
        self.setColumnWidth(0, 240)
        self.setColumnWidth(1, 80)
        self.setColumnWidth(2, 220)

        # Header stili
        self.header().setStretchLastSection(True)

    def load(self, data: Any, root_name: str = "root"):
        """JSON verisini agaca yukler. Onceki icerigi temizler."""
        self.clear()
        root_item = QTreeWidgetItem(self)
        root_item.setText(0, root_name)
        type_label = TYPE_LABELS.get(type(data), "unknown")
        root_item.setText(1, type_label)
        root_item.setText(2, "" if isinstance(data, (dict, list)) else str(data))
        root_item.setForeground(1, QColor(TYPE_COLORS.get(type_label, "#cdd6f4")))
        self._build_tree(data, root_item)
        root_item.setExpanded(True)

    def _build_tree(self, data: Any, parent: QTreeWidgetItem):
        """Ozunlemeli agac olusturma."""
        if isinstance(data, dict):
            for key, value in data.items():
                item = self._make_item(str(key), value)
                parent.addChild(item)
                if isinstance(value, (dict, list)):
                    self._build_tree(value, item)
                    item.setExpanded(True)

        elif isinstance(data, list):
            for idx, value in enumerate(data):
                item = self._make_item(f"[{idx}]", value)
                parent.addChild(item)
                if isinstance(value, (dict, list)):
                    self._build_tree(value, item)
                    # Uzun listelerde sadece ilk 3'u ac
                    if idx < 3:
                        item.setExpanded(True)

    def _make_item(self, key: str, value: Any) -> QTreeWidgetItem:
        """Tek bir agac dugumu olusturur."""
        item = QTreeWidgetItem()
        item.setText(0, key)

        type_label = TYPE_LABELS.get(type(value), "unknown")
        item.setText(1, type_label)
        item.setForeground(1, QColor(TYPE_COLORS.get(type_label, "#cdd6f4")))

        # Deger goster (skaler ise)
        if isinstance(value, (dict, list)):
            count = len(value)
            unit = "alan" if isinstance(value, dict) else "eleman"
            item.setText(2, f"({count} {unit})")
            item.setForeground(2, QColor("#6c7086"))
        elif value is None:
            item.setText(2, "null")
            item.setForeground(2, QColor(TYPE_COLORS["null"]))
        elif isinstance(value, bool):
            item.setText(2, "true" if value else "false")
            item.setForeground(2, QColor(TYPE_COLORS["boolean"]))
        else:
            # Cok uzun stringleri kisalt
            text = str(value)
            if len(text) > 60:
                text = text[:57] + "..."
            item.setText(2, text)
            item.setForeground(2, QColor(TYPE_COLORS.get(type_label, "#cdd6f4")))

        return item
