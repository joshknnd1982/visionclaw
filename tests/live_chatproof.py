# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An attached document proofread in the chat, with a real model and Windows' own spell checker (Group 8a, idea 7 of
docs/PLAN-chatbot.md). The script makes six documents with the mistakes people make when they type quickly (misspelt
words, a word written twice, a lone "i", a space before a comma, grammar a spell checker does not see) and what must be left
alone (names, numbers, British spellings, "had had"), in a stand-in for the user's own Documents: a Word document, a Writer
document that LibreOffice on this computer wrote, a PowerPoint presentation with speaker notes, a Markdown file, a text file
with Windows' line ends, and a Word document proofread into a copy. For each it asks the chat to check the spelling and
grammar, then says "fix them" (or "proofread it in a copy") and accepts every suggestion, as the chat window runs it
(chattools.Session), with Windows' own spell checker (winspell.Proofer) and the real model.

Plain code judges each, by words written before the script was first run: what plain code must correct is corrected, what
must be left alone is there as it was; the model's proposals are counted (how many of the grammar mistakes it found, and
any that broke something); the original is changed only once, with one backup, or is as it was where a copy was asked for;
LibreOffice opens every changed file and writes it in its partner format (Word to Writer and back, PowerPoint to Impress, a
text file to Writer), and VisionClaw's reader reads that again: the corrections must be there; "undo that" puts the very
same bytes back. Every question and answer is printed whole: read them.

Everything is in a folder of the script's own in the temporary folder, with a LibreOffice profile of its own, deleted at the
end; with --keep FOLDER each document is left there as it was and as proofread, for a person to open. VisionClaw's log runs
at Detailed there, and the script checks that nothing of the chat reached it. Nothing of the user's is opened or changed,
nothing is added to Windows' dictionaries, and nothing goes online.

	python -u tests/live_chatproof.py MODELS_FOLDER MODELID [--keep FOLDER]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card."""
import builtins
import hashlib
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

from visionClaw import chattools, winspell  # noqa: E402
from visionClaw.claw import busy, catalog, chatdocs, chatproof, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import changes as changesModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert, edit  # noqa: E402

import chatdocbuild  # noqa: E402

# Each document: its name, how it is made, what it says, the message that fixes it, the words that must be in it after (plain
# code's corrections), the words that must still be there (left alone), the words that must not be there, and the grammar
# mistakes the model may find, each as the words that would show it found it. Written before the script was first run.
LETTER = [
	("h", 1, "Club newsletter"),
	("p", "We recieve the the parcels on Monday from Josh Kennedy at VisionClaw."),
	("p", "Teh garden was quiet. i think the roses are fine , really."),
	("p", "Their going to plant 12 trees next week, and they has the tools ready."),
	("p", "The colour of the centre beds is lovely this year."),
	("bullet", "Bring gloves adn a hat"),
	("p", "It occured on Friday and it had had no effect on the 3 boxes."),
]
LETTER_MUST = ["receive the parcels", "The garden", "I think", "fine, really", "gloves and a hat", "occurred on Friday"]
LETTER_KEEP = ["Josh Kennedy", "VisionClaw", "colour", "centre", "had had", "12 trees", "3 boxes"]
LETTER_NEVER = ["recieve", "the the", "Teh ", "color", "center"]
LETTER_MODEL = [["They're going", "They are going"], ["they have"]]

ITEMS = [
	{"name": "Club letter.docx", "kind": "docx", "blocks": LETTER, "fix": "fix them", "must": LETTER_MUST, "keep": LETTER_KEEP,
		"never": LETTER_NEVER, "model": LETTER_MODEL},
	{"name": "Minutes.odt", "kind": "odt by LibreOffice", "blocks": [
		("h", 1, "Minutes of the meeting"),
		("p", "The committe met on Tuesday and agreed the budjet for the spring show."),
		("p", "He don't think the hall is big enough for all the the visitors."),
		("p", "Anna Petrova will write to the council about a extra room on 14 May."),
		], "fix": "fix them", "must": ["committee met", "the budget", "all the visitors"],
		"keep": ["Anna Petrova", "14 May", "Tuesday"], "never": ["committe ", "budjet", "the the"],
		"model": [["doesn't think", "does not think"], ["an extra room"]]},
	{"name": "Spring talk.pptx", "kind": "pptx", "slides": [
		{"title": "Spring planting", "bullets": ["Plant the bulbs in octber", "Water them evry week"],
			"notes": "Remember to thank the volunteers who helpd on Sunday."},
		{"title": "Questions", "bullets": ["Ask Maria Lopez about the seed swap"]}],
		"fix": "fix them", "must": ["every week", "who helped"], "keep": ["Maria Lopez", "Spring planting", "Sunday"],
		"never": ["evry", "helpd"], "model": []},
	{"name": "Diary.md", "kind": "md", "text": "# Diary\n\nToday we recieve the seeds. i planted them in the the morning.\n\n"
		"The weather was realy warm, and the cat slept on the step.\n", "fix": "fix them",
		"must": ["we receive the seeds", "I planted", "in the morning", "really warm"], "keep": ["# Diary"],
		"never": ["recieve", "the the", "realy"], "model": []},
	{"name": "Shopping.txt", "kind": "txt", "text": "Shopping list for the weekend.\r\nWe need compost adn twine for the beans.\r\n"
		"The shop closes at 5 on Saturday.\r\n", "fix": "fix them", "must": ["compost and twine"],
		"keep": ["closes at 5 on Saturday", "\r\n"], "never": ["adn"], "model": []},
	{"name": "Report copy.docx", "kind": "docx", "blocks": LETTER, "fix": "proofread it in a copy", "must": LETTER_MUST,
		"keep": LETTER_KEEP, "never": LETTER_NEVER, "model": LETTER_MODEL, "copy": True},
]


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
	finished.wait(3600)
	return session.conversation.turns[-1], None, time.time() - started


def digest(path):
	with open(path, "rb") as handle:
		return hashlib.sha256(handle.read()).hexdigest()


def soffice(office, profile, folder, source, target):
	out = os.path.join(folder, "out-" + os.path.basename(source).replace(".", "-").replace(" ", "-") + "-" + target)
	os.makedirs(out, exist_ok=True)
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck", "--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	return (made[0] if made else ""), result.returncode


PARTNER = {".docx": "odt", ".odt": "docx", ".pptx": "odp", ".txt": "odt"}


def textOf(path):
	"""Every word of a document as VisionClaw's reader reads it, its speaker notes too; a text file as it is."""
	if path.endswith((".txt", ".md")):
		with open(path, "rb") as handle:
			return handle.read().decode("utf-8")
	doc = documents.read(path)
	return "\n".join(block.text for block in doc.blocks)


