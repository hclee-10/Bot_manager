# GENERATED_BY_CODE_BOT: calendar_ui_event_crud_search
import calendar
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
from calendar_app.models import Event
from calendar_app.storage import load_events, save_events, search_events


class CalendarApp:
    def __init__(self, root):
        self.root = root
        self.root.title('Smart Calendar - 일정 추가/검색 지원')
        self.year = date.today().year
        self.month = date.today().month
        self.selected_date = date.today().isoformat()
        self.events = load_events()
        self._build_ui()
        self.render_calendar()
        self.refresh_event_list()

    def _build_ui(self):
        top = ttk.Frame(self.root)
        top.pack(fill='x', padx=10, pady=10)
        ttk.Button(top, text='이전 달', command=self.prev_month).pack(side='left')
        self.title_label = ttk.Label(top, text='', font=('맑은 고딕', 16, 'bold'))
        self.title_label.pack(side='left', expand=True)
        ttk.Button(top, text='오늘', command=self.go_today).pack(side='right', padx=(4, 0))
        ttk.Button(top, text='다음 달', command=self.next_month).pack(side='right')

        body = ttk.Frame(self.root)
        body.pack(fill='both', expand=True, padx=10, pady=10)

        self.grid = ttk.Frame(body)
        self.grid.pack(side='left', fill='both', expand=True)

        side = ttk.Frame(body, width=340)
        side.pack(side='right', fill='y', padx=(12, 0))

        self.selected_label = ttk.Label(side, text='', font=('맑은 고딕', 12, 'bold'))
        self.selected_label.pack(fill='x', pady=(0, 6))

        form = ttk.LabelFrame(side, text='일정 추가 / 수정')
        form.pack(fill='x', pady=(0, 8))

        ttk.Label(form, text='제목').grid(row=0, column=0, sticky='w', padx=6, pady=4)
        self.title_entry = ttk.Entry(form)
        self.title_entry.grid(row=0, column=1, sticky='ew', padx=6, pady=4)

        ttk.Label(form, text='시작').grid(row=1, column=0, sticky='w', padx=6, pady=4)
        self.start_entry = ttk.Entry(form)
        self.start_entry.grid(row=1, column=1, sticky='ew', padx=6, pady=4)

        ttk.Label(form, text='종료').grid(row=2, column=0, sticky='w', padx=6, pady=4)
        self.end_entry = ttk.Entry(form)
        self.end_entry.grid(row=2, column=1, sticky='ew', padx=6, pady=4)

        ttk.Label(form, text='내용').grid(row=3, column=0, sticky='nw', padx=6, pady=4)
        self.memo_entry = tk.Text(form, height=4, width=24)
        self.memo_entry.grid(row=3, column=1, sticky='ew', padx=6, pady=4)
        form.columnconfigure(1, weight=1)

        btns = ttk.Frame(side)
        btns.pack(fill='x', pady=(0, 8))
        ttk.Button(btns, text='일정 추가', command=self.add_event).pack(side='left', fill='x', expand=True)
        ttk.Button(btns, text='선택 삭제', command=self.delete_selected_event).pack(side='left', fill='x', expand=True, padx=(4, 0))

        ttk.Label(side, text='선택 날짜 일정').pack(anchor='w')
        self.event_list = tk.Listbox(side, height=8)
        self.event_list.pack(fill='both', expand=False, pady=(2, 8))

        search_box = ttk.LabelFrame(side, text='일정 검색')
        search_box.pack(fill='both', expand=True)
        search_row = ttk.Frame(search_box)
        search_row.pack(fill='x', padx=6, pady=6)
        self.search_entry = ttk.Entry(search_row)
        self.search_entry.pack(side='left', fill='x', expand=True)
        ttk.Button(search_row, text='검색', command=self.run_search).pack(side='left', padx=(4, 0))
        ttk.Button(search_row, text='초기화', command=self.clear_search).pack(side='left', padx=(4, 0))

        self.search_result = tk.Listbox(search_box, height=8)
        self.search_result.pack(fill='both', expand=True, padx=6, pady=(0, 6))
        self.search_result.bind('<Double-Button-1>', lambda _e: self.open_search_result())
        self.search_status = ttk.Label(search_box, text='검색어를 입력하세요.')
        self.search_status.pack(fill='x', padx=6, pady=(0, 6))
        self._search_matches = []

    def render_calendar(self):
        for child in self.grid.winfo_children():
            child.destroy()
        self.title_label.config(text=f'{self.year}년 {self.month}월')
        self.selected_label.config(text=f'선택 날짜: {self.selected_date}')
        days = ['월', '화', '수', '목', '금', '토', '일']
        for col, d in enumerate(days):
            ttk.Label(self.grid, text=d, anchor='center', font=('맑은 고딕', 10, 'bold')).grid(row=0, column=col, sticky='nsew')
        month = calendar.monthcalendar(self.year, self.month)
        today_text = date.today().isoformat()
        for r, week in enumerate(month, start=1):
            for c, day in enumerate(week):
                if day == 0:
                    ttk.Label(self.grid, text='').grid(row=r, column=c, sticky='nsew', padx=2, pady=2)
                    continue
                day_text = f'{self.year}-{self.month:02d}-{day:02d}'
                count = sum(1 for event in self.events if event.date == day_text)
                label = str(day) if count == 0 else f'{day}\n일정 {count}'
                style_text = label + ('\n오늘' if day_text == today_text else '')
                ttk.Button(self.grid, text=style_text, command=lambda x=day: self.select_day(x)).grid(row=r, column=c, sticky='nsew', padx=2, pady=2)
        for c in range(7):
            self.grid.columnconfigure(c, weight=1)
        for r in range(7):
            self.grid.rowconfigure(r, weight=1)

    def select_day(self, day):
        if not day:
            return
        self.selected_date = f'{self.year}-{self.month:02d}-{day:02d}'
        self.selected_label.config(text=f'선택 날짜: {self.selected_date}')
        self.refresh_event_list()

    def refresh_event_list(self):
        self.event_list.delete(0, tk.END)
        for event in self.events_for_selected_date():
            time_text = f'{event.start_time}-{event.end_time}'.strip('-')
            self.event_list.insert(tk.END, f'{time_text} {event.title}')
        self.render_calendar()

    def events_for_selected_date(self):
        return [event for event in self.events if event.date == self.selected_date]

    def add_event(self):
        title = self.title_entry.get().strip()
        if not title:
            messagebox.showinfo('입력 필요', '일정 제목을 입력하세요.')
            return
        memo = self.memo_entry.get('1.0', tk.END).strip()
        event = Event.create(
            title=title,
            date=self.selected_date,
            start_time=self.start_entry.get().strip(),
            end_time=self.end_entry.get().strip(),
            memo=memo,
        )
        self.events.append(event)
        save_events(self.events)
        self.title_entry.delete(0, tk.END)
        self.start_entry.delete(0, tk.END)
        self.end_entry.delete(0, tk.END)
        self.memo_entry.delete('1.0', tk.END)
        self.refresh_event_list()
        messagebox.showinfo('저장 완료', '일정이 추가되었습니다.')

    def delete_selected_event(self):
        idx = self.event_list.curselection()
        if not idx:
            messagebox.showinfo('선택 필요', '삭제할 일정을 선택하세요.')
            return
        selected_events = self.events_for_selected_date()
        event = selected_events[idx[0]]
        self.events = [item for item in self.events if item.id != event.id]
        save_events(self.events)
        self.refresh_event_list()

    def run_search(self):
        keyword = self.search_entry.get().strip()
        self.search_result.delete(0, tk.END)
        self._search_matches = []
        if not keyword:
            self.search_status.config(text='검색어를 입력하세요.')
            return
        self._search_matches = search_events(self.events, keyword)
        if not self._search_matches:
            self.search_status.config(text='검색 결과가 없습니다.')
            return
        for event in self._search_matches:
            memo = (event.memo[:20] + '...') if len(event.memo) > 20 else event.memo
            self.search_result.insert(tk.END, f'{event.date} {event.start_time} {event.title} - {memo}')
        self.search_status.config(text=f'검색 결과 {len(self._search_matches)}개')

    def clear_search(self):
        self.search_entry.delete(0, tk.END)
        self.search_result.delete(0, tk.END)
        self.search_status.config(text='검색어를 입력하세요.')
        self._search_matches = []

    def open_search_result(self):
        idx = self.search_result.curselection()
        if not idx:
            return
        event = self._search_matches[idx[0]]
        try:
            y, m, d = [int(x) for x in event.date.split('-')]
            self.year, self.month = y, m
            self.selected_date = event.date
            self.render_calendar()
            self.refresh_event_list()
            messagebox.showinfo('일정 상세', f'{event.date} {event.start_time}\n{event.title}\n\n{event.memo}')
        except Exception:
            messagebox.showinfo('일정 상세', f'{event.date} {event.start_time}\n{event.title}\n\n{event.memo}')

    def prev_month(self):
        self.month -= 1
        if self.month < 1:
            self.month = 12
            self.year -= 1
        self.render_calendar()
        self.refresh_event_list()

    def next_month(self):
        self.month += 1
        if self.month > 12:
            self.month = 1
            self.year += 1
        self.render_calendar()
        self.refresh_event_list()

    def go_today(self):
        today = date.today()
        self.year = today.year
        self.month = today.month
        self.selected_date = today.isoformat()
        self.render_calendar()
        self.refresh_event_list()
