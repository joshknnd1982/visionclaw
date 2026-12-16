# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - how fast the model wrote and read for one request, in tokens per second, as the engine measured it.
# The read-only box "Tokens per second of the last answer" of the Ask VisionClaw window (clawui.AskDialog) says it
# once the request is finished, never while it runs. No NVDA dependencies.
#
# Every question a request puts to a model, whoever asks it (the orchestrator's models, or a tool that asks the model
# that sees), goes through runtime.ModelRuntime.chat in the request's own thread; while the orchestrator runs a request,
# the runtime adds what each question took to task.speeds (ModelRuntime.noting, measured below). The figures are
# llama.cpp's own: its server sends them as "timings" with the last piece of a streamed answer (engine.Engine.chat). Their
# keys were read in llama.cpp's tools/server/server-common.cpp, server_slot_stats::to_json(), at tag b13030 on
# 2026-12-15: cache_n (tokens of the question kept from an earlier one and not read again), prompt_n and prompt_ms (the
# tokens of the question read, and how long that took), prompt_per_second, predicted_n and predicted_ms (the tokens
# written, and how long that took), predicted_per_second. Where an engine sends none, VisionClaw counts the pieces of the
# answer as they came, about one token each, and says so. Plain code words all of it; nothing here asks a model.

# What the box says while the request runs, where no model was asked anything, and before the figures of a request that
# did not end well.
NOT_YET = (
	"The request is still running. How fast the model wrote and read is shown here once the answer is complete.")
NONE_ASKED = (
	"No model was asked anything for this request, so there is no speed to show: VisionClaw answered it without a model.")
STOPPED = "The request was stopped; these figures are for what the model wrote before that."
FAILED = "The request did not finish; these figures are for what the model wrote before that."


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
	"""The questions of one model, or of the whole request, in words. asked: who they were put to, after the count."""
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


def text(task):
	"""What the box "Tokens per second of the last answer" says of a task: one fact to a line. While the task runs, only
	that the figures come when the answer is complete. Never raises."""
	try:
		return _text(task)
	except Exception:
		return NOT_YET if not getattr(task, "finished", True) else NONE_ASKED


def _text(task):
	if not getattr(task, "finished", False):
		return NOT_YET
	speeds = [found for found in list(getattr(task, "speeds", None) or ()) if isinstance(found, dict)]
	lines = []
	state = getattr(task, "state", "")
	if speeds and state == "cancelled":
		lines.append(STOPPED)
	elif speeds and state == "failed":
		lines.append(FAILED)
	if not speeds:
		return NONE_ASKED
	known = [found for found in speeds if "wroteRate" in found]
	if not known:
		lines.append((
			f"The model was asked {_count(len(speeds), 'question', 'questions')} for this request, but the engine did "
			"not say how fast it wrote."))
		return "\n".join(lines)
	answers = [found for found in known if found["answer"]]
	last = answers[-1] if answers else known[-1]
	if answers:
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
		line = _whole(speeds, "The whole request: ", " to the model" if len(models) == 1 else " to the models")
		missing = len(speeds) - len(known)
		if missing:
			line = line[:-1] + f" (the engine gave no figures for {missing} of them)."
		lines.append(line)
	if len(models) == 1:
		name, where = models[0]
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
	took = _ended(task)
	if took is not None:
		lines.append(f"The whole request took {_seconds(took)} seconds.")
	return "\n".join(lines)
