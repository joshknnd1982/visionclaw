# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - LibreOffice's text documents (.odt) and presentations (.odp) edited in the bytes of content.xml (Phase 7b
# of docs/PLAN-chatbot.md). The places are found as the Phase 2a reader (odf.py) reads them: headings by their outline
# level, a paragraph in the Title style as the title, lists with their depth, hidden text left out, a note's mark read
# but never changed, a presentation's titles, text, pictures and speaker notes page by page. New text is written as
# OpenDocument keeps white space: a run of spaces as text:s, a tab as text:tab, a line end as text:line-break (ODF 1.3,
# part 3, 6.1.2 to 6.1.4, white space characters). No NVDA imports.

import re

from . import edit, odf, xmlspans
from .edit import Refused, said, tidy
from .editbase import PackageEngine

OFFICE, TEXT, TABLE, DRAW, SVG, PRES = odf.OFFICE, odf.TEXT, odf.TABLE, odf.DRAW, odf.SVG, odf.PRES

# Elements of the text namespace that only mark a place, and are passed over as the reader passes over them.
_MARKS = ("annotation-end", "soft-page-break", "bookmark", "bookmark-start", "bookmark-end", "reference-mark-start",
	"reference-mark-end", "change-start", "change-end", "change", "sequence-decls")
# Elements of the text namespace whose text a person may change: a span of formatting, a link.
_SPANS = ("span", "a", "ruby-base")
_FRAMES = ("frame", "custom-shape", "g")
_REWRITE_LOSES = (("a", "a link"), ("note", "a footnote"), ("annotation", "a comment"), ("frame", "a picture or another object"),
	("custom-shape", "a picture or another object"), ("change-start", "tracked changes"), ("change", "tracked changes"))
_DELETE_LOSES = (("note", "a footnote"), ("annotation", "a comment"), ("change-start", "tracked changes"),
	("change", "tracked changes"))


def _joined(reasons):
	reasons = list(dict.fromkeys(reasons))
	return reasons[0] if len(reasons) == 1 else ", ".join(reasons[:-1]) + " and " + reasons[-1]


def odfText(prefix, text):
	"""Text written as OpenDocument keeps it: & < > escaped, a run of spaces as one space and text:s, a space at the start
	as text:s, a tab as text:tab, a line end as text:line-break. prefix: the text namespace's prefix in the part."""
	q = (lambda local: f"{prefix}:{local}") if prefix else (lambda local: local)
	out = []
	for at, line in enumerate(str(text).split("\n")):
		if at:
			out.append(f"<{q('line-break')}/>")
		for count, piece in enumerate(line.split("\t")):
			if count:
				out.append(f"<{q('tab')}/>")

			def spaces(match):
				run = len(match.group(0))
				first = "" if match.start() == 0 else " "
				rest = run - len(first)
				if rest > 1:
					return first + f'<{q("s")} {q("c")}="{rest}"/>'
				return first + (f"<{q('s')}/>" if rest == 1 else "")

			escaped = xmlspans.escape(piece)
			out.append(re.sub(r" +", spaces, escaped) if "  " in escaped or escaped.startswith(" ") else escaped)
	return "".join(out).encode("utf-8")


