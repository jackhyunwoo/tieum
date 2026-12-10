"""전체 시나리오 실행(Deep Agents 그래프 + 기록 재생)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tieum.cli import load_scenarios, run_scenario


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """모든 시나리오를 한 워크스페이스 흐름으로 실행한다(중복 판정은 실행 순서에 의존)."""
    base = tmp_path_factory.mktemp("demo")
    results = {}
    for scenario in load_scenarios():
        workspace = base / scenario.get("workspace", "main")
        workspace.mkdir(parents=True, exist_ok=True)
        results[scenario["key"]] = run_scenario(scenario, workspace)
    return base, results


def test_all_scenarios_reach_expected_decision(demo):
    _, results = demo
    for scenario in load_scenarios():
        result = results[scenario["key"]]
        expect = scenario.get("expect", {})
        assert result["closed"], scenario["key"]
        assert result["decision"]["decision"] == expect["decision"], scenario["key"]
        assert result["decision"]["reason_code"] == expect["reason_code"], scenario["key"]


def test_acted_run_produces_usable_artifacts(demo):
    base, results = demo
    result = results["02_factory_change_conflict"]
    run_dir = Path(result["run_dir"])
    plan = (run_dir / "plan-2026-03-12.md").read_text(encoding="utf-8")
    reply = (run_dir / "reply-mtg-hanbit-0312.md").read_text(encoding="utf-8")
    assert "110분 부족" in plan
    assert "제2공장(평택)" in plan
    assert "화상(온라인)으로 전환" in reply
    assert "박세진" in reply.splitlines()[0]


def test_acted_run_is_blocked_until_approval(demo):
    _, results = demo
    decision = results["02_factory_change_conflict"]["decision"]
    assert [a["decision"] for a in decision["approvals"]] == ["approve"]
    assert decision["approvals"][0]["action"] == "send_reply"


def test_rejected_approval_keeps_draft_but_does_not_send(demo):
    _, results = demo
    result = results["05_delay_request_rejected"]
    decision = result["decision"]
    assert decision["decision"] == "held"
    assert decision["reason_code"] == "approval_rejected"
    assert [a["decision"] for a in decision["approvals"]] == ["reject"]
    run_dir = Path(result["run_dir"])
    assert (run_dir / "reply-mtg-hanbit-0312.md").exists()


def test_silent_runs_leave_no_artifacts(demo):
    _, results = demo
    for key in ("03_duplicate_notice", "04_cancelled_reminder"):
        assert results[key]["artifacts"] == []


def test_trace_records_input_evidence_tools_and_decision(demo):
    _, results = demo
    trace_path = Path(results["02_factory_change_conflict"]["run_dir"]) / "trace.jsonl"
    records = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
    kinds = [r["type"] for r in records]
    assert "run_start" in kinds
    assert "facts" in kinds
    assert "evidence" in kinds
    assert "tool_call" in kinds
    assert "approval" in kinds or "approval_request" in kinds
    assert "decision" in kinds
    start = next(r for r in records if r["type"] == "run_start")
    assert start["source"].endswith("evt-02.eml.txt")
    facts = next(r for r in records if r["type"] == "facts")
    assert facts["conflicts"][0]["short_by_minutes"] == 110


def test_trace_shows_delegation_and_file_write(demo):
    _, results = demo
    trace_path = Path(results["02_factory_change_conflict"]["run_dir"]) / "trace.jsonl"
    tools = [json.loads(line)["tool"] for line in trace_path.read_text(encoding="utf-8").splitlines() if '"agent_tool"' in line]
    assert "task" in tools
    assert "write_file" in tools


def test_state_and_calendar_override_are_persisted(demo):
    base, _ = demo
    state = json.loads((base / "main" / "state.json").read_text(encoding="utf-8"))
    assert len(state["processed"]) >= 5
    assert state["commitments"]["mtg-partner-0313"]["location"] == "사무실 3층 A회의실"


def test_personalization_changes_action_for_same_event(demo):
    _, results = demo
    default = results["07a_personalization_default"]["decision"]
    fast = results["07b_personalization_fast"]["decision"]
    assert default["decision"] == "acted"
    assert fast["decision"] == "silent"
    assert results["07a_personalization_default"]["facts"]["margin_minutes"] == -27
    assert results["07b_personalization_fast"]["facts"]["margin_minutes"] == 7


def test_quiet_hours_run_is_held_not_acted(demo):
    _, results = demo
    result = results["06_quiet_hours"]
    assert result["decision"]["reason_code"] == "quiet_hours"
    assert [Path(a).name for a in result["artifacts"]] == ["hold-evt-06.md"]
