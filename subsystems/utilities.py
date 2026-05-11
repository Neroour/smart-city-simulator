"""Utilities subsystem.

Algorithms used:
 - Prim's MST on the utility graph for power, water, and fiber networks
 - Kruskal's MST run on the SAME graph as a correctness cross-check
   (the spec asks for "verify they produce identical MST costs").
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Tuple

from algorithms.mst_prim import prim_mst
from algorithms.mst_kruskal import kruskal_mst
from city.world import World


@dataclass
class UtilitiesSubsystem:
    world: World
    prim_edges: List[int] = field(default_factory=list)
    kruskal_edges: List[int] = field(default_factory=list)
    prim_cost: float = 0.0
    kruskal_cost: float = 0.0
    disabled_substations: int = 0
    coverage_pct: float = 100.0

    def __post_init__(self) -> None:
        self.recompute()

    def recompute(self) -> None:
        """Re-calculates the Minimum Spanning Tree for the utility graph.
        
        Runs both Prim's and Kruskal's algorithms to ensure identical results
        as a correctness cross-check required by the simulation specs.
        
        Time Complexity: O(E log V) for Prim + O(E log E) for Kruskal.
        """
        g = self.world.utility_graph
        self.prim_edges, self.prim_cost = prim_mst(g)
        self.kruskal_edges, self.kruskal_cost = kruskal_mst(g)

    def cross_check_passes(self) -> bool:
        return abs(self.prim_cost - self.kruskal_cost) < 1e-6

    def tick(self) -> None:
        """Evaluates infrastructure coverage at the current time step.
        
        Calculates coverage by performing a Breadth-First Search (BFS) starting from
        all production sites (power plants, water plants, fiber hubs) traversing
        only the active (un-closed) edges in the computed MST.
        
        Time Complexity: O(V + E) for the BFS traversal across the utility graph.
        """
        # Coverage = fraction of districts reachable via active MST edges from
        # at least one production site.
        g = self.world.utility_graph
        active = set()
        sources = self.world.substations + self.world.water_plants + self.world.fiber_hubs
        adj: dict[str, list[str]] = {n: [] for n in g.nodes}
        for idx in self.prim_edges:
            e = g.edges[idx]
            if e.closed:
                continue
            adj[e.u].append(e.v)
            adj[e.v].append(e.u)
        # BFS from production sites
        stack = [s for s in sources if s in g.nodes]
        while stack:
            n = stack.pop()
            if n in active:
                continue
            active.add(n)
            stack.extend(adj.get(n, []))
        district_nodes = [d.name for d in self.world.districts]
        covered = sum(1 for d in district_nodes if d in active)
        self.coverage_pct = 100.0 * covered / max(len(district_nodes), 1)

    def drilldown(self) -> dict:
        return {
            "prim_cost": round(self.prim_cost, 2),
            "kruskal_cost": round(self.kruskal_cost, 2),
            "cross_check": "PASS" if self.cross_check_passes() else "FAIL",
            "coverage_pct": round(self.coverage_pct, 1),
            "disabled_substations": self.disabled_substations,
            "edges_in_mst": len(self.prim_edges),
        }

    def on_event(self, event) -> None:
        """Triggered by the EventBus to process infrastructure outages.
        
        Time Complexity: O(E log E) due to calling `self.recompute()` to rebuild the MST.
        """
        p = event.payload
        if "disabled_utilities" in p and "_disabled_utility_edges" not in p:
            n = p["disabled_utilities"]
            usable = [i for i in self.prim_edges if not self.world.utility_graph.edges[i].closed]
            disabled = usable[:n]
            event.payload["_disabled_utility_edges"] = disabled
            for i in disabled:
                self.world.utility_graph.edges[i].closed = True
            self.disabled_substations += len(disabled)
            self.recompute()  # repair plan: pick next-best edges

    def on_event_expire(self, event) -> None:
        """Re-opens utility edges when a disruption event ends.
        
        Time Complexity: O(E log E) due to calling `self.recompute()`.
        """
        p = event.payload
        if "_disabled_utility_edges" in p:
            for i in p["_disabled_utility_edges"]:
                self.world.utility_graph.edges[i].closed = False
            self.disabled_substations = max(0, self.disabled_substations - len(p["_disabled_utility_edges"]))
            self.recompute()

    def reset(self) -> None:
        for e in self.world.utility_graph.edges:
            e.closed = False
        self.disabled_substations = 0
        self.recompute()
