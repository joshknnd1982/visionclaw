# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - forms that plain code turns into PowerShell (docs/skillschain.md, Part 03, sections 1 and 2;
# Phase 3 of the plan). A small model never writes PowerShell: it fills in a form of a few typed fields, and this
# file writes each value into the fixed text of an ability as one thing that PowerShell cannot read as anything
# else. The owner said on 2026-11-20: "this will greatly enhance the ability of small 1b to 9b AI models to use
# all kinds of tools."
#
# What a value becomes:
#   string, name, contains, pattern, file, folder, newfile, newfolder, regkey
#           one single-quoted text. Inside single quotes PowerShell expands nothing: no variable, no backtick, no
#           expression (Microsoft Learn, about_Quoting_Rules, read on 2026-11-20). A single quote inside is
#           written twice, and so are the four typographic marks PowerShell takes for a single quote (U+2018,
#           U+2019, U+201A, U+201B; the language specification, chapter 2, read the same day).
#   files   several such texts with commas between them: every file is named, so the checker can judge each.
#   int     digits. one of: one of the words the ability itself lists. switch: the ability's own word, or nothing.
#   field   the name of a column, one of those the ability itself lists.
# tests/test_psforms.py hands rendered values of every kind, with quotes, dollars, backticks, line breaks and the
# like in them, to PowerShell's own parser and checks that each is one text and that no command was added.
#
# Also here: reading a script the user wrote out themselves from their own words (scriptOf), and reading a
# field's value from the user's words by plain code (fromWords), so that a model is asked only for what is left.
# No NVDA dependencies; nothing here runs anything.

import os
import re

# The characters PowerShell reads as a single quote.
SINGLE_QUOTES = "'‘’‚‛"
# The longest text a field takes, and the most files that are named one by one.
MAX_TEXT = 2000
MAX_FILES = 300

STRING, NAME, CONTAINS, PATTERN, FILE, FOLDER, NEWFILE, NEWFOLDER, FILES, INT, ENUM, SWITCH, FIELD, REGKEY = (
	"string", "name", "contains", "pattern", "file", "folder", "newfile", "newfolder", "files", "int", "one of",
	"switch", "field", "regkey")
# A program to start (Phase 8): the user says its name, plain code finds its file on this computer (psabilities.
# programPath), and its full path is what is written. Never a path a model wrote.
PROGRAM = "program"
KINDS = (STRING, NAME, CONTAINS, PATTERN, FILE, FOLDER, NEWFILE, NEWFOLDER, FILES, INT, ENUM, SWITCH, FIELD, REGKEY, PROGRAM)
# Kinds whose value is a place on the disk, found by plain code from a name and never written by a model.
PLACES = (FILE, FOLDER, NEWFILE, NEWFOLDER)
# Kinds whose value is words: a model's value for one of these must be in the user's own words.
WORDS = (STRING, NAME, CONTAINS, PATTERN)

_NAME = re.compile(r"^[\w .,()+#@&%=~!^{}-]{1,120}$")
_NO_WILD = re.compile(r"[*?\[\]`]")
_PATTERN = re.compile(r"^[\w .()+#@&%=~!^{}*?-]{1,120}$")
_REGKEY = re.compile(r"^HKCU:\\[\w .()\\-]{1,200}$", re.IGNORECASE)
_PROPERTY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,60}$")
# A hole of an ability's text: {name}, or {name:arg} for a file handed to a program as its argument, which is
# written with double quotes inside the text so that a name with spaces stays one argument.
_HOLE = re.compile(r"\{([a-z][a-z0-9_]*)(:arg)?\}")
# A PowerShell command's name as PowerShell writes it: a verb, a hyphen, a noun, each beginning with a capital.
CMDLET = r"\b[A-Z][a-z]+-[A-Z][A-Za-z0-9]{1,40}\b"


class FormError(ValueError):
	"""A value does not fit its field. The message is a plain sentence for the user, and for a model that is asked
	again; it holds no example."""


