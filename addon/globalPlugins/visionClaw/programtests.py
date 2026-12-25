# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The tests of one task of Goose's, from before the first change to what the user hears (claw/proving.py is the logic, prover.py runs the programs; docs/PLAN-tests.md).

Before a program that is there is changed, plain code writes down what it does. After every round that built it, it is worked again: what people do wrong with a program, the examples the user's model gave, the
examples kept from earlier tasks, what it did before the change, and the project's own tests. What is not right goes back to Goose, ROUNDS times; what is left then is said. No NVDA imports."""
import os
import time

from .claw import debuglog, languages, proving
from .prover import NotTried

ROUNDS = 2
# In place of a language: the finished file is what is tried, whatever it was written in.
PACKED = "packed"
# How many small questions one round puts to the model about results it did not expect.
MAX_ASKED = 6
# Faults that are not the program's own are passed on by their names, as claw/tools.py does.
_ON = ("Cancelled", "Declined", "EngineCancelled", "UserSaidNo")


def _key(result):
	"""What makes a fault the same one before and after a change: what was done and the kind of error, not its line."""
	return proving.asDone(result.check), result.fault.split(":")[0]


class Tests:
	"""make(): a new prover.Prover. folder: the project. words: what the person asked for. how: how the result comes about, or "". ask(system, user, schema, room): one small form for the user's model, or None.
	allowed(): whether the program may be started for this, asked once. kept: the examples of earlier tasks. changing: the program was there before this task. rounds: how often what is wrong goes back to Goose."""

	def __init__(self, make, folder, words, how="", ask=None, allowed=lambda: True, kept=(), changing=False, rounds=ROUNDS):
		self.make, self.folder, self.words, self.how, self.ask, self.allowed = make, folder, words, how, ask, allowed
		# An example of a program that says something about days is right on its own day only.
		self.today = time.strftime("%Y-%m-%d")
		self.kept, self.changing, self.left = [dict(item) for item in kept if item.get("day", self.today) == self.today], changing, rounds
		self.examples, self.old, self.older = None, [], set()
		self.outcome, self.ran, self.windowed = proving.Outcome(), False, False
		self._asked = {}

	# --- Before a change ---

	def before(self, ident, project, finished, cancel=None):
		"""What the program does before it is changed, tried twice: what is another answer each time says nothing afterwards."""
		if not self.allowed():
			return
		try:
			with self.make() as made:
				stage = made.stage(self.folder, ident, project, finished, "old")
				fault = stage.comes(cancel)
				if fault:
					return
				self.older = {_key(item) for item in stage.run(self._tries(stage), cancel) if item.fault}
				first = self._baseline(stage)
				one, two = stage.run(first, cancel), stage.run(first, cancel)
				self.old = [dict(a.check, said=a.came) for a, b in zip(one, two) if a.reached and b.reached and a.held and b.held and not a.fault and not b.fault and a.came == b.came]
		except NotTried as e:
			debuglog.log("build", f"The program was not tried before the change: {e}.")
		except Exception as e:
			_passOn(e)
			debuglog.error("build", "The program could not be tried before the change", e)

	@staticmethod
	def _tries(stage):
		return proving.lines() if stage.text else proving.tries(stage.there)

	@staticmethod
	def _baseline(stage):
		return [{"types": [value] * 12, "said_as": f"{value} typed", "by": proving.BEFORE} for value in ("10", "3")] if stage.text else proving.baseline(stage.there)

	# --- After a round ---

	def round(self, ident, project, finished, say, cancel=None):
		"""The program as it is now, tried. Returns what Goose is asked next, or ""."""
		if not self.allowed():
			return ""
		outcome = self.outcome = proving.Outcome()
		self.ran, again, bad = True, [], []
		say("VisionClaw tests the program now, where nobody sees or hears it.")
		try:
			with self.make() as made:
				own, said = made.own(self.folder, ident, cancel)
				outcome.own = own
				if own and own[1]:
					again.append(proving.ownTask(said))
				try:
					stage = made.stage(self.folder, ident, project, finished)
					fault = stage.comes(cancel)
					if fault:
						bad = [proving.Result({"steps": [], "said_as": "", "starts": True}, [], fault)]
					else:
						outcome.started = True
						bad = self._tried(stage, outcome, cancel)
				except NotTried as e:
					outcome.why = str(e)
		except Exception as e:
			_passOn(e)
			debuglog.error("build", "The program could not be tested", e)
			outcome.why = "something in VisionClaw's own test went wrong, which is written in its log"
			return ""
		debuglog.log("build", f"Tested: {outcome.text(project)} Not right: {[proving.wrong(item) for item in bad]}")
		if bad:
			again.insert(0, proving.task(bad))
		if again and self.left > 0:
			self.left -= 1
			say(("The test found something: " + proving.wrong(bad[0]) if bad else "Some of the program's own tests fail.") + " Goose corrects it now.")
			return "\n\n".join(again)
		outcome.wrong = bad
		return ""

	def packed(self, project, finished, say, cancel=None):
		"""The finished file of a program with a window whose source went through its tests, started and worked once: PyInstaller can leave out what a library loads only when it is asked for. The error it stops with, or ""."""
		if not self.ran or not self.outcome.started or not self.windowed:
			return ""
		say("VisionClaw starts the finished program once, where nobody sees it.")
		try:
			with self.make() as made:
				stage = made.stage(self.folder, PACKED, project, finished)
				fault = stage.comes(cancel)
				checks = [item.check for item in self.outcome.right if "steps" in item.check][:2] or self._baseline(stage)[:1] if not fault else []
				found = [fault] if fault else [item.fault for item in stage.run(checks, cancel) if item.fault]
		except NotTried as e:
			debuglog.log("build", f"The finished file was not tried: {e}.")
			return ""
		except Exception as e:
			_passOn(e)
			debuglog.error("build", "The finished file could not be tried", e)
			return ""
		debuglog.log("build", f"The finished file was tried: {found or 'no error'}")
		return found[0] if found else ""

	def _tried(self, stage, outcome, cancel):
		tries, self.windowed = self._tries(stage), not stage.text
		if self.examples is None:
			self.examples = self._examples(stage)
		mine = [check for check in self.kept if ("types" in check) == stage.text] + self.examples
		bad, faults, asked = [], set(), 0
		for item in stage.run(tries + mine, cancel) + (stage.run(self.old, cancel) if self.old else []):
			check = item.check
			if not item.reached or not item.held and not item.fault:
				self._drop(check)  # what it works is not there any more, or a field did not take what was typed: then nothing was tried
			elif item.right:
				if check.get("by") == proving.MODEL:
					outcome.right.append(item)
					outcome.kept += check in self.kept
				elif not check.get("by"):
					outcome.tried += 1
					outcome.kinds += [check["said_as"]] if check.get("said_as") else []
			elif item.fault:
				if self.changing and _key(item) in self.older:
					if _key(item)[1] not in {_key(other)[1] for other in outcome.older}:
						outcome.older.append(item)
				elif item.fault not in faults or check.get("by") == proving.MODEL and len(bad) < 3:
					faults.add(item.fault)
					bad.append(item)
			elif asked >= MAX_ASKED:
				self._drop(check)  # nobody said who is wrong, so nothing is claimed
			elif self._program(item, stage):
				asked += 1
				bad.append(item)
			else:
				asked += 1
				outcome.taken += check.get("by") == proving.MODEL
				self._drop(check)
		return bad

	def _drop(self, check):
		self.kept, self.old = [item for item in self.kept if item is not check], [item for item in self.old if item is not check]
		self.examples = [item for item in self.examples or () if item is not check]

	def _examples(self, stage):
		"""The model's own examples for this program, or none where it gives none."""
		if self.ask is None:
			return []
		source = stage.source if len(stage.source) <= 12000 else ""
		try:
			found = proving.checks(self.ask(*proving.form(stage.there, self.words, source, self.how)), stage.there)
		except Exception as e:
			_passOn(e)
			debuglog.error("build", "The model gave no examples for the test", e)
			return []
		debuglog.log("build", f"The model's examples: {[(proving.asDone(item), item['shows']) for item in found]}")
		if proving.aboutDays(self.words, stage.source):
			for item in found:
				item["day"] = self.today
		return found

	def _program(self, item, stage):
		"""Whether it is the program that is wrong where an example did not come out, as the user's model sees it; where nobody can be asked, a kept example holds and a new one does not."""
		check = item.check
		if self.ask is None:
			return check.get("by") == proving.BEFORE and not self.changing
		try:
			if check.get("by") == proving.BEFORE or check in self.kept and self.changing:
				before = check["said"] if "said" in check else [str(check.get("shows"))]
				return not self.ask(*proving.wasAsked(item, self.words, before)).get("asked")
			return self.ask(*proving.judgement(item, self.words, stage.source if len(stage.source) <= 12000 else "")).get(proving.WRONG_ONE) == proving.THE_PROGRAM
		except Exception as e:
			_passOn(e)
			debuglog.error("build", "The model did not say who is wrong", e)
			return False

	# --- Afterwards ---

	def keep(self):
		"""The examples that are kept for the next change: what came out right, and what is still wrong too."""
		found = [item.check for item in self.outcome.right + self.outcome.wrong if item.check.get("by") == proving.MODEL]
		return found[-proving.MAX_KEPT:]

	def text(self, project):
		return self.outcome.text(project) if self.ran else ""


def _passOn(error):
	if type(error).__name__ in _ON or isinstance(error, (KeyboardInterrupt, SystemExit)):
		raise error


def finishedOf(folder, ident, path=""):
	"""The built program a test starts, or "" where the source is what runs."""
	return "" if ident in (languages.PYTHON, languages.WEB, languages.NODE, languages.SHELL) or not path or not os.path.isfile(path) else path
