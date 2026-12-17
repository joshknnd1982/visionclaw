# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the tables of a picture, a PDF or a document, read cell by cell, and how sure VisionClaw is of each cell
# (Group 8a, idea 6 of docs/PLAN-chatbot.md). Where a table comes from decides how sure its words are:
# - a PDF's own text (TEXT): read with the place of every piece of it (pdfPage), so its words are the file's own, exactly;
#   only where a cell begins and ends is worked out, by idea 4's plain code (documents/scan.py), from where they stand;
# - a page or a picture read by OCR (OCR): the words OCR read with their places, put back into a table the same way; OCR can
#   read a letter for a digit, miss a cell, or drop a digit, so every cell is checked by plain code (check);
# - a document's own table (DOCUMENT): its cells as the file holds them, exactly.
# What check holds against a table read by OCR, column by column (a column is one of numbers where most of its cells are):
# a cell with a letter OCR often reads for a digit (O for 0, l for 1, S for 5); a cell that is no number among numbers; an
# empty cell where the rest of its column is filled; a number with fewer or more decimals than the rest of its column; and a
# Total row (data.isTotalLabel) that does not add up. A Total row that adds up confirms its column: a letter read for a
# digit there is put right, and that is kept as a change, said with what OCR read. The model that sees may read a doubtful
# cell again from its picture (chatwork.py); what is then written is plain code's (settle): where the two readings agree,
# up to OCR's usual mistakes, the cell is put right and said; where they differ, OCR's reading stays and both are said.
# Nothing is ever put right silently: every change is kept and said, every doubt left is said, with the cell's name.
#
# The places of a PDF's text are read through the vendored pypdf 7.4.0's own layout code (its _layout_mode: each text show
# operation's start, end, line and height, read in its source on 2026-12-17), which the vendored copy pins; where it cannot
# be read, the page is read from its picture instead (chatwork.py). pypdf only reads here. No NVDA imports.

import re

from . import data, model, scan

# Where a table's words come from.
TEXT, OCR, DOCUMENT = "text", "ocr", "document"
EXACT = (TEXT, DOCUMENT)

# What a doubt is about.
LETTER, NOT_NUMBER, EMPTY, DECIMALS, TOTAL, DIFFERS, BY_MODEL = (
	"letter", "not a number", "empty", "decimals", "total", "differs", "by the model")

# A column is one of numbers where at least this many of its data cells are numbers, and they are at least this share of
# its filled cells (a dash or "n/a" not counted).
NUMBER_CELLS = 3
NUMBER_SHARE = 0.75
# An empty cell is doubtful where at least this many other data cells of its column are filled, and all of them are.
FILLED_CELLS = 3
# A total agrees with its column where they differ by less than this.
CENT = 0.005
# Texts in a column of numbers that say there is none: no doubt.
_NONE = frozenset(("-", "–", "—", "n/a", "na", "n.a.", "none", "nil", "free", "tbc", "tba", "x", "?", "..."))
# The letters OCR reads for a digit, and the digit (read from the common confusions of OCR: a round O for a zero, a small
# l or a capital I or a bar for a one, an S for a five, a B for an eight, a Z for a two).
_FOR_DIGIT = {"O": "0", "o": "0", "l": "1", "I": "1", "|": "1", "S": "5", "B": "8", "Z": "2"}


# --- A PDF's own text, with its places ---

def _reader(path, password=""):
	from . import pdf
	pypdf = pdf.library()
	reader = pypdf.PdfReader(path, strict=False)
	if reader.is_encrypted:
		try:
			result = reader.decrypt(password or "")
		except Exception:
			result = 0
		if not result:
			raise model.PasswordNeeded("locked")
	return reader


