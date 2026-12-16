# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - recall: one place that decides which lines of what VisionClaw keeps go to whom, and how many
# (docs/skillschain.md, Part 11, section 7). The stores each find their own lines as before: the user's memories by
# meaning (claw/memories.py), the scratchpads by words, topics and program (claw/scratchpad.py), the lessons about
# forms (claw/memory.py). This facade asks them, ranks what they found together, and gives a consumer a few lines,
# each labelled with the store it is from:
#
# - a budget for each consumer (the model that chooses, a link of a chain, a step, an answer, a writer of code, the
#   advisor), and never more than SMALL_MOST lines for one of the very smallest models;
# - a line far weaker than the best is left out, a line that is nearly the same text as one already chosen gives way
#   to one that says something else (claw/mmr.py), and nothing is given when nothing fits;
# - nothing at all is given in a private place (claw/learnrules.py);
# - what is given is written to the log with its store, kept for "what did you use for that", and counted for trust
#   where the store counts it.
#
# It is used by the newer consumers first: the links of a chain, and the question what was used for an answer. The
# older call sites (the model that chooses, a step, an answer) are moved over only where the answer and routing sets
# are no worse; until then they ask their stores as before, and only tell this facade what they gave, so that the
# private places hold for them too and the user can ask what was used. Plain code only. No NVDA dependencies.

import threading

from . import debuglog, mmr
from .llm import clip, uncut

# The consumers and how many lines each is given at most.
CHOOSER, LINK, STEP, ANSWER, WRITER, ADVISOR = "chooser", "link", "step", "answer", "writer", "advisor"
BUDGETS = {CHOOSER: 4, LINK: 3, STEP: 3, ANSWER: 2, WRITER: 3, ADVISOR: 2}
CONSUMER_SAID = {
	CHOOSER: "choosing what to do", LINK: "a step of a chain", STEP: "a step", ANSWER: "wording the answer",
	WRITER: "writing code", ADVISOR: "a second opinion"}
# One of the very smallest models is never given more than this.
SMALL_MOST = 2
# The stores, as the lines are labelled.
MEMORY, PAD, LESSON, INSTRUCTION = "memory", "scratchpad", "lesson", "learned instruction"
STORE_SAID = {
	MEMORY: "what you asked VisionClaw to remember, or what it noticed", PAD: "a scratchpad",
	LESSON: "a lesson about a form", INSTRUCTION: "an instruction VisionClaw learned for its answers"}
# Of a chain's link, at most this many of its lines are memories (as before the facade: orchestrator.LINK_MEMORIES).
LINK_MEMORIES = 2
# A line that fits less than this share of the best line's fit is left out.
RELATIVE = 0.5
LINE_CHARS = 160


class Line:
	"""One line that was recalled. store: where it is from; ident: what it is known by there; text: what it says."""

	__slots__ = ("store", "ident", "text", "score", "note")

	def __init__(self, store, ident, text, score=0.0, note=None):
		self.store, self.ident, self.text, self.score, self.note = store, ident, " ".join(str(text or "").split()), score, note

	def labelled(self):
		return f"From {STORE_SAID.get(self.store, self.store)}: {self.text}"

	def __repr__(self):
		return f"Line({self.store}, {self.ident!r}, {self.text!r})"


def budget(consumer, small=False):
	"""How many lines a consumer is given at most; one of the very smallest models never more than SMALL_MOST."""
	most = BUDGETS.get(consumer, 2)
	return min(most, SMALL_MOST) if small else most


