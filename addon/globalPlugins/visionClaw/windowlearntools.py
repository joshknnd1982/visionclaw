# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a window, a program or a page learned in two modes, quick and deep (claw/windowlearn.py), as a tool:
#   learn_layout   learns how the window, dialog or web page in front is laid out and says it the way a blind person who
#                  uses NVDA understands a window: its parts, what is in each, the keys, what is next to what; short
#                  unless more is asked for. Quick: from the window's picture alone. Deep: NVDA is asked about every
#                  object, one by one, and the picture is looked at for what NVDA does not tell. It also says more, only
#                  the keys, only the layout, how the parts relate, where a named thing is, what is next to it, what
#                  changed since last time, gives a tour part by part, and forgets what was learned.
# The owner asked for it on 2026-11-23 (his words are at the top of claw/windowlearn.py; the plan is
# docs/PLAN-window-learning.md).
#
# Learning touches nothing: nothing is pressed, clicked or typed, the focus is not moved, and no value of any field is
# read into what is kept. The one exception is a menu of the menu bar that the user's words ask to have read ("what's in
# the Trade menu"): it is opened with its own action, its entries are read from NVDA, and Escape is pressed until NVDA's
# focus is out of the menu, at most MENU_ESCAPES times, in a finally; whether it closed is said (readMenu). Nothing of
# it is kept. What NVDA says of an object is read with guarded reads on NVDA's main thread, in short turns,
# so that NVDA stays responsive and the request can be stopped; a limit that is reached is said.
#
# What was read from NVDA's own source for this (nvda-source/source, release-2026.3.1, on 2026-11-23; read it again for
# a newer NVDA):
#   NVDAObjects/__init__.py: controllerFor (base returns []), labeledBy (base returns None), flowsTo and flowsFrom (base
#     raises NotImplementedError; only IAccessible and the Java Access Bridge give them), positionInfo (a dictionary with
#     level, indexInGroup, similarItemsInGroup; base returns {}), keyboardShortcut, rowNumber, columnNumber, rowCount,
#     columnCount (raise NotImplementedError where a program gives none), isFocusable, childCount, and presentationType
#     with presType_layout for an object that only lays out. indexInParent raises on the base object and is not used.
#   browseMode.py: BrowseModeTreeInterceptor.shouldPassThrough(obj, reason=None) says whether NVDA would switch to focus
#     mode on a control when the user asks for it there; it only reads the control's states and kind.
# The models are asked small questions, one form each, with what plain code already knows put into the question
# (claw/windowlearn.py); plain code checks every answer against the text read from the picture. When one model does
# both jobs nothing here says "both models".

import collections
import os
import threading
import time

import addonHandler
import api
import config

from . import accesstools, computertools, curtain, deepquery, fixruntime, learnedtools, ocr, scratchtools
from .claw import appaccess, debuglog, learnrules, naming, policy, prompts, scope, scratchpad, working
from .claw import windowlearn as W
from .claw.catalog import VISION
from .claw.fixmatch import hostOf
from .claw.llm import LLM, LLMError
from .claw.tools import VERBATIM, ToolError
from .engine import prepareImage
from .nvdatools import UserSaidNo, _safe, onMain

addonHandler.initTranslation()

# How many controls without a name a deep learn names from their pictures.
MAX_NAMED = 8
# A window in which NVDA knows fewer things than this tells it almost nothing: its picture is looked at instead.
LITTLE = 3
# How much room is left around a part of a picture that is shown to the model, as a share of the part's size.
PAD_SHARE = 0.04
# A menu opened to be read: how long NVDA's focus is waited for in it, how long after each Escape, and how many times
# Escape is pressed at most to take the focus out of it again (a submenu, then the menu, then the menu bar).
MENU_WAIT, MENU_SETTLE, MENU_ESCAPES = 1.5, 0.3, 3
_MENU_ROLES = ("MENUITEM", "CHECKMENUITEM", "RADIOMENUITEM", "POPUPMENU", "MENU", "MENUBAR")
_ENTRY_ROLES = ("MENUITEM", "CHECKMENUITEM", "RADIOMENUITEM", "SEPARATOR")
_lock = threading.RLock()


# --- Where the user is ---

def layouts(plugin):
	"""The file of layouts of every program and website (claw/windowlearn.Layouts), in VisionClaw's data folder."""
	found = getattr(plugin, "_layouts", None)
	if found is None:
		found = plugin._layouts = W.Layouts(os.path.join(plugin.dataDir, W.FOLDER))
	return found


def lenses(plugin):
	found = getattr(plugin, "_lenses", None)
	if found is None:
		found = plugin._lenses = W.LensTable(os.path.join(plugin.dataDir, W.LENS_FILE))
	return found


def setting():
	"""How VisionClaw learns a window where the words name no mode: ask, quick or deep."""
	try:
		value = config.conf["visionClaw"]["learnMode"]
	except Exception:
		return W.ASK
	return value if value in W.SETTING else W.ASK


class Place:
	"""The window, dialog or page in front, as plain facts and NVDA's own objects. Made on NVDA's main thread."""

	def __init__(self, plugin, target="auto"):
		focus, window, document, app, title = accesstools._situation()
		self.focus, self.window = focus, window
		self.document = document if target != "window" else None
		self.program = (app or "").lower()
		module = _safe(lambda: window.appModule)
		self.product = _safe(lambda: module.productName, "") or ""
		self.windowClass = _safe(lambda: window.windowClassName, "") or ""
		role = getattr(_safe(lambda: window.role), "name", "") or ""
		self.site = ""
		if self.document is not None:
			address = _safe(lambda: fixruntime.pageAddress(self.document), "") or ""
			self.site = hostOf(address)
			self.ident = appaccess.pageId(address)
			self.title = title or address or "a page without a title"
			self.kind = "page"
		else:
			self.title = " ".join(str(_safe(lambda: window.name, "") or "").split()) or "a window without a title"
			self.ident = appaccess.windowId(self.windowClass, self.title, [name for name in (self.program, self.product) if name])
			self.kind = appaccess.kindOf(role, self.windowClass)
		box = _safe(lambda: plugin.windowBox(window))
		self.box = (box.left, box.top, box.left + box.width, box.top + box.height) if box is not None else None
		table = getattr(plugin, "appTypes", None)
		self.kinds = tuple(_safe(lambda: scope.types(self.program, {"web": self.document is not None}, table), None) or ())
		toolkit, _meaning = working.toolkitOf(self.windowClass)
		self.toolkit = toolkit
		# Whether NVDA reads what is in front in browse mode now.
		interceptor = _safe(lambda: focus.treeInterceptor)
		self.browse = interceptor is not None and not _safe(lambda: interceptor.passThrough, True)
		self.focusFacts = (getattr(_safe(lambda: focus.role), "name", "") or "", " ".join(str(_safe(lambda: focus.name, "") or "").split()))

	def same(self):
		"""Whether the user is still where this was made. Main thread."""
		_focus, window, document, _app, _title = accesstools._situation()
		if self.document is not None:
			return document is self.document
		return bool(_safe(lambda: window == self.window, False))


