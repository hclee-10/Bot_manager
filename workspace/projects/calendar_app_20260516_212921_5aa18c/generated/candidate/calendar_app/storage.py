import json
from pathlib import Path

DATA_FILE = Path('calendar_data.json')

def load_events():
    if not DATA_FILE.exists():
        return []
    return json.loads(DATA_FILE.read_text(encoding='utf-8'))

def save_events(events):
    DATA_FILE.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding='utf-8')