def _textRuns(page):
	"""Every piece of text a page shows, as pypdf's layout code reads it: (text, start x, end x, baseline y, height), in the
	page's points. None where pypdf's layout code cannot be used on it."""
	try:
		from ..vendor.pypdf.generic import ContentStream
		from ..vendor.pypdf._text_extraction._layout_mode import _fixed_width_page as fixed
		from ..vendor.pypdf._text_extraction._layout_mode._text_state_manager import TextStateManager
	except Exception:
		return None
	try:
		fonts = page._layout_mode_fonts()
		contents = page.get("/Contents")
		if contents is None:
			return []
		contents = contents.get_object()
		ops = iter(ContentStream(contents, page.pdf, "bytes").operations)
		state = TextStateManager()
		shown = []
		for operands, op in ops:
			if op in (b"BT", b"q"):
				_groups, found = fixed.recurse_to_target_op(ops, state, b"ET" if op == b"BT" else b"Q", fonts, True)
				shown.extend(found)
			elif op == b"Tf":
				fixed.set_font_operation(state, fonts, operands)
			else:
				state.set_state_param(op, operands)
	except Exception:
		return None
	runs = []
	for piece in shown:
		try:
			if piece.rotated or not piece.font.interpretable:
				continue
			text = str(piece.text or "")
			if not text.strip():
				continue
			runs.append((text, float(piece.tx), float(piece.displaced_tx), float(piece.ty), float(piece.font_height)))
		except Exception:
			continue
	return runs


def _width(text):
	return max(0.25, scan._letterWidths(text))


def pdfPage(path, number, password=""):
	"""A page of a PDF read from its own text, as scan.Page: every word with its place, measured from the page's top left in
	points, as OCR gives a picture's words. None where the page is not there, has no text (a page that is a picture), or
	its text's places cannot be read; then it is read from its picture."""
	try:
		reader = _reader(path, password)
		if not 1 <= number <= len(reader.pages):
			return None
		page = reader.pages[number - 1]
		box = page.mediabox
		left, bottom = float(box.left), float(box.bottom)
		width, height = float(box.width), float(box.height)
	except model.PasswordNeeded:
		raise
	except Exception:
		return None
	runs = _textRuns(page)
	if not runs:
		return None
	top = bottom + height
	# A run's pieces on one line, a few letters at a time (a TJ array), are joined where nothing but kerning is between them.
	runs.sort(key=lambda run: (-round(run[3], 1), run[1]))
	joined = []
	for text, start, end, base, size in runs:
		if joined:
			last = joined[-1]
			sameLine = abs(last[3] - base) <= 0.3 * max(size, last[4])
			if sameLine and abs(start - last[1]) < 0.05 * size:
				if text.strip() == last[0].strip():
					# The same words drawn again a hair's breadth away, as some programs draw bold: one.
					continue
				# Two strings of one TJ array with no spacing between them: pypdf 7.4.0 gives the second the first's start
				# (read on 2026-12-17 with a page made for it); it follows the first.
				start, end = last[2], last[2] + (end - start)
			gap = start - last[2]
			if sameLine and -0.1 * size <= gap <= 0.15 * size:
				joined[-1] = (last[0] + text, last[1], end, last[3], max(last[4], size))
				continue
			if sameLine and 0.15 * size < gap <= 0.45 * size and not last[0].endswith(" ") and not text.startswith(" "):
				# A space's width apart: one run with a space.
				joined[-1] = (last[0] + " " + text, last[1], end, last[3], max(last[4], size))
				continue
		joined.append((text, start, end, base, size))
	lines = []
	for text, start, end, base, size in joined:
		words = text.split()
		if not words:
			continue
		# Each word's width is its share of the run's, by the widths its letters have (scan._letterWidths), a space as one.
		total = sum(_width(word) for word in words) + 0.278 * (len(words) - 1)
		unit = (end - start) / total if total > 0 else 0
		x = start
		line = []
		for word in words:
			span = _width(word) * unit
			# The top of the letters, three quarters of the height above the baseline.
			line.append({"text": word, "x": round(x - left, 2), "y": round(top - base - 0.75 * size, 2), "width": round(max(0.5, span), 2),
				"height": round(size, 2)})
			x += span + 0.278 * unit
		lines.append(line)
	if not lines:
		return None
	return scan.Page(number, (width, height), lines, exact=True)


# --- The tables found ---

