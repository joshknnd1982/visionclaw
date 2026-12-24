# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the tools the models can use. A tool is a small form (its fields) and a Python function that
# does the work. The models only ever fill in forms. No NVDA dependencies; the NVDA tools are in nvdatools.py.

import time

from . import debuglog, errors, reading
from .llm import uncut

# How much of a tool's result a model is shown at most, where a model is shown it whole. The result itself is kept
# whole, and what the user is told of it is never cut: a model's own prompt is trimmed where it is made. As measured;
# claw/reading.py gives a model that is not small more of it where it has room.
RESULT_CHARS = reading.MEASURED[reading.RESULT]
# The tool every plan ends with. The orchestrator runs it itself.
ANSWER = "answer"
# How a tool's result reaches the user at the end of a task.
VERBATIM, SUMMARIZE = "verbatim", "summarize"


class ToolError(Exception):
	"""A tool could not do what was asked. The message is shown to the model so it can correct the form.
	data: plain facts about what went wrong beside the sentence, as a dictionary, or None (see Result)."""

	def __init__(self, message="", data=None):
		super().__init__(message)
		self.data = data


class Result:
	"""What a tool gives back when it has more to give than a sentence. A tool may still return a plain text.
	text: what the user is told and what the next step reads, kept whole, as a plain text result is.
	data: plain facts beside the sentence, as a dictionary, for plain code: a number that was read, the lines that
	were found, how a program ended. A model is not shown it unless plain code puts it into words.
	changed: what the tool changed, one short sentence or name for each thing; nothing for a tool that only looked.
	artifacts: the files it made or left, as paths."""

	__slots__ = ("text", "data", "changed", "artifacts")

	def __init__(self, text, data=None, changed=(), artifacts=()):
		self.text = "" if text is None else str(text)
		self.data = dict(data) if data else {}
		self.changed = tuple(str(item) for item in (changed or ()))
		self.artifacts = tuple(str(item) for item in (artifacts or ()))

	def __str__(self):
		return self.text

	def __repr__(self):
		return f"Result({self.text!r}, data={self.data!r}, changed={self.changed!r}, artifacts={self.artifacts!r})"


class FromSlot:
	"""Marks a field of a form that plain code fills in from a slot of the request (task.Slots): what an earlier
	step passed on under a name. Written as "auto": slot("files") in a tool's fields."""

	__slots__ = ("name",)

	def __init__(self, name):
		self.name = str(name)

	def __repr__(self):
		return f"slot({self.name!r})"


def slot(name):
	"""For a tool's field: filled in by plain code from the slot of this name, so that no model copies a value
	from one result into the next form."""
	return FromSlot(name)


def lastResult(task):
	"""What the tool that was called last for this task gave back beside its sentence, as a Result, or None where
	it gave a plain text. Registry.call keeps it on the task; whoever ran the step reads it right after the call."""
	found = getattr(task, "toolResult", None)
	return found if isinstance(found, Result) else None


# What is not a fault of a tool but ends more than its step: the user stopped the request or said no to all of
# it, or the engine is gone. These are passed on to whoever runs the request. By name, because the classes
# live in modules this one must not depend on.
# A request that only finds something out (task.onlyLooks: a question asked in the VisionClaw chat, docs/PLAN-chatbot.md,
# Phase 6, "a question never changes anything") runs no tool that changes something; this is its step's sentence. It says
# what to do instead in general words, and gives no example: a model may read it (CLAUDE.md, "Never put an example in a
# message a model reads after a failure"). It is sorted as a refusal (claw/errors.py), so it is not tried again.
ONLY_LOOKS = (
	"Nothing was changed: this was asked as a question, and VisionClaw does not change anything for a question; "
	"{title} would change something. To have it done, ask for it as something to do rather than as a question.")

PASSED_ON = frozenset(("Cancelled", "Declined", "EngineError", "LLMError", "ModelMissing"))
PASSED_ON_KINDS = (KeyboardInterrupt, SystemExit)

