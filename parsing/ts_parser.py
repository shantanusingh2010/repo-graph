"""Thin wrapper around tree-sitter-python: parse source into an AST."""
from pathlib import Path

import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Tree

PY_LANGUAGE = Language(tspython.language())

_parser = Parser(PY_LANGUAGE)


def parse_source(source: str) -> Tree:
    """Parse Python source code (as str) into a tree-sitter Tree."""
    return _parser.parse(bytes(source, "utf8"))


def parse_file(file_path: Path) -> tuple[Tree, str]:
    """Read and parse a .py file. Returns (tree, source_text)."""
    source = file_path.read_text(encoding="utf-8", errors="replace")
    tree = parse_source(source)
    return tree, source


def node_text(node, source: str) -> str:
    """Extract the raw source text spanned by a tree-sitter node."""
    return source[node.start_byte:node.end_byte]