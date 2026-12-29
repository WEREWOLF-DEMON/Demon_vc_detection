"""TinyASR: bhasha pehchano (tinylid), sahi language pack lo, text banao."""
import ctypes as C
import json
import os
from collections import OrderedDict

from config import ASR_DIR, ASR_THREADS, LANGUAGE, MAX_PACKS

lib = C.CDLL(os.path.abspath(os.path.join(ASR_DIR, "libasr.so")))
PCM = C.POINTER(C.c_float)
lib.shim_load.argtypes = [C.c_char_p, C.c_char_p, C.c_int, C.c_char_p, C.c_size_t]
lib.shim_load.restype = C.c_void_p
lib.shim_free.argtypes = [C.c_void_p]
lib.shim_free.restype = None
lib.shim_langs.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t]
lib.shim_langs.restype = None
lib.shim_run.argtypes = [C.c_void_p, C.c_char_p, PCM, C.c_size_t,
                         C.c_char_p, C.c_size_t, C.c_char_p, C.c_size_t]
lib.shim_lid_load.argtypes = [C.c_char_p, C.c_size_t, C.c_char_p, C.c_size_t]
lib.shim_lid_load.restype = C.c_void_p
lib.shim_lid_detect.argtypes = [C.c_void_p, PCM, C.c_size_t,
                                C.c_char_p, C.c_char_p, C.c_size_t]


def path(name):
    return os.path.join(ASR_DIR, name)


def load_pack(name):
    err = C.create_string_buffer(512)
    model = lib.shim_load(path(name).encode(), path("silero_vad.onnx").encode(),
                          ASR_THREADS, err, len(err))
    if not model:
        raise RuntimeError(f"{name} load nahi hua: {err.value.decode(errors='replace')}")
    return model


def pack_langs(model):
    out = C.create_string_buffer(1024)
    lib.shim_langs(model, out, len(out))
    return out.value.decode().split(",")


class Engine:
    def __init__(self):
        with open(path("map.json"), encoding="utf-8") as f:
            self.packs = json.load(f)          # language -> pack file
        wanted = [c.strip() for c in LANGUAGE.split(",") if c.strip()]
        if "auto" in wanted:
            wanted = list(self.packs)
        self.langs = [c for c in wanted if c in self.packs]
        if not self.langs:
            raise RuntimeError(f"LANGUAGE_CODE galat. Ye chalte hain: {', '.join(sorted(self.packs))}")
        self.loaded = OrderedDict()            # RAM bachane ke liye cache
        self.lid = None
        if len(self.langs) > 1:
            with open(path("tinylid.bin"), "rb") as f:
                self.lid_bytes = f.read()
            with open(path("silero_vad.onnx"), "rb") as f:
                self.vad_bytes = f.read()
            self.lid = lib.shim_lid_load(self.lid_bytes, len(self.lid_bytes),
                                         self.vad_bytes, len(self.vad_bytes))
            if not self.lid:
                raise RuntimeError("tinylid load nahi hua")
        print(f"TinyASR tayyar: {len(self.langs)} languages")

    def model(self, name):
        if name in self.loaded:
            self.loaded.move_to_end(name)
        else:
            if len(self.loaded) >= MAX_PACKS:
                lib.shim_free(self.loaded.popitem(last=False)[1])
            self.loaded[name] = load_pack(name)
        return self.loaded[name]

    def transcribe(self, audio):
        """audio: 16 kHz mono float32. Return (text, language)."""
        pcm = audio.ctypes.data_as(PCM)
        lang = self.langs[0]
        if self.lid:
            out = C.create_string_buffer(64)
            if not lib.shim_lid_detect(self.lid, pcm, len(audio),
                                       ",".join(self.langs).encode(), out, len(out)):
                return "", None              # bhasha/speech nahi mili
            lang = out.value.decode()
        result = C.create_string_buffer(65536)
        err = C.create_string_buffer(512)
        if not lib.shim_run(self.model(self.packs[lang]), lang.encode(), pcm, len(audio),
                            result, len(result), err, len(err)):
            raise RuntimeError(err.value.decode(errors="replace"))
        texts = []
        for chunk in result.value.decode(errors="replace").split("\x1e"):
            if chunk:
                data = json.loads(chunk)
                texts += [w["text"] for w in (data if isinstance(data, list) else [data])
                          if w.get("text")]
        return " ".join(texts), lang
