# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the window of Goose Desktop, an AI agent for programs, made usable with NVDA. NVDA loads this module by
# itself for the program goose.exe and only there; nothing of NVDA or of Goose is changed. What each part of the window
# is and what is said is plain code in globalPlugins/visionClaw/claw/goosewindow.py, tried against the real Goose
# (tests/live_goosewindow.py).
#
# How NVDA is reached, read in NVDA 2026.3.1's source (nvda-source):
# - NVDA asks an app module's chooseNVDAObjectOverlayClasses for every object of the program (NVDAObjects/__init__.py), so
#   the classes here give names, kinds and states for the focus and the navigator object.
# - In browse mode NVDA reads its own copy of the page (virtualBuffers/gecko_ia2.py). Which class does that is asked of
#   the document (NVDAObjects/IAccessible/chromium.py, Document.treeInterceptorClass); the one here is derived from
#   NVDA's. Every control's facts pass through TextInfo._normalizeControlField, and quick navigation asks
#   _searchableAttribsForNodeType which parts are of a kind.
# - Goose tells nobody when an answer comes, so the window is looked at while Goose is in front or at work, on NVDA's main
#   thread, a short look at a time.
# In Linda, on Linux, the same window is read through AT-SPI: globalPlugins/visionClaw/onlinux/goosepage.py has the parts
# that differ there. The rest of this file is the same on both.
# Nothing here may let an error reach NVDA: a fault is logged and NVDA's own way is used.

import sys
import time

import addonHandler
import appModuleHandler
import config
import controlTypes
import core
import gui
import speech
import ui
import wx
from logHandler import log
from scriptHandler import script
from virtualBuffers import VBufStorage_findMatch_notEmpty, VBufStorage_findMatch_word

from globalPlugins.visionClaw.claw import goosewindow as G

LINUX = sys.platform.startswith("linux")
if LINUX:
	from globalPlugins.visionClaw.onlinux import goosepage as P
	Document, Ia2Web = P.Document, P.ChromiumObject
else:
	import IAccessibleHandler
	from NVDAObjects.IAccessible.chromium import Document
	from NVDAObjects.IAccessible.ia2Web import Ia2Web

addonHandler.initTranslation()

Role, State = controlTypes.Role, controlTypes.State
# Translators: The category of VisionClaw's keys in Goose's window, in NVDA's Input gestures dialog.
CATEGORY = _("VisionClaw in Goose")
# How often the window is looked at: in front, while Goose works behind another program, and after a key in the message box.
FRONT_MS, BEHIND_MS, KEY_MS = 700, 2000, 120
# A look that takes longer than this many seconds is made less often, so that NVDA stays quick on a slow computer.
SLOW = 0.15
# One look in this many is a whole one, for a window drawn inside one of Goose's pages.
WHOLE = 8
# Alt+3 pressed again within this many seconds goes one message further back.
AGAIN_SECONDS = 15
# The names given to controls are kept this long, because NVDA asks for the same one several times while it speaks a line.
KEEP_SECONDS = 2
NAMED = (Role.EDITABLETEXT, Role.COMBOBOX, Role.SPINBUTTON, Role.SWITCH, Role.RADIOBUTTON, Role.CHECKBOX, Role.BUTTON, Role.TOGGLEBUTTON, Role.MENUBUTTON)
CHILDID_SELF, OBJID_CLIENT = 0, -4


if LINUX:
	nodeOf = P.nodeOf
else:
	def _children(acc):
		return G.comChildren(acc, IAccessibleHandler.IA.IAccessible)

	def _parent(acc):
		return G.comParent(acc, IAccessibleHandler.IA.IAccessible)

	NEAR = (_children, _parent, IAccessibleHandler.normalizeIAccessible)

	def nodeOf(obj):
		return G.ComNode(obj.IAccessibleObject, NEAR)


def _attributes(obj):
	return P.attributesOf(obj) if LINUX else obj.IA2Attributes


def _fault(what):
	log.debugWarning(f"VisionClaw, Goose's window: {what} failed", exc_info=True)


