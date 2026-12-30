"""Gaali words ki list: add, remove, save aur match."""
import os
from difflib import SequenceMatcher
import re
import unicodedata

from config import BUILTIN_DIR, BUILTIN_WORDS, DATABASE_URL, WORDS_FILE

PUNCT = re.compile(r"[.,!?;:\"'`()\[\]{}<>*@#|/\\_\-।॥…“”‘’]+")
HERE = os.path.dirname(os.path.abspath(__file__))
# Dono naam chalenge
HINDI_FILES = ["hindi_words.txt", "Hindi words.TXT"]
# Hindi mode mein Whisper English gaali ko Devanagari mein likhta hai
EXTRA_HINDI = {"फक", "फक यू", "फकिंग", "फक ऑफ", "मदरफकर", "बिच", "रंडी", "रंडि"}
# In lipiyon mein words ke beech space nahi hota
NO_SPACE = re.compile(r"[\u0e00-\u0e7f\u3040-\u30ff\u4e00-\u9fff]")
DEVANAGARI = re.compile(r"[\u0900-\u097f]")

CONS = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह",
    "k kh g gh n ch chh j jh n t th d dh n t th d dh n p f b bh m y r l v sh sh s h".split()))
VOWELS = dict(zip("अआइईउऊएऐओऔऋ", "a aa i ee u oo e ai o au ri".split()))
MATRAS = dict(zip("ािीुूेैोौृॉ", "aa i ee u oo e ai o au ri o".split()))

def clean(text):
    text = unicodedata.normalize("NFD", text.casefold())
    # nukta aur invisible joiner hatao, chandrabindu = anusvara
    text = re.sub("[\u093c\u200b-\u200d\ufeff]", "", text).replace("\u0901", "\u0902")
    text = unicodedata.normalize("NFC", text)
    return " ".join(PUNCT.sub(" ", text).split())


def romanize(word):
    """Devanagari word -> mota-mota Roman (रंडी -> randi)."""
    out = []                      # "@" = chhupa hua 'a'
    for i, ch in enumerate(word):
        if ch in CONS:
            out.append(CONS[ch])
            nxt = word[i + 1:i + 2]
            if nxt not in MATRAS and nxt != "\u094d":
                out.append("@")
        elif ch in MATRAS:
            out.append(MATRAS[ch])
        elif ch in VOWELS:
            out.append(VOWELS[ch])
        elif ch == "\u0902":
            out.append("n")
        elif ch != "\u094d":
            out.append(ch)
    if len(out) > 2 and out[-1] == "@":
        out.pop()
    vowel = set(VOWELS.values()) | set(MATRAS.values()) | {"@"}
    cons = set(CONS.values())
    for i in range(len(out) - 3, 1, -1):     # beech ka 'a' hatao
        if (out[i] == "@" and out[i - 1] in cons and out[i - 2] in vowel
                and out[i + 1] in cons and out[i + 2] in vowel):
            del out[i]
    return "".join(out).replace("@", "a")


def skeleton(word):
    """Alag-alag spelling ko ek jaisa banao."""
    if DEVANAGARI.search(word):
        word = romanize(word)
    for old, new in (("aa", "a"), ("ee", "i"), ("oo", "u"),
                     ("w", "v"), ("z", "j"), ("ph", "f")):
        word = word.replace(old, new)
    return re.sub(r"(.)\1+", r"\1", word)


def read_list(path):
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {w for w in (clean(line) for line in f if not line.startswith("#")) if w}


def load_builtin():
    """Return {language: words}. BUILTIN_WORDS=false ho to khali."""
    lists = {}
    if not BUILTIN_WORDS:
        return lists
    if os.path.isdir(BUILTIN_DIR):
        for name in os.listdir(BUILTIN_DIR):
            lists[name] = read_list(os.path.join(BUILTIN_DIR, name))
    hindi = lists.get("hi", set()) | {clean(x) for x in EXTRA_HINDI}
    for name in HINDI_FILES:
        hindi |= read_list(os.path.join(HERE, name))
    lists["hi"] = hindi
    return lists


def db():
    import psycopg
    conn = psycopg.connect(DATABASE_URL, sslmode="require")
    conn.execute("CREATE TABLE IF NOT EXISTS words (word TEXT PRIMARY KEY)")
    return conn


def load():
    if DATABASE_URL:
        with db() as conn:
            found = (clean(r[0]) for r in conn.execute("SELECT word FROM words"))
            return {w for w in found if w}
    return read_list(WORDS_FILE)


