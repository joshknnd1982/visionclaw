# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an EPUB book read as a document (Group 8b, idea 10 of docs/PLAN-chatbot.md). An EPUB is a zip, opened with
# safezip and its limits like every zip VisionClaw reads: META-INF/container.xml names the package file (OPF), which gives
# the book's title, authors and language, its files (the manifest) and their reading order (the spine); its table of
# contents is the navigation document of EPUB 3, or the NCX file of EPUB 2. Each file of the reading order is a web page
# (XHTML) and is read as claw/documents/webpage.py reads one: headings, paragraphs, lists, tables, pictures by their
# alternative text, equations; scripts and what is hidden are left out, and nothing in it is run or fetched. Paragraphs are
# counted through the whole book, and the table of contents is kept with the block each entry begins at (info["toc"]),
# so that "read chapter 3" and "where was I" can find a chapter (claw/documents/chapters.py).
#
# What the EPUB rules allow and VisionClaw reads: a DOCTYPE that only names its kind (EPUB 2's NCX and XHTML 1.1 have one);
# a font scrambled by the IDPF's or Adobe's font obfuscation, which only stops the font being taken out of the book. What
# is refused with a sentence: a book locked with DRM (META-INF/encryption.xml naming anything else), a package file that
# declares entities of its own, a file that leads out of the book, a part that unpacks to far more than it takes (a zip
# bomb). A table of contents that cannot be read is passed over, and said: the chapters are then the book's headings.
# The EPUB rules were read on the W3C's pages "EPUB 3.3" and "EPUB Open Container Format (OCF) 3.0" (the container, the
# package document, the navigation document, encryption.xml and the obfuscation algorithm) and the IDPF's "Open Packaging
# Format 2.0.1" (the NCX), on 2026-12-17. No NVDA imports.

import html.parser
import posixpath
import re
import urllib.parse

from . import chapters, model, safezip, webpage
from .model import Document

KINDS = (".epub",)
KIND = "epub"
NS_CONTAINER = "urn:oasis:names:tc:opendocument:xmlns:container"
NS_OPF = "http://www.idpf.org/2007/opf"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_NCX = "http://www.daisy.org/z3986/2005/ncx/"
NS_ENC = "http://www.w3.org/2001/04/xmlenc#"
PACKAGE_TYPE = "application/oebps-package+xml"
# The font obfuscation of the IDPF (EPUB 3) and of Adobe: a font so scrambled is no DRM, and the book's text is plain.
FONT_OBFUSCATION = ("http://www.idpf.org/2008/embedding", "http://ns.adobe.com/pdf/enc#RC")
# The kinds of file of the reading order that hold the book's text.
TEXT_TYPES = ("application/xhtml+xml", "text/html", "application/html", "text/xml", "application/xml")
# At most this many files of the reading order are read.
MAX_SPINE = 5000
# At most this many entries of the table of contents are kept.
MAX_TOC = 5000
# A book this deep in its table of contents is said only to this depth.
MAX_LEVEL = 6

_XML_ENCODING = re.compile(rb"^\s*<\?xml[^>]*?encoding\s*=\s*[\"']([A-Za-z0-9._-]+)[\"']")


# What a book says in place of an author where none was set.
_NO_AUTHOR = re.compile(r"^\s*(?:unknown(?:\s+author)?|author\s+unknown|no\s+author|n/?a)\s*$", re.IGNORECASE)

def _local(tag):
	return safezip.localName(tag)


def _children(node, name):
	return [child for child in list(node) if _local(child.tag) == name]


def _first(node, name):
	return next((child for child in node.iter() if _local(child.tag) == name), None)


def _text(node):
	return " ".join("".join(node.itertext()).split()) if node is not None else ""


def _inside(folder, href):
	"""A file a book's own address names, as the name of a part of the book; None where it leads out of the book, or is
	an address on the internet."""
	address = urllib.parse.unquote(str(href or "").split("#", 1)[0].strip())
	if not address or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", address):
		return None
	part = posixpath.normpath(posixpath.join(folder, address)) if not address.startswith("/") else posixpath.normpath(
		address.lstrip("/"))
	if part.startswith("..") or part.startswith("/") or part == ".":
		return None
	return part


def _fragment(href):
	_address, _sep, fragment = str(href or "").partition("#")
	return urllib.parse.unquote(fragment.strip()) or None


def decodeText(data):
	"""A file of the book as text: a byte order mark, then the encoding its XML declaration names, then the charset a web
	page names, then UTF-8, then Windows-1252."""
	if not (data[:3] == b"\xef\xbb\xbf" or data[:2] in (b"\xff\xfe", b"\xfe\xff")):
		named = _XML_ENCODING.match(data[:200])
		if named:
			try:
				return data.decode(named.group(1).decode("ascii", "replace"))
			except (LookupError, UnicodeDecodeError):
				pass
	return webpage.decodePage(data)


