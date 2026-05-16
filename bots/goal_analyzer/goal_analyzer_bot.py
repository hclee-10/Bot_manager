from shared.ai_client import AIClient


class GoalAnalyzerBot:
    """
    사용자 요청과 Clarifier 결과를 개발 가능한 요구사항으로 변환한다.
    """

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(
            logger=logger,
            model_env_name="GOAL_ANALYZER_OPENAI_MODEL",
        )

    def run(self, input_data):
        fallback = self._fallback(input_data)

        system_prompt = """
너는 개발 오케스트레이션 프로그램의 Goal Analyzer Bot이다.
사용자의 요청을 개발 가능한 요구사항, 제약조건, 산출물 기준으로 분석한다.

반드시 JSON object만 출력한다.
형식:
{
  "success": true,
  "bot": "GoalAnalyzerBot",
  "message": "요구사항 분석 완료",
  "analysis": {
    "raw_goal": "...",
    "goal_summary": "...",
    "task_type": "new_app | existing_app_update | refactor | bug_fix | unknown",
    "requirements": ["..."],
    "constraints": ["..."],
    "success_criteria": ["..."],
    "deliverable": "...",
    "risk_notes": ["..."]
  }
}

원칙:
- 기능 테스트 자동화는 아직 제외한다.
- 사용자의 승인 기반 진행 구조를 존중한다.
- 요구사항은 구체적인 기능 단위로 쪼갠다.
"""

        payload = {
            "user_message": input_data.get("user_message", ""),
            "context": input_data.get("context") or {},
            "previous_results": input_data.get("previous_results") or {},
        }

        ai_result = self.ai.json_task(system_prompt, payload, fallback)

        ai_result.setdefault("success", True)
        ai_result.setdefault("bot", "GoalAnalyzerBot")
        ai_result.setdefault("data", input_data)

        if self.logger:
            self.logger.log("Goal Analyzer: 요구사항 분석 완료", "goal_analyzer")

        return ai_result

    def _fallback(self, input_data):
        user_message = input_data.get("user_message", "")
        context = input_data.get("context") or {}

        requirements = []

        if "폴더" in user_message:
            requirements.append("GUI에 폴더 선택 또는 폴더 추가 기능을 제공해야 한다.")
        if "파일" in user_message:
            requirements.append("GUI에 파일 선택 또는 파일 추가 기능을 제공해야 한다.")
        if "기존" in user_message or context.get("loaded_project_path"):
            requirements.append("기존 프로젝트 경로를 기억하고 후속 단계에 전달해야 한다.")
        if "버튼" in user_message:
            requirements.append("사용자가 클릭할 수 있는 버튼 UI를 제공해야 한다.")

        if not requirements:
            requirements.append("사용자 요청을 구현 가능한 기능 단위로 정리해야 한다.")

        return {
            "success": True,
            "bot": "GoalAnalyzerBot",
            "message": "규칙 기반 요구사항 분석 완료",
            "analysis": {
                "raw_goal": user_message,
                "goal_summary": user_message,
                "task_type": "existing_app_update" if context.get("loaded_project_path") else "unknown",
                "requirements": requirements,
                "constraints": [
                    "각 단계는 사용자 승인 후 진행한다.",
                    "기능 테스트 자동화는 아직 제외한다.",
                    "실행 확인은 Run Bot에서 담당한다.",
                ],
                "success_criteria": [
                    "요청 내용이 개발 가능한 기능 단위로 정리된다.",
                    "다음 Design Phase에서 수정 대상 파일을 판단할 수 있다.",
                ],
                "deliverable": "Python/Tkinter 기반 Bot Manager 기능 개선",
                "risk_notes": [
                    "AI 호출 실패 시 규칙 기반 fallback을 사용한다.",
                ],
            },
            "data": input_data,
        }