def privateReason(plugin, task):
	"""Why nothing is kept or recalled where the user is (claw/learnrules.py), or "". The request's own answer first;
	looked at again here, so that a tool called apart from a request is covered too. Where the place cannot be read it
	counts as private."""
	reason = getattr(task, "private", "") or ""
	if reason:
		return reason
	if debuglog.isPrivate():
		# Asked from a private chat (claw/chatprivate.py): nothing is kept about a window either.
		return "a private chat"
	try:
		never = getattr(getattr(plugin, "curator", None), "never", None)
		return learnrules.privateReason(onMain(learnedtools.placeNow, plugin), never) or ""
	except Exception as e:
		debuglog.error("layout", "Where the user is could not be read; it is taken for a private place", e)
		return "the place could not be judged"


def _versions():
	"""(NVDA's version, VisionClaw's version), each "" where it cannot be read."""
	nvda = ""
	try:
		import buildVersion
		nvda = str(buildVersion.version)
	except Exception:
		pass
	mine = ""
	try:
		mine = str(addonHandler.getCodeAddon().manifest["version"])
	except Exception:
		pass
	return nvda, mine


def nvdaKeys():
	"""NVDA's own keys that say where the user is, as the running NVDA has them now, with the user's own changes:
	{"title": key, "focus": key, "status": key}. The scripts' names are NVDA's (tests/nvda_commands.json). Main thread."""
	from .nvdatools import _commands
	wanted = {"title": "title", "reportCurrentFocus": "focus", "reportStatusLine": "status"}
	found = {}
	for command in _safe(_commands, []) or []:
		what = wanted.get(getattr(command, "scriptName", ""))
		if what and getattr(command, "keys", None) and what not in found:
			found[what] = command.keys[0]
	return found


# --- Deep: every object NVDA knows, asked one by one ---

def _box(obj):
	if _safe(lambda: obj.hasIrrelevantLocation, True):
		return None
	place = _safe(lambda: obj.location)
	if not place or place.width < 2 or place.height < 2:
		return None
	return (place.left, place.top, place.left + place.width, place.top + place.height)


def _name(obj):
	return " ".join(str(_safe(lambda: obj.name, "") or "").split())


def _askLight(item, obj):
	"""The facts of one object that cost little: what NVDA calls its kind, its place, its shortcut, its place among the
	things like it, and for a table its rows and columns. Never its value. Main thread; nothing here may raise."""
	role = item["role"]
	item["roleText"] = " ".join(str(_safe(lambda: obj.role.displayString, "") or "").split()) or W.roleWord(role)
	item["box"] = _box(obj)
	item["shortcut"] = " ".join(str(_safe(lambda: obj.keyboardShortcut, "") or "").split())
	info = _safe(lambda: obj.positionInfo) or {}
	if hasattr(info, "get") and info.get("indexInGroup"):
		item["group"] = (info.get("indexInGroup") or 0, info.get("similarItemsInGroup") or 0, info.get("level") or 0)
	if role in ("TABLE", "DATAGRID"):
		item["rows"], item["columns"] = _safe(lambda: obj.rowCount, 0) or 0, _safe(lambda: obj.columnCount, 0) or 0
	item["focusable"] = bool(_safe(lambda: obj.isFocusable, False))
	# NVDA's own word for an object that only lays out (NVDAObjects/__init__.py, presType_layout).
	item["layout"] = _safe(lambda: obj.presentationType == obj.presType_layout, False) is True
	if not item.get("name"):
		item["name"] = _name(obj)
	item["asked"] = True


def _askDeep(item, obj, document=None):
	"""Everything that can be found out about one object without touching it (deepquery.facts), and how it relates to
	others, each read guarded: a relation a program does not give is left out, never guessed. Never its value. Main
	thread; nothing here may raise."""
	_askLight(item, obj)
	facts = _safe(lambda: deepquery.facts(obj), {}) or {}
	for key in ("actions", "patterns", "framework", "windowClass", "controlId"):
		if facts.get(key):
			item[key] = facts[key]
	span = facts.get("range")
	if span:
		item["low"], item["high"] = span.get("low"), span.get("high")
	label = _safe(lambda: obj.labeledBy)
	if label is not None:
		item["labelledBy"] = _name(label)
	controlled = _safe(lambda: list(obj.controllerFor), []) or []
	names = [name for name in (_name(other) for other in controlled[:6]) if name]
	if names:
		item["controls"] = names
	# These two raise NotImplementedError on most objects (only IAccessible and the Java Access Bridge give them).
	to, back = _safe(lambda: obj.flowsTo), _safe(lambda: obj.flowsFrom)
	if to is not None and _name(to):
		item["flowsTo"] = _name(to)
	if back is not None and _name(back):
		item["flowsFrom"] = _name(back)
	if document is not None:
		# Whether NVDA would switch to focus mode here when the user asks for it (browseMode.py, shouldPassThrough).
		item["focusMode"] = _safe(lambda: document.shouldPassThrough(obj), False) is True


