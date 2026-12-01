# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a short PowerShell script written piece by piece (docs/skillschain.md, Part 03, section 6; Phase 4
# of the plan), for what none of VisionClaw's abilities does. The method is that of claw/codeplan.py, which writes
# add-ons: plain code does everything it can, and a model writes only the lines of one small piece at a time.
#
#   1. Plain code reads the request into pieces (read): one piece is one statement or one short pipeline, with
#      its job in the user's own words; at most MAX_PIECES. Every file and folder the words name is found by its
#      name in the user's own folders by plain code, never taken as a path a model wrote, and is given to the
#      script as a variable that plain code fills with the place written in full.
#   2. Plain code writes the frame (frame, assemble): how errors are treated, the variables, and where each
#      piece's lines go. No model writes the frame.
#   3. The model that writes code writes the lines of one piece (Writer.write). It is shown that piece's job, the
#      variables and the frame, and nothing of the other pieces.
#   4. What plain code can correct in the lines, it corrects (claw/pstidy.py). Then the piece is checked alone by
#      PowerShell's own parser and VisionClaw's rules (claw/pscheck.py, through the flow's own check): lines that
#      do not parse, that are refused, or that use something that is in no table go back to the model with what
#      is wrong in general words, up to the tries the request allows.
#   5. The other model, or the same one reading again, may say whether the lines do what the piece asks. That is
#      advice: the checks decide, and lines are never run because a model finds them right.
# The whole script then goes the one way every script goes (claw/psflow.py): checked again, said in plain words,
# asked about, run. Nothing here runs anything, and nothing here is a second way to run PowerShell.
#
# Who may write: a model that is not small (mayWrite). The very smallest models choose abilities and fill in
# forms; they are never asked to write PowerShell. A whole short script at once (free) is asked only of the model
# for hard cases, after the user's yes (claw/hardcase.py), and is checked the same way.
#
# Why the frame has no Set-StrictMode, which the plan had named: tried on the owner's Windows PowerShell 5.1 on
# 2026-11-20, "Set-StrictMode -Version 2" makes (Get-Date).Count and the Count of something empty an error
# (PropertyNotFoundStrict), which are everyday ways to count in PowerShell; a model's correct lines would fail.
# What strict mode is for, a variable that was never set, is caught otherwise: a place given by such a variable
# is "worked out while it runs" to the checker, and the script is not run.
# No NVDA dependencies.

import os
import re

from . import debuglog, prompts, psabilities, psforms, pstidy
from .llm import LLMError, uncut

MAX_PIECES = 8
# The most lines one piece may have, and a whole script that the model for hard cases writes at once.
PIECE_LINES = 8
FREE_LINES = 30
NOTES_CHARS = 700
# A model may write PowerShell where its catalog entry says it is not small and not one of those never suggested
# (mayWrite). Until 2026-11-23 it also had to need 5 GB or more (the plan: "7B to 9B"), which left out Qwen3.5 4B.
# Measured that day on twelve looking tasks and two changing ones written for this before any model was asked
# (python tests/live_powershell.py MODELS loop with VC_TASKS=2, the 4B made to write with VC_FORCE_WRITE=1): Qwen3.5
# 4B as one model for both jobs wrote 11 of 12 and 2 of 2 right, Qwen3.5 9B 10 of 12 and 2 of 2, Qwen2.5 Coder 7B
# 12 of 12 and 2 of 2, and Qwen2.5 Coder 1.5B, which is small and stays out, 8 of 12 and 1 of 2. On the twenty
# tasks the writer was shaped on: the 4B 15 of 20, the 9B 13, the Coder 7B 15, the Coder 1.5B 10.
HERE = "# Your lines go here."

PIECE_TASK = (
	"You write one piece of a short Windows PowerShell 5.1 script for VisionClaw, an assistant inside the NVDA screen "
	"reader, helping a blind person.\n"
	"VisionClaw wrote the script's frame and says what this piece must do. Write only the lines of this piece: one "
	"statement or one short pipeline. Answer with those lines alone, in one code block, with no explanation. Where "
	"VisionClaw gave a variable for a file or a folder, use that variable for it and name no other place. Let the "
	"result come out as it is, each thing with its name: do not format it as a table, do not ask anything, and "
	"do not save or change anything unless the piece says so.")
