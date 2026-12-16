# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - how fast the model wrote and read for one answer, in tokens per second, as the engine measured it.
# The read-only box "Tokens per second of the last answer" says it once the answer is complete, never while it is
# written: in the Ask VisionClaw window (a request), the description window (a description, and an answer about the
# picture), the window of saved object names (the last name a model made), and the VisionClaw chat (its last answer).
# The owner asked for it on 2026-12-15: "you must add a read-only edit box to the chatbot dialog, and claude's photo and
# object, window, controls, and other dialogs where models are used, which displays info about tokens per sec after the
# given model responds to any request, because this is useful information." Where a model answers with no window (a
# spoken description, the overlay's icons, names said as the user moves), the same words are said to "how fast was the
# last answer" (wish, lastText). No NVDA dependencies.
#
# Every question a request puts to a model, whoever asks it (the orchestrator's models, or a tool that asks the model
# that sees), goes through runtime.ModelRuntime.chat in the asking thread; while something is noting (runtime.noting, a
# request's task.speeds or a Record's speeds), the runtime adds what each question took to that list (measured below).
# The figures are llama.cpp's own: its server sends them as "timings" with the last piece of a streamed answer
# (engine.Engine.chat). Their keys were read in llama.cpp's tools/server/server-common.cpp, server_slot_stats::to_json(),
# at tag b13030 on 2026-12-15: cache_n (tokens of the question kept from an earlier one and not read again), prompt_n and
# prompt_ms (the tokens of the question read, and how long that took), prompt_per_second, predicted_n and predicted_ms
# (the tokens written, and how long that took), predicted_per_second. Where an engine sends none, VisionClaw counts the
# pieces of the answer as they came, about one token each, and says so. Plain code words all of it; nothing here asks a
# model.

import re
import threading
import time

# What the box says while a request runs, where no model was asked anything, and before the figures of a request that
# did not end well.
NOT_YET = (
	"The request is still running. How fast the model wrote and read is shown here once the answer is complete.")
NONE_ASKED = (
	"No model was asked anything for this request, so there is no speed to show: VisionClaw answered it without a model.")
STOPPED = "The request was stopped; these figures are for what the model wrote before that."
FAILED = "The request did not finish; these figures are for what the model wrote before that."

# What is measured, besides a request (whose task is its own record): each kind with the noun its sentences use.
REQUEST, DESCRIPTION, PICTURE_ANSWER, NAME, ICON, AUTOMATIC, CHAT = (
	"request", "description", "picture answer", "name", "icon", "automatic description", "chat")
NOUNS = {
	REQUEST: "request", DESCRIPTION: "description", PICTURE_ANSWER: "answer", NAME: "name", ICON: "name",
	AUTOMATIC: "description", CHAT: "answer"}
# What each kind was, as "how fast was the last answer" names it.
SAID = {
	REQUEST: "your last request in the Ask VisionClaw window",
	DESCRIPTION: "a description you asked for",
	PICTURE_ANSWER: "an answer to your question about a described picture",
	NAME: "a name the model gave an object",
	ICON: "a name the model gave an icon in the overlay",
	AUTOMATIC: "an automatic description of a picture without a label",
	CHAT: "an answer in the VisionClaw chat",
}
# Kinds the user asked for themselves; the others are made by VisionClaw while the user moves.
ASKED_KINDS = frozenset((REQUEST, DESCRIPTION, PICTURE_ANSWER, CHAT))
WORKING, DONE, STOPPED_STATE, FAILED_STATE = "working", "done", "cancelled", "failed"


class Record:
	"""The figures of one answer that is not a request: a description, an answer about a picture, a name, a chat's
	answer. It is read by text() like a request's task: speeds (the runtime adds to it inside runtime.noting), state,
	started, ended, finished. asked: whether the user asked for it, else VisionClaw made it by itself."""

	def __init__(self, kind, asked=None):
		self.kind = kind if kind in NOUNS else DESCRIPTION
		self.noun = NOUNS[self.kind]
		self.asked = self.kind in ASKED_KINDS if asked is None else bool(asked)
		self.speeds = []
		self.state = WORKING
		self.started = time.monotonic()
		self.ended = None
		# Which model answered, for a record that has none of its own figures (a chat turn where the engine gave none).
		self.model = ""

	@property
	def finished(self):
		return self.state != WORKING

	def done(self, state=DONE):
		"""The answer is complete (DONE), was stopped (STOPPED_STATE) or did not finish (FAILED_STATE)."""
		if self.state == WORKING:
			self.state = state if state in (DONE, STOPPED_STATE, FAILED_STATE) else DONE
			self.ended = time.monotonic()
		return self


