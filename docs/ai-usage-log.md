# AI usage log ("curb your AI")

**Rule I followed:** AI proposes, I decide. Every AI-generated file was read, run, and tested before it stayed. AI output counts as a candidate until a test or a run proves it.

**Tool used:** Claude (Anthropic), as a coding and drafting assistant, working from my Assignment 1 and 2 documents and the Final Project guideline.

## Where AI was allowed to help, and where it was not

| Allowed (reviewed by me) | Not allowed (by design, enforced in code) |
|---|---|
| Draft code, tests, docs, diagrams | The product's AI suggesting flags is advisory only |
| Propose edge cases for the rules matrix | Any AI path that completes a review stage |
| Diagnose test and UI defects | Any AI path that sets Ready to Launch |
| Draft this log's raw material | Merging, publishing or submitting without my review |

## Material AI assistance, validation, and what was changed or rejected

| # | What AI produced | How I checked it | Outcome |
|---|---|---|---|
| 1 | First implementation of all components from the Assignment 2 design | Ran the test suite; read `service.py`, `gate.py`, `auth.py`, `ai_assist.py` line by line | Accepted after DC-1 to DC-6 (docs/design-changes.md) where design text and code disagreed |
| 2 | Test suite (rules matrix, roles, override, audit, clock, failure paths) | Mutation check: 10 deliberate code breaks, all caught except one | One survivor was an *equivalent mutant* (override row deactivation duplicates the revision filter). Kept both guards, documented in `scripts/mutation_check.py` |
| 3 | Web UI | Opened it in a browser and clicked through every role | **Defect found by looking, not by tests:** the asset page printed the word "null" (`replaceChildren(null)`). Fixed with a filter; tests could not have caught this, which is why manual review matters |
| 4 | Run instructions | Started the server from a clean state | **Defect:** `python -m stagegate` failed without `PYTHONPATH=src`. Fixed by documenting `pip install -e .` and adding a Makefile |
| 5 | Architecture diagram (first graphviz version) | Looked at the render | **Rejected:** overlapping clusters and floating bars. Redrawn by hand-placing boxes in four iterations until no label overlapped |
| 6 | Keyword list for the AI suggestion | Tried sample copy | Kept as a transparent heuristic. I did **not** claim it is a language model |
| 7 | Report text | Read for claims the code cannot support | Removed any claim not backed by a test or a run; NFR-05 and NFR-09 are reported as *not verified* |
| 8 | First architecture diagram used a generic six-stage pattern from my Assignment 2 text | Compared it with the course's Guide to Canonical Architectures | **Changed:** this project is Canonical Architecture (6) Case and Workflow Intelligence. Redrew with the course element names and added the missing Task + Queue view in code (DC-7) |

## Review sign-off (to be completed by the developer before submission)

- [ ] I read `src/stagegate/*.py` (about 1,000 lines) and can explain each module
- [ ] I ran `make test`, `make mutation`, `make demo` myself
- [ ] I clicked through the UI as each of the six roles
- [ ] I can explain why `ai_assist.py` has no path to the database
- [ ] I replaced the repository and demo placeholders in the report and README
