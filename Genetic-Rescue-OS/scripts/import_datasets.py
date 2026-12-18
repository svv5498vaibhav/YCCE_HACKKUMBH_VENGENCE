from api.config.settings import Settings
from api.services.catalog import catalog
from api.services.database import Database


def main():
    settings = Settings()
    service = Database(settings)
    try:
        if service.check() != "connected":
            raise SystemExit("MongoDB unavailable")
        packages, warnings = catalog(service.db, settings.data_dir)
        for item in packages.values():
            print(item.datasetId, item.version, item.status, item.reason or "")
        for warning in warnings:
            print(warning)
    finally:
        service.close()


if __name__ == "__main__":
    main()
