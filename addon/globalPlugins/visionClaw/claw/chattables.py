# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the tables of a picture, a PDF or a document put into a spreadsheet from the VisionClaw chat, as plain logic
# (Group 8a, idea 6 of docs/PLAN-chatbot.md): "put the table in this picture into a spreadsheet", "convert the scan to an
# Excel spreadsheet", "pull the second table out of this PDF into Excel", "make a CSV of the table in this scan". What the
# user's own message asks is read by plain code (wish), never from a line of a file, a page or an answer: the file (a
# picture, a PDF, or a document with tables), the kind (an Excel workbook, a LibreOffice Calc spreadsheet or a CSV file,
# made with Phase 7a's writer), the new file's name and folder, which pages and which table.
#
# The cells are read by claw/documents/tables.py: a PDF's own text with its places, a page or a picture by NVDA's OCR with
# its words' places, a document's own tables as they are; put back into rows and columns by idea 4's plain code
# (claw/documents/scan.py). How sure VisionClaw is, is plain code's (tables.check); the model that sees only reads the
# doubtful cells again (chatwork.py), and plain code decides what is written (tables.settle). Everything the user is told is
# said here: the question before (the kind, the file, where it goes, how the cells are read and about how long), and what
# was made, how sure, and every cell to check with its name, its place and why. A sheet "Cells to check" in the new file
# lists the same cells. No NVDA imports.

import os
import re

from . import chatdocs, chatfolder, chatpics, chatsave
from .documents import tables, write

# What tables can be read from: a picture, a PDF, and a document that holds tables of its own.
PICTURES = tuple(chatpics.READABLE)
DOCUMENTS = (".docx", ".docm", ".odt", ".html", ".htm", ".md", ".markdown", ".pptx", ".odp", ".doc", ".rtf", ".ppt")
SOURCES = (".pdf",) + PICTURES + DOCUMENTS
# A spreadsheet is no source: its tables are a spreadsheet's already.
SHEET_FILES = (".xlsx", ".xlsm", ".xls", ".ods", ".csv", ".tsv")
# The kinds it is made as, and those offered where the words name none: the first is the one people use most.
KINDS = (".xlsx", ".ods", ".csv")
OFFERED = (".xlsx", ".ods")
# At most this many doubtful cells are read again by the model, one small picture each; the rest are listed as they are.
MAX_READ = 12
# The model reads a cell's picture made at least this tall, in pixels (a cell of a scan is often a few dozen).
CELL_HEIGHT = 48


class Wish:
	"""What a message asks. item: the attached file the words mean, or None; name: a file's name the words give that is not
	attached ("" where none). ending: the kind (KINDS), "" where the words name none. unsupported: a kind VisionClaw does not
	make that the words name ("XLS"), "" where none. newName: the new file's name, without its ending ("" for none). folder:
	one of the user's own folders by its key ("desktop"), inside: a folder inside them by its name ("Bills"). pages: (first,
	last), or None for all. table: which table, counted from 1, -1 for the last, None for all of them. of: the kind of file
	the words name the tables' source as ("scan", "pdf", "picture", "document"), "" where they name none."""

	__slots__ = ("item", "name", "ending", "unsupported", "newName", "folder", "inside", "pages", "table", "of", "message")

	def __init__(self, item=None, name="", ending="", unsupported="", newName="", folder="", inside="", pages=None, table=None,
			of="", message=""):
		self.item, self.name, self.ending, self.unsupported = item, name, ending, unsupported
		self.newName, self.folder, self.inside, self.pages, self.table = newName, folder, inside, pages, table
		self.of, self.message = of, message

	def __repr__(self):
		return f"Wish({described(self)!r})"


def described(found):
	"""What was read, as plain values, for the tests and the evaluation script."""
	if found is None:
		return None
	said = {"file": found.item.name if found.item is not None else found.name, "ending": found.ending,
		"unsupported": found.unsupported, "name": found.newName, "folder": found.folder or found.inside,
		"pages": list(found.pages) if found.pages else None, "table": found.table}
	if found.name and found.item is None:
		said["named"] = True
	return said


