# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - one request from the user: its steps, its progress, and the switch that stops it.
# No NVDA dependencies.

import re
import threading
import time

from . import debuglog

# States of a task.
UNDERSTANDING, PLANNING, AGREEING, WAITING, WORKING, CHECKING = (
	"understanding", "planning", "agreeing", "waiting", "working", "checking")
DONE, FAILED, CANCELLED = "done", "failed", "cancelled"
FINISHED = (DONE, FAILED, CANCELLED)

# Kinds of progress event. STATE and STEP are worth speaking; the rest go to the task window's log.
STATE, STEP, DETAIL, TALK, THINK, ANSWER, ERROR = "state", "step", "detail", "talk", "think", "answer", "error"
# A piece of the answer, said while the model writes the rest (claw/orchestrator.py). The ANSWER event still comes,
# with the whole answer for reading; task.streamed then says that it was said already.
SAY = "say"

PENDING, RUNNING, STEP_DONE, STEP_FAILED, SKIPPED = "pending", "running", "done", "failed", "skipped"
# A step that was not done because what it depends on did not hold: "if you see the Recycle Bin, open it", and
# the Recycle Bin is not there. That is no failure.
NOT_NEEDED = "not needed"


class Cancelled(Exception):
	"""The user stopped the task."""


# --- Slots: what one step passes on to another under a name ---

# The kinds of value a slot holds: a text, lines of text, a number, a path, yes or no, names.
TEXT, LINES, NUMBER, PATH, BOOL, NAMES = "text", "lines", "number", "path", "bool", "names"
SLOT_KINDS = (TEXT, LINES, NUMBER, PATH, BOOL, NAMES)
# A slot is small: it is what the next small step is handed. What is longer stays whole in the step's result and in
# the work sheet, and the slot holds the part that matters, which whoever writes it chooses and marks as a part.
SLOT_CHARS = 2000
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,39}$")


class Slot:
	"""One named value. kind: one of SLOT_KINDS. by: which step wrote it, in a few words, for the work sheet.
	part: the value is only the part that matters of something longer, which is whole in the step's result."""

	__slots__ = ("name", "kind", "value", "by", "part")

	def __init__(self, name, kind, value, by="", part=False):
		self.name, self.kind, self.value, self.by, self.part = name, kind, value, by, part

	def text(self):
		"""The value as text, as a form or a sentence takes it: lines and names one to a line, yes or no in words."""
		if self.kind in (LINES, NAMES):
			return "\n".join(self.value)
		if self.kind == BOOL:
			return "yes" if self.value else "no"
		return str(self.value)

	def size(self):
		return len(self.text())


class Slots:
	"""The named values the steps of one request pass on: one step writes a slot, plain code hands it to the form
	of a later step (tools.slot), so that no model copies a value from one result into the next form.
	A value that does not fit its kind, or is longer than SLOT_CHARS, is refused with ValueError: nothing is cut
	here, and whoever writes the slot gives the part that matters and says that it is a part."""

	def __init__(self, limit=SLOT_CHARS):
		self.limit = limit
		self._slots = {}

	@staticmethod
	def _fitted(kind, value):
		"""The value as its kind keeps it; ValueError where it is no value of that kind."""
		if kind == NUMBER:
			if isinstance(value, bool) or not isinstance(value, (int, float)):
				number = float(str(value).strip())
				value = int(number) if number == int(number) and "." not in str(value) else number
			return value
		if kind == BOOL:
			if isinstance(value, str):
				said = value.strip().lower()
				if said not in ("yes", "no", "true", "false", "on", "off"):
					raise ValueError(f"{value!r} is neither yes nor no")
				return said in ("yes", "true", "on")
			return bool(value)
		if kind in (LINES, NAMES):
			items = value.splitlines() if isinstance(value, str) else list(value)
			return tuple(text for text in (" ".join(str(item).split()) for item in items) if text)
		return str(value)

	def set(self, name, value, kind=TEXT, by="", part=False):
		"""Write a slot; the same name again replaces what was there. Returns the Slot."""
		if not _NAME.match(str(name or "")):
			raise ValueError(f"{name!r} is no name for a slot: a letter, then letters, digits or underscores")
		if kind not in SLOT_KINDS:
			raise ValueError(f"{kind!r} is no kind of slot; the kinds are {', '.join(SLOT_KINDS)}")
		if value is None:
			raise ValueError(f"The slot {name} was given nothing")
		slot = Slot(name, kind, self._fitted(kind, value), " ".join(str(by or "").split()), bool(part))
		if slot.size() > self.limit:
			raise ValueError(
				f"The slot {name} would hold {slot.size()} characters, and a slot holds at most {self.limit}. "
				"Give the part that matters and say that it is a part.")
		self._slots[name] = slot
		return slot

	def fits(self, value, kind=TEXT):
		"""Whether a value could be written as a slot of this kind: it is of the kind and short enough."""
		try:
			return Slot("x", kind, self._fitted(kind, value)).size() <= self.limit
		except (TypeError, ValueError):
			return False

	def has(self, name):
		return name in self._slots

	def get(self, name, default=None):
		slot = self._slots.get(name)
		return default if slot is None else slot.value

	def slot(self, name):
		return self._slots.get(name)

	def names(self):
		return list(self._slots)

	def clear(self):
		self._slots.clear()

	def __len__(self):
		return len(self._slots)

	def __bool__(self):
		return bool(self._slots)

	def forField(self, name, spec=None):
		"""The slot's value as a field of a form takes it: as it is where the field is a number, yes or no, or a
		list, else as text."""
		slot = self._slots[name]
		wants = (spec or {}).get("type")
		if wants in ("number", "integer") and slot.kind == NUMBER:
			return int(slot.value) if wants == "integer" else slot.value
		if wants == "boolean" and slot.kind == BOOL:
			return slot.value
		if wants == "array" and slot.kind in (LINES, NAMES):
			return list(slot.value)
		return slot.text()

	def lines(self, names=None):
		"""The slots in sentences, one to a line, for the work sheet and for what a step is given: every slot, or
		those of the names given that are there."""
		lines = []
		for name in (self._slots if names is None else names):
			slot = self._slots.get(name)
			if slot is None:
				continue
			about = slot.kind + (f", from {slot.by}" if slot.by else "") + (", a part of something longer" if slot.part else "")
			value = slot.text()
			lines.append(f"- {name} ({about}): " + (value if "\n" not in value else "\n  " + value.replace("\n", "\n  ")))
		return lines


