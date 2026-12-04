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

- [x] **S1. Other ways before asking** (built 2026-12-04; tested with stand-ins and a scripted model in `tests/test_tries.py`, each case seen to fail on the old code where it is new behaviour; measured the same day with Qwen3.5 2B and 9B on sets of its own, written first, `tests/eval/answers-tries*.json`: right answers up and the user asked less in every run, the numbers in `docs/STATUS.md`; where the step that failed only looks, plain code takes the first looking way since then; not run inside NVDA) (`claw/tries.py`, `orchestrator`). After a step failed and its own tries are spent:
  plain code sorts the failure (`errors.sort`). `STOP` (a stop, a no, a fault, a refusal, access denied) and `ASK` are as
  before. Otherwise, where nothing changed (the tool only looks, or its read-back found its change not there and
  `step.changed` is empty), another way is tried, checked like every step: `RETRY` the same again after a short wait,
  once; `OTHER_WAY`, `CORRECT` and unknown: another job for the part. Which job: among the jobs offered for the part and
  not tried for it, a job that changes something only where the part's own words point to it (`planner.hinted`); a model
  that is not one of the very smallest chooses among them in one small form with "none"; the very smallest get plain
  code's first. At most `tries.ways(...)` ways for a part, the first included. The user is told each way and why the one
  before did not work; where none worked, the question names the ways tried. Tests with a scripted model and stand-in
  tools, each written to fail first.
