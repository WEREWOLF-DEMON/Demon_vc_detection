"""Stylish messages, colour buttons, premium emoji (na chale to normal)."""
import html
import re

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config import CHANNEL_URL, EMOJI, GROUP_URL

PLAIN = {"fire": "🔥", "shield": "🛡", "mic": "🎙", "mute": "🔇", "crown": "👑",
         "star": "✨", "bell": "🔔", "channel": "📢", "group": "👥",
         "help": "❓", "add": "➕"}


def e(name):
    """Text ke andar premium emoji."""
    if EMOJI.get(name):
        return f'<tg-emoji emoji-id="{EMOJI[name]}">{PLAIN[name]}</tg-emoji>'
    return PLAIN[name]


def mention(user_id, name):
    """Naam par click karne se profile khulti hai."""
    return f'<a href="tg://user?id={user_id}">{html.escape(name or "User")}</a>'


def button(text, icon, style, premium=True, **action):
    """style: primary (neela), success (hara), danger (laal)."""
    if premium and EMOJI.get(icon):
        return InlineKeyboardButton(
            text=text, style=style, icon_custom_emoji_id=EMOJI[icon], **action)
    return InlineKeyboardButton(text=f"{PLAIN[icon]} {text}", style=style, **action)


def keyboard(*rows):
    return InlineKeyboardMarkup(inline_keyboard=list(rows))


def start_keys(username, premium, help_button=True):
    rows = [[button("Add Me To Your Group", "add", "success", premium,
                    url=f"https://t.me/{username}?startgroup=true&admin="
                        "delete_messages+restrict_members+invite_users")],
            [button("Channel", "channel", "primary", premium, url=CHANNEL_URL),
             button("Group", "group", "primary", premium, url=GROUP_URL)]]
    if help_button:
        rows.append([button("Help", "help", "danger", premium, callback_data="help")])
    return keyboard(*rows)


def strip_premium(text):
    return re.sub(r"<tg-emoji[^>]*>(.*?)</tg-emoji>", r"\1", text)


async def send(method, text, keys=None, field="text", **kwargs):
    """Premium emoji reject ho to normal emoji ke saath dobara bhejo.

    keys: function(premium) -> keyboard
    """
    try:
        return await method(**{field: text},
                            reply_markup=keys(True) if keys else None, **kwargs)
    except TelegramBadRequest as error:
        print("Premium style fail, normal bhej raha hoon:", error)
        return await method(**{field: strip_premium(text)},
                            reply_markup=keys(False) if keys else None, **kwargs)


def welcome(user):
    return (f"{e('fire')} <b>GALI GUARD BOT</b> {e('fire')}\n\n"
            f"Namaste {user} {e('star')}\n"
            f"<blockquote>{e('mic')} Voice chat mein gaali = turant mute\n"
            f"{e('mute')} Chat mein gaali = message delete + mute\n"
            f"{e('shield')} Hindi, Hinglish aur English</blockquote>\n"
            f"{e('crown')} Mujhe group mein admin banao aur chain se raho.")


def added_text(title):
    return (f"{e('bell')} <b>Thanks for adding me!</b>\n\n"
            f"{e('shield')} <b>{html.escape(title)}</b> ab meri nigrani mein hai.\n"
            "<blockquote>1. Mujhe admin banao: Delete Messages, Ban Users, "
            "Invite Users\n2. VC start karke admin /join likhe</blockquote>")


def help_text():
    return (f"{e('help')} <b>Commands</b>\n\n"
            "<b>Group admin</b>\n"
            "/join - assistant VC mein aaye\n"
            "/leave - VC chhode\n"
            "/unmute - kisi ke message par reply karke\n\n"
            "<blockquote>Chat mein gaali par mute apne aap hota hai. "
            "Admin ko mute nahi kiya jaata.</blockquote>")
