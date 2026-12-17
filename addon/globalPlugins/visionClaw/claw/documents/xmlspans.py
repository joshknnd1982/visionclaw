# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an XML part of an Office or LibreOffice file, read for editing (Phase 7b of docs/PLAN-chatbot.md): every
# element with the byte positions of its start tag and its end tag, found with Python's own expat parser, so that a change
# replaces only the bytes it is about and leaves every other byte of the part as it was. Never written out again with
# ElementTree, which renames prefixes and drops what it does not know (the plan, Phase 7b, 4). A part with a DOCTYPE, an
# ENTITY or a CDATA section is refused: an Office part has none of them. Text between tags is read with its entities
# resolved, and each character's byte position kept, so that a word can be found in the text and changed in the bytes.
# No NVDA imports.

import re
import xml.parsers.expat


class XmlRefused(Exception):
	"""A part VisionClaw does not edit, with the reason in words."""


class Node:
	"""One element. uri, local: its name; prefix: the prefix it was written with ("" for none); attrs: {(uri, local):
	value}. start: where its start tag begins; startEnd: just after its start tag; end: where its end tag begins (startEnd
	for an empty element, which has none); endEnd: just after it. children: its elements, in order; marks: comments and
	processing instructions inside it, as (start, end)."""

	__slots__ = ("uri", "local", "prefix", "attrs", "start", "startEnd", "end", "endEnd", "children", "marks", "parent")

	def __init__(self, uri, local, prefix, attrs, start, parent):
		self.uri, self.local, self.prefix, self.attrs = uri, local, prefix, attrs
		self.start = start
		self.startEnd = self.end = self.endEnd = start
		self.children = []
		self.marks = []
		self.parent = parent

	@property
	def empty(self):
		return self.end == self.startEnd

	def get(self, uri, local, default=None):
		return self.attrs.get((uri, local), default)

	def find(self, uri, local):
		for child in self.children:
			if child.local == local and child.uri == uri:
				return child
		return None

	def findall(self, uri, local):
		return [child for child in self.children if child.local == local and child.uri == uri]

	def iter(self, uri=None, local=None):
		"""This element and every element inside it, in order; only those of a name where one is given."""
		stack = [self]
		while stack:
			node = stack.pop()
			if (uri is None or node.uri == uri) and (local is None or node.local == local):
				yield node
			stack.extend(reversed(node.children))

	def ancestors(self):
		node = self.parent
		while node is not None:
			yield node
			node = node.parent

	def inside(self, uri, local):
		"""The nearest element around this one of that name, or None."""
		for node in self.ancestors():
			if node.uri == uri and node.local == local:
				return node
		return None

	def gaps(self):
		"""The stretches of text directly inside this element, as (start, end) byte positions: between its start tag, its
		children and its marks, and its end tag. Empty stretches are left out."""
		if self.empty:
			return []
		pieces = sorted([(child.start, child.endEnd) for child in self.children] + list(self.marks))
		found, at = [], self.startEnd
		for start, end in pieces:
			if start > at:
				found.append((at, start))
			at = max(at, end)
		if self.end > at:
			found.append((at, self.end))
		return found

	def __repr__(self):
		return f"Node({self.prefix + ':' if self.prefix else ''}{self.local} {self.start}-{self.endEnd})"


class Part:
	"""A parsed part: data (its bytes), root (its document element), prefixes ({uri: prefix} as the root declares them)."""

	def __init__(self, data, root, prefixes):
		self.data = data
		self.root = root
		self.prefixes = prefixes

	def prefix(self, uri):
		"""The prefix this part writes a namespace with, as its root declares it; XmlRefused where it does not."""
		if uri not in self.prefixes:
			raise XmlRefused("it names that kind of thing in a way VisionClaw does not edit")
		return self.prefixes[uri]

	def qname(self, uri, local):
		prefix = self.prefix(uri)
		return f"{prefix}:{local}" if prefix else local

	def raw(self, start, end):
		return self.data[start:end]