def _worthAsking(role, states, name):
	"""Whether an object is asked one by one: one that is showing and is something to use, or a part of the window.
	What only lays out, and plain text, is counted from what NVDA said of it at once."""
	if any(state in ("INVISIBLE", "OFFSCREEN", "DEFUNCT") for state in states):
		return False
	if role in W._HOLDERS or role in W._TEXTS:
		return False
	if role in W._GROUPS and not name:
		return False
	return True


def gather(plugin, task, place, deep=True):
	"""What NVDA knows of the window or page in front, as plain data for claw/windowlearn.fromObjects: (the objects,
	how many were asked one by one, how many were not because a limit was reached). deep: every object is asked in
	depth (deepquery.py and its relations); else only what costs little, for a question about one thing in a window
	that is not on file. Short turns on NVDA's main thread; the request can be stopped between them."""
	page = place.document is not None
	# How long each half takes is written to VisionClaw's log, so that the limits can be measured in real programs.
	began = time.monotonic()
	if page:
		task.emit("detail", "Reading every control of the page.")
		nodes = accesstools._pageNodes(task, place.document)
	else:
		task.emit("detail", "Reading every control NVDA knows in the window.")
		nodes = accesstools._windowNodes(task, place.window)
	read = time.monotonic() - began
	index = {id(node): at + 1 for at, node in enumerate(nodes)}
	raw, queue, perHolder, beyond = [], collections.deque(), {}, [0]
	for at, node in enumerate(nodes):
		role = str(node.get("role") or "UNKNOWN").upper()
		states = [str(state).upper() for state in node.get("states") or ()]
		if node.get("hidden"):
			states.append("INVISIBLE")
		# What NVDA calls it: its name, or on a page, for a link, a button or another kind that is named by the words inside
		# it, those words (claw/windowlearn.nodeName). Never its value, and never the content of a list or a region.
		name = W.nodeName(node, role, page)
		up = index.get(id(node.get("up"))) if node.get("up") is not None else None
		item = {"id": at + 1, "up": up, "role": role, "roleText": W.roleWord(role), "name": name, "states": states,
			"windowClass": node.get("windowClass") or "", "controlId": node.get("controlId") or 0, "asked": False}
		if page and node.get("landmark") and role not in W.LEAVES:
			# A landmark of a web page is a named part of it, whatever the element is.
			item["role"], item["roleText"] = "LANDMARK", "landmark"
			item["name"] = " ".join(part for part in (str(node.get("landmark")), name) if part)
			role, name = "LANDMARK", item["name"]
		raw.append(item)
		if not _worthAsking(role, states, name):
			continue
		if role in W._DATA:
			# Of the items of one list, tree or table the first few are asked; the rest are of the same kind.
			perHolder[up] = perHolder.get(up, 0) + 1
			if perHolder[up] > W.ITEMS_ASKED:
				beyond[0] += 1
				continue
		queue.append((item, node))
	total = len(queue)
	wanted = min(total, W.MAX_DEEP_OBJECTS)
	done = [0]
	document = place.document

	def objectOf(node):
		if node.get("obj") is not None:
			return node["obj"]
		key = node.get("key")
		if key is None or document is None:
			return None
		return _safe(lambda: document.getNVDAObjectFromIdentifier(int(key[0]), int(key[1])))

	def turn():
		end = time.monotonic() + accesstools.SLICE_SECONDS
		while queue and done[0] < wanted:
			item, node = queue.popleft()
			obj = objectOf(node)
			if obj is not None:
				try:
					if deep:
						_askDeep(item, obj, document)
					else:
						_askLight(item, obj)
				except Exception:
					# One object that cannot be asked is left as NVDA first said it; the rest go on.
					pass
			done[0] += 1
			if time.monotonic() > end:
				return False
		return True

	asking = time.monotonic()
	deadline = asking + W.DEEP_SECONDS
	told = 0
	while not onMain(turn):
		task.check()
		if time.monotonic() > deadline:
			break
		if done[0] - told >= 50:
			told = done[0]
			task.emit("detail", f"Asked NVDA about {done[0]} of {wanted} controls.")
	task.check()
	asked = time.monotonic() - asking
	left = max(0, total - done[0])
	if page:
		# A page is longer than what shows: where a thing is on the screen says nothing about where it is on the page.
		for item in raw:
			item.pop("box", None)
	else:
		# A list or a tree that gives none of its items as objects still says how many it has.
		holders = {item.get("up") for item in raw if item["role"] in W._DATA}
		for item, node in ((item, nodes[item["id"] - 1]) for item in raw
				if item["role"] in ("LIST", "TREEVIEW", "COMBOBOX", "DROPLIST") and item["id"] not in holders):
			count = _safe(lambda n=node: onMain(lambda: n["obj"].childCount), 0) or 0
			if count:
				item["items"] = count
	debuglog.log("layout", f"Gathered {len(raw)} objects of {place.title!r} in {read:.1f} s; {done[0]} of {total} worth asking were asked "
		f"{'in depth' if deep else 'lightly'} in {asked:.1f} s, {left} left at the limit; {beyond[0]} items of lists, trees and "
		f"tables not asked past the first {W.ITEMS_ASKED} of each; {len(nodes)} nodes read "
		f"(the walk stops at {accesstools.MAX_WINDOW_NODES} or {accesstools.WINDOW_SECONDS} s in a window); "
		f"{time.monotonic() - began:.1f} s in all.")
	return raw, done[0], left


def _focusId(raw, place):
	"""The id of the object that has the focus, among those gathered, or None."""
	role, name = place.focusFacts
	for item in raw:
		if "FOCUSED" in item.get("states", ()) and item["role"] == role and item.get("name") == name:
			return item["id"]
	for item in raw:
		if item["role"] == role and item.get("name") == name and name:
			return item["id"]
	return None


