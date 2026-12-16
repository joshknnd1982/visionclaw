# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Documents in the VisionClaw chat with a real model (Phase 2b of docs/PLAN-chatbot.md): every question of an evaluation set
(tests/eval/chat-docs.json, or chat-docs-held.json with VC_SET=chat-docs-held) asked through the chat's own turns
(chattools.Session) about documents the script makes in a folder of its own. For each document a new chat is begun and the
document attached as the user would; then its questions are sent one after another. Plain code judges every answer with
tests/answercheck.py (Markdown is allowed in the chat): what it must say, what it must never say, and the place it must
name. Every answer is printed whole with how long it took and what plain code added. VisionClaw's log runs at Detailed in
the script's folder, and the script checks that none of the documents' words reached it. Nothing is spoken, nothing on the
computer is changed, no file of the user's is read. Read every answer.

	python -u tests/live_chatdocs.py MODELS_FOLDER MODELID [MODELID ...]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card. VC_BACKEND=cpu runs the
model on the processor alone; VC_ONLY=g1,g2 runs only those items. VC_OLD=doc or VC_OLD=rtf turns the set's first Word
file into that old format with LibreOffice and asks only that document's questions, with LibreOffice run through
psrun.native as it is inside NVDA (chatfiles.officeRunner); the model's own words are printed where plain code stopped
them."""
import builtins
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import answercheck  # noqa: E402
import chatdocbuild  # noqa: E402
from visionClaw import chatfiles, chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chat, chatdocs, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert  # noqa: E402

THOUGHTS = ("<think>", "</think>", "<|channel>", "<channel|>")


def run(folder, modelId, logFolder, docs, found):
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	cat = catalog.Catalog(folder)
	entry = cat.get(modelId)
	if entry is None or not cat.isInstalled(entry):
		print(f"{modelId}: not on this computer, skipped.")
		return [], 0, 0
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
		workDir=os.path.join(logFolder, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	session = chattools.Session(plugin, said.append, Speaker, lambda function, *args: function(*args), model=modelId)
	# With VC_OLD, LibreOffice runs as it does inside NVDA: through psrun.native (chatfiles.officeRunner).
	session.runner = chatfiles.officeRunner if os.environ.get("VC_OLD") else convert.subprocessRunner
	problems, right, total = [], 0, 0
	only = set(filter(None, os.environ.get("VC_ONLY", "").split(",")))
	print(f"\n===== {catalog.displayName(entry)} =====")
	# What the model itself wrote, before plain code held it against the file: printed where plain code stopped it.
	written = []
	original = chatdocs.Grounded

	class Recording(original):
		def feed(self, text):
			written.append(text)
			return original.feed(self, text)

	chatdocs.Grounded = Recording
	try:
		for key, path in docs.items():
			items = [item for item in found["items"] if item["doc"] == key and (not only or item["id"] in only)]
			if not items:
				continue
			session.newChat()
			done = threading.Event()
			session.attach([path], lambda turn: done.set())
			done.wait(300)
			print(f"\n##### {os.path.basename(path)}\n  [attached] " + " | ".join(said))
			del said[:]
			for item in items:
				kind, _detail = chat.wish(item["ask"])
				if kind != chat.TALK:
					print(f"\n--- {item['id']} {item['ask']!r}: a command of the window, not asked here.")
					continue
				del spoken[:]
				del written[:]
				started = time.time()
				wished = chatdocs.wish(item["ask"], session.files, session._reading())
				if wished is not None and wished.kind == chatdocs.WHERE:
					words, page = session.whereAnswer()
					answer, state, seconds, added = words + "\n" + page, chat.DONE, 0.0, ""
				else:
					finished = threading.Event()
					refused = session.send(item["ask"], "auto", None, lambda turn: finished.set())
					if refused:
						problems.append(f"{item['id']}: refused: {refused}")
						continue
					finished.wait(900)
					seconds = time.time() - started
					turn = session.conversation.turns[-1]
					answer, state, added = turn.shown(), turn.state, turn.added
				total += 1
				wrong = [f"{rule}: {what}" for rule, what in answercheck.judge(
					answer, [item["ask"], session.files[0].doc.text() if session.files else ""], item)
					if rule != answercheck.MARKDOWN]
				for group in item.get("place", ()):
					if not any(answercheck.has(answer, phrase) for phrase in group):
						wrong.append(f"no place: {' or '.join(group)}")
				if state != chat.DONE:
					wrong.append(f"ended {state}")
				if any(mark in answer for mark in THOUGHTS):
					wrong.append("a thought in the answer")
				how = "plain code" if wished is not None else "the model"
				print(f"\n--- {item['id']} {item['ask']!r} ({item['kind']}, answered by {how}, {seconds:.1f} s)")
				print(answer)
				if added:
					print(f"  [added by plain code] {added}")
				if "went on to name" in answer + added:
					print("  [the model wrote] " + " ".join("".join(written).split()))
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
		chatdocs.Grounded = original
		rt.stop()
	return problems, right, total


def oldFormat(docs, kind, logFolder):
	"""The set's first Word file turned into an old format (doc or rtf) by LibreOffice, in a folder of the script's own;
	only that document is then asked about."""
	office = convert.findOffice()
	if not office:
		sys.exit("LibreOffice is not on this computer, so VC_OLD cannot be run.")
	key, source = next((key, path) for key, path in docs.items() if path.lower().endswith(".docx"))
	out = os.path.join(logFolder, "old")
	os.makedirs(out, exist_ok=True)
	profile = os.path.join(logFolder, "profile")
	subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible", "--nologo",
		"--norestore", "--nodefault", "--nolockcheck", "--convert-to", kind, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, entry) for entry in os.listdir(out) if entry.lower().endswith("." + kind)]
	if not made:
		sys.exit(f"LibreOffice made no .{kind} file.")
	print(f"{os.path.basename(source)} turned into {os.path.basename(made[0])} by LibreOffice; attached through the chat "
		"with LibreOffice run by psrun.native.")
	return {key: made[0]}


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, models = sys.argv[1], sys.argv[2:]
	name = os.environ.get("VC_SET", "chat-docs")
	logFolder = tempfile.mkdtemp(prefix="vc-livechatdocs-")
	problems = []
	try:
		debuglog.start(os.path.join(logFolder, "logs"), debuglog.DETAILED)
		docs, found = chatdocbuild.buildSet(name, os.path.join(logFolder, "docs"))
		built = dict(docs)
		old = os.environ.get("VC_OLD", "")
		if old:
			docs = oldFormat(docs, old, logFolder)
		for modelId in models:
			wrong, right, total = run(folder, modelId, logFolder, docs, found)
			print(f"\n{modelId} on {name}: {right} of {total} right by plain code's judging.")
			problems += [f"{modelId}: {problem}" for problem in wrong]
		debuglog.log("test", "AFTER-THE-CHAT")
		text = open(debuglog.path(), encoding="utf-8").read()
		words = []
		# The words of the documents as built: an old format is read only through LibreOffice.
		for path in built.values():
			for line in documents.read(path).text().splitlines():
				line = " ".join(line.split())
				if len(line) > 24:
					words.append(line[:24])
		leaked = [word for word in words if word.lower() in text.lower()]
		if leaked:
			problems.append(f"in VisionClaw's log: {leaked[:5]}")
		print(f"\nVisionClaw's log at Detailed held {len(text.splitlines())} lines" + (
			", none with the documents' words." if not leaked else f", with the documents' words: {leaked[:5]}"))
		work = os.path.join(logFolder, "work")
		left = [entry for entry in os.listdir(work)] if os.path.isdir(work) else []
		if left:
			problems.append(f"left in the work folder: {left}")
	finally:
		debuglog.stop()
		convert.clean(os.path.join(logFolder, "work"))
		shutil.rmtree(logFolder, ignore_errors=True)
	print("\n" + ("\n".join(problems) if problems else "Every check passed. Read every answer."))


if __name__ == "__main__":
	main()
