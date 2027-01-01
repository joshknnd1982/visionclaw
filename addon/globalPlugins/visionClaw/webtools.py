# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the web, through the user's own browser and NVDA's browse mode. NVDA already knows a page as
# links, headings, buttons and form fields; these functions read that, so nothing has to be guessed from a
# picture. Every function here must be called on NVDA's main thread.

import os
import time

import api
import textInfos

from .claw import match
from .claw import host

# NVDA's names for kinds of page element, and what to call each in a list.
KINDS = (
	("link", "link"), ("button", "button"), ("edit", "edit field"), ("comboBox", "combo box"),
	("checkBox", "checkbox"), ("radioButton", "radio button"), ("heading", "heading"),
)
FIELD_KINDS = ("edit field", "combo box")
MAX_ITEMS = 500
LABEL_CHARS = 70


class WebItems:
	"""The links, buttons and fields of a page, in the same shape as the overlay's result for a window."""

	web = True

	def __init__(self, items, title):
		self.items = items
		self.title = title


def page():
	"""The web page or other browse mode document the user is in, or None."""
	try:
		import browseMode
		document = api.getFocusObject().treeInterceptor
	except Exception:
		return None
	if isinstance(document, browseMode.BrowseModeDocumentTreeInterceptor) and getattr(document, "isReady", True):
		return document
	return None


def findAgain():
	"""For Linda: where the focus is now, asked of the system and told to Linda as news. Going back in Chromium, Linda lets go of
	the page that is left, and does not always hear that the page before it has the focus again. Linda then reads nothing there."""
	import eventHandler
	focus = api.getDesktopObject().objectWithFocus()
	if focus is not None:
		eventHandler.queueEvent("gainFocus", focus)


def title(document):
	try:
		return (document.rootNVDAObject.name or "").strip()
	except Exception:
		return ""


def address(document):
	try:
		return str(document.documentConstantIdentifier or "")
	except Exception:
		return ""


def _label(node):
	return " ".join(str(getattr(node, "label", "") or "").split())[:LABEL_CHARS]


def headings():
	"""The page's headings in page order, as (level, label, node), or None if not in a page.
	The level is 0 where NVDA does not say it."""
	document = page()
	if document is None:
		return None
	# NVDA gives the headings of each level separately; their order on the page comes from asking for all.
	levels = {}
	for level in range(1, 7):
		try:
			for node in document._iterNodesByType(f"heading{level}"):
				levels.setdefault(_label(node), []).append(level)
		except Exception:
			continue
	found = []
	try:
		nodes = list(document._iterNodesByType("heading"))
	except Exception:
		nodes = []
	for node in nodes[:MAX_ITEMS]:
		label = _label(node)
		if label:
			known = levels.get(label)
			found.append((known.pop(0) if known else 0, label, node))
	return found


def moveTo(item):
	"""Put NVDA's reading position on an item of the page, and have NVDA say it, as quick navigation does."""
	node = item["web"]
	node.moveTo()
	try:
		node.report()
	except Exception:
		pass  # the position has moved; only the announcement is missing


# Kinds whose label in NVDA is their text and not their name: browseMode.TextInfoQuickNavItem._getLabelForProperties
# (release-2026.3.1) labels only "formField", "link", "button" and "landmark" items by their name, so an edit field, a
# combo box, a check box and a radio button are labelled by what they show. That is nothing for an empty field, and the
# option shown for a list to choose from. Found inside NVDA on 2026-12-05: wikipedia.org's empty search field was not
# listed at all, and its language list was "English combo box". Their names are read from their objects (the item's obj,
# browseMode.py, the same release).
NAMED_KINDS = ("edit field", "combo box", "checkbox", "radio button")


def _safe(fn, default=None):
	try:
		return fn()
	except Exception:
		return default


