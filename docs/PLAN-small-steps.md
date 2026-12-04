# One small step, checked, then the next; other ways before asking; what a model reads fit to the model

The owner said on 2026-12-04, while the Phase 10 walk-through went on:

> It may be most effective, since visionclaw is mostly running very small models, and this goes for everything across
> the board, from coding, skills, memory, scratchpad, agentic tasks both single and multistep etcetera, visionclaw should
> give the model a small thing to do, agentic task, code, answer a question, memory, scratchpad, and so on, then test and
> verify that each small bitesize item has been properly completed, move on, rinse and repeat so to speak. same goes for
> learning new windows, apps and controls, writing addons, building and compiling addons, skill chains, and more. the
> model context-window must also be taken into account. If you agree with me on this, implement this into visionclaw.

> this goes for everything visionclaw does, including web analysis and website, browse and focus mode and UIA fixes,
> however, the core nvda source code must not be touched.

> so visionclaw must verify that each little step that the model did actually works and does what it must do before it
> moves onto the next step, if not, the model must try something else several times before asking the user what to do,
> and each time, test, verify, test, verify, and so on.

Asked the same day, he chose:

- **Other ways for a step that changes something**: "Yes, if nothing changed". Another way is tried by itself only where
  the read-back shows that everything is as it was; a step that changed something part way stops and asks, as before.
  Every change another way makes is still asked about as the user's settings say.
- **How many ways before asking**: "By model and computer". Plain code chooses from how fast the model really answers
  here (which follows from its size, quant, where it runs and the thinking effort): at least 3, up to 5, fewer where each
  try is slow.
- **Measuring**: "Yes, when it is done": every routing and answer set, before and after, with the smallest and the
  largest model on his disk, on one frozen copy of the code.

## What is there already (read in the code on 2026-12-04)

The rule "One small thing, then check it, then the next" of 2026-11-23 is in `CLAUDE.md` and in the code: every tool that
changes something declares its read-back (`readback=`, `tests/test_readback.py`, `PENDING` empty); add-ons, PowerShell,
corrections of VisionClaw's own code and native helpers are written one small piece at a time, each checked
(`codeplan`, `pswriter`, `psloop`, `diagnose`, `nativebuild`); a chain's links are judged by plain code
(`skillchain.verdict`); a window is learned with one small question at a time, each answer checked (`windowlearn`).

What is missing:

1. **A failed step is tried again only in its own form** (`agent.runStep`: 1 to 3 tries by the reasoning level, then a
   hint and one more), and then the user is asked (`orchestrator._onFailure`). Only a step that looks gets another way
   (`_nextWays`, `planning.NEXT_WAYS`, `step.otherWay`). The categories of `claw/errors.py` say for every kind of failure
   what comes next (`OTHER_WAY`, `RETRY`, `CORRECT`, `ASK`, `STOP`), but the step loop reads none of it; only PowerShell
   (`psloop`) and a chain's looking links (`orchestrator`, `RETRY`) do.
2. **What a model is given to read is the same for every model**: `tools.RESULT_CHARS` 1500, `agent.RESULT_CHARS` 500,
   `worksheet.RESULT_CHARS` 500, `skills.GUIDE_CHARS` 520, `scratchpad.FED_NOTES` 3, `lookup.BUDGET` 1150,
   `recall.BUDGETS`. The context window of a call grows to fit what is sent (`llm._context`, `runtime.contextFor`, up to
   32768 tokens), with no ceiling from the model or from the memory this computer has.
3. **Not audited for the check after every small step**: web analysis and pages, browse mode and focus mode, the fixes
   for websites and programs (UI Automation and the rest), the steps of learning a window, a memory or a scratchpad line
   written.

## Parts, one at a time, each with its tests before the next

- [x] **S1. Other ways before asking** (built 2026-12-04; tested with stand-ins and a scripted model in `tests/test_tries.py`, eight cases each seen to fail on the old code where it is new behaviour; not measured with a real model, not run inside NVDA) (`claw/tries.py`, `orchestrator`). After a step failed and its own tries are spent:
  plain code sorts the failure (`errors.sort`). `STOP` (a stop, a no, a fault, a refusal, access denied) and `ASK` are as
  before. Otherwise, where nothing changed (the tool only looks, or its read-back found its change not there and
  `step.changed` is empty), another way is tried, checked like every step: `RETRY` the same again after a short wait,
  once; `OTHER_WAY`, `CORRECT` and unknown: another job for the part. Which job: among the jobs offered for the part and
  not tried for it, a job that changes something only where the part's own words point to it (`planner.hinted`); a model
  that is not one of the very smallest chooses among them in one small form with "none"; the very smallest get plain
  code's first. At most `tries.ways(...)` ways for a part, the first included. The user is told each way and why the one
  before did not work; where none worked, the question names the ways tried. Tests with a scripted model and stand-in
  tools, each written to fail first.
- [ ] **S2. What a model reads, fit to the model** (`claw/reading.py`). One place that says how much of each kind a call
  is given, from the model's facts (catalog: size, small, mixture of experts, whether suggested), its quant and the
  context the engine has for it here, and a ceiling so that a question never needs more context than this computer can
  hold for that model. The smallest models keep what they were measured with; the limits above read from it.
- [ ] **S3. The audit**: the check after every small step, read in the code for web analysis, browse and focus mode, the
  fixes add-ons, learning a window, a memory and a scratchpad line; each gap fixed by plain code with a test that fails
  first, or written down with why not. NVDA's own code is never touched; every change lives inside the add-on.
- [ ] **S4. Measured** with the smallest and the largest model on the owner's disk (`tests/eval_all.py` before and after,
  frozen copy), and the live scripts that S1 to S3 touch. Kept only where no set gets worse; what was not measured is said.

Each part ends with `python tests/run_all.py`, a commit, a push and, where the owner gets a build, a test build as a
pre-release (`CLAUDE.md`, "Releasing", point 6).
