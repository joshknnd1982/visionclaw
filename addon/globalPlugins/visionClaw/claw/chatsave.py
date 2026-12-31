# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an answer of the VisionClaw chat saved as a new file, as plain logic (Phase 7a of docs/PLAN-chatbot.md).
# "Save that as a Word document in Documents" is read by plain code from the user's own message alone (wish): the kind of
# file, its name and the folder; never from a line of the answer, an attached file or a web page, so nothing written
# there can make VisionClaw save anything. What is meant is the chat's last answer (source), or its tables where the words
# say so (blocksFor). The file is made by claw/documents/write.py, only in the user's own folders (insideOwn, and on NVDA's
# side computertools.insideOwn), never over a file that is there (write.freePath adds a number, and the question says
# so), and read back with Phase 2a's reader before it is said to be saved (readBack). The window offers to open it
# ("open it", openWish). No model is asked for any of it; the sentences are plain code's. No NVDA imports.

import hashlib
import os
import re

from . import chat as chatModule
from . import documents, host
from .documents import model, write

# --- What the user is told ---

QUESTION = 'Save {what} as {kind}, "{file}", in {place}?'
YES, NO = "Yes, save it", "No"
KIND_QUESTION = "Save it as which kind of file?"
NUMBER_NOTE = 'A file called "{taken}" is there already, so this one is called "{file}"; nothing is written over.'
FOLDER_NOTE = "No folder was named, so it goes in Documents."
SAVED = 'Saved {what} as {kind}, "{file}", in {place}.'
SAME = "It reads back the same{counts}."
DIFFERENT = "It was saved, but reading it back found {what}: {said}"
UNREAD = "It was saved, but VisionClaw could not read it back: {reason}"
OPEN_OFFER = 'Say "open it" to open it.'
UNDO_NOTE = 'Saying "undo that" moves it to the Recycle Bin.'
STOPPED_NOTE = "That answer was stopped before it was finished, so what it had written is what was saved."
NOT_SAVED = "All right, nothing was saved."
NO_ANSWER = "There is no answer in this chat to save yet."
NO_TABLE = "The last answer has no table to save. Nothing was saved."
NOTHING = "The last answer has nothing in it to save. Nothing was saved."
NO_FOLDERS = "VisionClaw could not find your own folders, so nothing was saved."
ONLY_OWN = ("VisionClaw saves only in your own folders: Desktop, Documents, Downloads, Pictures, Music and Videos, and the "
	"folders inside them. Nothing was saved.")
NO_SUCH_FOLDER = 'No folder called "{name}" was found in your own folders. Nothing was saved.'
NO_PATH = 'There is no folder "{path}". Nothing was saved.'
WHICH_FOLDER = 'Several folders are called "{name}". Which one?'
NONE_OF_THESE = "None of these"
NOT_WRITTEN = "It could not be saved: {reason}"
CANNOT = "VisionClaw cannot make a {kind} file."
MAKES = ("It makes a Word document, a LibreOffice Writer document, a text file, a Markdown file, a web page, an Excel "
	"workbook, a LibreOffice Calc spreadsheet, a CSV file, a PowerPoint presentation and a LibreOffice Impress "
	"presentation. Nothing was saved.")
OPENING = 'Opening "{file}".'
NOT_OPENED = 'Windows did not open "{file}": {reason}'
GONE = '"{file}" is no longer in {place}.'
NO_OPENER = "VisionClaw cannot open files from here. The file is in {place}."
# A name where nothing else gives one.
DEFAULT_NAME = "VisionClaw answer"

# What the model is told a turn of saving or opening was, in later turns; every one begins with one of these, so that the
# next "save that" passes over it (source).
# The notes of turns that only speak of the chat's answers: "are you sure?" (idea 17) and what can be asked (idea 16). Right
# after one, "save that" and "put that in my email" mean the answer before it.
ABOUT = ("(VisionClaw looked its last answer up again", "(VisionClaw said, about what can be asked")
_NOTES = ("(VisionClaw saved", "(VisionClaw did not save", "(VisionClaw opened", "(VisionClaw did not open") + ABOUT


