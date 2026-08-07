"""Extract Node objects (file, class, function) from a parsed Python AST."""
from pathlib import Path

from tree_sitter import Tree

from graph.schema import Edge, EdgeType, Node, NodeType
from parsing.ts_parser import node_text


def _make_id(*parts: str) -> str:
    return "::".join(parts)


def extract_definitions(tree: Tree, source: str, rel_path: str) -> tuple[list[Node], list[Edge]]:
    """
    Walk the AST and produce Node objects for:
      - the file itself
      - top-level and nested class definitions
      - top-level, nested, and method function definitions

    Also produces `contains` Edge objects for the structural parent-child
    relationship (file->class, file->function, class->method, func->nested func),
    since without these a class/file is graph-disconnected from its own
    members except via calls/imports/inherits edges.

    Node id scheme: "path/to/file.py" for the file,
                     "path/to/file.py::ClassName" for a class,
                     "path/to/file.py::ClassName::method_name" for a method,
                     "path/to/file.py::function_name" for a top-level function.
    """
    nodes: list[Node] = []
    edges: list[Edge] = []

    file_id = rel_path
    nodes.append(Node(
        id=file_id,
        type=NodeType.FILE,
        name=Path(rel_path).name,
        file_path=rel_path,
        line_start=0,
        line_end=source.count("\n") + 1,
    ))

    def parent_id(scope_parts: list[str]) -> str:
        return _make_id(file_id, *scope_parts) if scope_parts else file_id

    def visit(ts_node, scope_parts: list[str]):
        for child in ts_node.children:
            if child.type == "class_definition":
                name_node = child.child_by_field_name("name")
                if name_node is None:
                    continue
                class_name = node_text(name_node, source)
                class_id = _make_id(file_id, *scope_parts, class_name)
                nodes.append(Node(
                    id=class_id,
                    type=NodeType.CLASS,
                    name=class_name,
                    file_path=rel_path,
                    line_start=child.start_point[0] + 1,
                    line_end=child.end_point[0] + 1,
                ))
                edges.append(Edge(source=parent_id(scope_parts), target=class_id, type=EdgeType.CONTAINS))
                # recurse into the class body with updated scope, to catch methods
                visit(child, scope_parts + [class_name])

            elif child.type == "function_definition":
                name_node = child.child_by_field_name("name")
                if name_node is None:
                    continue
                func_name = node_text(name_node, source)
                func_id = _make_id(file_id, *scope_parts, func_name)
                nodes.append(Node(
                    id=func_id,
                    type=NodeType.FUNCTION,
                    name=func_name,
                    file_path=rel_path,
                    line_start=child.start_point[0] + 1,
                    line_end=child.end_point[0] + 1,
                    metadata={"is_method": bool(scope_parts)},
                ))
                edges.append(Edge(source=parent_id(scope_parts), target=func_id, type=EdgeType.CONTAINS))
                # recurse to catch nested/inner functions (but not into class scope twice)
                visit(child, scope_parts + [func_name])

            else:
                # keep walking down for defs nested inside if/try/etc at module level
                visit(child, scope_parts)

    visit(tree.root_node, [])
    return nodes, edges