class Found:
	"""A table found. rows: its cells' texts, the first row its header row. page: the page it is on (0 in a document of no
	pages). source: TEXT, OCR or DOCUMENT. heading: the words over it (a heading, or a short line right above it); "" for
	none. boxes: where each cell is in the page's picture, for a table read by OCR; else None. changes: the cells put right,
	each a Change. read: the cells the model read again. sheet: the name of its sheet in the file made. doubts: the cells left
	to check, each a Doubt."""

	__slots__ = ("rows", "page", "source", "heading", "boxes", "changes", "read", "sheet", "doubts")

	def __init__(self, rows, page=0, source=OCR, heading="", boxes=None):
		self.rows = [list(row) for row in rows]
		self.page = page
		self.source = source
		self.heading = heading or ""
		self.boxes = boxes
		self.changes = []
		self.read = set()
		self.sheet = ""
		self.doubts = []

	def width(self):
		return max((len(row) for row in self.rows), default=0)

	def __repr__(self):
		return f"Found({self.heading!r}, page {self.page}, {self.source}, {len(self.rows)} rows)"


class Change:
	"""A cell put right: where (row, col, counted from 0, the header row being 0), what was read (was), what is written
	(now), and why, in words."""

	def __init__(self, row, col, was, now, why):
		self.row, self.col, self.was, self.now, self.why = row, col, was, now, why


class Doubt:
	"""A cell to check: where, what it holds (text), what kind of doubt, and why, in words that follow "it reads ...:"."""

	def __init__(self, row, col, kind, text, why):
		self.row, self.col, self.kind, self.text, self.why = row, col, kind, text, why

	def __repr__(self):
		return f"Doubt({self.row}, {self.col}, {self.kind}, {self.text!r})"


def _caption(blocks, at):
	"""The words over the table at blocks[at]: the nearest heading since the table before it, else a short line right above
	it that is no sentence ("Costs", "Rent paid in 2026")."""
	for back in range(at - 1, -1, -1):
		block = blocks[back]
		if block.kind == model.TABLE:
			break
		if block.kind == model.HEADING:
			return " ".join(block.text.split())
	if at > 0:
		block = blocks[at - 1]
		text = " ".join(block.text.split())
		if block.kind == model.PARAGRAPH and text and len(text.split()) <= 8 and not re.search(r"[.!?;,]$", text) \
				and not block.get("byVisionClaw"):
			return text
	return ""


def _usable(rows):
	"""A table worth making a sheet of: two rows at least, two columns at least."""
	return len(rows) >= 2 and max((len(row) for row in rows), default=0) >= 2


def fromRebuilt(rebuilt, sources):
	"""The tables idea 4's plain code put back together (scan.rebuild): Found each, in order. sources: {page: TEXT or OCR}."""
	found = []
	blocks = list(rebuilt.blocks or ())
	for at, block in enumerate(blocks):
		if block.kind != model.TABLE or not _usable(block.rows or ()):
			continue
		page = block.address.page or 0
		width = max(len(row) for row in block.rows)
		rows = [list(row) + [""] * (width - len(row)) for row in block.rows]
		found.append(Found(rows, page, sources.get(page, OCR), _caption(blocks, at), block.get("boxes")))
	return found


def fromDocument(doc):
	"""A document's own tables: Found each, exactly as the file holds them, with the heading over each."""
	found = []
	blocks = list(doc.blocks or ())
	for at, block in enumerate(blocks):
		if block.kind != model.TABLE or not block.rows or not _usable(block.rows):
			continue
		width = max(len(row) for row in block.rows)
		rows = [[" ".join(str(cell or "").split()) for cell in row] + [""] * (width - len(row)) for row in block.rows]
		found.append(Found(rows, block.address.page or block.address.slide or 0, DOCUMENT, _caption(blocks, at)))
	return found


def cellName(row, col):
	"""A cell's name on a sheet whose first row is the table's header row: row 0, column 0 is A1."""
	return model.ref(row + 1, col + 1)


# --- How sure: plain code's checks ---

def _clean(text):
	return " ".join(str(text or "").split())


def _number(text):
	"""(value, kind, symbol, decimals) where a text is a number as data.parseText reads it; else None."""
	value, kind, symbol, decimals = data.parseText(text)
	if kind in data.NUMERIC and isinstance(value, (int, float)) and not isinstance(value, bool):
		return value, kind, symbol, decimals
	return None


