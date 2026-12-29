# Workflow evidence tools

Two local command line tools, Python 3.11+ standard library only:

- `blockers`: follows records across systems, finds what holds up revenue or capacity, and shows the evidence, the limits of the estimate and the smallest next step.
- `sop`: turns workflow recordings and action traces into a procedure with evidence, and finds other runs of the same workflow.

Run on Windows 11 with Python 3.12; not yet run on Linux, macOS or Python 3.11. Tests check what commonly
differs between them (syntax, console encoding, line ends, ordering, working folder).

Work in progress.
Speed: 10,000 records in about 10 seconds, 1,000 runs in about 5 (`python -m harness.scale`; table in [how it works](docs/how-it-works.md#how-it-scales)).

