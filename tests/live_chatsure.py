# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The double-check of the chat's last answer with a real model (Group 8b, idea 17 of docs/PLAN-chatbot.md, claw/chatsure.py).

claims [held]: every part of tests/eval/sure-claims.json (to write from) or sure-claims-held.json (held out), true and false
ones, held against its document as the chat does it: plain code first, the model's small form for the rest. Printed for each:
what was found, by whom, and the line named. Counted: right where a true part is said to be there and any other is not; the
mistake that matters most, a part said to be there that is not, is counted on its own.

chat: whole turns through chattools.Session with a real model: documents the script makes are attached, a question asked,
"are you sure?" asked; an answer spoiled by the script with a wrong sentence, which must be found; a drawn picture; an answer
from what the model knows; a sum. Read every line. The log runs at Detailed in a folder of the script's own, deleted at the
end, and must hold nothing of the chat. Nothing goes online and nothing of the user's is opened.

	python -u tests/live_chatsure.py MODELS_FOLDER MODELID claims [held]
	python -u tests/live_chatsure.py MODELS_FOLDER MODELID chat
"""
import builtins
import os
import sys
import tempfile
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import eval_chatsure  # noqa: E402
from visionClaw.claw import catalog, chatsure, llm as llmModule, prompts, runtime  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402


def start(modelsFolder, modelId):
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	models = catalog.Catalog(modelsFolder)
	return models, runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)


def claims(modelsFolder, modelId, name):
	_models, rt = start(modelsFolder, modelId)
	llm = llmModule.LLM(rt, taskModule.Task("are you sure?"))
	right = falseYes = falseNo = total = byModel = 0
	took = []
	try:
		for document in eval_chatsure.load(name)["documents"]:
			sources = eval_chatsure.sourcesOf(document)
			every = chatsure.lines(sources)
			for case in document["claims"]:
				part = chatsure.look(case["claim"], sources, every)
				if part.verdict == chatsure.NEAR:
					shown = chatsure.linesFor(case["claim"], every, 3000)
					began = time.time()
					answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatsure.SYSTEM, chatsure.question(case["claim"], shown),
						chatsure.schema(shown), maxTokens=chatsure.TOKENS)
					took.append(time.time() - began)
					part = chatsure.withModel(part, answer, shown)
					byModel += 1
				total += 1
				wanted, got = case["expect"], part.verdict
				ok = (got == chatsure.YES) == (wanted == "yes")
				right += ok
				falseYes += got == chatsure.YES and wanted != "yes"
				falseNo += got != chatsure.YES and wanted == "yes"
				print(("ok    " if ok else "WRONG ") + f"{got:8}(wanted {wanted:7}) {'model' if part.byModel else 'plain'}  {case['claim']}\n"
					f"          {part.line.text if part.line else '-'}")
	finally:
		rt.shutdown() if hasattr(rt, "shutdown") else rt.stop()
	print(f"\n{name}: {right} of {total} right; {falseYes} said to be there that are not, {falseNo} said not to be there that are; "
		f"{byModel} by the model, {sum(took) / max(1, len(took)):.1f} s each")


LEASE = """# Lease for the flat at 12 Mill Lane

## Rent

The rent is 850 dollars a month. It is due on the first day of each month. After the fifth day a late fee of 25 dollars is added.

## Notice

Either side may end this lease by giving 30 days of notice in writing. An e-mail is enough.

## Pets

