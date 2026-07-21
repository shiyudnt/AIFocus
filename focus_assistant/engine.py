from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum


class FocusState(str, Enum):
    FOCUSED = "focused"
    NEUTRAL = "neutral"
    DISTRACTING = "distracting"
    AWAY = "away"


@dataclass(frozen=True)
class GoalConfig:
    goal: str
    duration_minutes: int = 25
    reminder_delay_seconds: int = 30
    reminder_cooldown_seconds: int = 180
    idle_threshold_seconds: int = 300
    distraction_count_delay_seconds: int = 5


@dataclass(frozen=True)
class WindowSnapshot:
    app: str
    title: str
    idle_seconds: float = 0.0


@dataclass(frozen=True)
class AnalysisResult:
    state: FocusState
    relevance: float
    reason: str
    matched_terms: tuple[str, ...] = ()


@dataclass(frozen=True)
class SessionUpdate:
    analysis: AnalysisResult
    attention_score: int
    elapsed_seconds: float
    focused_seconds: float
    focus_streak_seconds: float
    distracting_seconds: float
    distraction_streak_seconds: float
    should_remind: bool


def baseline_analysis(config: GoalConfig, snapshot: WindowSnapshot) -> AnalysisResult:
    """Return only non-semantic system state; DeepSeek owns relevance decisions."""
    if snapshot.idle_seconds >= config.idle_threshold_seconds:
        return AnalysisResult(FocusState.AWAY, 0.5, "长时间无操作")
    return AnalysisResult(FocusState.NEUTRAL, 0.5, "等待 AI 判断")


@dataclass
class SessionEngine:
    config: GoalConfig
    started_at: float = field(init=False)
    last_tick_at: float = field(init=False)
    distraction_streak_seconds: float = 0.0
    focused_seconds: float = 0.0
    focus_streak_seconds: float = 0.0
    distracting_seconds: float = 0.0
    last_reminder_at: float | None = None
    samples: deque[tuple[float, float]] = field(default_factory=lambda: deque(maxlen=3600))

    def __post_init__(self) -> None:
        self.started_at = self.last_tick_at = time.monotonic()

    def reset_clock(self, now: float = 0.0) -> None:
        """Set a deterministic clock; useful for simulations and tests."""
        self.started_at = self.last_tick_at = now

    def elapsed_seconds(self, now: float | None = None) -> float:
        now = time.monotonic() if now is None else now
        return max(0.0, now - self.started_at)

    def update(
        self,
        snapshot: WindowSnapshot,
        now: float | None = None,
        analysis: AnalysisResult | None = None,
    ) -> SessionUpdate:
        now = time.monotonic() if now is None else now
        delta = max(0.0, now - self.last_tick_at)
        self.last_tick_at = now
        analysis = analysis or baseline_analysis(self.config, snapshot)

        counted_distraction_delta = 0.0
        distraction_confirmed = False
        if analysis.state == FocusState.DISTRACTING:
            previous_streak = self.distraction_streak_seconds
            self.distraction_streak_seconds += delta
            delay = self.config.distraction_count_delay_seconds
            counted_distraction_delta = max(0.0, self.distraction_streak_seconds - delay) - max(
                0.0, previous_streak - delay
            )
            self.distracting_seconds += counted_distraction_delta
            distraction_confirmed = self.distraction_streak_seconds >= delay
        else:
            self.distraction_streak_seconds = 0.0
        if analysis.state == FocusState.FOCUSED:
            self.focused_seconds += delta
            self.focus_streak_seconds += delta
        elif analysis.state != FocusState.DISTRACTING or distraction_confirmed:
            self.focus_streak_seconds = 0.0

        if analysis.state == FocusState.FOCUSED:
            self.samples.append((delta, analysis.relevance))
        elif counted_distraction_delta:
            self.samples.append((counted_distraction_delta, analysis.relevance))

        should_remind = False
        cooldown_ok = (
            self.last_reminder_at is None
            or now - self.last_reminder_at >= self.config.reminder_cooldown_seconds
        )
        if self.distraction_streak_seconds >= self.config.reminder_delay_seconds and cooldown_ok:
            should_remind = True
            self.last_reminder_at = now

        weighted_time = sum(duration for duration, _ in self.samples)
        if weighted_time:
            score = round(100 * sum(duration * value for duration, value in self.samples) / weighted_time)
        elif self.samples:
            score = round(100 * sum(value for _, value in self.samples) / len(self.samples))
        else:
            score = 50

        return SessionUpdate(
            analysis=analysis,
            attention_score=score,
            elapsed_seconds=self.elapsed_seconds(now),
            focused_seconds=self.focused_seconds,
            focus_streak_seconds=self.focus_streak_seconds,
            distracting_seconds=self.distracting_seconds,
            distraction_streak_seconds=self.distraction_streak_seconds,
            should_remind=should_remind,
        )
