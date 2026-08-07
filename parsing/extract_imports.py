from pathlib import PurePosixPath

from tree_sitter import Tree

from graph.schema import Edge, EdgeType
from parsing.ts_parser import node_text


def _resolve_module_to_file(
    module_dotted: str,
    level: int,
    current_rel_path: str,
    known_files: set[str],
) -> str | None:
    """
    Resolve a dotted module path (possibly relative, `level` > 0) to a file
    id in known_files. Returns None if it can't be resolved within the repo.
    """
    current_dir = PurePosixPath(current_rel_path).parent

    if level > 0:
        # relative import: walk up `level` directories from current file's dir
        base = current_dir
        for _ in range(level - 1):
            base = base.parent
    else:
        base = PurePosixPath(".")

    parts = module_dotted.split(".") if module_dotted else []
    if not parts:
        return None
    candidate_path = base
    for p in parts:
        candidate_path = candidate_path / p

    # try as a module file: candidate_path.py
    as_module = str(candidate_path.with_suffix(".py")).lstrip("./")
    if as_module in known_files:
        return as_module

    # try as a package: candidate_path/__init__.py
    as_package = str(candidate_path / "__init__.py").lstrip("./")
    if as_package in known_files:
        return as_package

    return None


def extract_imports(tree: Tree, source: str, rel_path: str, known_files: set[str]) -> list[Edge]:
    edges: list[Edge] = []

    def visit(ts_node):
        for child in ts_node.children:
            if child.type == "import_statement":
                # `import a.b.c` or `import a.b.c as x`
                for sub in child.children:
                    if sub.type == "dotted_name":
                        module_dotted = node_text(sub, source)
                        target = _resolve_module_to_file(module_dotted, 0, rel_path, known_files)
                        if target:
                            edges.append(Edge(
                                source=rel_path, target=target, type=EdgeType.IMPORTS,
                            ))
                    elif sub.type == "aliased_import":
                        name_node = sub.child_by_field_name("name")
                        if name_node is not None and name_node.type == "dotted_name":
                            module_dotted = node_text(name_node, source)
                            target = _resolve_module_to_file(module_dotted, 0, rel_path, known_files)
                            if target:
                                edges.append(Edge(
                                    source=rel_path, target=target, type=EdgeType.IMPORTS,
                                ))

            elif child.type == "import_from_statement":
                # `from a.b import c` / `from . import c` / `from .a import b`
                # Absolute: import_from_statement -> dotted_name (module) directly.
                # Relative: import_from_statement -> relative_import -> import_prefix + dotted_name?
                level = 0
                module_dotted = ""
                for sub in child.children:
                    if sub.type == "relative_import":
                        for rsub in sub.children:
                            if rsub.type == "import_prefix":
                                level = node_text(rsub, source).count(".")
                            elif rsub.type == "dotted_name":
                                module_dotted = node_text(rsub, source)
                        if level == 0:
                            # bare "." with no dotted_name still counts as level 1
                            level = node_text(sub, source).count(".") if not module_dotted else level
                    elif sub.type == "import_prefix":
                        level = node_text(sub, source).count(".")
                    elif sub.type == "dotted_name" and not module_dotted:
                        module_dotted = node_text(sub, source)

                target = None
                if module_dotted:
                    target = _resolve_module_to_file(module_dotted, level, rel_path, known_files)
                if target:
                    edges.append(Edge(
                        source=rel_path, target=target, type=EdgeType.IMPORTS,
                    ))
                elif level > 0 and not module_dotted:
                    # `from . import something` -- resolve each imported name
                    # as a sibling module within the current package.
                    for sub in child.children:
                        if sub.type == "import_list":
                            for name_node in sub.children:
                                if name_node.type == "dotted_name":
                                    sibling_name = node_text(name_node, source)
                                    target = _resolve_module_to_file(
                                        sibling_name, level, rel_path, known_files,
                                    )
                                    if target:
                                        edges.append(Edge(
                                            source=rel_path, target=target, type=EdgeType.IMPORTS,
                                        ))
                        elif sub.type == "dotted_name":
                            sibling_name = node_text(sub, source)
                            target = _resolve_module_to_file(
                                sibling_name, level, rel_path, known_files,
                            )
                            if target:
                                edges.append(Edge(
                                    source=rel_path, target=target, type=EdgeType.IMPORTS,
                                ))

            else:
                visit(child)

    visit(tree.root_node)
    return edges