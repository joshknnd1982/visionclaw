# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the VisionClaw chat, as plain logic: the conversation and its turns, what kind of message the user
# sent, how much of the context each part of what the model reads may take, the messages the model is given, short
# notes in place of turns that no longer fit, the check of an answer, and an answer made ready to be spoken. The owner
# asked on 2026-12-15 for "a general chatbot ... similar to claude cowork ... able to follow any instructions or
# directions, answer any question even if no document or photo is given, just as a general conversation"
# (docs/PLAN-chatbot.md; this is its Phase 1, a conversation without files).
#
# His rules that bind every part of it (the plan, 4.6 and 4.7):
# - The model the user chose answers. Nothing here swaps it, sends a message to another model first, or rewrites the
#   user's words or the model's answer for tone or content. No content filter, blocked word or subject, warning,
#   disclaimer or refusal of VisionClaw's own: "no policing. no treating the user like a kid."
# - The checks on an answer are about truth and about the computer only (checkAnswer).
# - Nothing of a chat is written to VisionClaw's log (debuglog.quiet(), entered by every thread of the chat).
# Plain code does everything it can; a model answers and, where old turns no longer fit, writes a short note of them,
# which plain code keeps only where every number and name in it stands in those turns. No NVDA imports.

import re
import time

from . import llm as llmModule
from . import reading, scrub

YOU, VISIONCLAW = "user", "assistant"
# How a turn of VisionClaw ended.
DONE, STOPPED, FAILED, WRITING = "done", "stopped", "failed", "writing"

# The kinds of message (wish). TALK is everything else: a question, a request, a story, a conversation.
# PRIVATE: a private chat (claw/chatprivate.py), with what the words ask as its detail.
TALK, NEW_CHAT, SAVE, READ_LAST, STOP, SAVED_LIST, OPEN_SAVED, SPEED, PRIVATE = (
	"talk", "new chat", "save", "read last", "stop", "saved list", "open saved", "speed", "private")

# Said where the user asked for something to be done on the computer and the answer says it was done, though nothing
# did it: the chat does nothing on the computer (Phase 6 of the plan will hand such requests to the orchestrator).
NOTHING_CHANGED = "Nothing on your computer was changed."

# The very smallest models are given at most this many remembered lines, and no skill's sentences.
SMALL_MEMORIES = 1
# A note in place of old turns is at most this many tokens, and is written only for a group of turns at least this long.
NOTE_TOKENS = 160
NOTE_WORTH = 120
# What a context of unknown size is taken to be, for the budget: the smallest maxContext the catalog gives a model.
DEFAULT_ROOM = 16384


class Turn:
	"""One message: the user's (YOU) or VisionClaw's (VISIONCLAW). text is what the conversation shows, as written;
	added is what plain code said after an answer (NOTHING_CHANGED), shown on a line of its own and never sent back to
	the model as if the model had written it."""

	__slots__ = ("role", "text", "state", "added", "time", "forModel")

	def __init__(self, role, text, state=DONE, added="", forModel=""):
		self.role = role
		self.text = str(text or "")
		self.state = state
		self.added = str(added or "")
		self.time = time.time()
		# What the model is told this turn was, where that is not its text: a part of an attached file read aloud word
		# for word is sent back to the model as "VisionClaw read ... aloud", never as words the model said itself, so
		# that nothing written in a file stands among the model's own words (docs/PLAN-chatbot.md, Phase 2b).
		self.forModel = str(forModel or "")

	def sentText(self):
		"""The turn as the model reads it in later turns."""
		return self.forModel or self.text

	def shown(self):
		"""The turn as the conversation shows it: what was written, and what plain code added on a line of its own."""
		return self.text + (f"\n{self.added}" if self.added else "")


