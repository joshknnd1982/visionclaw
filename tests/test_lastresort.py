# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The last-resort gate (claw/lastresort.py; docs/skillschain.md, Part 10, section 3): what the user's words ask of
native helpers, that no known request and no request of any other evaluation set reaches a helper, when the gate
opens, what a request's steps and the program's access notes say about the simpler ways, the skills marked as a last
resort, and the planner's tables. Plain Python; nothing is run.

  python tests/test_lastresort.py
"""
import datetime
import glob
import json
import os
import tempfile

import harness  # noqa: F401
from visionClaw.claw import accessnotes, lastresort, planner, skills

HERE = os.path.dirname(os.path.abspath(__file__))


def check(condition, message):
	if not condition:
		raise AssertionError(message)


class Step:
	def __init__(self, recipe, status="done", result="Done.", replaced=False):
		self.recipe, self.status, self.result, self.replaced = recipe, status, result, replaced


def texts(value, found):
	"""Every request-like text of an evaluation file."""
	if isinstance(value, dict):
		for key, inner in value.items():
			if key in ("request", "words", "part") and isinstance(inner, str):
				found.append(inner)
			else:
				texts(inner, found)
	elif isinstance(value, list):
		for inner in value:
			if isinstance(inner, str):
				found.append(inner)
			else:
				texts(inner, found)


def testWords():
	wants = {
		"use the native helper on this window": (lastresort.LOOK, "compare-views"),
		"run the msaa tree helper on this window": (lastresort.LOOK, "msaa-tree"),
		"look at this window with the uia tree helper": (lastresort.LOOK, "uia-tree"),
		"use the win controls helper on this dialog": (lastresort.LOOK, "win-controls"),
		"probe this window with the native helper, which accessibility interfaces does it answer": (lastresort.LOOK, "a11y-probe"),
		"run the c++ deep query on this program": (lastresort.LOOK, "compare-views"),
		"what native helpers do you have": (lastresort.INFO, ""),
		"list your c++ helpers": (lastresort.INFO, ""),
		"remove the uia tree helper": (lastresort.REMOVE, "uia-tree"),
		"write a native helper that lists the toolbar buttons of this window": (lastresort.BUILD, ""),
		"make a c++ helper for nvda that reads this grid": (lastresort.BUILD, ""),
	}
	for request, (job, helper) in wants.items():
		found = lastresort.wish(request)
		check(found and found["job"] == job, f"{request!r}: wanted {job}, got {found}")
		check(found["helper"] == helper, f"{request!r}: wanted the helper {helper!r}, got {found['helper']!r}")
	everything = lastresort.wish("remove all your native helpers")
	check(everything["job"] == lastresort.REMOVE and everything["all"], "all helpers are meant")
	back = lastresort.wish("turn the uia tree helper back on")
	check(back and back["job"] == lastresort.REMOVE and back["on"] and back["helper"] == "uia-tree", f"turned back on: {back}")
	# What names no native helper, or only asks about them, is no job: a helper is never started by an everyday word.
	for request in (
			"nvda says nothing in this window", "this program is completely inaccessible, help", "make this program accessible",
			"look at this window", "remove the helper for notepad", "list my helpers", "which helpers did you make for this program",
			"how do native helpers work", "what is a native helper", "why would i need a native helper", "are native helpers safe",
			"what's your last resort when a program won't talk", "what is msaa", "how do i compile a c++ program",
			"what's the native language of this page", "is this app native or a web app", "deep query this control",
			"write an add-on that beeps when a dialog opens", "remove grep", "use powershell to list the processes", ""):
		check(lastresort.wish(request) is None, f"{request!r} must be no helper job, got {lastresort.wish(request)}")
		check(not lastresort.asked(request), f"{request!r} asks for no helper")


def testNothingOlderIsTaken():
	"""No known request and no request of any evaluation set but the two written for helpers reaches a helper job."""
	found = []
	for path in glob.glob(os.path.join(HERE, "eval", "*.json")):
		name = os.path.basename(path)
		if name.startswith("results") or name.startswith("requests-native"):
			continue
		with open(path, encoding="utf-8") as f:
			texts(json.load(f), found)
	check(len(found) > 3000, f"only {len(found)} texts were read")
	taken = [text for text in found if lastresort.jobOf(text)]
	check(not taken, f"taken by a helper job: {taken[:5]}")
	# And the planner's first hint for them is no helper job either.
	natives = set(lastresort.JOBS)
	hinted = [text for text in found if planner.hint(text) in natives]
	check(not hinted, f"the planner sends these to a helper: {hinted[:5]}")


def testSets():
	"""The two sets written for helpers before the code: the development set whole, the held-out one by its number."""
	for name, least in (("requests-native", 54), ("requests-native2", 53)):
		with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
			data = json.load(f)
		right = sum(1 for item in data["requests"] if lastresort.jobOf(item["request"]) == item["native"])
		check(right >= least, f"{name}: {right} of {len(data['requests'])}, was {least}")
		for case in data["gate"]:
			opened, _why = lastresort.gate(case["words"], lastresort.Tried(case["tried"]))
			check(opened == case["open"], f"{name}, gate: {case['case']}")
		# What the planner's first hint says for a request that names a helper.
		for item in data["requests"]:
			if item["native"] and lastresort.jobOf(item["request"]) == item["native"]:
				check(planner.hint(item["request"]) == item["native"], f"the planner's hint for {item['request']!r}: {planner.hint(item['request'])}")
			if not item["native"]:
				check(planner.hint(item["request"]) not in lastresort.JOBS, f"the planner sends {item['request']!r} to a helper")


def testGate():
	check(lastresort.gate("use the native helper on this window")[0], "the user's own words open the gate")
	check(lastresort.gate("use the native helper on this window")[1] == lastresort.ASKED, "and the reason is that they asked")
	opened, why = lastresort.gate("this list still does not read")
	check(not opened and "not tried" in why, f"nothing tried: closed, and said why: {why}")
	for rung in lastresort.SIMPLER:
		check(lastresort.rungWords(rung) in why, f"the reason names rung {rung}")
	everything = {rung: lastresort.NOTHING for rung in lastresort.SIMPLER}
	check(lastresort.gate("this list still does not read", everything) == (True, lastresort.TRIED), "every rung tried: open")
	for rung in lastresort.SIMPLER:
		less = dict(everything)
		del less[rung]
		check(not lastresort.gate("x", less)[0], f"without rung {rung} the gate stays closed")
		helped = dict(everything)
		helped[rung] = lastresort.HELPED
		opened, why = lastresort.gate("x", helped)
		check(not opened and "helped" in why, f"rung {rung} helped: closed")
	# A skill of a lower rung opens where the rungs below it were tried.
	check(lastresort.gate("x", {1: lastresort.NOTHING, 2: lastresort.NOTHING}, rung=3)[0], "rung 3 after 1 and 2")
	check(not lastresort.gate("x", {1: lastresort.NOTHING}, rung=3)[0], "rung 3 not after 1 alone")
	check(not lastresort.gate("x", {}, rung=1)[0], "nothing is below rung 1")
	# What is not a rung or not a way it can have gone is left out.
	check(lastresort.Tried({"9": "nothing", "2": "perhaps", "x": "nothing", 3: lastresort.NOTHING}).record == {3: lastresort.NOTHING}, "only real rungs")
	check("last resort" in lastresort.closedText("Why.") and "use the native helper" in lastresort.closedText("Why."), "what a closed gate says")
	check("say: use the native helper on this window" in lastresort.offer("mixer") and "It asks you first" in lastresort.offer("mixer"), "the offer")


def testRungs():
	every = set()
	for rung, words, jobs in lastresort.RUNGS:
		check(words and jobs, f"rung {rung} has words and jobs")
		for job in jobs:
			check(job in planner.RECIPES, f"{job} of rung {rung} is a kind of request")
			check(job not in every, f"{job} is in two rungs")
			every.add(job)
	check(lastresort.SIMPLER == (1, 2, 3, 4, 5, 6) and lastresort.LAST == 7, "six simpler rungs, the helper is the seventh")
	check(lastresort.rungOf("check_access") == 3 and lastresort.rungOf("ps_look") == 5 and lastresort.rungOf("write_addon") == 6, "rungs of jobs")
	check(lastresort.rungOf("native_look") == 0 and lastresort.rungOf("open_thing") == 0, "what is no simpler way")
	for job in lastresort.JOBS:
		check(job in planner.RECIPES and job in planner._SURE and job in planner._NEEDS and job in planner._WHOLE, f"{job} in the planner's tables")
		check(planner._NEEDS[job]("open notepad") is None, f"{job} is offered for nothing that names no helper")
	check(planner._NEEDS["native_look"]("use the native helper on this window") is True, "offered where the words ask")
	for name, said, words in lastresort.HELPERS:
		check(said and words and lastresort.saidName(name) == said, f"{name} is said")


def testSteps():
	steps = [
		Step("check_access", "done", "The inspection found 3 buttons without a name."),
		Step("ps_look", "done", "I cannot find any controls in this window."),
		Step("write_addon", "failed", "The add-on could not be written."),
		Step("open_thing"), Step("describe", "done", "You said no, so nothing was looked at."),
		Step("name_button", "done", "Named.", replaced=True), Step("fix_access", "pending", "")]
	found = lastresort.fromSteps(steps, lambda step: "cannot find" not in step.result)
	check(found == [(3, "check_access", lastresort.HELPED), (5, "ps_look", lastresort.NOTHING), (6, "write_addon", lastresort.NOTHING)],
		f"what the steps say: {found}")
	check(lastresort.fromSteps([Step("check_access")]) == [(3, "check_access", lastresort.HELPED)], "a done step helped where nothing judges it")
	# A rung the user said no to was not tried, also where a step of it looked before the question (found inside NVDA on
	# 2026-11-25: "Do not make them" to a whole program's fixes, and the notes said they had helped; on the code before it,
	# the learning step counted as HELPED).
	declined = [Step("fix_program", "done", "VisionClaw learned the window Notepad."),
		Step("fix_program", "done", "You said no, so nothing was changed.")]
	check(lastresort.fromSteps(declined) == [], f"a declined rung is not tried: {lastresort.fromSteps(declined)}")


def testNotes():
	today = datetime.date(2026, 11, 21)
	lines = [
		("2026-11-01", "x.", {"rung": 1, "how": "nothing"}), ("2026-11-20", "x.", {"rung": 1, "how": "helped"}),
		("2026-11-10", "x.", {"rung": 2, "how": "nothing"}), ("2026-08-01", "x.", {"rung": 3, "how": "nothing"}),
		("2026-11-10", "x.", None), ("not a day", "x.", {"rung": 4, "how": "nothing"}), ("2026-11-10", "x.", {"rung": 9, "how": "nothing"})]
	check(lastresort.fromNotes(lines, today) == {1: "helped", 2: "nothing"}, f"the newest of a rung counts, an old line does not: {lastresort.fromNotes(lines, today)}")
	text, key = lastresort.noteLine(5, "ps_look", lastresort.NOTHING)
	check("did not help here" in text and key == {"rung": 5, "how": "nothing"}, "a line for the notes")
	# Through the real access notes, as a file: one line for each rung, the newer in place of the older.
	folder = tempfile.mkdtemp()
	notes = accessnotes.AccessNotes(folder)
	scope = {"app": "mixer"}
	for rung in lastresort.SIMPLER:
		text, key = lastresort.noteLine(rung, lastresort.RUNGS[rung - 1][2][0], lastresort.NOTHING)
		check(notes.keepTried(scope, rung, text, key), f"rung {rung} was written")
	check(len(notes.entries(scope, accessnotes.TRIED)) == 6, "six lines")
	check(lastresort.Tried(lastresort.fromNotes(notes.entries(scope, accessnotes.TRIED))).all(), "read back: every rung was tried")
	text, key = lastresort.noteLine(3, "fix_access", lastresort.HELPED)
	notes.keepTried(scope, 3, text, key)
	lines = notes.entries(scope, accessnotes.TRIED)
	check(len(lines) == 6, "still one line for each rung")
	check(not lastresort.Tried(lastresort.fromNotes(lines)).all(), "a rung that helped closes the gate again")
	with open(notes.path(scope), encoding="utf-8") as f:
		written = f.read()
	check("## Ways tried here" in written and "helped here" in written, "the user can read it in the file")
	# The other sections are as they were.
	notes.keepFound(scope, "No problems were found")
	check(len(notes.entries(scope, accessnotes.TRIED)) == 6 and len(notes.entries(scope, accessnotes.FOUND)) == 1, "sections apart")


def testSkills():
	lib = skills.Skills("", recipes=set(planner.RECIPES))
	last = [skill for skill in lib._load().values() if skill.lastResort]
	check(sorted(skill.slug for skill in last) == [
		"compare-views-for-nvda", "native-compile-iterate", "native-deep-query-nvda", "native-helper-last-resort", "native-helper-safety"],
		f"the five skills of the last resort: {[skill.slug for skill in last]}")
	for skill in last:
		check(skill.rung == 7, f"{skill.slug} is of rung 7")
		check(set(skill.uses) <= set(lastresort.JOBS), f"{skill.slug} is for helper jobs only: {skill.uses}")
	# Wherever skills are shown in groups, they are in a group of their own.
	for by in ("type", "app type", "window"):
		check(sorted(skill.slug for skill in lib.groups(by)[skills.LAST_RESORT]) == sorted(skill.slug for skill in last), f"their own group, by {by}")
		check(all(not skill.lastResort for key, found in lib.groups(by).items() if key != skills.LAST_RESORT for skill in found), "and in no other")
	# With nothing that opens the gate, no words start one, whatever they are.
	for request in ("use the native helper on this window", "write a c++ helper for this grid", "what is my last resort", "is this safe"):
		check(not [skill for skill in lib.choose(request) if skill.lastResort], f"chosen without the gate: {request!r}")
	# With the gate, only the user's own words for a helper start one.
	lib.lastResort = lambda skill, request, where: lastresort.opens(skill, request, None)
	check([skill for skill in lib.choose("use the native helper on this window") if skill.lastResort], "chosen where the words ask")
	check(not [skill for skill in lib.choose("what is my last resort when a program is not accessible") if skill.lastResort], "not by 'last resort' alone")
	# No known request and no evaluation request but those written for helpers chooses one, with the gate as the add-on has it.
	found = []
	for path in glob.glob(os.path.join(HERE, "eval", "*.json")):
		name = os.path.basename(path)
		if not name.startswith("results") and not name.startswith("requests-native"):
			with open(path, encoding="utf-8") as f:
				texts(json.load(f), found)
	chosen = [text for text in found if [skill for skill in lib.choose(text) if skill.lastResort]]
	check(not chosen, f"a last-resort skill was chosen for: {chosen[:5]}")
	# The planner offers a helper job to no model for these either (the jobs of skills that fit are offered: none fits).
	check(all(not (set(skill.uses) & set(lastresort.JOBS)) for text in found[:400] for skill in lib.choose(text)), "no helper job through a skill")


def main():
	testWords()
	testNothingOlderIsTaken()
	testSets()
	testGate()
	testRungs()
	testSteps()
	testNotes()
	testSkills()
	print("OK")


if __name__ == "__main__":
	main()
