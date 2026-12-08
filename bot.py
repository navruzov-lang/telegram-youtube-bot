
import os
import re
import glob
import asyncio
import tempfile
import logging
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

import yt_dlp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("TOKEN")

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

if not TOKEN:
    raise RuntimeError("TOKEN topilmadi! Render Environment Variables ni tekshiring.")


async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()

    if not re.match(r"^https?://(www\.)?(youtube\.com|youtu\.be)/", url):
        await update.message.reply_text("❌ Iltimos, YouTube havolasini yuboring.")
        return

    context.user_data["url"] = url

    keyboard = [
        [
            InlineKeyboardButton("360p", callback_data="360"),
            InlineKeyboardButton("720p", callback_data="720"),
            InlineKeyboardButton("1080p", callback_data="1080"),
        ],
        [
            InlineKeyboardButton("🎵 MP3", callback_data="mp3")
        ]
    ]

    await update.message.reply_text(
        "🎬 Video sifatini tanlang:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


def download_media(url, choice, folder):
    output = os.path.join(folder, "%(id)s.%(ext)s")

    if choice == "mp3":
        options = {
            "format": "bestaudio/best",
            "outtmpl": output,
            "noplaylist": True,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        }
    else:
        options = {
            "format": (
                f"bestvideo[height<={choice}]+bestaudio/"
                f"best[height<={choice}]/best"
            ),
            "outtmpl": output,
            "merge_output_format": "mp4",
            "noplaylist": True,
        }

    with yt_dlp.YoutubeDL(options) as ydl:
        ydl.download([url])

    extension = ".mp3" if choice == "mp3" else ".mp4"
    files = glob.glob(os.path.join(folder, "*" + extension))

    if not files:
        raise FileNotFoundError("Yuklangan fayl topilmadi.")

    return files[0]


async def download_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    choice = query.data
    url = context.user_data.get("url")

    if choice not in ("360", "720", "1080", "mp3") or not url:
        await query.message.reply_text("❌ Havola topilmadi. Qayta yuboring.")
        return

    message = await query.message.reply_text(
        "🎵 MP3 tayyorlanmoqda..." if choice == "mp3"
        else f"⏳ {choice}p video yuklanmoqda..."
    )

    try:
        with tempfile.TemporaryDirectory() as folder:
            file_path = await asyncio.to_thread(
                download_media, url, choice, folder
            )

            if choice == "mp3":
                with open(file_path, "rb") as media:
                    await query.message.reply_audio(
                        audio=media,
                        filename="audio.mp3"
                    )
            else:
                with open(file_path, "rb") as media:
                    await query.message.reply_video(
                        video=media,
                        supports_streaming=True,
                        filename="video.mp4"
                    )

        await message.edit_text("✅ Tayyor! Fayl yuborildi.")

    except Exception as error:
        logging.exception("Yuklashda xatolik")
        await message.edit_text(
            "❌ Yuklashda xatolik yuz berdi.\n"
            "Video mavjudligini yoki fayl hajmini tekshiring."
        )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

    def log_message(self, format, *args):
        pass


def run_web():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), Handler)
    server.serve_forever()


def main():
    threading.Thread(target=run_web, daemon=True).start()

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link)
    )
    app.add_handler(CallbackQueryHandler(download_video))

    logging.info("YouTube bot ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()

