import json
from pathlib import Path

import pytest
from fjell_schema import domain

from fjell_graph_planner import execute, memory
from fjell_graph_planner.sqlite import sqlite_reader


def load(n):
    return json.loads((Path(__file__).parents[1] / "fixtures" / (n + ".json")).read_text())


@pytest.mark.parametrize("name", ["ledger", "cup"])
def test_sql_graph(name):
    d = domain(load(name))
    with sqlite_reader(d, load(name + "-items"), lambda _: True) as reader:
        result = execute(d, load(name + "-readers"), load(name + "-query"), reader)
    assert result["data"] == load(name + "-expected")


def test_partition():
    d = domain(load("ledger"))
    data = load("ledger-items")
    extra = load("ledger-items")[1:4]
    extra[0]["key"]["pk"] = "second"
    for row in extra[1:]:
        row["key"]["loc"][0]["lk"] = "second"
    data.extend(extra)
    c = load("ledger-readers")
    q = load("ledger-query")
    entries = q["expand"]["statements"]["expand"]["entries"]
    entries["limit"] = 1

    def allow(k):
        return not (k["kt"] == "entry" and k["pk"] == 0 and k["loc"][0]["lk"] == "second")

    with sqlite_reader(d, data, allow) as reader:
        for where in [{}, {"category": "maps"}, {"category": "doesn't exist"}]:
            for offset in [0, 1]:
                entries.update(where=where, offset=offset)
                assert execute(d, c, q, reader) == execute(d, c, q, memory(d, data, allow))


@pytest.mark.parametrize("value", ["", "a" * 257, "😀" * 256])
def test_field_literal(value):
    from fjell_graph_planner import PlannerError, explain

    d = domain(load("ledger"))
    rows = load("ledger-items")
    c = load("ledger-readers")
    q = load("ledger-query")
    rows[2]["category"] = value
    q["expand"]["statements"]["expand"]["entries"]["where"] = {"category": value}
    with sqlite_reader(d, rows, lambda _: True) as reader:
        out = execute(d, c, q, reader)
    page = out["data"]["edges"]["statements"]["nodes"][0]["edges"]["entries"]
    assert [n["key"]["pk"] for n in page["nodes"]] == [0]
    if len(value) == 256:
        explain(d, c, q, {"literals": "graph"})
    else:
        with pytest.raises(PlannerError, match="QUERY"):
            explain(d, c, q, {"literals": "graph"})