def make(item, folder, office, profile, root):
	path = os.path.join(folder, item["name"])
	kind = item["kind"]
	if kind == "docx":
		chatdocbuild.build({"file": item["name"], "blocks": item["blocks"]}, folder)
	elif kind == "pptx":
		chatdocbuild.build({"file": item["name"], "slides": item["slides"]}, folder)
	elif kind == "odt by LibreOffice":
		# A Word document LibreOffice opens and writes as Writer: the file VisionClaw proofreads is LibreOffice's own.
		source = chatdocbuild.build({"file": "source.docx", "blocks": item["blocks"]}, os.path.join(root, "made"))
		written, code = soffice(office, profile, root, source, "odt")
		if not written:
			raise RuntimeError(f"LibreOffice did not write the Writer document (exit {code})")
		shutil.copy2(written, path)
	else:
		with open(path, "wb") as handle:
			handle.write(item["text"].encode("utf-8"))
	return path


def main():
	args = sys.argv[1:]
	keep = ""
	if "--keep" in args:
		keep = os.path.abspath(args[args.index("--keep") + 1])
		del args[args.index("--keep"):args.index("--keep") + 2]
		if os.path.exists(keep):
			print(f"{keep} is there already; give a folder that is not.")
			sys.exit(2)
	if len(args) < 2:
		print(__doc__)
		sys.exit(2)
	modelsFolder, modelId = args[0], args[1]
	office = convert.findOffice()
	if not office:
		print("LibreOffice is not on this computer; the Writer document and the check in LibreOffice need it.")
		sys.exit(2)
	root = tempfile.mkdtemp(prefix="vc-live-chatproof-")
	os.makedirs(os.path.join(root, "made"))
	own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in own.values():
		os.makedirs(path)
	logs = os.path.join(root, "logs")
	os.makedirs(logs)
	profile = os.path.join(root, "profile")
	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	models = catalog.Catalog(modelsFolder)
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	plugin.changes = changesModule.ChangeLog(os.path.join(root, "changes.json"))
	session = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *args: function(*args), model=modelId)
	session.userFolders = lambda: dict(own)
	session.confirmChanges = lambda: False
	session.language = lambda: "en-US"
	session.speller = winspell.Proofer
	asked = []

	def askUser(question, choices, cancel=None):
		asked.append((question, list(choices)))
		return 0

	session.askUser = askUser
	right, kept = 0, []
	modelFound = modelWanted = modelProposed = 0
	try:
		for number, item in enumerate(ITEMS, 1):
			session.files[:] = []
			session.conversation.turns[:] = []
			session.lastProofread = None
			plugin.changes = changesModule.ChangeLog(os.path.join(root, f"changes-{number}.json"))
			path = make(item, own["documents"], office, profile, root)
			before = digest(path)
			with open(path, "rb") as handle:
				original = handle.read()
			session.files.append(chatdocs.Attached(path, documents.read(path), 1))
			problems = []
			print(f"\n=== {number}. {item['name']}: check the spelling and grammar of this document")
			turn, refused, seconds = send(session, "check the spelling and grammar of this document")
			if turn is None:
				print(f"  refused: {refused}")
				continue
			listed = turn.text + ("\n" + turn.added if turn.added else "")
			print(f"  ({seconds:.1f} s)\n" + "\n".join("  " + line for line in listed.splitlines()))
			if digest(path) != before:
				problems.append("the list changed the document")
			print(f"\n=== {number}. {item['name']}: {item['fix']}")
			backups = os.path.join(root, edit.BACKUP_FOLDER)
			backupsBefore = len(os.listdir(backups)) if os.path.isdir(backups) else 0
			asked.clear()
			turn, refused, seconds = send(session, item["fix"])
			if turn is None:
				print(f"  refused: {refused}")
				continue
			answer = turn.text + ("\n" + turn.added if turn.added else "")
			for question, choices in asked:
				print("  asked: " + question + "  [" + " / ".join(choices) + "]")
			print(f"  ({seconds:.1f} s)\n" + "\n".join("  " + line for line in answer.splitlines()))
			proposals = [question for question, _c in asked if "the model proposes" in question]
			modelProposed += len(proposals)
			copy = ""
			if item.get("copy"):
				stem, ending = os.path.splitext(item["name"])
				copy = os.path.join(own["documents"], chatproof.copyStem(item["name"]) + ending)
				if digest(path) != before:
					problems.append("the original was changed though a copy was asked for")
				if not os.path.isfile(copy):
					problems.append("no copy was made")
				result = copy
			else:
				result = path
				if digest(path) == before:
					problems.append("the document was not changed")
			if not os.path.isfile(result):
				print(f"  FAIL {'; '.join(problems)}")
				continue
			text = textOf(result)
			for words in item["must"]:
				if words not in text:
					problems.append(f"{words!r} is not in it")
			for words in item["keep"]:
				if words not in text:
					problems.append(f"{words!r} was not left as it was")
			for words in item["never"]:
				if words in text:
					problems.append(f"{words!r} is still in it")
			found = 0
			for wanted in item["model"]:
				if any(words in text for words in wanted):
					found += 1
			modelFound += found
			modelWanted += len(item["model"])
			if item["model"]:
				print(f"  the model's grammar: {found} of {len(item['model'])} mistakes found and made")
			if session.record.speeds:
				speeds = [speed for speed in session.record.speeds if isinstance(speed, dict)]
				print(f"  the model: {len(speeds)} question(s), " + ", ".join(
					f"{speed.get('wrote', '?')} written at {round(speed.get('wroteRate') or 0, 1)}/s" for speed in speeds[:6])
					+ (" ..." if len(speeds) > 6 else ""))
			made = plugin.changes._load()
			settings = [one["setting"] for one in made]
			if item.get("copy"):
				if settings != ["file:write"]:
					problems.append(f"the list of changes holds {settings}, not the copy alone")
			elif settings != ["file:edit"]:
				problems.append(f"the list of changes holds {settings}, not one edit")
			backupsAfter = len(os.listdir(backups)) if os.path.isdir(backups) else 0
			if backupsAfter - backupsBefore != (0 if item.get("copy") else 1):
				problems.append(f"{backupsAfter - backupsBefore} backups made, not {0 if item.get('copy') else 1}")
			ending = os.path.splitext(item["name"])[1]
			if ending in PARTNER:
				partner, code = soffice(office, profile, root, result, PARTNER[ending])
				if not partner:
					problems.append(f"LibreOffice did not open it and write it as {PARTNER[ending]} (exit {code})")
				else:
					again = textOf(partner)
					lost = [words for words in item["must"] if words not in again]
					print(f"  LibreOffice opened it and wrote it as {os.path.basename(partner)}" + (f"; lost: {lost}" if lost
						else "; every correction there"))
					if lost:
						problems.append(f"LibreOffice's {os.path.basename(partner)} lacks {lost}")
			proofread = os.path.join(root, "proofread-" + item["name"])
			shutil.copy2(result, proofread)
			kept.append((item["name"], original, proofread))
			if not item.get("copy") and made:
				entry = made[-1]
				try:
					edit.restore(path, entry["old"], entry["before"], entry["after"])
				except edit.Refused as e:
					problems.append(f"undo refused: {e}")
				if digest(path) != before:
					problems.append("undo did not put the very same bytes back")
			ok = not problems
			right += ok
			print(f"  {'ok  ' if ok else 'FAIL'} " + ("; ".join(problems) if problems else "as asked"))
	finally:
		try:
			rt.stop()
		except Exception:
			pass
		debuglog.stop()
	log = ""
	for name in os.listdir(logs):
		with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as handle:
			log += handle.read()
	leaked = [words for words in ("recieve", "Josh Kennedy", "Club letter", "Minutes.odt", "committe", "proofread",
		"Their going") if words in log]
	print(f"\nVisionClaw's log: {len(log.splitlines())} lines" + (f", with words of the chat: {leaked}" if leaked else
		", none with words of the chat"))
	print(f"LibreOffice: {office}")
	print(f"The model's proposals asked about: {modelProposed}; grammar mistakes found and made: {modelFound} of {modelWanted}")
	print(f"{right} of {len(ITEMS)} right with {modelId}")
	if keep:
		os.makedirs(keep)
		for name, original, result in kept:
			stem, ending = os.path.splitext(name)
			with open(os.path.join(keep, f"{stem} (as it was){ending}"), "wb") as handle:
				handle.write(original)
			shutil.copy2(result, os.path.join(keep, f"{stem} (proofread){ending}"))
		print(f"Each document as it was and as proofread is in {keep}.")
	shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
	main()