FREE_TASK = (
	"You write a short Windows PowerShell 5.1 script for VisionClaw, an assistant inside the NVDA screen reader, "
	"helping a blind person.\n"
	"VisionClaw wrote the script's first lines and says what the script must do. Write only the lines that follow "
	f"them, at most {FREE_LINES}. Answer with those lines alone, in one code block, with no explanation. Where "
	"VisionClaw gave a variable for a file or a folder, use that variable for it and name no other place. Let the "
	"result come out as it is, each thing with its name: do not format it as a table, do not ask anything, and do "
	"not save or change anything unless that is what was asked.")
REVIEW_TASK = (
	"You check one piece of a short Windows PowerShell 5.1 script that another part of VisionClaw wrote for a blind "
	"person.\nSay whether the lines do what the piece must do. Say that they are right only if they do all of it "
	"and nothing else that changes something. Name one fault in a short plain sentence, or none.")
# What the model is told where its lines name a place that is worked out while the script runs. Measured with
# Qwen3.5 9B on 2026-11-20: told only that such a place is not allowed, it wrote the same lines three times, for
# three tasks of twenty.
WORKED_OUT = (
	"A file or folder that another command found must not be named to a command by one of its properties. Use only "
	"what one listing of a folder gives of each file, such as its name, its size, its date and the folder it is in; "
	"group or count that; or hand the listing on through the pipe to the command that reads the files.")
REVIEW_SCHEMA = {"type": "object", "properties": {
	"ok": {"type": "boolean"}, "problem": {"type": "string", "maxLength": 200}}, "required": ["ok", "problem"]}


class WriterError(Exception):
	"""The script cannot be written as asked. The message is a plain sentence for the user; nothing was run."""


class Failed(Exception):
	"""A piece could not be written so that it passes the checks. piece: its number from 1. problems: what was
	wrong at the last try, as sentences."""

	def __init__(self, message, piece=0, problems=()):
		super().__init__(message)
		self.piece, self.problems = piece, list(problems)


def mayWrite(entry):
	"""Whether a model may be asked to write PowerShell: it is not small, and not one of those never suggested."""
	entry = entry or {}
	# No model chosen for the job is no writer either.
	return bool(entry) and not (entry.get("small") or entry.get("suggest") is False)


class Piece:
	"""One piece. job: what it must do, in the user's words. uses: it works on what the piece before it found.
	text: its lines, once written. tidied: what plain code corrected in them. doubt: what a review still doubted."""

	def __init__(self, job, uses=False):
		self.job, self.uses = job, uses
		self.text, self.tidied, self.doubt, self.report = "", [], "", None


class Draft:
	"""A script being written. request: the user's words, whole. body: what is to be done, without the words that
	only ask for PowerShell. variables: (name, path, what it is) for every file and folder plain code found.
	pieces: the pieces. free: it is written as a whole, by the model for hard cases."""

	def __init__(self, request, body, variables=(), pieces=(), notes=(), free=False):
		self.request, self.body, self.free = request, body, free
		self.variables, self.pieces, self.notes = list(variables), list(pieces), list(notes)

	@property
	def names(self):
		return [name for name, _path, _what in self.variables]


# --- Reading the request into pieces ---

_LEAD = re.compile(
	r"^\W*(?:please\s+)?(?:can you\s+|could you\s+|would you\s+)?(?:"
	r"(?:write|make|create|generate|give|build|do)(?:\s+me)?\s+(?:a\s+|an\s+|some\s+|the\s+)?(?:short\s+|small\s+|quick\s+|little\s+)?"
	r"(?:windows\s+)?power\s?shell\s+(?:script|command|one[- ]liner|line|code|snippet|pipeline)\s+"
	r"(?:that|which|to|for|so that it|so it)\s+"
	r"|(?:use|using|with|via|through|by|in|from)\s+(?:a\s+|the\s+|windows\s+)?power\s?shell(?:\s+(?:command|script))?,?\s*(?:to\s+)?"
	r"|(?:have|let|ask|get|tell)\s+(?:windows\s+)?power\s?shell\s+(?:to\s+)?"
	r")", re.IGNORECASE)
