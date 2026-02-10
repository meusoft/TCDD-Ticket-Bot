# TCDD Bilet Takip Botu

Bu proje, TCDD Taşımacılık web sitesi üzerinden tren bileti sorgulamalarını otomatize eden ve bilet bulunduğunda kullanıcıyı Telegram üzerinden bilgilendiren bir bottur.

## 🎯 Projenin Amacı
Özellikle yoğun dönemlerde veya popüler rotalarda (örn. Ankara-İstanbul YHT) bilet bulmak zordur. Kullanıcıların sürekli siteyi kontrol etmesi yerine, bu bot arka planda belirli aralıklarla kontrol yapar ve bilet açıldığı anda haber verir.

## ⚙️ Nasıl Çalışır?
1.  **Telegram Komutu**: Kullanıcı `/search NEREDEN,NEREYE,TARİH` komutu ile bir görev başlatır.
2.  **Otomasyon (Scraper)**:
    *   Bot, **Playwright** kütüphanesini kullanarak arka planda (headless) bir Chrome tarayıcı açar.
    *   `https://ebilet.tcddtasimacilik.gov.tr/` adresine gider.
    *   İstasyon ve tarih bilgilerini otomatik olarak doldurur.
    *   "Ara" butonuna tıklar.
3.  **Veri Analizi**:
    *   Gelen sonuç sayfası **Playwright** ile taranır.
    *   Boş koltuk olup olmadığı kontrol edilir.
4.  **Bildirim**:
    *   Eğer bilet bulunursa, Telegram üzerinden detaylı bir mesaj (Sefer saati, boş koltuk sayısı vb.) gönderilir.
    *   Bilet bulunamazsa, 5 dakika sonra tekrar kontrol edilir.

## 📋 Business Kuralları (İş Mantığı)
*   **Kontrol Aralığı**: Bot, her bir arama talebini **5 dakikada bir** (300 saniye) tekrar eder.
*   **Aktarmalı Biletler**: Eğer sefer "Aktarmalı" ise, bot sadece **tüm aktarma bacaklarında** yer varsa "Bilet Bulundu" olarak işaretler. Tek bir bacak bile doluysa kullanıcıya bildirim gitmez (yarım seyahat riskini önlemek için).
*   **Engelli Koltukları**: Bot, "Tekerlekli Sandalye" veya engelli ayrılmış koltukları **dikkate almaz**. Sadece genel satışa açık "Ekonomi" veya "Business" koltuklarını kontrol eder.
*   **Tarih Formatı**: Tarihler mutlaka `GG.AA.YYYY` (Örn: `24.01.2026`) formatında girilmelidir.
*   **Zaman Aşımı (Timeout)**: TCDD sitesi bazen yavaşladığı için bot sonuçların yüklenmesini **30 saniye** kadar bekler. Eğer site bu sürede yanıt vermezse, hata fırlatmak yerine "Sonuç bulunamadı" varsayıp bir sonraki döngüyü bekler.
*   **Hız Optimizasyonu**: 
    *   Tarayıcı "Görselleri Yükleme" modu kapalı çalıştırılır, böylece sayfa yüklenme hızı maksimize edilir.
    *   Gereksiz tarayıcı özellikleri devre dışı bırakılır (GPU, plugins, extensions, vb.).
    *   Sayfa yükleme stratejisi "domcontentloaded" modunda çalışır (tam yüklenmeyi beklemez).
*   **Eşzamanlı Çalışma Kontrolü**: Her kullanıcı için aynı anda sadece bir arama işlemi çalışabilir. Eğer bir arama hala devam ediyorsa, yeni tetiklenen arama eskisinin yerini alır.

## 🚀 Kurulum ve Çalıştırma

### Ön Gereksinimler

1. **Python 3.8+** yüklü olmalı
   ```bash
   python3 --version
   ```

2. **Google Chrome** tarayıcısı yüklü olmalı

