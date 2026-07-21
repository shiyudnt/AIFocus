from __future__ import annotations

import unittest

from focus_assistant.ai import AIJudgment, DeepSeekClassifier, JudgmentLabel, combine_analysis
from focus_assistant.engine import AnalysisResult, FocusState


class AIAnalysisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.neutral = AnalysisResult(FocusState.NEUTRAL, 0.5, "等待 AI 判断")

    def test_related_ai_result_becomes_focused(self) -> None:
        result = combine_analysis(
            self.neutral,
            AIJudgment(0.92, 0.96, "标题与任务直接相关", JudgmentLabel.RELATED),
        )
        self.assertEqual(result.state, FocusState.FOCUSED)
        self.assertEqual(result.relevance, 0.92)

    def test_unrelated_ai_result_becomes_distracting(self) -> None:
        result = combine_analysis(
            self.neutral,
            AIJudgment(0.05, 0.98, "娱乐内容与任务无关", JudgmentLabel.UNRELATED),
        )
        self.assertEqual(result.state, FocusState.DISTRACTING)

    def test_uncertain_ai_result_never_guesses_focused(self) -> None:
        result = combine_analysis(
            self.neutral,
            AIJudgment(0.5, 0.4, "标题信息不足", JudgmentLabel.UNCERTAIN),
        )
        self.assertEqual(result.state, FocusState.NEUTRAL)

    def test_label_controls_state_when_numeric_score_conflicts(self) -> None:
        result = combine_analysis(
            self.neutral,
            AIJudgment(0.95, 0.95, "无关", JudgmentLabel.UNRELATED),
        )
        self.assertEqual(result.state, FocusState.DISTRACTING)
        self.assertLessEqual(result.relevance, 0.35)

    def test_model_output_parser_validates_json(self) -> None:
        judgment = DeepSeekClassifier.parse_judgment(
            '{"label":"related","relevance":0.82,"confidence":0.9,"reason":"教程相关"}'
        )
        self.assertEqual(judgment.label, JudgmentLabel.RELATED)
        self.assertEqual(judgment.reason, "教程相关")


if __name__ == "__main__":
    unittest.main()
