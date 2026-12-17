# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a scanned PDF made into an accessible document in the VisionClaw chat, as plain logic (Group 8a, idea 4 of
# docs/PLAN-chatbot.md): "make this scanned PDF accessible", "turn this scan into a Word document", "convert lease.pdf to
# Markdown", "make pages 2 to 4 of this scan into a Word document called Minutes". What the user's own message asks is read
# by plain code (wish), never from a line of a file, a page or an answer: the scan (a PDF, or a picture of a page), the
# kind of file (a Word document, a LibreOffice Writer document, a Markdown file, a web page or a text file, made with Phase
# 7a's writer; a PDF is never made), its name, its folder, and which pages.
#
# The pages that are pictures are read by NVDA's OCR, and the parts OCR read nothing in (a drawing, a stamp) by the model
# that sees, said in the document to be the model's (chatwork.py, as Phase 3 reads a scanned page); the pages are put back
# into headings, paragraphs, lists and tables by plain code (claw/documents/scan.py); a page whose text the file holds is
# taken as it is. Everything the user is told is said here: the question before (the kind, the file, where it goes, how
# many pages and about how long), and what was made, that it was read from pictures and may hold mistakes, and what was
# left out. A PDF made accessible with idea 3's words ("fix them" after its check, "make this PDF accessible") is made this
# way: a PDF is never changed. No NVDA imports.

import os
import re

from . import chataccess, chatdocs, chatfolder, chatpics, chatsave
from .documents import write

# What can be made into a document: a PDF, and a picture of a page.
PICTURES = tuple(chatpics.READABLE)
CONVERTIBLE = (".pdf",) + PICTURES
# The kinds it is made as: documents of Phase 7a (a spreadsheet of the tables is idea 6's).
KINDS = (".docx", ".odt", ".md", ".html", ".txt")
# The kinds offered where the words name none, the first is the one people use most.
OFFERED = (".docx", ".odt", ".md")


class Wish:
	"""What a message asks. item: the attached file the words mean, or None; name: a file's name the words give that is
	not attached ("" where none). ending: the kind (KINDS), "" where the words name none. unsupported: a kind VisionClaw does
	not make that the words name ("PDF"), "" where none. newName: the new file's name, without its ending ("" for none).
	folder: one of the user's own folders by its key ("desktop"), inside: a folder inside them by its name ("Taxes").
	pages: (first, last), or None for all. after: the message comes right after an accessibility check of the file."""

	__slots__ = ("item", "name", "ending", "unsupported", "newName", "folder", "inside", "pages", "after", "checkedPath",
		"message")

	def __init__(self, item=None, name="", ending="", unsupported="", newName="", folder="", inside="", pages=None,
			after=False, checkedPath="", message=""):
		self.item, self.name, self.ending, self.unsupported = item, name, ending, unsupported
		self.newName, self.folder, self.inside, self.pages = newName, folder, inside, pages
		self.after, self.checkedPath, self.message = after, checkedPath, message

	def __repr__(self):
		return f"Wish({described(self)!r})"


def described(found):
	"""What was read, as plain values, for the tests and the evaluation script."""
	if found is None:
		return None
	said = {"file": found.item.name if found.item is not None else (found.name or os.path.basename(found.checkedPath or "")),
		"ending": found.ending, "unsupported": found.unsupported, "name": found.newName, "folder": found.folder or found.inside,
		"pages": list(found.pages) if found.pages else None}
	if found.name and found.item is None:
		said["named"] = True
	return said


# --- What the words ask ---

def _clean(text):
	return " ".join(str(text or "").replace("’", "'").replace("“", '"').replace("”", '"').split())


_ENDINGS = r"(?:pdf|png|jpe?g|bmp|gif|webp|tiff?)"
_FILE_NAME = re.compile(rf"(?P<name>(?:[\w'()&-]+\s+){{0,4}}[\w'()&-]+\.{_ENDINGS})\b", re.IGNORECASE)
_LEAD_WORDS = re.compile(
	r"^(?:(?:please|can|could|would|will|you|i|i'd|like|want|need|make|turn|convert|change|transform|ocr|save|export|put|"
	r"get|extract|rebuild|recreate|type|up|copy|write|produce|create|give|me|the|my|a|an|this|that|of|from|scanned|scan|text|"
	r"accessible|readable|version|copy|file|document|called|named|and|into|to|as|in|on)\s+)+",
	re.IGNORECASE)
