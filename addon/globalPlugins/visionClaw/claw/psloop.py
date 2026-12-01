# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the iteration loop for PowerShell (docs/skillschain.md, Part 03, section 7; Phase 4 of the plan).
# The owner said on 2026-11-20: "AI models must iterate when using windows powershell", and: "visionclaw should be
# able to read both input and output from powershell, always being fed back to the visionclaw AI model, skills
# including skills combinations, modded smallclaw, memory, scratchpad, to iterate and work."
#
# One request goes through rounds, inside one tool, so that the step stays small. A round is:
#   choose   the lowest level that does it: an ability that plain code renders (claw/psabilities.py), else a
#            script a model writes one piece at a time (claw/pswriter.py), else, for the model for hard cases after
#            the user's yes, a short script written at once;
#   check, say, ask, run    by claw/psflow.py, the one way every script goes: nothing here runs anything;
#   read     what PowerShell wrote and reported, and what really changed;
#   judge    by plain code first: did it run, did it report an error, did what it was to change change; a model is
#            asked only whether what a script it wrote found answers the request, as one fixed choice;
#   feed back    what went wrong, as a category with a plain sentence and a hint in general words (claw/pserrors.py),
#            to the next prompt; the round, whole, to the work sheet; and at the end to the scratchpad, the lessons
#            and the count of how each ability went.
#
# The stop rules, all plain code (the numbers are those of the plan):
#   1. it is done; 2. the rounds are used up (the user's setting, and TOTAL_ROUNDS for one request); 3. the same
#   script comes back a second time: the advisor is asked once, then the model for hard cases is offered or the user
#   is asked; 4. the user says no or stops; 5. a script that changes something reported an error: stop at once, say
#   what changed, offer to put it back, and ask - a changing script is never tried again by itself; 6. the time one
#   request may spend is used up; 7. the error is of a kind that is never tried again (Windows did not allow it, a
#   rule forbids it, Windows security stopped it, it would go online); 8. something else had a file open: the same
#   script is run again after a short wait that ends when the request is stopped, at most three times.
# When Windows security stops a script, the flow says so, tries once more in the other plain way and stops
# (decision D19); the loop never feeds that back to a model as something to write around.
# With one model for both jobs nothing here is called another model.
# No NVDA dependencies: the flow, the abilities' runner, the models, the asking and where things are kept are
# handed in, and tests drive it with stand-ins.

import hashlib
import time

from . import advisor as advisorModule
from . import busy, debuglog, errors, pace, psabilities, pserrors, psflow, psforms, pswriter, stall
from . import task as taskModule
from .llm import LLMError, clip, uncut

# The levels (the plan's L0 to L4): an ability, a script in pieces, a script written at once.
ABILITY, PIECES, FREE = "ability", "pieces", "free"
ROUND_CHOICES = (3, 6, 10)
ROUNDS = 6
TOTAL_ROUNDS = 24
TIME_BUDGET = 600.0
# How often a model's "this does not answer it" sends a script back. 0: never; its judgement is said to the user as
# a model's doubt and decides nothing. Measured with Qwen3.5 9B on 2026-11-20 (tests/live_powershell.py loop): a
# script that listed exactly the file that was asked for was judged not to answer the request, sent back, written
# the same way again, and the request ended without its right answer. "The checks decide, a review only advises."
JUDGE_SENDS = 0
# Whether the model is asked that question at all: only where measuring shows its doubt is right more often than
# wrong. Measured with Qwen3.5 9B on 2026-11-20 over three runs of twenty tasks, as advice only: it doubted 2 of 2,
# 2 of 3 and 2 of 2 results that were wrong, and 4 of 13, 3 of 12 and 5 of 14 that were right. So its doubt was
# wrong about twice as often as right, and it is not asked. Shown the script too, it was no better. The answer
# always says that a model wrote the script and can be wrong.
JUDGE_ON = False
# Whether the writer of a script is also given what the recall facade finds for a piece's words (claw/recall.py:
# lessons from earlier runs, lines about this computer). Built in Phase 8 and off: it changes what a model that
# writes PowerShell reads, and that was not measured; the loop's twenty tasks are spent, so a new set is needed first.
RECALL_ON = False
# Whether the model is shown the script beside what it wrote when it judges (measured both ways).
JUDGE_SCRIPT = False
# How often damaged letters in what came back send a script back, and how much of what PowerShell wrote a model
# is shown.
GARBLED_MOST = 1
OUTPUT_CHARS = 1200
DONE, AGAIN, STOP = "done", "again", "stop"

JUDGE_SYSTEM = (
	"You judge a result for VisionClaw, an assistant inside the NVDA screen reader for a blind person. A short "
	"PowerShell script was written for what the user asked, and it ran. You are shown what it wrote. Say whether "
	"that answers what the user asked: yes where it answers all of it, partly where something asked for is missing, "
	"no where it is about something else.")
JUDGE_SCHEMA = {"type": "object", "properties": {"answers": {"type": "string", "enum": ["yes", "partly", "no"]}}, "required": ["answers"]}

_ORDINAL = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")


def ordinal(number):
	return _ORDINAL[number - 1] if 1 <= number <= len(_ORDINAL) else f"{number}th"


