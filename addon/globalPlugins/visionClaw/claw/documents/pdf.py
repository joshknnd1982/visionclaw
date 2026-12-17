# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a PDF file read page by page with pypdf (claw/vendor/pypdf, by the owner's yes of 2026-12-16): each page's
# text as paragraphs and list items, the file's outline as headings on their pages, the fields of a form with what is in
# them, comments with who wrote them, and how many pictures each page has. A page with almost no text and a picture is
# marked as scanned: its text is a picture, which Phase 3 of docs/PLAN-chatbot.md reads. A file locked with a password is
# tried with an empty one, else the user is asked for it; a password is used, never kept or written down. pypdf only
# reads here: it writes nothing, and it never starts a program. No NVDA imports.

import logging
import re

from . import model
from .model import Address, Block, Document

KINDS = (".pdf",)
# A page with fewer letters than this and a picture is a picture of a page.
SCANNED_CHARS = 25
# How deep forms inside a page are looked into for pictures.
FORM_DEPTH = 3
MAX_OUTLINE = 5000
_BULLET = re.compile(r"^\s*([•◦▪▫‣⁃●○■□–—*-]|\(?\d{1,3}[.)]|\(?[a-zA-Z][.)])\s+(.*)$")
_END = re.compile(r"[.!?:;]['\"”’)]?$")
_COMMENTS = {"/Text", "/FreeText", "/Highlight", "/Underline", "/StrikeOut", "/Squiggly", "/Caret", "/Ink", "/Stamp",
	"/FileAttachment", "/Square", "/Circle", "/Polygon", "/PolyLine", "/Line", "/Sound"}
_quieted = False


def library():
	"""pypdf, with its warnings kept out of NVDA's log and VisionClaw's: they can name what is in the file."""
	global _quieted
	from ..vendor import pypdf
	if not _quieted:
		logger = logging.getLogger(pypdf.__name__)
		logger.propagate = False
		logger.addHandler(logging.NullHandler())
		_quieted = True
	return pypdf


def _plain(value):
	try:
		return " ".join(str(value).split()) if value is not None else ""
	except Exception:
		return ""


def _key(text):
	return re.sub(r"\W+", "", (text or "").lower())


def outline(reader):
	"""The file's outline as (level, title, page counted from 1 or None)."""
	found = []

	def walk(items, level):
		for item in items:
			if len(found) >= MAX_OUTLINE:
				return
			if isinstance(item, list):
				walk(item, level + 1)
				continue
			title = _plain(getattr(item, "title", ""))
			try:
				page = reader.get_destination_page_number(item)
			except Exception:
				page = None
			if title:
				found.append((level, title, page + 1 if isinstance(page, int) and page >= 0 else None))

	try:
		walk(reader.outline, 1)
	except Exception:
		pass
	return found


# A picture or form drawn by a page's content: its name, then Do.
_DO = re.compile(rb"/([^\s/\[\]()<>{}%]+)\s*Do\b")


def drawn(page):
	"""The names of the pictures and forms a page's content draws, or None where its content cannot be read. A page's
	resources may list pictures it never draws (many pages share one list)."""
	try:
		content = page.get_contents()
		data = content.get_data() if content is not None else b""
	except Exception:
		return None
	return {"/" + name.decode("latin-1") for name in _DO.findall(data)}


def pictures(resources, depth=0, seen=None, names=None):
	"""How many pictures a page's resources hold, forms inside it looked into; names: only those the page draws."""
	seen = seen if seen is not None else set()
	count = 0
	try:
		objects = resources.get("/XObject") if resources is not None else None
		objects = objects.get_object() if objects is not None else None
		for name, ref in (objects or {}).items():
			if names is not None and str(name) not in names:
				continue
			target = ref.get_object()
			ident = id(target)
			if ident in seen:
				continue
			seen.add(ident)
			kind = target.get("/Subtype")
			if kind == "/Image":
				count += 1
			elif kind == "/Form" and depth < FORM_DEPTH:
				inner = target.get("/Resources")
				count += pictures(inner.get_object() if inner is not None else None, depth + 1, seen)
	except Exception:
		pass
	return count


def pictureNames(resources, names=None):
	"""The names of the pictures a page draws itself, in the order its resources list them; pictures inside forms are
	counted by pictures() and not named here."""
	found = []
	try:
		objects = resources.get("/XObject") if resources is not None else None
		objects = objects.get_object() if objects is not None else None
		for name, ref in (objects or {}).items():
			if names is not None and str(name) not in names:
				continue
			if ref.get_object().get("/Subtype") == "/Image":
				found.append(str(name))
	except Exception:
		pass
	return found


