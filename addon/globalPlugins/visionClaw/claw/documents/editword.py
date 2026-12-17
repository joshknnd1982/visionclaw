# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a Word document (.docx) edited in the bytes of word/document.xml, and of word/styles.xml only where a
# heading needs a style the document does not have (Phase 7b of docs/PLAN-chatbot.md). The places are found as the Phase
# 2a reader (docx.py) reads them: headings by the style's name in styles.xml (a style's id is translated in a Word of
# another language), lists by numbering.xml, hidden and deleted text left out, a field's result read but never changed.
# What a change would lose is refused with a sentence: a rewrite of a paragraph with a link, a footnote, a comment, a
# field, a picture, an equation or tracked changes; a delete of one with a comment, a footnote or a section's settings.
# What Word's own XML is, was read in the ECMA-376 schema's element order (pPr: pStyle first; the body's sectPr last) and
# in the files Word and LibreOffice write. No NVDA imports.

import re

from . import docx, edit, xmlspans
from .edit import Refused, said, tidy
from .editbase import PackageEngine

W = docx.W
WP = docx.WP
A = docx.A
MC = docx.MC
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
XML = "http://www.w3.org/XML/1998/namespace"
WPS = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"

# What a rewrite or a delete would lose, by the element that holds it, as the user hears it.
_REWRITE_LOSES = (
	("hyperlink", "a link"), ("footnoteReference", "a footnote"), ("endnoteReference", "an endnote"),
	("commentRangeStart", "a comment"), ("commentReference", "a comment"), ("fldChar", "a field"), ("fldSimple", "a field"),
	("instrText", "a field"), ("drawing", "a picture or another object"), ("pict", "a picture or another object"),
	("object", "a picture or another object"), ("ins", "tracked changes"), ("del", "tracked changes"),
	("moveFrom", "tracked changes"), ("moveTo", "tracked changes"), ("oMath", "an equation"), ("oMathPara", "an equation"),
	("sdt", "a content control"),
)
_DELETE_LOSES = (
	("footnoteReference", "a footnote"), ("endnoteReference", "an endnote"), ("commentRangeStart", "a comment"),
	("commentReference", "a comment"), ("sectPr", "the settings of a section of the document"),
	("ins", "tracked changes"), ("del", "tracked changes"),
)
# A run property that would change what a new paragraph is, not only how it looks, is not copied to it.
_NOT_COPIED = ("rStyle", "vanish", "specVanish", "webHidden")
_SIZES = {1: 32, 2: 28, 3: 26, 4: 24, 5: 24, 6: 24}


def _joined(reasons):
	reasons = list(dict.fromkeys(reasons))
	if len(reasons) == 1:
		return reasons[0]
	return ", ".join(reasons[:-1]) + " and " + reasons[-1]


class _Ctx:
	"""What a walk through a paragraph's inside is in: a field's result, a field of its own (fldSimple), a tracked
	insertion."""

	def __init__(self):
		self.fields = []
		self.simple = 0
		self.tracked = 0

	@property
	def fixed(self):
		if self.tracked:
			return "a tracked change"
		if self.simple or any(self.fields):
			return "a field"
		return ""


