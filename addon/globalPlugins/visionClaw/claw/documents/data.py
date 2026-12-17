# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the tables of a document as data, and every calculation on them done by Python (docs/PLAN-chatbot.md, Phase
# 4). A table is made from a sheet of an Excel or LibreOffice Calc workbook, a CSV file, or a table inside a Word, Writer,
# PowerPoint or Markdown document (each read by claw/documents): its row of headings, each column's kind (a number, money,
# a percentage, a date, a text), the rows of data, the rows that hold the file's own totals (kept apart, so that a total is
# never counted twice), and the rows below a gap (kept for looking a value up, never counted). A cell keeps its reference,
# the value the file holds, the formula as written, and whether the file kept no value for its formula.
# Count, distinct values, sum, average, median, smallest, largest, a list of the rows that meet conditions, sorted rows,
# the top or bottom N, the difference and the percent change between two columns, two rows or two groups, one column
# divided by another, groups, and a value looked up: each is worked out here, and the result says which cells it used. A
# model never does arithmetic: at most it fills one small form whose choices are the real column names (claw/chatdata.py).
# No NVDA imports.

import datetime
import decimal
import re
import statistics

from . import model, passages

# What a column holds.
NUMBER, MONEY, PERCENT, DATE, TEXT, TRUTH = "number", "money", "percent", "date", "text", "truth"
NUMERIC = (NUMBER, MONEY, PERCENT)

# What is worked out.
COUNT, DISTINCT, SUM, AVERAGE, MEDIAN, MIN, MAX, LIST, SORT, TOP, BOTTOM, DIFFERENCE, CHANGE, RATIO, LOOKUP = (
	"count", "distinct", "sum", "average", "median", "min", "max", "list", "sort", "top", "bottom", "difference", "change",
	"ratio", "lookup")
AGGREGATES = (COUNT, SUM, AVERAGE, MEDIAN, MIN, MAX)
# What a condition tests.
IS, NOT, CONTAINS, MORE, AT_LEAST, LESS, AT_MOST, BEFORE, AFTER, ON, IN_MONTH = (
	"is", "is not", "contains", "more than", "at least", "less than", "at most", "before", "after", "on", "in month")
TESTS = (IS, NOT, CONTAINS, MORE, AT_LEAST, LESS, AT_MOST, BEFORE, AFTER, ON, IN_MONTH)

# A column is of a kind where at least this share of its filled cells are.
KIND_SHARE = 0.8
# Words that begin the label of a row that holds the file's own total.
_TOTAL = re.compile(r"^\W*(?:grand\s+)?(?:sub)?totals?\b|^\W*(?:sum|overall|all)\W*$", re.IGNORECASE)
# The names of columns that number the rows rather than measure something.
_ID_NAME = re.compile(
	r"^\W*(?:(?:order|invoice|item|product|customer|account|ticket|receipt|row|serial|member|part)\s+)(?:id|no\.?|number|num|#|ref|code)\W*$|"
	r"^\W*(?:id|no\.|#|number|num|ref|reference|code|sku|key|order|invoice)s?\W*$", re.IGNORECASE)
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
	"december")
_MONTH_SHORT = {name[:3]: at for at, name in enumerate(MONTHS, 1)}
_MONTH_SHORT["sept"] = 9


class DataError(Exception):
	"""What cannot be worked out, with the sentence the user is told."""


# --- A cell's text read as a value ---

_NUMBER = re.compile(
	r"^(?P<neg>[-−+])?\s*(?P<sym>[$£€¥])?\s*(?P<neg2>[-−])?\s*(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)\s*"
	r"(?P<sym2>[$£€¥]|usd|eur|gbp|dollars?|euros?|pounds?)?\s*(?P<pct>%|percent)?$", re.IGNORECASE)
_SYMBOLS = {"usd": "$", "dollar": "$", "dollars": "$", "eur": "€", "euro": "€", "euros": "€", "gbp": "£", "pound": "£",
	"pounds": "£"}
_ISO = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?$")
_SLASH = re.compile(r"^(\d{1,2})[/.](\d{1,2})[/.](\d{2}|\d{4})$")
_MONTH_FIRST = re.compile(r"^(?P<month>[a-z]{3,9})\.?\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<year>\d{4})$", re.IGNORECASE)
_DAY_FIRST = re.compile(r"^(?P<day>\d{1,2})(?:st|nd|rd|th)?[\s-]+(?:of\s+)?(?P<month>[a-z]{3,9})\.?[\s-]+(?P<year>\d{2}|\d{4})$",
	re.IGNORECASE)


def monthOf(word):
	"""A month's number from its name or its first three letters, or None."""
	word = (word or "").lower().rstrip(".")
	if word in MONTHS:
		return MONTHS.index(word) + 1
	return _MONTH_SHORT.get(word[:4] if word.startswith("sept") else word[:3]) if len(word) >= 3 and (
		word in _MONTH_SHORT or word[:3] in _MONTH_SHORT and MONTHS[_MONTH_SHORT[word[:3]] - 1].startswith(word)) else None


