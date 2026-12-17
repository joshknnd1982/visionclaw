# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - pages read from their pictures put back into a document's parts by plain code (Group 8a, idea 4 of
# docs/PLAN-chatbot.md, and the tables of idea 6): what OCR read on each page, word by word with its place in the page's
# pixels, becomes headings, paragraphs, list items and tables, in the order a person reads them.
#
# What it rests on, read from what Windows' own OCR (the engine NVDA's OCR asks) gave on the owner's computer on
# 2026-12-17 for a page drawn by a script (tests/test_chatscan.py, REAL_PAGE): a heading's letters are about one and a half
# to two and a half times as wide as the running text's, while their heights differ much less (a word's height is its own
# letters', with or without the parts above and below the line); a paragraph's lines follow one another at one pitch and a
# new paragraph comes after a larger gap; a bullet may be read for the first item of a list and missed for the others; a
# table comes back one column at a time, each cell a line of its own, with "Page 1" from the page's foot in the middle of
# it. So the words are put back into rows by where they are, a row is cut into parts where a gap is far wider than a
# space, rows whose parts stand in the same columns are a table (or, where the parts are long runs of words, columns of
# text, read one after the other), a line's letters' width tells a heading, a gap and a line that ends short end a
# paragraph, and a word broken at a line's end is joined. A slightly turned scan is put straight first, from the slope of
# its lines. Across pages: a line at the top or the foot of most pages is left out once, a page's number is left out, a
# paragraph that runs on to the next page is joined, and heading levels follow the size of the letters over the whole
# document.
#
# Every number below is a share or a ratio, never pixels: a page is first scaled to WIDTH units across, so that a page
# scanned at another resolution is read the same. What it cannot know (a word OCR misread, a heading of the same size as
# the text, a table without its columns' gaps) is said to the user by the chat (claw/chatscan.py): it was read from pictures
# and may hold mistakes. No NVDA imports.

import re
import statistics

from .model import ITEM, HEADING, PARAGRAPH, TABLE, Address, Block

# A page is read as if it were this many units across.
WIDTH = 1000.0
# A line whose letters are at least this much larger than the running text's is a heading (where it is short).
HEADING_RATIO = 1.3
# The same for a page whose words were read from a PDF's own text (Page.exact), whose sizes are the file's own and not
# measured from a picture: LibreOffice's Heading 2 and 3 are 1.15 to 1.25 times its body text (read in a PDF LibreOffice
# 26.8.3 made on the owner's computer on 2026-12-17).
HEADING_RATIO_EXACT = 1.12
# On such a page, a line whose letters differ from the line before by more than this begins a new block.
SIZE_STEP = 1.15
# Words whose letters are within this of the smallest of a group are one size of letters (claw/documents/scan._bodySize).
BODY_SPREAD = 1.12
# A heading has at most this many words.
HEADING_WORDS = 12
# Heading sizes more than this far apart are different levels; at most MAX_LEVELS levels.
LEVEL_STEP = 1.15
MAX_LEVELS = 3
# A row is cut into parts where a gap between two words is wider than GAP_SPACES of the usual spaces between words and
# GAP_HEIGHTS of a line's height; two parts OCR gave apart are one where the gap between them is at most JOIN_SPACES spaces.
GAP_SPACES = 4.0
GAP_HEIGHTS = 1.5
JOIN_SPACES = 2.5
# Two parts are in one row where their heights overlap by at least this share of the smaller.
ROW_OVERLAP = 0.5
# A gap between lines larger than this many times the usual pitch begins a new paragraph. The pitch is taken this far up the
# steps between lines of running text, from the smallest.
PARAGRAPH_GAP = 1.45
PITCH_SHARE = 0.3
# A line that ends before this share of its column's width ends its paragraph.
SHORT_LINE = 0.8
# The top and the foot of a page, as a share of its height: where its number and the lines repeated on every page are.
EDGE = 0.09
# Parts of rows that have at least this many words on average are columns of text, not cells of a table.
TEXT_COLUMN_WORDS = 5
# Rows of a table follow one another at most this many times the usual pitch apart.
TABLE_PITCH = 2.6
# A line of a cell's words that ran on follows the row it belongs to at most this many times the usual pitch apart.
CONTINUED_PITCH = 1.3
# A line repeated at the top or foot of at least this share of the pages (and of two pages at least) is left out.
REPEATED_SHARE = 0.5