# Words that name the scan, a PDF or a picture of a page.
_SCAN = re.compile(r"\b(?:scans?|scanned|ocr|ocr'?d)\b", re.IGNORECASE)
_PDF = re.compile(r"\bpdfs?\b", re.IGNORECASE)
_PICTURE = re.compile(r"\b(?:pictures?|photos?|photographs?|images?|snapshots?|screenshots?|jpe?gs?|pngs?)\b", re.IGNORECASE)
# "this" alone, or "this" with a word for a document, means the attached file; "that" and "it" alone are the last answer's
# (Phase 7a: "make that into a Word document" saves the answer).
_THIS = re.compile(
	r"\b(?:this|these)(?!\s+(?:chat|chats|answer|answers|reply|replies|response|responses|conversation|list|table|poem|story|"
	r"message|messages|text|summary|translation|presentation|presentations|slides?|slideshow|deck|spreadsheet|workbook|sheet|"
	r"word\s+document|program|app|window|website|folder))(?:\s+(?:document|doc|file|page|pages|letter|form|leaflet|flyer|"
	r"handout|receipt|notice|menu|one))?\b|\bthe\s+(?:document|file|pages|letter|form|leaflet|flyer|handout|receipt|notice|"
	r"menu)\b", re.IGNORECASE)
# Saving: "save this as a Word document" saves the chat's last answer (Phase 7a); a scan is saved as a document only where
# the words name the scan, a PDF, a picture or the file.
_SAVING = re.compile(r"\b(?:save|saving|export|exporting|store|keep|put|copy)\b", re.IGNORECASE)
_CONVERTING = re.compile(
	r"\b(?:make|makes|making|turn|turning|convert|converting|change|transform|ocr|get|extract|rebuild|recreate|re-create|"
	r"type\s+up|redo|reformat|produce|create|give\s+me|need|want|like|fix)\b", re.IGNORECASE)
_VERB = re.compile(
	r"\b(?:make|makes|making|turn|turning|convert|converting|change|transform|ocr|save|export|put|get|extract|rebuild|"
	r"recreate|re-create|type\s+up|redo|reformat|produce|create|give\s+me|need|want|like|fix)\b", re.IGNORECASE)
# A kind of document, with the words people put before it ("a searchable PDF", "a proper document", "an accessible Word
# document"). The kinds' own words are Phase 7a's (claw/chatsave.py).
_ADJECTIVES = (r"(?:(?:new|proper|accessible|searchable|readable|editable|plain|real|nice|clean|simple|tagged|normal|regular|"
	r"word-?processing|text-based|typed|digital)\s+)*")
_DOCUMENT_KINDS = [(ending, words) for ending, words in chatsave._KIND_WORDS if ending in KINDS]
_SHEET_KINDS = [(ending, words) for ending, words in chatsave._KIND_WORDS if ending in chatsave.SHEETS + chatsave.SLIDES]
_UNMADE = list(chatsave._UNMADE[:3])
_KIND_TEXT = "|".join(f"(?:{words})" for _ending, words in _DOCUMENT_KINDS)
_SHEET_TEXT = "|".join(f"(?:{words})" for _ending, words in _SHEET_KINDS) + r"|spreadsheets?|workbooks?|presentations?|slides?"
_UNMADE_TEXT = "|".join(f"(?:{words})" for _name, words in _UNMADE)
_FAMILY = (r"documents?|docs?|files?|text|something\s+(?:i|my\s+screen\s*reader|a\s+screen\s*reader|nvda)\s+can\s+read")
_INTO = r"(?:into|in\s+to|to|as|out\s+of)"
# "in" names a kind only where a kind of file follows it ("I need this scan in Word"); "in the document" is a place.
_TARGET = re.compile(
	rf"\b{_INTO}\s+(?:an?\s+|the\s+)?{_ADJECTIVES}(?P<kind>{_KIND_TEXT}|{_UNMADE_TEXT}|{_SHEET_TEXT}|{_FAMILY})\b"
	rf"|\bin\s+(?:an?\s+)?{_ADJECTIVES}(?P<inKind>{_KIND_TEXT}|{_UNMADE_TEXT})(?:\s+format)?\b(?!\s+folder)",
	re.IGNORECASE)
