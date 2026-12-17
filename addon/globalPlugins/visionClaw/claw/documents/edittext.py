# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a text file, a Markdown file or a CSV file edited where the change is, in its own encoding, with its own
# byte order mark and line ends (Phase 7b of docs/PLAN-chatbot.md). The file is read as the Phase 2a reader (text.py) reads
# it: a text file's paragraphs at blank lines; Markdown's headings written with #, list items, paragraphs and pictures; a
# CSV file's cells with the separator the reader finds. A file whose bytes would not come back the same from its text is
# refused. New Markdown text is escaped as VisionClaw's own Markdown is (write.py), so that it reads as it was said. A
# CSV file keeps no formulas, so a formula is refused. No NVDA imports.

import codecs
import difflib
import re

from . import edit, model, text as textReader, write
from .edit import Refused, said, tidy
from .editbase import Engine, parseRef

_LINE = re.compile(r"[^\r\n]*(\r\n|\r|\n|$)")


def splice(text, changes):
	ordered = sorted(enumerate(changes), key=lambda item: (item[1][0], item[1][1], item[0]))
	out, at = [], 0
	for _order, (start, end, new) in ordered:
		if start < at or end < start:
			raise Refused(said("Two changes would overlap"))
		out.append(text[at:start])
		out.append(new.decode("utf-8") if isinstance(new, bytes) else new)
		at = end
	out.append(text[at:])
	return "".join(out)


class _Line:
	__slots__ = ("number", "start", "end", "endEnd", "text")

	def __init__(self, number, start, end, endEnd, text):
		self.number, self.start, self.end, self.endEnd, self.text = number, start, end, endEnd, text

	@property
	def blank(self):
		return not self.text.strip()


