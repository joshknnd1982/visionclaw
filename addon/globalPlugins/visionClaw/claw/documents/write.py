# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - new files made from blocks and tables (Phase 7a of docs/PLAN-chatbot.md): a text file, Markdown, CSV, a web
# page, a Word document, a LibreOffice Writer document, an Excel workbook, a LibreOffice Calc spreadsheet, a PowerPoint
# presentation and a LibreOffice Impress presentation, each written by plain code with only what NVDA's Python ships
# (zipfile, csv, re), so that what a screen reader needs is in the file itself:
# - real headings: Word's own heading styles with their outline levels, LibreOffice's headings with theirs, h1 to h6, a
#   slide's title in its title placeholder; levels that skip are made whole and the first is level 1 (tidy);
# - real lists: Word's numbering, LibreOffice's list styles, nested ul and ol, a slide's bullets at their levels, each
#   numbered list counted from its own start;
# - tables with their header row: repeated as a header row in Word (tblHeader), LibreOffice's header rows, th with
#   scope="col", the first row of a slide's table marked as its header, and in Excel the name NVDA and JAWS read column
#   headers from ("ColumnTitle", read in NVDA 2026.3.1's NVDAObjects/window/excel.py, populateHeaderCellTrackerFromNames);
# - the document's title and language; numbers in a spreadsheet kept as numbers in the format they were written in, and
#   only where Phase 2a's reader shows them back exactly so (numberOf).
# The parts of a PowerPoint package (presentation, slide master, layout, theme) follow Microsoft Learn's "Create a
# presentation document by providing a file name" (Open XML SDK, read on 2026-12-16). Nothing in a file is run; a file
# that is there is never written over (freePath, save); what is written is read back by Phase 2a's readers and held
# against what was meant (compare) before the user is told it is saved. No NVDA imports.

import datetime
import difflib
import io
import os
import re
import uuid
import zipfile

from . import model
from . import text as textReader
from . import xlsx as xlsxReader
from .model import Block

# The kinds VisionClaw makes, and what each is called when the user hears it.
ENDINGS = (".docx", ".odt", ".txt", ".md", ".html", ".xlsx", ".ods", ".csv", ".pptx", ".odp")
SAID = {
	".docx": "Word document", ".odt": "LibreOffice Writer document", ".txt": "text file", ".md": "Markdown file",
	".html": "web page", ".xlsx": "Excel workbook", ".ods": "LibreOffice Calc spreadsheet", ".csv": "CSV file",
	".pptx": "PowerPoint presentation", ".odp": "LibreOffice Impress presentation"}
TEXTS = (".docx", ".odt", ".txt", ".md", ".html")
SHEETS = (".xlsx", ".ods", ".csv")
SLIDES = (".pptx", ".odp")
# A file's name is at most this many characters, before its ending.
NAME_CHARS = 120
# More rows than this are not written into one table of a document or a slide; a spreadsheet takes model.MAX_ROWS.
MAX_SHEET_ROWS = 100000


class NothingToWrite(Exception):
	"""There is nothing in what was to be saved: no words, no table."""


class Made:
	"""What build made. data: the file's bytes. said: sentences the user is told about how it was made (what a kind
	cannot hold, how a table was put). sheets: the names of its sheets. slides: how many slides."""

	__slots__ = ("data", "said", "sheets", "slides")

	def __init__(self, data, said=(), sheets=(), slides=0):
		self.data = data
		self.said = list(said)
		self.sheets = list(sheets)
		self.slides = slides

	def __repr__(self):
		return f"Made({len(self.data)} bytes, said={self.said})"


def kindName(ending):
	"""What a kind is called, with its article: "a Word document", "an Excel workbook"."""
	said = SAID.get(ending, "")
	return (("an " if said[:1].lower() in "aeiou" else "a ") + said) if said else ""


# --- What is written, made whole ---

# Characters XML 1.0 cannot hold, and the null and bell a model may write: left out.
_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff￾￿]")


def clean(text):
	return _CONTROL.sub("", str(text or ""))


def _words(text):
	return " ".join(clean(text).split())


def fromMarkdown(text):
	"""An answer written in Markdown as blocks, made whole (tidy)."""
	return tidy(textReader.markdownText(clean(text)).blocks)


def tidy(blocks):
	"""The blocks as they are written: control characters out, empty ones gone, a picture as its description, an
	equation as its line, a table's rows of the same width with its empty rows and trailing empty columns gone; heading
	levels from 1, each at most one deeper than the one before; a list item's level at most one deeper than the item before
	it. A block's own language (the extra "lang", as the note of a translation in the user's language) is kept. New blocks:
	the ones given are not changed."""
	found = []
	for block in blocks or ():
		before = len(found)
		_tidyOne(block, found)
		lang = block.get("lang")
		if lang and len(found) > before:
			found[-1].extra["lang"] = lang
	levels = [block.level for block in found if block.kind == model.HEADING]
	if levels:
		top, before = min(levels), 0
		for block in found:
			if block.kind == model.HEADING:
				block.level = min(max(1, block.level - top + 1), before + 1, 6)
				before = block.level
	before = 0
	for block in found:
		if block.kind == model.ITEM:
			block.level = min(block.level, before + 1, 9)
			before = block.level
		else:
			before = 0
	return found


def _tidyOne(block, found):
	"""One block as it is written, added to found; nothing where it is empty."""
	kind = block.kind
	if kind == model.TABLE:
		rows = [[_words(cell) for cell in row] for row in (block.rows or ())]
		rows = [row for row in rows if any(row)]
		if not rows:
			return
		width = max(len(row) for row in rows)
		while width > 1 and not any(len(row) >= width and row[width - 1] for row in rows):
			width -= 1
		rows = [(row + [""] * width)[:width] for row in rows]
		found.append(Block(model.TABLE, f"A table of {len(rows)} rows and {width} columns", rows=rows, headerRows=1))
		return
	if kind == model.CODE:
		lines = [line.rstrip() for line in clean(block.text).replace("\r\n", "\n").replace("\r", "\n").split("\n")]
		while lines and not lines[-1]:
			lines.pop()
		while lines and not lines[0]:
			lines.pop(0)
		if lines:
			found.append(Block(model.CODE, "\n".join(lines), language=block.get("language") or ""))
		return
	text = "\n".join(" ".join(line.split()) for line in clean(block.text).split("\n")).strip()
	text = "\n".join(line for line in text.split("\n") if line)
	if not text:
		return
	if kind == model.HEADING:
		found.append(Block(model.HEADING, " ".join(text.split()), level=max(1, block.level or 1)))
	elif kind == model.ITEM:
		found.append(Block(model.ITEM, text, level=max(1, block.level or 1), marker=block.get("marker")))
	elif kind == model.PICTURE:
		found.append(Block(model.PARAGRAPH, f"Picture: {text}"))
	else:
		found.append(Block(model.PARAGRAPH, text, quote=block.get("quote") or None))


def titleOf(blocks, fallback=""):
	"""The title of what is written: its first heading, where no table or list comes before it, else the fallback. A
	heading after a table or a list heads a section of the answer, not the answer (found with the real Qwen4 35B A3B on
	2026-12-16: a study schedule was named "Tips for Customizing This Schedule", a heading under its table)."""
	for block in blocks or ():
		if block.kind in (model.TABLE, model.ITEM):
			break
		if block.kind == model.HEADING and block.text.strip():
			return _words(block.text) or _words(fallback)
	return _words(fallback)


