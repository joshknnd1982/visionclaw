# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - how much a model is given to read, in one place, fit to the model that reads it and to the context this
# computer can hold for it (docs/PLAN-small-steps.md, part S2). The owner said on 2026-12-04: "the model context-window
# must also be taken into account", and on 2026-11-23 that VisionClaw must adapt to each user's hardware, the model, its
# quant and the thinking effort, "whether its a 1b parameters model or a 32b parameters mmoe model".
#
# The amounts. MEASURED holds what VisionClaw was measured with, kind by kind; every model keeps it, the smallest models
# above all. A model that is not small, where this computer holds enough context for it (ROOMY), is given more of what a
# tool or a step found (MORE): a result that is cut loses facts. Lines (the skills' sentences, scratchpad lines) are the
# same for every model: more lines were measured to lead a small model astray, and more for a larger one was not
# measured. The amounts follow the reader of the request (use): the model that fills in the forms, chooses and answers
# (LEAD), and the model that writes code (CODE). Where no reader was set (tests, a description) MEASURED is given.
#
# The ceiling. How many tokens of context one question to a model may need here (ceilingTokens): at most the largest
# context the catalog gives the model, and, where the model's own file says how much memory a token takes (kvBytes,
# claw/gguf.py) and it is known where the model runs, no more than fits there beside the model; never less than the size
# the engine starts it with. A question longer than that gets less room for its answer, down to half (fit); a question
# that still does not fit is not sent, and a sentence says why (TOO_LONG).
# No NVDA imports.

import threading

# The kinds of text a model reads.
RESULT = "result"            # a tool's result where a model is shown it whole (tools.RESULT_CHARS)
STEP = "step"                # what one step found, given to a step after it (agent.RESULT_CHARS, worksheet.RESULT_CHARS)
FOUND = "found"              # what was found so far, for planning again and for choosing the line that answers
LOOKUP = "lookup"            # the passages of what was looked up, for an answer (lookup.BUDGET)
GUIDE = "guide"              # the sentences of the skills that fit a request (skills.GUIDE_CHARS)
CODE = "code"                # a whole add-on, shown to the model that reviews or corrects it
METHOD = "method"            # one method of an add-on that fails, shown to the model that corrects it
PIECE = "piece"              # the lines of one piece of an add-on, shown back with what is wrong with them
NOTES = "notes"              # scratchpad lines given to a step (scratchpad.FED_NOTES)
CONTEXT_NOTES = "context notes"  # scratchpad lines given to the model that chooses (scratchpad.CONTEXT_NOTES)
CODER_NOTES = "coder notes"  # scratchpad lines given to the writer of an add-on (scratchpad.CODER_NOTES)

# The pieces of a program that was taken apart (taketools.py), for the few sentences on what it does.
PROGRAM = "program"
# What VisionClaw was measured with: characters for a text, a count for lines. Each was the number in its own module
# before 2026-12-04, and the routing and answer sets were measured with them with Qwen3.5 0.8B, 2B, 4B and 9B and
# Qwen2.5 Coder 1.5B and 7B (docs/STATUS.md).
MEASURED = {
	RESULT: 1500, STEP: 500, FOUND: 1200, LOOKUP: 1150, GUIDE: 520, CODE: 5000, METHOD: 2500, PIECE: 1500,
	NOTES: 3, CONTEXT_NOTES: 2, CODER_NOTES: 2, PROGRAM: 6000,
}
# Counted in lines, not in characters.
LINES = frozenset((NOTES, CONTEXT_NOTES, CODER_NOTES))
# Read by the model that writes code; every other kind by the model that fills in the forms, chooses and answers.
CODE_KINDS = frozenset((CODE, METHOD, PIECE, CODER_NOTES))
# How many times as much a model that is not small is given of what was found, where it has room (ROOMY). Not given more:
# the lines, the passages looked up for an answer (the answer sets were measured with them as they are), and code (more
# of it was not measured with a real coder).
MORE = {RESULT: 2, STEP: 2, FOUND: 2}
# More only where this computer holds at least this many tokens of context for the model: twice what is found costs a
# few hundred tokens, which a context of this size has to spare.
ROOMY = 8192

# The VisionClaw chat (claw/chat.py; docs/PLAN-chatbot.md, 4.3): each part of what the model reads gets a share of the
# context a question may have here, in percent. These are the plan's first numbers, not measured: measure before changing
# them (Phase 9 of the plan). The answer's share is its least; the rest goes where it is needed. While no file is attached
# (Phase 1 attaches none), the shares of the digests and the passages go to the earlier turns (chatShare, unused).
CHAT_SYSTEM, CHAT_DIGESTS, CHAT_PASSAGES, CHAT_TURNS, CHAT_ANSWER = "system", "digests", "passages", "turns", "answer"
CHAT_SHARES = {CHAT_SYSTEM: 15, CHAT_DIGESTS: 10, CHAT_PASSAGES: 35, CHAT_TURNS: 25, CHAT_ANSWER: 15}


