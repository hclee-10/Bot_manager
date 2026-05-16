import os
import re
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None


class AppConfig:
    """
    Bot Manager 통합 설정 관리자.

    이 파일은 최근 업데이트에서 서로 섞인 설정 방식들을 모두 지원한다.
    지원 범위:
    - 봇별 provider/model 설정
    - OpenAI / Anthropic / Gemini / DeepSeek / OpenAI-compatible / local fallback
    - Code Bot 비용 제한 설정
    - Run Bot 실행 설정
    - Feature Contract 설정
    - 실행 중 .env reload
    """

    def __init__(self, env_path=None):
        self.project_root = Path.cwd()
        self.env_path = Path(env_path) if env_path else self.project_root / ".env"
        self.load_env(override=True)

    # ------------------------------------------------------------
    # .env loading
    # ------------------------------------------------------------
    def load_env(self, override=True):
        if load_dotenv and self.env_path.exists():
            load_dotenv(dotenv_path=self.env_path, override=override)

    def reload(self):
        """실행 중 .env 변경을 반영한다."""
        self.load_env(override=True)

    # ------------------------------------------------------------
    # Basic getters
    # ------------------------------------------------------------
    def get(self, key, default=None):
        return os.getenv(key, default)

    def get_bool(self, key, default=False):
        value = os.getenv(key)
        if value is None:
            return default
        return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}

    def get_int(self, key, default=0):
        value = os.getenv(key)
        if value is None:
            return default
        try:
            return int(value)
        except ValueError:
            return default

    def get_float(self, key, default=0.0):
        value = os.getenv(key)
        if value is None:
            return default
        try:
            return float(value)
        except ValueError:
            return default

    # ------------------------------------------------------------
    # Provider / model helpers
    # ------------------------------------------------------------
    def bot_prefix_from_model_env(self, model_env_name=None):
        """
        예:
        GOAL_CLARIFIER_OPENAI_MODEL -> GOAL_CLARIFIER
        STRUCTURE_ARCHITECT_MODEL   -> STRUCTURE_ARCHITECT
        ORCHESTRATOR_MODEL          -> ORCHESTRATOR
        """
        if not model_env_name:
            return "DEFAULT"

        prefix = str(model_env_name).upper()
        suffixes = [
            "_OPENAI_MODEL",
            "_ANTHROPIC_MODEL",
            "_CLAUDE_MODEL",
            "_GEMINI_MODEL",
            "_GOOGLE_MODEL",
            "_DEEPSEEK_MODEL",
            "_MODEL",
        ]
        for suffix in suffixes:
            if prefix.endswith(suffix):
                return prefix[: -len(suffix)]
        return prefix

    def normalize_provider(self, provider):
        provider = (provider or "openai").strip().lower()
        aliases = {
            "claude": "anthropic",
            "google": "gemini",
            "openai-compatible": "openai_compatible",
            "openai_compat": "openai_compatible",
            "compatible": "openai_compatible",
            "none": "local",
            "local_template": "local",
        }
        return aliases.get(provider, provider)

    def get_provider(self, model_env_name=None, default_provider="openai"):
        prefix = self.bot_prefix_from_model_env(model_env_name)
        candidates = [
            f"{prefix}_PROVIDER",
            f"{prefix}_AI_PROVIDER",
            "AI_PROVIDER",
            "DEFAULT_AI_PROVIDER",
        ]
        for key in candidates:
            value = os.getenv(key)
            if value:
                return self.normalize_provider(value)
        return self.normalize_provider(default_provider)

    def get_model(self, model_env_name=None, default_model="gpt-5.5", provider=None):
        prefix = self.bot_prefix_from_model_env(model_env_name)
        provider = self.normalize_provider(provider or self.get_provider(model_env_name))
        provider_upper = self._safe_env_name(provider)

        candidates = []
        if model_env_name:
            candidates.append(model_env_name)

        candidates.extend([
            f"{prefix}_MODEL",
            f"{prefix}_{provider_upper}_MODEL",
        ])

        # Backward-compatible names
        if provider == "openai":
            candidates.append(f"{prefix}_OPENAI_MODEL")
        elif provider == "anthropic":
            candidates.extend([f"{prefix}_ANTHROPIC_MODEL", f"{prefix}_CLAUDE_MODEL"])
        elif provider == "gemini":
            candidates.extend([f"{prefix}_GEMINI_MODEL", f"{prefix}_GOOGLE_MODEL"])
        elif provider == "deepseek":
            candidates.append(f"{prefix}_DEEPSEEK_MODEL")

        # Provider global defaults
        if provider == "openai":
            candidates.extend(["OPENAI_MODEL"])
        elif provider == "anthropic":
            candidates.extend(["ANTHROPIC_MODEL", "CLAUDE_MODEL"])
        elif provider == "gemini":
            candidates.extend(["GEMINI_MODEL", "GOOGLE_MODEL"])
        elif provider == "deepseek":
            candidates.extend(["DEEPSEEK_MODEL"])
        elif provider == "openai_compatible":
            candidates.extend(["OPENAI_COMPATIBLE_MODEL"])

        candidates.extend(["AI_MODEL", "OPENAI_MODEL"])

        for key in candidates:
            value = os.getenv(key)
            if value:
                return value

        # Provider-specific fallbacks
        if provider == "anthropic":
            return "claude-sonnet-4-5"
        if provider == "gemini":
            return "gemini-2.5-flash"
        if provider == "deepseek":
            return "deepseek-chat"
        return default_model

    def get_provider_api_key(self, provider):
        provider = self.normalize_provider(provider)
        key_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "gemini": "GEMINI_API_KEY",
            "deepseek": "DEEPSEEK_API_KEY",
            "openai_compatible": "OPENAI_COMPATIBLE_API_KEY",
        }
        key_name = key_map.get(provider, "OPENAI_API_KEY")
        if provider == "gemini":
            return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        return os.getenv(key_name)

    # Backward-compatible aliases used by older AIClient versions
    def get_api_key(self, provider):
        return self.get_provider_api_key(provider)

    def has_provider_key(self, provider):
        provider = self.normalize_provider(provider)
        if provider in {"local", "local_template", "none"}:
            return True
        return bool(self.get_provider_api_key(provider))

    def has_openai_key(self):
        return bool(os.getenv("OPENAI_API_KEY"))

    def get_provider_base_url(self, provider):
        provider = self.normalize_provider(provider)
        if provider == "deepseek":
            return os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        if provider == "openai_compatible":
            return os.getenv("OPENAI_COMPATIBLE_BASE_URL")
        return None

    def get_base_url(self, provider):
        return self.get_provider_base_url(provider)

    # ------------------------------------------------------------
    # Runtime options
    # ------------------------------------------------------------
    def fallback_enabled(self):
        return self.get_bool("AI_FALLBACK_ENABLED", True)

    def request_timeout(self):
        return self.get_int("AI_REQUEST_TIMEOUT", 60)

    def max_output_tokens(self, model_env_name=None, default=2500):
        prefix = self.bot_prefix_from_model_env(model_env_name)
        for key in [f"{prefix}_MAX_OUTPUT_TOKENS", "AI_MAX_OUTPUT_TOKENS"]:
            value = self.get_int(key, 0)
            if value > 0:
                return value
        return default

    # ------------------------------------------------------------
    # Code Bot options
    # ------------------------------------------------------------
    def code_bot_mode(self):
        return str(os.getenv("CODE_BOT_MODE", "auto")).strip().lower()

    def code_bot_ai_enabled(self):
        return self.get_bool("CODE_BOT_AI_ENABLED", False)

    def code_bot_max_ai_files(self):
        return self.get_int("CODE_BOT_MAX_AI_FILES", 1)

    def code_bot_max_source_chars(self):
        return self.get_int("CODE_BOT_MAX_SOURCE_CHARS", 8000)

    # ------------------------------------------------------------
    # Orchestrator / autonomy options
    # ------------------------------------------------------------
    def autonomy_mode(self):
        return str(os.getenv("ORCHESTRATOR_AUTONOMY_MODE", os.getenv("AUTO_PHASE_MODE", "assisted"))).strip().lower()

    def auto_phase_mode(self):
        return str(os.getenv("AUTO_PHASE_MODE", self.autonomy_mode())).strip().lower()

    def auto_advance_enabled(self):
        return self.autonomy_mode() in {"auto", "autonomous"} or self.auto_phase_mode() in {"auto", "autonomous", "auto_safe"}

    def auto_accept_goal_defaults(self):
        return self.get_bool("GOAL_AUTO_ACCEPT_WITH_DEFAULTS", self.get_bool("AUTO_ACCEPT_GOAL_DEFAULTS", True))

    def route_updates_to_current_project(self):
        return self.get_bool("ORCHESTRATOR_ROUTE_UPDATES_TO_CURRENT_PROJECT", True)

    def route_skips_goal_for_updates(self):
        return self.get_bool("ORCHESTRATOR_SKIP_GOAL_FOR_UPDATES", True)

    # ------------------------------------------------------------
    # Run Bot options
    # ------------------------------------------------------------
    def auto_run_after_code_enabled(self):
        return self.get_bool("AUTO_RUN_AFTER_CODE", True)

    def run_bot_launch_app_enabled(self):
        return self.get_bool("RUN_BOT_LAUNCH_APP", True)

    def run_bot_launch_app(self):
        return self.run_bot_launch_app_enabled()

    def run_bot_keep_app_open(self):
        return self.get_bool("RUN_BOT_KEEP_APP_OPEN", True)

    def run_bot_observe_seconds(self):
        return self.get_float("RUN_BOT_OBSERVE_SECONDS", 3.0)

    # ------------------------------------------------------------
    # Feature Contract options
    # ------------------------------------------------------------
    def feature_contract_enforced(self):
        return self.get_bool("FEATURE_CONTRACT_ENFORCED", True)

    # ------------------------------------------------------------
    # Usage / cost options
    # ------------------------------------------------------------
    def model_price(self, provider, model):
        provider_key = self._safe_env_name(provider)
        model_key = self._safe_env_name(model)
        return {
            "input_per_1m": self.get_float(
                f"PRICE_{provider_key}_{model_key}_INPUT_PER_1M",
                self.get_float(f"PRICE_{provider_key}_DEFAULT_INPUT_PER_1M", 0.0),
            ),
            "output_per_1m": self.get_float(
                f"PRICE_{provider_key}_{model_key}_OUTPUT_PER_1M",
                self.get_float(f"PRICE_{provider_key}_DEFAULT_OUTPUT_PER_1M", 0.0),
            ),
        }

    def _safe_env_name(self, value):
        return re.sub(r"[^A-Za-z0-9]+", "_", str(value or "").upper()).strip("_")


config = AppConfig()
