import tkinter as tk
from calendar_app.ui import CalendarApp

def main():
    root = tk.Tk()
    root.geometry('900x650')
    CalendarApp(root)
    root.mainloop()

if __name__ == '__main__':
    main()
