# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what a tool that changed something found when it looked again, said in words by plain code. The owner
# said on 2026-11-23: "visionclaw must use a tool, verify, use another tool, verify, do one small thing, verify". A
# tool's own code reads the state again from NVDA, the window, the file system or Windows; this module only compares
# what was read before and after and words it, so that it can be tested without NVDA. What a read finds is said as it
# is, never better than it is: "not confirmed" where nothing could be read. No NVDA dependencies.

from . import landing, scrolling

# Said where the place or the control could not be read afterwards.
NOT_READ = "VisionClaw could not read {what} afterwards, so {done} is not confirmed."


def _words(text):
	return " ".join(str(text or "").split()).casefold()


def keysText(before, after):
	"""What pressing keys did, from where the user was before and after (gototools.spot): where the focus is now when
	the window, the control, its value or the mode of a page changed, else that nothing NVDA can see changed."""
	if not after:
		return NOT_READ.format(what="where the focus is", done="what the keys did")
	changed = not before or landing.moved(before, after) or (
		before.get("focusValue") or "") != (after.get("focusValue") or "") or (
		sorted(before.get("focusStates") or ()) != sorted(after.get("focusStates") or ()))
	if not changed:
		return ("Afterwards NVDA reports the same window, control and value as before, so nothing NVDA can see "
			"changed.")
	place = landing.placeText(after)
	said = "Afterwards, y" + place[1:] if place.startswith("You") else "Afterwards: " + place
	dialog = landing.dialogText(before or {}, after) if before else ""
	return f"{said} {dialog}".strip()


def pictureText(before, after):
	"""Whether the window's picture changed between before and after (pictures of the same place), as scrolling tells
	whether a scroll moved anything (claw/scrolling.py, moved and MOVED_SHARE). Only that it changed is said: what
	changed in a picture is not read here."""
	if not all(hasattr(picture, "size") and hasattr(picture, "convert") for picture in (before, after)) or (
			before.size != after.size):
		return ("VisionClaw could not compare the window's picture before and after, so what it did is not "
			"confirmed.")
	if scrolling.moved(before, after) < scrolling.MOVED_SHARE:
		return NO_CHANGE_IN_PICTURE
	return CHANGED


# Said by pictureText where the picture changed, and where it did not.
CHANGED = "The window's picture changed afterwards."
NO_CHANGE_IN_PICTURE = (
	"When the window's picture was compared before and after, nothing in it had changed, so it may have done nothing.")


def notSeen(text):
	"""Whether a tool's sentence says that its own look afterwards saw no change where one was wanted: such a step did
	not go well (planning.outcome), so that nothing is learned from it. A look that could not look (NOT_READ) is not
	this. Found inside NVDA on 2026-11-24: typing that reached nothing was counted as gone well, and a skill was
	learned from it."""
	said = str(text or "")
	return any(part in said for part in _NOT_SEEN)


def clickText(before, after):
	"""What a click did to the window's picture, for a tool whose usual sentence stays where the click worked: nothing
	where the picture changed; that it may have done nothing where it did not; that nothing is confirmed where the
	pictures could not be compared."""
	said = pictureText(before, after)
	return "" if said == CHANGED else said


def openedText(before, after):
	"""What the window in front showed after something was opened: (whether it changed, the sentence). before and
	after: (the window's handle, its name) as read from NVDA, or None where it could not be read. The same window
	that shows something else now (a folder window that went to another folder) counts as changed. changed is None
	where the window in front could not be read afterwards."""
	if not after:
		return None, NOT_READ.format(what="the window in front", done="that it opened")
	name = " ".join(str(after[1] or "").split())
	if before and tuple(before) == tuple(after):
		return False, f"The window in front is still {name or 'the same'}, so it may still be starting, or it did not open."
	return True, f"The window in front is now: {name}." if name else ""


def holdsTyped(typed, after):
	"""Whether the control in focus holds the typed text, in its value or in the line at the caret."""
	wanted = _words(typed)
	return bool(after) and bool(wanted) and (wanted in _words(after.get("value")) or wanted in _words(after.get("line")))


def nothingArrived(before, after):
	"""Whether the typed text certainly did not arrive: NVDA read the line at the caret before and after typing, it is no
	password field, and nothing it reads changed. Only then may the text be typed another way without being typed twice;
	where NVDA could not read the control, the text may have arrived unseen."""
	if not before or not after or not before.get("readable") or not after.get("readable"):
		return False
	if before.get("protected") or after.get("protected"):
		return False
	return (_words(before.get("value")), _words(before.get("line"))) == (_words(after.get("value")), _words(after.get("line")))


def typedText(typed, before, after):
	"""Whether typed text is in the control in focus afterwards. before and after: {"value", "line", "protected"} as
	read from NVDA: the control's value, the line at the caret, and whether it is a password field, whose text is never
	read. Only whether the text is there is said, never what else the control holds."""
	if after is None:
		return NOT_READ.format(what="the control in focus", done="the typing")
	if after.get("protected") or (before or {}).get("protected"):
		return "This is a password field, so VisionClaw does not read back what was typed."
	wanted = _words(typed)
	value, line = _words(after.get("value")), _words(after.get("line"))
	if wanted and (wanted in value or wanted in line):
		return "Read back: the control in focus now holds the typed text."
	if (value, line) != (_words((before or {}).get("value")), _words((before or {}).get("line"))):
		return ("Read back: the control in focus changed, but the typed text is not in what NVDA reads of it, so check "
			"it before going on.")
	return ("Read back: NVDA reads no change in the control in focus, so the text may have gone somewhere else or "
		"nowhere.")


# The words of the sentences above that say a change was not seen (notSeen): typing, keys, a window that did not open,
# a picture that did not change, and typed text that is not in the control.
_NOT_SEEN = (
	"so the text may have gone somewhere else or nowhere",
	"so nothing NVDA can see changed",
	"so it may still be starting, or it did not open",
	"nothing in it had changed, so it may have done nothing",
	"but the typed text is not in what NVDA reads of it",
	# gototools: a page was pressed and the window still shows another. Found inside NVDA on 2026-12-01: counted as gone
	# well three times.
	"but the window does not show it as chosen",
)
