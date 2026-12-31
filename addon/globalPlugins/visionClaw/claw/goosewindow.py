# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Goose Desktop's own window, made usable with a screen reader, as plain logic: which of its controls have
# no name and what plain code can call them, which areas only take a click, what Goose is doing, what it asks, and every
# sentence about it. The NVDA side, addon/appModules/goose.py, is thin and asks this.
#
# What Goose's window tells a screen reader was read from the running Goose 1.64.0 on 2026-12-22 through IAccessible2, the
# way NVDA reads it (tests/live_goosewindow.py; what was read is in tests/goosewindow.json), and in its source at the tag
# v1.64.0, ui/desktop/src. Goose gives its parts no lasting ids, so a part is told by where it stands and by its class
# names: read them again for a newer Goose. A part that is not recognised is left exactly as NVDA has it.
# No NVDA dependencies.

import re

# IAccessible2's numbers for the kinds of thing met in this window (AccessibleRole.idl; oleacc.h).
MENU, MENUITEM, DOCUMENT, DIALOG, GROUPING, LINK, GRAPHIC = 11, 12, 15, 18, 20, 30, 40
STATICTEXT, FIELD, BUTTON, CHECKBOX, RADIO, COMBO, SPIN, MENUBUTTON = 41, 42, 43, 44, 45, 46, 52, 57
HEADING, LABEL, PARAGRAPH, SECTION, SWITCH, LANDMARK = 0x414, 0x419, 0x41E, 0x424, 0x42A, 0x42D
ENTRIES = (FIELD, COMBO, SPIN)
TOGGLES = (SWITCH, RADIO, CHECKBOX)
TEXTFRAME = 0x429
_INLINE = (STATICTEXT, LINK, TEXTFRAME)
UNAVAILABLE, FOCUSED, PRESSED, CHECKED = 0x1, 0x4, 0x8, 0x10

MESSAGE_BOX = "dynamic-textarea"
# A message of the conversation: "relative mt-4 assistant" (MessageList.tsx).
_MESSAGE = re.compile(r"^relative mt-\d+ (user|assistant)\b")
_OVERLAY = re.compile(r"^fixed inset-0\b")
_STATUS = re.compile(r"^absolute bottom-1 left-4\b")
_SUGGESTIONS = re.compile(r"^fixed z-50\b.*\bmin-w-96\b")
_TOOLBAR = re.compile(r"^flex flex-row items-center gap-2 px-3 py-2 relative\b")
# The areas that only take a click, each with a stretch of its class names that no other part has: the two choices of the
# first screen, a chat in the sidebar, a card of the chat history, an item of the list that / and @ open, a row of the
# extensions' menu. NVDA's quick navigation is given the same words (CLICK_WORDS).
CLICK_WORDS = (
	"border rounded-xl transition-all duration-200 cursor-pointer", "py-1.5 rounded-full cursor-pointer", "hover:shadow-default cursor-pointer",
	"p-2 rounded-md cursor-pointer", "underline hover:cursor-pointer")
MESSAGE_WORDS = tuple(f"relative mt-{gap} {who}" for gap in (0, 4) for who in ("user", "assistant"))
_CHAT_ROW = CLICK_WORDS[1]
# A chat's name inside its row takes a click of its own (InlineEditText.tsx); it is not said a second time.
_INNER = "cursor-pointer px-2 py-1 rounded"
# "Allow once", "Always allow" and "Deny" in every language Goose has (i18n/messages/*.json, toolApprovalButtons).
_ALLOW_ONCE = frozenset((
	"Allow Once", "Einmal erlauben", "Permitir una vez", "Autoriser une fois", "एक बार अनुमति दें", "Izinkan Sekali", "Consenti una volta",
	"1回のみ許可", "한 번만 허용", "Benarkan Sekali", "Eenmalig toestaan", "Permitir Uma Vez", "Разрешить один раз", "Bir Kez İzin Ver",
	"Cho phép một lần", "仅此次允许", "允許一次"))
# What a quick look passes over: the sidebar, and what scrolls under the title of one of Goose's pages.
_SIDEBAR = re.compile(r"^relative flex-shrink-0 overflow-hidden h-full p-2\b")
_INSIDE = re.compile(r"\bmin-h-0\b|^relative overflow-hidden\b")
_PLAIN = (STATICTEXT, GRAPHIC, LINK, LABEL, PARAGRAPH, BUTTON, MENUBUTTON, SWITCH, RADIO, CHECKBOX)
LAST = 6  # messages a quick look reads
_CLIMB = 5
_LOOK_BACK = 12


