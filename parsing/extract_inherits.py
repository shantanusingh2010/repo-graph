from tree_sitter import Tree

from graph.schema import Edge, EdgeType
from parsing.ts_parser import node_text


def extract_inherits(tree: Tree, source: str, rel_path: str, known_class_ids: set[str]) -> list[Edge]:
    """
    Walk the AST for class_definition nodes with a base-class argument list,
    and emit `inherits` edges from the class to each resolvable base class.

    known_class_ids: set of all "file::...::ClassName" ids already extracted
                      repo-wide (needed to resolve a bare base-class name like
                      "UserModel" to the correct qualified node id).
    Base classes we can't resolve (e.g. inheriting from a stdlib/3rd-party
    class) are simply skipped -- no edge is emitted for them.
    """
    edges: list[Edge] = []

    # index known classes by their short name for lookup, since the AST only
    # gives us the bare identifier "UserModel", not the qualified id.
    by_short_name: dict[str, list[str]] = {}
    for cid in known_class_ids:
        short = cid.split("::")[-1]
        by_short_name.setdefault(short, []).append(cid)

    def visit(ts_node, scope_parts: list[str]):
        for child in ts_node.children:
            if child.type == "class_definition":
                name_node = child.child_by_field_name("name")
                superclasses_node = child.child_by_field_name("superclasses")
                if name_node is not None:
                    class_name = node_text(name_node, source)
                    class_id = "::".join([rel_path, *scope_parts, class_name])

                    if superclasses_node is not None:
                        for base_child in superclasses_node.children:
                            if base_child.type == "identifier":
                                base_name = node_text(base_child, source)
                                candidates = by_short_name.get(base_name, [])
                                if len(candidates) == 1:
                                    edges.append(Edge(
                                        source=class_id,
                                        target=candidates[0],
                                        type=EdgeType.INHERITS,
                                        confidence=1.0,
                                    ))
                                elif len(candidates) > 1:
                                    # ambiguous (same class name in multiple files) -
                                    # emit low-confidence edges to all candidates
                                    for cand in candidates:
                                        edges.append(Edge(
                                            source=class_id,
                                            target=cand,
                                            type=EdgeType.INHERITS,
                                            confidence=1.0 / len(candidates),
                                            metadata={"ambiguous": True},
                                        ))
                                # else: base class not found in repo (stdlib/3rd-party) -> skip

                    visit(child, scope_parts + [class_name])
            elif child.type == "function_definition":
                name_node = child.child_by_field_name("name")
                if name_node is not None:
                    func_name = node_text(name_node, source)
                    visit(child, scope_parts + [func_name])
            else:
                visit(child, scope_parts)

    visit(tree.root_node, [])
    return edges
