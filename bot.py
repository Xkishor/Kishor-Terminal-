import asyncio, os, shlex, signal, tempfile
from pathlib import Path
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from web import start_web

TOKEN = os.environ["BOT_TOKEN"]
OWNER_IDS = [int(x) for x in os.environ["OWNER_ID"].split(",") if x.strip()]
TIMEOUT = int(os.getenv("TIMEOUT", "120"))
cwd = Path.home()
running = set()


async def shell(command):
    """Run a command in the current folder and remember any cd."""
    global cwd
    env = {k: v for k, v in os.environ.items() if k not in ("BOT_TOKEN", "WEB_PASSWORD")}
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as out:
        state = Path(tmp) / "cwd"
        script = f"trap 'pwd > {shlex.quote(str(state))}' EXIT\n{command}"
        proc = await asyncio.create_subprocess_exec(
            "bash", "-c", script, cwd=cwd, env=env, stdin=asyncio.subprocess.DEVNULL,
            stdout=out, stderr=out, start_new_session=True)
        running.add(proc)
        note = ""
        try:
            await asyncio.wait_for(proc.wait(), TIMEOUT)
        except asyncio.TimeoutError:
            os.killpg(proc.pid, signal.SIGKILL)
            await proc.wait()
            note = "\n[সময় শেষ]"
        finally:
            running.discard(proc)
        if state.exists():
            new = Path(state.read_text().rstrip("\n"))
            if new.is_dir():
                cwd = new
        out.seek(max(0, out.seek(0, 2) - 12000))
        return (out.read().decode(errors="replace")[-3500:] or "(কোনো আউটপুট নেই)") + note


async def run(update, context):
    result = await shell(update.message.text)
    await update.message.reply_text(f"{result}\n\n📁 {cwd}")


async def start(update, context):
    await update.message.reply_text(
        "কমান্ড লিখে পাঠান।\n/get ফাইলের_নাম — ডাউনলোড\n/stop — চলমান কমান্ড বন্ধ\n"
        "ফাইল পাঠালে বর্তমান ফোল্ডারে সেভ হবে।")


def stop_all():
    for proc in list(running):
        if proc.returncode is None:
            os.killpg(proc.pid, signal.SIGKILL)


async def stop(update, context):
    stop_all()
    await update.message.reply_text("বন্ধ করা হলো")


async def get(update, context):
    parts = update.message.text.split(maxsplit=1)
    path = cwd / parts[1] if len(parts) == 2 else None
    if not path or not path.is_file():
        await update.message.reply_text("ফাইল পাওয়া যায়নি। যেমন: /get app.py")
        return
    await update.message.reply_document(path)


async def upload(update, context):
    doc = update.message.document
    path = cwd / Path(doc.file_name or "file").name
    file = await doc.get_file()
    await file.download_to_drive(path)
    await update.message.reply_text(f"সেভ হলো: {path}")


async def post_init(app):
    if os.getenv("PORT"):
        try:
            app.bot_data["web"] = await start_web(
                int(os.environ["PORT"]), os.getenv("WEB_PASSWORD", ""), shell, stop_all, lambda: cwd)
        except OSError:
            print("PORT ব্যস্ত, ওয়েব পেজ ছাড়াই চলছে")


def main():
    app = Application.builder().token(TOKEN).concurrent_updates(True).post_init(post_init).build()
    owner = filters.User(OWNER_IDS) & filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE
    app.add_handler(CommandHandler("start", start, owner))
    app.add_handler(CommandHandler("stop", stop, owner))
    app.add_handler(CommandHandler("get", get, owner))
    app.add_handler(MessageHandler(owner & filters.Document.ALL, upload))
    app.add_handler(MessageHandler(owner & filters.TEXT & ~filters.COMMAND, run))
    app.run_polling()


if __name__ == "__main__":
    main()
