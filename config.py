"""CONFIG: secrets Heroku Config Vars se, design ki cheezein yahin badlo."""
import os
import sys


def env(name, default=""):
    return os.environ.get(name, "").strip() or default


def need(name):
    value = env(name)
    if not value:
        sys.exit(f"Config var {name} khali hai. Heroku Settings mein bharo.")
    return value


API_ID = int(need("API_ID"))
API_HASH = need("API_HASH")
BOT_TOKEN = need("BOT_TOKEN")
OWNER_ID = int(need("OWNER_ID"))
STRING_SESSION = "".join(need("STRING_SESSION").split()).strip("\"'")  # Telethon v1
MONGO_URL = need("MONGO_URL")              # mongodb+srv://...
LOG_GROUP_ID = int(env("LOG_GROUP_ID", "0"))

# ---------------- LINKS / MEDIA ----------------
CHANNEL_URL = env("CHANNEL_URL", "https://t.me/WerewolfDemonUpdate")   # apna channel
GROUP_URL = env("GROUP_URL", "https://t.me/DemonxWorld")       # apna group
START_VIDEO = env("START_VIDEO", "https://files.catbox.moe/34ja05.mp4")
# Sticker: file_id (/stickerid se), .webp/.tgs link, ya file ka path. Khali = nahi
START_STICKER = env("START_STICKER", "")

# ---------- PREMIUM EMOJI ID (/emojiid se nikalo) ----------
# Bot owner ke paas Telegram Premium hona chahiye. Khali = normal emoji.
EMOJI = {name: env(f"EMOJI_{name.upper()}", "") for name in (
    "fire", "shield", "mic", "mute", "crown", "star", "bell", "channel",
    "group", "help", "add")}

# ---------------- SPEECH ----------------
LANGUAGES = [x.strip() for x in env("LANGUAGES", "hi,en").lower().split(",")
             if x.strip() and x.strip() != "auto"] or ["hi", "en"]
ASR_WORKERS = max(1, int(env("ASR_WORKERS", "2")))
BUILTIN_WORDS = env("BUILTIN_WORDS", "true").lower() == "true"
BUILTIN_DIR = "badwords"
