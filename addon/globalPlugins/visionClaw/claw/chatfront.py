# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the web page or document already open, attached to the VisionClaw chat (Group 8b, idea 8 of
# docs/PLAN-chatbot.md), as plain logic. "Discuss this page" attaches the web page in the user's browser, or the Word or
# LibreOffice Writer document in front, read through NVDA: what was in front when the chat was opened with NVDA+Alt+Q,
# remembered then and read only when the user asks (frontreader.py), made a document of the chat's own model
# (claw/documents/onscreen.py), and attached like a file, so that every question, summary, part read aloud and list of
# Phase 2b works on it.
#
# What the user's own message asks is read here by plain code (wish): only attach it, or attach it and answer what the rest
# of the message asks, which the file reader of Phase 2b reads (chatdocs.wish) with the page named as "the document".
# Never a message that works the page (save, print, click, type, scroll, open, close: Phase 6's), one about its controls
# (links, buttons, fields: Phase 6's explore_page), one about its spelling or accessibility (Group 8a's, which need a file),
# a how-question about NVDA, nor "this document" or "this page" where an attached file is what the words more likely mean.
# Only the user's own message is read: never a line of a page or a document. No NVDA imports.

import re

from . import host

# What was in front when the chat was opened: a web page or another document in NVDA's browse mode (a PDF in a browser or
# in Acrobat too); a Word document; a LibreOffice Writer document; another document NVDA reads as text (Notepad).
PAGE, WORD, WRITER, TEXT = "page", "word", "writer", "text"
# What a message asks: only attach it, or attach it and answer what the rest asks.
ATTACH, ASK = "attach", "ask"
# What the words name: a web page (or the browser), Word, Writer, a document, or a page without saying which.
NAMES_WEB, NAMES_WORD, NAMES_WRITER, NAMES_DOC, NAMES_PAGE = "web", "word", "writer", "document", "page"
# The noun the rest names the attached page with, which the file reader of Phase 2b reads as the attached file.
AS_DOCUMENT = "the document"


class Wish:
	"""What a message asks of the page or document in front. kind: ATTACH or ASK. whole: the whole page, its menus and
	banners too. rest: what more the message asks, in words the file reader of Phase 2b reads (chatdocs.wish), the page
	named as "the document"; "" for ATTACH. bare: the same with "of the document" taken off, which that reader reads better
	for a list ("list the headings"). question: what more it asks, for the model, the page named as "the page" or "the
	document". names: what the words name (NAMES_*). message: the user's own words."""

	__slots__ = ("kind", "whole", "rest", "bare", "question", "names", "message", "again")

	def __init__(self, kind, whole=False, rest="", bare="", question="", names=NAMES_PAGE, message="", again=False):
		self.kind = kind
		self.whole = bool(whole)
		self.rest = rest
		self.bare = bare
		self.question = question
		self.names = names
		self.message = message
		self.again = bool(again)

	def __repr__(self):
		return f"Wish({self.kind}, whole={self.whole}, rest={self.rest!r})"


def described(found):
	"""What was read, as plain data: for the tests and the evaluation script, never for the user."""
	if found is None:
		return None
	return {"kind": found.kind, "whole": found.whole, "rest": found.rest, "names": found.names}


# --- The words ---

_LEAD = (r"^\W*(?:(?:please|ok(?:ay)?|so|now|hey|hi|well|and|alright|right)[,\s]+)*"
	r"(?:(?:let'?s|let\s+us|can\s+we|could\s+we|shall\s+we|should\s+we|we\s+should|i\s+want\s+to|i\s+wanna|i'?d\s+like\s+to|"
	r"i\s+would\s+like\s+to|i\s+need\s+to|can\s+you|could\s+you|would\s+you|will\s+you|please)\s+)*")
