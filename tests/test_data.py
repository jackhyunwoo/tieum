"""샘플 자료 로딩과 iCal 파싱."""

from __future__ import annotations

from pathlib import Path

import pytest

from tieum.data import REPO_ROOT, apply_overrides, day_of, parse_ics


def test_calendar_has_all_sample_events(calendar):
    assert len(calendar) == 10
    uids = {c.uid for c in calendar}
    assert "mtg-hanbit-0312" in uids
    assert "mtg-kickoff-0317" in uids


def test_calendar_is_sorted(calendar):
    starts = [c.start for c in calendar]
    assert starts == sorted(starts)


def test_cancelled_status_is_parsed(calendar):
    retro = next(c for c in calendar if c.uid == "mtg-retro-0312")
    assert retro.status == "CANCELLED"
    assert retro.title == "팀 회고"


def test_tzid_dates_and_locations(calendar):
    hanbit = next(c for c in calendar if c.uid == "mtg-hanbit-0312")
    assert hanbit.start.hour == 14 and hanbit.start.minute == 0
    assert hanbit.end.hour == 15
    assert hanbit.location == "한빛테크 본사(성남)"


def test_folded_lines_are_unfolded():
    text = (
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:x\nSUMMARY:아주 긴 제목이 계속 이어져서\n"
        "  접히는 경우\nDTSTART;TZID=Asia/Seoul:20260101T090000\n"
        "DTEND;TZID=Asia/Seoul:20260101T100000\nEND:VEVENT\nEND:VCALENDAR\n"
    )
    parsed = parse_ics(text)
    assert parsed[0].title == "아주 긴 제목이 계속 이어져서 접히는 경우"


def test_missing_required_fields_are_skipped():
    text = "BEGIN:VEVENT\nUID:x\nSUMMARY:no dates\nEND:VEVENT\n"
    assert parse_ics(text) == []


def test_apply_overrides_changes_location_only(calendar):
    patched = apply_overrides(calendar, {"mtg-hanbit-0312": {"location": "사무실"}})
    hanbit = next(c for c in patched if c.uid == "mtg-hanbit-0312")
    assert hanbit.location == "사무실"
    assert hanbit.uid == "mtg-hanbit-0312"
    untouched = next(c for c in patched if c.uid == "mtg-kickoff-0317")
    assert untouched.location == "사무실"


def test_apply_overrides_with_empty_state_is_identity(calendar):
    assert apply_overrides(calendar, {}) == calendar


def test_day_of_filters(calendar):
    from datetime import date

    assert len(day_of(calendar, date(2026, 3, 12))) == 4
    assert len(day_of(calendar, date(2026, 3, 13))) == 4
    assert len(day_of(calendar, date(2026, 3, 17))) == 2


def test_sample_data_has_no_personal_identifiers(repo: Path):
    """표본 자료에는 실명·사내 정보·키가 없어야 한다."""
    forbidden = ["010-", "@gmail.com", "@naver.com", "sk-", "AKIA", "api_key", "-----BEGIN"]
    for path in (repo / "data").rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                assert token not in text, f"{path} 에 '{token}' 이(가) 있습니다"
