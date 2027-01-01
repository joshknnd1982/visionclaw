# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what a key with the Super key, which is the Windows key, does on the Sona desktop. Plain code reads it
# from the desktop's own list and says it; no model puts it into words. On 2027-01-01 a small model was given the note that
# Sona has nothing on Windows+L, and told the user that it locks the screen: whoever believes that walks away from an
# unlocked computer. The same day Sona gave Super+E a job, which a note written the day before said it had not.
#
# The list, as sona-session hands it to the program that has the keys (keys_argv in sona-tools/sona-session, and
# sona-tools/sona_keys.py, in github.com/sona-linux/Sona, read on 2027-01-01):
#   /etc/sona/keys, or what SONA_KEYS names      Sona's own keys
#   ~/.config/sona/keys                          the user's own, and which of Sona's they moved or switched off
#   $XDG_RUNTIME_DIR/sona-keys                   what the two came to when the user logged in, where there are own ones
# One key stands on a line, and under it, moved in, what it runs. Another desktop (MATE, LinDeck Classic, KDE) has other keys
# and does not read these files: nothing is said about it here. No NVDA dependencies, and nothing that only Linux has.

import os
import re

SYSTEM = "/etc/sona/keys"
DESKTOP = "sona"
_ORDER = ("super", "ctrl", "alt", "shift", "hyper", "meta", "mode_switch")
_SAME = {"windows": "super", "win": "super", "mod4": "super", "control": "ctrl", "primary": "ctrl", "mod1": "alt"}
# Linda's own key: a key with it is hers and not the desktop's.
_READERS = ("nvda", "linda", "insert", "capslock")
_SAID = {"super": "Super", "ctrl": "Control", "alt": "Alt", "shift": "Shift", "hyper": "Hyper", "meta": "Meta", "mode_switch": "Mode switch"}
# {how a key is written in the list, by X, or by a user, in small letters and without spaces: its one name here}
_NAMES = {
	"return": "enter", "kp_enter": "enter", "esc": "escape", "del": "delete", "prior": "pageup", "page_up": "pageup", "pgup": "pageup",
	"next": "pagedown", "page_down": "pagedown", "pgdn": "pagedown", "print": "printscreen", "prtsc": "printscreen", "prtscn": "printscreen", "prtscr": "printscreen",
	"leftarrow": "left", "rightarrow": "right", "uparrow": "up", "downarrow": "down", "arrowleft": "left", "arrowright": "right",
	"arrowup": "up", "arrowdown": "down", "plus": "equal", "equals": "equal", "kp_add": "equal", "kp_subtract": "minus", "dash": "minus",
	"dot": "period", "fullstop": "period", ".": "period", ",": "comma", ";": "semicolon", "/": "slash", "=": "equal", "-": "minus", "break": "pause", "bracketleft": "leftbracket", "bracketright": "rightbracket"}
_KEY_SAID = {"pageup": "Page Up", "pagedown": "Page Down", "printscreen": "Print Screen", "left": "Left Arrow", "right": "Right Arrow", "up": "Up Arrow",
	"down": "Down Arrow", "equal": "Equals", "leftbracket": "Left Bracket", "rightbracket": "Right Bracket"}