class Param:
	"""One field of an ability. name: as written in the ability's text between braces. kind: one of KINDS.
	about: what it is, in plain words, for the form a model fills in. low, high: for a number. choices: for
	"one of" and for a switch's word. default: used where the words say nothing, or None where it must be given.
	after: words after which the user's own words say it. optional: may be left out. more: for a number, one more
	than the user asked for is fetched, so that plain code can say that there is more."""

	def __init__(self, name, kind, about="", low=None, high=None, choices=(), default=None, after=(), optional=False,
			more=False, word="", before=(), here=""):
		self.name, self.kind, self.about = name, kind, about
		self.low, self.high, self.choices = low, high, tuple(choices)
		self.default, self.after, self.optional, self.more, self.word = default, tuple(after), optional, more, word
		# before: words before which the user's own words say it ("the print spooler service": before "service").
		# here: a fact of where the user is that gives it (claw/scope.py), as the program in front.
		self.before, self.here = tuple(before), here

	@property
	def needed(self):
		return self.default is None and not self.optional and self.kind != SWITCH

	def schema(self, fields=()):
		"""The field as a model's form has it. A place is asked for as a name, which plain code then looks up."""
		if self.kind == INT:
			return {"type": "integer", "minimum": self.low, "maximum": self.high, "description": self.about}
		if self.kind == ENUM:
			return {"type": "string", "enum": list(self.choices), "description": self.about}
		if self.kind == FIELD:
			return {"type": "string", "enum": list(fields), "description": self.about}
		if self.kind == SWITCH:
			return {"type": "string", "enum": ["yes", "no"], "description": self.about}
		return {"type": "string", "maxLength": 120 if self.kind != STRING else 300, "description": self.about}


def parseParam(line):
	"""A Param from one line of an ability: name | kind | what it is | options. Options, separated by semicolons:
	default X; optional; after: words, more words; one more. Raises FormError where the line cannot be read."""
	parts = [part.strip() for part in re.sub(r"^\s*[-*]\s+", "", str(line)).strip().split("|")]
	if len(parts) < 3 or not re.match(r"^[a-z][a-z0-9_]*$", parts[0]):
		raise FormError(f"This line of fields cannot be read: {line}")
	name, kind, about = parts[0], parts[1], parts[2]
	low = high = None
	choices = ()
	word = ""
	number = re.match(r"^int (\d+) to (\d+)$", kind)
	if number:
		kind, low, high = INT, int(number.group(1)), int(number.group(2))
	elif kind.startswith("one of "):
		choices = tuple(part.strip() for part in kind[7:].split(",") if part.strip())
		kind = ENUM
	elif kind.startswith("switch "):
		word, kind = kind[7:].strip(), SWITCH
	if kind not in KINDS or (kind == ENUM and not choices) or (kind == SWITCH and not re.match(r"^-[A-Za-z]+$", word)):
		raise FormError(f"The field {name} has a kind that VisionClaw does not know: {parts[1]}")
	default, after, optional, more, before, here = None, (), False, False, (), ""
	for option in (part.strip() for part in " | ".join(parts[3:]).split(";") if part.strip()):
		low_ = option.lower()
		if low_.startswith("default "):
			default = option[8:].strip()
		elif low_ == "optional":
			optional = True
		elif low_ == "one more":
			more = True
		elif low_.startswith("after:"):
			after = tuple(part.strip().lower() for part in option[6:].split(",") if part.strip())
		elif low_.startswith("before:"):
			before = tuple(part.strip().lower() for part in option[7:].split(",") if part.strip())
		elif low_.startswith("here:"):
			here = option[5:].strip()
		else:
			raise FormError(f"The field {name} has an option that VisionClaw does not know: {option}")
	return Param(name, kind, about, low, high, choices, default, after, optional, more, word, before, here)


def literal(text):
	"""A text as PowerShell's single-quoted text: every character that PowerShell reads as a single quote is
	written twice, and nothing else is changed. Inside it PowerShell expands nothing."""
	text = str(text)
	if "\x00" in text:
		raise FormError("A text with a null character in it cannot be handed to PowerShell.")
	if len(text) > MAX_TEXT:
		raise FormError(f"That text is longer than the {MAX_TEXT} characters a field takes.")
	return "'" + "".join(char * 2 if char in SINGLE_QUOTES else char for char in text) + "'"


def _oneLine(text, what):
	if any(ord(char) < 32 or 0x7f <= ord(char) < 0xa0 or char in "  " for char in text):
		raise FormError(f"{what} must be on one line and hold no control characters.")
	return text