def mapFromObjects(plugin, task, place, deep=True):
	"""The window or page as a Map from NVDA's objects. deep: a deep look; else a light one, which is not kept."""
	raw, asked, left = gather(plugin, task, place, deep)
	things, texts, hidden = W.fromObjects(raw, place.box)
	nvda, mine = _versions()
	found = W.Map(place.program, place.title, place.ident, place.kind, W.DEEP, things, site=place.site, product=place.product,
		kinds=place.kinds, windowClass=place.windowClass, toolkit=place.toolkit, nvda=nvda, visionclaw=mine, asked=asked,
		found=asked + left, left=left, hidden=hidden, texts=texts, focus=_focusId(raw, place), browse=place.browse, light=not deep)
	if place.document is not None:
		switching = [item.get("name") or item.get("roleText") for item in raw if item.get("focusMode")]
		if switching:
			found.notes.append(
				f"On {W._count(len(switching), 'control')} of this page, Enter switches NVDA to focus mode, and Escape switches "
				f"back: {W._listed(switching, 6)}.")
		found.notes.append("For its landmarks and headings in order, say: explore this page.")
	return found


# --- Quick: the picture alone ---

def _picture(plugin, place):
	"""(the picture of the window in front, its place on the screen), or raises ToolError where none can be taken."""
	if _safe(curtain.isOn, False) is True:
		raise ToolError(W.CURTAIN_TEXT)
	box = place.box if place.box is not None else onMain(plugin.clawScreen.box, "window")
	try:
		return plugin._grab(box), box
	except Exception as e:
		raise ToolError(f"No picture of the window could be taken ({e}), so it cannot be learned from its picture.")


def _pictureItems(plugin, place, image, box):
	"""What plain code finds in the picture: the texts read in it and the icons, sorted into the areas the picture is
	divided into (overlay.py, layout.py), each with its place in the picture. No model is asked here."""
	from contentRecog import RecogImageInfo
	from . import overlay
	lines = ocr.recognize(image) if config.conf["visionClaw"].get("useOcr", True) else None
	recognizer = overlay.OverlayRecognizer(plugin, place.program, live=False, underCurtain=False, title=place.title)
	info = RecogImageInfo.createFromRecognizer(box[0], box[1], box[2] - box[0], box[3] - box[1], recognizer)
	result = recognizer._makeResult(image, lines or [], info)
	highlighted = ""
	try:
		at = overlay.findHighlighted(image, result.items)
		if at is not None:
			highlighted = result.items[at].get("plain") or result.items[at].get("name") or ""
	except Exception:
		pass
	return list(result.items), highlighted


def _crop(image, share_):
	"""A part of a picture, given as shares of it, with a little room around it."""
	width, height = image.size
	left, top, right, bottom = share_
	padX, padY = (right - left) * PAD_SHARE, (bottom - top) * PAD_SHARE
	return image.crop((
		max(0, int((left - padX) * width)), max(0, int((top - padY) * height)),
		min(width, int((right + padX) * width) + 1), min(height, int((bottom + padY) * height) + 1)))


def _prepared(image):
	return prepareImage(image, config.conf["visionClaw"]["detailSize"])


def _entry(plugin):
	return _safe(lambda: plugin.runtime.entry(VISION))


def _roleName(plugin):
	return policy.roleName(VISION, policy.isOneModel(plugin.runtime))


def asker(plugin, task, image):
	"""The way the questions of claw/windowlearn.py are put to the model that sees: one form, with the instructions for
	a picture, a part of the picture where one is named. Gives None where the model could not be asked, so that the
	other questions go on; a request the user stopped is still stopped."""
	llm = LLM(plugin.runtime, task)

	def ask(system, question, form, maxTokens, box=None):
		task.check()
		try:
			return llm.json(VISION, prompts.seeing(system), question, form, maxTokens=maxTokens,
				image=_prepared(_crop(image, box) if box else image))
		except LLMError as e:
			task.check()
			debuglog.error("layout", "The model that sees could not be asked a question about the window's picture", e)
			return None
	return ask


def _say(plugin, task):
	return lambda words: task.emit("talk", f"The {_roleName(plugin)} {words}")


def _sheet(task, heading, text):
	"""A section of the request's work sheet (claw/worksheet.py), where there is one. Never a fault."""
	sheet = getattr(task, "sheet", None)
	if sheet is not None and text:
		try:
			sheet.section(heading, text)
		except Exception:
			pass


def mapFromPicture(plugin, task, place, asked=""):
	"""The window as a Map from its picture alone: what plain code reads and finds in it, then the small questions to
	the model that sees. No object of NVDA is asked, and no page is read."""
	task.emit("detail", "Looking at the window's picture.")
	image, box = _picture(plugin, place)
	items, highlighted = _pictureItems(plugin, place, image, box)
	task.check()
	nvda, mine = _versions()
	found = W.Map(place.program, place.title, place.ident, place.kind, W.QUICK, W.fromPicture(items, image.size), site=place.site,
		product=place.product, kinds=place.kinds, windowClass=place.windowClass, toolkit=place.toolkit, nvda=nvda,
		visionclaw=mine, highlighted=highlighted, browse=place.browse)
	found.lens = W.lensFor(place.program, place.kinds, f"{place.product} {place.title}", asked, (), lenses(plugin))
	# The small questions (claw/windowlearn.askPicture). A model that cannot be asked leaves what plain code read.
	W.askPicture(found, asker(plugin, task, image), W.mayName(_entry(plugin)), asked, _say(plugin, task))
	_sheet(task, "What the picture's parts show", W.sheetText(found))
	return found


# --- Deep, plus vision: what NVDA does not tell ---

