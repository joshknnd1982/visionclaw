# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what can be asked about a file attached to the VisionClaw chat, as plain logic (Group 8b, idea 16 of
# docs/PLAN-chatbot.md): "after attaching, one sentence on what can be asked. A setting turns it off."
#
# - The suggestions are plain code's, from what is in the file (ideas): a form is filled in, a sheet's own column is added up,
#   a scan is made into a document, a document is asked about one of its own headings. No model is asked. Each is words the user
#   can type as they stand, and each reaches the way it is meant for (tests/test_chathints.py types every one).
# - A file's own words are said in a suggestion only where they are short and plain (_plainName): never a long line, a mark, an
#   address or what looks like a secret. They are words to type, never an instruction: only the user's own message starts
#   anything.
# - The sentence comes once for a kind of file in a chat, after the sentence that says the file is attached; "what can I ask
#   about this file?" says all of them at any time. "Stop the suggestions" and the setting turn the sentence off.
# No NVDA imports.

import os
import re

from . import chatdata, chatdo, scrub
from .documents import edit, model

ASK, OFF, ON = "ask", "off", "on"
# How many suggestions the sentence has, and how long a file's own words in one may be.
IN_SENTENCE = 3
NAME_CHARS = 32


class Wish:
	"""What a message asks: kind (ASK, OFF, ON)."""

	__slots__ = ("kind",)

	def __init__(self, kind):
		self.kind = kind

	def __repr__(self):
		return f"Wish({self.kind})"


class Idea:
	"""One thing that can be asked: say, the words to type; way, the way of the chat they are meant for (chatdo); what, what
	comes of it, for the whole list."""

	__slots__ = ("say", "way", "what")

	def __init__(self, say, way, what):
		self.say, self.way, self.what = say, way, what


# --- What the words ask ---

_LEAD = r"^\W*(?:(?:please|ok(?:ay)?|now|so|and|well|hey)\b[,\s]*)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?"
_TAIL = r"(?:\s+(?:please|now|again|then))*\W*$"
_NOUN = (
	r"(?:files?|documents?|spreadsheets?|workbooks?|sheets?|tables?|pdfs?|pictures?|photos?|images?|presentations?|slides?|"
	r"books?|e-?mails?|zips?|zip\s+files?|recordings?|transcripts?|pages?|scans?|forms?|attachments?)")