def checked(param, value, fields=()):
	"""A value as its field keeps it, after the check of its kind; raises FormError with a plain sentence.
	fields: the columns a "field" may name. A place must already be a full path here (see psabilities)."""
	kind = param.kind
	if kind == SWITCH:
		return str(value).strip().lower() in ("yes", "true", "1", "on") if not isinstance(value, bool) else value
	if kind == INT:
		try:
			number = int(str(value).strip())
		except (TypeError, ValueError):
			raise FormError(f"{param.about or param.name} must be a whole number.")
		if number < param.low or number > param.high:
			raise FormError(f"{param.about or param.name} must be from {param.low} to {param.high}.")
		return number
	if kind == ENUM:
		found = [choice for choice in param.choices if choice.lower() == str(value).strip().lower()]
		if not found:
			raise FormError(f"{param.about or param.name} must be one of: {', '.join(param.choices)}.")
		return found[0]
	if kind == FIELD:
		found = [name for name in fields if name.lower() == str(value).strip().lower()]
		if not found:
			raise FormError(f"{param.about or param.name} must be one of: {', '.join(fields)}.")
		return found[0]
	if kind == FILES:
		paths = [str(path) for path in (value if isinstance(value, (list, tuple)) else [value])]
		if not paths:
			raise FormError("No file was found for this.")
		if len(paths) > MAX_FILES:
			raise FormError(f"That is more than the {MAX_FILES} files VisionClaw names one by one. Say a smaller folder or a kind of file.")
		for path in paths:
			if not os.path.isabs(path) or path.startswith("\\\\"):
				raise FormError("A file's place must be written in full, on this computer.")
			_oneLine(path, "A file's name")
		return paths
	text = str(value).strip() if kind != STRING else str(value)
	if kind == STRING:
		if not text.strip():
			raise FormError(f"{param.about or param.name} is missing.")
		return text
	_oneLine(text, param.about or param.name)
	if kind == NAME:
		if not _NAME.match(text) or "*" in text or "?" in text:
			raise FormError(f"{param.about or param.name} must be a plain name: letters, digits, spaces and a few marks, without * or ?.")
		return text
	if kind == CONTAINS:
		if not _NAME.match(text) or _NO_WILD.search(text):
			raise FormError(f"{param.about or param.name} must be plain words without *, ?, brackets or a backtick.")
		return text
	if kind == PATTERN:
		if not _PATTERN.match(text) or "\\" in text or "/" in text:
			raise FormError(f"{param.about or param.name} must be a kind of file, as a name with * in it, without a folder.")
		return text
	if kind == REGKEY:
		if not _REGKEY.match(text) or "\\\\" in text or ".." in text:
			raise FormError(f"{param.about or param.name} must be a key of your own part of the registry, beginning with HKCU:\\.")
		return text.rstrip("\\")
	# A place: a full path that plain code found. What is there is checked by whoever found it (psabilities).
	if not os.path.isabs(text) or text.startswith("\\\\"):
		raise FormError("A place must be written in full, on this computer.")
	# Something new is made with a parameter that may read *, ?, brackets and a backtick as a pattern (Microsoft
	# Learn's page on New-Item contradicts itself on this), so a new name has none of them. What is there already
	# is always named with -LiteralPath, which reads every character as it is.
	if kind in (NEWFILE, NEWFOLDER) and _NO_WILD.search(text):
		raise FormError("A new name must not have *, ?, brackets or a backtick in it.")
	return os.path.normpath(text)


def rendered(param, value, fields=()):
	"""The PowerShell text of one value, after the check of its kind."""
	value = checked(param, value, fields)
	kind = param.kind
	if kind == SWITCH:
		return param.word if value else ""
	if kind == INT:
		return str(value + 1 if param.more else value)
	if kind == ENUM:
		# Between quotes like every text: a bare word would be read as a command where a value is expected.
		if not re.match(r"^[A-Za-z0-9_ -]+$", value):
			raise FormError("A word an ability lists must be plain letters and digits.")
		return literal(value)
	if kind == FIELD:
		if not _PROPERTY.match(value):
			raise FormError("A column's name must be plain letters and digits.")
		return value
	if kind == FILES:
		return ", ".join(literal(path) for path in value)
	if kind == CONTAINS:
		return literal("*" + value + "*")
	return literal(value)


