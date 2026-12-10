"""비교군(정책 OFF · 항상 알림) — 판정이 실제로 꺼지는지, 표가 실행 결과에서 나오는지."""

from __future__ import annotations

import json

from tieum import policy
from tieum.cli import main


def _processed_after_evt02(event) -> dict:
    """evt-02 를 처리한 뒤의 이력(03장면이 중복이 되려면 필요)."""
    return {
        "processed": {policy.event_key(event("evt-02")): {"event_id": "evt-02", "decision": "acted"}},
        "decisions": [],
        "commitments": {},
    }


def test_policy_off_ignores_duplicate_history(event, calendar, profile, places):
    state = _processed_after_evt02(event)
    strict = policy.compute_facts(event("evt-03"), calendar, profile, places, state)
    loose = policy.compute_facts(event("evt-03"), calendar, profile, places, state, policy_mode="off")
    assert strict.duplicate is True and strict.material_change is False
    assert loose.duplicate is False and loose.material_change is True


def test_policy_off_ignores_quiet_hours_and_resolved(event, calendar, profile, places, empty_state):
    quiet = policy.compute_facts(event("evt-06"), calendar, profile, places, empty_state)
    quiet_off = policy.compute_facts(event("evt-06"), calendar, profile, places, empty_state, policy_mode="off")
    assert quiet.quiet is True and quiet_off.quiet is False

    resolved = policy.compute_facts(event("evt-04"), calendar, profile, places, empty_state)
    resolved_off = policy.compute_facts(event("evt-04"), calendar, profile, places, empty_state, policy_mode="off")
    assert resolved.resolved is True and resolved.material_change is False
    assert resolved_off.resolved is False and resolved_off.material_change is True


def test_policy_off_keeps_the_arithmetic(event, calendar, profile, places, empty_state):
    """정책을 꺼도 계산값(이동·여백)은 그대로 남아 표에서 근거로 쓰인다."""
    loose = policy.compute_facts(event("evt-02"), calendar, profile, places, empty_state, policy_mode="off")
    assert loose.travel_minutes == 95
    assert loose.margin_minutes == -110
    assert loose.conflicts[0].short_by_minutes == 110


def test_baseline_counts_are_measured_from_runs(tmp_path, capsys):
    out = tmp_path / "비교.md"
    assert main(["baseline", "--workspace", str(tmp_path / "bl"), "--out", str(out)]) == 0
    capsys.readouterr()

    payload = json.loads((tmp_path / "bl" / "comparison.json").read_text(encoding="utf-8"))
    totals = payload["totals"]
    assert totals["scenes"] == 8
    # 정책 ON: acted 2 · held/approval_rejected 1 → 3장면에서 말을 검
    assert totals["on_spoken"] == 3
    assert totals["on_silent"] == 4
    assert totals["on_deferred"] == 1
    # 정책 OFF: 8장면 모두 개입, 조용히 넘긴 장면 0
    assert totals["off_spoken"] == 8
    assert totals["off_silent"] == 0
    assert totals["off_deferred"] == 0
    # ON이 넘긴 5장면(여백 충분·중복·취소·조용시간)을 OFF는 알림
    assert totals["off_flagged"] == 5
    assert totals["on_sent"] == 2 and totals["off_sent"] == 7

    rows = payload["rows"]
    assert [r["off"]["reason_code"] for r in rows] == ["always_notify"] * 8
    assert rows[0]["why"].startswith("여백 +65분")


def test_baseline_runs_keep_the_approval_gate(tmp_path):
    """정책을 꺼도 승인 게이트는 살아 있다 — 05장면은 거절되어 발송되지 않는다."""
    main(["baseline", "--workspace", str(tmp_path / "bl"), "--out", str(tmp_path / "c.md")])
    payload = json.loads((tmp_path / "bl" / "comparison.json").read_text(encoding="utf-8"))
    scene = next(r for r in payload["rows"] if r["key"].startswith("05"))
    assert scene["off"]["approvals"][0]["decision"] == "reject"


def test_baseline_markdown_lists_every_scene(tmp_path):
    out = tmp_path / "c.md"
    main(["baseline", "--workspace", str(tmp_path / "bl"), "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert "정책 OFF" in text
    assert text.count("`always_notify`") == 8
    assert "3 / 8" in text and "8 / 8" in text