_OF = rf"(?:(?:the|this|that|these|those|my|both|all)\s+(?:(?:of\s+)?(?:these|those|the)\s+)?(?:attached\s+|word\s+|excel\s+|pdf\s+)?{_NOUN}|it|this|that|these|those|them)"
_FILE = re.compile(rf"\b(?:the|this|that|these|those|my)\s+(?:attached\s+|word\s+|excel\s+|pdf\s+)?{_NOUN}\b", re.IGNORECASE)
_ABOUT = rf"\s+(?:about|of|with|on)\s+{_OF}"
_THINGS = r"(?:(?:else|kinds?\s+of\s+(?:things?|questions?)|sorts?\s+of\s+(?:things?|questions?)|things?|questions?)\s+)?"
_TELL = r"(?:(?:tell|show)\s+me\s+)?"
_ASKING = tuple(re.compile(_LEAD + shape + _TAIL, re.IGNORECASE) for shape in (
	rf"{_TELL}what\s+{_THINGS}(?:can|could|should|might|may)\s+(?:i|we)\s+ask(?:\s+you)?(?:{_ABOUT})?",
	rf"{_TELL}what\s+{_THINGS}(?:i|we)\s+(?:can|could|should|might|may)\s+ask(?:\s+you)?(?:{_ABOUT})?",
	rf"{_TELL}what\s+{_THINGS}(?:(?:can|could)\s+(?:i|we|you)|(?:i|we|you)\s+(?:can|could)|(?:are\s+you|you\s+are)\s+able\s+to)\s+do\s+with\s+{_OF}",
	rf"{_TELL}what\s+are\s+(?:my|the)\s+options\s+(?:with|for)\s+{_OF}",
	rf"(?:give\s+me\s+)?(?:some\s+|any\s+|a\s+few\s+)?ideas?\s+(?:(?:of|for|about|on)\s+)?what\s+(?:to|i\s+(?:can|could|should|might))\s+ask(?:{_ABOUT})?",
	rf"suggest\s+(?:some\s+|a\s+few\s+)?questions(?:\s+(?:i\s+(?:can|could|might|should)\s+ask|to\s+ask))?{_ABOUT}",
	rf"help\s+me\s+(?:think\s+of|with|find)\s+(?:some\s+)?questions\s+(?:to\s+ask|i\s+(?:can|could)\s+ask){_ABOUT}",
))
_WHEN = r"(?:\s+(?:when(?:ever)?|after|once|every\s+time)\s+i\s+attach\s+(?:a\s+file|files|something|anything|a\s+document))?"
_SUGGESTIONS = r"(?:(?:the|your|these|those|any|more|any\s+more)\s+)?suggestions"
_OFF = tuple(re.compile(_LEAD + shape + _TAIL, re.IGNORECASE) for shape in (
	rf"(?:stop|quit)\s+(?:(?:making|giving\s+me|with|saying)\s+)?{_SUGGESTIONS}{_WHEN}",
	rf"(?:stop|quit)\s+suggesting(?:\s+(?:things?|questions?|what\s+(?:i\s+can|to)\s+ask|stuff))?{_WHEN}",
	rf"(?:turn|switch)\s+off\s+{_SUGGESTIONS}", rf"(?:turn|switch)\s+{_SUGGESTIONS}\s+off",
	rf"no\s+more\s+suggestions{_WHEN}",
	rf"(?:stop\s+telling|(?:don'?t|do\s+not|never)\s+tell)\s+me\s+what\s+(?:i\s+can|to)\s+ask{_WHEN}",
	rf"i\s+(?:don'?t|do\s+not)\s+(?:want|need)\s+{_SUGGESTIONS}(?:\s+any\s*more)?{_WHEN}",
))
_ON = tuple(re.compile(_LEAD + shape + _TAIL, re.IGNORECASE) for shape in (
	rf"(?:turn|switch)\s+(?:back\s+)?on\s+{_SUGGESTIONS}", rf"(?:turn|switch)\s+{_SUGGESTIONS}\s+(?:back\s+)?on",
	rf"(?:start|begin)\s+(?:suggesting(?:\s+(?:things?|questions?))?|making\s+suggestions)\s+again",
	r"tell\s+me\s+what\s+i\s+can\s+ask\s+(?:when(?:ever)?|after|every\s+time)\s+i\s+attach\s+(?:a\s+file|files|something|anything|a\s+document)",
	rf"i\s+want\s+{_SUGGESTIONS}\s+back", rf"bring\s+back\s+{_SUGGESTIONS}",
))


def wish(message, files=()):
	"""What a message of the user's asks of the suggestions, by plain code, or None: the whole message must ask exactly
	that. Without a file, words that name no file ("what can I do with it") are none of it."""
	words = " ".join(str(message or "").replace("’", "'").split())
	if not words:
		return None
	if any(shape.match(words) for shape in _OFF):
		return Wish(OFF)
	if any(shape.match(words) for shape in _ON):
		return Wish(ON)
	if any(shape.match(words) for shape in _ASKING) and (files or _FILE.search(words)):
		return Wish(ASK)
	return None


# --- What can be asked ---

# Headings that name a part every document has: nothing to ask about.
_COMMON = frozenset((
	"introduction", "contents", "table of contents", "summary", "conclusion", "conclusions", "index", "overview", "preface",
	"foreword", "appendix", "references", "notes", "chapter", "part", "section", "page", "title", "untitled", "home", "menu"))
_PLAIN = re.compile(r"^[^\W\d_][\w'’ -]*$")


def _plainName(text):
	"""A heading's or column's words where they can be said in a suggestion, else "": short, letters, no secret, no
	sentence."""
	words = " ".join(str(text or "").split())
	if not words or len(words) > NAME_CHARS or len(words.split()) > 4 or not _PLAIN.match(words):
		return ""
	return "" if words.lower() in _COMMON or scrub.clean(words) != words else words


def _heading(item):
	"""One of the document's own headings to ask about: the first plain one after the title, else "". Never one that shares a
	word with a table's column: a question about that is about the table."""
	doc = item.doc
	headings = [_plainName(block.text) for block in doc.of(model.HEADING)]
	title = " ".join(str(doc.title or "").split()).lower()
	columns = {word[:4] for _item, table in chatdata.tablesOf([item]) for column in table.columns
		for word in re.findall(r"[a-z]+", str(column.name or "").lower())}
	return next((name for name in headings[1:] if name and name.lower() != title
		and not any(word[:4] in columns for word in re.findall(r"[a-z]+", name.lower()))), "")


def _pages(doc):
	pages = doc.info.get("pages")
	return pages if isinstance(pages, int) else 0


def _number(item):
	"""A column of numbers of the attached file's own tables, or ""."""
	for _item, table in chatdata.tablesOf([item]):
		for column in table.columns:
			if column.numeric() and not column.identifier and _plainName(column.name):
				return column.name
	return ""


