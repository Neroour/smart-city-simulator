"""Kruskal's Minimum Spanning Tree using union-find.

Used alongside Prim's so the simulator can verify both produce equal MST cost
(a correctness check, as the spec asks).
"""
from __future__ import annotations
from typing import List, Tuple
from .graph import Graph


class _DSU:
    def __init__(self, items):
        self.parent = {x: x for x in items}
        self.rank = {x: 0 for x in items}

    def find(self, x):
        """Finds the root representative of the set containing x.
        
        Uses path compression to flatten the tree structure.
        Time Complexity: O(α(V)) where α is the inverse Ackermann function (effectively O(1)).
        """
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]  # path compression
            x = self.parent[x]
        return x

    def union(self, a, b) -> bool:
        """Unites the sets containing a and b using rank-based merging.
        
        Time Complexity: O(α(V)) amortized.
        Returns True if a successful merge happened, False if they were already in the same set.
        """
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


def kruskal_mst(graph: Graph) -> Tuple[List[int], float]:
    """Computes the Minimum Spanning Tree using Kruskal's algorithm and a Disjoint Set Union.
    
    Time Complexity: O(E log E) dominated by sorting the edges.
    
    Returns:
        (edge_indices_in_MST, total_cost): The edge IDs included in the MST and their combined weight.
    """
    dsu = _DSU(graph.nodes.keys())
    sorted_edges = sorted(
        (i for i in range(graph.edge_count()) if not graph.edges[i].closed),
        key=lambda i: graph.edges[i].weight,
    )
    mst_edges: List[int] = []
    total = 0.0
    for idx in sorted_edges:
        e = graph.edges[idx]
        if dsu.union(e.u, e.v):
            mst_edges.append(idx)
            total += e.weight
            if len(mst_edges) == graph.node_count() - 1:
                break
    return mst_edges, total
