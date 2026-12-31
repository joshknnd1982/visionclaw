# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the tool that sets a named control of the program in front: turns a check box, switch or option
# on or off, and turns a slider or value up or down or to a number. "Turn on my NVIDIA GPU for this program",
# "turn the equalizer down", "turn the volume up a bit". The user's own words say which control and what to do
# (claw/controls.py). The control is looked for by its name:
#   1. in what NVDA knows of the window in front;
#   2. on the other pages of a dialog, one after another, and the user is told which page: its tabs, or the items of a
#      list or a tree of categories at its side, as NVDA's own settings have;
#   3. in the window's picture, for a window NVDA cannot read: then VisionClaw works with the mouse, compares
#      the picture before and after, and says what it saw, and what it could only guess. A drawn knob or slider
#      is set to a number by moving it a step at a time and reading the number shown at it (claw/target.py).
# A choice in a combo box is made by the option's own name: the arrow keys go through its choices one at a time and
# what it shows is read after every press, as a person who hears each choice does (controls.seekOption).
# The least risky way that works is used: the control's own action through NVDA or Windows itself first, the
# keyboard next, the mouse last. The user is asked before anything is changed, and told what the control was
# and what it is now, never only what was tried.

import os
import time

import addonHandler
import api
import config

from . import deepquery, fixruntime, focustools, mousetools
from .claw import accessnotes, computer, controls, debuglog, dragcontrol, host, placing, policy, prompts, target, verify
from .claw.catalog import VISION
from .claw.llm import uncut
from .claw.tools import STATE, VERBATIM, ToolError
from .controlkeys import newControl
from .engine import prepareImage

addonHandler.initTranslation()

_SETTLE = 0.45
# How long a page of a dialog may take to be built the first time it is shown, where the window's title names its pages.
PAGE_WAIT = 1.5
# The words in the name of a list or a tree that holds a dialog's pages, as NVDA's own settings have.
_CATEGORY_WORDS = ("categor", "page", "section", "setting", "option")
_PAGE_ITEMS = {"LIST": ("LISTITEM",), "TREEVIEW": ("TREEVIEWITEM",)}


def _safe(fn, default=None):
	try:
		return fn()
	except Exception:
		return default


def _nodes():
	"""The controls of the window in front as NVDA knows them, without those that are not shown. Main thread. In NVDA's
	own window of categories (its settings), the controls of the page shown, read from the page itself (_nvdaPageNodes)."""
	window = _frontNvdaSettings()
	if window is not None:
		nodes = _nvdaPageNodes(window)
		if nodes:
			return nodes
	found = []
	# The choices in a combo box are no controls of the window (findKnown), and on Linux it takes long to ask for them all.
	for node in fixruntime.windowNodes(api.getForegroundObject(), whole=controls.CHOSEN if host.LINUX else ()):
		if node.get("obj") is None or set(node.get("states") or ()) & {"INVISIBLE", "OFFSCREEN"}:
			continue
		found.append(node)
	return found


def _label(node):
	return node.get("name") or node.get("text") or ""


def _within(node, roles):
	"""Whether a control is inside one of these kinds of control: a combo box's own choices are no control of the window."""
	up, depth = node.get("up"), 0
	while up is not None and depth < 8:
		if up.get("role") in roles:
			return True
		up, depth = up.get("up"), depth + 1
	return False


def findKnown(wish):
	"""The controls NVDA knows in the window in front that the wish names. Main thread."""
	nodes = [node for node in _nodes() if _label(node) and node.get("role") not in controls.PAGES
		and node.get("role") not in controls.NOT_SET and not _within(node, controls.CHOSEN)]
	kinds = (controls.CHECKABLE if wish["what"] in (controls.ON, controls.OFF) else controls.CHOSEN
		if wish["what"] == controls.CHOOSE else controls.TURNED)
	prefer = [index for index, node in enumerate(nodes) if node.get("role") in kinds]
	return [nodes[index] for index in controls.pick(wish["name"], [_label(node) for node in nodes], prefer)]


# What setKnown says when it had to put the focus on the control itself, so that setOne does not say it again.
_FOCUS_TOLD = ("The focus is on it now", "could not put the focus on it", "did not take the focus")


def pagesOf():
	"""The pages of the dialog in front, as its tabs: [(name, object, whether it is the page shown)]. Main thread."""
	return [(_label(node), node["obj"], "SELECTED" in (node.get("states") or ())) for node in _nodes()
		if node.get("role") in controls.PAGES and _label(node)][:controls.MAX_PAGES]


