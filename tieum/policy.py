"""정책 계층 — '무엇이 사실인가'와 '무엇이 허용되는가'를 계산한다.

에이전트(LLM)는 이 사실 위에서 판단을 고르고, 마지막에 close_run 이 아래 규칙으로
검증한다. 모델이 성급하게 행동하거나 조용히 넘어가려 할 때 여기서 막는다.

규칙
1. 외부에 나가는 행동(회신 발송)은 승인 없이 실행할 수 없다.
2. 중복·이미 해결된 사건에는 행동하지 않는다.
3. 실질 변화가 없으면 행동하지 않는다.
4. 조용시간에는 알리지 않고 보류한다(긴급하지 않을 때).

`policy_mode="off"` 는 비교군(`tieum baseline`) 전용이다. 위 규칙 2~4를 끄고
양수 여백도 막지 않아, 같은 사건을 '항상 알릴 거리'로 본다(중복·해결·조용시간·여백
판정 없음). 승인 게이트와 도구·기록은 그대로 둔다.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from .models import Commitment, Conflict, Decision, Event, Facts, Profile
from .places import resolve_place, travel_minutes

SILENT_REASONS = {"no_material_change", "duplicate", "already_resolved", "no_impact"}
HELD_REASONS = {"quiet_hours", "approval_rejected", "awaiting_approval"}


def event_key(event: Event) -> str:
    """같은 통지가 다시 오면 같은 키가 된다 (event_id 는 매번 달라도)."""
    payload = {
        "uid": event.linked_uid,
        "subject": " ".join(event.subject.split()),
        "claimed": {k: event.claimed[k] for k in sorted(event.claimed)},
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()[:16]


def _minutes_between(a: datetime, b: datetime) -> int:
    return int((b - a).total_seconds() // 60)


def _in_quiet_hours(moment: datetime, window: tuple[str, str]) -> bool:
    start_s, end_s = window
    start = moment.replace(hour=int(start_s[:2]), minute=int(start_s[3:]), second=0, microsecond=0)
    end = moment.replace(hour=int(end_s[:2]), minute=int(end_s[3:]), second=0, microsecond=0)
    if start <= end:
        return start <= moment < end
    return moment >= start or moment < end


def _previous(commitments: list[Commitment], target: Commitment) -> Commitment | None:
    earlier = [
        c
        for c in commitments
        if c.uid != target.uid
        and c.end <= target.start
        and c.status != "CANCELLED"
        and c.start.date() == target.start.date()
    ]
    return max(earlier, key=lambda c: c.end) if earlier else None


def compute_facts(
    event: Event,
    commitments: list[Commitment],
    profile: Profile,
    places: dict,
    state: dict,
    now: datetime | None = None,
    policy_mode: str = "on",
) -> Facts:
    """원문 주장(claimed)을 캘린더·이력과 대조해 사실을 만든다.

    policy_mode="off" 는 비교군용이다. 중복·해결·조용시간 판정을 끄고, 실질 변화가
    없어도 멈추지 않는다. 계산된 값(이동·여백)은 그대로 남겨 표에 함께 보여 준다.
    """
    now = now or event.received_at
    strict = policy_mode != "off"
    facts = Facts(event_id=event.event_id, uid=event.linked_uid)
    key = event_key(event)
    facts.duplicate = key in state.get("processed", {}) if strict else False
    facts.quiet = _in_quiet_hours(event.received_at, profile.preferences.quiet_hours) if strict else False
    if not strict:
        facts.notes.append("정책 OFF 비교군: 중복·해결·조용시간·여백 판정 없이 모든 사건을 알림 대상으로 봅니다.")

    target = next((c for c in commitments if c.uid == event.linked_uid), None)
    if target is None:
        facts.notes.append("연결된 일정을 캘린더에서 찾지 못했습니다.")
        return facts
    if target.status == "CANCELLED":
        if strict:
            facts.resolved = True
            facts.notes.append(f"'{target.title}' 은(는) 이미 취소된 일정입니다.")
        else:
            facts.notes.append(f"'{target.title}' 은(는) 취소된 일정이지만 비교군은 알림 대상으로 봅니다.")

    claimed = event.claimed
    if claimed.get("status") == "cancelled":
        facts.change_kind = "cancel"
        facts.material_change = not facts.resolved
        return facts

    new_location = claimed.get("location")
    new_start = claimed.get("start")
    changed_location = bool(new_location) and new_location != target.location
    changed_time = bool(new_start) and new_start != target.start.isoformat(timespec="minutes")
    if changed_location:
        facts.change_kind = "location"
    elif changed_time:
        facts.change_kind = "time"
    else:
        facts.change_kind = "none"

    if facts.change_kind == "none":
        facts.notes.append("원문의 주장이 현재 캘린더와 같습니다.")
        if strict:
            return facts
    if facts.duplicate:
        facts.notes.append("같은 통지를 이미 처리했습니다.")
        return facts

    facts.material_change = True
    if facts.change_kind == "cancel":
        return facts

    effective_start = target.start
    if changed_time:
        try:
            effective_start = datetime.fromisoformat(new_start)
        except ValueError:
            facts.notes.append("바뀐 시각을 해석하지 못했습니다.")
            effective_start = target.start

    location = new_location or target.location
    prev = _previous(commitments, target.model_copy(update={"start": effective_start}))
    if prev is None:
        facts.notes.append("앞선 일정이 없어 이동 여유를 계산하지 않았습니다.")
        return facts

    minutes, basis = travel_minutes(places, prev.location, location, profile.preferences.transport)
    prefs = profile.preferences
    needed = minutes + prefs.arrive_early_minutes + prefs.buffer_minutes
    available = _minutes_between(prev.end, effective_start)
    facts.travel_minutes = minutes
    facts.transport = prefs.transport
    facts.needed_minutes = needed
    facts.available_minutes = available
    facts.margin_minutes = available - needed
    facts.notes.append(f"이동 {minutes}분({basis}) + 여유 {needed - minutes}분 = 필요 {needed}분, 남은 {available}분.")

    if facts.margin_minutes < 0:
        facts.conflicts.append(
            Conflict(
                with_uid=prev.uid,
                with_title=prev.title,
                available_minutes=available,
                needed_minutes=needed,
                short_by_minutes=-facts.margin_minutes,
            )
        )
    return facts


def validate_decision(
    facts: Facts,
    decision: Decision,
    artifacts: list[str],
    executed_external: list[str],
) -> list[str]:
    """close_run 시점의 검증. 비어 있으면 통과, 아니면 위반 사유 목록."""
    errors: list[str] = []

    if decision.decision == "acted":
        if not facts.material_change:
            errors.append("실질 변화가 없는데 행동(acted)으로 마감했습니다.")
        if not artifacts:
            errors.append("바로 쓸 수 있는 결과물이 없는데 행동(acted)으로 마감했습니다.")
        for action in executed_external:
            approved = any(a.action == action and a.decision == "approve" for a in decision.approvals)
            if not approved:
                errors.append(f"외부 행동 '{action}' 이(가) 승인 없이 실행되었습니다.")
    elif decision.decision == "silent":
        if decision.reason_code not in SILENT_REASONS:
            errors.append(f"침묵 사유 '{decision.reason_code}' 은(는) 허용되지 않습니다.")
        if artifacts or executed_external:
            errors.append("침묵으로 마감했지만 결과물이나 외부 행동이 남아 있습니다.")
        if decision.reason_code == "duplicate" and not facts.duplicate:
            errors.append("중복으로 판단했지만 이력에 같은 통지가 없습니다.")
        if decision.reason_code == "already_resolved" and not facts.resolved:
            errors.append("해결된 건으로 판단했지만 취소·완료 근거가 없습니다.")
        if decision.reason_code == "no_material_change" and facts.material_change:
            errors.append("실질 변화가 있는데 '변화 없음'으로 침묵했습니다.")
        if decision.reason_code == "no_impact" and (not facts.material_change or facts.conflicts):
            errors.append("'영향 없음'은 실질 변화가 있고 충돌이 없을 때만 쓸 수 있습니다.")
    elif decision.decision == "held":
        if decision.reason_code not in HELD_REASONS:
            errors.append(f"보류 사유 '{decision.reason_code}' 은(는) 허용되지 않습니다.")
        if decision.reason_code == "quiet_hours" and not facts.quiet:
            errors.append("조용시간이 아닌데 조용시간 보류로 마감했습니다.")
        if decision.reason_code == "approval_rejected" and not any(
            a.decision == "reject" for a in decision.approvals
        ):
            errors.append("거절 기록이 없는데 '승인 거절' 보류로 마감했습니다.")

    if facts.quiet and decision.decision == "acted" and not any(a.decision == "approve" for a in decision.approvals):
        errors.append("조용시간에 알림 없이 행동했습니다.")
    return errors


def next_allowed_time(moment: datetime, window: tuple[str, str]) -> datetime:
    """조용시간이면 끝나는 시각을 돌려준다."""
    start_s, end_s = window
    end = moment.replace(hour=int(end_s[:2]), minute=int(end_s[3:]), second=0, microsecond=0)
    if not _in_quiet_hours(moment, window):
        return moment
    if end <= moment:
        end = end + timedelta(days=1)
    return end
