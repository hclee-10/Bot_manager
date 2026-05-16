import json
from pathlib import Path
from .models import Event

DATA_DIR = Path.home() / '.bot_manager_calendar'
DATA_FILE = DATA_DIR / 'events.json'


def load_events():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        return []
    try:
        raw = json.loads(DATA_FILE.read_text(encoding='utf-8'))
    except Exception:
        return []
    return [Event.from_dict(item) for item in raw]


def save_events(events):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps([event.to_dict() for event in events], ensure_ascii=False, indent=2), encoding='utf-8')
