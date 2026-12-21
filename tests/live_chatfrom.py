# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Going on in the chat from the description window and from the Ask window, with a real model (Group 8b, idea 15 of
docs/PLAN-chatbot.md). The script draws two pictures (a house with a sun and a tree, a stop sign), has each described by the
real model with the description window's own instructions, asks one question about it the way that window does, and then goes
on in the chat (chattools.Session.carry) as the button does. In the chat it asks, in a user's own words, about what the
picture shows, about what was said before, and for something written from it; then it goes on from a request of the Ask window
(its words and its answer are made up here) and asks what only that answer says.

Each answer is judged by plain code, by what was written before the script was first run: words of which the answer must have
one of each group. Every answer is printed whole: read them. The pictures are kept in memory only; VisionClaw's log runs at
Detailed in a folder of the script's own, deleted at the end, and the script checks that nothing of the chat reached it.
Windows' own OCR stands for NVDA's (tests/winocr.py). Nothing goes online and nothing is changed.

	python -u tests/live_chatfrom.py MODELS_FOLDER MODELID

Run it with the smallest and the largest model on the disk, one at a time on the graphics card."""
import builtins
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from PIL import Image, ImageDraw  # noqa: E402

from visionClaw import chattools, followup  # noqa: E402
from visionClaw.claw import busy, catalog, chatfrom, debuglog, prompts, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402
from visionClaw.engine import imageMessages, prepareImage  # noqa: E402

import winocr  # noqa: E402
from live_chatphotos import Speaker, house, send, stopSign  # noqa: E402

# Written before the script was first run: the description window's question for each picture, then what is asked in the
# chat, each with groups of words of which the answer must have one each.
PICTURES = [
	("house", house, "Is there a tree?", [
		("what colour is the roof?", [("brown", "dark", "maroon", "reddish")]),
		("what is in the sky?", [("sun",)]),
		("where is the tree, left or right of the house?", [("right",)]),
		# These two were added after the first run, which showed that such questions did not reach the picture.
		("what colour is the door?", [("brown", "dark")]),
		("is there a car?", [("no", "not", "isn")]),
		("write one cheerful sentence about it for my sister", [("house", "home", "cottage"), ("sun", "sunny", "tree", "sunshine", "bright")]),
	]),
	("sign", stopSign, "What shape is it?", [
		("read me the words in the picture", [("stop",)]),
		("what colour is the sign?", [("red",)]),
		("what should a driver do who sees this?", [("stop", "halt")]),
	]),
]
REQUEST, ANSWER = "make nvda speak a little faster", "The speech rate is now 63; it was 53."
REQUEST_ASKED = [
	("what was it before?", [("53",)]),
	("by how much did it change?", [("10", "ten")]),
	("is that a big change? answer in one sentence", [("small", "slight", "modest", "big", "noticeable", "moderate", "minor", "not", "yes", "no")]),
]


def main():
	if len(sys.argv) < 3:
		print(__doc__)
		sys.exit(2)
	modelsFolder, modelId = sys.argv[1], sys.argv[2]
	root = tempfile.mkdtemp(prefix="vc-live-chatfrom-")
	logs = os.path.join(root, "logs")
	os.makedirs(logs)
	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	models = catalog.Catalog(modelsFolder)
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	said, right, asked, private = [], 0, 0, []

	def newSession():
		session = chattools.Session(plugin, said.append, Speaker, lambda function, *args: function(*args), model=modelId)
		session.ocr = winocr.lines
		return session

	def ask(session, message, groups):
		nonlocal right, asked
		text, took = send(session, message)
		words = set(re.findall(r"[a-z]+|\d+", text.lower()))
		missing = [group for group in groups if not words & set(group)]
		asked += 1
		right += not missing
		private.append(text)
		print(f"\n> {message}   ({took:.1f} s)\n" + "\n".join("  " + line for line in text.splitlines()))
		print("  [" + ("as wanted" if not missing else f"MISS, none of {missing}") + "]")

	try:
		for name, painter, question, chat in PICTURES:
			image = Image.new("RGB", (900, 600), (255, 255, 255))
			painter(ImageDraw.Draw(image), image)
			jpeg = prepareImage(image, 768)
			prompt, system = prompts.part("detailed"), prompts.seeing()
			started = time.time()
			with debuglog.quiet():
				# The description window writes its description to the log, as it always did; here only the chat's own part is
				# looked at, so the log holds nothing of the picture unless the chat wrote it.
				described = rt.chat(VISION, imageMessages(jpeg, prompt, system), 600)
				start = imageMessages(jpeg, prompt, system) + [{"role": "assistant", "content": described}]
				answer = rt.chat(VISION, start + [{"role": "user", "content": question + followup.ANSWER}], followup.MAX_TOKENS)
			print(f"\n=== The {name}, described in the description window ({time.time() - started:.1f} s with one question)")
			print("  " + str(described).replace("\n", "\n  ") + f"\n  Question: {question}\n  Answer: {answer}")
			session = newSession()
			ended = threading.Event()
			refused = session.carry(chatfrom.fromDescription("the picture", described, [(question, answer)], image=image),
				lambda turn: ended.set(), after=0)
			ended.wait(300)
			session.thread.join(60)
			print(f"\n  Continue in chat: {refused or said[-1]}")
			for message, groups in chat:
				ask(session, message, groups)
		task = taskModule.Task(REQUEST)
		task.answer, task.state = ANSWER, taskModule.DONE
		session = newSession()
		session.carry(chatfrom.fromTask(task), after=0)
		session.thread.join(60)
		print(f"\n=== A request of the Ask window: {REQUEST}\n  {ANSWER}\n  Continue in chat: {said[-1]}")
		for message, groups in REQUEST_ASKED:
			ask(session, message, groups)
	finally:
		try:
			rt.shutdown() if hasattr(rt, "shutdown") else rt.stop()
		except Exception as e:
			print("stopping the engine:", e)
	debuglog.stop()
	written = ""
	for parent, _folders, names in os.walk(logs):
		for name in names:
			with open(os.path.join(parent, name), encoding="utf-8", errors="replace") as handle:
				written += handle.read()
	leaked = [text for text in private if len(text) > 25 and text[:60] in written]
	shutil.rmtree(root, ignore_errors=True)
	print(f"\n{right} of {asked} answers as wanted; the log " + (f"HELD {len(leaked)} answers of the chat" if leaked else
		"held nothing of the chat"))
	sys.exit(0 if right == asked and not leaked else 1)


if __name__ == "__main__":
	main()
