"""실행 문맥과 기록(trace).

한 번의 실행은 `workspace/runs/<run_id>/` 아래에 결과물과 기록을 남긴다.

- trace.jsonl : 입력 → 참조 근거 → 도구 호출 → 승인 → 최종 판단 (기계 판독용)
- run.md      : 같은 내용을 사람이 읽는 순서로 정리한 실행 기록
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler

from . import policy
from .models import Approval, Commitment, Decision, Event, Facts, Profile
from .places import travel_minutes

STATUS_LABEL = {"CONFIRMED": "확정", "CANCELLED": "취소"}


def _iso(value: datetime | None) -> str | None:
    return value.isoformat(timespec="minutes") if value else None


class RunContext:
    """도구들이 공유하는 한 번의 실행 상태."""

    def __init__(
        self,
        root: Path,
        workspace: Path,
        event: Event,
        profile: Profile,
        commitments: list[Commitment],
        places: dict,
        state: dict,
        run_id: str | None = None,
        profile_label: str = "default",
        policy_mode: str = "on",
    ) -> None:
        self.root = Path(root)
        self.policy_mode = policy_mode
        self.workspace = Path(workspace)
        self.event = event
        self.profile = profile
        self.commitments = commitments
        self.places = places
        self.state = state
        self.run_id = run_id or f"{event.event_id}-{uuid.uuid4().hex[:6]}"
        self.profile_label = profile_label
        self.run_dir = self.workspace / "runs" / self.run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.trace_path = self.run_dir / "trace.jsonl"
        self.artifacts: list[str] = []
        self.approvals: list[Approval] = []
        self.executed_external: list[str] = []
        self.decision: Decision | None = None
        self._facts: Facts | None = None
        self._steps = 0
        self.closed = False

    # ------------------------------------------------------------------ facts
    @property
    def facts(self) -> Facts:
        if self._facts is None:
            self._facts = policy.compute_facts(
                self.event, self.commitments, self.profile, self.places, self.state,
                policy_mode=self.policy_mode,
            )
        return self._facts

    @property
    def target(self) -> Commitment | None:
        return next((c for c in self.commitments if c.uid == self.event.linked_uid), None)

    def previous(self) -> Commitment | None:
        target = self.target
        if target is None:
            return None
        start = target.start
        if self.event.claimed.get("start"):
            try:
                start = datetime.fromisoformat(self.event.claimed["start"])
            except ValueError:
                pass
        return policy._previous(self.commitments, target.model_copy(update={"start": start}))

    # ------------------------------------------------------------------ trace
    def log(self, kind: str, **payload) -> None:
        record = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "run_id": self.run_id, "type": kind}
        record.update(payload)
        with self.trace_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def start(self, profile_label: str | None = None) -> None:
        self.log(
            "run_start",
            event_id=self.event.event_id,
            event_key=policy.event_key(self.event),
            channel=self.event.channel,
            received_at=_iso(self.event.received_at),
            subject=self.event.subject,
            source=self.event.source_path,
            profile=profile_label or self.profile_label,
            policy_mode=self.policy_mode,
            profile_digest={
                "buffer_minutes": self.profile.preferences.buffer_minutes,
                "arrive_early_minutes": self.profile.preferences.arrive_early_minutes,
                "transport": self.profile.preferences.transport,
                "quiet_hours": list(self.profile.preferences.quiet_hours),
            },
        )
        self.log("facts", **self.facts.model_dump())

    def step(self, tool: str, args: dict, result: object) -> None:
        self._steps += 1
        text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
        self.log("tool_call", step=self._steps, tool=tool, args=args, result=text[:1200])

    # -------------------------------------------------------------- artifacts
    def add_artifact(self, name: str, text: str) -> Path:
        path = self.run_dir / name
        path.write_text(text, encoding="utf-8")
        rel = str(path.relative_to(self.workspace))
        self.artifacts.append(rel)
        self.log("artifact", path=rel, chars=len(text))
        return path

    # --------------------------------------------------------------- closing
    def close(self, decision: str, reason_code: str, summary: str) -> dict:
        verdict = Decision(
            decision=decision,  # type: ignore[arg-type]
            reason_code=reason_code,
            summary=summary,
            artifacts=list(self.artifacts),
            approvals=list(self.approvals),
        )
        if self.policy_mode == "off":
            # 비교군: 정책 계층을 끈 상태이므로 검증기도 돌리지 않는다(무엇이 달라지는지 보이는 것이 목적).
            self.log("policy_off", decision=decision, reason_code=reason_code, skipped_validation=True)
            errors: list[str] = []
        else:
            errors = policy.validate_decision(self.facts, verdict, self.artifacts, self.executed_external)
        if errors:
            self.log("policy_violation", decision=decision, reason_code=reason_code, errors=errors)
            return {"ok": False, "errors": errors}
        self.decision = verdict
        self.closed = True
        self.log("decision", **verdict.model_dump())
        self._persist()
        self._write_report()
        return {"ok": True, "decision": verdict.model_dump()}

    def _persist(self) -> None:
        assert self.decision is not None
        key = policy.event_key(self.event)
        entry = {
            "event_id": self.event.event_id,
            "decision": self.decision.decision,
            "reason_code": self.decision.reason_code,
            "at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "run_id": self.run_id,
        }
        self.state.setdefault("processed", {})[key] = entry
        self.state.setdefault("decisions", []).append(entry)

        overrides = self.state.setdefault("commitments", {})
        facts = self.facts
        if self.event.linked_uid and facts.change_kind == "cancel" and self.decision.decision == "acted":
            overrides.setdefault(self.event.linked_uid, {})["status"] = "CANCELLED"
        if (
            self.event.linked_uid
            and facts.change_kind == "location"
            and self.decision.decision == "silent"
            and self.decision.reason_code == "no_impact"
        ):
            overrides.setdefault(self.event.linked_uid, {})["location"] = self.event.claimed["location"]

    # ------------------------------------------------------------- rendering
    def _write_report(self) -> None:
        assert self.decision is not None
        facts = self.facts
        lines = [
            f"# 실행 기록 · {self.run_id}",
            "",
            f"- 사건: `{self.event.event_id}` · {self.event.subject}",
            f"- 도착: {_iso(self.event.received_at)} ({self.event.channel})",
            f"- 프로필: {self.profile_label} (이동 여유 {self.profile.preferences.buffer_minutes}분, "
            f"{self.profile.preferences.transport}, 도착 {self.profile.preferences.arrive_early_minutes}분 전)",
            f"- 판단: **{self.decision.decision}** / `{self.decision.reason_code}`",
            f"- 요약: {self.decision.summary}",
            "",
            "## 사실",
            f"- 변화: `{facts.change_kind}` (실질 변화 {facts.material_change}, 중복 {facts.duplicate}, "
            f"해결됨 {facts.resolved}, 조용시간 {facts.quiet})",
            f"- 이동 {facts.travel_minutes}분 · 필요 {facts.needed_minutes}분 · 남은 {facts.available_minutes}분 "
            f"· 여유 {facts.margin_minutes}분",
        ]
        for note in facts.notes:
            lines.append(f"- {note}")
        for conflict in facts.conflicts:
            lines.append(
                f"- 충돌: '{conflict.with_title}' 뒤에 {conflict.available_minutes}분이 있는데 "
                f"{conflict.needed_minutes}분 필요 ({conflict.short_by_minutes}분 부족)"
            )
        lines += ["", "## 도구 호출"]
        for record in self._read_trace():
            if record["type"] == "tool_call":
                args = json.dumps(record["args"], ensure_ascii=False)
                lines.append(f"{record['step']}. `{record['tool']}` {args}")
        agent_tools = [r for r in self._read_trace() if r["type"] == "agent_tool"]
        if agent_tools:
            lines += ["", "## 에이전트 단계 (Deep Agents)"]
            for record in agent_tools:
                lines.append(f"- `{record['tool']}` ← {record['input'][:120]}")
        if self.decision.approvals:
            lines += ["", "## 승인"]
            for approval in self.decision.approvals:
                lines.append(f"- {approval.action}: **{approval.decision}** ({approval.by}) {approval.note}")
        if self.decision.artifacts:
            lines += ["", "## 결과물"]
            for artifact in self.decision.artifacts:
                lines.append(f"- `{artifact}`")
        (self.run_dir / "run.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _read_trace(self) -> list[dict]:
        if not self.trace_path.exists():
            return []
        return [json.loads(line) for line in self.trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def plan_markdown(ctx: RunContext) -> str:
    """변경점이 표시된 하루 일정표."""
    facts = ctx.facts
    target = ctx.target
    day = target.start.date() if target else date.today()
    rows = []
    for c in ctx.commitments:
        if c.start.date() != day:
            continue
        mark = "·"
        location = c.location
        if target and c.uid == target.uid and facts.change_kind == "location":
            mark = "**변경**"
            location = f"~~{c.location}~~ → **{ctx.event.claimed['location']}**"
        if target and c.uid == target.uid and facts.change_kind == "time":
            mark = "**시간 변경**"
        if c.status == "CANCELLED":
            mark = "취소"
        rows.append(f"| {c.start:%H:%M}–{c.end:%H:%M} | {c.title} | {location} | {mark} |")

    prev = ctx.previous()
    prev_end = f"{prev.end:%H:%M}" if prev else "앞 일정 종료 시각"
    lines = [
        f"# {day:%Y-%m-%d} 일정표 (변경점 표시)",
        "",
        "| 시간 | 일정 | 장소 | 표시 |",
        "| --- | --- | --- | --- |",
        *rows,
        "",
    ]
    if facts.conflicts:
        conflict = facts.conflicts[0]
        lines += [
            "## 왜 문제인가",
            f"- 앞 일정 '{conflict.with_title}' 이 {prev_end}에 끝나고, "
            f"다음 일정까지 {conflict.available_minutes}분뿐입니다.",
            f"- 새 장소까지 이동 {facts.travel_minutes}분 + 도착 여유 {ctx.profile.preferences.arrive_early_minutes}분 "
            f"+ 버퍼 {ctx.profile.preferences.buffer_minutes}분 = {conflict.needed_minutes}분이 필요합니다.",
            f"- **{conflict.short_by_minutes}분 부족합니다.**",
            "",
            "## 대안",
            "1. 온라인(화상) 전환 요청 — 이동 0분, 준비물은 그대로.",
            "2. 앞 일정 종료를 20분 앞당기고 택시 이용 — 도착 예상 14:05로 5분 늦음.",
            "3. 상대 측에 30분 순연 요청 — 14:30 시작, 이후 18:30 회고와는 겹치지 않음.",
            "",
            "> 회신 초안은 `reply-*.md` 에 있습니다. 발송은 승인 후에만 이뤄집니다.",
        ]
    elif facts.change_kind == "cancel":
        lines += ["## 정리", "- 취소된 일정입니다. 캘린더 상태만 정리하고 알리지 않습니다.", ""]
    return "\n".join(lines)


def reply_markdown(ctx: RunContext, stance: str, ask: str) -> str:
    """근거가 붙은 회신 초안."""
    facts = ctx.facts
    target = ctx.target
    who = target.title if target else ctx.event.subject
    lines = [
        "받는 사람: " + _sender(ctx),
        f"제목: Re: {ctx.event.subject}",
        "",
        "안녕하세요,",
        "",
        f"{who} 관련해 연락드립니다. 안내해 주신 변경 사항을 확인했습니다.",
    ]
    if facts.conflicts:
        conflict = facts.conflicts[0]
        lines += [
            "",
            f"다만 {target.start:%m월 %d일 %H:%M} 시작 시각 기준으로 앞 일정이 {conflict.available_minutes}분 뒤에 끝나고, "
            f"새 장소까지 이동에 {facts.travel_minutes}분이 걸려 {conflict.short_by_minutes}분이 부족합니다.",
        ]
    if ask:
        lines += ["", ask]
    lines += ["", stance, "", "감사합니다.", ctx.profile.name, ""]
    return "\n".join(lines)


def _sender(ctx: RunContext) -> str:
    body = ctx.event.body
    for line in body.splitlines():
        if "보낸사람" in line and "@" in line:
            return line.split(":", 1)[-1].strip()
    return "발신자 확인 필요"


def hold_markdown(ctx: RunContext, until: str, reason: str) -> str:
    facts = ctx.facts
    return "\n".join(
        [
            f"# 보류 · {ctx.event.event_id}",
            "",
            f"- 사유: `{reason}`",
            f"- 알림 가능 시각: {until}",
            f"- 사건: {ctx.event.subject}",
            f"- 변화: `{facts.change_kind}`",
            f"- 부족 시간: {facts.conflicts[0].short_by_minutes if facts.conflicts else 0}분",
            "",
            "이 시간대에는 사용자에게 알리지 않습니다. 알림 가능 시각에 같은 내용을 다시 띄웁니다.",
            "",
        ]
    )


def travel_note(ctx: RunContext) -> dict:
    prev = ctx.previous()
    location = ctx.event.claimed.get("location") or (ctx.target.location if ctx.target else "")
    minutes, basis = travel_minutes(ctx.places, prev.location if prev else "", location, ctx.profile.preferences.transport)
    return {"from": prev.location if prev else "", "to": location, "minutes": minutes, "basis": basis}


class AgentTrace(BaseCallbackHandler):
    """Deep Agents 그래프 안에서 일어난 모든 도구 호출을 기록한다.

    내장 도구(task, write_file, ls …)까지 남기므로, 위임과 파일 작업이
    실행 기록에 그대로 드러난다. 도메인 도구는 tools.py 가 더 자세히 남긴다.
    """

    def __init__(self, ctx: RunContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.model_calls = 0
        self.builtin_tools: list[str] = []

    def on_chat_model_start(self, serialized, messages, **kwargs):  # noqa: ANN001
        self.model_calls += 1

    def on_tool_start(self, serialized, input_str, **kwargs):  # noqa: ANN001
        name = (serialized or {}).get("name") or (serialized or {}).get("id", "tool")
        self.builtin_tools.append(name)
        self.ctx.log("agent_tool", tool=name, input=str(input_str)[:400])

    def finish(self) -> None:
        self.ctx.log("agent_summary", model_calls=self.model_calls, tools=self.builtin_tools)
