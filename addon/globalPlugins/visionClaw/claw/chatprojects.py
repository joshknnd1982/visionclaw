# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - projects of the chat, as plain logic (Group 8c, idea 20 of docs/PLAN-chatbot.md): a named group of the user's
# files, the user's standing instructions for it, and its saved chats. The owner's yes, asked on 2026-12-21 (O5): "Yes, build
# it (Recommended)", after he was told what is kept, where, how big it is and how it is taken away again. What follows from it:
# - **A project is one Markdown file the user owns**, data/projects/<name>/project.md: its name, the instructions in the
#   user's own words, and where its files and folders are. The files stay where they are and are never copied, changed or
#   deleted; a file that is gone or moved is said and stays on the list.
# - **Its chats** are Markdown files in the folder chats beside it, saved only where the user says yes, as any chat
#   (claw/chatstore.py).
# - **Nothing is written by itself.** Every change to a project is one the user's own message or button asks for (wish, by
#   plain code; never a line of a file, a page or an answer): a file attached to the chat is not added to the project, and
#   which project was open last is not kept. So nothing has to be held back in a private chat (claw/chatprivate.py): what the
#   user asks for stays, and the answer says so.
# - **The instructions go to the model with every message of the project's chats**, as the user's own words after the chat's
#   own instructions (forPrompt). They word answers; they start nothing: only the user's own message does.
# - Deleting a project is always asked about, and moves its folder, chats and all, to the Recycle Bin.
# No NVDA imports.

import datetime
import os
import re

from . import goose, safewrite

FOLDER = "projects"
FILE = "project.md"
CHATS = "chats"
HEAD = "# VisionClaw project: "
ABOUT_FILE = (
	"This is a project of the VisionClaw chat. You made it, and you may read it, change it or delete it. Under Instructions is "
	"what you want of every answer in this project, in your own words. Under Files is where your files and folders are, one on a "
	"line that begins with a dash; VisionClaw reads them there and keeps no copy. The chats you saved in this project are in the "
	"folder chats beside this file.")
_MADE = "Made: "
_INSTRUCTIONS = "## Instructions"
_FILES = "## Files"
# The most files a project's chat reads at once, its folders' files counted; the most characters of instructions the model is
# given; the longest name.
MAX_FILES = 20
MAX_INSTRUCTIONS = 3000
MAX_NAME = 60

NEW, OPEN, CLOSE, LIST, WHICH, ABOUT = "new", "open", "close", "list", "which", "about"
ADD_INSTRUCTIONS, SET_INSTRUCTIONS, READ_INSTRUCTIONS, CLEAR_INSTRUCTIONS = (
	"add instructions", "set instructions", "read instructions", "clear instructions")
ADD_FILES, REMOVE_FILES, FILES, CHATS_OF, RENAME, DELETE = "add files", "remove files", "files", "chats", "rename", "delete"


class Wish:
	"""What the user's own message asks of projects. kind: one of the kinds above. name: the project named, "" for the one
	that is open. what: the words after it: the instructions, the file or folder named ("" for the attached files), the new
	name."""

	__slots__ = ("kind", "name", "what")

	def __init__(self, kind, name="", what=""):
		self.kind, self.name, self.what = kind, name, what

	def __repr__(self):
		return f"Wish({self.kind!r}, {self.name!r}, {self.what!r})"


# --- What the words ask ---

_LEAD = (
	r"^\W*(?:(?:please|ok(?:ay)?|now|so|and|hey|alright|well|then)[,\s]+)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|"
	r"let'?s\s+|(?:i(?:'d|\s+would)\s+like|i\s+want|i\s+need)\s+(?:you\s+)?to\s+)?(?:please\s+)?")
_TAIL = r"(?:[,\s]+(?:please|now|again|for\s+me|thanks|thank\s+you))*\W*$"
# A phrase that names a project: judged by _named, which knows the projects there are.
_REF = r"(?P<ref>(?:(?!\b(?:projects|to|into|from|out|in\s+(?:this|the|my|our))\b)[^\n?!])*?\bproject\b(?:\s+(?!\b(?:instructions?|to|into|from|out|instead|have)\b)[^\n?!]*?)??)"
_REF2, _REF3 = _REF.replace("<ref>", "<ref2>"), _REF.replace("<ref>", "<ref3>")


def _clean(text):
	return " ".join(str(text or "").replace("’", "'").split())


def _bare(name):
	return re.sub(r"^(?:my|our)\s+", "", _clean(name).strip(" \"'“”.,:;!?"), flags=re.IGNORECASE)