# What Sona's programs do, said after the key: "Control+Alt+L locks the screen."
DOES = {
	"sona-settings lock": "locks the screen",
	"sona-files": "opens Sona Files, the file manager, on your home folder",
	"sona-desktop open home": "opens your home folder",
	"sona-desktop open web": "opens the web browser",
	"sona-desktop open email": "opens the email program",
	"sona-desktop run": "opens the window that runs a command",
	"sona-menu": "opens the Sona Main Menu",
	"sona-switch desktop": "hides all windows and shows the Desktop, and brings them back when you press it again",
	"sona-switch minimize": "minimizes the window you are in",
	"sona-switch next": "goes to the next open window",
	"sona-switch previous": "goes to the previous open window",
	"sona-switch left": "puts the window you are in on the left half of the screen",
	"sona-switch right": "puts the window you are in on the right half of the screen",
	"sona-switch maximize": "maximizes the window you are in",
	"sona-switch restore": "gives the window you are in back the size it had",
	"sona-switch pointer": "shows where the mouse pointer is, with a bright square that closes in on it",
	"sona-notify show": "opens the list of notifications",
	"sona-notify last": "says the newest notification again",
	"sona-notify quiet toggle": "turns do not disturb on or off",
	"sona-tray": "opens the System Tray, with the volume, the network and the battery",
	"sona-task-manager": "opens the Task Manager",
	"sona-settings screenshot": "saves a picture of the whole screen in your Pictures folder",
	"sona-reader linda": "starts Linda, or starts it again",
	"sona-reader orca": "starts Orca, and Linda stops",
	"sona-reader cthulhu": "starts Cthulhu, and Linda stops",
	"sona-dictate": "starts dictation, and stops it when you press it again",
	"sona-clock now": "says the time and the date",
	"sona-sound next": "goes to the next sound output",
	"sona support-key": "opens Get Support",
	"sona-session quit shutdown": "asks whether to shut down, restart, log out or sleep",
	"mate-terminal": "opens a terminal",
	"sona-magnifier --toggle": "turns the magnifier on or off",
	"sona-magnifier --zoom-in": "makes the magnifier show things larger",
	"sona-magnifier --zoom-out": "makes the magnifier show things smaller",
	"sona-magnifier --view": "switches the magnifier between the full screen and a lens",
	"sona-magnifier --invert": "turns the magnifier's inverted colors on or off",
	"sona-magnifier --next-colors": "goes to the magnifier's next color scheme",
	"sona-magnifier --speak": "reads the highlighted text aloud, or stops reading it",
	"sona-magnifier --lens-bigger": "makes the magnifier's lens bigger",
	"sona-magnifier --lens-smaller": "makes the magnifier's lens smaller",
	"sona-magnifier --next-pointer": "goes to the next style of the mouse pointer",
	"sona-magnifier --pointer-bigger": "makes the mouse pointer bigger",
	"sona-magnifier --pointer-smaller": "makes the mouse pointer smaller",
	"sona-magnifier --settings": "opens the magnifier's settings",
}
# The keys of the window manager, which are not in the list (wmSettings in sona-desktop.nix).
_WINDOW_MANAGER = {
	"super+pagedown": "goes to the next workspace", "super+pageup": "goes to the previous workspace",
	"super+shift+pagedown": "moves the window you are in to the next workspace", "super+shift+pageup": "moves the window you are in to the previous workspace"}
_SETTINGS = "The settings are in Sona Manager."
_WORKSPACES = "Super+Page Down goes to the next workspace, and Super+Page Up to the previous one."
# What does on the Sona desktop what a key does on Windows, for where the desktop has nothing on that key: what the key that
# does it runs, the first that has one, or a sentence. Of a key that is not here it is only said that nothing is on it.
INSTEAD = {
	"super+l": ("sona-settings lock",), "super+e": ("sona-files", "sona-desktop open home"), "super+r": ("sona-desktop run",), "super+x": ("sona-menu",),
	"super+s": ("sona-menu",), "super+q": ("sona-menu",), "super+i": _SETTINGS, "super+u": _SETTINGS, "super+a": ("sona-tray",), "super+b": ("sona-tray",),
	"super+p": "The screens are set in Sona Manager, Display.", "super+v": "Sona keeps no history of the clipboard.", "super+m": ("sona-switch desktop",),
	"super+d": ("sona-switch desktop",), "super+comma": ("sona-switch desktop",), "super+h": ("sona-switch minimize",), "super+n": ("sona-notify show",),
	"super+t": ("sona-switch next",), "super+tab": ("sona-switch next",), "super+space": ("sona-menu",), "super+shift+s": ("sona-settings screenshot",),
	"super+printscreen": ("sona-settings screenshot",), "super+ctrl+enter": ("sona-reader linda",), "super+equal": ("sona-magnifier --toggle",),
	"super+ctrl+d": _WORKSPACES, "super+ctrl+left": _WORKSPACES, "super+ctrl+right": _WORKSPACES,
}


# --- Keys ---

def normal(key):
	"""A key in one spelling: "Shift + Windows + S" and "super + shift + s" are both "super+shift+s". "" for what is no key."""
	parts = [part.strip() for part in re.split(r"\s*\+\s*", str(key or "").strip()) if part.strip()]
	if not parts:
		return ""
	held = set()
	for part in parts[:-1]:
		name = part.lower().replace(" ", "")
		name = _SAME.get(name, name)
		if name not in _ORDER and name not in _READERS:
			return ""
		held.add(name)
	last = parts[-1].lower().replace(" ", "")
	return "+".join([name for name in (*_READERS, *_ORDER) if name in held] + [_NAMES.get(last, last)])


def sayKey(key, superKey="Super"):
	"""A key in words: "ctrl+alt+l" is "Control+Alt+L". superKey: what the user calls the Super key."""
	*held, last = key.split("+")
	return "+".join([superKey if name == "super" else _SAID.get(name, name.capitalize()) for name in held] + [_KEY_SAID.get(last, last.upper() if len(last) == 1 else last.capitalize())])


_WINDOWS = r"(?:windows|win|super)"
_HELD = rf"(?:{_WINDOWS}|control|ctrl|alt|shift|nvda|linda|insert|caps ?lock)"
_LONG = (r"page ?up|page ?down|pg ?up|pg ?dn|print ?screen|prt ?sc[nr]?|(?:left|right|up|down)(?: arrow)?|arrow (?:left|right|up|down)|enter|return|escape|esc|"
	r"space|tab|delete|del|backspace|home|end|insert|pause|break|menu|comma|period|dot|full stop|semicolon|slash|plus|equals?|minus|dash|f\d{1,2}")
