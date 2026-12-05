"""T3.5：Qwen OpenAI 兼容接口客户端。

使用 Python 标准库 urllib，不依赖 openai SDK。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from src.exceptions import LLMError


@dataclass
class TokenUsage:
    """单次客户端生命周期内累计的 Token 用量。"""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    measured: bool = False

    def snapshot(self) -> dict[str, Any]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "measured": self.measured,
        }


@dataclass(frozen=True)
class QwenClient:
    api_key: str
    base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    model: str = "qwen-plus"
    timeout_sec: int = 30
    temperature: float = 0.0
    max_tokens: int = 1024
    # frozen dataclass 内的可变计数对象：字段引用不变，内部状态可累加。
    usage: TokenUsage = field(default_factory=TokenUsage, repr=False)
    

    def chat(self, messages: list[dict[str, str]]) -> str:
        """调用 chat/completions，返回模型文本内容。"""
        if not self.api_key:
            raise LLMError("Qwen API Key 为空，请设置 QWEN_API_KEY 或 DASHSCOPE_API_KEY")

        url = self.base_url.rstrip("/") + "/chat/completions"

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": False,
        }

        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout_sec) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise LLMError(f"Qwen HTTP 错误 {exc.code}：{body[:500]}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"Qwen 网络连接失败：{exc}") from exc

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise LLMError(f"Qwen 返回不是合法 JSON：{raw[:500]}") from exc

        self._accumulate_usage(data.get("usage"))

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Qwen 返回结构异常：{str(data)[:500]}") from exc

        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            return "".join(parts)

        return str(content)

    def _accumulate_usage(self, usage: Any) -> None:
        """兼容 OpenAI 兼容接口的 usage 字段；无 usage 时保持未测量。"""
        if not isinstance(usage, dict):
            return

        prompt = usage.get("prompt_tokens", usage.get("input_tokens"))
        completion = usage.get("completion_tokens", usage.get("output_tokens"))
        if prompt is None and completion is None:
            return

        try:
            p = int(prompt or 0)
            c = int(completion or 0)
        except (TypeError, ValueError):
            return

        self.usage.prompt_tokens += p
        self.usage.completion_tokens += c
        self.usage.total_tokens += p + c
        self.usage.measured = True

    def token_usage(self) -> dict[str, Any]:
        return self.usage.snapshot()

    def chat_json(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        """调用模型并解析 JSON 输出。"""
        text = self.chat(messages)
        cleaned = _extract_json_text(text)

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMError(f"模型输出不是合法 JSON：{text[:500]}") from exc

        if not isinstance(data, dict):
            raise LLMError("模型 JSON 输出必须是对象")

        return data


def _extract_json_text(text: str) -> str:
    """兼容 ```json ... ``` 和普通 JSON 文本。"""
    cleaned = text.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned[cleaned.find("\n") + 1:]
        cleaned = cleaned.rsplit("```", 1)[0].strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        cleaned = cleaned[start:end + 1]

    return cleaned
