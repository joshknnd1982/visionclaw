# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - more kinds of file in the VisionClaw chat (Group 8b, idea 10 of docs/PLAN-chatbot.md), as plain logic: EPUB books
# with "where was I", e-mails saved as files (.eml), and the list of what is in a zip. They are read by claw/documents
# (epub.py, mail.py, ziplist.py) and attached like any file, so that every question, summary, part read aloud, list and
# "where does it mention" of Phase 2b works on them, and "read chapter 3" too (chatdocs, CHAPTER). Here: the sentence said
# when one is attached; what the user's own message asks of them that Phase 2b's reader does not read (wish): where the
# reader was in a book, reading on from there, keeping or forgetting that place, the next or the previous chapter, who wrote
# a book; who an e-mail is from and to, when it was sent, its subject and its attachments; what is in a zip, how many files,
# one looked for by name or kind, the largest; and what VisionClaw does not do with them (an attachment or a zip's file is
# never opened or unpacked: how to is said). Every answer here is plain code's, from the file's own facts; no model is asked.
# Where the reader was in a book is kept in a file of its own (claw/bookplaces.py), never the book's words. Only the user's
# own message is read; a line of a book, an e-mail or a zip's names starts nothing. No NVDA imports.

import os
import re

from . import bookplaces, chatdocs
from .documents import chapters as chaptersModule
from .documents import mail as mailModule

WHERE, RESUME, KEEP, PLACES, FORGET, FORGET_ALL, CHAPTER_STEP, BOOK_FACT = (
	"where", "resume", "keep", "places", "forget", "forget all", "chapter step", "book fact")
MAIL_FACT, ATTACHMENTS, ZIP_LIST, ZIP_COUNT, ZIP_FIND, ZIP_LARGEST, INSIDE = (
	"mail fact", "attachments", "zip list", "zip count", "zip find", "zip largest", "inside")
BOOK, EMAIL, ZIP = "epub", "email", "zip"


class Wish:
	"""What a message asks of a book, an e-mail or a zip. kind: one of the kinds above. item: the attached file meant, or
	None. name: a book's name the words give that is not attached. field: for MAIL_FACT from, to, cc, date or subject; for
	BOOK_FACT author or title; for ATTACHMENTS list or count. step: 1 or -1 for CHAPTER_STEP. what: for ZIP_FIND the name or
	kind looked for. message: the user's own words."""

	__slots__ = ("kind", "item", "name", "field", "step", "what", "message")

	def __init__(self, kind, item=None, name="", field="", step=0, what="", message=""):
		self.kind = kind
		self.item = item
		self.name = name
		self.field = field
		self.step = step
		self.what = what
		self.message = message

	def __repr__(self):
		return f"Wish({self.kind}, item={getattr(self.item, 'name', None)!r}, name={self.name!r}, field={self.field!r})"


def described(found):
	"""What was read, as plain data: for the tests and the evaluation script, never for the user."""
	if found is None:
		return None
	got = {"kind": found.kind, "file": getattr(found.item, "name", None)}
	for key in ("name", "field", "what"):
		if getattr(found, key):
			got[key] = getattr(found, key)
	if found.step:
		got["step"] = found.step
	return got


# --- What the user's own words ask ---

_LEAD = re.compile(
	r"^\W*(?:(?:hey|hi|hello|ok(?:ay)?|so|now|well|and|please|um|uh|right)[,\s]+)*"
	r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+|i\s+(?:want|need|would\s+like)\s+(?:you\s+)?to\s+|"
	r"i'?d\s+like\s+(?:you\s+)?to\s+|let'?s\s+|let\s+us\s+)*", re.IGNORECASE)
_TAIL = re.compile(r"(?:[\s,]+(?:please|for\s+me|now|thanks|thank\s+you|again))*[\s.?!]*$", re.IGNORECASE)
_BOOK_REF = r"(?:(?:the|this|my|that)\s+(?:e-?book|book|novel))"
_MAIL_REF = r"(?:(?:the|this|that|my)\s+(?:e-?mail|message|mail|letter))"
_ZIP_REF = r"(?:(?:the|this|that|my)\s+(?:zip(?:\s+file)?|archive|zipped\s+folder|compressed\s+folder))"
_IT = r"(?:it|this|this\s+one|that)"
_FROM_WHERE = (r"(?:(?:from|at)\s+)?where\s+i\s+(?:left\s+off|stopped(?:\s+reading)?|was(?:\s+(?:up\s+)?to)?|got\s+(?:up\s+)?to|"
	r"finished)(?:\s+last\s+time)?")

_WHERE = re.compile(
	r"^(?:where\s+(?:was|were)\s+i(?:\s+up\s+to)?(?:\s+(?:in|with|reading)\s+(?P<n1>.+?))?"
	r"|where\s+did\s+i\s+(?:leave\s+off|stop(?:\s+reading)?|get\s+(?:up\s+)?to|end\s+up|finish(?:\s+reading)?)"
	r"(?:\s+(?:in|with|reading)\s+(?P<n2>.+?))?"
	r"|(?:what|which)\s+(?:(?:chapter|page|part|bit)\s+was|chapter\s+am)\s+i\s+(?:on|at|in|up\s+to|reading)(?:\s+in\s+(?P<n3>.+?))?"
	r"|(?:what|which)\s+(?:chapter|page|part|bit)\s+did\s+i\s+(?:get\s+(?:up\s+)?to|stop\s+(?:at|on|in)|reach|"
	r"leave\s+off\s+(?:at|on|in))(?:\s+in\s+(?P<n4>.+?))?"
	r"|how\s+far\s+(?:did\s+i\s+get|have\s+i\s+(?:got|gotten|read)|(?:through|into)\s+" + _BOOK_REF + r"\s+am\s+i|am\s+i)"
	r"(?:\s+(?:in|with|through|into)\s+(?P<n5>.+?))?"
	r"|remind\s+me\s+where\s+i\s+(?:was|left\s+off|stopped|got\s+to)(?:\s+(?:in|with|reading)\s+(?P<n6>.+?))?"
	r"|where(?:'s|\s+is)\s+my\s+(?:place|bookmark)(?:\s+in\s+(?P<n7>.+?))?)$", re.IGNORECASE)

