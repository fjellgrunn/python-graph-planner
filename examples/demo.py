import json
from pathlib import Path

from fjell_schema import domain

from fjell_graph_planner import execute, memory


def load(n):
    return json.loads(
        (Path(__file__).parents[1] / "fixtures" / ("ledger" + n + ".json")).read_text()
    )


d = domain(load(""))
reader = memory(d, load("-items"), lambda _: True)
print(json.dumps(execute(d, load("-readers"), load("-query"), reader), indent=2))