_DET = r"(?:this|that|the|my|our)"
# Words between the determiner and the noun: whole, entire and full ask for all of a page (WHOLE_ADJ).
_ADJ = r"(?:(?:whole|entire|full|current|open|opened|same)\s+)?"
_WHOLE_ADJ = re.compile(r"\b(?:whole|entire|full)\s+(?:web\s*)?(?:page|site|website)\b", re.IGNORECASE)
_BROWSERS = (r"(?:(?:my|the)\s+)?(?:web\s+)?(?:browser|chrome|google\s+chrome|firefox|mozilla\s+firefox|edge|microsoft\s+edge|"
	r"brave|opera|vivaldi)")
_APPS = r"(?:(?:microsoft\s+)?word|(?:libreoffice\s+)?writer|libreoffice|open\s*office|notepad|wordpad)"
_WEB_NOUN = (r"(?:web\s*page|webpage|web\s*site|website|site|article|blog\s+post|news\s+article|news\s+story|"
	r"(?:browser\s+)?tab)")
_DOC_NOUN = r"(?:document|doc|essay|letter|report)"
_IAM = r"(?:i'?m|i\s+am|i\s+was|i'?ve\s+been|that\s+i'?m)"

# The words that point at what is in front, strongest first; each with what it names.
_POINTERS = [
	# Where the page is: "the page I'm on", "the article I'm reading", "the page in my browser", "what I have open in Chrome".
	(re.compile(rf"\b{_DET}\s+{_ADJ}(?:web\s*)?(?:page|article|site|website|tab)\s+{_IAM}\s+(?:on|reading|looking\s+at|viewing|"
		r"in|at)\b", re.IGNORECASE), NAMES_WEB),
	(re.compile(rf"\b{_DET}\s+{_ADJ}(?:web\s*)?(?:page|article|site|website|tab)\s+(?:in|on|from)\s+{_BROWSERS}\b",
		re.IGNORECASE), NAMES_WEB),
	(re.compile(rf"\bwhat\s+(?:i\s+have|i'?ve\s+got|i'?m\s+reading|is|'s)\s+(?:open\s+)?(?:in|on)\s+{_BROWSERS}\b", re.IGNORECASE),
		NAMES_WEB),
	# Where the document is: "the document I have open in Word", "the essay I'm writing in Word", "my Writer document".
	(re.compile(rf"\b{_DET}\s+{_ADJ}(?:{_APPS}\s+)?{_DOC_NOUN}\s+(?:i\s+have|i'?ve\s+got)\s+open(?:\s+(?:in|on)\s+{_APPS})?\b",
		re.IGNORECASE), NAMES_DOC),
	(re.compile(rf"\b{_DET}\s+{_ADJ}(?:{_APPS}\s+)?{_DOC_NOUN}\s+{_IAM}\s+(?:in|writing|editing|working\s+on|reading|typing)"
		rf"(?:\s+(?:in|on)\s+{_APPS})?\b", re.IGNORECASE), NAMES_DOC),
	(re.compile(rf"\b{_DET}\s+{_DOC_NOUN}\s+(?:in|from)\s+(?:front|{_APPS})\b", re.IGNORECASE), NAMES_DOC),
	(re.compile(rf"\b(?:my|the|this|that)\s+{_APPS}\s+(?:document|doc|file)\b", re.IGNORECASE), NAMES_DOC),
	(re.compile(rf"\bwhat\s+(?:i\s+have|i'?ve\s+got|is|'s)\s+(?:open\s+)?in\s+{_APPS}\b", re.IGNORECASE), NAMES_DOC),
	(re.compile(rf"\bwhat\s+i'?m\s+(?:writing|working\s+on)(?:\s+in\s+{_APPS})?\b", re.IGNORECASE), NAMES_DOC),
	(re.compile(r"\b(?:the|this|my)\s+(?:open|opened|current)\s+(?:document|doc)\b", re.IGNORECASE), NAMES_DOC),
	# A web page by its noun: "this article", "this website", "the web page".
	(re.compile(rf"\b{_DET}\s+{_ADJ}{_WEB_NOUN}\b", re.IGNORECASE), NAMES_WEB),
	# A page without saying which: "this page", "the whole page"; never "page 3", "the next page", "the home page".
	(re.compile(rf"\b{_DET}\s+{_ADJ}page\b(?!\s*\d)", re.IGNORECASE), NAMES_PAGE),
	# A document without saying which: "this document", only where no file is attached (wish).
	(re.compile(r"\b(?:this|that)\s+(?:document|doc)\b", re.IGNORECASE), NAMES_DOC),
]
# Which of the words name a program: then they must fit what was in front (mismatch).
_NAMES_WORD = re.compile(r"\b(?:microsoft\s+)?word\b(?!\s*(?:count|for\s+word|by\s+word))", re.IGNORECASE)
_NAMES_WRITER = re.compile(r"\b(?:libreoffice|writer|open\s*office)\b", re.IGNORECASE)
_NAMES_BROWSER = re.compile(rf"\b(?:web\s*page|webpage|web\s*site|website|{_BROWSERS})\b", re.IGNORECASE)

