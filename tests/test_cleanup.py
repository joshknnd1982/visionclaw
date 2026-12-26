# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw cleans up after itself (CLAUDE.md, the rule "One small thing, then check it, then the next; and
VisionClaw cleans up after itself"). The owner said on 2026-11-23: "Visionclaw must clean up after itself, never
leaving stray markdown or text files behind unless they are memories."

What is checked, with plain Python and stand-ins; nothing of the real computer or of the real data folder is touched:

  1. claw/safewrite.py: a safe write that fails, for whatever reason, leaves no file beside the real one and leaves
     the real file as it was.
  2. Every store that writes safely: with the replacing refused, nothing temporary is left and the old file is whole.
  3. Whole requests through the real orchestrator with stand-in tools (tests/eval_learning.World): done, a step that
     fails, a way that finds nothing, stopped, a no from the user, something learned. After every one the work folder
     holds no file; and after all of them every file of the data folder is one of the user's own stores.
  4. What NVDA closing in the middle leaves is swept at the next start: work sheets, what a PowerShell script left,
     the folder of a native build.
  5. Nothing new puts a temporary file beside a real one without claw/safewrite.py: every os.replace in the add-on
     is in a short list, each with its reason.
  6. Every live and evaluation script that makes a temporary folder removes it again (audited on 2026-11-23). The
     folders of an engine or FFmpeg update that was stopped, and a copy or move of the user's file that failed part way,
     are checked in tests/test_engine_update.py and tests/test_nvda_stub.py.

Not covered, and said so: whether every tool that changes something reads the change back (that is
tests/test_readback.py), the folders of a native build that really compiles, the models' own downloads (a .part file is kept on
purpose, so that a download can go on), and anything inside NVDA.

  python tests/test_cleanup.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import harness  # noqa: F401
import owntemp
import eval_learning
from visionClaw.claw import changes, direct, drivers, memories, memory, nativebuild, planning, pskeep, safewrite, worksheet

ROOT = harness.ROOT
PLUGIN = harness.PLUGIN_DIR
done = [0]


def check(holds, what):
	assert holds, what
	done[0] += 1


# What is temporary, by its ending or by the folder it is in. A folder named work or build is temporary by definition.
TEMPORARY_ENDINGS = (".tmp", ".new", ".part", ".vccopy")
TEMPORARY_FOLDERS = {"work", "build"}
TEXT_ENDINGS = (".md", ".txt")
# The folders of the user's own stores, each named by a rule of CLAUDE.md: memories first, then scratchpads, notes on
# programs, access notes, learned lines, skills and chains, the library, the guides and training material, the help
# files, the layouts of windows learned, PowerShell's history and the scripts the user kept, the native helpers and the
# tools the user had downloaded, and the corrections of VisionClaw's own code. Markdown or text is allowed in these only.
STORE_FOLDERS = {
	"memories", "scratchpads", "notes", "access", "learned", "skills", "chains", "library", "guides", "training", "help",
	"layouts", "powershell", "native", "tools", "ownfixes",
	# Saved chats, kept only where the user said yes (docs/PLAN-chatbot.md, D1).
	"chats",
	# The documents as they were before the chat edited them, kept 14 days and 200 MB (the owner's answer to O4, 2026-12-16).
	"documents"}


def strays(root):
	"""Every file of root that is not what a lasting store holds, each with why."""
	found = []
	for folder, _folders, names in os.walk(root):
		relative = os.path.relpath(folder, root)
		parts = [] if relative == "." else relative.split(os.sep)
		for name in names:
			shown = name if not parts else os.path.join(*parts, name)
			low = name.lower()
			if low.endswith(TEMPORARY_ENDINGS):
				found.append(f"{shown}: a temporary file")
			elif any(part in TEMPORARY_FOLDERS for part in parts):
				found.append(f"{shown}: in a folder for temporary things")
			elif low.endswith(TEXT_ENDINGS) and not (parts and parts[0] in STORE_FOLDERS):
				found.append(f"{shown}: markdown or text outside the user's own stores")
	return found


def treeOf(root):
	return sorted(os.path.relpath(os.path.join(folder, name), root) for folder, _f, names in os.walk(root) for name in names)


def scratch():
	return tempfile.mkdtemp(prefix="visionclaw-cleanup-")


