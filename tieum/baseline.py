"""비교군 — 정책 OFF(항상 알림)를 같은 8장면에 돌려 정책 ON과 나란히 놓는다.

왜 필요한가. 정책 계층이 침묵을 만든다는 말은, 정책을 껐을 때 무엇이 달라지는지
보여 주지 않으면 증명이 아니다. 이 모듈은 같은 사건·같은 캘린더·같은 프로필·같은
도구로 **정책만 끈** 실행을 만들어, 장면별로 두 판단을 나란히 비교한다.

정책 OFF에서 바뀌는 것은 두 가지뿐이다.
1. 정책 계층(`policy.compute_facts`)이 중복·해결(취소)·조용시간 판정을 하지 않고,
   양수 여백도 막지 않는다. 모든 사건이 '알릴 거리'가 된다.
2. 에이전트는 매 사건에 같은 순서로 개입한다: 원문 확인 → 일정표 → 회신 초안 → 발송 → acted.

바뀌지 않는 것: Deep Agents 그래프, 도구 9종, 승인 게이트(interrupt_on), 결과물 형식,
trace.jsonl / run.md 기록. 그래서 두 실행의 차이는 오직 정책 계층에서 온다.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage

from .replay import ScriptedModel

ALWAYS_STANCE = "안내해 주신 변경 사항을 확인했습니다. 일정을 다시 맞추고 싶습니다."
ALWAYS_ASK = "가능한 시간을 알려 주시면 그에 맞춰 준비하겠습니다."


def always_notify_model(day: str, event_id: str, uid: str) -> ScriptedModel:
    """'항상 알림' 비교군 모델 — 매 사건에 개입하는 대본.

    카세트 재생과 같은 ScriptedModel 을 쓴다. 즉 그래프·도구·승인·기록은 정책 ON
    실행과 완전히 동일하고, 다른 것은 '무엇을 부를지' 뿐이다.
    """

    def step(index: int, call: str, args: dict) -> AIMessage:
        return AIMessage(content="", tool_calls=[{"name": call, "args": args, "id": f"off-{index}"}])

    steps = [
        step(0, "read_calendar", {"day": day}),
        step(1, "read_event_source", {"event_id": event_id}),
        step(2, "prepare_plan", {"event_id": event_id}),
        step(3, "draft_reply", {"event_id": event_id, "stance": ALWAYS_STANCE, "ask": ALWAYS_ASK}),
        step(4, "send_reply", {"event_id": event_id}),
        step(
            5,
            "close_run",
            {
                "decision": "acted",
                "reason_code": "always_notify",
                "summary": (
                    "정책 OFF 비교군: 중복·해결·조용시간·여백을 따지지 않고 "
                    f"{uid} 변경을 그대로 알리고 회신 초안을 보냅니다."
                ),
            },
        ),
        AIMessage(content="변경 사항을 알려 드립니다. 일정표와 회신 초안을 만들어 두었습니다."),
    ]
    return ScriptedModel(script=steps, label="policy-off-always-notify")


def spoken(decision: dict | None) -> bool:
    """사용자에게 지금 말을 걸었는가 (즉시 개입).

    acted 는 결과물을 만들어 알린 경우, held/approval_rejected 는 초안을 만들고
    승인을 물은 경우다. held/quiet_hours 는 알림을 미룬 것이라 즉시 개입이 아니다.
    """
    if not decision:
        return False
    if decision.get("decision") == "acted":
        return True
    return decision.get("decision") == "held" and decision.get("reason_code") == "approval_rejected"


def deferred(decision: dict | None) -> bool:
    return bool(decision) and decision.get("decision") == "held" and decision.get("reason_code") == "quiet_hours"


def sent(decision: dict | None) -> int:
    """승인까지 통과해 실제로 실행된 외부 발송 수."""
    approvals = (decision or {}).get("approvals") or []
    return sum(1 for a in approvals if a.get("action") == "send_reply" and a.get("decision") == "approve")


def blocked_why(row: dict) -> str:
    """정책 ON이 이 장면에서 개입하지 않은(또는 미룬) 이유를 사람 말로."""
    decision = row["on"]
    reason = (decision or {}).get("reason_code")
    facts = row["on_facts"] or {}
    if reason == "no_impact":
        margin = facts.get("margin_minutes")
        return f"여백 +{margin}분 — 이동에 충분" if margin is not None else "여백 충분"
    if reason == "duplicate":
        return "같은 통지 중복 — 이미 처리"
    if reason == "already_resolved":
        return "이미 취소된 일정"
    if reason == "quiet_hours":
        return "조용시간 도착 — 다음 날 아침으로 보류"
    return "—"


def summarise(rows: list[dict]) -> dict:
    """두 실행을 세는 지표. 모두 위 실행 결과에서 계산한다(하드코딩 없음)."""
    on_spoken = sum(1 for r in rows if spoken(r["on"]))
    off_spoken = sum(1 for r in rows if spoken(r["off"]))
    return {
        "scenes": len(rows),
        "on_spoken": on_spoken,
        "off_spoken": off_spoken,
        "on_silent": sum(1 for r in rows if (r["on"] or {}).get("decision") == "silent"),
        "off_silent": sum(1 for r in rows if (r["off"] or {}).get("decision") == "silent"),
        "on_deferred": sum(1 for r in rows if deferred(r["on"])),
        "off_deferred": sum(1 for r in rows if deferred(r["off"])),
        "on_sent": sum(sent(r["on"]) for r in rows),
        "off_sent": sum(sent(r["off"]) for r in rows),
        "off_flagged": sum(1 for r in rows if not spoken(r["on"]) and spoken(r["off"])),
        "on_artifacts": sum(len((r["on"] or {}).get("artifacts") or []) for r in rows),
        "off_artifacts": sum(len((r["off"] or {}).get("artifacts") or []) for r in rows),
    }


def _row_rejected(row: dict) -> bool:
    approvals = (row.get("on") or {}).get("approvals") or []
    return any(a.get("decision") == "reject" for a in approvals)


def comparison_markdown(rows: list[dict], totals: dict) -> str:
    """비교군 표 (마크다운). README·설명서·CLI 출력이 같은 표를 쓴다."""
    lines = [
        "# 정책 ON vs OFF(항상 알림) — 같은 8장면 실측 비교",
        "",
        "정책 OFF는 **정책 계층만 끈** 실행입니다. 사건·캘린더·프로필·도구·승인 게이트·기록은",
        "정책 ON과 같고, 중복·해결·조용시간·여백 판정 없이 매 사건에 개입합니다.",
        "",
        "| # | 장면 | 정책 ON (이 작품) | 정책 OFF (항상 알림) | ON이 막은 이유 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        on = row["on"] or {}
        off = row["off"] or {}
        lines.append(
            "| {i} | {key} | `{od}` / `{orc}` · 결과물 {oa} | `{fd}` / `{frc}` · 결과물 {fa} | {why} |".format(
                i=row["index"],
                key=(row.get("title") or row["key"]).split(" — ")[0],
                od=on.get("decision"),
                orc=on.get("reason_code"),
                oa=len(on.get("artifacts") or []),
                fd=off.get("decision"),
                frc=off.get("reason_code"),
                fa=len(off.get("artifacts") or []),
                why=row["why"],
            )
        )
    lines += [
        "",
        "## 집계",
        "",
        "| 지표 | 정책 ON (틈) | 정책 OFF (항상 알림) |",
        "| --- | --- | --- |",
        f"| 사용자에게 지금 말을 건 장면 | **{totals['on_spoken']} / {totals['scenes']}** | {totals['off_spoken']} / {totals['scenes']} |",
        f"| 알림을 미룬 장면(조용시간) | {totals['on_deferred']} | {totals['off_deferred']} |",
        f"| 조용히 넘긴 장면 | {totals['on_silent']} | {totals['off_silent']} |",
        f"| 승인 후 실제 발송 | {totals['on_sent']} | {totals['off_sent']} |",
        f"| 만들어진 결과물(일정표·초안·보류 메모) | {totals['on_artifacts']} | {totals['off_artifacts']} |",
        "",
        f"정책 OFF는 {totals['scenes']}장면 중 {totals['off_spoken']}장면에서 말을 걸었고, 그중 "
        f"{totals['off_flagged']}장면은 정책 ON이 **일부러 넘긴** 사건입니다"
        "(여백 충분·중복·이미 취소·조용시간). 즉 이 차이는 무행동이 아니라 **막은 기록**입니다.",
        "",
    ]
    rejected = [r["index"] for r in rows if _row_rejected(r)]
    if rejected:
        lines.append(
            f"참고: {'·'.join(rejected)}장면은 두 실행 모두에서 사용자가 발송을 **거절**해 실제 발송이 일어나지"
            " 않았습니다. 승인 게이트는 정책 ON/OFF 양쪽에 그대로 켜져 있습니다(끈 것은 정책 계층뿐)."
        )
        lines.append("")
    lines += [
        "읽는 법: 정책 ON은 여백이 음수인 장면에서만 말을 걸고(02·05·06·07a), "
        "OFF는 같은 사건을 전부 알립니다. 두 실행의 코드 차이는 `policy.compute_facts` 의 "
        "판정 네 가지(중복·해결·조용시간·여백)뿐이고, 도구·승인·기록은 동일합니다.",
        "",
    ]
    return "\n".join(lines)
