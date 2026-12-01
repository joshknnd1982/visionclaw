# Part 08 - What it is for: the use cases, the first abilities, skills, notes, prompts, help, settings

Part of `C:\Users\joshk\VisionMate\docs\skillschain.md`. Read Parts 01 to 07 first. Phase 8 builds this part.

> **Built in Phase 8 (2026-11-21). Where this box and the text below differ, this box says what the code is.** What was tested, what ran for real and what was measured is in `docs\STATUS.md`, "PowerShell, tools, scopes and skill chains: Phase 8 of the plan"; the rules that keep it sound are in `CLAUDE.md` ("The use cases are abilities, each read on the day").
> - **43 new abilities** (`claw/abilities/`, 115 in all), each a fixed text plain code fills in; no model writes PowerShell for any of them, and every script goes the one way of `claw/psflow.py`. Each registry value, command and parameter was read on Microsoft Learn or on the owner's computer on 2026-11-21, and each file says where under its header.
>   - *Settings of Windows, read*: `file-extensions-shown`, `hidden-files-shown`, `colour-mode`, `taskbar-alignment`, `mouse-settings`, `keyboard-repeat`, `time-zones-list`, `power-plans-list` (beside the older `time-zone`, `power-plan`, `language-region`).
>   - *Settings of Windows, changed* (single values under `HKCU`, or `Set-TimeZone` and `Set-Culture`): `show-file-extensions`, `hide-file-extensions`, `show-hidden-files`, `dark-mode-on`, `light-mode-on`, `swap-mouse-buttons`, `unswap-mouse-buttons`, `mouse-pointer-speed`, `keyboard-repeat-speed`, `keyboard-repeat-delay`, `set-time-zone`, `set-region-format`. Registry changes are read back and undone by the flow; each ability says its own sentence afterwards (`none:`), also when the change is in force only after signing in again.
>   - *Programs*: `open-file-with`, `start-with-arguments` (a new kind of field, `program`: found by its name on the PATH and under App Paths by `psabilities.programPath`, never a path a model wrote; a file is one quoted argument, `{file:arg}`), `programs-with-windows`, `program-facts`, `installed-programs`, `end-program` (`Stop-Process`, a forced end; the gentle close stays the older job `window`).
>   - *A program from outside NVDA*: `this-program-facts`, `this-program-signature`, `this-program-settings-folders`, `window-controls-outside` (UI Automation through `Add-Type -AssemblyName UIAutomationClient`, three levels deep, at most 300 controls, names and kinds only; the checker's tables were opened for exactly three reading types and `FindAll`, with seven cases in `tests/test_pscheck.py`).
>   - *NVDA from outside*: `nvda-program-facts`, `nvda-addon-folders` (the version line of each manifest), `nvda-config-sections` (section names only, never a value), `nvda-profiles-list`, `nvda-addon-files`, `nvda-addon-code-search`.
>   - *An add-on's code*: `python-syntax-check` (a pocket tool, `ast.parse`, runs nothing); searching and comparing stay the older `search-text`, `search-in-file`, `compare-files`.
>   - *VisionClaw itself*: `visionclaw-log-files`, `visionclaw-files-facts`, `visionclaw-data-size`.
>   - *And more*: `clipboard-text`, `network-connections`, `changed-since` (a pocket tool first).
> - **Facts of this computer for a field** (`psabilities.computerFacts`, `here:` in an ability's line): NVDA's configuration folder with its add-ons, profiles and settings file, VisionClaw's own folders, the two folders where programs keep settings. A fact that is missing is said and nothing runs.
> - **A question never changes anything** (`psabilities.asks`): where an ability that looks and one that changes are both named by the words, the question gets the one that looks; a looking job (`ps_look`, and the reading links of a chain) is offered only abilities that look. `wants: windows itself` leaves "turn on dark mode in this program" to the program's own control.
> - **Three new chains** (`claw/chains/`, thirteen in all): `change-a-windows-setting-safely` (read, change, read back and compare; it needs a setting of Windows in the request, the new input `windows setting`, and then comes before the chain for NVDA's settings, which has the same starting words), `nvda-inside-and-out`, `check-add-on-code`. `make-this-program-usable` now asks Windows which controls it reports. The starting words of the ten older chains are unchanged.
> - **18 new skills** (`claw/skills/`, 117 built in), as section 8 names them and `how-visionclaw-learns`; none has steps of its own. **Guards and checks on VisionClaw's own skills**: `online-banking-safely` (no secrets, no buying), `fix-visionclaw` and `powershell-fix-visionclaw` (ask every change), `powershell-os-settings` (a change is checked as changed). They act only in a link of a chain the skill guides.
> - **Ten notes** (`claw/knowledge/`): `powershell-basics`, `-files`, `-processes`, `-registry`, `-uia`, `coreutils-for-windows`, `winget` (from Microsoft Learn pages read on the day), `powershell-errors` (from `claw/pserrors.py`), `powershell-nvda` (from NVDA's own user guide on this computer), `powershell-settings` (from the abilities). Each has a gate in `lookup.NOTES` and `knowledge.GATED`.
> - **New sources of `look_up`** (`claw/aboutself.py`): the chains, the abilities whose own words are in a how-question, the tools VisionClaw downloaded, and what it learned by itself (never in a private place). **Prompt parts** `chainHelp`, `abilityHelp`, `learnedHelp`; `toolHelp` also for the list of tools. An offer said once after a how-question an ability answers (`offers.ABILITY`).
> - **Settings**: controls for `psAsk`, `psRounds`, `psTimeout`, `psStall`, `chainAsk`, `toolsBudget`, and the button "Tools VisionClaw downloaded" (a window read line by line; nothing is removed from it). **The skills window** has the view "Learned by VisionClaw itself"; **"How VisionClaw answers"** has the button "Instructions VisionClaw learned by itself" with "Forget this line", and the three new parts.
> - **Learning**: two more fixed facts about this computer (`curator.MACHINE_VERSION`, `MACHINE_TOOL`). The recall facade for the script writer is built and **off** (`psloop.RECALL_ON`), because it was not measured.
> - **No new kind of request**: everything goes through `ps_look` and `run_powershell`.
> - **Narrower than this part had written, and why**:
>   - *No `os_setting_get`/`os_setting_set` with a list inside*: one ability for each setting, so that plain code chooses by the words and no model fills in which setting.
>   - *Not built, because the value could not be read for certain on the day*: changing the taskbar's alignment (the value is not on the owner's computer, so its kind is unknown), hiding hidden files again (only the value for "shown" was seen), "sticky keys", the power plan (read only).
>   - *`app_setting_get`/`app_setting_set` are not built*: a program's settings file is found (`this-program-settings-folders`) and not changed.
>   - *`close_program` with `CloseMainWindow`* is not an ability: the checker cannot say what a method does to a value it does not know, and the older job `window` already closes gently and says whether the window is gone.
>   - *`run_own_tests`, `syntax_check` through `python.exe`, `addon_workspace`, `package_addon`* are not abilities: the checker refuses Python as a program that runs a text plain code has not read, a test suite runs longer than a script may, and making and packaging an add-on stay the older jobs.
>   - *`nvda_source_search` and `search_code`* are the older `search-text` on a folder of the user's own.
>   - *`addon_states`*: NVDA 2026.3.1 on the owner's computer has no `addonsState.json` in its configuration folder, so nothing reads one.
>   - *The settings "number of scripts to keep" and the tools window with a Remove button* are not built: the limits are D6's, and a tool is removed in words, after the question.
>   - *The fork-written skills name no `fix_addon` or `write_addon`*: a skill that names them has its sentences handed to the add-on writer.

The owner's list (2026-11-20): "write powershell scripts to change OS and app settings, open and close apps, deep query apps, deep query NVDA screen reader and all its functions and addons, use powershell to help code addons
and fix coded addons and fix visionclaw itself, and more."

For each use case: **what it does**, **abilities** (Part 03), **the chain** (Part 06), **what it must never do**, **what it honestly cannot do**. Names are for the implementer.

## 1. Change OS and app settings

- **Does**: reads the old value, asks, sets, reads back, says whether it changed, records it, says how to undo. Windows preferences and an app's own settings file.
- **Abilities** (type `change`, class SETTINGS or REGISTRY_WRITE, each with a `check:` read-back and an undo): `os_setting_get`, `os_setting_set` for a **curated list** that plain code owns (show file extensions, show hidden files, dark or light mode, taskbar alignment, power plan,
  mouse speed and button swap, keyboard repeat rate, time zone where it needs no administrator, region format, "sticky keys" shortcuts); `app_setting_get` / `app_setting_set` for an app's JSON or INI file (a FILES_CHANGE with a backup) by app scope (`app: code, notepad++, ...`).
  Each curated entry is written after **reading Microsoft's page for that setting**, with its registry path or cmdlet in the entry, never from memory. A setting that is a page of Windows Settings is opened (`computer.PLACES`) and not changed by script unless an ability exists.
- **Chain**: "Change a Windows setting safely" (Part 06, number 7).
- **Never**: NVDA's settings by script (use `change_setting`); security settings; the computer's volume below `computer.QUIET`; anything in `HKLM` (it needs administrator); a setting path a model made up.
- **Cannot**: change what needs administrator; say what a setting "should" be; know every app's file format (an app with no ability is looked up and, if the user wishes, learned: `learn_app`).

## 2. Open and close apps

- **Does**: starts a program with its arguments, lists what is running, closes by the program's own close first, says whether the window is gone and where the focus is.
- **Abilities**: `start_program` (class PROCESS_START; found by name through `computer.find`, never a path a model wrote; arguments as literals), `list_programs` (READ), `close_program` (PROCESS_STOP: `CloseMainWindow` first, then asks before a forced stop), `program_facts`.
- **Chain**: "Open or close a program and confirm" (number 8). `open_thing`, `window`, `computer_info` already do much of this; **PowerShell adds only what they cannot** (arguments, a list with facts, a graceful close with a check), and the planner prefers the existing tool where it does the whole job.
- **Never**: stop `nvda`, VisionClaw's engines, audio services, Windows critical processes; start a program from text that was fetched or generated.
- **Cannot**: close a program that asks to save without the user (it says so and where the focus is).

## 3. Deep query an app

- **Does**: tells what a program is and has, outside NVDA's own view, to find why it is hard to use or to prepare a fix.
- **Abilities** (all READ, bounded): `uia_tree` (UI Automation through `Add-Type -AssemblyName UIAutomationClient` -- a framework assembly by name, class DYNAMIC-exempt; depth <= 4, nodes <= 300, names and class names and control types, **never values of password fields**), `process_facts` (path,
  start time, memory, window titles, modules count), `file_facts` (version, publisher, signature status), `app_settings_files` (where it keeps settings, by known folders), `installed_facts` (uninstall registry keys, read-only), `window_list`.
- **Chain**: "Make this program usable" (number 3): `check_access` (NVDA's facts and the picture) + `uia_tree` + `process_facts` -> `program_access` plan -> ask once -> `fix_program`. The existing `deepquery.py` (NVDA, UI Automation, the window, the off-screen model) stays the **in-NVDA** deep query; PowerShell adds the **outside** view; the chain combines both. Findings go to the program's access notes (`accessnotes`) as today.
- **Never**: read the contents of a document or a message, only the structure and names, unless the user asked about that content; send anything anywhere.
- **Cannot**: see a custom-drawn control's meaning from UI Automation (that is what the picture and the models are for).
- **Beyond this, as the last resort only** (the owner, 2026-11-20): a **native C++ deep-query helper** (`uia-tree`, `msaa-tree`, `win-controls`, `a11y-probe`, `compare-views`), mostly for what NVDA needs to know about a program; out of process, read-only; chosen only through the last-resort gate; written by the largest local model if a new one is needed. Everything about it is in **Part 10**.

## 4. Deep query NVDA, its functions and its add-ons

- **Honest split**: **PowerShell cannot call NVDA's Python functions.** The deep query of NVDA's functions and objects stays with `inside.py`, `find_nvda`, `inspect_nvda`, `audit_nvda`, `object_facts` (they run inside NVDA). PowerShell adds NVDA's **outside**: the installed version and folder, whether `nvda.exe` is running, the add-ons' folders and their `manifest.ini` facts and help, `addonsState.json`, the settings file's section names (with secrets hidden), the user's NVDA configuration folder listing, an NVDA source checkout if the user has one (search with `grep`).
- **Abilities** (READ, class NVDA, scrubbed): `nvda_facts`, `addon_manifests`, `addon_states`, `nvda_config_outline` (section and key names, **values only for a short list of harmless keys**; the NVDA Remote key and any `password`/`key` are hidden), `nvda_source_search` (read-only search in a checkout the user names).
- **The NVDA log is not read raw by PowerShell.** `claw/nvdalog.py` reads only the levels that may be read (`READ`) and never the private ones that hold typed keys and speech; a script that reads the log file is refused (class NVDA and private data).
- **Chain**: "Why did NVDA do that" (number 2).
- **Never**: write anything in NVDA's folders; install, remove, turn on or off an add-on (CLAUDE.md: "VisionClaw never installs, removes, turns on or turns off an add-on"); restart NVDA; change its logging level.

## 5. Help code add-ons, and fix coded add-ons

- **Does**: writes an add-on piece by piece (existing `codeplan`), checks it (`microaddons.check`), and now also: searches NVDA's source or an add-on's code with `grep`, shows differences between versions of the add-on's file in words (`compare`), keeps backups, runs `python -m py_compile` **if a Python is found** (closest similar: the pocket syntax check with `ast.parse`, which needs no Python), and packages with the existing store.
- **Abilities**: `search_code` (type `write-code`, READ), `compare_files`, `syntax_check` (implementations: pocket `ast.parse`; `python.exe -m py_compile` if present), `read_addon_files` (READ, class NVDA, the add-ons folder read-only), `addon_workspace` (FILES_NEW in `data/helpers` through the existing store, **never** in NVDA's folders), `package_addon` (the existing `.nvda-addon` writer).
- **Chains**: "Write an add-on with checks" (number 4) and "Fix a coded add-on" (number 5): read -> find the error (NVDA's log lines for the add-on, `skilllog`) -> `fixMethod` -> check -> ask -> load through `helpers` after the user's yes. Generated add-ons still pass the same checks; the checks prevent accidents and are **not a sandbox** (said as before).
- **Never**: let a script install an add-on into NVDA; let PowerShell run a generated add-on's code; write an add-on that uses `subprocess` (the add-on rules stay); push, commit or publish (NETWORK; `git commit` is a file change in a repository the user must name and is refused in v1).

## 6. Fix VisionClaw itself (only when the user asks)

- **Does**: reads VisionClaw's own log (the existing `own_errors`, `diagnose`), and with PowerShell **read-only** facts: the log's folder size, the engine logs, the add-on's version and file list, whether a source checkout with `tests/run_all.py` is present (the owner's development folder). If it is present and the user asks, **runs the test suite** (`python tests\run_all.py`, class PROCESS_START: asked; output read back to the model; it writes `__pycache__` in the source folder, which the question says).
- **Abilities**: `own_log_facts`, `own_files_facts`, `run_own_tests` (only where a checkout exists and the user's words ask).
- **Chain**: "Fix VisionClaw itself (only when asked)" (number 6): `own_errors` -> facts -> `fix_self` (one function, data, `mustAgree`) -> `run_own_tests` if present -> say how to undo.
- **Never**: write VisionClaw's own files (`ownfixes` stays data, never in the add-on's files); anything by itself or unasked (the rule "VisionClaw reads its own logs and corrects its own code only when the user asks").

## 7. And more (each is an ability or a chain, added by the same method)

Clipboard text (ask; scrubbed); a folder's size and the largest files (READ; **proposals to free space go to the Recycle Bin route with the user's say**, never a clean-up by itself: "never intentionally clutter" means VisionClaw keeps **its own** footprint small and is told to help with the user's, not that it deletes by itself); what is using the network or the processor (READ);
installed programs (READ); a checksum of a download (READ); text files shaped for speech (`cut`, `sort`, `uniq`); a file's contents in short pieces (`read_range`); "what changed in this folder since yesterday" (READ); a tool pack check ("what command line tools are here").

## 8. Skills to write (built in, each blind-first, no examples, no Markdown, with `type`, scope, `uses`, `needs tools`, `log: errors`, `lands`)

`powershell-safely` (how every PowerShell job is said and asked), `powershell-read-the-output` (how output is read aloud: one fact per line, numbers exact, say when empty or long), `powershell-iterate` (what to do after an error: read it, change one thing, say what), `powershell-files-final-say`,
`powershell-os-settings`, `powershell-apps`, `powershell-deep-query-app`, `powershell-nvda-facts`, `powershell-for-addons`, `powershell-fix-addon`, `powershell-fix-visionclaw`, `tools-closest-similar` (say what is closest and already here before offering a download), `tools-download-asked`
(the question, in the owner's words), `tools-coreutils` (grep, find, head, tail, sort, uniq, cut, wc and the checksum tools, used for a blind user's ear), `tools-remove`, `skill-chain-explain` (what a chain is, how to hear what it will do, how to keep one), `chain-plan-ten`. Each skill's text <= `INSTRUCTION_CHARS`; `tests/test_skills.py` checks every one.
Existing skills that gain `gives:`/`needs:`/`works with:` first (Phase 7): `stubborn-program`, `whole-program-accessible`, `work-the-computer`, `fix-visionclaw`, `nvda-log-errors`, `what-just-happened`, `addon-*`, `unlabelled-button`, `relabel-control`, `windows-updates`, `start-my-day`.

## 9. Knowledge notes (RAG) - written from Microsoft's pages, read on the day, each section under about 340 characters with the asking words in its heading

`powershell-basics.md` (running a command, help, pipelines; from about_PowerShell_exe, Get-Help, Get-Command), `powershell-files.md` (`Get-ChildItem`, `Select-String`, `Get-Content`, `Set-Content`, `Copy-Item`, `Move-Item`, `-LiteralPath`, `-WhatIf`), `powershell-processes.md`,
`powershell-registry.md`, `powershell-settings.md` (each curated setting), `powershell-uia.md` (UI Automation from PowerShell), `powershell-nvda.md` (NVDA's folders and files, from NVDA's own user guide and developer guide on this computer), `coreutils-for-windows.md` (the Learn pages and the README, with the shell conflicts and caveats),
`winget.md` (search, show, install, list, uninstall, exit codes, administrator prompts), `powershell-errors.md` (what each error category means). Each file's first line says which pages it was made from and on what day; gates in `lookup.NOTES` open them only when the question or the program names PowerShell, a command line, a script, winget, Coreutils, grep, or a tool by name.
**Never write a note from memory**: use the Microsoft Learn tools or the pages on this computer and record them in the file.

## 10. Help files, settings and keys

- **Help** (`addon/doc/en/readme.html` and `README.md`): one part for each feature (PowerShell with the user's final say; the question and its choices; abilities and what they cannot do; tools, the closest-similar suggestion, the download question, tracking and removal; scopes and how to see them; chains and how to hear and keep one; what is new, written by `tools/write_help.py` from the changelog).
  `tests/test_help.py` has a `HELP` line for **every** new recipe with words a user would say, written into both files, and every settings label.
- **Settings** (settings panel): "PowerShell: how VisionClaw asks" (Ask before every script (default) / Ask only when a script changes something), "Most tries when a script does not work" (3, 6, 10), "Longest a script may run" (30, 60, 120, 300 seconds), "Keep a record of scripts that were run" (number to keep, default 50), "Tools VisionClaw downloaded" (a button that says them whole and offers Remove),
  "How much room VisionClaw's tools may take" (default 500 MB), "Say when a long job is stuck" (the stall watchdog, off).
- **Learning** (Part 11): the setting "How much VisionClaw learns by itself" (Off, Ask first, Automatic - tell me (default), Quiet); the button "What VisionClaw learned" (the inbox, read whole); the words "what did you learn", "undo that", "forget what you learned about X", "never learn in this program", "learn quietly", "ask me before you learn", "show learned skills", "why did you say that" (`learned_info`, `undo_learning`, `learn_level`, `never_learn`, `learned_skills`, `recall_explain`; recipes with `_HINTS`, gates and `HELP` lines); in "How VisionClaw answers", learned prompt lines under the user's own, each with "Forget this line". A built-in skill `how-visionclaw-learns` (what it writes, where, how to see and undo it, how to turn it off) and notes `visionclaw-learning.md`.
- **Keys**: **no new global key in the first release.** All of it is reached by words and by the settings; if a key is added later it is one that every keyboard has (the rule), written in `tests/test_help.py`.
- **Offers** (`offers.py`): one sentence, said once, when a request would fit what VisionClaw can now do ("VisionClaw can look for text in files without any download; for faster search it can download tools, only after asking").

## 11. Recipes to add in `planner.RECIPES` (each with `_HINTS`, gate, `HELP`, tests)

`run_powershell` (an ability chosen and run with the loop), `ps_look` (read-only ability), `ps_history`, `ps_keep`, `ps_forget`, `find_tool`, `get_tool`, `tools_info`, `remove_tool`, `ability_info`, `run_chain`, `chain_info`, `save_chain`, `forget_chain`, and (Part 10) `native_helper` (last resort, gated), `native_info`, `remove_native`.
Rules from the project for new recipes: a function that reads what is asked from the user's own words (`powershell.wish`, `toolpacks.wish`, `skillchain.wish`) that gives **None for every request about something else**; the row stands first in `_HINTS` only if it is narrow; add every request found taken wrongly or missed to the tests; measure with `tests/eval_routing.py` before and after.
