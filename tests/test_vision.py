from __future__ import annotations

import unittest

from focus_assistant.vision import VisionMonitor


class VisionMonitorTests(unittest.TestCase):
    def test_returns_fresh_deviation_for_engine_debounce(self) -> None:
        monitor = VisionMonitor()
        monitor.set_enabled(True)
        monitor.update("looking_away", now=10)
        self.assertEqual(
            monitor.distraction_reason(now=10, stale_after_seconds=10),
            "视线偏离屏幕",
        )

    def test_stale_or_recovered_signal_is_ignored(self) -> None:
        monitor = VisionMonitor(enabled=True, status="waiting")
        monitor.update("no_face", now=10)
        self.assertIsNone(monitor.distraction_reason(now=20))
        monitor.update("attentive", now=21)
        self.assertIsNone(monitor.distraction_reason(now=21))

    def test_disabled_monitor_ignores_updates(self) -> None:
        monitor = VisionMonitor()
        monitor.update("looking_away", now=10)
        self.assertEqual(monitor.status, "disabled")

    def test_rejects_unknown_status(self) -> None:
        monitor = VisionMonitor(enabled=True, status="waiting")
        with self.assertRaises(ValueError):
            monitor.update("distracted", now=10)


if __name__ == "__main__":
    unittest.main()