_RESUME_READING = re.compile(
	r"^(?P<verb>continue|carry\s+on|keep|keep\s+on|go\s+on|resume|start|begin)\s+(?:with\s+)?reading(?P<rest>(?:\s+.*)?)$",
	re.IGNORECASE)
_RESUME_WHERE = re.compile(
	r"^(?:pick\s+up|carry\s+on|continue|resume|go\s+on|keep\s+going|read\s+on|go\s+back\s+to|get\s+back\s+to|take\s+me\s+back\s+to|"
	r"start|begin)\s+(?:reading\s+)?" + _FROM_WHERE + r"(?P<rest>(?:\s+.*)?)$", re.IGNORECASE)
_RESUME_BOOK = re.compile(
	r"^(?:continue|resume|carry\s+on\s+with|go\s+on\s+with|keep\s+going\s+with|get\s+back\s+to|go\s+back\s+to)\s+"
	+ _BOOK_REF + r"$", re.IGNORECASE)
_AND_READ = re.compile(r"\s+and\s+(?:keep|carry\s+on|continue|start|go\s+on)(?:\s+(?:with\s+)?reading)?$", re.IGNORECASE)

_KEEP = re.compile(
	r"^(?:save|keep|mark|remember|bookmark|note|hold)\s+(?:my\s+place|my\s+spot|where\s+i\s+am|where\s+i'?m\s+up\s+to|"
	r"this\s+(?:spot|place|chapter))(?:\s+in\s+" + _BOOK_REF + r")?$", re.IGNORECASE)
_PLACES = re.compile(
	r"^(?:(?:list|show|tell\s+me|read|give\s+me|what\s+are)\s+(?:me\s+)?(?:all\s+)?(?:of\s+)?my\s+(?:bookmarks|"
	r"(?:reading\s+)?places|book\s+places|places\s+in\s+(?:my\s+)?books)"
	r"|(?:which|what)\s+books\s+(?:have\s+you|do\s+you|are\s+you|am\s+i|did\s+i|have\s+i)\b.*"
	r"|(?:which|what)\s+(?:places|bookmarks)\s+(?:have\s+you|do\s+you)\b.*"
	r"|tell\s+me\s+(?:which|what)\s+books\b.*)$", re.IGNORECASE)
_FORGET_ALL = re.compile(
	r"^(?:forget|delete|remove|clear|erase|wipe)\s+(?:all|every\s+one|each)\s+(?:of\s+)?(?:my|the)\s+(?:bookmarks|"
	r"(?:reading\s+)?places|book\s+places|places\s+in\s+(?:my\s+)?books)"
	r"|(?:forget|clear)\s+where\s+i\s+was\s+in\s+(?:all|every\s+one\s+of)\s+(?:my\s+)?books$", re.IGNORECASE)
_FORGET = re.compile(
	r"^(?:forget|delete|remove|clear|erase)\s+(?:my\s+(?:place|bookmark|spot)|where\s+i\s+was|where\s+i\s+left\s+off)"
	r"(?:\s+in\s+(?P<n>.+?))?$", re.IGNORECASE)
_NEXT_CHAPTER = re.compile(
	r"^(?:(?:read|go\s+to|skip\s+to|jump\s+to|go\s+on\s+to|move\s+on\s+to|move\s+to|skip\s+ahead\s+to|on\s+to|start)\s+)?"
	r"(?:the\s+)?next\s+chapter$|^skip\s+(?:this|the)\s+chapter$", re.IGNORECASE)
_PREVIOUS_CHAPTER = re.compile(
	r"^(?:(?:read|go\s+to|go\s+back\s+to|back\s+to|jump\s+back\s+to|return\s+to|skip\s+back\s+to)\s+)?(?:the\s+)?"
	r"(?:previous|prior|preceding)\s+chapter$|^go\s+back\s+(?:a|one)\s+chapter$|^back\s+(?:a|one)\s+chapter$",
	re.IGNORECASE)
_AUTHOR = re.compile(
	r"^(?:who\s+(?:wrote|is\s+the\s+(?:author|writer)\s+of)\s+(?P<r1>" + _IT + "|" + _BOOK_REF + r")"
	r"|who(?:'s|\s+is)\s+(?:the\s+)?(?:author|writer)(?:\s+of\s+(?P<r2>" + _IT + "|" + _BOOK_REF + r"))?)$", re.IGNORECASE)
_TITLE = re.compile(
	r"^(?:what(?:'s|\s+is)\s+" + _BOOK_REF + r"\s+called"
	r"|what(?:'s|\s+is)\s+the\s+(?:title|name)(?:\s+of\s+(?P<r1>" + _IT + "|" + _BOOK_REF + r"))?"
	r"|what\s+(?:is\s+)?(?P<r2>it|this)\s+called)$", re.IGNORECASE)

