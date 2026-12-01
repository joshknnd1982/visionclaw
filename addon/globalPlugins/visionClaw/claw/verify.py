# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - where VisionClaw acts, checked by plain code right before it acts. No NVDA dependencies.
#
# The owner said on 2026-11-24, after "type hello there" went nowhere inside NVDA (the yes to the question was given,
# and the text was typed while NVDA's own hidden window was in front): "visionclaw must always verify the current app,
# object, control, window, state, role, and whether browse mode is enabled or focus mode is enabled before acting", and:
# "and class, too. and any other object properties I may have forgotten to mention. including in web browsers,
# websites, and all foreground apps. current window and everything in it should take priority."
#
# So what is about to be acted on is read from the running NVDA at that moment (gototools.spot: the program, the
# window in front with its handle, class, title and kind, the control that has the focus with its kind, class, name and
# states, and whether a web page is in browse mode or focus mode), never taken from what was remembered or what a model
# wrote; and where it does not fit, nothing is done and the sentence says what was found. A fact that could not be read
# is held against nothing: the place is then not known, and the older behaviour stands.
#
# The kinds of control and the states are NVDA's own names, read from NVDA 2026.3.1's controlTypes (tests/
# nvda_objects.json). That Enter or Space on a form field in browse mode switches to focus mode, and that NVDA+Space
# switches between the two, was read in the user guide of the NVDA installed on the owner's computer (2026.3.1,
# "Browse Mode") and in its commands (toggleVirtualBufferPassThrough, kb:NVDA+space).

# How long NVDA's own facts may lag behind Windows after a question was answered, and how often they are read again.
SETTLE_SECONDS = 1.0
LOOK_SECONDS = 0.1
# After VisionClaw's own question closes, Windows gives the window back its focus a moment later, on the control that had
# it before the question. A click or a key that comes while the focus is still moving lands where it should not: a menu
# that just opened closes again, a box that was given the focus loses it. Found inside NVDA on 2026-11-25: Notepad's File
# menu clicked right after "Click File?" did not open, and the Encoding box of Notepad's Save as window lost the focus
# before VisionClaw's first arrow press. So the focus must have stayed on one control this long before VisionClaw acts.
STEADY_SECONDS = 0.3

# Kinds of control on which typed letters do something else than type: a space presses a button, toggles a check box
# or a switch, chooses a radio button, a tab or a menu item; a letter opens a menu or moves a slider. A list and a tree
# are not here: typing letters there jumps to the item they begin, which is a keyboard way of its own.
TAKES_NO_TEXT = frozenset((
	"BUTTON", "TOGGLEBUTTON", "SPLITBUTTON", "MENUBUTTON", "DROPDOWNBUTTON", "TREEVIEWBUTTON", "LINK", "CHECKBOX",
	"RADIOBUTTON", "SWITCH", "MENUITEM", "CHECKMENUITEM", "RADIOMENUITEM", "MENUBAR", "MENU", "POPUPMENU", "TAB",
	"TABCONTROL", "SLIDER", "SCROLLBAR"))
# Kinds of control that take typed text. Only for NVDA's own windows, where anything else is not typed into.
TAKES_TEXT = frozenset((
	"EDITABLETEXT", "PASSWORDEDIT", "DOCUMENT", "RICHEDIT", "TERMINAL", "COMBOBOX", "SPINBUTTON", "IPADDRESS",
	"HOTKEYFIELD", "EDITBAR", "DATEEDITOR", "TABLECELL"))
# A terminal takes typing whatever it says of itself: its text is read-only to screen readers, its input is the keys.
ALWAYS_TEXT = frozenset(("TERMINAL",))


def _text(facts, key):
	"""A fact as plain text, "" where it is not text: a fact that is not what NVDA gives is not known."""
	value = (facts or {}).get(key)
	return value if isinstance(value, str) else ""


def _handle(facts):
	value = (facts or {}).get("window")
	return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _states(facts):
	return {str(state) for state in (facts.get("focusStates") or ())}


def thing(facts):
	"""The control that has the focus, in NVDA's words: the button "Save", an edit field with no name."""
	role = facts.get("focusRoleText") or ""
	name = facts.get("focusName") or ""
	if role and name:
		return f"the {role} \"{name}\""
	if name:
		return f"\"{name}\""
	return f"a {role} with no name" if role else "a control NVDA cannot name"


def window(facts):
	"""The window in front, in words: "Untitled - Notepad" of notepad."""
	title, app = facts.get("title") or "", facts.get("app") or ""
	if title and app:
		return f"\"{title}\" of {app}"
	return f"\"{title}\"" if title else (app or "a window NVDA cannot name")


def _known(facts):
	return bool(_text(facts, "app") or _text(facts, "title") or _handle(facts))


