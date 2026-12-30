"""Saare commands, buttons, chat guard aur broadcast."""
import asyncio
import html

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BufferedInputFile, CallbackQuery, ChatMemberUpdated, FSInputFile, Message)
from pytgcalls.types import AudioQuality, RecordStream

import db
import moderator
import ui
import words
from config import LOG_GROUP_ID, OWNER_ID, START_STICKER, START_VIDEO

router = Router()
GROUP = F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP})
OWNER = F.from_user.id == OWNER_ID      # doosron ko jawab bhi nahi milta
ADMINS = ("creator", "administrator")


async def log(bot, text):
    if not LOG_GROUP_ID:
        return
    try:
        await ui.send(bot.send_message, text, chat_id=LOG_GROUP_ID)
    except Exception as error:
        print("Log group error:", error)


async def is_admin(bot, message: Message):
    if message.sender_chat and message.sender_chat.id == message.chat.id:
        return True                       # anonymous admin
    if message.from_user.id == OWNER_ID:
        return True
    member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    return member.status in ADMINS


async def video(bot, chat_id, caption, keys):
    try:
        await ui.send(bot.send_video, caption, keys, field="caption",
                      chat_id=chat_id, video=START_VIDEO)
    except Exception as error:            # video link na chale to text
        print("Video error:", error)
        await ui.send(bot.send_message, caption, keys, chat_id=chat_id)


# ---------------- START / HELP / ADD ----------------
@router.message(CommandStart())
async def start(message: Message, bot: Bot):
    user = message.from_user
    if not user:
        return
    me = await bot.me()
    if START_STICKER:
        try:
            import os
            sticker = (FSInputFile(START_STICKER)
                       if os.path.isfile(START_STICKER) else START_STICKER)
            await bot.send_sticker(message.chat.id, sticker)
        except Exception as error:
            print("Sticker error:", error)
    await video(bot, message.chat.id,
                ui.welcome(ui.mention(user.id, user.full_name)),
                lambda p: ui.start_keys(me.username, p))
    if message.chat.type == ChatType.PRIVATE:
        await db.save("users", user.id, user.full_name)
    await log(bot, f"{ui.e('star')} <b>Bot start</b>\n"
                   f"User: {ui.mention(user.id, user.full_name)}\n"
                   f"ID: <code>{user.id}</code>\n"
                   f"Username: @{user.username or 'nahi hai'}")


@router.message(Command("help"))
async def help_command(message: Message):
    await ui.send(message.reply, ui.help_text())


@router.callback_query(F.data == "help")
async def help_button(query: CallbackQuery):
    await ui.send(query.message.reply, ui.help_text())
    await query.answer()


@router.my_chat_member(GROUP)
async def membership(event: ChatMemberUpdated, bot: Bot):
    chat = event.chat
    was_out = event.old_chat_member.status in ("left", "kicked")
    is_out = event.new_chat_member.status in ("left", "kicked")
    if is_out:
        await db.delete("chats", chat.id)
        return
    await db.save("chats", chat.id, chat.title)
    if not was_out:
        return
    me = await bot.me()
    await video(bot, chat.id, ui.added_text(chat.title),
                lambda p: ui.start_keys(me.username, p, help_button=False))
    members = await bot.get_chat_member_count(chat.id)
    adder = event.from_user
    await log(bot, f"{ui.e('add')} <b>Naye group mein add hua</b>\n"
                   f"Group: {html.escape(chat.title)}\n"
                   f"ID: <code>{chat.id}</code>\nMembers: <b>{members}</b>\n"
                   f"Link: @{chat.username or 'private'}\n"
                   f"Add kiya: {ui.mention(adder.id, adder.full_name)}")


# ---------------- VC (sirf admin) ----------------
@router.message(Command("join"), GROUP)
async def join(message: Message, bot: Bot, assistant, calls):
    if not await is_admin(bot, message):
        return
    chat_id = message.chat.id
    try:
        await moderator.ensure_connected(assistant)
        await moderator.ensure_joined(bot, assistant, chat_id)
        if not await moderator.can_manage_vc(assistant, chat_id):
            me = await assistant.get_me()
            name = f"@{me.username}" if me.username else me.first_name
            await ui.send(message.reply, (
                f"{ui.e('crown')} <b>Assistant ko admin banao</b>\n\n"
                f"Account: {ui.mention(me.id, name)}\n"
                f"ID: <code>{me.id}</code>\n\n"
                "<blockquote>Permissions:\n✅ Manage Video Chats (zaroori)\n"
                "✅ Invite Users via Link</blockquote>\n"
                "Admin banane ke baad dobara /join likho."))
            return
        if not await moderator.get_call(assistant, chat_id):
            await message.reply("Pehle group mein voice chat / live stream start karo.")
            return
        await calls.record(chat_id, RecordStream(True, AudioQuality.LOW))
        await ui.send(message.reply, (
            f"{ui.e('mic')} <b>VC Guard chalu!</b>\n"
            "Dhyan de: gaali rokne ke liye VC ki aawaz automatic check ho rahi hai."))
    except Exception as error:
        print("Join error:", repr(error))
        await message.reply(f"Join nahi hua: {html.escape(str(error))}")


@router.message(Command("leave"), GROUP)
async def leave(message: Message, bot: Bot, assistant, calls):
    if not await is_admin(bot, message):
        return
    try:
        await moderator.ensure_connected(assistant)
        await calls.leave_call(message.chat.id)
        await message.reply("VC chhod diya.")
    except Exception as error:
        await message.reply(f"Error: {html.escape(str(error))}")


# ---------------- UNMUTE ----------------
async def unmute_user(bot, assistant, chat_id, user_id, where):
    if where == "c":
        await moderator.chat_unmute(bot, chat_id, user_id)
        return True
    return await moderator.vc_unmute(assistant, chat_id, user_id)


