"""Check both complete graph results against the Fjell Python Graph API."""

import json
from pathlib import Path

from fjell_graph_api import Graph
from fjell_schema import domain
from fjell_types import Item

from fjell_graph_planner import execute, memory


def load(n):
    return json.loads((Path(__file__).parents[1] / "fixtures" / (n + ".json")).read_text())


for n in ["ledger", "cup"]:
    d = domain(load(n))
    rows = load(n + "-items")
    readers = load(n + "-readers")
    query = load(n + "-query")
    original = Graph(readers["sources"], [Item(x) for x in rows])
    expected = original.query(query, lambda _: True)
    planned = execute(d, readers, query, memory(d, rows, lambda _: True))
    if planned["data"] != expected:
        raise ValueError("Graph result drift")
    print(n, planned["stats"])