class _TextFile(Engine):
	"""What a text, Markdown and CSV file share: the bytes as text and back, lines, and changes made in the text."""

	def __init__(self, ed):
		super().__init__(ed)
		data = ed.data
		self.mark, self.coding = b"", "utf-8"
		for mark, coding in ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF32_LE, None), (codecs.BOM_UTF32_BE, None),
				(codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")):
			if data.startswith(mark):
				if coding is None:
					raise Refused(said(f"{ed.name} is written in UTF-32, which VisionClaw does not edit"))
				self.mark, self.coding = mark, coding
				break
		body = data[len(self.mark):]
		try:
			self.text = body.decode(self.coding)
		except UnicodeDecodeError:
			if self.mark:
				raise Refused(said(f"{ed.name} is not whole {self.coding.upper()} text"))
			try:
				self.coding = "cp1252"
				self.text = body.decode("cp1252")
			except UnicodeDecodeError:
				raise Refused(said(f"{ed.name} has bytes that are not text VisionClaw can write back the same")) from None
		if self.text.encode(self.coding) != body:
			raise Refused(said(f"{ed.name} would not be written back the same, so VisionClaw does not edit it"))
		self.lines = []
		for number, match in enumerate(_LINE.finditer(self.text), 1):
			if match.start() == len(self.text) and match.end() == len(self.text) and self.lines:
				break
			ending = match.group(1)
			self.lines.append(_Line(number, match.start(), match.end() - len(ending), match.end(), self.text[match.start():match.end() - len(ending)]))
		ends = re.search(r"\r\n|\r|\n", self.text)
		self.newline = ends.group(0) if ends else "\n"

	def apply(self, change):
		new = splice(self.text, change.splices.get(None, []))
		return self.mark + new.encode(self.coding)

	def holder(self, start, end, writer=None):
		def write(newText, change):
			change.add(None, start, end, writer(newText) if writer else newText)

		return edit.Holder(self.text[start:end], write)

	def encodable(self, text):
		try:
			text.encode(self.coding)
		except UnicodeEncodeError:
			raise Refused(said(f"{self.ed.name} is written in an encoding that cannot hold some of those characters "
				f"({self.coding})")) from None
		return text

	def pieces(self, unit):
		return unit.extra["pieces"]

	def contentEnd(self):
		last = next((line for line in reversed(self.lines) if not line.blank), None)
		return last.end if last is not None else 0


class Plain(_TextFile):
	"""A text file: paragraphs at blank lines. A file with no blank line between its lines, as Notepad users and
	LibreOffice's "Text" export write it, has a paragraph to a line (byLine): a new paragraph is a new line, and a deleted
	one takes its line break with it. The Phase 2a reader keeps such a file in pieces of text.TEXT_LINES lines, so what it
	must see changed is worked out the way it reads (expectByReader)."""
	kindName = "a text file"

	def __init__(self, ed):
		super().__init__(ed)
		filled = [line for line in self.lines if not line.blank]
		first = self.lines.index(filled[0]) if filled else 0
		last = self.lines.index(filled[-1]) if filled else -1
		self.byLine = len(filled) > 1 and not any(line.blank for line in self.lines[first:last + 1])
		group = []
		for line in self.lines + [None]:
			if line is None or line.blank:
				if group:
					self.paragraph(group)
				group = []
				continue
			group.append(line)
			if self.byLine:
				self.paragraph(group)
				group = []

	def plan(self, op):
		change = super().plan(op)
		if self.byLine and change.splices:
			self.expectByReader(change)
		return change

	def expectByReader(self, change):
		"""What the reader must see changed in a file of a paragraph to a line: the pieces it reads the old text and the new
		one in, compared, in place of the engine's own units."""
		new = splice(self.text, change.splices.get(None, []))

		def pieces(text):
			found, piece = [], []
			for line in textReader._lines(text):
				if not line.strip():
					if piece:
						found.append("\n".join(piece))
					piece = []
					continue
				piece.append(line.rstrip())
				if len(piece) >= textReader.TEXT_LINES:
					found.append("\n".join(piece))
					piece = []
			if piece:
				found.append("\n".join(piece))
			return found

		old, now = pieces(self.text), pieces(new)
		expect = edit.Expect()
		for tag, a, b, c, d in difflib.SequenceMatcher(None, old, now, autojunk=False).get_opcodes():
			if tag in ("replace", "delete"):
				expect.deleted.extend((model.PARAGRAPH, block) for block in old[a:b])
			if tag in ("replace", "insert"):
				expect.inserted.extend((model.PARAGRAPH, block, None) for block in now[c:d])
		change.expect = expect

	def paragraph(self, lines):
		pieces = edit.Pieces()
		for at, line in enumerate(lines):
			if at:
				previous = lines[at - 1]
				pieces.atom("\n", None, previous.end, line.start)
			pieces.chars(self.holder(line.start, line.end))
		self.units.append(edit.Unit(edit.PARAGRAPH, tidy(pieces.text), part=None, pieces=pieces, lines=lines))

	def lineText(self, text):
		return self.encodable(text.replace("\n", self.newline))

	def do_rewrite(self, op, change):
		unit = op.unit
		text = self.needText(op.text)
		lines = unit.extra["lines"]
		change.add(None, lines[0].start, lines[-1].end, self.lineText(text))
		change.show(unit.where(), unit.text, tidy(text))
		self.expectPair(change, unit, text)

	def do_append(self, op, change):
		unit = op.unit
		text = self.needText(op.text)
		end = unit.extra["lines"][-1].end
		change.add(None, end, end, self.lineText(" " + text))
		change.show(unit.where(), unit.text, tidy(unit.text + " " + text))
		self.expectPair(change, unit, unit.text + " " + text)

	def do_add(self, op, change):
		if op.what == edit.HEADING:
			raise Refused(said("A text file keeps no headings. Add it as a paragraph, or use a Markdown or Word document"))
		if op.what == edit.ITEM:
			raise Refused(said("A text file keeps no lists. Add it as a paragraph instead"))
		text = self.needText(op.text)
		two = self.newline if self.byLine else self.newline * 2
		if op.after is not None:
			at, new, where = op.after.extra["lines"][-1].end, two + self.lineText(text), f"after {op.after.where()}"
		elif op.before is not None:
			at, new, where = op.before.extra["lines"][0].start, self.lineText(text) + two, f"before {op.before.where()}"
		elif op.at == edit.START and self.units:
			at, new, where = self.units[0].extra["lines"][0].start, self.lineText(text) + two, "at the start"
		else:
			at = self.contentEnd()
			new = (two if at else "") + self.lineText(text)
			where = "at the end"
		change.add(None, at, at, new)
		change.show(f"a paragraph {where}", "", tidy(text))
		self.expectInsert(change, model.PARAGRAPH, text)

	def do_delete(self, op, change):
		unit = op.unit
		index = self.units.index(unit)
		lines = unit.extra["lines"]
		if index + 1 < len(self.units):
			change.add(None, lines[0].start, self.units[index + 1].extra["lines"][0].start, "")
		elif index > 0:
			change.add(None, self.units[index - 1].extra["lines"][-1].end, lines[-1].end, "")
		else:
			raise Refused(said(f"It is all the text of {self.ed.name}"))
		change.show(unit.where(), unit.text, "")
		self.expectDelete(change, unit)

	def do_heading(self, op, change):
		raise Refused(said("A text file keeps no headings, so VisionClaw cannot make a heading in it. A Markdown or Word "
			"document can have them"))


# --- Markdown ---

_ATX = re.compile(r"^( {0,3})(#{1,6})(\s+)(.*?)(\s*#*\s*)$")
_ITEM = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(\s+)(.*)$")
_IMAGE = re.compile(r"^(\s*!\[)([^\]]*)(\]\(([^)]*)\)\s*)$")
_QUOTE = re.compile(r"^ {0,3}>\s?")
_FENCE = re.compile(r"^ {0,3}(```+|~~~+)")
_RULE = re.compile(r"^ {0,3}([-*_])(\s*\1){2,}\s*$")
_SETEXT = re.compile(r"^ {0,3}(=+|-+)\s*$")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
# What a line's marks are, found as the reader finds them (text.inline): a code span, an escape, a picture inside a line,
# a link, bold, italic and struck text.
_SPAN_OR_ESCAPE = re.compile(r"(`+)(.+?)\1|\\([!-/:-@\[-`{-~])")
_INLINE_IMAGE = re.compile(r"!\[([^\]\n]*)\]\([^)]*\)")
_LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_STRONG = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_EMPHASIS = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])|(?<![\w_])_(?=\S)([^_\n]+?)(?<=\S)_(?![\w_])")
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")


