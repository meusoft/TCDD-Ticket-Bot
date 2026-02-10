#!/bin/bash
# TCDD Bot Quick Start Script

echo "🚂 TCDD Bilet Botu Başlatılıyor..."
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Virtual environment bulunamadı. Oluşturuluyor..."
    python3 -m venv venv
    echo "✅ Virtual environment oluşturuldu"
fi

# Activate virtual environment
echo "Virtual environment aktif ediliyor..."
source venv/bin/activate

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  .env dosyası bulunamadı!"
    echo ".env.example dosyasını kopyalayı düzenlemeniz gerekiyor:"
    cp .env.example .env
    echo "✅ .env dosyası oluşturuldu"
    echo ""
    echo "Lütfen .env dosyasını açıp TELEGRAM_BOT_TOKEN değerini düzenleyin."
    echo "Sonra tekrar bu scripti çalıştırın."
    exit 1
fi

# Install dependencies if needed
echo "Bağımlılıklar kontrol ediliyor..."
if ! pip show playwright > /dev/null 2>&1; then
    echo "Playwright yükleniyor..."
    pip install -r requirements.txt
    playwright install chromium
    echo "✅ Bağımlılıklar yüklendi"
fi

# Start bot
echo ""
echo "🚂 Bot başlatılıyor..."
echo "Çıkmak için: Ctrl+C"
echo ""
python3 main.py