3. **Telegram Bot Token** (BotFather'dan alınmalı)

### Kurulum Adımları

1. **Proje dizinine gidin:**
   ```bash
   cd tcdd
   ```

2. **Virtual Environment oluştun (Önerilir):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # macOS/Linux
   # veya Windows için: venv\Scripts\activate
   ```

3. **Gerekli kütüphaneleri yükleyin:**
   ```bash
   pip install -r requirements.txt
   ```
   
   Eğer hata alırsanız:
   ```bash
   pip3 install -r requirements.txt
   ```

4. **Playwright tarayıcılarını indirin:**
   ```bash
   playwright install chromium
   ```

5. **Çevre değişkenlerini ayarlayın:**
   
   `.env.example` dosyasını kopyalayın:
   ```bash
   cp .env.example .env
   ```
   
   `.env` dosyasını açın ve Telegram bot token'ınızı ekleyin:
   ```bash
   nano .env  # veya favori metin editörünüz
   ```
   
   `.env` dosyası içeriği:
   ```
   TELEGRAM_BOT_TOKEN=your_actual_token_here
   ```

6. **Botu başlatın:**
   ```bash
   python3 main.py
   ```
   
   Başarılı başlatma sonrası şu mesajı görmelisiniz:
   ```
   Bot started successfully!
   ```

### Botun Kullanımı

**Komutlar:**

1. **`/start`** - Botu başlatma mesajını gösterir
2. **`/search <NEREDEN>,<NEREYE>,<TARİH>`** - Bilet araması başlatır
3. **`/stop`** - Aramayı durdurur (bot beklemeye devam eder, yeni komutları bekler)
4. **`/status`** - Aktif arama durumunu gösterir
5. **`/shutdown`** - Botu tamamen kapatır

**Örnek Arama Komutu:**
```
/search Ankara Gar,İstanbul(Söğütlüçeşme),24.05.2025
```

**Format:** `/search NEREDEN,NEREYE,TARİH`
- NEREDEN: Kalkış istasyonu (tam ad)
- NEREYE: Varış istasyonu (tam ad)
- TARİH: Tarih (GG.AA.YYYY formatında, örnek: 24.05.2025)
- Virgül ile ayırın
- İstasyon adları tam olarak yazılmalı (büyük/küçük harf duyarlı)

**Arama Örneği:**
```
/search Ankara Gar,İstanbul(Söğütlüçeşme),24.05.2025
/search YOZGAT YHT,İSTANBUL(SÖĞÜTLÜÇEŞME),16.02.2026
/search Eskişehir,İstanbul(Haydarpaşa),01.03.2025
```

### Test Etme

Scraper'ı test etmek için:
```bash
# Headless modda test
python3 test_playwright.py

# Görsel modda test
python3 test_scraper.py route
python3 test_scraper.py tomorrow
python3 test_scraper.py debug
```

### Bot Çalışma Durumu

Bot başlatıldıktan sonra şunları kontrol edebilirsiniz:

1. **Log dosyasını kontrol edin:**
   ```bash
   tail -f bot.log
   ```

2. **Bot sürecini kontrol edin:**
   ```bash
   ps aux | grep "main.py"
   ```

3. **Hata olup olmadığını kontrol edin:**
   ```bash
   grep -i "error" bot.log
   ```

### Sorun Giderme

**Bot başlamıyor:**
- Token'ın doğru olduğundan emin olun (.env dosyasında)
- `python-dotenv` paketinin yüklü olup olmadığını kontrol edin: `pip install python-dotenv`
- Playwright tarayıcılarının yüklü olup olmadığını kontrol edin: `playwright install chromium`

**Bot çalışıyor ama komutlara yanıt vermiyor:**
- Telegram bot token'ınızın geçerli olduğundan emin olun
- İnternet bağlantınızı kontrol edin

**Bot çalışıyor ama bilet bulamıyor:**
- İstasyon adlarını kontrol edin (tam olarak yazılmalı)
- Tarih formatını kontrol edin (`GG.AA.YYYY`)
- Log dosyalarını kontrol edin (`bot.log`)
- TCDD sitesinin erişilebilir olduğunu kontrol edin

**Playwright tarayıcı hatası:**
```bash
playwright install chromium
playwright install-deps chromium
```

**Python modül bulunamadı hatası:**
```bash
pip install --upgrade pip
pip install -r requirements.txt --force-reinstall
```

## 📁 Proje Yapısı

```
/Users/meusoft/tcdd/
├── main.py                 # Ana giriş noktası - Telegram bot
├── scraper.py              # Çekir mantığı (Playwright-tabanlı)
├── requirements.txt        # Python bağımlılıkları
├── .env                    # Çevre değişkenleri (token burada)
├── .env.example            # Çevre değişkenleri şablonu
├── .gitignore              # Git yoksayma dosyası
├── stations.json           # İstasyon ID eşleşmeleri
├── test_playwright.py      # Async test dosyası
├── test_scraper.py         # Debug test dosyası
└── README.md               # Proje dokümantasyonu
```

## 🔧️ Yapılandırma

**Çevre Değişkenleri (.env dosyasında):**

```bash
TELEGRAM_BOT_TOKEN=your_token_here
```

**Ayarlama (main.py içindeki sabitler):**

```python
CHECK_INTERVAL_SECONDS = 300  # Kontrol aralığı (5 dakika)
HEARTBEAT_INTERVAL = 6       # Kalp atışı aralığı (6 kontrol = 30 dakika)
DATE_PATTERN = r"^\d{2}\.\d{2}\.\d{4}$"  # Tarih format doğrulama
MAX_TRIPS_TO_CHECK = 10     # Kontrol edilecek maksimum sefer sayısı
```

## 📊 Loglama

Bot ayrıntılı log tutar. Log dosyaları `bot.log` dosyasında saklanır.

**Log düzeyleri:**
- INFO: Normal işlemler (arama başlatma, bilet bulundu)
- WARNING: Uyarılar (bileti bulunamadı, yeniden deneme)
- ERROR: Hatalar (siteye bağlanma hataları, sistem hataları)

**Logları görüntülemek için:**
```bash
# Gerçek zamanlı log izleme
tail -f bot.log

# Son 50 satırı görüntüleme
tail -50 bot.log

# Hataları filtreleme
grep -i "error" bot.log
```

## 🔐 Güvenlik

1. **Token Yönetimi:**
   - Token asla kod içine gömülmez
   - `.env` dosyasında saklanır (`.gitignore` ile korunur)
   - Asla GitHub'a veya herhangi bir kamuya yollanmaz

2. **.gitignore:**
   - `.env` dosyası yoksayılır
   - Log dosyaları yoksayılır
   - Ekran görüntüleri yoksayılır
   - Python cache dosyaları yoksayılır

3. **Erişim Kontrolü:**
   - Sadece sizin bot token'ınız erişebilir
   - Bot kişisel verileri toplamaz
   - Tüm kullanıcılar kendi token'larını kullanmalı

## 🤝 Katkıda Bulunma

Bu proje özgür yazılımdır. Katkılarınızı bekliyoruz:

1. Hata raporlama
2. Performans iyileştirmeleri
3. Yeni özellikler
4. Dokümantasyon iyileştirmeleri

## 📝 Lisans

Bu proje MIT lisansı altında dağıtılmaktadır.
