"""틈 (Tieum) — 자료 구조.

한 사람의 고정 일정(Commitment)과 그 일정에 닿는 사건(Event)을 다루는 최소 모델.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Transport = Literal["transit", "car", "walk"]


class HardBlock(BaseModel):
    """지켜야 하는 고정 시간대 (예: 금요일 저녁 가족 시간)."""

    weekday: str  # MON, TUE, ... SUN
    start: str  # "19:00"
    end: str  # "23:59"
    label: str = ""


class Preferences(BaseModel):
    """사용자가 정한 판단 기준. 이 값이 바뀌면 에이전트의 행동이 달라져야 한다."""

    buffer_minutes: int = 25
    arrive_early_minutes: int = 10
    transport: Transport = "transit"
    quiet_hours: tuple[str, str] = ("21:30", "07:30")
    notify_only_when_margin_drops: bool = True


class Profile(BaseModel):
    name: str
    role: str = ""
    goals: list[str] = Field(default_factory=list)
    preferences: Preferences = Field(default_factory=Preferences)
    hard_blocks: list[HardBlock] = Field(default_factory=list)


class Commitment(BaseModel):
    """캘린더에 이미 잡혀 있는 일정 한 건."""

    uid: str
    title: str
    start: datetime
    end: datetime
    location: str = ""
    status: str = "CONFIRMED"  # CONFIRMED | CANCELLED


class Event(BaseModel):
    """사용자에게 도착한 사건 한 건 (메일 내보내기, 캘린더 초대, 포털 알림 등)."""

    event_id: str
    received_at: datetime
    channel: str = "mail_export"
    subject: str = ""
    body: str = ""
    source_path: str = ""  # 리포지토리 기준 원문 경로
    linked_uid: str | None = None
    claimed: dict[str, Any] = Field(default_factory=dict)
    kind: str = "notice"


class Conflict(BaseModel):
    with_uid: str
    with_title: str
    available_minutes: int
    needed_minutes: int
    short_by_minutes: int


class Facts(BaseModel):
    """정책 계층이 원문·캘린더·이력에서 계산한 사실. LLM은 이 위에서 판단한다."""

    event_id: str
    uid: str | None = None
    change_kind: str = "none"  # location | time | cancel | none
    material_change: bool = False
    duplicate: bool = False
    resolved: bool = False
    quiet: bool = False
    margin_minutes: int | None = None
    needed_minutes: int | None = None
    available_minutes: int | None = None
    travel_minutes: int | None = None
    transport: str | None = None
    conflicts: list[Conflict] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class Approval(BaseModel):
    action: str
    decision: Literal["approve", "reject", "pending"]
    by: str = "user"
    note: str = ""


class Decision(BaseModel):
    decision: Literal["acted", "silent", "held"]
    reason_code: str
    summary: str = ""
    artifacts: list[str] = Field(default_factory=list)
    approvals: list[Approval] = Field(default_factory=list)
