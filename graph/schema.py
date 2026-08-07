from dataclasses import dataclass, field
from enum import Enum


class NodeType(str, Enum):
    FILE = "file"
    CLASS = "class"
    FUNCTION = "function"


class EdgeType(str, Enum):
    IMPORTS = "imports"
    CALLS = "calls"
    INHERITS = "inherits"
    CONTAINS = "contains"   # structural: file->class, file->function, class->method


@dataclass
class Node:
    id: str                    # unique: "path/to/file.py::ClassName::method_name"
    type: NodeType
    name: str                  # short display name
    file_path: str
    line_start: int
    line_end: int
    metadata: dict = field(default_factory=dict)


@dataclass
class Edge:
    source: str                # node id
    target: str                # node id
    type: EdgeType
    confidence: float = 1.0
    source_method: str = "static"   # "static" | "dynamic" | "llm"
    metadata: dict = field(default_factory=dict)