def _key(name):
	return re.sub(r"^(?:the|my|our)\s+", "", _bare(name).casefold())


def known(name, names):
	"""The project of names the words name, as it is called, or "": the same name whatever its capitals, else the only one
	that has all of the words."""
	key = _key(name)
	if not key:
		return ""
	for one in names or ():
		if _key(one) == key:
			return one
	words = set(re.findall(r"\w+", key))
	found = [one for one in names or () if words and words <= set(re.findall(r"\w+", _key(one)))]
	return found[0] if len(found) == 1 else ""


_THIS = re.compile(r"^(?:(?:this|the|that|my|our|(?:the|my)\s+(?:open|current))\s+)?project$", re.IGNORECASE)
_CALLED = re.compile(
	r"^(?:(?:the|my|our|a)\s+)?project\s+(?:(?:that\s+is\s+)?(?:called|named|titled)|with\s+the\s+name)\s+(?P<name>.+)$", re.IGNORECASE)
_BEFORE = re.compile(r"^(?:(?:the|my|our)\s+)?(?P<name>.+?)\s+project$", re.IGNORECASE)
_AFTER = re.compile(r"^(?:(?:the|my|our)\s+)?project\s+(?P<name>.+)$", re.IGNORECASE)


def _named(ref, names, loose=False):
	"""The project a phrase names: "" for the open one, its name, or None where the phrase names none. loose: "the holiday
	project" is taken for a project's name also where there is none of that name, so that this can be said."""
	ref = _clean(ref).strip(" .,;:!?")
	if _THIS.match(ref):
		return ""
	found = _CALLED.match(ref)
	if found:
		return known(found.group("name"), names) or _bare(found.group("name"))
	found = _BEFORE.match(ref)
	if found:
		return known(found.group("name"), names) or (_bare(found.group("name")) if loose else None)
	found = _AFTER.match(ref)
	if found:
		return known(found.group("name"), names) or None
	return None


def _whole(pattern):
	return re.compile(_LEAD + f"(?:{pattern})" + _TAIL, re.IGNORECASE)


_NEW = re.compile(
	_LEAD + r"(?:(?:start|make|create|set\s+up|begin|open|add)\s+(?:me\s+)?(?:(?:a|another)\s+(?:new\s+)?|new\s+)project|(?:a\s+)?new\s+project)\b"
	r"(?P<rest>.*)$", re.IGNORECASE)
_NEW_NAME = re.compile(
	r"^\s*(?:(?:and\s+)?(?:call(?:ed)?|named?|titled?)(?:\s+it)?\s+|for\s+|:\s*|,\s*|(?=[\"'“]))(?P<name>.+?)" + _TAIL, re.IGNORECASE)
_OPEN = _whole(
	r"(?:open|load|switch\s+(?:back\s+)?to|change\s+to|go\s+(?:back\s+)?to|get\s+back\s+to|take\s+me\s+(?:back\s+)?to|continue|resume|"
	r"bring\s+up)\s+" + _REF)
_CLOSE = _whole(r"(?:close|leave|exit|end|quit|get\s+out\s+of)\s+" + _REF)
_CLOSE_DONE = _whole(
	r"i(?:'m|\s+am)\s+(?:done|finished)\s+with\s+(?:this|the)\s+project(?:[,.\s]+(?:please\s+)?close\s+it)?")
_LIST = _whole(
	r"(?:which|what)\s+projects\s+(?:do\s+i\s+have|are\s+there|have\s+i(?:\s+made)?)|"
	r"(?:list|show(?:\s+me)?|name|tell\s+me)\s+(?:all\s+)?(?:of\s+)?(?:my|the)\s+projects|what\s+are\s+my\s+projects|"
	r"(?:do\s+i\s+have|are\s+there)\s+(?:any\s+)?projects|my\s+projects")
_WHICH = _whole(
	r"(?:which|what)\s+project\s+(?:is\s+(?:open|this)(?:\s+now)?|am\s+i\s+in|are\s+we\s+in)|(?:am\s+i|are\s+we)\s+in\s+a\s+project|"
	r"is\s+(?:a|any)\s+project\s+open")
_ABOUT = _whole(
	r"what(?:'s|\s+is)\s+a\s+project(?:\s+(?:in\s+(?:this\s+chat|visionclaw|the\s+chat)|here|for))?|what\s+are\s+projects(?:\s+for)?|"
	r"how\s+do(?:es)?\s+(?:a\s+)?projects?\s+work|what\s+(?:can\s+i\s+do\s+with|do(?:es)?)\s+(?:a\s+)?projects?(?:\s+do)?")
