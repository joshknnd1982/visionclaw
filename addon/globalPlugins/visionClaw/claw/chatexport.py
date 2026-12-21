# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a whole chat saved as a document, as plain logic (Group 8b, idea 18 of docs/PLAN-chatbot.md): a Word document, a
# LibreOffice Writer document or a web page (a text or Markdown file where the words name one), written by Phase 7a's writer
# with Phase 7a's rules: asked first, only in the user's own folders, never over a file, read back, "open it", "undo that".
#
# - What the user's own message asks is read by plain code (wish), with the same reading of kinds, names and folders as saving
#   an answer (claw/chatsave.py). "Save this chat" alone stays the chat's own saving (claw/chatstore.py).
# - The document is made to be read by its headings (blocks): the title is heading 1; each message of the user's begins a part
#   under a heading of level 2, "You: ...", so that H or 2 goes from question to question; an answer's own headings come under
#   it from level 3 on; lists and tables stay lists and tables. Nothing is left out but this request itself.
# No NVDA imports.

import re

from . import chat as chatModule, chatsave, scrub
from .documents import model, write

# The kinds a chat is saved as where the words name none, and all it may be.
KINDS = (".docx", ".odt", ".html")
ALL_KINDS = KINDS + (".txt", ".md")
# A message longer than this, or of several lines, is not a heading as it stands: its first words are, and it follows whole.
HEADING_CHARS = 120
SHORT_CHARS = 70

_WHOLE = r"(?:(?:whole|entire|full|complete)\s+)?"
_TALK = r"(?:chat|conversation|discussion)"
_CHAT = (
	rf"(?:(?:all\s+of\s+)?(?:this|the|our|that|my)\s+{_WHOLE}(?:visionclaw\s+)?{_TALK}|"
	r"everything\s+(?:that\s+)?(?:we|you\s+and\s+i|i\s+and\s+you)(?:'ve|\s+have)?\s+(?:said|talked\s+about|discussed|written|wrote))")
_LEAD = rf"^{chatsave._POLITE}{chatsave._ASKING}{chatsave._POLITE}"
_FIRST = re.compile(
	_LEAD + r"(?P<verb>save|write|put|export|store|keep|turn|make|convert|download|give\s+me|i(?:'d|\s+would)\s+like|i\s+want)\s+"
	rf"{_CHAT}(?:\s+(?:out|down)(?=\s))?(?=\s|$)(?P<rest>.*)$", re.IGNORECASE)
_MADE_OF = re.compile(
	_LEAD + r"(?:make|create|write|produce|generate|give\s+me|i(?:'d|\s+would)\s+like|i\s+want)\s+(?:me\s+)?(?:a|an)\s+(?:new\s+)?"
	rf"(?P<kind>(?:{chatsave._KINDS_ALL}))\s+(?:of|from|out\s+of|with|containing)\s+{_CHAT}(?=\s|$)(?P<rest>.*)$", re.IGNORECASE)


def wish(message):
	"""What the user's own message asks: a chatsave.Save for the whole chat, or None. The whole message is the request; "save
	this chat" with nothing more is the chat's own saving, and "copy", "email", "translate" or anything more is none."""
	text = str(message or "").strip().replace("\u2019", "'")
	words = " ".join(text.split())
	if not words or "\n" in text:
		return None
	words = chatsave._END.sub("", words).strip()
	if text.endswith("?") and not re.match(rf"^{chatsave._POLITE}(?:can|could|would|will)\s+you\b", words, re.IGNORECASE):
		return None
	found = chatsave.Save()
	made = _MADE_OF.match(words)
	match = made or _FIRST.match(words)
	if match is None:
		return None
	rest = match.group("rest")
	verb = "" if made else " ".join(match.group("verb").lower().split())
	if made:
		kind = chatsave._kindOf(match.group("kind"))
		if kind is None:
			return None
		chatsave._set(found, kind=kind)
	elif verb in ("turn", "make", "convert"):
		# "turn this chat into a Word document": into is read like as.
		rest = re.sub(r"^\s+(?:in|into|to)\s+(?=(?:a|an|the)?\s*(?:new\s+)?(?:" + chatsave._KINDS_ALL + r")\b)", " as ", rest,
			flags=re.IGNORECASE)
	if not chatsave._rest(rest, found):
		return None
	said = found.ending or found.choices or found.unsupported or found.name or found.folder or found.inside or found.path
	if not said and verb != "export":
		return None
	if found.ending and found.ending not in ALL_KINDS:
		# A chat is text: asked for a spreadsheet or slides, the user chooses among the kinds it can be.
		found.ending = ""
	if not found.ending and not found.unsupported:
		found.choices = KINDS
	found.words = words
	return found