# --- 0. The walker itself: it finds what it must and leaves what it must ---

root = scratch()
try:
	for name, body in (
			("memories/MEMORY.md", "x"), ("memories/you-are-blind.md", "x"), ("scratchpads/learned/notepad.md", "x"), ("changes.json", "{}"),
			("powershell/history/run.md", "x"), ("native/built-x/main.cpp", "x"), ("learned/learned.json", "{}"),
			("memories/x.md.tmp", "x"), ("plans.json.new", "x"), ("models/a.gguf.part", "x"), ("work/request-1.md", "x"),
			("powershell/work/script.ps1", "x"), ("native/build/h/main.cpp", "x"), ("notes.txt", "x"), ("stray.md", "x"), ("logs/old.txt", "x")):
		path = os.path.join(root, *name.split("/"))
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "w", encoding="utf-8") as f:
			f.write(body)
	found = sorted(line.split(":")[0].replace(os.sep, "/") for line in strays(root))
	check(found == sorted([
		"memories/x.md.tmp", "plans.json.new", "models/a.gguf.part", "work/request-1.md", "powershell/work/script.ps1",
		"native/build/h/main.cpp", "notes.txt", "stray.md", "logs/old.txt"]), f"what the walker takes for stray: {found}")
finally:
	shutil.rmtree(root, ignore_errors=True)

# --- 1. A safe write that fails leaves nothing beside the real file ---

root = scratch()
try:
	target = os.path.join(root, "kept.json")
	safewrite.writeText(target, "first", encoding="utf-8")
	check(open(target, encoding="utf-8").read() == "first" and treeOf(root) == ["kept.json"], "a safe write puts the text in the file's place")
	safewrite.writeText(target, "second", encoding="utf-8", newline="\n")
	check(open(target, encoding="utf-8").read() == "second" and treeOf(root) == ["kept.json"], "and again, with nothing beside it")

	class Stop(BaseException):
		"""What a stop of a request is: not an Exception."""

	for error in (OSError("the disk is full"), ValueError("a bug"), Stop()):
		try:
			with safewrite.atomic(target, encoding="utf-8") as f:
				f.write("half of a new text")
				raise error
		except BaseException as caught:
			check(caught is error, f"the error goes on: {error!r}")
		check(open(target, encoding="utf-8").read() == "second" and treeOf(root) == ["kept.json"], f"after {error!r} the real file is as it was and nothing is beside it")
	for suffix in (".new", ".part"):
		try:
			with safewrite.atomic(target, suffix=suffix, encoding="utf-8") as f:
				f.write("x")
				raise RuntimeError("fails")
		except RuntimeError:
			pass
		check(treeOf(root) == ["kept.json"], f"a file beside it ending {suffix} is taken away too")
	# Where the replacing is what fails.
	real = os.replace
	try:
		def refuse(*_args, **_kw):
			raise PermissionError("the file is in use")
		os.replace = refuse
		try:
			safewrite.writeText(target, "third", encoding="utf-8")
			check(False, "a refused replacing must be an error")
		except PermissionError:
			pass
	finally:
		os.replace = real
	check(open(target, encoding="utf-8").read() == "second" and treeOf(root) == ["kept.json"], "a refused replacing leaves nothing beside the file")
	# A folder that is not there is an error and not a file.
	try:
		safewrite.writeText(os.path.join(root, "no", "such", "file"), "x")
		check(False, "no folder is an error")
	except OSError:
		pass
	check(treeOf(root) == ["kept.json"], "and nothing is made")
finally:
	shutil.rmtree(root, ignore_errors=True)

# --- 2. Every store that writes safely, with the replacing refused ---

root = scratch()
real = os.replace
refusing = [False]


def maybe(source, target):
	if refusing[0]:
		raise PermissionError("refused by the test")
	return real(source, target)


