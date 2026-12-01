# Plan: learning a window, a program or a page, quick or deep

> **Built on 2026-11-23** by a later session, in the order of section 2, with the names this file suggested
> (`claw/windowlearn.py`, `windowlearntools.py`, the job `learn_layout`, the folder `layouts`, `claw/lenses.md`).
> The owner's answers to the decisions of section 2: (a) Deep; (b) yes, the lesser record is kept; (c) no; (d) is
> open, because the limits cannot be measured outside NVDA. Where the code is narrower than this file: a question
> about one thing in a window that is not on file is answered from a light look that is not kept; questions 2 and 4
> of section 6 are not put to a model (a control without a name is named as object names does, and what looks
> selected is found by plain code); a menu is not opened to be read; a layout's lines are not given to a model that
> fills in a form, and their trust is not counted; whether a game's picture shows a menu is plain code's where the
> words read in it say so. What was tested and measured is in `docs/STATUS.md`; the rule with "what was built" is in
> `CLAUDE.md`. Nothing has run inside NVDA. The rest of this file is the plan as it was written.

Written on 2026-11-23 by a session that was told to write only rules, in Markdown, so that a session with a larger
model builds it. Nothing here was built when it was written. The rule that binds the building session is the bullet "A window, a program
or a page is learned in two modes, quick and deep ..." in `CLAUDE.md`; this file is the working plan under it: what
exists to reuse, what to build, the data, the small questions, the places to wire, the tests, and when it is done.
Where this file and CLAUDE.md differ, CLAUDE.md wins and this file is corrected.

NVDA's own source, release-2026.3.1, is in `nvda-source/` (rule "NVDA's own source is on this computer for reading"
in CLAUDE.md). Read it for every name below that touches NVDA; never modify it or NVDA.

## 1. What the owner asked (2026-11-23)

His words are quoted whole in the CLAUDE.md rule. In short: two ways of learning an app, **quick** (vision only) and
**deep** (a deep query of each object, plus vision); learn how objects, controls, roles, classes, states and windows
relate; tell it the way a blind screen reader user understands a graphical operating system, with keyboard shortcuts,
how the window is laid out, and objects in relation to other objects; short unless more is asked for; every idea that
helps a blind keyboard user learn and use all kinds of programs and web apps (word processors, spreadsheets with
charts, music and math editors, braille software such as Duxbury and BrailleBlaster, audio editors, Steam, games), in
browse mode and out of it; small bite-size pieces to the models so that any size of model does zero-shot in-context
learning well; remember what is learned and recall it automatically.

The user is blind, uses NVDA, and mostly uses only the keyboard. Every sentence, key and place is for that person.

## 2. How the building session works

- Read `CLAUDE.md` (all of it: this feature touches many of its rules), `docs/STATUS.md`'s newest parts, this file.
- Start with the plain-code module and its tests, then the tools, then the wiring, then the help, then the real
  models. A step is done when its tests pass; `python tests/run_all.py` must pass before the end.
- The working folder holds **uncommitted work of the skills-chain plan**. Never run `git checkout --`, `git reset
  --hard`, `git stash drop` or `git clean`. No commit, push or release without the owner's word.
- Python on NVDA 2024.1 (3.11) and later, tabs, camelCase, `# Translators:` comments, the GPL header, no NVDA imports in
  `claw/`. Patch files with a script file written by the Write tool, not a shell heredoc.
- Tests never press, click or type on the real computer, never open the real microphone, never read the real taskbar
  (`tests/test_nvda_stub.py` stands in for all of it). Reading the real computer with plain Python is allowed; running
  the finished tool inside NVDA needs the owner.
- Ask the owner before anything that changes his NVDA or speech (rule "Never break the screen reader").
- Decisions to put to the owner when the building session reaches them, each with a recommendation (the building
  session asks; this file does not decide for him): (a) the default of the setting "How VisionClaw learns a window"
  (recommended: Deep where NVDA has a tree of the window, else Quick); (b) whether "learn this window" (the
  accessibility job, `program_access`) also keeps the window's layout as a by-product, from the nodes it has already read,
  at no extra cost (recommended: yes, as a quick-kind record marked "from the accessibility inspection"); (c) whether the
  follower (`programFollow`) may also keep layouts of windows it learns by itself (recommended: no, off); (d) the
  limits in section 5 once measured on a real program.

### The owner's standing rule on hardware, and what it means here