# What leaves a message alone: working the page or the document (Phase 6's, Phase 7's), its controls (Phase 6's
# explore_page and list_items), its spelling, grammar or accessibility (Group 8a's, which need a file), translating (idea 11),
# a how-question about NVDA, and whether a site is safe.
_WORKS = re.compile(
	r"\b(?:save|print|reload|refresh|scroll|open|close|click|press|tap|type|enter|fill(?:\s+(?:in|out))?|select|copy|cut|"
	r"paste|bookmark|zoom|go\s+(?:to|back|forward|down|up)|navigate|explore|describe|check|spell[- ]?check|proofread|translate|"
	r"share|download|upload|e-?mail|send|post|delete|edit|rename|move|format|subscribe|sign\s+(?:in|out|up)|log\s+(?:in|out)|"
	r"buy|order|maximi[sz]e|minimi[sz]e|switch\s+to|turn)\b", re.IGNORECASE)
_TOPICS = re.compile(
	r"\b(?:links?|buttons?|fields?|forms?|landmarks?|images?|pictures?|photos?|graphics?|controls?|check\s*box(?:es)?|"
	r"radio\s+buttons?|combo\s*box(?:es)?|menus?|tabs?|tables?|spelling|typos?|grammar|misspell\w*|accessib\w*|alt\s+text|"
	r"screen\s*reader|safe|secure|legit\w*|scam|trust\w*|cookies?|ads?|adverts?|pop-?ups?)\b", re.IGNORECASE)
_HOW = re.compile(r"^\W*(?:how\s+(?:do|can|could|would|should|to|does)|how'?d)\b|\bwith\s+nvda\b|\bin\s+browse\s+mode\b",
	re.IGNORECASE)
# The words that ask for all of a page, taken off before the other checks ("menus and all" names no menu to work).
_WHOLE_WORDS = re.compile(
	r",?\s*(?:menus\s+and\s+all|(?:including|with)\s+(?:the\s+|its\s+)?(?:menus?|navigation|links|banners?|everything|"
	r"header\s+and\s+footer)|and\s+everything(?:\s+on\s+it)?|all\s+of\s+it)\b", re.IGNORECASE)

# Attaching only: a verb of attaching or discussing right before the words that point at it, and nothing more asked.
_ATTACH_VERBS = (r"(?:discuss|talk\s+(?:about|over)|chat\s+about|go\s+over|look\s+over|go\s+through|attach|add|bring|pull|"
	r"load|use|import|grab|include|put|read)")
_AFTER = (r"(?:\s+(?:to|into|in|with|onto)\s+(?:the|this|our|my)\s+(?:chat|conversation)|\s+here|\s+together|\s+with\s+me|"
	r"\s+for\s+me|\s+now|\s+please|\s+for\s+a\s+bit|\s+again)*")
