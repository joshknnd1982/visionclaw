# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - where something applies: the scope ladder (docs/skillschain.md, Part 05). The owner said on
# 2026-11-20: "should categorize skills by type, type of app, app, window, control, class, role, same for
# powershell abilities." This file is the ladder itself. The PowerShell abilities use it from Phase 3 on, the
# skills from Phase 6 on.
#
# A skill or an ability says where it applies with up to seven lines, from the broadest to the narrowest:
#   type:      the kind of job, one of TYPES; a category, not a place
#   app type:  the kind of program, one of APP_TYPES
#   app:       the program, by the name NVDA reports for it
#   window:    a window class, a title with * in it, or one of WINDOW_KINDS
#   control:   the kind of control as a person names it, one of CONTROL_KINDS (from claw/placing.py)
#   class:     the technical class of the control, with * allowed
#   role:      NVDA's role, by the name of its member of controlTypes.Role
# A line holds a list. Any one value of a line may fit; every line that is given must fit; a line that is left
# out, or says any, fits everything. A value that begins with "not " excludes. Case does not matter.
#
# Where the user is comes as a plain dictionary (WHERE_KEYS), made once for a request by the add-on. A fact that
# could not be found out is left out, and a missing fact hides nothing: a skill or an ability is left out only
# where a line it gave contradicts a fact that is known. Scope narrows and ranks; it never starts anything by
# itself. Which program is which kind of program is a table the user can open and add to (apptypes.md).
# No NVDA dependencies.

import fnmatch
import os
import re
import threading

from . import host

TYPES = (
	"query", "read", "change", "open-close", "files", "text", "system", "accessibility", "addons", "tools",
	"explain", "guard", "verify", "repair", "write-code")
# What each kind of job is, in a few words, for the user who browses skills by it.
TYPE_SAID = {
	"query": "finding something out", "read": "reading what is shown", "change": "changing something",
	"open-close": "opening, closing and getting to places", "files": "files and folders", "text": "writing and text",
	"system": "the computer and Windows", "accessibility": "making something usable with NVDA",
	"addons": "NVDA's add-ons", "tools": "tools and models", "explain": "explaining and teaching",
	"guard": "keeping you safe and in charge", "verify": "checking that something is right",
	"repair": "finding and fixing what went wrong", "write-code": "writing add-ons"}
# The kinds of program. Which program is which kind is in the table apptypes.md next to this file, with the user's
# own additions in the data folder, and in what the add-on finds out about where the user is (the router's facts:
# a web page, Windows' own shell, a game that reads the mouse directly).
APP_TYPES = (
	"browser", "text editor", "code editor", "office suite", "email client", "chat or messaging", "media player",
	"video call", "file manager", "terminal", "game", "game launcher", "installer", "pdf reader", "system settings",
	"system utility", "security tool", "accessibility tool", "remote desktop", "music software", "windows shell")
# How each kind of program is said, as several of them.
APP_TYPE_SAID = {
	"browser": "web browsers", "text editor": "text editors", "code editor": "code editors",
	"office suite": "office programs", "email client": "email programs", "chat or messaging": "chat and messaging programs",
	"media player": "media players", "video call": "video call programs", "file manager": "file managers",
	"terminal": "terminals", "game": "games", "game launcher": "game launchers", "installer": "installers",
	"pdf reader": "PDF readers", "system settings": "settings windows of Windows", "system utility": "system utilities",
	"security tool": "security programs", "accessibility tool": "accessibility programs",
	"remote desktop": "remote desktop programs", "music software": "music and audio programs",
	"windows shell": "Windows' own desktop, taskbar and Start menu"}
WINDOW_KINDS = ("dialog", "main window", "popup", "menu", "settings page", "taskbar", "desktop")
_WINDOW_SAID = {
	"dialog": "dialogs", "main window": "main windows", "popup": "pop-up windows", "menu": "menus",
	"settings page": "settings pages", "taskbar": "the taskbar", "desktop": "the desktop"}
# The lines of the ladder, as written in a header, with the fact of where the user is that each is held against
# and how much a line that fits says: the narrower, the more.
LINES = (
	("app type", "appType", 1), ("app", "app", 2), ("window", "window", 3), ("control", "controlKind", 3),
	("role", "controlRole", 3), ("class", "controlClass", 4))
LINE_NAMES = tuple(name for name, _fact, _weight in LINES)
# How a header may also write the lines.
ALIASES = {
	"app types": "app type", "type of app": "app type", "types of app": "app type", "program type": "app type",
	"type of program": "app type", "apps": "app", "program": "app", "programs": "app", "windows": "window",
	"controls": "control", "classes": "class", "roles": "role"}
