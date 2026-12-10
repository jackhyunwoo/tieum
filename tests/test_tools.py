"""도구 단위 테스트: 승인 전 발송 금지, 초안 없이 발송 금지, 검증 실패는 그대로 돌려준다."""

from __future__ import annotations

import json

from tieum.data import REPO_ROOT, apply_overrides, load_calendar, load_event, load_places, load_profile
from tieum.runtime import RunContext
from tieum.tools import make_tools


def build(event_id: str, workspace, state=None):
    event = load_event(REPO_ROOT / "data" / "events" / f"{event_id}.json")
    ctx = RunContext(
        root=REPO_ROOT,
        workspace=workspace,
        event=event,
        profile=load_profile(REPO_ROOT / "data" / "profile.json"),
        commitments=apply_overrides(load_calendar(REPO_ROOT / "data" / "calendar.ics"), {}),
        places=load_places(REPO_ROOT / "data" / "places.json"),
        state=state or {"processed": {}, "decisions": [], "commitments": {}},
    )
    return ctx, {tool.name: tool for tool in make_tools(ctx)}


def test_send_reply_without_draft_is_refused(tmp_path):
    _, tools = build("evt-02", tmp_path)
    out = json.loads(tools["send_reply"].invoke({"event_id": "evt-02"}))
    assert out["ok"] is False


def test_draft_then_send_works(tmp_path):
    ctx, tools = build("evt-02", tmp_path)
    tools["draft_reply"].invoke({"event_id": "evt-02", "stance": "본문", "ask": "요청"})
    out = json.loads(tools["send_reply"].invoke({"event_id": "evt-02"}))
    assert out["ok"] is True
    assert ctx.executed_external == ["send_reply"]


def test_close_run_rejects_invalid_silence(tmp_path):
    ctx, tools = build("evt-02", tmp_path)
    out = json.loads(tools["close_run"].invoke({"decision": "silent", "reason_code": "no_impact", "summary": ""}))
    assert out["ok"] is False
    assert ctx.closed is False


def test_close_run_accepts_valid_silence(tmp_path):
    _, tools = build("evt-01", tmp_path)
    out = json.loads(tools["close_run"].invoke({"decision": "silent", "reason_code": "no_impact", "summary": "여유 충분"}))
    assert out["ok"] is True


def test_calendar_tool_reads_only_requested_day(tmp_path):
    _, tools = build("evt-02", tmp_path)
    payload = json.loads(tools["read_calendar"].invoke({"day": "2026-03-12"}))
    assert payload["ok"] is True
    assert len(payload["commitments"]) == 4
    assert all(c["start"].startswith("2026-03-12") for c in payload["commitments"])


def test_calendar_tool_rejects_bad_date(tmp_path):
    _, tools = build("evt-02", tmp_path)
    assert json.loads(tools["read_calendar"].invoke({"day": "3/12"}))["ok"] is False


def test_event_source_tool_returns_raw_text(tmp_path):
    _, tools = build("evt-02", tmp_path)
    text = tools["read_event_source"].invoke({"event_id": "evt-02"})
    assert "제2공장(평택)" in text


def test_profile_tool_exposes_preferences(tmp_path):
    _, tools = build("evt-02", tmp_path)
    payload = json.loads(tools["read_profile"].invoke({}))
    assert payload["profile"]["preferences"]["buffer_minutes"] == 25


def test_history_tool_reports_previous_decision(tmp_path):
    state = {"processed": {"k": {"event_id": "evt-02", "decision": "acted"}}, "decisions": [{"event_id": "evt-02"}], "commitments": {}}
    _, tools = build("evt-03", tmp_path, state)
    payload = json.loads(tools["lookup_history"].invoke({"uid": "mtg-hanbit-0312"}))
    assert payload["processed_events"] == 1


def test_hold_writes_artifact(tmp_path):
    ctx, tools = build("evt-06", tmp_path)
    out = json.loads(tools["hold_until"].invoke({"event_id": "evt-06", "until": "2026-03-13T07:30", "reason": "quiet_hours"}))
    assert out["ok"] is True
    assert (ctx.run_dir / out["path"]).exists()
