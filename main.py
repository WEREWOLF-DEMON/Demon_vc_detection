"""Bot yahin se shuru hota hai."""
import asyncio
import html
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from pytgcalls import PyTgCalls
from telethon import TelegramClient
from telethon.sessions import StringSession

import config
import db
import handlers
import listener
import moderator
import ui

# Telethon / PyTgCalls ki warning aur error logs mein dikhe
logging.basicConfig(level=logging.WARNING,
                    format="%(levelname)s %(name)s: %(message)s")


async def keep_connected(bot, assistant):
    """Har 15 second mein assistant ka connection check karo."""
    reported = False
    while True:
        await asyncio.sleep(15)
        try:
            await moderator.ensure_connected(assistant)
            reported = False
        except Exception as error:
            print("Assistant connect nahi hua:", repr(error))
            if not reported:                  # baar-baar message na bheje
                reported = True
                await handlers.log(bot, (
                    "<b>Assistant disconnect ho gaya</b>\n"
                    f"<code>{html.escape(repr(error))}</code>"))


async def main():
    await db.load()
    assistant = TelegramClient(
        StringSession(config.STRING_SESSION), config.API_ID, config.API_HASH,
        connection_retries=10, retry_delay=3)
    await assistant.connect()
    if not await assistant.is_user_authorized():
        raise SystemExit("STRING_SESSION galat ya expire hai (Telethon v1 chahiye).")
    await assistant.get_dialogs()

    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    me = await bot.me()
    calls = PyTgCalls(assistant)
    listener.register(calls)
    await calls.start()

    dispatcher = Dispatcher()
    dispatcher.include_router(handlers.router)

    helper = await assistant.get_me()
    await handlers.log(bot, (
        f"{ui.e('fire')} <b>Bot start ho gaya!</b>\n\n"
        f"Bot: @{me.username}\nBot ID: <code>{me.id}</code>\n\n"
        f"Assistant: {ui.mention(helper.id, helper.first_name)}\n"
        f"Assistant ID: <code>{helper.id}</code>"))
    if config.LOG_GROUP_ID:
        try:
            await assistant.send_message(config.LOG_GROUP_ID, "Assistant online ✅")
        except Exception as error:
            print("Assistant log group mein nahi hai:", error)

    tasks = [asyncio.create_task(listener.worker(bot, assistant)),
             asyncio.create_task(listener.silence_watcher()),
             asyncio.create_task(keep_connected(bot, assistant))]
    print(f"@{me.username} chalu hai.")
    try:
        await dispatcher.start_polling(bot, assistant=assistant, calls=calls)
    finally:
        for task in tasks:
            task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