def _date(year, month, day, hour=0, minute=0, second=0):
	try:
		year = int(year)
		if year < 100:
			year += 2000 if year < 70 else 1900
		return datetime.datetime(year, int(month), int(day), int(hour or 0), int(minute or 0), int(second or 0))
	except (TypeError, ValueError):
		return None


def parseDate(text):
	"""A date written as people write it: 2026-03-02, 3/2/2026 (the month first, unless that cannot be), March 2, 2026,
	2 March 2026, 2-Mar-26. A datetime, or None."""
	text = " ".join(str(text or "").split()).strip()
	found = _ISO.match(text)
	if found:
		return _date(*[part or 0 for part in found.groups()])
	found = _SLASH.match(text)
	if found:
		first, second, year = (int(part) for part in found.groups())
		month, day = (first, second) if first <= 12 else (second, first)
		return _date(year, month, day)
	for pattern in (_MONTH_FIRST, _DAY_FIRST):
		found = pattern.match(text)
		if found:
			month = monthOf(found.group("month"))
			if month:
				return _date(found.group("year"), month, found.group("day"))
	return None


def parseText(text):
	"""What a cell's text holds: (value, kind, money sign or "", decimals). "$1,200.50" is (1200.5, MONEY, "$", 2); "12%" is
	(0.12, PERCENT, "", 0); "(45)" is (-45, NUMBER, "", 0); "March 2, 2026" a date; anything else (text, TEXT, "", 0);
	nothing is (None, None, "", 0)."""
	shown = " ".join(str(text if text is not None else "").split())
	if not shown:
		return None, None, "", 0
	inner, negative = shown, False
	if inner.startswith("(") and inner.endswith(")") and len(inner) > 2:
		inner, negative = inner[1:-1].strip(), True
	found = _NUMBER.match(inner)
	if found:
		digits = found.group("num").replace(",", "")
		decimals = len(digits.partition(".")[2])
		value = float(digits) if "." in digits else int(digits)
		if found.group("neg") in ("-", "−") or found.group("neg2") or negative:
			value = -value
		symbol = found.group("sym") or _SYMBOLS.get((found.group("sym2") or "").lower(), found.group("sym2") or "")
		if found.group("pct"):
			return value / 100, PERCENT, "", decimals
		return value, (MONEY if symbol else NUMBER), symbol, decimals
	moment = parseDate(shown)
	if moment is not None:
		return moment, DATE, "", 0
	if shown.upper() in ("TRUE", "FALSE"):
		return shown.upper() == "TRUE", TRUTH, "", 0
	return shown, TEXT, "", 0


# --- Cells, columns, rows, tables ---

class Value:
	"""One cell of a table: text as shown, value as held, kind, its reference ("H6") or None, its formula as written, and
	whether the file kept no value for its formula (missing) or holds an error (error)."""

	__slots__ = ("text", "value", "kind", "ref", "formula", "missing", "error", "hidden", "symbol", "decimals", "commas")

	def __init__(self, text, value, kind, ref=None, formula="", missing=False, error=False, hidden=False, symbol="",
			decimals=0, commas=False):
		self.text = text
		self.value = value
		self.kind = kind
		self.ref = ref
		self.formula = formula
		self.missing = missing
		self.error = error
		self.hidden = hidden
		self.symbol = symbol
		self.decimals = decimals
		self.commas = commas

	def empty(self):
		return self.kind is None and not self.formula

	def number(self):
		"""The number it holds, or None."""
		if self.kind in NUMERIC and isinstance(self.value, (int, float)) and not isinstance(self.value, bool):
			return self.value
		return None

	def __repr__(self):
		return f"Value({self.ref or ''} {self.text!r} {self.kind})"


def fromCell(cell, ref):
	"""A Value from a sheet's cell (claw/documents/model.Cell)."""
	if cell is None:
		return Value("", None, None, ref)
	text = cell.text or ""
	hidden = bool(getattr(cell, "hidden", False))
	if cell.kind == "error":
		return Value(text, None, None, ref, cell.formula, error=True, hidden=hidden)
	if cell.kind == "empty" or (cell.value is None and cell.formula):
		return Value(text, None, None, ref, cell.formula, missing=True, hidden=hidden)
	if cell.kind == "number" and isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool):
		_value, kind, symbol, decimals = parseText(text)
		if kind not in NUMERIC:
			kind, symbol, decimals = NUMBER, "", 0
		return Value(text, cell.value, kind, ref, cell.formula, hidden=hidden, symbol=symbol, decimals=decimals,
			commas="," in text)
	if cell.kind in ("date", "datetime") and isinstance(cell.value, datetime.datetime):
		return Value(text, cell.value, DATE, ref, cell.formula, hidden=hidden)
	if cell.kind == "bool":
		return Value(text, bool(cell.value), TRUTH, ref, cell.formula, hidden=hidden)
	value, kind, symbol, decimals = parseText(text)
	return Value(text, value, kind, ref, cell.formula, hidden=hidden, symbol=symbol, decimals=decimals, commas="," in text)


