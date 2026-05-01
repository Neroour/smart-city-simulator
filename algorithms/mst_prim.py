"""Prim's Minimum Spanning Tree.

Used by the Utility Infrastructure subsystem to lay power, water, and fiber
networks at minimum total cost.
"""
from __future__ import annotations
import heapq
from typing import List, Tuple
from .graph import Graph, Node


def prim_mst(graph: Graph, start: Node | None = None) -> Tuple[List[int], float]:
    """Return (edge_indices_in_MST, total_cost). O((V+E) log V)."""
    if not graph.nodes:
        return [], 0.0
    start = start if start is not None else next(iter(graph.nodes))
    in_tree = {start}
    pq: list[tuple[float, int, Node]] = []  # (weight, edge_idx, target_node)

    for nbr, edge, idx in graph.neighbors(start):
        heapq.heappush(pq, (edge.weight, idx, nbr))

    mst_edges: List[int] = []
    total = 0.0
    while pq and len(in_tree) < graph.node_count():
        w, idx, target = heapq.heappop(pq)
        if target in in_tree:
            continue
        in_tree.add(target)
        mst_edges.append(idx)
        total += w
        for nbr, edge, e_idx in graph.neighbors(target):
            if nbr not in in_tree:
                heapq.heappush(pq, (edge.weight, e_idx, nbr))
    return mst_edges, total