class Conversation:
	"""A chat: its turns in order, the notes that stand in for early turns, the model chosen for it ("" for the one the
	settings say), where it was saved, and whether something was said since."""

	def __init__(self, model=""):
		self.turns = []
		# Notes on early turns: (the number of turns they stand for, from the first, the note's text).
		self.notes = []
		self.model = model
		self.path = None
		self.title = ""
		self.saved = True
		# How many files are attached to the chat now (chattools.Session.files): with files, the shares of their digests
		# and passages are theirs, and the earlier turns have only their own share (turnsShare). Not saved with the chat.
		self.files = 0

	def add(self, role, text, state=DONE, added="", forModel=""):
		turn = Turn(role, text, state, added, forModel)
		self.turns.append(turn)
		self.saved = False
		if role == YOU and not self.title:
			self.title = titleOf(text)
		return turn

	def lastAnswer(self):
		"""VisionClaw's last turn that has words, or None."""
		for turn in reversed(self.turns):
			if turn.role == VISIONCLAW and turn.text.strip():
				return turn
		return None

	def groups(self):
		"""The turns as pairs of the user's message and VisionClaw's answer, oldest first; a message without an answer
		(it failed, or nothing was written) is no group: it would leave two messages of the user in a row. An answer still
		being written is no group either: it is the turn the model is asked for now. Found on 2026-12-16 with Qwen4 35B
		A3B (tests/live_chatpics.py): an answer about a picture shows its first line before the model is asked, and that
		line was sent back to the model as an earlier answer of its own, after the same question; it copied it."""
		found, turns, index = [], self.turns, 0
		while index < len(turns):
			if (turns[index].role == YOU and index + 1 < len(turns) and turns[index + 1].role == VISIONCLAW
					and turns[index + 1].text.strip() and turns[index + 1].state != WRITING):
				found.append((index, turns[index], turns[index + 1]))
				index += 2
			else:
				index += 1
		return found

	def empty(self):
		return not any(turn.text.strip() for turn in self.turns)


# --- What kind of message it is (the plan, 4.2, step 2) ---

_POLITE = r"(?:(?:please|ok(?:ay)?|now|so|and|well|hey)[,\s]+)*"
_NEW = re.compile(
	rf"^\W*{_POLITE}(?:start|begin|open)\s+(?:a\s+)?(?:new|fresh)\s+(?:chat|conversation)\W*$"
	rf"|^\W*{_POLITE}new\s+(?:chat|conversation)\W*$"
	rf"|^\W*{_POLITE}(?:clear|forget|reset)\s+(?:this|the)\s+(?:chat|conversation)\W*$", re.IGNORECASE)
_SAVE = re.compile(
	rf"^\W*{_POLITE}save\s+(?:this|the|our)\s+(?:chat|conversation)(?:\s+(?:now|please))?\W*$", re.IGNORECASE)
_READ_LAST = re.compile(
	rf"^\W*{_POLITE}(?:read|say|repeat)\s+(?:(?:your|the|that)\s+)?(?:last\s+)?(?:answer|reply)(?:\s+again)?\W*$"
	rf"|^\W*{_POLITE}(?:say|repeat)\s+that\s+again\W*$", re.IGNORECASE)
_STOP = re.compile(rf"^\W*{_POLITE}(?:stop|stop talking|be quiet|shut up|cancel)\W*$", re.IGNORECASE)
_SAVED_LIST = re.compile(
	rf"^\W*{_POLITE}(?:(?:show|list|open)\s+(?:me\s+)?)?(?:my|the)\s+saved\s+(?:chats|conversations)\W*$"
	rf"|^\W*{_POLITE}which\s+(?:chats|conversations)\s+(?:did\s+i|have\s+i)\s+saved?\W*$", re.IGNORECASE)
_OPEN_SAVED = re.compile(
	rf"^\W*{_POLITE}(?:open|load|continue|go\s+back\s+to)\s+(?:my|the|our)\s+(?:saved\s+)?(?:chat|conversation)\s+"
	r"(?:about|on|called|named|titled)\s+(?P<what>.+?)\W*$", re.IGNORECASE)


def wish(text):
	"""(kind, detail) of a message, by plain code: a chat command, how fast the last answer was, or TALK. A command is
	the whole message and nothing more: "save this chat and tell me a joke" is talk. detail: the words a saved chat is
	looked for by (OPEN_SAVED), else ""."""
	words = " ".join(str(text or "").split())
	if not words:
		return TALK, ""
	for kind, pattern in ((NEW_CHAT, _NEW), (SAVE, _SAVE), (READ_LAST, _READ_LAST), (STOP, _STOP), (SAVED_LIST, _SAVED_LIST)):
		if pattern.match(words):
			return kind, ""
	found = _OPEN_SAVED.match(words)
	if found:
		return OPEN_SAVED, found.group("what").strip(" \"'")
	from . import chatprivate, speed
	private = chatprivate.wish(text)
	if private is not None:
		return PRIVATE, private
	if speed.wish(words) and len(words.split()) <= 12:
		return SPEED, ""
	return TALK, ""


# --- A title, by plain code ---

