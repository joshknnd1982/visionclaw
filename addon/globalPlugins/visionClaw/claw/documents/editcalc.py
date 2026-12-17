# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a LibreOffice Calc spreadsheet (.ods) edited in the bytes of content.xml (Phase 7b of docs/PLAN-chatbot.md).
# A sheet says that a row or a cell repeats (table:number-rows-repeated, table:number-columns-repeated): the one that
# changes is taken out of its run, and the rest of the run is kept as it was, before and after it (ODF 1.3, part 3, 9.1.3
# and 9.1.4). A number is written with office:value-type and office:value, text as a text:p, a formula as table:formula in
# OpenFormula (of:=SUM([.B3:.B6]); ODF 1.3, part 4) with no stored value; every formula that reads a changed cell loses
# its stored value, so that LibreOffice works it out again. A covered cell (inside merged cells) is refused, and so is a
# change inside a run of rows that repeats a formula. No NVDA imports.

import re

from . import edit, model, odf, write, xmlspans
from .edit import Refused, said
from .editbase import DDE, PackageEngine, dependents, formulaNote, parseRef, ranges
from .editodf import odfText
from .editsheet import balanced, numberText

OFFICE, TEXT, TABLE = odf.OFFICE, odf.TEXT, odf.TABLE
CALCEXT = "urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"
_VALUES = ("value-type", "value", "date-value", "time-value", "boolean-value", "string-value", "currency")
_REF = re.compile(r"(?<![\w.$'!\]\[])((?:'(?:[^']|'')+'|[A-Za-z_][\w.]*)!)?(\$?[A-Za-z]{1,3}\$?\d{1,7}(?::\$?[A-Za-z]{1,3}\$?\d{1,7})?|\$?[A-Za-z]{1,3}:\$?[A-Za-z]{1,3})(?![\w(!])")
_STRING = re.compile(r'"(?:[^"]|"")*"')


def openFormula(formula):
	"""A formula as a person writes it (=SUM(B3:B6)*2) in OpenFormula, as LibreOffice keeps it (of:=SUM([.B3:.B6])*2): a
	reference in brackets with a dot before the cell and $ before a sheet, and a semicolon between a function's values."""
	out, at = [], 0
	for match in _STRING.finditer(formula):
		out.append(_converted(formula[at:match.start()]))
		out.append(match.group(0))
		at = match.end()
	out.append(_converted(formula[at:]))
	return "of:=" + "".join(out)


def _converted(text):
	def bracket(match):
		owner, body = match.group(1), match.group(2)
		sheet = ""
		if owner:
			name = owner[:-1]
			sheet = "$" + (name if name.startswith("'") else (name if re.match(r"^[A-Za-z_][\w]*$", name) else "'" + name + "'"))
		first, _colon, second = body.partition(":")
		inside = f"{sheet}.{first}" + (f":.{second}" if second else "")
		return f"[{inside}]"

	text = _REF.sub(bracket, text)
	text = re.sub(r"\b(TRUE|FALSE)\b(?!\s*\()", r"\1()", text)
	return text.replace(",", ";")


class _Run:
	"""A run of rows or cells: where it begins, how many it is, and its element."""

	__slots__ = ("start", "count", "node")

	def __init__(self, start, count, node):
		self.start, self.count, self.node = start, count, node


class _Sheet:
	def __init__(self, name, node):
		self.name, self.node = name, node
		self.rows = []


def _repeat(node, name):
	value = node.get(TABLE, name, "1")
	return int(value) if value.isdigit() and int(value) > 0 else 1


