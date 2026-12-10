"""기록 재생(replay) — 모델 호출 없이 같은 장면을 그대로 다시 돌린다.

심사·검증에서 '핵심 장면 재현'이 필요할 때 쓴다. 카세트는 사람이 쓴 대본이며,
실제 모델의 출력을 녹음한 것이 아니다. API 키가 있으면 --live 로 같은 흐름을
실제 모델이 수행한다(문서 참고).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field


class ScriptedModel(BaseChatModel):
    """대본을 순서대로 내보내는 모델. Deep Agents 그래프는 그대로 쓴다."""

    script: list[AIMessage] = Field(default_factory=list)
    label: str = "replay"
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "tieum-scripted"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedModel":
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        if not self.script:
            raise RuntimeError("대본이 끝났습니다. 카세트 단계를 늘리세요.")
        self.calls += 1
        return ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])


def load_cassette(path: str | Path, prefix: str = "s") -> list[AIMessage]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    steps = data["steps"] if isinstance(data, dict) else data
    messages: list[AIMessage] = []
    for index, step in enumerate(steps):
        call = step.get("call")
        if call:
            messages.append(
                AIMessage(
                    content=step.get("say", ""),
                    tool_calls=[{"name": call, "args": step.get("args", {}), "id": f"{prefix}-{index}"}],
                )
            )
        else:
            messages.append(AIMessage(content=step.get("say", "")))
    return messages


def replay_model(cassette_path: str | Path, prefix: str = "s") -> ScriptedModel:
    data = json.loads(Path(cassette_path).read_text(encoding="utf-8"))
    label = data.get("label", Path(cassette_path).stem) if isinstance(data, dict) else Path(cassette_path).stem
    return ScriptedModel(script=load_cassette(cassette_path, prefix=prefix), label=label)
