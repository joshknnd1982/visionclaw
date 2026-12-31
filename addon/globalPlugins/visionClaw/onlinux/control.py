# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what AT-SPI, the accessibility interface of Linux, says a program offers for one control, and
# setting its value there: the counterpart of UI Automation's patterns and its RangeValue pattern (deepquery.py).
# Read in AT-SPI's documentation (Atspi.Value, Atspi.Action, Atspi.EditableText) and in Linda's source
# (linuxPlatform/atspi/client.py: every question goes through its call, which gives up on a program that hangs).
# On Linda's main thread only. What fails raises; deepquery.py answers for that.

import time

import api
from controlTypes import Role, State
from gi.repository import Atspi
from linuxPlatform.atspi import client as atspi

NAME = "AT-SPI, the accessibility interface of Linux"
# How long a control may take to show its new value: a browser hands it to the page, which is another program.
_TAKES = 0.5
_PRESSED = ("press", "click", "activate", "jump", "open", "do default")
_TOOLKITS = {"gtk": "the GTK toolkit, version 3", "GTK": "the GTK toolkit, version 4", "Qt": "the Qt toolkit",
	"Chromium": "the Chromium browser engine, as in Chrome, Edge and Electron programs", "Gecko": "the Firefox browser engine",
	"WebKitGTK": "the WebKit browser engine", "WebKitGtk": "the WebKit browser engine", "VCL": "LibreOffice's own toolkit",
	"J2SE-access-bridge": "Java"}


def valueRange(obj):
	"""The range of a control's value, as deepquery.rangeOf gives it, or None."""
	if "Value" not in obj.atspiInterfaces:
		return None
	now, low, high, _text = atspi.client.value(obj.node)
	return {"now": now, "low": low, "high": high, "small": atspi.call(obj.node, Atspi.Value.get_minimum_increment) or 0.0,
		"readOnly": obj.role == Role.PROGRESSBAR or bool({State.READONLY, State.UNAVAILABLE} & set(obj.states))}


def setValue(obj, value):
	before = atspi.call(obj.node, Atspi.Value.get_current_value)
	if not atspi.call(obj.node, Atspi.Value.set_current_value, float(value)):
		raise OSError("the program did not take the value")
	end = time.monotonic() + _TAKES
	while atspi.call(obj.node, Atspi.Value.get_current_value) == before and before != value and time.monotonic() < end:
		time.sleep(0.01)


def choose(obj):
	"""Choose one of a container's parts, such as a tab of a window, without the mouse. Returns whether the program did."""
	container = obj.selectionContainer
	return container is not None and bool(atspi.client.selectChild(container.node, atspi.client.indexInParent(obj.node)))


def chooseIn(obj, option):
	"""Choose what a combo box offers by its name, without the focus and without a key. Returns whether the program did; the
	caller looks at what the box shows then."""
	if "Selection" not in obj.atspiInterfaces:
		return False
	parts = list(obj.children)
	for part in parts + [one for part in parts for one in part.children]:
		if part.role in (Role.LISTITEM, Role.MENUITEM) and " ".join((part.name or "").split()) == option:
			return bool(atspi.client.selectChild(obj.node, atspi.client.indexInParent(part.node)))
	return False


def before(obj):
	"""(the control of the window in front from which Tab reaches this combo box, how many presses it takes), or (None, 0)."""
	from ..fixruntime import windowNodes
	last, presses = None, 1
	for node in windowNodes(api.getForegroundObject(), whole=("COMBOBOX",)):
		if node.get("obj") is None or {"UNAVAILABLE", "OFFSCREEN"} & set(node["states"]):
			continue
		if node["obj"] == obj:
			return (last, presses) if last is not None else (None, 0)
		if node["role"] == "COMBOBOX":
			presses += 1
		elif "FOCUSABLE" in node["states"] and "INVISIBLE" not in node["states"]:
			last, presses = node["obj"], 1
	return None, 0


def tab():
	from keyboardHandler import KeyboardInputGesture
	KeyboardInputGesture.fromName("tab").send()


def offers(obj):
	"""What a program offers for a control, in the words deepquery.py has for UI Automation's patterns."""
	parts, states = obj.atspiInterfaces, set(obj.states)
	actions = [name.lower() for name, _key in atspi.client.actions(obj.node)] if "Action" in parts else []
	span = valueRange(obj)
	return [name for name, there in (
		("invoke", any(name.startswith(_PRESSED) for name in actions)),
		("toggle", bool({State.CHECKABLE, State.CHECKED, State.PRESSED} & states) or any(name.startswith(("toggle", "check", "uncheck")) for name in actions)),
		("a value in a range", span is not None and span["high"] > span["low"]),
		("a value as text", "EditableText" in parts),
		("expand and collapse", bool({State.EXPANDED, State.COLLAPSED} & states)),
		("select", bool({State.SELECTABLE, State.SELECTED} & states)),
	) if there]


def toolkit(obj):
	name = str(obj.toolkit or "")
	return _TOOLKITS.get(name, name)