# How a tool that changes something looks again afterwards (CLAUDE.md, "One small thing, then check it, then the
# next"). A tool declares one of these as readback=:
#   STATE, PICTURE, FILE: its own code reads the state again from NVDA, the window or Windows, compares the picture
#     before and after, or reads the file again, and says what it found;
#   a function look(task, form, text): Registry.call runs it right after the tool worked, so that the step is not done
#     until something looked. It returns None where what it read agrees, a sentence of what it found to add to the
#     result, or raises ToolError with the whole sentence where the change is not there;
#   notPossible(reason): nothing can be read back, and the tool's own sentence says so.
# An API's return value, or a question before the change, is no read-back.
STATE, PICTURE, FILE = "state re-read", "picture compared", "file re-read"
OWN_KINDS = (STATE, PICTURE, FILE)
# Said where a look could not look: the change may have happened, and nothing confirmed it.
NOT_LOOKED = "VisionClaw could not look again afterwards, so this is not confirmed."


class NotPossible:
	"""A read-back that cannot be done, with the reason in plain words."""

	__slots__ = ("reason",)

	def __init__(self, reason):
		reason = " ".join(str(reason or "").split())
		if not reason:
			raise ValueError("a read-back that is not possible needs its reason")
		self.reason = reason

	def __repr__(self):
		return f"notPossible({self.reason!r})"


def notPossible(reason):
	"""For readback=: nothing can be read back after this tool, because of reason. Its sentence must say so."""
	return NotPossible(reason)


def _checkedReadback(readback):
	if readback is None or readback in OWN_KINDS or isinstance(readback, NotPossible) or (
			callable(readback) and not isinstance(readback, (str, int))):
		return readback
	raise ValueError(f"{readback!r} is no read-back: use STATE, PICTURE, FILE, a function or notPossible(reason)")


def readbackOf(tool):
	"""How a tool looks again: ("own", kind), ("check", function), ("not possible", reason), or None."""
	readback = getattr(tool, "readback", None)
	if readback is None:
		return None
	if isinstance(readback, NotPossible):
		return ("not possible", readback.reason)
	if isinstance(readback, str):
		return ("own", readback)
	return ("check", readback)


# How a tool that acts on something a model chose checks it before it acts. The owner said on 2026-12-05, after text for
# "the search box" went into a list a model had chosen: "make visionclaw use its various small to large AI models in a
# much smarter way which tests and verifies each step before and after the step is executed." readback= above is the
# check after the step; this is the check before it. A tool that changes something and has a field a model fills in
# (Tool.chosen) declares one of these as precheck=:
#   WORDS: before anything is asked or done, its own code holds what the model chose against the user's own words or
#     against what an earlier step found, and acts only on what they name or allow;
#   PLACE: its own code does that and also reads where it is about to act from the running NVDA at that moment (the
#     program, the window, the control with its kind and states, browse mode or focus mode) and acts only where it fits;
#   a function check(task, form): Registry.call runs it right before the tool, so that the tool does not start until
#     something checked. It returns None where what was chosen may be acted on, or raises ToolError with the whole
#     sentence why nothing is done; then the tool does not run, and everything is as it was;
#   notChosen(reason): what a model fills in decides nothing about what is acted on, for the reason given.
# A question to the user is no check: the user cannot tell what a model chose wrongly unless something says it.
WORDS, PLACE = "held against the user's words", "held against the user's words and the place read now"
PRECHECK_KINDS = (WORDS, PLACE)


class NotChosen:
	"""A check before the step that is not needed, with the reason in plain words."""

	__slots__ = ("reason",)

	def __init__(self, reason):
		reason = " ".join(str(reason or "").split())
		if not reason:
			raise ValueError("a check before the step that is not needed needs its reason")
		self.reason = reason

	def __repr__(self):
		return f"notChosen({self.reason!r})"


def notChosen(reason):
	"""For precheck=: what a model fills in decides nothing about what this tool acts on, because of reason."""
	return NotChosen(reason)


def _checkedPrecheck(precheck):
	if precheck is None or precheck in PRECHECK_KINDS or isinstance(precheck, NotChosen) or (
			callable(precheck) and not isinstance(precheck, (str, int))):
		return precheck
	raise ValueError(f"{precheck!r} is no check before the step: use WORDS, PLACE, a function or notChosen(reason)")


def precheckOf(tool):
	"""How a tool checks before it acts: ("own", kind), ("check", function), ("not chosen", reason), or None."""
	precheck = getattr(tool, "precheck", None)
	if precheck is None:
		return None
	if isinstance(precheck, NotChosen):
		return ("not chosen", precheck.reason)
	if isinstance(precheck, str):
		return ("own", precheck)
	return ("check", precheck)


