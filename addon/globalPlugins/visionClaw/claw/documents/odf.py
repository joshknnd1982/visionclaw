# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - LibreOffice's own documents read from their XML (OpenDocument): a text document (.odt, .ott) with its
# headings, lists and their numbers, tables, footnotes, comments, headers and footers, pictures with their title and
# description, formulas and charts kept as objects inside it; a presentation (.odp, .otp) page by page with its titles,
# text, tables, pictures, speaker notes and hidden pages; a spreadsheet (.ods, .ots) with its sheets, each cell's value,
# the text LibreOffice shows for it, its formula, merged cells and hidden sheets, rows and columns. A sheet can say that
# a row or a cell repeats a million times: an empty one only moves the count on, and one with something in it is kept
# at most model.MAX_REPEAT times. A macro is never run (docs/PLAN-chatbot.md, Phase 2a). No NVDA imports.

import datetime
import posixpath
import re

from . import charts, mathml, media, model
from .model import Address, Block, Cell, Document
from .safezip import Archive, localName

OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
TABLE = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
DRAW = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
SVG = "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
PRES = "urn:oasis:names:tc:opendocument:xmlns:presentation:1.0"
STYLE = "urn:oasis:names:tc:opendocument:xmlns:style:1.0"
XLINK = "http://www.w3.org/1999/xlink"
DC = "http://purl.org/dc/elements/1.1/"
META = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
FO = "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
TEXT_KINDS = (".odt", ".ott", ".fodt")
SLIDE_KINDS = (".odp", ".otp")
SHEET_KINDS = (".ods", ".ots")
KINDS = (".odt", ".ott", ".odp", ".otp", ".ods", ".ots")
# More columns than this in one sheet are not kept.
MAX_COLUMNS = 1000
# Indexes repeat the headings and captions that are in the document itself: they are not read again.
_INDEXES = ("table-of-content", "alphabetical-index", "illustration-index", "table-index", "object-index",
	"user-index", "bibliography")


def _q(namespace, name):
	return f"{{{namespace}}}{name}"


def _int(text, default=1):
	return int(text) if text and text.isdigit() else default


def _tidy(text):
	lines = [" ".join(line.replace("\t", " ").split()) for line in text.split("\n")]
	return "\n".join(line for line in lines if line).strip()


def _numbered(number, kind):
	if kind in ("a", "A"):
		letters = model.column(max(number, 1))
		return letters.lower() if kind == "a" else letters
	if kind in ("i", "I"):
		from .docx import _roman
		roman = _roman(max(number, 1))
		return roman if kind == "i" else roman.upper()
	if kind == "":
		return ""
	return str(number)


class _Styles:
	"""What the documents' styles say: lists' numbering by level, pages and tables that are hidden."""

	def __init__(self, *roots):
		self.lists = {}
		self.hidden = set()
		self.parents = {}
		# Text styles that hide their text (Word's hidden text, once LibreOffice saved it).
		self.hiddenText = set()
		for root in roots:
			if root is None:
				continue
			for node in root.iter(_q(TEXT, "list-style")):
				levels = {}
				for level in node:
					name = localName(level.tag)
					depth = _int(level.get(_q(TEXT, "level")), 1)
					if name == "list-level-style-number":
						levels[depth] = ("number", level.get(_q(STYLE, "num-format"), "1"), level.get(_q(STYLE, "num-prefix"), ""),
							level.get(_q(STYLE, "num-suffix"), ""), _int(level.get(_q(TEXT, "start-value")), 1),
							_int(level.get(_q(TEXT, "display-levels")), 1))
					else:
						levels[depth] = ("bullet",)
				self.lists[node.get(_q(STYLE, "name"), "")] = levels
			for node in root.iter(_q(STYLE, "style")):
				self.parents[node.get(_q(STYLE, "name"), "")] = node.get(_q(STYLE, "parent-style-name"), "")
				for props in node:
					if props.get(_q(PRES, "visibility")) == "hidden" or props.get(_q(TABLE, "display")) == "false":
						self.hidden.add(node.get(_q(STYLE, "name"), ""))
					if props.get(_q(TEXT, "display")) == "none":
						self.hiddenText.add(node.get(_q(STYLE, "name"), ""))


	def isTitle(self, name):
		"""Whether a paragraph's style is the Title style, or made from it, as LibreOffice's automatic styles are."""
		seen = set()
		while name and name not in seen:
			if name == "Title":
				return True
			seen.add(name)
			name = self.parents.get(name, "")
		return False