class Kept:
	"""The last record of each kind, kept while NVDA runs (in memory only, never written anywhere), for the windows and
	for "how fast was the last answer". A request's task counts as a record of the kind REQUEST."""

	def __init__(self):
		self._lock = threading.Lock()
		self._last = {}

	def keep(self, record, kind=None):
		"""Keep a record (or a request's task, with kind REQUEST) as the newest of its kind. Never raises."""
		try:
			kind = kind or getattr(record, "kind", REQUEST)
			with self._lock:
				self._last[kind] = (time.monotonic(), record)
		except Exception:
			pass
		return record

	def last(self, kinds=None, asked=None):
		"""The newest kept record of these kinds (None: any), and of the user's asking or not (None: either), as (kind,
		record, seconds ago), or None."""
		with self._lock:
			found = [(when, kind, record) for kind, (when, record) in self._last.items()
				if (kinds is None or kind in kinds) and (asked is None or (kind in ASKED_KINDS if not hasattr(record, "asked") else record.asked) == asked)]
		if not found:
			return None
		when, kind, record = max(found, key=lambda item: item[0])
		return kind, record, max(0.0, time.monotonic() - when)


def _number(value):
	"""A number the engine gave, or None for anything else (a missing key, text, a negative number, a bool)."""
	if isinstance(value, bool) or not isinstance(value, (int, float)):
		return None
	return float(value) if value >= 0 else None


def measured(info, model="", where=""):
	"""One question's figures from what engine.Engine.chat put into info, as a dict for task.speeds: what it wrote and
	read and how fast, which model, where it runs, whether it wrote the answer the user heard (info["answer"], set by
	llm.LLM._ask), whether it thought first, and whether the figures are the engine's own. model: its name with its
	quant; where: where it runs, in words. Never raises."""
	info = info if isinstance(info, dict) else {}
	timings = info.get("timings") if isinstance(info.get("timings"), dict) else {}
	found = {
		"model": str(model or ""), "where": str(where or ""), "answer": bool(info.get("answer")),
		"thinking": bool(info.get("thinking")), "first": _number(info.get("first")), "seconds": _number(info.get("seconds")),
		"engine": False,
	}
	wrote, wroteMs = _number(timings.get("predicted_n")), _number(timings.get("predicted_ms"))
	if wrote is not None and wroteMs:
		rate = _number(timings.get("predicted_per_second"))
		found.update(engine=True, wrote=int(wrote), wroteSeconds=wroteMs / 1000.0, wroteRate=rate if rate else wrote / (wroteMs / 1000.0))
	else:
		# No figures from the engine: the pieces as they came, from the first to the last.
		pieces, seconds, first = _number(info.get("pieces")), found["seconds"], found["first"]
		if pieces and pieces > 1 and seconds is not None and first is not None and seconds > first:
			found.update(wrote=int(pieces), wroteSeconds=seconds - first, wroteRate=(pieces - 1) / (seconds - first))
	read, readMs = _number(timings.get("prompt_n")), _number(timings.get("prompt_ms"))
	if read is not None and readMs:
		rate = _number(timings.get("prompt_per_second"))
		found.update(read=int(read), readSeconds=readMs / 1000.0, readRate=rate if rate else read / (readMs / 1000.0))
	kept = _number(timings.get("cache_n"))
	if kept:
		found["kept"] = int(kept)
	return found


def _rate(value):
	return f"{value:,.1f}"


def _seconds(value):
	return f"{value:,.1f}" if value < 100 else f"{value:,.0f}"


def _count(value, one, many):
	return f"{value:,} {one if value == 1 else many}"


def _written(found):
	"""What one question wrote, as words: 142 tokens at 41.3 tokens per second, in 3.4 seconds."""
	return (
		f"{_count(found['wrote'], 'token', 'tokens')} written at {_rate(found['wroteRate'])} tokens per second, "
		f"in {_seconds(found['wroteSeconds'])} seconds")


def _readText(found):
	"""What one question read before it wrote, as a sentence, or ""."""
	if "readRate" not in found:
		return ""
	sentence = (
		f"Before that, the model read {_count(found['read'], 'token', 'tokens')} of the question at "
		f"{_rate(found['readRate'])} tokens per second, in {_seconds(found['readSeconds'])} seconds")
	if found.get("kept"):
		sentence += f"; {_count(found['kept'], 'token', 'tokens')} it had read before were kept and not read again"
	return sentence + "."


