# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what every kind of document's editor has in common (Phase 7b of docs/PLAN-chatbot.md, claw/documents/
# edit.py): an operation turned into a change, and what the Phase 2a reader must then see changed; for a zip of XML (Word,
# Excel, PowerPoint, OpenDocument) the parts parsed with their byte positions (xmlspans.py), their relationships, and the
# file put back together with only the changed parts packed again (rezip.py). No NVDA imports.

import posixpath
import re
import xml.etree.ElementTree as ElementTree

from . import edit, model, xmlspans
from .edit import Refused, said, tidy

RELS = "http://schemas.openxmlformats.org/package/2006/relationships"


class Engine:
	"""The editor of one kind of document. kindName: the kind as the user hears it ("a Word document"). units: the
	places, in order. Each operation is a method do_<kind>(op, change); an operation an engine has no method for is
	refused with a sentence."""

	kindName = "this kind of document"

	def __init__(self, ed):
		self.ed = ed
		self.units = []

	def plan(self, op):
		method = getattr(self, "do_" + op.kind, None)
		if method is None:
			raise Refused(said(self.cannot(op.kind)))
		change = edit.Change(op)
		method(op, change)
		return change

	def cannot(self, kind):
		what = {
			"cell": "set a cell", "row": "add a row", "title": "change a slide's title", "notes": "change speaker notes",
			"alt": "give a picture alternative text", "heading": "make a heading", "add": "add that",
			"delete": "delete that", "rewrite": "rewrite that", "append": "add words to that", "replace": "replace words",
		}.get(kind, "do that")
		return f"VisionClaw does not {what} in {self.kindName}"

	# --- What every engine gives ---

	def pieces(self, unit):
		"""A unit's text as Pieces; an engine that changes words in places gives it."""
		raise Refused(said(f"VisionClaw cannot change the words of {unit.where()}"))

	# --- Replace, the same for every engine that gives pieces ---

	def do_replace(self, op, change):
		if not op.old.strip():
			raise Refused(said("Say which words to replace"))
		if not op.units:
			raise Refused(said(f'"{op.old}" is not in {self.ed.name}'))
		count, skipped = 0, []
		for unit in op.units:
			if unit.locked:
				if len(op.units) == 1:
					raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} {unit.locked}"))
				skipped.append(unit)
				continue
			found = self.replaceIn(unit, op, change)
			if found:
				count += found
				change.show(unit.where(), unit.text, tidy(edit.replaced(unit.text, op.old, op.new)))
		if not count:
			raise Refused(said(f'"{op.old}" was not found in {self.ed.name} as it is written there'))
		for unit in skipped:
			change.note(f"It was not changed in {unit.where()}, which {unit.locked}.")
		change.expect.words = (op.old, op.new)
		change.places = len(change.shown)

	def replaceIn(self, unit, op, change):
		return self.pieces(unit).replace(op.old, op.new, change)

	# --- What the reader must see ---

	@staticmethod
	def expectPair(change, unit, newText, newKind=None, level=None):
		change.expect.pairs.append((unit.block, unit.text, newKind or unit.block, tidy(newText), level))

	@staticmethod
	def expectInsert(change, kind, text, level=None):
		change.expect.inserted.append((kind, tidy(text), level))

	@staticmethod
	def expectDelete(change, unit):
		change.expect.deleted.append((unit.block, unit.text))

	# --- Checks shared by the flow engines ---

	@staticmethod
	def needText(text, what="the new words"):
		text = str(text or "").strip()
		if not text:
			raise Refused(said(f"Say {what}"))
		return text

	@staticmethod
	def notLocked(unit, doing):
		if unit.locked:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} {unit.locked}, so VisionClaw does not {doing} it"))
		if unit.table:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is inside a table, where VisionClaw only "
				f"replaces words; it does not {doing} it"))

	def subItems(self, unit):
		"""The items right after a list item that are deeper than it: the items under it."""
		found, after = [], False
		for other in self.units:
			if other is unit:
				after = True
				continue
			if after:
				if other.kind == edit.ITEM and other.level > unit.level and other.extra.get("list") == unit.extra.get("list"):
					found.append(other)
					continue
				break
		return found

	def headingLevel(self, unit, level):
		"""The level of a heading made of a paragraph: the one asked for, else that of the nearest heading above."""
		if level:
			if not 1 <= level <= 6:
				raise Refused(said("A heading's level is 1 to 6"))
			return level
		above = None
		for other in self.units:
			if other is unit:
				break
			if other.kind == edit.HEADING:
				above = other
		return above.level if above is not None and above.level else 1