WHERE_KEYS = (
	"appType", "appTypes", "app", "windowClass", "windowShape", "windowKind", "pageShape", "controlKind",
	"controlClass", "controlRole", "place", "web", "shell", "game")
_ANY = ("any", "anywhere", "everywhere", "all", "*", "")
TABLE = "apptypes.md"
BUILT_IN_TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), TABLE)
# NVDA's own windows say nothing about where the user works: the window in front is then mostly VisionClaw's own.
_NO_PLACE = ("nvda",)


class ScopeError(ValueError):
	"""A scope line holds something the tables do not know. The message is a plain sentence."""


# --- Which program is which kind ---

def readTable(text):
	"""{program: kind} from the text of an apptypes.md: the rows of its table, and lines of the form
	"program: kind". A row whose kind is not one of APP_TYPES is left out."""
	found = {}
	for line in str(text or "").replace("\r\n", "\n").split("\n"):
		line = line.strip()
		if line.startswith("|"):
			cells = [cell.strip().strip("`").lower() for cell in line.strip("|").split("|")]
		elif ":" in line and not line.startswith("#"):
			cells = [cell.strip().strip("`").lower() for cell in line.lstrip("-* ").split(":", 1)]
		else:
			continue
		if len(cells) >= 2 and cells[1] in APP_TYPES and re.match(r"^[a-z0-9][a-z0-9_.+ -]{0,60}$", cells[0]):
			found[_program(cells[0])] = cells[1]
	return found


def _program(name):
	"""A program's name as NVDA reports it: small letters, without .exe."""
	name = " ".join(str(name or "").strip().lower().split())
	return name[:-4] if name.endswith(".exe") else name


def _readFile(path):
	try:
		with open(path, encoding="utf-8") as f:
			return readTable(f.read())
	except (OSError, UnicodeDecodeError):
		return {}


# VisionClaw's own table, read once.
APPS = _readFile(BUILT_IN_TABLE)
if host.LINUX:
	from ..onlinux import appnames
	APPS.update(appnames.KINDS)

USER_TABLE_HEAD = """# Your own programs, by kind

VisionClaw reads this file to know what kind of program is in front. Each row is a program's name as NVDA
reports it (its file's name without ".exe", in small letters) and one of these kinds: {kinds}.
A row here wins over VisionClaw's own table. Delete a row, or this file, at any time.

| Program | Kind | Where the row is from |
|---|---|---|
"""


class AppTable:
	"""VisionClaw's own table of programs and the user's additions to it (the file apptypes.md in the data folder)."""

	def __init__(self, userPath=None, builtIn=None):
		self.userPath = userPath
		self._builtIn = dict(APPS if builtIn is None else builtIn)
		self._lock = threading.RLock()
		self._yours, self._stamp = {}, None

	def yours(self):
		"""The user's own rows; read again when the file changed."""
		if not self.userPath:
			return {}
		with self._lock:
			try:
				stamp = os.path.getmtime(self.userPath)
			except OSError:
				self._yours, self._stamp = {}, None
				return {}
			if stamp != self._stamp:
				self._yours, self._stamp = _readFile(self.userPath), stamp
			return dict(self._yours)

	def get(self, app, default=""):
		app = _program(app)
		return self.yours().get(app) or self._builtIn.get(app, default)

	def all(self):
		merged = dict(self._builtIn)
		merged.update(self.yours())
		return merged

	def add(self, app, kind, why="added by you"):
		"""Keep a program's kind in the user's file. Returns whether it was written. A row that is there is left."""
		app, kind = _program(app), " ".join(str(kind or "").lower().split())
		if not self.userPath or kind not in APP_TYPES or not re.match(r"^[a-z0-9][a-z0-9_.+ -]{0,60}$", app) or app in _NO_PLACE:
			return False
		with self._lock:
			if app in self.yours():
				return False
			try:
				os.makedirs(os.path.dirname(self.userPath), exist_ok=True)
				new = not os.path.exists(self.userPath)
				with open(self.userPath, "a", encoding="utf-8", newline="\n") as f:
					if new:
						f.write(USER_TABLE_HEAD.format(kinds=", ".join(APP_TYPES)))
					f.write(f"| {app} | {kind} | {' '.join(str(why).split())[:80]} |\n")
			except OSError:
				return False
			self._stamp = None
			return True


