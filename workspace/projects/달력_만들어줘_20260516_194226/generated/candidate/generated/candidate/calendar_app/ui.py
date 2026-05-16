import calendar
import tkinter as tk
from datetime import date
from tkinter import simpledialog, messagebox

from calendar_app.storage import EventStorage


class CalendarApp:
    def __init__(self, title='Smart Calendar'):
        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry('900x650')
        self.storage = EventStorage()
        today = date.today()
        self.year = today.year
        self.month = today.month
        self.selected_date = today.isoformat()
        self._build()
        self.refresh()

    def _build(self):
        top = tk.Frame(self.root)
        top.pack(fill='x', padx=10, pady=10)
        tk.Button(top, text='◀ 이전', command=self.prev_month).pack(side='left')
        self.title_label = tk.Label(top, font=('맑은 고딕', 16, 'bold'))
        self.title_label.pack(side='left', expand=True)
        tk.Button(top, text='다음 ▶', command=self.next_month).pack(side='right')
        tk.Button(top, text='오늘', command=self.go_today).pack(side='right', padx=5)
        body = tk.Frame(self.root)
        body.pack(fill='both', expand=True, padx=10, pady=5)
        self.calendar_frame = tk.Frame(body)
        self.calendar_frame.pack(side='left', fill='both', expand=True)
        right = tk.Frame(body, width=260)
        right.pack(side='right', fill='y', padx=(10, 0))
        tk.Label(right, text='선택 날짜 일정', font=('맑은 고딕', 12, 'bold')).pack(anchor='w')
        self.event_list = tk.Listbox(right, height=20)
        self.event_list.pack(fill='both', expand=True, pady=5)
        tk.Button(right, text='일정 추가', command=self.add_event).pack(fill='x')
        tk.Button(right, text='일정 삭제', command=self.delete_event).pack(fill='x', pady=4)

    def refresh(self):
        self.title_label.config(text=f'{self.year}년 {self.month}월')
        for widget in self.calendar_frame.winfo_children():
            widget.destroy()
        days = ['일', '월', '화', '수', '목', '금', '토']
        for col, day in enumerate(days):
            tk.Label(self.calendar_frame, text=day, font=('맑은 고딕', 10, 'bold')).grid(row=0, column=col, sticky='nsew', padx=2, pady=2)
        cal = calendar.Calendar(firstweekday=6)
        for row, week in enumerate(cal.monthdatescalendar(self.year, self.month), start=1):
            for col, current in enumerate(week):
                text = str(current.day)
                if current.month != self.month:
                    text = f'({current.day})'
                btn = tk.Button(self.calendar_frame, text=text, height=3, command=lambda d=current: self.select_date(d))
                if current.isoformat() == self.selected_date:
                    btn.config(relief='sunken')
                btn.grid(row=row, column=col, sticky='nsew', padx=2, pady=2)
        for col in range(7):
            self.calendar_frame.columnconfigure(col, weight=1)
        self.refresh_events()

    def refresh_events(self):
        self.event_list.delete(0, tk.END)
        for event_id, title, event_date, memo in self.storage.list_events(self.selected_date):
            self.event_list.insert(tk.END, f'{event_id}: {title} {memo}')

    def select_date(self, d):
        self.selected_date = d.isoformat()
        self.refresh()

    def prev_month(self):
        self.month -= 1
        if self.month < 1:
            self.month = 12
            self.year -= 1
        self.refresh()

    def next_month(self):
        self.month += 1
        if self.month > 12:
            self.month = 1
            self.year += 1
        self.refresh()

    def go_today(self):
        today = date.today()
        self.year = today.year
        self.month = today.month
        self.selected_date = today.isoformat()
        self.refresh()

    def add_event(self):
        title = simpledialog.askstring('일정 추가', '일정 제목을 입력하세요:')
        if not title:
            return
        memo = simpledialog.askstring('메모', '메모를 입력하세요:', initialvalue='') or ''
        self.storage.add_event(title, self.selected_date, memo)
        self.refresh_events()

    def delete_event(self):
        selection = self.event_list.curselection()
        if not selection:
            messagebox.showinfo('삭제', '삭제할 일정을 선택하세요.')
            return
        text = self.event_list.get(selection[0])
        event_id = int(text.split(':', 1)[0])
        self.storage.delete_event(event_id)
        self.refresh_events()

    def run(self):
        self.root.mainloop()
