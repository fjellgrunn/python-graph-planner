"""Bounded planning and batched graph execution for the Fjell query profile."""

import re
from collections import defaultdict
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from fjell_schema import Invalid, Record, domain, identity, item, key, parent, snapshot


class PlannerError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _check(ok: object, code: str = "QUERY") -> None:
    if not ok:
        raise PlannerError(code)


def _name(x: Any) -> bool:
    return (
        isinstance(x, str)
        and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", x) is not None
        and x
        not in {
            "toString",
            "toLocaleString",
            "isPrototypeOf",
            "prototype",
            "constructor",
            "valueOf",
            "hasOwnProperty",
            "propertyIsEnumerable",
        }
    )


def _names(a: Any) -> bool:
    return isinstance(a, list) and all(map(_name, a)) and len(set(a)) == len(a)


def _int(x: Any, low: int, high: int) -> bool:
    return (type(x) is int or (type(x) is float and x.is_integer())) and low <= x <= high


def _scalar(x: Any, bounded: bool) -> bool:
    return (
        x is None
        or isinstance(x, bool)
        or _int(x, -9007199254740991, 9007199254740991)
        or (
            isinstance(x, str)
            and (not bounded or 0 < len(x) <= 256)
            and not re.search(r"[\x00\ud800-\udfff]", x)
        )
    )


@dataclass(frozen=True)
class Reader:
    """Policy and authorized storage callback, scoped to one request."""

    allow: Callable[[Record], bool]
    read: Callable[[Record], list[Record]]


@dataclass
class _Branch:
    step: Record
    select: list[str]
    page: Record
    edges: dict[str, "_Branch"]
    ref: str = ""


def _build(
    d: Record, readers: Any, query: Any, limits: Record | None
) -> tuple[Record, _Branch, Record]:
    _check(
        isinstance(readers, dict)
        and isinstance(readers.get("sources"), dict)
        and isinstance(readers.get("adapters"), dict),
        "CONFIG",
    )
    if limits is None:
        limits = {}
    _check(
        isinstance(limits, dict) and limits.keys() <= {"depth", "rows", "calls", "literals"},
        "CONFIG",
    )
    literals = limits.get("literals", "field")
    _check(literals in ("field", "graph"), "CONFIG")
    rows, calls, depth = (
        limits.get("rows", 500),
        limits.get("calls", 32),
        limits.get("depth", 5),
    )
    _check(_int(rows, 1, 10000) and _int(calls, 1, 10000) and _int(depth, 0, 10), "CONFIG")
    _check(isinstance(query, dict))
    try:
        root = key(d, query.get("root"))
    except Invalid:
        raise PlannerError("QUERY") from None
    steps: list[Record] = []
    plan: Record = {"maxRows": 0, "maxCalls": 0, "maxDepth": 0, "steps": steps}

    def visit(kt: str, x: Any, path: str, via: str, width: int, level: int) -> _Branch:
        _check(level <= depth, "BUDGET")
        s = readers["sources"].get(kt)
        a = readers["adapters"].get(kt)
        kind = d["items"][kt]
        _check(
            isinstance(s, dict)
            and _names(s.get("fields"))
            and set(s["fields"]) <= kind["fields"].keys()
            and s.get("parents") == kind["parents"],
            "CONFIG",
        )
        filters, links = s.get("filters", []), s.get("edges", {})
        _check(
            _names(filters) and set(filters) <= set(s["fields"]) and isinstance(links, dict),
            "CONFIG",
        )
        _check(
            isinstance(a, dict)
            and a.get("engine") in ["sql", "document", "object", "memory"]
            and _int(a.get("batch"), 1, 1000)
            and a.get("page") in ["partition", "each", "none"],
            "CONFIG",
        )
        many = via == "children"
        _check(not many or a["page"] != "none", "UNSUPPORTED")
        allowed = (
            {"select", "expand"}
            | ({"limit", "offset", "where"} if many else set())
            | ({"root"} if not level else set())
        )
        _check(
            isinstance(x, dict)
            and x.keys() <= allowed
            and _names(x.get("select"))
            and set(x["select"]) <= set(s["fields"])
        )
        limit, offset, where, expand = (
            x.get("limit", 10),
            x.get("offset", 0),
            x.get("where", {}),
            x.get("expand", {}),
        )
        _check(
            _int(limit, 1, 50)
            and _int(offset, 0, 1000000)
            and isinstance(where, dict)
            and all(k in filters and _scalar(v, literals == "graph") for k, v in where.items())
            and isinstance(expand, dict)
            and all(map(_name, expand))
        )
        limit = int(limit)
        batch = 1 if many and a["page"] == "each" else int(a["batch"])
        step: Record = {
            "path": path,
            "kind": kt,
            "via": via,
            "strategy": a["engine"] + "/" + (a["page"] if many else "keys"),
            "batch": batch,
            "inputs": width,
            "rows": width * (limit + 1 if many else 1),
            "calls": (width + batch - 1) // batch,
        }
        plan["maxRows"] += step["rows"]
        plan["maxCalls"] += step["calls"]
        plan["maxDepth"] = max(level, plan["maxDepth"])
        _check(plan["maxRows"] <= rows and plan["maxCalls"] <= calls, "BUDGET")
        steps.append(step)
        edges = {}
        for label in sorted(expand):
            _check(label in links)
            link = links[label]
            _check(
                isinstance(link, dict)
                and _name(link.get("target"))
                and link["target"] in d["items"],
                "CONFIG",
            )
            target, mode, ref = link["target"], link.get("kind"), link.get("ref")
            _check(
                (mode == "children" and d["items"][target]["parents"][:1] == [kt])
                or (mode == "parent" and kind["parents"][:1] == [target])
                or (mode == "ref" and _name(ref) and kind["refs"].get(ref) == target),
                "CONFIG",
            )
            child = visit(
                target,
                expand[label],
                path + "." + label,
                mode,
                width * (limit if many else 1),
                level + 1,
            )
            if mode == "ref":
                child.ref = ref
            edges[label] = child
        return _Branch(
            step,
            list(x["select"]),
            {"limit": limit + 1, "offset": int(offset), "where": deepcopy(where)},
            edges,
        )

    return root, visit(root["kt"], query, "$", "root", 1, 0), plan