@router.callback_query(F.data.startswith("um:"))
async def unmute_button(query: CallbackQuery, bot: Bot, assistant):
    chat_id = query.message.chat.id
    member = await bot.get_chat_member(chat_id, query.from_user.id)
    if member.status not in ADMINS and query.from_user.id != OWNER_ID:
        await query.answer("Sirf admin unmute kar sakte hain!", show_alert=True)
        return
    _, where, user_id = query.data.split(":")
    try:
        if not await unmute_user(bot, assistant, chat_id, int(user_id), where):
            await query.answer("User abhi VC mein nahi hai.", show_alert=True)
            return
    except Exception as error:
        await query.answer(f"Error: {error}"[:190], show_alert=True)
        return
    await query.answer("Unmute ho gaya")
    await query.message.edit_text(
        f"✅ Unmute kiya: {ui.mention(query.from_user.id, query.from_user.full_name)}")


@router.message(Command("unmute"), GROUP)
async def unmute_command(message: Message, bot: Bot, assistant):
    if not await is_admin(bot, message):
        return
    target = message.reply_to_message
    if not target or not target.from_user:
        await message.reply("Us user ke message par reply karke /unmute likho.")
        return
    results = []
    for where in ("c", "v"):
        try:
            if await unmute_user(bot, assistant, message.chat.id,
                                 target.from_user.id, where):
                results.append("chat" if where == "c" else "VC")
        except Exception as error:
            print("Unmute:", error)
    await message.reply(f"Unmute: {', '.join(results) or 'nahi ho paya'}")


# ---------------- OWNER: WORDS ----------------
async def hide(message: Message):
    try:
        await message.delete()
    except Exception:
        pass


@router.message(Command("addword", "delword"), OWNER)
async def edit_words(message: Message, command: CommandObject, bot: Bot):
    if not command.args:
        await message.answer(f"Aise likho: /{command.command} word1, word2")
        return
    add = command.command == "addword"
    done = await (db.add_words if add else db.remove_words)(command.args)
    await hide(message)                    # gaali chat mein na dikhe
    await bot.send_message(
        OWNER_ID if message.chat.type != ChatType.PRIVATE else message.chat.id,
        f"{len(done)} word {'add' if add else 'remove'} hue. Total: {len(words.words)}")


@router.message(Command("words"), OWNER)
async def word_list(message: Message, bot: Bot):
    if not words.words:
        await bot.send_message(OWNER_ID, "List abhi khali hai.")
        return
    data = "\n".join(sorted(words.words)).encode()
    await bot.send_document(OWNER_ID, BufferedInputFile(data, "words.txt"),
                            caption=f"Total: {len(words.words)}")


# ---------------- OWNER: TOOLS ----------------
@router.message(Command("stats"), OWNER)
async def stats(message: Message):
    await message.reply(f"Users: {await db.count('users')}\n"
                        f"Groups: {await db.count('chats')}\n"
                        f"Custom words: {len(words.words)}")


@router.message(Command("emojiid"), OWNER)
async def emoji_id(message: Message):
    source = message.reply_to_message or message
    found = [f"<code>{x.custom_emoji_id}</code>"
             for x in (source.entities or source.caption_entities or [])
             if x.type == "custom_emoji"]
    if source.sticker and source.sticker.custom_emoji_id:
        found.append(f"<code>{source.sticker.custom_emoji_id}</code>")
    await message.reply("\n".join(found) or "Premium emoji wale message par reply karo.")


@router.message(Command("stickerid"), OWNER)
async def sticker_id(message: Message):
    source = message.reply_to_message
    if source and source.sticker:
        await message.reply(f"<code>{source.sticker.file_id}</code>")
    else:
        await message.reply("Kisi sticker par reply karo.")


async def copy_to(bot, chat_id, source):
    """Message jaisa hai waisa hi: formatting, media aur buttons."""
    for _ in range(3):
        try:
            await bot.copy_message(
                chat_id, source.chat.id, source.message_id,
                reply_markup=source.reply_markup)
            return True
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after + 1)
        except TelegramForbiddenError:
            await db.delete("chats" if chat_id < 0 else "users", chat_id)
            return False
        except Exception as error:
            print("Broadcast", chat_id, error)
            return False
    return False


@router.message(Command("broadcast"), OWNER)
async def broadcast(message: Message, command: CommandObject, bot: Bot):
    source = message.reply_to_message
    if not source:
        await message.reply("Message par reply karke /broadcast ya /broadcast -user likho.")
        return
    targets = await db.ids("chats")
    if (command.args or "").strip() == "-user":
        targets += await db.ids("users")
    status = await message.reply(f"Broadcast shuru: {len(targets)} jagah...")
    sent = 0
    for chat_id in targets:
        sent += await copy_to(bot, chat_id, source)
        await asyncio.sleep(0.05)
    await status.edit_text(f"Broadcast khatam.\nGaya: {sent}\nFail: {len(targets) - sent}")


# ---------------- CHAT GUARD (sabse aakhir mein) ----------------
@router.message(GROUP)
@router.edited_message(GROUP)
async def guard(message: Message, bot: Bot):
    await db.save("chats", message.chat.id, message.chat.title)
    text = message.text or message.caption
    user = message.from_user
    if not text or not user or user.is_bot or message.sender_chat:
        return
    if not words.match(text) or await is_admin(bot, message):
        return
    await hide(message)
    try:
        await moderator.chat_mute(bot, message.chat.id, user.id)
    except Exception as error:
        print("Chat mute fail (bot ko Ban Users right do):", error)
        return
    await moderator.notify(bot, message.chat.id, user.id, user.full_name, "c")