class Node:
	"""One thing of the window. Subclasses give _read (its facts), _kids, _up, press and focus; here everything is asked
	for once. A fact that cannot be read is empty, never an error."""

	def __init__(self):
		self._known = {}

	def _once(self, key, make, empty=None):
		if key not in self._known:
			try:
				self._known[key] = make()
			except Exception:
				self._known[key] = empty
		return self._known[key]

	role = property(lambda self: self._once("role", lambda: self._fact("role"), 0) or 0)
	name = property(lambda self: " ".join((self._once("name", lambda: self._fact("name")) or "").split()))
	# The name with its spaces as they are: a sentence's pieces are put together with them.
	raw = property(lambda self: self._once("name", lambda: self._fact("name")) or "")
	value = property(lambda self: self._once("value", lambda: self._fact("value")) or "")
	states = property(lambda self: self._once("states", lambda: self._fact("states"), 0) or 0)
	id = property(lambda self: self._once("id", lambda: self._fact("id")))
	attrs = property(lambda self: self._once("attrs", lambda: attributes(self._fact("attributes")), {}))
	children = property(lambda self: self._once("children", self._kids, []) or [])
	parent = property(lambda self: self._once("parent", self._up))
	klass = property(lambda self: self.attrs.get("class", ""))
	tag = property(lambda self: self.attrs.get("tag", ""))

	def _fact(self, which):
		raise NotImplementedError

	def _kids(self):
		return []

	def _up(self):
		return None


class ComNode(Node):
	"""A thing of the real window, read through IAccessible2. `near` holds three functions, NVDA's own or a test
	script's: the children of one, its parent, and one as IAccessible2 has it. The last is asked for only where a thing is
	looked at, because each question to another program takes its time."""

	def __init__(self, acc, near):
		super().__init__()
		self._acc, self.near = acc, near

	acc = property(lambda self: self._once("acc", lambda: self.near[2](self._acc)))

	def _fact(self, which):
		acc = self.acc
		if which == "role":
			return acc.role()
		if which == "attributes":
			return _called(acc.attributes)
		if which == "id":
			return _called(acc.uniqueID)
		return {"name": acc.accName, "value": acc.accValue, "states": acc.accState}[which](0)

	def _kids(self):
		return [ComNode(acc, self.near) for acc in self.near[0](self.acc)]

	def _up(self):
		acc = self.near[1](self.acc)
		return None if acc is None else ComNode(acc, self.near)

	def press(self):
		self.acc.accDoDefaultAction(0)

	def focus(self):
		self.acc.accSelect(1, 0)


def comChildren(acc, interface):
	"""The children of a thing of the window, as `interface` (IAccessible). The pointers are taken as they come:
	comtypes' own way asks the other program for each one's type first, which took 6 ms a time and made one look at
	Goose's window five times slower (measured 2026-12-22)."""
	import ctypes

	import comtypes
	from comtypes.automation import VARIANT, VT_DISPATCH
	count = acc.accChildCount
	if count < 1:
		return []
	found, got, made = (VARIANT * count)(), ctypes.c_long(), []
	ctypes.oledll.oleacc.AccessibleChildren(acc, 0, count, found, ctypes.byref(got))
	try:
		for item in found[:got.value]:
			if item.vt == VT_DISPATCH and item._.c_void_p:
				taken = ctypes.cast(item._.c_void_p, ctypes.POINTER(comtypes.IUnknown))
				taken.AddRef()  # a cast takes no count of its own, and comtypes gives one back when the pointer goes
				made.append(taken.QueryInterface(interface))
	finally:
		# What oleacc filled in is the caller's to give back.
		for number in range(got.value):
			ctypes.windll.oleaut32.VariantClear(ctypes.byref(found, number * ctypes.sizeof(VARIANT)))
	return made


def comParent(acc, interface):
	"""What a thing of the window is in, or None; taken as comChildren takes them."""
	import ctypes

	from comtypes.automation import IDispatch
	found = ctypes.POINTER(IDispatch)()
	acc._IAccessible__com__get_accParent(ctypes.byref(found))
	if not found:
		return None
	return found.QueryInterface(interface)