def fromText(text, ref=None):
	value, kind, symbol, decimals = parseText(text)
	return Value(" ".join(str(text or "").split()), value, kind, ref, symbol=symbol, decimals=decimals, commas="," in str(text))


class Column:
	"""A column: its heading, its place among the columns (from 0), its kind, money sign, decimals, its letters on a sheet,
	whether its numbers number the rows (an identifier), and whether its texts use thousands' commas."""

	__slots__ = ("name", "index", "kind", "symbol", "decimals", "letter", "identifier", "commas", "distinct")

	def __init__(self, name, index, letter=None):
		self.name = name
		self.index = index
		self.kind = TEXT
		self.symbol = ""
		self.decimals = 0
		self.letter = letter
		self.identifier = False
		self.commas = False
		self.distinct = False

	def numeric(self):
		return self.kind in NUMERIC

	def __repr__(self):
		return f"Column({self.name!r}, {self.kind})"


class Row:
	"""A row of a table: its number (on a sheet, the sheet's row; in a table of a document, counted from the table's first
	row as 1), its values by column, and the text that names it."""

	__slots__ = ("number", "values", "label", "hidden")

	def __init__(self, number, values, hidden=False):
		self.number = number
		self.values = values
		self.label = ""
		self.hidden = hidden

	def get(self, column):
		return self.values[column.index] if column is not None and column.index < len(self.values) else None

	def __repr__(self):
		return f"Row({self.number}, {self.label!r})"


class Table:
	"""A table of a document. title: its sheet's name, or "table 2". place: where it is (model.Address). columns, rows (the
	rows of data), totals (rows that hold the file's own totals), below (rows under a gap, for looking up only), header (the
	row of headings, as its number), label (the column whose texts name the rows), sheet (whether it is a sheet, whose
	cells have references), number (its place among the document's tables, from 1)."""

	def __init__(self, title, place, columns, rows, totals=(), below=(), header=None, sheet=False, number=1, kind=""):
		self.title = title
		self.place = place
		self.columns = columns
		self.rows = rows
		self.totals = list(totals)
		self.below = list(below)
		self.header = header
		self.sheet = sheet
		self.number = number
		self.kind = kind
		self.label = None

	def every(self):
		"""Every row, the totals and the rows below a gap too: for looking a value up."""
		return self.rows + self.totals + self.below

	def column(self, name):
		low = (name or "").strip().lower()
		return next((column for column in self.columns if column.name.lower() == low), None)

	def numericColumns(self):
		return [column for column in self.columns if column.numeric() and not column.identifier]

	def where(self):
		"""Where the table is, as a person says it: "on the sheet Orders", "in the table under the heading Visitors"."""
		if self.sheet and self.place.sheet:
			return f"on the sheet {self.place.sheet}"
		said = self.place.words()
		return f"in the table {said}" if said else ("in the table" if self.number == 1 else f"in table {self.number}")

	def cellRef(self, row, column):
		"""A cell's name: "H6" on a sheet or a CSV file; else "row 3, Visitors"."""
		value = row.get(column)
		if value is not None and value.ref:
			return value.ref
		return None

	def __repr__(self):
		return f"Table({self.title!r}, {len(self.columns)} columns, {len(self.rows)} rows)"


_CODE = re.compile(r"^[A-Z]{0,4}[-_./]?\d[\dA-Z./_-]*$")


def _codes(column, table):
	"""Whether a column holds codes rather than names: its name says so ("SKU", "Code"), or every text of it is letters
	and digits with no space ("A-100", "X42")."""
	if _ID_NAME.search(column.name):
		return True
	texts = [row.get(column).text.strip() for row in table.rows if row.get(column) is not None and row.get(column).text]
	return bool(texts) and all(_CODE.match(text) for text in texts)


def _label(row, table):
	if table.label is not None:
		value = row.get(table.label)
		if value is not None and value.text:
			if value.kind == DATE:
				return show(value.value)[0]
			return value.text if value.kind == TEXT else f"{table.label.name} {value.text}"
	first = next((value.text for value in row.values if value.text and value.kind == TEXT), "")
	return first or f"row {row.number}"


