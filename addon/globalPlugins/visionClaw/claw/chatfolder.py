# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a whole folder at once in the VisionClaw chat, as plain logic (Group 8a, idea 1 of docs/PLAN-chatbot.md):
# "summarize everything in this folder", "which of these mentions the lease?", "in my Contracts folder, what is the
# notice period?". What the user's own message asks is read by plain code (wish): a summary of every file, which files
# mention something, or a question answered from all of them; and which files: the folder that was in front when the chat
# opened, the attached files, the folder an attached file is in, a folder found by its name inside the user's own folders,
# one of the user's own folders, a path written out, or the folder read last in this chat. Never a line of a file, a web
# page or an answer: only the user's own message starts any of it.
#
# The file list is plain code's (listFiles): only the kinds VisionClaw reads, pictures and other kinds said and left out,
# lock files and hidden files passed over, subfolders only where the words say so, at most MAX_FILES, and the rest said.
# How many files and how long it may take are said first (startText, estimate); a long job is asked about first. Which
# files mention something is plain code's (mentionsText); a summary is the model's, one file at a time, each held against
# its own file by plain code; a workbook is counted by plain code. The answer has a heading for each file, so that "save
# that as a Word document" (Phase 7a) keeps it as a report. Nothing of it is written anywhere: this module writes nothing.
# No NVDA imports.

import os
import re

from . import chatdocs, chatsave, documents, host

SUMMARY, MENTIONS, QUESTION = "summary", "mentions", "question"
HERE, ATTACHED, OF, NAMED, OWN, PATH, LAST = "here", "attached", "of", "named", "own", "path", "last"
SHORT, NORMAL, DETAILED = chatdocs.SHORT, chatdocs.NORMAL, chatdocs.DETAILED

# At most this many files are read in one go: a summary of each takes a question to the model. The rest are counted and
# said, never left out in silence.
MAX_FILES = 40
# Subfolders are gone into this deep, where the words ask for them.
DEPTH = 3
# Above this many seconds of the model's work, the user is asked before it starts.
ASK_SECONDS = 90
# How many sentences a file's summary has, by the length the words ask.
SENTENCES = {SHORT: 1, NORMAL: 3, DETAILED: 6}
TOKENS = {SHORT: 90, NORMAL: 200, DETAILED: 380}
# Rough figures where nothing was measured here yet: tokens a second read and written, and seconds a question costs
# besides. A guess, and said to be one.
READ_RATE = 150.0
WRITE_RATE = 10.0
QUESTION_SECONDS = 1.5
CHARS_PER_TOKEN = 4.0

# Why a file of the folder is not read.
PICTURE, UNKNOWN, EMPTY, LOCKED, UNREADABLE = "picture", "unknown", "empty", "locked", "unreadable"


class Wish:
	"""What a message asks of many files. kind: SUMMARY, MENTIONS or QUESTION. where: HERE ... LAST. name: a folder's name
	(NAMED); own: one of the user's own folders by computer.FOLDERS' key (OWN, or the one a NAMED folder is in); path: a
	path written out (PATH); file: the words that name the attached file whose folder is meant (OF); words: what is looked
	for (MENTIONS); deep: subfolders too; length: SHORT, NORMAL or DETAILED (a summary)."""

	__slots__ = ("kind", "where", "name", "own", "path", "file", "words", "deep", "length", "message")

	def __init__(self, kind, where, name="", own="", path="", file="", words="", deep=False, length=NORMAL, message=""):
		self.kind, self.where, self.name, self.own, self.path = kind, where, name, own, path
		self.file, self.words, self.deep, self.length, self.message = file, words, bool(deep), length, message

	def __repr__(self):
		return f"Wish({described(self)!r})"


def described(found):
	"""What a Wish reads, as a dict (for the tests and the evaluation script)."""
	if found is None:
		return None
	out = {"kind": found.kind, "where": found.where, "deep": found.deep, "length": found.length}
	for key in ("name", "own", "path", "words", "file"):
		value = getattr(found, key)
		if value:
			out[key] = value
	return out


# --- What the words ask ---