class Step:
	def __init__(self, title, tool, detail="", part="", recipe=None):
		self.title = title
		self.tool = tool
		self.detail = detail
		# The part of the user's request this step is for, in their own words.
		self.part = part
		# The recipe the step comes from, or None if a model wrote the step itself.
		self.recipe = recipe
		# What the chosen skills say about this kind of step (claw/skills.py), for the models that work on it.
		self.guide = ""
		self.status = PENDING
		self.result = ""
		# What its tool gave back beside the sentence in result (tools.Result): plain facts for plain code, what it
		# changed, and the files it made. Empty for a tool that gives a plain text, as nearly all do.
		self.data = {}
		self.changed = ()
		self.artifacts = ()
		# The slots of the request (Slots) this step is given beside what the steps before it found: their names.
		self.reads = ()
		# What was learned if the step first failed and then worked; kept in memory after the task.
		self.lesson = ""
		# A step that checks what others depend on has `test`, which says from its result whether that holds, and
		# `said`, which makes the sentence the user is told; `holds` is what the test said once the step is done.
		# A step that depends on one has it as `onlyIf` (planner.conditional).
		self.test = None
		self.said = None
		self.holds = None
		self.onlyIf = None

	def asDict(self):
		return {"title": self.title, "tool": self.tool, "detail": self.detail}

	def __repr__(self):
		return f"Step({self.tool}: {self.title!r}, {self.status})"


class Task:
	"""onEvent(task, kind, text) is called for every progress event, from the task's worker thread."""

	def __init__(self, request, onEvent=None, reasoning="auto"):
		self.request = request
		self.reasoning = reasoning
		self.cancel = threading.Event()
		self.state = UNDERSTANDING
		self.steps = []
		self.current = -1
		self.answer = ""
		self.log = []
		self.started = time.monotonic()
		self._onEvent = onEvent
		# What the task is doing right now, in a few words, for "where are we?".
		self.activity = ""
		# What it waits for at this moment, such as a model that is starting or answering: a sentence, or a function
		# that gives one as it is when it is asked for (claw/llm.py sets it for every question to a model). None
		# when it waits for nothing.
		self.now = None
		# Set when the task could not start because a model has not been downloaded: "vision" or "coder".
		self.missing = None
		self.params = None
		# Whether the answer was said a piece at a time while the model wrote it (SAY events).
		self.streamed = False
		# What the steps pass on to each other under a name (Slots).
		self.slots = Slots()
		# What the user was asked while the request ran and what they chose, as (question, choice in words or None),
		# in order: kept in memory with what the request did (claw/curator.py), never written anywhere.
		self.asked = []
		# What the tool that was called last gave back beside its sentence (tools.Result), or None.
		self.toolResult = None
		# What each question to a model took while the request ran, as the engine measured it (claw/speed.py), and
		# whether the question being asked now words the answer the user hears (set by the orchestrator).
		self.speeds = []
		self.wording = False
		# When the request ended (time.monotonic()), or None while it runs.
		self.ended = None

	def emit(self, kind, text):
		self.log.append((time.monotonic() - self.started, kind, text))
		# Everything the user could have heard or read of a request is in VisionClaw's log too, whole.
		debuglog.log(f"task {kind}", text)
		if kind in (STATE, STEP):
			self.activity = text
		if self._onEvent is not None:
			try:
				self._onEvent(self, kind, text)
			except Exception:  # a broken listener must not stop the task
				pass

	def setState(self, state, text):
		self.state = state
		if state in FINISHED and self.ended is None:
			self.ended = time.monotonic()
		self.emit(STATE, text)

	def check(self):
		"""Call often. Leaves the task at once if the user stopped it."""
		if self.cancel.is_set():
			raise Cancelled()

	def stop(self):
		self.cancel.set()

	@property
	def finished(self):
		return self.state in FINISHED

	def seconds(self):
		return int(time.monotonic() - self.started)

	def progress(self):
		"""Where the task is, as (state, step number or 0, number of steps, activity, seconds)."""
		return (self.state, self.current + 1 if self.steps else 0, len(self.steps), self.activity, self.seconds())

	def nowText(self):
		"""What the task waits for at this moment, in a sentence, or ""."""
		now = self.now
		try:
			return str((now() if callable(now) else now) or "")
		except Exception:
			return ""

	def statusText(self):
		"""What it is doing and what it waits for, for a status update."""
		return " ".join(part for part in (self.activity, self.nowText()) if part)
