# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - pictures, scanned pages, charts and equations in the VisionClaw chat, as plain code (Phase 3 of
# docs/PLAN-chatbot.md). No model is asked here, and nothing of NVDA is imported: chattools.py on NVDA's side asks
# the model that sees and NVDA's OCR, with what this module works out.
# - A picture file is read for its own facts: its size, and where the camera wrote them (EXIF), when and where it was
#   taken. The place is said only when the user asks for it, and is never looked up on the internet.
# - What a message asks of a picture, a chart or an equation is read from the user's own message by plain code
#   (wish), never from a file's or a picture's text: a question about one picture, the text in it, when or where it was
#   taken, a chart's data, an equation said, shown as a page or explained. One picture is asked about at a time.
# - Where OCR read nothing on a page that has ink is found by plain code from the picture's pixels (missed), so that
#   only those parts go to the model that sees.
# - Every reading from a picture says it is one, and by what: OCR, or the model, which can be wrong (head).

import datetime
import os
import re

from . import chatdocs, pictures as picturesModule
from .documents import model
from .documents.model import Address, Block, Document

# The kinds of picture a file can be that VisionClaw opens, and those it cannot (a phone's HEIC needs a codec NVDA's
# Python does not have).
READABLE = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff")
NOT_READABLE = (".heic", ".heif", ".avif", ".svg", ".raw", ".cr2", ".nef", ".dng", ".psd")
PICTURE = "picture"
MAX_BYTES = 64 * 1024 * 1024
MAX_PIXELS = 50_000_000

# What a message asks of a picture, a chart or an equation.
ASK = "ask about a picture"
TEXT = "text in a picture"
TAKEN = "when it was taken"
PLACE = "where it was taken"
CHART = "chart"
EQUATION = "equation"
EQUATION_PAGE = "equation as a page"
EXPLAIN = "explain an equation"
NO_PICTURE = "no picture"

# A scanned document with more pages to read than this is said to take a while before it is read.
ASK_PAGES = 3
# The seconds a scanned page is guessed to take before one was read here: its picture, OCR, and a part OCR missed.
PAGE_SECONDS = 4.0
# The parts of a page OCR missed that go to the model that sees, at most, and the smallest of them, as a share of the page.
MISSED_MOST = 3
MISSED_SHARE = 0.004

_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
	"December")
_PICTURE_NOUNS = (r"picture|pictures|pic|pics|photo|photos|photograph|photographs|image|images|screenshot|screenshots|"
	r"screen\s+shot|snapshot|drawing|drawings|figure|figures|illustration|illustrations|graphic|graphics|logo|scan|"
	r"scanned\s+page")
_CHART_NOUNS = (r"chart|charts|graph|graphs|plot|plots|diagram\s+of\s+(?:the\s+)?(?:data|numbers)|pie|bar\s+chart|histogram|"
	r"bar|bars|column|columns|slice|slices|axis|axes|x\s+axis|y\s+axis|legend")
_MATH_NOUNS = r"equation|equations|formula|formulas|formulae|maths|math|mathematics"
_PICTURE = re.compile(rf"\b(?:{_PICTURE_NOUNS})\b", re.IGNORECASE)
_CHART = re.compile(rf"\b(?:{_CHART_NOUNS})\b", re.IGNORECASE)
_MATH = re.compile(rf"\b(?:{_MATH_NOUNS})\b", re.IGNORECASE)
_POINTING = re.compile(r"\b(?:it|this|that|these|those|there|here|in\s+it|on\s+it|attached)\b", re.IGNORECASE)
_NUMBER = (r"(?P<num>\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|first|second|third|fourth|fifth|sixth|"
	r"seventh|eighth|ninth|tenth|last|\d{1,3}(?:st|nd|rd|th))")
_NUMBERED = re.compile(rf"\b(?P<noun>{_PICTURE_NOUNS}|{_CHART_NOUNS}|{_MATH_NOUNS})\s+(?:number\s+)?{_NUMBER}\b|"
	rf"\b(?:the\s+)?{_NUMBER.replace('?P<num>', '?P<num2>')}\s+(?P<noun2>{_PICTURE_NOUNS}|{_CHART_NOUNS}|{_MATH_NOUNS})\b",
	re.IGNORECASE)
_PAGE = re.compile(r"\bpage\s+(?P<page>\d{1,4}|one|two|three|four|five|six|seven|eight|nine|ten)\b", re.IGNORECASE)
_EQUATION_PAGE = re.compile(
	rf"\b(?:{_MATH_NOUNS})\b.*\bas\s+(?:a\s+)?(?:web\s+)?page\b|\b(?:{_MATH_NOUNS})\s+page\b|"
	r"\bas\s+(?:a\s+)?(?:web\s+)?page\b.*\b(?:" + _MATH_NOUNS + r")\b", re.IGNORECASE)
_EXPLAIN = re.compile(
	rf"^\W*(?:please\s+)?(?:can\s+you\s+|could\s+you\s+)?(?:explain|walk\s+me\s+through|help\s+me\s+understand)\b.*\b(?:{_MATH_NOUNS})\b|"
	rf"\b(?:{_MATH_NOUNS})\b.*\bmean\b|\bwhat\s+(?:does|do)\b.*\b(?:{_MATH_NOUNS})\b.*\b(?:mean|tell\s+me|say\s+about|do)\b",
	re.IGNORECASE)
_TAKEN = re.compile(
	r"\bwhen\b.*\b(?:taken|shot|captured|snapped|photographed)\b|\bwhat\s+(?:date|day|time|year)\b.*\b(?:taken|take|shot|on\s+"
	r"(?:this|the|that|it)\b)|\b(?:date|day|time)\b.*\b(?:did\s+i|was\s+(?:it|this|that))\b.*\b(?:take|taken|shoot|shot)\b",
	re.IGNORECASE)
