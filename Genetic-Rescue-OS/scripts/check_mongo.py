"""Read-only verification of an already initialized local deployment."""
from pymongo import MongoClient

from api.config.settings import Settings
from api.models.collections import COLLECTIONS


def main():
    settings = Settings()
    with MongoClient(settings.mongodb_uri.get_secret_value(), serverSelectionTimeoutMS=3000) as client:
        db = client[settings.database_name]
        db.command("ping")
        missing = set(COLLECTIONS) - set(db.list_collection_names())
        if missing:
            raise RuntimeError(f"Missing collections: {sorted(missing)}")
        for name, (_, key) in COLLECTIONS.items():
            indexes = db[name].index_information().values()
            if not any(i.get("unique") and i["key"] == [(key, 1)] for i in indexes):
                raise RuntimeError(f"Missing unique index on {name}.{key}")
        print(f"Verified {len(COLLECTIONS)} collections and unique indexes")


if __name__ == "__main__":
    main()
