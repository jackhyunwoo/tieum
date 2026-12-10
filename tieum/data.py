"""샘플 자료 로딩: 프로필(JSON), 캘린더(iCal), 장소표(JSON), 사건(JSON)."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from .models import Commitment, Event, Profile

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_profile(path: str | Path) -> Profile:
    return Profile.model_validate_json(Path(path).read_text(encoding="utf-8"))


def load_places(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _unfold(text: str) -> list[str]:
    """iCal 은 75바이트에서 줄을 접는다. 이어지는 줄은 공백으로 시작한다."""
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        if raw.startswith((" ", "\t")) and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return lines


def _parse_dt(value: str) -> datetime:
    value = value.strip()
    if value.endswith("Z"):
        return datetime.fromisoformat(value[:-1] + "+00:00")
    # TZID 는 표본 자료에서 Asia/Seoul 고정이다.
    return datetime.strptime(value, "%Y%m%dT%H%M%S")


def parse_ics(text: str) -> list[Commitment]:
    """최소 iCal 파서. VEVENT 의 UID/SUMMARY/DTSTART/DTEND/LOCATION/STATUS 만 읽는다."""
    commitments: list[Commitment] = []
    current: dict[str, str] | None = None
    for line in _unfold(text):
        if line.strip() == "BEGIN:VEVENT":
            current = {}
            continue
        if line.strip() == "END:VEVENT":
            if current is not None and {"UID", "DTSTART", "DTEND", "SUMMARY"} <= current.keys():
                start = _parse_dt(current["DTSTART"])
                end = _parse_dt(current["DTEND"])
                commitments.append(
                    Commitment(
                        uid=current["UID"],
                        title=current["SUMMARY"],
                        start=start,
                        end=end,
                        location=current.get("LOCATION", ""),
                        status=current.get("STATUS", "CONFIRMED").upper(),
                    )
                )
            current = None
            continue
        if current is None or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.split(";")[0].upper()
        if key in {"UID", "SUMMARY", "DTSTART", "DTEND", "LOCATION", "STATUS"}:
            current[key] = value
    return sorted(commitments, key=lambda c: c.start)


def load_calendar(path: str | Path) -> list[Commitment]:
    return parse_ics(Path(path).read_text(encoding="utf-8"))


def load_event(path: str | Path) -> Event:
    return Event.model_validate_json(Path(path).read_text(encoding="utf-8"))


def apply_overrides(commitments: list[Commitment], overrides: dict) -> list[Commitment]:
    """이전에 처리한 사건이 바꿔 둔 값(장소·상태)을 캘린더 사본에 덮어쓴다."""
    if not overrides:
        return commitments
    out = []
    for c in commitments:
        patch = overrides.get(c.uid)
        if patch:
            data = c.model_dump()
            data.update({k: v for k, v in patch.items() if k in {"location", "status", "start", "end", "title"}})
            c = Commitment.model_validate(data)
        out.append(c)
    return out


def day_of(commitments: list[Commitment], day: date) -> list[Commitment]:
    return [c for c in commitments if c.start.date() == day]
