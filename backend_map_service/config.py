from pathlib import Path
from dotenv import load_dotenv
import os

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(str(BASE_DIR / ".env"))

AMAP_KEY = os.getenv("AMAP_KEY")
if not AMAP_KEY:
    raise RuntimeError("AMAP_KEY is required in environment variables")

AMAP_BASE_URL = os.getenv("AMAP_BASE_URL", "https://restapi.amap.com/v3")