os.replace = maybe
try:
	def log(path):
		stores = changes.ChangeLog(path)
		return lambda: stores.add("speech.rate", "speech rate", 50, 70, "50", "70", request="faster")

	def lessons(path):
		stores = memory.Memory(path)
		return lambda: stores.add("a lesson about a form that went wrong the first time")

	def ways(path):
		stores = direct.AppWays(path)
		return lambda: stores.set("notepad", "mouse", "view")

	def notes(path):
		stores = drivers.DriverNotes(path)
		return lambda: stores.record("synth", "sapi5", drivers.FAILED)

	def plans(path):
		stores = planning.Plans(path)
		return lambda: stores.keep("turn the speech rate up to seventy percent", "change_setting", True)

	def went(path):
		stores = planning.Outcomes(path)
		return lambda: stores.keep("qwen-stand-in-9b", True)

	def remembered(path):
		stores = memories.Memories(os.path.join(os.path.dirname(path), "memories"))
		return lambda: stores.add("My braille display is a Focus 40", asked="my braille display is a Focus 40")

	def history(path):
		stores = pskeep.Keep(os.path.join(os.path.dirname(path), "powershell"))
		return lambda: stores.write(stores.newRun(), "list the files", "Get-ChildItem", "lists the files", "yes", {"finished": True}, "a.txt")

	for number, (label, build) in enumerate((
			("the list of changes", log), ("the lessons", lessons), ("what worked in a program", ways), ("how each driver went", notes),
			("the plans that worked", plans), ("how requests went with each model", went), ("a memory", remembered), ("PowerShell's history", history))):
		folder = os.path.join(root, f"s{number}")
		os.makedirs(folder)
		write = build(os.path.join(folder, "store.json"))
		refusing[0] = False
		write()
		before = treeOf(folder)
		check(before, f"{label}: the first write made a file")
		contents = {name: open(os.path.join(folder, name), "rb").read() for name in before}
		refusing[0] = True
		try:
			write()
		except OSError:
			pass  # a store may say so or keep going; what must hold is what is left behind
		refusing[0] = False
		left = treeOf(folder)
		check(not [name for name in left if name.lower().endswith(TEMPORARY_ENDINGS)], f"{label}: nothing temporary is left: {left}")
		check(all(name in left and open(os.path.join(folder, name), "rb").read() == contents[name] for name in before), f"{label}: what was there is whole")
finally:
	os.replace = real
	shutil.rmtree(root, ignore_errors=True)

# --- 3. Whole requests: every ending leaves the work folder empty, and only the user's stores stay ---

world = eval_learning.World()
work = os.path.join(world.data, "work")
steps = (
	("done", {"say": "Please set the speech rate to 70 percent", "day": 1}),
	("a step that fails", {"say": "set the speech rate to 70 percent", "day": 1, "fails": {"set_setting": "error"}}),
	("something learned", {"say": "I am blind and I prefer short answers", "day": 1}),
	("a way that found nothing", {"say": "what is the speech rate", "day": 2, "fails": {"find_setting": "nothing"}}),
	("stopped", {"say": "set the speech rate to 60 percent", "day": 2, "stop": True}),
	("a no from the user", {"say": "set the speech rate to 50 percent", "day": 2, "choose": {"change": "no"}}),
	("done again", {"say": "set the speech rate to 40 percent", "day": 3}))
states = {}
try:
	for label, step in steps:
		task = world.say(step)
		states[label] = task.state
		inWork = [name for _folder, _f, names in os.walk(work) for name in names] if os.path.isdir(work) else []
		check(inWork == [], f"after {label} the work folder holds {inWork}")
	check(states["done"] == "done" and states["stopped"] == "cancelled", f"the endings really were different: {states}")
	left = strays(world.data)
	check(left == [], f"after every ending, what is left that is no store of the user's: {left}")
	check(any(name.startswith("memories") for name in treeOf(world.data)), "the memory the user's words made is in the stores, as it should be")
finally:
	shutil.rmtree(world.data, ignore_errors=True)

# --- 4. What NVDA closing in the middle leaves is swept at the next start ---