_MAIL = (
	("from", re.compile(
		r"^(?:who(?:'s|\s+is|\s+was)\s+(?P<r>" + _IT + "|" + _MAIL_REF + r")\s+from"
		r"|who\s+(?:sent|wrote)\s+(?P<r2>" + _IT + "|" + _MAIL_REF + r")"
		r"|who\s+(?:is|was)\s+the\s+sender(?:\s+of\s+(?P<r3>" + _IT + "|" + _MAIL_REF + r"))?)$", re.IGNORECASE)),
	("to", re.compile(
		r"^(?:who\s+(?:was|is)\s+(?P<r>" + _IT + "|" + _MAIL_REF + r")\s+(?:sent|addressed|written|going)\s+to"
		r"|who(?:'s|\s+is|\s+was)\s+(?P<r2>" + _IT + "|" + _MAIL_REF + r")\s+(?:to|for)"
		r"|who\s+(?:got|received)\s+(?P<r3>" + _IT + "|" + _MAIL_REF + r")"
		r"|who\s+(?:is|was|are|were)\s+the\s+(?:recipients?|addressees?)(?:\s+of\s+(?P<r4>" + _IT + "|" + _MAIL_REF + r"))?)$",
		re.IGNORECASE)),
	("cc", re.compile(
		r"^(?:who\s+else\s+(?:got|received|was\s+sent)\s+(?P<r>" + _IT + "|" + _MAIL_REF + r")"
		r"|who\s+(?:was|is|got|were)\s+(?:copied|cc'?d|cc'?ed)(?:\s+(?:on|in)\s+(?P<r2>" + _IT + "|" + _MAIL_REF + r"))?"
		r"|who(?:'s|\s+is)\s+(?:on\s+)?(?:the\s+)?cc(?:\s+line)?)$", re.IGNORECASE)),
	("date", re.compile(
		r"^(?:when\s+(?:was|did)\s+(?P<r>" + _IT + "|" + _MAIL_REF + r")\s+(?:sent|send|arrive|come|come\s+in|written)"
		r"|what\s+(?:date|day|time)\s+(?:was|did)\s+(?P<r2>" + _IT + "|" + _MAIL_REF + r")\s+(?:sent|send|come|arrive|written)"
		r"|what(?:'s|\s+is)\s+the\s+date(?:\s+(?:of|on)\s+(?P<r3>" + _IT + "|" + _MAIL_REF + r"))?)$", re.IGNORECASE)),
	("subject", re.compile(
		r"^what(?:'s|\s+is)\s+(?:the|its)\s+subject(?:\s+line)?(?:\s+of\s+(?P<r>" + _IT + "|" + _MAIL_REF + r"))?$",
		re.IGNORECASE)),
)
_ATTACHMENTS = re.compile(
	r"^(?:are\s+there\s+(?:any\s+)?attachments(?:\s+(?:in|on|with|to)\s+(?:" + _IT + "|" + _MAIL_REF + r"))?"
	r"|(?:does|did)\s+(?:" + _IT + "|" + _MAIL_REF + r")\s+(?:have|come\s+with)\s+(?:any\s+)?attachments"
	r"|(?:is\s+)?(?:anything|something)\s+attached(?:\s+to\s+(?:" + _IT + "|" + _MAIL_REF + r"))?"
	r"|what(?:'s|\s+is)\s+attached(?:\s+to\s+(?:" + _IT + "|" + _MAIL_REF + r"))?"
	r"|what\s+(?:files\s+)?(?:are|were)\s+attached(?:\s+to\s+(?:" + _IT + "|" + _MAIL_REF + r"))?"
	r"|(?:list|show|name|tell\s+me|read|give\s+me)\s+(?:me\s+)?(?:the\s+|its\s+|all\s+the\s+|all\s+of\s+the\s+)?attachments"
	r"(?:\s+(?:of|in|on)\s+(?:" + _IT + "|" + _MAIL_REF + r"))?"
	r"|what\s+are\s+(?:the|its)\s+attachments)$", re.IGNORECASE)
_ATTACHMENT_COUNT = re.compile(
	r"^how\s+many\s+attachments(?:\s+(?:does|did)\s+(?:" + _IT + "|" + _MAIL_REF + r")\s+have|\s+are\s+there|"
	r"\s+did\s+it\s+come\s+with)?$", re.IGNORECASE)
_MAIL_INSIDE = re.compile(
	r"^(?:open|read|save|download|extract|show\s+me|get|play|view)\s+(?:the|this|that|an|its|each|every|all\s+the)\s+"
	r"attachments?\b.*$|^(?:open|read|save)\s+.+?\s+from\s+" + _MAIL_REF + r"$", re.IGNORECASE)
_ZIP_INSIDE = re.compile(
	r"^(?:unzip|unpack|extract|decompress|uncompress)(?:\s+(?:" + _IT + "|" + _ZIP_REF + r"|the\s+files|everything|all"
	r"(?:\s+(?:the\s+files|of\s+it))?))?(?:\s+(?:to|into|onto|on|in)\s+.+)?$"
	r"|^(?:open|read|show\s+me|play|view)\s+.+?\s+(?:in|from|inside)\s+" + _ZIP_REF + r"$", re.IGNORECASE)
