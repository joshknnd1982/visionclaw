# Part 06 - Skill chains: up to 10 skills working together

Part of `C:\Users\joshk\VisionMate\docs\skillschain.md`. Read Parts 01 to 05 first (and look at Part 07: the chains need the core upgrades). Phase 7 builds this part.

The owner (2026-11-20): "intelligent skills chaining which includes a special helper to parse up to 10 combined skills which can work with each other and interact across skill sets in many different ways,
breaking them down into small bitesize chunks combined with memory and scratchpad of visionclaw, and the above powershell tool usage, where multiple skills and even multiple local models work to accomplish the user's needed task."


> **The owner, 2026-11-20, while Phase 3 was built**: "all skills and skill combos can take advantage and use powershell if and when needed." So a skill may name the PowerShell jobs (`ps_look`, `run_powershell`) among its `uses`, and a link of a chain may be an ability (Part 03). Built in Phase 3 for single skills: the jobs a fitting skill names are offered to the model that chooses also where the request's own words name no ability (`planner.offered(also=)`, `planner.fitted(also=)`), and never to a plan a model writes itself. Whatever PowerShell a skill or a chain leads to goes the one way of `claw/psflow.py`; a skill stays text and never takes the question away. For chains this is to be built in Phase 7; which built-in skills name these jobs is Phase 8's.

