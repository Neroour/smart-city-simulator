"""Multi-stage Dynamic Programming + 0/1 Knapsack.

Used by the Resource Allocation subsystem to split the city's annual budget
across departments over a 5-year horizon. We model it as a multi-stage DP where
each year's investments yield ROI that lowers next year's needed spend.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Dict


@dataclass
class Investment:
    """A candidate investment in a department."""
    department: str
    cost: int
    value: float        # immediate KPI value
    roi_factor: float   # multiplicative cost reduction applied to future years


def knapsack_01(items: List[Investment], capacity: int) -> Tuple[float, List[Investment]]:
    """Classic 0/1 knapsack. O(n * capacity).

    Returns (best_value, chosen_items).
    """
    n = len(items)
    if n == 0 or capacity <= 0:
        return 0.0, []
    dp = [[0.0] * (capacity + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        cost = items[i - 1].cost
        val = items[i - 1].value
        for c in range(capacity + 1):
            dp[i][c] = dp[i - 1][c]
            if cost <= c and dp[i - 1][c - cost] + val > dp[i][c]:
                dp[i][c] = dp[i - 1][c - cost] + val
    # backtrack
    chosen: List[Investment] = []
    c = capacity
    for i in range(n, 0, -1):
        if dp[i][c] != dp[i - 1][c]:
            chosen.append(items[i - 1])
            c -= items[i - 1].cost
    chosen.reverse()
    return dp[n][capacity], chosen


def multi_year_dp(
    yearly_budget: int,
    years: int,
    candidates_by_year: List[List[Investment]],
) -> Tuple[float, List[Dict[str, float]]]:
    """Multi-stage DP across `years` years.

    Strategy: for each year we run knapsack with that year's candidate list, then
    apply the ROI factor of every chosen investment to discount the cost of any
    candidate in that same department in subsequent years. This is the multi-
    stage extension the spec calls for ("infrastructure built in Year 1 reduces
    costs in Years 2-5").
    """
    plan: List[Dict[str, float]] = []
    total_value = 0.0
    department_discount: Dict[str, float] = {}

    for year in range(years):
        items = []
        for inv in candidates_by_year[year]:
            disc = department_discount.get(inv.department, 1.0)
            items.append(
                Investment(
                    inv.department,
                    max(1, int(round(inv.cost * disc))),
                    inv.value,
                    inv.roi_factor,
                )
            )
        val, chosen = knapsack_01(items, yearly_budget)
        total_value += val

        spent_per_dept: Dict[str, float] = {}
        for c in chosen:
            spent_per_dept[c.department] = spent_per_dept.get(c.department, 0.0) + c.cost
            department_discount[c.department] = (
                department_discount.get(c.department, 1.0) * c.roi_factor
            )
        plan.append(spent_per_dept)
    return total_value, plan
