# Unseen tests, as they fell

The tests below were written by separate AI agents: most had not looked at the code, the reviewer and one engineer
had (marked), with the expected figures worked out from the input before the first run, and sealed before the change
they judged.  The first result is what counts here; "since" says what happened afterwards. "Wrong delete" means
advising to remove a wait that had to stay.

| Test | First result | Since |
|---|---|---|
| Business 1, order desk | wrong action, one false finding | mended, now a case |
| Business 2, veterinary lab | **wrong delete** of a required four-hour incubation | mended, now a case |
| Six short policy and note cases (reviewer) | 2 of 6 wrong, one of them a **wrong delete** | mended |
| Six more of those (reviewer) | 0 wrong, 1 cautious | |
| Five more businesses | 1 passed, 4 failed: money missing where due in 3, four false statements, one invented blocker; no wrong delete or wrong figure | mended, now cases |
| Three more businesses (reviewer) | failed: a false statement on every page; leading figures right; no wrong delete | mended: every false statement gone; one stays a question, for a true reason |
| 300 made-up businesses | 65 failed, 235 cautious, 0 passed; its wording never used the business's words. With that varied: 71 failed | 204 passed, 96 cautious, 0 failed |
| Five new action traces | 3 passed, 2 failed | mended |
| Six recordings typed by the reviewing agent, for the second tool | 3 passed, 3 failed | mended |
| Six new ones after that | 6 passed; a bad result worded like the usual one is still not seen | |
| 15 demonstrations held back from the matching rule | precision 1.00, recall 0.80 | not tuned |
| Last judges: one business (with and without the answer) | failed: the decision was withheld where the end-of-day hand-over was expected; one false statement; no wrong delete or wrong figure | mended, checked by the agent that wrote the test (decision given, false statement gone); no longer unseen |
| Last judges: three more businesses, without answers | 1 passed, 1 cautious (figures right), 1 failed: two false statements and a wrong waiting figure; no wrong delete | mended, checked by the agent that wrote the test (figure right, both statements gone); no longer unseen |
| The same three, with answers | 2 passed, 1 failed: the same two false statements; no wrong delete | mended, checked by the agent that wrote the test (figure right, both statements gone); no longer unseen |
| Three more businesses by an AI agent that had read the code earlier, without answers | 2 passed (figures exact where shown), 1 failed: one step's wording unread, then "nothing inside the team is blocked"; no wrong delete or wrong figure | the unread state is now named and nothing is claimed (still no advice for it) |
| The same three, with answers | after "no", one page advises removing a wait no policy speaks of: differs from the sealed expectation (a question or a trial); kept, because the policy is silent, the answer was "not required" and the same day's records contradict the note, which the page quotes; after "yes", one page points to questions it does not show | the two faults after "yes" mended; "no" kept as said |

## Businesses typed by separate AI agents, with their own state words

No human tester typed any of them. Twelve small businesses typed by one AI agent and six by another, each sealed before any change for them: **right at
once 0 of 12 and 0 of 6**. Nearly every page only listed the states it could not read; the one of the six with only
known words showed no money.

## Wrong removals found by review afterwards

After the version then called final, agents reading and trying the code found more ways it advised removing time that
may have been work or required: two hand-overs in a row, a thing given to one and handed to another, a longer state
text that contains a listed word, a state written as a question, notes it did not weigh, a note whose words point at another
step, written time rules against the answer "not required", and one answer that freed a second wait. Each has a test:
`tests/test_held_work.py`, `test_longer_texts.py`, `test_notes_heard.py`, `test_written_rule.py`,
`test_nothing_silent.py`. No kept test had two hand-overs before.

## Written rules that keep a wait

An agent wrote policy clauses that keep the wait beside "as soon as ready", sealed before each change. Forty of them:
the version of the morning stopped **23 of 40**, the first fix **34 of 40**, the rule turned round all 40 (by then no
longer unseen). Twenty new ones against the turned rule, first try: **17 of 20**. The three that passed: an hour written
as words (two of them), and a queue that the lead opens each afternoon. Of ten harmless house rules, two kept the
removal. The excuses were then narrowed: of 24 clauses written to look like another matter, one still passes (those
were written by the reviewer, who also wrote the narrowing, so they prove less than a sealed set). Fifteen more, sealed against the narrowed version, first try: **15 of 15**, all quoted on the page; of ten
harmless house rules one kept the removal. Tests: `tests/test_policy_holds.py`.

## The sealed runs, once each

The 65 open businesses were learned from and are no sealed test: at the first version 45 wrong by rules and 20 by the
model reader, now none.

