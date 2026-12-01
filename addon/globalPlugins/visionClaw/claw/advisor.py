# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the advisor: a second opinion for a loop that writes and runs PowerShell (docs/skillschain.md,
# Part 03, section 7; Phase 4 of the plan). The idea is SmallClaw's (XposeMarket, MIT: src/orchestration/SKILL.md,
# a secondary advisor with the modes planner and rescue, which "advises only"), written anew in Python.
#
# The other model is asked in one small form what to do next: before the first round of a script a model writes
# (planner), and after rounds that failed (rescue), never again within GAP rounds. It runs nothing and writes no
# code. What it says is advice and may be wrong, so plain code checks it before the writer is shown it:
#   - a hint that holds code (a pipe, a semicolon, a dollar, braces, a backtick, an equals sign) is dropped, so
#     that the writer is never handed a line to copy;
#   - a hint that names a command, as Verb-Noun, which is not on this computer is dropped;
#   - at most MAX_HINTS short sentences are kept.
# With one model chosen for both jobs it is the same model, asked in another way, and it is never called another
# model (policy.roleName). The very smallest models are not asked: they cannot tell what would help.
#
# Whether the advice helps is a question for measuring (tests/live_powershell.py loop, VC_ADVISOR): until it is
# shown to, the planner mode is off (PLANNER_ON) and only the rescue after failed rounds is asked.
# No NVDA dependencies.

import re

from . import debuglog

PLANNER, RESCUE = "planner", "rescue"
# Not again within this many rounds; rounds that must have failed before a rescue; hints kept.
GAP = 3
FAILED_FIRST = 2
MAX_HINTS = 2
HINT_CHARS = 160
# Asked before the first round only where measuring has shown that it helps.
PLANNER_ON = False

ACTIONS = (
	"use another command", "do it in fewer steps", "name the place exactly as given", "ask for less at once",
	"look more widely", "check that something was found before using it", "ask the user", "stop")

SCHEMA = {"type": "object", "properties": {
	"next_actions": {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "string", "enum": list(ACTIONS)}},
	"hints": {"type": "array", "maxItems": MAX_HINTS, "items": {"type": "string", "maxLength": HINT_CHARS}},
	"stop_doing": {"type": "string", "maxLength": HINT_CHARS},
	"risk_note": {"type": "string", "maxLength": HINT_CHARS},
}, "required": ["next_actions", "hints", "stop_doing", "risk_note"]}

_HEAD = (
	"You advise on a short Windows PowerShell 5.1 script for VisionClaw, an assistant inside the NVDA screen reader "
	"for a blind person. You run nothing and you write no code: you say in plain words what would help. ")
SYSTEMS = {
	PLANNER: _HEAD + (
		"A script is about to be written for what the user asked. Say which kind of command fits and what to watch "
		"out for. Name a command only by its name. Each hint is one short sentence without any code."),
	RESCUE: _HEAD + (
		"Scripts written for what the user asked have failed. You are told what was tried and what went wrong. Say "
		"what to do differently, and what to stop doing. Name a command only by its name. Each hint is one short "
		"sentence without any code."),
}

_CODE = re.compile(r"[|;${}`=<>]|\(\s*\)|\\\\")
_CMDLET = re.compile(r"\b[A-Z][a-z]+-[A-Z][A-Za-z0-9]{1,40}\b")


