import calendar
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

class CalendarApp:
    def __init__(self, root):
        self.root = root
        self.root.title('Smart Calendar')
        self.year = date.today().year
        self.month = date.today().month
        self._build_ui()
        self.render_calendar()

    def _build_ui(self):
        top = ttk.Frame(self.root)
        top.pack(fill='x', padx=10, pady=10)
        ttk.Button(top, text='이전 달', command=self.prev_month).pack(side='left')
        self.title_label = ttk.Label(top, text='', font=('맑은 고딕', 16, 'bold'))
        self.title_label.pack(side='left', expand=True)
        ttk.Button(top, text='다음 달', command=self.next_month).pack(side='right')
        self.grid = ttk.Frame(self.root)
        self.grid.pack(fill='both', expand=True, padx=10, pady=10)

    def render_calendar(self):
        for child in self.grid.winfo_children():
            child.destroy()
        self.title_label.config(text=f'{self.year}년 {self.month}월')
        days = ['월','화','수','목','금','토','일']
        for col, d in enumerate(days):
            ttk.Label(self.grid, text=d, anchor='center').grid(row=0, column=col, sticky='nsew')
        month = calendar.monthcalendar(self.year, self.month)
        for r, week in enumerate(month, start=1):
            for c, day in enumerate(week):
                text = '' if day == 0 else str(day)
                ttk.Button(self.grid, text=text, command=lambda x=day: self.on_day(x)).grid(row=r, column=c, sticky='nsew', padx=2, pady=2)
        for c in range(7):
            self.grid.columnconfigure(c, weight=1)
        for r in range(7):
            self.grid.rowconfigure(r, weight=1)

    def on_day(self, day):
        if day:
            messagebox.showinfo('선택 날짜', f'{self.year}-{self.month:02d}-{day:02d}')

    def prev_month(self):
        self.month -= 1
        if self.month < 1:
            self.month = 12
            self.year -= 1
        self.render_calendar()

    def next_month(self):
        self.month += 1
        if self.month > 12:
            self.month = 1
            self.year += 1
        self.render_calendar()
