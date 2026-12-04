# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - other ways before the user is asked, by plain code (docs/PLAN-small-steps.md, part S1). The owner said on
# 2026-12-04: "visionclaw must verify that each little step that the model did actually works and does what it must do
# before it moves onto the next step, if not, the model must try something else several times before asking the user
# what to do, and each time, test, verify, test, verify, and so on." Asked the same day, he chose that another way is
# tried by itself only where the read-back shows that everything is as it was ("Yes, if nothing changed"), and that how
# many ways are tried is chosen by the model and the computer: at least 3, up to 5, fewer where each try is slow ("By
# model and computer").
#
# A step is still tried again in its own form first (agent.runStep). After that, what went wrong is sorted by plain code
# (claw/errors.py), and its next action decides: a stop, a no, a fault, a refusal or access denied are never tried
# again; something that is busy is tried once more after a short wait; anything else gets another way, a job that the
# part's own words point to and that was not tried for it. Every way runs as every step does: its form, its tool, its
# read-back. No model decides that a step went well, and none decides that something changed or did not.
# No NVDA dependencies.

import re

from . import errors

# How many ways a part is tried, the first included, before the user is asked.
MIN_WAYS = 3
MAX_WAYS = 5
# Where nothing is known yet about how fast the model answers here.
USUAL_WAYS = 4
# How long one question to the model takes here (claw/pace.py, Pace.typical), in seconds: at most FAST, MAX_WAYS ways;
# at most SLOW, one fewer; longer, MIN_WAYS. A first number, not measured on a slow computer.
FAST = 8.0
SLOW = 30.0

# What comes after a failed step.
AGAIN = "again"  # the same step once more, after a short wait
OTHER = "other"  # another way for the part

# What a step's result carries beside its sentence where its read-back found its change not there (tools.Registry.call).
AS_IT_WAS = "asItWas"

# A tool's own sentence that says it looked again and found everything as it was. Kept narrow: only words that say that
# nothing was changed, done or left changed; never "could not", which says nothing about what was left.
_AS_IT_WAS = re.compile(
	r"\bnothing (?:was|has been|is) (?:changed|clicked|typed|pressed|moved|set|turned|chosen|opened|closed|done)\b"
	r"|\bso nothing (?:was )?changed\b|\bnothing changed\b|\b(?:it )?was put back(?: to| as)?\b"
	r"|\b(?:is|was|were) left as (?:it|they) (?:was|were)\b|\bno change was made\b",
	re.IGNORECASE)

# Jobs that have tries of their own and are never another way's: the PowerShell loop has its rounds and stop rules
# (claw/psloop.py), and a script that changes something is never tried again by itself.
OWN_TRIES = ("ps_look", "run_powershell", "ps_write", "ps_run")


def ways(usual):
	"""How many ways a part is tried, the first included, before the user is asked. usual: how long one question to the
	model takes here in seconds (Pace.typical), or None where nothing is known yet."""
	try:
		if usual is None:
			return USUAL_WAYS
		usual = float(usual)
	except (TypeError, ValueError):
		return USUAL_WAYS
	if usual <= FAST:
		return MAX_WAYS
	if usual <= SLOW:
		return MAX_WAYS - 1
	return MIN_WAYS


def after(result):
	"""What comes after a step that failed with this result: AGAIN, OTHER, or None where the user decides or nothing is
	tried again (a stop, a no, a fault, a refusal, access denied, something that took too long)."""
	found = errors.sort(result)
	if found.next in (errors.STOP, errors.ASK):
		return None
	if found.next == errors.RETRY:
		return AGAIN
	return OTHER


def asItWas(result, data, looksOnly, changesBefore, changesAfter):
	"""Whether a failed step left everything as it was, so that another way may be tried by itself: the tool only looks;
	or nothing was put on the list of changes while it ran, and its read-back found its change not there or its own
	sentence says that nothing was changed. Anything else is not known to be as it was."""
	if looksOnly:
		return True
	# Where the list of changes cannot be read, it is held against nothing: the read-back and the sentence still decide.
	if changesBefore is not None and changesAfter is not None:
		try:
			if int(changesAfter) != int(changesBefore):
				return False
		except (TypeError, ValueError):
			return False
	if isinstance(data, dict) and data.get(AS_IT_WAS):
		return True
	return bool(_AS_IT_WAS.search(str(result or "")))


def candidates(first, tried, hinted, available):
	"""The jobs another way may be, in order: the one the words point to first (first), then the others the words point
	to, in the order of the recipes; never one tried for the part, one with tries of its own, or one that is not here."""
	order = [name for name in available if name in hinted]
	if first in order:
		order.remove(first)
		order.insert(0, first)
	return [name for name in order if name not in tried and name not in OWN_TRIES]


def triedText(labels):
	"""The ways tried for a part, for the question to the user: "VisionClaw tried 3 ways: a; b; c." or ""."""
	labels = [str(label) for label in labels if label]
	if len(labels) < 2:
		return ""
	return f"VisionClaw tried {len(labels)} ways: " + "; ".join(labels) + "."
