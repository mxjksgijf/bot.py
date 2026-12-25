import os
import asyncio
import subprocess
from rubpy import Client, filters
from rubpy.types import Updates
from gtts import gTTS
from duckduckgo_search import DDGS
import yt_dlp

SESSION_NAME = os.getenv("SESSION_NAME", "rubika_userbot")
# فقط از اکانت مالک دستور می‌گیرد
OWNER_GUID = os.getenv("OWNER_GUID", "U0HZiTa0fea1fad0451d56141e797be9").strip().lower()
TEMP_DIR = "downloads"
os.makedirs(TEMP_DIR, exist_ok=True)

app = Client(SESSION_NAME)


def search_google_text(query: str) -> str:
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))
            if not results:
                return "نتیجه‌ای پیدا نشد."
            summary = ""
            for r in results:
                summary += f"{r.get('title', '')}: {r.get('body', '')}\n"
            return summary[:400]
    except Exception as e:
        return f"خطا در جستجو: {e}"


def text_to_voice(text: str, output_mp3: str) -> str:
    tts = gTTS(text=text, lang="fa")
    tts.save(output_mp3)
    return output_mp3


def download_audio_from_search(query: str, out_path: str) -> str:
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": out_path,
        "noplaylist": True,
        "quiet": True,
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "ios", "web"],
            }
        },
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
            )
        },
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "128",
            }
        ],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        # ابتدا جستجو در یوتیوب، در صورت نبود نتیجه جستجو در ساندکلود
        for prefix in ("ytsearch1:", "scsearch1:"):
            info = ydl.extract_info(f"{prefix}{query}", download=True)
            entries = info.get("entries") if isinstance(info, dict) else None
            if entries:
                return entries[0].get("title", query)
            if isinstance(info, dict) and info.get("title"):
                return info.get("title", query)

    raise ValueError("هیچ فایل صوتی برای این عبارت پیدا نشد.")


def stream_to_virtual_mic(audio_file: str):
    cmd = ["ffmpeg", "-re", "-i", audio_file, "-f", "pulse", "default"]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@app.on_message_updates(filters.text)
async def handle_commands(update: Updates):
    sender = getattr(update, "author_guid", None)
    # مقایسه بدون حساسیت به حروف بزرگ و کوچک (U0 / u0)
    if OWNER_GUID and (not sender or sender.lower() != OWNER_GUID):
        return

    text = (
        getattr(update, "raw_text", None)
        or getattr(update, "text", None)
        or getattr(getattr(update, "new_message", None), "text", None)
        or getattr(getattr(update, "message", None), "text", None)
    )

    print(
        f"[MSG] چت: {getattr(update, 'object_guid', 'نامشخص')} | "
        f"فرستنده: {sender} | متن: {text}",
        flush=True,
    )

    if not text:
        return

    if text.startswith("!search ") or text.startswith("سرچ "):
        query = text.split(" ", 1)[1].strip()
        await update.reply(f"در حال جستجو برای: {query} ...")

        result_text = await asyncio.to_thread(search_google_text, query)
        mp3_path = os.path.join(TEMP_DIR, "search_result.mp3")
        await asyncio.to_thread(text_to_voice, result_text, mp3_path)

        await update.reply_voice(mp3_path, text=f"نتیجه جستجو برای «{query}»:\n\n{result_text}")

        if os.getenv("ENABLE_VIRTUAL_MIC", "false").lower() == "true":
            await asyncio.to_thread(stream_to_virtual_mic, mp3_path)

    elif text.startswith("!play ") or text.startswith("پخش "):
        query = text.split(" ", 1)[1].strip()
        await update.reply(f"در حال جستجو و آماده‌سازی صوت: {query} ...")

        base_out = os.path.join(TEMP_DIR, "track")
        mp3_file = f"{base_out}.mp3"

        try:
            title = await asyncio.to_thread(download_audio_from_search, query, base_out)
            await update.reply_voice(mp3_file, text=f"در حال پخش: {title}")

            if os.getenv("ENABLE_VIRTUAL_MIC", "false").lower() == "true":
                await asyncio.to_thread(stream_to_virtual_mic, mp3_file)
        except Exception as e:
            print(f"[ERROR] خطا در پخش: {e}", flush=True)
            await update.reply(f"خطا در دریافت فایل صوتی: {e}")

    elif text == "!help" or text == "راهنما":
        await update.reply(
            "دستورات ربات:\n"
            "• !search [متن] یا سرچ [متن] : جستجو و خواندن صوتی نتیجه\n"
            "• !play [نام آهنگ] یا پخش [نام آهنگ] : جستجو و پخش صوت"
        )


if __name__ == "__main__":
    print(f"ربات روبیکا با سشن '{SESSION_NAME}' در حال اجرا (فقط مالک: {OWNER_GUID})...", flush=True)
    app.run()
