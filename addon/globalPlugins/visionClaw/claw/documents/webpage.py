# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a web page saved as a file (.html, .htm, .xhtml) read as a document: its headings, paragraphs, lists,
# tables, pictures by their alternative text, blocks of code and equations written in MathML. Scripts, styles and what
# the page hides from everyone are left out, and nothing in it is run or fetched. lookup.htmlSections stays what reads a
# page of help for questions; this keeps the page's structure (docs/PLAN-chatbot.md, Phase 2a). No NVDA imports.

import html.parser
import re

from . import mathml, model
from .model import Address, Block, Document
from .text import decode, readBytes

KINDS = (".html", ".htm", ".xhtml")
_SKIP = {"script", "style", "noscript", "template", "head", "svg", "canvas", "iframe", "object", "select", "button"}
_BLOCKS = {"p", "div", "section", "article", "main", "header", "footer", "aside", "nav", "blockquote", "figure",
	"figcaption", "address", "dd", "dt", "form", "fieldset", "details", "summary", "center", "body"}
_VOID = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "param", "source", "track", "wbr"}
_CHARSET = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?([\w-]+)""", re.IGNORECASE)


def decodePage(data):
	"""A page's text: a byte order mark, then the charset the page names, then UTF-8, then Windows-1252."""
	if data[:3] == b"\xef\xbb\xbf" or data[:2] in (b"\xff\xfe", b"\xfe\xff"):
		return decode(data)[0]
	named = _CHARSET.search(data[:4096])
	if named:
		try:
			return data.decode(named.group(1).decode("ascii", "replace"))
		except (LookupError, UnicodeDecodeError):
			pass
	return decode(data)[0]


