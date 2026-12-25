import os
import asyncio
import subprocess
from rubpy import Client, filters
from rubpy.types import Updates
from gtts import gTTS
from duckduckgo_search import DDGS
import yt_dlp

# نام سشن اکانت روبیکا (پس از اولین لاگین ذخیره می‌شود)
SESSION_NAME = os.getenv("SESSION_NAME", "rubika_userbot")
TEMP_DIR = "downloads"
os.makedirs(TEMP_DIR, exist_ok=True)

app = Client(SESSION_NAME)


def search_google_text(query: str) -> str:
    """جستجو در وب (جایگزین پایدارتر برای گوگل روی سرور بدون کپچا)"""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))
            if not results:
                return "نتیجه‌ای پیدا نشد."
            summary = ""
            for r in results:
                summary += f"{r.get('title', '')}: {r.get('body', '')}\n"
            return summary[:400]  # کوتاه‌سازی برای تبدیل به صوت
    except Exception as e:
        return f"خطا در جستجو: {e}"


def text_to_voice(text: str, output_mp3: str) -> str:
    """تبدیل متن فارسی یا انگلیسی به فایل صوتی"""
    tts = gTTS(text=text, lang="fa")
    tts.save(output_mp3)
    return output_mp3


def download_audio_from_search(query: str, out_path: str) -> str:
    """جستجوی موزیک و دانلود فایل صوتی با yt-dlp"""
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": out_path,
        "noplaylist": True,
        "quiet": True,
        "default_search": "ytsearch1",
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "128",
            }
        ],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(query, download=True)
        if "entries" in info:
            title = info["entries"][0].get("title", query)
        else:
            title = info.get("title", query)
        return title


def stream_to_virtual_mic(audio_file: str):
    """
    پخش فایل صوتی در میکروفون مجازی لینوکس (PulseAudio)
    برای اینکه در ویس‌کال روبیکا وب (Playwright/Chromium) پخش شود.
    """
    cmd = [
        "ffmpeg", "-re", "-i", audio_file,
        "-f", "pulse", "default"
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@app.on_message_updates(filters.text)
async def handle_commands(update: Updates):
    text = update.raw_text
    # چاپ هر پیام دریافتی در لاگ Railway
    print(f"[MSG] چت: {getattr(update, 'object_guid', 'نامشخص')} | فرستنده: {getattr(update, 'author_guid', 'نامشخص')} | متن: {text}", flush=True)

    if not text:
        return

    # دستور سرچ و خواندن صوتی نتیجه گوگل
    if text.startswith("!search ") or text.startswith("سرچ "):
        query = text.split(" ", 1)[1].strip()
        print(f"[CMD] اجرای سرچ برای: {query}", flush=True)
        await update.reply(f"در حال جستجو برای: {query} ...")
        
        result_text = await asyncio.to_thread(search_google_text, query)
        mp3_path = os.path.join(TEMP_DIR, "search_result.mp3")
        
        await asyncio.to_thread(text_to_voice, result_text, mp3_path)
        
        # ارسال به صورت ویس در چت/گروه
        await update.reply_voice(mp3_path, text=f"نتیجه جستجو برای «{query}»:\n\n{result_text}")
        
        # اگر میکروفون مجازی روی سرور فعال باشد، همزمان پخش می‌شود
        if os.getenv("ENABLE_VIRTUAL_MIC", "false").lower() == "true":
            await asyncio.to_thread(stream_to_virtual_mic, mp3_path)

    # دستور سرچ و پخش موزیک
    elif text.startswith("!play ") or text.startswith("پخش "):
        query = text.split(" ", 1)[1].strip()
        print(f"[CMD] اجرای پخش برای: {query}", flush=True)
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

    # راهنما
    elif text == "!help" or text == "راهنما":
        print("[CMD] نمایش راهنما", flush=True)
        await update.reply(
            "دستورات ربات:\n"
            "• !search [متن] یا سرچ [متن] : جستجو و خواندن صوتی نتیجه\n"
            "• !play [نام آهنگ] یا پخش [نام آهنگ] : جستجو و پخش صوت"
        )


if __name__ == "__main__":
    print(f"ربات روبیکا با سشن '{SESSION_NAME}' در حال اجرا...", flush=True)
    app.run()