def _kinds(table):
	for column in table.columns:
		values = [row.get(column) for row in table.rows]
		filled = [value for value in values if value is not None and value.kind is not None]
		if not filled:
			continue
		counts = {}
		for value in filled:
			kind = value.kind
			counts[kind] = counts.get(kind, 0) + 1
		numeric = sum(counts.get(kind, 0) for kind in NUMERIC)
		if numeric >= KIND_SHARE * len(filled):
			numbers = [value for value in filled if value.kind in NUMERIC]
			money = [value for value in numbers if value.kind == MONEY]
			percents = [value for value in numbers if value.kind == PERCENT]
			if len(money) * 2 >= len(numbers):
				column.kind = MONEY
				signs = [value.symbol for value in money if value.symbol]
				column.symbol = max(set(signs), key=signs.count) if signs else "$"
			elif len(percents) * 2 >= len(numbers):
				column.kind = PERCENT
			else:
				column.kind = NUMBER
			column.decimals = max((value.decimals for value in numbers), default=0)
			column.commas = any(value.commas for value in numbers)
		elif counts.get(DATE, 0) >= KIND_SHARE * len(filled):
			column.kind = DATE
		elif counts.get(TRUTH, 0) >= KIND_SHARE * len(filled):
			column.kind = TRUTH
		else:
			column.kind = TEXT
		texts = [value.text.lower() for value in filled]
		column.distinct = len(set(texts)) == len(texts) and len(texts) > 1
		if column.kind == NUMBER and column.distinct and all(
				isinstance(value.value, int) or float(value.value).is_integer() for value in filled if value.number() is not None):
			column.identifier = bool(_ID_NAME.search(column.name)) or (column.index == 0 and len(filled) > 2)
	# The column whose texts name the rows: the first text column whose texts are all different, else an identifier, else
	# a column of dates that are all different, else the first text column.
	# A column of codes ("A-100", "SKU") names rows less well than a column of words beside it ("Pens").
	table.label = next((column for column in table.columns if column.kind == TEXT and column.distinct
			and not _codes(column, table)), None) \
		or next((column for column in table.columns if column.kind == TEXT and column.distinct), None) \
		or next((column for column in table.columns if column.identifier), None) \
		or next((column for column in table.columns if column.kind == DATE and column.distinct), None) \
		or next((column for column in table.columns if column.kind == TEXT), None)
	for row in table.every():
		row.label = _label(row, table)


def _isTotal(row):
	first = next((value.text for value in row.values[:2] if value.text and value.kind == TEXT), "")
	return bool(first) and _TOTAL.match(first) is not None


def isTotalLabel(text):
	"""Whether a row's label says that it holds the file's own totals ("Total", "Grand total", "Sum")."""
	return bool(text) and _TOTAL.match(str(text)) is not None


def fromBlock(block, number=1, docKind=""):
	"""A Table from a table block of a document (claw/documents/model.Block), or None where it has no row of headings and
	no rows of data."""
	rows = block.rows or []
	if len(rows) < 2:
		return None
	at, header = passages.headerAt(block)
	if at is None:
		return None
	sheet = bool(block.get("rowNumbers"))
	numbers = block.get("rowNumbers")
	first = block.get("firstColumn", 1)
	origin = block.get("origin")
	cells = block.cells or {}
	hiddenRows = set(block.get("hiddenRows") or ())
	width = max(len(row) for row in rows)
	columns = []
	for col in range(width):
		name = header[col] if col < len(header) and header[col] else ""
		letter = model.column(first + col) if sheet or origin else None
		if not name:
			name = f"Column {letter}" if letter else f"column {col + 1}"
		columns.append(Column(name, col, letter))
	data, totals, below = [], [], []
	gap = False
	previous = numbers[at] if sheet else at
	for index in range(at + 1, len(rows)):
		texts = rows[index]
		if sheet:
			rowNumber = numbers[index]
			values = [fromCell(cells.get(model.ref(rowNumber, first + col)), model.ref(rowNumber, first + col))
				for col in range(width)]
		else:
			rowNumber = index + 1
			ref = (lambda col, rowNumber=rowNumber: model.ref(rowNumber, first + col)) if origin else (lambda col: None)
			values = []
			for col in range(width):
				text = texts[col] if col < len(texts) else ""
				cell = cells.get(model.ref(rowNumber, first + col)) if origin else None
				values.append(fromCell(cell, ref(col)) if cell is not None else fromText(text, ref(col)))
		row = Row(rowNumber, values, hidden=rowNumber in hiddenRows)
		if all(value.empty() for value in values):
			gap = gap or bool(data)
			previous = rowNumber
			continue
		if sheet and rowNumber > previous + 1 and data:
			gap = True
		previous = rowNumber
		if gap:
			below.append(row)
		elif _isTotal(row) and data:
			totals.append(row)
		else:
			data.append(row)
	if not data:
		return None
	title = block.address.sheet or f"table {number}"
	table = Table(title, block.address, columns, data, totals, below, header=(numbers[at] if sheet else at + 1),
		sheet=sheet, number=number, kind=docKind)
	_kinds(table)
	return table


def tablesOf(doc):
	"""Every table of a document that has a row of headings and rows of data, in its order."""
	found = []
	for block in doc.blocks:
		if block.kind != model.TABLE:
			continue
		table = fromBlock(block, len(found) + 1, doc.kind)
		if table is not None:
			found.append(table)
	return found


# --- Saying a value ---

def _fixed(number, decimals):
	try:
		quantum = decimal.Decimal(1).scaleb(-decimals)
		return decimal.Decimal(f"{float(number):.15g}").quantize(quantum, rounding=decimal.ROUND_HALF_UP)
	except (decimal.InvalidOperation, ValueError, OverflowError):
		return decimal.Decimal(0)


def _close(a, b):
	return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(a)), abs(float(b)))


def numberWords(number, decimals=2, commas=True):
	"""(a number as said, whether it was rounded): up to decimals places, trailing zeros taken off."""
	if isinstance(number, bool):
		return ("TRUE" if number else "FALSE"), False
	fixed = _fixed(number, decimals)
	text = format(fixed, ",f" if commas else "f")
	if "." in text:
		text = text.rstrip("0").rstrip(".")
	return text, not _close(fixed, number)