def _average(found, rate, seconds):
	"""The average of a rate over questions, each counted by how long it took: what the engine would say of them as one."""
	having = [f for f in found if rate in f and f.get(seconds)]
	time = sum(f[seconds] for f in having)
	if not having or not time:
		return None
	return sum(f[rate] * f[seconds] for f in having) / time


def _whole(found, label, asked=""):
	"""The questions of one model, or of the whole answer, in words. asked: who they were put to, after the count."""
	wrote = sum(f["wrote"] for f in found if "wroteRate" in f)
	read = sum(f["read"] for f in found if "readRate" in f)
	parts = [label + _count(len(found), "question", "questions") + asked]
	writing = _average(found, "wroteRate", "wroteSeconds")
	if writing is not None:
		parts.append(f"{_count(wrote, 'token', 'tokens')} written at {_rate(writing)} tokens per second on average")
	reading = _average(found, "readRate", "readSeconds")
	if reading is not None:
		parts.append(f"{_count(read, 'token', 'tokens')} read at {_rate(reading)} tokens per second on average")
	if len(parts) == 1:
		return parts[0] + "."
	return ", ".join(parts[:-1]) + (", and " if len(parts) > 2 else ", ") + parts[-1] + "."


def _ended(task):
	"""How long the request took, in seconds, or None."""
	started, ended = getattr(task, "started", None), getattr(task, "ended", None)
	if isinstance(started, (int, float)) and isinstance(ended, (int, float)) and ended >= started:
		return ended - started
	return None


def _nounOf(source):
	noun = getattr(source, "noun", "")
	return noun if isinstance(noun, str) and noun else "request"


def notYet(noun="request"):
	"""What the box says while the answer is being written."""
	if noun == "request":
		return NOT_YET
	return f"The {noun} is still being written. How fast the model wrote and read is shown here once it is complete."


def noneAsked(noun="request"):
	if noun == "request":
		return NONE_ASKED
	return f"No model was asked anything for this {noun}, so there is no speed to show."


def text(task):
	"""What the box "Tokens per second of the last answer" says of a request's task or of a Record: one fact to a line.
	While it is being written, only that the figures come when the answer is complete. Never raises."""
	try:
		return _text(task)
	except Exception:
		noun = _nounOf(task)
		return notYet(noun) if not getattr(task, "finished", True) else noneAsked(noun)


def words(speeds, seconds=None, state=DONE, noun="request", model=""):
	"""The same words for a list of figures (measured) and how long the whole took, without a task: for a call that is
	not a request. state: DONE, STOPPED_STATE or FAILED_STATE. model: the model's name, said where no figure names it.
	Never raises."""
	try:
		return _words([found for found in list(speeds or ()) if isinstance(found, dict)], seconds, state, noun, model)
	except Exception:
		return noneAsked(noun)


def _text(task):
	noun = _nounOf(task)
	if not getattr(task, "finished", False):
		return notYet(noun)
	speeds = [found for found in list(getattr(task, "speeds", None) or ()) if isinstance(found, dict)]
	return _words(speeds, _ended(task), getattr(task, "state", ""), noun, getattr(task, "model", "") or "")


def _words(speeds, took, state, noun, modelName=""):
	lines = []
	if speeds and state == STOPPED_STATE:
		lines.append(STOPPED if noun == "request" else f"The {noun} was stopped; these figures are for what the model wrote before that.")
	elif speeds and state == FAILED_STATE:
		lines.append(FAILED if noun == "request" else f"The {noun} did not finish; these figures are for what the model wrote before that.")
	if not speeds:
		return noneAsked(noun)
	known = [found for found in speeds if "wroteRate" in found]
	if not known:
		lines.append((
			f"The model was asked {_count(len(speeds), 'question', 'questions')} for this {noun}, but the engine did "
			"not say how fast it wrote."))
		if modelName:
			lines.append(f"Model: {modelName}.")
		return "\n".join(lines)
	answers = [found for found in known if found["answer"]]
	last = answers[-1] if answers else known[-1]
	if noun != "request":
		# A description, a name or a chat's answer: the last thing the model wrote is what the user got.
		lines.append(f"The {noun} the model wrote: {_written(last)}.")
	elif answers:
		lines.append(f"The answer the model wrote: {_written(last)}.")
	else:
		lines.append((
			"The model did not write the answer itself: VisionClaw said what was done in the tools' own words. "
			f"The last thing the model wrote: {_written(last)}."))
	read = _readText(last)
	if read:
		lines.append(read)
	if last.get("first") is not None:
		lines.append(f"Its first token came {_seconds(last['first'])} seconds after it was asked.")
	models = []
	for found in speeds:
		key = (found["model"], found["where"])
		if key not in models:
			models.append(key)
	if len(speeds) > 1:
		line = _whole(speeds, f"The whole {noun}: ", " to the model" if len(models) == 1 else " to the models")
		missing = len(speeds) - len(known)
		if missing:
			line = line[:-1] + f" (the engine gave no figures for {missing} of them)."
		lines.append(line)
	if len(models) == 1:
		name, where = models[0]
		name = name or modelName
		if name:
			lines.append(f"Model: {name}" + (f", on {where}." if where else "."))
	else:
		for name, where in models:
			mine = [found for found in speeds if (found["model"], found["where"]) == (name, where)]
			label = (name or "A model") + (f", on {where}" if where else "") + ": "
			lines.append(_whole(mine, label))
	if any(found["thinking"] for found in known):
		lines.append("The tokens written include the model's own thinking.")
	counted = [found for found in known if not found["engine"]]
	if counted:
		lines.append((
			f"For {_count(len(counted), 'question', 'questions')} the engine gave no figures of its own, so VisionClaw "
			"counted the pieces of the answer as they came, about one token each."))
	if took is not None:
		lines.append(f"The whole {noun} took {_seconds(took)} seconds.")
	return "\n".join(lines)


