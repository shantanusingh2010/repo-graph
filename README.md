# Repository Knowledge Graph — Phase 0

Static-analysis-only knowledge graph for Python repos. In-memory (networkx),
single language, no persistence yet — this is the proof-of-concept phase.

## Status: Phase 0 complete

- Node types: `file`, `class`, `function`
- Edge types: `contains` (structural), `inherits`, `imports`, `calls`
- Query API: `get_context`, `blast_radius`, `find_callers`, `find_importers`
- 17 tests passing (16 pass, 1 documented xfail) against a fixture repo

## Usage

```bash
python cli.py build <repo_path>              # build and print node/edge counts
python cli.py list <repo_path>                # list all node ids
python cli.py context <repo_path> <node_id>   # 2-hop context around a node
python cli.py blast <repo_path> <node_id>     # blast radius of a change
```

Run tests: `pytest tests/test_builder.py -v`

## Real-repo validation

Tested against [psf/requests](https://github.com/psf/requests) (37 files, 810
nodes, 1552 edges, builds in ~0.3s). Found and fixed one real bug in the
process:

- **Relative imports** (`from .module import x`) were silently producing
  zero edges. The fixture repo only exercised absolute imports, so this
  passed all fixture tests but broke on ~70% of a real package's imports.
  Root cause: tree-sitter wraps relative imports in a `relative_import`
  node containing `import_prefix` + `dotted_name` as children, rather than
  putting them as direct children of `import_from_statement` like absolute
  imports. Fixed and regression-tested (`test_relative_import_via_wrapper_node`).

Spot-checked `blast_radius` on `Session.request` — correctly surfaced
`get`/`post`/`put`/`delete`/etc. (callers), `api.request` (top-level caller),
and `adapters.send` (callee). Matches how a developer would actually reason
about the impact of changing that method.

No files silently failed to parse across the whole repo.

## Known gaps (tracked, not yet fixed)

1. **Constructor calls** (`UserModel(...)`) aren't linked to `__init__` —
   classes aren't indexed in the call-resolution name table.
2. **Method call resolution is name-only**, no type inference — will get
   noisy on larger repos with common method names (`save`, `get`, etc.).
   Ambiguous calls are emitted with confidence = 1/N candidates rather
   than silently guessing.
3. **Dynamic imports** (`importlib`, `__import__`) are invisible to static
   analysis.
4. Only validated against a small synthetic fixture repo — not yet run
   against a real, large codebase.

## Architecture

```
parsing/    tree-sitter setup + per-edge-type extractors (defs, imports, calls, inherits)
graph/      schema (Node/Edge), GraphStore (networkx wrapper), builder (orchestration)
query/      agent-facing query API
cli.py      entry point
tests/      pytest suite + fixture repo
```

`graph/store.py` is the only file that should need to change when migrating
storage backends (e.g. to Kùzu) in a later phase.

## Roadmap (not yet built)

- Phase 1: persistent storage (Kùzu)
- Phase 2: incremental updates (file watcher / git hooks)
- Phase 3: MCP server wrapper for agent integration
- Phase 4: embeddings + hybrid retrieval
- Phase 5: LLM-assisted edges for implicit/architectural relationships
- Phase 6: multi-language support
- Phase 7: dynamic/runtime tracing
- Phase 8: multi-agent coordination