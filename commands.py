"""Bot commands. Commands bot leta hai, VC ka kaam assistant karta hai."""
import os

from pytgcalls.types import AudioQuality, RecordStream
from telethon import Button, events

import moderator
import words
from config import OWNER_ID, WORDS_FILE

START = """**VC Moderator Bot**

Main voice chat mein gaali dene wale ko mute karta hoon.

/join - assistant ko VC mein bulao (owner)
/leave - VC chhodo (admin)
/unmute - user ke message par reply (admin)
/addword word1, word2 - words add (owner)
/delword word1, word2 - words hatao (owner)
/words - list text file mein (owner)
/status - assistant ki jaankari (admin)
/help - ye message"""

OWNER_ONLY = {"join", "addword", "delword", "words"}
ADMIN = {"leave", "unmute", "status"}


async def is_admin(bot, event):
    if event.sender_id in (OWNER_ID, event.chat_id):  # anonymous admin
        return True
    try:
        perms = await bot.get_permissions(event.chat_id, event.sender_id)
        return perms.is_admin
    except Exception:
        return False


def register(bot, assistant, calls, bot_username):
    pattern = r"(?s)^/(\w+)(?:@(\w+))?(?:\s+(.*))?$"

    @bot.on(events.NewMessage(incoming=True, pattern=pattern))
    async def handle(event):
        cmd, target, arg = event.pattern_match.groups()
        cmd, arg = cmd.lower(), (arg or "").strip()
        if target and target.lower() != bot_username.lower():
            return
        if cmd in ("start", "help"):
            await event.reply(START, buttons=[[Button.url(
                "Group mein add karo",
                f"https://t.me/{bot_username}?startgroup=true")]])
            return
        if cmd not in OWNER_ONLY | ADMIN:
            return
        if cmd in OWNER_ONLY:
            if event.sender_id != OWNER_ID:
                await event.reply("Ye command sirf owner ke liye hai.")
                return
        elif not await is_admin(bot, event):
            await event.reply("Ye command sirf admin ke liye hai.")
            return
        if cmd in ("join", "leave", "unmute", "status") and not event.is_group:
            await event.reply("Ye command group mein likho.")
            return
        try:
            if cmd == "join":
                await moderator.ensure_joined(bot, assistant, event.chat_id)
                if not await moderator.get_call(assistant, event.chat_id):
                    await event.reply("Pehle group mein VC start karo.")
                    return
                await calls.record(
                    event.chat_id, RecordStream(True, AudioQuality.LOW))
                await event.reply(
                    "Assistant VC mein aa gaya. Dhyan de: gaali rokne ke liye "
                    "VC ki aawaz automatic check ho rahi hai. Assistant ko "
                    "Manage Video Chats wala admin zaroor banao.")
            elif cmd == "leave":
                await calls.leave_call(event.chat_id)
                await event.reply("VC chhod diya.")
            elif cmd == "status":
                me = await assistant.get_me()
                await event.reply(f"Assistant: {me.first_name}\nID: {me.id}")
            elif cmd in ("addword", "delword"):
                if not arg:
                    await event.reply(f"Aise likho: /{cmd} word1, word2")
                    return
                done = words.add(arg) if cmd == "addword" else words.remove(arg)
                action = "add" if cmd == "addword" else "remove"
                await event.respond(
                    f"{len(done)} word {action} hue. Total: {len(words.words)}")
                if event.is_group:
                    await event.delete()
            elif cmd == "words":
                if not words.words:
                    await event.reply("List abhi khali hai.")
                    return
                words.save()
                try:
                    await bot.send_file(
                        OWNER_ID, os.path.abspath(WORDS_FILE),
                        caption=f"Total words: {len(words.words)}")
                except Exception:
                    await event.reply("Pehle bot ko private mein /start karo.")
                    return
                if event.is_group:
                    await event.reply("List private message mein bhej di.")
            elif cmd == "unmute":
                msg = await event.get_reply_message()
                if not msg:
                    await event.reply("Us user ke message par reply karo.")
                    return
                ok = await moderator.unmute_user(
                    assistant, event.chat_id, msg.sender_id)
                await event.reply(
                    "Unmute kar diya." if ok else "User VC mein nahi mila.")
        except Exception as e:
            await event.respond(f"Error: {e}")
