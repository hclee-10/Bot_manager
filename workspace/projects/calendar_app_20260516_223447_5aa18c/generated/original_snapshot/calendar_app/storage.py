# GENERATED_BY_CODE_BOT: calendar_storage_event_search
import json
from pathlib import Path
from calendar_app.models import Event

DATA_DIR = Path.home() / '.bot_manager_calendar_app'
DATA_FILE = DATA_DIR / 'events.json'

def load_events():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        return []
    try:
        raw = json.loads(DATA_FILE.read_text(encoding='utf-8'))
    except Exception:
        return []
    return [Event.from_dict(item) for item in raw if isinstance(item, dict)]

def save_events(events):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    data = [event.to_dict() if hasattr(event, 'to_dict') else dict(event) for event in events]
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

def search_events(events, keyword):
    keyword = (keyword or '').strip().casefold()
    if not keyword:
        return []
    results = []
    for event in events:
        haystack = f'{event.title} {event.memo} {event.date} {event.start_time} {event.end_time}'.casefold()
        if keyword in haystack:
            results.append(event)
    return sorted(results, key=lambda e: (e.date, e.start_time, e.title))
