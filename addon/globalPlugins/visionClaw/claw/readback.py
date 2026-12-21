# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what a tool that changed something found when it looked again, said in words by plain code. The owner
# said on 2026-11-23: "visionclaw must use a tool, verify, use another tool, verify, do one small thing, verify". A
# tool's own code reads the state again from NVDA, the window, the file system or Windows; this module only compares
# what was read before and after and words it, so that it can be tested without NVDA. What a read finds is said as it
# is, never better than it is: "not confirmed" where nothing could be read. No NVDA dependencies.

from . import landing, scrolling
from .verify import ADD, EMPTY, REPLACE  # noqa: F401  (the ways a field's text is treated, named here for its read-back)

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
		return KEYS_SAME
	place = landing.placeText(after)
	said = "Afterwards, y" + place[1:] if place.startswith("You") else "Afterwards: " + place
	dialog = landing.dialogText(before or {}, after) if before else ""
	return f"{said} {dialog}".strip()


# Said by keysText where nothing NVDA reports changed.
KEYS_SAME = "Afterwards NVDA reports the same window, control and value as before, so nothing NVDA can see changed."


def _wordCount(text):
	count = len(str(text or "").split())
	return "1 word" if count == 1 else f"{count} words"


def clipText(selected, before, after, cut=False):
	"""What Control+C or Control+X did to the clipboard, from the text that was selected and the clipboard's text before
	and after: (a sentence, True where the clipboard holds the selected text, False where it certainly does not, None where
	it is not known). The owner said "Yes, check it" on 2026-12-12, after "copy this" in Notepad was answered "nothing NVDA
	can see changed": NVDA does not watch the clipboard. The clipboard's text is never said, only whether it is the
	selected text and how many words it holds: it may be long, or private. selected: None where the selection could not be
	read (browse mode, a control without text); before, after: None where the clipboard could not be read. Spaces and
	line breaks are not compared: a program and NVDA may write them differently."""
	what = "the text that was cut" if cut else "the selected text"
	if after is None:
		return f"VisionClaw could not read the clipboard afterwards, so it is not confirmed that {what} is on it.", None
	if selected is not None and str(selected).strip():
		if _words(after) == _words(selected):
			return f"The clipboard now holds {what}, {_wordCount(after)}.", True
		if before is not None and after == before:
			said = f"The clipboard still holds what it held before, so {what} is not on it."
			if cut:
				said += " If the text is gone from where it was, Control+Z brings it back."
			return said, False
		return (f"The clipboard now holds {_wordCount(after)}, but not exactly {what}, so what was "
			f"{'cut' if cut else 'copied'} is not confirmed."), None
	if before is not None and after == before:
		return "The clipboard holds what it held before, so nothing new may be on it.", None
	return (f"The clipboard now holds {_wordCount(after)}; the selected text could not be read to compare it with."), None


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
	"""Whether the control in focus holds the typed text, in its value or in the line at the caret. Text of several lines:
	where NVDA reads only the line at the caret, that line holds the last line typed."""
	wanted = _words(typed)
	if not after or not wanted:
		return False
	if wanted in _words(after.get("value")) or wanted in _words(after.get("line")):
		return True
	lines = [line for line in str(typed).splitlines() if line.strip()]
	return len(lines) > 1 and _words(lines[-1]) in _words(after.get("line"))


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
		return _PASSWORD
	wanted = _words(typed)
	value, line = _words(after.get("value")), _words(after.get("line"))
	if wanted and (wanted in value or wanted in line):
		return _HOLDS
	if (value, line) != (_words((before or {}).get("value")), _words((before or {}).get("line"))):
		return _CHANGED_WITHOUT
	return _NO_CHANGE


_PASSWORD = "This is a password field, so VisionClaw does not read back what was typed."
_HOLDS = "Read back: the control in focus now holds the typed text."
_CHANGED_WITHOUT = ("Read back: the control in focus changed, but the typed text is not in what NVDA reads of it, so check "
	"it before going on.")
_NO_CHANGE = ("Read back: NVDA reads no change in the control in focus, so the text may have gone somewhere else or "
	"nowhere.")


