from __future__ import annotations

import os
import json
import unittest
from unittest.mock import patch

from focus_assistant.ai import DeepSeekClassifier, JudgmentLabel


class DeepSeekTests(unittest.TestCase):
    def test_requires_environment_key(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                DeepSeekClassifier()

    def test_accepts_official_model_and_parses_response(self) -> None:
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}):
            classifier = DeepSeekClassifier()
        self.assertEqual(classifier.model, "deepseek-v4-flash")
        parsed = classifier.parse_judgment(
            '{"label":"unrelated","relevance":0.05,"confidence":0.98,"reason":"游戏内容"}'
        )
        self.assertEqual(parsed.label, JudgmentLabel.UNRELATED)

    def test_rejects_non_official_endpoint(self) -> None:
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}):
            with self.assertRaises(ValueError):
                DeepSeekClassifier(endpoint="https://example.com/chat/completions")

    @patch("focus_assistant.ai.urllib.request.urlopen")
    def test_discovers_model_names_from_api(self, urlopen) -> None:
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"data": [{"id": "deepseek-reasoner"}, {"id": "deepseek-v4-flash"}]}
        ).encode("utf-8")
        classifier = DeepSeekClassifier(api_key="test-key")
        self.assertEqual(
            classifier.discover_models(),
            ("deepseek-reasoner", "deepseek-v4-flash"),
        )
        self.assertIsNone(classifier.check_availability())

    @patch("focus_assistant.ai.urllib.request.urlopen")
    def test_unavailable_error_does_not_list_other_models(self, urlopen) -> None:
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"data": [{"id": "some-private-model"}]}
        ).encode("utf-8")
        classifier = DeepSeekClassifier(api_key="test-key")
        with self.assertRaisesRegex(RuntimeError, "固定模型.*当前不可用") as raised:
            classifier.check_availability()
        self.assertNotIn("some-private-model", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
