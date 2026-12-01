# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A request to go somewhere, read against the window in front first (claw/infront.py, the orchestrator's
_inFront, planner.decided). The owner, 2026-11-25: "go to the privacy and security" inside NVDA's own settings
opened Windows' Privacy settings page. Plain Python, stand-in windows and a scripted model; no NVDA.

  python tests/test_infront.py
"""
import glob
import json
import os

import harness  # noqa: F401
from visionClaw.claw import infront, planner, tools, understand

EVAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")
WINDOWS = json.load(open(os.path.join(EVAL, "infront.json"), encoding="utf-8"))["windows"]
NVDA, WEB, NOTEPAD = WINDOWS["nvda-settings"], WINDOWS["web-shop"], WINDOWS["notepad"]


def read(text, window):
	taken = infront.meant(text, window["things"], window["place"])
	return taken.text if taken else None


# What Josh asked, in NVDA's own settings: the page of the dialog, never Windows' settings.
assert read("go to the privacy and security", NVDA) == "go to the Privacy and Security page"
assert read("go to privacy settings", NVDA) == "go to the Privacy and Security page"
assert read("Go to privacy and security.", NVDA) == "go to the Privacy and Security page"
assert read("could you please open the advanced settings", NVDA) == "go to the Advanced page"
# Words that say it is elsewhere keep the request as it was; unless they are the thing's own name.
for said in ("open windows privacy settings", "go to windows update", "Go into my windows settings", "open notepad",
		"open the downloads folder", "go to bbc.co.uk", "open privacy and security settings in windows"):
	assert read(said, NVDA) is None, said
assert read("go to windows ocr", NVDA) == "go to the Windows OCR page"
# Words that say which kind of thing already stay in the window: the placing job reads them.
assert read("go to the braille page", NVDA) is None and read("go to the logging level combo box", NVDA) is None
# Only a request to go somewhere, open or show something, and only one thing.
for said in ("what is the privacy and security page", "turn off speak typed characters", "how do I go to privacy",
		"go to privacy, then turn on the logging", "privacy"):
	assert read(said, NVDA) is None, said
# A control of the page.
assert read("go to logging level", NVDA) == "go to the Logging level combo box"
# A thing that is unavailable or not shown is passed over.
gone = {"place": NVDA["place"], "things": [["Privacy and Security", "LISTITEM", "LIST", ["UNAVAILABLE"]]]}
assert read("go to privacy", gone) is None
# Two different things as good: nothing is decided here.
two = {"place": NVDA["place"], "things": [["Speech", "LISTITEM", "LIST"], ["Speech", "BUTTON", "DIALOG"], ["Speech viewer", "LISTITEM", "LIST"],
	["Document Formatting", "LISTITEM", "LIST"], ["Document Navigation", "LISTITEM", "LIST"]]}
assert read("go to speech", two) == "go to the Speech page"
assert read("go to document", two) is None
# A list of items is pages only in a dialog: elsewhere a list item is left to the other jobs.
assert read("go to privacy and security", WINDOWS["win-settings"]) is None
assert read("go to audio", WINDOWS["reaper-prefs"]) == "go to the Audio page"
assert read("open the keyboard settings", WINDOWS["reaper-prefs"]) == "go to the Keyboard Multitouch page"
# A web page in browse mode: a heading first to go to, a link first to open.
assert read("go to refund policy", WEB) == "go to the heading Refund policy"
assert read("open refund policy", WEB) == "click the Refund policy link"
assert read("open privacy", WEB) == "click the Privacy link"
# A button opened is clicked; gone to, the focus is put on it.
assert read("open settings", NOTEPAD) == "click the Settings button"
assert read("open notepad settings", NOTEPAD) == "click the Settings button"
assert read("go to the edit menu", NOTEPAD) is None
# Things given as dicts, as the add-on reads them from NVDA (fixruntime.windowNodes), with what holds them.
node = {"name": "Privacy and Security", "role": "LISTITEM", "states": ["SELECTABLE"], "up": {"role": "LIST"}}
assert infront.meant("go to privacy", [node], NVDA["place"]).text == "go to the Privacy and Security page"
# The job the reading names.
assert infront.meant("go to privacy", NVDA["things"], NVDA["place"]).job == "go_to_control"
assert infront.meant("open privacy", WEB["things"], WEB["place"]).job == "click"
assert infront.meant("go to shipping", WEB["things"], WEB["place"]).job == "go_to"
# A fault is no fault.
assert infront.meant("go to privacy", [object()], None) is None

# The planner takes the job of a request read against the window, whatever another word of the thing's name points to.
registry = tools.Registry()
for name in ("go_to_control", "click_item", "nvda_log", "touch_gesture", "list_items"):
	registry.add(tools.Tool(name, name, lambda task, **kw: "done", {}, looks=True))
said = "go to the Logging level combo box"
facts = {infront.FACT: (said, "go_to_control")}
if "go_to_control" in planner.available(registry):
	assert planner.decided(said, registry, None, facts) == "go_to_control"
	assert planner.decided("go to the logging level combo box", registry, None, {infront.FACT: ("other words", "go_to_control")}) != "go_to_control" or \
		planner.hint("go to the logging level combo box") == "go_to_control"

# --- Whole requests through the orchestrator, with a scripted model ---

from test_core import FakeRuntime, makeRegistry, script  # noqa: E402
from visionClaw.claw import orchestrator  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402

asked = []


def thingsHere():
	asked.append(1)
	return NVDA["things"], NVDA["place"]


orch = orchestrator.Orchestrator(FakeRuntime(script(forms=[{"setting": "speech.rate", "value": "70"}] * 6)), makeRegistry({}),
	lambda question, choices: 0, lambda: "Program: nvda.")
orch.understanding = understand.Grammar(None)
orch.thingsHere = thingsHere
task = taskModule.Task("go to privacy settings")
orch.run(task)
assert asked == [1] and task.request == "go to the Privacy and Security page", (asked, task.request)
assert task.inFront == ("go to the Privacy and Security page", "go_to_control")
assert any("Understood as: go to the Privacy and Security page." in str(entry) for entry in task.log), task.log
# A request that asks nothing of a place does not read the window.
asked.clear()
task = orch.run(taskModule.Task("make nvda speak faster"))
assert asked == [] and task.state == taskModule.DONE and not task.inFront, (asked, task.log)
# A fault of reading the window is no fault of the request.


def broken():
	raise OSError("no window")


orch.thingsHere = broken
task = orch.run(taskModule.Task("go to privacy settings"))
assert task.request == "go to privacy settings" and not task.inFront

# --- The sets written before the code ---

import eval_infront  # noqa: E402

right, changed, kept, same = eval_infront.score("infront")
assert right == changed and kept == same, (right, changed, kept, same)
# Measured on 2026-11-25 at its first run, and spent since: 14 of 14, and 13 of 13 left alone.
right, changed, kept, same = eval_infront.score("infront-held")
assert right >= 14 and kept == same, (right, changed, kept, same)
# No known request and no request of an older evaluation set is taken in any of the stand-in windows.
texts = [t for ts in json.load(open(os.path.join(EVAL, "known.json"), encoding="utf-8"))["jobs"].values() for t in ts]
for path in sorted(glob.glob(os.path.join(EVAL, "requests*.json"))):
	texts += [i["request"] for i in json.load(open(path, encoding="utf-8")).get("requests", [])
		if isinstance(i, dict) and isinstance(i.get("request"), str)]
grammar = understand.Grammar(None)
for name, window in WINDOWS.items():
	taken = [text for text in dict.fromkeys(texts) if infront.meant(grammar.read(text).text, window["things"], window["place"])]
	assert not taken, (name, taken)
print("OK")