def explain(d: Record, readers: Any, query: Any, limits: Record | None = None) -> Record:
    """Upper bounds only. Does not invoke a storage or policy callback."""
    return _build(domain(d), readers, query, limits)[2]


def _matches(row: Record, page: Record) -> bool:
    return all(
        isinstance(row[k], bool) == isinstance(v, bool) and row[k] == v
        for k, v in page["where"].items()
    )


def execute(
    definition: Record, readers: Any, query: Any, reader: Reader, limits: Record | None = None
) -> Record:
    d = domain(definition)
    root, tree, plan = _build(d, readers, query, limits)
    stats = {"calls": 0, "rows": 0, "reused": 0}
    memo: dict[str, list[Record]] = {}

    def allow(k: Record) -> bool:
        return reader.allow(deepcopy(k)) is True

    def load(branch: _Branch, keys: list[Record]) -> dict[str, list[Record]]:
        step, page = branch.step, branch.page
        many = step["via"] == "children"
        todo: dict[str, Record] = {}
        found: dict[str, list[Record]] = defaultdict(list)
        for k in keys:
            t = identity(k)
            if not allow(k):
                continue
            if t in todo:
                stats["reused"] += 1
            elif not many and t in memo:
                found[t] = memo[t]
                stats["reused"] += 1
            else:
                todo[t] = k
        pending = list(todo.values())
        for i in range(0, len(pending), step["batch"]):
            batch = pending[i : i + step["batch"]]
            wanted = set(map(identity, batch))
            stats["calls"] += 1
            _check(stats["calls"] <= plan["maxCalls"], "BUDGET")
            raw = reader.read(
                deepcopy({"step": step, "keys": batch, "page": page if many else None})
            )
            cap = page["limit"] if many else 1
            _check(isinstance(raw, list) and len(raw) <= len(batch) * cap, "READER")
            seen: set[str] = set()
            for value in raw:
                try:
                    row = item(d, value)
                except Invalid:
                    raise PlannerError("READER") from None
                k = row["key"]
                owner = parent(k) if many else k
                t = identity(k)
                _check(
                    k["kt"] == step["kind"]
                    and owner
                    and identity(owner) in wanted
                    and t not in seen
                    and allow(k)
                    and (not many or _matches(row, page)),
                    "READER",
                )
                bucket = found[identity(owner)]
                _check(len(bucket) < cap, "READER")
                # Reuse complete Items from child pages and reject a mixed snapshot.
                _check(t not in memo or memo[t] == [row], "READER")
                memo[t] = [row]
                seen.add(t)
                bucket.append(row)
                stats["rows"] += 1
            if not many:
                for t in wanted:
                    memo[t] = found[t]
        return found

    def walk(branch: _Branch, rows: list[Record]) -> list[Record]:
        nodes: list[Record] = [
            {
                "key": deepcopy(row["key"]),
                "fields": {f: row[f] for f in branch.select},
                "edges": {},
            }
            for row in rows
        ]
        for label, ch in branch.edges.items():
            via = ch.step["via"]
            keys = []
            for row in rows:
                k = (
                    row["key"]
                    if via == "children"
                    else parent(row["key"])
                    if via == "parent"
                    else row["refs"][ch.ref]["key"]
                )
                if k is None:
                    raise PlannerError("READER")
                keys.append(k)
            found = load(ch, keys)
            parts = [found.get(identity(k), []) for k in keys]
            take = ch.page["limit"] - 1 if via == "children" else 1
            sub = walk(ch, [row for part in parts for row in part[:take]])
            cursor = 0
            for node, part in zip(nodes, parts, strict=True):
                count = min(len(part), take)
                offset = ch.page["offset"] + take if len(part) > take else None
                _check(offset is None or offset <= 1000000, "BUDGET")
                node["edges"][label] = {
                    "nodes": sub[cursor : cursor + count],
                    "nextOffset": offset,
                }
                cursor += count
        return nodes

    results = walk(tree, load(tree, [root]).get(identity(root), []))
    return {"data": results[0] if results else None, "plan": plan, "stats": stats}


def memory(d: Record, raw: Any, allow: Callable[[Record], bool]) -> Reader:
    """In-memory fixture reader. Input order defines each parent's stable order."""
    rows = snapshot(d, raw)
    index = {identity(r["key"]): r for r in rows}
    buckets: dict[str, list[Record]] = defaultdict(list)
    for r in rows:
        p = parent(r["key"])
        if p:
            buckets[identity(p)].append(r)

    def read(request: Record) -> list[Record]:
        out = []
        page = request["page"]
        for k in request["keys"]:
            t = identity(k)
            if page is None:
                if t in index and allow(deepcopy(k)):
                    out.append(index[t])
            else:
                visible = [
                    r
                    for r in buckets[t]
                    if r["key"]["kt"] == request["step"]["kind"]
                    and allow(deepcopy(r["key"]))
                    and _matches(r, page)
                ]
                out.extend(visible[page["offset"] : page["offset"] + page["limit"]])
        return deepcopy(out)

    return Reader(allow, read)