class PackageEngine(Engine):
	"""An engine for a zip of XML parts."""

	def __init__(self, ed):
		super().__init__(ed)
		self.package = ed.package
		self.parsed = {}

	def part(self, name):
		if name not in self.parsed:
			self.parsed[name] = xmlspans.parse(self.package.read(name))
		return self.parsed[name]

	def tree(self, name):
		"""A part read for looking only (ElementTree): never written out. Parsed by xmlspans first, which refuses a
		document type or an entity."""
		data = self.package.read(name)
		xmlspans.parse(data)
		return ElementTree.fromstring(data)

	def apply(self, change):
		changed = {}
		for name, splices in change.splices.items():
			changed[name] = xmlspans.splice(self.part(name).data, splices)
		return self.package.rebuild(changed)

	# --- Relationships (Office) ---

	def rels(self, part):
		"""{id: (type, target, external)} of a part, each target as a path inside the package."""
		folder, name = posixpath.split(part)
		relsName = posixpath.join(folder, "_rels", name + ".rels")
		if not self.package.has(relsName):
			return {}
		found = {}
		for node in self.tree(relsName):
			if node.tag != f"{{{RELS}}}Relationship":
				continue
			target = node.get("Target", "")
			external = node.get("TargetMode") == "External"
			if not external:
				target = posixpath.normpath(target[1:] if target.startswith("/") else posixpath.join(folder, target))
			found[node.get("Id", "")] = (node.get("Type", ""), target, external)
		return found

	def relOf(self, part, kind):
		for rkind, target, external in self.rels(part).values():
			if not external and rkind.endswith("/" + kind):
				return target
		return None

	def mainPart(self, fallback):
		for kind, target, external in self.rels("").values():
			if not external and kind.endswith("/officeDocument"):
				return target
		return fallback

	# --- Bytes ---

	@staticmethod
	def startTag(part, node):
		return part.data[node.start:node.startEnd]

	@staticmethod
	def raw(part, node):
		return part.data[node.start:node.endEnd]


def textHolder(part, node, partName, writeText):
	"""A Holder for the text directly inside an element with no children (a w:t, an a:t, a t): its text, and a write that
	puts the new text's bytes in place of the old. writeText(newText) -> bytes; a tag that needs more (Word's kept spaces)
	is handled by the engine."""
	text, _offsets = xmlspans.unescape(part.data[node.startEnd:node.end], node.startEnd)

	def write(newText, change):
		writeText(node, newText, change)

	return edit.Holder(text, write)


def gapHolder(part, start, end, partName, writer):
	"""A Holder for a stretch of character data between tags: its text and a write that puts writer(newText) there."""
	text, _offsets = xmlspans.unescape(part.data[start:end], start)

	def write(newText, change):
		change.add(partName, start, end, writer(newText))

	return edit.Holder(text, write)


# --- Formulas: which cells a formula reads, for knowing which stored values are out of date ---

_COLUMN = r"\$?[A-Za-z]{1,3}"
_ROW = r"\$?\d{1,7}"
_SHEET = r"(?:'(?:[^']|'')+'|[A-Za-z_][\w.]*)!"
_A1_RANGE = re.compile(
	rf"(?<![\w.$'!\]])({_SHEET})?({_COLUMN}{_ROW}(?::{_COLUMN}{_ROW})?|{_COLUMN}:{_COLUMN}|{_ROW}:{_ROW})(?![\w(!])")
