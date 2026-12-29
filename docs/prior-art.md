# Prior art

No code was copied from any of these.

**Causes of waiting.** Lashkevich et al., [Why am I Waiting?](https://arxiv.org/abs/2212.01392) (code:
[waiting-time-analysis](https://github.com/AutomatedProcessImprovement/waiting-time-analysis)) splits the wait between
two activities into batching, resource contention, prioritization, resource unavailability and extraneous factors.
Taken: a wait needs a cause, and several can overlap. Not taken: the split by minutes. It needs the start and end of
every activity, who did it, and working calendars learned from the log. A few records with single times do not hold
that, so the first tool does not claim to know whether a person was busy or away. Added: the policy, people's notes,
money and one decision.

**Value through the limit.** [Throughput accounting](https://en.wikipedia.org/wiki/Throughput_accounting) counts sales
less totally variable cost and looks at the constraint. Taken: extra units stop at the tightest limit, each is worth
price less variable cost, and saved hours are not money. Not taken: its rules for inventory and operating expense.

**Reading recordings.** [WONDERBREAD](https://arxiv.org/abs/2406.13264) reports that the best model recalls 88% of the
steps and judges well whether the goal was reached (F1 0.90), but not whether the exact steps of a procedure were
followed (F1 0.27). Taken: steps are matched by rules that name their evidence. Our figures are not comparable with
theirs: other tasks, far fewer demonstrations.
