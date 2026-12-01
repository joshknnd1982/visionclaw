# Part 03 - Writing PowerShell with small models, and iterating until it works

Part of `C:\Users\joshk\VisionMate\docs\skillschain.md`. Read Parts 01 and 02 first. Phases 3 and 4 build this part.

The owner (2026-11-20): "this will greatly enhance the ability of small 1b to 9b AI models to use all kinds of tools." "AI models must iterate when using windows
powershell." "visionclaw must be able to write powershell scripts to change OS and app settings, open and close apps, deep query apps, deep query NVDA ... and addons,
use powershell to help code addons and fix coded addons and fix visionclaw itself, and more." "read both input and output from powershell, always being fed back to the
visionclaw AI model, skills including skills combinations, modded smallclaw, memory, scratchpad, to iterate and work."

> **Changed in Phase 0 (2026-11-20). This box wins over the text below it where they differ.** The owner's answers are in the master file, section 6; what was found on his computer is in its section 8 and in `docs\STATUS.md`.
> - **Every script is written for Windows PowerShell 5.1** (D3: PowerShell 7 is not installed and not in the catalog). Measured in 5.1: `&&`, `?:` and `??` are parse errors, so the checker catches them before anything runs.
> - **The stall watchdog is on by default** (D8, not the default the plan assumed), with a setting to turn it off; never for the first loading of a large model.
> - **A new error category, "stopped by Windows security"** (D19), with its own stop rule: say so, at most one more try with the same script passed in the other plain way, then stop. It is never fed back to a model as something to write around.
> - **The exit code is never the verdict by itself**: a script that had an error and then went on ends with 0. The verdict reads the error records the wrapper gathered.
> - **Pocket tools are on and tried first** (D9).

