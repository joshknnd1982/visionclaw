# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - going on in the VisionClaw chat from another window, as plain logic (Group 8b, idea 15 of
# docs/PLAN-chatbot.md): 'a button "Continue in chat" in the description window (with the picture) and in the Ask window'.
#
# - What is carried is what the window shows, and nothing else: the description with the questions asked about it and their
#   answers, and the picture; or the last request with its answer. It is put at the end of the chat that is there, so that
#   nothing said in it before is lost, and it is part of that chat from then on: saved only where the user says so.
# - The words that mean the button are plain code's (wish): the whole message must ask for exactly that. "The chat" alone is
#   not enough where another program's chat could be meant ("open the chat", "send this to the chat"), a question is never
#   taken, and neither is a request with something more in it.
# - A request VisionClaw carried out is told to the model as VisionClaw's note (chatdo.forModelText), never as words of the
#   model's own; a description and its answers are a model's words, and stay that.
# - What was typed in the window and not sent goes into the chat's Message box, and is sent only by the user.
# No NVDA imports.

import re

from . import chatdo

DESCRIPTION, REQUEST = "description", "request"
# What the chat says of a request that has no answer because it ended before one.
STOPPED = "The request was stopped before it was finished."
FAILED = "The request failed."
FINISHED = "The request was finished."


class Carried:
	"""What goes on in the chat: kind (DESCRIPTION, REQUEST); turns, as (the user's words, VisionClaw's words, what the
	model is told instead of them, or ""); image, the described picture (kept in memory only), and path, the picture's own
	file where a file was described; typed, what was typed in the window and not sent; key, the request it is, so that the
	same one is not carried twice into one chat."""

	__slots__ = ("kind", "turns", "image", "path", "typed", "key")

	def __init__(self, kind, turns=(), image=None, path="", typed="", key=None):
		self.kind, self.turns = kind, list(turns)
		self.image, self.path = image, path or ""
		self.typed = " ".join(str(typed or "").split())
		self.key = key


def fromDescription(what, description, asked=(), image=None, path="", typed=""):
	"""A description window's contents. what: what was described ("the screen"), description: its text ("" where it was
	never finished), asked: every question about it with its answer."""
	turns = []
	if str(description or "").strip():
		turns.append((f"Describe {str(what or '').strip() or 'the picture'}.", str(description).strip(), ""))
	turns += [(question, answer, "") for question, answer in asked or () if question and answer]
	return Carried(DESCRIPTION, turns, image, path, typed)


def fromTask(task, typed=""):
	"""The Ask window's last request (claw/task.Task), or None where none was made. A request made in the chat itself is in
	the chat already."""
	from . import task as taskModule
	if task is None or getattr(task, "fromChat", False) or not str(getattr(task, "request", "") or "").strip():
		return Carried(REQUEST, typed=typed)
	answer = str(getattr(task, "answer", "") or "").strip()
	if not answer:
		answer = {taskModule.CANCELLED: STOPPED, taskModule.FAILED: FAILED}.get(task.state, FINISHED)
	return Carried(REQUEST, [(task.request, answer, chatdo.forModelText(task.request, answer))], typed=typed, key=task)


# --- What the words ask ---

_LEAD = (
	r"^\W*(?:(?:please|ok(?:ay)?|now|so|and|well|hey|hi|right|yes)\b[,\s]*)*"
	r"(?:(?:can|could|would|will|shall|may)\s+(?:you|we|i)\s+(?:please\s+)?|let'?s\s+|let\s+us\s+|"
	r"i(?:'d|\s+would)?\s+(?:want|like|love)\s+to\s+|i\s+wanna\s+)?(?:please\s+)?")
_TAIL = r"(?:\s+(?:please|now|instead|then))*\W*$"
_CLAW = r"vision\s?claw(?:'?s)?"
# VisionClaw's own chat, named so that no other program's can be meant; and the chat, where the verb says going on in it.
_OWN = rf"(?:(?:the|this|your)\s+)?(?:{_CLAW}\s+chat|(?<=your\s)chat)(?:\s+window)?"
_CHAT = rf"(?:(?:the|your)\s+)?(?:{_CLAW}\s+)?chat(?:\s+window)?"
_NOUNS = (
	r"picture|photo|photograph|image|screenshot|description|conversation|discussion|request|answer|window|screen|page")
