import json
from pathlib import Path
from datetime import datetime
from threading import Lock


class UsageTracker:
    """로컬 API 사용량/비용 추정 기록기. 실제 청구액은 각 제공사 대시보드 기준이다."""

    DEFAULT_PRICES = {
        # 1M tokens 기준 대략값/사용자 조정용. 실제 비용은 provider dashboard 기준.
        "gpt-5.5": {"input": 5.00, "cached_input": 0.50, "output": 30.00},
        "gpt-5.4": {"input": 2.50, "cached_input": 0.25, "output": 15.00},
        "gpt-5.4-mini": {"input": 0.75, "cached_input": 0.075, "output": 4.50},
        "gpt-4o-mini": {"input": 0.15, "cached_input": 0.075, "output": 0.60},
        "claude": {"input": 3.00, "cached_input": 0.30, "output": 15.00},
        "gemini": {"input": 0.50, "cached_input": 0.05, "output": 2.00},
    }

    def __init__(self):
        self.records = []
        self.lock = Lock()
        self.global_path = Path("workspace/usage/usage.jsonl")
        self._load_existing()

    def _load_existing(self):
        if not self.global_path.exists():
            return
        try:
            for line in self.global_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-1000:]:
                if line.strip():
                    self.records.append(json.loads(line))
        except Exception:
            self.records = []

    def record(self, record):
        record = dict(record)
        record.setdefault("created_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        record.setdefault("estimated_cost_usd", self.estimate_cost(record))
        with self.lock:
            self.records.append(record)
            self.global_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.global_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            project_usage_path = record.get("project_usage_path")
            if project_usage_path:
                p = Path(project_usage_path)
                p.parent.mkdir(parents=True, exist_ok=True)
                with open(p, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def estimate_cost(self, record):
        model = str(record.get("model") or "").lower()
        provider = str(record.get("provider") or "").lower()
        price = self.get_price(model, provider)
        input_tokens = int(record.get("input_tokens") or record.get("estimated_input_tokens") or 0)
        output_tokens = int(record.get("output_tokens") or record.get("estimated_output_tokens") or 0)
        cached_tokens = int(record.get("cached_input_tokens") or 0)
        non_cached_input = max(0, input_tokens - cached_tokens)
        return (
            non_cached_input / 1_000_000 * price["input"]
            + cached_tokens / 1_000_000 * price.get("cached_input", price["input"])
            + output_tokens / 1_000_000 * price["output"]
        )

    def get_price(self, model, provider=""):
        model = model.lower()
        provider = provider.lower()
        for key, value in self.DEFAULT_PRICES.items():
            if key in model:
                return value
        if provider == "anthropic":
            return self.DEFAULT_PRICES["claude"]
        if provider == "gemini":
            return self.DEFAULT_PRICES["gemini"]
        return {"input": 5.00, "cached_input": 0.50, "output": 30.00}

    def summary(self):
        with self.lock:
            records = list(self.records)
        total = {
            "requests": len(records),
            "input_tokens": sum(int(r.get("input_tokens") or r.get("estimated_input_tokens") or 0) for r in records),
            "output_tokens": sum(int(r.get("output_tokens") or r.get("estimated_output_tokens") or 0) for r in records),
            "estimated_cost_usd": sum(float(r.get("estimated_cost_usd") or 0.0) for r in records),
        }
        by_bot = {}
        for r in records:
            bot = r.get("bot_key") or "unknown"
            item = by_bot.setdefault(bot, {"requests": 0, "input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0.0})
            item["requests"] += 1
            item["input_tokens"] += int(r.get("input_tokens") or r.get("estimated_input_tokens") or 0)
            item["output_tokens"] += int(r.get("output_tokens") or r.get("estimated_output_tokens") or 0)
            item["estimated_cost_usd"] += float(r.get("estimated_cost_usd") or 0.0)
        return {"total": total, "by_bot": by_bot, "records": records}

    def bot_summary(self, bot_key):
        return self.summary()["by_bot"].get(bot_key, {"requests": 0, "input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0.0})


usage_tracker = UsageTracker()