def show(value, column=None, kind=None):
	"""(a value as said, whether it was rounded): money with its sign and two decimals, a percentage, a date, a number."""
	if value is None:
		return "nothing", False
	if isinstance(value, datetime.datetime):
		text = f"{value:%B} {value.day}, {value.year}"
		if value.hour or value.minute:
			text += f" {value:%H:%M}"
		return text, False
	if isinstance(value, datetime.timedelta):
		return _days(value.days), False
	if isinstance(value, bool) or not isinstance(value, (int, float)):
		return str(value), False
	kind = kind or (column.kind if column is not None else NUMBER)
	if kind == MONEY:
		sign = (column.symbol if column is not None else "") or "$"
		decimals = max(2, column.decimals if column is not None else 2)
		fixed = _fixed(abs(value), decimals)
		text = f"{'-' if value < 0 and fixed != 0 else ''}{sign}{format(fixed, ',f')}"
		return text, not _close(fixed, abs(value))
	if kind == PERCENT:
		text, rounded = numberWords(value * 100, 2)
		return f"{text}%", rounded
	commas = column is None or column.commas or abs(value) >= 10000
	decimals = max(2, column.decimals if column is not None else 2)
	return numberWords(value, decimals, commas)


def _days(days):
	return f"{days} day" + ("" if abs(days) == 1 else "s")


# --- Conditions and what is asked ---

class Condition:
	"""A condition on a column: test is one of TESTS; value a text, a number, a datetime, (month, year or None) for
	IN_MONTH, or another Column to compare with."""

	__slots__ = ("column", "test", "value")

	def __init__(self, column, test, value):
		self.column = column
		self.test = test
		self.value = value

	def words(self, table=None):
		"""The condition as said: "Region is North", "Amount is more than $150.00", "Date is in April"."""
		name = self.column.name
		if isinstance(self.value, Column):
			return f"{name} is {self.test} {self.value.name}"
		if self.test == IN_MONTH:
			month, year = self.value
			return f"{name} is in {MONTHS[month - 1].title()}" + (f" {year}" if year else "")
		if isinstance(self.value, datetime.datetime):
			return f"{name} is {self.test} {show(self.value)[0]}"
		if isinstance(self.value, (int, float)) and not isinstance(self.value, bool):
			return f"{name} is {'' if self.test == IS else self.test + ' '}{show(self.value, self.column)[0]}"
		return f"{name} {'is' if self.test == IS else self.test} {self.value}"

	def holds(self, row):
		value = row.get(self.column)
		if value is None or value.value is None:
			return False
		if isinstance(self.value, Column):
			other = row.get(self.value)
			if other is None or other.value is None:
				return False
			return _compare(value.value, self.test, other.value)
		if self.test == IN_MONTH:
			month, year = self.value
			return isinstance(value.value, datetime.datetime) and value.value.month == month and (year is None or value.value.year == year)
		if self.test in (CONTAINS,):
			return str(self.value).lower() in value.text.lower()
		if isinstance(self.value, str):
			same = sameText(value.text, self.value)
			return same if self.test == IS else (not same if self.test == NOT else False)
		if isinstance(self.value, datetime.datetime) and isinstance(value.value, datetime.datetime):
			if self.test == ON:
				return value.value.date() == self.value.date()
			return _compare(value.value, self.test, self.value)
		if isinstance(value.value, (int, float)) and not isinstance(value.value, bool) and isinstance(self.value, (int, float)):
			return _compare(value.value, self.test, self.value)
		return False


def _compare(a, test, b):
	try:
		if test in (IS, ON):
			return a == b if not isinstance(a, float) and not isinstance(b, float) else _close(a, b)
		if test == NOT:
			return a != b
		if test in (MORE, AFTER):
			return a > b and not (isinstance(a, float) and _close(a, b))
		if test == AT_LEAST:
			return a >= b or _close(a, b)
		if test in (LESS, BEFORE):
			return a < b and not (isinstance(a, float) and _close(a, b))
		if test == AT_MOST:
			return a <= b or _close(a, b)
	except TypeError:
		return False
	return False


def singular(word):
	"""A word without its plural ending: "lamps" is "lamp", "categories" is "category", "boxes" is "box"."""
	word = word.lower()
	if len(word) > 4 and word.endswith("ies"):
		return word[:-3] + "y"
	if len(word) > 4 and re.search(r"(?:s|x|z|ch|sh)es$", word):
		return word[:-2]
	if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
		return word[:-1]
	return word


def sameText(a, b):
	"""Whether two texts name the same thing, case and a plural aside: "lamps" and "Lamp"."""
	left = [singular(word) for word in re.findall(r"[\w'-]+", str(a).lower())]
	right = [singular(word) for word in re.findall(r"[\w'-]+", str(b).lower())]
	return bool(left) and left == right


