# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the orchestration layer. Runs one request from start to finish:
# understand the user's words (claw/understand.py), break the request into bite-size steps, choose how hard to
# think, get both models to agree, run the steps one at a time, each fed from the request's work sheet only what
# its own part found (claw/worksheet.py), check the result, tell the user what really happened, remember what was
# learned, and delete the work sheet. While it works, the model writes down on the request's scratchpad what a long
# result says that the next steps need, and what was written down on the lasting scratchpads before is given to the
# steps it is about (claw/scratchpad.py): query, write down, act, and query again. No NVDA dependencies.

import contextlib
import time

from . import agent, consensus, debuglog, followups, host, lookup, pageview, planner, planning, policy, prompts, shapes
from . import corrections, curator, diagnose, nvdalog, scratchpad, sentences, skilllog, understand, worksheet
from . import busy, errors, landing, pace, skillchain
from . import attached, finder, goose, talk, tries
from . import universal
from . import spelling
from . import infront
from . import learned as learnedModule
from . import learnrules
from . import windowlearn
from . import defender
from . import reading as readingModule
from . import recall as recallModule
from . import scope as scopeModule
from . import memories as memoriesModule
from . import skills as skillsModule
from . import task as taskModule
from .catalog import CODER, VISION
from .llm import AsWritten, LLM, LLMError, clip, factsNotFound, keysNotFound, nvdaKeys, plainSpeech, uncut, unframed
from .runtime import ModelMissing
from .tools import ANSWER, SUMMARIZE, VERBATIM
from ..engine import EngineError

# The task of an answer. Who the user is and how an answer is worded come from prompts.speaking, which the user
# can rewrite; these rules stay, because they keep the answer to what really happened.
_ANSWER_TASK = (
	"You are VisionClaw, an assistant inside the NVDA screen reader. Answer the user from the information given.\n"
	"Rules: Use only the information given; never add anything that is not in it. "
	"Answer exactly what the user asked. Information may come in several pieces that say where they are from; "
	"use the pieces that are about the question and leave out the others. Each numbered piece stands alone: "
	"never put steps from two pieces together into one way of doing something. "
	"If it names keys for a command, say the keys. If the information does not answer the question, say that "
	"you could not find it. Do not mention tools, steps, forms or models. Do not say that anything was changed."
)
_PICK_SYSTEM = (
	"You are VisionClaw, an assistant inside the NVDA screen reader. You are given what a user asked and some "
	"numbered lines that were looked up. You choose the one line that answers the user best, by its number."
)
# For a model that is not one of the very smallest: it may also say that no line answers the question. A very
# small model is never given that choice; it takes it at random.
_JUDGE_SYSTEM = (
	prompts.IDENTITY + " You are given what the user asked, where they are, and numbered lines that were looked up. Choose the line that tells the user "
	"how to do what they asked or answers their question, by its number. A line that is about something else, "
	"even if it shares words with the question, does not answer it. If no line answers the question, choose 0."
)
_VERIFY_SCHEMA = {
	"type": "object",
	"properties": {"done": {"type": "boolean"}, "missing": {"type": "string", "maxLength": 200}},
	"required": ["done", "missing"],
}
_VERIFY_SYSTEM = (
	"You check finished work for an assistant inside the NVDA screen reader. Compare the request with the results. "
	"Say done=true if the request was carried out or answered. Say done=false only if a clear part of the request "
	"was not done, and name that part in missing. Judge only from the results; do not guess."
)
SKIP, RETRY, STOP = 0, 1, 2
# What a link of a chain is after one of its steps ran (claw/skillchain.py): try that step again, or go on to what
# was put in after it.
_AGAIN, _NEXT = "again", "next"
# How many of the user's memories a link of a chain is given, recalled by the link's own words.
LINK_MEMORIES = 2


class _Answered(Exception):
	"""A request that plain code answers at once, with nothing done: the text is the answer."""


class _Spoken:
	"""The answer to a request said while the model writes it, a sentence at a time (claw/sentences.py): what plain
	code has ready first, then the model's sentences as they come, each with what plain code corrects in the whole
	answer (keys as NVDA writes them, nothing of the question the model was given), then the rest. Every piece is a SAY
	event, which the add-on speaks; the whole answer still comes as the ANSWER event, for reading afterwards."""

	def __init__(self, task):
		self.task = task
		# Whether anything was said, and whether anything the model wrote was.
		self.used = False
		self.fromModel = False
		# A piece that was only words of the question ("Based on the information found,") says nothing; the sentence
		# goes on in the next piece, which then begins the sentence.
		self._upper = False
		self._sentences = sentences.Sentences(self._piece)
		# What the answer may name keys from (set by _answer), and the keys found in it that none of them has: from
		# the first such sentence on, nothing more the model wrote is said.
		self.sources = ()
		self.madeUp = []

	def say(self, text):
		"""A piece plain code has ready, said as it is."""
		text = plainSpeech(text)
		if text:
			self._emit(text)
		return bool(text)

	def feed(self, delta):
		self._sentences.feed(delta)

	def flush(self):
		self._sentences.flush()

	def _piece(self, text):
		"""A piece the model wrote."""
		piece = " ".join(str(text or "").split())
		spoken = plainSpeech(text)
		# A long first sentence is begun at a comma: it is not the end of a sentence.
		if piece.endswith(",") and spoken.endswith("."):
			spoken = spoken[:-1] + ","
		spoken = unframed(nvdaKeys(spoken, self.sources)).strip()
		if not spoken:
			self._upper = self._upper or bool(piece)
			return False
		# A key that nothing looked up names is never said (llm.keysNotFound), nor a number or a name that nothing
		# looked up has (llm.factsNotFound): neither that sentence nor any after it. _answer then says the words that
		# were found. Where nothing is known to check against, nothing is held back.
		if not self.madeUp and self.sources:
			self.madeUp = keysNotFound(spoken, self.sources) or factsNotFound(spoken, self.sources)
		if self.madeUp:
			return False
		if self._upper:
			spoken = spoken[0].upper() + spoken[1:]
			self._upper = False
		self.fromModel = True
		self._emit(spoken)
		return True

	def _emit(self, text):
		self.used = True
		self.task.emit(taskModule.SAY, text)


class Stopped:
	"""A request the user stopped in the middle, as "carry on" needs it: its words, its plan with what each step found,
	how it was chosen, and when it was stopped. Kept in memory only."""

	def __init__(self, task, when):
		self.request = task.request
		self.said = getattr(task, "original", "") or task.request
		self.steps = list(task.steps)
		self.recipes = list(getattr(task, "recipes", None) or [])
		self.how = getattr(task, "how", None)
		self.params = getattr(task, "params", None)
		self.skills = list(getattr(task, "skills", None) or [])
		self.facts = dict(getattr(task, "facts", None) or {})
		self.when = when
		# A chain of skills that was stopped goes on with what its links had passed on (claw/skillchain.py).
		self.chain = getattr(task, "chain", None)
		self.slots = getattr(task, "slots", None)
		self.confirmAlways = bool(getattr(task, "confirmAlwaysBase", False))