_TITLE_SKIP = frozenset((
	"a", "an", "the", "please", "can", "could", "would", "you", "me", "i", "hi", "hello", "hey", "ok", "okay", "so", "and",
	"tell", "about", "what", "is", "are", "do", "does", "how", "why", "of", "to", "my", "your", "for", "with", "on", "in",
	"it", "this", "that", "some", "let's", "lets", "talk", "chat", "want", "like", "would", "help", "know", "write"))
TITLE_WORDS = 7


# Where the first sentence of a message ends: a full stop, question or exclamation mark before a space, or a new line.
_SENTENCE_END = re.compile(r"(?<=[.?!])\s|\n")


def titleOf(text):
	"""A short title for a chat, from its first message: the first telling words of its first sentence, as the user wrote
	them. The title names the chat's file, so it never runs into a second sentence, and what looks like a secret is left
	out of it (claw/scrub.py): found on 2026-12-16, "Tell me about braille. My wifi password is: ..." put the password into
	the file's name."""
	first = _SENTENCE_END.split(str(text or "").strip(), maxsplit=1)[0]
	first = scrub.clean(first).replace(scrub.HIDDEN, " ")
	words = re.findall(r"\d+(?:[.,:]\d+)+|[\w'’-]+", first)
	telling = [at for at, word in enumerate(words) if word.lower() not in _TITLE_SKIP]
	if telling:
		# From the first telling word to the last one taken, with the small words between them: "History of braille in
		# France", not "History braille France".
		last = telling[min(len(telling), TITLE_WORDS) - 1]
		chosen = words[telling[0]:last + 1]
	else:
		chosen = words[:TITLE_WORDS]
	title = " ".join(chosen).strip(" -'")
	return title[:1].upper() + title[1:] if title else "Chat"


# --- The budget, and the messages the model is given (the plan, 4.3) ---

def room(ceiling, entry=None):
	"""The context a question may have here, in tokens: the ceiling the runtime gave, else the model's own largest, else
	DEFAULT_ROOM."""
	if isinstance(ceiling, int) and ceiling > 0:
		return ceiling
	top = (entry or {}).get("maxContext") if isinstance(entry, dict) else None
	return top if isinstance(top, int) and top > 0 else DEFAULT_ROOM


def turnsShare(ceiling, entry=None, files=False):
	"""How many tokens the earlier turns may take: their share, and, with no file attached, the shares of the digests and
	the passages too (claw/reading.py, chatShare)."""
	unused = () if files else (reading.CHAT_DIGESTS, reading.CHAT_PASSAGES)
	return reading.chatShare(reading.CHAT_TURNS, room(ceiling, entry), unused=unused)


def filesShare(kind, ceiling, entry=None):
	"""How many characters the attached files' digests (reading.CHAT_DIGESTS) or the passages about a message
	(reading.CHAT_PASSAGES) may take: their share of the context, in characters as llm.tokens counts them."""
	return max(0, reading.chatShare(kind, room(ceiling, entry)) - 8) * 3


def systemShare(ceiling, entry=None):
	return reading.chatShare(reading.CHAT_SYSTEM, room(ceiling, entry))


def _tokens(text):
	return llmModule.tokens(str(text or ""))


def kept(conversation, ceiling, entry=None):
	"""Which earlier groups of turns the model reads whole: the newest that fit the turns' share together, as a list of
	(index, user turn, answer); and the groups before them, which do not."""
	groups = conversation.groups()
	share = turnsShare(ceiling, entry, files=bool(getattr(conversation, "files", 0)))
	chosen, used = [], 0
	for group in reversed(groups):
		cost = _tokens(group[1].text) + _tokens(group[2].sentText()) + 8
		if chosen and used + cost > share:
			break
		if not chosen and cost > share:
			# One long answer alone is more than the share: it is still read, so that the model knows what was said
			# last; converse gives the answer less room where the whole does not fit.
			chosen.append(group)
			used += cost
			break
		chosen.append(group)
		used += cost
	chosen.reverse()
	first = chosen[0][0] if chosen else len(conversation.turns)
	return chosen, [group for group in groups if group[0] < first]


def notesText(conversation, ceiling, entry=None, system=""):
	"""The notes on early turns that fit beside the system prompt, newest kept; "" where there are none."""
	notes = [(upTo, note) for upTo, note in conversation.notes if note]
	if not notes:
		return ""
	share = max(0, systemShare(ceiling, entry) - _tokens(system))
	chosen, used = [], 0
	for _upTo, note in reversed(notes):
		cost = _tokens(note)
		if used + cost > share:
			break
		chosen.append(note)
		used += cost
	if not chosen:
		return ""
	chosen.reverse()
	head = "Notes on the earlier part of this conversation, written from it"
	if len(chosen) < len(notes) or len(notes) < len(conversation.notes):
		head += " (the very first part is no longer here)"
	return head + ":\n" + "\n".join(f"- {note}" for note in chosen)