class Calc(PackageEngine):
	kindName = "a LibreOffice Calc spreadsheet"

	def __init__(self, ed):
		super().__init__(ed)
		self.name = "content.xml"
		self.doc = self.part(self.name)
		body = next(iter(self.doc.root.iter(OFFICE, "spreadsheet")), None)
		if body is None:
			raise Refused(said(f"{ed.name} has no sheets"))
		self.sheetList = []
		for node in body.children:
			if node.uri == TABLE and node.local == "table":
				sheet = _Sheet(node.get(TABLE, "name", ""), node)
				self.rowsOf(node, sheet, [1])
				self.sheetList.append(sheet)
		ed.sheets = [sheet.name for sheet in self.sheetList]
		shown = edit._sheetsOf(ed.doc)
		for sheet in self.sheetList:
			for ref, (text, formula, _value) in shown.get(sheet.name, {}).items():
				self.units.append(edit.Unit(edit.CELL, text, sheet=sheet.name, ref=ref, part=self.name, formula=formula))

	def rowsOf(self, container, sheet, counter):
		for child in container.children:
			if child.uri != TABLE:
				continue
			if child.local == "table-row":
				count = _repeat(child, "number-rows-repeated")
				sheet.rows.append(_Run(counter[0], count, child))
				counter[0] += count
			elif child.local in ("table-header-rows", "table-rows", "table-row-group"):
				self.rowsOf(child, sheet, counter)

	@staticmethod
	def cellsOf(row):
		found, at = [], 1
		for child in row.children:
			if child.uri == TABLE and child.local in ("table-cell", "covered-table-cell"):
				count = _repeat(child, "number-columns-repeated")
				found.append(_Run(at, count, child))
				at += count
		return found

	def sheetOf(self, name):
		name = self.ed.sheetNamed(name)
		return next(sheet for sheet in self.sheetList if sheet.name == name)

	def q(self, local, uri=TABLE):
		prefix = self.doc.prefix(uri)
		return f"{prefix}:{local}" if prefix else local

	# --- Formulas ---

	def formulas(self):
		found = {}
		for sheet in self.sheetList:
			for run in sheet.rows:
				for cell in self.cellsOf(run.node):
					formula = cell.node.get(TABLE, "formula")
					if not formula:
						continue
					read = ranges(odf.formula(formula).lstrip("="), sheet.name) if run.count == 1 and cell.count == 1 else None
					for row in range(run.start, run.start + min(run.count, 50)):
						for column in range(cell.start, cell.start + min(cell.count, 50)):
							found[(sheet.name, row, column)] = read
		return found

	# --- A cell's bytes ---

	def withAttrs(self, tag, attrs):
		for uri, local, value in attrs:
			qname = self.q(local, uri)
			tag = xmlspans.setAttr(tag, qname, value) if value is not None else xmlspans.removeAttr(tag, qname)
		return tag

	def bare(self, node):
		"""A cell's start tag without its value, its formula and its repeat, ready for a new value."""
		tag = self.doc.data[node.start:node.startEnd]
		if tag.endswith(b"/>"):
			tag = tag[:-2].rstrip() + b">"
		attrs = [(OFFICE, local, None) for local in _VALUES] + [(TABLE, "formula", None), (TABLE, "number-columns-repeated", None)]
		tag = self.withAttrs(tag, attrs)
		if CALCEXT in self.doc.prefixes:
			tag = xmlspans.removeAttr(tag, self.q("value-type", CALCEXT))
		return tag

	def kept(self, node):
		"""What a cell holds besides its text: a comment, kept as it is."""
		return b"".join(self.doc.data[child.start:child.endEnd] for child in node.children
			if child.uri == OFFICE and child.local == "annotation")

	def cellBytes(self, node, value):
		cell = self.q("table-cell")
		tag = self.bare(node) if node is not None else f"<{cell}>".encode()
		p = self.q("p", TEXT)
		keep = self.kept(node) if node is not None else b""
		if value.startswith("="):
			formula = value[1:].strip()
			if not formula or not balanced(formula):
				raise Refused(said(f"The formula {value} is not whole: its brackets or quotation marks do not pair up"))
			if DDE.search(formula):
				raise Refused(said("VisionClaw does not write a formula that starts another program"))
			tag = self.withAttrs(tag, [(TABLE, "formula", openFormula(formula))])
			return tag + keep + f"</{cell}>".encode(), ("formula", "=" + formula)
		number = write.numberOf(value.strip()) if value.strip() else None
		if number is not None:
			kind = "percentage" if number.percent else "float"
			tag = self.withAttrs(tag, [(OFFICE, "value-type", kind), (OFFICE, "value", numberText(number.value))])
			if CALCEXT in self.doc.prefixes:
				tag = xmlspans.setAttr(tag, self.q("value-type", CALCEXT), kind)
			text = xmlspans.escape(value.strip())
			return tag + keep + f"<{p}>{text}</{p}>".encode("utf-8") + f"</{cell}>".encode(), ("number", number.value)
		tag = self.withAttrs(tag, [(OFFICE, "value-type", "string")])
		if CALCEXT in self.doc.prefixes:
			tag = xmlspans.setAttr(tag, self.q("value-type", CALCEXT), "string")
		inner = odfText(self.doc.prefix(TEXT), value)
		return tag + keep + f"<{p}>".encode() + inner + f"</{p}>".encode() + f"</{cell}>".encode(), ("text", value)

	def copyWith(self, node, local, count):
		"""An element's bytes with its repeat set to count (taken away for one)."""
		raw = self.doc.data[node.start:node.endEnd]
		tag = self.doc.data[node.start:node.startEnd]
		qname = self.q(local)
		new = xmlspans.setAttr(tag, qname, str(count)) if count > 1 else xmlspans.removeAttr(tag, qname)
		return new + raw[len(tag):]

	def emptyCells(self, count):
		cell = self.q("table-cell")
		if count <= 0:
			return b""
		if count == 1:
			return f"<{cell}/>".encode()
		return f'<{cell} {self.q("number-columns-repeated")}="{count}"/>'.encode()

	def rowCells(self, row, targets, change, sheet, rowNumber):
		"""The cells of a row with the target columns set: {column: value}. Returns (bytes of the cells, {ref: expect})."""
		out, expects, at = [], {}, 1
		runs = self.cellsOf(row) if row is not None else []
		left = dict(targets)
		for run in runs:
			inside = sorted(column for column in left if run.start <= column < run.start + run.count)
			if not inside:
				out.append(self.doc.data[run.node.start:run.node.endEnd])
				at = run.start + run.count
				continue
			if run.node.local == "covered-table-cell":
				raise Refused(said(f"{model.ref(rowNumber, inside[0])} is inside merged cells; only their first cell holds "
					"their value"))
			if run.node.get(TABLE, "formula") and run.count > 1:
				raise Refused(said(f"{model.ref(rowNumber, inside[0])} is one of {run.count} cells side by side that repeat a "
					"formula, which VisionClaw does not split"))
			cursor = run.start
			for column in inside:
				if column > cursor:
					out.append(self.copyWith(run.node, "number-columns-repeated", column - cursor))
				new, expect = self.cellBytes(run.node, left.pop(column))
				out.append(new)
				expects[model.ref(rowNumber, column)] = expect
				cursor = column + 1
			end = run.start + run.count
			if end > cursor:
				out.append(self.copyWith(run.node, "number-columns-repeated", end - cursor))
			at = end
		for column in sorted(left):
			if column > at:
				out.append(self.emptyCells(column - at))
			new, expect = self.cellBytes(None, left[column])
			out.append(new)
			expects[model.ref(rowNumber, column)] = expect
			at = column + 1
		return b"".join(out), expects

	def setRow(self, sheet, rowNumber, targets, change):
		return self.setRows(sheet, {rowNumber: targets}, change)

	def setRows(self, sheet, byRow, change):
		"""Set cells of rows, {row: {column: value}}, splitting each run of rows they are in once. Returns {ref: expect}."""
		expects = {}
		rowName = self.q("table-row")
		runs = {}
		beyond = {}
		for rowNumber in sorted(byRow):
			run = next((one for one in sheet.rows if one.start <= rowNumber < one.start + one.count), None)
			if run is None:
				beyond[rowNumber] = byRow[rowNumber]
			else:
				runs.setdefault(id(run), (run, []))[1].append(rowNumber)
		for run, numbers in runs.values():
			node = run.node
			if run.count > 1 and any(cell.node.get(TABLE, "formula") for cell in self.cellsOf(node)):
				raise Refused(said(f"Row {numbers[0]} is one of {run.count} rows that repeat a formula, which VisionClaw does "
					"not split"))
			tag = self.doc.data[node.start:node.startEnd]
			if tag.endswith(b"/>"):
				tag = tag[:-2].rstrip() + b">"
			out, cursor = [], run.start
			for rowNumber in numbers:
				if rowNumber > cursor:
					out.append(self.copyWith(node, "number-rows-repeated", rowNumber - cursor))
				cells, found = self.rowCells(node, byRow[rowNumber], change, sheet, rowNumber)
				expects.update(found)
				out.append(xmlspans.removeAttr(tag, self.q("number-rows-repeated")) + cells + f"</{rowName}>".encode())
				cursor = rowNumber + 1
			end = run.start + run.count
			if end > cursor:
				out.append(self.copyWith(node, "number-rows-repeated", end - cursor))
			change.add(self.name, node.start, node.endEnd, b"".join(out))
		if beyond:
			last = sheet.rows[-1] if sheet.rows else None
			cursor = (last.start + last.count) if last is not None else 1
			out = []
			for rowNumber in sorted(beyond):
				gap = rowNumber - cursor
				if gap > 1:
					out.append(f'<{rowName} {self.q("number-rows-repeated")}="{gap}">'.encode() + self.emptyCells(1) + f"</{rowName}>".encode())
				elif gap == 1:
					out.append(f"<{rowName}>".encode() + self.emptyCells(1) + f"</{rowName}>".encode())
				cells, found = self.rowCells(None, beyond[rowNumber], change, sheet, rowNumber)
				expects.update(found)
				out.append(f"<{rowName}>".encode() + cells + f"</{rowName}>".encode())
				cursor = rowNumber + 1
			at = last.node.endEnd if last is not None else sheet.node.end
			change.add(self.name, at, at, b"".join(out))
		return expects

	def clearStored(self, sheet, rowNumber, column, change):
		run = next((one for one in sheet.rows if one.start <= rowNumber < one.start + one.count), None)
		if run is None:
			return
		cell = next((one for one in self.cellsOf(run.node) if one.start <= column < one.start + one.count), None)
		if cell is None or not cell.node.get(TABLE, "formula"):
			return
		node = cell.node
		tag = self.doc.data[node.start:node.startEnd]
		attrs = [(OFFICE, local, None) for local in _VALUES]
		new = self.withAttrs(tag, attrs)
		if CALCEXT in self.doc.prefixes:
			new = xmlspans.removeAttr(new, self.q("value-type", CALCEXT))
		change.add(self.name, node.start, node.startEnd, new)
		for child in node.children:
			if child.uri == TEXT and child.local in ("p", "h"):
				change.add(self.name, child.start, child.endEnd, b"")

	def outOfDate(self, sheet, cells, change, formula=False):
		formulas = self.formulas()
		found = dependents(formulas, [(sheet.name, row, column) for row, column in cells])
		found -= {(sheet.name, row, column) for row, column in cells}
		cleared = set()
		for name, row, column in sorted(found):
			key = (name, row, column)
			if key in cleared:
				continue
			cleared.add(key)
			self.clearStored(self.sheetOf(name), row, column, change)
			change.expect.cleared.setdefault(name, set()).add(model.ref(row, column))
		if found:
			change.note(formulaNote(formulas, found, "when LibreOffice opens it"))
		elif formula:
			change.note("The formula will be worked out when LibreOffice opens it.")

	# --- Operations ---

	def do_cell(self, op, change):
		sheet = self.sheetOf(op.sheet)
		where = parseRef(op.ref)
		if where is None:
			raise Refused(said(f"{op.ref} is no cell. A cell is named by its column's letters and its row's number, as B3"))
		before = self.ed.cell(sheet.name, op.ref)
		expects = self.setRow(sheet, where[0], {where[1]: op.value}, change)
		change.expect.cells.setdefault(sheet.name, {}).update(expects)
		formula = expects[model.ref(*where)][0] == "formula"
		self.outOfDate(sheet, [where], change, formula)
		shownBefore = before.text if before is not None else ""
		if before is not None and before.extra.get("formula"):
			shownBefore = f"{before.text} (the formula {before.extra['formula']})" if before.text else f"the formula {before.extra['formula']}"
		change.show(f"{'the sheet ' + sheet.name + ', ' if len(self.sheetList) > 1 else ''}cell {model.ref(*where)}",
			shownBefore or "empty", op.value)

	def do_row(self, op, change):
		sheet = self.sheetOf(op.sheet)
		values = list(op.values)
		while values and not values[-1].strip():
			values.pop()
		if not values:
			raise Refused(said("Say what goes in the new row"))
		used = [parseRef(unit.ref)[0] for unit in self.units if unit.kind == edit.CELL and unit.sheet == sheet.name]
		row = max(used or [0]) + 1
		targets = {column: value for column, value in enumerate(values, 1) if value.strip()}
		expects = self.setRow(sheet, row, targets, change)
		change.expect.cells.setdefault(sheet.name, {}).update(expects)
		self.outOfDate(sheet, [(row, column) for column in targets], change)
		change.show(f"a new row {row}{' of the sheet ' + sheet.name if len(self.sheetList) > 1 else ''}", "", ", ".join(values))

	def do_replace(self, op, change):
		units = [unit for unit in op.units if unit.kind == edit.CELL]
		if not units or len(units) != len(op.units):
			raise Refused(said("In a spreadsheet VisionClaw replaces words in cells only"))
		byRow = {}
		for unit in units:
			if unit.extra.get("formula"):
				if len(units) == 1:
					raise Refused(said(f"{unit.ref} holds a formula. Say what to set the cell to instead"))
				continue
			where = parseRef(unit.ref)
			sheet = self.sheetOf(unit.sheet)
			run = next((one for one in sheet.rows if one.start <= where[0] < one.start + one.count), None)
			cell = next((one for one in self.cellsOf(run.node) if one.start <= where[1] < one.start + one.count), None) if run else None
			if cell is None or cell.node.get(OFFICE, "value-type", "string") != "string":
				if len(units) == 1:
					raise Refused(said(f"{unit.ref} holds a number or a date, not words. Say what to set the cell to instead"))
				continue
			new = edit.replaced(unit.text, op.old, op.new)
			if new != unit.text:
				byRow.setdefault((sheet.name, where[0]), {})[where[1]] = (new, unit)
		if not byRow:
			raise Refused(said(f'"{op.old}" was not found in a cell of words in {self.ed.name}'))
		bySheet = {}
		for (name, row), columns in byRow.items():
			bySheet.setdefault(name, {})[row] = columns
		for name, rows in bySheet.items():
			sheet = self.sheetOf(name)
			expects = self.setRows(sheet, {row: {column: new for column, (new, _unit) in columns.items()}
				for row, columns in rows.items()}, change)
			change.expect.cells.setdefault(name, {}).update(expects)
			for row, columns in sorted(rows.items()):
				for column, (new, unit) in sorted(columns.items()):
					change.show(f"{'the sheet ' + name + ', ' if len(self.sheetList) > 1 else ''}cell {unit.ref}", unit.text, new)
			self.outOfDate(sheet, [(row, column) for row, columns in rows.items() for column in columns], change)
		change.places = len(change.shown)
