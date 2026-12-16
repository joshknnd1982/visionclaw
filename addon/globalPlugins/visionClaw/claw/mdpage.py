# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an answer's Markdown as a web page, to be read in NVDA's browse mode with its headings, lists and tables
# (the VisionClaw chat's Control+B, "Read answer as a page"; docs/PLAN-chatbot.md, Phase 1, item 6). A small converter of
# VisionClaw's own: every piece of text is escaped first, and only headings, lists, tables, blocks of code, code in a
# line, bold, italic and math are written as HTML; nothing a model wrote can become a script, a link, a picture or a
# form. A link is written as its words and its address, as text. Math is kept as the LaTeX the model wrote, marked as
# math in words; speaking it is Phase 3 of the plan. NVDA's browseableMessage cleans the page again where it can (nh3,
# NVDA 2025 and later). No NVDA imports.

import html
import re

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^\s*(#{1,6})\s+(.*?)\s*#*\s*$")
_BULLET = re.compile(r"^(\s*)(?:[-*+]|•)\s+(.*)$")
_NUMBERED = re.compile(r"^(\s*)(\d{1,9})[.)]\s+(.*)$")
_QUOTE = re.compile(r"^\s*>\s?(.*)$")
_RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_DISPLAY_MATH = re.compile(r"^\s*(\$\$|\\\[)\s*$")


def _escape(text):
	return html.escape(str(text or ""), quote=True)


# Inline marks, in the order they are read. Code and math first: what is inside them is not read for other marks.
_INLINE = re.compile(
	r"(?P<code>`+)(?P<codeText>.+?)(?P=code)"
	r"|\$\$(?P<math2>.+?)\$\$"
	r"|\\\((?P<math3>.+?)\\\)"
	r"|\\\[(?P<math4>.+?)\\\]"
	r"|(?<![\w$])\$(?P<math>[^$\s][^$]*?)\$(?![\w$])"
	r"|\[(?P<linkText>[^\]]+)\]\((?P<link>[^)\s]+)\)"
	r"|(?P<strong>\*\*|__)(?P<strongText>.+?)(?P=strong)"
	r"|(?<![\w*])(?P<em>\*|_)(?P<emText>[^\s*_](?:.*?[^\s*_])?)(?P=em)(?![\w*])")


def inline(text):
	"""One line's text as HTML: everything escaped, with bold, italic, code and math marked."""
	out, at = [], 0
	text = str(text or "")
	for found in _INLINE.finditer(text):
		out.append(_escape(text[at:found.start()]))
		at = found.end()
		if found.group("code"):
			out.append(f"<code>{_escape(found.group('codeText'))}</code>")
		elif found.group("math2") or found.group("math3") or found.group("math4") or found.group("math"):
			value = found.group("math2") or found.group("math3") or found.group("math4") or found.group("math")
			out.append(_math(value))
		elif found.group("linkText"):
			out.append(f"{inline(found.group('linkText'))} ({_escape(found.group('link'))})")
		elif found.group("strong"):
			out.append(f"<strong>{inline(found.group('strongText'))}</strong>")
		elif found.group("em"):
			out.append(f"<em>{inline(found.group('emText'))}</em>")
	out.append(_escape(text[at:]))
	return "".join(out)


def _math(latex):
	return f"<span>math: <code>{_escape(latex.strip())}</code></span>"


def _cells(line):
	line = line.strip()
	if line.startswith("|"):
		line = line[1:]
	if line.endswith("|"):
		line = line[:-1]
	return [cell.strip() for cell in re.split(r"(?<!\\)\|", line)]


def page(markdown):
	"""The Markdown of an answer as an HTML fragment for NVDA's browseableMessage."""
	lines = str(markdown or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
	out = []
	index = 0
	paragraph = []

	def flush():
		if paragraph:
			out.append("<p>" + "<br>".join(inline(line) for line in paragraph) + "</p>")
			paragraph.clear()

	while index < len(lines):
		line = lines[index]
		if _FENCE.match(line):
			flush()
			fence = _FENCE.match(line).group(1)
			code = []
			index += 1
			while index < len(lines) and not lines[index].strip().startswith(fence):
				code.append(lines[index])
				index += 1
			out.append(f"<pre><code>{_escape(chr(10).join(code))}</code></pre>")
			index += 1
			continue
		if _DISPLAY_MATH.match(line):
			flush()
			end = "$$" if line.strip() == "$$" else "\\]"
			math = []
			index += 1
			while index < len(lines) and lines[index].strip() != end:
				math.append(lines[index])
				index += 1
			out.append(f"<p>{_math(chr(10).join(math))}</p>")
			index += 1
			continue
		if not line.strip():
			flush()
			index += 1
			continue
		heading = _HEADING.match(line)
		if heading:
			flush()
			level = len(heading.group(1))
			out.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
			index += 1
			continue
		if _RULE.match(line):
			flush()
			out.append("<hr>")
			index += 1
			continue
		if line.strip().startswith("|") and index + 1 < len(lines) and _TABLE_RULE.match(lines[index + 1]):
			flush()
			head = _cells(line)
			rows = []
			index += 2
			while index < len(lines) and lines[index].strip().startswith("|"):
				rows.append(_cells(lines[index]))
				index += 1
			out.append("<table><thead><tr>" + "".join(f"<th>{inline(cell)}</th>" for cell in head) + "</tr></thead><tbody>"
				+ "".join("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>" for row in rows)
				+ "</tbody></table>")
			continue
		bullet, numbered = _BULLET.match(line), _NUMBERED.match(line)
		if bullet or numbered:
			flush()
			tag = "ul" if bullet else "ol"
			pattern = _BULLET if bullet else _NUMBERED
			items = []
			start = numbered.group(2) if numbered else None
			while index < len(lines):
				found = pattern.match(lines[index])
				if not found:
					break
				items.append(found.group(found.lastindex))
				index += 1
			first = f' start="{int(start)}"' if start and int(start) != 1 else ""
			out.append(f"<{tag}{first}>" + "".join(f"<li>{inline(item)}</li>" for item in items) + f"</{tag}>")
			continue
		quote = _QUOTE.match(line)
		if quote:
			flush()
			quoted = []
			while index < len(lines) and _QUOTE.match(lines[index]):
				quoted.append(_QUOTE.match(lines[index]).group(1))
				index += 1
			out.append("<blockquote>" + "<br>".join(inline(text) for text in quoted) + "</blockquote>")
			continue
		paragraph.append(line.strip())
		index += 1
	flush()
	return "\n".join(out)
