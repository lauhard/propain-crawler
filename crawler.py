import asyncio
import logging
import logging.handlers
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

# Tell Playwright where browsers are installed (fixes PyInstaller path issue)
os.environ.setdefault(
    "PLAYWRIGHT_BROWSERS_PATH",
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright")
)

from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

from config import get_config, update_url
from notifier import send_notification
from state import load_state, save_state, has_changed
from utils import get_base_dir, launched_standalone

BASE_DIR = get_base_dir()

# --- Logging ---
_fmt = logging.Formatter("[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

_console = logging.StreamHandler(sys.stdout)
_console.setFormatter(_fmt)

_file = logging.handlers.RotatingFileHandler(
    os.path.join(BASE_DIR, "crawler.log"),
    maxBytes=1_000_000, backupCount=3, encoding="utf-8"
)
_file.setFormatter(_fmt)

logger = logging.getLogger("crawler")
logger.setLevel(logging.INFO)
logger.addHandler(_console)
logger.addHandler(_file)

HELP_TEXT = """
Propain Bike Configurator – Availability Crawler
=================================================

USAGE:
  crawler.exe                  Run once (single check)
  crawler.exe --interval 60    Loop every 60 minutes
  crawler.exe testmail         Send email with current availability status
  crawler.exe url <new_url>    Update the configurator URL in .env
  crawler.exe setup            Install Playwright Chromium browser
  crawler.exe help             Show this help

EXAMPLES:
  crawler.exe --interval 120
  crawler.exe url https://www.propain-bikes.com/bike-configurator/configure/999999/
  crawler.exe testmail

FILES (all next to crawler.exe):
  .env              Config & secrets (API key, mail addresses, URL)
  last_state.json   Last known availability state (auto-generated)
  crawler.log       Log file (rotating, max 1 MB)
"""


async def fetch_options(url: str) -> dict:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_selector(".vpc-single-option", timeout=15000)
        html = await page.content()
        await browser.close()

    soup = BeautifulSoup(html, "lxml")
    options = {}

    for wrapper in soup.select(".vpc-single-option"):
        input_tag = wrapper.find("input")
        if not input_tag:
            continue

        sku = input_tag.get("data-sku", "").strip()
        name = input_tag.get("data-option-name", "").strip()
        category = input_tag.get("name", "").strip()

        if not sku:
            continue

        is_out_of_stock = "outofstock" in wrapper.get("class", [])
        is_disabled = input_tag.has_attr("disabled")

        status_el = wrapper.select_one(".text-gray-500")
        status_text = status_el.get_text(strip=True) if status_el else ""

        options[sku] = {
            "name": name,
            "category": category,
            "available": not (is_out_of_stock or is_disabled),
            "status_text": status_text,
        }

    return options


def run_check(config: dict, force_mail: bool = False):
    url = config["url"]
    logger.info(f"Crawling propain... ({url})")

    options = asyncio.run(fetch_options(url))

    if not options:
        logger.warning("No options found – page may not have loaded correctly.")
        return

    unavailable_count = sum(1 for o in options.values() if not o["available"])
    total = len(options)

    for sku, opt in options.items():
        if opt["available"]:
            logger.info(f"  {opt['name']} ({sku})  ->  available")
        else:
            logger.info(f"  {opt['name']} ({sku})  ->  UNAVAILABLE | \"{opt['status_text']}\"")

    logger.info(f"--- Status: {unavailable_count}/{total} parts unavailable")

    prev_state = load_state()
    save_state(options)

    if force_mail:
        logger.info("Sending test email with current status...")
        try:
            subject = send_notification(config, options, url)
            logger.info(f"Email sent: {subject}")
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
        return

    if prev_state is None:
        logger.info("First run – state saved, no email sent.")
        return

    if not has_changed(prev_state, options):
        logger.info("State unchanged – no email sent.")
        return

    logger.info("State changed – sending email...")
    try:
        subject = send_notification(config, options, url)
        logger.info(f"Email sent: {subject}")
    except Exception as e:
        logger.error(f"Failed to send email: {e}")


def install_browsers():
    import subprocess
    logger.info("Installing Playwright Chromium browser...")
    try:
        import playwright._impl._driver as driver
        driver_exe = driver.compute_driver_executable()
        subprocess.run([str(driver_exe), "install", "chromium"], check=True)
        logger.info("Chromium installed successfully.")
    except Exception as e:
        logger.error(f"Browser install failed: {e}")
        sys.exit(1)



def main():
    args = sys.argv[1:]
    command = args[0].lower() if args and not args[0].startswith("-") else None

    if command == "help":
        print(HELP_TEXT)
        return

    if command == "setup":
        install_browsers()
        return

    if command == "url":
        if len(args) < 2:
            print("Usage: crawler.exe url <new_url>")
            sys.exit(1)
        new_url = args[1]
        update_url(new_url)
        logger.info(f"URL updated: {new_url}")
        return

    if command == "testmail":
        config = get_config()
        run_check(config, force_mail=True)
        return

    # Default: run once or loop
    # Parse --interval flag
    interval = None
    for i, arg in enumerate(args):
        if arg == "--interval" and i + 1 < len(args):
            interval = int(args[i + 1])
        elif arg.startswith("--interval="):
            interval = int(arg.split("=", 1)[1])

    config = get_config()

    if interval:
        logger.info(f"Loop mode: checking every {interval} minutes")
        while True:
            run_check(config)
            logger.info(f"Next check in {interval} minutes. Press Ctrl+C to stop.")
            time.sleep(interval * 60)
    else:
        run_check(config)


def interactive_prompt():
    """Simple command prompt shown after a run – only in frozen exe mode."""
    config = None
    print("\n  Befehle: testmail | url <neue_url> | help | exit")
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line or line == "exit":
            break
        parts = line.split(None, 1)
        cmd = parts[0].lower()
        if cmd == "help":
            print(HELP_TEXT)
        elif cmd == "testmail":
            if config is None:
                config = get_config()
            run_check(config, force_mail=True)
        elif cmd == "url":
            if len(parts) < 2:
                print("Usage: url <neue_url>")
            else:
                update_url(parts[1])
                logger.info(f"URL updated: {parts[1]}")
                config = None  # reload on next use
        else:
            print(f"Unbekannter Befehl: {cmd}")


if __name__ == "__main__":
    _loop_mode = "--interval" in sys.argv
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Stopped by user.")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        if getattr(sys, "frozen", False):
            input("\nPress Enter to exit...")
    else:
        if getattr(sys, "frozen", False) and not _loop_mode:
            interactive_prompt()