# "a Word version of this PDF", "a text version of the scanned receipt", "an accessible document out of this PDF", "a web
# page of the scanned leaflet": the kind first.
_KIND_FIRST = re.compile(
	rf"\b(?:an?\s+|the\s+)?{_ADJECTIVES}(?P<kind>{_KIND_TEXT}|{_UNMADE_TEXT}|{_SHEET_TEXT}|documents?|docs?)\s+"
	r"(?:(?:version|copy|file|document)\s+)?(?:of|from|out\s+of)\b", re.IGNORECASE)
_ACCESSIBLE = re.compile(
	r"\b(?:accessible|readable|screen[\s-]?reader[\s-]friendly|searchable)\b|\b(?:proper|real)\s+document\b", re.IGNORECASE)
_HOW = re.compile(
	r"^\W*(?:(?:please\s+)?(?:tell|show|teach)\s+me\s+how\b|how\s+(?:do|does|can|could|would|should|to|is|are|accessible)\b|"
	r"how\s+i\b|why\b|what\s+(?:is|are|does|do)\b|what's\b|whats\b|explain\b|define\b|where\s+(?:do|can|is)\b|"
	r"is\s+(?:this|the|it|my)\b|are\s+(?:these|the|there)\b|does\b|do\s+(?:all|any|the)\b|should\s+i\b|shall\s+i\b|"
	r"would\s+it\b|which\b)",
	re.IGNORECASE)
# What another job of the chat does with a scan: read it, summarize it, describe it, check it, compare it, ask about it.
_OTHER_JOB = re.compile(
	r"^\W*(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?(?:read|summari[sz]e|describe|check|compare|"
	r"tell\s+me|list|count|translate|explain|search|find)\b", re.IGNORECASE)
# Captions or descriptions of photos (Group 8b, idea 13, claw/chatphotos.py): never a scan made into a document.
_CAPTIONS = re.compile(r"\bcaptions?\b|\bcaption\s+(?:these|the|them|my|all)\b|\b(?:photo|picture|image)\s+descriptions?\b",
	re.IGNORECASE)
_PAGES = re.compile(
	r"\b(?:only\s+|just\s+)?pages?\s+(?P<first>\d{1,4})(?:\s*(?:to|through|thru|until|till|-|–|and)\s*(?P<last>\d{1,4}))?\b"
	r"|\bthe\s+first\s+(?P<count>\d{1,4}|two|three|four|five|six|seven|eight|nine|ten)\s+pages\b", re.IGNORECASE)
_COUNTS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_NAME = re.compile(
	r"\b(?:called|named|call\s+it|name\s+it)\s+(?P<name>\"[^\"]+\"|'[^']+'|[\w][\w' &()-]{0,60}?)"
	r"(?=\s+(?:and|in|into|on|to|please|for)\b|[.,!?]|\s*$)", re.IGNORECASE)
_OWN = re.compile(
	r"\b(?:in|into|on|to|onto)\s+(?:my\s+|the\s+)?(?P<own>desktop|documents(?:\s+folder)?|downloads(?:\s+folder)?|"
	r"pictures(?:\s+folder)?|music(?:\s+folder)?|videos(?:\s+folder)?)\b", re.IGNORECASE)
_INSIDE = re.compile(r"\b(?:in|into|to)\s+(?:my|the)\s+(?P<name>[\w' &-]{1,40}?)\s+folder\b", re.IGNORECASE)
_ORDINAL = re.compile(
	r"\bthe\s+(?P<which>first|second|third|1st|2nd|3rd|last)\s+(?:one|file|document|doc|attachment|pdf|picture|scan)\b",
	re.IGNORECASE)
# A program, a window or a website is no file: "make the PDF reader accessible".
_PROGRAM = re.compile(
	r"\bpdf\s+(?:reader|viewer|app|program|software|editor|printer|tools?)\b|(?<!screen )(?<!screen-)(?<!screen)\breader\b|"
	r"\b(?:viewer|program|app|application|"
	r"website|web\s*site|window|desktop\s+(?:icons?|itself)|computer|browser|screen\s+curtain)\b", re.IGNORECASE)
