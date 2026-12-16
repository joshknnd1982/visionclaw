# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an Excel workbook (.xlsx, .xlsm, .xltx) read from its own XML: its sheets in order, each cell's value and
# formula, the value shown as the cell's number format shows it (a date is a number in the file, and only its format
# says it is a date), merged cells, hidden sheets, rows and columns, named ranges, comments, pictures and charts with
# their data. A sheet is read a row at a time, and no more than model.MAX_CELLS cells of a workbook are kept. A macro is
# never run (docs/PLAN-chatbot.md, Phase 2a). No NVDA imports.

import datetime
import decimal
import re

from . import charts, media, model
from .docx import mainPart, properties
from .model import Address, Block, Cell, Document
from .safezip import Archive, localName

S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
KINDS = (".xlsx", ".xlsm", ".xltx", ".xltm")
# More columns than this in one sheet are not kept.
MAX_COLUMNS = 1000

# Excel's built-in number formats, by id, as its documentation lists them (ECMA-376, Part 1, 18.8.30).
BUILTIN = {
	0: "General", 1: "0", 2: "0.00", 3: "#,##0", 4: "#,##0.00", 9: "0%", 10: "0.00%", 11: "0.00E+00", 12: "# ?/?",
	13: "# ??/??", 14: "mm-dd-yy", 15: "d-mmm-yy", 16: "d-mmm", 17: "mmm-yy", 18: "h:mm AM/PM", 19: "h:mm:ss AM/PM",
	20: "h:mm", 21: "h:mm:ss", 22: "m/d/yy h:mm", 37: "#,##0 ;(#,##0)", 38: "#,##0 ;[Red](#,##0)",
	39: "#,##0.00;(#,##0.00)", 40: "#,##0.00;[Red](#,##0.00)", 45: "mm:ss", 46: "[h]:mm:ss", 47: "mmss.0", 48: "##0.0E+0",
	49: "@",
}
# Ids of the formats of East Asian dates and times, which Excel does not write out.
_ASIAN_DATES = set(range(27, 37)) | set(range(50, 59))
_QUOTED = re.compile(r'"[^"]*"|\\.|_.|\*.')
_BRACKET = re.compile(r"\[(?!h\]|hh\]|m\]|mm\]|s\]|ss\])[^\]]*\]", re.IGNORECASE)
_CURRENCY = re.compile(r"\[\$([^\]-]+)(?:-[^\]]*)?\]")


def kindOfFormat(code, ident=None):
	"""What a number format makes of a number: "date", "time", "datetime", "percent", "scientific", "text" or "number"."""
	if ident in _ASIAN_DATES:
		return "date"
	section = (code or "General").split(";")[0]
	bare = _BRACKET.sub("", _QUOTED.sub("", section)).lower()
	if bare.strip() == "@":
		return "text"
	if "general" in bare:
		return "number"
	hasDate = "y" in bare or "d" in bare
	hasTime = "h" in bare or "s" in bare
	if hasDate and hasTime:
		return "datetime"
	if hasDate or (("m" in bare) and not hasTime and not re.search(r"[0#?]", bare)):
		return "date"
	if hasTime:
		return "time"
	if "%" in bare:
		return "percent"
	if "e+" in bare or "e-" in bare:
		return "scientific"
	return "number"


def toDate(serial, epoch1904=False):
	"""A date and time from Excel's serial number. In the 1900 system Excel counts a 29 February 1900 that never was."""
	if epoch1904:
		base = datetime.datetime(1904, 1, 1)
	elif serial < 60:
		base = datetime.datetime(1899, 12, 31)
	else:
		base = datetime.datetime(1899, 12, 30)
	try:
		return base + datetime.timedelta(days=serial)
	except (OverflowError, ValueError):
		return None


def dateText(moment, kind, code=""):
	"""A date or time as a person says it: December 16, 2026; 14:30."""
	if moment is None:
		return ""
	day = f"{moment:%B} {moment.day}, {moment.year}"
	seconds = "s" in _BRACKET.sub("", _QUOTED.sub("", (code or "").split(";")[0])).lower()
	clock = f"{moment:%H:%M:%S}" if seconds else f"{moment:%H:%M}"
	if kind == "date":
		return day
	if kind == "time":
		return clock
	return f"{day} {clock}"


