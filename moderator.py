"""Telegram VC mein participant ko mute / unmute karna."""
import time

from telethon import Button, utils
from telethon.errors import UserAlreadyParticipantError, UserNotParticipantError
from telethon.tl.functions.channels import GetFullChannelRequest
from telethon.tl.functions.phone import (
    EditGroupCallParticipantRequest,
    GetGroupParticipantsRequest,
)
from telethon.tl.functions.messages import (
    ExportChatInviteRequest,
    ImportChatInviteRequest,
)

from config import OWNER_ID

warned = {}  # chat_id -> pichli warning ka time


async def get_call(client, chat_id):
    full = await client(GetFullChannelRequest(chat_id))
    return full.full_chat.call  # VC band ho to None


async def find_speaker(client, chat_id, ssrc):
    """Audio ID (ssrc) se pata karo kaun bol raha hai."""
    call = await get_call(client, chat_id)
    if not call:
        return None
    source = ssrc - 2**32 if ssrc >= 2**31 else ssrc  # signed int32
    res = await client(GetGroupParticipantsRequest(
        call=call, ids=[], sources=[source], offset="", limit=10))
    for p in res.participants:
        if p.source in (source, ssrc):
            return p
    return None


async def ensure_joined(bot, assistant, chat_id):
    """Assistant group mein nahi hai to bot ke invite link se add karo."""
    try:
        await assistant.get_dialogs()
        await assistant.get_permissions(chat_id, "me")
        return
    except (ValueError, UserNotParticipantError):
        pass
    invite = await bot(ExportChatInviteRequest(peer=chat_id))
    code = invite.link.rsplit("/", 1)[-1].lstrip("+")
    try:
        await assistant(ImportChatInviteRequest(code))
    except UserAlreadyParticipantError:
        pass
    await assistant.get_dialogs()


async def can_manage_vc(assistant, chat_id):
    """Iske bina Telegram sabke liye mute nahi karne deta."""
    try:
        perms = await assistant.get_permissions(chat_id, "me")
    except Exception as e:
        print("Permission check fail:", repr(e))
        return False
    return bool(perms.is_creator or (perms.is_admin and perms.manage_call))


async def set_mute(assistant, chat_id, peer, muted):
    """
    FIX: participant ko InputPeer mein convert karo.
    p.peer ek Peer object hai, InputPeer nahi.
    Pehle user_id nikalo, phir get_input_entity(user_id) call karo.
    """
    call = await get_call(assistant, chat_id)
    if not call:
        print(f"[{chat_id}] VC active nahi hai, mute nahi ho sakta")
        return False

    # Peer object se user_id nikalo
    try:
        user_id = utils.get_peer_id(peer)
    except Exception as e:
        print(f"[{chat_id}] peer se user_id nikalne mein fail: {repr(e)}")
        return False

    # user_id se InputPeer resolve karo (Peer object seedhe mat pass karo)
    try:
        input_peer = await assistant.get_input_entity(user_id)
    except Exception as e:
        print(f"[{chat_id}] InputPeer resolve fail (user_id={user_id}): {repr(e)}")
        return False

    try:
        await assistant(EditGroupCallParticipantRequest(
            call=call,
            participant=input_peer,  # InputPeer pass karo
            muted=muted,
        ))
        return True
    except Exception as e:
        print(f"[{chat_id}] Mute API fail (user_id={user_id}): {repr(e)}")
        return False


async def unmute_user(assistant, chat_id, user_id):
    call = await get_call(assistant, chat_id)
    if not call:
        return False
    offset = ""
    while True:
        res = await assistant(GetGroupParticipantsRequest(
            call=call, ids=[], sources=[], offset=offset, limit=100))
        for p in res.participants:
            if utils.get_peer_id(p.peer) == user_id:
                return await set_mute(assistant, chat_id, p.peer, False)
        offset = res.next_offset
        if not offset or not res.participants:
            return False


async def mute_speaker(bot, assistant, chat_id, ssrc, reason):
    p = await find_speaker(assistant, chat_id, ssrc)
    if not p:
        print(f"[{chat_id}] ssrc {ssrc} ka user nahi mila, mute nahi hua")
        return
    if p.muted:
        return
    user_id = utils.get_peer_id(p.peer)
    if p.is_self or user_id == OWNER_ID:
        print(f"[{chat_id}] owner/assistant ko mute nahi karta")
        return
    if not await can_manage_vc(assistant, chat_id):
        print(f"[{chat_id}] assistant ke paas Manage Video Chats right nahi hai")
        if time.monotonic() - warned.get(chat_id, -600) >= 600:
            warned[chat_id] = time.monotonic()
            await bot.send_message(
                chat_id,
                "Gaali pakdi, par mute nahi kar sakta. Assistant ko admin banao "
                "aur Manage Video Chats right do.")
        return

    ok = await set_mute(assistant, chat_id, p.peer, True)
    if not ok:
        print(f"[{chat_id}] mute API call fail hua, user {user_id}")
        return

    print(f"[{chat_id}] {user_id} ko mute kiya")
    await bot.send_message(
        chat_id,
        f'<a href="tg://user?id={user_id}">User</a> ko VC mein mute kiya '
        f"({reason.split(':')[0]}). Admin neeche button se unmute kar sakte hain.",
        parse_mode="html",
        buttons=[[Button.inline("Unmute", f"unmute:{user_id}".encode())]],
    )
