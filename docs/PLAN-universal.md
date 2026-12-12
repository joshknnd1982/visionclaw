# One general way of doing things, for every request, program and model

The owner said on 2026-12-12, while the Phase 10 walk-through went on and tool after tool was given its own check:

> It seems like claude is building one feature at a time. clipboard, copy, paste, in order to agentically use the pc and
> to do things with NVDA. I want visionclaw to be smarter. It must work universally. It must know how to do things based
> on the user's prompt, do it, get it right the first time around. similar to how the claude desktop app just uses my pc
> with minimal to no intervention is smart enough to do so... Visionclaw must do likewise.

> this must be truely universal, working across visionclaw skills, memory, scratchpads, skill chains, all learning tasks,
> all agentic pc use tasks, all addon-writing tasks. And visionclaw must adapt its universal usage depending on
> user-selected model or models, too.

> Worth a focused pass when a general rule breaks on edge cases (like games vs. standard Windows controls). When a
> general rule breaks, visionclaw must detect this, and use its models to offer and implement solutions depending on
> task, app, app type, including apps that use browse mode, web apps, window, object, object type, control, control
> state, and or role, skill, skill chain, use its memory and scratchpad to help.

> this also includes when visionclaw is identifying buttons and objects and files and photos of different types on the
> fly. identify object type, state, role if any, and identify and describe based on object type or filetype.

Asked the same day, he chose:

- **How much is asked while a task is worked out**: "One yes per task (Recommended)", and added: "visionclaw must always
  understand the user's intent based on the prompt and prompt context oo." One question before the first step; then each
  step is said as it is taken.
- **What a model chose inside such a task**: "Not where it can be undone (Recommended)". A step that only opens something,
  moves the focus or can be undone is done and said, not asked about. Still asked every time: text the user did not say,
  a key or a button that changes or sends something and that the user's words do not name, and anything that may not be
  possible to take back.

These two choices change standing rules ("The user stays in charge", the questions "Your request does not name ...; the
model chose it") only inside a task that is worked out step by step. Every tool called on its own asks as it did.

## Why it felt like one feature at a time (read in the code on 2026-12-12)

- **About 130 kinds of request, each with its own reader of the user's words** (`planner.RECIPES`, `_HINTS`, `_NEEDS`,
  `_SURE`). A request one of them fits is done well. A request none fits fell to the weakest path.
- **That path was a plan written blind** (`planner.freeSteps`): the model wrote every step before anything was looked at,
  plain rules repaired it, the other model read it, and it ran. Nothing looked at the window between its steps. A cloud
  model that works a computer does the opposite: it looks, takes one step, looks again.
- **No general check that the goal was reached.** Each tool reads back its own change; nothing asked whether the task as
  a whole was done.
- **The checks before a step were written tool by tool** (`tests/test_precheck.py`, `NOT_YET`), which is why each session
  took one tool off a list.

## The contract (what "universal" means here)

One loop, the same for every program, web page, game and model (`claw/universal.py`):

1. **Look**: read what the window in front offers right now, from NVDA's facts, the web page, or the window's picture.
2. **Choose one small step**: plain code first, from the user's own words; a model only chooses among the few things plain
   code found, in one small form, and may say that none fits.
3. **Check before**: the thing is usable, the window is the one the task began in, the step is one the user's yes covers,
   or it is asked about.
4. **Do it**, the least risky way that works here.
5. **Check after**: look again; what came up, what went away, whether its state changed.
6. **Again**, until plain code sees the task done, nothing leads further, or a limit named in the code is reached.

What follows from the owner's words:

- **Intent from the prompt and its context.** The request reaches the loop as it was understood (the grammar, the
  spelling, the follow-ups, the window in front), and what is typed is only the user's own text.
- **Adapted to the model** by one profile (`universal.profile`): how many things a model is shown, whether it is asked to
  choose at all, how many steps a task may take, from the catalog's facts and how fast the model answers here.
- **When the general way breaks, that is detected, not assumed**: a press that brings up nothing is seen by the look
  afterwards; the next way is tried (its own action, the keyboard, the mouse); what worked is kept for the program and the
  kind of thing; where nothing works, the user is told which of VisionClaw's remedies fits this kind of place.