# --- What the words ask ---

def _clean(text):
	return " ".join(str(text or "").replace("’", "'").replace("“", '"').replace("”", '"').split())


def source(name):
	"""Whether tables can be read from a file of this name: a picture, a PDF or a document."""
	return os.path.splitext(str(name or ""))[1].lower() in SOURCES


def isSheet(name):
	return os.path.splitext(str(name or ""))[1].lower() in SHEET_FILES


def ofKind(name, of):
	"""Whether a file is of the kind the words name its tables' source as: a scan is a PDF or a picture."""
	name = str(name or "").lower()
	if of == "scan":
		return name.endswith((".pdf",) + PICTURES)
	if of == "pdf":
		return name.endswith(".pdf")
	if of == "picture":
		return name.endswith(PICTURES)
	if of == "document":
		return name.endswith(DOCUMENTS)
	return source(name)


_ENDINGS = r"(?:pdf|png|jpe?g|bmp|gif|webp|tiff?|docx|docm|odt|html?|md|markdown|pptx|odp|doc|rtf|ppt|xlsx|xlsm|xls|ods|csv|tsv)"
_FILE_NAME = re.compile(rf"(?P<name>(?:[\w'()&-]+\s+){{0,4}}[\w'()&-]+\.{_ENDINGS})\b", re.IGNORECASE)
_LEAD_WORDS = re.compile(
	r"^(?:(?:please|can|could|would|will|you|i|i'd|like|want|need|make|turn|convert|change|transform|ocr|save|export|put|"
	r"get|extract|pull|copy|move|bring|take|the|my|a|an|this|that|of|from|in|on|tables?|all|and|into|to|as|out|data|"
	r"numbers|prices|figures|rows)\s+)+",
	re.IGNORECASE)
# The kinds of spreadsheet VisionClaw makes, by Phase 7a's words (claw/chatsave.py), the family word last.
_SHEET_KIND_WORDS = [(ending, words) for ending, words in chatsave._KIND_WORDS if ending in KINDS]
_FAMILY = r"spread\s*sheets?|work\s*books?"
# Kinds of spreadsheet VisionClaw does not make, by the name the user is told.
_UNMADE = (
	("XLS", r"\.?xls(?!x)(?:\s+(?:file|format|spreadsheet|workbook))?"),
	("Numbers", r"(?:apple\s+)?numbers\s+(?:spreadsheet|file|document|sheet|format|app)|apple\s+numbers"),
	("Google Sheets", r"google\s+sheets?(?:\s+(?:spreadsheet|file|document))?"),
)
_KIND = "|".join(f"(?:{words})" for _ending, words in _SHEET_KIND_WORDS) + "|" + "|".join(
	f"(?:{words})" for _name, words in _UNMADE) + f"|{_FAMILY}"
_ADJECTIVES = r"(?:(?:new|separate|proper|editable|single|simple|plain|real)\s+)*"
# "into a spreadsheet", "to Excel", "as an ods file", "out to a CSV file".
_INTO = re.compile(rf"\b(?:into|in\s+to|to|as|out\s+to|onto)\s+(?:an?\s+|the\s+|my\s+)?{_ADJECTIVES}(?P<kind>{_KIND})\b",
	re.IGNORECASE)
# "in a spreadsheet", "in Excel", "in a Calc spreadsheet": a kind, never "in the spreadsheet" (a place in one).
_IN = re.compile(rf"\bin\s+(?:an?\s+{_ADJECTIVES})?(?P<kind>{_KIND})\b(?!\s+folder)", re.IGNORECASE)
# "make a spreadsheet of the table", "an ods from the table", "an Excel version of this PDF": the kind first.
_FIRST = re.compile(
	rf"\b(?:make|makes|making|create|produce|build|give|want|need|like|get|do|prepare|turn\s+out)\s+(?:me\s+|us\s+)?"
	rf"(?:an?\s+|the\s+|one\s+)?{_ADJECTIVES}(?P<kind>{_KIND})\s+(?:file\s+|version\s+|copy\s+)?(?:of|from|out\s+of|with)\b",
	re.IGNORECASE)