_IN_THIS = re.compile(
	r"^\W*(?:please\s+)?(?:from\s+now\s+on,?\s+)?(?:in|for|during)\s+(?P<ref>(?:this|the|my|our)\s+(?:[^,\n]{1,60}?\s+)?project),?\s+"
	r"(?:from\s+now\s+on,?\s+)?(?P<what>.+)$", re.IGNORECASE | re.DOTALL)
_ADD_TO = re.compile(
	_LEAD + r"add\s+(?:this\s+|the\s+following\s+)?to\s+(?P<ref>[^\n]*?project)(?:'s)?\s+instructions\s*[:,]?\s+(?P<what>.+)$",
	re.IGNORECASE | re.DOTALL)
_CHANGE = r"(?:change|set|replace|update|make)"
_SET = re.compile(
	_LEAD + rf"(?:{_CHANGE}\s+(?:(?:the|my)\s+)?instructions\s+(?:of|for|in)\s+(?P<ref>[^\n]*?project)\s+(?:to|with)|"
	rf"{_CHANGE}\s+(?P<ref2>[^\n]*?project)(?:'s)?\s+instructions\s+(?:to|with)|"
	r"(?:the\s+|my\s+)?instructions\s+(?:for|of|in)\s+(?P<ref3>[^\n]*?project)\s*(?:are\b|is\b|:)|"
	r"(?P<ref4>(?:the\s+|this\s+|my\s+)?project)(?:'s)?\s+instructions\s*(?:are\b|:))\s*:?\s*(?P<what>.+)$", re.IGNORECASE | re.DOTALL)
_READ = _whole(
	r"what\s+(?:are|were)\s+(?:the\s+|my\s+)?instructions\s+(?:for|of|in)\s+(?P<ref>.*?project)|"
	r"what\s+are\s+(?P<ref2>.*?project)(?:'s)?\s+instructions|(?:read|say|show|tell)\s+(?:me\s+)?(?P<ref3>.*?project)(?:'s)?\s+instructions|"
	r"(?:read|say|show|tell)\s+(?:me\s+)?(?:the\s+|my\s+)?instructions\s+(?:for|of|in)\s+(?P<ref4>.*?project)|"
	r"what\s+did\s+i\s+(?:tell|ask)\s+you\s+to\s+do\s+(?:in|for)\s+(?P<ref5>.*?project)")
_CLEAR = _whole(
	r"(?:delete|remove|clear|forget|erase|drop)\s+(?:(?:all\s+)?(?:of\s+)?(?:the\s+|my\s+)?instructions\s+(?:from|of|for|in)\s+"
	r"(?P<ref>.*?project)|(?P<ref2>.*?project)(?:'s)?\s+instructions)")
_ADD = _whole(r"(?:add|put|include)\s+(?P<what>.+?)\s+(?:to|in|into|inside)\s+" + _REF)
_REMOVE = _whole(r"(?:remove|take|delete|drop|get\s+rid\s+of)\s+(?P<what>.+?)\s+(?:out\s+of|from|in|of)\s+" + _REF)
_NOUNS = r"(?:files?|documents?|folders?)(?:\s+and\s+(?:files|folders))?"
_FILES_OF = _whole(
	rf"(?:which|what|how\s+many)\s+{_NOUNS}\s+(?:are\s+(?:in|part\s+of)|belong\s+to|do(?:es)?)\s+{_REF}(?:\s+have)?|"
	rf"(?:list|show(?:\s+me)?|read|tell\s+me|name)\s+(?:all\s+)?(?:the\s+)?{_NOUNS}\s+(?:of|in|for)\s+{_REF2}|what(?:'s|\s+is)\s+in\s+{_REF3}")
_CHATS_OF = _whole(
	rf"(?:which|what|how\s+many)\s+(?:saved\s+)?chats\s+(?:are\s+(?:in|part\s+of)|belong\s+to|does)\s+{_REF}(?:\s+have)?|"
	rf"(?:list|show(?:\s+me)?|open|read)\s+(?:all\s+)?(?:the\s+)?(?:saved\s+)?chats\s+(?:of|in|for|from)\s+{_REF2}")
_PROJECT = r".*?\bproject\b(?:\s+(?:called|named)\s+.+?)?"
_RENAME = _whole(
	rf"rename\s+(?P<ref>{_PROJECT})\s+(?:to|as)\s+(?P<what>.+?)|change\s+the\s+name\s+of\s+(?P<ref2>{_PROJECT})\s+to\s+(?P<what2>.+?)|"
	# "Call the project manager" renames nothing: it is this project, or the words say that it had another name.
	r"call\s+(?P<ref3>this\s+project)\s+(?P<what3>.+?)(?:\s+(?:instead|from\s+now\s+on))?|"
	r"call\s+(?P<ref4>.*?\bproject)\s+(?P<what4>.+?)\s+(?:instead|from\s+now\s+on)")
