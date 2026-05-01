"""Cross-subsystem event bus.

Events ripple through *every* subsystem on the same tick, exactly as the spec
shows: a flood closes roads, disables substations, AND triples emergency calls.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Any


@dataclass
class Event:
    name: str
    payload: Dict[str, Any] = field(default_factory=dict)
    duration_ticks: int = 60  # how long the effect persists


class EventBus:
    def __init__(self) -> None:
        self._subscribers: Dict[str, List[Callable[[Event], None]]] = {}
        self._expire_subscribers: List[Callable[[Event], None]] = []
        self.history: List[Event] = []
        self.active: List[tuple[Event, int]] = []  # (event, ticks_remaining)

    def subscribe(self, event_name: str, fn: Callable[[Event], None]) -> None:
        self._subscribers.setdefault(event_name, []).append(fn)

    def subscribe_expire(self, fn: Callable[[Event], None]) -> None:
        """Called when an event's duration ends — subsystems use this to recover."""
        self._expire_subscribers.append(fn)

    def emit(self, event: Event) -> None:
        self.history.append(event)
        self.active.append((event, event.duration_ticks))
        for fn in self._subscribers.get(event.name, []):
            fn(event)
        for fn in self._subscribers.get("*", []):
            fn(event)

    def tick(self) -> None:
        """Advance active-event timers; expire events when their duration runs out."""
        new_active = []
        for ev, remaining in self.active:
            remaining -= 1
            if remaining <= 0:
                for fn in self._expire_subscribers:
                    fn(ev)
            else:
                new_active.append((ev, remaining))
        self.active = new_active


# Pre-baked event presets surfaced in the dashboard's Event Panel.
PRESETS = {
    "Major Flood": Event(
        "Major Flood",
        payload={
            "closed_roads": 8,
            "disabled_utilities": 3,
            "emergency_multiplier": 3.0,
        },
        duration_ticks=120,
    ),
    "Power Outage": Event(
        "Power Outage",
        payload={"disabled_utilities": 2, "traffic_slowdown": 1.4},
        duration_ticks=80,
    ),
    "Rush Hour": Event(
        "Rush Hour",
        payload={"traffic_slowdown": 1.8, "passenger_surge": 1.6},
        duration_ticks=60,
    ),
    "Festival": Event(
        "Festival",
        payload={
            "closed_roads": 3,
            "passenger_surge": 1.4,
            "waste_surge": 1.5,
        },
        duration_ticks=90,
    ),
    "Sanitation Strike": Event(
        "Sanitation Strike",
        payload={"waste_truck_loss": 0.5},
        duration_ticks=140,
    ),
}