_BULLETS = frozenset("•·▪■●◦‣–-*o○□➢➤►▸✓✔")
_NUMBER_MARK = re.compile(r"^\(?(?:\d{1,3}|[A-Za-z]|[ivxlcIVXLC]{1,5})[.)]$")
_PAGE_NUMBER = re.compile(r"^(?:[-–—]\s*)?(?:page|p\.?|pg\.?)?\s*\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?(?:\s*[-–—])?$", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?:;]['\"”’)]*$")


class Page:
	"""One page as it was read from its picture. number: the page's number, from 1. size: (width, height) of its picture in
	pixels. lines: OCR's lines, each a list of words {"text", "x", "y", "width", "height"} in the picture's pixels; None where
	OCR could not be used. parts: [((left, top, right, bottom), what the model read in it)] for the parts of the page OCR read
	nothing in (a drawing, a stamp, handwriting); "" where the model did not read it. text: where OCR could not be used, what
	the model read on the whole page, a paragraph to a line or with empty lines between. blind: the parts were not read
	because the model chosen takes in no pictures."""

	__slots__ = ("number", "size", "lines", "parts", "text", "blind", "exact")

	def __init__(self, number, size, lines=None, parts=(), text="", blind=False, exact=False):
		self.number = number
		# The words are a PDF's own text with their places (claw/documents/tables.pdfPage), not OCR's: their sizes are exact.
		self.exact = bool(exact)
		self.size = tuple(size or (WIDTH, WIDTH))
		self.lines = lines
		self.parts = list(parts or ())
		self.text = text or ""
		self.blind = bool(blind)


class Rebuilt:
	"""What the pages were made into. blocks: the document's parts, in order (claw/documents/model.Block). tables: how many
	tables were found. pageNumbers: a page's number was left out. dropped: the lines repeated at the top or foot of the pages
	that were left out. modelParts: the pages with a part the model read (a drawing); byModel: the pages the model read whole
	(OCR could not be used); unread: the pages with something nobody read."""

	__slots__ = ("blocks", "tables", "pageNumbers", "dropped", "modelParts", "byModel", "unread", "pages")

	def __init__(self):
		self.blocks, self.tables, self.pageNumbers, self.dropped = [], 0, False, []
		self.modelParts, self.byModel, self.unread, self.pages = [], [], [], 0


# --- Words, parts of rows and rows ---

class _Word:
	__slots__ = ("text", "left", "top", "right", "bottom")

	def __init__(self, text, left, top, right, bottom):
		self.text, self.left, self.top, self.right, self.bottom = text, left, top, right, bottom

	@property
	def height(self):
		return max(1.0, self.bottom - self.top)

	def letters(self):
		return sum(1 for char in self.text if char.isalnum())


def _words(line, scale):
	found = []
	for word in line or ():
		if not isinstance(word, dict):
			continue
		text = " ".join(str(word.get("text", "")).split())
		try:
			x, y, width, height = (float(word[key]) for key in ("x", "y", "width", "height"))
		except (KeyError, TypeError, ValueError):
			continue
		if not text or width <= 0 or height <= 0:
			continue
		mark = word.get("mark")
		if isinstance(mark, (list, tuple)) and len(mark) == 4:
			# A bullet OCR did not read, measured in the picture (markBullets): put in as the bullet it is.
			try:
				mx, my, mw, mh = (float(value) for value in mark)
				found.append(_Word("\u2022", mx * scale, my * scale, (mx + mw) * scale, (my + mh) * scale))
			except (TypeError, ValueError):
				pass
		found.append(_Word(text, x * scale, y * scale, (x + width) * scale, (y + height) * scale))
	return found


# A bullet OCR did not read: a mark of ink just left of a line's first word, measured in the page's picture. How far to the
# left it is looked for, how large it may be and where in the line's height its middle stands, as shares of the height of
# the first word; and how dark a pixel of ink is (0 black, 255 white).
MARK_REACH = 2.5
MARK_SPACE = 0.15
MARK_SMALLEST = 0.12
MARK_LARGEST = 0.8
MARK_MIDDLE = (0.2, 0.85)
INK = 110


def _inkRuns(flags, gap=0):
	"""(start, end) of each run of True in flags, runs closer than gap joined."""
	runs, start = [], None
	for at, ink in enumerate(list(flags) + [False]):
		if ink and start is None:
			start = at
		elif not ink and start is not None:
			if runs and gap and start - runs[-1][1] <= gap:
				runs[-1] = (runs[-1][0], at)
			else:
				runs.append((start, at))
			start = None
	return runs


def markBullets(image, lines):
	"""Bullets OCR read nothing of, measured in the picture of the page: where the only ink within MARK_REACH heights to the
	left of a line's first word is one small, roughly round mark standing in the line's middle, with a space after it and
	nothing next to it, the word is given "mark": [x, y, width, height] in the picture's pixels, and rebuild takes it for a
	bullet. The line is found where its ink is: on a crooked page OCR gives its places straightened, which can be half a line
	away from the ink (Windows' own OCR on 2026-12-17). lines: OCR's lines as ocr.py gives them, changed in place. The number
	of marks found; 0 where the picture cannot be read."""
	try:
		gray = image.convert("L")
		pixels = gray.load()
		pageWidth, pageHeight = gray.size
	except Exception:
		return 0

	def inkAt(column, line):
		return 0 <= column < pageWidth and 0 <= line < pageHeight and pixels[column, line] < INK

	found = 0
	for row in lines or ():
		words = []
		for word in row or ():
			try:
				words.append((float(word["x"]), float(word["y"]), float(word["width"]), float(word["height"]), word))
			except (KeyError, TypeError, ValueError):
				continue
		if not words:
			continue
		x, y, width, height, first = min(words, key=lambda one: one[0])
		text = str(first.get("text", "")).strip()
		if not text or text[:1] in "\u2022\u00b7\u25aa\u25a0\u25cf\u25e6-*" or _NUMBER_MARK.match(text) or height < 6:
			continue
		# The first word's own ink: the run of inked rows under its first letters nearest to where OCR put it.
		columns = range(max(0, int(x)), min(pageWidth, int(x + min(width, 2 * height)) + 1))
		near = range(max(0, int(y - height)), min(pageHeight, int(y + 2 * height) + 1))
		if not columns or not near:
			continue
		bands = _inkRuns([any(inkAt(column, line) for column in columns) for line in near], gap=max(2, int(0.25 * height)))
		if not bands:
			continue
		middleOcr = y + height / 2 - near[0]
		bandStart, bandEnd = min(bands, key=lambda band: abs((band[0] + band[1]) / 2 - middleOcr))
		bandTop, bandBottom = near[0] + bandStart, near[0] + bandEnd
		bandHeight = bandBottom - bandTop
		if bandHeight < 0.3 * height:
			continue
		# Where the word's ink begins.
		inkLeft = next((column for column in range(max(0, int(x - 0.3 * height)), min(pageWidth, int(x + 0.5 * height)))
			if any(inkAt(column, line) for line in range(bandTop, bandBottom))), None)
		if inkLeft is None:
			continue
		left = max(0, int(inkLeft - MARK_REACH * height))
		right = int(inkLeft - max(2.0, MARK_SPACE * height))
		if right - left < 3:
			continue
		runs = _inkRuns([any(inkAt(column, line) for line in range(bandTop, bandBottom)) for column in range(left, right)])
		# Exactly one mark, wholly inside the reach: ink that runs on from further left is the end of other words.
		if len(runs) != 1 or runs[0][0] == 0:
			continue
		markLeft, markRight = left + runs[0][0], left + runs[0][1]
		rows = [line for line in range(bandTop, bandBottom) if any(inkAt(column, line) for column in range(markLeft, markRight))]
		if not rows:
			continue
		markTop, markBottom = rows[0], rows[-1] + 1
		# Nothing of it runs on above or below the line: a mark, not a stroke of something larger.
		if any(inkAt(column, markTop - 1) or inkAt(column, markBottom) for column in range(markLeft, markRight)):
			continue
		markWidth, markHeight = markRight - markLeft, markBottom - markTop
		if not (MARK_SMALLEST * height <= markWidth <= MARK_LARGEST * height and MARK_SMALLEST * height <= markHeight
				<= MARK_LARGEST * height and 0.5 <= markWidth / markHeight <= 2.0):
			continue
		middle = (markTop + markBottom) / 2
		if not bandTop + MARK_MIDDLE[0] * bandHeight <= middle <= bandTop + MARK_MIDDLE[1] * bandHeight:
			continue
		first["mark"] = [markLeft, markTop, markWidth, markHeight]
		found += 1
	return found


def _median(values, default=0.0):
	values = [value for value in values if value is not None]
	return statistics.median(values) if values else default


def _slope(lines):
	"""How much a scan is turned: the median slope of the bottoms of the words of OCR's longer lines (down per unit across)."""
	slopes = []
	for words in lines:
		if len(words) < 5:
			continue
		xs = [(word.left + word.right) / 2 for word in words]
		ys = [word.bottom for word in words]
		meanX, meanY = sum(xs) / len(xs), sum(ys) / len(ys)
		spread = sum((x - meanX) ** 2 for x in xs)
		if spread <= 0:
			continue
		slope = sum((x - meanX) * (y - meanY) for x, y in zip(xs, ys)) / spread
		if abs(slope) < 0.1:
			slopes.append(slope)
	return _median(slopes, 0.0) if len(slopes) >= 2 else 0.0


class _Part:
	"""A run of words in one row with no wide gap: a line of text, a cell, a heading."""

	__slots__ = ("words",)

	def __init__(self, words):
		self.words = list(words)

	@property
	def left(self):
		return min(word.left for word in self.words)

	@property
	def right(self):
		return max(word.right for word in self.words)

	@property
	def top(self):
		return min(word.top for word in self.words)

	@property
	def bottom(self):
		return max(word.bottom for word in self.words)

	@property
	def text(self):
		return " ".join(word.text for word in self.words)


class _Line:
	"""A line of the page, as it is made into the document: its parts joined, its place and the size of its letters."""

	__slots__ = ("words", "left", "right", "top", "bottom", "text", "size", "column", "edge", "breakBefore", "columnRight")

	def __init__(self, words, column=0, breakBefore=False, columnRight=None):
		self.words = sorted(words, key=lambda word: word.left)
		self.left = min(word.left for word in self.words)
		self.right = max(word.right for word in self.words)
		self.top = min(word.top for word in self.words)
		self.bottom = max(word.bottom for word in self.words)
		self.text = " ".join(word.text for word in self.words)
		self.size = _size(self.words)
		self.column = column
		self.edge = ""
		self.breakBefore = breakBefore
		# Where the column of text it is in ends (columns of text only).
		self.columnRight = columnRight


# How wide each letter is in a common proportional font, in thousandths of the font's size (Helvetica's widths, which Arial
# shares; read from Adobe's font metrics for Helvetica). A word's width over the sum of its letters' widths is the size of
# its letters, whichever letters it has: "Help with your rent" is as large as "Payments" though its letters are narrower
# (found with Windows' own OCR on a drawn letter on 2026-12-17: counted by letters alone, it came out 15 percent smaller and
# a level lower). A letter not in the table counts as an average one.
_LETTER_WIDTHS = dict(zip("abcdefghijklmnopqrstuvwxyz", (556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556,
	556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500)))
_LETTER_WIDTHS.update(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722,
	778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611)))