def nameUnnamed(plugin, task, found, place):
	"""Names for controls NVDA gives none, from their pictures, the way object names asks (claw/naming.py): the model's
	name, held against the text read in the control's own picture; where the two do not agree the name is a guess and
	is said as one. At most MAX_NAMED. Returns how many were named."""
	if place.box is None or _safe(curtain.isOn, False) is True:
		return 0
	wanted = [thing for thing in found.telling() if not thing.name and thing.box and thing.role not in W.LEAVES
		and thing.role not in W._GROUPS and naming.wanted(thing.role, thing.states, "")][:MAX_NAMED]
	if not wanted:
		return 0
	llm = LLM(plugin.runtime, task)
	width, height = place.box[2] - place.box[0], place.box[3] - place.box[1]
	named = 0
	for thing in wanted:
		task.check()
		left, top, right, bottom = thing.box
		screen = (int(place.box[0] + left * width), int(place.box[1] + top * height),
			int(place.box[0] + right * width), int(place.box[1] + bottom * height))
		try:
			image = plugin._grab(naming.pictureBox(thing.role, screen))
			answer = llm.json(VISION, prompts.seeing(working.NAME_SYSTEM), naming.question(thing.role), working.NAME_SCHEMA,
				maxTokens=24, image=_prepared(image))
			lines = ocr.recognize(image) if config.conf["visionClaw"].get("useOcr", True) else []
			read = " ".join(ocr.linesText(lines).split()) if lines else ""
			from .claw import audit
			model = audit.cleanName(answer.get("name") if isinstance(answer, dict) else answer)
			name, sure = naming.decide("" if naming.vague(model, thing.role) else model, read, "")
		except Exception as e:
			task.check()
			debuglog.error("layout", "A control without a name could not be named from its picture", e)
			continue
		if name:
			thing.name, thing.guess, thing.source = W._clean(name), not sure, W.BOTH
			named += 1
			task.emit("talk", f"The {_roleName(plugin)} looked at a {thing.roleText} without a name and calls it: {name}.")
	return named


def learn(plugin, task, place, mode, asked=""):
	"""Learn the window or page in front in one of the two modes, and return its Map. Nothing is pressed or changed."""
	if mode == W.QUICK:
		return mapFromPicture(plugin, task, place, asked)
	found = mapFromObjects(plugin, task, place, deep=True)
	roles = {thing.role for thing in found.things}
	found.lens = W.lensFor(place.program, place.kinds, f"{place.product} {place.title}", asked, roles, lenses(plugin))
	little = len(found.telling()) < LITTLE and place.document is None
	if little:
		# NVDA knows almost nothing here (a game, a window drawn by hand): what its picture shows is all there is.
		try:
			seen = mapFromPicture(plugin, task, place, asked)
		except ToolError as e:
			found.notes.append(f"NVDA knows almost nothing in this window, and its picture could not be looked at: {e}")
			return found
		start = max([thing.id for thing in found.things] or [0]) + 1
		for at, thing in enumerate(seen.things):
			thing.id = start + at
		found.things += seen.things
		found._byId = found._regions = None
		found.parts, found.main, found.chart, found.game = seen.parts, seen.main, seen.chart, seen.game
		found.highlighted = seen.highlighted
		found.mode = W.QUICK
		found.notes.insert(0, W.LITTLE_KNOWN)
		return found
	try:
		nameUnnamed(plugin, task, found, place)
		if any(thing.role in ("CHART", "CANVAS") for thing in found.things) and W.wantsChart(found, asked) and place.document is None:
			image, _box_ = _picture(plugin, place)
			chart = next((thing for thing in found.things if thing.role == "CHART" and thing.box), None)
			W.askChart(found, asker(plugin, task, image), chart.box if chart is not None else None, W.mayName(_entry(plugin)))
	except ToolError:
		pass  # no picture now (the screen curtain): what NVDA said stands as it is
	if found.lens is not None and found.lens.name == "math editor":
		found.notes.append(_mathNote())
	return found


def _mathNote():
	"""Whether NVDA has an add-on that reads mathematics, read from the add-ons that are installed, never assumed."""
	try:
		from .claw import addons as addonsModule
		names = [f"{getattr(addon, 'name', '')} {getattr(addon, 'summary', '')}".strip() for addon in onMain(accesstools.installedAddons)
			if getattr(addon, "state", addonsModule.ON) == addonsModule.ON]
	except Exception:
		return "Whether NVDA has an add-on that reads mathematics could not be found out."
	readers = [name.split(" ", 1)[-1] or name for name in names if "math" in name.lower()]
	if readers:
		return f"NVDA has an add-on that may read mathematics here: {W._listed(readers)}."
	return "None of NVDA's add-ons that are running names mathematics, so an expression may be read only as its plain text."


# --- Keeping, recalling ---

def keep(plugin, task, found):
	"""Write a learned window to its program's file, and one line to the program's learning scratchpad. Returns the
	sentence about the file. In a private place nothing is kept, and that is said."""
	reason = privateReason(plugin, task)
	if reason:
		return W.PRIVATE_TEXT.format(reason=reason)
	with _lock:
		written, note = layouts(plugin).keep(found)
	if written:
		_scratch(plugin, found)
	debuglog.log("layout", f"Layout of {found.title!r} ({found.mode}): {'kept' if written else 'not kept'}. {note}")
	return W.storedText(written, note, found)


def _scratch(plugin, found):
	"""One line on the learning scratchpad of the program: what VisionClaw knows of this window's layout. It takes the
	place of the line written before for the same window. Only where the user lets VisionClaw keep scratchpads."""
	pads = getattr(plugin, "pads", None)
	if pads is None or not _safe(scratchtools._keeping, False):
		return
	try:
		program = onMain(scratchtools.subjectNow) or found.site or found.program
		# Never what was typed: the title as it is kept (claw/windowlearn.keptCopy).
		pads.learn(program, W.scratchLine(found), scratchpad.BY_VISIONCLAW, f"the layout of {W.keptCopy(found).title}")
	except Exception as e:
		debuglog.error("layout", "The program's scratchpad line could not be written", e)