def chatShare(kind, room, unused=()):
	"""How many tokens of a context of room tokens the chat's part kind may take; the shares of the kinds in unused go to
	the earlier turns."""
	room = max(0, int(room or 0))
	percent = CHAT_SHARES[kind]
	if kind == CHAT_TURNS:
		percent += sum(CHAT_SHARES[other] for other in unused if other in CHAT_SHARES and other != CHAT_TURNS)
	return room * percent // 100


# How long the passages of the attached files may take a model to read before an answer to a question about them can begin, and
# how much of them it is given however slowly it reads. Measured on 2026-12-21 with a long chat beside VisionClaw's own user
# guide, on the owner's computer: a question's passages were read in 2 s by Qwen3.5 4B whole on the graphics card, 8 s by
# Qwen4 35B A3B shared with the processor, and on the processor alone in 28 s and 52 s. Of 312 questions, each beside its own
# document and beside that and the guide, the passage that answers was given for 216 with 17,000 characters of passages, for
# 212 with 9,000 and for 209 with 6,000 (tests/eval_meaning.py).
CHAT_READ_SECONDS = 15.0
CHAT_LEAST_PASSAGES = 6000
# Seconds a processor alone takes for 1000 characters, where the model was not timed yet: between the two measured.
CHAT_PROCESSOR_READS = 2.5


def pacedPassages(chars, rate):
	"""How many characters of passages a model is given: chars, or what it reads in CHAT_READ_SECONDS where it reads slowly,
	never fewer than CHAT_LEAST_PASSAGES (or chars, where that is less). rate: the seconds it takes here for 1000 characters
	(claw/pace.py), or None where that is not known."""
	if not rate or rate <= 0:
		return chars
	return min(chars, max(CHAT_LEAST_PASSAGES, int(CHAT_READ_SECONDS * 1000.0 / rate)))


# The notes Goose's model is given before a task (claw/goosehints.py). They stand before everything else and do not change while it works, so the engine reads them once for a task and they cost
# their time only then: all of them take Qwen3 14B, shared between the owner's graphics card and his processor, about 11 seconds (100 pieces a second, read in the
# engine's own log of 2026-12-23). A model with little room, or one that reads slowly here, gets the most useful ones only.
GOOSE_NOTES, GOOSE_NOTES_LEAST, GOOSE_NOTES_SECONDS = 4600, 1300, 20.0


def gooseNotes(context, rate=None):
	"""How many characters of notes a model is given with a coding task. context: the pieces it holds here; rate: the seconds it takes for 1000 characters, or None."""
	room = GOOSE_NOTES if (context or 0) > 12288 else GOOSE_NOTES // 2
	if rate and rate > 0:
		room = min(room, int(GOOSE_NOTES_SECONDS * 1000.0 / rate))
	return max(GOOSE_NOTES_LEAST, room)


# The kinds of model, from the catalog's facts (tierOf).
TINY, SMALL, EVERYDAY, LARGE = "tiny", "small", "everyday", "large"
LEAD, CODER = "lead", "code"

# The engine keeps each token of the context as keys and values of two bytes (f16): llama.cpp's own default, which
# VisionClaw does not change (engine.py, backend.engineArgs).
KV_BYTES = 2
# A question whose answer has less room than this is not sent.
MIN_ANSWER = 64
# Said where a question is longer than the model can take in here. {need}, {ceiling}: tokens.
TOO_LONG = (
	"What the model was given to read is longer than it can take in on this computer: about {need} tokens, and this "
	"computer holds {ceiling} for it. Nothing was asked.")


def tierOf(entry):
	"""What kind of model a catalog entry is: TINY (never suggested), SMALL, EVERYDAY, LARGE (the model for hard cases or
	a mixture of experts); None where the entry does not say whether it is small (a made-up entry)."""
	if not isinstance(entry, dict) or "small" not in entry:
		return None
	if entry.get("suggest") is False:
		return TINY
	if entry.get("small"):
		return SMALL
	if entry.get("edge") or entry.get("moe"):
		return LARGE
	return EVERYDAY