def _whose(klass):
	who = G.whose(klass)
	if not who:
		return ""
	# Translators: Whose message it is in a chat with Goose: the user's own, or Goose's.
	return _("You") if who == "user" else _("Goose")


# Translators: What a message in a chat with Goose is called, after whose it is: "Goose message".
MESSAGE = _("message")


class GooseThing(Ia2Web):
	"""An object of Goose's window, for the focus and the navigator object."""

	def _get__gooseClass(self):
		try:
			return _attributes(self).get("class", "")
		except Exception:
			return ""

	def _get__gooseClicks(self):
		return super().role == Role.SECTION and G.clickRole(self._gooseClass)

	def _get_role(self):
		role = super().role
		if role == Role.SECTION:
			klass = self._gooseClass
			if G.clickRole(klass):
				return Role.BUTTON
			if G.isOverlay(klass):
				# Not Role.DIALOG: NVDA leaves browse mode for what is in a dialog (browseMode.py, APPLICATION_ROLES), and
				# the text of these windows is there to be read. It is said as a dialog all the same (roleText).
				return Role.GROUPING
			if G.whose(klass):
				return Role.REGION
		return role

	def _get_roleText(self):
		klass = self._gooseClass
		if G.isOverlay(klass):
			return Role.DIALOG.displayString
		return MESSAGE if G.whose(klass) else super().roleText

	def _get_name(self):
		name = super().name
		try:
			role, klass = self.role, self._gooseClass
			if role in NAMED and not self._gooseClicks:
				new, more = G.nameOf(nodeOf(self))
				return new or (f"{name}, {more}" if name and more else name or more)
			if self._gooseClicks:
				return G.areaName(nodeOf(self))
			if G.isOverlay(klass):
				return G.overlayTitle(nodeOf(self))
			return _whose(klass) or name
		except Exception:
			_fault("naming an object")
			return name

	def _get_value(self):
		value = super().value
		if not value and self.role == Role.COMBOBOX:
			try:
				return G.valueOf(nodeOf(self)) or value
			except Exception:
				_fault("reading what a list has chosen")
		return value

	def _get_states(self):
		states = super().states
		klass = self._gooseClass
		if G.chosen(klass) or G.clickRole(klass) and G.isOpen(_Klass(klass)):
			states = set(states) | {State.SELECTED}
		return states


class _Klass:
	"""Only the class names, for what needs nothing else."""

	def __init__(self, klass):
		self.klass = klass


class GooseBox(Ia2Web):
	"""The message box. While the list that / and @ open is there, the arrow keys move in that list, and what they reach is
	said; NVDA would say the line of the box again."""

	def script_vcList(self, gesture):
		module = self.appModule
		if getattr(module, "hasList", False):
			gesture.send()
			core.callLater(KEY_MS, module.lookSoon)
			return
		usual = getattr(self, "script_caret_moveByLine", None)
		if usual is None:
			gesture.send()
		else:
			usual(gesture)

	def event_typedCharacter(self, ch):
		super().event_typedCharacter(ch)
		core.callLater(KEY_MS * 2, self.appModule.lookSoon)

	__gestures = {"kb:upArrow": "vcList", "kb:downArrow": "vcList"}


def _pageClass(base):
	"""NVDA's class for the page in browse mode, with Goose's window understood. Made once for each class NVDA gives."""
	if base in _pages:
		return _pages[base]

	class GooseText(base.TextInfo):
		def _normalizeControlField(self, attrs):
			attrs = super()._normalizeControlField(attrs)
			try:
				_field(self.obj, attrs)
			except Exception:
				_fault("a control in browse mode")
			return attrs

	class GoosePage(base):
		TextInfo = GooseText

		def _searchableAttribsForNodeType(self, nodeType):
			found = super()._searchableAttribsForNodeType(nodeType)
			if LINUX:
				return found  # what is added there is found by _iterNodesByType
			extra = None
			if nodeType == "button":
				extra = {
					"IAccessibleAction_click": [VBufStorage_findMatch_notEmpty],
					"IAccessible2::attribute_class": [VBufStorage_findMatch_word(part) for part in G.CLICK_WORDS]}
			elif nodeType == "landmark":
				extra = {"IAccessible2::attribute_class": [VBufStorage_findMatch_word(part) for part in G.MESSAGE_WORDS]}
			if extra is None or not found:
				return found
			return (list(found) if isinstance(found, (list, tuple)) else [found]) + [extra]

		if LINUX:
			def _iterNodesByType(self, nodeType, direction="next", pos=None):
				return P.ofKind(self, super()._iterNodesByType(nodeType, direction, pos), nodeType, direction, pos)

	_pages[base] = GoosePage
	return GoosePage


