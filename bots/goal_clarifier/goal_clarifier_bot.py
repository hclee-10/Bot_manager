from shared.ai_client import AIClient
from shared.config import config


class GoalClarifierBot:
    """
    사용자 요청을 보고 새 프로젝트/기존 프로젝트 수정/추가 질문 필요 여부를 판단한다.

    새 정책:
    - 자동화 우선: 일반적인 앱 제작 요청은 질문 없이 합리적 기본값을 선택한다.
    - 정말 필수 정보가 없거나 서로 모순될 때만 질문한다.
    """

    UPDATE_KEYWORDS = ["추가", "수정", "고쳐", "개선", "변경", "업데이트", "넣어", "빼", "제거"]
    CREATE_KEYWORDS = ["만들", "생성", "새로", "구현", "개발", "만들어줘"]
    COMMON_APP_KEYWORDS = ["달력", "메모", "계산기", "게임", "todo", "투두", "채팅", "캘린더"]

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(logger=logger, model_env_name="GOAL_CLARIFIER_OPENAI_MODEL")

    def run(self, input_data):
        fallback = self._fallback(input_data)

        system_prompt = """
너는 개발 오케스트레이션 프로그램의 Goal Clarifier Bot이다.
자동화 지향 시스템이므로, 사용자가 일반적인 앱 제작을 요청하면 필요한 기본값을 스스로 정하고 진행한다.

반드시 JSON object만 출력한다.
형식:
{
  "success": true,
  "bot": "GoalClarifierBot",
  "message": "요청 의도 분류 완료",
  "intent": "create_new_project | update_existing_project | modify_or_update | clarification_needed",
  "needs_question": false,
  "questions": [],
  "confirmed_goal_candidate": "개발 가능한 목표 한 문장",
  "assumptions": ["자동으로 선택한 기본값"],
  "reason": "판단 이유"
}

원칙:
- '달력 만들어줘', '메모장 만들어줘' 같은 일반 앱 제작 요청은 clarification_needed로 두지 않는다.
- 기술 스택이 없으면 Windows 데스크톱/Tkinter/표준 라이브러리/로컬 저장 같은 안전한 기본값을 선택한다.
- 질문은 필수 정보가 없어서 진행 자체가 불가능한 경우에만 최대 3개 만든다.
- 기존 프로젝트 경로가 있으면 update_existing_project 가능성이 높다.
"""

        payload = {
            "user_message": input_data.get("user_message", ""),
            "context": input_data.get("context") or {},
            "previous_results": input_data.get("previous_results") or {},
            "automation_policy": {
                "auto_accept_with_defaults": config.auto_accept_goal_defaults(),
                "autonomy_mode": config.autonomy_mode(),
            },
        }

        ai_result = self.ai.json_task(system_prompt, payload, fallback)
        ai_result.setdefault("success", True)
        ai_result.setdefault("bot", "GoalClarifierBot")

        # AI가 너무 보수적으로 clarification_needed를 냈더라도 자동 기본값 정책이면 완화한다.
        if self._should_auto_accept(input_data, ai_result):
            ai_result["intent"] = ai_result.get("intent") if ai_result.get("intent") != "clarification_needed" else "create_new_project"
            ai_result["needs_question"] = False
            ai_result["questions"] = []
            ai_result.setdefault("assumptions", [])
            ai_result["assumptions"].extend(self._default_assumptions(input_data.get("user_message", "")))
            ai_result["message"] = "요청 의도 분류 완료 - 자동 기본값 적용"

        if self.logger:
            self.logger.log(f"Goal Clarifier: intent={ai_result.get('intent')}", "goal_clarifier")

        return ai_result

    def _should_auto_accept(self, input_data, result):
        if not config.auto_accept_goal_defaults():
            return False
        user_message = input_data.get("user_message", "")
        text = user_message.lower()
        common = any(k in text for k in self.COMMON_APP_KEYWORDS)
        create = any(k in user_message for k in self.CREATE_KEYWORDS)
        return common and create and result.get("needs_question")

    def _fallback(self, input_data):
        user_message = input_data.get("user_message", "")
        context = input_data.get("context") or {}
        loaded_project_path = context.get("loaded_project_path")
        text = user_message.lower()

        if loaded_project_path and any(keyword in user_message for keyword in self.UPDATE_KEYWORDS):
            intent = "update_existing_project"
        elif any(keyword in user_message for keyword in self.CREATE_KEYWORDS) or any(keyword in text for keyword in self.COMMON_APP_KEYWORDS):
            intent = "create_new_project"
        elif any(keyword in user_message for keyword in self.UPDATE_KEYWORDS):
            intent = "modify_or_update"
        else:
            intent = "clarification_needed"

        needs_question = intent == "clarification_needed" and not config.auto_accept_goal_defaults()
        questions = []
        if needs_question:
            questions.append("요청이 새 프로그램 제작인지, 기존 프로그램 수정인지 조금 더 설명해주세요.")

        return {
            "success": True,
            "bot": "GoalClarifierBot",
            "message": "규칙 기반 요청 의도 분류 완료",
            "intent": intent,
            "needs_question": needs_question,
            "questions": questions,
            "question": questions[0] if questions else None,
            "confirmed_goal_candidate": self._candidate_goal(user_message),
            "assumptions": self._default_assumptions(user_message) if not needs_question else [],
            "reason": "자동화 우선 정책에 따라 일반 앱 제작 요청은 기본값을 선택합니다.",
        }

    def _candidate_goal(self, user_message):
        if "달력" in user_message or "캘린더" in user_message:
            return "Windows에서 실행 가능한 데스크톱 달력 앱을 만들고, 일정 관리와 로컬 저장 기능을 포함한다."
        return user_message

    def _default_assumptions(self, user_message):
        assumptions = [
            "실행 환경은 Windows 데스크톱으로 가정한다.",
            "GUI는 Python Tkinter 기반으로 우선 설계한다.",
            "외부 패키지 의존성은 최소화한다.",
            "저장은 로컬 파일 또는 SQLite로 처리한다.",
        ]
        if "달력" in user_message or "캘린더" in user_message:
            assumptions.extend([
                "기본 화면은 월간 달력으로 구성한다.",
                "일정 추가/수정/삭제와 재실행 후 저장 유지를 포함한다.",
            ])
        return assumptions
