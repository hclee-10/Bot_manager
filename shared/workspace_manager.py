import json
import re
import hashlib
from pathlib import Path
from datetime import datetime


class WorkspaceManager:
    """
    프로젝트별 작업 기록 관리자.

    새 정책:
    - 실행 산출물은 workspace/projects/<safe_slug>/ 아래에만 만든다.
    - 폴더명은 ASCII 기반으로 안전하게 만든다.
    - 한글/긴 제목은 project_metadata.json의 title에 보존한다.
    """

    def __init__(self, base_dir="workspace"):
        self.base_dir = Path(base_dir)
        self.projects_dir = self.base_dir / "projects"
        self.current_project_dir = None
        self.current_project_metadata = {}
        self.ensure_base_workspace()

    def ensure_base_workspace(self):
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def start_project(self, user_message):
        project_slug = self._make_project_slug(user_message)
        self.current_project_dir = self.projects_dir / project_slug
        for path in [
            self.current_project_dir,
            self.current_project_dir / "tasks",
            self.current_project_dir / "logs",
            self.current_project_dir / "generated",
            self.current_project_dir / "generated" / "candidate",
            self.current_project_dir / "generated" / "original_snapshot",
            self.current_project_dir / "generated" / "outputs",
        ]:
            path.mkdir(parents=True, exist_ok=True)
        self.current_project_metadata = {
            "project_slug": project_slug,
            "title": self._make_project_title(user_message),
            "user_message": user_message,
            "created_at": self._now(),
            "paths": self.get_project_paths(),
        }
        self.save_json("project_metadata.json", self.current_project_metadata)
        return self.current_project_metadata

    def open_project(self, project_dir):
        project_dir = Path(project_dir)
        self.current_project_dir = project_dir
        for path in [
            self.current_project_dir,
            self.current_project_dir / "tasks",
            self.current_project_dir / "logs",
            self.current_project_dir / "generated",
            self.current_project_dir / "generated" / "candidate",
            self.current_project_dir / "generated" / "original_snapshot",
            self.current_project_dir / "generated" / "outputs",
        ]:
            path.mkdir(parents=True, exist_ok=True)

        metadata_path = self.current_project_dir / "project_metadata.json"
        if metadata_path.exists():
            try:
                self.current_project_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            except Exception:
                self.current_project_metadata = {}
        if not self.current_project_metadata:
            self.current_project_metadata = {
                "project_slug": self.current_project_dir.name,
                "title": self.current_project_dir.name,
                "user_message": "loaded existing project",
                "created_at": self._now(),
            }
        self.current_project_metadata["paths"] = self.get_project_paths()
        self.save_json("project_metadata.json", self.current_project_metadata)
        return self.current_project_metadata

    def load_previous_phase_results(self):
        results = {}
        if not self.current_project_dir:
            return results
        tasks_dir = self.current_project_dir / "tasks"
        for phase in ["goal", "design", "code", "run", "review", "repair"]:
            path = tasks_dir / f"latest_{phase}_result.json"
            if not path.exists():
                continue
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(record, dict) and "result" in record:
                    results[phase] = record.get("result")
            except Exception:
                pass
        return results

    def ensure_current_project(self, user_message="untitled_project"):
        if not self.current_project_dir:
            return self.start_project(user_message)
        self.current_project_metadata["paths"] = self.get_project_paths()
        return self.current_project_metadata

    def get_project_metadata(self):
        if not self.current_project_metadata:
            self.ensure_current_project()
        return self.current_project_metadata

    def get_project_paths(self):
        if not self.current_project_dir:
            return {}
        return {
            "project_dir": str(self.current_project_dir),
            "tasks_dir": str(self.current_project_dir / "tasks"),
            "logs_dir": str(self.current_project_dir / "logs"),
            "generated_dir": str(self.current_project_dir / "generated"),
            "candidate_dir": str(self.current_project_dir / "generated" / "candidate"),
            "snapshot_dir": str(self.current_project_dir / "generated" / "original_snapshot"),
            "outputs_dir": str(self.current_project_dir / "generated" / "outputs"),
        }

    def project_path(self, relative_path):
        if not self.current_project_dir:
            self.start_project("untitled_project")
        return self.current_project_dir / relative_path

    def save_json(self, relative_path, data):
        path = self.project_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        safe_data = self._make_json_safe(data)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(safe_data, f, ensure_ascii=False, indent=2)
        return str(path)

    def append_jsonl(self, relative_path, data):
        path = self.project_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        safe_data = self._make_json_safe(data)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(safe_data, ensure_ascii=False) + "\n")
        return str(path)

    def save_user_message(self, message, context=None):
        record = {"type": "user_message", "message": message, "context": context or {}, "created_at": self._now()}
        self.append_jsonl("tasks/conversation_history.jsonl", record)
        self.save_json("tasks/latest_user_message.json", record)
        return record

    def save_phase_result(self, phase, result):
        record = {"type": "phase_result", "phase": phase, "result": result, "created_at": self._now()}
        self.append_jsonl("tasks/phase_results.jsonl", record)
        self.save_json(f"tasks/latest_{phase}_result.json", record)
        return record

    def save_current_state(self, state):
        record = {"type": "current_state", "state": state, "updated_at": self._now()}
        self.save_json("tasks/current_state.json", record)
        return record

    def _make_project_title(self, user_message):
        title = str(user_message).strip()
        return title[:80] if title else "untitled_project"

    def _infer_slug_prefix(self, user_message):
        text = str(user_message).lower()
        rules = [
            (("달력", "calendar", "일정"), "calendar_app"),
            (("메모", "memo", "note"), "memo_app"),
            (("게임", "game"), "game_app"),
            (("채팅", "chat"), "chat_app"),
            (("계산", "calculator"), "calculator_app"),
            (("todo", "투두", "할일"), "todo_app"),
        ]
        for keywords, slug in rules:
            if any(k in text for k in keywords):
                return slug
        ascii_part = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
        return ascii_part[:24] if ascii_part else "bot_project"

    def _make_project_slug(self, user_message):
        prefix = self._infer_slug_prefix(user_message)
        digest = hashlib.sha1(str(user_message).encode("utf-8")).hexdigest()[:6]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{prefix}_{timestamp}_{digest}"

    def _make_json_safe(self, obj, seen=None, depth=0, max_depth=10):
        if seen is None:
            seen = set()
        if depth > max_depth:
            return "<max_depth_exceeded>"
        if obj is None or isinstance(obj, (str, int, float, bool)):
            return obj
        obj_id = id(obj)
        if obj_id in seen:
            return "<circular_reference>"
        if isinstance(obj, dict):
            seen.add(obj_id)
            safe = {}
            for key, value in obj.items():
                if key == "data":
                    continue
                safe[str(key)] = self._make_json_safe(value, seen, depth + 1, max_depth)
            seen.remove(obj_id)
            return safe
        if isinstance(obj, (list, tuple, set)):
            seen.add(obj_id)
            safe_list = [self._make_json_safe(item, seen, depth + 1, max_depth) for item in obj]
            seen.remove(obj_id)
            return safe_list
        return str(obj)

    def _now(self):
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
