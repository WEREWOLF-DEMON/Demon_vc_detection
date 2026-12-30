"""Aawaz -> text (TinyASR) -> gaali check. Kai aawazein ek saath."""
import asyncio
import queue
from concurrent.futures import ThreadPoolExecutor

import words
from config import ASR_WORKERS, LANGUAGES
from tinyasr_engine import Engine

pool = ThreadPoolExecutor(max_workers=ASR_WORKERS)
engines = queue.Queue()              # har worker ka apna model
for _ in range(ASR_WORKERS):
    engines.put(Engine(LANGUAGES))


def check_sync(audio, busy):
    engine = engines.get()
    try:
        heard = []
        # bheed mein sirf pehli bhasha, taaki sabki baari aaye
        for lang in engine.langs[:1] if busy else engine.langs:
            text = engine.transcribe(audio, lang)
            if not text:
                continue
            heard.append(f"{lang}: {text}")
            word = words.match(text)
            if word:
                return " | ".join(heard), f"word list: {word}"
        return " | ".join(heard), None
    finally:
        engines.put(engine)


async def check(audio, busy=False):
    """Return (text, reason). Gaali nahi mili to reason None."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(pool, check_sync, audio, busy)