class Word(PackageEngine):
	kindName = "a Word document"

	def __init__(self, ed):
		super().__init__(ed)
		self.main = self.mainPart("word/document.xml")
		self.doc = self.part(self.main)
		self.w = self.doc.prefix(W)
		self.stylesName = self.relOf(self.main, "styles")
		numberingName = self.relOf(self.main, "numbering")
		stylesTree = self.tree(self.stylesName) if self.stylesName and self.package.has(self.stylesName) else None
		self.styles = docx.Styles(stylesTree)
		self.numbering = docx.Numbering(self.tree(numberingName) if numberingName and self.package.has(numberingName) else None)
		self.body = self.doc.root.find(W, "body")
		if self.body is None:
			raise Refused(said(f"{ed.name} has no body of text"))
		self.headings = []
		self.noteNumbers = {"footnote": {}, "endnote": {}}
		self.walk(self.body)

	# --- Names ---

	def q(self, local):
		return f"{self.w}:{local}" if self.w else local

	def tag(self, local, attrs="", inner=None):
		name = self.q(local)
		if inner is None:
			return f"<{name}{attrs}/>"
		return f"<{name}{attrs}>{inner}</{name}>"

	# --- The places ---

	def walk(self, container, box=False):
		for child in container.children:
			if child.uri == W and child.local == "p":
				self.paragraph(child, box)
			elif child.uri == W and child.local == "tbl":
				self.table(child)
			elif child.uri == W and child.local == "sdt":
				content = child.find(W, "sdtContent")
				if content is not None:
					self.walk(content, box)
			elif child.uri == W and child.local == "customXml":
				self.walk(child, box)
			elif child.uri == MC and child.local == "AlternateContent":
				self.walk(self.choice(child), box)

	@staticmethod
	def choice(node):
		"""Of mc:AlternateContent, what the reader takes: the first Choice, else the Fallback."""
		for child in node.children:
			if child.uri == MC and child.local == "Choice":
				return child
		for child in node.children:
			if child.uri == MC and child.local == "Fallback":
				return child
		return node

	def styleOf(self, p):
		ppr = p.find(W, "pPr")
		style = ppr.find(W, "pStyle") if ppr is not None else None
		return ppr, (style.get(W, "val", "") if style is not None else "")

	def paragraph(self, p, box=False, table=False):
		ppr, styleId = self.styleOf(p)
		level = self.styles.level(styleId)
		outline = ppr.find(W, "outlineLvl") if ppr is not None else None
		if outline is not None and (outline.get(W, "val") or "").isdigit() and int(outline.get(W, "val")) < 9:
			level = int(outline.get(W, "val")) + 1
		numNode = ppr.find(W, "numPr") if ppr is not None else None
		numPr = None
		if numNode is not None:
			ident, lvl = numNode.find(W, "numId"), numNode.find(W, "ilvl")
			if ident is not None:
				numPr = (ident.get(W, "val", "0"), int(lvl.get(W, "val", "0")) if lvl is not None and (lvl.get(W, "val") or "0").isdigit() else 0)
		numPr = numPr or self.styles.numPr(styleId)
		pieces = edit.Pieces()
		objects = []
		self.inline(p, pieces, objects, _Ctx())
		text = tidy(pieces.text)
		marker = self.numbering.marker(*numPr) if numPr else False
		unit = None
		if text and not table:
			if level and not box:
				shown = f"{marker} {text}" if marker else text
				self.headings = [(depth, words) for depth, words in self.headings if depth < level] + [(level, shown)]
				unit = edit.Unit(edit.HEADING, shown, level=level, headings=[words for _d, words in self.headings[:-1]],
					part=self.main, node=p, pieces=pieces, marker=marker or "")
			elif marker is not False:
				unit = edit.Unit(edit.ITEM, text, level=numPr[1] + 1, headings=[w for _d, w in self.headings], part=self.main,
					node=p, pieces=pieces, list=numPr[0])
			else:
				unit = edit.Unit(edit.PARAGRAPH, text, headings=[w for _d, w in self.headings], part=self.main, node=p,
					pieces=pieces)
				if box:
					unit.extra["locked"] = "is in a text box, which VisionClaw does not change"
			self.units.append(unit)
		elif text and table:
			unit = edit.Unit(edit.PARAGRAPH, text, headings=[w for _d, w in self.headings], table=True, part=self.main,
				node=p, pieces=pieces)
			self.units.append(unit)
		for kind, thing in objects:
			if kind == "drawing":
				self.drawing(thing)
			elif kind == "pict":
				for content in thing.iter(W, "txbxContent"):
					self.boxes(content)
		return unit

	def table(self, tbl):
		for p in tbl.iter(W, "p"):
			self.paragraph(p, table=True)

	def boxes(self, content):
		for p in content.iter(W, "p"):
			self.paragraph(p, box=True)

	def drawing(self, node):
		for holder in node.children:
			props = holder.find(WP, "docPr")
			if props is not None and props.get("", "hidden") in ("1", "true"):
				continue
			graphic = holder.find(A, "graphic")
			data = graphic.find(A, "graphicData") if graphic is not None else None
			if data is None:
				continue
			uri = data.get("", "uri", "")
			if uri.endswith("/picture"):
				alt = ((props.get("", "descr") or props.get("", "title") or "") if props is not None else "").strip()
				inner = [one for one in data.iter(PIC, "cNvPr")]
				unit = edit.Unit(edit.PICTURE, alt, headings=[w for _d, w in self.headings], part=self.main, node=props,
					also=inner)
				if props is None:
					unit.extra["locked"] = "has no place for alternative text"
				self.units.append(unit)
			else:
				for content in data.iter(W, "txbxContent"):
					self.boxes(content)

	# --- A paragraph's inside, as the reader reads it ---

	def inline(self, node, pieces, objects, ctx):
		for child in node.children:
			if child.uri == W:
				name = child.local
				if name == "r":
					rpr = child.find(W, "rPr")
					if rpr is not None and self.on(rpr.find(W, "vanish")):
						continue
					self.run(child, pieces, objects, ctx)
				elif name in ("hyperlink", "smartTag", "customXml", "dir", "bdo", "moveTo"):
					self.inline(child, pieces, objects, ctx)
				elif name == "fldSimple":
					ctx.simple += 1
					self.inline(child, pieces, objects, ctx)
					ctx.simple -= 1
				elif name == "ins":
					ctx.tracked += 1
					self.inline(child, pieces, objects, ctx)
					ctx.tracked -= 1
				elif name == "sdt":
					content = child.find(W, "sdtContent")
					if content is not None:
						self.inline(content, pieces, objects, ctx)
			elif child.uri == M and child.local == "oMath":
				from . import mathml
				pieces.fixed(self.mathLine(child), "an equation")
			elif child.uri == MC and child.local == "AlternateContent":
				self.inline(self.choice(child), pieces, objects, ctx)

	def mathLine(self, node):
		"""An equation's line as the reader says it, read from the same bytes."""
		import xml.etree.ElementTree as ElementTree
		from . import mathml
		raw = self.doc.data[node.start:node.endEnd]
		try:
			holder = ElementTree.fromstring(b'<x xmlns:m="' + M.encode() + b'">' + self.withPrefix(raw) + b"</x>")
			return mathml.tidy(mathml.ommlText(holder[0]))
		except Exception:
			return "an equation"

	def withPrefix(self, raw):
		return raw

	@staticmethod
	def on(node):
		if node is None:
			return False
		return node.get(W, "val", "true") not in ("0", "false", "off")

	def run(self, run, pieces, objects, ctx):
		for child in run.children:
			if child.uri == MC and child.local == "AlternateContent":
				self.run(self.choice(child), pieces, objects, ctx)
				continue
			if child.uri == M and child.local == "oMath":
				pieces.fixed(self.mathLine(child), "an equation")
				continue
			if child.uri != W:
				continue
			name = child.local
			if name == "t":
				if child.empty:
					continue
				holder = self.textHolder(child)
				if ctx.fixed:
					pieces.fixed(holder.text, ctx.fixed)
				else:
					pieces.chars(holder)
			elif name == "tab":
				pieces.atom("\t", self.main, child.start, child.endEnd)
			elif name == "br":
				pieces.atom(" " if child.get(W, "type") in ("page", "column") else "\n", self.main, child.start, child.endEnd)
			elif name == "cr":
				pieces.atom("\n", self.main, child.start, child.endEnd)
			elif name == "noBreakHyphen":
				pieces.fixed("-", "a hyphen that does not break")
			elif name == "sym":
				try:
					value = int(child.get(W, "char", ""), 16)
					if value < 0xF000:
						pieces.fixed(chr(value), "a symbol")
				except ValueError:
					pass
			elif name == "fldChar":
				kind = child.get(W, "fldCharType", "")
				if kind == "begin":
					ctx.fields.append(False)
				elif kind == "separate" and ctx.fields:
					ctx.fields[-1] = True
				elif kind == "end" and ctx.fields:
					ctx.fields.pop()
			elif name in ("footnoteReference", "endnoteReference"):
				kind = "footnote" if name.startswith("foot") else "endnote"
				ident = child.get(W, "id", "")
				known = self.noteNumbers[kind]
				if ident not in known:
					known[ident] = len(known) + 1
				pieces.fixed(f"[{kind} {known[ident]}]", f"a {kind}'s mark")
			elif name in ("drawing", "pict", "object"):
				objects.append((name, child))

	def textHolder(self, node):
		text, _offsets = xmlspans.unescape(self.doc.data[node.startEnd:node.end], node.startEnd)

		def write(newText, change):
			change.add(self.main, node.startEnd, node.end, xmlspans.escape(newText).encode("utf-8"))
			if newText != newText.strip() and node.get(XML, "space") != "preserve":
				tag = self.doc.data[node.start:node.startEnd]
				change.add(self.main, node.start, node.startEnd, xmlspans.setAttr(tag, "xml:space", "preserve"))

		return edit.Holder(text, write)

	def pieces(self, unit):
		return unit.extra["pieces"]

	# --- Bits of XML ---

	def runs(self, text, rpr=b""):
		"""One run with the text: a tab as w:tab, a line end as w:br, every stretch with its spaces kept."""
		inner = []
		for at, line in enumerate(text.split("\n")):
			if at:
				inner.append(self.tag("br"))
			for count, piece in enumerate(line.split("\t")):
				if count:
					inner.append(self.tag("tab"))
				if piece:
					inner.append(self.tag("t", ' xml:space="preserve"', xmlspans.escape(piece)))
		return b"<" + self.q("r").encode() + b">" + rpr + "".join(inner).encode("utf-8") + b"</" + self.q("r").encode() + b">"

	def textRuns(self, p):
		"""The runs of a paragraph that hold text a person sees, in order."""
		found = []
		for run in p.iter(W, "r"):
			if run.inside(W, "del") is not None or run.inside(W, "txbxContent") is not None:
				continue
			if any(t.uri == W and t.local == "t" and not t.empty for t in run.children):
				found.append(run)
		return found

	def rprOf(self, run):
		rpr = run.find(W, "rPr") if run is not None else None
		if rpr is None:
			return b""
		drop = [(child.start, child.endEnd) for child in rpr.children if child.uri == W and child.local in _NOT_COPIED]
		raw = self.doc.data[rpr.start:rpr.endEnd]
		for start, end in sorted(drop, reverse=True):
			raw = raw[:start - rpr.start] + raw[end - rpr.start:]
		return raw

	def pprCopy(self, p, drop=("sectPr", "numPr", "outlineLvl")):
		ppr = p.find(W, "pPr")
		if ppr is None:
			return b""
		cut = [(child.start, child.endEnd) for child in ppr.children if child.uri == W and child.local in drop]
		raw = self.doc.data[ppr.start:ppr.endEnd]
		for start, end in sorted(cut, reverse=True):
			raw = raw[:start - ppr.start] + raw[end - ppr.start:]
		return raw

	def loses(self, p, table):
		found = []
		for node in p.iter():
			if node is p:
				continue
			for local, said_ in table:
				if node.local == local and node.uri in (W, M):
					if local == "sectPr" and node.inside(W, "pPr") is None:
						continue
					found.append(said_)
		return found

	# --- Operations ---

	def do_rewrite(self, op, change):
		unit = op.unit
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
			raise Refused(said(f"VisionClaw does not rewrite {unit.where()}"))
		self.notLocked(unit, "rewrite")
		text = self.needText(op.text)
		p = unit.node
		lost = self.loses(p, _REWRITE_LOSES)
		if lost:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} has {_joined(lost)} in it, which rewriting it "
				"would take away. VisionClaw can replace words in it instead"))
		ppr = p.find(W, "pPr")
		marks = b"".join(self.raw(self.doc, child) for child in p.children
			if child.uri == W and child.local in ("bookmarkStart", "bookmarkEnd"))
		runs = self.textRuns(p)
		new = marks + self.runs(text, self.rprOf(runs[0]) if runs else b"")
		change.add(self.main, ppr.endEnd if ppr is not None else p.startEnd, p.end, new)
		shown = (unit.extra.get("marker") + " " + text) if unit.kind == edit.HEADING and unit.extra.get("marker") else text
		change.show(unit.where(), unit.text, tidy(shown))
		self.expectPair(change, unit, shown, level=unit.level if unit.kind == edit.HEADING else None)

	def do_append(self, op, change):
		unit = op.unit
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
			raise Refused(said(f"VisionClaw does not add words to {unit.where()}"))
		self.notLocked(unit, "add words to")
		text = self.needText(op.text)
		p = unit.node
		runs = self.textRuns(p)
		change.add(self.main, p.end, p.end, self.runs(" " + text, self.rprOf(runs[-1]) if runs else b""))
		change.show(unit.where(), unit.text, tidy(unit.text + " " + text))
		self.expectPair(change, unit, unit.text + " " + text)

	def anchorEnd(self, unit):
		"""Where something added after a unit goes: after it, and after the items under it where it is an item."""
		last = unit
		if unit.kind == edit.ITEM:
			below = self.subItems(unit)
			if below:
				last = below[-1]
		return last.node.endEnd

	def bodyEnd(self):
		last = self.body.children[-1] if self.body.children else None
		if last is not None and last.uri == W and last.local == "sectPr":
			return last.start
		return self.body.end

	def bodyStart(self):
		for child in self.body.children:
			if child.uri == W and child.local in ("p", "tbl", "sdt"):
				return child.start
		return self.bodyEnd()

	def do_add(self, op, change):
		text = self.needText(op.text)
		anchor = op.after or op.before
		if anchor is not None:
			if anchor.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
				raise Refused(said(f"VisionClaw adds a paragraph only next to a paragraph, a heading or an item"))
			self.notLocked(anchor, "add next to")
			at = self.anchorEnd(anchor) if op.after is not None else anchor.node.start
			where = f"after {anchor.where()}" if op.after is not None else f"before {anchor.where()}"
		elif op.at == edit.START:
			at, where = self.bodyStart(), "at the start"
		else:
			at, where = self.bodyEnd(), "at the end"
		level = None
		if op.what == edit.HEADING:
			level = op.level or (anchor.level if anchor is not None and anchor.kind == edit.HEADING else 2)
			ppr = self.tag("pPr", "", self.tag("pStyle", f' {self.q("val")}="{self.headingStyle(level, change)}"')).encode()
			rpr = b""
		elif op.what == edit.ITEM:
			if anchor is None or anchor.kind != edit.ITEM:
				raise Refused(said("Say which item of the list the new item goes after"))
			ppr = self.pprCopy(anchor.node, drop=("sectPr",))
			runs = self.textRuns(anchor.node)
			rpr = self.rprOf(runs[0]) if len(runs) == 1 else b""
			level = anchor.level
		else:
			model_ = self.nearestParagraph(at)
			ppr = self.pprCopy(model_.node) if model_ is not None else b""
			runs = self.textRuns(model_.node) if model_ is not None else []
			rpr = self.rprOf(runs[0]) if len(runs) == 1 else b""
		p = self.q("p").encode()
		change.add(self.main, at, at, b"<" + p + b">" + ppr + self.runs(text, rpr) + b"</" + p + b">")
		kindSaid = {edit.HEADING: "a heading", edit.ITEM: "an item", edit.PARAGRAPH: "a paragraph"}[op.what]
		change.show(f"{kindSaid} {where}", "", tidy(text))
		self.expectInsert(change, edit.READER_KIND[op.what], text, level if op.what == edit.HEADING else None)

	def nearestParagraph(self, at):
		found = None
		for unit in self.units:
			if unit.kind == edit.PARAGRAPH and not unit.table and not unit.locked and unit.node.start < at:
				found = unit
		if found is None:
			found = next((unit for unit in self.units if unit.kind == edit.PARAGRAPH and not unit.table and not unit.locked), None)
		return found

	def do_delete(self, op, change):
		unit = op.unit
		if unit.kind not in (edit.PARAGRAPH, edit.HEADING, edit.ITEM):
			raise Refused(said(f"VisionClaw does not delete {unit.where()}"))
		self.notLocked(unit, "delete")
		p = unit.node
		if unit.kind == edit.ITEM and self.subItems(unit):
			raise Refused(said(f"The item {unit.text} has items under it. Delete those first, or say which one to delete"))
		lost = self.loses(p, _DELETE_LOSES)
		if lost:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} has {_joined(lost)} in it, which deleting it "
				"would break"))
		if len([child for child in self.body.iter(W, "p")]) <= 1:
			raise Refused(said(f"It is the only paragraph of {self.ed.name}, and a Word document needs one"))
		change.add(self.main, p.start, p.endEnd, b"")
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
		style = self.headingStyle(level, change)
		p = unit.node
		ppr = p.find(W, "pPr")
		pstyle = self.tag("pStyle", f' {self.q("val")}="{style}"').encode()
		if ppr is None:
			change.add(self.main, p.startEnd, p.startEnd, self.tag("pPr", "", self.tag("pStyle", f' {self.q("val")}="{style}"')).encode())
		elif ppr.empty:
			change.add(self.main, ppr.start, ppr.endEnd, self.tag("pPr", "", self.tag("pStyle", f' {self.q("val")}="{style}"')).encode())
		else:
			current = ppr.find(W, "pStyle")
			if current is not None:
				tag = self.doc.data[current.start:current.startEnd]
				change.add(self.main, current.start, current.startEnd, xmlspans.setAttr(tag, self.q("val"), style))
			else:
				change.add(self.main, ppr.startEnd, ppr.startEnd, pstyle)
			for child in ppr.children:
				if child.uri == W and child.local in ("outlineLvl", "numPr"):
					change.add(self.main, child.start, child.endEnd, b"")
		change.show(unit.where(), unit.text, unit.text)
		change.note(f"It is now a heading of level {level}.")
		self.expectPair(change, unit, unit.text, edit.READER_KIND[edit.HEADING], level)

	def headingStyle(self, level, change):
		"""The id of the document's own style for a heading of that level, found by the style's name; added to its styles
		where it has none."""
		for ident, style in self.styles.styles.items():
			if docx._HEADING.match(style["name"] or "") and int(docx._HEADING.match(style["name"]).group(1)) == level:
				return ident
		if not self.stylesName or not self.package.has(self.stylesName):
			raise Refused(said(f"{self.ed.name} has no styles of its own, so VisionClaw cannot make a heading in it"))
		part = self.part(self.stylesName)
		w = part.prefix(W)
		q = (lambda local: f"{w}:{local}") if w else (lambda local: local)
		ident = f"Heading{level}"
		while ident in self.styles.styles:
			ident += "VC"
		default = self.styles.default
		based = f'<{q("basedOn")} {q("val")}="{default}"/><{q("next")} {q("val")}="{default}"/>' if default else ""
		size = _SIZES[level]
		style = (f'<{q("style")} {q("type")}="paragraph" {q("styleId")}="{ident}"><{q("name")} {q("val")}="heading {level}"/>'
			f'{based}<{q("uiPriority")} {q("val")}="9"/><{q("qFormat")}/><{q("pPr")}><{q("keepNext")}/>'
			f'<{q("spacing")} {q("before")}="240" {q("after")}="60"/><{q("outlineLvl")} {q("val")}="{level - 1}"/></{q("pPr")}>'
			f'<{q("rPr")}><{q("b")}/><{q("bCs")}/><{q("sz")} {q("val")}="{size}"/><{q("szCs")} {q("val")}="{size}"/></{q("rPr")}>'
			f'</{q("style")}>')
		change.add(self.stylesName, part.root.end, part.root.end, style.encode("utf-8"))
		change.note(f"The document had no style for a heading of level {level}, so Word's own was added to its styles.")
		return ident

	def do_alt(self, op, change):
		unit = op.unit
		if unit.kind != edit.PICTURE:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is no picture"))
		if unit.locked:
			raise Refused(said(f"That picture {unit.locked}"))
		text = self.needText(op.text, "the alternative text")
		for node in [unit.node] + list(unit.extra.get("also") or ()):
			tag = self.doc.data[node.start:node.startEnd]
			change.add(self.main, node.start, node.startEnd, xmlspans.setAttr(tag, "descr", text))
		change.show(unit.where(), unit.text, text)
		self.expectPair(change, unit, text)


# The tidy of a heading's marker uses the reader's own rules.
_MARKER = re.compile(r"^\S+\s")
