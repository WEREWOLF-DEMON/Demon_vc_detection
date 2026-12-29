"""Aawaz -> text (g4f, fail ho to local Whisper) -> gaali check."""
import asyncio
import io
import time
import wave
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from faster_whisper import WhisperModel

import words
from config import (
    G4F_MODEL, G4F_PROVIDER, LANGUAGE, STT_ENGINE, WHISPER_MODEL)

TIMEOUT = 6          # g4f itni der mein jawab na de to local
PAUSE = 120          # 3 baar fail ho to itne second g4f band

pool = ThreadPoolExecutor(max_workers=1)
print("Local Whisper load ho raha hai...")
whisper = WhisperModel(
    WHISPER_MODEL, device="cpu", compute_type="int8", cpu_threads=4)

client = None
if STT_ENGINE == "g4f":
    try:
        import g4f.Provider
        from g4f.client import AsyncClient
        client = AsyncClient(provider=getattr(g4f.Provider, G4F_PROVIDER))
        print(f"g4f tayyar: {G4F_PROVIDER}")
    except Exception as e:
        print("g4f load nahi hua, local use hoga:", repr(e))

fails = 0
paused_until = 0.0


def to_wav(audio):
    """audio: 16 kHz mono float32."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    buf.seek(0)
    return buf


async def transcribe_g4f(audio):
    response = await client.chat.completions.create(
        model=G4F_MODEL,
        messages=[{"role": "user", "content":
                   "Transcribe this audio exactly. Reply only with the spoken words."}],
        media=[[to_wav(audio), "audio.wav"]],
        modalities=["text"],
    )
    return (response.choices[0].message.content or "").strip()


def transcribe_local(audio):
    segments, _ = whisper.transcribe(
        audio, language=LANGUAGE or None, beam_size=1, vad_filter=True,
        condition_on_previous_text=False)
    return " ".join(s.text for s in segments).strip()


async def transcribe(audio):
    global fails, paused_until
    if client and time.monotonic() >= paused_until:
        try:
            text = await asyncio.wait_for(transcribe_g4f(audio), TIMEOUT)
            if not text:
                raise RuntimeError("khali jawab")
            fails = 0
            return text
        except Exception as e:
            fails += 1
            print("g4f fail, local use ho raha hai:", repr(e)[:200])
            if fails >= 3:
                fails = 0
                paused_until = time.monotonic() + PAUSE
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(pool, transcribe_local, audio)


async def check(audio):
    """Return (text, reason). Gaali nahi mili to reason None."""
    text = await transcribe(audio)
    word = words.match(text) if text else None
    return text, f"word list: {word}" if word else None