_VERB = re.compile(
	r"\b(?:put|puts|putting|make|makes|making|turn|turning|convert|converting|change|transform|extract|extracting|export|"
	r"exporting|get|getting|pull|pulling|copy|copying|save|saving|ocr|read|move|transfer|bring|take|place|send|import|output|"
	r"write|type|transcribe|create|produce|build|need|want|like|give|do|prepare|dump|grab|capture|lift|scrape)\b",
	re.IGNORECASE)
_HOW = re.compile(
	r"^\W*(?:(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?(?:tell|show|teach|explain\s+to)\s+me\s+"
	r"(?:how|what|which|whether|if)\b|(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?explain\b|"
	r"i\s+(?:want|need|would\s+like|'d\s+like)\s+to\s+know\b|i\s+wonder\b|how\b|why\b|what\b|what's\b|whats\b|which\b|explain\b|"
	r"define\b|where\b|when\b|who\b|is\s+(?:this|the|it|my|there)\b|are\s+(?:these|the|there)\b|does\b|do\s+(?:all|any|the|"
	r"you\s+know)\b|should\s+i\b|shall\s+i\b|would\s+it\b|can\s+(?:i|visionclaw)\b|could\s+i\b)",
	re.IGNORECASE)
# Words that name what the tables come from.
_TABLE = re.compile(r"\b(?:tables?|tabular|grid|columns?|rows?|timetable|price\s+list|schedule)\b", re.IGNORECASE)
_SCAN = re.compile(r"\b(?:scans?|scanned|ocr|ocr'?d)\b", re.IGNORECASE)
_PDF = re.compile(r"\bpdf(?:'s|s)?\b", re.IGNORECASE)
_PICTURE = re.compile(r"\b(?:pictures?|photos?|photographs?|images?|snapshots?|screenshots?|screen\s*shots?|jpe?gs?|pngs?)\b",
	re.IGNORECASE)
_DOCUMENT = re.compile(r"\b(?:documents?|docs?|word\s+files?|presentations?|slides?|web\s*pages?)\b", re.IGNORECASE)
# "this" or "these" and a word for a thing means the attached file; never the chat's answer or a program.
_THIS = re.compile(
	r"\b(?:this|these)\b(?!\s+(?:chat|chats|answer|answers|reply|replies|response|responses|conversation|list|poem|story|"
	r"message|messages|text|summary|translation|program|app|window|website|folder|spreadsheet|workbook|sheet|csv|"
	r"week|month|year|morning|evening|time))", re.IGNORECASE)
_WHICH = re.compile(
	r"\b(?:the\s+)?(?P<which>first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th|last|final|bottom|top)\s+"
	r"(?:one\s+of\s+the\s+)?tables?\b|\btable\s+(?:number\s+)?(?P<number>\d{1,3})\b(?!\s*(?:rows?|columns?))",
	re.IGNORECASE)
_WHICH_WORDS = {"first": 1, "1st": 1, "top": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4,
	"fifth": 5, "5th": 5, "sixth": 6, "6th": 6, "last": -1, "final": -1, "bottom": -1}
_PAGES = re.compile(
	r"\b(?:only\s+|just\s+)?pages?\s+(?P<first>\d{1,4})(?:\s*(?:to|through|thru|until|till|-|–|and)\s*(?P<last>\d{1,4}))?\b"
	r"|\bthe\s+first\s+(?P<count>\d{1,4}|two|three|four|five|six|seven|eight|nine|ten)\s+pages\b", re.IGNORECASE)
