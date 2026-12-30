"""Aawaz -> text (local Whisper) -> gaali check."""
import asyncio
from concurrent.futures import ThreadPoolExecutor

from faster_whisper import WhisperModel

import words
from config import LANGUAGES, WHISPER_MODEL

pool = ThreadPoolExecutor(max_workers=1)
print(f"Whisper load: {WHISPER_MODEL}, bhasha: {LANGUAGES}")
whisper = WhisperModel(
    WHISPER_MODEL, device="cpu", compute_type="int8", cpu_threads=4)


def transcribe(audio, language):
    segments, _ = whisper.transcribe(
        audio, language=language, beam_size=1, temperature=0.0,
        vad_filter=True, condition_on_previous_text=False,
        without_timestamps=True)
    return " ".join(s.text for s in segments).strip()


def check_sync(audio):
    heard = []
    for language in LANGUAGES:          # pehle Hindi, phir English
        text = transcribe(audio, language)
        if not text:
            break                       # koi aawaz hi nahi
        heard.append(f"{language}: {text}")
        word = words.match(text)
        if word:
            return " | ".join(heard), f"word list: {word}"
    return " | ".join(heard), None


async def check(audio):
    """Return (text, reason). Gaali nahi mili to reason None."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(pool, check_sync, audio)