class _Odf(PackageEngine):
	"""What a text document and a presentation share: content.xml, its text and how new text is written."""

	def __init__(self, ed):
		super().__init__(ed)
		self.name = "content.xml"
		self.doc = self.part(self.name)
		self.t = self.doc.prefix(TEXT)
		stylesTree = self.tree("styles.xml") if self.package.has("styles.xml") else None
		self.odfStyles = odf._Styles(self.tree(self.name), stylesTree)
		self.headings = []

	def q(self, local, uri=TEXT):
		prefix = self.doc.prefix(uri)
		return f"{prefix}:{local}" if prefix else local

	def text(self, text):
		return odfText(self.t, text)

	def element(self, local, attrs, inner):
		name = self.q(local)
		return f"<{name}{attrs}>".encode("utf-8") + inner + f"</{name}>".encode("utf-8")

	# --- A paragraph's inside, as the reader reads it ---

	def inline(self, node, pieces, objects, fixed=""):
		items = [(start, "gap", (start, end)) for start, end in node.gaps()] + [(child.start, "child", child) for child in node.children]
		for _start, kind, thing in sorted(items, key=lambda item: item[0]):
			if kind == "gap":
				holder = self.gapHolder(*thing)
				if fixed:
					pieces.fixed(holder.text, fixed)
				else:
					pieces.chars(holder)
				continue
			child = thing
			if child.uri == TEXT:
				name = child.local
				if name == "s":
					count = child.get(TEXT, "c", "1")
					pieces.atom(" " * (int(count) if count.isdigit() else 1), self.name, child.start, child.endEnd)
				elif name == "tab":
					pieces.atom("\t", self.name, child.start, child.endEnd)
				elif name == "line-break":
					pieces.atom("\n", self.name, child.start, child.endEnd)
				elif name == "note":
					citation = child.find(TEXT, "note-citation")
					number = tidy(self.plain(citation)) if citation is not None else ""
					kind = child.get(TEXT, "note-class", "footnote")
					pieces.fixed(f"[{kind} {number}]", f"a {kind}'s mark")
					objects.append(("note", child))
				elif name in _MARKS:
					continue
				elif name == "span" and child.get(TEXT, "style-name", "") in self.odfStyles.hiddenText:
					continue
				elif name in _SPANS:
					self.inline(child, pieces, objects, fixed)
				else:
					# A field: its result is read, never changed.
					self.inline(child, pieces, objects, fixed or "a field")
			elif child.uri == OFFICE and child.local == "annotation":
				objects.append(("comment", child))
			elif child.uri == DRAW and child.local in _FRAMES:
				objects.append(("frame", child))
			elif child.uri == DRAW and child.local == "a":
				objects.append(("frame", child))
			else:
				self.inline(child, pieces, objects, fixed)

	def plain(self, node):
		pieces = edit.Pieces()
		self.inline(node, pieces, [])
		return pieces.text

	def gapHolder(self, start, end):
		text, _offsets = xmlspans.unescape(self.doc.data[start:end], start)

		def write(newText, change):
			change.add(self.name, start, end, self.text(newText))

		return edit.Holder(text, write)

	def paragraphPieces(self, p):
		pieces, objects = edit.Pieces(), []
		self.inline(p, pieces, objects)
		return pieces, objects

	def pieces(self, unit):
		return unit.extra["pieces"]

	# --- Shared operations on one paragraph ---

	def loses(self, p, table):
		found = []
		for node in p.iter():
			if node is p:
				continue
			for local, words in table:
				if node.local == local and node.uri in (TEXT, OFFICE, DRAW):
					found.append(words)
		return found

	def rewriteParagraph(self, unit, p, text, change):
		lost = self.loses(p, _REWRITE_LOSES)
		if lost:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} has {_joined(lost)} in it, which rewriting it "
				"would take away. VisionClaw can replace words in it instead"))
		keep = b"".join(self.raw(self.doc, child) for child in p.children
			if child.uri == TEXT and child.local in ("bookmark", "bookmark-start", "bookmark-end", "soft-page-break"))
		spans = [child for child in p.children if child.uri == TEXT and child.local == "span"]
		styles = {span.get(TEXT, "style-name", "") for span in spans}
		inner = self.text(text)
		if spans and len(styles) == 1 and not any(start < end and self.doc.data[start:end].strip() for start, end in p.gaps()):
			inner = self.element("span", f' {self.q("style-name")}="{xmlspans.escape(styles.pop(), True)}"', inner)
		change.add(self.name, p.startEnd if not p.empty else p.start, p.end if not p.empty else p.endEnd,
			keep + inner if not p.empty else self.emptied(p, keep + inner))

	def emptied(self, p, inner):
		tag = self.doc.data[p.start:p.startEnd]
		name = tag[1:].split(None, 1)[0].rstrip(b"/>")
		return tag[:-2].rstrip() + b">" + inner + b"</" + name + b">"

	def textBoxRewrite(self, box, text, change):
		"""All the paragraphs of a text box made one, with the first one's style: a title or speaker notes."""
		paras = [child for child in box.children if child.uri == TEXT and child.local in ("p", "h", "list")]
		first = next((child for child in paras if child.local in ("p", "h")), None)
		tag = self.doc.data[first.start:first.startEnd] if first is not None else f"<{self.q('p')}>".encode()
		if tag.endswith(b"/>"):
			tag = tag[:-2].rstrip() + b">"
		name = (first.prefix + ":" + first.local) if first is not None and first.prefix else self.q("p")
		new = tag + self.text(text) + f"</{name}>".encode("utf-8")
		if paras:
			change.add(self.name, paras[0].start, paras[-1].endEnd, new)
		elif box.empty:
			change.add(self.name, box.start, box.endEnd, self.emptied(box, new))
		else:
			change.add(self.name, box.startEnd, box.startEnd, new)

	def setDesc(self, frame, text, change):
		desc = frame.find(SVG, "desc")
		if desc is not None:
			if desc.empty:
				name = self.doc.data[desc.start + 1:desc.startEnd].split(None, 1)[0].rstrip(b"/>")
				change.add(self.name, desc.start, desc.endEnd,
					b"<" + name + b">" + xmlspans.escape(text).encode("utf-8") + b"</" + name + b">")
			else:
				change.add(self.name, desc.startEnd, desc.end, xmlspans.escape(text).encode("utf-8"))
			return
		svg = self.doc.prefix(SVG)
		element = f"<{svg}:desc>{xmlspans.escape(text)}</{svg}:desc>".encode("utf-8")
		title = frame.find(SVG, "title")
		if title is not None:
			change.add(self.name, title.endEnd, title.endEnd, element)
			return
		later = next((child for child in frame.children if (child.uri, child.local) in (
			(OFFICE, "event-listeners"), (DRAW, "glue-point"), (DRAW, "image-map"), (DRAW, "contour-polygon"),
			(DRAW, "contour-path"))), None)
		if later is not None:
			change.add(self.name, later.start, later.start, element)
		elif frame.empty:
			change.add(self.name, frame.start, frame.endEnd, self.emptied(frame, element))
		else:
			change.add(self.name, frame.end, frame.end, element)

	def frameAlt(self, frame):
		desc, title = frame.find(SVG, "desc"), frame.find(SVG, "title")
		read = lambda node: xmlspans.unescape(self.doc.data[node.startEnd:node.end])[0].strip() if node is not None and not node.empty else ""  # noqa: E731
		return read(desc) or read(title)

	def do_alt(self, op, change):
		unit = op.unit
		if unit.kind != edit.PICTURE:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is no picture"))
		text = self.needText(op.text, "the alternative text")
		self.setDesc(unit.node, text, change)
		change.show(unit.where(), unit.text, text)
		self.expectPair(change, unit, text)

	def do_append(self, op, change):
		unit = op.unit
		self.lineKinds(unit, "add words to")
		text = self.needText(op.text)
		p = self.paragraphOf(unit, "add words to")
		if p.empty:
			change.add(self.name, p.start, p.endEnd, self.emptied(p, self.text(text)))
		else:
			change.add(self.name, p.end, p.end, self.text(" " + text))
		change.show(unit.where(), unit.text, tidy(unit.text + " " + text))
		self.expectPair(change, unit, unit.text + " " + text)

	def do_rewrite(self, op, change):
		unit = op.unit
		self.lineKinds(unit, "rewrite")
		text = self.needText(op.text)
		p = self.paragraphOf(unit, "rewrite")
		self.rewriteParagraph(unit, p, text, change)
		change.show(unit.where(), unit.text, tidy(text))
		self.expectPair(change, unit, text, level=unit.level if unit.kind == edit.HEADING else None)

	def lineKinds(self, unit, doing):
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
			raise Refused(said(f"VisionClaw does not {doing} {unit.where()}"))
		self.notLocked(unit, doing)

	def paragraphOf(self, unit, doing):
		"""The one paragraph of a unit: a list item with more than one is refused."""
		paras = unit.extra.get("paragraphs") or [unit.node]
		if len(paras) != 1:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is made of {len(paras)} paragraphs; say which "
				f"words to change instead"))
		return paras[0]


