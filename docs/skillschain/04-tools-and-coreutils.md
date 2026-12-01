# Part 04 - Tools: finding them, suggesting the closest, downloading only after a question, tracking, removing, Microsoft Coreutils

Part of `C:\Users\joshk\VisionMate\docs\skillschain.md`. Read Parts 01 to 03 first. Phase 5 builds this part.

The owner (2026-11-20): "visionclaw should be able to use grep and other tools." "If tools can't be found, user must always be asked 'can visionclaw use commands to download
needed tools such as grep and many others?' must keep track of what tools are downloaded and have ability to delete tools. Must never intentionally clutter user's pc storage."
"if grep can't be found, or if a certain powershell tool can't be found, visionclaw must suggest the closest similar powershell tool." "add `winget install Microsoft.Coreutils`
and all its tools, will be very useful to visionclaw and its combined skills, visionclaw must take advantage of all that."

> **Changed in Phase 0 (2026-11-20). This box wins over the text below it where they differ.** The owner's answers are in the master file, section 6; what was found on his computer is in its section 8 and in `docs\STATUS.md`.
> - **D1**: the catalog holds only `Microsoft.Coreutils`. **D3**: no PowerShell 7. **D9**: pocket tools on, tried first.
> - **D2, how Coreutils is installed**: `winget install --id Microsoft.Coreutils --exact --source winget` with the installer's own switch that leaves the system PATH and `find` and `sort` as Windows has them: winget's `--custom` carrying Inno Setup's `/MERGETASKS="!addtopath,!corefind,!coresort"` (read in Inno Setup's own help on 2026-11-20: a task name with `!` before it is deselected). VisionClaw calls every tool by its full path under `C:\Program Files\coreutils\bin`. The question offers "also put the commands on PATH, so that you can type them yourself" as the user's own choice; then `addtopath` stays selected and `find` and `sort` still stay Windows' own. **[VERIFY at the first real install, with the owner present]** that winget passes the switch.
> - **What the installer changes** (read from `coreutils.iss` at the tag v2026.9.3, the same on main): `C:\Program Files\coreutils` with `coreutils.exe`, a hard link for every command in `bin` (`.exe`) and `cmd` (`.cmd`), two small PowerShell scripts and a note; the registry key `HKLM\SOFTWARE\Microsoft\coreutils`; an entry in Windows' list of installed programs; no Start menu entries. With its default tasks it also puts `bin` in front of Windows' own folder on the system PATH and sets `DefaultFind` and `DefaultSort` to 1 (the installer's own words: "may break Batch scripts"); D2 turns those off. A PowerShell profile is changed only where PowerShell 7.4 or later is installed. It needs administrator rights and has no per-user mode. The uninstaller removes the profile lines, the PATH entry, the key and the folder. The download is 5.15 MB (5,152,000 bytes, SHA-256 as in Part 01); the room it takes on the disk is one program and is measured after the install. Its hard links make the folder look like about 700 MB.
> - **The switches** `--silent`, `--accept-package-agreements`, `--accept-source-agreements`, `--disable-interactivity`, `--custom` and `--override` exist in winget 1.30.310 (read from `winget install --help`). What winget does when a Windows permission prompt is refused, and the key that answers the prompt, could not be checked: the owner's computer shows no prompt.
> - **Administrator and Windows' own prompt**: the question must say whether Windows will ask again, read from User Account Control's setting on that computer, never assumed. On the owner's computer Windows gives administrator rights without asking, so VisionClaw's question is the only one. By D5 VisionClaw may also start an install elevated itself after the user's yes.
> - **PATH for finding tools**: add the registry's folders to the PATH the child got; take nothing away (Part 02's box).
> - **Text to and from a native tool** is whole only with both `[Console]::OutputEncoding` and `$OutputEncoding` set to UTF-8 without a BOM (measured). Binary data through a PowerShell pipe was not tried: keep it to the native runner.

