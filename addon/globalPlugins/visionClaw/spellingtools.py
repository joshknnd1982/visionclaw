# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - words typed in a hurry or heard wrongly, on NVDA's side (claw/spelling.py does the reading). The owner
# said on 2026-11-25: "If user misspells words or mistypes a prompt, visionclaw should compensate for that ... sometimes
# the whisper model may misunderstand, visionclaw must compensate", and: "let visionclaw models, skills, memory,
# scratchpad, assist with understanding typos." What this file hands the grammar (claw/understand.Grammar):
#   - Windows' own spell checker on this computer (winspell.py), which says which words are real words, so that no real
#     word is ever "corrected"; nothing goes online;
#   - the texts whose words VisionClaw knows besides its own: NVDA's own help kept as Markdown in the data folder
#     (claw/helpfiles.py), which only says which words are real, and the user's own skills, whose words a mistake may
#     also be read as; both are long prose (spelling.Lexicon(prose=True)), so an everyday pair of words in them is no
#     term that a real word could be read as;
# and the orchestrator, for each request, the names of where the user is: the program, the window's title, the focused
# control and the names of the window's controls, read quickly on NVDA's main thread, as for the speech model.
# The memories, the program's learning scratchpad and the spellings VisionClaw learned are added by the orchestrator and
# the curator, and only where anything may be recalled.

import os

from . import winspell
from .claw import debuglog

# The names of where the user is: at most this many controls, read in at most this many seconds (as voiceui.py does).
NAMES_LIMIT = 80
NAMES_SECONDS = 0.15
# The texts of a folder read for their words, at most this much of each.
MAX_CHARS = 2_000_000


def _stamp(folder, name=None):
	"""What changes when a file of the folder changes: the names, sizes and times of its files."""
	found = []
	for root, _dirs, files in os.walk(folder):
		for file in files:
			if (name and file == name) or (not name and file.endswith(".md")):
				path = os.path.join(root, file)
				try:
					info = os.stat(path)
				except OSError:
					continue
				found.append((path, info.st_size, int(info.st_mtime)))
	return tuple(sorted(found))


def _texts(folder, name=None):
	"""The text of every Markdown file of a folder, or of every file with that name, together."""
	parts, size = [], 0
	for path, _size, _time in _stamp(folder, name):
		try:
			with open(path, encoding="utf-8", errors="replace") as f:
				text = f.read(MAX_CHARS)
		except OSError:
			continue
		parts.append(text)
		size += len(text)
		if size >= MAX_CHARS:
			break
	return "\n".join(parts)


def setUp(plugin, dataDir):
	"""Hand the grammar Windows' spell checker and the texts whose words VisionClaw knows. Never a fault."""
	grammar = plugin.understanding
	try:
		plugin.speller = winspell.Speller()
		grammar.oracle = plugin.speller.realWords
	except Exception as e:
		debuglog.error("spelling", "Windows' spell checker could not be made ready; only VisionClaw's own words count", e)
	helpDir, skillsDir = os.path.join(dataDir, "help"), os.path.join(dataDir, "skills")
	# NVDA's help says which words are real words, and is no list of what people ask: as words a mistake may be read
	# as, its long prose read "What's in the ship menu?" as "sub menu", "make nvda tlak faster" as "dialog" and "about
	# the sea" as "about these" (found inside NVDA and measured on 2026-12-01).
	grammar.sources = [
		("NVDA's own help on this computer", lambda: _stamp(helpDir), lambda: _texts(helpDir), False),
		("your own skills", lambda: _stamp(skillsDir, "SKILL.md"), lambda: _texts(skillsDir, "SKILL.md"), True),
	]


def namesNow():
	"""The names of where the user is: the program, the window's title, the focused control and the names of the
	window's controls. Main thread. Never raises."""
	import api
	from . import fixruntime
	names = []
	try:
		window, focus = api.getForegroundObject(), api.getFocusObject()
		module = getattr(window, "appModule", None)
		names += [getattr(module, "productName", "") or "", getattr(module, "appName", "") or ""]
		names += [window.name or "", focus.name or ""]
		for node in fixruntime.windowNodes(window, limit=NAMES_LIMIT, seconds=NAMES_SECONDS):
			if node.get("name") and "INVISIBLE" not in (node.get("states") or ()):
				names.append(node["name"])
	except Exception as e:
		debuglog.error("spelling", "The names of the window in front could not be read", e)
	return [name for name in names if name and len(name) <= 120]


def wordsHere(plugin):
	"""namesNow, read on NVDA's main thread from the orchestrator's thread; [] where it takes too long."""
	from . import nvdatools
	try:
		return nvdatools.onMain(namesNow, timeout=3) or []
	except Exception as e:
		debuglog.error("spelling", "The names of where the user is could not be read in time", e)
		return []


# --- The window in front, for a request to go somewhere (claw/infront.py) ---

# The things of the window read for one request: at most this many, in at most this many seconds.
THINGS_LIMIT = 300
THINGS_SECONDS = 0.3
# How webtools' kinds of a web page's items are said as NVDA's roles.
_WEB_ROLES = {"link": "LINK", "button": "BUTTON", "edit field": "EDITABLETEXT", "combo box": "COMBOBOX",
	"checkbox": "CHECKBOX", "radio button": "RADIOBUTTON", "heading": "HEADING"}


def thingsNow():
	"""The things of the window in front, with their names, NVDA's roles and states and what holds them, and what is
	known of the window: the program, its title, its class, whether it is a dialog, and on a web page whether NVDA is in
	browse mode, with the page's links, buttons, fields and headings. Main thread. Never raises."""
	import api
	from . import fixruntime, webtools
	things, place = [], {}
	try:
		window, focus = api.getForegroundObject(), api.getFocusObject()
		module = getattr(window, "appModule", None)
		place["app"] = (getattr(module, "appName", "") or "").lower()
		place["title"] = window.name or ""
		place["windowClass"] = getattr(window, "windowClassName", "") or ""
		role = getattr(getattr(window, "role", None), "name", "")
		if role == "DIALOG":
			place["windowKind"] = "dialog"
		place["focusRole"] = getattr(getattr(focus, "role", None), "name", "")
		place["focusStates"] = [getattr(state, "name", str(state)) for state in (getattr(focus, "states", None) or ())]
		for node in fixruntime.windowNodes(window, limit=THINGS_LIMIT, seconds=THINGS_SECONDS):
			if node.get("name"):
				up = node.get("up") or {}
				things.append({"name": node["name"], "role": node.get("role", ""), "holder": up.get("role", ""),
					"states": node.get("states") or ()})
		document = webtools.page()
		if document is not None:
			place["web"] = True
			place["browse"] = not getattr(document, "passThrough", False)
			found = webtools.pageItems()
			for item in (getattr(found, "items", None) or ())[:THINGS_LIMIT]:
				things.append({"name": item.get("plain", ""), "role": _WEB_ROLES.get(item.get("kind"), ""), "holder": "DOCUMENT"})
			for _level, label, _node in (webtools.headings() or ())[:THINGS_LIMIT]:
				things.append({"name": label, "role": "HEADING", "holder": "DOCUMENT"})
	except Exception as e:
		debuglog.error("infront", "The things of the window in front could not be read", e)
	return things, place


def thingsHere(plugin):
	"""thingsNow, read on NVDA's main thread from the orchestrator's thread; nothing where it takes too long."""
	from . import nvdatools
	try:
		return nvdatools.onMain(thingsNow, timeout=4) or ([], {})
	except Exception as e:
		debuglog.error("infront", "The window in front could not be read in time", e)
		return [], {}