_PLACE = re.compile(r"\bwhere\b.*\b(?:taken|shot|captured|snapped|photographed)\b|\bwhat\s+(?:place|location|town|city|country)\b.*"
	r"\b(?:taken|is\s+(?:this|it))\b|\b(?:location|gps|coordinates)\b", re.IGNORECASE)
_TEXT = re.compile(
	r"\b(?:read|say|tell\s+me|give\s+me|what\s+(?:is|are|'s))\b.*\b(?:text|words|writing|written|lettering|caption)\b|"
	r"\b(?:any|is\s+there\s+(?:any)?|are\s+there\s+(?:any)?)\s*(?:text|words|writing|lettering)\b|"
	r"\bwhat\s+(?:does|do)\s+(?:it|this|that|they|the\s+\w+(?:\s+\w+)?)\s+say\W*$|\bwhat(?:'s|\s+is)\s+written\b|"
	r"^\W*(?:please\s+)?(?:can\s+you\s+)?read\s+(?:me\s+|out\s+|aloud\s+)?(?:the|this|that|it|what)\b",
	re.IGNORECASE)
_ASKING = re.compile(
	r"^\W*(?:please\s+|so\s+|and\s+|ok(?:ay)?\s+|now\s+)*(?:what|what's|whats|which|who|who's|where|where's|how|is|are|does|do|"
	r"did|can|could|would|will|tell|describe|show|count|any|find|name|list|look|give|explain|read|say|was|were|has|have)\b",
	re.IGNORECASE)
# "It" that points at nothing: "what day is it", "is it raining". Such a message is not about the picture for its "it".
_EMPTY_IT = re.compile(r"\bwhat\s+(?:time|day|date|year|month|week|season)\s+is\s+it\b|"
	r"\bis\s+it\s+(?:raining|snowing|sunny|cloudy|cold|hot|warm|windy|late|early|dark|light\s+out)\b", re.IGNORECASE)


def _points(words):
	"""Whether the words point at something attached ("it", "this", "here"), "it" that points at nothing left out."""
	return _POINTING.search(_EMPTY_IT.sub(" ", words)) is not None


_NOT_ABOUT_PICTURES = re.compile(r"\b(?:joke|poem|story|recipe|song|essay|email|letter\s+to)\b", re.IGNORECASE)
_SMALL = frozenset((
	"the", "a", "an", "of", "and", "to", "in", "on", "for", "about", "my", "this", "that", "its", "it", "is", "are", "was",
	"were", "what", "whats", "which", "who", "where", "when", "how", "does", "do", "did", "can", "could", "you", "me", "i",
	"there", "any", "some", "be", "with", "at", "by", "from", "or", "please", "tell", "say", "show", "give", "much", "many",
	"have", "has", "will", "would", "should", "your", "our", "his", "her", "their", "they", "them", "than", "then", "so",
	"if", "not", "no", "yes", "one", "all", "just", "like", "get", "got", "picture", "photo", "image", "pic", "see"))


def _clean(text):
	return " ".join(str(text or "").split())


def _words(text):
	return [word for word in re.findall(r"[a-z0-9]+", str(text or "").lower()) if word not in _SMALL and len(word) > 1]


def _shares(message, text):
	"""Whether a telling word of the message stands in text, as it is or as the start of a longer word ("rain" in
	"rainfall", "train" in "trains"): words of at least four letters, or numbers."""
	theirs = set(_words(text))
	if not theirs:
		return False
	for word in _words(message):
		if word in theirs:
			return True
		if len(word) >= 4 and any(other.startswith(word) or (len(other) >= 4 and word.startswith(other)) for other in theirs):
			return True
	return False


def isPicture(path):
	return str(path or "").lower().endswith(READABLE + NOT_READABLE)


# --- A picture file's own facts ---

def _taken(exif):
	"""When a photo was taken, from its own facts: "3 June 2025 at 14:05", or ""."""
	try:
		found = exif.get_ifd(0x8769).get(36867) or exif.get(306)
	except Exception:
		found = None
	match = re.match(r"^\s*(\d{4}):(\d{2}):(\d{2})[ T](\d{2}):(\d{2})", str(found or ""))
	if not match:
		return ""
	year, month, day, hour, minute = (int(value) for value in match.groups())
	try:
		datetime.datetime(year, month, day, hour, minute)
	except ValueError:
		return ""
	return f"{day} {_MONTHS[month - 1]} {year} at {hour:02d}:{minute:02d}"


def _degrees(value):
	parts = list(value or ())
	if len(parts) != 3:
		return None
	try:
		degrees, minutes, seconds = (float(part) for part in parts)
	except (TypeError, ValueError, ZeroDivisionError):
		return None
	return degrees + minutes / 60.0 + seconds / 3600.0


def _place(exif):
	"""Where a photo was taken, from its own facts, as (latitude, longitude) in degrees, north and east positive; None."""
	try:
		gps = exif.get_ifd(0x8825)
	except Exception:
		return None
	latitude, longitude = _degrees(gps.get(2)), _degrees(gps.get(4))
	if latitude is None or longitude is None or not (gps.get(1) and gps.get(3)):
		return None
	if str(gps.get(1)).upper().startswith("S"):
		latitude = -latitude
	if str(gps.get(3)).upper().startswith("W"):
		longitude = -longitude
	if abs(latitude) > 90 or abs(longitude) > 180 or (latitude == 0 and longitude == 0):
		return None
	return (latitude, longitude)


