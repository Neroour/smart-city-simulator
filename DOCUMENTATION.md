# Smart City Simulator - Technical Documentation

This document provides a comprehensive overview of the Smart City Simulator architecture, subsystems, user interfaces, and a detailed explanation of the core algorithms implemented within the project. 

---

## 1. Introduction and Overview

The Smart City Simulator is a complex Python-based application that models a city's operations across 5 main subsystems: Transportation, Utility Infrastructure, Emergency Services, Waste Management, and Resource Allocation. 

### Core Architecture
- **World Generator (`city/world.py`)**: Responsible for initializing the static environment, including the city districts, road network (graph), utility network (graph), and critical facilities (depots, plants, hospitals).
- **Subsystems (`subsystems/`)**: 5 independent operational domains that maintain their own state and update logic per tick.
- **Event Bus (`events.py`)**: A centralized messaging system that broadcasts cross-subsystem cascading events (e.g., a "Major Flood" causing road closures, power outages, and emergency surges simultaneously).
- **KPI Engine (`kpis.py`)**: Computes 5 distinct performance metrics along with a composite **City Health Score**.
- **User Interface (`ui/`)**: A dual-window UI providing a geographical Pygame map (`map_view.py`) alongside a Tkinter/Matplotlib analytical dashboard (`dashboard.py`).

---

## 2. System Architecture Components

### World Generator (`city/world.py`)
Generates the foundational data structures:
- **Districts**: Places 6 named districts (Downtown, Harbor, Heights, Industrial, University, Suburbs) on a 1000x700 canvas with distinct population sizes and importance weights.
- **Road Graph**: Generates local block intersections within each district and connects them via arterial roads. Edge weights represent base travel times.
- **Utility Graph**: A denser, secondary graph connecting all districts to power plants, water plants, and fiber hubs.
- **Facilities**: Pins specific nodes for hospitals, fire stations, garbage depots, and bus depots.

### Event Bus (`events.py`)
Facilitates system-wide disruptions:
- Operates on a pub-sub model where all 5 subsystems subscribe to a `*` (wildcard) event listener.
- **Cascading Effects**: Pre-baked events like `Major Flood`, `Power Outage`, `Rush Hour`, `Festival`, and `Sanitation Strike` carry payloads that directly modify the state of multiple subsystems at once (e.g., closing road edges and increasing emergency spawn rates).
- **Overlap Handling**: Subsystems maintain an internal list of active events (`active_events`). When multiple events overlap, their effects are dynamically recalculated (e.g., rate multipliers take the maximum, volume surges are compounded). This prevents state corruption when events expire out of order.
- **Expiration**: Events are instantiated with a `duration_ticks` attribute. The `tick()` method decrements this timer and triggers `subscribe_expire` hooks so subsystems can repair themselves (e.g., reopening roads) and seamlessly fall back to the next highest active event state.

### KPI Computation (`kpis.py`)
Calculates the performance of the city at every simulation tick:
1. **Avg Commute (min)**: Sampled average shortest-path traversal time between districts (inverted to maximize score).
2. **Infra Coverage (%)**: Percentage of districts reachable by active utility edges.
3. **Avg Response Time (min)**: Rolling average of emergency vehicle travel times (inverted to maximize score).
4. **Waste Efficiency (%)**: Ratio of available collection capacity to daily volume demand.
5. **Budget Utilization (%)**: Proximity to the allocated DP-optimal budget.
6. **City Health Score (0-100)**: A composite weighted average of the above 5 metrics. Additionally, active events apply a direct negative stress penalty to this score.

---

## 3. Subsystems Detailed Breakdown

### Transportation (`subsystems/transportation.py`)
- **Purpose**: Manages public transit (buses) and civilian traffic (cars).
- **Mechanics**: Computes bus routes between depots and high-demand district anchors. Demand is satisfied by spawning a fleet sized via bin packing. Cars spawn dynamically, selecting random source-destination nodes.
- **Event Response**: Reacts to `closed_roads` by flagging graph edges as `closed = True` and artificially increasing their weight by 100x to force traffic detours. Reacts to `passenger_surge` by re-sizing the required bus fleet.

### Utilities (`subsystems/utilities.py`)
- **Purpose**: Lays and maintains the power, water, and fiber-optic networks at minimum cost.
- **Mechanics**: Computes the Minimum Spanning Tree (MST) of the utility graph. It validates accuracy by running both Prim's and Kruskal's algorithms and comparing their costs (`cross_check_passes`). Coverage is determined by running a BFS from production sites over the active MST edges.
- **Event Response**: Reacts to `disabled_utilities` by flagging edges in the active MST as closed, forcing the subsystem to recompute a sub-optimal "repair" MST.

### Emergency Services (`subsystems/emergency.py`)
- **Purpose**: Dispatches ambulances and fire trucks to randomly spawned incidents.
- **Mechanics**: Maintains a list of incidents that age over time. Unhandled incidents are paired with idle units using a greedy nearest-unit heuristic. Units traverse the road graph to the incident, log the response time, and return home.
- **Event Response**: Reacts to `emergency_multiplier` by scaling the base spawn chance of new incidents, which can quickly overwhelm the fleet.

### Waste Management (`subsystems/waste.py`)
- **Purpose**: Ensures daily garbage collection across the 6 districts.
- **Mechanics**: Sizes the required daily truck fleet based on the varying volume of waste per district. Trucks calculate a multi-stop shortest path route visiting all assigned districts before returning to their depot.
- **Event Response**: Reacts to `waste_truck_loss` (e.g., sanitation strike) by capping the percentage of available trucks, thus lowering collection efficiency. Reacts to `waste_surge` by increasing volume demands.