_pages = {}
_names = {}


def _named(document, attrs):
	"""(name, addition) of a control of NVDA's copy of the page, kept for a moment."""
	where = int(attrs["controlIdentifier_docHandle"]), int(attrs["controlIdentifier_ID"])
	now = time.monotonic()
	known = _names.get(where)
	if known is None or now - known[0] > KEEP_SECONDS:
		if len(_names) > 300:
			_names.clear()
		if LINUX:
			node = P.partOf(document, where)
		else:
			obj = document.getNVDAObjectFromIdentifier(*where)
			node = nodeOf(obj) if obj is not None else None
		known = _names[where] = (now, node, {})
	return known[1], known[2]


def _classOf(document, attrs):
	"""The class names of a control of NVDA's copy of the page. Linda's copy has them not, so there Goose is asked."""
	if not LINUX:
		return attrs.get("IAccessible2::attribute_class") or ""
	if attrs.get("role") != Role.SECTION and attrs.get("role") not in NAMED:
		return ""
	node = _named(document, attrs)[0]
	return node.klass if node is not None else ""


def _field(document, attrs):
	klass = _classOf(document, attrs)
	role = attrs.get("role")
	states = attrs.get("states")
	if role == Role.SECTION:
		if G.whose(klass):
			attrs.update(role=Role.REGION, roleText=MESSAGE, name=_whose(klass), alwaysReportName=True)
		elif G.isOverlay(klass):
			node, kept = _named(document, attrs)
			if node is not None:
				if "title" not in kept:
					kept["title"] = G.overlayTitle(node)
				attrs.update(role=Role.DIALOG, name=kept["title"], alwaysReportName=True)
		elif G.clickRole(klass, ("atspi::action_click" if LINUX else "IAccessibleAction_click") in attrs):
			attrs["role"] = Role.BUTTON
			states.discard(State.CLICKABLE)
			if G.isOpen(_Klass(klass)):
				states.add(State.SELECTED)
		elif G.isInner(klass):
			states.discard(State.CLICKABLE)
		return
	if role not in NAMED:
		return
	if G.chosen(klass):
		states.add(State.SELECTED)
	node, kept = _named(document, attrs)
	if node is None:
		return
	if "name" not in kept:
		kept["name"] = G.nameOf(node)
	new, more = kept["name"]
	if new or more:
		attrs["name"] = new or more
		attrs["alwaysReportName"] = True


class GooseDocument(Document):
	def _get_treeInterceptorClass(self):
		base = super().treeInterceptorClass
		try:
			if hasattr(base, "_searchableAttribsForNodeType") and hasattr(base.TextInfo, "_normalizeControlField"):
				return _pageClass(base)
		except Exception:
			_fault("the page's class")
		return base


