"""Aawaz -> text (Whisper) -> gaali check (word list + model)."""
from faster_whisper import WhisperModel

import words
from config import ABUSE_MODEL, MODEL_LIMIT, USE_MODEL, WHISPER_MODEL

print("Models load ho rahe hain (pehli baar download hoga)...")
whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")

classifier = None
if USE_MODEL:
    from transformers import pipeline
    classifier = pipeline("text-classification", model=ABUSE_MODEL)


def transcribe(audio):
    """audio: 16 kHz mono float32 numpy array."""
    segments, _ = whisper.transcribe(
        audio, language="hi", vad_filter=True,
        condition_on_previous_text=False,
    )
    return " ".join(s.text for s in segments).strip()


def check(audio):
    """Return (text, reason). Gaali nahi mili to reason None."""
    text = transcribe(audio)
    if not text:
        return text, None
    word = words.match(text)
    if word:
        return text, f"word list: {word}"
    if classifier:
        r = classifier(text, truncation=True)[0]
        if r["label"] == "LABEL_1" and r["score"] >= MODEL_LIMIT:
            return text, f"model: {r['score']:.2f}"
    return text, None