def confused(text):
	"""A cell's text with the letters OCR reads for a digit put back as the digit, where the text has a digit already and is
	then a number ("$255.5O" is "$255.50", "4O" is "40"); None where it is no such text."""
	text = _clean(text)
	if not text or not any(char.isdigit() for char in text) or " " in text:
		return None
	if _number(text) is not None:
		return None
	changed = "".join(_FOR_DIGIT.get(char, char) for char in text)
	if changed == text or _number(changed) is None:
		return None
	return changed


def _none(text):
	return _clean(text).lower() in _NONE


def _totalRows(found):
	"""The rows (from 1) whose label says they hold the table's own totals."""
	return [at for at, row in enumerate(found.rows) if at and any(data.isTotalLabel(_clean(cell)) for cell in row[:2]
		if _clean(cell) and _number(cell) is None)]


def _columnName(found, col):
	header = found.rows[0] if found.rows else []
	name = _clean(header[col]) if col < len(header) else ""
	return name or f"column {model.column(col + 1)}"


def _rowName(found, row):
	"""What names a row: its first cell's words that are no number, else its number."""
	cells = found.rows[row]
	label = next((_clean(cell) for cell in cells if _clean(cell) and _number(cell) is None), "")
	return label or f"row {row + 1}"


def place(found, row, col):
	"""A cell said in words: "the Cost of Rain barrel"."""
	return f"the {_columnName(found, col)} of {_rowName(found, row)}"


def _show(value, symbol, decimals):
	"""A sum written as the column writes its numbers: its money sign and its decimals ("$472.00")."""
	shown = format(abs(value), f",.{max(0, int(decimals or 0))}f")
	return ("-" if value < 0 else "") + (symbol or "") + shown


def check(found):
	"""What plain code doubts of a table, and the columns a Total row confirms: (doubts, [names of the columns it
	confirms]). A table read by OCR only: a PDF's own text and a document's table are exact. Puts right, in found.rows, a
	letter read for a digit in a column its Total row confirms, and keeps that as a change (found.changes)."""
	if found.source in EXACT or len(found.rows) < 2:
		return [], []
	totals = set(_totalRows(found))
	dataRows = [at for at in range(1, len(found.rows)) if at not in totals]
	doubts, agreed = [], []
	for col in range(found.width()):
		cells = [(at, _clean(found.rows[at][col]) if col < len(found.rows[at]) else "") for at in dataRows]
		filled = [(at, text) for at, text in cells if text and not _none(text)]
		numbers = [(at, text, _number(text)) for at, text in filled if _number(text) is not None]
		mapped = [(at, text, confused(text)) for at, text in filled if _number(text) is None and confused(text)]
		numeric = len(numbers) >= NUMBER_CELLS and (len(numbers) + len(mapped)) >= NUMBER_SHARE * len(filled)
		if not numeric:
			continue
		name = _columnName(found, col)
		# A Total row: does its column add up to it, with the letters read for digits put back?
		confirmed = False
		for at in sorted(totals):
			text = _clean(found.rows[at][col]) if col < len(found.rows[at]) else ""
			said = _number(text)
			if said is None:
				continue
			values = []
			for _row, cell in filled:
				one = _number(cell) or _number(confused(cell) or "")
				if one is None:
					values = None
					break
				values.append(one[0])
			if values is None:
				continue
			added = sum(values)
			symbol, decimals = said[2], max([said[3]] + [one[3] for _a, _t, one in numbers])
			if abs(added - said[0]) < CENT * max(1, len(values)):
				confirmed = True
				agreed.append(name)
			else:
				doubts.append(Doubt(at, col, TOTAL, text, f"the {name} column adds up to {_show(added, symbol, decimals)}, not "
					f"the {text} its {_clean(found.rows[at][0]) or 'Total'} row says: one of its cells, or the total, may be "
					"misread"))
		for at, text, changed in mapped:
			if confirmed:
				found.rows[at][col] = changed
				found.changes.append(Change(at, col, text, changed, f'OCR read "{text}"; with its letters read as digits it is '
					f'{changed}, and the {name} column then adds up to its Total row, so {changed} was written'))
			else:
				doubts.append(Doubt(at, col, LETTER, text, "a number with a letter in it, which OCR may have read for a digit"))
		for at, text in filled:
			if _number(text) is None and not confused(text):
				doubts.append(Doubt(at, col, NOT_NUMBER, text, f"no number, though the rest of the {name} column are numbers"))
		# Decimals: most of the column's numbers have the same number of decimals, and this one has another.
		counts = {}
		for _at, _text, one in numbers:
			counts[one[3]] = counts.get(one[3], 0) + 1
		if counts and not confirmed:
			usual, many = max(counts.items(), key=lambda item: item[1])
			if usual >= 1 and many >= NUMBER_SHARE * len(numbers):
				for at, text, one in numbers:
					if one[3] != usual:
						doubts.append(Doubt(at, col, DECIMALS, text, f"{one[3]} decimal{'s' if one[3] != 1 else ''} where the rest "
							f"of the {name} column have {usual}, so a digit may have been missed"))
		# An empty cell where every other data cell of the column is filled.
		empty = [at for at, text in cells if not text]
		if len(empty) == 1 and len(cells) - 1 >= FILLED_CELLS:
			doubts.append(Doubt(empty[0], col, EMPTY, "", f"empty, though every other cell of the {name} column has something "
				"in it, so OCR may have missed it"))
	# Empty cells in a column of words are no doubt; a column of words is the table's own to say.
	doubts.sort(key=lambda doubt: (doubt.row, doubt.col))
	return doubts, agreed