def argument(param, value, fields=()):
	"""A value as arguments for a program that is run without a shell: a list of plain texts, after the check of its
	kind. Nothing is quoted, because nothing reads it but the program itself. A list of files is one argument for
	each file."""
	value = checked(param, value, fields)
	kind = param.kind
	if kind == SWITCH:
		return [param.word] if value else []
	if kind == INT:
		return [str(value + 1 if param.more else value)]
	if kind == FILES:
		return [str(path) for path in value]
	text = str(value)
	if any(ord(char) < 32 for char in text):
		raise FormError(f"{param.about or param.name} must be on one line.")
	return [text]


def holes(template):
	"""The names between braces in an ability's text, in order, each once."""
	found = []
	for name, _how in _HOLE.findall(template or ""):
		if name not in found:
			found.append(name)
	return found


def render(template, params, values, fields=()):
	"""An ability's fixed text with every hole filled in. params: {name: Param}; values: {name: value}. A switch
	that is off leaves nothing. Raises FormError where a value is missing or does not fit."""
	def fill(found):
		name = found.group(1)
		param = params.get(name)
		if param is None:
			raise FormError(f"The ability names a field it does not have: {name}")
		if name not in values or values[name] is None:
			if param.kind == SWITCH:
				return ""
			if param.kind == CONTAINS and param.optional:
				# Words that narrow a list and may be left out: without them everything is taken.
				return literal("*")
			raise FormError(f"{param.about or name} is missing.")
		if found.group(2):
			# A file for a program's argument list (Windows PowerShell hands the words of -ArgumentList to the program
			# joined by spaces and unquoted, so a place with a space in it needs its own double quotes; a file's name
			# on Windows cannot hold a double quote).
			if param.kind not in PLACES:
				raise FormError(f"The field {name} is no file or folder, so it cannot be a program's argument.")
			place = checked(param, values[name], fields)
			if '"' in place:
				raise FormError("A file's place cannot hold a double quote.")
			return literal('"' + place + '"')
		return rendered(param, values[name], fields)

	return re.sub(r"[ \t]{2,}", " ", _HOLE.sub(fill, template)).strip()


def properties(text):
	"""The column names of a `shows:` line, checked; raises FormError for a name that is no plain name."""
	names = [part.strip() for part in str(text or "").split(",") if part.strip()]
	for name in names:
		if not _PROPERTY.match(name):
			raise FormError(f"A column's name must be plain letters and digits: {name}")
	return names


# --- A script the user wrote out themselves ---

# After words that hand a script over, to the end of what was said; or between backticks.
_HANDED = re.compile(
	r"\b(?:run|execute|try|check|do)\s+(?:this|the|that|my|following)\s+(?:power\s?shell|ps)(?:\s+(?:script|command|code|line|one[- ]liner))?\s*[:,]\s*(.+)$"
	r"|\b(?:power\s?shell|ps)\s+(?:script|command|code)\s*:\s*(.+)$"
	r"|\b(?:in|with|using)\s+power\s?shell,?\s+run\s*[:,]?\s*`(.+)`\s*$",
	re.IGNORECASE | re.DOTALL)
_FENCED = re.compile(r"```(?:powershell|ps1|ps)?\s*\n?(.+?)```", re.IGNORECASE | re.DOTALL)
_TICKED = re.compile(r"\b(?:power\s?shell|script|command)\b[^`]{0,40}`([^`]{2,})`", re.IGNORECASE)


def scriptOf(request):
	"""The PowerShell script the user wrote out in their own words, exactly as they wrote it, or None where they
	handed none over. Only what follows words that hand a script over, or stands between backticks beside such
	words, is a script: nothing is ever taken for one because it looks like code."""
	text = str(request or "")
	found = _FENCED.search(text)
	if found and re.search(r"\b(power\s?shell|script|command|ps1)\b", text, re.IGNORECASE):
		return found.group(1).strip() or None
	found = _HANDED.search(text)
	if found:
		script = next((group for group in found.groups() if group), "").strip()
		if len(script) >= 2 and script[0] == script[-1] == "`":
			script = script[1:-1].strip()
		return script or None
	found = _TICKED.search(text)
	if found:
		return found.group(1).strip() or None
	return None