class Query:
	"""What is to be worked out on a table. op: one of the ops above. column: the column worked on. group: the column whose
	texts group the rows. conditions: [Condition]. n: how many, for TOP and BOTTOM. descending: the order of SORT.
	other: a second column (a difference, a change or a division between two columns). first, second: two rows or two
	groups' texts compared (DIFFERENCE, CHANGE). row: the row of LOOKUP (or of a difference between two columns). pick: MAX
	or MIN of the groups, where the question asks which group has the most or least."""

	__slots__ = ("op", "column", "group", "conditions", "n", "descending", "other", "first", "second", "row", "pick")

	def __init__(self, op=None, column=None, group=None, conditions=None, n=None, descending=None, other=None, first=None,
			second=None, row=None, pick=None):
		self.op = op
		self.column = column
		self.group = group
		self.conditions = list(conditions or [])
		self.n = n
		self.descending = descending
		self.other = other
		self.first = first
		self.second = second
		self.row = row
		self.pick = pick

	def __repr__(self):
		parts = [self.op or "?"]
		for name in ("column", "group", "other", "row", "pick", "n", "first", "second", "descending"):
			value = getattr(self, name)
			if value is not None:
				parts.append(f"{name}={getattr(value, 'name', getattr(value, 'label', value))}")
		if self.conditions:
			parts.append("where " + " and ".join(condition.words() for condition in self.conditions))
		return f"Query({', '.join(parts)})"


class Result:
	"""What was worked out. value: the answer (a number, a date, a text), with column for how it is said. used: the cells
	that went into it. rows: the rows that met the conditions. groups: [(text, value, [cells], [rows])], highest first.
	listed: [(row, cell or None)], in their order. skipped: cells left out (a formula with no value kept, an error, a text
	in a column of numbers). total: (row, cell) of the file's own total for the column, where the whole column was summed.
	ties: other rows with the same highest or lowest value. compared: (first value, second value, first cells, second
	cells, first's name, second's name)."""

	def __init__(self, query, table):
		self.query = query
		self.table = table
		self.value = None
		self.column = query.column
		self.used = []
		self.rows = []
		self.groups = []
		self.listed = []
		self.skipped = []
		self.total = None
		self.ties = []
		self.compared = None
		self.count = 0


def _filtered(table, conditions):
	rows = table.rows
	for condition in conditions:
		rows = [row for row in rows if condition.holds(row)]
	return rows


def _numbers(rows, column, result):
	"""(cells with numbers, their numbers) of a column in rows; what has none is put into result.skipped."""
	cells, numbers = [], []
	for row in rows:
		value = row.get(column)
		if value is None or value.empty():
			continue
		number = value.number()
		if number is None:
			if column.kind == DATE and isinstance(value.value, datetime.datetime):
				cells.append(value)
				numbers.append(value.value)
				continue
			result.skipped.append(value)
			continue
		cells.append(value)
		numbers.append(number)
	return cells, numbers


def _aggregate(op, numbers):
	if op == COUNT:
		return len(numbers)
	if not numbers:
		return None
	if op == SUM:
		return sum(numbers) if not isinstance(numbers[0], datetime.datetime) else None
	if op == AVERAGE:
		return statistics.fmean(numbers) if not isinstance(numbers[0], datetime.datetime) else None
	if op == MEDIAN:
		return statistics.median(numbers) if not isinstance(numbers[0], datetime.datetime) else None
	if op == MIN:
		return min(numbers)
	if op == MAX:
		return max(numbers)
	return None


def _needsColumn(query, *kinds):
	column = query.column
	if column is None:
		raise DataError("VisionClaw does not know which column to work that out on.")
	if kinds and column.kind not in kinds:
		said = {MONEY: "money", PERCENT: "percentages", NUMBER: "numbers", DATE: "dates", TEXT: "texts"}
		raise DataError(f"The column {column.name} holds {said.get(column.kind, 'texts')}, so that cannot be worked out on it.")


