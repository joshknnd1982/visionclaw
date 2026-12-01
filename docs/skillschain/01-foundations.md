# Part 01 - Foundations: what exists, what was verified, the principles, the layout

Part of the plan in `C:\Users\joshk\VisionMate\docs\skillschain.md`. Written 2026-11-20 before anything was built.
Tags used in every part: **[VERIFIED date]** = read or run on 2026-11-20, source named; **[VERIFY]** = not checked yet,
check it before relying on it (the project rule: never write a structure, a name or a command from memory);
**[OWNER]** = needs the owner's yes in chat before it is built.

> **Changed in Phase 0 (2026-11-20). This box wins over the text below it where they differ.** The owner's answers are in the master file, section 6; what was found on his computer is in its section 8 and in `docs\STATUS.md`.
> - **Section 3, "Not yet checked"**: all seven points were checked on the owner's computer. The results are the eleven points of the master file's section 8. The two [VERIFY] tags of this part are answered there.
> - **How a script reaches PowerShell**: one short fixed starter written out plainly after `-Command`, the script itself on standard input as UTF-8. Not `-EncodedCommand`, not `-Command -`, not a file: the owner's script policy is Restricted, and VisionClaw never changes a policy.
> - **This computer**, besides what section 3 says: the script policy is Restricted; User Account Control gives administrator rights without asking, and the owner's account is an administrator.
> - **P3** says "never elevated by VisionClaw". Changed by the owner (D5): VisionClaw may start a step as administrator itself, after the user's yes, every time; see Part 02's box.
> - **P12** says a native helper only looks and runs as a separate program. Changed by the owner (D13): wider; see Part 10's box.
> - **Section 5**: Coreutils installed through winget is still the one planned thing outside `data`; by D2 it is installed without changing the system PATH unless the user chooses that in the question.
> - **Section 7**: the additions were put into CLAUDE.md on 2026-11-20: the seventh exception under "Local only", and the rule "PowerShell, tools, scopes, skill chains and learning by itself: planned".
>
> **Added in Phase 2 (2026-11-20).** Section 5's layout gained files that were not planned by name: `claw/psrules.py` (the checker's tables as data), `claw/psflow.py` (one script from check to history, with everything from outside handed in), `claw/pskeep.py` (history, backups, the work folder, kept scripts), `tests/test_psflow.py`, and `tools/ps_try.py` (the flow from a terminal). `claw/pserrors.py` was begun early, with the categories of running at all. `claw/scrub.py`, `errors.py`, `mmr.py` and `curator.py` are Phase 1's. Section 5's rule for where a script may write is narrower in the code: the user's own folders and `data/powershell/work`, not all of `data`. What the code is, is in the box "Built in Phase 2" at the top of Part 02.
>
> **Added in Phase 3 (2026-11-20).** Built from section 5's layout: `claw/psforms.py`, `claw/psabilities.py`, `claw/abilities/`, `claw/psfacts.py`, `claw/pocket.py`, `claw/scope.py`, `tests/test_psforms.py`, `test_pocket.py`, `test_psabilities.py`, `tests/eval/requests-ps.json`. Not planned by name and now there: `claw/knowledge/visionclaw-powershell.md` (the notes that answer questions about all this), `tests/live_abilities.py` (every ability that only looks, tried for real), the tools `ps_do` and `ps_abilities` (the layout named `ps_help`; a command's help is an ability, `command-facts`), and in the data folder `data/powershell/ABILITIES-BY-SCOPE.md` and `data/powershell/abilities/` (the user's own abilities). `claw/apptypes.md` is not a file yet: the table is `scope.APPS`. The master file's section 8 moved to `00-phase0-results.md`. What the code is, is in the box "Built in Phase 3" at the top of Part 03.
>
> **Added in Phase 5 (2026-11-20).** Built from section 5's layout: `claw/psalike.py`, `claw/toolpacks.py`, `tooltools.py`, `tests/test_toolpacks.py`. Not planned by name and now there: `tests/test_psalike.py`, `tools/tools_try.py`, `claw/knowledge/visionclaw-tools.md` (the layout had `coreutils-for-windows.md` and `winget.md`; what each command does is data in `toolpacks.COMMANDS`), the abilities `closest-tool`, `tool-about` and `tool-on-file`, `tests/eval/requests-ps4.json`, and in the data folder `data/tools/tools.json`. The tools are `tools_info`, `get_tool` and `remove_tool`; the layout's `find_tool` is the abilities `command-here` and `closest-tool`. `tooluui.py` is not built. What the code is, is in the box "Built in Phase 5" at the top of Part 04.
>
> **Added in Phase 4 (2026-11-20).** Built from section 5's layout: `claw/psloop.py`, `claw/advisor.py`, the rest of `claw/pserrors.py`, `tests/test_psloop.py` (which also holds the advisor's cases; there is no `test_advisor.py`), `tests/live_powershell.py`, `tests/eval/requests-ps2.json`. Not planned by name and now there: `claw/pswriter.py` (the writer of pieces; the layout had it inside `psforms.py`), `claw/pstidy.py` (the layout had it as `pscheck.tidy`), `claw/stall.py` (the stall watchdog), `tests/eval/requests-ps3.json`, the tool and job `ps_write`, and in the data folder `data/powershell/abilities-went.json`. What the code is, is in the box "Built in Phase 4" at the top of Part 03.
>
> **Added in Phase 7 (2026-11-20).** Built from section 5's layout: `claw/skillchain.py`, `claw/chains/` (ten chains), `chaintools.py`, `tests/test_skillchain.py`, `tests/test_chain_run.py`, `tests/live_chain.py`, `tests/eval/requests-chain.json` and `requests-chain2.json`. Not planned by name and now there: `tests/chainstandin.py` (stand-in tools and a scripted model for the chain tests), the jobs `chain_info`, `add_chain` and `manage_chain` with the tools `chain_info`, `save_chain` and `manage_chain` (the layout had `run_chain`; running a chain is the orchestrator's, no tool), the setting `chainAsk`, and in the data folder `data/chains/` with `chains.json`. A chains window of its own is not built: the skills window has a view for chains. What the code is, is in the box "Built in Phase 7" at the top of Part 06.
>
> **Added in Phase 7b (2026-11-20).** Built from section 5's layout: `claw/learnrules.py`, `claw/recall.py`, `learnedtools.py`, the rest of `claw/curator.py`. Not planned by name and now there: `claw/learned.py` (the stores of what was learned), `claw/knowledge/visionclaw-learning.md`, `tests/test_learning.py` (the plan had the curator's tests in `test_curator.py`, which keeps the evidence), `tests/eval_learning.py` with `tests/eval/learning-dev.json` and `learning-held.json`, `tests/live_learning.py`, the setting `learnLevel`, the six jobs `learned_info`, `undo_learning`, `learn_level`, `never_learn`, `learned_skills` and `recall_explain`, and in the data folder `data/learned/` (`INBOX.md`, `learned.json`, `prompts.md`, `observed.json`, `never.md`, `aside/`), `data/skills/learned/` and `data/chains/learned/`. There is no `test_learnedtools.py`: the real tools are tested in `test_nvda_stub.py`. What the code is, is in the box "Built in Phase 7b" at the top of Part 11.

