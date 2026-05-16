import tkinter as tk
from gui.main_window import BotManagerGUI


if __name__ == "__main__":
    root = tk.Tk()
    app = BotManagerGUI(root)
    root.mainloop()