_COUNTS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_NAME = re.compile(
	r"\b(?:called|named|call\s+it|name\s+it|with\s+the\s+name)\s+(?P<name>\"[^\"]+\"|'[^']+'|[\w][\w' &()-]{0,60}?)"
	r"(?=\s+(?:and|in|into|on|to|please|for|with|as)\b|[.,!?]|\s*$)", re.IGNORECASE)
# A folder's name is a few words of its own, never words that go on with the request ("in the PDF and put it in my ...").
_FOLDER_NAME = r"(?:(?!(?:in|into|to|and|then|put|it|of|from|as|the|my)\b)[\w'&-]+\s+){1,4}?"
_INSIDE = re.compile(rf"\b(?:in|into|to|under)\s+(?:my|the)\s+(?P<name>{_FOLDER_NAME})folder\b", re.IGNORECASE)
_OWN_NAMES = ("desktop", "documents", "downloads", "pictures", "music", "videos")
_OWN = re.compile(
	r"\b(?:in|into|on|to|onto|under)\s+(?:my\s+(?P<mine>desktop|documents|downloads|pictures|music|videos)(?:\s+folder)?|"
	r"the\s+(?P<folder>desktop|documents|downloads|pictures|music|videos)\s+folder|the\s+(?P<desk>desktop)|"
	r"(?P<bare>desktop|documents|downloads|(?-i:Pictures|Music|Videos))(?:\s+folder)?)\b", re.IGNORECASE)
# Words for a folder, a name or a place of the new file, which are no words for the file the tables come from: "in my
# Documents folder", "in Pictures", "called Rent".
_PLACE_WORDS = re.compile(
	r"\b(?:in|into|on|to|onto|under)\s+(?:my\s+|the\s+)?(?:desktop|documents|downloads|pictures|music|videos)(?:\s+folder)?\b"
	rf"|\b(?:in|into|to|under)\s+(?:my|the)\s+{_FOLDER_NAME}folder\b", re.IGNORECASE)
_ORDINAL = re.compile(
	r"\bthe\s+(?P<which>first|second|third|1st|2nd|3rd|last)\s+(?:one|file|document|doc|attachment|pdf|picture|photo|image|"
	r"scan|screenshot)\b", re.IGNORECASE)


def _kindOf(text):
	"""(ending, unsupported) of a kind's words: an ending of KINDS, or the name of a kind VisionClaw does not make, or
	("", "") for the family word ("a spreadsheet")."""
	text = " ".join(text.lower().split())
	for ending, words in _SHEET_KIND_WORDS:
		if re.fullmatch(words, text, re.IGNORECASE):
			return ending, ""
	for name, words in _UNMADE:
		if re.fullmatch(words, text, re.IGNORECASE):
			return "", name
	return "", ""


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
	"""The attached file tables can be read from that the words mean: by its place among the attached files, by a word of
	its own name, by its kind (a scan, a PDF, a picture, a document), or the only one; None where the words do not tell
	among several."""
	found = _ORDINAL.search(words)
	can = [item for item in files if source(item.name)]
	if found and files:
		index = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "last": -1}[found.group("which").lower()]
		kind = found.group(0).split()[-1].lower()
		pool = files
		if kind == "pdf":
			pool = [item for item in files if item.name.lower().endswith(".pdf")]
		elif kind in ("picture", "photo", "image", "screenshot"):
			pool = [item for item in files if item.name.lower().endswith(PICTURES)]
		if -len(pool) <= index < len(pool):
			return pool[index] if source(pool[index].name) else None
	if len(can) == 1:
		return can[0]
	if not can:
		return None
	named = chatdocs.namedFile(words, can)
	if named is not None:
		return named
	for pattern, test in ((_SCAN, lambda item: re.search(r"scan", item.name, re.IGNORECASE)),
			(_PDF, lambda item: item.name.lower().endswith(".pdf")), (_PICTURE, lambda item: item.name.lower().endswith(PICTURES)),
			(_DOCUMENT, lambda item: item.name.lower().endswith(DOCUMENTS))):
		if pattern.search(words):
			fits = [item for item in can if test(item)]
			if len(fits) == 1:
				return fits[0]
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