_LETTER_WIDTHS.update({digit: 556 for digit in "0123456789"})
_LETTER_WIDTHS.update({".": 278, ",": 278, ":": 278, ";": 278, "-": 333, "'": 191, "\u2019": 222, '"': 355, "(": 333,
	")": 333, "$": 556, "%": 889, "&": 667, "/": 278, "!": 278, "?": 556, "\u00a3": 556, "\u20ac": 556})
_AVERAGE_LETTER = 556


def _letterWidths(text):
	return sum(_LETTER_WIDTHS.get(char, _AVERAGE_LETTER) for char in text) / 1000.0


def _size(words):
	"""The size of the letters of these words: the median over words of two letters or more of a word's width over the
	widths its letters have in a common proportional font (_LETTER_WIDTHS)."""
	widths = []
	for word in words:
		if word.letters() < 2:
			continue
		widths.append((word.right - word.left) / max(0.5, _letterWidths(word.text)))
	if not widths:
		widths = [(word.right - word.left) / max(0.5, _letterWidths(word.text)) for word in words]
	return _median(widths, 1.0)


def _parts(lines, space, height):
	"""OCR's lines cut into parts where a gap is far wider than a space."""
	cut = max(GAP_SPACES * space, GAP_HEIGHTS * height)
	found = []
	for words in lines:
		words = sorted(words, key=lambda word: word.left)
		current = [words[0]]
		for word in words[1:]:
			if word.left - current[-1].right > cut:
				found.append(_Part(current))
				current = []
			current.append(word)
		found.append(_Part(current))
	return found


