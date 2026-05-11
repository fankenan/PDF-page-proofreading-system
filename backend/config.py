import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 104857600))
MAX_PAGES = int(os.getenv("MAX_PAGES", 100))
TEMP_DIR = os.getenv("TEMP_DIR", str(BASE_DIR / "temp"))
OUTPUT_DIR = os.getenv("OUTPUT_DIR", str(BASE_DIR / "output"))
CLEANUP_HOURS = int(os.getenv("CLEANUP_HOURS", 24))

for dir_path in (TEMP_DIR, OUTPUT_DIR):
    p = Path(dir_path)
    if p.is_file():
        p.unlink()
    p.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf"}
