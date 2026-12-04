# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Whole chains of skills from the request to the answer (claw/skillchain.py, claw/orchestrator.py; docs/skillschain.md,
Part 06), with stand-in tools that change nothing (tests/chainstandin.py) and a scripted model.

The three requests the owner named: a long request of several things, a PowerShell task with a tool missing, and a
settings change that is read back. Then every way links work together: a value handed on by plain code, a value a model
writes and plain code refuses, a guard that stops a link, a check that turns a result into a failure, the other way, a
link repeated for a list and bounded, a link that runs only if something was found, a no from the user, the overview
and its choices, stopping and carrying on, the chain's time, a place read again, and that a request with nothing to
chain runs exactly as before."""
import harness  # noqa: F401
import chainstandin as cs
from visionClaw.claw import skillchain
from visionClaw.claw import task as taskModule

passed = []


def check(condition, what):
	assert condition, what
	passed.append(what)


def chainOf(run):
	return getattr(run.task, "chain", None)


# --- 1. The owner's three requests ---

# 1a. A long request of several things: the steps are said before they happen, the user is asked to go ahead because
#     there are four, each step is counted in the user's own words, and every one is done.
run = cs.Run("open notepad, check the recycle bin, read the system tray, then open calculator")
task = run.task
check(task.state == taskModule.DONE and chainOf(run) is not None and len(chainOf(run).links) == 4, "a long request is worked as a chain")
question, choices = run.questions[0]
check(question.startswith(skillchain.OVERVIEW + " 4 steps") and choices == [skillchain.GO, skillchain.CHANGE, skillchain.NO],
	"the steps are said before they happen, with Go ahead, Change it and No")
for words in ("1. Open notepad (changes something, and asks you first).", "2. Check the recycle bin.", "3. Read the system tray.",
		"4. Open calculator", "The 2 steps that change something each ask you first."):
	assert words in question, (words, question)
check(run.steps() == ["Step 1 of 5: Open notepad.", "Step 2 of 5: Check the recycle bin.", "Step 3 of 5: Read the system tray.",
	"Step 4 of 5: Open calculator.", "Step 5 of 5: Telling you the result."], "one step is said for each link, in the user's words")
check(run.state["opened"] == ["notepad", "calculator"] and task.answer.startswith("Opened Notepad. The Recycle Bin holds 12 items"),
	"every link of the long request was done, in order")
# The plan is the plan as it was made: the same steps a request without a chain has, each only carrying its link.
check(run.statuses() == [("find_thing", "done"), ("open_thing", "done"), ("recycle_bin", "done"), ("read_place", "done"),
	("find_thing", "done"), ("open_thing", "done"), ("answer", "done")], "a compiled chain has the steps of the plan, unchanged")
# The work sheet had the chain in it.
check("## Chain" in task.sheet.text() and "A chain compiled from the request's own things." in task.sheet.text(),
	"the chain is written into the request's work sheet")

# 1b. A PowerShell task with a tool missing: what is closest is said, the download is asked about by the tool itself, and
#     with a no the job is still done with what is here; nothing is downloaded.
run = cs.Run("get grep and use it to find dentist in minutes.txt", toolAnswers=[False])
task = run.task
check(task.state == taskModule.DONE and chainOf(run).slug == "get-a-tool-and-use-it", "the request starts the chain for getting a tool")
check(run.state["ps"] == ["is grep on this computer", "use grep to find dentist in minutes.txt"],
	"each link is handed the tool's name and the user's own words by plain code")
check(run.state["asked"] == ["Download Microsoft Coreutils, which has grep? You asked: download grep"],
	"the download is asked about before anything is downloaded")
check("grep" not in {key for key, value in run.state.items() if value is True}, "a no downloads nothing")
for words in ("grep is not on this computer. The closest that is here is Select-String", "You said no, so nothing was downloaded",
		"grep is not on this computer, so VisionClaw's own search did it", "Ana goes to the dentist on Friday",
		"VisionClaw has not downloaded or installed any tool"):
	assert words in task.answer, (words, task.answer)
passed.append("with the tool missing and a no, the closest is said, the job is done with what is here, and that is said")
# With a yes the tool is downloaded and used, and the user hears how to remove it.
run = cs.Run("get grep and use it to find dentist in minutes.txt")
check(run.state.get("grep") is True and "grep found 1 line" in run.task.answer and "To remove it, say: remove coreutils." in run.task.answer,
	"with a yes the tool is downloaded, used, and the user hears how to remove it")

# 1c. A settings change that is read back: read as it is, changed after the tool's own question, read back, checked by
#     plain code against what was read before, and the user hears how to put it back.
run = cs.Run("turn off the typing echo and read it back to me")
task = run.task
check(chainOf(run).slug == "change-a-setting-safely" and task.state == taskModule.DONE, "the request starts the chain for a setting")
check(run.state["found"] == ["turn off the typing echo"] * 3, "every link is given the request without the chain's starting words")
check(run.state["settings"]["keyboard.speakTypedCharacters"] == "off" and len(run.state["asked"]) == 1,
	"the setting is changed after the tool's own question")
check(task.slots.has("old") and "Now: on" in task.slots.get("old"), "what was read before is handed on by plain code")
check(task.answer == ("keyboard.speakTypedCharacters was on and is now off. VisionClaw read the setting again afterwards, and it has "
	"changed. To put it back, say: undo that."), "the answer says what changed, that it was read back, and how to put it back")
check(not any("Answer the user" in user for _system, user in run.model.calls), "what was read back is said by plain code, not worded by a model")
check(run.said("Checked step 3: it did what it was for."), "the read-back is checked by plain code")
check(not run.questions, "a short chain is told, not asked about: only the changing step asks")
check(run.said(skillchain.OVERVIEW + " 3 steps, following the chain Change a setting safely", taskModule.STATE),
	"the steps of a short chain are said before they happen")
# The read-back shows that nothing changed: the check turns the result into a failure, and the user decides.
run = cs.Run("turn off the typing echo and read it back to me", answers=[0], stuck=True)
task = run.task
check(run.said("Checked step 3: What was read back is the same as before, so it did not change."),
	"a check turns a result into a failure")
check(run.questions and run.questions[0][0].startswith("This step did not work: Finding the setting.") and
	"This could not be confirmed: read the setting back. What was read back is the same as before, so it did not change." in task.answer
	and "has changed" not in task.answer, "the failed check is put to the user, and the answer says what the check found")
# A no to the change: the read-back is not needed, and that is said as what it is.
run = cs.Run("turn off the typing echo and read it back to me", toolAnswers=[False])
task = run.task
check(run.state["settings"]["keyboard.speakTypedCharacters"] == "on" and "You said no, so nothing was changed." in task.answer
	and "So this was not done: read the setting back." in task.answer and "undo that" not in task.answer,
	"after a no, the link that depends on the change is not done, and the answer says so")

# --- 2. A value handed on by plain code ---

run = cs.Run("search my documents for the word dentist and read me the lines around it")
task = run.task
check(run.state["ps"] == ["search my documents for the word dentist", "show the first lines of plan.txt"],
	"the file one link finds is put into the next link's words by plain code")
check(task.slots.slot("file").value == "plan.txt" and task.slots.slot("file").part, "the slot holds the first file named, marked as a part")
check(not any(system == skillchain.SLOT_SYSTEM for system, _user in run.model.calls), "no model was asked for the value")
check("The first 3 lines of plan.txt" in task.answer, "the second link read the file the first one found")
# A thing that leans on the one before it, in a chain compiled from the request.
LEANING = "Look through my folders for plan. Then tell me how big it is."
run = cs.Run(LEANING, model=cs.Scripted(parts=["Look through my folders for plan", "Tell me how big it is"], choices={
	"Look through my folders for plan": "files",
	"Tell me how big it is (this follows: Look through my folders for plan)": "ps_look"}))
task = run.task
check(chainOf(run) is not None and len(chainOf(run).links) == 2, "a thing that leans on the one before it makes a chain of two")
check(run.state["ps"][-1] == "Tell me how big plan.txt is", "it is said as the file the link before found, by plain code")
check(run.steps()[1] == "Step 2 of 3: Tell me how big it is.", "a step is said in the user's own words, without what was added for a model")
# One ability that answers all of it stays one job: no chain.
run = cs.Run("find the largest file in my downloads folder and tell me how big it is")
check(chainOf(run) is None and run.statuses() == [("ps_look", "done"), ("answer", "done")], "what one ability answers whole is no chain")
# "What time it is" points at nothing: no chain, nothing put into its words.
run = cs.Run("open notepad and tell me what time it is", model=cs.Scripted(parts=["Open notepad", "Tell me what time it is"]))
check(chainOf(run) is None, "it in what time it is points at nothing, so there is no chain")

# --- 3. A value a model writes, kept only where it stands in the result ---

COUNTED = """---
name: Count and say
when: count and say it
links:
- count: recipe ps_look; words which are the largest files in downloads; writes total:number
- say: recipe ps_look; words how big is the folder with {total} files; reads total; title say it
---
"""
folder = cs.folder({"count-and-say": COUNTED})
# The result names two numbers, so plain code cannot tell which is meant; the model writes one that is not there.
run = cs.Run("count and say it please", chainsFolder=folder, model=cs.Scripted(slots=["99", "99"]),
	largest="There are 14 files; the largest takes 80 MB.")
task = run.task
check(sum(1 for system, _user in run.model.calls if system == skillchain.SLOT_SYSTEM) == 2,
	"a model is asked for a value plain code cannot read, and once more after the link was run again")
check(not task.slots.has("total"), "a value whose number is not in the result is refused by plain code")
check("This was not done: say it. It needs total, which the step before it did not find." in task.answer,
	"the link that needs the value is not run, and the answer says why")
check(run.state["ps"] == ["which are the largest files in downloads"] * 2, "the link that should have found it was run once more")
# A value that is in the result is kept.
run = cs.Run("count and say it please", chainsFolder=folder, model=cs.Scripted(slots=["14"]),
	largest="There are 14 files; the largest takes 80 MB.")
check(run.task.slots.get("total") == 14 and run.state["ps"][-1] == "how big is the folder with 14 files",
	"a value that stands in the result is kept and handed on")
# One of the very smallest models is not asked.
run = cs.Run("count and say it please", chainsFolder=folder, model=cs.Scripted(small=True), largest="There are 14 files; the largest takes 80 MB.")
check(not any(system == skillchain.SLOT_SYSTEM for system, _user in run.model.calls), "a very small model is not asked for a value")

# --- 4. Guards ---

GUARDED = """---
name: Look only
when: look only at
guards: only looks
links:
- see: recipe recycle_bin; words check the recycle bin
- do: recipe type_text; words type hello; title type hello
---
"""
run = cs.Run("look only at my things", chainsFolder=cs.folder({"look-only": GUARDED}))
task = run.task
check(run.state.get("typed") is None and ("type_text", "skipped") in run.statuses(), "a guard stops a link before it runs")
check("This was not done: type hello. A rule of this chain forbids it: it would change something, and here nothing is to be changed."
	in task.answer and "The Recycle Bin holds 12 items" in task.answer, "the answer says what the guard stopped and why")
# A skill guards the links it guides: a made-up skill for typing that forbids secrets.
SECRET = """---
name: Typing with care
when: type
uses: type_text
guards: no secrets
type: text
---
Type exactly what was said.
"""
run = cs.Run("check the recycle bin, read the system tray, then type my password is hunter2!x",
	skillsFolder=cs.folder({"typing-with-care": SECRET}))
task = run.task
check(run.state.get("typed") is None and "The skill Typing with care forbids it" in task.answer,
	"a skill's guard stops the link it guides")
check("The Recycle Bin holds 12 items" in task.answer, "the links the guard does not touch are done")
run = cs.Run("check the recycle bin, read the system tray, then type dear Ann", skillsFolder=cs.folder({"typing-with-care": SECRET}))
check(run.state.get("typed") == ["Type dear Ann"], "a link that breaks no rule is done")

# --- 5. The other way ---

run = cs.Run("search my documents for the word dentist and read me the lines around it", **{"nothing found": True})
task = run.task
check(run.said("That did not answer it, so VisionClaw tries another way: look through your folders and files."),
	"a link that finds nothing is followed by its other way, and the user is told")
check(("find_files", "done") in run.statuses() and task.slots.get("file") == "plan.txt", "the other way handed on what it found")
check("No line in those files has it" not in task.answer and "2 files have it in their name" in task.answer,
	"what the first way found is not said once the other way answered")

# 5b. A link without an other way of its own that failed with everything as it was gets S1's other ways
#     (docs/PLAN-small-steps.md, S5; claw/tries.py): the other way takes the link's place with its slots and its check, so
#     the next link reads what it found; the user is not asked. Before S5 the user was asked and the next link was left out.
NO_FALLBACK = """---
name: Find and show
when: find it and show me the start
links:
- search: recipe ps_look; words find the files in my documents that mention dentist; title search your files for it; writes file:path; verify found
- read: recipe ps_look; words show the first lines of {file}; title read the beginning of the file that has it; reads file
---
"""
folder = cs.folder({"find-and-show": NO_FALLBACK})
run = cs.Run("find it and show me the start", chainsFolder=folder, **{"ps fails": "mention dentist",
	"ps error": "No file with that word was found."})
task = run.task
check(chainOf(run) is not None and chainOf(run).slug == "find-and-show", "the chain file started")
check(run.questions == [], "the user was not asked")
check(run.said("VisionClaw tries another way: look through your folders and files."), "another way is said before it is tried")
check(("find_files", "done") in run.statuses() and task.slots.get("file") == "plan.txt",
	"the other way took the link's place and handed on what it found")
check(run.state["ps"][-1] == "show the first lines of plan.txt" and "The first 3 lines of plan.txt" in task.answer,
	"the next link read the file the other way found")
check(task.ways.get("find the files in my documents that mention dentist") == ["ps_look", "files"], task.ways)
# A failure that does not say what was left: no other way; the user is asked, as before.
run = cs.Run("find it and show me the start", chainsFolder=folder, **{"ps fails": "mention dentist",
	"ps error": "Access is denied."})
check(len(run.questions) == 1 and ("find_files", "done") not in run.statuses(), "access denied is never tried another way")

# --- 6. A link repeated for a list, bounded ---

FAN = """---
name: Recycle the big ones
when: recycle the big ones
links:
- big: recipe ps_look; words which are the largest files in downloads; writes names:names
- each: recipe file_task; each names; words move the file {item} to the recycle bin
---
"""
many = "The largest files:\n" + "\n".join(f"{number}. file{number}.bin, {100 - number} MB, in Downloads" for number in range(1, 11))
run = cs.Run("recycle the big ones please", chainsFolder=cs.folder({"recycle-the-big-ones": FAN}), largest=many)
task = run.task
check(len(run.state["files"]) == skillchain.MAX_FAN == 8 and run.state["files"][0] == "move the file file1.bin to the recycle bin",
	"a link is repeated for each thing of a list, at most eight times")
check(run.said("There are 10 of them. VisionClaw does this for the first 8 and leaves the others; ask again for the rest."),
	"what was left out for the limit is said")
check(len(run.state["asked"]) == 8, "every one of them is asked about for itself")

# --- 7. A link that runs only if something was found; a link that asks ---

GATE = """---
name: Dupes then ask
when: dupes then ask
links:
- same: recipe ps_look; words find duplicate files in downloads; writes dupes:names
- big: recipe ps_look; words which are the largest files in downloads; if not dupes
- bin: recipe file_task; words move the file {dupes} to the recycle bin; if dupes; asks Move the first of them, {dupes}, to the Recycle Bin?
---
"""
folder = cs.folder({"dupes-then-ask": GATE})
run = cs.Run("dupes then ask me", chainsFolder=folder)
check(run.state["ps"] == ["find duplicate files in downloads"] and run.state["files"] == ["move the file a.txt to the recycle bin"],
	"a link runs only if what it depends on was found, and one that depends on nothing found is left out")
check(run.questions[0] == ("Move the first of them, a.txt, to the Recycle Bin?", ["Yes", "No"]), "a link's own question is put first")
run = cs.Run("dupes then ask me", chainsFolder=folder, answers=[1])
check(run.state.get("files") is None and "So this was not done" in run.task.answer, "a no to a link's question leaves the link out")

# --- 8. The overview's choices ---

LONG = "open notepad, check the recycle bin, read the system tray, then open calculator"
run = cs.Run(LONG, answers=[2])
check(run.task.state == taskModule.CANCELLED and run.task.steps[0].status == taskModule.PENDING and not run.state.get("opened"),
	"a no to the overview does nothing at all")
# Change it: step 4 is left out; then go ahead.
run = cs.Run(LONG, answers=[1, 3, 0])
task = run.task
check(run.questions[1][1][:4] == ["Leave out step 1: open notepad", "Leave out step 2: check the recycle bin",
	"Leave out step 3: read the system tray", "Leave out step 4: open calculator"], "Change it lists the steps to leave out")
check(run.state["opened"] == ["notepad"] and run.said("Left out: open calculator.") and len(chainOf(run).links) == 3,
	"the step the user left out is not done, and that is said")
check(run.questions[2][0].startswith(skillchain.OVERVIEW + " 3 steps"), "the steps are said again after a change")
# The user's choice: always asked where a chain changes something, or never asked.
run = cs.Run("turn off the typing echo and read it back to me", ask="always")
check(run.questions and run.questions[0][0].startswith(skillchain.OVERVIEW), "with the choice always, a short chain that changes something is asked about")
run = cs.Run(LONG, ask="never")
check(not run.questions and run.task.state == taskModule.DONE, "with the choice never, the steps are only said")

# --- 9. Stopping, and carrying on from the link that was not done ---

run = cs.Run()
stops = {"at": "read_place"}
real = run.registry.get("read_place").fn


def stopping(task, **form):
	if stops["at"]:
		stops["at"] = None
		task.stop()
		task.check()
	return real(task, **form)


run.registry.get("read_place").fn = stopping
run.answers = [0]
task = run.run(LONG)
check(task.state == taskModule.CANCELLED and run.state["opened"] == ["notepad"], "a chain can be stopped in the middle")
task = run.run("carry on")
check(task.state == taskModule.DONE and run.state["opened"] == ["notepad", "calculator"], "carry on goes on from the link that was not done")
check(run.said("Carrying on with \"" + LONG + "\" from step 3 of 5."), "the user is told from which step it goes on")
check(run.state["ran"].count("find_thing") == 2 and run.state["ran"].count("recycle_bin") == 1, "the links that were done are not run again")
check(len(run.questions) == 1, "the overview is not asked again when a chain is carried on")
# What the links had passed on is kept with the stopped chain.
run = cs.Run()
real = run.registry.get("ps_look").fn
stops = {"at": "first lines"}


def stoppingPs(task, **form):
	if stops["at"] and stops["at"] in form["asked"]:
		stops["at"] = None
		task.stop()
		task.check()
	return real(task, **form)


run.registry.get("ps_look").fn = stoppingPs
run.run("search my documents for the word dentist and read me the lines around it")
check(run.task.state == taskModule.CANCELLED, "the chain was stopped at its second link")
task = run.run("carry on")
check(task.state == taskModule.DONE and task.slots.get("file") == "plan.txt" and "The first 3 lines of plan.txt" in task.answer,
	"what the links had passed on is kept with a stopped chain")

# --- 10. The chain's time ---

run = cs.Run()
clock = {"now": 1000.0}
run.orch.clock = lambda: clock["now"]
real = run.registry.get("recycle_bin").fn


def slow(task, **form):
	clock["now"] += skillchain.CHAIN_SECONDS + 5
	return real(task, **form)


run.registry.get("recycle_bin").fn = slow
task = run.run(LONG)
check(task.state == taskModule.DONE and "VisionClaw stopped the chain after 15 minutes of work. What was not done: read the system tray; "
	"open calculator. Say carry on to go on with it." in task.answer and run.state["opened"] == ["notepad"],
	"a chain stops after its time, and says what was not done")
# The time it waits for the user's answers does not count.
run = cs.Run()
clock = {"now": 1000.0}
run.orch.clock = lambda: clock["now"]


def waits(run_, question, choices):
	clock["now"] += 3600
	return 0


run.answers = [waits]
task = run.run(LONG)
check(task.state == taskModule.DONE and run.state["opened"] == ["notepad", "calculator"], "the time a chain waits for the user is no time it works")

# --- 11. Each link has its own place, read again where a link moved the user ---

EDITOR = """---
name: Typing in an editor
when: type
uses: type_text
app type: text editor
type: text
---
In a text editor, say what was typed and where the cursor is.
"""
BROWSER = """---
name: Typing in a browser
when: type
uses: type_text
app type: browser
type: text
---
In a browser, say which field the text went into.
"""
places = {"now": {"app": "chrome", "appType": "browser", "appTypes": ("browser",)}}
run = cs.Run(skillsFolder=cs.folder({"typing-in-an-editor": EDITOR, "typing-in-a-browser": BROWSER}), here=lambda: places["now"])
real = run.registry.get("open_thing").fn


def opening(task, **form):
	places["now"] = {"app": "notepad", "appType": "text editor", "appTypes": ("text editor",)}
	return real(task, **form)


run.registry.get("open_thing").fn = opening
run.model.parts = ["Open notepad", "Check the recycle bin", "Type dear Ann"]
task = run.run("open notepad, check the recycle bin, then type dear Ann")
link = chainOf(run).links[2]
check([skill.slug for skill in link.skills] == ["typing-in-an-editor"],
	"a link that starts where an earlier link moved the user gets the skill made for that place")
check(link.where and link.where.get("app") == "notepad", "the link's place is the one read when it started")
check(task.steps[-2].guide.startswith("Follow the skill \"Typing in an editor\""), "the link's steps are given its own skill's sentences")

# --- 12. A named chain, and chains that cannot be run ---

run = cs.Run("run the chain find and read for the word roof in my documents")
check(chainOf(run).slug == "find-and-read" and run.state["ps"][0] == "for the word roof in my documents",
	"a chain is run by its name, with what follows its name")
run = cs.Run("run the chain polish my shoes")
check(run.task.state == taskModule.DONE and run.task.answer.startswith("VisionClaw has no chain called polish my shoes.")
	and not run.state["ran"], "a chain that is not there is said to be not there, and nothing is done")
run = cs.Run()
run.chains.setOn("find-and-read", False)
task = run.run("run the chain find and read for the word roof in my documents")
check("cannot be run: it is turned off" in task.answer and not run.state["ran"], "a chain that is turned off is not run")
task = run.run("search my documents for the word dentist and read me the lines around it")
check(chainOf(run) is None, "a chain that is turned off is not started by its words either")
run.chains.setOn("find-and-read", True)
# A chain that corrects VisionClaw's own code starts only where the user's own words ask for exactly that.
run = cs.Run("find the bug in your own code and fix it")
check(chainOf(run).slug == "fix-visionclaw-itself" and run.state.get("own fix") and "To take the correction out again, say: undo that." in run.task.answer,
	"the chain for VisionClaw's own bugs runs where the user's own words ask for it")
# A question about chains, and a chain to be made, start no chain.
run = cs.Run()
check(run.orch._fileChain(taskModule.Task("x"), "tell me what the chain find and read does", None) is None
	and run.orch._fileChain(taskModule.Task("x"), "how do I find and read a file", None) is None,
	"a question about a chain, and a how-question, start no chain")

# --- 13. A request with nothing to chain runs exactly as before ---

run = cs.Run("open notepad and type hello")
task = run.task
check(chainOf(run) is None and all(getattr(step, "link", None) is None for step in task.steps), "two things that need nothing of each other are no chain")
check(run.steps() == ["Step 1 of 4: Finding what to open.", "Step 2 of 4: Opening it.", "Step 3 of 4: Typing.",
	"Step 4 of 4: Telling you the result."] and not run.said(skillchain.OVERVIEW), "its steps are said as they always were")
run = cs.Run("check the recycle bin")
check(chainOf(run) is None and run.task.answer == "The Recycle Bin holds 12 items, 5 MB in all.", "one thing is no chain")
# Without chains (an orchestrator that was given none), a long request runs as before too.
run = cs.Run()
run.orch.chains = None
task = run.run(LONG)
check(chainOf(run) is None and not run.questions and run.state["opened"] == ["notepad", "calculator"], "without chains, a long request runs as it always did")

# --- 14. Nothing is cut, and nothing changes without its question ---

long = "check the recycle bin, read the system tray, then type " + " ".join(f"word{number}" for number in range(400))
run = cs.Run(long)
check(run.state["typed"][0].endswith("word399") and run.said("word399 (changes something", taskModule.STATE) and run.steps()[2].endswith("word399."),
	"a very long thing reaches its link, the overview and the step that is said, whole")
run = cs.Run("make this program usable for me, step by step")
check(chainOf(run).slug == "make-this-program-usable" and run.state["asked"] == ["Make 3 fixes for Space Trader as one add-on?"]
	and run.state.get("fixed"), "the chain for a whole program asks before its fixes are made")

# --- 15. One model for both jobs is never called two ---

for request in (LONG, "turn off the typing echo and read it back to me", "get grep and use it to find dentist in minutes.txt"):
	run = cs.Run(request, model=cs.Scripted(one=True))
	said = " ".join(logged for _t, _kind, logged in run.task.log) + " " + " ".join(question for question, _c in run.questions)
	for words in ("both models", "two models", "other model", "vision model", "coder model", "agree"):
		assert words not in said.lower(), (request, words)
passed.append("with one model for both jobs, nothing a chain says names two models")

# --- 16. A link is given the user's memories that are about its own words ---


class Memories:
	def recall(self, words, program):
		return ["You like your typing echo off."] if "echo" in words else []

	def helpWanted(self):
		return []


run = cs.Run()
run.orch.memories = Memories()
task = run.run("turn off the typing echo and read it back to me")
check("The user asked VisionClaw to remember:\n- You like your typing echo off." in task.steps[0].guide,
	"a link is given the memories that are about its own words")

# --- 17. The other built-in chains, each from start to end ---

for request, slug, tools_ in (
		("find out why nvda did that", "why-did-nvda-do-that", ["nvda_log", "about_focus", "nvda_info"]),
		("write an add-on that says the time when I press nvda shift t, and check that it works", "write-an-add-on-with-checks",
			["create_addon", "list_helpers"]),
		("my add-on stopped working, find the error and fix it", "fix-a-coded-add-on", ["nvda_log", "list_helpers", "repair_addon"]),
		("open notepad and make sure it really opened", "open-or-close-and-confirm", ["find_thing", "open_thing", "list_windows", "focus_info"]),
		("tidy up my downloads folder with me", "tidy-a-folder", ["ps_look", "ps_look", "ps_look"])):
	run = cs.Run(request)
	assert run.task.state == taskModule.DONE and chainOf(run).slug == slug, (request, run.task.state, chainOf(run))
	assert run.state["ran"] == tools_, (request, run.state["ran"])
	assert "could not be done" not in run.task.answer, (request, run.task.answer)
passed.append("the other built-in chains run from start to end")
run = cs.Run("write an add-on that says the time when I press nvda shift t, and check that it works")
check(run.state["addons"] == ["write an add-on that says the time when I press nvda shift t"], "the add-on's writer is given the request without the words for the check")
# The window that should be open is not: the check says so.
run = cs.Run("open notepad and make sure it really opened", answers=[0], **{"opens nothing": True})
check(run.said("Checked step 1: A window of notepad is not open.") and
	"This could not be confirmed: open notepad. A window of notepad is not open." in run.task.answer,
	"the check after opening reads the open windows, and the answer says what it found")
run = cs.Run("close settings and make sure it closed")
check(chainOf(run).slug == "open-or-close-and-confirm" and chainOf(run).links[0].recipe == "window"
	and not any(window["title"] == "Settings" for window in run.state["windows"]), "the same chain closes a window where the words say close")

# --- A chain is a job on the board of what VisionClaw is busy with (2026-11-24, CLAUDE.md "When VisionClaw takes long") ---
# While it runs, the status updates and NVDA+Alt+P say which chain and which step; the request's own job is paused so that
# nothing is said twice, and goes on afterwards; the chain's job is ended however the chain ends.
from visionClaw.claw import busy  # noqa: E402


class Board:
	def __init__(self):
		self.events, self.jobs = [], []

	def begin(self, doing, activity="", cancel=None, doneText=""):
		job = busy.Board().begin(doing, activity, cancel)
		job.pause = lambda job=job: self.events.append(("pause", job.doing))
		job.resume = lambda job=job: self.events.append(("resume", job.doing))
		self.events.append(("begin", doing, job.activity()))
		self.jobs.append(job)
		return job

	def end(self, job, said=True):
		self.events.append(("end", job.doing))


for request, stopped in (("open notepad, check the recycle bin, read the system tray, then open calculator", False),
		("search my documents for the word dentist and read me the lines around it", True)):
	run = cs.Run()
	board = Board()
	run.orch.board = board
	task = taskModule.Task(request)
	task.statusJob = board.begin(busy.REQUEST, task.statusText, cancel=task.cancel)
	if stopped:
		run.answers = [lambda run_, question, choices: task.cancel.set() or 0]
	run.orch.run(task)
	began = [event for event in board.events if event[0] == "begin" and event[1].startswith("working through the chain")]
	check(len(began) == 1, (request, board.events))
	doing = began[0][1]
	check(board.events.index(("pause", busy.REQUEST)) > board.events.index(began[0]) and ("end", doing) in board.events
		and board.events.index(("resume", busy.REQUEST)) > board.events.index(("end", doing)),
		"a chain's job is begun, the request's paused while it runs, and resumed after the chain's job ended, however it ended")
run = cs.Run()
board = Board()
run.orch.board = board
run.orch.run(taskModule.Task("what time is it"))
check(not any(event[0] == "begin" and event[1].startswith("working through the chain") for event in board.events),
	"a request with nothing to chain begins no chain's job")

print(f"{len(passed)} checks passed.")
print("OK")
