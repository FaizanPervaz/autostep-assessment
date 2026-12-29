# Cases

## Businesses written before the program was run on them

They were written by separate AI agents: most had not looked at the code, the reviewer and one engineer had
(marked), with the expected figures worked out from the input before the first run.

Each was judged once, unseen, before it became a case. That first result is kept here; the case files ask only for
figures and for no wrong delete, not for the wording of the page.

| Business (input file) | First result |
|---|---|
| order_desk | failed: the wrong action was advised and one wait that was not one was reported; figures right |
| veterinary_lab | failed: advised deleting a four hour incubation that the rules require; figures right |
| physio | passed |
| garage, lettings | failed: no money stated because a step that no record has was assumed; no wrong delete, figures right |
| certificates | failed: a required release was called too long and priced; no wrong delete |
| bakery | failed: a blocker was made out of a required cooling time; no wrong delete |

veterinary_lab: after its first judging, `policy_applies_to` was added to the input (it names the step a policy
entry speaks of). The file as first written does not have it.
