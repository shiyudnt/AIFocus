from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from focus_assistant.engine import (
    AnalysisResult,
    FocusState,
    GoalConfig,
    SessionEngine,
    WindowSnapshot,
    baseline_analysis,
)
from focus_assistant.storage import LocalStore


def config(**changes) -> GoalConfig:
    values = {
        "goal": "完成当前编程任务",
        "reminder_delay_seconds": 10,
        "reminder_cooldown_seconds": 30,
        "idle_threshold_seconds": 60,
    }
    values.update(changes)
    return GoalConfig(**values)


FOCUSED = AnalysisResult(FocusState.FOCUSED, 0.9, "AI 判断相关")
DISTRACTING = AnalysisResult(FocusState.DISTRACTING, 0.1, "AI 判断无关")
NEUTRAL = AnalysisResult(FocusState.NEUTRAL, 0.5, "AI 不确定")


class BaselineTests(unittest.TestCase):
    def test_normal_window_is_neutral_regardless_of_title(self) -> None:
        result = baseline_analysis(config(), WindowSnapshot("Chrome", "游戏 视频 bilibili python"))
        self.assertEqual(result.state, FocusState.NEUTRAL)

    def test_idle_user_is_away(self) -> None:
        result = baseline_analysis(config(), WindowSnapshot("Code", "main.py", idle_seconds=61))
        self.assertEqual(result.state, FocusState.AWAY)


class SessionEngineTests(unittest.TestCase):
    def test_reminder_requires_sustained_ai_distraction_and_cooldown(self) -> None:
        engine = SessionEngine(config())
        engine.reset_clock(0)
        snapshot = WindowSnapshot("Chrome", "娱乐视频")
        self.assertFalse(engine.update(snapshot, now=5, analysis=DISTRACTING).should_remind)
        self.assertTrue(engine.update(snapshot, now=10, analysis=DISTRACTING).should_remind)
        self.assertFalse(engine.update(snapshot, now=20, analysis=DISTRACTING).should_remind)
        self.assertTrue(engine.update(snapshot, now=40, analysis=DISTRACTING).should_remind)

    def test_focused_state_resets_distraction_streak_and_tracks_totals(self) -> None:
        engine = SessionEngine(config())
        engine.reset_clock(0)
        snapshot = WindowSnapshot("Chrome", "title")
        engine.update(snapshot, now=7, analysis=DISTRACTING)
        update = engine.update(snapshot, now=9, analysis=FOCUSED)
        self.assertEqual(update.distraction_streak_seconds, 0)
        self.assertEqual(update.distracting_seconds, 2)
        self.assertEqual(update.focused_seconds, 2)
        self.assertEqual(update.focus_streak_seconds, 2)

    def test_short_distraction_does_not_count_or_reset_focus_streak(self) -> None:
        engine = SessionEngine(config())
        engine.reset_clock(0)
        snapshot = WindowSnapshot("Chrome", "title")
        engine.update(snapshot, now=10, analysis=FOCUSED)
        update = engine.update(snapshot, now=14, analysis=DISTRACTING)
        self.assertEqual(update.distracting_seconds, 0)
        self.assertEqual(update.focus_streak_seconds, 10)
        update = engine.update(snapshot, now=15, analysis=FOCUSED)
        self.assertEqual(update.focus_streak_seconds, 11)

    def test_only_distraction_beyond_five_seconds_is_counted(self) -> None:
        engine = SessionEngine(config())
        engine.reset_clock(0)
        snapshot = WindowSnapshot("Chrome", "title")
        update = engine.update(snapshot, now=4, analysis=DISTRACTING)
        self.assertEqual(update.distracting_seconds, 0)
        update = engine.update(snapshot, now=7, analysis=DISTRACTING)
        self.assertEqual(update.distracting_seconds, 2)

    def test_uncertain_state_resets_focus_streak_but_keeps_total(self) -> None:
        engine = SessionEngine(config())
        engine.reset_clock(0)
        snapshot = WindowSnapshot("Chrome", "title")
        engine.update(snapshot, now=10, analysis=FOCUSED)
        update = engine.update(snapshot, now=12, analysis=NEUTRAL)
        self.assertEqual(update.focused_seconds, 10)
        self.assertEqual(update.focus_streak_seconds, 0)

    def test_attention_score_uses_only_decided_ai_samples(self) -> None:
        engine = SessionEngine(config())
        engine.reset_clock(0)
        snapshot = WindowSnapshot("Chrome", "title")
        engine.update(snapshot, now=10, analysis=FOCUSED)
        engine.update(snapshot, now=20, analysis=NEUTRAL)
        update = engine.update(snapshot, now=30, analysis=DISTRACTING)
        self.assertEqual(update.attention_score, 63)


class StorageTests(unittest.TestCase):
    def test_history_never_contains_window_title(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            store = LocalStore(Path(temp))
            store.append_result("Code", FOCUSED, "test-session")
            record = json.loads(store.history_path.read_text(encoding="utf-8"))
            self.assertNotIn("title", record)


if __name__ == "__main__":
    unittest.main()