_TWO = re.compile(r"\b(?:both|all|each|every)\s+(?:of\s+)?(?:the\s+|these\s+|my\s+)?(?:scans|pdfs|files|pictures|documents)\b",
	re.IGNORECASE)
# Right after an accessibility check of a PDF: "fix it", "fix them", "make an accessible copy (of it)".
_AFTER = re.compile(
	r"^\W*(?:(?:yes|yeah|yep|ok(?:ay)?|sure|please|right)\W+)*(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?"
	r"(?:go\s+ahead\s+and\s+)?(?:fix|repair|correct|make\s+(?:an?\s+)?accessible\s+(?:copy|version|document)|make\s+it\s+"
	r"accessible|do\s+it|make\s+one|make\s+the\s+copy)\b", re.IGNORECASE)


def _ownKey(words):
	words = words.lower().split()[0]
	return {"desktop": "desktop", "documents": "documents", "downloads": "downloads", "pictures": "pictures",
		"music": "music", "videos": "videos"}.get(words, "")


def convertible(name):
	return os.path.splitext(str(name or ""))[1].lower() in CONVERTIBLE


def _kindOf(text):
	"""(ending, unsupported, sheet) of a kind's words."""
	text = " ".join(text.lower().split())
	for ending, words in _DOCUMENT_KINDS:
		if re.fullmatch(words, text, re.IGNORECASE):
			return ending, "", False
	for name, words in _UNMADE:
		if re.fullmatch(words, text, re.IGNORECASE):
			return "", name, False
	if re.fullmatch(_SHEET_TEXT, text, re.IGNORECASE):
		return "", "", True
	return "", "", False


def _fileNamed(words, files):
	"""(the attached item the words name by its whole name, or a file's name the words give that is not attached)."""
	low = words.lower()
	for item in files:
		if item.name.lower() in low:
			return item, ""
	for found in _FILE_NAME.finditer(words):
		name = _LEAD_WORDS.sub("", found.group("name")).strip()
		if name:
			match = next((item for item in files if item.name.lower() == name.lower()), None)
			return (match, "") if match is not None else (None, name)
	return None, ""


def _meant(words, files):
	"""The attached file that can be made into a document the words mean: by its place among the attached files, by a word
	of its own name, by its kind (a PDF, a picture), or the only one; None where the words do not tell among several."""
	found = _ORDINAL.search(words)
	if found and files:
		index = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "last": -1}[found.group("which").lower()]
		if -len(files) <= index < len(files):
			return files[index] if convertible(files[index].name) else None
	can = [item for item in files if convertible(item.name)]
	if len(can) == 1:
		return can[0]
	if not can:
		return None
	named = chatdocs.namedFile(words, can)
	if named is not None:
		return named
	if _SCAN.search(words):
		scans = [item for item in can if re.search(r"scan", item.name, re.IGNORECASE)]
		if len(scans) == 1:
			return scans[0]
	if _PDF.search(words):
		pdfs = [item for item in can if item.name.lower().endswith(".pdf")]
		if len(pdfs) == 1:
			return pdfs[0]
	if _PICTURE.search(words):
		pictures = [item for item in can if item.name.lower().endswith(PICTURES)]
		if len(pictures) == 1:
			return pictures[0]
	return None


def _pages(words):
	found = _PAGES.search(words)
	if not found:
		return None
	if found.group("count"):
		count = found.group("count").lower()
		last = _COUNTS.get(count) or int(count)
		return (1, last) if last >= 1 else None
	first = int(found.group("first"))
	last = int(found.group("last")) if found.group("last") else first
	if first < 1 or last < first:
		return None
	return first, last


def _where(words, found):
	"""The new file's name and folder, as the words give them."""
	named = _NAME.search(words)
	if named:
		name = named.group("name").strip().strip("\"'").strip()
		found.newName = re.sub(rf"\.(?:{'|'.join(ending[1:] for ending in KINDS)})$", "", name, flags=re.IGNORECASE)
	own = _OWN.search(words)
	if own:
		found.folder = _ownKey(own.group("own"))
	inside = _INSIDE.search(words)
	if inside and not found.folder:
		name = inside.group("name").strip()
		key = _ownKey(name) if name.lower().split()[0] in ("desktop", "documents", "downloads", "pictures", "music", "videos") \
			else ""
		if key:
			found.folder = key
		else:
			found.inside = name