_DELETE = _whole(r"(?:delete|remove|erase|throw\s+away|get\s+rid\s+of)\s+" + _REF)

# "In this project, ...": a standing instruction, never one thing to do now or something said about it: words that make it
# standing anywhere in it, or a beginning that says how answers are to be.
_STANDING = re.compile(
	r"\b(?:always|never|from\s+now\s+on|every\s+(?:time|answer|message|reply)|each\s+(?:time|answer|message)|"
	r"when(?:ever)?\s+i\s+(?:ask|say|write)|whenever)\b", re.IGNORECASE)
_HOW = re.compile(
	r"^(?:please\s+)?(?:always|never|only|do\s+not|don'?t|call\s+me|address\s+me|keep|use|answer|reply|respond|speak|talk|be|act|"
	r"you\s+are|you're|treat|assume|avoid|stick|pretend|remember\s+that|leave\s+out)\b", re.IGNORECASE)
_THESE = re.compile(
	r"^(?:(?:this|these|it|them|that|those)(?:\s+(?:files?|documents?|attachments?|ones?))?|"
	r"(?:the|my|all(?:\s+(?:of\s+)?the)?)\s+attached\s+(?:files?|documents?|ones?)|the\s+attachments?|everything\s+attached|"
	r"(?:the\s+)?files?)$", re.IGNORECASE)
_ALL_IN = re.compile(r"^(?:everything|all\s+(?:the\s+)?(?:files|documents))\s+(?:in|from)\s+(?P<folder>.+)$", re.IGNORECASE)
# What is no file: a part of a document, or something to write.
_NO_FILE = re.compile(
	r"^(?:an?|some|another|more|one)\s+|^up\s+|\b(?:paragraph|sentence|section|chapter|heading|line|slide|row|column|instructions?|"
	r"notes?\s+(?:about|on))\b", re.IGNORECASE)


def _group(found, *names):
	return next((found.group(name) for name in names if name in found.re.groupindex and found.group(name)), "")


def wish(message, names=(), current=""):
	"""What the user's own message asks of projects, or None. The whole message must ask for exactly that, and it must speak
	of a project. names: the projects there are; current: the open one's name."""
	raw = str(message or "").replace("’", "'").strip()
	text = _clean(raw)
	if not re.search(r"\bprojects?\b", text, re.IGNORECASE):
		return None
	if goose.wish(text) is not None or re.match(r"(?:please\s+)?(?:forget|remove|delete|take)\b[^.]{0,40}\bhints?\b(?!\.)", text, re.IGNORECASE):
		# A coding project, or one that is for Goose, is no project of the chat's (claw/goose.py), and neither is a hint for Goose (claw/goosehints.py).
		return None

	def instructions(kind, found, *refs):
		name = _named(_group(found, *refs), names)
		what = found.group("what").strip() if "what" in found.re.groupindex else ""
		return Wish(kind, name, what) if name is not None and (what or kind in (READ_INSTRUCTIONS, CLEAR_INSTRUCTIONS)) else None

	# Instructions may run over several lines; every other wish is one line.
	found = _ADD_TO.match(raw)
	if found:
		return instructions(ADD_INSTRUCTIONS, found, "ref")
	if not text.endswith("?"):
		found = _SET.match(raw)
		got = instructions(SET_INSTRUCTIONS, found, "ref", "ref2", "ref3", "ref4") if found else None
		if got is not None:
			return got
		found = _IN_THIS.match(raw)
		if found:
			what, name = found.group("what").strip(), _named(found.group("ref"), names)
			standing = _STANDING.search(raw) or _HOW.match(what)
			return Wish(ADD_INSTRUCTIONS, name, what) if standing and name is not None else None
	if "\n" in raw:
		return None
	for pattern, kind in ((_READ, READ_INSTRUCTIONS), (_CLEAR, CLEAR_INSTRUCTIONS)):
		found = pattern.match(text)
		got = instructions(kind, found, "ref", "ref2", "ref3", "ref4", "ref5") if found else None
		if got is not None:
			return got
	for pattern, kind in ((_LIST, LIST), (_WHICH, WHICH), (_ABOUT, ABOUT), (_CLOSE_DONE, CLOSE)):
		if pattern.match(text):
			return Wish(kind)
	found = _NEW.match(text)
	if found:
		rest = found.group("rest")
		if re.match(_TAIL, rest, re.IGNORECASE):
			return Wish(NEW)
		named = _NEW_NAME.match(rest)
		if named and _bare(named.group("name")):
			return Wish(NEW, _bare(named.group("name")))
	found = _RENAME.match(text)
	if found:
		name, what = _named(_group(found, "ref", "ref2", "ref3", "ref4"), names), _bare(
			_group(found, "what", "what2", "what3", "what4"))
		return Wish(RENAME, name, what) if name is not None and what else None
	for pattern, kind in ((_CHATS_OF, CHATS_OF), (_FILES_OF, FILES)):
		found = pattern.match(text)
		if found:
			name = _named(_group(found, "ref", "ref2", "ref3"), names)
			return Wish(kind, name) if name is not None else None
	for pattern, kind in ((_ADD, ADD_FILES), (_REMOVE, REMOVE_FILES)):
		found = pattern.match(text)
		if found:
			name, what = _named(found.group("ref"), names), found.group("what").strip(" \"'")
			folder = _ALL_IN.match(what)
			if folder:
				what = folder.group("folder")
			if name is None or _NO_FILE.search(what):
				continue
			return Wish(kind, name, "" if _THESE.match(what) else what)
	for pattern, kind, loose in ((_OPEN, OPEN, True), (_CLOSE, CLOSE, False), (_DELETE, DELETE, True)):
		found = pattern.match(text)
		name = _named(found.group("ref"), names, loose) if found else None
		if name is not None:
			return Wish(kind, name)
	return None


