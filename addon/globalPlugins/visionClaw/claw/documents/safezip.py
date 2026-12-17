# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an Office or LibreOffice file opened for reading, with limits. Such a file is a zip of XML parts. A part
# is read only by a name the reader knows or one the file's own relationships give, never written anywhere; it is
# unpacked a piece at a time and stopped at a limit, so that a part that claims to be small and unpacks to gigabytes
# (a zip bomb) ends with a sentence; XML with a DOCTYPE or an ENTITY is refused, since an Office file has neither and
# both can make a parser expand text without end (docs/PLAN-chatbot.md, 4.8). No NVDA imports.

import io
import posixpath
import re
import zipfile
from xml.etree import ElementTree

from .model import MAX_ENTRIES, MAX_ENTRY_BYTES, MAX_RATIO, MAX_TOTAL_BYTES, DocumentError

_PIECE = 1024 * 1024
_DECLARES = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)
# A DOCTYPE that only names its kind and where its rules are kept, with no declarations of its own; and what declares.
_PLAIN_DOCTYPE = re.compile(rb"<!\s*DOCTYPE[^>\[]*>", re.IGNORECASE)
_ENTITY = re.compile(rb"<!\s*ENTITY", re.IGNORECASE)
_SUBSET = re.compile(rb"<!\s*DOCTYPE[^>]*\[", re.IGNORECASE)
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
# The first bytes of a compound file (an old Office file, or a new one locked with a password).
COMPOUND = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _megabytes(count):
	return f"{count // (1024 * 1024)} MB"