The owner said on 2026-11-23, and asked that every session be told: "keep in mind that visionclaw must adapt to each
user's hardware including model type and quant and thinking effort, whether its a 1b parameters model or a 32b
parameters mmoe model or similar so that visionclaw always performs its best and does its best work for the user, no
matter what." It is in the shared memory as `visionclaw-adapt-to-hardware.md` (told to this plan's session by the
session that works on Phase 9). For this feature:

- **Every limit and count in this plan is a default that scales, not one number.** That covers the deep limit
  (`MAX_DEEP_OBJECTS`), the time limits and the main thread's slice, how many regions get a small question, the tokens of
  each question, how many parts one question may list, and the length of the overview. They are chosen from what the
  model is (the catalog's facts: small, suggest, mixture of experts, memory, thinking), its quant, where it runs (card,
  shared, processor), how fast it really answers on this computer (`fitcheck.MEASURED` where it was measured, a
  guess marked as a guess elsewhere) and the user's thinking setting (`policy`). Where CLAUDE.md's rule says "a named
  constant", read "a named default that scales", and say so in CLAUDE.md when the feature is built.
- **What depends on the model is only the vision part.** Deep's NVDA part (the tree, `deepquery.facts`, the relations)
  does not need a model; on a slow setup it keeps all of it and asks the model for fewer regions, fewer names and
  shorter answers, and says so in one sentence ("with this model I looked at 3 of 7 parts; say: look at the rest"). A
  fast, large setup asks for all of it. The user's choice of mode is never changed silently.
- **Status updates and the stop** (rules on `claw/busy.py` and on stopping) matter most on the slow setups: every
  question is a job on `plugin.board` with a stop.
- **Measure the smallest and the largest model on the disk as well as the 9B**, in both quants where both are there,
  with thinking off and on, and say in `docs/STATUS.md` which were not measured.

## 3. What exists and is reused (do not rebuild it)

| Need | Reuse | Where |
|---|---|---|
| Every control NVDA knows in a window, with its parent | `accesstools._windowNodes(task, window)` (nodes with `obj`, `up`, role, name, states, class, ids) | `accesstools.py` |
| Every control of a web page, in reading order | `accesstools._pageNodes(task, document)`; `claw/pageview.py` for landmarks and NVDA's keys for a page | `accesstools.py`, `pagetools.py` |
| A deep query of one control | `deepquery.facts(obj)` (role, name, value, states, shortcut, box, api, class, control id, children, actions, patterns, framework, range, web attributes, what is under its middle) | `deepquery.py` |
| How a control is worked | `working.byRole`, `working.bySaid`, `working.factsText`, `working.toolkitOf(windowClass)`, `working.remedy` | `claw/working.py` |
| How each kind of control is worked from the keyboard | `focus._USE` (by role name), `focus._ENTER` | `claw/focus.py` |
| The window's picture, its text with places, the items found in it | `plugin._grab(box)`, `plugin.clawScreen.picture("window")`, `ocr.recognize(image)`, `overlay.OverlayRecognizer._makeResult` (items with kind text or icon, box, name; `layout.arrange` areas), `imaging.findIcons` | `nvdatools.py` (`Screen`), `ocr.py`, `overlay.py`, `layout.py`, `imaging.py` |
| A question to the model that sees | `LLM.json(VISION, prompts.seeing(system), question, schema, maxTokens=, image=prepareImage(image, size))` | `accesstools.py` (`_wayFromPicture`, `nameByLooking`), `claw/llm.py`, `engine.prepareImage` |
| A control with no name, named from its picture | `accesstools.nameByLooking`, `working.NAME_SYSTEM`, `working.named`, `claw/naming.py` | `accesstools.py`, `claw/working.py`, `claw/naming.py` |
| Which window or page this is, known again | `appaccess.windowId`, `titleShape`, `pageId`, `kindOf`, `placesWord` | `claw/appaccess.py` |
| Which kind of program, and where the user is | `claw/scope.py` (`types`, `appType`, `windowKind`), `claw/apptypes.md`, `learnedtools.placeNow`, `claw/planning.place` | `claw/scope.py` |
| A program's own Markdown file | the pattern of `claw/accessnotes.py` (sections, lines with a day, written whole, user's changes read as they are) | `claw/accessnotes.py` |
| A line for the learning scratchpad of a program | `plugin.pads.learn(program, text, scratchpad.BY_VISIONCLAW, topic)` | `appaccesstools._scratch`, `claw/scratchpad.py` |
| A source for `look_up` with a gate | `lookup.Passage(lookup.APP, title, text, origin, lead=True, gate=...)`, `lookup.gated` | `appaccesstools.passages`, `asktools.py` (about line 365), `claw/lookup.py` |
| One sentence for the model that chooses | `orchestrator.programMap` set in `__init__.py` (about line 774) | `appaccesstools.contextText` |
| Private places, secrets | `learnrules.privateReason(placeNow(plugin))`, `claw/scrub.py` | `learnedtools.py`, `claw/learnrules.py` |
| The most useful item of a window | `claw/placing.helpful` | `claw/placing.py` |
| A job that says how far it is | a job on `plugin.board` (`claw/busy.py`) | see the rule on status updates |
| Registering tools | `appaccesstools.register(plugin, add, text, ...)` called from `nvdatools.py` (about line 3006) | `appaccesstools.py` |
| A new kind of request | the rows `planner.RECIPES`, `_HINTS`, `_NEEDS`, `_SURE`, `_WHOLE`, `split`, `needs_vision`, and `router.GATES` | `claw/planner.py`, `claw/router.py` |