def _tableGet(table, app):
	if table is None:
		return APPS.get(_program(app), "")
	return table.get(_program(app), "") or ""


# --- The kinds of control and NVDA's roles ---

def _kinds():
	"""(the kinds of control as they are said, {role name: kind}, [(pattern, kind)]), from claw/placing.py, with a
	tab, which placing leaves to a page of a dialog."""
	from . import placing
	said = dict(placing.KIND_SAID)
	roles, patterns = {}, []
	for kind, words, roleNames, *_rest in placing.KINDS:
		for role in roleNames:
			roles.setdefault(role, said[kind])
		patterns.append((re.compile(rf"^(?:{words})$", re.IGNORECASE), said[kind]))
	roles["TAB"] = "tab"
	patterns.append((re.compile(r"^(?:tabs?|tab controls?)$", re.IGNORECASE), "tab"))
	return tuple(said.values()) + ("tab",), roles, patterns


_KINDS = None


def _kindTables():
	global _KINDS
	if _KINDS is None:
		_KINDS = _kinds()
	return _KINDS


def controlKinds():
	"""The kinds of control a line may name, as they are said: check box, combo box, edit field, ..."""
	return _kindTables()[0]


def kindOf(words):
	"""The kind of control a few words name ("drop-downs" is combo box), or ""."""
	words = " ".join(str(words or "").lower().split())
	if words in controlKinds():
		return words
	for pattern, kind in _kindTables()[2]:
		if pattern.match(words):
			return kind
	return ""


def kindOfRole(role):
	"""The kind of control a person would call a control of this NVDA role, or "" where it has no such name."""
	return _kindTables()[1].get(str(role or "").upper(), "")


def roles():
	"""The names NVDA's roles have (every role of the NVDA that claw/naming.py was sorted against)."""
	from . import naming
	return frozenset(naming.NAMED | naming.WHEN_CLICKABLE | naming.LEFT)


# --- A scope ---

def values(text):
	"""The values of one line, in small letters, without those that say "any"."""
	if isinstance(text, (list, tuple)):
		parts = [str(part) for part in text]
	else:
		parts = str(text or "").split(",")
	found = []
	for part in parts:
		value = " ".join(part.strip().strip("\"'").lower().split())
		if value not in _ANY and value not in found:
			found.append(value)
	return found


def _listed(names, last="and"):
	names = list(names)
	if len(names) <= 1:
		return "".join(names)
	return ", ".join(names[:-1]) + f" {last} " + names[-1]


class Scope:
	"""Where one ability or skill applies. type: its kind of job. lines: {line name: [values]} for the lines that
	narrow something."""

	def __init__(self, kind="", lines=None):
		self.type = kind
		self.lines = {name: list(found) for name, found in (lines or {}).items() if found}

	@property
	def everywhere(self):
		return not self.lines

	def __eq__(self, other):
		return isinstance(other, Scope) and (self.type, self.lines) == (other.type, other.lines)

	def __repr__(self):
		return f"Scope({self.type!r}, {self.lines!r})"

	def head(self):
		"""The lines of a header that say this scope, in the ladder's order."""
		found = [f"type: {self.type}"] if self.type else []
		for name in LINE_NAMES:
			values = self.lines.get(name)
			if values and name == "role":
				# NVDA writes its roles in capitals.
				values = [("not " + value[4:].upper()) if value.startswith("not ") else value.upper() for value in values]
			if values:
				found.append(f"{name}: {', '.join(values)}")
		return found

	def text(self):
		"""The scope as sentences for the user, or "" where it applies everywhere."""
		parts = []
		for name in LINE_NAMES:
			found = self.lines.get(name)
			if not found:
				continue
			allowed = [value for value in found if not value.startswith("not ")]
			excluded = [value[4:] for value in found if value.startswith("not ")]
			for wanted, no in ((allowed, False), (excluded, True)):
				if wanted:
					parts.append(_sentence(name, wanted, no))
		return " ".join(parts)