root = scratch()
try:
	sheets = os.path.join(root, "work")
	os.makedirs(sheets)
	for name in (worksheet.PREFIX + "1.md", worksheet.PREFIX + "2.md.new", "somebody-elses-notes.md"):
		with open(os.path.join(sheets, name), "w", encoding="utf-8") as f:
			f.write("x")
	check(worksheet.clean(sheets) == 2, "two sheets of a request that was cut off are deleted")
	check(treeOf(sheets) == ["somebody-elses-notes.md"], f"and nothing that is not a work sheet: {treeOf(sheets)}")
	check(worksheet.clean(os.path.join(root, "not-there")) == 0, "no folder is no fault")

	# An old document LibreOffice was turning into the new format when NVDA closed (claw/documents/convert.py).
	from visionClaw.claw.documents import convert
	os.makedirs(os.path.join(sheets, convert.PREFIX + "abc", "out"))
	with open(os.path.join(sheets, convert.PREFIX + "abc", "out", "document.docx"), "wb") as f:
		f.write(b"x")
	os.makedirs(os.path.join(sheets, "users-own-folder"))
	with open(os.path.join(sheets, "users-own-folder", "letter.docx"), "wb") as f:
		f.write(b"x")
	check(convert.clean(sheets) == 1, "a conversion's folder left over is deleted")
	check(treeOf(sheets) == ["somebody-elses-notes.md", os.path.join("users-own-folder", "letter.docx")],
		f"and nothing else: {treeOf(sheets)}")
	check(convert.clean(os.path.join(root, "not-there")) == 0, "no work folder is no fault")
	# The pictures of PDF pages Windows' renderer was making for the chat when NVDA closed (claw/documents/render.py).
	from visionClaw.claw.documents import render
	os.makedirs(os.path.join(sheets, render.PREFIX + "abc"))
	with open(os.path.join(sheets, render.PREFIX + "abc", "page-1.png"), "wb") as f:
		f.write(b"x")
	check(render.clean(sheets) == 1, "a folder of page pictures left over is deleted")
	check(treeOf(sheets) == ["somebody-elses-notes.md", os.path.join("users-own-folder", "letter.docx")],
		f"and nothing else: {treeOf(sheets)}")
	check(render.clean(os.path.join(root, "not-there")) == 0, "no work folder is no fault for pictures either")
	shutil.rmtree(os.path.join(sheets, "users-own-folder"))

	keep = pskeep.Keep(os.path.join(root, "powershell"))
	where = keep.workFolder()
	os.makedirs(os.path.join(where, "nested", "deeper"))
	for name in ("script.ps1", os.path.join("nested", "out.txt"), os.path.join("nested", "deeper", "more.txt")):
		with open(os.path.join(where, name), "w", encoding="utf-8") as f:
			f.write("x")
	check(keep.cleanWork() >= 2 and treeOf(where) == [], f"what a script left in its work folder goes: {treeOf(where)}")
	check(os.path.isdir(where), "the work folder itself stays, empty")

	helpers = os.path.join(root, "native")
	os.makedirs(os.path.join(helpers, nativebuild.BUILD, "half", "obj"))
	os.makedirs(os.path.join(helpers, "built-kept"))
	with open(os.path.join(helpers, "built-kept", "main.cpp"), "w", encoding="utf-8") as f:
		f.write("kept")
	check(nativebuild.cleanBuilds(helpers) is True and not os.path.exists(os.path.join(helpers, nativebuild.BUILD)), "a build that was cut off leaves no folder")
	check(treeOf(helpers) == [os.path.join("built-kept", "main.cpp")], "a helper that was kept is not touched")
finally:
	shutil.rmtree(root, ignore_errors=True)

# --- 5. Nothing puts a temporary file beside a real one on its own: every os.replace is on a short list ---

# Each is a place that is not a write of text or data beside a real file, or that cleans up after itself, with why.
REPLACING = {
	"claw/safewrite.py": "the one safe write, which removes what it made",
	"claw/debuglog.py": "the log put aside when it is full: renames, writes nothing",
	"claw/gitjobs.py": "a file git wrote out into a folder of VisionClaw's own gets its name there: a rename; the folder is removed",
	"claw/revtools.py": "a tool that takes programs apart put in its place once it is unpacked whole, and renamed before it is deleted: renames; what a "
		"stopped one left is swept at the next start (Kit.clean)",
	"claw/gittool.py": "a tool from a project's releases on GitHub put in its place once it is unpacked whole, and renamed before it is deleted: renames of folders; what a "
		"stopped one left is swept at the next start (Shelf.clean)",
	"claw/portable.py": "the portable copy: its own file is removed where it fails (writeBundle, copyTo), and data moved in is renamed",
	"languagetools.py": "one of Google's packages for Android put in its place once it is unpacked whole: a rename; the folder it came in is removed however it ends",
	"claw/curator.py": "a learned thing moved to the folder aside: a rename, nothing is written",
	"engineupdate.py": "a downloaded engine put in its place: a rename of what was downloaded and tested; an old engine or FFmpeg "
		"renamed with engines.LEAVING before it is deleted, and what a file in use kept of it swept at the next start",
	"janasupdate.py": "the Janas engine put in its place once it passed its test: a rename of what was unpacked, taken away however else it ends",
	"enginetune.py": "what the Janas engine kept before it measured itself put back where its measuring did not help: a rename of a folder; the copy is removed however it ends, and swept at the next start by its first letters",
	"net.py": "a download put in its place: the .part file is kept on purpose, so that the download can go on",
}
found = {}
for folder, folders, names in os.walk(PLUGIN):
	folders[:] = [name for name in folders if name not in ("shipped", "__pycache__", "engine", "native", "data")]
	for name in names:
		if name.endswith(".py"):
			path = os.path.join(folder, name)
			with open(path, encoding="utf-8") as f:
				if re.search(r"\bos\.replace\(", f.read()):
					found[os.path.relpath(path, PLUGIN).replace(os.sep, "/")] = True