def moved(before, now):
	"""A sentence where the window in front now is not the one that was in front before (a question was asked between
	them); "" where it is the same, or where either could not be read. The same window is told by its handle where both
	have one, else by its program and class; a title alone tells nothing, as it changes when a document is typed into
	("*Untitled") or a page loads."""
	if not _known(before) or not _known(now):
		return ""
	if _handle(before) and _handle(now):
		same = _handle(before) == _handle(now)
	elif _text(before, "windowClass") and _text(now, "windowClass"):
		same = (_text(before, "app").lower(), _text(before, "windowClass")) == (
			_text(now, "app").lower(), _text(now, "windowClass"))
	else:
		return ""
	if same:
		return ""
	return (f"Nothing was done: VisionClaw does not act on another window than the one it was about to act on. When you "
		f"were asked, {window(before)} was in front; now {window(now)} is. Go back to "
		f"{before.get('title') or 'that window'} and ask again.")


def focusMoved(before, now):
	"""A sentence where the control that has the focus now is not the one that had it before: another kind, name or
	class. Its states and value may change (it was typed into, selected). "" where it is the same or was not read."""
	if not (_text(before, "focusRole") or _text(before, "focusName")) or not (
			_text(now, "focusRole") or _text(now, "focusName")):
		return ""
	keys = ("focusRole", "focusName", "focusClass", "focusUIAClass")
	if all(_text(before, key) == _text(now, key) for key in keys):
		return ""
	return (f"Nothing was done: VisionClaw does not act on another control than the one it was about to act on. When you "
		f"were asked, the focus was on {thing(before)}; now it is on {thing(now)}. Go back to "
		f"{before.get('focusName') or 'that control'} and ask again.")


# Windows' frame for the apps of the Microsoft Store. NVDA names the window in front after it, whatever app it holds; the
# app itself is the one that has the focus inside it. Found inside NVDA on 2026-11-25: the store game Pinball Star was
# called "applicationframehost" in the answer and in the file of layouts, where every store app would have shared one.
FRAME_HOSTS = frozenset(("applicationframehost",))


def programOf(outer, inner=""):
	"""The program in front by name: inner, the app of the control that has the focus, where outer, the app of the window
	in front, is Windows' frame for store apps; outer otherwise."""
	outer, inner = str(outer or ""), str(inner or "")
	if outer.lower() in FRAME_HOSTS and inner and inner.lower() not in FRAME_HOSTS:
		return inner
	return outer


def sameFocus(before, now):
	"""Whether the focus is on the same control in both readings, by its kind, name and classes, for STEADY_SECONDS.
	True where either could not be read: then there is nothing to wait for."""
	keys = ("focusRole", "focusName", "focusClass", "focusUIAClass")
	if not (_text(before, "focusRole") or _text(before, "focusName")) or not (
			_text(now, "focusRole") or _text(now, "focusName")):
		return True
	return all(_text(before, key) == _text(now, key) for key in keys) and _handle(before) == _handle(now)


def typing(facts):
	"""A sentence where what has the focus does not take typed text, and nothing may be typed; "" where it does, or
	where nothing could be read."""
	if not _known(facts) and not facts.get("focusRole"):
		return ""
	role, states = facts.get("focusRole") or "", _states(facts)
	if facts.get("browse") is True:
		return ("Nothing was typed: VisionClaw does not type on a web page in browse mode, where letters move NVDA's "
			"reading position instead of typing. Go to the field where the text goes, press Enter on it or NVDA+Space to "
			"turn on focus mode, then ask again.")
	if "EDITABLE" in states:
		return ""
	what = thing(facts)
	if role in TAKES_NO_TEXT:
		return (f"Nothing was typed: VisionClaw does not type on {what}, where typed letters would press, choose or move "
			f"something instead of typing. Move to the field where the text goes, then ask again.")
	if "UNAVAILABLE" in states:
		return f"Nothing was typed: VisionClaw does not type on {what}, which is unavailable. Nothing there takes text now."
	if "READONLY" in states and role not in ALWAYS_TEXT:
		return (f"Nothing was typed: VisionClaw does not type on {what}, which is read-only. Move to the field where the "
			f"text goes, then ask again.")
	if str(facts.get("app") or "").lower() == "nvda" and role not in TAKES_TEXT:
		return (f"Nothing was typed: VisionClaw does not type into NVDA itself, which is in front with the focus on {what}, "
			f"not on a field. Go to the program where the text goes, then ask again.")
	return ""


def checked(facts):
	"""What was checked before acting, in one line for VisionClaw's log. Never the value of a field: that may be text
	the user typed in another program."""
	if not facts:
		return "Where VisionClaw was to act could not be read."
	parts = [f"program {facts.get('app') or '?'}", f"window {window(facts)}"]
	if facts.get("windowClass"):
		parts.append(f"window class {facts['windowClass']}")
	if facts.get("windowRole"):
		parts.append(f"window kind {facts['windowRole']}")
	parts.append(f"focus {thing(facts)}")
	if facts.get("focusRole"):
		parts.append(f"kind {facts['focusRole']}")
	for key, label in (("focusClass", "class"), ("focusUIAClass", "UI Automation class")):
		if facts.get(key):
			parts.append(f"{label} {facts[key]}")
	states = sorted(_states(facts))
	if states:
		parts.append("states " + ", ".join(states))
	if facts.get("browse") is True:
		parts.append("browse mode")
	elif facts.get("browse") is False:
		parts.append("focus mode")
	if facts.get("own"):
		parts.append("VisionClaw's own window")
	return "Checked before acting: " + "; ".join(parts) + "."