def _sentence(name, found, no):
	if name == "app type":
		said = _listed((APP_TYPE_SAID.get(value, value) for value in found), "or" if no else "and")
		return f"Not used in {said}." if no else f"Used in {said}."
	if name == "app":
		said = _listed((friendly(value) for value in found), "or" if no else "and")
		word = "program" if len(found) == 1 else "programs"
		return f"Not in the {word} {said}." if no else f"In the {word} {said}."
	if name == "window":
		kinds = [_WINDOW_SAID[value] for value in found if value in _WINDOW_SAID]
		others = [value for value in found if value not in _WINDOW_SAID]
		pieces = []
		if kinds:
			pieces.append(("Not in " if no else "In ") + _listed(kinds, "or" if no else "and") + ".")
		if others:
			pieces.append(("Not in" if no else "In") + " windows whose class or title is " + _listed(others, "or") + ".")
		return " ".join(pieces)
	if name == "control":
		said = _listed((plural(value) for value in found), "or" if no else "and")
		return f"Not for {said}." if no else f"For {said}."
	if name == "role":
		said = _listed((value.upper() for value in found), "or")
		return f"Not for controls NVDA calls {said}." if no else f"For controls NVDA calls {said}."
	said = _listed(found, "or")
	return f"Not for controls of the class {said}." if no else f"For controls of the class {said}."


def plural(kind):
	"""A kind of control as several of them: check boxes, combo boxes, edit fields."""
	return kind + ("es" if kind.endswith(("box", "x", "s")) else "s")


def friendly(app):
	"""A program as a person calls it, where VisionClaw knows that name; else its own name."""
	try:
		from . import computer
		name = computer.APP_NAMES.get(app, "")
	except Exception:
		name = ""
	return name.title() if name else app


def parse(head, roles=None, kinds=None):
	"""A Scope from a header's dictionary. roles: the names NVDA's roles have, where they are to be checked; kinds:
	the kinds of control a person names, where they are to be checked (a word that means one is then written as
	that kind). Raises ScopeError for a value the tables do not know; `app` and `class` are open, because programs
	and classes are whatever the computer has."""
	head = {ALIASES.get(key, key): value for key, value in (head or {}).items()}
	kind = " ".join(str(head.get("type") or "").strip().lower().split())
	if kind and kind not in TYPES:
		raise ScopeError(f"The type {kind} is not one of: {', '.join(TYPES)}.")
	lines = {}
	for name in LINE_NAMES:
		found = []
		for value in values(head.get(name)):
			no = value.startswith("not ")
			bare = value[4:].strip() if no else value
			if not bare:
				continue
			if name == "app type" and bare not in APP_TYPES:
				raise ScopeError(f"The type of program {bare} is not one of: {', '.join(APP_TYPES)}.")
			if name == "app":
				bare = _program(bare)
			if name == "role":
				if roles is not None and bare.upper().replace(" ", "") not in roles:
					raise ScopeError(f"NVDA has no role called {bare.upper()}.")
				bare = bare.replace(" ", "") if roles is not None else bare
			if name == "control" and kinds is not None:
				known = kindOf(bare)
				if not known:
					raise ScopeError(f"The kind of control {bare} is not one VisionClaw knows. It knows: {', '.join(kinds)}.")
				bare = known
			value = ("not " if no else "") + bare
			if value not in found:
				found.append(value)
		if found:
			lines[name] = found
	return Scope(kind, lines)


def checked(head):
	"""parse with every table at hand: NVDA's roles and the kinds of control. For skills."""
	return parse(head, roles=roles(), kinds=controlKinds())


# --- Where the user is ---

def types(app, facts=None, table=None):
	"""Every kind of program that is known to hold where the user is: the program's own kind from the table, a
	browser where a web page is in front (a chat program built on a browser is both), Windows' own shell, a game
	where the mouse is read directly. Empty where nothing is known, and for NVDA's own windows."""
	facts = facts or {}
	found = []
	if _program(app) in _NO_PLACE:
		return found
	if facts.get("shell") is True:
		found.append("windows shell")
	if facts.get("web") is True:
		found.append("browser")
	if facts.get("game") is True or facts.get("direct") is True:
		found.append("game")
	own = _tableGet(table, app) if app else ""
	if own and own not in found:
		found.append(own)
	return found


def appType(app, facts=None, table=None):
	"""The kind of program, from what the add-on found out about where the user is and from its name; "" where it
	is not known. Where several hold, the first of types()."""
	found = types(app, facts, table)
	return found[0] if found else ""


def where(app="", facts=None, table=None, **known):
	"""Where the user is, as the dictionary the ladder is held against. Only what is known is in it."""
	found = {name: value for name, value in known.items() if name in WHERE_KEYS and value not in (None, "", ())}
	if app:
		found["app"] = _program(app)
	kinds = types(app, facts, table)
	if kinds:
		found["appType"], found["appTypes"] = kinds[0], tuple(kinds)
	for name in ("web", "shell", "game"):
		if (facts or {}).get(name) is not None:
			found[name] = bool((facts or {}).get(name))
	if found.get("controlRole") and not found.get("controlKind"):
		kind = kindOfRole(found["controlRole"])
		if kind:
			found["controlKind"] = kind
	return found


