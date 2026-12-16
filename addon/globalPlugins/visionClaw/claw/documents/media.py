# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the bytes of a picture inside a document, taken from the file itself, so that the model that sees can be
# asked about that one picture (Phase 3 of docs/PLAN-chatbot.md): a picture of a Word, PowerPoint or Excel file (the
# part its a:blip names through the part's relationships), of a LibreOffice file (the part its draw:image names), of a
# Markdown file or a web page (a file beside it, inside its own folder, or a data: address), and of a PDF (the picture a
# page draws, by its name); and a scanned page's own picture, where the page is one stored picture large enough to be
# a page. Nothing is fetched from the internet, nothing outside the document's own folder is read, and every picture
# is held to a size before it is opened. No NVDA imports.

import base64
import io
import os
import posixpath
import urllib.parse

from . import model
from .safezip import Archive, localName

R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
# The most pixels a picture may have before it is opened: about a page of A3 at 600 dots to the inch.
MAX_PIXELS = 50_000_000
MAX_BYTES = 64 * 1024 * 1024
# The shorter side, in pixels, a scanned page's own picture must have to be read as the page.
PAGE_SIDE = 500


def blipPart(node, rels):
	"""The part of the file a picture's bytes are in: its a:blip's r:embed through the part's relationships; None for a
	picture linked from elsewhere or not found."""
	for child in node.iter():
		if localName(child.tag) == "blip":
			ident = child.get(f"{{{R}}}embed")
			if not ident:
				return None
			_kind, target, external = rels.get(ident, ("", None, None))
			return None if external else target
	return None


def zipPart(href):
	"""The part a LibreOffice picture names, where it is inside the file; None for a picture linked from elsewhere."""
	href = (href or "").strip()
	if not href or "://" in href or href.startswith(("/", "\\")):
		return None
	part = posixpath.normpath(href[2:] if href.startswith("./") else href)
	return None if part.startswith("..") else part


def openImage(data, name="The picture"):
	"""A picture's bytes opened as a PIL image in RGB, after its size was held to MAX_PIXELS. Raises model.DocumentError
	with a sentence where it is no picture VisionClaw can open."""
	from PIL import Image
	if not data:
		raise model.DocumentError(f"{name} is empty.")
	if len(data) > MAX_BYTES:
		raise model.DocumentError(f"{name} is too large to read: it is more than {MAX_BYTES // (1024 * 1024)} MB.")
	try:
		image = Image.open(io.BytesIO(data))
		width, height = image.size
	except Image.DecompressionBombError as e:
		raise model.DocumentError(f"{name} is too large to read: it has more pixels than VisionClaw opens.") from e
	except Exception as e:
		raise model.DocumentError(f"{name} is no picture VisionClaw can open.") from e
	if width * height > MAX_PIXELS:
		raise model.DocumentError(f"{name} is too large to read: it is {width} by {height} pixels.")
	try:
		image.load()
		if image.mode in ("RGBA", "LA", "P"):
			image = image.convert("RGBA")
			flat = Image.new("RGB", image.size, "white")
			flat.paste(image, mask=image.split()[-1])
			return flat
		return image.convert("RGB")
	except Exception as e:
		raise model.DocumentError(f"{name} is damaged and cannot be opened.") from e


def _beside(doc, source):
	"""The bytes of a picture a Markdown file or a web page names: a file inside the document's own folder, or a data:
	address. A picture on the internet is not fetched."""
	source = (source or "").strip()
	if source.lower().startswith("data:"):
		head, _comma, body = source.partition(",")
		if ";base64" not in head.lower():
			return urllib.parse.unquote_to_bytes(body)
		try:
			return base64.b64decode(body, validate=False)
		except (ValueError, TypeError) as e:
			raise model.DocumentError("The picture written into the file is damaged.") from e
	if "://" in source or source.startswith("//"):
		raise model.DocumentError(f"The picture {source} is on the internet, so it is not read: VisionClaw fetches nothing for it.")
	folder = os.path.dirname(os.path.realpath(doc.path))
	relative = urllib.parse.unquote(source.split("#", 1)[0].split("?", 1)[0])
	target = os.path.realpath(os.path.join(folder, relative))
	if os.path.commonpath([folder, target]) != folder:
		raise model.DocumentError(f"The picture {source} is outside the file's own folder, so it is not read.")
	try:
		with open(target, "rb") as handle:
			return handle.read(MAX_BYTES + 1)
	except OSError as e:
		raise model.DocumentError(f"The picture {source} is not beside the file, so it is not read.") from e


