# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a web page or a document in front, made a document of the chat's own model (claw/documents/model.py) from
# what NVDA reads of it (Group 8b, idea 8 of docs/PLAN-chatbot.md). NVDA gives a page in browse mode, and a Word or
# LibreOffice Writer document, as text with fields around it: a heading and its level, a list and its items, a table and
# its cells by row and column, a landmark (main, navigation, banner), a field to type in with its states, and a page's
# number (getTextWithFields; read from NVDA 2026.3.1's source, release-2026.3.1: textInfos/__init__.py FieldCommand,
# virtualBuffers/__init__.py, NVDAObjects/window/winword.py and nvdaHelper/remote/winword.cpp for Word's heading level,
# page number and line prefix, NVDAObjects/UIA/__init__.py for Word's heading level through UI Automation,
# appModules/soffice.py and compoundDocuments.py for Writer). frontreader.py makes those plain: each piece read is a list
# of texts, {"start": field}, {"end": None}, {"format": facts} and, where the reading stopped at its limit, {"cut": number}.
# This file puts them together into headings, paragraphs, list items and tables, each with its place (the headings above
# it, its paragraph's number, a page where NVDA says one).
#
# A page is read from its main part, where it has one (the landmark main), else from its first heading of level 1 where
# enough follows it, as webtools.pageText does; its menus, banners and links before that are left out and counted, unless
# the user asked for the whole page. What is typed into a one-line field, a password field or a list to choose from is
# never read: it may be private (a card number, an address), and the field is counted. A line that gives orders is only
# text. No NVDA imports.

import re

from . import model
from .model import Address, Block

ONSCREEN = "onscreen"
# The kinds of what was in front (claw/chatfront.py): only a page is read from its main part.
PAGE = "page"

_BREAKS = re.compile("[\r\n\x0b\x0c  ]")
_CELL_MARKS = re.compile("[\x07￼]")
_SPACES = re.compile(r"\s+")
_BULLET = re.compile(r"^\s*(?P<marker>[•◦▪▫‣∙·○●■□–-]|"
	r"\d{1,3}[.)]|[a-zA-Z][.)])\s+(?=\S)")
_HEADING_STYLE = re.compile(r"^\s*heading\s*(\d)\s*$", re.IGNORECASE)
# Fields whose text is what the user typed or chose: never read.
_TYPED = ("edit", "editabletext", "combobox", "spinbutton", "passwordedit", "dropdownbutton", "textframe")
# A page's text after its first heading of level 1 must be at least this long for the part before it to be left out.
MAIN_AFTER_HEADING = 200


def _roleOf(field):
	return str((field or {}).get("role") or "").lower().replace(" ", "")


def _states(field):
	return {str(state).lower() for state in ((field or {}).get("states") or ())}


def _int(value, default=0):
	try:
		return int(str(value).strip())
	except (TypeError, ValueError):
		return default


def _typed(field):
	"""Whether a field holds what the user types or chooses: a password field, a field marked protected, a one-line field to
	type in, a list to choose from. A field of several lines (a page's own editor, a comment box) is kept."""
	role, states = _roleOf(field), _states(field)
	if role == "passwordedit" or "protected" in states:
		return True
	return role in _TYPED and "multiline" not in states


class _Line:
	__slots__ = ("kind", "level", "text", "marker", "page", "inMain", "landmark", "table", "ctx")

	def __init__(self, kind, level, page, inMain, landmark, ctx, marker=None, table=None):
		self.kind, self.level, self.page, self.inMain, self.landmark = kind, level, page, inMain, landmark
		self.ctx, self.marker, self.table = ctx, marker, table
		self.text = ""


class _Table:
	__slots__ = ("cells", "header", "key")

	def __init__(self, key):
		self.key = key
		self.cells = {}
		self.header = set()


