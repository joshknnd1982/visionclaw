# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - files of plain text read as documents: text and logs as paragraphs with their lines, Markdown with its
# headings, lists, tables, code and equations, CSV and TSV as a table with cell references, and JSON, XML and code as
# code with their lines. The encoding is read as a person would guess it: a byte order mark, then UTF-8, then
# Windows-1252, which every byte fits (docs/PLAN-chatbot.md, Phase 2a). No NVDA imports.

import codecs
import csv
import os
import re

from . import model
from .model import Address, Block, Document

# File endings read as code, and the language each is in.
CODE = {
	".py": "python", ".pyw": "python", ".js": "javascript", ".mjs": "javascript", ".ts": "typescript", ".tsx": "typescript",
	".jsx": "javascript", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp", ".cs": "csharp",
	".java": "java", ".kt": "kotlin", ".go": "go", ".rs": "rust", ".rb": "ruby", ".php": "php", ".pl": "perl",
	".lua": "lua", ".swift": "swift", ".vb": "vbnet", ".vbs": "vbscript", ".ps1": "powershell", ".psm1": "powershell",
	".bat": "batch", ".cmd": "batch", ".sh": "bash", ".sql": "sql", ".css": "css", ".scss": "scss", ".ini": "ini",
	".cfg": "ini", ".conf": "ini", ".toml": "toml", ".yaml": "yaml", ".yml": "yaml", ".json": "json", ".xml": "xml",
	".r": "r", ".m": "matlab", ".jl": "julia", ".dart": "dart", ".scala": "scala", ".hs": "haskell", ".tex": "latex",
	".ahk": "autohotkey", ".nsi": "nsis", ".reg": "registry",
}
PLAIN = (".txt", ".text", ".log")
MARKDOWN = (".md", ".markdown")
TABLES = (".csv", ".tsv")
KINDS = PLAIN + MARKDOWN + TABLES + tuple(CODE)
# A block of code or a plain text is kept in pieces of about this many lines, each with its lines as its place.
CODE_LINES = 80
# A paragraph of a log or text file without blank lines is kept in pieces of about this many lines.
TEXT_LINES = 40