def _field(node, kind, shown, seen):
	"""One field of the page as an item: named by its object's name, else by what it shows; whether it takes typed text
	(editable: an edit field that is not read-only, a combo box that says it can be edited). None for one already listed:
	a combo box that can be edited is found as an edit field too."""
	obj = _safe(lambda: node.obj)
	if obj is not None:
		if any(_safe(lambda: other == obj, False) for other in seen):
			return None
		seen.append(obj)
	name = " ".join(str(_safe(lambda: obj.name, "") or "").split())[:LABEL_CHARS] if obj is not None else ""
	plain = name or shown
	if not plain:
		if kind != "edit field":
			return None
		# An edit field with no name and nothing in it is still a place to type.
		return {"text": "edit field with no name", "plain": "edit field", "kind": kind, "web": node, "editable": True}
	item = {"text": f"{plain} {kind}", "plain": plain, "kind": kind, "web": node}
	states = {getattr(state, "name", str(state)) for state in (_safe(lambda: obj.states, ()) or ())} if obj is not None else set()
	if kind == "edit field":
		item["editable"] = not ({"READONLY", "UNAVAILABLE"} & states)
	elif kind == "combo box":
		item["editable"] = "EDITABLE" in states
		# A list to choose from is said with the option it shows; what is typed into a field is never listed.
		if not item["editable"] and name and shown and shown != name:
			item["text"] = f"{plain} {kind}, {shown}"
	return item


def pageItems():
	"""The links, buttons and form fields of the page the user is in, in page order, or None if not in a page."""
	document = page()
	if document is None:
		return None
	items, seen = [], []
	for nodeType, kind in KINDS:
		try:
			for node in document._iterNodesByType(nodeType):
				label = " ".join(str(node.label or "").split())[:LABEL_CHARS]
				if kind in NAMED_KINDS:
					item = _field(node, kind, label, seen)
					if item is not None:
						items.append(item)
				elif label:
					items.append({"text": f"{label} {kind}", "plain": label, "kind": kind, "web": node})
				if len(items) >= MAX_ITEMS:
					break
		except Exception:
			continue  # this kind of element is not known to this kind of document
	return WebItems(items, title(document))


# How long the blocks of one page are told apart, on NVDA's main thread; what is left of a very long page comes as it is.
BLOCK_SECONDS = 1.0


def blockText(document, info):
	"""The text of a stretch of a page, each block on a line of its own. NVDA's copy of a page (virtualBuffers.VirtualBuffer)
	does not always end a block: a heading and the paragraph after it come as "Opening hoursWe are open". NVDA itself
	therefore copies a page block by block (_get_clipboardText there, release-2026.3.1), and so is it read here. Other
	documents, such as Word's, have their lines already. Main thread."""
	from . import fixruntime
	whole = info.text or ""
	try:
		if not fixruntime.isPage(document):
			return whole
		lines, at, until = [], 0, time.monotonic() + BLOCK_SECONDS
		for block in info.getTextInChunks(textInfos.UNIT_PARAGRAPH):
			lines.append(block.strip("\r\n"))
			at += len(block)
			if time.monotonic() > until:
				break
		lines.append(whole[at:])
		return "\n".join(line for line in lines if line)
	except Exception:
		return whole  # the page changed while it was read


def pageText():
	"""(title, text) of the page the user is in, from its main heading on where it has one, or None."""
	document = page()
	if document is None:
		return None
	whole = document.makeTextInfo(textInfos.POSITION_ALL)
	part = whole
	# Most pages begin with menus and banners; the first main heading is where the content starts.
	try:
		heading = next(iter(document._iterNodesByType("heading1")), None)
		if heading is not None:
			rest = heading.textInfo.copy()
			rest.setEndPoint(whole, "endToEnd")
			if len(rest.text or "") > 200:
				part = rest
	except Exception:
		pass
	return title(document), blockText(document, part)


def activate(item):
	"""Follow a link, press a button, or go into a field, the way Enter does in browse mode."""
	item["web"].activate()


def fieldIndex(reference, items):
	"""Which form field a model means, by number in the list or by name, among the fields only."""
	fields = [i for i, item in enumerate(items) if item.get("kind") in FIELD_KINDS]
	index = match.itemIndex(reference, [items[i]["plain"] for i in range(len(items))])
	if index is not None and index in fields:
		return index
	found = match.best(reference, [items[i]["plain"] for i in fields])
	if found is not None:
		return fields[found]
	# "the search box" on a page with one field means that field.
	return fields[0] if len(fields) == 1 else None


def openAddress(url):
	"""Open a web address in the user's default browser. The address must already be checked."""
	if not url.lower().startswith(("http://", "https://")) or any(c in url for c in " \"'<>"):
		raise ValueError("Not a web address.")
	(host if host.LINUX else os).startfile(url)
