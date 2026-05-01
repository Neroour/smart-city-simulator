"""Dijkstra's shortest-path algorithm.

Used by THREE subsystems simultaneously:
 - Transportation (traffic + transit routing using live traffic weights)
 - Emergency Services (dispatch units along fastest route)
 - Waste Management (garbage truck routing)

When a road closure event fires, every Dijkstra graph re-computes affected
shortest paths.
"""
from __future__ import annotations
import heapq
from typing import Dict, Tuple, List
from .graph import Graph, Node


def dijkstra(graph: Graph, source: Node) -> Tuple[Dict[Node, float], Dict[Node, Node | None]]:
    """Return (distances, predecessors) from source. O((V+E) log V)."""
    dist: Dict[Node, float] = {n: float("inf") for n in graph.nodes}
    prev: Dict[Node, Node | None] = {n: None for n in graph.nodes}
    dist[source] = 0.0
    pq: list[tuple[float, Node]] = [(0.0, source)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for nbr, edge, _ in graph.neighbors(u):
            nd = d + edge.weight
            if nd < dist[nbr]:
                dist[nbr] = nd
                prev[nbr] = u
                heapq.heappush(pq, (nd, nbr))
    return dist, prev


def reconstruct_path(prev: Dict[Node, Node | None], target: Node) -> List[Node]:
    """Walk predecessors back to the source."""
    path: List[Node] = []
    cur = target
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    return path if len(path) > 1 or path == [target] else []
