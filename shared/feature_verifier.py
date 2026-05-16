from __future__ import annotations
from pathlib import Path
from typing import Dict, Any, List


def read_candidate_text(candidate_root: Path) -> str:
    chunks = []
    if not candidate_root.exists():
        return ""
    for path in candidate_root.rglob("*.py"):
        try:
            chunks.append(f"\n# FILE: {path}\n")
            chunks.append(path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
    return "\n".join(chunks)


def verify_feature_contract(candidate_root, contract: Dict[str, Any]) -> List[Dict[str, Any]]:
    candidate_root = Path(candidate_root)
    text = read_candidate_text(candidate_root)
    checks = []
    for feature_name, spec in ((contract or {}).get("required_features") or {}).items():
        if not spec.get("required", False):
            continue
        tokens = spec.get("evidence_tokens") or []
        missing = [token for token in tokens if token not in text]
        checks.append({
            "feature": feature_name,
            "success": not missing,
            "description": spec.get("description", ""),
            "required_tokens": tokens,
            "missing_tokens": missing,
            "evidence": "token verification" if not missing else "missing required implementation tokens",
        })
    return checks
