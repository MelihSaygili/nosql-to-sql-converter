# NoSQL to SQL Converter & 3NF Normalizer 🚀

[![Python Version](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)
[![GUI Framework](https://img.shields.io/badge/UI-PyQt6-darkgreen.svg)](https://www.riverbankcomputing.com/software/pyqt/)
[![Database](https://img.shields.io/badge/Database-SQLite3-orange.svg)](https://www.sqlite.org/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Bu proje, karmaşık ve hiyerarşik **NoSQL (JSON)** veri yapılarını dinamik olarak analiz edip, ilişkisel **SQL (SQLite)** şemasına dönüştüren ve **3. Normal Form (3NF)** kurallarına göre otomatik olarak normalize eden modern bir masaüstü uygulamasıdır.

Gelişmiş özellikleri ve **Catppuccin Mocha** esintili şık, karanlık (Dark Mode) temalı kullanıcı arayüzü ile verilerinizi görsel olarak yönetmenizi ve dönüştürmenizi kolaylaştırır.

---

## ✨ Özellikler

### 🔍 1. Dinamik Şema Çıkarımı (Schema Inference)
* **Veri Tipi Tespiti:** JSON içindeki anahtar isimlerine bakılmaksızın (hardcoding olmadan), skaler değerlerin tiplerini dinamik analiz eder (`int` ➔ `INTEGER`, `float` ➔ `REAL`, `bool` ➔ `INTEGER (0/1)`, `str` ➔ `VARCHAR(255)`, `None` ➔ `TEXT/NULL`).
* **Karışık Tip Desteği:** Bir dizi içinde farklı tipte elemanlar bulunması durumunda en güvenli fallback tipini (`VARCHAR`) belirler.

### 📐 2. Hiyerarşik Yapı Çözümleme (Flattening & Child Tables)
* **İç İçe Nesneler (Nested Objects):** Belirli derinlikteki iç içe nesneleri düzleştirerek (flattening) parent tabloya sütun olarak ekler (Örn: `address.city` ➔ `address_city`).
* **İlişkili Diziler (1:N Arrays):** JSON içindeki nesne dizilerini otomatik olarak ayrı birer **Child (Alt) Tabloya** dönüştürür.
* **Yabancı Anahtar (FK) İlişkileri:** Parent tablo ile child tablolar arasında `parent_id` referanslarını otomatik kurar.

### 📈 3. Otomatik 3NF Normalizasyonu (Transitive Dependency Analyzer)
* **Fonksiyonel Bağımlılık Analizi:** Tüm VARCHAR sütunları arasındaki fonksiyonel bağımlılıkları istatistiksel algoritmalarla tarar.
* **Lookup Tablosu Çıkarımı:** Eğer `A ➔ B` bağımlılığı (Örn: `adres_sehir ➔ adres_ulke` veya `departman_kodu ➔ departman_bina`) tespit edilirse, bu veriyi ayrı bir `lookup_*` tablosuna taşır.
* **Otomatik FK Eşleme:** Ana tabloda `B` sütununu kaldırıp yerine ilgili lookup tablosunun referans ID'sini (`lookup_*_id`) yerleştirir.

### 🔄 4. Akıllı Veri Aktarımı (Topological Sort)
* **Kahn Algoritması:** Tablolar arasındaki FK ilişkilerini korumak amacıyla BFS tabanlı topolojik sıralama yapar.
* **Sıralı Ekleme:** Tabloları veritabanına eklerken, parent tabloları ve lookup tablolarını child tablolardan önce oluşturup veri eklemesini tamamlayarak SQLite yabancı anahtar kısıtlarına (`PRAGMA foreign_keys = ON;`) takılmasını engeller.

### 💻 5. Premium Kullanıcı Arayüzü (PyQt6)
* **JSON Ağaç Görünümü (Tree View):** Yüklenen JSON verisinin hiyerarşik yapısını inceleme.
* **SQL Şema & Veri Önizleme:** Oluşturulan `CREATE TABLE` şemalarını ve normalize edilmiş tabloları canlı görüntüleme.
* **SQL Sorgu Konsolu:** Çevrimiçi SQLite veritabanına doğrudan SQL sorguları (`SELECT * FROM ...`) gönderebilme ve sonuçları anlık listeleme.
* **Rapor Çıktısı:** Dönüşüm özetini, tablo detaylarını ve oluşturulan SQL DDL/DML kodlarını dışa aktarabilme.

---

## 🛠️ Proje Klasör Yapısı

```text
Prolab2_Proje/
├── core/                   # Dönüşüm ve Veritabanı Mantığı
│   ├── __init__.py
│   ├── db_manager.py       # SQLite bağlantı ve sıralı insert yönetimi
│   ├── json_parser.py      # JSON okuyucu ve dinamik tip tespiti
│   ├── models.py           # Veri modelleri (SchemaTable, SchemaColumn, Registry)
│   ├── normalizer.py       # 3NF analiz ve ayrıştırma motoru
│   ├── schema_builder.py   # JSON'dan ilişkisel şema çıkarıcı
│   ├── sql_generator.py    # CREATE/INSERT SQL üretici
│   └── txt_exporter.py     # Metin tabanlı rapor üretici
├── gui/                    # PyQt6 Kullanıcı Arayüzü
│   ├── __init__.py
│   ├── main_window.py      # Ana uygulama penceresi kontrolü
│   ├── styles.py           # QSS Koyu Tema tanımları (Catppuccin Mocha)
│   ├── table_view.py       # Veri tablolarının görselleştirilmesi
│   ├── tree_view.py        # JSON hiyerarşi ağacı görselleştirilmesi
│   └── worker.py           # Arka plan iş parçacığı (QThread) yönetimi
├── tests/                  # Birim Testler ve Örnek Senaryolar
│   ├── json_samples/       # T1-T8 Test JSON dosyaları
│   └── test_core.py        # Motor birim testleri (GUI'siz çalıştırılabilir)
├── main.py                 # Uygulama Giriş Noktası
├── requirements.txt        # Python Bağımlılıkları
├── pyrefly.toml            # Linter Ayarları
└── pyrightconfig.json      # Tip Kontrol Yapılandırması
```

---

## 🚀 Başlangıç

### Gereksinimler

* Python 3.10 veya üzeri (Geliştirme sürecinde **Python 3.13** kullanılmıştır)
* PyQt6 kütüphanesi

### Kurulum

1. Depoyu bilgisayarınıza klonlayın veya indirin:
   ```bash
   git clone https://github.com/MelihSaygili/nosql-to-sql-converter.git
   cd nosql-to-sql-converter
   ```

2. Gerekli kütüphaneleri yükleyin:
   ```bash
   pip install -r requirements.txt
   ```

### Uygulamayı Çalıştırma

Uygulamayı başlatmak için ana dizinde terminalden şu komutu verin:
```bash
python main.py
```

### Testleri Çalıştırma

Dönüşüm motorunun, tip tespitinin ve 3NF normalizasyonunun doğruluğunu sınamak için hazırlanan birim testlerini (T1 - T6 senaryoları) çalıştırabilirsiniz:
```bash
python tests/test_core.py
```

---

## 📸 Ekran Görüntüleri & Akış

1. **JSON Yükleme:** Sol panelde bulunan `JSON Dosyası Seç` butonu ile verinizi yükleyin. JSON veriniz otomatik olarak bir ağaç yapısında çözümlenecektir.
2. **Dönüşüm ve 3NF Aktivasyonu:** Normalizasyon yapmak istiyorsanız arayüzde ilgili seçeneği aktif edin ve `Dönüştür` butonuna basın.
3. **Şema & Veri İnceleme:** Oluşan tabloları combo box'tan seçerek verilerinizi Grid (Tablo) üzerinde görüntüleyebilir, sağ panelden SQL şemalarını inceleyebilirsiniz.
4. **Sorgu Çalıştırma:** Alt bölümde bulunan SQL konsolundan veritabanınız üzerinde canlı sorgulamalar gerçekleştirebilirsiniz.

---

## 📜 Lisans

Bu proje **MIT Lisansı** altında lisanslanmıştır. Detaylar için [LICENSE](LICENSE) dosyasına göz atabilirsiniz.