unlisted = sorted(set(found) - set(REPLACING))
check(not unlisted, f"os.replace is used in {unlisted}: write through claw/safewrite.py, so that a failed write leaves no file beside the real one, "
	"or add the file to REPLACING in this test with the reason")
check(set(REPLACING) - set(found) == set(), f"REPLACING lists files that do not replace any more: {sorted(set(REPLACING) - set(found))}")

# --- 6. A live or evaluation script that makes a folder of its own removes it again ---

# Audited on 2026-11-23: five scripts made a temporary folder and never removed it (eval_learning.py, live_addon_memories.py,
# live_learning.py, live_orchestrator.py, live_voice_names.py); each now removes it when it ends (atexit, which runs also after
# an error; a hard kill still leaves it). What a script writes on purpose for the user to read or compare (the results of
# eval_routing.py and eval_answers.py, the add-ons of live_quants.py) is no temporary folder and is not checked here.
HERE = os.path.dirname(os.path.abspath(__file__))
keepsFolder = []
for name in sorted(os.listdir(HERE)):
	if name.endswith(".py") and (name.startswith("live_") or name.startswith("eval_")):
		with open(os.path.join(HERE, name), encoding="utf-8") as f:
			source = f.read()
		if re.search(r"\btempfile\.mkdtemp\(", source) and not re.search(r"\bshutil\.rmtree\b|\bTemporaryDirectory\(", source):
			keepsFolder.append(name)
check(not keepsFolder, f"these scripts make a temporary folder and never remove it: {keepsFolder}")

# --- 7. A test takes its temporary files with it ---

# On 2026-12-25 the tests had left over 80,000 files and folders, 8 GB, in Windows' folder for temporary files. A probe
# is run as a test is, leaves a folder, a read-only file and a file of its own behind, and nothing of them may stay.
root = scratch()
try:
	probe = os.path.join(root, "test_probe.py")
	with open(probe, "w", encoding="utf-8") as f:
		f.write(f"import os, sys, tempfile\nsys.path.insert(0, {HERE!r})\nimport harness\n"
			"folder = tempfile.mkdtemp()\nmodel = os.path.join(folder, 'model.gguf')\n"
			"open(model, 'wb').close()\nos.chmod(model, 0o444)\nos.close(tempfile.mkstemp()[0])\n")
	temp = os.path.join(root, "temp")
	os.makedirs(temp)
	environment = dict(os.environ, TEMP=temp, TMP=temp)
	environment.pop(owntemp.GIVEN, None)
	ran = subprocess.run([sys.executable, probe], env=environment, capture_output=True, text=True)
	check(ran.returncode == 0, f"the probe ran: {ran.stderr[-600:]}")
	check(os.listdir(temp) == [], f"a test left this in the folder for temporary files: {os.listdir(temp)}")
finally:
	owntemp.removeTree(root)
# Every test that makes temporary files is one of those that take them with them.
without = []
for name in sorted(os.listdir(HERE)):
	if name.startswith("test_") and name.endswith(".py"):
		with open(os.path.join(HERE, name), encoding="utf-8") as f:
			source = f.read()
		if re.search(r"^import tempfile\b", source, re.M) and not re.search(r"^(import|from) (harness|owntemp)\b", source, re.M):
			without.append(name)
check(not without, f"these tests make temporary files and would leave them: import harness or owntemp in {without}")

print("OK")
