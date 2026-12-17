# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a document as plain data: blocks of text, each with the place it is at (a page, a slide, a sheet and its
# cells, the headings above it, a paragraph's number, a file's lines), so that a question about a document can be
# answered with where the answer is, and a part of it read aloud word for word. Every reader of claw/documents makes
# one of these from the file's own contents (docs/PLAN-chatbot.md, Phase 2a). No NVDA imports.

import re

# What a block is.
HEADING = "heading"
PARAGRAPH = "paragraph"
ITEM = "item"            # an item of a list; level is how deep, marker its number or None for a bullet
TABLE = "table"          # rows of cells' text; for a sheet also cells, with values and formulas
PICTURE = "picture"      # text is its alternative text, or "" where it has none
CHART = "chart"          # text says what it is; chart holds its data
MATH = "math"            # text is a reading of the equation in one line; math holds its source
CODE = "code"            # a file of code, or a block of code in Markdown
NOTE = "note"            # a footnote, an endnote, a slide's speaker notes, a header or footer, a text box
COMMENT = "comment"      # a comment someone added; author says who
FIELD = "field"          # a field of a form in a PDF: text is its name, value what is in it
SCANNED = "scanned"      # a page of a PDF that is only a picture: its text cannot be read from the file
KINDS = (HEADING, PARAGRAPH, ITEM, TABLE, PICTURE, CHART, MATH, CODE, NOTE, COMMENT, FIELD, SCANNED)

# Limits, said in words where they are reached. A file larger than this is not read.
MAX_FILE_BYTES = 200 * 1024 * 1024
# A text file larger than this is not read.
MAX_TEXT_BYTES = 32 * 1024 * 1024
# Inside an Office or LibreOffice file (a zip): one part unpacked, all parts read together, how many parts.
MAX_ENTRY_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_ENTRIES = 20000
# A part that unpacks to more than this many times its packed size, and to more than a megabyte, is a zip bomb.
MAX_RATIO = 250
# How much of a document is kept: blocks, cells of a workbook, pages of a PDF, rows of a CSV file, repeats of one
# cell or row in a LibreOffice sheet (which can say "repeated a million times").
MAX_BLOCKS = 200000
MAX_CELLS = 500000
MAX_PAGES = 3000
MAX_ROWS = 200000
MAX_REPEAT = 1000


class DocumentError(Exception):
	"""A file that cannot be read, with the sentence the user is told."""


class PasswordNeeded(DocumentError):
	"""A file that is locked with a password VisionClaw can open it with, once the user gives it (a PDF). A file VisionClaw
	cannot open even with its password ends with a DocumentError that says what to do instead."""


class Stopped(Exception):
	"""The user stopped the reading."""


def check(stop):
	"""Raise Stopped where the user stopped: stop is a threading.Event, a function that says so, or None."""
	if stop is None:
		return
	stopped = stop.is_set() if hasattr(stop, "is_set") else stop()
	if stopped:
		raise Stopped()


def column(number):
	"""A column's letters from its number, counted from 1: 1 is A, 27 is AA."""
	letters = ""
	while number > 0:
		number, rest = divmod(number - 1, 26)
		letters = chr(65 + rest) + letters
	return letters


def columnNumber(letters):
	"""A column's number from its letters: A is 1, AA is 27."""
	number = 0
	for letter in letters.upper():
		number = number * 26 + ord(letter) - 64
	return number


_REF = re.compile(r"^\$?([A-Za-z]{1,3})\$?(\d+)$")


def cellOf(ref):
	"""(row, column) of a cell's reference such as B7, counted from 1; or None."""
	match = _REF.match(ref or "")
	if not match:
		return None
	return int(match.group(2)), columnNumber(match.group(1))


def ref(row, col):
	"""A cell's reference from its row and column: (7, 2) is B7."""
	return f"{column(col)}{row}"


