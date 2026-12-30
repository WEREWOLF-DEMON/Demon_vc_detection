"""TinyASR (Telegram): free, apne server par. Bhasha fix hai, andaaza nahi."""
import ctypes as C
import json
import os

ASR_DIR = os.environ.get("ASR_DIR", "asr")
ASR_THREADS = int(os.environ.get("ASR_THREADS", "1"))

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
    def __init__(self, wanted):
        with open(path("map.json"), encoding="utf-8") as f:
            packs = json.load(f)               # language -> pack file
        self.langs = [c for c in wanted if c in packs]
        missing = [c for c in wanted if c not in packs]
        if missing:
            print(f"Ye bhasha TinyASR mein nahi: {missing}. Available: {sorted(packs)}")
        if not self.langs:
            raise SystemExit("LANGUAGES galat hai, jaise hi,en likho.")
        loaded = {}                            # ek pack ek hi baar
        self.models = {}
        for lang in self.langs:
            name = packs[lang]
            loaded.setdefault(name, load_pack(name))
            self.models[lang] = loaded[name]
        print(f"TinyASR tayyar: {self.langs}")

    def transcribe(self, audio, lang):
        """audio: 16 kHz mono float32."""
        result = C.create_string_buffer(65536)
        err = C.create_string_buffer(512)
        if not lib.shim_run(self.models[lang], lang.encode(),
                            audio.ctypes.data_as(PCM), len(audio),
                            result, len(result), err, len(err)):
            raise RuntimeError(err.value.decode(errors="replace"))
        texts = []
        for chunk in result.value.decode(errors="replace").split("\x1e"):
            if chunk:
                data = json.loads(chunk)
                texts += [w["text"] for w in (data if isinstance(data, list) else [data])
                          if w.get("text")]
        return " ".join(texts)