class Round:
	"""One pass. number: from 1. why: what led to it, in a sentence ("" for the first). level: ABILITY, PIECES or
	FREE. way: what was tried, in words. script: the script as it was handed to the flow, or "". kind: how the
	flow's attempt ended (claw/psflow.py), or "own" where VisionClaw's own tool or facts answered. out: what
	PowerShell wrote. records: its error records. exit: its exit number. seconds: how long it ran. changed: what
	really changed. category: what went wrong, as a category's name, or "". sentence: that in plain words.
	verdict: DONE, AGAIN or STOP. text: what the user would be told of this round alone."""

	def __init__(self, number, why="", level=ABILITY, way=""):
		self.number, self.why, self.level, self.way = number, why, level, way
		self.script, self.kind, self.out, self.records, self.exit, self.seconds = "", "", "", [], None, 0.0
		self.changed, self.category, self.sentence, self.hint, self.verdict, self.text = [], "", "", "", "", ""
		self.answer, self.judged, self.sha = "", "", ""

	@property
	def failed(self):
		return self.verdict != DONE

	def whole(self, request):
		"""The round, whole, for the work sheet and the log: what went in and what came out."""
		lines = [f"Why this round: {self.why or 'the first try'}", f"Level: {self.level}. Tried: {self.way}",
			f"The request: \"{uncut(request)}\""]
		if self.script:
			lines += ["", "The script, as it was handed over:", "", "```powershell", self.script, "```"]
		if self.answer:
			lines.append(f"The user's answer: {self.answer}")
		lines.append(f"How it ended: {self.kind or 'not run'}" + (f", exit number {self.exit}" if self.exit is not None else "")
			+ (f", {self.seconds:.1f} seconds" if self.seconds else ""))
		if self.out.strip():
			lines += ["", "What it wrote:", "", "```text", self.out.strip("\r\n"), "```"]
		for record in self.records:
			lines.append(f"Error record: {record.get('message', '')} ({record.get('id', '')})")
		if self.changed:
			lines.append("What changed: " + " ".join(self.changed))
		if self.category:
			lines.append(f"What went wrong: {self.category}. {self.sentence}")
		if self.judged:
			lines.append(f"Whether it answers the request, as the model judged: {self.judged}")
		lines.append(f"Verdict: {self.verdict}")
		return "\n".join(lines)


class Hooks:
	"""Where what the loop learns goes; each may be None. sheet(title, text): a section of the request's work
	sheet. pad(line): a line of VisionClaw's own on the learning scratchpad of where the user is. lesson(text):
	a lesson kept between sessions (claw/memory.py). counted(key, good): how an ability or a way went
	(claw/planning.Outcomes). emit(kind, text): a step said to the user (task.emit). board: where jobs are
	shown (claw/busy.Board)."""

	def __init__(self, sheet=None, pad=None, lesson=None, counted=None, emit=None, board=None):
		self.sheet, self.pad, self.lesson, self.counted, self.board = sheet, pad, lesson, counted, board
		self.emit = emit or (lambda kind, text: None)

	def safely(self, what, call, *args):
		if call is None:
			return
		try:
			call(*args)
		except Exception as e:
			debuglog.error("psloop", f"{what} could not be written", e)


class Loop:
	"""runner: the abilities' runner (claw/psabilities.Runner). flow(): the one way a script is run. models(task):
	the models to ask (claw/llm.LLM), or None where there are none. lead, coder: the roles that choose and that
	write. params: the request's limits (claw/policy.Params). canWrite: whether the model that writes code may
	write PowerShell (pswriter.mayWrite). small: the model that chooses is one of the very smallest. oneModel: one
	model does both jobs. ask(question, choices): the user's choice as an index. hard(why, work): do work() with the
	model for hard cases after the user's yes; (True, what work returned) or (False, a sentence). facts: what
	PowerShell on this computer has (claw/psfacts.Facts). notesFor(words): what fits a piece's words. hooks: where
	what is learned goes. maxRounds: the user's setting. stallOn: whether the stall watchdog is on. here():
	where the user is. clock: for tests."""

	def __init__(self, runner, flow, models=None, lead="vision", coder="coder", params=None, canWrite=False, small=False,
			oneModel=False, ask=None, hard=None, facts=None, notesFor=None, hooks=None, maxRounds=ROUNDS, stallOn=True,
			here=None, clock=time.monotonic, stallSeconds=stall.STALL_SECONDS, advise=True, timeBudget=TIME_BUDGET,
			judgeSends=None, judge=None, tools=None):
		self.runner, self.flow, self.models, self.lead, self.coder = runner, flow, models, lead, coder
		self.params, self.canWrite, self.small, self.oneModel = params, bool(canWrite), bool(small), bool(oneModel)
		self.ask, self.hard, self.facts, self.notesFor = ask, hard, facts, notesFor
		self.hooks = hooks or Hooks()
		self.maxRounds = maxRounds if maxRounds in ROUND_CHOICES else ROUNDS
		self.stallOn, self.stallSeconds, self.here, self.clock = stallOn, stallSeconds, here or (lambda: None), clock
		self.advise, self.timeBudget = advise, timeBudget
		self.judgeSends = JUDGE_SENDS if judgeSends is None else int(judgeSends)
		self.judge = JUDGE_ON if judge is None else bool(judge)
		# tools: what is on this computer and what could be downloaded (claw/toolpacks.Tools), or None.
		self.tools = tools

	# --- Words ---

	def _other(self):
		return "the model, reading it again," if self.oneModel else "the other model"

	def _writerName(self):
		return "the model" if self.oneModel else "the model that writes code"

	# --- One request ---

	def iterate(self, task, request, lookOnly=False, write=False):
		"""Take a request through rounds. Returns (text for the user, plain facts, what changed, files made). Raises
		psabilities.AbilityError, with a plain sentence, where nothing could be tried at all.
		lookOnly: only something that only looks may run. write: the user asked to have something written, so the
		model is asked whether an ability does all of it, and none is taken on the strength of its words alone."""
		request = str(request or "")
		state = _State(self, task, request, lookOnly, write)
		job = None
		if self.hooks.board is not None:
			try:
				job = self.hooks.board.begin(busy.POWERSHELL, state.stage, cancel=getattr(task, "cancel", None))
			except Exception:
				job = None
		try:
			text = state.run()
		finally:
			if job is not None:
				try:
					self.hooks.board.end(job, said=False)
				except Exception:
					pass
			state.learn()
		return text, state.data(), state.changed, state.made


