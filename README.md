# fjell-graph-planner · Python

Inspect the read plan for a selection and reject requests over budget. Execute accepted plans against a reader with declared capabilities.

[Source release 0.1.0](https://github.com/fjellgrunn/python-graph-planner/tree/0cf429db782b90098da6253f0b58ca247ef30eb2) · [Tests](tests) · [Integration checks](docs/playbooks.md)

## Estimate the number of reads

An account can have many statements. A request for ten entries per statement needs a separate limit for each parent. Compare one read per statement with a batched reader. Reject a plan that exceeds the configured budget before running it.

**Public API** · `explain`, `execute`, `memory`, `Reader`

## Install in an application

Use Python 3.11 or later with Git. Run this in a virtual environment.

```sh
python -m pip install 'fjell-graph-planner @ git+https://github.com/fjellgrunn/python-graph-planner@0cf429db782b90098da6253f0b58ca247ef30eb2'
```

[API reference](https://getfjell.com/graph-planner.html?language=python) · [Diagram](https://getfjell.com/diagrams.html?language=python#flow-graph-planner) · [Dependencies](https://getfjell.com/architecture.html?language=python#part-graph-planner)

**Source release 0.1.0** · [Specification](https://github.com/fjellgrunn/specification) · [Conformance](https://github.com/fjellgrunn/conformance) · [Playbook](docs/playbooks.md) · [Agent guide](AGENTS.md) · [TypeScript](https://github.com/fjellgrunn/graph-planner) · [Rust](https://github.com/fjellgrunn/rust-graph-planner)

## Run locally

Python 3.11+ and pip in a fresh virtual environment. Git is required for pinned source dependencies. Run at the repository root.

```sh
python -m pip install -e ".[dev]"
ruff check src tests && ruff format --check src tests
mypy src && python -m pytest && python examples/demo.py && python -m build
```

```python
from fjell_graph_planner import execute, explain
from fjell_graph_planner.sqlite import sqlite_reader
plan = explain(d, config, query, {"calls": 8})
with sqlite_reader(d, rows, allow) as reader:
    result = execute(d, config, query, reader, {"calls": 8})
```
[Example](examples/demo.py) · [Graph API differential check](examples/differential.py)

## Read a plan

[Ledger](fixtures/ledger-query.json) starts from one account, requests two
statements with five entries each, and follows each entry's merchant. The
upper bound is 26 rows (1 + 3 + 2 × 6 + 10) including page lookahead. On the
shared fixture four calls return five rows. The second entry reuses the
merchant. A keyed lookup can also reuse a complete Item returned on a child
page. If overlapping reads return different data for one identity, the
request fails with `READER`. Object member order does not affect this check.
Reuse lasts only for this execution. Use a consistent storage snapshot even
when a query never sees the same key twice.

`explain` accepts a validated domain, [reader configuration](fixtures/ledger-readers.json),
query and optional limits. It exposes paths, strategy, maximum inputs, logical
rows and callback counts. It reveals no key values. `execute` additionally
takes a reader and returns `{data,plan,stats}`. Defaults are five edges deep,
500 rows and 32 reader calls. Hard limits are 10, 10000 and 10000 respectively.
Direct execution accepts equality strings from the full field profile, including
empty and long strings. Bound request bytes at ingress. Set the server limit
`literals` to `"graph"` before forwarding a query to the existing [Graph API](https://github.com/fjellgrunn/graph-api/blob/main/docs/contract.md).
Its wire protocol restricts string filters to 1–256 Unicode scalars like IDs.
The default `"field"` mode retains the ID restriction only for keys. Aliases and key
paths are checked against the domain. Children have a visible limit of 1–50
(default 10), an offset up to one million and declared equality filters.

## Storage and permission boundaries

Each adapter declares `engine` (sql, document, object or memory), `batch`
(1–1000 keys) and a child page capability. `partition` means the reader can
page many parents in a single call. `each` issues a separate call per owner.
`none` rejects that expansion before I/O. Strategies describe a reader contract.
The library never invents an index or silently turns a lookup into a scan.

The server owns the domain, graph, limits and policy. A reader has an `allow`
policy and a `read` callback. It receives `{step,keys,page}`. A null page asks
for distinct full keyed Items. For children, `keys` names the parents.
Authorize and filter first, order stably and page each parent independently.
The page limit includes one extra Item for continuation detection. Return
complete records, including event fields. Unavailable references are empty
edges. A denied root returns null. Misrouted or excessive rows fail the read.
Apply field visibility in the source declaration for the caller's role.
Use one stable policy and consistent read snapshot throughout a request.

Limits count callbacks and logical rows, including lookahead. They cannot
bound storage scans inside a callback, latency, authorization cost or bytes.
Use server-side timeouts, body bounds and storage metrics. The in-memory
reader illustrates the protocol. Declaring a SQL strategy alone makes no
database connection. See the [Python SQLite reader](https://github.com/fjellgrunn/python-graph-planner/blob/main/src/fjell_graph_planner/sqlite.py)
for a running partitioned implementation.

The synthetic Cup and Ledger records are adapted from [example-team](https://github.com/fjellgrunn/example-team/tree/785acd728d555d5a5e91841f5bb22b3ba64e72cc/fixtures) under Apache-2.0.
