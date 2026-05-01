"""Bin Packing — DP-optimal and greedy variants.

Used by Transportation (bus fleet sizing for passenger demand per route) and
Waste Management (truck fleet sizing for daily volume).

We supply both a DP-style optimal packer (small input) and First-Fit-Decreasing
greedy. The simulator runs greedy in real-time and DP overnight, then compares
fleet sizes — exactly as the spec describes.
"""
from __future__ import annotations
from typing import List, Tuple


def first_fit_decreasing(items: List[float], capacity: float) -> List[List[float]]:
    """Greedy FFD bin packing. O(n^2). Strong real-world heuristic."""
    bins: List[List[float]] = []
    bin_loads: List[float] = []
    for item in sorted(items, reverse=True):
        placed = False
        for i, load in enumerate(bin_loads):
            if load + item <= capacity:
                bins[i].append(item)
                bin_loads[i] += item
                placed = True
                break
        if not placed:
            bins.append([item])
            bin_loads.append(item)
    return bins


def best_fit_decreasing(items: List[float], capacity: float) -> List[List[float]]:
    """Greedy BFD — usually matches or beats FFD slightly."""
    bins: List[List[float]] = []
    bin_loads: List[float] = []
    for item in sorted(items, reverse=True):
        best_i = -1
        best_slack = capacity + 1
        for i, load in enumerate(bin_loads):
            slack = capacity - load - item
            if 0 <= slack < best_slack:
                best_slack = slack
                best_i = i
        if best_i == -1:
            bins.append([item])
            bin_loads.append(item)
        else:
            bins[best_i].append(item)
            bin_loads[best_i] += item
    return bins


def dp_optimal_bin_count(items: List[int], capacity: int) -> int:
    """DP for the *minimum number of bins* — exact only for small instances.

    Uses bitmask DP over subsets when n <= 16. Falls back to BFD otherwise so
    the simulator never stalls.
    """
    n = len(items)
    if n == 0:
        return 0
    if any(x > capacity for x in items):
        # infeasible at this capacity — caller should bump truck size
        return len(best_fit_decreasing([float(x) for x in items], float(capacity)))
    if n > 16:
        return len(best_fit_decreasing([float(x) for x in items], float(capacity)))

    full = 1 << n
    # sum_mask[m] = total weight of subset m
    sum_mask = [0] * full
    for m in range(full):
        s = 0
        mm = m
        while mm:
            i = (mm & -mm).bit_length() - 1
            s += items[i]
            mm &= mm - 1
        sum_mask[m] = s

    # valid[m] = True if all items in m fit in one bin
    valid = [s <= capacity for s in sum_mask]

    INF = n + 1
    dp = [INF] * full
    dp[0] = 0
    for m in range(1, full):
        sub = m
        while sub > 0:
            if valid[sub]:
                rest = m ^ sub
                if dp[rest] + 1 < dp[m]:
                    dp[m] = dp[rest] + 1
            sub = (sub - 1) & m
    return dp[full - 1]


def fleet_comparison(items: List[float], capacity: float) -> Tuple[int, int]:
    """Return (greedy_bins, dp_optimal_bins) for the dashboard comparison."""
    greedy = len(first_fit_decreasing(items, capacity))
    int_items = [int(round(x)) for x in items]
    optimal = dp_optimal_bin_count(int_items, int(capacity))
    return greedy, max(optimal, 1) if int_items else (greedy, 0)