# --- The projects as files ---

def slug(name):
	"""A folder's name made from a project's: letters, digits and dashes."""
	words = re.findall(r"[^\W_]+", str(name or ""), re.UNICODE)
	return ("-".join(words)[:MAX_NAME].strip("-").lower()) or "project"


def _samePath(first, second):
	return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))


class Project:
	"""A project: its folder, name, the user's instructions, the paths of its files and folders, and the day it was made."""

	def __init__(self, folder, name, instructions="", files=(), made=""):
		self.folder, self.name, self.instructions, self.files, self.made = folder, name, instructions, list(files), made

	@property
	def path(self):
		return os.path.join(self.folder, FILE)

	@property
	def chats(self):
		return os.path.join(self.folder, CHATS)

	def text(self):
		lines = [HEAD + self.name, "", ABOUT_FILE, "", _MADE + self.made, "", _INSTRUCTIONS, ""]
		if self.instructions.strip():
			lines += [_guarded(self.instructions.strip()), ""]
		lines += [_FILES, ""] + [f"- {path}" for path in self.files]
		return "\n".join(lines).rstrip() + "\n"

	def has(self, path):
		return any(_samePath(one, path) for one in self.files)


def _guarded(text):
	"""The user's instructions as the file holds them: a line of theirs that is a heading of the file's own gets a space
	before it, so that reading the file back does not end the instructions there."""
	return "\n".join(" " + line if line.rstrip() in (_INSTRUCTIONS, _FILES) else line for line in text.splitlines())


def parse(content, folder=""):
	"""A project from its file's text; a file the user changed is read as it is."""
	name, made, part, instructions, files = "", "", "", [], []
	for line in str(content or "").lstrip("\ufeff").splitlines():
		if line.rstrip() == _INSTRUCTIONS and not part:
			part = _INSTRUCTIONS
		elif line.rstrip() == _FILES and part != _FILES:
			part = _FILES
		elif part == _INSTRUCTIONS:
			instructions.append(line)
		elif part == _FILES:
			if line.strip().startswith("- "):
				path = line.strip()[2:].strip().strip('"')
				if os.path.isabs(path) and not any(_samePath(path, one) for one in files):
					files.append(path)
		elif line.startswith(HEAD) and not name:
			name = line[len(HEAD):].strip()
		elif line.startswith(_MADE) and not made:
			made = line[len(_MADE):].strip()
	return Project(folder, name or os.path.basename(folder), "\n".join(instructions).strip(), files, made)


