from pathlib import Path
from shared.ai_client import AIClient


class ContextBuilderBot:
    """
    사용자 대화, 참고 파일/폴더, 기존 프로젝트 경로를 정리한다.
    AI가 가능하면 context_summary를 더 자연스럽게 요약하고, 실패하면 규칙 기반으로 동작한다.
    """

    def __init__(self, logger=None):
        self.logger = logger
        self.ai = AIClient(
            logger=logger,
            model_env_name="CONTEXT_BUILDER_OPENAI_MODEL",
        )

    def run(self, input_data):
        fallback = self._fallback(input_data)

        system_prompt = """
너는 개발 오케스트레이션 프로그램의 Context Builder Bot이다.
사용자의 대화, 첨부 파일/폴더, 기존 프로젝트 경로를 보고 다음 봇들이 사용할 context를 정리한다.

반드시 JSON object만 출력한다.
형식:
{
  "success": true,
  "bot": "ContextBuilderBot",
  "message": "context 정리 완료",
  "context_summary": {
    "summary_text": "...",
    "project_mode": "new_project | update_existing_project | unknown",
    "reference_files_count": 0,
    "reference_folders_count": 0,
    "loaded_project_path": null,
    "important_context": ["..."]
  }
}
"""

        payload = {
            "user_message": input_data.get("user_message", ""),
            "context": input_data.get("context") or {},
        }

        ai_result = self.ai.json_task(system_prompt, payload, fallback)

        ai_result.setdefault("success", True)
        ai_result.setdefault("bot", "ContextBuilderBot")
        ai_result.setdefault("data", input_data)

        if self.logger:
            self.logger.log("Context Builder: context 정리 완료", "context_builder")

        return ai_result

    def _fallback(self, input_data):
        context = input_data.get("context") or {}
        uploaded_files = context.get("uploaded_files") or []
        loaded_project_path = context.get("loaded_project_path")

        file_items = []
        folder_items = []

        for raw_path in uploaded_files:
            path = Path(raw_path)
            item = {
                "path": str(path),
                "name": path.name,
                "exists": path.exists(),
                "type": "folder" if path.is_dir() else "file",
            }

            if path.is_dir():
                folder_items.append(item)
            else:
                file_items.append(item)

        if loaded_project_path:
            project_mode = "update_existing_project"
        else:
            project_mode = "unknown"

        summary_lines = []

        if loaded_project_path:
            project_path = Path(loaded_project_path)
            summary_lines.append(f"기존 프로젝트 연결: {project_path.name} ({project_path})")
        else:
            summary_lines.append("기존 프로젝트 연결 없음")

        summary_lines.append(f"참고 파일 {len(file_items)}개")
        summary_lines.append(f"참고 폴더 {len(folder_items)}개")

        return {
            "success": True,
            "bot": "ContextBuilderBot",
            "message": "규칙 기반 context 정리 완료",
            "context_summary": {
                "loaded_project_path": loaded_project_path,
                "uploaded_files": file_items,
                "uploaded_folders": folder_items,
                "summary_text": "\n".join(summary_lines),
                "project_mode": project_mode,
                "reference_files_count": len(file_items),
                "reference_folders_count": len(folder_items),
                "important_context": summary_lines,
            },
            "data": input_data,
        }
