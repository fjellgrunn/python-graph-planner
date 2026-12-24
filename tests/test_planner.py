import json
from pathlib import Path

import pytest
from fjell_schema import domain

from fjell_graph_planner import PlannerError, Reader, execute, explain, memory


def load(n):
    return json.loads((Path(__file__).parents[1] / "fixtures" / (n + ".json")).read_text())


d = domain(load("ledger"))
rows = load("ledger-items")
q = load("ledger-query")
config = load("ledger-readers")


@pytest.mark.parametrize("name", ["ledger", "cup"])
def test_graph(name):
    defn = domain(load(name))
    r = load(name + "-items")
    c = load(name + "-readers")
    query = load(name + "-query")
    result = execute(defn, c, query, memory(defn, r, lambda _: True))
    assert result["data"] == load(name + "-expected")
    assert result["plan"] == explain(defn, c, query)
    assert result["stats"]["calls"] <= result["plan"]["maxCalls"]
    if name == "ledger":
        assert result["stats"] == {"calls": 4, "rows": 5, "reused": 1}
        assert result["plan"]["maxRows"] == 26
        assert result["plan"]["steps"][-1]["strategy"] == "document/keys"


def test_preflight():
    def reject(*_):
        pytest.fail("premature callback")

    reader = Reader(reject, reject)
    for limits in [{"calls": 3}, {"rows": 25}, {"depth": 2}]:
        with pytest.raises(PlannerError, match="BUDGET"):
            execute(d, config, q, reader, limits)
    c = load("ledger-readers")
    c["adapters"]["entry"]["page"] = "none"
    with pytest.raises(PlannerError, match="UNSUPPORTED"):
        execute(d, c, q, reader)
    c["adapters"]["entry"]["page"] = "each"
    assert explain(d, c, q)["maxCalls"] == 5
    c["adapters"]["merchant"]["batch"] = 1
    assert explain(d, c, q)["maxCalls"] == 14


def test_scope_and_filter():
    query = load("ledger-query")
    entries = query["expand"]["statements"]["expand"]["entries"]
    entries["limit"] = 1

    def run(allow):
        return execute(d, config, query, memory(d, rows, allow))["data"]["edges"]["statements"][
            "nodes"
        ][0]["edges"]["entries"]

    assert run(lambda _: True)["nextOffset"] == 1
    page = run(lambda k: k["kt"] != "merchant" and not (k["kt"] == "entry" and k["pk"] == 0))
    assert page["nextOffset"] is None
    assert page["nodes"][0]["key"]["pk"] == 1
    assert page["nodes"][0]["edges"]["merchant"]["nodes"] == []
    entries["where"] = {"category": "maps"}
    assert run(lambda _: True)["nodes"][0]["key"]["pk"] == 1
    hidden = execute(d, config, q, memory(d, rows, lambda _: False))
    assert hidden["data"] is None and not hidden["stats"]["calls"]


def test_paging_per_parent():
    extra = load("ledger-items")[1:4]
    extra[0]["key"]["pk"] = "next"
    for r in extra[1:]:
        r["key"]["loc"][0]["lk"] = "next"
    query = load("ledger-query")
    query["expand"]["statements"]["expand"]["entries"]["limit"] = 1
    result = execute(d, config, query, memory(d, rows + extra, lambda _: True))
    pages = [n["edges"]["entries"] for n in result["data"]["edges"]["statements"]["nodes"]]
    assert [p["nextOffset"] for p in pages] == [1, 1]
    assert [p["nodes"][0]["key"]["loc"][0]["lk"] for p in pages] == ["2026-11", "next"]


@pytest.mark.parametrize(
    "patch",
    [
        {"root": {"kt": "account", "pk": 0}},
        {"select": ["label", "label"]},
        {"where": {}},
        {"expand": {"missing": {}}},
        {"select": ["toString"]},
    ],
)
def test_invalid(patch):
    with pytest.raises(PlannerError, match="QUERY"):
        explain(d, config, q | patch)


def test_wrong_route():
    c = load("ledger-readers")
    c["sources"]["entry"]["edges"]["merchant"]["target"] = "account"
    with pytest.raises(PlannerError, match="CONFIG"):
        explain(d, c, q)
    for reply in [[rows[1]], [rows[0], rows[0]], [{"key": rows[0]["key"]}]]:
        with pytest.raises(PlannerError, match="READER"):
            execute(d, config, q, Reader(lambda _: True, lambda _, value=reply: value))
    wrong = load("ledger-items")[2]
    wrong["key"]["loc"][1]["lk"] = "other"
    m = memory(d, rows, lambda _: True)
    with pytest.raises(PlannerError, match="READER"):
        execute(
            d,
            config,
            q,
            Reader(
                m.allow, lambda req: [wrong] if req["step"]["kind"] == "entry" else m.read(req)
            ),
        )


def test_one_snapshot_per_query():
    c = load("ledger-readers")
    edges = c["sources"]["account"]["edges"]
    edges["recent"] = edges["statements"]
    edge = {"select": ["status"], "limit": 1}
    query = {"root": q["root"], "select": [], "expand": {"recent": edge, "statements": edge}}
    base = memory(d, rows, lambda _: True)

    def changing(req):
        result = base.read(req)
        if req["step"]["path"] == "$.statements":
            result[0]["status"] = "closed"
        return result

    ok = execute(d, c, query, base)
    assert ok["data"]["edges"]["recent"] == ok["data"]["edges"]["statements"]
    with pytest.raises(PlannerError, match="READER"):
        execute(d, c, query, Reader(base.allow, changing))


def test_paged_parent_is_reused():
    query = load("ledger-query")
    query["expand"]["statements"]["expand"]["entries"]["expand"] = {
        "statement": {"select": ["status"]}
    }
    out = execute(d, config, query, memory(d, rows, lambda _: True))
    assert out["stats"]["calls"] == 3
    assert out["stats"]["reused"] == 2
    children = out["data"]["edges"]["statements"]["nodes"][0]["edges"]["entries"]["nodes"]
    assert children[1]["edges"]["statement"]["nodes"][0]["fields"]["status"] == "open"