def byProduct(plugin, task, found, ident, title, kind):
	"""After the accessibility inspection of a window or page ("learn this window", appaccesstools.remember): its layout
	as far as the inspection read it is kept too, as the lesser record: kinds, names and what holds what, from the
	controls the inspection has read already, with nothing asked again; no places and no shortcuts. The owner said on
	2026-11-23 that it is to be kept ("Yes, keep it"). A quick or a deep look takes its place, and it never takes
	theirs; nothing is kept in a private place. Never a fault: it only adds."""
	try:
		if privateReason(plugin, task):
			return
		page = found.kind == "page"
		index = {id(node): at + 1 for at, node in enumerate(found.nodes)}
		raw = []
		for at, node in enumerate(found.nodes):
			role = str(node.get("role") or "UNKNOWN").upper()
			states = [str(state).upper() for state in node.get("states") or ()] + (["INVISIBLE"] if node.get("hidden") else [])
			name = W.nodeName(node, role, page)
			item = {"id": at + 1, "up": index.get(id(node.get("up"))) if node.get("up") is not None else None, "role": role,
				"roleText": W.roleWord(role), "name": name, "states": states, "windowClass": node.get("windowClass") or "",
				"controlId": node.get("controlId") or 0, "asked": False}
			if page and node.get("landmark") and role not in W.LEAVES:
				item["role"], item["roleText"] = "LANDMARK", "landmark"
				item["name"] = " ".join(part for part in (str(node.get("landmark")), name) if part)
			raw.append(item)
		things, texts, hidden = W.fromObjects(raw, None)
		if not things:
			return
		nvda, mine = _versions()
		learned = W.Map(found.scope.get("app") or "", title, ident, kind, W.DEEP, things, site=found.scope.get("site") or "",
			nvda=nvda, visionclaw=mine, found=len(raw), hidden=hidden, texts=texts, light=W.INSPECTED)
		with _lock:
			written, note = layouts(plugin).keep(learned)
		debuglog.log("layout", f"The layout of {title!r} as the accessibility inspection read it: {'kept' if written else 'not kept'}. {note}")
	except Exception as e:
		debuglog.error("layout", "The layout the accessibility inspection read could not be kept", e)


# --- A menu of the menu bar, opened to be read ---

def menusOf(window):
	"""The menus of a window's menu bar as NVDA knows them: [(name, object)]. Main thread."""
	return [(node["name"], node["obj"]) for node in fixruntime.windowNodes(window, limit=400, seconds=0.5)
		if node.get("role") == "MENUITEM" and node.get("name") and (node.get("up") or {}).get("role") == "MENUBAR"]


def inMenu():
	"""Whether NVDA's focus is in a menu or on the menu bar. Main thread."""
	return (getattr(_safe(lambda: api.getFocusObject().role), "name", "") or "") in _MENU_ROLES


def _menuEntry(obj):
	role = getattr(_safe(lambda: obj.role), "name", "") or ""
	return {"role": role, "name": " ".join(str(_safe(lambda: obj.name, "") or "").split()),
		"shortcut": " ".join(str(_safe(lambda: obj.keyboardShortcut, "") or "").split()),
		"states": [getattr(state, "name", str(state)) for state in (_safe(lambda: obj.states, ()) or ())]}


def menuEntries(item):
	"""The entries of the menu that is open now, as plain facts: those around NVDA's focus, else those the menu's own
	item holds (as some programs give them). Never a value. Main thread."""
	focus = api.getFocusObject()
	holder = None
	if (getattr(_safe(lambda: focus.role), "name", "") or "") in _ENTRY_ROLES:
		holder = _safe(lambda: focus.parent)
	children = list(_safe(lambda: holder.children, []) or []) if holder is not None else []
	if not children:
		for child in list(_safe(lambda: item.children, []) or []):
			role = getattr(_safe(lambda: child.role), "name", "") or ""
			if role in ("POPUPMENU", "MENU"):
				children = list(_safe(lambda: child.children, []) or [])
				break
			if role in _ENTRY_ROLES:
				children.append(child)
	return [_menuEntry(child) for child in children if (getattr(_safe(lambda: child.role), "name", "") or "") in _ENTRY_ROLES]


def openEntry():
	"""The entry of an open menu that has NVDA's focus, as plain facts, or None where the focus is in no open menu (on
	the menu bar itself, or outside any menu). Main thread."""
	focus = api.getFocusObject()
	role = getattr(_safe(lambda: focus.role), "name", "") or ""
	parent = getattr(_safe(lambda: focus.parent.role), "name", "") or ""
	if role not in _ENTRY_ROLES or role == "SEPARATOR" or parent == "MENUBAR":
		return None
	return _menuEntry(focus)


def openMenu(task, window, subject):
	"""Open one menu of the window's menu bar with its own action and leave it open, for a click on it: the way NVDA
	itself opens it, never the mouse first. Found inside NVDA on 2026-11-25: Notepad's File menu clicked with the mouse
	right after the question did not open, and the answer could only say that the picture had not changed. Returns the
	sentence, said from NVDA's focus afterwards; None where the menu bar has no menu of that name."""
	menus = _safe(lambda: onMain(menusOf, window), []) or []
	index = W.menuIndex(subject, [name for name, _obj in menus])
	if index is None:
		return None
	name, item = menus[index]
	onMain(fixruntime.pressObject, item)
	end = time.monotonic() + MENU_WAIT
	while onMain(openEntry) is None and time.monotonic() < end:
		task.check()
		time.sleep(0.1)
	time.sleep(MENU_SETTLE)
	focused = _safe(lambda: onMain(openEntry))
	debuglog.log("layout", f"Opened the menu {name!r} of the menu bar with its own action; NVDA's focus: {focused!r}.")
	return W.openedMenuText(name, focused)


def readMenu(task, place, subject):
	"""Open one menu of the window's menu bar to read it, and close it again with Escape. Returns the sentence."""
	menus = onMain(menusOf, place.window)
	index = W.menuIndex(subject, [name for name, _obj in menus])
	if index is None:
		# That there is no such menu, and which menus there are, is the answer to the question, not a failure (found inside
		# NVDA on 2026-11-25: "what's in the ship menu" asked the user what to do, and the answer dropped the menus).
		return W.noMenuText(subject, [name for name, _obj in menus])
	name, item = menus[index]
	entries, closed = [], False
	try:
		onMain(fixruntime.pressObject, item)
		end = time.monotonic() + MENU_WAIT
		while not onMain(inMenu) and time.monotonic() < end:
			task.check()
			time.sleep(0.1)
		time.sleep(MENU_SETTLE)
		entries = onMain(menuEntries, item)
	finally:
		# Whatever happened, Escape is pressed until the focus is out of the menu, and no more often than that.
		for _press in range(MENU_ESCAPES):
			if not _safe(lambda: onMain(inMenu), True):
				break
			_safe(lambda: onMain(computertools.pressEscape))
			time.sleep(MENU_SETTLE)
		closed = not _safe(lambda: onMain(inMenu), True)
	debuglog.detail("layout", f"Read the menu {name!r}: {len(entries)} entries; closed: {closed}.")
	return W.menuText(name, entries, closed)