_TAIL = re.compile(
	r"[,\s]+(?:with|using|in|through|via|by)\s+(?:a\s+|the\s+|windows\s+)?power\s?shell(?:\s+(?:command|script))?\W*$"
	r"|[,\s]+(?:please|for me|thanks|thank you)\W*$", re.IGNORECASE)
# Words that begin a thing to do: only before one of them is "and" taken to begin another piece.
_VERBS = (
	"list|show|count|find|tell|print|save|write|copy|sort|get|read|add|put|make|create|rename|move|give|say|check|"
	"search|export|display|report|calculate|work out|total|sum|group|open|start|stop|close|set|turn|zip|pack")
_CLAUSE = re.compile(
	r"\s*(?:[.;]\s+|,?\s+(?:and\s+)?then\s+|,\s+and\s+(?=(?:" + _VERBS + r")\b)|\s+and\s+(?:also\s+)?(?=(?:" + _VERBS + r")\b))",
	re.IGNORECASE)
_BACK = re.compile(r"\b(?:them|those|it|these|that list|the list|the result|the results|each of them|what (?:it|that) found)\b", re.IGNORECASE)
_NEW_FILE = re.compile(
	r"\b(?:save|write|export|store|put|dump|send|output|create|make|copy)\b.{0,60}\b(?:as|to|into|in|called|named)\s+"
	r"(?:a\s+|the\s+)?(?:new\s+)?(?:text\s+|csv\s+)?(?:file\s+)?(?:called\s+|named\s+)?\"?$",
	re.IGNORECASE)


def bodyOf(request):
	"""What is to be done, without the words that only ask for PowerShell or for a script to be written."""
	text = " ".join(str(request or "").split())
	text = _LEAD.sub("", text, count=1)
	while True:
		shorter = _TAIL.sub("", text, count=1)
		if shorter == text:
			break
		text = shorter
	return text.strip(" .,;:") or " ".join(str(request or "").split())


def clauses(body):
	"""The things to do in a body, in the user's own words, in order."""
	parts = [part.strip(" .,;:") for part in _CLAUSE.split(body) if part and part.strip(" .,;:")]
	return parts or [body]


