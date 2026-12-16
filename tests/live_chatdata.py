# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Spreadsheets and calculations in the VisionClaw chat with a real model (Phase 4 of docs/PLAN-chatbot.md): every message of
an evaluation set (tests/eval/chat-data.json, or chat-data-held.json with VC_SET=chat-data-held) sent through the chat's own
turns (chattools.Session) about tables the script makes in a folder of its own (tests/databuild.py). For each document a new
chat is begun and the document attached as the user would; the messages with no document are sent in a chat of their own.
Plain code judges every answer with tests/answercheck.py: what it must say, what it must never say, and the cells it must
name. Each answer is printed whole with how it was answered (plain code alone, the model filling in a small form and plain
code working it out, or the model in words), how long it took, and what the model wrote in its form. VisionClaw's log runs
at Detailed in the script's folder, and the script checks that none of the tables' words reached it. Nothing is spoken,
nothing on the computer is changed, no file of the user's is read. Read every answer.

	python -u tests/live_chatdata.py MODELS_FOLDER MODELID [MODELID ...]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card. VC_BACKEND=cpu runs the
model on the processor alone; VC_ONLY=s1,s2 runs only those items."""
import builtins
import json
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

import answercheck  # noqa: E402
import databuild  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chat, chatdata, debuglog, documents, llm, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

THOUGHTS = ("<think>", "</think>", "<|channel>", "<channel|>")


def run(folder, modelId, logFolder, docs, found):
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	cat = catalog.Catalog(folder)
	entry = cat.get(modelId)
	if entry is None or not cat.isInstalled(entry):
		print(f"{modelId}: not on this computer, skipped.")
		return [], 0, 0, {}
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	said = []

	class Speaker:
		def __init__(self, cancel, onFirst):
			self.onFirst = onFirst

		def feed(self, text):
			if text:
				self.onFirst()

		def flush(self):
			pass

	plugin = types.SimpleNamespace(
		models=cat, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=logFolder,
		workDir=os.path.join(logFolder, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	session = chattools.Session(plugin, said.append, Speaker, lambda function, *args: function(*args), model=modelId)
	problems, right, total, ways = [], 0, 0, {}
	only = set(filter(None, os.environ.get("VC_ONLY", "").split(",")))
	print(f"\n===== {catalog.displayName(entry)} =====")
	# What the model wrote in its small forms, printed with each answer.
	forms = []
	original = llm.LLM.json

	def recording(self, role, system, user, schema, *args, **kwargs):
		answer = original(self, role, system, user, schema, *args, **kwargs)
		forms.append(answer)
		return answer

	llm.LLM.json = recording
	try:
		groups = [(key, docs[key]) for key in docs] + [("", None)]
		for key, path in groups:
			items = [item for item in found["items"] if (item["doc"] or "") == key and (not only or item["id"] in only)]
			if not items:
				continue
			session.newChat()
			if path is not None:
				done = threading.Event()
				session.attach([path], lambda turn: done.set())
				done.wait(300)
				print(f"\n##### {os.path.basename(path)}\n  [attached] " + " | ".join(said))
			else:
				print("\n##### No file attached")
			del said[:]
			for item in items:
				kind, _detail = chat.wish(item["ask"])
				if kind != chat.TALK:
					print(f"\n--- {item['id']} {item['ask']!r}: a command of the window, not asked here.")
					continue
				del forms[:]
				calc = chatdata.wish(item["ask"], session.files, session._reading())
				started = time.time()
				finished = threading.Event()
				refused = session.send(item["ask"], "auto", None, lambda turn: finished.set())
				if refused:
					problems.append(f"{item['id']}: refused: {refused}")
					continue
				finished.wait(900)
				seconds = time.time() - started
				turn = session.conversation.turns[-1]
				answer, state, added = turn.shown(), turn.state, turn.added
				asked = bool(session.record and session.record.speeds)
				if not asked:
					how = "plain code"
				elif calc is not None and forms and answer.startswith(("Read with the model's help", "Worked out by VisionClaw")):
					how = "the model's form, worked out by plain code"
				elif calc is not None and calc.kind == chatdata.FORMULA:
					how = "plain code, explained by the model"
				elif calc is not None and forms:
					how = "the model in words, after its form"
				else:
					how = "the model in words"
				ways[how] = ways.get(how, 0) + 1
				total += 1
				sources = [item["ask"]] + [one.doc.text() for one in session.files]
				wrong = [f"{rule}: {what}" for rule, what in answercheck.judge(answer, sources, item)
					if rule != answercheck.MARKDOWN]
				for group in item.get("cells", ()):
					if not any(answercheck.has(answer, ref) for ref in group):
						wrong.append(f"no cell: {' or '.join(group)}")
				if state != chat.DONE:
					wrong.append(f"ended {state}")
				if any(mark in answer for mark in THOUGHTS):
					wrong.append("a thought in the answer")
				print(f"\n--- {item['id']} {item['ask']!r} ({item['kind']}, answered by {how}, {seconds:.1f} s)")
				print(answer)
				if forms:
					print("  [the model's forms] " + " | ".join(json.dumps(one, ensure_ascii=False) for one in forms))
				if added:
					print(f"  [added by plain code] {added}")
				if said:
					print("  [said] " + " | ".join(said))
					del said[:]
				if session.record and session.record.speeds:
					print("  [speed] " + speedWords.text(session.record).replace("\n", " | "))
				if wrong:
					print("  [WRONG] " + "; ".join(wrong))
					problems.append(f"{item['id']}: " + "; ".join(wrong))
				else:
					right += 1
	finally:
		llm.LLM.json = original
		rt.stop()
	return problems, right, total, ways


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, models = sys.argv[1], sys.argv[2:]
	name = os.environ.get("VC_SET", "chat-data")
	logFolder = tempfile.mkdtemp(prefix="vc-livechatdata-")
	problems = []
	try:
		debuglog.start(os.path.join(logFolder, "logs"), debuglog.DETAILED)
		docs, found = databuild.buildSet(name, os.path.join(logFolder, "docs"))
		for modelId in models:
			wrong, right, total, ways = run(folder, modelId, logFolder, docs, found)
			print(f"\n{modelId} on {name}: {right} of {total} right by plain code's judging. Answered by: "
				+ ", ".join(f"{how} {count}" for how, count in sorted(ways.items())))
			problems += [f"{modelId}: {problem}" for problem in wrong]
		debuglog.log("test", "AFTER-THE-CHAT")
		text = open(debuglog.path(), encoding="utf-8").read()
		words = []
		for path in docs.values():
			for line in documents.read(path).text().splitlines():
				line = " ".join(line.split())
				if len(line) > 24:
					words.append(line[:24])
		leaked = [word for word in words if word.lower() in text.lower()]
		if leaked:
			problems.append(f"in VisionClaw's log: {leaked[:5]}")
		print(f"\nVisionClaw's log at Detailed held {len(text.splitlines())} lines" + (
			", none with the tables' words." if not leaked else f", with the tables' words: {leaked[:5]}"))
		work = os.path.join(logFolder, "work")
		left = [entry for entry in os.listdir(work)] if os.path.isdir(work) else []
		if left:
			problems.append(f"left in the work folder: {left}")
	finally:
		debuglog.stop()
		shutil.rmtree(logFolder, ignore_errors=True)
	print("\n" + ("\n".join(problems) if problems else "Every check passed. Read every answer."))


if __name__ == "__main__":
	main()
