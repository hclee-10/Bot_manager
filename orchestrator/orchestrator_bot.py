from bots.goal_clarifier.goal_clarifier_bot import GoalClarifierBot
from bots.context_builder.context_builder_bot import ContextBuilderBot
from bots.goal_analyzer.goal_analyzer_bot import GoalAnalyzerBot
from bots.project_planner.project_planner_bot import ProjectPlannerBot
from bots.structure_architect.structure_architect_bot import StructureArchitectBot
from bots.code_bot.code_bot import CodeBot
from bots.run_bot.run_bot import RunBot
from bots.review_bot.review_bot import ReviewBot
from bots.repair_bot.repair_bot import RepairBot
from bots.bot_log_review.bot_log_review_bot import BotLogReviewBot
from shared.workspace_manager import WorkspaceManager
from shared.config import config

try:
    from bots.orchestrator_ai.orchestrator_ai_bot import OrchestratorAIBot
except Exception:
    OrchestratorAIBot = None


class OrchestratorBot:
    """대화형 오케스트레이터."""

    PHASES = ["goal", "design", "code", "run", "review", "repair"]
    PHASE_LABELS = {"goal": "Goal Phase", "design": "Design Phase", "code": "Code Phase", "run": "Run Phase", "review": "Review Phase", "repair": "Repair Phase"}

    def __init__(self, logger=None):
        self.logger = logger
        self.workspace = WorkspaceManager()
        self.current_index = 0
        self.user_message = ""
        self.context_payload = {}
        self.project_metadata = {}
        self.phase_results = {}
        self.route_decision = {}
        self.goal_clarifier = GoalClarifierBot(logger)
        self.context_builder = ContextBuilderBot(logger)
        self.goal_analyzer = GoalAnalyzerBot(logger)
        self.project_planner = ProjectPlannerBot(logger)
        self.structure_architect = StructureArchitectBot(logger)
        self.code_bot = CodeBot(logger)
        self.run_bot = RunBot(logger)
        self.review_bot = ReviewBot(logger)
        self.repair_bot = RepairBot(logger)
        self.bot_log_review = BotLogReviewBot(logger)
        self.orchestrator_ai = OrchestratorAIBot(logger) if OrchestratorAIBot else None

    def start_goal(self, user_message: str, context_payload=None):
        self.user_message = user_message.strip()
        base_context = context_payload or {}
        decision = self._route_conversation(self.user_message, base_context)
        start_phase = decision.get("route_phase", "goal")
        if start_phase not in self.PHASES:
            start_phase = "goal"
        project_mode = self._prepare_project(base_context, start_phase, decision.get("project_mode"))
        self.current_index = self.PHASES.index(start_phase)
        paths = self.workspace.get_project_paths()
        if self.logger and hasattr(self.logger, "set_project_log_dir") and paths.get("logs_dir"):
            self.logger.set_project_log_dir(paths.get("logs_dir"))
        self.context_payload = {**base_context, "project_metadata": self.project_metadata, "workspace_paths": paths, "route": decision, "active_project_dir": paths.get("project_dir")}
        self.workspace.save_user_message(self.user_message, self.context_payload)
        self.workspace.save_current_state(self._current_state())
        self._log(f"Orchestrator Bot: 사용자 대화 수신 → {self.user_message}")
        self._log(f"Orchestrator Bot: 라우팅 → {start_phase} / {decision.get('reason')} / project_mode={project_mode}")
        self._log(f"Orchestrator Bot: 프로젝트 폴더 → {paths.get('project_dir')}")
        return {"phase": self.current_phase(), "message": "오케봇: 대화와 프로젝트 맥락을 저장했습니다.\n" f"프로젝트 폴더: {paths.get('project_dir')}\n" f"라우팅: {self.current_phase_label()} / {decision.get('reason', '')}", "project_metadata": self.project_metadata, "route": decision}

    def _route_conversation(self, user_message, context_payload):
        state = {"has_current_project": self.workspace.current_project_dir is not None, "current_project_dir": str(self.workspace.current_project_dir) if self.workspace.current_project_dir else None, "current_phase": self.current_phase() if 0 <= self.current_index < len(self.PHASES) else "goal", "phase_results_keys": list(self.phase_results.keys()), "latest_route_decision": self.route_decision}
        if self.orchestrator_ai:
            decision = self.orchestrator_ai.decide(user_message, context_payload, state)
        else:
            decision = self._fallback_route(user_message, context_payload, state)
        if decision.get("route_phase") not in self.PHASES:
            decision["route_phase"] = "goal"
        self.route_decision = decision
        return decision

    def _fallback_route(self, user_message, context_payload, state):
        text = user_message.lower()
        project_mode = "existing" if state.get("has_current_project") or context_payload.get("loaded_project_path") else "new"
        if any(k in text for k in ["체크", "확인", "안된", "안 돼", "이전 버전", "왜", "검증", "로그"]):
            return {"route_phase": "review", "reason": "상태 점검/검증 요청", "project_mode": project_mode, "phase_sequence": ["review", "repair", "code", "run"]}
        if any(k in text for k in ["실행", "런", "run", "돌려"]):
            return {"route_phase": "run", "reason": "실행 요청", "project_mode": project_mode, "phase_sequence": ["run", "review"]}
        if any(k in text for k in ["디자인", "목업", "화면", "팝업", "배치", "요약", "시간", "검색", "기능 추가"]):
            return {"route_phase": "design", "reason": "기능/화면 설계 변경 요청", "project_mode": project_mode, "phase_sequence": ["design", "code", "run", "review"]}
        if any(k in text for k in ["코드", "구현", "수정해", "패치"]):
            return {"route_phase": "code", "reason": "구현 요청", "project_mode": project_mode, "phase_sequence": ["code", "run", "review"]}
        return {"route_phase": "goal", "reason": "새 목표 정의부터 시작", "project_mode": project_mode, "phase_sequence": ["goal", "design", "code", "run"]}

    def _prepare_project(self, context_payload, start_phase, project_mode):
        active = context_payload.get("active_project_dir") or context_payload.get("loaded_project_path")
        if config.route_updates_to_current_project() and (project_mode in {"existing", "current"} or start_phase != "goal"):
            if active and hasattr(self.workspace, "open_project"):
                self.project_metadata = self.workspace.open_project(active)
                if hasattr(self.workspace, "load_previous_phase_results"):
                    self.phase_results = self.workspace.load_previous_phase_results()
                return "existing"
            if self.workspace.current_project_dir:
                self.project_metadata = self.workspace.ensure_current_project(self.user_message)
                if hasattr(self.workspace, "load_previous_phase_results"):
                    self.phase_results = self.workspace.load_previous_phase_results()
                return "current"
        self.project_metadata = self.workspace.start_project(self.user_message)
        self.phase_results = {}
        return "new"

    def current_phase(self):
        return self.PHASES[self.current_index]

    def current_phase_label(self):
        return self.PHASE_LABELS[self.current_phase()]

    def approve_current_phase(self):
        phase = self.current_phase()
        label = self.current_phase_label()
        self._log(f"Orchestrator Bot: {label} 승인됨")
        phase_result = self._run_phase(phase, self._build_input_data(phase))
        self.phase_results[phase] = phase_result
        self.workspace.save_phase_result(phase, phase_result)
        auto_run_result = None
        if phase == "code" and phase_result.get("success", True) and config.auto_run_after_code_enabled():
            self._log("Orchestrator Bot: Code Phase 완료 후 Run Bot 자동 실행")
            auto_run_result = self.run_bot.run(self._build_input_data("run"))
            self.phase_results["run"] = auto_run_result
            self.workspace.save_phase_result("run", auto_run_result)
            phase_result = {**phase_result, "auto_run_result": auto_run_result}
        result_message = self._make_phase_result_message(phase, phase_result)
        if auto_run_result:
            result_message += "\n\n" + self._make_phase_result_message("run", auto_run_result)
        self._log(f"{label} 상세 결과:\n{result_message}")
        needs_user_input = bool(phase_result.get("needs_user_input"))
        phase_success = bool(phase_result.get("success", True)) and (auto_run_result is None or bool(auto_run_result.get("success", True)))
        if needs_user_input:
            return self._hold_result(phase, result_message, "오케봇: 추가 확인이 필요합니다.", False, phase_result, True)
        next_phase, reason = self._next_phase(phase, phase_result, auto_run_result)
        finished = next_phase is None
        if not phase_success and phase != "review":
            next_phase = "review"
            finished = False
            reason = "검증 실패로 Review Phase로 이동합니다."
        if not finished:
            self.current_index = self.PHASES.index(next_phase)
        self.workspace.save_current_state(self._current_state())
        return {"completed_phase": phase, "next_phase": self.current_phase() if not finished else phase, "result_message": result_message, "message": "오케봇: 모든 단계가 완료되었습니다." if finished else f"오케봇: {label} 완료. 다음 단계 [{self.current_phase_label()}]로 이동합니다. ({reason})", "finished": finished, "phase_result": phase_result, "needs_user_input": False, "phase_success": phase_success, "auto_run_result": auto_run_result, "route_decision": self.route_decision}

    def _next_phase(self, phase, phase_result, auto_run_result):
        if phase == "review":
            review = phase_result.get("review", {}) if isinstance(phase_result, dict) else {}
            if review.get("failure_found"):
                return "repair", "Review가 실패를 발견하여 Repair Phase로 이동합니다."
        if phase == "repair":
            plan = phase_result.get("repair_plan", {}) if isinstance(phase_result, dict) else {}
            if plan.get("needs_code_bot", True):
                return "code", "Repair 계획을 실제 구현하기 위해 Code Phase로 되돌립니다."
        if phase == "code" and auto_run_result is not None:
            return "review", "Code 후 Run 검증 결과를 Review에서 확인합니다."
        seq = [p for p in (self.route_decision.get("phase_sequence") or []) if p in self.PHASES]
        if phase in seq:
            idx = seq.index(phase)
            if idx + 1 < len(seq):
                return seq[idx + 1], "오케스트레이터 판단 흐름을 따릅니다."
        idx = self.PHASES.index(phase)
        if idx + 1 < len(self.PHASES):
            return self.PHASES[idx + 1], "기본 phase 흐름을 따릅니다."
        return None, "완료"

    def _hold_result(self, phase, result_message, message, phase_success, phase_result, needs_user_input):
        self.workspace.save_current_state({**self._current_state(), "hold_phase": phase})
        return {"completed_phase": phase, "next_phase": phase, "result_message": result_message, "message": message, "finished": False, "phase_result": phase_result, "needs_user_input": needs_user_input, "phase_success": phase_success}

    def reject_current_phase(self):
        label = self.current_phase_label()
        self._log(f"Orchestrator Bot: {label} 진행 보류됨")
        return {"phase": self.current_phase(), "message": f"오케봇: [{label}] 진행을 보류했습니다."}

    def _build_input_data(self, phase):
        return {"phase": phase, "user_message": self.user_message, "context": self.context_payload, "previous_results": self.phase_results}

    def _run_phase(self, phase, input_data):
        if phase == "goal":
            return self._run_goal_phase(input_data)
        if phase == "design":
            return self.structure_architect.run(input_data)
        if phase == "code":
            return self.code_bot.run(input_data)
        if phase == "run":
            return self.run_bot.run(input_data)
        if phase == "review":
            return self.review_bot.run(input_data)
        if phase == "repair":
            return self.repair_bot.run(input_data)
        return {"success": False, "bot": "OrchestratorBot", "message": f"알 수 없는 단계입니다: {phase}"}

    def _run_goal_phase(self, input_data):
        results = []
        context_result = self.context_builder.run(input_data); results.append(context_result)
        input_data = {**input_data, "last_result": context_result, "goal_phase_results": results}
        clarifier_result = self.goal_clarifier.run(input_data); results.append(clarifier_result)
        needs_question = bool(clarifier_result.get("needs_question")) or clarifier_result.get("intent") == "clarification_needed"
        if needs_question and config.auto_accept_goal_defaults():
            clarifier_result["needs_question"] = False
            clarifier_result["intent"] = "create_new_project"
            needs_question = False
        if needs_question:
            return {"success": False, "needs_user_input": True, "bot": "GoalPhase", "message": "Goal Clarifier가 추가 확인이 필요하다고 판단했습니다.", "questions": clarifier_result.get("questions") or [], "results": results}
        input_data = {**input_data, "last_result": clarifier_result, "goal_phase_results": results}
        analyzer_result = self.goal_analyzer.run(input_data); results.append(analyzer_result)
        input_data = {**input_data, "last_result": analyzer_result, "goal_phase_results": results}
        planner_result = self.project_planner.run(input_data); results.append(planner_result)
        return {"success": all(r.get("success") for r in results), "needs_user_input": False, "bot": "GoalPhase", "message": "Goal Phase 봇 실행 완료", "results": results}

    def _make_phase_result_message(self, phase, result):
        lines = [f"{self.PHASE_LABELS.get(phase, phase)} 결과 요약:"]
        if phase == "goal":
            for item in result.get("results", []):
                lines.append(f"- {item.get('bot')}: {item.get('message')}")
                if item.get("intent"):
                    lines.append(f"  - intent: {item.get('intent')}")
                if item.get("confirmed_goal_candidate"):
                    lines.append(f"  - 목표 후보: {item.get('confirmed_goal_candidate')}")
                analysis = item.get("analysis")
                if isinstance(analysis, dict) and analysis.get("requirements"):
                    lines.append("  - 요구사항:")
                    for req in analysis.get("requirements", [])[:8]:
                        lines.append(f"    • {req}")
            return "\n".join(lines)
        if phase == "design":
            design = result.get("design", {})
            lines.append(f"- {result.get('bot')}: {result.get('message')}")
            contract = design.get("feature_contract", {})
            features = contract.get("required_features", {})
            if features:
                lines.append("- Feature Contract:")
                for name, spec in features.items():
                    lines.append(f"  • {name}: {spec.get('description')}")
            for key in ["target_files", "new_files", "modify_files"]:
                if design.get(key):
                    lines.append(f"- {key}:")
                    for item in design.get(key, [])[:10]:
                        lines.append(f"  • {item}")
            return "\n".join(lines)
        if phase == "code":
            lines.append(f"- {result.get('bot')}: {result.get('message')}")
            if result.get("feature_contract"):
                lines.append("- 구현 기준: Feature Contract 포함")
            for report in result.get("candidate_reports", [])[:12]:
                lines.append(f"  • {report.get('candidate_file')} / changed={report.get('changed')}")
            return "\n".join(lines)
        if phase == "run":
            lines.append(f"- {result.get('bot')}: {result.get('message')}")
            for item in result.get("feature_checks", [])[:12]:
                lines.append(f"  • {item.get('feature')}: {item.get('success')} / missing={item.get('missing_tokens')}")
            return "\n".join(lines)
        if phase == "review":
            review = result.get("review", {})
            lines.append(f"- {result.get('bot')}: {result.get('message')}")
            lines.append(f"- failure_found: {review.get('failure_found')}")
            for item in review.get("failure_points", [])[:10]:
                lines.append(f"  • {item}")
            return "\n".join(lines)
        if phase == "repair":
            plan = result.get("repair_plan", {})
            lines.append(f"- {result.get('bot')}: {result.get('message')}")
            for item in plan.get("repair_steps", [])[:10]:
                lines.append(f"  • {item}")
            return "\n".join(lines)
        lines.append(str(result))
        return "\n".join(lines)

    def _current_state(self):
        return {"current_phase": self.current_phase(), "current_phase_label": self.current_phase_label(), "user_message": self.user_message, "context": self.context_payload, "project_metadata": self.project_metadata, "phase_results_keys": list(self.phase_results.keys())}

    def _log(self, message):
        if self.logger:
            self.logger.log(message, "orchestrator")
        else:
            print(message)