> **Built in Phase 5 (2026-11-20). Where this box and the text below differ, this box says what the code is.** What was tested, what ran for real and what was measured is in `docs\STATUS.md`, "PowerShell, tools, scopes and skill chains: Phase 5". Not committed. Nothing ran inside NVDA. **The real install was done once on 2026-11-20, with the owner's yes, from a terminal, and the removal once the same day, also with his yes.**
> - **The files**: `claw/psalike.py` (the closest similar: 45 families, the nearest commands of the running PowerShell, which tool the user's words name), `claw/toolpacks.py` (the catalog, the 78 commands of Coreutils with what each does and what it does to the computer, the resolver, the question, the manifest `data/tools/tools.json`, installing and removing through winget and reading back, the budget, what the words ask of tools), `tooltools.py` (the tools `tools_info`, `get_tool`, `remove_tool`; the asking and the job on the board), `claw/knowledge/visionclaw-tools.md`, the abilities `closest-tool`, `tool-about` and `tool-on-file`, a `native:` line on seven older abilities, `Flow.attemptTool` in `claw/psflow.py`, and `tools/tools_try.py` (the same from a terminal; `--question grep` says the question word for word and runs nothing). Tests: `tests/test_toolpacks.py`, `tests/test_psalike.py`, additions to `test_nvda_stub.py`, `test_computer.py`, `test_help.py`; the set `tests/eval/requests-ps4.json`, written first.
> - **The ladder, as built** (section 1): VisionClaw's own pocket tool first (D9), with no question, **unless the user's own words name a tool as the means** ("use grep to", "with the tac tool", "run wc on"; `psalike.toolNamed`). A named tool that is here is run for the ability. One that is not here: the answer says so and what is closest; where the catalog has it, the question of section 5 is asked. "No, use the closest that is already here" is kept in `tools.json` (`declined`), so the question is not put again for every request that names a tool of that pack; each answer still says which tool did the job and how to get the other. Asking for the download in words asks again.
> - **Finding** (section 2, `Tools.resolve`): a pack's own folder first, then the folders Windows looks in for programs: those the program was started with, then the computer's and the user's from the registry. Only `.exe` and `.com`, only a plain name. A tool that came from neither VisionClaw, Windows nor a pack (found on the PATH) is used only after a question **every time**, whatever the settings say, that names where it is and says that it did not come from VisionClaw.
> - **The closest similar** (section 3): the families table; for a name in no family, the commands written nearly like it (0.75), with the same noun and another verb, or with the same verb and a noun that shares its rarest words, and what a short name stands for. Whether each suggestion is really here is asked of the kept facts (`claw/psfacts.py`). **Not built**: the help synopsis as a source (the help files of PowerShell's commands are not on the owner's computer).
> - **The catalog** (section 5): one entry, checked by `toolpacks.checkEntry` and pinned in `tests/test_toolpacks.py`. **The install** is `winget install --id Microsoft.Coreutils --exact --source winget --version 2026.9.3 --silent --accept-package-agreements --accept-source-agreements --disable-interactivity --custom /MERGETASKS=!addtopath,!corefind,!coresort`, as a list of arguments with no shell, so the switch needs no quotes; with the PATH chosen the last argument is `/MERGETASKS=addtopath,!corefind,!coresort`. **Every task is named, on or off**: Inno Setup's page on tasks does not say in words whether a task without a flag starts checked, so nothing is left to the default. **The version is pinned**: a newer installer is a new reading of its script first. The question offers four answers: yes; yes, and also on the PATH; no, use the closest; no.
> - **VisionClaw does not start winget as administrator.** winget is started with the user's own rights and asks Windows for the installer's rights itself; `psrun.ELEVATED_BUILT` stays False. The question says whether Windows will ask again (`psrun.uacWords`). A stop ends winget; an installer that already runs as administrator cannot be ended by VisionClaw, which is said, and VisionClaw looks again.
> - **Read back, not `winget list`**: after an install plain Python looks at the folder, counts the commands in `bin`, compares the computer's PATH before and after, reads `DefaultFind` and `DefaultSort`, runs `grep --version` once, reads `--help` of each tool an ability uses, and measures the one program. Where the installer did something else than was asked, that is said with how to undo it. The plan had `winget list`; this asks nothing of the internet.
> - **`native:` for abilities** (sections 6 and 7): one line, the tool and its arguments, run by `psrun.native` through `Flow.attemptTool` (said, asked about, a job that can be stopped, written to the history). Only tools and options in `toolpacks.NATIVE`; a text of the user's stands only right after an option and an equals sign, so it can never be read as an option; each option is used only after the installed tool's own `--help` was seen to name it (`Tools.verify`, `mayUse`). 35 tools: grep, wc, head, tail and sort with a few reading options, and 30 that are run on one file with nothing else. What a tool wrote is said as it wrote it, with full paths said as file names.
> - **The loop**: a tool's bare name that PowerShell does not find is sorted as `tool-missing` (`pserrors.ofRecords`); the writer is told what does the same job here, by name (`psalike.hint`); where the tries end on a tool the catalog has, one sentence says how to ask for it. **No question in the middle of a model's tries**: a tool a model named is no reason to ask the user for a download.
> - **Narrower than this part, on purpose**: **a script, the user's or a model's, cannot call a tool of Coreutils**: the checker's tables were not loosened, so such a script is not run, and section 2's "bare Unix name is flagged as wrong-shell-syntax" is not in the checker (the name is met when the script would run, or refused before as something in no table). Section 6's classes are data in `toolpacks.COMMANDS` and decide what may stand in `NATIVE`; `cp`, `mv`, `tee`, `mkdir` and the like are not run at all, `rm`, `xargs`, `env` and `find` never.
> - **Not built**: the tools window (`tooluui.py`; this part has it as "later"); a tool handed over as a local file or folder (ladder step 5); ear-friendly rewording of each tool's output and `--help` as a passage source (section 6, points 3 and 4); the pocket tools `columns` and `sort_unique`; `needs tools:` for skills and `Skills.requirements` (Phase 6). The setting `toolsBudget` (250, 500 or 1000 MB; 500) has no control in the settings panel. The 200 MB that must be free on the drive is a first number.
> - **Answered by the real install of 2026-11-20** (winget 1.30.310, Coreutils 2026.9.3, six seconds): winget hands the switch on, and the computer's and the user's PATH and `DefaultFind` and `DefaultSort` were as asked; the one program is 8.9 MB; every option in `NATIVE` is the installed tools' own, also those of grep; grep says it is version 0.2.0. **The installed pack is not Microsoft's published list**: it has `paste` and no `la`, and `coreutils-manager` beside the 78 tools; `toolpacks.COMMANDS` was corrected from the folder. **The real removal** the same day (three seconds): the registry key, the entry in Windows' list of installed programs and the folder were gone, and the PATH was as before the install. The folder went a few seconds after winget had returned, and VisionClaw, looking at once, said it was left behind; it now looks again for up to eight seconds before it says so (`toolpacks.SETTLE_SECONDS`). **Still [VERIFY]**: what winget says when Windows' permission question is answered with no; whether a stop reaches an installer that already runs; the answer that also puts the commands on the PATH; a computer with PowerShell 7.

## 1. The ladder: what happens when an ability needs a tool

For an ability's implementations (Part 03), plain code walks this ladder for each, in the order the ability lists them, and uses the first that exists:

1. **Pocket** (VisionClaw's own Python, `claw/pocket.py`): nothing to find or download.
2. **Built in to Windows or PowerShell** (cmdlets, `findstr`, `tar`, `curl.exe` only as a program the user runs, `where.exe`, `fc.exe`, `certutil`): found by `psfacts` or `where.exe`.
3. **Already on this computer**: found on PATH, in `data/tools`, in a folder a tool pack records (`tools.json`), or in known places (`Program Files`, a Git folder). Always used **by full path**.
4. **In the catalog** (`toolpacks.CATALOG`): can be downloaded or installed **after a question** (section 5).
5. **Nowhere**: the closest similar is suggested (section 3), the user may give the tool as a file or folder (a local file, no download), and the answer says plainly what could not be done.

When step 1 to 3 fail for a tool the **user or a skill named** (for example `grep`), VisionClaw first says what is closest and already here (section 3), and always asks the
question in section 5 if the catalog has it. It never silently substitutes a worse tool and never silently downloads.

## 2. Finding what is here (`toolpacks.resolve`)

- `resolve(name)` returns where it is (full path, version if cheap to read), how it got here (windows, path, pack, user), or `None`. It reads PATH **as rebuilt from the machine and user registry values**
  (a process that was already running, like NVDA, does not see a folder added later) and the folders recorded in `tools.json`.
- A bare name is never trusted to the shell: **PowerShell aliases hide tools** (`ls`, `cat`, `cp`, `mv`, `rm`, `echo`, `sort`, `tee`, `pwd`, `sleep`, `mkdir`, `rmdir`; Microsoft's Coreutils page says
  so), and in Windows PowerShell 5.1 a bare `find` or `sort` is the old DOS program unless the Coreutils folder comes first. So plain code renders **full paths** (`& 'C:\...\grep.exe' ...`) and the checker
  flags a bare Unix name as `wrong-shell-syntax` with the hint "use the tool's full name or the PowerShell command" (general words, no example).
- Facts are cached for the session and refreshed after an install or a removal.

## 3. The closest similar tool or command (`psalike.py`)

When something is missing, the answer is a **ranked suggestion**, never a bare failure. Three sources, merged by plain code:

1. **A table of families** (data, Appendix at the end of this part): what each Unix or common tool is for, and what does the same job here, in the order of fidelity: `grep` -> `Select-String` (built in),
   `findstr` (built in), `rg` (download), `pocket search_text`; `find` -> `Get-ChildItem`, `where.exe`; `sed` -> `-replace` on `Get-Content`; `awk` -> `ForEach-Object` with `-split`; `head`/`tail` ->
   `Select-Object -First/-Last`, `Get-Content -TotalCount/-Tail`; `wc` -> `Measure-Object`; `sort`/`uniq` -> `Sort-Object -Unique`, `Group-Object`; `cat` -> `Get-Content`; `diff` -> `Compare-Object`, `fc.exe`;
   `xargs` -> `ForEach-Object`; `tee` -> `Tee-Object`; `touch` -> `New-Item`, setting `LastWriteTime`; `du` -> `Get-ChildItem | Measure-Object -Sum Length`; `df` -> `Get-PSDrive`, `Get-Volume`;
   `ps` -> `Get-Process`; `which` -> `Get-Command`, `where.exe`; `env`/`printenv` -> `Get-ChildItem Env:`; `sha256sum` -> `Get-FileHash`; `base64` -> `[Convert]`, `certutil`; `jq` -> `ConvertFrom-Json`;
   `tar` -> `tar.exe` (built in), `Compress-Archive`; `man` -> `Get-Help`.
2. **The running machine** (`psfacts`): BM25 over the words of command names (split into verb and noun) and their local help synopsis, plus: the same noun with another verb, the same verb with another noun, the
   target of an alias, a near spelling (`difflib` ratio at least 0.75). This is how an unknown cmdlet a model invented ("Get-Volume" where the Storage module is missing) gets its nearest real neighbour.
3. **The installed packs and the catalog**: what is here already from Coreutils; what the catalog could bring.

The suggestion is ordered: **already here and the same job** first, **already here, partly the same** next, **downloadable** last; at most three are said; each says in one sentence what it does and how it differs
("Select-String is built into PowerShell. It searches text in files and prints the matching lines; it has no option for ..."). The user chooses (rule 5: always a choice). When a model's script used a missing command,
the same suggestion goes back to the model as the next round's hint (the error category `not-recognized`).

## 4. Pocket tools (`claw/pocket.py`): the common ones without any download

Small, read-only, in-process Python, cancel-aware, size-capped, inside the allowed folders (Part 02 section 6), producing lines made for the ear. First set (each is an ability with the pocket
implementation first): `search_text` (grep: pattern or words, folder or file, glob, context lines, case, count), `list_files` (find/ls: name pattern, age, size, depth, newest first),
`head_tail`, `count` (wc), `compare` (diff of two files, in words), `hash_file` (sha256 and the like through `hashlib`), `json_query` (jq-like paths), `sort_unique` (sort | uniq with counts), `columns`
(cut), `read_range` (lines n to m of a file), `file_facts` (size, dates, type; stat), `disk_use` (du). **No pocket tool writes anything.** Writing, moving, copying, renaming stay with `change_file`
and with the files rules of Part 02. This tier is what makes grep available **without** a download, which is the honest answer to "grep not found": VisionClaw has its own, and says which one it used if asked.

## 5. Tool packs and the catalog (`toolpacks.py`)

`CATALOG` is data in code (not a downloaded list, not editable by a model): each entry has `id`, `name`, `what it is for` (plain words), `tools` (the commands it provides, read from the installed pack where possible),
`route` (`winget` or `download`), `source` (the exact winget id, or the exact HTTPS URL on an allowed host), `version`, `size`, `sha256` (for a download), `licence`, `needs administrator` (true/false),
`changes` (what it changes on the computer, in plain words, written after reading the installer), `remove` (how it is removed), `replaces` (the ability implementations it adds), `note`.
**Never add an entry without the owner's yes** (decision D1) and `tests/test_toolpacks.py` fails when the catalog or its hosts change. Entries are verified the way models are: ids and versions
read from `winget show` and the publisher's page on the day, a changed value is a new reading, not a guess.

First entry (the owner named it): **`microsoft-coreutils`**, route `winget`, id `Microsoft.Coreutils`, version 2026.9.3 as read on 2026-11-20, MIT licence, **needs administrator: true (manifest: scope machine,
elevation required)**, the exact changes **[VERIFIED 2026-11-20 from the installer script, see the box at the top]**, the size on the disk measured after the install, remove by `winget uninstall --id Microsoft.Coreutils --exact`.
Candidates that exist in winget on 2026-11-20 and wait for the owner's yes: ripgrep, jq, 7-Zip, PowerShell 7, Git, fd, Edit (Part 01 section 3).

### The question (always, whatever the settings say; `mustAgree`)

Plain code writes it from the catalog entry; the owner's own words are the shape. It names: the tool, why it is needed (the user's request, whole), what is closest and already here (section 3),
the size and where it comes from (the publisher and the host), the licence, **what it changes** (for Coreutils: it installs for all users, needs administrator permission and Windows will show its
own permission prompt which only the user answers, adds a folder to PATH and, per its README, integrates with interactive PowerShell sessions; the exact list after reading the installer), how much disk it takes,
how to remove it, and that nothing else is touched. Choices: **Yes, download and install it**; **No, use the closest tool that is already here** (if any); **No, do nothing**. If winget is not installed, say
so and offer nothing that was not agreed (the direct download from the publisher's GitHub release is a separate [OWNER] decision, D2).

Spoken shape (for the implementer, not a prompt): "grep is not on this computer. The closest tool already here is Select-String, built into PowerShell: it searches text in files. VisionClaw can also use
commands to download grep and about 75 other everyday command line tools as Microsoft Coreutils for Windows, free and from Microsoft. Windows will ask for permission, because it installs for all users. It uses about N megabytes and you can remove it any time. Download it?"

### Running the install (plain code only)

- The command line is built from the catalog entry by plain code and run by `psrun`'s native runner with an argument list: `winget install --id Microsoft.Coreutils --exact --source winget` plus
  the silent and agreement switches **only as far as the question said** (the licence is named in the question; the agreements are accepted by the user's yes, not by VisionClaw). **[VERIFIED 2026-11-20, `winget install --help`, v1.30.310]** the switches
  (`--silent`, `--accept-package-agreements`, `--accept-source-agreements`, `--disable-interactivity`, and `--custom` for the installer's own switch of D2) exist. **[VERIFY at the real install]** that a refused permission prompt ends cleanly with a message.
- VisionClaw **never answers a permission prompt and never retries after a refusal**; it starts winget elevated only where the user said yes to exactly that (D5). Before: say what will happen and what the user does at the prompt (the Yes button; the key
  to answer it is **[VERIFY]**; whether NVDA reads the prompt depends on its secure-screen setting, which the owner should confirm). After: read back with `winget list --id Microsoft.Coreutils` and by resolving the tools,
  and say whether it worked. A failure says what winget said and that nothing was recorded.
- Disk space is checked first (`portable.check` style), and an interrupted or failed install leaves no download behind (winget's own cache is winget's; VisionClaw never copies installers around).
- The first run of the new tools is a **read-only** test (`grep.exe --version`), recorded in `tools.json`.

### Tracking (`data/tools/tools.json`) and the tools window

Each entry: id, name, version, route, source, when, **the request that caused it (whole)**, size on disk as measured, the commands found, last used (updated on every use, by plain code), how to remove, state
(`installed`, `removed`, `failed`). Words: "what tools did you download" (`tools_info`, read-only, says whole list with sizes and last use), "remove grep" (`remove_tool`: asks with `mustAgree`, runs the catalog's removal,
reads back, updates the file), "remove everything you downloaded", "how much room do the tools take". A window (`tooluui.py`, later) lists the same with a Remove button, keyboard only. Tools nobody used for
`UNUSED_DAYS` (suggested 60) are **offered** for removal once, said once (`offers.py` style: begins "This is said once"); never removed by themselves.

### Never clutter (rules, each with a test)

1. Everything VisionClaw fetches goes to `data/tools` or is installed by the publisher's own installer, **and is in `tools.json`**.
2. No second copy of a tool that is already here; no installer, archive or log left behind after use.
3. Disk space and size are said **before**; a budget setting for the tools folder (default 500 MB) is checked before a download.
4. Temporary files in `data/powershell/work`, deleted when the request ends; leftovers deleted at start (`worksheet.clean` style).
5. History, backups and outputs are capped and pruned (Part 02) and the pruning is said.
6. Nothing is added to PATH, the registry, startup or the user's PowerShell profile by VisionClaw's own code. (What a publisher's installer does is said in the question and tracked.)
7. A removal leaves nothing of VisionClaw's behind (checked by reading `tools.json` and the folder), and says what the publisher's uninstaller leaves, if it says.
8. A portable copy carries `data/tools` like all of `data` (the owner's rule: no exceptions, any size); a machine-wide install is not part of it, and the settings it carries say so.

## 6. Microsoft Coreutils for Windows: all its tools, used

Source: Microsoft Learn "Coreutils for Windows" and "Commands" and the project's README, read 2026-11-20 (Part 01 section 3). The list is **re-read from the installed package** on the user's computer
(`--help`, the files in its folder), never taken from this table. 78 commands were listed on Learn:

| Purpose | Commands |
|---|---|
| Search and find text | `grep`, `find`, `xargs`, `comm`, `join`, `cut`, `tr`, `uniq`, `sort`, `nl`, `tac`, `fold`, `fmt`, `pr`, `ptx`, `shuf`, `tsort` |
| Read part of a file | `cat`, `head`, `tail`, `wc`, `od`, `numfmt`, `unexpand` (`expand` is not shipped) |
| Facts about files | `ls`, `la`, `stat`, `du`, `df`, `realpath`, `readlink`, `basename`, `dirname`, `pathchk`, `pwd` |
| Checksums and encodings | `md5sum`, `sha1sum`, `sha224sum`, `sha256sum`, `sha384sum`, `sha512sum`, `b2sum`, `cksum`, `sum`, `base64`, `base32`, `basenc` |
| System facts | `arch`, `env`, `printenv`, `hostname`, `nproc`, `uptime`, `date` |
| Calculation and scripting helpers | `expr`, `factor`, `seq`, `printf`, `echo`, `test`, `true`, `false`, `sleep`, `yes` |
| Change files (always the user's final say) | `cp`, `mv`, `ln`, `link`, `mkdir`, `rmdir`, `rm`, `unlink`, `touch`, `truncate`, `split`, `csplit`, `tee`, `mktemp` |

### How each is classified (Part 02 classes) and what VisionClaw does with it

- **READ** (use freely, after the usual question for a script, or by the per-request grant): `grep`, `find` (without `-delete` and `-exec`), `head`, `tail`, `cat`, `wc`, `sort`, `uniq`, `cut`, `tr`, `nl`, `tac`, `fold`, `fmt`, `pr`, `comm`, `join`, `od`,
  `numfmt`, `ls`, `la`, `stat`, `du`, `df`, `realpath`, `readlink`, `basename`, `dirname`, `pathchk`, `pwd`, the checksum family, `base64`/`base32`/`basenc`, `arch`, `printenv`, `nproc`, `uptime`, `hostname` (without an argument), `date` (without `-s`),
  `expr`, `factor`, `seq`, `printf`, `echo`, `test`, `true`, `false`, `shuf`, `tsort`, `ptx`. Used in abilities such as: search text, list newest files, count, compare, verify a download's checksum (`sha256sum` against the catalog's SHA-256), file facts, disk use.
- **FILES_NEW / FILES_CHANGE** (named, backed up, asked; Part 02 section 6): `cp`, `mv`, `ln`, `link`, `mkdir`, `touch`, `truncate`, `split`, `csplit`, `tee`, `mktemp` (only into `data/powershell/work`). Note `cp` and `mv` overwrite by default: plain code adds the no-clobber option or checks first.
- **FILES_DELETE: REFUSE as written**: `rm`, `rmdir`, `unlink` (and `find -delete`). The job goes to `change_file` and the Recycle Bin.
- **EXECUTES another command**: `xargs <command>`, `env <command>`, `find -exec`: classified **by the inner command**; an inner command the checker cannot place is UNKNOWN (not run).
- **SYSTEM CHANGE: REFUSE**: `date -s` (sets the clock), `hostname <name>` (sets the name).
- **Bounded**: `yes` (endless), `sleep` with a large number, `cat` or `grep` over a huge tree, `find /` style scans: the timeout and output caps apply and are said.
- `coreutils-manager` (enable or disable single utilities): **read-only use only** (listing); VisionClaw never enables or disables a utility.
- **Quoting and encodings**: arguments go as a list (native runner) or as literals (PowerShell); in Windows PowerShell 5.1 text between native programs goes through the console encodings, so set UTF-8 in the wrapper
  and keep binary data out of pipes **[VERIFY]**; the README says shell aliases and byte pipes interact badly (`xargs`, `find`): VisionClaw avoids aliases by always using full paths.
- **The native runner is preferred for tools** (an argument list, byte-safe pipes between processes made by VisionClaw's Python), PowerShell only where PowerShell's own objects are wanted.
- **PowerShell 7.4+ is not needed** for VisionClaw's use (it calls full paths and does not rely on the interactive integration); it stays an optional pack (decision D3).

### What VisionClaw does to take advantage of all of it

1. Each Coreutils command is an **ability implementation** (`native:`) for the abilities that list it first when the pack is present, so the same ability becomes faster or richer without any model change.
2. Each has a one-line **plain-words description** and **good-for** lines in the pack's data, used by the describer, by `look_up` ("what does tac do"), by the closest-similar ranking, and by the
   skill `tools-coreutils` (blind-first: output shaped for the ear, `--help` read in short pieces).
3. Commands with several outputs are given an ear-friendly **post-processing** by plain code (for example `ls -l` columns said as "name, size, date").
4. `--help` of any command is a **passage source** after install: "From the tool grep on this computer".
5. The catalog's own downloads can be **verified with `sha256sum`** once the pack is installed (otherwise `Get-FileHash`): a small, real use of the pack by VisionClaw itself.
6. Skills and chains declare `needs tools: grep, find` (Part 05 and 06): a chain that needs a tool that is missing starts the ladder (section 1) **before** the chain runs, once, not link by link.

## 7. Skills and abilities that need tools (`needs tools:` and SmallClaw's manifest idea)

> **Built in Phase 6 (2026-11-20), for skills. Where this box and the text below differ, this box says what the code is.**
> - **The header lines** are read by `claw/skills.py`: `needs tools: grep, jq` (plain names of command-line tools; anything else is refused in a plain sentence), `risk: read | change` (a skill that says `read` is refused where one of the jobs it names can change something, asked of the real tools through `Skills.looks`; no other words are known), `confirm: always | changes`. **`confirm: always` only adds questions**: while such a skill is used with a request, every question a tool would ask "unless the user turned confirmations off" is asked whatever the settings say (`task.confirmAlways`, read by `nvdatools.confirm`). Nothing takes a question away, and what is always asked (`mustAgree`) is unchanged.
> - **`Skills.requirements(skill)`** gives `ready`, `needs setup` (every missing tool is in a pack VisionClaw may download) or `blocked` (a missing tool is in no pack), with the names that are missing; it only looks, through `plugin.tools.resolve`. The skills window says "needs setup: grep" beside the skill, has a view "Skills that need a tool", and the box about a skill says what is missing; `list_skills` answers "which skills need a tool" (not `look_up`).
> - **Not offered as ready, and the ladder once**: a skill that still needs a tool takes none of the two places among the skills used with a request. Where the user's words start it, `plugin._skillSetup` runs once for the request: what is closest and already here is said (`Tools.suggestion`, `psalike.said`); where a pack has the tool, the question of section 5 is asked (`tooltools.offerAndInstall`, with "No, use the closest that is already here" among the answers); after a yes and an install that was read back, the skill is used. In every other case **the skill is not used for that request, the request is carried out without it, and the answer says so**; "No, use the closest" is kept as before, so the question is not put again, and the answer then says how to ask for the download. A second skill that needs a tool in the same request is not asked about; it is said to be not used. A skill with steps of its own does not run them while its tool is missing.
> - **No built-in skill needs a tool** (which skills use PowerShell and tools is Phase 8's). Abilities already name their tools with a `native:` line (Phase 5); nothing was changed there.
> - Tests: `tests/test_scope.py` (stand-in tools), `tests/test_nvda_stub.py` (the plugin's hook against the stand-in for Windows and winget), `tests/test_skills_window.py`. Nothing was installed, removed or downloaded, and winget was not started.

SmallClaw gives each skill `requirements.binaries` and `missing_binaries`, a status `needs_setup`, a `risk` and `confirm_gates` (`src/skills/processor.ts`). VisionClaw takes the idea, in its own style:

- Header lines `needs tools: grep, jq` (names of abilities' tools or tool ids), `risk: read | change | ...` (checked against the real classes by plain code) and `confirm: always | changes`.
- `Skills.requirements(skill)` -> `ready`, `needs setup (<names>)` or `blocked`, computed by `toolpacks.resolve`; the skills window shows it ("needs setup: grep, jq"); `look_up` answers "which skills need tools".
- A skill that needs a tool that is missing is **not offered as ready**; when the user's words start it, the ladder runs once (closest similar, then the question), and the user is never left with a
  skill that fails on the first command.

## 8. Tests for this part (Phase 5)

`tests/test_toolpacks.py`: resolve by full path with a rebuilt PATH (made-up registry values); alias conflicts; the catalog's checks and fixed hosts; the manifest written, read, pruned; removal; the question names every
required item; a no installs nothing; **install and uninstall only against a stand-in winget** (the test never runs the real one); disk-space refusal; unused tools offered once. `tests/test_pocket.py`: every pocket tool on files made by the test; caps; no pocket
tool writes. `tests/test_psalike.py`: every family; made-up missing cmdlets get a sensible neighbour from a stand-in `psfacts`. Real, read-only checks the owner's computer may run: `winget show`, `winget list`, `Get-Command`, `grep.exe --version` once installed.

Done when (Phase 5): all of the above; STATUS.md says that the real install was or was not run (it needs the owner's yes and a permission prompt answered by the owner); the help files explain tools, the question, the tools window and removal.

## Appendix 04-A: the closest-similar families (data for `psalike.py`; extend from real use)

| Wanted | Built in (best first) | Pocket | Downloadable | Differences to say |
|---|---|---|---|---|
| grep | `Select-String`, `findstr` | `search_text` | Coreutils `grep`, `ripgrep` | regular expressions differ a little; `findstr` is limited |
| find / fd | `Get-ChildItem -Recurse`, `where.exe` | `list_files` | Coreutils `find`, `fd` | ages and sizes as parameters |
| sed | `-replace` with `Get-Content` | - | - | changing a file is a file change (asked) |
| awk | `ForEach-Object` with `-split`, `ConvertFrom-Csv` | `columns` | - | |
| head / tail | `Select-Object -First/-Last`, `Get-Content -TotalCount/-Tail` | `head_tail` | Coreutils | `-Wait` never used |
| wc | `Measure-Object -Line -Word -Character` | `count` | Coreutils | |
| sort / uniq | `Sort-Object -Unique`, `Group-Object` | `sort_unique` | Coreutils | |
| cat | `Get-Content` | `read_range` | Coreutils | |
| diff | `Compare-Object`, `fc.exe` | `compare` | - | |
| xargs | `ForEach-Object` | - | Coreutils | |
| tee | `Tee-Object` | - | Coreutils | writes a file: asked |
| touch | `New-Item`, set `LastWriteTime` | - | Coreutils | file change: asked |
| du / df | `Get-ChildItem` then `Measure-Object -Sum Length`; `Get-PSDrive`; `Get-Volume` | `disk_use` | Coreutils | |
| ps / kill | `Get-Process`; `Stop-Process` (asked; never NVDA) | - | - | |
| which | `Get-Command`, `where.exe` | - | - | |
| env / printenv | `Get-ChildItem Env:` | - | Coreutils | secrets scrubbed |
| sha256sum / md5sum | `Get-FileHash` | `hash_file` | Coreutils | |
| base64 | `[Convert]::ToBase64String`, `certutil -encode` | - | Coreutils | |
| jq | `ConvertFrom-Json` then `Select-Object` | `json_query` | jq | |
| tar / zip | `tar.exe`, `Compress-Archive`, `Expand-Archive` | - | 7-Zip | extraction writes files: asked |
| curl / wget | (none: network is refused) | - | - | says so; the catalog is the only download |
| less / more | (interactive: refused) | `read_range` | - | |
| man | `Get-Help` | - | - | local help only |
| uname | `$PSVersionTable`, `Get-ComputerInfo` | - | - | `computer_info` |