def _called(fact):
	"""NVDA's comtypes gives a property's value, another build its getter."""
	return fact() if callable(fact) else fact


def attributes(text):
	"""IAccessible2's attributes, "name:value;" with a backslash before what is escaped, as a dictionary."""
	found, key, part, escaped = {}, None, [], False
	for sign in str(text or ""):
		if escaped:
			part.append(sign)
			escaped = False
		elif sign == "\\":
			escaped = True
		elif sign == ":" and key is None:
			key, part = "".join(part), []
		elif sign == ";":
			if key is not None:
				found[key] = "".join(part)
			key, part = None, []
		else:
			part.append(sign)
	return found


# --- Names ---

def _index(node, siblings):
	for number, other in enumerate(siblings):
		if other is node or node.id is not None and other.id == node.id:
			return number
	return None


def _around(node):
	"""(the things before it in its row, nearest first; the things after it)."""
	siblings = node.parent.children if node.parent is not None else []
	at = _index(node, siblings)
	return ([], []) if at is None else (siblings[:at][::-1], siblings[at + 1:])


def words(node, limit=400):
	"""The words of a thing, as a reader hears them, without the marks of its list items."""
	if node.role == STATICTEXT:
		return "" if node.tag == "::marker" else node.name
	if node.role in (GRAPHIC, FIELD):
		return node.name
	kids = node.children
	if not kids:
		return node.name
	if all(child.role in _INLINE for child in kids):
		return " ".join(_inline(node, limit).split())
	return " ".join(text for text in (words(child, limit) for child in kids[:limit]) if text)


def _inline(node, limit):
	"""A line of text with its pieces put together as they stand, code and bold words among them."""
	if node.role == STATICTEXT or not node.children:
		return "" if node.tag == "::marker" else node.raw
	return "".join(_inline(child, limit) for child in node.children[:limit])


def _isTitle(node):
	return node.role == HEADING or node.role == SECTION and re.search(r"\bleading-none\b|\bfont-medium text-text-primary\b", node.klass)


def _back(node):
	"""What stands before a control, nearest first, climbing out of its row a few times: (thing, how far out)."""
	here = node
	for out in range(_CLIMB):
		if here is None or here.role in (DOCUMENT, DIALOG) or _MESSAGE.match(here.klass) or _OVERLAY.match(here.klass):
			return
		for other in _around(here)[0][:_LOOK_BACK]:
			yield other, out
		here = here.parent


def titleOf(node):
	"""The title of the row a control stands in ("Cost Tracking"), or "". Another control that is turned on and off
	between them means another row."""
	for other, _out in _back(node):
		if other.role in TOGGLES and other.role != CHECKBOX:
			return ""
		if _isTitle(other):
			return words(other)
	return ""


def _labelOf(node):
	"""The text that labels a field and is not tied to it, or ""."""
	for other, _out in _back(node):
		if other.role == LABEL:
			return words(other).rstrip(" *:")
		if other.role in ENTRIES + TOGGLES or other.role == HEADING:
			return ""
	return ""


def _inOverlay(node):
	here = node
	for _step in range(12):
		here = here.parent if here is not None else None
		if here is None:
			return None
		if _OVERLAY.match(here.klass) or here.role == DIALOG:
			return here
		if _MESSAGE.match(here.klass):
			return None
	return None


def _entryName(node):
	if node.attrs.get("id") == MESSAGE_BOX:
		return "Message to Goose"
	guessed = node.attrs.get("name-from") == "placeholder"
	if node.name and not guessed:
		return ""
	label = _labelOf(node)
	before, after = _around(node)
	if node.role in (COMBO, SPIN) and not guessed and before and before[0].role in (STATICTEXT, SPIN):
		if before[0].role == SPIN:
			part = "AM or PM"
		elif before[0].name.strip() == ":":
			part = "minute"
		elif after and after[0].name.strip() == ":":
			part = "hour"
		else:
			part = before[0].name.strip()
		if not label:
			# The label stands once, before the first of several fields of one line.
			label = next((words(other).rstrip(" *:") for other in before if other.role == LABEL), "")
		return f"{label}, {part}" if label else part
	if not label and node.role == COMBO and node.attrs.get("id", "").startswith("react-select"):
		overlay = _inOverlay(node)
		boxes = [box for box in _walk(overlay, 400) if box.role == COMBO] if overlay is not None else []
		at = _index(node, boxes)
		if at in (0, 1):
			return ("Provider", "Model")[at]
	return label