def _rows(parts, space):
	"""Parts put into rows by where they are on the page, top to bottom, each row's parts left to right; two parts of a row
	that a gap of a few spaces keeps apart are one, and a bullet or a number alone is joined to the words after it."""
	rows = []
	for part in sorted(parts, key=lambda one: (one.top, one.left)):
		placed = False
		for row in rows[-4:]:
			top, bottom = min(one.top for one in row), max(one.bottom for one in row)
			overlap = min(bottom, part.bottom) - max(top, part.top)
			if overlap >= ROW_OVERLAP * min(bottom - top, part.bottom - part.top):
				row.append(part)
				placed = True
				break
		if not placed:
			rows.append([part])
	joined = []
	for row in rows:
		row = sorted(row, key=lambda one: one.left)
		out = [row[0]]
		for part in row[1:]:
			before = out[-1]
			gap = part.left - before.right
			marker = len(before.words) == 1 and (before.text in _BULLETS or _NUMBER_MARK.match(before.text))
			if gap <= JOIN_SPACES * space or marker and gap <= 6 * space:
				out[-1] = _Part(before.words + part.words)
			else:
				out.append(part)
		joined.append(out)
	return joined


# --- Tables and columns of text ---

def _columns(rows):
	"""The columns of rows of parts: [[left, right]] from the parts' extents, each part in the column it overlaps; None
	where a row has two parts in one column."""
	extents = []
	for part in sorted((part for row in rows for part in row), key=lambda one: one.left):
		for extent in extents:
			if part.left <= extent[1] and part.right >= extent[0]:
				extent[0], extent[1] = min(extent[0], part.left), max(extent[1], part.right)
				break
		else:
			extents.append([part.left, part.right])
	extents.sort()
	# Columns that grew into each other are one.
	merged = []
	for extent in extents:
		if merged and extent[0] <= merged[-1][1]:
			merged[-1][1] = max(merged[-1][1], extent[1])
		else:
			merged.append(list(extent))
	for row in rows:
		taken = [_columnOf(part, merged) for part in row]
		if len(set(taken)) != len(taken):
			return None
	return merged


def _columnOf(part, columns):
	best, bestOverlap = 0, -1.0
	for at, (left, right) in enumerate(columns):
		overlap = min(right, part.right) - max(left, part.left)
		if overlap > bestOverlap:
			best, bestOverlap = at, overlap
	return best


