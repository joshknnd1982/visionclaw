# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Saving the chat's answers as files with a real model (Phase 7a of docs/PLAN-chatbot.md). For every item of
tests/eval/chat-save-answers.json the real model answers the request in the chat (chattools.Session, as the chat window
runs it), then the user's save message is sent: plain code reads it, asks (answered yes; where the kind is asked, the first
choice), writes the file into a stand-in for the user's own folders, reads it back and offers to open it. Plain code
judges: the file is there, of the kind and in the folder asked for, read back the same, and no model was asked for the
save. Then the same answer is saved in every kind VisionClaw makes, read back, and, with --office, opened by LibreOffice,
which writes it out again in the partner format (tests/live_write.py's way), and that is read back too.

Everything is written in a folder of the script's own in the temporary folder, deleted at the end; with --keep FOLDER the
files are also left there for a person to open. VisionClaw's log runs at Detailed in the script's folder, and the script
checks that nothing of the chat reached it. Nothing of the user's is opened or changed, and nothing goes online.

	python -u tests/live_chatsave.py MODELS_FOLDER MODELID [--office] [--keep FOLDER]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card. Read every answer."""
import builtins
import json
import os
import re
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

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chatsave, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert, model, write  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PARTNERS = {
	".docx": ("odt", None), ".odt": ("docx:MS Word 2007 XML", None), ".txt": ("odt", None), ".md": ("odt", None),
	".html": ("odt", "HTML (StarWriter)"), ".xlsx": ("ods", None), ".ods": ("xlsx:Calc MS Excel 2007 XML", None),
	".csv": ("ods", None), ".pptx": ("odp", None), ".odp": ("pptx:Impress MS PowerPoint 2007 XML", None)}


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


def send(session, message):
	started = time.time()
	finished = threading.Event()
	refused = session.send(message, "auto", None, lambda turn: finished.set())
	if refused:
		return None, refused, 0.0
	finished.wait(900)
	return session.conversation.turns[-1], None, time.time() - started


def soffice(office, profile, folder, source, target, infilter):
	out = os.path.join(folder, "lo-" + os.path.basename(source).replace(".", "-") + "-" + target.split(":")[0])
	os.makedirs(out, exist_ok=True)
	subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible", "--nologo",
		"--norestore", "--nodefault", "--nolockcheck"] + ([f"--infilter={infilter}"] if infilter else [])
		+ ["--convert-to", target, "--outdir", out, source], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
		stderr=subprocess.DEVNULL, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	return made[0] if made else ""


def main():
	if len(sys.argv) < 3:
		print(__doc__)
		sys.exit(2)
	modelsFolder, modelId = sys.argv[1], sys.argv[2]
	office = convert.findOffice() if "--office" in sys.argv else None
	keep = os.path.abspath(sys.argv[sys.argv.index("--keep") + 1]) if "--keep" in sys.argv else ""
	with open(os.path.join(HERE, "eval", "chat-save-answers.json"), encoding="utf-8") as handle:
		items = json.load(handle)["items"]
	root = tempfile.mkdtemp(prefix="vc-live-chatsave-")
	own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in own.values():
		os.makedirs(path)
	every = os.path.join(root, "every")
	os.makedirs(every)
	profile = os.path.join(root, "profile")
	logs = os.path.join(root, "logs")
	os.makedirs(logs)
	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	models = catalog.Catalog(modelsFolder)
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	tally = {"saved": 0, "kinds": 0, "kindsSame": 0, "office": 0, "officeSame": 0, "modelForSave": 0}
	try:
		for number, item in enumerate(items, 1):
			plugin = types.SimpleNamespace(
				models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
				workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
			spoken, asked = [], []
			session = chattools.Session(plugin, spoken.append, Speaker, lambda function, *args: function(*args), model=modelId)
			session.userFolders = lambda: dict(own)
			session.openFile = lambda path: None
			session.confirmChanges = lambda: True
			session.language = lambda: "en-US"
			session.askUser = lambda question, choices, cancel=None: asked.append((question, list(choices))) or 0
			print(f"\n=== {number}. {item['ask']}")
			answer, refused, seconds = send(session, item["ask"])
			if answer is None:
				print(f"  refused: {refused}")
				continue
			print(f"  ({seconds:.1f} s) the answer:\n{answer.text}\n")
			before = sorted(os.listdir(os.path.join(root, "own", (item.get("folder") or "documents").capitalize())))
			saveTurn, refused, seconds = send(session, item["save"])
			print(f"  {item['save']!r} ({seconds:.1f} s): {saveTurn.text if saveTurn else refused}")
			for question, choices in asked:
				print(f"    asked: {question} {choices if len(choices) > 2 else ''}")
			if session.record.speeds:
				tally["modelForSave"] += 1
				print("  FAIL a model was asked for the save")
			folder = os.path.join(root, "own", (item.get("folder") or "documents").capitalize())
			made = [name for name in sorted(os.listdir(folder)) if name not in before]
			kind = item["kind"]
			fine = bool(made) and (kind == "choose" or made[0].endswith(kind)) and "reads back the same" in (saveTurn.text or "")
			tally["saved"] += fine
			print(f"  {'ok  ' if fine else 'FAIL'} saved: {made}")
			# The same answer in every kind.
			blocks = write.fromMarkdown(answer.text)
			title = write.titleOf(blocks, "Answer")
			for ending in write.ENDINGS:
				path = os.path.join(every, f"{number:02d} {write.cleanName(title)[:40]}{ending}")
				try:
					write.save(path, write.build(ending, blocks, title=title).data)
					differences = write.compare(ending, blocks, documents.read(path), title=title)
				except Exception as e:
					differences = [f"{type(e).__name__}: {e}"]
				tally["kinds"] += 1
				tally["kindsSame"] += not differences
				if differences:
					print(f"  FAIL {ending}: {differences}")
				if office:
					target, infilter = PARTNERS[ending]
					again = soffice(office, profile, root, path, target, infilter)
					tally["office"] += 1
					if again:
						partner = "." + target.split(":")[0]
						theirs = documents.read(again)
						if ending == ".txt":
							# A text file has no headings, lists or header rows of its own for LibreOffice to keep: every word
							# of the file must be in LibreOffice's copy.
							ours = set(re.findall(r"\w+", " ".join(block.text for block in documents.read(path).blocks)))
							got = set(re.findall(r"\w+", " ".join(block.text for block in theirs.blocks) + " " + " ".join(
								" ".join(row) for block in theirs.blocks if block.kind == model.TABLE for row in block.rows)))
							missing = sorted(ours - got)
							kept = [f"words not in LibreOffice's copy: {missing[:8]}"] if missing else []
						elif ending == ".csv":
							# A CSV file is one table: LibreOffice's copy must have the very same rows.
							def rows(doc):
								return [[cell for cell in row] for block in doc.blocks if block.kind == model.TABLE for row in block.rows]

							def trimmed(table):
								out = []
								for row in table:
									while row and not str(row[-1]).strip():
										row = row[:-1]
									out.append(row)
								while out and not out[-1]:
									out.pop()
								return [row for row in out if row]
							mine, lo = trimmed(rows(documents.read(path))), trimmed(rows(theirs))
							kept = [] if mine == lo else [f"rows differ: {mine[:2]} against {lo[:2]}"]
						else:
							# A Markdown file holds no title of its own: LibreOffice names its copy after the file, so the title is
							# held against the copy only for the kinds that keep one.
							kept = write.compare(partner, blocks, theirs, title="" if ending == ".md" else title)
						tally["officeSame"] += not kept
						if kept:
							print(f"  LibreOffice {ending} to {partner}: {kept}")
					else:
						print(f"  FAIL LibreOffice did not open {ending}")
		if keep:
			shutil.copytree(every, keep)
			print(f"\nThe files are in {keep}.")
	finally:
		rt.stop()
		debuglog.stop()
		text = ""
		for name in os.listdir(logs):
			with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as handle:
				text += handle.read()
		leaked = [word for word in ("garden", "pancakes", "landlord", "braille", "save that") if word in text.lower()]
		print(f"\nVisionClaw's log: {len(text.splitlines())} lines; words of the chat in it: {leaked or 'none'}")
		shutil.rmtree(root, ignore_errors=True)
	print(f"\nSaved as asked and read back the same: {tally['saved']} of {len(items)}; a model asked for a save: "
		f"{tally['modelForSave']}; every kind read back the same: {tally['kindsSame']} of {tally['kinds']}"
		+ (f"; LibreOffice's copy the same: {tally['officeSame']} of {tally['office']}" if office else ""))


if __name__ == "__main__":
	main()