def decode(data):
	"""Text from a file's bytes, and the encoding it was read as."""
	for mark, coding in ((codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"),
			(codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16")):
		if data.startswith(mark):
			return data.decode(coding, errors="replace"), coding
	try:
		return data.decode("utf-8"), "utf-8"
	except UnicodeDecodeError:
		return data.decode("cp1252", errors="replace"), "windows-1252"


def readBytes(path, name):
	"""A text file's bytes, refused past the limit."""
	size = os.path.getsize(path)
	if size > model.MAX_TEXT_BYTES:
		raise model.DocumentError(
			f"{name} is larger than {model.MAX_TEXT_BYTES // (1024 * 1024)} MB of text, so it was not read.")
	with open(path, "rb") as handle:
		return handle.read()


def _lines(text):
	return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def plain(path, name, stop=None):
	"""A text or log file: paragraphs at blank lines, each with its lines; a long stretch without blank lines in
	pieces of TEXT_LINES."""
	text, coding = decode(readBytes(path, name))
	doc = Document(path, "text", name, info={"encoding": coding})
	lines = _lines(text)
	start, piece, number = None, [], 0

	def close(end):
		nonlocal piece, start, number
		if piece:
			number += 1
			doc.add(Block(model.PARAGRAPH, "\n".join(piece), address=Address(paragraph=number, lines=(start, end))))
		piece, start = [], None

	for at, line in enumerate(lines, 1):
		if at % 5000 == 0:
			model.check(stop)
		if not line.strip():
			close(at - 1)
			continue
		if start is None:
			start = at
		piece.append(line.rstrip())
		if len(piece) >= TEXT_LINES:
			close(at)
	close(len(lines))
	doc.info["lines"] = len(lines)
	return doc


def code(path, name, language, stop=None):
	"""A file of code, JSON or XML: its text kept exactly, in pieces of CODE_LINES lines."""
	text, coding = decode(readBytes(path, name))
	doc = Document(path, "code", name, info={"encoding": coding, "language": language})
	lines = _lines(text)
	while lines and not lines[-1].strip():
		lines.pop()
	for start in range(0, len(lines), CODE_LINES):
		model.check(stop)
		piece = lines[start:start + CODE_LINES]
		doc.add(Block(model.CODE, "\n".join(piece), address=Address(lines=(start + 1, start + len(piece))), language=language))
	doc.info["lines"] = len(lines)
	if language == "json":
		import json
		try:
			json.loads(text.lstrip("﻿"))
		except ValueError:
			doc.warn(f"{name} is not whole JSON: a program that reads JSON would refuse it.")
	return doc


def sniff(sample, ending):
	"""The character that separates a CSV file's cells: a tab for .tsv; else the one of comma, semicolon and tab that
	splits the first lines most evenly."""
	if ending == ".tsv":
		return "\t"
	best, bestScore = ",", -1
	lines = [line for line in _lines(sample)[:20] if line.strip()]
	for mark in (",", ";", "\t", "|"):
		counts = [len(next(csv.reader([line], delimiter=mark))) for line in lines]
		if not counts or max(counts) < 2:
			continue
		same = sum(1 for count in counts if count == counts[0])
		score = same * 10 + counts[0]
		if score > bestScore:
			best, bestScore = mark, score
	return best


def table(path, name, stop=None):
	"""A CSV or TSV file as one table, each cell with its reference (A1 is the first)."""
	text, coding = decode(readBytes(path, name))
	ending = os.path.splitext(path)[1].lower()
	mark = sniff(text[:20000], ending)
	doc = Document(path, "csv", name, info={"encoding": coding, "separator": mark})
	rows, cells = [], {}
	widest = 0
	try:
		for at, row in enumerate(csv.reader(_lines(text), delimiter=mark), 1):
			if at % 2000 == 0:
				model.check(stop)
			if at > model.MAX_ROWS:
				doc.warn(f"Only the first {model.MAX_ROWS:,} rows of {name} were read.")
				break
			rows.append(row)
			widest = max(widest, len(row))
	except csv.Error:
		doc.warn(f"{name} is not a whole CSV file: some of it may be read wrongly.")
	while rows and not any(cell.strip() for cell in rows[-1]):
		rows.pop()
	if not rows:
		return doc
	for at, row in enumerate(rows, 1):
		row.extend([""] * (widest - len(row)))
		for col, value in enumerate(row, 1):
			if value != "":
				cells[model.ref(at, col)] = model.Cell(value)
	span = f"A1:{model.ref(len(rows), widest)}"
	doc.add(Block(model.TABLE, f"A table of {len(rows)} rows and {widest} columns", address=Address(cells=span),
		rows=rows, cells=cells, headerRows=1, origin=(1, 1)))
	doc.info["rows"], doc.info["columns"] = len(rows), widest
	return doc


# --- Markdown ---

_ATX = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_SETEXT = re.compile(r"^ {0,3}(=+|-+)\s*$")
_FENCE = re.compile(r"^ {0,3}(```+|~~~+)\s*([\w+-]*)")
_ITEM = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_IMAGE = re.compile(r"^\s*!\[([^\]]*)\]\(([^)]*)\)\s*$")
_QUOTE = re.compile(r"^ {0,3}>\s?")
_RULE = re.compile(r"^ {0,3}([-*_])(\s*\1){2,}\s*$")


_LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_INLINE_IMAGE = re.compile(r"!\[([^\]\n]*)\]\([^)]*\)")
_STRONG = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_EMPHASIS = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])|(?<![\w_])_(?=\S)([^_\n]+?)(?<=\S)_(?![\w_])")
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
_CODE_SPAN = re.compile(r"(`+)(.+?)\1")
# A code span, or a backslash before a mark of ASCII punctuation (CommonMark's backslash escape: that character, never a
# mark), whichever comes first; an escape inside a code span is no escape.
_SPAN_OR_ESCAPE = re.compile(r"(`+)(.+?)\1|\\([!-/:-@\[-`{-~])")


def inline(text):
	"""A line of Markdown as it reads: its marks for bold, italic, struck and code taken out, a link as its words with
	the address after them, a picture inside a line as its description. A blind reader hears "star" for every mark."""
	if not text or not any(mark in text for mark in "*_`[!~\\"):
		return text
	spans = []

	def keep(match):
		# A code span keeps what is inside it; an escaped character is itself (Phase 7a: VisionClaw's Markdown files escape
		# the marks their text has, 2026-12-16).
		spans.append(match.group(3) if match.group(3) is not None else match.group(2).strip())
		return f"\0{len(spans) - 1}\0"

	text = _SPAN_OR_ESCAPE.sub(keep, text)
	text = _INLINE_IMAGE.sub(lambda match: f"(picture: {match.group(1).strip()})" if match.group(1).strip() else "", text)
	text = _LINK.sub(lambda match: match.group(1) if match.group(1) == match.group(2) else f"{match.group(1)} ({match.group(2)})", text)
	text = _STRONG.sub(lambda match: match.group(2), text)
	text = _EMPHASIS.sub(lambda match: match.group(1) or match.group(2), text)
	text = _STRIKE.sub(lambda match: match.group(1), text)
	return re.sub("\0(\\d+)\0", lambda match: spans[int(match.group(1))], text)


def _cells(line):
	line = line.strip()
	if line.startswith("|"):
		line = line[1:]
	if line.endswith("|") and not line.endswith("\\|"):
		line = line[:-1]
	return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


def markdown(path, name, stop=None):
	"""A Markdown file with its headings, lists, tables, code, equations, pictures and paragraphs. A front matter
	between --- lines at the top is left out."""
	text, coding = decode(readBytes(path, name))
	return markdownText(text, path, name, coding, stop)


def markdownText(text, path="", name="", coding="utf-8", stop=None):
	doc = Document(path, "markdown", name, info={"encoding": coding})
	lines = _lines(text)
	at = 0
	if lines and lines[0].strip() == "---":
		for end in range(1, min(len(lines), 200)):
			if lines[end].strip() in ("---", "..."):
				at = end + 1
				break
	headings = []
	number = 0
	paragraph, paraStart = [], None
	# The indents of the list items above, so that an item's level is how many of them it is inside.
	indents = []

	def place(first, last, counted=True):
		nonlocal number
		if counted:
			number += 1
		return Address(headings=tuple(text for _level, text in headings), paragraph=number if counted else None,
			lines=(first, last))

	def closeParagraph(end):
		nonlocal paragraph, paraStart
		if paragraph:
			joined = "\n".join(paragraph)
			image = _IMAGE.match(joined) if len(paragraph) == 1 else None
			if image:
				doc.add(Block(model.PICTURE, image.group(1).strip(), address=place(paraStart, end, False),
					picture={"source": image.group(2).strip()}))
			else:
				doc.add(Block(model.PARAGRAPH, inline(joined), address=place(paraStart, end)))
		paragraph, paraStart = [], None

	while at < len(lines):
		if at % 2000 == 0:
			model.check(stop)
		line = lines[at]
		lineNo = at + 1
		stripped = line.strip()
		fence = _FENCE.match(line)
		if fence:
			closeParagraph(lineNo - 1)
			mark, language = fence.group(1), fence.group(2)
			body = []
			at += 1
			while at < len(lines) and not lines[at].strip().startswith(mark[0] * len(mark)):
				body.append(lines[at])
				at += 1
			doc.add(Block(model.CODE, "\n".join(body), address=place(lineNo, min(at + 1, len(lines)), False),
				language=language))
			at += 1
			continue
		if stripped.startswith("$$"):
			closeParagraph(lineNo - 1)
			body = [stripped[2:]]
			end = at
			if not (len(stripped) > 2 and stripped.endswith("$$")):
				end = at + 1
				while end < len(lines) and "$$" not in lines[end]:
					body.append(lines[end])
					end += 1
				if end < len(lines):
					body.append(lines[end].split("$$")[0])
			equation = " ".join(" ".join(body).replace("$$", " ").split())
			doc.add(Block(model.MATH, equation, address=place(lineNo, end + 1, False), math={"latex": equation}))
			at = end + 1
			continue
		heading = _ATX.match(line)
		if heading:
			closeParagraph(lineNo - 1)
			level, title = len(heading.group(1)), inline(heading.group(2).strip())
			headings = [(depth, text) for depth, text in headings if depth < level] + [(level, title)]
			doc.add(Block(model.HEADING, title, level=level, address=place(lineNo, lineNo)))
			at += 1
			continue
		if paragraph and _SETEXT.match(line) and len(paragraph) == 1 and not _ITEM.match(paragraph[0]):
			level = 1 if stripped.startswith("=") else 2
			title = inline(paragraph[0].strip())
			paragraph, paraStart = [], None
			headings = [(depth, text) for depth, text in headings if depth < level] + [(level, title)]
			doc.add(Block(model.HEADING, title, level=level, address=place(lineNo - 1, lineNo)))
			at += 1
			continue
		if _RULE.match(line) and not paragraph:
			at += 1
			continue
		if "|" in line and at + 1 < len(lines) and _TABLE_RULE.match(lines[at + 1]) and "|" in lines[at + 1]:
			closeParagraph(lineNo - 1)
			rows = [[inline(cell) for cell in _cells(line)]]
			end = at + 2
			while end < len(lines) and "|" in lines[end] and lines[end].strip():
				rows.append([inline(cell) for cell in _cells(lines[end])])
				end += 1
			widest = max(len(row) for row in rows)
			for row in rows:
				row.extend([""] * (widest - len(row)))
			doc.add(Block(model.TABLE, f"A table of {len(rows)} rows and {widest} columns", address=place(lineNo, end, False),
				rows=rows, headerRows=1))
			at = end
			continue
		item = _ITEM.match(line)
		if item:
			closeParagraph(lineNo - 1)
			indent = len(item.group(1).expandtabs(4))
			while indents and indents[-1] >= indent:
				indents.pop()
			indents.append(indent)
			marker = item.group(2)
			doc.add(Block(model.ITEM, inline(item.group(3).strip()), level=len(indents),
				address=place(lineNo, lineNo), marker=None if marker in "-*+" else marker))
			at += 1
			continue
		quote = _QUOTE.match(line)
		if quote:
			closeParagraph(lineNo - 1)
			body = []
			end = at
			while end < len(lines) and _QUOTE.match(lines[end]):
				body.append(_QUOTE.sub("", lines[end]))
				end += 1
			doc.add(Block(model.PARAGRAPH, inline("\n".join(body).strip()), address=place(lineNo, end), quote=True))
			at = end
			continue
		if not stripped:
			closeParagraph(lineNo - 1)
			at += 1
			continue
		if indents and not line[:1].isspace():
			indents = []
		if paraStart is None:
			paraStart = lineNo
		paragraph.append(line.strip())
		at += 1
	closeParagraph(len(lines))
	for block in doc.blocks:
		if block.kind == model.HEADING:
			doc.title = doc.title or block.text
			break
	doc.title = doc.title or name
	return doc


def read(path, name, stop=None):
	"""Any file of plain text, by its ending."""
	ending = os.path.splitext(path)[1].lower()
	if ending in MARKDOWN:
		doc = markdown(path, name, stop)
		first = next((block.text for block in doc.blocks if block.kind == model.HEADING and block.level == 1), "")
		doc.title = first or name
		return doc
	if ending in TABLES:
		return table(path, name, stop)
	if ending in CODE:
		return code(path, name, CODE[ending], stop)
	return plain(path, name, stop)
