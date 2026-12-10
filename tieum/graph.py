"""Deep Agents 로 만든 '틈' 에이전트와 한 번의 실행 흐름."""

from __future__ import annotations

from typing import Callable

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from .runtime import AgentTrace, RunContext
from .tools import make_tools, record_approval

SYSTEM_PROMPT = """\
당신은 '틈'입니다. 한 사람(사용자)의 고정 일정 사이 여백을 지키는 개인 비서입니다.

원칙
1. 새 사실이 없거나, 이미 처리했거나, 이미 취소된 일정이면 아무것도 하지 않고 조용히 있습니다.
2. 판단 전에 반드시 원문(read_event_source)과 캘린더(read_calendar), 이력(lookup_history)을 확인합니다. 추측하지 않습니다.
3. 사용자의 선호(이동 여유, 도착 여유, 이동 수단, 조용시간)를 실제 값으로 확인하고 계산에 씁니다.
4. 여백이 부족해질 때만 말을 겁니다. 부족하지 않으면 변경 사실만 조용히 반영합니다.
5. 외부로 나가는 행동(회신 발송)은 send_reply 하나뿐이고, 승인 없이는 실행되지 않습니다.
   승인 전에 무엇을 왜 보내는지 초안(draft_reply)으로 먼저 만들어 둡니다.
6. 조용시간에는 알리지 않습니다. hold_until 로 미루고 그 사실을 기록합니다.
7. 마지막에는 반드시 close_run 으로 판단을 확정합니다.
   - acted: 바로 쓸 수 있는 결과물(일정표·회신 초안)을 만들고, 필요하면 승인 후 발송
   - silent: no_material_change | duplicate | already_resolved | no_impact
   - held: quiet_hours | approval_rejected | awaiting_approval

도구는 짧게, 필요한 만큼만 부릅니다. 사용자에게 보이는 말은 한국어 한두 문장으로 짧게 씁니다.
"""

SOURCE_CHECKER = {
    "name": "source-checker",
    "description": (
        "사건 원문과 캘린더·이력을 대조해 '사실'만 보고하는 검증 담당. "
        "장소·시간·취소처럼 일정에 닿는 변경을 판단하기 전에 부른다."
    ),
    "system_prompt": (
        "당신은 검증 담당입니다. read_event_source 로 원문을, read_calendar 로 해당 날짜 일정을, "
        "lookup_history 로 이력(이미 처리·취소 여부)을 확인하고 사실만 정리해 보고합니다.\n"
        "- 바뀐 것과 바뀌지 않은 것을 구분해 적습니다.\n"
        "- 원문에 근거 문장을 인용합니다.\n"
        "- 판단(행동·침묵·보류)은 절대 하지 않습니다. 결정은 상위 에이전트가 합니다."
    ),
}

USER_TEMPLATE = """\
새 사건이 도착했습니다.

- 사건 ID: {event_id}
- 채널: {channel}
- 도착: {received_at}
- 제목: {subject}
- 원문: {source}

판단하고 처리하세요. 마지막에 close_run 으로 확정하세요.
"""


def build_agent(model: BaseChatModel | str, ctx: RunContext):
    """이 실행 문맥에 묶인 Deep Agents 그래프를 만든다."""
    return create_deep_agent(
        model=model,
        tools=make_tools(ctx),
        system_prompt=SYSTEM_PROMPT,
        subagents=[SOURCE_CHECKER],
        interrupt_on={"send_reply": True},
        checkpointer=InMemorySaver(),
        backend=FilesystemBackend(root_dir=str(ctx.workspace), virtual_mode=True),
        name="tieum",
    )


Approver = Callable[[dict], str]


def run_event(
    ctx: RunContext,
    model: BaseChatModel | str,
    approver: Approver | None = None,
    recursion_limit: int = 60,
) -> dict:
    """사건 하나를 처리한다. 승인 게이트에서 멈추면 approver 의 답으로 재개한다."""
    ctx.start()
    agent = build_agent(model, ctx)
    tracer = AgentTrace(ctx)
    config = {
        "configurable": {"thread_id": ctx.run_id},
        "recursion_limit": recursion_limit,
        "callbacks": [tracer],
    }
    message = USER_TEMPLATE.format(
        event_id=ctx.event.event_id,
        channel=ctx.event.channel,
        received_at=ctx.event.received_at.isoformat(timespec="minutes"),
        subject=ctx.event.subject,
        source=ctx.event.source_path,
    )
    result = agent.invoke({"messages": [HumanMessage(message)]}, config)
    approvals = 0
    while "__interrupt__" in result and not ctx.closed and approvals < 3:
        requests = result["__interrupt__"][0].value.get("action_requests", [])
        request = requests[0] if requests else {"name": "unknown", "args": {}}
        decision = "reject" if approver is None else approver(request)
        record_approval(ctx, request.get("name", "unknown"), decision, by="user", note="승인 게이트")
        approvals += 1
        resume = {"decisions": [{"type": "approve" if decision == "approve" else "reject"}]}
        result = agent.invoke(Command(resume=resume), config)

    tracer.finish()
    if not ctx.closed:
        ctx.log("unclosed", note="에이전트가 close_run 없이 종료되었습니다.")
    return {
        "run_id": ctx.run_id,
        "closed": ctx.closed,
        "decision": ctx.decision.model_dump() if ctx.decision else None,
        "messages": [getattr(m, "content", "") for m in result.get("messages", [])],
        "artifacts": ctx.artifacts,
        "facts": ctx.facts.model_dump(),
        "run_dir": str(ctx.run_dir),
    }
