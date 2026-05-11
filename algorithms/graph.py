"""Lightweight graph utilities shared by every algorithm.

We intentionally implement our own structures instead of leaning on networkx for
the hot path so the algorithms stay readable and self-contained.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Iterable, Hashable


Node = Hashable


@dataclass
class Edge:
    u: Node
    v: Node
    weight: float
    # Capacity helper used by transportation / waste planners.
    capacity: float = 0.0
    # An edge can be flagged closed by the event bus; algorithms must skip it.
    closed: bool = False

    def other(self, n: Node) -> Node:
        """Returns the opposite end of the edge given one node.
        
        Time Complexity: O(1).
        """
        return self.v if n == self.u else self.u


@dataclass
class Graph:
    """Undirected weighted graph with adjacency list."""
    nodes: Dict[Node, Tuple[float, float]] = field(default_factory=dict)  # node -> (x, y)
    edges: List[Edge] = field(default_factory=list)
    adj: Dict[Node, List[int]] = field(default_factory=dict)  # node -> list of edge indices

    def add_node(self, n: Node, pos: Tuple[float, float]) -> None:
        """Adds a node to the graph with its spatial coordinates.
        
        Time Complexity: O(1) amortized dictionary insertion.
        """
        self.nodes[n] = pos
        self.adj.setdefault(n, [])

    def add_edge(self, u: Node, v: Node, weight: float, capacity: float = 0.0) -> int:
        """Creates an undirected edge between two nodes and updates their adjacency lists.
        
        Time Complexity: O(1) amortized list append.
        
        Returns:
            int: The index of the newly created edge in self.edges.
        """
        idx = len(self.edges)
        self.edges.append(Edge(u, v, weight, capacity))
        self.adj.setdefault(u, []).append(idx)
        self.adj.setdefault(v, []).append(idx)
        return idx

    def neighbors(self, n: Node) -> Iterable[Tuple[Node, Edge, int]]:
        """Yields (neighbor_node, edge_object, edge_index) for all open edges connected to node n.
        
        Time Complexity: O(D) where D is the degree (number of incident edges) of node n.
        """
        for idx in self.adj.get(n, []):
            e = self.edges[idx]
            if e.closed:
                continue
            yield e.other(n), e, idx

    def node_count(self) -> int:
        """Time Complexity: O(1)."""
        return len(self.nodes)

    def edge_count(self) -> int:
        """Time Complexity: O(1)."""
        return len(self.edges)