def valueOf(node):
	"""What a list of Goose's own kind has chosen: it shows it beside the box and tells it to nobody. "" where not known."""
	if node.role != COMBO or not node.attrs.get("id", "").startswith("react-select"):
		return ""
	here = node
	for _step in range(4):
		for other in _around(here)[0]:
			if re.search(r"singleValue\b|\bcss-\S*singleValue", other.klass):
				return words(other)
		here = here.parent
		if here is None or here.klass.endswith("-container"):
			return ""
	return ""


def _buttonName(node):
	"""A button that shows only an icon."""
	parent = node.parent
	if parent is None:
		return ""
	before, after = _around(node)
	if _TOOLBAR.match(parent.klass):
		unnamed = [other for other in parent.children if other.role == BUTTON and not other.name]
		at = _index(node, unnamed)
		# The context window is a button only in a chat that has begun, and so is Diagnostics (ChatInput.tsx).
		begun = any(other.role == BUTTON and other.klass.startswith("flex h-full cursor-pointer items-center rounded px-1") for other in parent.children)
		names = (["Diagnostics"] if begun else []) + ["Attach a file", "Dictate"]
		# The Goose of Sona Linux gives the button for attaching a file a name itself, in the user's language. It stands after the
		# extensions' menu, and after Diagnostics where that is there.
		menus = [number for number, other in enumerate(parent.children) if other.role == MENUBUTTON]
		icons = [other for other in parent.children[menus[-1] + 1:] if other.role == BUTTON and other.name != "Stop"] if menus else []
		if len(icons) > begun and icons[begun].name:
			names.remove("Attach a file")
		return names[at] if at is not None and at < len(names) else ""
	if after and after[0].role == RADIO:
		title = titleOf(after[0])
		return "Permission rules for {title}".format(title=title) if title else ""
	if before and before[0].role == HEADING and after and after[-1].role == BUTTON and "rounded-lg p-3" in parent.klass:
		return "Set up already"  # the green mark on a provider's card
	overlay = _inOverlay(node)
	if overlay is not None and node.parent is not None and node.parent.id == overlay.id and any(_isTitle(other) for other in before) and not any(
			other.role in ENTRIES + (BUTTON,) for other in before):
		return "Close"
	if before and before[0].role == BUTTON and before[0].name:
		title = titleOf(node)
		cards = [other for other in before[1:] + after if other.role == HEADING]
		if title and before[0].klass and "flex-1" in before[0].klass.split() and cards:
			return "Download {title}".format(title=title)
	return ""


def _walk(node, most):
	"""A thing and everything in it, in order, at most `most`."""
	left = [node]
	while left and most:
		here = left.pop()
		most -= 1
		yield here
		if here.role != STATICTEXT:
			left.extend(reversed(here.children))


def nameOf(node):
	"""(the name plain code gives a control that has none, what is added to a name many controls share). Both may be ""."""
	try:
		if node.role in ENTRIES:
			return _entryName(node), ""
		if node.role in TOGGLES:
			return ("" if node.name else titleOf(node)), ""
		if node.role == BUTTON:
			if not node.name:
				return _buttonName(node), ""
			if waiting(node):
				return "", "not run yet, waiting for your permission"
			return "", _shared(node)
		if node.role == MENUBUTTON:
			return "", _menuWords(node)
	except Exception:
		pass
	return "", ""


def _menuWords(node):
	before, _after = _around(node)
	parent = node.parent
	inToolbar = parent is not None and (_TOOLBAR.match(parent.klass) or parent.parent is not None and _TOOLBAR.match(parent.parent.klass))
	if not inToolbar:
		return ""
	if re.match(r"^\d+$", node.name):
		return "extensions turned on"
	if re.match(r"^(?:[A-Za-z]:[\\/]|/|~)", node.name):
		return "folder Goose works in"
	return "model Goose uses" if not before and " / " in node.name else ""


