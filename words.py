"""Gaali words ki list: add, remove, save aur match."""
import os
import re

from config import DATABASE_URL, WORDS_FILE

PUNCT = re.compile(r"[.,!?;:\"'`()\[\]{}<>*@#|/\\_\-।॥…“”‘’]+")


def clean(text):
    return " ".join(PUNCT.sub(" ", text.casefold()).split())


def db():
    import psycopg
    conn = psycopg.connect(DATABASE_URL, sslmode="require")
    conn.execute("CREATE TABLE IF NOT EXISTS words (word TEXT PRIMARY KEY)")
    return conn


def load():
    if DATABASE_URL:
        with db() as conn:
            return {r[0] for r in conn.execute("SELECT word FROM words")}
    if not os.path.exists(WORDS_FILE):
        return set()
    with open(WORDS_FILE, encoding="utf-8") as f:
        return {clean(line) for line in f if clean(line)}


words = load()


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


def match(text):
    padded = f" {clean(text)} "
    return next((w for w in words if f" {w} " in padded), None)