def wish(message, files=(), checkedPath=""):
	"""What the user's own message asks of making a scan into a document, or None. checkedPath: the file the chat's last
	turn checked for accessibility, where it did ("fix it" then means its accessible copy, where it is a PDF or a picture).
	A question how something is done, reading, summarizing, describing, checking or comparing a scan, and saving the chat's
	last answer are none of it; so is a spreadsheet of its tables (idea 6) and more than one file at once."""
	words = _clean(message)
	if not words:
		return None
	files = list(files or ())
	if checkedPath and convertible(checkedPath) and _AFTER.search(words) and not _HOW.search(words):
		item = next((one for one in files if one.path == checkedPath), None)
		found = Wish(item=item, after=True, checkedPath=checkedPath, message=words)
		if item is None:
			found.name = os.path.basename(checkedPath)
		_where(words, found)
		found.pages = _pages(words)
		return found
	if _HOW.search(words) or _OTHER_JOB.search(words) or _TWO.search(words) or _CAPTIONS.search(words):
		return None
	if not _VERB.search(words):
		return None
	item, name = _fileNamed(words, files)
	if name and not convertible(name):
		return None
	if item is not None and not convertible(item.name):
		return None
	if item is None and not name and _PROGRAM.search(words):
		return None
	target = _TARGET.search(words) or _KIND_FIRST.search(words)
	# The words that name what is made into a document: the kind asked for is not one of them ("save the document as a PDF").
	source = (words[:target.start()] + " " + words[target.end():]) if target else words
	scanWords = bool(_SCAN.search(source) or _PDF.search(source) or _PICTURE.search(source))
	this = bool(_THIS.search(source))
	if not (item is not None or name or scanWords or this):
		return None
	if _SAVING.search(words) and not _CONVERTING.search(words) and not (item is not None or name or scanWords):
		# "Save this as a Word document": the chat's last answer (Phase 7a).
		return None
	ending, unsupported, sheet = ("", "", False)
	if target:
		ending, unsupported, sheet = _kindOf(target.groupdict().get("kind") or target.groupdict().get("inKind") or "")
	if sheet:
		# Its tables in a spreadsheet: idea 6's.
		return None
	accessible = bool(_ACCESSIBLE.search(words))
	if not (target or accessible):
		return None
	if item is None and not name:
		item = _meant(words, files)
		if item is None and not scanWords:
			# "this" means an attached scan, PDF or picture; with none of them attached, or several the words do not tell
			# among, it is no scan ("turn this into an odt" beside a Word document).
			return None
		# With scan words and several scans the words do not tell among, the user is asked which; with none attached, the
		# user is told to attach one.
	found = Wish(item=item, name=name, ending=ending, unsupported=unsupported, message=words)
	_where(words, found)
	found.pages = _pages(words)
	return found


def fromAccess(access, files=(), checkedPath=""):
	"""Idea 3's wish to fix a document's accessibility made this way, where the document is a PDF or a picture of a page
	(a PDF is never changed: its accessible copy is a document made from it); None for any other document."""
	if access is None or getattr(access, "kind", "") != chataccess.FIX:
		return None
	item = getattr(access, "item", None)
	name = getattr(access, "name", "") or ""
	if item is not None:
		if not convertible(item.name):
			return None
		return Wish(item=item, message=access.message)
	if name:
		if not convertible(name):
			return None
		return Wish(name=name, message=access.message)
	if getattr(access, "after", False) and checkedPath and convertible(checkedPath):
		item = next((one for one in files if one.path == checkedPath), None)
		return Wish(item=item, name="" if item is not None else os.path.basename(checkedPath), after=True,
			checkedPath=checkedPath, message=access.message)
	return None


# --- What the model is asked ---

# Where OCR cannot be used, the model that sees reads a whole page; what it writes is put in the document said to be the
# model's. No example (CLAUDE.md).
WHOLE_QUESTION = ("This is a picture of a page. Write out every word on it exactly as it is written, in the order it is read, "
	"with an empty line between paragraphs. Do not describe the page, do not add anything, and do not guess a word you cannot "
	"read.")
WHOLE_TOKENS = 1500


# --- What is said ---

YES, NO = "Yes", "No"
AS_KIND = "Yes, as {kind}"
NOT_MADE = "All right, nothing was made."
NO_SOURCE = ('Attach the scan, the PDF or the picture of the page first (Control+O), or say its name, as in: turn scan.pdf into a '
	"Word document. Nothing was made.")