def _same(a, b):
	return _clean(a).lower().replace(",", "") == _clean(b).lower().replace(",", "")


def _plausible(text, before):
	"""Whether what the model read can be a cell's words: short, one line, no sentence of its own."""
	text = _clean(text)
	if not text:
		return True
	if len(text) > max(40, 3 * len(_clean(before)) + 12):
		return False
	if re.search(r"[.!?]\s+\w", text) or len(text.split()) > 8:
		return False
	return True


def settle(found, doubt, read):
	"""The model's reading of a doubtful cell, held against OCR's by plain code: the cell put right where the two agree, up
	to the letters OCR reads for digits, or where OCR read nothing and the model read the kind of thing its column holds;
	OCR's reading kept where they differ. Returns the doubt that is left (with both readings said), or None."""
	read = " ".join(str(read or "").replace("\n", " ").split()).strip().strip('"').strip()
	found.read.add((doubt.row, doubt.col))
	before = doubt.text
	if not _plausible(read, before):
		return Doubt(doubt.row, doubt.col, DIFFERS, before, f"{doubt.why}; the model was asked to read it again and wrote no "
			"cell's words")
	if not read and not before:
		return None
	if _same(read, before):
		if doubt.kind in (LETTER, TOTAL):
			# Both read a letter where a digit belongs, or the same total: the doubt stays as plain code found it.
			return doubt
		return None
	numberRead = _number(read)
	if doubt.kind == LETTER and numberRead is not None and _same(confused(before) or "", read):
		found.rows[doubt.row][doubt.col] = read
		found.changes.append(Change(doubt.row, doubt.col, before, read, f'OCR read "{before}"; the model read "{read}" in the '
			f"picture, which is OCR's reading with its letters read as digits, so {read} was written"))
		return None
	if not before and read and doubt.kind == EMPTY:
		found.rows[doubt.row][doubt.col] = read
		found.changes.append(Change(doubt.row, doubt.col, "", read, f'OCR read nothing here; the model read "{read}" in the '
			"picture, which can be wrong"))
		return None
	shown = f'"{read}"' if read else "nothing"
	return Doubt(doubt.row, doubt.col, DIFFERS, before, f"{doubt.why}; the model read {shown} there in the picture, so the two "
		"readings differ")


def counted(found):
	"""How many cells a table has with something in them, the header row left out."""
	return sum(1 for row in found.rows[1:] for cell in row if _clean(cell))
