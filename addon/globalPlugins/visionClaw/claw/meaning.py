# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - search by meaning in the chat's attached files, as plain logic (Group 8c, idea 21 of docs/PLAN-chatbot.md): the
# small model that turns a text into numbers which are close where the meaning is close, where it is kept, what the user's
# words ask of it, how its numbers and the words' own search are put together, and every sentence. The owner's yes to it, asked
# on 2026-12-21 (O5): "B, download and measure": built only because it found more than the way without a download.
# - **One model, downloaded only when the user asks for it and after a question**: Qwen3-Embedding 0.6B, from the Qwen team's own
#   page, pinned to a revision with its size and SHA-256. Never another model or publisher without the owner's yes. It is no part
#   of claw/catalog.py or models.json: a fetched list can add none.
# - **Without it everything works as before**, by the words of the question.
# - It only finds passages. It writes nothing, and nothing of a file or a question is kept or sent.
# What was measured, and the numbers below, are in docs/STATUS.md ("Group 8c, idea 21"). No NVDA imports.

import re

from . import voice

_REPO = "Qwen/Qwen3-Embedding-0.6B-GGUF"
MODEL = {
	"id": "qwen3-embedding-0.6b", "dir": "qwen3-embedding-0.6b", "name": "Qwen3-Embedding 0.6B", "quant": "Q8_0", "memoryGb": 0.8,
	"licence": "Apache 2.0", "source": _REPO,
	# Read on Hugging Face's API on 2026-12-21, and the file checked against its SHA-256 after the download.
	"files": (voice._file(_REPO, "370f27d7550e0def9b39c1f16d3fbaa13aa67728", "Qwen3-Embedding-0.6B-Q8_0.gguf", 639150592,
		"06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439"),),
}
# The question's side as the model's card asks for it (read on 2026-12-21); passages go in as they are.
INSTRUCT = "Instruct: Given a question about the user's documents, find the passages that answer it\nQuery:"
# How much the words' own search adds to the nearness (0 to 1): enough that a question that names a code or a name finds it.
WORDS = 0.1
# The least nearness of a file's best passage for a question that shares no word with the files to be taken as about them.
LEAST = 0.42


class Store(voice.Store):
	"""The model on this computer, in a folder of its own inside VisionClaw's data."""

	def chosen(self, preferredId=""):
		return MODEL if self.installed(MODEL) else None

	def wanted(self, preferredId=""):
		return MODEL

	def path(self):
		return self._path(MODEL, MODEL["files"][0])

	def stored(self):
		got = self.bytesOnDisk(MODEL)
		return [(MODEL, got, self.installed(MODEL))] if got else []


def passageText(piece):
	return f"{piece.title}\n{piece.text}"


def nearness(question, vectors):
	"""How near each passage is to the question, 0 to 1. The engine gives numbers of length one, so the sum of their products
	is the cosine."""
	return [max(0.0, sum(map(float.__mul__, question, vector))) if vector is not None else 0.0 for vector in vectors]


def together(near, words):
	"""One score from the nearness and the words' own search (BM25), so that neither a casual question nor an exact word is
	lost."""
	most = max(words, default=0) or 1.0
	return [one + WORDS * two / most for one, two in zip(near, words)]


# --- What the words ask ---

GET, REMOVE, INFO = "get", "remove", "info"
_THING = (
	r"(?:(?:the\s+)?(?:(?:search(?:ing)?|find(?:ing)?)\s+by\s+meaning|meaning\s+search|embeddings?\s+model|"
	r"model\s+(?:for|that)\s+(?:search(?:es|ing)?|finds?|finding)\s+(?:things\s+)?by\s+meaning|search(?:ing)?\s+by\s+meaning\s+model))")
_LEAD = r"^\W*(?:(?:please|ok(?:ay)?|now|yes)[,\s]+)*(?:(?:can|could|would)\s+you\s+(?:please\s+)?|i\s+(?:want|would\s+like|need)\s+(?:you\s+)?(?:to\s+)?)?"
_TAIL = r"(?:\s+(?:please|now|for\s+me|on\s+this\s+computer|from\s+(?:this|my)\s+computer|again))*\W*$"
_GET = re.compile(_LEAD + r"(?:get|download|install|set\s+up|add|turn\s+on|enable|use)\s+" + _THING + _TAIL, re.IGNORECASE)
_REMOVE = re.compile(_LEAD + r"(?:delete|remove|uninstall|get\s+rid\s+of|erase|turn\s+off|disable)\s+" + _THING + _TAIL, re.IGNORECASE)
_INFO = re.compile(
	r"^\W*(?:what(?:'s|\s+is)|what\s+does|is|do\s+i\s+have|have\s+i\s+got|how\s+does|do\s+you\s+have|are\s+you\s+using|can\s+you\s+do)\s+"
	+ _THING + r"(?:\s+(?:do|work|on|here|ready|installed|set\s+up|turned\s+on))?" + _TAIL, re.IGNORECASE)


def wish(message):
	"""GET, REMOVE or INFO where the whole message asks exactly that, else None."""
	words = " ".join(str(message or "").replace("’", "'").split())
	for kind, pattern in ((GET, _GET), (REMOVE, _REMOVE), (INFO, _INFO)):
		if pattern.match(words):
			return kind
	return None


# --- What is said ---

ASK = "get search by meaning"
_WHAT = (
	"Search by meaning finds the part of an attached file that answers your question also where the file uses other words: ask "
	"\"can I have a cat?\", and it finds \"no animals may be kept\".")
DOWNLOADING = "The model for search by meaning is still being downloaded."
READY = "Search by meaning is ready. VisionClaw uses it by itself for questions about attached files."
NOTHING = "The model for search by meaning is not on this computer, so there is nothing to delete."
DELETED = "Search by meaning is deleted. Questions about files are answered by the words in them, as before."
NOT_GONE = "A file of it is still there, because it is being used. Try again in a moment."
STOPPED = "The download was stopped. What arrived is kept, so asking again goes on from there."
NOT_WHOLE = "The download ended, but the file is not there whole, so it cannot be used. Asking again goes on from what arrived."
NO = "All right, nothing was downloaded."


def question(left):
	"""What the user is asked before the model is downloaded."""
	return (
		f"{_WHAT} It needs a small model on this computer. VisionClaw can download {MODEL['name']} by the Qwen team, "
		f"{voice.sizeText(left)}, from Hugging Face (huggingface.co/{MODEL['source']}). It is free, under the {MODEL['licence']} "
		"licence. It runs on this computer's processor only while it reads your files, and sends nothing anywhere. \"delete search by "
		"meaning\" removes it again. Download it now?")


def removeQuestion(count):
	return (f"Delete the model for search by meaning from this computer, {voice.sizeText(count)}? Questions about files then go by "
		"the words in them, as before, and it would have to be downloaded again.")


def infoText(ready, part=0):
	if ready:
		return (f"{_WHAT} It is on, with {MODEL['name']}, which runs on this computer's processor. A long file takes a few minutes to "
			"read that way, in the background; until then questions go by the words. \"delete search by meaning\" removes it.")
	some = f" Part of it, {voice.sizeText(part)}, is here from a download that was stopped." if part else ""
	return f"{_WHAT} Its model is not on this computer. Type \"{ASK}\" to download it; VisionClaw asks you first.{some}"