## 4. What NVDA gives for the relations (read from `nvda-source/source/`, 2026-11-23)

Every read is guarded (`_safe`): a property may raise, and an older or newer NVDA may differ.

- `controllerFor`: base returns `[]` (`NVDAObjects/__init__.py:594`); implemented in `NVDAObjects/UIA/__init__.py:2465`
  and `NVDAObjects/IAccessible/__init__.py:1989`.
- `labeledBy`: base returns None (`:1088`); UIA `:2492`, IAccessible `:1209`.
- `flowsTo`, `flowsFrom`: base **raises NotImplementedError** (`:1148`, `:1156`); implemented only in IAccessible
  (`:1999`, `:2007`) and the Java Access Bridge (`JAB/__init__.py:619`, `:624`), **not in UIA**. Most modern
  programs give none; say nothing for them.
- `positionInfo`: a dict of `level`, `indexInGroup`, `similarItemsInGroup` (UIA `:2417`, `:2616`, `:2678`; IAccessible
  `:1782`; list views, tree views, Excel have their own). Base returns `{}`.
- `indexInParent`: base raises NotImplementedError (`:1141`); IAccessible `:1818`, JAB `:602`, a list view in UIA only.
  Do not rely on it; count siblings from the node list.
- `keyboardShortcut`: UIA `:1934`, IAccessible `:1180`, JAB `:355`; base returns "".
- Tables: `rowNumber`, `columnNumber`, `rowCount`, `columnCount` (`NVDAObjects/__init__.py:758-840`).
- `isFocusable`, `presentationType`, `childCount`, `parent`, `next`, `previous`, `firstChild` exist on the base object.
- `detailsRelations` does **not** exist in 2026.3.1. Do not use it.
- Roles: `controlTypes/role.py` (`Role`), the same list as `tests/nvda_objects.json`; read it again for a newer NVDA.

## 5. The module `claw/windowlearn.py` (plain code, no NVDA imports)

Suggested names; rename if the code asks for it, and say so in CLAUDE.md. Constants are named and each is said in
plain words where it is reached.

**What the words ask (`wish(text)`)**, kept narrow. Returns None or `{"do", "mode", "more", "aspect", "subject"}`:

- `do`: learn (a mode), say (what is known), more, keys only, layout only, relations, where is X, what is near X,
  what changed, tour (start, next, back, region), forget.
- `mode`: quick for "quick", "quickly", "briefly", "fast", "just look", "from the picture", "by sight", "vision
  only"; deep for "deep", "deeply", "thorough", "thoroughly", "in depth", "every control", "each object",
  "everything about"; else the setting.
- Takes a request only where it names a mode, the layout, a tour, a map of the window, the keys or relations of what is
  in front, or "describe how this program is laid out". **Never** "learn this window" alone (that is `program_access`),
  never "learn about this program" (that is `learn_app`), never a question about one control (`about_focus`), never a web
  page's landmarks alone (`explore_page`), never "tell me about the focused control". Add every request taken wrongly
  or missed to `tests/test_windowlearn.py`; a how-question about the feature is answered by `look_up`, not run.

