from tree_sitter import Tree

from graph.schema import Edge, EdgeType
from parsing.ts_parser import node_text


def _enclosing_function_id(rel_path: str, scope_parts: list[str]) -> str | None:
    """Given the current scope stack, return the nearest enclosing function's
    node id, or None if we're at module level (not inside any function)."""
    if not scope_parts:
        return None
    return "::".join([rel_path, *scope_parts])


def extract_calls(
    tree: Tree,
    source: str,
    rel_path: str,
    top_level_function_ids: dict[str, list[str]],   # short name -> [ids]
    method_ids: dict[str, list[str]],                # short name -> [ids]
) -> list[Edge]:
    edges: list[Edge] = []

    def visit(ts_node, scope_parts: list[str]):
        for child in ts_node.children:
            if child.type == "class_definition":
                name_node = child.child_by_field_name("name")
                class_name = node_text(name_node, source) if name_node else "?"
                visit(child, scope_parts + [class_name])

            elif child.type == "function_definition":
                name_node = child.child_by_field_name("name")
                func_name = node_text(name_node, source) if name_node else "?"
                visit(child, scope_parts + [func_name])

            elif child.type == "call":
                caller_id = _enclosing_function_id(rel_path, scope_parts)
                if caller_id is not None:
                    edges.extend(_resolve_call(child, source, caller_id, top_level_function_ids, method_ids))
                # keep walking in case of nested calls in arguments
                visit(child, scope_parts)

            else:
                visit(child, scope_parts)

    visit(tree.root_node, [])
    return edges


def _resolve_call(
    call_node,
    source: str,
    caller_id: str,
    top_level_function_ids: dict[str, list[str]],
    method_ids: dict[str, list[str]],
) -> list[Edge]:
    fn_node = call_node.child_by_field_name("function")
    if fn_node is None:
        return []

    edges: list[Edge] = []

    if fn_node.type == "identifier":
        # bare call: some_function(...)
        name = node_text(fn_node, source)
        candidates = top_level_function_ids.get(name, [])
        edges.extend(_emit(caller_id, candidates, ambiguous_source="top_level"))

    elif fn_node.type == "attribute":
        # attribute call: obj.method(...) or self.method(...)
        attr_node = fn_node.child_by_field_name("attribute")
        if attr_node is not None:
            name = node_text(attr_node, source)
            candidates = method_ids.get(name, [])
            edges.extend(_emit(caller_id, candidates, ambiguous_source="method"))

    return edges


def _emit(caller_id: str, candidates: list[str], ambiguous_source: str) -> list[Edge]:
    edges = []
    n = len(candidates)
    if n == 0:
        return edges
    confidence = 1.0 if n == 1 else round(1.0 / n, 2)
    for target in candidates:
        if target == caller_id:
            continue  # skip trivial self-recursion noise at this confidence level
        edges.append(Edge(
            source=caller_id,
            target=target,
            type=EdgeType.CALLS,
            confidence=confidence,
            metadata={"ambiguous": n > 1, "resolution": ambiguous_source},
        ))
    return edges