class _Text:
	"""The body of a text document, a presentation's frames, or the inside of a cell: paragraphs as blocks."""

	def __init__(self, doc, archive, styles):
		self.doc = doc
		self.archive = archive
		self.styles = styles
		self.headings = []
		self.number = 0
		self.hiddenFound = False
		self.notes = []
		self.comments = []
		self.counts = {}
		self.lastCounts = {}
		self.unit = {}

	def address(self, counted=True):
		if counted and not self.unit:
			self.number += 1
		return Address(headings=tuple(text for _level, text in self.headings),
			paragraph=self.number if counted and not self.unit else None, **self.unit)

	def inline(self, node, out, objects):
		if node.text:
			out.append(node.text)
		for child in node:
			name = localName(child.tag)
			if name == "s":
				out.append(" " * _int(child.get(_q(TEXT, "c")), 1))
			elif name == "tab":
				out.append("\t")
			elif name == "line-break":
				out.append("\n")
			elif name == "note":
				citation = child.find(_q(TEXT, "note-citation"))
				number = "".join(citation.itertext()).strip() if citation is not None else ""
				kind = child.get(_q(TEXT, "note-class"), "footnote")
				out.append(f"[{kind} {number}]")
				objects.append(("note", (kind, number, child.find(_q(TEXT, "note-body")))))
			elif name == "annotation":
				objects.append(("comment", child))
			elif name in ("annotation-end", "soft-page-break", "bookmark", "bookmark-start", "bookmark-end",
					"reference-mark-start", "reference-mark-end", "change-start", "change-end", "change", "sequence-decls"):
				pass
			elif name in ("frame", "custom-shape", "g", "a") and child.tag.startswith(f"{{{DRAW}}}"):
				objects.append(("frame", child))
			elif name == "span" and child.get(_q(TEXT, "style-name"), "") in self.styles.hiddenText:
				# Hidden text is left out, as Word's is, and that is said.
				self.hiddenFound = True
			else:
				self.inline(child, out, objects)
			if child.tail:
				out.append(child.tail)

	def paragraphText(self, node):
		out, objects = [], []
		self.inline(node, out, objects)
		return _tidy("".join(out)), objects

	def walk(self, container, box=False):
		for child in container:
			name = localName(child.tag)
			if name == "h":
				self.heading(child, box)
			elif name == "p":
				self.paragraph(child, box)
			elif name == "list":
				self.list(child, 1, child.get(_q(TEXT, "style-name"), ""), box)
			elif name == "table" and child.tag.startswith(f"{{{TABLE}}}"):
				self.table(child)
			elif name == "section":
				self.walk(child, box)
			elif name in _INDEXES or name in ("tracked-changes", "forms", "sequence-decls", "variable-decls", "user-field-decls"):
				continue
			elif name in ("frame", "custom-shape", "g") and child.tag.startswith(f"{{{DRAW}}}"):
				self.frame(child, self.address(False))

	def heading(self, node, box=False):
		text, objects = self.paragraphText(node)
		level = _int(node.get(_q(TEXT, "outline-level")), 1)
		where = None
		if text:
			if not box:
				self.headings = [(depth, words) for depth, words in self.headings if depth < level] + [(level, text)]
			where = self.address()
			self.doc.add(Block(model.HEADING if not box else model.PARAGRAPH, text, level=level if not box else 0, address=where))
		self.after(objects, where or self.address(False), text)

	def paragraph(self, node, box=False, role=None):
		text, objects = self.paragraphText(node)
		where = None
		if text and not box and role is None and self.styles.isTitle(node.get(_q(TEXT, "style-name"), "")):
			# The document's own title, in the Title style: a heading over everything, as Word's Title is.
			self.headings = [(1, text)]
			where = self.address()
			self.doc.add(Block(model.HEADING, text, level=1, address=where, styleTitle=True))
			self.after(objects, where, text)
			return
		if text:
			where = self.address()
			self.doc.add(Block(model.PARAGRAPH, text, address=where, box=box or None, role=role))
		self.after(objects, where or self.address(False), text)

	def after(self, objects, where, text):
		for kind, thing in objects:
			if kind == "frame":
				self.frame(thing, where)
			elif kind == "note":
				noteKind, number, body = thing
				words = " ".join(self.paragraphText(p)[0] for p in body.iter() if localName(p.tag) in ("p", "h")) if body is not None else ""
				if words:
					self.notes.append(Block(model.NOTE, words, address=where, role=noteKind, number=_int(number, 0) or number))
			elif kind == "comment":
				creator = thing.find(_q(DC, "creator"))
				words = " ".join(self.paragraphText(p)[0] for p in thing if localName(p.tag) in ("p", "list"))
				if words:
					self.comments.append(Block(model.COMMENT, words, address=where,
						author=(creator.text or "").strip() or None if creator is not None else None, about=text[:120] or None))

	def marker(self, style, level, top):
		levels = self.styles.lists.get(style, {})
		spec = levels.get(level)
		if not spec or spec[0] == "bullet":
			return None
		counts = self.counts.setdefault(top, {})
		counts[level] = counts.get(level, spec[4] - 1) + 1
		for deeper in [depth for depth in counts if depth > level]:
			del counts[deeper]
		shown = []
		for depth in range(max(1, level - spec[5] + 1), level + 1):
			kind = levels.get(depth, ("number", "1"))[1] if depth in levels and levels[depth][0] == "number" else "1"
			shown.append(_numbered(counts.get(depth, 1), kind))
		return f"{spec[2]}{'.'.join(piece for piece in shown if piece)}{spec[3]}" or None

	def list(self, node, level, style, box, top=None):
		if top is None:
			top = id(node)
			if node.get(_q(TEXT, "continue-numbering")) == "true" and style in self.lastCounts:
				self.counts[top] = self.lastCounts[style]
		style = node.get(_q(TEXT, "style-name"), "") or style
		for item in node:
			if localName(item.tag) not in ("list-item", "list-header"):
				continue
			texts, objectsAll = [], []
			nested = []
			for part in item:
				name = localName(part.tag)
				if name in ("p", "h"):
					text, objects = self.paragraphText(part)
					if text:
						texts.append(text)
					objectsAll.extend(objects)
				elif name == "list":
					nested.append(part)
			where = None
			if texts:
				marker = self.marker(style, level, top) if localName(item.tag) == "list-item" else None
				where = self.address()
				self.doc.add(Block(model.ITEM, "\n".join(texts), level=level, address=where, marker=marker, box=box or None))
			self.after(objectsAll, where or self.address(False), " ".join(texts))
			for inner in nested:
				self.list(inner, level + 1, style, box, top)
		self.lastCounts[style] = self.counts.get(top, {})

	def table(self, node):
		rows, header = [], 0

		def collect(container, inHeader=False):
			nonlocal header
			for child in container:
				name = localName(child.tag)
				if name == "table-row":
					cells = []
					for cell in child:
						kind = localName(cell.tag)
						if kind not in ("table-cell", "covered-table-cell"):
							continue
						repeat = min(_int(cell.get(_q(TABLE, "number-columns-repeated")), 1), model.MAX_REPEAT)
						text = "" if kind == "covered-table-cell" else " ".join(
							self.paragraphText(p)[0] for p in cell if localName(p.tag) in ("p", "h"))
						cells.extend([text] * repeat)
						span = _int(cell.get(_q(TABLE, "number-columns-spanned")), 1)
						if span > 1 and kind == "table-cell":
							pass  # the covered cells after it are in the file and read as ""
					for _ in range(min(_int(child.get(_q(TABLE, "number-rows-repeated")), 1), model.MAX_REPEAT)):
						rows.append(list(cells))
						if inHeader:
							header += 1
				elif name in ("table-header-rows",):
					collect(child, True)
				elif name in ("table-rows", "table-row-group"):
					collect(child, inHeader)

		collect(node)
		while rows and not any(rows[-1]):
			rows.pop()
		if not rows:
			return
		widest = max(len(row) for row in rows)
		while widest and not any(row[widest - 1] if len(row) >= widest else "" for row in rows):
			widest -= 1
		for at, row in enumerate(rows):
			rows[at] = (row + [""] * widest)[:widest]
		self.doc.add(Block(model.TABLE, f"A table of {len(rows)} rows and {widest} columns", address=self.address(False),
			rows=rows, headerRows=header or 1, headerSaid=bool(header), name=node.get(_q(TABLE, "name"))))

	def frame(self, node, where):
		name = localName(node.tag)
		title = node.find(_q(SVG, "title"))
		desc = node.find(_q(SVG, "desc"))
		alt = ((desc.text or "").strip() if desc is not None else "") or ((title.text or "").strip() if title is not None else "")
		if name == "g":
			for child in node:
				if localName(child.tag) in ("frame", "custom-shape", "g"):
					self.frame(child, where)
			return
		if name == "custom-shape":
			texts = [self.paragraphText(p)[0] for p in node if localName(p.tag) in ("p", "h")]
			texts = [text for text in texts if text]
			for text in texts:
				self.doc.add(Block(model.PARAGRAPH, text, address=where, box=True))
			if not texts and alt:
				self.doc.add(Block(model.PICTURE, alt, address=where, picture={"shape": True}))
			return
		for child in node:
			kind = localName(child.tag)
			if kind == "image":
				self.doc.add(Block(model.PICTURE, alt, address=where, picture={"name": node.get(_q(DRAW, "name"), ""),
					"part": media.zipPart(child.get(_q(XLINK, "href")))}))
				return
			if kind == "object":
				self.embedded(child, alt, where)
				return
			if kind == "object-ole":
				self.doc.add(Block(model.PICTURE, alt or "An embedded object", address=where, picture={"object": True}))
				return
			if kind == "text-box":
				self.walk(child, box=True)
				return
			if kind == "table" and child.tag.startswith(f"{{{TABLE}}}"):
				self.table(child)
				return

	def embedded(self, node, alt, where):
		href = (node.get(_q(XLINK, "href")) or "").strip()
		folder = posixpath.normpath(href[2:] if href.startswith("./") else href)
		part = f"{folder}/content.xml"
		root = None
		if folder and not folder.startswith("..") and self.archive.has(part):
			try:
				root = self.archive.xml(part)
			except model.DocumentError:
				self.doc.warn("An object inside it could not be read.")
		if root is None:
			self.doc.add(Block(model.PICTURE, alt or "An embedded object", address=where, picture={"object": True}))
			return
		formula = next(iter(root.iter(f"{{{mathml.MATHML}}}math")), None)
		if formula is not None:
			line = mathml.tidy(mathml.mathmlText(formula))
			self.doc.add(Block(model.MATH, line or alt, address=where, math={"mathml": mathml.source(formula)}))
			return
		if next(iter(root.iter(_q(charts.CHART, "chart"))), None) is not None:
			found = charts.odf(root)
			if alt and not found.title:
				found.title = alt
			self.doc.add(Block(model.CHART, found.summary(), address=where, chart=found, alt=alt or None))
			return
		self.doc.add(Block(model.PICTURE, alt or "An embedded object", address=where, picture={"object": True}))

	def finish(self):
		for block in self.notes + self.comments:
			self.doc.add(block)
		self.notes, self.comments = [], []