def passages(plugin, question=""):
	"""The lines of the file of the program or website the user is in, as look_up's passages, each saying which window
	it is about and when it was learned (prompts.LAYOUT_HELP goes with an answer worded from them). [] where nothing
	was learned there, and in a private place. Never a fault."""
	try:
		from .claw import lookup
		place = onMain(Place, plugin)
		if not (place.program or place.site):
			return []
		lines = W.passageLines(layouts(plugin), place.program, place.site)
		if not lines:
			return []
		where = f"the website {place.site}" if place.site else f"the program {place.program}"
		origin = W.ORIGIN.format(where=where)
		return [lookup.Passage(lookup.APP, title, text, origin, lead=True, gate=W.GATE) for title, text in lines]
	except Exception as e:
		debuglog.error("layout", "The layouts could not be given to look_up", e)
		return []


def stepLines(plugin, query):
	"""The lines of the learned layout of the window in front about the thing a step names (claw/windowlearn.stepLines),
	for the model that fills in the step's form; only while worksheet.LAYOUT_ON. [] where nothing was learned of this
	window, and in a private place. Read on the request's worker thread; never a fault."""
	try:
		from .claw import worksheet
		if not worksheet.LAYOUT_ON:
			return []
		place = onMain(Place, plugin)
		if not (place.program or place.site) or privateReason(plugin, None):
			return []
		return W.stepLines(layouts(plugin).read(place.ident, place.program, place.site), query)
	except Exception as e:
		debuglog.error("layout", "The learned layout could not be given to a step", e)
		return []


def contextText(plugin):
	"""One sentence for the model that chooses, where the user is in a program whose windows VisionClaw has learned
	the layout of. "" elsewhere and in a private place. Read on the request's worker thread; never a fault."""
	try:
		place = onMain(Place, plugin)
		if not (place.program or place.site):
			return ""
		known = layouts(plugin).known(place.program, place.site)
		return W.knownText(known, place.program, place.site, place.ident)
	except Exception as e:
		debuglog.error("layout", "The layouts could not be told to the model that chooses", e)
		return ""


def refresh(plugin):
	"""Before each request: whether a layout was told a moment ago, and whether a tour is open, so that the short words
	that follow ("more", "only the keys", "next") are taken as being about it (claw/windowlearn.setState)."""
	told = getattr(plugin, "layoutTold", 0) or 0
	tour = getattr(plugin, "layoutTour", None)
	W.setState(told=bool(told) and time.monotonic() - told <= W.TOLD_SECONDS, touring=tour is not None)


# --- The tool ---