# Said where the words asked for Enter after the typing and the read-back did not find the text in the field: Enter is
# pressed only after the text was found there (found inside NVDA on 2026-12-05: Enter was pressed after the text went into
# a list to choose from).
NO_ENTER = ("Enter was not pressed, because VisionClaw could not find the typed text in the field. Check the field, then "
	"press Enter yourself if it is right.")


# --- A field's read-back is exact ---
# Found inside NVDA on 2026-12-05: hello was still in wikipedia.org's search box, cats was typed after it, holdsTyped
# found "cats" inside "hellocats", Enter was pressed, and Wikipedia searched for hellocats. For a field (fill_field, and
# type_text where the words name a field of a page) the read-back is exact: replaced, or empty before, the field must
# hold the typed text and nothing else; added to, what it held before followed by the typed text. Typing into a document
# keeps holdsTyped, since typing there adds to what is there. The ways are verify's EMPTY, REPLACE and ADD.

def _held(facts):
	"""What a field holds, as NVDA read it (nvdatools._typedFacts with the whole field): its own text where NVDA read
	that, without the line end NVDA may add; else its value. Never the line at the caret: for a control without text of
	its own, NVDA's stand-in text is its name, value and description (NVDAObjects.NVDAObjectTextInfo and basicText,
	release-2026.3.1). None where nothing was read, or it is a password field, whose text is never read."""
	if not facts or facts.get("protected"):
		return None
	text = facts.get("text")
	if isinstance(text, str):
		return text.rstrip("\r\n")
	return str(facts.get("value") or "")


def fieldText(facts):
	"""What a field holds, spaces and case aside; "" for an empty one; None where that is not known."""
	held = _held(facts)
	return None if held is None else _words(held)


def fieldHolds(typed, before, after, way):
	"""Whether a field holds exactly what it must after typing, spaces and case aside. way ADD: what it held before,
	followed by the typed text. Otherwise (REPLACE, or EMPTY before): the typed text and nothing else. False where the
	field could not be read, so that nothing is built on it."""
	now, wanted = _held(after), _words(typed)
	if now is None or not wanted:
		return False
	if way == ADD:
		held = _held(before)
		return held is not None and _words(now) == _words(held + str(typed))
	return _words(now) == wanted


def filledText(typed, before, after, way):
	"""What the read-back of a field found, in words (fieldHolds). Only whether the field holds what it must is said,
	never what else it holds."""
	if after is None:
		return NOT_READ.format(what="the control in focus", done="the typing")
	if after.get("protected") or (before or {}).get("protected"):
		return _PASSWORD
	if fieldHolds(typed, before, after, way):
		if way == REPLACE:
			return "Read back: the field now holds the typed text and nothing else."
		if way == ADD:
			return "Read back: the field now holds what it held before, followed by the typed text."
		return _HOLDS
	now, wanted = fieldText(after), _words(typed)
	if wanted and wanted in (now or ""):
		return _NOT_EXACT
	return _CHANGED_WITHOUT if now != fieldText(before) else _NO_CHANGE


_NOT_EXACT = ("Read back: the typed text is in the field, but the field does not hold exactly what it should, so check it "
	"before going on.")
# Said where the words asked for Enter and the typed text is in the field among more: Enter is pressed only where the
# field holds exactly what it must.
NO_ENTER_MORE = ("Enter was not pressed, because the field does not hold exactly what it should. Check the field, then "
	"press Enter yourself if it is right.")


# --- After Enter in a field of a web page: which page is there now ---
# Found inside NVDA on 2026-12-05: "Then pressed Enter." was all the answer said of a search, and the user had to find out
# which page came up. The page is looked at again: (its address, its title) before Enter and after it.

def pageChanged(before, after):
	"""Whether another page, or the same page under another title, is there after Enter. False where the page could not
	be read afterwards: then nothing is known."""
	return bool(after) and (not before or tuple(before) != tuple(after))


