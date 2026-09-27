from pymongo import MongoClient

from app.config import get_settings


def create_mongo_client(uri: str | None = None) -> MongoClient:
    return MongoClient(uri or get_settings().mongodb_uri, serverSelectionTimeoutMS=2500)


COLLECTIONS = (
    "security_advisories",
    "repository_snapshots",
    "package_manifests",
    "nlp_documents",
    "scan_events",
    "ml_predictions",
)