class _State:
	"""One run of the loop: everything it keeps between rounds."""

	def __init__(self, loop, task, request, lookOnly, write):
		self.loop, self.task, self.request, self.lookOnly, self.write = loop, task, request, lookOnly, write
		self.rounds, self.changed, self.made, self.notes = [], [], [], []
		self.level = ABILITY
		self.guard = stall.Guard(task, on=loop.stallOn, seconds=loop.stallSeconds)
		self.llm = self.guard.llm(loop.models) if loop.models is not None else None
		if self.llm is not None and getattr(self.llm, "_llm", None) is None:
			self.llm = None
		self.planner = loop.runner.planner(task, self.notes, llm=self.llm)
		self.stage = busy.Stage("Round", loop.maxRounds)
		self.stage.at(1, "choosing what to do")
		self.started = loop.clock()
		self.spent, self.waited = 0.0, 0.0
		self.draft, self.spans, self.writer, self.feedback = None, [], None, None
		# Whether the model for hard cases wrote the script whole, or piece by piece (_free).
		self.whole = True
		self.seen = {}
		self.stalls = self.transient = self.sent = self.empties = self.garbles = 0
		self.advised = self.offeredHard = self.askedUser = False
		self.advice = None
		self.done = False
		self.final = ""
		self.modelWrote = False
		self.ending = ""
		self.advisor = None
		if self.llm is not None and loop.advise:
			reviewer = loop.lead if not loop.oneModel else loop.coder
			self.advisor = advisorModule.Advisor(
				lambda system, user, schema: self.llm.json(reviewer, system, user, schema, maxTokens=260),
				has=(loop.facts.has if loop.facts is not None and getattr(loop.facts, "load", lambda: None)() else None),
				small=loop.small, oneModel=loop.oneModel)

	# --- Bookkeeping ---

	def data(self):
		"""Plain facts for plain code: what the last round's own doing gave (the ability, how it was done, the flow's
		facts), and beside it how the rounds went."""
		last = self.rounds[-1] if self.rounds else None
		found = dict(getattr(self, "lastData", None) or {})
		found.setdefault("kind", last.kind if last else "")
		found.setdefault("category", last.category if last else "")
		found.update({
			"rounds": len(self.rounds), "done": self.done, "level": self.level, "ending": self.ending,
			"categories": [r.category for r in self.rounds if r.category], "ways": [r.way for r in self.rounds],
			"modelWrote": self.modelWrote, "stalls": self.guard.stalls, "seconds": round(self.loop.clock() - self.started, 1),
			"advised": self.advisor.asked if self.advisor is not None else 0,
		})
		return found

	def _total(self):
		return int(getattr(self.task, "psRounds", 0) or 0)

	def _count(self):
		try:
			self.task.psRounds = self._total() + 1
		except Exception:
			pass

	def _budget(self):
		"""Why no further round may begin, as a sentence, or "" (stop rules 2 and 6)."""
		if len(self.rounds) >= self.loop.maxRounds:
			self.ending = "rounds"
			return f"VisionClaw stopped after {len(self.rounds)} tries, which is as many as it makes for one thing."
		if self._total() >= TOTAL_ROUNDS:
			self.ending = "total"
			return f"VisionClaw stopped: this request has had {TOTAL_ROUNDS} tries in all, which is the most it makes."
		if self.spent >= self._timeBudget():
			self.ending = "time"
			return f"VisionClaw stopped: this has taken {busy.duration(self.spent)} of work, which is as long as one request may take."
		return ""

	def _timeBudget(self):
		"""How much work this request may take, in seconds: the loop's own limit, or as long as a number of the
		model's own questions take on this computer, whichever is longer (claw/pace.py), so that a model that is slow
		here gets as many tries as a fast one. Where nothing was timed yet, the loop's own limit."""
		usual = None
		try:
			found = [self.llm.paced(role)[1] for role in {self.loop.lead, self.loop.coder}] if self.llm is not None else []
			found = [seconds for seconds in found if seconds]
			usual = max(found) if found else None
		except Exception:
			usual = None
		return pace.budget(self.loop.timeBudget, usual)

	def _emit(self, text):
		self.loop.hooks.safely("A step", self.loop.hooks.emit, taskModule.DETAIL, text)

	def _say(self, text):
		self.loop.hooks.safely("A step", self.loop.hooks.emit, taskModule.TALK, text)

	def _timed(self, call):
		"""What call() returns, with the time it took counted as work."""
		begun = self.loop.clock()
		try:
			return call()
		finally:
			self.spent += max(0.0, self.loop.clock() - begun)

	# --- The rounds ---

	def run(self):
		why = ""
		again = False
		while True:
			self.task.check()
			stopped = self._budget()
			if stopped:
				return self._ended(stopped)
			number = len(self.rounds) + 1
			if number > 1:
				self._say(f"Try {number} of at most {self.loop.maxRounds}: {why}")
			self.stage.at(number, "choosing what to do")
			round_ = Round(number, why, self.level)
			try:
				outcome, text = self._choose(round_, again)
			except stall.Stalled as e:
				self.stalls += 1
				if self.stalls >= 2:
					self.ending = "stalled"
					return self._ended(f"{e} That happened twice, so VisionClaw stopped.")
				self._say(f"{e} VisionClaw asks once more.")
				continue
			except _Next:
				continue
			except _End as e:
				if not self.rounds:
					# Nothing was tried: the step did not work, and whoever asked is told why (a file that is not
					# there, a name that is there already, nothing that can do it).
					raise psabilities.AbilityError(str(e))
				return self._ended(str(e), plain=True)
			again = False
			self.rounds.append(round_)
			self._count()
			verdict, why = self._judge(round_, outcome, text)
			round_.verdict = verdict
			self.loop.hooks.safely("The work sheet", self.loop.hooks.sheet, f"PowerShell round {number}", round_.whole(self.request))
			debuglog.log("psloop", f"Round {number}: {round_.level}, {round_.way}; {round_.kind}; {round_.category or 'no error'}; verdict {verdict}.")
			if verdict == DONE:
				self.done = True
				return self._ended("", plain=True)
			if verdict == STOP:
				return self._ended(why, plain=True)
			if isinstance(why, _Again):
				again, why = True, str(why)

	def _choose(self, round_, again):
		"""Choose what this round does and have it done. Returns (the flow's Outcome or None, the text of the round)."""
		loop = self.loop
		if self.level == ABILITY:
			explicit = bool(psabilities._BY_PS.search(self.request))
			try:
				links = self._timed(lambda: self.planner.plan(self.request, loop.here(), explicit, sure=not self.write, looking=self.lookOnly))
			except psabilities.NoAbility as e:
				if loop.canWrite and self.llm is not None and not self.lookOnlyRefused():
					self.level = PIECES
					self._emit("None of VisionClaw's abilities does all of this, so the script is written for it, one piece at a time.")
					raise _Next()
				raise _End(self._cannotWrite(str(e)))
			except (psabilities.AbilityError, psforms.FormError) as e:
				raise _End(str(e) if str(e).rstrip().endswith("run.") or "Nothing was" in str(e) else f"{e} Nothing was run.")
			except LLMError as e:
				raise _End(f"The model gave no answer about what to do ({e}). Nothing was run.")
			round_.way = links[0].ability.name + (" and then " + ", ".join(link.ability.name for link in links[1:]) if len(links) > 1 else "")
			round_.links = links
			self.stage.at(round_.number, "waiting for PowerShell")
			text, data, changed, made, outcome = loop.runner.do(
				self.task, links, self.request, self.lookOnly, self.notes, self.planner.modelCalls, again=again)
			self.notes[:] = []
			self.lastData = data
			if outcome is None:
				round_.kind = "own"
				round_.text = text
				return None, text
			self._fill(round_, outcome)
			round_.text = text
			self.changed += [entry for entry in changed if entry not in self.changed]
			self.made += [entry for entry in made if entry not in self.made]
			return outcome, text
		# A script a model writes: one piece at a time, or at once by the model for hard cases.
		script = self._written(round_)
		self.modelWrote = True
		round_.way = (("a script the model for hard cases wrote at once" if self.whole
			else "a script the model for hard cases wrote one piece at a time") if self.level == FREE
			else f"a script written by {loop._writerName()}, one piece at a time")
		sha = hashlib.sha256(script.encode("utf-8")).hexdigest()
		if sha in self.seen and not again:
			# Stop rule 3: the very same script again. It is not run a second time.
			round_.script, round_.sha, round_.kind = script, sha, "same"
			return None, ""
		self.seen[sha] = round_.number
		self.stage.at(round_.number, "waiting for PowerShell")
		outcome = loop.flow().attempt(
			self.task, script, self.request, lookOnly=self.lookOnly, model=self._purpose(), **({"again": True} if again else {}))
		self._fill(round_, outcome)
		round_.script, round_.sha = script, sha
		round_.text = outcome.text
		self.lastData = dict(outcome.data or {}, how="written", kind=outcome.kind, category=outcome.category)
		self.changed += [entry for entry in outcome.changed if entry not in self.changed]
		self.made += [entry for entry in outcome.made if entry not in self.made]
		return outcome, outcome.text

	def lookOnlyRefused(self):
		return False

	def _purpose(self):
		body = pswriter.bodyOf(self.request)
		return body if body and body[-1] in ".!?" else body + "."

	def _cannotWrite(self, said):
		if self.llm is None or self.loop.small or not self.loop.canWrite:
			return (
				f"{said} A script for it could be written by a larger model: one of 4B or more that writes code. The model "
				"chosen now is not asked to write PowerShell.")
		return said

	def _fill(self, round_, outcome):
		round_.kind = outcome.kind
		done = outcome.done
		if done is not None:
			round_.out, round_.records, round_.exit = done.out or "", list(done.errors or ()), done.exit
			round_.seconds = float(getattr(done, "seconds", 0.0) or 0.0)
			self.spent += round_.seconds
		round_.changed = list(outcome.changed)
		round_.answer = str((outcome.data or {}).get("answer") or "")

	# --- Writing ---

	def _makeWriter(self):
		loop = self.loop
		reviewer = loop.lead if not loop.oneModel else loop.coder
		return pswriter.Writer(
			self.llm, loop.coder, reviewer, loop.params, lambda script: loop.flow().check(script, getattr(self.task, "cancel", None)),
			facts=loop.facts, notesFor=loop.notesFor, sheet=_SheetOf(loop.hooks), lookOnly=self.lookOnly,
			emit=loop.hooks.emit, cancel=getattr(self.task, "cancel", None))

	def _read(self, free):
		try:
			return pswriter.read(self.request, self.loop.runner.places(), self.loop.ask, free=free)
		except pswriter.WriterError as e:
			raise _End(str(e))

	def _written(self, round_):
		"""The script of this round: written, or written again with what the round before showed."""
		loop = self.loop
		if self.writer is None:
			self.writer = self._makeWriter()
		if self.level == FREE:
			return self._free(round_)
		if self.draft is None:
			self.draft = self._read(False)
			for note in self.draft.notes:
				self.notes.append(note)
			if len(self.draft.pieces) > 1:
				self._say(f"The script is written in {len(self.draft.pieces)} pieces: " + "; ".join(
					f"{number}. {piece.job}" for number, piece in enumerate(self.draft.pieces, 1)) + ".")
			if self.advisor is not None and self.advisor.due(advisorModule.PLANNER, 0, 0):
				advice = self._timed(lambda: self.advisor.advise(advisorModule.PLANNER, self.request, 0))
				if advice:
					self.feedback = pswriter.Feedback(advice=advice.text(loop.oneModel))
		self.stage.at(round_.number, f"{loop._writerName()} is writing the script")
		try:
			script, self.spans = self._timed(lambda: self.writer.write(self.draft, self.feedback))
		except pswriter.Failed as e:
			return self._hard(round_, pswriter_reason(e), e)
		except LLMError as e:
			raise _End(f"The model gave no answer while the script was written ({e}). Nothing was run.")
		return script

	def _free(self, round_):
		"""The script written by the model for hard cases, after the user's yes: piece by piece where it has several
		pieces, each checked alone, only the pieces that did not pass written again (2026-11-24: "never ask a model for a
		whole program where pieces can be checked"); a whole short script only where a piece fails again, or where there
		is one piece."""
		loop = self.loop
		if loop.hard is None:
			raise _End("The script could not be written so that it passes VisionClaw's checks. Nothing was run.")
		draft = self._read(True)
		feedback = self.feedback
		pieces = self.draft

		def work():
			if pieces is not None and len(pieces.pieces) > 1:
				try:
					self.writer.write(pieces, feedback)
					self.whole = False
					return pswriter.assemble(pieces), pieces
				except pswriter.Failed:
					self._say("A piece failed for the model for hard cases too, so it writes the whole short script.")
			self.writer.write(draft, feedback)
			self.whole = True
			return pswriter.assemble(draft), draft

		self.stage.at(round_.number, "the model for hard cases is writing the script")
		try:
			tried, result = loop.hard(self.hardWhy, work)
		except pswriter.Failed as e:
			raise _End(
				"The model for hard cases could not write the script so that it passes VisionClaw's checks either: "
				+ " ".join(e.problems[:2]) + " Nothing was run.")
		if not tried:
			raise _End((self.hardSaid + " " + str(result or "")).strip() + " Nothing was run.")
		(script, self.spans), self.draft = result
		return script

	def _hard(self, round_, why, failed=None):
		"""A hard case: offered to the model for hard cases once, after the user's yes; else said plainly."""
		problems = " ".join((failed.problems if failed is not None else [])[:2])
		said = (
			"A piece of the script could not be written so that it passes VisionClaw's checks"
			+ (f": {problems}" if problems else "."))
		if self.offeredHard or self.loop.hard is None:
			raise _End(said + " Nothing was run.")
		self.offeredHard = True
		self.level = FREE
		self.hardWhy, self.hardSaid = why, said
		round_.level = FREE
		return self._free(round_)

	# --- Judging ---

	def _judge(self, round_, outcome, text):
		"""(verdict, why the next round is made or why it stops). Plain code first; a model only for whether what
		a script it wrote found answers the request."""
		loop = self.loop
		if round_.kind == "own":
			self.final = text
			return DONE, ""
		if round_.kind == "same":
			return self._same(round_)
		kind = outcome.kind
		report, done = outcome.report, outcome.done
		model = round_.level != ABILITY
		changing = bool(report is not None and (report.changes or report.opens))
		self.final = text
		if kind == psflow.DECLINED:
			round_.category, round_.sentence = "said-no", "You said no."
			self.ending = "said-no"
			return STOP, text
		if kind == psflow.UNCHECKED:
			round_.category, round_.sentence = pserrors.UNCHECKED, "The script could not be checked, so it was not run."
			self.ending = "unchecked"
			return STOP, text
		if kind in (psflow.REFUSED, psflow.UNPARSED):
			found = pserrors.sort(text)
			round_.category, round_.sentence, round_.hint = found.category, found.sentence, found.hint
			if not model:
				self.ending = "refused"
				return STOP, text
			refusal = "; ".join(f"it {what}" for _cls, what, _why in (report.refusals if report is not None else [])[:2])
			errorsSaid = "; ".join(str(e.get("message") if isinstance(e, dict) else e) for e in (report.parseErrors if report is not None else [])[:2])
			round_.sentence = (f"VisionClaw does not run this: {refusal}." if refusal else f"PowerShell cannot read it: {errorsSaid}")
			return self._again(round_, f"the script was not one VisionClaw runs, so {loop._writerName()} writes it another way")
		# It ran.
		ended = getattr(done, "ended", "")
		if ended == "stopped":
			round_.category, round_.sentence = "stopped-by-user", "You stopped it."
			self.ending = "stopped"
			return STOP, text
		if ended == "security" or pserrors.blocked(done):
			# Decision D19: the flow said so and made its one more try. Never fed back to a model.
			round_.category, round_.sentence = pserrors.SECURITY, "Windows security stopped it."
			self.ending = "security"
			return STOP, text
		if ended:
			found = pserrors.sort(text)
			round_.category, round_.sentence, round_.hint = pserrors.ofRun(done) or found.category, found.sentence, found.hint
			if changing:
				return self._halfway(round_, outcome, text)
			if ended == "too-much" and model:
				return self._again(round_, "it wrote too much, so it is asked for less")
			self.ending = ended
			return STOP, text
		found = pserrors.ofRecords(done)
		if found is not None:
			round_.category, round_.sentence, round_.hint = found.category, found.sentence, found.hint
			round_.first = found.first
			if changing:
				return self._halfway(round_, outcome, text)
			if found.category in pserrors.NEVER_AGAIN or found.next == errors.STOP:
				self.ending = "never-again"
				return STOP, text
			if found.next == errors.RETRY:
				waits = errors.waits()
				if self.transient < len(waits):
					wait = waits[self.transient]
					self.transient += 1
					self._say(f"{found.sentence} VisionClaw waits {wait:g} seconds and runs the same script once more.")
					if not errors.pause(getattr(self.task, "cancel", None), wait):
						self.ending = "stopped"
						return STOP, "Stopped while waiting to try again. Nothing was changed."
					self.waited += wait
					self.seen.pop(round_.sha, None)
					return AGAIN, _Again("the file was in use, so the same script is run once more")
				self.ending = "in-use"
				return STOP, text + f" It was tried {self.transient + 1} times; another program still has the file open."
			if not model:
				return self._otherAbility(round_, text, found)
			return self._again(round_, f"{found.sentence[0].lower()}{found.sentence[1:].rstrip('.')}, so it is written another way")
		# It ran and reported no error.
		if changing:
			if report.changes and not outcome.changed and not outcome.cannot:
				round_.category, round_.sentence = "not-changed", "The script ran, and nothing that it was to change has changed."
				self.ending = "not-changed"
				return STOP, text
			return DONE, ""
		if not model:
			return DONE, ""
		out = (done.out or "").strip()
		if not out:
			self.empties += 1
			round_.category, round_.sentence = pserrors.EMPTY, "It wrote nothing."
			round_.hint = errors.named(pserrors.EMPTY, pserrors.RUN_CATEGORIES).hint
			if self.empties >= 2:
				self.final = text + " A second script, written another way, found nothing either."
				return DONE, ""
			return self._again(round_, "it found nothing, so it is written another way to be sure")
		if pserrors.garbled(out) and self.garbles < GARBLED_MOST:
			self.garbles += 1
			found = errors.named(pserrors.GARBLED, pserrors.RUN_CATEGORIES)
			round_.category, round_.sentence, round_.hint = found.name, found.sentence, found.hint
			return self._again(round_, "letters in what came back were damaged, so it is written another way")
		answers = self._answers(round_, out)
		round_.judged = answers
		if answers in ("partly", "no") and self.sent < loop.judgeSends:
			self.sent += 1
			round_.category = "does-not-answer"
			round_.sentence = ("What it found answers only part of what was asked." if answers == "partly"
				else "What it found is not what was asked for.")
			round_.hint = "Write it so that it finds all of what was asked, and nothing else."
			return self._again(round_, f"{loop._other() if not loop.oneModel else 'the model'} judged that this "
				f"{'answers only part of' if answers == 'partly' else 'does not answer'} what you asked, so it is written another way")
		if answers in ("partly", "no"):
			self.final = text + " The model was not sure that this answers all of what you asked."
		return DONE, ""

	def _answers(self, round_, out):
		"""yes, partly or no, as the model judges what a script found; "" where no model is asked or it gave none."""
		if self.llm is None or self.loop.small or not self.loop.judge:
			return ""
		reviewer = self.loop.lead
		user = f"The user asked: \"{self.request}\"\n"
		if JUDGE_SCRIPT and round_.script:
			user += f"The script:\n{clip(round_.script, OUTPUT_CHARS)}\n"
		user += f"What the script wrote:\n{clip(out, OUTPUT_CHARS)}\nDoes that answer what the user asked?"
		try:
			return str(self._timed(lambda: self.llm.json(reviewer, JUDGE_SYSTEM, user, JUDGE_SCHEMA, maxTokens=30)).get("answers") or "")
		except (LLMError, stall.Stalled) as e:
			debuglog.error("psloop", "The model gave no judgement of the result", e)
			return ""

	def _again(self, round_, why):
		"""Another round with what this one showed fed back (the next prompt)."""
		loop = self.loop
		lines = {number: piece.text for number, piece in enumerate(self.draft.pieces, 1)} if self.draft is not None else {}
		piece = 0
		for record in round_.records[:1]:
			piece = pswriter.pieceAt(self.spans, record.get("line"))
		facts = ""
		if round_.category == pserrors.PARAMETER and round_.records and self.writer is not None:
			facts = self.writer._parameters(str(round_.records[0].get("command") or "")).strip()
		elif round_.category in (pserrors.NOT_RECOGNIZED, pserrors.TOOL_MISSING) and round_.records and self.writer is not None:
			facts = self.writer._nearest(str(round_.records[0].get("target") or "")).strip()
		first = getattr(round_, "first", "")
		sentence = round_.sentence + (f" PowerShell said: {first}" if first and first not in round_.sentence else "")
		failed = [r for r in self.rounds if r.failed or r is round_]
		same = [r for r in failed if r.category == round_.category]
		told = (f"This is try {round_.number + 1}. " + (
			f"Tries {' and '.join(str(r.number) for r in same[-3:])} failed the same way." if len(same) > 1
			else f"{len(failed)} {'try' if len(failed) == 1 else 'tries'} before it did not work."))
		advice = ""
		if self.advisor is not None and self.advisor.due(advisorModule.RESCUE, len(self.rounds), len(failed)):
			tried = "\n".join(f"Try {r.number}: {r.sentence}" for r in failed[-3:])
			found = self._timed(lambda: self.advisor.advise(advisorModule.RESCUE, self.request, len(self.rounds), tried))
			if found:
				self.advice = found
				advice = found.text(loop.oneModel)
				self._emit(advice)
		self.feedback = pswriter.Feedback(
			lines, sentence, round_.hint, clip(round_.out.strip(), OUTPUT_CHARS) if round_.out.strip() else "", facts, advice, told, piece)
		return AGAIN, why

	def _same(self, round_):
		"""Stop rule 3: the same script came back. The advisor is asked once; then the model for hard cases is
		offered, or the user is asked."""
		loop = self.loop
		round_.category, round_.sentence = "same-script", "The same script was written again."
		before = self.rounds[self.seen[round_.sha] - 1] if self.seen.get(round_.sha) and self.seen[round_.sha] <= len(self.rounds) else None
		if before is not None and before.kind == psflow.RAN and not before.records and before.category in (pserrors.EMPTY, "does-not-answer", pserrors.GARBLED):
			# It ran without an error before, and written another way it is the same script: what it found stands.
			self.final = before.text + (
				" Asked to write it another way, the model wrote the same script, so nothing was found."
				if before.category == pserrors.EMPTY else " Asked to write it another way, the model wrote the same script, so this is its result.")
			round_.category = round_.sentence = ""
			return DONE, ""
		if before is not None and before.sentence:
			round_.sentence += f" Before, it did not work: {before.sentence}"
		if self.advisor is not None and not self.advised:
			self.advised = True
			tried = "\n".join(f"Try {r.number}: {r.sentence}" for r in self.rounds if r.sentence)
			try:
				found = self._timed(lambda: self.advisor.advise(advisorModule.RESCUE, self.request, len(self.rounds), tried))
			except stall.Stalled:
				found = None
			if found:
				self.advice = found
				lines = {number: piece.text for number, piece in enumerate(self.draft.pieces, 1)} if self.draft is not None else {}
				self.feedback = pswriter.Feedback(
					lines, round_.sentence, "Write it in a way that was not tried before.", "", "", found.text(loop.oneModel),
					f"This is try {round_.number + 1}. The same script was written twice.", 0)
				return AGAIN, f"the same script came back, so {loop._other()} was asked for advice"
		if loop.hard is not None and not self.offeredHard and self.level == PIECES:
			self.offeredHard = True
			self.level = FREE
			self.hardWhy = "The script failed the same way twice."
			self.hardSaid = "The same script was written twice, and it had not worked."
			return AGAIN, "the same script came back, so the model for hard cases is asked"
		if loop.ask is not None and not self.askedUser:
			self.askedUser = True
			index = loop.ask(
				f"VisionClaw has tried {len(self.rounds) - 1} time{'s' if len(self.rounds) != 2 else ''} and the model wrote the same script "
				f"again. {before.sentence if before is not None else ''} Try once more, or stop? To say what to do differently, "
				"stop and ask again in other words.", ["Try once more", "Stop"])
			if index == 0:
				lines = {number: piece.text for number, piece in enumerate(self.draft.pieces, 1)} if self.draft is not None else {}
				self.feedback = pswriter.Feedback(lines, round_.sentence, "Write it in a way that was not tried before.", "", "", "",
					f"This is try {round_.number + 1}. The same script was written twice.", 0)
				return AGAIN, "you said to try once more"
		self.ending = "same-script"
		return STOP, self._lastText() + " The model wrote the same script again, so VisionClaw stopped."

	def _lastText(self):
		for round_ in reversed(self.rounds):
			if round_.text:
				return round_.text
		return "Nothing was run."

	def _otherAbility(self, round_, text, found):
		"""An ability that reported an error. Where a model chose it or filled it in, another is chosen once; where
		plain code did all of it, the error is the answer."""
		links = getattr(round_, "links", None) or []
		if self.llm is None or not self.planner.modelCalls or not links or len(self.planner.tried) >= 1:
			self.ending = "error"
			return STOP, text
		self.planner.tried.add(links[0].ability.slug)
		self.planner.hint = f"One was tried and did not work: {found.sentence} Choose what does it another way."
		return AGAIN, f"{found.sentence[0].lower()}{found.sentence[1:].rstrip('.')}, so another way is chosen"

	def _halfway(self, round_, outcome, text):
		"""Stop rule 5: a script that changes something reported an error. Stop at once; what changed was read back
		by the flow and is in the text; offer to put it back, and ask. Never tried again by itself."""
		loop = self.loop
		self.ending = "changing-failed"
		records = [record for record in outcome.records if record]
		said = text
		if not outcome.changed:
			return STOP, said + " It is a script that changes something, so VisionClaw does not try it again by itself."
		said += " It is a script that changes something, so VisionClaw does not try it again by itself."
		if loop.ask is None or not records:
			return STOP, said
		index = loop.ask(
			"The script reported an error after it had changed something. What changed: " + " ".join(
				entry if entry.endswith(".") else entry + "." for entry in outcome.changed)
			+ " Leave it as it is now, or put back what it changed?", ["Leave it as it is", "Put back what it changed"])
		if index != 1:
			return STOP, said + " You chose to leave it as it is. To put it back later, say: undo that."
		back = []
		for record in reversed(records):
			try:
				back.append(loop.flow().undo(record, lambda question: None))
			except Exception as e:
				back.append(f"One thing could not be put back: {e}")
		self.ending = "put-back"
		return STOP, said + " You chose to put it back. " + " ".join(back)

	# --- The end ---

	def _ended(self, why, plain=False):
		"""What the user is told at the end: the result, what the tries before it showed, and why it stopped."""
		loop = self.loop
		rounds = self.rounds
		last = rounds[-1] if rounds else None
		parts = []
		failedBefore = [r for r in rounds[:-1] if r.failed and r.sentence] if rounds else []
		if self.done:
			if failedBefore:
				# A try that ran and wrote nothing found nothing; it did not fail (found inside NVDA on 2026-11-24: "the first did
				# not work: It wrote nothing").
				said = "; ".join(
					f"the {ordinal(r.number)} " + ("ran, and found nothing" if r.category == pserrors.EMPTY
						else f"did not work: {r.sentence.rstrip('.')}") for r in failedBefore[:4])
				parts.append(f"This took {len(rounds)} tries; {said}.")
			parts.append(self.final or (last.text if last else ""))
			if self.modelWrote and last is not None and last.level != ABILITY:
				parts.append(
					("The script was written by the model for hard cases" if last.level == FREE else f"The script was written by {loop._writerName()}")
					+ " and checked by plain code before you were asked; a model can be wrong about what answers a question.")
		else:
			if plain:
				parts.append(why)
			else:
				parts.append(self._lastText() if rounds else "")
				parts.append(why)
			if len(rounds) > 1 and failedBefore:
				said = "; ".join(f"the {ordinal(r.number)} try: {r.sentence.rstrip('.')}" for r in (failedBefore + ([last] if last.sentence and plain is False else []))[:5])
				parts.append(f"What the tries showed: {said}.")
			if rounds and not self.changed and "Nothing was" not in " ".join(parts) and "nothing was changed" not in " ".join(parts).lower():
				parts.append("Nothing was changed.")
			parts.append(self._toolOffer())
		for note in self.notes:
			if note and note not in parts:
				parts.append(note)
		return "\n".join(part for part in parts if part and part.strip())

	def _toolOffer(self):
		"""Where the tries ended on a tool that is not on this computer and that VisionClaw could download: one
		sentence that says so and how to ask for it. Nothing is downloaded here: a tool a model named is no reason
		to ask the user in the middle of its tries."""
		tools = self.loop.tools
		if tools is None:
			return ""
		try:
			from . import toolpacks
			for round_ in reversed(self.rounds):
				if round_.category not in (pserrors.TOOL_MISSING, pserrors.NOT_RECOGNIZED) or not round_.records:
					continue
				name = str(round_.records[0].get("target") or "")
				entry = toolpacks.packOf(name)
				bare = name.lower()[:-4] if name.lower().endswith(".exe") else name.lower()
				if entry is not None and bare in entry["tools"] and not tools.present(entry):
					return (
						f"{bare} is not on this computer. It is one of the tools of {entry['name']}, which VisionClaw can download "
						f"after it has asked you. To get it, say: download {bare}.")
				return ""
		except Exception as e:
			debuglog.error("psloop", "What could bring a missing tool could not be said", e)
		return ""

	def learn(self):
		"""What this run taught, written where it is found again. A fault here is no fault of the request."""
		hooks, rounds = self.loop.hooks, self.rounds
		if not rounds:
			return
		try:
			for round_ in rounds:
				links = getattr(round_, "links", None)
				if links and round_.kind not in ("", "declined") and round_.category not in ("said-no", "stopped-by-user"):
					hooks.safely("How an ability went", hooks.counted, links[0].ability.slug, round_.verdict == DONE)
			quiet = ("said-no", "stopped-by-user", "", "same-script")
			failed = [r for r in rounds if r.failed and r.sentence and r.category not in quiet]
			if self.done and failed:
				worked = rounds[-1]
				hooks.safely("A lesson", hooks.lesson, (
					f"PowerShell, for \"{self.request}\": {failed[0].way} did not work ({failed[0].sentence.rstrip('.')}). "
					f"What worked: {worked.way}."))
			elif not self.done and failed and self.ending not in ("said-no", "stopped"):
				last = failed[-1]
				hooks.safely("The scratchpad", hooks.pad, (
					f"For \"{self.request}\", {last.way} failed here because {last.sentence[0].lower()}{last.sentence[1:].rstrip('.')}."))
		except Exception as e:
			debuglog.error("psloop", "What the rounds taught could not be kept", e)


class _Next(Exception):
	"""Go on with the next pass without counting a round: the level changed."""


class _End(Exception):
	"""The loop ends here; the message is what the user is told."""


class _Again(str):
	"""Why the next round is made, where it runs the very same script once more."""


class _SheetOf:
	"""The work sheet as the writer of pieces writes to it, through the loop's hooks."""

	def __init__(self, hooks):
		self.hooks = hooks

	def section(self, title, text):
		self.hooks.safely("The work sheet", self.hooks.sheet, title, text)


def pswriter_reason(failed):
	return "A piece of the script could not be written so that it passes VisionClaw's checks."
