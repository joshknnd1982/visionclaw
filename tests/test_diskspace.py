# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What takes the room on a drive and deleting old temporary files (claw/diskspace.py, disktools.py): the words, the places
that may be cleared, what is old, what is deleted and what never is, the measuring, the sentences, and the two tools from
the request to the answer. Folders of the test's own; nothing of the computer's is measured or deleted.

  python tests/test_diskspace.py
"""
import _winapi
import json
import os
import sys
import tempfile
import threading
import time
import types

import harness
import oldersets
from visionClaw.claw import diskspace as D, planner

builtins = __import__("builtins")
builtins._ = lambda text: text

HERE = os.path.dirname(os.path.abspath(__file__))
done = [0]


def check(holds, what):
	assert holds, what
	done[0] += 1


# --- The words ---

# The set written before the words were read by any code; the held-out set got 24 of 25 at its first run.
for name, least in (("requests-disk", 37), ("requests-disk2", 23)):
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
		items = json.load(f)["requests"]
	misses = [(i["request"], i["wish"]) for i in items if (D.wish(i["request"]) or "none") != i["wish"]]
	check(len(items) - len(misses) >= least, f"{name}: {misses}")
# Requests another job of VisionClaw owns are left to it.
for text in ("clean up my desktop", "what are the largest files in my downloads folder", "how big is my music folder", "remove the old engines"):
	check(D.wish(text) is None, f"left alone: {text}")
older = oldersets.texts(leftOut=("requests-disk",))
taken = [(text, older[text]) for text in older if D.wish(text) is not None]
check(len(older) > 10000 and not taken, f"older requests taken: {taken[:8]}")
OWNER = ("scan my hard drive, my ssd, and tell me what is taking up so much space. seems like since developing with claude, "
	"my storage is being used up a lot. Can you identify and clean this up for me?")
check(D.wish(OWNER) == D.BOTH and planner.hint(OWNER) == "disk_clean", "the owner's own request is read, and asks before it deletes")
check(planner.split(None, "vision", OWNER) == [OWNER], "and is one job, without a model")
for text, job in (("why is my hard drive so full", "disk_space"), ("free up some space on my computer", "disk_clean"),
		("how much free space do I have", "computer_info"), ("empty the recycle bin", "empty_bin")):
	check(planner.hint(text) == job, f"{text}: {planner.hint(text)}")
check(planner.hint("how do I free up disk space") != "disk_clean", "a how-question deletes nothing")
check(planner._NEEDS["disk_clean"]("tell me a joke") is None, "a model is never offered deleting for another request")
check(D.driveOf("what is filling up my D drive") == "D:\\" and D.driveOf("clean my disk") == "C:\\", "the drive the words name")

# --- The places, and what is old ---

base = tempfile.mkdtemp(prefix="vc-disk-")
home = os.path.join(base, "home")
local = os.path.join(home, "AppData", "Local")
environment = {"USERPROFILE": home, "LOCALAPPDATA": local, "APPDATA": os.path.join(home, "AppData", "Roaming"), "SystemDrive": base[:2]}


def put(path, size=100, ahead=0):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "wb") as f:
		f.write(b"x" * size)
	if ahead:
		later = time.time() + ahead
		os.utime(path, (later, later))


temp = os.path.join(local, "Temp")
put(os.path.join(temp, "tmp12345678", "model.gguf"), 3000)
put(os.path.join(temp, "setup.tmp"), 2000)
put(os.path.join(temp, "new-folder", "inside", "fresh.txt"), 500, ahead=5 * 86400)
put(os.path.join(local, "pip", "cache", "wheels", "a.whl"), 4000)
documents = os.path.join(home, "Documents")
put(os.path.join(documents, "letter.txt"), 700)
# A junction in Temp leads to the documents: neither followed nor removed.
_winapi.CreateJunction(documents, os.path.join(temp, "link-to-documents"))

places = D.places(environment)
check([p.ident for p in places][:2] == ["temp", "pip"] and all(p.path.startswith(local) or ".cargo" in p.path for p in places), "the places are fixed, in the profile")
check(D.places({}) == [], "no profile, no places")
check(D.safeRoot(temp, home) and D.safeRoot(os.path.join(local, "pip", "cache"), home), "temporary files and caches may be cleared")
for bad in (home, documents, os.path.join(base), os.path.join(home, "AppData"), os.path.join(temp, "link-to-documents"), os.path.join(home, "nothing")):
	check(not D.safeRoot(bad, home), f"never cleared: {bad}")

later = time.time() + 3 * 86400  # three days from now, so that what was just made is old, and what was dated ahead is not
found = D.leftovers(places, home, now=later)
names = {group.place.ident: sorted(os.path.basename(p) for p, _size in group.items) for group in found}
check(names == {"temp": ["setup.tmp", "tmp12345678"], "pip": ["wheels"]}, f"only what is old, never a link: {names}")
check(not D.leftovers(places, home), "nothing that was made just now is old")
check([p.ident for p in D.asked("delete the temporary files", places)] == ["temp"], "the temporary files alone when they are named")
check(len(D.asked("clean up my drive", places)) == len(places), "every place for the drive")

# --- Deleting ---

question = D.question(found)
check("Delete these for good?" in question and "Temporary files" in question and "Python's saved downloads" in question
	and "cannot be brought back" in question and "not touched" in question, question)
freed, deleted, left = D.delete(found)
check((freed, deleted, left) == (9000, 3, 0), f"what was deleted: {freed}, {deleted}, {left}")
check(os.path.isfile(os.path.join(documents, "letter.txt")) and os.path.isfile(os.path.join(temp, "new-folder", "inside", "fresh.txt")), "the documents and what is new stay")
check(os.path.isdir(temp) and os.path.isdir(os.path.join(local, "pip", "cache")), "the places themselves stay")

# A folder with a file a program holds open is left whole.
put(os.path.join(temp, "busy", "a.log"), 100)
put(os.path.join(temp, "busy", "b.log"), 100)
found = D.leftovers(places, home, now=later)
with open(os.path.join(temp, "busy", "b.log"), "rb"):
	freed, deleted, left = D.delete(found)
check(left == 1 and freed == 0 and sorted(os.listdir(os.path.join(temp, "busy"))) == ["a.log", "b.log"], f"a folder in use is left as it was: {freed}, {left}")

stop = threading.Event()
stop.set()
check(D.delete(D.leftovers(places, home, now=later), stop) == (0, 0, 0), "a stop deletes nothing more")

# --- Measuring a drive ---

root = os.path.join(base, "drive")
for path, size in (("Users/me/OneDrive/Music/old/song.mp3", 8 << 20), ("Users/me/AppData/Roaming/nvda/addons/visionClaw/data/models/m/model.gguf", 9 << 20),
		("Windows/System32/a.dll", 1 << 20), ("Program Files/Big/big.exe", 2 << 20)):
	put(os.path.join(root, *path.split("/")), size)
_winapi.CreateJunction(os.path.join(root, "Users", "me"), os.path.join(root, "again"))
sizes, total, denied = D.scan(root)
check(total == 20 << 20 and denied == 0, f"every file counted once, a junction not followed: {total}")
me = os.path.join(root, "Users", "me")
mine = D.choices(sizes, root + os.sep, me, os.path.join(me, "AppData", "Roaming"), os.path.join(me, "AppData", "Local"),
	os.path.join(me, "AppData", "Roaming", "nvda", "addons", "visionClaw", "data"))
check(mine[0][1] == "VisionClaw's local AI models" and "Manage models" in mine[0][2], f"the models are named for what they are: {mine[0]}")
check(mine[1][1] == "the folder old in Music in OneDrive" and "Free up space" in mine[1][2], f"a folder of OneDrive, said in words: {mine[1]}")
check(("the program folder Big", "If you do not use it, uninstall it in Settings, Apps.") in [(what, todo) for _size, what, todo in mine],
	"a program is named by its own folder")
report = D.reportText("C:\\", 600 << 30, 900 << 30, [(20 << 30, "Windows")], [], mine, binSize=1 << 30, unread=3 << 30)
check(report.startswith("Drive C has ") and "600 GB free of 900 GB" in report and "Room is not short" in report and "1. VisionClaw's local AI models" in report
	and "empty the Recycle Bin" in report and "could not be measured" in report and "no temporary files" in report, report)
check("Room is short" in D.reportText("C:\\", 5 << 30, 900 << 30, [], [], []), "a full drive is said")

# --- The two tools, from the request to the answer ---

from visionClaw import disktools  # noqa: E402

tools = {}


def add(name, description, fn, fields=None, **options):
	tools[name] = (fn, options)


asked, answers = [], []


def mustAgree(text):
	asked.append(text)
	if not answers.pop(0):
		raise RuntimeError("You said no.")


class Task:
	def __init__(self, request):
		self.request, self.cancel, self.said = request, threading.Event(), []

	def emit(self, kind, text):
		self.said.append(text)

	def check(self):
		pass


usage = lambda root: types.SimpleNamespace(free=600 << 30, total=900 << 30, used=300 << 30)  # noqa: E731
plugin = types.SimpleNamespace(dataDir=os.path.join(home, "data"))
disktools.register(add, plugin, lambda *args, **kw: {}, mustAgree, lambda: (0, 0), environment, usage)
check(tools["disk_space"][1].get("looks") and tools["clean_disk"][1].get("changes"), "one looks, one changes")

real = D.scan
put(os.path.join(home, "data", "models", "m", "model.gguf"), 6 << 20)
D.scan = lambda root, cancel=None, **kw: real(home)  # what is measured is the test's own profile
D.DAYS = -1
try:
	put(os.path.join(temp, "old", "x.bin"), 1000)
	answers[:] = [False]
	try:
		tools["clean_disk"][0](Task("clean up my drive"), "clean up my drive")
		check(False, "a no ends it")
	except RuntimeError:
		pass
	check(os.path.isfile(os.path.join(temp, "old", "x.bin")) and "Delete these for good?" in asked[-1], "after a no everything is there")
	answers[:] = [True]
	said = tools["clean_disk"][0](Task(OWNER), OWNER)
	check(said.startswith("Deleted ") and "now has 600 GB free" in said and "yours to decide about" in said and "Safe to delete" not in said, said)
	check(not os.path.exists(os.path.join(temp, "old")) and os.path.isfile(os.path.join(temp, "new-folder", "inside", "fresh.txt")), "deleted, and what is new stays")
	said = tools["clean_disk"][0](Task("free up space"), "free up space")
	check(said.endswith("Nothing was deleted.") and len(asked) == 2, f"with nothing old, nothing is asked: {said}")
	said = tools["disk_space"][0](Task("why is my drive full"), "why is my drive full")
	check(said.startswith("Drive ") and "VisionClaw's local AI models" in said, said)
finally:
	D.scan, D.DAYS = real, 2

print(f"{done[0]} checks")
print("OK")
