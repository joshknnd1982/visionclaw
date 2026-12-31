# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the tools for making a website, a program's window or one control usable for good:
#   check_access   a deep inspection, and the report of what stands in the way and what can be fixed
#   fix_access     makes the fixes for the problems found, as one add-on per website or program
#   add_fix        one fix the user asks for in words: a key that presses or reads something, keys that move
#                  between items, a name for a control, or being told when something changes
#   addon_info     what an add-on installed in this NVDA is, what its commands are, and what its help says
# The inspection also works out how a sighted person works each control: from NVDA's facts where they say
# it, and for the controls whose kind NVDA cannot tell by asking both models, the vision model about the
# control's picture and the coder model about a deep query of it. From that it chooses the fix. When one model
# does both jobs it is asked both questions, and the report says "the model", never "both models".
# Code inspects, decides what is a problem, and puts the add-on together from fixed, tested parts. The models
# choose what the user means and name icons from their pictures; they never write this add-on's code.
# The functions run on the task's worker thread; everything that touches NVDA is passed to NVDA's main thread.

import html
import os
import re
import sys
import time
import types

import addonHandler
import api
import config
import inputCore
from .vclog import log

from . import controlkeys, deepquery, fixruntime, hardtools, mousetools, nvdainfo, ocr
from .claw import accessnotes, debuglog, hardcase, host
from .claw import addons as addonsModule
from .claw import audit, direct, dragcontrol, fixes, helpfiles, lookup, match, microaddons, pointer, policy, prompts, scrolling
from .claw import verify, web, working
from .claw.catalog import CODER, VISION
from .claw.fixmatch import hostOf, labelOf, matches, nodeFromObject, plainText
from .claw.llm import LLM, MEDIUM, LLMError, uncut
from .claw.tools import FILE, VERBATIM, WORDS, ToolError
from .engine import prepareImage
from .nvdatools import UserSaidNo, _safe, onMain

addonHandler.initTranslation()

# A long page is read a stretch at a time, so NVDA stays responsive and the task can be stopped in between.
PAGE_CHUNK = 60000
MAX_PAGE_NODES = 8000
MAX_WINDOW_NODES = 1500
WINDOW_SECONDS = 8
SLICE_SECONDS = 0.12
# How long to wait before the second look that shows what changes by itself.
CHANGE_WAIT_SECONDS = 2.5
MAX_NAMES_BY_LOOKING = 8
# After fixes are made, the same page or window is read again (afterFix): once at once, and once more after this many
# seconds where a name did not show yet; then at most MAX_OTHER_RULES other facts of the code are tried for names that
# did not take, each asked about and read again. First numbers, not measured inside NVDA.
RECHECK_SECONDS = 1.0
MAX_OTHER_RULES = 3
# How long a number the user heard in a report still means that report's problem.
HEARD_SECONDS = 1800
_KIND_OF = {"press": fixes.PRESS, "read": fixes.READ, "move": fixes.JUMP, "name": fixes.NAME, "announce": fixes.WATCH}
_THIS = re.compile(r"\b(this|that|focused|current|it)\b", re.IGNORECASE)
# The user's own words say that the control with the focus is meant.
_FOCUSED = re.compile(
	r"\b(focused|this|current|that)\s+(button|control|link|field|icon|item|image|checkbox|slider|tab|one)\b", re.IGNORECASE)
_ADDON_PARTS = (
	("globalPlugins", "commands that work everywhere"), ("appModules", "support for these programs"),
	("synthDrivers", "speech synthesizers"), ("brailleDisplayDrivers", "braille display drivers"),
	("visionEnhancementProviders", "vision helpers"),
)


targetOf, depthOf, kindOf = audit.targetOf, audit.depthOf, audit.kindOf


class Inspection:
	"""What one inspection found. kind: "page" or "window". nodes: the controls. where: the page (NVDA's
	browse mode document) or the window."""

	def __init__(self, kind, scope, nodes, where, report, title, focus):
		self.kind, self.scope, self.nodes, self.where = kind, scope, nodes, where
		self.report, self.title, self.focus = report, title, focus
		self.extra = ""
		self.deep = False


def _situation():
	"""Where the user is. Main thread."""
	focus = api.getFocusObject()
	window = api.getForegroundObject()
	document = getattr(focus, "treeInterceptor", None)
	if document is not None and not (_safe(lambda: fixruntime.isPage(document)) and getattr(document, "isReady", True)):
		document = None
	# A store app is named after itself, not after Windows' frame around it (claw/verify.programOf, 2026-11-25).
	app = verify.programOf(_safe(lambda: window.appModule.appName), _safe(lambda: focus.appModule.appName)) or (
		_safe(lambda: focus.appModule.appName) or "")
	title = _safe(lambda: document.rootNVDAObject.name) if document is not None else _safe(lambda: window.name)
	return focus, window, document, app, " ".join(str(title or "").split())


def _pageNodes(task, document):
	"""Every control of a page, read a stretch at a time."""
	first, last = onMain(fixruntime.pageRange, document)
	chunks, at, count = [], first, 0
	while at < last and count < MAX_PAGE_NODES:
		task.check()
		stop = min(last, at + PAGE_CHUNK)
		found = onMain(fixruntime.pageChunk, document, at, stop)
		chunks.append(found)
		count += len(found)
		at = stop
	return audit.joinChunks(chunks)


def _windowNodes(task, root):
	"""Every control NVDA knows in a window, gathered in short turns on NVDA's main thread."""
	walker = fixruntime.windowNodes(root, limit=MAX_WINDOW_NODES, seconds=3600)
	nodes = []

	def turn():
		end = time.monotonic() + SLICE_SECONDS
		for node in walker:
			nodes.append(node)
			if time.monotonic() > end:
				return False
		return True

	deadline = time.monotonic() + WINDOW_SECONDS
	while not onMain(turn) and time.monotonic() < deadline:
		task.check()
	return nodes


def namesNow(task):
	"""audit.nameless of the window in front, as NVDA knows it now. Only reads."""
	_focus, window, _document, _app, _title = onMain(_situation)
	return audit.nameless(_windowNodes(task, window))


def _drawn(plugin, box):
	"""The lines of text in a picture of the page or window, for finding text NVDA cannot read."""
	if not config.conf["visionClaw"]["useOcr"] or box is None:
		return []
	try:
		lines = ocr.recognize(plugin._grab(box))
	except Exception:
		log.debugWarning("VisionClaw: the picture could not be read for the inspection", exc_info=True)
		return []
	return [line for line in ocr.rowsText(lines).splitlines() if line.strip()]


