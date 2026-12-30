"""VC ki aawaz chhote tukdon mein jama karke detector ko bhejna."""
import asyncio
import time

import numpy as np
from pytgcalls import filters
from pytgcalls.types import Device, Direction

import detector
import moderator

RATE = 24000          # AudioQuality.LOW = 24 kHz mono
MAX_SECONDS = 2.5     # lagataar bolne par itni der mein check
OVERLAP = 0.5         # tukde ki seema par word na kate
SILENCE = 0.4         # itni der chup = baat khatam
MIN_SECONDS = 0.35    # chhoti gaali bhi pakdo
LOUDNESS = 250        # isse dheemi aawaz = silence

buffers = {}          # (chat_id, ssrc) -> [bytearray, last_voice_time, nayi_aawaz]
queue = asyncio.Queue(maxsize=12)


def seconds(n):
    return int(RATE * n) * 2


def send(key, data):
    if queue.full():
        queue.get_nowait()          # purana chhodo, taaza aawaz zaroori hai
    queue.put_nowait((key, bytes(data), time.monotonic()))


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
                buffers[key] = [bytearray(), time.monotonic(), 0]
                moderator.prefetch(update.chat_id, f.ssrc)
            item = buffers[key]
            item[0].extend(f.frame)
            if loud:
                item[1] = time.monotonic()
                item[2] += len(f.frame)
            if len(item[0]) >= seconds(MAX_SECONDS):
                if item[2] >= seconds(MIN_SECONDS):
                    send(key, item[0])
                item[0] = item[0][-seconds(OVERLAP):]
                item[2] = 0


async def silence_watcher():
    while True:
        await asyncio.sleep(0.1)
        now = time.monotonic()
        for key in [k for k, v in buffers.items() if now - v[1] > SILENCE]:
            data, _, voiced = buffers.pop(key)
            if voiced >= seconds(MIN_SECONDS):
                send(key, data)


def to_16k(data):
    audio = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768
    size = int(len(audio) * 16000 / RATE)
    audio = np.interp(
        np.linspace(0, len(audio), size, endpoint=False),
        np.arange(len(audio)), audio).astype(np.float32)
    return np.pad(audio, 3200)          # 0.2 s chuppi


async def handle(bot, assistant, limit, key, data, queued):
    chat_id, ssrc = key
    try:
        text, reason = await detector.check(to_16k(data))
        if text:
            print(f"[{chat_id}] {ssrc}: {text} -> {reason or 'ok'} "
                  f"({time.monotonic() - queued:.1f}s)")
        if reason:
            await moderator.mute_speaker(bot, assistant, chat_id, ssrc, reason)
    except Exception as e:
        print("Error:", repr(e))
    finally:
        limit.release()


async def worker(bot, assistant):
    moderator.setup(assistant)
    print("listener.py v2 chalu")
    limit = asyncio.Semaphore(4)
    running = set()
    while True:
        await limit.acquire()
        key, data, queued = await queue.get()
        task = asyncio.create_task(
            handle(bot, assistant, limit, key, data, queued))
        running.add(task)
        task.add_done_callback(running.discard)
