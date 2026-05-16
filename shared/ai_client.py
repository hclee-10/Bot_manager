import json
import hashlib
from typing import Any, Dict, Optional
from pathlib import Path

from shared.config import config
from shared.usage_tracker import usage_tracker


class AIClient:
    """
    다중 모델 제공사 공통 AI 클라이언트.

    이번 수정의 핵심:
    - 실행 중 .env 키를 바꿔도 다음 요청에서 다시 읽는다.
    - API 키가 바뀌면 auth_failed 상태를 자동 해제하고 client를 재생성한다.
    - OpenAI / DeepSeek / OpenAI-compatible은 OpenAI SDK 형태로 처리한다.
    - fallback 사용 시에도 비용 추정 기록을 남긴다.
    """

    auth_failed_fingerprints = set()

    def __init__(self, logger=None, model_env_name: Optional[str] = None, default_model: str = "gpt-5.5"):
        self.logger = logger
        self.model_env_name = model_env_name
        self.default_model = default_model
        self.bot_key = self._bot_key_from_env(model_env_name)

        self.provider = None
        self.model = None
        self.enabled = False
        self.fallback_enabled = True
        self.timeout = 60
        self.max_output_tokens = 2500
        self.client = None
        self._runtime_fingerprint = None

        self._refresh_runtime_settings(force=True)

    def json_task(self, system_prompt: str, user_payload: Dict[str, Any], fallback: Dict[str, Any]) -> Dict[str, Any]:
        self._refresh_runtime_settings()

        safe_fallback = self._make_json_safe(fallback)
        safe_payload = self._make_json_safe(user_payload)
        prompt_text = json.dumps(safe_payload, ensure_ascii=False, indent=2)
        estimated_input_tokens = max(1, (len(system_prompt) + len(prompt_text)) // 4)
        project_usage_path = self._project_usage_path(safe_payload)

        if not self.enabled or not self.client:
            self._record_usage("fallback_no_api", estimated_input_tokens, 0, project_usage_path)
            return self._fallback(safe_fallback)

        try:
            if self.provider in {"openai", "deepseek", "openai_compatible", "compatible"}:
                text, usage = self._call_openai_compatible(system_prompt, prompt_text)
            elif self.provider == "anthropic":
                text, usage = self._call_anthropic(system_prompt, prompt_text)
            elif self.provider == "gemini":
                text, usage = self._call_gemini(system_prompt, prompt_text)
            else:
                self._record_usage("fallback_unsupported_provider", estimated_input_tokens, 0, project_usage_path)
                return self._fallback(safe_fallback)

            self._record_usage("success", estimated_input_tokens, 0, project_usage_path, usage)

            parsed = self._parse_json_text(text)
            if not isinstance(parsed, dict):
                self._log("AIClient: JSON 응답 파싱 결과가 dict가 아니어서 fallback 사용")
                return self._fallback(safe_fallback)

            parsed["_usage"] = usage
            parsed["_provider"] = self.provider
            parsed["_model"] = self.model
            return parsed

        except Exception as e:
            message = str(e)
            lower = message.lower()
            if "401" in message or "invalid_api_key" in lower or "incorrect api key" in lower or "authentication" in lower:
                AIClient.auth_failed_fingerprints.add(self._runtime_fingerprint)
                self.enabled = False
                self._log(f"AIClient: {self.provider} API 키 인증 실패 → .env 키를 확인해야 합니다. 키를 바꾼 뒤 다시 요청하면 자동 재시도됩니다.")
                status = "auth_failed"
            elif "timed out" in lower or "timeout" in lower:
                self._log("AIClient: 요청 실패 → Request timed out. payload/출력 크기를 줄이거나 저비용 모델을 사용하세요.")
                status = "timeout"
            else:
                self._log(f"AIClient: 요청 실패 → {e}")
                status = "failed"

            self._record_usage(status, estimated_input_tokens, 0, project_usage_path)
            return self._fallback(safe_fallback)

    def _refresh_runtime_settings(self, force=False):
        config.reload()

        provider = config.get_provider(self.model_env_name, default_provider="openai")
        model = config.get_model(self.model_env_name, self.default_model, provider=provider)
        api_key = config.get_provider_api_key(provider)
        base_url = config.get_provider_base_url(provider)
        timeout = config.request_timeout()
        max_output_tokens = config.max_output_tokens(self.model_env_name)
        fallback_enabled = config.fallback_enabled()

        key_fingerprint = self._fingerprint(api_key)
        runtime_fingerprint = f"{provider}|{model}|{base_url or ''}|{key_fingerprint}"

        if not force and runtime_fingerprint == self._runtime_fingerprint:
            return

        self.provider = provider
        self.model = model
        self.timeout = timeout
        self.max_output_tokens = max_output_tokens
        self.fallback_enabled = fallback_enabled
        self._runtime_fingerprint = runtime_fingerprint
        self.client = None
        self.enabled = False

        if provider in {"local", "local_template", "none"}:
            self._log(f"AIClient: provider={provider} → API 호출 없이 fallback을 사용합니다.")
            return

        if not api_key:
            self._log(f"AIClient: {provider} API 키가 없어 fallback을 사용합니다.")
            return

        if runtime_fingerprint in AIClient.auth_failed_fingerprints:
            self._log(f"AIClient: 현재 {provider} 키는 이전에 인증 실패했습니다. .env를 새 키로 바꾸면 자동 재시도됩니다.")
            return

        try:
            if provider == "openai":
                from openai import OpenAI
                self.client = OpenAI(api_key=api_key)
            elif provider == "deepseek":
                from openai import OpenAI
                self.client = OpenAI(api_key=api_key, base_url=base_url or "https://api.deepseek.com")
            elif provider in {"openai_compatible", "compatible"}:
                from openai import OpenAI
                self.client = OpenAI(api_key=api_key, base_url=base_url)
            elif provider == "anthropic":
                from anthropic import Anthropic
                self.client = Anthropic(api_key=api_key)
            elif provider == "gemini":
                from google import genai
                self.client = genai.Client(api_key=api_key)
            else:
                self._log(f"AIClient: 지원하지 않는 provider={provider}. fallback 사용")
                return

            self.enabled = True
            self._log(f"AIClient: client 준비 완료 / provider={provider} / model={model} / env={self.model_env_name or 'MODEL'}")
        except Exception as e:
            self.enabled = False
            self._log(f"AIClient: {provider} client 초기화 실패 → {e}")

    def _call_openai_compatible(self, system_prompt, prompt_text):
        request_args = {
            "model": self.model,
            "input": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt_text},
            ],
            "timeout": self.timeout,
        }
        if self.max_output_tokens:
            request_args["max_output_tokens"] = self.max_output_tokens
        response = self.client.responses.create(**request_args)
        text = getattr(response, "output_text", "") or ""
        return text, self._extract_openai_usage(response)

    def _call_anthropic(self, system_prompt, prompt_text):
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_output_tokens or 2500,
            system=system_prompt,
            messages=[{"role": "user", "content": prompt_text}],
            timeout=self.timeout,
        )
        parts = []
        for item in getattr(response, "content", []) or []:
            text = getattr(item, "text", None)
            if text:
                parts.append(text)
        usage = getattr(response, "usage", None)
        usage_record = {
            "input_tokens": int(getattr(usage, "input_tokens", 0) or 0) if usage else 0,
            "output_tokens": int(getattr(usage, "output_tokens", 0) or 0) if usage else 0,
            "total_tokens": 0,
            "cached_input_tokens": 0,
        }
        usage_record["total_tokens"] = usage_record["input_tokens"] + usage_record["output_tokens"]
        return "\n".join(parts), usage_record

    def _call_gemini(self, system_prompt, prompt_text):
        contents = f"{system_prompt}\n\nUSER_PAYLOAD_JSON:\n{prompt_text}"
        response = self.client.models.generate_content(
            model=self.model,
            contents=contents,
            config={"max_output_tokens": self.max_output_tokens or 2500},
        )
        text = getattr(response, "text", "") or ""
        usage_meta = getattr(response, "usage_metadata", None)
        input_tokens = int(getattr(usage_meta, "prompt_token_count", 0) or 0) if usage_meta else 0
        output_tokens = int(getattr(usage_meta, "candidates_token_count", 0) or 0) if usage_meta else 0
        total_tokens = int(getattr(usage_meta, "total_token_count", 0) or (input_tokens + output_tokens)) if usage_meta else 0
        return text, {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "cached_input_tokens": 0,
        }

    def _fallback(self, fallback):
        if self.fallback_enabled:
            return fallback
        return {"success": False, "bot": "AIClient", "message": "AI 호출 실패 및 fallback 비활성화", "fallback": fallback}

    def _extract_openai_usage(self, response):
        usage = getattr(response, "usage", None)
        if usage is None:
            return {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "cached_input_tokens": 0}
        if hasattr(usage, "model_dump"):
            data = usage.model_dump()
        elif isinstance(usage, dict):
            data = usage
        else:
            data = {k: getattr(usage, k, 0) for k in ["input_tokens", "output_tokens", "total_tokens"]}
        details = data.get("input_tokens_details") or {}
        cached = details.get("cached_tokens", 0) if isinstance(details, dict) else getattr(details, "cached_tokens", 0)
        return {
            "input_tokens": int(data.get("input_tokens") or 0),
            "output_tokens": int(data.get("output_tokens") or 0),
            "total_tokens": int(data.get("total_tokens") or 0),
            "cached_input_tokens": int(cached or 0),
        }

    def _record_usage(self, status, estimated_input_tokens, estimated_output_tokens, project_usage_path, usage_record=None):
        usage_record = usage_record or {}
        record = {
            "status": status,
            "provider": self.provider,
            "bot_key": self.bot_key,
            "model": self.model,
            "model_env_name": self.model_env_name,
            "estimated_input_tokens": estimated_input_tokens,
            "estimated_output_tokens": estimated_output_tokens,
            "input_tokens": usage_record.get("input_tokens"),
            "output_tokens": usage_record.get("output_tokens"),
            "total_tokens": usage_record.get("total_tokens"),
            "cached_input_tokens": usage_record.get("cached_input_tokens"),
            "project_usage_path": project_usage_path,
        }
        saved = usage_tracker.record(record)
        self._log(
            f"AI usage: provider={self.provider}, bot={self.bot_key}, status={status}, "
            f"in={saved.get('input_tokens') or estimated_input_tokens}, "
            f"out={saved.get('output_tokens') or 0}, est_cost=${saved.get('estimated_cost_usd', 0):.6f}"
        )

    def _project_usage_path(self, safe_payload):
        try:
            paths = ((safe_payload.get("context") or {}).get("workspace_paths") or {})
            project_dir = paths.get("project_dir")
            if project_dir:
                return str(Path(project_dir) / "logs" / "usage.jsonl")
        except Exception:
            pass
        return None

    def _parse_json_text(self, text: str):
        text = (text or "").strip()
        if text.startswith("```"):
            text = text.strip("`").strip()
            if text.startswith("json"):
                text = text[4:].strip()
        try:
            return json.loads(text)
        except Exception:
            pass
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(text[start:end + 1])
        raise ValueError("JSON object not found in model response")

    def _make_json_safe(self, obj, seen=None, depth=0, max_depth=7):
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
            safe = {}
            for key, value in obj.items():
                if key in {"data"}:
                    continue
                safe[str(key)] = self._make_json_safe(value, seen, depth + 1, max_depth)
            seen.remove(obj_id)
            return safe
        if isinstance(obj, (list, tuple, set)):
            seen.add(obj_id)
            safe_list = [self._make_json_safe(item, seen, depth + 1, max_depth) for item in list(obj)[:80]]
            seen.remove(obj_id)
            return safe_list
        return str(obj)

    def _bot_key_from_env(self, env_name):
        if not env_name:
            return "ai_client"
        name = env_name.lower()
        for suffix in ["_openai_model", "_model"]:
            if name.endswith(suffix):
                return name[: -len(suffix)]
        return name

    def _fingerprint(self, value):
        if not value:
            return "none"
        return hashlib.sha1(str(value).encode("utf-8")).hexdigest()[:12]

    def _log(self, message: str):
        if self.logger:
            self.logger.log(message, "system")
        else:
            print(message)
