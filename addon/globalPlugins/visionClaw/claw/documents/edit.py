# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a document that is there, edited by plain code (Phase 7b of docs/PLAN-chatbot.md). The kinds are Word,
# Excel and PowerPoint (.docx .xlsx .pptx), LibreOffice's Writer, Calc and Impress (.odt .ods .odp), text, Markdown and CSV;
# never a PDF, an old format or a file with macros. The operations are a fixed list (the plan, Phase 7b, 1): replace words
# in one place or all, rewrite a paragraph or add words at its end, add or delete a paragraph, heading or list item, set a
# cell's value or formula, add a row, change a slide's title, its text or its notes, give a picture alternative text, and
# make a line a real heading. What the user's words name is found among the document's own places (units), each with the
# place the user hears; which operation and which place is the chat's own plain code (claw/chatedit.py).
#
# The rest of the file stays byte for byte: every other part of the zip is copied as it was packed (rezip.py), the edited
# part is changed only in the bytes of what changes, found with expat (xmlspans.py), never written out again with
# ElementTree; a text file is changed only where the change is, in its own encoding and line ends. Before anything is
# written: the file is refused where it is open in a program, read-only or changed since it was read; the new file is read
# by the Phase 2a reader and held against the old one, and anything changed besides what was asked stops it (check). Then a
# backup of the file as it was (Backups, kept 14 days and 200 MB at most: the owner's answer to O4, 2026-12-16), the file
# written whole or not at all (safewrite), read back from the disk and checked again; where that fails, the backup is put
# back. "Undo that" puts the backup back only while the file is as VisionClaw left it (restore). No NVDA imports.

import datetime
import difflib
import hashlib
import os
import re
import shutil
import stat
import tempfile
import time

from .. import debuglog, pskeep, safewrite
from . import model, rezip, xmlspans

EDITABLE = (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".txt", ".md", ".csv")
FLOW = (".docx", ".odt", ".md", ".txt")
SHEETS = (".xlsx", ".ods", ".csv")
SLIDES = (".pptx", ".odp")
# What a file to be edited may be at most: one backup holds it (pskeep.BACKUP_RUN_BYTES).
MAX_EDIT_BYTES = pskeep.BACKUP_RUN_BYTES
# The backups of edited documents: the owner's answer to O4 on 2026-12-16, "14 days, 200 MB (Recommended)".
BACKUP_DAYS = pskeep.BACKUP_DAYS
BACKUP_BYTES = pskeep.BACKUP_BYTES
BACKUP_FOLDER = "documents"

# What a unit is.
HEADING, PARAGRAPH, ITEM, CELL, TITLE, TEXT, NOTES, PICTURE = (
	"heading", "paragraph", "item", "cell", "title", "text", "notes", "picture")
# Where something is added, besides after or before a unit.
END, START = "end", "start"
READER_KIND = {HEADING: model.HEADING, PARAGRAPH: model.PARAGRAPH, ITEM: model.ITEM, TITLE: model.HEADING,
	TEXT: model.PARAGRAPH, NOTES: model.NOTE, PICTURE: model.PICTURE}
NOTHING = "Nothing was changed."