class Store:
	"""The projects in a folder of VisionClaw's data. A change is written whole (claw/safewrite.py) and read back: OSError or
	ValueError where that fails."""

	def __init__(self, folder):
		self.folder = folder

	def list(self):
		"""Every project, by name."""
		try:
			names = os.listdir(self.folder)
		except OSError:
			return []
		found = [self.load(os.path.join(self.folder, name)) for name in names]
		return sorted((one for one in found if one is not None), key=lambda one: one.name.casefold())

	def load(self, folder):
		try:
			with open(os.path.join(folder, FILE), encoding="utf-8", errors="replace") as f:
				return parse(f.read(), folder)
		except OSError:
			return None

	def names(self):
		return [one.name for one in self.list()]

	def named(self, name):
		"""The project of that name, or None."""
		projects = self.list()
		found = known(name, [one.name for one in projects])
		return next((one for one in projects if one.name == found), None) if found else None

	def _free(self, name):
		base = os.path.join(self.folder, slug(name))
		path, number = base, 2
		while os.path.exists(path):
			path, number = f"{base}-{number}", number + 1
		return path

	def checkedName(self, name, but=None):
		"""A name as it can be used; ValueError with the sentence where it cannot. but: the project being renamed."""
		name = _clean(name).strip(" \"'")
		if not _key(name):
			raise ValueError(NAME_NEEDED)
		if len(name) > MAX_NAME:
			raise ValueError(f"A project's name has at most {MAX_NAME} characters.")
		there = next((one for one in self.list() if _key(one.name) == _key(name) and (but is None or not _samePath(one.folder, but.folder))), None)
		if there is not None:
			raise ValueError(f"There is a project called {there.name} already.")
		return name

	def create(self, name, today=None):
		"""Make a project; ValueError with the sentence where the name cannot be used."""
		name = self.checkedName(name)
		project = Project(self._free(name), name, made=str(today or datetime.date.today()))
		os.makedirs(project.folder)
		self.save(project)
		return project

	def save(self, project):
		content = project.text()
		safewrite.writeText(project.path, content, encoding="utf-8", newline="\n")
		with open(project.path, encoding="utf-8") as f:
			if f.read() != content:
				raise ValueError("The project's file could not be read back as it was written.")

	def rename(self, project, name):
		"""Give a project another name, in its file and its folder's name."""
		project.name = self.checkedName(name, project)
		self.save(project)
		if slug(project.name) != os.path.basename(project.folder).lower():
			target = self._free(project.name)
			try:
				os.rename(project.folder, target)
				project.folder = target
			except OSError:
				# A file of it is open somewhere: the folder keeps its older name, and the project has its new one.
				pass


# --- Its files ---

class Listing:
	"""A project's files as they are on the disk now: files (the paths to read, in order), gone (on the list and not there),
	more (how many are over the limit), sounds (recordings, never transcribed by themselves), left (how many files of its
	folders VisionClaw does not read)."""

	def __init__(self):
		self.files, self.gone, self.more, self.sounds, self.left = [], [], 0, [], 0


def listing(project, limit=MAX_FILES):
	from . import chatfolder, chatsound
	found = Listing()
	for path in project.files:
		if os.path.isdir(path):
			inside = chatfolder.listFiles(path)
			paths = inside.readable
			found.more += inside.more
			sounds = [name for name, _why in inside.skipped if chatsound.isSound(name)]
			found.left += len(inside.skipped) - len(sounds)
			paths = paths + [os.path.join(path, name) for name in sounds]
		elif os.path.isfile(path):
			paths = [path]
		else:
			found.gone.append(path)
			continue
		for one in paths:
			if any(_samePath(one, other) for other in found.files + found.sounds):
				continue
			if chatsound.isSound(one):
				found.sounds.append(one)
			elif len(found.files) >= limit:
				found.more += 1
			else:
				found.files.append(one)
	return found


_OWN_FOLDER = re.compile(
	r"^(?:(?:the|my|our)\s+)?(?P<own>desktop|documents|downloads|pictures|photos|music|videos)(?:\s+(?:folder|directory))?$", re.IGNORECASE)
_NAMED_FOLDER = re.compile(
	r"^(?:(?:the|my|our)\s+)?(?:folder|directory)\s+(?:(?:called|named)\s+)?(?P<name>.+)$", re.IGNORECASE)


def folderWords(words):
	"""(the user's own folder the words are, as "documents", or "", the name of a folder they give, as "the folder Tax", or "")."""
	words = _clean(words).strip(" \"'")
	found = _OWN_FOLDER.match(words)
	if found:
		return {"photos": "pictures"}.get(found.group("own").lower(), found.group("own").lower()), ""
	found = _NAMED_FOLDER.match(words)
	return "", found.group("name").strip(" \"'") if found else ""


def inProject(project, words):
	"""The files and folders of a project the user's words name: those whose whole name is said, else those that have all of
	its telling words."""
	low = _clean(words).lower()
	exact = [path for path in project.files if os.path.basename(path.rstrip("\\/")).lower() in low]
	if exact:
		return exact
	asked = set(re.findall(r"[^\W_]+", low)) - {
		"the", "a", "an", "my", "our", "file", "files", "folder", "document", "documents", "this", "that", "attached"}
	return [path for path in project.files
		if asked and asked <= set(re.findall(r"[^\W_]+", os.path.basename(path.rstrip("\\/")).lower()))]


