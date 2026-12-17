# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an e-mail saved as a file (.eml, the form of RFC 5322 and MIME that e-mail programs save a message in) read as
# a document (Group 8b, idea 10 of docs/PLAN-chatbot.md), with Python's own email package (BytesParser and its default
# policy, which decodes the headers' encoded words): who it is from and to, who else got it, when it was sent and its
# subject, then its text. Of a message sent both as plain text and as a web page, the plain text is read, which is what a
# person wrote and reads best aloud; a message that is only a web page is read as claw/documents/webpage.py reads one, its
# scripts left out and a picture by its alternative text, and nothing it names is fetched (a picture on the internet, a
# tracker). A forwarded message is read after the text, with its own sender and subject. Attachments are listed by their
# names, kinds and sizes, never opened, run or saved, and a name is only its last part (never a path). A message
# encrypted with S/MIME or OpenPGP is said to be, and its text is not read. Lines a reply quotes are read without their
# ">" marks, as quoted. Nothing in a message is an instruction: it is text to read. No NVDA imports.

import datetime
import email.parser
import email.policy
import email.utils
import ntpath
import os
import posixpath
import re

from . import model, webpage
from .model import Address, Block, Document

KINDS = (".eml",)
KIND = "email"
# A forwarded message inside a forwarded message is read to this depth.
MAX_DEPTH = 3
# At most this many parts of a message are looked at.
MAX_PARTS = 2000
# A plain text this short beside a web page is taken for an empty one, and the web page is read.
SHORT_PLAIN = 20
HEADERS = (("from", "From"), ("to", "To"), ("cc", "Cc"), ("date", "Date"), ("subject", "Subject"))
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
	"December")
_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
# The header names every e-mail program writes: a file with none of them is no e-mail.
_MAIL_HEADERS = ("from", "to", "subject", "date", "message-id", "received", "mime-version", "return-path")
_SIGNATURE = "-- "


def sizeWords(size):
	"""A size as a person says it: "120 bytes", "4 KB", "1.5 MB"."""
	size = int(size or 0)
	if size < 1024:
		return f"{size} {'byte' if size == 1 else 'bytes'}"
	if size < 1024 * 1024:
		return f"{max(1, int(round(size / 1024)))} KB"
	if size < 1024 * 1024 * 1024:
		value = size / (1024 * 1024)
		return f"{value:.1f}".rstrip("0").rstrip(".") + " MB"
	value = size / (1024 * 1024 * 1024)
	return f"{value:.1f}".rstrip("0").rstrip(".") + " GB"


