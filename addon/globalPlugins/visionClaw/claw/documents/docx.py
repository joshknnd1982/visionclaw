# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a Word document (.docx, .docm, .dotx) read from its own XML: headings by the style's name or outline
# level in styles.xml (a style's id is translated in a Word of another language: "berschrift1" is "heading 1"), lists
# with their numbers from numbering.xml, tables, footnotes and endnotes, comments with who wrote them, headers and
# footers, pictures with their alternative text, charts with their data, text boxes and equations. The text is what
# Word shows: deleted text of a tracked change is left out, inserted text is in, hidden text is left out, and a field's
# result is read, never its code. Nothing in the file is run (docs/PLAN-chatbot.md, Phase 2a). No NVDA imports.

import re

from . import charts, mathml, media, model
from .model import Address, Block, Document
from .safezip import Archive, localName

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
V = "urn:schemas-microsoft-com:vml"
O = "urn:schemas-microsoft-com:office:office"
DGM = "http://schemas.openxmlformats.org/drawingml/2006/diagram"
DC = "http://purl.org/dc/elements/1.1/"
EP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
KINDS = (".docx", ".docm", ".dotx", ".dotm")

_w = lambda name: f"{{{W}}}{name}"  # noqa: E731
_HEADING = re.compile(r"^heading\s*(\d)$", re.IGNORECASE)


def _on(node, name):
	"""Whether a property such as w:vanish is on: there, and not val=0 or false."""
	found = node.find(_w(name)) if node is not None else None
	return found is not None and found.get(_w("val"), "true").lower() not in ("0", "false", "off")


def _firstRowLook(table):
	"""Whether a table's style options mark its first row as a header row (w:tblLook: w:firstRow, or the older w:val, a
	number in hexadecimal whose bit 0x0020 is the first row): what Microsoft's own page on accessible Word documents tells
	a person to set, the Table Design tab's Header Row check box (read on support.microsoft.com on 2026-12-16)."""
	props = table.find(_w("tblPr"))
	look = props.find(_w("tblLook")) if props is not None else None
	if look is None:
		return False
	first = look.get(_w("firstRow"))
	if first is not None:
		return first.lower() in ("1", "true", "on")
	try:
		return bool(int(look.get(_w("val"), "0"), 16) & 0x0020)
	except ValueError:
		return False


def choice(node):
	"""What a reader takes of mc:AlternateContent: the first Choice, else the Fallback. Never both: Word writes the same
	text box or equation in each."""
	for part in node:
		if localName(part.tag) == "Choice":
			return list(part)
	for part in node:
		if localName(part.tag) == "Fallback":
			return list(part)
	return []


class Styles:
	"""The paragraph styles: their names, what they are based on, their outline level and their list."""

	def __init__(self, root):
		self.styles = {}
		self.default = ""
		if root is None:
			return
		for style in root.findall(_w("style")):
			if style.get(_w("type")) not in ("paragraph", None):
				continue
			ident = style.get(_w("styleId"), "")
			name = style.find(_w("name"))
			based = style.find(_w("basedOn"))
			ppr = style.find(_w("pPr"))
			outline = ppr.find(_w("outlineLvl")) if ppr is not None else None
			numPr = ppr.find(_w("numPr")) if ppr is not None else None
			self.styles[ident] = {
				"name": (name.get(_w("val"), "") if name is not None else "").strip(),
				"based": based.get(_w("val"), "") if based is not None else "",
				"outline": int(outline.get(_w("val"))) if outline is not None and (outline.get(_w("val")) or "").isdigit() else None,
				"numPr": _numPr(numPr),
			}
			if style.get(_w("default")) in ("1", "true"):
				self.default = ident

	def chain(self, ident):
		seen = []
		ident = ident or self.default
		if ident and ident not in self.styles:
			# A file without its styles (some programs write none) names Word's own styles by their English ids:
			# "Heading1", "Title".
			return [{"name": ident, "based": "", "outline": None, "numPr": None}]
		while ident and ident in self.styles and ident not in seen and len(seen) < 12:
			seen.append(ident)
			ident = self.styles[ident]["based"]
		return [self.styles[one] for one in seen]

	def name(self, ident):
		style = self.styles.get(ident or self.default)
		return style["name"] if style else ""

	def level(self, ident):
		"""A heading's level from its style: "heading 2" is 2, "Title" is 1, an outline level counts from 0."""
		for style in self.chain(ident):
			match = _HEADING.match(style["name"])
			if match:
				return int(match.group(1))
			if style["name"].lower() == "title":
				return 1
			if style["outline"] is not None and style["outline"] < 9:
				return style["outline"] + 1
		return 0

	def isTitle(self, ident):
		"""Whether a paragraph's style is Word's own Title, by its name, whatever the style's id is in this language."""
		return any(style["name"].lower() == "title" for style in self.chain(ident))

	def numPr(self, ident):
		for style in self.chain(ident):
			if style["numPr"]:
				return style["numPr"]
		return None