def fixed(value, decimals, thousands=False):
	"""A number with so many decimals, rounded as Excel and LibreOffice round it: a half goes away from zero (350.5 shows
	as 351), where Python's own formatting would round it to the even number; like them, to 15 significant digits."""
	try:
		quantum = decimal.Decimal(1).scaleb(-decimals)
		rounded = decimal.Decimal(f"{float(value):.15g}").quantize(quantum, rounding=decimal.ROUND_HALF_UP)
	except (decimal.InvalidOperation, ValueError, OverflowError):
		return model.number(value)
	return format(rounded, ",f" if thousands else "f")


def numberText(value, code, kind):
	"""A number as its format shows it, as far as plain code can tell: decimals, thousands, percent, a currency's sign."""
	section = (code or "General").split(";")[0] if value >= 0 or ";" not in (code or "") else code.split(";")[1]
	symbol = ""
	currency = _CURRENCY.search(section)
	if currency:
		symbol = currency.group(1)
	else:
		# A currency's sign is often written in quotes or after a backslash: "$"#,##0.00 or \$#,##0.00.
		for sign in ("$", "€", "£", "¥"):
			if sign in section:
				symbol = sign
				break
	bare = _BRACKET.sub("", _QUOTED.sub("", section))
	if kind == "number" and (not code or "general" in bare.lower()):
		return model.number(value)
	decimals = 0
	point = re.search(r"\.([0#?]+)", bare)
	if point:
		decimals = len(point.group(1))
	thousands = bool(re.search(r"[0#?],[0#?]", bare))
	shown = abs(value) if ";" in (code or "") and value < 0 else value
	if kind == "percent":
		return fixed(shown * 100, decimals, thousands) + "%"
	if kind == "scientific":
		return f"{shown:.{decimals}E}"
	text = fixed(shown, decimals, thousands)
	if ";" in (code or "") and value < 0:
		negative = code.split(";")[1]
		text = f"({text})" if "(" in negative else f"-{text}"
	return f"{symbol}{text}" if symbol else text


_REFS = re.compile(r"(?<![A-Za-z0-9_.])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![A-Za-z0-9_(])")


def shifted(formula, rows, cols):
	"""A shared formula moved as Excel moves it to another cell: relative references shift, $ ones stay; text in
	quotes is left as it is."""
	parts = re.split(r'("[^"]*")', formula)

	def move(match):
		colDollar, letters, rowDollar, digits = match.groups()
		col = model.columnNumber(letters) + (0 if colDollar else cols)
		row = int(digits) + (0 if rowDollar else rows)
		if col < 1 or row < 1:
			return match.group(0)
		return f"{colDollar}{model.column(col)}{rowDollar}{row}"

	return "".join(part if part.startswith('"') else _REFS.sub(move, part) for part in parts)


