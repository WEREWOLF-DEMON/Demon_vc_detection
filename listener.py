"""VC ki aawaz jama karke detector ko bhejna."""
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from pytgcalls import filters
from pytgcalls.types import Device, Direction

import detector
import moderator

RATE = 24000          # AudioQuality.LOW = 24 kHz mono
MAX_SECONDS = 5       # itni aawaz hone par check
SILENCE = 0.8         # itni der chup = baat khatam
MIN_SECONDS = 0.6
LOUDNESS = 300        # isse dheemi aawaz = silence
PADDING = 0.5         # aage-peeche chuppi, warna engine shuru ke shabd kho deta hai

buffers = {}          # (chat_id, ssrc) -> [bytearray, last_voice_time]
queue = asyncio.Queue(maxsize=20)
pool = ThreadPoolExecutor(max_workers=1)


def flush(key):
    data, _ = buffers.pop(key)
    if len(data) >= RATE * 2 * MIN_SECONDS and not queue.full():
        queue.put_nowait((key, bytes(data)))


def register(calls):
    @calls.on_update(filters.stream_frame(Direction.INCOMING, Device.MICROPHONE))
    async def on_audio(_, update):
        for f in update.frames:
            pcm = np.frombuffer(f.frame, dtype=np.int16)
            if not pcm.size:
                continue
            loud = np.sqrt(np.mean(pcm.astype(np.float32) ** 2)) > LOUDNESS
            key = (update.chat_id, f.ssrc)
            if key not in buffers:
                if not loud:
                    continue
                buffers[key] = [bytearray(), time.monotonic()]
            buffers[key][0].extend(f.frame)
            if loud:
                buffers[key][1] = time.monotonic()
            if len(buffers[key][0]) >= RATE * 2 * MAX_SECONDS:
                flush(key)


async def silence_watcher():
    while True:
        await asyncio.sleep(0.2)
        now = time.monotonic()
        for key in [k for k, v in buffers.items() if now - v[1] > SILENCE]:
            flush(key)


def to_16k(data):
    audio = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768
    size = int(len(audio) * 16000 / RATE)
    audio = np.interp(
        np.linspace(0, len(audio), size, endpoint=False),
        np.arange(len(audio)), audio).astype(np.float32)
    return np.pad(audio, int(16000 * PADDING))


async def worker(bot, assistant):
    loop = asyncio.get_running_loop()
    while True:
        (chat_id, ssrc), data = await queue.get()
        try:
            text, reason = await loop.run_in_executor(
                pool, detector.check, to_16k(data))
            if text:
                print(f"[{chat_id}] {ssrc}: {text} -> {reason or 'ok'}")
            if reason:
                await moderator.mute_speaker(bot, assistant, chat_id, ssrc, reason)
        except Exception as e:
            print("Error:", repr(e))