> **Built in Phase 3 (2026-11-20). Where this box and the text below differ, this box says what the code is.** Sections 1 to 5 are built as far as L0, L1 and L2; section 6 (a model writing a script in pieces, L3 and L4) is Phase 4's, and **no model writes PowerShell yet**. What was tested, what ran for real and what was measured is in `docs\STATUS.md`, "PowerShell, tools, scopes and skill chains: Phase 3". Not committed. Nothing ran inside NVDA.
> - **The files**: `claw/psforms.py` (typed fields rendered as PowerShell text; a script the user wrote out read from their own words; a field's value read from the user's words), `claw/psabilities.py` (ABILITY.md read and checked, what the words ask for, offering, the plan of links, rendering, how a result is said, the runner from request to answer), `claw/abilities/` (69 abilities: 63 that begin something, 6 links of a pipeline), `claw/pocket.py` (20 tools of VisionClaw's own that only read, and 4 links), `claw/psfacts.py` (what the running PowerShell says about itself), `claw/scope.py` (the ladder of Part 05), `claw/knowledge/visionclaw-powershell.md`, and the tools in `powershelltools.py`. Tests: `test_psforms.py`, `test_pocket.py`, `test_psabilities.py`, additions to `test_pscheck.py`, `test_nvda_stub.py`, `test_help.py`; `tests/live_abilities.py` tries every ability that only looks for real.
> - **An ABILITY.md is simpler than the draft in section 2.** Its header: `name`, `description`, `type`, the scope lines of Part 05, `when` (starting words), `wants` (what the request must name besides: a file, two files, a folder, a command's name, a tool, or one word exactly), `explicit: yes` (asked for only with the word PowerShell, because an older job of VisionClaw does the same in plain words), `risk` (a class of Part 02), `params` (one line each: `name | kind | what it is | options`), the implementations `pocket:`, `powershell:` (one line with `{holes}`), `facts:` and, for a link, `stage:` with `sink: yes` for an end, and how the result is said: `shows` (the columns), `lead`, `one`, `each`, `count`, `none`. Not built: `native:` implementations (Phase 5), `expect:` and `check:` (the read-back is the flow's own; a verdict is Phase 4's), `produces:`/`accepts:` (every beginning that shows columns gives rows, and a link takes rows).
> - **The kinds of field** (`psforms.KINDS`): string, name, contains, pattern, file, folder, newfile, newfolder, files, int, one of, switch, field, regkey. Every text is one single-quoted PowerShell text; the four typographic marks PowerShell reads as a single quote are doubled like the plain one (the language specification, chapter 2, read on Microsoft Learn on 2026-11-20). A file or folder is **never** a path a model wrote: plain code finds it by its name in the user's own folders (`psabilities.Places`), asks where several fit, and says so where none does. Something new never has `*`, `?`, brackets or a backtick in its name, and is refused before any script is made where the name is there already: nothing is written over. A list of files (`files`) is every file named one by one by plain code, at most 300, because the checker refuses a command that reads whatever a listing of every folder below hands it.
> - **Output is rows, said by plain code.** Where an ability shows columns, plain code appends `Select-Object -Property <columns> | ConvertTo-Csv -NoTypeInformation`, reads the rows back and says them from the ability's `one`/`each`/`count`/`none` lines: how many first, each thing on a line of its own, names and numbers as they are; one more than the limit is fetched so that "there are more than these" can be said. Nothing is cut.
> - **What the words ask for is plain code's** (`psabilities.wish`, in `planner._HINTS` before every older job, in `_NEEDS` and in `_SURE`): a script handed over ("run this PowerShell: ..."), the history, forgetting it, keeping a script, what VisionClaw can do, and an ability: where the words name PowerShell as the means, or have an ability's starting words together with what it `wants`. A request that begins something to be done in a window, one from someone who is stuck, and a how-question are no PowerShell job. **No known request and no request of the older evaluation sets is taken** (`tests/test_psabilities.py` fails when one is).
> - **Offering** (section 3): at most 12, those that fit where the user is (scope) and whose starting words are in the request; with PowerShell named, also those whose description shares telling words (BM25 over words and concepts). Where one is clearly it, no model is asked. Else a model chooses: a very small model one ability by name and never "none"; any other model up to four in order (`anyOf` was not needed: one list of names), which plain code repairs: the first must begin something, later ones must be links, an end comes last. Where a model names nothing that begins, the one the words point to most is taken and that is said. A request that names no ability is told "None of VisionClaw's abilities does that", not looked up.
> - **Filling in**: plain code reads every field it can from the user's own words (after and before words an ability names, quoted text, a number, a kind of file, a file's name with its ending, "my notes folder"). A model is asked only for what is left, one small form, one field per call for the very smallest. **What a model writes for a field of words or a place must be in the user's own words**, or it is asked once more, without the wrong value being shown to it, and then the user is told what is missing.
> - **Implementations**: VisionClaw's own pocket tool first (D9), where every link has one, nothing is sent to a file or the clipboard, and the user did not say "with PowerShell"; no question is asked for it, because it only reads in the user's own folders and starts nothing. Else PowerShell, **through `claw/psflow.py` like every script**: checked, said, asked about, run, read back, recorded. `tests/test_psabilities.py` renders every PowerShell text with sample values, hands it to the real parser and fails where its class is not the ability's `risk` or it is not proven to only look.
> - **Section 4, facts** (`claw/psfacts.py`): two fixed programs of VisionClaw's own, run like the checker's helper, ask the running PowerShell which commands, short names and programs it has, its version and its script policy (kept in `data/powershell/facts.json`, asked again after seven days; the policy is always read fresh), and the help of one command. They run when a request needs them, never at start-up, **without a question**: they are VisionClaw's own fixed text and only read; asked at the end of Phase 3 whether VisionClaw should ask before it reads PowerShell's own facts, the owner chose "No, leave it"; every script of a model, of an ability or of the user is still asked about. Used for the abilities with a `facts:` line, for passages of `look_up` (from the kept facts only), and for the nearest names by spelling. **Not built**: the names as a form's only allowed answers (`shapes.SOURCES`): a command's name is read from the words by plain code and looked up by the help program.
> - **Section 5, prompts**: `ps`, `psFiles`, `psSettings`, `psProcess`, `psQuery`, `psNvda`, `psAddon` and `psHelp` are in `claw/prompts.py`, each rewritable in "How VisionClaw answers"; `prompts.powershell(task, purpose)` is ready for Phase 4. Nothing uses the writer's parts yet, and none was measured. `toolHelp` and `chainHelp` come with their phases.
> - **The tools** are in the main registry: `ps_look`, `ps_do`, `ps_run`, `ps_history`, `ps_forget`, `ps_keep`, `ps_abilities`, each the tool of one recipe (`ps_look`, `run_powershell`, `ps_script`, `ps_history`, `ps_forget`, `ps_keep`, `ability_info`). `ps_run` takes a script **only from the user's own request**: a text that is not in what the user said is never run, whoever wrote it into the form.
> - **Found in Phase 2's checker and corrected, with cases in `tests/test_pscheck.py`**: PowerShell's binder knows the switches the file system adds (`-File`, `-Directory`, `-Raw`, `-Wait` and the like) only beside a place written from the folder a script works in; beside a place written out in full, which is how VisionClaw writes every place, `Get-ChildItem -LiteralPath 'C:\...' -File` was refused. Such a switch is now read (`psrules.PROVIDER_SWITCHES`). **Still refused**: a parameter of the file system that takes a value beside a place written in full, as `-Encoding UTF8`; Phase 4's writer will meet this.

> **Built in Phase 4 (2026-11-20). Where this box and the text below differ, this box says what the code is.** Sections 6 and 7 are built: a model writes PowerShell, one small piece at a time, and a loop tries again by plain rules. What was tested, what ran for real and what was measured with the real model is in `docs\STATUS.md`, "PowerShell, tools, scopes and skill chains: Phase 4". Not committed. Nothing ran inside NVDA.
> - **The files**: `claw/pswriter.py` (the request read into pieces, the frame, the question for one piece, the check of a piece alone, the review; `psplan.read` of section 6 is `pswriter.read`), `claw/pstidy.py` (what plain code corrects; section 6 called it `pscheck.tidy`), `claw/psloop.py` (the rounds, the verdicts, the stop rules, the feedback), `claw/advisor.py`, `claw/stall.py` (the stall watchdog, decision D8), the categories of what a script reports in `claw/pserrors.py`, the job `ps_write` with its tool, and `tests/test_psloop.py`, `tests/live_powershell.py`, `tests/eval/requests-ps2.json` and `requests-ps3.json`.
> - **First, what the real model showed about Phase 3's forms** (Qwen3.5 9B, `python -u tests/live_powershell.py MODELS choose`; every answer was read): asked to name up to four abilities in order, it added a link nobody had asked for to 9 of 51 requests, four times one that puts the result on the clipboard. **So a model now chooses one ability, and what follows it is read from the user's words by plain code** (`Abilities.stagesIn`); the form with several names is gone. A model that is not very small may answer **none**; told "where none of them does the whole of what was asked, answer none" it said none for 12 of 51 requests an ability does, so the wording says that a name, a number, a kind of file and where the result goes are filled in afterwards and are no reason for none. Plain code's own reading had five mistakes, each corrected (what follows a word stops before a file's name; "to" and "as" mean their last place; a new name ends at its ending; "windows" belongs to a service's name; a folder's name is the longest end of the words that is a folder), and what a model wrote for a field is corrected by plain code before it is checked (`psforms.trimmed`, `patternOf`).
> - **Who writes** (section 1's L3): a model whose catalog entry is not small and not never suggested (`pswriter.mayWrite`: the 4B, 7B and 9B models and the model for hard cases; until 2026-11-23 it also had to need 5 GB or more, which Phase 9's measurement ended: the 4B wrote 11 of 12 new tasks right). A smaller model chooses abilities and fills in forms, and where no ability does it the user is told that a larger model could write it. **L4**, a short script at once, is asked only of the model for hard cases through `hardtools.attempt` (the question, the setting `hardCases`), where a piece never passes the checks or the same script comes back; it is checked like any other. **Not measured**: Qwen3 14B is not on the owner's computer.
> - **The frame** is plain code's: `$ErrorActionPreference = 'Stop'`, then one variable for every file and folder the user's words name, found by its name in the user's own folders (`psabilities.Places`), never a path a model wrote; something new must not be there yet. **No `Set-StrictMode`**, which section 6 had named: tried on the owner's PowerShell 5.1, it makes `(Get-Date).Count` and the `Count` of something empty an error, which are everyday ways to count. The model is shown one piece's job, the variables and the frame with the place for its lines; nothing of the other pieces; no example.
> - **Every piece is checked alone** by the flow's own check (PowerShell's parser and VisionClaw's rules): lines that do not parse, are refused or use something that is in no table go back to the model with what is wrong, up to `codeRepairs` times; the same lines again end the tries. A review by the other model is advice and is asked only where the request's level asks for reviews. **The checks decide.** The whole script then goes through `claw/psflow.py` like every script.
> - **What plain code corrects** (`claw/pstidy.py`): the lines are taken out of the answer; lines that set up PowerShell are left out; `A && B` becomes `A; if ($?) { B }` and `A || B` becomes `A; if (-not $?) { B }` (Microsoft Learn, about_Pipeline_Chain_Operators); a text between double quotes with nothing to fill in is put between single quotes; a last line that only keeps its result in a variable lets it out; and, from what the parser found: a short name is written out, `Write-Host` becomes `Write-Output`, `-Path` becomes `-LiteralPath` where it names one place without a pattern. Not built from section 6's list: a missing `-ErrorAction Stop` (the frame sets it for all) and an unneeded `Select-Object *`.
> - **The checker reads `-Encoding`** of `Get-Content`, `Set-Content` and `Add-Content` beside a place written in full (Phase 3 had left this): the helper takes the parameter and the plain word after it out, binds the rest again, and plain code allows only the twelve names the parameter has (`psrules.PROVIDER_VALUES`). 21 cases in `tests/test_pscheck.py`, among them a file's name after it, a variable after it, and the parameter given twice, which stay refused.
> - **The loop** (`claw/psloop.py`) is inside the tools `ps_look`, `ps_do` and `ps_write`. A round: choose (an ability; where none does it, or the model says none, a written script), then check, say, ask and run by the flow, then read and judge. **The verdict is plain code's**: it ran, it reported no error, and what it was to change changed. Section 7's question to a model, "does this output answer the request", is built and **turned off**: measured as advice over three runs, the model doubted 2 of 2, 2 of 3 and 2 of 2 results that were wrong and 4 of 13, 3 of 12 and 5 of 14 that were right; sent back on its first doubt, a script that was right was written the same way again and the request lost its answer.
> - **The stop rules** are as section 7 has them, each with a case in `tests/test_psloop.py`: done; the rounds (the setting `psRounds`: 3, 6 or 10) and 24 for one request; the same script a second time (not run again: the advisor once, then the model for hard cases is offered or the user asked; where the round before ran without an error, its result stands); a no or a stop; a changing script that reported an error (stop at once, what changed is said, the user chooses to leave it or put it back); ten minutes of work; an error that is never tried again (not allowed, a rule, Windows security, online); a file in use (the same script again after 0.5, 1 and 2 seconds, not asked about again where it only looks and the user said yes to that exact text).
> - **Error categories** (`pserrors.RUN_CATEGORIES`): nineteen for what a script reports, taken from the error records Windows PowerShell 5.1 wrote on the owner's computer when harmless scripts that fail by themselves were run: the record's id, which is the same in every language of Windows, and its English message. Section 7's `killed-by-user`, `timeout`, `too-much-output` and `refused-by-VisionClaw` are the categories of how a run ends (Phase 2) and of `claw/errors.py`. The first error record decides; an error no category fits keeps PowerShell's own first line.
> - **The advisor** (`claw/advisor.py`): one small form; a hint that holds code, or names a command that is not on this computer, is dropped; at most two hints; not again within three rounds. **Only the rescue after two failed rounds is on**: the planner mode before the first round is off until measuring shows that it helps (`advisor.PLANNER_ON`); in the measurement the rescue was never reached.
> - **Feeding back**: the next prompt gets the lines written before, the category's sentence, PowerShell's own first line, the hint, what PowerShell wrote, the parameters of the command that failed or the nearest names (`psfacts`), the advice, and a line that says which try it is. The work sheet gets every round whole and every piece; the scratchpad of where the user is gets one line of VisionClaw's own where the loop ended without success; the lessons get what failed and what worked; how each ability went is counted (`data/powershell/abilities-went.json`). Nothing from a script becomes a memory. **Not built**: the count is not yet used to order what is offered.
> - **The stall watchdog** (`claw/stall.py`, D8) is on for every question the loop puts to a model: where the engine sends nothing for 180 seconds once the model is loaded, that question is ended and asked once more; twice, and the loop stops. The setting `psStall` turns it off. The 180 seconds are a first number and were not measured on a slow computer.
> - **Measured** with Qwen3.5 9B for both jobs on 2026-11-20 (the only model on the owner's computer): choosing and filling in on the held-out set, plain code and the model together, 30 of 36 before the corrections and 33 of 36 after them, then 36 of 36 after three more made from that set; the loop on 20 looking tasks no ability does, each judged by plain code from made-up folders, 13, 12, 14 and 13 of 20 right in four runs, about 3 seconds a task, and 4 of 4 changing tasks, which were never run. With thinking and a review turned on (the level "low") it was worse: 10 of 20. Three of the seven misses are one thing: the model names a place that is worked out while the script runs (`$_.FullName`), the checker refuses it, and told so in general words the 9B writes it again.

## 1. Why a small model must not write PowerShell syntax

A 1B to 4B model writes plausible PowerShell that is wrong in small ways: bash habits (`grep`, `&&`, `$(...)` where PowerShell differs), PowerShell 7 syntax on a
5.1 computer, aliases that hide other commands, quoting mistakes, invented parameters, long lines. The project's answer to every such problem is the same: **plain code does what
it can, the model fills a small form, what a model writes is checked word by word, and the user is asked.** So there are five levels, and a model is given the lowest that does the job.

| Level | What the model does | Who writes the PowerShell | Models |
|---|---|---|---|
| L0 pocket | chooses an ability (one small form) | nobody: VisionClaw's own Python does it in-process (`claw/pocket.py`) | every model |
| L1 ability form | chooses an ability and fills typed fields (<= 4) | plain code renders the ability's template or argument list | 0.8B and up |
| L2 pipeline | chooses up to 4 abilities in order; plain code joins them where one's output type fits the next's input | plain code | 2B and up |
| L3 script in pieces | writes one statement or one pipeline per call, inside a frame plain code wrote; each piece is checked and corrected alone (the `codeplan.py` method) | model + plain code | 7B to 9B coder |
| L4 free script | writes a whole short script | model; **strictest checks**, and it must still be explainable (P2) | the model for hard cases (Qwen3 14B) and only after the user's yes (`hardcase.py`) |

`policy.stepwise` models (the very smallest, `suggest` False) get L0 and L1 only, one field at a time as everywhere else (`agent.fillOneByOne`).

## 2. Abilities: the unit of "what VisionClaw can do with a command"

An ability is **data**, a folder with an `ABILITY.md` (read by `claw/psabilities.py`, parser shared with skills; same rules: text and templates only, no free code):

```
---
name: Search text in files
description: Finds lines that match a word or pattern in the files of a folder.
type: query                      # the job type (Part 05)
app type: any                    # scope lines (Part 05); any means everywhere
app: any
window: any
control: any
class: any
role: any
when: search for, find the text, which files mention, grep, look for the word     # starting words, plain code chooses (never a model)
risk: read                       # a class of Part 02 (checked against the template by plain code)
reads: files                     # what it looks at, for the plain words
writes: nothing
params:
- text: string, the words or pattern, required
- folder: path, a folder in the user's own folders, required
- files: string, a file name pattern, default *.*
- limit: int 1 to 200, default 50
implementations:                 # tried in this order; plain code picks the first that exists here (Part 04)
- pocket: search_text            # name of a function in claw/pocket.py
- powershell: |
    Select-String -LiteralPath (Get-ChildItem -LiteralPath {folder} -Recurse -File -Filter {files}).FullName -Pattern {text} | Select-Object -First {limit} Path, LineNumber, Line
- native: grep.exe -rn --include={files} -e {text} -- {folder}        # tool pack Coreutils
expect: lines                    # lines | nothing | one value | table  (what a good result looks like; used by the plain verdict)
check:                           # for abilities that change something: a read-back, same format
needs tools: none
similar: ripgrep, findstr, Select-String
---
Plain sentences for the models and the answer: how to say the result to a blind person (each match on its own line with the file name and line number, say
how many; say when nothing matched).
```

(The text above is for the implementer. **Never paste an ability or an example into a model prompt**: a small model copies an example whole.)

Rules for abilities:

- Every `{param}` is a **typed hole**: `string` is rendered as a single-quoted PowerShell literal with every `'` doubled (never double-quoted, never `$` expanded); `path` is
  resolved and checked against the allowed folders (Part 02 section 6) and rendered with `-LiteralPath`; `int` and `enum` are validated; `switch` is present or absent.
  `tests/test_psforms.py` fuzzes the renderer with quotes, `$`, backticks, line breaks, `;`, `|`, `&`, unicode and very long text, renders, **parses with PowerShell's own parser**
  and asserts that the value is one string literal and the tree has no extra command.
- The template of each implementation is checked by `pscheck` at load time: its class must be the ability's `risk` (or lower). A template that is more dangerous than it says fails
  `tests/test_psabilities.py`. Every ability is rendered with sample values in tests.
- **One ability, several implementations**: what is wanted (search text) is separate from how (pocket Python, `Select-String`, `grep.exe`, `rg.exe`). Plain code picks the
  best implementation that exists on this computer (Part 04: ladder); a missing tool leads to the closest-similar question, not to a failure.
- An ability can declare `produces:` and `accepts:` types (`lines`, `files`, `processes`, `json`) so that L2 pipelines can be joined by plain code.
- About 60 abilities in the first release (Part 08 lists them by use case). Scope lines make the router offer a model **at most a dozen** at a time.

## 3. Offering abilities (the router for PowerShell)

`psabilities.offered(request, where)`: the abilities whose scope fits where the user is (Part 05) **and** whose starting words or `type` the request's words point to, ranked
(BM25 over words and concepts, `claw/concepts.py`), at most `MAX_OFFERED = 12`. The model chooses one by name from an enum (`Tool.schema(shapes=)`), or says none fits; a very
small model is never given "none" (plain code decides whether anything fits: `ranking.rank(cover=)`). A request that names no ability is looked up (`look_up`), not guessed.
Plain code decides without a model where the words make one ability the only sensible one (as `planner._SURE`).

## 4. Facts from the running PowerShell (`psfacts.py`)

"Nothing is taken from a list written in advance" (the rule for `inside.py`). `psfacts` runs, read-only and once per session (cached in `data/powershell/facts.json`, size-capped):
`Get-Command` (name, type, module, source, parameters of the ones asked about), `Get-Alias`, `Get-Help <name> -Parameter *` (local help only, never `-Online`),
`$PSVersionTable`, `Get-ExecutionPolicy -List` (reported, never changed), the installed modules. These are used three ways:

1. **Enums for forms** (`shapes.SOURCES` line): where a form has a cmdlet name or a parameter name, the model can write only names that exist on this computer.
2. **Passages for `look_up`**: "From PowerShell on this computer:" a cmdlet's synopsis and parameters (never a long help page; sections of about 340 characters).
3. **Closest similar** (Part 04): the ranking of what exists when something is missing.

## 5. Prompts (`prompts.py`): the instructions for PowerShell

New parts, each a plain rule, **no example**, rewritable in "How VisionClaw answers", kept at `""` when VisionClaw's own wording is used (so a newer wording reaches the user):

- `ps` (always for L3/L4): Windows PowerShell 5.1 syntax only: no `&&`, `||`, `?:`, `??`, `?.`; full cmdlet names, never aliases; `-LiteralPath` for paths; every path and name
  quoted as a literal; one result per command; no prompts, no windows, no colours, no progress bars, no beeps; never sleep long; never use the internet; say results as plain
  lines with the name of each thing, one per line, with numbers exactly as they are; keep it to a few lines.
- `PS_KINDS` (chosen by the user's words by plain code, like `CODE_KINDS`): `psFiles` (files and folders), `psSettings`, `psProcess`, `psQuery`, `psNvda`, `psAddon`; each one rule.
- `psHelp`: for an answer made from lines "From PowerShell:" (what a script printed): name what was run in a few words, say each result plainly, say when the output was empty or cut, never read out code.
- `toolHelp`: for an answer made from lines about tools VisionClaw found, suggested or downloaded.
- `chainHelp`: for an answer made from a chain's links: say what each step found in the order it ran, and which step failed, if one did.
- The writer's message carries, chosen by plain code and only when they fit: the knowledge notes (RAG), the skills that match, what the user asked to be remembered, the program's scratchpad
  lines, the facts from `psfacts` about the commands named, the previous round's script and error (section 7). Nothing when nothing fits. `tests/test_prompts.py` is extended.

## 6. Writing in pieces (L3) and free scripts (L4)

Same method as `claw/codeplan.py` (read it first):

- **Plain code reads the request into pieces** (`psplan.read`, in `psforms.py`): one piece is one statement or one short pipeline with its job in the user's words; at most `MAX_PIECES = 8`.
  What a piece must do is stated by plain code: the ability it is for, the folder or name from the user's words (literal), the result type it must give.
- **Plain code writes the frame**: the wrapper (Part 02), `param`-free, `Set-StrictMode`, the literals, the variable names; the model writes **only the lines of one piece**, fed from that piece's
  section of the work sheet and the notes chosen for that piece's own words. It never sees the other pieces.
- **Every piece is checked and corrected alone** (`pscheck` + the closest-similar and error hints of section 7), reviewed by the other model as advice; **the checks decide, the review advises**; then
  the whole script is checked again (Part 02).
- A piece a model cannot get past the checks after `codeRepairs` tries goes to the model for hard cases if the user lets it (`hardcase.py`: the question, the setting `hardCases`); else the user is told in
  plain words what could not be written, and nothing runs.
- L4 is the same, one short script, asked of the hard-case model only. `tests/live_powershell.py` measures L3 with Qwen3.5 9B and Qwen2.5 Coder, and L4 with Qwen3 14B.
- **What plain code can correct, it corrects** (`pscheck.tidy`, like `microaddons.tidy`): aliases written out, `&&` turned into `;` with a check, quotes made literal, `-Path` turned into
  `-LiteralPath`, a missing `-ErrorAction Stop`, `Write-Host` turned into `Write-Output`, an unnecessary `Select-Object *`. Add to `tidy` whenever the real model shows a new habit.

## 7. The iteration loop (`psloop.py`)

This is a tool-internal loop, like `create_addon`: the step stays small, the rounds happen inside the tool, each round is told to the user by the usual step events.

```
iterate(plugin, task, purpose, where, params):
    rounds = []
    while len(rounds) < params.maxRounds and not stopped:
        task.check()                                   # every loop takes the cancel event
        piece   = plan(rounds)                         # ability form, pipeline, or script piece (the level the model can do)
        report  = pscheck.sort(pscheck.parse(piece))   # facts and classes; a refusal is a round with an error
        said    = psdescribe.say(report)
        grant   = ask(said, report)                    # Part 02 section 5; a no ends the loop
        result  = psrun.run(...)                       # or the native runner, or the pocket function
        seen    = pserrors.read(result)                # category, confidence, plain sentence, hint for the model
        verdict = judge(rounds, result, seen, ability) # plain first; a model only for the unclear
        record(round)                                  # the work sheet, scratchpad, lessons, history (section 8)
        if verdict.done or stop(rounds, verdict): break
    return summary(rounds)
```

### Rounds (what is kept and fed back, always)

A `Round` holds: number, why (the verdict that led to it), level, the piece and the whole script as it ran, the report (classes, changes), the plain words, the answer given,
**the input** (script, parameters, files read, text sent in), **the output** (standard output, standard error, warnings, errors as structured items, exit code, seconds), what changed
(read back), the error category, the verdict. It is written whole into the work sheet's section "PowerShell round N" (the user's own words are never cut) and into the history file.

What the **next prompt** is given (never everything, never nothing): the user's words (whole), the previous round's script (whole, it is short), the error's plain sentence and
hint from `pserrors`, the relevant parts of the output (`scratchpad.relevantText` with the step's query), facts from `psfacts` about the commands named (synopsis and parameter names),
the closest-similar suggestions (Part 04), and the chosen skills' sentences for this kind of step (`skills.guide`). The previous rounds' text is trimmed oldest first with a line
that says how many rounds there were (`Round 1 and 2 failed the same way`).

### Errors sorted by plain code (`pserrors.py`), like SmallClaw's error categorizer but for PowerShell

Each category has `confidence`, a **plain sentence for the user**, a **general-words hint for the model (no example)** and the **next action**:
`not-recognized` (-> closest similar, Part 04), `parameter-binding` (-> the cmdlet's parameter names from `psfacts`), `parse-error` (-> the line and column in words), `path-not-found`,
`access-denied` (-> "needs administrator, which VisionClaw does not use; the user can ...", never retried), `module-missing`, `type-not-found`, `null-method`, `empty-output`
(-> widen or ask), `too-much-output` (-> narrow), `timeout`, `killed-by-user`, `refused-by-VisionClaw` (-> the rule in general words), `tool-missing` (-> Part 04 ladder),
`interactive-prompt`, `encoding-garbled`, `locale` (decimal comma, date format), `file-locked`, `wrong-shell-syntax` (PowerShell 7 or bash habit), `network-blocked`. Unknown
errors keep their first line and are never invented away. Add a category when the real run shows a new one, with a case in `tests/test_psloop.py`.

### Verdict (plain first)

`done` when: exit code 0, no error items, the output matches the ability's `expect`, and, for a changing script, the **read-back** (`check:`) says the new state holds ("say whether it changed",
like `scrolling.moved`). A model is asked only about what plain code cannot judge: "does this output answer the request: yes, partly (what is missing), no" as a constrained form, **never
for the very smallest models**, never with a free sentence. A `partly` becomes the next round's goal in the user's own words.

### Stop rules (all of them, in plain code)

1. `done`. 2. `params.maxRounds` (setting: 3, 6, 10; default 6) per tool call and a total of 24 per request. 3. The same script text twice, or the same error category twice in a row with no change in the
piece: ask the other model for a hint once (`agent.askHint` pattern), then the user ("try again, say what to do, stop"). 4. The user says no or stops (cancel). 5. **A changing script that failed halfway**: stop
at once, read back what changed, say it, offer undo, ask; never loop on a changing script by itself. 6. Time budget per request (default 10 minutes of runtime, said). 7. An error category marked "never retried"
(access denied, refused). 8. Transient errors (file locked, device busy) may be retried after a short wait that polls `task.cancel`, at most 3 times, with growing waits (SmallClaw's retry strategy idea, bounded and cancel-aware).

### The advisor (`advisor.py`, from SmallClaw's secondary-assist idea)

Two modes, asked of the *other* model (or the hard-case model), as a constrained JSON form (`next_actions`, `hints`, `stop_doing`, `risk_note`), advice only, **never executes anything**:
`planner` (before the first round of an L3 or L4 job) and `rescue` (after two failed rounds). Not again within 3 rounds. Every name in its hints must exist in `psfacts` or the ability list, else
it is dropped. One model for both jobs: the same model, asked in another way, and not called another model.

### Status and the user's ear

Each round is a step event (`task.emit`): "Round 2 of 6: the command was not found, trying the closest one", so that the user hears progress; `task.activity` and `task.now` say what is waited for
(the model, PowerShell, a download); `busy.py` jobs cover long waits. After a round that changed something, the user is told what, whole.

### Where else the output goes (everything fed back)

(What is written from it, where, and how the user is told is decided by the curator of Part 11, with its gate for "when and where appropriate"; the bullets below say what each store gets.)

- **Work sheet**: the round section, and the slots a chain link writes (Part 06).
- **Scratchpad**: after a looks-only round with a long output, `orchestrator._noteDown`'s path writes one checked fact for the next step (keys, numbers and names must be in the output); a failure with its
  cause is written as "For '<request>', <ability> failed here because ..." (like `_keepOnPads`), so that the model that chooses sees it next time. Lines earn trust or are set aside as before.
- **Lessons** (`memory.py`): "this form failed ... this form worked ..." for corrected forms of tools that change or run something (the existing `step.lesson` rule: not for tools that only search).
- **Planning**: how requests of this kind went (`planning.Plans`, Laplace) is counted per ability and per chain; never decides alone.
- **Skills**: the chosen skills' sentences go with each step; skills with `log:` lines get NVDA's log lines (`skilllog`) in the same way.
- **Memories** stay the user's own words: nothing from a script is made a memory by itself.

## 8. Hard cases and models

`hardcase.py` gets new reasons: an L3 piece that fails its checks after the repairs; a script that failed the same way twice; a deep query that returned nothing usable. The question is as before
("setting hardCases"; the user's words asking for it are a yes). Models are scheduled by `runtime`; with one model for both jobs nothing is called "the other model" (`tests/test_one_model.py` fails on
a sentence with only one form).

## 9. Measuring (Phase 9, but written first)

- `tests/eval/requests-ps.json`: 60 requests in a blind person's casual words, each with the ability (or chain) it must reach and the class it must have; written before it is run; a second held-out set
  `requests-ps2.json`; `tests/eval_routing.py` extended to score ability choice. A change is kept only if it scores better on a set it was not made from.
- `tests/live_powershell.py MODELS`: the real models do 20 tasks at each level against a **stand-in runner** that answers like Windows; every script is checked, corrected, and judged by plain code;
  **read every script**. Report how many passed, how many rounds, how long, per model size, in STATUS.md with the day.
- Also run the harmless real parts (parse, `Get-Date`) on the owner's computer; changing abilities only against stand-ins, until the owner says to try one.

Done when (Phase 3): abilities load, render, check; 60 abilities exist with scopes; the router offers at most 12; L1 and L2 work with a scripted model. (Phase 4): the loop runs rounds with a scripted model and the
stand-in runner; every stop rule has a test; every category has a case; the feedback reaches the sheet, the scratchpad, the lessons and the next prompt; the real model measurement is in STATUS.md.