def _mdInside(text):
	"""Text put inside a line of Markdown: every mark that would be read as one escaped."""
	return write._MD_ANYWHERE.sub(lambda match: "\\" + match.group() if match.group() != "~~" else "\\~\\~", text)


class Markdown(_TextFile):
	kindName = "a Markdown file"

	def __init__(self, ed):
		super().__init__(ed)
		self.parse()

	# --- A line's pieces, its marks taken out as the reader takes them out ---

	def linePieces(self, pieces, start, end):
		"""The pieces of a stretch of one line: text that can change, and its Markdown marks as places no change crosses."""
		raw = self.text[start:end]
		kinds = [None] * len(raw)   # None: text; "mark": a mark; ("fixed", reason, shown)
		fixedAt = {}

		def markRange(first, last):
			for at in range(first, last):
				if kinds[at] is None:
					kinds[at] = "mark"

		for match in _SPAN_OR_ESCAPE.finditer(raw):
			if match.group(3) is not None:
				kinds[match.start()] = "mark"
				kinds[match.start() + 1] = "fixed"
				fixedAt[match.start() + 1] = (match.group(3), "a character written with a backslash", 1)
			else:
				markRange(match.start(), match.start(2))
				markRange(match.end(2), match.end())
				for at in range(match.start(2), match.end(2)):
					kinds[at] = "fixed"
				fixedAt[match.start(2)] = (match.group(2).strip(), "a piece of code", match.end(2) - match.start(2))
		for match in _INLINE_IMAGE.finditer(raw):
			if any(kinds[at] for at in range(match.start(), match.end())):
				continue
			for at in range(match.start(), match.end()):
				kinds[at] = "fixed"
			alt = match.group(1).strip()
			fixedAt[match.start()] = (f"(picture: {alt})" if alt else "", "a picture", match.end() - match.start())
		for match in _LINK.finditer(raw):
			if any(kinds[at] for at in range(match.start(), match.end())):
				continue
			kinds[match.start()] = "mark"
			after = match.end(1)
			for at in range(after, match.end()):
				kinds[at] = "fixed"
			shown = "" if match.group(1) == match.group(2) else f" ({match.group(2)})"
			fixedAt[after] = (shown, "a link's address", match.end() - after)
		for pattern_ in (_STRONG, _STRIKE):
			for match in pattern_.finditer(raw):
				width = 2
				if any(kinds[at] for at in (match.start(), match.end() - 1)):
					continue
				markRange(match.start(), match.start() + width)
				markRange(match.end() - width, match.end())
		for match in _EMPHASIS.finditer(raw):
			if kinds[match.start()] or kinds[match.end() - 1]:
				continue
			kinds[match.start()] = "mark"
			kinds[match.end() - 1] = "mark"
		at = 0
		while at < len(raw):
			kind = kinds[at]
			if kind is None:
				stop = at
				while stop < len(raw) and kinds[stop] is None:
					stop += 1
				pieces.chars(self.holder(start + at, start + stop, _mdInside))
				at = stop
			elif kind == "mark":
				pieces.mark("Markdown's marks for bold, italic, a link or code")
				at += 1
			else:
				shown, reason, width = fixedAt.get(at, ("", "Markdown's marks", 1))
				pieces.fixed(shown, reason)
				if not shown:
					pieces.mark(reason)
				at += max(width, 1)

	# --- The blocks ---

	def parse(self):
		lines = self.lines
		at, headings, indents = 0, [], []
		if lines and lines[0].text.strip() == "---":
			for end in range(1, min(len(lines), 200)):
				if lines[end].text.strip() in ("---", "..."):
					at = end + 1
					break
		paragraph = []

		def here():
			return [text for _level, text in headings]

		def close():
			nonlocal paragraph
			if paragraph:
				image = _IMAGE.match(paragraph[0].text) if len(paragraph) == 1 else None
				if image:
					line = paragraph[0]
					start = line.start + image.start(2)
					self.units.append(edit.Unit(edit.PICTURE, image.group(2).strip(), headings=here(), part=None,
						span=(start, line.start + image.end(2))))
				else:
					pieces = edit.Pieces()
					for count, line in enumerate(paragraph):
						if count:
							pieces.atom("\n", None, paragraph[count - 1].end, line.start)
						lead = len(line.text) - len(line.text.lstrip())
						trail = len(line.text.rstrip())
						self.linePieces(pieces, line.start + lead, line.start + trail)
					self.units.append(edit.Unit(edit.PARAGRAPH, tidy(textReader.inline("\n".join(l.text.strip() for l in paragraph))),
						headings=here(), part=None, pieces=pieces, lines=list(paragraph)))
			paragraph = []

		while at < len(lines):
			line = lines[at]
			raw = line.text
			if _FENCE.match(raw):
				close()
				mark = _FENCE.match(raw).group(1)
				at += 1
				while at < len(lines) and not lines[at].text.strip().startswith(mark[0] * len(mark)):
					at += 1
				at += 1
				continue
			if raw.strip().startswith("$$"):
				close()
				end = at
				if not (len(raw.strip()) > 2 and raw.strip().endswith("$$")):
					end = at + 1
					while end < len(lines) and "$$" not in lines[end].text:
						end += 1
				at = end + 1
				continue
			heading = _ATX.match(raw)
			if heading:
				close()
				level = len(heading.group(2))
				pieces = edit.Pieces()
				self.linePieces(pieces, line.start + heading.start(4), line.start + heading.end(4))
				title = textReader.inline(heading.group(4).strip())
				above = here()
				headings = [(depth, text) for depth, text in headings if depth < level] + [(level, title)]
				self.units.append(edit.Unit(edit.HEADING, title, level=level, headings=above, part=None, pieces=pieces,
					lines=[line], hashes=(line.start + heading.start(2), line.start + heading.end(2))))
				at += 1
				continue
			if paragraph and _SETEXT.match(raw) and len(paragraph) == 1 and not _ITEM.match(paragraph[0].text):
				level = 1 if raw.strip().startswith("=") else 2
				first = paragraph[0]
				pieces = edit.Pieces()
				self.linePieces(pieces, first.start + len(first.text) - len(first.text.lstrip()), first.start + len(first.text.rstrip()))
				title = textReader.inline(first.text.strip())
				above = here()
				headings = [(depth, text) for depth, text in headings if depth < level] + [(level, title)]
				self.units.append(edit.Unit(edit.HEADING, title, level=level, headings=above, part=None, pieces=pieces,
					lines=[first, line], setext=True))
				paragraph = []
				at += 1
				continue
			if _RULE.match(raw) and not paragraph:
				at += 1
				continue
			if "|" in raw and at + 1 < len(lines) and _TABLE_RULE.match(lines[at + 1].text) and "|" in lines[at + 1].text:
				close()
				end = at + 2
				while end < len(lines) and "|" in lines[end].text and lines[end].text.strip():
					end += 1
				at = end
				continue
			item = _ITEM.match(raw)
			if item:
				close()
				indent = len(item.group(1).expandtabs(4))
				while indents and indents[-1] >= indent:
					indents.pop()
				indents.append(indent)
				pieces = edit.Pieces()
				self.linePieces(pieces, line.start + item.start(4), line.start + len(raw.rstrip()))
				self.units.append(edit.Unit(edit.ITEM, textReader.inline(item.group(4).strip()), level=len(indents),
					headings=here(), part=None, pieces=pieces, lines=[line], prefix=raw[:item.start(4)], list=1))
				at += 1
				continue
			if _QUOTE.match(raw):
				close()
				end = at
				body = []
				while end < len(lines) and _QUOTE.match(lines[end].text):
					body.append(lines[end])
					end += 1
				pieces = edit.Pieces()
				for count, one in enumerate(body):
					if count:
						pieces.fixed("\n", "the start of a quoted line")
					skip = _QUOTE.match(one.text).end()
					self.linePieces(pieces, one.start + skip, one.start + len(one.text.rstrip()))
				self.units.append(edit.Unit(edit.PARAGRAPH, tidy(textReader.inline("\n".join(_QUOTE.sub("", one.text) for one in body).strip())),
					headings=here(), part=None, pieces=pieces, lines=body, locked="is a quotation, where VisionClaw only replaces words"))
				at = end
				continue
			if line.blank:
				close()
				at += 1
				continue
			if indents and not raw[:1].isspace():
				indents = []
			paragraph.append(line)
			at += 1
		close()

	# --- Operations ---

	def written(self, text):
		return self.encodable(write._mdText(text).replace("\n", self.newline))

	def do_rewrite(self, op, change):
		unit = op.unit
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
			raise Refused(said(f"VisionClaw does not rewrite {unit.where()}"))
		self.notLocked(unit, "rewrite")
		text = self.needText(op.text)
		lines = unit.extra["lines"]
		if unit.kind == edit.HEADING:
			if unit.extra.get("setext"):
				first = lines[0]
				change.add(None, first.start, first.end, self.written(" ".join(text.split())))
			else:
				first = lines[0]
				hashes = unit.extra["hashes"]
				change.add(None, hashes[1], first.end, " " + _mdInside(" ".join(text.split())))
		elif unit.kind == edit.ITEM:
			line = lines[0]
			change.add(None, line.start + len(unit.extra["prefix"]), line.end, self.encodable(_mdInside(" ".join(text.split()))))
		else:
			change.add(None, lines[0].start, lines[-1].end, self.written(text))
		change.show(unit.where(), unit.text, tidy(text))
		self.expectPair(change, unit, text, level=unit.level if unit.kind == edit.HEADING else None)

	def do_append(self, op, change):
		unit = op.unit
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
			raise Refused(said(f"VisionClaw does not add words to {unit.where()}"))
		self.notLocked(unit, "add words to")
		text = self.needText(op.text)
		line = unit.extra["lines"][0] if unit.extra.get("setext") else unit.extra["lines"][-1]
		end = line.start + len(line.text.rstrip())
		if unit.kind == edit.HEADING and not unit.extra.get("setext"):
			match = _ATX.match(line.text)
			end = line.start + match.end(4)
		change.add(None, end, end, self.encodable(" " + _mdInside(" ".join(text.split()))))
		change.show(unit.where(), unit.text, tidy(unit.text + " " + text))
		self.expectPair(change, unit, unit.text + " " + text)

	def blockEnd(self, unit):
		last = unit
		if unit.kind == edit.ITEM:
			below = self.subItems(unit)
			if below:
				last = below[-1]
		return last.extra["lines"][-1].end if "lines" in last.extra else self.lineOf(last).end

	def lineOf(self, unit):
		start = unit.extra["span"][0]
		return next(line for line in self.lines if line.start <= start <= line.endEnd)

	def do_add(self, op, change):
		text = self.needText(op.text)
		nl = self.newline
		anchor = op.after or op.before
		if op.what == edit.ITEM:
			if anchor is None or anchor.kind != edit.ITEM:
				raise Refused(said("Say which item of the list the new item goes after"))
			prefix = anchor.extra["prefix"]
			marker = re.match(r"^(\s*)(\d{1,9})([.)])(\s+)$", prefix)
			if marker:
				prefix = f"{marker.group(1)}{int(marker.group(2)) + (1 if op.after is not None else 0)}{marker.group(3)}{marker.group(4)}"
			new = self.encodable(prefix + _mdInside(" ".join(text.split())))
			if op.after is not None:
				at = self.blockEnd(anchor)
				change.add(None, at, at, nl + new)
			else:
				at = anchor.extra["lines"][0].start
				change.add(None, at, at, new + nl)
			where = f"{'after' if op.after is not None else 'before'} {anchor.where()}"
		else:
			level = None
			if op.what == edit.HEADING:
				level = op.level or (anchor.level if anchor is not None and anchor.kind == edit.HEADING else 2)
				if not 1 <= level <= 6:
					raise Refused(said("A heading's level is 1 to 6"))
				block = "#" * level + " " + _mdInside(" ".join(text.split()))
			else:
				block = write._mdText(text)
			block = self.encodable(block.replace("\n", nl))
			if anchor is not None:
				if op.after is not None:
					at = self.blockEnd(anchor)
					change.add(None, at, at, nl + nl + block)
					where = f"after {anchor.where()}"
				else:
					first = anchor.extra["lines"][0].start if "lines" in anchor.extra else self.lineOf(anchor).start
					change.add(None, first, first, block + nl + nl)
					where = f"before {anchor.where()}"
			elif op.at == edit.START and self.units:
				first = self.units[0]
				at = first.extra["lines"][0].start if "lines" in first.extra else self.lineOf(first).start
				change.add(None, at, at, block + nl + nl)
				where = "at the start"
			else:
				at = self.contentEnd()
				change.add(None, at, at, (nl + nl if at else "") + block)
				where = "at the end"
			kindSaid = "a heading" if op.what == edit.HEADING else "a paragraph"
			change.show(f"{kindSaid} {where}", "", tidy(text))
			self.expectInsert(change, edit.READER_KIND[op.what], text, level)
			return
		change.show(f"an item {where}", "", tidy(text))
		self.expectInsert(change, edit.READER_KIND[edit.ITEM], text)

	def do_delete(self, op, change):
		unit = op.unit
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM, edit.PICTURE):
			raise Refused(said(f"VisionClaw does not delete {unit.where()}"))
		if unit.kind == edit.ITEM and self.subItems(unit):
			raise Refused(said(f"The item {unit.text} has items under it. Delete those first, or say which one to delete"))
		lines = unit.extra.get("lines") or [self.lineOf(unit)]
		start, end = lines[0].start, lines[-1].endEnd
		# The blank lines after it go with it, so that the blocks around it keep one blank line between them.
		index = self.lines.index(lines[-1]) + 1
		while index < len(self.lines) and self.lines[index].blank and unit.kind != edit.ITEM and self.lines[index].endEnd > self.lines[index].start:
			end = self.lines[index].endEnd
			index += 1
		if end >= len(self.text) and start > 0:
			# The last block: what ends the block before it is kept, and the text ends where it ended.
			previous = next((line for line in reversed(self.lines) if line.endEnd <= start and not line.blank), None)
			if previous is not None:
				start = previous.end
				end = lines[-1].end
		change.add(None, start, end, "")
		change.show(unit.where(), unit.text, "")
		self.expectDelete(change, unit)

	def do_heading(self, op, change):
		unit = op.unit
		if unit.kind == edit.ITEM:
			raise Refused(said(f"{unit.text} is an item of a list. VisionClaw makes a paragraph a heading, not an item"))
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING):
			raise Refused(said(f"VisionClaw does not make {unit.where()} a heading"))
		self.notLocked(unit, "make a heading of")
		level = self.headingLevel(unit, op.level)
		if unit.kind == edit.HEADING:
			if unit.extra.get("setext"):
				raise Refused(said(f"{unit.text} is underlined to be a heading; VisionClaw changes the level only of a heading "
					"written with #"))
			if unit.level == level:
				raise Refused(said(f"{unit.text} is a heading of level {level} already"))
			start, end = unit.extra["hashes"]
			change.add(None, start, end, "#" * level)
		else:
			lines = unit.extra["lines"]
			if len(lines) > 1:
				raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is more than one line; a heading is one line"))
			change.add(None, lines[0].start, lines[0].start, "#" * level + " ")
		change.show(unit.where(), unit.text, unit.text)
		change.note(f"It is now a heading of level {level}.")
		self.expectPair(change, unit, unit.text, edit.READER_KIND[edit.HEADING], level)

	def do_alt(self, op, change):
		unit = op.unit
		if unit.kind != edit.PICTURE:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is no picture"))
		text = self.needText(op.text, "the alternative text")
		start, end = unit.extra["span"]
		change.add(None, start, end, self.encodable(" ".join(text.split()).replace("]", "\\]").replace("[", "\\[")))
		change.show(unit.where(), unit.text, text)
		self.expectPair(change, unit, text)


