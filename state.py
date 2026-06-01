import json
import os
from datetime import datetime
from utils import get_base_dir

STATE_FILE = os.path.join(get_base_dir(), "last_state.json")


def load_state() -> dict | None:
    if not os.path.exists(STATE_FILE):
        return None
    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(options: dict) -> dict:
    all_available = all(opt["available"] for opt in options.values())
    state = {
        "last_check": datetime.now().isoformat(timespec="seconds"),
        "all_available": all_available,
        "options": options,
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    return state


def has_changed(prev_state: dict, current_options: dict) -> bool:
    prev_options = prev_state.get("options", {})
    if set(prev_options.keys()) != set(current_options.keys()):
        return True
    for sku, opt in current_options.items():
        if prev_options.get(sku, {}).get("available") != opt["available"]:
            return True
    return False