words = load()          # owner ke /addword wale words
builtin = load_builtin()
print(f"Words: {len(words)} custom, {sum(map(len, builtin.values()))} built-in")


def save():
    with open(WORDS_FILE, "w", encoding="utf-8") as f:
        f.write("".join(w + "\n" for w in sorted(words)))
    if DATABASE_URL:
        with db() as conn:
            conn.execute("DELETE FROM words")
            conn.cursor().executemany(
                "INSERT INTO words (word) VALUES (%s)", [(w,) for w in words])


def split_input(raw):
    """Comma ya nayi line se alag kiye hue words."""
    return [clean(p) for p in re.split(r"[,\n]+", raw) if clean(p)]


def add(raw):
    new = [w for w in dict.fromkeys(split_input(raw)) if w not in words]
    words.update(new)
    save()
    return new


def remove(raw):
    old = [w for w in dict.fromkeys(split_input(raw)) if w in words]
    words.difference_update(old)
    save()
    return old


# Whisper in gaaliyon ko kai tarah se likhta hai
EXTRA_ROMAN = [
    "madarchod", "madharchod", "madhachod", "madharcho", "maderchod", "motherchod",
    "mahadhar chod", "behenchod", "bhenchod", "bhosdike", "bhosadike", "bsdk",
    "chutiya", "chutiye", "randi", "randhi", "rundi", "gandu", "lauda", "lavda",
    "maa ki chut", "ma ki chut", "maa ki chot", "maa ki chhot", "maa ki chyoth",
    "magar chodo", "مادرچود", "رنڈی",
]


def sound(word):
    """skeleton, aur dh/th/bh jaise 'h' ka farak bhi hatao."""
    return re.sub(r"(?<=[dtbgkj])h", "", skeleton(word)).replace("chh", "ch")


# Speech model inhe aise galat likhta hai (log se liye gaye)
MISHEARD = ["माधव चौदह", "माधव चौद", "रंगी के बचे", "रंगी के बच्चे", "रंगी के बच्चों"]
# In par mute nahi karna (Heroku Config Var IGNORE_WORDS se badal sakte ho)
IGNORE = {clean(w) for w in os.environ.get("IGNORE_WORDS", "dm").split(",") if clean(w)}
# Lambi gaaliyan thodi bigdi hon tab bhi pakdo
STRONG = ["madarchod", "behenchod", "bhosdike"]


def close_match(tokens):
    """1-3 shabd jodkar STRONG gaali se milao (माँ धरचो -> madarchod)."""
    heard = [sound(t) for t in tokens]
    for word in STRONG:
        target = sound(word)
        for size in (1, 2, 3):
            for i in range(len(heard) - size + 1):
                part = "".join(heard[i:i + size])
                if SequenceMatcher(None, part, target).ratio() >= 0.84:
                    return word
    return None


def find(text):
    """Pehli mili gaali return karo, warna None. Custom, Hindi, English hamesha."""
    cleaned = clean(text)
    padded = f" {cleaned} "
    hindi = builtin.get("hi", set())
    for w in (*words, *hindi, *builtin.get("en", ())):
        if f" {w} " in padded or (len(w) > 1 and NO_SPACE.search(w) and w in cleaned):
            return w
    # Milti-julti spelling aur Hindi <-> Roman
    tokens = cleaned.split()
    heard = [sound(t) for t in tokens]
    for w in (*words, *EXTRA_ROMAN, *hindi):
        target = [sound(t) for t in w.split()]
        size = len(target)
        for i in range(len(tokens) - size + 1):
            if heard[i:i + size] != target:
                continue
            part = " ".join(tokens[i:i + size])
            other_script = bool(DEVANAGARI.search(part)) != bool(DEVANAGARI.search(w))
            # chhote words par dheel nahi, warna sahi baat par mute hoga
            if part == w or len("".join(target)) >= 5 or (
                    other_script and len("".join(target)) >= 4):
                return w
    return None


def match(text):
    """Gaali mili to wo word, warna None."""
    cleaned = " ".join(t for t in clean(text).split() if t not in IGNORE)
    if not cleaned:
        return None
    padded = f" {cleaned} "
    for phrase in MISHEARD:
        if f" {clean(phrase)} " in padded:
            return phrase
    return find(cleaned) or close_match(cleaned.split())
