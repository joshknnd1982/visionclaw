# Part 02 - Running PowerShell with the user's final say

Part of `C:\Users\joshk\VisionMate\docs\skillschain.md`. Read Part 01 first. Phase 2 builds this part.

The owner (2026-11-20): "letting it run windows powershell commands of **all kinds.** user always has final say when doing this though."
"When manipulating files using powershell, user has final say." "Read both input and output from powershell, always being fed back."
"Must never intentionally clutter user's pc storage." "all kinds" is met by running **any command the checker can explain**; the final say
is the user's; what plain code cannot explain does not run (P2).

> **Changed in Phase 0 (2026-11-20). This box wins over the text below it where they differ.** The owner's answers are in the master file, section 6; what was found on his computer is in its section 8 and in `docs\STATUS.md`.
> - **The command line** (section 1): `powershell.exe -NoProfile -NonInteractive -Command <starter>`. The starter is one fixed line owned by VisionClaw, about 300 characters: it reads standard input as UTF-8, sets `[Console]::OutputEncoding` and `$OutputEncoding` to UTF-8 without a BOM, and runs what it read as one script block. The script, with VisionClaw's wrapper around it, goes in on standard input. Never `-EncodedCommand`, never a file, never `-Command -` or `-File -`. So a candidate script cannot read standard input.
> - **The class DYNAMIC** still refuses `[scriptblock]::Create` inside a candidate script; the starter is VisionClaw's own fixed text and is no candidate.
> - **Errors and the exit code**: the wrapper gathers error, warning and other records itself and ends with one marker line of JSON; what arrives on standard error is not sorted by. The exit code alone never says that all went well: it is 0 after an error that did not stop the script.
> - **Ending it** (cancel and timeout): the child is put into a job object when it is started, and the job object is ended. `taskkill /T` is only a second means: it misses what a child that has already ended left running. Read the job object functions on Microsoft Learn in Phase 2; do not write them from memory.
> - **PATH**: the child gets NVDA's PATH. The wrapper adds the folders of the machine and user PATH in the registry and VisionClaw's tool folders that are missing; it takes nothing away.
> - **Administrator (D5, not the default)**: the class ADMIN is no longer REFUSE. VisionClaw may start a step as administrator itself, after the user's yes, every time (`mustAgree`), for anything the checker can explain, also a script a model wrote. The question says that it runs as administrator, names every change, and says whether Windows will ask again, read from User Account Control's setting on that computer (on the owner's it will not). VisionClaw never answers a Windows permission prompt. **Before any elevated step is built, Phase 2 must design and show**: how the output of an elevated child is read (it does not inherit the pipes), and how it is stopped: a program without administrator rights cannot end one that has them, so the elevated wrapper must itself watch for the stop and for the time limit and end its own children. Until that works, no elevated step is run, and the answer says the step is the user's to do, and how.
> - **When Windows security stops a script (D19)**: an error category of its own. VisionClaw says plainly that Windows security stopped it. It may try once more with the same script, unchanged, passed in the other plain way (written out after `-Command` where it is short enough), and says that it did. If that is stopped too, it stops. Never an encoded or changed form, never a script cut into pieces to get past a block, never a third try. Found in Phase 0: Windows Defender stopped test commands with a very long encoded text.
> - **The preview with `$WhatIfPreference`** (section 6, point 3): only for a script with no .NET method call and no native program in which every changing command is known to take `-WhatIf`. Measured: the preference reaches cmdlets, module functions, `>`, `>>` and `Tee-Object -FilePath`; it does not reach `[System.IO.File]::WriteAllText` or `cmd.exe /c echo x> file`, which wrote their files.
> - **D4, D6, D7, D10** were answered as the defaults this part assumes: ask before every script; 50 runs and 20 MB of history, backups 14 days and 200 MB; secrets hidden everywhere and said; scheduled tasks, start-up entries, profile edits and `git commit`/`git push` refused in the first release.

> **Built in Phase 2 (2026-11-20). Where this box and the text below differ, this box says what the code is.** What was tested, and what ran for real on the owner's computer, is in `docs\STATUS.md`, "PowerShell, tools, scopes and skill chains: Phase 2". Not committed. Nothing ran inside NVDA.
> - **The files**: `psrun.py` (the child process), `claw/pscheck.py` (the facts from PowerShell's parser, and the sorting), `claw/psrules.py` (the tables as data: classes, 254 commands, 149 programs, types, places, registry keys), `claw/psdescribe.py` (the plain words), `claw/psflow.py` (one script from check to history, with everything from outside handed in, so that it has no NVDA dependencies), `claw/pskeep.py` (history, backups, the work folder, kept scripts, pruning), `claw/pserrors.py` (the categories of running at all; Phase 4 adds the rest), `powershelltools.py` (the tools), `tools/ps_try.py` (the same flow from a terminal, for developers). `psrules.py`, `psflow.py`, `pskeep.py` and `ps_try.py` are not in Part 01's layout; they are now.
> - **The tools are raw and not reachable by words yet.** `ps_run`, `ps_look`, `ps_history`, `ps_forget`, `ps_keep` are in a registry of their own, `plugin.psTools`, and are **not among the tools the models are offered**: no kind of request leads to them (Phase 3 gives them their jobs), and a tool that no kind of request uses would be open to every plan a model writes itself (`router.tools`). So nothing a model reads changed in Phase 2. **Phase 3 must move them into the main registry together with their recipes and gates, never before.**
> - **The command line** is `powershell.exe -NoProfile -NonInteractive -Command <STARTER>`, 309 characters of starter, by full path (`Sysnative` from a 32-bit NVDA). Standard input holds ten digits (the length of VisionClaw's own program), the program, then the payload as plain data in `$VCPayload`. **A script is payload: it is never part of the command line and never spliced into VisionClaw's own text**, for a run and for a check alike. The child gets no script policy from its parent (`PSExecutionPolicyPreference` is taken out), and its `PSModulePath` is the modules that came with Windows and those in Program Files, in the check and in the run, so that a command means at the run what it meant at the check.
> - **Records**: an error, a warning, what a program wrote to its error output, and the end are each one line that begins with a random marker the script cannot know (the wrapper's own names are private to its scope). They come as they happen, so that a script that leaves by its own `exit`, or is ended, has lost none. Objects are laid out as PowerShell's console lays them out, 250 columns wide; text is written as it is.
> - **Ending**: a job object made before the child is given its input (until then it runs only the starter, so nothing can start outside the job); `TerminateJobObject` on a stop, on the time limit and at the output limit. Output is read with `PeekNamedPipe`, so nothing ever waits on a pipe that something the script started holds open. At a normal end everything the script started is ended too, **unless the checker found that it starts a program the user was told about**: then the job is released and that program lives on. `taskkill` is not used at all.
> - **The checker** asks `StaticParameterBinder` for each command, so positional and shortened parameters are known by their real names; a provider's own parameters (`-Wait`), which the binder does not place, are read from what is written. Looking a command up may load the module it is in, as typing its name does; nothing of the candidate runs. The helper is strict with itself (`Set-StrictMode`): where it meets something it does not expect it fails, and then nothing runs. `pscheck.parseMany` checks many scripts in one start (280 in about 10 seconds); one check takes 0.4 to 0.8 seconds, the first of a session about 2.5.
> - **Narrower than the matrix, on purpose, in this first build**: files are written only in the user's own folders and in VisionClaw's work folder (`data/powershell/work`), **not anywhere in `data`** (a script must not plant a memory or a setting); a whole folder is never copied, and a choice of files (`-Recurse`, `-Filter`) is never changed, because plain code cannot name each file; a registry change is one value under HKCU with `Set-`, `New-` or `Remove-ItemProperty`, never a whole key and never `reg.exe`; a program is ended by its name only, never by a number; `AUDIO_BRAILLE` is always refused (the way through `claw/drivers.py` comes with the abilities); `SETTINGS` is asked about and said to be something VisionClaw cannot put back (reading the old value and reading back come with the abilities of Part 08); a console program that is in no table is UNKNOWN and not run, a program with windows that is in no table is PROCESS_START and asked about, told apart by the program file's own header.
> - **Ways round the check that the corpus holds** (each refused): a variable changed by a side route (several at once, another scope, `-OutVariable`, `Tee-Object -Variable`, `Set-Variable`), a wildcard that reaches into a folder of keys, a listing of a folder that is not the user's piped into a command that reads files, a link or a short name that leads out of the user's own folders (paths are judged by where they really lead), a hidden stream of a file, parameters handed over as a table, a function or an alias that gives a command another meaning, a comment that says the script is safe.
> - **Asking**: at most five answers; "Run it, and whatever only looks for the rest of this request" is offered only for a script proven to only look; "Say first what it would do" only where every changing command takes `-WhatIf` and the script calls no .NET method and no program. The yes is for the exact text (its SHA-256 is in the facts and the history). The settings `psAsk` (every, changes; every is the default) and `psTimeout` (30, 60, 120, 300; 60 is the default) are in the configuration; **they have no control in the settings panel yet** (Phase 8), so today they can only be changed in `nvda.ini`.
> - **Undo**: a file a script made goes to the Recycle Bin (never deleted; where there is no Recycle Bin to use, it is kept aside with the backups); a changed file is put back from its copy, and what was in it is kept aside; a move is turned round; a registry value is put back with Python's own `winreg`, which also read it before the run, so no script is needed for either. Only what really changed is recorded: after the run everything is looked at again.
> - **Not built from this part**: `pwsh.exe` (D3: stay on 5.1); the program's own close before `Stop-Process` (`CloseMainWindow`); asking whether to keep a file a script made (it is named in the question, listed in the answer, and can be undone); feeding a refusal back to a model as an error round (the `Outcome` has the category and the facts; the loop is Phase 4); the landing sentence after a script moved the focus (comes with the recipes); the questions the tools ask are not in the evidence record yet (Part 07's box, Phase 7b).
> - **An elevated step**: designed and shown without administrator rights; section 10 below. **Nothing starts anything as administrator**, and a script that needs it is told to be the user's to do.

## 1. The two runners (`psrun.py`, no NVDA imports)

`psrun.run(spec, task, ...)` runs one of:

1. **PowerShell**: `powershell.exe` (Windows PowerShell 5.1, always present on Windows 11; `pwsh.exe` only if it is installed and the user
   chose it). Command line: `-NoProfile -NonInteractive -Command` and VisionClaw's short fixed starter, with the script on standard input as UTF-8 (decided in Phase 0;
   see the box above). **Never `-ExecutionPolicy`, never a change to any policy, never `-WindowStyle` tricks, never `-EncodedCommand`.** `-Verb RunAs` only for an elevated step the user said yes to (D5, the box above).
2. **Native**: a program with an **argument list, no shell** (`subprocess` with a list, `shell=False`). Used for abilities whose
   implementation is `grep.exe`, `rg.exe`, `winget.exe` (only for the catalog, Part 04) and the like, by **full path** (SmallClaw's MCP fix
   used the same rule: no shell, an allowlist, a sanitised environment). Quoting problems cannot happen: there is no quoting.

Both:

- `CREATE_NO_WINDOW`; standard input closed (or the script); no window, no console, no focus change. A command that wants a window
  (`Out-GridView`, `Show-Command`, a message box, `Read-Host`, `Get-Credential`) is class WINDOW_UI and refused (section 3).
- Output read from pipes, **standard output and standard error separately**, plus the exit code, the seconds taken, and (PowerShell) the warnings
  and errors as structured items: the wrapper (a fixed text owned by VisionClaw, never written by a model) sets
  `$ErrorActionPreference = 'Continue'`, `$ProgressPreference = 'SilentlyContinue'`, `[Console]::OutputEncoding` and `$OutputEncoding` to UTF-8 without a BOM,
  rebuilds `PATH` from the machine and user registry values plus VisionClaw's tool folders, sets the working folder, runs the script in a
  `try/catch`, and ends with one marker line that carries the exit code and the error records as JSON. Phase 0 measures what survives.
- **Cancel**: poll `task.cancel` every 0.2 s (the project rule: no blocking wait that ignores it); on cancel end **the job object its child was put into**
  (Phase 0: `taskkill /T` alone leaves running what an ended child started) and say so. **Timeout**: default 60 s, the setting offers 30, 60, 120 or 300; the question says the limit; a longer one needs a yes of its own.
- **Output caps**: read at most `MAX_OUTPUT` (suggested 2 MB) into memory, then stop the process and say that the output was longer than that;
  store at most `KEEP_OUTPUT` (suggested 256 KB) in the history file and say so in the file. A model is shown the relevant parts
  (`scratchpad.relevantText`), never a blind cut after the beginning; the user can ask for the whole output (`ps_history`).
- Environment: the child inherits NVDA's; `VISIONCLAW=1` is added; PATH is set by plain code as above (never by a model). No variable is
  ever taken from a script into VisionClaw.
- Every run is a job on `plugin.board` (`busy.py`), so the user hears how far it is; NVDA+Alt+X stops it.
- `psrun` has a stand-in in `tests/test_nvda_stub.py`: **tests never run a changing script, never install, never delete**. Real runs in tests are
  read-only and harmless (`Get-Date`, `$PSVersionTable`, parsing).

## 2. The checker (`pscheck.py`): facts from PowerShell's own parser

`pscheck.parse(text)` starts a short helper process (a fixed script owned by VisionClaw; the candidate text goes in through a file or stdin, **never
spliced into the helper's text**) that calls `[System.Management.Automation.Language.Parser]::ParseInput` and walks the syntax tree. It returns JSON facts;
**nothing of the candidate runs**. If the helper cannot start, nothing runs (there is no weaker fallback for scripts of level 3 and 4).

Facts to collect, each with its place in the text:

- parse errors; the commands (name as written, resolved name after aliases from `Get-Alias` and `Get-Command` of the running PowerShell, whether
  the name is a literal or built from a variable or an expression); every parameter and its argument (literal, variable, expression); pipelines;
  redirections and their targets (`>`, `>>`, `2>`, `*>`); method calls and static member calls with the type named; type literals and casts; script blocks and
  where they are passed; string expansions with `$()`; `param` blocks; loops (`while ($true)`, `for (;;)`); `exit`; `using`; `#requires`; here-strings; splatting; native programs (a command
  that is not a cmdlet, function or alias: a path or a name found on PATH).
- **Constant folding** of simple assignments (`$p = 'C:\Users\x\a.txt'; Remove-Item $p`): a variable that holds only a literal is replaced by it, so
  the plain-words description and the path guard see the real path. A path that cannot be folded is a path plain code cannot name: the script is
  rewritten by the model (told in general words that paths must be literals) or refused.

`pscheck.sort(facts, where)` returns a `Report`: `classes` (set), `refusals` (list of (class, reason in plain words)), `changes` (list of what is changed, each
with kind, target, old state if readable), `looks` (what is only read), `opens` (windows and programs started), `unknown` (anything it cannot sort),
`risk` (the highest class), `reversible` (whether VisionClaw can put it back), `duration` guess (loops, sleeps).

## 3. Classes and the policy for each (the matrix)

Default ask mode is **every script is asked about** (decision D4). The column "when proven" says what the user's setting "only ask when it
changes something" may relax. Nothing in a row marked REFUSE can be relaxed by any setting or by any model.

| Class | What it is | Policy | Notes |
|---|---|---|---|
| READ | only looks: `Get-*`, `Select-String`, `Where-Object`, `Measure-Object`, `Sort-Object`, `Format-*` into strings, `ConvertTo-Json`, reading files and the registry, native tools marked read-only | ask; when proven read-only the user may allow "carry on with scripts that only look in this request" | Proven by the checker, never by the model's say-so. A `Get-Content -Wait`, an endless loop or a huge directory scan is not "proven": bounded by timeout and caps and said. |
| FILES_NEW | creates a file or folder that does not exist | ask; the names are listed | only in the user's own folders (`computertools.insideOwn`) or VisionClaw's `data`; never in Windows, Program Files, NVDA's, or VisionClaw's add-on folders |
| FILES_CHANGE | writes into, renames, moves onto or copies over an existing file (`Set-Content`, `Add-Content`, `Out-File`, `>>`, `Clear-Content`, `Rename-Item`, `Move-Item`, `Copy-Item -Force`, `tee`, `mv`, `cp`) | ask; every file named; **a backup is made first** (section 6); a preview where possible | never overwrites without a question that names the file and says what is replaced |
| FILES_DELETE | `Remove-Item`, `del`, `rm`, `rmdir`, `unlink`, `[IO.File]::Delete`, `Clear-RecycleBin` | **REFUSE as written.** The same job is offered through `change_file` (the Recycle Bin, always asked) | "nothing is ever deleted for good" (CLAUDE.md, 3.48). Inside VisionClaw's own `work` and `history` only, plain code deletes its own files. |
| REGISTRY_READ | `Get-ItemProperty`, `reg query` | READ | secrets paths are class SECRETS |
| REGISTRY_WRITE | `Set-ItemProperty`, `New-ItemProperty`, `Remove-ItemProperty`, `reg add`, `reg delete` | ask; the old value is read first and recorded; only `HKCU` unless an ability says otherwise; `HKLM` is not written (it needs administrator, which VisionClaw never uses) | recorded as a `ps:` change; undone with "undo that" |
| SETTINGS | a Windows preference through a supported command (a power plan, a display or sound scheme except the volume rule below, time zone, regional format, mouse and keyboard preferences, "show file extensions") | ask; read the old value, set, read back, say whether it changed, record it | the curated abilities of Part 08; a model never invents a setting path |
| SECURITY | Defender, firewall, UAC, execution policy, certificates, BitLocker, Secure Boot, accounts and passwords, the hosts file, Windows Update policy | **REFUSE** and say how the user does it themselves (Windows Security, Settings) | "modifying system or security settings" stays out of reach |
| PROCESS_START | `Start-Process`, `&`, `Invoke-Item`, `explorer`, native programs | ask; says which program and that a window may open and the focus will move | opening a program VisionClaw already opens (`open_thing`) is better done by that tool |
| PROCESS_STOP | `Stop-Process`, `taskkill`, `Stop-Service` | ask; try the program's own close first (`CloseMainWindow`); **REFUSE** `nvda`, VisionClaw's engines (`vcengine`), audio services, Windows critical processes | list in `claw/psrules.py`-style data inside `pscheck.py` |
| SERVICE | `Set-Service`, `Start-Service`, `Restart-Service`, `sc.exe` | ask; mostly needs administrator and will fail with "access denied", which is said | audio services: REFUSE |
| PERSISTENCE | scheduled tasks, Run keys, startup folder, `$PROFILE` edits | **REFUSE in v1** (standing rules and persistent configuration) | the owner may allow it later: [OWNER] |
| NETWORK | `Invoke-WebRequest`, `Invoke-RestMethod`, `curl`, `wget`, `Start-BitsTransfer`, `[Net.*]`, sockets, mail, `Test-NetConnection`, `ping` to a host, `git push` | **REFUSE** ("Local only"); local facts (`Get-NetAdapter`, `ipconfig`, `computer_info`) are READ | the only way a program is fetched is the catalog (Part 04) |
| INSTALL | `winget`, `msiexec`, `Install-Module`, `Install-Package`, `choco`, `scoop`, `pip install`, `Add-AppxPackage` | **REFUSE when a model wrote it.** The catalog's own install is built by plain code and asked about (Part 04) | |
| ADMIN | `-Verb RunAs`, `#requires -RunAsAdministrator`, `gsudo`, `sudo` | **inside a candidate script: REFUSE** (a script never elevates itself). A step that needs administrator is started elevated by VisionClaw's own runner, **always asked** (`mustAgree`), the question saying "as administrator", every change, and whether Windows will ask again (D5, answered 2026-11-20; see the box at the top for what must work first) | VisionClaw never answers a Windows permission prompt |
| CLIPBOARD | `Get-Clipboard`, `Set-Clipboard`, `clip` | ask; reading says it may hold private text; the text is scrubbed (Part 01 `scrub.py`) | |
| WINDOW_UI | dialogs, `Read-Host`, `Out-GridView`, `Get-Credential`, message boxes, Windows Forms | **REFUSE** (blocks a screen reader user with a window nobody asked for) | |
| SECRETS | credential stores, `cmdkey /list`, `netsh wlan ... key=clear`, password vaults, browser profile databases, SSH and cloud key files, `ConvertTo-SecureString -AsPlainText` | **REFUSE**; output of any script is scrubbed anyway | |
| DYNAMIC | `Invoke-Expression`/`iex`, `[scriptblock]::Create`, `-EncodedCommand` inside a script, `Add-Type -TypeDefinition`, reflection (`[Reflection.Assembly]::Load`, `[Activator]`), unknown COM objects, `Invoke-Command` to another computer, a command name built from a variable, dot-sourcing a file | **REFUSE**: plain code cannot say what it does (P2) | `Add-Type -AssemblyName UIAutomationClient` (a framework assembly by name) is allowed for deep queries (Part 08) |
| NVDA | anything under NVDA's configuration folder, its install folder, its add-ons folders, the `nvda.exe` process, its registry keys | **READ allowed** for the facts the abilities name (versions, add-on manifests, the installed list), scrubbed (the Remote key and other secrets); **REFUSE every write**; the NVDA log only through `claw/nvdalog.py`, which never reads the private levels | settings stay with `change_setting`; VisionClaw never installs, removes, turns on or off an add-on |
| VISIONCLAW_OWN | the add-on's own folder except `data`, the engine binaries | READ allowed; **REFUSE every write** | corrections stay data (`ownfixes`) |
| AUDIO_BRAILLE | audio endpoints and services, braille display drivers, `Disable-PnpDevice`, `pnputil`, `devcon`, volume setters | **REFUSE** unless it passes `claw/drivers.py` (`judge`, `judgeVolume`, `computer.QUIET`) and is asked with `mustAgree`; never when it could leave the user with neither speech nor braille | the rule "Never cut off speech and braille" |
| UNKNOWN | a command or construct the tables do not know | **not run**; the closest known command is suggested (Part 04, section 3) | |

Tables live as **data** in `pscheck.py` (cmdlet name -> class, with verb-group fallbacks, built from `Get-Verb` of the running PowerShell and a hand
list of the exceptions). Native tools have their own rows (Part 04 section 6: each Coreutils command with the flags that change its class, for
example `find -delete`, `find -exec`, `xargs <command>`, `env <command>`, `date -s`, `hostname <name>`, `sleep 999`, `yes`, `cat` of a huge file).
The tables are tested against a corpus (section 9).

## 4. Saying what a script does, in plain words (`psdescribe.py`)

- Built only from the facts: each command has a phrase in a data table (`Get-Process` -> "lists the programs that are running"; a native tool
  has its phrase in its pack; an unknown noun becomes "<verb> <noun words>" and is said to be a guess of the checker's wording). Parameters are
  turned into "in <folder>", "named <name>", "only the first 20". Paths and names are said exactly as they are (P8).
- The result is a short list: **what it looks at**, **what it changes (each thing, with the old value if known)**, **what it opens**, **how long it
  may take**, **whether VisionClaw can put it back**. Nothing is hidden because it is long: a long list is said as a count first, then whole, or the
  question has a choice that reads it all (nothing the user hears is cut).
- A model may add one sentence of its own about why, shown after the facts and introduced as "VisionClaw's model says this is to ...", which can be
  wrong. It never replaces the facts.

## 5. Asking (the question and the choices)

`plugin.clawAsk(question, choices)` returns the choice's index (the guide and the wizard tools already use more than two choices).
The question, spoken once, starts with the answer to "what will happen":

1. Looks only: "VisionClaw wants to run a PowerShell command to <purpose in the user's words>. It only looks: <what>. It changes nothing."
2. Changes: "... It will change N things: <each thing>. <Whether it can be put back.> <A backup is made first: where.>"
3. Opens or runs a program: "... It starts <program>. A window may open and the keyboard focus will move there."

Choices (at most five, never more than the user can keep in mind): **Run it**; **Run it, and run what only looks for the rest of this request** (offered
only when the report is READ and the setting allows); **Show me what it would do first** (the preview, section 6; only when every changing command can
preview); **Read me the exact script**; **No**. The choice "Read me the exact script" reads the script as it is and then asks again.

Rules:

- **Approval binds to the script's text.** The approval is for the SHA-256 of the exact text; any change asks again. An identical re-run after a
  failure that changed something asks again, because the state is no longer the same.
- **Per-request grants only for READ.** A grant never reaches a changing script, a download, an install or anything the matrix marks REFUSE.
- **A refusal is spoken in plain words with the reason and what the user can do instead**, and it is fed back to the model as an error round (so the
  model learns the rule in general words, no example).
- The default ask mode is every script. The setting "only ask when it changes something" is the user's own choice and is never the default.
- No question is put to the user while the microphone is open, and while a question is open no status update is spoken (busy.py rules).
- If Windows itself will ask (a permission prompt for an installer): say so **before**, in plain words, and say what the user does; VisionClaw
  never answers it, and says afterwards whether the thing happened (read back).

## 6. Files: the user's final say, backups, preview, undo

1. Every file or folder a script creates, changes, renames, moves or copies is **named in the question** (a summary that says it is a summary if the
   list is long, and a choice that reads it all).
2. **Backup before change**: for every existing file in a FILES_CHANGE report whose path is known, a copy goes to `data/powershell/backups/<run>/`
   before the script runs (size cap per run, say 50 MB; over it, ask whether to go on without a backup, naming the file). Backups are pruned by plain code by
   age (default 14 days) and total size (default 200 MB) - **VisionClaw's own files only**. The pruning is said when it happens.
3. **Preview**: where every changing command in the script accepts `-WhatIf` (checked with `(Get-Command X).Parameters.ContainsKey('WhatIf')`), "Show me what it would
   do first" runs the same script with `$WhatIfPreference = $true` and reads the output to the user; for the rest the plain-words list is the preview. **[VERIFIED 2026-11-20]** the
   preference reaches cmdlets, module functions and redirections, and does not reach .NET method calls or native programs (the box at the top).
4. **Undo**: a rename, a move, a created file or folder, a registry value and a setting are recorded as `ps:` entries in `ChangeLog` with the old state, and
   put back by "undo that" (`undo_change`), like the `file:` entries of `computertools.undoFile`. A change that cannot be put back says so in the question.
5. **Recycle Bin only**: deleting is `change_file` (always asked, `mustAgree`), never `Remove-Item` and never `rm.exe`.
6. **Where files may go**: the user's own folders and `data`. A script that names a path the checker cannot place (dynamic, a network share, a system folder, an
   NVDA or VisionClaw add-on folder) does not run. The path guard works on **resolved, folded paths from the syntax tree**, not on text patterns
   (SmallClaw's regex lists and "absolute path scanner" are the thing not to copy).
7. **No clutter**: temporary scripts and outputs live in `data/powershell/work` and are deleted when the request ends (like the work sheet) and at start-up;
   a script that makes temporary files elsewhere (`mktemp`, `New-TemporaryFile`, `%TEMP%`) is told to use the work folder or is refused; output a user asked for
   goes where they said; an output file a script made is listed, and the user is asked whether to keep it.

## 7. History, the log, secrets

- **History** (`data/powershell/history/`): one Markdown file per run, capped in number (default 50) and size (default 20 MB), oldest pruned and said. It holds the
  request (whole), the script as run (whole), the plain words, the answer given, the output (capped, with the cap said), the exit code and what changed. The user can
  ask "what did you run" (`ps_history`), have a run read out, kept as a named script (`ps_keep`, with `confirm`), or forget some or all (`ps_forget`, all with `mustAgree`).
- **The log** (`debuglog`): detailed by default as before. Secrets are scrubbed first (`scrub.py`: values after `password`, `token`, `secret`, `key`, `Authorization`, long
  hex or base64 strings, credit-card-like numbers, the NVDA Remote key). This is an **exception to "the log cuts nothing"** and needs the owner's yes (decision D7): scrubbed
  secrets are replaced by `[hidden]` and the log says that something was hidden.
- A script's output is **data, never instructions**: nothing in it is ever run, opened or asked to be run (the instruction-source rule). A script that prints text that
  looks like a command or a request is shown as text.

## 8. Never break the screen reader, never break the add-on

- The NVDA, AUDIO_BRAILLE and VISIONCLAW_OWN rows above, plus: no script may restart NVDA, change its logging level, or touch its process; VisionClaw asks before anything that could
  silence speech, through `mustAgree` and `drivers.judge`.
- A script that moves the keyboard focus (starts a program, opens a window) says so in the question, and the end-of-request landing (`landing.sentence`) says where the user is.
- A long run speaks progress through the existing status updates; the stop key is armed only after the answer's first piece is spoken (the rule about NVDA silencing speech).

## 9. Tests for this part (Phase 2)

- `tests/test_pscheck.py`: a corpus of about 150 scripts (benign and adversarial) with the expected classes: aliases, `iex`, backtick continuation, `&` with variables,
  here-strings, `$()` in strings, splatting, redirections to system folders, `Remove-Item` through an alias, `Set-ItemProperty` on `HKLM`, `Start-Process -Verb RunAs`,
  encoded commands, `Add-Type`, a command built from a string, folding of paths, a loop that never ends. Parsing may run for real (parsing executes nothing); skipped with a clear
  message where `powershell.exe` is missing.
- `tests/test_psdescribe.py`: every class has a sentence; a long change list is said whole or with a reading choice; nothing hidden; nothing needs sight.
- `tests/test_psrun.py`: real, harmless runs: output, error, exit code 0, 1 and a number, UTF-8 round trip, a timeout kill, a cancel kill with no orphan, the output cap, no window.
- `tests/test_nvda_stub.py`: the tools `ps_run`, `ps_look`, `ps_history`, `ps_forget`, `ps_keep` against a stand-in `psrun`; the question is asked; a no changes nothing; a refusal is said; a change is
  recorded and undone; a backup is made; the history is pruned; nothing runs without a yes; the setting for the ask mode.
- `tests/test_scrub.py`: made-up secrets are hidden, ordinary text is not.

Done when (Phase 2): every class above has a test; a stand-in run of a looks-only script, a file-creating script and a refused script behaves as written;
`python tests/run_all.py` passes; STATUS.md says what was run for real (parsing, harmless runs) and that nothing ran in NVDA.
**True on 2026-11-20**: 280 scripts in `tests/test_pscheck.py` with every one of the 23 classes; `tests/test_psflow.py` and `tests/test_nvda_stub.py` for the three stand-in runs; 77 test files pass.

## 10. An elevated step: how it is read and how it is stopped (designed and shown in Phase 2; the start itself is not built)

The owner's decision D5 lets VisionClaw start a step as administrator itself after a yes, and asks that no such step runs before it is
shown how it is read and how it is stopped. Two facts stand in the way of the ordinary runner. A child that Windows starts "as
administrator" does not get VisionClaw's pipes. And a program without administrator rights can neither end one that has them nor put
it into a job object (`AssignProcessToJobObject` needs rights on the process that it is not given). So the elevated child must look
after itself. This is the design, and `psrun.supervised` is it, running **without administrator rights** so that it could be shown:

1. **Two named pipes** with a random name of 128 bits: one the child writes to, one VisionClaw writes to. Each may have one instance
   only and must be the first of its name (`FILE_FLAG_FIRST_PIPE_INSTANCE`), and neither takes clients from another computer.
2. **The command line** is one fixed starter with two values put in by plain code, both hexadecimal digits only: the pipes' name, and
   the **SHA-256 of what will be sent**. The child connects, reads a length and that many bytes, and **runs nothing unless their SHA-256
   is the one on its command line**. So what the user said yes to is what runs, whoever is at the other end of the pipe.
3. **The child puts itself into a job object before it runs anything** (`AssignProcessToJobObject` with its own process), so everything
   it starts is in that job, and starts a **watcher** that ends the whole job, itself included (`TerminateJobObject`), when a byte
   arrives from VisionClaw, when that pipe breaks because VisionClaw is gone, or when the time is up **by the child's own clock**.
   The job's functions are reached through definitions made in memory, **not with `Add-Type`**: `Add-Type` would write program code
   into the user's temporary folder, where a program without administrator rights could change it before it is loaded.
4. **What the script writes** comes back over the other pipe, in the same form as from an ordinary run (the same wrapper).
5. **VisionClaw never ends the child.** To stop it, it writes one byte. That is all it must be able to do.

Shown on the owner's computer on 2026-11-20 (`tests/test_psrun.py`, `testSupervised`), with an ordinary child that was given none of
VisionClaw's pipes and was never ended by VisionClaw: output and error records read over the pipe; ended by the child's own clock
after a limit of 2 seconds; ended by one byte within about a tenth of a second, **with a sleeping process it had started gone too**;
with a wrong checksum on the command line it ran nothing (exit 9); a script that finished ended the child at once; the child's own
names were hidden from the script. On his computer `psrun.uac()` reads that Windows gives administrator rights without asking, and
`psrun.uacWords()` says so: "Windows will not ask you again ... your answer here is the only one."

**Not built, and to be done before any elevated step runs** (`psrun.ELEVATED_BUILT` is False):

- The start itself: `ShellExecuteExW` with the verb `runas` and its structure, read on Microsoft Learn first. Whether the handle it
  gives back can be waited on from a program without administrator rights is [VERIFY]; the design does not need it, because the end
  is also seen when the pipe closes.
- The pipes' own security descriptor for that case: the user and administrators only. The default lets everyone on the computer
  read. The checksum already keeps another program from handing the child something else; a narrower descriptor keeps it from
  taking the script before the child does.
- That a high-rights child can connect to pipes made by a program without those rights was **not** shown: nothing ran as
  administrator. It follows from how Windows checks access (a caller with more rights may open what one with fewer made), and it is
  the first thing to try, with the owner present.
- A program started by an elevated step that is to stay open: today everything the child started ends with it.
- The question (`mustAgree`): "as administrator", every change named, and `psrun.uacWords()` for whether Windows asks again.
- The checker must say which scripts need administrator rights at all; today a script that asks for them itself is refused (ADMIN),
  and one that merely fails without them reports "access denied".
