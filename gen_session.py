"""Optional: string session banane ke liye PC par chalao. Heroku ise use nahi karta."""
from telethon.sessions import StringSession
from telethon.sync import TelegramClient

api_id = int(input("API_ID: "))
api_hash = input("API_HASH: ")
with TelegramClient(StringSession(), api_id, api_hash) as client:
    print("\nSTRING_SESSION (kisi ko mat dikhana):\n")
    print(client.session.save())