_STRING = re.compile(r'"(?:[^"]|"")*"')
# What a formula may call that reads cells VisionClaw cannot tell from its text.
_UNKNOWABLE = re.compile(r"\b(INDIRECT|OFFSET|INDEX|CHOOSE|XLOOKUP|VLOOKUP|HLOOKUP|LOOKUP|MATCH|SUMIF|SUMIFS|COUNTIF|"
	r"COUNTIFS|AVERAGEIF|AVERAGEIFS|FILTER|GETPIVOTDATA|CELL)\s*\(", re.IGNORECASE)
# DDE: a formula that starts another program. Never written.
DDE = re.compile(r"\|\s*'?[^']*'?\s*!|\bDDE\w*\s*\(", re.IGNORECASE)


def parseRef(text):
	"""(row, column) of "B3" or "$B$3", 1-based; None where it is no cell reference."""
	match = re.match(r"^\$?([A-Za-z]{1,3})\$?(\d{1,7})$", text or "")
	if not match:
		return None
	return int(match.group(2)), model.columnNumber(match.group(1).upper())


def ranges(formula, sheet):
	"""What an Excel-style formula reads, as [(sheet, row1, col1, row2, col2)] (a whole column or row reaches to a very
	large number), or None where VisionClaw cannot tell (a name, a function that picks cells by value or by position)."""
	text = _STRING.sub('""', formula or "")
	if _UNKNOWABLE.search(text):
		return None
	found = []
	stripped = text
	for match in _A1_RANGE.finditer(text):
		owner = match.group(1)
		where = owner[:-1].strip("'").replace("''", "'") if owner else sheet
		body = match.group(2).replace("$", "")
		first, _colon, second = body.partition(":")
		if first.isdigit():
			r1, r2, c1, c2 = int(first), int(second), 1, 10 ** 6
		elif first.isalpha():
			c1, c2, r1, r2 = model.columnNumber(first.upper()), model.columnNumber(second.upper()), 1, 10 ** 8
		else:
			a = parseRef(first)
			b = parseRef(second) if second else a
			if a is None or b is None:
				return None
			r1, c1, r2, c2 = a[0], a[1], b[0], b[1]
		found.append((where, min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2)))
		stripped = stripped.replace(match.group(0), " ", 1)
	# A word left that is no function's name and no TRUE or FALSE is a defined name: what it reads is not known.
	for word in re.findall(r"(?<![\w.])([A-Za-z_][\w.]*)(?![\w.])(?!\s*\()", stripped):
		if word.upper() not in ("TRUE", "FALSE"):
			return None
	return found


def reads(formulaRanges, sheet, row, column):
	if formulaRanges is None:
		return True
	return any((where or "").lower() == (sheet or "").lower() and r1 <= row <= r2 and c1 <= column <= c2
		for where, r1, c1, r2, c2 in formulaRanges)


def dependents(formulas, changed):
	"""Of formulas {(sheet, row, column): ranges or None}, those that read a changed cell, directly or through another
	formula that does. changed: [(sheet, row, column)]."""
	out = set()
	todo = list(changed)
	seen = set()
	while todo:
		cell = todo.pop()
		if cell in seen:
			continue
		seen.add(cell)
		for place, read in formulas.items():
			if place not in out and place != cell and reads(read, *cell):
				out.add(place)
				todo.append(place)
	return out


def formulaNote(formulas, found, opened):
	"""The sentence about the formulas whose stored value is taken out: how many use the changed cells, "may use" where one
	of them is a formula whose cells VisionClaw cannot read (such a formula is taken to read every cell). opened: "when
	LibreOffice opens it" or "when the workbook is opened"."""
	count = len(found)
	if not count:
		return ""
	unsure = any(formulas.get(place) is None for place in found)
	verb = "may use" if unsure else ("uses" if count == 1 else "use")
	return f"{count} formula{'s' if count != 1 else ''} that {verb} it will be worked out again {opened}."