class _Page(html.parser.HTMLParser):
	def __init__(self, doc):
		super().__init__(convert_charrefs=True)
		self.doc = doc
		self.skip = 0
		self.skipTag = ""
		self.pieces = []
		self.kind = model.PARAGRAPH
		self.level = 0
		self.lists = []
		self.headings = []
		self.number = 0
		self.title = []
		self.inTitle = False
		self.table = None
		self.row = None
		self.cell = None
		self.pre = 0
		self.math = None
		self.mathText = []
		self.mathSource = []

	def address(self, counted=True):
		if counted:
			self.number += 1
		return Address(headings=tuple(text for _level, text in self.headings), paragraph=self.number if counted else None)

	def flush(self):
		text = "".join(self.pieces)
		self.pieces = []
		if self.cell is not None:
			self.cell.append(text)
			return
		if self.pre:
			text = text.strip("\n")
		else:
			text = "\n".join(" ".join(line.split()) for line in text.split("\n")).strip()
		if not text:
			return
		if self.kind == model.HEADING:
			self.headings = [(depth, words) for depth, words in self.headings if depth < self.level] + [(self.level, text)]
			self.doc.add(Block(model.HEADING, text, level=self.level, address=self.address()))
		elif self.kind == model.ITEM:
			marker = None
			if self.lists and self.lists[-1][0] == "ol":
				marker = f"{self.lists[-1][1]}."
			self.doc.add(Block(model.ITEM, text, level=len(self.lists) or 1, address=self.address(), marker=marker))
		elif self.kind == model.CODE:
			self.doc.add(Block(model.CODE, text, address=self.address(False)))
		else:
			self.doc.add(Block(model.PARAGRAPH, text, address=self.address()))

	def handle_starttag(self, tag, attrs):
		attrs = dict(attrs)
		# The page's title is in its head, which is otherwise passed over.
		if tag == "title":
			self.inTitle = True
			return
		if self.skip:
			if tag == self.skipTag:
				self.skip += 1
			return
		if tag in _SKIP or "hidden" in attrs or attrs.get("aria-hidden") == "true":
			if tag not in _VOID:
				self.skip, self.skipTag = 1, tag
			return
		if self.math is not None:
			self.mathSource.append(self.get_starttag_text() or "")
			return
		if tag == "math":
			self.flush()
			self.math = attrs.get("alttext", "")
			self.mathSource = [self.get_starttag_text() or "<math>"]
			return
		if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
			self.flush()
			self.kind, self.level = model.HEADING, int(tag[1])
		elif tag in ("ul", "ol"):
			self.flush()
			start = attrs.get("start", "1")
			self.lists.append([tag, (int(start) if start.isdigit() else 1) - 1])
		elif tag == "li":
			self.flush()
			if self.lists:
				self.lists[-1][1] += 1
			self.kind = model.ITEM
		elif tag == "table":
			self.flush()
			self.table = {"rows": [], "header": 0}
		elif tag == "tr" and self.table is not None:
			self.row = []
			self.table["rows"].append(self.row)
		elif tag in ("td", "th") and self.row is not None:
			self.cell = []
			self.row.append(self.cell)
		elif tag == "pre":
			self.flush()
			self.pre += 1
			self.kind = model.CODE
		elif tag == "img":
			alt = (attrs.get("alt") or attrs.get("title") or "").strip()
			if attrs.get("alt") == "" and not attrs.get("title"):
				return  # a picture the page marks as decoration
			if self.cell is not None:
				self.pieces.append(f" {alt} ")
				return
			self.flush()
			self.doc.add(Block(model.PICTURE, alt, address=self.address(False), picture={"source": attrs.get("src", "")}))
		elif tag == "br":
			self.pieces.append("\n")
		elif tag in _BLOCKS:
			self.flush()
			if self.kind != model.ITEM:
				self.kind = model.PARAGRAPH

	def handle_endtag(self, tag):
		if tag == "title":
			self.inTitle = False
			return
		if self.skip:
			if tag == self.skipTag:
				self.skip -= 1
			return
		if self.math is not None:
			self.mathSource.append(f"</{tag}>")
			if tag == "math":
				source = "".join(self.mathSource)
				line = self.math or " ".join("".join(self.mathText).split())
				try:
					from xml.etree import ElementTree
					node = ElementTree.fromstring(source.replace("&nbsp;", " "))
					line = self.math or mathml.tidy(mathml.mathmlText(node)) or line
				except Exception:
					pass
				self.doc.add(Block(model.MATH, line, address=self.address(False), math={"mathml": source}))
				self.math, self.mathText, self.mathSource = None, [], []
			return
		if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
			self.flush()
			self.kind, self.level = model.PARAGRAPH, 0
		elif tag in ("ul", "ol"):
			self.flush()
			if self.lists:
				self.lists.pop()
			self.kind = model.ITEM if self.lists else model.PARAGRAPH
		elif tag == "li":
			self.flush()
			self.kind = model.ITEM if self.lists else model.PARAGRAPH
		elif tag in ("td", "th") and self.cell is not None:
			if self.pieces:
				self.cell.append("".join(self.pieces))
			self.pieces = []
			self.row[-1] = " ".join("".join(self.cell).split())
			self.cell = None
		elif tag == "tr":
			self.row = None
		elif tag == "table" and self.table is not None:
			rows = [[cell if isinstance(cell, str) else " ".join("".join(cell).split()) for cell in row] for row in self.table["rows"]]
			rows = [row for row in rows if any(row)]
			self.table = None
			if rows:
				widest = max(len(row) for row in rows)
				for row in rows:
					row.extend([""] * (widest - len(row)))
				self.doc.add(Block(model.TABLE, f"A table of {len(rows)} rows and {widest} columns", address=self.address(False),
					rows=rows, headerRows=1))
		elif tag == "pre":
			self.flush()
			self.pre = max(0, self.pre - 1)
			self.kind = model.PARAGRAPH
		elif tag in _BLOCKS:
			self.flush()

	def handle_data(self, data):
		if self.inTitle:
			self.title.append(data)
			return
		if self.skip:
			return
		if self.math is not None:
			self.mathText.append(data)
			self.mathSource.append(html.escape(data, quote=False))
			return
		self.pieces.append(data)

	def close(self):
		super().close()
		self.flush()


def read(path, name, stop=None):
	text = decodePage(readBytes(path, name))
	return readText(text, path, name, stop)


def readText(text, path="", name="", stop=None):
	doc = Document(path, "html", name)
	page = _Page(doc)
	step = 200000
	for at in range(0, len(text), step):
		model.check(stop)
		page.feed(text[at:at + step])
	page.close()
	doc.title = " ".join("".join(page.title).split()) or next(
		(block.text for block in doc.blocks if block.kind == model.HEADING), "") or name
	doc.info["outline"] = [(block.level, block.text) for block in doc.blocks if block.kind == model.HEADING]
	return doc