def _checkLocks(archive, name):
	"""Refuse a book locked with DRM: META-INF/encryption.xml naming anything but a font scrambled by the obfuscation the
	EPUB rules give."""
	part = "META-INF/encryption.xml"
	if not archive.has(part):
		return
	locked = (f"{name} is locked with DRM, a lock that lets only the program it was bought for read it, so VisionClaw cannot "
		"read it. Read it in that program, or ask the shop for a copy without DRM.")
	try:
		root = archive.xmlPlain(part)
	except model.DocumentError as e:
		raise model.DocumentError(locked) from e
	for data in root.iter():
		if _local(data.tag) != "EncryptedData":
			continue
		method = _first(data, "EncryptionMethod")
		algorithm = method.get("Algorithm", "") if method is not None else ""
		if algorithm not in FONT_OBFUSCATION:
			raise model.DocumentError(locked)


def _packagePart(archive, name):
	"""The package file the container names."""
	problem = f"{name} is not a whole EPUB book: it has no package file VisionClaw can find, so it may be damaged."
	if not archive.has("META-INF/container.xml"):
		raise model.DocumentError(problem)
	root = archive.xmlPlain("META-INF/container.xml")
	for rootfile in root.iter():
		if _local(rootfile.tag) != "rootfile":
			continue
		kind = rootfile.get("media-type", PACKAGE_TYPE)
		part = _inside("", rootfile.get("full-path", ""))
		if kind == PACKAGE_TYPE and part and archive.has(part):
			return part
	raise model.DocumentError(problem)


class _Nav(html.parser.HTMLParser):
	"""The table of contents of an EPUB 3 navigation document: the nav marked as the toc, its nested lists of links."""

	def __init__(self):
		super().__init__(convert_charrefs=True)
		self.inToc = 0
		self.depth = 0
		self.entries = []
		self.current = None
		self.navs = 0

	def handle_starttag(self, tag, attrs):
		attrs = dict(attrs)
		if tag == "nav":
			self.navs += 1
			kinds = (attrs.get("epub:type") or "").split() + (attrs.get("role") or "").split()
			if not self.inToc and ("toc" in kinds or "doc-toc" in kinds):
				self.inToc = self.navs
			return
		if not self.inToc:
			return
		if tag == "ol":
			self.depth += 1
		elif tag in ("a", "span") and self.current is None and self.depth:
			self.current = {"level": self.depth, "href": attrs.get("href") if tag == "a" else None, "words": []}

	def handle_endtag(self, tag):
		if tag == "nav":
			if self.inToc == self.navs:
				self.inToc = 0
			self.navs -= 1
			return
		if not self.inToc:
			return
		if tag == "ol":
			self.depth = max(0, self.depth - 1)
		elif tag in ("a", "span") and self.current is not None:
			title = " ".join("".join(self.current["words"]).split())
			if title and len(self.entries) < MAX_TOC:
				self.entries.append((self.current["level"], title, self.current["href"]))
			self.current = None

	def handle_data(self, data):
		if self.current is not None:
			self.current["words"].append(data)


def _navEntries(archive, part):
	"""(level, title, part, fragment) of an EPUB 3 navigation document's table of contents."""
	text = decodeText(archive.read(part))
	reader = _Nav()
	reader.feed(text)
	reader.close()
	folder = posixpath.dirname(part)
	return [(min(level, MAX_LEVEL), title, _inside(folder, href) if href else None, _fragment(href) if href else None)
		for level, title, href in reader.entries]


def _ncxEntries(archive, part):
	"""(level, title, part, fragment) of an EPUB 2 table of contents (NCX)."""
	root = archive.xmlPlain(part)
	folder = posixpath.dirname(part)
	found = []
	navMap = _first(root, "navMap")
	if navMap is None:
		return found

	def walk(node, level):
		for point in _children(node, "navPoint"):
			if len(found) >= MAX_TOC:
				return
			label = _first(point, "navLabel")
			title = _text(_first(label, "text")) if label is not None else ""
			content = next((child for child in list(point) if _local(child.tag) == "content"), None)
			src = content.get("src", "") if content is not None else ""
			if title:
				found.append((min(level, MAX_LEVEL), title, _inside(folder, src) if src else None, _fragment(src)))
			walk(point, level + 1)

	walk(navMap, 1)
	return found


class _BookPage(webpage._Page):
	"""One file of the book, read as a web page is, its paragraphs counted on from the file before, and where each element
	with an id begins among the book's blocks."""

	def __init__(self, doc, number):
		super().__init__(doc)
		self.number = number
		self.ids = {}

	def handle_starttag(self, tag, attrs):
		super().handle_starttag(tag, attrs)
		ident = dict(attrs).get("id")
		if ident and ident not in self.ids:
			self.ids[ident] = len(self.doc.blocks)


