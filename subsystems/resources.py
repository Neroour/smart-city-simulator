"""Resource Allocation subsystem.

Algorithms used:
 - Multi-dimensional DP + 0/1 Knapsack: multi-year budget allocation across
   5 departments with three resource constraints (budget, personnel, equipment).
 - Compares DP-optimal plan against an equal-split baseline (for the
   stacked-area-chart deliverable).
"""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import Dict, List

from algorithms.dp_knapsack import Investment, multi_year_dp


DEPARTMENTS = ["Transport", "Utilities", "Emergency", "Waste", "Admin"]


@dataclass
class ResourcesSubsystem:
    rng: random.Random
    yearly_budget: int = 100
    yearly_personnel: int = 60      # staff-hour cap per year
    yearly_equipment: int = 40      # equipment-unit cap per year
    years: int = 5
    plan: List[Dict[str, float]] = field(default_factory=list)
    baseline: List[Dict[str, float]] = field(default_factory=list)
    plan_value: float = 0.0
    utilization: float = 0.0

    def __post_init__(self) -> None:
        candidates_by_year: List[List[Investment]] = []
        for y in range(self.years):
            year_items: List[Investment] = []
            for dept in DEPARTMENTS:
                # 3 candidate investments per dept per year, each consuming
                # budget, personnel, AND equipment (multi-dimensional).
                for _ in range(3):
                    cost = self.rng.randint(10, 35)
                    personnel = self.rng.randint(5, 20)
                    equipment = self.rng.randint(3, 15)
                    val = round(self.rng.uniform(8, 30), 2)
                    roi = round(self.rng.uniform(0.85, 0.97), 3)  # cost discount factor
                    year_items.append(Investment(dept, cost, personnel, equipment, val, roi))
            candidates_by_year.append(year_items)
        self.plan_value, self.plan = multi_year_dp(
            self.yearly_budget, self.yearly_personnel, self.yearly_equipment,
            self.years, candidates_by_year,
        )
        # Equal-split baseline: divide budget evenly across departments,
        # no DP optimization.
        equal = self.yearly_budget / len(DEPARTMENTS)
        self.baseline = [
            {d: equal for d in DEPARTMENTS} for _ in range(self.years)
        ]
        # initial utilization = sum(spend year 0) / budget
        spent0 = sum(self.plan[0].values()) if self.plan else 0.0
        self.utilization = 100.0 * spent0 / max(self.yearly_budget, 1)

    def tick(self) -> None:
        """Gradually adjusts the UI utilization metric toward the DP plan's average.
        
        Time Complexity: O(Y) where Y is the number of years in the plan.
        """
        # Slowly drift utilization towards the plan's avg utilization
        if not self.plan:
            return
        avg = sum(sum(p.values()) for p in self.plan) / max(len(self.plan), 1)
        target = 100.0 * avg / max(self.yearly_budget, 1)
        self.utilization = 0.95 * self.utilization + 0.05 * target

    def stacked_data(self):
        """Returns structured data arrays for the Matplotlib stacked area chart.

        Shape: x = years (1..N), y = dict[dept] -> list of yearly spend.
        
        Time Complexity: O(Y * D) where Y is years and D is departments.
        """
        years = list(range(1, self.years + 1))
        dp_y = {d: [year.get(d, 0.0) for year in self.plan] for d in DEPARTMENTS}
        base_y = {d: [year.get(d, 0.0) for year in self.baseline] for d in DEPARTMENTS}
        return years, dp_y, base_y

    def projected_kpi_curve(self) -> List[float]:
        """Calculates cumulative projected KPI improvement per year for the curve overlay.
        
        Time Complexity: O(Y) where Y is the number of years.
        """
        cum = 0.0
        curve = []
        # Re-use plan_value distributed proportionally to each year's spend
        per_year = []
        total_spend = sum(sum(p.values()) for p in self.plan) or 1
        for p in self.plan:
            per_year.append(self.plan_value * sum(p.values()) / total_spend)
        for v in per_year:
            cum += v
            curve.append(cum)
        return curve

    def drilldown(self) -> dict:
        return {
            "plan_value": round(self.plan_value, 2),
            "utilization_pct": round(self.utilization, 1),
            "years": self.years,
            "yearly_budget": self.yearly_budget,
            "yearly_personnel": self.yearly_personnel,
            "yearly_equipment": self.yearly_equipment,
            "knapsack_dimensions": "budget × personnel × equipment (3D)",
        }

    def on_event(self, event) -> None:
        # resource allocation is set yearly — events don't perturb it intra-tick
        pass

    def on_event_expire(self, event) -> None:
        pass

    def reset(self) -> None:
        pass
