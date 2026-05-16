from shared.ai_client import AIClient


class ProjectPlannerBot:
    """
    Goal Phase 결과를 바탕으로 다음 설계 단계에서 사용할 개발 계획을 만든다.
    """

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(
            logger=logger,
            model_env_name="PROJECT_PLANNER_OPENAI_MODEL",
        )

    def run(self, input_data):
        fallback = self._fallback(input_data)

        system_prompt = """
너는 개발 오케스트레이션 프로그램의 Project Planner Bot이다.
Goal Clarifier와 Goal Analyzer 결과를 바탕으로 개발 진행 계획을 만든다.

반드시 JSON object만 출력한다.
형식:
{
  "success": true,
  "bot": "ProjectPlannerBot",
  "message": "프로젝트 진행 계획 생성 완료",
  "plan": {
    "project_type": "...",
    "recommended_flow": ["..."],
    "next_phase_input": {
      "target": "Structure Architect",
      "focus": "...",
      "design_questions": ["..."]
    },
    "phase_boundaries": {
      "code_bot": "구현만 담당",
      "run_bot": "실행 확인만 담당",
      "review_bot": "실패 원인 분석만 담당"
    }
  }
}

원칙:
- 지금은 Test Executor를 제외한다.
- 다음 단계인 Structure Architect가 바로 설계할 수 있게 입력을 정리한다.
"""

        payload = {
            "user_message": input_data.get("user_message", ""),
            "context": input_data.get("context") or {},
            "previous_results": input_data.get("previous_results") or {},
            "goal_phase_results": input_data.get("goal_phase_results") or [],
            "last_result": input_data.get("last_result"),
        }

        ai_result = self.ai.json_task(system_prompt, payload, fallback)

        ai_result.setdefault("success", True)
        ai_result.setdefault("bot", "ProjectPlannerBot")
        ai_result.setdefault("data", input_data)

        if self.logger:
            self.logger.log("Project Planner: 진행 계획 생성 완료", "project_planner")

        return ai_result

    def _fallback(self, input_data):
        user_message = input_data.get("user_message", "")

        plan = {
            "project_type": "bot_manager_orchestration_app",
            "recommended_flow": [
                "Goal Phase에서 요청과 context를 정리한다.",
                "Design Phase에서 수정할 파일과 구조를 설계한다.",
                "Code Phase에서 설계 기준으로 구현한다.",
                "Run Phase에서 실행 가능 여부를 확인한다.",
                "문제가 있으면 Review Phase와 Repair Phase로 보낸다.",
            ],
            "next_phase_input": {
                "target": "Structure Architect",
                "focus": "어떤 파일/클래스/함수를 수정해야 하는지 설계",
                "user_message": user_message,
                "design_questions": [
                    "수정 대상 파일은 무엇인가?",
                    "기존 구조를 유지할 것인가?",
                    "Run Bot이 확인할 최소 실행 기준은 무엇인가?",
                ],
            },
            "phase_boundaries": {
                "code_bot": "구현만 담당",
                "run_bot": "실행 확인만 담당",
                "review_bot": "Design~Run 구간 실패 원인 분석만 담당",
            },
        }

        return {
            "success": True,
            "bot": "ProjectPlannerBot",
            "message": "규칙 기반 프로젝트 진행 계획 생성 완료",
            "plan": plan,
            "data": input_data,
        }
