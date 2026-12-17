# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a document cut into small passages for retrieval, each keeping where it is: a page, a slide, a sheet and
# the cells it covers, the headings above it. Plain code finds the passages about a question and only those go to the
# model (docs/PLAN-chatbot.md, 4.4); the answer can then say where it came from. A passage never mixes two pages, slides,
# sheets or sections. A table becomes one line for each row, each value with its column's heading, and a sheet's rows
# also name their cells ("Row 7: Name (A7) Smith; Amount (B7) 30"), so that the model can name the cell it used.
# No NVDA imports.

from . import model
from .model import Address

# About this many characters a passage, ending at a block's end where it can.
PASSAGE_CHARS = 700


class Piece:
	"""One passage: its text, where it is, a title that says so, and its number among the document's passages."""

	__slots__ = ("text", "address", "title", "number")

	def __init__(self, text, address, title, number=0):
		self.text = text
		self.address = address
		self.title = title
		self.number = number

	def __repr__(self):
		return f"Piece({self.number}, {self.title!r}, {self.text[:40]!r})"


# A sheet's title may stand over its table in this many rows, each a single cell.
TITLE_ROWS = 2


def _says(row):
	"""Whether a row says what each column is: words in most of its cells, not a row of numbers."""
	filled = [text for text in row if str(text).strip()]
	return bool(filled) and len(filled) >= max(1, len(row) // 2) and not all(_isNumber(text) for text in filled)


def _title(block, at):
	"""Whether a sheet's row is a title over its table: one cell in it, merged across the columns or with a row of
	headings right under it."""
	rows = block.rows
	row = rows[at]
	filled = [col for col, text in enumerate(row) if str(text).strip()]
	if len(row) < 2 or len(filled) != 1 or at + 1 >= len(rows):
		return False
	numbers = block.get("rowNumbers")
	cell = model.ref(numbers[at], block.get("firstColumn", 1) + filled[0])
	merged = any(str(span).upper().startswith(cell + ":") for span in block.get("merges") or ())
	below = [text for text in rows[at + 1] if str(text).strip()]
	return merged or (len(below) >= 2 and _says(rows[at + 1]))


def headerAt(block):
	"""Which row of a table says what its columns are, and its words: (index, [words]), or (None, []). On a sheet a
	title over the table ("Quarterly budget", merged across) is passed over."""
	rows = block.rows or []
	if not rows or block.get("headerRows", 1) < 1:
		return None, []
	at = 0
	if block.get("rowNumbers"):
		while at < min(TITLE_ROWS, len(rows) - 1) and _title(block, at):
			at += 1
	# A table of one row has no row of headings: that row is what it holds.
	if at + 1 >= len(rows) or not _says(rows[at]):
		return None, []
	return at, [" ".join(str(text).split()) for text in rows[at]]


def _header(block):
	return headerAt(block)[1]


def _isNumber(text):
	try:
		float(str(text).replace(",", "").replace("%", "").strip())
		return True
	except ValueError:
		return False


def rowLines(block):
	"""A table's rows as lines, each value with its column's heading, a sheet's with its cells' names: [(line, row's number
	or None)]."""
	rows = block.rows or []
	headerRow, header = headerAt(block)
	numbers = block.get("rowNumbers")
	first = block.get("firstColumn", 1)
	cells = block.cells or {}
	hidden = set(block.get("hiddenRows") or ())
	found = []
	for at, row in enumerate(rows):
		number = numbers[at] if numbers else None
		if header and at == headerRow:
			if numbers:
				found.append(("Row {}: the headings {}".format(number, "; ".join(
					f"{text} ({model.ref(number, first + col)})" for col, text in enumerate(header) if text)), number))
			else:
				found.append(("The columns are: " + "; ".join(text for text in header if text), None))
			continue
		parts = []
		for col, text in enumerate(row):
			text = " ".join(str(text).split())
			cell = model.ref(number, first + col) if numbers else ""
			formula = getattr(cells.get(cell), "formula", "") if numbers else ""
			if not text and not formula:
				continue
			if formula:
				text = f"{text}, from the formula {formula}" if text else f"the formula {formula}, with no value kept"
			label = header[col] if header and at > headerRow and col < len(header) and header[col] else ""
			if numbers:
				parts.append(f"{label} ({cell}) {text}" if label else f"{cell} {text}")
			else:
				parts.append(f"{label}: {text}" if label else text)
		if parts:
			line = f"Row {number}{' (hidden)' if number in hidden else ''}: " + "; ".join(parts) if numbers else "; ".join(parts)
			found.append((line, number))
	return found


def placed(block):
	"""Where on a sheet a picture, a chart, a comment or a text box is, in words: " at cell E2", or ""."""
	address = block.address
	if address.sheet is None or not address.cells or block.kind == model.TABLE:
		return ""
	return f" at cell {address.cells}" if ":" not in address.cells else f" at cells {address.cells}"


def blockText(block):
	"""What a block says, as it goes into a passage."""
	kind = block.kind
	at = placed(block)
	if kind == model.TABLE:
		return "\n".join(line for line, _number in rowLines(block))
	if kind == model.PICTURE:
		return f"A picture{at}: {block.text}." if block.text else f"A picture{at} without a description."
	if kind == model.CHART:
		text = f"{block.text} It is{at}." if at else block.text
		if block.chart is not None:
			for row in block.chart.rows()[1:]:
				text += "\n" + f"{row[0]}: " + "; ".join(
					f"{name or 'series'} {value}" for (name, _values), value in zip(block.chart.series, row[1:]) if value != "")
		return text
	if kind == model.MATH:
		return f"An equation: {block.text}"
	if kind == model.ITEM:
		marker = block.get("marker")
		return f"{marker} {block.text}" if marker else f"- {block.text}"
	if kind == model.NOTE:
		role = block.get("role", "")
		said = {"footnote": f"Footnote {block.get('number', '')}", "endnote": f"Endnote {block.get('number', '')}",
			"notes": "Speaker notes", "header": "Header", "footer": "Footer", "textbox": "Text box",
			# An e-mail's lines quoted from the message it answers, and its signature (Group 8b, idea 10).
			"quoted": "Quoted", "signature": "Signature"}.get(role, "Note")
		return f"{said.strip()}{at}: {block.text}"
	if kind == model.COMMENT:
		author = block.get("author")
		return f"A comment{' by ' + author if author else ''}{' on cell ' + block.address.cells if at else ''}: {block.text}"
	if kind == model.FIELD:
		return f"The form field {block.text}: {block.get('value') or 'empty'}"
	return block.text


def titleOf(doc, address):
	"""A passage's title: where it is, in words."""
	unit = address.unit()
	parts = []
	if unit:
		kind, value = unit
		if kind == "slide":
			title = next((title for number, title, _hidden in doc.info.get("slides", []) if number == value), "")
			parts.append(f"Slide {value}" + (f": {title}" if title else ""))
		elif kind == "page":
			parts.append(f"Page {value}")
		else:
			parts.append(f"Sheet {value}")
	if address.headings and address.slide is None:
		parts.append(" > ".join(address.headings))
	return ", ".join(parts) or doc.title


def _key(address):
	# A part of a transcript is a passage of its own, so that what an answer quotes is said with its own time (Group 8b,
	# idea 9); every other document has no time and is grouped as it always was.
	return (address.unit(), address.headings if address.slide is None else (), address.time)


def passages(doc, chars=PASSAGE_CHARS, headingLines=True):
	"""The document as passages, in its order. headingLines: a heading's words are also the first line of the passage
	under it; the library leaves them out, as it always did, because a section's title holds them."""
	found = []

	def add(text, address):
		text = text.strip()
		if text:
			found.append(Piece(text, address, titleOf(doc, address), len(found) + 1))

	group, piece, start = None, [], None
	for block in doc.blocks:
		# A slide's title is in the passage's title too, and also in its text, so that a slide that has nothing but its
		# title is found by it.
		if not headingLines and block.kind == model.HEADING and block.get("role") != "title":
			continue
		key = _key(block.address)
		if key != group and piece:
			add("\n".join(piece), start)
			piece, start = [], None
		group = key
		if block.kind == model.TABLE:
			if piece:
				add("\n".join(piece), start)
				piece, start = [], None
			for text, address in _tablePieces(block, chars):
				add(text, address)
			continue
		text = blockText(block)
		if not text:
			continue
		if len(text) > chars * 2:
			if piece:
				add("\n".join(piece), start)
				piece, start = [], None
			from .. import lookup
			for part in lookup.chunks(text, chars) if block.kind not in (model.CODE,) else _lines(text, chars):
				add(part, block.address)
			continue
		if piece and sum(len(line) + 1 for line in piece) + len(text) > chars:
			add("\n".join(piece), start)
			piece, start = [], None
		if start is None:
			start = block.address
		elif start.cells and block.address.cells != start.cells:
			start = Address(page=start.page, slide=start.slide, sheet=start.sheet, headings=start.headings)
		piece.append(text)
	if piece:
		add("\n".join(piece), start)
	return found


def _lines(text, chars):
	"""Code in pieces at its lines."""
	pieces, piece = [], []
	for line in text.split("\n"):
		if piece and sum(len(one) + 1 for one in piece) + len(line) > chars:
			pieces.append("\n".join(piece))
			piece = []
		piece.append(line)
	if piece:
		pieces.append("\n".join(piece))
	return pieces


def _tablePieces(block, chars):
	"""A table's rows in passages, each with the heading row first, a sheet's with the cells it covers."""
	lines = rowLines(block)
	if not lines:
		return []
	headerRow, words = headerAt(block)
	index = None
	if words:
		numbers = block.get("rowNumbers")
		index = next((at for at, (_line, number) in enumerate(lines) if number == numbers[headerRow]), None) if numbers else 0
	header = lines[index][0] if index is not None else ""
	# The title over a sheet's table comes first, then its headings, then its rows.
	lead = lines[:index] if index else []
	body = lines[index + 1:] if index is not None else lines
	pieces, piece, rows = [], [], []
	first = block.get("firstColumn", 1)
	width = len(block.rows[0]) if block.rows else 1

	def close():
		if not piece:
			return
		address = block.address
		before = [] if pieces else lead
		covered = [number for _line, number in before] + rows
		if block.address.sheet is not None and covered and covered[0] is not None:
			address = Address(sheet=block.address.sheet,
				cells=f"{model.ref(covered[0], first)}:{model.ref(covered[-1], first + width - 1)}", headings=block.address.headings)
		text = "\n".join([line for line, _number in before] + ([header] if header else []) + piece)
		intro = block.get("name")
		pieces.append(((f"The table {intro}.\n" if intro else "") + text, address))

	for line, number in body:
		if piece and sum(len(one) + 1 for one in piece) + len(line) > chars:
			close()
			piece, rows = [], []
		piece.append(line)
		rows.append(number)
	close()
	if not pieces and header:
		pieces.append((header, block.address))
	return pieces


def sections(doc):
	"""The document as (title, body) at its pages, slides, sheets and headings, as the library keeps documents."""
	found = []
	for piece in passages(doc, chars=PASSAGE_CHARS * 3, headingLines=False):
		if found and found[-1][0] == piece.title:
			found[-1] = (piece.title, f"{found[-1][1]} {piece.text}")
		else:
			found.append((piece.title, piece.text))
	return [(title, " ".join(body.split())) for title, body in found]