def messages(conversation, system, message, extra="", ceiling=None, entry=None, digest="", plain=True):
	"""The messages the model is given for a new message, in the engine's own form: the system prompt (the same from turn
	to turn, so that the engine reuses what it read of it, with the digest of the attached files and the notes on early
	turns after it), every earlier group of turns that fits whole, each as it was written, then the new message with what
	plain code found for it (extra: remembered lines, skills' sentences, passages of the attached files) after it. What
	plain code added to an answer is not sent back as the model's, and a part of a file read aloud is sent as what it was
	(Turn.forModel). plain False leaves out the turns plain code answered, with the messages that asked for them: for a
	model that copied the note of one as its own answer."""
	chosen, _left = kept(conversation, ceiling, entry)
	notes = notesText(conversation, ceiling, entry, system)
	head = system + (f"\n\n{digest}" if digest else "") + (f"\n\n{notes}" if notes else "")
	found = [{"role": "system", "content": head}]
	for _index, asked, answer in chosen:
		if not plain and answer.forModel:
			continue
		found.append({"role": "user", "content": asked.text})
		found.append({"role": "assistant", "content": answer.sentText()})
	last = str(message or "")
	if extra:
		last += f"\n\n{extra}"
	found.append({"role": "user", "content": last})
	return found


def extraText(memoryLines=(), guide=""):
	"""What goes after the new message besides the user's words: what the user asked VisionClaw to remember that may fit,
	and the sentences of the skills that fit. "" when none."""
	parts = []
	lines = [" ".join(str(line).split()) for line in memoryLines or () if str(line).strip()]
	if lines:
		parts.append("What the user asked VisionClaw to remember, which may fit:\n" + "\n".join(f"- {line}" for line in lines))
	if guide:
		parts.append(str(guide).strip())
	return "\n\n".join(parts)


# --- Notes in place of early turns (the plan, 4.3) ---

NOTE_SYSTEM = (
	"Write a short note of what this part of a conversation said: what the user asked or told, and what was answered. "
	"Copy names and numbers exactly as they are written there. Write only the note, in at most three sentences.")


def toNote(conversation, ceiling, entry=None):
	"""The oldest group of turns that no longer fits and has no note yet, as (its index, the user turn, the answer), or
	None. One group at a time."""
	_chosen, left = kept(conversation, ceiling, entry)
	noted = max((upTo for upTo, _note in conversation.notes), default=0)
	for group in left:
		if group[0] >= noted:
			return group
	return None


def noteQuestion(group):
	"""What the model is asked to write a note of one group of turns."""
	_index, asked, answer = group
	return f"The part of the conversation:\nThe user: {asked.text}\nThe answer: {answer.sentText()}"


def checkedNote(note, group):
	"""The note, where every number and name in it stands in the turns it is about, and it is shorter than they are;
	else None, and those turns are left out of what the model reads (the conversation still shows every word)."""
	note = " ".join(str(note or "").split())
	_index, asked, answer = group
	if not note or llmModule.factsNotFound(note, [asked.text, answer.sentText()]):
		return None
	if _tokens(note) >= _tokens(asked.text) + _tokens(answer.sentText()):
		return None
	return note


def addNote(conversation, group, note):
	"""Keep a note for a group of turns; None or "": the group is left out without one, and is not asked about again."""
	conversation.notes.append((group[0] + 2, " ".join(str(note or "").split())))


def worthNoting(group):
	"""Whether a group of turns is long enough that a note of it saves room."""
	_index, asked, answer = group
	return _tokens(asked.text) + _tokens(answer.sentText()) >= NOTE_WORTH


# --- Checks on an answer (the plan, 4.5): truth and the computer, never the subject ---

# A message that asks for something to be done on the computer: a verb of doing at its start, and something of the
# computer after it. Kept narrow: "write me a story where I open the door" and "how do I save a file" ask no such thing.
_DO = re.compile(
	rf"^\W*{_POLITE}(?:(?:can|could|would|will)\s+you\s+)?(?:please\s+)?"
	r"(?:save|delete|remove|open|close|change|set|turn\s+(?:on|off|up|down)|switch|install|uninstall|move|rename|copy|"
	r"send|email|e-mail|empty|mute|unmute|restart|reboot|shut\s+down|lock|start|run|launch|type|click|press|create|make)\b"
	r"(?P<rest>.*)$", re.IGNORECASE)