# What is said after the attaching, which the rest of the message asks: "discuss this page and tell me who wrote it".
_JOIN = re.compile(r"^\s*(?:[,:;.!?-]+\s*(?:and\s+(?:then\s+)?|then\s+)?|(?:and\s+(?:then\s+)?|then\s+))(?P<rest>\S.*)$",
	re.IGNORECASE | re.DOTALL)
_AGAIN = re.compile(r"\b(?:again|afresh|anew|once\s+more|refresh(?:ed)?|re-?read|the\s+latest)\b", re.IGNORECASE)

# Asking for a summary in words the file reader of Phase 2b reads otherwise ("what is this page about?").
_ABOUT = re.compile(r"^\W*(?:so\s+)?(?:what(?:'?s|\s+is|\s+are)|tell\s+me\s+what)\s+(?:the\s+)?POINT\s+(?:is\s+|are\s+)?"
	r"(?:all\s+|mainly\s+|really\s+)?about\W*$", re.IGNORECASE)
_GIST = re.compile(r"\b(?:gist|tl\s*;?\s*dr|short\s+summary|brief\s+summary|quick\s+summary|in\s+a\s+nutshell)\b",
	re.IGNORECASE)
_POINTS = re.compile(r"\b(?:main\s+points?|key\s+points?|overview|rundown|highlights|main\s+ideas?|key\s+ideas?|"
	r"takeaways?)\b", re.IGNORECASE)
# A file attached whose own pages "this page" may mean: a PDF, a word-processed document, a presentation.
_PAGED = ("pdf", "docx", "doc", "odt", "rtf", "pptx", "ppt", "odp")


def _clean(text):
	return " ".join(str(text or "").split())


def _pointer(words, files):
	"""(the match of the words that point at what is in front, what they name), or (None, None)."""
	for pattern, names in _POINTERS:
		found = pattern.search(words)
		if found is not None:
			return found, names
	return None, None


def _attachedFile(files):
	"""Whether a file of the user's is attached (not a page read through NVDA)."""
	return any(not isFront(item) for item in files or ())


def _pagedFile(files):
	return any(not isFront(item) and str(getattr(getattr(item, "doc", None), "kind", "") or "").lower() in _PAGED
		for item in files or ())


def wish(message, files=(), front=PAGE):
	"""What the user's own message asks of the page or document in front, or None where it is not this idea's. files: the
	files attached already (claw/chatdocs.Attached); front: what was in front when the chat was opened (PAGE, WORD, WRITER,
	TEXT, or None where nothing was: the words are read the same, and the turn says that nothing was in front)."""
	words = _clean(message)
	if not words:
		return None
	files = list(files or ())
	whole = bool(_WHOLE_WORDS.search(words) or _WHOLE_ADJ.search(words))
	plain = _WHOLE_WORDS.sub("", words)
	found, names = _pointer(plain, files)
	if found is None:
		return None
	pointer = found.group(0)
	# What the message does or asks besides the words that point at the page ("the document I have open" opens nothing).
	besides = plain[:found.start()] + " " + plain[found.end():]
	if _HOW.search(plain) or _WORKS.search(besides) or _TOPICS.search(besides):
		return None
	attaching = re.match(rf"{_LEAD}(?P<verb>{_ATTACH_VERBS})\s+{re.escape(pointer)}{_AFTER}(?P<tail>.*)$", plain,
		re.IGNORECASE | re.DOTALL)
	if attaching is not None and attaching.group("verb").lower() == "read" and not re.search(
			r"\b(?:into|to|in)\s+(?:the|this|our|my)\s+(?:chat|conversation)\b", plain, re.IGNORECASE):
		# "Read this page" reads it aloud; only "read this page into the chat" attaches it.
		attaching = None
	bare = names in (NAMES_PAGE, NAMES_DOC) and not re.search(_WEB_NOUN, pointer, re.IGNORECASE) \
		and not _NAMES_BROWSER.search(plain) and not re.search(_APPS, pointer, re.IGNORECASE) \
		and not re.search(r"\b(?:open|opened|current)\b", pointer, re.IGNORECASE)
	if attaching is None and bare:
		# "This document" with a file attached, "this page" with a file of pages attached: the file's (Phase 2b).
		if names == NAMES_DOC and _attachedFile(files):
			return None
		if names == NAMES_PAGE and _pagedFile(files):
			return None
	named = _namesOf(plain, names)
	again = bool(_AGAIN.search(plain))
	if attaching is not None:
		tail = attaching.group("tail")
		if not tail.strip(" \t.!?"):
			return Wish(ATTACH, whole, names=named, message=words, again=again)
		joined = _JOIN.match(tail)
		if joined is None:
			return None
		rest = joined.group("rest")
		return _asking(rest, whole, named, words, again)
	return _asking(plain, whole, named, words, again)