def forModelText(what, kind, file, place):
	return f'(VisionClaw saved {what} before this as a {kind}, "{file}", in {place}. The user asked for it.)'


def notSavedText(reason):
	return f"(VisionClaw did not save anything: {reason})"


def openedText(file, place):
	return f'(VisionClaw opened the file it had saved, "{file}", in {place}, as the user asked.)'


# --- What the words ask ---

# The kinds VisionClaw makes, as people name them; the longest first, so that "LibreOffice Writer document" is not read as
# "document". Each a regular expression without groups.
_KIND_WORDS = (
	(".odt", r"libre\s*office\s+writer(?:\s+(?:document|doc|file|format))?|writer\s+(?:document|file|format)"
		r"|libre\s*office\s+(?:text\s+)?(?:document|doc)|open\s*document\s+text(?:\s+(?:document|file|format))?"
		r"|\.?odt(?:\s+(?:file|format))?"),
	(".ods", r"libre\s*office\s+calc(?:\s+(?:spreadsheet|workbook|sheet|file|format))?|calc\s+(?:spreadsheet|workbook|sheet|file|format)"
		r"|libre\s*office\s+(?:spreadsheet|workbook)|open\s*document\s+spreadsheet(?:\s+(?:file|format))?|\.?ods(?:\s+(?:file|format))?"),
	(".odp", r"libre\s*office\s+impress(?:\s+(?:presentation|slides|slide\s*show|file|format))?"
		r"|impress\s+(?:presentation|slides|slide\s*show|file|format)|libre\s*office\s+(?:presentation|slides|slide\s*show)"
		r"|open\s*document\s+presentation(?:\s+(?:file|format))?|\.?odp(?:\s+(?:file|format))?"),
	(".docx", r"(?:microsoft\s+|ms\s+)?word(?:\s+(?:document|doc|file|format))?|\.?docx(?:\s+(?:file|format))?"),
	(".xlsx", r"(?:microsoft\s+|ms\s+)?excel(?:\s+(?:workbook|spreadsheet|sheet|file|format))?|\.?xlsx(?:\s+(?:file|format))?"),
	(".pptx", r"(?:microsoft\s+|ms\s+)?power\s*point(?:\s+(?:presentation|slides|slide\s*show|deck|file|format))?"
		r"|\.?pptx(?:\s+(?:file|format))?"),
	(".md", r"markdown(?:\s+(?:file|document|format))?|md\s+file|\.md(?:\s+file)?"),
	(".html", r"web\s*page|\.?html?(?:\s+(?:file|page|document|format))?"),
	(".csv", r"\.?csv(?:\s+(?:file|format))?|comma[\s-]+separated(?:\s+values)?(?:\s+file)?"),
	(".txt", r"(?:plain\s+)?text(?:\s+(?:file|document|format))?|\.?txt(?:\s+file)?|notepad\s+(?:file|document)"),
)
TEXTS = (".docx", ".odt", ".txt", ".md", ".html")
SHEETS = (".xlsx", ".ods", ".csv")
SLIDES = (".pptx", ".odp")
# Words that name a family of kinds, and which kinds they leave to choose among.
_FAMILIES = (
	(SHEETS, r"spreadsheet|workbook|sheet"),
	(SLIDES, r"presentation|slides|slide\s*show|slide\s*deck|deck"),
	(TEXTS, r"document|doc"),
	(tuple(write.ENDINGS), r"file"),
)
# Kinds VisionClaw does not make, by the name the user is told.
_UNMADE = (
	("PDF", r"pdf(?:\s+(?:file|document|format))?"),
	("RTF", r"rtf(?:\s+(?:file|format))?|rich\s+text(?:\s+format)?(?:\s+file)?"),
	("EPUB", r"e-?pub(?:\s+(?:file|book))?|e-?book"),
	("picture", r"(?:picture|image|photo|png|jpe?g)(?:\s+file)?"),
	("sound", r"(?:audio|sound|mp3|wav)(?:\s+file)?"),
)
# The endings a name written out with its ending may have, and what each is.
_NAME_ENDINGS = {
	".docx": ".docx", ".odt": ".odt", ".txt": ".txt", ".md": ".md", ".markdown": ".md", ".html": ".html", ".htm": ".html",
	".xlsx": ".xlsx", ".ods": ".ods", ".csv": ".csv", ".pptx": ".pptx", ".odp": ".odp",
	".pdf": "PDF", ".rtf": "RTF", ".epub": "EPUB", ".doc": "DOC", ".xls": "XLS", ".ppt": "PPT"}

