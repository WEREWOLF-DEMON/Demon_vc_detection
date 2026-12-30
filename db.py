"""MongoDB: users, groups aur gaali words."""
from pymongo import AsyncMongoClient

import words
from config import MONGO_URL

mongo = AsyncMongoClient(MONGO_URL)["galiguard"]
known = set()          # baar-baar database mein na likhe


async def load():
    words.words.update([d["_id"] async for d in mongo.words.find()])
    print(f"MongoDB se {len(words.words)} custom words")


async def add_words(raw):
    new = words.add(raw)
    for w in new:
        await mongo.words.replace_one({"_id": w}, {"_id": w}, upsert=True)
    return new


async def remove_words(raw):
    old = words.remove(raw)
    if old:
        await mongo.words.delete_many({"_id": {"$in": old}})
    return old


async def save(kind, chat_id, name=""):
    """kind: users ya chats."""
    if (kind, chat_id) not in known:
        await mongo[kind].update_one(
            {"_id": chat_id}, {"$set": {"name": name}}, upsert=True)
        known.add((kind, chat_id))


async def delete(kind, chat_id):
    known.discard((kind, chat_id))
    await mongo[kind].delete_one({"_id": chat_id})


async def ids(kind):
    return [d["_id"] async for d in mongo[kind].find()]


async def count(kind):
    return await mongo[kind].count_documents({})
