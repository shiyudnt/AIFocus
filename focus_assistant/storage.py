from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from .engine import AnalysisResult


class LocalStore:
    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            override = os.environ.get("AI_FOCUS_DATA_DIR")
            base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
            root = Path(override) if override else base / "AIFocusAssistant"
        self.root = root
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            probe = self.root / ".write-test"
            probe.write_bytes(b"ok")
            probe.unlink()
        except OSError:
            self.root = Path.cwd() / ".focus-assistant-data"
            self.root.mkdir(parents=True, exist_ok=True)
        self.settings_path = self.root / "settings.json"
        self.history_path = self.root / "history.jsonl"
        self.credentials_path = self.root / "credentials.dat"

    def load_settings(self) -> dict[str, object]:
        if not self.settings_path.exists():
            return {}
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8-sig"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def save_settings(self, settings: dict[str, object]) -> None:
        self.settings_path.write_text(
            json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def append_result(self, app: str, result: AnalysisResult, session_id: str) -> None:
        # Window titles are deliberately excluded from persistent history.
        record = {
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "session_id": session_id,
            "application": app,
            "state": result.state.value,
            "attention_score": round(result.relevance * 100),
        }
        with self.history_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