# The user's own folders, as Windows names them (computer.FOLDERS), and the words for each after "in", "to" or "on".
_OWN_FOLDERS = (
	("desktop", r"desktop"),
	("documents", r"documents(?:\s+folder)?|document\s+folder"),
	("downloads", r"downloads?(?:\s+folder)?"),
	("pictures", r"(?:pictures|photos)(?:\s+folder)?"),
	("music", r"music(?:\s+folder)?"),
	("videos", r"videos(?:\s+folder)?"),
)
# What the answer is called. An answer said as itself is enough ("save the last answer"); "that", "it" and the other names
# need a kind, a folder, a name or the word file with them ("save that" alone may be the window in front).
_ANSWER_NOUNS = r"answer|reply|response|table|tables"
_OTHER_NOUNS = (r"list|poem|story|summary|letter|e-?mail|recipe|plan|essay|notes|outline|results|translation|article|"
	r"speech|song|lyrics|schedule|itinerary|draft|explanation|steps|instructions|limerick|haiku|text")
# The longer forms first: "that table" is not "that" followed by "table".
_OBJECT = (rf"(?P<object>(?:a\s+)?copy\s+of\s+(?:that|this|it|(?:the|your)\s+(?:last\s+)?(?:{_ANSWER_NOUNS}))"
	rf"|(?:the|your|that|this)\s+(?:(?:last|latest|previous|whole)\s+)?(?:{_ANSWER_NOUNS}|{_OTHER_NOUNS})"
	rf"|what\s+you\s+(?:just\s+)?(?:wrote|said|gave\s+me|made)|that|this|it)")
_POLITE = r"(?:(?:please|ok(?:ay)?|now|so|and|also|then|hey|alright|all\s+right|right|great|thanks|thank\s+you)[,\s]+)*"
_ASKING = r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?"
_VERB = r"(?P<verb>save|write|put|export|store|keep|copy|turn|make|convert)"
_FIRST = re.compile(rf"^{_POLITE}{_ASKING}{_POLITE}{_VERB}\s+{_OBJECT}\b(?:\s+(?:out|down)(?=\s))?(?P<rest>.*)$", re.IGNORECASE)
_KINDS_ALL = "|".join(f"(?:{words})" for _ending, words in _KIND_WORDS) + "|" + "|".join(
	f"(?:{words})" for _kinds, words in _FAMILIES) + "|" + "|".join(f"(?:{words})" for _name, words in _UNMADE)
_MADE_OF = re.compile(
	rf"^{_POLITE}{_ASKING}{_POLITE}(?:make|create|write|produce|generate|give\s+me)\s+(?:me\s+)?(?:a|an)\s+(?:new\s+)?"
	rf"(?P<kind>(?:{_KINDS_ALL}))\s+(?:of|from|out\s+of|with|containing)\s+{_OBJECT}\b(?P<rest>.*)$", re.IGNORECASE)
_END = re.compile(r"[\s,]*(?:(?:too|as\s+well|also|please|now|for\s+me|thanks|thank\s+you)[\s,]*)*[.!?]*\s*$", re.IGNORECASE)
_PATH = r"\"?[A-Za-z]:\\[^\"<>|?*]*?\"?"
if host.LINUX:
	_PATH = rf"\"?{host.PLACE}[^\"<>|?*]*?\"?"