NOT_CONVERTIBLE = ('"{name}" is no PDF and no picture of a page. VisionClaw makes an accessible document of a scanned PDF, a PDF or '
	"a picture of a page. Nothing was made.")
NOT_FOUND = 'No file called "{name}" was found in your own folders. Nothing was made.'
SEVERAL = 'Several files are called "{name}". Which one?'
WHICH = "Which file should be made into a document?"
NONE_OF_THEM = "None of them"
NOT_CHOSEN = "No file was chosen, so nothing was made."
LOCKED = '"{name}" is locked with a password. Attach it to the chat and give the password when asked, then ask again.'
UNREADABLE = '"{name}" could not be read: {why}'
CANNOT = "VisionClaw cannot make a {kind} file."
MAKES = "It makes a Word document, a LibreOffice Writer document, a Markdown file, a web page or a text file of it. Nothing was made."
NO_PAGES = '"{name}" has {count}. Nothing was made.'
NOTHING_IN_IT = '"{name}" has no pages VisionClaw could read anything in. Nothing was made.'
NO_FOLDERS = "VisionClaw could not find your own folders, so nothing was made."
ONLY_OWN = ("VisionClaw makes the new file only in your own folders: Desktop, Documents, Downloads, Pictures, Music and Videos, "
	"and the folders inside them. Nothing was made.")
NOT_WRITTEN = "It could not be made: {reason}"
OCR_NOTE = "The words were read from pictures of the pages by OCR and may hold mistakes: check names, numbers and amounts against the original."
PICTURE_OCR_NOTE = "The words were read from the picture by OCR and may hold mistakes: check names, numbers and amounts against the original."
HEADER_ROW_NOTE = "The first row of each table was taken as its header row."
PAGE_NUMBERS_NOTE = "The page numbers were left out."
OPEN_OFFER = 'Say "open it" to open it.'
UNDO_NOTE = 'Saying "undo that" moves it to the Recycle Bin.'
SCAN_OFFER = ('Say "make an accessible copy" to have VisionClaw make a Word document of it, with headings, lists and tables, its '
	"pages that are pictures read with OCR.")


def kindsText(ending):
	return write.kindName(ending)


def pagesWords(count):
	return "1 page" if count == 1 else f"{count} pages"


def _are(count):
	return "is" if count == 1 else "are"


def _has(count):
	return "has" if count == 1 else "have"


def _its(count):
	return "its" if count == 1 else "their"


def _their(count):
	return "its picture" if count == 1 else "their pictures"


def _pagesList(numbers):
	numbers = list(numbers)
	if len(numbers) == 1:
		return f"page {numbers[0]}"
	return "pages " + ", ".join(str(one) for one in numbers[:-1]) + f" and {numbers[-1]}"


def copyStem(name):
	return chataccess.copyStem(name)


def questionText(source, file, place, ending, scanned, textPages, seconds, notes=(), picture=False):
	"""The question before the document is made. file: its name, with its ending where the kind is known. scanned: how many
	pages are read from their pictures; textPages: how many have their text in the file."""
	kind = kindsText(ending) if ending else "an accessible document"
	said = [f'Make {kind} of "{source}", "{file}", in {place}?']
	if picture:
		said.append("The picture is read with OCR, and what OCR cannot read, such as a drawing, by the model.")
	elif scanned:
		read = ((f"Its {pagesWords(scanned)} are" if scanned > 1 else "Its page is") + f" read from {_their(scanned)} with OCR"
			if not textPages else
			f"{pagesWords(textPages)} {_has(textPages)} {_its(textPages)} text in the file, and {pagesWords(scanned)} "
			f"{_are(scanned)} read from {_their(scanned)} with OCR")
		said.append(f"{read}, which may take {chatfolder.howLong(seconds)}; what OCR cannot read, such as a drawing, is read by "
			"the model.")
	else:
		said.append("Its text is in the file, so nothing is read from pictures.")
	if scanned or picture:
		said.append("Words read with OCR may hold mistakes.")
	said.extend(note for note in notes if note)
	said.append("The original is not changed.")
	if not ending:
		said.append("Which kind of file?")
	return " ".join(said)


