# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""How long the first word takes and how fast the answer comes in a long chat with a long document (Phase 9 of
docs/PLAN-chatbot.md), with a real model through the chat's own turns, started as VisionClaw starts it:

	python -u tests/live_chatlong.py MODELS modelId [auto|vulkan|cpu]

The document is README.md, VisionClaw's user guide (about 80,000 words); the chat before it is made up by the script (a
dozen everyday questions and answers), so that the turns' share of what the model reads is full from the first question.
For each question: seconds until the first word is shown, words a second after it, how many tokens the engine had kept and
how many it read, all from the engine's own figures. Run it alone: another engine beside it makes the figures wrong.
"""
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

GUIDE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")
BEFORE = [(f"What should I know about {thing} before I begin?", (
	f"Begin small with {thing}. Give yourself a week to learn the first steps, write down what went well, and do a little on most "
	f"days rather than a lot on one. Ask somebody who has done it for years what they would leave out. Keep the things you need for "
	f"{thing} in one place, so that you do not lose time looking for them. After a month, look back at your notes and choose one part "
	f"to get better at. Most people stop because they try too much at once, not because {thing} is hard."))
	for thing in ("baking bread", "keeping bees", "learning Spanish", "knitting", "growing beans", "running", "chess", "singing",
		"woodwork", "photography", "cooking for guests", "walking in the hills")]
ASK = ("how do I turn off the status updates?", "what does pointer mode do?", "how do I give a program its own hotkey?",
	"thank you, now make that last answer shorter")


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, modelId = sys.argv[1], sys.argv[2]
	where = sys.argv[3] if len(sys.argv) > 3 else "auto"
	work = tempfile.mkdtemp(prefix="vc-livechatlong-")
	cat = catalog.Catalog(folder)
	entry = cat.get(modelId)
	if entry is None or not cat.isInstalled(entry):
		sys.exit(f"The model {modelId} is not in {folder}.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: {"backend": where, "visionModel": modelId, "coderModel": modelId})
	first = []

	class Speaker:
		def __init__(self, cancel, onFirst):
			self.onFirst = onFirst

		def feed(self, text):
			if text:
				first.append(time.monotonic())
				self.onFirst()

		def flush(self):
			pass

	plugin = types.SimpleNamespace(
		models=cat, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=work,
		workDir=os.path.join(work, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	session = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *args: function(*args), model=modelId)
	debuglog.start(os.path.join(work, "logs"), debuglog.OFF)

	def wait(start):
		done = threading.Event()
		del first[:]
		began = time.monotonic()
		refused = start(lambda turn: done.set())
		if refused:
			sys.exit(f"refused: {refused}")
		done.wait(900)
		return began, time.monotonic()
	try:
		print(f"{catalog.displayName(entry)}, {where}")
		began, ended = wait(lambda then: session.attach([GUIDE], then))
		print(f"attaching the guide: {ended - began:.1f} s, {len(session.files[0].pieces)} passages")
		for question, answer in BEFORE:
			session.conversation.add(chat.YOU, question)
			session.conversation.add(chat.VISIONCLAW, answer)
		for number, question in enumerate(ASK, 1):
			began, ended = wait(lambda then: session.send(question, "off", None, then))
			turn = session.conversation.turns[-1]
			said = len(turn.text.split())
			firstWord = (first[0] - began) if first else 0
			engine = "; ".join(
				f"kept {one['timings'].get('cache_n', 0)}, read {one['timings'].get('prompt_n', 0)} at "
				f"{one['timings'].get('prompt_per_second', 0):.0f} a second, wrote {one['timings'].get('predicted_n', 0)} at "
				f"{one['timings'].get('predicted_per_second', 0):.1f}"
				for one in session.record.speeds if isinstance(one, dict) and one.get("timings"))
			print(f"{number}. {question}\n   first sentence after {firstWord:.1f} s, whole after {ended - began:.1f} s, {said} words"
				+ (f", {said / (ended - first[0]):.1f} words a second after it" if first and ended - first[0] > 0.3 else ""))
			print("   " + (engine or speedWords.text(session.record).replace("\n", " | ")))
		print(f"where it ran: {getattr(rt, 'describePlaces', lambda: '')() or where}")
	finally:
		rt.stop()
		debuglog.stop()
		shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	main()