# --- What the model is told ---

def forPrompt(project):
	"""The user's standing instructions for the open project, for the end of the chat's system prompt; "" where there are
	none. They are the user's own words, as typed or as the user wrote them in the project's file."""
	if project is None or not project.instructions.strip():
		return ""
	return (f"What the user wants of every answer in this chat, which belongs to their project \"{project.name}\", in their own "
		f"words:\n{given(project.instructions)}")


def given(instructions):
	"""The instructions the model is given: all of them, or, over MAX_INSTRUCTIONS, their whole sentences up to it, which is
	said (tooLong)."""
	text = instructions.strip()
	if len(text) <= MAX_INSTRUCTIONS:
		return text
	part = text[:MAX_INSTRUCTIONS]
	end = max(part.rfind("\n"), part.rfind(". ") + 1, part.rfind("! ") + 1, part.rfind("? ") + 1)
	return part[:end if end > 0 else MAX_INSTRUCTIONS].strip()


# --- What is said ---

WHAT = (
	"A project is a named group in this chat: your files, your instructions for every answer, and the chats you save in it. Say "
	"\"start a project called Garden\", then \"add this file to the project\" and \"in this project, always answer briefly\". "
	"\"Open my garden project\" brings it back with its files, and \"close the project\" leaves it. Your files stay where they "
	"are; VisionClaw keeps only their names and places, in the folder projects of its data.")
NAME_NEEDED = "A project needs a name. Say, for example, \"start a project called Garden\"."
NONE_OPEN = "No project is open. Say \"what projects do I have?\" to hear them, or \"start a project called\" and a name."
NO_PROJECTS = "You have no projects yet. Say, for example, \"start a project called Garden\"."
NO_ATTACHED = (
	"No file is attached that could be added. Attach it first, with Control+O, or say its name, as in \"add report.docx to the "
	"project\".")
NOT_DELETED = "All right, the project was not deleted."
STAYS = "This stays in the project when the private chat ends."
WORDS_ONLY = "They change how answers are worded; they never start anything by themselves."
TOO_LONG = f"They are longer than {MAX_INSTRUCTIONS} characters, so the model is given only the beginning."


def _count(number, one, many=None):
	return f"{number} {one if number == 1 else many or one + 's'}"


def _joined(names):
	names = list(names)
	return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def _base(path):
	return os.path.basename(path.rstrip("\\/")) or path


def nameOf(path):
	"""How a file or folder of a project is said: its name, "the folder Contracts" for a folder."""
	return f"the folder {_base(path)}" if os.path.isdir(path) else _base(path)


def _where(path):
	return f"{nameOf(path)}, in {os.path.dirname(path.rstrip(chr(92) + '/'))}" + ("" if os.path.exists(path) else ", not found there now")


def _long(project):
	return len(project.instructions.strip()) > MAX_INSTRUCTIONS


def noSuch(name, names):
	text = f"There is no project called {name}."
	return f"{text} Your {'project is' if len(names) == 1 else 'projects are'} {_joined(names)}." if names else f"{text} {NO_PROJECTS}"


def madeText(project, attached=0):
	text = f"Made the project {project.name}, and this chat belongs to it."
	if attached:
		text += (f" The {_count(attached, 'file')} attached to this chat {'is' if attached == 1 else 'are'} not in it yet: say \"add "
			f"{'this file' if attached == 1 else 'these files'} to the project\".")
	else:
		text += " To add a file, say \"add\", its name and \"to the project\"."
	return text + " To give it instructions, say \"in this project, always\" and what you want of every answer."


