# Part 05 - Categorising skills and PowerShell abilities by scope

Part of `C:\Users\joshk\VisionMate\docs\skillschain.md`. Read Parts 01 to 04 first. Phase 6 builds this part (the ability side starts in Phase 3).

The owner (2026-11-20): "should categorize skills by type, type of app, app, window, control, class, role, same for powershell abilities."

> **Built in Phase 3 (2026-11-20), the ability side only. Where this box and the text below differ, this box says what the code is.**
> - `claw/scope.py` has the ladder: `TYPES`, `APP_TYPES`, `LINES` with their weights, `parse` (refuses a type or a type of program the tables do not know; `app` and `class` are open), `fits` (False only where a line contradicts a known fact; the sum of the weights of the lines that fit), `where` (the dictionary of where the user is) and `grouped` (for the index file). Every ability has a `type`; one, `this-program-memory`, has a narrowing line (`app type: not windows shell`) and takes the program in front from where the user is.
> - **Where the user is** holds only what the add-on already found out: the program in front and its type of program (from `scope.APPS`, the names VisionClaw already had in `computer.APP_NAMES`, `computer.BROWSERS` and `planning`, and from the router's facts: a web page, Windows' own shell, a game that reads the mouse directly). **Not gathered yet**: the window's class, shape and kind, and the control's kind, class and role; a line about them fits whatever is there, since an unknown fact hides nothing. Gathering them, `claw/apptypes.md` as a file the user adds to, `role:` checked against `tests/nvda_objects.json`, skills, the skills window and scratchpad lines by scope are Phase 6's.
> - **The index file** `ABILITIES-BY-SCOPE.md` is written into `data/powershell` when VisionClaw starts and the abilities changed; "what can you do with PowerShell" says the same in sentences (`Abilities.infoText`), with those made for where the user is named apart.
> - Tests are in `tests/test_psabilities.py` for now; `tests/test_scope.py` and the scope evaluation sets come with Phase 6.