_ZIP_LIST = re.compile(
	r"^(?:what(?:'s|\s+is)\s+in\s+(?P<r>it|there|this|" + _ZIP_REF + r")"
	r"|what\s+(?:does|do)\s+(?P<r2>it|this|" + _ZIP_REF + r")\s+(?:contain|hold|have\s+in\s+it)"
	r"|what(?:'s|\s+is)\s+inside(?:\s+(?P<r3>it|this|" + _ZIP_REF + r"))?"
	r"|(?:list|show|tell|read|give)\s+(?:me\s+)?(?:all\s+)?(?:of\s+)?(?:the\s+)?(?:files|contents|things|everything|"
	r"what(?:'s|\s+is)(?:\s+inside)?)(?:\s+(?:that(?:'s|\s+is)|are))?\s+(?:in|inside)\s+(?P<r4>it|there|this|" + _ZIP_REF + r")"
	r"|what\s+files\s+(?:are|does\s+it\s+have)\s+(?:in|inside)\s+(?P<r5>it|there|this|" + _ZIP_REF + r")"
	r"|show\s+me\s+what(?:'s|\s+is)\s+(?:inside|in)(?:\s+(?P<r6>it|this|" + _ZIP_REF + r"))?"
	r"|tell\s+me\s+everything\s+(?:that(?:'s|\s+is)\s+)?in\s+(?P<r7>it|this|" + _ZIP_REF + r"))$", re.IGNORECASE)
_ZIP_COUNT = re.compile(
	r"^how\s+many\s+(?:files|things|items|entries)\s+(?:are\s+(?:there\s+)?)?(?:in|inside)\s+(?P<r>it|there|this|"
	+ _ZIP_REF + r")(?:\s+(?:altogether|in\s+all|in\s+total))?$"
	r"|^how\s+many\s+files\s+(?:does|did)\s+(?P<r2>it|this|" + _ZIP_REF + r")\s+(?:have|hold|contain)$", re.IGNORECASE)
_ZIP_FIND = re.compile(
	r"^(?:is\s+there|are\s+there)\s+(?:a|an|any)\s+(?P<w>.+?)\s+(?:in|inside)\s+(?P<r>it|there|this|" + _ZIP_REF + r")$"
	r"|^(?:does|did)\s+(?P<r2>it|this|" + _ZIP_REF + r")\s+(?:have|hold|contain)\s+(?:a|an|any)\s+(?:file\s+(?:called|named)\s+)?"
	r"(?P<w2>.+?)$"
	r"|^(?:find|look\s+for|search\s+for)\s+(?P<w3>.+?)\s+in\s+(?P<r3>it|this|" + _ZIP_REF + r")$", re.IGNORECASE)
_ZIP_LARGEST = re.compile(
	r"^(?:what(?:'s|\s+is)|which\s+is|which(?:'s|\s+is)\s+the)\s+(?:the\s+)?(?:biggest|largest)\s+(?:file|one|thing)"
	r"(?:\s+(?:in|inside)\s+(?P<r>it|there|this|" + _ZIP_REF + r"))?$", re.IGNORECASE)
# Words that make or change a zip: never idea 10's.
_MAKES_ZIP = re.compile(r"\b(?:zip\s+up|zip\s+(?:my|the|these|those|this)|make\s+a\s+zip|create\s+a\s+zip|compress)\b",
	re.IGNORECASE)
_HOW = re.compile(r"^(?:how\s+(?:do|can|could|would|should|to)\b|what\s+is\s+an?\s+(?:epub|eml|zip)\b|what(?:'s|\s+is)\s+an?\s+"
	r"(?:epub|zip|eml)\b)", re.IGNORECASE)


def _clean(text):
	return " ".join(str(text or "").split())


def _body(message):
	words = _clean(message)
	words = _LEAD.sub("", words, count=1)
	words = _TAIL.sub("", words)
	return words.strip(" ,")


def isKind(item):
	"""Whether an attached file is a book, an e-mail or a zip."""
	return getattr(getattr(item, "doc", None), "kind", "") in (BOOK, EMAIL, ZIP)


def _of(files, kind):
	return [item for item in files if getattr(getattr(item, "doc", None), "kind", "") == kind]


def _only(files, kind):
	"""Whether every attached file is of a kind, and one is: then "it" and "this" mean it."""
	return bool(files) and all(getattr(getattr(item, "doc", None), "kind", "") == kind for item in files)


def _telling(text):
	return [word for word in re.findall(r"[a-z0-9]+", str(text or "").lower()) if word not in _SMALL]


_SMALL = frozenset(("the", "a", "an", "of", "and", "my", "this", "that", "book", "ebook", "novel", "epub", "in", "it", "one"))


def _isRef(words):
	return not words or re.fullmatch(_IT + "|" + _BOOK_REF + r"|(?:the|this|my)\s+(?:copy|story)", words.strip(), re.IGNORECASE)


def _bookNamed(name, books):
	"""The attached book a name means (by its file's name or title), or None."""
	want = set(_telling(name))
	if not want:
		return None
	for item in books:
		own = set(_telling(os.path.splitext(item.name)[0])) | set(_telling(getattr(item.doc, "title", "")))
		if want <= own:
			return item
	return None


def _book(books, name):
	"""(the attached book meant, the name of one not attached)."""
	if name and not _isRef(name):
		found = _bookNamed(name, books)
		if found is not None:
			return found, ""
		return None, _clean(name).strip(" \"'")
	return (books[-1] if books else None), ""