def _numPr(node):
	if node is None:
		return None
	ident = node.find(_w("numId"))
	level = node.find(_w("ilvl"))
	if ident is None:
		return None
	return (ident.get(_w("val"), "0"), int(level.get(_w("val"), "0")) if level is not None and (level.get(_w("val")) or "0").isdigit() else 0)


def _roman(number):
	found = ""
	for value, letters in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"),
			(10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
		while number >= value:
			found += letters
			number -= value
	return found


def counted(number, kind):
	"""A list's number as its format writes it."""
	if kind in ("lowerLetter", "upperLetter"):
		letters = model.column(max(number, 1))
		return letters.lower() if kind == "lowerLetter" else letters
	if kind in ("lowerRoman", "upperRoman"):
		roman = _roman(max(number, 1))
		return roman if kind == "lowerRoman" else roman.upper()
	if kind == "decimalZero":
		return f"{number:02d}"
	return str(number)


class Numbering:
	"""The numbers of Word's lists, counted as Word counts them: a list's levels share one count for each abstract
	list, a level below starts again after an item above, and a list that restarts says so."""

	def __init__(self, root):
		self.abstract = {}
		self.nums = {}
		self.counts = {}
		self.started = set()
		if root is None:
			return
		for node in root.findall(_w("abstractNum")):
			levels = {}
			for lvl in node.findall(_w("lvl")):
				ilvl = int(lvl.get(_w("ilvl"), "0") or 0)
				fmt = lvl.find(_w("numFmt"))
				text = lvl.find(_w("lvlText"))
				start = lvl.find(_w("start"))
				levels[ilvl] = (
					fmt.get(_w("val"), "decimal") if fmt is not None else "decimal",
					text.get(_w("val"), "") if text is not None else f"%{ilvl + 1}.",
					int(start.get(_w("val"), "1")) if start is not None and (start.get(_w("val")) or "").lstrip("-").isdigit() else 1)
			self.abstract[node.get(_w("abstractNumId"), "")] = levels
		for node in root.findall(_w("num")):
			ident = node.get(_w("numId"), "")
			abstract = node.find(_w("abstractNumId"))
			overrides = {}
			for override in node.findall(_w("lvlOverride")):
				start = override.find(_w("startOverride"))
				if start is not None and (start.get(_w("val")) or "").isdigit():
					overrides[int(override.get(_w("ilvl"), "0") or 0)] = int(start.get(_w("val")))
			self.nums[ident] = (abstract.get(_w("val"), "") if abstract is not None else "", overrides)

	def marker(self, numId, ilvl):
		"""An item's marker: its number as Word shows it ("1.", "a)", "1.2"), None for a bullet, or "" for none. A
		numId Word does not know, or 0, is no list: then False."""
		if numId in ("0", "") or numId not in self.nums:
			return False
		abstractId, overrides = self.nums[numId]
		levels = self.abstract.get(abstractId, {})
		fmt, text, start = levels.get(ilvl, ("decimal", f"%{ilvl + 1}.", 1))
		counts = self.counts.setdefault(abstractId, {})
		if numId not in self.started:
			self.started.add(numId)
			for level, value in overrides.items():
				counts[level] = value - 1
		counts[ilvl] = counts.get(ilvl, levels.get(ilvl, ("", "", 1))[2] - 1) + 1
		for deeper in list(counts):
			if deeper > ilvl:
				del counts[deeper]
		if fmt == "bullet":
			return None
		if fmt == "none":
			return ""

		def one(match):
			level = int(match.group(1)) - 1
			lfmt = levels.get(level, ("decimal", "", 1))[0]
			return counted(counts.get(level, levels.get(level, ("", "", 1))[2]), lfmt)

		return re.sub(r"%(\d)", one, text).strip() or None


class _Reader:
	def __init__(self, doc, archive, part, styles, numbering):
		self.doc = doc
		self.archive = archive
		self.part = part
		self.rels = archive.rels(part)
		self.styles = styles
		self.numbering = numbering
		self.headings = []
		self.number = 0
		self.notes = {"footnote": {}, "endnote": {}}
		self.noteOrder = []
		self.comments = {}
		self.hidden = False
		self.tracked = False

	# --- what a paragraph says ---

	def inline(self, node, out, objects):
		"""Walk the inside of a paragraph: text goes to out, pictures, charts, text boxes and shown equations to objects."""
		for child in node:
			name = localName(child.tag)
			if name == "r":
				if _on(child.find(_w("rPr")), "vanish"):
					self.hidden = True
					continue
				self.run(child, out, objects)
			elif name in ("hyperlink", "smartTag", "customXml", "fldSimple", "dir", "bdo", "moveTo"):
				self.inline(child, out, objects)
			elif name == "ins":
				self.tracked = True
				self.inline(child, out, objects)
			elif name in ("del", "moveFrom"):
				self.tracked = True
			elif name == "sdt":
				content = child.find(_w("sdtContent"))
				if content is not None:
					self.inline(content, out, objects)
			elif name == "oMath":
				line = mathml.tidy(mathml.ommlText(child))
				out.append(line)
				objects.append(("inlineMath", child))
			elif name == "oMathPara":
				objects.append(("math", child))
			elif name == "AlternateContent":
				holder = type(child)(child.tag)
				holder.extend(choice(child))
				self.inline(holder, out, objects)
			elif name in ("commentRangeStart",):
				objects.append(("comment", child.get(_w("id"), "")))

	def run(self, run, out, objects):
		for child in run:
			name = localName(child.tag)
			if name == "t":
				out.append(child.text or "")
			elif name == "tab":
				out.append("\t")
			elif name == "br":
				out.append(" " if child.get(_w("type")) in ("page", "column") else "\n")
			elif name == "cr":
				out.append("\n")
			elif name == "noBreakHyphen":
				out.append("-")
			elif name == "sym":
				code = child.get(_w("char"), "")
				try:
					value = int(code, 16)
					if value < 0xF000:
						out.append(chr(value))
				except ValueError:
					pass
			elif name == "drawing":
				objects.append(("drawing", child))
			elif name == "pict":
				objects.append(("pict", child))
			elif name == "object":
				objects.append(("object", child))
			elif name in ("footnoteReference", "endnoteReference"):
				kind = "footnote" if name.startswith("foot") else "endnote"
				ident = child.get(_w("id"), "")
				number = self.noteNumber(kind, ident)
				out.append(f"[{kind} {number}]")
				objects.append(("note", (kind, ident, number)))
			elif name == "commentReference":
				objects.append(("comment", child.get(_w("id"), "")))
			elif name == "AlternateContent":
				holder = type(child)(child.tag)
				holder.extend(choice(child))
				self.run(holder, out, objects)
			elif name == "oMath":
				out.append(mathml.tidy(mathml.ommlText(child)))

	def noteNumber(self, kind, ident):
		known = self.notes[kind]
		if ident not in known:
			known[ident] = len(known) + 1
		return known[ident]

	@staticmethod
	def tidy(pieces):
		text = "".join(pieces)
		lines = [" ".join(line.replace("\t", " ").split()) for line in text.split("\n")]
		return "\n".join(line for line in lines if line).strip()

	def plainText(self, container):
		"""All the text of a cell or a note, its paragraphs joined; what else is in it is passed over."""
		texts = []
		for paragraph in container.iter(_w("p")):
			out = []
			self.inline(paragraph, out, [])
			line = self.tidy(out)
			if line:
				texts.append(line)
		return " ".join(texts)

	def address(self, counted=True):
		if counted:
			self.number += 1
		return Address(headings=tuple(text for _level, text in self.headings), paragraph=self.number if counted else None)

	# --- the document's own order ---

	def walk(self, container, box=False):
		for child in container:
			name = localName(child.tag)
			if name == "p":
				self.paragraph(child, box)
			elif name == "tbl":
				self.table(child)
			elif name == "sdt":
				content = child.find(_w("sdtContent"))
				if content is not None:
					self.walk(content, box)
			elif name == "customXml":
				self.walk(child, box)
			elif name == "AlternateContent":
				holder = type(child)(child.tag)
				holder.extend(choice(child))
				self.walk(holder, box)

	def paragraph(self, node, box=False):
		ppr = node.find(_w("pPr"))
		styleNode = ppr.find(_w("pStyle")) if ppr is not None else None
		styleId = styleNode.get(_w("val"), "") if styleNode is not None else ""
		level = self.styles.level(styleId)
		outline = ppr.find(_w("outlineLvl")) if ppr is not None else None
		if outline is not None and (outline.get(_w("val")) or "").isdigit() and int(outline.get(_w("val"))) < 9:
			level = int(outline.get(_w("val"))) + 1
		numPr = _numPr(ppr.find(_w("numPr"))) if ppr is not None else None
		numPr = numPr or self.styles.numPr(styleId)
		out, objects = [], []
		self.inline(node, out, objects)
		text = self.tidy(out)
		marker = False
		if numPr:
			marker = self.numbering.marker(*numPr)
		address = block = None
		if text:
			if level and not box:
				if marker:
					text = f"{marker} {text}"
				self.headings = [(depth, words) for depth, words in self.headings if depth < level] + [(level, text)]
				address = self.address()
				block = self.doc.add(Block(model.HEADING, text, level=level, address=address,
					styleTitle=self.styles.isTitle(styleId) or None))
			elif marker is not False:
				address = self.address()
				block = self.doc.add(Block(model.ITEM, text, level=numPr[1] + 1, address=address, marker=marker or None,
					box=box or None))
			else:
				address = self.address()
				style = self.styles.name(styleId)
				block = self.doc.add(Block(model.PARAGRAPH, text, address=address,
					style=style if style.lower() not in ("normal", "") else None, box=box or None))
		where = address or Address(headings=tuple(words for _depth, words in self.headings), paragraph=self.number or None)
		for kind, thing in objects:
			if kind == "drawing":
				self.drawing(thing, where)
			elif kind == "pict":
				self.pict(thing, where)
			elif kind == "object":
				self.embedded(thing, where)
			elif kind == "math":
				for equation in (thing.findall(f"{{{mathml.M}}}oMath") or [thing]):
					line = mathml.tidy(mathml.ommlText(equation))
					if line:
						self.doc.add(Block(model.MATH, line, address=where, math={"omml": mathml.source(equation)}))
			elif kind == "note":
				self.noteOrder.append((thing, where))
			elif kind == "comment":
				self.comments.setdefault(thing, (where, text))
			elif kind == "inlineMath" and block is not None:
				# The equation's line is in the paragraph's text; its source goes with the paragraph.
				block.math = (block.math or []) + [mathml.source(thing)]

	def table(self, node):
		rows, header = [], 0
		for tr in self.rowsOf(node):
			trPr = tr.find(_w("trPr"))
			if trPr is not None and _on(trPr, "tblHeader") and header == len(rows):
				header += 1
			cells = []
			for tc in self.cellsOf(tr):
				tcPr = tc.find(_w("tcPr"))
				span = tcPr.find(_w("gridSpan")) if tcPr is not None else None
				merge = tcPr.find(_w("vMerge")) if tcPr is not None else None
				text = self.plainText(tc)
				if merge is not None and merge.get(_w("val"), "continue") != "restart":
					text = ""
				cells.append(text)
				width = int(span.get(_w("val"), "1")) if span is not None and (span.get(_w("val")) or "").isdigit() else 1
				cells.extend([""] * (width - 1))
			if cells:
				rows.append(cells)
		if not rows:
			return
		widest = max(len(row) for row in rows)
		for row in rows:
			row.extend([""] * (widest - len(row)))
		address = Address(headings=tuple(text for _level, text in self.headings), paragraph=self.number or None)
		self.doc.add(Block(model.TABLE, f"A table of {len(rows)} rows and {widest} columns", address=address, rows=rows,
			headerRows=header or 1, headerSaid=bool(header), headerStyled=_firstRowLook(node)))

	@staticmethod
	def rowsOf(node):
		for child in node:
			name = localName(child.tag)
			if name == "tr":
				yield child
			elif name in ("sdt", "customXml"):
				content = child.find(_w("sdtContent")) if name == "sdt" else child
				if content is not None:
					yield from _Reader.rowsOf(content)

	@staticmethod
	def cellsOf(node):
		for child in node:
			name = localName(child.tag)
			if name == "tc":
				yield child
			elif name in ("sdt", "customXml"):
				content = child.find(_w("sdtContent")) if name == "sdt" else child
				if content is not None:
					yield from _Reader.cellsOf(content)

	# --- what is not text ---

	def drawing(self, node, where):
		for holder in node:
			props = holder.find(f"{{{WP}}}docPr")
			alt = ""
			name = ""
			if props is not None:
				alt = (props.get("descr") or props.get("title") or "").strip()
				name = props.get("name", "")
				if props.get("hidden") in ("1", "true"):
					continue
			data = holder.find(f"{{{A}}}graphic/{{{A}}}graphicData")
			if data is None:
				continue
			self.graphic(data, alt, name, where)

	def graphic(self, data, alt, name, where):
		uri = data.get("uri", "")
		if uri.endswith("/picture"):
			self.doc.add(Block(model.PICTURE, alt, address=where, picture={"name": name, "part": media.blipPart(data, self.rels)}))
		elif uri.endswith("/chart"):
			ref = data.find(f"{{{C}}}chart")
			ident = ref.get(f"{{{R}}}id") if ref is not None else None
			self.chart(ident, alt, where)
		elif uri.endswith("/diagram"):
			self.diagram(data, alt, where)
		else:
			boxes = list(data.iter(_w("txbxContent")))
			for box in boxes:
				self.walk(box, box=True)
			pictures = [node for node in data.iter() if localName(node.tag) == "pic"]
			for picture in pictures:
				props = next((node for node in picture.iter() if localName(node.tag) == "cNvPr"), None)
				words = (props.get("descr") or props.get("title") or "").strip() if props is not None else ""
				self.doc.add(Block(model.PICTURE, words, address=where, picture={"name": props.get("name", "") if props is not None else "",
					"part": media.blipPart(picture, self.rels)}))
			for chart in data.iter(f"{{{C}}}chart"):
				self.chart(chart.get(f"{{{R}}}id"), "", where)
			if not boxes and not pictures and alt:
				self.doc.add(Block(model.PICTURE, alt, address=where, picture={"name": name, "shape": True}))

	def chart(self, ident, alt, where):
		target = self.rels.get(ident, ("", None, None))[1] if ident else None
		found = model.Chart()
		if target and self.archive.has(target):
			try:
				found = charts.ooxml(self.archive.xml(target))
			except model.DocumentError:
				self.doc.warn("A chart in it could not be read.")
		if alt and not found.title:
			found.title = alt
		self.doc.add(Block(model.CHART, found.summary(), address=where, chart=found, alt=alt or None))

	def diagram(self, data, alt, where):
		ids = data.find(f"{{{DGM}}}relIds")
		target = self.rels.get(ids.get(f"{{{R}}}dm"), ("", None, None))[1] if ids is not None else None
		words = []
		if target and self.archive.has(target):
			try:
				root = self.archive.xml(target)
				for point in root.iter(f"{{{DGM}}}pt"):
					text = " ".join("".join(node.text or "" for node in point.iter(f"{{{A}}}t")).split())
					if text:
						words.append(text)
			except model.DocumentError:
				pass
		self.doc.add(Block(model.PICTURE, alt or "A SmartArt diagram", address=where, picture={"diagram": True}))
		for text in words:
			self.doc.add(Block(model.ITEM, text, level=1, address=where, marker=None, diagram=True))

	def pict(self, node, where):
		for box in node.iter(_w("txbxContent")):
			self.walk(box, box=True)
		for shape in node.iter(f"{{{V}}}shape"):
			image = shape.find(f"{{{V}}}imagedata")
			if image is None:
				continue
			alt = (shape.get("alt") or image.get(f"{{{O}}}title") or "").strip()
			self.doc.add(Block(model.PICTURE, alt, address=where, picture={"vml": True}))

	def embedded(self, node, where):
		ole = node.find(f"{{{O}}}OLEObject")
		program = ole.get("ProgID", "") if ole is not None else ""
		shape = node.find(f"{{{V}}}shape")
		alt = (shape.get("alt") or "").strip() if shape is not None else ""
		said = f"An embedded {program} object" if program else "An embedded object"
		self.doc.add(Block(model.PICTURE, alt or said, address=where, picture={"object": program}))

	# --- notes, comments, headers and footers ---

	def noteTexts(self, part, kind):
		root = self.archive.maybe(part)
		found = {}
		if root is None:
			return found
		for note in root.findall(_w(kind)):
			if note.get(_w("type")) in ("separator", "continuationSeparator", "continuationNotice"):
				continue
			found[note.get(_w("id"), "")] = self.plainText(note)
		return found

	def ending(self):
		texts = {
			"footnote": self.noteTexts(self.archive.relOf(self.part, "footnotes"), "footnote"),
			"endnote": self.noteTexts(self.archive.relOf(self.part, "endnotes"), "endnote"),
		}
		for (kind, ident, number), where in self.noteOrder:
			text = texts[kind].get(ident, "")
			if text:
				self.doc.add(Block(model.NOTE, text, address=where, role=kind, number=number))
		part = self.archive.relOf(self.part, "comments")
		root = self.archive.maybe(part)
		if root is not None:
			for comment in root.findall(_w("comment")):
				ident = comment.get(_w("id"), "")
				text = self.plainText(comment)
				if not text:
					continue
				where, about = self.comments.get(ident, (Address(), ""))
				self.doc.add(Block(model.COMMENT, text, address=where, author=comment.get(_w("author"), "") or None,
					about=about[:120] or None))
		seen = set()
		for _ident, (kind, target, _external) in self.rels.items():
			role = "header" if kind.endswith("/header") else "footer" if kind.endswith("/footer") else ""
			if not role or not target or not self.archive.has(target):
				continue
			text = self.plainText(self.archive.xml(target))
			if text and (role, text) not in seen:
				seen.add((role, text))
				self.doc.add(Block(model.NOTE, text, address=Address(), role=role))


def mainPart(archive, fallback):
	"""The document's main part, as the package's own relationships name it."""
	for kind, target, _external in archive.rels("").values() if archive.has("_rels/.rels") else ():
		if target and kind.endswith("/officeDocument"):
			return target
	return fallback


def properties(archive, doc):
	"""The title the file gives itself, and what the program counted when it saved it."""
	core = archive.maybe("docProps/core.xml")
	if core is not None:
		title = core.find(f"{{{DC}}}title")
		if title is not None and (title.text or "").strip():
			doc.title = title.text.strip()
		creator = core.find(f"{{{DC}}}creator")
		if creator is not None and (creator.text or "").strip():
			doc.info["author"] = creator.text.strip()
	app = archive.maybe("docProps/app.xml")
	if app is not None:
		for field, key in (("Pages", "pagesSaved"), ("Words", "wordsSaved"), ("Slides", "slidesSaved"), ("HiddenSlides", "hiddenSaved")):
			node = app.find(f"{{{EP}}}{field}")
			if node is not None and (node.text or "").strip().isdigit():
				doc.info[key] = int(node.text.strip())


def read(path, name, stop=None):
	doc = Document(path, "docx", "")
	with Archive(path, name, "Word") as archive:
		part = mainPart(archive, "word/document.xml")
		root = archive.xml(part)
		body = root.find(_w("body"))
		if body is None:
			raise model.DocumentError(f"{name} has no body of text: it may be damaged.")
		styles = Styles(archive.maybe(archive.relOf(part, "styles")))
		numbering = Numbering(archive.maybe(archive.relOf(part, "numbering")))
		reader = _Reader(doc, archive, part, styles, numbering)
		model.check(stop)
		reader.walk(body)
		model.check(stop)
		reader.ending()
		properties(archive, doc)
	# Its own title, else its first paragraph in Word's Title style, else its file's name: a first heading is often
	# "Introduction", which names no document.
	if not doc.title:
		first = next((block.text for block in doc.blocks if block.kind == model.HEADING and block.get("styleTitle")), "")
		doc.title = first or name
	doc.info["outline"] = [(block.level, block.text) for block in doc.blocks if block.kind == model.HEADING]
	if reader.tracked:
		doc.warn("It has tracked changes that are not accepted yet: it was read as if they were accepted.")
	if reader.hidden:
		doc.warn("It has hidden text, which was left out.")
	return doc