class Orchestrator:
	"""runtime: the two models, or one model that does both jobs. registry: the tools.
	askUser(question, choices) returns the index the user chose, or None.
	situation() returns a short text about where the user is (app, window, focused control), or "".
	memory: lessons from earlier tasks, or None.
	Set after it is made: memories, the user's own memories (claw/memories.py), or None; program() gives the
	program in front; remembering() says when memories may be kept without being asked (memories.WHEN)."""

	def __init__(self, runtime, registry, askUser, situation=None, memory=None, lead=policy.LEAD,
			other=policy.OTHER):
		self.runtime = runtime
		self.registry = registry
		self.askUser = askUser
		self.situation = situation or (lambda: "")
		self.memory = memory
		self.lead = lead
		self.other = other
		# The user's choice of whether the models are asked one small question at a time: auto, always, never.
		self.stepwise = lambda: policy.AUTO
		self.memories = None
		# offer(request, recipes) gives a sentence about what can be downloaded, or ""; set by the add-on.
		self.offer = None
		# The faults of VisionClaw's own, counted by their place, and the one sentence when one came back
		# (claw/diagnose.py, Faults). None: nothing is counted or offered, as in the tests and evaluation scripts.
		self.faults = None
		# ended(task): called when a request has ended and something may be written about it here (not in a private
		# place, not while learning is off); set by the add-on, for what was tried in a program (claw/lastresort.py).
		self.ended = None
		self.program = lambda: ""
		self.remembering = lambda: memoriesModule.AUTO
		# The skills: VisionClaw's own and the user's (claw/skills.py), or None.
		self.skills = None
		# facts() gives where the user is as plain facts for the router (router.WEB and so on); set by the add-on.
		self.facts = lambda: {}
		# changesMade() gives how many changes have been put on the list of changes (claw/changes.py, ChangeLog.made), or
		# None where it cannot be told; set by the add-on. Another way is tried by itself only where a failed step put
		# nothing there (claw/tries.py).
		self.changesMade = lambda: None
		# here(facts) gives where the user is for the scope of skills (claw/scope.py): the program and its kind, the
		# window, the control. Set by the add-on; without it only what the router's facts say is known.
		self.here = None
		# skillSetup(task, skill, missing, status, request) is asked once for a request, where a skill the words
		# start needs a tool that is not on this computer: it runs the ladder for tools (the closest similar, then
		# the question before a download) and gives (whether the skill is ready now, a sentence for the user).
		# Set by the add-on; without it such a skill is not used, and the user is told.
		self.skillSetup = None
		# The request before this one, for a request that follows it (claw/followups.py): "do that again",
		# "and the pitch?". Kept while NVDA runs, and nowhere else.
		self.last = None
		# The request before, as the user said it, for a correction of it (claw/corrections.py). Only while NVDA runs.
		self.lastSaid = ""
		# What the last few requests did, the oldest first: each request with its steps, their tools and results, and its
		# answer, for a complaint about one of them ("you put the focus on the wrong control", claw/diagnose.py). Kept
		# so that it works with VisionClaw's log switched off. Only while NVDA runs, never written to the disk.
		self.recent = []
		# The evidence of the last few requests (claw/curator.py): what each was, did and how it went, what the user
		# was asked and chose, where they were and with which model. The ground for what VisionClaw is to learn by
		# itself later; nothing reads it yet. Only while NVDA runs, never written to the disk.
		self.evidence = curator.Recent()
		# A request the user stopped in the middle, kept so that "carry on" goes on from the step where it stopped
		# (Stopped). Only while NVDA runs, never written to the disk, and only for scratchpad.STOPPED_SECONDS.
		self.stopped = None
		# NVDA's own log as the add-on reads it (nvdalogfeed.Feed): mark() gives a place at its end, since(place) the
		# entries written after it that may be read, recent() those of the last minutes. None where NVDA keeps no log or
		# the user turned off reading it while VisionClaw works (the setting "useNvdaLog"). Never IO or debug entries.
		self.nvdaLog = None
		# The time of day as NVDA's log has it, seconds since the epoch: what is recent in the log.
		self.wallClock = time.time
		self.clock = time.monotonic
		# How requests were done well on this computer (claw/planning.py), or None; set by the add-on.
		self.plans = None
		# How requests went with each model on this computer (planning.Outcomes), or None; set by the add-on.
		self.outcomes = None
		# The words VisionClaw understands, its own and the user's (claw/understand.py), or None; set by the add-on.
		self.understanding = None
		# The names of where the user is (the program, the window's title, the focused control, the window's controls),
		# whose words count as known when a request typed in a hurry or heard wrongly is read (claw/spelling.py). Set by
		# the add-on; never a fault.
		self.wordsHere = lambda: []
		# The window in front, for a request to go somewhere that is read against it first (claw/infront.py): a
		# function that gives (the things of the window, what is known of the window), or None; set by the add-on.
		self.thingsHere = None
		# Where the work sheets of requests are written (claw/worksheet.py), or None to keep them in memory only.
		self.workFolder = None
		# Whether the answer is said a sentence at a time while the model writes it (SAY events), or whole when it has
		# finished: the user's choice, set by the add-on (the setting "streamAnswers"). Off where nobody listens.
		self.streaming = lambda: False
		# The lasting scratchpads (claw/scratchpad.Pads), or None; set by the add-on. learning() says whether the models
		# write down and learn on the fly (the setting "scratchpads"); subject() names the program or website the user is
		# in, whose learning scratchpad is used.
		self.pads = None
		self.learning = lambda: False
		self.subject = lambda: self.program()
		# One sentence when the user is in a program VisionClaw is making accessible window after window (claw/appaccess.py,
		# appaccesstools.contextText): how many of its windows are known and how much of its plan is left, so that the
		# model that chooses knows that "the other windows" and "the rest of the fixes" are about that program. "" where it
		# is not; set by the add-on. Never a fault.
		self.programMap = lambda: ""
		# Where the user is, as plain facts (gototools.spot): read at the start and at the end of a request, so that plain
		# code says where the user ended up where that moved, or is a place that tells NVDA almost nothing (claw/landing.py).
		# count: whether the controls of the window are counted, which is only needed at the end. None where it cannot be
		# read; set by the add-on. Never a fault.
		self.spot = lambda count=True: None
		# What Windows security did to a file VisionClaw's work opened in the last seconds, as plain sentences
		# (claw/defender.py, read by the add-on with wevtutil, which only reads), or "". Asked once at the end of a request
		# that had a step, also of one that was stopped or failed. Never a fault. Found inside NVDA on 2026-11-24: Defender
		# quarantined a file a search had opened, and nothing told the user.
		self.security = lambda seconds: ""
		# The lines of the learned layout of the window in front about the thing a step names (claw/windowlearn.stepLines,
		# windowlearntools.stepLines): layoutLines(query) gives them; set by the add-on. A step is given them only while
		# worksheet.LAYOUT_ON, which is off until measured, and never in a private place. Never a fault.
		self.layoutLines = lambda query: []
		# The board of what VisionClaw is busy with (claw/busy.Board), or None; set by the add-on. A chain that runs is a
		# job on it (busy.CHAIN), and the request's own job (task.statusJob) is paused meanwhile, so that nothing is said
		# twice (2026-11-24).
		self.board = None
		# The chains of skills: VisionClaw's own and the user's (claw/skillchain.Chains), or None; set by the add-on.
		# chainAsk() gives the user's choice about the question before a chain (skillchain.ASK_LONG and so on).
		# abilities: the PowerShell abilities, for checking a chain file that names one, or None.
		self.chains = None
		self.chainAsk = lambda: skillchain.ASK_LONG
		# How much is asked while a task is worked out (claw/universal.py), from the add-on: one of universal.LEVELS,
		# or universal.OFF. None where nothing turned it on: then a part no job fits is planned ahead, as it always was
		# (the tests and the evaluation scripts).
		self.workLevel = None
		self.abilities = None
		# What VisionClaw learns by itself (claw/curator.Curator), or None, in which case nothing is learned by itself
		# beyond what the older parts keep, and no place is a private one; set by the add-on. recall: the one place that
		# decides which remembered lines go to whom (claw/recall.Recall), or None.
		self.curator = None
		self.recall = None
		# Whether the request that runs was made in the VisionClaw chat (task.fromChat): then nothing of it is learned or
		# kept by itself (docs/PLAN-chatbot.md, 4.7, Phase 6: "a chat's requests are not put into plans.json, the scratchpads
		# or anything learned"). What the user asks to have kept, a memory or a task scratchpad, is kept as for any request.
		self._fromChat = False

	def _oneByOne(self):
		try:
			return policy.stepwise(self.stepwise(), self.runtime.entry(self.lead))
		except Exception:
			return False

	def _readers(self):
		"""Who reads what this request gives the models (claw/reading.py): the model that fills in the forms, chooses and
		answers, and the model that writes code, each with the most context it may have here. A fault leaves a reader
		that knows nothing, which is given what VisionClaw was measured with."""
		def one(role):
			try:
				entry = self.runtime.entry(role)
			except Exception:
				entry = None
			find = getattr(self.runtime, "contextCeiling", None)
			try:
				ceiling = find(role) if find is not None else None
			except Exception as e:
				debuglog.error("reading", "How much context the model may have here could not be worked out", e)
				ceiling = None
			return readingModule.Reader(entry, ceiling)

		lead, code = one(self.lead), one(CODER)
		debuglog.log("reading", f"What the models are given to read follows {lead} and, for code, {code}.")
		return lead, code

	def run(self, task):
		"""Carry out a task. Never raises: the outcome is in task.state and task.answer."""
		debuglog.log("task", f"New request: {task.request!r}. Reasoning setting: {task.reasoning}.")
		task.request = host.asked(task.request)  # in Linda, "Linda's rate" is what the plain code knows as "NVDA's rate"
		task.original = task.request
		self._fromChat = bool(getattr(task, "fromChat", False))
		# The files the user attached to this request: the words are read with them while it runs (claw/attached.py).
		attached.setNow(getattr(task, "attached", None) or ())
		try:
			# A request made in the VisionClaw chat keeps its work sheet in memory only, as the chat's own summaries do: no
			# file of the chat's words is written, not even for the time the request runs (docs/PLAN-chatbot.md, 4.7).
			task.sheet = worksheet.Sheet(None if self._fromChat else self.workFolder, task.request)
		except Exception as e:
			debuglog.error("worksheet", "The work sheet could not be made; the request goes on without a file", e)
			task.sheet = worksheet.Sheet(None, task.request)
		# What the steps pass on to each other under a name (task.Slots) is shown in the sheet, and given to the
		# steps that name it.
		task.sheet.slots = getattr(task, "slots", None)
		task.written = []
		# The lines of the lasting scratchpads given with this request: how it went is counted on them (_keepOnPads).
		task.givenNotes = []
		task.where = self._subject()
		# Where the user is, for what may be learned and recalled: in a private place nothing is (claw/learnrules.py).
		self._beginLearning(task)
		if self.pads is not None and self._learning():
			task.sheet.lasting = lambda query: self.pads.notesFor(query, task.where)
		if self._mayRecall():
			task.sheet.layout = lambda query: self.layoutLines(query)
		readersBefore = readingModule.use(*self._readers())
		# What every question to a model takes while this request runs, for the Ask window (claw/speed.py).
		noting = getattr(self.runtime, "noting", None)
		speeds = getattr(task, "speeds", None)
		try:
			with noting(speeds) if noting is not None and speeds is not None else contextlib.nullcontext():
				self._run(task)
		except taskModule.Cancelled:
			self._keepStopped(task)
			self._securityTold(task)
			task.setState(taskModule.CANCELLED, "Stopped.")
		except consensus.Declined:
			task.setState(taskModule.CANCELLED, "Cancelled. Nothing was changed.")
		except ModelMissing as e:
			task.missing = e.role
			task.emit(taskModule.ERROR, f"The {policy.ROLE_NAMES[e.role]} has not been downloaded yet.")
			task.setState(taskModule.FAILED, "A model is missing.")
		except EngineError as e:
			if task.cancel.is_set():
				self._keepStopped(task)
				self._securityTold(task)
				task.setState(taskModule.CANCELLED, "Stopped.")
			else:
				debuglog.error("task", "The engine failed during the request", e)
				task.emit(taskModule.ERROR, f"The task could not be finished: {e}")
				self._securityTold(task)
				task.setState(taskModule.FAILED, "The task failed.")
		except Exception as e:  # a bug must be reported to the user, not left as silence
			debuglog.error("task", "A fault inside VisionClaw ended the request", e)
			task.emit(taskModule.ERROR, (
				f"VisionClaw ran into a problem: {type(e).__name__}: {e}"
				+ (" Where it happened is written in VisionClaw's log." if debuglog.on() else "")))
			task.setState(taskModule.FAILED, "The task failed.")
			raise
		finally:
			attached.setNow(())
			readingModule.done(readersBefore)
			self._endChainJob(task)
			# The work sheet is deleted when the request ends, whatever way it ended.
			try:
				task.sheet.close()
			except Exception as e:
				debuglog.error("worksheet", "The work sheet could not be closed", e)
			debuglog.log("task", (
				f"Request ended as {task.state} after {task.seconds()} seconds. "
				f"Steps: {[(step.tool, step.status) for step in task.steps]}. Answer: {task.answer!r}"))
			# What a next request may lean on. A request that only had the last answer said again changes nothing.
			if not getattr(task, "keepLast", False):
				talk.went(any(step.recipe == talk.JOB and step.status == taskModule.STEP_DONE for step in task.steps))
				finder.went(any(step.tool in goose.ABOUT_PROGRAMS and step.status in (taskModule.STEP_DONE, taskModule.STEP_FAILED) for step in task.steps))
				try:
					self.last = followups.Last(
						task.request, getattr(task, "plainAnswer", "") or task.answer, self.clock(), task.state == taskModule.DONE)
					self.lastSaid = getattr(task, "original", "") or task.request
				except Exception as e:
					debuglog.error("followups", "The request could not be kept for the next one", e)
			try:
				self.recent = (list(getattr(self, "recent", None) or []) + [diagnose.record(task, self.clock())])[-diagnose.RECENT:]
			except Exception as e:
				debuglog.error("diagnose", "What the request did could not be kept for a complaint about it", e)
			self._keepEvidence(task)
			self._keepOnPads(task)
			self._endLearning(task)
			if self.ended is not None and self._mayLearn(task):
				try:
					self.ended(task)
				except Exception as e:
					debuglog.error("orchestrator", "What follows a request's end could not be done", e)
		return task

	# --- Learning and recalling by itself (claw/curator.py, claw/learnrules.py, claw/recall.py) ---

	def _beginLearning(self, task):
		"""A request begins: the gate looks at where the user is, and "that is wrong" is taken as being about what
		VisionClaw just said it learned only right after it said so. Never a fault."""
		task.private = ""
		try:
			if self.curator is not None:
				learnrules.setState(told=bool(self.curator.lastTold)
					and self.curator.clock() - self.curator.toldAt <= curator.TOLD_SECONDS)
				task.private = self.curator.begin() or ""
			if self.recall is not None:
				self.recall.begin()
		except Exception as e:
			debuglog.error("learning", "The gate for learning could not be asked; nothing is learned for this request", e)
			task.private = "the place could not be judged"
			# The curator is told so too: whoever asks it whether something may be learned or recalled hears no.
			try:
				self.curator.private = task.private
			except Exception:
				pass

	def _mayLearn(self, task=None):
		"""Whether anything may be written by itself for this request: not in a private place, not while the user
		turned learning by itself off, and never for a request made in the VisionClaw chat. Without a curator, as before."""
		if self._fromChat or getattr(task, "fromChat", False):
			return False
		if self.curator is None:
			return True
		try:
			return self.curator.mayLearn()
		except Exception:
			return False

	def _mayRecall(self):
		if self.curator is None:
			return True
		try:
			return self.curator.mayRecall()
		except Exception:
			return False

	def _evidenceOf(self, task):
		"""The evidence of a request as it stands now (claw/curator.gather)."""
		models = {"one": bool(policy.isOneModel(self.runtime))}
		for name, role in (("lead", self.lead), ("other", self.other)):
			try:
				models[name] = str((self.runtime.entry(role) or {}).get("id", ""))
			except Exception:
				models[name] = ""
		return curator.gather(task, self.clock(), getattr(task, "where", ""), getattr(task, "facts", None), models, self.registry)

	def _smallLead(self):
		try:
			return self._oneByOne() or (self.runtime.entry(self.lead) or {}).get("suggest") is False
		except Exception:
			return True

	def _curate(self, llm, task):
		"""When a request ends, before what is added to its answer: the curator reads what the request showed and
		writes what is to be kept, where the gate allows. Returns the one sentence the user is told, or "". A fault
		here is never a fault of the request."""
		if self.curator is None or not self._mayLearn(task):
			return ""
		try:
			evidence = self._evidenceOf(task)
			small = self._smallLead()
			return self.curator.curate(evidence, self._asking(task), None if small else llm, self.lead) or ""
		except taskModule.Cancelled:
			return ""
		except Exception as e:
			debuglog.error("learning", "What the request showed could not be learned from", e)
			return ""

	def _endLearning(self, task):
		"""A request ended: how it went is counted on every learned thing it was given, and what it was given is kept
		for a question about it. Never a fault. A request made in the VisionClaw chat counts on nothing learned."""
		if getattr(task, "fromChat", False):
			try:
				prompts.takeGiven()
				if self.recall is not None:
					self.recall.end(getattr(task, "original", "") or task.request)
			except Exception as e:
				debuglog.error("learning", "What was given with the request could not be kept for a question about it", e)
			return
		try:
			finished = task.state in (taskModule.DONE, taskModule.FAILED)
			if self.curator is not None:
				# The learned instructions that went with this request's model calls (claw/prompts.py).
				for kind, ident in prompts.takeGiven():
					self.curator.given(kind, ident)
				plain = getattr(task, "keepLast", False) or all(step.tool == ANSWER for step in task.steps)
				# What went wrong in the request, sorted by plain code, so that the same thing going wrong twice with a
				# learned skill or chain sets it aside (learned.SAME_WRONG).
				categories = [errors.sort(step.result).category for step in task.steps
					if step.status in curator._FAILED and step.result]
				self.curator.judge(planning.outcome(task) if finished and not plain else None, categories)
			if self.recall is not None:
				asksWhat = any(step.tool == "recall_explain" for step in task.steps)
				if asksWhat:
					self.recall.begin()
				else:
					self.recall.end(getattr(task, "original", "") or task.request)
		except Exception as e:
			debuglog.error("learning", "How the request went could not be counted on what was learned", e)

	def _keepEvidence(self, task):
		"""Keep what the request was and did as evidence, in memory, with the last ones (claw/curator.py). Never a
		fault of the request. A request made in the VisionClaw chat is no evidence for learning by itself."""
		if getattr(task, "fromChat", False):
			return
		try:
			models = {"one": bool(policy.isOneModel(self.runtime))}
			for name, role in (("lead", self.lead), ("other", self.other)):
				try:
					models[name] = str((self.runtime.entry(role) or {}).get("id", ""))
				except Exception:
					models[name] = ""
			recent = getattr(self, "evidence", None)
			if recent is None:
				recent = self.evidence = curator.Recent()
			curator.keep(recent, task, self.clock(), getattr(task, "where", ""), getattr(task, "facts", None), models,
				self.registry)
		except Exception as e:
			debuglog.error("curator", "What the request did could not be kept as evidence", e)

	def _asking(self, task):
		"""The question to the user as the orchestrator and the agreement put it, with what was asked and what was
		chosen written down on the task, for the evidence of the request. The answer is passed on as it is."""
		def ask(question, choices):
			began = self.clock()
			# The add-on writes down every question it puts to the user, also those a tool asks (plugin.clawAsk): then
			# this one is on the task already.
			had = len(getattr(task, "asked", ()) or ())
			chosen = self.askUser(question, choices)
			# The time a chain waits for the user's answer is no time it works (skillchain.CHAIN_SECONDS).
			chain = getattr(task, "chain", None)
			if chain is not None:
				chain.waited += max(0.0, self.clock() - began)
			try:
				picked = choices[chosen] if isinstance(chosen, int) and 0 <= chosen < len(choices) else None
				if len(task.asked) == had:
					task.asked.append((str(question), None if picked is None else str(picked)))
			except Exception:
				pass  # a task that keeps no questions: the answer still counts
			return chosen
		return ask

	# --- The stages ---

	def _run(self, task):
		for role in (VISION, CODER):
			if not self.runtime.hasModel(role):
				raise ModelMissing(role)
		llm = LLM(self.runtime, task)
		request = " ".join(task.request.split())
		# Where the user is before anything is done: what the end of the request is compared with (_landed).
		task.spotBefore = self._spotNow(False)

		task.setState(taskModule.UNDERSTANDING, "Understanding your request.")
		# "Carry on": the request that was stopped goes on from the step where it stopped (in memory only).
		if self._carryOn(llm, task, request):
			return
		# "Do the next one": the next thing on the open task scratchpad's list is carried out (claw/scratchpad.py).
		request = self._fromList(task, request)
		if request is None:
			return
		# The user's words, understood the way a text adventure understands its player: casual words and the user's
		# own taught words become the plain words VisionClaw knows, by plain code.
		# "No, I meant ...": what was meant is done instead of the request before (claw/corrections.py).
		request = self._corrected(task, request)
		request = self._understand(task, request, llm)
		# A request that follows the one before it is written out in full first, or answered at once. The short words
		# right after a window's layout was told, or during a tour of one ("more", "only the keys", "next"), are about
		# that window (claw/windowlearn.py) and are no follow-up of the request before.
		if windowlearn.asks(request):
			background = ""
		else:
			request, background = self._follow(llm, task, request)
		if request is None:
			return
		# "Shorter", "too wordy", "the keys first": a request that is nothing but a correction of how answers sound is
		# answered at once by plain code, and the curator counts it (_plainAnswer); no model chooses a job for it. Found
		# inside NVDA on 2026-11-24: Qwen3.5 9B took "shorter" for an NVDA setting with "short" in its name.
		# Only the fixed corrections: one made of the user's own words ("stop reading out ...") may be an NVDA setting.
		wording = curator.wordingOf(request)
		if wording is not None and wording[2]:
			debuglog.log("task", f"A correction of how answers sound, answered by plain code: {request!r}")
			self._plainAnswer(task, curator.notedText(wording, request))
			return
		# A first idea of how hard this is, from its words; corrected once the plan is known.
		small = self._oneByOne()
		# One model for both jobs: then nothing may be called an agreement between two models.
		one = policy.isOneModel(self.runtime)
		params = task.params = policy.select(planner.quickTriage(request), task.reasoning)._replace(
			oneByOne=small, oneModel=one)
		context = self._context(request, task.givenNotes)
		if background:
			context = f"{context}\n{background}" if context else background
		# What is known, kept for a part that is planned ahead after all (_planInstead), and whether a part no job
		# fits is worked out step by step (claw/universal.py).
		task.context = context
		task.workOut = self._worksOut()
		# Where the user is, as plain facts for the router (claw/router.py). Unknown hides nothing.
		try:
			task.facts = dict(self.facts() or {})
			# A request read against the window in front carries its job to the planner (planner.decided).
			if getattr(task, "inFront", None):
				task.facts[infront.FACT] = task.inFront
		except Exception as e:
			debuglog.error("router", "Where the user is could not be found out for the router", e)
			task.facts = {}
		# Where the user is, for the scope of skills: a skill made for another kind of program, another program,
		# window or control is left out, and the one made for this place comes first (claw/scope.py).
		task.here = self._hereNow(task, request)
		# The skills that fit the request, chosen by plain code from its words. One with steps of its own, whose
		# starting words the request has word for word, is the plan: the user's own, or one VisionClaw ships.
		task.skills = self._chooseSkills(task, request)
		# What worked before for the same words is recalled only where anything may be (claw/learnrules.py): never in a
		# private place, one on the user's own list among them (found inside NVDA on 2026-11-24).
		task.plans = self.plans if self._mayRecall() else None
		ownPlan = skillsModule.planned(task.skills, request)
		if ownPlan is not None and not self._setUp(task, [ownPlan], request):
			# Its steps need a tool that is not here, and it was not downloaded: they are not run.
			task.skills = [skill for skill in task.skills if skill is not ownPlan]
			ownPlan = None
		if ownPlan is not None and planner.asksHowOrWhy(request):
			# "How do I print this" asks how; it is answered with keys, and nothing is done (planner._HOW), also where
			# a skill's own words are in it: its steps would press keys that nobody asked to be pressed.
			debuglog.log("skills", f"{request!r} asks how or why, so the steps of the skill {ownPlan.slug} are not run.")
			ownPlan = None
		# A skill VisionClaw learned by itself from these very words (claw/curator.py): its steps are the jobs that
		# went well before. Below the user's own skills and VisionClaw's own, and never in a private place.
		if ownPlan is None:
			ownPlan = self._learnedSkill(task)
		found = self._skillPlan(task, ownPlan, request) if ownPlan is not None else None
		# A chain of skills (claw/skillchain.py): a chain file the words start or name is the plan, each link a
		# proven recipe; a plan of several things is worked as a chain where that helps. Any other request is
		# planned and run exactly as before.
		chain = None
		if found is None:
			try:
				chain = self._fileChain(task, request, params)
			except _Answered as e:
				self._plainAnswer(task, str(e))
				return
			if chain is not None:
				found = (chain.steps + [planner.answerStep()], "chain", chain.jobs())
		if found is not None:
			steps, how, recipes = found
		else:
			steps, how, recipes = consensus.agree(
				llm, task, request, context, self.registry, params, self._asking(task), self.lead, self.other)
			chain = self._compiledChain(task, request, steps, recipes, params)
		task.steps = steps
		if chain is not None and not self._chainStart(task, chain, request, params):
			# It needs a tool that is not here and was not downloaded: the request is planned as before.
			chain = task.chain = None
			steps, how, recipes = consensus.agree(
				llm, task, request, context, self.registry, params, self._asking(task), self.lead, self.other)
			task.steps = steps
		if chain is not None:
			self._beginChainJob(task, chain)
		steps = task.steps
		# Kept with the task, so that a request stopped in the middle can be carried on from where it stopped.
		task.recipes, task.how = recipes, how
		self._sheetPlan(task, steps, recipes, request)
		# Only the skills that speak about a step of this plan are kept and named: "turn off the game skill"
		# has the word game, but the game skill says nothing about turning a skill off.
		task.skills = [skill for skill in task.skills
			if planner.OTHER in recipes or any(skillsModule.applies(skill, recipe) for recipe in recipes)]
		# A skill that needs a tool which is not on this computer is not used as if it were ready: the user is told
		# what is closest and asked about the download, once for a request (docs/skillschain.md, Part 04).
		task.skills = self._setUp(task, task.skills, request)[:skillsModule.MAX_CHOSEN]
		# A skill may ask for more questions, never for fewer: with confirm: always, every change is asked about
		# while it is used, whatever the settings say.
		task.confirmAlways = any(getattr(skill, "confirm", "") == "always" for skill in task.skills)
		# What holds for the whole request; a link of a chain may add its own while it runs (_beforeLink).
		task.confirmAlwaysBase = task.confirmAlways
		if task.skills:
			task.emit(taskModule.DETAIL, "Skills used: " + "; ".join(skill.name for skill in task.skills) + ".")
		params = task.params = policy.select(
			{"complexity": planner.complexity(recipes), "needs_code": "write_addon" in recipes, "chain": chain is not None},
			task.reasoning,
		)._replace(oneByOne=small, oneModel=one)
		if one:
			task.emit(taskModule.DETAIL, "One model does both jobs here. It chooses what to do, and it checks its own work.")
		if small:
			task.emit(taskModule.DETAIL, "The model is asked one small question at a time, and answers are quoted from what was looked up.")
		task.emit(taskModule.DETAIL, (
			f"Parts of the request: {', '.join(recipes)}. Reasoning level: {params.reasoning}."
		))
		agreed = {
			consensus.AGREED: "The plan is ready" if one else "Both models agree on the plan",
			consensus.REVISED: "The model corrected its plan" if one else "Both models agree on a corrected plan",
			consensus.USER_CHOSE: "Using the plan you chose",
		}.get(how) or (f"Following the skill {ownPlan.name}" if ownPlan is not None else "The plan is ready")
		if chain is not None:
			agreed = f"Following the chain {chain.name}" if chain.name else "Working through your request as a chain of steps"
		task.setState(taskModule.WORKING, f"{agreed}: {len(chain.links) + 1 if chain is not None else len(steps)} steps.")

		# Every model has been used by now, so each has its place.
		where = getattr(self.runtime, "whereText", lambda: "")()
		if where:
			task.emit(taskModule.DETAIL, where)

		self._runSteps(llm, task, request, params)
		self._complete(llm, task, request, params, recipes, how)

	def _complete(self, llm, task, request, params, recipes, how):
		"""Everything after the steps: the next way where a way of looking found nothing, the answer, what is learned
		and kept, and what is added to the answer. Also for a request that was carried on after it was stopped."""
		# What was found is checked by plain code; a way of looking that found nothing is followed by the next way.
		self._nextWays(llm, task, request, params)
		# A request that followed the one before it, or whose words were understood as other words: the user is told
		# what it was taken as, before the answer.
		taken = self._taken(task, request)
		# A plan the model wrote itself is checked by the other model; recipes report their own failures.
		verified = params.verify and planner.OTHER in recipes and not self._allFailed(task)
		spoken = self._spoken(task, verified)
		answer = self._answer(llm, task, request, params, spoken, taken)
		if verified:
			answer = self._verify(llm, task, request, params, answer)

		# What the next request may lean on is the answer itself, without what is added to it below.
		task.plainAnswer = answer
		if taken is not None:
			answer = f"{taken} {answer}"
		self._learn(task)
		self._keepPlan(task, request, recipes, how)
		self._keepModel(task)
		kept = self._keep(task) or self._keepCorrection(task, request)
		# What the request showed is read by the curator, which writes what is to be kept where the gate allows, and
		# gives the one sentence that says so (claw/curator.py). One sentence about learning after one answer.
		learnedSaid = self._curate(llm, task)
		if learnedSaid and kept:
			learnedSaid = "VisionClaw also wrote something else down by itself; to hear it, say: what did you learn."
		kept = f"{kept}\n{learnedSaid}" if kept and learnedSaid else (kept or learnedSaid)
		# A thing on the task scratchpad's list that was carried out is checked off where it went well.
		ticked = self._tickOff(task)
		kept = f"{kept}\n{ticked}" if kept and ticked else (kept or ticked)
		# An answer worded from the scratchpads alone says so after it, by plain code (prompts.PAD_HELP says why).
		source = self._fromPads(task)
		kept = f"{kept}\n{source}" if kept and source else (kept or source)
		# What was said about a skill that needs a tool which is not on this computer.
		setUp = "\n".join(getattr(task, "skillNotes", None) or ())
		kept = f"{kept}\n{setUp}" if kept and setUp else (kept or setUp)
		if kept:
			answer = f"{answer.rstrip()}\n{kept}" if answer else kept
		# One sentence, said once, that something which fits this request can be downloaded (claw/offers.py).
		offered = self._offered(task, request, recipes)
		if offered:
			answer = f"{answer.rstrip()}\n{offered}" if answer else offered
		# The same fault of VisionClaw's own came back: one sentence on how to have it looked at, once for that fault.
		fault = self._ownFault(task, recipes)
		if fault:
			offered = f"{offered}\n{fault}" if offered else fault
			answer = f"{answer.rstrip()}\n{fault}" if answer else fault
		# Where the user is now, checked by plain code against where they were: never left somewhere without being told.
		landed = self._landed(task)
		if landed:
			answer = f"{answer.rstrip()}\n{landed}" if answer else landed
		# What Windows security did to a file the request's work opened, in its own words put into plain ones.
		guarded = self._security(task)
		if guarded:
			answer = f"{answer.rstrip()}\n{guarded}" if answer else guarded
		if spoken is not None and spoken.used:
			# The answer was said while the model wrote it: what was added to it is said after it, and the answer
			# itself comes whole for reading.
			spoken.say(kept)
			spoken.say(offered)
			spoken.say(landed)
			spoken.say(guarded)
			task.streamed = True
		task.answer = answer
		task.emit(taskModule.ANSWER, answer)
		task.setState(taskModule.DONE, "Finished.")

	def _security(self, task):
		"""What Windows security did while this request worked, or "": asked once, only where a step ran. Never a fault."""
		if getattr(task, "securityAsked", False):
			return ""
		task.securityAsked = True
		if not any(step.tool != ANSWER and step.status != taskModule.PENDING for step in task.steps):
			return ""
		try:
			said = str(self.security(task.seconds() + defender.MARGIN) or "")
		except Exception as e:
			debuglog.error("defender", "What Windows security did could not be read", e)
			return ""
		if said:
			debuglog.log("defender", f"Said with the request: {said}")
		return said

	def _securityTold(self, task):
		"""For a request that was stopped or failed, which has no answer to add it to: said on its own."""
		said = self._security(task)
		if said:
			task.emit(taskModule.ERROR, said)

	def _spotNow(self, count=True):
		"""Where the user is, as plain facts, or None. Never a fault."""
		try:
			return self.spot(count)
		except Exception as e:
			debuglog.error("landing", "Where the user is could not be read", e)
			return None

	def _landed(self, task):
		"""What the user is told at the end about where they are (claw/landing.py), or "": where the focus moved, where a
		request that only looked moved it, where a skill says the user is always told, and where the place tells NVDA
		almost nothing. Plain code, from NVDA's facts at the start and at the end. Never a fault."""
		try:
			before = getattr(task, "spotBefore", None)
			if before is None:
				return ""
			after = self._spotNow(True)
			if not after:
				return ""
			tools = [step.tool for step in task.steps if step.tool != ANSWER]
			told = any(tool in landing.TELLS_ITSELF for tool in tools)
			looksOnly = bool(tools) and all(getattr(self.registry.get(tool), "looks", False) for tool in tools)
			lands = [getattr(skill, "lands", "") for skill in (getattr(task, "skills", None) or [])]
			chain = getattr(task, "chain", None)
			if chain is not None:
				# A chain lands as the strongest of its links' skills say, and as its own file says.
				lands += [chain.lands] + [getattr(skill, "lands", "") for link in chain.links for skill in link.skills]
			expect = landing.expected(lands, looksOnly)
			said = landing.sentence(before, after, expect, told)
			# The value of the control the user is on changed, and no step that changes something worked: said first
			# (landing.valueChanged; found inside NVDA on 2026-11-25).
			changed = any(step.status == taskModule.STEP_DONE and getattr(self.registry.get(step.tool), "changes", False)
				for step in task.steps if step.tool != ANSWER)
			warning = landing.valueChanged(before, after, changed)
			if warning:
				said = f"{warning} {said}".strip()
			debuglog.log("landing", (
				f"Where the user is: before {before}, after {after}; expected {expect}"
				+ (f"; said: {said}" if said else "; nothing to say.")))
			return said
		except Exception as e:
			debuglog.error("landing", "Where the user is at the end could not be checked", e)
			return ""

	@staticmethod
	def _taken(task, request):
		"""What the request was taken as, in a sentence, or None when it was taken as the user said it."""
		if getattr(task, "said", ""):
			return followups.taken(task.said, request)
		if getattr(task, "understood", ""):
			return understand.taken(request)
		return None

	def _spoken(self, task, verified):
		"""Where the answer is said while the model writes it (_Spoken), or None when it is said whole at the end: where
		the user turned that off, where the other model checks the answer and may change it, and where a question about a
		correction may follow it, as a window that comes up silences what NVDA is still saying."""
		try:
			wanted = bool(self.streaming())
		except Exception:
			wanted = False
		if not wanted or verified or getattr(task, "corrects", ""):
			return None
		return _Spoken(task)

	def _follow(self, llm, task, request):
		"""For a request that follows the one before it (claw/followups.py): (the request written out in full,
		what the planner is told besides). A request that stands alone comes back as it is. (None, "") when the
		request was answered at once: the last answer said again, or nothing to do again. Plain code decides what
		kind of follow-up it is and writes it out where it can; else a model does, and plain code checks every
		word. A fault here never ends the request: it is then taken as the user said it."""
		if talk.goesOnWith(request):
			# It goes on with the talk before it, which the model is given (talktools.py).
			return request, ""
		if finder.just() and finder.whole(request) != request and (goose.wish(request) or goose.unnamed(request)):
			# "Run it" right after a program: plain code knows which one, so no model is loaded to say it (inside NVDA on 2026-12-24 that took 12 seconds).
			debuglog.log("followups", f"{request!r} is about the user's program: {finder.whole(request)!r}")
			return request, ""
		try:
			last = self.last
			age = None if last is None else max(0.0, self.clock() - last.when)
			found, full, tell = followups.resolve(request, last, age)
		except Exception as e:
			debuglog.error("followups", "The request before could not be looked at", e)
			return request, ""
		if found is None:
			return request, ""
		debuglog.log("followups", f"{request!r} follows the request before ({found}). Plain code makes of it: {full!r}")
		if tell:
			task.keepLast = True
			task.steps = [planner.answerStep()]
			task.steps[0].status, task.steps[0].result = taskModule.STEP_DONE, tell
			task.answer = tell
			task.emit(taskModule.ANSWER, tell)
			task.setState(taskModule.DONE, "Finished.")
			return None, ""
		if full is None:
			full = self._written(llm, request, last, found)
		if full is None or full.lower().rstrip(" .!?") == request.lower().rstrip(" .!?"):
			# Nobody could write it out for certain. The request stays as it was said, and the one before it is
			# given as what is known.
			return followups.bare(request), (followups.background(last) if full is None else "")
		task.said = request
		task.request = full
		task.emit(taskModule.TALK, (
			f"You said: \"{request}\". The request before was: \"{last.request}\". So this is taken as: {full}"))
		task.setState(taskModule.UNDERSTANDING, followups.taken(request, full))
		return full, ""

	def _written(self, llm, request, last, found=None):
		"""A follow-up written out in full by a model that is not one of the very smallest, if every word of it
		was said before; else None. The model gets the smallest question that fits the kind of follow-up."""
		try:
			entry = self.runtime.entry(self.lead) or {}
		except Exception:
			entry = {}
		if entry.get("suggest") is False:
			return None
		system, question = followups.ask(request, last, found)
		try:
			written = llm.json(self.lead, system, question, followups.SCHEMA, maxTokens=120).get("request")
		except (LLMError, AttributeError):
			return None
		full = followups.checked(written, request, last, mustChange=followups.strong(request))
		debuglog.log("followups", f"The model wrote {written!r}; plain code " + ("stands behind it." if full else "does not use it."))
		return full

	def _corrected(self, task, request):
		"""For a request that corrects the one before it ("no, I meant X"): what was meant, which is done instead, and
		the words of the request before are kept on the task for the question at the end (_keepCorrection). Any other
		request comes back as it is. Plain code reads it; a fault here never ends the request."""
		try:
			meant = corrections.correctionOf(request)
		except Exception as e:
			debuglog.error("corrections", "The request could not be read for a correction", e)
			return request
		if not meant:
			return request
		last = self.last
		age = None if last is None else max(0.0, self.clock() - last.when)
		before = self.lastSaid if age is not None and age <= corrections.SOON_SECONDS else ""
		task.request = meant
		if before:
			task.corrects = before
			task.emit(taskModule.TALK, (
				f"You said: \"{request}\". So the request before, \"{before}\", was not what you meant. This is taken as: {meant}"))
		else:
			task.emit(taskModule.DETAIL, f"Taken as: {meant}")
		debuglog.log("corrections", f"{request!r} corrects {before!r}; done instead: {meant!r}")
		return meant

	def _keepCorrection(self, task, request):
		"""After a correction that went well, and only when the user lets VisionClaw keep things: asks once whether the
		words of the request before should be understood as what was meant from now on, and with a yes keeps them as the
		user's own words (claw/understand.py). Returns the sentence that tells the user, or "". Never a fault."""
		before = getattr(task, "corrects", "")
		# Nothing is learned in a private place, and nothing while the user turned learning by itself off: then the
		# question is not asked either.
		if not before or self.understanding is None or not self._mayLearn(task):
			return ""
		try:
			if self.remembering() != memoriesModule.AUTO or planning.outcome(task) is not True:
				return ""
			pair = corrections.offer(self.understanding.trimmed(before), request, understand.refusal)
			if pair is None:
				return ""
			said, meant = pair
			choice = self._asking(task)("That was done. " + corrections.question(said, meant), list(corrections.CHOICES))
			if choice != 0:
				debuglog.log("corrections", f"The user did not want {said!r} kept as {meant!r}.")
				return ""
			self.understanding.teach(said, meant)
		except ValueError as e:
			return f"These words were not kept: {e}"
		except (taskModule.Cancelled, consensus.Declined):
			return ""
		except Exception as e:
			debuglog.error("corrections", "A correction could not be kept", e)
			return ""
		debuglog.log("corrections", f"Kept as the user's own words: {said!r} means {meant!r}")
		return (f"From now on, VisionClaw understands \"{said}\" as \"{meant}\". To undo it, say forget the word "
			f"{said}.")

	def _understand(self, task, request, llm=None):
		"""The request as VisionClaw understands its words (claw/understand.py). Where the meaning of a word was
		changed, the user is told now and at the start of the answer. A word typed in a hurry or heard wrongly is read
		as the word that was meant (claw/spelling.py), helped by the names of where the user is and, where anything may
		be recalled, the user's memories, the learning scratchpad of the program and the spellings VisionClaw learned;
		where plain code could not tell which word was meant, a model chooses among the words it found
		(_settleDoubts). A fault never ends the request."""
		task.spelled = []
		if self.understanding is None:
			return request
		recall = self._mayRecall()
		known = []

		def here():
			# Read only where the request has a word VisionClaw does not know, and once.
			if not known:
				known.append(self._wordsKnownHere(recall))
			return known[0]
		reading = self.understanding.read(request, here=here, learned=recall)
		if self._settleDoubts(llm, task, reading):
			# What a model chose is read again with the lines, so that a word it chose is understood like any other (a
			# greeting is left out, a way of saying what to do becomes the plain words).
			again = self.understanding.read(reading.text, here=here, learned=recall)
			reading = understand.Reading(again.text, reading.changes + [c for c in again.changes if c not in reading.changes],
				again.doubts)
		self._inFront(task, reading)
		task.spelled += [(said, meant, kind) for said, meant, kind in reading.changes
			if kind in (understand.GUESSED, understand.HEARD, understand.LEARNT) and (said, meant, "model") not in task.spelled]
		self._givenSpellings(reading)
		if not reading.changed or not reading.text:
			return request
		debuglog.log("understand", f"{request!r} is understood as {reading.text!r}: {understand.changesText(reading)}")
		task.request = reading.text
		try:
			task.sheet.understood = reading.text
			task.sheet.write()
		except Exception as e:
			debuglog.error("worksheet", "The work sheet could not be written", e)
		if reading.said:
			task.understood = reading.text
			task.emit(taskModule.TALK, f"You said: \"{request}\". {understand.taken(reading.text)}")
		else:
			task.emit(taskModule.DETAIL, f"Understood as: {reading.text}")
		return reading.text

	def _inFront(self, task, reading):
		"""A request to go somewhere, or to open or show something, read against the window in front first: where its
		words name one thing of that window and say nothing of somewhere else, the request is said in the words of the
		job that puts the user there, its job is known (planner.decided), and the user is told (claw/infront.py). The
		window is read only for such a request. Never a fault."""
		task.inFront = None
		if self.thingsHere is None or infront.wish(reading.text) is None:
			return
		try:
			things, place = self.thingsHere() or ((), {})
		except Exception as e:
			debuglog.error("infront", "The window in front could not be read for the request", e)
			return
		taken = infront.meant(reading.text, things, place)
		if taken is None:
			debuglog.log("infront", f"{reading.text!r} names nothing of the window in front on its own; read as it is")
			return
		debuglog.log("infront", f"{reading.text!r} is read against the window in front as {taken.text!r}: {taken.why}")
		reading.changes.append((reading.text, taken.text, understand.INFRONT))
		reading.text = taken.text
		task.inFront = (taken.text, taken.job)

	def _wordsKnownHere(self, recall):
		"""The names and lines whose words count as known for one request: where the user is, and, where anything may be
		recalled, the user's memories and the learning scratchpad of the program or website. Never a fault."""
		found = []
		try:
			found += [str(name) for name in (self.wordsHere() or ()) if name]
		except Exception as e:
			debuglog.error("spelling", "The names of where the user is could not be read", e)
		if not recall:
			return found
		try:
			if self.memories is not None:
				found += [entry.text() for entry in self.memories.all()]
		except Exception as e:
			debuglog.error("spelling", "The memories could not be read for their words", e)
		try:
			if self.pads is not None and self._learning():
				pad = self.pads.learning(self._subject())
				found += [note.text for note in (getattr(pad, "notes", None) or ())]
		except Exception as e:
			debuglog.error("spelling", "The learning scratchpad could not be read for its words", e)
		return found

	def _settleDoubts(self, llm, task, reading):
		"""A word plain code could not settle is put to the model that chooses as one small choice among the words plain
		code found, with the word as it was written as the last choice (spelling.settleDoubt). The very smallest models
		are not asked: their word stays as it was written. A stop of the request is passed on; anything else leaves the
		word as it was written."""
		if not reading.doubts or llm is None:
			return False
		try:
			entry = self.runtime.entry(self.lead) or {}
		except Exception:
			entry = {}
		if entry.get("suggest") is False:
			debuglog.log("spelling", f"Left as written, the model is one of the very smallest: {reading.doubts!r}")
			return False
		system = f"{prompts.IDENTITY}\n{spelling.DOUBT_SYSTEM}"
		settled = False
		for doubt in list(reading.doubts)[:spelling.MAX_DOUBTS]:
			meant = spelling.settleDoubt(llm, self.lead, system, reading.text, doubt)
			debuglog.log("spelling", f"The model read {doubt.typed!r} as {meant or 'it was written'!r}; offered {doubt.choices!r}")
			if meant and reading.settle(doubt.typed, meant):
				task.spelled.append((doubt.typed, meant, "model"))
				settled = True
		return settled

	def _givenSpellings(self, reading):
		"""How the request goes is counted on every spelling VisionClaw learned that it was read with (claw/curator.py)."""
		if self.curator is None:
			return
		for said, _meant, kind in reading.changes:
			if kind == understand.LEARNT:
				try:
					self.curator.given(learnedModule.SPELLING, said.lower())
				except Exception as e:
					debuglog.error("learning", "A learned spelling could not be counted", e)

	def _sheetPlan(self, task, steps, recipes, request):
		"""The plan, written into the work sheet. A fault here never ends the request."""
		try:
			task.sheet.plan(steps, recipes, understood=request)
		except Exception as e:
			debuglog.error("worksheet", "The plan could not be written into the work sheet", e)

	def _hereNow(self, task, request):
		"""Where the user is, for the scope of skills, or None where it is not known or does not count: where the
		request's own words go somewhere else first, what follows is about that place. Never a fault."""
		try:
			if scopeModule.goesElsewhere(request):
				debuglog.log("skills", f"{request!r} goes somewhere else first, so no skill is left out for where the user is now.")
				return None
			facts = getattr(task, "facts", None) or {}
			return dict((self.here(facts) if self.here is not None else scopeModule.where("", facts)) or {})
		except Exception as e:
			debuglog.error("skills", "Where the user is could not be found out for the skills", e)
			return None

	def _chooseSkills(self, task, request):
		"""The skills that fit a request, by its words, and by where the user is. A skill only helps, so a fault here
		never ends the request."""
		if self.skills is None:
			return []
		try:
			if getattr(self.skills, "scoped", False):
				return self.skills.choose(request, where=getattr(task, "here", None))
			return self.skills.choose(request)
		except Exception as e:
			debuglog.error("skills", "The skills could not be chosen", e)
			return []

	def _setUp(self, task, chosen, request):
		"""The skills of `chosen` that are ready. For one that needs a tool which is not on this computer, the ladder
		for tools is run, once for a request: what is closest is said, and where the tool can be downloaded the
		user is asked. A skill that is still not ready is not used, and the answer says so. Never a fault."""
		ready = []
		for skill in chosen or ():
			try:
				status, missing = (self.skills.requirements(skill) if hasattr(self.skills, "requirements")
					else (skillsModule.READY, ()))
			except Exception as e:
				debuglog.error("skills", f"What the skill {getattr(skill, 'slug', '?')} needs could not be checked", e)
				status, missing = skillsModule.READY, ()
			if status == skillsModule.READY:
				ready.append(skill)
				continue
			notes = getattr(task, "skillNotes", None)
			if notes is None:
				notes = task.skillNotes = []
			needed = ", ".join(missing)
			keep, said = False, ""
			if self.skillSetup is not None and not getattr(task, "setUpAsked", False):
				task.setUpAsked = True
				try:
					keep, said = self.skillSetup(task, skill, missing, status, request)
				except taskModule.Cancelled:
					raise
				except Exception as e:
					debuglog.error("skills", f"The tools the skill {skill.slug} needs could not be set up", e)
					keep, said = False, ""
			if not said and not keep:
				said = (f"The skill {skill.name} was not used: it needs {needed}, which is not on this computer. "
					"Your request was carried out without it.")
			debuglog.log("skills", f"The skill {skill.slug} needs {needed}: {'ready now' if keep else 'not used'}.")
			if said:
				notes.append(said)
			if keep:
				ready.append(skill)
		return ready

	def _skillPlan(self, task, skill, request):
		"""The steps a skill sets out, each a proven recipe given the skill's own words for it, or None when none
		of its recipes can be used here. Returns (steps, how, recipes)."""
		available = planner.available(self.registry)
		steps, recipes = [], []
		for recipe, words in skill.steps:
			if recipe in available:
				steps += planner.recipeSteps(recipe, words or request, self.registry)
				recipes.append(recipe)
		if not steps:
			return None
		task.emit(taskModule.TALK, (
			f"\"{request}\": following the skill {skill.name}, step by step as it is written: "
			+ "; ".join(planner.label(recipe) for recipe in recipes) + "."))
		return steps + [planner.answerStep()], "skill", recipes

	# --- Chains of skills (claw/skillchain.py; docs/skillschain.md, Part 06) ---

	def _saidAlone(self, task):
		"""The user's own words of a request that stands by itself, or "": a request that leaned on the one before
		it, corrected it, came from the task's list or carried a stopped request on is not one."""
		if getattr(task, "said", "") or getattr(task, "corrects", "") or getattr(task, "fromList", None):
			return ""
		return " ".join(str(getattr(task, "original", "") or task.request).split())

	def _learnedSkill(self, task):
		"""The learned skill for these very words, where the user is, or None. Never a fault."""
		try:
			said = self._saidAlone(task)
			if not said or self.skills is None or not self._mayRecall() or not hasattr(self.skills, "learnedFor"):
				return None
			skill = self.skills.learnedFor(said, getattr(task, "here", None))
			if skill is not None and self.curator is not None:
				self.curator.given(learnedModule.SKILL, skill.slug)
			if skill is not None:
				debuglog.log("skills", f"{said!r} is done by the learned skill {skill.slug}.")
			return skill
		except Exception as e:
			debuglog.error("skills", "The learned skills could not be looked at", e)
			return None

	def _learnedChain(self, task):
		"""The learned chain for these very words, where the user is, or None. Never a fault."""
		try:
			said = self._saidAlone(task)
			if not said or not self._mayRecall() or not hasattr(self.chains, "learnedFor"):
				return None
			chain = self.chains.learnedFor(said, getattr(task, "here", None))
			if chain is not None and self.curator is not None:
				self.curator.given(learnedModule.CHAIN, chain.slug)
			return chain
		except Exception as e:
			debuglog.error("chain", "The learned chains could not be looked at", e)
			return None

	def _chainContext(self, task, params=None):
		"""What compiling a chain needs: the tools, the skills, where the user is, and which models are in memory."""
		def loaded(role):
			if role == skillchain.HARD:
				return False
			fn = getattr(self.runtime, "loaded", None)
			return True if fn is None else bool(fn(self.other if role == skillchain.OTHER else self.lead))
		return skillchain.Context(self.registry, self.skills, self.abilities, getattr(task, "here", None),
			getattr(task, "skills", ()), loaded, bool(getattr(params, "oneModel", False)))

	def _fileChain(self, task, request, params):
		"""The chain file a request starts by its words, or names ("run the chain ..."), made ready for it; None
		where the request starts none. Plain code chooses it; no model is asked. A question about chains, a chain to
		be made, and a question about how or why something is done start none. Raises _Answered where a chain was
		named that cannot be run, with the sentence that says why."""
		if self.chains is None:
			return None
		wished = None
		try:
			wished = skillchain.wish(request)
			if wished is not None and wished["do"] != skillchain.RUN:
				return None
			phrase, rest = None, None
			if wished is not None:
				found, rest = skillchain.named(self.chains, wished["name"])
				if found is None:
					raise _Answered(f"VisionClaw has no chain called {uncut(wished['name'])}. To hear the chains it has, say: "
						"what chains do you have. Nothing was done.")
				problems = self.chains.problems(found)
				if not found.on or problems or found.scopeError:
					raise _Answered(f"The chain {found.name} cannot be run: " + (
						"it is turned off. To turn it on, say: turn on the chain " + found.name + "." if not found.on
						else " ".join(problems) or found.scopeError) + " Nothing was done.")
				if not skillchain.allowed(found, request):
					raise _Answered(f"The chain {found.name} reads VisionClaw's own log and corrects its own code, which is "
						"done only when you ask for exactly that in your own words. Nothing was done.")
				phrase = ""
				rest = rest or found.name
			else:
				if planner.asksHowOrWhy(request):
					return None
				found, phrase = self.chains.choose(request, getattr(task, "here", None))
				if found is None:
					# A chain VisionClaw kept by itself from these very words: the lowest among equals.
					found = self._learnedChain(task)
					if found is None:
						return None
					phrase, rest = request, request
			chain = skillchain.fromFile(found, request, self._chainContext(task, params), phrase, rest)
			debuglog.log("chain", f"{request!r} is worked by the chain {chain.slug}: {chain.jobs()}")
			return chain
		except _Answered:
			raise
		except skillchain.ChainError as e:
			debuglog.error("chain", "A chain could not be made ready", e)
			if wished is not None:
				raise _Answered(f"{e} Nothing was done.")
			return None
		except Exception as e:
			debuglog.error("chain", "The chains could not be looked at for the request", e)
			return None

	def _compiledChain(self, task, request, steps, recipes, params):
		"""A plan of several things, worked as a chain where that helps (skillchain.worth): three things or more, a
		thing that leans on the one before it, a guard or a check that applies, or a PowerShell link beside another.
		None where the request runs exactly as before: then no step carries a link. A plan a model wrote itself is
		never made a chain. A fault here is no fault of the request."""
		try:
			if self.chains is None or planner.OTHER in recipes or any(step.recipe is None for step in steps if step.tool != ANSWER):
				return None
			if len({step.part for step in steps if step.tool != ANSWER}) < 2:
				return None
			chain = skillchain.fromSteps(request, steps, recipes, self._chainContext(task, params))
			helps, why = skillchain.worth(chain)
			if not helps:
				return None
			skillchain.attach(chain)
			# The links in the order they are run (skillchain.schedule): the plan's own order, unless a link that only
			# looks could go first because what works on it is ready; then the steps follow their links.
			answer = [step for step in steps if step.tool == ANSWER]
			steps[:] = [step for link in chain.links for step in link.steps] + answer
			debuglog.log("chain", f"{request!r} is worked as a chain of {len(chain.links)} links, because {why}: {chain.jobs()}")
			return chain
		except Exception as e:
			debuglog.error("chain", "The plan could not be made a chain; it runs as it is", e)
			for step in steps:
				step.link = None
			return None

	def _beginChainJob(self, task, chain):
		"""A chain that runs is a job on the board: the status updates and NVDA+Alt+P say which chain and where it is
		(task.statusText). The request's own job is paused meanwhile. Never a fault."""
		if self.board is None or getattr(task, "chainJob", None) is not None:
			return
		try:
			what = chain.name or "of the steps of your request"
			task.chainJob = self.board.begin(busy.CHAIN.format(what=what), task.statusText, cancel=task.cancel)
			outer = getattr(task, "statusJob", None)
			if outer is not None:
				outer.pause()
		except Exception as e:
			debuglog.error("busy", "The chain could not be put on the board", e)

	def _endChainJob(self, task):
		"""The chain's job ends, however the request ended, and the request's own job goes on. Never a fault."""
		job = getattr(task, "chainJob", None)
		if job is None or self.board is None:
			return
		try:
			task.chainJob = None
			self.board.end(job, said=False)
			outer = getattr(task, "statusJob", None)
			if outer is not None:
				outer.resume()
		except Exception as e:
			debuglog.error("busy", "The chain's job could not be ended", e)

	def _chainStart(self, task, chain, request, params):
		"""Before a chain's first link: what it needs is looked for once, its links are written into the work sheet,
		and the user is told its steps, and asked where it is long (skillchain.asksFirst) with Go ahead, Change it
		and No. False where the chain needs a tool that is not here and was not downloaded. A no ends the request
		with nothing changed (consensus.Declined)."""
		task.chain = chain
		chain.started, chain.waited = self.clock(), 0.0
		try:
			chain.program = self.program() or ""
		except Exception:
			chain.program = ""
		one = bool(getattr(params, "oneModel", False))
		# What plain code read from the request for the chain (a folder, a file, a tool) is handed on like any value.
		for name, value in (getattr(chain, "given", None) or {}).items():
			try:
				task.slots.set(name, value, taskModule.TEXT, "your request")
			except ValueError as e:
				debuglog.log("chain", f"What the request names for {name} was not handed on: {e}")
		# What the chain and the skills of its links need: asked about once, before the first link.
		if chain.needs and not self._setUp(task, [chain], request):
			return False
		for link in chain.links:
			if any(getattr(skill, "needs", ()) for skill in link.skills):
				link.skills = tuple(self._setUp(task, link.skills, request))
		try:
			task.sheet.section("Chain", skillchain.sheetText(chain, one))
		except Exception as e:
			debuglog.error("worksheet", "The chain could not be written into the work sheet", e)
		for note in chain.notes:
			task.emit(taskModule.TALK, note)
		task.emit(taskModule.DETAIL, "The chain's links: " + skillchain.reasonsText(chain, one))
		try:
			mode = self.chainAsk()
		except Exception:
			mode = skillchain.ASK_LONG
		if not skillchain.asksFirst(chain, mode):
			# A short chain is told, not asked about: each step that changes something still asks for itself.
			task.emit(taskModule.STATE, skillchain.overview(chain))
			return True
		ask = self._asking(task)
		for _again in range(skillchain.MAX_CHANGES + 1):
			task.setState(taskModule.WAITING, "Waiting for your go-ahead.")
			choice = ask(skillchain.overview(chain) + " Go ahead?", [skillchain.GO, skillchain.CHANGE, skillchain.NO])
			task.check()
			if choice == 0:
				task.emit(taskModule.TALK, "You said: go ahead.")
				return True
			if choice != 1:
				raise consensus.Declined()
			links = list(chain.links)
			picked = ask("Which step should be left out? To have something done differently, choose the last one and say "
				"your request again in other words.",
				[f"Leave out step {number}: {link.title}" for number, link in enumerate(links, 1)]
				+ ["Leave nothing out", "Do none of it. I will say it differently."])
			task.check()
			if picked is None or picked > len(links):
				raise consensus.Declined()
			if picked == len(links):
				continue
			gone = skillchain.without(chain, links[picked])
			task.steps = [step for step in task.steps if getattr(step, "link", None) not in gone]
			task.emit(taskModule.TALK, "Left out: " + "; ".join(link.title for link in gone) + "."
				+ (" The others were left out with it, because they need what it finds." if len(gone) > 1 else ""))
			if not chain.links:
				raise consensus.Declined()
		return True

	def _linkGuide(self, link):
		"""What a link's steps are told: its own skills' sentences in its own small share, NVDA's log where they want
		it, and what the user asked VisionClaw to remember that is about the link's own words."""
		guide = skillchain.guide(link)
		mine = list(getattr(link, "memories", ()) or ())
		if mine:
			guide = "\n".join(([guide] if guide else []) + ["The user asked VisionClaw to remember:"] + [f"- {text}" for text in mine])
		return guide

	def _linkEvent(self, task, link, step):
		"""A chain says one step for each link, in the link's own words; the tools inside a link are a detail."""
		chain = getattr(task, "chain", None)
		total = len(chain.links) + 1 if chain is not None else len(task.steps)
		if not link.said:
			link.said = True
			task.emit(taskModule.STEP, f"Step {link.number} of {total}: {link.title[:1].upper() + link.title[1:]}.")
		else:
			task.emit(taskModule.DETAIL, f"{step.title}" + (f": {uncut(step.part)}" if link.each else "") + ".")

	@staticmethod
	def _settle(link, status, result="", tell=""):
		"""A link that is not run: every step of it gets the status and the reason, and is passed over."""
		for number, step in enumerate(link.steps):
			if step.status in (taskModule.STEP_DONE,) and not getattr(step, "settled", False):
				continue
			step.status, step.result, step.settled = status, result, True
			if tell and number == 0:
				step.tell = tell

	def _settleDependents(self, task, link, status, result):
		chain = getattr(task, "chain", None)
		for other in (chain.dependents(link) if chain is not None else ()):
			if not other.ended:
				other.ended, other.begun = "left out", True
				self._settle(other, status, result)

	def _beforeLink(self, llm, task, request, link, params):
		"""Before the first step of a chain's link, all by plain code: the chain's time, what the link depends on, the
		values it is handed, a link repeated for a list, where the user is now and the skills for that place, a
		question the link asks, and its guards. False where the link is not run; its steps then say why."""
		chain = task.chain
		link.begun = True
		slots = task.slots
		# The chain's time, not counting what it waited for the user.
		# A model that is slow on this computer gets as long as a number of its own questions take (claw/pace.py).
		allowed = skillchain.CHAIN_SECONDS
		try:
			usual = [llm.paced(role)[1] for role in {self.lead, self.other}]
			allowed = pace.budget(skillchain.CHAIN_SECONDS, max([seconds for seconds in usual if seconds] or [0]))
		except Exception:
			allowed = skillchain.CHAIN_SECONDS
		if self.clock() - chain.started - chain.waited > allowed:
			said = (f"VisionClaw stopped the chain after {int(allowed // 60)} minutes of work. What was not done: "
				+ "; ".join(other.title for other in chain.links if not other.ended) + ". Say carry on to go on with it.")
			first = True
			for other in chain.links:
				if not other.ended:
					other.ended, other.begun = "out of time", True
					self._settle(other, taskModule.SKIPPED, "", said if first else "")
					first = False
			task.emit(taskModule.TALK, said)
			return False
		for name in link.needs:
			other = chain.get(name)
			if other is not None and other.ended != "done":
				link.ended = "left out"
				self._settle(link, taskModule.NOT_NEEDED if other.ended == "no" else taskModule.SKIPPED,
					"What it depends on was not done.")
				return False
		if link.condition:
			name, wanted = link.condition
			if bool(slots.has(name) and slots.get(name)) != wanted:
				link.ended = "not needed"
				self._settle(link, taskModule.SKIPPED, "")
				task.emit(taskModule.DETAIL, f"Step {link.number} is not needed: what it depends on did not hold.")
				return False
		missing = [name for name in link.reads if not slots.has(name)]
		if missing and getattr(link, "narrow", False):
			link.ended = "left out"
			said = (f"This was not done: {link.title}. It needs {', '.join(name.replace('_', ' ') for name in missing)}, "
				"which the step before it did not find.")
			self._settle(link, taskModule.SKIPPED, "", said)
			self._settleDependents(task, link, taskModule.SKIPPED, "")
			return False
		# The values it is handed, put into its words by plain code: no model copies them.
		part = link.part
		if link.words:
			part = skillchain.filledIn(link.words, slots)
		elif getattr(link, "leans", ""):
			part = skillchain.leaning(link.part, slots, link.leans)
		if link.each and not getattr(link, "fanned", False):
			items = list(slots.get(link.each) or ()) if slots.has(link.each) else []
			if not items:
				link.ended = "not needed"
				self._settle(link, taskModule.SKIPPED, "")
				return False
			if len(items) > skillchain.MAX_FAN:
				task.emit(taskModule.TALK, (
					f"There are {len(items)} of them. VisionClaw does this for the first {skillchain.MAX_FAN} and leaves the "
					"others; ask again for the rest."))
			new = []
			for item in items[:skillchain.MAX_FAN]:
				new += skillchain.stepsFor(link, skillchain.filledIn(link.words or link.part, slots, item), self.registry)
			at = task.steps.index(link.steps[0])
			task.steps[at:at + len(link.steps)] = new
			link.steps, link.fanned = new, True
		elif part != link.part:
			task.emit(taskModule.DETAIL, f"Handed on by plain code: {part}")
			link.part = part
			for step in link.steps:
				step.part = step.detail = part
		# Where the user is now, where a link before this one may have moved them, and the skills for that place.
		at = chain.links.index(link)
		if not link.skillNames and any(skillchain._moves(earlier) for earlier in chain.links[:at]):
			try:
				here = None if scopeModule.goesElsewhere(link.part or "") else dict(
					(self.here(getattr(task, "facts", None) or {}) if self.here is not None else None) or {}) or None
				if here != link.where:
					link.where = here
					link.skills = tuple(self._setUp(task, skillchain.skillsFor(link, self.skills, getattr(task, "skills", ()), here), request))
					debuglog.log("chain", f"Step {link.number} starts in another place ({scopeModule.hereText(here)}); its skills now: "
						f"{[skill.slug for skill in link.skills]}")
			except taskModule.Cancelled:
				raise
			except Exception as e:
				debuglog.error("chain", "Where the user is could not be read again for a link", e)
		# The user's memories that are about this link's own words.
		if self.recall is not None:
			# The recall facade decides what a link is given: at most LINK_MEMORIES memories, none in a private place.
			try:
				link.memories = [line.text for line in self.recall.lines(
					recallModule.LINK, link.part or link.title, self.program(), self._smallLead(),
					stores=(recallModule.MEMORY,))][:LINK_MEMORIES]
			except Exception as e:
				debuglog.error("memories", "The memories could not be recalled for a link", e)
		elif self.memories is not None and self._mayRecall():
			try:
				link.memories = list(self.memories.recall(link.part or link.title, self.program()))[:LINK_MEMORIES]
			except Exception as e:
				debuglog.error("memories", "The memories could not be read for a link", e)
		if link.asks:
			task.setState(taskModule.WAITING, "Waiting for your answer.")
			choice = self._asking(task)(skillchain.filledIn(link.asks, slots), ["Yes", "No"])
			task.check()
			task.setState(taskModule.WORKING, "Going on.")
			if choice != 0:
				link.ended = "no"
				self._settle(link, taskModule.NOT_NEEDED, "You said no.")
				self._settleDependents(task, link, taskModule.NOT_NEEDED, "What it depends on was not done, because you said no.")
				return False
		# The guards: a rule that the link would break stops it, with a sentence; a guard can only forbid.
		try:
			now = {"started": chain.program, "program": self.program() or ""}
		except Exception:
			now = {}
		why = skillchain.violation(link, getattr(link, "rules", ()), slots, now)
		if why:
			link.ended = "refused"
			debuglog.log("chain", f"A guard stopped step {link.number}: {why}")
			task.emit(taskModule.TALK, why)
			self._settle(link, taskModule.SKIPPED, "", why)
			self._settleDependents(task, link, taskModule.SKIPPED, "")
			return False
		# A link may add questions, never take one away: while it runs, every change is asked about where a skill or
		# a rule of it says so.
		task.confirmAlways = bool(getattr(task, "confirmAlwaysBase", False)
			or skillchain.asksEveryChange(getattr(link, "rules", ()))
			or any(getattr(skill, "confirm", "") == "always" for skill in link.skills))
		return True

	def _afterStep(self, llm, task, request, link, step, index, params, worked):
		"""After a step of a chain's link ran. On its last step that worked: the link's check, by plain code, which can
		turn a result into a failure; then what it hands on. Where it failed: the same again after a short wait for
		what may pass by itself, or its other way. Returns whether the step counts as done, or _AGAIN to run it again,
		or _NEXT to go on to the steps put in after it."""
		last = step is link.steps[-1] or (link.each and step is self._lastOfItem(link, step))
		if worked and last:
			ok, why = self._checkLink(task, link, step)
			if not ok:
				step.status, step.result = taskModule.STEP_FAILED, why
				# Kept for the answer: where the user passes the step over, the answer says what the check found.
				step.checkFailed = why
				task.emit(taskModule.TALK, f"Checked step {link.number}: {why}")
				worked = False
			elif link.verify and not errors.isNo(step.result):
				task.emit(taskModule.DETAIL, f"Checked step {link.number}: it did what it was for.")
		if not worked:
			# The healer, by plain rules: what may pass by itself is tried again after a short wait, once, and only for
			# a link that changes nothing; then the link's other way.
			sorted_ = errors.sort(step.result)
			if (sorted_.next == errors.RETRY and link.looks and not getattr(step, "retried", False)):
				step.retried = True
				task.emit(taskModule.DETAIL, f"{sorted_.sentence} Trying once more after a short wait.")
				if errors.pause(task.cancel, errors.waits()[0]):
					return _AGAIN
				task.check()
			if link.fallback and not link.fromFallback and link.fallback in planner.available(self.registry) and last:
				self._otherWay(task, link, step, index)
				return _NEXT
			# No other way of its own (left): S1's other ways, as a step of a recipe has them, each in the link's place.
			way = self._linkOtherWay(llm, task, link, step)
			if way:
				self._otherWay(task, link, step, index, way)
				return _NEXT
			return False
		if not last:
			return True
		result = str(step.result or "")
		if errors.isNo(result):
			link.ended = "no"
			self._settleDependents(task, link, taskModule.NOT_NEEDED, "What it depends on was not done, because you said no.")
			return True
		# What the link hands on: plain code reads it from the result; a model is asked only for what plain code
		# cannot read, and its value is kept only where it stands in the result.
		if link.writes and not (link.each and step is not link.steps[-1]):
			filled, missing = skillchain.fill(link, task.slots, result, step.data, self._slotAsker(llm, task, link, step, params),
				f"step {link.number}, {link.title}")
			if filled:
				task.emit(taskModule.DETAIL, "Passed on: " + "; ".join(task.slots.lines(filled)))
			if missing and link.looks and not getattr(link, "refilled", False):
				# The link that should have found it is run once more before anything that needs it is left out.
				link.refilled = True
				task.emit(taskModule.DETAIL, f"Step {link.number} did not give {', '.join(missing)}; it is run once more.")
				return _AGAIN
			if missing:
				debuglog.log("chain", f"Step {link.number} could not hand on: {missing}")
		link.ended = "done"
		step.quiet = bool(getattr(link, "quiet", False))
		# A sentence the link adds by plain code when it was done, with what was handed on put into it.
		if getattr(link, "says", ""):
			step.then = skillchain.filledIn(link.says, task.slots)
		return True

	@staticmethod
	def _lastOfItem(link, step):
		"""For a link repeated for a list: the last step of the same thing as this step."""
		same = [other for other in link.steps if other.part == step.part]
		return same[-1] if same else step

	def _checkLink(self, task, link, step):
		"""A link's check (skillchain.verdict), with what it needs from outside: for a window that should be open or
		closed, the list of open windows is read, a few times with short waits, since a program takes a moment."""
		if not link.verify:
			return True, ""
		data = dict(step.data or {})
		if link.verify[0] == "window" and not errors.isNo(step.result):
			tool = self.registry.get("list_windows")
			if tool is None:
				return True, ""
			form = tool.autoForm(link.part, task.slots)
			if any(name not in form for name in tool.fields):
				return True, ""
			found = (True, "")
			for wait in [0.0] + errors.waits():
				if wait and not errors.pause(task.cancel, wait):
					task.check()
				worked, listed = self.registry.call(task, "list_windows", form)
				if not worked:
					return True, ""
				found = skillchain.verdict(link, step.result, task.slots, dict(data, windows=listed), step.changed)
				if found[0]:
					break
			return found
		return skillchain.verdict(link, step.result, task.slots, data, step.changed)

	def _slotAsker(self, llm, task, link, step, params):
		"""ask(name, kind) for a value plain code could not read from a link's result: one small form for the model,
		whose answer skillchain.checkedSlot then checks. None for the very smallest models, which are not asked."""
		try:
			entry = self.runtime.entry(self.lead) or {}
		except Exception:
			entry = {}
		if entry.get("suggest") is False or getattr(params, "oneByOne", False):
			return None

		def ask(name, kind):
			try:
				return llm.json(self.lead, skillchain.SLOT_SYSTEM, skillchain.slotQuestion(name, kind, link, step.result),
					skillchain.SLOT_SCHEMA, maxTokens=skillchain.SLOT_TOKENS).get("value")
			except (LLMError, AttributeError):
				return None
		return ask

	def _otherWay(self, task, link, step, index, recipe=None):
		"""A link that failed or found nothing is followed by its other way (recipe; its own fallback where None), as a
		link of its own in its place: with the link's slots, what it reads and writes, and a check that it found
		something, so that the links after it read what the other way found. The steps of the link that were not run
		are left out."""
		chain = task.chain
		recipe = recipe or link.fallback
		other = link.copy()
		other.id, other.recipe, other.fallback, other.fromFallback = link.id + "-other", recipe, "", True
		other.title, other.number, other.role, other.ability = planner.label(recipe), link.number, "", ""
		other.verify = link.verify if link.verify and link.verify[0] == "found" else None
		other.rules, other.narrow, other.quiet = getattr(link, "rules", ()), getattr(link, "narrow", False), getattr(link, "quiet", False)
		skillchain.classify(other, self.registry)
		other.steps = skillchain.stepsFor(other, link.part, self.registry)
		chain.links.insert(chain.links.index(link) + 1, other)
		for old in link.steps:
			old.replaced = True
			if old is not step and old.status == taskModule.PENDING:
				old.status, old.result, old.settled = taskModule.SKIPPED, "Another way is tried for it.", True
		link.ended = "replaced"
		ways = getattr(task, "ways", None)
		if ways is None:
			ways = task.ways = {}
		tried = ways.setdefault(link.part, [link.recipe])
		if recipe not in tried:
			tried.append(recipe)
		task.steps[index + 1:index + 1] = other.steps
		task.emit(taskModule.TALK, (
			f"That did not answer it, so VisionClaw tries another way: {other.title}. What the first way said: {uncut(step.result)}"))
		debuglog.log("chain", f"Step {link.number} ({link.job()}) is followed by its other way: {other.job()}")

	def _linkOtherWay(self, llm, task, link, step):
		"""S1's other ways for a chain's link that failed (docs/PLAN-small-steps.md, S5; the owner, 2026-12-04): where the
		link is a recipe, is not repeated for a list, and plain code knows that everything was left as it was
		(tries.after, tries.asItWas), another job its words point to and not tried for it, up to tries.ways: chosen as
		for a step of a recipe (_otherChoice). A link that only looks is given only a way that only looks: the steps
		said before the chain began named nothing that changes. Returns the job, or None; then the user is asked, as
		before, with the ways tried named. A fault here is no fault of the request."""
		if not link.recipe or link.toolName() or link.each or getattr(step, "refused", False):
			return None
		try:
			tool = self.registry.get(step.tool)
			nextOne = tries.after(step.result)
			if tool is None or nextOne is None or (nextOne == tries.AGAIN and not getattr(step, "retried", False)):
				return None
			if not tries.asItWas(step.result, getattr(step, "data", None), tool.looks and not tool.changes,
					getattr(step, "changesBefore", None), self._changesMade()):
				return None
			ways = getattr(task, "ways", None)
			if ways is None:
				ways = task.ways = {}
			tried = ways.setdefault(link.part, [link.recipe])
			if link.recipe not in tried:
				tried.append(link.recipe)
			chosen = None
			if len(tried) < tries.ways(self._usual()):
				options = [name for name in tries.candidates(planner.hint(link.part), tried, planner.hinted(link.part),
					list(planner.available(self.registry))) if name not in skillchain._OWN_BUGS]
				if link.looks:
					options = [name for name in options if planner.onlyLooks(name, self.registry)]
				chosen = self._otherChoice(llm, task, step, options, tried) if options else None
		except (taskModule.Cancelled, ModelMissing, EngineError):
			raise
		except LLMError as e:
			debuglog.log("chain", f"Step {link.number}: another way could not be chosen: {e}")
			return None
		except Exception as e:
			if type(e).__name__ in ("Cancelled", "Declined"):
				raise
			debuglog.error("chain", "Another way for a link could not be chosen", e)
			return None
		if chosen is None:
			if len(tried) > 1:
				step.waysTried = [planner.label(name) for name in tried]
			return None
		debuglog.log("chain", f"Step {link.number} ({link.job()}) did not work ({step.result!r}); next: {chosen}.")
		return chosen

	def _linkFailed(self, task, link, step):
		"""A link that did not work and was passed over: the rest of it, and every link that needs what it finds, is
		left out, and the answer names it."""
		link.ended = "failed"
		# A link whose own check failed: the answer says what the check found, in plain code's words, instead of
		# only naming the step.
		if getattr(step, "checkFailed", ""):
			step.tell = f"This could not be confirmed: {link.title}. {step.checkFailed}"
		for other in link.steps:
			if other is not step and other.status == taskModule.PENDING:
				other.status, other.result, other.settled = taskModule.SKIPPED, "The step before it did not work.", True
		self._settleDependents(task, link, taskModule.SKIPPED, "What it depends on did not work.")

	def _keepChain(self, task, chain, request):
		"""After a chain: how it went is counted for the chain file it came from (claw/planning.py), and written on the
		scratchpad of where the user is, by plain code: that it went well, or which link failed and why; never a line
		about a step that changed something. This only helps: a fault is no fault."""
		try:
			went = planning.outcome(task)
			if went is None:
				return
			said = getattr(task, "said", "") or request
			if self.plans is not None and chain.slug:
				self.plans.keep(said, "chain:" + chain.slug, good=went)
			where = getattr(task, "where", "")
			if self.pads is None or not self._mayWrite() or not where or not chain.slug:
				return
			if went:
				self.pads.learn(where, f"For \"{uncut(said)}\", the chain {chain.name} went well.", scratchpad.BY_VISIONCLAW,
					f"\"{uncut(said)}\"")
				return
			for link in chain.links:
				failed = [step for step in link.steps if step.status in (taskModule.STEP_FAILED, taskModule.SKIPPED)
					and not getattr(step, "replaced", False) and step.result]
				if failed and link.looks:
					category = errors.sort(failed[0].result).category
					self.pads.learn(where, (
						f"For \"{uncut(said)}\", in the chain {chain.name} the step \"{link.title}\" did not work ({category})."),
						scratchpad.BY_VISIONCLAW, f"\"{uncut(said)}\"")
					break
		except Exception as e:
			debuglog.error("chain", "How the chain went could not be kept", e)

	def _helpWanted(self):
		"""What the user asked to be remembered about how much help an answer gives; a fault never ends the
		request, because this only helps."""
		if self.memories is None:
			return []
		try:
			return self.memories.helpWanted()
		except Exception as e:
			debuglog.error("memories", "The memories about answers could not be read", e)
			return []

	def _context(self, request, given=None):
		parts = []
		try:
			where = self.situation()
		except Exception:
			where = ""
		if where:
			parts.append(where)
		# Nothing that is remembered, written down or learned is recalled into a private place (claw/learnrules.py).
		recalls = self._mayRecall()
		if self.memories is not None and recalls:
			try:
				mine = self.memories.recall(request, self.program())
			except Exception as e:
				debuglog.error("memories", "The memories could not be read for the request", e)
				mine = []
			if mine:
				debuglog.log("memories", f"Given with the request: {mine}")
				parts.append("The user asked VisionClaw to remember:\n" + "\n".join(f"- {text}" for text in mine))
				self._toldRecall(request, memories=mine)
		if self.memory is not None and recalls:
			lessons = self.memory.search(request)
			if lessons:
				parts.append("Lessons from earlier tasks:\n" + "\n".join(f"- {text}" for text in lessons))
				self._toldRecall(request, lessons=lessons)
		# The open task scratchpad, and the few lines of the scratchpads that are about the request.
		if self.pads is not None:
			try:
				written = (self.pads.contextText(request, self._subject(), given) if self._learning()
					else self._taskContext())
			except Exception as e:
				debuglog.error("scratchpad", "The scratchpads could not be read for the request", e)
				written = ""
			if written:
				debuglog.log("scratchpad", f"Given with the request: {written!r}")
				parts.append(written)
				self._toldRecall(request, notes=given)
		# The program the user is making accessible window after window, where they are in one.
		try:
			mapped = self.programMap() or ""
		except Exception as e:
			debuglog.error("appaccess", "The program's map could not be read for the request", e)
			mapped = ""
		if mapped:
			debuglog.log("appaccess", f"Given with the request: {mapped!r}")
			parts.append(mapped)
		# What NVDA logged lately, for a question about what went wrong in NVDA.
		trouble = self._logTrouble(request)
		if trouble:
			debuglog.log("nvdalog", f"Given with the request: {trouble!r}")
			parts.append(trouble)
		return "\n".join(parts)

	def _toldRecall(self, request, memories=(), lessons=(), notes=()):
		"""What the model that chooses was given of what VisionClaw keeps is told to the recall facade: for the
		question what was used for an answer, and for the trust of a memory VisionClaw wrote from what the user did.
		Never a fault."""
		if self.recall is None:
			return
		try:
			found = []
			if memories:
				texts = set(memories)
				for entry in self.memories.all():
					if clip(entry.text(), 160) in texts:
						found.append((recallModule.MEMORY, entry.name if entry.observed else "", entry.text()))
			found += [(recallModule.LESSON, "", text) for text in lessons or ()]
			found += [(recallModule.PAD, "", note.text) for note in notes or () if getattr(note, "text", "")]
			self.recall.told(recallModule.CHOOSER, request, found)
		except Exception as e:
			debuglog.error("recall", "What was given with the request could not be noted", e)

	# --- A request carried on after it was stopped, and the task scratchpad's list ---

	def _keepStopped(self, task):
		"""A request stopped after its plan was made, with steps still to do, is kept in memory so that "carry on" goes
		on from the step where it stopped, as a cloud model goes on from its notes. Never written to the disk."""
		try:
			steps = list(getattr(task, "steps", None) or [])
			recipes = getattr(task, "recipes", None)
			left = [step for step in steps if step.tool != ANSWER and step.status != taskModule.STEP_DONE]
			if not steps or recipes is None or not left:
				return
			self.stopped = Stopped(task, self.clock())
			debuglog.log("task", f"Kept to be carried on: {task.request!r}, {len(steps) - len(left)} of {len(steps)} steps done.")
		except Exception as e:
			debuglog.error("task", "The stopped request could not be kept", e)

	def _carryOn(self, llm, task, request):
		"""For "carry on", "continue where you left off": the request that was stopped goes on from the first step that was
		not done; what the steps before found is used as it was, and the user is told so. True when this request was
		handled here. A request that was not stopped, or too long ago, is told so by plain code."""
		try:
			wanted = scratchpad.carryOn(request)
		except Exception:
			wanted = False
		if not wanted:
			return False
		stopped, self.stopped = self.stopped, None
		if stopped is None or self.clock() - stopped.when > scratchpad.STOPPED_SECONDS:
			self._plainAnswer(task, "No request was stopped in the last 30 minutes, so there is nothing to carry on with. "
				"Say what you want done.")
			return True
		chain = getattr(stopped, "chain", None)
		for step in stopped.steps:
			link = getattr(step, "link", None)
			# What a link of a chain was not done for, because of a no or of what it depends on, stays as it was said.
			kept = link is not None and getattr(step, "settled", False) and getattr(link, "ended", "")
			if step.tool == ANSWER or (step.status != taskModule.STEP_DONE and not kept):
				step.status, step.result = taskModule.PENDING, ""
				step.settled = False
		if chain is not None:
			# A link that had not ended begins again; the values the links before it passed on are kept.
			for link in chain.links:
				if not link.ended:
					link.begun = False
			chain.started, chain.waited = self.clock(), 0.0
		start = next(at for at, step in enumerate(stopped.steps)
			if step.tool == ANSWER or (step.status != taskModule.STEP_DONE and not getattr(step, "settled", False)))
		task.said = request
		task.request = stopped.request
		task.original = stopped.said
		task.steps, task.recipes, task.how = stopped.steps, stopped.recipes, stopped.how
		task.skills, task.facts, task.plans = stopped.skills, stopped.facts, (self.plans if self._mayRecall() else None)
		params = task.params = stopped.params
		task.chain = chain
		if chain is not None:
			self._beginChainJob(task, chain)
		if chain is not None and getattr(stopped, "slots", None) is not None:
			task.slots = stopped.slots
			task.sheet.slots = task.slots
		task.confirmAlwaysBase = task.confirmAlways = bool(getattr(stopped, "confirmAlways", False))
		self._sheetPlan(task, task.steps, task.recipes, stopped.request)
		count = len([step for step in task.steps if step.tool != ANSWER])
		if chain is not None:
			# A chain counts its links, as the user heard them counted, and the answer as the last step.
			link = getattr(task.steps[start], "link", None)
			count = len(chain.links) + 1
			start = (link.number if link is not None else count) - 1
		before = ("" if start == 0 else
			" What the steps before it found was found before you stopped it, and may be out of date.")
		task.emit(taskModule.TALK, f"Carrying on with \"{uncut(stopped.request)}\" from step {start + 1} of {count}.{before}")
		debuglog.log("task", f"Carried on: {stopped.request!r} from step {start + 1}.")
		task.setState(taskModule.WORKING, f"Carrying on from step {start + 1}.")
		if chain is not None:
			start = next(at for at, step in enumerate(task.steps)
				if step.tool == ANSWER or (step.status != taskModule.STEP_DONE and not getattr(step, "settled", False)))
		self._runSteps(llm, task, stopped.request, params, start=start)
		self._complete(llm, task, stopped.request, params, task.recipes, task.how)
		return True

	def _fromList(self, task, request):
		"""For "do the next one", "do step 3 on my scratchpad": the words of that thing on the open task scratchpad's list
		are the request, and the user is told so; it is checked off afterwards where it went well (_tickOff). Any other
		request comes back as it is; None when this one was answered at once (nothing on the list)."""
		if self.pads is None:
			return request
		try:
			wanted = scratchpad.doWish(request)
			if wanted is None:
				return request
			pad = self.pads.active()
			number, text = scratchpad.itemOf(pad, wanted["number"])
		except Exception as e:
			debuglog.error("scratchpad", "The task scratchpad's list could not be read", e)
			return request
		if number is None:
			self._plainAnswer(task, text)
			return None
		task.said = request
		task.request = text
		task.fromList = (pad.title, number, text)
		task.emit(taskModule.TALK, f"You said: \"{request}\". Number {number} on your scratchpad {pad.title} is: {text}")
		task.setState(taskModule.UNDERSTANDING, followups.taken(request, text))
		return text

	def _tickOff(self, task):
		"""After a thing of the list was carried out: checked off where the request went well, by plain code
		(planning.outcome), and the user is told what is next; else that it stays on the list. "" for other requests."""
		listed = getattr(task, "fromList", None)
		if not listed or self.pads is None:
			return ""
		title, number, text = listed
		try:
			went = planning.outcome(task)
			pad = self.pads.tick(title, number) if went else None
			return scratchpad.tickedText(pad, number, text, went)
		except Exception as e:
			debuglog.error("scratchpad", "The thing on the list could not be checked off", e)
			return ""

	@staticmethod
	def _fromPads(task):
		"""The sentence said after an answer the model worded from lines of the scratchpads alone, or "". Measured: the
		model said where such lines are from 0 times in 8, and before the answer when told to begin with it."""
		worded = getattr(task, "infoTools", None) or []
		if worded and all(name == "scratchpad_search" for name in worded):
			return "This was written down on a scratchpad before, and may be out of date."
		return ""

	def _plainAnswer(self, task, text):
		"""A request answered at once by plain code, with nothing done."""
		task.keepLast = True
		task.steps = [planner.answerStep()]
		task.steps[0].status, task.steps[0].result = taskModule.STEP_DONE, text
		# What the user said about how answers sound is seen here too ("shorter"): the one sentence about what was
		# learned comes after the answer.
		learnedSaid = self._curate(None, task)
		if learnedSaid:
			text = f"{text.rstrip()}\n{learnedSaid}" if text else learnedSaid
		task.answer = text
		task.emit(taskModule.ANSWER, text)
		task.setState(taskModule.DONE, "Finished.")

	# --- NVDA's own log, read while VisionClaw works (claw/nvdalog.py, docs/PLAN-nvda-log.md) ---

	def _logMark(self):
		"""A place at the end of NVDA's log before a step, or None where it is not read. Never a fault."""
		if self.nvdaLog is None:
			return None
		try:
			return self.nvdaLog.mark()
		except Exception as e:
			debuglog.error("nvdalog", "The end of NVDA's log could not be found", e)
			return None

	def _logged(self, task, step, worked, before):
		"""What NVDA wrote in its log while a step ran, for a step that failed or that changed something: its errors, a
		driver that fell back, a freeze, said by plain code (nvdalog.troubleText) with the add-on or part of NVDA they came
		from, and added to what the step reports, so that the user hears why, and a change is not said to have worked
		when NVDA logged that it did not. Nothing for a step that only looked and worked, or that reads NVDA's log itself.
		Never a fault."""
		if before is None or str(step.tool).startswith("nvda_log"):
			return
		try:
			tool = self.registry.get(step.tool)
			if worked and not getattr(tool, "changes", False):
				return
			said = nvdalog.troubleText(self.nvdaLog.since(before), *self._logAddons())
		except Exception as e:
			debuglog.error("nvdalog", "What NVDA logged during a step could not be read", e)
			return
		if not said:
			return
		debuglog.log("nvdalog", f"NVDA logged during step {step.tool}: {said}")
		step.result = f"{str(step.result or '').rstrip()} NVDA's log says, from while this was done: {said}".strip()
		task.emit(taskModule.DETAIL, f"NVDA's log says: {said}")

	def _logAddons(self):
		"""(modules, names) of the installed add-ons, so that a line of NVDA's log names the add-on it came from."""
		try:
			found = self.nvdaLog.addons()
			return found if found else (None, None)
		except Exception:
			return (None, None)

	def _skillLog(self, task, recipe=None, anyRecipe=None):
		"""The lines of NVDA's log that the chosen skills want for this step (recipe) or for the answer (anyRecipe): the kinds
		their SKILL.md names (log:), logged in the last minutes, at most skilllog.MAX_LINES (claw/skilllog.py). The log is
		read once a request. [] where it is not read or nothing fits. Never a fault."""
		if self.nvdaLog is None:
			return []
		try:
			kinds = skilllog.kindsFor(getattr(task, "skills", ()), skillsModule.applies, recipe, anyRecipe)
			if not kinds:
				return []
			entries = getattr(task, "logRecent", None)
			if entries is None:
				entries = task.logRecent = list(self.nvdaLog.recent() or [])
			found = skilllog.lines(entries, kinds, self.wallClock(), *self._logAddons())
		except Exception as e:
			debuglog.error("nvdalog", "NVDA's log could not be read for the skills", e)
			return []
		if found:
			debuglog.log("nvdalog", f"Given with the skills ({', '.join(kinds)}): {found}")
		return found

	def _logTrouble(self, request):
		"""For a request that asks why something in NVDA went wrong (nvdalog.asksTrouble): the errors, driver fallbacks
		and freezes NVDA logged in the last minutes, in plain sentences, for the model that chooses; "" otherwise."""
		if self.nvdaLog is None:
			return ""
		try:
			if not nvdalog.asksTrouble(request):
				return ""
			said = nvdalog.troubleText(self.nvdaLog.recent(), *self._logAddons())
		except Exception as e:
			debuglog.error("nvdalog", "NVDA's recent trouble could not be read for the request", e)
			return ""
		return f"From NVDA's log, of the last minutes: {said}" if said else ""

	def _taskContext(self):
		"""The open task scratchpad alone, where the models do not learn on the fly: the user started it themselves."""
		pad = self.pads.active()
		if pad is None:
			return ""
		number, text = pad.nextItem()
		return f"The user is working on a task with a scratchpad: \"{pad.title}\"." + (f" Next on it: {text}." if text else "")

	def _learning(self):
		"""Whether the lasting scratchpads are used for this request: the user's setting, and never in a private
		place, where nothing is written and nothing written elsewhere is recalled."""
		try:
			return bool(self.learning()) and self._mayRecall()
		except Exception:
			return False

	def _mayWrite(self):
		"""Whether lines may be written on the lasting scratchpads by themselves now: as _learning, and not while the
		user turned learning by itself off."""
		return self._learning() and self._mayLearn()

	def _subject(self):
		"""The program or website the user is in, whose learning scratchpad is used; "" when it cannot be told."""
		try:
			return " ".join(str(self.subject() or "").split())
		except Exception:
			return ""

	def _runSteps(self, llm, task, request, params, start=0, stop=None):
		"""Run the steps from start, up to the answer or up to stop."""
		replans = params.replans if stop is None else 0
		index = start
		while index < len(task.steps):
			if stop is not None and index >= stop:
				break
			task.check()
			steps = task.steps
			step = steps[index]
			if step.tool == ANSWER:
				break  # always last; written by _answer
			# A step of another way that was run already (_tryOther) is not run again, whatever came of it.
			if getattr(step, "tryingStep", False) and step.status != taskModule.PENDING:
				index += 1
				continue
			# A step of a chain's link (claw/skillchain.py) whose link was settled without it: left out by a guard, a
			# no, a condition, or because what it depends on was not done.
			link = getattr(step, "link", None)
			if link is not None and getattr(step, "settled", False):
				index += 1
				continue
			# A step that depends on a check is done only if the check said so; if the check itself did not work,
			# nobody knows, and the step is left out as one that could not be done.
			gate = step.onlyIf
			if gate is not None and gate.status != taskModule.STEP_DONE:
				step.status, step.result = taskModule.SKIPPED, "What it depends on could not be checked."
				index += 1
				continue
			if gate is not None and not gate.holds:
				step.status, step.result = taskModule.NOT_NEEDED, "What it depends on did not hold."
				index += 1
				continue
			# A step whose groundwork failed cannot work either: clicking needs the list of items.
			needs = self.registry.get(step.tool).before
			if needs and any(
					s.tool == needs and s.part == step.part and s.status in (taskModule.STEP_FAILED, taskModule.SKIPPED)
					for s in steps[:index]):
				step.status, step.result = taskModule.SKIPPED, "The step before it did not work."
				index += 1
				continue
			# The first step of a chain's link: its guards, what it is handed, its place and its skills (_beforeLink).
			if link is not None and stop is None and step is link.steps[0] and not link.begun:
				if not self._beforeLink(llm, task, request, link, params):
					continue
				steps = task.steps
				step = steps[index]
			task.current = index
			# What the chosen skills say about this kind of step, for the models that work on it. A link of a chain has
			# skills of its own, chosen by its own words, in its own small share.
			step.guide = (skillsModule.guide(getattr(task, "skills", ()), step.recipe) if link is None
				else self._linkGuide(link))
			# What the chosen skills want from NVDA's log, where NVDA logged it in the last minutes (claw/skilllog.py).
			logLines = self._skillLog(task, recipe=step.recipe)
			if logLines:
				step.guide = "\n".join(([step.guide] if step.guide else []) + logLines)
			if link is None:
				task.emit(taskModule.STEP, f"Step {index + 1} of {len(steps)}: {step.title}.")
			else:
				self._linkEvent(task, link, step)
			logged = self._logMark()
			step.changesBefore = self._changesMade()
			worked = agent.runStep(llm, task, self.registry, request, steps, index, params, self.lead, self.other)
			self._logged(task, step, worked, logged)
			if worked and step.tool == universal.TOOL and getattr(step, "data", {}).get("nothing") and stop is None:
				# The window in front offered nothing for it, and nothing was done or asked: planned ahead instead.
				index = self._planInstead(llm, task, step, index, params)
				continue
			if link is not None and stop is None:
				# The link's check, its other way, and what it hands on (claw/skillchain.py), all by plain code.
				after = self._afterStep(llm, task, request, link, step, index, params, worked)
				if after == _AGAIN:
					step.status = taskModule.PENDING
					continue
				if after == _NEXT:
					self._sheetWrite(task)
					index += 1
					continue
				worked = bool(after)
			if not worked and self._hasOtherWay(task, step):
				# A way that only looks failed and another way that only looks is kept for this part (consensus._bothLook):
				# that one is tried (_nextWays), and the user is not asked what to do.
				task.emit(taskModule.DETAIL, f"That way did not work: {uncut(step.result)}")
				index += 1
				continue
			if not worked and getattr(task, "tryingOther", False):
				# A step of another way (_tryOther) that did not work: the way that tries other ways decides what comes
				# next, and the user is asked, if at all, only once, there.
				index += 1
				continue
			if not worked and link is None:
				# Before the user is asked: the same again after a short wait, or another way, each checked as every step
				# is, where plain code knows that everything was left as it was (claw/tries.py; the owner, 2026-12-04).
				way = self._tryOther(llm, task, request, params, index)
				if way == tries.AGAIN:
					step.status = taskModule.PENDING
					continue
				if way:
					index = way
					continue
			if not worked:
				choice = self._onFailure(task, step)
				if choice == RETRY:
					step.status = taskModule.PENDING
					continue
				if choice == STOP:
					raise taskModule.Cancelled()
				step.status = taskModule.SKIPPED
				if link is not None:
					self._linkFailed(task, link, step)
			if worked and step.test is not None:
				step.holds = bool(step.test(step.result))
				task.emit(taskModule.DETAIL, "That holds, so what depends on it is done." if step.holds
					else "That does not hold, so what depends on it is left out.")
			if worked:
				self._noteDown(llm, task, request, index, params)
			self._sheetWrite(task)
			# After finding something out, the rest of a plan the model wrote itself may no longer fit.
			remaining = [s for s in steps[index + 1:] if s.tool != ANSWER]
			if (worked and replans and remaining and self.registry.get(step.tool).looks
					and all(s.recipe is None for s in remaining)):
				replans -= 1
				self._rethink(llm, task, request, index, params)
			index += 1

	def _noteDown(self, llm, task, request, index, params):
		"""After a step that found out something long, the model writes down on the request's scratchpad the one fact
		the steps after it need, and plain code keeps it only where it stands in what was found (scratchpad.checkedNote).
		Only where a later step is given this result, where the user lets the models write down (the setting
		"scratchpads"), and for a model that is not one of the very smallest. This only helps: a fault is no fault."""
		steps = task.steps
		step = steps[index]
		try:
			tool = self.registry.get(step.tool)
			if (not self._mayWrite() or not tool.looks or params.oneByOne
					or len(str(step.result or "")) <= readingModule.amount(readingModule.STEP)):
				return
			later = next((j for j in range(index + 1, len(steps))
				if steps[j].tool != ANSWER and index in worksheet.relevant(steps, j)), None)
			if later is None:
				return
			entry = self.runtime.entry(self.lead) or {}
			if entry.get("suggest") is False:
				return
			question = scratchpad.keepQuestion(step.part or request, step.title, steps[later].title, step.result)
			wrote = llm.json(self.lead, scratchpad.KEEP_SYSTEM, question, scratchpad.KEEP_SCHEMA,
				maxTokens=scratchpad.KEEP_TOKENS).get("note")
		except (LLMError, AttributeError, KeyError, TypeError):
			return
		except taskModule.Cancelled:
			raise
		except Exception as e:
			debuglog.error("scratchpad", "The model's note could not be written down", e)
			return
		kept = scratchpad.checkedNote(wrote, step.result)
		debuglog.log("scratchpad", f"The model wrote down {wrote!r} from step {index + 1}; plain code "
			+ ("keeps it." if kept else "does not keep it."))
		if not kept:
			return
		note = scratchpad.Note(kept, scratchpad.BY_MODEL, getattr(task, "where", ""), f"step {index + 1}, {step.title}")
		try:
			task.sheet.note(index, note)
		except Exception as e:
			debuglog.error("scratchpad", "The note could not be put on the work sheet", e)
		task.written = getattr(task, "written", []) + [note]
		task.emit(taskModule.DETAIL, f"Written on the scratchpad: {kept}")

	def _keepOnPads(self, task):
		"""After a request: while a task scratchpad is open, what was done is written into it; and where the user lets
		the models learn on the fly, what they wrote down, and a way of looking that answered after another found
		nothing, are kept on the learning scratchpad of the program or website. Plain code writes all of it, and a fault
		here is no fault."""
		if self.pads is None or getattr(task, "keepLast", False):
			return
		try:
			# A thing of the list that was carried out is recorded in its own words, not as "do the next one".
			listed = getattr(task, "fromList", None)
			said = listed[2] if listed else (getattr(task, "original", "") or task.request)
			finished = task.state in (taskModule.DONE, taskModule.FAILED)
			# In a private place nothing is written down, also not on the task scratchpad the user started.
			if self.pads.active() is not None and finished and self._mayRecall():
				answer = " ".join(str(getattr(task, "plainAnswer", "") or task.answer or "").split())
				outcome = answer if task.state == taskModule.DONE else "it did not work."
				self.pads.record(said, outcome or "done.", getattr(task, "where", ""))
			# A request made in the VisionClaw chat is kept only on the task scratchpad the user started: nothing is written
			# on the learning scratchpads, and nothing is counted on their lines (docs/PLAN-chatbot.md, 4.7).
			if not self._learning() or getattr(task, "fromChat", False):
				return
			went = planning.outcome(task) if finished else None
			writes = self._mayWrite()
			# How the request went is counted on every lasting line it was given, to the model that chose and to its
			# steps: lines that help come first next time, and lines that do not are set aside (Pads.judge).
			sheet = getattr(task, "sheet", None)
			given = list(getattr(task, "givenNotes", None) or []) + list(getattr(sheet, "given", None) or [])
			if given and went is not None:
				aside = self.pads.judge(given, went)
				debuglog.log("scratchpad", f"The request went {'well' if went else 'not well'}; counted on {len(given)} lines given"
					+ (f"; set aside: {[note.text for note in aside]}" if aside else "."))
			where = getattr(task, "where", "")
			if not where or not writes:
				return
			# What a look found in someone's messages, e-mails or documents is never kept: names and structure are
			# fine, content is not (learnrules.contentPlace).
			content = self.curator is not None and learnrules.contentPlace(self.curator.now)
			for note in ([] if content else getattr(task, "written", [])):
				# Put on the list of what was written by itself only where the scratchpad's file holds it (Pads.learn).
				if self.pads.learn(where, note.text, scratchpad.BY_MODEL, f"\"{uncut(said)}\"") is not None:
					self._notedDown(learnedModule.PAD, note.text, where, said)
			# A task that was worked out (claw/universal.py): the things that led there, in order, as one line by plain
			# code, so that the next time the way is known; and where the general way broke, what brought up nothing.
			# Never the text that was typed.
			for step in task.steps:
				facts = getattr(step, "data", None) or {}
				if not facts.get("universal") or step.status != taskModule.STEP_DONE:
					continue
				lines = []
				if facts.get("route") and went is True:
					lines.append(facts["route"])
				broke = facts.get("broke")
				if broke and broke.get("ways"):
					lines.append(f"Pressing {broke['thing']} here brought up nothing, by " + ", ".join(broke["ways"]) + ".")
				for line in lines:
					if self.pads.learn(where, line, scratchpad.BY_VISIONCLAW, f"\"{uncut(said)}\"") is not None:
						self._notedDown(learnedModule.PAD, line, where, said)
			tried = getattr(task, "tried", [])
			# What did not work is written down too, as cloud models keep their failed attempts in view: a way of looking
			# that found nothing here, where no next way answered, so that the model that chooses is told it next time.
			if went is False and not tried and task.state == taskModule.DONE:
				for step in task.steps:
					if (step.recipe and step.tool != ANSWER and step.status == taskModule.STEP_DONE
							and not getattr(step, "replaced", False) and self.registry.get(step.tool).looks
							and not str(step.recipe).startswith(skillchain.TOOL)
							and planning.unanswered(step.result)):
						line = f"For \"{uncut(step.part or said)}\", {planner.label(step.recipe)} found nothing here."
						if self.pads.learn(where, line, scratchpad.BY_VISIONCLAW, f"\"{uncut(said)}\"") is not None:
							self._notedDown(learnedModule.PAD, line, where, said)
			for part, first, way in tried:
				if first and way and task.state == taskModule.DONE:
					line = f"For \"{uncut(part)}\", {planner.label(first)} found nothing here, and {planner.label(way)} answered it."
					if self.pads.learn(where, line, scratchpad.BY_VISIONCLAW, f"\"{uncut(said)}\"") is not None:
						self._notedDown(learnedModule.PAD, line, where, said)
		except Exception as e:
			debuglog.error("scratchpad", "What was done could not be written on the scratchpads", e)

	def _notedDown(self, kind, text, where, said):
		"""A line that was written silently is put on the list of what VisionClaw wrote by itself, for the inbox."""
		if self.curator is not None:
			self.curator.noted(kind, text, "scratchpad " + str(where), str(where), [said], str(where))

	def _nextWays(self, llm, task, request, params):
		"""For a part whose way of looking found nothing ("I cannot see the system tray in this image"), the next way
		that only looks, by plain rules (planning.nextWay), at most planning.MAX_NEXT for one part. The user is told,
		and what the way before found is said only when the next way did not work. A fault here never ends the
		request: what was found stays."""
		try:
			available = planner.available(self.registry)
		except Exception as e:
			debuglog.error("planning", "The next way could not be looked for", e)
			return
		task.tried = getattr(task, "tried", [])
		index = 0
		while index < len(task.steps):
			task.check()
			step = task.steps[index]
			if step.tool == ANSWER:
				break
			after = task.steps[index + 1] if index + 1 < len(task.steps) else None
			lastOfPart = after is None or after.tool == ANSWER or after.part != step.part
			# The other way kept for this part (consensus._bothLook) is tried where this one failed or found nothing.
			other = self._hasOtherWay(task, step) and (step.status in (taskModule.STEP_FAILED, taskModule.SKIPPED)
				or planning.unanswered(step.result) or str(step.result or "").startswith(lookup.NOTHING))
			if (not lastOfPart or getattr(step, "replaced", False)
					or not other and (step.status != taskModule.STEP_DONE or not planning.unanswered(step.result))):
				index += 1
				continue
			try:
				tool = self.registry.get(step.tool)
				ofPart = [s for s in task.steps if s.part == step.part and s.tool != ANSWER]
				tried = list(dict.fromkeys(s.recipe for s in ofPart if s.recipe))
				way = None
				if other and step.otherWay in available and step.otherWay not in tried:
					way = step.otherWay
				elif not tool.changes and tool.looks and len(tried) <= planning.MAX_NEXT and step.status == taskModule.STEP_DONE:
					way = planning.nextWay(step.part, tried, available)
			except Exception as e:
				debuglog.error("planning", "The next way could not be chosen", e)
				way = None
			if way is None:
				index += 1
				continue
			said = planning.nextWayText(way, planner.label)
			debuglog.log("planning", f"{step.part!r}: {tried} found nothing ({step.result!r}); next: {way}.")
			task.emit(taskModule.TALK, f"{said} What was found before: {uncut(step.result)}")
			new = planner.recipeSteps(way, step.part, self.registry)
			new[0].lead = said
			for old in ofPart:
				old.replaced = True
			task.steps[index + 1:index + 1] = new
			self._runSteps(llm, task, request, params, start=index + 1, stop=index + 1 + len(new))
			if all(s.status == taskModule.STEP_DONE for s in new):
				task.tried.append((step.part, tried[0] if tried else None, way))
			else:
				# The next way did not work at all: what the way before found is said, as it was.
				task.emit(taskModule.TALK, "The other way did not work either.")
				for s in new:
					s.replaced = True
				for old in ofPart:
					old.replaced = False
			index += 1

	def _changesMade(self):
		try:
			return self.changesMade()
		except Exception:
			return None

	def _worksOut(self):
		"""Whether a part no job fits is worked out step by step for this request: the add-on gave a level, and it is
		not off."""
		try:
			return self.workLevel is not None and self.workLevel() != universal.OFF
		except Exception:
			return False

	def _planInstead(self, llm, task, step, index, params):
		"""A part that was to be worked out (claw/universal.py), where the window in front offered nothing for it:
		it is planned ahead as such a part always was (consensus._onFreePlan), and its steps come right after.
		Nothing was done or asked before. Returns the index to go on from."""
		step.status, step.replaced = taskModule.SKIPPED, True
		# The loop's own sentence says why: the window offered nothing, or the user said that was not the way.
		step.result = f"{str(step.result or '').strip()} So it is planned ahead instead.".strip()
		task.emit(taskModule.DETAIL, step.result)
		recipes = getattr(task, "recipes", None)
		if recipes and universal.TOOL in recipes:
			# What follows from a plan a model wrote itself (the check of the result) holds for this part again.
			recipes[recipes.index(universal.TOOL)] = planner.OTHER
		new, _how = consensus._onFreePlan(
			llm, task, step.part, getattr(task, "context", ""), self.registry, params, self._asking(task), self.lead, self.other)
		for one in new:
			one.onlyIf = step.onlyIf
		task.steps[index + 1:index + 1] = new
		task.emit(taskModule.TALK, "The steps now:\n" + planner.planText(task.steps))
		return index + 1

	def _usual(self):
		"""How long one question to the model that chooses takes here, in seconds (claw/pace.py), or None."""
		try:
			return self.runtime.pace.typical(self.runtime.paceKey(self.lead))
		except Exception:
			return None

	def _tryOther(self, llm, task, request, params, index):
		"""After a step of a recipe failed and its own tries are spent: the same again after a short wait (tries.AGAIN),
		or other ways for its part, one after another, each run and read back as every step is, until one works or
		tries.ways allows no more. Only where plain code knows that everything was left as it was (tries.asItWas), and
		never after a stop, a no, a fault or a refusal (tries.after). Returns tries.AGAIN, the index after the way that
		worked, or None: then the user is asked, as before, and told which ways were tried. A fault here is no fault of
		the request: the user is asked."""
		step = task.steps[index]
		if not step.recipe or getattr(step, "refused", False):
			return None
		ways = getattr(task, "ways", None)
		if ways is None:
			ways = task.ways = {}
		tried = ways.setdefault(step.part, [step.recipe])
		allowed = tries.ways(self._usual())
		failed = step
		while True:
			task.check()
			try:
				tool = self.registry.get(failed.tool)
				nextOne = tries.after(failed.result)
				leftAsItWas = tries.asItWas(failed.result, getattr(failed, "data", None), tool.looks and not tool.changes,
					getattr(failed, "changesBefore", None), self._changesMade())
				if nextOne is None or not leftAsItWas or len(tried) >= allowed:
					debuglog.log("tries", (
						f"{step.part!r}: {failed.tool} did not work ({failed.result!r}); no other way: next "
						f"{nextOne}, left as it was {leftAsItWas}, ways {tried} of {allowed}."))
					break
				if nextOne == tries.AGAIN and failed is step and not getattr(step, "again", False):
					step.again = True
					tried.append(step.recipe)
					task.emit(taskModule.TALK, (
						f"That did not work: {uncut(step.result)} It may pass by itself, so VisionClaw waits a moment and "
						"tries the same again."))
					if not errors.pause(task.cancel, tries.AGAIN_WAIT):
						task.check()
					return tries.AGAIN
				options = tries.candidates(planner.hint(step.part), tried, planner.hinted(step.part), list(
					planner.available(self.registry)))
				chosen = self._otherChoice(llm, task, step, options, tried) if options else None
			except (taskModule.Cancelled, ModelMissing, EngineError):
				raise
			except LLMError as e:
				debuglog.log("tries", f"{step.part!r}: the other way could not be chosen: {e}")
				break
			except Exception as e:
				if type(e).__name__ in ("Cancelled", "Declined"):
					raise
				debuglog.error("tries", "Another way could not be chosen", e)
				break
			if chosen is None:
				break
			tried.append(chosen)
			task.emit(taskModule.TALK, (
				f"That way did not work: {uncut(failed.result)} VisionClaw tries another way: {planner.label(chosen)}."))
			debuglog.log("tries", f"{step.part!r}: {failed.tool} did not work ({failed.result!r}); next: {chosen}.")
			new = planner.recipeSteps(chosen, step.part, self.registry)
			# Right after the step, and after the other ways already tried for it.
			at = index + 1
			while at < len(task.steps) and getattr(task.steps[at], "tryingStep", False):
				at += 1
			for one in new:
				one.tryingStep = True
			task.steps[at:at] = new
			task.tryingOther = True
			try:
				self._runSteps(llm, task, request, params, start=at, stop=at + len(new))
			finally:
				task.tryingOther = False
			if all(one.status == taskModule.STEP_DONE for one in new):
				step.replaced = True
				# The steps of the way that did not work, after the one that failed, are not run.
				for one in task.steps[at + len(new):]:
					if one.part == step.part and one.recipe == step.recipe and one.tool != ANSWER:
						one.status, one.result, one.replaced = taskModule.SKIPPED, "Another way did it.", True
				task.tried = getattr(task, "tried", [])
				task.tried.append((step.part, tried[0], chosen))
				task.emit(taskModule.DETAIL, "That way worked.")
				return at + len(new)
			for one in new:
				one.replaced = True
			failed = next((one for one in new if one.status == taskModule.STEP_FAILED), new[-1])
			if failed.status != taskModule.STEP_FAILED:
				break
		step.waysTried = [planner.label(name) for name in tried]
		return None

	def _otherChoice(self, llm, task, step, options, tried):
		"""Which other way to try for a part, among the jobs its words point to and that were not tried: one of the very
		smallest models is not asked, and plain code takes the first; where the way that failed only looks, plain code
		takes the first of them that only looks too, for every model (measured on 2026-12-04 on tests/eval/answers-tries
		and answers-tries-held: asked, the model said that none fits where that way had the answer); any other model
		chooses in one small form, where it may say that none fits. No example, and what did not work is said in general
		words."""
		if self._smallLead():
			return options[0]
		if planner.onlyLooks(step.recipe, self.registry):
			looking = [name for name in options if planner.onlyLooks(name, self.registry)]
			if looking:
				return looking[0]
		note = "These ways were tried for it and did not work: " + "; ".join(planner.label(name) for name in tried) + "."
		chosen = planner._choose(llm, self.lead, step.part, "", planner.available(self.registry), options,
			planner.OTHER, note)
		return chosen if chosen in options else None

	def _hasOtherWay(self, task, step):
		"""Whether another way that only looks is kept for a step's part, and the step itself only looks."""
		way = getattr(step, "otherWay", None)
		if not way or way == step.recipe:
			return False
		try:
			tool = self.registry.get(step.tool)
		except KeyError:
			return False
		return tool.looks and not tool.changes and planner.onlyLooks(way, self.registry)

	def _onFailure(self, task, step):
		# A step that one of VisionClaw's own rules refuses is the same on every try (errors.py, "refused"): the user is
		# not asked to skip it, try it again or stop, and the answer says why (_answer). Found inside NVDA on 2026-11-24:
		# a native helper asked for in NVDA's own Settings window was refused, and the user was asked all three.
		# "VisionClaw cannot ..." is left to the user: it can say a thing that may work on another try.
		if errors.sort(step.result).category == "refused" and "visionclaw cannot" not in str(step.result).lower():
			step.refused = True
			task.emit(taskModule.DETAIL, "That is refused by one of VisionClaw's own rules, so it is not tried again.")
			return SKIP
		task.setState(taskModule.WAITING, f"A step did not work: {step.title}. Waiting for your choice.")
		ways = tries.triedText(getattr(step, "waysTried", ()))
		question = (
			f"This step did not work: {step.title}. The problem: {uncut(step.result)} "
			+ (f"{ways} " if ways else "") + "What should VisionClaw do?"
		)
		choice = self._asking(task)(question, ["Skip this step and go on", "Try this step again", "Stop the task"])
		task.check()
		task.setState(taskModule.WORKING, "Going on.")
		return STOP if choice is None else choice

	def _rethink(self, llm, task, request, index, params):
		steps = task.steps
		remaining = steps[index + 1:]
		try:
			changed = planner.rethink(
				llm, self.lead, request, agent.resultsText(steps, index + 1), remaining, self.registry, params)
			if changed is None or planner.planText(changed) == planner.planText(remaining):
				return
			# A changed plan needs the other model's agreement too; without it the agreed plan stays.
			agrees, problem = consensus.review(llm, self.other, request, steps[:index + 1] + changed, self.registry, params)
		except LLMError:
			return
		if not agrees and params.oneModel:
			task.emit(taskModule.TALK, (
				"The model wanted to change the rest of the plan, but on checking the change it found a problem: "
				f"{problem} Keeping the plan."
			))
			return
		if not agrees:
			task.emit(taskModule.TALK, (
				f"The {policy.ROLE_NAMES[self.lead]} wanted to change the rest of the plan, but the "
				f"{policy.ROLE_NAMES[self.other]} did not agree: {problem} Keeping the agreed plan."
			))
			return
		task.steps = steps[:index + 1] + changed
		task.emit(taskModule.TALK, (
			"The model changed the rest of the plan:\n" if params.oneModel
			else "Both models agreed to change the rest of the plan:\n") + planner.planText(task.steps))
		task.emit(taskModule.STATE, f"The plan changed after looking. Now {len(task.steps)} steps.")

	@staticmethod
	def _sheetWrite(task):
		sheet = getattr(task, "sheet", None)
		if sheet is not None:
			sheet.steps = task.steps
			sheet.write()

	@staticmethod
	def _work(task):
		return [s for s in task.steps if s.tool != ANSWER]

	def _allFailed(self, task):
		work = self._work(task)
		return bool(work) and not any(s.status == taskModule.STEP_DONE for s in work)

	def _outcome(self, task):
		"""What really happened, taken from the steps:
		(sentences for the user as they are, information a model must put in words, what could not be done)."""
		told, info, failed = [], [], []
		task.infoTools = []
		# A way of looking that found nothing and was followed by another way is not said (_nextWays).
		work = [step for step in self._work(task) if not getattr(step, "replaced", False)]
		def declinedAfter(at):
			"""Whether the user said no to every step after this one in its part: what this one found or learned is then said,
			as nothing after it says anything (found inside NVDA on 2026-11-25: "Do not make them" to a whole program's
			fixes, and the answer dropped what VisionClaw had learned of the window)."""
			later = [step for step in work[at + 1:] if step.part == work[at].part]
			return bool(later) and all(errors.isNo(step.result) for step in later)

		for i, step in enumerate(work):
			lastOfPart = (i + 1 == len(work) or work[i + 1].part != step.part
				or getattr(work[i + 1], "link", None) is not getattr(step, "link", None))
			if getattr(step, "tell", ""):
				# What a link of a chain was not done for, said by plain code as it is: a guard, a missing value.
				if step.tell not in told:
					told.append(step.tell)
				continue
			if getattr(step, "settled", False) and step.status == taskModule.SKIPPED and not step.result:
				continue
			if getattr(step, "quiet", False) and step.status == taskModule.STEP_DONE:
				if getattr(step, "then", ""):
					told.append(step.then)
				continue  # a link that only hands something on
			if step.status in (taskModule.STEP_FAILED, taskModule.SKIPPED):
				what = step.part or step.title
				link = getattr(step, "link", None)
				if link is not None and getattr(link, "narrow", False):
					what = link.title
				why = uncut(step.result) if step.result else ""
				if getattr(step, "refused", False) and why:
					# Why one of VisionClaw's own rules refused it: the user was not asked about it, so it is said here, and
					# only here: "This could not be done" after it would say the same again (found inside NVDA on 2026-11-24).
					if why not in told:
						told.append(why)
					continue
				# The step's own sentence is not repeated here: the user heard it in the question about the step, and a tool's
				# error may be written for the model ("copy an id exactly"). A step whose sentence is an answer returns it
				# instead of failing (windowlearntools.readMenu, found inside NVDA on 2026-11-25).
				if what not in failed:
					failed.append(what)
				continue
			if step.status == taskModule.NOT_NEEDED:
				# Said once for each thing that was left out, right after what the check found.
				link = getattr(step, "link", None)
				what = link.title if link is not None and getattr(link, "narrow", False) else (step.part or step.title)
				note = f"So this was not done: {uncut(what)}."
				if note not in told:
					told.append(note)
				continue
			if step.status != taskModule.STEP_DONE:
				continue
			if getattr(step, "lead", ""):
				told.append(step.lead)
			if step.test is not None:
				# A check's answer is told in plain code's own words, whatever its tool usually does with a result.
				told.append(step.said(step.result, step.holds) if step.said else step.result)
				continue
			tool = self.registry.get(step.tool)
			if tool.tell == SUMMARIZE and lastOfPart and lookup.isNothing(step.result):
				# Nothing that was looked up is about the question: plain code says so, as it is. A model
				# that is handed nothing makes something up.
				told.append(step.result)
			elif tool.tell == SUMMARIZE and lastOfPart and (getattr(step, "data", None) or {}).get("wholeAnswer"):
				# Plain code has the whole answer in a sentence already: no model puts it into other words.
				if step.result not in told:
					told.append(step.result)
			elif tool.tell == VERBATIM and (tool.changes or lastOfPart or declinedAfter(i)):
				# Two parts answered by the same look are said once: "how big is the model, and is it loaded".
				if tool.changes or step.result not in told:
					told.append(AsWritten(step.result) if (getattr(step, "data", None) or {}).get("asWritten") else step.result)
			elif tool.tell == SUMMARIZE and lastOfPart:
				info.append((step.part or task.request, step.result))
				task.infoTools.append(step.tool)
			# A sentence a chain's link adds by plain code when it was done (claw/skillchain.py, says).
			if getattr(step, "then", "") and step.then not in told:
				told.append(step.then)
		return told, info, failed

	def _answer(self, llm, task, request, params, spoken=None, taken=None):
		"""Tell the user the result. What tools did is said in the tools' own words, so nothing is claimed that
		did not happen; only information that was looked up is put into words by a model.
		spoken: where the answer is said while the model writes it (_Spoken), or None; taken: what the request was taken
		as, said first. Only an answer a model writes is said that way: what plain code says is ready at once."""
		task.check()
		steps = task.steps
		last = len(steps) - 1
		task.current = last
		chain = getattr(task, "chain", None)
		if chain is not None:
			task.emit(taskModule.STEP, f"Step {len(chain.links) + 1} of {len(chain.links) + 1}: {steps[last].title}.")
		else:
			task.emit(taskModule.STEP, f"Step {last + 1} of {len(steps)}: {steps[last].title}.")
		told, info, failed = self._outcome(task)
		pieces = list(told)
		if not info or params.oneByOne:
			spoken = None
		if spoken is not None:
			if taken:
				spoken.say(taken)
			for piece in told:
				spoken.say(piece)
		if info and params.oneByOne:
			# A very small model is not asked to put what was found into its own words: it makes things up.
			pieces += [self._quoted(llm, part, result, tool) for (part, result), tool in zip(info, task.infoTools)]
		elif info:
			user = "\n\n".join(
				f"The user asked: \"{uncut(part)}\"\nInformation found:\n{clip(lookup.numbered(result), readingModule.amount(readingModule.FOUND))}"
				for part, result in info) + (
					"\n\nAnswer each of these questions, in order." if len(info) > 1 else "\n\nAnswer the user.")
			# A chain's own sentences on how its answer should sound go with the skills', in the same small share.
			chosen = list(getattr(task, "skills", ()) or ())
			if chain is not None and chain.instructions:
				chosen.append(chain)
			guide = skillsModule.guide(chosen, anyRecipe={s.recipe for s in self._work(task)})
			if guide:
				user += f"\n{guide}"
			# And what they want from NVDA's log: the answer's instructions then say how lines of the log are said.
			logLines = self._skillLog(task, anyRecipe={s.recipe for s in self._work(task)})
			if logLines:
				user += "\n" + "\n".join(logLines)
			# How much help the user said they want, kept among their memories, goes with every answer.
			wanted = self._helpWanted()
			if wanted:
				user += "\nThe user asked VisionClaw to remember this about answers:\n" + "\n".join(f"- {line}" for line in wanted)
			# What the answer may name keys from: the user's words and what was looked up (llm.keysNotFound).
			sources = [request, task.request] + [result for _part, result in info]
			# And whatever else the model was given to word the answer from: the skills' sentences, lines of NVDA's
			# log, and what the user asked VisionClaw to remember about answers.
			sources += [text for text in (guide, "\n".join(logLines or ()), "\n".join(wanted or ())) if text]
			if spoken is not None:
				spoken.sources = sources
			task.wording = True
			try:
				summary = llm.text(
					self.lead, prompts.speaking(_ANSWER_TASK, found=user), user, maxTokens=params.answerTokens,
					reasoning=params.reasoning, onText=spoken.feed if spoken is not None else None, exact=True)
			except LLMError:
				summary = ""
			finally:
				task.wording = False
			if spoken is not None:
				spoken.flush()
			# What plain code can correct in the model's words, it corrects: keys as NVDA writes them, and nothing of
			# the question the model was given.
			summary = unframed(nvdaKeys(" ".join((summary or "").split()), sources))
			# A key that nothing looked up names was made up: the answer is then given in the words that were found,
			# chosen by plain code, as for the very smallest models. A blind user would press it. The same holds for a
			# number or a name that nothing looked up has: it came from the model's own knowledge, and nobody can check
			# it against the screen. Where the answer is said while it is written, the sentence with it and every one
			# after it were not said (_Spoken).
			madeUpKeys = keysNotFound(summary, sources)
			madeUp = madeUpKeys or factsNotFound(summary, sources)
			if summary and madeUp:
				task.emit(taskModule.DETAIL, (
					f"The model's answer named {'a key' if madeUpKeys else 'a number or a name'} that nothing looked up has "
					f"({', '.join(madeUp)}), so the answer is given in the words that were found."))
				debuglog.log("answer", (
					f"Made-up {'key' if madeUpKeys else 'number or name'} in the model's answer: {', '.join(madeUp)}. "
					f"Answer was: {summary}"))
				found = [self._quoted(llm, part, result, tool) for (part, result), tool in zip(info, task.infoTools)]
				pieces += found
				if spoken is not None:
					for piece in found:
						spoken.say(piece)
			else:
				pieces.append(summary or " ".join(result for _part, result in info))
				if spoken is not None and not spoken.fromModel:
					# The model wrote nothing that could be said: what was found is said as it is, as in the whole answer.
					spoken.say(pieces[-1])
		if failed:
			# The user's words end in their own mark: "what's in the ship menu?" is not followed by a second one.
			pieces.append("This could not be done: " + "; ".join(uncut(f).rstrip(" .?!") for f in failed) + ".")
			if spoken is not None:
				spoken.say(pieces[-1])
		answer = ("\n" if any(isinstance(p, AsWritten) for p in pieces) else " ").join(plainSpeech(p) for p in pieces if p) or "Nothing was done."
		steps[last].status, steps[last].result = taskModule.STEP_DONE, answer
		return answer

	def _quoted(self, llm, part, result, toolName):
		"""An answer made of what was looked up, word for word: the line that mentions what was asked. Plain
		code finds the lines; where there are several, the model only chooses among them."""
		if toolName in shapes.AS_IS:
			return uncut(result)
		if toolName == lookup.TOOL:
			# Already ranked by plain code, the best first. A very small model is given nothing to choose; a
			# capable one says which of the few lines answers the question, knowing where the user is.
			picked = self._pick(llm, part, lookup.pickable(result))
			if picked is None:
				talked = self._talked(llm, part)
				if talked:
					return talked
				# The model read what was found and says none of it answers. That is said, with the nearest
				# thing marked as what it is, instead of being given as the answer.
				return f"{lookup.NO_ANSWER} {uncut(lookup.quoted(result))}"
			return uncut(lookup.quoted(result, picked))
		if toolName == "read_page" and pageview.asksGist(part):
			# "Summarize this page" asks for no line of the page but for all of it in short. A model that must not
			# put things into its own words gets the beginning of each part, word for word, from plain code.
			gist = pageview.gist(result)
			if gist:
				return gist
		lines, _asked = shapes.quote(part, result)
		if not lines:
			return shapes.notMentioned(part)
		chosen = 0
		if len(lines) > 1:
			numbered = "\n".join(f"{number}. {clip(line, 240)}" for number, line in enumerate(lines, 1))
			try:
				chosen = int(llm.json(
					self.lead, _PICK_SYSTEM,
					f"The user asked: \"{uncut(part)}\"\nLines found:\n{numbered}\nWhich line answers what the user asked? Give its number.",
					{"type": "object", "properties": {"line": {"type": "integer", "enum": list(range(1, len(lines) + 1))}},
						"required": ["line"]}, maxTokens=20).get("line") or 1) - 1
			except (LLMError, TypeError, ValueError):
				chosen = 0
		return uncut(lines[max(0, min(len(lines) - 1, chosen))])

	def _talked(self, llm, part):
		"""A question that names nothing of this computer, and that nothing found answers, is answered from what the model
		knows, and that is said (claw/talk.py); "" where that is not so or did not work."""
		try:
			if not talk.may(part) or talk.JOB not in planner.available(self.registry):
				return ""
			worked, said = self.registry.call(llm.task, talk.TOOL, {"asked": part})
			return str(said) if worked else ""
		except (taskModule.Cancelled, consensus.Declined):
			raise
		except Exception as e:
			debuglog.error("talk", "The model could not be asked for what it knows", e)
			return ""

	def _pick(self, llm, part, lines):
		"""The line that answers a question, chosen by a model that is not one of the very smallest, which
		also says when none does: then None. "" when there is nothing to choose or nobody to choose."""
		try:
			entry = self.runtime.entry(self.lead) or {}
		except Exception:
			entry = {}
		if not lines or entry.get("suggest") is False:
			return ""
		try:
			where = self.situation()
		except Exception:
			where = ""
		numbered = "\n".join(f"{number}. {clip(line, 300)}" for number, line in enumerate(lines, 1))
		user = f"The user asked: \"{uncut(part)}\"\n" + (f"Where the user is: {clip(where, 300)}\n" if where else "") + (
			f"Lines found:\n{numbered}\nWhich line answers what the user asked? Give its number, or 0 if none does.")
		try:
			chosen = int(llm.json(self.lead, _JUDGE_SYSTEM, user, {
				"type": "object", "properties": {"line": {"type": "integer", "enum": list(range(0, len(lines) + 1))}},
				"required": ["line"]}, maxTokens=20).get("line"))
		except (LLMError, TypeError, ValueError):
			return ""
		if chosen == 0:
			return None
		return lines[chosen - 1] if 1 <= chosen <= len(lines) else ""

	def _verify(self, llm, task, request, params, answer):
		"""The other model checks the result; with one model for both jobs, that model does, with the checker's
		question. If a part is missing, a few more steps are planned and run, once."""
		task.setState(taskModule.CHECKING, "Checking the result.")
		results = agent.resultsText(task.steps, len(task.steps))
		user = f"Request: \"{uncut(request)}\"\nResults:\n{clip(results, readingModule.amount(readingModule.RESULT))}\nWas the request carried out?"
		try:
			found = llm.json(self.other, _VERIFY_SYSTEM, user, _VERIFY_SCHEMA, maxTokens=100, reasoning=params.reasoning)
		except LLMError:
			return answer
		missing = " ".join(str(found.get("missing") or "").split())
		checker = policy.roleName(self.other, params.oneModel)
		if found.get("done") or not missing:
			task.emit(taskModule.TALK, f"The {checker} checked the result: complete.")
			return answer
		task.emit(taskModule.TALK, f"The {checker} checked the result: still missing: {missing}")
		try:
			extra, _recipes = planner.plan(llm, self.lead, missing, "", self.registry, params)
			agrees, _problem = consensus.review(llm, self.other, missing, extra, self.registry, params)
		except LLMError:
			agrees, extra = False, []
		if not agrees or len(extra) < 2:
			return answer + f" One part may not be complete: {missing}"
		task.emit(taskModule.TALK, (
			"Steps for the missing part:\n" if params.oneModel
			else "Both models agreed on steps for the missing part:\n") + planner.planText(extra))
		done = self._work(task)
		# Steps added for what was missing are given everything found so far.
		for step in extra:
			step.wide = True
		task.steps = done + extra
		task.setState(taskModule.WORKING, f"Doing the missing part: {len(extra) - 1} more steps.")
		self._runSteps(llm, task, request, params, start=len(done))
		return self._answer(llm, task, request, params)

	def _ownFault(self, task, recipes):
		"""Where a tool failed by a fault inside VisionClaw's own code (tools.Registry.call): each fault is counted by its
		place, and where the same one came back, one sentence says how to have VisionClaw look at it, once for that
		fault and at most once a day (claw/diagnose.py, Faults; the owner, 2026-12-04: "Offer it, once per error").
		Nothing is read or corrected by itself, and nothing is offered after a request about VisionClaw's own errors.
		"" where there is nothing to say; never a fault."""
		errors_ = getattr(task, "faultErrors", None)
		if self.faults is None or not errors_:
			return ""
		try:
			# Each place once for a request: a step tried again within it is no fault that came back.
			places = list(dict.fromkeys(place for place in (diagnose.faultPlace(error, self.faults.root) for error in errors_)
				if place))
			for place in places:
				self.faults.note(place)
			if set(recipes or ()) & {"own_errors", "fix_self", "own_fixes"}:
				return ""
			said = self.faults.offer(places)
		except Exception as e:
			debuglog.error("diagnose", "A fault of VisionClaw's own could not be counted or offered", e)
			return ""
		if said:
			debuglog.log("diagnose", f"Said once after a fault came back: {said!r}")
		return said

	def _offered(self, task, request, recipes):
		"""What the user is told once about what can be downloaded, after a request that it fits and that was
		done; "" when there is nothing to say. Plain code decides, and a fault never ends the request."""
		if self.offer is None or self._allFailed(task):
			return ""
		try:
			said = self.offer(request, [recipe for recipe in recipes if recipe]) or ""
		except Exception as e:
			debuglog.error("offers", "What can be downloaded could not be offered", e)
			return ""
		if said:
			debuglog.log("offers", f"Said once after {request!r}: {said!r}")
		return said

	def _keep(self, task):
		"""Keeps what the user said about themselves or how they like things done, when nothing else in the
		request kept it and they allow it; returns the sentence that tells them, or "". Plain code decides; a
		memory never ends a request."""
		if self.memories is None or getattr(task, "fromChat", False):
			# A request made in the VisionClaw chat keeps a memory only where the user asks for one (docs/PLAN-chatbot.md, 4.7).
			return ""
		try:
			when = self.remembering()
			steps = [(step.tool, step.status == taskModule.STEP_DONE) for step in task.steps]
			fact = memoriesModule.worthKeeping(task.request, when, steps, self._changes)
			if not fact:
				return ""
			if self.curator is not None:
				# The gate decides whether and how: not in a private place, not about another person, asked first or
				# written silently by the user's setting, and written to the list of what was learned.
				return self.curator.said(fact, getattr(task, "original", "") or task.request, self._asking(task))
			entry, replaced = self.memories.add(fact, asked=fact, program="")
		except Exception as e:
			debuglog.error("memories", "A memory could not be kept", e)
			return ""
		return (
			f"VisionClaw will remember this: {entry.text()}"
			+ (" It replaces what it remembered before about the same thing." if replaced else "")
			+ " To make it forget, say forget that.")

	def _changes(self, tool):
		try:
			return bool(self.registry.get(tool).changes)
		except Exception:
			return False

	def _keepModel(self, task):
		"""Count how the request went with the model that chose and planned it, as the user's own review of that
		model (claw/advice.py). A request the user said no to says nothing about the model. Never a fault."""
		if self.outcomes is None or not self._mayLearn(task):
			return
		try:
			went = planning.outcome(task)
			model = (self.runtime.entry(self.lead) or {}).get("id", "")
			if went is not None and model:
				self.outcomes.keep(model.replace("-coder", ""), went)
		except Exception as e:
			debuglog.error("planning", "How the request went with the model could not be kept", e)

	def _keepPlan(self, task, request, recipes, how):
		"""Keep how a request of one part was done, when it went well (claw/planning.py). Never a plan a model
		wrote itself, a skill's own plan, or one that depended on a check. This only helps, so a fault here is
		no fault."""
		if not self._mayLearn(task):
			return
		chain = getattr(task, "chain", None)
		if chain is not None:
			self._keepChain(task, chain, request)
			return
		if self.plans is None or how == "skill" or len(recipes) != 1 or recipes[0] in (planner.OTHER, planner.IF):
			return
		try:
			went = planning.outcome(task)
			said = getattr(task, "said", "") or request
			tried = getattr(task, "tried", [])
			if tried:
				# The way that found nothing is counted as not well, and the way that answered as it went: so the
				# next request in alike words, or words that mean the same, is told the way that worked.
				_part, first, last = tried[0][0], tried[0][1], tried[-1][2]
				if first:
					self.plans.keep(said, first, good=False)
				if went is not None:
					self.plans.keep(said, last, good=went)
				return
			if went is not None:
				self.plans.keep(said, recipes[0], good=went)
		except Exception as e:
			debuglog.error("planning", "How the request was done could not be kept", e)

	def _learn(self, task):
		if self.memory is None or not self._mayLearn(task):
			return
		for step in task.steps:
			if step.lesson:
				self.memory.add(step.lesson, topic=task.request)
				if self.curator is not None:
					self.curator.noted(learnedModule.LESSON, step.lesson, "lessons", "", [task.request])
