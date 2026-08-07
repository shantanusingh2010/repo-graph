import networkx as nx

from graph.schema import Edge, Node


class GraphStore:
    def __init__(self):
        self._g = nx.MultiDiGraph()

    def add_node(self, node: Node) -> None:
        self._g.add_node(node.id, **{
            "type": node.type.value,
            "name": node.name,
            "file_path": node.file_path,
            "line_start": node.line_start,
            "line_end": node.line_end,
            "metadata": node.metadata,
        })

    def add_edge(self, edge: Edge) -> None:
        if edge.source not in self._g or edge.target not in self._g:
            # skip edges pointing to nodes we couldn't resolve (e.g. external imports)
            return
        self._g.add_edge(edge.source, edge.target, key=edge.type.value, **{
            "type": edge.type.value,
            "confidence": edge.confidence,
            "source_method": edge.source_method,
            "metadata": edge.metadata,
        })

    def has_node(self, node_id: str) -> bool:
        return node_id in self._g

    def node_count(self) -> int:
        return self._g.number_of_nodes()

    def edge_count(self) -> int:
        return self._g.number_of_edges()

    def neighbors(self, node_id: str, hops: int = 1) -> set[str]:
        """Undirected-style: nodes reachable within `hops` steps, either direction."""
        if node_id not in self._g:
            return set()
        undirected = self._g.to_undirected(as_view=True)
        lengths = nx.single_source_shortest_path_length(undirected, node_id, cutoff=hops)
        result = set(lengths.keys())
        result.discard(node_id)
        return result

    def out_edges(self, node_id: str, edge_type: str | None = None) -> list[tuple[str, str, dict]]:
        if node_id not in self._g:
            return []
        edges = self._g.out_edges(node_id, data=True)
        if edge_type:
            edges = [(u, v, d) for u, v, d in edges if d.get("type") == edge_type]
        return list(edges)

    def in_edges(self, node_id: str, edge_type: str | None = None) -> list[tuple[str, str, dict]]:
        if node_id not in self._g:
            return []
        edges = self._g.in_edges(node_id, data=True)
        if edge_type:
            edges = [(u, v, d) for u, v, d in edges if d.get("type") == edge_type]
        return list(edges)

    def get_node(self, node_id: str) -> dict | None:
        if node_id not in self._g:
            return None
        return dict(self._g.nodes[node_id])

    @property
    def raw(self) -> nx.MultiDiGraph:
        """Escape hatch for advanced queries in query/api.py."""
        return self._g