def run(table, query):
	"""Work a query out on a table. Returns a Result; DataError with a sentence where it cannot be worked out."""
	op = query.op
	result = Result(query, table)
	rows = _filtered(table, query.conditions)
	result.rows = rows
	if op == LOOKUP:
		return _lookup(table, query, result)
	if op in (DIFFERENCE, CHANGE):
		return _difference(table, query, result)
	if op == RATIO:
		return _ratio(table, query, result)
	if op == DISTINCT:
		_needsColumn(query)
		seen = {}
		for row in rows:
			value = row.get(query.column)
			if value is not None and value.text:
				seen.setdefault(value.text.lower(), (value.text, []))[1].append(value)
		result.groups = [(text, len(cells), cells, []) for text, cells in seen.values()]
		result.value = len(result.groups)
		result.used = [cell for _text, _count, cells, _rows in result.groups for cell in cells]
		return result
	if query.group is not None and op in AGGREGATES:
		return _grouped(table, query, rows, result)
	if op == COUNT:
		result.value = len(rows)
		result.count = len(rows)
		return result
	if op in (SUM, AVERAGE, MEDIAN):
		_needsColumn(query, *NUMERIC)
	if op in (MIN, MAX, SORT, TOP, BOTTOM):
		_needsColumn(query, *(NUMERIC + (DATE,)))
	if op in (SUM, AVERAGE, MEDIAN, MIN, MAX):
		cells, numbers = _numbers(rows, query.column, result)
		if not numbers:
			raise DataError(f"No cell of {query.column.name} holds a number" + (" in those rows." if query.conditions else "."))
		result.value = _aggregate(op, numbers)
		result.count = len(numbers)
		if op in (MIN, MAX):
			best = result.value
			winners = [cell for cell, number in zip(cells, numbers) if number == best]
			result.used = winners[:1]
			result.ties = [row for row in rows if row.get(query.column) in winners][1:]
			result.rows = [row for row in rows if row.get(query.column) in winners]
		else:
			result.used = cells
		if op == SUM and not query.conditions and table.totals:
			for row in table.totals:
				own = row.get(query.column)
				if own is not None and own.number() is not None:
					result.total = (row, own)
					break
		return result
	if op in (SORT, TOP, BOTTOM, LIST):
		if op == LIST and query.column is None:
			result.listed = [(row, None) for row in rows]
			result.count = len(rows)
			return result
		_needsColumn(query, *(NUMERIC + (DATE, TEXT)))
		keyed = []
		for row in rows:
			value = row.get(query.column)
			if value is None or value.value is None:
				if value is not None and (value.missing or value.error):
					result.skipped.append(value)
				continue
			keyed.append((row, value))
		if query.column.kind == TEXT:
			keyed.sort(key=lambda pair: pair[1].text.lower())
		else:
			keyed = [pair for pair in keyed if pair[1].number() is not None or isinstance(pair[1].value, datetime.datetime)]
			keyed.sort(key=lambda pair: pair[1].value)
		descending = query.descending if query.descending is not None else (op == TOP)
		if op == BOTTOM:
			descending = False
		if descending:
			# The highest first; rows with the same value keep the order they have in the table.
			keyed = sorted(keyed, key=lambda pair: pair[1].value if query.column.kind != TEXT else pair[1].text.lower(), reverse=True)
		if op in (TOP, BOTTOM):
			n = max(1, int(query.n or 3))
			cut = keyed[:n]
			if len(keyed) > n and keyed[n][1].value == cut[-1][1].value:
				result.ties = [pair[0] for pair in keyed[n:] if pair[1].value == cut[-1][1].value]
			keyed = cut
		result.listed = keyed
		# The cells of the rows said as tied are cells the answer used too.
		result.used = [value for _row, value in keyed] + [row.get(query.column) for row in result.ties
			if isinstance(row, Row) and row.get(query.column) is not None]
		result.count = len(keyed)
		return result
	raise DataError("VisionClaw cannot work that out on a table.")


def _grouped(table, query, rows, result):
	op = query.op
	if op != COUNT:
		_needsColumn(query, *(NUMERIC if op in (SUM, AVERAGE, MEDIAN) else NUMERIC + (DATE,)))
	groups = {}
	order = []
	for row in rows:
		key = row.get(query.group)
		if key is None or not key.text:
			continue
		name = show(key.value, query.group)[0] if query.group.kind == DATE else key.text
		low = name.lower()
		if low not in groups:
			groups[low] = (name, [])
			order.append(low)
		groups[low][1].append(row)
	found = []
	for low in order:
		name, members = groups[low]
		if op == COUNT:
			found.append((name, len(members), [], members))
			continue
		cells, numbers = _numbers(members, query.column, result)
		if numbers:
			found.append((name, _aggregate(op, numbers), cells, members))
	if not found:
		raise DataError(f"No cell of {query.column.name if query.column else 'the table'} holds a number to group.")
	found.sort(key=lambda group: group[1], reverse=True)
	result.groups = found
	result.used = [cell for _name, _value, cells, _rows in found for cell in cells]
	if query.pick in (MAX, MIN):
		best = found[0] if query.pick == MAX else found[-1]
		result.value = best[1]
		result.ties = [group for group in found if group[1] == best[1] and group is not best]
	return result


def _lookup(table, query, result):
	row = query.row
	if row is None:
		raise DataError("VisionClaw does not know which row to look in.")
	if query.column is not None:
		value = row.get(query.column)
		if value is None or (value.empty() and not value.missing):
			raise DataError(f"The row {row.label} has nothing under {query.column.name}.")
		result.used = [value]
		result.value = value.value
		result.rows = [row]
		return result
	cells = [value for value in row.values if not value.empty() and value.text != row.label]
	result.used = cells or [value for value in row.values if value.missing]
	result.rows = [row]
	return result


def _side(table, query, which, result):
	"""(the value of one side of a comparison, its cells, its name)."""
	name = query.first if which == 0 else query.second
	column = query.column
	if isinstance(name, Row):
		value = name.get(column)
		if value is None or value.number() is None:
			raise DataError(f"The row {name.label} has no number under {column.name}.")
		return value.number(), [value], name.label
	# A group's text: every row whose texts hold it, summed.
	matching = [row for row in _filtered(table, query.conditions)
		if any(sameText(value.text, name) for value in row.values if value.kind == TEXT)]
	if not matching:
		raise DataError(f"No row of the table has {name}.")
	cells, numbers = _numbers(matching, column, result)
	if not numbers:
		raise DataError(f"The rows with {name} have no number under {column.name}.")
	return sum(numbers), cells, name