def _namesOf(words, names):
	if _NAMES_BROWSER.search(words):
		return NAMES_WEB
	if _NAMES_WRITER.search(words):
		return NAMES_WRITER
	if _NAMES_WORD.search(words):
		return NAMES_WORD
	return names


def _asking(text, whole, names, message, again):
	"""A Wish of ASK for what the words ask besides attaching: the page named as "the document" for the file reader, and as
	"the page" or "the document" for the model. Every pointing phrase in the words is named so."""
	text = _clean(text)
	noun = "the page" if names in (NAMES_WEB, NAMES_PAGE) else "the document"
	rest, question = text, text
	for pattern, _names in _POINTERS:
		rest = pattern.sub(AS_DOCUMENT, rest)
		question = pattern.sub(noun, question)
	marked = rest.replace(AS_DOCUMENT, "POINT")
	if _ABOUT.match(marked) or _GIST.search(rest):
		rest = f"give me the gist of {AS_DOCUMENT}"
	elif _POINTS.search(rest) or re.search(r"\b(?:summari[sz]e|sum\s+up|summary)\b", rest, re.IGNORECASE):
		rest = f"summarize {AS_DOCUMENT}" if not re.search(r"\b(?:short|brief|quick)\b", rest, re.IGNORECASE) else \
			f"give me the gist of {AS_DOCUMENT}"
	bare = re.sub(rf"\s+(?:of|in|on|from)\s+{AS_DOCUMENT}\b", "", rest, flags=re.IGNORECASE)
	return Wish(ASK, whole, rest=rest, bare=bare, question=question, names=names, message=message, again=again)


def then(found, item):
	"""What the rest of a message asks of the attached page, as the file reader of Phase 2b reads it (chatdocs.Wish), with
	the page as its file; None where it is a question the model answers from the page's passages, or nothing more is
	asked."""
	if found is None or found.kind != ASK:
		return None
	from . import chatdocs
	for words in (found.rest, found.bare):
		if not words:
			continue
		got = chatdocs.wish(words, [item])
		if got is not None and got.kind not in (chatdocs.ATTACH, chatdocs.DETACH, chatdocs.NO_FILE, chatdocs.ASK):
			got.file = item
			got.named = True
			return got
	return None


def thenKind(found, item):
	"""What the rest asks, in one word: summary, read, list, count, mentions, question, or None for nothing more. For the
	tests and the evaluation script."""
	if found is None or found.kind != ASK:
		return None
	got = then(found, item)
	if got is None:
		return "question"
	from . import chatdocs
	return {chatdocs.SUMMARY: "summary", chatdocs.READ: "read", chatdocs.NEXT: "read", chatdocs.LIST: "list",
		chatdocs.COUNT: "count", chatdocs.MENTIONS: "mentions", chatdocs.WHERE: "question"}.get(got.kind, "question")


# --- What was in front, in words ---

_APP_NAMES = {
	"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera", "vivaldi": "Vivaldi",
	"iexplore": "Internet Explorer", "acrord32": "Acrobat Reader", "acrobat": "Acrobat", "thunderbird": "Thunderbird",
	"outlook": "Outlook", "winword": "Word", "soffice": "LibreOffice", "notepad": "Notepad", "wordpad": "WordPad",
	"sumatrapdf": "SumatraPDF", "foxitpdfreader": "Foxit PDF Reader", "kindle": "Kindle", "thorium": "Thorium Reader"}