def _which(words):
	found = _WHICH.search(words)
	if not found:
		return None
	if found.group("number"):
		number = int(found.group("number"))
		return number if number >= 1 else None
	return _WHICH_WORDS.get(found.group("which").lower())


def _where(words, found):
	"""The new file's name and folder, as the words give them."""
	named = _NAME.search(words)
	if named:
		name = named.group("name").strip().strip("\"'").strip()
		found.newName = re.sub(r"\.(?:xlsx|ods|csv)$", "", name, flags=re.IGNORECASE)
	own = _OWN.search(words)
	if own:
		key = next((value for value in own.groupdict().values() if value), "")
		found.folder = key.lower()
	inside = _INSIDE.search(words)
	if inside and not found.folder:
		name = inside.group("name").strip()
		if name.lower().split()[0] in _OWN_NAMES and len(name.split()) == 1:
			found.folder = name.lower()
		else:
			found.inside = name


def _target(words):
	"""The words that name the spreadsheet to be made, as a match with the group kind; None where there are none."""
	found = [match for match in (_INTO.search(words), _IN.search(words), _FIRST.search(words)) if match]
	return min(found, key=lambda match: match.start()) if found else None


def wish(message, files=()):
	"""What the user's own message asks of putting tables into a spreadsheet, or None. A question (how, what, is there),
	saving the chat's last answer (Phase 7a: "save that as a spreadsheet", "save the table as an Excel file"), a spreadsheet
	of something no file holds ("make a spreadsheet of my monthly costs"), making a scan into a document (idea 4), and a
	spreadsheet made into another kind are none of it."""
	words = _clean(message)
	if not words or _HOW.search(words):
		return None
	saving = chatsave.wish(message) is not None
	target = _target(words)
	if target is None or not _VERB.search(words):
		return None
	files = list(files or ())
	item, name = _fileNamed(words, files)
	if name and not source(name):
		return None
	if item is not None and not source(item.name):
		return None
	rest = words[:target.start()] + " " + words[target.end():]
	named = _NAME.search(rest)
	if named:
		rest = rest[:named.start()] + " " + rest[named.end():]
	rest = _PLACE_WORDS.sub(" ", rest)
	fileWords = bool(_SCAN.search(rest) or _PDF.search(rest) or _PICTURE.search(rest) or _DOCUMENT.search(rest))
	if saving and not (fileWords or item is not None or name):
		# The chat's last answer saved as a spreadsheet (Phase 7a): "save that as a spreadsheet", "save the table as an Excel
		# file". Where the words name a picture, a PDF, a scan or a document, its tables are meant.
		return None
	tableWords = bool(_TABLE.search(rest))
	usable = [one for one in files if source(one.name)]
	this = bool(_THIS.search(rest))
	if item is None and not name:
		if not (fileWords or (usable and (tableWords or this))):
			return None
		item = _meant(words, files)
		if item is None and not fileWords and not usable:
			return None
		if item is None and not fileWords and len(usable) == 1:
			item = usable[0]
	ending, unsupported = _kindOf(target.group("kind"))
	of = next((kind for kind, pattern in (("scan", _SCAN), ("pdf", _PDF), ("picture", _PICTURE), ("document", _DOCUMENT))
		if pattern.search(rest)), "")
	found = Wish(item=item, name=name, ending=ending, unsupported=unsupported, of=of, message=words)
	_where(words, found)
	found.pages = _pages(words)
	found.table = _which(words)
	return found


# --- What the model is asked ---

# One doubtful cell's picture, read again by the model that sees. No example (CLAUDE.md); OCR's reading is not given, so
# that the model reads the picture and not OCR's words.
CELL_QUESTION = ('This picture shows one cell of a table, from the column "{column}", in the row of "{row}". Write exactly '
	"what is written in the cell, letter for letter and digit for digit, and nothing else. If the cell is empty, write nothing.")
CELL_TOKENS = 40


