"""Full Smart City Simulator — Project 30 capstone.

Run:    python main.py
        python main.py --headless --ticks 200   # for CI / headless smoke test

Architecture
------------
 * world generator (city/world.py) — districts, road graph, utility graph
 * 5 subsystems (subsystems/) — each owns its algorithm(s) and state
 * event bus (events.py) — broadcasts cross-subsystem cascading events
 * map view (ui/map_view.py) — Pygame canvas, 5 toggleable layers + opacity
 * dashboard (ui/dashboard.py) — Tk + Matplotlib KPIs, drill-downs, charts,
   event simulation panel
 * KPI computation (kpis.py) — produces the 6 metrics including City Health Score

Algorithms covered (all 8 categories from the spec)
---------------------------------------------------
 1. Prim's MST             utilities subsystem
 2. Kruskal's MST          utilities subsystem (cross-check)
 3. Dijkstra               transportation, emergency, waste (parallel)
 4. Dynamic Programming    resources (multi-year budget)
 5. 0/1 Knapsack (3D)      resources (budget × personnel × equipment)
 6. Bin Packing            transportation (buses), waste (trucks)
 7. Greedy (FFD/BFD)       transportation, waste (real-time fleet)
 8. Greedy (nearest-unit)  emergency dispatch
"""
from __future__ import annotations
import argparse
import random
import sys

from city.world import generate_world
from events import EventBus, PRESETS
from kpis import compute_kpis
from subsystems.transportation import TransportationSubsystem
from subsystems.utilities import UtilitiesSubsystem
from subsystems.emergency import EmergencySubsystem
from subsystems.waste import WasteSubsystem
from subsystems.resources import ResourcesSubsystem


def build_simulation(seed: int = 7):
    """Constructs the world graph and initializes all subsystems and the event bus.
    
    Time Complexity: O(U^2 log U) dominated by the world generation step.
    """
    rng = random.Random(seed)
    world = generate_world(seed=seed)

    transport = TransportationSubsystem(world=world, rng=rng)
    utilities = UtilitiesSubsystem(world=world)
    emergency = EmergencySubsystem(world=world, rng=rng)
    waste = WasteSubsystem(world=world, rng=rng)
    resources = ResourcesSubsystem(rng=rng)

    bus = EventBus()
    # Every event ripples through every subsystem.
    for sub in (transport, utilities, emergency, waste, resources):
        bus.subscribe("*", sub.on_event)
        bus.subscribe_expire(sub.on_event_expire)

    return world, transport, utilities, emergency, waste, resources, bus


def utility_overlays(utilities, world):
    """Slice the MST edges into 3 layers: power / water / fiber.

    We split the MST greedily by which production site each subtree is closest
    to — purely for visualization. The MST cost is unchanged.
    
    Time Complexity: O(E_mst) where E_mst is the number of edges in the Minimum Spanning Tree.
    """
    g = world.utility_graph
    mst = utilities.prim_edges
    overlays = {"power": [], "water": [], "fiber": []}
    for idx in mst:
        e = g.edges[idx]
        # whichever production class touches the edge's u/v determines the layer
        u, v = e.u, e.v
        if u in world.water_plants or v in world.water_plants:
            overlays["water"].append(idx)
        elif u in world.fiber_hubs or v in world.fiber_hubs:
            overlays["fiber"].append(idx)
        elif u in world.substations or v in world.substations:
            overlays["power"].append(idx)
        else:
            # heuristic: hash-based deterministic assignment so coverage is even
            h = hash((u, v)) % 3
            overlays[("power", "water", "fiber")[h]].append(idx)
    return overlays