def _shared(node):
	"""The row's title for a button whose name is the same in every row ("Edit", "Change", "Configure", "Launch")."""
	if len(node.name) > 24 or node.name in _ALLOW_ONCE:
		return ""
	here = node
	for _step in range(_CLIMB):
		here = here.parent if here is not None else None
		if here is None or _TOOLBAR.match(here.klass) or _MESSAGE.match(here.klass) or _OVERLAY.match(here.klass) or here.role in (DIALOG, MENU):
			return ""
	for number, (other, _out) in enumerate(_back(node)):
		if other.role in (SWITCH, RADIO) or number >= _LOOK_BACK or other.role == SECTION and _isTitle(other):
			return ""
		if other.role == HEADING:
			above = _around(other)[0]
			if above and above[0].role == HEADING:
				return ""  # two headings in a row are no row of its own
			title = words(other)
			return title if other.tag in ("h3", "h4") and title.lower() != node.name.lower() else ""
	return ""


def waiting(node):
	"""Whether this is the button of a tool that Goose asks about: the three answers stand right after it."""
	after = _around(node)[1]
	return bool(after) and after[0].role == BUTTON and after[0].name in _ALLOW_ONCE


def clickRole(klass, clicks=True):
	"""Whether an area with these class names is a button in all but name."""
	return clicks and any(part in klass for part in CLICK_WORDS)


def isInner(klass):
	return _INNER in klass


def whose(klass):
	"""Whose message an area is: "user", "assistant" or ""."""
	found = _MESSAGE.match(klass)
	return found.group(1) if found else ""


def isOverlay(klass):
	return bool(_OVERLAY.match(klass))


def areaName(node):
	"""The name of an area that only takes a click, for the navigator object: a chat of the sidebar with what Goose shows
	beside it; else its title, or its words."""
	if _CHAT_ROW in node.klass:
		return chatName(node)
	title = next((words(child) for child in node.children if child.role == HEADING), "")
	return title or words(node)


def chosen(klass):
	"""Whether a button of the choice of colours ("Light", "Dark") is the one that is on."""
	return "bg-background-inverse text-text-inverse border-text-inverse" in klass


# --- What the window shows now ---

class Look:
	"""What is in the window at one moment. A quick look, made again and again, reads only what can be news: the end of
	the conversation, the row under the message box, a window drawn over the page. A `whole` one also reads the sidebar's
	chats, all messages shown and the inside of Goose's pages."""

	def __init__(self, root, whole=True):
		self.root, self.whole = root, whole
		self.box = self.status = self.overlay = self.suggestions = self.stop = self.dialog = None
		self.title = ""
		self.messages, self.chats = [], []
		self._see(root, 0)

	def _see(self, node, deep):
		if deep > 40:
			return
		children = node.children
		if not self.whole and len(children) > LAST and _MESSAGE.match(children[-1].klass):
			children = children[-LAST:]
		for child in children:
			role = child.role
			if role in _PLAIN:
				continue
			klass = child.klass
			if not self.whole and (_SIDEBAR.match(klass) or self.title and (child.tag == "section" or _INSIDE.search(klass))):
				continue
			if role == HEADING:
				if child.tag == "h1" and not self.title:
					self.title = words(child)
			elif role == DIALOG:
				self.dialog = child
			elif _MESSAGE.match(klass):
				self.messages.append(child)
			elif _STATUS.match(klass):
				self.status = child
			elif _OVERLAY.match(klass):
				self.overlay = child
			elif _SUGGESTIONS.match(klass):
				self.suggestions = child
			elif _CHAT_ROW in klass:
				self.chats.append(child)
			elif role == FIELD:
				if child.attrs.get("id") == MESSAGE_BOX:
					self.box = child
			elif _TOOLBAR.match(klass):
				self._toolbar(child)
			elif role in (SECTION, GROUPING, LANDMARK):
				self._see(child, deep + 1)

	def _toolbar(self, bar):
		# Stop stands where Send was, not wrapped in a tooltip of its own as Send is, and holds a picture (ChatInput.tsx).
		for part in bar.children[-4:]:
			if part.role == BUTTON and part.name == "Stop":
				self.stop = part
			elif _OVERLAY.match(part.klass):
				self.overlay = part
			elif _SUGGESTIONS.match(part.klass):
				self.suggestions = part

	@property
	def busy(self):
		return self.stop is not None or self.status is not None

	def statusText(self):
		return words(self.status) if self.status is not None else ""

	def answer(self):
		"""The last message of Goose's that says something, or None."""
		return next((m for m in reversed(self.messages) if whose(m.klass) == "assistant" and blocks(m)), None)

	def question(self):
		"""(the tool's button, the answers to choose from) where Goose waits for the user's permission, or None. The newest."""
		for message in reversed(self.messages[-3:]):
			if whose(message.klass) != "assistant":
				continue
			for node in _walk(message, 400):
				if node.role in (STATICTEXT, PARAGRAPH, HEADING):
					continue
				if node.role == BUTTON and node.name in _ALLOW_ONCE:
					before, after = _around(node)
					answers = [node]
					for other in after:
						if other.role != BUTTON:
							break
						answers.append(other)
					tool = next((other for other in before[:3] if other.role == BUTTON or words(other)), None)
					return tool, answers
		return None


