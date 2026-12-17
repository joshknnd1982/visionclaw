# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an Excel workbook (.xlsx) edited in the bytes of one worksheet, and of workbook.xml, calcChain.xml or a
# drawing only where the change needs it (Phase 7b of docs/PLAN-chatbot.md). A cell's text is written in the cell itself
# (t="inlineStr"), so the shared strings are never rewritten; a number as a number, in the cell's own style; a formula with
# no stored value. Every formula that reads a changed cell, directly or through another formula, has its stored value taken
# out, and the workbook says to work everything out again when it is opened (calcPr fullCalcOnLoad, ECMA-376 part 1,
# 18.2.2). A formula VisionClaw cannot follow (a name, INDIRECT, OFFSET and the like) counts as reading every cell. What
# would be wrong is refused: a cell inside merged cells that is not their first, a cell whose formula other cells share, a
# table's heading, a formula that starts another program (DDE). No NVDA imports.

import re

from . import edit, model, write, xmlspans
from .edit import Refused, said
from .editbase import DDE, PackageEngine, dependents, formulaNote, parseRef, ranges

S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
# Excel's own number formats by their ids (ECMA-376 part 1, 18.8.30), for a typed number's format.
_BUILT_IN = {"0": 1, "0.00": 2, "#,##0": 3, "#,##0.00": 4, "0%": 9, "0.00%": 10}
MAX_FORMULAS = 50000


def _refText(row, column):
	return model.ref(row, column)


def shifted(formula, rows, columns):
	"""A shared formula as it stands in another cell: its relative references moved by rows and columns."""

	def move(match):
		dollarColumn, letters, dollarRow, digits = match.groups()
		column = model.columnNumber(letters.upper()) + (0 if dollarColumn else columns)
		row = int(digits) + (0 if dollarRow else rows)
		if column < 1 or row < 1:
			return match.group(0)
		return f"{dollarColumn}{model.column(column)}{dollarRow}{row}"

	return re.sub(r"(?<![\w$'!])(\$?)([A-Za-z]{1,3})(\$?)(\d{1,7})(?![\w(])", move, formula)


def balanced(formula):
	depth, quoted = 0, False
	for char in formula:
		if char == '"':
			quoted = not quoted
		elif not quoted and char == "(":
			depth += 1
		elif not quoted and char == ")":
			depth -= 1
			if depth < 0:
				return False
	return depth == 0 and not quoted


def numberText(value):
	if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
		value = int(value)
	return str(value) if isinstance(value, int) else repr(value)


class _Sheet:
	def __init__(self, name, part, node):
		self.name, self.part, self.node = name, part, node
		self.cells = {}
		self.rows = {}
		self.merged = []
		self.tables = []