One small dog is allowed. Cats are not allowed, because the landlord is allergic to them.
"""


def chat(modelsFolder, modelId):
	import re
	import shutil
	import threading

	from PIL import Image, ImageDraw

	import winocr
	from live_chatphotos import Speaker, house, send
	from visionClaw import chattools
	from visionClaw.claw import busy, chatsure, debuglog
	from visionClaw.claw import speed as speedWords

	models, rt = start(modelsFolder, modelId)
	root = tempfile.mkdtemp(prefix="vc-live-chatsure-")
	logs = os.path.join(root, "logs")
	os.makedirs(logs)
	debuglog.start(logs, debuglog.DETAILED)
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	said, results, private = [], [], []

	def newSession(*paths):
		session = chattools.Session(plugin, said.append, Speaker, lambda function, *args: function(*args), model=modelId)
		session.ocr = winocr.lines
		if paths:
			ended = threading.Event()
			session.attach(list(paths), lambda turn: ended.set())
			ended.wait(300)
			session.thread.join(60)
		return session

	def ask(session, message, starts=(), has=(), hasNot=()):
		"""Sent as the user would; judged where something was written for it: how the answer begins, and words it has or not."""
		text, took = send(session, message)
		private.append(text)
		print(f"\n> {message}   ({took:.1f} s)\n" + "\n".join("  " + line for line in text.splitlines()))
		if starts or has or hasNot:
			low = text.lower()
			ok = (not starts or text.startswith(tuple(starts))) and all(word.lower() in low for word in has) and \
				not any(word.lower() in low for word in hasNot)
			results.append(ok)
			print("  [" + ("as wanted" if ok else f"MISS: wanted it to begin {starts}, to have {has}, not {hasNot}") + "]")
		return text

	try:
		path = os.path.join(root, "Lease.md")
		with open(path, "w", encoding="utf-8") as handle:
			handle.write(LEASE)
		print("=== An answer about a document")
		session = newSession(path)
		ask(session, "What does the lease say about pets, and when is the rent due?", has=("dog", "first"))
		ask(session, "are you sure?", starts=("Yes.",), has=("Looked up again in Lease.md",))
		print("\n=== The same answer, with two sentences spoiled by this script")
		turn = session.basis.turn
		turn.text = "One small dog is allowed. Cats are welcome too. The rent is due on the first day of the month. The rent is 950 dollars."
		ask(session, "are you sure about that?", starts=("Not all of it.",), has=("2 of 4", "Cats are welcome too.", "no 950", "850"))
		ask(session, "so are cats allowed or not?", has=("not",))
		print("\n=== A summary")
		ask(session, "summarize it")
		ask(session, "is that right?", starts=("Yes.", "Not all of it."), has=("Looked up again",))
		print("\n=== A picture")
		image = Image.new("RGB", (900, 600), (255, 255, 255))
		house(ImageDraw.Draw(image), image)
		picture = os.path.join(root, "House.png")
		image.save(picture)
		seen = newSession(picture)
		ask(seen, "what is in the picture?", has=("house",))
		ask(seen, "are you sure?", starts=("Yes.", "Not all of it."), has=("again",))
		seen.basis.turn.text = "The picture shows a house with a brown roof. A yellow sun is in the sky. A red car stands in front of the house."
		ask(seen, "double-check that", starts=("Not all of it.",), has=("2 of 3", "A red car stands"))
		print("\n=== What the model knows, and a sum")
		plain = newSession()
		ask(plain, "what is the capital of Australia?", has=("Canberra",))
		ask(plain, "are you sure?", has=("came from what the model knows", "search the web for"))
		ask(plain, "what is 17 times 23", has=("391",))
		ask(plain, "are you sure?", starts=("Yes: no model was asked.",))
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
	leaked = [text for text in private if len(text) > 25 and re.sub(r"\s+", " ", text)[:60] in written]
	shutil.rmtree(root, ignore_errors=True)
	print(f"\n{sum(results)} of {len(results)} answers as wanted; the log "
		+ (f"HELD {len(leaked)} answers of the chat" if leaked else "held nothing of the chat"))


def main():
	if len(sys.argv) < 4:
		print(__doc__)
		sys.exit(2)
	if sys.argv[3] == "claims":
		claims(sys.argv[1], sys.argv[2], "sure-claims-held" if "held" in sys.argv[4:] else "sure-claims")
	elif sys.argv[3] == "chat":
		chat(sys.argv[1], sys.argv[2])
	else:
		print(__doc__)


if __name__ == "__main__":
	main()