### Resource Allocation (`subsystems/resources.py`)
- **Purpose**: Determines long-term city budget distribution across departments over a 5-year horizon.
- **Mechanics**: Generates random candidate investments yearly, each requiring budget, personnel, and equipment. Uses dynamic programming to select the optimal combination. Selected investments yield a cost-reduction ROI in subsequent years.
- **Event Response**: Not influenced by real-time tick events; acts as a macro-level planning simulation.

---

## 4. Algorithms Implementation in Detail

All implementations reside in the `algorithms/` module. The project specifically avoids relying on third-party graph libraries (like NetworkX) for algorithmic execution to ensure self-contained, readable implementations.

### 4.1 Dijkstra's Shortest Path (`dijkstra.py`)
- **Usage**: Heavily utilized by Transportation (routing cars/buses), Emergency (dispatch paths), and Waste (collection routes).
- **Implementation**: Classic priority-queue (`heapq`) implementation. Returns a dictionary of distances and a dictionary of predecessor nodes. O((V+E) log V). A helper `reconstruct_path` walks the predecessors back to build sequential routing lists.

### 4.2 Minimum Spanning Trees (`mst_prim.py` & `mst_kruskal.py`)
- **Prim's Algorithm**: Used to find the lowest-cost edge set connecting all utility nodes. Utilizes a priority queue to grow the tree from an arbitrary starting node.
- **Kruskal's Algorithm**: Used strictly as a runtime verification check against Prim's. Implements a custom Disjoint Set Union (`_DSU`) class with path compression and rank-based union to sort and safely join edges.

### 4.3 Bin Packing (`bin_packing.py`)
- **Usage**: Fleet sizing. Transportation maps passenger volume to bus capacity; Waste maps garbage volume to truck capacity.
- **Greedy Methods**: Implements First-Fit-Decreasing (FFD) and Best-Fit-Decreasing (BFD). FFD is the fast, real-time heuristic used dynamically on every simulation tick.
- **DP-Optimal Method**: Solves the exact minimum bin count using a bitmask DP approach over subsets (`sum_mask`). Because exact bin-packing is NP-Hard, it includes an early exit condition falling back to BFD if the input array size exceeds `N=16` to prevent simulator stalling.

### 4.4 Dynamic Programming Knapsack (`dp_knapsack.py`)
- **Usage**: Calculates the 5-year Resource Allocation budget.
- **Implementation**: A multi-dimensional 0/1 knapsack. Each item consumes 3 distinct constraint capacities: Budget, Personnel, and Equipment. The state space is represented by a 4D array (`dp[i][b][p][e]`). 
- **Multi-Stage**: Managed by `multi_year_dp()`. Items chosen in Year 1 apply their ROI reduction to the budget cost of candidate items in the same department for Years 2-5, carrying state forward across multiple distinct knapsack passes.

### 4.5 Greedy Heuristics (`greedy.py`)
- **Usage**: Emergency incident responder matching.
- **Implementation**: The `nearest_unit_dispatch()` method iterates over idle units and incident locations, selecting the valid (Unit, Incident) pair that boasts the absolute shortest pre-calculated Dijkstra distance.

### 4.6 Graph Utilities (`graph.py`)
- **Usage**: Baseline data structure shared among all subsystems.
- **Implementation**: Defines `Node`, `Edge`, and an undirected weighted `Graph` class using an adjacency list. Supports boolean flags like `edge.closed` to allow algorithms to dynamically ignore disrupted infrastructure.

---

## 5. User Interfaces

### 5.1 Pygame Map View (`ui/map_view.py`)
A custom renderer translating the abstract graphs into a visual simulation:
- **Layers**: 5 distinctly colored layers matching the subsystems (Yellow for Transport, Multi-color lines for Utilities, Red for Emergency, Green for Waste, Purple halo for Resource heatmaps).
- **Live Activity**: Renders vehicle positions interpolating between graph nodes based on tick progress. Dynamically animates pulsing incident rings and closed-road barricade markers.
- **Legend & Feedback**: A compact bottom-left legend identifies all mapped entities including specific vehicle types (cars vs buses, ambulances vs fire trucks), utility plants (diamonds), and dynamic state markers.
- **Interactivity**: Includes a right-side control panel with checkboxes for layer visibility and sliders for independent alpha-opacity control. Clicking a layer's label triggers a "drilldown request" to the dashboard.

### 5.2 Tkinter Dashboard (`ui/dashboard.py`)
The analytical counterpart to the geographic map:
- **KPI Strip**: Top banner displaying the 6 live metrics numerically.
- **Overview Tab**: Plots a real-time Matplotlib line chart tracking the City Health Score.
- **Subsystem Tabs**: "Drill-down" text panes that expose the internal math. Shows live differences between greedy vs. optimal bin packing, MST cross-checks, and active vehicle counts.
- **Resource Tab**: Displays a Matplotlib stacked area chart visualizing the multi-year DP plan versus an equal-split baseline, overlayed with cumulative KPI projections.
- **Event Panel**: The bottom strip allowing the user to forcefully trigger the predefined cascading disaster events or reset the city state.

---

## 6. Running the Simulator

The entry point is `main.py`.

- **Interactive Mode**: `python main.py`
  Instantiates the UI classes and enters the main game loop, pumping Pygame and Tkinter events sequentially while ticking the subsystems and Event Bus.
- **Headless Mode**: `python main.py --headless --ticks 200`
  Bypasses the UI entirely. Runs the algorithms, executes a cross-check verification, forcefully fires an event halfway through the simulation loop, and prints a final KPI readout to the terminal. Primarily useful for CI or smoke testing.
