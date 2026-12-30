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

LANGUAGES = [x.strip() for x in os.environ.get("LANGUAGES", "hi,en").lower().split(",")
             if x.strip() and x.strip() != "auto"] or ["hi", "en"]
ASR_WORKERS = max(1, int(os.environ.get("ASR_WORKERS", "2")))
BUILTIN_WORDS = os.environ.get("BUILTIN_WORDS", "true").lower() == "true"
BUILTIN_DIR = "badwords"
WORDS_FILE = os.environ.get("WORDS_FILE", "words.txt")