class Address:
	"""Where a block is. page, slide: counted from 1. sheet: a sheet's name, cells: "A1:D9" or "B7". headings: the
	headings above it, the outermost first. paragraph: its number among the document's paragraphs. lines: (first,
	last) lines of a text file. seen: how its words were read from a picture of the page (Phase 3 of docs/PLAN-chatbot.md),
	as the place says it ("read from the picture of the page"), or None for words the file holds as text. time: the second of
	a recording its words begin at, in a transcript (Group 8b, idea 9)."""

	__slots__ = ("page", "slide", "sheet", "cells", "headings", "paragraph", "lines", "label", "seen", "time")

	def __init__(self, page=None, slide=None, sheet=None, cells=None, headings=(), paragraph=None, lines=None,
			label=None, seen=None, time=None):
		self.page = page
		self.slide = slide
		self.sheet = sheet
		self.cells = cells
		self.headings = tuple(headings or ())
		self.paragraph = paragraph
		self.lines = lines
		# A page's own label where it has one (a PDF's "iv" or "A-3").
		self.label = label
		self.seen = seen
		self.time = time

	def unit(self):
		"""The page, slide or sheet it is on, as (kind, number or name), or None."""
		if self.page is not None:
			return ("page", self.page)
		if self.slide is not None:
			return ("slide", self.slide)
		if self.sheet is not None:
			return ("sheet", self.sheet)
		return None

	def words(self):
		"""Where it is, said as a person says it: "page 3", "slide 4", "the sheet Budget, cells A1 to D9", "under the
		heading Results", "paragraph 12", "lines 10 to 40"."""
		parts = []
		if self.page is not None:
			parts.append(f"page {self.page}" + (f" (numbered {self.label})" if self.label and self.label != str(self.page) else ""))
		if self.slide is not None:
			parts.append(f"slide {self.slide}")
		if self.sheet is not None:
			sheet = f"the sheet {self.sheet}"
			if self.cells:
				first, _sep, last = self.cells.partition(":")
				sheet += f", cells {first} to {last}" if last and last != first else f", cell {first}"
			parts.append(sheet)
		if self.time is not None and not parts:
			# A part of a transcript: where in the recording it begins, as a clock shows it (1:05, 1:02:05).
			seconds = int(max(0, self.time))
			hours, rest = divmod(seconds, 3600)
			minutes, seconds = divmod(rest, 60)
			parts.append("at " + (f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"))
			return ", ".join(parts)
		if self.headings and self.slide is None:
			parts.append(f"under the heading {self.headings[-1]}")
		if self.paragraph is not None and not parts:
			parts.append(f"paragraph {self.paragraph}")
		if self.lines and not parts:
			first, last = self.lines
			parts.append(f"line {first}" if first == last else f"lines {first} to {last}")
		if self.seen and parts:
			parts.append(self.seen)
		return ", ".join(parts)

	def __repr__(self):
		return f"Address({self.words()!r})"


class Cell:
	"""One cell of a sheet. text: what is shown. value: the number, date, truth or text it holds. kind: number, text,
	date, time, bool, error. formula: as written, with "=", or "". hidden: its row or column is hidden."""

	__slots__ = ("text", "value", "kind", "formula", "hidden")

	def __init__(self, text, value=None, kind="text", formula="", hidden=False):
		self.text = text
		self.value = text if value is None else value
		self.kind = kind
		self.formula = formula
		self.hidden = hidden

	def __repr__(self):
		return f"Cell({self.text!r}, {self.kind}{', ' + self.formula if self.formula else ''})"


class Chart:
	"""A chart's own data, as an office program keeps it. kind: column, bar, line, pie and so on. series: (name,
	values) each, values as numbers or None. categories: the names along the axis."""

	__slots__ = ("kind", "title", "series", "categories", "axes")

	def __init__(self, kind="", title="", series=(), categories=(), axes=()):
		self.kind = kind
		self.title = title
		self.series = list(series)
		self.categories = list(categories)
		self.axes = list(axes)

	def summary(self):
		"""What the chart is, in one sentence."""
		kind = f"{self.kind} chart" if self.kind else "chart"
		article = "An" if kind[:1].lower() in "aeiou" else "A"
		text = f"{article} {kind}" + (f", {self.title}" if self.title else "")
		names = [name for name, _values in self.series if name]
		if self.series:
			text += f", with {len(self.series)} {'series' if len(self.series) != 1 else 'series'}"
			if names:
				text += f" ({', '.join(names)})"
		if self.categories:
			text += f" and {len(self.categories)} categories"
		if self.axes:
			text += ". Axes: " + ", ".join(self.axes)
		return text + "."

	def rows(self):
		"""The chart's data as a table: a heading row, then one row for each category."""
		if not self.series:
			return []
		header = ["Category"] + [name or f"Series {at + 1}" for at, (name, _values) in enumerate(self.series)]
		length = max([len(self.categories)] + [len(values) for _name, values in self.series])
		found = [header]
		for at in range(length):
			row = [self.categories[at] if at < len(self.categories) else str(at + 1)]
			for _name, values in self.series:
				value = values[at] if at < len(values) else None
				row.append("" if value is None else number(value))
			found.append(row)
		return found


def number(value):
	"""A number as people write it: 3 for 3.0, 0.3 for 0.30000000000000004."""
	if isinstance(value, bool):
		return "TRUE" if value else "FALSE"
	if isinstance(value, int):
		return str(value)
	if isinstance(value, float):
		if value != value or value in (float("inf"), float("-inf")):
			return str(value)
		if value == int(value) and abs(value) < 1e15:
			return str(int(value))
		return f"{value:.15g}"
	return str(value)


class Block:
	"""One piece of a document, in its order. See KINDS. rows: a table's rows of text. cells: for a sheet, its cells by
	reference. extra: what a kind has besides (author, role, marker, language, value, hidden, header rows)."""

	__slots__ = ("kind", "text", "level", "address", "rows", "cells", "picture", "chart", "math", "extra")

	def __init__(self, kind, text="", level=0, address=None, rows=None, cells=None, picture=None, chart=None, math=None,
			**extra):
		self.kind = kind
		self.text = text or ""
		self.level = level
		self.address = address or Address()
		self.rows = rows
		self.cells = cells
		self.picture = picture
		self.chart = chart
		self.math = math
		self.extra = extra

	def get(self, name, default=None):
		return self.extra.get(name, default)

	def __repr__(self):
		text = self.text if len(self.text) < 50 else self.text[:47] + "..."
		return f"Block({self.kind}, {text!r}, {self.address.words()!r})"


class Document:
	"""A whole document. kind: the reader that read it (docx, pdf, xlsx ...). title: its own title, or its file's name.
	warnings: what the user should know about how it was read, in sentences. info: what the reader found about the
	whole (pages, slides, sheets, the outline, named ranges)."""

	def __init__(self, path, kind, title="", blocks=None, warnings=None, info=None):
		self.path = path
		self.kind = kind
		self.title = title
		self.blocks = blocks if blocks is not None else []
		self.warnings = warnings if warnings is not None else []
		self.info = info if info is not None else {}

	def add(self, block):
		"""Add a block; past MAX_BLOCKS nothing more is kept, and that is said once."""
		if len(self.blocks) >= MAX_BLOCKS:
			if not self.info.get("cut"):
				self.info["cut"] = True
				self.warnings.append(f"Only the first {MAX_BLOCKS:,} parts of it were read.")
			return None
		self.blocks.append(block)
		return block

	def warn(self, sentence):
		if sentence not in self.warnings:
			self.warnings.append(sentence)

	def of(self, *kinds):
		return [block for block in self.blocks if block.kind in kinds]

	def text(self):
		"""Every block's text, a line each: what the document says, for a test or a quick look."""
		return "\n".join(block.text for block in self.blocks if block.text)

	def __repr__(self):
		return f"Document({self.kind}, {self.title!r}, {len(self.blocks)} blocks)"
