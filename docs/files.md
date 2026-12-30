# Files

| File | What it is |
|---|---|
| `run.py` | one command: both tools on their samples, the tests, the case files |
| `pyproject.toml` | what is needed to run: the Python version, no dependencies |
| **First tool** | |
| `blockers/cli.py`, `__main__.py` | command line |
| `blockers/ingest.py` | reads and checks the input |
| `blockers/names.py` | proposes a `--set` for a figure given under a name of your own |
| `blockers/vocabulary.py` | what a state text means |
| `blockers/teach.py` | words taught for one run, the line to copy, and `--teach` |
| `blockers/verify.py` | two periods compared: did the change happen, did it bring more, how do we know |
| `blockers/trace.py` | each record's events in order, and what each gap was |
| `blockers/binding.py` | which step a clause or note speaks of |
| `blockers/causes.py` | why records wait |
| `blockers/economics.py` | money and capacity from the input |
| `blockers/costs.py` | what a change costs |
| `blockers/rank.py` | findings in order, shared capacity given out once |
| `blockers/actions.py` | the smallest change, and how to check it |
| `blockers/questions.py` | at most three questions, by what they move |
| `blockers/report.py` | the page and the details |
| `blockers/unweighed.py` | what a removal did not weigh and which fields are not read |
| `blockers/shown_as.py` | pages name who said something, never an id |
| `blockers/wordless.py` | what can be seen without the words |
| `blockers/facts.py` | every open yes-or-no question, for one line |
| `blockers/readers/` | the optional model reader and its stored replies |
| `blockers/scenarios.py` | the same records with other figures |
| **Second tool** | |
| `sop/cli.py`, `__main__.py` | command line |
| `sop/events.py` | the event every adapter returns |
| `sop/ingest_trace.py`, `ingest_wonderbread.py` | adapters for a click log and for the public demonstrations |
| `sop/clean.py`, `segment.py`, `instances.py` | doubles out, events into runs |
| `sop/words.py`, `similar.py` | which runs are the same work |
| `sop/procedure.py` | the procedure with its evidence |
| `sop/pipeline.py` | the steps above in order |
| `sop/vision.py` | optional reading of screenshots; showing what was read from video frames |
| `fixtures/t2/video/` | stored readings of three video files, and the script that takes the frames |
| `sop/evaluate.py` | compares with the dataset's labels, after the result exists |
| `sop/report.py`, `page.py` | the written result |
| **Shared** | |
| `common/ids.py`, `schema.py`, `overrides.py`, `runinfo.py` | finding ids, schema check, `--set`, the run block |
| `config/` | words and steps, what-if changes, thresholds of the second tool |
| `schemas/` | input and output of both tools |
| **Proof** | |
| `harness/run.py`, `load.py`, `compare.py`, `report.py` | read the case files, run them, hold results against them, write the scorecard |
| `harness/generate.py`, `scale.py` | businesses with a planted truth; timing of both tools |
| `harness/scenarios.py`, `score.py` | count how the written scenarios come out; hold each page against its truth |
| `scenarios/` | the written scenarios and their generator |
| `cases/` | inputs with their expected results |
| `fixtures/` | sample inputs and public demonstrations |
| `examples/` | results from a real run, held current by a test |
| `tests/` | unit and end-to-end tests; `tests/judged/` holds notes and businesses whose right answer an AI agent worked out from the input |
| `docs/` | how it works, the second tool, prior work, models as readers, this list; `docs/requirements.md`: what was asked and where it is |
| `.github/workflows/check.yml` | manual run on three systems and three Python versions |