def pageList():
	"""The pages of the dialog in front: its tabs, or the items of a list or a tree of categories at its side, as NVDA's
	own settings have. ([(name, object, whether it is the page shown)], "tab", "category" or ""). Main thread."""
	window = _frontNvdaSettings()
	if window is not None:
		pages = _nvdaPages(window)
		if pages:
			return pages, "category"
	tabs = pagesOf()
	if tabs:
		return tabs, "tab"
	nodes = _nodes()
	for node in nodes:
		items = _PAGE_ITEMS.get(node.get("role"))
		if not items or not any(word in _label(node).lower() for word in _CATEGORY_WORDS):
			continue
		pages = []
		for child in nodes:
			if child.get("role") not in items or not _label(child):
				continue
			up, depth = child.get("up"), 0
			while up is not None and up is not node and depth < 8:
				up, depth = up.get("up"), depth + 1
			if up is node:
				pages.append((_label(child), child["obj"], "SELECTED" in (child.get("states") or ())))
		if pages:
			return pages, "category"
	return [], ""


def showPage(obj, kind, focusPage=False):
	"""Show a page: a tab is pressed with its own action; a category of NVDA's own settings is chosen as NVDA's own
	Control+Tab chooses it (_nvdaCategory); a category of another program is given the focus, which selects it in most
	lists. focusPage: where the list of pages did not have the keyboard focus, the page shown takes it, as with NVDA's
	Control+Tab; a walk through the pages leaves the focus where it was. Main thread."""
	if kind == "category":
		if not _safe(lambda: _nvdaCategory(obj, focusPage), False):
			obj.setFocus()
		return
	if host.LINUX and _safe(lambda: _choose(obj), False):
		return
	fixruntime.pressObject(obj)


def _choose(obj):
	from .onlinux import control
	return control.choose(obj)


def _chooseIn(obj, option):
	from .onlinux import control
	return control.chooseIn(obj, option)


def _nvdaSettings():
	"""NVDA's own open windows whose pages are a list of categories (gui.settingsDialogs.MultiCategorySettingsDialog: its
	settings, and the windows built the same way). [] where there is none or NVDA's windows cannot be read. Main thread."""
	try:
		import wx
		from gui import settingsDialogs
	except Exception:
		return []
	kind = getattr(settingsDialogs, "MultiCategorySettingsDialog", None)
	if kind is None:
		return []
	return [window for window in (_safe(lambda: list(wx.GetTopLevelWindows()), []) or []) if isinstance(window, kind)]


def _numberOf(window):
	"""What tells a window of NVDA's own from the others: its handle; in Linda wx's own number of it, because a window has none
	under Wayland, and her objects name none."""
	return window.GetId() if host.LINUX else window.GetHandle()


def _plainName(text):
	return " ".join(str(text or "").replace("&", "").split()).lower()


def _nvdaCategory(obj, focusPage=False):
	"""Show a page of NVDA's own settings as NVDA's own Control+Tab does (gui/settingsDialogs.py of NVDA 2026.3.1,
	MultiCategorySettingsDialog.onCharHook): the category's item of catListCtrl selected and focused, which changes the page
	(the list's EVT_LIST_ITEM_FOCUSED calls onCategoryChange); where the list did not have the keyboard focus and focusPage is
	True, the new page then takes it (currentCategory.SetFocus), as there. True where obj is a category of such a window and
	this was done; False where it is not, and nothing was done. Found inside NVDA on 2026-12-01: giving the category's item
	NVDA's focus (IAccessible accSelect) did not change the page while the focus was on a control of the page, so "go to the
	Privacy and Security page" stayed on General and "turn on font name in this program" looked at General fourteen times.
	Main thread."""
	handle = _safe(lambda: obj.windowHandle, 0)
	name = _plainName(_safe(lambda: obj.name, ""))
	if not handle or not name:
		return False
	for window in _nvdaSettings():
		listCtrl = getattr(window, "catListCtrl", None)
		if listCtrl is None or _safe(lambda: _numberOf(listCtrl), None) != handle:
			continue
		count = _safe(lambda: listCtrl.GetItemCount(), 0) or 0
		texts = [_plainName(_safe(lambda index=index: listCtrl.GetItemText(index), "")) for index in range(count)]
		if name not in texts:
			return False
		index = texts.index(name)
		hadFocus = bool(_safe(lambda: listCtrl.HasFocus(), False))
		listCtrl.Select(index)
		# NVDA's own comment there: "we must focus the new selection in the category list to trigger the change of category".
		listCtrl.Focus(index)
		page = getattr(window, "currentCategory", None)
		if focusPage and not hadFocus and page is not None:
			_safe(page.SetFocus)
		debuglog.log("control", f"The page {name!r} of NVDA's own window was chosen in its list of categories, as NVDA's "
			f"Control+Tab does{'; the page took the focus' if focusPage and not hadFocus else ''}.")
		return True
	return False