def _difference(table, query, result):
	_needsColumn(query, *NUMERIC)
	if query.other is not None and query.row is not None:
		first, second = query.row.get(query.column), query.row.get(query.other)
		if first is None or first.number() is None or second is None or second.number() is None:
			raise DataError(f"The row {query.row.label} does not have a number under both {query.column.name} and "
				f"{query.other.name}.")
		result.compared = (first.number(), second.number(), [first], [second], query.column.name, query.other.name)
	else:
		if query.other is not None:
			# Two columns and no row: the totals of each.
			if not query.other.numeric():
				raise DataError(f"The column {query.other.name} holds no numbers to compare.")
			aCells, aNumbers = _numbers(result.rows, query.column, result)
			bCells, bNumbers = _numbers(result.rows, query.other, result)
			a = sum(aNumbers) if aNumbers else None
			b = sum(bNumbers) if bNumbers else None
			aName, bName = f"the total of {query.column.name}", f"the total of {query.other.name}"
		else:
			if query.first is None or query.second is None:
				raise DataError("VisionClaw does not know which two things to compare.")
			a, aCells, aName = _side(table, query, 0, result)
			b, bCells, bName = _side(table, query, 1, result)
		if a is None or b is None:
			raise DataError("One of the two has no number to compare.")
		result.compared = (a, b, aCells, bCells, aName, bName)
	a, b = result.compared[0], result.compared[1]
	result.value = b - a
	result.used = result.compared[2] + result.compared[3]
	return result


def percentChange(a, b):
	"""The change from a to b in percent, or None where a is 0."""
	if not a:
		return None
	return (b - a) / abs(a) * 100


def _ratio(table, query, result):
	_needsColumn(query, *NUMERIC)
	if query.other is None or not query.other.numeric():
		raise DataError("VisionClaw does not know which column to divide by.")
	if query.row is not None:
		top, bottom = query.row.get(query.column), query.row.get(query.other)
		if top is None or top.number() is None or bottom is None or bottom.number() is None:
			raise DataError(f"The row {query.row.label} does not have a number under both {query.column.name} and "
				f"{query.other.name}.")
		a, b, cells = top.number(), bottom.number(), [top, bottom]
	else:
		rows = result.rows
		topCells, tops = _numbers(rows, query.column, result)
		bottomCells, bottoms = _numbers(rows, query.other, result)
		a, b, cells = sum(tops), sum(bottoms), topCells + bottomCells
	if not b:
		raise DataError(f"{query.other.name} is 0 there, and nothing can be divided by 0.")
	result.compared = (a, b, [cells[0]] if query.row is not None else cells[:len(cells) // 2],
		[cells[1]] if query.row is not None else cells[len(cells) // 2:], query.column.name, query.other.name)
	result.value = a / b
	result.used = cells
	return result


# --- Which cells were used, as said ---

def cellsWords(cells, table):
	"""The cells used, as said: "H2 to H13", "B3, B6 and B9"; for a table of a document without references, its rows:
	"rows 2 to 5 of the table"."""
	refs = [cell.ref for cell in cells if cell is not None and cell.ref]
	if refs and len(refs) == len([cell for cell in cells if cell is not None]):
		return _ranges(refs)
	rows = sorted({row.number for row in table.every() for cell in cells if cell is not None and cell in row.values})
	if not rows:
		return ""
	return ("row " if len(rows) == 1 else "rows ") + _runs(rows) + " of the table"


def _ranges(refs):
	"""Cell references joined into ranges down a column: ["H2", "H3", "H4", "H9"] is "H2 to H4 and H9"."""
	byColumn = {}
	order = []
	for ref in refs:
		place = model.cellOf(ref)
		if place is None:
			continue
		row, col = place
		if col not in byColumn:
			byColumn[col] = []
			order.append(col)
		byColumn[col].append(row)
	parts = []
	for col in order:
		rows = sorted(set(byColumn[col]))
		start = prev = rows[0]
		for row in rows[1:] + [None]:
			if row is not None and row == prev + 1:
				prev = row
				continue
			letter = model.column(col)
			parts.append(f"{letter}{start}" if start == prev else f"{letter}{start} to {letter}{prev}")
			if row is not None:
				start = prev = row
	return joined(parts)


def _runs(numbers):
	parts = []
	start = prev = numbers[0]
	for number in numbers[1:] + [None]:
		if number is not None and number == prev + 1:
			prev = number
			continue
		parts.append(str(start) if start == prev else f"{start} to {prev}")
		if number is not None:
			start = prev = number
	return joined(parts)


def joined(items):
	items = [item for item in items if item]
	if len(items) < 2:
		return "".join(items)
	if len(items) > 2 and any("," in item for item in items):
		# Items with commas of their own ("June 1, 2026") are told apart with semicolons.
		return "; ".join(items[:-1]) + "; and " + items[-1]
	return ", ".join(items[:-1]) + " and " + items[-1]
