"""VC ki aawaz chhote tukdon mein jama karke detector ko bhejna."""
import asyncio
import io
import os
import time
import wave
from collections import OrderedDict, deque

import numpy as np
from pytgcalls import filters
from pytgcalls.types import Device, Direction

import detector
import moderator
from aiogram.types import BufferedInputFile
from config import ASR_WORKERS, OWNER_ID

RATE = 24000          # AudioQuality.LOW = 24 kHz mono
MAX_SECONDS = 4       # lagataar bolne par itni der mein check
OVERLAP = 0.5         # tukde ki seema par word na kate
SILENCE = 0.5         # itni der chup = baat khatam
MIN_SECONDS = 0.35    # chhoti gaali bhi pakdo
LOUDNESS = 150        # isse dheemi aawaz = silence

buffers = {}          # (chat_id, ssrc) -> [bytearray, last_voice_time, nayi_aawaz]
pending = OrderedDict()   # har speaker ki ek hi jagah: key -> [aawaz, time]
ready = asyncio.Event()
MAX_PENDING = 6       # ek speaker ki itne second se zyada aawaz jama nahi
STALE = 8             # isse purani aawaz chhod do
dropped = 0
PREROLL = 0.3         # bolna shuru hone se pehle ki aawaz (pehla akshar na kate)
before = {}           # key -> deque of pichle frames
seen = set()          # frame size ek baar print karne ke liye
debug_left = 10 if os.environ.get("DEBUG_AUDIO", "").lower() == "true" else 0

# 24 kHz -> 16 kHz se pehle 7.5 kHz se upar ki aawaz hatao
taps = np.arange(63) - 31
LOWPASS = (np.sinc(2 * 7500 / RATE * taps) * np.hamming(63)).astype(np.float32)
LOWPASS /= LOWPASS.sum()


def seconds(n):
    return int(RATE * n) * 2


def send(key, data):
    """Baari wahi rehti hai, isliye zyada bolne wala doosron ko nahi rokta."""
    item = pending.setdefault(key, [bytearray(), 0])
    item[0].extend(data)
    del item[0][:-seconds(MAX_PENDING)]
    item[1] = time.monotonic()
    ready.set()


def register(calls):
    @calls.on_update(filters.stream_frame(Direction.INCOMING, Device.MICROPHONE))
    async def on_audio(_, update):
        for f in update.frames:
            pcm = np.frombuffer(f.frame, dtype=np.int16)
            if not pcm.size:
                continue
            loud = np.sqrt(np.mean(pcm.astype(np.float32) ** 2)) > LOUDNESS
            key = (update.chat_id, f.ssrc)
            if key not in seen:
                seen.add(key)
                print(f"Audio frame: {len(f.frame)} bytes (10 ms par 480 hona chahiye)")
            if key not in buffers:
                old = before.setdefault(key, deque())
                if not loud:
                    old.append(bytes(f.frame))
                    while sum(map(len, old)) > seconds(PREROLL):
                        old.popleft()
                    continue
                buffers[key] = [bytearray(b"".join(old)), time.monotonic(), 0]
                old.clear()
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
    if len(audio) >= len(LOWPASS):
        audio = np.convolve(audio, LOWPASS, mode="same")
    size = int(len(audio) * 16000 / RATE)
    audio = np.interp(
        np.linspace(0, len(audio), size, endpoint=False),
        np.arange(len(audio)), audio).astype(np.float32)
    peak = np.abs(audio).max(initial=0)
    if peak > 0:                              # dheemi aawaz ko tez karo
        audio *= min(0.8 / peak, 8)
    return np.pad(audio, 4800)                # 0.3 s chuppi


async def send_debug(bot, data):
    """Model jo sunta hai, wahi owner ko bhejo."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((np.clip(to_16k(data), -1, 1) * 32767).astype(np.int16).tobytes())
    try:
        await bot.send_document(
            OWNER_ID, BufferedInputFile(buf.getvalue(), "bot_ne_suna.wav"))
    except Exception as e:
        print("Debug audio nahi gaya (bot ko /start karo):", repr(e))


async def next_job():
    global dropped
    while True:
        while not pending:
            ready.clear()
            await ready.wait()
        key, (data, queued) = pending.popitem(last=False)
        if time.monotonic() - queued <= STALE:
            return key, bytes(data), queued
        dropped += 1
        print(f"Load zyada: {dropped} tukde chhoote, bada dyno lo")


async def mute(bot, assistant, key, reason):
    try:
        await moderator.mute_speaker(bot, assistant, *key, reason)
    except Exception as e:
        print("Mute error:", repr(e))


async def runner(bot, assistant, tasks):
    global debug_left
    while True:
        key, data, queued = await next_job()
        try:
            if debug_left > 0:
                debug_left -= 1
                task = asyncio.create_task(send_debug(bot, data))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
            busy = len(pending) > ASR_WORKERS
            text, reason = await detector.check(to_16k(data), busy)
            if text:
                print(f"[{key[0]}] {key[1]}: {text} -> {reason or 'ok'} "
                      f"({time.monotonic() - queued:.1f}s, line: {len(pending)})")
            if reason:          # mute alag chale, sunna na ruke
                task = asyncio.create_task(mute(bot, assistant, key, reason))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
        except Exception as e:
            print("Error:", repr(e))


async def worker(bot, assistant):
    moderator.setup(assistant)
    print("listener.py v7 chalu")
    tasks = set()
    await asyncio.gather(
        *(runner(bot, assistant, tasks) for _ in range(ASR_WORKERS)))