def read(request, places, ask=None, free=False):
	"""A Draft for a request: its pieces, and a variable for every file and folder its words name. places: a
	psabilities.Places. ask(question, choices): the user's choice where several files or folders have a name.
	Raises WriterError where a file or folder the words name cannot be found."""
	request = " ".join(str(request or "").split())
	body = bodyOf(request)
	notes = []
	variables, used = [], []
	finder = psabilities.Planner(None, places, ask=ask, note=notes.append)

	def choose(found, name, what):
		if len(found) == 1 or ask is None:
			return found[0]
		index = ask(f"{len(found)} {what}s are called {name}. Which one do you mean?", list(found) + ["None of these"])
		if index is None or index >= len(found):
			raise WriterError("You chose none of them, so nothing was written and nothing was run.")
		return found[index]

	missing = []
	for said in places.folderNames(request):
		found, name = [], said
		# What the words call a folder may have more words before it than its name: the longest end of it that
		# is a folder is taken.
		words = said.split()
		for start in range(len(words)):
			name = " ".join(words[start:])
			found = [path for path in places.folders(name, request) if path not in used]
			if found:
				break
		if not found:
			missing.append(said)
			continue
		path = choose(found, name, "folder")
		used.append(path)
		number = sum(1 for kind, _p, _w in variables if kind.startswith("folder")) + 1
		variables.append((f"folder{number}", path, f"the folder {name}"))
	for name in psforms.fileNames(request):
		found = [path for path in places.files(name, request) if path not in used]
		at = request.lower().find(name.lower())
		# Whether it is to be made is read from what is to be done, not from the words that ask for a script:
		# "write a PowerShell command that counts the words in report.txt" makes nothing (measured on 2026-11-20:
		# report.txt was taken for a new file).
		inBody = body.lower().find(name.lower())
		new = bool(_NEW_FILE.search(body[:inBody])) if inBody >= 0 else False
		if found and not new:
			path = choose(found, name, "file")
			used.append(path)
			number = sum(1 for kind, _p, _w in variables if kind.startswith("file")) + 1
			variables.append((f"file{number}", path, f"the file {name}"))
			continue
		if not new:
			raise WriterError(
				f"No file called {name} was found in your own folders: Desktop, Documents, Downloads, Music, Pictures and "
				"Videos. Say its name as it is written, and which folder it is in. Nothing was run.")
		# Where it goes: the folder named after its name ("as names.txt in my documents folder"); where none is,
		# where plain code puts something new for an ability, never over something that is there.
		parent = None
		for said in places.folderNames(request[at + len(name):]) if at >= 0 else ():
			words = said.split()
			for start in range(len(words)):
				found = places.folders(" ".join(words[start:]), request)
				if found:
					parent = found[0]
					break
			if parent:
				break
		try:
			if parent is not None:
				path = os.path.join(parent, name)
				if os.path.exists(path):
					raise psabilities.AbilityError(
						f"{path} is there already, and VisionClaw never writes over something. Say another name. Nothing was run.")
				if any(char in name for char in "*?[]`"):
					raise psabilities.AbilityError("A new name must not have *, ?, brackets or a backtick in it. Nothing was run.")
			else:
				path = finder._newPlace(None, name, request, [p for _n, p, _w in variables])
		except psabilities.AbilityError as e:
			raise WriterError(str(e))
		number = sum(1 for kind, _p, _w in variables if kind.startswith("new")) + 1
		variables.append((f"new{number}", path, f"the new file {name}, which is not there yet"))
	if missing and not any(kind.startswith("folder") for kind, _p, _w in variables):
		raise WriterError(
			f"No folder called {missing[0]} was found in your own folders: Desktop, Documents, Downloads, Music, Pictures "
			"and Videos. Say its name as it is written, and which folder it is in. Nothing was run.")
	if free:
		pieces = [Piece(body)]
	else:
		pieces = []
		for job in clauses(body)[:MAX_PIECES]:
			pieces.append(Piece(job, uses=bool(pieces) and bool(_BACK.search(job))))
	return Draft(request, body, variables, pieces, notes, free)


# --- The frame ---

def head(draft):
	"""The lines plain code writes before the pieces: errors stop the script, and every place is a variable."""
	lines = ["$ErrorActionPreference = 'Stop'"]
	for name, path, _what in draft.variables:
		lines.append(f"${name} = {psforms.literal(path)}")
	return lines


def _wrapped(draft, index, text):
	"""A piece's lines as they stand in the script: kept in a variable where the piece after it works on them."""
	later = index + 1 < len(draft.pieces) and draft.pieces[index + 1].uses
	if later and text.strip():
		return f"$found{index + 1} = @(\n{text}\n)"
	return text


def frame(draft, index):
	"""What the model is shown for one piece: the head, and the place for its lines. Nothing of the other pieces,
	except that what the piece before found is in a variable."""
	lines = head(draft)
	if draft.pieces[index].uses:
		lines.append(f"# $found{index} holds what the piece before this one found.")
	lines.append(HERE)
	return "\n".join(lines)


def alone(draft, index, text):
	"""The script of one piece by itself, for checking it alone: the head, an empty stand-in for what the piece
	before found, and the piece's lines."""
	lines = head(draft)
	if draft.pieces[index].uses:
		lines.append(f"$found{index} = @()")
	lines.append(text)
	return "\n".join(lines)


def assemble(draft):
	"""(the whole script, which lines belong to which piece as (piece number from 1, first line, last line))."""
	lines = head(draft)
	spans = []
	for index, piece in enumerate(draft.pieces):
		text = _wrapped(draft, index, piece.text)
		first = len(lines) + 1
		lines.extend(text.split("\n"))
		spans.append((index + 1, first, len(lines)))
	return "\n".join(lines), spans


def pieceAt(spans, line):
	"""The number of the piece a line of the whole script belongs to, or 0."""
	for number, first, last in spans:
		if first <= int(line or 0) <= last:
			return number
	return 0


# --- What the model is asked ---

