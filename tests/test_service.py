from __future__ import annotations

import unittest

from focus_assistant.engine import WindowSnapshot
from focus_assistant.service import is_assistant_window


class FocusServiceHelpersTests(unittest.TestCase):
    def test_recognizes_assistant_browser_title(self) -> None:
        self.assertTrue(
            is_assistant_window(
                WindowSnapshot("msedge", "AI Focus Assistant - Microsoft Edge")
            )
        )

    def test_does_not_match_unrelated_window(self) -> None:
        self.assertFalse(is_assistant_window(WindowSnapshot("Code", "main.py")))


if __name__ == "__main__":
    unittest.main()