def choicesFor(ending):
	if ending:
		return [YES, NO]
	return [AS_KIND.format(kind=kindsText(kind)) for kind in OFFERED] + [NO]


def noteText(source, today, scanned, picture=False):
	"""The document's own first paragraph: how it was made, and that it may hold mistakes."""
	if picture:
		return (f'Made by VisionClaw on {today} from the picture "{source}". The words were read by OCR and may hold mistakes; '
			"check names, numbers and amounts against the original.")
	if scanned:
		return (f'Made by VisionClaw on {today} from the pictures of the pages of "{source}". The words were read by OCR and may '
			"hold mistakes; check names, numbers and amounts against the original.")
	return f'Made by VisionClaw on {today} from "{source}", from the text the file holds.'


def stoppedText(done, total, kept=True):
	"""Said where the user stopped the reading: nothing was made. kept: the pages read stay with the attached file."""
	if not done:
		return "Stopped before any page was read from its picture, so nothing was made."
	read = f"{done} of {total} pages" if total > 1 else "the page"
	return (f"Stopped after reading {read} from {'their pictures' if total > 1 else 'its picture'}, so nothing was made." + (
		" The pages read stay read: ask again to go on from where it stopped." if kept else ""))


def doneText(file, place, ending, source, pages, counts, readSaid, rebuilt, picture=False, scanned=1, blind=False,
		undo=True, notes=(), total=0):
	"""What is said once the document is made. pages: the numbers of the pages made into it, of total; scanned: how many of
	them were read from their pictures."""
	pages = list(pages) if not isinstance(pages, int) else list(range(1, pages + 1))
	total = total or len(pages)
	if picture:
		what = "the picture"
	elif len(pages) == total:
		what = f"the {pagesWords(total)}" if total > 1 else "the page"
	else:
		what = _pagesList(pages)
	said = [f'Made "{file}" in {place}, {kindsText(ending)}, from {what} of "{source}"' + (f": {counts}." if counts else "."),
		readSaid]
	allByModel = rebuilt.byModel and len(rebuilt.byModel) >= max(1, int(scanned or 0))
	if allByModel:
		# OCR read none of it: the model's reading is all there is, and that is what is said.
		said.append(("OCR could not be used here, so the model read the picture" if picture else "OCR could not be used here, "
			f"so the model read {_pagesList(rebuilt.byModel)} from {'its picture' if len(rebuilt.byModel) == 1 else 'their pictures'}")
			+ ", which can be wrong: check names, numbers and amounts against the original. The document says so.")
	elif scanned or picture:
		said.append(PICTURE_OCR_NOTE if picture else OCR_NOTE)
		if rebuilt.byModel:
			said.append(f"OCR could not read {_pagesList(rebuilt.byModel)}, so the model read "
				f"{'it from its picture' if len(rebuilt.byModel) == 1 else 'them from their pictures'}, which can be wrong; the "
				"document says so.")
	if rebuilt.modelParts:
		said.append(f"A part of {_pagesList(rebuilt.modelParts)} that OCR could not read, such as a drawing, was described by the "
			"model, which can be wrong; the document says so where it is.")
	if rebuilt.unread:
		if blind:
			said.append(f"A part of {_pagesList(rebuilt.unread)} that OCR could not read, such as a drawing, was not read: the model "
				"chosen for the chat does not take in pictures. The document says where.")
		else:
			said.append(f"Something on {_pagesList(rebuilt.unread)} could not be read; the document says where.")
	if rebuilt.pageNumbers:
		said.append(PAGE_NUMBERS_NOTE)
	for line in rebuilt.dropped:
		said.append(f'The line "{line}", at the top or foot of the pages, was left out.')
	if rebuilt.tables:
		said.append(HEADER_ROW_NOTE)
	said.extend(note for note in notes if note)
	said.append(OPEN_OFFER)
	if undo:
		said.append(UNDO_NOTE)
	return " ".join(part for part in said if part)


def cannotText(kind):
	return f"{CANNOT.format(kind=kind)} {MAKES}"


def forModelText(source, file, place):
	return (f"(VisionClaw made an accessible document of {source}, {file} in {place}, by plain code from its pages read with OCR, "
		"and said what it did.)")


def notMadeText(note):
	return f"(VisionClaw made no document of a scan: {note}.)"
