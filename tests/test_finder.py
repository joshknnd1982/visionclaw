# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which of the user's own things a request means (claw/finder.py): programs, games, add-ons and commands found without their whole name, the same in every window that reads words, and nothing that was
asked of VisionClaw before taken for one of them. Plain Python."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_find  # noqa: E402
import harness  # noqa: E402
from visionClaw.claw import accessible, chatdo, cmdline, finder, goose, intent, planner  # noqa: E402


def wordings():
	"""Both sets, written before the code was; the held-out one had 33 of 35 at its first run on 2026-12-24 and is spent."""
	for request in eval_find.load():
		right, job, thing = eval_find.right(request)
		assert right, (request, job, thing)


def noModel():
	"""Found inside NVDA on 2026-12-24: "run it" right after "run my walking program" loaded a model for 12 seconds to say what "it" is. Plain code knows, and hands the user's words on as they are."""
	import types
	from visionClaw.claw import followups, orchestrator
	finder.setThings([finder.Thing("Step distance calculator", asked=["write a program in Python with a window that says how far I walk with a number of steps"])])
	goose.setState(True, goose.ASK_ME, ["Step distance calculator"])
	asked, task = [], types.SimpleNamespace(emit=lambda *what: None, setState=lambda *what: None, said="", request="", steps=[], answer="")
	last = followups.Last("run my walking program", "Your Step distance calculator program is running. The window in front is now: Step Distance Calculator.", 0.0)
	here = types.SimpleNamespace(last=last, clock=lambda: 20.0, _written=lambda llm, request, last, found=None: asked.append(request))
	follow = lambda request: orchestrator.Orchestrator._follow(here, None, task, request)  # noqa: E731
	finder.went(True)
	for request in ("run it", "run it again", "make it say the kilometers too", "make it an exe", "add a sound to it"):
		assert follow(request) == (request, "") and not asked, (request, asked)
	# Not about the program: understood as every other request that follows one.
	follow("click the second one")
	finder.went(False)
	follow("run it")
	assert asked == ["click the second one", "run it"], asked
	finder.setThings(())
	goose.setState(False)


def tested():
	"""A program of the user's tested, however they call it, the same in the Ask window and the chat; before 2026-12-24, 19:25, the chat took the last two for a new wish and Goose never heard what the test had found."""
	import live_orchestrator
	registry = live_orchestrator.makeRegistry(None, {})
	finder.setThings([finder.Thing("Step distance calculator", asked=["write a program in Python with a window that says how far I walk with a number of steps"])])
	goose.setState(True, goose.ASK_ME, ["Step distance calculator"])
	finder.went(True)
	for request, fix in (("test my walking program", False), ("check my walking program", False), ("test it", False), ("correct what the test found", True), ("correct what the test found in my walking program", True), ("fix the mistakes the test found in my walking program", True)):
		found = goose.wish(request)
		assert found["job"] == goose.TEST and bool(found["fix"]) == fix and (found["project"] == "Step distance calculator" or found.get("last")), (request, found)
		assert planner.hint(request) == goose.TEST and chatdo.route(request, registry=registry).recipe == goose.TEST, (request, chatdo.route(request, registry=registry))
	finder.went(False)
	assert goose.wish("test it") is None and goose.wish("test my microphone") is None
	finder.setThings(())
	goose.setState(False)


def everywhere():
	"""The Ask window and asking by voice (planner), the chat (chatdo) and the description window (intent) read the same words the same way."""
	import live_orchestrator
	registry = live_orchestrator.makeRegistry(None, {})
	jobs = {"run": goose.RUN, "change": goose.TASK, "compile": goose.TASK, "undo": goose.UNDO, "changes": goose.CHANGES, "publish": goose.PUBLISH, "again": cmdline.DO}
	for request in eval_find.load():
		if not request["job"]:
			continue
		wanted = "fix_addon" if "add-on" in str(request["thing"]) else jobs[request["job"]]
		finder.went(bool(request.get("just")))
		assert planner.hint(request["say"]) == wanted, ("Ask", request, planner.hint(request["say"]))
		if wanted in planner.RECIPES and wanted in planner.available(registry):
			assert planner.decided(request["say"], registry) == wanted, ("no model is asked", request)
			way = chatdo.route(request["say"], registry=registry)
			assert way.recipe == wanted, ("chat", request, way.kind, way.recipe, way.why)
		if wanted in intent.HANDED:
			assert intent.handsOn(request["say"]), ("description", request)
	finder.went(False)