_SUMMARY = ("summarize it", chatdo.FILE, "a summary of it, part by part")


def _sheetIdeas(item):
	name = _number(item)
	found = [
		(f"what is the total of {name}?", chatdo.CALC, "worked out by VisionClaw itself, with the cells it used"),
		(f"what is the highest {name}?", chatdo.CALC, "the highest value and the row it is in"),
		(f"what is the average {name}?", chatdo.CALC, "worked out by VisionClaw itself")] if name else []
	return found[:2] + [_SUMMARY] + found[2:] + [
		("how many rows does it have?", chatdo.FILE, "counted by VisionClaw itself"),
		("read the sheet", chatdo.FILE, "aloud, a piece at a time")]


def _slideIdeas(item):
	return [_SUMMARY, ("read slide 1", chatdo.FILE, "the slide's words, aloud"),
		("list the slides", chatdo.FILE, "their titles"),
		("do all the slides have titles?", chatdo.ACCESS, "a check of what a screen reader user needs")]


def _pictureIdeas(item):
	info = item.doc.info
	found = [("what is in the picture?", chatdo.PICTURE, "described by the model chosen for the chat"),
		("what colours does it have?", chatdo.PICTURE, "as the model sees them"),
		("what is in the background of the picture?", chatdo.PICTURE, "ask about any part of it")]
	if (info.get("ocr") or "").split():
		found = [found[0], ("read me the words in the picture", chatdo.PICTURE, "word for word, as OCR read them"), found[1], found[2],
			("put the table in this picture into a spreadsheet", chatdo.TABLES, "where it shows a table"),
			("make this picture into a Word document", chatdo.SCAN, "where it is a photo of a page")]
	if info.get("taken"):
		found.append(("when was this photo taken?", chatdo.PICTURE, "from the photo's own facts"))
	return found


def _scanIdeas(item):
	return [("read page 1", chatdo.FILE, "read from its picture by OCR"),
		("make this scan into a Word document", chatdo.SCAN, "a new document with headings, lists and tables"),
		_SUMMARY]


def _soundIdeas(item):
	return [("summarize the transcript", chatdo.SOUND, "a summary of what was said"),
		("read the transcript", chatdo.SOUND, "aloud, with the time of each part"),
		("save the transcript as a Word document", chatdo.SOUND, "a new file in Documents, after a question"),
		("what does the transcript say about money?", chatdo.SOUND, "ask about anything that was said")]


def _bookIdeas(item):
	return [("list the chapters", chatdo.FILE, "the book's own table of contents"),
		("read chapter 1", chatdo.FILE, "aloud, and your place is kept"),
		("where was I?", chatdo.KINDS, "your place in the book, also in a later chat"),
		("who wrote this book?", chatdo.KINDS, "as the book says it")]


def _mailIdeas(item):
	# Who sent it, when and how many attachments it has is said when it is attached (chatkinds.attachedText).
	attachments = ("list the attachments", chatdo.KINDS, "their names and sizes; none is opened")
	others = ("who else got this message?", chatdo.KINDS, "as the e-mail says it")
	return [("read the email", chatdo.FILE, "its text, aloud"), _SUMMARY] + (
		[attachments, others] if item.doc.info.get("attachments") else [others]) + [
		("who is this email from?", chatdo.KINDS, "as the e-mail says it")]


def _zipIdeas(item):
	# How many files it holds is said when it is attached.
	return [("what is the largest file in it?", chatdo.KINDS, "with its size"),
		("is there a PDF in it?", chatdo.KINDS, "any kind of file or name works"),
		("list the files in it", chatdo.KINDS, "their names; nothing is unpacked"),
		("how many files are in it?", chatdo.KINDS, "counted by VisionClaw itself")]


def _textIdeas(item):
	doc = item.doc
	name = _heading(item)
	found = [_SUMMARY]
	if doc.of(model.FIELD) and doc.kind == "pdf":
		found.insert(0, ("fill in this form", chatdo.FILL, "a filled-in copy, after a question"))
	if name:
		found.append((f"what does it say about {name}?", chatdo.FILE, "answered from its own words, with the place"))
	if doc.of(model.HEADING):
		found.append(("list the headings", chatdo.FILE, "with where each one is"))
	if _pages(doc) > 1:
		found.append(("read page 2", chatdo.FILE, "aloud; any page works"))
	found += [("read it aloud", chatdo.FILE, "a piece at a time, from the beginning"),
		("how many words does it have?", chatdo.FILE, "counted by VisionClaw itself")]
	if doc.of(model.TABLE):
		found.append(("put the tables in this document into a spreadsheet", chatdo.TABLES, "a new Excel or Calc file, after a question"))
	if doc.of(model.PICTURE):
		found.append(("what is in the first picture?", chatdo.PICTURE, "described by the model"))
	found.append(("quiz me on this document", chatdo.STUDY, "questions from its own sentences, one at a time"))
	if not doc.info.get("front"):
		found += _fileIdeas(item)
	return found