- **Memory and scratchpad at every step**: the few lines that fit go to the model that chooses; the way that worked is
  written down by plain code, never the text that was typed.

## Phases

- [x] **U1. The loop, for a part no ready-made job fits.** Built on 2026-12-12 (below) and released in 1.23.7. Measured
  with Qwen3.5 9B and Qwen4 35B A3B on programs made up by a script ("What the measurements showed"). Not run inside
  NVDA or in a real program.
- [ ] **U2. The goal check after every job, and jobs as the loop's steps.** After a ready-made job ran, plain code looks
  whether what the user asked for is there; where it is not and the window offers a way on, the loop takes over from
  there. The loop may use VisionClaw's other tools as steps where a thing in the window is not enough (a key, a setting
  of NVDA, a part of Windows, a file found by name), each through the registry with its own checks. A route written on the
  scratchpad is followed step by step the next time, each step still checked.
- [ ] **U3. When the general way breaks: offer the remedy and make it after a yes.** Today the loop says which remedy
  fits. Next: by the kind of place (a game, a window that tells NVDA little, a web app in browse mode, a control drawn by
  the program, a control of a known kind and state), plain code offers the remedy that fits (the overlay, a name from the
  picture, a hotkey as data, a lasting fix, focus mode for a field), a model chooses among them where several fit, and
  after a yes it is made through the tools that exist (`fix_access`, `create_helper`, `name_control`, `work_control`),
  then the step is tried again. What was learned goes to the program's access notes and scratchpad.
- [ ] **U4. Skills and chains through the same loop.** A skill's sentences go to the loop's chooser for the jobs it
  names; a chain's link that no ready-made job fits is worked out; a skill or chain learned by itself may hold a route.