class _Book:
	def __init__(self, doc, archive, part):
		self.doc = doc
		self.archive = archive
		self.part = part
		self.rels = archive.rels(part)
		self.cells = 0
		self.full = False
		self.strings = self.sharedStrings()
		self.formats = self.styles()
		self.epoch1904 = False

	def sharedStrings(self):
		target = next((target for kind, target, _ext in self.rels.values() if target and kind.endswith("/sharedStrings")), None)
		found = []
		if not target or not self.archive.has(target):
			return found
		for event, node in self.archive.iterxml(target, events=("end",)):
			if localName(node.tag) != "si":
				continue
			direct = node.find(f"{{{S}}}t")
			if direct is not None:
				found.append(direct.text or "")
			else:
				found.append("".join(t.text or "" for r in node.findall(f"{{{S}}}r") for t in r.findall(f"{{{S}}}t")))
			node.clear()
		return found

	def styles(self):
		"""For each cell style's index: (format id, format code)."""
		target = next((target for kind, target, _ext in self.rels.values() if target and kind.endswith("/styles")), None)
		root = self.archive.maybe(target)
		if root is None:
			return []
		codes = dict(BUILTIN)
		formats = root.find(f"{{{S}}}numFmts")
		for node in formats if formats is not None else ():
			ident = node.get("numFmtId", "")
			if ident.isdigit():
				codes[int(ident)] = node.get("formatCode", "")
		found = []
		xfs = root.find(f"{{{S}}}cellXfs")
		for xf in xfs if xfs is not None else ():
			ident = xf.get("numFmtId", "0")
			ident = int(ident) if ident.isdigit() else 0
			found.append((ident, codes.get(ident, "General")))
		return found

	def show(self, raw, style):
		"""(text, value, kind) of a number by its cell's style."""
		ident, code = self.formats[style] if 0 <= style < len(self.formats) else (0, "General")
		kind = kindOfFormat(code, ident)
		try:
			number = float(raw)
		except (TypeError, ValueError):
			return raw or "", raw, "text"
		if kind in ("date", "time", "datetime"):
			moment = toDate(number, self.epoch1904)
			if moment is not None:
				return dateText(moment, kind, code), moment, kind
		if kind == "text":
			return model.number(number), number, "number"
		value = int(number) if number == int(number) and abs(number) < 1e15 else number
		return numberText(number, code, kind), value, "number"

	def sheet(self, name, target, stop):
		"""(rows of text, cells by reference, the rows' numbers, the first column, merges, hidden rows, hidden columns,
		anchors of drawings)."""
		found = {}
		hiddenRows, hiddenCols, merges = set(), set(), []
		masters = {}
		rowNumber, colNumber = 0, 0
		rowHidden = False
		drawing = None
		commentsPart = None
		for event, node in self.archive.iterxml(target):
			tag = localName(node.tag)
			if event == "start":
				if tag == "row":
					number = node.get("r", "")
					rowNumber = int(number) if number.isdigit() else rowNumber + 1
					colNumber = 0
					rowHidden = node.get("hidden") in ("1", "true")
					if rowHidden:
						hiddenRows.add(rowNumber)
				continue
			if tag == "col":
				if node.get("hidden") in ("1", "true"):
					low, high = node.get("min", "0"), node.get("max", "0")
					if low.isdigit() and high.isdigit():
						hiddenCols.update(range(int(low), min(int(high), MAX_COLUMNS) + 1))
			elif tag == "c":
				reference = node.get("r", "")
				place = model.cellOf(reference)
				if place:
					rowNumber, colNumber = place
				else:
					colNumber += 1
				self.cell(node, rowNumber, colNumber, found, masters, rowNumber in hiddenRows or colNumber in hiddenCols)
				node.clear()
			elif tag == "row":
				node.clear()
				if rowNumber % 500 == 0:
					model.check(stop)
			elif tag == "mergeCell":
				merges.append(node.get("ref", ""))
			elif tag == "drawing":
				drawing = node.get(f"{{{R}}}id")
		rels = self.archive.rels(target)
		commentsPart = next((part for kind, part, _ext in rels.values() if part and kind.endswith("/comments")), None)
		return found, merges, hiddenRows, hiddenCols, rels.get(drawing, ("", None, None))[1] if drawing else None, commentsPart

	def cell(self, node, row, col, found, masters, hidden):
		if self.full or col > MAX_COLUMNS:
			return
		kind = node.get("t", "n")
		style = node.get("s", "0")
		style = int(style) if style.isdigit() else 0
		value = node.find(f"{{{S}}}v")
		raw = value.text if value is not None else None
		formula = node.find(f"{{{S}}}f")
		formulaText = ""
		if formula is not None:
			text = formula.text or ""
			if formula.get("t") == "shared":
				index = formula.get("si", "")
				if text:
					masters[index] = (row, col, text)
				elif index in masters:
					baseRow, baseCol, baseText = masters[index]
					text = shifted(baseText, row - baseRow, col - baseCol)
			formulaText = f"={text}" if text else ""
		if kind == "s":
			try:
				shown = self.strings[int(raw)]
			except (TypeError, ValueError, IndexError):
				shown = ""
			made = Cell(shown, shown, "text", formulaText, hidden)
		elif kind == "inlineStr":
			box = node.find(f"{{{S}}}is")
			shown = "".join(t.text or "" for t in box.iter(f"{{{S}}}t")) if box is not None else ""
			made = Cell(shown, shown, "text", formulaText, hidden)
		elif kind == "str":
			made = Cell(raw or "", raw or "", "text", formulaText, hidden)
		elif kind == "b":
			truth = raw in ("1", "true")
			made = Cell("TRUE" if truth else "FALSE", truth, "bool", formulaText, hidden)
		elif kind == "e":
			made = Cell(raw or "", raw or "", "error", formulaText, hidden)
		elif kind == "d":
			made = Cell(raw or "", raw or "", "date", formulaText, hidden)
		elif raw is not None:
			text, number, what = self.show(raw, style)
			made = Cell(text, number, what, formulaText, hidden)
		elif formulaText:
			made = Cell("", None, "empty", formulaText, hidden)
		else:
			return
		if made.text == "" and not made.formula:
			return
		found[(row, col)] = made
		self.cells += 1
		if self.cells >= model.MAX_CELLS:
			self.full = True
			self.doc.warn(f"Only the first {model.MAX_CELLS:,} cells of the workbook were read.")

	def table(self, name, found, merges, hiddenRows, hiddenCols):
		"""A sheet's rows that have something in them, from its first used column to its last."""
		if not found:
			return None
		rows = sorted({row for row, _col in found})
		first = min(col for _row, col in found)
		last = max(col for _row, col in found)
		texts = []
		for row in rows:
			texts.append([found[(row, col)].text if (row, col) in found else "" for col in range(first, last + 1)])
		cells = {model.ref(row, col): cell for (row, col), cell in found.items()}
		span = f"{model.ref(rows[0], first)}:{model.ref(rows[-1], last)}"
		return Block(model.TABLE, f"The sheet {name}, {len(rows)} rows with something in them, columns "
			f"{model.column(first)} to {model.column(last)}", address=Address(sheet=name, cells=span), rows=texts,
			cells=cells, origin=(rows[0], first), rowNumbers=rows, firstColumn=first, merges=[one for one in merges if one] or None,
			hiddenRows=sorted(hiddenRows) or None, hiddenColumns=sorted(hiddenCols) or None, headerRows=1)

	def drawing(self, name, part):
		"""The pictures, charts and text boxes of a sheet's drawing, each at the cell it is anchored to."""
		if not part or not self.archive.has(part):
			return
		rels = self.archive.rels(part)
		root = self.archive.xml(part)
		for anchor in root:
			if localName(anchor.tag) not in ("twoCellAnchor", "oneCellAnchor", "absoluteAnchor"):
				continue
			start = anchor.find(f"{{{XDR}}}from")
			cell = None
			if start is not None:
				col, row = start.find(f"{{{XDR}}}col"), start.find(f"{{{XDR}}}row")
				if col is not None and row is not None and (col.text or "").isdigit() and (row.text or "").isdigit():
					cell = model.ref(int(row.text) + 1, int(col.text) + 1)
			where = Address(sheet=name, cells=cell)
			for node in anchor:
				kind = localName(node.tag)
				props = next((child for child in node.iter() if localName(child.tag) == "cNvPr"), None)
				alt = ((props.get("descr") or props.get("title") or "") if props is not None else "").strip()
				if kind == "pic":
					self.doc.add(Block(model.PICTURE, alt, address=where, picture={"name": props.get("name", "") if props is not None else "",
						"part": media.blipPart(node, rels)}))
				elif kind == "graphicFrame":
					ref = next(iter(node.iter(f"{{{C}}}chart")), None)
					target = rels.get(ref.get(f"{{{R}}}id") if ref is not None else "", ("", None, None))[1]
					found = model.Chart()
					if target and self.archive.has(target):
						try:
							found = charts.ooxml(self.archive.xml(target))
						except model.DocumentError:
							self.doc.warn("A chart in it could not be read.")
					if alt and not found.title:
						found.title = alt
					self.doc.add(Block(model.CHART, found.summary(), address=where, chart=found, alt=alt or None))
				elif kind == "sp":
					text = " ".join(" ".join(t.text or "" for t in node.iter(f"{{{A}}}t")).split())
					if text:
						self.doc.add(Block(model.NOTE, text, address=where, role="textbox"))
				elif kind == "grpSp":
					for picture in node.iter(f"{{{XDR}}}pic"):
						inner = next((child for child in picture.iter() if localName(child.tag) == "cNvPr"), None)
						self.doc.add(Block(model.PICTURE, ((inner.get("descr") or "") if inner is not None else "").strip(), address=where,
							picture={"name": inner.get("name", "") if inner is not None else "", "part": media.blipPart(picture, rels)}))

	def comments(self, name, part):
		root = self.archive.maybe(part)
		if root is None:
			return
		authors = [node.text or "" for node in root.iter(f"{{{S}}}author")]
		for comment in root.iter(f"{{{S}}}comment"):
			text = " ".join("".join(t.text or "" for t in comment.iter(f"{{{S}}}t")).split())
			if not text:
				continue
			author = comment.get("authorId", "")
			who = authors[int(author)] if author.isdigit() and int(author) < len(authors) else ""
			self.doc.add(Block(model.COMMENT, text, address=Address(sheet=name, cells=comment.get("ref", "")), author=who or None))