def _nameOf(rest):
	"""What is left of a request to read on once the words that only say so are taken out: a book's name, or ""."""
	rest = _clean(rest)
	rest = re.sub(_FROM_WHERE, " ", rest, flags=re.IGNORECASE)
	rest = _AND_READ.sub("", rest)
	rest = re.sub(r"^\s*(?:in|of|with|from)\s+", "", _clean(rest), flags=re.IGNORECASE)
	rest = re.sub(r"\s+(?:in|of|with|from)\s*$", "", rest, flags=re.IGNORECASE)
	return _clean(rest).strip(" ,.\"'")


def wish(message, files=(), reading=False, places=()):
	"""What the user's own message asks of an attached book, e-mail or zip, or of the places kept in books, by plain code;
	None where it asks nothing of them. reading: a part is being read aloud, so that "keep reading" is its next piece
	(chatdocs). places: the names of the books whose place is kept. Never a how-question, never words that make a zip."""
	words = _clean(message)
	if not words or _HOW.search(words) or _MAKES_ZIP.search(words):
		return None
	body = _body(words)
	if not body:
		return None
	files = list(files or ())
	books, mails, zips = _of(files, BOOK), _of(files, EMAIL), _of(files, ZIP)
	places = list(places or ())
	aboutBooks = bool(books or places)

	# Where the reader was in a book, and reading on from there.
	found = _WHERE.match(body)
	if found:
		name = next((value for value in found.group("n1", "n2", "n3", "n4", "n5", "n6", "n7") if value), "")
		if not aboutBooks and (not name or _isRef(name)):
			return None
		item, named = _book(books, name)
		return Wish(WHERE, item=item, name=named, message=words)
	if reading and chatdocs._NEXT.match(words):
		return None
	rest = None
	found = _RESUME_READING.match(body)
	if found:
		rest = found.group("rest") or ""
		if found.group("verb").lower() in ("start", "begin") and not re.search(_FROM_WHERE, rest, re.IGNORECASE):
			rest = None
	if rest is None:
		found = _RESUME_WHERE.match(body)
		if found:
			rest = found.group("rest") or ""
	if rest is None and _RESUME_BOOK.match(body):
		rest = ""
	if rest is not None:
		name = _nameOf(rest)
		if not aboutBooks and (not name or _isRef(name)):
			return None
		item, named = _book(books, name)
		return Wish(RESUME, item=item, name=named, message=words)
	if books and _KEEP.match(body):
		return Wish(KEEP, item=books[-1], message=words)
	if aboutBooks and _PLACES.match(body):
		return Wish(PLACES, message=words)
	if aboutBooks and _FORGET_ALL.match(body):
		return Wish(FORGET_ALL, message=words)
	found = _FORGET.match(body)
	if found and aboutBooks:
		item, named = _book(books, found.group("n") or "")
		return Wish(FORGET, item=item, name=named, message=words)
	if books and _NEXT_CHAPTER.match(body):
		return Wish(CHAPTER_STEP, item=books[-1], step=1, message=words)
	if books and _PREVIOUS_CHAPTER.match(body):
		return Wish(CHAPTER_STEP, item=books[-1], step=-1, message=words)
	for field, pattern in (("author", _AUTHOR), ("title", _TITLE)):
		found = pattern.match(body)
		if found and books:
			ref = next((value for value in found.groupdict().values() if value), "")
			if re.fullmatch(_BOOK_REF, ref or "", re.IGNORECASE) or _only(files, BOOK):
				return Wish(BOOK_FACT, item=books[-1], field=field, message=words)

	# An e-mail.
	if mails:
		for field, pattern in _MAIL:
			found = pattern.match(body)
			if found:
				ref = next((value for value in found.groupdict().values() if value), "")
				if re.fullmatch(_MAIL_REF, ref or "", re.IGNORECASE) or _only(files, EMAIL):
					return Wish(MAIL_FACT, item=mails[-1], field=field, message=words)
		if _ATTACHMENT_COUNT.match(body):
			return Wish(ATTACHMENTS, item=mails[-1], field="count", message=words)
		if _ATTACHMENTS.match(body):
			return Wish(ATTACHMENTS, item=mails[-1], field="list", message=words)
		if _MAIL_INSIDE.match(body):
			return Wish(INSIDE, item=mails[-1], message=words)

	# A zip.
	if zips:
		pointed = _only(files, ZIP)
		for kind, pattern in ((ZIP_COUNT, _ZIP_COUNT), (ZIP_LARGEST, _ZIP_LARGEST), (ZIP_LIST, _ZIP_LIST), (ZIP_FIND, _ZIP_FIND)):
			found = pattern.match(body)
			if not found:
				continue
			groups = found.groupdict()
			ref = next((value for key, value in groups.items() if key.startswith("r") and value), "")
			if not (re.fullmatch(_ZIP_REF, ref or "", re.IGNORECASE) or pointed):
				continue
			what = next((value for key, value in groups.items() if key.startswith("w") and value), "")
			return Wish(kind, item=zips[-1], what=_clean(what).strip(" \"'"), message=words)
		if _ZIP_INSIDE.match(body):
			return Wish(INSIDE, item=zips[-1], message=words)
	return None


# --- What is said when one is attached ---

def _quoted(text):
	return f"“{text}”"