# NVDA's own window of categories, read from the window itself. Found inside NVDA on 2026-12-03 (VisionClaw 1.23.2, NVDA
# 2026.3.1): read through NVDA's objects from the window in front, its list gave 14 of its categories, without General and
# without those after Document Navigation, so the page that had been shown was not shown again; and the page Document
# Formatting, whose title was shown, gave none of its controls, so "turn on font name in this program" found "Font name" on
# none of the pages. Why NVDA's objects left them out is not known (a category or a control out of view is reported as
# off-screen, and those are left out; not seen from inside NVDA). NVDA's own app module tells its settings window by the
# window's handle (appModules/nvda.py, isNvdaSettingsDialog: obj.windowHandle == the dialog's GetHandle()), and lists its
# categories in the order of categoryClasses (gui/settingsDialogs.py, MultiCategorySettingsDialog): both read from NVDA
# 2026.3.1's source.


def _frontNvdaSettings():
	"""NVDA's own window of categories that is in front (its settings, or a window built the same way), or None. Main
	thread."""
	if host.LINUX:
		if _safe(lambda: api.getForegroundObject().processID, 0) != os.getpid():
			return None
		return next((window for window in _nvdaSettings() if getattr(window, "catListCtrl", None) is not None
			and _safe(window.IsActive, False)), None)
	handle = _safe(lambda: api.getForegroundObject().windowHandle, 0)
	if not handle:
		return None
	for window in _nvdaSettings():
		if getattr(window, "catListCtrl", None) is not None and _safe(lambda: window.GetHandle(), None) == handle:
			return window
	return None


class _NvdaCategory:
	"""A category of NVDA's own window, as the page walk and showPage take it: the window of its list and its name, by which
	_nvdaCategory chooses it. Nothing else is done with it."""

	def __init__(self, handle, name):
		self.windowHandle, self.name = handle, name

	def setFocus(self):
		"""Reached only where _nvdaCategory could not choose it; then nothing is done, and the page is seen not to change."""


def _shownIndex(window):
	"""The index of the category shown in NVDA's own window: the class of its page among categoryClasses, in whose order
	its list is filled; else the item its list has selected; else -1."""
	page, classes = getattr(window, "currentCategory", None), getattr(window, "categoryClasses", None)
	if page is not None and classes:
		index = _safe(lambda: list(classes).index(type(page)), -1)
		if index >= 0:
			return index
	return _safe(lambda: window.catListCtrl.GetFirstSelected(), -1)


def _nvdaPages(window):
	"""Every category of NVDA's own window as [(name, object, whether it is the page shown)], read from its own list: a
	category out of the list's view is a page too. Main thread."""
	listCtrl = window.catListCtrl
	handle = _safe(lambda: _numberOf(listCtrl), 0)
	shown = _shownIndex(window)
	pages = []
	for index in range(_safe(lambda: listCtrl.GetItemCount(), 0) or 0):
		name = " ".join(str(_safe(lambda index=index: listCtrl.GetItemText(index), "") or "").replace("&", "").split())
		if name:
			pages.append((name, _NvdaCategory(handle, name), index == shown))
	return pages[:controls.MAX_CATEGORIES]


def _objectOf(handle):
	"""NVDA's object for a window, as NVDA makes it for an event of that window (NVDAObjects/IAccessible/__init__.py of NVDA
	2026.3.1, getNVDAObjectFromEvent with the window's client), or None. Main thread."""
	if not handle or host.LINUX:
		return None
	try:
		import winUser
		from NVDAObjects.IAccessible import getNVDAObjectFromEvent
		return getNVDAObjectFromEvent(handle, winUser.OBJID_CLIENT, 0)
	except Exception:
		return None


def _nvdaPageNodes(window):
	"""The controls of NVDA's own window as NVDA knows each of them, read from the window itself: its own controls in their
	order, and in place of the container of its pages the controls of the page shown, a control scrolled out of view
	included; what is hidden is left out. [] where nothing could be read. Main thread."""
	if host.LINUX:
		# There every control of the window is among Linda's objects, one out of view included; what is hidden says so.
		return [node for node in fixruntime.windowNodes(api.getForegroundObject(), whole=controls.CHOSEN)
			if node.get("obj") is not None and "INVISIBLE" not in (node.get("states") or ())]
	page, container = getattr(window, "currentCategory", None), getattr(window, "container", None)
	nodes = []

	def walk(parent, up, depth):
		for child in _safe(lambda: list(parent.GetChildren()), []) or []:
			if not _safe(lambda: child.IsShown(), False):
				continue
			if container is not None and child is container:
				if page is not None:
					walk(page, up, depth + 1)
				continue
			obj = _objectOf(_safe(lambda: child.GetHandle(), 0))
			node = up
			if obj is not None:
				node = fixruntime.nodeFromObject(obj, up)
				nodes.append(node)
			if depth < 8:
				walk(child, node, depth + 1)

	walk(window, None, 0)
	debuglog.log("control", f"NVDA's own window read from itself: {len(nodes)} controls of the page "
		f"{_safe(lambda: page.title, '') or '?'!r} and its window.")
	return nodes