def leftAlone():
	"""No request of any evaluation set goes to another job because these things are there, but for those that speak of one of them."""
	eval_find.load()
	there, things = [], finder._state["things"]
	sets = os.path.join(harness.ROOT, "tests", "eval")
	job = lambda text: (goose.jobOf(text), cmdline.jobOf(text), finder.addon(text) is not None)
	texts = set()
	for name in sorted(os.listdir(sets)):
		if name.endswith(".json") and not name.startswith(("results", "find-things", "attach-ways")):
			with open(os.path.join(sets, name), encoding="utf-8") as f:
				texts.update(_texts(json.load(f)))
	assert len(texts) > 3000
	for just in (False, True):
		finder.went(just)
		for text in sorted(texts):
			if len(text) > 400:
				continue
			finder.setThings(things)
			now = job(text)
			finder.setThings(())
			if now != job(text):
				there.append((just, text, now))
	finder.went(False)
	alone = [item for item in there if not item[0]]
	assert not [item for item in alone if not SPEAKS.search(item[1])], alone
	return there


# Requests of the older sets that speak of a thing with the very words of one of these: a dice game, the Garden, "run the program".
SPEAKS = re.compile(r"\bmy (?:garden|dice|bird|program)\b", re.IGNORECASE)


def _texts(found):
	if isinstance(found, str):
		yield found
	elif isinstance(found, dict):
		for value in found.values():
			yield from _texts(value)
	elif isinstance(found, list):
		for value in found:
			yield from _texts(value)


def choosing():
	"""Two things that fit equally well are both given, so that the user is asked; the newest of the same program is meant without a question."""
	finder.setThings([finder.Thing("Dice Race", asked=["write a race with dice"]), finder.Thing("Dice Poker", asked=["write a poker game with dice"]), finder.Thing("Garden"), finder.Thing("Garden 2")])
	goose.setState(True, goose.ASK_ME, ["Dice Race", "Dice Poker", "Garden", "Garden 2"])
	assert finder.several("run my dice program") == ("Dice Race", "Dice Poker") and set(goose.wish("run my dice program")["among"]) == {"Dice Race", "Dice Poker"}
	assert finder.several("run my poker program") == () and goose.wish("run my poker program")["project"] == "Dice Poker" and not goose.wish("run my poker program").get("among")
	assert finder.whole("run my gardening program") == "run my Garden 2 program", finder.whole("run my gardening program")
	# "It" is a program only right after one, and never where the words are about speech.
	assert finder.whole("run it") == "run it"
	finder.went(True, lambda: 0.0)
	assert not finder.just(lambda: finder.SOON + 1.0)
	finder.went(True)
	assert finder.whole("run it") == "run my Dice Race program" and finder.whole("make it louder") == "make it louder" and finder.whole("add a sound to it") == "add a sound to my Dice Race program"
	finder.went(False)
	# Goose is handed the user's own words; that they ask for accessibility alone is told from the whole name.
	asked = goose.unnamed("make my gardening program accessible")
	assert asked["what"] == "make my gardening program accessible" and asked["project"] == "Garden 2" and accessible.only(finder.whole(asked["what"]), "Garden 2") and not accessible.only(asked["what"], "Garden 2")
	finder.setThings(())
	goose.setState(False)


def stems():
	for one, other in (("walking", "walk"), ("walker", "walks"), ("running", "run"), ("calculator", "calculate"), ("watered", "watering"), ("plants", "plant"), ("announcer", "announces"), ("files", "file"), ("addresses", "address")):
		assert finder.stem(one) == finder.stem(other), (one, finder.stem(one), other, finder.stem(other))
	assert finder.stem("dice") != finder.stem("day") and finder.stem("step") != finder.stem("stone")


if __name__ == "__main__":
	for check in (stems, wordings, choosing, noModel, tested, everywhere, leftAlone):
		found = check()
		print(f"{check.__name__}: OK" + (f" ({len(found)} read as one of these things: {sorted({text for _just, text, _now in found})[:60]})" if found else ""))
	print("OK")
