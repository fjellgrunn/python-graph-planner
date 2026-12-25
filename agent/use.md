# Read planning in Python · fjell-graph-planner 0.1.0

A short query can require many reads. Put an upper bound on work before any remote reader sees a key.

## Check the fit

A known, bounded point query with one storage call needs no separate planning stage.

A bound on planned keys cannot guarantee database latency. The reader must also enforce authorization and its own fan-out limits.

## Locate the implementation

In a wheel use the package's guides directory. In a source checkout start at the repository root. Verify the distribution with importlib.metadata before importing application code. The expected entry in the distributed project is `fjell_graph_planner/guides/AGENTS.md`. If an older artifact has no guide, compare the version and revision with the [reference checkout](https://github.com/fjellgrunn/python-graph-planner/tree/0cf429db782b90098da6253f0b58ca247ef30eb2). Use the matching guide as an external reference.

Use a checked source revision and its lockfile. A version label alone does not establish registry availability.

## Start with the public surface

`explain`, `execute`, `memory`, `Reader`

Use the memory reference and a counting implementation of the reader protocol. Check the explain result before dispatch and compare the executed result, including empty pages and hidden children.

Find the relevant definitions in [the source map](api.md). Inspect [the source example or test](https://github.com/fjellgrunn/python-graph-planner/blob/0cf429db782b90098da6253f0b58ca247ef30eb2/tests/test_planner.py) for concrete argument shapes. Confirm imports with the package's own exports. Avoid paths inside an implementation just because an example can reach them from its source checkout.

## Ask for a bounded change

Explain a query for three parents, each with a child page and a shared reference. Count unique targets and inspect planned batches against the adapter limit.

Keep application policy separate from what a library demonstrates. Every batch fits the limit, and each parent keeps its own offset and page size. Compare the result with an in-memory reference. Confirm the counterexample in [the verification guide](verify.md) before enabling the change.

## Give the agent a starting point

In a project-aware coding tool such as Claude Code, point to the exact installed directory. In ChatGPT, share the contract file, public declarations or cited test, and a small synthetic input. Omit customer data and credentials. Without a runner, ask for a test and label its result as predicted.

> Read the installed fjell-graph-planner manifest and FJELL_AGENT.json or the attached copies. State the revision and one reason to skip this dependency. Explain a query for three parents, each with a child page and a shared reference. Count unique targets and inspect planned batches against the adapter limit. First propose a failing check. Set the expansion budget below the planned cost. Require rejection before the first callback and record the zero count. Use only synthetic data. Ask before any external write or new service. Separate predictions from tests you actually ran. Include planned and observed counts, the page for each parent, and what happened when the limit was lowered.

[Read the machine contract](../FJELL_AGENT.json) · [Open the workflow](SKILL.md)