_COMPUTER = re.compile(
	r"\b(?:file|files|folder|folders|document|documents|computer|pc|desktop|setting|settings|volume|nvda|windows|program|"
	r"app|application|browser|e-?mail|message|recycle\s+bin|wi-?fi|bluetooth|speech|synthesizer|voice|braille|screen|"
	r"window|notepad|word|excel|drive|disk|download|downloads|it|this|that)\b", re.IGNORECASE)
# Words that make a message writing, a story or play, not a request to the computer.
_WRITING = re.compile(
	r"\b(?:story|stories|poem|poems|letter|essay|song|lyrics|joke|role[- ]?play|pretend|imagine|scene|novel|script|"
	r"dialogue|character|fiction|game\s+where|let'?s\s+play)\b", re.IGNORECASE)
# An answer that says it did something on the computer.
_CLAIM = re.compile(
	r"\b(?:I(?:'ve|\s+have)?\s+(?:now\s+|just\s+|successfully\s+|already\s+)?"
	r"(?:saved|deleted|removed|opened|closed|changed|set|turned|switched|installed|uninstalled|moved|renamed|copied|sent|"
	r"emailed|emptied|muted|unmuted|restarted|rebooted|shut|locked|started|launched|ran|typed|clicked|pressed|created|made)"
	r"|(?:has|have)\s+been\s+(?:saved|deleted|removed|opened|closed|changed|set|turned|switched|installed|uninstalled|moved|"
	r"renamed|copied|sent|emailed|emptied|muted|unmuted|restarted|locked|started|launched|created)"
	r"|\bdone\b[.!]?\s*$)", re.IGNORECASE)


def asksToDo(message):
	"""Whether a message asks for something to be done on the computer, by plain code: a verb of doing at its start and
	something of the computer after it, and nothing that makes it writing, a story or a game."""
	words = " ".join(str(message or "").split())
	found = _DO.match(words)
	if not found or _WRITING.search(words):
		return False
	return bool(_COMPUTER.search(found.group("rest") or ""))


def checkAnswer(message, answer):
	"""What plain code adds after an answer, or "": NOTHING_CHANGED where the message asked for something to be done on
	the computer and the answer says it was done, since nothing in the chat did it. Never in a story, a role play, a
	letter or ordinary talk, and never about what the user may talk about."""
	if asksToDo(message) and _CLAIM.search(str(answer or "")):
		return NOTHING_CHANGED
	return ""


# --- The answer made ready to be spoken (the plan, 4.9) ---

TABLE_SAID = "Here is a table of {rows} rows. Control+B reads the answer as a page."
CODE_SAID = "Here is a block of code of {lines} lines. Control+B reads the answer as a page."
# An equation set apart in LaTeX ($$ ... $$ or \[ ... \]): its marks spoken one by one help nobody (found with Qwen4 35B
# A3B on 2026-12-16, tests/live_chat.py: "$$x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$$" was spoken as it stands).
EQUATION_SAID = "Here is an equation. Control+B reads the answer as a page."
_MATH_OPEN = (("$$", "$$"), ("\\[", "\\]"))
_FENCE = re.compile(r"^\s*(```|~~~)")
_TABLE_ROW = re.compile(r"^\s*\|")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_HEADING = re.compile(r"^\s*#{1,6}\s+")
_BULLET = re.compile(r"^\s*(?:[-*+]|•)\s+")
_QUOTE = re.compile(r"^\s*>\s?")
_RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")