class Writer(_Odf):
	kindName = "a LibreOffice Writer document"

	def __init__(self, ed):
		super().__init__(ed)
		self.body = next(iter(self.doc.root.iter(OFFICE, "text")), None)
		if self.body is None:
			raise Refused(said(f"{ed.name} has no text body"))
		self.lists = 0
		self.walk(self.body)

	def walk(self, container, box=False):
		for child in container.children:
			if child.uri == TEXT and child.local == "h":
				self.heading(child, box)
			elif child.uri == TEXT and child.local == "p":
				self.paragraph(child, box)
			elif child.uri == TEXT and child.local == "list":
				self.lists += 1
				self.list(child, 1, box, self.lists)
			elif child.uri == TABLE and child.local == "table":
				for p in child.iter(TEXT, "p"):
					self.paragraph(p, box, table=True)
			elif child.uri == TEXT and child.local == "section":
				self.walk(child, box)
			elif child.uri == DRAW and child.local in _FRAMES:
				self.frame(child)

	def here(self):
		return [words for _depth, words in self.headings]

	def heading(self, node, box=False):
		pieces, objects = self.paragraphPieces(node)
		text = tidy(pieces.text)
		level = odf._int(node.get(TEXT, "outline-level"), 1)
		if text:
			if box:
				unit = edit.Unit(edit.PARAGRAPH, text, headings=self.here(), part=self.name, node=node, pieces=pieces,
					locked="is in a text box or a shape, which VisionClaw does not change")
			else:
				above = self.here()
				self.headings = [(depth, words) for depth, words in self.headings if depth < level] + [(level, text)]
				unit = edit.Unit(edit.HEADING, text, level=level, headings=above, part=self.name, node=node, pieces=pieces)
			self.units.append(unit)
		self.after(objects)

	def paragraph(self, node, box=False, table=False):
		pieces, objects = self.paragraphPieces(node)
		text = tidy(pieces.text)
		if text:
			if table:
				unit = edit.Unit(edit.PARAGRAPH, text, headings=self.here(), table=True, part=self.name, node=node, pieces=pieces)
			elif not box and self.odfStyles.isTitle(node.get(TEXT, "style-name", "")):
				self.headings = [(1, text)]
				unit = edit.Unit(edit.HEADING, text, level=1, part=self.name, node=node, pieces=pieces,
					locked="is the document's title, in the Title style")
			else:
				unit = edit.Unit(edit.PARAGRAPH, text, headings=self.here(), part=self.name, node=node, pieces=pieces)
				if box:
					unit.extra["locked"] = "is in a text box or a shape, which VisionClaw does not change"
			self.units.append(unit)
		if not table:
			self.after(objects)

	def list(self, node, level, box, top):
		for item in node.children:
			if item.uri != TEXT or item.local not in ("list-item", "list-header"):
				continue
			pieces, objects, paras, nested = edit.Pieces(), [], [], []
			for part in item.children:
				if part.uri == TEXT and part.local in ("p", "h"):
					if paras:
						pieces.fixed("\n", "the break between two paragraphs")
					paras.append(part)
					self.inline(part, pieces, objects)
				elif part.uri == TEXT and part.local == "list":
					nested.append(part)
			text = tidy(pieces.text)
			if text:
				unit = edit.Unit(edit.ITEM, text, level=level, headings=self.here(), part=self.name, node=item, pieces=pieces,
					paragraphs=paras, list=top, nested=bool(nested))
				if box:
					unit.extra["locked"] = "is in a text box or a shape, which VisionClaw does not change"
				self.units.append(unit)
			self.after(objects)
			for inner in nested:
				self.list(inner, level + 1, box, top)

	def after(self, objects):
		for kind, thing in objects:
			if kind == "frame":
				self.frame(thing)

	def frame(self, node):
		if node.local == "g" or node.local == "a":
			for child in node.children:
				if child.uri == DRAW and child.local in _FRAMES:
					self.frame(child)
			return
		if node.local == "custom-shape":
			for p in node.children:
				if p.uri == TEXT and p.local in ("p", "h"):
					self.paragraph(p, box=True)
			return
		for child in node.children:
			if child.uri == DRAW and child.local == "image":
				self.units.append(edit.Unit(edit.PICTURE, self.frameAlt(node), headings=self.here(), part=self.name, node=node))
				return
			if child.uri == DRAW and child.local == "text-box":
				self.walk(child, box=True)
				return

	# --- Operations ---

	def headingStyle(self, level):
		for unit in self.units:
			if unit.kind == edit.HEADING and unit.level == level and unit.node.local == "h":
				style = unit.node.get(TEXT, "style-name")
				if style:
					return style
		return f"Heading_20_{level}"

	def styleNear(self, at):
		found = ""
		for unit in self.units:
			if unit.kind == edit.PARAGRAPH and not unit.table and not unit.locked and unit.node.start < at:
				found = unit.node.get(TEXT, "style-name", "")
		return found

	def place(self, op, anchor):
		"""Where something added goes, and the words for it."""
		if anchor is not None:
			if anchor.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
				raise Refused(said("VisionClaw adds a paragraph only next to a paragraph, a heading or an item"))
			self.notLocked(anchor, "add next to")
			node = anchor.node
			if anchor.kind == edit.ITEM and op.what != edit.ITEM:
				# Not inside a list: after, or before, the whole list it is in.
				outer = node
				for up in node.ancestors():
					if up.uri == TEXT and up.local == "list":
						outer = up
				node = outer
			if op.after is not None:
				return node.endEnd, f"after {anchor.where()}"
			return node.start, f"before {anchor.where()}"
		if op.at == edit.START:
			first = next((child for child in self.body.children if child.uri in (TEXT, TABLE)
				and child.local in ("h", "p", "list", "table", "section")), None)
			return (first.start if first is not None else self.body.end), "at the start"
		return self.body.end, "at the end"

	def do_add(self, op, change):
		text = self.needText(op.text)
		anchor = op.after or op.before
		at, where = self.place(op, anchor)
		level = None
		if op.what == edit.HEADING:
			level = op.level or (anchor.level if anchor is not None and anchor.kind == edit.HEADING else 2)
			new = self.element("h", f' {self.q("style-name")}="{xmlspans.escape(self.headingStyle(level), True)}" '
				f'{self.q("outline-level")}="{level}"', self.text(text))
		elif op.what == edit.ITEM:
			if anchor is None or anchor.kind != edit.ITEM:
				raise Refused(said("Say which item of the list the new item goes after"))
			first = (anchor.extra.get("paragraphs") or [None])[0]
			style = first.get(TEXT, "style-name", "") if first is not None else ""
			attrs = f' {self.q("style-name")}="{xmlspans.escape(style, True)}"' if style else ""
			new = self.element("list-item", "", self.element("p", attrs, self.text(text)))
			level = anchor.level
		else:
			style = self.styleNear(at)
			attrs = f' {self.q("style-name")}="{xmlspans.escape(style, True)}"' if style else ""
			new = self.element("p", attrs, self.text(text))
		change.add(self.name, at, at, new)
		kindSaid = {edit.HEADING: "a heading", edit.ITEM: "an item", edit.PARAGRAPH: "a paragraph"}[op.what]
		change.show(f"{kindSaid} {where}", "", tidy(text))
		self.expectInsert(change, edit.READER_KIND[op.what], text, level if op.what == edit.HEADING else None)

	def do_delete(self, op, change):
		unit = op.unit
		self.lineKinds(unit, "delete")
		node = unit.node
		if unit.kind == edit.ITEM and unit.extra.get("nested"):
			raise Refused(said(f"The item {unit.text} has items under it. Delete those first, or say which one to delete"))
		lost = self.loses(node, _DELETE_LOSES)
		if lost:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} has {_joined(lost)} in it, which deleting it "
				"would break"))
		if unit.kind == edit.ITEM:
			holder = node.parent
			items = [child for child in holder.children if child.uri == TEXT and child.local in ("list-item", "list-header")]
			if len(items) == 1:
				node = holder
		elif len([child for child in self.body.iter(TEXT, "p")] + [child for child in self.body.iter(TEXT, "h")]) <= 1:
			raise Refused(said(f"It is the only paragraph of {self.ed.name}"))
		change.add(self.name, node.start, node.endEnd, b"")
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
		if unit.kind == edit.HEADING and unit.level == level:
			raise Refused(said(f"{unit.text} is a heading of level {level} already"))
		node = unit.node
		tag = self.doc.data[node.start:node.startEnd]
		style = self.headingStyle(level)
		if node.local == "p":
			old, new = (node.prefix + ":p") if node.prefix else "p", (node.prefix + ":h") if node.prefix else "h"
			tag = xmlspans.renamed(tag, old, new)
			if not node.empty:
				change.add(self.name, node.end, node.endEnd, xmlspans.renamed(self.doc.data[node.end:node.endEnd], old, new))
		tag = xmlspans.setAttr(tag, self.q("outline-level"), str(level))
		tag = xmlspans.setAttr(tag, self.q("style-name"), style)
		change.add(self.name, node.start, node.startEnd, tag)
		change.show(unit.where(), unit.text, unit.text)
		change.note(f"It is now a heading of level {level}.")
		self.expectPair(change, unit, unit.text, edit.READER_KIND[edit.HEADING], level)