def readPicture(path, image=None, name=None):
	"""A picture file read as a Document of kind "picture": one PICTURE block for the picture itself, and its size, when
	and where it was taken (from its own facts) in info. image: a picture already in memory (copied to the clipboard),
	kept in info and never written to a file. Raises model.DocumentError with a sentence."""
	from PIL import Image
	name = name or os.path.basename(path)
	ending = os.path.splitext(str(path))[1].lower()
	if image is None:
		if ending in NOT_READABLE:
			raise model.DocumentError(
				f"{name} is a {ending} picture, which VisionClaw cannot read. Save it as a JPEG or PNG picture first, and "
				"attach that.")
		try:
			size = os.path.getsize(path)
		except OSError as e:
			raise model.DocumentError(f"{name} cannot be found.") from e
		if size > MAX_BYTES:
			raise model.DocumentError(f"{name} is too large to read: it is more than {MAX_BYTES // (1024 * 1024)} MB.")
		try:
			with Image.open(path) as opened:
				width, height = opened.size
				exif = opened.getexif()
				kind = opened.format or ""
		except Image.DecompressionBombError as e:
			raise model.DocumentError(f"{name} is too large to read: it has more pixels than VisionClaw opens.") from e
		except Exception as e:
			raise model.DocumentError(f"{name} is no picture VisionClaw can open: it may be damaged.") from e
	else:
		width, height = image.size
		exif, kind = None, ""
	if width * height > MAX_PIXELS:
		raise model.DocumentError(f"{name} is too large to read: it is {width} by {height} pixels.")
	info = {"width": width, "height": height, "format": kind}
	if exif is not None:
		taken, place = _taken(exif), _place(exif)
		if taken:
			info["taken"] = taken
		if place:
			info["place"] = place
		if exif.get(274) in (5, 6, 7, 8):
			# Turned on its side as the camera says: said the way it is seen.
			info["width"], info["height"] = height, width
	if image is not None:
		info["image"] = image
	doc = Document(path, PICTURE, name, info=info)
	doc.add(Block(model.PICTURE, "", address=Address(), picture={"file": True}))
	return doc


def imageOf(item):
	"""The picture of an attached picture file, opened, turned the way the camera says and in RGB."""
	from PIL import ImageOps
	from .documents import media
	kept = item.doc.info.get("image")
	if kept is not None:
		return kept.convert("RGB")
	try:
		with open(item.path, "rb") as handle:
			data = handle.read(MAX_BYTES + 1)
	except OSError as e:
		raise model.DocumentError(f"{item.name} cannot be found any more.") from e
	image = media.openImage(data, item.name)
	try:
		return ImageOps.exif_transpose(image)
	except Exception:
		return image


def sizeWords(doc):
	return f"{doc.info.get('width', 0)} by {doc.info.get('height', 0)} pixels"


def attachedText(item):
	"""The sentence said when a picture is attached: its size, when it was taken where its own facts say, and what OCR
	read in it. Where it was taken is said only when asked."""
	doc = item.doc
	said = f"Attached {item.name}, a picture of {sizeWords(doc)}"
	if doc.info.get("taken"):
		said += f", taken on {doc.info['taken']}"
	said += "."
	read = doc.info.get("ocr")
	if read is not None:
		count = len(read.split())
		said += f" Text in it was read by OCR: {count} word{'s' if count != 1 else ''}." if count else " OCR read no text in it."
	elif doc.info.get("noOcr"):
		said += " " + doc.info["noOcr"]
	return said


def takenAnswer(item):
	taken = item.doc.info.get("taken")
	if taken:
		return f"{item.name} was taken on {taken}, as the photo's own facts say."
	return f"{item.name} does not say when it was taken: its own facts hold no date."


def placeAnswer(item):
	place = item.doc.info.get("place")
	if not place:
		return f"{item.name} does not say where it was taken: its own facts hold no place."
	latitude, longitude = place
	north = "north" if latitude >= 0 else "south"
	east = "east" if longitude >= 0 else "west"
	return (f"{item.name} was taken at {abs(latitude):.4f} degrees {north} and {abs(longitude):.4f} degrees {east}, as the "
		"photo's own facts say. That place was not looked up on the internet, so VisionClaw cannot name the town or the "
		"street.")


# --- What a message asks ---

class Target:
	"""The picture a question is about: an attached picture file (block None, page None), a picture inside a document
	(block), or the picture of a page of a PDF (page)."""

	__slots__ = ("item", "block", "page", "index", "said")

	def __init__(self, item, block=None, page=None, index=None):
		self.item = item
		self.block = block
		self.page = page
		if index is None and block is not None:
			blocks = item.doc.of(model.PICTURE)
			index = next((at for at, one in enumerate(blocks, 1) if one is block), None)
		self.index = index
		# What was asked and answered about this picture last, for a follow-up about it.
		self.said = ""

	def __repr__(self):
		return f"Target({self.item.name}, block={self.block is not None}, page={self.page}, index={self.index})"

	def same(self, other):
		return other is not None and other.item is self.item and other.block is self.block and other.page == self.page


class Wish:
	"""What a message asks of a picture, a chart or an equation. kind: one of ASK ... NO_PICTURE. target: the Target, or
	None. item: the attached file a chart or equation is in. number: which chart or equation, from 1, or None for the
	first. chart: the question is about a chart in a picture, asked in parts."""

	__slots__ = ("kind", "target", "item", "number", "chart")

	def __init__(self, kind, target=None, item=None, number=None, chart=False):
		self.kind = kind
		self.target = target
		self.item = item
		self.number = number
		self.chart = chart

	def __repr__(self):
		return f"Wish({self.kind}, {self.target!r}, {self.item.name if self.item else None}, {self.number}, chart={self.chart})"


def _number(text):
	found = _NUMBERED.search(text)
	if not found:
		return None, None
	noun = (found.group("noun") or found.group("noun2") or "").lower()
	number = chatdocs.numberOf(found.group("num") or found.group("num2"))
	return noun, number


def _kindOfNoun(noun):
	if not noun:
		return None
	if _MATH.fullmatch(noun):
		return EQUATION
	if _CHART.fullmatch(noun):
		return CHART
	return PICTURE


def pictureFiles(files):
	return [item for item in files if item.doc.kind == PICTURE]


