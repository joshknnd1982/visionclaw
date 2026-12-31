# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what addon/appModules/goose.py needs of Linda for the window of Goose Desktop. On Windows it reads
# that window through IAccessible2; here the same window, Chromium's on both, is read through AT-SPI. Chromium gives it the
# same class names, tags and ids, so all that claw/goosewindow.py knows of the window holds: AtspiNode is the counterpart of
# its ComNode, with the same numbers for the kinds of thing (goosewindow.py's, IAccessible2's).
#
# Read in Linda's source: linuxPlatform/atspi/batch.py (many questions at once, on a connection of its own, main thread),
# virtualBuffers/atspi.py (browse mode: the class names are not in Linda's copy of the page, so they are asked for),
# engine/vbufengine/render.cpp (which facts are in that copy; "static" with a tag is a frame of text, as <strong> is).
#
# Goose may stop answering while it works. One question that is not answered in time ends the whole look (Reader), so that
# Linda goes on at once and is not held up again by each part of the window.

import ctypes
import heapq
import time

import api
import NVDAHelper
from gi.repository import Atspi, GLib
from linuxPlatform.atspi import batch, handler
from linuxPlatform.atspi.client import NodeGone
from NVDAObjects.AtSpi.chromium import ChromiumObject
from controlTypes import Role
from virtualBuffers import VBufRemote_nodeHandle_t, VirtualBufferQuickNavItem
from virtualBuffers.atspi import identifiers

from ..claw import goosewindow as G

# A look at the whole window may take this many seconds, one thing asked about by itself this many.
LOOK_SECONDS, THING_SECONDS = 1.5, 0.5
# Things that are asked about together, of those in one row, because the next one is mostly wanted too.
TOGETHER = 8
_CLIMB = 60
COMPONENT, ACTION = "org.a11y.atspi.Component", "org.a11y.atspi.Action"
_NOTHING = "/org/a11y/atspi/null"
_NAME = GLib.Variant("(ss)", (batch.ACCESSIBLE, "Name"))
_PARENT = GLib.Variant("(ss)", (batch.ACCESSIBLE, "Parent"))
_FACTS = ("role", "name", "attributes", "states", "children")
_KINDS = {
	"button": G.BUTTON, "push button": G.BUTTON, "push button menu": G.MENUBUTTON, "toggle button": G.SWITCH, "switch": G.SWITCH,
	"check box": G.CHECKBOX, "radio button": G.RADIO, "combo box": G.COMBO, "entry": G.FIELD, "password text": G.FIELD, "text": G.FIELD,
	"spin button": G.SPIN, "heading": G.HEADING, "label": G.LABEL, "paragraph": G.PARAGRAPH, "link": G.LINK, "image": G.GRAPHIC, "icon": G.GRAPHIC,
	"section": G.SECTION, "form": G.SECTION, "panel": G.GROUPING, "grouping": G.GROUPING, "log": G.GROUPING, "landmark": G.LANDMARK,
	"dialog": G.DIALOG, "alert": G.DIALOG, "document web": G.DOCUMENT, "document frame": G.DOCUMENT, "menu": G.MENU, "popup menu": G.MENU, "menu item": G.MENUITEM}


class Silent(TimeoutError):
	"""Goose does not answer."""


class Reader:
	"""Asks Goose, until it has been silent once or the time is over."""

	def __init__(self, seconds):
		self.until = time.monotonic() + seconds
		self.silent = False

	def ask(self, calls):
		left = self.until - time.monotonic()
		if self.silent or left <= 0:
			self.silent = True
			raise Silent
		answers = batch.run(calls, left)
		if any(answer is batch.UNANSWERED for answer in answers):
			self.silent = True
			raise Silent
		return answers