def paragraphs(text, headings):
	"""A page's text as (kind, text, level): a heading where a line is one of the outline's titles for the page, an item
	where a line starts with a bullet or a number, else paragraphs of the lines that run on."""
	lines = [line.rstrip() for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
	longest = max((len(line) for line in lines), default=0)
	found, piece = [], []
	titles = {_key(title): level for level, title in headings}

	def close():
		if piece:
			joined = ""
			for line in piece:
				line = line.strip()
				if joined.endswith("-") and line[:1].islower():
					joined = joined[:-1] + line
				else:
					joined = f"{joined} {line}".strip()
			found.append([model.PARAGRAPH, joined, 0])
			piece.clear()

	for line in lines:
		stripped = line.strip()
		if not stripped:
			close()
			continue
		key = _key(stripped)
		if key and key in titles:
			close()
			found.append([model.HEADING, stripped, titles.pop(key)])
			continue
		bullet = _BULLET.match(stripped)
		if bullet and (bullet.group(1) in "•◦▪▫‣⁃●○■□–—*-" or len(stripped) < 200):
			close()
			found.append([model.ITEM, bullet.group(2).strip(), 1, bullet.group(1)])
			continue
		if found and found[-1][0] == model.ITEM and not piece and not _END.search(found[-1][1]) and line[:1].isspace():
			found[-1][1] += " " + stripped
			continue
		piece.append(stripped)
		# A line that wraps runs nearly the page's width; a short one ends its paragraph, and so does a sentence's end
		# well short of it. A header, a footer and a title over the text are short lines of their own.
		if len(stripped) < longest * 0.6 or (_END.search(stripped) and len(stripped) < longest * 0.7):
			close()
	close()
	return found


def fieldName(annot):
	"""A form field's name as a person reads it: its tooltip where it has one, else its name, with its parents'."""
	label = _plain(annot.get("/TU"))
	parts = []
	node = annot
	for _ in range(10):
		if node is None:
			break
		part = _plain(node.get("/T"))
		if part:
			parts.insert(0, part)
		parent = node.get("/Parent")
		node = parent.get_object() if parent is not None else None
		if not label and node is not None:
			label = _plain(node.get("/TU"))
	return label or ".".join(parts)


def _inherited(annot, key):
	node = annot
	for _ in range(10):
		if node is None:
			return None
		if key in node:
			return node.get(key)
		parent = node.get("/Parent")
		node = parent.get_object() if parent is not None else None
	return None


def fieldValue(annot):
	kind = _plain(_inherited(annot, "/FT"))
	value = _inherited(annot, "/V")
	if kind == "/Btn":
		state = _plain(annot.get("/AS") or value)
		return "checked" if state and state not in ("/Off", "Off") else "not checked"
	if value is None:
		return ""
	if isinstance(value, list):
		return ", ".join(_plain(one) for one in value)
	return _plain(value).lstrip("/")


def read(path, name, stop=None, password=""):
	pypdf = library()
	errors = pypdf.errors
	doc = Document(path, "pdf", "")
	try:
		reader = pypdf.PdfReader(path, strict=False)
	except (errors.EmptyFileError, errors.PdfReadError, errors.PyPdfError, ValueError, OSError) as e:
		raise model.DocumentError(f"{name} is not a whole PDF file: it may be damaged, or it is another kind of file.") from e
	if reader.is_encrypted:
		doc.info["locked"] = True
		try:
			result = reader.decrypt(password or "")
		except errors.DependencyError as e:
			raise model.DocumentError(
				f"{name} is locked in a way that needs the Python module cryptography, which this NVDA does not have, so it "
				"cannot be read here.") from e
		except Exception as e:
			raise model.DocumentError(f"{name} is locked in a way VisionClaw cannot open.") from e
		if not result:
			if password:
				raise model.PasswordNeeded(f"That password does not open {name}.")
			raise model.PasswordNeeded(f"{name} is locked with a password. Say or type the password to open it.")
	try:
		pages = reader.pages
		count = len(pages)
	except Exception as e:
		raise model.DocumentError(f"{name} is not a whole PDF file: its pages cannot be found.") from e
	try:
		meta = reader.metadata
		doc.title = _plain(meta.title) if meta is not None and meta.title else ""
		if meta is not None and meta.author:
			doc.info["author"] = _plain(meta.author)
	except Exception:
		pass
	marks = outline(reader)
	try:
		labels = list(reader.page_labels)
	except Exception:
		labels = []
	byPage = {}
	for level, title, page in marks:
		if page:
			byPage.setdefault(page, []).append((level, title))
	if count > model.MAX_PAGES:
		doc.warn(f"Only the first {model.MAX_PAGES:,} of its {count:,} pages were read.")
	scanned, unread = [], []
	headings = []
	number = 0
	for index in range(min(count, model.MAX_PAGES)):
		model.check(stop)
		pageNumber = index + 1
		label = labels[index] if index < len(labels) else None
		try:
			page = pages[index]
			text = page.extract_text() or ""
		except Exception:
			unread.append(pageNumber)
			continue
		try:
			resources = page.get("/Resources")
			resources = resources.get_object() if resources is not None else None
		except Exception:
			resources = None
		onPage = drawn(page)
		images = pictures(resources, names=onPage)
		named = pictureNames(resources, onPage)
		letters = len(re.sub(r"\s", "", text))

		def where(counted=True):
			nonlocal number
			if counted:
				number += 1
			return Address(page=pageNumber, label=label, headings=tuple(words for _level, words in headings),
				paragraph=number if counted else None)

		if letters < SCANNED_CHARS and images:
			scanned.append(pageNumber)
			doc.add(Block(model.SCANNED, f"Page {pageNumber} is a picture of a page: its text cannot be read from the file.",
				address=where(False), pictures=images, found=text.strip() or None))
		else:
			for kind, words, level, *marker in paragraphs(text, byPage.get(pageNumber, [])):
				if kind == model.HEADING:
					headings = [(depth, said) for depth, said in headings if depth < level] + [(level, words)]
					doc.add(Block(model.HEADING, words, level=level, address=where()))
				elif kind == model.ITEM:
					shown = marker[0] if marker and marker[0] not in "•◦▪▫‣⁃●○■□–—*-" else None
					doc.add(Block(model.ITEM, words, level=1, address=where(), marker=shown))
				else:
					doc.add(Block(model.PARAGRAPH, words, address=where()))
			for at in range(images):
				doc.add(Block(model.PICTURE, "", address=where(False), picture={"pdf": True, "page": pageNumber,
					"name": named[at] if at < len(named) else None}))
		try:
			annots = page.get("/Annots")
			annots = annots.get_object() if annots is not None else []
		except Exception:
			annots = []
		for ref in annots or []:
			try:
				annot = ref.get_object()
				kind = annot.get("/Subtype")
				if kind == "/Widget":
					label_ = fieldName(annot)
					if label_:
						doc.add(Block(model.FIELD, label_, address=where(False), value=fieldValue(annot),
							type=_plain(_inherited(annot, "/FT")).lstrip("/") or None))
				elif kind in _COMMENTS:
					words = _plain(annot.get("/Contents"))
					if words:
						doc.add(Block(model.COMMENT, words, address=where(False), author=_plain(annot.get("/T")) or None,
							type=str(kind).lstrip("/")))
			except Exception:
				continue
	if scanned:
		said = _pages(scanned)
		doc.warn(f"{said} is a picture of a page, with no text in the file." if len(scanned) == 1 else
			f"{said} are pictures of pages, with no text in the file.")
		doc.warn("In the chat, it is read from its picture when it is needed, with OCR." if len(scanned) == 1 else
			"In the chat, they are read from their pictures when they are needed, with OCR.")
	if unread:
		doc.warn(f"{_pages(unread)} could not be read: the file may be damaged there.")
	doc.info.update({"pages": count, "outline": marks, "scanned": scanned, "labels": labels or None})
	doc.info.update(_structure(reader, bool(doc.title)))
	if not doc.title:
		doc.title = marks[0][1] if marks else name
	return doc


def _structure(reader, titled):
	"""What a PDF's catalog says of how a screen reader can read it (Group 8a, idea 3 of docs/PLAN-chatbot.md): tagged,
	where /MarkInfo says /Marked true and there is a /StructTreeRoot (the structure a screen reader reads headings, lists
	and tables from); language, its /Lang; titled, whether its own facts give a title. Nothing that cannot be read is
	guessed: a catalog that cannot be read gives None for each."""
	try:
		catalog = reader.trailer["/Root"]
		catalog = catalog.get_object() if hasattr(catalog, "get_object") else catalog
		marks = catalog.get("/MarkInfo")
		marks = marks.get_object() if marks is not None and hasattr(marks, "get_object") else marks
		marked = bool(marks is not None and marks.get("/Marked") in (True, "true", "/true"))
		tagged = marked and catalog.get("/StructTreeRoot") is not None
		language = _plain(catalog.get("/Lang")) if catalog.get("/Lang") is not None else ""
	except Exception:
		return {"tagged": None, "language": None, "titled": titled}
	return {"tagged": tagged, "language": language, "titled": titled}


def _pages(numbers):
	"""Pages said whole, runs as ranges: "Pages 3 to 40 and 52"."""
	if len(numbers) == 1:
		return f"Page {numbers[0]}"
	runs = []
	for number in numbers:
		if runs and number == runs[-1][1] + 1:
			runs[-1][1] = number
		else:
			runs.append([number, number])
	shown = [str(first) if first == last else (f"{first} and {last}" if last == first + 1 else f"{first} to {last}")
		for first, last in runs]
	said = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]
	return f"Pages {said}"
