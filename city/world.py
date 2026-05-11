"""Procedurally generated city world.

Builds:
 - 6 districts placed on a 1000x700 canvas
 - A road graph connecting districts (used by every Dijkstra subsystem)
 - A utility-infrastructure graph (denser; used for MSTs)
 - Hospitals, fire stations, garbage depots placed in districts
"""
from __future__ import annotations
import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from algorithms.graph import Graph


CANVAS_W = 1000
CANVAS_H = 700


@dataclass
class District:
    name: str
    center: Tuple[float, float]
    population: int
    importance: float  # 0-1, drives demand for buses, garbage, electricity


@dataclass
class World:
    rng: random.Random
    districts: List[District] = field(default_factory=list)
    road_graph: Graph = field(default_factory=Graph)
    utility_graph: Graph = field(default_factory=Graph)
    hospitals: List[str] = field(default_factory=list)   # node ids
    fire_stations: List[str] = field(default_factory=list)
    garbage_depots: List[str] = field(default_factory=list)
    bus_depots: List[str] = field(default_factory=list)
    substations: List[str] = field(default_factory=list)
    water_plants: List[str] = field(default_factory=list)
    fiber_hubs: List[str] = field(default_factory=list)


def _euclid(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def generate_world(seed: int = 7) -> World:
    """Procedurally generates the physical city graph and populates it with districts and utilities.
    
    Time Complexity: O(U^2 log U) where U is the number of utility nodes, due to finding 
    the 4 nearest neighbors for the dense utility graph.
    """
    rng = random.Random(seed)
    world = World(rng=rng)

    # --- 1. Districts ----------------------------------------------------
    names = ["Downtown", "Harbor", "Heights", "Industrial", "University", "Suburbs"]
    centers = [
        (500, 350),  # Downtown — center
        (180, 520),  # Harbor — SW
        (820, 200),  # Heights — NE
        (200, 200),  # Industrial — NW
        (820, 540),  # University — SE
        (500, 600),  # Suburbs — south
    ]
    importances = [1.0, 0.7, 0.85, 0.9, 0.8, 0.6]
    populations = [50000, 28000, 35000, 22000, 30000, 42000]
    for n, c, imp, pop in zip(names, centers, importances, populations):
        world.districts.append(District(n, c, pop, imp))

    # --- 2. Road graph: intersections inside each district + arterials ---
    # Each district gets 4 intersection nodes around its center.
    for d in world.districts:
        cx, cy = d.center
        for i, (dx, dy) in enumerate([(-60, -50), (60, -50), (60, 50), (-60, 50)]):
            node_id = f"{d.name}_I{i}"
            world.road_graph.add_node(node_id, (cx + dx, cy + dy))
        # Local block roads (intra-district)
        ids = [f"{d.name}_I{i}" for i in range(4)]
        for a in range(4):
            for b in range(a + 1, 4):
                pa = world.road_graph.nodes[ids[a]]
                pb = world.road_graph.nodes[ids[b]]
                w = _euclid(pa, pb) / 30.0  # base travel time minutes
                world.road_graph.add_edge(ids[a], ids[b], weight=w, capacity=400)

    # Arterial roads between district centers (one representative node per dist.)
    arterial_pairs = [
        ("Downtown", "Harbor"), ("Downtown", "Heights"),
        ("Downtown", "Industrial"), ("Downtown", "University"),
        ("Downtown", "Suburbs"), ("Harbor", "Industrial"),
        ("Heights", "University"), ("Industrial", "Heights"),
        ("Suburbs", "Harbor"), ("Suburbs", "University"),
    ]
    for a, b in arterial_pairs:
        # connect the I0 of each district as the arterial endpoint
        na, nb = f"{a}_I0", f"{b}_I0"
        pa, pb = world.road_graph.nodes[na], world.road_graph.nodes[nb]
        w = _euclid(pa, pb) / 25.0  # arterials are faster per-distance
        world.road_graph.add_edge(na, nb, weight=w, capacity=900)

    # --- 3. Utility infrastructure graph --------------------------------
    # One node per district + dedicated production sites; denser graph so MST
    # has interesting choices to make.
    util = world.utility_graph
    for d in world.districts:
        util.add_node(d.name, d.center)

    # production sites
    util.add_node("PowerPlant_N", (400, 60))
    util.add_node("PowerPlant_S", (600, 660))
    util.add_node("WaterPlant_W", (60, 380))
    util.add_node("WaterPlant_E", (940, 380))
    util.add_node("FiberHub_C", (500, 350))
    world.substations = ["PowerPlant_N", "PowerPlant_S"]
    world.water_plants = ["WaterPlant_W", "WaterPlant_E"]
    world.fiber_hubs = ["FiberHub_C"]

    # connect every node to its 4 nearest neighbors -> dense candidate edges
    util_nodes = list(util.nodes.keys())
    for n in util_nodes:
        pn = util.nodes[n]
        dists = sorted(
            ((m, _euclid(pn, util.nodes[m])) for m in util_nodes if m != n),
            key=lambda kv: kv[1],
        )
        for m, d in dists[:4]:
            # avoid duplicate edges
            if not any(
                (e.u == n and e.v == m) or (e.u == m and e.v == n) for e in util.edges
            ):
                util.add_edge(n, m, weight=d)

    # --- 4. Critical facilities -----------------------------------------
    # Hospitals and fire stations live at I1 of selected districts.
    world.hospitals = ["Downtown_I1", "Heights_I1", "University_I1"]
    world.fire_stations = ["Downtown_I2", "Industrial_I2", "Suburbs_I2"]
    world.garbage_depots = ["Industrial_I3", "Harbor_I3"]
    world.bus_depots = ["Downtown_I3", "Suburbs_I3"]

    return world
