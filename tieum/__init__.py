"""틈 (Tieum) — 여백이 사라질 때만 말을 거는 개인 일정 비서."""

from .graph import build_agent, run_event
from .models import Commitment, Decision, Event, Facts, Profile
from .runtime import RunContext

__all__ = ["build_agent", "run_event", "RunContext", "Event", "Profile", "Commitment", "Facts", "Decision"]
__version__ = "0.1.0"