class Advice:
	"""What the advisor said, after plain code's check. actions: what to do next, of ACTIONS. hints: short
	sentences. stop: what to stop doing, or "". risk: what could go wrong, or "". dropped: what was left out."""

	def __init__(self, actions=(), hints=(), stop="", risk="", dropped=()):
		self.actions, self.hints, self.stop, self.risk, self.dropped = list(actions), list(hints), stop, risk, list(dropped)

	def __bool__(self):
		return bool(self.hints or self.stop or self.actions)

	@property
	def stops(self):
		"""Whether it advises to stop, or to ask the user: then the loop asks the user sooner."""
		return bool(self.actions) and self.actions[0] in ("ask the user", "stop")

	def text(self, oneModel=False):
		"""What the writer is told, as advice that may be wrong. One model for both jobs is not called another."""
		parts = [hint if hint.endswith((".", "!", "?")) else hint + "." for hint in self.hints]
		if self.stop:
			parts.append("Stop doing this: " + (self.stop if self.stop.endswith(".") else self.stop + "."))
		if not parts:
			return ""
		who = "Advice from a second reading of what went wrong" if oneModel else "Advice from the other model"
		return f"{who}, which may be wrong: " + " ".join(parts)


def _sentence(text):
	return " ".join(str(text or "").split())


def checked(answer, has=None):
	"""An Advice from a model's form, with what plain code does not let through taken out. has(name): whether a
	command of that name is on this computer; None where that is not known, and then names are not checked."""
	answer = answer if isinstance(answer, dict) else {}
	actions = [action for action in answer.get("next_actions") or () if action in ACTIONS][:2]
	kept, dropped = [], []

	def passes(text):
		if not text or len(text) < 8:
			return False
		if _CODE.search(text):
			dropped.append(f"it holds code: {text}")
			return False
		if has is not None:
			for name in _CMDLET.findall(text):
				if not has(name):
					dropped.append(f"it names {name}, which is not on this computer: {text}")
					return False
		return True

	for hint in answer.get("hints") or ():
		hint = _sentence(hint)[:HINT_CHARS]
		if passes(hint) and hint not in kept and len(kept) < MAX_HINTS:
			kept.append(hint)
	stop = _sentence(answer.get("stop_doing"))[:HINT_CHARS]
	stop = stop if passes(stop) else ""
	risk = _sentence(answer.get("risk_note"))[:HINT_CHARS]
	risk = risk if passes(risk) else ""
	return Advice(actions, kept, stop, risk, dropped)


class Advisor:
	"""ask(system, user, schema): puts one form to the model that advises and returns its answer as a dictionary,
	or raises; has(name): whether a command is on this computer, or None. small: the model is one of the very
	smallest and is not asked. oneModel: one model does both jobs."""

	def __init__(self, ask, has=None, small=False, oneModel=False, planner=None):
		self.ask, self.has, self.small, self.oneModel = ask, has, bool(small), bool(oneModel)
		self.planner = PLANNER_ON if planner is None else bool(planner)
		self.last = None
		self.asked = 0

	def due(self, mode, rounds, failed):
		"""Whether the advisor is asked now. rounds: how many rounds there were. failed: how many of them failed."""
		if self.small or self.ask is None:
			return False
		if self.last is not None and rounds - self.last < GAP:
			return False
		if mode == PLANNER:
			return self.planner and rounds == 0
		return failed >= FAILED_FIRST

	def advise(self, mode, request, rounds=0, tried=""):
		"""An Advice, or None where the model gave none. tried: what was tried and what went wrong, in plain code's
		own words (no script of an earlier round is shown to it more than once). A fault here is no fault of the
		request: advice is only advice."""
		self.last = rounds
		self.asked += 1
		user = f"The user asked: \"{request}\""
		if tried:
			user += f"\nWhat was tried, and what went wrong:\n{tried}"
		user += "\nWhat would help?"
		try:
			answer = self.ask(SYSTEMS[mode], user, SCHEMA)
		except Exception as e:
			if type(e).__name__ in ("Cancelled", "Stalled"):
				raise
			debuglog.error("advisor", "The advisor gave no answer", e)
			return None
		advice = checked(answer, self.has)
		debuglog.log("advisor", (
			f"Advice ({mode}): actions {advice.actions}, hints {advice.hints}, stop doing {advice.stop!r}, risk {advice.risk!r}"
			+ (f"; left out: {advice.dropped}" if advice.dropped else "")))
		return advice if advice else None
