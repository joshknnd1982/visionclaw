# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The box "Tokens per second of the last answer" in every window where a model answers (speedui.py, Part A of Phase 1
of docs/PLAN-chatbot.md), with the real wxPython and stand-ins for NVDA: the description window (dialogs.ResultDialog),
for the description and then for each answer about the picture; the window of saved object names (namesui.NamesDialog),
for the last name a model made; each read only, empty or "not yet" while the answer is written, filled in without a
word once it is complete, saying which model and where it ran, its timer stopped when the window closes. And the words
of claw/speed.py for answers that are not a request: Record, Kept, the request "how fast was the last answer" (wish) and
its answer (lastText). The Ask window is tests/test_ask_window.py; the chat window tests/test_chat_window.py. Nothing is
shown on the screen, no model is run. Skipped without wxPython.

  python tests/test_speed_windows.py
"""
import builtins
import json
import os
import sys
import types

import harness  # noqa: F401

try:
	import wx
except ImportError:
	print("wxPython is not installed; skipped.\nOK")
	sys.exit(0)

said = []
_quiet = lambda *args, **kwargs: None  # noqa: E731
sys.modules["logHandler"] = types.SimpleNamespace(log=types.SimpleNamespace(
	debug=_quiet, debugWarning=_quiet, info=_quiet, warning=_quiet, error=_quiet, exception=_quiet))
gui = types.ModuleType("gui")
gui.mainFrame = types.SimpleNamespace(prePopup=_quiet, postPopup=_quiet)
gui.messageBox = lambda *args, **kwargs: wx.NO
sys.modules["gui"] = gui
sys.modules["ui"] = types.SimpleNamespace(message=lambda text: said.append(text))
sys.modules.setdefault("api", types.ModuleType("api"))
builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=_quiet))

from visionClaw import dialogs, namesui, speedui  # noqa: E402
from visionClaw.claw import planner  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


def figure(wrote=60, ms=2000, model="Qwen3.5 2B, Q4_K_M", where="the processor"):
	return speedWords.measured(
		{"answer": True, "timings": {"predicted_n": wrote, "predicted_ms": ms, "prompt_n": 300, "prompt_ms": 600}}, model, where)


def labels(window):
	return [child.GetLabel() for child in window.GetChildren() if isinstance(child, wx.StaticText)]


app = wx.App(False)

# --- The description window ---

record = speedWords.Record(speedWords.DESCRIPTION)
window = dialogs.ResultDialog(None, "", onAsk=lambda question, dialog: None, record=record)
check("label", speedui.label() in labels(window), labels(window))
box = window.speedBox.box
check("read only", not box.IsEditable())
check("not yet", box.GetValue() == speedWords.notYet(speedWords.NOUNS[speedWords.DESCRIPTION]), box.GetValue())
check("looking", window.speedBox.running())
record.speeds.append(figure())
window.speedBox.check()
check("still not yet while written", box.GetValue().startswith(speedWords.notYet(speedWords.NOUNS[speedWords.DESCRIPTION])[:20]))
record.done(speedWords.DONE)
before = len(said)
window.speedBox.check()
value = box.GetValue()
check("filled", "60 tokens" in value and "30.0 tokens per second" in value, value)
check("the model and where", "Qwen3.5 2B, Q4_K_M" in value and "the processor" in value, value)
check("description's noun", "description" in value, value)
check("no word said", len(said) == before)
check("stopped looking", not window.speedBox.running())

# An answer about the picture: the box follows it.
answer = speedWords.Record(speedWords.PICTURE_ANSWER)
window.watchSpeed(answer)
check("answer not yet", box.GetValue() == speedWords.notYet(speedWords.NOUNS[speedWords.PICTURE_ANSWER]), box.GetValue())
answer.speeds.append(figure(90, 1500))
answer.done(speedWords.DONE)
window.speedBox.check()
check("answer filled", "90 tokens" in box.GetValue() and "60.0 tokens per second" in box.GetValue(), box.GetValue())
timerRecord = speedWords.Record(speedWords.PICTURE_ANSWER)
window.watchSpeed(timerRecord)
timer = window.speedBox.timer
check("looking at the answer", timer is not None and timer.IsRunning())
speedBox = window.speedBox
window.Destroy()
# A short main loop, so that wx really deletes the window, as NVDA's own loop does.
wx.CallLater(700, app.ExitMainLoop)
app.MainLoop()
try:
	running = timer.IsRunning()
except RuntimeError:
	running = False  # gone with its window
check("timer stopped with the window", not running and speedBox.timer is None, (running, speedBox.timer, bool(window)))

# Without a record (a description opened by itself): the box is there and empty.
plain = dialogs.ResultDialog(None, "A picture of a cat.")
check("empty box", plain.speedBox.box.GetValue() == "", plain.speedBox.box.GetValue())
plain.Destroy()

# --- The window of saved object names ---

store = types.SimpleNamespace(places=lambda: [], entries=lambda scope: [])
plugin = types.SimpleNamespace(labels=store, speedsKept=speedWords.Kept())
names = namesui.NamesDialog(None, plugin)
check("names label", speedui.label() in labels(names), labels(names))
check("names empty before a name", names.speedBox.box.GetValue() == "", names.speedBox.box.GetValue())
names.Destroy()
named = speedWords.Record(speedWords.NAME, asked=True)
named.speeds.append(figure(12, 400))
plugin.speedsKept.keep(named.done(speedWords.DONE))
names = namesui.NamesDialog(None, plugin)
check("names filled", "12 tokens" in names.speedBox.box.GetValue() and "name" in names.speedBox.box.GetValue(),
	names.speedBox.box.GetValue())
check("names read only", not names.speedBox.box.IsEditable())
names.Destroy()

# --- The words for answers that are not a request ---

kept = speedWords.Kept()
check("nothing yet", speedWords.lastText(kept) == speedWords.NOTHING_YET, speedWords.lastText(kept))
check("nothing kept is no fault", speedWords.lastText(None) == speedWords.NOTHING_YET)
described = speedWords.Record(speedWords.DESCRIPTION)
described.speeds.append(figure())
kept.keep(described.done(speedWords.DONE))
text = speedWords.lastText(kept)
check("last description", "description" in text and "60 tokens" in text, text)
icon = speedWords.Record(speedWords.ICON)
icon.speeds.append(figure(5, 250, model="Qwen3.5 0.8B, Q4_K_M"))
kept.keep(icon.done(speedWords.DONE))
text = speedWords.lastText(kept)
check("asked-for first, the automatic one after", "by itself" in text and text.index("description") < text.index("by itself"), text)
chatRecord = speedWords.Record(speedWords.CHAT)
chatRecord.speeds.append(figure(200, 4000, model="Qwen3.5 9B, Q4_K_M", where="the graphics card"))
kept.keep(chatRecord.done(speedWords.DONE))
text = speedWords.lastText(kept)
check("the chat's answer", text.startswith("The last answer was an answer in the VisionClaw chat") and "9B" in text, text)
stopped = speedWords.Record(speedWords.REQUEST)
check("stopped noted", speedWords.text(stopped.done(speedWords.STOPPED_STATE)) != "", speedWords.text(stopped))

# The request "how fast was the last answer", and nothing else.
for request in (
		"how fast was the last answer", "How fast was that answer?", "tokens per second", "what was the tokens per second",
		"how quickly did the model answer", "how many tokens per second was the last description"):
	check("wish", speedWords.wish(request), request)
for request in (
		"how fast is my computer", "make the speech faster", "how fast can I type", "speed up the mouse",
		"what is the speech rate", "set the rate to 50", "how fast does NVDA start", "describe the screen faster"):
	check("not a wish", not speedWords.wish(request), request)
everything = types.SimpleNamespace(has=lambda names: True)
check("planner sure", planner.decided("how fast was the last answer", everything) == "answer_speed",
	planner.decided("how fast was the last answer", everything))
check("planner leaves the rest", planner.decided("make the speech faster", everything) != "answer_speed")
evaluation = os.path.join(harness.ROOT, "tests", "eval")
taken = []
for name in sorted(os.listdir(evaluation)):
	if not name.endswith(".json"):
		continue
	try:
		data = json.load(open(os.path.join(evaluation, name), encoding="utf-8"))
	except (OSError, ValueError):
		continue
	items = data if isinstance(data, list) else data.get("requests", []) if isinstance(data, dict) else []
	for item in items:
		request = item.get("request") if isinstance(item, dict) else item if isinstance(item, str) else None
		if isinstance(request, str) and speedWords.wish(request):
			taken.append((name, request))
check("no evaluation request taken", not taken, taken[:5])

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
