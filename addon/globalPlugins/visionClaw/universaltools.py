# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - working a task out, on NVDA's side (claw/universal.py has the loop and its rules). The tool work_out
# is what a request gets that no job of VisionClaw's was made for: it looks at what the window in front offers
# (the web page as NVDA keeps it, the window as NVDA knows it, its picture where NVDA knows next to nothing: the
# same look as working through a task, guidetools.lookAt), takes one small step, looks again, and goes on.
# A thing is pressed the least risky way that works here: its own action, then the keyboard with the focus on it,
# then one click of the mouse in its middle. The way that worked where the first did not is kept for the program
# and the kind of thing (direct.AppWays, read back; never in a private place) and comes first the next time.
# Text is typed with the tools that already check before and after: type_text for a field of a window, once NVDA's
# focus is seen in it, and fill_field for a field of a web page. Only ever the user's own text.
# VisionClaw's own windows and NVDA's are never worked.

import time

import addonHandler
import config

from . import guidetools
from .claw import debuglog, policy, shopping, universal
from .claw import task as taskModule
from .claw.llm import LLM, LLMError
from .claw.tools import PASSED_ON, STATE, Result
from .vclog import log

addonHandler.initTranslation()

# The kinds of thing the keyboard checks or unchecks with Space; everything else is pressed with Enter.
_TOGGLED = ("check box", "radio button", "switch", "toggle button")
# Under which name the way that worked for a kind of thing is kept for a program (direct.AppWays).
WAY_KEY = "press:"


def _safe(fn, default=None):
	try:
		return fn()
	except Exception:
		return default


def look(task, onMain, screen):
	"""What is in front now, for the loop: the things, the window's title, the program, whether NVDA knows next to
	nothing of the window (things were read from its picture), and whether it is a web page."""
	things, title, program = guidetools.lookAt(task, onMain, screen)
	kinds = {thing.ref[0] for thing in things if thing.ref}
	return things, title, program, "picture" in kinds, "page" in kinds


