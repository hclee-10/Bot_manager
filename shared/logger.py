from pathlib import Path
from datetime import datetime
import threading


class BotLogger:
    """
    Bot Manager 로그 관리자.

    기록 위치:
    - workspace/logs/system.log                      : 전체 공통 로그
    - workspace/projects/<project>/logs/system.log   : 프로젝트별 전체 로그
    - workspace/projects/<project>/logs/<bot>.log    : 프로젝트별 봇 로그
    """

    def __init__(self, gui=None):
        self.gui = gui
        self.global_log_dir = Path("workspace/logs")
        self.global_log_dir.mkdir(parents=True, exist_ok=True)
        self.global_log_file = self.global_log_dir / "system.log"

        self.project_log_dir = None
        self.lock = threading.Lock()

    def set_project_log_dir(self, log_dir):
        self.project_log_dir = Path(log_dir)
        self.project_log_dir.mkdir(parents=True, exist_ok=True)
        self.log(f"System: 프로젝트 로그 폴더 연결 → {self.project_log_dir}", "system")

    def clear_project_log_dir(self):
        self.project_log_dir = None

    def log(self, message: str, bot_key: str = "system"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        message = str(message)
        line = f"[{timestamp}] {message}"

        with self.lock:
            self._write_line(self.global_log_file, line)

            if self.project_log_dir:
                self._write_line(self.project_log_dir / "system.log", line)

                safe_bot_key = self._safe_name(bot_key or "system")
                self._write_line(self.project_log_dir / f"{safe_bot_key}.log", line)

        print(line)

        if self.gui:
            self.gui.log(message, bot_key)

    def _write_line(self, path, line):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def _safe_name(self, value):
        return "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in str(value))