class Feedback:
	"""What the round before showed, for the next try (claw/psloop.py). lines: {piece number: the lines it had}.
	sentence: what went wrong, in plain words. hint: what to do about it, in general words, without an example.
	output: the parts of what PowerShell wrote that matter. facts: what the PowerShell on this computer says about
	the commands that were named. advice: what the advisor said. rounds: a line that says how many rounds there
	were. piece: the number of the piece that failed, or 0 where it cannot be told."""

	def __init__(self, lines=None, sentence="", hint="", output="", facts="", advice="", rounds="", piece=0):
		self.lines, self.sentence, self.hint = dict(lines or {}), sentence, hint
		self.output, self.facts, self.advice, self.rounds, self.piece = output, facts, advice, rounds, piece


def question(draft, index, notes="", feedback=None):
	"""What the model is given for one piece: its job, the variables, the frame, what fits from the notes, and
	after a round that failed what went wrong, in general words."""
	piece = draft.pieces[index]
	lines = [f"This {'script' if draft.free else 'piece of the script'} must: {uncut(piece.job)}."]
	if piece.uses:
		lines.append(f"It works on what the piece before it found, which is in the variable $found{index}.")
	for name, _path, what in draft.variables:
		lines.append(f"The variable ${name} holds the full path of {what}.")
	lines += ["What VisionClaw wrote, with the place for your lines:", "```powershell", frame(draft, index), "```"]
	if notes:
		lines += ["Notes that may help:", notes]
	if feedback is not None and (feedback.sentence or feedback.lines.get(index + 1)):
		if feedback.rounds:
			lines.append(feedback.rounds)
		before = feedback.lines.get(index + 1)
		if before:
			lines += ["The lines written before:", "```powershell", before, "```"]
		if feedback.sentence:
			lines.append(f"They did not do it: {feedback.sentence}")
		if feedback.hint:
			lines.append(feedback.hint)
		if feedback.output:
			lines += ["What PowerShell wrote:", feedback.output]
		if feedback.facts:
			lines.append(feedback.facts)
		if feedback.advice:
			lines.append(feedback.advice)
		lines.append("Write them another way.")
	lines.append(f"Write only the lines that go where it says \"{HERE}\". They must: {uncut(piece.job)}.")
	return "\n".join(line.rstrip() for line in lines)


_OWN_FRAME = re.compile(r"^\s*(?:function\s+[\w-]+|param\s*\(|class\s+\w+|workflow\s+\w+|filter\s+[\w-]+)", re.IGNORECASE | re.MULTILINE)