def _fileIdeas(item):
	"""What is done with a document's own file."""
	found = [("is this document accessible?", chatdo.ACCESS, "a check, and what can be fixed in a copy")]
	if os.path.splitext(item.name)[1].lower() in edit.EDITABLE:
		found += [("check the spelling in this document", chatdo.PROOF, "a list; then \"fix them\""),
			("make paragraph 2 shorter", chatdo.EDIT, "you hear it before and after, and are asked")]
	return found + [("translate this document into Spanish", chatdo.TRANSLATE, "a new file; any language works")]


_BY_KIND = {"picture": _pictureIdeas, "recording": _soundIdeas, "epub": _bookIdeas, "email": _mailIdeas, "zip": _zipIdeas,
	"xlsx": _sheetIdeas, "ods": _sheetIdeas, "csv": _sheetIdeas, "pptx": _slideIdeas, "odp": _slideIdeas}


def kindOf(item):
	"""The kind a suggestion is for, so that it is said once for each kind in a chat: "sheet", "picture", "document" ..."""
	doc = item.doc
	if doc.of(model.SCANNED) and not doc.of(model.PARAGRAPH):
		return "scan"
	return {_sheetIdeas: "sheet", _slideIdeas: "slides"}.get(_BY_KIND.get(doc.kind), doc.kind if doc.kind in _BY_KIND else "document")


def _documents(files):
	return [item for item in files if kindOf(item) == "document" and not item.doc.info.get("front")]


def ideas(item, files=()):
	"""What can be asked about an attached file, the most useful first, from what is in it. files: every file attached: with
	two documents, what is asked of both comes first."""
	kind = kindOf(item)
	make = _scanIdeas if kind == "scan" else _BY_KIND.get(item.doc.kind, _textIdeas)
	found = make(item)
	if kind == "document" and len(_documents(files)) == 2:
		found = [("what changed between these?", chatdo.COMPARE, "every difference, with its place"),
			("summarize each of the attached files", chatdo.FOLDER, "one at a time")] + found
	return [Idea(*one) for one in found]


# --- What the user is told ---

def sentence(items, files=()):
	"""The one sentence after attaching: at most IN_SENTENCE suggestions for the file attached last, and how to hear more."""
	if not items:
		return ""
	said = [f'"{idea.say}"' for idea in ideas(items[-1], files)[:IN_SENTENCE]]
	if not said:
		return ""
	joined = said[0] if len(said) == 1 else ", ".join(said[:-1]) + " or " + said[-1]
	return f'You can ask, for example, {joined}; "what can I ask?" says more.'


def listing(files):
	"""Everything that can be asked about the file attached last, one to a line, and how the sentence is turned off."""
	item = files[-1]
	lines = [f"About {item.name}, you can type, or ask in your own words:"]
	lines += [f"- {idea.say} ({idea.what})" for idea in ideas(item, files)]
	if len(files) > 1:
		lines.append("Name another attached file in your question to ask about that one.")
	lines.append('Say "stop the suggestions" to hear none after you attach a file.')
	return "\n".join(lines)


NO_FILE = (
	"No file is attached to this chat. Press Control+O to attach one: a document, a spreadsheet, a presentation, a picture, a "
	'recording, a book, an e-mail or a zip file. Then ask "what can I ask about this file?".')
OFF_NOW = (
	'All right, no suggestions after a file is attached. "Turn the suggestions back on" brings them back, and "what can I ask '
	'about this file?" says them at any time.')
OFF_ALREADY = "The suggestions are off already."
ON_NOW = "The suggestions are on: after you attach a file, you hear in one sentence what you can ask about it."
ON_ALREADY = "The suggestions are on already."
NOT_SET = (
	"The setting could not be changed from here. It is in NVDA's settings, in the VisionClaw category: \"After a file is "
	"attached to the VisionClaw chat, say what you can ask about it\".")


def forModelText(said):
	"""What the model is told of such a turn: VisionClaw's note, never its own words."""
	return f"(VisionClaw said, about what can be asked: {' '.join(said.split())})"