def optionsOf(obj):
	"""The choices a combo box tells NVDA, by name and in their order: its own items, or those of the list inside it.
	[] where it tells none, as many do until they are opened. GTK's combo boxes hold a menu of them. Main thread."""
	names = []
	items, lists = (("LISTITEM", "MENUITEM"), ("LIST", "MENU", "POPUPMENU")) if host.LINUX else (("LISTITEM",), ("LIST",))

	def walk(node, depth):
		for child in (_safe(lambda: list(node.children), []) or []):
			role = getattr(_safe(lambda: child.role), "name", "")
			if role in items:
				name = " ".join(str(_safe(lambda: child.name, "") or "").split())
				if name:
					names.append(name)
			elif role in lists and depth < 2:
				walk(child, depth + 1)

	walk(obj, 0)
	return names[:controls.MAX_OPTIONS]


def onCombo(obj, focus):
	"""Whether NVDA's focus is on the combo box: the box itself, something inside it, or the item of its own drop-down
	list that the box shows. Windows keeps that list in a window of its own (class ComboLBox), so its items' parents never
	reach the box. Read inside NVDA on 2026-12-01 in Notepad's Save as: while the arrow keys went through the Encoding box,
	NVDA's focus was the list item "UTF-16 BE" of a ComboLBox, and VisionClaw stopped as if the focus had left. Main
	thread."""
	if focustools.isFocus(obj, focus):
		return True
	# The box's own value may show a press late (read inside NVDA on 2026-12-01), so an item of a drop-down list counts
	# whatever the box says: the arrow keys were pressed in the box, and only its own list takes them there.
	return bool(_listItemName(focus))


def _listItemName(focus):
	"""The name of the item of a combo box's own drop-down list (class ComboLBox) that has NVDA's focus, or ""."""
	role = getattr(_safe(lambda: focus.role), "name", "") or ""
	if role != "LISTITEM" or (_safe(lambda: focus.windowClassName, "") or "") != "ComboLBox":
		return ""
	return " ".join(str(_safe(lambda: focus.name, "") or "").split())


def shownNow(obj):
	"""What a combo box shows now, as the user hears it: the item of its own drop-down list that has NVDA's focus, which
	is new with every press, else the box's value. Main thread."""
	return _listItemName(api.getFocusObject()) or valueOf(obj)


def statesOf(obj):
	"""The states of a control as NVDA gives them now. Main thread."""
	return [getattr(state, "name", str(state)) for state in (_safe(lambda: obj.states, ()) or ())]


def valueOf(obj):
	"""What a control shows as its value now, in words. Main thread."""
	span = deepquery.rangeOf(obj)
	shown = " ".join(str(_safe(lambda: obj.value, "") or "").split())[:60]
	if shown:
		return shown
	return dragcontrol.valueText(span["now"], span["low"], span["high"]) if span else ""


def setShare(obj, value, percent):
	"""Set a control's value through Windows itself: to a number, or to a share of its range. Main thread.
	Returns whether Windows took it."""
	span = deepquery.rangeOf(obj)
	if span is None or span["readOnly"]:
		return False
	wanted = span["low"] + (span["high"] - span["low"]) * value / 100.0 if percent else float(value)
	wanted = max(span["low"], min(span["high"], wanted))
	try:
		deepquery.setValue(obj, wanted)
	except Exception:
		return False
	return True


# How a drawn control is named in the program's access notes, where the way it was found to be worked is kept
# (claw/accessnotes.py, 2026-11-24): tried right after the wheel the next time, and still checked by one step and back.
DRAWN = "drawn control"


def programNow():
	"""The program in front, as NVDA names it, or "". Main thread."""
	return verify.programOf(_safe(lambda: api.getForegroundObject().appModule.appName, ""),
		_safe(lambda: api.getFocusObject().appModule.appName, ""))


def pressKey(name, times=1):
	"""Press a key in the program in front, as often as said. Main thread."""
	from keyboardHandler import KeyboardInputGesture
	for _press in range(times):
		KeyboardInputGesture.fromName(name).send()