class Excel(PackageEngine):
	kindName = "an Excel workbook"

	def __init__(self, ed):
		super().__init__(ed)
		self.main = self.mainPart("xl/workbook.xml")
		self.book = self.part(self.main)
		rels = self.rels(self.main)
		sheetsNode = self.book.root.find(S, "sheets")
		self.sheetList = []
		for node in sheetsNode.children if sheetsNode is not None else ():
			if node.uri != S or node.local != "sheet":
				continue
			target = rels.get(node.get(R, "id"), ("", None, None))[1]
			if target and self.package.has(target):
				self.sheetList.append(_Sheet(node.get("", "name", ""), target, node))
		ed.sheets = [sheet.name for sheet in self.sheetList]
		self.stylesName = self.relOf(self.main, "styles")
		self.calcChain = self.relOf(self.main, "calcChain")
		shown = edit._sheetsOf(ed.doc)
		for sheet in self.sheetList:
			self.readSheet(sheet, shown.get(sheet.name, {}))

	# --- The places ---

	def readSheet(self, sheet, shown):
		part = self.part(sheet.part)
		data = part.root.find(S, "sheetData")
		sheet.data = data
		for row in data.children if data is not None else ():
			if row.uri != S or row.local != "row":
				continue
			number = row.get("", "r")
			if not (number or "").isdigit():
				raise Refused(said(f"A row of the sheet {sheet.name} has no number, so VisionClaw cannot be sure where a "
					"cell is"))
			sheet.rows[int(number)] = row
			for cell in row.children:
				if cell.uri == S and cell.local == "c":
					where = parseRef(cell.get("", "r", ""))
					if where is None:
						raise Refused(said(f"A cell of the sheet {sheet.name} has no reference, so VisionClaw cannot be sure "
							"where a cell is"))
					sheet.cells[where] = cell
		merges = part.root.find(S, "mergeCells")
		for merge in merges.children if merges is not None else ():
			first, _colon, last = (merge.get("", "ref", "") or "").partition(":")
			a, b = parseRef(first), parseRef(last or first)
			if a and b:
				sheet.merged.append((a, b))
		for kind, target, external in self.rels(sheet.part).values():
			if external:
				continue
			if kind.endswith("/table") and self.package.has(target):
				root = self.part(target).root
				first, _colon, last = (root.get("", "ref", "") or "").partition(":")
				a, b = parseRef(first), parseRef(last or first)
				headers = root.get("", "headerRowCount", "1")
				if a and b:
					sheet.tables.append((a, b, int(headers) if headers.isdigit() else 1, root.get("", "displayName", "")))
			elif kind.endswith("/drawing") and self.package.has(target):
				self.drawing(sheet, target)
		for ref, (text, formula, _value) in shown.items():
			where = parseRef(ref)
			self.units.append(edit.Unit(edit.CELL, text, sheet=sheet.name, ref=ref, part=sheet.part,
				node=sheet.cells.get(where), formula=formula))

	def drawing(self, sheet, name):
		part = self.part(name)
		for props in part.root.iter(XDR, "cNvPr"):
			holder = props.parent.parent if props.parent is not None else None
			if holder is None or holder.local != "pic":
				continue
			alt = (props.get("", "descr") or props.get("", "title") or "").strip()
			self.units.append(edit.Unit(edit.PICTURE, alt, sheet=sheet.name, part=name, node=props))

	def sheetOf(self, name):
		name = self.ed.sheetNamed(name)
		return next(sheet for sheet in self.sheetList if sheet.name == name)

	# --- Formulas ---

	def formulas(self):
		"""{(sheet, row, column): what it reads} of every formula of the workbook."""
		found, masters = {}, {}
		for sheet in self.sheetList:
			part = self.part(sheet.part)
			for where, cell in sheet.cells.items():
				f = cell.find(S, "f")
				if f is None:
					continue
				text = xmlspans.unescape(part.data[f.startEnd:f.end])[0] if not f.empty else ""
				if f.get("", "t") == "shared" and text:
					masters[(sheet.name, f.get("", "si"))] = (where, text)
			for where, cell in sheet.cells.items():
				f = cell.find(S, "f")
				if f is None:
					continue
				kind = f.get("", "t", "normal")
				text = xmlspans.unescape(part.data[f.startEnd:f.end])[0] if not f.empty else ""
				if kind == "dataTable":
					found[(sheet.name, *where)] = None
					continue
				if kind == "shared" and not text:
					master = masters.get((sheet.name, f.get("", "si")))
					if master is None:
						found[(sheet.name, *where)] = None
						continue
					(row, column), text = master
					text = shifted(text, where[0] - row, where[1] - column)
				found[(sheet.name, *where)] = ranges(text, sheet.name)
				if len(found) > MAX_FORMULAS:
					raise Refused(said(f"{self.ed.name} has more than {MAX_FORMULAS:,} formulas, more than VisionClaw follows "
						"when it changes a cell"))
		return found

	# --- Writing a cell ---

	def q(self, sheet, local):
		prefix = self.part(sheet.part).prefix(S)
		return f"{prefix}:{local}" if prefix else local

	def styleFor(self, code):
		"""The index of a cell format in the workbook that shows numbers in this format, or None."""
		if not self.stylesName or not self.package.has(self.stylesName):
			return None
		root = self.part(self.stylesName).root
		ident = _BUILT_IN.get(code)
		if ident is None:
			formats = root.find(S, "numFmts")
			for node in formats.children if formats is not None else ():
				if node.get("", "formatCode") == code and (node.get("", "numFmtId") or "").isdigit():
					ident = int(node.get("", "numFmtId"))
					break
		if ident is None:
			return None
		xfs = root.find(S, "cellXfs")
		for index, xf in enumerate(child for child in (xfs.children if xfs is not None else ()) if child.local == "xf"):
			if xf.get("", "numFmtId") == str(ident):
				return index
		return None

	def cellBytes(self, sheet, ref, old, value, change):
		"""The new bytes of a cell, and how the reader must read it: ("number" | "text" | "formula", value)."""
		part = self.part(sheet.part)
		c, v, f, is_, t = (self.q(sheet, name) for name in ("c", "v", "f", "is", "t"))
		tag = part.data[old.start:old.startEnd] if old is not None else f'<{c} r="{ref}">'.encode()
		if tag.endswith(b"/>"):
			tag = tag[:-2].rstrip() + b">"
		tag = xmlspans.removeAttr(xmlspans.removeAttr(tag, "t"), "cm")
		if value.startswith("="):
			formula = value[1:].strip()
			if not formula or not balanced(formula):
				raise Refused(said(f"The formula {value} is not whole: its brackets or quotation marks do not pair up"))
			if DDE.search(formula):
				raise Refused(said("VisionClaw does not write a formula that starts another program"))
			inner = f"<{f}>{xmlspans.escape(formula)}</{f}>"
			expect = ("formula", "=" + formula)
		else:
			number = write.numberOf(value.strip())
			if number is not None and value.strip():
				inner = f"<{v}>{numberText(number.value)}</{v}>"
				if number.code != "General" and (old is None or old.get("", "s") is None):
					style = self.styleFor(number.code)
					if style is not None:
						tag = xmlspans.setAttr(tag, "s", str(style))
					else:
						change.note(f"It was written as the number {numberText(number.value)}: the workbook has no cell "
							f"format for {value.strip()}.")
				expect = ("number", number.value)
			else:
				preserve = ' xml:space="preserve"' if value != value.strip() else ""
				tag = xmlspans.setAttr(tag, "t", "inlineStr")
				inner = f"<{is_}><{t}{preserve}>{xmlspans.escape(value)}</{t}></{is_}>"
				expect = ("text", value)
		return tag + inner.encode("utf-8") + f"</{c}>".encode(), expect

	def refuseCell(self, sheet, row, column):
		ref = _refText(row, column)
		for (r1, c1), (r2, c2) in sheet.merged:
			if r1 <= row <= r2 and c1 <= column <= c2 and (row, column) != (r1, c1):
				raise Refused(said(f"{ref} is inside merged cells ({_refText(r1, c1)} to {_refText(r2, c2)}); only "
					f"{_refText(r1, c1)} holds their value"))
		for (r1, c1), (r2, c2), headers, name in sheet.tables:
			if r1 <= row < r1 + headers and c1 <= column <= c2:
				raise Refused(said(f"{ref} is a heading of the table {name or 'there'}, which Excel keeps in the table's own "
					"settings too; change it in Excel"))
		cell = sheet.cells.get((row, column))
		f = cell.find(S, "f") if cell is not None else None
		if f is not None and f.get("", "t") == "shared" and f.get("", "ref"):
			first, _colon, last = f.get("", "ref").partition(":")
			if last and first != last:
				raise Refused(said(f"Other cells share the formula of {ref}, so changing it would change them too. Change the "
					"cells that share it, or change it in Excel"))
		if f is not None and f.get("", "t") == "array" and (f.get("", "ref") or ref).partition(":")[2]:
			raise Refused(said(f"{ref} holds an array formula over several cells, which VisionClaw does not change"))

	def place(self, sheet, row, column, new, change):
		"""Put a cell's bytes where it goes: in place of the old one, in its row in order, or in a new row in order."""
		part = self.part(sheet.part)
		old = sheet.cells.get((row, column))
		if old is not None:
			change.add(sheet.part, old.start, old.endEnd, new)
			return
		rowNode = sheet.rows.get(row)
		rowName, sheetData = self.q(sheet, "row"), self.q(sheet, "sheetData")
		if rowNode is not None:
			later = [cell for cell in rowNode.children if cell.local == "c" and parseRef(cell.get("", "r", "")) and
				parseRef(cell.get("", "r", ""))[1] > column]
			if later:
				change.add(sheet.part, later[0].start, later[0].start, new)
			elif rowNode.empty:
				tag = part.data[rowNode.start:rowNode.startEnd]
				change.add(sheet.part, rowNode.start, rowNode.endEnd, tag[:-2].rstrip() + b">" + new + f"</{rowName}>".encode())
			else:
				change.add(sheet.part, rowNode.end, rowNode.end, new)
			spans = rowNode.get("", "spans")
			if spans and ":" in spans:
				low, _colon, high = spans.partition(":")
				if low.isdigit() and high.isdigit() and not int(low) <= column <= int(high):
					tag = part.data[rowNode.start:rowNode.startEnd]
					fixed = xmlspans.setAttr(tag, "spans", f"{min(int(low), column)}:{max(int(high), column)}")
					if rowNode.empty:
						raise Refused(said("That row is written in a way VisionClaw does not change"))
					change.add(sheet.part, rowNode.start, rowNode.startEnd, fixed)
			return
		newRow = f'<{rowName} r="{row}">'.encode() + new + f"</{rowName}>".encode()
		later = [node for number, node in sorted(sheet.rows.items()) if number > row]
		if later:
			change.add(sheet.part, later[0].start, later[0].start, newRow)
		elif sheet.data is None:
			raise Refused(said(f"The sheet {sheet.name} has no cells part VisionClaw can write to"))
		elif sheet.data.empty:
			tag = part.data[sheet.data.start:sheet.data.startEnd]
			change.add(sheet.part, sheet.data.start, sheet.data.endEnd, tag[:-2].rstrip() + b">" + newRow + f"</{sheetData}>".encode())
		else:
			change.add(sheet.part, sheet.data.end, sheet.data.end, newRow)

	def widen(self, sheet, cells, change):
		"""The sheet's dimension made to cover new cells."""
		part = self.part(sheet.part)
		dimension = part.root.find(S, "dimension")
		if dimension is None:
			return
		first, _colon, last = (dimension.get("", "ref", "") or "").partition(":")
		a, b = parseRef(first), parseRef(last or first)
		if not a or not b:
			return
		rows = [a[0], b[0]] + [row for row, _column in cells]
		columns = [a[1], b[1]] + [column for _row, column in cells]
		wanted = f"{model.ref(min(rows), min(columns))}:{model.ref(max(rows), max(columns))}"
		if wanted != dimension.get("", "ref"):
			tag = part.data[dimension.start:dimension.startEnd]
			change.add(sheet.part, dimension.start, dimension.startEnd, xmlspans.setAttr(tag, "ref", wanted))

	def outOfDate(self, sheet, changed, change, formulaCells=()):
		"""Take out the stored values of the formulas that read the changed cells, and ask for everything to be worked
		out again on opening where a formula changed or is out of date."""
		formulas = self.formulas()
		found = dependents(formulas, [(sheet.name, row, column) for row, column in changed])
		found -= {(sheet.name, row, column) for row, column in changed}
		for name, row, column in sorted(found):
			other = self.sheetOf(name)
			cell = other.cells.get((row, column))
			if cell is None:
				continue
			part = self.part(other.part)
			value = cell.find(S, "v")
			if value is not None:
				change.add(other.part, value.start, value.endEnd, b"")
				tag = part.data[cell.start:cell.startEnd]
				if cell.get("", "t") in ("str", "e", "b", "n"):
					change.add(other.part, cell.start, cell.startEnd, xmlspans.removeAttr(tag, "t"))
			change.expect.cleared.setdefault(name, set()).add(model.ref(row, column))
		if found or formulaCells:
			self.recalculate(change)
			count = len(found)
			if count:
				change.note(formulaNote(formulas, found, "when the workbook is opened"))
			else:
				change.note("The formula will be worked out again when the workbook is opened.")
		return found

	def recalculate(self, change):
		part = self.book
		calc = part.root.find(S, "calcPr")
		if calc is not None:
			if calc.get("", "fullCalcOnLoad") not in ("1", "true"):
				tag = part.data[calc.start:calc.startEnd]
				change.add(self.main, calc.start, calc.startEnd, xmlspans.setAttr(tag, "fullCalcOnLoad", "1"))
			return
		prefix = part.prefix(S)
		name = f"{prefix}:calcPr" if prefix else "calcPr"
		before = ("oleSize", "customWorkbookViews", "pivotCaches", "smartTagPr", "smartTagTypes", "webPublishing",
			"fileRecoveryPr", "webPublishObjects", "extLst")
		later = next((child for child in part.root.children if child.local in before), None)
		element = f'<{name} fullCalcOnLoad="1"/>'.encode()
		if later is not None:
			change.add(self.main, later.start, later.start, element)
		else:
			change.add(self.main, part.root.end, part.root.end, element)

	def dropFromChain(self, sheet, row, column, change):
		"""A cell that holds no formula any more is taken out of calcChain.xml, where Excel would call it damaged."""
		if not self.calcChain or not self.package.has(self.calcChain):
			return
		chain = self.part(self.calcChain)
		index = str(self.sheetList.index(sheet) + 1)
		sheetId = sheet.node.get("", "sheetId", index)
		current = None
		entries = [child for child in chain.root.children if child.local == "c"]
		for at, entry in enumerate(entries):
			current = entry.get("", "i", current)
			if current == sheetId and parseRef(entry.get("", "r", "")) == (row, column):
				if len(entries) == 1:
					raise Refused(said(f"Excel's list of formulas to work out holds only {model.ref(row, column)}; change it "
						"in Excel"))
				change.add(self.calcChain, entry.start, entry.endEnd, b"")
				if entry.get("", "i") is not None and at + 1 < len(entries) and entries[at + 1].get("", "i") is None:
					following = entries[at + 1]
					tag = chain.data[following.start:following.startEnd]
					change.add(self.calcChain, following.start, following.startEnd, xmlspans.setAttr(tag, "i", entry.get("", "i")))
				return

	def setCell(self, sheet, row, column, value, change):
		self.refuseCell(sheet, row, column)
		ref = model.ref(row, column)
		old = sheet.cells.get((row, column))
		new, expect = self.cellBytes(sheet, ref, old, value, change)
		self.place(sheet, row, column, new, change)
		change.expect.cells.setdefault(sheet.name, {})[ref] = expect
		hadFormula = old is not None and old.find(S, "f") is not None
		if hadFormula and expect[0] != "formula":
			self.dropFromChain(sheet, row, column, change)
		return expect, hadFormula

	# --- Operations ---

	def do_cell(self, op, change):
		sheet = self.sheetOf(op.sheet)
		where = parseRef(op.ref)
		if where is None:
			raise Refused(said(f"{op.ref} is no cell. A cell is named by its column's letters and its row's number, as B3"))
		if not op.value.strip() and not op.value:
			raise Refused(said("Say what to put in the cell"))
		before = self.ed.cell(sheet.name, op.ref)
		expect, hadFormula = self.setCell(sheet, where[0], where[1], op.value, change)
		self.widen(sheet, [where], change)
		self.outOfDate(sheet, [where], change, formulaCells=[where] if expect[0] == "formula" or hadFormula else [])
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
		cells = []
		for column, value in enumerate(values, 1):
			if value.strip():
				self.setCell(sheet, row, column, value, change)
				cells.append((row, column))
		self.widen(sheet, cells, change)
		self.outOfDate(sheet, cells, change)
		change.show(f"a new row {row}{' of the sheet ' + sheet.name if len(self.sheetList) > 1 else ''}", "", ", ".join(values))

	def do_replace(self, op, change):
		if not op.units or any(unit.kind != edit.CELL for unit in op.units):
			return self.altReplace(op, change)
		count = 0
		changed = {}
		for unit in op.units:
			if unit.extra.get("formula"):
				if len(op.units) == 1:
					raise Refused(said(f"{unit.ref} holds a formula. Say what to set the cell to instead"))
				continue
			sheet = self.sheetOf(unit.sheet)
			cell = sheet.cells.get(parseRef(unit.ref))
			if cell is None or cell.get("", "t") not in ("s", "inlineStr", "str"):
				if len(op.units) == 1:
					raise Refused(said(f"{unit.ref} holds a number or a date, not words. Say what to set the cell to instead"))
				continue
			new = edit.replaced(unit.text, op.old, op.new)
			if new == unit.text:
				continue
			where = parseRef(unit.ref)
			self.setCell(sheet, where[0], where[1], new if write.numberOf(new.strip()) is None else new, change)
			changed.setdefault(sheet.name, []).append(where)
			change.show(f"{'the sheet ' + sheet.name + ', ' if len(self.sheetList) > 1 else ''}cell {unit.ref}", unit.text, new)
			count += 1
		if not count:
			raise Refused(said(f'"{op.old}" was not found in a cell of words in {self.ed.name}'))
		for name, cells in changed.items():
			self.outOfDate(self.sheetOf(name), cells, change)
		change.places = count

	def altReplace(self, op, change):
		raise Refused(said("In a workbook VisionClaw replaces words in cells only"))

	def do_alt(self, op, change):
		unit = op.unit
		if unit.kind != edit.PICTURE:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is no picture"))
		text = self.needText(op.text, "the alternative text")
		part = self.part(unit.part)
		tag = part.data[unit.node.start:unit.node.startEnd]
		change.add(unit.part, unit.node.start, unit.node.startEnd, xmlspans.setAttr(tag, "descr", text))
		change.show(unit.where(), unit.text, text)
		self.expectPair(change, unit, text)

