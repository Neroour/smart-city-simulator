"""Transportation subsystem.

Algorithms used:
 - Dijkstra: traffic + transit routing using live edge weights
 - Bin Packing (FFD greedy + DP-optimal): bus fleet sizing per route
"""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Any

from algorithms.dijkstra import dijkstra, reconstruct_path
from algorithms.bin_packing import first_fit_decreasing, fleet_comparison
from city.world import World


@dataclass
class Vehicle:
    vehicle_id: str
    path: List[str]
    pos_idx: int = 0           # index along path
    progress: float = 0.0      # 0..1 between current and next node
    speed: float = 0.012       # progress per tick
    kind: str = "car"          # 'car' or 'bus'


@dataclass
class TransportationSubsystem:
    world: World
    rng: random.Random
    vehicles: List[Vehicle] = field(default_factory=list)
    bus_routes: List[List[str]] = field(default_factory=list)
    base_weights: Dict[int, float] = field(default_factory=dict)
    traffic_multiplier: float = 1.0
    active_events: List[Any] = field(default_factory=list)

    # Bin-packing fleet stats surfaced in the dashboard
    bus_demand: List[float] = field(default_factory=list)
    _baseline_bus_demand: List[float] = field(default_factory=list)
    bus_capacity: float = 60.0
    greedy_buses: int = 0
    optimal_buses: int = 0

    last_avg_commute: float = 0.0

    def __post_init__(self) -> None:
        self.base_weights = {
            i: e.weight for i, e in enumerate(self.world.road_graph.edges)
        }
        self._plan_bus_routes()
        self._spawn_traffic(40)

    # --- Bus planning -------------------------------------------------
    def _plan_bus_routes(self) -> None:
        """Determines bus routes and dynamically sizes the required fleet using bin packing.
        
        Time Complexity: O(D * (V+E) log V) where D is the number of depots. 
        Bin packing adds O(R log R + R^2) where R is the number of routes.
        """
        depots = self.world.bus_depots
        district_anchors = [f"{d.name}_I0" for d in self.world.districts]
        routes: List[List[str]] = []
        for depot in depots:
            dists, prev = dijkstra(self.world.road_graph, depot)
            # pick the 3 farthest district anchors -> coverage
            ordered = sorted(
                district_anchors,
                key=lambda n: -dists.get(n, 0.0),
            )[:3]
            for target in ordered:
                path = reconstruct_path(prev, target)
                if path:
                    routes.append(path)
        self.bus_routes = routes
        # Demand per route is proportional to district importance along route.
        self.bus_demand = [
            sum(self._district_demand(n) for n in route) for route in routes
        ]
        self._baseline_bus_demand = list(self.bus_demand)
        self.greedy_buses, self.optimal_buses = fleet_comparison(
            self.bus_demand, self.bus_capacity
        )
        # Spawn one bus per FFD bin.
        bins_ = first_fit_decreasing(self.bus_demand, self.bus_capacity)
        bus_id = 0
        for b in bins_:
            # use first route in this bin as the bus path (round-trip later)
            try:
                route_idx = self.bus_demand.index(b[0])
            except ValueError:
                route_idx = 0
            path = self.bus_routes[route_idx]
            if len(path) >= 2:
                self.vehicles.append(
                    Vehicle(f"BUS{bus_id}", path, kind="bus", speed=0.008)
                )
                bus_id += 1

    def _district_demand(self, node_id: str) -> float:
        prefix = node_id.split("_")[0]
        for d in self.world.districts:
            if d.name == prefix:
                return d.importance * 18.0
        return 5.0

    # --- Cars -------------------------------------------------------
    def _spawn_traffic(self, n: int) -> None:
        """Randomly generates `n` car vehicles and computes their initial shortest paths.
        
        Time Complexity: O(n * (V+E) log V) since Dijkstra is run for each car.
        """
        nodes = list(self.world.road_graph.nodes.keys())
        for i in range(n):
            src = self.rng.choice(nodes)
            dst = self.rng.choice(nodes)
            if src == dst:
                continue
            _, prev = dijkstra(self.world.road_graph, src)
            path = reconstruct_path(prev, dst)
            if len(path) >= 2:
                self.vehicles.append(
                    Vehicle(f"CAR{i}", path, speed=0.014 + self.rng.random() * 0.01)
                )

    # --- Tick -------------------------------------------------------
    def tick(self) -> None:
        """Advances the simulation by one time step for transportation.
        
        Updates vehicle positions, respawns cars that reached their destinations, 
        and recalculates the city's average commute KPI by sampling Dijkstra paths.
        
        Time Complexity: O(C * (V+E) log V) where C is the number of cars respawned 
        this tick, plus O(3 * (V+E) log V) for the KPI sampling.
        """
        # apply current traffic multiplier to edge weights
        for i, e in enumerate(self.world.road_graph.edges):
            e.weight = self.base_weights[i] * self.traffic_multiplier
            if e.closed:
                e.weight *= 100  # discourage routing through closed roads

        for v in list(self.vehicles):
            if len(v.path) < 2:
                self.vehicles.remove(v)
                continue
            v.progress += v.speed
            if v.progress >= 1.0:
                v.progress = 0.0
                v.pos_idx += 1
                if v.pos_idx >= len(v.path) - 1:
                    if v.kind == "bus":
                        v.path = list(reversed(v.path))   # round-trip
                        v.pos_idx = 0
                    else:
                        # respawn car with new random trip
                        nodes = list(self.world.road_graph.nodes.keys())
                        src = v.path[-1]
                        dst = self.rng.choice(nodes)
                        if src == dst:
                            self.vehicles.remove(v)
                            continue
                        _, prev = dijkstra(self.world.road_graph, src)
                        new_path = reconstruct_path(prev, dst)
                        if len(new_path) >= 2:
                            v.path = new_path
                            v.pos_idx = 0
                        else:
                            self.vehicles.remove(v)

        # KPI: average commute = average shortest-path time between districts
        anchors = [f"{d.name}_I0" for d in self.world.districts]
        total = 0.0
        count = 0
        for src in anchors[:3]:  # sample 3 sources for speed
            dists, _ = dijkstra(self.world.road_graph, src)
            for dst in anchors:
                if dst != src and dists.get(dst, float("inf")) < float("inf"):
                    total += dists[dst]
                    count += 1
        self.last_avg_commute = total / max(count, 1)

    # --- Drill-down data -------------------------------------------
    def drilldown(self) -> Dict:
        return {
            "vehicles": len(self.vehicles),
            "bus_routes": len(self.bus_routes),
            "greedy_buses": self.greedy_buses,
            "optimal_buses": self.optimal_buses,
            "avg_commute_min": self.last_avg_commute,
            "traffic_multiplier": self.traffic_multiplier,
        }

    def _recompute_multipliers(self) -> None:
        """Dynamically aggregates overlapping event effects to determine the current system state.
        
        Time Complexity: O(A) where A is the number of active events.
        """
        self.traffic_multiplier = 1.0
        self.bus_demand = list(self._baseline_bus_demand)
        for ev in self.active_events:
            p = ev.payload
            if "traffic_slowdown" in p:
                self.traffic_multiplier = max(self.traffic_multiplier, p["traffic_slowdown"])
            if "passenger_surge" in p:
                self.bus_demand = [d * p["passenger_surge"] for d in self.bus_demand]
        self.greedy_buses, self.optimal_buses = fleet_comparison(
            self.bus_demand, self.bus_capacity
        )

    # --- Event hooks -----------------------------------------------
    def on_event(self, event) -> None:
        """Triggered when the EventBus broadcasts a new event.
        
        Time Complexity: O(E) to randomly sample edges for closure, plus O(A) to recompute multipliers.
        """
        self.active_events.append(event)
        p = event.payload
        if "closed_roads" in p and "_closed_indices" not in p:
            edges = self.world.road_graph.edges
            open_edges = [i for i, e in enumerate(edges) if not e.closed]
            n = min(p["closed_roads"], len(open_edges))
            indices = self.rng.sample(open_edges, n)
            event.payload["_closed_indices"] = indices  # remember for recovery
            for i in indices:
                edges[i].closed = True
        self._recompute_multipliers()

    def on_event_expire(self, event) -> None:
        """Triggered when an active event expires. Removes its effects and re-evaluates overlapping state.
        
        Time Complexity: O(C) to reopen closed edges, plus O(A) to recompute multipliers.
        """
        if event in self.active_events:
            self.active_events.remove(event)
        p = event.payload
        if "_closed_indices" in p:
            for i in p["_closed_indices"]:
                self.world.road_graph.edges[i].closed = False
        self._recompute_multipliers()

    def reset(self) -> None:
        """Restore everything to baseline.
        
        Time Complexity: O(E) to iterate over and reopen all edges.
        """
        self.active_events.clear()
        for e in self.world.road_graph.edges:
            e.closed = False
        self._recompute_multipliers()
