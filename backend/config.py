import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 104857600))
MAX_PAGES = int(os.getenv("MAX_PAGES", 100))
TEMP_DIR = os.getenv("TEMP_DIR", str(BASE_DIR / "temp"))
OUTPUT_DIR = os.getenv("OUTPUT_DIR", str(BASE_DIR / "output"))
CLEANUP_HOURS = int(os.getenv("CLEANUP_HOURS", 24))

Path(TEMP_DIR).mkdir(parents=True, exist_ok=True)
Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf"}
