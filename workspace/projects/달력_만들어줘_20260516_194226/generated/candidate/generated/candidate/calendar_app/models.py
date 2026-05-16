from dataclasses import dataclass
from typing import Optional


@dataclass
class CalendarEvent:
    id: Optional[int]
    title: str
    event_date: str
    memo: str = ''
