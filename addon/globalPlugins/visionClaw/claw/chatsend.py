# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an answer of the VisionClaw chat sent to a program, as plain logic (Group 8b, idea 14 of
# docs/PLAN-chatbot.md): '"put that in my email" types it into the program that was in front, after a question, checked as
# type_text is'.
#
# - What the user's own message asks is plain code's (wish): which answer (the last, or the one before it), which part (all
#   of it, a paragraph, the list), and where (a program named, an e-mail, a document, or where the user was). The whole
#   message must have that shape, so that "type hello into Notepad" (words the message gives), "save that as a Word
#   document" (a new file, Phase 7a), "copy that", "send that to John" and every question are none of it.
# - The text is the answer made plain by plain code (plainText, partOf): Markdown's marks taken out, every word kept.
# - Whether the program named is the one that was in front when the chat was opened is plain code's (fits); where it is
#   not, nothing is typed and that is said with what to do.
# - The typing itself is VisionClaw's own type_text, run by the chat's turn through the orchestrator's tools, with
#   leadText as where the text is from, which its question begins with (nvdatools.typedNote).
# No NVDA imports.

import re

from . import chat as chatModule
from . import chatdo, chatsave, host

ALL, PARAGRAPH, LIST = "all", "paragraph", "list"
LAST, BEFORE = "last", "before"
EMAIL, WORD, NOTEPAD, WORDPAD, WRITER, OUTLOOK, THUNDERBIRD, DOCUMENT, HERE = (
	"email", "word", "notepad", "wordpad", "writer", "outlook", "thunderbird", "document", "here")
# At most this many characters are typed in one go; a longer answer is saved as a file or sent a part at a time.
MAX_CHARS = 6000


class Wish:
	"""What a message asks: part (ALL, PARAGRAPH, LIST), number (a paragraph's, 1 for the first, -1 for the last), target
	(EMAIL, WORD, NOTEPAD, WORDPAD, WRITER, OUTLOOK, THUNDERBIRD, DOCUMENT, HERE), which (LAST or BEFORE)."""

	__slots__ = ("part", "number", "target", "which", "message")

	def __init__(self, part=ALL, number=0, target=HERE, which=LAST, message=""):
		self.part, self.number, self.target, self.which, self.message = part, number, target, which, message

	def __repr__(self):
		return f"Wish({described(self)!r})"


def described(found):
	"""What a Wish reads, as plain values, for the tests and the evaluation script."""
	if found is None:
		return None
	said = {"part": found.part, "target": found.target, "which": found.which}
	if found.part == PARAGRAPH:
		said["number"] = found.number
	return said


# --- What the words ask ---

_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
	"ninth": 9, "tenth": 10, "last": -1, "1st": 1, "2nd": 2, "3rd": 3}
_ORD = r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|1st|2nd|3rd|\d{1,2}th"
_ASKING = (r"^\W*(?:(?:please|ok(?:ay)?|now|so|and|hey|right)\b[,\s]*)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|"
	r"please\s+)?")
_VERB = r"(?:put|type(?:\s+out)?|paste|insert|enter|write|add|drop|stick|place)"
_OBJECT = (
	r"(?P<object>(?:just\s+|only\s+)?(?:"
	r"(?:that|this)(?:\s+text)?|it|the\s+text|all\s+of\s+it|"
	r"(?:everything|what)\s+you\s+(?:just\s+)?(?:wrote|said|gave\s+me)|"
	r"(?:the|your)\s+(?:last\s+|latest\s+|previous\s+|earlier\s+)?(?:answer|reply|response)(?:\s+before\s+(?:that|this))?|"
	r"the\s+(?:earlier|previous)\s+one|the\s+one\s+before(?:\s+(?:that|this))?|"
	r"the\s+(?:summary|translation|list)|"
	rf"the\s+(?P<ordinal>{_ORD})\s+paragraph|paragraph\s+(?P<numbered>\d{{1,2}})))")