def _top(row):
	return min(part.top for part in row)


_NUMBERISH = re.compile(r"^[-+(]?[$£€]?\d[\d,.:/\s]*%?\)?$")


def _continues(row, run, rows, pitch):
	"""Whether a row goes on with the cells of the row before it, a cell's words that ran onto a second line ("Card
	payment," then "Corner Shop"): right under it, none of its parts in the first column, and none a number."""
	before = rows[run[-1]]
	if _top(row) - _top(before) > CONTINUED_PITCH * pitch:
		return False
	firstRight = min(rows[at][0].right for at in run)
	return all(part.left > firstRight and not _NUMBERISH.match(part.text) for part in row)


def _runs(rows, pitch):
	"""Runs of rows of two parts or more, one right after another: (first row's index, last row's index). A row of fewer
	parts right under a row of the run that goes on with its cells (_continues) is in the run too."""
	found, run = [], []
	for at, row in enumerate(rows):
		if len(row) >= 2 and run and _top(row) - _top(rows[run[-1]]) <= TABLE_PITCH * pitch:
			run.append(at)
			continue
		if run and len(run) >= 1 and len(row) < 2 and _continues(row, run, rows, pitch):
			run.append(at)
			continue
		if sum(1 for one in run if len(rows[one]) >= 2) >= 2:
			found.append((run[0], run[-1]))
		run = [at] if len(row) >= 2 else []
	if sum(1 for one in run if len(rows[one]) >= 2) >= 2:
		found.append((run[0], run[-1]))
	return found


# --- One page ---

class _Piece:
	"""What a page is made of before it is a block: a line, a table, the model's words for a part, a note. boxes: for a
	table, where each of its cells is in the page's picture, (left, top, right, bottom) in its pixels, an empty cell where
	its column and its row cross (idea 6 shows the model one cell of a table)."""

	__slots__ = ("kind", "top", "line", "rows", "text", "byModel", "boxes", "sizes")

	def __init__(self, kind, top, line=None, rows=None, text="", byModel=False, boxes=None, sizes=()):
		self.kind, self.top, self.line, self.rows, self.text, self.byModel = kind, top, line, rows, text, byModel
		self.boxes = boxes
		# For a table: (the size of the letters, how many words) of each of its cells' parts.
		self.sizes = list(sizes)


LINE, CELLS, SEEN, UNREAD_PART = "line", "cells", "seen", "unread part"


def _pageLines(page):
	"""(OCR's lines as words in WIDTH units, the scale, the page's height in those units)."""
	width, height = page.size
	scale = WIDTH / float(width or WIDTH)
	lines = [words for words in (_words(line, scale) for line in page.lines or ()) if words]
	slope = _slope(lines)
	if slope:
		for words in lines:
			for word in words:
				shift = slope * (word.left + word.right) / 2
				word.top -= shift
				word.bottom -= shift
	return lines, scale, height * scale


def _metrics(lines):
	"""(the usual space between words, the usual height of a word) of a page's lines."""
	spaces, heights = [], []
	for words in lines:
		ordered = sorted(words, key=lambda word: word.left)
		for before, after in zip(ordered, ordered[1:]):
			gap = after.left - before.right
			if gap > 0:
				spaces.append(gap)
		heights.extend(word.height for word in words)
	height = _median(heights, 10.0)
	return max(1.0, min(_median(spaces, height * 0.4), height)), height


