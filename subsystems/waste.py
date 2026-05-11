"""Waste Management subsystem.

Algorithms used:
 - Dijkstra: shortest collection routes from depot to district
 - Bin Packing (greedy real-time + DP-optimal overnight): truck fleet sizing
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Any
import random

from algorithms.dijkstra import dijkstra, reconstruct_path
from algorithms.bin_packing import first_fit_decreasing, fleet_comparison
from city.world import World


@dataclass
class Truck:
    truck_id: str
    depot: str
    path: List[str]
    pos_idx: int = 0
    progress: float = 0.0
    speed: float = 0.010
    capacity: float = 50.0
    load: float = 0.0


@dataclass
class WasteSubsystem:
    world: World
    rng: random.Random
    trucks: List[Truck] = field(default_factory=list)
    truck_capacity: float = 50.0
    daily_volume: List[float] = field(default_factory=list)
    _baseline_volume: List[float] = field(default_factory=list)
    greedy_trucks: int = 0
    optimal_trucks: int = 0
    available_trucks_pct: float = 1.0
    collection_efficiency: float = 100.0
    active_events: List[Any] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Daily volume per district (in cubic meters)
        self.daily_volume = [d.importance * 22.0 for d in self.world.districts]
        self._baseline_volume = list(self.daily_volume)
        self.greedy_trucks, self.optimal_trucks = fleet_comparison(
            self.daily_volume, self.truck_capacity
        )
        self._spawn_trucks()

    def _spawn_trucks(self) -> None:
        """Determines the required fleet size and generates multi-stop collection routes.
        
        Uses First-Fit-Decreasing bin packing to group districts by waste volume,
        then runs Dijkstra to construct a continuous path visiting all districts in each bin.
        
        Time Complexity: O(D log D + D^2) for bin packing + O(T * S * (V+E) log V) 
        where D is districts, T is trucks (bins), and S is stops per truck.
        """
        bins_ = first_fit_decreasing(self.daily_volume, self.truck_capacity)
        depots = self.world.garbage_depots
        idx = 0
        for b in bins_:
            depot = depots[idx % len(depots)]
            # Build a route visiting each district whose volume is in this bin
            districts_in_bin = []
            for vol in b:
                try:
                    di = self.daily_volume.index(vol)
                    districts_in_bin.append(self.world.districts[di].name + "_I0")
                except ValueError:
                    pass
            # multi-stop path: depot -> d1 -> d2 -> ... -> depot
            full_path: List[str] = []
            current = depot
            for stop in districts_in_bin:
                _, prev = dijkstra(self.world.road_graph, current)
                seg = reconstruct_path(prev, stop)
                if not seg:
                    continue
                if full_path and seg and seg[0] == full_path[-1]:
                    full_path.extend(seg[1:])
                else:
                    full_path.extend(seg)
                current = stop
            # return to depot
            _, prev = dijkstra(self.world.road_graph, current)
            ret = reconstruct_path(prev, depot)
            if ret:
                if full_path and ret and ret[0] == full_path[-1]:
                    full_path.extend(ret[1:])
                else:
                    full_path.extend(ret)
            if len(full_path) >= 2:
                self.trucks.append(Truck(f"GT{idx}", depot, full_path, capacity=self.truck_capacity))
            idx += 1

    def tick(self) -> None:
        """Advances the simulation by one time step for waste management.
        
        Moves active trucks along their collection routes and computes the city's 
        overall collection efficiency metric.
        
        Time Complexity: O(T) where T is the number of active trucks.
        """
        active_trucks = max(1, int(round(len(self.trucks) * self.available_trucks_pct)))
        for ti, t in enumerate(self.trucks[:active_trucks]):
            if len(t.path) < 2:
                continue
            t.progress += t.speed
            if t.progress >= 1.0:
                t.progress = 0.0
                t.pos_idx += 1
                if t.pos_idx >= len(t.path) - 1:
                    t.pos_idx = 0  # next collection day
        # Efficiency: fraction of demand handled by available trucks
        capacity_total = active_trucks * self.truck_capacity
        demand_total = sum(self.daily_volume)
        self.collection_efficiency = 100.0 * min(1.0, capacity_total / max(demand_total, 1))

    def drilldown(self) -> dict:
        return {
            "trucks": len(self.trucks),
            "available_pct": round(self.available_trucks_pct * 100, 1),
            "greedy_trucks": self.greedy_trucks,
            "optimal_trucks": self.optimal_trucks,
            "efficiency_pct": round(self.collection_efficiency, 1),
        }

    def _recompute_multipliers(self) -> None:
        """Dynamically aggregates overlapping event effects to determine fleet availability and demand.
        
        Time Complexity: O(A) where A is the number of active events.
        """
        self.available_trucks_pct = 1.0
        self.daily_volume = list(self._baseline_volume)
        for ev in self.active_events:
            p = ev.payload
            if "waste_truck_loss" in p:
                self.available_trucks_pct = min(self.available_trucks_pct, 1.0 - p["waste_truck_loss"])
            if "waste_surge" in p:
                self.daily_volume = [v * p["waste_surge"] for v in self.daily_volume]
        self.greedy_trucks, self.optimal_trucks = fleet_comparison(
            self.daily_volume, self.truck_capacity
        )

    def on_event(self, event) -> None:
        """Triggered by the EventBus to process strikes or waste surges.
        
        Time Complexity: O(A) to recompute multipliers.
        """
        self.active_events.append(event)
        self._recompute_multipliers()

    def on_event_expire(self, event) -> None:
        """Removes an expired event and recalculates dynamic effects.
        
        Time Complexity: O(A) to remove and recompute.
        """
        if event in self.active_events:
            self.active_events.remove(event)
        self._recompute_multipliers()

    def reset(self) -> None:
        self.active_events.clear()
        self.available_trucks_pct = 1.0
        self.daily_volume = list(self._baseline_volume)
        self.greedy_trucks, self.optimal_trucks = fleet_comparison(
            self.daily_volume, self.truck_capacity
        )
