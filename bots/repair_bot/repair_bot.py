from pathlib import Path
from shared.ai_client import AIClient
from shared.file_utils import write_text


class RepairBot:
    """
    Review 결과를 바탕으로 후보 파일 수정 계획을 만든다.
    프로젝트별 workspace/generated 아래에 repair_plan을 저장한다.
    """

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(logger=logger, model_env_name="REPAIR_BOT_OPENAI_MODEL")

    def run(self, input_data):
        fallback = self._fallback(input_data)

        system_prompt = """
너는 개발 오케스트레이션 프로그램의 Repair Bot이다.
Review Bot의 분석 결과를 바탕으로 후보 파일 수정 계획을 만든다.

아직 실제 파일을 수정하지 말고, 수정 계획 JSON만 작성한다.

반드시 JSON object만 출력한다.
형식:
{
  "success": true,
  "bot": "RepairBot",
  "message": "수정 계획 생성 완료",
  "repair_plan": {
    "target_files": ["..."],
    "repair_steps": ["..."],
    "expected_result": "...",
    "needs_code_bot": true,
    "apply_policy": "candidate_only"
  }
}
"""

        payload = {
            "user_message": input_data.get("user_message", ""),
            "context": input_data.get("context") or {},
            "previous_results": input_data.get("previous_results") or {},
        }

        ai_result = self.ai.json_task(system_prompt, payload, fallback)
        ai_result.setdefault("success", True)
        ai_result.setdefault("bot", "RepairBot")

        generated_file = self._write_repair_file(input_data, ai_result)
        ai_result["generated_files"] = [str(generated_file)]

        if self.logger:
            self.logger.log(f"Repair Bot: 수정 계획 파일 생성 완료 → {generated_file}", "repair_bot")

        return ai_result

    def _fallback(self, input_data):
        previous_results = input_data.get("previous_results") or {}
        review_result = previous_results.get("review", {})
        review = review_result.get("review", {}) if isinstance(review_result, dict) else {}
        failure_points = review.get("failure_points", [])

        target_files = []
        for item in failure_points:
            target = item.get("target")
            if target:
                target_files.append(target)

        return {
            "success": True,
            "bot": "RepairBot",
            "message": "규칙 기반 수정 계획 생성 완료",
            "repair_plan": {
                "target_files": target_files,
                "repair_steps": [
                    "Run Bot 실패 target과 stderr를 확인한다.",
                    "실패한 candidate 파일을 우선 수정한다.",
                    "수정 후 Run Bot을 다시 실행한다.",
                ] if failure_points else [
                    "명확한 실패 항목이 없어 수정 작업을 보류한다.",
                ],
                "expected_result": "다음 Run Phase에서 실제 파일과 후보 파일 모두 py_compile을 통과해야 한다.",
                "needs_code_bot": bool(failure_points),
                "apply_policy": "candidate_only",
            },
        }

    def _write_repair_file(self, input_data, result):
        context = input_data.get("context") or {}
        workspace_paths = context.get("workspace_paths") or {}
        generated_dir = Path(workspace_paths.get("generated_dir", "workspace/generated"))
        repair_file = generated_dir / "repair_plan.txt"

        plan = result.get("repair_plan", {})

        lines = [
            "Repair Bot 수정 계획",
            "====================",
            "",
            "## 수정 대상 파일",
        ]

        for item in plan.get("target_files", []):
            lines.append(f"- `{item}`")

        lines.extend(["", "## 수정 단계"])

        for step in plan.get("repair_steps", []):
            lines.append(f"- {step}")

        lines.extend([
            "",
            "## 기대 결과",
            plan.get("expected_result", ""),
            "",
            f"Code Bot 재호출 필요: `{plan.get('needs_code_bot', False)}`",
            f"적용 정책: `{plan.get('apply_policy', 'candidate_only')}`",
        ])

        write_text(repair_file, "\n".join(lines))
        return repair_file