def _toolWords(node):
	"""The words of a tool's button, without Goose's "Tool status: ..."."""
	parts = [words(child) for child in node.children if child.role == STATICTEXT or child.role == SECTION and not _isMark(child)]
	return " ".join(part for part in parts if part) or node.name


def _isTool(node):
	return node.role == BUTTON and any(_isMark(child) for child in node.children)


def _isMark(node):
	"""Goose's dot on a tool's picture, whose name is "Tool status: ..."."""
	return node.role == SECTION and any("rounded-full border" in inner.klass for inner in node.children)


def blocks(message):
	"""A message in the pieces it is read in: [(a mark of what it is, its words)]. The time, "Copy" and the answers to a
	question are left out."""
	found = []
	for child in message.children:
		if child.role == BUTTON:
			if _isTool(child):
				found.append(("tool", "Goose uses: {what}".format(what=_toolWords(child))))
			continue
		if child.role in (STATICTEXT, GRAPHIC):
			continue
		if child.role == SECTION and re.search(r"\btext-xs\b|\bh-\[22px\]|\bjustify-between\b", child.klass):
			continue
		if child.role == SECTION and "group" in child.klass.split() and any(_isTool(inner) for inner in child.children[:2]):
			found.extend(blocks(child))
			continue
		text = _listWords(child) if child.tag in ("ul", "ol") else _codeWords(child) or words(child)
		if text:
			found.append((child.tag or "text", text))
	return found


def _listWords(node):
	return "\n".join(words(item) for item in node.children if words(item))


def _codeWords(node):
	if node.role != SECTION or not any(child.role == BUTTON for child in node.children[:1]):
		return ""
	inner = "".join(_inline(child, 4000) for child in node.children[1:]).strip()
	return "Code: {code}".format(code=inner) if inner else ""


def messageText(message):
	return "\n".join(text for _kind, text in blocks(message))


def overlayTitle(node):
	for part in _walk(node, 60):
		if _isTitle(part):
			return words(part)
	return ""


def firstControl(node):
	"""Where the focus belongs in a window that Goose drew over its page: the first field, else the first button that is no
	cross at the top."""
	parts = [part for part in _walk(node, 400) if not part.states & UNAVAILABLE]
	return next((part for part in parts if part.role in ENTRIES), None) or next(
		(part for part in parts if part.role in (BUTTON, MENUBUTTON) and part.name), None)


def suggestion(node):
	"""The words of the item that is chosen in the list / and @ open, or ""."""
	rows = next((part.children for part in node.children if part.children and CLICK_WORDS[3] in part.children[0].klass), [])
	for row in rows:
		if "bg-sidebar-accent" in row.klass.split():
			return ", ".join(words(child) for child in row.children if words(child))
	return ""


def chatName(row):
	"""A chat of the sidebar in words: its name, and what Goose shows beside it as a dot or a turning picture."""
	marks = []
	name = ""
	for child in row.children:
		if isInner(child.klass):
			name = words(child)
		elif child.name:
			marks.append(child.name)
	return ", ".join([name or words(row)] + marks)


def isOpen(row):
	return "bg-background-tertiary" in row.klass.split()


# --- What is said ---