class Save:
	"""What a message asks to be saved. ending: the kind (".docx"), "" where the words do not say it; choices: the kinds
	the user chooses among then. unsupported: a kind VisionClaw does not make, by its name ("PDF"). name: the file's name,
	without its ending, as the user said it ("" for none). folder: one of the user's own folders by its key ("documents"),
	"" for none said. inside: the name of a folder inside them ("Taxes"). path: a folder written out. table: only the
	tables of the answer."""

	__slots__ = ("ending", "choices", "unsupported", "name", "folder", "inside", "path", "table", "words")

	def __init__(self):
		self.ending, self.choices, self.unsupported = "", (), ""
		self.name, self.folder, self.inside, self.path = "", "", "", ""
		self.table = False
		self.words = ""

	def __repr__(self):
		return (f"Save(ending={self.ending!r}, choices={self.choices}, unsupported={self.unsupported!r}, name={self.name!r}, "
			f"folder={self.folder!r}, inside={self.inside!r}, path={self.path!r}, table={self.table})")


def _kindOf(words):
	"""(ending, choices, unsupported) of a kind's words, or None where they name no kind."""
	words = " ".join(words.split()).lower().strip()
	for ending, pattern in _KIND_WORDS:
		if re.fullmatch(pattern, words, re.IGNORECASE):
			return ending, (), ""
	for kinds, pattern in _FAMILIES:
		if re.fullmatch(pattern, words, re.IGNORECASE):
			return "", tuple(kinds), ""
	for name, pattern in _UNMADE:
		if re.fullmatch(pattern, words, re.IGNORECASE):
			return "", (), name
	return None


def _unquoted(text):
	text = text.strip()
	if len(text) >= 2 and text[0] in "\"'“‘" and text[-1] in "\"'”’":
		return text[1:-1].strip()
	return text


# The parts that may follow the answer's name, each tried at the start of what is left.
_KIND_PART = re.compile(
	rf"^(?:as|in|into|to|in\s+to|using)\s+(?:(?:a|an|the)\s+)?(?:new\s+)?(?P<kind>{_KINDS_ALL})\b(?:\s+format)?",
	re.IGNORECASE)
_KIND_BARE = re.compile(rf"^(?:(?:a|an)\s+)?(?:new\s+)?(?P<kind>{_KINDS_ALL})\b", re.IGNORECASE)
_OWN_PART = re.compile(
	r"^(?:in|into|to|on|onto|under)\s+(?:(?:my|the)\s+)?(?P<folder>"
	+ "|".join(f"(?:{words})" for _key, words in _OWN_FOLDERS) + r")\b", re.IGNORECASE)
_PATH_PART = re.compile(rf"^(?:in|into|to|under)\s+(?:the\s+folder\s+)?(?P<path>{_PATH})(?=\s+(?:as|called|named)\s|\s*$)",
	re.IGNORECASE)
_NAME_START = re.compile(
	r"^(?:,\s*)?(?:and\s+)?(?:call(?:ed)?(?:\s+it)?|name(?:d)?(?:\s+it)?|titled?|with\s+the\s+(?:file\s+)?name"
	r"|under\s+the\s+(?:file\s+)?name)\s+",
	re.IGNORECASE)
_QUOTED_AS = re.compile(r"^(?:as|to)\s+(?P<name>\"[^\"]+\"|“[^”]+”)", re.IGNORECASE)
_ENDING_AS = re.compile(
	r"^(?:as|to|into)\s+(?!(?:a|an|the)\s+\.)(?P<name>[^\\/:*?\"<>|]*?[^\s\\/:*?\"<>|.])(?P<ending>\.[A-Za-z]{2,8})(?=\s|$)",
	re.IGNORECASE)
_INSIDE_PART = re.compile(
	r"^(?:in|into|to|under)\s+(?:(?:my|the|a)\s+)?(?:folder\s+(?:called|named)\s+(?P<a>\"[^\"]+\"|[\w'’ -]+?)"
	r"|(?P<b>[\w'’ -]+?)\s+folder)(?=\s|$)", re.IGNORECASE)


def _ownKey(words):
	words = " ".join(words.split()).lower()
	for key, pattern in _OWN_FOLDERS:
		if re.fullmatch(pattern, words, re.IGNORECASE):
			return key
	return ""