def read(path, name, stop=None):
	with safezip.Archive(path, name, "EPUB") as archive:
		_checkLocks(archive, name)
		packagePart = _packagePart(archive, name)
		package = archive.xmlPlain(packagePart)
		folder = posixpath.dirname(packagePart)
		metadata = _first(package, "metadata")
		title = authors = language = None
		if metadata is not None:
			title = next((_text(node) for node in metadata.iter() if _local(node.tag) == "title" and _text(node)), "")
			# A placeholder ("Unknown Author", which LibreOffice 26.8.3 writes where none was set) is no author.
			authors = [_text(node) for node in metadata.iter() if _local(node.tag) == "creator" and _text(node) and not
				_NO_AUTHOR.match(_text(node))]
			language = next((_text(node) for node in metadata.iter() if _local(node.tag) == "language" and _text(node)), "")
		manifest, navPart, ncxPart = {}, None, None
		node = _first(package, "manifest")
		for item in (list(node) if node is not None else ()):
			if _local(item.tag) != "item":
				continue
			part = _inside(folder, item.get("href", ""))
			kind = (item.get("media-type") or "").lower()
			manifest[item.get("id", "")] = (part, kind)
			if "nav" in (item.get("properties") or "").split() and part:
				navPart = part
			if kind == "application/x-dtbncx+xml" and part:
				ncxPart = ncxPart or part
		spine = _first(package, "spine")
		order = [ref.get("idref", "") for ref in (list(spine) if spine is not None else ()) if _local(ref.tag) == "itemref"]
		if spine is not None and spine.get("toc") in manifest and manifest[spine.get("toc")][0]:
			ncxPart = manifest[spine.get("toc")][0]
		doc = Document(path, KIND, title or "")
		doc.info["authors"] = authors or []
		doc.info["language"] = language or ""
		if len(order) > MAX_SPINE:
			doc.warn(f"Only the first {MAX_SPINE:,} parts of it were read.")
			order = order[:MAX_SPINE]
		# The book's files, in their reading order.
		starts, ids, skipped, number = {}, {}, 0, 0
		for ident in order:
			model.check(stop)
			part, kind = manifest.get(ident, (None, ""))
			if not part or not archive.has(part) or (kind and kind not in TEXT_TYPES):
				skipped += 1
				continue
			if part in starts:
				continue
			text = decodeText(archive.read(part))
			page = _BookPage(doc, number)
			starts[part] = len(doc.blocks)
			step = 200000
			for at in range(0, len(text), step):
				model.check(stop)
				page.feed(text[at:at + step])
			page.close()
			number = page.number
			ids[part] = page.ids
		if skipped:
			doc.warn(f"{skipped} {'part' if skipped == 1 else 'parts'} of its reading order could not be read: missing, or not text.")
		# The table of contents, each entry with the block it begins at.
		entries, tocProblem = [], ""
		for reader, part in ((_navEntries, navPart), (_ncxEntries, ncxPart)):
			if not part or not archive.has(part):
				continue
			try:
				entries = reader(archive, part)
			except model.DocumentError:
				tocProblem = "Its table of contents could not be read, so its chapters are its headings."
				entries = []
			if entries:
				break
		toc = []
		for level, words, part, fragment in entries:
			start = None
			if part in starts:
				start = ids.get(part, {}).get(fragment, starts[part]) if fragment else starts[part]
			toc.append({"level": level, "title": words, "start": start})
		# An entry with no file of its own (a heading of a part in a list of links) begins where the next one does.
		for at in range(len(toc) - 1, -1, -1):
			if toc[at]["start"] is None and at + 1 < len(toc):
				toc[at]["start"] = toc[at + 1]["start"]
		toc = [entry for entry in toc if entry["start"] is not None]
		for entry in toc:
			entry["start"] = min(entry["start"], max(0, len(doc.blocks) - 1))
		if tocProblem:
			doc.warn(tocProblem)
		doc.info["toc"] = toc
		doc.info["outline"] = [(entry["level"], entry["title"]) for entry in toc]
		# A block with no heading of its own is under the chapter it is in: an entry of the table of contents, or, in a book
		# that marks no headings (as LibreOffice 26.8.3 exports one), the line that begins its chapter (chapters.entries).
		ordered = sorted(chapters.entries(doc), key=lambda entry: entry.start)
		at = 0
		current = None
		for index, block in enumerate(doc.blocks):
			while at < len(ordered) and ordered[at].start <= index:
				current = ordered[at]
				at += 1
			if current is not None and not block.address.headings:
				block.address.headings = (current.title,)
		if not doc.title:
			doc.title = next((block.text for block in doc.blocks if block.kind == model.HEADING), "") or name
		if doc.blocks and not any(block.kind not in (model.PICTURE, model.HEADING) and block.text for block in doc.blocks):
			doc.warn("It holds pictures and almost no text.")
		return doc