def _pdfReader(path):
	from . import pdf
	pypdf = pdf.library()
	reader = pypdf.PdfReader(path, strict=False)
	if reader.is_encrypted:
		try:
			opened = reader.decrypt("")
		except Exception:
			opened = False
		if not opened:
			name = os.path.basename(path)
			raise model.DocumentError(
				f"{name} is locked with a password, and VisionClaw keeps no password, so its pictures cannot be read again. "
				"Attach it again to read it.")
	return reader


def _pdfPicture(path, number, name):
	reader = _pdfReader(path)
	page = reader.pages[number - 1]
	images = page.images
	try:
		found = images[name] if name else None
	except Exception:
		found = None
	if found is None:
		raise model.DocumentError("That picture cannot be taken out of the PDF.")
	data = getattr(found, "data", b"")
	if not data:
		raise model.DocumentError("That picture cannot be taken out of the PDF.")
	return data


def pictureBytes(doc, block):
	"""The bytes of the picture a PICTURE block stands for, from the file itself. Raises model.DocumentError with a
	sentence where it cannot be taken out (a shape, a diagram, an object, a picture linked from elsewhere)."""
	picture = getattr(block, "picture", None) or {}
	name = os.path.basename(doc.path)
	if picture.get("part"):
		try:
			with Archive(doc.path, name, doc.kind) as archive:
				if not archive.has(picture["part"]):
					raise model.DocumentError(f"The picture is not inside {name}.")
				return archive.read(picture["part"], MAX_BYTES)
		except model.DocumentError:
			raise
		except Exception as e:
			raise model.DocumentError(f"The picture cannot be taken out of {name}.") from e
	if picture.get("source"):
		return _beside(doc, picture["source"])
	if picture.get("pdf") and picture.get("page"):
		try:
			return _pdfPicture(doc.path, picture["page"], picture.get("name"))
		except model.DocumentError:
			raise
		except Exception as e:
			raise model.DocumentError(f"The picture cannot be taken out of {name}.") from e
	if picture.get("diagram"):
		raise model.DocumentError("That is a diagram made of shapes, with no picture of its own; its words are read instead.")
	if picture.get("shape") or picture.get("vml"):
		raise model.DocumentError("That is a drawn shape, with no picture of its own to describe.")
	if picture.get("object"):
		raise model.DocumentError("That is an object of another program, with no picture VisionClaw can take out.")
	raise model.DocumentError(f"That picture is linked from outside {name}, or its place in the file is not known, so it "
		"is not read.")


def pageImage(path, number):
	"""A scanned page's own picture, where the page draws one stored picture with its shorter side at least PAGE_SIDE
	pixels; None where the page must be made a picture another way (several pictures, a small one, a drawn page)."""
	from . import pdf
	try:
		reader = _pdfReader(path)
		page = reader.pages[number - 1]
		resources = page.get("/Resources")
		resources = resources.get_object() if resources is not None else None
		names = pdf.pictureNames(resources, pdf.drawn(page))
		if len(names) != 1:
			return None
		data = page.images[names[0]].data
	except model.DocumentError:
		raise
	except Exception:
		return None
	try:
		image = openImage(data, f"The picture of page {number}")
	except model.DocumentError:
		return None
	if min(image.size) < PAGE_SIDE:
		return None
	return image