def enterText(before, after):
	"""What Enter did to the page, in words: the page that is there now, or that it is still the same one, which may
	still be loading or may have changed in place; that is not known, and is not said to have failed."""
	if not after:
		return NOT_READ.format(what="the page", done="what Enter did")
	title = " ".join(str(after[1] or "").split())
	if not pageChanged(before, after):
		return (f"Afterwards the page is still {title or 'the same'}: it may still be loading, or Enter changed something on "
			"the same page.")
	return f"The page is now: {title}." if title else "The page changed."


# --- A click on a web page that changed nothing VisionClaw can see (docs/PLAN-small-steps.md, S5) ---
# The owner's plan of 2026-12-04: an item of a web page is clicked the way NVDA does it (webtools.activate, as Enter in
# browse mode). Where the page's picture did not change, the other way, the real mouse in the item's middle, is offered
# in a question at that moment, never tried by itself: a picture that did not change is no proof that nothing happened,
# and a second click could do the action twice. The way that changed something is kept for the site as data
# (direct.AppWays, under the site's name), read back, and comes first there next time.
WEB_NVDA, WEB_MOUSE = "nvda", "mouse"
WEB_CLICK = "web click"
# The middle of an item, as a place on it (pointer.spotOf's shares).
MIDDLE = (0.5, 0.5)


def webWays(kept):
	"""The two ways an item of a web page is clicked, the one kept for the site first: (first, other)."""
	return (WEB_MOUSE, WEB_NVDA) if kept == WEB_MOUSE else (WEB_NVDA, WEB_MOUSE)


def webWayText(way):
	return "with the mouse, in its middle" if way == WEB_MOUSE else "the way NVDA does, as Enter does in browse mode"


def otherClickText(item, way, seen, site="", kept=""):
	"""What came of clicking a web page's item the other way, after the user said yes. seen: True where the page's
	picture changed, False where it did not, None where it could not be compared. kept: "kept" where the way was kept
	for the site and read back, "not kept" where the file does not hold it, "private" where nothing is kept here."""
	how = webWayText(way)
	if seen is None:
		return (f"Then {item} was clicked {how}; VisionClaw could not compare the page's picture afterwards, so what it did "
			"is not confirmed.")
	if not seen:
		return (f"Then {item} was clicked {how} too, and nothing VisionClaw can see changed either, so neither way may have "
			"done anything.")
	said = f"Then {item} was clicked {how}, and the page's picture changed."
	if not site:
		return said
	if kept == "kept":
		return said + (f" On {site}, VisionClaw clicks with the mouse first from now on." if way == WEB_MOUSE
			else f" On {site}, VisionClaw clicks the way NVDA does first again.")
	if kept == "private":
		return said + " Nothing about it is kept, since this is a private place."
	if kept == "not kept":
		return said + " VisionClaw could not keep that for this site."
	return said


def firstClickText(item, way):
	"""The first click, where the other way then changed the page: said without the words that it may have done nothing,
	so that a request whose second way worked is not counted as gone badly (notSeen)."""
	return f"Clicked {item} {webWayText(way)}, and at first nothing VisionClaw can see changed on the page."


# Said where the user did not want the other way, and where the mouse could not be put on the item.
NOT_AGAIN = "It was not clicked again."
NO_PLACE = "Where {item} is on the screen is not known, so it could not be clicked with the mouse."


# The words of the sentences above that say a change was not seen (notSeen): typing, keys, a window that did not open,
# a picture that did not change, and typed text that is not in the control.
_NOT_SEEN = (
	"so the text may have gone somewhere else or nowhere",
	"so nothing NVDA can see changed",
	"so it may still be starting, or it did not open",
	"nothing in it had changed, so it may have done nothing",
	"but the typed text is not in what NVDA reads of it",
	# A field that holds more than what was to be typed into it (filledText).
	"but the field does not hold exactly what it should",
	# A web page's item clicked both ways, and the page's picture changed after neither (otherClickText).
	"so neither way may have done anything",
	# gototools: a page was pressed and the window still shows another. Found inside NVDA on 2026-12-01: counted as gone
	# well three times.
	"but the window does not show it as chosen",
)