def _tagEnd(data, at):
	"""Just after the '>' that ends the tag that begins at at, past quoted attribute values."""
	quote = None
	length = len(data)
	while at < length:
		byte = data[at]
		if quote:
			if byte == quote:
				quote = None
		elif byte in (0x22, 0x27):
			quote = byte
		elif byte == 0x3E:
			return at + 1
		at += 1
	raise XmlRefused("a tag in it does not end")


_ENCODING = re.compile(rb"^\s*<\?xml[^>]*encoding\s*=\s*[\"']([A-Za-z0-9._-]+)[\"']")


def parse(data):
	"""A part's bytes as a Part. Raises XmlRefused for a part that is not UTF-8, has a DOCTYPE, an ENTITY or a CDATA
	section, or is not well formed."""
	if data.startswith(b"\xef\xbb\xbf"):
		raise XmlRefused("it is written with a byte order mark, which VisionClaw does not edit")
	declared = _ENCODING.match(data)
	if declared and declared.group(1).lower().replace(b"_", b"-") not in (b"utf-8", b"utf8"):
		raise XmlRefused("it is not written in UTF-8")
	parser = xml.parsers.expat.ParserCreate(namespace_separator=" ")
	parser.namespace_prefixes = True
	stack, holder, prefixes = [], [], {}
	depth = [0]

	def refuse(*_args):
		raise XmlRefused("it declares a DOCTYPE or an ENTITY, which no Office file has")

	def cdata():
		raise XmlRefused("it has a CDATA section, which no Office part VisionClaw edits has")

	def names(name):
		parts = name.split(" ")
		if len(parts) == 3:
			return parts[0], parts[1], parts[2]
		if len(parts) == 2:
			return parts[0], parts[1], ""
		return "", parts[0], ""

	def startNamespace(prefix, uri):
		# Only what the document element declares is a prefix a change may write with.
		if depth[0] == 0:
			prefixes.setdefault(uri, prefix or "")

	def start(name, attrs):
		uri, local, prefix = names(name)
		at = parser.CurrentByteIndex
		node = Node(uri, local, prefix, {}, at, stack[-1] if stack else None)
		for key, value in attrs.items():
			auri, alocal, _aprefix = names(key)
			node.attrs[(auri, alocal)] = value
		node.startEnd = _tagEnd(data, at)
		if stack:
			stack[-1].children.append(node)
		else:
			holder.append(node)
		stack.append(node)
		depth[0] += 1

	def end(name):
		node = stack.pop()
		depth[0] -= 1
		at = parser.CurrentByteIndex
		if data[node.startEnd - 2:node.startEnd] == b"/>":
			node.end = node.endEnd = node.startEnd
		else:
			if data[at:at + 2] != b"</":
				raise XmlRefused("an end tag is not where it should be")
			node.end = at
			node.endEnd = _tagEnd(data, at)

	def comment(_text):
		at = parser.CurrentByteIndex
		close = data.find(b"-->", at)
		if close < 0:
			raise XmlRefused("a comment in it does not end")
		if stack:
			stack[-1].marks.append((at, close + 3))

	def instruction(_target, _text):
		at = parser.CurrentByteIndex
		close = data.find(b"?>", at)
		if close < 0:
			raise XmlRefused("an instruction in it does not end")
		if stack:
			stack[-1].marks.append((at, close + 2))

	parser.StartDoctypeDeclHandler = refuse
	parser.EntityDeclHandler = refuse
	parser.StartCdataSectionHandler = cdata
	parser.StartNamespaceDeclHandler = startNamespace
	parser.StartElementHandler = start
	parser.EndElementHandler = end
	parser.CommentHandler = comment
	parser.ProcessingInstructionHandler = instruction
	try:
		parser.Parse(data, True)
	except xml.parsers.expat.ExpatError as e:
		raise XmlRefused(f"it is not whole XML ({e})") from e
	if not holder:
		raise XmlRefused("it has no content")
	return Part(data, holder[0], prefixes)


# --- Text between tags ---