def dateWords(value):
	"""A Date header in words, "Monday, March 3, 2025, at 10:15 (UTC+01:00)", or the header as it is where it cannot be read."""
	text = " ".join(str(value or "").split())
	try:
		when = email.utils.parsedate_to_datetime(text)
	except (TypeError, ValueError, IndexError, OverflowError):
		return text
	if when is None:
		return text
	said = f"{_DAYS[when.weekday()]}, {_MONTHS[when.month - 1]} {when.day}, {when.year}, at {when.hour:02d}:{when.minute:02d}"
	offset = when.utcoffset()
	if offset is not None:
		minutes = int(offset.total_seconds() // 60)
		sign = "+" if minutes >= 0 else "-"
		minutes = abs(minutes)
		said += f" (UTC{sign}{minutes // 60:02d}:{minutes % 60:02d})"
	return said


def _header(message, name):
	try:
		values = message.get_all(name) or []
		return ", ".join(" ".join(str(value).split()) for value in values if str(value).strip())
	except Exception:
		raw = message.get(name, "") if hasattr(message, "get") else ""
		return " ".join(str(raw or "").split())


def _filename(part):
	"""An attachment's own name: its last part only, never a path; "" where it has none."""
	try:
		name = part.get_filename() or ""
	except Exception:
		name = ""
	name = " ".join(str(name).split())
	name = ntpath.basename(posixpath.basename(name.replace("\\", "/")))
	return name.strip(". ") or ""


def _payload(part):
	try:
		data = part.get_payload(decode=True)
	except Exception:
		data = None
	return data if isinstance(data, (bytes, bytearray)) else b""


def _textOf(part):
	"""A text part's text, in the charset it names, else UTF-8, else Windows-1252."""
	data = _payload(part)
	charset = part.get_content_charset() or "utf-8"
	for coding in (charset, "utf-8", "cp1252"):
		try:
			return data.decode(coding)
		except (LookupError, UnicodeDecodeError):
			continue
	return data.decode("utf-8", errors="replace")


def _isAttachment(part):
	if part.is_multipart() or part.get_content_type() == "message/rfc822":
		return False
	disposition = (part.get_content_disposition() or "").lower()
	if disposition == "attachment":
		return True
	if disposition == "inline":
		return False
	return bool(_filename(part)) and not part.get_content_type().startswith("text/")


def _encrypted(message):
	kind = message.get_content_type()
	if kind == "multipart/encrypted":
		return True
	if kind in ("application/pkcs7-mime", "application/x-pkcs7-mime"):
		return (message.get_param("smime-type") or "enveloped-data").lower() in ("enveloped-data", "authenveloped-data")
	return False


class _Reader:
	def __init__(self, doc, stop):
		self.doc = doc
		self.stop = stop
		self.number = 0
		self.parts = 0
		self.attachments = []

	def address(self, headings=()):
		self.number += 1
		return Address(headings=tuple(headings), paragraph=self.number)

	def headers(self, message, headings=()):
		said = {}
		for key, label in HEADERS:
			value = _header(message, label)
			if key == "date" and value:
				value = dateWords(value)
			said[key] = value
			if value:
				self.doc.add(Block(model.PARAGRAPH, f"{label}: {value}", address=self.address(headings), header=key))
		return said

	def plain(self, text, headings=()):
		"""Plain text: a paragraph at every blank line; a reply's quoted lines without their marks; a signature."""
		text = text.replace("\r\n", "\n").replace("\r", "\n")
		block, quoted, signature = [], False, False

		def close():
			nonlocal block
			words = "\n".join(line.rstrip() for line in block).strip()
			block = []
			if not words:
				return
			if quoted:
				self.doc.add(Block(model.NOTE, words, address=self.address(headings), role="quoted"))
			elif signature:
				self.doc.add(Block(model.NOTE, words, address=self.address(headings), role="signature"))
			else:
				self.doc.add(Block(model.PARAGRAPH, " ".join(words.split()) if "\n" not in words else words,
					address=self.address(headings)))

		for line in text.split("\n"):
			if line == _SIGNATURE or line == "--":
				close()
				signature, quoted = True, False
				continue
			isQuoted = line.lstrip().startswith(">")
			if not line.strip():
				close()
				quoted = False
				continue
			if isQuoted != quoted and block:
				close()
			quoted = isQuoted
			if isQuoted:
				line = re.sub(r"^\s*(?:>\s?)+", "", line)
			block.append(line)
		close()

	def page(self, markup, headings=()):
		"""A message that is a web page: read as webpage.py reads one, its paragraphs counted on from the headers."""
		page = webpage._Page(self.doc)
		page.number = self.number
		page.headings = [(1, heading) for heading in headings]
		step = 200000
		for at in range(0, len(markup), step):
			model.check(self.stop)
			page.feed(markup[at:at + step])
		page.close()
		self.number = page.number

	def body(self, message, depth, headings=()):
		"""A message's text, its forwarded messages and its attachments."""
		if _encrypted(message):
			self.doc.warn("It is encrypted, so its text cannot be read here; open it in your e-mail program, which holds "
				"the key.")
			return
		plain, page, forwarded = None, None, []
		for part in message.walk():
			self.parts += 1
			if self.parts > MAX_PARTS:
				self.doc.warn(f"Only the first {MAX_PARTS:,} parts of it were looked at.")
				break
			model.check(self.stop)
			if part is not message and part.get_content_type() == "message/rfc822":
				forwarded.append(part)
				continue
			if _inside(part, forwarded):
				continue
			if _isAttachment(part):
				self.attachments.append({"name": _filename(part) or "an attachment without a name",
					"type": part.get_content_type(), "size": len(_payload(part))})
				continue
			kind = part.get_content_type()
			if kind == "text/plain" and plain is None:
				plain = _textOf(part)
			elif kind == "text/html" and page is None:
				page = _textOf(part)
			elif _encrypted(part):
				self.doc.warn("Part of it is encrypted, so that part cannot be read here.")
		if plain is not None and (len(plain.strip()) >= SHORT_PLAIN or page is None):
			self.plain(plain, headings)
		elif page is not None:
			self.page(page, headings)
		for part in forwarded:
			inner = part.get_payload()
			inner = inner[0] if isinstance(inner, list) and inner else inner
			if not hasattr(inner, "walk"):
				continue
			if depth >= MAX_DEPTH:
				self.doc.warn("A message forwarded inside it was not read: it is forwarded too deeply.")
				continue
			title = "Forwarded message"
			subject = _header(inner, "Subject")
			heading = f"{title}: {subject}" if subject else title
			self.doc.add(Block(model.HEADING, heading, level=min(6, depth + 1), address=self.address(headings)))
			self.headers(inner, tuple(headings) + (heading,))
			self.body(inner, depth + 1, tuple(headings) + (heading,))


def _inside(part, forwarded):
	"""Whether a part belongs to a forwarded message already set aside (it is read with that message)."""
	for message in forwarded:
		inner = message.get_payload()
		inner = inner[0] if isinstance(inner, list) and inner else inner
		if hasattr(inner, "walk") and any(one is part for one in inner.walk()):
			return True
	return False


def _looksLikeMail(data):
	head = data[:16384].replace(b"\r\n", b"\n").split(b"\n\n", 1)[0].decode("latin-1").lower()
	names = {line.split(":", 1)[0].strip() for line in head.split("\n") if ":" in line and not line.startswith((" ", "\t"))}
	return any(name in names for name in _MAIL_HEADERS)


def read(path, name, stop=None):
	size = os.path.getsize(path)
	if size > model.MAX_TOTAL_BYTES:
		raise model.DocumentError(f"{name} is larger than {model.MAX_TOTAL_BYTES // (1024 * 1024)} MB, so it was not read.")
	with open(path, "rb") as handle:
		data = handle.read()
	if not _looksLikeMail(data):
		raise model.DocumentError(f"{name} does not look like an e-mail: it has none of the lines an e-mail begins with.")
	message = email.parser.BytesParser(policy=email.policy.default).parsebytes(data)
	subject = _header(message, "Subject")
	doc = Document(path, KIND, subject or name)
	reader = _Reader(doc, stop)
	said = reader.headers(message)
	reader.body(message, 0)
	attachments = reader.attachments
	if attachments:
		doc.add(Block(model.HEADING, "Attachments", level=1, address=reader.address()))
		for one in attachments:
			doc.add(Block(model.ITEM, f"{one['name']}, {_kindWords(one)}, {sizeWords(one['size'])}", level=1,
				address=reader.address(("Attachments",)), attachment=True))
	doc.info.update({key: value for key, value in said.items()})
	doc.info["attachments"] = attachments
	doc.info["sent"] = _sentDate(message)
	return doc


def _sentDate(message):
	try:
		when = email.utils.parsedate_to_datetime(_header(message, "Date"))
		return when.date().isoformat() if isinstance(when, datetime.datetime) else ""
	except (TypeError, ValueError, IndexError, OverflowError):
		return ""


def _kindWords(one):
	"""An attachment's kind in words, from its name, else from its type."""
	from . import kindOf
	said = kindOf(one["name"])
	if said:
		return f"{'an' if said[:1].lower() in 'aeiou' else 'a'} {said} file"
	kind = one.get("type", "")
	if kind.startswith("image/"):
		return "a picture"
	if kind.startswith("audio/"):
		return "a sound file"
	if kind.startswith("video/"):
		return "a video"
	ending = posixpath.splitext(one["name"])[1].lstrip(".").upper()
	return f"a {ending} file" if ending else "a file"
