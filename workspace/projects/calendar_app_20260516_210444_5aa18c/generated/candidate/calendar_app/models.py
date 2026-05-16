from dataclasses import dataclass

@dataclass
class Event:
    id: str
    title: str
    date: str
    start_time: str = ''
    end_time: str = ''
    memo: str = ''
    category: str = 'default'