_PREP = r"(?:into|in\s+to|in|inside|onto|to)"
_WRITING = r"(?:\s+(?:that\s+)?(?:i'?m|i\s+am|i\s+was)\s+(?:writing|in|on|replying\s+to|working\s+on))?"
_TARGETS = (
	(EMAIL, rf"(?:the\s+(?:end|bottom|top)\s+of\s+)?(?:my|the|this|that)\s+(?:e-?mail|mail|message|reply|response|draft){_WRITING}"),
	(OUTLOOK, r"(?:microsoft\s+)?outlook"),
	(THUNDERBIRD, r"(?:mozilla\s+)?thunderbird"),
	(WRITER, r"(?:the\s+)?(?:libreoffice\s+)?writer(?:\s+document)?"),
	(WORDPAD, r"(?:the\s+)?wordpad"),
	(NOTEPAD, r"(?:the\s+)?notepad"),
	(WORD, r"(?:the\s+)?(?:microsoft\s+)?word(?:\s+document)?"),
	(DOCUMENT, r"(?:my\s+(?:document|doc)|(?:the|this|my)\s+open\s+(?:document|doc)|(?:the|this)\s+(?:document|doc)"
		r"\s+(?:that'?s\s+open|i\s+(?:was\s+in|have\s+open|had\s+open|was\s+writing)|i(?:'m|\s+am)\s+(?:in|writing|working\s+on)))"
		+ _WRITING),
	(HERE, r"(?:the|my)\s+(?:program|app|application|window|field|text\s+box|edit\s+box|edit\s+field|text\s+field|box)"
		r"(?:\s+i\s+(?:was\s+(?:in|using|on)|came\s+from|had\s+open|left))?"),
)
_WHERE_I_WAS = r"(?:back\s+)?where\s+(?:i\s+was|i\s+left\s+off|my\s+cursor\s+(?:was|is)|the\s+cursor\s+(?:was|is))"
_TAIL = r"(?:\s*,?\s*(?:please|for\s+me|now|thanks|thank\s+you))*\s*[.!?]*\s*$"
_SHAPES = [(target, re.compile(_ASKING + _VERB + r"\s+" + _OBJECT + r"\s+(?:back\s+)?" + _PREP + r"\s+(?P<target>" + pattern +
	r")" + r"(?:\s+for\s+me)?" + _TAIL, re.IGNORECASE)) for target, pattern in _TARGETS]
_SHAPES.append((HERE, re.compile(_ASKING + _VERB + r"\s+" + _OBJECT + r"\s+" + _WHERE_I_WAS + _TAIL, re.IGNORECASE)))
_BEFORE_WORDS = re.compile(r"\b(?:previous|earlier|before\s+(?:that|this)|one\s+before)\b", re.IGNORECASE)


def wish(message):
	"""What the user's own message asks of sending the chat's answer to a program, or None."""
	text = " ".join(str(message or "").replace("’", "'").split())
	if not text:
		return None
	for target, shape in _SHAPES:
		hit = shape.match(text)
		if not hit:
			continue
		obj = hit.group("object")
		part, number = ALL, 0
		if hit.group("ordinal") or hit.group("numbered"):
			part = PARAGRAPH
			word = (hit.group("ordinal") or "").lower()
			number = int(hit.group("numbered")) if hit.group("numbered") else _ORDINALS.get(word, 0)
			if not number and word.endswith("th"):
				number = int(word[:-2])
		elif re.search(r"\blist\b", obj, re.IGNORECASE):
			part = LIST
		which = BEFORE if _BEFORE_WORDS.search(obj) else LAST
		return Wish(part, number, target, which, message)
	return None


# --- The text ---

_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(?P<text>.*?)\s*#*\s*$")
_RULE = re.compile(r"^\s{0,3}(?:[-*_]\s*){3,}$")
_TABLE_LINE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")
_LIST_ITEM = re.compile(r"^(?P<indent>\s*)(?:[-*+]|(?P<number>\d{1,3})[.)])\s+(?P<text>.*)$")
_FENCE = re.compile(r"^\s{0,3}(?:```|~~~)")
# A short line that is wholly bold is a heading: chat models write a title so (found with the real Qwen4 35B A3B on
# 2026-12-17: "**Request for Heating Repair**" above a letter was taken for its first paragraph).
_BOLD_LINE = re.compile(r"^\s*(?:\*\*|__)(?P<text>[^*_\s][^*]{0,118}?)(?:\*\*|__)\s*:?\s*$")


def _inline(text):
	"""Markdown's marks inside a line taken out, the words kept."""
	text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
	text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda found: found.group(1) if found.group(1) == found.group(2) else
		f"{found.group(1)} ({found.group(2)})", text)
	text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda found: found.group(1) or found.group(2), text)
	text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
	text = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"\1", text)
	text = re.sub(r"~~(.+?)~~", r"\1", text)
	text = re.sub(r"`([^`]+)`", r"\1", text)
	text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|>~])", r"\1", text)
	return text.rstrip()


