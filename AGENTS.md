# Using fjell-graph-planner 0.1.0 with an agent

A short query can require many reads. Put an upper bound on work before any remote reader sees a key.

**Read first.** Open [FJELL_AGENT.json](FJELL_AGENT.json) beside this file. Check `distribution` against the application before selecting `explain`, `execute`, `memory`, `Reader`. Use a checked source revision and its lockfile. A version label alone does not establish registry availability.

Use the memory reference and a counting implementation of the reader protocol. Check the explain result before dispatch and compare the executed result, including empty pages and hidden children.

**Skip it when appropriate.** A known, bounded point query with one storage call needs no separate planning stage.

**First test.** Set the expansion budget below the planned cost. Require rejection before the first callback and record the zero count.

Choose the [API references](agent/api.md), [integration guide](agent/use.md), [verification steps](agent/verify.md) or [task instructions](agent/SKILL.md). Use the source instructions only in a matching checkout. This guidance grants no access or permission to change a service.

---

## Working in the source repository

The following project notes apply to the source checkout. Some commands and links refer to tests or tools omitted from installed packages. Check the cited revision before comparing results.

# Working on python-graph-planner

Plan bounded graph reads and batch requests against declared storage capabilities. This is a source release. Read the [README](README.md) and
[playbook](docs/playbooks.md). Use only local synthetic data for checks.
A projection is insufficient for a replacement. Preserve typed IDs, including
zero, immediate-parent-first containment and independent references. Never
silently fill in missing fields or treat an unsupported guarantee as available.

## Before opening a change

1. Add a failing example and describe the expected observable behavior.
2. For wire changes, update the [specification](https://github.com/fjellgrunn/specification)
   and the [shared conformance suite](https://github.com/fjellgrunn/conformance).
   Apply equivalent tests to each implementation. Keep prior fixtures versioned.
3. Run the commands below from a clean checkout. Record failures, skips and
   environment differences. Never publish as a side effect of testing.

```sh
python -m pip install -e ".[dev]"
ruff check src tests && ruff format --check src tests
mypy src && python -m pytest && python examples/demo.py && python -m build
```