class Reader:
	"""The model that reads: its catalog entry, and the most context a question to it may need here (None: not known,
	then the largest context the catalog gives it)."""

	__slots__ = ("entry", "ceiling", "tier")

	def __init__(self, entry=None, ceiling=None):
		self.entry = entry if isinstance(entry, dict) else None
		self.ceiling = ceiling if isinstance(ceiling, int) and ceiling > 0 else None
		self.tier = tierOf(self.entry)

	def room(self):
		"""How many tokens of context a question to it may have, or None where nothing says."""
		if self.ceiling is not None:
			return self.ceiling
		top = (self.entry or {}).get("maxContext")
		return top if isinstance(top, int) and top > 0 else None

	def more(self):
		"""Whether it is given more of what was found: a model that is not small, with room for it here."""
		room = self.room()
		return self.tier in (EVERYDAY, LARGE) and room is not None and room >= ROOMY

	def amount(self, kind):
		"""How much of a kind it is given: characters, or lines for the kinds in LINES."""
		base = MEASURED[kind]
		return base * MORE.get(kind, 1) if self.more() else base

	def __repr__(self):
		return f"Reader({(self.entry or {}).get('id', '')!r}, {self.tier}, ceiling {self.ceiling})"


_LOCAL = threading.local()


def use(lead=None, code=None):
	"""Make these the readers of what this thread does until done(): lead and code are Readers, or None. Returns what was
	set before, for done."""
	before = getattr(_LOCAL, "readers", None)
	_LOCAL.readers = {LEAD: lead, CODER: code}
	return before


def done(before=None):
	"""Put back the readers that were set before use."""
	_LOCAL.readers = before


def reader(who=LEAD):
	"""The Reader of this thread's request for LEAD or CODER, or None where none was set."""
	readers = getattr(_LOCAL, "readers", None) or {}
	return readers.get(who)


def amount(kind):
	"""How much of a kind the model that reads it in this thread's request is given; MEASURED where no reader was set."""
	found = reader(CODER if kind in CODE_KINDS else LEAD)
	return found.amount(kind) if found is not None else MEASURED[kind]


def kvBytes(facts):
	"""How many bytes of memory one token of a question takes in the engine, from a model file's facts
	(claw/gguf.py): two bytes for each key and value number of every attention layer. A model with layers of its own kind
	in between (full_attention_interval, as Qwen3.5 has: one attention layer in four) counts only its attention layers;
	a number of key and value heads given layer by layer counts each layer's own. None where the facts do not say."""
	from . import gguf  # only the reading of a fact; gguf imports nothing of VisionClaw
	blocks = gguf.number(facts, "block_count")
	heads = gguf.number(facts, "attention.head_count")
	kvHeads = gguf.number(facts, "attention.head_count_kv", heads)
	embedding = gguf.number(facts, "embedding_length")
	if not isinstance(blocks, int) or blocks <= 0:
		return None
	if isinstance(heads, list):
		heads = max((h for h in heads if isinstance(h, int)), default=0)
	keyLength = gguf.number(facts, "attention.key_length")
	valueLength = gguf.number(facts, "attention.value_length")
	if not keyLength or not valueLength:
		if not isinstance(embedding, int) or not isinstance(heads, int) or heads <= 0:
			return None
		keyLength = keyLength or embedding // heads
		valueLength = valueLength or embedding // heads
	interval = gguf.number(facts, "full_attention_interval")
	layers = range(blocks)
	if isinstance(interval, int) and interval > 1:
		layers = [i for i in range(blocks) if (i + 1) % interval == 0]
	if isinstance(kvHeads, list):
		perLayer = [kvHeads[i] if i < len(kvHeads) else 0 for i in layers]
	else:
		perLayer = [kvHeads for _ in layers]
	total = sum(h * (keyLength + valueLength) for h in perLayer if isinstance(h, int) and h > 0)
	return total * KV_BYTES or None


def ceilingTokens(top, kvPerToken, roomBytes, sizes, usual):
	"""The most context a question to a model may need here: the largest of sizes that fits in roomBytes at kvPerToken
	bytes a token, never more than top (the catalog's largest context for the model) and never less than usual (what
	the engine starts it with, which works). Without the facts to work it out, top."""
	sizes = sorted(int(s) for s in sizes)
	top = top if isinstance(top, int) and top > 0 else sizes[-1]
	usual = min(usual if isinstance(usual, int) and usual > 0 else sizes[0], top)
	if not kvPerToken or roomBytes is None:
		return top
	fits = max(0, int(roomBytes)) // int(kvPerToken)
	held = [s for s in sizes if s <= fits]
	return max(usual, min(top, held[-1] if held else 0))


def fit(need, maxTokens, ceiling):
	"""How much room the answer to a question that needs need tokens of context (its answer's maxTokens included) is
	given under a ceiling: maxTokens where it fits, less where taking up to half of it away makes it fit, None where it
	does not fit even so."""
	if ceiling is None or need <= ceiling:
		return maxTokens
	answer = maxTokens - (need - ceiling)
	return answer if answer >= max(MIN_ANSWER, maxTokens // 2) else None
