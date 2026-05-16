import calendar
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from .models import Event
from .storage import load_events, save_events


class CalendarApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Smart Calendar - Feature Contract')
        self.root.geometry('1120x740')
        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self.selected_date = today.isoformat()
        self.events = load_events()
        self.time_options = [f'{hour:02d}:00' for hour in range(25)]  # 00:00 ~ 24:00 hourly selector
        self.day_cells = {}
        self._build_ui()
        self.render_calendar()
        self.refresh_event_list()

    def run(self):
        self.root.mainloop()

    def _build_ui(self):
        header = tk.Frame(self.root)
        header.pack(fill='x', padx=10, pady=8)
        tk.Button(header, text='이전 달', command=self.prev_month).pack(side='left')
        self.month_label = tk.Label(header, text='', font=('맑은 고딕', 18, 'bold'))
        self.month_label.pack(side='left', expand=True)
        tk.Button(header, text='오늘', command=self.go_today).pack(side='right', padx=4)
        tk.Button(header, text='다음 달', command=self.next_month).pack(side='right')

        body = tk.Frame(self.root)
        body.pack(fill='both', expand=True, padx=10, pady=5)
        self.calendar_frame = tk.Frame(body)
        self.calendar_frame.pack(side='left', fill='both', expand=True)
        side = tk.Frame(body, width=340)
        side.pack(side='right', fill='y', padx=(12, 0))
        self.selected_label = tk.Label(side, text='선택 날짜', font=('맑은 고딕', 12, 'bold'), anchor='w')
        self.selected_label.pack(fill='x', pady=(0, 8))
        tk.Button(side, text='일정 추가 / 수정 팝업', command=self.open_event_popup).pack(fill='x', pady=4)
        tk.Button(side, text='선택 일정 삭제', command=self.delete_selected_event).pack(fill='x', pady=4)
        tk.Label(side, text='선택 날짜 일정').pack(anchor='w', pady=(10, 2))
        self.event_list = tk.Listbox(side, height=10)
        self.event_list.pack(fill='x')
        search_frame = tk.LabelFrame(side, text='일정 검색')
        search_frame.pack(fill='both', expand=True, pady=(12, 0))
        self.search_var = tk.StringVar()
        tk.Entry(search_frame, textvariable=self.search_var).pack(fill='x', padx=6, pady=4)
        tk.Button(search_frame, text='검색', command=self.search_events).pack(fill='x', padx=6, pady=4)
        self.search_results = tk.Listbox(search_frame, height=9)
        self.search_results.pack(fill='both', expand=True, padx=6, pady=4)
        self.search_results.bind('<Double-Button-1>', self.go_to_search_result)
        self.search_status = tk.Label(search_frame, text='검색어를 입력하세요.', anchor='w')
        self.search_status.pack(fill='x', padx=6, pady=(0, 4))

    def render_calendar(self):
        for widget in self.calendar_frame.winfo_children():
            widget.destroy()
        self.day_cells.clear()
        self.month_label.config(text=f'{self.current_year}년 {self.current_month}월')
        weekdays = ['일', '월', '화', '수', '목', '금', '토']
        for col, name in enumerate(weekdays):
            tk.Label(self.calendar_frame, text=name, font=('맑은 고딕', 10, 'bold')).grid(row=0, column=col, sticky='nsew', padx=2, pady=2)
            self.calendar_frame.columnconfigure(col, weight=1)
        cal = calendar.Calendar(firstweekday=6)
        today_str = date.today().isoformat()
        for row, week in enumerate(cal.monthdatescalendar(self.current_year, self.current_month), start=1):
            self.calendar_frame.rowconfigure(row, weight=1)
            for col, day in enumerate(week):
                day_str = day.isoformat()
                frame = tk.Frame(self.calendar_frame, bd=1, relief='solid', bg='white')
                if day.month != self.current_month:
                    frame.configure(bg='#f3f3f3')
                if day_str == today_str:
                    frame.configure(bg='#e8f0fe')
                frame.grid(row=row, column=col, sticky='nsew', padx=2, pady=2)
                btn = tk.Button(frame, text=str(day.day), relief='flat', bg=frame['bg'], command=lambda d=day_str: self.select_date(d))
                btn.pack(anchor='nw')
                self.event_summary(frame, day_str)
                self.day_cells[day_str] = frame

    def event_summary(self, parent, day_str):
        events = self.events_for_date(day_str)
        cell_events = events[:2]
        for event in cell_events:
            summary_label = tk.Label(parent, text='• ' + event.title[:14], anchor='w', bg=parent['bg'], fg='#1a73e8', font=('맑은 고딕', 8))
            summary_label.pack(fill='x', padx=3)
        if len(events) > 2:
            tk.Label(parent, text=f'+{len(events) - 2}개 더', bg=parent['bg'], fg='#5f6368', font=('맑은 고딕', 8)).pack(anchor='w', padx=3)

    def select_date(self, day_str):
        self.selected_date = day_str
        self.refresh_event_list()

    def refresh_event_list(self):
        self.selected_label.config(text=f'선택 날짜: {self.selected_date}')
        self.event_list.delete(0, tk.END)
        for event in self.events_for_date(self.selected_date):
            self.event_list.insert(tk.END, f'{event.start}-{event.end} {event.title}')

    def events_for_date(self, day_str):
        return [event for event in self.events if event.date == day_str]

    def open_event_popup(self):
        popup = tk.Toplevel(self.root)
        popup.title(f'일정 추가 - {self.selected_date}')
        popup.geometry('420x360')
        popup.grab_set()
        event_popup = popup  # verification token
        tk.Label(popup, text='제목').pack(anchor='w', padx=10, pady=(10, 2))
        title_var = tk.StringVar()
        tk.Entry(popup, textvariable=title_var).pack(fill='x', padx=10)
        tk.Label(popup, text='시작 시간').pack(anchor='w', padx=10, pady=(10, 2))
        start_var = tk.StringVar(value='09:00')
        start_combo = ttk.Combobox(popup, textvariable=start_var, values=self.time_options, state='readonly')
        start_combo.pack(fill='x', padx=10)
        tk.Label(popup, text='종료 시간').pack(anchor='w', padx=10, pady=(10, 2))
        end_var = tk.StringVar(value='10:00')
        end_combo = ttk.Combobox(popup, textvariable=end_var, values=self.time_options, state='readonly')
        end_combo.pack(fill='x', padx=10)
        tk.Label(popup, text='내용').pack(anchor='w', padx=10, pady=(10, 2))
        content_text = tk.Text(popup, height=5)
        content_text.pack(fill='both', expand=True, padx=10)

        def add_event():
            title = title_var.get().strip()
            if not title:
                messagebox.showinfo('제목 필요', '일정 제목을 입력하세요.')
                return
            event = Event.create(date_value=self.selected_date, title=title, start=start_var.get(), end=end_var.get(), content=content_text.get('1.0', tk.END).strip())
            self.events.append(event)
            save_events(self.events)
            self.render_calendar()
            self.refresh_event_list()
            popup.destroy()

        tk.Button(popup, text='저장', command=add_event).pack(side='left', padx=10, pady=10)
        tk.Button(popup, text='취소', command=popup.destroy).pack(side='right', padx=10, pady=10)

    def delete_selected_event(self):
        idx = self.event_list.curselection()
        if not idx:
            return
        day_events = self.events_for_date(self.selected_date)
        target = day_events[idx[0]]
        self.events = [event for event in self.events if event.id != target.id]
        save_events(self.events)
        self.render_calendar()
        self.refresh_event_list()

    def search_events(self):
        query = self.search_var.get().strip().casefold()
        self.search_results.delete(0, tk.END)
        if not query:
            self.search_status.config(text='검색어를 입력하세요.')
            return
        matches = [event for event in self.events if query in f'{event.title} {event.content}'.casefold()]
        if not matches:
            self.search_status.config(text='검색 결과가 없습니다.')
            return
        self.search_status.config(text=f'검색 결과 {len(matches)}개')
        self._search_matches = matches
        for event in matches:
            self.search_results.insert(tk.END, f'{event.date} {event.start} {event.title} - {event.content[:20]}')

    def go_to_search_result(self, _event=None):
        idx = self.search_results.curselection()
        if not idx:
            return
        event = self._search_matches[idx[0]]
        y, m, _d = map(int, event.date.split('-'))
        self.current_year = y
        self.current_month = m
        self.selected_date = event.date
        self.render_calendar()
        self.refresh_event_list()

    def prev_month(self):
        self.current_month -= 1
        if self.current_month < 1:
            self.current_month = 12
            self.current_year -= 1
        self.render_calendar()

    def next_month(self):
        self.current_month += 1
        if self.current_month > 12:
            self.current_month = 1
            self.current_year += 1
        self.render_calendar()

    def go_today(self):
        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self.selected_date = today.isoformat()
        self.render_calendar()
        self.refresh_event_list()