def blocksOf(markdown):
	"""The answer's blocks, by plain code: [(kind, text)], kind "heading", "paragraph", "list", "table", "code"; the text
	without Markdown's marks."""
	blocks, current, kind, fenced = [], [], "", False

	def close():
		nonlocal current, kind
		if current:
			blocks.append((kind, "\n".join(current)))
		current, kind = [], ""

	for raw in str(markdown or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
		line = raw.rstrip()
		if _FENCE.match(line):
			if fenced:
				close()
				fenced = False
			else:
				close()
				fenced, kind = True, "code"
			continue
		if fenced:
			current.append(line)
			continue
		if not line.strip():
			close()
			continue
		heading = _HEADING.match(line)
		if heading:
			close()
			blocks.append(("heading", _inline(heading.group("text"))))
			continue
		if _RULE.match(line):
			close()
			continue
		bold = _BOLD_LINE.match(line)
		if bold and not bold.group("text").rstrip().endswith((".", "!", "?", ",")):
			close()
			blocks.append(("heading", _inline(bold.group("text").strip())))
			continue
		if _TABLE_LINE.match(line) and kind == "table":
			continue
		if line.lstrip().startswith("|"):
			if kind != "table":
				close()
				kind = "table"
			cells = [_inline(cell.strip()) for cell in line.strip().strip("|").split("|")]
			current.append(", ".join(cell for cell in cells if cell))
			continue
		item = _LIST_ITEM.match(line)
		if item:
			if kind != "list":
				close()
				kind = "list"
			mark = f"{item.group('number')}." if item.group("number") else "-"
			current.append(f"{item.group('indent')}{mark} {_inline(item.group('text'))}")
			continue
		line = re.sub(r"^\s{0,3}>\s?", "", line)
		if kind not in ("paragraph", ""):
			if kind == "list" and raw.startswith((" ", "\t")):
				current.append(_inline(line.strip()))
				continue
			close()
		kind = "paragraph"
		current.append(_inline(line.strip()))
	close()
	return blocks


def plainText(markdown):
	"""The answer as plain text to type: every block, its Markdown taken out, an empty line between blocks."""
	return "\n\n".join(text for _kind, text in blocksOf(markdown) if text.strip()).strip()


def partOf(markdown, part, number=0):
	"""(the plain text of the part asked for, "") or ("", the sentence that says it is not there)."""
	blocks = blocksOf(markdown)
	if part == PARAGRAPH:
		paragraphs = [text for kind, text in blocks if kind == "paragraph" and text.strip()]
		index = number - 1 if number > 0 else len(paragraphs) + number
		if not paragraphs or not 0 <= index < len(paragraphs):
			count = len(paragraphs)
			return "", (f"That answer has {count} paragraph{'' if count == 1 else 's'}, so there is no paragraph "
				f"{number if number > 0 else 'like that'}. Nothing was typed.")
		return paragraphs[index], ""
	if part == LIST:
		lists = [text for kind, text in blocks if kind == "list" and text.strip()]
		if not lists:
			return "", "That answer has no list. Nothing was typed."
		return "\n".join(lists), ""
	return plainText(markdown), ""


# What the model is told every turn of this idea was (forModelText, nothingText): such a turn is no answer to send on.
NOTE = "(VisionClaw typed"


def isSendTurn(turn):
	"""Whether a turn is one of this idea's own, or one that only speaks of the chat's answers (chatsave.ABOUT: "are you
	sure?", what can be asked): what it says is never itself an answer to type."""
	return str(getattr(turn, "forModel", "") or "").startswith((NOTE,) + chatsave.ABOUT)


def answerOf(turns, which=LAST, current=None):
	"""The text of the chat's answer asked for: the last answer VisionClaw gave, or the one before it; "" where there is none.
	A turn of this idea's own ("Typed the chat's last answer into ...", or why nothing was typed) is no answer: found with
	the real model on 2026-12-17, "put your previous answer in Word" typed the answer that had just been sent."""
	answers = [turn.text for turn in turns or () if turn is not current and turn.role == chatModule.VISIONCLAW and
		turn.text.strip() and not isSendTurn(turn)]
	wanted = 2 if which == BEFORE else 1
	return answers[-wanted] if len(answers) >= wanted else ""


# --- The program ---

_MAIL_APPS = frozenset(("outlook", "olk", "thunderbird", "hxoutlook", "hxmail", "mailspring", "mailclient", "eudora", "postbox"))
_BROWSERS = frozenset(("chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "iexplore", "waterfox", "librewolf"))
if host.LINUX:
	from ..onlinux import appnames
	_MAIL_APPS |= frozenset(appnames.MAIL)
	_BROWSERS |= frozenset(appnames.BROWSERS)
NAMED = {EMAIL: "an e-mail", WORD: "Word", NOTEPAD: "Notepad", WORDPAD: "WordPad", WRITER: "LibreOffice Writer",
	OUTLOOK: "Outlook", THUNDERBIRD: "Thunderbird", DOCUMENT: "a document", HERE: "where you were"}


def _app(window):
	app = str((window or {}).get("app") or "").lower()
	return app[:-4] if app.endswith(".exe") else app


def _writer(app, lower):
	return app in ("soffice", "soffice.bin", "swriter") and "writer" in lower


def fits(target, window):
	""""" where the program that was in front fits what the message names; else the sentence that says it does not, with
	what to do. Where the user was, and a document, fit any program."""
	app, title = _app(window), str((window or {}).get("title") or "")
	lower = title.lower()
	if target in (HERE, DOCUMENT):
		return ""
	if target == EMAIL:
		ok = app in _MAIL_APPS or app in _BROWSERS or bool(re.search(r"\b(?:mail|e-mail|email|message|inbox|compose|reply)\b",
			lower))
	elif target == OUTLOOK:
		ok = app in ("outlook", "olk", "hxoutlook") or (app in _BROWSERS and "outlook" in lower)
	elif target == THUNDERBIRD:
		ok = app == "thunderbird"
	elif target == WORD:
		ok = app == "winword" or (app in _BROWSERS and "word" in lower) or (host.LINUX and _writer(app, lower))
	elif target == NOTEPAD:
		ok = app == "notepad" or (host.LINUX and app in appnames.EDITORS)
	elif target == WORDPAD:
		ok = app == "wordpad" or (host.LINUX and (app in appnames.EDITORS or _writer(app, lower)))
	elif target == WRITER:
		ok = _writer(app, lower)
	else:
		ok = True
	if ok:
		return ""
	return mismatchText(target, window)


def mismatchText(target, window):
	name = chatdo.windowName(window)
	named = NAMED.get(target, target)
	return (f"When you opened the chat, {name} was in front, and your message names {named}, so nothing was typed. Go to "
		f"{'the e-mail' if target == EMAIL else named}, put the focus where the text should go, open the chat with NVDA+Alt+Q "
		"and say it again.")


# --- What is said ---

def leadText(which=LAST):
	"""Where the text to type is from, which type_text's question begins with (nvdatools.typedNote): never the user's own
	words, so the question is asked whatever the settings say."""
	if which == BEFORE:
		return "The text to type is the chat's answer before the last one, not your own words."
	return "The text to type is the chat's last answer, not your own words."


def _count(number, one):
	return f"{number} {one}{'' if number == 1 else 's'}"


def sizeText(text):
	words = len(text.split())
	lines = len([line for line in text.splitlines() if line.strip()])
	return _count(words, "word") + ("" if lines <= 1 else f" on {lines} lines")


_ORDINAL_WORDS = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth",
	9: "ninth", 10: "tenth", -1: "last"}


def whatText(found):
	"""What was typed, in words: "the chat's last answer", "the first paragraph of the chat's last answer", "the list of ..."."""
	answer = "the chat's answer before the last one" if found is not None and found.which == BEFORE else "the chat's last answer"
	if found is None or found.part == ALL:
		return answer
	if found.part == LIST:
		return f"the list of {answer}"
	word = _ORDINAL_WORDS.get(found.number)
	return f"the {word} paragraph of {answer}" if word else f"paragraph {found.number} of {answer}"


def doneText(name, text, said, found=None):
	"""What is said once type_text typed it: what, where, how long, what its read-back found, and how to take it back."""
	looked = str(said or "").strip()
	head = f"Typed: {text}"
	if looked.startswith(head):
		looked = looked[len(head):].lstrip(" .")
	elif looked.startswith("Typed:"):
		looked = ""
	lines = [f"Typed {whatText(found)} into {name}: {sizeText(text)}."]
	if looked:
		lines.append(looked)
	lines.append("To take it back, Control+Z there undoes typing in most programs.")
	return " ".join(lines)


def tooLongText(text):
	return (f"That answer is {_count(len(text.split()), 'word')} long, more than VisionClaw types in one go, so nothing was "
		'typed. Say "save that as a Word document" to keep it as a file, or ask for a part, as in "put the first paragraph '
		'in my email".')


def forModelText(name, which=LAST):
	what = "its answer before the last" if which == BEFORE else "its last answer"
	return f"{NOTE} {what} into {name}, at the user's word.)"


def nothingText(why):
	"""What the model is told a turn of this idea was where nothing was typed."""
	return f"{NOTE} nothing: {why}.)"


NO_ANSWER = ('There is no answer in this chat yet to type. Ask something first, then say "put that in my email" or '
	'"type that where I was".')
NO_EARLIER = "There is only one answer in this chat, so there is no answer before it to type."
NOT_TYPED = "Nothing was typed, as you chose."
CANNOT_TYPE = "VisionClaw cannot type from the chat here."
_SAID_NO = "You said no, so nothing was changed."


def saidNo(said):
	"""Whether type_text's sentence says the user said no to its question (nvdatools.guarded)."""
	return str(said or "").strip() == _SAID_NO
