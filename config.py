"""Saari details Heroku ke Config Vars se aati hain. Yahan kuch mat likho."""
import os
import sys


def need(name):
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Config var {name} khali hai. Heroku Settings mein bharo.")
    return value


API_ID = int(need("API_ID"))
API_HASH = need("API_HASH")
BOT_TOKEN = need("BOT_TOKEN")
OWNER_ID = int(need("OWNER_ID"))
# Copy-paste mein aaye quotes / space / nayi line hata do
STRING_SESSION = "".join(need("STRING_SESSION").split()).strip("\"'")   # Telethon v1 wali
DATABASE_URL = os.environ.get("DATABASE_URL", "")

WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")
LANGUAGE = os.environ.get("LANGUAGE_CODE", "auto").strip().lower()  # auto ya hi, en, ur...
BUILTIN_WORDS = os.environ.get("BUILTIN_WORDS", "true").lower() == "true"
BUILTIN_DIR = "badwords"
USE_MODEL = os.environ.get("USE_MODEL", "false").lower() == "true"
ABUSE_MODEL = os.environ.get(
    "ABUSE_MODEL", "Hate-speech-CNERG/indic-abusive-allInOne-MuRIL")
MODEL_LIMIT = float(os.environ.get("MODEL_LIMIT", "0.85"))
WORDS_FILE = "words.txt"

ASR_ENGINE = os.environ.get("ASR_ENGINE", "tinyasr").strip().lower()  # tinyasr ya whisper
ASR_DIR = "asr"
ASR_THREADS = int(os.environ.get("ASR_THREADS", "2"))
MAX_PACKS = max(1, int(os.environ.get("MAX_PACKS", "6")))  # har pack ~46 MB RAM
