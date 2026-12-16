# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a document, or one part of it, written as Markdown: for a model to read, for a page the user reads in
# browse mode (claw/mdpage.py), and for a part read aloud word for word. Pages, slides and sheets become headings of their
# own ("Page 3", "Slide 4: Results", "Sheet Budget"), so that NVDA's H key moves between them; a sheet is a table whose
# first column is the row's number and whose heading row is the columns' letters, so that every cell can be named; a
# picture is said by its alternative text, a chart by what it is and its data (docs/PLAN-chatbot.md, Phase 2a).
# No NVDA imports.

import re

from . import model
from .passages import placed

_LEADING = re.compile(r"^(\s*)([#>+*-]|\d+[.)])(?=\s)")


def escape(text):
	"""A line of a document that Markdown would read as a mark: "# 5 apples" stays text."""
	return "\n".join(_LEADING.sub(lambda match: f"{match.group(1)}\\{match.group(2)}", line) for line in (text or "").split("\n"))


def _cell(text):
	return " ".join(str(text or "").split()).replace("|", "\\|")


def tableLines(block):
	"""A table as Markdown. A sheet's table names its rows and columns as the sheet does."""
	rows = block.rows or []
	if not rows:
		return []
	numbers = block.get("rowNumbers")
	if numbers:
		first = block.get("firstColumn", 1)
		width = len(rows[0])
		header = ["Row"] + [model.column(first + at) for at in range(width)]
		lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
		for number, row in zip(numbers, rows):
			lines.append("| " + " | ".join([str(number)] + [_cell(text) for text in row]) + " |")
		return lines
	header = rows[0] if any(rows[0]) else [f"Column {at + 1}" for at in range(len(rows[0]))]
	body = rows[1:] if any(rows[0]) else rows
	lines = ["| " + " | ".join(_cell(text) for text in header) + " |", "|" + "---|" * len(header)]
	lines += ["| " + " | ".join(_cell(text) for text in row) + " |" for row in body]
	return lines


def _unitHeading(doc, unit):
	kind, value = unit
	if kind == "page":
		labels = doc.info.get("labels") or []
		label = labels[value - 1] if 0 < value <= len(labels) else ""
		return f"Page {value}" + (f" (numbered {label})" if label and label != str(value) else "")
	if kind == "slide":
		for number, title, hidden in doc.info.get("slides", []):
			if number == value:
				return f"Slide {value}" + (f": {title}" if title else "") + (" (hidden)" if hidden else "")
		return f"Slide {value}"
	for name, hidden, _rows, _what in doc.info.get("sheets", []):
		if name == value and hidden:
			return f"Sheet {value} (hidden)"
	return f"Sheet {value}"


def blockLines(block, level=0):
	"""One block as Markdown lines. level: how much deeper its headings go."""
	kind = block.kind
	text = block.text
	at = placed(block)
	if kind == model.HEADING:
		return [f"{'#' * min(6, max(1, block.level) + level)} {text}"]
	if kind == model.PARAGRAPH:
		lines = escape(text).split("\n")
		if block.get("quote"):
			return ["> " + line for line in lines]
		return lines
	if kind == model.ITEM:
		marker = block.get("marker") or "-"
		marker = marker if marker == "-" else (marker if marker.endswith((".", ")")) else marker + ".")
		indent = "  " * max(0, block.level - 1)
		return [f"{indent}{marker} {line}" if at == 0 else f"{indent}  {line}" for at, line in enumerate(text.split("\n"))]
	if kind == model.TABLE:
		lines = tableLines(block)
		if block.get("hiddenRows"):
			lines.append("")
			lines.append("Hidden rows: " + ", ".join(str(row) for row in block.get("hiddenRows")) + ".")
		if block.get("merges"):
			lines.append("")
			lines.append("Merged cells: " + ", ".join(block.get("merges")) + ".")
		formulas = [f"{ref} {cell.formula}" for ref, cell in (block.cells or {}).items() if getattr(cell, "formula", "")]
		if formulas and block.get("rowNumbers"):
			lines.append("")
			lines.append("Formulas: " + "; ".join(formulas) + ".")
		return lines
	if kind == model.PICTURE:
		return [f"Picture{at}: {text}" if text else f"Picture{at}, without a description."]
	if kind == model.CHART:
		lines = [f"Chart{at}: {text}"]
		if block.chart is not None and block.chart.rows():
			fake = model.Block(model.TABLE, rows=block.chart.rows())
			lines += [""] + tableLines(fake)
		return lines
	if kind == model.MATH:
		return [f"Equation: {text}"]
	if kind == model.CODE:
		language = block.get("language") or ""
		fence = "````" if "```" in text else "```"
		return [f"{fence}{language}"] + text.split("\n") + [fence]
	if kind == model.NOTE:
		role = block.get("role", "")
		said = {"footnote": f"Footnote {block.get('number', '')}".strip(), "endnote": f"Endnote {block.get('number', '')}".strip(),
			"notes": "Speaker notes", "header": "Header", "footer": "Footer", "textbox": "Text box"}.get(role, "Note")
		return [f"{said}{at}: {escape(text)}"]
	if kind == model.COMMENT:
		author = block.get("author")
		return [f"Comment{' by ' + author if author else ''}{' on cell ' + block.address.cells if at else ''}: {escape(text)}"]
	if kind == model.FIELD:
		value = block.get("value") or "empty"
		return [f"Form field {text}: {value}"]
	if kind == model.SCANNED:
		return [text]
	return [escape(text)]


def toMarkdown(doc, blocks=None, title=True):
	"""A document, or some of its blocks, as Markdown."""
	blocks = doc.blocks if blocks is None else blocks
	lines = []
	# A document whose first heading is its title has its title already.
	firstHeading = next((block for block in blocks if block.kind == model.HEADING and block.get("role") != "title"), None)
	if firstHeading is not None and firstHeading.level == 1 and _same(firstHeading.text, doc.title or ""):
		title = False
	if title and doc.title:
		lines += [f"# {doc.title}", ""]
	units = any(block.address.unit() for block in blocks)
	level = (1 if title else 0) + (1 if units else 0)
	shown = None
	last = None
	for block in blocks:
		unit = block.address.unit()
		if unit and unit != shown:
			shown = unit
			lines += [f"{'#' * (2 if title else 1)} {_unitHeading(doc, unit)}", ""]
			last = None
		if block.kind == model.HEADING and block.get("role") == "title":
			continue
		if last == model.ITEM and block.kind == model.ITEM and lines and not lines[-1]:
			lines.pop()  # the items of one list stay together
		lines += blockLines(block, level) + [""]
		last = block.kind
	while lines and not lines[-1]:
		lines.pop()
	return "\n".join(lines)


def _same(heading, words):
	return " ".join(heading.lower().split()) == " ".join(words.lower().split())


def select(doc, page=None, slide=None, sheet=None, heading=None):
	"""The blocks at one place: a page, a slide, a sheet by its name (any case), or everything under a heading."""
	found = []
	for block in doc.blocks:
		address = block.address
		if page is not None and address.page != page:
			continue
		if slide is not None and address.slide != slide:
			continue
		if sheet is not None and (address.sheet or "").lower() != str(sheet).lower():
			continue
		if heading is not None:
			inside = any(_same(text, heading) for text in address.headings)
			if not inside:
				continue
		found.append(block)
	return found