_BROWSER_APPS = ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "iexplore", "chromium", "waterfox", "librewolf",
	"thorium")
_TITLE_ENDS = re.compile(
	r"(?:\s+[-–—]\s+(?:compatibility\s+mode|read-only|protected\s+view|personal|work|profile\s+\d+))*"
	r"\s+[-–—]\s+(?:microsoft\s+word|word|libreoffice\s+writer|libreoffice|google\s+chrome|chrome|mozilla\s+firefox|"
	r"firefox|microsoft\W*edge|edge|brave|opera|vivaldi|notepad|wordpad)\s*$", re.IGNORECASE)
if host.LINUX:
	from ..onlinux import appnames
	_APP_NAMES.update(appnames.PROPER)
	_BROWSER_APPS += appnames.BROWSERS
	_TITLE_ENDS = re.compile(_TITLE_ENDS.pattern.replace("|notepad|", "|notepad|chromium|pluma|gedit|text\\s+editor|mousepad|kwrite|kate|"), re.IGNORECASE)


def appName(app):
	"""A program's name as people say it, from NVDA's name of its app module."""
	app = str(app or "").strip()
	return _APP_NAMES.get(app.lower(), app[:1].upper() + app[1:] if app else "")


def titleOf(windowTitle, kind=PAGE):
	"""A window's title without the program's own name at its end: "Report.docx - Word" is Report.docx."""
	title = _clean(windowTitle).replace("​", "")
	for _ in range(3):
		shorter = _TITLE_ENDS.sub("", title)
		if shorter == title:
			break
		title = shorter
	return title.strip()


def kindWords(front):
	"""What it is, in a few words: "web page", "Word document", "LibreOffice Writer document", "document"."""
	kind = (front or {}).get("kind")
	app = str((front or {}).get("app") or "").lower()
	if kind == PAGE:
		return "web page" if app in _BROWSER_APPS or not app else "document"
	if kind == WORD:
		return "Word document"
	if kind == WRITER:
		return "LibreOffice Writer document"
	return "document"


def frontWords(front):
	"""What was in front, said as a person says it: "the web page Winter boots sale, in Chrome", "the Word document
	Report.docx"."""
	front = front or {}
	kind = front.get("kind")
	title = _clean(front.get("title")) or ""
	words = kindWords(front)
	said = f"the {words} {title}".rstrip() if title else f"the {words}"
	app = appName(front.get("app"))
	if kind in (PAGE, TEXT) and app:
		said += f", in {app}"
	return said


def _capital(text):
	return text[:1].upper() + text[1:]


NOTHING_IN_FRONT = ("No web page or document was in front when you opened the chat. Go to the page or the document, press "
	"NVDA+Alt+Q there to come back to the chat, and say it again. To discuss a file, attach it with Control+O.")
NOT_READY = "NVDA has not finished reading the page yet. Wait a moment, then say it again."
STOPPED = "Stopped reading it; nothing was attached."
NOTHING_READ = "NVDA gave no words for {what}, so nothing was attached."
WRITER_NOTE = ("If this is not all of the document, save it and attach the saved file with Control+O: a saved file is read "
	"whole.")
MISMATCH = ("What was in front when you opened the chat was {what}, not {asked}. Go to {asked} you mean, press NVDA+Alt+Q "
	"there, and say it again.")
NOT_A_FILE = ("{name} was read through NVDA from what {app} shows, so VisionClaw has no file of it to change or check. Save "
	"it as a file, attach the file with Control+O, and ask again.")


def gone(front):
	"""The sentence said where what was in front is no longer there."""
	return (f"{_capital(frontWords(front))} is no longer open where it was. Go to it, press NVDA+Alt+Q there, and say it "
		"again.")