def cellQuestion(found, row, col):
	return CELL_QUESTION.format(column=tables._columnName(found, col), row=tables._rowName(found, row))


# --- What is said ---

YES, NO = "Yes", "No"
AS_KIND = "Yes, as {kind}"
CHECK_SHEET = "Cells to check"
CHECK_HEADER = ["Sheet", "Cell", "It reads", "Why to check it"]
NOT_MADE = "All right, nothing was made."
NO_SOURCE = ("Attach the picture, the PDF or the document with the table first (Control+O), or say its name, as in: put the "
	"table from bills.pdf into a spreadsheet. Nothing was made.")
NOT_SOURCE = ('"{name}" is no picture, PDF or document with tables. VisionClaw puts the tables of a picture, a PDF or a document '
	"into a spreadsheet. Nothing was made.")
IS_SHEET = '"{name}" is a spreadsheet already. Nothing was made.'
NOT_FOUND = 'No file called "{name}" was found in your own folders. Nothing was made.'
SEVERAL = 'Several files are called "{name}". Which one?'
WHICH = "Which file's tables should go into the spreadsheet?"
NONE_OF_THEM = "None of them"
NOT_CHOSEN = "No file was chosen, so nothing was made."
LOCKED = '"{name}" is locked with a password. Attach it to the chat and give the password when asked, then ask again.'
UNREADABLE = '"{name}" could not be read: {why}'
CANNOT = "VisionClaw cannot make a {kind} file."
MAKES = "It makes an Excel workbook, a LibreOffice Calc spreadsheet or a CSV file of the tables. Nothing was made."
GOOGLE = ("VisionClaw makes files on this computer only. It can make an Excel workbook, which Google Sheets opens. Nothing "
	"was made.")
NO_PAGES = '"{name}" has {count}. Nothing was made.'
NO_FOLDERS = "VisionClaw could not find your own folders, so nothing was made."
ONLY_OWN = ("VisionClaw makes the new file only in your own folders: Desktop, Documents, Downloads, Pictures, Music and Videos, "
	"and the folders inside them. Nothing was made.")
NOT_WRITTEN = "It could not be made: {reason}"
NO_OCR = ("NVDA's OCR cannot be used here, so the cells of {what} could not be read with their places. Nothing was made.")
OUTSIDE_NOTE = "It is not in your own folders, so the new file goes in Documents."
HEADER_ROW_NOTE = "The first row of each table is its header row."
OPEN_OFFER = 'Say "open it" to open it.'
UNDO_NOTE = 'Saying "undo that" moves it to the Recycle Bin.'


def kindText(ending):
	return write.kindName(ending)


def pagesWords(count):
	return "1 page" if count == 1 else f"{count} pages"


def tablesWords(count):
	return "1 table" if count == 1 else f"{count} tables"


def cellsWords(count):
	return "1 cell" if count == 1 else f"{count} cells"


_ORDINALS = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth"}


def ordinal(number):
	return _ORDINALS.get(number, f"number {number}")


def _pagesList(numbers):
	numbers = list(numbers)
	if len(numbers) == 1:
		return f"page {numbers[0]}"
	if numbers == list(range(numbers[0], numbers[-1] + 1)) and len(numbers) > 2:
		return f"pages {numbers[0]} to {numbers[-1]}"
	return "pages " + ", ".join(str(one) for one in numbers[:-1]) + f" and {numbers[-1]}"


def copyStem(name):
	"""The new file's name without its ending: "Bill photo (tables)"."""
	return os.path.splitext(os.path.basename(name))[0] + " (tables)"


def cannotText(kind):
	if kind == "Google Sheets":
		return GOOGLE
	return f"{CANNOT.format(kind=kind)} {MAKES}"


def whatText(kind, picture=False):
	"""What the tables are read from, in words: "the picture", "the PDF", "the document"."""
	return "the picture" if picture else ("the PDF" if kind == "pdf" else "the document")


