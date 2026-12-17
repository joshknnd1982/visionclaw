# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a PowerPoint presentation (.pptx, .pptm, .ppsx, .potx) read from its own XML: the slides in the order of
# presentation.xml, each slide's shapes from top to bottom and then left to right as they stand on the slide, its title,
# its text with the levels of its bullets, tables, pictures with their alternative text, charts with their data,
# SmartArt's text, equations, the speaker notes and the comments; a hidden slide is said to be hidden. Nothing in the file
# is run (docs/PLAN-chatbot.md, Phase 2a). No NVDA imports.

from . import charts, mathml, media, model
from .docx import choice, mainPart, properties
from .model import Address, Block, Document
from .safezip import Archive, localName

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
DGM = "http://schemas.openxmlformats.org/drawingml/2006/diagram"
KINDS = (".pptx", ".pptm", ".ppsx", ".ppsm", ".potx", ".potm")
_TITLES = ("title", "ctrTitle")
# A share of the slide's height within which two shapes count as side by side.
_SAME_ROW = 0.05


def _p(name):
	return f"{{{P}}}{name}"


def _a(name):
	return f"{{{A}}}{name}"


class _Shape:
	__slots__ = ("node", "x", "y", "order", "title", "placeholder")

	def __init__(self, node, x, y, order, placeholder):
		self.node = node
		self.x = x
		self.y = y
		self.order = order
		self.placeholder = placeholder
		self.title = placeholder in _TITLES


def _offset(node):
	"""(x, y) of a shape on its slide, or None where it takes them from its layout."""
	for xfrm in (node.find(f"{_p('spPr')}/{_a('xfrm')}"), node.find(_p("xfrm")), node.find(f"{_p('grpSpPr')}/{_a('xfrm')}")):
		if xfrm is not None:
			off = xfrm.find(_a("off"))
			if off is not None:
				try:
					return int(off.get("x", "0")), int(off.get("y", "0"))
				except ValueError:
					return None
	return None


def _placeholder(node):
	for path in (f"{_p('nvSpPr')}/{_p('nvPr')}/{_p('ph')}", f"{_p('nvGraphicFramePr')}/{_p('nvPr')}/{_p('ph')}",
			f"{_p('nvPicPr')}/{_p('nvPr')}/{_p('ph')}"):
		found = node.find(path)
		if found is not None:
			return found.get("type", "obj")
	return ""