class Recall:
	"""memories, pads, lessons: the stores, each or None. curator: the gate and the trust (claw/curator.Curator), or
	None, in which case no place is private and nothing is counted."""

	def __init__(self, memories=None, pads=None, lessons=None, curator=None):
		self.memories, self.pads, self.lessons, self.curator = memories, pads, lessons, curator
		self._lock = threading.Lock()
		# What the running request was given, in order: (consumer, the words it was found by, [Line]).
		self._used = []
		# What the request before it was given, and its words: for "what did you use for that".
		self.before, self.beforeSaid = [], ""

	def allowed(self):
		"""Whether anything may be recalled where the user is: never in a private place."""
		return self.curator is None or self.curator.mayRecall()

	def begin(self):
		"""A request begins: what the last one was given is kept for a question about it."""
		with self._lock:
			self._used = []

	def end(self, said=""):
		"""A request ended: what it was given becomes what "the last answer" was given, unless the request was itself
		the question about that."""
		with self._lock:
			self.before, self.beforeSaid, self._used = list(self._used), str(said or ""), []

	def told(self, consumer, words, lines):
		"""A call site that asked its store itself says what it gave: [(store, ident, text)] or Lines."""
		found = [line if isinstance(line, Line) else Line(*line) for line in lines or ()]
		if not found:
			return
		with self._lock:
			self._used.append((consumer, str(words or ""), found))
		if self.curator is not None:
			for line in found:
				if line.store == MEMORY and line.ident:
					self.curator.given("observed memory", line.ident)

	# The stores.

	def _memories(self, words, program, limit):
		if self.memories is None or limit <= 0:
			return []
		found = []
		kept = self.memories.all()
		low = (program or "").lower()
		chosen = [entry for entry in reversed(kept) if low and entry.program and entry.program.lower() == low][:2]
		from . import memories as memoriesModule
		chosen += [entry for entry in self.memories.find(words, limit, cover=memoriesModule.RECALL_COVER) if entry not in chosen]
		asked = memoriesModule.recallWords(words)
		for entry in chosen[:limit]:
			have = memoriesModule.recallWords(entry.text() + " " + entry.asked)
			cover = len(asked & have) / len(asked) if asked else 0.0
			# As long as a memory was always given to a model (memories.recall); those about the program in front first.
			found.append(Line(MEMORY, entry.name, clip(entry.text(), LINE_CHARS), (2.0 if low and entry.program.lower() == low else 1.0) + cover))
		return found

	def _pads(self, words, program, limit):
		if self.pads is None or limit <= 0:
			return []
		from . import memories as memoriesModule
		asked = memoriesModule.recallWords(words)
		found = []
		for note in self.pads.notesFor(words, program, limit):
			have = memoriesModule.recallWords(note.text)
			cover = len(asked & have) / len(asked) if asked else 0.0
			# What helped before comes first: half to one and a half times, as the scratchpads rank their own lines.
			found.append(Line(PAD, note.text, note.text, (0.5 + cover) * (0.5 + note.trust()), note))
		return found

	def _lessons(self, words, limit):
		if self.lessons is None or limit <= 0:
			return []
		return [Line(LESSON, text, text, 0.6) for text in self.lessons.search(words, limit)]

	def lines(self, consumer, words, program="", small=False, stores=(MEMORY, PAD, LESSON), given=None, keep=True):
		"""The few lines that go to one consumer for these words, the best first, each labelled with its store. Empty
		in a private place and where nothing fits. given: a list the scratchpad lines are added to, so that how the
		request went is counted on them (scratchpad.Pads.judge). keep False: what is given is not kept for "what did you
		use for that" and not counted for trust, and nothing is written to the log: for the VisionClaw chat, of which
		nothing is learned or logged (docs/PLAN-chatbot.md, 4.7). Never raises: a store that fails gives nothing."""
		most = budget(consumer, small)
		if not self.allowed() or most <= 0 or not str(words or "").strip():
			return []
		found = []
		for store, read in ((MEMORY, lambda: self._memories(words, program, LINK_MEMORIES if consumer == LINK else most)),
				(PAD, lambda: self._pads(words, program, most)), (LESSON, lambda: self._lessons(words, most))):
			if store not in stores:
				continue
			try:
				found += read()
			except Exception as e:
				debuglog.error("recall", f"The store {store} could not be read for {consumer}", e)
		if not found:
			return []
		found.sort(key=lambda line: -line.score)
		best = found[0].score
		found = [line for line in found if line.score >= RELATIVE * best]
		order = mmr.order([line.score for line in found], [line.text for line in found], most)
		chosen = [found[at] for at in order]
		if not keep:
			return chosen
		debuglog.log("recall", f"Given for {CONSUMER_SAID.get(consumer, consumer)} ({words!r}): "
			+ "; ".join(f"{line.store} {line.ident!r}" for line in chosen))
		if given is not None:
			given.extend(line.note for line in chosen if line.note is not None)
		self.told(consumer, words, chosen)
		return chosen

	def explainText(self, oneModel=False):
		"""What the answer before this request was given, in words: the lines, each with where it is from and what it
		was used for. Plain code says it; a model does not know what it was given. oneModel: one model does both
		jobs, and is then never called two."""
		models = "its model" if oneModel else "its models"
		with self._lock:
			used, said = list(self.before), self.beforeSaid
		if not used:
			return ("For the last answer VisionClaw used nothing that it remembers, wrote down or learned: only your "
				"words, where you were, and what its tools found.")
		lines = [f"For \"{uncut(said)}\", VisionClaw gave {models} this from what it keeps:" if said
			else f"For the last answer, VisionClaw gave {models} this from what it keeps:"]
		seen = set()
		for consumer, _words, found in used:
			for line in found:
				mark = (line.store, line.text)
				if mark in seen:
					continue
				seen.add(mark)
				lines.append(f"For {CONSUMER_SAID.get(consumer, consumer)}, from {STORE_SAID.get(line.store, line.store)}: {line.text}")
		lines.append("To take away something it learned by itself, say: forget what you learned about, and a word of it. "
			"To forget something you asked it to remember, say: forget, and what.")
		return "\n".join(lines)
