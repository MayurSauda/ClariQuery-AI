from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOADS_PATH = BASE_DIR / "data" / "uploads.db"

DATABASES = {
    "Sample shop": BASE_DIR / "data" / "sample.db",
    "Music store (Chinook)": BASE_DIR / "data" / "chinook.db",
    "My uploads": UPLOADS_PATH,
}

DB_PATH = DATABASES["Sample shop"]   # the default (used by the tests)
MODEL_NAME = "qwen2.5-coder:3b"
MAX_CLARIFY_ROUNDS = 2
MAX_ROWS = 100