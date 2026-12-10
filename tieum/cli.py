"""명령행: 시나리오 재생, 단일 사건 실행, 실행 기록 생성."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

from .data import REPO_ROOT, apply_overrides, load_calendar, load_event, load_places, load_profile
from .graph import run_event
from .replay import replay_model
from .runtime import RunContext

SCENARIOS_PATH = REPO_ROOT / "data" / "scenarios.json"


def load_scenarios(path: str | Path | None = None) -> list[dict]:
    data = json.loads(Path(path or SCENARIOS_PATH).read_text(encoding="utf-8"))
    return data["scenarios"]


def _state_path(workspace: Path) -> Path:
    return workspace / "state.json"


def load_state(workspace: Path) -> dict:
    path = _state_path(workspace)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"processed": {}, "decisions": [], "commitments": {}}


def save_state(workspace: Path, state: dict) -> None:
    workspace.mkdir(parents=True, exist_ok=True)
    _state_path(workspace).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def make_context(workspace: Path, event_path: str, profile_path: str) -> RunContext:
    event = load_event(REPO_ROOT / event_path)
    profile = load_profile(REPO_ROOT / profile_path)
    commitments = apply_overrides(load_calendar(REPO_ROOT / "data" / "calendar.ics"), load_state(workspace)["commitments"])
    places = load_places(REPO_ROOT / "data" / "places.json")
    return RunContext(
        root=REPO_ROOT,
        workspace=workspace,
        event=event,
        profile=profile,
        commitments=commitments,
        places=places,
        state=load_state(workspace),
        profile_label=f"{profile.name} ({Path(profile_path).stem})",
    )


def run_scenario(scenario: dict, workspace: Path, live_model: str | None = None) -> dict:
    ctx = make_context(workspace, scenario["event"], scenario.get("profile", "data/profile.json"))
    policy = scenario.get("approver", "approve")

    def approver(request: dict) -> str:
        return "reject" if policy == "reject" else "approve"

    if live_model:
        model = live_model
    else:
        model = replay_model(REPO_ROOT / scenario["cassette"])
    result = run_event(ctx, model, approver=approver)
    save_state(workspace, ctx.state)
    result["scenario"] = scenario["key"]
    result["title"] = scenario["title"]
    result["expect"] = scenario.get("expect", {})
    record = {
        "scenario": scenario["key"],
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        **{k: result[k] for k in ("run_id", "closed", "decision", "facts", "artifacts")},
    }
    with (workspace / "last_runs.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return result


def cmd_demo(args: argparse.Namespace) -> int:
    base = Path(args.workspace).resolve()
    if not args.keep and base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True, exist_ok=True)
    rows = []
    failures = 0
    for scenario in load_scenarios():
        workspace = base / scenario.get("workspace", "main")
        workspace.mkdir(parents=True, exist_ok=True)
        result = run_scenario(scenario, workspace, live_model=args.live)
        decision = result["decision"] or {}
        expect = scenario.get("expect", {})
        ok = decision.get("decision") == expect.get("decision") and decision.get("reason_code") == expect.get("reason_code")
        if not ok:
            failures += 1
        rows.append((scenario["key"], scenario["title"], decision.get("decision"), decision.get("reason_code"), ok))
        print(
            f"{'OK ' if ok else 'FAIL'} {scenario['key']:<32} {decision.get('decision'):<7} "
            f"{decision.get('reason_code'):<20} {scenario['title']}"
        )
    print()
    print(f"시나리오 {len(rows)}건 · 기대 일치 {len(rows) - failures}건 · 불일치 {failures}건")
    print(f"실행 기록: {base}")
    return 0 if failures == 0 else 1


def cmd_run(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    scenario = {
        "key": Path(args.event).stem,
        "title": Path(args.event).stem,
        "event": args.event,
        "cassette": args.cassette,
        "profile": args.profile,
        "approver": args.approver,
    }
    if not args.live and not args.cassette:
        print("--cassette 또는 --live 모델을 지정하세요.", file=sys.stderr)
        return 2
    result = run_scenario(scenario, workspace, live_model=args.live)
    decision = result["decision"] or {}
    print(json.dumps({"decision": decision, "artifacts": result["artifacts"], "run_dir": result["run_dir"]}, ensure_ascii=False, indent=2))
    return 0 if result["closed"] else 1


def cmd_scenarios(args: argparse.Namespace) -> int:
    for scenario in load_scenarios():
        expect = scenario.get("expect", {})
        print(f"{scenario['key']:<32} {scenario['title']}  → {expect.get('decision')}/{expect.get('reason_code')}")
    return 0


def cmd_records(args: argparse.Namespace) -> int:
    base = Path(args.workspace).resolve()
    order = {name: i for i, name in enumerate(["main", "ab-default", "ab-fast"])}
    workspaces = sorted([p for p in base.iterdir() if p.is_dir()], key=lambda p: (order.get(p.name, 99), p.name))

    rows: list[str] = []
    for workspace in workspaces:
        runs_file = workspace / "last_runs.jsonl"
        if not runs_file.exists():
            continue
        for line in runs_file.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            decision = record.get("decision") or {}
            facts = record.get("facts") or {}
            rows.append(
                "| {scenario} | `{d}` / `{r}` | {t} | {n} | {a} | {m} |".format(
                    scenario=record["scenario"],
                    d=decision.get("decision"),
                    r=decision.get("reason_code"),
                    t=facts.get("travel_minutes") if facts.get("travel_minutes") is not None else "—",
                    n=facts.get("needed_minutes") if facts.get("needed_minutes") is not None else "—",
                    a=facts.get("available_minutes") if facts.get("available_minutes") is not None else "—",
                    m=facts.get("margin_minutes") if facts.get("margin_minutes") is not None else "—",
                )
            )

    out = ["# 틈 · 핵심 실행 기록\n"]
    out.append("`tieum demo` 실행으로 생성된 실행 기록입니다. 각 장면의 `runs/<run_id>/run.md` 전문을 모았습니다.\n")
    if rows:
        out.append("## 요약\n")
        out.append("| 장면 | 판단 | 이동 | 필요 | 남음 | 여백(분) |")
        out.append("| --- | --- | --- | --- | --- | --- |")
        out.extend(rows)
        out.append("")

    count = 0
    for workspace in workspaces:
        for run_md in sorted(workspace.glob("runs/*/run.md")):
            count += 1
            text = run_md.read_text(encoding="utf-8").strip()
            out.append(f"\n---\n\n<!-- {run_md.relative_to(base)} -->\n")
            out.append(text.replace("# 실행 기록 ·", "## 실행 기록 ·", 1).replace("\n## ", "\n### "))

    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"기록 {count}건 → {target}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tieum", description="여백이 사라질 때만 말을 거는 개인 일정 비서")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="모든 시나리오를 재생한다")
    demo.add_argument("--workspace", default="runs/demo", help="실행 기록을 남길 폴더")
    demo.add_argument("--keep", action="store_true", help="기존 실행 폴더를 지우지 않는다")
    demo.add_argument("--live", default=None, help="실제 모델 이름(예: claude-sonnet-4-5). API 키 필요")
    demo.set_defaults(func=cmd_demo)

    run = sub.add_parser("run", help="사건 하나를 처리한다")
    run.add_argument("--event", required=True)
    run.add_argument("--cassette", default=None)
    run.add_argument("--profile", default="data/profile.json")
    run.add_argument("--approver", choices=["approve", "reject"], default="approve")
    run.add_argument("--workspace", default="runs/manual")
    run.add_argument("--live", default=None)
    run.set_defaults(func=cmd_run)

    scenarios = sub.add_parser("scenarios", help="시나리오 목록")
    scenarios.set_defaults(func=cmd_scenarios)

    records = sub.add_parser("records", help="실행 기록을 문서로 모은다")
    records.add_argument("--workspace", default="runs/demo")
    records.add_argument("--out", default="docs/run-records.md")
    records.set_defaults(func=cmd_records)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo" and args.live and not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("OPENAI_API_KEY"):
        print("--live 는 ANTHROPIC_API_KEY 또는 OPENAI_API_KEY 가 필요합니다.", file=sys.stderr)
        return 2
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