def handsScript(request):
	"""Whether the words hand a script over. Its text is the user's own and is never changed (claw/understand.py)."""
	return scriptOf(request) is not None


# --- A field's value from the user's own words ---

_QUOTED = re.compile(r"\"([^\"]{1,300})\"|“([^”]{1,300})”|(?<![\w])'([^']{1,300})'(?![\w])|‘([^’]{1,300})’")
_NUMBER = re.compile(r"(?<![\w.])(\d{1,6})(?![\w.])")
_NUMBER_WORDS = {
	"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
	"eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "hundred": 100}
# A file's name as it is said without quotes: no spaces, and an ending. A name with spaces is said between quotes.
_FILE_NAME = re.compile(r"(?<![\w\\/.-])([\w()+#@&%=~!^-]+(?:\.[\w()+#@&%=~!^-]+)*\.[A-Za-z][A-Za-z0-9]{0,7})(?![\w-])")
_ENDING = re.compile(r"^[^\\/:*?\"<>|]{1,100}\.[A-Za-z][A-Za-z0-9]{0,7}$")
_STOPS = re.compile(
	r"\s+(?:in|inside|within|from|under|of|on|at|to|into|and|then|with|using|please|anywhere|across|throughout)\s+"
	r"(?:my|the|this|that|a|an|all|every|any|each|power\s?shell)\b|\s+(?:please|anywhere|somewhere)\b|[.?!;]\s*$|,"
	# Measured with the real model's set on 2026-11-20: "anything about the dentist in minutes.txt" was read as "the
	# dentist in minutes.txt", and "append the line call the bank to groceries.txt" kept "to groceries.txt".
	r"|\s+(?:in|inside|into|to|from|of|on|at|onto)\s+\"?[\w()+#@&%=~!^-]+(?:\.[\w()+#@&%=~!^-]+)*\.[A-Za-z][A-Za-z0-9]{0,7}\"?(?![\w-])",
	re.IGNORECASE)
# Words after which the last place they stand is meant, not the first: "use PowerShell to rename a.txt to b.txt".
_LAST = frozenset(("to", "as", "into"))


def quoted(request):
	"""What the user put between quotes, in order."""
	return [next(group for group in found.groups() if group is not None) for found in _QUOTED.finditer(str(request or ""))]


def fileNames(request):
	"""Names written with an ending, such as report.txt, in order."""
	text = str(request or "")
	found = [(match.start(), match.group(1).strip()) for match in _FILE_NAME.finditer(_QUOTED.sub(lambda m: " " * len(m.group(0)), text))]
	for match in _QUOTED.finditer(text):
		inside = next(group for group in match.groups() if group is not None).strip()
		if _ENDING.match(inside):
			found.append((match.start(), inside))
	return [name for _at, name in sorted(found)]


def numberIn(request):
	"""The first whole number the words say, as digits or as a word, or None."""
	text = str(request or "")
	found = _NUMBER.search(_FILE_NAME.sub(" ", text))
	if found:
		return int(found.group(1))
	for word in re.findall(r"[a-z]+", text.lower()):
		if word in _NUMBER_WORDS:
			return _NUMBER_WORDS[word]
	# "the first row", "the last line": one of them, said without a number.
	if _ONE_OF.search(text):
		return 1
	return None


_ONE_OF = re.compile(
	r"\b(?:first|last|top|newest|latest|oldest|biggest|largest|smallest)\s+(?:row|line|entry|error|file|program|item|update|one)\b",
	re.IGNORECASE)


# Words that only point back at something said before, and so are no value of a field.
_POINTS_BACK = frozenset(("it", "them", "this", "that", "these", "those", "him", "her", "one"))


def afterWords(request, words):
	"""What the user's words say after one of these words, up to where something else begins: "the lines that
	mention budget in my notes folder" gives budget after "mention". A quoted text right after it is taken whole."""
	text = " ".join(str(request or "").split())
	low = text.lower()
	for word in sorted(words, key=len, reverse=True):
		found = list(re.finditer(r"\b" + re.escape(word) + r"\b\s*:?\s+", low))
		if not found:
			continue
		at = found[-1] if word in _LAST else found[0]
		rest = text[at.end():]
		inQuotes = _QUOTED.match(rest)
		if inQuotes:
			return next(group for group in inQuotes.groups() if group is not None)
		# "The program spotify", "the app teams": the words before the name say what it is, and are no part of it
		# (2026-11-24, the ability end-program).
		rest = re.sub(r"^(?:the (?:word|words|text|phrase|name|term)s?\s+|the (?:program|app|application|process)\s+(?=\S+\s*$)|"
			r"(?:a|an|the)\s+(?=\S+\s*$))", "", rest, flags=re.IGNORECASE)
		stop = _STOPS.search(rest)
		value = (rest[:stop.start()] if stop else rest).strip(" .?!,;:\"'")
		value = re.sub(r"\s+(?:in|inside|from|on|at)\s+(?:it|them|there|here)$", "", value, flags=re.IGNORECASE)
		# A word that only points back at something ("end it") names nothing.
		if value and value.lower() not in _POINTS_BACK:
			return value
	return None


def beforeWords(request, words, start=False):
	"""What the user's words say right before one of these words: "is the print spooler service running" gives
	print spooler before "service". At most four words, back to a small word that begins it. start: also the first
	words said, where no small word begins it ("chrome is not responding", 2026-11-24); fromWords asks for that only
	after the words after it found nothing, so that a verb at the start is never taken for a name."""
	text = " ".join(str(request or "").split())
	for word in sorted(words, key=len, reverse=True):
		found = re.search(
			r"\b(?:the|is|my|a|an|does|did|are|of|for|about|that|this|what's|whats)\s+((?:[\w.+#-]+\s+){0,3}?[\w.+#-]+)\s+" + re.escape(word) + r"\b",
			text, re.IGNORECASE)
		if found is None and start:
			found = re.match(r"((?:[\w.+#-]+\s+){0,3}?[\w.+#-]+)\s+" + re.escape(word) + r"\b", text, re.IGNORECASE)
		if found:
			value = re.sub(r"^(?:(?:the|is|my|a|an)\s+)+", "", found.group(1), flags=re.IGNORECASE).strip()
			if value:
				return value
	return None


# A kind of file said as a word before "files": "the text files", "mp3 files".
KIND_WORDS = {
	"text": "*.txt", "txt": "*.txt", "mp3": "*.mp3", "pdf": "*.pdf", "csv": "*.csv", "json": "*.json", "log": "*.log",
	"markdown": "*.md", "python": "*.py", "word": "*.docx", "excel": "*.xlsx", "zip": "*.zip", "wav": "*.wav",
	"jpg": "*.jpg", "jpeg": "*.jpg", "png": "*.png", "ini": "*.ini", "xml": "*.xml", "html": "*.html", "docx": "*.docx",
	"xlsx": "*.xlsx", "mp4": "*.mp4", "flac": "*.flac", "epub": "*.epub", "exe": "*.exe",
	# Endings said as they are written (measured on 2026-11-20: "the css files" and "the md files" were read as
	# every file). Only endings that are no everyday word.
	"css": "*.css", "md": "*.md", "js": "*.js", "py": "*.py", "ps1": "*.ps1", "bat": "*.bat", "yaml": "*.yaml",
	"yml": "*.yml", "toml": "*.toml", "cfg": "*.cfg", "gif": "*.gif", "bmp": "*.bmp", "svg": "*.svg", "webp": "*.webp",
	"mkv": "*.mkv", "avi": "*.avi", "mov": "*.mov", "ogg": "*.ogg", "m4a": "*.m4a", "rtf": "*.rtf", "odt": "*.odt",
	"pptx": "*.pptx", "xls": "*.xls", "doc": "*.doc", "7z": "*.7z", "rar": "*.rar", "iso": "*.iso", "dll": "*.dll",
	"msi": "*.msi", "tsv": "*.tsv", "sql": "*.sql", "htm": "*.htm", "lnk": "*.lnk", "srt": "*.srt", "powerpoint": "*.pptx"}


def inWords(value, request):
	"""Whether a text a model wrote is in the user's own words, compared without regard to case, quotes and
	spacing. A model's value for a field of words must be: it is the user who says what is searched for."""
	plain = lambda text: " ".join(re.sub(r"[\"'‘’“”`]", "", str(text or "").lower()).split())  # noqa: E731
	wanted = plain(value)
	return bool(wanted) and wanted in plain(request)


def patternOf(value, request):
	"""A kind of file as a model wrote it, made a pattern by plain code where it is a bare ending ("txt", ".txt")
	or a word for a kind ("text"), or None where it is not in the user's own words. Measured with Qwen3.5 9B on
	2026-11-20: it wrote "*.txt" for "the txt files", which is right and is not word for word in the request, and
	then "txt" when told to copy the user's words."""
	text = str(value or "").strip().lower()
	bare = text.lstrip("*").lstrip(".")
	if text in KIND_WORDS and re.search(r"\b" + re.escape(text) + r"\b", str(request or "").lower()):
		return KIND_WORDS[text]
	if re.match(r"^[a-z0-9]{1,8}$", bare) and (text.startswith(("*.", ".")) or text == bare):
		if re.search(r"(?<![a-z0-9])\.?" + re.escape(bare) + r"(?![a-z0-9])", str(request or "").lower()):
			return "*." + bare
		named = [word for word, pattern in KIND_WORDS.items() if pattern == "*." + bare]
		if any(re.search(r"\b" + re.escape(word) + r"\b", str(request or "").lower()) for word in named):
			return "*." + bare
		return None
	return str(value).strip() if inWords(str(value).replace("*", ""), request) else None


def trimmed(param, value):
	"""A model's words for a field without the words that only lead up to them: "anything about the dentist" is
	"the dentist" where the field is said after "anything about". Plain code corrects it; the model is not asked
	again for it."""
	text = " ".join(str(value or "").split())
	for word in sorted(param.after, key=len, reverse=True):
		if len(word.split()) >= 1 and text.lower().startswith(word + " ") and len(text) > len(word) + 1:
			rest = text[len(word) + 1:].strip()
			if rest:
				return rest
	return text


def fromWords(param, request):
	"""A field's value read from the user's own words by plain code, or None where they do not say it. Places are
	not read here: they are looked up by their names (psabilities)."""
	kind = param.kind
	if param.name == "tool":
		# A tool's name, as the user's own words name it (claw/psalike.py): the one named as the means, else the
		# first name in the words that is a tool's and no everyday word.
		from . import psalike
		named = psalike.toolNamed(request) if kind == ENUM else psalike.mentioned(request)
		if named and (kind != ENUM or named in param.choices):
			return named
	if kind == INT:
		found = numberIn(request)
		return found if found is not None and param.low <= found <= param.high else None
	if kind == ENUM:
		low = " " + re.sub(r"[^a-z0-9]+", " ", str(request or "").lower()) + " "
		found = [choice for choice in param.choices if " " + re.sub(r"[^a-z0-9]+", " ", choice.lower()).strip() + " " in low]
		return found[0] if len(found) == 1 else None
	if kind == SWITCH:
		low = str(request or "").lower()
		return True if any(re.search(r"\b" + re.escape(word) + r"\b", low) for word in param.after) else None
	if kind in WORDS or kind == PROGRAM:
		if param.name == "command":
			named = re.search(CMDLET, str(request or "")) or re.search(r"\b[A-Za-z]{2,12}-[A-Za-z]{2,30}\b", str(request or ""))
			if named:
				return named.group(0)
		if param.before:
			found = beforeWords(request, param.before)
			if found:
				return found
		if param.after:
			found = afterWords(request, param.after)
			if found:
				return found
		# Only where nothing else said it: the name as the first words said ("chrome is not responding").
		if param.before:
			found = beforeWords(request, param.before, start=True)
			if found:
				return found
		said = quoted(request)
		if len(said) == 1 and kind in (STRING, CONTAINS, NAME, PROGRAM):
			return said[0]
		if kind == PATTERN:
			named = re.search(r"\b([a-z0-9]{2,8})\s+(?:files?|documents?)\b", str(request or "").lower())
			if named and named.group(1) in KIND_WORDS:
				return KIND_WORDS[named.group(1)]
			ending = re.search(r"(?<![\w.])\*?\.([a-z0-9]{1,8})\b(?!\.)", _FILE_NAME.sub(" ", str(request or "").lower()))
			if ending:
				return "*." + ending.group(1)
	return None