class Writer:
	"""Writes the pieces of a draft. llm: the models (claw/llm.LLM). coder, reviewer: the roles that write and
	that read again. params: the request's limits (codeRepairs, codeReviews, reasoning, oneModel). check(script):
	(facts, report) from the flow's own check (claw/psflow.Flow.check). facts: what PowerShell on this computer
	has (claw/psfacts.Facts) or None. watched(call, role): asks a model under the stall watchdog; None: asks
	plainly. notesFor(words): what fits a piece's own words, or "". sheet: the request's work sheet. lookOnly:
	the script may only look. emit(kind, text): says a step to the user."""

	def __init__(self, llm, coder, reviewer, params, check, facts=None, watched=None, notesFor=None, sheet=None,
			lookOnly=False, emit=None, cancel=None):
		self.llm, self.coder, self.reviewer, self.params, self.check = llm, coder, reviewer, params, check
		self.facts, self.notesFor, self.sheet, self.lookOnly = facts, notesFor, sheet, lookOnly
		self.watched = watched or (lambda call, role: call())
		self.emit = emit or (lambda kind, text: None)
		self.cancel = cancel
		self.modelCalls = 0
		self.checks = 0

	def _who(self):
		return "model" if getattr(self.params, "oneModel", False) else "coder model"

	def _notes(self, piece):
		if self.notesFor is None:
			return ""
		try:
			return str(self.notesFor(piece.job) or "")[:NOTES_CHARS]
		except Exception as e:
			debuglog.error("pswriter", "The notes for a piece could not be found", e)
			return ""

	def _nearest(self, name):
		"""What is here in place of a name that is not: for a tool people know from elsewhere, what does the same job
		on this computer (claw/psalike.py); else the names written or built nearly like it. Names of things that
		exist, never a line of code."""
		from . import psalike
		try:
			if psalike.familyOf(name)[0]:
				return " " + psalike.hint(psalike.closest(name, self.facts))
			found = list(self.facts.nearest(name)) if self.facts is not None else []
			if hasattr(self.facts, "_all"):
				found += [other for other in psalike.neighbours(name, self.facts) if other not in found]
		except Exception:
			found = []
		return f" The nearest names that are here: {', '.join(found[:3])}." if found else ""

	def _parameters(self, name):
		"""The parameters a command has, as PowerShell on this computer says, as one sentence, or ""."""
		if self.facts is None or not hasattr(self.facts, "parameters"):
			return ""
		try:
			found = self.facts.parameters(name, self.cancel)
		except Exception:
			found = []
		return f" {name} takes these parameters: {', '.join(found)}." if found else ""

	def problems(self, draft, index, text):
		"""(what is wrong with a piece's lines, as sentences a model can act on; the lines after what plain code
		corrected). Empty where nothing is wrong. The checks decide: PowerShell's own parser, and VisionClaw's rules."""
		piece = draft.pieces[index]
		limit = FREE_LINES if draft.free else PIECE_LINES
		written = [line for line in text.split("\n") if line.strip() and not line.strip().startswith("#")]
		if not written:
			return ["Nothing was written. Write the lines that do what was asked."], text
		if len(written) > limit:
			return [f"That is too long. Write it again in at most {limit} lines."], text
		if _OWN_FRAME.search(text):
			return ["Write only the lines themselves: no function, no param block and no class."], text
		for name in draft.names:
			if re.search(r"\$" + re.escape(name) + r"\s*=(?!=)", text):
				return [f"Do not set ${name}: VisionClaw set it, and it must stay as it is."], text
		try:
			self.checks += 1
			facts, report = self.check(alone(draft, index, text))
		except Exception as e:
			if type(e).__name__ != "CheckFailed":
				raise
			return [f"The lines could not be checked: {e}"], text
		if not report.parseErrors:
			tidied = pstidy.withFacts(text, facts, draft.names, piece.tidied)
			if tidied != text:
				text = tidied
				self.checks += 1
				facts, report = self.check(alone(draft, index, text))
		piece.report = report
		found = []
		offset = len(alone(draft, index, "").split("\n")) - 1
		for error in report.parseErrors[:3]:
			line = max(1, int(error.get("line") or 1) - offset) if isinstance(error, dict) else 1
			message = error.get("message") if isinstance(error, dict) else str(error)
			found.append(f"PowerShell cannot read line {line} of your lines: {message}")
		if not found:
			for _cls, what, why in report.refusals[:3]:
				sentence = f"VisionClaw does not run this: it {what}. {why}"
				named = re.search(r"\buses ([\w.-]+), which is no command on this computer", what)
				if named:
					sentence += self._nearest(named.group(1))
				bound = re.search(r"\buses ([\w-]+) in a way PowerShell itself cannot read", what)
				if bound:
					sentence += self._parameters(bound.group(1))
				if "worked out while it runs" in what:
					sentence += " " + WORKED_OUT
				found.append(sentence)
		if not found and self.lookOnly and not report.readOnly:
			found.append("This must only look, and these lines would change or start something. Write lines that only look.")
		return found, text

	def review(self, draft, index, text):
		"""What the model that reads again finds wrong, as one sentence, or "". Advice only."""
		piece = draft.pieces[index]
		one = getattr(self.params, "oneModel", False)
		try:
			self.modelCalls += 1
			verdict = self.watched(lambda: self.llm.json(
				self.reviewer, prompts.powershell(REVIEW_TASK, piece.job),
				f"This piece must: {uncut(piece.job)}\n" + "".join(f"The variable ${name} holds the full path of {what}.\n" for name, _p, what in draft.variables)
				+ f"The lines:\n```powershell\n{text}\n```\nDo the lines do that?", REVIEW_SCHEMA, maxTokens=120,
				reasoning=getattr(self.params, "reasoning", "off")), self.reviewer)
		except LLMError:
			return ""
		fault = " ".join(str(verdict.get("problem") or "").split())
		if not verdict.get("ok") and fault:
			self.emit("talk", (f"The model read these lines again and found a fault: {fault}" if one
				else f"The reviewing model found a fault in these lines: {fault}"))
			return fault
		return ""

	def _say(self, number, piece, asked="", wrote="", said=""):
		if self.sheet is None:
			return
		parts = [f"What it must do: {piece.job}"]
		if asked:
			parts += ["", "What the model is given, and nothing else:", "", "```text", asked, "```"]
		if wrote:
			parts += ["", "The lines:", "", "```powershell", wrote, "```"]
		if piece.tidied:
			parts += ["", "Corrected by plain code: " + " ".join(piece.tidied)]
		if said:
			parts += ["", f"Check: {said}"]
		try:
			self.sheet.section(f"PowerShell piece {number}", "\n".join(parts))
		except Exception as e:
			debuglog.error("pswriter", "The work sheet could not be written", e)

	def piece(self, draft, index, feedback=None):
		"""Write one piece: asked, corrected by plain code, checked alone, read again; up to the tries allowed.
		Raises Failed where no lines passed the checks."""
		piece = draft.pieces[index]
		number = index + 1
		asked = question(draft, index, self._notes(piece), feedback)
		system = prompts.powershell(FREE_TASK if draft.free else PIECE_TASK, piece.job)
		user = asked
		reviews = int(getattr(self.params, "codeReviews", 0) or 0)
		repairs = int(getattr(self.params, "codeRepairs", 1) or 0)
		found, text = [], ""
		for _attempt in range(repairs + 1):
			if self.cancel is not None and self.cancel.is_set():
				break
			self.modelCalls += 1
			try:
				answer = self.watched(lambda: self.llm.text(
					self.coder, system, user, maxTokens=500 if draft.free else 260,
					reasoning=getattr(self.params, "reasoning", "off"), temperature=0, code=True), self.coder)
			except LLMError as e:
				raise Failed(f"the {self._who()} gave no answer: {e}", number)
			piece.tidied = []
			before = text
			text = pstidy.plain(answer, piece.tidied)
			if _attempt and text == before and found:
				# The very same lines again: asking once more would bring them a third time.
				debuglog.log("pswriter", f"Piece {number}: the same lines were written again.")
				break
			found, text = self.problems(draft, index, text)
			if not found and reviews > 0:
				reviews -= 1
				fault = self.review(draft, index, text)
				if fault:
					found, piece.doubt = [fault], fault
			self._say(number, piece, asked, text, "passes." if not found else " ".join(found))
			debuglog.log("pswriter", f"Piece {number} ({piece.job!r}): {'passes' if not found else found}\n{text}")
			if not found:
				piece.text, piece.doubt = text, ""
				return
			self.emit("detail", f"Piece {number}: " + " ".join(found[:2]))
			user = (
				f"{asked}\nYou wrote:\n```powershell\n{text}\n```\nIt has these problems:\n"
				+ "\n".join(f"- {problem}" for problem in found[:3]) + "\nWrite the corrected lines, and only them.")
		# The checks decide: lines that pass every check are kept even where the review still doubts them.
		if text and piece.doubt:
			again, text2 = self.problems(draft, index, text)
			if not again:
				piece.text = text2
				return
		raise Failed(f"piece {number} ({uncut(piece.job)}) did not pass the checks", number, found)

	def write(self, draft, feedback=None):
		"""The whole script of a draft, with every piece written (or, after a round that failed, the piece that
		failed written again). Returns (script, which lines belong to which piece). Raises Failed."""
		again = feedback.piece if feedback is not None and feedback.piece else 0
		count = len(draft.pieces)
		for index, piece in enumerate(draft.pieces):
			number = index + 1
			if piece.text and feedback is None:
				continue
			if piece.text and again and number != again:
				continue
			if count > 1:
				self.emit("detail", f"The {self._who()} is writing piece {number} of {count}: {piece.job}.")
			self.piece(draft, index, feedback)
		return assemble(draft)
