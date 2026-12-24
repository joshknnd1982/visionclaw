# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An NVDA add-on VisionClaw did not write, got from NVDA's Add-on Store or a GitHub releases page (claw/addonget.py, addongettools.py): the words, which add-on of the
Store is meant, the questions, and the tool with stand-ins for NVDA, its Store and GitHub. Nothing goes online and nothing is installed anywhere."""
import json
import os
import shutil
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
from visionClaw.claw import addonget, gittool, planner, toolpacks  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402

base = tempfile.mkdtemp(prefix="vc-addonget-")
# How many of the 12 held-out wordings were read as written at their first run, on 2026-12-24.
HELD_AT_FIRST = 11


def score(name):
	with open(os.path.join(harness.ROOT, "tests", "eval", "addons-get.json"), encoding="utf-8") as f:
		items = [item for item in json.load(f)["wordings"] if item["set"] == name]
	missed = []
	for item in items:
		found = addonget.wish(item["say"])
		job = found["job"] if found and planner.hint(item["say"]) == addonget.JOB else "none"
		if job != item["job"] or job != "none" and (found["from"] != item["from"] or found["name"].lower() != item["name"].lower()):
			missed.append((item["say"], found, planner.hint(item["say"])))
	return len(items) - len(missed), missed


STORE = [
	{"id": "clock", "name": "Clock", "description": "Announces the time on the hour, with chimes.", "publisher": "Hrvoje", "version": "2026.1", "licence": "GPL v2", "url": "https://github.com/x/clock/releases/download/1/clock.nvda-addon",
		"sha256": "AB" * 32, "channel": "stable"},
	{"id": "clockAndCalendar", "name": "Clock and calendar for NVDA", "description": "A clock, a timer and a calendar.", "publisher": "Abdel", "version": "20.0", "licence": "GPL v2",
		"url": "https://example.org/files/cc.nvda-addon", "sha256": "cd" * 32, "channel": "stable"},
	{"id": "brailleExtender", "name": "Braille Extender", "description": "Improves braille support: tables, shortcuts, one-hand input.", "publisher": "André", "version": "2026.2", "licence": "GPL v2",
		"url": "https://github.com/x/be/releases/download/1/be.nvda-addon", "sha256": "ef" * 32, "channel": "beta"},
	{"id": "speechHistory", "name": "Speech History", "description": "Review and copy what NVDA said.", "publisher": "James", "version": "1.9", "licence": "GPL v2", "url": "http://plain.example/sh.nvda-addon", "sha256": "12" * 32,
		"channel": "stable"},
]


def words():
	right, missed = score("dev")
	assert not missed, missed
	right, missed = score("held")
	assert right >= HELD_AT_FIRST, (right, missed)
	# "Install the add-on ..." without where from stays an add-on VisionClaw wrote; a tool from GitHub stays a tool.
	assert addonget.wish("install the add-on time announcer") is None and planner.hint("install the add-on time announcer") == "install_made"
	assert addonget.wish("install fd from github.com/sharkdp/fd") is None and toolpacks.wish("install fd from github.com/sharkdp/fd")["github"]
	assert not (toolpacks.wish("install the NVDA add-on at https://github.com/josephsl/wintenApps") or {}).get("github")
	found = addonget.wish("update the add-on Clock from the store")
	assert found["update"] and found["name"] == "Clock" and found["from"] == addonget.STORE


def choosing():
	found, sure = addonget.inStore(STORE, "Clock")
	assert sure and found[0]["id"] == "clock"
	found, sure = addonget.inStore(STORE, "clockandcalendar")
	assert sure and found[0]["id"] == "clockAndCalendar"
	found, sure = addonget.inStore(STORE, "calendar")
	assert not sure and [addon["id"] for addon in found] == ["clockAndCalendar"]
	found, sure = addonget.inStore(STORE + [dict(STORE[0], id="clock2")], "clock")
	assert not sure and len(found) == 2
	assert addonget.inStore(STORE, "Golden Cursor") == ([], False) and addonget.inStore(STORE, "") == ([], False)
	question, choices = addonget.pick("clock", STORE[:2])
	assert "2 add-ons that fit clock" in question and choices == ["Clock, version 2026.1, by Hrvoje", "Clock and calendar for NVDA, version 20.0, by Abdel", "None of these"]
	assert [addon["id"] for addon in addonget.searched(STORE, "braille")] == ["brailleExtender"] and [addon["id"] for addon in addonget.searched(STORE, "an add-on that reads the clock")] == ["clock", "clockAndCalendar"]
	assert addonget.searched(STORE, "subtitles") == [] and addonget.searched(STORE, "the") == []
	text = addonget.foundText("braille", addonget.searched(STORE, "braille"))
	assert "has 1 add-on about braille:" in text and "Braille Extender, version 2026.2: Improves braille support" in text and text.endswith("To get one, say: install the add-on Braille Extender from the add-on store."), text
	assert "has no add-on whose name or description is about subtitles" in addonget.foundText("subtitles", [])
	# Nothing the user hears ends in the middle: a long description is said in whole sentences, and that the Store says more of it. Read in the Store's own list on 2026-12-24, where 215 of 656 were cut.
	first = "An advanced clock and calendar for NVDA."
	long = dict(STORE[0], description=first + "\r\nNVDA+F12, get the time.\r\n- Say it " + "again and " * 40 + "again.", publisher="Hrvoje Katic <hrvojekatic@gmail.com>, Abdel <abdelkrim.bensaid@gmail.com")
	text = addonget.foundText("clock", [long, STORE[1]])
	assert f"version 2026.1: {first} NVDA+F12, get the time. There is more in the Store.\n" in text and "..." not in text and text.count("There is more") == 1, text
	question = addonget.storeQuestion(long)
	assert f"The Store says of it: {first} NVDA+F12, get the time. It says more there" in question and "..." not in question and "Its publisher is Hrvoje Katic, Abdel. " in question and "gmail" not in question, question
	assert "It says more there" not in addonget.storeQuestion(STORE[0])
	# One sentence that is longer than that is said whole.
	one = "This add-on reads " + "one thing and " * 40 + "nothing else"
	assert one + "." in addonget.storeQuestion(dict(STORE[0], description=one)) and "It says more there" not in addonget.storeQuestion(dict(STORE[0], description=one))
	assert gittool.told("Works with e.g. Word. It is free!") == ("Works with e.g. Word. It is free!", False) and gittool.told("") == ("", False)
	assert gittool.told("It does:\n- one\n- two " + "x " * 200, 30) == ("It does: one.", True) and gittool.told("Reads it. It does:\n- " + "x " * 200, 30) == ("Reads it.", True)
	# The question is made of the Store's own facts, and says what an add-on can do and who installs it.
	question = addonget.storeQuestion(STORE[0])
	for part in ("Get the NVDA add-on Clock, version 2026.1, from NVDA's Add-on Store?", "Its publisher is Hrvoje.", "The Store says of it: Announces the time on the hour, with chimes.", "Its licence is GPL v2.",
			"Its file comes from github.com", "the SHA-256 the Store gives", "runs inside NVDA and can do whatever NVDA can", "Nobody at VisionClaw has checked this add-on",
			"NVDA asks its own question before it installs it", "VisionClaw never restarts NVDA by itself", "VisionClaw does not remove add-ons it did not write."):
		assert part in question, (part, question)
	assert "channel" not in question and "It is in the beta channel of the Store." in addonget.storeQuestion(STORE[2]) and addonget.storeQuestion(STORE[0], "2025.3").startswith("Update the NVDA add-on Clock from version 2025.3 to 2026.1?")
	assert addonget.storeProblem(STORE[0]) == "" and "no https address" in addonget.storeProblem(STORE[3]) and "no checksum" in addonget.storeProblem(dict(STORE[0], sha256="abc"))
	# From GitHub: only a file that ends in .nvda-addon, of this very release, with GitHub's checksum.
	def asset(name, **more):
		return dict({"name": name, "size": 40000, "digest": "sha256:" + "a" * 64, "browser_download_url": f"https://github.com/o/r/releases/download/v1/{name}", "state": "uploaded"}, **more)
	files, why = addonget.assets({"tag_name": "v1", "assets": [asset("r-1.0.nvda-addon"), asset("r-1.0.zip"), asset("source.tar.gz")]}, "o/r")
	assert [one["name"] for one in files] == ["r-1.0.nvda-addon"] and not why
	assert addonget.assets({"tag_name": "v1", "assets": [asset("r.nvda-addon", digest=None)]}, "o/r") == ([], "GitHub gives no checksum for its add-on file, so VisionClaw cannot tell whether it would arrive whole, and does not download it.")
	assert addonget.assets({"tag_name": "v1", "assets": [asset("r.zip")]}, "o/r")[1] == "Its newest release has no file that ends in .nvda-addon."
	assert addonget.assets({"tag_name": "v1", "assets": [dict(asset("r.nvda-addon"), browser_download_url="https://evil.example/r.nvda-addon")]}, "o/r")[0] == []
	found = gittool.facts("o/r", {"description": "Reads the weather", "license": {"spdx_id": "GPL-2.0"}}, {"tag_name": "v1", "published_at": "2026-12-01T00:00:00Z"}, files[0])
	question = addonget.gitQuestion(found)
	for part in ("Get the NVDA add-on file r-1.0.nvda-addon from GitHub?", "of the repository o/r at github.com", "This add-on does not come from NVDA's Add-on Store.", "not who made it or what it does", "runs inside NVDA"):
		assert part in question, (part, question)


def tool():
	"""addongettools.py with stand-ins for NVDA, its Store, its installer and GitHub."""
	state = {"store": STORE, "installed": {"speechHistory": "1.9"}, "pending": [], "yes": True, "handed": [], "restartAsked": 0, "appx": False}

	class Model:
		def __init__(self, facts):
			self.addonId, self.displayName, self.description, self.publisher = facts["id"], facts["name"], facts["description"], facts["publisher"]
			self.addonVersionName, self.license, self.URL, self.sha256 = facts["version"], facts["licence"], facts["url"], facts["sha256"]

	def latest():
		if state["store"] is None:
			raise OSError("offline")
		found = {}
		for facts in state["store"]:
			found.setdefault(facts["channel"], {})[facts["id"]] = Model(facts)
		return found
	sys.modules["addonStore"] = types.SimpleNamespace(dataManager=types.SimpleNamespace(addonDataManager=types.SimpleNamespace(getLatestCompatibleAddons=latest)))
	sys.modules["addonStore.dataManager"] = sys.modules["addonStore"].dataManager

	class Bundle:
		def __init__(self, path):
			with open(path, "rb") as f:
				data = f.read()
			if not data.startswith(b"ADDON:"):
				raise OSError("no add-on")
			name, version = data[6:].decode().split(":")
			self.manifest = {"name": name, "version": version}

	def available():
		return [types.SimpleNamespace(name=name, version=version, isPendingRemove=False, isPendingInstall=name in state["pending"], isInstalled=name not in state["pending"])
			for name, version in list(state["installed"].items()) + [(name, "new") for name in state["pending"]]]
	sys.modules["addonHandler"] = types.SimpleNamespace(AddonBundle=Bundle, getAvailableAddons=available)
	sys.modules["config"] = types.SimpleNamespace(isAppX=False, conf={"visionClaw": {}})
	sys.modules["NVDAState"] = types.SimpleNamespace(shouldWriteToDisk=lambda: not state["appx"])

	def installAddon(parent, path):
		state["handed"].append(path)
		assert os.path.isfile(path), "the file is there while NVDA installs it"
		if state["yes"]:
			state["pending"].append(Bundle(path).manifest["name"])
		return state["yes"]
	popups = []
	addonGui = types.SimpleNamespace(installAddon=installAddon, promptUserForRestart=lambda: state.__setitem__("restartAsked", state["restartAsked"] + 1))
	sys.modules["gui"] = types.SimpleNamespace(mainFrame=types.SimpleNamespace(prePopup=lambda: popups.append("pre"), postPopup=lambda: popups.append("post")), addonGui=addonGui)
	sys.modules["gui.addonGui"] = addonGui
	import wx
	from visionClaw import addongettools
	wx.CallAfter = lambda fn, *args: fn(*args)
	downloads, asked, answers, made = [], [], [], {}
	files = {"https://github.com/x/clock/releases/download/1/clock.nvda-addon": b"ADDON:clock:2026.1", "https://github.com/o/weather/releases/download/v2/weather-2.0.nvda-addon": b"ADDON:weather:2.0",
		"https://github.com/x/be/releases/download/1/be.nvda-addon": b"not an add-on"}

	def download(url, dest, size=None, sha256=None, onProgress=None, cancel=None, hosts=None):
		downloads.append((url, sha256, hosts))
		if url not in files:
			raise ValueError("The file did not arrive whole")
		with open(dest, "wb") as f:
			f.write(files[url])

	def fetch(url, limit):
		if url.endswith("/releases/latest"):
			return json.dumps({"tag_name": "v2", "published_at": "2026-12-20T00:00:00Z", "assets": [{"name": "weather-2.0.nvda-addon", "size": 40000, "digest": "sha256:" + "b" * 64, "state": "uploaded",
				"browser_download_url": "https://github.com/o/weather/releases/download/v2/weather-2.0.nvda-addon"}]})
		return json.dumps({"full_name": "o/weather", "description": "Says the weather", "license": {"spdx_id": "GPL-2.0"}, "stargazers_count": 12})

	def ask(question, choices):
		asked.append((question, list(choices)))
		return answers.pop(0)
	work = os.path.join(base, "work")
	plugin = types.SimpleNamespace(clawAsk=ask, psKeep=types.SimpleNamespace(workFolder=lambda: work), tools=toolpacks.Tools(os.path.join(base, "tools"), run=None))
	addongettools.register(
		lambda name, description, fn, fields, **options: made.update({name: (fn, options)}), plugin, lambda *a, **k: None, lambda fn, *args, timeout=None: fn(*args), fetch=fetch, download=download)
	assert made["get_addon"][1]["changes"] and made["get_addon"][1]["readback"] is not None

	def say(words, *said):
		asked.clear()
		answers[:] = said
		task = taskModule.Task(words)
		try:
			return made["get_addon"][0](task, words), task
		except Exception as e:
			if type(e).__name__ != "ToolError":
				raise
			return str(e), task
		finally:
			assert not answers, (words, answers)
			assert not os.path.isdir(work) or not os.listdir(work), ("no downloaded file is left", os.listdir(work))
	# A look in the Store gets nothing.
	told, task = say("search the add-on store for braille")
	assert "Braille Extender, version 2026.2" in told and not asked and not downloads, told
	# By its name: one question with the Store's facts; a no downloads nothing.
	told, task = say("install the add-on Clock from the add-on store", 1)
	assert told == addonget.SAID_NO and not downloads and len(asked) == 1 and asked[0][0].startswith("Get the NVDA add-on Clock, version 2026.1") and asked[0][1] == ["Yes, get it", "No"], (told, asked)
	# A yes: downloaded with the Store's SHA-256, handed to NVDA, which asks its own question; then NVDA asks about the restart, and VisionClaw says what NVDA did.
	told, task = say("install the add-on Clock from the add-on store", 0)
	assert told.startswith("NVDA took the add-on Clock, version 2026.1. It works once NVDA has been restarted; NVDA asks you about that itself."), told
	assert downloads[-1][1] == "ab" * 32 and "github.com" in downloads[-1][2] and "release-assets.githubusercontent.com" in downloads[-1][2] and state["restartAsked"] == 1 and popups == ["pre", "post"], (downloads, popups)
	assert any("NVDA asks its own question now" in text for _at, _kind, text in task.log)
	# NVDA's own question answered with no: said so, the file deleted, and no restart asked about.
	state["yes"], state["pending"] = False, []
	told, task = say("install the add-on Clock from the add-on store", 0)
	assert told == addonget.declinedText("Clock") and state["restartAsked"] == 1, told
	state["yes"] = True
	# Several fit: the user chooses; "None of these" gets nothing.
	told, task = say("install the add-on calendar from the store", 1)
	assert told == "You chose none, so nothing was downloaded." and "1 add-ons that fit calendar" in asked[0][0] or "add-ons that fit calendar" in asked[0][0]
	# A no is the user's answer, not a step that did not work: nothing more is asked, and the answer says what was not done. Inside NVDA (2026-12-24), after the no to NVDA's own question, VisionClaw asked
	# "This step did not work ... What should VisionClaw do?", and then said only that it could not be done.
	from visionClaw.claw import orchestrator, planning, tools
	registry = tools.Registry()
	fn, options = made["get_addon"]
	registry.add(tools.Tool("get_addon", "get an add-on", fn, {"asked": {"type": "string", "maxLength": 300, "auto": True}}, **options))
	for words, said, yes, expected in (
			("install the add-on Clock from the add-on store", [0], False, addonget.declinedText("Clock")), ("install the add-on Clock from the add-on store", [1], True, addonget.SAID_NO),
			("install the add-on calendar from the store", [1], True, "You chose none, so nothing was downloaded.")):
		state["yes"], state["pending"], answers[:], asks = yes, [], said, []
		runner = orchestrator.Orchestrator(NoModel(), registry, lambda question, choices: asks.append(question) or 0, lambda: "", None)
		ended = runner.run(taskModule.Task(words))
		assert not asks and not answers and ended.answer.startswith(expected), (words, asks, ended.answer)
		assert planning.outcome(ended) is None, "a no says nothing about how the request was understood"
	assert addonget.declinedText("Clock").startswith("You said no to NVDA's own question")
	# Not in the Store; installed already in that version; a file that is no add-on; one over plain http; a Store that cannot be read.
	told, task = say("install the add-on Golden Cursor from the store")
	assert told == addonget.notInStore("Golden Cursor") and not asked
	count = len(downloads)
	told, task = say("install the add-on Speech History from the store")
	assert "no https address" in told and not asked and len(downloads) == count
	state["installed"]["clock"], state["pending"] = "2026.1", []
	told, task = say("install the add-on Clock from the store")
	assert told == addonget.sameVersion("Clock", "2026.1") and not asked and len(downloads) == count
	state["installed"]["clock"] = "2025.3"
	told, task = say("update the add-on Clock from the store", 1)
	assert asked[0][0].startswith("Update the NVDA add-on Clock from version 2025.3 to 2026.1?")
	del state["installed"]["clock"]
	told, task = say("install the add-on Braille Extender from the store", 0)
	assert "is no add-on that NVDA can read, so it was deleted" in told and len(state["handed"]) == 3, told
	state["store"] = None
	told, task = say("install the add-on Clock from the store")
	assert told == addonget.NO_STORE and not asked
	state["store"] = STORE
	# From a GitHub releases page the user names: the question says it is not from the Store; the file is held against GitHub's size and SHA-256.
	state["pending"] = []
	told, task = say("install the NVDA add-on at https://github.com/o/weather", 0)
	assert told.startswith("NVDA took the add-on weather-2.0, version 2.0.") and "This add-on does not come from NVDA's Add-on Store." in asked[0][0] and downloads[-1] == (
		"https://github.com/o/weather/releases/download/v2/weather-2.0.nvda-addon", "b" * 64, gittool.HOSTS), (told, downloads[-1])
	# A copy of NVDA that installs no add-ons: said before anything is looked up.
	state["appx"] = True
	told, task = say("install the add-on Clock from the store")
	assert told == addonget.NO_ADDONS_HERE and not asked
	state["appx"] = False
	told, task = say("please tidy my desk")
	assert told.startswith("Which add-on, and from where?")


class NoModel:
	"""Every request here is read by plain code."""

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False}

	def chat(self, role, messages, *args, **options):
		raise AssertionError("a model was asked: " + str(messages[-1]["content"])[:200])


def olderRequests():
	"""No request that was asked of VisionClaw before is taken."""
	import oldersets
	older = oldersets.texts(("addons-get",))
	taken = [(name, text) for text, name in older.items() if addonget.wish(text) is not None]
	assert len(older) > 3000 and not taken, (len(older), taken[:10])


def main():
	try:
		olderRequests()
		words()
		choosing()
		tool()
	finally:
		shutil.rmtree(base, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	if "--held" in sys.argv:
		print(score("held"))
	else:
		main()
