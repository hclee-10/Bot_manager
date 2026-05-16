from pathlib import Path


class BotLogReviewBot:
    """
    봇 로그를 검토하는 봇.
    현재는 workspace/logs/system.log 존재 여부와 마지막 일부 내용을 요약한다.
    """

    def __init__(self, logger=None):
        self.logger = logger

    def run(self, input_data):
        log_path = Path("workspace/logs/system.log")

        if not log_path.exists():
            summary = "system.log 파일이 아직 없습니다."
        else:
            lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            summary = "\n".join(lines[-20:]) if lines else "system.log가 비어 있습니다."

        result = {
            "success": True,
            "bot": "BotLogReviewBot",
            "message": "봇 로그 검토 완료",
            "log_summary": summary,
            "data": input_data,
        }

        if self.logger:
            self.logger.log("Bot Log Review: 로그 검토 완료", "bot_log_review")

        return result