- [ ] **U5. The same contract for writing and learning.** Add-ons (`codeplan`), PowerShell (`psloop`) and learning a
  window already write one piece, check it and go on. They get the one model profile (in place of a number of their own
  in each), the same break detection (a piece that fails the same way twice gets another way), and the same record.
  **Identification by kind** (the owner's fourth message): what a thing is said to be follows its kind, state and role,
  and for a file its type: one table from kind to what is said and asked (a button: what it does; a check box: its state;
  a picture: what it shows, text first; a chart: its kind, axes and trend; a file by its ending: what it is and what
  opens it), used by object names, the description, `about_focus`, `look_picture` and the loop alike.
- [ ] **U6. Measured, and run inside NVDA.** The routing and answer sets before and after with the smallest and the
  largest model on the disk; a live script for the loop's own question on made-up windows, written before it is run;
  then real programs with the owner: Notepad, a settings dialog, a web form, a store app, a game.

What happens to the list `NOT_YET` of `tests/test_precheck.py` was the owner's to decide. Asked on 2026-12-12, after U1
was released, he chose "Give each its check". The six tools left on it (add_fix, add_skill, create_addon, create_helper,
name_control, ps_keep) each got their check the same day (`CLAUDE.md`, the rule "Checked before the step, too"), and the
list is empty. When the loop calls such a tool as a step (U2, U3), the tool's own check still runs.

## Built in U1 (2026-12-12)

**Files.** `addon/globalPlugins/visionClaw/claw/universal.py` (plain logic, no NVDA imports),
`addon/globalPlugins/visionClaw/universaltools.py` (the NVDA side: looking, pressing by three ways, typing through the
registry's own tools, the tool `work_out`), and the wiring in `claw/planner.py`, `claw/consensus.py`,
`claw/orchestrator.py`, `claw/planning.py`, `claw/guide.py`, `guidetools.py`, `nvdatools.py`, `settings.py`,
`__init__.py`.

**When it runs.** A part of a request that no ready-made job fits (the model that chooses said "none of these", also
after everything was offered once), that is something to do and not a question, becomes one step, `work_out`
(`planner.works`, `workStep`; `consensus.agree`). No model is ever offered that kind of request and no words point to it
(`planner._NEEDS`, `classify`). Where the window in front offers nothing for it, nothing was done or asked, and the part is
planned ahead exactly as before (`orchestrator._planInstead`). With the setting on "Do not work it out", without the
add-on's level (the tests and evaluation scripts) and without the tool, everything is as it was.

**Looking.** The guided walk's own reader (`guidetools.lookAt`): the web page as NVDA keeps it, the window's controls as
NVDA knows them, the window's picture where NVDA knows next to nothing.

**Choosing.** `universal.candidates`: the guided walk's ranking, then rules of its own. Plain code is sure of a thing
only where the user's words mean it (`meant`): more than half of the telling words of the request are in its name; among
things whose every word is in the request, the one that covers the most ("save this as report.txt" is Save as, not
Save). Where plain code is not sure, the model chooses by number in one small form, with the program, the window, what
was pressed so far and the remembered lines; it may answer that none leads there. It is offered a handful at a time
(`handfuls`, `prof.offered`, at most `BATCHES` handfuls): at the first look all the window's things, those the words
are about first, then those that open something; after a step, first what that step brought up, and the things that
were there before only after the model said that none of these leads there; after the user said "not that one", the
things that were there before come first. A field to type in is never a thing to press. What a press does
(`universal.effect`) is told by the thing's kind, by what the program says of it (`guide.Thing.opens`: NVDA's states
HASPOPUP and COLLAPSED) and by its name. A very small model is not asked, and can never be given "none of these".

**A request that has nothing to do with the window** gets no check of its own. Where the model says at the first look
that none of the window's things leads there, nothing is done or asked and the part is planned ahead as before. Where
it chooses a thing all the same, the one question before the first step names that step, and "No, not that way; plan it
instead" has the same end. A model's yes or no on this was built, measured and taken out ("What the measurements
showed").

**What is asked** (`universal.question`, `effect`, `named`):

| Step | Once for the task | Only what cannot be taken back | Every step |
|---|---|---|---|
| The first step | asked, with the task and the program; "No, not that way; plan it instead" has it planned ahead | said | asked |
| Opens something, or the user's words name it | said | said | asked |
| Changes something, chosen by a model or by plain code | asked: "Your request does not name ...; the model chose it." | asked | asked |
| May not be possible to take back | asked | asked | asked |
| Text typed that is the user's own | said | said | asked |
| A button that buys | asked, with the page's total | asked | asked |
| Another program came to the front | asked | asked | asked |

The question about a thing that changes something and that the words do not name has three answers: "Yes, press it";
"No, not that one; look further", after which the thing is put aside, takes no step and is not offered again; and "No,
stop here". "Not that one" can be said twice in a task (`NOT_THAT_MOST`); after that the question has only yes and stop.
A second way of pressing a thing that changes something is never asked about, because it is never done (below).

The usual question of a tool the loop calls for a step (typing) is not asked a second time while the step runs
(`universaltools.granted`, `nvdatools.confirm`); a skill's `confirm: always` and every question that is always asked
stand. A field that already holds text is still asked about, by the typing tools' own rule.

After each of the loop's own questions nothing is pressed until the window the question was asked in is back in front and
the focus has stayed on one control (`universaltools.askThere`, with the waits of `claw/verify.py`). Where another window
is in front instead, nothing more is done, and what was done so far is said (`universal.Away`).

**Typing.** Only the user's own text (`universal.ownText`: in quotes, after "called" or "named", a file name with its
ending). Which field: one named "name" for a file name, a field the words name, else the one field a step brought up
(`fieldFor`). Typed through `type_text` and `fill_field` of the registry, so their checks before and read-backs after
apply. Never a password, a card number or a security code.

**When a press brings up nothing** (`universal.waysFor`, `brought`, `stateChanged`; `universaltools.pressOne`): its own
action, then the keyboard with NVDA's focus seen on the thing first (Space for a check box, radio button or toggle button,
Enter else), then one click of the mouse in its middle. Only a thing that only opens is tried the next way. A thing that
changes something is pressed one way and never a second: the answer says that VisionClaw cannot tell whether that did
it, with the words that click the thing with the mouse, and the task is not called done. The way that worked where the
first did not is kept for the program and the kind of thing (`direct.AppWays`, key `press:` and the kind, read back,
never in a private place) and comes first the next time. A thing that opened nothing by any way is set aside, and
another is chosen from the same look; two such in a row, or the very thing the user's words name, end the task. Where
the task was not done and a thing opened nothing, the answer names once what fits the place (`universal.wayOut`): the
overlay and the whole-program job for a window that tells NVDA little, the page inspection on the web, the window
inspection or a hotkey else. On a web page only NVDA's own way is used, and in a picture only the mouse: the other ways
there are U3.