def noTableText(name, pages=None, ocr=False):
	where = f" on {_pagesList(range(pages[0], pages[1] + 1))} of" if pages else " in"
	said = f'No table was found{where} "{name}"'
	if ocr:
		said += (", as OCR read it. A table is found where words stand in rows and columns; a table with few rows, or written as "
			"lines of text, may not be")
	return said + ". Nothing was made."


def noSuchTableText(name, count, which):
	"""Said where the words ask for a table that is not there."""
	return f'"{name}" has {tablesWords(count)}, so there is no {ordinal(which)} table. Nothing was made.'


def questionText(source, file, place, ending, count, exact, scanned, textPages, seconds, notes=(), picture=False, kind="pdf",
		which=None, pages=None):
	"""The question before the spreadsheet is made. file: its name, with its ending where the kind is known. count: the
	tables found already (in the file's own text, or a document's own), None where they are found only once the pictures
	are read. exact: they are the file's own text (the PDF's, a document's). scanned: how many pages are read from their
	pictures with OCR; textPages: how many have their text in the file. which: the table the words ask for (from 1, -1 the
	last), pages: (first, last) the words ask for."""
	thing = kindText(ending) if ending else "a spreadsheet"
	what = "the last table" if which == -1 else (f"the {ordinal(which)} table" if which else "the tables")
	if pages and not picture:
		what += f" on {_pagesList(range(pages[0], pages[1] + 1))}"
	said = [f'Put {what} of "{source}" into {thing}, "{file}", in {place}?']
	if picture:
		said.append("The picture is read with OCR, which may misread a letter for a digit or miss a cell: VisionClaw checks every "
			"cell and says which to check.")
	else:
		if count:
			said.append(f"{tablesWords(count)} {'was' if count == 1 else 'were'} found in "
				+ ("the PDF's own text" if kind == "pdf" else "the document") + ("; they are" if count > 1 else "; it is")
				+ " read exactly, cell by cell.")
		if scanned:
			said.append(("Its " + pagesWords(scanned) + (" are" if scanned > 1 else " is") if not textPages else
				pagesWords(scanned) + (" are" if scanned > 1 else " is")) + " read from "
				+ ("their pictures" if scanned > 1 else "its picture") + f" with OCR, which may take {chatfolder.howLong(seconds)}; "
				"OCR may misread a letter for a digit or miss a cell, so VisionClaw checks every cell and says which to check.")
	said.extend(note for note in notes if note)
	said.append("The original is not changed.")
	if not ending:
		said.append("Which kind of file?")
	return " ".join(said)


def choicesFor(ending):
	if ending:
		return [YES, NO]
	return [AS_KIND.format(kind=kindText(kind)) for kind in OFFERED] + [NO]


def stoppedText(done, total):
	if not done:
		return "Stopped before anything was read, so nothing was made."
	read = f"{done} of {total} pages" if total > 1 else "the page"
	return f"Stopped after reading {read}, so nothing was made."


class Checked:
	"""A cell to check, as it is listed on the sheet and said: the sheet's name, the cell's name, what it holds now, why,
	and where it is in words."""

	__slots__ = ("sheet", "cell", "text", "why", "place", "order")

	def __init__(self, sheet, cell, text, why, place, order):
		self.sheet, self.cell, self.text, self.why, self.place, self.order = sheet, cell, text, why, place, order


def checkedCells(found, offsets=None):
	"""Every cell to check of the tables made, in order: each cell put right (by plain code or the model) and each doubt
	left. offsets: {index of a table: rows before it in the file}, for a CSV file, where the tables follow one another; then
	a cell's name is its place in the file."""
	cells = []
	for index, table in enumerate(found):
		before = (offsets or {}).get(index, 0)
		marks = {}
		for change in table.changes:
			marks[(change.row, change.col)] = (table.rows[change.row][change.col], change.why[:1].upper() + change.why[1:])
		for doubt in table.doubts:
			text = table.rows[doubt.row][doubt.col] if doubt.col < len(table.rows[doubt.row]) else ""
			why = f'It reads "{text}": {doubt.why}' if text else f"It is empty: {doubt.why}"
			marks[(doubt.row, doubt.col)] = (text, why if (doubt.row, doubt.col) not in marks else
				marks[(doubt.row, doubt.col)][1] + " " + why)
		for (row, col), (text, why) in sorted(marks.items()):
			cells.append(Checked(table.sheet, tables.cellName(row + before, col), text, why, tables.place(table, row, col),
				(index, row, col)))
	return cells