def language(code):
	"""A language's code as documents write it: "en_US" is "en-US"; nothing is "en-US"."""
	code = str(code or "").strip().replace("_", "-")
	if not re.match(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$", code):
		return "en-US"
	parts = code.split("-")
	return "-".join([parts[0].lower()] + [part.upper() if len(part) == 2 else part for part in parts[1:]])


def _split(lang):
	parts = language(lang).split("-")
	return parts[0], (parts[1] if len(parts) > 1 and len(parts[1]) == 2 else "")


_LETTER_COUNTRIES = ("US", "CA", "MX", "PH", "CL", "CO", "VE", "PR")


def _x(text):
	"""Text for XML, escaped."""
	return clean(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _numberMark(marker):
	"""The number a list's marker starts at ("3." is 3), or 1."""
	found = re.match(r"\s*(\d{1,6})", str(marker or ""))
	return int(found.group(1)) if found else 1


def _runs(blocks):
	"""The blocks in order, with each list (a run of items) as one ("list", [items]); a numbered list after a bulleted
	one, or the other way round, is a list of its own."""
	found, current = [], None
	for block in blocks:
		if block.kind != model.ITEM:
			current = None
			found.append(block)
			continue
		numbered = bool(block.get("marker"))
		if current is not None and block.level == 1 and current["first"] != numbered:
			current = None
		if current is None:
			current = {"first": numbered if block.level == 1 else None, "items": []}
			found.append(("list", current["items"]))
		if current["first"] is None and block.level == 1:
			current["first"] = numbered
		current["items"].append(block)
	return found


def _levels(items):
	"""For a list: at each level (1 to 9) whether it is numbered and where it starts, from its first item there."""
	kinds = {}
	for item in items:
		if item.level not in kinds:
			kinds[item.level] = (bool(item.get("marker")), _numberMark(item.get("marker")))
	return kinds


def _nested(items, open_, close, item, end):
	"""A flat list of items made into nested lists: open_(level, numbered, start) opens a list, close(numbered) closes one,
	item(block) begins an item, end() ends it. Items whose level is deeper are inside the item before them."""
	out, stack = [], []
	kinds = _levels(items)
	for block in items:
		numbered = bool(block.get("marker"))
		while len(stack) > block.level:
			out.append(end())
			out.append(close(stack.pop()[0]))
		if len(stack) == block.level:
			out.append(end())
			if stack[-1][0] != numbered:
				out.append(close(stack.pop()[0]))
				out.append(open_(block.level, numbered, kinds.get(block.level, (numbered, 1))[1]))
				stack.append((numbered,))
		while len(stack) < block.level:
			out.append(open_(len(stack) + 1, numbered, kinds.get(len(stack) + 1, (numbered, 1))[1]))
			stack.append((numbered,))
		out.append(item(block))
	while stack:
		out.append(end())
		out.append(close(stack.pop()[0]))
	return "".join(out)


def _sections(blocks):
	"""(the tables, the blocks that are not tables)."""
	return [block for block in blocks if block.kind == model.TABLE], [block for block in blocks if block.kind != model.TABLE]


def _numbered(items):
	"""The number shown at each item of a list, as the readers count it: a level counts from its start, and a deeper level
	starts again after an item above it."""
	kinds, counts, shown = _levels(items), {}, []
	for block in items:
		numbered, start = kinds.get(block.level, (False, 1))
		for deeper in [level for level in counts if level > block.level]:
			del counts[deeper]
		counts[block.level] = counts.get(block.level, start - 1) + 1
		shown.append(counts[block.level] if bool(block.get("marker")) else None)
	return shown


# --- Plain text and Markdown ---

def _txt(blocks, title):
	lines = []
	for part in _runs(blocks):
		if isinstance(part, tuple):
			for item, number in zip(part[1], _numbered(part[1])):
				mark = f"{number}. " if number is not None else "- "
				lines.append("  " * (item.level - 1) + mark + item.text.replace("\n", " "))
			lines.append("")
			continue
		block = part
		if block.kind == model.TABLE:
			lines.extend("\t".join(row) for row in block.rows)
		else:
			lines.extend(block.text.split("\n"))
		lines.append("")
	while lines and not lines[-1]:
		lines.pop()
	return ("\r\n".join(lines) + "\r\n").encode("utf-8")


# Markdown's own marks, escaped where they would be read as marks, so that a Markdown program shows the text as it is
# (CommonMark's backslash escapes): a star, a backtick, a square bracket and a doubled tilde anywhere; an angle bracket
# where it would begin a tag or a link; a backslash before a mark; an ampersand that would begin an entity; and at the
# start of a line, what would begin a heading, a quote, a list or a line under a heading. Everywhere else the text is left
# as it is, so that it reads well in a plain text editor too.
_MD_ANYWHERE = re.compile(
	r"\\(?=[!-/:-@\[-`{-~])|[*`\[]|~~|<(?=[A-Za-z][A-Za-z0-9-]*(?:[\s/>]|$)|/[A-Za-z]|[!?]|[A-Za-z][A-Za-z0-9+.-]{1,31}:|[^\s<>]+@)"
	r"|&(?=#?\w+;)|(?<![^\W_])_|_(?![^\W_])")
_MD_LINE = re.compile(r"^(\s*)(#|>|[-+](?=\s|$)|=+\s*$|-+\s*$|(\d{1,9})([.)])(?=\s|$))")


def _mdText(text):
	"""Text as Markdown that means it."""
	lines = []
	for line in text.split("\n"):
		line = _MD_ANYWHERE.sub(lambda match: "\\" + match.group() if match.group() != "~~" else "\\~\\~", line)
		found = _MD_LINE.match(line)
		if found:
			if found.group(3):
				line = found.group(1) + found.group(3) + "\\" + line[found.end(3):]
			else:
				line = found.group(1) + "\\" + line[len(found.group(1)):]
		lines.append(line)
	return "\n".join(lines)


def _mdCell(text):
	return _mdText(text).replace("|", "\\|")


def _md(blocks, title):
	lines = []
	for part in _runs(blocks):
		if isinstance(part, tuple):
			for item, number in zip(part[1], _numbered(part[1])):
				mark = f"{number}. " if number is not None else "- "
				lines.append("    " * (item.level - 1) + mark + _mdText(item.text.replace("\n", " ")))
			lines.append("")
			continue
		block = part
		if block.kind == model.HEADING:
			# A heading that ends with # has a closing sequence of its own, which Markdown takes off and leaves the rest.
			text = _MD_ANYWHERE.sub(lambda match: "\\" + match.group() if match.group() != "~~" else "\\~\\~", block.text)
			lines.append("#" * block.level + " " + text + (" #" if text.endswith("#") else ""))
		elif block.kind == model.TABLE:
			lines.append("| " + " | ".join(_mdCell(cell) for cell in block.rows[0]) + " |")
			lines.append("| " + " | ".join("---" for _cell in block.rows[0]) + " |")
			for row in block.rows[1:]:
				lines.append("| " + " | ".join(_mdCell(cell) for cell in row) + " |")
		elif block.kind == model.CODE:
			fence = "~~~" if "```" in block.text else "```"
			lines.append(fence + (block.get("language") or ""))
			lines.extend(block.text.split("\n"))
			lines.append(fence)
		elif block.get("quote"):
			lines.extend("> " + line for line in _mdText(block.text).split("\n"))
		else:
			lines.extend(_mdText(block.text).split("\n"))
		lines.append("")
	while lines and not lines[-1]:
		lines.pop()
	return ("\n".join(lines) + "\n").encode("utf-8")


# --- A web page ---

def _htmlText(text):
	return "<br>\n".join(_x(line) for line in text.split("\n"))


def _langAttribute(block):
	"""A block's own language as an attribute, or ""."""
	lang = block.get("lang")
	return f' lang="{language(lang)}"' if lang else ""


def _html(blocks, title, lang):
	body = []
	for part in _runs(blocks):
		if isinstance(part, tuple):
			body.append(_nested(
				part[1],
				lambda level, numbered, start: ("<ol" + (f' start="{start}"' if start != 1 else "") + ">\n") if numbered else "<ul>\n",
				lambda numbered: "</ol>\n" if numbered else "</ul>\n",
				lambda block: f"<li{_langAttribute(block)}>{_htmlText(block.text)}\n",
				lambda: "</li>\n"))
			continue
		block = part
		if block.kind == model.HEADING:
			body.append(f"<h{block.level}{_langAttribute(block)}>{_x(block.text)}</h{block.level}>\n")
		elif block.kind == model.TABLE:
			rows = block.rows
			body.append("<table>\n<thead>\n<tr>" + "".join(f'<th scope="col">{_x(cell)}</th>' for cell in rows[0]) + "</tr>\n</thead>\n")
			body.append("<tbody>\n" + "".join("<tr>" + "".join(f"<td>{_x(cell)}</td>" for cell in row) + "</tr>\n" for row in rows[1:])
				+ "</tbody>\n</table>\n")
		elif block.kind == model.CODE:
			body.append(f"<pre><code>{_x(block.text)}</code></pre>\n")
		elif block.get("quote"):
			body.append(f"<blockquote><p{_langAttribute(block)}>{_htmlText(block.text)}</p></blockquote>\n")
		else:
			body.append(f"<p{_langAttribute(block)}>{_htmlText(block.text)}</p>\n")
	page = (f'<!DOCTYPE html>\n<html lang="{language(lang)}">\n<head>\n<meta charset="utf-8">\n'
		'<meta name="viewport" content="width=device-width, initial-scale=1">\n<meta name="generator" content="VisionClaw">\n'
		f"<title>{_x(title)}</title>\n</head>\n<body>\n<main>\n{''.join(body)}</main>\n</body>\n</html>\n")
	return page.encode("utf-8")


# --- Packages ---

DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


def _zip(parts, mimetype=None):
	"""A zip of parts {name: text or bytes}, in their order; an OpenDocument's mimetype first, stored and without extra
	fields, as the standard asks."""
	data = io.BytesIO()
	with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
		if mimetype:
			info = zipfile.ZipInfo("mimetype", date_time=(2026, 1, 1, 0, 0, 0))
			info.compress_type = zipfile.ZIP_STORED
			archive.writestr(info, mimetype.encode("ascii"))
		for name, content in parts.items():
			info = zipfile.ZipInfo(name, date_time=_now().timetuple()[:6])
			info.compress_type = zipfile.ZIP_DEFLATED
			archive.writestr(info, content if isinstance(content, bytes) else content.encode("utf-8"))
	return data.getvalue()


_NOW = [None]


def _now():
	return _NOW[0] or datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp():
	return _now().strftime("%Y-%m-%dT%H:%M:%SZ")


RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"


def _rels(entries):
	body = "".join(f'<Relationship Id="{ident}" Type="{kind}" Target="{target}"/>' for ident, kind, target in entries)
	return DECL + f'<Relationships xmlns="{PKG_RELS}">{body}</Relationships>'


def _types(overrides, defaults=()):
	body = '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
	body += '<Default Extension="xml" ContentType="application/xml"/>'
	body += "".join(f'<Default Extension="{ext}" ContentType="{kind}"/>' for ext, kind in defaults)
	body += "".join(f'<Override PartName="{part}" ContentType="{kind}"/>' for part, kind in overrides)
	return DECL + f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{body}</Types>'


def _core(title, lang):
	return (DECL + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
		'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
		'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
		f"<dc:title>{_x(title)}</dc:title><dc:language>{language(lang)}</dc:language>"
		f'<dcterms:created xsi:type="dcterms:W3CDTF">{_stamp()}</dcterms:created>'
		f'<dcterms:modified xsi:type="dcterms:W3CDTF">{_stamp()}</dcterms:modified></cp:coreProperties>')


def _app():
	return (DECL + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
		'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"><Application>VisionClaw</Application>'
		"</Properties>")


_CORE_TYPE = "application/vnd.openxmlformats-package.core-properties+xml"
_APP_TYPE = "application/vnd.openxmlformats-officedocument.extended-properties+xml"
_PACKAGE_RELS = (
	("rId2", f"{PKG_RELS}/metadata/core-properties", "docProps/core.xml"),
	("rId3", f"{RELS}/extended-properties", "docProps/app.xml"))


# --- Word ---

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_WNS = f'xmlns:w="{W}" xmlns:r="{RELS}"'


def _wRuns(text, bold=False, mono=False, lang=""):
	props = ""
	if bold or mono or lang:
		props = "<w:rPr>" + ('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>' if mono else "") + (
			"<w:b/><w:bCs/>" if bold else "") + (f'<w:lang w:val="{language(lang)}"/>' if lang else "") + "</w:rPr>"
	parts = []
	for at, line in enumerate(text.split("\n")):
		if at:
			parts.append(f"<w:r>{props}<w:br/></w:r>")
		for place, piece in enumerate(line.split("\t")):
			if place:
				parts.append(f"<w:r>{props}<w:tab/></w:r>")
			if piece:
				parts.append(f'<w:r>{props}<w:t xml:space="preserve">{_x(piece)}</w:t></w:r>')
	return "".join(parts)


def _wPara(text, style="", extra="", bold=False, mono=False, lang=""):
	props = (f'<w:pStyle w:val="{style}"/>' if style else "") + extra
	return f"<w:p>{'<w:pPr>' + props + '</w:pPr>' if props else ''}{_wRuns(text, bold, mono, lang)}</w:p>"


def _docxStyles(lang):
	head, sizes = [], (36, 30, 26, 24, 22, 22)
	for level in range(1, 7):
		size = sizes[level - 1]
		head.append(
			f'<w:style w:type="paragraph" w:styleId="Heading{level}"><w:name w:val="heading {level}"/><w:basedOn w:val="Normal"/>'
			f'<w:next w:val="Normal"/><w:uiPriority w:val="9"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/>'
			f'<w:spacing w:before="{360 if level == 1 else 240}" w:after="120"/><w:outlineLvl w:val="{level - 1}"/></w:pPr>'
			f'<w:rPr><w:b/><w:bCs/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr></w:style>')
	border = "".join(f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
		for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
	return (DECL + f"<w:styles {_WNS}><w:docDefaults><w:rPrDefault><w:rPr>"
		'<w:rFonts w:ascii="Calibri" w:eastAsia="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="24"/><w:szCs w:val="24"/>'
		f'<w:lang w:val="{language(lang)}" w:eastAsia="{language(lang)}" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>'
		'<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
		'<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
		+ "".join(head) +
		'<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/>'
		'<w:uiPriority w:val="34"/><w:qFormat/><w:pPr><w:ind w:left="720"/><w:contextualSpacing/></w:pPr></w:style>'
		'<w:style w:type="paragraph" w:styleId="Quote"><w:name w:val="Quote"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>'
		'<w:uiPriority w:val="29"/><w:qFormat/><w:pPr><w:ind w:left="864" w:right="864"/></w:pPr><w:rPr><w:i/><w:iCs/></w:rPr></w:style>'
		'<w:style w:type="paragraph" w:customStyle="1" w:styleId="Code"><w:name w:val="Code"/><w:basedOn w:val="Normal"/>'
		'<w:qFormat/><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
		'<w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:style>'
		'<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/>'
		'<w:uiPriority w:val="1"/><w:semiHidden/><w:unhideWhenUsed/></w:style>'
		'<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:uiPriority w:val="99"/>'
		'<w:semiHidden/><w:unhideWhenUsed/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
		'<w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
		'<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:basedOn w:val="TableNormal"/>'
		'<w:uiPriority w:val="39"/><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
		f"<w:tblPr><w:tblBorders>{border}</w:tblBorders></w:tblPr></w:style>"
		'<w:style w:type="numbering" w:default="1" w:styleId="NoList"><w:name w:val="No List"/><w:uiPriority w:val="99"/>'
		"<w:semiHidden/><w:unhideWhenUsed/></w:style></w:styles>")


_BULLETS = ("•", "◦", "▪")


def _docxNumbering(lists):
	"""numbering.xml: one abstract list and one list for each list of the document, so that each numbered list counts
	from its own start."""
	abstracts, nums = [], []
	for index, items in enumerate(lists):
		kinds = _levels(items)
		levels = []
		for ilvl in range(9):
			numbered, start = kinds.get(ilvl + 1, (False, 1))
			if numbered:
				fmt, text = "decimal", f"%{ilvl + 1}."
			else:
				fmt, text = "bullet", _BULLETS[ilvl % len(_BULLETS)]
			levels.append(
				f'<w:lvl w:ilvl="{ilvl}"><w:start w:val="{start}"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{text}"/>'
				f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{720 * (ilvl + 1)}" w:hanging="360"/></w:pPr></w:lvl>')
		abstracts.append(f'<w:abstractNum w:abstractNumId="{index}"><w:multiLevelType w:val="hybridMultilevel"/>'
			f'{"".join(levels)}</w:abstractNum>')
		nums.append(f'<w:num w:numId="{index + 1}"><w:abstractNumId w:val="{index}"/></w:num>')
	return DECL + f"<w:numbering {_WNS}>{''.join(abstracts)}{''.join(nums)}</w:numbering>"


def _docx(blocks, title, lang):
	_language, country = _split(lang)
	letter = country in _LETTER_COUNTRIES
	width = 12240 if letter else 11906
	height = 15840 if letter else 16838
	textWidth = width - 2880
	body, lists = [], []
	for part in _runs(blocks):
		if isinstance(part, tuple):
			lists.append(part[1])
			numId = len(lists)
			for item in part[1]:
				body.append(_wPara(item.text, "ListParagraph",
					f'<w:numPr><w:ilvl w:val="{item.level - 1}"/><w:numId w:val="{numId}"/></w:numPr>', lang=item.get("lang") or ""))
			continue
		block = part
		if block.kind == model.HEADING:
			body.append(_wPara(block.text, f"Heading{block.level}", lang=block.get("lang") or ""))
		elif block.kind == model.TABLE:
			columns = len(block.rows[0])
			each = max(400, textWidth // max(1, columns))
			grid = "".join(f'<w:gridCol w:w="{each}"/>' for _column in range(columns))
			rows = []
			for at, row in enumerate(block.rows):
				header = at == 0
				cells = "".join(f'<w:tc><w:tcPr><w:tcW w:w="{each}" w:type="dxa"/></w:tcPr>{_wPara(cell, bold=header)}</w:tc>' for cell in row)
				rows.append(f"<w:tr>{'<w:trPr><w:tblHeader/></w:trPr>' if header else ''}{cells}</w:tr>")
			body.append('<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/>'
				'<w:tblLook w:val="0420" w:firstRow="1" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
				f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>")
		elif block.kind == model.CODE:
			for line in block.text.split("\n"):
				body.append(_wPara(line, "Code"))
		elif block.get("quote"):
			body.append(_wPara(block.text, "Quote", lang=block.get("lang") or ""))
		else:
			body.append(_wPara(block.text, lang=block.get("lang") or ""))
	if not body or body[-1].startswith("<w:tbl>"):
		# Word ends a document with a paragraph, also after a table.
		body.append("<w:p/>")
	section = (f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
		'w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
	document = DECL + f"<w:document {_WNS}><w:body>{''.join(body)}{section}</w:body></w:document>"
	settings = (DECL + f'<w:settings {_WNS}><w:defaultTabStop w:val="720"/><w:characterSpacingControl w:val="doNotCompress"/>'
		'<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/>'
		"</w:compat></w:settings>")
	word = "application/vnd.openxmlformats-officedocument.wordprocessingml"
	overrides = [("/word/document.xml", f"{word}.document.main+xml"), ("/word/styles.xml", f"{word}.styles+xml"),
		("/word/settings.xml", f"{word}.settings+xml")]
	documentRels = [("rId1", f"{RELS}/styles", "styles.xml"), ("rId2", f"{RELS}/settings", "settings.xml")]
	parts = {}
	if lists:
		overrides.append(("/word/numbering.xml", f"{word}.numbering+xml"))
		documentRels.append(("rId3", f"{RELS}/numbering", "numbering.xml"))
	overrides += [("/docProps/core.xml", _CORE_TYPE), ("/docProps/app.xml", _APP_TYPE)]
	parts["[Content_Types].xml"] = _types(overrides)
	parts["_rels/.rels"] = _rels((("rId1", f"{RELS}/officeDocument", "word/document.xml"),) + _PACKAGE_RELS)
	parts["word/document.xml"] = document
	parts["word/_rels/document.xml.rels"] = _rels(documentRels)
	parts["word/styles.xml"] = _docxStyles(lang)
	parts["word/settings.xml"] = settings
	if lists:
		parts["word/numbering.xml"] = _docxNumbering(lists)
	parts["docProps/core.xml"] = _core(title, lang)
	parts["docProps/app.xml"] = _app()
	return _zip(parts)


# --- OpenDocument ---

_ODF_NS = (
	'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
	'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
	'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
	'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
	'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
	'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
	'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:dc="http://purl.org/dc/elements/1.1/" '
	'xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" '
	'xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0" '
	'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
	'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"')
ODF_VERSION = "1.3"
_ODF_TYPES = {".odt": "application/vnd.oasis.opendocument.text", ".ods": "application/vnd.oasis.opendocument.spreadsheet",
	".odp": "application/vnd.oasis.opendocument.presentation"}


def _odfText(text):
	"""Text for a text:p: spaces that would be lost as runs of white space are written as text:s, tabs as text:tab, line
	breaks as text:line-break."""
	out = []
	for at, line in enumerate(text.split("\n")):
		if at:
			out.append("<text:line-break/>")
		for place, piece in enumerate(line.split("\t")):
			if place:
				out.append("<text:tab/>")
			lead = len(piece) - len(piece.lstrip(" "))
			if lead:
				out.append(f'<text:s text:c="{lead}"/>')
			piece = piece[lead:]
			out.append(re.sub(" {2,}", lambda match: f' <text:s text:c="{len(match.group()) - 1}"/>', _x(piece)))
	return "".join(out)


def _odfListStyle(name, items):
	kinds = _levels(items)
	levels = []
	for level in range(1, 11):
		numbered, start = kinds.get(level, (False, 1))
		indent = 0.635 * (level + 1)
		props = ('<style:list-level-properties text:list-level-position-and-space-mode="label-alignment">'
			f'<style:list-level-label-alignment text:label-followed-by="listtab" text:list-tab-stop-position="{indent:.3f}cm" '
			f'fo:text-indent="-0.635cm" fo:margin-left="{indent:.3f}cm"/></style:list-level-properties>')
		if numbered:
			levels.append(f'<text:list-level-style-number text:level="{level}" style:num-suffix="." style:num-format="1" '
				f'text:start-value="{start}">{props}</text:list-level-style-number>')
		else:
			levels.append(f'<text:list-level-style-bullet text:level="{level}" text:bullet-char="{_BULLETS[(level - 1) % 3]}">'
				f"{props}</text:list-level-style-bullet>")
	return f'<text:list-style style:name="{name}">{"".join(levels)}</text:list-style>'


def _odfList(name, items, paragraphStyle=""):
	"""A list. paragraphStyle: the name of its paragraphs' style, or a function of an item that gives it."""

	def style(block):
		named = paragraphStyle(block) if callable(paragraphStyle) else paragraphStyle
		return f' text:style-name="{named}"' if named else ""

	made = _nested(
		items,
		lambda level, numbered, start: f'<text:list text:style-name="{name}">' if level == 1 else "<text:list>",
		lambda numbered: "</text:list>",
		lambda block: f"<text:list-item><text:p{style(block)}>{_odfText(block.text)}</text:p>",
		lambda: "</text:list-item>")
	return made


def _odfMeta(title, lang):
	return (DECL.replace(' standalone="yes"', "") + f'<office:document-meta {_ODF_NS} office:version="{ODF_VERSION}">'
		f"<office:meta><meta:generator>VisionClaw</meta:generator><dc:title>{_x(title)}</dc:title>"
		f"<dc:language>{language(lang)}</dc:language><meta:creation-date>{_now().strftime('%Y-%m-%dT%H:%M:%S')}</meta:creation-date>"
		"</office:meta></office:document-meta>")


def _odfManifest(ending, names):
	entries = "".join(f'<manifest:file-entry manifest:full-path="{name}" manifest:media-type="text/xml"/>' for name in names)
	return (DECL.replace(' standalone="yes"', "") + '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
		f'manifest:version="{ODF_VERSION}"><manifest:file-entry manifest:full-path="/" manifest:version="{ODF_VERSION}" '
		f'manifest:media-type="{_ODF_TYPES[ending]}"/>{entries}</manifest:manifest>')


def _odfPackage(ending, content, styles, title, lang):
	parts = {"content.xml": content, "styles.xml": styles, "meta.xml": _odfMeta(title, lang)}
	parts["META-INF/manifest.xml"] = _odfManifest(ending, list(parts))
	return _zip(parts, _ODF_TYPES[ending])


def _odfLanguage(lang):
	code, country = _split(lang)
	return f'fo:language="{code}"' + (f' fo:country="{country}"' if country else "")


_XML = '<?xml version="1.0" encoding="UTF-8"?>\n'


def _odtStyles(lang):
	heads = []
	for level in range(1, 7):
		size = (130, 115, 101, 95, 85, 85)[level - 1]
		heads.append(
			f'<style:style style:name="Heading_20_{level}" style:display-name="Heading {level}" style:family="paragraph" '
			f'style:parent-style-name="Heading" style:next-style-name="Text_20_body" style:default-outline-level="{level}" '
			f'style:class="text"><style:text-properties fo:font-size="{size}%" fo:font-weight="bold"/></style:style>')
	outline = "".join(
		f'<text:outline-level-style text:level="{level}" style:num-format=""><style:list-level-properties '
		'text:list-level-position-and-space-mode="label-alignment"><style:list-level-label-alignment '
		'text:label-followed-by="listtab"/></style:list-level-properties></text:outline-level-style>' for level in range(1, 11))
	return (_XML + f'<office:document-styles {_ODF_NS} office:version="{ODF_VERSION}"><office:styles>'
		f'<style:default-style style:family="paragraph"><style:text-properties {_odfLanguage(lang)}/></style:default-style>'
		'<style:style style:name="Standard" style:family="paragraph" style:class="text"/>'
		'<style:style style:name="Heading" style:family="paragraph" style:parent-style-name="Standard" '
		'style:next-style-name="Text_20_body" style:class="text"><style:paragraph-properties fo:margin-top="0.423cm" '
		'fo:margin-bottom="0.212cm" fo:keep-with-next="always"/><style:text-properties fo:font-size="14pt"/></style:style>'
		'<style:style style:name="Text_20_body" style:display-name="Text body" style:family="paragraph" '
		'style:parent-style-name="Standard" style:class="text"><style:paragraph-properties fo:margin-top="0cm" '
		'fo:margin-bottom="0.247cm"/></style:style>'
		+ "".join(heads) +
		'<style:style style:name="Quotations" style:family="paragraph" style:parent-style-name="Standard" style:class="html">'
		'<style:paragraph-properties fo:margin-left="1cm" fo:margin-right="1cm"/><style:text-properties fo:font-style="italic"/></style:style>'
		'<style:style style:name="Preformatted_20_Text" style:display-name="Preformatted Text" style:family="paragraph" '
		'style:parent-style-name="Standard" style:class="html"><style:paragraph-properties fo:margin-top="0cm" '
		'fo:margin-bottom="0cm"/><style:text-properties style:font-name="Liberation Mono" fo:font-family="&apos;Liberation Mono&apos;" '
		'fo:font-size="10pt"/></style:style>'
		'<style:style style:name="Table_20_Contents" style:display-name="Table Contents" style:family="paragraph" '
		'style:parent-style-name="Standard" style:class="extra"/>'
		'<style:style style:name="Table_20_Heading" style:display-name="Table Heading" style:family="paragraph" '
		'style:parent-style-name="Table_20_Contents" style:class="extra"><style:text-properties fo:font-weight="bold"/></style:style>'
		'<style:style style:name="List_20_Paragraph" style:display-name="List Paragraph" style:family="paragraph" '
		'style:parent-style-name="Standard" style:class="list"/>'
		f'<text:outline-style style:name="Outline">{outline}</text:outline-style></office:styles>'
		'<office:automatic-styles><style:page-layout style:name="pm1"><style:page-layout-properties fo:page-width="21.001cm" '
		'fo:page-height="29.7cm" fo:margin-top="2cm" fo:margin-bottom="2cm" fo:margin-left="2cm" fo:margin-right="2cm"/>'
		'</style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Standard" '
		'style:page-layout-name="pm1"/></office:master-styles></office:document-styles>')


def _odt(blocks, title, lang):
	automatic, body, lists = [], [], 0
	tables = 0
	styled = {}

	def own(parent, block):
		"""The paragraph style of a block: parent, or an automatic style based on it with the block's own language."""
		blockLang = block.get("lang")
		if not blockLang:
			return parent
		key = (parent, language(blockLang))
		if key not in styled:
			styled[key] = f"PLang{len(styled) + 1}"
			automatic.append(f'<style:style style:name="{styled[key]}" style:family="paragraph" style:parent-style-name="{parent}">'
				f"<style:text-properties {_odfLanguage(blockLang)}/></style:style>")
		return styled[key]
	for part in _runs(blocks):
		if isinstance(part, tuple):
			lists += 1
			name = f"L{lists}"
			automatic.append(_odfListStyle(name, part[1]))
			body.append(_odfList(name, part[1], lambda item: own("List_20_Paragraph", item)))
			continue
		block = part
		if block.kind == model.HEADING:
			body.append(f'<text:h text:style-name="{own(f"Heading_20_{block.level}", block)}" text:outline-level="{block.level}">'
				f"{_odfText(block.text)}</text:h>")
		elif block.kind == model.TABLE:
			tables += 1
			columns = len(block.rows[0])
			automatic.append(f'<style:style style:name="Table{tables}" style:family="table"><style:table-properties '
				'style:width="17cm" table:align="margins"/></style:style>')

			def row(cells, header):
				style = "Table_20_Heading" if header else "Table_20_Contents"
				return "<table:table-row>" + "".join(
					f'<table:table-cell office:value-type="string"><text:p text:style-name="{style}">{_odfText(cell)}</text:p>'
					"</table:table-cell>" for cell in cells) + "</table:table-row>"

			body.append(f'<table:table table:name="Table{tables}" table:style-name="Table{tables}">'
				f'<table:table-column table:number-columns-repeated="{columns}"/>'
				f"<table:table-header-rows>{row(block.rows[0], True)}</table:table-header-rows>"
				+ "".join(row(cells, False) for cells in block.rows[1:]) + "</table:table>")
		elif block.kind == model.CODE:
			body.extend(f'<text:p text:style-name="Preformatted_20_Text">{_odfText(line)}</text:p>' for line in block.text.split("\n"))
		elif block.get("quote"):
			body.append(f'<text:p text:style-name="{own("Quotations", block)}">{_odfText(block.text)}</text:p>')
		else:
			body.append(f'<text:p text:style-name="{own("Text_20_body", block)}">{_odfText(block.text)}</text:p>')
	content = (_XML + f'<office:document-content {_ODF_NS} office:version="{ODF_VERSION}">'
		f"<office:automatic-styles>{''.join(automatic)}</office:automatic-styles><office:body><office:text>"
		f"{''.join(body)}</office:text></office:body></office:document-content>")
	return _odfPackage(".odt", content, _odtStyles(lang), title, lang)


# --- Spreadsheets ---

_PLAIN = re.compile(r"^-?(?:0|[1-9]\d{0,14})(?:\.(\d{1,10}))?$")
_GROUPED = re.compile(r"^-?[1-9]\d{0,2}(?:,\d{3})+(?:\.(\d{1,10}))?$")
_PERCENT = re.compile(r"^(-?(?:0|[1-9]\d{0,14})(?:\.(\d{1,10}))?)%$")
_MONEY = re.compile(r"^([$€£¥])((?:0|[1-9]\d{0,2}(?:,\d{3})+|[1-9]\d{0,14})(?:\.(\d{1,10}))?)$")
CURRENCIES = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY"}


class Number:
	"""A cell's text read as a number: its value, Excel's format code, and what OpenDocument needs (decimals, grouping,
	percent, currency's sign)."""

	__slots__ = ("value", "code", "decimals", "grouping", "percent", "symbol")

	def __init__(self, value, code, decimals=0, grouping=False, percent=False, symbol=""):
		self.value = value
		self.code = code
		self.decimals = decimals
		self.grouping = grouping
		self.percent = percent
		self.symbol = symbol


def numberOf(text):
	"""A cell's text as a Number, where it is a number written as a spreadsheet shows one and Phase 2a's reader shows it
	back exactly so (1,200; 12.50; 85.5%; $12.50); else None and it stays text (007, 1/2, a date, a telephone number)."""
	text = str(text or "")
	if not text or text != text.strip() or len(text) > 24:
		return None
	found = None
	match = _PLAIN.match(text)
	if match:
		decimals = len(match.group(1) or "")
		value = float(text) if decimals else int(text)
		code = "General" if model.number(value) == text else ("0." + "0" * decimals if decimals else "0")
		found = Number(value, code, decimals)
	elif _GROUPED.match(text):
		decimals = len(_GROUPED.match(text).group(1) or "")
		bare = text.replace(",", "")
		value = float(bare) if decimals else int(bare)
		found = Number(value, "#,##0" + ("." + "0" * decimals if decimals else ""), decimals, True)
	elif _PERCENT.match(text):
		match = _PERCENT.match(text)
		decimals = len(match.group(2) or "")
		value = float(match.group(1)) / 100
		found = Number(value, "0" + ("." + "0" * decimals if decimals else "") + "%", decimals, percent=True)
	elif _MONEY.match(text):
		match = _MONEY.match(text)
		symbol, number, decimals = match.group(1), match.group(2), len(match.group(3) or "")
		grouping = "," in number
		bare = number.replace(",", "")
		value = float(bare) if decimals else int(bare)
		found = Number(value, f'"{symbol}"' + ("#,##0" if grouping else "0") + ("." + "0" * decimals if decimals else ""),
			decimals, grouping, symbol=symbol)
	if found is None:
		return None
	try:
		shown = xlsxReader.numberText(float(found.value), found.code, xlsxReader.kindOfFormat(found.code))
	except Exception:
		return None
	return found if shown == text else None


_SHEET_BAD = re.compile(r"[\\/\?\*\[\]:]")


def sheetName(name, taken):
	"""A sheet's name Excel takes: none of \\ / ? * [ ] :, at most 31 characters, not beginning or ending with an
	apostrophe, not "History", and none other in the workbook of that name (taken: the names so far, in lower case)."""
	name = " ".join(_SHEET_BAD.sub(" ", clean(name)).split()).strip("'").strip()
	name = name[:31].strip() or "Sheet"
	if name.lower() == "history":
		name = "History sheet"
	base, number = name, 1
	while name.lower() in taken:
		number += 1
		suffix = f" ({number})"
		name = base[:31 - len(suffix)].rstrip() + suffix
	taken.add(name.lower())
	return name


def sheetsOf(blocks, title):
	"""The sheets of a spreadsheet: (name, rows, header) each, and what the user is told about it. A table is a sheet
	named by the heading over it; an answer without a table is one sheet of its lines in column A."""
	tables, rest = _sections(blocks)
	said, sheets, taken = [], [], set()
	if tables:
		heading = ""
		for block in blocks:
			if block.kind == model.HEADING:
				heading = block.text
			elif block.kind == model.TABLE:
				sheets.append((sheetName(heading or (title if len(tables) == 1 else f"Table {len(sheets) + 1}"), taken),
					block.rows[:MAX_SHEET_ROWS], True))
				heading = ""
		if [block for block in rest if block.kind != model.HEADING]:
			said.append("The text around the " + ("table" if len(tables) == 1 else "tables") + " is not in it: a spreadsheet "
				"holds the " + ("table." if len(tables) == 1 else "tables, one on each sheet."))
		elif len(tables) > 1:
			said.append(f"Each of the {len(tables)} tables is on a sheet of its own.")
	else:
		lines = []
		for part in _runs(rest):
			if isinstance(part, tuple):
				for item, number in zip(part[1], _numbered(part[1])):
					lines.append([f"{number}. {item.text}" if number is not None else item.text])
			else:
				lines.extend([line] for line in part.text.split("\n"))
		sheets.append((sheetName(title or "Sheet", taken), lines[:MAX_SHEET_ROWS], False))
		said.append("It has no table, so each line is a row of column A.")
	if any(len(rows) >= MAX_SHEET_ROWS for _name, rows, _header in sheets):
		said.append(f"Only the first {MAX_SHEET_ROWS:,} rows of a table are in it.")
	return sheets, said


def _width(rows, column):
	longest = max((len(row[column]) for row in rows if column < len(row)), default=8)
	return max(8, min(60, longest + 2))


def _xlsx(blocks, title, lang):
	sheets, said = sheetsOf(blocks, title)
	strings, stringIndex = [], {}
	formats, formatIds = [], {}
	builtin = {"General": 0, "0": 1, "0.00": 2, "#,##0": 3, "#,##0.00": 4, "0%": 9, "0.00%": 10}
	# Cell styles: 0 the default, 1 a header (bold); then one for each number format used.
	styleOf = {}

	def string(text):
		if text not in stringIndex:
			stringIndex[text] = len(strings)
			strings.append(text)
		return stringIndex[text]

	def style(code):
		if code == "General":
			return 0
		if code not in styleOf:
			if code in builtin:
				ident = builtin[code]
			else:
				if code not in formatIds:
					formatIds[code] = 164 + len(formatIds)
					formats.append(code)
				ident = formatIds[code]
			styleOf[code] = (2 + len(styleOf), ident)
		return styleOf[code][0]

	sheetParts, names = [], []
	for index, (name, rows, header) in enumerate(sheets):
		width = max(len(row) for row in rows) if rows else 1
		data = []
		for at, row in enumerate(rows, 1):
			cells = []
			for col, text in enumerate(row, 1):
				if text == "":
					continue
				ref = model.ref(at, col)
				if header and at == 1:
					cells.append(f'<c r="{ref}" t="s" s="1"><v>{string(text)}</v></c>')
					continue
				number = numberOf(text)
				if number is not None:
					value = repr(float(number.value)) if isinstance(number.value, float) else str(number.value)
					shown = style(number.code)
					cells.append(f'<c r="{ref}"' + (f' s="{shown}"' if shown else "") + f"><v>{value}</v></c>")
				else:
					cells.append(f'<c r="{ref}" t="s"><v>{string(text)}</v></c>')
			data.append(f'<row r="{at}">{"".join(cells)}</row>')
		columns = "".join(f'<col min="{col}" max="{col}" width="{_width(rows, col - 1)}" customWidth="1"/>' for col in range(1, width + 1))
		pane = ('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
			'<selection pane="bottomLeft" activeCell="A2" sqref="A2"/>') if header and len(rows) > 1 else ""
		selected = ' tabSelected="1"' if index == 0 else ""
		view = f'<sheetView workbookViewId="0"{selected}>{pane}</sheetView>'
		sheetParts.append(DECL + f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{RELS}">'
			f'<sheetViews>{view}</sheetViews><sheetFormatPr defaultRowHeight="15"/><cols>{columns}</cols>'
			f"<sheetData>{''.join(data)}</sheetData></worksheet>")
		if header:
			# The name NVDA (and JAWS) read the column headers of a sheet from: on the first cell of the header row, of its
			# own sheet (NVDA 2026.3.1, NVDAObjects/window/excel.py, ExcelWorksheet.populateHeaderCellTrackerFromNames).
			quoted = name.replace("'", "''")
			names.append(f'<definedName name="ColumnTitle_{uuid.uuid4().hex}" localSheetId="{index}">\'{quoted}\'!$A$1</definedName>')
	sheetsXml = "".join(f'<sheet name="{_x(name)}" sheetId="{index + 1}" r:id="rId{index + 1}"/>' for index, (name, _rows, _header) in enumerate(sheets))
	workbook = (DECL + f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{RELS}">'
		f'<bookViews><workbookView activeTab="0"/></bookViews><sheets>{sheetsXml}</sheets>'
		+ (f"<definedNames>{''.join(names)}</definedNames>" if names else "") + "</workbook>")
	numFmts = (f'<numFmts count="{len(formats)}">' + "".join(
		f'<numFmt numFmtId="{formatIds[code]}" formatCode="{_x(code)}"/>' for code in formats) + "</numFmts>") if formats else ""
	xfs = ['<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>',
		'<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>']
	for code, (_index, ident) in sorted(styleOf.items(), key=lambda item: item[1][0]):
		xfs.append(f'<xf numFmtId="{ident}" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>')
	styles = (DECL + '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' + numFmts +
		'<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
		'<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
		'<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
		'<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
		'<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
		f'<cellXfs count="{len(xfs)}">{"".join(xfs)}</cellXfs>'
		'<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
	shared = (DECL + f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(strings)}" '
		f'uniqueCount="{len(strings)}">' + "".join(f'<si><t xml:space="preserve">{_x(text)}</t></si>' for text in strings) + "</sst>")
	sheet = "application/vnd.openxmlformats-officedocument.spreadsheetml"
	overrides = [("/xl/workbook.xml", f"{sheet}.sheet.main+xml")]
	overrides += [(f"/xl/worksheets/sheet{index + 1}.xml", f"{sheet}.worksheet+xml") for index in range(len(sheets))]
	overrides += [("/xl/styles.xml", f"{sheet}.styles+xml"), ("/xl/sharedStrings.xml", f"{sheet}.sharedStrings+xml"),
		("/docProps/core.xml", _CORE_TYPE), ("/docProps/app.xml", _APP_TYPE)]
	count = len(sheets)
	parts = {"[Content_Types].xml": _types(overrides),
		"_rels/.rels": _rels((("rId1", f"{RELS}/officeDocument", "xl/workbook.xml"),) + _PACKAGE_RELS),
		"xl/workbook.xml": workbook,
		"xl/_rels/workbook.xml.rels": _rels(
			[(f"rId{index + 1}", f"{RELS}/worksheet", f"worksheets/sheet{index + 1}.xml") for index in range(count)]
			+ [(f"rId{count + 1}", f"{RELS}/styles", "styles.xml"), (f"rId{count + 2}", f"{RELS}/sharedStrings", "sharedStrings.xml")]),
		"xl/styles.xml": styles, "xl/sharedStrings.xml": shared}
	for index, part in enumerate(sheetParts):
		parts[f"xl/worksheets/sheet{index + 1}.xml"] = part
	parts["docProps/core.xml"] = _core(title, lang)
	parts["docProps/app.xml"] = _app()
	return Made(_zip(parts), said, [name for name, _rows, _header in sheets])


def _ods(blocks, title, lang):
	sheets, said = sheetsOf(blocks, title)
	dataStyles, cellStyles, styleFor = [], [], {}

	def cellStyle(number):
		key = (number.decimals, number.grouping, number.percent, number.symbol)
		if key not in styleFor:
			ident = len(styleFor) + 1
			digits = (f'<number:number number:decimal-places="{number.decimals}" number:min-decimal-places="{number.decimals}" '
				f'number:min-integer-digits="1"' + (' number:grouping="true"' if number.grouping else "") + "/>")
			if number.percent:
				dataStyles.append(f'<number:percentage-style style:name="N{ident}">{digits}<number:text>%</number:text></number:percentage-style>')
			elif number.symbol:
				dataStyles.append(f'<number:currency-style style:name="N{ident}"><number:currency-symbol>{_x(number.symbol)}'
					f"</number:currency-symbol>{digits}</number:currency-style>")
			else:
				dataStyles.append(f'<number:number-style style:name="N{ident}">{digits}</number:number-style>')
			cellStyles.append(f'<style:style style:name="ce{ident + 1}" style:family="table-cell" style:parent-style-name="Default" '
				f'style:data-style-name="N{ident}"/>')
			styleFor[key] = f"ce{ident + 1}"
		return styleFor[key]

	tables, columnStyles = [], {}
	for name, rows, header in sheets:
		width = max(len(row) for row in rows) if rows else 1
		cols = []
		for col in range(width):
			inches = _width(rows, col) * 0.19
			key = f"{inches:.2f}"
			if key not in columnStyles:
				columnStyles[key] = f"co{len(columnStyles) + 1}"
			cols.append(f'<table:table-column table:style-name="{columnStyles[key]}" table:default-cell-style-name="Default"/>')

		def row(cells, isHeader):
			made = []
			for text in cells:
				if text == "":
					made.append("<table:table-cell/>")
					continue
				number = None if isHeader else numberOf(text)
				if isHeader:
					made.append(f'<table:table-cell table:style-name="ce1" office:value-type="string"><text:p>{_odfText(text)}</text:p></table:table-cell>')
				elif number is not None:
					value = repr(float(number.value)) if isinstance(number.value, float) else str(number.value)
					if number.percent:
						kind = 'office:value-type="percentage"'
					elif number.symbol:
						kind = f'office:value-type="currency" office:currency="{CURRENCIES[number.symbol]}"'
					else:
						kind = 'office:value-type="float"'
					made.append(f'<table:table-cell table:style-name="{cellStyle(number)}" {kind} office:value="{value}">'
						f"<text:p>{_x(text)}</text:p></table:table-cell>")
				else:
					made.append(f'<table:table-cell office:value-type="string"><text:p>{_odfText(text)}</text:p></table:table-cell>')
			return f"<table:table-row>{''.join(made)}</table:table-row>"

		body = "".join(cols)
		if header and rows:
			body += f"<table:table-header-rows>{row(rows[0], True)}</table:table-header-rows>"
			body += "".join(row(cells, False) for cells in rows[1:])
		else:
			body += "".join(row(cells, False) for cells in rows)
		tables.append(f'<table:table table:name="{_x(name)}">{body}</table:table>')
	automatic = "".join(f'<style:style style:name="{ident}" style:family="table-column"><style:table-column-properties '
		f'style:column-width="{key}in"/></style:style>' for key, ident in columnStyles.items())
	automatic += "".join(dataStyles) + ('<style:style style:name="ce1" style:family="table-cell" style:parent-style-name="Default">'
		'<style:text-properties fo:font-weight="bold"/></style:style>') + "".join(cellStyles)
	content = (_XML + f'<office:document-content {_ODF_NS} office:version="{ODF_VERSION}">'
		f"<office:automatic-styles>{automatic}</office:automatic-styles><office:body><office:spreadsheet>"
		f"{''.join(tables)}</office:spreadsheet></office:body></office:document-content>")
	styles = (_XML + f'<office:document-styles {_ODF_NS} office:version="{ODF_VERSION}"><office:styles>'
		f'<style:default-style style:family="table-cell"><style:text-properties {_odfLanguage(lang)}/></style:default-style>'
		'<style:style style:name="Default" style:family="table-cell"/></office:styles></office:document-styles>')
	return Made(_odfPackage(".ods", content, styles, title, lang), said, [name for name, _rows, _header in sheets])


# A cell is quoted where it holds the comma, a quote or a line end, as every CSV does, and also a semicolon, a tab or a
# bar: a program that guesses the mark between cells (VisionClaw's own reader, text.sniff, and Excel in a country whose
# lists use semicolons) would otherwise take one of those for it. Found with the real Qwen4 35B A3B on 2026-12-16: an
# answer of one column, a line of which held "tools; use underscores", was read back as two cells.
_CSV_QUOTED = re.compile(r'[,";\t|\r\n]|^\s|\s$')


def _csvCell(text):
	text = str(text)
	return '"' + text.replace('"', '""') + '"' if _CSV_QUOTED.search(text) else text


def _csv(blocks, title):
	sheets, said = sheetsOf(blocks, title)
	out = io.StringIO()
	for index, (_name, rows, _header) in enumerate(sheets):
		if index:
			out.write("\r\n")
		width = max(len(row) for row in rows) if rows else 0
		for row in rows:
			out.write(",".join(_csvCell(cell) for cell in (row + [""] * width)[:width]) + "\r\n")
	if len(sheets) > 1:
		said = [line for line in said if "sheet" not in line]
		said.append(f"A CSV file holds one table: the {len(sheets)} tables are one after another, with an empty row between them.")
	elif said and "column A" in said[-1]:
		said[-1] = "It has no table, so each line is a row of the first column."
	else:
		said = [line.replace("a spreadsheet holds the table.", "a CSV file holds the table.") for line in said]
	return Made(out.getvalue().encode("utf-8-sig"), said, [])


# --- Slides ---

class Slide:
	"""One slide: its title, and either its blocks (headings deeper than the slides' own are bold lines) or a table."""

	__slots__ = ("title", "blocks", "table")

	def __init__(self, title, blocks=None, table=None):
		self.title = title
		self.blocks = blocks if blocks is not None else []
		self.table = table

	def __repr__(self):
		return f"Slide({self.title!r}, {len(self.blocks)} blocks{', a table' if self.table else ''})"


def slides(blocks, title):
	"""The slides of a presentation: one for each section of the headings that divide it (a document's title over its
	sections is the first slide's title, with what comes before the first section), a table on a slide of its own after
	its section's, titled with the section and "table". Every title is said once: a second one gets its number."""
	headings = [block for block in blocks if block.kind == model.HEADING]
	split = 0
	if headings:
		top = min(block.level for block in headings)
		tops = [block for block in headings if block.level == top]
		split = top
		if len(tops) == 1 and blocks and blocks[0] is tops[0] and any(block.level == top + 1 for block in headings):
			split = top + 1
	found = []

	def section(name, content, tables):
		# A section's slide, then each of its tables on a slide of its own; a section that is only a table is that slide.
		if content or not tables:
			found.append(Slide(name, content))
			for at, rows in enumerate(tables):
				found.append(Slide(f"{name}, table" + (f" {at + 1}" if at else ""), table=rows))
		else:
			for at, rows in enumerate(tables):
				found.append(Slide(name if not at else f"{name}, table {at + 1}", table=rows))

	before = [title or "Slide", [], []]
	current = before
	for block in blocks:
		if block.kind == model.HEADING and split and block.level <= split:
			if current is not before or current[1] or current[2]:
				section(*current)
			current = [block.text, [], []]
		elif block.kind == model.TABLE:
			current[2].append(block.rows)
		else:
			current[1].append(block)
	if current is not before or current[1] or current[2]:
		section(*current)
	seen = {}
	for slide in found:
		key = slide.title.lower()
		seen[key] = seen.get(key, 0) + 1
		if seen[key] > 1:
			slide.title = f"{slide.title} ({seen[key]})"
	return found or [Slide(title or "Slide")]


_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PNS = f'xmlns:a="{_A}" xmlns:r="{RELS}" xmlns:p="{_P}"'
_SLIDE_W, _SLIDE_H = 12192000, 6858000
_LEFT, _WIDE = 838200, 10515600
_TITLE_Y, _TITLE_H = 365125, 1325563
_BODY_Y, _BODY_H = 1825625, 4351338
_ROW_H = 370840
# PowerPoint's own table style "Medium Style 2 - Accent 1", its default, by its id.
_TABLE_STYLE = "{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"


def _aRuns(text, lang, bold=False, mono=False):
	props = f'<a:rPr lang="{language(lang)}" dirty="0"' + (' b="1"' if bold else "") + (
		'><a:latin typeface="Consolas"/></a:rPr>' if mono else "/>")
	parts = []
	for at, line in enumerate(text.split("\n")):
		if at:
			parts.append("<a:br/>")
		if line:
			parts.append(f"<a:r>{props}<a:t>{_x(line)}</a:t></a:r>")
	return "".join(parts) or f'<a:endParaRPr lang="{language(lang)}" dirty="0"/>'


def _bodyParagraphs(blocks, lang):
	"""A slide's text: items at their levels with their bullets or numbers, other lines without one."""
	out = []
	for part in _runs(blocks):
		if isinstance(part, tuple):
			kinds = _levels(part[1])
			for item in part[1]:
				level = item.level - 1
				numbered, start = kinds.get(item.level, (False, 1))
				margin = 228600 + 457200 * level
				bullet = ('<a:buFont typeface="+mj-lt"/><a:buAutoNum type="arabicPeriod"' + (f' startAt="{start}"' if start != 1 else "") + "/>"
					if numbered else f'<a:buFont typeface="Arial"/><a:buChar char="{_BULLETS[level % 3]}"/>')
				out.append(f'<a:p><a:pPr marL="{margin}" lvl="{level}" indent="-228600">{bullet}</a:pPr>{_aRuns(item.text, lang)}</a:p>')
			continue
		block = part
		plain = '<a:pPr marL="0" indent="0"><a:buNone/></a:pPr>'
		if block.kind == model.CODE:
			out.extend(f"<a:p>{plain}{_aRuns(line, lang, mono=True)}</a:p>" for line in block.text.split("\n"))
		else:
			out.append(f"<a:p>{plain}{_aRuns(block.text, lang, bold=block.kind == model.HEADING)}</a:p>")
	return "".join(out) or f'<a:p><a:endParaRPr lang="{language(lang)}" dirty="0"/></a:p>'


def _spTree(shapes):
	return ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm>'
		'<a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
		f"{shapes}</p:spTree>")


def _placeholder(ident, name, ph, y, height, body):
	return (f'<p:sp><p:nvSpPr><p:cNvPr id="{ident}" name="{name}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
		f'<p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="{_LEFT}" y="{y}"/><a:ext cx="{_WIDE}" cy="{height}"/></a:xfrm>'
		f"</p:spPr><p:txBody><a:bodyPr><a:normAutofit/></a:bodyPr><a:lstStyle/>{body}</p:txBody></p:sp>")


def _slideXml(slide, lang):
	shapes = _placeholder(2, "Title 1", '<p:ph type="title"/>', _TITLE_Y, _TITLE_H, f"<a:p>{_aRuns(slide.title, lang)}</a:p>")
	if slide.table:
		rows = slide.table
		columns = len(rows[0])
		each = _WIDE // max(1, columns)
		grid = "".join(f'<a:gridCol w="{each}"/>' for _column in range(columns))
		trs = "".join(f'<a:tr h="{_ROW_H}">' + "".join(
			f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p>{_aRuns(cell, lang, bold=at == 0)}</a:p></a:txBody><a:tcPr/></a:tc>'
			for cell in row) + "</a:tr>" for at, row in enumerate(rows))
		shapes += (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="3" name="Table 2"/><p:cNvGraphicFramePr>'
			'<a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
			f'<p:xfrm><a:off x="{_LEFT}" y="{_BODY_Y}"/><a:ext cx="{_WIDE}" cy="{_ROW_H * len(rows)}"/></p:xfrm><a:graphic>'
			'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="1" bandRow="1">'
			f"<a:tableStyleId>{_TABLE_STYLE}</a:tableStyleId></a:tblPr><a:tblGrid>{grid}</a:tblGrid>{trs}</a:tbl></a:graphicData>"
			"</a:graphic></p:graphicFrame>")
	elif slide.blocks:
		shapes += _placeholder(3, "Content Placeholder 2", '<p:ph idx="1"/>', _BODY_Y, _BODY_H, _bodyParagraphs(slide.blocks, lang))
	return (DECL + f"<p:sld {_PNS}><p:cSld>{_spTree(shapes)}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>")


def _theme():
	# The theme of Microsoft Learn's sample ("Office Theme"), with three plain fills, lines, effects and backgrounds, as
	# DrawingML asks for at least three of each.
	colors = (("dk1", '<a:sysClr val="windowText" lastClr="000000"/>'), ("lt1", '<a:sysClr val="window" lastClr="FFFFFF"/>'),
		("dk2", '<a:srgbClr val="1F497D"/>'), ("lt2", '<a:srgbClr val="EEECE1"/>'), ("accent1", '<a:srgbClr val="4F81BD"/>'),
		("accent2", '<a:srgbClr val="C0504D"/>'), ("accent3", '<a:srgbClr val="9BBB59"/>'), ("accent4", '<a:srgbClr val="8064A2"/>'),
		("accent5", '<a:srgbClr val="4BACC6"/>'), ("accent6", '<a:srgbClr val="F79646"/>'), ("hlink", '<a:srgbClr val="0000FF"/>'),
		("folHlink", '<a:srgbClr val="800080"/>'))
	scheme = "".join(f"<a:{name}>{value}</a:{name}>" for name, value in colors)
	fonts = '<a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/>'
	fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
	line = '<a:ln w="9525" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln>'
	return (DECL + f'<a:theme xmlns:a="{_A}" name="Office Theme"><a:themeElements><a:clrScheme name="Office">{scheme}</a:clrScheme>'
		f'<a:fontScheme name="Office"><a:majorFont>{fonts}</a:majorFont><a:minorFont>{fonts}</a:minorFont></a:fontScheme>'
		f'<a:fmtScheme name="Office"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{line * 3}</a:lnStyleLst>'
		f'<a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst>'
		f"<a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements><a:objectDefaults/>"
		"<a:extraClrSchemeLst/></a:theme>")


def _master(lang):
	font = '<a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/><a:cs typeface="+mn-cs"/>'
	levels = "".join(
		f'<a:lvl{level}pPr marL="{228600 + 457200 * (level - 1)}" indent="-228600"><a:spcBef><a:spcPts val="1000"/></a:spcBef>'
		f'<a:buFont typeface="Arial"/><a:buChar char="{_BULLETS[(level - 1) % 3]}"/><a:defRPr sz="{max(1600, 2800 - 200 * level)}">'
		f'<a:solidFill><a:schemeClr val="tx1"/></a:solidFill>{font}</a:defRPr></a:lvl{level}pPr>' for level in range(1, 10))
	shapes = (_placeholder(2, "Title Placeholder 1", '<p:ph type="title"/>', _TITLE_Y, _TITLE_H, '<a:p><a:endParaRPr lang="en-US"/></a:p>')
		+ _placeholder(3, "Text Placeholder 2", '<p:ph type="body" idx="1"/>', _BODY_Y, _BODY_H, '<a:p><a:endParaRPr lang="en-US"/></a:p>'))
	return (DECL + f'<p:sldMaster {_PNS}><p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>'
		f"{_spTree(shapes)}</p:cSld>"
		'<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
		'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
		'<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles>'
		'<p:titleStyle><a:lvl1pPr algn="l"><a:defRPr sz="4000" kern="1200"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill>'
		'<a:latin typeface="+mj-lt"/><a:ea typeface="+mj-ea"/><a:cs typeface="+mj-cs"/></a:defRPr></a:lvl1pPr></p:titleStyle>'
		f"<p:bodyStyle>{levels}</p:bodyStyle>"
		f'<p:otherStyle><a:defPPr><a:defRPr lang="{language(lang)}"/></a:defPPr></p:otherStyle></p:txStyles></p:sldMaster>')


def _layout():
	shapes = (_placeholder(2, "Title 1", '<p:ph type="title"/>', _TITLE_Y, _TITLE_H, '<a:p><a:endParaRPr lang="en-US"/></a:p>')
		+ _placeholder(3, "Content Placeholder 2", '<p:ph idx="1"/>', _BODY_Y, _BODY_H, '<a:p><a:endParaRPr lang="en-US"/></a:p>'))
	return (DECL + f'<p:sldLayout {_PNS} type="obj" preserve="1"><p:cSld name="Title and Content">{_spTree(shapes)}</p:cSld>'
		"<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>")


def _pptx(blocks, title, lang):
	plan = slides(blocks, title)
	count = len(plan)
	pres = "application/vnd.openxmlformats-officedocument.presentationml"
	overrides = [("/ppt/presentation.xml", f"{pres}.presentation.main+xml"),
		("/ppt/slideMasters/slideMaster1.xml", f"{pres}.slideMaster+xml"),
		("/ppt/slideLayouts/slideLayout1.xml", f"{pres}.slideLayout+xml"),
		("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
		("/ppt/presProps.xml", f"{pres}.presProps+xml"), ("/ppt/viewProps.xml", f"{pres}.viewProps+xml"),
		("/ppt/tableStyles.xml", f"{pres}.tableStyles+xml")]
	overrides += [(f"/ppt/slides/slide{index + 1}.xml", f"{pres}.slide+xml") for index in range(count)]
	overrides += [("/docProps/core.xml", _CORE_TYPE), ("/docProps/app.xml", _APP_TYPE)]
	slideIds = "".join(f'<p:sldId id="{256 + index}" r:id="rId{index + 2}"/>' for index in range(count))
	presentation = (DECL + f'<p:presentation {_PNS} saveSubsetFonts="1"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
		f'</p:sldMasterIdLst><p:sldIdLst>{slideIds}</p:sldIdLst><p:sldSz cx="{_SLIDE_W}" cy="{_SLIDE_H}"/>'
		'<p:notesSz cx="6858000" cy="9144000"/>'
		f'<p:defaultTextStyle><a:defPPr><a:defRPr lang="{language(lang)}"/></a:defPPr></p:defaultTextStyle></p:presentation>')
	presentationRels = [("rId1", f"{RELS}/slideMaster", "slideMasters/slideMaster1.xml")]
	presentationRels += [(f"rId{index + 2}", f"{RELS}/slide", f"slides/slide{index + 1}.xml") for index in range(count)]
	presentationRels += [(f"rId{count + 2}", f"{RELS}/presProps", "presProps.xml"),
		(f"rId{count + 3}", f"{RELS}/viewProps", "viewProps.xml"), (f"rId{count + 4}", f"{RELS}/theme", "theme/theme1.xml"),
		(f"rId{count + 5}", f"{RELS}/tableStyles", "tableStyles.xml")]
	parts = {"[Content_Types].xml": _types(overrides),
		"_rels/.rels": _rels((("rId1", f"{RELS}/officeDocument", "ppt/presentation.xml"),) + _PACKAGE_RELS),
		"ppt/presentation.xml": presentation, "ppt/_rels/presentation.xml.rels": _rels(presentationRels),
		"ppt/slideMasters/slideMaster1.xml": _master(lang),
		"ppt/slideMasters/_rels/slideMaster1.xml.rels": _rels([
			("rId1", f"{RELS}/slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", f"{RELS}/theme", "../theme/theme1.xml")]),
		"ppt/slideLayouts/slideLayout1.xml": _layout(),
		"ppt/slideLayouts/_rels/slideLayout1.xml.rels": _rels([("rId1", f"{RELS}/slideMaster", "../slideMasters/slideMaster1.xml")]),
		"ppt/theme/theme1.xml": _theme(),
		"ppt/presProps.xml": DECL + f"<p:presentationPr {_PNS}/>",
		"ppt/viewProps.xml": (DECL + f'<p:viewPr {_PNS}><p:normalViewPr><p:restoredLeft sz="15620"/><p:restoredTop sz="94660"/>'
			'</p:normalViewPr><p:gridSpacing cx="76200" cy="76200"/></p:viewPr>'),
		"ppt/tableStyles.xml": DECL + f'<a:tblStyleLst xmlns:a="{_A}" def="{_TABLE_STYLE}"/>'}
	for index, slide in enumerate(plan):
		parts[f"ppt/slides/slide{index + 1}.xml"] = _slideXml(slide, lang)
		parts[f"ppt/slides/_rels/slide{index + 1}.xml.rels"] = _rels([("rId1", f"{RELS}/slideLayout", "../slideLayouts/slideLayout1.xml")])
	parts["docProps/core.xml"] = _core(title, lang)
	parts["docProps/app.xml"] = _app()
	return Made(_zip(parts), slides=count)


# Where a slide's title and its text are, on a slide of 28 by 15.75 centimetres (16:9).
_ODP_TITLE = 'svg:x="1.4cm" svg:y="0.6cm" svg:width="25.2cm" svg:height="2.6cm"'
_ODP_BODY = 'svg:x="1.4cm" svg:y="3.6cm" svg:width="25.2cm" svg:height="11cm"'


def _odp(blocks, title, lang):
	"""A LibreOffice Impress presentation. Each slide follows a page layout of the master, as LibreOffice's own files do:
	a title and an outline (AL1T1), or a title only for a slide with a table (AL2T19); its title is the title placeholder
	(presentation:class="title", with the master's presentation style), so that Impress, and PowerPoint after LibreOffice
	exports it, know it as the slide's title. Read from the files LibreOffice 26.8.3 on the owner's computer writes, on
	2026-12-16: a frame of that class on a page without a layout was exported as a plain text box."""
	plan = slides(blocks, title)
	automatic, pages, lists = ['<style:style style:name="dp1" style:family="drawing-page"/>'], [], 0
	for number, slide in enumerate(plan, 1):
		frames = (f'<draw:frame draw:name="Title {number}" presentation:style-name="Default-title" draw:layer="layout" '
			f'{_ODP_TITLE} presentation:class="title"><draw:text-box><text:p>{_odfText(slide.title)}</text:p></draw:text-box>'
			"</draw:frame>")
		layout = "AL2T19"
		if slide.table:
			rows = slide.table
			cells = lambda row: "".join(f'<table:table-cell office:value-type="string"><text:p>{_odfText(cell)}</text:p></table:table-cell>' for cell in row)
			frames += (f'<draw:frame draw:name="Table {number}" draw:layer="layout" svg:x="1.4cm" svg:y="3.6cm" svg:width="25.2cm" '
				f'svg:height="{0.9 * len(rows):.1f}cm"><table:table table:use-first-row-styles="true">'
				f'<table:table-column table:number-columns-repeated="{len(rows[0])}"/>'
				+ "".join(f"<table:table-row>{cells(row)}</table:table-row>" for row in rows) + "</table:table></draw:frame>")
		elif slide.blocks:
			layout = "AL1T1"
			inside = []
			for part in _runs(slide.blocks):
				if isinstance(part, tuple):
					lists += 1
					automatic.append(_odfListStyle(f"L{lists}", part[1]))
					inside.append(_odfList(f"L{lists}", part[1]))
				elif part.kind == model.CODE:
					inside.extend(f"<text:p>{_odfText(line)}</text:p>" for line in part.text.split("\n"))
				else:
					inside.append(f"<text:p>{_odfText(part.text)}</text:p>")
			frames += (f'<draw:frame draw:name="Content {number}" presentation:style-name="Default-outline1" draw:layer="layout" '
				f'{_ODP_BODY} presentation:class="outline"><draw:text-box>{"".join(inside)}</draw:text-box></draw:frame>')
		pages.append(f'<draw:page draw:name="{_x(slide.title)}" draw:style-name="dp1" draw:master-page-name="Default" '
			f'presentation:presentation-page-layout-name="{layout}">{frames}</draw:page>')
	content = (_XML + f'<office:document-content {_ODF_NS} office:version="{ODF_VERSION}">'
		f"<office:automatic-styles>{''.join(automatic)}</office:automatic-styles><office:body><office:presentation>"
		f"{''.join(pages)}</office:presentation></office:body></office:document-content>")
	layers = "".join(f'<draw:layer draw:name="{name}"/>' for name in ("layout", "background", "backgroundobjects", "controls", "measurelines"))
	styles = (_XML + f'<office:document-styles {_ODF_NS} office:version="{ODF_VERSION}"><office:styles>'
		f'<style:default-style style:family="graphic"><style:text-properties {_odfLanguage(lang)}/></style:default-style>'
		'<style:style style:name="Default-title" style:family="presentation"><style:graphic-properties draw:stroke="none" '
		'draw:fill="none" draw:textarea-vertical-align="middle"/><style:text-properties fo:font-size="36pt"/></style:style>'
		'<style:style style:name="Default-outline1" style:family="presentation"><style:graphic-properties draw:stroke="none" '
		'draw:fill="none"/><style:text-properties fo:font-size="24pt"/></style:style>'
		f'<style:presentation-page-layout style:name="AL1T1"><presentation:placeholder presentation:object="title" {_ODP_TITLE}/>'
		f'<presentation:placeholder presentation:object="outline" {_ODP_BODY}/></style:presentation-page-layout>'
		f'<style:presentation-page-layout style:name="AL2T19"><presentation:placeholder presentation:object="title" {_ODP_TITLE}/>'
		"</style:presentation-page-layout></office:styles>"
		'<office:automatic-styles><style:page-layout style:name="PM1"><style:page-layout-properties '
		'fo:margin-top="0cm" fo:margin-bottom="0cm" fo:margin-left="0cm" fo:margin-right="0cm" fo:page-width="28cm" '
		'fo:page-height="15.75cm" style:print-orientation="landscape"/></style:page-layout>'
		'<style:style style:name="Mdp1" style:family="drawing-page"/></office:automatic-styles><office:master-styles>'
		f"<draw:layer-set>{layers}</draw:layer-set>"
		'<style:master-page style:name="Default" style:page-layout-name="PM1" draw:style-name="Mdp1">'
		f'<draw:frame presentation:style-name="Default-title" draw:layer="backgroundobjects" {_ODP_TITLE} '
		'presentation:class="title" presentation:placeholder="true"><draw:text-box/></draw:frame>'
		f'<draw:frame presentation:style-name="Default-outline1" draw:layer="backgroundobjects" {_ODP_BODY} '
		'presentation:class="outline" presentation:placeholder="true"><draw:text-box/></draw:frame>'
		"</style:master-page></office:master-styles></office:document-styles>")
	return Made(_odfPackage(".odp", content, styles, title, lang), slides=len(plan))


# --- Making a file ---

def build(ending, blocks, title="", language="en-US"):
	"""The file of the kind ending as a Made, from blocks (as fromMarkdown gives them, made whole here again). title: the
	document's title. Raises NothingToWrite where there is nothing, and ValueError for a kind VisionClaw does not make."""
	if ending not in SAID:
		raise ValueError(f"VisionClaw does not make files of the kind {ending}.")
	blocks = tidy(blocks)
	if not blocks:
		raise NothingToWrite("There is nothing to write.")
	title = _words(title) or titleOf(blocks, "Untitled")
	lang = language
	if ending == ".txt":
		return Made(_txt(blocks, title))
	if ending == ".md":
		return Made(_md(blocks, title))
	if ending == ".html":
		return Made(_html(blocks, title, lang))
	if ending == ".docx":
		return Made(_docx(blocks, title, lang))
	if ending == ".odt":
		return Made(_odt(blocks, title, lang))
	if ending == ".xlsx":
		return _xlsx(blocks, title, lang)
	if ending == ".ods":
		return _ods(blocks, title, lang)
	if ending == ".csv":
		return _csv(blocks, title)
	if ending == ".pptx":
		return _pptx(blocks, title, lang)
	return _odp(blocks, title, lang)


# --- Names and places: never over a file that is there ---

_BAD = re.compile(r'[<>:"/\\|?*]')
_RESERVED = {"con", "prn", "aux", "nul"} | {f"com{n}" for n in range(1, 10)} | {f"lpt{n}" for n in range(1, 10)}


def cleanName(name):
	"""A file's name Windows takes, without its ending: the characters Windows does not take left out, at most NAME_CHARS
	characters, no dot or space at its end, and a name Windows keeps for itself made another. "" where nothing is left."""
	name = " ".join(_BAD.sub(" ", clean(name)).split())
	name = name[:NAME_CHARS].rstrip(" .")
	name = name.lstrip(" ")
	if not name.strip("."):
		return ""
	if name.split(".")[0].strip().lower() in _RESERVED:
		name = f"{name} file"
	return name


def freePath(folder, name, ending, exists=os.path.exists):
	"""The path of a new file in folder that is not there: name and ending, else with " (2)", " (3)" and so on added."""
	path = os.path.join(folder, name + ending)
	number = 1
	while exists(path):
		number += 1
		path = os.path.join(folder, f"{name} ({number}){ending}")
		if number > 9999:
			raise FileExistsError(f"There are too many files called {name} in that folder.")
	return path


def _writeAll(handle, data):
	handle.write(data)


def save(path, data):
	"""Write a new file, never over one that is there: the file is made only where nothing of that name is (the "x" mode
	of Windows' own CreateFile with CREATE_NEW, through Python's open). Raises FileExistsError where one is there, OSError
	where it cannot be written; a file that was begun and not finished is taken away again."""
	handle = open(path, "xb")
	try:
		_writeAll(handle, data)
		handle.flush()
		os.fsync(handle.fileno())
	except BaseException:
		handle.close()
		try:
			os.remove(path)
		except OSError:
			pass
		raise
	handle.close()
	return path


# --- Read back the same ---

def _flat(rows):
	"""A table's rows as they are compared: empty rows gone, empty cells at a row's end gone."""
	found = []
	for row in rows or ():
		cells = [" ".join(str(cell or "").split()) for cell in row]
		while cells and not cells[-1]:
			cells.pop()
		if cells:
			found.append(tuple(cells))
	return tuple(found)


def _entries(items, mergeText=True):
	"""Entries with the text of following text entries joined, so that a code block written as lines, or a paragraph
	broken in two, compares as the same words."""
	found = []
	for entry in items:
		if mergeText and entry[0] == "text" and found and found[-1][0] == "text":
			found[-1] = ("text", (found[-1][1] + " " + entry[1]).strip())
		else:
			found.append(entry)
	return [entry for entry in found if entry[0] != "text" or entry[1]]


def expected(ending, blocks, title=""):
	"""What a file of the kind ending made of blocks must read back as, in the entries compare holds it against."""
	blocks = tidy(blocks)
	title = _words(title) or titleOf(blocks, "Untitled")
	if ending in SHEETS:
		sheets, _said = sheetsOf(blocks, title)
		if ending == ".csv":
			rows = []
			for _name, sheetRows, _header in sheets:
				rows.extend(sheetRows)
			return [("table", _flat(rows))]
		return [("table", _flat(sheetRows)) for _name, sheetRows, _header in sheets]
	if ending in SLIDES:
		found = []
		for slide in slides(blocks, title):
			found.append(("title", _words(slide.title)))
			if slide.table:
				found.append(("table", _flat(slide.table)))
			for block in slide.blocks:
				found.append(("text", _words(block.text)))
		return _entries(found)
	if ending == ".txt":
		# A text file has its marks as words: a list's "-" and "1.", which its reader keeps.
		words = []
		for part in _runs(blocks):
			if isinstance(part, tuple):
				for item, number in zip(part[1], _numbered(part[1])):
					words.append((f"{number}. " if number is not None else "- ") + item.text)
			elif part.kind == model.TABLE:
				words.extend(" ".join(row) for row in part.rows)
			else:
				words.append(part.text)
		return _entries([("text", _words(" ".join(words)))])
	found = []
	for block in blocks:
		if block.kind == model.HEADING:
			found.append(("heading", block.level, _words(block.text)))
		elif block.kind == model.ITEM:
			found.append(("item", block.level, bool(block.get("marker")), _words(block.text)))
		elif block.kind == model.TABLE:
			found.append(("table", _flat(block.rows)))
		else:
			found.append(("text", _words(block.text)))
	return _entries(found)


def got(ending, doc):
	"""What a file read by Phase 2a's readers holds, in the same entries."""
	blocks = list(doc.blocks)
	if ending in SHEETS:
		return [("table", _flat(block.rows)) for block in blocks if block.kind == model.TABLE]
	if ending in SLIDES:
		found = []
		for block in blocks:
			if block.kind == model.HEADING and block.get("role") == "title":
				found.append(("title", _words(block.text)))
			elif block.kind == model.TABLE:
				found.append(("table", _flat(block.rows)))
			elif block.kind in (model.ITEM, model.PARAGRAPH, model.HEADING, model.CODE, model.MATH):
				found.append(("text", _words(block.text)))
		return _entries(found)
	if ending == ".txt":
		return _entries([("text", _words(" ".join(block.text for block in blocks if block.text)))])
	found = []
	for block in blocks:
		if block.kind == model.HEADING:
			found.append(("heading", block.level, _words(block.text)))
		elif block.kind == model.ITEM:
			found.append(("item", block.level, block.get("marker") is not None, _words(block.text)))
		elif block.kind == model.TABLE:
			found.append(("table", _flat(block.rows)))
		elif block.kind in (model.PARAGRAPH, model.CODE, model.MATH):
			found.append(("text", _words(block.text)))
	return _entries(found)


def _said(entry):
	kind = entry[0]
	if kind == "heading":
		return f'the heading "{entry[2]}" at level {entry[1]}'
	if kind == "item":
		return f'the {"numbered" if entry[2] else "bulleted"} item "{entry[3]}" at level {entry[1]}'
	if kind == "title":
		return f'the slide title "{entry[1]}"'
	if kind == "table":
		rows = entry[1]
		return f"a table of {len(rows)} rows" + (f' starting "{", ".join(rows[0])}"' if rows else "")
	text = entry[1]
	return f'the text "{text if len(text) < 80 else text[:77] + "..."}"'


def compare(ending, blocks, doc, title=""):
	"""How a file read back differs from what was meant to be in it, in sentences; [] where it reads back the same: its
	headings and their levels, its lists' items, levels and whether they are numbered, its tables row by row, and its
	words in their order (for slides: the titles, the words and the tables; for a spreadsheet: its tables; for a text
	file: its words). title: the title written into the file, held against the one it reads back with where the kind
	keeps one."""
	meant, found = expected(ending, blocks, title), got(ending, doc)
	differences = []
	if meant != found:
		matcher = difflib.SequenceMatcher(None, meant, found, autojunk=False)
		for tag, first, last, otherFirst, otherLast in matcher.get_opcodes():
			if tag == "equal":
				continue
			if tag in ("replace", "delete"):
				for entry in meant[first:last]:
					differences.append(f"It does not have {_said(entry)}.")
			if tag in ("replace", "insert"):
				for entry in found[otherFirst:otherLast]:
					differences.append(f"It has {_said(entry)}, which was not meant.")
	if title and ending not in (".txt", ".md", ".csv") and _words(doc.title) != (_words(title) or doc.title):
		differences.append(f'Its title is "{_words(doc.title)}", not "{_words(title)}".')
	return differences