def _pieces(page):
	"""A page's pieces in reading order, and its height in WIDTH units."""
	lines, scale, pageHeight = _pageLines(page)
	pieces = []
	if lines:
		space, height = _metrics(lines)
		rows = _rows(_parts(lines, space, height), space)
		pitches = [min(part.top for part in after) - min(part.top for part in before) for before, after in zip(rows, rows[1:])]
		pitch = _median([one for one in pitches if 0 < one < 3 * height], height * 1.8)
		taken = {}
		for first, last in _runs(rows, pitch):
			run = rows[first:last + 1]
			columns = _columns(run)
			if not columns or len(columns) < 2:
				continue
			partsOf = [part for row in run for part in row]
			words = sum(len(part.words) for part in partsOf) / float(len(partsOf))
			if words >= TEXT_COLUMN_WORDS:
				# Columns of text: each column read whole, one after the other.
				for column in range(len(columns)):
					down = [part for row in run for part in row if _columnOf(part, columns) == column]
					for at, part in enumerate(down):
						pieces.append(_Piece(LINE, _top(run[0]) + column * 0.001 + at * 0.0001, line=_Line(part.words,
							column + 1, breakBefore=at == 0, columnRight=columns[column][1])))
			else:
				cells, boxes, filled = [], [], []
				for row in run:
					shown = [""] * len(columns)
					boxed = [None] * len(columns)
					for part in row:
						at = _columnOf(part, columns)
						shown[at] = (shown[at] + " " + part.text).strip()
						box = (part.left, part.top, part.right, part.bottom)
						boxed[at] = box if boxed[at] is None else (min(boxed[at][0], box[0]), min(boxed[at][1], box[1]),
							max(boxed[at][2], box[2]), max(boxed[at][3], box[3]))
					# A cell's words that ran onto this line go on with the row above: its first column is empty, it holds no
					# number, and the row above has words in each of its columns.
					if cells and not shown[0] and all(not text or (not _NUMBERISH.match(text) and cells[-1][at] and not
							_NUMBERISH.match(cells[-1][at])) for at, text in enumerate(shown)):
						for at, text in enumerate(shown):
							if text:
								cells[-1][at] = cells[-1][at] + " " + text
								box = boxed[at]
								prior = filled[-1][at]
								filled[-1][at] = box if prior is None else (min(prior[0], box[0]), min(prior[1], box[1]),
									max(prior[2], box[2]), max(prior[3], box[3]))
						continue
					cells.append(shown)
					filled.append(boxed)
				for boxed in filled:
					top = min(box[1] for box in boxed if box is not None)
					bottom = max(box[3] for box in boxed if box is not None)
					# An empty cell takes its column's width and its row's height.
					boxed = [box if box is not None else (columns[at][0], top, columns[at][1], bottom) for at, box in
						enumerate(boxed)]
					# Back in the picture's pixels.
					boxes.append([tuple(round(value / scale, 1) for value in box) for box in boxed])
				pieces.append(_Piece(CELLS, min(part.top for part in run[0]), rows=cells, boxes=boxes, sizes=[(_size(part.words),
					len(part.words)) for row in run for part in row]))
			for at in range(first, last + 1):
				taken[at] = True
		for at, row in enumerate(rows):
			if at in taken:
				continue
			words = [word for part in row for word in part.words]
			pieces.append(_Piece(LINE, min(word.top for word in words), line=_Line(words)))
	for box, said in page.parts:
		top = float(box[1]) * scale if box else pageHeight
		said = " ".join(str(said or "").split())
		pieces.append(_Piece(SEEN if said else UNREAD_PART, top, text=said, byModel=True))
	pieces.sort(key=lambda piece: piece.top)
	for piece in pieces:
		if piece.kind == LINE:
			line = piece.line
			if line.bottom <= EDGE * pageHeight:
				line.edge = "top"
			elif line.top >= (1 - EDGE) * pageHeight:
				line.edge = "foot"
	return pieces, pageHeight


def _isNumber(text):
	return bool(_PAGE_NUMBER.match(" ".join(text.split())))


def _shape(text):
	"""A repeated line's shape, so that "Page 2 of 5" and "Page 3 of 5" are the same: lower case, numbers as #."""
	return re.sub(r"\d+", "#", " ".join(text.lower().split()))


# --- The whole document ---

def _bodySize(lines, cellSizes=()):
	"""The width of a letter of the running text: of the words of lines of four words or more, and of the words in the
	tables' cells, which are written in the running text's letters; each line and each cell counts as often as it has words,
	so that a title repeated on every page of a price list does not outweigh its tables (found with Windows' own OCR on a
	drawn price list of two pages on 2026-12-17). cellSizes: (size, words) of each part of a cell."""
	sizes = []
	for line in lines:
		if len(line.words) >= 4:
			sizes.extend([line.size] * len(line.words))
	for size, words in cellSizes:
		sizes.extend([size] * max(1, int(words)))
	if not sizes:
		sizes = [line.size for line in lines]
	if not sizes:
		return 1.0
	# The size most words share: sizes within BODY_SPREAD of the smallest of a group are one group; the group with the most
	# words is the running text, the smaller on a tie (headings are larger than the text).
	groups = []
	for size in sorted(sizes):
		if groups and size <= groups[-1][0] * BODY_SPREAD:
			groups[-1].append(size)
		else:
			groups.append([size])
	most = max(len(group) for group in groups)
	return _median(next(group for group in groups if len(group) == most), 1.0)


def _marker(line):
	"""(the list's marker, the words after it) where a line begins a list item: a bullet (None) or a number ("1.")."""
	first = line.words[0].text
	if len(line.words) >= 2 and (first in _BULLETS or len(first) == 1 and first in "•·▪■●◦"):
		return None, line.words[1:]
	if first[:1] in "•·▪■●◦" and len(first) > 1:
		return None, [_Word(first[1:].lstrip(), line.words[0].left, line.words[0].top, line.words[0].right,
			line.words[0].bottom)] + line.words[1:]
	if len(line.words) >= 2 and _NUMBER_MARK.match(first):
		return first, line.words[1:]
	return False, None


def _joined(before, after):
	"""Two lines of one paragraph joined: a word broken at the line's end with a hyphen is put together again."""
	if re.search(r"[A-Za-z]-$", before) and after[:1].islower():
		return before[:-1] + after
	return before + " " + after


