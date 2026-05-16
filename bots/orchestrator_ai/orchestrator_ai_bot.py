from shared.ai_client import AIClient
from shared.config import config


class OrchestratorAIBot:
    """메인 오케스트레이터의 LLM 라우터."""

    VALID_PHASES = {"goal", "design", "code", "run", "review", "repair"}

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(logger=logger, model_env_name="ORCHESTRATOR_MODEL", default_model="gpt-5.4-mini")

    def decide(self, user_message, context_payload=None, state=None):
        context_payload = context_payload or {}
        state = state or {}
        fallback = self._fallback_decision(user_message, context_payload, state)
        if not config.get_bool("ORCHESTRATOR_ROUTER_AI_ENABLED", True):
            return fallback
        system_prompt = """
너는 Bot Manager의 메인 오케스트레이터 AI다.
사용자와 대화하듯 의도를 이해하고 다음 작업 위치를 결정한다.

반드시 JSON object만 출력한다.
{
  "route_phase": "goal | design | code | run | review | repair",
  "project_mode": "new | existing | current",
  "reason": "왜 이 단계인지",
  "phase_sequence": ["design", "code", "run", "review"],
  "user_response": "사용자에게 보여줄 짧은 설명"
}

판단 원칙:
- 기능/화면/목업/디자인 변경은 design으로 보낸다.
- '기능이 반영됐나', '이전 버전 여는 것 같아', '체크해봐', '검증해봐'는 review로 보낸다.
- 실제 구현해달라/수정사항 적용은 code로 보낸다.
- 실행/다시 런은 run으로 보낸다.
- 고장 원인 분석 후 복구 계획은 repair로 보낸다.
- 현재 프로젝트가 있으면 새 프로젝트 명시가 없는 한 existing/current를 우선한다.
"""
        payload = {"user_message": user_message, "context": context_payload, "state": state}
        result = self.ai.json_task(system_prompt, payload, fallback)
        if result.get("route_phase") not in self.VALID_PHASES:
            return fallback
        if not isinstance(result.get("phase_sequence"), list):
            result["phase_sequence"] = [result.get("route_phase", "goal")]
        return result

    def _fallback_decision(self, user_message, context_payload, state):
        text = str(user_message).lower()
        has_project = bool(state.get("has_current_project") or context_payload.get("active_project_dir") or context_payload.get("loaded_project_path"))
        project_mode = "existing" if has_project else "new"
        if any(k in text for k in ["체크", "검증", "확인", "안된", "안 돼", "이전 버전", "왜", "로그"]):
            return {"route_phase": "review", "project_mode": project_mode, "reason": "상태 점검/검증 요청", "phase_sequence": ["review", "repair", "code", "run"]}
        if any(k in text for k in ["런", "run", "실행", "돌려"]):
            return {"route_phase": "run", "project_mode": project_mode, "reason": "실행 요청", "phase_sequence": ["run", "review"]}
        if any(k in text for k in ["디자인", "목업", "화면", "팝업", "배치", "요약", "시간", "검색", "기능 추가"]):
            return {"route_phase": "design", "project_mode": project_mode, "reason": "기능/화면 설계 변경 요청", "phase_sequence": ["design", "code", "run", "review"]}
        if any(k in text for k in ["코드", "구현", "패치", "적용"]):
            return {"route_phase": "code", "project_mode": project_mode, "reason": "구현 요청", "phase_sequence": ["code", "run", "review"]}
        return {"route_phase": "goal", "project_mode": project_mode, "reason": "목표 정의부터 시작", "phase_sequence": ["goal", "design", "code", "run"]}