_REFERENCE = re.compile(rb"&(#x[0-9A-Fa-f]+|#[0-9]+|amp|lt|gt|quot|apos);")
_NAMED = {b"amp": "&", b"lt": "<", b"gt": ">", b"quot": '"', b"apos": "'"}


def unescape(raw, base=0):
	"""The text of raw XML character data, and where each character's bytes begin: (text, offsets), where offsets has one
	more entry than the text, the last being where the stretch ends. base: the stretch's own position in the part."""
	text, offsets = [], []
	at = 0
	length = len(raw)
	while at < length:
		match = _REFERENCE.match(raw, at) if raw[at] == 0x26 else None
		if match:
			name = match.group(1)
			if name.startswith(b"#x"):
				char = chr(int(name[2:], 16))
			elif name.startswith(b"#"):
				char = chr(int(name[1:]))
			else:
				char = _NAMED[name]
			text.append(char)
			offsets.append(base + at)
			at = match.end()
			continue
		first = raw[at]
		if first == 0x0D:
			# A carriage return, alone or before a line feed, is one line end to XML.
			text.append("\n")
			offsets.append(base + at)
			at += 2 if raw[at + 1:at + 2] == b"\n" else 1
			continue
		# One UTF-8 character: its first byte says how long it is.
		size = 1 if first < 0x80 else 2 if first < 0xE0 else 3 if first < 0xF0 else 4
		text.append(raw[at:at + size].decode("utf-8", "replace"))
		offsets.append(base + at)
		at += size
	offsets.append(base + length)
	return "".join(text), offsets


# Characters XML 1.0 does not allow anywhere.
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


def clean(text):
	"""Text as XML can hold it: characters it does not allow are taken out."""
	return _NOT_XML.sub("", str(text or ""))


def escape(text, attribute=False):
	"""Text written as XML character data, or as an attribute's value in double quotes."""
	text = clean(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
	if attribute:
		text = text.replace('"', "&quot;").replace("\n", "&#10;").replace("\t", "&#9;").replace("\r", "&#13;")
	return text


# --- A start tag's attributes, changed in its bytes ---

def _attrPattern(qname):
	return re.compile(rb"(\s" + re.escape(qname.encode("utf-8")) + rb"\s*=\s*)(\"[^\"]*\"|'[^']*')")


def setAttr(tag, qname, value):
	"""A start tag's bytes with an attribute set: its value replaced where it is there, else added before the tag ends."""
	written = b'"' + escape(value, attribute=True).encode("utf-8") + b'"'
	pattern = _attrPattern(qname)
	found = pattern.search(tag)
	if found:
		return tag[:found.start(2)] + written + tag[found.end(2):]
	close = len(tag) - (2 if tag.endswith(b"/>") else 1)
	return tag[:close].rstrip() + b" " + qname.encode("utf-8") + b"=" + written + tag[close:]


def removeAttr(tag, qname):
	"""A start tag's bytes without an attribute, where it has it."""
	found = _attrPattern(qname).search(tag)
	if not found:
		return tag
	return tag[:found.start()] + tag[found.end():]


def renamed(tag, old, new):
	"""A start or end tag's bytes with the element's qualified name changed."""
	oldBytes, newBytes = old.encode("utf-8"), new.encode("utf-8")
	if tag.startswith(b"</" + oldBytes):
		return b"</" + newBytes + tag[2 + len(oldBytes):]
	if tag.startswith(b"<" + oldBytes):
		return b"<" + newBytes + tag[1 + len(oldBytes):]
	raise XmlRefused("a tag is not named as it was read")


# --- Splices ---

def splice(data, changes):
	"""Bytes with each (start, end, new bytes) put in place of what is between start and end. The changes must not
	overlap; two insertions at the same place keep the order they were given in."""
	ordered = sorted(enumerate(changes), key=lambda item: (item[1][0], item[1][1], item[0]))
	out, at = [], 0
	for _order, (start, end, new) in ordered:
		if start < at or end < start:
			raise XmlRefused("two changes overlap")
		out.append(data[at:start])
		out.append(new)
		at = end
	out.append(data[at:])
	return b"".join(out)