**Data (`Thing`)**: `id`, `role` (NVDA's name), `roleText`, `name`, `states` (NVDA's words), `shortcut`, `actions`,
`patterns`, `windowClass`, `controlId`, `framework`, `up` (id of the parent), `box` (as shares of the window, never
pixels), `group` (`level`, `indexInGroup`, `similarItemsInGroup`), `row`, `column`, `labelledBy` (name), `controls`
(names), `flowsTo`, `from` (`nvda`, `picture`, `both`), `guess` (a name from the picture that nothing confirmed).
**Never** `value` of an editable or protected control, never typed text (rule "Only structure is kept"); a range
control keeps its kind and its minimum and maximum, not its current value.

**Map (`Map`)**: the window (title shape, class, kind, program, kind of program), the `Thing`s, the regions, the
relations, the shortcuts, `mode`, `learned` (day), versions of NVDA and VisionClaw, `asked` and `found` counts, what was
left at the limit.

**Regions by plain code**: the window's box is cut into shares, and every `Thing` with a box lands in a region: top
strip (menu bar, tool bar, ribbon, tab strip, address bar), left strip (navigation tree, list of folders or
channels), centre (document, list, table, canvas, chart), right strip (properties, inspector, details), bottom strip
(status bar, transport, buttons of a dialog). The words come from the kinds in it (`menu bar`, `tool bar`, `tree`,
`list`, `document`, `status bar`), not from the position alone. Deep uses the real parent chain first (a group, a pane,
a tab page, a toolbar); the geometry only places what has no useful parent. A window of few things is told as a
list in reading order, no regions.

