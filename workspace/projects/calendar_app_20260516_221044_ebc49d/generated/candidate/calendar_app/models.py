# GENERATED_BY_CODE_BOT: calendar_models_event_search
from dataclasses import dataclass, asdict
from uuid import uuid4

@dataclass
class Event:
    id: str
    title: str
    date: str
    start_time: str = ''
    end_time: str = ''
    memo: str = ''
    category: str = 'default'

    @classmethod
    def create(cls, title, date, start_time='', end_time='', memo='', category='default'):
        return cls(str(uuid4()), title, date, start_time, end_time, memo, category)

    @classmethod
    def from_dict(cls, data):
        return cls(
            id=str(data.get('id') or uuid4()),
            title=str(data.get('title', '')),
            date=str(data.get('date', '')),
            start_time=str(data.get('start_time', '')),
            end_time=str(data.get('end_time', '')),
            memo=str(data.get('memo', data.get('content', ''))),
            category=str(data.get('category', 'default')),
        )

    def to_dict(self):
        return asdict(self)