def _locked(archive, name, program):
	"""A LibreOffice file saved with a password keeps its parts encrypted, which its manifest says."""
	if archive.has("META-INF/manifest.xml") and b"encryption-data" in archive.read("META-INF/manifest.xml"):
		# VisionClaw cannot open such a file with the password, so it does not ask for one.
		raise model.DocumentError(
			f"{name} is locked with a password, which VisionClaw cannot open. Open it in {program}, save a copy without "
			"the password, and attach that.")


def _meta(archive, doc):
	root = archive.maybe("meta.xml")
	if root is None:
		return
	title = next(iter(root.iter(_q(DC, "title"))), None)
	if title is not None and (title.text or "").strip():
		doc.title = title.text.strip()
	creator = next(iter(root.iter(_q(DC, "creator"))), None)
	if creator is not None and (creator.text or "").strip():
		doc.info["author"] = creator.text.strip()
	stats = next(iter(root.iter(_q(META, "document-statistic"))), None)
	if stats is not None and (stats.get(_q(META, "page-count")) or "").isdigit():
		doc.info["pagesSaved"] = int(stats.get(_q(META, "page-count")))


def readText(path, name, stop=None):
	doc = Document(path, "odt", "")
	with Archive(path, name, "LibreOffice Writer") as archive:
		_locked(archive, name, "LibreOffice Writer")
		root = archive.xml("content.xml")
		stylesRoot = archive.maybe("styles.xml")
		reader = _Text(doc, archive, _Styles(root, stylesRoot))
		body = next(iter(root.iter(_q(OFFICE, "text"))), None)
		if body is None:
			raise model.DocumentError(f"{name} has no text body: it may be another kind of LibreOffice file.")
		model.check(stop)
		reader.walk(body)
		reader.finish()
		seen = set()
		for page in stylesRoot.iter(_q(STYLE, "master-page")) if stylesRoot is not None else ():
			for part in page:
				role = localName(part.tag).split("-")[0]
				if role not in ("header", "footer"):
					continue
				text = " ".join(reader.paragraphText(p)[0] for p in part.iter() if localName(p.tag) in ("p", "h"))
				text = " ".join(text.split())
				if text and (role, text) not in seen:
					seen.add((role, text))
					doc.add(Block(model.NOTE, text, address=Address(), role=role))
		_meta(archive, doc)
		changes = next(iter(body.iter(_q(TEXT, "tracked-changes"))), None)
		if changes is not None and len(changes):
			doc.warn("It has tracked changes that are not accepted yet: it was read as if they were accepted.")
		if reader.hiddenFound:
			doc.warn("It has hidden text, which was left out.")
	if not doc.title:
		doc.title = next((block.text for block in doc.blocks if block.kind == model.HEADING and block.get("styleTitle")), "") or name
	doc.info["outline"] = [(block.level, block.text) for block in doc.blocks if block.kind == model.HEADING]
	return doc


