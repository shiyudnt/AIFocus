from __future__ import annotations

import ctypes
import unittest
from ctypes import wintypes
from unittest.mock import Mock

from focus_assistant.windows import ActiveWindowCollector


class ActiveWindowCollectorTests(unittest.TestCase):
    def test_capture_preserves_64_bit_window_handle(self) -> None:
        collector = ActiveWindowCollector()
        hwnd = 0x123456789
        collector.user32.GetForegroundWindow = Mock(return_value=hwnd)
        collector.user32.GetWindowTextLengthW = Mock(return_value=6)

        def write_title(received_hwnd, buffer, _length):
            self.assertEqual(received_hwnd, hwnd)
            buffer.value = "Editor"
            return 6

        def write_process_id(received_hwnd, process_id):
            self.assertEqual(received_hwnd, hwnd)
            ctypes.cast(process_id, ctypes.POINTER(wintypes.DWORD)).contents.value = 42
            return 1

        collector.user32.GetWindowTextW = Mock(side_effect=write_title)
        collector.user32.GetWindowThreadProcessId = Mock(side_effect=write_process_id)
        collector._process_name = Mock(return_value="code")
        collector._idle_seconds = Mock(return_value=1.0)

        snapshot = collector.capture()

        self.assertEqual(snapshot.app, "code")
        self.assertEqual(snapshot.title, "Editor")
        collector._process_name.assert_called_once_with(42)


if __name__ == "__main__":
    unittest.main()