def attachedText(item, place=None, how=None):
	"""The one sentence said when a book, an e-mail or a zip is attached."""
	doc = item.doc
	name = item.name
	if doc.kind == BOOK:
		sentence = f"Attached {name}, an EPUB book"
		if doc.title and doc.title != os.path.splitext(name)[0]:
			sentence += f", {_quoted(doc.title)}"
		if doc.info.get("authors"):
			sentence += " by " + chatdocs._joined(doc.info["authors"])
		sentence += f", of {chatdocs.sizeText(doc)}"
		what = chatdocs.contents(doc)
		sentence += f", with {chatdocs._joined(what)}." if what else "."
	elif doc.kind == EMAIL:
		sentence = f"Attached {name}, an e-mail"
		if doc.info.get("from"):
			sentence += f" from {doc.info['from']}"
		if doc.info.get("subject"):
			sentence += f", {_quoted(doc.info['subject'])}"
		if doc.info.get("date"):
			sentence += f", sent {doc.info['date']}"
		sentence += f", of about {chatdocs._count(chatdocs.wordCount(doc), 'word')}"
		count = len(doc.info.get("attachments") or [])
		sentence += f", with {chatdocs._count(count, 'attachment')}." if count else "."
	else:
		sentence = (f"Attached {name}, a zip file of {chatdocs.sizeText(doc)}, "
			f"{mailModule.sizeWords(doc.info.get('unpacked', 0))} unpacked. Only the list of what is in it was read: nothing "
			"was unpacked. Say what's in the zip to hear it.")
	if doc.warnings:
		sentence += " " + " ".join(doc.warnings)
	if place is not None:
		sentence += " " + placeNote(item, place, how)
	return sentence


# --- Where the reader was in a book ---

def unitTitle(doc, block):
	"""The title of the stretch of a book a block is in ("Part Two, Chapter 3. The Lighthouse"), or ""."""
	made = chaptersModule.units(doc)
	at = chaptersModule.unitAt(doc, block)
	return made[at].title() if at is not None and made else ""


def _where(doc, place):
	"""Where a place is in an attached book, in words."""
	if place.block >= len(doc.blocks):
		return "at its end"
	title = unitTitle(doc, place.block)
	percent = chaptersModule.percent(doc, place.block)
	return (f"in {title}, " if title else "") + f"about {percent} percent of the way through"


def _howNote(place, how):
	if how == bookplaces.RENAMED:
		return f" (you read it as {place.name})"
	if how == bookplaces.CHANGED:
		return (". This copy has changed since, so the place may not fit it; say read chapter and its number to go on "
			"from a chapter")
	return ""


def placeNote(item, place, how=None):
	"""Said when a book whose place is kept is attached: where the reader was, and how to go on."""
	if place.finished():
		return f"You read it to its end on {place.dayWords()}{_howNote(place, how)}."
	said = f"You were reading it on {place.dayWords()}: {_where(item.doc, place)}{_howNote(place, how)}."
	if how != bookplaces.CHANGED:
		said += " Say continue reading to go on from there."
	return said


def whereText(item, place, how=None, others=0):
	"""The answer to "where was I": in an attached book, or in one that is not attached."""
	if place is None:
		name = item.name if item is not None else "that book"
		return (f"No place is kept for {name} yet: it is kept by itself as you read a book aloud here. Say read chapter 1, or "
			"read the book, to begin.")
	if item is not None:
		if place.finished():
			return f"You read {item.name} to its end on {place.dayWords()}{_howNote(place, how)}. Say read chapter 1 to begin again."
		said = f"In {item.name} you were {_where(item.doc, place)}, on {place.dayWords()}{_howNote(place, how)}."
		if how != bookplaces.CHANGED:
			said += " Say continue reading to go on from there."
		return said
	stem = os.path.splitext(place.name)[0]
	if place.finished():
		said = f"You read {place.name} to its end on {place.dayWords()}."
	else:
		said = (f"In {place.name} you were about {place.percent()} percent of the way through, on {place.dayWords()}. "
			f"Say continue reading {stem} to attach it and go on, or attach it with Control+O.")
	if others:
		said += (f" Places are kept in {others} other {'book' if others == 1 else 'books'} too; say which books have you kept "
			"my place in to hear them.")
	return said


def placesText(places, files=()):
	"""The places kept, the newest first; a book attached is said with its chapter."""
	if not places:
		return "No place in a book is kept. A place is kept by itself as you read an EPUB book aloud here."
	lines = []
	for place in places:
		item = next((one for one in files if getattr(one, "bookId", None) and one.bookId.get("sha256") == place.sha256), None)
		if place.finished():
			where = "read to its end"
		elif item is not None:
			where = _where(item.doc, place)
		else:
			where = f"about {place.percent()} percent of the way through"
		lines.append(f"{place.name}: {where}, on {place.dayWords()}.")
	head = f"Your place is kept in {chatdocs._count(len(places), 'book')}:"
	return (head + "\n" + "\n".join(lines) + "\nTo forget one, say forget my place in and the book's name; to forget all of "
		"them, say forget all my places.")


def forgotText(place):
	return f"Forgot your place in {place.name}."


def notKeptText(name):
	return f"No place is kept for {name}."


def forgotAllText(count):
	if not count:
		return "No place in a book was kept."
	return f"Forgot your places in {chatdocs._count(count, 'book')}."


