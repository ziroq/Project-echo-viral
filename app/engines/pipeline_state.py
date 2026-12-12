from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class PipelineState:
    """Durable stage ledger. Each update is atomic and survives runner restarts."""

    def __init__(self, job_dir: Path):
        self.job_dir = Path(job_dir)
        self.path = self.job_dir / "pipeline_state.json"
        self.data: dict[str, Any] = {"version": 2, "stages": {}}
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("stages"), dict):
                    self.data = loaded
            except (OSError, json.JSONDecodeError):
                self.data["recovery_note"] = "Previous state file was unreadable; starting a fresh ledger."

    def _save(self) -> None:
        self.job_dir.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".pipeline_state_", suffix=".tmp", dir=self.job_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def start(self, name: str, inputs: dict[str, Any] | None = None) -> None:
        self.data["stages"][name] = {
            "status": "running",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "inputs": inputs or {},
        }
        self._save()

    def complete(self, name: str, outputs: dict[str, Any] | None = None) -> None:
        stage = self.data["stages"].setdefault(name, {})
        stage.update({
            "status": "completed",
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "outputs": outputs or {},
        })
        self._save()

    def fail(self, name: str, error: str) -> None:
        stage = self.data["stages"].setdefault(name, {})
        stage.update({
            "status": "failed",
            "failed_at": datetime.now(timezone.utc).isoformat(),
            "error": str(error)[:2000],
        })
        self._save()
