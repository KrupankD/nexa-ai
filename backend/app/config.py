import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
DATA = Path(os.getenv("DATA_DIR", "data"))
DATA.mkdir(parents=True, exist_ok=True)
SECRET = os.getenv("JWT_SECRET", "")
if len(SECRET) < 32:
    raise RuntimeError("Set JWT_SECRET to a random secret of at least 32 characters.")
PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
PRESETS = {
    "ollama": ("http://localhost:11434/v1", "llama3.2", "nomic-embed-text"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini", "text-embedding-3-small"),
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-2.5-flash",
        "gemini-embedding-001",
    ),
}
BASE, DEFAULT_MODEL, DEFAULT_EMBED = PRESETS[PROVIDER]
BASE = os.getenv("MODEL_BASE_URL") or BASE
MODELS = [
    x.strip()
    for x in (os.getenv("CHAT_MODELS") or DEFAULT_MODEL).split(",")
    if x.strip()
]
EMBED = os.getenv("EMBED_MODEL") or DEFAULT_EMBED
KEY = os.getenv("MODEL_API_KEY", "")
ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
