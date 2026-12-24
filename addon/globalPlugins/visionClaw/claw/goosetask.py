# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - one task handed to Goose and followed to its end (docs/PLAN-goose.md, B2): the session is made in the
# project folder, the mode is read and must be the asking one, the user's own words are handed over whole, every tool
# Goose wants to use is judged by plain code (claw/goose.py) and allowed, refused or put to the user in plain words, and
# what came of it is told. What Goose and its model write is text to read, never an instruction to VisionClaw.
#
# Everything outside comes in as functions, so that a test and a measurement from a terminal run the very same code.
# No NVDA dependencies.

import json
import threading

from . import acp, debuglog, goose

# What is said of a task between two tools, where the model thinks or writes and nothing else is heard.
WORKING = "The model is working out what Goose does next."
YES, YES_LOOKING, READ, NO, STOP = "yes", "looking", "read", "no", "stop"
LABELS = {
	YES: "Yes, allow this once", YES_LOOKING: "Yes, and whatever only looks for the rest of this task",
	READ: "Read me the command word for word", NO: "No, do not allow it", STOP: "Stop the whole task",
}


class Outcome:
	"""How a task went. reason: a key of goose.STOP_REASONS. answer: the model's last words. session: Goose's id of the
	session, for going on. steps: what was done, as said. refused: what plain code refused, as sentences. asked: how many
	questions the user was asked. declined: how many got a no. used: {tool: how often}."""

	def __init__(self):
		self.reason, self.detail, self.answer, self.session, self.version = "failed", "", "", "", ""
		self.steps, self.refused, self.asked, self.declined, self.used, self.ran = [], [], 0, 0, {}, []
		self.about = ""  # where it was stuck: the command or the file
		self.outside = []  # the files it wrote outside the project, each with the user's yes

	@property
	def finished(self):
		return self.reason == acp.END_TURN


# How often a thing that got a no may be asked for again before the task is ended.
MOST_AGAIN = 3
# How often one thing may be done with nothing changed in between, and one file written whole in a round, before the model is stuck. The owner said on 2026-12-23:
# "visionclaw plus goose must monitor the models closely, and if a model gets stuck, stop it and tell the user why, or feed the error back into the models
# and try again, breaking the stuck loop, coding must be successful for the vibe coding user."
MOST_SAME, MOST_WRITES = 3, 5
COMMAND, FILE = "command", "file"
# How a round ends without the user or a fault: finished, out of steps, out of room for its answer, asking the same again and again, or stuck.
ENDED_BY_ITSELF = (acp.END_TURN, "turns", "max_turn_requests", "max_tokens", "repeats", "enough", "stuck")
# Why VisionClaw itself ended a round.
STOPPED_HERE = ("mode", "repeats", "enough", "stuck")


def rounds(work, what, again=None):
	"""A task in rounds: after each, again() says what Goose is asked next, or "" where nothing more is. work(what) does one round and gives its
	Outcome; what comes back is the last one with what all of them did. what is "" where again() begins, as where VisionClaw writes the first
	version itself; where nothing is left to ask then, Goose is never started and the reason is "drafted"."""
	if not what:
		what = again()
		if not what:
			out = Outcome()
			out.reason = "drafted"
			return out
	out = work(what)
	while again is not None and out.reason in ENDED_BY_ITSELF:
		more = again()
		if not more:
			break
		earlier, out = out, work(more)
		out.asked, out.declined = out.asked + earlier.asked, out.declined + earlier.declined
		out.steps, out.refused, out.ran = earlier.steps + out.steps, earlier.refused + out.refused, earlier.ran + out.ran
		out.outside = earlier.outside + out.outside
		out.used = {tool: earlier.used.get(tool, 0) + out.used.get(tool, 0) for tool in {**earlier.used, **out.used}}
	return out


class _Stop:
	"""Set when the user stops the request, or says "stop the whole task" to a question, or plain code stops it."""

	def __init__(self, cancel):
		self._cancel, self._own = cancel, threading.Event()

	def is_set(self):
		return self._own.is_set() or (self._cancel is not None and self._cancel.is_set())

	def set(self):
		self._own.set()


