# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what went wrong, sorted by plain code. When a tool, a program or a script says that something did
# not work, what it says is sorted into a category, and the category says four things: how sure that is, a plain
# sentence for the user, a hint in general words for the model that tries again, and what to do next. A model is
# never asked what kind of error something is, and what cannot be sorted keeps its own first line: an error is
# never explained away.
#
# The shape is SmallClaw's (XposeMarket, MIT: src/gateway/error-categorizer.ts, a category with a confidence and a
# sentence for the user; src/gateway/retry-strategy.ts, waits that grow), written anew in Python for what
# VisionClaw meets. The categories here are the ones every tool can meet; a tool with errors of its own, as the
# PowerShell runner will have, gives its own categories to sort() in the same shape.
#
# A hint is read by a model after a failure, so it says what is needed in general words and never holds an
# example: a small model copies an example as if it were the answer.
# No NVDA dependencies.

import re
import threading

# What to do next.
RETRY = "retry"          # the same again after a short wait: it may pass by itself
CORRECT = "correct"      # the model corrects what it filled in, with the hint
OTHER_WAY = "other way"  # another way to the same end, chosen by plain code
ASK = "ask"              # the user decides
STOP = "stop"            # never tried again by itself
NEXT = (RETRY, CORRECT, OTHER_WAY, ASK, STOP)

UNKNOWN = "unknown"
# A category is taken only when it is at least this sure.
LEAST = 0.6


class Category:
	"""One kind of error. name: a few words with hyphens, as it is written to the log and counted.
	patterns: (regular expression, how sure a match is, from 0 to 1) pairs, matched without regard to case.
	sentence: what the user is told, a whole plain sentence. hint: what the model that tries again is told, in
	general words, without an example; "" where a model can do nothing about it. next: one of NEXT."""

	__slots__ = ("name", "patterns", "sentence", "hint", "next")

	def __init__(self, name, patterns, sentence, hint="", next=CORRECT):
		if next not in NEXT:
			raise ValueError(f"{next!r} is no next action")
		self.name = name
		self.patterns = tuple((re.compile(pattern, re.IGNORECASE), float(sure)) for pattern, sure in patterns)
		self.sentence = sentence
		self.hint = hint
		self.next = next

	def sure(self, text):
		"""How sure it is that a text is an error of this kind: the surest pattern that matches, or 0."""
		return max((sure for pattern, sure in self.patterns if pattern.search(text)), default=0.0)

	@property
	def transient(self):
		"""Whether the same thing may work a moment later without anything being changed."""
		return self.next == RETRY


class Sorted:
	"""An error after sorting. category: the Category's name, or UNKNOWN. first: the error's own first line.
	For an unknown error the sentence is that first line, the hint is empty and the next action is CORRECT: the
	model is shown the error as it is, as before there were categories."""

	__slots__ = ("category", "confidence", "sentence", "hint", "next", "first")

	def __init__(self, category, confidence, sentence, hint, next, first):
		self.category, self.confidence, self.sentence = category, confidence, sentence
		self.hint, self.next, self.first = hint, next, first

	@property
	def known(self):
		return self.category != UNKNOWN

	@property
	def transient(self):
		return self.next == RETRY

	def __repr__(self):
		return f"Sorted({self.category}, {self.confidence:.2f}, next={self.next})"


# How a result begins where the user said no, or chose none of what was offered: an answer, not a step that did not work. Such a step is done, nothing more is asked, and the answer says it.
NO = ("You said no", "You chose none")


def isNo(text):
	return str(text or "").startswith(NO)


