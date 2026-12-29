"""Aawaz -> text (TinyASR ya Whisper) -> gaali check (word list + model)."""
import words
from config import (
    ABUSE_MODEL, ASR_ENGINE, LANGUAGE, MODEL_LIMIT, USE_MODEL, WHISPER_MODEL)

engine = None
whisper = None

if ASR_ENGINE == "tinyasr":
    from tinyasr_engine import Engine
    engine = Engine()
else:
    from faster_whisper import WhisperModel
    print("Whisper load ho raha hai...")
    whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")

classifier = None
if USE_MODEL:
    try:
        from transformers import pipeline
    except ImportError:
        raise SystemExit("USE_MODEL ke liye Dockerfile mein WITH_AI=true karo.")
    classifier = pipeline("text-classification", model=ABUSE_MODEL)


def transcribe(audio):
    """audio: 16 kHz mono float32 numpy array. Return (text, language)."""
    if engine:
        return engine.transcribe(audio)
    single = LANGUAGE if LANGUAGE != "auto" and "," not in LANGUAGE else None
    segments, info = whisper.transcribe(
        audio, language=single, vad_filter=True,
        condition_on_previous_text=False,
    )
    return " ".join(s.text for s in segments).strip(), info.language


def check(audio):
    """Return (text, reason). Gaali nahi mili to reason None."""
    text, lang = transcribe(audio)
    if not text:
        return text, None
    word = words.match(text, lang.split("-")[0].split("_")[0] if lang else None)
    if word:
        return text, f"word list: {word}"
    if classifier:
        r = classifier(text, truncation=True)[0]
        if r["label"].lower() in ("label_1", "toxic") and r["score"] >= MODEL_LIMIT:
            return text, f"model: {r['score']:.2f}"
    return text, None
