"""Tkinter + Matplotlib dashboard.

Provides EVERY non-map deliverable from the spec:
 - 6 real-time KPIs (commute, coverage, response, waste, budget, City Health Score)
 - Per-subsystem detail tabs (drill-downs)
 - Multi-year stacked area chart (DP-optimal vs equal-split baseline + KPI curve)
 - Event simulation panel with cascading effect triggers
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from events import PRESETS


class Dashboard:
    def __init__(self, on_event: Callable[[str], None], on_close: Callable[[], None]) -> None:
        self.on_event = on_event
        self.on_close = on_close
        self.root = tk.Tk()
        self.root.title("Smart City Simulator — KPI Dashboard")
        self.root.geometry("980x720")
        self.root.protocol("WM_DELETE_WINDOW", self._handle_close)
        self._closed = False

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        self.root.configure(bg="#1c2230")

        self._build_kpi_strip()
        self._build_notebook()
        self._build_event_panel()

    # ---------------- KPI strip ----------------
    def _build_kpi_strip(self) -> None:
        frame = tk.Frame(self.root, bg="#1c2230")
        frame.pack(fill="x", padx=12, pady=8)
        self.kpi_labels: Dict[str, tk.Label] = {}
        kpi_defs = [
            ("commute", "Avg Commute", "min"),
            ("coverage", "Infra Coverage", "%"),
            ("response", "Response Time", "min"),
            ("waste", "Waste Efficiency", "%"),
            ("budget", "Budget Util.", "%"),
            ("health", "City Health Score", "/100"),
        ]
        for i, (key, title, unit) in enumerate(kpi_defs):
            cell = tk.Frame(frame, bg="#262e42", bd=0, relief="flat")
            cell.grid(row=0, column=i, padx=4, pady=2, sticky="nsew")
            frame.grid_columnconfigure(i, weight=1)
            tk.Label(cell, text=title, fg="#a8b2c8", bg="#262e42",
                     font=("Arial", 9)).pack(pady=(8, 0))
            val = tk.Label(cell, text="—", fg="#f0f3fa", bg="#262e42",
                           font=("Arial", 18, "bold"))
            val.pack()
            tk.Label(cell, text=unit, fg="#7c8aa6", bg="#262e42",
                     font=("Arial", 9)).pack(pady=(0, 8))
            self.kpi_labels[key] = val

    # ---------------- Notebook (tabs) -----------
    def _build_notebook(self) -> None:
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=12, pady=4)
        self.nb = nb

        self.tab_overview = tk.Frame(nb, bg="#1c2230")
        self.tab_transport = tk.Frame(nb, bg="#1c2230")
        self.tab_utilities = tk.Frame(nb, bg="#1c2230")
        self.tab_emergency = tk.Frame(nb, bg="#1c2230")
        self.tab_waste = tk.Frame(nb, bg="#1c2230")
        self.tab_resources = tk.Frame(nb, bg="#1c2230")

        nb.add(self.tab_overview, text="Overview")
        nb.add(self.tab_transport, text="Transportation")
        nb.add(self.tab_utilities, text="Utilities")
        nb.add(self.tab_emergency, text="Emergency")
        nb.add(self.tab_waste, text="Waste")
        nb.add(self.tab_resources, text="Resources (Multi-Year)")

        # Overview: time-series of City Health Score
        self.fig_overview = Figure(figsize=(8, 3.5), facecolor="#1c2230")
        self.ax_overview = self.fig_overview.add_subplot(111)
        self.canvas_overview = FigureCanvasTkAgg(self.fig_overview, master=self.tab_overview)
        self.canvas_overview.get_tk_widget().pack(fill="both", expand=True)

        # Drill-down text panes for the four operational subsystems
        self.text_transport = self._make_text(self.tab_transport)
        self.text_utilities = self._make_text(self.tab_utilities)
        self.text_emergency = self._make_text(self.tab_emergency)
        self.text_waste = self._make_text(self.tab_waste)

        # Resources: stacked area chart
        self.fig_res = Figure(figsize=(8, 4), facecolor="#1c2230")
        self.ax_res = self.fig_res.add_subplot(111)
        self.canvas_res = FigureCanvasTkAgg(self.fig_res, master=self.tab_resources)
        self.canvas_res.get_tk_widget().pack(fill="both", expand=True)
        self._res_drawn = False

        self._health_history: list[float] = []

    def _make_text(self, parent) -> tk.Text:
        t = tk.Text(parent, bg="#0f1320", fg="#f0f3fa", insertbackground="#f0f3fa",
                    font=("Consolas", 11), bd=0, padx=12, pady=10)
        t.pack(fill="both", expand=True, padx=8, pady=8)
        t.configure(state="disabled")
        return t

    # ---------------- Event panel --------------
    def _build_event_panel(self) -> None:
        panel = tk.Frame(self.root, bg="#1c2230")
        panel.pack(fill="x", padx=12, pady=(2, 12))
        tk.Label(panel, text="Event Simulation Panel — trigger cascading effects",
                 fg="#a8b2c8", bg="#1c2230", font=("Arial", 10, "bold")).pack(anchor="w", pady=(0, 4))
        row = tk.Frame(panel, bg="#1c2230")
        row.pack(fill="x")
        for name in PRESETS:
            b = tk.Button(
                row, text=name,
                command=lambda n=name: self.on_event(n),
                bg="#3a4a7a", fg="#f5f7fc", activebackground="#506194",
                activeforeground="#ffffff",
                relief="flat", padx=12, pady=6, font=("Arial", 10),
            )
            b.pack(side="left", padx=4)

        # Reset button — visually distinct (green)
        reset_btn = tk.Button(
            row, text="↻ Reset City",
            command=lambda: self.on_event("__RESET__"),
            bg="#2d6a4f", fg="#ffffff", activebackground="#40916c",
            activeforeground="#ffffff",
            relief="flat", padx=14, pady=6, font=("Arial", 10, "bold"),
        )
        reset_btn.pack(side="right", padx=4)

        self.active_events_label = tk.Label(
            panel, text="Active events: none",
            fg="#ffd60a", bg="#1c2230",
            font=("Consolas", 9, "bold"), anchor="w", justify="left",
        )
        self.active_events_label.pack(fill="x", pady=(6, 0))

        self.event_log = tk.Label(panel, text="", fg="#9fb1d6", bg="#1c2230",
                                  font=("Consolas", 9), anchor="w", justify="left")
        self.event_log.pack(fill="x", pady=(2, 0))

    # ---------------- Update API --------------
    def update_kpis(self, kpis) -> None:
        if self._closed:
            return
        self.kpi_labels["commute"].config(text=f"{kpis.avg_commute_min:.2f}")
        self.kpi_labels["coverage"].config(text=f"{kpis.infra_coverage_pct:.1f}")
        self.kpi_labels["response"].config(text=f"{kpis.avg_response_min:.2f}")
        self.kpi_labels["waste"].config(text=f"{kpis.waste_efficiency_pct:.1f}")
        self.kpi_labels["budget"].config(text=f"{kpis.budget_utilization_pct:.1f}")
        self.kpi_labels["health"].config(text=f"{kpis.city_health_score:.1f}")

        self._health_history.append(kpis.city_health_score)
        if len(self._health_history) > 200:
            self._health_history = self._health_history[-200:]
        self._redraw_overview()

    def _redraw_overview(self) -> None:
        ax = self.ax_overview
        ax.clear()
        ax.set_facecolor("#0f1320")
        ax.plot(self._health_history, color="#5ac8fa", linewidth=2)
        ax.set_ylim(0, 100)
        ax.set_title("City Health Score over time", color="#e8eef9")
        ax.set_xlabel("tick", color="#9fb1d6")
        ax.set_ylabel("score", color="#9fb1d6")
        ax.tick_params(colors="#9fb1d6")
        for spine in ax.spines.values():
            spine.set_color("#3a4a7a")
        self.fig_overview.tight_layout()
        self.canvas_overview.draw_idle()

    def update_drilldowns(self, transport, utilities, emergency, waste) -> None:
        if self._closed:
            return
        self._set_text(self.text_transport, self._format_block(
            "TRANSPORTATION  (Dijkstra + Bin Packing)", transport.drilldown(),
            extra=[
                "Dijkstra is computed live for every car and bus.",
                f"Bus fleet sizing: greedy FFD = {transport.greedy_buses} buses,",
                f"DP-optimal = {transport.optimal_buses} buses.",
                "Road closures trigger Dijkstra recomputation immediately.",
            ]))
        self._set_text(self.text_utilities, self._format_block(
            "UTILITIES  (Prim's + Kruskal's MST)", utilities.drilldown(),
            extra=[
                "Both MSTs run on the same utility graph;",
                "their costs MUST match (correctness check).",
                "Power=red, Water=blue, Fiber=green on the map.",
            ]))
        self._set_text(self.text_emergency, self._format_block(
            "EMERGENCY  (Dijkstra + Greedy nearest-unit)", emergency.drilldown(),
            extra=[
                "Each new incident invokes Dijkstra from every idle unit,",
                "then a greedy nearest-unit dispatcher picks the responder.",
            ]))
        self._set_text(self.text_waste, self._format_block(
            "WASTE  (Dijkstra + Bin Packing)", waste.drilldown(),
            extra=[
                "Greedy FFD picks daily truck count in real time.",
                "DP-optimal value is the overnight benchmark.",
                "Routes between depot and districts are Dijkstra paths.",
            ]))

    def _format_block(self, title: str, data: dict, extra=None) -> str:
        lines = [title, "=" * len(title), ""]
        for k, v in data.items():
            lines.append(f"  {k:<22}: {v}")
        if extra:
            lines.append("")
            lines.extend(extra)
        return "\n".join(lines)

    def _set_text(self, widget: tk.Text, content: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def update_resources_chart(self, resources) -> None:
        if self._closed or self._res_drawn:
            return
        years, dp_y, base_y = resources.stacked_data()
        ax = self.ax_res
        ax.clear()
        ax.set_facecolor("#0f1320")
        depts = list(dp_y.keys())
        # DP-optimal stacked
        bottoms = [0.0] * len(years)
        colors = ["#5ac8fa", "#ffd60a", "#ff9f0a", "#34c759", "#bf5af2"]
        for d, c in zip(depts, colors):
            ax.fill_between(years, bottoms,
                            [b + v for b, v in zip(bottoms, dp_y[d])],
                            label=f"{d} (DP)", color=c, alpha=0.8)
            bottoms = [b + v for b, v in zip(bottoms, dp_y[d])]

        # Equal-split baseline as dashed line at total spend per year
        baseline_total = [sum(year.values()) for year in resources.baseline]
        ax.plot(years, baseline_total, "w--", linewidth=2, label="Equal-split baseline")

        # KPI improvement curve overlay (right axis)
        ax2 = ax.twinx()
        curve = resources.projected_kpi_curve()
        ax2.plot(years, curve, "o-", color="#ff453a", linewidth=2, label="Cum. KPI value")
        ax2.tick_params(colors="#ff453a")
        ax2.set_ylabel("Cumulative KPI value", color="#ff453a")
        for spine in ax2.spines.values():
            spine.set_color("#3a4a7a")

        ax.set_title("Multi-year Investment Plan (3D Knapsack): DP vs equal-split", color="#e8eef9")
        ax.set_xlabel("Year", color="#9fb1d6")
        ax.set_ylabel("Spend per dept", color="#9fb1d6")
        ax.tick_params(colors="#9fb1d6")
        for spine in ax.spines.values():
            spine.set_color("#3a4a7a")
        ax.legend(loc="upper left", facecolor="#1c2230", edgecolor="#3a4a7a", labelcolor="#e8eef9", fontsize=8)
        self.fig_res.tight_layout()
        self.canvas_res.draw_idle()
        self._res_drawn = True

    def log_event(self, name: str) -> None:
        old = self.event_log.cget("text")
        new = f"▸ {name}"
        # keep last 3 lines
        lines = (old + "\n" + new).strip().splitlines()[-3:]
        self.event_log.config(text="\n".join(lines))

    def update_active_events(self, active) -> None:
        if self._closed:
            return
        if not active:
            self.active_events_label.config(text="Active events: none — city operating normally",
                                            fg="#90c290")
        else:
            parts = [f"{ev.name} ({remaining}t)" for ev, remaining in active]
            self.active_events_label.config(text="Active events: " + ", ".join(parts),
                                            fg="#ffd60a")

    def focus_subsystem(self, key: str) -> None:
        mapping = {
            "transport": self.tab_transport,
            "utilities": self.tab_utilities,
            "emergency": self.tab_emergency,
            "waste": self.tab_waste,
            "resources": self.tab_resources,
        }
        if key in mapping:
            self.nb.select(mapping[key])
            self.root.lift()

    def pump(self) -> bool:
        """Run one Tk update cycle. Returns False if window closed."""
        if self._closed:
            return False
        try:
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            self._closed = True
            return False
        return not self._closed

    def _handle_close(self) -> None:
        self._closed = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        self.on_close()