_JOINED = r"(?:\s+(?:logo\s+)?key)?(?:\s*\+\s*|\s+plus\s+)"
_KEYS = (
	# Windows+L, Windows + Shift + S, Windows key + L, Windows plus L.
	re.compile(rf"(?<![\w+])((?:{_HELD}{_JOINED})+)({_LONG}|[a-z0-9]|[.,;/=-](?=\s|[?!]|$))(?![\w+])", re.IGNORECASE),
	# Win-L. Not "Windows-7", which is a Windows.
	re.compile(rf"(?<![\w+-])((?:{_HELD}-)+)({_LONG}|[a-z])(?![\w+-])", re.IGNORECASE),
	# The Windows key and L. Not "the Windows key and a letter": an A or an I counts only at the end.
	re.compile(rf"(?<![\w+])({_WINDOWS}\s+(?:logo\s+)?key\s+(?:(?:and|with)\s+)?(?:then\s+)?(?:the\s+)?)({_LONG}|[b-hj-z]|[ai](?=\W*$))(?![\w+])", re.IGNORECASE),
	# Windows L, as speech recognition writes it: a capital letter, and not the I of "the windows I opened".
	re.compile(r"(?<![\w+])((?i:windows|win|super)\s)([B-HJ-Z])(?![\w+'’])"),
	# what does windows l do, in small letters: only where what it does is said right after it, or nothing more.
	re.compile(rf"(?<![\w+])({_WINDOWS}\s)([b-hj-z])(?=\s+(?:do|does|open|opens|lock|locks|show|shows|work|works)\b|[\s?!.]*$)", re.IGNORECASE),
)


def asked(question):
	"""The keys a question names, [(the key in one spelling, the key as it is said to this user)], each once, as they are named."""
	found = {}
	for pattern in _KEYS:
		for hit in pattern.finditer(question or ""):
			held = re.findall(_HELD, hit.group(1), re.IGNORECASE)
			key = normal("+".join(held + [hit.group(2)]))
			if key and not any(at <= hit.start() < end for at, end, _said in found.values()):
				said = sayKey(key, "Super" if re.search(r"\bsuper\b", hit.group(1), re.IGNORECASE) else "Windows")
				found.setdefault(key, (hit.start(), hit.end(), re.sub(r"Equals$", "Plus", said) if hit.group(2).lower() == "plus" else said))
	return [(key, said) for key, (_at, _end, said) in sorted(found.items(), key=lambda item: item[1][0])]


def asOne(text):
	"""A text with "the Windows key and L" and "Windows key plus L" written as "Windows+L"."""
	for pattern in (_KEYS[0], _KEYS[2]):
		text = pattern.sub(lambda hit: "+".join(re.findall(_HELD, hit.group(1), re.IGNORECASE) + [hit.group(2)]), text or "")
	return text


# A question about such a key itself: "what does Windows+L do", "does Windows+L lock the screen", "how do I make Windows+L open
# my files". The key stands right after these words.
_ASKS = re.compile(
	r"^\W*(?:please\s+)?(?:(?:can|could) you\s+)?(?:tell me\s+)?(?:"
	r"(?:what|what's|whats)(?:\s+(?:does|do|will|would|is|are|did))?(?:\s+(?:happens|happen|will happen|would happen|is going to happen)\s+(?:when|if)\s+(?:i|you|we)\s+(?:press|hit|push|type))?"
	r"|(?:does|do|will|would|is|are|did)|how (?:do|can|could|would|should) (?:i|we|you)\s+(?:make|set|change|get|use|assign|give)|how to\s+(?:make|set|change|get|use|assign|give)|why (?:does|do|did|doesn't|don't|didn't|is|isn't))"
	r"\s+(?:pressing\s+)?(?:the\s+)?(?:(?:keys?|shortcut|hot ?key|keystroke|combination)\s+)?$", re.IGNORECASE)


def isQuestion(text):
	"""Whether a request asks about a key with the Super key. Nothing is pressed then and nothing else done: "does Windows+L lock
	the computer" locks nothing."""
	for pattern in _KEYS:
		for hit in pattern.finditer(text or ""):
			held = {_SAME.get(name.lower().replace(" ", ""), name.lower().replace(" ", "")) for name in re.findall(_HELD, hit.group(1), re.IGNORECASE)}
			if "super" in held and not held & set(_READERS) and _ASKS.match(text[:hit.start()] + " "):
				return True
	return False


# --- The desktop's list ---

def _read(path):
	try:
		with open(path, encoding="utf-8", errors="replace") as f:
			return f.read()
	except OSError:
		return ""


