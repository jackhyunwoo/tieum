"""공통 픽스처."""

from __future__ import annotations

from pathlib import Path

import pytest

from tieum.data import REPO_ROOT, load_calendar, load_event, load_places, load_profile


@pytest.fixture(scope="session")
def repo() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def calendar():
    return load_calendar(REPO_ROOT / "data" / "calendar.ics")


@pytest.fixture(scope="session")
def profile():
    return load_profile(REPO_ROOT / "data" / "profile.json")


@pytest.fixture(scope="session")
def fast_profile():
    return load_profile(REPO_ROOT / "data" / "profile.fast.json")


@pytest.fixture(scope="session")
def places():
    return load_places(REPO_ROOT / "data" / "places.json")


@pytest.fixture()
def empty_state() -> dict:
    return {"processed": {}, "decisions": [], "commitments": {}}


@pytest.fixture()
def event():
    def _load(event_id: str):
        return load_event(REPO_ROOT / "data" / "events" / f"{event_id}.json")

    return _load
