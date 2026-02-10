import logging
import asyncio
import sys
import os
import re
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from scraper import TCDDScraper
from dotenv import load_dotenv

load_dotenv()

# Constants
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHECK_INTERVAL_SECONDS = 300
HEARTBEAT_INTERVAL = 6
DATE_PATTERN = r"^\d{2}\.\d{2}\.\d{4}$"
MAX_SEARCH_COUNT = 10
SHUTDOWN_FLAG = False

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable not set!")

# Logging Configuration
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler(sys.stdout),
    ],
)

# Silence libraries
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)
logging.getLogger("telegram.ext").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command"""
    if not update.message:
        return
    
    welcome_text = (
        "🚂 TCDD Bilet Botuna Hoşgeldiniz!\n\n"
        "Kullanım:\n"
        "  /search <Nereden>,<Nereye>,<Tarih>\n"
        "  /stop - Aramayı durdur (bot beklemeye devam eder)\n"
        "  /shutdown - Bot'u kapat\n"
        "  /status - Aktif arama durumunu göster\n\n"
        "Örnek: /search Ankara Gar,İstanbul(Söğütlüçeşme),24.05.2025\n\n"
        "Her 5 dakikada bir kontrol eder."
    )
    await update.message.reply_text(welcome_text)


async def check_ticket_job(context: ContextTypes.DEFAULT_TYPE):
    """Background job to check for tickets"""
    global SHUTDOWN_FLAG
    
    # Check if shutdown was requested
    if SHUTDOWN_FLAG:
        logger.info("Shutdown flag detected, skipping job")
        return
    
    job = context.job
    if not job or not job.chat_id:
        logger.error("Job or chat_id is None")
        return
    
    chat_id = job.chat_id
    search_data = job.data

    if not search_data or not isinstance(search_data, dict):
        logger.error("Invalid search data")
        return

    from_st = search_data.get("from")
    to_st = search_data.get("to")
    date_st = search_data.get("date")

    if not all([from_st, to_st, date_st]):
        logger.error("Missing search parameters")
        return

    # Increment counter
    search_data["count"] = search_data.get("count", 0) + 1
    count = search_data["count"]

    logger.info(f"[{count}. Kontrol] Bilet aranıyor: {from_st} -> {to_st} ({date_st})")

    scraper = None
    try:
        scraper = TCDDScraper(headless=True)
        found_routes = await scraper.search_route(from_st, to_st, date_st)

        logger.info(f"Found {len(found_routes)} routes in main.py")
        if found_routes:
            logger.info(f"Routes content: {found_routes}")
            for i, route in enumerate(found_routes):
                msg = f"🎉 BİLET BULUNDU! ({date_st})\n\n{route}"
                logger.info(f"Sending notification {i+1}/{len(found_routes)}")
                await context.bot.send_message(chat_id=chat_id, text=msg)
        else:
            logger.info(f"Bilet bulunamadı: {from_st} -> {to_st} ({date_st})")

            if count % HEARTBEAT_INTERVAL == 0:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=f"⏳ Hâlâ aranıyor... ({count} kontrol)\n{from_st} -> {to_st} ({date_st})",
                )

    except Exception as e:
        logger.error(f"Kontrol hatası: {e}", exc_info=True)
        if count == 1:
            await context.bot.send_message(
                chat_id=chat_id, text="⚠️ Arama sırasında bir hata oluştu, tekrar deneniyor..."
            )
    finally:
        if scraper:
            try:
                await scraper.close()
            except Exception:
                pass


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /search command"""
    if not update.message or not update.effective_chat:
        return

    chat_id = update.effective_chat.id
    args = context.args if context.args else []

    if not args:
        await update.message.reply_text(
            "❌ Hatalı kullanım!\n\n"
            "Doğru format: /search <Nereden>,<Nereye>,<Tarih>\n"
            "Örnek: /search Ankara Gar,İstanbul(Söğütlüçeşme),24.05.2025"
        )
        return

    full_text = " ".join(args)
    parts = [p.strip() for p in full_text.split(",")]

    if len(parts) < 3:
        await update.message.reply_text(
            "❌ Hatalı format! Virgül ile ayırarak giriniz.\n\n"
            "Örnek: /search Ankara Gar,İstanbul(Söğütlüçeşme),24.05.2025"
        )
        return

    from_st = parts[0]
    to_st = parts[1]
    date_st = parts[2]

    if not re.match(DATE_PATTERN, date_st):
        await update.message.reply_text(
            "❌ Tarih formatı hatalı!\n"
            "Doğru format: GG.AA.YYYY (örn: 24.05.2025)"
        )
        return

    await update.message.reply_text(
        f"✅ Arama başlatıldı!\n\n"
        f"🚂 {from_st} → {to_st}\n"
        f"📅 {date_st}\n\n"
        f"Her 5 dakikada bir kontrol edilecek.\n"
        f"Durdurmak için: /stop"
    )

    if context.job_queue:
        current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))
        for job in current_jobs:
            job.schedule_removal()

        context.job_queue.run_repeating(
            check_ticket_job,
            interval=CHECK_INTERVAL_SECONDS,
            first=1,
            chat_id=chat_id,
            name=str(chat_id),
            data={"from": from_st, "to": to_st, "date": date_st, "count": 0},
            job_kwargs={"max_instances": 1},
        )


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /stop command"""
    if not update.message or not update.effective_chat:
        return
    
    chat_id = update.effective_chat.id
    
    if not context.job_queue:
        await update.message.reply_text("❌ Job queue not available")
        return
    
    current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    
    if not current_jobs:
        await update.message.reply_text("ℹ️ Aktif bir arama yok.")
        return
    
    for job in current_jobs:
        job.schedule_removal()
    
    await update.message.reply_text("🚫 Arama durduruldu.\n\nBot beklemeye devam ediyor...")


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /status command to check active searches"""
    if not update.message or not update.effective_chat:
        return

    chat_id = update.effective_chat.id

    if not context.job_queue:
        await update.message.reply_text("❌ Job queue not available")
        return

    current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))

    if not current_jobs:
        await update.message.reply_text("ℹ️ Aktif arama yok.")
        return

    job = current_jobs[0]
    search_data = job.data if hasattr(job, "data") else None

    if search_data and isinstance(search_data, dict):
        from_st = search_data.get("from", "?")
        to_st = search_data.get("to", "?")
        date_st = search_data.get("date", "?")
        count = search_data.get("count", 0)

        await update.message.reply_text(
            f"📊 Aktif Arama\n\n"
            f"🚂 {from_st} → {to_st}\n"
            f"📅 {date_st}\n"
            f"🔍 {count} kontrol yapıldı\n\n"
            f"Her 5 dakikada bir kontrol ediliyor."
        )
    else:
        await update.message.reply_text("ℹ️ Aktif arama var ancak detaylar alınamadı.")