def rebuild(pages, textBlocks=None):
	"""Pages read from their pictures made into a document's blocks, in order (Rebuilt). textBlocks: {page number: [Block]}
	for pages whose text is in the file (a PDF that is partly scanned), put in their place as they are."""
	textBlocks = dict(textBlocks or {})
	done = Rebuilt()
	read = {}
	for page in sorted(pages, key=lambda one: one.number):
		if page.lines is None:
			read[page.number] = (page, None, 0.0)
			continue
		pieces, height = _pieces(page)
		read[page.number] = (page, pieces, height)
	numbers = sorted(set(read) | set(textBlocks))
	done.pages = len(numbers)
	allLines = [piece.line for _page, pieces, _height in read.values() if pieces for piece in pieces if piece.kind == LINE]
	# Lines repeated at the top or foot of most pages: a running head or foot, left out once said.
	shapes = {}
	for number, (_page, pieces, _height) in read.items():
		for piece in pieces or ():
			if piece.kind == LINE and piece.line.edge and not _isNumber(piece.line.text):
				shapes.setdefault((piece.line.edge, _shape(piece.line.text)), set()).add(number)
	scanned = [number for number, (_page, pieces, _height) in read.items() if pieces is not None]
	repeated = {key for key, seen in shapes.items() if len(seen) >= 2 and len(seen) >= REPEATED_SHARE * len(scanned)}
	cellSizes = [size for _page, pieces, _height in read.values() if pieces for piece in pieces if piece.kind == CELLS
		for size in piece.sizes]
	body = _bodySize([line for line in allLines if not line.edge], cellSizes)
	exactPages = {number for number, (page, pieces, _height) in read.items() if pieces is not None and page.exact}
	# Where the running text's lines end: lines of a single column, not headings and not items.
	rights = sorted(line.right for line in allLines if not line.edge and line.column == 0 and line.size < HEADING_RATIO * body
		and len(line.words) >= 4 and _marker(line)[0] is False)
	lefts = sorted(line.left for line in allLines if not line.edge and line.column == 0 and len(line.words) >= 4)
	docRight = rights[int(0.9 * (len(rights) - 1))] if rights else WIDTH * 0.9
	docLeft = _median(lefts, WIDTH * 0.08)
	# The pitch of the running text: the steps between two lines of it, headings left out; a paragraph's gap is always larger,
	# so the lower part of the steps is the pitch (PITCH_SHARE), however many short paragraphs a page has.
	pitches = []
	for _page, pieces, _height in read.values():
		lines = [piece.line for piece in pieces or () if piece.kind == LINE and not piece.line.edge
			and piece.line.size < HEADING_RATIO * body]
		for before, after in zip(lines, lines[1:]):
			step = after.top - before.top
			if 0 < step < 3 * (before.bottom - before.top) and abs(after.left - before.left) < 3 * body:
				pitches.append(step)
	pitches.sort()
	pitch = pitches[int(PITCH_SHARE * (len(pitches) - 1))] if pitches else 20.0
	tolerance = 1.6 * body
	headingSizes = []
	out = []
	for number in numbers:
		if number in textBlocks:
			for block in textBlocks[number]:
				out.append(("block", Block(block.kind, block.text, level=block.level, address=block.address, rows=block.rows,
					cells=block.cells, picture=block.picture, chart=block.chart, math=block.math, **dict(block.extra))))
			continue
		page, pieces, _height = read[number]
		if pieces is None:
			done.byModel.append(number)
			out.append(("model page", number, page.text))
			continue
		said = [piece for piece in pieces if piece.kind != LINE or piece.line.text.strip()]
		if not [piece for piece in said if piece.kind in (LINE, CELLS, SEEN)]:
			done.unread.append(number)
		if any(piece.kind == SEEN for piece in pieces):
			done.modelParts.append(number)
		if any(piece.kind == UNREAD_PART for piece in pieces) and number not in done.unread:
			done.unread.append(number)
		out.append(("page", number))
		for piece in pieces:
			if piece.kind == LINE:
				line = piece.line
				if line.edge and _isNumber(line.text):
					done.pageNumbers = True
					continue
				if line.edge and (line.edge, _shape(line.text)) in repeated:
					if line.text not in done.dropped and _shape(line.text) not in {_shape(one) for one in done.dropped}:
						done.dropped.append(line.text)
					continue
				out.append(("line", number, line))
			elif piece.kind == CELLS:
				out.append(("table", number, piece.rows, piece.boxes))
			elif piece.kind == SEEN:
				out.append(("seen", number, piece.text))
			else:
				out.append(("unread part", number))
	# Lines into blocks.
	blocks = []
	current = None   # (kind, Block, the last line, the left of its text)

	def close():
		nonlocal current
		current = None

	for entry in out:
		kind = entry[0]
		if kind == "block":
			close()
			blocks.append(entry[1])
			continue
		if kind == "page":
			# A paragraph that runs on to the next page is joined below, where its next line comes.
			continue
		if kind == "model page":
			close()
			number, text = entry[1], entry[2]
			blocks.append(Block(PARAGRAPH, f"Page {number} was read from its picture by the model, which can be wrong, "
				"because OCR could not be used.", address=Address(page=number), byVisionClaw=True))
			for paragraph in re.split(r"\n\s*\n|\n", text or ""):
				paragraph = " ".join(paragraph.split())
				if paragraph:
					blocks.append(Block(PARAGRAPH, paragraph, address=Address(page=number)))
			continue
		if kind == "table":
			close()
			done.tables += 1
			rows = entry[2]
			blocks.append(Block(TABLE, f"A table of {len(rows)} rows", address=Address(page=entry[1]), rows=rows,
				headerRows=1, boxes=entry[3] if len(entry) > 3 else None))
			continue
		if kind == "seen":
			close()
			blocks.append(Block(PARAGRAPH, f"Picture on page {entry[1]}, described by the model, which can be wrong: "
				f"{entry[2]}", address=Address(page=entry[1]), byVisionClaw=True))
			continue
		if kind == "unread part":
			close()
			blocks.append(Block(PARAGRAPH, f"Page {entry[1]} has a part that could not be read, such as a drawing.",
				address=Address(page=entry[1]), byVisionClaw=True))
			continue
		number, line = entry[1], entry[2]
		text = line.text
		if line.breakBefore:
			close()
		ratio = HEADING_RATIO_EXACT if number in exactPages else HEADING_RATIO
		if line.size >= ratio * body and len(line.words) <= HEADING_WORDS and not re.search(r"[.,;]$", text):
			close()
			heading = Block(HEADING, text, level=1, address=Address(page=number))
			heading.extra["size"] = line.size
			headingSizes.append(line.size)
			blocks.append(heading)
			continue
		marker, rest = _marker(line)
		if marker is not False:
			close()
			itemText = " ".join(word.text for word in rest)
			item = Block(ITEM, itemText, level=1, address=Address(page=number), marker=marker)
			blocks.append(item)
			current = ("item", item, line, min(word.left for word in rest))
			continue
		columnRight = docRight if line.column == 0 or line.columnRight is None else line.columnRight
		if current is not None:
			what, block, last, textLeft = current
			gap = line.top - last.top
			# On a page of a PDF's own text, letters of another size begin another block.
			differs = number in exactPages and max(line.size, last.size) > SIZE_STEP * max(0.01, min(line.size, last.size))
			sameColumn = line.column == last.column and not differs
			newPage = block.address.page != number
			short = last.right < (last.left if what == "paragraph" else textLeft) + SHORT_LINE * (columnRight - (
				last.left if what == "paragraph" else textLeft))
			broken = bool(re.search(r"[A-Za-z]-$", block.text))
			if newPage:
				# Joined only where the paragraph did not end and the next page's first line goes on in small letters.
				runsOn = (what == "paragraph" and not _SENTENCE_END.search(block.text) and text[:1].islower()
					and abs(line.left - docLeft) <= tolerance and not differs)
				if runsOn:
					block.text = _joined(block.text, text)
					current = (what, block, line, textLeft)
					continue
				close()
			elif sameColumn and gap <= PARAGRAPH_GAP * pitch and (not short or broken):
				# A line that starts further in than the one before begins a new paragraph (its first line indented).
				if what == "paragraph" and line.left <= last.left + tolerance:
					block.text = _joined(block.text, text)
					current = (what, block, line, textLeft)
					continue
				if what == "item" and abs(line.left - textLeft) <= tolerance:
					block.text = _joined(block.text, text)
					current = (what, block, line, textLeft)
					continue
				close()
			elif (what == "item" and block.get("marker") is None and sameColumn and gap <= PARAGRAPH_GAP * pitch
					and abs(line.left - textLeft) <= tolerance and (text[:1].isupper() or text[:1].isdigit())):
				# A bullet OCR missed: the line before ended short, and this one starts where the item's words start.
				item = Block(ITEM, text, level=1, address=Address(page=number), marker=None)
				blocks.append(item)
				current = ("item", item, line, textLeft)
				continue
			else:
				close()
		paragraph = Block(PARAGRAPH, text, address=Address(page=number))
		blocks.append(paragraph)
		current = ("paragraph", paragraph, line, line.left)
	# Heading levels by the size of their letters over the whole document.
	levels = _levels(headingSizes)
	for block in blocks:
		if block.kind == HEADING and "size" in block.extra:
			block.level = levels.get(block.extra.pop("size"), 1)
	done.blocks = blocks
	return done


def _levels(sizes):
	"""{size: level}: the largest letters level 1, and a new level where the size drops by more than LEVEL_STEP."""
	ordered = sorted(set(sizes), reverse=True)
	levels, level, before = {}, 1, None
	for size in ordered:
		if before is not None and before / max(size, 0.001) > LEVEL_STEP:
			level = min(MAX_LEVELS, level + 1)
		levels[size] = level
		before = size
	return levels
