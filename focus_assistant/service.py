from __future__ import annotations

import threading
import time
from datetime import datetime
from typing import Any

from .ai import AsyncModelJudge, DeepSeekClassifier, combine_analysis
from .credentials import CredentialStore
from .engine import AnalysisResult, FocusState, GoalConfig, SessionEngine, WindowSnapshot, baseline_analysis
from .storage import LocalStore
from .vision import VisionMonitor
from .windows import ActiveWindowCollector


APP_TITLE = "AI Focus Assistant"


def is_assistant_window(snapshot: WindowSnapshot) -> bool:
    return APP_TITLE.casefold() in snapshot.title.casefold()


class FocusService:
    def __init__(self) -> None:
        self.store = LocalStore()
        saved = self.store.load_settings()
        self.credentials = CredentialStore(self.store.credentials_path)
        self.collector = ActiveWindowCollector()
        self.vision = VisionMonitor()
        self.vision.set_enabled(bool(saved.get("vision_enabled", False)))
        self.lock = threading.RLock()
        self.engine: SessionEngine | None = None
        self.judge: AsyncModelJudge | None = None
        self.session_id = ""
        self.save_history = True
        self.current_snapshot = WindowSnapshot("等待开始", "")
        self.current_analysis = AnalysisResult(FocusState.NEUTRAL, 0.5, "等待开始")
        self.last_update = None
        self.last_history_key = ""
        self.last_history_at = 0.0
        self.reminder_id = 0
        self.completed = False
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._monitor, name="focus-monitor", daemon=True)
        self._thread.start()

    def settings(self) -> dict[str, Any]:
        saved = self.store.load_settings()
        return {
            "api_key_configured": bool(self.credentials.load_api_key()),
            "model": "deepseek-v4-flash",
            "goal": str(saved.get("goal", "完成当前编程任务")),
            "duration": int(saved.get("duration", 25)),
            "delay": int(saved.get("delay", 30)),
            "save_history": bool(saved.get("save_history", True)),
            "vision_enabled": self.vision.enabled,
            "vision_status": self.vision.status,
            "theme_mode": "dark" if saved.get("theme_mode") == "dark" else "light",
        }

    def set_theme_mode(self, mode: str) -> dict[str, str]:
        if mode not in {"light", "dark"}:
            raise ValueError("无效的主题模式")
        with self.lock:
            saved = self.store.load_settings()
            saved["theme_mode"] = mode
            self.store.save_settings(saved)
        return {"theme_mode": mode}

    def set_vision_enabled(self, enabled: bool) -> dict[str, Any]:
        with self.lock:
            self.vision.set_enabled(enabled)
            saved = self.store.load_settings()
            saved["vision_enabled"] = enabled
            self.store.save_settings(saved)
            return {"vision_enabled": enabled, "vision_status": self.vision.status}

    def update_vision(self, status: str) -> dict[str, Any]:
        with self.lock:
            self.vision.update(status)
            return {"vision_enabled": self.vision.enabled, "vision_status": self.vision.status}

    def save_and_check_api_key(self, api_key: str) -> dict[str, Any]:
        self.credentials.save_api_key(api_key)
        try:
            DeepSeekClassifier(api_key=api_key).check_availability()
            return {"configured": True, "available": True, "message": "模型可用"}
        except RuntimeError as exc:
            return {"configured": True, "available": False, "message": str(exc)}

    def check_saved_api_key(self) -> dict[str, Any]:
        api_key = self.credentials.load_api_key()
        if not api_key:
            raise ValueError("尚未保存 API 密钥")
        DeepSeekClassifier(api_key=api_key).check_availability()
        return {"ok": True, "message": "模型可用"}

    def start_session(self, data: dict[str, Any]) -> dict[str, Any]:
        goal = str(data.get("goal", "")).strip()
        if not goal:
            raise ValueError("本次目标不能为空")
        api_key = self.credentials.load_api_key()
        if not api_key:
            raise ValueError("请先在设置中保存 DeepSeek API 密钥")
        duration = max(1, min(240, int(data.get("duration", 25))))
        delay = max(10, min(600, int(data.get("delay", 30))))
        save_history = bool(data.get("save_history", True))
        config = GoalConfig(
            goal=goal,
            duration_minutes=duration,
            reminder_delay_seconds=delay,
        )
        with self.lock:
            self._close_judge()
            self.engine = SessionEngine(config)
            self.judge = AsyncModelJudge(DeepSeekClassifier(api_key=api_key))
            self.session_id = datetime.now().strftime("%Y%m%d-%H%M%S")
            self.save_history = save_history
            self.current_snapshot = WindowSnapshot("正在观察", "")
            self.current_analysis = AnalysisResult(FocusState.NEUTRAL, 0.5, "等待第一个窗口判断")
            self.last_update = None
            self.last_history_key = ""
            self.last_history_at = 0.0
            self.reminder_id = 0
            self.completed = False
            self.store.save_settings(
                {
                    **self.store.load_settings(),
                    "goal": goal,
                    "duration": duration,
                    "delay": delay,
                    "save_history": save_history,
                }
            )
        return self.state()

    def stop_session(self) -> dict[str, Any]:
        with self.lock:
            self._finish_session(completed=False)
        return self.state()

    def state(self) -> dict[str, Any]:
        with self.lock:
            engine = self.engine
            update = self.last_update
            active = engine is not None
            elapsed = engine.elapsed_seconds() if engine else (update.elapsed_seconds if update else 0.0)
            return {
                "active": active,
                "completed": self.completed,
                "goal": engine.config.goal if engine else "",
                "target_seconds": engine.config.duration_minutes * 60 if engine else 0,
                "attention_score": update.attention_score if update else 50,
                "focus_streak_seconds": update.focus_streak_seconds if update else 0.0,
                "focused_seconds": update.focused_seconds if update else 0.0,
                "distracting_seconds": update.distracting_seconds if update else 0.0,
                "elapsed_seconds": elapsed,
                "application": self.current_snapshot.app,
                "title": self.current_snapshot.title,
                "state": self.current_analysis.state.value,
                "reason": self.current_analysis.reason,
                "reminder_id": self.reminder_id,
                "vision_enabled": self.vision.enabled,
                "vision_status": self.vision.status,
            }

    def shutdown(self) -> None:
        self._stop_event.set()
        with self.lock:
            self._close_judge()

    def _monitor(self) -> None:
        while not self._stop_event.wait(1.0):
            try:
                self._tick()
            except Exception as exc:
                with self.lock:
                    self.current_analysis = AnalysisResult(FocusState.NEUTRAL, 0.5, f"监控暂不可用：{exc}")

    def _tick(self) -> None:
        with self.lock:
            engine = self.engine
            judge = self.judge
        if not engine or not judge:
            return
        snapshot = self.collector.capture()
        baseline = baseline_analysis(engine.config, snapshot)
        with self.lock:
            vision_reason = self.vision.distraction_reason()
        if baseline.state == FocusState.AWAY:
            analysis = baseline
        elif vision_reason:
            analysis = AnalysisResult(FocusState.DISTRACTING, 0.1, vision_reason)
        elif is_assistant_window(snapshot):
            analysis = AnalysisResult(FocusState.FOCUSED, 1.0, "正在查看专注助手")
        elif snapshot.app == "未知应用" and not snapshot.title:
            analysis = AnalysisResult(
                FocusState.NEUTRAL,
                0.5,
                "无法读取前台窗口，请从普通 Windows 终端启动程序",
            )
        else:
            judgment, status = judge.lookup_or_submit(engine.config.goal, snapshot)
            if judgment:
                analysis = combine_analysis(baseline, judgment)
            elif status == "error":
                error = judge.error_for(engine.config.goal, snapshot) or "未知错误"
                analysis = AnalysisResult(FocusState.NEUTRAL, 0.5, f"DeepSeek 判断失败：{error}")
            else:
                analysis = AnalysisResult(FocusState.NEUTRAL, 0.5, "DeepSeek 正在判断")
        with self.lock:
            if engine is not self.engine:
                return
            self.current_snapshot = snapshot
            self.current_analysis = analysis
            update = engine.update(snapshot, analysis=analysis)
            self.last_update = update
            if update.should_remind:
                self.reminder_id += 1
            self._persist_if_needed(snapshot.app, analysis)
            if update.elapsed_seconds >= engine.config.duration_minutes * 60:
                self._finish_session(completed=True)

    def _persist_if_needed(self, app: str, analysis: AnalysisResult) -> None:
        if not self.save_history:
            return
        now = time.monotonic()
        key = f"{app}:{analysis.state.value}"
        if key != self.last_history_key or now - self.last_history_at >= 60:
            self.store.append_result(app, analysis, self.session_id)
            self.last_history_key = key
            self.last_history_at = now

    def _finish_session(self, completed: bool) -> None:
        self.completed = completed
        self.engine = None
        self._close_judge()

    def _close_judge(self) -> None:
        if self.judge:
            self.judge.close()
            self.judge = None
