"""Greedy heuristics used across the simulator.

These complement the bin-packing greedy in `bin_packing.py`:
 - emergency dispatch: nearest-unit-first
 - traffic-light timing: longest-queue-first

Greedy choices are made on the fly each tick; their results are immediately
visible on the map and dashboard.
"""
from __future__ import annotations
from typing import Dict, List, Tuple, Hashable

Node = Hashable


def nearest_unit_dispatch(
    incident_node: Node,
    units: Dict[str, Node],
    distances_from_units: Dict[str, Dict[Node, float]],
) -> Tuple[str | None, float]:
    """Pick the closest available unit to an incident. Greedy by shortest distance.
    
    Time Complexity: O(U) where U is the number of available units. Assumes distance 
    lookups from `distances_from_units` dictionary take O(1) amortized.
    """
    best_unit = None
    best_dist = float("inf")
    for unit, _ in units.items():
        d = distances_from_units.get(unit, {}).get(incident_node, float("inf"))
        if d < best_dist:
            best_dist = d
            best_unit = unit
    return best_unit, best_dist


def longest_queue_first(queues: Dict[Node, int], k: int) -> List[Node]:
    """Return the k intersections with longest waiting queues (greedy priority).
    
    Time Complexity: O(Q log Q) where Q is the number of nodes in the queues dictionary, 
    due to sorting.
    """
    return [n for n, _ in sorted(queues.items(), key=lambda kv: -kv[1])[:k]]