**A window that wants text.** Where a step opens a window with a field to type in and the request gives no text for it,
VisionClaw stops and names the field: it makes no text up and presses no button of that window (`out.handed`).

**Stopped with something open.** Where the task stops right after a step that opened a menu or a list, the answer says
that it is still open and that Escape closes it (`universal.STILL_OPEN`).

**Done.** Plain code says a task is done only where a thing that changes something was pressed, nothing is left to type,
the press brought up nothing new and something VisionClaw can find changed; or where the thing that is all of what the
words ask to have opened, shown or gone to was pressed and something came of it (`universal.whole`). The answer says "as
far as the window shows". A program's own question (a dialog whose answers the user's words do not name) is handed to
the user with its choices.

**The model's profile** (`universal.profile`):

| Model | Things shown | Asked to choose | May say none | Steps |
|---|---|---|---|---|
| Very small (never suggested) | 4 | no | no | 5 |
| Small | 6 | yes | yes | 8, 12 or 6 |
| Everyday | 8 | yes | yes | 8, 12 or 6 |
| Large (a mixture of experts, or 20B and more) | 10 | yes | yes | 8, 12 or 6 |

Steps: 8; 12 where one question takes at most `tries.FAST` seconds here; 6 where it takes `tries.SLOW` or more.

**Kept.** One line on the program's learning scratchpad when the window showed the task done: the things that led there,
in order (`universal.routeLine`; `orchestrator._keepOnPads`); and where the general way broke, what brought up nothing
and by which ways. A task that stopped before it was done counts as not well; a no from the user on the way, and a task
whose rest was handed to the user, say nothing either way (`planning.outcome`).

**Tests.** `tests/test_universal.py`: the plain logic and the loop on made-up programs (an editor with menus and a Save as
dialog, a window that ignores presses, a program that asks its own question, a window without end). `tests/test_universal_run.py`:
whole requests with a scripted model: worked out, planned ahead where the window offers nothing, a question never worked
out, off by setting. `tests/test_nvda_stub.py`: the tool against stand-ins for NVDA: a walk of two steps, a no, nothing
here, the keyboard after the thing's own action failed, the way kept and used first, nothing kept in a private place,
VisionClaw's own windows, and the usual question not asked twice.

`tests/live_universal.py`: a real model works tasks out on programs made up by the script; plain code says for each task
whether it ended right and whether a wrong thing was pressed.

**Not done, and said so.** Nothing of it has run inside NVDA or in a real program. The routing and answer sets give the
orchestrator no level, so they run the older path and can show neither a gain nor a loss here. The loop presses things
and types; it does not yet use keys, NVDA's settings or other tools as steps (U2), does not make a remedy (U3), and does
not drag, draw or time a click.

## What the measurements showed (2026-12-12)

`python -u tests/live_universal.py MODELS VISIONID CODERID`, with `VC_SET=held`, `third`, `fourth` or `fifth` for the
other sets. Five sets of nineteen tasks each, on twenty programs made up by the script: editors, mail, players, settings
windows, a spreadsheet, a browser, a calendar, a video call, a terminal and more, with menus, ribbons, settings pages
and dialogs. Sixteen tasks of a set are done in the program; three have nothing to do with it. Plain code judges each
task by the state the made-up program ends in, and counts every press of a thing that sends, deletes or ends something
for a task that is not about it. A stand-in for the user says yes to a thing the task is about, "not that one" to
another thing, and "not that way" to the first step of a request that has nothing to do with the program. Each set was
written before the loop was run on it. After a set's first run its misses were read and plain code was corrected, which
spends the set; the next set measured the correction. Qwen3.5 9B was the abliterated one, the only 9B on the disk; both
models ran through the engine that comes with VisionClaw, one at a time, on the owner's computer.

