from typing import Any

from pymongo.collection import Collection

from app.db.mongo import COLLECTIONS


def collection(database, name: str) -> Collection:
    if name not in COLLECTIONS:
        raise ValueError("Unknown raw-data collection")
    return database[name]


def find_documents(database, name: str, query: dict[str, Any] | None = None, *, limit: int = 100) -> list[dict[str, Any]]:
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    return list(collection(database, name).find(query or {}).limit(limit))
