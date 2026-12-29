"""Bot yahin se shuru hota hai."""
import asyncio

from pytgcalls import PyTgCalls
from telethon import TelegramClient
from telethon.sessions import StringSession

import commands
import config
import listener


async def main():
    assistant = TelegramClient(
        StringSession(config.STRING_SESSION), config.API_ID, config.API_HASH)
    await assistant.connect()
    if not await assistant.is_user_authorized():
        raise SystemExit("STRING_SESSION galat ya expire hai (Telethon v1 chahiye).")
    await assistant.get_dialogs()

    bot = TelegramClient(StringSession(), config.API_ID, config.API_HASH)
    await bot.start(bot_token=config.BOT_TOKEN)
    me = await bot.get_me()

    calls = PyTgCalls(assistant)
    commands.register(bot, assistant, calls, me.username)
    listener.register(calls)
    await calls.start()

    tasks = [
        asyncio.create_task(listener.worker(bot, assistant)),
        asyncio.create_task(listener.silence_watcher()),
    ]
    print(f"@{me.username} chalu hai.")
    try:
        await asyncio.gather(
            bot.run_until_disconnected(),
            assistant.run_until_disconnected())
    finally:
        for t in tasks:
            t.cancel()


if __name__ == "__main__":
    asyncio.run(main())
