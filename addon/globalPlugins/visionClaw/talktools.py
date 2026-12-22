# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - plain talk in the Ask window (claw/talk.py says why and what the words ask): the user's model answers, and what it
# says about the world is said to be from what it knows. A sum is worked out by plain code. The last few turns of a talk are kept
# in memory while NVDA runs, so that "another one" and "why is that funny" go on with it; never on the disk.

import time

from .claw import arithmetic, debuglog, goose, llm, lookup, prompts, talk
from .claw.catalog import VISION
from .claw.tools import VERBATIM, ToolError

ANSWER_TOKENS = 1200


def register(add, plugin, text):
	plugin.talkTurns = []

	def answer(task, asked):
		words = " ".join(str(asked or getattr(task, "request", "") or "").split())
		if not words:
			raise ToolError("The request says nothing.")
		if talk.programs(words):
			raise ToolError(talk.CODE_NAMED if goose.ready() else talk.CODE)
		expression = arithmetic.fromWords(words)
		if expression:
			try:
				return arithmetic.answer(expression)[0]
			except arithmetic.CalcError as e:
				debuglog.log("talk", f"The sum in {words!r} could not be worked out: {e}")
		changing = talk.changing(words)
		if changing:
			return changing
		now, private = time.monotonic(), debuglog.isPrivate()
		turns = [turn for turn in plugin.talkTurns if now - turn[0] < talk.SECONDS and talk.goesOn()][-talk.TURNS:]
		messages = [{"role": "system", "content": prompts.speaking(talk.TASK)}]
		for _when, said, answered in turns:
			messages += [{"role": "user", "content": said}, {"role": "assistant", "content": answered}]
		messages.append({"role": "user", "content": words})
		said = llm.LLM(plugin.runtime, task).converse(VISION, messages, maxTokens=ANSWER_TOKENS).strip()
		if not said:
			raise ToolError("Your model gave no answer.")
		label = talk.label(words)
		if label and llm.keysNotFound(said, [words]):
			# A question about the world whose answer names keys is one about a program after all: the model made them up.
			debuglog.log("talk", f"The answer named keys that nothing looked up has, so it is not said: {said}")
			raise ToolError(f"{lookup.NOTHING} that on this computer, and your model's own answer named keys that nobody can check, so it is not said.")
		if not private:
			plugin.talkTurns = (turns + [(now, words, said)])[-talk.TURNS:]
		return " ".join(part for part in (said, label) if part)

	add(talk.TOOL, "talk with the user, write a text for them, or answer a question about the world from what the model knows; nothing on the computer is looked at or changed",
		answer, {"asked": text("what the user said, in their own words", maxLength=2000, auto=True)}, looks=True, title="Answering", tell=VERBATIM)
