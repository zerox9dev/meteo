import os
import sys

_REQUIRED = ["TELEGRAM_TOKEN"]


def validate() -> None:
    missing = [k for k in _REQUIRED if not os.getenv(k)]
    if missing:
        print(f"[ERROR] Missing environment variables: {', '.join(missing)}")
        print("        Copy .env.example -> .env and fill in the values")
        sys.exit(1)