class Tool:
	"""fields: {name: JSON schema of the field, with a "description"}. All fields are required.
	  A field with "auto" is filled in by code, not by a model, when the step comes from a recipe:
	  auto=True puts in the part of the request the step is for; auto=function puts in function(part);
	  auto=slot(name) puts in what an earlier step passed on under that name, whatever the step comes from.
	fn(task, **fields) returns a text result, or a Result with facts beside the text, or raises ToolError.
	looks: the tool only finds things out, so the plan may be rethought after it.
	changes: the tool changes something, so the user is asked first unless they turned that off.
	before: a tool that a plan must use before this one, like find_setting before set_setting.
	title: what the tool is doing, for telling the user the progress.
	tell: VERBATIM if the result is a sentence for the user as it is; SUMMARIZE if a model must put it in words.
	readback: how the tool looks again after it changed something: STATE, PICTURE or FILE where its own code does,
	  a function Registry.call runs right after it, or notPossible(reason) (see STATE above).
	precheck: how the tool checks what a model chose before it acts: WORDS or PLACE where its own code does, a
	  function Registry.call runs right before it, or notChosen(reason) (see WORDS above)."""

	def __init__(self, name, description, fn, fields=None, looks=False, changes=False, before=None, title=None,
			tell=None, readback=None, precheck=None):
		self.name = name
		self.description = description
		self.fn = fn
		self.fields = fields or {}
		self.looks = looks
		self.changes = changes
		self.before = before
		self.title = title or description[:1].upper() + description[1:60]
		self.tell = tell or (VERBATIM if changes else SUMMARIZE)
		self.readback = _checkedReadback(readback)
		self.precheck = _checkedPrecheck(precheck)

	def chosen(self):
		"""The fields a model fills in: those that code does not fill in from the user's words or from a slot."""
		return [name for name, spec in self.fields.items() if not spec.get("auto")]

	def autoForm(self, part, slots=None):
		"""The fields code can fill in: from a part of the request, and from the slots of the request (task.Slots)
		where a field names one. With no part, only the fields that name a slot are filled in; a slot that nothing
		has written yet fills in nothing, and the field is left to whoever fills in the rest."""
		form = {}
		for name, spec in self.fields.items():
			auto = spec.get("auto")
			if isinstance(auto, FromSlot):
				if slots is not None and slots.has(auto.name):
					form[name] = slots.forField(auto.name, spec)
			elif not part:
				continue
			elif auto is True:
				# The user's own words, whole: a tool that reads them must see all of them, however long.
				form[name] = uncut(part)
			elif callable(auto):
				form[name] = auto(part)
		return form

	def schema(self, skip=(), shapes=None):
		"""The form as the engine enforces it. shapes: {field: {"enum": [...]} or {"pattern": ...}}, what a
		field may be according to the results so far (claw/shapes.py); the model can then write nothing else."""
		properties = {}
		for name, spec in self.fields.items():
			if name in skip:
				continue
			properties[name] = {k: v for k, v in spec.items() if k not in ("description", "auto")}
			shape = (shapes or {}).get(name)
			if shape:
				# A list of allowed answers needs no limit on its length, and some engines refuse both together.
				properties[name].pop("maxLength", None)
				properties[name].update(shape)
		return {"type": "object", "properties": properties, "required": list(properties)}

	def fieldText(self, name, shape=None):
		"""One field as shown to a model: its name, what it is, and the allowed answers if there are only some."""
		spec = self.fields[name]
		choices = (shape or {}).get("enum") or spec.get("enum")
		options = f" One of: {', '.join(str(choice) for choice in choices)}." if choices else ""
		if (shape or {}).get("pattern"):
			options = " A number only, with + or - in front to change it by that much."
		return f"{name}: {spec.get('description', '')}{options}"

	def formText(self, skip=(), shapes=None):
		"""The tool as shown to a model that is about to fill it in."""
		lines = [f"Tool: {self.name} - {self.description}"]
		for name in self.fields:
			if name in skip:
				continue
			lines.append("  " + self.fieldText(name, (shapes or {}).get(name)))
		return "\n".join(lines)


