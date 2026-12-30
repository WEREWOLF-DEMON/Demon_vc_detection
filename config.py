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

STT_ENGINE = os.environ.get("STT_ENGINE", "local").strip().lower()  # local (default) ya g4f
G4F_PROVIDER = os.environ.get("G4F_PROVIDER", "Microsoft_Phi_4_Multimodal")
G4F_MODEL = os.environ.get("G4F_MODEL", "")
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")
LANGUAGE = os.environ.get("LANGUAGE_CODE", "hi").strip().lower()
if LANGUAGE == "auto" or "," in LANGUAGE:
    LANGUAGE = ""                          # Groq khud pehchanega
BUILTIN_WORDS = os.environ.get("BUILTIN_WORDS", "true").lower() == "true"
BUILTIN_DIR = "badwords"
WORDS_FILE = os.environ.get("WORDS_FILE", "words.txt")