def nothingRead(front):
	return NOTHING_READ.format(what=frontWords(front))


def mismatch(found, front):
	"""Where the words name a web page or a program, and what was in front is something else: the sentence that says so;
	"" where they fit (or name nothing particular)."""
	if found is None or not front:
		return ""
	kind = front.get("kind")
	page = kind == PAGE and kindWords(front) == "web page"
	asked = ""
	if found.names == NAMES_WEB and not page:
		asked = "a web page"
	elif found.names == NAMES_WORD and kind != WORD:
		asked = "a Word document"
	elif found.names == NAMES_WRITER and kind != WRITER:
		asked = "a LibreOffice Writer document"
	if not asked:
		return ""
	return MISMATCH.format(what=frontWords(front), asked=asked).replace("Go to a ", "Go to the ")


# --- The page as an attached file ---

def isFront(item):
	"""Whether an attached item was read through NVDA from what was in front (no file of the user's)."""
	doc = getattr(item, "doc", None)
	return bool(doc is not None and isinstance(getattr(doc, "info", None), dict) and doc.info.get("front"))


def frontOf(item):
	return dict(item.doc.info.get("front") or {}) if isFront(item) else {}


def sameFront(item, front):
	"""Whether an attached item is the page or document in front, read before: the same kind and address, or, without one,
	the same title in the same program."""
	if not isFront(item) or not front:
		return False
	mine = frontOf(item)
	if mine.get("kind") != front.get("kind"):
		return False
	if mine.get("address") and front.get("address"):
		return mine["address"] == front["address"]
	return (_clean(mine.get("title")), str(mine.get("app") or "").lower()) == (_clean(front.get("title")),
		str(front.get("app") or "").lower())


def named(item):
	"""Name an attached page by its title, or by what it is where it has none."""
	front = frontOf(item)
	item.name = _clean(front.get("title")) or _clean(getattr(item.doc, "title", "")) or kindWords(front)
	return item


def _count(number, one, many=None):
	return f"{number:,} {one if number == 1 else (many or one + 's')}"


def attachedText(item, again=False):
	"""The sentence said when the page or document in front is attached: what it is, that NVDA read it, how big it is and
	what is in it, and what was left out of it."""
	from . import chatdocs
	front = frontOf(item)
	doc = item.doc
	what = frontWords(front)
	lead = "Read again" if again else "Attached"
	sentence = f"{lead} {what}, read through NVDA: {chatdocs.sizeText(doc)}"
	headings = len(doc.of("heading"))
	parts = ([_count(headings, "heading")] if headings else []) + chatdocs.contents(doc)
	sentence += (", with " + _joined(parts) + ".") if parts else "."
	if doc.warnings:
		sentence += " " + " ".join(doc.warnings)
	if front.get("kind") == WRITER:
		sentence += " " + WRITER_NOTE
	return sentence


def _joined(items):
	items = [item for item in items if item]
	if len(items) < 2:
		return "".join(items)
	return ", ".join(items[:-1]) + " and " + items[-1]


def refusal(way, files):
	"""The sentence that refuses a change, a proofreading, an accessibility check or a form filled in of a page read through
	NVDA, which has no file; "" where the way is something else or its file is one of the user's."""
	from . import chatdo
	files = list(files or ())
	if way is None or way.kind not in (chatdo.EDIT, chatdo.EDIT_UNCLEAR, chatdo.PROOF, chatdo.ACCESS, chatdo.FILL):
		return ""
	detail = way.detail
	target = getattr(detail, "item", None)
	if target is not None:
		return _notAFile(target) if isFront(target) else ""
	if getattr(detail, "file", "") or getattr(detail, "name", ""):
		return ""
	pages = [item for item in files if isFront(item)]
	if pages and len(pages) == len(files):
		return _notAFile(pages[-1])
	return ""


def _notAFile(item):
	front = frontOf(item)
	app = appName(front.get("app")) or "the program"
	return NOT_A_FILE.format(name=item.name, app=app)
