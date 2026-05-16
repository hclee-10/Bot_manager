from pathlib import Path
import shutil
import difflib
from datetime import datetime


class CandidateManager:
    """
    후보 산출물 적용/비교/복구 관리자.

    기본 정책:
    - 신규 프로젝트: candidate → generated/outputs/app 에 적용
    - 기존 프로젝트가 연결된 경우: 명시적으로 loaded_project_path를 target_root로 전달하면 그쪽에 적용 가능
    - 원본 복구는 original_snapshot 기준으로 target_root에 복원
    """

    def get_paths(self, workspace_paths=None, loaded_project_path=None, apply_mode="output"):
        workspace_paths = workspace_paths or {}
        generated_dir = Path(workspace_paths.get("generated_dir", "workspace/generated"))
        candidate_dir = Path(workspace_paths.get("candidate_dir", generated_dir / "candidate"))
        snapshot_dir = Path(workspace_paths.get("snapshot_dir", generated_dir / "original_snapshot"))
        if apply_mode == "loaded_project" and loaded_project_path:
            target_root = Path(loaded_project_path)
        else:
            target_root = generated_dir / "outputs" / "app"
        return candidate_dir, snapshot_dir, target_root

    def candidate_files(self, candidate_dir):
        candidate_dir = Path(candidate_dir)
        if not candidate_dir.exists():
            return []
        return [p for p in candidate_dir.rglob("*") if p.is_file()]

    def diff_all(self, workspace_paths=None, loaded_project_path=None, apply_mode="output", max_chars=200000):
        candidate_dir, snapshot_dir, _target_root = self.get_paths(workspace_paths, loaded_project_path, apply_mode)
        chunks = []
        for candidate in self.candidate_files(candidate_dir):
            rel = candidate.relative_to(candidate_dir)
            original = snapshot_dir / rel
            old_lines = self._read_lines(original)
            new_lines = self._read_lines(candidate)
            diff = difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=f"original/{rel}",
                tofile=f"candidate/{rel}",
                lineterm="",
            )
            text = "\n".join(diff)
            if not text.strip() and not original.exists():
                text = f"--- original/{rel}\n+++ candidate/{rel}\n@@ new file @@\n" + "\n".join(new_lines[:200])
            if text.strip():
                chunks.append(text)
            if sum(len(c) for c in chunks) > max_chars:
                chunks.append("\n... diff output truncated ...")
                break
        return "\n\n".join(chunks) if chunks else "후보 파일 차이가 없거나 후보 파일이 없습니다."

    def apply_candidates(self, workspace_paths=None, loaded_project_path=None, apply_mode="output"):
        candidate_dir, _snapshot_dir, target_root = self.get_paths(workspace_paths, loaded_project_path, apply_mode)
        applied = []
        if not candidate_dir.exists():
            return {"success": False, "message": "candidate 폴더가 없습니다.", "applied": []}
        for src in self.candidate_files(candidate_dir):
            rel = src.relative_to(candidate_dir)
            dst = target_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            applied.append(str(dst))
        return {"success": True, "message": f"후보 파일 {len(applied)}개 적용 완료", "target_root": str(target_root), "applied": applied}

    def restore_snapshots(self, workspace_paths=None, loaded_project_path=None, apply_mode="output"):
        _candidate_dir, snapshot_dir, target_root = self.get_paths(workspace_paths, loaded_project_path, apply_mode)
        restored = []
        if not snapshot_dir.exists():
            return {"success": False, "message": "original_snapshot 폴더가 없습니다.", "restored": []}
        for src in [p for p in snapshot_dir.rglob("*") if p.is_file()]:
            rel = src.relative_to(snapshot_dir)
            dst = target_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored.append(str(dst))
        return {"success": True, "message": f"스냅샷 {len(restored)}개 복구 완료", "target_root": str(target_root), "restored": restored}

    def _read_lines(self, path):
        path = Path(path)
        if not path.exists():
            return []
        return path.read_text(encoding="utf-8", errors="ignore").splitlines()


candidate_manager = CandidateManager()
