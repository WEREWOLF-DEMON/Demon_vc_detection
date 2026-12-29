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
STRING_SESSION = need("STRING_SESSION")   # Telethon v1 wali
DATABASE_URL = os.environ.get("DATABASE_URL", "")

WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "tiny")
USE_MODEL = os.environ.get("USE_MODEL", "false").lower() == "true"
ABUSE_MODEL = "Hate-speech-CNERG/indic-abusive-allInOne-MuRIL"
MODEL_LIMIT = float(os.environ.get("MODEL_LIMIT", "0.85"))
WORDS_FILE = "words.txt"