## 1. What VisionClaw is today (read from the code on 2026-11-20)

| Piece | Where | What it does today | What matters for this plan |
|---|---|---|---|
| Tools | `claw/tools.py` | `Tool(name, description, fn, fields, looks, changes, before, title, tell)`; `Registry.call` returns `(worked, text)`, the text whole (`uncut`); a fault inside a tool ends its step; `PASSED_ON` names what passes up (Cancelled, Declined, EngineError, LLMError, ModelMissing) | A result is **text only**. Chains and rounds need structured data beside the text (Part 07). |
| Step runner | `claw/agent.py` | `runStep`: code fills `auto` fields from the user's words, the model fills the rest, errors are shown to the model, a hint from the other model (`askHint`), then the user; `fillOneByOne` for the smallest models; what a step is given comes from the work sheet (`found`) | One tool per step, one small form. PowerShell rounds live **inside** a tool (like `create_addon`) so a step stays small. |
| Orchestrator | `claw/orchestrator.py` | `run` -> `_run`: understand, follow-ups, skills chosen (`MAX_CHOSEN = 2`), a skill's own steps (`skills.planned`), `consensus.agree`, `_runSteps`, `_nextWays`, `_answer`, `_learn`, `_keepPlan`, `_noteDown`, `_keepOnPads`; a stopped request is kept in memory only (`Stopped`) | Chains hook in at `_chainPlan` (instead of `consensus.agree`) and in `_runSteps` (before and after a link). |
| Planner | `claw/planner.py` | `RECIPES` {name: (label, what the user wants, tools)}; `_HINTS`, `_SURE`, `_NEEDS`, `_WHOLE`, `MAX_PARTS = 8`; `decided`, `classify`, `offered`; `claw/router.py` `GATES` offers a model only what fits | New recipes need a `_HINTS` row, a `router.GATES` or `_NEEDS` line, a `HELP` line (tests/test_help.py) and a case in tests. |
| Skills | `claw/skills.py`, `claw/skills/*/SKILL.md` | 99 built-in + the user's (`data/skills`); header keys name, description, when, uses, instead of, log, lands, steps (<= `MAX_STEPS` = 6), instructions (<= 1500); chosen by plain code from the words (`choose`, `MAX_CHOSEN = 2`); `GUIDE_CHARS = 520` per step; steps run as the plan only if the starting phrase is word for word and nothing more is asked (`planned`, `_asksMore`); text only, never code | A chain needs up to **10** skills, relations between them and scopes. The header parser (`_head`, `_ALIASES`, `check`, `toText`, `describe`) must grow. |
| Memories | `claw/memories.py`, `memorytools.py` | The user's facts as Markdown files with `MEMORY.md`; recalled by meaning (`RECALLED = 4`); the user's own words only, no model writes one | Per-link recall by the link's own words. A PowerShell run is never kept as a memory by itself. |
| Lessons | `claw/memory.py` | Short lessons (`MAX_LESSONS = 300`, half life 60 days): what failed and what fixed it | Where a corrected PowerShell form is remembered (`step.lesson` pattern in `agent.runStep`). |
| Scratchpads | `claw/scratchpad.py`, `scratchtools.py` | Four kinds in `data/scratchpads`; lines written by a model are kept only if plain code finds their keys, numbers and names in what they were made from (`checkedNote`); found again by BM25 + topics + program (`rank`, `FED_NOTES = 3`); lines earn trust from how requests went (`Pads.judge`) | PowerShell rounds and chain slots write through the same checked path. New topic needed (`TOPICS`). |
| Work sheet | `claw/worksheet.py` | One Markdown file per request in `data/work`, deleted at the end; a step is fed only what the steps of its own part found (`relevant`, `feed`); free sections (`Sheet.section`) | Rounds and slots are sections. `relevant()` goes by `step.part`; links need ids. |
| Retrieval | `claw/lookup.py`, `knowledge.py`, `library.py`, `guides.py`, `training.py`, `helpfiles.py` | `look_up` asks NVDA, the program, its window, Windows, then training, library, memories, scratchpads; `NOTES` gates; `BUDGET = 1150`, `MAX_FOUND = 3` | New notes (PowerShell, Coreutils, winget) with gates; a passage source "From PowerShell on this computer". |
| Prompts | `claw/prompts.py` | `IDENTITY`, `USER`, `SPEAKING`, `SEEING`, `ADDON`, `CODE_KINDS` (kinds chosen by the user's words), `_FOUND` (extra instructions by where lines came from), `coding()`, `speaking()`; the user can rewrite every part ("How VisionClaw answers"); no examples in prompts | New parts: PowerShell rules and kinds, PowerShell output help, tool help, chain help. |
| Add-on code | `claw/microaddons.py`, `codeplan.py` | `check` (FORBIDDEN_MODULES includes `subprocess`; FORBIDDEN_CALLS; `MAX_LINES = 120`), a frame written by plain code, one piece per model call | The writer of **PowerShell** copies this design (pieces, frame by plain code, checks decide). |
| Own bugs | `claw/diagnose.py`, `diagnosetools.py` | Reads VisionClaw's log; a correction is one function kept as **data** (`ownfixes`), never in VisionClaw's files; always `mustAgree` | Unchanged. PowerShell may **read** VisionClaw's files and logs, never write them. |
| Safety | `claw/drivers.py`, `nvdatools.py` (`confirm`, `mustAgree`, `UserSaidNo`, `Refused`), `__init__.py` (`clawAsk(question, choices)` returns the index chosen), `claw/changes.py` (`ChangeLog`, entries keyed by prefix: `file:`, `classicspeech:`, `ownfix:`) | `mustAgree` is asked whatever the settings say; `confirm` only if the user left confirmations on | PowerShell uses `mustAgree` for everything that changes something and for every download. New `ps:` change entries. |
| Processes today | `computertools.py` (`power` runs shutdown.exe), `claw/backend.py` (device list), `engine.py` (the llama server) | No PowerShell anywhere in the add-on | New: `psrun.py`. |
| Models | `claw/policy.py`, `runtime.py`, `hardcase.py`, `modelpick.py` | Two roles: `VISION` (lead: plans, fills forms) and `CODER` (other: hints, code); one model may do both (`oneModel`); a 14B model for hard cases; context 4096/8192; `Params` namedtuple (`retries`, `replans`, `codeRepairs`, ...) | "Multiple local models" = lead, coder, hard-case; or one model in all roles. Chains give each link a role. |
| Busy | `claw/busy.py` | Every wait on a model is a job on `plugin.board`; status updates after the user's quiet seconds; NVDA+Alt+P, NVDA+Alt+X | PowerShell runs, downloads and chain rounds are jobs too. |
| Tests | `tests/run_all.py`, `tests/test_nvda_stub.py` | Plain Python; stand-ins replace every real effect (`computertools.*`, mouse, typing) | Tests never run a changing script or install anything. |

## 2. The reference clone `SmallClaw/` (read on 2026-11-20)

Part 07 has the full list. In short: SmallClaw's `src/tools/shell.ts` blocks by regex lists and a path check and always
reports success; its `src/skills/processor.ts` gives every skill a manifest with `requirements.binaries`,
`missing_binaries`, a status `needs_setup`, a risk level with reasons, `confirm_gates` and templates that
`requires_confirmation`; `src/orchestration/SKILL.md` describes a secondary advisor with modes `planner` and `rescue`;
`gateway/task-self-healer.ts`, `error-categorizer.ts`, `retry-strategy.ts`, `fact-store.ts`, `subagent-manager.ts`
and `preempt-watchdog.ts` hold ideas VisionClaw does not have yet. The owner said (2026-11-20) that the "modded
smallclaw" in VisionClaw may be expanded and modded further where this feature needs it: Part 07 is that part of the plan.

## 3. Facts read or run on 2026-11-20

### Windows PowerShell and the parser

- **[VERIFIED 2026-11-20, Microsoft Learn about_PowerShell_exe, version 5.1]** `powershell.exe` takes `-NoProfile`, `-NonInteractive`
  ("any attempt to use interactive features, like Read-Host or confirmation prompts, result in statement terminating
  errors rather than hanging"), `-EncodedCommand` (Base64 of UTF-16LE text), `-Command -` and `-File -` (read standard input, run
  "one statement at a time, as though they were typed"), `-ExecutionPolicy` ("sets the default execution policy for the
  current session ... does not change the PowerShell execution policy that's set in the registry"), `-OutputFormat`,
  `-WindowStyle`. Exit codes: with `-Command`, 0 when `$?` is true, else 1 (a `throw` or `-ErrorAction Stop` gives 1);
  with `-File`, the script's `exit` number.
- **[VERIFIED 2026-11-20, Learn SDK pages 7.6]** `[System.Management.Automation.Language.Parser]::ParseInput(string, out Token[], out ParseError[])`
  and `ParseFile` return a `ScriptBlockAst` plus tokens and parse errors; `CommandAst`, `CommandParameterAst`,
  `CommandExpressionAst` exist. **[VERIFIED 2026-11-20, run on the owner's computer in Windows PowerShell 5.1.26100.9818]** the same type and members work there
  and parsing executes nothing (master file, section 8, point 8).
- **[VERIFIED 2026-11-20, Learn about_Language_Modes]** The language mode can be set with
  `$ExecutionContext.SessionState.LanguageMode`, but Microsoft says that is "only useful for experimenting"; language modes are
  meant to come from a system policy or a session configuration. **Decision: ConstrainedLanguage is never relied on as a
  sandbox.** At most it is an extra layer for scripts of the lowest level, if testing shows it helps.
- **[VERIFIED 2026-11-20, Learn Get-Verb]** Approved verbs are grouped Common, Communications, Data, Diagnostic, Lifecycle, Security,
  Other; "the groups ... are not designed to restrict their use". Some old cmdlets (`Where-Object`, `Tee-Object`) have
  reserved verbs. So a verb alone never decides what a command does: Part 02 uses a table of cmdlets by name and
  a fallback by verb, with a list of the exceptions (`Out-File`, `Tee-Object`, `Export-*`, `Invoke-*`, `Import-Module`
  write files or run code although their verbs sound harmless).
- **This computer [VERIFIED 2026-11-20, run read-only]**: Windows 11 Home 10.0.26300; **Windows PowerShell 5.1.26100.9818 is the
  only PowerShell** (`pwsh` not found); `winget` v1.30.310 at `C:\Users\joshk\AppData\Local\Microsoft\WindowsApps\winget.exe`;
  not installed: `grep`, `grep.exe`, `rg`, `jq`, `coreutils`, `coreutils-manager`; Microsoft.Coreutils is not installed.
  Default syntax for every script VisionClaw writes is therefore **Windows PowerShell 5.1**: no `&&`, `||`, ternary `?:`,
  `??`, `?.`; native-command piping is text, not bytes.

### winget and Microsoft Coreutils for Windows

- **[VERIFIED 2026-11-20, `winget show Microsoft.Coreutils --source winget` and the manifest in microsoft/winget-pkgs]** Package
  `Microsoft.Coreutils` "Coreutils for Windows", version 2026.9.3 (released 2026-09-03), publisher Microsoft Corporation, **MIT
  License**, installer type **inno**, installer URL `https://github.com/microsoft/coreutils/releases/download/v2026.9.3/coreutils-2026.9.3-x64.exe`,
  SHA-256 `5600CAF3EA219274FEB3E8F8B626A80263EB5C41D531E36A0ACBC72CC670A229` (arm64 build also listed);
  **`Scope: machine` and `ElevationRequirement: elevationRequired`**. So `winget install Microsoft.Coreutils` installs for
  every user and **needs administrator permission**: Windows shows its own permission prompt. This is the biggest
  point of friction with "never clutter" and "never change system settings by itself"; Part 04 says how it is handled.
- **[VERIFIED 2026-11-20, Learn "Coreutils for Windows" and the project README read as text]** A Microsoft-maintained build of
  uutils coreutils, findutils (`find`, `xargs`) and a GNU-compatible `grep`, **in preview**, as one multi-call binary; each command
  has `--help`; 78 commands are listed on Learn (Part 04 has them, grouped); `coreutils-manager disable <name>` removes
  single utilities; **PowerShell 7.4 or later is required for its shell integration** (7.6 recommended for `~`); "the installer
  integrates itself with interactive PowerShell sessions via PSReadLine"; PowerShell aliases take precedence over
  the tools (`ls`, `cat`, `cp`, `mv`, `rm`, `echo`, `sort`, `tee`, `pwd`, `sleep`, `mkdir`, `rmdir`, `date`, `uptime` conflict),
  so use `ls.exe`; not shipped: `dir`, `expand`, `kill`, `more`, `timeout`, `whoami`, `dd` and the POSIX-only ones; Windows caveats:
  CRLF, no `/dev/null` (use `NUL`), no signals, `/` and `\` both accepted, creating symlinks needs Developer Mode or elevation.
  "Using PowerShell aliases will cause binary stream compatibility" problems: `xargs`, `find` may not work when piped.
- **[VERIFIED 2026-11-20, the installer script `coreutils.iss` read at the release tag v2026.9.3; the answer is the master file's section 8, point 6]** The question was: exactly what the Inno installer changes: PATH (machine), registry, a PSReadLine or profile file, start-menu entries,
  the install folder and its size, whether it has silent switches and a per-user mode, and how `winget uninstall` removes it. The project is
  open source: read its installer script and README before writing the question the user is asked (Part 04, section 6).
- **[VERIFIED 2026-11-20, `winget search --id X --exact --source winget`]** These ids exist: `BurntSushi.ripgrep.MSVC` 15.2.0,
  `jqlang.jq` 1.8.2, `7zip.7zip` 26.06, `Microsoft.PowerShell` 7.7.0.0, `Git.Git` 2.56.0.4, `sharkdp.fd` 10.5.0,
  `Microsoft.Edit` 2.0.0. They are **candidates only**; none is added to the catalog without the owner's yes (decision D1).

### Checked in Phase 0 on 2026-11-20, on the owner's computer (the results are in the master file, section 8)

1. Parse and `FindAll` on `ParseInput` in Windows PowerShell 5.1; time per parse (expected well under a second); that nothing runs.
2. UTF-8 round trip: a script with non-ASCII text through `-EncodedCommand`, through stdin, and as a `.ps1` file with and without a
   BOM (Windows PowerShell 5.1 reads a BOM-less file as the ANSI code page); `[Console]::OutputEncoding` and `$OutputEncoding`
   settings that make a native tool's output and input UTF-8.
3. Which of `-EncodedCommand`, `-Command -` and a file works without touching the execution policy. The plan assumes **the runner never
   passes `-ExecutionPolicy` and never changes any policy**; if a script must be a file, test whether the user's policy allows it, else keep
   scripts short enough for `-EncodedCommand` (command line limit about 32,000 characters; Base64 of UTF-16 is 2.7 times the script).
4. A child process started from NVDA's Python with `CREATE_NO_WINDOW`: no window flashes, no focus change, no console steals the keyboard.
5. Killing the whole child tree on cancel (`taskkill /T /F /PID <child>` of **its own child only**), and that no orphan is left.
6. `$WhatIfPreference = $true` as a preview for commands that support `ShouldProcess` (and which commonly used ones do not).
7. PATH of a process started before an install does not contain the new folder: rebuild it from the machine and user registry values in the
   child's prologue, and find tools by full path.

## 4. The principles (every part follows these)

1. **P1 Plain code writes, a model fills small forms, free writing is last.** A command is a typed form rendered by plain code;
   a template with typed parameters is next; a script written piece by piece is third; a free script only for the model for hard cases.
   Small models (1B to 4B) never write PowerShell syntax.
2. **P2 If plain code cannot say in plain words what a script does, it does not run.** The user cannot read code (CLAUDE.md, rule 6).
   The words come from the parsed script, never from a model. A model's own explanation, if shown, says it is a model's.
3. **P3 The user has the final say, every time.** Asked before every script by default; wording names what changes; the user can have the
   exact script read; never elevated by VisionClaw; a file is never overwritten, deleted for good or moved without being named.
4. **P4 Input and output are always fed back.** Every round records the script as it ran, what was sent in, standard output, errors,
   warnings, the exit code, the time, and what changed. The models, the chosen skills, the chain's next link, the work sheet, the scratchpads
   and the lessons all get what is relevant of it (never all of it, never nothing).
5. **P5 Tools: the closest similar first, the download only after a question, everything tracked and removable, nothing scattered.**
6. **P6 Everything is categorised by scope**: type, type of app, app, window, control, class, role; skills and PowerShell abilities alike
   (Part 05). The most specific that fits wins.
7. **P7 Skills chain**: up to 10 skills combined into small links, each a single small job for one model, passing named slots (Part 06).
8. **P8 Blind first.** Every prompt, skill, note, question and answer is about speech, braille and the keyboard; output is shaped for the ear
   (each line stands alone, numbers exact, no tables read cell by cell, no colour). Keys of VisionClaw's own are keys every keyboard has.
9. **P9 Never break the screen reader.** Scripts never touch NVDA's process, its configuration files, its add-ons folders, audio or braille
   devices (Part 02, section 3). NVDA's settings stay behind `change_setting`.
10. **P10 Honest and measured.** Say what ran and what was only a model's guess. A scripted test is not "works in NVDA". Measure with the real
    models; write the evaluation sets before running them.
11. **P11 Language order.** For the modded SmallClaw inside VisionClaw, Python first and TypeScript first (the owner, 2026-11-20); everything that runs in NVDA is Python;
    TypeScript is the reference side (parity harness, optional bridge) outside NVDA; C and C++ only for the last-resort deep-query helpers (Part 10 section 2).
12. **P12 Last resort.** A native C++ deep-query helper, and the skills for it, come after every simpler rung (Part 10 section 3), are chosen by plain code and never by words alone,
    and are asked about every time. They only look; they run as separate programs; they are tracked and removable.
13. **P13 The plan uses its own machinery.** PowerShell + VisionClaw + the modded SmallClaw inside VisionClaw + the PowerShell tools they need (the owner's rule); C and C++ done by a
    local model use the **largest local offline model** (Part 10 section 6).
14. **P14 VisionClaw learns by itself, where appropriate, and the user owns it.** Memories, prompt lines, skills and scratchpad lines are written and recalled automatically with as little
    intervention as is right: plain code finds and places, a model at most words one checked line, a gate of plain rules decides when and where, the user is told once and can always see, undo,
    forbid and delete (Part 11).

## 5. The layout this plan adds

New files (names are fixed here so that every part and every test uses the same ones):

```
addon/globalPlugins/visionClaw/
  psrun.py               runs powershell.exe and native programs as child processes (no NVDA imports); cancel, timeout, caps
  powershelltools.py     the tools: ps_run, ps_look, ps_help, ps_history, ps_forget, ps_keep; wiring to the asking and undo
  tooltools.py           the tools: find_tool, get_tool, tools_info, remove_tool; downloads and installs; the tools window's data
  tooluui.py             (later) the window that lists what VisionClaw downloaded, with sizes and Remove
  chaintools.py          the tools: run_chain, chain_info, save_chain, forget_chain
  claw/
    pscheck.py           parses a script with PowerShell's own parser (helper process) and sorts what it finds into classes
    psdescribe.py        what a script does, in plain words, from the facts (never from a model)
    psforms.py           command forms (JSON) rendered into safe PowerShell or into an argument list; quoting rules
    psabilities.py       the ability catalog: reading ABILITY.md files, offering by scope, implementations, checks
    abilities/           VisionClaw's own abilities, one folder with an ABILITY.md each
    psfacts.py           what the running PowerShell knows: commands, help, parameters (cached), used as enums for models
    pserrors.py          PowerShell errors sorted into categories with a plain sentence and a hint for the model
    psloop.py            the iteration controller: rounds, verdicts, stop rules, the advisor, feeding back
    psalike.py           the closest similar tool or cmdlet when one is missing
    pocket.py            VisionClaw's own small read-only tools in Python (search text, list, head, tail, count, compare, hash, json)
    toolpacks.py         the catalog of tools that can be downloaded, the resolver, the manifest tools.json, removing
    scope.py             the scope ladder: the facts of where the user is, matching, specificity
    apptypes.md          which program is which type of app (the user adds to it in data/apptypes.md)
    skillchain.py        the helper that parses up to 10 skills into a chain; the compiler; the scheduler; the slots
    chains/              VisionClaw's own chains, one folder with a CHAIN.md each
    advisor.py           the secondary advisor (planner and rescue modes), ported from SmallClaw's idea
    scrub.py             removes what looks like a secret before text reaches a log, a history file or a scratchpad
    knowledge/powershell-*.md, coreutils-for-windows.md, winget.md   notes written from Microsoft's pages
    lastresort.py        the last-resort gate (rung 7): when a native helper or its skills may be chosen, and the question
    native.py            what a C or C++ request is, the checks on a helper's source and its import table, the artifact record, the largest-model choice (with modelpick)
    curator.py           automatic learning: the evidence of a request, the detectors, the candidates, the check of a line against its evidence, the placement, the notice
    learnrules.py        "when and where appropriate": never-write rows, private contexts, rates, conflicts; the levels of learnLevel
    recall.py            one place that decides which lines of which stores go to which consumer, how many, ranked by words, scope, trust, recency and MMR
  (also) learnedtools.py   the tools: learned_info, undo_learning, learn_level, never_learn, learned_skills, recall_explain
  (outside claw/)  native/<name>/  C++ source of the deep-query helpers (Route A), native/MANIFEST.json with each binary's SHA-256;  addon/native/  the built helpers (not in git)
                   tools/parity/*.ts  TypeScript reference side: SmallClaw's pure functions run on a corpus (development only; Node is not shipped);  tests/parity_*.py compare the Python port
tests/  test_pscheck.py test_psdescribe.py test_psforms.py test_psrun.py test_psloop.py test_psabilities.py test_toolpacks.py
        test_pocket.py test_scope.py test_skillchain.py test_chain_run.py test_scrub.py test_advisor.py
        live_powershell.py live_chain.py eval/requests-ps.json eval/requests-chain.json eval/requests-scope.json
```

Changed files: `claw/tools.py`, `agent.py`, `orchestrator.py`, `planner.py`, `router.py`, `skills.py`, `worksheet.py`, `scratchpad.py`,
`planning.py`, `lookup.py`, `prompts.py`, `policy.py`, `llm.py`, `shapes.py`, `busy.py`, `debuglog.py`, `changes.py`, `drivers.py`, `settings.py`,
`dialogs.py` ("How VisionClaw answers"), `skillsui.py`, `nvdatools.py` (registration), `__init__.py` (facts, settings, asking), the help files,
`CLAUDE.md`, `docs/STATUS.md`, `manifest.ini`.

### The data folder (all inside `data`, so a portable copy carries it)

```
data/powershell/scripts/    scripts the user chose to keep: NAME/script.ps1 + NAME/ABOUT.md (what it does, in plain words, made by plain code)
data/powershell/history/    one Markdown file per run: request, script as run, plain words, what the user answered, output (capped), exit code, what changed
data/powershell/backups/    copies of files a script was about to change (named by run), pruned by age and total size
data/powershell/work/       the running request's temporary files; deleted when it ends; what is left over is deleted at start
data/powershell/facts.json  what the running PowerShell knows (cached, size-capped)
data/tools/tools.json       the manifest: what VisionClaw downloaded or installed (and the native helpers it built), from where, how big, why, last used, how to remove it
data/native/<name>/         a native deep-query helper: source, the .exe, ABOUT.md, hash; data/native/build and failed: temporary (Part 10 sections 7 and 9)
data/learned/INBOX.md       everything VisionClaw wrote by itself: kind, text, evidence, scope, trust, the words that undo it (made by plain code, the user's file)
data/learned/prompts.md     learned prompt lines (a third layer, below the user's own instructions); data/learned/never.md  the user's never-learn contexts and the items "that is wrong" forgot
data/skills/learned/        learned skills (learned: yes, evidence, made); data/chains/learned/ learned chains
data/tools/<id>/<version>/  portable tools, if any
data/chains/                the user's own chains
data/apptypes.md            the user's additions to the table of app types
```

Rule: **nothing is ever written outside `data` unless the user named the place in words or said yes to a question that named it.**
A tool installed machine-wide with the user's yes (Coreutils through winget) is the one planned exception, and it is tracked.

## 6. Words used in this plan

- **Ability**: what VisionClaw can do with a PowerShell command or a small program, as data: its scope, risk, typed parameters, one or more
  *implementations* (a pocket tool in Python, a PowerShell template, a native tool such as `grep.exe`), a check that reads the result back.
  The model chooses an ability; plain code chooses the implementation.
- **Round**: one pass of the iteration loop: a piece chosen, checked, described, asked about, run, read, judged.
- **Link**: one small job in a chain. **Chain**: up to 10 links, in order, with relations. **Slot**: a named value one link writes and another reads.
- **Scope**: where something applies (Part 05). **Pack**: a set of downloadable tools (Coreutils is the first).
- **Final say**: the user's yes or no, asked in plain words, whatever the settings say.

## 7. CLAUDE.md additions (draft, to be put in at Phase 0 in the owner's own words)

Under "Local only", a seventh exception: *"The owner said on 2026-11-20: 'If tools can't be found, user must always be asked: can visionclaw use
commands to download needed tools such as grep and many others? Must keep track of what tools are downloaded and have ability to delete tools.
Must never intentionally clutter user's pc storage.' VisionClaw downloads or installs a tool only from the catalog in `claw/toolpacks.py`, only
after a question that names the tool, its size, where it comes from, what it changes and how to remove it, and never by a script a model wrote.
The first entry is `winget install Microsoft.Coreutils`, which the owner named on the same day."* Never add a catalog entry without the owner's yes.

A rules section "PowerShell is run only with the user's final say" (Parts 02 to 04 are its text), "Everything is categorised by scope" (Part 05),
"Skills chain" (Part 06) and "The agent core is extended where the plan says so" (Part 07). Update the layout and the phases lists.

From Part 10, the owner's words of 2026-11-20 as rules: *"python and typescript for the modded smallclaw inside visionclaw must be first and foremost"* (language order);
*"user gives permission to write deep query c++ helpers for mostly nvda, for visionclaw if needed, skills for visionclaw, such skills must only be used as a last resort to improve accessibility"*
(last resort, out of process, read-only); *"for rare c or c++, the largest local offline model must be used"*; *"powershell + visionclaw + modded smallclaw inside visionclaw + needed powershell tools must be used"*.

From Part 11: *"visionclaw must be able to write and recall memories, prompts, skills, scratchpad info automatically with minimal user intervention when and where appropriate"*. This **extends** three existing rules and each must be amended in the owner's words: "Memories are the user's files too ... no model writes or rephrases a memory" (observed memories by plain templates, D15); "A skill is text, chosen by plain code ... only starting words the user said are kept" (a separate learned layer, D16); and the user's own instructions in "How VisionClaw answers" (a learned layer below them, D16). "A correction is learned only with a yes" stays unless D17 relaxes it.
