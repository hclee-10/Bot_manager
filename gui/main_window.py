import json
import threading
import time
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import ttk, scrolledtext, messagebox, filedialog

from shared.logger import BotLogger
from shared.usage_tracker import usage_tracker
from shared.candidate_manager import candidate_manager
from shared.config import config
from orchestrator.orchestrator_bot import OrchestratorBot


class BotManagerGUI:
    BOT_CONFIGS = [
        ("orchestrator", "Orchestrator Bot", "Orch"),
        ("goal_clarifier", "Goal Clarifier", "Clarify"),
        ("context_builder", "Context Builder", "Context"),
        ("goal_analyzer", "Goal Analyzer", "Goal"),
        ("project_planner", "Project Planner", "Planner"),
        ("structure_architect", "Structure Architect", "Design"),
        ("code_bot", "Code Bot", "Code"),
        ("run_bot", "Run Bot", "Run"),
        ("review_bot", "Review Bot", "Review"),
        ("repair_bot", "Repair Bot", "Repair"),
        ("bot_log_review", "Bot Log Review", "LogReview"),
    ]

    BOT_RESULT_NAME_TO_KEY = {
        "OrchestratorBot": "orchestrator",
        "GoalClarifierBot": "goal_clarifier",
        "ContextBuilderBot": "context_builder",
        "GoalAnalyzerBot": "goal_analyzer",
        "ProjectPlannerBot": "project_planner",
        "StructureArchitectBot": "structure_architect",
        "CodeBot": "code_bot",
        "RunBot": "run_bot",
        "ReviewBot": "review_bot",
        "RepairBot": "repair_bot",
        "BotLogReviewBot": "bot_log_review",
    }

    PHASES = [
        ("goal", "Goal", "목표 정리"),
        ("design", "Design", "구조 설계"),
        ("code", "Code", "코드 생성"),
        ("run", "Run", "실행 확인"),
        ("review", "Review", "오류 리뷰"),
        ("repair", "Repair", "수정"),
    ]

    STATUS_STYLES = {
        "idle": ("●", "#9aa0a6", "대기"),
        "running": ("●", "#23a455", "작업중"),
        "done": ("●", "#1a73e8", "완료"),
        "error": ("●", "#d93025", "실패"),
        "warn": ("●", "#f9ab00", "확인필요"),
    }

    PHASE_TO_BOT = {
        "goal": ["context_builder", "goal_clarifier", "goal_analyzer", "project_planner"],
        "design": ["structure_architect"],
        "code": ["code_bot"],
        "run": ["run_bot"],
        "review": ["review_bot"],
        "repair": ["repair_bot"],
    }

    def __init__(self, root):
        self.root = root
        self.root.title("Bot Manager")
        self.root.geometry("1480x900")
        self.root.minsize(1180, 760)

        self.status_widgets = {}
        self.phase_widgets = {}
        self.log_boxes = {}
        self.log_buffers = {}
        self.start_times = {}

        self.uploaded_files = []
        self.conversation_history = []
        self.loaded_project_path = None
        self.file_tree = None

        self.worker_running = False
        self.awaiting_clarification = False
        self.pending_goal_text = ""

        self.latest_phase_results = {}
        self.latest_bot_results = {}
        self.current_project_metadata = {}
        self.last_usage_summary = {}

        self.logger = BotLogger(self)
        self.orchestrator = OrchestratorBot(self.logger)

        self.create_widgets()
        self.reset_statuses()
        self.refresh_file_tree()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def create_widgets(self):
        self._build_top_bar()
        self._build_chat_input()
        self._build_phase_tabs()
        self._build_main_area()

    def _build_top_bar(self):
        top = tk.Frame(self.root)
        top.pack(fill="x", padx=16, pady=(10, 6))

        title = tk.Label(top, text="Bot Manager", font=("맑은 고딕", 20, "bold"))
        title.pack(side="left")

        self.summary_label = tk.Label(
            top,
            text="작업중 0 · 완료 0 · 실패 0 · 대기 11",
            fg="#5f6368",
            font=("맑은 고딕", 11, "bold"),
        )
        self.summary_label.pack(side="right")

    def _build_chat_input(self):
        chat_input_frame = tk.LabelFrame(self.root, text="대화 입력", font=("맑은 고딕", 11, "bold"))
        chat_input_frame.pack(fill="x", padx=16, pady=6)

        entry_frame = tk.Frame(chat_input_frame)
        entry_frame.pack(fill="x", padx=8, pady=8)

        self.goal_entry = tk.Entry(entry_frame, font=("맑은 고딕", 12))
        self.goal_entry.pack(side="left", fill="x", expand=True)
        self.goal_entry.insert(0, "달력 만들어줘")
        self.goal_entry.bind("<Return>", lambda _e: self.start_process())

        self.start_button = tk.Button(
            entry_frame,
            text="오케봇에게 보내기",
            font=("맑은 고딕", 12, "bold"),
            width=16,
            command=self.start_process,
        )
        self.start_button.pack(side="left", padx=(10, 0))

        self.approve_button = tk.Button(
            entry_frame,
            text="현재 단계 승인",
            font=("맑은 고딕", 12, "bold"),
            width=16,
            state="disabled",
            command=self.approve_phase,
        )
        self.approve_button.pack(side="left", padx=(8, 0))

        self.hold_button = tk.Button(
            entry_frame,
            text="보류",
            font=("맑은 고딕", 11),
            width=10,
            state="disabled",
            command=self.hold_phase,
        )
        self.hold_button.pack(side="left", padx=(8, 0))

        self.force_phase_var = tk.StringVar(value="자동 라우팅")
        self.force_phase_box = ttk.Combobox(
            entry_frame,
            textvariable=self.force_phase_var,
            width=12,
            state="readonly",
            values=["자동 라우팅", "Goal", "Design", "Code", "Run", "Review", "Repair"],
            font=("맑은 고딕", 10),
        )
        self.force_phase_box.pack(side="left", padx=(8, 0))

        upload_frame = tk.Frame(chat_input_frame)
        upload_frame.pack(fill="x", padx=8, pady=(0, 8))

        tk.Label(upload_frame, text="참고 파일/폴더:", font=("맑은 고딕", 10, "bold")).pack(side="left")

        self.upload_label = tk.Label(
            upload_frame,
            text="선택된 파일 없음",
            fg="#5f6368",
            anchor="w",
            font=("맑은 고딕", 9),
        )
        self.upload_label.pack(side="left", fill="x", expand=True, padx=(8, 8))

        tk.Button(upload_frame, text="파일 추가", font=("맑은 고딕", 9), command=self.add_upload_files).pack(side="left", padx=(0, 4))
        tk.Button(upload_frame, text="폴더 추가", font=("맑은 고딕", 9), command=self.add_upload_folder).pack(side="left", padx=(0, 4))
        tk.Button(upload_frame, text="기존 프로젝트 불러오기", font=("맑은 고딕", 9), command=self.load_existing_project).pack(side="left", padx=(0, 4))
        tk.Button(upload_frame, text="비우기", font=("맑은 고딕", 9), command=self.clear_upload_files).pack(side="left", padx=(0, 4))
        tk.Button(upload_frame, text="파일 트리 새로고침", font=("맑은 고딕", 9), command=self.refresh_file_tree).pack(side="left", padx=(0, 4))
        tk.Button(upload_frame, text="환경 재로드", font=("맑은 고딕", 9), command=self.reload_environment).pack(side="left")

    def _build_phase_tabs(self):
        frame = tk.LabelFrame(self.root, text="승인 기반 작업 단계", font=("맑은 고딕", 11, "bold"))
        frame.pack(fill="x", padx=16, pady=(0, 6))

        row = tk.Frame(frame)
        row.pack(fill="x", padx=8, pady=8)

        for phase_key, phase_title, phase_desc in self.PHASES:
            card = tk.Frame(row, bd=1, relief="solid", padx=8, pady=6)
            card.pack(side="left", fill="x", expand=True, padx=(0, 6))

            dot = tk.Label(card, text="●", fg="#9aa0a6", font=("맑은 고딕", 13, "bold"))
            dot.pack(side="left")

            title = tk.Label(card, text=phase_title, width=8, anchor="w", font=("맑은 고딕", 10, "bold"))
            title.pack(side="left", padx=(4, 2))

            desc = tk.Label(card, text=phase_desc, width=10, anchor="w", font=("맑은 고딕", 9), fg="#5f6368")
            desc.pack(side="left")

            state = tk.Label(card, text="대기", width=8, anchor="w", fg="#9aa0a6", font=("맑은 고딕", 9))
            state.pack(side="left")

            self.phase_widgets[phase_key] = {"dot": dot, "state": state}

    def _build_main_area(self):
        main_pane = ttk.PanedWindow(self.root, orient="horizontal")
        main_pane.pack(fill="both", expand=True, padx=16, pady=8)

        left_frame = tk.Frame(main_pane)
        main_pane.add(left_frame, weight=2)

        self._build_status_panel(left_frame)
        self._build_metric_panel(left_frame)
        self._build_file_panel(left_frame)

        right_pane = ttk.PanedWindow(main_pane, orient="vertical")
        main_pane.add(right_pane, weight=7)

        self._build_orchestrator_chat(right_pane)
        self._build_log_panel(right_pane)

    def _build_status_panel(self, parent):
        status_frame = tk.LabelFrame(parent, text="봇 상태", font=("맑은 고딕", 12, "bold"))
        status_frame.pack(fill="x", expand=False, pady=(0, 8))

        header = tk.Frame(status_frame)
        header.pack(fill="x", padx=8, pady=(6, 2))

        tk.Label(header, text="상태", width=5, anchor="w", font=("맑은 고딕", 9, "bold")).pack(side="left")
        tk.Label(header, text="봇", width=18, anchor="w", font=("맑은 고딕", 9, "bold")).pack(side="left")
        tk.Label(header, text="작업", width=10, anchor="w", font=("맑은 고딕", 9, "bold")).pack(side="left")
        tk.Label(header, text="시간", width=6, anchor="w", font=("맑은 고딕", 9, "bold")).pack(side="left")
        tk.Label(header, text="상세", width=6, anchor="w", font=("맑은 고딕", 9, "bold")).pack(side="left")

        for bot_key, bot_name, _short in self.BOT_CONFIGS:
            self.create_status_row(status_frame, bot_key, bot_name)

    def _build_metric_panel(self, parent):
        metric_frame = tk.LabelFrame(parent, text="API 사용량 / 비용 추정", font=("맑은 고딕", 12, "bold"))
        metric_frame.pack(fill="x", expand=False, pady=(0, 8))

        self.metric_total_label = tk.Label(
            metric_frame,
            text="총 요청 0회 · 입력 0 · 출력 0 · 비용 추정 $0.0000",
            anchor="w",
            font=("맑은 고딕", 10),
        )
        self.metric_total_label.pack(fill="x", padx=8, pady=6)

        self.metric_detail_label = tk.Label(
            metric_frame,
            text="AI 응답 usage가 있는 경우 실제 토큰 기반으로, timeout/fallback은 추정치로 기록됩니다.",
            anchor="w",
            justify="left",
            font=("맑은 고딕", 9),
            fg="#5f6368",
        )
        self.metric_detail_label.pack(fill="x", padx=8, pady=(0, 6))

        btn_row = tk.Frame(metric_frame)
        btn_row.pack(fill="x", padx=8, pady=(0, 6))
        tk.Button(btn_row, text="비용 새로고침", font=("맑은 고딕", 9), command=self.update_usage_panel).pack(side="left")

    def update_usage_panel(self):
        summary = usage_tracker.summary()
        self.last_usage_summary = summary
        total = summary.get("total", {})
        self.metric_total_label.config(
            text=(
                f"총 요청 {total.get('requests', 0)}회 · "
                f"입력 {int(total.get('input_tokens', 0)):,} · "
                f"출력 {int(total.get('output_tokens', 0)):,} · "
                f"비용 추정 ${float(total.get('estimated_cost_usd', 0.0)):.6f}"
            )
        )
        lines = []
        for bot, item in sorted(summary.get("by_bot", {}).items()):
            lines.append(
                f"{bot}: {item.get('requests', 0)}회 / "
                f"in {int(item.get('input_tokens', 0)):,} / "
                f"out {int(item.get('output_tokens', 0)):,} / "
                f"${float(item.get('estimated_cost_usd', 0.0)):.6f}"
            )
        self.metric_detail_label.config(text="\n".join(lines[:8]) if lines else "봇별 사용량 없음")

    def _build_file_panel(self, parent):
        file_frame = tk.LabelFrame(parent, text="작업 파일 / 산출물", font=("맑은 고딕", 12, "bold"))
        file_frame.pack(fill="both", expand=True, pady=(0, 8))

        tree_container = tk.Frame(file_frame)
        tree_container.pack(fill="both", expand=True, padx=8, pady=8)

        self.file_tree = ttk.Treeview(tree_container, columns=("size",), show="tree headings", height=16)
        y_scroll = ttk.Scrollbar(tree_container, orient="vertical", command=self.file_tree.yview)
        x_scroll = ttk.Scrollbar(tree_container, orient="horizontal", command=self.file_tree.xview)
        self.file_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.file_tree.heading("#0", text="파일")
        self.file_tree.heading("size", text="크기")
        self.file_tree.column("#0", width=280, minwidth=160, stretch=True)
        self.file_tree.column("size", width=80, minwidth=70, anchor="e", stretch=False)

        self.file_tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        tree_container.rowconfigure(0, weight=1)
        tree_container.columnconfigure(0, weight=1)

        candidate_buttons = tk.Frame(file_frame)
        candidate_buttons.pack(fill="x", padx=8, pady=(0, 8))
        tk.Button(candidate_buttons, text="후보 Diff 보기", font=("맑은 고딕", 9), command=self.open_candidate_diff).pack(side="left", padx=(0, 4))
        tk.Button(candidate_buttons, text="후보 적용", font=("맑은 고딕", 9), command=self.apply_candidates).pack(side="left", padx=(0, 4))
        tk.Button(candidate_buttons, text="원본 복구", font=("맑은 고딕", 9), command=self.restore_snapshots).pack(side="left")

    def _build_orchestrator_chat(self, parent_pane):
        chat_frame = tk.LabelFrame(parent_pane, text="오케스트레이터 대화 / 승인", font=("맑은 고딕", 12, "bold"))
        parent_pane.add(chat_frame, weight=3)

        self.orch_status_label = tk.Label(
            chat_frame,
            text="대기 중: 대화 내용을 입력하고 [오케봇에게 보내기]를 누르세요.",
            anchor="w",
            fg="#3c4043",
            font=("맑은 고딕", 10, "bold"),
        )
        self.orch_status_label.pack(fill="x", padx=8, pady=(8, 4))

        self.orch_chat = scrolledtext.ScrolledText(chat_frame, font=("맑은 고딕", 10), wrap="word", height=10)
        self.orch_chat.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        self.orch_chat.insert(tk.END, "오케봇 대화창입니다.\n")
        self.orch_chat.configure(state="disabled")

    def _build_log_panel(self, parent_pane):
        log_frame = tk.LabelFrame(parent_pane, text="실시간 로그", font=("맑은 고딕", 12, "bold"))
        parent_pane.add(log_frame, weight=5)

        self.log_notebook = ttk.Notebook(log_frame)
        self.log_notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self.create_log_tab("all", "전체")
        for bot_key, _bot_name, short_name in self.BOT_CONFIGS:
            self.create_log_tab(bot_key, short_name)
        self.create_log_tab("system", "System")

    # ------------------------------------------------------------------
    # File input
    # ------------------------------------------------------------------
    def reload_environment(self):
        config.reload()
        self.append_orch_message("시스템", ".env 환경설정을 다시 읽었습니다. 다음 AI 호출부터 새 키/모델 설정을 사용합니다.")
        self.logger.log("System: .env 환경설정 재로드", "system")

    def _selected_force_phase(self):
        value = getattr(self, "force_phase_var", None)
        if not value:
            return None
        text = value.get().strip().lower()
        mapping = {
            "goal": "goal",
            "design": "design",
            "code": "code",
            "run": "run",
            "review": "review",
            "repair": "repair",
        }
        return mapping.get(text)

    def add_upload_files(self):
        paths = filedialog.askopenfilenames(title="오케봇에게 참고시킬 파일 선택")
        if paths:
            self.uploaded_files.extend(list(paths))
            self._update_upload_label()
            self.append_orch_message("시스템", f"참고 파일 추가됨: {len(paths)}개")
            self.logger.log(f"System: 참고 파일 추가 → {list(paths)}", "system")
            self.refresh_file_tree()

    def add_upload_folder(self):
        path = filedialog.askdirectory(title="오케봇에게 참고시킬 폴더 선택")
        if path:
            self.uploaded_files.append(path)
            self._update_upload_label()
            self.append_orch_message("시스템", f"참고 폴더 추가됨: {Path(path).name}")
            self.logger.log(f"System: 참고 폴더 추가 → {path}", "system")
            self.refresh_file_tree()

    def load_existing_project(self):
        path = filedialog.askdirectory(title="이어서 작업할 기존 프로젝트 선택")
        if not path:
            return

        self.loaded_project_path = path
        project_name = Path(path).name

        self._update_upload_label()
        self.append_orch_message("시스템", f"기존 프로젝트 불러오기 완료: {project_name}")
        self.logger.log(f"System: 기존 프로젝트 선택 → {path}", "system")
        self.orch_status_label.config(text=f"현재 연결 프로젝트: {project_name}", fg="#1a73e8")
        self.refresh_file_tree()

    def clear_upload_files(self):
        self.uploaded_files = []
        self.loaded_project_path = None
        self._update_upload_label()
        self.append_orch_message("시스템", "참고 파일/폴더/기존 프로젝트 선택을 비웠습니다.")
        self.logger.log("System: 참고 파일/폴더/기존 프로젝트 선택 초기화", "system")
        self.refresh_file_tree()

    def _update_upload_label(self):
        labels = []
        if self.loaded_project_path:
            labels.append(f"프로젝트: {Path(self.loaded_project_path).name}")
        if self.uploaded_files:
            names = [Path(p).name for p in self.uploaded_files[-3:]]
            more = "" if len(self.uploaded_files) <= 3 else f" 외 {len(self.uploaded_files) - 3}개"
            labels.append("참고: " + ", ".join(names) + more)
        self.upload_label.config(text=" / ".join(labels) if labels else "선택된 파일 없음")

    def refresh_file_tree(self):
        if not self.file_tree:
            return

        for item in self.file_tree.get_children():
            self.file_tree.delete(item)

        root_path = Path.cwd()
        main_node = self.file_tree.insert("", "end", text=f"Bot_Manager: {root_path.name}", values=("",), open=True)

        for folder_name in ["gui", "orchestrator", "bots", "shared"]:
            path = root_path / folder_name
            if path.exists():
                parent = self.file_tree.insert(main_node, "end", text=folder_name, values=("",), open=False)
                self._insert_tree_items(parent, path, max_depth=3)

        projects_path = root_path / "workspace" / "projects"
        if projects_path.exists():
            workspace_node = self.file_tree.insert(main_node, "end", text="workspace/projects", values=("",), open=True)
            self._insert_tree_items(workspace_node, projects_path, max_depth=4)

        if self.loaded_project_path:
            project_path = Path(self.loaded_project_path)
            if project_path.exists():
                project_node = self.file_tree.insert("", "end", text=f"기존 프로젝트: {project_path.name}", values=("",), open=True)
                self._insert_tree_items(project_node, project_path, max_depth=3)

    def _insert_tree_items(self, parent, path, depth=0, max_depth=3):
        if depth >= max_depth:
            return
        try:
            entries = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        except Exception:
            return

        for child in entries[:180]:
            if child.name in {"__pycache__", ".git", ".venv", "venv", "node_modules"}:
                continue
            size = self._format_size(child) if child.is_file() else ""
            node = self.file_tree.insert(parent, "end", text=child.name, values=(size,), open=False)
            if child.is_dir():
                self._insert_tree_items(node, child, depth + 1, max_depth)

    def _format_size(self, path):
        try:
            size = path.stat().st_size
        except Exception:
            return "?"
        if size < 1024:
            return f"{size}B"
        if size < 1024 * 1024:
            return f"{size / 1024:.1f}KB"
        return f"{size / (1024 * 1024):.1f}MB"

    # ------------------------------------------------------------------
    # Main flow
    # ------------------------------------------------------------------
    def start_process(self):
        config.reload()
        if self.worker_running:
            messagebox.showinfo("작업 중", "현재 봇 작업이 진행 중입니다. 완료 후 다시 시도해주세요.")
            return

        user_message = self.goal_entry.get().strip()
        if not user_message:
            messagebox.showinfo("입력 필요", "오케봇에게 전달할 내용을 입력해주세요.")
            return

        active_project_dir = None
        if self.current_project_metadata:
            active_project_dir = (self.current_project_metadata.get("paths") or {}).get("project_dir")
        if not active_project_dir and self.loaded_project_path:
            active_project_dir = self.loaded_project_path

        reuse_current_project = False
        if self.awaiting_clarification and self.pending_goal_text:
            combined_message = f"{self.pending_goal_text}\n\n추가 답변:\n{user_message}"
            reuse_current_project = True
        else:
            combined_message = user_message
            self.reset_statuses()
            # 현재 프로젝트에서 추가 수정하는 경우에도 상세 결과는 새 요청 기준으로 갱신한다.
            self.latest_phase_results = {}
            self.latest_bot_results = {}

        force_phase = self._selected_force_phase()

        context_payload = {
            "uploaded_files": list(self.uploaded_files),
            "loaded_project_path": self.loaded_project_path,
            "active_project_dir": active_project_dir,
            "conversation_history": list(self.conversation_history),
            "reuse_current_project": reuse_current_project,
            "force_phase": force_phase,
        }

        self.conversation_history.append({
            "speaker": "user",
            "message": user_message,
            **context_payload,
        })

        self.append_orch_message("이훈찬님", user_message)
        if active_project_dir:
            self.append_orch_message("현재 작업 프로젝트", f"- {active_project_dir}")
        if self.loaded_project_path:
            self.append_orch_message("연결된 기존 프로젝트", f"- {self.loaded_project_path}")
        if self.uploaded_files:
            file_summary = "\n".join(f"- {p}" for p in self.uploaded_files)
            self.append_orch_message("첨부 참고자료", file_summary)

        self.awaiting_clarification = False
        self.pending_goal_text = combined_message

        try:
            result = self.orchestrator.start_goal(combined_message, context_payload=context_payload)
            self.current_project_metadata = result.get("project_metadata", {})
        except Exception:
            self.append_orch_message("오류", f"오케스트레이터 시작 실패:\n{traceback.format_exc()}")
            self.logger.log(f"System: 오케스트레이터 시작 실패 → {traceback.format_exc()}", "system")
            self.set_bot_status("orchestrator", "error", "실패")
            return

        start_phase = result.get("phase", self.orchestrator.current_phase())
        route = result.get("route", {})
        self.append_orch_message("오케봇", result["message"])
        self.set_bot_status("orchestrator", "running", "자동라우팅")
        self.set_phase_status(start_phase, "running", "자동진행")
        self.orch_status_label.config(text=f"{start_phase} Phase 자동 실행 중입니다. route={route.get('reason','')}", fg="#23a455")
        self.refresh_file_tree()

        self._run_current_phase_async(auto_goal=(start_phase == "goal"))
    def approve_phase(self):
        if self.worker_running:
            messagebox.showinfo("작업 중", "현재 봇 작업이 진행 중입니다. 완료 후 다시 시도해주세요.")
            return

        current_phase = self.orchestrator.current_phase()
        if current_phase == "goal":
            messagebox.showinfo("Goal Phase", "Goal Phase는 대화 입력 후 자동으로 실행됩니다.")
            return

        self._run_current_phase_async(auto_goal=False)

    def _run_current_phase_async(self, auto_goal=False):
        phase = self.orchestrator.current_phase()
        phase_bots = self.PHASE_TO_BOT.get(phase, [])

        self.worker_running = True
        self._set_controls_for_worker(True)

        self.set_phase_status(phase, "running", "진행")
        for bot_key in phase_bots:
            self.set_bot_status(bot_key, "running", "작업중")

        thread = threading.Thread(
            target=self._phase_worker,
            args=(phase, auto_goal),
            daemon=True,
        )
        thread.start()

    def _phase_worker(self, phase, auto_goal):
        try:
            result = self.orchestrator.approve_current_phase()
            self.root.after(0, self._handle_phase_result, phase, result, None)
        except Exception:
            error_text = traceback.format_exc()
            self.root.after(0, self._handle_phase_result, phase, None, error_text)

    def _handle_phase_result(self, phase, result, error_text):
        self.worker_running = False
        self._set_controls_for_worker(False)

        if error_text:
            self.append_orch_message("오류", error_text)
            self.logger.log(f"System: Phase 실행 예외 → {error_text}", "system")
            self.set_phase_status(phase, "error", "실패")
            self.set_bot_status("orchestrator", "error", "실패")
            self.refresh_file_tree()
            return

        phase_result = result.get("phase_result", {})
        phase_success = result.get("phase_success", bool(phase_result.get("success", True)))
        needs_user_input = result.get("needs_user_input", False)
        auto_run_result = result.get("auto_run_result") or phase_result.get("auto_run_result")

        self.latest_phase_results[phase] = phase_result
        self._store_bot_results(phase_result)
        if auto_run_result:
            self.latest_phase_results["run"] = auto_run_result
            self._store_bot_results(auto_run_result)

        self.append_orch_message("단계 결과", result.get("result_message", ""))
        self.append_orch_message("오케봇", result.get("message", ""))

        if needs_user_input:
            self._mark_phase_bot_results(phase, phase_result, default_state="done")
            self.set_bot_status("goal_clarifier", "warn", "확인필요")
            self.set_phase_status(phase, "warn", "확인필요")
            self.set_bot_status("orchestrator", "warn", "확인")
            self.awaiting_clarification = True
            self.orch_status_label.config(text="추가 답변 필요: 대화 입력창에 보완해서 다시 보내세요.", fg="#f9ab00")
            self.start_button.config(text="답변 보내기", state="normal")
            self.approve_button.config(state="disabled")
            self.hold_button.config(state="normal")
            self.refresh_file_tree()
            self.update_usage_panel()
            return

        if not phase_success:
            self._mark_phase_bot_results(phase, phase_result, default_state="warn")
            self.set_phase_status(phase, "error", "실패")
            self.set_bot_status("orchestrator", "warn", "확인")
            self.orch_status_label.config(text="현재 단계에 문제가 있습니다. 로그와 상세창을 확인하세요.", fg="#d93025")
            self.approve_button.config(state="normal")
            self.hold_button.config(state="normal")
            self.refresh_file_tree()
            self.update_usage_panel()
            return

        self._mark_phase_bot_results(phase, phase_result, default_state="done")
        self.set_phase_status(phase, "done", "완료")

        if auto_run_result:
            # Code 완료 후 Run Bot이 자동으로 수행된 경우 UI도 같이 반영한다.
            if auto_run_result.get("success"):
                self.set_bot_status("run_bot", "done", "실행됨")
                self.set_phase_status("run", "done", "자동완료")
            else:
                self.set_bot_status("run_bot", "error", "실패")
                self.set_phase_status("run", "error", "실패")

        self.update_usage_panel()

        if result.get("finished"):
            self.approve_button.config(state="disabled")
            self.hold_button.config(state="disabled")
            self.start_button.config(text="오케봇에게 보내기", state="normal")
            self.set_bot_status("orchestrator", "done", "완료")
            self.orch_status_label.config(text="모든 MVP 단계 완료", fg="#188038")
            self.refresh_file_tree()
            return

        next_phase = result.get("next_phase")
        if next_phase:
            self.set_phase_status(next_phase, "running", "승인대기")

        self.set_bot_status("orchestrator", "running", "대기")
        self.start_button.config(text="오케봇에게 보내기", state="normal")
        self.approve_button.config(state="normal")
        self.hold_button.config(state="normal")
        self.refresh_file_tree()

        if config.auto_advance_enabled() and next_phase:
            self.orch_status_label.config(text=f"자동화 모드: 다음 단계 [{next_phase}]를 자동 실행합니다.", fg="#23a455")
            self.root.after(500, self._auto_continue_if_idle)
        else:
            self.orch_status_label.config(text="승인 대기 중: 다음 단계를 진행할지 선택하세요.", fg="#d97706")
    def hold_phase(self):
        result = self.orchestrator.reject_current_phase()
        self.append_orch_message("오케봇", result["message"])
        self.orch_status_label.config(text="현재 단계가 보류되었습니다.", fg="#d93025")

    def _auto_continue_if_idle(self):
        if self.worker_running:
            return
        if not config.auto_advance_enabled():
            return
        current_phase = self.orchestrator.current_phase()
        if current_phase == "goal":
            return
        self._run_current_phase_async(auto_goal=False)

    def _current_workspace_paths(self):
        try:
            return self.orchestrator.context_payload.get("workspace_paths", {})
        except Exception:
            return {}

    def open_candidate_diff(self):
        workspace_paths = self._current_workspace_paths()
        diff_text = candidate_manager.diff_all(workspace_paths, self.loaded_project_path)
        window = tk.Toplevel(self.root)
        window.title("후보 Diff 보기")
        window.geometry("1100x760")
        text = scrolledtext.ScrolledText(window, font=("Consolas", 10), wrap="none")
        text.pack(fill="both", expand=True, padx=8, pady=8)
        text.insert(tk.END, diff_text)
        text.configure(state="disabled")

    def apply_candidates(self):
        workspace_paths = self._current_workspace_paths()
        result = candidate_manager.apply_candidates(workspace_paths, self.loaded_project_path, apply_mode=config.get("CANDIDATE_APPLY_MODE", "output"))
        self.append_orch_message("시스템", result.get("message", "후보 적용 처리"))
        self.logger.log(f"System: 후보 적용 → {result}", "system")
        self.refresh_file_tree()
        messagebox.showinfo("후보 적용", result.get("message", "처리 완료"))

    def restore_snapshots(self):
        workspace_paths = self._current_workspace_paths()
        result = candidate_manager.restore_snapshots(workspace_paths, self.loaded_project_path, apply_mode=config.get("CANDIDATE_APPLY_MODE", "output"))
        self.append_orch_message("시스템", result.get("message", "원본 복구 처리"))
        self.logger.log(f"System: 원본 복구 → {result}", "system")
        self.refresh_file_tree()
        messagebox.showinfo("원본 복구", result.get("message", "처리 완료"))

    def _set_controls_for_worker(self, running):
        if running:
            self.start_button.config(state="disabled")
            self.approve_button.config(state="disabled")
            self.hold_button.config(state="disabled")
            self.root.title("Bot Manager - 작업 중")
        else:
            self.start_button.config(state="normal")
            self.root.title("Bot Manager")

    # ------------------------------------------------------------------
    # Status / Result detail
    # ------------------------------------------------------------------
    def _store_bot_results(self, phase_result):
        if not isinstance(phase_result, dict):
            return

        bot_name = phase_result.get("bot")
        bot_key = self.BOT_RESULT_NAME_TO_KEY.get(bot_name)
        if bot_key:
            self.latest_bot_results[bot_key] = phase_result

        for item in phase_result.get("results", []) or []:
            child_bot_name = item.get("bot")
            child_key = self.BOT_RESULT_NAME_TO_KEY.get(child_bot_name)
            if child_key:
                self.latest_bot_results[child_key] = item

    def _mark_phase_bot_results(self, phase, phase_result, default_state="done"):
        phase_bots = self.PHASE_TO_BOT.get(phase, [])
        for bot_key in phase_bots:
            self.set_bot_status(bot_key, "idle", "대기")

        if phase == "goal":
            for item in phase_result.get("results", []) or []:
                bot_key = self.BOT_RESULT_NAME_TO_KEY.get(item.get("bot"))
                if not bot_key:
                    continue

                if item.get("needs_question") or item.get("intent") == "clarification_needed":
                    self.set_bot_status(bot_key, "warn", "확인필요")
                elif item.get("success", True):
                    self.set_bot_status(bot_key, default_state, "완료" if default_state == "done" else "확인")
                else:
                    self.set_bot_status(bot_key, "error", "실패")
            return

        main_bot_key = None
        if isinstance(phase_result, dict):
            main_bot_key = self.BOT_RESULT_NAME_TO_KEY.get(phase_result.get("bot"))

        for bot_key in phase_bots:
            if phase_result.get("success", True):
                self.set_bot_status(bot_key, default_state, "완료" if default_state == "done" else "확인")
            else:
                self.set_bot_status(bot_key, "error", "실패")

        if main_bot_key and main_bot_key not in phase_bots:
            self.set_bot_status(main_bot_key, default_state, "완료")

    def create_status_row(self, parent, bot_key, name):
        frame = tk.Frame(parent)
        frame.pack(fill="x", padx=8, pady=3)

        dot, color, state_text = self.STATUS_STYLES["idle"]

        dot_label = tk.Label(frame, text=dot, fg=color, width=3, anchor="w", font=("맑은 고딕", 14, "bold"))
        dot_label.pack(side="left")

        name_label = tk.Label(frame, text=name, width=18, anchor="w", font=("맑은 고딕", 10, "bold"))
        name_label.pack(side="left")

        text_label = tk.Label(frame, text=state_text, fg=color, width=10, anchor="w", font=("맑은 고딕", 10))
        text_label.pack(side="left")

        elapsed_label = tk.Label(frame, text="-", width=6, anchor="w", font=("맑은 고딕", 9), fg="#5f6368")
        elapsed_label.pack(side="left")

        detail_button = tk.Button(frame, text="보기", width=5, font=("맑은 고딕", 8), command=lambda k=bot_key: self.open_bot_detail(k))
        detail_button.pack(side="left", padx=(4, 0))

        self.status_widgets[bot_key] = {
            "dot": dot_label,
            "name": name_label,
            "text": text_label,
            "elapsed": elapsed_label,
            "detail_button": detail_button,
            "state": "idle",
        }

    def create_log_tab(self, bot_key, title):
        frame = tk.Frame(self.log_notebook)
        text_box = scrolledtext.ScrolledText(frame, font=("맑은 고딕", 10), wrap="word")
        text_box.pack(fill="both", expand=True)
        self.log_notebook.add(frame, text=title)
        self.log_boxes[bot_key] = text_box
        self.log_buffers.setdefault(bot_key, [])

    def open_bot_detail(self, bot_key):
        title = self._bot_display_name(bot_key)
        window = tk.Toplevel(self.root)
        window.title(f"{title} 상세")
        window.geometry("1000x760")
        window.transient(self.root)

        notebook = ttk.Notebook(window)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)

        result_tab = tk.Frame(notebook)
        notebook.add(result_tab, text="결과 JSON")

        result_text = scrolledtext.ScrolledText(result_tab, font=("Consolas", 10), wrap="none")
        result_text.pack(fill="both", expand=True)

        result = self.latest_bot_results.get(bot_key, {})
        safe_result = self._make_json_safe(result)
        result_text.insert(tk.END, json.dumps(safe_result, ensure_ascii=False, indent=2))
        result_text.configure(state="disabled")

        log_tab = tk.Frame(notebook)
        notebook.add(log_tab, text="로그")

        log_text = scrolledtext.ScrolledText(log_tab, font=("맑은 고딕", 10), wrap="word")
        log_text.pack(fill="both", expand=True)
        logs = self.log_buffers.get(bot_key, [])
        log_text.insert(tk.END, "".join(logs[-500:]) if logs else "아직 해당 봇 로그가 없습니다.")
        log_text.configure(state="disabled")

        usage_tab = tk.Frame(notebook)
        notebook.add(usage_tab, text="비용/사용량")
        usage_text = scrolledtext.ScrolledText(usage_tab, font=("맑은 고딕", 10), wrap="word")
        usage_text.pack(fill="both", expand=True)
        bot_usage = usage_tracker.bot_summary(bot_key)
        usage_text.insert(
            tk.END,
            "이 비용은 로컬 추정치입니다. 실제 청구액은 각 API 제공사 대시보드가 기준입니다.\n\n"
            f"요청 수: {bot_usage.get('requests', 0)}\n"
            f"입력 토큰: {int(bot_usage.get('input_tokens', 0)):,}\n"
            f"출력 토큰: {int(bot_usage.get('output_tokens', 0)):,}\n"
            f"비용 추정: ${float(bot_usage.get('estimated_cost_usd', 0.0)):.6f}\n"
        )
        usage_text.configure(state="disabled")

        if bot_key == "structure_architect":
            diagram_tab = tk.Frame(notebook)
            notebook.add(diagram_tab, text="기능 구성도")
            self._build_diagram_view(diagram_tab, result)

            mockup_tab = tk.Frame(notebook)
            notebook.add(mockup_tab, text="GUI 목업")
            self._build_mockup_view(mockup_tab, result)

    def _build_diagram_view(self, parent, result):
        canvas = tk.Canvas(parent, bg="white", height=520)
        canvas.pack(fill="both", expand=True, padx=8, pady=8)

        design = result.get("design", {}) if isinstance(result, dict) else {}
        diagram = design.get("feature_diagram") or design.get("diagram") or {}
        nodes = diagram.get("nodes", [])
        edges = diagram.get("edges", [])

        if not nodes:
            nodes = [
                {"id": "app", "label": "앱", "type": "root"},
                {"id": "ui", "label": "GUI", "type": "screen"},
                {"id": "logic", "label": "기능 로직", "type": "feature"},
                {"id": "storage", "label": "저장소", "type": "data"},
            ]
            edges = [
                {"from": "app", "to": "ui", "label": "표시"},
                {"from": "ui", "to": "logic", "label": "이벤트"},
                {"from": "logic", "to": "storage", "label": "저장"},
            ]

        canvas.create_text(30, 25, text=diagram.get("title", "기능 구성도"), anchor="w", font=("맑은 고딕", 16, "bold"))

        positions = {}
        start_x = 60
        start_y = 80
        box_w = 180
        box_h = 60
        gap_x = 60
        gap_y = 80
        cols = 3

        for idx, node in enumerate(nodes):
            row = idx // cols
            col = idx % cols
            x = start_x + col * (box_w + gap_x)
            y = start_y + row * (box_h + gap_y)
            positions[node.get("id")] = (x, y, x + box_w, y + box_h)

        for edge in edges:
            src = positions.get(edge.get("from"))
            dst = positions.get(edge.get("to"))
            if not src or not dst:
                continue

            sx = (src[0] + src[2]) / 2
            sy = src[3]
            dx = (dst[0] + dst[2]) / 2
            dy = dst[1]
            canvas.create_line(sx, sy, dx, dy, arrow=tk.LAST, width=2)
            if edge.get("label"):
                canvas.create_text((sx + dx) / 2, (sy + dy) / 2 - 8, text=edge.get("label"), font=("맑은 고딕", 9), fill="#5f6368")

        for node in nodes:
            node_id = node.get("id")
            x1, y1, x2, y2 = positions[node_id]
            node_type = node.get("type", "feature")
            fill = "#e8f0fe" if node_type == "root" else ("#e6f4ea" if node_type == "data" else "#f8fafd")
            canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline="#5f6368", width=2)
            canvas.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=node.get("label", node_id), font=("맑은 고딕", 11, "bold"), width=box_w - 20)

    def _build_mockup_view(self, parent, result):
        design = result.get("design", {}) if isinstance(result, dict) else {}
        mockup = design.get("gui_mockup", {})

        top = tk.Label(parent, text=mockup.get("window_title", "GUI 목업"), font=("맑은 고딕", 16, "bold"))
        top.pack(anchor="w", padx=10, pady=(10, 4))

        text = scrolledtext.ScrolledText(parent, font=("맑은 고딕", 11), wrap="word")
        text.pack(fill="both", expand=True, padx=10, pady=10)

        lines = []
        for area in mockup.get("layout", []):
            lines.append(f"[{area.get('area', '영역')}]")
            for widget in area.get("widgets", []):
                lines.append(f"- {widget}")
            lines.append("")

        notes = mockup.get("notes", [])
        if notes:
            lines.append("[설계 메모]")
            for note in notes:
                lines.append(f"- {note}")

        text.insert(tk.END, "\n".join(lines) if lines else "GUI 목업 데이터가 아직 없습니다.")
        text.configure(state="disabled")

    def _bot_display_name(self, bot_key):
        for key, name, _short in self.BOT_CONFIGS:
            if key == bot_key:
                return name
        return bot_key

    # ------------------------------------------------------------------
    # Logging / status
    # ------------------------------------------------------------------
    def append_orch_message(self, speaker, text):
        self.orch_chat.configure(state="normal")
        self.orch_chat.insert(tk.END, f"\n[{speaker}]\n{text}\n")
        self.orch_chat.see(tk.END)
        self.orch_chat.configure(state="disabled")

    def log(self, message, bot_key="system"):
        try:
            self.root.after(0, self._append_log, message, bot_key)
        except Exception:
            pass

    def _append_log(self, message, bot_key="system"):
        now = time.strftime("%H:%M:%S")
        line = f"[{now}] {message}\n"

        self.log_buffers.setdefault("all", []).append(line)
        self.log_buffers.setdefault(bot_key, []).append(line)

        self._insert_log("all", line)

        if bot_key in self.log_boxes:
            self._insert_log(bot_key, line)
        else:
            self._insert_log("system", line)

        # 로그 버퍼 과도 증가 방지
        for key in list(self.log_buffers.keys()):
            if len(self.log_buffers[key]) > 1500:
                self.log_buffers[key] = self.log_buffers[key][-1000:]

    def _insert_log(self, bot_key, line):
        box = self.log_boxes.get(bot_key)
        if not box:
            return
        box.insert(tk.END, line)
        box.see(tk.END)

    def set_bot_status(self, bot_key, state="idle", text=None):
        if bot_key not in self.status_widgets:
            return
        if state not in self.STATUS_STYLES:
            state = "idle"
        dot, color, default_text = self.STATUS_STYLES[state]
        widgets = self.status_widgets[bot_key]
        widgets["dot"].config(text=dot, fg=color)
        widgets["text"].config(text=text or default_text, fg=color)
        widgets["state"] = state
        if state == "running":
            self.start_times[bot_key] = time.time()
            widgets["elapsed"].config(text="0s")
        elif state in ("done", "error", "warn"):
            started = self.start_times.get(bot_key)
            widgets["elapsed"].config(text=f"{int(time.time() - started)}s" if started else "-")
        elif state == "idle":
            self.start_times.pop(bot_key, None)
            widgets["elapsed"].config(text="-")
        self.update_summary()

    def set_phase_status(self, phase_key, state="idle", text=None):
        if phase_key not in self.phase_widgets:
            return
        if state not in self.STATUS_STYLES:
            state = "idle"
        _dot, color, default_text = self.STATUS_STYLES[state]
        widgets = self.phase_widgets[phase_key]
        widgets["dot"].config(fg=color)
        widgets["state"].config(text=text or default_text, fg=color)

    def reset_statuses(self):
        self.start_times.clear()
        for bot_key in list(self.status_widgets.keys()):
            self.set_bot_status(bot_key, "idle", "대기")
        for phase_key in list(self.phase_widgets.keys()):
            self.set_phase_status(phase_key, "idle", "대기")
        self.orch_status_label.config(text="대기 중: 대화 내용을 입력하고 [오케봇에게 보내기]를 누르세요.", fg="#3c4043")
        self.start_button.config(text="오케봇에게 보내기", state="normal")
        self.approve_button.config(state="disabled")
        self.hold_button.config(state="disabled")

    def update_summary(self):
        counts = {"idle": 0, "running": 0, "done": 0, "error": 0, "warn": 0}
        for data in self.status_widgets.values():
            counts[data.get("state", "idle")] += 1
        self.summary_label.config(
            text=f"작업중 {counts['running']} · 완료 {counts['done']} · 실패 {counts['error']} · 대기 {counts['idle']}",
            fg="#d93025" if counts["error"] else ("#23a455" if counts["running"] else "#5f6368"),
        )

    def _make_json_safe(self, obj, seen=None, depth=0, max_depth=9):
        if seen is None:
            seen = set()
        if depth > max_depth:
            return "<max_depth_exceeded>"
        if obj is None or isinstance(obj, (str, int, float, bool)):
            return obj
        obj_id = id(obj)
        if obj_id in seen:
            return "<circular_reference>"
        if isinstance(obj, dict):
            seen.add(obj_id)
            out = {}
            for key, value in obj.items():
                if key == "data":
                    continue
                out[str(key)] = self._make_json_safe(value, seen, depth + 1, max_depth)
            seen.remove(obj_id)
            return out
        if isinstance(obj, (list, tuple, set)):
            seen.add(obj_id)
            out = [self._make_json_safe(item, seen, depth + 1, max_depth) for item in obj]
            seen.remove(obj_id)
            return out
        return str(obj)