def questionText(question, keys=True):
	tool, answers = question
	what = _toolWords(tool) if tool is not None else ""
	if what:
		text = "Goose asks for your permission. It wants to do this: {what}. The answers are: {answers}."
	else:
		text = "Goose asks for your permission. The answers are: {answers}."
	text = text.format(what=what.rstrip("."), answers=", ".join(answer.name for answer in answers))
	if keys:
		text += " " + "Alt+2 goes to them."
	return text


class Watch:
	"""What is new in the window since the last look, as sentences to say, in order. Says nothing at the first look, so that
	an old conversation is not read out."""

	def __init__(self):
		self.first = True
		self.said = {}
		self.over = set()
		self.asked = None
		self.busy = False
		self.window = self.page = self.item = None

	def news(self, look, answers=True):
		"""[(what kind of news, its words)]: "question", "answer", "done", "window", "page", "item"."""
		found = []
		messages = [m for m in look.messages[-LAST:] if whose(m.klass) == "assistant"]
		question = look.question() if look.busy else None
		asks = question is not None and question[0] is not None and _isTool(question[0]) and "Goose uses: " + _toolWords(question[0])
		if self.first:
			self.said = {m.id: len(blocks(m)) for m in messages}
			self.asked = None
		spoke = False
		for message in messages:
			if message is not messages[-1] and message.id in self.over:
				continue  # said to its end, and no longer the newest
			parts = blocks(message)
			if message is not messages[-1] and not self.first:
				self.over.add(message.id)
			begun = self.said.get(message.id, 0)
			# While Goose still writes, the last piece may be half of a sentence: it waits for the next one, or the end.
			whole = not look.busy or question or message is not messages[-1] or parts and parts[-1][0] == "tool"
			ready = len(parts) if whole else max(begun, len(parts) - 1)
			if ready > begun:
				self.said[message.id] = ready
				if answers and not self.first:
					# What Goose asks about is said with its question, not twice.
					found.extend(("answer", text) for _kind, text in parts[begun:ready] if text != asks)
				spoke = True
		self.said = {key: self.said[key] for key in [m.id for m in messages] if key in self.said}
		key = question and (question[0].id if question[0] is not None else question[1][0].id)
		if question and key != self.asked:
			found.append(("question", questionText(question)))
		self.asked = key
		if self.busy and not look.busy and not self.first:
			found.append(("done", "Goose has finished." if spoke or self.said else "Goose has stopped."))
		self.busy = look.busy
		window = look.overlay.id if look.overlay is not None else None
		if window != self.window and window is not None:
			title = overlayTitle(look.overlay)
			found.append(("window", "Dialog: {title}".format(title=title) if title else "Dialog"))
		self.window = window
		if look.title != self.page and look.title and not self.first and look.overlay is None:
			found.append(("page", look.title))
		self.page = look.title
		item = suggestion(look.suggestions) if look.suggestions is not None else ""
		if item and item != self.item:
			found.append(("item", item))
		self.item = item
		self.first = False
		return found


def stateText(look):
	"""What Goose is doing now, in one or two sentences."""
	question = look.question()
	if question:
		return questionText(question)
	if look.busy:
		status = look.statusText().rstrip(".… ")
		return "Goose is busy: {status}. Alt+5 stops it.".format(status=status) if status else "Goose is busy. Alt+5 stops it."
	if look.box is None:
		return "Goose shows the page {title}. No chat is open.".format(title=look.title) if look.title else "No chat is open in Goose."
	if look.messages:
		return "Goose is ready for your next message."
	return "Goose is ready. Nothing has been asked in this chat yet."


def helpText():
	return (
		"In Goose, Alt+1 goes to the message box. Alt+2 goes to Goose's question, where it asks for your permission. Alt+3 reads "
		"Goose's last answer; pressed again, the message before it. Alt+4 says what Goose is doing. Alt+5 stops it. Alt+6 lists "
		"your chats. In browse mode, B also goes to the areas that only take a click, and D goes from message to message.")


def readBack(look, back):
	"""The message `back` places before the last one that says something, with whose it is; or that there is none."""
	said = [(whose(message.klass), message) for message in look.messages]
	said = [(who, messageText(message)) for who, message in said]
	said = [(who, text) for who, text in said if text]
	if not said:
		return "This chat has no messages yet."
	if back >= len(said):
		return "That was the first message shown."
	who, text = said[-1 - back]
	return ("You: " if who == "user" else "Goose: ") + text
