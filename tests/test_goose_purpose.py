# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What a new program is for, said before it is written (claw/purpose.py), and what G7u showed inside NVDA on 2026-12-24: a program that told no distance, a made-up path, a version thrown away
for its last lines, a result nobody hears, and words of a model about saving a file. Then the part "purpose" of tests/test_goose_tools.py. Nothing is downloaded, no model and no real Goose runs."""
import ast
import os
import re
import runpy
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402,F401
from visionClaw.claw import accessible, goose, goosehome, modelrelay, purpose  # noqa: E402

WALK = "write a program in Python with a window that says how far I walk with a number of steps"

# As Qwen3 14B wrote it inside NVDA, shortened: a read-only field that a button fills and nobody hears.
WINDOW = '''"""Steps walked."""
import wx


class Walk(wx.Frame):
	def __init__(self):
		super().__init__(None, title="Walk")
		panel = wx.Panel(self)
		sizer = wx.BoxSizer(wx.VERTICAL)
		self.total_label = wx.StaticText(panel, label="&Total Steps:")
		self.total = wx.TextCtrl(panel, value="0", style=wx.TE_READONLY)
		self.steps_label = wx.StaticText(panel, label="Add Steps:")
		self.steps = wx.TextCtrl(panel)
		self.add = wx.Button(panel, label="Add")
		self.add.Bind(wx.EVT_BUTTON, self.on_add)
		self.reset = wx.Button(panel, label="Reset")
		self.reset.Bind(wx.EVT_BUTTON, self.on_reset)
		for part in (self.total_label, self.total, self.steps_label, self.steps, self.add, self.reset):
			sizer.Add(part, 0, wx.ALL, 5)
		panel.SetSizer(sizer)

	def on_add(self, event):
		try:
			self.total.SetValue(str(int(self.total.GetValue()) + int(self.steps.GetValue())))
			self.steps.Clear()
		except ValueError:
			wx.MessageBox("Type a number.")

	def on_reset(self, event):
		self.total.SetValue("0")


if __name__ == "__main__":
	app = wx.App()
	Walk().Show()
	app.MainLoop()
'''


def understanding():
	made = purpose.read({"title": "step distance calculator", "gives": ["Number of steps"], "tells": ["distance walked", "meters", "Distance walked in meters"], "how": "distance = steps x 0.762."}, WALK)
	assert (made.title, made.gives, made.tells, made.how) == ("step distance calculator", ["number of steps"], ["distance walked in meters"], "distance = steps x 0.762."), (made.title, made.gives, made.tells, made.how)
	assert made.said() == (
		"As your model understands it, you give the program: number of steps. And it tells you: distance walked in meters. If you mean something else, stop it with NVDA+Alt+X and say it in other words.")
	assert "a program that does not tell this is not finished" in made.forModel() and "How it comes out: distance = steps x 0.762." in made.forModel()
	# A unit is joined to what it belongs to, and nothing else is lost: a day, a month and a year are three things to type.
	date = purpose.read({"title": "Weekday", "gives": ["year", "month", "day"], "tells": ["years", "months", "days"], "how": ""}, "")
	assert date.gives == ["year", "month", "day"] and date.tells == ["years", "months", "days"], (date.gives, date.tells)
	assert purpose.read({"title": "Until", "gives": ["a date"], "tells": ["days until the date", "1 day"], "how": ""}, "").tells == ["days until the date"]
	# An amount the person never said is a case the model made up; one they said stays.
	assert purpose.read({"title": "Bill", "gives": [], "tells": ["each person pays 12.50 EUR"]}, "split a bill").tells == ["each person pays"]
	assert purpose.read({"title": "Bill", "gives": [], "tells": ["the tip at 15 percent"]}, "a tip of 15 percent").tells == ["the tip at 15 percent"]
	assert purpose.read({"title": "Bill", "gives": [], "tells": ["25 EUR"]}, "split a bill") is None and purpose.read(None) is None and purpose.read({"title": "x", "gives": "a", "tells": 3}) is None
	assert purpose.read({"title": "Python window program", "gives": [], "tells": ["the time"]}).title == "" == purpose.titleOf("one two three four five six")
	assert "you give the program" not in purpose.read({"title": "Clock", "gives": [], "tells": ["the time", "the day"]}).said()
	# Asked once, with the user's own words and hints, and the form asks for no more than it may hold.
	asked = []
	purpose.of(WALK, lambda *form: asked.append(form) or {"title": "Walk", "gives": [], "tells": ["distance"], "how": ""}, ["Always use metric units."])
	assert asked[0][1] == f"The person asks: {WALK}\n\nWhat the person always wants: Always use metric units." and asked[0][2]["additionalProperties"] is False and asked[0][3] == purpose.ROOM


def names():
	assert goosehome.nameFrom(WALK, "step distance calculator") == "Step distance calculator" and goosehome.nameFrom(WALK) == "Walk steps", goosehome.nameFrom(WALK)
	assert goosehome.nameFrom("write a program called greet.py that prints Hello") == "greet" and goosehome.nameFrom("make a dice roller") == "Dice roller"
	assert goosehome.nameFrom("write a game called Star Hunter with a window", "space game") == "Star Hunter" and goosehome.nameFrom("make a window") == "Coding project"


def shown():
	assert purpose.inWindow(WINDOW) == "In its window, in the order of the Tab key: Total Steps, to read; Add Steps, to type in; Add, a button; Reset, a button."
	# What cannot be read for certain is not said: a field without its label, controls made in a loop, two windows, no window, no Python.
	assert purpose.inWindow(WINDOW.replace('		self.steps_label = wx.StaticText(panel, label="Add Steps:")\n', "")) == ""
	assert purpose.inWindow(WINDOW.replace("		panel.SetSizer(sizer)\n", "		for name in 'ab':\n			wx.Button(panel, label=name)\n")) == ""
	assert purpose.inWindow(WINDOW + "\n\nclass Other(wx.Dialog):\n	pass\n") == purpose.inWindow("print(1)\n") == purpose.inWindow("x = = 1") == ""


def places():
	form = goose.onlyTool({"messages": [], "tools": [{"type": "function", "function": {"name": "write", "parameters": {}}}]}, "write")
	assert form[modelrelay.FORM] == "write" and form["temperature"] == goose.FILE_TEMPERATURE
	path = form["response_format"]["json_schema"]["schema"]["properties"]["path"]
	for name in ("main.py", "src/main.rs", "app/src/main/java/com/x/MainActivity.java", "MainWindow.xaml.cs", "step_counter-2.py"):
		assert re.match(path["pattern"], name), name
	for name in ("C:\\Users\\josh\\walk_tracker.py", "C:/Users/josh/walk_tracker.py", "../walk.py", "/walk.py", "~/walk.py", "walk", "C.2026.122411190005", "C/Users/josh/walk.py"):
		assert not re.match(path["pattern"], name), name
	assert goose.onlyTool({"messages": [], "temperature": 0.7, "tools": [{"type": "function", "function": {"name": "write", "parameters": {}}}]}, "write")["temperature"] == 0.7


def endings():
	corrected = WINDOW.replace("			self.steps.Clear()\n", "			self.total.SetFocus()\n")
	lost = corrected.split("if __name__")[0]
	assert not goose.wholeVersion("walk.py", WINDOW, lost) and goose.withStart("walk.py", WINDOW, lost) == corrected
	assert goose.withStart("walk.py", WINDOW, corrected) is None  # nothing is missing
	assert goose.withStart("walk.py", WINDOW, lost.split("	def on_reset")[0]) is None  # a piece of it
	assert goose.withStart("walk.py", WINDOW, lost.replace("class Walk", "class Steps")) is None  # what the lines start is not there
	assert goose.withStart("walk.py", WINDOW, lost + "x = = 1\n") is None and goose.withStart("walk.js", WINDOW, lost) is None


def heard():
	kinds = lambda text: [item[1] for item in accessible._python(text, text)]
	assert kinds(WINDOW).count("unheard") == 2
	made = accessible.heard(WINDOW)
	ast.parse(made)
	assert "unheard" not in kinds(made) and made.count("self.total.SetFocus()") == 2, made
	assert '+ int(self.steps.GetValue())))\n			self.total.SetFocus()\n			self.steps.Clear()\n' in made and '		self.total.SetValue("0")\n		self.total.SetFocus()\n' in made, made
	assert accessible.heard(made) is None and accessible.heard("x = = 1") is None
	assert accessible.heard(WINDOW.replace("\n", "\r\n")) == made.replace("\n", "\r\n")
	# Where a handler sends the focus somewhere itself, or fills two fields, a model is asked as before.
	assert "self.total.SetFocus()" not in (accessible.heard(WINDOW.replace("			self.steps.Clear()\n", "			self.steps.SetFocus()\n")) or "").split("def on_reset")[0]


def words():
	said = goose.withoutCommands("It counts your steps.\n\nTo run this:\n\n1. Save it as walk_tracker.py in your current working directory\n2. Run it with: python walk_tracker.py\n\nIt works without the internet.")
	assert "Save it" not in said and "python" not in said and "It counts your steps." in said and "It works without the internet." in said, said
	kept = "It saves your steps in a file, so that they are there next time. Press Save to keep them."
	assert goose.withoutCommands(kept) == kept, goose.withoutCommands(kept)


if __name__ == "__main__":
	for check in (understanding, names, shown, places, endings, heard, words):
		check()
		print(f"{check.__name__}: OK")
	os.environ["VC_PART"] = "purpose"
	runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
