"""Locks in expected behavior of the phase-0 pipeline against the fixture repo
at tests/fixtures/sample_repo (models.py + services.py).

Run with: pytest tests/test_builder.py -v
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from graph.builder import build_graph

FIXTURE_REPO = str(Path(__file__).parent / "fixtures" / "sample_repo")


@pytest.fixture(scope="module")
def store():
    return build_graph(FIXTURE_REPO)


# ---- node extraction ----

def test_node_count(store):
    assert store.node_count() == 12


def test_file_nodes_exist(store):
    assert store.has_node("models.py")
    assert store.has_node("services.py")


def test_class_nodes_exist(store):
    assert store.has_node("models.py::UserModel")
    assert store.has_node("models.py::AdminModel")
    assert store.has_node("services.py::UserService")


def test_method_nodes_scoped_under_class(store):
    assert store.has_node("models.py::UserModel::__init__")
    assert store.has_node("models.py::UserModel::save")
    assert store.has_node("models.py::AdminModel::promote")


def test_top_level_function_node(store):
    assert store.has_node("models.py::create_default_user")


def test_method_flag_in_metadata(store):
    method = store.get_node("models.py::UserModel::save")
    assert method["metadata"]["is_method"] is True

    top_level = store.get_node("models.py::create_default_user")
    assert top_level["metadata"]["is_method"] is False


# ---- contains edges (structural) ----

def test_file_contains_class(store):
    edges = store.out_edges("models.py", edge_type="contains")
    targets = {v for _, v, _ in edges}
    assert "models.py::UserModel" in targets
    assert "models.py::AdminModel" in targets


def test_class_contains_methods(store):
    edges = store.out_edges("models.py::UserModel", edge_type="contains")
    targets = {v for _, v, _ in edges}
    assert "models.py::UserModel::__init__" in targets
    assert "models.py::UserModel::save" in targets


def test_class_disconnected_without_contains_regression(store):
    # regression check for the bug we caught earlier: a method must be
    # reachable from its own class within 1 hop via contains.
    neighbors = store.neighbors("models.py::UserModel::save", hops=1)
    assert "models.py::UserModel" in neighbors


# ---- inherits edges ----

def test_inherits_edge(store):
    edges = store.out_edges("models.py::AdminModel", edge_type="inherits")
    targets = {v for _, v, _ in edges}
    assert "models.py::UserModel" in targets


# ---- imports edges ----

def test_imports_edge_resolved(store):
    edges = store.out_edges("services.py", edge_type="imports")
    targets = {v for _, v, _ in edges}
    assert "models.py" in targets


# ---- calls edges ----

def test_bare_call_resolved(store):
    edges = store.out_edges("services.py::UserService::__init__", edge_type="calls")
    targets = {v for _, v, _ in edges}
    assert "models.py::create_default_user" in targets


def test_attribute_call_resolved(store):
    edges = store.out_edges("services.py::UserService::rename_user", edge_type="calls")
    targets = {v for _, v, _ in edges}
    assert "models.py::UserModel::save" in targets


def test_unambiguous_call_has_full_confidence(store):
    edges = store.out_edges("services.py::UserService::rename_user", edge_type="calls")
    for _, _, d in edges:
        if d["confidence"] == 1.0:
            assert d["metadata"]["ambiguous"] is False


# ---- known gaps (xfail, documents current limitations rather than hiding them) ----

@pytest.mark.xfail(reason="constructor calls not yet linked to __init__ (phase 0 known gap)")
def test_constructor_call_not_yet_resolved(store):
    edges = store.out_edges("models.py::create_default_user", edge_type="calls")
    targets = {v for _, v, _ in edges}
    assert "models.py::UserModel::__init__" in targets


# ---- blast radius sanity ----

def test_blast_radius_reaches_class_and_caller(store):
    from query.api import blast_radius
    result = blast_radius(store, "models.py::UserModel::save")
    direct_ids = {n["id"] for n in result["direct_impact"]}
    assert "models.py::UserModel" in direct_ids
    assert "services.py::UserService::rename_user" in direct_ids


def test_blast_radius_unknown_node(store):
    from query.api import blast_radius
    result = blast_radius(store, "does_not_exist")
    assert "error" in result


# ---- regression: relative-import grammar shape (found via real-repo testing) ----

def test_relative_import_via_wrapper_node(tmp_path):
    """tree-sitter wraps `from .x import y` in a `relative_import` node
    containing import_prefix + dotted_name as children, NOT as direct
    children of import_from_statement. This caused all relative imports
    to silently resolve to zero edges when tested only against the
    fixture repo (which happened not to exercise this path) -- caught
    when running against a real repo (psf/requests)."""
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "a.py").write_text("def helper():\n    pass\n")
    (pkg / "b.py").write_text("from .a import helper\n")

    from graph.builder import build_graph as _build
    s = _build(str(pkg))
    edges = s.out_edges("b.py", edge_type="imports")
    targets = {v for _, v, _ in edges}
    assert "a.py" in targets