# --- The document ---

def _heading(text):
	"""(the heading for a message of the user's, whether the whole message must follow it)."""
	whole = " ".join(text.split())
	if len(whole) <= HEADING_CHARS and "\n" not in text.strip():
		return f"You: {whole}", False
	short = whole[:SHORT_CHARS]
	cut = short.rfind(" ")
	return f"You: {short[:cut] if cut > SHORT_CHARS // 2 else short} ...", True


def _answer(text):
	"""An answer's blocks: its own headings under the question's, and "VisionClaw:" before its first words."""
	found = write.fromMarkdown(text)
	levels = [block.level or 1 for block in found if block.kind == model.HEADING]
	for block in found:
		if block.kind == model.HEADING:
			block.level = min(6, 3 + (block.level or 1) - min(levels))
	if found and found[0].kind == model.PARAGRAPH:
		found[0].text = f"VisionClaw: {found[0].text}"
		return found
	return [model.Block(model.PARAGRAPH, "VisionClaw:")] + found if found else []


def titleOf(conversation):
	"""The chat's title: the one it was saved by, else one made from its first message (claw/chat.titleOf)."""
	if conversation.title:
		return " ".join(conversation.title.split())
	first = next((turn.text for turn in conversation.turns if turn.role == chatModule.YOU and turn.text.strip()), "")
	return chatModule.titleOf(first)


def blocks(turns, title, when="", modelName=""):
	"""The chat as blocks for Phase 7a's writer. turns: its turns without the request to export it; when: today, in words;
	modelName: the model that answered last. [] where nothing was said. What looks like a secret in VisionClaw's words is
	left out as it is where a chat is saved (claw/scrub.py); the user's own words are as they wrote them."""
	parts, count = [], 0
	for turn in turns:
		if turn.role == chatModule.YOU:
			text = turn.text.strip()
			if not text:
				continue
			count += 1
			said, whole = _heading(text)
			parts.append(model.Block(model.HEADING, said, level=2))
			if whole:
				parts += [model.Block(model.PARAGRAPH, line.strip()) for line in text.splitlines() if line.strip()]
			continue
		if not turn.shown().strip():
			continue
		count += 1
		parts += _answer(scrub.clean(turn.text.strip()))
		# What plain code said after the answer, on lines of its own.
		parts += [model.Block(model.PARAGRAPH, line.strip()) for line in scrub.clean(turn.added).splitlines() if line.strip()]
		if turn.state == chatModule.STOPPED:
			parts.append(model.Block(model.PARAGRAPH, "(This answer was stopped before it was complete.)"))
	if not count:
		return []
	about = f"A chat with VisionClaw{', saved on ' + when if when else ''}. " + (
		f"The model {modelName} wrote the answers, and it can be wrong. " if modelName else "")
	return [model.Block(model.HEADING, title, level=1), model.Block(model.PARAGRAPH, about + (
		"Each message of yours begins a part of its own, under a heading of level 2. Attached files are named here, not copied."))] \
		+ parts


def whatText(turns):
	"""What is saved, in words: "the whole chat, 12 messages"."""
	count = sum(1 for turn in turns if (turn.text if turn.role == chatModule.YOU else turn.shown()).strip())
	return f"the whole chat, {count} message{'' if count == 1 else 's'},"


NOTHING = "There is nothing in this chat to save yet."
# What the Export button of the chat's window sends.
WORDS = "export this chat"