> **Built in Phase 7 (2026-11-20). Where this box and the text below differ, this box says what the code is.** What was tested and measured is in `docs\STATUS.md`, "PowerShell, tools, scopes and skill chains: Phase 7 of the plan"; the rules that keep it sound are in `CLAUDE.md` ("A request of several things is worked as a chain of small links").
> - **The files**: `claw/skillchain.py` (everything about chains as plain code), `claw/chains/` (ten folders with a `CHAIN.md` each), `chaintools.py` (the tools `chain_info`, `save_chain`, `manage_chain`), and the chain stage of `claw/orchestrator.py` (`_fileChain`, `_compiledChain`, `_chainStart`, `_beforeLink`, `_afterStep`, `_checkLink`, `_otherWay`, `_keepChain`). The user's chains are in `data/chains/<name>/CHAIN.md`, with `chains.json` for those turned off; a portable copy carries them. Tests: `tests/test_skillchain.py`, `tests/test_chain_run.py`, `tests/chainstandin.py` (stand-in tools and a scripted model), `tests/live_chain.py`; the sets `tests/eval/requests-chain.json` and `requests-chain2.json`.
> - **Section 2 and 4, where chains come from.** There is no one `parse(request, ctx)`. (1) A **chain file** is started by plain code (`Chains.choose`) or by its name ("run the chain ...", `skillchain.named`) and made ready by `fromFile`; no model chooses a chain, and the model that chooses a job is never given chain titles. (2) A **plan of several things** is made exactly as before (`consensus.agree`: the split, the router, the models' choice, the agreement), and then `fromSteps` wraps it: each part of the request becomes a link that carries the plan's own steps, untouched. `worth` says whether it is worked as a chain: three things or more (`CHAIN_FROM`), a thing that leans on the one before it, a guard or a check that applies, or a PowerShell link beside another. Otherwise no step gets a link and the request runs as before. A plan a model wrote itself, and a plan of more than ten things, is never made a chain. (3) A chain **made in words** is `fromWords`: every thing the user says must be a job the planner's own plain rules are sure of (`planner.decided`, or a hint the words point to strongly); else the thing is named and nothing is saved. A model takes no part.
> - **Starting words** (`skillchain.hit`): a phrase of two words or more that is in the request word for word, or a phrase with three telling words (`ANY_ORDER`) that are all in the request in any order. Two telling words in any order were tried first and started the chain for opening a program for "check the recycle bin, then ... open my documents folder". Never one word; never for a how-question or a why-question; a chain with `inputs:` only where they are in the words. So the starting words are narrower than a skill's, on purpose: a wrong start of a chain is a run of several steps.
> - **Section 3, CHAIN.md as built.** Header: `name`, `description`, `when`, the scope lines and `type` (as a skill has), `needs tools`, `risk`, `lands`, `log`, `guards` (rule names or skills), `verify` (for every looking link that names no check), and two that the plan did not have: `inputs:` (`folder`, `file`, `tool`: read from the request by plain code before the first link and handed on like any slot) and `drop:` (words cut from the request, with the starting words, before a link is given the rest). A link line is `- id: clause; clause`, with: `recipe NAME` (or `recipe a or b`: the one the link's words point to), `ability SLUG` (checked to exist; the link still runs through its job's tool), `tool NAME` (one tool that only looks; a tool that can change something is refused alone), `words` (with `{rest}`, `{before}`, `{after}`, an input's name, a slot's name, `{item}`), `title`, `skills`, `role`, `reads`, `writes name:kind`, `if NAME` / `if not NAME` (a slot holds something or nothing), `each NAME`, `asks TEXT`, `needs ID` (done only where that link was really done), `verify KIND`, `fallback RECIPE`, `guards`, `says TEXT` (a sentence plain code adds to the answer when the link was done), `quiet` (its result is handed on, not told). The plan's `if` by the three kinds of condition is not a clause: those conditions are read from the user's own words by `planner.conditional`, as before, and their steps are links like any other.
> - **Section 4, relations.** The new lines of a SKILL.md are `gives:` and `takes:` (not `needs:`, which `skills._ALIASES` already reads as `needs tools`), `works with:`, `after:`, `before:`, `guards:`, `verifies:` and `check:`. `guards:` names rules of `skills.GUARD_NAMES` (only looks, no secrets, no buying, no deleting, no power, no downloads, stay in program, ask every change); `check:` one of `skills.CHECKS` (found, numbers, changed). Plain code has each rule (`skillchain.GUARDS`, `verdict`); a skill stays text. **No built-in skill has any of these lines yet**: which skills get them is Phase 8's, with a measurement.
> - **Skills per link** (`skillsFor`): the skill that speaks most about the link, chosen by the link's own words and its own place (`Skills.choose(link words, where)`), and at most one that helps (a skill the first names in `works with:`, else the next that fits, else one chosen for the whole request that is made for this place). At most `MAX_CANDIDATES` (10) skills in a chain; one more is left out with a note that is said. Each link's steps are given `skillchain.guide(link)`: its own skills in one share of `skills.GUIDE_CHARS`. A file's link may name its skills.
> - **A place for each link** (`placeFor`, `_beforeLink`): before the chain runs, a link has the user's place up to the first link that may move them (it changes something, or its words go somewhere else); after that the place is read again when the link starts (`orchestrator.here`), and the link's skills are chosen again for it. So a request that opens something first no longer runs wholly without a place.
> - **Section 6, roles and order.** `roleFor`: plain code (`none`) where code fills in every field of every form of the link, the model that writes code (`other`) for the jobs that write or check code, else `lead`; `hard` can be written in a file and is only a label today: the tools themselves ask for the model for hard cases. `order` and `schedule`: a link comes after the links whose slots it reads, those it `needs`, and the check it depends on; **a link that changes something keeps the place the user's words gave it**; among links that only look and are ready at once, the one whose model is in memory comes first (`runtime.loaded`; item 16's `runtime.cost` was not needed); a skill's `after:` and `before:` are wishes that give way to all of that. A step that was moved is said. Links run one at a time.
> - **Section 7, slots.** `slotValue` reads a slot's value from a link's result by plain code: a fact of the slot's own name that the tool gave beside its sentence, else by kind (the one file a result names or the first of several, marked as a part; the names of a list; the lines; the one number; yes or no; a text, or the part that matters). Where plain code cannot tell, the lead model is asked in one small form (`SLOT_SYSTEM`), never one of the very smallest, and `checkedSlot` keeps its answer only where every number and name in it is in the result. A link whose slot could not be filled is run once more where it only looks; then every link of a chain file that needs the slot is left out with a sentence. In a chain compiled from a request, the slot of a thing that leans on the one before it is filled by plain code only (`link.soft`): where the result names no one file, nothing is asked and nothing is run again, and the link is given what was found as before. `filledIn` puts a slot into a link's words; `leaning` says "it" as the one file the link before found, and never where "it" points at nothing ("what time it is").
> - **Section 5, the interactions as built**: handoff (slots), enrich (the helping skill), guard (`violation`, before the link runs; the sentence names the skill), verify (`verdict`: found, numbers, changed, differs, same, window; it can turn a result into a failure), fallback (`fallback` in a chain file, as a link of its own in the failed link's place; a compiled chain keeps `planning.NEXT_WAYS` as before), fan-out (`each`, at most `MAX_FAN` = 8, the rest said), gate (`if` on a slot; and the three kinds of condition from the user's words as before), explain (the answer step, with the chain's own sentences in the skills' share), model switch (roles), iterate (a PowerShell link is one link; its rounds are inside its tool). The last-resort gate is Phase 8b's.
> - **Section 9, asking and telling.** The overview (`skillchain.overview`) is always said before the first link. It is a question (Go ahead; Change it; No, do nothing) only for a chain of four links or more (`ASK_FROM`), not for every chain that changes something, as the plan had it: a chain of two or three links is the user's own short request, and each changing link asks for itself anyway. The user's choice is the setting `chainAsk` ("long", the default; "always": also every chain that changes something; "never"); it has no control in the settings panel yet. "Change it" leaves a step out, with every step that needs it; doing something differently is a No and a new request. One step event for each link, in the user's own words where the chain was compiled from the request. The healer is plain rules only: once more after a short wait for what may pass by itself, on a link that only looks; then the link's other way; else the user chooses skip, again or stop as before. No model is asked what to do after a failure. A stopped chain is carried on from the link that was not done, with its slots. Where the user is at the end: the strongest `lands:` of the chain and its links' skills.
> - **Section 8, memory and scratchpads.** Each link is given at most two of the user's memories, recalled by the link's own words (`LINK_MEMORIES`); the scratchpad lines for a step are found by the step's own words, as before. After a chain file ran, how it went is counted under `chain:<name>` in `planning.Plans` (never told to the model that chooses, which is only given jobs), and one line is written on the scratchpad of where the user is: that the chain went well, or which looking step failed and how. **Keeping a chain by itself** (after it went well twice) is Phase 7b's; the evidence of a request now holds its links (`curator.Evidence.links`).
> - **Section 10, the ten chains as built**, each with what it lacks against the plan's sentence: (1) Find and read: searches, then reads the first lines of the first file found, not the lines around the match; falls back to the search by name. (2) Why did NVDA do that: NVDA's log, the control in focus, the add-ons through `nvda_info`; no PowerShell facts. (3) Make this program usable: `program_access`, one PowerShell fact about the program (its memory), `fix_program`; no UI Automation tree. (4) Write an add-on with checks: `write_addon` (which checks, reviews and asks inside its tool), then `list_made`. (5) Fix a coded add-on: NVDA's log, then `fix_addon` given the errors. (6) Fix VisionClaw itself: `own_errors`, `fix_self`, `own_fixes`; started only where the user's own words ask (`skillchain.allowed`). (7) Change a setting safely: an **NVDA** setting read, changed, read back and compared; what the read-back shows is said by plain code (`quiet`, `says`), because the real 9B, asked to word it, said "was off, and it remains off" of a setting that had just been turned off; where the check fails, the answer says what the check found; Windows' own settings need abilities that Phase 8 adds. (8) Open or close a program and confirm: one chain for both, the link's recipe chosen by its words; the check reads the open windows. (9) Tidy a folder: size, largest files, duplicates; it changes nothing, and says how to ask for each change. (10) Get a tool and use it: as planned. The eleventh is Phase 8b's.
> - **Section 11, limits** (`skillchain.py`): `MAX_LINKS` 10 (`policy.MAX_LINKS`), `MAX_CANDIDATES` 10, `MAX_FAN` 8, `SLOT_CHARS` 2000 (`task.SLOT_CHARS`), `MAX_CHAIN_ROUNDS` 24 (the loop's own `psloop.TOTAL_ROUNDS`, which already holds for one request), `CHAIN_SECONDS` 15 minutes of work without the time waited for the user, `LINK_SKILLS` 2, `LINK_GUIDE` (`skills.GUIDE_CHARS`), `MAX_CHAINS` 100 of the user's own, `CHAIN_FROM` 3, `ASK_FROM` 4, `ANY_ORDER` 3.
> - **Not built**: learned chains (Phase 7b); a window of their own for chains (they have a read-only view in the skills window, where a chain can be turned off and on; making and deleting is in words or as files); the prompt part `chainHelp`, a source of `look_up` and a knowledge note for chains, and a control for `chainAsk` (Phase 8); a busy job of the kind `CHAIN` (the request's own job says the step); a file `CHAINS-BY-SCOPE.md`; a model as healer; links run at the same time.

## 1. What a chain is, in VisionClaw's own terms

Today (`claw/skills.py`): a skill is **text**; plain code chooses at most 2 (`MAX_CHOSEN`) from the words; their sentences (<= 520 characters) go to the steps of the jobs in their `uses` and to the answer; a skill with `steps:` (<= 6) is run
as the plan only if the request has its starting phrase word for word and asks nothing more. Skills never talk to each other, cannot hand a value on, cannot guard or check another, and cannot be scheduled on different models.

A **chain** is up to **10 links**. A **link** is one small job:

```
link = (id, what it does in words, the recipe or ability it runs (one tool), the skills that guide it (1 main + at most 1 helper),
        the model role that works on it, the slots it reads, the slots it writes, its place (a Where), its guards, its check, its fallback, its condition)
```

A chain is compiled **into the steps the orchestrator already runs** (`planner.recipeSteps` -> `Step`), plus a little data on each step (`step.link`). So the agent loop, the cancel event, the work sheet, the answer and the
learning all keep working unchanged; Part 07 lists the small additions the runner needs.

## 2. Where chains come from

1. **Built-in and the user's chain files**: `claw/chains/<slug>/CHAIN.md` and `data/chains/<slug>/CHAIN.md` (same folder pattern, same override rule as skills: a user's chain of the same name takes the place of the built-in one; a built-in chain
   can be turned off but not deleted).
2. **Compiled from the request**: `skillchain.parse(request, skills, abilities, where, model)` — the **special helper** the owner asked for — chooses up to 10 skills and abilities by plain code and compiles them (section 4).
3. **Made by the user in words** ("make a chain that finds the newest file, reads it, and tells me what it says") — `chaintools.save_chain` reads the words with plain code (`skillchain.wishOf`), shows the result as links in plain words, saves with `confirm`; only
   starting words and links the user said are kept.

## 3. `CHAIN.md`

```
---
name: Find out why a program is hard to use
description: Looks at the program in front, asks NVDA and Windows what they know, and says what is wrong and what could fix it.
when: why is this program hard, why can't nvda read this, what is wrong with this window
app type: any
type: accessibility
needs tools: none
links:
- inspect: recipe check_access; skills stubborn-program; role lead; writes findings
- facts: ability process_facts; reads findings; role none; writes app_facts
- log: recipe nvda_log; skills nvda-log-errors; role none; writes log_lines
- explain: recipe nvda_question; skills what-just-happened; role lead; reads findings, app_facts, log_lines
guards: online-banking-safely
verify: stubborn-program
---
Plain sentences about how the answer should sound for a blind person.
```

(An example for the implementer, never for a model prompt.) Keys: `links:` (each: id; recipe or ability; skills; role `lead`, `other`, `hard`, `none` (plain code only) ; `reads`; `writes`; optional `if` (a condition by the three kinds the project
understands: something is on the screen, a window is open, the Recycle Bin holds something), `fallback`, `asks`), `guards:` and `verify:` (skills that act on the others, section 5), and the usual `when`, `type`, scope lines, `needs tools`, `risk`, `lands`, `log`.
**`check()` runs at load**: every recipe and ability exists; slots written before read, no cycles; at most 10 links; each link's guide share fits; the classes of the links agree with `risk`; tools resolve or are listed in `needs tools`.

## 4. The helper that parses up to 10 skills (`claw/skillchain.py`)

`parse(request, ctx)` is **plain code from start to end**; a model is asked only to choose among options the code found, with "none of these" not offered to the smallest models (`policy.suggest` False).

1. **Candidates**: skills (`Skills.choose(request, limit=MAX_CANDIDATES)`, scope-aware, starting words) and abilities (Part 03 section 3), at most 10 in total after scoring (`MAX_LINKS = 10`); skills that `instead of` each other keep one; a skill that
   needs a tool that is missing is marked so (Part 04 section 7).
2. **Relations**, read from what a skill or ability says about itself (existing fields first, new ones second):
   `uses` (which recipe a skill helps; two skills with the same `uses` are alternatives or guards), `instead of`, `log`, `lands`, the scope lines, **new** `gives:` / `needs:` (slot names), `works with:` (slugs),
   `after:` / `before:` (slugs), `guards:`, `verifies:`, `needs tools:`, `risk:`. A candidate with none of the new lines still takes part: its `uses` and scope are enough (so all 99 existing skills can be in a chain
   on day one).
3. **Compile**: split the request into its things (`planner.plainSplit`, `MAX_PARTS`), give each thing a link or two (a recipe by `planner.decided` or the model that chooses; an ability by `psabilities`), attach to each link the one skill that
   speaks most about it (`skills.applies`) and at most one helper, order the links topologically by their slots and `after:`/`before:` (stable by the order of the user's words), mark guards and verifies, assign roles (section 6), write the chain as
   steps. The result `Chain(links, edges, notes, roles, budget)` is also logged and written into the work sheet's section "Chain".
4. **Budget** (so that a small model never drowns): per link at most `GUIDE_CHARS` of skill sentences, shared if two skills guide it; **never the text of all ten skills in one prompt**; the model that chooses is given the chain's link
   titles, not the skills' sentences (the existing rule: skills' sentences never reach the model that chooses the recipe; `planning.skillJobs` still offers their jobs).
5. **Explain**: the compile step produces one plain sentence per link and a one-line reason ("link 3 needs the list that link 2 finds"), so the user can hear what was chosen and why (P8). A chain the user did not ask for by name is
   announced with "Understood as: ..." as everything else is.
6. **Fall back**: where parse finds one skill or none, the request runs exactly as today (a skill's own steps, or `consensus.agree`). **A chain is used only where it helps**: at least two links that depend on each other, or a guard or verify that
   matters, or a PowerShell link. `tests/test_everyday_skills.py` and `tests/test_eval_patterns.py` must stay as they were.

## 5. The ways skills interact (all of them are plain code, none is a model's judgement)

| Relation | What it does | Example of the shape (for the implementer) |
|---|---|---|
| **handoff** | a slot one link writes is read by the next | a list of files found by a search is the input of "read the newest" |
| **enrich** | a helper skill adds one or two sentences of facts to a link's guide (within the budget) | a skill about how to word numbers for the ear helps every answering link |
| **guard** | a skill's rules are checked **by plain code** against what a link is about to do; a violation stops that link with a sentence | the banking skill refuses to type or read out a password; the privacy skill refuses to read a private window aloud |
| **verify** | a skill supplies the check that decides if another link succeeded (a read-back); the verdict feeds the loop | after a setting is changed, read it back |
| **fallback** | if a link fails or finds nothing, the alternative link (same `uses`, other way) runs; this is the existing `planning.NEXT_WAYS` extended to links | `Select-String` fails, `pocket search_text` answers |
| **fan-out** | one link is repeated for each item of a list slot, **bounded** (`MAX_FAN = 8`, said) | check each of the 5 windows of a program |
| **gate** | a link runs only if an earlier check says so (`onlyIf`: the project's three kinds of condition) | open the Recycle Bin only if something is in it |
| **explain** | a skill words the final answer from the slots | every chain ends with the answer step as today |
| **model switch** | a link runs on another role (section 6) | vision reads a picture, coder writes a script, hard-case model repairs it |
| **iterate** | a link is a PowerShell loop (Part 03 section 7) | one link, several rounds, the chain sees one result |
| **last-resort gate** | a link or skill marked `last resort` is in the chain only after the gate of Part 10 section 3 opens, and is always last in the order | a native deep-query helper comes after the PowerShell deep query found nothing |

Interactions never widen what is allowed: a guard can only forbid; a verify can only judge; an enrich only adds facts; a fallback uses only recipes and abilities that were already offered where the user is; **every changing link still asks**.

## 6. Multiple local models: roles and scheduling

- Roles are the ones VisionClaw has: `lead` (`VISION`: chooses, fills forms, words answers), `other` (`CODER`: code, PowerShell, hints), `hard` (the 14B model for hard cases, never suggested for everyday work, only with the user's yes),
  and `none` (plain code only: parsing, ranking, rendering, reading back). **One model for both jobs**: every role is that model and nothing is called "the other model" (`policy.roleName`).
- A link's role comes from its kind: choosing and filling forms -> lead; writing PowerShell or add-on code, giving a hint, reviewing -> other; a piece that failed twice -> hard (asked); reading, ranking, matching, rendering -> none; a question about
  a picture -> lead (the model that sees); an answer in words -> lead.
- **Model-aware scheduling**: where two links are ready at once (no slot between them), the scheduler prefers the one on the model already loaded (`runtime.loaded(role)`), because starting a model takes seconds to a minute on a large one (`runtime.ensure`); it never reorders links that depend on each other, never changes
  what the user asked, and tells the user nothing it did not do. With two engines side by side the schedule is the same (links run one at a time: the user hears one thing at a time; real parallelism is a later, measured option).
- The user's choice stays the user's: `modelpick` ("mine" by default) decides which models fill the roles; the chain only uses them.

## 7. Slots (what links pass on) and the work sheet

- A slot is `name: kind` with a kind from `text`, `lines`, `number`, `path`, `bool`, `names`; **size-capped** (suggested 2,000 characters; a larger result is kept whole in the work sheet and a slot holds the relevant part and says so).
- A link's tool result is text (and, after Part 07, structured data). **Plain code fills a slot first** (a regular expression, the lines, a JSON path, a count, whether the exit code was 0); where it cannot, a small model fills it by a constrained form
  ("write only the value, taken from this result"), and **plain code keeps it only if its keys, numbers and names are in the result** (`scratchpad.checkedNote` method). A slot that could not be filled stops the links that need it, says why, and
  runs the producer once more before asking the user.
- The work sheet gets a section "Slots" (name, kind, value, which link wrote it) and each link a section; `worksheet.relevant` learns links: **a link is given the slots it declares and the guards that apply, nothing else** (plus its own part's results
  as today). A link a model planned itself, or that says "it" or "there", is given what it needs from the slots by name, not everything.
- `Tool.autoForm` gets a slot source (`auto=slot("files")`): a form field filled from a slot **by code**, so a small model never copies a value from one result into the next.

## 8. Memory and scratchpads in a chain

- **Per link, never per chain**: each link recalls the user's memories by **its own words** (`memories.recall(linkWords, program)`), the program's scratchpad lines by its words, topics and scope (`Pads.notesFor`), the notes by gate. A memory about how the
  user likes answers (`helpWanted`) goes to the answering link.
- **Writing down**: after a looking link with a long result, the checked one-line note (`_noteDown`) as today; at the end, chain-level lines on the program's learning scratchpad written by plain code: "For '<request>', the chain <name> went well" or
  "... the link <id> failed because <category>" (never a line about a step that changed something, the existing rule), subject to trust and set-aside as other lines.
- **Plans learned** (`planning.Plans`): the key is the request's words (by concepts); the value is the chain slug and how it went (Laplace); **a remembered chain never decides alone**: it is offered to the chooser as "worked before", and the owner's rule that a single success is not proof stands.
  `planning.outcome` counts a chain as well only if every link that had to work did.
- **Keeping a chain** (Part 11): after a compiled chain went well twice (by `Plans`) the curator's `chain` detector keeps it. At the level **Automatic, tell me** (the default) it is written as a **learned** chain (`data/chains/learned/`, lowest priority among equals, trust-counted, forgettable) with one sentence that says so; at **Ask first** the user is asked once, with its links read out. **A chain the user makes in words keeps its `confirm`.** The request's words are the user's own words either way.

## 9. Asking and telling in a chain

- **Overview first**: when a chain has a link that changes something, or more than 3 links, VisionClaw says what it will do in a few plain sentences before the first link: "I will do this in 5 steps: ... Steps that change something will ask you first."
  (choices: **Go ahead**, **Change it**, **No**; "Change it" lets the user remove a link by number or say what to do differently, then the chain is compiled again). A looks-only chain with up to 3 links just says "following the chain ..." and runs.
- **Each changing link asks for itself**, as it would alone (Part 02); the overview never replaces that question. Guards and `mustAgree` rules are unchanged (`drivers`, power, Recycle Bin).
- **Progress**: one step event per link ("Step 3 of 6: read the newest file"), the existing status updates and NVDA+Alt+P and NVDA+Alt+X; `task.activity` names the link and the model it waits for.
- **Failure of a link** (the SmallClaw self-healer idea, by plain rules first): transient -> retry (bounded); wrong way -> the fallback link; missing tool -> Part 04 ladder; missing slot -> run the producer again; a no from the user -> the links that depend on it are
  `NOT_NEEDED` and the answer says "So this was not done"; anything else -> the user chooses retry, skip or stop (`orchestrator._onFailure`). Only an unclear case goes to the model, as a constrained form with fixed answers.
- **Carry on**: a stopped chain is kept in memory only (`orchestrator.Stopped`, never on disk) and "carry on" resumes at the first link not done; the slots are kept with it and the user is told that what they found may be out of date.
- **Where the user is at the end** (`landing.sentence`) is said as for every request; a chain's `lands:` is the strongest of its links'.

## 10. Built-in chains to write first (names are for the implementer; each is data plus a few tests)

1. **Find and read**: search text (pocket or `grep`), list the newest matches, read the lines around the best one, say it.
2. **Why did NVDA do that**: NVDA's log (through `claw/nvdalog.py`), the facts of the object last checked, the add-ons' states (read-only PowerShell facts), an answer.
3. **Make this program usable**: inspect the window, deep query the program with PowerShell (UI Automation tree, bounded), plan the fixes (`appaccess`), ask once, make them.
4. **Write an add-on with checks**: read the request into pieces (`codeplan`), write each, check, review, ask, install through VisionClaw's own store (never into NVDA's folders by a script).
5. **Fix a coded add-on**: read the add-on's code, find the error in NVDA's log, correct one method (`fixMethod`), check again, ask.
6. **Fix VisionClaw itself (only when asked)**: read its own log, say what went wrong, correct one function as data (`diagnose`), ask, say how to undo.
7. **Change a Windows setting safely**: find the ability, read the old value, ask, set, read back, record, say how to undo.
8. **Open or close a program and confirm**: start or close, check the window state, say where the focus is.
9. **Tidy a folder with the user's final say**: list, group, propose, ask for each kind of change, use the Recycle Bin for removals, read back, say what is left.
10. **Get a tool and use it**: find the tool, suggest the closest, ask before the download, install, test, run the ability, tell what was added and how to remove it.
11. **Write a native deep-query helper (last resort)**: exactly ten links, through PowerShell and the tools it finds, with the largest local model; defined in Part 10 section 7. It needs the last-resort gate, so it is never offered by words alone.

## 11. Limits (named constants, tested)

`MAX_LINKS = 10`, `MAX_CANDIDATES = 10`, `MAX_FAN = 8`, slots 2,000 characters, `MAX_CHAIN_ROUNDS` (the total of PowerShell rounds in a chain: 24), a time budget per chain (default 15 minutes of work, said), guides never more than `GUIDE_CHARS` per link,
`MAX_SKILLS` in the user's folder as today. Over a limit, the chain says in plain words what it left out and why; **it never silently drops a link the user asked for**.

## 12. Tests and measuring (Phase 7 and Phase 9)

- `tests/test_skillchain.py`: parse with 1, 2, 5 and 10 skills; more than 10 is cut with a said reason; every relation; ordering by slots; cycles refused; skills that are alternatives; `instead of`; scope per link; the guide budget; model scheduling with made-up
  loaded roles; the compile to steps equals the steps a hand-written plan would have; **a request with no chain value runs as before**.
- `tests/test_chain_run.py`: whole chains with stand-in tools and a scripted model: handoff by code, a slot filled by a model and rejected by plain code when its numbers are not in the result, a guard stopping a link, a verify turning a result into a failure, a
  fallback, fan-out bounded, a gate, a stop and "carry on", a no from the user, the overview and its choices, nothing cut, nothing run without the question.
- `tests/live_chain.py MODELS`: the real models run the ten built-in chains against the stand-in tools and the stand-in PowerShell; read every answer; per model size: how many chains finished, how many links, how long, how many questions to the user.
- `tests/eval/requests-chain.json` and `requests-chain2.json` (held out), written before they are run: requests that need two or more things, with the links that must be in the chain; `tests/eval_routing.py` extended to score chains. Keep a change only if it scores
  better on a set it was not made from.
- `tests/test_one_model.py` extended: no sentence of a chain says "both models" or names a role where one model does everything.

Done when: the parser and compiler pass; ten chains are in; a chain runs end to end with stand-ins; the measured sets show chains help where there is something to chain and change nothing where there is not; the owner's three requests (a long request of several things, a PowerShell
task with a tool missing, a settings change with a read-back) work end to end with stand-ins and are listed in STATUS.md as "not run in NVDA".