def _rest(text, found):
	"""Read what follows the answer's name, part by part; True where all of it was read."""
	text = text.strip(" ,")
	if not text:
		return True
	def tried(rest, **parts):
		# The rest read with these parts more; where all of it is read, what was read is kept.
		copy = _with(found, **parts)
		if _rest(rest, copy):
			_copy(copy, found)
			return True
		return False

	match = _KIND_PART.match(text)
	if match and found.ending == "" and not found.choices and not found.unsupported:
		kind = _kindOf(match.group("kind"))
		if kind is not None and tried(text[match.end():], kind=kind):
			return True
	match = _OWN_PART.match(text)
	if match and not found.folder and not found.path:
		key = _ownKey(match.group("folder"))
		if key and tried(text[match.end():], folder=key):
			return True
	match = _PATH_PART.match(text)
	if match and not found.folder and not found.path:
		written = _unquoted(match.group("path")).rstrip()
		path = written if re.fullmatch(r"[A-Za-z]:\\", written) else written.rstrip("/" if host.LINUX else "\\")
		if tried(text[match.end():], path=path):
			return True
	match = _QUOTED_AS.match(text)
	if match and not found.name:
		name = _unquoted(match.group("name"))
		if name and tried(text[match.end():], name=name):
			return True
	match = _ENDING_AS.match(text)
	if match and not found.name:
		ending = _NAME_ENDINGS.get(match.group("ending").lower())
		name = _unquoted(match.group("name"))
		if ending and name and _kindOf(name) is None and not found.ending and not found.unsupported:
			kind = (ending, (), "") if ending.startswith(".") else ("", (), ending)
			if tried(text[match.end():], name=name, kind=kind):
				return True
	match = _NAME_START.match(text)
	if match and not found.name:
		left = text[match.end():]
		quoted = re.match(r"^(\"[^\"]+\"|“[^”]+”)", left)
		ends = [quoted.end()] if quoted else [at.start() for at in re.finditer(r"\s", left)] + [len(left)]
		for end in ends:
			name = _unquoted(left[:end].strip(" ,"))
			if name and tried(left[end:], name=name):
				return True
	match = _INSIDE_PART.match(text)
	if match and not found.inside and not found.path:
		name = _unquoted(match.group("a") or match.group("b") or "").strip()
		if name and not _ownKey(name) and _kindOf(name) is None and tried(text[match.end():], inside=name):
			return True
	return False


def _with(found, **parts):
	"""A copy of what was found with some parts more, for trying the rest."""
	copy = Save()
	_copy(found, copy)
	for name, value in parts.items():
		if name == "kind":
			_set(copy, kind=value)
		else:
			setattr(copy, name, value)
	return copy


def _copy(source, target):
	for name in Save.__slots__:
		setattr(target, name, getattr(source, name))


def _set(found, kind):
	found.ending, found.choices, found.unsupported = kind


def wish(message):
	"""What the user's own message asks to be saved, as a Save, or None where it is not a request to save the chat's
	answer as a file. Kept narrow: the whole message is the request, a question about saving and a statement are none, and
	the chat itself ("save this chat"), a document or file in front ("save the document", Phase 6 and 7b), and anything
	more ("... and email it to Bob") are none."""
	words = " ".join(str(message or "").split())
	if not words or "\n" in str(message or "").strip():
		return None
	words = _END.sub("", words).strip()
	asking = re.match(rf"^{_POLITE}(?:can|could|would|will)\s+you\b", words, re.IGNORECASE)
	if str(message).strip().endswith("?") and not asking:
		return None
	found = Save()
	match = _MADE_OF.match(words)
	if match:
		kind = _kindOf(match.group("kind"))
		if kind is None:
			return None
		_set(found, kind=kind)
	else:
		match = _FIRST.match(words)
		if match is None:
			return None
	thing = " ".join(match.group("object").lower().split())
	found.table = bool(re.search(r"\btables?$", thing))
	rest = match.group("rest")
	verb = (match.groupdict().get("verb") or "").lower()
	if verb in ("turn", "make", "convert"):
		# "turn that into a PowerPoint presentation", "make that a Word document": into or as is read like as.
		rest = re.sub(r"^\s+(?:in|into|to)\s+(?=(?:a|an|the)?\s*(?:new\s+)?(?:" + _KINDS_ALL + r")\b)", " as ", rest, flags=re.IGNORECASE)
		bare = _KIND_BARE.match(rest.strip())
		if bare and not found.ending and not found.choices:
			kind = _kindOf(bare.group("kind"))
			if kind is not None:
				rest = rest.strip()[bare.end():]
				_set(found, kind=kind)
	if not _rest(rest, found):
		return None
	said = found.ending or found.choices or found.unsupported or found.name or found.folder or found.inside or found.path
	if not said:
		# "save the last answer" says what; "save that" alone may be the window in front.
		if not re.search(rf"\b(?:{_ANSWER_NOUNS})$", thing):
			return None
		found.choices = tuple(write.ENDINGS)
	elif not (found.ending or found.choices or found.unsupported):
		found.choices = tuple(write.ENDINGS)
	found.words = words
	return found


