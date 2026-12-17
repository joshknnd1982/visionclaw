# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the chapters of a document, by plain code (Group 8b, idea 10 of docs/PLAN-chatbot.md). An EPUB book's chapters
# are the entries of its own table of contents (claw/documents/epub.py keeps each with the block it begins at); any other
# document's are its headings. "Chapter 3" is the chapter whose title names the number 3 ("Chapter 3", "Chapter Three",
# "CHAPTER III", "III. The Spouter-Inn", "3. The Storm"); where no title names a number, the third chapter after the front
# matter (a cover, a title page, a copyright page, the contents, a dedication). For reading a book on ("where was I", the
# next chapter), the book is cut into reading units at every entry of its table of contents; an entry that holds only a
# heading before the next one (a part's title page) is read with the next. No NVDA imports.

import re

from . import model

_SMALL = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
	"eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
	"nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_WORDS = (r"(?:(?:" + "|".join(sorted(_TENS, key=len, reverse=True)) + r")(?:[- ](?:" + "|".join(
	sorted(_SMALL, key=len, reverse=True)) + r"))?|" + "|".join(sorted(_SMALL, key=len, reverse=True)) + r")")
_ROMAN = r"[IVXLCDM]+"
_NUMBER = rf"(?:\d{{1,4}}|{_WORDS}|{_ROMAN})"
# A title that names a chapter's number: "Chapter 3", "CHAPTER III", "Chapter Twenty-One", "Ch. 4".
_CHAPTER = re.compile(rf"\b(?:chapter|chap\.|ch\.)\s*(?P<n>{_NUMBER})\b", re.IGNORECASE)
# A title that begins with a number: "3. The Storm", "III. The Spouter-Inn", "Three: Home", "12" alone.
_LEADING = re.compile(rf"^\s*(?P<n>\d{{1,4}}|{_ROMAN}|{_WORDS})(?:\s*[.:)–—-]|\s*$)", re.IGNORECASE)
# A title of a larger part, which names a part's number, not a chapter's.
_PART = re.compile(r"^\s*(?:part|book|volume|vol\.|section|act)\b", re.IGNORECASE)
# What comes before the chapters of a book.
_FRONT = re.compile(
	r"^\s*(?:cover|title(?:\s+page)?|half[- ]title|copyright(?:\s+page)?|(?:table\s+of\s+)?contents|dedication|epigraph|"
	r"frontispiece|imprint|colophon|about\s+this\s+(?:e-?)?book|also\s+by\b.*|praise\s+for\b.*|landmarks)\s*$", re.IGNORECASE)


class Entry:
	"""A chapter, or an entry of a table of contents: its level (1 the outermost), its title, and the block it begins at."""

	__slots__ = ("level", "title", "start")

	def __init__(self, level, title, start):
		self.level = level
		self.title = title
		self.start = start

	def __repr__(self):
		return f"Entry({self.level}, {self.title!r}, {self.start})"


def romanValue(text):
	"""The value of a Roman numeral, or None where it is not one written as they are."""
	values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
	text = str(text or "").upper()
	if not text or any(letter not in values for letter in text):
		return None
	total = 0
	for at, letter in enumerate(text):
		value = values[letter]
		if at + 1 < len(text) and values[text[at + 1]] > value:
			total -= value
		else:
			total += value
	if total <= 0 or _roman(total) != text:
		return None
	return total


def _roman(number):
	found = ""
	for value, letters in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
			(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
		while number >= value:
			found += letters
			number -= value
	return found


def numberValue(text, roman=True):
	"""A number written in digits, in words up to ninety-nine, or (roman) in Roman numerals; or None."""
	text = str(text or "").strip()
	if text.isdigit():
		return int(text)
	low = text.lower().replace("-", " ")
	if low in _SMALL:
		return _SMALL[low]
	parts = low.split()
	if parts and parts[0] in _TENS:
		if len(parts) == 1:
			return _TENS[parts[0]]
		if len(parts) == 2 and parts[1] in _SMALL and _SMALL[parts[1]] < 10:
			return _TENS[parts[0]] + _SMALL[parts[1]]
	if roman and re.fullmatch(_ROMAN, text):
		return romanValue(text)
	return None


def numberIn(title):
	"""The chapter's number a title names, or None: "Chapter III" 3, "3. The Storm" 3; never a part's ("Part Two")."""
	title = str(title or "")
	found = _CHAPTER.search(title)
	if found:
		return numberValue(found.group("n"))
	if _PART.match(title):
		return None
	found = _LEADING.match(title)
	if found:
		word = found.group("n")
		# A Roman numeral counts only written in capitals ("I. Loomings"), never "I" as the word it is.
		if re.fullmatch(_ROMAN, word, re.IGNORECASE) and not word.isupper():
			return None
		return numberValue(word)
	return None


def isFront(title):
	"""Whether a title is of what comes before a book's chapters."""
	return bool(_FRONT.match(str(title or "")))


# A line that begins a chapter or a part of a book that marks no headings (as LibreOffice 26.8.3 exports an EPUB, read on
# 2026-12-17: the titles are plain paragraphs): short, a paragraph of its own, and beginning with the word and its number.
_CHAPTER_LINE = re.compile(rf"^\s*(?:chapter|chap\.)\s+{_NUMBER}\b", re.IGNORECASE)
_PART_LINE = re.compile(rf"^\s*(?:part|book)\s+{_NUMBER}\b", re.IGNORECASE)
LINE_CHARS = 80
TOC, HEADINGS, LINES = "toc", "headings", "lines"


def _fromToc(doc):
	toc = doc.info.get("toc") if isinstance(doc.info, dict) else None
	return [Entry(entry["level"], entry["title"], entry["start"]) for entry in toc or ()]


def _headings(doc):
	found = []
	for at, block in enumerate(doc.blocks):
		if block.kind == model.HEADING and block.get("role") != "title" and block.text.strip():
			found.append(Entry(block.level or 1, block.text, at))
	return found


def _lines(doc):
	found, parts = [], False
	for at, block in enumerate(doc.blocks):
		if block.kind != model.PARAGRAPH:
			continue
		text = block.text.strip()
		if not text or len(text) > LINE_CHARS:
			continue
		if _CHAPTER_LINE.match(text):
			found.append((False, text, at))
		elif _PART_LINE.match(text):
			found.append((True, text, at))
			parts = True
	return [Entry(1 if part or not parts else 2, text, at) for part, text, at in found]


def _chosen(doc):
	"""(where the chapters come from, the entries): an EPUB's table of contents where it has two entries or more; else the
	headings where there are two or more; else the lines that begin chapters, where there are two or more; else what there
	is."""
	fromToc = _fromToc(doc)
	if len(fromToc) >= 2:
		return TOC, fromToc
	headings = _headings(doc)
	if len(headings) >= 2:
		return HEADINGS, headings
	lines = _lines(doc)
	if len(lines) >= 2:
		return LINES, lines
	if fromToc:
		return TOC, fromToc
	return (HEADINGS, headings) if headings else ("", [])


def source(doc):
	"""Where a document's chapters come from: TOC, HEADINGS, LINES, or ""."""
	return _chosen(doc)[0]


def entries(doc):
	"""The chapters of a document as entries in their order: an EPUB's table of contents, else its headings, else the lines
	that begin its chapters."""
	return _chosen(doc)[1]


def _chapterLevel(found):
	"""The level of a table of contents the chapters are at: the outermost, unless most of its titles are parts'."""
	top = [entry for entry in found if entry.level == min(one.level for one in found) and not isFront(entry.title)]
	deeper = [entry for entry in found if entry.level > top[0].level] if top else []
	if top and deeper and sum(1 for entry in top if _PART.match(entry.title)) * 2 >= len(top):
		return min(entry.level for entry in deeper)
	return top[0].level if top else 1


def byNumber(doc, number):
	"""The chapter a number means: the first whose title names that number; else, where no title names a number, the
	number-th chapter after the front matter; or None."""
	found = entries(doc)
	if not found or not number:
		return None
	named = [entry for entry in found if numberIn(entry.title) is not None]
	if named:
		return next((entry for entry in named if numberIn(entry.title) == number), None)
	level = _chapterLevel(found)
	chapters = [entry for entry in found if entry.level == level and not isFront(entry.title)]
	if number == -1:
		return chapters[-1] if chapters else None
	return chapters[number - 1] if 0 < number <= len(chapters) else None


def rangeOf(doc, entry):
	"""(first block, block after the last) of a chapter: up to the next entry of its level or above."""
	found = entries(doc)
	end = len(doc.blocks)
	for other in found:
		if other.start > entry.start and other.level <= entry.level:
			end = min(end, other.start)
			break
	return entry.start, end


def listed(doc):
	"""The chapters to list: every entry of an EPUB's table of contents, or the lines that begin a book's chapters where it
	marks no headings; else None (a document's headings are listed as headings)."""
	kind, found = _chosen(doc)
	return found if kind in (TOC, LINES) and found else None


# --- Reading on: units ---

class Unit:
	"""A stretch of a book read as one: from start to end (the block after its last), and the titles of the entries that
	begin in it ("Part Two", "Chapter 3. The Lighthouse")."""

	__slots__ = ("start", "end", "titles")

	def __init__(self, start, end, titles):
		self.start = start
		self.end = end
		self.titles = list(titles)

	def title(self):
		return ", ".join(self.titles)

	def __repr__(self):
		return f"Unit({self.start}, {self.end}, {self.title()!r})"


def _hasText(blocks):
	return any(block.kind != model.HEADING and (block.text.strip() or block.kind in (model.PICTURE, model.TABLE))
		for block in blocks)


def units(doc):
	"""The reading units of a book, in order: one begins at every entry of its table of contents (its headings where it
	has none), and one that holds only headings before the next is read with the next. What comes before the first entry
	is a unit of its own."""
	found = sorted(entries(doc), key=lambda entry: entry.start)
	total = len(doc.blocks)
	if not total:
		return []
	cuts = []
	for entry in found:
		if cuts and cuts[-1][0] == entry.start:
			cuts[-1][1].append(entry.title)
		else:
			cuts.append((entry.start, [entry.title]))
	if not cuts or cuts[0][0] > 0:
		cuts.insert(0, (0, []))
	made = []
	pending = None
	for at, (start, titles) in enumerate(cuts):
		end = cuts[at + 1][0] if at + 1 < len(cuts) else total
		if pending is not None:
			start, titles = pending.start, pending.titles + titles
			pending = None
		if end <= start:
			continue
		if not _hasText(doc.blocks[start:end]) and at + 1 < len(cuts):
			pending = Unit(start, end, titles)
			continue
		made.append(Unit(start, end, titles))
	if pending is not None:
		made.append(Unit(pending.start, total, pending.titles))
	return made


def unitAt(doc, block):
	"""The index of the unit a block is in, among units(doc); the last unit's for a block past the end; None for a document
	with no blocks."""
	made = units(doc)
	for at, unit in enumerate(made):
		if unit.start <= block < unit.end:
			return at
	return len(made) - 1 if made else None


def percent(doc, block):
	"""How far through the document a block is, in whole percent."""
	total = len(doc.blocks)
	if not total:
		return 0
	return max(0, min(100, int(round(100 * block / total))))
