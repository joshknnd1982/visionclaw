# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A made-up window for the tests of learning a window quick or deep (claw/windowlearn.py).

The window Space Trader of the program spacetrader, as NVDA would say its objects: a menu bar with three menus, a tool
bar with three buttons, the list Cargo on the left, the table Market in the centre, two buttons and a status bar at the
bottom. Nothing here is a real program. tests/eval/answers-learn.json takes its words from these facts, so a change
here needs that set's words checked again.

  raw()        the objects, one dictionary each, as windowlearntools gathers them for claw/windowlearn.fromObjects
  spaceTrader  the window as a Map, deep or quick
  before()     the same window as it was learned before, without the button Save
"""
import harness  # noqa: F401
from visionClaw.claw import appaccess
from visionClaw.claw import windowlearn as W

WINDOW = (100, 50, 1100, 850)  # the window's place on a made-up screen: 1000 wide, 800 high
PROGRAM, TITLE, CLASS = "spacetrader", "Space Trader", "SpaceTraderMain"


def _box(left, top, right, bottom):
	"""A place given as shares of the window, as a place on the made-up screen."""
	return (WINDOW[0] + left * 10, WINDOW[1] + top * 8, WINDOW[0] + right * 10, WINDOW[1] + bottom * 8)


def raw(save=True):
	"""The objects of the window in the order NVDA gives them. save: whether the tool bar has the button Save."""
	found = [
		{"id": 1, "up": None, "role": "WINDOW", "roleText": "window", "name": TITLE, "box": WINDOW},
		{"id": 2, "up": 1, "role": "MENUBAR", "roleText": "menu bar", "name": "", "box": _box(0, 0, 100, 4)},
		{"id": 3, "up": 2, "role": "MENUITEM", "roleText": "menu item", "name": "Game", "shortcut": "Alt+G", "box": _box(0, 0, 8, 4),
			"group": (1, 3, 0), "focusable": True},
		{"id": 4, "up": 2, "role": "MENUITEM", "roleText": "menu item", "name": "Trade", "shortcut": "Alt+T", "box": _box(8, 0, 16, 4),
			"group": (2, 3, 0), "focusable": True},
		{"id": 5, "up": 2, "role": "MENUITEM", "roleText": "menu item", "name": "Help", "shortcut": "Alt+H", "box": _box(16, 0, 24, 4),
			"group": (3, 3, 0), "focusable": True},
		{"id": 6, "up": 1, "role": "TOOLBAR", "roleText": "tool bar", "name": "", "box": _box(0, 4, 100, 10)},
		{"id": 7, "up": 6, "role": "BUTTON", "roleText": "button", "name": "New Game", "shortcut": "Control+N",
			"box": _box(1, 5, 11, 9), "states": ["FOCUSABLE", "FOCUSED"]},
		{"id": 8, "up": 6, "role": "BUTTON", "roleText": "button", "name": "Load", "shortcut": "Control+L", "box": _box(12, 5, 22, 9),
			"states": ["FOCUSABLE"]},
		{"id": 9, "up": 6, "role": "BUTTON", "roleText": "button", "name": "Save", "shortcut": "Control+S", "box": _box(23, 5, 33, 9),
			"states": ["FOCUSABLE"]},
		{"id": 10, "up": 1, "role": "PANE", "roleText": "pane", "name": "", "box": _box(0, 10, 100, 86)},
		{"id": 11, "up": 10, "role": "STATICTEXT", "roleText": "text", "name": "Cargo", "box": _box(1, 11, 24, 14)},
		{"id": 12, "up": 10, "role": "LIST", "roleText": "list", "name": "Cargo", "box": _box(1, 14, 24, 85), "labelledBy": "Cargo",
			"states": ["FOCUSABLE"], "controls": ["Market"]},
	]
	found += [{"id": 20 + at, "up": 12, "role": "LISTITEM", "roleText": "list item", "name": name, "asked": at < 3}
		for at, name in enumerate(("Ore", "Water", "Spice", "Grain", "Silk", "Tools", "Fuel", "Gems", "Robots", "Medicine", "Wine", "Maps"))]
	found += [
		{"id": 40, "up": 10, "role": "TABLE", "roleText": "table", "name": "Market", "box": _box(26, 14, 99, 85), "rows": 8, "columns": 4,
			"states": ["FOCUSABLE"]},
		{"id": 41, "up": 40, "role": "TABLECOLUMNHEADER", "roleText": "column header", "name": "Goods"},
		{"id": 42, "up": 40, "role": "TABLECOLUMNHEADER", "roleText": "column header", "name": "Price"},
		{"id": 43, "up": 40, "role": "TABLECOLUMNHEADER", "roleText": "column header", "name": "Stock"},
		{"id": 44, "up": 40, "role": "TABLECOLUMNHEADER", "roleText": "column header", "name": "Trend"},
		{"id": 45, "up": 40, "role": "TABLECELL", "roleText": "cell", "name": "Ore", "row": 2, "column": 1},
		{"id": 50, "up": 1, "role": "BUTTON", "roleText": "button", "name": "Buy", "box": _box(70, 88, 83, 94), "states": ["FOCUSABLE"]},
		{"id": 51, "up": 1, "role": "BUTTON", "roleText": "button", "name": "Sell", "box": _box(85, 88, 98, 94), "states": ["FOCUSABLE"]},
		{"id": 52, "up": 1, "role": "STATUSBAR", "roleText": "status bar", "name": "", "box": _box(0, 95, 100, 100)},
		{"id": 53, "up": 1, "role": "BUTTON", "roleText": "button", "name": "Hidden", "states": ["INVISIBLE"]},
	]
	return [item for item in found if save or item["id"] != 9]


def ident():
	return appaccess.windowId(CLASS, TITLE, [PROGRAM, "Space Trader"])


def spaceTrader(mode=W.DEEP, save=True, day="2026-11-23", **more):
	"""The window as a Map. Deep: from its objects. Quick: from what a picture of it would show."""
	if mode == W.QUICK:
		things = W.fromPicture(pictureItems(save), (1000, 800))
		return W.Map(PROGRAM, TITLE, ident(), "window", W.QUICK, things, kinds=("game",), windowClass=CLASS, day=day,
			nvda="2026.3.1", visionclaw="test", **more)
	objects = raw(save)
	things, texts, hidden = W.fromObjects(objects, WINDOW)
	facts = dict(asked=len(objects) - 9, found=len(objects), hidden=hidden, texts=texts, focus=7)
	facts.update(more)
	return W.Map(PROGRAM, TITLE, ident(), "window", W.DEEP, things, kinds=("game",), windowClass=CLASS, day=day,
		nvda="2026.3.1", visionclaw="test", **facts)


def before():
	"""The window as it was learned on 2026-11-20, deep, without the button Save."""
	return spaceTrader(save=False, day="2026-11-20")


def answer(asked):
	"""What the tool learn_layout would say about the made-up window, with claw/windowlearn's own plain code: the
	stand-in of the live tests (tests/live_orchestrator.py). Nothing is looked at, kept or changed. The window is on
	file from 2026-11-20, learned deep, without the button Save, so that Save is what changed."""
	wish = W.wish(asked) or {"do": W.SAY, "mode": W.modeOf(asked), "subject": "", "fresh": False}
	do = wish["do"]
	found = spaceTrader(W.QUICK if wish.get("mode") == W.QUICK else W.DEEP)
	keys = {"title": "NVDA+T", "focus": "NVDA+Tab", "status": "NVDA+End"}
	stored = "This is kept in VisionClaw's file of layouts for the program spacetrader."
	if do in (W.LEARN, W.SAY):
		return W.overview(found, None, stored)
	if do == W.MORE:
		return W.more(found)
	if do == W.KEYS:
		return W.keysText(found, keys)
	if do == W.LAYOUT:
		return W.layoutText(found)
	if do == W.RELATIONS:
		return W.relationsText(found)
	if do == W.WHERE:
		return W.whereText(found, wish.get("subject") or "")
	if do == W.NEAR:
		return W.nearText(found, wish.get("subject") or "", wish.get("side") or "")
	if do == W.REGION:
		region = W.regionAsked(found, wish.get("subject") or "")
		return W.regionText(found, region) if region is not None else W.whereText(found, wish.get("subject") or "")
	if do == W.CHANGED:
		return W.changedText(before(), found) + " " + stored
	if do == W.TOUR:
		return W.Tour(found).start()
	if do == W.NEXT:
		tour = W.Tour(found)
		tour.start()
		return tour.next()
	if do == W.BACK:
		return W.Tour(found).back()
	if do == W.STOP:
		return "The tour of Space Trader is ended. What was learned of it stays."
	return "Forgot how 1 window of the program spacetrader is laid out."


def pictureItems(save=True):
	"""What plain code finds in a picture of the window (the overlay's items), with places in the picture's pixels."""
	def px(left, top, right, bottom):
		return (left * 10, top * 8, right * 10, bottom * 8)

	items = [
		{"kind": "text", "text": "Game", "plain": "Game", "area": "top", "box": px(0, 0, 8, 4)},
		{"kind": "text", "text": "Trade", "plain": "Trade", "area": "top", "box": px(8, 0, 16, 4)},
		{"kind": "text", "text": "Help", "plain": "Help", "area": "top", "box": px(16, 0, 24, 4)},
		{"kind": "text", "role": "button", "text": "New Game button", "plain": "New Game", "area": "top", "box": px(1, 5, 11, 9)},
		{"kind": "text", "role": "button", "text": "Load button", "plain": "Load", "area": "top", "box": px(12, 5, 22, 9)},
		{"kind": "text", "role": "button", "text": "Save button", "plain": "Save", "area": "top", "box": px(23, 5, 33, 9)},
		{"kind": "text", "role": "heading", "text": "Cargo heading", "plain": "Cargo", "area": "left", "box": px(1, 11, 24, 14)},
		{"kind": "text", "text": "Ore", "plain": "Ore", "area": "left", "box": px(1, 15, 24, 19)},
		{"kind": "text", "text": "Water", "plain": "Water", "area": "left", "box": px(1, 20, 24, 24)},
		{"kind": "text", "text": "Goods", "plain": "Goods", "area": "main", "box": px(27, 15, 44, 19)},
		{"kind": "text", "text": "Price", "plain": "Price", "area": "main", "box": px(45, 15, 62, 19)},
		{"kind": "icon", "name": "", "area": "main", "box": px(90, 20, 96, 26)},
		{"kind": "text", "role": "button", "text": "Buy button", "plain": "Buy", "area": "bottom", "box": px(70, 88, 83, 94)},
		{"kind": "text", "role": "button", "text": "Sell button", "plain": "Sell", "area": "bottom", "box": px(85, 88, 98, 94)},
		{"kind": "text", "text": "Credits 500", "plain": "Credits 500", "area": "bottom", "box": px(1, 96, 30, 99)},
	]
	return [item for item in items if save or item.get("plain") != "Save"]