def choices(judged, read=False):
	"""The answers offered to a question, in order; No first where plain code cannot say what it does."""
	found = [YES] + ([YES_LOOKING] if judged.looks else []) + ([READ] if judged.exact and not read else []) + [NO, STOP]
	return [NO] + [choice for choice in found if choice != NO] if judged.noFirst else found


class Run:
	"""project: the folder the task works in. start(): starts Goose and gives a child with stdin, stdout, end() and
	problem() (what it wrote to its error output last). ask(question, labels): the index the user chose, or None.
	say(text): one short step, said as it is done. think(text): what is kept to be read and not said. heard(text): whole
	words of the model between two steps. check, psShell, everyChange: see goose.judge. looksToo: whether a
	command that only looks may run without a question. free: the user lets Goose run by itself (goose.freed). note(text): what is kept to be read
	afterwards: a command that ran without a question. doing(text): what goes on now, for a status update, not said by
	itself. enough(tool, given, done, said): whether the round ends once this has been done, or could not be done, so that plain code looks at it before the
	next step; said: what the tool answered. wrote(given): called once a file was written or changed, with what the tool was given."""

	def __init__(self, project, start, ask, say=None, think=None, heard=None, check=None, psShell=True,
			looksToo=False, everyChange=False, doing=None, free=False, note=None, enough=None, wrote=None, whys=None):
		self.project, self.start, self.ask = project, start, ask
		self.say, self.think, self.heard = say or (lambda text: None), think or (lambda text: None), heard or (lambda text: None)
		self.check, self.psShell, self.doing = check, psShell, doing or (lambda text: None)
		self.looksToo, self.everyChange, self.free = looksToo, everyChange, free
		self.note, self.enough, self.wrote = note or (lambda text: None), enough, wrote
		self.outcome = Outcome()
		self._stop = None
		self._text, self._thought, self._tools, self._judged = [], "", {}, set()
		self._replay = False
		self._no, self._again, self._given = set(), 0, {}
		self._same, self._writes, self._refusedBy = {}, {}, set()
		# {a step's own name: why VisionClaw's own rules refused it}, for what the model is told of it (goose.notAllowed).
		self.whys = whys if whys is not None else {}

	def stuck(self, why, about=""):
		"""The model does not get out of what it is doing: the round ends here, and whoever began it says so and asks it in another way. why: COMMAND,
		FILE, or what the relay says (modelrelay.CIRCLES, LONG, SILENT). about: the command or the file."""
		if self.outcome.reason not in STOPPED_HERE:
			self.outcome.reason, self.outcome.detail, self.outcome.about = "stuck", why, about
			if self._stop is not None:
				self._stop.set()

	def _circles(self, tool, given, done, said):
		"""Whether the model does the same over and over: one thing with the same answer and nothing changed in between, or one file written whole again and again."""
		given = given if isinstance(given, dict) else {}
		if done and tool in (goose.WRITE, goose.EDIT):
			self._same.clear()
			if tool == goose.WRITE:
				path = str(given.get("path") or "")
				self._writes[path] = self._writes.get(path, 0) + 1
				if self._writes[path] >= MOST_WRITES:
					self.stuck(FILE, path)
			return
		key = json.dumps([tool, given, " ".join(said.split())], sort_keys=True, default=str)
		self._same[key] = self._same.get(key, 0) + 1
		if self._same[key] >= MOST_SAME:
			self.stuck(COMMAND, str(given.get("command") or tool))

	def go(self, what, cancel=None, meta=None, session="", timeout=120.0):
		"""Do one task. meta: what session/new is given beside the folder. session: Goose's id of an earlier session, to
		go on with it. Returns the Outcome; it raises nothing but what a question raises where the request is stopped."""
		out = self.outcome
		self._stop = stop = _Stop(cancel)
		child = None
		try:
			child = self.start()
			client = acp.Client(child.stdout, child.stdin, self._update, self._request)
			info = client.initialize(cancel=stop, timeout=timeout)
			out.version = str((info.get("agentInfo") or {}).get("version") or "")
			params = {"cwd": self.project, "mcpServers": [], "_meta": dict(meta or {})}
			if session:
				# What Goose tells of the earlier session is no part of this task: it is not said again.
				self._replay = True
				made = client.call("session/load", dict(params, sessionId=session), stop, timeout)
				self._replay = False
				self._text = []
			else:
				made = client.call("session/new", params, stop, timeout)
			out.session = session or str(made.get("sessionId") or "")
			mode = acp.modeOf(made)
			if mode != goose.APPROVE:
				client.setMode(out.session, goose.APPROVE, cancel=stop)
				made = client.call("session/load", dict(params, sessionId=out.session), stop, timeout)
				self._text = []
				mode = acp.modeOf(made)
			if mode != goose.APPROVE:
				out.reason = "mode"
				out.detail = mode
				return out
			debuglog.log("goose", f"Goose {out.version} in the mode {mode}, session {out.session}, in {self.project}")
			reason = client.prompt(out.session, goose.prompt(what), stop)
			out.reason = out.reason if out.reason in STOPPED_HERE else reason or "failed"
		except acp.Stopped:
			if out.reason not in STOPPED_HERE:
				out.reason = acp.CANCELLED
		except acp.Gone as e:
			out.reason = out.reason if out.reason in STOPPED_HERE else (acp.CANCELLED if stop.is_set() else "gone")
			out.detail = (child.problem() if child is not None else "") or str(e)
		except acp.AcpError as e:
			out.reason = "turns" if goose.turnsUsed(str(e)) else out.reason if out.reason in STOPPED_HERE else (acp.CANCELLED if stop.is_set() else "failed")
			out.detail = str(e).split(" {\"reason\"")[0]
		finally:
			if child is not None:
				child.end()
		self._thoughts(True)
		out.answer = "".join(self._text).strip()
		if out.reason == "turns" and goose.turnsUsed(out.answer):
			out.answer = ""
		debuglog.log("goose", f"The task ended: {out.reason}; {out.used}; {out.asked} questions, {out.declined} times no, {len(out.refused)} refused.")
		return out

	# --- What Goose tells ---

	def _thoughts(self, whole=False):
		"""The model's thoughts come a word at a time and are handed on a paragraph at a time; whole: also the last one,
		because something else came."""
		*ended, self._thought = self._thought.split("\n\n")
		if whole:
			ended.append(self._thought)
			self._thought = ""
		for text in ended:
			if text.strip():
				self.think(text.strip())

	def _update(self, _session, update):
		if self._replay:
			return
		kind = update.get("sessionUpdate")
		if kind in ("agent_message_chunk", "tool_call"):
			self._thoughts(True)
		if kind == "agent_message_chunk":
			self._text.append(acp.textOf(update.get("content")))
		elif kind == "agent_thought_chunk":
			self._thought += acp.textOf(update.get("content"))
			self._thoughts()
		elif kind == "tool_call":
			between = "".join(self._text).strip()
			self._text = []
			if between:
				self.heard(between)
			self._tools[str(update.get("toolCallId"))] = update
		elif kind == "tool_call_update":
			ident, status = str(update.get("toolCallId")), update.get("status")
			if status in ("completed", "in_progress") and ident not in self._judged:
				# It ran without asking: Goose is not in the mode VisionClaw set, whatever the reason.
				debuglog.log("goose", f"Goose used a tool without asking: {self._tools.get(ident, {}).get('title')}")
				self.outcome.reason = "mode"
				self._stop.set()
			elif status in ("completed", "failed"):
				self.doing(WORKING)
				call = self._tools.get(ident, {})
				given = self._given.get(ident)
				if self.wrote is not None and status == "completed" and goose.toolOf(call) in (goose.WRITE, goose.EDIT):
					self.wrote(given)
				said = "\n".join(acp.textOf(item.get("content")) for item in update.get("content") or () if isinstance(item, dict))
				if self.enough is not None and given is not None and self.enough(goose.toolOf(call), given, status == "completed", said):
					self.outcome.reason = "enough"
					self._stop.set()
				elif ident not in self._refusedBy:
					self._circles(goose.toolOf(call), given, status == "completed", said)
		elif kind == "current_mode_update" and update.get("currentModeId") != goose.APPROVE:
			if self.outcome.session:
				self.outcome.reason = "mode"
				self._stop.set()

	# --- What Goose asks ---

	def _request(self, method, params):
		if method != "session/request_permission":
			return None
		call = params.get("toolCall") if isinstance(params.get("toolCall"), dict) else {}
		ident = str(call.get("toolCallId"))
		self._judged.add(ident)
		first = self._tools.get(ident, {})
		given = call.get("rawInput") if isinstance(call.get("rawInput"), dict) else first.get("rawInput")
		if isinstance(given, dict) and isinstance(given.get("path"), str):
			# A Goose built from newer source names a file with Windows' prefix for long paths: the same place, read as that by everything after this.
			given = dict(given, path=goose._withoutPrefix(given["path"].strip()))
		tool = goose.toolOf(first if first.get("_meta") else call)
		self._given[ident] = given
		if self._stop.is_set():
			return acp.cancelled()
		judged = goose.judge(
			tool, given, self.project, self.check, self.psShell, self.looksToo, self.everyChange, self.free)
		out = self.outcome
		debuglog.log("goose", f"Goose asks to use {tool}: {given}; {judged.answer}")
		if judged.answer == goose.REFUSE:
			out.refused.append(judged.why)
			self.whys[ident] = judged.why
			self.say(judged.why)
			return acp.answer(params, False)
		if judged.answer == goose.ASK:
			same = tool + json.dumps(given, sort_keys=True, default=str)
			if same in self._no:
				# The user said no to this very thing. A small model asks for it again, 31 times on 2026-12-22, and the user is not to hear it again.
				self._again += 1
				out.declined += 1
				debuglog.log("goose", f"The same again after a no, {self._again} times: answered no without a question.")
				self._refusedBy.add(ident)
				if self._again >= MOST_AGAIN:
					out.reason = "repeats"
					self._stop.set()
					return acp.cancelled()
				return acp.answer(params, False)
			picked = self._ask(judged)
			if picked == STOP:
				self._stop.set()
				return acp.cancelled()
			if picked == NO:
				self._refusedBy.add(ident)
				out.declined += 1
				self._no.add(same)
				return acp.answer(params, False)
		out.used[tool] = out.used.get(tool, 0) + 1
		if tool == goose.WRITE and judged.kind == "outside":
			out.outside.append(goose.placed(given["path"], self.project)[0])
		if tool == goose.SHELL and isinstance(given, dict) and str(given.get("command") or "").strip():
			out.ran.append(str(given["command"]).strip())
		if self.free and judged.answer == goose.ALLOW and tool == goose.SHELL and isinstance(given, dict):
			# Nobody was asked, so the command itself is kept where the user can read it afterwards.
			self.note("Goose ran, word for word: " + str(given.get("command") or ""))
		if judged.step:
			out.steps.append(judged.step)
			self.say(judged.step)
		return acp.answer(params, True)

	def _ask(self, judged):
		"""Put it to the user until it is answered. A question left without an answer is a no."""
		self.outcome.asked += 1
		lead, read = "", False
		while True:
			offered = choices(judged, read)
			index = self.ask(lead + judged.question + " Allow it?", [LABELS[choice] for choice in offered])
			picked = offered[index] if isinstance(index, int) and 0 <= index < len(offered) else NO
			if picked == READ:
				read, lead = True, "The command, word for word: " + judged.exact + "\n\n"
				continue
			if picked == YES_LOOKING:
				self.looksToo = True
			return picked
