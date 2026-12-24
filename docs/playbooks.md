# Fjell Graph Planner playbook · Python

1. Use `explain` before running a new query. Check the declared engine,
   maximum batch size and page mode against physical index capabilities.
2. Switch Ledger entries from `partition` to `each`. The worst case rises
   from four to five callbacks. Set the budget to four and prove the query
   fails before any reader or policy callback.
3. Put local entry zero under a second statement. With limit one, each
   statement must have its own continuation. Hide the first Item before
   paging and check that later visible Items still appear.
4. Compare a complete result against the corresponding Graph API and the
   fixtures. Record call counts only. Keep raw identifiers and records private.

## Verify in a clean checkout

```sh
python -m pip install -e ".[dev]"
ruff check src tests && ruff format --check src tests
mypy src && python -m pytest && python examples/demo.py && python -m build
```

Record the revision and versions used. Keep real customer records and connection
strings out of reports. When the expected behavior changes, add a small failing
fixture to [Conformance](https://github.com/fjellgrunn/conformance) and name the affected guarantee.