class AppModule(appModuleHandler.AppModule):
	scriptCategory = CATEGORY

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self.window = 0  # the part of Goose's window that holds the page
		self.watch = G.Watch()
		self.hasList = False
		self._timer = None
		self._front = False
		self._closed = False
		self._pause = 1
		self._read = (0, 0)
		self._faults = 0
		self._count = 0

	def terminate(self):
		self._closed = True
		self._stopTimer()
		super().terminate()

	# --- What NVDA asks for each object ---

	def chooseNVDAObjectOverlayClasses(self, obj, clsList):
		try:
			if not P.isPart(clsList) if LINUX else Ia2Web not in [part for cls in clsList for part in cls.__mro__]:
				return
			if P.isPage(obj, clsList) if LINUX else any(issubclass(cls, Document) for cls in clsList):
				clsList.insert(0, GooseDocument)
				return
			clsList.insert(0, GooseThing)
			if obj.role == Role.EDITABLETEXT and _attributes(obj).get("id") == G.MESSAGE_BOX:
				clsList.insert(0, GooseBox)
		except Exception:
			_fault("choosing how an object is read")

	# --- Looking at the window ---

	def event_gainFocus(self, obj, nextHandler):
		try:
			window = (P.pageOf(obj) if LINUX else obj.windowHandle) if isinstance(obj, Ia2Web) else None
			if window is not None and window != self.window:
				self.window = window
				self.watch = G.Watch()
				self.lookSoon()
		except Exception:
			_fault("the focus")
		nextHandler()

	def event_appModule_gainFocus(self):
		self._front = True
		self._next(KEY_MS)

	def event_appModule_loseFocus(self):
		self._front = False

	def _stopTimer(self):
		timer, self._timer = self._timer, None
		if timer is not None:
			try:
				timer.Stop()
			except Exception:
				pass

	def _next(self, wait):
		self._stopTimer()
		if not self._closed:
			self._timer = wx.CallLater(wait, self._tick)

	def lookSoon(self):
		self._next(1)

	def _tick(self):
		self._timer = None
		if self._closed or self.sleepMode:
			return
		began = time.monotonic()
		try:
			self._count += 1
			look = self.look(whole=self._count % WHOLE == 0)
			if look is not None:
				self._tell(look)
			self._faults = 0
		except Exception:
			self._faults += 1
			if self._faults in (1, 20):
				_fault("looking at the window")
		took = time.monotonic() - began
		self._pause = min(8, self._pause * 2) if took > SLOW else 1
		if self._front:
			self._next(FRONT_MS * self._pause)
		elif self.watch.busy and self._faults < 20:
			self._next(BEHIND_MS * self._pause)

	def look(self, whole=True):
		"""What the window shows now, or None. The looks made by themselves are quick ones (goosewindow.Look)."""
		if LINUX:
			page, root = P.rootOf(self.window, self)
			if page is None:
				return None
			if page != self.window:
				self.window = page
				self.watch = G.Watch()
			look = G.Look(root, whole=whole)
			return look if P.isWhole(root) else None
		if not self.window:
			return None
		found = IAccessibleHandler.accessibleObjectFromEvent(self.window, OBJID_CLIENT, CHILDID_SELF)
		if not found:
			return None
		return G.Look(G.ComNode(found[0], NEAR), whole=whole)

	def _tell(self, look):
		answers = True
		try:
			answers = config.conf["visionClaw"]["gooseSpeaks"]
		except KeyError:
			pass
		self.hasList = look.suggestions is not None
		for kind, text in self.watch.news(look, answers=answers):
			if not self._front:
				if kind == "question":
					# Translators: Said while the user is in another program and Goose asks for permission there.
					ui.message(_("Goose, behind this window, asks for your permission. Go to its window to answer."))
				elif kind == "done":
					ui.message(text)
				continue
			if kind == "window":
				self._enter(look, text)
			elif kind == "question":
				ui.message(text, speechPriority=speech.priorities.Spri.NEXT)
			else:
				ui.message(text)

	def _enter(self, look, text):
		"""A window that Goose drew over its page takes no focus by itself: say it, and put the focus into it, unless Goose
		did."""
		inside = any(part.states & G.FOCUSED for part in G._walk(look.overlay, 400))
		if inside:
			return  # NVDA says the dialog's name itself, as the focus went into it
		ui.message(text)
		first = G.firstControl(look.overlay)
		if first is not None:
			first.focus()

	# --- Keys ---

	def _now(self):
		look = None
		try:
			look = self.look()
		except Exception:
			_fault("looking at the window for a key")
		if look is None:
			# Translators: Said when a key of VisionClaw is pressed in Goose and its window tells NVDA nothing.
			ui.message(_("Goose's window tells NVDA nothing at the moment."))
		return look

	@script(
		# Translators: Describes a command in NVDA's Input gestures dialog.
		description=_("Goes to the message box of Goose"), gesture="kb:alt+1")
	def script_box(self, gesture):
		look = self._now()
		if look is None:
			return
		if look.box is None:
			# Translators: Said when the user wants the message box of Goose and the page that is shown has none.
			ui.message(_("This page of Goose has no message box. Control+T begins a new chat."))
			return
		look.box.focus()

	@script(
		# Translators: Describes a command in NVDA's Input gestures dialog.
		description=_("Goes to the question where Goose asks for your permission"), gesture="kb:alt+2")
	def script_question(self, gesture):
		look = self._now()
		if look is None:
			return
		question = look.question()
		if question is None:
			# Translators: Said when the user wants Goose's question and there is none.
			ui.message(_("Goose asks nothing at the moment."))
			return
		ui.message(G.questionText(question, keys=False))
		question[1][0].focus()

	@script(
		# Translators: Describes a command in NVDA's Input gestures dialog.
		description=_("Reads Goose's last message; pressed again, the message before it"), gesture="kb:alt+3")
	def script_read(self, gesture):
		look = self._now()
		if look is None:
			return
		when, back = self._read
		now = time.monotonic()
		back = back + 1 if now - when < AGAIN_SECONDS else 0
		self._read = (now, back)
		ui.message(G.readBack(look, back))

	@script(
		# Translators: Describes a command in NVDA's Input gestures dialog.
		description=_("Says what Goose is doing"), gesture="kb:alt+4")
	def script_state(self, gesture):
		look = self._now()
		if look is not None:
			ui.message(G.stateText(look))

	@script(
		# Translators: Describes a command in NVDA's Input gestures dialog.
		description=_("Stops what Goose is doing"), gesture="kb:alt+5")
	def script_stop(self, gesture):
		look = self._now()
		if look is None:
			return
		if look.stop is None:
			# Translators: Said when the user wants to stop Goose and nothing is running.
			ui.message(_("Goose has nothing to stop."))
			return
		look.stop.press()
		# Translators: Said when Goose was told to stop.
		ui.message(_("Stopping Goose"))
		self._next(FRONT_MS)

	@script(
		# Translators: Describes a command in NVDA's Input gestures dialog.
		description=_("Lists your chats with Goose, to open one"), gesture="kb:alt+6")
	def script_chats(self, gesture):
		look = self._now()
		if look is None:
			return
		if not look.chats:
			# Translators: Said when the list of chats of Goose is wanted and its sidebar shows none.
			ui.message(_("Goose's sidebar shows no chats. Control+/ shows or hides the sidebar."))
			return
		rows = list(look.chats)
		names = [G.chatName(row) for row in rows]
		open_ = next((number for number, row in enumerate(rows) if G.isOpen(row)), 0)
		wx.CallAfter(self._choose, rows, names, open_)

	def _choose(self, rows, names, open_):
		gui.mainFrame.prePopup()
		try:
			dialog = wx.SingleChoiceDialog(
				gui.mainFrame,
				# Translators: The label and the title of the list of the user's chats with Goose.
				_("Chats:"), _("Goose's chats"), names)
			dialog.SetSelection(open_)
			chosen = dialog.GetSelection() if dialog.ShowModal() == wx.ID_OK else None
			dialog.Destroy()
		finally:
			gui.mainFrame.postPopup()
		if chosen is not None:
			# Goose must be back in front before its page takes a press.
			core.callLater(FRONT_MS, self._open, rows[chosen], names[chosen])

	def _open(self, row, name):
		try:
			row.press()
			# Translators: Said when a chat with Goose was opened from the list. {name} is the chat.
			ui.message(_("Opened: {name}").format(name=name))
		except Exception:
			_fault("opening a chat")
			# Translators: Said when a chat with Goose could not be opened from the list.
			ui.message(_("That chat could not be opened."))

	@script(
		# Translators: Describes a command in NVDA's Input gestures dialog.
		description=_("Says the keys VisionClaw adds in Goose"), gesture="kb:alt+0")
	def script_help(self, gesture):
		ui.message(G.helpText())
