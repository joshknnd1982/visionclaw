# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scripts for other screen readers than NVDA (claw/readerscripts.py): which screen reader the words ask a script for, what plain code reads as wrong in one, and what
the user is told about putting it in place. Files are made only in a folder of the test's own. The same from the words to the files, with a scripted Goose, is in
tests/test_goose_attached.py."""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
from visionClaw.claw import goose, goosehints, planner, readerscripts as r  # noqa: E402

base = tempfile.mkdtemp(prefix="vc-readers-")
SHORT = {r.JAWS: "jaws", r.SANDFLY: "sandfly", r.SREADER: "sreader", "": "none"}
# How many of the 12 held-out wordings were read as written at their first run, on 2026-12-24.
HELD_AT_FIRST = 12


def score(name):
	with open(os.path.join(harness.ROOT, "tests", "eval", "reader-scripts.json"), encoding="utf-8") as f:
		items = [item for item in json.load(f)["wordings"] if item["set"] == name]
	missed = [(item["say"], r.wanted(item["say"])) for item in items if SHORT[r.wanted(item["say"])] != item["reader"]]
	return len(items) - len(missed), missed


def words():
	right, missed = score("dev")
	assert not missed, missed
	right, missed = score("held")
	assert right >= HELD_AT_FIRST, (right, missed)
	# JAWS is JAWS for Windows by Freedom Scientific, of Vispero, however it is named.
	for text in ("write a script for Freedom Scientific JAWS that says the time", "make a Vispero JAWS for Windows script for Excel", "write a JAWS for Windows script that reads the title",
			"write scripts for Freedom Scientific's JAWS for my editor", "create a script for the Vispero JAWS screen reader"):
		assert r.wanted(text) == r.JAWS, text
	assert "JAWS for Windows, the screen reader by Freedom Scientific" in r.says(r.JAWS) and all("nothing depends on sight" in r.says(reader) for reader in r.NAMES)
	# An NVDA add-on stays what it was; such a script is a coding task for Goose where Goose takes requests that do not name it.
	assert r.named("write an NVDA add-on that beeps") == r.NVDA and r.wanted("write an NVDA add-on that beeps") == ""
	goose.setState(True, goose.ASK_ME, [])
	try:
		assert goose.jobOf("write a JAWS script for Notepad that says the time") == goose.TASK and planner.hint("write a SandFly script that says the battery level") == goose.TASK
		goose.setState(True, goose.NAMED, [])
		assert goose.unnamed("write a JAWS script for Notepad that says the time") is None
	finally:
		goose.setState(False)
	import oldersets
	older = oldersets.texts(("reader-scripts",))
	taken = [(name, text) for text, name in older.items() if r.wanted(text)]
	assert len(older) > 3000 and not taken, taken[:8]
	# Each has its notes, which the notes' own test holds to their form, and its sentence for Goose's model.
	for reader in r.NAMES:
		assert goosehints._FOR[reader][0] == r.NOTES[reader] and all(goosehints.shipped(name) for name in goosehints._FOR[reader]) and "run nothing" in r.says(reader), reader
	assert ".jss" in r.says(r.JAWS) and "local manifest" in r.says(r.SANDFLY) and "export const manifest" in r.says(r.SREADER)


def put(folder, name, text):
	os.makedirs(os.path.join(base, folder), exist_ok=True)
	with open(os.path.join(base, folder, name), "w", encoding="utf-8", newline="\n") as f:
		f.write(text)
	return os.path.join(base, folder)


JSS = 'include "hjconst.jsh"\n\n; says the time\nScript SayTheTime ()\nSayMessage (OT_USER_REQUESTED_INFORMATION, "It is noon")\nEndScript\n\nint function Twice (int n)\nreturn n * 2\nEndFunction\n'
LUA = "-- battery\nlocal manifest = {\n\tid = 'battery',\n\tname = 'Battery',\n\tauthor = 'Me',\n\tminApiVersion = 10,\n\ttestedApiVersion = 10,\n\tpermissions = { 'speech' },\n}\nsf.speak('ready')\n"
JS = "export const manifest = {\n\tid: 'caller',\n\tname: 'Who calls',\n\tauthor: 'Me',\n\tpermissions: ['speech'],\n};\nbacktalk.speak('ready');\n"


def reading():
	# JAWS: a script that is whole; one that is begun and not ended; a key for a script that is not there; no documentation.
	folder = put("jaws", "notepad.jss", JSS)
	put("jaws", "notepad.jkm", "[Common Keys]\nControl+Shift+T=SayTheTime\n")
	put("jaws", "notepad.jsd", ":script SayTheTime\n:Synopsis Says the time\n:Description Says the time of day.\n")
	assert r.problems(r.JAWS, folder) == [], r.problems(r.JAWS, folder)
	put("jaws", "notepad.jss", JSS.replace("EndScript\n", ""))
	assert r.problems(r.JAWS, folder) == ["In notepad.jss, 1 script begin and 0 end: each begins with Script and its name and ends with EndScript."], r.problems(r.JAWS, folder)
	put("jaws", "notepad.jss", JSS)
	put("jaws", "notepad.jkm", "Control+Shift+T=SayTheTime\nControl+Shift+D=SayTheDate\n")
	found = r.problems(r.JAWS, folder)
	assert len(found) == 2 and "has no section" in found[0] and "gives a key to the script SayTheDate, which no .jss file here has" in found[1], found
	os.remove(os.path.join(folder, "notepad.jkm"))
	os.remove(os.path.join(folder, "notepad.jsd"))
	assert r.problems(r.JAWS, folder) == ["There is no file with the ending .jsd, so JAWS's keyboard help has nothing to say about the scripts."]
	assert r.problems(r.JAWS, put("empty", "readme.txt", "x")) == ["There is no file with the ending .jss, which is the script's source."]
	# A comment that holds the word EndScript ends nothing.
	assert "1 script begin and 0 end" in r.problems(r.JAWS, put("comment", "a.jss", "Script A ()\n; EndScript\n"))[0]
	# SandFly: the manifest first, with every field it must have.
	folder = put("sandfly", "battery.lua", LUA)
	assert r.problems(r.SANDFLY, folder) == []
	put("sandfly", "battery.lua", LUA.replace("\ttestedApiVersion = 10,\n", "").replace("\tauthor = 'Me',\n", ""))
	assert r.problems(r.SANDFLY, folder) == ["The manifest lacks author, testedApiVersion."]
	put("sandfly", "battery.lua", "sf.speak('hi')\n" + LUA)
	assert r.problems(r.SANDFLY, folder) == ["The script does not begin with its manifest: the first statement is local manifest = { ... }."]
	put("sandfly", "battery.lua", LUA)
	put("sandfly", "extra.lua", "return {}\n")
	assert "none is called main.lua" in r.problems(r.SANDFLY, folder)[0]
	# SReader: the manifest of Backtalk's scripts.
	folder = put("sreader", "caller.js", JS)
	assert r.problems(r.SREADER, folder) == []
	put("sreader", "caller.js", JS.replace("\tauthor: 'Me',\n", ""))
	assert r.problems(r.SREADER, folder) == ["The manifest lacks author."]
	put("sreader", "caller.js", "backtalk.speak('x');\n")
	assert "it holds export const manifest" in r.problems(r.SREADER, folder)[0]
	assert r.task(["The manifest lacks author."]).endswith("- The manifest lacks author.") and "change nothing else" in r.task(["x"])


def telling():
	# Where JAWS keeps a user's scripts on a computer is looked for, the newest version first, and never written to.
	home = os.path.join(base, "home")
	for version in ("2025", "2027"):
		os.makedirs(os.path.join(home, "Freedom Scientific", "JAWS", version, "Settings", "enu"))
	environ = {"APPDATA": home}
	assert r.jawsFolders(environ) == [os.path.join(home, "Freedom Scientific", "JAWS", "2027", "Settings", "enu"), os.path.join(home, "Freedom Scientific", "JAWS", "2025", "Settings", "enu")]
	assert r.jawsFolders({"APPDATA": os.path.join(base, "none")}) == [] and r.jawsFolders({}) == []
	folder = put("told", "notepad.jss", JSS)
	text = r.after(r.JAWS, folder, environ=environ)
	for part in ("The script for JAWS for Windows, Freedom Scientific's screen reader, is written: notepad.jss, in " + folder, "VisionClaw has not compiled it and has not tried it in JAWS.", os.path.join(home, "Freedom Scientific", "JAWS", "2027", "Settings", "enu"),
			"press Control+S there: that saves and compiles it", "take the files out of that folder again"):
		assert part in text, (part, text)
	assert "in your user folder under AppData" in r.after(r.JAWS, folder, environ={}) and "VisionClaw read it and found: The manifest lacks author." in r.after(r.SANDFLY, folder, ["The manifest lacks author."])
	text = r.after(r.SANDFLY, put("told2", "battery.lua", LUA))
	assert "battery.lua" in text and "has not tried it in SandFly" in text and "Scripts, Import script" in text and "names the permissions" in text and "Remove" in text, text
	text = r.after(r.SREADER, put("told3", "caller.js", JS))
	assert "has not tried it in SReader" in text and "its own guide could not be read" in text and "Backtalk's steps" in text, text


def main():
	try:
		reading()
		telling()
		words()
	finally:
		shutil.rmtree(base, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	if "--held" in sys.argv:
		print(score("held"))
	else:
		main()
