# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Writes the help page that NVDA opens for VisionClaw (addon/doc/en/readme.html) from README.md.

Usage:
  python tools/write_help_html.py            writes the page
  python tools/write_help_html.py --check    only says whether the page is what README.md gives; exit code 1 if not

README.md is the one document: the repository's front page and, as a page, the add-on's help. The page has the same
parts in the same order, so that what NVDA opens for the add-on and what is read on GitHub never differ. Only the
Markdown that README.md uses is understood: headings of level 1 to 4, paragraphs, bullet and numbered lists (also
nested), tables with a header row, fenced code, comments, `code`, **bold**, *italic* and [text](address).

The part on what is new is written by tools/write_help.py from the changelog; here it is put into the page as that
tool writes it, between the same markers, so that the two tools agree.
"""
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import write_help  # noqa: E402

README = write_help.README
PAGE = write_help.HTML
TOP = '<!DOCTYPE html>\n<html lang="en">\n<head><meta charset="utf-8"><title>VisionClaw</title></head>\n<body>\n'
BOTTOM = "</body>\n</html>\n"
_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")
_HEADING = re.compile(r"^(#{1,4})\s+(.*?)\s*#*\s*$")
_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def slug(title, used):
	"""The anchor of a heading; a heading with the same words as an earlier one gets -1, -2."""
	text = write_help.slug(title)
	count = used.get(text, 0)
	used[text] = count + 1
	return text if not count else f"{text}-{count}"


def inline(text):
	"""One line of Markdown as HTML: code, links, bold and italic; everything else is text."""
	parts = re.split(r"(`[^`]*`)", text)
	result = []
	for index, part in enumerate(parts):
		if index % 2:
			result.append("<code>" + html.escape(part[1:-1], quote=False) + "</code>")
			continue
		part = html.escape(part, quote=False)
		part = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', part)
		part = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", part)
		part = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", part)
		result.append(part)
	return "".join(result)


def _cells(line):
	line = line.strip()
	if line.startswith("|"):
		line = line[1:]
	if line.endswith("|") and not line.endswith("\\|"):
		line = line[:-1]
	return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


def _table(lines):
	head = _cells(lines[0])
	out = ["<table>", "<thead>", "<tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>", "</thead>", "<tbody>"]
	for line in lines[2:]:
		cells = _cells(line)
		cells += [""] * (len(head) - len(cells))
		out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells[:len(head)]) + "</tr>")
	out += ["</tbody>", "</table>"]
	return "\n".join(out)


def _list(lines, index, indent):
	"""The list whose items begin at column indent; returns its HTML and the index of the first line after it."""
	ordered = bool(re.match(r"\d+\.", _ITEM.match(lines[index]).group(2)))
	tag = "ol" if ordered else "ul"
	out = [f"<{tag}>"]
	while index < len(lines):
		match = _ITEM.match(lines[index])
		if not match or len(match.group(1)) != indent:
			break
		words = [match.group(3)]
		index += 1
		nested = ""
		while index < len(lines):
			line = lines[index]
			if not line.strip():
				break
			inner = _ITEM.match(line)
			if inner and len(inner.group(1)) > indent:
				nested, index = _list(lines, index, len(inner.group(1)))
				break
			if inner and len(inner.group(1)) <= indent:
				break
			if len(line) - len(line.lstrip()) > indent:
				words.append(line.strip())
				index += 1
				continue
			break
		out.append("<li>" + inline("\n".join(words)) + ("\n" + nested if nested else "") + "</li>")
		if index < len(lines) and not lines[index].strip():
			following = index
			while following < len(lines) and not lines[following].strip():
				following += 1
			follow = _ITEM.match(lines[following]) if following < len(lines) else None
			if follow and len(follow.group(1)) == indent:
				index = following
	out.append(f"</{tag}>")
	return "\n".join(out), index


def render(markdown, newsHtml=None):
	"""The whole page for a README text. newsHtml replaces what lies between the news markers."""
	if newsHtml is not None:
		start = markdown.find(write_help.NEWS_START)
		end = markdown.find(write_help.NEWS_END)
		if start >= 0 and end > start:
			markdown = markdown[:start] + "\x00NEWS\x00" + markdown[end + len(write_help.NEWS_END):]
	lines = markdown.replace("\r\n", "\n").split("\n")
	used = {}
	out = []
	index = 0
	while index < len(lines):
		line = lines[index]
		if not line.strip():
			index += 1
		elif line.strip() == "\x00NEWS\x00":
			out.append(newsHtml)
			index += 1
		elif line.strip().startswith("<!--") and line.strip().endswith("-->"):
			out.append(line.strip())
			index += 1
		elif line.startswith("```"):
			code = []
			index += 1
			while index < len(lines) and not lines[index].startswith("```"):
				code.append(lines[index])
				index += 1
			index += 1
			out.append("<pre><code>" + html.escape("\n".join(code), quote=False) + "</code></pre>")
		elif _HEADING.match(line):
			match = _HEADING.match(line)
			level = len(match.group(1))
			title = match.group(2)
			out.append(f'<h{level} id="{slug(title, used)}">{inline(title)}</h{level}>' if level > 1 else f"<h1>{inline(title)}</h1>")
			index += 1
		elif "|" in line and index + 1 < len(lines) and _RULE.match(lines[index + 1]) and "|" in lines[index + 1]:
			block = []
			while index < len(lines) and "|" in lines[index] and lines[index].strip():
				block.append(lines[index])
				index += 1
			out.append(_table(block))
		elif _ITEM.match(line):
			block, index = _list(lines, index, len(_ITEM.match(line).group(1)))
			out.append(block)
		else:
			paragraph = []
			while index < len(lines) and lines[index].strip() and not (
					_HEADING.match(lines[index]) or _ITEM.match(lines[index]) or lines[index].startswith("```")
					or lines[index].strip().startswith("<!--")
					or ("|" in lines[index] and index + 1 < len(lines) and _RULE.match(lines[index + 1]) and "|" in lines[index + 1])):
				paragraph.append(lines[index].strip())
				index += 1
			out.append("<p>" + inline("\n".join(paragraph)) + "</p>")
	return TOP + "\n".join(out) + "\n" + BOTTOM


CONTENTS_START = "<!-- contents: written by tools/write_help_html.py from the headings of this file; do not change it by hand -->"
CONTENTS_END = "<!-- /contents -->"


def headings(markdown, level=2):
	"""The headings of the given level, in order, outside fenced code."""
	found = []
	fenced = False
	for line in markdown.split("\n"):
		if line.startswith("```"):
			fenced = not fenced
		elif not fenced:
			match = _HEADING.match(line)
			if match and len(match.group(1)) == level:
				found.append(match.group(2))
	return found


def contentsBlock(markdown):
	"""The list of the parts of README.md, one link to each heading of level 2 except the contents itself."""
	items = [f"- [{title}](#{write_help.slug(title)})" for title in headings(markdown) if title != "Contents"]
	return CONTENTS_START + "\n" + "\n".join(items) + "\n" + CONTENTS_END


def withContents(markdown):
	"""README.md with its list of contents as it should be; None where the markers are missing."""
	start = markdown.find(CONTENTS_START)
	end = markdown.find(CONTENTS_END)
	if start < 0 or end < start:
		return None
	rest = markdown[:start] + CONTENTS_START + markdown[end:]
	block = contentsBlock(rest)
	return markdown[:start] + block + markdown[end + len(CONTENTS_END):]


def readme():
	with open(README, encoding="utf-8") as f:
		return f.read()


def wanted(markdown=None):
	"""The help page for README.md (its list of contents brought up to date first)."""
	markdown = markdown if markdown is not None else readme()
	return render(withContents(markdown) or markdown, write_help.htmlNews())


def main():
	markdown = readme()
	fresh = withContents(markdown)
	if fresh is None:
		sys.exit(f"README.md has no markers for its contents: put {CONTENTS_START} and {CONTENTS_END} in it.")
	text = wanted(markdown)
	try:
		with open(PAGE, encoding="utf-8") as f:
			now = f.read()
	except OSError:
		now = None
	if "--check" in sys.argv:
		bad = False
		if fresh != markdown:
			print("The list of contents in README.md is out of date. Run python tools/write_help_html.py.")
			bad = True
		if now != text:
			print("addon/doc/en/readme.html is not what README.md gives. Run python tools/write_help_html.py.")
			bad = True
		sys.exit(1 if bad else 0)
	if fresh != markdown:
		with open(README, "w", encoding="utf-8", newline="\n") as f:
			f.write(fresh)
		print("Wrote the list of contents into README.md")
	if now != text:
		with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
		print("Wrote addon/doc/en/readme.html from README.md")
	else:
		print("addon/doc/en/readme.html is up to date")


if __name__ == "__main__":
	main()
