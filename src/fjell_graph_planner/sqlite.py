"""Build a scoped, in-memory SQL read model and batch on full typed owner keys."""

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from copy import deepcopy
from typing import Any

from fjell_schema import Record, identity, parent, snapshot

from . import Reader


def _value(x: Any) -> str:
    if type(x) is float and x.is_integer():
        x = int(x)
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


@contextmanager
def sqlite_reader(d: Record, raw: Any, allow: Callable[[Record], bool]) -> Iterator[Reader]:
    """The authorization policy must be stable for the lifetime of this context."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
        CREATE TABLE records(token TEXT PRIMARY KEY,kind TEXT,owner TEXT,pos INTEGER,body TEXT);
        CREATE INDEX by_parent ON records(kind,owner,pos);
        CREATE TABLE cells(token TEXT,name TEXT,value TEXT,PRIMARY KEY(token,name));
        """)
        for pos, row in enumerate(snapshot(d, raw)):
            key = row["key"]
            if allow(deepcopy(key)) is not True:
                continue
            owner = parent(key)
            token = identity(key)
            db.execute(
                "INSERT INTO records VALUES(?,?,?,?,?)",
                (token, key["kt"], identity(owner) if owner else None, pos, _value(row)),
            )
            db.executemany(
                "INSERT INTO cells VALUES(?,?,?)",
                ((token, f, _value(row[f])) for f in d["items"][key["kt"]]["fields"]),
            )

        def read(req: Record) -> list[Record]:
            keys = list(map(identity, req["keys"]))
            params: list[Any] = [req["step"]["kind"], *keys]
            marks = ",".join("?" for _ in keys)
            page = req["page"]
            if page is None:
                # Only generated parameter markers enter the statement text.
                query = f"SELECT body FROM records WHERE kind=? AND token IN ({marks})"
            else:
                conditions = ""
                for field, value in page["where"].items():
                    conditions += " AND EXISTS(SELECT 1 FROM cells c WHERE c.token=r.token AND c.name=? AND c.value=?)"
                    params.extend((field, _value(value)))
                query = f"""
                SELECT body FROM (
                    SELECT owner, body, ROW_NUMBER() OVER(PARTITION BY owner ORDER BY pos) AS n
                    FROM records r WHERE kind=? AND owner IN ({marks}) {conditions}
                ) WHERE n>? AND n<=? ORDER BY owner,n
                """
                params.extend((page["offset"], page["offset"] + page["limit"]))
            return [json.loads(r[0]) for r in db.execute(query, params)]

        yield Reader(allow, read)
