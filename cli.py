"""CLI entry point.

Usage:
    python cli.py build <repo_path>              # build and print summary
    python cli.py context <repo_path> <node_id>  # get_context around a node
    python cli.py blast <repo_path> <node_id>    # blast radius of a node
    python cli.py list <repo_path>                # list all node ids
"""
import json
import sys

from graph.builder import build_graph
from query.api import blast_radius, get_context


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1]
    repo_path = sys.argv[2]

    store = build_graph(repo_path)

    if command == "build":
        print(f"nodes: {store.node_count()}")
        print(f"edges: {store.edge_count()}")

    elif command == "list":
        for node_id in sorted(store.raw.nodes):
            data = store.get_node(node_id)
            print(f"{data['type']:10s} {node_id}")

    elif command == "context":
        if len(sys.argv) < 4:
            print("usage: python cli.py context <repo_path> <node_id>")
            sys.exit(1)
        result = get_context(store, sys.argv[3], hops=2)
        print(json.dumps(result, indent=2))

    elif command == "blast":
        if len(sys.argv) < 4:
            print("usage: python cli.py blast <repo_path> <node_id>")
            sys.exit(1)
        result = blast_radius(store, sys.argv[3])
        print(json.dumps(result, indent=2))

    else:
        print(f"unknown command: {command}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