_OPEN = re.compile(
	rf"^{_POLITE}(?:yes[,\s]+)?{_POLITE}(?:open|show\s+me)\s+(?:it|that|the\s+(?:saved\s+)?(?:file|document|workbook|spreadsheet"
	r"|presentation|page|web\s+page)|that\s+(?:file|document|workbook|spreadsheet|presentation))"
	r"(?:\s+(?:now|please))?\W*$", re.IGNORECASE)


def openWish(message):
	"""Whether the user's own message asks to open the file just saved ("open it", "yes, open the file")."""
	return bool(_OPEN.match(" ".join(str(message or "").split())))


# --- What is saved ---

def source(conversation):
	"""The answer "that" means: the chat's last turn of VisionClaw with words, done or stopped, that is no turn of saving
	or opening; or None."""
	for turn in reversed(conversation.turns):
		if turn.role != chatModule.VISIONCLAW or not turn.text.strip():
			continue
		if turn.state not in (chatModule.DONE, chatModule.STOPPED):
			continue
		if turn.forModel.startswith(_NOTES):
			continue
		return turn
	return None


def askedFor(conversation, answer):
	"""The user's message that asked for an answer, or ""."""
	turns = conversation.turns
	for index, turn in enumerate(turns):
		if turn is answer:
			for earlier in reversed(turns[:index]):
				if earlier.role == chatModule.YOU:
					return earlier.text
			return ""
	return ""


def blocksFor(found, blocks):
	"""What of an answer's blocks is saved: all of it, or its tables with the heading over each where the words ask for
	the tables."""
	if not found.table:
		return list(blocks)
	chosen, heading = [], None
	for block in blocks:
		if block.kind == model.HEADING:
			heading = block
		elif block.kind == model.TABLE:
			if heading is not None and (not chosen or chosen[-1] is not heading):
				chosen.append(heading)
			chosen.append(block)
			heading = None
	return chosen


def whatText(found, blocks):
	"""What is saved, as the user is told it: "the last answer", "the table of the last answer"."""
	if not found.table:
		return "the last answer"
	tables = sum(1 for block in blocks if block.kind == model.TABLE)
	return "the tables of the last answer" if tables > 1 else "the table of the last answer"


