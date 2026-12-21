# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The examples said after a file is attached to the chat, each typed as it stands, with a real model (Group 8b, idea 16 of
docs/PLAN-chatbot.md). The script makes a file of each kind, attaches it, prints the sentence VisionClaw says (plain code's, no
model is asked for it), then sends every example of that sentence as the user would, and judges the answers by plain code with
words written before the script was first run: an example that does not lead to a useful answer is a bad example. At the end the
whole list is asked for and the model is asked about it, to see that it takes the list as VisionClaw's and not as its own.

What makes a new file or asks the user something (a form filled in, a scan made into a document) is measured by the scripts of
those ideas (live_chatform.py, live_chatscan.py) and left out here. The log runs at Detailed in a folder of the script's own,
which is deleted; the script checks that nothing of the chat reached it. Windows' own OCR stands for NVDA's. Nothing goes
online, and nothing of the user's is opened or changed.

	python -u tests/live_chathints.py MODELS_FOLDER MODELID

Run it with the smallest and the largest model on the disk, one at a time on the graphics card."""
import builtins
import os
import re
import shutil
import sys
import tempfile
import threading
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import docbuild  # noqa: E402
import picbuild  # noqa: E402
import winocr  # noqa: E402
from live_chatphotos import Speaker, send  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chathints, debuglog, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

RULES = """# House rules

These rules are for everyone who stays in the lake cabin.

## Refunds

If you cancel within 30 days, you get all of your money back.

## Pets

Dogs are welcome. Cats are not, because the owner is allergic to them.

## Leaving

Put the key under the blue pot and turn off the heating.
"""
MAIL = (b"From: Ann Lee <ann@example.com>\r\nTo: Ben <ben@example.com>\r\nSubject: Lunch on Friday\r\n"
	b"Date: Mon, 7 Dec 2026 10:00:00 +0000\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
	b"Hi Ben,\r\n\r\nShall we have lunch at the harbour cafe on Friday at noon?\r\n\r\nAnn\r\n")
# For each file, the words an answer to one of its examples must have, one of each group; the key is found in the example.
WANTED = {
	"House rules.md": {"summarize": [("refund", "refunds", "money", "cancel"), ("dogs", "pets", "cats")],
		"about": [("30",)], "headings": [("refunds",), ("pets",), ("leaving",)]},
	"Sales.csv": {"total": [("360",)], "highest": [("150",), ("march",)], "summarize": [("month", "months", "sales", "region", "regions")]},
	"Station sign.png": {"what is in": [("platform", "sign")], "words": [("platform",), ("coast", "trains", "train")],
		"colours": [("blue",), ("white",)]},
	"Beach.jpg": {"what is in": [("red",), ("ball", "circle", "sphere")], "colours": [("red",), ("green",)],
		"background": [("sky", "blue", "grass", "green")]},
	"Talk.pptx": {"summarize": [("welcome", "results", "team", "agenda")], "read slide": [("welcome",), ("agenda",)],
		"list": [("welcome",), ("results",)]},
	"Lunch.eml": {"read": [("noon",), ("harbour",)], "summarize": [("lunch",), ("friday",)],
		"who else": [("no", "nobody", "only", "none", "not", "ben")]},
	"Papers.zip": {"list": [("txt",)], "largest": [("minutes",)], "PDF": [("no", "not", "none")]},
}


def main():
	if len(sys.argv) < 3:
		print(__doc__)
		sys.exit(2)
	modelsFolder, modelId = sys.argv[1], sys.argv[2]
	root = tempfile.mkdtemp(prefix="vc-live-chathints-")
	logs, files = os.path.join(root, "logs"), os.path.join(root, "files")
	os.makedirs(logs)
	os.makedirs(files)

	def path(name):
		return os.path.join(files, name)

	with open(path("House rules.md"), "w", encoding="utf-8") as handle:
		handle.write(RULES)
	with open(path("Sales.csv"), "w", encoding="utf-8", newline="") as handle:
		handle.write("Month,Region,Amount\nJanuary,North,120\nFebruary,South,90\nMarch,North,150\n")
	picbuild.sign(path("Station sign.png"))
	picbuild.photo(path("Beach.jpg"))
	docbuild.pptx(path("Talk.pptx"))
	with open(path("Lunch.eml"), "wb") as handle:
		handle.write(MAIL)
	docbuild.writeZip(path("Papers.zip"), {"note.txt": b"one", "minutes.txt": b"The minutes of the meeting. " * 40})

	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	models = catalog.Catalog(modelsFolder)
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	said, right, asked, private = [], 0, 0, []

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
		for name, wanted in WANTED.items():
			session = chattools.Session(plugin, said.append, Speaker, lambda function, *args: function(*args), model=modelId)
			session.ocr = winocr.lines
			session.suggesting = lambda: True
			ended = threading.Event()
			session.attach([path(name)], lambda turn: ended.set())
			ended.wait(300)
			session.thread.join(60)
			print(f"\n=== {said[-1]}")
			examples = [idea.say for idea in chathints.ideas(session.files[-1], session.files)[:chathints.IN_SENTENCE]]
			for example in examples:
				groups = next((groups for key, groups in wanted.items() if key in example), None)
				if groups is None:
					print(f"\n> {example}\n  [MISS, no words were written for this example]")
					asked += 1
					continue
				ask(session, example, groups)
			if name == "House rules.md":
				text, _took = send(session, "what can I ask about this file?")
				print("\n> what can I ask about this file?\n" + "\n".join("  " + line for line in text.splitlines()))
				ask(session, "which of those should I try first if I only want to know when I get my money back?",
					[("refund", "refunds", "30")])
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