def openText(project, found, attached, problems=(), chats=0):
	"""Said once a project is open and its files are read. found: its Listing; attached: how many files were attached;
	problems: the sentences of those that were not; chats: how many chats are saved in it."""
	parts = [f"The project {project.name} is open."]
	if not project.files:
		parts.append("It has no files yet.")
	elif attached:
		names = f": {_joined([_base(path) for path in found.files])}" if attached == len(found.files) else ""
		parts.append(f"{_count(attached, 'file is', 'files are')} attached{names}.")
	elif not found.gone and not problems and not found.sounds:
		parts.append("VisionClaw can read nothing in its folder." if len(project.files) == 1 else "VisionClaw can read none of its files.")
	parts += [problem for problem in problems if problem]
	if found.gone:
		one = len(found.gone) == 1
		parts.append(f"Not found where {'it was' if one else 'they were'}: {_joined([_base(path) for path in found.gone])}. The project still "
			f"lists {'it' if one else 'them'}.")
	if found.more:
		parts.append(f"{_count(found.more, 'more file is', 'more files are')} not read: a project's chat reads at most {MAX_FILES} files at once.")
	if found.sounds:
		one = len(found.sounds) == 1
		parts.append(f"{_joined([_base(path) for path in found.sounds])} {'is a recording' if one else 'are recordings'}: attach "
			f"{'it' if one else 'one'} with Control+O to have it transcribed.")
	if project.instructions.strip():
		parts.append("Your instructions for it hold." + (f" {TOO_LONG}" if _long(project) else ""))
	if chats:
		parts.append(f"{_count(chats, 'chat is', 'chats are')} saved in it; Control+L shows {'it' if chats == 1 else 'them'}.")
	return " ".join(parts)


def closedText(name):
	return f"The project {name} is closed. New chat."


def listText(projects, current=None):
	if not projects:
		return NO_PROJECTS
	names = [one.name + (", which is open" if current is not None and _samePath(one.folder, current.folder) else "") for one in projects]
	return f"You have {_count(len(names), 'project')}: {'; '.join(names)}. The Projects button, Alt+J, shows what is in each."


def whichText(project):
	return f"The project {project.name} is open." if project is not None else NONE_OPEN


def filesText(project):
	if not project.files:
		return f"The project {project.name} has no files yet. To add one, say \"add\", its name and \"to the project\"."
	return f"In the project {project.name}: {'; '.join(_where(path) for path in project.files)}."


def chatsText(project, saved):
	"""saved: chatstore.Saved of the project's chats."""
	if not saved:
		return f"No chat is saved in the project {project.name} yet."
	return f"{_count(len(saved), 'chat is', 'chats are')} saved in the project {project.name}: {'; '.join(one.title for one in saved)}."


def instructionsText(project):
	if not project.instructions.strip():
		return (f"The project {project.name} has no instructions. To give it some, say \"in this project, always\" and what you want of "
			"every answer.")
	return f"Your instructions for the project {project.name}: {project.instructions.strip()}" + (f"\n{TOO_LONG}" if _long(project) else "")


def instructedText(project, added):
	return (f"{'Added to' if added else 'These are now'} your instructions for the project {project.name}. {WORDS_ONLY}"
		+ (f" {TOO_LONG}" if _long(project) else ""))


def clearedText(project):
	return f"The project {project.name} has no instructions now."


def addedText(project, added, there=()):
	parts = []
	if added:
		one = len(added) == 1
		parts.append(f"Added {_joined([nameOf(path) for path in added])} to the project {project.name}. {'It stays' if one else 'They stay'} where "
			f"{'it is' if one else 'they are'} on your computer.")
	if there:
		parts.append(f"{_joined([nameOf(path) for path in there])} {'was' if len(there) == 1 else 'were'} in it already.")
	return " ".join(parts) or NO_ATTACHED


def removedText(project, paths):
	return (f"Took {_joined([nameOf(path) for path in paths])} out of the project {project.name}. {'It is' if len(paths) == 1 else 'They are'} "
		"not changed on your computer.")


def notInText(project, words):
	if not project.files:
		return filesText(project)
	if words:
		return f"Nothing in the project {project.name} is called {words}. In it: {_joined([nameOf(path) for path in project.files])}."
	return f"Say which one to take out of the project {project.name}: {_joined([nameOf(path) for path in project.files])}."


def renamedText(old, project):
	return f"The project {old} is now called {project.name}."


def deleteQuestion(project, chats):
	what = f" and its {_count(chats, 'saved chat')}" if chats else ""
	return (f"Delete the project {project.name}{what}? Its instructions and its list of files go with it, to the Recycle Bin, from where "
		"they can be brought back. Your files themselves are not touched.")


def deletedText(name):
	return f"The project {name} is deleted. It is in the Recycle Bin, and your files are where they were."


def detailText(project, chats=()):
	"""What the Projects window shows of a project, line by line. chats: chatstore.Saved."""
	lines = [f"Project: {project.name}", f"Made: {project.made or 'not known'}", "", "Instructions:",
		project.instructions.strip() or "None.", "", f"Files and folders ({len(project.files)}):"]
	lines += [_where(path) for path in project.files] or ["None."]
	lines += ["", f"Saved chats ({len(chats)}):"] + ([one.label() for one in chats] or ["None."])
	return "\n".join(lines)