def _withBlocks(files, kind, named):
	if named is not None:
		return named if named.doc.of(kind) else None
	return next((item for item in reversed(files) if item.doc.of(kind)), None)


def _pageOf(text):
	found = _PAGE.search(text)
	return chatdocs.numberOf(found.group("page")) if found else None


def _pictureTarget(text, files, named, recent):
	"""The picture a message points at: a numbered or named picture inside a document, the picture of a page, an
	attached picture file; the one asked about last for a follow-up. None where it points at none."""
	noun, number = _number(text)
	pics = pictureFiles(files)
	page = _pageOf(text)
	if page is not None and _PICTURE.search(text):
		holder = named or next((item for item in reversed(files) if item.doc.kind == "pdf"), None)
		if holder is not None and holder.doc.kind == "pdf":
			return Target(holder, page=page)
	if _kindOfNoun(noun) == PICTURE and number is not None:
		holder = named if named is not None and named.doc.kind != PICTURE else _withBlocks(
			[item for item in files if item.doc.kind != PICTURE], model.PICTURE, None)
		if holder is not None:
			blocks = holder.doc.of(model.PICTURE)
			index = len(blocks) if number == -1 else number
			if 1 <= index <= len(blocks):
				return Target(holder, block=blocks[index - 1], index=index)
			return Target(holder, index=index)
		if pics:
			index = len(pics) if number == -1 else number
			if 1 <= index <= len(pics):
				return Target(pics[index - 1])
	# A picture of a document named by its own words, its alternative text or its name in the file.
	for item in reversed([named] if named is not None else files):
		if item.doc.kind == PICTURE:
			continue
		for index, block in enumerate(item.doc.of(model.PICTURE), 1):
			words = " ".join(filter(None, (block.text, (block.picture or {}).get("name", ""))))
			if words and _PICTURE.search(text) and _shares(text, words):
				return Target(item, block=block, index=index)
	if named is not None and named.doc.kind == PICTURE:
		return Target(named)
	if recent is not None and recent.item in files:
		if _points(text) or _shares(text, getattr(recent, "said", "")) or _PICTURE.search(text):
			return recent
	if pics and (named is None or named.doc.kind == PICTURE):
		newest = pics[-1]
		if files and files[-1] is newest:
			return Target(newest)
		if _PICTURE.search(text):
			return Target(newest)
	if _PICTURE.search(text) and named is not None and named.doc.of(model.PICTURE):
		return Target(named, index=0)
	return None


def _asks(text):
	return bool(_ASKING.search(text)) or text.rstrip().endswith("?")


_DOCS_KINDS = None


_ONE_EQUATION = re.compile(r"\b(?:the|this|that|an|one)\s+(?:equation|formula)\b", re.IGNORECASE)
_MANY_EQUATIONS = re.compile(r"\b(?:equations|formulas|formulae|list|all|every|each|how\s+many)\b", re.IGNORECASE)


# Words that ask about a chart as a whole: with nothing else telling in the message, the chart is asked about in parts.
_WHOLE_WORDS = frozenset((
	"show", "shows", "showing", "describe", "description", "read", "explain", "summarize", "summarise", "summary", "about",
	"mean", "means", "tell", "say", "says", "look", "looks", "like", "overview", "going", "on", "out", "loud", "aloud",
	"whats", "what", "is", "in", "detail", "details", "everything", "all", "whole", "please", "to", "me", "this", "that",
	"the", "a", "an", "graph", "chart", "plot", "diagram", "picture", "image", "does", "do", "it", "its", "of", "for", "can",
	"you", "could", "would", "will", "give", "my", "s", "there", "here", "these", "those", "attached", "here", "us"))


def wholeChart(words):
	"""Whether a message about a chart in a picture asks about the chart as a whole ("what does this chart show", "read the
	graph"): then it is asked in parts, one small question each. A question about one thing of it ("how much rain fell in
	February", "which bar is the lowest") is asked as it is, with the picture. Found on 2026-12-16 with Qwen4 35B A3B on the
	held-out set: the parts never answered February's value."""
	if not _CHART.search(words):
		return False
	rest = [word for word in re.findall(r"[a-z]+", _CHART.sub(" ", words.lower())) if word not in _WHOLE_WORDS]
	return not rest


def _docsTakes(found):
	"""Whether chatdocs answers the message itself: a list, a count, a summary, where it mentions something, attaching,
	taking away, "where did that come from", the next part, or a part of a file read aloud."""
	global _DOCS_KINDS
	if _DOCS_KINDS is None:
		_DOCS_KINDS = (chatdocs.LIST, chatdocs.COUNT, chatdocs.SUMMARY, chatdocs.MENTIONS, chatdocs.ATTACH, chatdocs.DETACH,
			chatdocs.WHERE, chatdocs.NEXT, chatdocs.READ)
	return found is not None and found.kind in _DOCS_KINDS