# What a window is, from facts NVDA and Windows give. The classes are Windows' own: "#32770" is the class for a
# dialog box and "#32768" the class for a menu (Microsoft Learn, "About Window Classes", read on 2026-11-20).
_DIALOG_CLASSES = ("#32770",)
_MENU_CLASSES = ("#32768",)


def windowKind(app="", windowClass="", role="", title=""):
	"""One of WINDOW_KINDS for the window in front, or "" where the facts do not say. role: the name of NVDA's
	role of the window. The taskbar and the desktop are told as claw/planning.py tells them."""
	app, role = _program(app), str(role or "").upper()
	try:
		from . import planning
		place = planning.place(app, title, windowClass)
	except Exception:
		place = ""
	if place.startswith("the taskbar"):
		return "taskbar"
	if place.startswith("the Windows desktop"):
		return "desktop"
	if role == "DIALOG" or windowClass in _DIALOG_CLASSES:
		return "dialog"
	if role in ("POPUPMENU", "MENU") or windowClass in _MENU_CLASSES:
		return "menu"
	if role in ("TOOLTIP", "HELPBALLOON", "ALERT"):
		return "popup"
	if app == "systemsettings":
		return "settings page"
	if role in ("WINDOW", "FRAME", "APPLICATION", "PANE"):
		return "main window"
	return ""


# Words where a request begins something to do that takes the user somewhere else first: what follows is then
# about that place, which is not known yet, so nothing is left out because of where the user is now.
_ELSEWHERE = re.compile(
	r"(?:^|[,.;:]\s*|\b(?:and|then|please|first|could you|can you|would you|will you)\s+)(?:please\s+)?"
	r"(?:open|launch|start|run|visit|switch (?:over |back )?to|alt[- ]tab to|browse to|navigate to"
	r"|go to (?=(?:https?://)?[\w-]+\.[a-z]{2,}))\b", re.IGNORECASE)


def goesElsewhere(request):
	"""Whether the request's own words begin by going somewhere else: opening or starting something, switching to
	a window, going to a web address."""
	return bool(_ELSEWHERE.search(str(request or "")))


def _hit(value, fact):
	fact = str(fact).lower()
	return fnmatch.fnmatchcase(fact, value) if any(mark in value for mark in "*?") else value == fact


def _factsFor(name, fact, here):
	"""Every known fact a line is held against: a window line is held against its class, its title and its kind;
	a line about the kind of program against every kind that holds."""
	if name == "window":
		keys = ("windowClass", "windowShape", "windowKind", "pageShape")
	elif name == "app type" and here.get("appTypes"):
		keys = ("appTypes",)
	else:
		keys = (fact,)
	found = []
	for key in keys:
		value = here.get(key)
		# A fact may be several things at once: a control has a window class and a class of UI Automation.
		for one in (value if isinstance(value, (list, tuple)) else (value,)):
			if one not in (None, "") and one not in found:
				found.append(one)
	return found


def fits(scope, here=None):
	"""(whether it fits, how specific the fit is). It does not fit only where a line it gave contradicts a fact
	that is known; a line whose fact is not known says nothing either way. An item without lines always fits,
	with 0."""
	if scope is None or scope.everywhere or not here:
		return True, 0
	specific = 0
	for name, fact, weight in LINES:
		wanted = scope.lines.get(name)
		if not wanted:
			continue
		known = _factsFor(name, fact, here)
		if not known:
			continue
		excluded = [value[4:] for value in wanted if value.startswith("not ")]
		allowed = [value for value in wanted if not value.startswith("not ")]
		if any(_hit(value, one) for value in excluded for one in known):
			return False, 0
		if allowed:
			if not any(_hit(value, one) for value in allowed for one in known):
				return False, 0
			specific += weight
	return True, specific


def hereText(here):
	"""Where the user is, as the log writes it: only what is known."""
	return ", ".join(f"{key}={here[key]}" for key in WHERE_KEYS if here and here.get(key) not in (None, "", ()))


def grouped(items):
	"""{line name: {value: [item names]}} and the names of what applies everywhere, for the index file.
	items: (name, Scope) pairs."""
	groups, everywhere = {}, []
	for name, scope in items:
		if scope is None or scope.everywhere:
			everywhere.append(name)
			continue
		for line, found in scope.lines.items():
			for value in found:
				groups.setdefault(line, {}).setdefault(value, []).append(name)
	return groups, everywhere


