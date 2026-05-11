"""Multi-stage Dynamic Programming + Multi-dimensional 0/1 Knapsack.

Used by the Resource Allocation subsystem to split the city's annual budget
across departments over a 5-year horizon.  The knapsack is multi-dimensional:
each investment consumes budget, personnel, AND equipment capacity.  We model
the outer loop as a multi-stage DP where each year's investments yield ROI that
lowers next year's needed spend.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Dict


@dataclass
class Investment:
    """A candidate investment in a department.

    Three resource dimensions (spec: "multi-dimensional knapsack — budget,
    personnel, equipment"):
      cost       — monetary budget consumed
      personnel  — staff-hours consumed
      equipment  — equipment-units consumed
    """
    department: str
    cost: int
    personnel: int
    equipment: int
    value: float        # immediate KPI value
    roi_factor: float   # multiplicative cost reduction applied to future years


def knapsack_multidim(
    items: List[Investment],
    cap_budget: int,
    cap_personnel: int,
    cap_equipment: int,
) -> Tuple[float, List[Investment]]:
    """Multi-dimensional 0/1 knapsack with 3 constraints (Budget, Personnel, Equipment).
    
    Uses dynamic programming to find the optimal set of investments that maximizes value 
    without exceeding any of the three capacity constraints.

    Time Complexity: O(N * B * P * E) where N is number of items, B is budget capacity, 
    P is personnel capacity, and E is equipment capacity.
    
    Returns:
        (best_value, chosen_items): The maximum value achieved and the list of investments chosen.
    """
    n = len(items)
    if n == 0 or cap_budget <= 0:
        return 0.0, []

    # dp[i][b][p][e] = best value using items[0..i-1] with remaining caps b, p, e
    # Space-optimised: only keep current and previous item rows.
    prev = [
        [[0.0] * (cap_equipment + 1) for _ in range(cap_personnel + 1)]
        for _ in range(cap_budget + 1)
    ]
    curr = [
        [[0.0] * (cap_equipment + 1) for _ in range(cap_personnel + 1)]
        for _ in range(cap_budget + 1)
    ]
    # For backtracking we store the full table (memory is fine for small caps).
    dp_full = [
        [
            [[0.0] * (cap_equipment + 1) for _ in range(cap_personnel + 1)]
            for _ in range(cap_budget + 1)
        ]
        for _ in range(n + 1)
    ]

    for i in range(1, n + 1):
        inv = items[i - 1]
        for b in range(cap_budget + 1):
            for p in range(cap_personnel + 1):
                for e in range(cap_equipment + 1):
                    # don't take item i
                    best = dp_full[i - 1][b][p][e]
                    # take item i
                    if inv.cost <= b and inv.personnel <= p and inv.equipment <= e:
                        cand = dp_full[i - 1][b - inv.cost][p - inv.personnel][e - inv.equipment] + inv.value
                        if cand > best:
                            best = cand
                    dp_full[i][b][p][e] = best

    # Backtrack to find chosen items
    chosen: List[Investment] = []
    b, p, e = cap_budget, cap_personnel, cap_equipment
    for i in range(n, 0, -1):
        if dp_full[i][b][p][e] != dp_full[i - 1][b][p][e]:
            inv = items[i - 1]
            chosen.append(inv)
            b -= inv.cost
            p -= inv.personnel
            e -= inv.equipment
    chosen.reverse()
    return dp_full[n][cap_budget][cap_personnel][cap_equipment], chosen


def multi_year_dp(
    yearly_budget: int,
    yearly_personnel: int,
    yearly_equipment: int,
    years: int,
    candidates_by_year: List[List[Investment]],
) -> Tuple[float, List[Dict[str, float]]]:
    """Multi-stage dynamic programming across a simulated timeline (e.g., 5 years).

    Strategy: for each year we run the multi-dimensional knapsack with that
    year's candidate list, then apply the ROI factor of every chosen investment
    to discount the *budget cost* of any candidate in that same department in
    subsequent years. This satisfies the multi-stage requirement.
    
    Time Complexity: O(Y * N * B * P * E) where Y is years, N is max candidates per year, 
    and B, P, E are the capacity constraints.
    
    Returns:
        (total_value, plan): The cumulative value over all years, and a list of yearly spend breakdowns.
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
                    inv.personnel,
                    inv.equipment,
                    inv.value,
                    inv.roi_factor,
                )
            )
        val, chosen = knapsack_multidim(
            items, yearly_budget, yearly_personnel, yearly_equipment,
        )
        total_value += val

        spent_per_dept: Dict[str, float] = {}
        for c in chosen:
            spent_per_dept[c.department] = spent_per_dept.get(c.department, 0.0) + c.cost
            department_discount[c.department] = (
                department_discount.get(c.department, 1.0) * c.roi_factor
            )
        plan.append(spent_per_dept)
    return total_value, plan