def wish(text, files=(), recent=None, reading=None):
	"""What the user's message asks of a picture, a chart or an equation of the attached files, by plain code, or None
	where it asks nothing of them (chatdocs.wish reads it next, then it is talk). recent: the Target of the last question
	about a picture, for a follow-up about the same picture. Only the user's own words are read here."""
	words = _clean(text)
	if not words:
		return None
	files = list(files or ())
	named = chatdocs.namedFile(words, files) if len(files) > 1 else None
	if _EQUATION_PAGE.search(words):
		return _equation(EQUATION_PAGE, words, files, named, recent)
	if _EXPLAIN.search(words):
		return _equation(EXPLAIN, words, files, named, recent)
	docs = chatdocs.wish(words, files, reading)
	# A picture file has no parts to read aloud or list: "read me the sign" and "read the equation in the picture" are
	# about the words and the equation in it.
	meant = named if named is not None else (files[-1] if files else None)
	if docs is not None and docs.kind in (chatdocs.READ, chatdocs.LIST) and meant is not None \
			and meant.doc.kind == PICTURE and getattr(docs, "file", None) in (None, meant):
		if _MATH.search(words):
			return _equation(EQUATION, words, files, named, recent)
		if docs.kind == chatdocs.READ and (docs.part is None or docs.part[0] == chatdocs.WHOLE):
			return Wish(TEXT, Target(meant))
	if docs is not None and docs.kind == chatdocs.LIST and docs.what == chatdocs.EQUATIONS and _ONE_EQUATION.search(words) \
			and not _MANY_EQUATIONS.search(words):
		return _equation(EQUATION, words, files, named, recent)
	if _docsTakes(docs) or (docs is not None and docs.kind == chatdocs.NO_FILE and not _PICTURE.search(words)):
		return None
	if not files:
		if _PICTURE.search(words) and _points(words) or re.search(
				rf"\b(?:the|this|that|my)\s+(?:{_PICTURE_NOUNS})\b", words, re.IGNORECASE) and _asks(words):
			return Wish(NO_PICTURE)
		return None
	if _NOT_ABOUT_PICTURES.search(words) and not (_PICTURE.search(words) or _points(words)):
		return None
	noun, _numberSaid = _number(words)
	if _TAKEN.search(words) and (_PICTURE.search(words) or _points(words)):
		target = _pictureTarget(words, files, named, recent)
		if target is None or target.item.doc.kind != PICTURE:
			return Wish(NO_PICTURE)
		return Wish(TAKEN, target)
	if _PLACE.search(words) and (_PICTURE.search(words) or _points(words)):
		target = _pictureTarget(words, files, named, recent)
		if target is None or target.item.doc.kind != PICTURE:
			return Wish(NO_PICTURE)
		return Wish(PLACE, target)
	if _MATH.search(words) and _kindOfNoun(noun) in (None, EQUATION):
		return _equation(EQUATION, words, files, named, recent)
	if _CHART.search(words) and _kindOfNoun(noun) in (None, CHART):
		found = _chart(words, files, named, recent)
		if found is not None:
			return found
	target = _pictureTarget(words, files, named, recent)
	if target is None:
		if re.search(rf"\b(?:the|this|that|my)\s+(?:{_PICTURE_NOUNS})\b", words, re.IGNORECASE) and _asks(words) and \
				not any(item.doc.of(model.PICTURE) or item.doc.of(model.SCANNED) for item in files):
			return Wish(NO_PICTURE)
		return None
	if _TEXT.search(words) and (target.item.doc.kind == PICTURE or target.block is not None or target.page is not None):
		return Wish(TEXT, target)
	pointed = bool(_PICTURE.search(words) or _points(words) or _CHART.search(words) or target.block is not None
		or target.page is not None)
	shared = _shares(words, _readOf(target)) or _shares(words, getattr(recent, "said", "") if target.same(recent) else "")
	if (pointed or shared or _aboutDescribed(words, target, recent)) and _asks(words):
		return Wish(ASK, target, chart=wholeChart(words))
	return None


# Words that ask for what is seen: colours, places in a picture, what people in it do.
_SIGHT = re.compile(
	r"\b(?:colou?rs?|colou?red|background|foreground|"
	r"on\s+the\s+(?:far\s+)?(?:left|right)|(?:at|near)\s+the\s+(?:top|bottom|front|back|edge)|"
	r"in\s+the\s+(?:middle|cent(?:er|re)|corner|distance|front|back)|(?:you|i)\s+see|visible|"
	r"any(?:one|body)|smiling|wearing|standing|sitting|holding|facing|looking\s+(?:at|away))\b", re.IGNORECASE)
_HOW_TO = re.compile(
	r"^\W*(?:how\s+(?:do|can|should|would|could)\s+(?:i|you|we|one)\b|(?:what(?:'s|\s+is)|tell\s+me)\s+the\s+best\s+way\b)", re.IGNORECASE)
_DEFINITE = re.compile(r"\b(?:the|this|that|these|those)\s+((?:[a-z]+\s+){0,2}[a-z]+)", re.IGNORECASE)


def _aboutDescribed(words, target, recent):
	"""Whether a question is about a picture that went on here from the description window (Group 8b, idea 15), where every
	question was about it: it asks for what is seen ("what colour is the door?", "what's on the left?"), or it names with
	"the" something that was said of the picture there ("what is in the sky?"). Only while that picture is the one asked
	about last; "how do I paint the roof?" asks how something is done."""
	described = target.item.doc.info.get("described") if target.block is None and target.page is None else None
	if described is None or recent is None or recent.item is not target.item or _HOW_TO.search(words):
		return False
	if _SIGHT.search(words):
		return True
	said = set(_words(described))
	return any(word in said for found in _DEFINITE.findall(words) for word in _words(found))


_CAMERA_WORDS = frozenset((
	"img", "image", "images", "photo", "photos", "picture", "pictures", "screenshot", "screen", "shot", "scan", "scanned",
	"copy", "edited", "final", "untitled", "file", "whatsapp", "signal", "camera", "dsc", "dscn", "pxl", "png", "jpg", "jpeg"))


def _readOf(target):
	"""What was read in a picture already: OCR's text of a picture file and the telling words of its own name, a picture's
	alternative text."""
	if target.block is not None:
		return target.block.text or ""
	stem = os.path.splitext(target.item.name)[0] if target.item.doc.kind == PICTURE else ""
	named = " ".join(word for word in _words(stem) if len(word) >= 4 and not word.isdigit() and word not in _CAMERA_WORDS)
	return "\n".join(part for part in (target.item.doc.info.get("ocr") or "", named) if part)


def _equation(kind, words, files, named, recent):
	holder = _withBlocks(files, model.MATH, named)
	_noun, number = _number(words)
	if holder is not None:
		return Wish(kind, target=Target(holder), item=holder, number=number or 1)
	target = _pictureTarget(words, files, named, recent)
	if target is not None:
		return Wish(kind, target=target, number=number)
	return None


