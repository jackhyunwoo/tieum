"""명령행 인터페이스."""

from __future__ import annotations

import json
from pathlib import Path

from tieum.cli import main


def test_scenarios_command_lists_every_scenario(capsys):
    assert main(["scenarios"]) == 0
    out = capsys.readouterr().out
    assert "07b_personalization_fast" in out
    assert out.count("\n") >= 8


def test_demo_command_passes_all_expectations(tmp_path, capsys):
    workspace = tmp_path / "demo"
    assert main(["demo", "--workspace", str(workspace)]) == 0
    out = capsys.readouterr().out
    assert "불일치 0건" in out
    assert (workspace / "main" / "state.json").exists()
    assert (workspace / "main" / "last_runs.jsonl").exists()


def test_run_command_needs_cassette_or_live(tmp_path, capsys):
    code = main(["run", "--event", "data/events/evt-02.json", "--workspace", str(tmp_path / "w")])
    assert code == 2


def test_records_command_builds_markdown(tmp_path, capsys):
    workspace = tmp_path / "demo"
    main(["demo", "--workspace", str(workspace)])
    target = tmp_path / "records.md"
    assert main(["records", "--workspace", str(workspace), "--out", str(target)]) == 0
    text = target.read_text(encoding="utf-8")
    assert "핵심 실행 기록" in text
    assert text.count("## 실행 기록") >= 5


def test_last_runs_jsonl_is_machine_readable(tmp_path):
    workspace = tmp_path / "demo"
    main(["demo", "--workspace", str(workspace)])
    lines = (workspace / "main" / "last_runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 6
    for line in lines:
        record = json.loads(line)
        assert record["decision"]["decision"] in {"acted", "silent", "held"}