# The categories every tool can meet, the more telling first: among equally sure ones the earlier wins.
GENERAL = (
	Category("stopped-by-user", (
		(r"^\W*stopped\.?\W*$|\bthe user stopped\b|\bwas stopped by (?:you|the user)\b|\byou stopped (?:it|this|the)\b", 0.95),
	), "You stopped it.", next=STOP),
	Category("said-no", (
		(r"^\W*you (?:said no|chose none)\b|\bthe user said no\b|\bcancelled\. nothing was changed\b", 0.95),
		(r"\b(?:was|were) (?:declined|not confirmed) by (?:you|the user)\b", 0.8),
	), "You said no, so it was not done.", next=STOP),
	Category("fault", (
		(r"\ba fault inside visionclaw\b", 0.95),
	), "A fault inside VisionClaw stopped this step. Where it happened is written in VisionClaw's log.", next=STOP),
	Category("refused", (
		(r"\bvisionclaw (?:does not|never|will not|won't|cannot|refuses to|is not allowed to)\b", 0.85),
		(r"\b(?:is|was|are|were) refused\b|\bis not allowed\b|\bnot permitted by visionclaw\b", 0.8),
	), "VisionClaw does not do this, by one of its own rules.",
		"This is not done at all, whatever is filled in. Do not try it again in another form.", STOP),
	Category("access-denied", (
		(r"\baccess (?:is|was|to .{1,120} is) denied\b|\bpermission denied\b|\bunauthorizedaccess", 0.95),
		(r"\brequires? (?:elevation|administrator)\b|\bnot (?:have|enough) (?:permission|rights|privileges?)\b"
			r"|\boperation (?:is )?not permitted\b|\bneeds? administrator\b", 0.9),
	), "Windows did not allow it: this needs rights that were not given.",
		"It was not allowed. The same thing in another form is not allowed either.", STOP),
	Category("in-use", (
		(r"\bbeing used by another process\b|\bsharing violation\b|\bis locked\b|\bfile is in use\b", 0.95),
		(r"\b(?:device|resource|drive) (?:is )?(?:busy|not ready)\b|\bin use by\b|\btry again (?:later|in a moment)\b", 0.8),
	), "Something else is using it right now.", next=RETRY),
	Category("network", (
		(r"\b(?:could not|cannot|unable to|failed to) (?:connect|resolve|reach)\b|\bname (?:or service )?(?:could not be|not) "
			r"(?:resolved|known)\b|\bconnection (?:was )?(?:refused|reset|aborted|closed|timed out)\b|\bno internet\b"
			r"|\bnetwork (?:is )?unreachable\b|\bgetaddrinfo failed\b", 0.9),
	), "The connection did not work.", next=RETRY),
	Category("timeout", (
		(r"\btimed out\b|\btime-?out\b|\btook too long\b|\bdid not (?:answer|finish|respond) in time\b", 0.85),
	), "It took too long and was ended.",
		"It did not finish in time. Ask for less at once.", ASK),
	Category("missing-tool", (
		(r"\bis not (?:installed|on this computer)\b|\bhas not been (?:installed|downloaded)\b", 0.85),
		(r"\b(?:program|tool|command|module|add-?on) .{0,80}\b(?:was|is|could) not (?:be )?found\b", 0.75),
	), "Something this needs is not on this computer.",
		"What this needs is not there. Use something that is there.", OTHER_WAY),
	Category("bad-form", (
		(r"^\W*the form is missing\b|^\W*there is no tool called\b", 0.95),
		(r"\b(?:is|was) not (?:one of|a (?:valid|whole )?number|valid)\b|\bmust be (?:a |an |one of )"
			r"|\bneeds? (?:a|an) (?:number|id|name|value)\b|\bcopy (?:it|an? \w+|the \w+) (?:exactly )?from\b"
			r"|\bnot among the\b|\bunknown (?:value|option|choice|id)\b", 0.8),
	), "The step was filled in with something it cannot use.",
		"A field holds something that is not allowed there. Fill in only what the results so far name, copied exactly.",
		CORRECT),
	Category("not-found", (
		(r"\bno such (?:file|folder|directory|path|key|item|setting|command|window|program)\b"
			r"|\b(?:path|file|folder|directory|item)\b.{0,160}\b(?:does not exist|doesn't exist|was not found|could not be found|"
			r"cannot be found|not found)\b|\bcannot find (?:path|the (?:file|path|drive))\b", 0.9),
		(r"\b(?:does not exist|doesn't exist|was not found|could not be found|is not there|no .{1,60} (?:is|was) found)\b"
			r"|\bthere is no\b|\bnothing (?:is )?called\b|\bno (?:command|setting|item|window|program) (?:matches|fits|is called)\b",
			0.75),
	), "What was named is not there.",
		"What was named does not exist. Use only a name that the results so far show, copied exactly.", OTHER_WAY),
	Category("nothing-found", (
		(r"^\W*nothing was found\b|^\W*no text was found\b|\bfound nothing\b|\bno results?\b|\bnothing (?:fits|matches)\b"
			r"|^\W*$", 0.8),
	), "Nothing was found.",
		"Nothing came back. Ask more widely, with fewer words.", OTHER_WAY),
	Category("too-much", (
		(r"\btoo (?:many|much|long|large|big)\b|\bmore than .{1,40} (?:fit|allowed|can be)\b|\bexceeds? the\b", 0.75),
	), "More came back than can be used at once.",
		"Too much came back. Ask more narrowly.", CORRECT),
)


def firstLine(text):
	"""The first line of an error that says something, as it is."""
	for line in str(text or "").splitlines():
		line = " ".join(line.split())
		if line:
			return line
	return ""


def sort(text, categories=GENERAL, least=LEAST):
	"""Which category an error is, as a Sorted. text: what the tool, the program or the script said.
	categories: those to choose among, the more telling first; a tool's own come before GENERAL.
	An error no category fits at least `least` sure is UNKNOWN and keeps its own first line as its sentence."""
	text = str(text or "")
	first = firstLine(text)
	best, sure = None, 0.0
	for category in categories:
		found = category.sure(text)
		if found > sure:
			best, sure = category, found
	if best is None or sure < least:
		return Sorted(UNKNOWN, 0.0, first, "", CORRECT, first)
	return Sorted(best.name, sure, best.sentence, best.hint, best.next, first)


def named(name, categories=GENERAL):
	"""The category of a name, or None."""
	for category in categories:
		if category.name == name:
			return category
	return None


# --- Trying again after a short wait ---

# How long the first wait is, how much longer each next one, the longest, and how often at most.
WAIT_FIRST = 0.5
WAIT_GROWS = 2.0
WAIT_MOST = 4.0
MAX_WAITS = 3


def waits(most=MAX_WAITS, first=WAIT_FIRST, grows=WAIT_GROWS, longest=WAIT_MOST):
	"""The waits before each new try of something that may pass by itself, in seconds: few, growing, bounded."""
	found, wait = [], first
	for _again in range(max(0, int(most))):
		found.append(min(wait, longest))
		wait *= grows
	return found


def pause(cancel, seconds):
	"""Wait before a new try, and leave at once when the request is stopped. cancel: the task's cancel event.
	Returns False when it was stopped, so that the caller ends instead of trying again. Without a cancel event
	the wait is still a wait, on an event of its own that nobody sets."""
	return not (cancel if cancel is not None else threading.Event()).wait(max(0.0, float(seconds)))
