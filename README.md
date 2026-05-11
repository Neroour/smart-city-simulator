# Full Smart City Simulator — Project 30

Capstone implementation of the Computing Algorithms group project. A single
unified simulation of five interconnected city subsystems running in real time,
powered by every algorithm category required by the spec.

## Quick start

```bash
pip install -r requirements.txt
python main.py
```

Two windows open:

* **Map window (Pygame)** — the unified city map with 5 toggleable layers and
  per-layer opacity sliders.
* **Dashboard window (Tkinter + Matplotlib)** — KPIs, drill-down tabs, the
  multi-year stacked-area chart, and the event simulation panel.

To run a non-interactive smoke test (good for CI or any machine without a
display):

```bash
python main.py --headless --ticks 200
```

## Architecture

```
smart_city/
├── main.py                  ← entry point, simulation loop
├── events.py                ← cross-subsystem event bus + presets
├── kpis.py                  ← 6 KPIs incl. City Health Score
├── algorithms/              ← all 8 required algorithms
│   ├── graph.py
│   ├── mst_prim.py          ← Prim's MST
│   ├── mst_kruskal.py       ← Kruskal's MST + Union-Find
│   ├── dijkstra.py
│   ├── dp_knapsack.py       ← multi-stage DP + 0/1 knapsack
│   ├── bin_packing.py       ← FFD, BFD, DP-optimal
│   └── greedy.py            ← nearest-unit dispatch + LQF
├── city/world.py            ← procedural world generator
├── subsystems/
│   ├── transportation.py    ← Dijkstra + Bin Packing
│   ├── utilities.py         ← Prim + Kruskal cross-check
│   ├── emergency.py         ← Dijkstra + greedy nearest-unit
│   ├── waste.py             ← Dijkstra + bin packing
│   └── resources.py         ← DP + 0/1 knapsack (multi-year)
└── ui/
    ├── map_view.py          ← Pygame, 5 layers + opacity controls
    └── dashboard.py         ← Tk + Matplotlib KPIs / charts / events
```

## Algorithm coverage (spec checklist)

| # | Algorithm | Used by | Notes |
|---|-----------|---------|-------|
| 1 | **Prim's MST** | Utilities | builds power, water, fiber networks |
| 2 | **Kruskal's MST** | Utilities | run on same graph; cost MUST equal Prim's |
| 3 | **Dijkstra** | Transportation, Emergency, Waste | three independent graphs; recomputes on closure |
| 4 | **Dynamic Programming** | Resources | multi-year planning across 5 depts |
| 5 | **0/1 Knapsack (3D)** | Resources | multi-dimensional: budget × personnel × equipment |
| 6 | **Bin Packing (DP-optimal)** | Transport, Waste | overnight benchmark fleet sizing |
| 7 | **Bin Packing (FFD/BFD greedy)** | Transport, Waste | real-time fleet sizing |
| 8 | **Greedy (nearest-unit, LQF)** | Emergency, Transport | dispatcher + traffic priorities |

## Expected outputs (spec checklist)

| Deliverable | Where |
|---|---|
| Unified city map with 5 toggleable layers + opacity controls | Pygame window |
| 6 real-time KPIs incl. City Health Score (0–100) | dashboard top strip |
| Per-subsystem drill-down views | dashboard tabs (click subsystem name on the map to focus) |
| Multi-year stacked area chart, DP vs equal-split + KPI curve | dashboard "Resources" tab |
| Event simulation panel with cascading effects | dashboard bottom buttons |

### Cascading event presets

Each event ripples through every subsystem on the same tick. The subsystems track overlapping events dynamically, ensuring cascading multipliers compound correctly and revert gracefully as events expire.

* **Major Flood** — closes 8 roads, disables 3 utility lines, triples emergency calls
* **Power Outage** — disables 2 utility lines, slows traffic 1.4×
* **Rush Hour** — 1.8× traffic, 1.6× passenger demand
* **Festival** — closes 3 roads, surges passenger and waste demand
* **Sanitation Strike** — 50% of waste trucks unavailable

## Verifying correctness

Run headless mode and check the printed Prim and Kruskal MST costs are
**identical** (the spec's correctness requirement) and that the bin-packing
greedy and DP fleet counts are reported side-by-side.

```text
[utilities] Prim cost  = 1996.87
[utilities] Kruskal    = 1996.87  (must match)
[transport] greedy buses = 6, DP-optimal = 6
[waste]     greedy trucks = 3, DP-optimal = 3
```

## Controls

* **Map window** — left-click a layer's checkbox to toggle visibility, drag the
  slider to change opacity, click the layer name to drill down to that
  subsystem's tab on the dashboard.
* **Dashboard window** — click any tab to see a subsystem's algorithm details,
  click an event button to fire a cascading event.