class Archive:
	"""The parts of one zip file. name: how the user knows the file, for the sentences."""

	def __init__(self, path, name, kind):
		self.name = name
		self.kind = kind
		self.total = 0
		try:
			with open(path, "rb") as handle:
				head = handle.read(8)
		except OSError:
			head = b""
		if head.startswith(COMPOUND):
			# Office keeps a file locked with a password, and its old formats, in a compound file, not a zip.
			raise DocumentError(
				f"{name} is locked with a password, or it is an older kind of {kind} file saved with the new ending. "
				f"Open it in {kind}, save it without a password as a new file, and attach that.")
		try:
			self.zip = zipfile.ZipFile(path)
			self.infos = {info.filename: info for info in self.zip.infolist()}
		except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError) as e:
			raise DocumentError(
				f"{name} is not a whole {kind} file: it may be damaged, or it is another kind of file with that ending."
			) from e
		if len(self.infos) > MAX_ENTRIES:
			self.close()
			raise DocumentError(f"{name} has more than {MAX_ENTRIES:,} parts inside it, which no {kind} file has, so it was not read.")

	def close(self):
		try:
			self.zip.close()
		except Exception:
			pass

	def __enter__(self):
		return self

	def __exit__(self, *_exc):
		self.close()

	def has(self, part):
		return part in self.infos

	def names(self):
		return list(self.infos)

	def read(self, part, limit=MAX_ENTRY_BYTES):
		"""A part's bytes, read a piece at a time and never past the limits."""
		info = self.infos.get(part)
		if info is None:
			raise DocumentError(f"{self.name} is missing a part every {self.kind} file has ({part}): it may be damaged.")
		if info.file_size > limit:
			raise DocumentError(f"A part of {self.name} is larger than {_megabytes(limit)} unpacked, so it was not read.")
		if info.compress_size and info.file_size > _PIECE and info.file_size > info.compress_size * MAX_RATIO:
			raise DocumentError(f"A part of {self.name} unpacks to far more than it takes in the file, as a zip bomb does, so it was not read.")
		pieces, size = [], 0
		try:
			with self.zip.open(info) as handle:
				while True:
					piece = handle.read(_PIECE)
					if not piece:
						break
					size += len(piece)
					if size > limit or self.total + size > MAX_TOTAL_BYTES:
						raise DocumentError(
							f"A part of {self.name} unpacks to more than it says, or the file holds more than "
							f"{_megabytes(MAX_TOTAL_BYTES)} in all, as a zip bomb does, so it was not read.")
					pieces.append(piece)
		except DocumentError:
			raise
		except (zipfile.BadZipFile, OSError, EOFError, ValueError, RuntimeError, NotImplementedError) as e:
			# A part that is damaged, locked with a password, or packed in a way Python does not read.
			raise DocumentError(f"{self.name} could not be unpacked: it may be damaged or locked with a password.") from e
		self.total += size
		return b"".join(pieces)

	def text(self, part):
		"""A part as text."""
		data = self.read(part)
		for coding in ("utf-8-sig", "utf-16"):
			try:
				return data.decode(coding)
			except UnicodeDecodeError:
				continue
		return data.decode("utf-8", errors="replace")

	def xmlBytes(self, part):
		"""A part's bytes, refused where they declare a DOCTYPE or an ENTITY."""
		data = self.read(part)
		probe = data
		if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
			probe = data.decode("utf-16", errors="replace").encode("utf-8")
		if _DECLARES.search(probe):
			raise DocumentError(f"{self.name} has XML that declares its own entities, which no {self.kind} file has, so it was not read.")
		return data

	def xml(self, part):
		"""A part parsed as XML."""
		data = self.xmlBytes(part)
		try:
			return ElementTree.fromstring(data)
		except ElementTree.ParseError as e:
			raise DocumentError(f"{self.name} has a part that is not whole: it may be damaged.") from e

	def xmlPlain(self, part):
		"""A part parsed as XML where it may begin with a DOCTYPE that only names its kind, as an EPUB's table of contents
		(NCX) and an EPUB 2 book's files do (Group 8b, idea 10 of docs/PLAN-chatbot.md). Such a DOCTYPE is taken out
		before the parser sees it, so nothing it names is ever fetched or read; one with declarations of its own (an
		ENTITY, or an internal subset in square brackets) is refused, as in xmlBytes."""
		data = self.read(part)
		probe = data
		if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
			probe = data.decode("utf-16", errors="replace").encode("utf-8")
			data = probe
		if _ENTITY.search(probe) or _SUBSET.search(probe):
			raise DocumentError(f"{self.name} has XML that declares its own entities, which no {self.kind} file needs, so that "
				"part was not read.")
		data = _PLAIN_DOCTYPE.sub(b"", probe, count=1)
		try:
			return ElementTree.fromstring(data)
		except ElementTree.ParseError as e:
			raise DocumentError(f"{self.name} has a part that is not whole: it may be damaged.") from e

	def iterxml(self, part, events=("start", "end")):
		"""A part's XML events, for a large part that is read a row at a time."""
		data = self.xmlBytes(part)
		try:
			yield from ElementTree.iterparse(io.BytesIO(data), events=events)
		except ElementTree.ParseError as e:
			raise DocumentError(f"{self.name} has a part that is not whole: it may be damaged.") from e

	def maybe(self, part):
		"""A part parsed as XML, or None where the file does not have it."""
		return self.xml(part) if part and self.has(part) else None

	def rels(self, part):
		"""A part's relationships: {id: (type, target part or None, external address or None)}. A target is made into a
		part's name inside the file; one that leaves the file is never followed."""
		folder, base = posixpath.split(part)
		relsPart = posixpath.join(folder, "_rels", base + ".rels")
		if not self.has(relsPart):
			return {}
		found = {}
		for node in self.xml(relsPart).iter(f"{{{RELS}}}Relationship"):
			kind = node.get("Type", "")
			target = node.get("Target", "")
			if node.get("TargetMode") == "External":
				found[node.get("Id")] = (kind, None, target)
				continue
			if target.startswith("/"):
				resolved = posixpath.normpath(target.lstrip("/"))
			else:
				resolved = posixpath.normpath(posixpath.join(folder, target))
			if resolved.startswith("..") or resolved.startswith("/"):
				resolved = None
			found[node.get("Id")] = (kind, resolved, None)
		return found

	def relOf(self, part, kind):
		"""The first part a part relates to by a kind (the end of the type's address), or None."""
		for rkind, target, _external in self.rels(part).values():
			if target and rkind.endswith("/" + kind):
				return target
		return None


def localName(tag):
	"""An element's name without its namespace."""
	return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""