FORGET_ALL_QUESTION = "Forget where you were in every book, {count} in all? This cannot be undone."
FORGET_ALL_CHOICES = ("Yes, forget them all", "No")
NOTHING_FORGOTTEN = "Nothing was forgotten."
NO_BOOK = ("No EPUB book is attached. Attach one with Control+O, or say continue reading and the book's name to find it in "
	"your own folders.")
SEVERAL = "More than one book is called {name}. Which one?"
NONE_OF_THEM = "None of them"
NOT_CHOSEN = "No book was chosen, so nothing was read."
WHICH_PLACE = "Your place is kept in more than one book of that name. Which one should be forgotten?"
NOT_FOUND = ("VisionClaw could not find {name} in your own folders. Attach it with Control+O, then say continue reading.")


def keepText(item, place, kept):
	"""Said for "save my place"."""
	if place is None:
		return (f"Nothing of {item.name} has been read aloud yet, so there is no place to keep. Your place is kept by itself as "
			"you read it aloud.")
	return (f"Your place in {item.name} is kept: {_where(item.doc, place)}. It is kept by itself as you read, so say continue "
		"reading in any chat to go on." if kept else f"Your place in {item.name} is kept already: {_where(item.doc, place)}.")


def resumeAnswer(item, block, char=0, head=""):
	"""(the answer, a chatdocs.Reading or None): a book read on from a place (a block's index and a character of its line) to
	the end of the stretch it is in, its first piece. head: words before the stretch's title ("Next chapter")."""
	doc = item.doc
	if block >= len(doc.blocks):
		return f"You have read {item.name} to its end. Say read chapter 1 to begin again.", None
	made = chaptersModule.units(doc)
	at = chaptersModule.unitAt(doc, block)
	if at is None or not made:
		return f"{item.name} has no text to read.", None
	unit = made[at]
	blocks = list(doc.blocks[block:unit.end])
	parts, starts, end = chatdocs.piecesAt(item, blocks, firstChar=char)
	title = unit.title() or "the beginning"
	reading = chatdocs.Reading(item, title, parts, blocks, starts, end)
	middle = (block, char) != (unit.start, 0)
	reading.title = (f"{head}: " if head else "") + title + (", from where you left off" if middle else "") + f", in {item.name}"
	return chatdocs.nextAnswer(reading), reading


def firstUnit(doc):
	"""The index of the first stretch of a book that is not what comes before its chapters (a cover, a contents page)."""
	made = chaptersModule.units(doc)
	for at, unit in enumerate(made):
		if unit.titles and all(chaptersModule.isFront(title) for title in unit.titles):
			continue
		if not unit.titles and at == 0 and len(made) > 1:
			# What comes before the first entry of the contents.
			continue
		return at
	return 0


def unitHeard(doc, block, char=0):
	"""The index of the stretch of a book heard last, from where the reader is now: a place at the very start of a stretch
	means the one before it was read to its end (-1 where that is the first: nothing heard); a place past the end, the
	last. None for a book with no text."""
	made = chaptersModule.units(doc)
	if not made:
		return None
	if block >= len(doc.blocks):
		return len(made) - 1
	at = chaptersModule.unitAt(doc, block)
	if at is None:
		return None
	if not char and block == made[at].start:
		return at - 1
	return at


def stepAnswer(item, heard, step):
	"""(the answer, a Reading or None): the next or the previous chapter after the stretch heard last (unitHeard; None or
	-1 where nothing was heard yet, and the next chapter is then the first)."""
	doc = item.doc
	made = chaptersModule.units(doc)
	if not made:
		return f"{item.name} has no chapters.", None
	if heard is None or heard < 0:
		if step < 0:
			return f"Nothing of {item.name} has been read yet, so there is no chapter before. Say read chapter 1 to begin.", None
		target = firstUnit(doc)
	else:
		target = heard + step
	if target < 0:
		return f"There is no chapter before {made[0].title() or 'the first'} in {item.name}.", None
	if target >= len(made):
		return f"There is no chapter after {made[-1].title() or 'the last'} in {item.name}: the book ends there.", None
	return resumeAnswer(item, made[target].start, 0, head="Next chapter" if step > 0 else "Previous chapter")


def endNote(item, reading):
	"""Said after the last piece of a stretch of a book: the next chapter's title, and how to go on."""
	position = chatdocs.positionOf(reading)
	if position is None:
		return ""
	block = position[0]
	if block >= len(item.doc.blocks):
		return "That is the end of the book."
	title = unitTitle(item.doc, block)
	return f"Your place is kept. Say continue reading for {title}." if title else "Your place is kept. Say continue reading to go on."


# --- Books, e-mails and zips: what plain code says of them ---

def bookFact(item, field):
	doc = item.doc
	if field == "author":
		authors = doc.info.get("authors") or []
		if not authors:
			return f"{item.name} does not say who wrote it."
		return f"{doc.title or item.name} is by {chatdocs._joined(authors)}, as the book itself says."
	if doc.title and doc.title != item.name:
		return f"The book is called {_quoted(doc.title)}, as it says itself."
	return f"{item.name} gives no title of its own."


_FIELD_WORDS = {"from": "From", "to": "To", "cc": "Cc", "date": "Date", "subject": "Subject"}


def mailFact(item, field):
	value = item.doc.info.get(field) or ""
	name = item.name
	if not value:
		if field == "cc":
			return f"{name} has no Cc line, so no one else was sent a copy that the e-mail shows."
		return f"{name} has no {_FIELD_WORDS[field]} line."
	return {"from": f"It is from {value}.", "to": f"It was sent to {value}.", "cc": f"Copies went to {value}.",
		"date": f"It was sent on {value}.", "subject": f"Its subject is {_quoted(value)}."}[field]