def build(chunks, front, whole=False, stop=None, cut=False):
	"""The document made from what NVDA read: chunks, the pieces read one after another (each a list of texts and fields,
	made plain by frontreader.plainItems); front: what was in front ({"kind", "title", "app", "address"}); whole: the whole
	page, also its menus and banners; cut: the reading stopped at its limit."""
	# Only the facts about what was in front are kept, never the object NVDA read it from.
	front = {key: value for key, value in (front or {}).items() if key in ("kind", "title", "app", "address")}
	lines, tables = [], {}
	fields = {"left": 0}
	state = {"current": None, "page": None, "lastTable": None, "counter": 0, "cut": cut}
	for at, chunk in enumerate(chunks or ()):
		stack = []
		fmt = {}
		for count, item in enumerate(chunk or ()):
			if count % 500 == 0:
				model.check(stop)
			if isinstance(item, str):
				_text(item, stack, fmt, lines, tables, fields, state)
				continue
			if not isinstance(item, dict):
				continue
			if "start" in item:
				field = dict(item.get("start") or {})
				if _roleOf(field) == "table":
					field["_key"] = _tableKey(field, stack, state, first=not any(_roleOf(one) == "table" for one in stack)
						and not any(isinstance(one, str) and one.strip() for one in chunk[:count]))
				stack.append(field)
			elif "end" in item:
				if stack:
					stack.pop()
			elif "format" in item:
				fmt = dict(item.get("format") or {})
				page = _int(fmt.get("page-number"), 0)
				if page > 0:
					state["page"] = page
			elif "cut" in item:
				state["cut"] = item.get("cut") or True
		# A table still open where a piece ends may go on in the next piece: one with no id of its own is then the same.
		openTables = [one for one in stack if _roleOf(one) == "table"]
		state["lastTable"] = openTables[-1] if openTables else None
	return _document(lines, tables, front, whole, fields["left"], state)


def _tableKey(field, stack, state, first):
	ident = field.get("table-id")
	if ident not in (None, ""):
		return ("id", str(ident))
	last = state.get("lastTable")
	if first and last is not None and str(last.get("table-rowcount")) == str(field.get("table-rowcount")) and \
			str(last.get("table-columncount")) == str(field.get("table-columncount")):
		return last["_key"]
	state["counter"] += 1
	return ("n", state["counter"])


def _context(stack, fmt):
	"""What the text where the fields stand belongs to: ("cell", table, row, column, header), ("heading", level),
	("item", depth, marker), ("paragraph",); with whether it is in the page's main part and its nearest landmark. None where
	it is typed into a field."""
	landmark, inMain = "", False
	cell = heading = item = None
	lists = 0
	for field in stack:
		if _typed(field):
			return None, field
		mark = str(field.get("landmark") or "").lower()
		if mark:
			landmark = mark
			if mark == "main":
				inMain = True
		role = _roleOf(field)
		if role in ("tablecell", "tablecolumnheader", "tablerowheader"):
			cell = field
		elif role == "heading":
			heading = field
		elif role == "list":
			lists += 1
		elif role == "listitem":
			item = field
	if cell is not None:
		table = next((one for one in reversed(stack) if _roleOf(one) == "table"), None)
		key = table.get("_key") if table is not None else ("n", 0)
		header = _roleOf(cell) in ("tablecolumnheader", "tablerowheader")
		return ("cell", key, _int(cell.get("table-rownumber"), 1), _int(cell.get("table-columnnumber"), 1), header,
			landmark, inMain), None
	if heading is not None:
		return ("heading", max(1, _int(heading.get("level"), 1)), landmark, inMain), None
	level = _int(fmt.get("heading-level"), 0)
	if not level:
		styled = _HEADING_STYLE.match(str(fmt.get("style") or ""))
		level = int(styled.group(1)) if styled else (1 if str(fmt.get("style") or "").strip().lower() == "title" else 0)
	if level:
		return ("heading", level, landmark, inMain), None
	if item is not None:
		return ("item", max(1, lists), landmark, inMain), None
	prefix = str(fmt.get("line-prefix") or "").strip()
	if prefix:
		return ("item", 1, landmark, inMain, prefix), None
	return ("paragraph", landmark, inMain), None


def _text(text, stack, fmt, lines, tables, fields, state):
	ctx, typed = _context(stack, fmt)
	if ctx is None:
		# Typed into a field: never read. The field is counted once, where it holds anything.
		if text.strip() and not typed.get("_counted"):
			typed["_counted"] = True
			fields["left"] += 1
		state["current"] = None
		return
	if ctx[0] == "cell":
		_kind, key, row, column, header, landmark, inMain = ctx
		table = tables.get(key)
		if table is None:
			table = tables[key] = _Table(key)
			line = _Line("table", 0, state["page"], inMain, landmark, None, table=key)
			lines.append(line)
		cell = table.cells.get((row, column), "")
		table.cells[(row, column)] = cell + _BREAKS.sub(" ", _CELL_MARKS.sub(" ", text))
		if header:
			table.header.add(row)
		state["current"] = None
		return
	parts = _BREAKS.split(text)
	for at, part in enumerate(parts):
		if at > 0:
			state["current"] = None
		part = _CELL_MARKS.sub(" ", part)
		if not part:
			continue
		current = state["current"]
		if current is None or current.ctx != ctx:
			if not part.strip() and current is None:
				continue
			kind = ctx[0]
			level = ctx[1] if kind in ("heading", "item") else 0
			marker = ctx[4] if kind == "item" and len(ctx) > 4 else None
			current = _Line(kind, level, state["page"], ctx[-1] if kind == "paragraph" else ctx[3], ctx[1 if kind ==
				"paragraph" else 2], ctx, marker=marker)
			lines.append(current)
			state["current"] = current
		current.text += part


