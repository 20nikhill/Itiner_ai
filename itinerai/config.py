"""Settings. The API key is read from a .env file or the environment - never hard-code it."""
import os
from dotenv import load_dotenv

load_dotenv()  # reads .env from the current folder (or parents)

DEFAULT_MODEL = "gemini-2.5-flash"
MAX_RETRIES = 3          # how many times the validator may send the draft back
TRAVEL_SPEED_KMH = 25    # rough average city speed used to estimate travel time
HOP_OVERHEAD_MIN = 10    # parking / walking / waiting added to every hop


def get_api_key() -> str | None:
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")


def get_model_name() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
