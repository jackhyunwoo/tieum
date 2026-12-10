"""정책 계층: 사실 계산과 판단 검증."""

from __future__ import annotations

import pytest

from tieum import policy
from tieum.models import Approval, Decision


def facts(event_id, event, calendar, profile, places, state):
    return policy.compute_facts(event(event_id), calendar, profile, places, state)


def test_event_key_is_stable_for_duplicate(event):
    assert policy.event_key(event("evt-02")) == policy.event_key(event("evt-03"))


def test_event_key_differs_for_different_change(event):
    assert policy.event_key(event("evt-02")) != policy.event_key(event("evt-05"))


def test_factory_change_conflict(event, calendar, profile, places, empty_state):
    f = facts("evt-02", event, calendar, profile, places, empty_state)
    assert f.change_kind == "location"
    assert f.material_change is True
    assert f.travel_minutes == 95
    assert f.available_minutes == 20
    assert f.needed_minutes == 130
    assert f.margin_minutes == -110
    assert len(f.conflicts) == 1
    assert f.conflicts[0].short_by_minutes == 110
    assert f.conflicts[0].with_uid == "mtg-client-lunch-0312"


def test_room_change_has_no_conflict(event, calendar, profile, places, empty_state):
    f = facts("evt-01", event, calendar, profile, places, empty_state)
    assert f.change_kind == "location"
    assert f.material_change is True
    assert f.travel_minutes == 0
    assert f.margin_minutes == 65
    assert f.conflicts == []


def test_preference_changes_the_numbers(event, calendar, profile, fast_profile, places, empty_state):
    slow = facts("evt-07", event, calendar, profile, places, empty_state)
    fast = facts("evt-07", event, calendar, fast_profile, places, empty_state)
    assert slow.conflicts and not fast.conflicts
    assert slow.margin_minutes == -27
    assert fast.margin_minutes == 7


def test_duplicate_is_detected_from_history(event, calendar, profile, places):
    state = {"processed": {policy.event_key(event("evt-02")): {"event_id": "evt-02"}}, "decisions": [], "commitments": {}}
    f = policy.compute_facts(event("evt-03"), calendar, profile, places, state)
    assert f.duplicate is True
    assert f.material_change is False


def test_cancelled_commitment_is_resolved(event, calendar, profile, places, empty_state):
    f = facts("evt-04", event, calendar, profile, places, empty_state)
    assert f.resolved is True
    assert f.change_kind == "none"


def test_quiet_hours_at_night(event, calendar, profile, places, empty_state):
    f = facts("evt-06", event, calendar, profile, places, empty_state)
    assert f.quiet is True
    assert f.conflicts[0].short_by_minutes == 27


def test_next_allowed_time_after_quiet(event, calendar, profile):
    f = facts("evt-06", event, calendar, profile, {}, {})
    assert f.quiet
    allowed = policy.next_allowed_time(event("evt-06").received_at, profile.preferences.quiet_hours)
    assert allowed.strftime("%Y-%m-%dT%H:%M") == "2026-03-13T07:30"


def test_unknown_uid_is_handled(event, calendar, profile, places, empty_state):
    from tieum.models import Event
    from datetime import datetime

    orphan = Event(event_id="evt-x", received_at=datetime(2026, 3, 12, 9, 0), linked_uid="없는-uid")
    f = policy.compute_facts(orphan, calendar, profile, places, empty_state)
    assert f.change_kind == "none"
    assert f.notes


# --- 검증기 ---------------------------------------------------------------


def _decision(kind, reason, approvals=None):
    return Decision(decision=kind, reason_code=reason, approvals=approvals or [])


def test_act_requires_artifact(event, calendar, profile, places, empty_state):
    f = facts("evt-02", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("acted", "conflict_fixed_plan"), [], [])
    assert any("결과물" in e for e in errors)


def test_act_requires_approval_for_external_action(event, calendar, profile, places, empty_state):
    f = facts("evt-02", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("acted", "conflict_fixed_plan"), ["plan.md"], ["send_reply"])
    assert any("승인" in e for e in errors)


def test_act_with_approval_passes(event, calendar, profile, places, empty_state):
    f = facts("evt-02", event, calendar, profile, places, empty_state)
    approved = [Approval(action="send_reply", decision="approve")]
    errors = policy.validate_decision(f, _decision("acted", "conflict_fixed_plan", approved), ["plan.md"], ["send_reply"])
    assert errors == []


def test_silence_on_real_conflict_is_rejected(event, calendar, profile, places, empty_state):
    f = facts("evt-02", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("silent", "no_impact"), [], [])
    assert errors


def test_silence_on_duplicate_needs_history(event, calendar, profile, places, empty_state):
    f = facts("evt-02", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("silent", "duplicate"), [], [])
    assert any("중복" in e for e in errors)


def test_silence_reason_must_be_known(event, calendar, profile, places, empty_state):
    f = facts("evt-01", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("silent", "그냥"), [], [])
    assert errors


def test_silence_with_artifact_is_rejected(event, calendar, profile, places, empty_state):
    f = facts("evt-01", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("silent", "no_impact"), ["plan.md"], [])
    assert any("결과물" in e for e in errors)


def test_hold_quiet_hours_requires_quiet(event, calendar, profile, places, empty_state):
    f = facts("evt-01", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("held", "quiet_hours"), [], [])
    assert any("조용시간" in e for e in errors)


def test_hold_rejected_requires_reject_record(event, calendar, profile, places, empty_state):
    f = facts("evt-05", event, calendar, profile, places, empty_state)
    errors = policy.validate_decision(f, _decision("held", "approval_rejected"), [], [])
    assert errors
    rejected = [Approval(action="send_reply", decision="reject")]
    assert policy.validate_decision(f, _decision("held", "approval_rejected", rejected), ["reply.md"], []) == []
