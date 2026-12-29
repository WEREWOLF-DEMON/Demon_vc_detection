"""Telegram VC mein participant ko mute / unmute karna."""
from telethon import utils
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


async def set_mute(assistant, chat_id, peer, muted):
    call = await get_call(assistant, chat_id)
    await assistant(EditGroupCallParticipantRequest(
        call=call,
        participant=await assistant.get_input_entity(peer),
        muted=muted,
    ))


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
                await set_mute(assistant, chat_id, p.peer, False)
                return True
        offset = res.next_offset
        if not offset or not res.participants:
            return False


async def mute_speaker(bot, assistant, chat_id, ssrc, reason):
    p = await find_speaker(assistant, chat_id, ssrc)
    if not p or p.muted:
        return
    user_id = utils.get_peer_id(p.peer)
    if p.is_self or user_id == OWNER_ID:
        return
    await set_mute(assistant, chat_id, p.peer, True)
    await bot.send_message(
        chat_id,
        f'<a href="tg://user?id={user_id}">User</a> ko VC mein mute kiya '
        f"({reason.split(':')[0]}). Admin reply karke /unmute kar sakte hain.",
        parse_mode="html",
    )
