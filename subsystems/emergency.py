"""Emergency Services subsystem.

Algorithms used:
 - Dijkstra: dispatch unit along fastest route
 - Greedy (nearest-unit-first): pick which unit responds to a new incident
"""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import Dict, List, Any

from algorithms.dijkstra import dijkstra, reconstruct_path
from algorithms.greedy import nearest_unit_dispatch
from city.world import World


@dataclass
class Unit:
    unit_id: str
    home: str
    location: str            # current node
    path: List[str] = field(default_factory=list)
    pos_idx: int = 0
    progress: float = 0.0
    speed: float = 0.020
    status: str = "idle"     # idle | en_route | returning


@dataclass
class Incident:
    incident_id: str
    location: str
    age_ticks: int = 0
    handled: bool = False
    response_ticks: int = -1   # -1 means not yet responded to
    assigned_unit: str = ""


@dataclass
class EmergencySubsystem:
    world: World
    rng: random.Random
    units: List[Unit] = field(default_factory=list)
    incidents: List[Incident] = field(default_factory=list)
    spawn_multiplier: float = 1.0
    base_spawn_chance: float = 0.04   # tuned so units can keep up at baseline
    response_history: List[float] = field(default_factory=list)
    active_events: List[Any] = field(default_factory=list)

    def __post_init__(self) -> None:
        for h in self.world.hospitals:
            self.units.append(Unit(f"AMB_{h}", h, h))
        for f in self.world.fire_stations:
            self.units.append(Unit(f"FIRE_{f}", f, f))
        # Seed the response history with the city's baseline ~3 min response so
        # the initial KPI reading is realistic instead of artificially perfect.
        self.response_history = [25] * 5  # 25 ticks * 0.1 min/tick = 2.5 min

    def _maybe_spawn(self) -> None:
        """Randomly generates new incidents based on the current spawn multiplier.
        
        Time Complexity: O(1) amortized.
        """
        if self.rng.random() < self.base_spawn_chance * self.spawn_multiplier:
            node = self.rng.choice(list(self.world.road_graph.nodes.keys()))
            self.incidents.append(Incident(f"INC{len(self.incidents)}", node))

    def _dispatch_idle_units(self) -> None:
        """Assigns the nearest idle emergency unit to unhandled incidents.
        
        Uses Dijkstra to find distances from idle units, then applies a greedy 
        nearest-unit heuristic to pair units with incidents.
        
        Time Complexity: O(U * (V+E) log V) where U is the number of idle units, 
        plus O(U * I) for the greedy dispatch matching where I is unhandled incidents.
        """
        # Compute Dijkstra from each idle unit, then pick nearest unit per
        # unhandled incident (greedy).
        idle_units = {u.unit_id: u.location for u in self.units if u.status == "idle"}
        if not idle_units:
            return
        dists_per_unit: Dict[str, Dict[str, float]] = {}
        prev_per_unit: Dict[str, dict] = {}
        for uid, loc in idle_units.items():
            d, p = dijkstra(self.world.road_graph, loc)
            dists_per_unit[uid] = d
            prev_per_unit[uid] = p

        for inc in self.incidents:
            if inc.handled:
                continue
            chosen, _ = nearest_unit_dispatch(inc.location, idle_units, dists_per_unit)
            if chosen is None:
                continue
            unit = next(u for u in self.units if u.unit_id == chosen)
            path = reconstruct_path(prev_per_unit[chosen], inc.location)
            if len(path) >= 2:
                unit.path = path
                unit.pos_idx = 0
                unit.progress = 0.0
                unit.status = "en_route"
                inc.handled = True
                inc.assigned_unit = chosen
                idle_units.pop(chosen, None)

    def tick(self) -> None:
        """Advances the simulation by one time step for emergency services.
        
        Spawns new incidents, dispatches units, updates vehicle positions, 
        and records response times upon arrival.
        
        Time Complexity: O(U * (V+E) log V) dominated by the dispatch logic.
        """
        self._maybe_spawn()
        self._dispatch_idle_units()

        for inc in self.incidents:
            if not inc.handled:
                inc.age_ticks += 1

        for u in self.units:
            if u.status == "idle" or len(u.path) < 2:
                continue
            u.progress += u.speed
            if u.progress >= 1.0:
                u.progress = 0.0
                u.pos_idx += 1
                if u.pos_idx >= len(u.path) - 1:
                    if u.status == "en_route":
                        # arrived at incident — record response time, return home
                        u.location = u.path[-1]
                        # find the incident this unit was dispatched to
                        for inc in self.incidents:
                            if inc.assigned_unit == u.unit_id and inc.response_ticks < 0:
                                inc.response_ticks = inc.age_ticks
                                # Cap recorded response so a single far-away incident
                                # doesn't poison the rolling average. 60 ticks = 6 min.
                                self.response_history.append(min(inc.age_ticks, 60))
                                self.response_history = self.response_history[-30:]
                                break
                        # plan return trip
                        _, prev = dijkstra(self.world.road_graph, u.location)
                        path = reconstruct_path(prev, u.home)
                        u.path = path if len(path) >= 2 else [u.home]
                        u.pos_idx = 0
                        u.status = "returning" if len(path) >= 2 else "idle"
                    else:  # returning
                        u.location = u.home
                        u.status = "idle"
                        u.path = []

        # Drop ancient incidents (handled or stale) to keep the list bounded
        # and prevent the response-time KPI from drifting forever.
        self.incidents = [
            i for i in self.incidents
            if (i.response_ticks < 0 and i.age_ticks < 100)
            or (i.response_ticks >= 0 and i.age_ticks < 80)
        ]

    def avg_response_minutes(self) -> float:
        """Returns the rolling average of recent emergency response times.
        
        Time Complexity: O(1).
        """
        if not self.response_history:
            return 0.0
        # one tick ~ 0.1 minute in our scale.
        # Rolling average of the last 8 responses so old data fades fast.
        recent = self.response_history[-8:]
        return sum(recent) / len(recent) * 0.1

    def drilldown(self) -> dict:
        active = [i for i in self.incidents if not i.handled]
        return {
            "active_incidents": len(active),
            "total_incidents": len(self.incidents),
            "units": len(self.units),
            "idle_units": sum(1 for u in self.units if u.status == "idle"),
            "avg_response_min": round(self.avg_response_minutes(), 2),
            "spawn_multiplier": self.spawn_multiplier,
        }

    def _recompute_multipliers(self) -> None:
        """Dynamically aggregates overlapping event effects to determine the spawn rate.
        
        Time Complexity: O(A) where A is the number of active events.
        """
        self.spawn_multiplier = 1.0
        for ev in self.active_events:
            if "emergency_multiplier" in ev.payload:
                self.spawn_multiplier = max(self.spawn_multiplier, ev.payload["emergency_multiplier"])

    def on_event(self, event) -> None:
        """Triggered by the EventBus to process new emergency surges.
        
        Time Complexity: O(A) to recompute multipliers.
        """
        self.active_events.append(event)
        self._recompute_multipliers()

    def on_event_expire(self, event) -> None:
        """Removes an expired event and recalculates the dynamic spawn multiplier.
        
        Time Complexity: O(A) to remove and recompute.
        """
        if event in self.active_events:
            self.active_events.remove(event)
        self._recompute_multipliers()
        if "emergency_multiplier" in event.payload:
            self.incidents = [i for i in self.incidents if i.handled and i.response_ticks >= 0]
            self.response_history = self.response_history[-10:]

    def reset(self) -> None:
        self.active_events.clear()
        self.spawn_multiplier = 1.0
        self.incidents.clear()
        self.response_history = [25] * 5  # restore baseline seed
        for u in self.units:
            u.status = "idle"
            u.location = u.home
            u.path = []
            u.pos_idx = 0
            u.progress = 0.0