def parse(text):
	"""A file of keys: ({key: (what it runs, its name)}, the keys of Sona's that are moved or switched off in it). None in the
	place of the keys where one is written in a way that stands for several ("super + {1-9}"), which is not read here."""
	keys, gone, name, key = {}, set(), "", ""
	for line in (text or "").splitlines():
		if not line.strip():
			name = name if key else ""
		elif line[:1] in " \t":
			if key:
				keys[key] = (line.strip(), name)
			name = key = ""
		elif line.startswith("#"):
			other = re.match(r"#\s*sona:\s*(?:instead of|off)\s+(.+)", line)
			if other:
				gone.add(normal(other.group(1)))
			elif not line.startswith("# sona:"):
				name = line.lstrip("#").strip()
		else:
			# "~" and "@" say when a key counts, and ";" or ":" begins the second key of two pressed in a row (sxhkd's manual).
			key = normal(re.sub(r"[~@]", "", re.split(r"[;:]", line)[0]))
			if "{" in line:
				return None, gone
	return keys, gone


def inForce(environ=None):
	"""{key: (what it runs, its name, whether the user set it)} for the desktop that runs now, or None where that is not
	Sona's own desktop or its list cannot be read."""
	environ = os.environ if environ is None else environ
	if DESKTOP not in (environ.get("XDG_CURRENT_DESKTOP") or "").lower().split(":"):
		return None
	sona, _gone = parse(_read(environ.get("SONA_KEYS") or SYSTEM))
	if not sona:
		return None
	path = os.path.join(environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"), "sona", "keys")
	if not os.path.isfile(path):
		return {key: (runs, name, False) for key, (runs, name) in sona.items()}
	own, gone = parse(_read(path))
	if own is None:
		return None
	merged = _read(os.path.join(environ["XDG_RUNTIME_DIR"], "sona-keys")) if environ.get("XDG_RUNTIME_DIR") else ""
	if merged:
		# What the keys program was started with: a key written into the file by hand counts after the next login.
		now, _gone = parse(merged)
		if now is None:
			return None
	else:
		now = {**{key: found for key, found in sona.items() if key not in gone}, **own}
	return {key: (runs, (own.get(key) or ("", ""))[1], (sona.get(key) or ("",))[0] != runs) for key, (runs, _name) in now.items()}


# --- The answer ---

def _runs(command, name):
	"""What a key does, said after it."""
	return DOES.get(command) or (f"does this: {name.rstrip('.')}" if name else f"runs the command {command}")


def _instead(key, now):
	"""The sentence on what does the same as a key of Windows, or ""."""
	wanted = INSTEAD.get(key, ())
	if isinstance(wanted, str):
		return wanted
	for command in wanted:
		other = next((at for at, found in now.items() if found[0] == command), "")
		if other:
			return f"{sayKey(other)} {DOES[command]}."
	return ""


# The user wants the key to do something, or asks for more than what it does.
_TO_SET = re.compile(r"\b(?:make|set|change|assign|give|put|add|map|remap|create|use|turn|switch|disable|enable)\b", re.IGNORECASE)
_WHAT = re.compile(r"\bwhat\b|\bwhat's\b|\bdo(?:es)?\s+(?:anything|something|nothing)\b|\bdoes\b.*\b(?:work|lock|open|show|do)\b", re.IGNORECASE)
_TO_GIVE = "You can give {key} a job in Sona Manager, Keyboard Shortcuts."


def answer(question, environ=None, taken=()):
	"""(what the keys with the Super key in a question do on this desktop, in whole sentences; whether that is the whole
	answer, so that no model is asked), or None where the question names no such key or the desktop's list is not known.
	taken: the keys among them that Linda or an add-on of hers has, which are not answered here."""
	keys = asked(question)
	mine = [(key, said) for key, said in keys if "super" in key.split("+")[:-1] and not set(key.split("+")) & set(_READERS) and key not in taken]
	now = inForce(environ) if mine else None
	if now is None:
		return None
	sentences, whole = [], len(mine) == len(keys)
	for key, said in mine:
		found = now.get(key)
		if found:
			command, name, own = found
			sentences.append(f"{said} {_runs(command, name)}." + (" You set this key yourself." if own else ""))
		elif key in _WINDOW_MANAGER:
			sentences.append(f"{said} {_WINDOW_MANAGER[key]}.")
		else:
			instead = _instead(key, now)
			sentences.append(f"{said} does nothing on the Sona desktop." + (f" {instead}" if instead else ""))
			if not instead or _TO_SET.search(question):
				sentences.append(_TO_GIVE.format(key=said))
			continue
		# Of a key that does something, more may be asked than that: how to change it, or why it did not work.
		whole = whole and bool(_WHAT.search(question)) and not _TO_SET.search(question)
	return " ".join(sentences), whole
