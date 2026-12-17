# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a PowerPoint presentation (.pptx) edited in the bytes of its slides and speaker notes (Phase 7b of
# docs/PLAN-chatbot.md). The slides are taken in the order presentation.xml lists them, as the Phase 2a reader (pptx.py)
# takes them; a slide's title is its title placeholder, its lines are the paragraphs of its other shapes, the notes are the
# body placeholder of its notes slide, a picture's alternative text is its cNvPr's descr. A field (a slide number, a date)
# is read but never changed. No NVDA imports.

from . import edit, pptx, xmlspans
from .edit import Refused, said, tidy
from .editbase import PackageEngine

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = pptx.A if hasattr(pptx, "A") else "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
_TITLES = ("title", "ctrTitle")


class PowerPoint(PackageEngine):
	kindName = "a PowerPoint presentation"

	def __init__(self, ed):
		super().__init__(ed)
		self.main = self.mainPart("ppt/presentation.xml")
		root = self.part(self.main).root
		rels = self.rels(self.main)
		listed = root.find(P, "sldIdLst")
		self.slideParts = []
		for node in listed.children if listed is not None else ():
			target = rels.get(node.get(R, "id"), ("", None, None))[1]
			if target and self.package.has(target):
				self.slideParts.append(target)
		size = root.find(P, "sldSz")
		self.height = int(size.get("", "cy", "6858000")) if size is not None and (size.get("", "cy") or "").isdigit() else 6858000
		self.titles, self.notesShapes = {}, {}
		for number, name in enumerate(self.slideParts, 1):
			self.slide(number, name)

	# --- The places ---

	@staticmethod
	def placeholder(node):
		for holder in ("nvSpPr", "nvGraphicFramePr", "nvPicPr"):
			nv = node.find(P, holder)
			pr = nv.find(P, "nvPr") if nv is not None else None
			ph = pr.find(P, "ph") if pr is not None else None
			if ph is not None:
				return ph.get("", "type", "obj")
		return ""

	def shapes(self, tree):
		for node in tree.children:
			if node.uri == MC and node.local == "AlternateContent":
				choice = next((child for child in node.children if child.local == "Choice"), None)
				if choice is not None:
					yield from self.shapes(choice)
				continue
			if node.uri != P:
				continue
			if node.local == "grpSp":
				yield from self.shapes(node)
			elif node.local in ("sp", "pic"):
				yield node

	@staticmethod
	def offset(node):
		for holder in (node.find(P, "spPr"), node.find(P, "grpSpPr")):
			xfrm = holder.find(A, "xfrm") if holder is not None else None
			off = xfrm.find(A, "off") if xfrm is not None else None
			if off is not None:
				try:
					return int(off.get("", "x", "0")), int(off.get("", "y", "0"))
				except ValueError:
					return None
		return None

	def ordered(self, found):
		"""The shapes as the reader takes them: titles first, then from top to bottom and left to right, then those whose
		place comes from their layout, in the file's order (pptx.ordered)."""
		band = max(1, int(self.height * pptx._SAME_ROW))
		titles, placed, unplaced = [], [], []
		for order, shape in enumerate(found):
			if self.placeholder(shape) in _TITLES:
				titles.append(shape)
				continue
			where = self.offset(shape)
			if where is None:
				unplaced.append((order, shape))
			else:
				placed.append(((where[1] // band, where[0], order), shape))
		return titles + [shape for _key, shape in sorted(placed, key=lambda item: item[0])] + [shape for _o, shape in unplaced]

	def slide(self, number, name):
		part = self.part(name)
		tree = part.root.find(P, "cSld")
		tree = tree.find(P, "spTree") if tree is not None else None
		if tree is None:
			return
		for shape in self.ordered(list(self.shapes(tree))):
			kind = self.placeholder(shape)
			if shape.local == "pic":
				nv = shape.find(P, "nvPicPr")
				props = nv.find(P, "cNvPr") if nv is not None else None
				alt = ((props.get("", "descr") or props.get("", "title") or "") if props is not None else "").strip()
				unit = edit.Unit(edit.PICTURE, alt, slide=number, part=name, node=props)
				if props is None:
					unit.extra["locked"] = "has no place for alternative text"
				self.units.append(unit)
				continue
			body = shape.find(P, "txBody")
			paras = body.findall(A, "p") if body is not None else []
			if kind in _TITLES:
				pieces = edit.Pieces()
				for p in paras:
					one = self.paragraph(name, p)
					if tidy(one.text):
						if pieces.items:
							pieces.fixed(" ", "the break between two lines of the title")
						pieces.items.extend(one.items)
				text = " ".join(pieces.text.split())
				unit = edit.Unit(edit.TITLE, text, level=2, slide=number, part=name, node=body, pieces=pieces)
				if number not in self.titles:
					self.titles[number] = unit
					if text:
						self.units.append(unit)
				continue
			listy = kind in ("body", "obj")
			for p in paras:
				pieces = self.paragraph(name, p)
				text = tidy(pieces.text)
				if not text:
					continue
				ppr = p.find(A, "pPr")
				level = int(ppr.get("", "lvl", "0")) if ppr is not None and (ppr.get("", "lvl") or "0").isdigit() else 0
				bullet = None
				if ppr is not None:
					if ppr.find(A, "buNone") is not None:
						bullet = "none"
					elif ppr.find(A, "buAutoNum") is not None or ppr.find(A, "buChar") is not None:
						bullet = "list"
				item = bullet == "list" or (listy and bullet != "none")
				self.units.append(edit.Unit(edit.ITEM if item else edit.PARAGRAPH, text, level=level + 1 if item else 0,
					slide=number, part=name, node=p, pieces=pieces, body=body))
		notesName = self.relOf(name, "notesSlide")
		if notesName and self.package.has(notesName):
			notes = self.part(notesName)
			tree = notes.root.find(P, "cSld")
			tree = tree.find(P, "spTree") if tree is not None else None
			for shape in self.shapes(tree) if tree is not None else ():
				if self.placeholder(shape) != "body":
					continue
				body = shape.find(P, "txBody")
				pieces, texts = edit.Pieces(), []
				for p in body.findall(A, "p") if body is not None else ():
					one = self.paragraph(notesName, p)
					if tidy(one.text):
						if pieces.items:
							pieces.fixed("\n", "the break between two paragraphs of the notes")
						pieces.items.extend(one.items)
						texts.append(tidy(one.text))
				unit = edit.Unit(edit.NOTES, "\n".join(texts), slide=number, part=notesName, node=body, pieces=pieces)
				self.notesShapes[number] = unit
				if texts:
					self.units.append(unit)
				break

	def paragraph(self, name, p):
		pieces = edit.Pieces()
		part = self.part(name)
		for node in p.children:
			if node.uri == A and node.local == "r":
				t = node.find(A, "t")
				if t is not None and not t.empty:
					pieces.chars(self.textHolder(name, part, t))
			elif node.uri == A and node.local == "fld":
				t = node.find(A, "t")
				if t is not None and not t.empty:
					pieces.fixed(xmlspans.unescape(part.data[t.startEnd:t.end])[0], "a field")
			elif node.uri == A and node.local == "br":
				pieces.atom("\n", name, node.start, node.endEnd)
			elif node.uri == MC and node.local == "AlternateContent":
				pieces.fixed("(an equation)", "an equation")
		return pieces

	def textHolder(self, name, part, node):
		text, _offsets = xmlspans.unescape(part.data[node.startEnd:node.end], node.startEnd)

		def write(newText, change):
			change.add(name, node.startEnd, node.end, xmlspans.escape(newText).encode("utf-8"))

		return edit.Holder(text, write)

	def pieces(self, unit):
		return unit.extra["pieces"]

	# --- Bits of XML ---

	def a(self, name, local):
		prefix = self.part(name).prefix(A)
		return f"{prefix}:{local}" if prefix else local

	def run(self, name, text, rpr=b""):
		r, t, br = self.a(name, "r"), self.a(name, "t"), self.a(name, "br")
		out = []
		for at, line in enumerate(text.split("\n")):
			if at:
				out.append(f"<{br}/>".encode())
			if line:
				out.append(f"<{r}>".encode() + rpr + f"<{t}>{xmlspans.escape(line)}</{t}></{r}>".encode("utf-8"))
		return b"".join(out)

	def firstRpr(self, name, p):
		part = self.part(name)
		for node in p.children:
			if node.uri == A and node.local == "r":
				rpr = node.find(A, "rPr")
				if rpr is None:
					return b""
				raw = part.data[rpr.start:rpr.endEnd]
				link = rpr.find(A, "hlinkClick")
				if link is not None:
					raw = raw[:link.start - rpr.start] + raw[link.endEnd - rpr.start:]
				return raw
		return b""

	def rewritten(self, name, p, text, keepEnd=True):
		"""A paragraph's bytes with its runs made one run with the text: its pPr and endParaRPr kept."""
		part = self.part(name)
		ppr = p.find(A, "pPr")
		end = p.find(A, "endParaRPr")
		tag = part.data[p.start:p.startEnd]
		if tag.endswith(b"/>"):
			tag = tag[:-2].rstrip() + b">"
		body = (part.data[ppr.start:ppr.endEnd] if ppr is not None else b"") + self.run(name, text, self.firstRpr(name, p))
		if keepEnd and end is not None:
			body += part.data[end.start:end.endEnd]
		return tag + body + f"</{self.a(name, 'p')}>".encode()

	def loses(self, p):
		found = []
		for node in p.iter():
			if node.uri == A and node.local == "fld":
				found.append("a field")
			elif node.uri == A and node.local == "hlinkClick":
				found.append("a link")
			elif node.uri == MC and node.local == "AlternateContent":
				found.append("an equation")
		return list(dict.fromkeys(found))

	def bodyRewrite(self, name, body, text, change):
		paras = body.findall(A, "p")
		if not paras:
			raise Refused(said("That box has no paragraph to change"))
		for p in paras:
			lost = self.loses(p)
			if lost:
				raise Refused(said(f"It has {' and '.join(lost)} in it, which changing it would take away. VisionClaw can "
					"replace words in it instead"))
		change.add(name, paras[0].start, paras[-1].endEnd, self.rewritten(name, paras[0], text))

	# --- Operations ---

	def checkSlide(self, number):
		if not 1 <= (number or 0) <= len(self.slideParts):
			raise Refused(said(f"{self.ed.name} has no slide {number}; it has {len(self.slideParts)}"))

	def do_title(self, op, change):
		self.checkSlide(op.slide)
		text = self.needText(op.text, "the new title")
		unit = self.titles.get(op.slide)
		if unit is None:
			raise Refused(said(f"Slide {op.slide} has no title placeholder, so VisionClaw cannot give it a title"))
		self.bodyRewrite(unit.part, unit.node, text, change)
		change.show(f"the title of slide {op.slide}", unit.text, tidy(text))
		if unit.text:
			change.expect.pairs.append((edit.model.HEADING, unit.text, edit.model.HEADING, tidy(text), 2))
		else:
			self.expectInsert(change, edit.model.HEADING, text, 2)

	def do_notes(self, op, change):
		self.checkSlide(op.slide)
		text = self.needText(op.text, "the speaker notes")
		unit = self.notesShapes.get(op.slide)
		if unit is None:
			raise Refused(said(f"Slide {op.slide} has no speaker notes, and VisionClaw does not add a notes page. Add notes to "
				"it in PowerPoint first, then ask again"))
		self.bodyRewrite(unit.part, unit.node, text, change)
		change.show(f"the speaker notes of slide {op.slide}", unit.text, tidy(text))
		if unit.text:
			change.expect.pairs.append((edit.model.NOTE, unit.text, edit.model.NOTE, tidy(text), None))
		else:
			self.expectInsert(change, edit.model.NOTE, text)

	def do_alt(self, op, change):
		unit = op.unit
		if unit.kind != edit.PICTURE:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} is no picture"))
		if unit.locked:
			raise Refused(said(f"That picture {unit.locked}"))
		text = self.needText(op.text, "the alternative text")
		part = self.part(unit.part)
		tag = part.data[unit.node.start:unit.node.startEnd]
		change.add(unit.part, unit.node.start, unit.node.startEnd, xmlspans.setAttr(tag, "descr", text))
		change.show(unit.where(), unit.text, text)
		self.expectPair(change, unit, text)

	def lineOf(self, unit, doing):
		if unit.kind not in (edit.PARAGRAPH, edit.ITEM) or unit.slide is None:
			raise Refused(said(f"VisionClaw does not {doing} {unit.where()}"))
		self.notLocked(unit, doing)
		return unit.node

	def do_rewrite(self, op, change):
		unit = op.unit
		if unit.kind == edit.TITLE:
			return self.do_title(edit.SetTitle(unit.slide, op.text), change)
		if unit.kind == edit.NOTES:
			return self.do_notes(edit.SetNotes(unit.slide, op.text), change)
		p = self.lineOf(unit, "rewrite")
		text = self.needText(op.text)
		lost = self.loses(p)
		if lost:
			raise Refused(said(f"{unit.where()[:1].upper()}{unit.where()[1:]} has {' and '.join(lost)} in it, which rewriting "
				"it would take away. VisionClaw can replace words in it instead"))
		change.add(unit.part, p.start, p.endEnd, self.rewritten(unit.part, p, text))
		change.show(unit.where(), unit.text, tidy(text))
		self.expectPair(change, unit, text)

	def do_append(self, op, change):
		unit = op.unit
		p = self.lineOf(unit, "add words to")
		text = self.needText(op.text)
		part = self.part(unit.part)
		runs = [node for node in p.children if node.uri == A and node.local == "r"]
		rpr = b""
		if runs:
			last = runs[-1].find(A, "rPr")
			rpr = part.data[last.start:last.endEnd] if last is not None and last.find(A, "hlinkClick") is None else b""
		end = p.find(A, "endParaRPr")
		at = end.start if end is not None else p.end
		if p.empty:
			raise Refused(said("That line is empty"))
		change.add(unit.part, at, at, self.run(unit.part, " " + text, rpr))
		change.show(unit.where(), unit.text, tidy(unit.text + " " + text))
		self.expectPair(change, unit, unit.text + " " + text)

	def do_delete(self, op, change):
		unit = op.unit
		p = self.lineOf(unit, "delete")
		body = unit.extra.get("body")
		if body is None or len(body.findall(A, "p")) <= 1:
			raise Refused(said(f"It is the only line in its box on slide {unit.slide}. Change its words instead"))
		change.add(unit.part, p.start, p.endEnd, b"")
		change.show(unit.where(), unit.text, "")
		self.expectDelete(change, unit)

	def do_add(self, op, change):
		text = self.needText(op.text)
		anchor = op.after or op.before
		if anchor is None or anchor.kind not in (edit.PARAGRAPH, edit.ITEM) or anchor.slide is None:
			raise Refused(said("Say after which line of which slide the new line goes"))
		p = anchor.node
		new = self.rewritten(anchor.part, p, text)
		at = p.endEnd if op.after is not None else p.start
		change.add(anchor.part, at, at, new)
		change.show(f"a line {'after' if op.after is not None else 'before'} {anchor.where()}", "", tidy(text))
		self.expectInsert(change, anchor.block, text)