# "How fast was the last answer", read by plain code (the job answer_speed, and the chat). Kept narrow: it must name the
# speed of an answer, a reply, a description or the model, or tokens per second. "Make NVDA speak faster", "which model is
# fastest", "how fast is my computer" and "make the model faster" are no such question.
_WISH = re.compile(
	r"\btokens? (?:per|a|each) second\b"
	r"|\bhow (?:fast|quick(?:ly)?|slow(?:ly)?) (?:was|were|is|did) (?:the |your |that |this |its )?(?:last |latest |previous )?"
	r"(?:answer|reply|response|description|name|model)\b"
	r"|\bhow (?:fast|quick(?:ly)?|slow(?:ly)?) (?:did )?(?:the |your )?model (?:answer|write|reply|respond|read)\b"
	r"|\b(?:speed|tokens?) of (?:the |your |that |this )?(?:last |latest |previous )(?:answer|reply|response|description)\b"
	r"|\b(?:speed|tokens?) of (?:the |your |that |this )(?:answer|reply|response|description)\b"
	r"|\bhow long did (?:the |your |that )?(?:last )?(?:answer|reply|response|description) take\b",
	re.IGNORECASE)
_NOT = re.compile(
	r"\b(?:make|set|change|turn|speed up|slow down|faster|slower|fastest|slowest|which model|what model)\b", re.IGNORECASE)


def wish(text):
	"""Whether the words ask how fast the last answer was: True or None. Plain code; never raises."""
	try:
		words = " ".join(str(text or "").split())
		if not words or not _WISH.search(words):
			return None
		if _NOT.search(_WISH.sub(" ", words)):
			return None
		return True
	except Exception:
		return None


def _ago(seconds):
	if seconds < 90:
		return f"{int(round(seconds))} seconds ago"
	if seconds < 90 * 60:
		return f"{int(round(seconds / 60))} minutes ago"
	return f"{int(round(seconds / 3600))} hours ago"


NOTHING_YET = (
	"No model has answered anything since NVDA started, so there is no speed to say. Once a model has answered, the "
	"Ask VisionClaw window, the description window, the window of saved object names and the VisionClaw chat show it in "
	"their box Tokens per second of the last answer.")


def lastText(kept):
	"""The answer to "how fast was the last answer": the newest answer the user asked for, with what it was and when,
	in the same words as the box; and, where VisionClaw named something or described a picture by itself after it, one
	line on that too. Never raises."""
	try:
		mine = kept.last(asked=True) if kept is not None else None
		own = kept.last(asked=False) if kept is not None else None
		if mine is None and own is None:
			return NOTHING_YET
		lines = []
		first = mine or own
		kind, record, ago = first
		lines.append(f"The last answer was {SAID.get(kind, kind)}, {_ago(ago)}.")
		lines.append(text(record))
		if mine is not None and own is not None and own[2] < mine[2]:
			okind, orecord, oago = own
			said = text(orecord).split("\n", 1)[0]
			lines.append(f"After it, VisionClaw made {SAID.get(okind, okind)} by itself, {_ago(oago)}: {said}")
		return "\n".join(lines)
	except Exception:
		return NOTHING_YET
