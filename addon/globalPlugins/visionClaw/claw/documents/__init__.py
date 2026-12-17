# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - documents read from their own contents into blocks with places (claw/documents/model.py), for the
# VisionClaw chat and the user's library (docs/PLAN-chatbot.md, Phase 2a): text, Markdown, CSV and code; Word, PowerPoint
# and Excel; LibreOffice's text documents, presentations and spreadsheets; web pages; PDF with pypdf; and the old Office
# formats and RTF through LibreOffice where it is installed; and, since Group 8b's idea 10, EPUB books, e-mails saved as
# files (.eml) and the list of what is in a zip, which is never unpacked. A file that cannot be read ends with a sentence the
# user is told (model.DocumentError), never with a fault. Read in a worker thread, never on NVDA's main thread; every reader
# can be stopped. No NVDA imports.

import os

from . import convert, docx, epub, mail, model, odf, pdf, pptx, text, webpage, xlsx, ziplist
from .model import DocumentError, PasswordNeeded, Stopped  # noqa: F401

# What each ending is, as the user hears it, and which reader reads it.
_READERS = []
for _endings, _said, _reader in (
	(text.PLAIN, "text", text.read),
	(text.MARKDOWN, "Markdown", text.read),
	(text.TABLES, "CSV", text.read),
	(tuple(text.CODE), "code", text.read),
	(docx.KINDS, "Word", docx.read),
	(pptx.KINDS, "PowerPoint", pptx.read),
	(xlsx.KINDS, "Excel", xlsx.read),
	(odf.TEXT_KINDS[:2], "LibreOffice Writer", odf.read),
	(odf.SLIDE_KINDS, "LibreOffice Impress", odf.read),
	(odf.SHEET_KINDS, "LibreOffice Calc", odf.read),
	(webpage.KINDS, "web page", webpage.read),
	(pdf.KINDS, "PDF", None),
	(epub.KINDS, "EPUB book", epub.read),
	(mail.KINDS, "e-mail", mail.read),
	(ziplist.KINDS, "zip", ziplist.read),
):
	for _ending in _endings:
		_READERS.append((_ending, _said, _reader))
READERS = {ending: (said, reader) for ending, said, reader in _READERS}
OLD = tuple(convert.OLD)
KINDS = tuple(READERS) + OLD
# The kinds the library reads by itself: everything that needs no other program, but a zip, whose list of names is no
# knowledge to look things up in.
LIBRARY_KINDS = tuple(ending for ending in READERS if ending not in ziplist.KINDS)


def kindOf(path):
	"""What kind of document a file is, as the user hears it ("Word", "PDF"), or "" where VisionClaw does not read it."""
	ending = os.path.splitext(path)[1].lower()
	if ending in READERS:
		return READERS[ending][0]
	if ending in convert.OLD:
		return {"docx": "old Word", "xlsx": "old Excel", "pptx": "old PowerPoint"}[convert.OLD[ending]] if ending != ".rtf" else "Rich Text"
	return ""


def nameOf(path):
	return os.path.basename(path)


def read(path, stop=None, converter=None, password=""):
	"""A file as a model.Document. stop: a threading.Event or a function, checked between pages, slides, sheets and rows.
	converter: a convert.Converter, for the old formats. password: for a locked PDF, used and never kept. Raises
	DocumentError (and PasswordNeeded) with the sentence the user is told, or Stopped."""
	name = nameOf(path)
	ending = os.path.splitext(path)[1].lower()
	try:
		if not os.path.isfile(path):
			raise DocumentError(f"{name} is not there any more, or it is a folder.")
		size = os.path.getsize(path)
		if size > model.MAX_FILE_BYTES:
			raise DocumentError(f"{name} is larger than {model.MAX_FILE_BYTES // (1024 * 1024)} MB, so it was not read.")
		if size == 0:
			raise DocumentError(f"{name} is empty.")
		if ending in convert.OLD:
			if converter is None:
				raise DocumentError(
					f"{name} is in an old format, which VisionClaw reads only through LibreOffice; that is not offered here.")
			newEnding = "." + convert.OLD[ending]
			return converter.read(path, name, lambda made, said, halt: READERS[newEnding][1](made, said, halt), stop)
		if ending not in READERS:
			raise DocumentError(f"VisionClaw does not read files of the kind {ending or 'without an ending'}.")
		if ending in pdf.KINDS:
			doc = pdf.read(path, name, stop, password)
		else:
			doc = READERS[ending][1](path, name, stop)
		doc.path = path
		return doc
	except (DocumentError, Stopped):
		raise
	except MemoryError as e:
		raise DocumentError(f"{name} is too large to be read in the memory there is.") from e
	except PermissionError as e:
		raise DocumentError(f"{name} could not be opened: another program may have it open, or it is not yours to read.") from e
	except OSError as e:
		raise DocumentError(f"{name} could not be read: {e.strerror or 'Windows refused it'}.") from e
	except RecursionError as e:
		raise DocumentError(f"{name} is nested too deeply to be read.") from e
	except Exception as e:
		from .. import debuglog
		debuglog.error("documents", f"A {kindOf(path) or ending} file could not be read", e)
		raise DocumentError(
			f"{name} could not be read: it may be damaged, or it is not a {kindOf(path) or 'file of that kind'} file after all.") from e