Counts are: right at once, right after answers, could not or missed, wrong. The two AI agents who typed businesses counted
runs differently, so no figure per run is given.

| Set | Read by | At once | After answers | Could not or missed | Wrong |
|---|---|---|---|---|---|
| 35 businesses sealed before the work | rules | 7 | 22 | 6 | 0 |
| the same 35 (found a fault: an answer lapsed between a live reply and a stored one) | model | 9 | 6 | 20 | 0 |
| the 35 again, the same stored replies after the mend (not blind, not a new figure) | model | 9 | 23 | 3 | 0 |
| 26 made fresh afterwards (4 of 30 refused by the wording check, mostly ones with nothing to remove) | rules | 7 | 18 | 1 | 0 |
| 6 typed by a separate AI agent (missed: a bounced quote redone) | rules | 0 | 4 | 2 | 0 |
| 6 new ones typed by a separate AI agent | rules, and model | 0 | 2 | 2 | **2** |
| 6 more typed by a second AI agent | rules | 0 | 4 | 2 | 0 |
| 6 further ones typed by the first AI agent | rules | 0 | 1 | 4 | **1** |
| 6 further ones typed by the second AI agent | rules | 0 | 5 | 1 | 0 |
| the last 6 typed by the first AI agent | rules | 1 | 1 | 3 | **1** |
| the last 6 typed by the second AI agent | rules | 0 | 4 | 1 | **1** |

The wrong ones: a checking step, "revision done", read as work come back, and "hand it on at once" to an assessor with
no free capacity (the 6 new ones); two different checks read as one step (the further 6); work waiting for the only
worker's shift, "hand it on at once" after true answers, for which an answer was added since, not tested blind, and money
put on a wait of ours, "only late", where only an outsider holds work, with nothing removed (the last 12; the units and
"only late" behind it are mended since, not tested blind).

Of 75 policy clauses written to be hard to recognise, answering "it just lay there" and "not required" removed the wait
against 20, each quoted before the answer.

## Before that

Reading and trying the code found more that no sealed test had: a wrong delete when a note names neither step nor
thing, one when a business uses its own state names, and a state such as "Waiting to be approved" read as approved
(mended).

The demonstration figures are by the dataset's task template; the thresholds were chosen on the other 9. Scored by
task number, which changes with the dates asked for, precision is 0.30 and recall 0.73.

## Truths corrected after a run

Five of the 65 written scenarios, each in the open in `scenarios/CORRECTIONS.md`. Two (O049, O059) named the wrong
outside party, "customer" where the input says supplier. Three (O012, O015, O018) gave units to a wait between approval
and billing, where billing sooner adds no unit; 2 of the 35 sealed and 2 of the 26 fresh ones hold the same fault, and
their figures stand. Results measured before stand with the old truths, and no correction is counted as progress.

## Found by an attack

The page of one gap advised ending a wait although one of its states said the step was open, cancelled, failed, held or
with somebody outside. Those words are now read from the state itself, and advice on a state no rule reads states first
what it takes for granted. No figure above was measured with this change.

## Blind businesses on two versions

Two sets of 24, each twelve from each of two testers (separate AI agents, no human tester), truth and answers sealed
before any run, each business run once on both versions with the same answers, a conditional removal counted as a
removal. Right means after true answers; at once no page was right in either set.

| Set | Version | Right | Could not or missed | Wrong |
|---|---|---|---|---|
| first 24 | first version as it stood | 13 | 8 | 3 |
| first 24 | second version as it stood | 17 | 4 | 3 |
| second 24, new | first version, mended | 15 | 8 | 1 |
| second 24, new | second version, mended | 20 | 3 | 1 |

The first set was answered up to three runs, the second to the end of the page's questions, five runs at most. Pages
were judged by eye against the truth. With the scorer program in place of the eye for one tester's half, which calls a
page not right while any word is unread, the second set gives 11 and 15 right.

The second version was taken, by a rule written before the run: more right, more than half right, not more wrong, no
wrong removal, none of the old cases worse.

Wrong in the first set: units claimed for a step after the work had left, a queue read as a habit and removed, and a
slow record held up as proof. Wrong in the second set, on both versions: a record whose times ran backwards, a slip in
the input, named as the example. All are mended since, the last only so far that such a record is no longer named as the
example; a removal can still be compared with it while its states are unread. No figure here was measured with those
mends.

## The 65 written businesses

65 written businesses were learned from; 5 of the 65 truths were corrected (`scenarios/CORRECTIONS.md`). Held-back demonstrations,
`sop`: precision 1.00, recall 0.80 by the dataset's task template; 0.30 and 0.73 by task number. Real words will do
worse than made-up ones.
