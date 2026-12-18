"""Run with python -m worker. Use --once to process at most one queued run."""
import argparse
import logging
import time
from uuid import uuid4

from pymongo.errors import PyMongoError

from api.config.settings import Settings
from api.services.database import Database
from worker.queue import process_one, purge_expired_inputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = Settings()
    database = Database(settings)
    worker_id = uuid4().hex
    logging.info("Worker %s started", worker_id)
    cleanup_at = 0
    try:
        while True:
            try:
                if not database.initialized and database.check() != "connected":
                    raise PyMongoError("Database unavailable")
                if time.monotonic() >= cleanup_at:
                    purge_expired_inputs(database.db, settings)
                    cleanup_at = time.monotonic() + 60
                worked = process_one(database.db, settings, worker_id)
                if args.once:
                    return
                if not worked:
                    time.sleep(1)
            except PyMongoError:
                if args.once:
                    raise SystemExit("Database unavailable")
                logging.warning("Database unavailable. Retrying.")
                time.sleep(3)
    except KeyboardInterrupt:
        pass
    finally:
        database.close()


if __name__ == "__main__":
    main()
