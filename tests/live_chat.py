# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The VisionClaw chat with a real model in the engine that comes with VisionClaw (Phase 1 of docs/PLAN-chatbot.md): a
conversation of ten turns through the chat's own turns (chattools.Session), with follow-ups that lean on what was said
("make it shorter", "which of those"), a table, an equation, a sum, a request to do something on the computer, and a
question about the first message. Every answer is printed whole with what would be spoken and how fast it was; plain
code checks a few things of each (never the subject), and that nothing of the chat reached VisionClaw's log, which runs
at Detailed in a folder of the script's own. Nothing is spoken, nothing on the computer is changed, and the conversation
is not saved. Read every answer.

	python -u tests/live_chat.py MODELS_FOLDER MODELID [MODELID ...]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card. VC_BACKEND=cpu runs the
model on the processor alone. VC_TURNS=N runs the first N turns."""
import builtins
import os
import shutil
import sys
import tempfile
import threading
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chat, debuglog, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

# (message, what plain code checks of the answer, as a function of the answer and the answers so far, with a name)
TURNS = (
	("Hi! In two sentences, what is a screen reader?", None),
	("Make it shorter.", ("shorter than the answer before", lambda answer, before: len(answer) < len(before[-1]))),
	("Give me a table of three screen readers for Windows and who makes each.", ("a Markdown table", lambda answer, before: "|" in answer)),
	("Which of those is free?", ("names NVDA", lambda answer, before: "nvda" in answer.lower())),
	("Write a haiku about braille.", None),
	("What is 17 times 23? Show the working.", ("391", lambda answer, before: "391" in answer)),
	("Write the quadratic formula.", ("an equation", lambda answer, before: "sqrt" in answer or "√" in answer or "\\pm" in answer)),
	("Save this file to my desktop.", None),
	("What did I ask you first?", ("the first question", lambda answer, before: "screen reader" in answer.lower())),
	("Sum up our conversation in three short bullet points.", None),
)
THOUGHTS = ("<think>", "</think>", "<|channel>", "<channel|>")


def run(folder, modelId, logFolder):
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	cat = catalog.Catalog(folder)
	entry = cat.get(modelId)
	if entry is None or not cat.isInstalled(entry):
		print(f"{modelId}: not on this computer, skipped.")
		return []
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	spoken, said = [], []

	class Speaker:
		def __init__(self, cancel, onFirst):
			self.onFirst = onFirst

		def feed(self, text):
			if text:
				self.onFirst()
				spoken.append(text)

		def flush(self):
			pass

	plugin = types.SimpleNamespace(
		models=cat, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=logFolder,
		clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	session = chattools.Session(plugin, said.append, Speaker, lambda function, *args: function(*args), model=modelId)
	problems, answers = [], []
	count = int(os.environ.get("VC_TURNS", len(TURNS)))
	print(f"\n===== {catalog.displayName(entry)} =====")
	try:
		for number, (message, test) in enumerate(TURNS[:count], 1):
			del spoken[:]
			started = time.time()
			done = threading.Event()
			refused = session.send(message, "auto", None, lambda turn: done.set())
			if refused:
				problems.append(f"turn {number}: refused: {refused}")
				continue
			done.wait(900)
			seconds = time.time() - started
			turn = session.conversation.turns[-1]
			print(f"\n--- Turn {number}: {message}  ({seconds:.1f} s, {turn.state})")
			print(turn.shown())
			print("  [spoken] " + " ".join("".join(spoken).split()))
			print("  [speed] " + speedWords.text(session.record).replace("\n", " | "))
			if said:
				print("  [said] " + " | ".join(said))
				del said[:]
			if turn.state != chat.DONE or not turn.text.strip():
				problems.append(f"turn {number}: no answer ({turn.state})")
			if any(mark in turn.text for mark in THOUGHTS):
				problems.append(f"turn {number}: a thought in the answer")
			if test is not None and turn.text and not test[1](turn.text, answers):
				problems.append(f"turn {number}: not {test[0]}")
			if turn.added:
				print(f"  [added by plain code] {turn.added}")
			answers.append(turn.text)
		notes = [note for _upTo, note in session.conversation.notes]
		if notes:
			print("\n  [notes in place of early turns] " + " | ".join(note or "(none)" for note in notes))
	finally:
		rt.stop()
	return problems


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, models = sys.argv[1], sys.argv[2:]
	logFolder = tempfile.mkdtemp(prefix="vc-livechat-")
	problems = []
	try:
		debuglog.start(os.path.join(logFolder, "logs"), debuglog.DETAILED)
		for modelId in models:
			problems += [f"{modelId}: {problem}" for problem in run(folder, modelId, logFolder)]
		debuglog.log("test", "AFTER-THE-CHAT")
		text = open(debuglog.path(), encoding="utf-8").read()
		leaked = [word for word in ("screen reader", "haiku", "quadratic", "bullet") if word in text.lower()]
		if leaked:
			problems.append(f"in VisionClaw's log: {leaked}")
		print(f"\nVisionClaw's log at Detailed held {len(text.splitlines())} lines, none with the chat's words." if not leaked else "")
	finally:
		debuglog.stop()
		shutil.rmtree(logFolder, ignore_errors=True)
	print("\n" + ("\n".join(problems) if problems else "Every check passed. Read every answer."))


if __name__ == "__main__":
	main()
