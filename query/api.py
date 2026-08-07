from graph.store import GraphStore


def get_context(store: GraphStore, node_id: str, hops: int = 2) -> dict:
    """Return the node itself plus everything within `hops` graph steps,
    with the specific relationships that connect them."""
    if not store.has_node(node_id):
        return {"error": f"node not found: {node_id}"}

    neighbor_ids = store.neighbors(node_id, hops=hops)
    neighbors = []
    for nid in neighbor_ids:
        data = store.get_node(nid)
        neighbors.append({"id": nid, "type": data["type"], "name": data["name"]})

    relationships = []
    all_ids = neighbor_ids | {node_id}
    for nid in all_ids:
        for u, v, d in store.out_edges(nid):
            if u in all_ids and v in all_ids:
                relationships.append({
                    "source": u, "target": v, "type": d["type"], "confidence": d["confidence"],
                })

    return {
        "node": {"id": node_id, **{k: v for k, v in store.get_node(node_id).items() if k != "metadata"}},
        "neighbors": sorted(neighbors, key=lambda n: n["id"]),
        "relationships": relationships,
    }


def find_callers(store: GraphStore, node_id: str) -> list[dict]:
    """Everything that calls this node (direct callers only)."""
    edges = store.in_edges(node_id, edge_type="calls")
    return [{"caller": u, "confidence": d["confidence"]} for u, v, d in edges]


def find_importers(store: GraphStore, file_id: str) -> list[dict]:
    """Every file that imports this file."""
    edges = store.in_edges(file_id, edge_type="imports")
    return [{"importer": u} for u, v, d in edges]


def blast_radius(store: GraphStore, node_id: str, hops: int = 3) -> dict:
    """Everything potentially affected by changing this node, grouped by
    relationship distance. Best-effort v0: reuses get_context but separates
    direct (1-hop) impact from wider (2+ hop) impact for a rough priority signal."""
    if not store.has_node(node_id):
        return {"error": f"node not found: {node_id}"}

    direct = store.neighbors(node_id, hops=1)
    wider = store.neighbors(node_id, hops=hops) - direct - {node_id}

    def describe(ids):
        out = []
        for nid in ids:
            data = store.get_node(nid)
            out.append({"id": nid, "type": data["type"], "name": data["name"]})
        return sorted(out, key=lambda n: n["id"])

    return {
        "node": node_id,
        "direct_impact": describe(direct),
        "wider_impact": describe(wider),
        "total_affected": len(direct) + len(wider),
    }