class Registry:
	def __init__(self):
		self._tools = {}

	def add(self, tool):
		self._tools[tool.name] = tool
		return tool

	def get(self, name):
		return self._tools.get(name)

	def names(self):
		return list(self._tools)

	def has(self, names):
		return all(name in self._tools for name in names)

	def listText(self):
		"""One line per tool, for the planning prompt."""
		return "\n".join(f"- {t.name}: {t.description}" for t in self._tools.values())

	def undeclared(self):
		"""The tools that change something and do not say how they look again afterwards (readback)."""
		return [t.name for t in self._tools.values() if t.changes and t.readback is None]

	def unchecked(self):
		"""The tools that change something, have a field a model fills in, and do not say how what the model chose is
		checked before they act (precheck)."""
		return [t.name for t in self._tools.values() if t.changes and t.chosen() and t.precheck is None]

	@staticmethod
	def _checkFirst(task, tool, form):
		"""Run a tool's check before the step, where it declares a function. Returns None where the tool may run, or the
		sentence why nothing is done. A check that cannot check is a fault, and the tool does not run: nothing is done
		to something that was not checked."""
		if not callable(tool.precheck) or isinstance(tool.precheck, (str, NotChosen)):
			if tool.precheck is not None:
				debuglog.detail("tool", f"{tool.name} checks before it acts itself: {precheckOf(tool)[1]}")
			return None
		started = time.monotonic()
		try:
			tool.precheck(task, form)
		except ToolError as e:
			debuglog.log("tool", f"{tool.name}: checked before acting, and nothing is done: {e}")
			return uncut(str(e))
		except Exception as e:
			if type(e).__name__ in PASSED_ON or isinstance(e, PASSED_ON_KINDS):
				raise
			debuglog.error("tool", f"{tool.name}: the check before acting failed after {time.monotonic() - started:.2f} s", e)
			try:
				task.faultErrors = list(getattr(task, "faultErrors", None) or ()) + [e]
			except Exception:
				pass  # a stand-in for a task that takes no attributes
			return (
				"Nothing was done: the check before this step did not work because of a fault inside VisionClaw "
				f"({type(e).__name__}: {uncut(str(e))}). Where it happened is written in VisionClaw's log.")
		debuglog.log("tool", f"{tool.name} was checked before acting after {time.monotonic() - started:.2f} s: it may go on.")
		return None

	@staticmethod
	def _lookAgain(task, tool, form, text):
		"""Run a tool's read-back function after it worked. Returns (worked, what it found to add, or a sentence
		that replaces the tool's where the change is not there)."""
		if not callable(tool.readback) or isinstance(tool.readback, (str, NotPossible)):
			if tool.readback is not None:
				debuglog.detail("tool", f"{tool.name} looks again itself: {readbackOf(tool)[1]}")
			return True, ""
		started = time.monotonic()
		try:
			found = tool.readback(task, form, text)
		except ToolError as e:
			debuglog.log("tool", f"{tool.name}: looked again, and the change is not there: {e}")
			return False, uncut(str(e))
		except Exception as e:
			if type(e).__name__ in PASSED_ON or isinstance(e, PASSED_ON_KINDS):
				raise
			debuglog.error("tool", f"{tool.name}: looking again failed after {time.monotonic() - started:.2f} s", e)
			return True, NOT_LOOKED
		found = "" if found is None else uncut(str(found)).strip()
		debuglog.log("tool", f"{tool.name} looked again after {time.monotonic() - started:.2f} s: {found or 'as said'}")
		return True, found

	@staticmethod
	def _keep(task, result):
		"""Keep what a tool gave back beside its sentence on the task, for whoever ran the step (lastResult). None
		for a tool that gave a plain text, so that nothing of the tool before it is taken for this one's."""
		try:
			task.toolResult = result
		except Exception:
			pass  # a stand-in for a task that takes no attributes: the sentence is still given back

	def call(self, task, name, form):
		"""Run a tool. Returns (worked, result text). What the tool gave back beside the text, where it gave a
		Result or a ToolError with data, is kept on the task (lastResult)."""
		self._keep(task, None)
		tool = self._tools.get(name)
		if tool is None:
			debuglog.log("tool", f"{name}: there is no such tool. Form: {form}")
			return False, f"There is no tool called {name}."
		missing = [f for f in tool.fields if f not in form]
		if missing:
			debuglog.log("tool", f"{name}: the form is missing {missing}. Form: {form}")
			return False, f"The form is missing: {', '.join(missing)}."
		if getattr(task, "onlyLooks", False) and tool.changes:
			# A question never changes anything: nothing is run, so everything is as it was (claw/tries.py, AS_IT_WAS).
			refused = ONLY_LOOKS.format(title=(tool.title or name)[:1].lower() + (tool.title or name)[1:])
			debuglog.log("tool", f"{name} was not run: the request only finds something out, and the tool changes something.")
			self._keep(task, Result(refused, {"asItWas": True}))
			return False, refused
		debuglog.log("tool", f"{name} starts. Form: {form}")
		# Checked before the step: where the tool declares a function for it, the tool does not start until it passed.
		refused = self._checkFirst(task, tool, {f: form[f] for f in tool.fields})
		if refused:
			# Nothing was done, so everything is as it was (claw/tries.py, AS_IT_WAS).
			self._keep(task, Result(refused, {"asItWas": True}))
			return False, refused
		started = time.monotonic()
		try:
			result = tool.fn(task, **{f: form[f] for f in tool.fields})
		except ToolError as e:
			if errors.isNo(e):
				debuglog.log("tool", f"{name}: the user said no after {time.monotonic() - started:.2f} s: {e}")
				self._keep(task, Result(str(e), dict(getattr(e, "data", None) or {})))
				return True, uncut(str(e))
			debuglog.log("tool", f"{name} could not do it after {time.monotonic() - started:.2f} s: {e}")
			data = getattr(e, "data", None)
			if data:
				debuglog.detail("tool", f"{name} facts about what went wrong:\n{data}")
				self._keep(task, Result(str(e), data))
			return False, uncut(str(e))
		except Exception as e:
			if type(e).__name__ in PASSED_ON or isinstance(e, PASSED_ON_KINDS):
				debuglog.log("tool", f"{name} ended after {time.monotonic() - started:.2f} s with {type(e).__name__}: {e}")
				raise
			# A fault inside a tool is VisionClaw's own mistake. It ends this step, not the whole request: the
			# other parts of the request can still be done. Where it happened is written to the log, and the fault is
			# kept on the task, so that the same fault coming back can be offered for correction (claw/diagnose.py,
			# Faults; never read or corrected by itself).
			debuglog.error("tool", f"{name} failed after {time.monotonic() - started:.2f} s. Form: {form}", e)
			try:
				task.faultErrors = list(getattr(task, "faultErrors", None) or ()) + [e]
			except Exception:
				pass  # a stand-in for a task that takes no attributes
			return False, (
				f"This did not work because of a fault inside VisionClaw ({type(e).__name__}: {uncut(str(e))}). "
				"Where it happened is written in VisionClaw's log.")
		debuglog.log("tool", f"{name} worked after {time.monotonic() - started:.2f} s.")
		# The step is not done until something looked again: the read-back runs here, before anything goes on.
		said = result.text if isinstance(result, Result) else ("" if result is None else str(result))
		agrees, found = self._lookAgain(task, tool, {f: form[f] for f in tool.fields}, said)
		if not agrees:
			# The read-back found the change not there: everything is as it was, and another way may be tried by itself
			# (claw/tries.py, AS_IT_WAS).
			self._keep(task, Result(found, dict(result.data if isinstance(result, Result) else {}, asItWas=True)))
			return False, found
		if found:
			said = f"{said} {found}".strip()
			if isinstance(result, Result):
				result = Result(said, dict(result.data, readback=found), result.changed, result.artifacts)
			else:
				result = said
		if isinstance(result, Result):
			# Facts beside the sentence: kept for plain code, written to the log, and the sentence goes on as before.
			self._keep(task, result)
			debuglog.detail("tool", f"{name} result:\n{result.text}")
			if result.data or result.changed or result.artifacts:
				debuglog.detail("tool", (
					f"{name} facts beside the result:\n{result.data}\nChanged: {list(result.changed)}\n"
					f"Files: {list(result.artifacts)}"))
			result = result.text
		else:
			debuglog.detail("tool", f"{name} result:\n{result}")
		# The whole result: what the user is told of it is never cut, and a model's prompt trims it where it is made.
		return True, uncut(result if result else "Done.")