_POLITE = (r"(?:(?:please|ok(?:ay)?|now|so|and|also|then|hey|well|alright|all\s+right)[,\s]+)*"
	r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?(?:(?:please|also)\s+)?")
_OWN_NAMES = r"desktop|documents|downloads|pictures|photos|music|videos"
_OWN_KEYS = {"photos": "pictures"}

# A summary of each: a verb that summarizes, or a question what each one says or is about.
_SUMMARIZE = re.compile(
	r"\b(?:summari[sz]e|sum\s+up|recap|give\s+me\s+(?:a|an)\s+(?:(?:very\s+)?(?:short|quick|brief|detailed|full|longer)\s+)?"
	r"(?:summary|summaries|rundown|run-down|overview|gist)|(?:a|an)\s+(?:(?:short|quick|brief|detailed)\s+)?"
	r"(?:summary|summaries|rundown|run-down|overview)\s+of)\b"
	r"|\btell\s+me\s+what\s+(?:each|every|all)\b[^.?!]*?\b(?:is|are)\s+about\b"
	r"|\btell\s+me\s+what\s+(?:each|every)\s+(?:one|file|document|doc)\b[^.?!]*?\bsays\b"
	r"|^\W*what\s+(?:are|is)\s+(?:all|each)\b[^.?!]*?\babout\W*$"
	r"|^\W*what\s+(?:do|does)\s+(?:all|each)\s+(?:of\s+)?(?:these|those|them|the)\b[^.?!]*?\bsay\W*$"
	r"|^\W*what(?:'s|\s+is)\s+in\s+each\s+(?:of\s+)?(?:these|those|them|the)\b[^.?!]*\W*$",
	re.IGNORECASE)
# Which files mention something.
_MENTION_VERB = (r"(?:mentions?|mentioned|talks?\s+about|speaks?\s+about|says?\s+anything\s+about|refers?\s+to|contains?|"
	r"includes?|discuss(?:es)?|deals?\s+with|covers?)")
_MENTION_INF = r"(?:mention|talk\s+about|speak\s+about|say\s+anything\s+about|refer\s+to|contain|include|discuss|deal\s+with|cover)"
_THESE = r"(?:these|those|them|the\s+attached\s+(?:files|documents|docs)|the\s+files|the\s+documents|my\s+files|my\s+documents|the\s+\w+)"
_MENTIONS = (
	re.compile(
		rf"^\W*{_POLITE}(?:which|what)\s+(?:one\s+)?(?:of\s+(?:these|those|them|my|the)\s*)?"
		r"(?:ones?|files?|documents?|docs?|attached\s+(?:files?|documents?))?(?:\s+(?:of\s+(?:these|those|them)|in\s+.+?))?\s+"
		rf"{_MENTION_VERB}\s+(?P<what>.+?)\W*$", re.IGNORECASE),
	re.compile(
		rf"^\W*{_POLITE}(?:do|does|did)\s+(?:any|anything|any\s+one|either|one)\s+(?:of\s+{_THESE}\s*)?(?:files?|documents?)?"
		rf"\s*(?:in\s+.+?)?\s+{_MENTION_INF}\s+(?P<what>.+?)\W*$", re.IGNORECASE),
	re.compile(
		rf"^\W*{_POLITE}(?:is|are)\s+(?P<what>.+?)\s+(?:mentioned\s+)?in\s+any\s+(?:one\s+)?of\s+{_THESE}"
		r"(?:\s+(?:files|documents))?\W*$", re.IGNORECASE),
	re.compile(
		rf"^\W*{_POLITE}(?:search|look\s+through|go\s+through|check|scan)\s+(?P<scope>.+?)\s+for\s+(?P<what>.+?)\W*$",
		re.IGNORECASE),
	re.compile(
		rf"^\W*{_POLITE}find\s+(?:me\s+)?(?:the|every|all\s+the|all|any)\s+(?:files?|documents?|docs?)\s+(?:in\s+.+?\s+)?"
		rf"(?:that|which)\s+{_MENTION_INF}s?\s+(?P<what>.+?)\W*$", re.IGNORECASE),
)
# A question answered from all of them: "which of these says when ...", or the files named first: "in my Contracts folder,
# what is ...".
_WHICH_OF = re.compile(
	r"^\W*(?:please\s+)?which\s+(?:one\s+)?of\s+(?:these|those|them|the\s+attached\s+\w+|my\s+files|the\s+files)"
	r"(?:\s+(?:files|documents|docs|ones))?\s+(?P<rest>\w.+?)\W*$", re.IGNORECASE)
_LEADING = re.compile(
	r"^\W*(?:please\s+)?(?:in|across|from|using|looking\s+(?:at|through)|among|based\s+on|going\s+by|out\s+of)\s+"
	r"(?P<scope>[^,]+?),\s*(?P<rest>.+)$", re.IGNORECASE)
_QUESTION_START = re.compile(
	r"^\W*(?:what|what's|whats|which|who|who's|whose|when|where|why|how|is|are|was|were|do|does|did|can|could|should|"
	r"tell\s+me|list|give\s+me)\b", re.IGNORECASE)
# Many files, said in words: a summary of one file is no summary of many.
_MANY = re.compile(
	r"\b(?:everything|every\s+(?:one|file|document|doc|pdf)|each|all|them|these|those|the\s+(?:other\s+)?(?:files|documents|"
	r"docs|rest)|the\s+whole\s+folder|(?:the|a|this|that|my)\s+folder|folder\s+(?:called|named)|any\s+of)\b|\b\w+\s+folder\b",
	re.IGNORECASE)

# Which files: a path written out; the folder an attached file is in; the folder in front; a folder by its name; the
# user's own folders; the attached files; the folder read last.
_PATH = re.compile(r"(?P<path>[A-Za-z]:\\[^\"<>|?*\n]*?)(?=\s+(?:for|and|that|which|to|in\s+detail|briefly)\b|[,?!\"]|\.?\s*$)")
if host.LINUX:
	_PATH = re.compile(rf"{host.NO_PLACE}(?P<path>(?:[A-Za-z]:\\|{host.PLACE})[^\"<>|?*\n]*?)(?=\s+(?:for|and|that|which|to|in\s+detail|briefly)\b|[,?!\"]|\.?\s*$)")
_OF = re.compile(
	r"\b(?:the\s+)?(?:same\s+)?folder\s+(?:that\s+|which\s+)?(?P<file>(?:this|the|that|my|it)(?:\s+[\w.'’-]+)?)\s+(?:is|was)\s+in\b"
	r"|\b(?:in\s+)?the\s+same\s+folder\s+as\s+(?P<file2>(?:the|this|that|my)\s+[\w.'’-]+(?:\s+[\w.'’-]+)?)"
	r"|\b(?:its|it'?s\s+own|their)\s+folder\b", re.IGNORECASE)
_THAT_FOLDER = re.compile(r"\b(?:that|the\s+same)\s+folder\b", re.IGNORECASE)
_HERE = re.compile(
	r"\b(?:this|the\s+current|the\s+open|the\s+present)\s+(?:folder|directory)\b|\bthe\s+folder\s+i'?m\s+in\b"
	r"|\bthe\s+whole\s+folder\b(?!\s+(?:called|named))", re.IGNORECASE)
_OWN_SUB = re.compile(rf"\b(?P<own>{_OWN_NAMES})\\(?P<sub>[^\\,?!\"]+?)(?=\s+(?:for|and|that|which)\b|[,?!\"\\]|\.?\s*$)",
	re.IGNORECASE)
if host.LINUX:
	_OWN_SUB = re.compile(rf"\b(?P<own>{_OWN_NAMES})[\\/](?P<sub>[^\\/,?!\"]+?)(?=\s+(?:for|and|that|which)\b|[,?!\"\\/]|\.?\s*$)", re.IGNORECASE)
_CALLED = re.compile(
	r"\b(?:the|a|my)?\s*(?:folder|directory)\s+(?:called|named)\s+(?P<name>\"[^\"]+\"|“[^”]+”|'[^']+'|[\w'’.&-]+(?:\s+[\w'’.&-]+){0,3}?)"
	r"(?=\s+(?:and|for|that|which|in\s+detail|briefly|including|with)\b|[,?!.]|\s*$)", re.IGNORECASE)
_BEFORE_FOLDER = re.compile(
	r"\b(?:my|the|our)\s+(?P<name>[\w'’.&-]+(?:\s+[\w'’.&-]+){0,2}?)\s+(?:folder|directory)\b", re.IGNORECASE)
_BARE_OWN = re.compile(rf"\b(?:in|from|of|across|through)\s+(?:my\s+|the\s+)?(?P<own>{_OWN_NAMES})\b(?!\s+(?:folder|directory))",
	re.IGNORECASE)
_THESE_WORDS = re.compile(
	r"\b(?:these|those)\b|\b(?:all|each|any|every\s+one|which|none|one)\s+of\s+them\b|\bthem\s+all\b|\bwhich\s+ones\b"
	r"|\b(?:summari[sz]e|sum\s+up)\s+them\b|\bthe\s+(?:other\s+)?attached\s+(?:files|documents|docs)\b"
	r"|\b(?:files|documents|docs)\s+(?:i|you)\s+(?:attached|added|gave\s+you)\b|\bthe\s+ones\s+(?:i|you)\s+(?:attached|added)\b",
	re.IGNORECASE)
_ATTACHED_WORDS = re.compile(
	r"\bthe\s+(?:other\s+)?attached\s+(?:files|documents|docs)\b|\b(?:files|documents|docs)\s+i\s+(?:attached|added)\b",
	re.IGNORECASE)
_DEEP = re.compile(
	r"\bsub-?folders?\b|\bsub-?directories\b|\bfolders\s+(?:inside|in)\s+it\b|\ball\s+the\s+way\s+down\b|\brecursively\b",
	re.IGNORECASE)
# Words that are no name of a folder, before "folder".
_NOT_NAMES = frozenset((
	"this", "that", "the", "a", "an", "my", "our", "same", "current", "open", "present", "whole", "new", "other", "its", "their",
	"files", "documents", "file", "document", "in", "of", "from", "every", "all", "each", "any", "own", "folder", "it"))
# Messages that do something else with a folder or its files: never a summary, a search or a question of them.
_ELSEWHERE = re.compile(
	r"^\W*(?:please\s+)?(?:open|close|delete|remove|erase|move|copy|zip|unzip|compress|rename|make|create|save|share|send|"
	r"email|print|sort|empty|clear|back\s+up|upload|download|list|show)\b", re.IGNORECASE)
_COMPARE = re.compile(r"\b(?:compare|comparing|comparison|differen(?:ce|ces|t)|changed\s+between|diff)\b", re.IGNORECASE)
_STORY = re.compile(r"\b(?:story|poem|joke|song|tale|imagine|pretend)\b", re.IGNORECASE)


def _clean(text):
	return " ".join(str(text or "").split())


def _what(text):
	"""What is looked for, without the words around it: quotes, articles, "the word", a trailing "too"."""
	what = _clean(text).strip(" ,.?!;:")
	what = re.sub(r"\s+(?:at\s+all|too|please|for\s+me|anywhere|in\s+(?:it|them))$", "", what, flags=re.IGNORECASE)
	quoted = re.fullmatch(r"(?:the\s+(?:word|words|name|phrase|term|number)\s+)?[\"'“‘](?P<inner>.+?)[\"'”’]", what, re.IGNORECASE)
	if quoted:
		return quoted.group("inner").strip()
	what = re.sub(r"^(?:the\s+(?:word|words|name|phrase|term|number)\s+)", "", what, flags=re.IGNORECASE)
	quoted = re.fullmatch(r"[\"'“‘](?P<inner>.+?)[\"'”’]", what)
	if quoted:
		return quoted.group("inner").strip()
	what = re.sub(r"^(?:the|a|an|my|your|our|his|her|their|any)\s+", "", what, flags=re.IGNORECASE)
	return what.strip(" \"'“”‘’")


def _ownKey(word):
	key = str(word or "").lower()
	return _OWN_KEYS.get(key, key)


def _named(name):
	name = _clean(name).strip(" \"'“”‘’")
	return name


def _scope(text, files, folder):
	"""(where, fields) of the files a message means, or None where it names none."""
	path = _PATH.search(text)
	if path:
		if host.LINUX:
			return PATH, {"path": os.path.expandvars(os.path.expanduser(path.group("path").rstrip(" ./")))}
		return PATH, {"path": path.group("path").rstrip(" .\\") or path.group("path")}
	of = _OF.search(text)
	if of and files:
		return OF, {"file": _clean(of.group("file") or of.group("file2") or "")}
	if _THAT_FOLDER.search(text) and (folder or files):
		return (LAST, {}) if folder else (OF, {})
	if _HERE.search(text):
		return HERE, {}
	sub = _OWN_SUB.search(text)
	if sub:
		return NAMED, {"name": _named(sub.group("sub")), "own": _ownKey(sub.group("own"))}
	called = _CALLED.search(text)
	if called:
		name = _named(called.group("name"))
		if name.lower() in _OWN_NAMES.split("|"):
			return OWN, {"own": _ownKey(name)}
		return NAMED, {"name": name}
	for found in _BEFORE_FOLDER.finditer(text):
		words = found.group("name").split()
		# The name is the words right before "folder" that are no ordinary words of the sentence.
		kept = []
		for word in reversed(words):
			if word.lower() in _NOT_NAMES:
				break
			kept.insert(0, word)
		if not kept:
			continue
		name = " ".join(kept)
		if name.lower() in _OWN_NAMES.split("|"):
			return OWN, {"own": _ownKey(name)}
		return NAMED, {"name": _named(name)}
	bare = _BARE_OWN.search(text)
	if bare:
		return OWN, {"own": _ownKey(bare.group("own"))}
	if _ATTACHED_WORDS.search(text) and files:
		return ATTACHED, {}
	if _THESE_WORDS.search(text) or re.search(r"\b(?:which|what)\s+(?:files|documents|ones)\b", text, re.IGNORECASE):
		if folder:
			return LAST, {}
		if len(files) >= 2:
			return ATTACHED, {}
	return None


def wish(message, files=(), folder=None):
	"""What a message of the chat asks of many files, or None. files: the attached files (each with name and path);
	folder: the folder read last in this chat, or None. Only the user's own message is read."""
	text = _clean(message)
	if not text or _COMPARE.search(text) or _STORY.search(text):
		return None
	files = list(files or ())
	deep = bool(_DEEP.search(text))

	def made(kind, scope, words=""):
		where, fields = scope
		length = chatdocs.lengthOf(text) if kind == SUMMARY else NORMAL
		return Wish(kind, where, words=words, deep=deep, length=length, message=text, **fields)

	# A question with the files named first: "in my Contracts folder, what is the notice period?"
	leading = _LEADING.match(text)
	if leading and _QUESTION_START.match(leading.group("rest")):
		scope = _scope(leading.group("scope"), files, folder)
		if scope is not None and _MANY.search(leading.group("scope")):
			return made(QUESTION, scope)
	if _ELSEWHERE.match(text):
		return None
	for pattern in _MENTIONS:
		found = pattern.match(text)
		if not found:
			continue
		groups = found.groupdict()
		scopeText = groups.get("scope") or text
		if groups.get("scope") is not None and not _MANY.search(scopeText):
			continue
		scope = _scope(scopeText if groups.get("scope") else text, files, folder)
		if scope is None:
			continue
		what = _what(found.group("what"))
		# "Which of these says when the rent is due?" asks, and "which of them mentions it" points back: a question.
		if not what or re.match(r"^(?:when|where|what|who|how|why|whether|if|that|it|this|them)\b", what, re.IGNORECASE):
			break
		return made(MENTIONS, scope, what)
	which = _WHICH_OF.match(text)
	if which:
		scope = _scope(text, files, folder)
		if scope is not None:
			return made(QUESTION, scope)
	if _SUMMARIZE.search(text) and _MANY.search(text):
		scope = _scope(text, files, folder)
		if scope is not None:
			return made(SUMMARY, scope)
	return None


# --- Which files ---

class Listing:
	"""The files of a folder, by plain code. readable: the paths VisionClaw reads, by name; skipped: [(name, why)] of the
	files left out and said (PICTURE, UNKNOWN, EMPTY); more: how many readable files were left out beyond MAX_FILES;
	folders: how many folders were looked in; attached: whether these are the attached files."""

	def __init__(self):
		self.readable, self.skipped, self.more, self.folders, self.attached = [], [], 0, 0, False


def _hidden(entry):
	if entry.name.startswith((".", "~$")) or entry.name.lower() in ("desktop.ini", "thumbs.db"):
		return True
	try:
		attributes = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
	except OSError:
		return True
	# FILE_ATTRIBUTE_HIDDEN (2) and FILE_ATTRIBUTE_SYSTEM (4), as Windows marks them (stat.FILE_ATTRIBUTE_*).
	return bool(attributes & 0x6)


def _sortKey(path):
	return (os.path.dirname(path).lower(), os.path.basename(path).casefold())


def listFiles(folder, deep=False, stop=None):
	"""The files of a folder, by plain code: only the kinds VisionClaw reads, by name, at most MAX_FILES; pictures, other
	kinds and empty files said; lock files, hidden and system files passed over; links not followed; subfolders only where
	deep, at most DEPTH deep."""
	found = Listing()
	readable = []
	level = [folder]
	for depth in range(DEPTH if deep else 1):
		following = []
		for parent in level:
			if stop is not None and stop.is_set():
				break
			try:
				entries = sorted(os.scandir(parent), key=lambda entry: entry.name.casefold())
			except OSError:
				continue
			found.folders += 1
			for entry in entries:
				if _hidden(entry):
					continue
				try:
					if entry.is_symlink():
						continue
					if entry.is_dir(follow_symlinks=False):
						following.append(entry.path)
						continue
					if not entry.is_file(follow_symlinks=False):
						continue
					size = entry.stat(follow_symlinks=False).st_size
				except OSError:
					continue
				name = entry.name if parent == folder else os.path.relpath(entry.path, folder)
				if _isPicture(entry.name):
					found.skipped.append((name, PICTURE))
				elif not documents.kindOf(entry.name) or os.path.splitext(entry.name)[1].lower() == ".zip":
					# A zip's list is read only when it is attached by itself (Group 8b, idea 10): in a folder it is said and
					# left out, as it was.
					found.skipped.append((name, UNKNOWN))
				elif size == 0:
					found.skipped.append((name, EMPTY))
				else:
					readable.append(entry.path)
		level = following
	readable.sort(key=_sortKey)
	found.readable = readable[:MAX_FILES]
	found.more = max(0, len(readable) - MAX_FILES)
	return found


def _isPicture(name):
	return os.path.splitext(name)[1].lower() in chatdocs.PICTURE_ENDINGS


def attachedListing(files):
	"""The attached files as a Listing: the documents in it, the pictures said and left out."""
	found = Listing()
	found.attached = True
	for item in files:
		if getattr(getattr(item, "doc", None), "kind", "") == "picture":
			found.skipped.append((item.name, PICTURE))
		else:
			found.readable.append(item.path)
	return found


# --- How long ---

class FileWork:
	"""The model's work for one file: how many questions, and how many characters it reads in all."""

	__slots__ = ("name", "questions", "chars")

	def __init__(self, name, questions=1, chars=0):
		self.name, self.questions, self.chars = name, int(questions), int(chars)


def estimate(work, readRate=None, writeRate=None, length=NORMAL):
	"""Seconds the model's work may take, from how fast the model read and wrote here (tokens a second) where it is known,
	else from READ_RATE and WRITE_RATE. A rough guess, said to be one."""
	readRate = readRate if readRate and readRate > 0 else READ_RATE
	writeRate = writeRate if writeRate and writeRate > 0 else WRITE_RATE
	seconds = 0.0
	for one in work:
		if not one.questions:
			continue
		seconds += one.chars / CHARS_PER_TOKEN / readRate
		seconds += one.questions * (TOKENS.get(length, TOKENS[NORMAL]) * 0.6 / writeRate + QUESTION_SECONDS)
	return seconds


def howLong(seconds):
	"""A time in words, rounded as a person says it."""
	seconds = max(0.0, float(seconds or 0))
	if seconds < 60:
		return "less than a minute"
	if seconds < 3600 - 30:
		minutes = int(seconds / 60 + 0.5)
		return "about a minute" if minutes <= 1 else f"about {minutes} minutes"
	halves = int(seconds / 1800 + 0.5)
	hours, half = divmod(halves, 2)
	if hours == 1:
		return "about an hour and a half" if half else "about an hour"
	return f"about {hours} and a half hours" if half else f"about {hours} hours"


_KIND_NOUNS = {
	"Word": ("Word document", "Word documents"), "PDF": ("PDF", "PDFs"), "text": ("text file", "text files"),
	"Markdown": ("Markdown file", "Markdown files"), "CSV": ("CSV file", "CSV files"), "code": ("code file", "code files"),
	"PowerPoint": ("PowerPoint presentation", "PowerPoint presentations"), "Excel": ("Excel workbook", "Excel workbooks"),
	"LibreOffice Writer": ("LibreOffice Writer document", "LibreOffice Writer documents"),
	"LibreOffice Impress": ("LibreOffice Impress presentation", "LibreOffice Impress presentations"),
	"LibreOffice Calc": ("LibreOffice Calc spreadsheet", "LibreOffice Calc spreadsheets"),
	"web page": ("web page", "web pages"), "old Word": ("old Word document", "old Word documents"),
	"old Excel": ("old Excel workbook", "old Excel workbooks"), "old PowerPoint": ("old PowerPoint presentation",
	"old PowerPoint presentations"), "Rich Text": ("Rich Text file", "Rich Text files"),
}
_SKIP_NOUNS = {PICTURE: ("a picture", "pictures"), UNKNOWN: ("a kind VisionClaw does not read", "of kinds VisionClaw does not read"),
	EMPTY: ("empty", "empty"), LOCKED: ("locked with a password", "locked with a password"),
	UNREADABLE: ("could not be read", "could not be read")}


def _count(number, one, many=None):
	return f"{number} {one if number == 1 else (many or one + 's')}"


def _joined(items):
	items = [item for item in items if item]
	if len(items) <= 1:
		return "".join(items)
	return ", ".join(items[:-1]) + " and " + items[-1]


def kindsText(paths):
	"""What kinds of file these are, in words: "2 Word documents, a PDF and a text file"."""
	counted = {}
	for path in paths:
		kind = documents.kindOf(path) or "other"
		counted[kind] = counted.get(kind, 0) + 1
	parts = []
	for kind, number in counted.items():
		one, many = _KIND_NOUNS.get(kind, (f"{kind} file", f"{kind} files"))
		parts.append((("an " if one[0] in "aeiouAEIOU" else "a ") + one) if number == 1 else f"{number} {many}")
	return _joined(parts)


# Above this many files left out, they are said by how many of each kind rather than by name.
NAMED_SKIPS = 6


def skippedText(skipped, verb="leaves out"):
	"""The files left out and why: by name where they are few, else how many of each kind. "" where none are."""
	if not skipped:
		return ""
	if len(skipped) <= NAMED_SKIPS:
		said = [f"{name}, {_SKIP_NOUNS.get(why, (why, why))[0]}" for name, why in skipped]
		return f"It {verb} {_joined(said)}."
	counted = {}
	for _name, why in skipped:
		counted[why] = counted.get(why, 0) + 1
	said = []
	for why, number in counted.items():
		one, many = _SKIP_NOUNS.get(why, (why, why))
		if why in (PICTURE,):
			said.append(_count(number, "picture"))
		else:
			said.append(f"{_count(number, 'file')} that {'are' if number > 1 else 'is'} {one if number == 1 else many}"
				if why in (EMPTY, LOCKED, UNREADABLE) else f"{_count(number, 'file')} {many}")
	return f"It {verb} {_joined(said)}."


_DOING = {SUMMARY: "Summarizing them", MENTIONS: "Searching them", QUESTION: "Reading them for your question"}


def startText(kind, subject, listing, seconds, measured=False):
	"""What is said before the work: how many files, of which kinds, what is left out, and how long it may take."""
	total = len(listing.readable)
	if listing.attached:
		head = f"There {'is' if total == 1 else 'are'} {_count(total, 'attached file')} VisionClaw can read"
	else:
		head = f"{subject}{',' if ', in ' in subject else ''} has {_count(total, 'file')} VisionClaw can read"
	said = [head + (f": {kindsText(listing.readable)}." if total else ".")]
	if listing.more:
		said.append(f"Only the first {MAX_FILES}, by name, are read; {listing.more} more {'is' if listing.more == 1 else 'are'} "
			"left out. Name a smaller folder to have them read.")
	skipped = skippedText(listing.skipped)
	if skipped:
		said.append(skipped)
	if total and kind == SUMMARY:
		guess = "from how fast the model answered here" if measured else "a rough guess"
		said.append(f"{_DOING[kind]} may take {howLong(seconds)} on this computer, {guess}; Escape stops it.")
	return " ".join(said)


def askText(start):
	return f"{start} Go ahead?"


YES, NO = "Yes, summarize them", "No"
NOT_DONE = "All right, nothing was summarized."
NONE_READABLE = "There is nothing in it VisionClaw can read, so nothing was done."
SAVE_OFFER = 'Say "save that as a Word document" to keep it as a report.'


# --- The answers ---

def subjectText(where, path="", folders=None):
	"""How the files are named in what is said: "The folder Contracts, in Documents", "Your Documents folder", "The
	attached files"."""
	if where == ATTACHED:
		return "The attached files"
	folders = folders or {}
	path = os.path.abspath(path) if path else ""
	for key, root in folders.items():
		if root and path and os.path.normcase(os.path.abspath(root)) == os.path.normcase(path):
			return f"Your {key.capitalize()} folder"
	name = os.path.basename(path.rstrip("\\/")) or path
	parent = os.path.dirname(path)
	return f"The folder {name}, in {chatsave.placeText(parent, folders) if folders else parent}" if parent else f"The folder {name}"


def headingText(subject):
	"""The report's first heading."""
	if subject == "The attached files":
		return "Summaries of the attached files"
	name = re.sub(r"^(?:The folder|Your)\s+", "", subject).split(",")[0].strip()
	return f"Summaries of the files in {name}"


def progressText(number, total, name):
	return f"summarizing file {number} of {total}, {name}"


def coveredText(done, total):
	"""Said where the work was stopped: how far it got."""
	if not done:
		return "Stopped before any file was summarized."
	return f"Stopped after {done} of {_count(total, 'file')}; the summaries above are of the files done so far."


def mentionsText(subject, words, answers, total, skipped):
	"""Which files mention something, by plain code: how many of how many, then each file's places with its own words.
	answers: [(item, said)] from chatdocs.mentionsAnswer, of every file read."""
	asked = _what(words)
	found = [(item, said) for item, said in answers if not said.startswith(f"{item.name} does not mention")]
	if not found:
		head = f"None of the {_count(total, 'file')} mentions {asked}." if total != 1 else f"The one file does not mention {asked}."
		lines = [head.replace("None of the 1 file", "The file")]
	else:
		names = _joined([item.name for item, _said in found])
		verb = "mentions" if len(found) == 1 else "mention"
		lines = [f"{len(found)} of {_count(total, 'file')} {verb} {asked}: {names}.", ""]
		lines += ["\n\n".join(said for _item, said in found)]
	left = skippedText(skipped, "did not search")
	if left:
		lines.append("")
		lines.append(left.replace("It did not search", "Not searched:"))
	return "\n".join(lines).strip()


def readProblemText(name, reason):
	return f"{name} {reason}"


NO_HERE = ("VisionClaw does not know which folder you mean: the chat was not opened from a folder in File Explorer. Name the "
	'folder, as in "summarize everything in my Contracts folder", or attach the files.')
NO_FILES = "No files are attached. Attach some, or name a folder."
NO_LAST = "No folder was read in this chat yet. Name one, as in \"summarize everything in my Contracts folder\"."
NO_OWN = "VisionClaw could not find your own folders."
NO_SUCH_FOLDER = 'No folder called "{name}" was found in your own folders. Nothing was read.'
NO_PATH = 'There is no folder "{path}". Nothing was read.'
WHICH_FOLDER = 'Several folders are called "{name}". Which one?'
NONE_OF_THESE = "None of these"
NOT_CHOSEN = "All right, nothing was read."
EMPTY_FOLDER = "{subject} has no files VisionClaw can read."


def forModelText(subject, kind, total):
	"""What the model is told afterwards of a folder turn plain code answered."""
	what = {SUMMARY: "summarized", MENTIONS: "searched", QUESTION: "read"}[kind]
	return f"(VisionClaw {what} {_count(total, 'file')} of {subject[:1].lower() + subject[1:]}.)"
