from __future__ import annotations

import time
from dataclasses import dataclass


VISION_STATUSES = {
    "attentive",
    "looking_away",
    "no_face",
    "initializing",
    "error",
}
DEVIATION_STATUSES = {"looking_away", "no_face"}


@dataclass
class VisionMonitor:
    enabled: bool = False
    status: str = "disabled"
    updated_at: float = 0.0
    deviation_started_at: float | None = None

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        self.status = "waiting" if enabled else "disabled"
        self.updated_at = 0.0
        self.deviation_started_at = None

    def update(self, status: str, now: float | None = None) -> None:
        if not self.enabled:
            return
        if status not in VISION_STATUSES:
            raise ValueError("无效的视觉检测状态")
        now = time.monotonic() if now is None else now
        was_deviating = self.status in DEVIATION_STATUSES
        self.status = status
        self.updated_at = now
        if status in DEVIATION_STATUSES:
            if not was_deviating or self.deviation_started_at is None:
                self.deviation_started_at = now
        else:
            self.deviation_started_at = None

    def distraction_reason(
        self,
        now: float | None = None,
        *,
        stale_after_seconds: float = 3.0,
    ) -> str | None:
        if not self.enabled or self.status not in DEVIATION_STATUSES:
            return None
        now = time.monotonic() if now is None else now
        if now - self.updated_at > stale_after_seconds:
            return None
        return "未检测到人脸" if self.status == "no_face" else "视线偏离屏幕"
