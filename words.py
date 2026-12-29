"""Gaali words ki list: add, remove, save aur match."""
import os
import re
import unicodedata

from config import BUILTIN_DIR, BUILTIN_WORDS, DATABASE_URL, WORDS_FILE

PUNCT = re.compile(r"[.,!?;:\"'`()\[\]{}<>*@#|/\\_\-।॥…“”‘’]+")
HINDI_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hindi_words.txt")
# Hindi bolne par bhasha kabhi ur/mr pehchani jaati hai
USE_HINDI = {"hi", "ur", "mr"}
# In bhashaon mein beech mein English gaali bhi boli jaati hai
MIX_ENGLISH = {"hi", "ur", "mr", "bn", "pa", "gu", "ta", "te", "kn", "ml", "or", "as"}
# In lipiyon mein words ke beech space nahi hota
NO_SPACE = re.compile(r"[\u0e00-\u0e7f\u3040-\u30ff\u4e00-\u9fff]")
ALIASES = {"tl": "fil", "nb": "no", "nn": "no", "yue": "zh"}


def clean(text):
    text = unicodedata.normalize("NFD", text.casefold())
    # nukta aur invisible joiner hatao, chandrabindu = anusvara
    text = re.sub("[\u093c\u200b-\u200d\ufeff]", "", text).replace("\u0901", "\u0902")
    text = unicodedata.normalize("NFC", text)
    return " ".join(PUNCT.sub(" ", text).split())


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
    lists["hi"] = lists.get("hi", set()) | read_list(HINDI_FILE)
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


def lists_for(lang):
    """Is bhasha ke liye kaunsi lists check karni hain."""
    if not lang:
        langs = ["en", "hi"]
    else:
        lang = ALIASES.get(lang, lang)
        langs = [lang]
        if lang in USE_HINDI:
            langs.append("hi")
        if lang in MIX_ENGLISH:
            langs.append("en")
    return [words] + [builtin[c] for c in dict.fromkeys(langs) if c in builtin]


def match(text, lang=None):
    """Pehli mili gaali return karo, warna None."""
    cleaned = clean(text)
    padded = f" {cleaned} "
    for group in lists_for(lang):
        for w in group:
            if f" {w} " in padded or (len(w) > 1 and NO_SPACE.search(w) and w in cleaned):
                return w
    return None
