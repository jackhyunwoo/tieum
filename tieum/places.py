"""장소 해석과 이동 시간.

표본 자료는 `data/places.json` 의 이동 시간표와 좌표를 쓴다. 실제 서비스에서는
같은 함수 시그니처로 지도 API(네이버/구글)를 붙이면 되고, API 가 없을 때를 위해
좌표 기반 추정을 함께 둔다. 판단이 흔들리지 않도록 결과는 항상 정수 분이다.
"""

from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0
SPEED_KMH = {"walk": 4.5, "transit": 18.0, "car": 28.0}
FIXED_OVERHEAD_MIN = {"walk": 0, "transit": 6, "car": 4}


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def resolve_place(places: dict, label: str | None) -> str | None:
    """'사무실 3층 A회의실' 같은 표기를 기준 장소 '사무실' 로 정리한다."""
    if not label:
        return None
    label = label.strip()
    entries = places.get("places", {})
    if label in entries:
        return label
    for name, meta in entries.items():
        if label in meta.get("aliases", []):
            return name
    # 접두 일치: '사무실 3층 A회의실' -> '사무실'
    for name in sorted(entries, key=len, reverse=True):
        if label.startswith(name):
            return name
    return None


def travel_minutes(places: dict, origin: str | None, destination: str | None, transport: str = "transit") -> tuple[int, str]:
    """(분, 근거) 를 돌려준다. 근거는 'matrix' | 'estimate' | 'same-place' | 'unknown'."""
    if not origin or not destination:
        return 0, "unknown"
    o = resolve_place(places, origin)
    d = resolve_place(places, destination)
    if o and d and o == d:
        return 0, "same-place"

    matrix = places.get("matrix", {})
    for src, dst in ((o or origin, d or destination), (d or destination, o or origin)):
        minutes = matrix.get(src, {}).get(dst, {}).get(transport)
        if minutes is not None:
            return int(minutes), "matrix"

    entries = places.get("places", {})
    if o and d and o in entries and d in entries:
        a = (entries[o]["lat"], entries[o]["lng"])
        b = (entries[d]["lat"], entries[d]["lng"])
        km = haversine_km(a, b) * 1.35  # 도로 굴곡 보정
        minutes = km / SPEED_KMH.get(transport, 18.0) * 60 + FIXED_OVERHEAD_MIN.get(transport, 6)
        return int(round(minutes)), "estimate"
    return 90, "unknown"
