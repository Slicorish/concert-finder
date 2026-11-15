import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GEMINI_MODEL = "gemini-3.5-flash"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8888/callback")
# SeatGeek calls its key the client ID. SEATGEEK_API_KEY is the older name, still accepted.
SEATGEEK_CLIENT_ID = os.getenv("SEATGEEK_CLIENT_ID") or os.getenv("SEATGEEK_API_KEY")
SEATGEEK_CLIENT_SECRET = os.getenv("SEATGEEK_CLIENT_SECRET")  # optional; sent alongside the client_id
SETLISTFM_API_KEY = os.getenv("SETLISTFM_API_KEY")


def require(name):
    v = os.getenv(name)
    if not v:
        raise RuntimeError(f"Missing {name}. Copy .env.example to .env and fill it in.")
    return v