def register(plugin, add, text):
	"""The tool for learning how a window is laid out. add and text are the helpers of nvdatools.build."""

	def chooseMode(wanted, place, known):
		"""The mode for a window that is to be learned: the one the words name, else the setting, else the user."""
		if wanted in W.MODES:
			return wanted
		chosen = setting()
		if chosen in W.MODES:
			return chosen
		# Translators: The choices when VisionClaw asks how to learn a window.
		answer = plugin.clawAsk(W.ASK_MODE, [_("A quick look"), _("A deep look"), _("Not now")])
		if answer == 0:
			return W.QUICK
		if answer == 1:
			return W.DEEP
		raise UserSaidNo()

	def told(found):
		"""A layout was just told: the short words that follow are about it, and it is what they are answered from."""
		plugin.layoutTold = time.monotonic()
		plugin.layoutMap = found
		W.setState(told=True)

	def current(task, place, wish, asked, light=False):
		"""The window in front as a Map for an answer, and the sentence about the file ("" where nothing was written):
		the one told a moment ago where the user is still there; else the one on file; else learned now. A mode named
		in the words, or "again", learns anew. light: for a question about one thing, a window that is not on file is
		looked at through NVDA without the deep query, and not kept."""
		mode = wish.get("mode") or ""
		fresh = wish.get("fresh") or (wish["do"] == W.LEARN)
		private = privateReason(plugin, task)
		last = getattr(plugin, "layoutMap", None)
		if last is not None and last.light and not light:
			# What was only looked up for one thing is not the window learned.
			last = None
		if not fresh and not mode and last is not None and W.identKey(last.ident) == W.identKey(place.ident) \
				and last.program == place.program and time.monotonic() - (getattr(plugin, "layoutTold", 0) or 0) <= W.TOLD_SECONDS:
			return last, ""
		onFile = None if private else layouts(plugin).read(place.ident, place.program, place.site)
		if onFile is not None and not fresh and (not mode or onFile.mode == mode):
			onFile.kinds = onFile.kinds or place.kinds
			onFile.lens = W.lensFor(place.program, place.kinds, f"{place.product} {place.title}", asked,
				{thing.role for thing in onFile.things}, lenses(plugin))
			onFile.notes.append("Say: learn this window again, where it has changed.")
			return onFile, ""
		if light and not mode and not fresh:
			found = mapFromObjects(plugin, task, place, deep=False)
			if len(found.telling()) >= LITTLE or place.document is not None:
				found.notes.append("This was looked up in what NVDA knows now and is not kept; say: deep learn this window, to keep its layout.")
				return found, ""
			found = learn(plugin, task, place, W.QUICK, asked)
			return found, keep(plugin, task, found)
		found = learn(plugin, task, place, chooseMode(mode, place, onFile), asked)
		return found, keep(plugin, task, found)

	def learnLayout(task, asked):
		wish = W.wish(asked) or {"do": W.SAY, "mode": W.modeOf(asked), "subject": "", "fresh": False}
		do = wish["do"]
		tour = getattr(plugin, "layoutTour", None)
		# The tour's own words: no window is looked at again.
		if do in (W.NEXT, W.BACK, W.STOP) or (do == W.REGION and tour is not None and W.state()["touring"]):
			if tour is None:
				return "No tour is open. Say: give me a tour of this window."
			if do == W.STOP:
				plugin.layoutTour = None
				W.setState(touring=False)
				return f"The tour of {tour.found.title} is ended. What was learned of it stays."
			said = tour.next() if do == W.NEXT else tour.back() if do == W.BACK else tour.goTo(wish.get("subject") or "")
			if said is None:
				return f"The tour has no part called {wish.get('subject')}. Say next, go back, or stop the tour."
			return said
		place = onMain(Place, plugin, W.targetOf(asked))
		if not (place.program or place.site):
			raise ToolError("VisionClaw could not tell which program or website this is, so its layout cannot be learned.")
		if do == W.FORGET:
			return forget(task, place, wish, asked)
		if do == W.CHANGED:
			return changed(task, place, wish, asked)
		if do == W.MENU:
			return readMenu(task, place, wish.get("subject") or "")
		light = do in (W.WHERE, W.NEAR, W.REGION)
		found, stored = current(task, place, wish, asked, light)
		task.check()
		focus_ = place.focusFacts if do in (W.SAY, W.LEARN, W.MORE, W.WHERE) else None
		if do in (W.LEARN, W.SAY):
			answer = W.overview(found, focus_, stored)
		elif do == W.MORE:
			answer = W.more(found, focus_)
		elif do == W.KEYS:
			answer = W.keysText(found, onMain(nvdaKeys))
		elif do == W.LAYOUT:
			answer = W.layoutText(found)
		elif do == W.RELATIONS:
			answer = W.relationsText(found)
		elif do == W.WHERE:
			answer = W.whereText(found, wish.get("subject") or "", focus_)
		elif do == W.NEAR:
			answer = W.nearText(found, wish.get("subject") or "", wish.get("side") or "")
		elif do == W.REGION:
			region = W.regionAsked(found, wish.get("subject") or "")
			answer = W.regionText(found, region) if region is not None else W.whereText(found, wish.get("subject") or "")
		else:
			plugin.layoutTour = W.Tour(found)
			W.setState(touring=True)
			answer = plugin.layoutTour.start()
		if stored and do not in (W.LEARN, W.SAY):
			answer = f"{answer} {stored}"
		told(found)
		debuglog.detail("layout", f"{do} for {found.title!r} ({found.mode}, {len(found.things)} things, from memory: {found.fromMemory}).")
		return answer

	def changed(task, place, wish, asked):
		"""What is different since the window was learned: it is learned anew in the same way, and the two are compared."""
		if privateReason(plugin, task):
			return W.PRIVATE_TEXT.format(reason=privateReason(plugin, task))
		before = layouts(plugin).read(place.ident, place.program, place.site)
		if before is None:
			return (f"VisionClaw has not learned how {place.title} is laid out, so there is nothing to compare with. "
				"Say: deep learn this window.")
		now = learn(plugin, task, place, wish.get("mode") or before.mode, asked)
		said = W.changedText(before, now)
		stored = keep(plugin, task, now)
		told(now)
		return " ".join(part for part in (said, stored) if part)

	def forget(task, place, wish, asked):
		"""Forgetting what was learned: this window, every window of this program, or every layout; always asked about."""
		store = layouts(plugin)
		known = store.known(place.program, place.site)
		where = f"the website {place.site}" if place.site else f"the program {place.program}"
		everything = wish.get("subject") == "all"
		mine = [entry for entry in known if W.identKey(entry[3]) == W.identKey(place.ident)]
		# "Forget the layout of this window" is this window; "of this program" is every window of it.
		only = bool(mine) and W._WINDOW_ONLY.search(str(asked or "").lower()) is not None and len(known) > 1
		if everything:
			# Translators: Asked before every layout VisionClaw learned is forgotten.
			question = _("Forget how every window VisionClaw learned is laid out, of every program? The files of layouts are deleted.")
		elif not known:
			return f"VisionClaw has learned no layout of {where}, so nothing was forgotten."
		elif only:
			# Translators: Asked before the layout VisionClaw learned of one window is forgotten.
			question = _("Forget how the window {title} of {where} is laid out?").format(title=place.title, where=where)
		else:
			# Translators: Asked before the layouts VisionClaw learned of one program are forgotten.
			question = _("Forget how the {count} windows of {where} that VisionClaw learned are laid out?").format(
				count=len(known), where=where)
		# Translators: The choices before learned layouts are forgotten.
		if plugin.clawAsk(question, [_("Forget"), _("Keep")]) != 0:
			raise UserSaidNo()
		plugin.layoutTour, plugin.layoutMap, plugin.layoutTold = None, None, 0
		W.setState(told=False, touring=False)
		if everything:
			gone = store.forgetAll()
			return f"Forgot every layout: {W._count(gone, 'file')} of layouts deleted."
		if only:
			store.forget(place.ident, place.program, place.site)
			return f"Forgot how the window {place.title} of {where} is laid out. The other windows learned of it stay."
		gone = store.forget(None, place.program, place.site)
		return f"Forgot how {W._count(gone, 'window')} of {where} {'is' if gone == 1 else 'are'} laid out."

	add(W.TOOL,
		"learn how the window, dialog or web page in front is laid out, quickly from its picture or deeply by asking NVDA "
		"about every control, and say it for a blind person: its parts, what is in each, its keyboard shortcuts, what is "
		"next to what; also more detail, only the keys, where a named thing is, what changed, a tour part by part, or "
		"forgetting it",
		learnLayout, {"asked": text("what the user asked for, in their own words", maxLength=600, auto=True)},
		looks=True, title="Learning how this window is laid out", tell=VERBATIM)
