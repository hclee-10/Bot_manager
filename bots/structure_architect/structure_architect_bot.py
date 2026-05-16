from shared.ai_client import AIClient
from shared.feature_contract import FeatureContractBuilder


class StructureArchitectBot:
    """구조 설계 봇: 결과에 feature_contract를 반드시 포함한다."""

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(logger=logger, model_env_name="STRUCTURE_ARCHITECT_OPENAI_MODEL")
        self.contract_builder = FeatureContractBuilder()

    def run(self, input_data):
        fallback = self._fallback(input_data)
        system_prompt = """
너는 Bot Manager의 Structure Architect Bot이다.
구현 전에 구조 설계를 만든다. 반드시 JSON object만 출력한다.
형식:
{
  "success": true,
  "bot": "StructureArchitectBot",
  "message": "구조 설계 완료",
  "design": {
    "target_files": ["main.py", "calendar_app/ui.py"],
    "new_files": [],
    "modify_files": [],
    "design_notes": ["..."],
    "feature_contract": {
      "required_features": {
        "event_add_popup": {"required": true, "description": "...", "evidence_tokens": ["Toplevel"]}
      },
      "required_files": ["main.py", "calendar_app/ui.py"],
      "verification_policy": {"fail_run_if_required_feature_missing": true}
    },
    "feature_diagram": {"title": "...", "nodes": [], "edges": []},
    "gui_mockup": {"window_title": "...", "layout": [], "notes": []},
    "class_or_function_plan": []
  }
}
중요:
- 사용자가 말한 세부 요구사항을 feature_contract.required_features에 반드시 보존한다.
- '팝업 일정 추가', '날짜 셀 요약 일정', '24:00 기준 시간 선택', '검색' 같은 요구는 각각 별도 feature로 분리한다.
- target_files에 generated/candidate 경로를 넣지 말고 프로젝트 상대 경로만 넣는다.
"""
        payload = {
            "user_message": input_data.get("user_message", ""),
            "context": input_data.get("context") or {},
            "previous_results": input_data.get("previous_results") or {},
        }
        result = self.ai.json_task(system_prompt, payload, fallback)
        result.setdefault("success", True)
        result.setdefault("bot", "StructureArchitectBot")
        result.setdefault("message", "구조 설계 완료")
        design = result.setdefault("design", {})
        contract = self.contract_builder.build(
            input_data.get("user_message", ""),
            input_data.get("previous_results") or {},
            design,
            input_data.get("context") or {},
        )
        design["feature_contract"] = self.contract_builder.merge(contract, design.get("feature_contract") or {})
        design["target_files"] = self._normalize_files(design.get("target_files") or design["feature_contract"].get("required_files") or [])
        if not design.get("new_files") and not design.get("modify_files"):
            design["new_files"] = design["target_files"]
        if self.logger:
            self.logger.log("Structure Architect: 구조 설계 완료 / feature_contract 포함", "structure_architect")
        return result

    def _fallback(self, input_data):
        user_message = input_data.get("user_message", "")
        previous_results = input_data.get("previous_results") or {}
        contract = self.contract_builder.build(user_message, previous_results, {}, input_data.get("context") or {})
        target_files = contract.get("required_files") or ["main.py"]
        design = {
            "target_files": target_files,
            "new_files": target_files,
            "modify_files": [],
            "design_notes": [
                "AI 설계 JSON 파싱 실패 또는 비활성화 시에도 feature_contract를 기준으로 구현한다.",
                "Code Bot은 feature_contract.required_features를 구현해야 한다.",
                "Run Bot은 feature_contract를 검증해야 한다.",
            ],
            "feature_contract": contract,
            "feature_diagram": self._fallback_diagram(contract),
            "gui_mockup": self._fallback_mockup(contract),
            "class_or_function_plan": [
                {"file": file, "target": "module", "change": "feature_contract를 만족하는 후보 코드를 생성한다."}
                for file in target_files
            ],
        }
        return {"success": True, "bot": "StructureArchitectBot", "message": "규칙 기반 구조 설계 초안 생성 완료", "design": design}

    def _normalize_files(self, files):
        result = []
        for item in files:
            normalized = self.contract_builder.normalize_candidate_path(str(item))
            if normalized and normalized not in result:
                result.append(normalized)
        return result or ["main.py"]

    def _fallback_diagram(self, contract):
        nodes = [{"id": "app", "label": "앱", "type": "root"}]
        edges = []
        for name, spec in (contract.get("required_features") or {}).items():
            nodes.append({"id": name, "label": spec.get("description", name), "type": "feature"})
            edges.append({"from": "app", "to": name, "label": "포함"})
        return {"title": "Feature Contract 기반 기능 구성도", "nodes": nodes, "edges": edges}

    def _fallback_mockup(self, contract):
        widgets = []
        req = contract.get("required_features") or {}
        if req.get("date_cell_event_summary"):
            widgets.append("날짜 셀 내부 일정 요약 라벨")
        if req.get("event_add_popup"):
            widgets.append("일정 추가 팝업 버튼")
        if req.get("hourly_time_selector"):
            widgets.append("00:00~24:00 시간 선택 콤보박스")
        if req.get("search"):
            widgets.append("검색 입력창과 검색 결과 목록")
        return {
            "window_title": "Feature Contract 기반 GUI 목업",
            "layout": [
                {"area": "상단", "widgets": ["이전 달", "현재 월", "다음 달", "오늘"]},
                {"area": "중앙", "widgets": ["월간 달력 그리드"] + widgets},
                {"area": "보조", "widgets": ["선택 날짜 일정 목록"]},
            ],
            "notes": ["목업은 feature_contract의 필수 기능을 기준으로 생성된다."],
        }