def read(path, name, stop=None):
	doc = Document(path, "xlsx", "")
	with Archive(path, name, "Excel") as archive:
		part = mainPart(archive, "xl/workbook.xml")
		root = archive.xml(part)
		book = _Book(doc, archive, part)
		props = root.find(f"{{{S}}}workbookPr")
		book.epoch1904 = props is not None and props.get("date1904") in ("1", "true")
		sheets = []
		listed = root.find(f"{{{S}}}sheets")
		for node in listed if listed is not None else ():
			kind, target, _ext = book.rels.get(node.get(f"{{{R}}}id"), ("", None, None))
			sheets.append((node.get("name", ""), node.get("state", "visible"), kind, target))
		names = []
		defined = root.find(f"{{{S}}}definedNames")
		for node in defined if defined is not None else ():
			label = node.get("name", "")
			if label.startswith("_xlnm.") or node.get("hidden") in ("1", "true"):
				continue
			names.append((label, (node.text or "").strip()))
		info = []
		for name_, state, kind, target in sheets:
			model.check(stop)
			hidden = state in ("hidden", "veryHidden")
			if not target or not archive.has(target):
				continue
			if kind.endswith("/chartsheet"):
				rels = archive.rels(target)
				drawing = next((part for rkind, part, _ext in rels.values() if part and rkind.endswith("/drawing")), None)
				book.drawing(name_, drawing)
				info.append((name_, hidden, 0, "chart"))
				continue
			found, merges, hiddenRows, hiddenCols, drawing, comments = book.sheet(name_, target, stop)
			block = book.table(name_, found, merges, hiddenRows, hiddenCols)
			if block is not None:
				block.extra["hiddenSheet"] = hidden or None
				doc.add(block)
			book.drawing(name_, drawing)
			book.comments(name_, comments)
			info.append((name_, hidden, len(block.rows) if block is not None else 0, "sheet"))
			if hiddenRows or hiddenCols:
				doc.warn(f"The sheet {name_} has hidden rows or columns; their cells were read and are marked as hidden.")
		properties(archive, doc)
	hiddenSheets = [label for label, hidden, _rows, _kind in info if hidden]
	if hiddenSheets:
		doc.warn(("The sheet " if len(hiddenSheets) == 1 else "The sheets ") + ", ".join(hiddenSheets)
			+ (" is" if len(hiddenSheets) == 1 else " are") + " hidden in the workbook; read and marked as hidden.")
	doc.info["sheets"] = info
	doc.info["names"] = names
	doc.title = doc.title or name
	return doc
