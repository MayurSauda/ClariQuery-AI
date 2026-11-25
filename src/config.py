from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "sample.db"
MODEL_NAME = "qwen2.5-coder:3b"
MAX_CLARIFY_ROUNDS = 2
MAX_ROWS = 100