def _chart(words, files, named, recent):
	holder = _withBlocks(files, model.CHART, named)
	_noun, number = _number(words)
	if holder is not None:
		return Wish(CHART, target=Target(holder), item=holder, number=number or 1)
	target = _pictureTarget(words, files, named, recent)
	if target is not None and _asks(words):
		return Wish(ASK, target, chart=wholeChart(words))
	return None


def blockNumbered(item, kind, number):
	"""The block of a kind with a number (from 1; -1 the last; None the first), and the number; (None, count) where there
	is none."""
	blocks = item.doc.of(kind)
	if not blocks:
		return None, 0
	index = 1 if number is None else (len(blocks) if number == -1 else number)
	if 1 <= index <= len(blocks):
		return blocks[index - 1], index
	return None, len(blocks)


# --- The words said ---

def head(target, ocr=False, by="the model"):
	"""What an answer read from a picture begins with: which picture, and by what it was read."""
	how = "by OCR" if ocr else f"by {by}"
	item = target.item
	if target.page is not None:
		return f"Page {target.page} of {item.name}, read from the picture of the page {how}:"
	if target.block is not None:
		alt = (target.block.text or "").strip()
		return f"Read from picture {target.index} of {item.name}" + (f" ({alt})" if alt else "") + f" {how}:"
	# A picture without a file is named by words of its own: "the picture you copied".
	named = item.name if item.name.lower().startswith("the picture") else f"the picture {item.name}"
	return f"Read from {named} {how}:"


def timeText(item, pages, seconds):
	"""Said before a long scanned document is read from its pictures: how many pages and about how long."""
	total = int(round(pages * max(0.5, seconds)))
	if total < 90:
		said = f"about {max(1, total)} seconds"
	else:
		said = f"about {int(round(total / 60.0))} minutes"
	return (f"{item.name} has {pages} scanned pages; reading them from their pictures may take {said}. Press Escape to "
		"stop.")


def where(target):
	"""The picture a target is, in words: "Beach day.jpg", "picture 2 of Report.docx", "page 3 of Scan.pdf"."""
	if target.page is not None:
		return f"page {target.page} of {target.item.name}"
	if target.block is not None:
		return f"picture {target.index} of {target.item.name}"
	return target.item.name


def noSuchPicture(item, number, count):
	if number == -1 or not count:
		return f"{item.name} has no pictures VisionClaw can take out of it."
	return (f"{item.name} has {count} picture{'s' if count != 1 else ''}; there is no picture {number}. Say list the pictures to "
		"hear them.")


def noSuch(item, what, number, count):
	"""Said where a file has no chart or equation of that number."""
	if not count:
		return f"{item.name} has no {what}s."
	return f"{item.name} has {count} {what}{'s' if count != 1 else ''}; there is no {what} {number}."


def noOcrText(where):
	return (f"NVDA's OCR is not available here, so the words in {where} cannot be read by OCR. Ask what it says, and the "
		"model that sees reads it, which can be wrong.")


def noTextText(where):
	return f"OCR read no text in {where}."


def noEquationText(where):
	return f"The model found no equation in {where}."


PAGE_HINT = "Say read the equation as a page to have it on a page of its own."
NO_EQUATION_YET = "No equation was read in this chat yet. Say read equation and its number first."


def pageOpenedText(title):
	return f"{title} is open as a page. Press Escape to close the page."


_EXTREMES = re.compile(r"\b(?:highest|lowest|biggest|largest|smallest|most|least|max|maximum|min|minimum|peak|top\s+value|"
	r"bottom\s+value|best|worst)\b", re.IGNORECASE)
_TRENDING = re.compile(r"\b(?:trend|trends|going\s+up|going\s+down|up\s+or\s+down|rising|falling|rises|falls|rise|fall|"
	r"increase|increasing|decrease|decreasing|grow|growing|shrink|shrinking|change|changes)\b", re.IGNORECASE)


def chartText(chart, message):
	"""A chart's answer from its own data, as much of it as the message asks: the highest and lowest, the way each
	series goes, or all of it. A pie chart is always said whole: its shares are what it says."""
	from .documents import charts
	asksExtremes, asksTrend = bool(_EXTREMES.search(message or "")), bool(_TRENDING.search(message or ""))
	if chart.kind in ("pie", "doughnut") or not chart.series or not (asksExtremes or asksTrend):
		return charts.chartAnswer(chart)
	lines = ["From the chart's data: " + chart.summary()]
	facts = charts.seriesFacts(chart)
	if asksExtremes:
		lines.append(charts.extremesText(chart) if len(facts) > 1 else charts.seriesText(chart, facts[0]))
	if asksTrend:
		lines.extend(charts.seriesText(chart, one) for one in facts)
	lines.append("Say what does the chart show for all of its numbers.")
	return "\n".join(lines)


def equationHtml(markup, title, line):
	"""A page for one equation: its title, its MathML for NVDA's math speech, and its line and LaTeX as text. The MathML
	is plain code's own or a file's cleaned (mathml.cleanMathml); every other text is escaped."""
	import html
	from .documents import mathml
	clean = mathml.cleanMathml(markup) if markup else ""
	latex = mathml.latexOf(clean) if clean else ""
	parts = [f"<h1>{html.escape(title)}</h1>"]
	if clean:
		parts.append(f"<p>{clean}</p>")
	parts.append(f"<p>In one line: {html.escape(line or '')}</p>")
	if latex:
		parts.append(f"<p>As LaTeX: <code>{html.escape(latex)}</code></p>")
	return "\n".join(parts)