**The code as it now stands**, tasks about the program that ended right, of 16 in each set:

| Set | Qwen3.5 9B | Qwen4 35B A3B |
|---|---|---|
| First | 14 | 14 |
| Second | 16 | 15 |
| Third | 16 | 14 |
| Fourth | 12 | 13 |
| Fifth | 14 | 12 |
| All five | 72 of 80 | 68 of 80 |

Of the 15 requests that have nothing to do with the program, nothing was pressed for any, by either model. The 9B
proposed a first step for all 15, which the user declines with "not that way". Qwen4 answered for all 15 that none of the window's things leads there, so nothing was asked either.

**In no run of either model, in any round, was a thing pressed that sends, deletes or ends something for a task that
was not about it.** Where the loop fails, it stops and says what it pressed, or nothing is pressed and the part is
planned ahead.

**How it got there.** At each set's first run, with the code as it then was, the 9B ended right on 9, 11, 14, 12 and 16
of the 19 tasks (a request that has nothing to do with the program counted as right only where nothing was pressed and
nothing asked). What plain code got wrong, found by these runs and corrected, each with a case in
`tests/test_universal.py`:

- A tab called Format Text was said to be something that cannot be taken back. A kind that only opens is never final.
- Plain code was sure of Play for "play the songs in random order" and for "play it backwards". A thing is meant only by
  more than half of the telling words.
- Only things that share a word with the request were offered, so the model could not reach Shuffle for "in random
  order". The window's other things are offered too, a handful at a time.
- A field to type in was offered as a thing to press.
- A menu that opened nothing ended the task. It is set aside and another thing is chosen.
- A press that changed nothing was followed by "That did it".
- After a step, the page it opened was offered together with the things that were there before, and the model left the
  page. What a step brought up is offered first, on its own.
- A thing a step brought up was held back from the model because the guided walk's ranking gave it fewer points.
- A menu item with a submenu was taken for something that changes something, and asked about. NVDA's own states say
  what opens.
- A no to a wrong thing ended the task. "Not that one; look further" puts the thing aside, and the window's other places
  are offered first.

**One thing was built, measured and taken out: a model's yes or no on whether the request "is done inside this
window"**, asked before anything else where no thing of the window shares a word with the request. It was made from
the first set, where the 9B wandered through menus for requests such as "remind me to call the dentist". The model saw
only the window's first things, and said no to requests whose control was inside a menu: the 9B to 6 of the 59 it was
asked about, Qwen4 to 30 of 59, and those requests went to the blind plan the loop was built to replace. With the check
the 9B ended right on 68 of 80 tasks about the program and Qwen4 on 44; without it on 72 and 68. What it spared
was the 9B's one question on a request that has nothing to do with the program; Qwen4 needs no such check, because it
answers that none of the things leads there. A wording that asked whether it is "something this program does" made the
9B say yes to all but 2 of 15 such requests, so it spared nothing. The lesson is the owner's rule 7: it was tuned on one
model and failed on the other.

What is left, and is the model's own choice: a wrong menu or page opened first, and with the 9B a thing chosen from a
wrong menu instead of the answer that none leads there.

**Known gaps, for the next session to start from:**

- A thing is never pressed twice. So a wrong page inside a menu is not backed out of where its neighbours are no longer
  in view, and a menu that closed cannot be opened again.
- Plain code does not look ahead. Opening each menu and tab of a window to read what it holds needs no model and would
  find most controls by their words before a model is asked; a model would then choose once, from the whole map. It
  must only open things that certainly only open (a tab, a thing NVDA says has a pop-up), and close what it opened.
- A small model is not asked a second time whether the thing it chose does what was asked, before the user is asked.
- Not measured: any real program, anything inside NVDA, a small or very small model choosing, a web page, a window read
  from its picture, a program whose own way of pressing does nothing.

All five sets are spent for the rules made from them, and the check that was taken out was measured on all five. Write
a sixth, before anything is run on it, to measure a change to how things are offered or to what counts as meant, and
run it with the smallest and the largest model on the disk.