# The kinds VisionClaw does not edit, and what it says of each.
_NOT_EDITED = (
	((".pdf",), "VisionClaw does not edit PDF files: a PDF keeps where every letter is drawn, not paragraphs to change. Ask "
		"for its text in a new document instead."),
	((".doc", ".dot", ".xls", ".xlt", ".ppt", ".pps", ".pot"), "{name} is in an older Office format, which VisionClaw does not "
		"edit. Open it in Word, Excel, PowerPoint or LibreOffice and save it in the newer format (.docx, .xlsx or .pptx), then "
		"ask again."),
	((".rtf",), "VisionClaw does not edit RTF files. Save it as a Word or Writer document, then ask again."),
	((".docm", ".dotm", ".xlsm", ".xltm", ".pptm", ".potm", ".ppsm", ".xlsb"), "{name} can hold macros, and VisionClaw never "
		"edits a file with macros."),
	((".html", ".htm"), "VisionClaw does not edit web pages."),
	((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic"), "VisionClaw does not edit pictures."),
)


class Refused(Exception):
	"""A change VisionClaw does not make, with the whole sentence the user is told."""


def said(sentence):
	"""A sentence that ends with "Nothing was changed.", once."""
	sentence = " ".join(str(sentence or "").split())
	if not sentence.endswith(NOTHING):
		sentence = (sentence.rstrip(".") + ". " if sentence else "") + NOTHING
	return sentence


def digestOf(data):
	return hashlib.sha256(data).hexdigest()


def _bytes(path):
	with open(path, "rb") as handle:
		return handle.read()


# --- Whether a file may be edited ---

def lockFiles(path):
	"""The files a program keeps beside a document it has open: Office's owner file (~$ and the name, with its first
	characters taken off where it is long) and LibreOffice's lock file."""
	folder, name = os.path.split(path)
	found = [os.path.join(folder, ".~lock." + name + "#")]
	for cut in (0, 1, 2):
		if len(name) > cut + 1:
			found.append(os.path.join(folder, "~$" + name[cut:]))
	return found


def _readOnly(path):
	try:
		info = os.stat(path)
	except OSError:
		return False
	if not info.st_mode & stat.S_IWRITE:
		return True
	return bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_READONLY", 1))


def refusal(path):
	"""Why a file may not be edited now, in a whole sentence that ends with "Nothing was changed.", or "" where it may: its
	kind, whether it is there, its size, whether a program has it open, whether it is read-only."""
	name = os.path.basename(path)
	ending = os.path.splitext(name)[1].lower()
	if ending not in EDITABLE:
		for endings, sentence in _NOT_EDITED:
			if ending in endings:
				return said(sentence.format(name=name))
		return said(f"VisionClaw edits Word, Excel and PowerPoint files, LibreOffice Writer, Calc and Impress files, text, "
			f"Markdown and CSV files; {name} is none of these")
	if not os.path.isfile(path):
		return said(f"{name} is not there")
	try:
		size = os.path.getsize(path)
	except OSError as e:
		return said(f"{name} could not be read: {e}")
	if size > MAX_EDIT_BYTES:
		return said(f"{name} is {pskeep.megabytes(size)}, larger than VisionClaw edits ({pskeep.megabytes(MAX_EDIT_BYTES)})")
	for lock in lockFiles(path):
		if os.path.exists(lock):
			program = "LibreOffice" if os.path.basename(lock).startswith(".~lock.") else "Microsoft Office"
			return said(f"{name} is open in {program}. Close it there first, then ask again")
	if _readOnly(path):
		return said(f"{name} is read-only, so VisionClaw does not change it")
	try:
		# Opened to write and closed at once, changing nothing: where another program holds it open, Windows says no.
		with open(path, "r+b"):
			pass
	except PermissionError:
		return said(f"{name} is open in another program. Close it there first, then ask again")
	except OSError as e:
		return said(f"{name} could not be opened to change it: {e}")
	return ""


# --- Units: the places of a document a change can be about ---

class Unit:
	"""A place of a document. kind: HEADING ... PICTURE. text: what it says (a picture's alternative text, a cell's text as
	shown). level: a heading's level, a list item's depth. number: its count among the paragraphs (paragraphs of text only),
	the items, the pictures. slide, sheet, ref: where it is. headings: the headings above it. table: inside a table. part:
	the zip entry it is in. node: the engine's own handle. extra: what the engine keeps besides."""

	__slots__ = ("kind", "text", "level", "number", "slide", "sheet", "ref", "headings", "table", "part", "node", "extra")

	def __init__(self, kind, text, level=0, slide=None, sheet=None, ref=None, headings=(), table=False, part="", node=None,
			**extra):
		self.kind, self.text, self.level = kind, text, level
		self.number = None
		self.slide, self.sheet, self.ref = slide, sheet, ref
		self.headings = tuple(headings or ())
		self.table = table
		self.part, self.node = part, node
		self.extra = extra

	@property
	def block(self):
		"""The kind of block the Phase 2a reader makes of it."""
		return self.extra.get("block") or READER_KIND.get(self.kind)

	@property
	def locked(self):
		"""Why VisionClaw does not change this place, or ""."""
		return self.extra.get("locked", "")

	def where(self):
		"""Where it is, as the user hears it."""
		if self.kind == CELL:
			return f"the sheet {self.sheet}, cell {self.ref}" if self.sheet else f"cell {self.ref}"
		if self.kind == TITLE:
			return f"the title of slide {self.slide}"
		if self.kind == NOTES:
			return f"the speaker notes of slide {self.slide}"
		if self.kind == PICTURE:
			place = f"picture {self.number}" if self.number else "a picture"
			return place + (f" on slide {self.slide}" if self.slide else (f" on the sheet {self.sheet}" if self.sheet else ""))
		if self.kind in (TEXT, PARAGRAPH, ITEM) and self.slide:
			return f"the line {self.text} on slide {self.slide}"
		if self.kind == HEADING:
			return f"the heading {self.text}"
		if self.kind == ITEM:
			return f"the list item {self.text}"
		if self.table:
			return "a cell of a table" + (f" under the heading {self.headings[-1]}" if self.headings else "")
		return f"paragraph {self.number}" if self.number else "a paragraph"

	def __repr__(self):
		text = self.text if len(self.text) < 40 else self.text[:37] + "..."
		return f"Unit({self.kind}, {text!r}, {self.where()!r})"


def words(text):
	"""A text's words with every stretch of white space one space, for comparing."""
	return " ".join(str(text or "").split())


def pattern(needle):
	"""A pattern that finds words whatever the white space between them and whatever their case."""
	parts = [re.escape(part) for part in str(needle or "").split()]
	if not parts:
		return None
	return re.compile(r"\s+".join(parts), re.IGNORECASE)


def replaced(text, old, new):
	"""text with every place of old (white space and case aside) replaced by new; a capital where old was written in small
	letters and the text has a capital there is kept: "Colour" becomes "Color" for colour to color."""
	found = pattern(old)
	if found is None:
		return text

	def one(match):
		return capitalLike(match.group(0), old, new)

	return found.sub(one, text)


def capitalLike(matched, old, new):
	"""new, with a capital first letter where the text had one and the user wrote old with a small one."""
	if new and matched[:1].isupper() and old[:1].islower() and new[:1].islower():
		return new[:1].upper() + new[1:]
	return new


# --- Operations ---

class Replace:
	"""Replace words, in the units given (every place they are in each)."""

	def __init__(self, old, new, units):
		self.kind = "replace"
		self.old, self.new = str(old or ""), str(new or "")
		self.units = list(units or ())


class Rewrite:
	def __init__(self, unit, text):
		self.kind = "rewrite"
		self.unit, self.text = unit, str(text or "")


class Append:
	"""Words added at the end of a paragraph."""

	def __init__(self, unit, text):
		self.kind = "append"
		self.unit, self.text = unit, str(text or "")


class Add:
	"""A new paragraph, heading or item, after or before a unit, or at the end or the start."""

	def __init__(self, kind, text, level=0, after=None, before=None, at=None):
		self.kind = "add"
		self.what, self.text, self.level = kind, str(text or ""), int(level or 0)
		self.after, self.before, self.at = after, before, at


class Delete:
	def __init__(self, unit):
		self.kind = "delete"
		self.unit = unit


class SetCell:
	"""A cell's value; a value that begins with "=" is a formula."""

	def __init__(self, sheet, ref, value):
		self.kind = "cell"
		self.sheet, self.ref, self.value = sheet, str(ref or "").upper().replace("$", ""), str(value if value is not None else "")


class AddRow:
	def __init__(self, sheet, values):
		self.kind = "row"
		self.sheet, self.values = sheet, [str(value) for value in (values or ())]


class SetTitle:
	def __init__(self, slide, text):
		self.kind = "title"
		self.slide, self.text = slide, str(text or "")


class SetNotes:
	def __init__(self, slide, text):
		self.kind = "notes"
		self.slide, self.text = slide, str(text or "")


class SetAlt:
	def __init__(self, unit, text):
		self.kind = "alt"
		self.unit, self.text = unit, str(text or "")


class MakeHeading:
	def __init__(self, unit, level=0):
		self.kind = "heading"
		self.unit, self.level = unit, int(level or 0)


# --- What a change is, and what the reader must see changed ---

class Expect:
	"""What the Phase 2a reader must see changed, and nothing else. pairs: [(old kind, old text, new kind, new text, new
	level or None)] a block for a block; inserted: [(kind, text, level or None)]; deleted: [(kind, text)]; words: (old, new)
	for blocks whose text is the old one with the words replaced; cells: {sheet: {ref: (how, value)}} with how "number",
	"text" or "formula"; cleared: {sheet: {refs}} formula cells whose value is worked out again."""

	def __init__(self):
		self.pairs, self.inserted, self.deleted = [], [], []
		self.words = None
		self.cells, self.cleared = {}, {}


class Change:
	"""A planned change. op: the operation. splices: {part: [(start, end, new bytes)]} for a zip, or {None: [...]} on the
	text of a text file. before, after: what the place says before and after, whole. where: the place in words. notes:
	sentences the user is told besides. expect: what the reader must see changed (Expect). places: how many places."""

	def __init__(self, op, where=""):
		self.op = op
		self.splices = {}
		self.before = self.after = ""
		self.where = where
		self.notes = []
		self.expect = Expect()
		self.places = 1
		self.modelWrote = False
		# Every place the change is in: (where, before, after), each as the place reads, whole.
		self.shown = []

	def show(self, where, before, after):
		self.shown.append((where, before, after))
		if len(self.shown) == 1:
			self.before, self.after, self.where = before, after, self.where or where

	@property
	def parts(self):
		return tuple(sorted(name for name in self.splices if name is not None))

	def add(self, part, start, end, data):
		self.splices.setdefault(part, []).append((start, end, data))

	def note(self, sentence):
		if sentence and sentence not in self.notes:
			self.notes.append(sentence)


class Holder:
	"""A stretch of text an engine writes back whole when words in it change: text (as it reads), and write(newText,
	change), which adds the change's splices. Each engine makes its own: a Word w:t, a stretch of an OpenDocument
	paragraph, a span of a text file."""

	def __init__(self, text, write):
		self.text = text
		self.write = write


class Pieces:
	"""The text of one unit as stretches it is made of, for finding words and changing them in the bytes. Each stretch is
	(text, kind, data): "chars" (text that can be changed: data is (holder, where it begins in the holder)), "atom" (one
	element that stands for white space, such as a tab or kept spaces: data is (part, start, end), taken out where a match
	covers it whole), or "fixed" (text that must not be changed, as a field's result or a note's mark: data is what it
	is, in words)."""

	def __init__(self):
		self.items = []

	def chars(self, holder, first=0, last=None):
		text = holder.text[first:last]
		if text:
			self.items.append((text, "chars", (holder, first)))

	def atom(self, text, part, start, end):
		self.items.append((text, "atom", (part, start, end)))

	def fixed(self, text, reason):
		if text:
			self.items.append((text, "fixed", reason))

	def mark(self, reason):
		"""A place inside the text that no change may cross, such as Markdown's marks for bold: it reads as nothing."""
		self.items.append(("", "fixed", reason))

	@property
	def text(self):
		return "".join(item[0] for item in self.items)

	def fixedReasons(self):
		return [item[2] for item in self.items if item[1] == "fixed"]

	def replace(self, old, new, change):
		"""Every place of old in these stretches replaced by new, added to change. Returns how many places; raises Refused
		where a place is in a field's result or another fixed stretch."""
		found = pattern(old)
		text = self.text
		matches = list(found.finditer(text)) if found else []
		if not matches:
			return 0
		bounds, at = [], 0
		for item in self.items:
			bounds.append((at, at + len(item[0])))
			at += len(item[0])
		edits = {}
		removed = []
		for match in matches:
			start, end = match.span()
			insert = capitalLike(match.group(0), old, new)
			covered = [index for index, (first, last) in enumerate(bounds) if first < end and last > start]
			placed = False
			for index in covered:
				piece, (first, last) = self.items[index], bounds[index]
				local = (max(start, first) - first, min(end, last) - first)
				if piece[1] == "fixed":
					raise Refused(said(f'"{match.group(0)}" is part of {piece[2]}, which VisionClaw does not change'))
				if piece[1] == "atom":
					if local != (0, len(piece[0])):
						raise Refused(said(f'"{match.group(0)}" is written partly as kept spaces, so VisionClaw cannot change it there'))
					removed.append(piece[2])
					continue
				holder, begin = piece[2]
				slot = edits.setdefault(id(holder), (holder, []))
				slot[1].append((begin + local[0], begin + local[1], "" if placed else insert))
				placed = True
			if not placed:
				raise Refused(said(f'"{match.group(0)}" is no text VisionClaw can change'))
		for holder, pieceEdits in edits.values():
			text = holder.text
			for first, last, insert in sorted(pieceEdits, reverse=True):
				text = text[:first] + insert + text[last:]
			holder.write(text, change)
		for part, start, end in removed:
			change.add(part, start, end, b"")
		return len(matches)


def tidy(text):
	"""A unit's text as the readers give it: each line's white space one space, empty lines left out."""
	lines = [" ".join(line.replace("\t", " ").split()) for line in str(text or "").split("\n")]
	return "\n".join(line for line in lines if line).strip()


# --- A document opened for editing ---

class Editable:
	"""A document read for editing. path; ending; data: its bytes as read; digest; doc: the Phase 2a reader's Document of
	it, for the check; units; sheets. The engine of its kind finds the units and plans the changes."""

	def __init__(self, path, data, doc):
		self.path = path
		self.name = os.path.basename(path)
		self.ending = os.path.splitext(path)[1].lower()
		self.data = data
		self.digest = digestOf(data)
		self.doc = doc
		self.units = []
		self.sheets = []
		self.engine = None
		self.work = None

	# --- Finding places ---

	def paragraph(self, number):
		"""The paragraph of that number among the document's paragraphs of text (not headings, list items or tables);
		-1 is the last; None where there is no such paragraph."""
		found = [unit for unit in self.units if unit.kind == PARAGRAPH and not unit.table]
		if number == -1 and found:
			return found[-1]
		if number and 0 < number <= len(found):
			return found[number - 1]
		return None

	def item(self, number):
		found = [unit for unit in self.units if unit.kind == ITEM]
		if number == -1 and found:
			return found[-1]
		if number and 0 < number <= len(found):
			return found[number - 1]
		return None

	def heading(self, name):
		"""The heading the words name: the one that says exactly that, else the one that has the words; None where none or
		more than one does."""
		heads = [unit for unit in self.units if unit.kind == HEADING]
		same = [unit for unit in heads if words(unit.text).lower() == words(name).lower()]
		if same:
			return same[0]
		found = pattern(name)
		have = [unit for unit in heads if found and found.search(unit.text)]
		return have[0] if len(have) == 1 else None

	def section(self, head):
		"""The units under a heading, up to the next heading of its level or higher."""
		inside, found = False, []
		for unit in self.units:
			if unit is head:
				inside = True
				continue
			if inside:
				if unit.kind == HEADING and unit.level <= head.level:
					break
				found.append(unit)
		return found

	def matching(self, text, kinds=None, slide=None, sheet=None):
		"""The units whose text has the words, white space and case aside."""
		found = pattern(text)
		if found is None:
			return []
		kinds = kinds or (HEADING, PARAGRAPH, ITEM, TITLE, TEXT, NOTES, CELL)
		return [unit for unit in self.units if unit.kind in kinds and (slide is None or unit.slide == slide)
			and (sheet is None or (unit.sheet or "").lower() == str(sheet).lower()) and found.search(unit.text)]

	def pictures(self, slide=None):
		return [unit for unit in self.units if unit.kind == PICTURE and (slide is None or unit.slide == slide)]

	def cell(self, sheet, ref):
		sheet = self.sheetNamed(sheet)
		ref = str(ref or "").upper().replace("$", "")
		for unit in self.units:
			if unit.kind == CELL and unit.ref == ref and (unit.sheet or None) == sheet:
				return unit
		return None

	def sheetNamed(self, name):
		"""A sheet's own name from the words (any case), the only sheet where none is named; None for a CSV file."""
		if not self.sheets:
			return None
		if not name:
			return self.sheets[0]
		for sheet in self.sheets:
			if sheet.lower() == str(name).lower():
				return sheet
		raise Refused(said(f"{self.name} has no sheet called {name}. Its sheets are: {', '.join(self.sheets)}"))

	def title(self, slide):
		return next((unit for unit in self.units if unit.kind == TITLE and unit.slide == slide), None)

	def notes(self, slide):
		return next((unit for unit in self.units if unit.kind == NOTES and unit.slide == slide), None)

	def slides(self):
		return max([unit.slide for unit in self.units if unit.slide] or [0])

	# --- Planning and applying ---

	def plan(self, op):
		"""The change an operation makes, with what the place says before and after; Refused where it is not made."""
		for name in ("unit",):
			unit = getattr(op, name, None)
			if unit is not None and unit not in self.units:
				raise Refused(said("That place is not in this document"))
		try:
			change = self.engine.plan(op)
		except (xmlspans.XmlRefused, rezip.ZipRefused) as e:
			raise Refused(said(f"VisionClaw could not change {self.name}: {e}")) from e
		if not change.splices:
			raise Refused(said("There was nothing to change"))
		return change

	def apply(self, change):
		"""The whole file's bytes with the change made."""
		try:
			return self.engine.apply(change)
		except (xmlspans.XmlRefused, rezip.ZipRefused) as e:
			raise Refused(said(f"VisionClaw could not change {self.name}: {e}")) from e


def _number(units):
	"""Count the paragraphs of text, the items and the pictures, in order."""
	counts = {}
	for unit in units:
		if unit.kind in (PARAGRAPH, ITEM, PICTURE) and not unit.table:
			key = (unit.kind, unit.slide if unit.kind == PICTURE and unit.slide else None)
			counts[key] = counts.get(key, 0) + 1
			unit.number = counts[key]


_ENGINES = {
	".docx": ("editword", "Word"), ".odt": ("editodf", "Writer"), ".odp": ("editodf", "Impress"), ".ods": ("editcalc", "Calc"),
	".xlsx": ("editsheet", "Excel"), ".pptx": ("editslides", "PowerPoint"), ".txt": ("edittext", "Plain"),
	".md": ("edittext", "Markdown"), ".csv": ("edittext", "Csv")}


def _engine(ending):
	import importlib
	module, name = _ENGINES[ending]
	return getattr(importlib.import_module("." + module, __package__), name)


# Signs that a package holds macros or a signature: an edit would run around the first and break the second.
_MACROS = re.compile(r"(^|/)vbaProject\.bin$|^Basic/|^Scripts/|(^|/)vbaData\.xml$", re.IGNORECASE)
_SIGNED = re.compile(r"^_xmlsignatures/|^META-INF/(documentsignatures|macrosignatures)\.xml$", re.IGNORECASE)


def load(path, stop=None):
	"""A document opened for editing. Raises Refused with the whole sentence where it may not be edited."""
	from . import read as readDocument
	reason = refusal(path)
	if reason:
		raise Refused(reason)
	name = os.path.basename(path)
	try:
		data = _bytes(path)
	except OSError as e:
		raise Refused(said(f"{name} could not be read: {e}")) from e
	try:
		doc = readDocument(path, stop=stop)
	except model.Stopped:
		raise
	except model.DocumentError as e:
		raise Refused(said(str(e))) from e
	ed = Editable(path, data, doc)
	if ed.ending not in (".txt", ".md", ".csv"):
		try:
			package = rezip.Package(data)
		except rezip.ZipRefused as e:
			raise Refused(said(f"{name} cannot be edited safely: {e}")) from e
		for entry in package.names():
			if _MACROS.search(entry):
				raise Refused(said(f"{name} holds macros, and VisionClaw never edits a file with macros"))
			if _SIGNED.search(entry):
				raise Refused(said(f"{name} is signed, and a change would break its signature. Ask its author for a copy "
					"that is not signed"))
		ed.package = package
	try:
		ed.engine = _engine(ed.ending)(ed)
	except (xmlspans.XmlRefused, rezip.ZipRefused) as e:
		raise Refused(said(f"{name} cannot be edited safely: {e}")) from e
	ed.units = ed.engine.units
	_number(ed.units)
	return ed


def readOnly(path, doc=None, stop=None):
	"""A document opened only to find its places, never to change them (Group 8a, idea 3 of docs/PLAN-chatbot.md: an
	accessibility check finds the places a fix would be made in): a file that is open in a program, read-only or that holds
	macros is read too, since nothing is written. Never planned on to write: a change goes through load, which refuses those.
	doc: the Phase 2a reader's Document of it, where it was read already. Raises Refused where its kind is not one VisionClaw
	edits or it cannot be read."""
	from . import read as readDocument
	name = os.path.basename(path)
	ending = os.path.splitext(name)[1].lower()
	if ending not in EDITABLE:
		raise Refused(said(f"VisionClaw does not change {name}'s kind of file"))
	try:
		data = _bytes(path)
		if doc is None:
			doc = readDocument(path, stop=stop)
	except model.Stopped:
		raise
	except (OSError, model.DocumentError) as e:
		raise Refused(said(f"{name} could not be read: {e}")) from e
	ed = Editable(path, data, doc)
	try:
		if ending not in (".txt", ".md", ".csv"):
			ed.package = rezip.Package(data)
		ed.engine = _engine(ending)(ed)
	except (xmlspans.XmlRefused, rezip.ZipRefused) as e:
		raise Refused(said(f"{name} cannot be read for its places: {e}")) from e
	ed.units = ed.engine.units
	_number(ed.units)
	return ed


# --- The check: the reader sees only the asked change ---

def _sig(block):
	if block.kind == model.TABLE:
		return (block.kind, repr([[words(cell) for cell in row] for row in (block.rows or ())]), 0)
	return (block.kind, words(block.text), block.level if block.kind in (model.HEADING, model.ITEM) else 0)


def _flow(doc):
	"""The blocks that are not a sheet's table, as signatures."""
	return [_sig(block) for block in doc.blocks if not (block.kind == model.TABLE and block.cells is not None)]


def _sheetsOf(doc):
	"""{sheet: {ref: (text, formula, value)}} of every sheet's table (a CSV file's is the sheet None)."""
	found = {}
	for block in doc.blocks:
		if block.kind == model.TABLE and block.cells is not None:
			sheet = block.address.sheet
			cells = found.setdefault(sheet, {})
			for ref, cell in block.cells.items():
				cells[ref] = (words(cell.text), cell.formula or "", cell.value)
	return found


def flowOf(doc):
	"""A document's blocks that are not a sheet's table, as (kind, words, level), for comparing two readings of it (Group 8a,
	idea 7: the changes accepted in proofreading checked together, claw/chatproof.composite)."""
	return _flow(doc)


def sheetsOf(doc):
	"""Every sheet's cells as {sheet: {ref: (text, formula, value)}}, for comparing two readings of a document."""
	return _sheetsOf(doc)


def _same(first, second):
	return sorted(first) == sorted(second)


def _compareFlow(old, new, expect):
	""""" where the blocks changed exactly as expected, else what differs, in words."""
	removed, added = [], []
	for tag, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
		if tag in ("replace", "delete"):
			removed.extend(old[a:b])
		if tag in ("replace", "insert"):
			added.extend(new[c:d])
	wantRemoved = [(kind, words(text), None) for kind, text, _new, _newText, _level in expect.pairs]
	wantAdded = [(kind, words(text), level) for _old, _oldText, kind, text, level in expect.pairs]
	wantRemoved += [(kind, words(text), None) for kind, text in expect.deleted]
	wantAdded += [(kind, words(text), level) for kind, text, level in expect.inserted]
	if expect.words:
		old_, new_ = expect.words
		taken = [block for block in removed if pattern(old_) and pattern(old_).search(block[1])]
		for block in taken:
			wantRemoved.append((block[0], block[1], None))
			wantAdded.append((block[0], words(replaced(block[1], old_, new_)), block[2]))

	def key(block, level):
		return (block[0], block[1]) + ((block[2],) if level is not None else ())

	def matches(found, wanted):
		found = list(found)
		for want in wanted:
			kind, text, level = want
			hit = next((block for block in found if block[0] == kind and block[1] == text
				and (level is None or block[2] == level)), None)
			if hit is None:
				return f"{kind} {text!r}"
			found.remove(hit)
		if found:
			return f"{found[0][0]} {found[0][1]!r}"
		return ""

	missing = matches(removed, wantRemoved)
	if missing:
		return f"a part was changed that was not asked about, or the asked change is not there ({missing})"
	missing = matches(added, wantAdded)
	if missing:
		return f"the new file does not read as asked ({missing})"
	return ""


def _compareCells(old, new, expect):
	for sheet in sorted(set(old) | set(new), key=lambda name: str(name)):
		before, after = old.get(sheet, {}), new.get(sheet, {})
		asked = expect.cells.get(sheet, {})
		cleared = expect.cleared.get(sheet, set())
		for ref in sorted(set(before) | set(after) | set(asked)):
			if ref in asked:
				how, value = asked[ref]
				text, formula, got = after.get(ref, ("", "", None))
				if how == "formula" and formula != value:
					return f"the cell {ref} reads back with the formula {formula or 'none'}, not {value}"
				if how == "number" and not (isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - value) < 1e-9):
					return f"the cell {ref} reads back as {text!r}, not {model.number(value)}"
				if how == "text" and text != words(value):
					return f"the cell {ref} reads back as {text!r}, not {value!r}"
				continue
			if ref in cleared:
				if before.get(ref, ("", "", None))[1] != after.get(ref, ("", "", None))[1]:
					return f"the formula in {ref} changed, which was not asked"
				continue
			if before.get(ref, ("", "", None))[:2] != after.get(ref, ("", "", None))[:2]:
				return f"the cell {ref} changed, which was not asked"
	return ""


def compare(oldDoc, newDoc, change):
	""""" where the new document reads as the old one with exactly the change made, else what differs, in words."""
	problem = _compareFlow(_flow(oldDoc), _flow(newDoc), change.expect)
	if problem:
		return problem
	return _compareCells(_sheetsOf(oldDoc), _sheetsOf(newDoc), change.expect)


def check(ed, change, data, work=None):
	"""Hold the new bytes against what was asked: every other part of a zip copied unchanged, every changed part whole XML,
	and the document read back by the Phase 2a reader with only the asked change. Returns "" where all holds, else what does
	not, in words. The new bytes are read from a file in a folder of the check's own, deleted however it ends."""
	from . import read as readDocument
	if ed.ending not in (".txt", ".md", ".csv"):
		try:
			differ = rezip.sameExcept(ed.data, data, set(change.parts))
		except rezip.ZipRefused as e:
			return f"the new file is not a whole zip ({e})"
		if differ:
			return f"other parts of the file changed ({', '.join(differ)})"
		package = rezip.Package(data)
		for part in change.parts:
			try:
				xmlspans.parse(package.read(part))
			except (xmlspans.XmlRefused, rezip.ZipRefused) as e:
				return f"the changed part {part} is not whole ({e})"
	if work:
		os.makedirs(work, exist_ok=True)
	folder = tempfile.mkdtemp(prefix="vc-edit-", dir=work or None)
	try:
		path = os.path.join(folder, "edited" + ed.ending)
		with open(path, "wb") as handle:
			handle.write(data)
		try:
			newDoc = readDocument(path)
		except model.DocumentError as e:
			return f"the new file cannot be read ({e})"
		return compare(ed.doc, newDoc, change)
	finally:
		shutil.rmtree(folder, ignore_errors=True)


# --- The backups ---

class Backups:
	"""VisionClaw's store of the documents as they were before an edit: one folder for each edit, kept BACKUP_DAYS and
	BACKUP_BYTES at most, the oldest going first (claw/pskeep.py does the pruning, as for PowerShell's backups)."""

	def __init__(self, root):
		self.root = root
		self.keep_ = pskeep.Keep(root)
		self.keep_.backups = root

	def keep(self, path):
		"""Copy a file into a folder of its own in the store; returns the copy's path. Raises OSError where it cannot."""
		stamp = time.strftime("%Y%m%d-%H%M%S")
		os.makedirs(self.root, exist_ok=True)
		for count in range(1, 1000):
			folder = os.path.join(self.root, f"{stamp}-{count:03d}")
			try:
				os.makedirs(folder)
				break
			except FileExistsError:
				continue
		else:
			raise OSError("no free folder for the backup")
		copy = os.path.join(folder, os.path.basename(path))
		try:
			self.keep_.marked(folder)
			shutil.copy2(path, copy)
		except BaseException:
			shutil.rmtree(folder, ignore_errors=True)
			raise
		return copy

	def prune(self, now=None):
		"""Take away backups older than BACKUP_DAYS and the oldest beyond BACKUP_BYTES: (how many went, bytes freed)."""
		return self.keep_.pruneBackups(BACKUP_DAYS, BACKUP_BYTES, now)


def keptUntil(now=None):
	"""The day until which a backup made now is kept, in words: "December 30"; "this private chat ends" in a private chat."""
	if debuglog.isPrivate():
		from .. import chatprivate
		return chatprivate.UNTIL
	day = datetime.date.fromtimestamp(now or time.time()) + datetime.timedelta(days=BACKUP_DAYS)
	return day.strftime("%B ") + str(day.day)


class Done:
	"""What commit did: backup (the copy of the file as it was), before and after (the file's SHA-256 before and after),
	until (the day the backup is kept until, in words), size (the edited file's bytes)."""

	def __init__(self, backup, before, after, until, size):
		self.backup, self.before, self.after, self.until, self.size = backup, before, after, until, size

	def __repr__(self):
		return f"Done({self.backup!r}, until {self.until})"


def _write(path, data):
	with safewrite.atomic(path, mode="wb") as handle:
		handle.write(data)
		handle.flush()
		os.fsync(handle.fileno())


def commit(ed, change, backups, work=None):
	"""Make the change in the file: refused where it is open, read-only or changed since it was read; checked before
	anything is written; a backup first; written whole or not at all; read back from the disk and checked again, and the
	backup put back where that fails. Returns Done; raises Refused with the whole sentence."""
	reason = refusal(ed.path)
	if reason:
		raise Refused(reason)
	try:
		now = _bytes(ed.path)
	except OSError as e:
		raise Refused(said(f"{ed.name} could not be read again: {e}")) from e
	if digestOf(now) != ed.digest:
		raise Refused(said(f"{ed.name} was changed since VisionClaw read it. Ask again, and it is read as it is now"))
	data = ed.apply(change)
	problem = check(ed, change, data, work)
	if problem:
		raise Refused(said(f"VisionClaw checked the changed file before writing it, and {problem}"))
	try:
		copy = backups.keep(ed.path)
	except OSError as e:
		raise Refused(said(f"No backup of {ed.name} could be made ({e}), so it was not changed")) from e
	if digestOf(_bytes(copy)) != ed.digest:
		raise Refused(said(f"The backup of {ed.name} did not come out the same, so it was not changed"))
	try:
		_write(ed.path, data)
	except OSError as e:
		raise Refused(said(f"{ed.name} could not be written ({e}); it is as it was")) from e
	back = b""
	try:
		back = _bytes(ed.path)
	except OSError:
		pass
	problem = "" if back == data else "it did not read back as written"
	if not problem:
		problem = check(ed, change, back, work)
	if problem:
		_write(ed.path, ed.data)
		if digestOf(_bytes(ed.path)) != ed.digest:
			raise Refused(f"VisionClaw changed {ed.name}, but reading it back found that {problem}, and putting it back did "
				f"not work either. The copy from before is {copy}.")
		raise Refused(said(f"VisionClaw changed {ed.name}, but reading it back found that {problem}, so it put it back as "
			"it was"))
	try:
		backups.prune()
	except OSError:
		pass
	return Done(copy, ed.digest, digestOf(back), keptUntil(), len(back))


def commitWhole(path, before, data, backups):
	"""Write a document whole after several changes were made in a working copy of it, each with its own operation and its
	own check (Group 8a, idea 7 of docs/PLAN-chatbot.md: the suggestions the user accepted in proofreading, with one backup
	and one undo for all of them). before: the SHA-256 the file had when it was read; data: the new bytes, checked by the
	caller against the file as it was read. Refused where the file is open, read-only or changed since it was read; a backup
	first, read back; written whole or not at all; read back from the disk, and put back where it does not read back as
	written. Returns Done; raises Refused with the whole sentence."""
	name = os.path.basename(path)
	reason = refusal(path)
	if reason:
		raise Refused(reason)
	try:
		now = _bytes(path)
	except OSError as e:
		raise Refused(said(f"{name} could not be read again: {e}")) from e
	if digestOf(now) != before:
		raise Refused(said(f"{name} was changed since VisionClaw read it. Ask again, and it is read as it is now"))
	try:
		copy = backups.keep(path)
	except OSError as e:
		raise Refused(said(f"No backup of {name} could be made ({e}), so it was not changed")) from e
	if digestOf(_bytes(copy)) != before:
		raise Refused(said(f"The backup of {name} did not come out the same, so it was not changed"))
	try:
		_write(path, data)
	except OSError as e:
		raise Refused(said(f"{name} could not be written ({e}); it is as it was")) from e
	back = b""
	try:
		back = _bytes(path)
	except OSError:
		pass
	if back != data:
		_write(path, now)
		if digestOf(_bytes(path)) != before:
			raise Refused(f"VisionClaw changed {name}, but it did not read back as written, and putting it back did not work "
				f"either. The copy from before is {copy}.")
		raise Refused(said(f"VisionClaw changed {name}, but it did not read back as written, so it put it back as it was"))
	try:
		backups.prune()
	except OSError:
		pass
	return Done(copy, before, digestOf(back), keptUntil(), len(back))


def restore(path, backup, before, after):
	"""Put a document back as it was before VisionClaw edited it: only while it is as VisionClaw left it (its SHA-256 is
	after), from a backup that is as it was (its SHA-256 is before). Returns the sentence; raises Refused."""
	name = os.path.basename(path)
	if not os.path.isfile(path):
		raise Refused(f"{name} is no longer where it was, so nothing was put back.")
	try:
		now = _bytes(path)
	except OSError as e:
		raise Refused(f"{name} could not be read ({e}), so nothing was put back.") from e
	if digestOf(now) != after:
		raise Refused(f"{name} was changed after VisionClaw edited it, so nothing was put back, and your later changes are "
			f"kept. The copy from before VisionClaw's change is {backup} while VisionClaw keeps it.")
	try:
		copy = _bytes(backup)
	except OSError:
		raise Refused(f"The copy of {name} from before VisionClaw's change is gone (backups are kept {BACKUP_DAYS} days), so "
			"nothing was put back.")
	if digestOf(copy) != before:
		raise Refused(f"The copy of {name} from before VisionClaw's change is not as it was kept, so nothing was put back.")
	reason = refusal(path)
	if reason:
		raise Refused(reason.replace(NOTHING, "Nothing was put back."))
	_write(path, copy)
	if digestOf(_bytes(path)) != before:
		raise Refused(f"{name} was put back, but it did not read back the same as before. The copy from before is {backup}.")
	return f"{name} is as it was before VisionClaw changed it: the very same bytes."