def _kept(lines, front, whole):
	"""The lines that are the page's own content, and how it was chosen: ("main", n left out), ("heading", n), or ("", 0)."""
	if whole or front.get("kind") != PAGE:
		return lines, "", 0
	said = [line for line in lines if line.kind == "table" or line.text.strip()]
	if any(line.inMain for line in said):
		kept = [line for line in lines if line.inMain]
		return kept, "main", sum(1 for line in said if not line.inMain)
	first = next((at for at, line in enumerate(lines) if line.kind == "heading" and line.level == 1 and line.text.strip()), None)
	if first:
		after = sum(len(line.text) for line in lines[first:])
		if after > MAIN_AFTER_HEADING:
			left = sum(1 for line in lines[:first] if line.kind == "table" or line.text.strip())
			return lines[first:], "heading", left
	return lines, "", 0


def _plural(number, one, many=None):
	return f"{number:,} {one if number == 1 else (many or one + 's')}"


def _document(lines, tables, front, whole, fieldsLeft, state):
	kept, how, left = _kept(lines, front, whole)
	warnings = []
	if how == "main":
		warnings.append(f"Read from the page's main part: {_plural(left, 'line')} of its menus, banners and links were left "
			"out. Say \"discuss the whole page\" to read all of it.")
	elif how == "heading":
		warnings.append(f"Read from the page's first main heading on: {_plural(left, 'line')} before it were left out. Say "
			"\"discuss the whole page\" to read all of it.")
	if fieldsLeft:
		warnings.append(f"What is typed or chosen in {_plural(fieldsLeft, 'field')} of it was left out, since it may be "
			"private.")
	if state.get("cut"):
		count = state["cut"] if isinstance(state["cut"], int) and not isinstance(state["cut"], bool) else 0
		warnings.append(f"Only its first {count:,} characters were read." if count else "Only the first part of it was read.")
	info = {"front": dict(front), "readThrough": "NVDA", "leftOut": left, "fieldsLeftOut": fieldsLeft, "main": how}
	doc = model.Document("", ONSCREEN, str(front.get("title") or ""), warnings=warnings, info=info)
	headings = []
	paragraph = 0
	pages = 0
	for line in kept:
		if line.page:
			pages = max(pages, line.page)
		if line.kind == "table":
			block = _tableBlock(tables.get(line.table), headings, paragraph, line.page)
			if block is not None:
				doc.add(block)
			continue
		text = _SPACES.sub(" ", line.text).strip()
		if not text:
			continue
		above = tuple(words for _level, words in headings)
		if line.kind == "heading":
			headings = [(level, words) for level, words in headings if level < line.level] + [(line.level, text)]
			doc.add(Block(model.HEADING, text, level=line.level, address=Address(page=line.page, headings=above)))
			continue
		if line.kind == "item":
			marker = line.marker
			bullet = _BULLET.match(text)
			if bullet is not None:
				marker = marker or bullet.group("marker")
				text = text[bullet.end():].strip()
			if marker and not re.match(r"^\w", marker):
				# A bullet is no number: the chat says an item of a list with no marker as a bullet (as Word's reader does).
				marker = None
			doc.add(Block(model.ITEM, text, level=line.level, address=Address(page=line.page, headings=above),
				marker=marker or None))
			continue
		paragraph += 1
		doc.add(Block(model.PARAGRAPH, text, address=Address(page=line.page, headings=above, paragraph=paragraph)))
	if pages:
		doc.info["pages"] = pages
	return doc


def _tableBlock(table, headings, paragraph, page):
	if table is None or not table.cells:
		return None
	rows = max(row for row, _column in table.cells)
	columns = max(column for _row, column in table.cells)
	found = [["" for _ in range(columns)] for _ in range(rows)]
	for (row, column), text in table.cells.items():
		if row >= 1 and column >= 1:
			found[row - 1][column - 1] = _SPACES.sub(" ", text).strip()
	found = [row for row in found if any(cell for cell in row)]
	if not found:
		return None
	header = 1 if 1 in table.header else 0
	address = Address(page=page, headings=tuple(words for _level, words in headings), paragraph=paragraph or None)
	return Block(model.TABLE, f"A table of {len(found)} rows and {columns} columns", address=address, rows=found,
		headerRows=header or 1, headerSaid=bool(header))