def _visual(plugin, task, box):
	"""What a window's picture shows that is worked with the mouse: the scrollbars, found by plain code from
	their look on a screen of any size and scaling, and what the vision model names when asked. Returns
	(scrollbars in words, the vision model's answer or "")."""
	if box is None:
		return [], ""
	try:
		picture = plugin._grab(box)
	except Exception:
		log.debugWarning("VisionClaw: no picture of the window for the inspection", exc_info=True)
		return [], ""
	scale = onMain(mousetools.scaleAt, (box[0] + box[2]) // 2, (box[1] + box[3]) // 2)
	bars = [scrolling.barText(bar) for bar in _safe(lambda: scrolling.scrollbars(picture, scale), [])]
	seen = ""
	try:
		answer = plugin.runtime.describe(
			prepareImage(picture, config.conf["visionClaw"]["detailSize"]),
			"Look at this picture of a window. Does it show sliders, scrollbars, switches, colour pickers, drawing "
			"areas or other things that are worked by dragging or clicking with the mouse? Name each in a few "
			"words with where it is in the window, in one sentence. If there are none, answer only: none.",
			90, cancel=task.cancel)
		answer = " ".join(str(answer or "").split())
		if answer and not re.match(r"^(none|no)\b[.!]?$", answer.lower()):
			seen = uncut(answer)
	except Exception:
		task.check()
		log.debugWarning("VisionClaw: the vision model could not look at the window", exc_info=True)
	return bars, seen


def _boxOf(obj):
	"""The place of a control on the screen, or None if it is not showing. Main thread."""
	if obj is None or _safe(lambda: obj.hasIrrelevantLocation, True):
		return None
	place = _safe(lambda: obj.location)
	if not place or place.width < 8 or place.height < 8:
		return None
	return (place.left, place.top, place.left + place.width, place.top + place.height)


def _controlOf(inspection, node):
	"""NVDA's own object for a control of the inspection. Main thread."""
	if node.get("obj") is not None:
		return node["obj"]
	key = node.get("key")
	if key is None or inspection.kind != "page":
		return None
	return _safe(lambda: inspection.where.getNVDAObjectFromIdentifier(int(key[0]), int(key[1])))


def _focusedNode(inspection):
	"""The control of the inspection that has the focus, or None. Main thread."""
	focus = api.getFocusObject()
	if inspection.kind == "page":
		ident = _safe(lambda: inspection.where.getIdentifierFromNVDAObject(focus))
		if not ident:
			return None
		for node in inspection.nodes:
			key = node.get("key")
			if key is not None and (int(key[0]), int(key[1])) == (int(ident[0]), int(ident[1])):
				return node
		return None
	for node in inspection.nodes:
		if node.get("obj") == focus:
			return node
	return nodeFromObject(focus)


def controlText(inspection):
	"""What NVDA knows about the focused control, and what can be done for it, in plain sentences. Main thread."""
	focus = api.getFocusObject()
	role = _safe(lambda: focus.role.displayString) or "control"
	name = " ".join(str(_safe(lambda: focus.name) or "").split())
	lines = [f"The focused control is a {role}" + (f" called {name}." if name else " with no name, so NVDA only says what kind it is.")]
	value = _safe(lambda: focus.value)
	if value:
		lines.append(f"Its value is {uncut(str(value))}.")
	described = _safe(lambda: focus.description)
	if described:
		lines.append(f"Its description is {uncut(str(described))}.")
	states = sorted(_safe(lambda s=state: s.displayString) or "" for state in (_safe(lambda: focus.states) or ()))
	if any(states):
		lines.append("NVDA reports it as: " + ", ".join(s for s in states if s) + ".")
	shortcut = _safe(lambda: focus.keyboardShortcut)
	if shortcut:
		lines.append(f"Its own shortcut key is {shortcut}.")
	node = _focusedNode(inspection)
	rule = audit.signature(node) if node is not None else None
	if rule is None:
		lines.append(
			"Nothing fixed in the code of the page or program tells it apart from other controls, so an add-on "
			"cannot name it or watch it reliably. A key can still press it if it has a name.")
	else:
		same = sum(matches(rule, other) for other in inspection.nodes) or 1
		lines.append(
			"It can be found again on a later visit" + (f", together with {same - 1} controls like it." if same > 1 else ".")
			+ " So VisionClaw can give it a name, make a key that presses or reads it, or tell you when it changes.")
	return " ".join(lines)


def _wayFromPicture(plugin, llm, image):
	"""How the control in the middle of a picture is worked, as the model that sees says. One question for every model:
	two smaller ones made the smallest models worse (claw/working.py)."""
	return working.wayFrom(llm.json(
		VISION, working.VISION_SYSTEM, "How does a person work the control in the middle of this picture with a mouse?",
		working.JUDGE_SCHEMA, maxTokens=30, image=prepareImage(image, 448)))


def _wayFromFacts(plugin, llm, facts):
	"""How a control is worked, as the coder model makes it out from what is reported about it."""
	return working.wayFrom(llm.json(
		CODER, working.CODER_SYSTEM, "What is reported about the control:\n" + working.factsText(facts),
		working.JUDGE_SCHEMA, maxTokens=30))


def _calling(node):
	"""What to call a control when talking about it."""
	name = uncut(labelOf(node))
	return name or f"a {str(node.get('role') or 'control').lower()} without a name"


def judge(plugin, task, place, node=None, obj=None):
	"""How a sighted person works one control whose kind NVDA cannot tell. The vision model is shown its picture,
	the coder model is given what a deep query found, and their answers are settled. Returns a dictionary:
	way, sure (they agree), by (who said so), facts, focusable."""
	if obj is None:
		obj = onMain(lambda: _controlOf(place, node))
	if obj is not None:
		facts = onMain(deepquery.facts, obj)
	else:
		states = list(node.get("states") or ())
		facts = {"role": node.get("role") or "", "name": labelOf(node), "states": states, "focusable": "FOCUSABLE" in states}
	# What a deep query says outright needs no model.
	known = working.byFacts(facts)
	if known is not None:
		return {"way": known, "sure": True, "by": "what Windows reports about it", "facts": facts,
			"focusable": bool(facts.get("focusable"))}
	llm = LLM(plugin.runtime, task)
	seen = thought = None
	box = facts.get("box")
	if box is not None:
		try:
			image = plugin._grab((box[0] - 12, box[1] - 12, box[2] + 12, box[3] + 12))
			seen = _wayFromPicture(plugin, llm, image)
		except Exception:
			task.check()
			log.debugWarning("VisionClaw: the vision model could not judge a control", exc_info=True)
	try:
		# A bare window gives the coder model nothing to reason from; then it is not asked.
		thought = None if not working.telling(facts) else _wayFromFacts(plugin, llm, facts)
	except Exception:
		task.check()
		log.debugWarning("VisionClaw: the coder model could not judge a control", exc_info=True)
	one = policy.isOneModel(plugin.runtime)
	way, sure, by = working.settle(seen, thought, one)
	calling = facts.get('name') or 'a control without a name'
	if one:
		task.emit("talk", f"How {calling} is worked: from its picture the model says {seen or 'nothing'}, "
			f"from what is reported about it the model says {thought or 'nothing'}.")
	else:
		task.emit("talk", f"How {calling} is worked: the vision model says "
			f"{seen or 'nothing'}, the coder model says {thought or 'nothing'}.")
	return {"way": way, "sure": sure, "by": by, "facts": facts, "focusable": bool(facts.get("focusable")),
		"seen": seen, "thought": thought, "telling": working.telling(facts)}


def accessNotes(plugin):
	"""What VisionClaw found about stubborn programs and websites, one Markdown file each (claw/accessnotes.py)."""
	notes = getattr(plugin, "_accessNotes", None)
	if notes is None:
		notes = plugin._accessNotes = accessnotes.AccessNotes(os.path.join(plugin.dataDir, accessnotes.FOLDER))
	return notes


def _hardJudge(plugin, task, hard):
	"""Put the controls whose way the picture and the facts did not settle to the model for hard cases, after asking.
	hard: [(node, verdict)]; a verdict it settles is changed in place. Returns a sentence for the report, or ""."""
	why = hardcase.JUDGE.format(count=len(hard))

	def work():
		llm = LLM(plugin.runtime, task)
		for node, verdict in hard:
			task.check()
			try:
				answer = working.wayFrom(llm.json(
					CODER, working.CODER_SYSTEM, "What is reported about the control:\n" + working.factsText(verdict["facts"]),
					working.JUDGE_SCHEMA, maxTokens=30, reasoning=MEDIUM))
			except LLMError:
				task.check()
				log.debugWarning("VisionClaw: the model for hard cases could not judge a control", exc_info=True)
				continue
			way, sure = hardcase.settles(verdict.get("seen"), verdict.get("thought"), answer)
			task.emit("talk", f"How {_calling(node)} is worked: the model for hard cases says {answer or 'nothing'}.")
			if way:
				verdict.update(way=way, sure=sure, settled=sure, by=(
					"the model for hard cases, agreeing with one of the answers before" if sure else "the model for hard cases"))
		return ""

	used, said = hardtools.attempt(plugin, task, why, work)
	return "" if used else said


def _controlFor(plugin, place, node, way, site):
	"""A dragged control of the inspection as something the arrow keys can take hold of, or None when it is
	not showing."""
	def located():
		obj = _controlOf(place, node)
		return obj, _boxOf(obj), plugin.controlKeys._box()
	obj, box, window = onMain(located)
	if box is None:
		return None
	rule = audit.signature(node)
	kind = "dial" if way == working.AROUND else "slider" if way in (working.UPDOWN, working.SIDEWAYS) else "control"
	control = controlkeys.newControl(
		labelOf(node), kind, ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), window,
		max(4, min(box[2] - box[0], box[3] - box[1]) * 7 // 20), find={"rule": rule} if rule else None, site=site)
	control["way"] = way
	if way in _KEY_ACTIONS:
		control["action"] = _KEY_ACTIONS[way]
	return control


# The ways a hotkey of VisionClaw's own does instead of the arrow keys: it rests the pointer on the control and
# says what appears, or it holds the mouse button down on it until it is pressed again.
_KEY_ACTIONS = {working.HOVER: pointer.HOVER, working.HOLD: pointer.HOLD}
_SPECIAL_WORDS = {
	working.HOVER: "by resting the mouse pointer on it, without a click",
	working.HOLD: "by holding the mouse button down on it",
	working.GESTURE: "by swiping across it or drawing on it",
	working.TIMED: "by clicking it at the right moment",
	working.PAD: "by dragging it in any direction",
	working.TOUCH: "by touching it with two or more fingers",
	working.PRESSURE: "by pressing on it harder or lighter",
	working.AIM: "by moving the mouse itself, with no pointer to put on anything",
}


def _keyText(control, key):
	"""What a hotkey made for a control does, in a few words."""
	what = control["name"] or f"a {control['kind']} without a name"
	action = control.get("action")
	if action == pointer.HOVER:
		return f"{key} rests the mouse pointer on {what} and says what appears"
	if action == pointer.HOLD:
		return f"{key} holds the mouse button down on {what} until you press it again"
	return f"{key} for {what}"


def _pictured(plugin, task, window):
	"""In a window that is one picture to NVDA: the icons found in it that the vision model says are dragged or
	turned, as controls the arrow keys can take hold of."""
	found = []
	try:
		result = plugin.clawScreen.items()
	except Exception:
		task.check()
		log.debugWarning("VisionClaw: the window's picture could not be listed for the inspection", exc_info=True)
		return found, 0
	if getattr(result, "web", False):
		return found, 0
	llm = LLM(plugin.runtime, task)
	icons = [index for index, item in enumerate(result.items) if item.get("kind") == "icon"]
	info = result.imageInfo
	for index in icons[:working.MAX_JUDGED]:
		task.check()
		item = result.items[index]
		left, top, right, bottom = item["box"]
		box = (info.convertXToScreen(left) - 12, info.convertYToScreen(top) - 12, info.convertXToScreen(right) + 12, info.convertYToScreen(bottom) + 12)
		try:
			way = _wayFromPicture(plugin, llm, plugin._grab(box))
		except Exception:
			task.check()
			continue
		name = item.get("plain") or item.get("name") or item["text"]
		task.emit("talk", f"How {name} is worked, from its picture: the "
			f"{policy.roleName(VISION, policy.isOneModel(plugin.runtime))} says {way or 'nothing'}.")
		if way in working.TURNED or way in working.SPECIAL:
			x, y, radius = dragcontrol.handleOf(result.items, index)
			control = controlkeys.newControl(
				name, "dial" if way == working.AROUND else "slider" if way in working.TURNED else "control",
				(info.convertXToScreen(x), info.convertYToScreen(y)), window, radius or None, find={"item": name})
			control["way"] = way
			if way in _KEY_ACTIONS:
				control["action"] = _KEY_ACTIONS[way]
			found.append(control)
	return found, max(0, len(icons) - working.MAX_JUDGED)


def _specialFindings(controls, told):
	"""The findings for controls that are worked by hovering, holding, gestures, timing or dragging in any
	direction. controls: those a hotkey can be made for. told: (name, way) for those that are worked by asking
	VisionClaw in words, or in pointer mode."""
	findings = []
	if controls:
		names = "; ".join(
			f"{control['name'] or 'a control without a name'} is worked {_SPECIAL_WORDS[control['way']]}" for control in controls)
		finding = audit.Finding("pointed",
			f"{audit._plural(len(controls), 'control')} here {'is' if len(controls) == 1 else 'are'} worked with the mouse "
			f"in a way the keyboard does not do: {names}.",
			"hover hovered hovering tip tooltip hold held holding press long pointer mouse rest",
			advice="VisionClaw can give each a hotkey: one that rests the mouse pointer on it and says what appears, or "
			"one that holds the mouse button down on it until you press the hotkey again.")
		finding.controls = controls
		findings.append(finding)
	if told:
		names = "; ".join(f"{name} is worked {_SPECIAL_WORDS[way]}" for name, way in told)
		ways = []
		for _name, way in told:
			if way not in ways:
				ways.append(way)
		findings.append(audit.Finding("gestured",
			f"{audit._plural(len(told), 'control')} here {'is' if len(told) == 1 else 'are'} worked with the mouse in a "
			f"way the keyboard does not do: {names}.",
			"swipe swiped gesture gestures draw drawn drawing timing timed moment rhythm pad joystick mouse touch "
			"finger fingers pinch pressure pen aim look turn view",
			advice=" ".join(working.adviceFor(way) for way in ways)))
	return findings


def _worked(plugin, task, place, deep, site="", scope=None):
	"""How a sighted person works what is here, and what the keyboard cannot do. Returns (a sentence for the
	report's summary, the findings). scope: the program or website (fixes.scopeOf), whose notes are read and added to."""
	page = place.kind == "page"
	found = working.survey(place.nodes, page=page)
	sentences = [working.waysText(found["ways"])]
	turned = [(node, working.byRole(node)) for node in found["mouseOnly"] if working.byRole(node) in working.TURNED]
	pressed = [] if page else [node for node in found["mouseOnly"]
		if working.byRole(node) in working.PRESSED and plainText(labelOf(node))]
	# Controls whose own name says they are hovered over, held down, swiped or clicked at the right moment.
	special = list(found["special"])
	if deep and found["unsure"]:
		task.emit("detail", "Finding out how the controls are worked whose kind NVDA cannot tell.")
		told, verdicts = [], []
		notes, scope = accessNotes(plugin), scope or {}
		for node in found["unsure"][:working.MAX_JUDGED]:
			task.check()
			key = accessnotes.keyOf(audit.signature(node), node.get("role"), labelOf(node))
			before = notes.known(scope, key)
			if before in working.WAYS:
				# Agreed or settled here before: the same answer at once, without asking a model again.
				verdicts.append((node, key, {"way": before, "sure": True, "known": True,
					"by": "what VisionClaw found here before", "focusable": "FOCUSABLE" in (node.get("states") or ())}))
				continue
			verdicts.append((node, key, judge(plugin, task, place, node)))
		hard = [(node, verdict) for node, _key, verdict in verdicts if hardcase.isHardJudgement(verdict)]
		hardSaid = _hardJudge(plugin, task, hard) if hard else ""
		for node, key, verdict in verdicts:
			if not verdict.get("known") and verdict["way"] != working.UNSURE:
				how = accessnotes.SETTLED if verdict.get("settled") else accessnotes.AGREED if verdict["sure"] else accessnotes.ONE
				notes.keepWay(scope, key, _calling(node), verdict["way"], how)
			told.append(f"{_calling(node)}: {verdict['way']}, says {verdict['by']}")
			fix = working.remedy(verdict["way"], verdict["focusable"])
			if verdict["way"] in working.SPECIAL:
				special.append((node, verdict["way"]))
			elif fix == working.ARROW_KEYS:
				turned.append((node, verdict["way"]))
			elif fix == working.PRESS_KEY and not page and plainText(labelOf(node)):
				pressed.append(node)
		left = len(found["unsure"]) - len(told)
		sentences.append(
			"NVDA cannot tell the kind of " + audit._plural(len(found["unsure"]), "thing") + " here that may be worked. "
			"VisionClaw looked into " + ("them" if left <= 0 else f"{len(told)} of them")
			+ ", with a deep query and, where that did not say, with "
			+ ("the model, shown the picture and told what is reported" if policy.isOneModel(plugin.runtime) else "both models")
			+ ", and a model can be wrong: "
			+ "; ".join(told) + ".")
		sentences.append(hardSaid)
	elif found["unsure"]:
		sentences.append(
			"NVDA cannot tell the kind of " + audit._plural(len(found["unsure"]), "thing") + " here that may be worked; a "
			"deep inspection has " + ("the model" if policy.isOneModel(plugin.runtime) else "both models")
			+ " look at them.")
	controls = [control for control in (_controlFor(plugin, place, node, way, site) for node, way in turned[:working.MAX_KEYS_OFFERED])
		if control is not None]
	keyed, told = [], []
	for node, way in special[:working.MAX_KEYS_OFFERED]:
		control = _controlFor(plugin, place, node, way, site) if way in _KEY_ACTIONS else None
		if control is not None:
			keyed.append(control)
		else:
			told.append((_calling(node), way))
	if deep and not page and sum(found["ways"].values()) <= 1:
		window = onMain(plugin.controlKeys._box)
		pictured, left = _pictured(plugin, task, window)
		for control in pictured:
			if control["way"] in working.TURNED:
				if len(controls) < working.MAX_KEYS_OFFERED:
					controls.append(control)
			elif control.get("action") and len(keyed) < working.MAX_KEYS_OFFERED:
				keyed.append(control)
			elif not control.get("action"):
				told.append((control["name"] or "a control without a name", control["way"]))
	findings = _specialFindings(keyed, told)
	if controls:
		names = ", ".join(control["name"] or f"a {control['kind']} without a name" for control in controls)
		finding = audit.Finding("turned",
			f"{audit._plural(len(controls), 'control')} here "
			f"{'is' if len(controls) == 1 else 'are'} worked by dragging or turning with the mouse and "
			f"{'does' if len(controls) == 1 else 'do'} not take the keyboard: {names}.",
			"dial dials knob knobs slider sliders drag dragged dragging turn turned mouse",
			advice="VisionClaw can give each a hotkey after which the arrow keys work it.")
		finding.controls = controls
		findings.append(finding)
	if pressed:
		# A control that has a key of its own (NVDA's shortcut for it, or a key written in its name or description) needs no
		# key made for it: its own key is said instead (audit.unreached).
		keys = onMain(lambda: {at: _ownKey(node) for at, node in enumerate(pressed)})
		finding, said = audit.unreached(pressed, keys, working.MAX_KEYS_OFFERED)
		if finding is not None:
			findings.append(finding)
		sentences.append(said)
	return " ".join(sentence for sentence in sentences if sentence), findings


def _ownKey(node):
	"""The key a control of the inspection shows of its own, or "" (audit.ownKey). Main thread."""
	obj = node.get("obj")
	if obj is None:
		return audit.ownKey(labelOf(node))
	return audit.ownKey(labelOf(node), _safe(lambda: obj.description, "") or "", _safe(lambda: obj.keyboardShortcut, "") or "")


def keepControls(plugin, task, entries):
	"""Give dragged controls a hotkey each, after the user has agreed. Returns the sentence that says so."""
	app = onMain(lambda: _situation()[3])
	if not app:
		raise ToolError("VisionClaw could not tell which program this is, so no hotkeys were made.")
	used = set(onMain(usedKeys, plugin))
	made = []
	for control in entries:
		free = fixes.freeKeys(1, used)
		if not free:
			break
		used.add(fixes.normKey(free[0]))
		made.append((control, free[0]))
	if not made:
		raise ToolError("No hotkey is free for the dragged controls, so none was made.")
	listed = "; ".join(_keyText(control, key) for control, key in made)
	dragged = any(not control.get("action") for control, _key in made)
	if dragged:
		# Translators: Asked before hotkeys for dials and sliders are made. {listed} names each key and control.
		question = _(
			"Make these hotkeys in {app}? {listed}. After pressing one, the arrow keys work that control, and Escape "
			"gives them back. The first time, VisionClaw finds out how the control is worked by turning the mouse wheel "
			"on it and dragging it a little."
		).format(app=app, listed=listed)
	else:
		# Translators: Asked before hotkeys are made that rest the pointer on a control or hold the mouse button down on it.
		question = _("Make these hotkeys in {app}? {listed}.").format(app=app, listed=listed)
	# Translators: The choices when hotkeys for dials and sliders are ready.
	if plugin.clawAsk(question, [_("Make the hotkeys"), _("Do not make them")]) != 0:
		raise UserSaidNo()
	lost = 0
	for control, key in made:
		keyId = onMain(plugin.helpers.keyId, key)
		binding = controlkeys.bindingOf(control, key)
		plugin.helpers.addBinding(app, keyId, binding)
		# Looked at again: the file of helpers is read from the disk.
		kept = onMain(plugin.helpers.keptOnDisk, app, keyId)
		if not kept or kept.get("key") != binding["key"]:
			lost += 1
	return (
		f"Made {len(made)} {'hotkey' if len(made) == 1 else 'hotkeys'} in {app}: {listed}."
		+ (" After pressing one that is for a dial or slider, the arrow keys work that control and Escape gives them back."
			if dragged and any(control.get("action") for control, _key in made)
			else " After pressing one, the arrow keys work that control and Escape gives them back." if dragged else "")
		+ (f" But when the file of helpers was read again it did not hold {'it' if len(made) == 1 else f'{lost} of them'}, "
			f"so {'it works' if lost == 1 else 'they work'} now and will be gone after NVDA restarts." if lost else "")
		+ " Ask VisionClaw to remove a hotkey to undo one.")


def controlDeep(plugin, task, found):
	"""The focused control, queried in depth: what NVDA, Windows and the picture say about it, how a sighted
	person works it, and what can be done for it."""
	text = onMain(controlText, found)
	focus = onMain(api.getFocusObject)
	facts = onMain(deepquery.facts, focus)
	# What its own name says comes first: a button called "Hold to record" is a button, and is held down.
	way = working.bySaid(facts)
	by = "its own name"
	if way is None:
		way = working.byRole({"role": facts["role"]}, facts.get("box"))
		by = "the kind NVDA reports"
	if way is None:
		verdict = judge(plugin, task, found, obj=focus)
		way, by = verdict["way"], verdict["by"]
	lines = [text, "The deep query found this. " + working.factsText(facts)]
	if way == working.UNSURE:
		lines.append("How a sighted person works it could not be told.")
	else:
		lines.append(f"A sighted person works it like this: {way}. That comes from {by}.")
	fix = working.remedy(way, facts["focusable"])
	if fix == working.ARROW_KEYS:
		lines.append(
			"The keyboard does not work it by itself. Ask VisionClaw to let the arrow keys work this control"
			+ (", which it can do through Windows itself, without the mouse." if deepquery.canTurn(focus) else "."))
	elif fix == working.PRESS_KEY:
		lines.append("It does not take the keyboard focus. Ask VisionClaw for a key that presses it.")
	elif fix in (working.ADVICE, working.REST_KEY, working.HOLD_KEY):
		lines.append(working.adviceFor(way))
	return " ".join(lines)


def _inputFacts(plugin):
	"""What Windows says about its own mouse pointer in the window in front, and whether a game controller is
	connected: plain facts that say how else the window can be worked. No model is asked."""
	lines = []
	try:
		state = mousetools.pointerState(onMain(plugin.controlKeys._box))
		said = direct.stateText(state)
		if said:
			lines.append(said)
			if direct.reads(state):
				lines.append(direct.ADVICE)
	except Exception:
		log.debugWarning("VisionClaw: Windows' facts about the mouse pointer could not be read for the inspection", exc_info=True)
	if plugin.controller.device is not None:
		lines.append(
			"A game controller is connected: in controller mode (NVDA+Alt+J) its left stick moves the mouse pointer "
			"over anything here, its buttons click, and its triggers hold and press.")
	return " ".join(lines)


def inspect(plugin, task, target="auto", depth="deep"):
	"""Inspect where the user is. Raises ToolError when the target is not there."""
	focus, window, document, app, title = onMain(_situation)
	if target == "page" and document is None:
		raise ToolError(
			"The user is not in a web page that NVDA reads in browse mode. Move into the page first, or check the "
			"program's window instead.")
	deep = depth == "deep"
	if document is not None and target != "window":
		site = hostOf(onMain(fixruntime.pageAddress, document))
		task.emit("detail", "Reading every control of the page.")
		nodes = _pageNodes(task, document)
		later = drawn = None
		if deep and len(nodes) <= 4000:
			drawn = _drawn(plugin, onMain(lambda: _boxOf(document.rootNVDAObject)))
			task.emit("detail", "Watching the page for a moment, to see what changes by itself.")
			_wait(task, CHANGE_WAIT_SECONDS)
			later = _pageNodes(task, document)
		ways, more = _worked(plugin, task, types.SimpleNamespace(kind="page", nodes=nodes, where=document), deep, site,
			fixes.scopeOf(site=site))
		report = audit.auditPage(nodes, title=title, site=site, later=later, drawn=drawn, browser=app, ways=ways, more=more)
		found = Inspection("page", fixes.scopeOf(site=site), nodes, document, report, title, focus)
		if deep:
			_keepFound(plugin, found.scope, report)
		if not site:
			found.extra = "This page has no web address, so fixes cannot be tied to it."
		return found
	task.emit("detail", "Reading every control NVDA knows in the window.")
	nodes = _windowNodes(task, window)
	later = drawn = None
	bars, seen = [], ""
	if deep:
		box = onMain(plugin.clawScreen.box, "window")
		drawn = _drawn(plugin, box)
		bars, seen = _visual(plugin, task, box)
		_wait(task, CHANGE_WAIT_SECONDS)
		later = _windowNodes(task, window)
	ways, more = _worked(plugin, task, types.SimpleNamespace(kind="window", nodes=nodes, where=window), deep,
		scope=fixes.scopeOf(app=app))
	ways = " ".join(part for part in (ways, _inputFacts(plugin)) if part)
	report = audit.auditWindow(nodes, title=title, app=app, later=later, drawn=drawn, bars=bars, seen=seen, ways=ways, more=more)
	found = Inspection("window", fixes.scopeOf(app=app), nodes, window, report, title, focus)
	if deep:
		windowClass = onMain(lambda: _safe(lambda: window.windowClassName) or "")
		toolkit, meaning = working.toolkitOf(windowClass)
		if toolkit:
			accessNotes(plugin).keepKind(found.scope, f"Its window has the class {windowClass}, which is {toolkit}. {meaning}")
		elif host.LINUX:
			toolkit = onMain(lambda: _safe(lambda: deepquery.facts(window).get("framework")))
			if toolkit:
				accessNotes(plugin).keepKind(found.scope, f"It is drawn by {toolkit}.")
		_keepFound(plugin, found.scope, report)
	return found


def _keepFound(plugin, scope, report):
	"""What a deep inspection found, in one line of the place's access notes. Never a fault."""
	try:
		said = "; ".join(uncut(finding.text) for finding in report.findings[:4])
		more = f"; and {len(report.findings) - 4} more" if len(report.findings) > 4 else ""
		accessNotes(plugin).keepFound(scope, (said + more) if said else "No problems were found")
	except Exception:
		log.debugWarning("VisionClaw: what the inspection found could not be kept in the access notes", exc_info=True)


def _samePlace(inspection):
	"""Whether the user is still in the page or window an inspection was made of. Main thread."""
	_focus, window, document, _app, _title = _situation()
	if inspection.kind == "page":
		return document is inspection.where and hostOf(fixruntime.pageAddress(document)) == inspection.scope.get("site", "")
	return bool(_safe(lambda: window == inspection.where, False))


def _wait(task, seconds):
	deadline = time.monotonic() + seconds
	while time.monotonic() < deadline:
		task.check()
		time.sleep(0.1)


def usedKeys(plugin):
	"""Every key NVDA, its add-ons and VisionClaw's app helpers already use where the user is, in the spelling
	fixes.normKey gives. Main thread."""
	used = set()
	focus = api.getFocusObject()
	mappings = inputCore.manager.getAllGestureMappings(obj=focus, ancestors=api.getFocusAncestors())
	for scripts in mappings.values():
		for info in scripts.values():
			for gesture in info.gestures:
				if gesture.startswith("kb") and ":" in gesture:
					used.add(fixes.normKey(gesture.split(":", 1)[1]))
	for bindings in getattr(plugin.helpers, "_bindings", {}).values():
		for identifier in bindings:
			used.add(fixes.normKey(identifier.split(":", 1)[-1]))
	return used


def _around(inspection, node):
	"""Where a control is (working.aroundText): the program or website, the window's title, and the named controls just
	before and just after it, in the order of the window or page, each as (kind, name). Returns (the sentence, the
	controls around it)."""
	nodes = inspection.nodes
	at = next((i for i, other in enumerate(nodes) if other is node), None)
	before = after = []
	if at is not None:
		def named(found):
			return [(str(other.get("role") or "control").lower(), labelOf(other)) for other in found
				if plainText(labelOf(other))][:working.NEIGHBOURS]
		before = list(reversed(named(reversed(nodes[max(0, at - 12):at]))))
		after = named(nodes[at + 1:at + 13])
	place = inspection.scope.get("site") or inspection.scope.get("app") or ""
	return working.aroundText(place, bool(inspection.scope.get("site")), inspection.title, before, after), before + after


def nameByLooking(plugin, task, inspection, group):
	"""A name for controls that have none, from what the vision model sees in their picture, or "".
	Where several controls share what tells them apart, two are looked at; only if both get the same name do
	they all get it. Otherwise they look different, and one name for all would be wrong. It answers in a form of one
	short field; a model that is not small is told where the control is, and a name that copies what is around it is
	not used (working.named)."""
	members = group["nodes"]
	names = []
	llm = LLM(plugin.runtime, task)
	entry = _safe(lambda: plugin.runtime.entry(VISION))
	for node in members[:2]:
		task.check()
		box = onMain(lambda n=node: _boxOf(_controlOf(inspection, n)))
		if box is None:
			continue
		around, neighbours = _around(inspection, node)
		others = [inspection.scope.get("site") or inspection.scope.get("app") or "", inspection.title]
		try:
			image = prepareImage(
				plugin._grab((box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6)), config.conf["visionClaw"]["detailSize"])

			def ask(around):
				answer = llm.json(VISION, prompts.seeing(working.NAME_SYSTEM), working.nameQuestion(group["kind"], around),
					working.NAME_SCHEMA, maxTokens=24, image=image)
				return audit.cleanName(answer.get("name") if isinstance(answer, dict) else answer)

			name = working.named(ask, entry, around, neighbours, others)
		except Exception:
			# No picture, for example while the screen curtain is on: this control stays without a name, and
			# the fixes that need no picture are still made. A task the user stopped is still stopped.
			task.check()
			log.debugWarning("VisionClaw: a control could not be named from its picture", exc_info=True)
			continue
		task.emit("talk", f"The {policy.roleName(VISION, policy.isOneModel(plugin.runtime))} looked at a "
			f"{group['kind']} without a name and calls it: {name or 'unknown'}")
		names.append(name)
	if not names or not names[0]:
		return ""
	if len(members) > 1 and (len(names) < 2 or plainText(names[0]) != plainText(names[1])):
		return ""
	accessNotes(plugin).keepName(inspection.scope, accessnotes.keyOf(group.get("rule")), group["kind"], names[0])
	return names[0]


def install(plugin, task, inspection, new, notes=(), drop=(), lead=""):
	"""Add fixes to the add-on of a website or program, after the user has agreed, and turn it on.
	Returns the sentence that says what was made; what was made is kept as inspection.made, for the second look
	(afterFix). drop: fixes already in the add-on that the new ones take the place of (a name that did not take with
	one fact of the code, given with another). lead: sentences the question begins with, such as that a model chose
	what the fix is about."""
	scope = inspection.scope
	if not (scope.get("site") or scope.get("app")):
		raise ToolError("Fixes belong to one website or one program, and this place is neither.")
	store = plugin.helpers.store
	# One add-on per website or program. Two websites whose names come out the same as a folder name
	# ("my-site.com" and "my.site.com") must not share one: the second gets a name with a mark of its own.
	for apart in (False, True):
		name = fixes.addonName(scope, apart)
		ident = microaddons.slug(name)
		oldSource = store.source(ident)
		parsed = fixes.parse(oldSource) if oldSource else None
		if parsed is None or parsed[0] == scope:
			break
	if oldSource and parsed is None:
		raise ToolError(
			f"There is already an add-on called {ident} that was not put together from fixes. Remove it first.")
	old = parsed[1] if parsed else []
	old = [fix for fix in old if not any(fixes.same(fix, gone) for gone in drop)]
	notes = list(notes)
	without = fixes.giveKeys(new, onMain(usedKeys, plugin))
	if without:
		notes.append(f"{len(without)} of the fixes got no hotkey, because none was free, and were left out.")
	try:
		cleaned = [fixes.clean(fix) for fix in new if not any(fix is left for left in without)]
		if not cleaned:
			raise ToolError("No hotkey is free for this, so nothing was made.")
		merged = fixes.merge(old, cleaned)
		source = fixes.build(scope, merged)
	except ValueError as e:
		raise ToolError(str(e))
	problems = microaddons.check(source)
	if problems:
		raise ToolError("The add-on could not be put together: " + " ".join(problems[:3]))
	where = fixes.scopeText(scope)
	facts = " ".join(fixes.describe(scope, cleaned))
	# Translators: Asked before accessibility fixes are turned on. {facts} are plain sentences about them.
	question = _(
		"VisionClaw can make these fixes for {where}, as an add-on that stays until you have it removed. {facts} "
	).format(where=where, facts=facts)
	if lead:
		question = f"{lead} {question}"
	if old:
		# Translators: Added to the question when fixes for this website or program exist already.
		question += _("They join the {count} fixes already made for it. ").format(count=len(old))
	# Translators: The end of the question asked before accessibility fixes are turned on.
	question += _("Install them in NVDA and turn them on?")
	# Translators: The choices when accessibility fixes are ready.
	if plugin.clawAsk(question, [_("Turn them on"), _("Do not make them")]) != 0:
		raise UserSaidNo()
	oldMeta = store.meta(ident) or {}
	purpose = uncut(f"Accessibility fixes for {where}: " + "; ".join(fix["label"] for fix in merged))
	store.save(name, source, purpose)
	try:
		onMain(plugin.helpers.loadAddon, ident)
		# Looked at again: the add-on runs in NVDA now (helpers.runningNow).
		if not onMain(plugin.helpers.runningNow, ident)[0]:
			raise _NotRunning()
	except Exception as e:
		log.error("VisionClaw: the fixes add-on did not start", exc_info=True)
		if oldSource:
			store.save(name, oldSource, oldMeta.get("purpose", ""))
			_safe(lambda: onMain(plugin.helpers.loadAddon, ident))
		else:
			store.remove(ident)
		if isinstance(e, _NotRunning):
			raise ToolError(
				f"The fixes could not be turned on: the add-on {ident} was not running in NVDA when VisionClaw looked "
				"again, so " + ("the fixes it had before were put back." if oldSource else "nothing was kept."))
		raise ToolError(f"The fixes could not be turned on: {type(e).__name__}: {e}")
	# Looked at again: the add-on's file holds every fix that was made. One that is not there is not said to be made.
	parsed = fixes.parse(store.source(ident) or "")
	held = parsed[1] if parsed is not None and parsed[0] == scope else []
	kept = [fix for fix in cleaned if any(fixes.same(fix, other) for other in held)]
	if len(kept) < len(cleaned):
		lost = len(cleaned) - len(kept)
		lostText = ("the new fix was not in it" if len(cleaned) == 1
			else f"{lost} of the {len(cleaned)} new fixes were not in it")
		if not kept:
			raise ToolError(
				f"The fixes were not made: {lostText} when the add-on {ident} was read again, so the writing did not take.")
		notes.append(f"When the add-on {ident} was read again, {lostText}, so only these were made.")
	why = onMain(plugin.helpers.install, ident)
	inspection.made = kept
	made = " ".join(fixes.describeFix(fix) for fix in kept[:6])
	more = f" And {len(kept) - 6} more." if len(kept) > 6 else ""
	return (
		f"Made {len(kept)} {'fix' if len(kept) == 1 else 'fixes'} for {where}. {made}{more} "
		+ (" ".join(notes) + " " if notes else "")
		+ f"They are in the add-on {ident} and stay until you ask VisionClaw to remove that add-on. " + microaddons.installedText(ident, why)
	)


def _readAgain(task, inspection):
	"""The controls of the page or window an inspection was made of, read again now: quick, only what NVDA knows, no
	picture and no watching."""
	if inspection.kind == "page":
		return _pageNodes(task, inspection.where)
	return _windowNodes(task, inspection.where)


def afterFix(plugin, task, inspection):
	"""The second look after fixes were made (docs/PLAN-small-steps.md, S5): the same page or window is read again, and
	plain code says for each fix whether it shows (audit.fixHolds). A name that did not show is looked at once more after
	a moment, because the add-on may give it at its next look; where it still does not, another fact of the code that
	finds exactly the same controls is tried (audit.otherRules), each asked about as every fix is, and read again. Returns
	the sentences, or "". A fault here is no fault of the fixes that were made: it is said and written to the log."""
	made = list(getattr(inspection, "made", None) or ())
	if not made or getattr(inspection, "where", None) is None:
		return ""
	try:
		if not onMain(_samePlace, inspection):
			return ("Whether the fixes show could not be looked at again: you are no longer in the same "
				f"{inspection.kind}.")
		nodes = _readAgain(task, inspection)
		results = [(fix,) + audit.fixHolds(fix, nodes) for fix in made]
		if any(verdict == audit.STILL for _fix, verdict, _found, _unnamed in results):
			_wait(task, RECHECK_SECONDS)
			nodes = _readAgain(task, inspection)
			results = [(fix,) + audit.fixHolds(fix, nodes) for fix in made]
		tried = []
		for fix, verdict, _found, _unnamed in results:
			if verdict != audit.STILL or len(tried) >= MAX_OTHER_RULES:
				continue
			# The controls it is for, as the new reading has them: another rule must find exactly these.
			members = [node for node in nodes if matches(fix["rule"], node)]
			before = fix  # each try takes the place of the one before it, so that the add-on keeps one rule for the name
			for rule in audit.otherRules(members, fix["rule"], nodes):
				if len(tried) >= MAX_OTHER_RULES:
					break
				task.emit("talk", (
					f"The name {fix['label']} did not show when VisionClaw read the {inspection.kind} again. It tries it with "
					f"another fact of the {inspection.kind}'s code that tells the same controls apart."))
				other = dict(fix, rule=rule)
				try:
					install(plugin, task, inspection, [other], drop=[before])
				except UserSaidNo:
					tried.append((fix, rule, None))
					break
				except ToolError as e:
					log.debugWarning(f"VisionClaw: another fact of the code could not be tried: {e}")
					tried.append((fix, rule, None))
					break
				nodes = _readAgain(task, inspection)
				now = audit.fixHolds(other, nodes)[0]
				tried.append((fix, rule, now))
				if now == audit.HOLDS:
					break
				before = other
		inspection.made = made
		return audit.checkedText(inspection.kind, results, tried)
	except UserSaidNo:
		raise
	except Exception as e:
		if type(e).__name__ == "Cancelled":
			raise
		log.error("VisionClaw: the fixes could not be looked at again", exc_info=True)
		return "Whether the fixes show could not be looked at again; that is written to VisionClaw's log."


class _NotRunning(Exception):
	"""Raised inside install where the fixes add-on was turned on and is not running when it is looked at again."""


_ANY_ADDON = frozenset(("", "all", "any", "list", "every", "installed", "add on", "add ons", "addon", "addons", "the add on"))
_ADDON_FILLER = frozenset(("add", "on", "ons", "addon", "nvda", "for", "the", "and", "of"))
_WANTS_KEYS = re.compile(r"\b(keys?|shortcuts?|commands?|gestures?|press|how (do|can|to))\b", re.IGNORECASE)


def _addonOf(wanted, about):
	"""The installed add-on a request means, or None. The user's own words decide first: an add-on whose name
	is in them. What a model wrote as the name is only used when the words name none. Main thread."""
	addons = list(addonHandler.getAvailableAddons())
	summaries = [str(_safe(lambda a=a: a.manifest["summary"]) or a.name) for a in addons]
	said = set(plainText(f"{about} {wanted}").split())
	best = None
	for i, addon in enumerate(addons):
		for name in (summaries[i], match.label(addon.name)):
			parts = set(plainText(name).split()) - _ADDON_FILLER
			# Every telling word of its name is in the request, or its first word is: "the Clock add-on".
			first = next((word for word in plainText(name).split() if word not in _ADDON_FILLER), "")
			if parts and (parts <= said or (len(first) >= 4 and first in said)):
				if best is None or len(parts) > best[0]:
					best = (len(parts), i)
	if best is not None:
		return addons[best[1]], summaries[best[1]]
	if plainText(wanted) in _ANY_ADDON:
		return None, ""
	index = match.best(wanted, summaries, least=0.75)
	if index is None:
		index = match.best(wanted, [a.name for a in addons], least=0.75)
	return (addons[index], summaries[index]) if index is not None else (None, "")


def _docText(addon):
	path = _safe(lambda: addon.getDocFilePath())
	if not path or not os.path.isfile(path):
		return ""
	with open(path, encoding="utf-8", errors="replace") as f:
		page = f.read(400000)
	page = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.DOTALL | re.IGNORECASE)
	page = re.sub(r"</(p|h[1-6]|li|tr|div)>|<br\s*/?>", "\n", page, flags=re.IGNORECASE)
	return html.unescape(re.sub(r"<[^>]+>", " ", page))


# Where the help of the add-ons is kept as Markdown files (claw/helpfiles.py); set when the tools are made.
_help = {"dir": ""}
ABOUT = "About"


def _helpSections(page):
	"""An add-on's page of help as (heading, text) at its headings. What stands before the first heading goes
	under "About", so that nothing of the page is left out."""
	page = re.sub(r"<(script|style|head)\b.*?</\1>", " ", page or "", flags=re.DOTALL | re.IGNORECASE)
	parts = re.split(r"<h[1-4][^>]*>(.*?)</h[1-4]>", page, flags=re.DOTALL | re.IGNORECASE)
	found = []
	lead = lookup._helpText(parts[0])
	if len(lead) > 20:
		found.append((ABOUT, lead))
	for at in range(1, len(parts) - 1, 2):
		title = " ".join(html.unescape(re.sub(r"<[^>]+>", "", parts[at])).split())
		body = lookup._helpText(parts[at + 1])
		if title and len(body) > 20:
			found.append((title, body))
	return found


def addonHelp(addon):
	"""The help of an add-on as (heading, text), read from its Markdown file in VisionClaw's data folder, which
	is made from the add-on's own page of help when that is newer or another one. [] when it has none."""
	path = _safe(lambda: addon.getDocFilePath())
	if not path or not os.path.isfile(path):
		return []
	summary = str(_safe(lambda: addon.manifest["summary"]) or addon.name)
	if _help["dir"]:
		dest = os.path.join(_help["dir"], "addons", helpfiles.fileName(addon.name) + ".md")
		return helpfiles.kept(path, dest, f"The help of the add-on {summary}", _helpSections)
	with open(path, encoding="utf-8", errors="replace") as f:
		return _helpSections(f.read(400000))


def _helpBlocks(addon):
	"""The help of an add-on in blocks of a size that is weighed well, each beginning with its heading."""
	found = []
	for heading, body in addonHelp(addon):
		for piece in lookup.chunks(body, 1000):
			found.append(piece if heading == ABOUT else f"{heading}. {piece}")
	return found


def addonText(wanted, about):
	"""What an installed add-on is and offers, in sentences that are said to the user as they are, so that a
	key is never retold wrongly. What comes first depends on what was asked: its keys, or what it does.
	Main thread."""
	addon, summary = _addonOf(wanted, about)
	if addon is None:
		# No add-on is named. Where the words say what the user wants to do, the add-ons are asked which of them
		# does it: what each says about itself, its help and its commands, weighed by plain code.
		if addonsModule.wishOf(about):
			return addonsModule.wishText(about, installedAddons())
		if plainText(wanted) in _ANY_ADDON or re.search(r"\b(all|any|which|installed|list|every)\b", str(about).lower()):
			return nvdainfo.addons()
		raise ToolError(f"No installed add-on is called \"{wanted}\". {nvdainfo.addons()}")
	manifest = addon.manifest
	state = "disabled" if _safe(lambda: addon.isDisabled) else ("on" if _safe(lambda: addon.isRunning, True) else "installed but not running")
	first = (
		f"The add-on {summary}, version {_safe(lambda: manifest['version']) or 'unknown'}, "
		f"by {uncut(str(_safe(lambda: manifest['author']) or 'an unknown author'))}, is {state}.")
	does = []
	described = " ".join(str(_safe(lambda: manifest["description"]) or "").split())
	if described:
		does.append("It says about itself: " + uncut(described))
	for folder, what in _ADDON_PARTS:
		path = os.path.join(addon.path, folder)
		if os.path.isdir(path):
			names = sorted({n.split(".")[0] for n in os.listdir(path) if not n.startswith(("_", "."))})
			does.append(f"It has {what}" + (f": {', '.join(names[:12])}." if folder != "globalPlugins" and names else "."))
	keys = []
	if state == "on":
		commands = _addonCommands(addon)
		if commands:
			keys.append("Its commands where you are now: " + "; ".join(commands[:14]) + ".")
		else:
			keys.append("It has no commands of its own where you are now.")
	else:
		keys.append("Its commands are not available while it is not on.")
	about = " ".join(str(about or "").split())
	doc = _safe(lambda: _docText(addon)) or ""
	helpText = ["From its help: " + web.passages(doc, about or summary, chars=500, blockChars=250)] if doc.strip() else []
	wantsKeys = bool(_WANTS_KEYS.search(about))
	return "\n".join([first] + (keys + helpText if wantsKeys else does + keys + helpText))


def _commandsByAddon(available):
	"""The commands each add-on adds where the user is, as {the add-on's own name: [(what it does, its keys)]}.
	A command belongs to the add-on in whose folder the file of its code is. Main thread."""
	roots = [(os.path.join(os.path.normcase(addon.path), ""), addon.name) for addon in available if _safe(lambda a=addon: a.path)]
	focus = api.getFocusObject()
	mappings = inputCore.manager.getAllGestureMappings(obj=focus, ancestors=api.getFocusAncestors())
	found = {}
	for scripts in mappings.values():
		for info in scripts.values():
			module = sys.modules.get(getattr(info.cls, "__module__", ""))
			path = os.path.normcase(str(getattr(module, "__file__", "") or ""))
			owner = next((name for root, name in roots if path.startswith(root)), None) if path else None
			if owner is None:
				continue
			keys = []
			for gesture in info.gestures:
				shown = _safe(lambda g=gesture: inputCore.getDisplayTextForGestureIdentifier(g)[1])
				if shown and gesture.startswith("kb") and shown not in keys:
					keys.append(shown)
			found.setdefault(owner, []).append((str(info.displayName or ""), " or ".join(keys)))
	return found


def _addonCommands(addon):
	"""The commands an add-on adds where the user is, each with its keys. Main thread."""
	return [f"{what} ({keys or 'no key assigned'})" for what, keys in _commandsByAddon([addon]).get(addon.name, [])]


def addonOwners():
	"""Which add-on each loaded module belongs to, as {the module's name: what its add-on is called}: a module
	belongs to the add-on in whose folder its file is. So that a command can be said to be from its add-on.
	Main thread."""
	roots = []
	for addon in list(addonHandler.getRunningAddons()):
		path = _safe(lambda a=addon: a.path)
		if path:
			roots.append((os.path.join(os.path.normcase(str(path)), ""), str(_safe(lambda a=addon: a.manifest["summary"]) or addon.name)))
	found = {}
	if roots:
		for name, module in list(sys.modules.items()):
			path = os.path.normcase(str(getattr(module, "__file__", "") or ""))
			owner = next((called for folder, called in roots if path.startswith(folder)), None) if path else None
			if owner:
				found[name] = owner
	return found


def _addonState(addon):
	if _safe(lambda: addon.isDisabled):
		return addonsModule.OFF
	return addonsModule.ON if _safe(lambda: addon.isRunning, True) else addonsModule.WAITING


def installedAddons():
	"""Every add-on installed in this NVDA as plain data (claw/addons.py): what it is called, what it says
	about itself, whether it is on, its commands where the user is, and its help. Read from the running NVDA
	each time, never from a list kept somewhere. Main thread."""
	available = list(addonHandler.getAvailableAddons())
	commands = _safe(lambda: _commandsByAddon(available), {}) or {}
	found = []
	for addon in available:
		manifest = _safe(lambda a=addon: a.manifest) or {}
		state = _addonState(addon)
		blocks = _safe(lambda a=addon: _helpBlocks(a), []) or []
		found.append(addonsModule.Installed(
			addon.name, _safe(lambda: manifest["summary"]) or addon.name, _safe(lambda: manifest["description"]) or "",
			state, commands.get(addon.name, []) if state == addonsModule.ON else [], blocks))
	return found


def coachNow():
	"""NVDA Coach in this NVDA: (its state or None when it is not installed, the folder of its lessons, the
	file of what the user has finished, the languages to look for). Main thread."""
	import globalVars
	import languageHandler
	addon = next((a for a in addonHandler.getAvailableAddons() if a.name == addonsModule.COACH), None)
	if addon is None:
		return None, "", "", ()
	lang = str(_safe(languageHandler.getLanguage) or "en")
	# As NVDA Coach itself chooses: NVDA's language, what stands in for it, the language without its country,
	# then English.
	alias = {"zh_HK": "zh_TW", "zh_MO": "zh_TW", "zh": "zh_CN", "pt": "pt_BR", "pt_PT": "pt_BR"}.get(lang, "")
	return (
		_addonState(addon), os.path.join(addon.path, *addonsModule.COACH_LESSONS),
		os.path.join(globalVars.appArgs.configPath, addonsModule.COACH_PROGRESS), (lang, alias, lang.split("_")[0], "en"))


def addonSections():
	"""The help texts of the add-ons that are on, in sections, so that the models can read up on them."""
	found = []
	for addon in list(addonHandler.getRunningAddons()):
		summary = str(_safe(lambda a=addon: a.manifest["summary"]) or addon.name)
		for block in (_safe(lambda a=addon: _helpBlocks(a), []) or [])[:40]:
			found.append((f"The add-on {summary}", block[:1200], "addons"))
	return found


def namedLabels(words, nodes):
	"""The controls of an inspection that the user's own words name: their labels, each once, where the label without
	the word for its kind stands in the words as whole words. Of two that overlap, the longer."""
	said = f" {plainText(words)} "
	found = []
	labels = list(dict.fromkeys(labelOf(node) for node in nodes if labelOf(node)))
	for label in sorted(labels, key=lambda one: -len(plainText(one))):
		plain = audit._nameWords(label)
		if len(plain) >= 2 and f" {plain} " in said and not any(f" {plain} " in f" {audit._nameWords(other)} " for other in found):
			found.append(label)
	return found


def register(plugin, add, text, registry=None, userWords=None, nameIn=None):
	"""Add the tools to the registry. add and text are the helpers of nvdatools.build; registry is where the
	tools are kept, so that one tool can hand a question on to another. userWords(task, asked) gives the user's own
	words for a step and nameIn(task, asked, wrote, nouns, pointed) the name they give to a thing (nvdatools.ownWords,
	nameIn), for the check before a fix is made."""
	_help["dir"] = getattr(plugin, "helpDir", "") or ""
	plugin.knowledge.addSource("addons", addonSections)

	def inspection(task):
		found = getattr(task, "access", None)
		if found is None:
			raise ToolError("Use check_access first.")
		return found

	def checkAccess(task, target, depth):
		found = getattr(task, "access", None)
		wanted = target if target in ("page", "window") else None
		# One inspection serves a whole request: "inspect this, then fix number 2" must not count twice.
		# It is made again when the user has moved to another page or window in between.
		if (found is None or (wanted and found.kind != wanted) or (depth == "deep" and not found.deep)
				or not onMain(_samePlace, found)):
			found = task.access = inspect(plugin, task, target, depth)
			found.deep = depth == "deep"
			if found.deep:
				# A window of a program the user asked VisionClaw to make accessible joins the program's map
				# (appaccesstools.py). Never a fault.
				from . import appaccesstools
				appaccesstools.record(plugin, found)
		step = task.steps[task.current] if 0 <= task.current < len(task.steps) else None
		if step is None or step.recipe in (None, "check_access"):
			# This report is told to the user. A number they say later means a problem of this report.
			plugin.accessHeard = (found.scope, {finding.number: finding.id for finding in found.report.findings}, time.monotonic())
		if target == "control":
			return controlDeep(plugin, task, found)
		return (found.report.text() + " " + found.extra).strip()

	add("check_access",
		"inspect the web page, the program's window or the focused control in depth for what stands in the way "
		"of a screen reader user, and say what an add-on can fix",
		checkAccess, {
			"target": text("what to inspect; auto is the web page if the user is in one, else the window", enum=audit.TARGETS,
				auto=targetOf),
			"depth": text("deep also watches for changes and reads the picture; quick only reads the controls",
				enum=audit.DEPTHS, auto=depthOf),
		}, looks=True, title="Inspecting for accessibility problems", tell=VERBATIM)

	def fixAccess(task, which):
		found = inspection(task)
		heard = getattr(plugin, "accessHeard", None)
		numbers = heard[1] if heard and heard[0] == found.scope and time.monotonic() - heard[2] < HEARD_SECONDS else None
		try:
			chosen = audit.choose(found.report, which, numbers)
		except ValueError as e:
			raise ToolError(str(e))
		new, notes, looked, controls = [], [], 0, []
		for finding in chosen:
			new += [dict(fix) for fix in finding.fixes]
			controls += finding.controls
			unnamed = 0
			for group in finding.look:
				if looked >= MAX_NAMES_BY_LOOKING:
					unnamed += len(group["nodes"])
					continue
				looked += 1
				name = nameByLooking(plugin, task, found, group)
				if name:
					new.append({"kind": fixes.NAME, "rule": group["rule"], "label": name, "guess": True})
				else:
					unnamed += len(group["nodes"])
			if unnamed:
				notes.append(
					f"{unnamed} controls without a name were left as they are: they are not showing on the screen, "
					"or their pictures did not say clearly what they are.")
		if controls and not new:
			return keepControls(plugin, task, controls)
		if not new:
			raise ToolError(
				"Nothing could be fixed for this: " + (" ".join(notes) or "no fix is known for it.")
				+ " Move to a control and say what it should be called, or ask for a key for something by its name.")
		said = install(plugin, task, found, new, notes)
		said = " ".join(part for part in (said, afterFix(plugin, task, found)) if part)
		if controls:
			try:
				said += " " + keepControls(plugin, task, controls)
			except UserSaidNo:
				said += " The hotkeys for the dragged controls were not made, as you said."
			except ToolError as e:
				said += f" {e}"
		return said

	add("fix_access",
		"fix the accessibility problems that check_access found, with an add-on for this website or program that "
		"stays until the user has it removed",
		fixAccess, {
			"which": text("which problems to fix, in the user's words: all of them, or the number of one", maxLength=200,
				auto=True),
		}, changes=True, before="check_access", title="Making the accessibility fixes", readback=FILE)

	def addFix(task, kind, item, key, name, asked):
		found = inspection(task)
		nodes = found.nodes
		name = " ".join(str(name or "").split())
		notes = []
		# Checked before the step (the owner's rule of 2026-12-05; his "Give each its check" of 2026-12-12): what the fix
		# is about and the name it gives are fields a model fills in, so they are held against the user's own words and
		# the inspection's findings. Where the agent ran (task.codeFilled says which fields code filled in): the words
		# are the step's where code filled them in, else the request. The one control of the inspection the words name
		# is used whatever the model wrote; the focused control only where the words point at it; the kind of item to
		# move between is read from the words themselves; the name is the one the words give. What the words do not
		# say is the model's choice, and the question, which is always asked, begins with the sentence that says so.
		# Never refused. Called without the agent, it is as it was.
		ran = getattr(task, "codeFilled", None) is not None and userWords is not None
		words = userWords(task, asked) if ran else (asked or "")
		lead = []
		if kind == "move":
			rule = None
			if ran:
				try:
					rule, label = audit.groupRule(words, found.report, nodes)
				except ValueError:
					rule = None
			if rule is None:
				try:
					rule, label = audit.groupRule(item, found.report, nodes)
				except ValueError as e:
					raise ToolError(str(e))
				if ran:
					debuglog.log("verify", f"The user's own words do not say which items to move between; the model wrote {item!r}.")
					# Translators: Said at the start of the question before keys that move between items are made, where the user's request does not say which items. {label} is one such item.
					lead.append(_("Your request does not say which items to move between; the model chose: {label}.").format(label=label))
			said = install(plugin, task, found, [{"kind": fixes.JUMP, "rule": rule, "label": label, "keys": []}], notes,
				lead=" ".join(lead))
			return " ".join(part for part in (said, afterFix(plugin, task, found)) if part)
		# The user's own words decide whether the focused control is meant, whatever a model wrote as the item.
		pointed = bool(_FOCUSED.search(words) or _THIS.search(item))
		byModel = False
		if ran:
			named = namedLabels(words, nodes)
			if len(named) == 1 and not _FOCUSED.search(words):
				if plainText(named[0]) != plainText(item):
					debuglog.log("verify", f"The user's words name {named[0]!r}; the model wrote {item!r}. The one the words name is used.")
				item, pointed = named[0], False
			else:
				here = bool(_FOCUSED.search(words) or _THIS.search(words))
				byModel = not here and not verify.ownWording(words, item)
		node = None
		if pointed:
			if kind == "name" or not audit.findByName(item, nodes):
				node = onMain(_focusedNode, found)
		if node is None:
			node = audit.findByName(item, nodes, audit.PRESSABLE if kind == "press" else None)
		if node is None:
			names = list(dict.fromkeys(labelOf(n) for n in nodes if n.get("role") in audit.INTERACTIVE and labelOf(n)))
			raise ToolError(
				f"Nothing called \"{item}\" was found here. Give the control's own name, or move to it first and call "
				"it the focused control. Controls here: " + uncut(", ".join(names[:25]) or "none with a name"))
		shown = labelOf(node)
		if byModel:
			debuglog.log("verify", f"The user's own words do not name {shown or 'the focused control'}: the question says that the model chose it.")
			# Translators: Said at the start of the question before a fix is made for a control that the user's request does not name. {name} is the control.
			lead.append(_("Your request does not name {name}; the model chose it.").format(
				# Translators: What a control without a name is called in a question about a fix for it.
				name=shown or _("the control that has the focus")))
		if ran and nameIn is not None:
			given = nameIn(task, asked, name, verify.CONTROL_NOUNS, True)
			if given:
				if plainText(given) != plainText(name):
					debuglog.log("verify", f"The user's words give the name {given!r}; the model wrote {name!r}. The user's name is used.")
				name = given
			elif kind == "name" and name and plainText(name) != plainText(shown):
				debuglog.log("verify", f"The user's own words give no name; the question says that the model chose {name!r}.")
				# Translators: Said at the start of the question before a control is given a name that the user's request does not give. {name} is the name.
				lead.append(_("Your request does not say what to call it; the model chose the name {name}.").format(name=name))
			elif kind != "name" and name and not verify.ownWording(words, name):
				# What a key or a watched part is called is plain code's where the words give no name.
				name = ""
		if kind == "press" and shown:
			rule = audit.pressRule(node)
		else:
			rule = audit.signature(node)
			if rule is None:
				raise ToolError(
					f"Nothing fixed in the code of the {found.kind} tells this control apart from the others, so this "
					"kind of fix cannot be made for it reliably.")
		if kind == "name":
			if not name or plainText(name) == plainText(shown):
				raise ToolError("The new name is missing. Give the name the control should have in the field name.")
			count = sum(matches(rule, other) for other in nodes)
			if count > 1:
				notes.append(f"{count} controls here are the same to the page's code, so all of them get this name.")
			label = name
		elif kind == "press":
			label = name if name and len(name) <= 40 else (shown or audit.codeName(node) or " ".join(item.split()[:4]))
		else:
			# What is read or watched changes its text, so it is called by what its code calls it, not by its text now.
			label = name if name and len(name) <= 40 else (audit.codeName(node) or " ".join(item.split()[:4]))
		wanted = fixes.cleanKey(key)
		keys = []
		if wanted and kind in ("press", "read"):
			if fixes.normKey(wanted) in onMain(usedKeys, plugin):
				notes.append(f"{wanted} already does something else in NVDA here, so another key was chosen.")
			else:
				keys = [wanted]
		said = install(plugin, task, found, [{"kind": _KIND_OF[kind], "rule": rule, "label": uncut(label), "keys": keys}], notes,
			lead=" ".join(lead))
		return " ".join(part for part in (said, afterFix(plugin, task, found)) if part)

	add("add_fix",
		"make one lasting fix for this website or program: a key that presses a control, a key that reads one, "
		"keys that move between posts or other items, a name for a control, or being told when something changes",
		addFix, {
			"kind": text("the kind of fix", enum=audit.FIX_KINDS, auto=kindOf),
			"item": text("what the fix is about: the control's name as the user said it, the focused control, or for "
				"move the kind of item, in a few words", maxLength=80),
			"key": text("the hotkey the user named, or empty to have a free one chosen", maxLength=30, auto=fixes.keyIn),
			"name": text("for the kind name: the new name. Otherwise empty", maxLength=60),
			"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the control, the kind of item and the name are held against the user's own words and what the
		# inspection found (addFix); the question is always asked and says what a model chose.
		}, changes=True, before="check_access", title="Making the fix", readback=FILE, precheck=WORDS)

	def coach(task, asked):
		state, folder, progress, languages = onMain(coachNow)
		if state != addonsModule.ON:
			if registry is not None and addonsModule.topic(asked) and not addonsModule.namesCoach(asked):
				# The user asked to be taught something, not for NVDA Coach by name: NVDA itself is asked, then
				# the program, its window and Windows, as for any question.
				worked, found = registry.call(task, lookup.TOOL, {"question": addonsModule.plainQuestion(asked)})
				if worked and found and not lookup.isNothing(found):
					return f"{uncut(found)}\n{addonsModule.COACH_ABSENT}" if state is None else found
			return addonsModule.coachMissing(state)
		from . import nvdatools
		known = onMain(nvdatools._commands)
		command = next((c for c in known if c.scriptName == addonsModule.COACH_SCRIPT), None)
		key = " or ".join(command.keys) if command is not None and command.keys else ""
		if addonsModule.wants(asked) == addonsModule.OPEN:
			# The Coach's own window is what was asked for: its one command is run, as if its key were pressed.
			if command is None:
				return "NVDA Coach is on, but its command cannot be used where you are now. It is also in NVDA's Help menu."
			if onMain(lambda: _safe(lambda: api.getFocusObject().appModule.appName)) == "excel":
				return (
					"In Excel, NVDA Coach leaves its key to NVDA, which uses it for the headers of columns. Move to "
					"another program first, or open NVDA Coach from NVDA's Help menu.")
			with nvdatools._SpeechCapture() as heard:
				onMain(nvdatools._runCommand, command, [1], heard)
			return addonsModule.COACH_OPENED
		lessons = addonsModule.coachLessons(folder, languages)
		return addonsModule.coachText(lessons, addonsModule.coachDone(progress), asked, key)

	add("coach",
		"coach the user with the lessons of the add-on NVDA Coach when they ask to be coached, taught or trained, "
		"or ask for a lesson or a hint: opens NVDA Coach, or gives a hint, one step or a whole lesson from it, says "
		"which lessons it has, or how far the user is",
		coach, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Asking NVDA Coach", tell=VERBATIM)

	add("addon_info",
		"say what an add-on installed in this NVDA does, whether it is on, what its commands and keys are, and what "
		"its help says; or, when no add-on is named, which of the installed add-ons does what the user wants",
		lambda task, addon, about: onMain(addonText, addon, about), {
			"addon": text("the name of the add-on, or all for the list of add-ons", maxLength=60),
			"about": text("what the user wants to know about it", maxLength=200, auto=True),
		}, looks=True, title="Looking at the add-on", tell=VERBATIM)

	# Which version of VisionClaw, NVDA, one add-on or the program in front is installed: that version alone
	# (versiontools.py, claw/versions.py).
	from . import versiontools
	versiontools.register(plugin, add, text, onMain)