def headless(ticks: int) -> None:
    """Runs the simulation without a UI for a specified number of ticks.
    
    Useful for CI tests and performance benchmarking.
    Time Complexity: O(ticks * System_Tick_Complexity).
    """
    world, transport, utilities, emergency, waste, resources, bus = build_simulation()

    # Verify Prim == Kruskal (spec: "verify they produce identical MST costs")
    assert utilities.cross_check_passes(), "MST cross-check failed"
    print(f"[utilities] Prim cost  = {utilities.prim_cost:.2f}")
    print(f"[utilities] Kruskal    = {utilities.kruskal_cost:.2f}  (must match)")

    print(f"[transport] greedy buses = {transport.greedy_buses}, "
          f"DP-optimal = {transport.optimal_buses}")
    print(f"[waste]     greedy trucks = {waste.greedy_trucks}, "
          f"DP-optimal = {waste.optimal_trucks}")
    print(f"[resources] DP plan total value = {resources.plan_value:.2f}")

    # fire one cascading event halfway through
    fired = False
    for t in range(ticks):
        transport.tick()
        utilities.tick()
        emergency.tick()
        waste.tick()
        resources.tick()
        bus.tick()
        if t == ticks // 2 and not fired:
            print(f"[event] firing 'Major Flood' at tick {t}")
            bus.emit(PRESETS["Major Flood"])
            fired = True
    k = compute_kpis(transport, utilities, emergency, waste, resources, bus.active)
    print("\n--- Final KPIs ---")
    print(f"  Avg commute       : {k.avg_commute_min:.2f} min")
    print(f"  Infra coverage    : {k.infra_coverage_pct:.1f} %")
    print(f"  Avg response time : {k.avg_response_min:.2f} min")
    print(f"  Waste efficiency  : {k.waste_efficiency_pct:.1f} %")
    print(f"  Budget utilization: {k.budget_utilization_pct:.1f} %")
    print(f"  CITY HEALTH SCORE : {k.city_health_score:.1f} / 100")


def interactive() -> None:
    """Launches the Pygame and Tkinter interactive UI for the simulation.
    
    Runs indefinitely until the user closes the window.
    """
    from ui.map_view import MapView
    from ui.dashboard import Dashboard

    world, transport, utilities, emergency, waste, resources, bus = build_simulation()

    state = {"running": True}

    def on_event_button(name: str) -> None:
        if name == "__RESET__":
            for sub in (transport, utilities, emergency, waste, resources):
                sub.reset()
            bus.active.clear()
            dashboard.log_event("City reset — all events cleared")
            return
        if name in PRESETS:
            # fresh copy so each press carries its own _closed_indices payload
            preset = PRESETS[name]
            from events import Event
            ev = Event(preset.name, dict(preset.payload), preset.duration_ticks)
            bus.emit(ev)
            dashboard.log_event(name)

    def on_close() -> None:
        state["running"] = False

    dashboard = Dashboard(on_event=on_event_button, on_close=on_close)
    map_view = MapView(world=world, on_drilldown=dashboard.focus_subsystem)
    dashboard.update_resources_chart(resources)

    tick = 0
    drilldown_refresh_every = 10
    while state["running"]:
        transport.tick()
        utilities.tick()
        emergency.tick()
        waste.tick()
        resources.tick()
        bus.tick()

        kpis = compute_kpis(transport, utilities, emergency, waste, resources, bus.active)
        dashboard.update_active_events(bus.active)

        ok = map_view.render(
            transport, utilities, emergency, waste, resources, kpis,
            utility_overlays(utilities, world),
        )
        if not ok:
            break

        dashboard.update_kpis(kpis)
        if tick % drilldown_refresh_every == 0:
            dashboard.update_drilldowns(transport, utilities, emergency, waste)
        if not dashboard.pump():
            break

        tick += 1

    map_view.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart City Simulator")
    parser.add_argument("--headless", action="store_true",
                        help="run a non-interactive smoke test")
    parser.add_argument("--ticks", type=int, default=120,
                        help="simulation ticks for headless mode")
    args = parser.parse_args()
    if args.headless:
        headless(args.ticks)
    else:
        interactive()


if __name__ == "__main__":
    main()
