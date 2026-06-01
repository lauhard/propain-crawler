import os
import sys
from dotenv import load_dotenv
from utils import get_base_dir

BASE_DIR = get_base_dir()
ENV_FILE = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_FILE)


def get_config() -> dict:
    url = os.environ.get("CRAWLER_URL", "").strip()
    if not url:
        raise ValueError("CRAWLER_URL not set. Run: crawler.exe url <new_url>")

    api_key = os.environ.get("RESEND_API_KEY", "").strip()
    if not api_key:
        raise ValueError("RESEND_API_KEY not set in .env")

    return {
        "url": url,
        "resend_api_key": api_key,
        "mail_from": os.environ.get("MAIL_FROM", "crawler@alau.at"),
        "mail_to": [a.strip() for a in os.environ.get("MAIL_TO", "torobcn@pm.me").split(",") if a.strip()],
        "interval_minutes": int(os.environ.get("CHECK_INTERVAL_MINUTES", 60)),
    }


def update_url(new_url: str):
    """Writes a new CRAWLER_URL into the .env file next to the exe."""
    if not os.path.exists(ENV_FILE):
        raise FileNotFoundError(f".env not found at: {ENV_FILE}")

    with open(ENV_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()

    updated = False
    new_lines = []
    for line in lines:
        if line.startswith("CRAWLER_URL="):
            new_lines.append(f"CRAWLER_URL={new_url}\n")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"CRAWLER_URL={new_url}\n")

    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    # Reload env so the running process picks up the new value
    os.environ["CRAWLER_URL"] = new_url