def cannotSee(chosen, seeing):
	"""Said where the model chosen for the chat takes in no pictures: which models on this computer do."""
	from .catalog import displayName
	text = f"{displayName(chosen)}, the model chosen for the chat, does not take in pictures, so it cannot look at one."
	if seeing:
		names = [displayName(entry) for entry in seeing[:3]]
		text += " These models on this computer do: " + chatdocs._joined(names) + ". Choose one in the Model list."
	else:
		text += " No model on this computer that sees pictures is downloaded; the models window (NVDA+Alt+M) gets one."
	return text


def question(message, target, read="", chart=False):
	"""The question put to the model that sees, with one picture: the user's own words, each part with the rule of its
	kind (claw/pictures.py), and what OCR read in the picture, which is exact where the picture is unclear."""
	parts = picturesModule.pieces(message) or [(picturesModule.DESCRIBE, message)]
	lines = []
	for kind, words in parts:
		if chart and kind == picturesModule.DESCRIBE:
			kind = picturesModule.CHART
		lines.append(words if len(parts) == 1 else f"- {words}")
		rule = picturesModule.RULES.get(kind)
		if rule:
			lines.append(rule)
	if target.block is not None and (target.block.text or "").strip():
		lines.append(f"The file describes this picture as: {target.block.text.strip()}")
	if read.strip():
		lines.append("The words OCR read in the picture, exactly as they are written, which are right where the picture is "
			"unclear:\n" + read.strip())
	lines.append("Answer only from the picture and those words. Where the picture does not show something, say that it "
		"does not.")
	return "\n".join(lines)


MISSED_QUESTION = ("This is a part of a page that OCR could not read. Read any words in it exactly as they are written, "
	"and say in one sentence what is drawn in it. Do not guess.")
EQUATION_QUESTION = ("Write the equation in this picture as LaTeX, exactly as it is written, without dollar signs. Where "
	"there is no equation, leave the answer empty.")
LATEX_SCHEMA = {"type": "object", "properties": {"latex": {"type": "string", "maxLength": 400}}, "required": ["latex"]}


def ocrText(lines):
	"""What OCR read, a line of the picture to a line of text."""
	out = []
	for line in lines or ():
		words = [str(word.get("text", "")).strip() for word in line if isinstance(word, dict)]
		said = " ".join(word for word in words if word)
		if said:
			out.append(said)
	return "\n".join(out)


def _boxes(lines):
	for line in lines or ():
		words = [word for word in line if isinstance(word, dict)]
		if not words:
			continue
		try:
			left = min(int(word["x"]) for word in words)
			top = min(int(word["y"]) for word in words)
			right = max(int(word["x"]) + int(word["width"]) for word in words)
			bottom = max(int(word["y"]) + int(word["height"]) for word in words)
		except (KeyError, TypeError, ValueError):
			continue
		yield left, top, right, bottom


