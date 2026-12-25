os.path.join(TEMP_DIR, "track")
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
