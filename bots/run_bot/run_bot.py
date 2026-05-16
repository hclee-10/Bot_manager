import subprocess
import sys
import time
from pathlib import Path

from shared.config import config
from shared.feature_contract import FeatureContractBuilder
from shared.feature_verifier import verify_feature_contract
from shared.file_utils import ensure_dir, write_text


class RunBot:
    """문법/실행/Feature Contract 검증을 수행하는 Run Bot."""

    TARGETS = [
        "main.py",
        "gui/main_window.py",
        "orchestrator/orchestrator_bot.py",
        "shared/ai_client.py",
        "shared/config.py",
        "shared/workspace_manager.py",
        "shared/file_utils.py",
        "shared/feature_contract.py",
        "shared/feature_verifier.py",
    ]

    def __init__(self, logger=None):
        self.logger = logger
        self.contract_builder = FeatureContractBuilder()

    def run(self, input_data):
        context = input_data.get("context") or {}
        workspace_paths = context.get("workspace_paths") or {}
        candidate_root = Path(workspace_paths.get("candidate_dir", "workspace/generated/candidate")).resolve()
        generated_dir = Path(workspace_paths.get("generated_dir", "workspace/generated")).resolve()
        run_log_dir = ensure_dir(generated_dir / "run_logs")
        checks = []
        for target in self.TARGETS:
            path = Path(target)
            if path.exists():
                checks.append(self._py_compile(path, group="actual"))
        if candidate_root.exists():
            for candidate_file in candidate_root.rglob("*.py"):
                checks.append(self._py_compile(candidate_file, group="candidate"))
        previous_results = input_data.get("previous_results") or {}
        design = (previous_results.get("design") or {}).get("design", {}) if isinstance(previous_results.get("design"), dict) else {}
        code_result = previous_results.get("code") if isinstance(previous_results.get("code"), dict) else {}
        contract = code_result.get("feature_contract") or design.get("feature_contract") or self.contract_builder.build(input_data.get("user_message", ""), previous_results, design, context)
        feature_checks = verify_feature_contract(candidate_root, contract)
        feature_success = all(item.get("success") for item in feature_checks) if feature_checks else True
        compile_success = all(item["success"] for item in checks)
        failed = [item for item in checks if not item["success"]]
        launch_result = None
        if compile_success and config.run_bot_launch_app():
            launch_result = self._launch_candidate_app(candidate_root, run_log_dir)
        elif not config.run_bot_launch_app():
            launch_result = {"success": True, "message": "RUN_BOT_LAUNCH_APP=false로 앱 실행 생략"}
        launch_success = bool((launch_result or {}).get("success", True))
        success = compile_success and feature_success and launch_success
        result = {
            "success": success,
            "bot": "RunBot",
            "message": self._message(compile_success, feature_success, launch_success),
            "checks": checks,
            "failed_checks": failed,
            "feature_contract": contract,
            "feature_checks": feature_checks,
            "launch_result": launch_result,
        }
        if self.logger:
            self.logger.log(result["message"], "run_bot")
            self.logger.log(f"Run Bot 체크 수: {len(checks)} / 실패 수: {len(failed)} / 기능검증: {len(feature_checks)}", "run_bot")
            for item in feature_checks:
                self.logger.log(f"Run Bot 기능검증 → {item}", "run_bot")
        return result

    def _message(self, compile_success, feature_success, launch_success):
        if not compile_success:
            return "문법 확인 실패"
        if not feature_success:
            return "문법 확인 성공 / Feature Contract 검증 실패"
        if not launch_success:
            return "문법/기능 확인 성공 / 앱 실행 오류"
        return "문법/기능 확인 성공 / 앱 실행창이 열려 있습니다"

    def _launch_candidate_app(self, candidate_root, run_log_dir):
        entry = self._find_entry(candidate_root)
        if not entry:
            return {"success": False, "message": "candidate main.py를 찾을 수 없습니다."}
        stdout_log = run_log_dir / "app_stdout.log"
        stderr_log = run_log_dir / "app_stderr.log"
        cmd = [sys.executable, str(entry.resolve())]
        write_text(run_log_dir / "run_command.txt", " ".join(cmd))
        out = open(stdout_log, "ab")
        err = open(stderr_log, "ab")
        try:
            process = subprocess.Popen(cmd, cwd=str(candidate_root), stdout=out, stderr=err)
            time.sleep(max(1, config.run_bot_observe_seconds()))
            if process.poll() is None:
                return {
                    "success": True,
                    "process_running": True,
                    "pid": process.pid,
                    "entry": str(entry.resolve()),
                    "command": cmd,
                    "cwd": str(candidate_root),
                    "stdout_log": str(stdout_log),
                    "stderr_log": str(stderr_log),
                    "message": "앱이 정상적으로 실행되어 창이 열린 상태입니다.",
                }
            stderr_tail = ""
            try:
                stderr_tail = stderr_log.read_text(encoding="utf-8", errors="ignore")[-2000:]
            except Exception:
                pass
            return {
                "success": False,
                "process_running": False,
                "pid": process.pid,
                "returncode": process.returncode,
                "entry": str(entry.resolve()),
                "command": cmd,
                "cwd": str(candidate_root),
                "stdout_log": str(stdout_log),
                "stderr_log": str(stderr_log),
                "stderr_tail": stderr_tail,
                "message": "앱이 실행 직후 종료되었습니다.",
            }
        finally:
            try:
                out.close(); err.close()
            except Exception:
                pass

    def _find_entry(self, candidate_root):
        preferred = [candidate_root / "main.py", candidate_root / "calendar_app" / "main.py"]
        for path in preferred:
            if path.exists():
                return path
        matches = list(candidate_root.rglob("main.py")) if candidate_root.exists() else []
        return matches[0] if matches else None

    def _py_compile(self, path, group):
        cmd = [sys.executable, "-m", "py_compile", str(path)]
        try:
            completed = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            return {
                "group": group,
                "target": str(path),
                "success": completed.returncode == 0,
                "command": " ".join(cmd),
                "returncode": completed.returncode,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
            }
        except Exception as e:
            return {"group": group, "target": str(path), "success": False, "command": " ".join(cmd), "returncode": None, "stdout": "", "stderr": str(e)}