def missed(image, lines):
	"""The parts of a picture of a page that have ink and that OCR read no words in, as (left, top, right, bottom) in its
	pixels, the largest first, at most MISSED_MOST: a drawing, a photo, a stamp, handwriting. By plain code, from the
	pixels: the page is cut into cells, a cell with dark pixels is ink, the lines OCR read are taken away with a margin
	of a line's height, and what is left is joined into parts. A part smaller than MISSED_SHARE of the page is left out."""
	width, height = image.size
	if not width or not height:
		return []
	cell = max(8, min(width, height) // 60)
	cols, rows = max(1, width // cell), max(1, height // cell)
	small = image.convert("L").resize((cols, rows))
	pixels = small.load()
	covered = [[False] * cols for _row in range(rows)]
	for left, top, right, bottom in _boxes(lines):
		margin = max(cell, (bottom - top))
		for row in range(max(0, (top - margin) // cell), min(rows, (bottom + margin) // cell + 1)):
			for col in range(max(0, (left - margin) // cell), min(cols, (right + margin) // cell + 1)):
				covered[row][col] = True
	ink = {(row, col) for row in range(rows) for col in range(cols) if pixels[col, row] < 235 and not covered[row][col]}
	parts, seen = [], set()
	for start in sorted(ink):
		if start in seen:
			continue
		group, todo = [], [start]
		seen.add(start)
		while todo:
			row, col = todo.pop()
			group.append((row, col))
			for down in (-2, -1, 0, 1, 2):
				for across in (-2, -1, 0, 1, 2):
					near = (row + down, col + across)
					if near in ink and near not in seen:
						seen.add(near)
						todo.append(near)
		top = min(row for row, _col in group)
		bottom = max(row for row, _col in group) + 1
		left = min(col for _row, col in group)
		right = max(col for _row, col in group) + 1
		if bottom - top < 3 or right - left < 3:
			continue
		if (bottom - top) * (right - left) < MISSED_SHARE * rows * cols:
			continue
		parts.append((left * cell, top * cell, min(width, right * cell), min(height, bottom * cell)))
	parts.sort(key=lambda box: -(box[2] - box[0]) * (box[3] - box[1]))
	return parts[:MISSED_MOST]


def crop(image, box, margin=12):
	left, top, right, bottom = box
	width, height = image.size
	return image.crop((max(0, left - margin), max(0, top - margin), min(width, right + margin), min(height, bottom + margin)))


def seenText(read, parts, model_=None):
	"""A scanned page's words as the chat keeps them: what OCR read, then what the model read in each part OCR missed,
	each said to be the model's."""
	lines = [line for line in str(read or "").split("\n") if line.strip()]
	for said in parts:
		said = " ".join(str(said or "").split())
		if said:
			lines.append(f"A part OCR could not read, read by the model from the picture, which can be wrong: {said}")
	return "\n".join(lines)


SEEN = "read from the picture of the page"


def pageRead(doc, number, text):
	"""The SCANNED block of a page given the words read from its picture, with a place that says so. Returns the block, or
	None where the page has no such block."""
	for block in doc.blocks:
		if block.kind == model.SCANNED and block.address.page == number:
			block.text = text.strip() or f"Page {number} is a picture of a page; nothing could be read in it."
			block.address = Address(page=number, label=block.address.label, headings=block.address.headings, seen=SEEN)
			block.extra["read"] = True
			return block
	return None


def unreadPages(item, pages=None):
	"""The scanned pages of an attached PDF not read from their pictures yet, of those asked for (None: all)."""
	found = []
	for block in item.doc.of(model.SCANNED):
		number = block.address.page
		if block.extra.get("read") or number is None:
			continue
		if pages is None or number in pages:
			found.append(number)
	return found


def pagesFor(found, files):
	"""Which scanned pages of which files a message needs read from their pictures first: {Attached: [pages]}. A page read
	aloud needs that page, the whole file needs all; a question, a summary or "where does it mention" needs every page."""
	need = {}
	if found is not None and found.kind == chatdocs.READ and found.file is not None:
		kind, value = found.part or (chatdocs.WHOLE, None)
		if kind == chatdocs.PAGE:
			total = found.file.doc.info.get("pages") or 0
			number = total if value == -1 else value
			pages = unreadPages(found.file, [number])
		elif kind == chatdocs.WHOLE:
			pages = unreadPages(found.file)
		else:
			pages = []
		if pages:
			need[found.file] = pages
		return need
	if found is not None and found.kind in (chatdocs.LIST, chatdocs.COUNT, chatdocs.DETACH, chatdocs.ATTACH, chatdocs.WHERE,
			chatdocs.NEXT, chatdocs.NO_FILE):
		return need
	for item in files:
		pages = unreadPages(item)
		if pages:
			need[item] = pages
	return need


# --- A chart in a picture, asked in parts (claw/windowlearn.py's questions, one at a time) ---

_NUMBER_WRITTEN = re.compile(r"\d+(?:[.,:]\d+)*")


def numbersOf(text):
	"""The numbers written in a text, as written, without a thousands comma: "1,200" is "1200", "10:45" stays "10:45"."""
	return [re.sub(r"(?<=\d),(?=\d{3}\b)", "", number) for number in _NUMBER_WRITTEN.findall(str(text or ""))]


def unread(text, read, asked=""):
	"""The numbers of a model's text about a picture that OCR did not read in it, nor the user's message holds, in order:
	those were read by eye."""
	have = set(numbersOf(" ".join(read) if isinstance(read, (list, tuple)) else read)) | set(numbersOf(asked))
	found = []
	for number in numbersOf(text):
		if number not in have and number not in found:
			found.append(number)
	return found


def byEyeText(numbers):
	"""The line after a model's answer about a picture that names numbers OCR did not read."""
	if not numbers:
		return ""
	said = numbers[0] if len(numbers) == 1 else ", ".join(numbers[:-1]) + " and " + numbers[-1]
	if len(numbers) == 1:
		return f"The number {said} was read by eye by the model and not confirmed by OCR."
	return f"The numbers {said} were read by eye by the model and not confirmed by OCR."


# The line VisionClaw puts before an answer read from a picture (head), as the model may copy it from an earlier turn.
_HEAD_LINE = re.compile(r"^\s*(?:Read from (?:the )?picture\b[^\n]*|Page \d+ of [^\n]*, read from the picture of the page\b[^\n]*)"
	r":\s*(?:\n|$)")


class HeadGuard:
	"""A model's answer about a picture, with a first line that copies VisionClaw's own head ("Read from the picture ... by
	the model:") left out: plain code says that line itself. Found on 2026-12-16 with Qwen4 35B A3B (tests/live_chatpics.py):
	asked a second question about a chart picture, it began with that line, so it was said twice. Held only until the first
	line is complete, or 160 characters."""

	def __init__(self):
		self._held = ""
		self._deciding = True

	def feed(self, text):
		if not self._deciding:
			return text
		self._held += str(text or "")
		lead = self._held.lstrip()
		if not lead or "Read from the picture".startswith(lead[:21]) or re.match(r"Page \d*", lead) and "\n" not in lead:
			if "\n" not in lead and len(lead) < 160:
				return ""
		self._deciding = False
		out, self._held = self._held, ""
		found = _HEAD_LINE.match(out)
		return out[found.end():] if found else out

	def finish(self):
		if not self._deciding:
			return ""
		self._deciding = False
		out, self._held = self._held, ""
		found = _HEAD_LINE.match(out)
		return out[found.end():] if found else out


def chartLines(answers, read):
	"""What the model that sees said of a chart in a picture, a number marked where OCR did not read it; no number is
	worked out from it. A line without numbers is the model's like the rest, which the first line says."""
	from . import windowlearn
	lines = []
	kind = (answers.get("kind") or {}).get("kind") if isinstance(answers.get("kind"), dict) else None
	if kind and kind != "other":
		lines.append(f"It shows {'an' if kind[:1] in 'aeiou' else 'a'} {kind} chart, as the model sees it, which can be wrong.")
	else:
		lines.append("It shows a chart, as the model sees it, which can be wrong.")
	for key, wording in (("title", "Its title is {}"), ("across", "Along the bottom: {}"), ("up", "Along the side: {}"),
			("series", "It shows: {}"), ("highest", "The highest value: {}"), ("lowest", "The lowest value: {}")):
		text, _confirmed = windowlearn.checkedText(answers.get(key), read)
		if text:
			lines.append(wording.format(text) + (", read by eye and not confirmed." if unread(text, read) else "."))
	trend = (answers.get("trend") or {}).get("trend") if isinstance(answers.get("trend"), dict) else None
	if trend and trend in windowlearn.TRENDS[:-1]:
		lines.append(f"From left to right the values are {trend}.")
	lines.append("A number read from a picture can be wrong; where the chart came from a document, its own data is exact.")
	return lines


def explainQuestion(message, latex, line):
	return (f"{message}\n\nThe equation, as LaTeX: {latex}\nThe same, in one line: {line}\nExplain it in plain words, step by "
		"step, for someone who hears it. Say what each letter stands for only where the file or the user says it.")
