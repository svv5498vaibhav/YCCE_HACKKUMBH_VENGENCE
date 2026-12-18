import logging

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from api.config.settings import Settings
from api.models.collections import COLLECTIONS

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, settings: Settings):
        try:
            self.client = MongoClient(
                settings.mongodb_uri.get_secret_value(), serverSelectionTimeoutMS=1500,
                connectTimeoutMS=1500, socketTimeoutMS=3000, tz_aware=True,
            )
            self.db = self.client[settings.database_name]
        except (PyMongoError, ValueError, TypeError):
            raise ValueError("Check MONGODB_URI and DATABASE_NAME") from None
        self.initialized = False

    def check(self) -> str:
        try:
            self.db.command("ping")
        except PyMongoError as exc:
            self.initialized = False
            logger.warning("MongoDB ping failed (%s)", type(exc).__name__)
            return "disconnected"
        if not self.initialized:
            try:
                for name, (_, key) in COLLECTIONS.items():
                    self.db[name].create_index(key, unique=True)
                self.db.sessions.create_index("expiresAt", expireAfterSeconds=0)
                self.db.cases.create_index("expiresAt", expireAfterSeconds=0)
                self.db.cases.create_index([("ownerId", 1), ("updatedAt", -1)])
                self.db.artifacts.create_index([("ownerId", 1), ("caseId", 1), ("pairId", 1)])
                self.db.artifacts.create_index("expiresAt")
                self.db.analysisRuns.create_index([("ownerId", 1), ("caseId", 1), ("createdAt", -1)])
                self.db.analysisRuns.create_index([("state", 1), ("leaseUntil", 1), ("createdAt", 1)])
                self.db.analysisRuns.create_index("expiresAt", expireAfterSeconds=0)
                self.initialized = True
            except PyMongoError as exc:
                logger.warning("MongoDB index setup failed (%s)", type(exc).__name__)
                return "setup_failed"
        return "connected"

    def close(self) -> None:
        self.client.close()