async def shutdown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /shutdown command"""
    global SHUTDOWN_FLAG
    
    if not update.message or not update.effective_chat:
        return
    
    chat_id = update.effective_chat.id
    
    await update.message.reply_text("🛑 Bot kapatılıyor...\n\nİyi günler!")
    logger.info(f"Bot shutdown requested by chat {chat_id}")
    
    # Set shutdown flag to stop any running jobs
    SHUTDOWN_FLAG = True
    
    # Stop all jobs
    if context.job_queue:
        all_jobs = context.job_queue.jobs()
        for job in all_jobs:
            job.schedule_removal()
        logger.info(f"All jobs removed, total: {len(all_jobs)}")
    
    # Stop the bot application immediately
    application = context.application
    if application:
        application.stop_running()
        logger.info("Stopping bot application...")
        # Give a brief moment for cleanup, then stop
        await asyncio.sleep(1)
        application.stop()
        logger.info("Bot application stopped")
    
    # Force exit after shutdown
    logger.info("Forcing bot shutdown...")
    sys.exit(0)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle errors"""
    logger.error(f"Update {update} caused error {context.error}", exc_info=context.error)


def main() -> None:
    """Start the bot"""
    logger.info("Starting TCDD Ticket Bot...")
    
    try:
        application = Application.builder().token(TOKEN).build()
        
        # Add handlers
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("search", search_command))
        application.add_handler(CommandHandler("stop", stop_command))
        application.add_handler(CommandHandler("status", status_command))
        application.add_handler(CommandHandler("shutdown", shutdown_command))
        application.add_error_handler(error_handler)
        
        logger.info("Bot started successfully!")
        
        # Start polling
        application.run_polling(allowed_updates=Update.ALL_TYPES)
        
    except Exception as e:
        logger.error(f"Failed to start bot: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