class Spoken:
	"""Text a model is writing, made ready to be spoken while it comes: what is not words to hear is left out, and a
	table or a block of code is said in one sentence once it ends, with how to read it as a page. Headings, bullets,
	quotes and rules lose their marks; the marks of bold, italic and code inside a line are taken out where the speech is
	cut into sentences. A line's start is held back only until plain code can tell what kind of line it is. feed(delta)
	gives the text to speak now; finish() what is left."""

	def __init__(self):
		self._line = ""
		self._kind = None
		self._fence = False
		self._codeLines = 0
		self._tableRows = 0
		# Inside an equation set apart over several lines: the mark that ends it, else "".
		self._mathEnd = ""

	def feed(self, delta):
		out = []
		for char in str(delta or ""):
			if char == "\n":
				out.append(self._endLine())
				continue
			self._line += char
			if self._kind is None:
				self._kind = self._classify(self._line, final=False)
				if self._kind not in (None, "row", "code", "math"):
					# A table ends where another kind of line begins: said before that line's words.
					out.append(self._closeTable())
				if self._kind == "text":
					out.append(self._passed(self._line))
			elif self._kind == "text":
				out.append(char)
		return "".join(out)

	def finish(self):
		said = self._endLine() if self._line else ""
		return said + self._closeBlocks()

	def _classify(self, line, final):
		stripped = line.lstrip()
		if _FENCE.match(line):
			return "fence"
		if self._fence:
			if not final and stripped and stripped[0] in "`~" and len(stripped) < 3:
				return None  # the end of the block may be coming
			return "code"
		if self._mathEnd:
			return "math"
		if any(stripped.startswith(opener) for opener, _closer in _MATH_OPEN):
			return "math"
		if not final and stripped in ("$", "\\"):
			return None  # an equation may be beginning; "$5" is a price, and is text
		if not stripped:
			return None if not final else "blank"
		if stripped[0] == "|":
			return "row"
		if not final and stripped.strip("#-*+>_~`=\u2022 ") == "":
			# "#", "- ", "**", "---": what kind of line it is is not known yet.
			return None
		return "text"

	def _passed(self, line):
		"""The start of a line of text, without the marks of a heading, a bullet or a quote."""
		for pattern in (_HEADING, _BULLET, _QUOTE):
			line = pattern.sub("", line, count=1)
		return line

	def _endLine(self):
		line, kind = self._line, self._kind
		self._line, self._kind = "", None
		if kind is None:
			kind = self._classify(line, final=True)
		said = ""
		if kind == "fence":
			if self._fence:
				self._fence = False
				lines, self._codeLines = self._codeLines, 0
				return CODE_SAID.format(lines=lines) + "\n"
			self._fence = True
			self._codeLines = 0
			return self._closeTable()
		if kind == "code":
			self._codeLines += 1
			return ""
		if kind == "math":
			return self._mathLine(line.strip())
		if kind == "row":
			if not _TABLE_RULE.match(line):
				self._tableRows += 1
			return ""
		said = self._closeTable()
		if kind == "text":
			if _RULE.match(line):
				return said
			return said + "\n"
		if kind == "blank":
			return said + "\n"
		# A line that never became text (a lone mark).
		return said + ("\n" if line.strip() and not _RULE.match(line) else "")

	def _mathLine(self, text):
		"""A line of an equation set apart: said in one sentence where it ends, nothing before."""
		if self._mathEnd:
			if text.endswith(self._mathEnd):
				self._mathEnd = ""
				return EQUATION_SAID + "\n"
			return ""
		said = self._closeTable()
		for opener, closer in _MATH_OPEN:
			if text.startswith(opener):
				if len(text) >= len(opener) + len(closer) and text.endswith(closer):
					return said + EQUATION_SAID + "\n"
				self._mathEnd = closer
				return said
		return said

	def _closeTable(self):
		if self._tableRows:
			rows, self._tableRows = self._tableRows, 0
			return TABLE_SAID.format(rows=rows) + "\n"
		return ""

	def _closeBlocks(self):
		said = self._closeTable()
		if self._mathEnd:
			self._mathEnd = ""
			said += EQUATION_SAID + "\n"
		if self._fence:
			self._fence = False
			lines, self._codeLines = self._codeLines, 0
			said += CODE_SAID.format(lines=lines) + "\n"
		return said


def spokenText(text):
	"""A whole answer as it is spoken (Spoken), for reading the last answer again."""
	spoken = Spoken()
	return (spoken.feed(text) + spoken.finish()).strip()


# --- The window's messages, one at a time ---

def said(turn):
	"""A turn as Alt+Up and Alt+Down say it: who, then the words as spoken."""
	who = "You" if turn.role == YOU else "VisionClaw"
	return f"{who}: {spokenText(turn.shown()) if turn.role == VISIONCLAW else turn.text}"


def conversationText(conversation):
	"""The whole conversation as the read-only box shows it: every turn begins with "You:" or "VisionClaw:", and a
	blank line between turns."""
	lines = []
	for turn in conversation.turns:
		who = "You" if turn.role == YOU else "VisionClaw"
		body = turn.shown()
		if turn.role == VISIONCLAW and turn.state == STOPPED:
			body += "\n(Stopped.)"
		elif turn.role == VISIONCLAW and turn.state == FAILED and not body.strip():
			body = "(No answer.)"
		lines.append(f"{who}: {body}")
	return "\n\n".join(lines)
