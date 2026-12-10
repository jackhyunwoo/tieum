"""장소 해석과 이동 시간 계산."""

from __future__ import annotations

import pytest

from tieum.places import haversine_km, resolve_place, travel_minutes


def test_resolve_exact(places):
    assert resolve_place(places, "사무실") == "사무실"


def test_resolve_alias(places):
    assert resolve_place(places, "본사") == "사무실"


def test_resolve_prefix(places):
    assert resolve_place(places, "사무실 3층 A회의실") == "사무실"


def test_resolve_unknown(places):
    assert resolve_place(places, "없는 장소") is None
    assert resolve_place(places, None) is None


def test_matrix_transit(places):
    minutes, basis = travel_minutes(places, "을지로 식당", "한빛테크 제2공장(평택)", "transit")
    assert (minutes, basis) == (95, "matrix")


def test_matrix_car(places):
    minutes, basis = travel_minutes(places, "사무실", "한빛테크 본사(성남)", "car")
    assert (minutes, basis) == (38, "matrix")


def test_matrix_is_symmetric(places):
    forward = travel_minutes(places, "을지로 식당", "한빛테크 제2공장(평택)", "transit")
    backward = travel_minutes(places, "한빛테크 제2공장(평택)", "을지로 식당", "transit")
    assert forward == backward


def test_same_building_is_zero(places):
    assert travel_minutes(places, "사무실", "사무실 3층 A회의실", "transit") == (0, "same-place")


def test_missing_location_is_zero(places):
    assert travel_minutes(places, "", "사무실", "transit") == (0, "unknown")


def test_unknown_pair_falls_back_to_estimate(places):
    places = dict(places)
    places["places"] = dict(places["places"])
    places["places"]["새 장소"] = {"lat": 37.5, "lng": 127.0}
    minutes, basis = travel_minutes(places, "사무실", "새 장소", "transit")
    assert basis in {"estimate", "unknown"}
    assert minutes >= 0


def test_haversine_seoul_to_seongnam():
    seoul = (37.5665, 126.978)
    seongnam = (37.42, 127.126)
    km = haversine_km(seoul, seongnam)
    assert 15 < km < 25