def _questions(place):
	bus, path = place
	return (
		(bus, path, batch.ACCESSIBLE, "GetRole", None, "(u)"), (bus, path, batch.PROPERTIES, "Get", _NAME, "(v)"),
		(bus, path, batch.ACCESSIBLE, "GetAttributes", None, "(a{ss})"), (bus, path, batch.ACCESSIBLE, "GetState", None, "(au)"),
		(bus, path, batch.ACCESSIBLE, "GetChildren", None, "(a(so))"))


def _kind(number, attributes, states):
	"""goosewindow.py's number for a kind of thing of AT-SPI's."""
	try:
		role = Atspi.role_get_name(Atspi.Role(number))
	except (TypeError, ValueError):
		return 0
	if role == "static":
		return G.TEXTFRAME if attributes.get("tag") and attributes["tag"] != "::marker" else G.STATICTEXT
	kind = _KINDS.get(role, 0)
	if kind == G.BUTTON and (attributes.get("haspopup") or "false") != "false":
		return G.MENUBUTTON
	return kind


def _marks(words):
	"""goosewindow.py's states, of AT-SPI's as they come: StateType n is bit n."""
	bits = sum(int(word) << 32 * number for number, word in enumerate(words))

	def has(state):
		return bool(bits >> int(state) & 1)
	kinds = Atspi.StateType
	return ((G.FOCUSED if has(kinds.FOCUSED) else 0) | (G.PRESSED if has(kinds.PRESSED) else 0) | (G.CHECKED if has(kinds.CHECKED) else 0)
		| (0 if has(kinds.SENSITIVE) or has(kinds.ENABLED) else G.UNAVAILABLE))


class AtspiNode(G.Node):
	"""A thing of the real window, by its place: (the program's name on the bus, the thing's path)."""

	def __init__(self, place, reader, above=None, row=None):
		super().__init__()
		self.place, self.reader, self.above, self.row = place, reader, above, row
		self.facts = None

	def _load(self):
		if self.facts is not None:
			return self.facts
		here = [self]
		if self.row is not None:
			at = next(number for number, one in enumerate(self.row) if one is self)
			# Counted from the end, where a conversation goes on.
			last = len(self.row) - (len(self.row) - 1 - at) // TOGETHER * TOGETHER
			here = [one for one in self.row[max(0, last - TOGETHER):last] if one.facts is None]
		answers = self.reader.ask([call for one in here for call in _questions(one.place)])
		for number, one in enumerate(here):
			role, name, attributes, states, children = answers[number * 5:number * 5 + 5]
			attributes = attributes[0] if attributes else {}
			one.facts = {
				"role": _kind(role[0], attributes, states) if role else 0, "name": name[0] if name and isinstance(name[0], str) else "",
				"attributes": attributes, "states": _marks(states[0]) if states else 0,
				"children": [tuple(child) for child in children[0] if child[1] != _NOTHING] if children else []}
		return self.facts

	def _fact(self, which):
		if which == "id":
			return self.place
		if which == "value":
			return ""
		return self._load()[which]

	attrs = property(lambda self: self._once("attrs", lambda: self._fact("attributes"), {}))

	def _kids(self):
		row = []
		row.extend(AtspiNode(place, self.reader, self, row) for place in self._load()["children"])
		return row

	def _up(self):
		if self.above is not None:
			return self.above
		answer = self.reader.ask([(*self.place, batch.PROPERTIES, "Get", _PARENT, "(v)")])[0]
		return AtspiNode(tuple(answer[0]), self.reader) if answer and answer[0][1] != _NOTHING else None

	def _do(self, interface, method, words, reply):
		answer = batch.run([(*self.place, interface, method, words, reply)], THING_SECONDS)[0]
		if not answer or not answer[0]:
			raise OSError(f"Goose did not do it: {method} of {self.name!r}")

	def press(self):
		self._do(ACTION, "DoAction", GLib.Variant("(i)", (0,)), "(b)")

	def focus(self):
		self._do(COMPONENT, "GrabFocus", None, "(b)")


# --- What appModules/goose.py asks for ---