# The words that only ask, at the start of the message that asked for the answer: they name nothing (found with the real
# Qwen4 35B A3B on 2026-12-16: "Give me a table comparing three screen readers by.xlsx").
_ASKING_START = re.compile(
	r"^\s*(?:(?:please|kindly|ok(?:ay)?|now|so|hey|hi|hello)\s*,?\s+)*"
	r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|i(?:'d|\s+would)\s+like\s+(?:you\s+to\s+)?|i\s+want\s+(?:you\s+to\s+)?"
	r"|i\s+need\s+(?:you\s+to\s+)?)?"
	r"(?:give|make|list|explain|describe|create|show|outline|write|generate|draft|prepare|build|compose|summari[sz]e|tell"
	r"|put\s+together|come\s+up\s+with|find)\b\s*(?:(?:me|us)\b\s*)?", re.IGNORECASE)


def askedName(asked):
	"""A name from the message that asked for the answer: its telling words without the words that only ask ("Give me
	a table comparing ..." is "Table comparing ..."), or ""."""
	text = _ASKING_START.sub("", str(asked or ""), count=1)
	if not re.search(r"\w", text):
		return ""
	title = chatModule.titleOf(text)
	return write.cleanName(title) if title != "Chat" else ""


def nameFor(found, blocks, asked=""):
	"""The file's name, without its ending: the user's own, else the heading over the table asked for, else the answer's
	title (its first heading, where no table or list comes before it), else the telling words of the message that asked
	for the answer, else DEFAULT_NAME; always a name Windows takes. A table saved alone is never named by the answer's
	title, which may be a heading under it."""
	if found.name:
		name = write.cleanName(found.name)
		if name:
			return name
	tidy = write.tidy(blocks)
	if found.table:
		chosen = blocksFor(found, tidy)
		heading = next((block.text for block in chosen if block.kind == model.HEADING), "")
		if heading:
			name = write.cleanName(heading)
			if name:
				return name
	if not found.table:
		name = write.cleanName(write.titleOf(tidy, ""))
		if name:
			return name
	return askedName(asked) or DEFAULT_NAME


def kindChoices(found, blocks):
	"""The kinds the user chooses among, in order: those the words leave, the spreadsheets first for a table."""
	kinds = list(found.choices or write.ENDINGS)
	if found.table or (blocks and all(block.kind in (model.TABLE, model.HEADING) for block in blocks)
			and any(block.kind == model.TABLE for block in blocks)):
		kinds = [ending for ending in kinds if ending in SHEETS] + [ending for ending in kinds if ending not in SHEETS]
	return kinds


def kindLabel(ending):
	said = write.SAID[ending]
	return f"{said[:1].upper()}{said[1:]} ({ending})"


# --- Where it goes ---

class Refused(Exception):
	"""Nothing is saved, for the reason in the sentence."""


def insideOwn(path, folders):
	"""Whether a path is inside one of the user's own folders, also where a link or a junction on the way leads elsewhere:
	both the path as written and where it really leads are held against where the folders really are."""
	def inside(candidate, roots):
		candidate = os.path.normcase(candidate)
		return any(candidate.startswith(os.path.normcase(root).rstrip("\\/") + os.sep) for root in roots if root)

	roots = [os.path.abspath(root) for root in folders.values() if root]
	real = [os.path.realpath(root) for root in roots]
	return inside(os.path.abspath(path), roots) and inside(os.path.realpath(path), real + roots)


def placeText(folder, folders):
	"""Where a folder is, said by the user's own folder it is in: "Documents", or "Documents, in Taxes"."""
	folder = os.path.abspath(folder)
	for key, root in folders.items():
		root = os.path.abspath(root)
		if os.path.normcase(folder) == os.path.normcase(root):
			return key.capitalize()
		if os.path.normcase(folder).startswith(os.path.normcase(root) + os.sep):
			return f"{key.capitalize()}, in {folder[len(root) + 1:]}"
	return folder


# How deep a folder named by the user is looked for inside one of the user's own folders, and how many are looked at.
FOLDER_DEPTH = 3
FOLDERS_LOOKED_AT = 5000


def findFolders(name, folders, under=""):
	"""The folders called name inside the user's own folders (or inside one of them: under), at most FOLDER_DEPTH deep,
	nearest first. Hidden folders and links are passed over."""
	wanted = " ".join(name.split()).lower()
	roots = [folders[under]] if under in folders else [folders[key] for key in folders]
	found, looked = [], 0
	level = [root for root in roots if root and os.path.isdir(root)]
	for _depth in range(FOLDER_DEPTH):
		following = []
		for parent in level:
			try:
				entries = list(os.scandir(parent))
			except OSError:
				continue
			for entry in entries:
				looked += 1
				if looked > FOLDERS_LOOKED_AT:
					return found
				try:
					if not entry.is_dir(follow_symlinks=False) or entry.name.startswith("."):
						continue
				except OSError:
					continue
				if " ".join(entry.name.split()).lower() == wanted:
					found.append(entry.path)
				following.append(entry.path)
		level = following
	return found


def folderFor(found, folders, choose=None):
	"""(the folder, where it is in words, the notes for the question) of a Save; raises Refused with the sentence where
	there is none. choose(question, choices) gives the index the user chose among several folders, or None."""
	notes = []
	if found.path:
		path = os.path.abspath(os.path.expandvars(os.path.expanduser(found.path) if host.LINUX else found.path))
		if not os.path.isdir(path):
			raise Refused(NO_PATH.format(path=found.path))
		if not insideOwn(os.path.join(path, "x"), folders):
			raise Refused(ONLY_OWN)
		return path, placeText(path, folders), notes
	if found.inside:
		hits = findFolders(found.inside, folders, found.folder)
		if not hits:
			raise Refused(NO_SUCH_FOLDER.format(name=found.inside))
		chosen = hits[0]
		if len(hits) > 1:
			shown = [placeText(hit, folders) for hit in hits[:12]]
			picked = choose(WHICH_FOLDER.format(name=found.inside), shown + [NONE_OF_THESE]) if choose else None
			if picked is None or picked >= len(shown):
				raise Refused(NOT_SAVED)
			chosen = hits[picked]
		return chosen, placeText(chosen, folders), notes
	key = found.folder or "documents"
	folder = folders.get(key)
	if not folder or not os.path.isdir(folder):
		raise Refused(NO_FOLDERS)
	if not found.folder:
		notes.append(FOLDER_NOTE)
	return folder, placeText(folder, folders), notes


def questionText(what, ending, path, place, notes, wanted=""):
	"""The question before a file is saved."""
	file = os.path.basename(path)
	said = [QUESTION.format(what=what, kind=write.kindName(ending), file=file, place=place)]
	if wanted and wanted != file:
		said.append(NUMBER_NOTE.format(taken=wanted, file=file))
	said.extend(notes)
	return " ".join(said)


# --- Read back, and what is said after ---

def counts(ending, blocks, made):
	"""What a file holds, in words: "3 headings, 2 lists and 1 table"; "4 slides"; "2 sheets"."""
	def many(number, one):
		return f"{number} {one}" + ("" if number == 1 else "s")

	if ending in SLIDES:
		return many(made.slides, "slide") if made is not None and made.slides else ""
	if ending in (".xlsx", ".ods"):
		return many(len(made.sheets), "sheet") if made is not None and made.sheets else ""
	tidy = write.tidy(blocks)
	if ending == ".csv":
		tables = sum(1 for block in tidy if block.kind == model.TABLE)
		return many(tables, "table") if tables else ""
	headings = sum(1 for block in tidy if block.kind == model.HEADING)
	lists, before = 0, None
	for block in tidy:
		if block.kind == model.ITEM and (before is None or before.kind != model.ITEM):
			lists += 1
		before = block
	tables = sum(1 for block in tidy if block.kind == model.TABLE)
	parts = [many(number, one) for number, one in ((headings, "heading"), (lists, "list"), (tables, "table")) if number]
	if not parts:
		return ""
	return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def readBack(path, ending, blocks, title, made=None):
	"""Read the file again with Phase 2a's reader and hold it against what was meant (write.compare): (the same, the
	sentence said)."""
	try:
		doc = documents.read(path)
	except Exception as e:
		reason = str(e).strip() or type(e).__name__
		return False, UNREAD.format(reason=reason if reason.endswith((".", "!", "?")) else reason + ".")
	differences = write.compare(ending, blocks, doc, title=title)
	if differences:
		what = "a difference" if len(differences) == 1 else f"{len(differences)} differences"
		return False, DIFFERENT.format(what=what, said=" ".join(differences))
	said = counts(ending, blocks, made)
	return True, SAME.format(counts=f": {said}" if said else "")


def digest(data):
	return hashlib.sha256(data).hexdigest()


def cannotText(name):
	return f"{CANNOT.format(kind=name)} {MAKES}"
