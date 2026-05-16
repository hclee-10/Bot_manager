from shared.ai_client import AIClient


class ReviewBot:
    """Run/Code/Design 결과를 Feature Contract 기준으로 검토한다."""

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(logger=logger, model_env_name="REVIEW_BOT_OPENAI_MODEL")

    def run(self, input_data):
        fallback = self._fallback(input_data)
        system_prompt = """
너는 Bot Manager의 Review Bot이다.
Feature Contract 기준으로 Design, Code, Run 결과를 분석한다.
반드시 JSON object만 출력한다.
{
  "success": true,
  "bot": "ReviewBot",
  "message": "리뷰 완료",
  "review": {
    "failure_found": true,
    "failure_points": [],
    "repair_direction": [],
    "scope": "feature_contract"
  }
}
"""
        payload = {
            "user_message": input_data.get("user_message", ""),
            "context": input_data.get("context") or {},
            "previous_results": input_data.get("previous_results") or {},
        }
        result = self.ai.json_task(system_prompt, payload, fallback)
        result.setdefault("success", True)
        result.setdefault("bot", "ReviewBot")
        if self.logger:
            self.logger.log(f"Review Bot: {result.get('message')}", "review_bot")
        return result

    def _fallback(self, input_data):
        previous_results = input_data.get("previous_results") or {}
        failures = []
        run_result = previous_results.get("run") if isinstance(previous_results.get("run"), dict) else {}
        for check in run_result.get("failed_checks", []) or []:
            failures.append({"phase": "run", "target": check.get("target"), "reason": "py_compile 실패", "evidence": check.get("stderr")})
        for fcheck in run_result.get("feature_checks", []) or []:
            if not fcheck.get("success"):
                failures.append({"phase": "run", "target": fcheck.get("feature"), "reason": "Feature Contract 검증 실패", "evidence": fcheck.get("missing_tokens")})
        launch = run_result.get("launch_result") or {}
        if launch and not launch.get("success", True):
            failures.append({"phase": "run", "target": "launch_result", "reason": launch.get("message"), "evidence": launch.get("stderr_tail")})
        code_result = previous_results.get("code") if isinstance(previous_results.get("code"), dict) else {}
        reports = code_result.get("candidate_reports") or []
        if reports and not any(report.get("changed") for report in reports):
            failures.append({"phase": "code", "target": "candidate_reports", "reason": "후보 파일 변경 없음", "evidence": reports})
        return {
            "success": True,
            "bot": "ReviewBot",
            "message": f"Feature Contract 기준 리뷰 완료 / 실패 {len(failures)}개",
            "review": {
                "failure_found": bool(failures),
                "failure_points": failures,
                "repair_direction": ["Feature Contract 누락 항목을 Code Bot이 구현하도록 되돌린다."] if failures else [],
                "scope": "feature_contract",
            },
            "failures": failures,
        }