def shapes(tree, counter=None, shift=None):
	"""Every shape on a slide, groups opened, each with where it stands."""
	counter = counter if counter is not None else [0]
	found = []
	for node in tree:
		name = localName(node.tag)
		if name == "AlternateContent":
			holder = type(node)(node.tag)
			holder.extend(choice(node))
			found.extend(shapes(holder, counter, shift))
			continue
		if name not in ("sp", "pic", "graphicFrame", "grpSp", "cxnSp"):
			continue
		counter[0] += 1
		offset = _offset(node)
		if offset and shift:
			offset = shift(offset)
		if name == "grpSp":
			xfrm = node.find(f"{_p('grpSpPr')}/{_a('xfrm')}")
			inner = None
			if xfrm is not None:
				off, ext = xfrm.find(_a("off")), xfrm.find(_a("ext"))
				choff, chext = xfrm.find(_a("chOff")), xfrm.find(_a("chExt"))
				if None not in (off, ext, choff, chext):
					try:
						ox, oy, cx, cy = (int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy")))
						hx, hy, hcx, hcy = (int(choff.get("x")), int(choff.get("y")), int(chext.get("cx")), int(chext.get("cy")))
						outer = shift

						def inner(point, ox=ox, oy=oy, cx=cx, cy=cy, hx=hx, hy=hy, hcx=hcx, hcy=hcy, outer=outer):
							x = ox + (point[0] - hx) * (cx / hcx if hcx else 1)
							y = oy + (point[1] - hy) * (cy / hcy if hcy else 1)
							return outer((x, y)) if outer else (x, y)
					except (TypeError, ValueError):
						inner = None
			found.extend(shapes(node, counter, inner or shift))
			continue
		found.append(_Shape(node, offset[0] if offset else None, offset[1] if offset else None, counter[0], _placeholder(node)))
	return found


def _label(shape):
	"""What a shape is called when its place in the reading order is said: its first line of text (the title's marked as
	the title), "a picture" with its alternative text, "a table", "a chart"; "" for a shape with nothing to read."""
	node = shape.node
	name = localName(node.tag)
	if name == "sp":
		text = next((line[0] for line in _paragraphs(node.find(_p("txBody"))) if line[0]), "")
		if not text:
			return ""
		text = text if len(text) <= 60 else text[:57].rsplit(" ", 1)[0] + " ..."
		return f'the title "{text}"' if shape.title else f'"{text}"'
	if name == "pic":
		props = node.find(f"{_p('nvPicPr')}/{_p('cNvPr')}")
		alt = ((props.get("descr") or "") if props is not None else "").strip()
		return f'the picture "{alt}"' if alt else "a picture"
	if name == "graphicFrame":
		data = node.find(f"{_a('graphic')}/{_a('graphicData')}")
		uri = data.get("uri", "") if data is not None else ""
		return "a table" if uri.endswith("/table") else "a chart" if uri.endswith("/chart") else "an object"
	return ""


def ordered(found, height):
	"""Shapes as a person reads the slide: titles first, then from top to bottom, side by side from left to right. A shape
	whose place comes from its layout keeps its order in the file, after those with a place."""
	band = max(1, int((height or 6858000) * _SAME_ROW))
	placed = [shape for shape in found if shape.y is not None and not shape.title]
	unplaced = [shape for shape in found if shape.y is None and not shape.title]
	titles = [shape for shape in found if shape.title]
	placed.sort(key=lambda shape: (shape.y // band, shape.x or 0, shape.order))
	unplaced.sort(key=lambda shape: shape.order)
	return titles + placed + unplaced


def _paragraphs(body):
	"""The paragraphs of a text body: (text, level, bullet or numbered or None, equations)."""
	found = []
	if body is None:
		return found
	for para in body.findall(_a("p")):
		pieces, equations = [], []
		for node in para:
			name = localName(node.tag)
			if name in ("r", "fld"):
				text = node.find(_a("t"))
				pieces.append(text.text or "" if text is not None else "")
			elif name == "br":
				pieces.append("\n")
			elif name == "AlternateContent":
				for inner in choice(node):
					for equation in inner.iter(f"{{{mathml.M}}}oMath"):
						equations.append(equation)
						pieces.append(mathml.tidy(mathml.ommlText(equation)))
		text = "\n".join(" ".join(line.split()) for line in "".join(pieces).split("\n")).strip()
		props = para.find(_a("pPr"))
		level = int(props.get("lvl", "0")) if props is not None and (props.get("lvl") or "0").isdigit() else 0
		kind = None
		if props is not None:
			if props.find(_a("buNone")) is not None:
				kind = "none"
			elif props.find(_a("buAutoNum")) is not None:
				kind = "numbered"
			elif props.find(_a("buChar")) is not None:
				kind = "bullet"
		found.append((text, level, kind, equations))
	return found


class _Slides:
	def __init__(self, doc, archive):
		self.doc = doc
		self.archive = archive
		self.authors = {}
		for part in ("ppt/commentAuthors.xml", "ppt/authors.xml"):
			root = archive.maybe(part)
			if root is None:
				continue
			for node in root.iter():
				if localName(node.tag) in ("cmAuthor", "author") and node.get("id") is not None:
					self.authors[node.get("id")] = node.get("name", "")

	def slide(self, number, part, height):
		root = self.archive.xml(part)
		rels = self.archive.rels(part)
		hidden = root.get("show") in ("0", "false")
		tree = root.find(f"{_p('cSld')}/{_p('spTree')}")
		title = ""
		if tree is not None:
			found = shapes(tree)
			read = ordered(found, height)
			for shape in read:
				title = self.shape(shape, number, rels, title) or title
			# The order the slide's things are kept in the file, which is the order a screen reader reads them in, beside
			# the order a person sees them in (Group 8a, idea 3 of docs/PLAN-chatbot.md: the reading order checked).
			# placed: every shape with something to read has its place on the slide itself; a placeholder that takes its
			# place from the layout has none here, so where it stands among the others is not known.
			kept = [label for label in (_label(shape) for shape in found) if label]
			seen = [label for label in (_label(shape) for shape in read) if label]
			placed = all(shape.y is not None for shape in found if _label(shape))
			self.doc.info.setdefault("order", {})[number] = (kept, seen, placed)
		self.notes(number, rels)
		self.comments(number, rels)
		return title, hidden

	def where(self, number):
		return Address(slide=number)

	def shape(self, shape, number, rels, title):
		node = shape.node
		name = localName(node.tag)
		where = self.where(number)
		if name == "sp":
			body = node.find(_p("txBody"))
			lines = _paragraphs(body)
			if shape.title:
				text = " ".join(line[0] for line in lines if line[0])
				if text:
					self.doc.add(Block(model.HEADING, text, level=2, address=where, role="title"))
					return text
				return None
			listy = shape.placeholder in ("body", "obj")
			for text, level, kind, equations in lines:
				if not text:
					continue
				if equations and all(mathml.tidy(mathml.ommlText(one)) == text for one in equations[:1]) and len(equations) == 1:
					self.doc.add(Block(model.MATH, text, address=where, math={"omml": mathml.source(equations[0])}))
				elif kind in ("bullet", "numbered") or (listy and kind != "none"):
					self.doc.add(Block(model.ITEM, text, level=level + 1, address=where, marker=None,
						role="subtitle" if shape.placeholder == "subTitle" else None))
				else:
					self.doc.add(Block(model.PARAGRAPH, text, address=where,
						role="subtitle" if shape.placeholder == "subTitle" else None))
			if not any(text for text, *_rest in lines):
				props = node.find(f"{_p('nvSpPr')}/{_p('cNvPr')}")
				alt = (props.get("descr") or "").strip() if props is not None else ""
				if alt:
					self.doc.add(Block(model.PICTURE, alt, address=where, picture={"shape": True}))
		elif name == "pic":
			props = node.find(f"{_p('nvPicPr')}/{_p('cNvPr')}")
			alt = ((props.get("descr") or props.get("title") or "") if props is not None else "").strip()
			self.doc.add(Block(model.PICTURE, alt, address=where, picture={"name": props.get("name", "") if props is not None else "",
				"part": media.blipPart(node, rels)}))
		elif name == "graphicFrame":
			data = node.find(f"{_a('graphic')}/{_a('graphicData')}")
			if data is None:
				return None
			uri = data.get("uri", "")
			props = node.find(f"{_p('nvGraphicFramePr')}/{_p('cNvPr')}")
			alt = ((props.get("descr") or props.get("title") or "") if props is not None else "").strip()
			if uri.endswith("/table"):
				self.table(data.find(_a("tbl")), where)
			elif uri.endswith("/chart"):
				ref = data.find(f"{{{C}}}chart")
				target = rels.get(ref.get(f"{{{R}}}id") if ref is not None else "", ("", None, None))[1]
				found = model.Chart()
				if target and self.archive.has(target):
					try:
						found = charts.ooxml(self.archive.xml(target))
					except model.DocumentError:
						self.doc.warn("A chart in it could not be read.")
				if alt and not found.title:
					found.title = alt
				self.doc.add(Block(model.CHART, found.summary(), address=where, chart=found, alt=alt or None))
			elif uri.endswith("/diagram"):
				ids = data.find(f"{{{DGM}}}relIds")
				target = rels.get(ids.get(f"{{{R}}}dm") if ids is not None else "", ("", None, None))[1]
				self.doc.add(Block(model.PICTURE, alt or "A SmartArt diagram", address=where, picture={"diagram": True}))
				if target and self.archive.has(target):
					for point in self.archive.xml(target).iter(f"{{{DGM}}}pt"):
						text = " ".join("".join(t.text or "" for t in point.iter(_a("t"))).split())
						if text:
							self.doc.add(Block(model.ITEM, text, level=1, address=where, marker=None, diagram=True))
			else:
				self.doc.add(Block(model.PICTURE, alt or "An embedded object", address=where, picture={"object": uri}))
		return None

	def table(self, node, where):
		if node is None:
			return
		rows = []
		for tr in node.findall(_a("tr")):
			cells = []
			for tc in tr.findall(_a("tc")):
				if tc.get("hMerge") in ("1", "true") or tc.get("vMerge") in ("1", "true"):
					cells.append("")
					continue
				texts = [text for text, *_rest in _paragraphs(tc.find(_a("txBody"))) if text]
				cells.append(" ".join(texts))
			rows.append(cells)
		if not rows:
			return
		widest = max(len(row) for row in rows)
		for row in rows:
			row.extend([""] * (widest - len(row)))
		props = node.find(_a("tblPr"))
		marked = props is not None and (props.get("firstRow") or "").lower() in ("1", "true")
		self.doc.add(Block(model.TABLE, f"A table of {len(rows)} rows and {widest} columns", address=where, rows=rows,
			headerRows=1, headerSaid=marked))

	def notes(self, number, rels):
		target = next((target for kind, target, _ext in rels.values() if target and kind.endswith("/notesSlide")), None)
		if not target or not self.archive.has(target):
			return
		root = self.archive.xml(target)
		texts = []
		tree = root.find(f"{_p('cSld')}/{_p('spTree')}")
		for shape in shapes(tree) if tree is not None else ():
			if shape.placeholder != "body":
				continue
			for text, *_rest in _paragraphs(shape.node.find(_p("txBody"))):
				if text:
					texts.append(text)
		if texts:
			self.doc.add(Block(model.NOTE, "\n".join(texts), address=self.where(number), role="notes"))

	def comments(self, number, rels):
		for kind, target, _ext in rels.values():
			if not target or not kind.endswith("/comments") or not self.archive.has(target):
				continue
			for node in self.archive.xml(target).iter():
				if localName(node.tag) != "cm":
					continue
				texts = [t.text or "" for t in node.iter() if localName(t.tag) in ("text", "t")]
				text = " ".join(" ".join(texts).split())
				if text:
					author = self.authors.get(node.get("authorId", ""), "")
					self.doc.add(Block(model.COMMENT, text, address=self.where(number), author=author or None))


def read(path, name, stop=None):
	doc = Document(path, "pptx", "")
	with Archive(path, name, "PowerPoint") as archive:
		part = mainPart(archive, "ppt/presentation.xml")
		root = archive.xml(part)
		rels = archive.rels(part)
		size = root.find(_p("sldSz"))
		height = int(size.get("cy", "6858000")) if size is not None and (size.get("cy") or "").isdigit() else 6858000
		listed = root.find(_p("sldIdLst"))
		order = []
		for node in listed if listed is not None else ():
			target = rels.get(node.get(f"{{{R}}}id"), ("", None, None))[1]
			if target and archive.has(target):
				order.append(target)
		reader = _Slides(doc, archive)
		slides = []
		for number, target in enumerate(order, 1):
			model.check(stop)
			title, hidden = reader.slide(number, target, height)
			slides.append((number, title, hidden))
		properties(archive, doc)
	hidden = [str(number) for number, _title, hide in slides if hide]
	if hidden:
		said = hidden[0] if len(hidden) == 1 else ", ".join(hidden[:-1]) + " and " + hidden[-1]
		doc.warn(f"{'Slide' if len(hidden) == 1 else 'Slides'} {said} {'is' if len(hidden) == 1 else 'are'} hidden: "
			"not shown in a slide show.")
	doc.info["slides"] = slides
	if not doc.title:
		doc.title = next((title for _number, title, _hidden in slides if title), "") or name
	return doc