def pressOne(task, plugin, onMain, thing, way):
	"""Press a thing one way. True where it was pressed; None where this way cannot be used for it: a thing of a web
	page has the page's own action, a thing read from a picture only the mouse, and a control whose own action fails
	or that does not take the focus is left to the next way."""
	from . import mousetools, nvdatools
	task.check()
	ref = thing.ref
	if ref[0] == "page":
		if way != universal.OWN:
			return None
		onMain(guidetools._pressOnPage, ref[1], ref[2])
		return True
	if ref[0] == "picture":
		if way != universal.MOUSE:
			return None
		onMain(nvdatools.Screen.click, ref[1], ref[2])
		return True
	obj = ref[1]
	if way == universal.OWN:
		try:
			onMain(lambda: obj.doAction())
		except Exception:
			return None
		return True
	if way == universal.KEYS:
		from keyboardHandler import KeyboardInputGesture
		from . import focustools
		if not focustools.focusOn(obj, onMain, task.cancel):
			return None
		onMain(KeyboardInputGesture.fromName("space" if thing.kind in _TOGGLED else "enter").send)
		return True
	place = _safe(lambda: onMain(lambda: obj.location))
	if not place or not getattr(place, "width", 0) or not getattr(place, "height", 0):
		return None
	with mousetools.directScope(plugin):
		onMain(mousetools.click, place.left + place.width // 2, place.top + place.height // 2)
	return True


def askThere(task, plugin, onMain, question, choices):
	"""One of the loop's own questions, and the check after it. Where the user is, is read from the running NVDA
	before the question (gototools.spot). After a yes, nothing is done until the window in front is the one the
	question was asked in and the focus has stayed on one control (claw/verify.py: Windows gives the window back its
	focus a moment after VisionClaw's question closes, and a key or a click in between lands wrong; found inside NVDA
	on 2026-11-25). Where another window is in front instead, universal.Away says both. A place that cannot be read
	is held against nothing."""
	from . import gototools
	from .claw import verify

	def place():
		return _safe(lambda: onMain(gototools.spot, False), {}) or {}

	before = place()
	choice = plugin.clawAsk(question, choices)
	if choice != 0 or not before:
		return choice
	end = time.monotonic() + verify.SETTLE_SECONDS
	now = place()
	while verify.moved(before, now) and time.monotonic() < end and not task.cancel.is_set():
		time.sleep(verify.LOOK_SECONDS)
		now = place()
	away = verify.moved(before, now)
	if away:
		debuglog.log("verify", away)
		raise universal.Away(away)
	start = since = time.monotonic()
	while time.monotonic() - start < verify.SETTLE_SECONDS and not task.cancel.is_set():
		time.sleep(verify.LOOK_SECONDS)
		again = place()
		if not verify.sameFocus(now, again):
			now, since = again, time.monotonic()
		elif time.monotonic() - since >= verify.STEADY_SECONDS:
			break
	return choice


def register(add, plugin, text, onMain, screen, registry):
	"""Add the tool. add and text are nvdatools' own; onMain runs a function on NVDA's main thread; registry is the
	registry the tool is added to, whose type_text and fill_field do the typing."""

	def private(task):
		from . import windowlearntools
		return bool(_safe(lambda: windowlearntools.privateReason(plugin, task), True))

	def knownWay(program, kind):
		return _safe(lambda: plugin.appWays.get(program, WAY_KEY + kind)) if program else None

	def learnWay(task, program, kind, way):
		"""The way that worked for a kind of thing in a program, kept as data and read back; never in a private place."""
		if not program or private(task):
			return
		_safe(lambda: plugin.appWays.set(program, WAY_KEY + kind, way))
		kept = _safe(lambda: plugin.appWays.kept(program, WAY_KEY + kind, way), False)
		debuglog.log("universal", f"In {program}, a {kind} is pressed by {way}: " + ("kept." if kept else "not kept."))

	def choose(task, goal, things, question):
		"""The model's choice among a few things plain code found, as an index, or None for none of them. One small
		form; a small model's choice is asked more than once by the engine's own voting (llm.LLM.json)."""
		schema = {
			"type": "object", "properties": {"thing": {"type": "integer", "enum": list(range(0, len(things) + 1))}},
			"required": ["thing"]}
		try:
			chosen = int(LLM(plugin.runtime, task).json(
				policy.LEAD, guidetools.CHOOSE_SYSTEM, question, schema, maxTokens=20).get("thing"))
		except (LLMError, TypeError, ValueError):
			return None
		return chosen - 1 if chosen >= 1 else None

	def granted(task, fn):
		"""Run a step of a task the user said yes to as a whole: the usual question before a change is not asked again
		while it runs (nvdatools.confirm). Questions that are always asked are asked as ever."""
		was = getattr(task, "workGrant", False)
		task.workGrant = True
		try:
			return fn()
		finally:
			task.workGrant = was

	def typeInto(task, thing, typed, goal):
		"""The user's own text typed into a field: (worked, sentence), or None where the user said no. A field for a
		card number, a security code or a password is never typed into."""
		if shopping.isSecret(thing.name):
			return False, shopping.SECRET_REFUSAL
		ref = thing.ref
		if ref[0] == "window":
			from . import focustools
			if not focustools.focusOn(ref[1], onMain, task.cancel):
				return False, f"NVDA's focus could not be put on {thing.said()}, so nothing was typed."
			worked, said = granted(task, lambda: registry.call(task, "type_text", {"text": typed, "asked": goal}))
		else:
			task.items = None
			worked, said = granted(task, lambda: registry.call(
				task, "fill_field", {"field": thing.name, "text": typed, "enter": "no", "asked": goal}))
		if worked and str(said).startswith("You said no"):
			return None
		return worked, str(said)

	def workOut(task, asked):
		goal = " ".join(str(asked or task.request).split())
		entry = _safe(lambda: plugin.runtime.entry(policy.LEAD)) or {}
		usual = _safe(lambda: plugin.runtime.pace.typical(plugin.runtime.paceKey(policy.LEAD)))
		prof = universal.profile(entry, usual)
		asking = universal.level(_safe(lambda: config.conf["visionClaw"]["workAsk"], universal.ASK_TASK))
		lines = guidetools.recalled(plugin, goal)
		guarded = set()

		def press(thing, way):
			# A button that buys, books or pays: what is to be paid is read out and asked about, always, once.
			if thing.name not in guarded:
				from . import shoptools
				if not shoptools.guardPurchase(plugin, onMain, thing.name):
					return False
				guarded.add(thing.name)
			return pressOne(task, plugin, onMain, thing, way)

		debuglog.log("universal", (
			f"Working out {goal!r}: asking {asking}; the model is shown {prof.offered} things, takes at most {prof.rounds} "
			f"steps, {'chooses' if prof.chooses else 'does not choose'}; {len(lines)} remembered lines."))
		# The first look, before anything is asked or pressed. Where it fails for a reason of VisionClaw's own (a fault,
		# not a stop), nothing was done: the fault is written to the log and the task is planned ahead, as it was
		# before there was a loop, so that a fault in looking never costs the user the request.
		try:
			first = [look(task, onMain, screen)]
		except Exception as e:
			if type(e).__name__ in PASSED_ON:
				raise
			debuglog.error("universal", "The first look at the window in front failed; the task is planned ahead instead", e)
			return Result(universal.NOTHING_HERE, {
				"universal": True, "nothing": True, "reached": None, "declined": False, "steps": [], "route": "",
				"broke": None, "handed": False, "asItWas": True})

		def lookNow():
			return first.pop() if first else look(task, onMain, screen)

		out = universal.work(
			goal, lookNow, press, lambda thing, typed: typeInto(task, thing, typed, goal),
			lambda goal, things, question: choose(task, goal, things, question),
			lambda question, choices: askThere(task, plugin, onMain, question, choices),
			lambda sentence: task.emit(taskModule.STEP, sentence), prof, asking, task.check,
			lambda: time.sleep(guidetools.SETTLE_SECONDS), lines, knownWay,
			lambda program, kind, way: learnWay(task, program, kind, way), guidetools.OWN_APPS)
		debuglog.log("universal", (
			f"Worked out {goal!r}: {len(out.steps)} steps, reached {out.reached}, nothing here {out.nothing}, "
			f"declined {out.declined}, broke {out.broke}."))
		data = {
			"universal": True, "nothing": out.nothing, "reached": out.reached, "declined": out.declined,
			"steps": out.steps, "route": out.route, "broke": out.broke, "handed": out.handed}
		if out.nothing:
			# Nothing was done or asked: everything is as it was, and another way may be planned.
			data["asItWas"] = True
		return Result(out.text or f"VisionClaw found nothing to do for this: {goal}.", data)

	add(universal.TOOL,
		"work a task out in the window in front where no other tool is made for it, one small step at a time: looks at "
		"what the window offers, presses one thing or types the user's own text, checks what that brought up, and goes "
		"on until it is done",
		workOut, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		changes=True, title="Working it out step by step", readback=STATE)
	log.debug("VisionClaw: the tool that works a task out is registered")
