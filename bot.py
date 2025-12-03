# bot.py (Replit-optimized)

import os
import asyncio
import yt_dlp
from pathlib import Path
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from keep_alive import keep_alive

# ---------- ENV SETUP ---------- #

API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID"))

COOKIES = os.getenv("COOKIES_FILE_PATH", "youtube_cookies.txt")
DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)

MAX_FILE_SIZE = 1500 * 1024 * 1024


# ---------- WHITELIST ---------- #

WHITELIST_FILE = Path("whitelist.txt")
if not WHITELIST_FILE.exists():
    WHITELIST_FILE.write_text(str(OWNER_ID))

def load_users():
    return {int(x) for x in WHITELIST_FILE.read_text().split()}

def save_users(s):
    WHITELIST_FILE.write_text("\n".join([str(x) for x in s]))

def allowed(uid):
    return uid in load_users()


# ---------- KEYBOARD ---------- #

def qkbd():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("360p", "q_360p"), InlineKeyboardButton("480p", "q_480p")],
        [InlineKeyboardButton("720p", "q_720p"), InlineKeyboardButton("1080p", "q_1080p")]
    ])


def fmt(q):
    return {
        "360p": "bestvideo[height<=360]+bestaudio/best",
        "480p": "bestvideo[height<=480]+bestaudio/best",
        "720p": "bestvideo[height<=720]+bestaudio/best",
        "1080p": "bestvideo[height<=1080]+bestaudio/best",
    }.get(q, "bestvideo+bestaudio/best")


# ---------- SYNC DOWNLOAD ---------- #

def dl_sync(url, q):
    out = str(DOWNLOAD_DIR)
    opts = {
        "format": fmt(q),
        "merge_output_format": "mp4",
        "outtmpl": f"{out}/%(title)s.%(ext)s",
        "cookies": COOKIES if Path(COOKIES).exists() else None,
        "quiet": True,
        "noplaylist": True
    }

    opts = {k: v for k, v in opts.items() if v}

    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
        fp = y.prepare_filename(info)

        mp4 = str(Path(fp).with_suffix(".mp4"))
        if Path(mp4).exists():
            fp = mp4
    return fp, info.get("title"), info.get("thumbnail")


async def download(url, quality):
    file, title, thumb = await asyncio.to_thread(dl_sync, url, quality)
    if Path(file).stat().st_size > MAX_FILE_SIZE:
        Path(file).unlink(missing_ok=True)
        raise Exception("File too large (>1.5GB)")
    return file, title, thumb


# ---------- BOT INITIALIZE ---------- #

bot = Client("ytbot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)


# ---------- CALLBACK ---------- #

@bot.on_callback_query()
async def cb(_, q):
    await q.answer()


# ---------- START ---------- #

@bot.on_message(filters.command("start"))
async def start(c, m):
    if not allowed(m.from_user.id):
        return await m.reply("🚫 Access Restricted")

    txt = (
        "👋 **YouTube Downloader Bot**\n\n"
        "/ytvid — Download single video\n"
        "/ytpl — Download playlist\n\n"
        "**Created by @BLACKRHINO360**"
    )
    await m.reply(txt)


@bot.on_message(filters.command("help"))
async def help(c, m):
    if not allowed(m.from_user.id):
        return await m.reply("🚫 Access Restricted")

    txt = (
        "**📘 Commands:**\n"
        "/ytvid — single video\n"
        "/ytpl — playlist\n"
        "/adduser <id>\n"
        "/removeuser <id>\n"
        "/listusers\n\n"
        "**Created by @BLACKRHINO360**"
    )
    await m.reply(txt)


# ---------- ADD USER ---------- #

@bot.on_message(filters.command("adduser"))
async def adduser(_, m):
    if m.from_user.id != OWNER_ID:
        return await m.reply("❌ Owner only")

    parts = m.text.split()
    if len(parts) < 2:
        return await m.reply("Usage: /adduser <id>")

    uid = int(parts[1])
    users = load_users()
    users.add(uid)
    save_users(users)
    await m.reply(f"✅ User `{uid}` added")


@bot.on_message(filters.command("removeuser"))
async def rmuser(_, m):
    if m.from_user.id != OWNER_ID:
        return await m.reply("❌ Owner only")

    parts = m.text.split()
    if len(parts) < 2:
        return await m.reply("Usage: /removeuser <id>")

    uid = int(parts[1])
    users = load_users()
    users.discard(uid)
    save_users(users)
    await m.reply(f"🗑 User `{uid}` removed")


@bot.on_message(filters.command("listusers"))
async def lst(_, m):
    if m.from_user.id != OWNER_ID:
        return await m.reply("❌ Owner only")

    users = load_users()
    await m.reply("Allowed:\n" + "\n".join([f"`{x}`" for x in users]))


# ---------- YTVID ---------- #

@bot.on_message(filters.command("ytvid"))
async def ytvid(_, m):
    if not allowed(m.from_user.id):
        return await m.reply("🚫 Access Restricted")

    await m.reply("🎬 Send video link:")
    link = await bot.listen(m.chat.id)
    url = link.text.strip()

    await m.reply("🎚 Quality:", reply_markup=qkbd())
    cb = await bot.listen(m.chat.id)
    q = cb.data.replace("q_", "")

    msg = await m.reply("⏳Downloading...")

    try:
        file, title, thumb = await download(url, q)
        await bot.send_video(m.chat.id, video=file, caption=f"{title}\nQuality: {q}", thumb=thumb)
    except Exception as e:
        await msg.edit(f"❌ Error: {e}")
        return
    finally:
        Path(file).unlink(missing_ok=True)

    await msg.delete()


# ---------- YTPL ---------- #

@bot.on_message(filters.command("ytpl"))
async def ytpl(_, m):
    if not allowed(m.from_user.id):
        return await m.reply("🚫 Access Restricted")

    await m.reply("📃 Send playlist link:")
    link = await bot.listen(m.chat.id)
    url = link.text.strip()

    await m.reply("🎚 Quality:", reply_markup=qkbd())
    cb = await bot.listen(m.chat.id)
    q = cb.data.replace("q_", "")

    await m.reply("⏳ Fetching playlist...")

    opts = {"quiet": True, "extract_flat": True, "yes_playlist": True}
    with yt_dlp.YoutubeDL(opts) as y:
        data = y.extract_info(url, download=False)

    entries = data.get("entries", [])

    await m.reply(f"Playlist: {data.get('title')}\nTotal Videos: {len(entries)}")

    for i, v in enumerate(entries, 1):
        vurl = f"https://www.youtube.com/watch?v={v['id']}"
        status = await m.reply(f"📥 {i}/{len(entries)}: {v['title']}")

        try:
            file, title, thumb = await download(vurl, q)
            await bot.send_video(m.chat.id, video=file, caption=f"{title}", thumb=thumb)
            Path(file).unlink(missing_ok=True)
            await status.delete()
        except Exception as e:
            await status.edit(f"❌ Error: {e}")


# ---------- RUN ---------- #

keep_alive()
bot.run()
