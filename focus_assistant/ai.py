from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from enum import Enum
from typing import Protocol
from urllib.parse import urlparse

from .engine import AnalysisResult, FocusState, WindowSnapshot


class JudgmentLabel(str, Enum):
    RELATED = "related"
    UNRELATED = "unrelated"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class AIJudgment:
    relevance: float
    confidence: float
    reason: str
    label: JudgmentLabel | None = None

    def __post_init__(self) -> None:
        if self.label is None:
            if self.relevance >= 0.65:
                label = JudgmentLabel.RELATED
            elif self.relevance <= 0.35:
                label = JudgmentLabel.UNRELATED
            else:
                label = JudgmentLabel.UNCERTAIN
            object.__setattr__(self, "label", label)


def _state_for_score(score: float) -> FocusState:
    if score >= 0.65:
        return FocusState.FOCUSED
    if score <= 0.35:
        return FocusState.DISTRACTING
    return FocusState.NEUTRAL


def combine_analysis(rule: AnalysisResult, model: AIJudgment) -> AnalysisResult:
    """Convert the AI decision into application state without non-AI priors."""
    if rule.state == FocusState.AWAY:
        return rule

    confidence = max(0.0, min(1.0, model.confidence))
    if model.label == JudgmentLabel.UNCERTAIN:
        return AnalysisResult(
            state=FocusState.NEUTRAL,
            relevance=0.5,
            reason=f"AI：证据不足，暂不判断（{model.reason}）",
            matched_terms=rule.matched_terms,
        )

    score = max(0.65, model.relevance) if model.label == JudgmentLabel.RELATED else min(0.35, model.relevance)
    state = FocusState.FOCUSED if model.label == JudgmentLabel.RELATED else FocusState.DISTRACTING
    return AnalysisResult(
        state=state,
        relevance=score,
        reason=f"AI：{model.reason}（置信度 {confidence:.0%}）",
    )


def parse_judgment(content: str) -> AIJudgment:
    try:
        data = json.loads(content)
        relevance = float(data["relevance"])
        confidence = float(data["confidence"])
        reason = str(data["reason"]).strip()
        raw_label = data.get("label")
        label = JudgmentLabel(raw_label) if raw_label is not None else None
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError("模型未返回预期的 JSON 结构") from exc
    if not 0.0 <= relevance <= 1.0 or not 0.0 <= confidence <= 1.0:
        raise RuntimeError("模型相关度或置信度超出 0 到 1")
    return AIJudgment(relevance, confidence, reason[:80] or "未提供理由", label)


class DeepSeekClassifier:
    """DeepSeek's OpenAI-compatible chat API. API keys are read only from env."""

    def __init__(
        self,
        model: str = "deepseek-v4-flash",
        endpoint: str = "https://api.deepseek.com/chat/completions",
        api_key: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        parsed = urlparse(endpoint)
        if parsed.scheme != "https" or parsed.hostname not in {"api.deepseek.com"}:
            raise ValueError("DeepSeek 地址必须是官方 HTTPS API 地址")
        self.model = model.strip() or "deepseek-v4-flash"
        self.endpoint = endpoint
        self.api_key = api_key or os.environ.get("DEEPSEEK_API_KEY", "").strip()
        if not self.api_key:
            raise ValueError("未找到 DEEPSEEK_API_KEY 环境变量")
        self.timeout_seconds = timeout_seconds

    def classify(self, goal: str, snapshot: WindowSnapshot) -> AIJudgment:
        prompt = {
            "task_goal": goal[:1500],
            "application": snapshot.app[:200],
            "window_title": snapshot.title[:1200],
        }
        system = (
            "你是严格、保守的专注分类器。判断窗口标题是否直接服务于用户当前任务。"
            "应用名和网站名只是弱线索，标题证据不足时必须 uncertain。"
            "只有明确相关才能 related；游戏、娱乐、武器配装、改枪和综艺通常 unrelated，除非任务明确要求这些。"
            "只输出 JSON：label 只能是 related、unrelated、uncertain；relevance 和 confidence 为 0 到 1；reason 不超过40字。"
        )
        body = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
            ],
        }
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"DeepSeek API 错误 {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"无法连接 DeepSeek：{exc.reason}") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"DeepSeek 响应无效：{exc}") from exc
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("DeepSeek 未返回有效消息") from exc
        return parse_judgment(content)

    parse_judgment = staticmethod(parse_judgment)

    def discover_models(self) -> tuple[str, ...]:
        """Return model IDs advertised for this API key by DeepSeek."""
        request = urllib.request.Request(
            "https://api.deepseek.com/models",
            headers={"Authorization": f"Bearer {self.api_key}"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"DeepSeek API 错误 {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"无法连接 DeepSeek：{exc.reason}") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"DeepSeek 响应无效：{exc}") from exc
        models = tuple(
            sorted(
                item["id"]
                for item in payload.get("data", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            )
        )
        if not models:
            raise RuntimeError("DeepSeek API 未返回任何可用模型")
        return models

    def check_availability(self) -> None:
        models = self.discover_models()
        if self.model not in models:
            raise RuntimeError("固定模型 deepseek-v4-flash 当前不可用")


class Classifier(Protocol):
    def classify(self, goal: str, snapshot: WindowSnapshot) -> AIJudgment: ...


class AsyncModelJudge:
    """Single-worker, in-memory cache that never blocks the monitor loop."""

    def __init__(self, classifier: Classifier, cache_size: int = 256) -> None:
        self.classifier = classifier
        self.cache_size = cache_size
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="focus-ai")
        self.lock = threading.Lock()
        self.cache: OrderedDict[tuple[str, str, str], AIJudgment] = OrderedDict()
        self.pending: set[tuple[str, str, str]] = set()
        self.errors: dict[tuple[str, str, str], str] = {}
        self.closed = False

    @staticmethod
    def _key(goal: str, snapshot: WindowSnapshot) -> tuple[str, str, str]:
        return (goal, snapshot.app, snapshot.title)

    def lookup_or_submit(
        self, goal: str, snapshot: WindowSnapshot
    ) -> tuple[AIJudgment | None, str]:
        key = self._key(goal, snapshot)
        with self.lock:
            if key in self.cache:
                result = self.cache[key]
                self.cache.move_to_end(key)
                return result, "ready"
            if key in self.pending:
                return None, "pending"
            if key in self.errors:
                return None, "error"
            if self.closed:
                return None, "closed"
            self.pending.add(key)
            self.errors.pop(key, None)

        future = self.executor.submit(self.classifier.classify, goal, snapshot)
        future.add_done_callback(lambda completed: self._completed(key, completed))
        return None, "pending"

    def _completed(self, key: tuple[str, str, str], future: Future[AIJudgment]) -> None:
        with self.lock:
            self.pending.discard(key)
            try:
                self.cache[key] = future.result()
                self.cache.move_to_end(key)
                while len(self.cache) > self.cache_size:
                    self.cache.popitem(last=False)
            except Exception as exc:
                self.errors[key] = str(exc)

    def error_for(self, goal: str, snapshot: WindowSnapshot) -> str | None:
        with self.lock:
            return self.errors.get(self._key(goal, snapshot))

    def close(self) -> None:
        with self.lock:
            self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)