def checkRows(cells):
	"""The rows of the sheet "Cells to check"."""
	return [list(CHECK_HEADER)] + [[cell.sheet, cell.cell, cell.text, cell.why] for cell in cells]


def _sheetsSaid(found, ending):
	if ending == ".csv":
		return ""
	names = [table.sheet for table in found]
	if len(names) == 1:
		return f'the sheet "{names[0]}"'
	return "the sheets " + ", ".join(f'"{name}"' for name in names[:-1]) + f' and "{names[-1]}"'


def sureText(found, cells, agreed, ending, blind=False, small=False, read=0, unread=0, checkSheet=""):
	"""How sure VisionClaw is, in words, and every cell to check, with its name, its place and why."""
	sources = {table.source for table in found}
	said = []
	if sources <= {tables.TEXT}:
		said.append("How sure: the cells are the PDF's own text, exactly as the file holds them; only where a cell begins and "
			"ends was worked out from where the words stand.")
	elif sources <= {tables.DOCUMENT}:
		said.append("How sure: the cells are the document's own, exactly as the file holds them.")
	else:
		said.append("How sure: the cells read from pictures were read by OCR, which can misread a letter for a digit, drop a "
			"digit or miss a cell; VisionClaw checked every cell of them.")
		for column in agreed:
			said.append(f"The {column} column adds up to its Total row, so its numbers are likely right.")
		if not cells:
			said.append("No cell looked doubtful to VisionClaw's checks, but OCR can still misread: check names, numbers and "
				"amounts against the original.")
	if cells:
		where = f' (they are also listed on the sheet "{checkSheet}")' if checkSheet else ""
		said.append(f"{cellsWords(len(cells))} to check{where}:")
		many = len({cell.sheet for cell in cells}) > 1 or ending == ".csv"
		for cell in cells:
			name = cell.cell + (f' on the sheet "{cell.sheet}"' if many and ending != ".csv" else "")
			said.append(f"{name}, {cell.place}. {cell.why.rstrip('.')}.")
		if blind and unread:
			said.append(f"The model chosen for the chat does not take in pictures, so {'this cell was' if unread == 1 else 'these cells were'} "
				"not read again from the picture.")
		elif small and unread:
			said.append(f"The model chosen for the chat is one of the very smallest, so {'this cell was' if unread == 1 else 'these cells were'} "
				"not read again from the picture.")
		elif unread:
			said.append(f"Only the first {MAX_READ} doubtful cells were read again from the picture; the others are as OCR read them.")
	return " ".join(said)


def doneText(file, place, ending, sourceName, what, found, readSaid, sure, notes=(), undo=True):
	"""What is said once the spreadsheet is made."""
	where = _sheetsSaid(found, ending)
	counts = f"{tablesWords(len(found))}" + (f", on {where}" if where else "")
	said = [f'Made "{file}" in {place}, {kindText(ending)}, from {what} "{sourceName}": {counts}.', readSaid,
		HEADER_ROW_NOTE, sure]
	said.extend(note for note in notes if note)
	said.append(OPEN_OFFER)
	if undo:
		said.append(UNDO_NOTE)
	return " ".join(part for part in said if part)


def forModelText(source, file, place):
	return (f"(VisionClaw put the tables of {source} into {file} in {place}, by plain code, and said how sure it is and which "
		"cells to check.)")


def notMadeText(note):
	return f"(VisionClaw made no spreadsheet of a table: {note}.)"