# --- A scope said in the user's own words ---

_TYPE_WORDS = (
	("browser", r"(?:web )?browsers?"), ("text editor", r"text editors?"), ("code editor", r"code editors?"),
	("office suite", r"office (?:programs?|apps?|suites?)"), ("email client", r"e-?mail (?:programs?|apps?|clients?)|mail programs?"),
	("chat or messaging", r"(?:chat|messaging) (?:programs?|apps?)|messengers"), ("media player", r"media players?"),
	("video call", r"video call (?:programs?|apps?)|meeting (?:programs?|apps?)"), ("file manager", r"file managers?"),
	("terminal", r"terminals?|command line windows?|command prompts?"), ("game launcher", r"game launchers?"),
	("game", r"games?"), ("installer", r"installers?|setup programs?|setup wizards?"), ("pdf reader", r"pdf readers?"),
	("system settings", r"windows settings|settings windows?"), ("system utility", r"system utilit(?:y|ies)"),
	("security tool", r"security programs?"), ("accessibility tool", r"accessibility programs?|screen readers?"),
	("remote desktop", r"remote desktops?|remote desktop programs?"),
	("music software", r"music (?:software|programs?)|audio (?:software|programs?)|daws?"),
	("windows shell", r"the (?:windows )?desktop|the taskbar|the start menu"))
_WINDOW_WORDS = (
	("dialog", r"dialogs?|dialog boxes|dialogue boxes"), ("menu", r"menus?"), ("main window", r"main windows?"),
	("popup", r"pop-?ups?|pop-?up windows?"), ("settings page", r"settings pages?"))
_CUE = r"(?:only|just)\s+(?:in|for|on|when in|inside)|for|in|on|inside|within"
_STRICT_CUE = r"(?:only|just)\s+(?:in|for|on|when in|inside)"


def wishOf(text, table=None, strict=False):
	"""The scope a person's own words name: {line: [values]}, empty where they name none. "for web browsers",
	"only in Notepad", "in dialogs", "for combo boxes". strict: a program, a window and a kind of control count only
	after "only" or "just", as when a skill is made in words, where "for" mostly says what the skill is about; a
	kind of program still counts after "for" or "in"."""
	low = " " + " ".join(str(text or "").lower().split()) + " "
	found = {}

	def add(line, value):
		if value not in found.setdefault(line, []):
			found[line].append(value)

	for kind, words in _TYPE_WORDS:
		if re.search(rf"\b(?:{_CUE})\s+(?:all\s+|every\s+|any\s+)?(?:{words})\b", low):
			add("app type", kind)
	cue = _STRICT_CUE if strict else _CUE
	programs = dict(APPS if table is None else table.all())
	names = {}
	for app in programs:
		names[app] = app
	try:
		from . import computer
		for app, said in computer.APP_NAMES.items():
			if said:
				names[said] = app
				# "word" for "microsoft word", "edge" for "microsoft edge".
				last = said.split()[-1]
				if len(last) >= 4 and last not in ("settings", "explorer", "player", "prompt", "manager", "code"):
					names.setdefault(last, app)
	except Exception:
		pass
	for said in sorted(names, key=len, reverse=True):
		if len(said) >= 3 and re.search(rf"\b(?:{cue})\s+(?:the\s+program\s+|the\s+)?{re.escape(said)}\b", low):
			add("app", names[said])
			low = re.sub(rf"\b{re.escape(said)}\b", " ", low)
	for kind, words in _WINDOW_WORDS:
		if re.search(rf"\b(?:{cue})\s+(?:all\s+|every\s+|any\s+|an?\s+|the\s+)?(?:{words})\b", low):
			add("window", kind)
	for pattern, kind in _kindTables()[2]:
		source = pattern.pattern[4:-2]
		said = re.search(rf"\b(?:{cue})\s+(?:all\s+|every\s+|any\s+|an?\s+|the\s+)?((?:{source}))\b", low)
		# "in a list" and "on the table" are everyday words: one word names a kind of control only as several
		# of them ("for lists", "for buttons"), or after "only" or "just".
		if said and (" " in said.group(1) or said.group(1).endswith("s") or re.match(rf"\s*(?:{_STRICT_CUE})\b", said.group(0))):
			add("control", kind)
	return found


def wordsOf(text):
	"""The words of a text, in small letters; a helper the abilities and the tests share."""
	return re.findall(r"[a-z0-9][a-z0-9_.+#-]*", str(text or "").lower())
