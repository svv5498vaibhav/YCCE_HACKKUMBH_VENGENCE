"""Validate local settings and template keys without emitting configuration values."""
from urllib.parse import urlsplit

from dotenv import dotenv_values
from pydantic import ValidationError

from api.config.settings import ROOT, Settings


def main():
    example = dotenv_values(ROOT / ".env.example")
    expected = {name.upper() for name in Settings.model_fields} | {"VITE_API_BASE_URL"}
    if expected != set(example):
        raise SystemExit("Template keys do not match application settings")
    local = dotenv_values(ROOT / ".env")
    try:
        settings = Settings()
        base = local.get("VITE_API_BASE_URL") or "/api"
        url = urlsplit(base)
        if base != "/api" and (url.scheme not in ("http", "https") or not url.hostname
                              or url.username or url.password or url.query or url.fragment):
            raise ValueError()
        if not settings.database_name.strip():
            raise ValueError()
        for root in (settings.data_dir, settings.storage_dir):
            if root.exists() and not root.is_dir():
                raise ValueError()
    except (ValidationError, ValueError, OSError):
        raise SystemExit("Invalid configuration. Review .env.example and private directory settings.") from None
    print("Settings and template validated. Missing optional keys use application defaults.")
    if set(local) - expected:
        print("Additional local environment entries are ignored by the server.")


if __name__ == "__main__":
    main()
