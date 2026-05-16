from dataclasses import dataclass, asdict
from datetime import date
from uuid import uuid4


@dataclass
class Event:
    id: str
    date: str
    title: str
    start: str = '09:00'
    end: str = '10:00'
    content: str = ''

    @classmethod
    def create(cls, date_value, title, start='09:00', end='10:00', content=''):
        return cls(id=str(uuid4()), date=str(date_value), title=title, start=start, end=end, content=content)

    @classmethod
    def from_dict(cls, data):
        return cls(id=data.get('id') or str(uuid4()), date=data.get('date') or str(date.today()), title=data.get('title') or '', start=data.get('start') or '09:00', end=data.get('end') or '10:00', content=data.get('content') or '')

    def to_dict(self):
        return asdict(self)