def attachmentsText(item, field="list"):
	found = item.doc.info.get("attachments") or []
	name = item.name
	if not found:
		return f"{name} has no attachments."
	head = f"{name} has {chatdocs._count(len(found), 'attachment')}"
	if field == "count":
		return head + "."
	return head + ":\n" + "\n".join(f"{one['name']}, {mailModule._kindWords(one)}, {mailModule.sizeWords(one['size'])}"
		for one in found)


def insideText(item):
	"""What VisionClaw does not do with an e-mail's attachment or a zip's file, and how the user does it."""
	if item.doc.kind == EMAIL:
		found = item.doc.info.get("attachments") or []
		names = ", ".join(one["name"] for one in found)
		if not found:
			return f"{item.name} has no attachments."
		return (f"VisionClaw lists the attachments of {item.name} but does not open or save them: {names}. To read one, save "
			"it from your e-mail program and attach it here with Control+O.")
	return (f"VisionClaw only lists what is in {item.name}; it does not unpack it. To unpack it, go to it in File Explorer, "
		"press Shift+F10 or the Applications key, choose Extract All, and press Enter; then attach the file you want here "
		"with Control+O.")


def zipCountText(item):
	info = item.doc.info
	said = f"{item.name} holds {chatdocs._count(info.get('files', 0), 'file')} in {chatdocs._count(info.get('folders', 0), 'folder')}"
	if info.get("locked"):
		said += f"; {info['locked']} of them {'is' if info['locked'] == 1 else 'are'} locked with a password"
	if info.get("empty"):
		said += f"; {chatdocs._count(len(info['empty']), 'folder')} {'is' if len(info['empty']) == 1 else 'are'} empty"
	return said + "."


_KIND_WISHES = (
	(r"pdfs?|pdf\s+files?", ("PDF",)),
	(r"pictures?|photos?|photographs?|images?|jpe?gs?|pngs?", ("a picture",)),
	(r"videos?|movies?|films?|clips?", ("a video",)),
	(r"sounds?|sound\s+files?|music|songs?|audio(?:\s+files?)?|mp3s?|recordings?", ("a sound file",)),
	(r"word\s+(?:documents?|files?)|docx|documents?", ("Word", "LibreOffice Writer", "text", "Markdown", "PDF", "web page")),
	(r"spreadsheets?|excel\s+files?|workbooks?|xlsx", ("Excel", "LibreOffice Calc", "CSV")),
	(r"presentations?|powerpoints?|slide\s*shows?|pptx", ("PowerPoint", "LibreOffice Impress")),
	(r"text\s+files?|txt", ("text",)),
	(r"programs?|apps?|exe\s+files?|exes?|scripts?", ("a program or script",)),
	(r"zips?|zip\s+files?|archives?", ("zip", "an archive")),
	(r"books?|e-?books?|epubs?", ("EPUB book",)),
	(r"e-?mails?|messages?", ("e-mail",)),
)


def zipFindText(item, what):
	"""The files of a zip of a kind named ("PDF", "pictures"), else whose names hold the words."""
	entries = item.doc.info.get("entries") or []
	asked = re.sub(r"^(?:(?:the|a|an|any)\s+)?", "", _clean(what), flags=re.IGNORECASE).strip(" ?.!")
	found, kindAsked = [], None
	for words, kinds in _KIND_WISHES:
		if re.fullmatch(rf"(?:{words})(?:\s+files?)?", asked, re.IGNORECASE):
			kindAsked = asked
			found = [one for one in entries if any(kind.lower() in one["kind"].lower() for kind in kinds)]
			break
	if kindAsked is None:
		want = [word for word in re.findall(r"[a-z0-9]+", asked.lower()) if word not in ("file", "files", "called", "named")]
		found = [one for one in entries if want and all(word in one["name"].lower() for word in want)]
	label = kindAsked or asked
	if not found:
		return f"{item.name} has no file {'of the kind ' if kindAsked else 'called '}{label}." if label else f"Say what to look for in {item.name}."
	lines = [(f"{one['folder']}/" if one["folder"] else "") + f"{one['name']}, {mailModule.sizeWords(one['size'])}" for one in found]
	return f"{item.name} has {chatdocs._count(len(found), 'file')} that {'are' if len(found) != 1 else 'is'} {'of the kind ' if kindAsked else 'called '}{label}:\n" + "\n".join(lines)


def zipLargestText(item, count=3):
	entries = sorted(item.doc.info.get("entries") or [], key=lambda one: one["size"], reverse=True)
	if not entries:
		return f"{item.name} holds no files."
	first = entries[0]
	said = (f"The largest file in {item.name} is {first['name']}, {mailModule.sizeWords(first['size'])}"
		+ (f", in the folder {first['folder']}" if first["folder"] else "") + ".")
	others = entries[1:count]
	if others:
		said += " Then " + "; ".join(f"{one['name']}, {mailModule.sizeWords(one['size'])}" for one in others) + "."
	return said


def listWish(item):
	"""What a zip's list is, read aloud as Phase 2b reads a whole file, in pieces."""
	got = chatdocs.Wish(chatdocs.READ, part=(chatdocs.WHOLE, None), file=item)
	got.named = True
	return got