**Relations by plain code, each said once and only when found**: inside, label, controls, flows, place in group ("third
of nine"), siblings before and after, the nearest neighbours on each side by shares of the window, which window or
dialog it belongs to. Tab order is **never** claimed as fact: say "Tab usually visits ... in this order" or leave it
out. A relation read from the picture is marked.

**Quick (vision only)**: grab the window (not with the screen curtain on: say so and stop); `ocr.recognize`; items and
areas as the overlay finds them; then one small question per region (below) to the model that sees; plain code
checks each name against the OCR text of that region, keeps the confirmed ones, marks the rest as guesses or drops
them; builds the same `Map`. No node of NVDA, no browse mode.

**Deep (every object, plus vision)**: gather the nodes (window or page) as `accesstools` does; for each node, in short
turns on the main thread (`accesstools.SLICE_SECONDS` style), `deepquery.facts(obj)` and the guarded relation reads;
**limits as named constants** (`MAX_DEEP_OBJECTS`, a time limit, a limit for the main thread's slice) said when
reached ("62 of 140 were asked; say: deep learn this window again to go on" or a way to take the rest); invisible
and presentational nodes are counted, not asked; then the picture: one question for each region that NVDA says little
about, each unnamed `Thing` through `nameByLooking`, a chart or canvas through the chart questions. A page (browse
mode) uses the page's nodes and `pageview`; the focus-mode controls inside it are told as the places where Enter
switches to focus mode.

**Presentation (`overview`, `more`, `keys`, `layout`, `relations`, `where`, `near`, `changed`, `tour`)**: plain code,
no model. The overview is a fixed few sentences (a named constant, listened to in well under a minute): what the window
is (kind, program, title), how big it is in things and regions, one short line for each region (what is in it, how
many, the first few names and "and N more"), how to move between them (Tab and Shift+Tab; F6 only where the notes
on Windows say it; the arrow keys by kind), the shortcuts the program shows (the first few), where the user is now,
and the one sentence that says how to hear more. Illustration of the shape only, invented, not for a prompt and not
for a test's expected text: "This is the Preferences dialog of a music program. Deep look: 62 things. Top: a row of
six tabs, you are on the first. Middle: a list of 14 settings, each a check box. Bottom: three buttons. The program
shows 9 shortcuts. Say: tell me more, or: only the keys." Every sentence passes `tests/answercheck.py`
(`problems`): no Markdown, nothing that needs sight, no key that exists nowhere, no cut.

**Keys** come only from: what the program shows (`keyboardShortcut`, menu accelerators read from the menu items'
names or `keyboardShortcut`), `focus._USE`, the notes on Windows (`claw/knowledge/windows-keyboard.md`), NVDA's own
commands read from the running NVDA (`commands`, `focus.NEXT_TIME_SCRIPTS`), the user's library and notes. A test
fails on a key in a sentence that is in none of these.

## 6. The small questions (bite-size, zero-shot, in context)

Each is one call, with `prompts.seeing()` for a picture and `prompts.IDENTITY` for a form, a form of one or two
fields, answers enumerated where possible, `maxTokens` small, a job that can be stopped, and **no example anywhere**.
What plain code already knows about that part (the program, the window, the kind of program, the names NVDA gives
inside that region) is put into the question as plain sentences, so the model only adds what the picture shows.
Every answer is checked by plain code against what was found. The very smallest models (`suggest` False) get only the
questions that are a choice among found things; larger ones get the rest.

1. **What is in this region?** For one cropped region: a list of at most N parts, each `{kind, name}`, with `kind`
   one of the roles in `tests/nvda_objects.json` that a picture can show (button, tab, menu, field, list, tree, table,
   slider, check box, radio button, link, text, picture, chart, canvas, scroll bar, status bar). Names are checked
   against the OCR text of the crop (`spots`).
2. **What kind of part is this?** For one unnamed or unknown thing, with its neighbours' names given as "these do
   something else": `kind` (enumerated) and a short `name` (`working.NAME_SCHEMA`, `working.named`).
3. **Which region holds the main work?** Choice among the regions found, and "none".
4. **What is highlighted or selected in this region?** Choice among the parts found there, and "none".
5. **For a chart or a graph**, one question at a time: its kind (enumerated: bar, column, line, pie, scatter, area,
   other), its title, each axis's title and its units, the series names, the highest and the lowest value shown with
   where, the direction of the trend (enumerated). Numbers must stand in the text read from the picture, else they are
   marked as read by eye. First look for the table behind it (the same window's table or a data sheet) and say that
   exact numbers are better read there.
6. **For a game**: is this a menu or play (enumerated); what is highlighted; the names of the on-screen readouts (HUD);
   nothing is pressed.
7. **What is this window for?** Not asked of a model. It comes from the kind-of-program table (`claw/apptypes.md`,
   `scope.types`) and the title; where the program is in no table, it says "a program VisionClaw has no kind for".

Quick uses 1, 3, 4 (and 5, 6 where the picture shows a chart or the program is a game). Deep uses 2, 4 for what NVDA
says little about, 5 and 6 as in quick, and 1 only for a canvas or a window that tells NVDA almost nothing.

## 7. A lens for each kind of program (data, as `claw/apptypes.md` is data)

A lens says what a blind user needs first, which parts to look at first, and which of the small questions to ask. It
holds **no key of any program**. A name of a program goes into a table only as `claw/apptypes.md` says. Suggested file
`claw/lenses.md` (read like `apptypes.md`, the user's own rows win). The kinds and what each lens looks for:

- **Word processor, text editor, code editor**: the document area and whether it is edited here or read; the menu
  bar or ribbon and its tabs; the status bar's facts (page, line, column); a navigation pane (headings, outline,
  file tree); panels (problems, terminal). Questions 1, 3, 4.
- **Spreadsheet**: the grid as a table (rows, columns, headers, where the cursor is, from NVDA's table facts); the
  name box and the formula bar; the sheet tabs; any chart objects, each told with the chart questions (5). A grid drawn
  as one picture is told as a picture.
- **Chart or graph** (alone or in a window): question 5, after looking for the table behind it.
- **Music, audio and video editors, and digital audio workstations**: the list of tracks, the transport (play, stop,
  record), the position, the selection's start and end, the meters, the mixer's faders and knobs (these are
  `working` kinds worked with `work_control`), the timeline; whatever is a picture only is questions 1 and 4.
- **Math editors**: the formula area, the palette of symbols, how an expression is read (say whether NVDA has a math
  reader among the add-ons installed, read through `accesstools.installedAddons`, never assumed).
- **Braille software** (Duxbury, BrailleBlaster and the like): which view has the focus (print or braille), the
  translation table or code, the page and line, the export and the embosser; say that this program's braille view is
  not the user's braille display.
- **Game launchers and stores** (Steam): the library list, the store, friends and chat, downloads, settings; the
  interface is often a web page inside the program, so say whether NVDA reads it as a page (browse mode) or as controls.
- **Games**: menu or play, what is highlighted, the readouts; where a controller is connected, controller mode
  (existing skills `game`, `game-controller`); everything from the picture and marked so.
- **Email and chat**: folders or channels, the list of messages, the reading pane, the box for writing.
- **File managers, terminals, media players, installers (`wizard`), PDF readers, remote desktop, system settings**:
  their parts and their usual way of moving between them; remote desktop says which window gets the keys.
- **A web app or a website** (browse mode) against a program (focus mode): landmarks, headings, forms and live
  regions through `pageview`; where Enter switches to focus mode and Escape back, said from NVDA's own facts.

Where a program is in no lens, the general questions apply; nothing is made up.

## 8. The Markdown file (suggested folder `layouts`, one file for each program or website)

Written by plain code only, in the user's data folder (so the portable copy carries it), read as it now is (the user may
change or delete a line; a line the user deleted stays deleted). Never more than a named number of windows and lines
for each program. Shape:

```
# How the windows of <program> are laid out

VisionClaw writes this file from what it saw ... It may be wrong. You may change or delete any line.

## <Window name>
- Learned: 2026-11-23, deep, NVDA 2026.3.1, VisionClaw 1.x.y, 62 of 62 things asked
- What it is: ...
- Top: ...
- Left: ...
- Centre: ...
- Bottom: ...
- Keys the program shows: ...
- How the parts relate: ...
- Not known: ...

### Parts
- [button] Save, shortcut Ctrl+S, in toolbar Main, after Open, before Print
```

The words of the lines are plain code's, from the same functions that speak the answer, so what is read in the file is
what was told. A window is identified by `appaccess.windowId`; a quick record never replaces a deep one of the same
window; the newer deep replaces the older deep, and the file says what changed (`changed`). Secrets are `[hidden]`; a
private place writes nothing; `learnLevel` Off still allows what the user asks for in words (this is not learning by
itself), but the window's description is told and not kept in a private place.

## 9. Recall, without being asked

- `look_up` source `windowlearntools.passages(plugin, question)`: the lines of the program's file, each saying which
  window and which day; a gate on words about the window, its layout, where something is, keys and what is next to what
  (like `lookup._PROGRAM_MAP`); never in a private place; `prompts` gets a part (like `PROGRAM_HELP`) that says "this was
  learned on this day and the program may have changed".
- The learning scratchpad of the program gets one line for each window learned.
- `orchestrator.programMap` gets one sentence: how many windows of this program are known and in which mode (compose it
  with `appaccesstools.contextText`, which stays as it is).
- Asking about a window that is known gives it from memory, with its day and mode, and says how to learn it again;
  where the title shape matches but things changed since, say so by a plain diff.
- A model that fills in a form naming a control gets the lines about that control only if they share a telling word
  with the request (`accessnotes.forModels(strict=True)` is the pattern).
- Everything learned and given with a request is counted by how the request went (the trust and set-aside rules).

## 10. Other things that belong to it

Each is in the CLAUDE.md rule; the building session builds each or says why not. Plain code, no model, from the
`Map`: a tour (a position in the regions kept in memory only; "next", "back", "tell me more about the toolbar", "stop"),
where the user is now (the focused control against the map, in words), where is X, what is next to X, a sheet of
shortcuts, what changed since last time, the most helpful first thing to try (`placing.helpful`), how browse mode and
focus mode differ here, and an offer said once (`offers.py`, "This is said once ...") in a program VisionClaw has not
learned, naming the two words to say. Also write the skills, the note and the prompt part (section 11).

## 11. Where it plugs in (the checklist)

Found while reading the code on 2026-11-23; line numbers drift, search for the names.

- **Kind of request**: `planner.RECIPES` (an entry like `program_access`, about line 219, with a label, a description a
  small model can choose by, and the tool), `_HINTS` (about line 825: put it where its function is narrow enough not to
  take the older jobs), `_NEEDS` (about line 1919) and `_SURE` (about line 1942) with a function that reads the words,
  `_WHOLE` (about line 1482) if the request is told in clauses, `split` (about line 1683) so that a request about one
  window is kept whole, `needs_vision` (about line 1997), `router.GATES`.
- **Tool**: `windowlearntools.py` with `register(plugin, add, text)`, called from `nvdatools.py` (about line 3006); an
  `asked` field with `auto=True` (the user's whole words); `looks=True`, `tell=VERBATIM`, a title; a job on
  `plugin.board`; `mustAgree` only where a menu or another thing must be opened (it does not change anything, so
  nothing else asks); forgetting a file asks (`plugin.clawAsk`).
- **The setting** "How VisionClaw learns a window": `settings.py`, the configuration spec in `__init__.py`, a label in
  both help files (`tests/test_help.py` fails otherwise).
- **Look-up**: `asktools.py` (about line 365), `lookup.py` (a gate like `_PROGRAM_MAP`), a note
  `claw/knowledge/visionclaw-layout.md` with its gate in `lookup.NOTES` and `knowledge.GATED`, written from the code
  after it is built, naming the pages and files it was made from.
- **Prompts**: a part in `prompts.py` for answers made from layout lines (and its entry in the dictionary of parts the
  user can rewrite in "How VisionClaw answers", about line 307, and `tests/test_prompts.py`); no examples; no model's role
  named.
- **Skills** (`claw/skills/<name>/SKILL.md`; each with `type:`, `lands:`, `log:`, `uses:` naming real jobs, no code, no
  Markdown in its sentences, under `skills.GUIDE_CHARS`): at least `learn-a-window-quick-or-deep`,
  `understand-a-program-by-its-layout`, `learn-a-chart`, `learn-a-spreadsheet`, `learn-a-music-or-audio-program`,
  `learn-a-braille-program`, `learn-a-game-menu`, `learn-a-web-app`; `tests/test_skills.py`, `test_everyday_skills.py`,
  `test_scope.py` and `test_help.py` check them. A one-word starting phrase matches by stem: check that the stem is not an
  everyday word.
- **Help**: both help files get a part of their own, and `planner.RECIPES`' HELP words (`tests/test_help.py` has a dict
  of a request for each job, about line 178); add a changelog point in `addon/manifest.ini` that says the words to say
  and the keys to press, then `python tools/write_help.py`.
- **Tests that must be extended**: `tests/test_nvda_stub.py` (the tool with a stand-in tree, picture, OCR and model; see
  the section about `appaccesstools` at about line 3112), `tests/live_orchestrator.py` (the stand-ins must offer every
  job: about line 1132), `tests/chainstandin.py`, `tests/run_all.py`, `tests/test_eval_patterns.py` (its numbers must not
  fall), `tests/test_scope.py`, `tests/test_whole.py` (nothing cut), `tests/test_one_model.py`, `tests/test_scrub.py`,
  `tests/test_learnrules.py` (private places), `tests/test_answers.py`.
- **Chains and learning by itself**: a chain may name the job (`claw/chains/`); the curator learns nothing from it by
  itself beyond what exists; `learnrules.jobOf` is unchanged.

## 12. Tests and measurement

- `tests/test_windowlearn.py` (plain code): the words (every request taken and not taken), regions by shares on
  windows of few and many things, relations, the overview's length, the ladder of "more", the file written and read
  back, a quick record that does not replace a deep one, a secret hidden, no value kept, a private place that keeps
  nothing, the diff, every lens, and **a test that every key in every sentence is in a known source**.
- A stand-in tree of objects with parents, boxes, `labeledBy`, `controllerFor`, `positionInfo` and a table, a stand-in
  picture and OCR, and a scripted model: whole requests from the words to the answer, stopped in the middle, with the
  limit reached, with the screen curtain on, with NVDA knowing nothing.
- A **development set** and a **held-out set** of requests in a blind person's casual words, each written before it is
  run: `tests/eval/requests-learn.json`, `requests-learn2.json`, and for the words of the answer
  `tests/eval/answers-learn.json`. Never write a rule from the held-out set's misses; write a third before measuring a
  change made from them. Measure the whole of the older sets before and after (`python -u tests/eval_all.py TAG
  MODELS`, `--compare`), request for request; nothing may get worse.
- `tests/live_windowlearn.py`: the real models with a drawn window and with a real program on the owner's computer, for
  reading only: Qwen3.5 0.8B, 2B, 9B and the model for hard cases; read every answer; record the day and the numbers in
  `docs/STATUS.md`.
- Say in every note what was run and what was not: **not run inside NVDA** until it has been, with the owner.

## 13. Done when

1. A request that names quick learns by picture alone and a request that names deep queries every object NVDA knows (up to
   the named limit, said when reached) and uses the picture for the rest; both can be stopped and say how far they are.
2. The relations of section 4 are read, guarded, and told only when found; none is guessed.
3. The default answer is short; "more", "only the keys", "only the layout", "where is X", "what is next to X",
   "what changed" and a tour each give their part; nothing is cut.
4. The window is written to the program's Markdown file (never values, secrets hidden, nothing in a private place), a
   quick record never replaces a deep one, and the file is read, changed and deleted by the user.
5. A question about the window is answered from what was learned without being asked to learn again; the model that
   chooses is told one sentence; the scratchpad has a line for each window.
6. Every lens works; every key in any sentence is from a known source; no sentence needs sight.
7. The older evaluation sets are no worse request for request; the new development and held-out sets are measured with
   the real models; `python tests/run_all.py` passes.
8. Both help files, the changelog, the note, the prompt part and the skills are written; CLAUDE.md's rule and phase
   3.74 are updated (and ticked only when the owner has tried it in NVDA), and `docs/STATUS.md` says what was tested.

## 14. The prompt for the building session (kept the same as the one given in chat)

Recommended: the largest Claude model you have (Fable 5.2 or Opus 5.5), thinking effort high (not max).

```
You are building a feature of VisionClaw in C:\Users\joshk\VisionMate. First read CLAUDE.md all the way through (it
has the rules; the bullet "A window, a program or a page is learned in two modes, quick and deep ..." and the bullet
"NVDA's own source is on this computer for reading, and NVDA itself is never modified" bind you), then
docs/PLAN-window-learning.md, which is your working plan, then the newest parts of docs/STATUS.md. NVDA's own source
(release-2026.3.1) is in nvda-source/ for reading: read it for every NVDA name you use, and never modify it, NVDA,
or any file of NVDA's. All temporary changes stay inside the VisionClaw add-on. The working folder holds uncommitted
work: never discard it, and do not commit, push or release without my word. Build the feature in the order of
the plan's section 2: the plain-code module claw/windowlearn.py with tests/test_windowlearn.py first, then the tools,
then the wiring (section 11), then the help, then measure with the real models on a development set and a held-out
set that you write before you run anything. Ask me the decisions listed in section 2 when you reach them, with your
recommendation. Keep every sentence for a blind person who uses NVDA and the keyboard. Run python tests/run_all.py
before you finish, say honestly what was tested and what was not (nothing is run inside NVDA yet), update CLAUDE.md,
docs/STATUS.md and the help files, and end by telling me what to do next, with the next prompt printed whole in the
chat, a recommended Claude model, and an effort that is never max.
```

## 15. The prompt for the session that tries it inside NVDA (kept the same as the one given in chat on 2026-11-23)

Recommended: Claude Fable 5.2, or Opus 5.5, thinking effort high (not max).

```
You are continuing VisionClaw's window learning (phase 3.74) in C:\Users\joshk\VisionMate. First read CLAUDE.md all
the way through (the bullet "A window, a program or a page is learned in two modes, quick and deep ..." with its last
point "What was built on 2026-11-23", the bullet "NVDA's own source is on this computer for reading, and NVDA itself is
never modified" and the bullet "Never break the screen reader" bind you), then the section "A window learned quick or
deep, and told as a blind person understands it" of docs/STATUS.md, then the section "How a window is laid out, learned
quick or deep" of docs/TESTPLAN.md. The working folder holds uncommitted work of several sessions: never discard it,
and do not commit, push or release without my word. Other sessions may be working in the same folder and on the
graphics card: ask them before a live test with a model, and patch shared files by exact strings only.
The feature is built and passes python tests/run_all.py, but nothing of it has run inside NVDA. Your job is to try it
inside NVDA with me. Ask me before you build, and again before anything is installed, turned on or reloaded in my
running NVDA. Then walk through that TESTPLAN section with me one item at a time: tell me the words to say, wait for
what I heard, and write down what happened. Fix what breaks: plain code and its test first (tests/test_windowlearn.py,
the section in tests/test_nvda_stub.py), reading nvda-source/ for every NVDA name you use. Measure how long a deep look
takes in two real programs and whether its limits are right (300 objects, one minute, 12 items of a list), then put
that decision to me with your recommendation. If you change which words the job takes, write
tests/eval/requests-learn3.json first, before you run anything on it. Keep every sentence for a blind person who uses
NVDA and the keyboard. Run python tests/run_all.py before you finish, say honestly what was tried in NVDA and what was
not, update CLAUDE.md, docs/STATUS.md, docs/TESTPLAN.md and the help files, and end by telling me what to do next, with
the next prompt printed whole in the chat, a recommended Claude model, and an effort that is never max.
```