def register(add, plugin, text, onMain, confirm, screen):
	"""Add the tool that sets a named control. The first five arguments are the helpers of nvdatools.build."""

	def onPages(task, wish):
		"""Look for the control on the other pages of the dialog. Returns (the controls found, the page's name,
		how many pages were looked at). Where it is on no page, the page that was shown is shown again."""
		pages, kind = onMain(pageList)
		pages = pages[:controls.MAX_CATEGORIES]
		start = next((page for page in pages if page[2]), None)
		# Where the window's title names the page shown (NVDA's own settings do), the next page is waited for until the title
		# names it: a page is built the first time it is shown, and may be searched before it is there (found inside NVDA
		# on 2026-11-25: Document Formatting's "Font name" was not found on any of 14 pages). Each page is logged.
		titleNow = lambda: _safe(lambda: onMain(lambda: api.getForegroundObject().name), "") or ""
		titled = next((page for page in pages if placing.titleNames(titleNow(), page[0])), None)
		# The page the title names is the one shown, where no item says it is chosen (NVDA's own categories never do).
		start = start or titled
		follows = titled is not None
		debuglog.log("control", f"Pages of the dialog ({kind}): {[page[0] for page in pages]}; shown: "
			f"{start[0] if start else None!r}; the title {titleNow()!r} names a page: {follows}.")
		looked = 0
		for name, obj, shown in pages:
			if shown or (start is not None and obj is start[1]):
				continue
			task.check()
			onMain(showPage, obj, kind)
			time.sleep(_SETTLE)
			end = time.monotonic() + PAGE_WAIT
			while follows and not placing.titleNames(titleNow(), name) and time.monotonic() < end:
				task.check()
				time.sleep(0.1)
			looked += 1
			found = onMain(findKnown, wish)
			debuglog.log("control", f"Page {name!r} looked at for {wish.get('name')!r}: {len(found)} found; the title "
				f"{titleNow()!r}; the focus {onMain(focustools.focusFacts) or {}}")
			if found:
				return found, name, looked
		if looked and start is not None:
			onMain(showPage, start[1], kind)
			time.sleep(_SETTLE)
		return [], "", looked

	def choose(task, wish, obj, role, name, where):
		"""Choose an option in a combo box by its name. Returns the sentence for the user."""
		label = f"{name}{where}"
		if role not in controls.CHOSEN:
			raise ToolError(
				f"{label} is not a list of choices, so nothing can be chosen in it by name. Name a combo box to choose in, "
				"or say on or off, up or down, or a number.")
		wanted = wish["option"]
		options = onMain(optionsOf, obj)
		if options:
			fits = controls.pick(wanted, options)
			if not fits:
				raise ToolError(
					f"{label} has no choice called \"{wanted}\". Its choices are: " + "; ".join(options) + ". Nothing was changed.")
			if len(fits) > 1:
				raise ToolError(
					f"Several choices of {label} fit \"{wanted}\": " + "; ".join(options[index] for index in fits[:5])
					+ ". Say which one.")
			wanted = options[fits[0]]
		shown = onMain(valueOf, obj)
		if controls.optionFits(wanted, shown):
			return controls.chosenText(label, wanted, {"found": True, "before": shown, "after": shown, "presses": 0})
		# Translators: Asked before VisionClaw chooses in a combo box of a program. {option} is the choice, {name} the box.
		confirm(_("Choose {option} in {name}?").format(option=wanted, name=name))
		if host.LINUX and _safe(lambda: onMain(_chooseIn, obj, wanted), False):
			time.sleep(_SETTLE)
			now = onMain(valueOf, obj)
			if controls.optionFits(wanted, now):
				return controls.chosenText(label, wanted, {"found": True, "before": shown, "after": now, "presses": 1})
		# The arrow keys are pressed only while the focus really is on the combo box: elsewhere they would change
		# something else.
		if not focustools.focusOn(obj, onMain, getattr(task, "cancel", None)):
			now = focustools.focusName(onMain)
			return (f"{label} did not take the focus, so no key was pressed and nothing was changed."
				+ (f" The focus is on {now}." if now else ""))

		def read():
			time.sleep(_SETTLE)
			# What the user hears after a press, and what the box's own value says, both written to the log: the box's value
			# showed a press late inside NVDA on 2026-12-01.
			shown, value = onMain(lambda: (shownNow(obj), valueOf(obj)))
			debuglog.log("control", f"{name!r} after a press: {shown!r} (the box's own value: {value!r})")
			return shown

		first = onMain(valueOf, obj)

		def press(direction):
			if not onMain(lambda: onCombo(obj, api.getFocusObject())):
				# Where the focus was is written to the log, so that a stop that should not have been can be found (found
				# inside NVDA on 2026-11-25 in Notepad's Save as: stopped though the box had the focus a moment later).
				debuglog.log("control", f"The focus left the combo box {name!r} while choosing: "
					+ str(onMain(focustools.focusFacts) or {}))
				now = onMain(valueOf, obj) or "nothing VisionClaw can read"
				raise ToolError(
					f"The focus left {name} while its choices were gone through, so VisionClaw stopped. It showed "
					+ (first or "nothing VisionClaw can read") + f" before and shows {now} now.")
			onMain(pressKey, "downArrow" if direction > 0 else "upArrow")

		return controls.chosenText(label, wanted, controls.seekOption(wanted, read, press, task.check))

	def setKnown(task, wish, node, where):
		"""Set a control NVDA knows. Returns the sentence for the user."""
		obj, role, name = node["obj"], node.get("role") or "", _label(node)
		what = wish["what"]
		if what == controls.CHOOSE:
			return choose(task, wish, obj, role, name, where)
		if role in controls.CHECKABLE:
			if what not in (controls.ON, controls.OFF):
				raise ToolError(f"{name} is a control that is on or off, not one that is turned up or down. Say whether to turn it on or off.")
			now = controls.checked(onMain(statesOf, obj))
			if now is not None and controls.onOff(now) == what:
				return f"{name}{where} is already {what}. Nothing was changed."
			# Translators: Asked before VisionClaw turns an option of a program on or off. {name} is the option.
			confirm((_("Turn {name} on?") if what == controls.ON else _("Turn {name} off?")).format(name=name))
			onMain(fixruntime.pressObject, obj)
			time.sleep(_SETTLE)
			after = controls.checked(onMain(statesOf, obj))
			if after is not None and controls.onOff(after) == what:
				return f"{name}{where} was {controls.onOff(not after)} and is now {what}."
			return (
				f"{name}{where} was pressed, but NVDA still reports it as {controls.onOff(bool(after))}. The program may "
				"need a moment, or it may ask something first.")
		if role in controls.TURNED or onMain(deepquery.canTurn, obj):
			if what in (controls.ON, controls.OFF):
				raise ToolError(f"{name} is a control that is turned up or down, not one that is on or off. Say up, down, or a number.")
			before = onMain(valueOf, obj)
			direction = 1 if what == controls.UP else -1
			if what == controls.SET:
				# Translators: Asked before VisionClaw sets a slider of a program. {name} is the slider, {value} the new value.
				confirm(_("Set {name} to {value}?").format(name=name, value=f"{wish['value']}{' percent' if wish['percent'] else ''}"))
				if not onMain(setShare, obj, wish["value"], wish["percent"]):
					raise ToolError(
						f"{name}{where} does not let its value be set to a number from outside. Ask to turn it up or down "
						"instead; it shows " + (before or "no value") + ".")
			else:
				# Translators: Asked before VisionClaw turns a slider of a program up or down. {name} is the slider.
				confirm((_("Turn {name} up, {steps}?") if direction > 0 else _("Turn {name} down, {steps}?")).format(
					name=name, steps=controls.stepsText(wish["steps"])))
				steps = dragcontrol.MAX_END_STROKES if wish["steps"] >= controls.TO_END else wish["steps"]
				if onMain(deepquery.canTurn, obj):
					for _step in range(steps):
						task.check()
						if not onMain(deepquery.turn, obj, direction, dragcontrol.STEP)[0]:
							break
				else:
					# The keyboard: the control takes the focus, and the arrow keys turn it as they do for any slider. The
					# keys are pressed only when the focus really is on it: elsewhere they would change something else.
					if not focustools.focusOn(obj, onMain, getattr(task, "cancel", None)):
						now = focustools.focusName(onMain)
						return (f"{name}{where} did not take the focus, so no key was pressed and nothing was changed."
							+ (f" The focus is on {now}." if now else ""))
					time.sleep(0.2)
					key = "end" if steps >= dragcontrol.MAX_END_STROKES and direction > 0 else (
						"home" if steps >= dragcontrol.MAX_END_STROKES else "upArrow" if direction > 0 else "downArrow")
					onMain(pressKey, key, 1 if key in ("home", "end") else steps)
			time.sleep(_SETTLE)
			after = onMain(valueOf, obj)
			if before and after and before != after:
				return f"{name}{where} was {before} and is now {after}."
			if after:
				return f"{name}{where} did not change. It shows {after}. It may be at its end, or the program did not take it."
			return f"{name}{where} was turned, but it shows no value VisionClaw can read, so whether it changed is not known."
		# Anything else NVDA knows: a list to choose from, a field. The focus is put on it, which is as far as plain
		# code can go without guessing, and the user is told the keys.
		focused = focustools.focusOn(obj, onMain, getattr(task, "cancel", None))
		shown = onMain(valueOf, obj)
		about = (f"{name}{where} is not a control that is simply on or off or turned up or down"
			+ (f"; it shows {shown}" if shown else "") + ".")
		if focused:
			return f"{about} The focus is on it now: the arrow keys change it, and NVDA says each choice."
		# Said only as it is: the program did not let the focus move there.
		now = focustools.focusName(onMain)
		return (f"{about} VisionClaw could not put the focus on it" + (f"; the focus is on {now}" if now else "")
			+ ". Move to it with Tab or the arrow keys, and NVDA says when you are there.")

	def wayKept(shown):
		"""How this drawn control was found to be worked here before (a word of working.WAYS) or None, and where to keep
		what is found now: (way, (notes, scope, key)), or (None, None) where the program cannot be told."""
		program = _safe(lambda: onMain(programNow), "") or ""
		if not program:
			return None, None
		notes = getattr(plugin, "_accessNotes", None)
		if notes is None:
			folder = getattr(plugin, "dataDir", None)
			if not folder:
				return None, None
			notes = plugin._accessNotes = accessnotes.AccessNotes(os.path.join(folder, accessnotes.FOLDER))
		scope, key = {"app": program}, accessnotes.keyOf(None, DRAWN, shown)
		return _safe(lambda: notes.known(scope, key)), (notes, scope, key)

	def keepWay(where, shown, method):
		"""What the trying found, kept in the program's access notes as found by trying. Never a fault."""
		way = dragcontrol.WAY_OF.get(method)
		if where is not None and way:
			notes, scope, key = where
			_safe(lambda: notes.keepWay(scope, key, f"the {DRAWN} {shown}", way, accessnotes.FOUND_BY_TRYING))

	def setSeen(task, wish):
		"""Set a control that is only in the window's picture. Returns the sentence for the user."""
		result = getattr(task, "items", None) or screen.items()
		if getattr(result, "web", False) or not result.items:
			return None
		names = [item.get("plain") or item.get("name") or item["text"] for item in result.items]
		found = controls.pick(wish["name"], names)
		if not found:
			return None
		if len(found) > 1:
			raise ToolError("Several things in this window's picture fit that name: " + "; ".join(names[i] for i in found[:5]) + ". Say which one.")
		item, shown = result.items[found[0]], names[found[0]]
		box = onMain(lambda: plugin.controlKeys._box())
		info = result.imageInfo
		what = wish["what"]
		if what in (controls.UP, controls.DOWN):
			x, y, radius = dragcontrol.handleOf(result.items, found[0])
			control = newControl(shown, "control", (info.convertXToScreen(x), info.convertYToScreen(y)), box, radius or None,
				find={"item": shown})
			# Translators: Asked before VisionClaw works a slider it only sees in a window's picture. {name} is the slider.
			confirm(_(
				"Turn {name} {way} with the mouse? NVDA cannot read this control, so VisionClaw first finds out how it is "
				"worked by turning the mouse wheel on it and dragging it a little.").format(name=shown, way=what))
			keys = plugin.controlKeys
			known, where = wayKept(shown)
			taken, said = keys.start(control, known)
			if not taken:
				raise ToolError(said)
			keepWay(where, shown, control.get("method"))
			moved = 0
			steps = dragcontrol.MAX_END_STROKES if wish["steps"] >= controls.TO_END else wish["steps"]
			try:
				with keys._lock:
					for _step in range(steps):
						task.check()
						if not keys._stroke(box, 1 if what == controls.UP else -1, dragcontrol.STEP):
							break
						moved += 1
					now = keys._shown(box)
			finally:
				mousetools._onMain(lambda: keys.stop(say=False))
			task.items = None
			if not moved:
				return f"{shown} did not move when it was turned {what}. It may be at its end."
			return f"Turned {shown} {what}, {computer.many(moved, 'step')}, with the mouse." + (
				f" It now shows: {uncut(now)}" if now else " The picture changed there; it shows no value VisionClaw can read.")
		if what == controls.SET:
			# A drawn knob or slider is set to a number the way a sighted person does it: moved a step at a time,
			# with the number shown at it read after every step (claw/target.py). Plain code; no model.
			if not config.conf["visionClaw"]["useOcr"]:
				raise ToolError(
					f"{shown} is only in the window's picture, and reading text in pictures is turned off in VisionClaw's "
					"settings, so the number it shows cannot be read. Ask to turn it up or down instead.")
			x, y, radius = dragcontrol.handleOf(result.items, found[0])
			control = newControl(shown, "control", (info.convertXToScreen(x), info.convertYToScreen(y)), box, radius or None,
				find={"item": shown})
			confirm(target.question(shown, wish["value"], wish["percent"]))
			keys = plugin.controlKeys
			known, where = wayKept(shown)
			taken, said = keys.start(control, known)
			if not taken:
				raise ToolError(said)
			keepWay(where, shown, control.get("method"))
			try:
				with keys._lock:
					outcome = target.seek(
						wish["value"], wish["percent"], lambda: keys._readLines(box),
						lambda direction, size: keys._stroke(box, direction, size), task.check, name=shown)
			finally:
				mousetools._onMain(lambda: keys.stop(say=False))
			task.items = None
			return target.text(shown, wish["value"], wish["percent"], outcome)
		# On or off, seen only in the picture: what it is now can only be read by the model that sees.
		point = result.screenPoint(item)
		area = dragcontrol.around(point, dragcontrol.AREA, box)
		seer = policy.roleName(VISION, policy.isOneModel(plugin.runtime))

		def reading():
			answer = _safe(lambda: plugin.runtime.describe(
				prepareImage(plugin._grab(area), 448),
				f"This picture shows part of a program's window. Find the label \"{shown}\" and the check box or switch that "
				"belongs to it. Is it on or off? Answer with one word: on, off, or unknown.", 12, cancel=task.cancel,
				system=prompts.seeing()), "")
			word = " ".join(str(answer or "").lower().split()).strip(" .")
			return word if word in ("on", "off") else ""

		before = reading()
		task.check()
		if before == what:
			return (
				f"{shown} looks {what} already, by the {seer}'s reading of the picture, which can be wrong. Nothing was "
				f"clicked. To click it anyway, say: click {shown}.")
		# Translators: Asked before VisionClaw clicks an option it only sees in a window's picture. {name} is the option.
		confirm((_("Click {name} to turn it on?") if what == controls.ON else _("Click {name} to turn it off?")).format(name=shown))
		picture = _safe(lambda: plugin._grab(area))
		old = mousetools.position()
		mousetools._onMain(lambda: mousetools.click(point[0], point[1]))
		time.sleep(_SETTLE)
		mousetools.moveTo(*old)
		changed = picture is not None and dragcontrol.changed(picture, _safe(lambda: plugin._grab(area))) >= dragcontrol.CHANGED
		after = reading()
		task.items = None
		if not changed:
			return f"Clicked {shown}, but nothing VisionClaw can see changed there. It may need a click on the box beside its name."
		return f"Clicked {shown}, and the picture changed there." + (
			f" The {seer} reads it as {after} now, which can be wrong." if after else f" Whether it is {what} now cannot be read from the picture.")

	def setControl(task, asked):
		wish = controls.wish(asked or task.request)
		if wish is None:
			raise ToolError(
				"The request does not say which control of this program to set and how. Name the control, and say on or "
				"off, up or down, a number, or the choice to make in it.")
		names = wish.get("names") or [wish["name"]]
		if len(names) < 2:
			return setOne(task, wish)
		# Several controls named in one breath: "turn on UI narration and subtitles". The whole name is tried first,
		# because one control may be called so; then each on its own, and each is asked about and said.
		try:
			return setOne(task, wish)
		except ToolError:
			pass
		said, failed = [], []
		for name in names:
			task.check()
			try:
				said.append(setOne(task, dict(wish, name=name, names=[name])))
			except ToolError as e:
				failed.append(str(e))
		if not said:
			raise ToolError(" ".join(failed))
		return " ".join(said + failed)

	def setOne(task, wish):
		found = onMain(findKnown, wish)
		where, looked, page = "", 0, ""
		if not found:
			found, page, looked = onPages(task, wish)
			if found:
				where = f", on the page {page},"
		task.check()
		if len(found) > 1:
			names = "; ".join(_label(node) for node in found[:5])
			if not where:
				raise ToolError("Several controls fit that name: " + names + ". Say which one.")
			# The page walk left this page shown with the focus on a control of the page shown before, which is hidden now: the
			# first that fits takes the focus, so that the user is on the page where they are (found inside NVDA on 2026-12-03:
			# "turn the equalizer down" left the focus on General's hidden NVDA Language box with ReLoq C shown).
			landed = focustools.focusOn(found[0]["obj"], onMain, getattr(task, "cancel", None))
			raise ToolError(f"Several controls fit that name on the page {page}: {names}. Say which one."
				+ (f" The page {page} is shown, and the focus is on {_label(found[0])}." if landed else ""))
		if found:
			landed = True
			if where:
				# The page walk moved no focus, so the focus is still on a control of the page that was shown before, which is
				# hidden now; letters pressed there would change it. The control takes the focus first, before anything is asked
				# or pressed, so that it is where the user is also when it cannot be set as asked, as a page shown with NVDA's own
				# Control+Tab does (found inside NVDA on 2026-12-03 in NVDA's settings: the focus stayed on General's hidden NVDA
				# Language box while Document Navigation was shown).
				landed = focustools.focusOn(found[0]["obj"], onMain, getattr(task, "cancel", None))
			said = setKnown(task, wish, found[0], where)
			task.items = None
			# The focus may have come after focusOn stopped waiting (finding 60): looked at again before it is said.
			if not landed:
				landed = focustools.isFocusNow(found[0]["obj"], onMain)
			if not landed and not any(told in said for told in _FOCUS_TOLD):
				# Said once: where setKnown had to put the focus there itself, its sentence says already where the focus is
				# (found inside NVDA on 2026-12-04: "could not put the focus on it" was followed by "The focus could not be put
				# on it").
				now = focustools.focusName(onMain)
				said += " The focus could not be put on it" + (f"; it is on {now}." if now else ".")
			return said
		said = setSeen(task, wish)
		if said is not None:
			return said
		raise ToolError(
			f"No control called \"{wish['name']}\" was found in the window in front: not in what NVDA knows of it"
			+ (f", not on its {computer.many(looked, 'other page')}" if looked else "")
			+ ", and not in its picture. It may have another name there; ask what the window shows.")

	add("set_control",
		"turn a named option, check box or switch of the program in front on or off, turn a named slider or value "
		"up or down or to a number, or choose an option in a named combo box by the option's name; looks for it in "
		"the window, on the other pages of its dialog and in its picture, and says what it was and what it is now",
		setControl, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		changes=True, title="Setting the control", tell=VERBATIM, readback=STATE)