class Impress(_Odf):
	kindName = "a LibreOffice Impress presentation"

	def __init__(self, ed):
		super().__init__(ed)
		body = next(iter(self.doc.root.iter(OFFICE, "presentation")), None)
		if body is None:
			raise Refused(said(f"{ed.name} has no slides"))
		self.pages = [child for child in body.children if child.uri == DRAW and child.local == "page"]
		self.titles, self.notesBoxes = {}, {}
		for number, page in enumerate(self.pages, 1):
			self.slide(number, page)

	def slide(self, number, page):
		frames = [child for child in page.children if child.uri == DRAW and child.local in _FRAMES]
		for frame in frames:
			kind = frame.get(PRES, "class", "")
			box = frame.find(DRAW, "text-box")
			if box is None and frame.local == "custom-shape":
				# A shape with text: LibreOffice writes a text box of PowerPoint's as draw:custom-shape, its paragraphs
				# right inside it (read in its own file on 2026-12-16).
				box = frame
			if kind == "title":
				if box is None:
					continue
				pieces = edit.Pieces()
				for p in box.iter(TEXT, "p"):
					if pieces.items:
						pieces.fixed(" ", "the break between two lines of the title")
					self.inline(p, pieces, [])
				text = " ".join(pieces.text.split())
				if text and number not in self.titles:
					unit = edit.Unit(edit.TITLE, text, level=2, slide=number, part=self.name, node=box, pieces=pieces)
					self.titles[number] = unit
					self.units.append(unit)
				elif number not in self.titles:
					self.titles[number] = edit.Unit(edit.TITLE, "", level=2, slide=number, part=self.name, node=box,
						pieces=pieces)
			elif box is not None and kind in ("outline", "subtitle", "text", ""):
				for child in box.children:
					if child.uri == TEXT and child.local == "list":
						self.list(child, 1, number)
					elif child.uri == TEXT and child.local in ("p", "h"):
						pieces, _objects = self.paragraphPieces(child)
						text = tidy(pieces.text)
						if text:
							self.units.append(edit.Unit(edit.ITEM if kind == "outline" else edit.PARAGRAPH, text,
								level=1 if kind == "outline" else 0, slide=number, part=self.name, node=child, pieces=pieces,
								box=box))
			else:
				self.frame(frame, number)
		notes = page.find(PRES, "notes")
		if notes is not None:
			for frame in notes.iter(DRAW, "frame"):
				if frame.get(PRES, "class") != "notes":
					continue
				box = frame.find(DRAW, "text-box")
				if box is None:
					continue
				pieces, texts = edit.Pieces(), []
				for p in box.iter(TEXT, "p"):
					one, _objects = self.paragraphPieces(p)
					if tidy(one.text):
						if pieces.items:
							pieces.fixed("\n", "the break between two paragraphs of the notes")
						pieces.items.extend(one.items)
						texts.append(tidy(one.text))
				unit = edit.Unit(edit.NOTES, "\n".join(texts), slide=number, part=self.name, node=box, pieces=pieces)
				self.notesBoxes[number] = unit
				if texts:
					self.units.append(unit)
				break

	def list(self, node, level, number):
		for item in node.children:
			if item.uri != TEXT or item.local not in ("list-item", "list-header"):
				continue
			for part in item.children:
				if part.uri == TEXT and part.local in ("p", "h"):
					pieces, _objects = self.paragraphPieces(part)
					text = tidy(pieces.text)
					if text:
						self.units.append(edit.Unit(edit.ITEM, text, level=level, slide=number, part=self.name, node=part,
							pieces=pieces, box=node))
				elif part.uri == TEXT and part.local == "list":
					self.list(part, level + 1, number)

	def frame(self, node, number):
		if node.local == "g":
			for child in node.children:
				if child.uri == DRAW and child.local in _FRAMES:
					self.frame(child, number)
			return
		if any(child.uri == DRAW and child.local == "image" for child in node.children):
			self.units.append(edit.Unit(edit.PICTURE, self.frameAlt(node), slide=number, part=self.name, node=node))

	def do_title(self, op, change):
		text = self.needText(op.text, "the new title")
		unit = self.titles.get(op.slide)
		if not 1 <= (op.slide or 0) <= len(self.pages):
			raise Refused(said(f"{self.ed.name} has no slide {op.slide}; it has {len(self.pages)}"))
		if unit is None:
			raise Refused(said(f"Slide {op.slide} has no title box, so VisionClaw cannot give it a title"))
		self.textBoxRewrite(unit.node, text, change)
		change.show(f"the title of slide {op.slide}", unit.text, tidy(text))
		if unit.text:
			change.expect.pairs.append((edit.model.HEADING, unit.text, edit.model.HEADING, tidy(text), 2))
		else:
			self.expectInsert(change, edit.model.HEADING, text, 2)

	def do_notes(self, op, change):
		text = self.needText(op.text, "the speaker notes")
		if not 1 <= (op.slide or 0) <= len(self.pages):
			raise Refused(said(f"{self.ed.name} has no slide {op.slide}; it has {len(self.pages)}"))
		unit = self.notesBoxes.get(op.slide)
		if unit is None:
			raise Refused(said(f"Slide {op.slide} has no speaker notes, and VisionClaw does not add a notes page. Add notes to "
				"it in LibreOffice Impress first, then ask again"))
		self.textBoxRewrite(unit.node, text, change)
		change.show(f"the speaker notes of slide {op.slide}", unit.text, tidy(text))
		if unit.text:
			change.expect.pairs.append((edit.model.NOTE, unit.text, edit.model.NOTE, tidy(text), None))
		else:
			self.expectInsert(change, edit.model.NOTE, text)

	def do_delete(self, op, change):
		unit = op.unit
		self.lineKinds(unit, "delete")
		# Every line of the text box the line is in, also inside lists: LibreOffice Impress writes each point of a slide as a
		# text:list of its own, one item each, in the box (read in its own file on 2026-12-16).
		box = unit.node
		while box is not None and box.local not in ("text-box", "custom-shape"):
			box = box.parent
		box = box if box is not None else unit.extra.get("box")
		lines = (list(box.iter(TEXT, "p")) + list(box.iter(TEXT, "h"))) if box is not None else []
		if len(lines) <= 1:
			raise Refused(said(f"It is the only line in its box on slide {unit.slide}. Change its words instead"))
		node = unit.node
		if node.parent is not None and node.parent.uri == TEXT and node.parent.local == "list-item":
			node = node.parent
			holder = node.parent
			items = [child for child in holder.children if child.uri == TEXT and child.local in ("list-item", "list-header")]
			if len(items) == 1 and holder.uri == TEXT and holder.local == "list":
				# The only item of its list: the list goes with it, so that no empty list is left.
				node = holder
		change.add(self.name, node.start, node.endEnd, b"")
		change.show(unit.where(), unit.text, "")
		self.expectDelete(change, unit)

	def do_add(self, op, change):
		text = self.needText(op.text)
		anchor = op.after or op.before
		if anchor is None or anchor.kind not in (edit.PARAGRAPH, edit.ITEM) or anchor.slide is None:
			raise Refused(said("Say after which line of which slide the new line goes"))
		node = anchor.node
		if node.parent is not None and node.parent.local == "list-item":
			item = node.parent
			tag = self.doc.data[node.start:node.startEnd]
			if tag.endswith(b"/>"):
				tag = tag[:-2].rstrip() + b">"
			new = (self.doc.data[item.start:item.startEnd] + tag + self.text(text) + b"</" + self.doc.data[node.start + 1:node.startEnd].split(None, 1)[0].rstrip(b"/>") + b">"
				+ self.doc.data[item.end:item.endEnd])
			at = item.endEnd if op.after is not None else item.start
		else:
			tag = self.doc.data[node.start:node.startEnd]
			if tag.endswith(b"/>"):
				tag = tag[:-2].rstrip() + b">"
			name = self.doc.data[node.start + 1:node.startEnd].split(None, 1)[0].rstrip(b"/>")
			new = tag + self.text(text) + b"</" + name + b">"
			at = node.endEnd if op.after is not None else node.start
		change.add(self.name, at, at, new)
		change.show(f"a line {'after' if op.after is not None else 'before'} {anchor.where()}", "", tidy(text))
		self.expectInsert(change, anchor.block, text)
