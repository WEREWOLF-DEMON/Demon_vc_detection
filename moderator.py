"""VC ka kaam (assistant), chat mute aur mute notice (bot)."""
import asyncio
import time

from aiogram.types import ChatPermissions
from telethon import utils
from telethon.errors import UserAlreadyParticipantError, UserNotParticipantError
from telethon.tl.functions.channels import GetFullChannelRequest
from telethon.tl.functions.messages import ImportChatInviteRequest
from telethon.tl.functions.phone import (
    EditGroupCallParticipantRequest, GetGroupParticipantsRequest)

import ui

calls_cache, speakers, muted_at, warned, tasks = {}, {}, {}, {}, set()
_assistant = None
_connect_lock = asyncio.Lock()


async def ensure_connected(assistant):
    """Assistant ka connection toot gaya ho to dobara jodo."""
    async with _connect_lock:                # ek saath do baar connect na ho
        if assistant.is_connected():
            return
        print("Assistant disconnected hai, dobara connect kar raha hoon...")
        await assistant.connect()
        if await assistant.get_me() is None:
            await assistant.disconnect()
            raise RuntimeError("STRING_SESSION expire ho gayi, nayi banao.")
        calls_cache.clear()
        print("Assistant dobara connect ho gaya.")


def setup(assistant):
    global _assistant
    _assistant = assistant


def prefetch(chat_id, ssrc):
    """Bolna shuru hote hi speaker dhoond lo."""
    if _assistant is None or (chat_id, ssrc) in speakers:
        return
    task = asyncio.create_task(find_speaker(_assistant, chat_id, ssrc))
    tasks.add(task)
    task.add_done_callback(lambda t: (tasks.discard(t), t.exception()))


async def get_call(assistant, chat_id):
    saved = calls_cache.get(chat_id)
    if saved and time.monotonic() - saved[0] < 20:
        return saved[1]
    call = (await assistant(GetFullChannelRequest(chat_id))).full_chat.call
    if call:
        calls_cache[chat_id] = (time.monotonic(), call)
    return call


async def find_speaker(assistant, chat_id, ssrc):
    if (chat_id, ssrc) in speakers:
        return speakers[(chat_id, ssrc)]
    call = await get_call(assistant, chat_id)
    if not call:
        return None
    source = ssrc - 2**32 if ssrc >= 2**31 else ssrc
    res = await assistant(GetGroupParticipantsRequest(
        call=call, ids=[], sources=[source], offset="", limit=10))
    for p in res.participants:
        if p.source in (source, ssrc):
            speakers[(chat_id, ssrc)] = p
            return p
    return None


async def ensure_joined(bot, assistant, chat_id):
    """Assistant group mein nahi hai to bot ke invite link se lao."""
    try:
        await assistant.get_dialogs()
        await assistant.get_permissions(chat_id, "me")
        return
    except (ValueError, UserNotParticipantError):
        pass
    invite = await bot.create_chat_invite_link(chat_id, member_limit=1)
    code = invite.invite_link.rsplit("/", 1)[-1].lstrip("+")
    try:
        await assistant(ImportChatInviteRequest(code))
    except UserAlreadyParticipantError:
        pass
    await assistant.get_dialogs()


async def can_manage_vc(assistant, chat_id):
    p = await assistant.get_permissions(chat_id, "me")
    return p.is_creator or (p.is_admin and p.manage_call)


async def vc_mute(assistant, chat_id, peer, muted):
    await assistant(EditGroupCallParticipantRequest(
        call=await get_call(assistant, chat_id),
        participant=await assistant.get_input_entity(peer), muted=muted))


async def vc_unmute(assistant, chat_id, user_id):
    call = await get_call(assistant, chat_id)
    offset = ""
    while call:
        res = await assistant(GetGroupParticipantsRequest(
            call=call, ids=[], sources=[], offset=offset, limit=100))
        for p in res.participants:
            if utils.get_peer_id(p.peer) == user_id:
                await vc_mute(assistant, chat_id, p.peer, False)
                return True
        offset = res.next_offset
        if not offset or not res.participants:
            break
    return False


async def chat_mute(bot, chat_id, user_id):
    await bot.restrict_chat_member(
        chat_id, user_id, ChatPermissions(can_send_messages=False))


async def chat_unmute(bot, chat_id, user_id):
    chat = await bot.get_chat(chat_id)        # group ki default permissions
    await bot.restrict_chat_member(chat_id, user_id, chat.permissions)


async def notify(bot, chat_id, user_id, name, where):
    """where: v = voice chat, c = chat."""
    place = "Voice Chat" if where == "v" else "Chat"
    text = (f"{ui.e('mute')} <b>MUTED</b> ({place})\n\n"
            f"{ui.e('shield')} {ui.mention(user_id, name)} ko gaali dene "
            "par mute kiya gaya.\n<i>Sirf admin unmute kar sakte hain.</i>")
    await ui.send(
        bot.send_message, text, chat_id=chat_id,
        keys=lambda premium: ui.keyboard([ui.button(
            "Unmute", "bell", "success", premium,
            callback_data=f"um:{where}:{user_id}")]))


async def mute_speaker(bot, assistant, chat_id, ssrc, reason):
    """listener.py ise VC gaali par bulata hai."""
    p = await find_speaker(assistant, chat_id, ssrc)
    if not p or p.is_self:
        return
    user_id = utils.get_peer_id(p.peer)
    if user_id < 0:                      # channel banke bolne wala
        member_name, admin = "Channel", False
    else:
        member = await bot.get_chat_member(chat_id, user_id)
        member_name = member.user.full_name
        admin = member.status in ("creator", "administrator")
    if admin or time.monotonic() - muted_at.get((chat_id, user_id), -60) < 8:
        return
    if not await can_manage_vc(assistant, chat_id):
        if time.monotonic() - warned.get(chat_id, -600) >= 600:
            warned[chat_id] = time.monotonic()
            await bot.send_message(
                chat_id, "Gaali pakdi, par assistant ko admin banao aur "
                         "Manage Video Chats do.")
        return
    muted_at[(chat_id, user_id)] = time.monotonic()
    try:
        await vc_mute(assistant, chat_id, p.peer, True)
    except Exception:
        muted_at.pop((chat_id, user_id), None)
        calls_cache.pop(chat_id, None)
        raise
    await notify(bot, chat_id, user_id, member_name, "v")