_LENGTH = re.compile(r"^(-?[\d.]+)\s*(cm|mm|in|pt|pc|px)?$")
_MM = {"cm": 10.0, "mm": 1.0, "in": 25.4, "pt": 25.4 / 72, "pc": 25.4 / 6, "px": 25.4 / 96, None: 1.0}


def _length(text):
	match = _LENGTH.match((text or "").strip())
	if not match:
		return None
	try:
		return float(match.group(1)) * _MM[match.group(2)]
	except ValueError:
		return None


def readSlides(path, name, stop=None):
	doc = Document(path, "odp", "")
	slides = []
	with Archive(path, name, "LibreOffice Impress") as archive:
		_locked(archive, name, "LibreOffice Impress")
		root = archive.xml("content.xml")
		styles = _Styles(root, archive.maybe("styles.xml"))
		reader = _Text(doc, archive, styles)
		body = next(iter(root.iter(_q(OFFICE, "presentation"))), None)
		if body is None:
			raise model.DocumentError(f"{name} has no slides: it may be another kind of LibreOffice file.")
		pages = [page for page in body if localName(page.tag) == "page"]
		for number, page in enumerate(pages, 1):
			model.check(stop)
			reader.unit = {"slide": number}
			hidden = page.get(_q(DRAW, "style-name"), "") in styles.hidden or page.get(_q(PRES, "visibility")) == "hidden"
			frames = [child for child in page if localName(child.tag) in ("frame", "custom-shape", "g")]
			titles = [frame for frame in frames if frame.get(_q(PRES, "class")) == "title"]
			others = [frame for frame in frames if frame.get(_q(PRES, "class")) != "title"]
			band = 8.0  # millimetres: frames whose tops are this close stand side by side

			def place(frame, at):
				y, x = _length(frame.get(_q(SVG, "y"))), _length(frame.get(_q(SVG, "x")))
				return (0, int(y // band), x or 0, at) if y is not None else (1, 0, 0, at)

			others = [frame for _key, frame in sorted((place(frame, at), frame) for at, frame in enumerate(others))]
			title = ""
			where = Address(slide=number)
			for frame in titles:
				text = " ".join(reader.paragraphText(p)[0] for p in frame.iter() if localName(p.tag) in ("p", "h"))
				text = " ".join(text.split())
				if text:
					title = title or text
					doc.add(Block(model.HEADING, text, level=2, address=where, role="title"))
			for frame in others:
				kind = frame.get(_q(PRES, "class"), "")
				box = next((child for child in frame if localName(child.tag) == "text-box"), None)
				if box is not None and kind in ("outline", "subtitle", "text", ""):
					for child in box:
						childName = localName(child.tag)
						if childName == "list":
							reader.list(child, 1, child.get(_q(TEXT, "style-name"), ""), False)
						elif childName in ("p", "h"):
							items = kind == "outline"
							text, objects = reader.paragraphText(child)
							if text:
								doc.add(Block(model.ITEM if items else model.PARAGRAPH, text, level=1 if items else 0,
									address=where, marker=None, role="subtitle" if kind == "subtitle" else None))
							reader.after(objects, where, text)
				else:
					reader.frame(frame, where)
			for child in page:
				if localName(child.tag) == "annotation":
					creator = child.find(_q(DC, "creator"))
					words = " ".join(reader.paragraphText(p)[0] for p in child if localName(p.tag) == "p")
					if words:
						doc.add(Block(model.COMMENT, words, address=where,
							author=((creator.text or "").strip() or None) if creator is not None else None))
				if localName(child.tag) == "notes":
					texts = []
					for frame in child.iter(_q(DRAW, "frame")):
						if frame.get(_q(PRES, "class")) != "notes":
							continue
						texts.extend(text for text in (reader.paragraphText(p)[0] for p in frame.iter() if localName(p.tag) == "p") if text)
					if texts:
						doc.add(Block(model.NOTE, "\n".join(texts), address=where, role="notes"))
			reader.finish()
			slides.append((number, title, hidden))
		_meta(archive, doc)
	doc.info["slides"] = slides
	hidden = [str(number) for number, _title, hide in slides if hide]
	if hidden:
		said = hidden[0] if len(hidden) == 1 else ", ".join(hidden[:-1]) + " and " + hidden[-1]
		doc.warn(f"{'Slide' if len(hidden) == 1 else 'Slides'} {said} {'is' if len(hidden) == 1 else 'are'} hidden: "
			"not shown in a slide show.")
	doc.title = doc.title or next((title for _number, title, _hidden in slides if title), "") or name
	return doc


# --- Spreadsheets ---

_DURATION = re.compile(r"^-?P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?$")


def formula(text):
	"""A LibreOffice formula as a person writes it: of:=SUM([.B2:.B9]) is =SUM(B2:B9), [$Other.A1] is Other!A1."""
	text = (text or "").strip()
	text = re.sub(r"^(of|msoxl|ooow):", "", text)

	def plain(match):
		inside = match.group(1)
		parts = inside.split(":")
		said = []
		for part in parts:
			sheet, _dot, cell = part.rpartition(".")
			sheet = sheet.lstrip("$").strip("'")
			said.append(f"{sheet}!{cell}" if sheet else cell)
		return ":".join(said)

	return re.sub(r"\[([^\]]+)\]", plain, text)


def _cellValue(cell):
	"""(value, kind) of an OpenDocument cell from its own attributes."""
	kind = cell.get(_q(OFFICE, "value-type"), "")
	if kind in ("float", "percentage", "currency"):
		try:
			number = float(cell.get(_q(OFFICE, "value"), ""))
		except ValueError:
			return None, "text"
		return (int(number) if number == int(number) and abs(number) < 1e15 else number), "number"
	if kind == "date":
		raw = cell.get(_q(OFFICE, "date-value"), "")
		try:
			return datetime.datetime.fromisoformat(raw[:19]), "date"
		except ValueError:
			return raw, "date"
	if kind == "time":
		match = _DURATION.match(cell.get(_q(OFFICE, "time-value"), ""))
		if match:
			days, hours, minutes, seconds = (float(part) if part else 0 for part in match.groups())
			return datetime.timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds), "time"
		return None, "time"
	if kind == "boolean":
		return cell.get(_q(OFFICE, "boolean-value"), "") in ("true", "1"), "bool"
	return None, "text"


def readSheets(path, name, stop=None):
	doc = Document(path, "ods", "")
	sheets, names = [], []
	with Archive(path, name, "LibreOffice Calc") as archive:
		_locked(archive, name, "LibreOffice Calc")
		stylesRoot = archive.maybe("styles.xml")
		styles = _Styles(stylesRoot)
		reader = _Text(doc, archive, styles)
		cellsKept = 0
		full = False
		sheet = None
		depth = 0
		for event, node in archive.iterxml("content.xml"):
			tag = localName(node.tag)
			if event == "start":
				if tag == "table" and node.tag == _q(TABLE, "table") and sheet is None:
					sheet = {"name": node.get(_q(TABLE, "name"), f"Sheet {len(sheets) + 1}"), "style": node.get(_q(TABLE, "style-name"), ""),
						"cells": {}, "row": 0, "hiddenRows": set(), "hiddenCols": set(), "merges": [], "col": 0, "rowCells": {},
						"cols": 0, "frames": []}
					depth = 0
				elif tag == "table" and node.tag == _q(TABLE, "table"):
					depth += 1
				elif sheet is not None and depth == 0 and tag == "table-row":
					sheet["col"], sheet["rowCells"] = 0, {}
				continue
			if tag == "style" and node.tag == _q(STYLE, "style") and sheet is None:
				for props in node:
					if props.get(_q(TABLE, "display")) == "false":
						styles.hidden.add(node.get(_q(STYLE, "name"), ""))
				continue
			if tag == "named-range" and node.tag == _q(TABLE, "named-range"):
				names.append((node.get(_q(TABLE, "name"), ""), formula("[" + node.get(_q(TABLE, "cell-range-address"), "") + "]")))
				continue
			if sheet is None:
				continue
			if tag == "table" and node.tag == _q(TABLE, "table"):
				if depth:
					depth -= 1
					continue
				hidden = sheet["style"] in styles.hidden
				block = _sheetBlock(sheet, hidden)
				if block is not None:
					doc.add(block)
				for frame, where in sheet["frames"]:
					reader.frame(frame, where)
				sheets.append((sheet["name"], hidden, len(block.rows) if block is not None else 0, "sheet"))
				node.clear()
				sheet = None
				model.check(stop)
				continue
			if depth:
				continue
			if tag == "shapes" and node.tag == _q(TABLE, "shapes"):
				sheet["frames"].extend((frame, Address(sheet=sheet["name"])) for frame in node if localName(frame.tag) in ("frame", "g", "custom-shape"))
				continue
			if tag == "table-column" and node.tag == _q(TABLE, "table-column"):
				repeat = _int(node.get(_q(TABLE, "number-columns-repeated")), 1)
				if node.get(_q(TABLE, "visibility")) in ("collapse", "filter"):
					sheet["hiddenCols"].update(range(sheet["cols"] + 1, min(sheet["cols"] + repeat, MAX_COLUMNS) + 1))
				sheet["cols"] = min(sheet["cols"] + repeat, 10 ** 7)
			elif tag in ("table-cell", "covered-table-cell") and node.tag.startswith(f"{{{TABLE}}}"):
				repeat = _int(node.get(_q(TABLE, "number-columns-repeated")), 1)
				start = sheet["col"] + 1
				sheet["col"] += repeat
				if tag == "covered-table-cell" or full:
					node.clear()
					continue
				texts, objects = [], []
				for part in node:
					partName = localName(part.tag)
					if partName in ("p", "h"):
						text, more = reader.paragraphText(part)
						texts.append(text)
						objects.extend(more)
					elif partName == "annotation":
						objects.append(("comment", part))
					elif partName == "frame":
						objects.append(("frame", part))
				shown = "\n".join(texts).strip()
				written = formula(node.get(_q(TABLE, "formula"), ""))
				written = f"={written.lstrip('=')}" if written else ""
				value, kind = _cellValue(node)
				if objects:
					where = Address(sheet=sheet["name"], cells=model.ref(sheet["row"] + 1, start))
					sheet["frames"].extend((thing, where) for kind, thing in objects if kind == "frame")
					reader.after([(kind, thing) for kind, thing in objects if kind != "frame"], where, shown)
				if shown or written:
					if start > MAX_COLUMNS:
						node.clear()
						continue
					spanCols = _int(node.get(_q(TABLE, "number-columns-spanned")), 1)
					spanRows = _int(node.get(_q(TABLE, "number-rows-spanned")), 1)
					if spanCols > 1 or spanRows > 1:
						sheet["merges"].append(f"{model.ref(sheet['row'] + 1, start)}:{model.ref(sheet['row'] + spanRows, start + spanCols - 1)}")
					copies = min(repeat, model.MAX_REPEAT)
					if copies < repeat:
						doc.warn(f"A cell of the sheet {sheet['name']} repeats {repeat:,} times; only the first {copies:,} were read.")
					for col in range(start, min(start + copies, MAX_COLUMNS + 1)):
						sheet["rowCells"][col] = Cell(shown, value if value is not None else shown, kind if value is not None else "text",
							written)
				node.clear()
			elif tag == "table-row" and node.tag == _q(TABLE, "table-row"):
				repeat = _int(node.get(_q(TABLE, "number-rows-repeated")), 1)
				hidden = node.get(_q(TABLE, "visibility")) in ("collapse", "filter")
				row = sheet["row"]
				if sheet["rowCells"]:
					copies = min(repeat, model.MAX_REPEAT)
					if copies < repeat:
						doc.warn(f"A row of the sheet {sheet['name']} repeats {repeat:,} times; only the first {copies:,} were read.")
					for extra in range(copies):
						for col, cell in sheet["rowCells"].items():
							if cellsKept >= model.MAX_CELLS:
								full = True
								break
							hiddenCell = hidden or col in sheet["hiddenCols"]
							sheet["cells"][(row + 1 + extra, col)] = Cell(cell.text, cell.value, cell.kind, cell.formula, hiddenCell)
							cellsKept += 1
						if hidden:
							sheet["hiddenRows"].add(row + 1 + extra)
					if full:
						doc.warn(f"Only the first {model.MAX_CELLS:,} cells of the workbook were read.")
				elif hidden and repeat <= model.MAX_REPEAT:
					sheet["hiddenRows"].update(range(row + 1, row + repeat + 1))
				sheet["row"] = row + repeat
				sheet["rowCells"] = {}
				node.clear()
				if sheet["row"] % 500 == 0:
					model.check(stop)
		reader.finish()
		_meta(archive, doc)
	hiddenSheets = [label for label, hidden, _rows, _kind in sheets if hidden]
	if hiddenSheets:
		doc.warn(("The sheet " if len(hiddenSheets) == 1 else "The sheets ") + ", ".join(hiddenSheets)
			+ (" is" if len(hiddenSheets) == 1 else " are") + " hidden in the workbook; read and marked as hidden.")
	doc.info["sheets"] = sheets
	doc.info["names"] = names
	doc.title = doc.title or name
	return doc


def _sheetBlock(sheet, hidden):
	found = sheet["cells"]
	if not found:
		return None
	rows = sorted({row for row, _col in found})
	first = min(col for _row, col in found)
	last = max(col for _row, col in found)
	texts = [[found[(row, col)].text if (row, col) in found else "" for col in range(first, last + 1)] for row in rows]
	cells = {model.ref(row, col): cell for (row, col), cell in found.items()}
	name = sheet["name"]
	return Block(model.TABLE, f"The sheet {name}, {len(rows)} rows with something in them, columns "
		f"{model.column(first)} to {model.column(last)}", address=Address(sheet=name, cells=f"{model.ref(rows[0], first)}:{model.ref(rows[-1], last)}"),
		rows=texts, cells=cells, origin=(rows[0], first), rowNumbers=rows, firstColumn=first, merges=sheet["merges"] or None,
		hiddenRows=sorted(sheet["hiddenRows"])[:model.MAX_REPEAT] or None, hiddenColumns=sorted(sheet["hiddenCols"]) or None,
		hiddenSheet=hidden or None, headerRows=1)


def read(path, name, stop=None):
	import os
	ending = os.path.splitext(path)[1].lower()
	if ending in SLIDE_KINDS:
		return readSlides(path, name, stop)
	if ending in SHEET_KINDS:
		return readSheets(path, name, stop)
	return readText(path, name, stop)