# --- CSV ---

class _Field:
	__slots__ = ("row", "column", "start", "end", "quoted", "value")

	def __init__(self, row, column, start, end, quoted, value):
		self.row, self.column, self.start, self.end, self.quoted, self.value = row, column, start, end, quoted, value


class Csv(_TextFile):
	kindName = "a CSV file"

	def __init__(self, ed):
		super().__init__(ed)
		self.mark_ = textReader.sniff(self.text[:20000], ed.ending)
		self.fields, self.rowEnds = {}, {}
		self.parse()
		ed.sheets = []
		shown = edit._sheetsOf(ed.doc).get(None, {})
		for ref, (text, _formula, _value) in shown.items():
			self.units.append(edit.Unit(edit.CELL, text, ref=ref, part=None))

	def parse(self):
		text, mark = self.text, self.mark_
		row, column, at, length = 1, 1, 0, len(text)
		while at <= length:
			if at < length and text[at] == '"':
				value, cursor = [], at + 1
				while cursor < length:
					if text[cursor] == '"':
						if cursor + 1 < length and text[cursor + 1] == '"':
							value.append('"')
							cursor += 2
							continue
						break
					value.append(text[cursor])
					cursor += 1
				end = min(cursor + 1, length)
				self.fields[(row, column)] = _Field(row, column, at, end, True, "".join(value))
				at = end
			else:
				cursor = at
				while cursor < length and text[cursor] not in (mark, "\r", "\n"):
					cursor += 1
				if not (cursor == at and at == length and column == 1):
					self.fields[(row, column)] = _Field(row, column, at, cursor, False, text[at:cursor])
				at = cursor
			if at >= length:
				self.rowEnds[row] = at
				break
			if text[at] == mark:
				at += 1
				column += 1
				continue
			if text[at] in "\r\n":
				self.rowEnds[row] = at
				at += 2 if text.startswith("\r\n", at) else 1
				row += 1
				column = 1
				continue
			# Text after a closing quote: kept as part of the field, as Python's reader does.
			cursor = at
			while cursor < length and text[cursor] not in (mark, "\r", "\n"):
				cursor += 1
			field = self.fields[(row, column)]
			field.end = cursor
			at = cursor
		self.rows = max([row for row, _column in self.fields] or [0])
		while self.rows and all(not self.fields[key].value.strip() for key in self.fields if key[0] == self.rows):
			self.rows -= 1

	def encoded(self, value, quoted=False):
		value = self.encodable(value)
		if quoted or any(char in value for char in (self.mark_, '"', "\r", "\n")) or value != value.strip():
			return '"' + value.replace('"', '""') + '"'
		return value

	def setField(self, row, column, value, change):
		field = self.fields.get((row, column))
		if field is not None:
			change.add(None, field.start, field.end, self.encoded(value, field.quoted))
			return
		if row in self.rowEnds and row <= max(self.rowEnds):
			present = max(col for r, col in self.fields if r == row) if any(r == row for r, _c in self.fields) else 0
			at = self.rowEnds[row]
			change.add(None, at, at, self.mark_ * (column - present) + self.encoded(value))
			return
		raise Refused(said(f"{model.ref(row, column)} is past the end of the file; add a row instead"))

	def do_cell(self, op, change):
		if op.value.strip().startswith("="):
			raise Refused(said("A CSV file keeps no formulas: it holds only values. Work the number out first, or use a "
				"spreadsheet file"))
		where = parseRef(op.ref)
		if where is None:
			raise Refused(said(f"{op.ref} is no cell. A cell is named by its column's letters and its row's number, as B3"))
		before = self.ed.cell(None, op.ref)
		if where[0] > self.rows:
			return self.do_row(edit.AddRow(None, [""] * (where[1] - 1) + [op.value]), change)
		self.setField(where[0], where[1], op.value, change)
		change.expect.cells.setdefault(None, {})[model.ref(*where)] = ("text", op.value)
		change.show(f"cell {model.ref(*where)}", before.text if before is not None else "empty", op.value)

	def do_row(self, op, change):
		values = list(op.values)
		while values and not values[-1].strip():
			values.pop()
		if not values:
			raise Refused(said("Say what goes in the new row"))
		if any(value.strip().startswith("=") for value in values):
			raise Refused(said("A CSV file keeps no formulas: it holds only values"))
		nl = self.newline
		line = self.mark_.join(self.encoded(value) for value in values)
		if self.text.endswith(("\n", "\r")) or not self.text:
			new = line + nl
		else:
			new = nl + line + nl
		change.add(None, len(self.text), len(self.text), new)
		row = self.rows + 1
		for column, value in enumerate(values, 1):
			if value.strip():
				change.expect.cells.setdefault(None, {})[model.ref(row, column)] = ("text", value)
		change.show(f"a new row {row}", "", ", ".join(values))

	def do_replace(self, op, change):
		count = 0
		for unit in op.units:
			if unit.kind != edit.CELL:
				continue
			where = parseRef(unit.ref)
			field = self.fields.get(where)
			if field is None:
				continue
			new = edit.replaced(field.value, op.old, op.new)
			if new == field.value:
				continue
			change.add(None, field.start, field.end, self.encoded(new, field.quoted))
			change.expect.cells.setdefault(None, {})[unit.ref] = ("text", new)
			change.show(f"cell {unit.ref}", field.value, new)
			count += 1
		if not count:
			raise Refused(said(f'"{op.old}" was not found in {self.ed.name}'))
		change.places = count