class Document(ChromiumObject):
	"""The page, which Linda reads in browse mode."""


def isPage(obj, classes):
	return ChromiumObject in classes and obj.atspiRole == "document web"


def isPart(classes):
	return ChromiumObject in classes


def attributesOf(obj):
	return obj.atspiAttributes


def nodeOf(obj):
	return AtspiNode(obj.node.key, Reader(THING_SECONDS))


def pageOf(obj):
	"""The page an object with the focus is in, as Linda's node, or None."""
	node = getattr(obj, "node", None)
	try:
		for _step in range(_CLIMB):
			if node is None or handler.isApplication(node):
				return None
			if handler.client().role(node) == "document web":
				return node
			node = handler.client().parent(node)
	except NodeGone:
		pass
	return None


def rootOf(page, module):
	"""(the page as Linda's node, what is in it) or (None, None). A page that is gone, or that no focus has told of, is
	looked for in the window in front, where that is one of Goose's."""
	client = handler.client()
	for again in (False, True):
		if again:
			window = api.getForegroundObject()
			page = None
			try:
				if getattr(window, "appModule", None) is module and getattr(window, "node", None) is not None:
					page = client.firstMatchWithRole(window.node, "document web")
			except NodeGone:
				pass
		if page and not client.isHung(page.busName):
			root = AtspiNode(page.key, Reader(LOOK_SECONDS))
			if root.children:
				return page, root
			if root.reader.silent:
				break
	return None, None


def isWhole(root):
	"""Whether everything a look asked for was answered. What came of one that was not is not to be believed."""
	return not root.reader.silent


# --- Browse mode ---

def partOf(document, where):
	"""A control of Linda's copy of the page, by its identifiers there, or None."""
	bus = identifiers.busName(where[0])
	return AtspiNode((bus, identifiers.path(where[1])), Reader(THING_SECONDS)) if bus and where[1] else None


_SECTION = [str(Role.SECTION.value)]


def _areas(document, nodeType, direction, pos):
	"""The areas of Goose's window that only take a click, which are buttons here."""
	for item in document._iterNodesByAttribs({"role": _SECTION, "atspi::action_click": ["1"]}, direction, pos, nodeType):
		node = partOf(document, item.vbufFieldIdentifier)
		if node is not None and G.clickRole(node.klass):
			yield item


def _messages(document, nodeType, direction, pos):
	"""The messages of the conversation, which are landmarks here. Each is asked for by itself: a search in Linda's copy of the
	page gives one thing for each place, the outermost, and the first message begins where the box around all of them does."""
	lib, handle = NVDAHelper.localLib, document.VBufHandle
	here = pos._startOffset if pos else None
	items = []
	for message in G.Look(AtspiNode(document.rootNVDAObject.node.key, Reader(LOOK_SECONDS))).messages:
		bus, path = message.id
		node, start, end = VBufRemote_nodeHandle_t(), ctypes.c_int(), ctypes.c_int()
		lib.VBuf_getControlFieldNodeWithIdentifier(handle, identifiers.docHandle(bus), identifiers.id(path), ctypes.byref(node))
		if not node:
			continue
		lib.VBuf_getFieldNodeOffsets(handle, node, ctypes.byref(start), ctypes.byref(end))
		if here is None or (start.value > here if direction == "next" else start.value < here if direction == "previous" else start.value <= here < end.value):
			items.append(VirtualBufferQuickNavItem(nodeType, document, node, start.value, end.value))
	return items if direction == "next" else items[::-1]


def ofKind(document, found, nodeType, direction, pos):
	"""What browse mode finds of a kind, `found` by Linda, with the parts of Goose's window that are of it too, in order."""
	more = {"button": _areas, "landmark": _messages}.get(nodeType)
	if more is None:
		return found
	return heapq.merge(found, more(document, nodeType, direction, pos), key=lambda item: item.textInfo._startOffset, reverse=direction != "next")