> **Built in Phase 6 (2026-11-20): the skill side. Where this box and the text below differ, this box says what the code is.** What was tested and measured is in `docs\STATUS.md`, "PowerShell, tools, scopes and skill chains: Phase 6". Not committed. Nothing ran inside NVDA.
> - **Every one of the 99 built-in skills has a `type:`**, given by reading each skill (not proposed by a table of jobs). **Thirteen are narrowed, all by `app type:`**: `game` (game, game launcher, browser), `game-direct-mouse` (game), `music-software` (music software, media player), `installer` (installer), `web-form`, `long-web-page`, `custom-web-control` and `shopping` (browser), `video-call` (video call, chat or messaging, browser), `chat-and-messages` (chat or messaging, browser), `picture-in-a-chat` (chat or messaging, browser, email client), `document-look` (office suite, text editor, code editor, browser, email client, pdf reader), `print-something` (not windows shell, not file manager). They are pinned in `tests/test_scope.py`: another line on a built-in skill is put there on purpose, with a measurement.
> - **Narrower than section 7, on purpose: no built-in skill is narrowed by `window`, `control`, `class` or `role`**, and `game-controller`, `table`, `chart`, `window-layout`, `relabel-control`, `unlabelled-button`, `wrong-kind-of-control`, `pdf`, `reading-a-book` and `email` stay everywhere. A line that contradicts a known fact leaves the skill out, and what a request is about is often not where the focus is: a table in a Word document has the focus on the document, an unlabelled button is one NVDA cannot reach, and in browse mode the focus says nothing about the reading position. A controller works in every window. Those lines are for the user's own skills (and, later, learned ones) and are tested with them.
> - **`claw/scope.py`**: the lines are checked for skills with `scope.checked` (NVDA's roles from `claw/naming.py`'s sorted roles, equal to `tests/nvda_objects.json`; the kinds of control from `claw/placing.py` with `tab` added, a word that means a kind written as that kind); `Scope.head` and `Scope.text` write and say a scope; a line may be written in the plural (`ALIASES`). **Several kinds of program can hold at once** (`types`, `where["appTypes"]`): the table's kind, a browser where a web page is in front, Windows' own shell, a game where the mouse is read directly; a positive line fits where any of them fits, a `not` leaves out where any of them hits. **NVDA's own windows have no kind**: the window in front is then mostly VisionClaw's own.
> - **The table is a file**: `claw/apptypes.md` (46 programs: the 25 names VisionClaw already had, and 21 read on the owner's computer on 2026-11-20 from the Start menu and the program files, each a file that was there), with the user's rows in `data/apptypes.md` (`scope.AppTable`), which win. `learn_app` adds a row "game" for a program in no table that was learned about as a game, and says so; nothing else writes it.
> - **Where the user is** (`plugin._clawWhere`, also used for abilities): the program and its kinds, the window's class, the shape of its title (`appaccess.titleShape`), its kind (`scope.windowKind`: dialog by NVDA's role or the class `#32770`, menu by role or `#32768`, both read on Microsoft Learn, "About Window Classes", on 2026-11-20; taskbar and desktop as `planning.place` tells them; settings page; main window), the shape of a web page's address, and the control that has the focus: NVDA's role, the kind a person calls it, its window class and its UI Automation class. **In browse mode the control is still the one with the focus.** `popup` is told only for a tooltip, a help balloon or an alert.
> - **A request that goes somewhere else first is not held against where the user is now** (`scope.goesElsewhere`: it begins, or a part of it begins, with open, launch, start, run, visit, switch to, or go to a web address): what follows is about the place it goes to, which is not known until chains give each link its own place (Phase 7). Then nothing is left out, as before Phase 6.
> - **Choosing** (`Skills.choose(request, limit, where)`): a skill whose scope contradicts a known fact is left out; then the more specific first, then the better words, then the user's own, then the name. With `where=None`, or a place with nothing known, the order and the choice are exactly the older ones, for every one of the 1,313 known and evaluation requests (`tests/test_scope.py`). The orchestrator asks the add-on for the place (`orchestrator.here`); without the add-on, the place is what the router's facts say. The log says where, and which skills were left out.
> - **Headers** (section 4): `type`, the six lines, `needs tools`, `risk` (read or change; a skill that says read is refused where one of its jobs can change something, by the real tools, `Skills.looks`), `confirm` (always or changes), and `last resort: yes` with `rung: 1..7` (parsed, checked together, said; **never chosen from its words**, since the gate of Part 10 is not built). No built-in skill carries `risk:`: what a skill may do is read from its jobs each time (`skills.riskText`).
> - **The index file** `SKILLS-BY-SCOPE.md` is written into the user's skills folder at the start and whenever a skill is saved, deleted or turned off or on (`Skills.indexText`, `writeIndex`). **Not built**: the two index files as passage sources of `look_up`; the questions are answered by `list_skills` instead, by plain code ("which skills work in browsers", "which skills are for combo boxes", "which skills work here", "list the skills by type", "which skills need a tool").
> - **The skills window** (section 6): Show (eleven views, the last one the PowerShell abilities by kind of job, read only), Group, Skills, About this skill, then the buttons as before; the window that makes or changes a skill has the kind of job, six fields for where it applies, the tools it needs and a check box for `confirm: always`, and keeps `log:`, `lands:` and `instead of:` of the skill it changes (it used to drop them). **Not built**: the group "Learned" (Phase 7b), the group "Last resort" (Phase 8b), a window for abilities of its own.
> - **Made in words** (`add_skill`): a scope is kept only where the user's own words say it with "only" or "just" ("only in Notepad"), or name a kind of program after "for" or "in" ("for web browsers"); the question before saving says where the skill will be used.
> - **Not built, and left for the phases named**: scopes for chain links (3.3, Phase 7); the closest similar by place (3.4); scratchpad lines with a window shape or a kind of control (3.5); notes about one kind of program asked by `where.appType` (3.6); "what can you do in Notepad" for abilities (section 6). `tests/eval/requests-scope.json` and `requests-scope2.json` have 54 rows each, not 40.

## 1. The ladder

Every skill and every ability says **where it applies** with up to seven lines, from the broadest to the narrowest:

| Line | Meaning | Values | Where VisionClaw gets the fact |
|---|---|---|---|
| `type:` | the kind of job (not a place: the category) | closed list in `claw/scope.py` `TYPES`: `query`, `read`, `change`, `open-close`, `files`, `text`, `system`, `accessibility`, `addons`, `tools`, `explain`, `guard`, `verify`, `repair`, `write-code` | the skill's or ability's own header; for a request, `planner` recipe family and the user's words |
| `app type:` | the kind of program | `claw/apptypes.md` (table) + the user's `data/apptypes.md`: browser, text editor, code editor, office suite, email client, chat or messaging, media player, video call, file manager, terminal, game, game launcher, installer, PDF reader, system settings, system utility, security tool, accessibility tool, remote desktop, music software, windows shell (desktop, taskbar, Start) | the table by program name; `learn.identify` (game, program, utility); `planning.place` words |
| `app:` | the program | process names as NVDA reports (`appModule.appName`, lower case), and the friendly names in `computer.APP_NAMES` and `profiles` | `asktools.programNow()` |
| `window:` | the window or page | a window class (`windowClassName`), a title shape (`appaccess.windowId`: `{cls, title}` with `*` and `#`), or one of the words: `dialog`, `main window`, `popup`, `menu`, `settings page`, `taskbar`, `desktop`; for the web a page shape (`appaccess.pageId`) | `gototools.spot`, `appaccess.windowId`, `placing` |
| `control:` | the kind of control a person would name | the words of `placing.KINDS`: check box, radio button, combo box, list, tree, slider, spin box, edit field, button, tab, link, menu item, table, ... | `placing`, `focus.py` facts |
| `class:` | the technical class | window class names and UI Automation class names as NVDA reports them (`windowClassName`, the UIA element's class), `*` wildcards | `nvdatools._focusFacts`, `deepquery.py` |
| `role:` | NVDA's role | the member names of NVDA's `controlTypes.Role` (read from `tests/nvda_objects.json`, written by `tools/write_nvda_objects.py`; re-read for a newer NVDA) | `obj.role` |

Rules for the lines:

- A line holds a list (commas). **Any one value of a line may match** (OR inside a line); **every line given must match** (AND between lines); a line left out, or `any`, matches everything.
  A value beginning with `not ` excludes. `*` matches any characters inside a name. Case does not matter.
- **Everything that exists today has no scope lines and keeps applying everywhere.** `type:` is the one new line every built-in skill and ability gets; the others are given where they truly narrow something.
- A scope line never **starts** a skill by itself (a skill starts only on its starting words, the existing rule, "an everyday word alone never starts a skill"). Scope **narrows and ranks**. The one exception is
  abilities, where the words are matched too (Part 03 section 3).
- Only things that exist: `check()` refuses a value the tables do not know (a typo in `role:` is told in plain words, like `log:` and `lands:` today), except `app:` and `class:` which are open.

## 2. Where the user is: the `Where` snapshot (`claw/scope.py`)

A plain dictionary built **once per request on NVDA's main thread** by the plugin (`plugin._clawWhere`, next to `_clawFacts`, which feeds the router) and refreshed **per chain link** when a link
moved the user: `{appType, app, windowClass, windowShape, windowKind, pageShape, controlKind, controlClass, controlRole, place, web, shell, game}`. A fact that cannot be found is **left out**, and a missing fact
hides nothing (the router's rule). The snapshot is for plain code and for the log; the models are told only the sentence `planning.placeText` already gives ("This is a web browser") and the names of the abilities and skills that fit.

`scope.fits(item, where) -> (fits, specificity)`: `fits` is False only when a line the item gave **contradicts a fact that is known**; `specificity` is the sum of weights of the lines that matched
(`app type` 1, `app` 2, `window` 3, `control` 3, `role` 3, `class` 4; tuned by tests, kept as constants). A skill or ability with no lines has specificity 0 and always fits.

## 3. Where scopes are used

1. **Skills** (`Skills.choose(request, where=None)`): a skill whose scope does not fit is not chosen; among skills the words start, **the more specific comes first**, then the user's own over built-in, then the best words (the
   existing order is the last tie-break). With `where=None` behaviour is exactly as today (all current tests must stay green).
2. **Abilities** (Part 03 section 3): only abilities that fit are offered; the more specific first; at most 12.
3. **Chains** (Part 06): the chain parser gives each link its own `where` (a link may be about another window or a control found by an earlier link) and offers only skills and abilities that fit that place.
4. **Closest similar** (Part 04): among equals the one that fits the place is suggested first.
5. **Scratchpads and memories**: lines already carry a program; a line may also carry a window shape or a control kind where one was known when it was written (`Pads.learn(where, ...)`, `Note` gets an optional
   `scope` string), and `rank()` prefers lines whose scope fits. The user's own memories are unchanged.
6. **Lookups** (`lookup.NOTES` gates): notes about one type of app (browsers, Office, games, terminals) are asked when `where.appType` fits, as `app-*.md` are today asked by the program's name.
7. **The log and the history** record which scope fit (`Skills chosen ... where=...`) so that a wrong choice can be found.

## 4. The headers

Skills (`SKILL.md`) and abilities (`ABILITY.md`) share the parser and these lines (all optional except `type:`):

```
type: query
app type: browser, text editor
app: chrome, msedge, notepad
window: dialog, #32770, "* - notepad"
control: edit field, combo box
class: Edit, RichEditD2DPT, Chrome_WidgetWin_*
role: EDITABLETEXT, COMBOBOX
needs tools: grep
risk: read
last resort: yes          # only for rung-7 skills (Part 10): chosen only through the last-resort gate
rung: 7
```

`skills.parse` keeps the old keys and adds these (`_ALIASES` gets `app types`, `apps`, `windows`, `controls`, `classes`, `roles`); `toText` and `describe` write and say them ("Used in: web browsers, text editors. In the programs Chrome, Edge, Notepad. In dialogs.
For edit fields and combo boxes."); `check()` tells what is wrong in plain words. **`#32770` is the class Windows uses for standard dialogs [VERIFY on this computer with NVDA's developer info]**; all class values come from
real reading, never from memory.

## 5. The taxonomy as a file the user can open

Plain code writes two Markdown files in the data folder: `skills/SKILLS-BY-SCOPE.md` and `powershell/ABILITIES-BY-SCOPE.md`: headings for each line of the ladder, under each the values, under each the skills or abilities that apply
(with their `type:`), including "everywhere". Regenerated when skills or abilities change. They are passage sources for `look_up` ("which skills work in Notepad", "what can you do in a combo box"), say which are the user's own and which come with VisionClaw, and say
which are off. The same files make the structure **retrievable** by the models without sending the whole list: only the lines for where the user is.

## 6. The skills window (`skillsui.py`, keyboard only)

- A choice list "Show": **All**, **For where I am now**, **By type**, **By type of app**, **By app**, **By window**, **By control**, **By class**, **By role**. A second list holds the values of the chosen grouping; the third is the skills
  (as today), with "needs setup" and "off" said. The details box (`skills.describe`) now ends with the scope sentence. The same for abilities in a second page of the window (or a window of its own, `abilitiesui.py`, later).
- A group **"Learned"** (Part 11): the skills VisionClaw wrote by itself, each with its evidence and trust, with **Keep** (copy to the user's own), **Edit**, **Turn off** and **Delete**; learned skills carry scope tags from where they worked and always sort after the user's and the built-in ones.
- Words as well: "which skills work in browsers", "which skills are for combo boxes", "what can you do in Notepad" go to `list_skills` / `ability_info` with the grouping read from the words by plain code.
- Making a skill in words (`add_skill`, `skilltools.py`) may say its scope ("for web browsers", "only in Notepad"): plain code reads it (`scope.wishOf`), the user's own words are kept, and **only starting words and scope words the
  user said are kept** (the existing rule for skills made in words).

## 7. Tagging what exists

- Phase 6, step 1: every one of the 99 built-in skills gets `type:`. Plain code proposes it from `uses` and the words (a table: `uses` -> type), a human check fixes the proposal, and `tests/test_skills.py` fails on a built-in skill without a type.
- Phase 6, step 2: the skills that obviously belong to a place get more lines: `game`, `game-direct-mouse`, `game-controller` (app type game); `music-software` (music software); `chat-and-messages`, `email`, `video-call` (their types);
  `print-something`, `pdf`, `reading-a-book`; `installer` (installer); the web skills (browser, window: page); `table`, `chart`, `window-layout` (control kinds); `relabel-control`, `unlabelled-button`, `wrong-kind-of-control`
  (control, role); the add-on skills (`addon-*`: type write-code). **Never narrow a skill that has been measured wide** without running `tests/eval_routing.py` and `tests/test_everyday_skills.py` before and after.
- The ability catalog is written with scope lines from the start (Part 08).
- `claw/apptypes.md` is written by reading the programs a blind user meets (browsers, editors, chat, media, games launchers, terminals), **not** from memory of what a program is: take the process names from the owner's computer
  (`Get-Process` names of programs with windows, read-only) and from `computer.APP_NAMES`, check each, and let `learn.identify` fill in what the table lacks for the user's own programs (kept as the user's `data/apptypes.md`, deleteable).

## 8. Tests and measuring (Phase 6)

- `tests/test_scope.py`: parsing every line; `fits` and `specificity` for made-up places; contradiction versus unknown; `not`; wildcards; unknown values refused in plain words; the generated index files; `Skills.choose(where=None)` equals today's results on
  `known.json` and the three evaluation sets (**no request gets worse**); a narrower skill beats a broader one only where it fits.
- `tests/eval/requests-scope.json` (written before it is run): 40 requests, each with a made-up place and the skill or ability that must be chosen, and ones where the narrow skill must **not** be chosen; held-out set `requests-scope2.json`.
- The skills window with the real wxPython and stand-ins (like `tests/test_skills_window.py`): the new lists, keyboard use, nothing needs sight.

**Last-resort skills** (the owner, 2026-11-20): `last resort: yes` and `rung: 1..7` (the ladder of Part 10 section 3) are read by `skills.parse`, said by `describe` ("A last resort: used only after simpler ways were tried"), required together by `check()`, and used by `Skills.choose(request, where, tried)`: **a last-resort skill is chosen only when `claw/lastresort.py` opens the gate**, never from its starting words alone, and the skills window shows them in their own group "Last resort" at the end of every list.

Done when: every built-in skill has a type; scope lines parse, check, describe and save; the index files are generated; the window groups skills and abilities; `where=None` changes nothing; the measured sets do not get worse and the scope set is better with scope than without.