- [x] **S2. What a model reads, fit to the model** (`claw/reading.py`, `claw/gguf.py`; built 2026-12-04, tested with
  made-up model files, a stand-in runtime and a scripted model in `tests/test_reading.py`, each part seen to fail on the
  old code; not run inside NVDA). One place that says how much of each kind a call
  is given, from the model's facts (catalog: size, small, mixture of experts, whether suggested), its quant and the
  context the engine has for it here, and a ceiling so that a question never needs more context than this computer can
  hold for that model. The smallest models keep what they were measured with; the limits above read from it.
  As built: `reading.MEASURED` holds the eleven amounts VisionClaw was measured with (the old constants, which now read
  from it, and the literal lengths of the prompts that plan again, choose the line that answers, check a request, judge a
  chain's link, and show code back). Every model keeps them, except that a model that is not small (`reading.tierOf`:
  everyday, or the model for hard cases and mixtures of experts), where this computer holds at least 8192 tokens of
  context for it, is given twice as much of what a tool or a step found (`MORE`). Lines (skills, scratchpads, recall),
  the passages for an answer and code stay as measured for every model. The amounts follow the request's two readers
  (`reading.use`, set by `Orchestrator.run`): the model that fills in forms, chooses and answers, and the model that
  writes code. The ceiling: `runtime.contextCeiling` from the model file's own facts (layers, attention layers, key and
  value heads, read from its GGUF head by `claw/gguf.py`, layout from ggml's `docs/gguf.md`), the memory where it runs
  (the card less the model's files, what another model holds there and what is kept free; or the memory Windows has free),
  at most the catalog's `maxContext` of the model that does the job (with one model for both jobs, that model's), never
  less than what the engine starts it with. `LLM._fitted` keeps every question under it: less room for the answer, down
  to half, else nothing is asked and the sentence says why. On the owner's computer (`python tests/live_reading.py
  MODELS`, reading only): Qwen3.5 2B 12,288 bytes a token, 9B 32,768, Qwen2.5 Coder 1.5B 28,672; every model gets the
  catalog's largest context, so nothing changes there but the 9B's and 4B's larger share of what was found. **Not
  done**: the count of bytes a token was not compared with the engine's own count (that needs the engine started alone);
  the quant changes only the room (the file's size), not the amounts; the thinking effort only the answer's room.
- [x] **S3. The audit** (2026-12-04; `tests/test_written.py`, each case seen to fail on the old code): the check after every small step, read in the code for web analysis, browse and focus mode, the
  fixes add-ons, learning a window, a memory and a scratchpad line; each gap fixed by plain code with a test that fails
  first, or written down with why not. NVDA's own code is never touched; every change lives inside the add-on.
  Found already checked: every tool that changes something declares its look and `Registry.call` runs it
  (`tests/test_readback.py`), the web's tools among them; switching browse and focus mode (`run_command` reports what
  NVDA said, else the place read again; a field put in focus mode is checked by its `passThrough`, `gototools`); the
  fixes add-ons (running in NVDA, the file read again, the old one put back where it failed, `accesstools.install`); a
  memory the user asks for (`memories.holds`). **Gaps fixed**: (1) a memory VisionClaw noticed by itself was told as
  "written down" without being read back (`curator._observed` now asks `memories.holds`); (2) a window's layout was
  written with a plain write, which a failure part way could cut, and never read back (`Layouts.keep` now writes through
  `safewrite`, reads the file anew for this window and look, and puts the file back as it was where it is not there;
  `forget` writes through `safewrite` too); (3) a line on a program's learning scratchpad was given back as kept where
  its file was not written (`Pads.learn` returns None unless the file, read anew, holds it), and the orchestrator put it
  on the list of what was learned regardless (now only where it was kept). **Not audited**: what a model's answer about
  a web page says against the page (the answer checks of `orchestrator._answer` apply to it as to every answer); games
  and Electron programs beyond the read-back their tools declare.
- [x] **S4. Measured** with the smallest and the largest model on the owner's disk (`tests/eval_all.py` before and after,
  frozen copy), and the live scripts that S1 to S3 touch. Kept only where no set gets worse; what was not measured is said.
  **Done 2026-12-04** (the numbers are in `docs/STATUS.md`, "Measured with the real models: S2 and S3 before and after"):
  every routing and answer set, 1,461 requests, with Qwen3.5 9B (1,361 before and after, no request better or worse) and
  with Qwen3.5 2B and Qwen2.5 Coder 1.5B (1,331 and 1,332; every routing set the same; three answers on Automatic that
  flip between runs of the same code, run again to tell). So `reading.MORE` is kept. The engine's own count of context
  memory was read and equals `reading.kvBytes` for all four models (`tests/live_reading.py` and a run on the processor
  alone). **Not measured**: S1's other ways, which came into play in none of these requests (a set of its own is needed,
  written first, whose stand-ins fail with everything left as it was); Qwen3.5 0.8B and the model for hard cases (not on
  the disk); a computer where the ceiling binds (S1 was measured afterwards on sets of its own; see S1 above); `tests/live_orchestrator.py` (not run this time; it has requests of its own, with
  the stand-in tools the answer sets use); anything inside NVDA.
- [x] **S5. VisionClaw corrects its own mistakes in more places** (asked 2026-12-04, during S2; every point below built
  the same day with a test that failed on the old code, except where it says not built; the details are in
  `docs/STATUS.md`; none of it run inside NVDA). The owner said: "in
  addition to what is currently being done to make visionclaw even smarter, find other ways to make visionclaw to
  autocorrect its own errors during various tasks, from memory, focus and browse mode, websites, webUI, chrome and
  firefox-based browsers, electron apps, games, scratchpad, skills, skill chains, writing code, addons, agentic tasks,
  learning tasks, and so on. Visionclaw should be able to iterate and improve upon itself by using the latest llamacpp
  and local offline qwen and gemma AI models, always deferring to the user's model choice and the user updating to the
  latest llamacpp." What is there already: S1 (other ways before asking), the read-back of every tool, add-ons and
  PowerShell corrected piece by piece, a chain's links judged by plain code, lines that mislead set aside by their trust.
  Ways found while S2 and S3 were done, each to be built with a test that fails first and measured where a model is in it:
  - **Browse mode before typing**: typing into a page's field in browse mode is refused today (`verify.typing`). Where the
    words ask to type into a field that is there, put that field in focus mode the way NVDA's Enter does
    (`gototools`, checked by `passThrough`), then type and read back, and say so; nothing else changes.
    **Asked on 2026-12-04, the owner chose "Yes, and say so"**: only where the words ask to type into a field that is
    on the page; the answer says that the field is now in focus mode and how to get back (Escape or NVDA+Space).
    **Built 2026-12-04** (`nvdatools.typeText(asked=)`, `webField`, `intoFocusMode`; `verify.fieldWords`).
  - **A click on a web page that did nothing**: where the picture and the page did not change, activate the same element
    the way NVDA does (its own action) once, read back again, and say which worked; kept per site as data (as
    `direct.AppWays` keeps it per program), so that the working way comes first next time. Chromium, Firefox and
    Electron programs alike, since all three give NVDA a virtual buffer. **Read in the code on 2026-12-04**: on a web
    page `click_item` already uses NVDA's own activation (`webtools.activate`, as Enter in browse mode), so the other way
    is the real mouse in the element's middle (`Screen.pointOf` brings it into view). A picture that did not change is
    no proof that nothing happened (a button that adds to a cart and shows it elsewhere), and a second click could do
    the action twice: so the other way is offered in a question at that moment, never tried by itself, and kept per site
    only after it changed something. **Built 2026-12-04** (`nvdatools.clickOtherWay`, `readback.otherClickText`): asked
    at that moment, never tried by itself, kept per site only where the mouse changed the picture, never in a private
    place.
  - **Deep learning, deep inspections and the fixes made from them** (the owner, the same day: "this includes deep
    leanring, deep web inspections and making various accessibility fixes in various ways according to deep learning and
    deep inspection results of websites, apps, windows, controls, various webUI interfaces, games and more"). Today a
    fixes add-on is checked to run and to hold its fixes, not to have fixed anything. After a fix is made: inspect the
    same page or window again, quick, and check by plain code that each finding it was made for is gone (the control
    now has its name, the jump lands on its element, the state is said); where one is not, try the next kind of fix
    for it (`fixes.py`'s kinds, the least risky first: a name from what labels it, then from its picture), each checked,
    and say which worked and which did not. What a deep learn of a window found (its parts, unnamed controls, drawn
    controls) feeds the plan of fixes for its program (`appaccess`) as data, and a part a later learn finds changed
    marks the fixes made for it to be checked again. A game's or a canvas's fix (read from the picture) is checked by
    reading the picture again. **Built 2026-12-04, in part** (`audit.fixHolds`, `otherRules`, `checkedText`;
    `accesstools.afterFix`): the page or window read again after its fixes, each fix said to hold, not to take, or not to
    be told, and a name that did not take tried again by a rule from another fact of the control's code. Not built: a part
    a later learn finds changed marking its fixes, and a game's or a canvas's fix checked by its picture.
  - **A chain's link that failed**: give it S1's other ways, as a step of a recipe has them (today only a looking link
    is tried once more). **Read in the code on 2026-12-04**: `orchestrator` leaves links out of `_tryOther` (`link is
    None`), and rightly for now: a link hands what it found to the next link through slots (`skillchain.slotValue`,
    `_afterStep`), and the steps of another way (`planner.recipeSteps`) carry no link, so the next link would find
    nothing. To build: the other way's steps carry the failed link, so that its check and its slot apply to them; with a
    case in `tests/test_chain_run.py` where the next link uses the value the other way found. **Built 2026-12-04**
    (`orchestrator._linkOtherWay`, `_otherWay(recipe=)`; section 5b of `tests/test_chain_run.py`).
  - **A learned skill, chain or instruction that keeps failing**: set aside earlier, and say so once, where the same
  category of error comes back with it (trust exists; the category is not used yet). **Built 2026-12-04**: a learned skill
  or chain with which the same thing went wrong twice in a row (`errors.sort`'s first category of the request; not
  "unknown"; a request that went well between them starts over) is set aside at once, whatever its trust
  (`learned.SAME_WRONG`, `Journal.judge(category=)`, `curator.judge(categories=)`). Instructions for answers and memories
  plan no step, so only their trust sets them aside, as before. What was set aside, for either reason, is said once, with
  the next answer that tells nothing else learned (`curator.asideText`, `asideToTell`), and not at the level Quiet.
  `tests/test_learning.py` (the case failed on the old code); both replayed learning sets still behave as written.
  - **The engine** (**built 2026-12-04** for a model that starts on no choice of graphics: after what the engine said, the
    engine in use by its name and, where an older engine is here, the words that go back to it, without saying that the
    engine is at fault; `engines.startFailed`, `runtime.startFailed`, `engineupdate.Keeper.olderName`;
    `tests/test_runtime.py` and `tests/test_engine_update.py`, each case failed on the old code. Not built: answering
    wrongly, which plain code cannot tell): where a model of the user's choice fails to start or answers wrongly after a newer llama.cpp, say
    which engine was in use and offer "switch back to the older engine" (exists) in the sentence; never change the
    user's model or engine by itself.
  - **Gemma models**: the catalog is all Qwen by the owner's decision of 2026-11-17, and Gemma 4 (E2B, E4B, 12B, a 26B
    mixture of experts with about 4B at work, 31B; its cards on Hugging Face say Apache 2.0, read 2026-12-04, Q4_K_M and
    Q6_K at Unsloth) would need his yes for the family, the sizes and the publisher, the licence read on the day, and the
    engine's `llama.dll` checked for its architecture (`gemma4`). **Built 2026-12-04**: 24 entries (each with its
    abliterated twin from mradermacher, by the standing rule), a family of its own (`catalog.isOtherFamily`), never
    suggested, not in `models.json`; not downloaded or run.
    **Asked on 2026-12-04, the owner chose "Small ones and the MoE"**: E2B, E4B and the 26B mixture of experts, both
    quants, from Unsloth, never suggested until measured; the 12B and the 31B dense models are left out (above the 9B cap
    for everyday dense models). The licence and the engine's support are read again on the day they are added.
  - **VisionClaw correcting its own code without being asked**: today it does so only when the user asks
    (`claw/diagnose.py`, the rule in `CLAUDE.md`); offering it after the same error of its own comes back is a change to
    that rule and needs the owner's yes.
    **Asked on 2026-12-04, the owner chose "Offer it, once per error"**: when the same error of VisionClaw's own comes
    back (the same place in its code, twice), one sentence after the answer offers it, said once for that error and at
    most once a day; nothing is read or corrected until the user asks in words, and a correction is still asked about.
    **Built 2026-12-04** (`diagnose.faultPlace`, `Faults`; `orchestrator._ownFault`).

Each part ends with `python tests/run_all.py`, a commit, a push and, where the owner gets a build, a test build as a
pre-release (`CLAUDE.md`, "Releasing", point 6).
