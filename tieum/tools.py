"""에이전트가 쓰는 도구.

읽기 도구는 원문·캘린더·이력·프로필을 실제로 확인한다(추측 금지).
쓰기 도구는 결과물을 실행 폴더에 만들고, 외부로 나가는 `send_reply` 는
Deep Agents 의 승인 게이트(interrupt_on)를 통과해야 실행된다.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from langchain_core.tools import tool

from . import policy
from .models import Approval
from .places import travel_minutes as _travel
from .runtime import RunContext, hold_markdown, plan_markdown, reply_markdown


def _j(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str)


def make_tools(ctx: RunContext) -> list:
    """실행 문맥에 묶인 도구 묶음을 만든다."""

    @tool
    def read_event_source(event_id: str) -> str:
        """사건 원문 파일(메일 내보내기)을 그대로 읽는다. 주장을 검증할 때 가장 먼저 쓴다."""
        path = ctx.root / ctx.event.source_path
        if not path.exists():
            ctx.step("read_event_source", {"event_id": event_id}, "not found")
            return _j({"ok": False, "error": f"원문을 찾지 못했습니다: {ctx.event.source_path}"})
        text = path.read_text(encoding="utf-8")
        ctx.step("read_event_source", {"event_id": event_id}, text[:800])
        ctx.log("evidence", source=ctx.event.source_path, quote=text[:600])
        return text

    @tool
    def read_calendar(day: str) -> str:
        """해당 날짜(YYYY-MM-DD)의 확정 일정과 이전 처리로 바뀐 값을 읽는다."""
        try:
            target_day = date.fromisoformat(day)
        except ValueError:
            ctx.step("read_calendar", {"day": day}, "invalid date")
            return _j({"ok": False, "error": "날짜는 YYYY-MM-DD 형식이어야 합니다."})
        rows = [
            {
                "uid": c.uid,
                "title": c.title,
                "start": c.start.isoformat(timespec="minutes"),
                "end": c.end.isoformat(timespec="minutes"),
                "location": c.location,
                "status": c.status,
            }
            for c in ctx.commitments
            if c.start.date() == target_day
        ]
        ctx.step("read_calendar", {"day": day}, rows)
        return _j({"ok": True, "day": day, "commitments": rows})

    @tool
    def read_profile() -> str:
        """사용자의 목표·선호(이동 여유, 도착 여유, 이동 수단, 조용시간)를 읽는다."""
        payload = ctx.profile.model_dump()
        ctx.step("read_profile", {}, payload)
        return _j({"ok": True, "profile": payload})

    @tool
    def lookup_history(uid: str) -> str:
        """이 일정에 대해 이전에 처리한 사건과 판단이 있는지 이력에서 찾는다."""
        processed = ctx.state.get("processed", {})
        related = [
            v for v in processed.values() if v.get("event_id") == ctx.event.event_id or v.get("uid") == uid
        ]
        rows = [
            d for d in ctx.state.get("decisions", []) if d.get("event_id", "").startswith(uid) or True
        ]
        existing = [c for c in ctx.commitments if c.uid == uid]
        payload = {
            "ok": True,
            "uid": uid,
            "commitment": existing[0].model_dump(mode="json") if existing else None,
            "previous_decisions": related,
            "processed_events": len(processed),
            "decisions_total": len(rows),
            "last_decisions": ctx.state.get("decisions", [])[-3:],
        }
        ctx.step("lookup_history", {"uid": uid}, payload)
        return _j(payload)

    @tool
    def travel_minutes(origin: str, destination: str) -> str:
        """두 장소 사이 이동 시간(분)을 구한다. 사용자의 이동 수단 선호를 따른다."""
        minutes, basis = _travel(ctx.places, origin, destination, ctx.profile.preferences.transport)
        payload = {"ok": True, "from": origin, "to": destination, "minutes": minutes, "basis": basis,
                   "transport": ctx.profile.preferences.transport}
        ctx.step("travel_minutes", {"origin": origin, "destination": destination}, payload)
        return _j(payload)

    @tool
    def prepare_plan(event_id: str) -> str:
        """변경점이 표시된 하루 일정표를 만들어 실행 폴더에 저장한다. 바로 쓸 수 있는 결과물이다."""
        if ctx.target is None:
            ctx.step("prepare_plan", {"event_id": event_id}, "no target")
            return _j({"ok": False, "error": "연결된 일정이 없어 일정표를 만들 수 없습니다."})
        name = f"plan-{ctx.target.start:%Y-%m-%d}.md"
        path = ctx.add_artifact(name, plan_markdown(ctx))
        preview = path.read_text(encoding="utf-8")[:400]
        ctx.step("prepare_plan", {"event_id": event_id}, {"path": name})
        return _j({"ok": True, "path": name, "preview": preview})

    @tool
    def draft_reply(event_id: str, stance: str, ask: str) -> str:
        """상대에게 보낼 회신 초안을 만든다. stance 는 이메일 본문 어조, ask 는 요청 문장이다."""
        if ctx.target is None:
            ctx.step("draft_reply", {"event_id": event_id}, "no target")
            return _j({"ok": False, "error": "연결된 일정이 없어 회신을 쓸 수 없습니다."})
        name = f"reply-{ctx.target.uid}.md"
        path = ctx.add_artifact(name, reply_markdown(ctx, stance, ask))
        ctx.step("draft_reply", {"event_id": event_id, "stance": stance, "ask": ask}, {"path": name})
        return _j({"ok": True, "path": name, "chars": len(path.read_text(encoding="utf-8"))})

    @tool
    def send_reply(event_id: str) -> str:
        """회신 초안을 상대에게 실제로 발송한다. 외부에 영향을 주는 행동이라 승인이 필요하다."""
        draft = next((a for a in ctx.artifacts if Path(a).name.startswith("reply-")), None)
        if draft is None:
            ctx.step("send_reply", {"event_id": event_id}, "no draft")
            return _j({"ok": False, "error": "초안 없이 발송할 수 없습니다. draft_reply 를 먼저 부르세요."})
        ctx.executed_external.append("send_reply")
        payload = {"ok": True, "sent": draft, "to": reply_markdown(ctx, "", "").splitlines()[0], "mode": "dry-run"}
        ctx.step("send_reply", {"event_id": event_id}, payload)
        return _j(payload)

    @tool
    def hold_until(event_id: str, until: str, reason: str) -> str:
        """지금은 알리지 않고 until(YYYY-MM-DDTHH:MM) 이후로 미룬다."""
        name = f"hold-{ctx.event.event_id}.md"
        ctx.add_artifact(name, hold_markdown(ctx, until, reason))
        ctx.step("hold_until", {"event_id": event_id, "until": until, "reason": reason}, {"path": name})
        return _j({"ok": True, "path": name, "until": until})

    @tool
    def close_run(decision: str, reason_code: str, summary: str) -> str:
        """판단을 확정한다. decision 은 acted | silent | held 중 하나.

        reason_code: acted 는 자유 서술 코드(예: conflict_fixed_plan),
        silent 는 no_material_change | duplicate | already_resolved | no_impact,
        held 는 quiet_hours | approval_rejected | awaiting_approval.
        """
        result = ctx.close(decision, reason_code, summary)
        ctx.step("close_run", {"decision": decision, "reason_code": reason_code, "summary": summary}, result)
        return _j(result)

    return [
        read_event_source,
        read_calendar,
        read_profile,
        lookup_history,
        travel_minutes,
        prepare_plan,
        draft_reply,
        send_reply,
        hold_until,
        close_run,
    ]


def record_approval(ctx: RunContext, action: str, decision: str, by: str = "user", note: str = "") -> None:
    ctx.approvals.append(Approval(action=action, decision=decision, by=by, note=note))  # type: ignore[arg-type]
    ctx.log("approval_request", action=action, decision=decision, by=by, note=note)


def quiet_deadline(ctx: RunContext) -> str:
    allowed = policy.next_allowed_time(ctx.event.received_at, ctx.profile.preferences.quiet_hours)
    return allowed.strftime("%Y-%m-%dT%H:%M")
