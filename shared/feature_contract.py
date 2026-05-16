from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List


class FeatureContractBuilder:
    """사용자 요구를 Design/Code/Run이 공유하는 기능 계약으로 변환한다."""

    def build(self, user_message: str = "", previous_results: Dict[str, Any] | None = None, design: Dict[str, Any] | None = None, context: Dict[str, Any] | None = None) -> Dict[str, Any]:
        previous_results = previous_results or {}
        design = design or {}
        context = context or {}
        evidence_text = self._collect_text(user_message, previous_results, design, context)
        lower = evidence_text.lower()

        def has_any(words: List[str]) -> bool:
            return any(w.lower() in lower for w in words)

        required = {}
        if has_any(["달력", "calendar", "월간", "month"]):
            required["calendar"] = self._feature(True, "월간 달력 화면, 이전/다음 달 이동, 오늘 날짜 표시", ["CalendarApp", "render_calendar", "prev_month", "next_month"])
        if has_any(["일정", "event", "추가", "수정", "삭제", "저장"]):
            required["event_crud"] = self._feature(True, "일정 추가/수정/삭제 및 저장", ["add_event", "delete_event", "save_events", "Event"])
        if has_any(["팝업", "popup", "toplevel", "dialog", "새로운 팝업", "새 팝업"]):
            required["event_add_popup"] = self._feature(True, "일정 추가/수정 UI는 메인 화면 인라인 입력이 아니라 Toplevel 팝업으로 제공", ["Toplevel", "open_event_popup", "event_popup", "grab_set"])
        if has_any(["요약 일정", "날짜 밑", "날짜 아래", "날짜 안", "달력 안", "셀", "summary"]):
            required["date_cell_event_summary"] = self._feature(True, "달력 날짜 셀 내부 또는 날짜 아래에 해당 날짜 일정 제목/개수 요약 표시", ["event_summary", "events_for_date", "summary_label", "cell_events"])
        if has_any(["24:00", "시간단위", "시간 단위", "직접입력", "직접 입력", "시간 선택", "combobox", "00:00"]):
            required["hourly_time_selector"] = self._feature(True, "시작/종료 시간은 직접 입력 Entry가 아니라 00:00~24:00 시간 선택 UI로 제공", ["Combobox", "time_options", "00:00", "24:00"])
        if has_any(["검색", "search", "찾아", "찾기"]):
            required["search"] = self._feature(True, "일정 제목/내용 기반 검색과 결과 목록 표시", ["search_events", "search_var", "search_results", "검색"])
        if has_any(["저장", "꺼", "다시", "storage", "json", "sqlite"]):
            required["storage"] = self._feature(True, "앱 종료 후 다시 실행해도 일정 데이터 유지", ["load_events", "save_events", "json", "events.json"])
        if not required:
            required["basic_app"] = self._feature(True, "실행 가능한 기본 앱", ["main", "Tk"])

        required_files = self._recommended_files(required, design)
        return {
            "contract_version": "1.0",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source_message": user_message,
            "required_features": required,
            "required_files": required_files,
            "verification_policy": {
                "fail_run_if_required_feature_missing": True,
                "verify_candidate_files": True,
                "verify_runtime_launch": True,
            },
            "notes": [
                "이 계약은 Design, Code, Run, Review가 공유하는 기준이다.",
                "Code Bot은 required_features를 구현해야 하고 Run Bot은 이를 검증해야 한다.",
            ],
        }

    def merge(self, base: Dict[str, Any], extra: Dict[str, Any]) -> Dict[str, Any]:
        base = base or {}
        extra = extra or {}
        merged = {**base, **extra}
        merged["required_features"] = {**(base.get("required_features") or {}), **(extra.get("required_features") or {})}
        merged["required_files"] = list(dict.fromkeys((base.get("required_files") or []) + (extra.get("required_files") or [])))
        return merged

    def _feature(self, required: bool, description: str, evidence_tokens: List[str]) -> Dict[str, Any]:
        return {"required": required, "description": description, "evidence_tokens": evidence_tokens}

    def _collect_text(self, *items) -> str:
        chunks = []
        def visit(obj):
            if obj is None:
                return
            if isinstance(obj, str):
                chunks.append(obj)
            elif isinstance(obj, dict):
                for k, v in obj.items():
                    if k == "data":
                        continue
                    visit(k); visit(v)
            elif isinstance(obj, (list, tuple, set)):
                for item in obj:
                    visit(item)
            else:
                chunks.append(str(obj))
        for item in items:
            visit(item)
        return "\n".join(chunks)

    def _recommended_files(self, required: Dict[str, Any], design: Dict[str, Any]) -> List[str]:
        files = []
        for key in ["target_files", "new_files", "modify_files"]:
            for item in design.get(key, []) or []:
                normalized = self.normalize_candidate_path(str(item))
                if normalized and normalized not in files:
                    files.append(normalized)
        if any(k in required for k in ["calendar", "event_crud", "search", "event_add_popup"]):
            for item in ["main.py", "calendar_app/__init__.py", "calendar_app/models.py", "calendar_app/storage.py", "calendar_app/ui.py"]:
                if item not in files:
                    files.append(item)
        return files or ["main.py"]

    def normalize_candidate_path(self, value: str) -> str:
        value = value.replace("\\", "/")
        for token in ["generated/candidate/", "workspace/generated/candidate/"]:
            if token in value:
                value = value.split(token, 1)[1]
        if ":/" in value:
            m = re.search(r"(calendar_app/.*|main\.py)$", value)
            if m:
                value = m.group(1)
            else:
                value = value.rsplit("/", 1)[-1]
        return value.strip("/")