_THIS = rf"(?:(?:this|that|the|our)\s+(?:{_NOUNS})|this|that|it|these|those)"
_INTO = r"(?:over\s+)?(?:into|in\s+to|in|to|inside)"
_WISHES = tuple(re.compile(_LEAD + shape + _TAIL, re.IGNORECASE) for shape in (
	# "continue this in the chat", "go on with this in the chat", "carry this on in the VisionClaw chat", "keep going in chat"
	rf"(?:continue|carry\s+on|go\s+on|move\s+on|keep\s+(?:going|talking|on)|proceed)(?:\s+(?:with|about|on)?\s*{_THIS})?\s+(?:over\s+)?in\s+{_CHAT}",
	rf"(?:carry|keep)\s+{_THIS}\s+(?:on|going)\s+in\s+{_CHAT}",
	# "take this to the chat", "bring that over into the chat", "open this picture in the chat"
	rf"(?:take|move|bring|carry|transfer|hand|switch|open|continue)\s+{_THIS}\s+{_INTO}\s+{_CHAT}",
	# "send this to your chat": "the chat" alone may be the program's the user is in
	rf"(?:send|put|show|add)\s+{_THIS}\s+{_INTO}\s+{_OWN}",
	# "let's talk about this in the chat", "discuss this picture in the chat", "chat about this photo"
	rf"(?:talk|speak|chat|ask)\s+(?:some\s+)?(?:more\s+)?about\s+{_THIS}\s+in\s+{_CHAT}",
	rf"discuss\s+{_THIS}(?:\s+further)?\s+in\s+{_CHAT}",
	rf"chat\s+(?:with\s+you\s+)?about\s+{_THIS}",
	# "open the VisionClaw chat", "take me to your chat"
	rf"(?:open|start|launch|go\s+to|switch\s+to|bring\s+up|show(?:\s+me)?|take\s+me\s+to|get\s+me\s+to)\s+(?:up\s+)?{_OWN}",
))


def wish(text):
	"""Whether words typed or spoken into the Ask window or the description window's question box ask to go on in the
	VisionClaw chat, and for nothing else."""
	words = " ".join(str(text or "").replace("’", "'").split())
	return bool(words) and any(shape.match(words) for shape in _WISHES)


# --- What the user is told ---

def _count(number, one, many):
	return one if number == 1 else many.format(number=number)


def pictureSentence(doc):
	"""The attached picture in one sentence: its size, and how many words OCR read in it."""
	width, height = doc.info.get("width", 0), doc.info.get("height", 0)
	said = f"The picture is attached, {width} by {height} pixels"
	read = doc.info.get("ocr")
	if read is not None:
		count = len(read.split())
		said += "; " + (_count(count, "one word was", "{number} words were") + " read in it by OCR" if count
			else "OCR read no words in it")
	return said + "."


def text(carried, picture=""):
	"""The sentence that begins what was carried, shown in the conversation and said once; "" where there is nothing to say.
	picture: what is said of the attached picture, or why it is not attached."""
	parts = []
	if carried.kind == DESCRIPTION:
		parts.append("Continued from the description window.")
		if picture:
			parts.append(picture)
		if carried.turns:
			asked = len(carried.turns) - 1
			parts.append("Its description" + (
				_count(asked, " and the question you asked about it follow", " and the {number} questions you asked about it follow")
				if asked > 0 else " follows") + ", as a model saw the picture, which can be wrong.")
	elif carried.turns:
		parts.append("Continued from the Ask VisionClaw window: your last request and its answer follow.")
	if carried.typed:
		parts.append(TYPED)
	return " ".join(parts)


TYPED = "What you typed is in the Message box; Enter sends it."
