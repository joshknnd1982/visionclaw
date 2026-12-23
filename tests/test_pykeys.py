# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Where the keyboard is in a window that Goose's model wrote (claw/pykeys.py), with the talking timer the real Qwen3 14B wrote inside NVDA on 2026-12-23
(goosetimer3.txt, its first version): it opens where a number is typed, a button that is disabled hands the keyboard on, Start goes on after Pause, and
SetLabel of a text field no longer stops the program. What is right already, or not certain, is left alone. No program is started."""
import ast
import os
import shutil
import tempfile

import harness  # noqa: F401
from visionClaw.claw import accessible, goose, pykeys

HERE = os.path.dirname(os.path.abspath(__file__))


def read(name):
	with open(os.path.join(HERE, name), encoding="utf-8") as f:
		return f.read()


TIMER = read("goosetimer3.txt")
WRAP = "import wx\n\nclass W(wx.Frame):\n\tdef __init__(self):\n\t\tsuper().__init__(None)\n"


def of(text):
	"""What is found in a file, in the words the user hears."""
	return [plain for _line, _kind, _text, plain in pykeys.found(ast.parse(text))]


def values():
	made = pykeys.valued(TIMER)
	assert TIMER.count("self.display.SetLabel(") == 4 and made == TIMER.replace("self.display.SetLabel(", "self.display.SetValue("), made
	assert pykeys.valued(made) is None
	# A label, a button and a name that is two things keep SetLabel.
	for other in (
			WRAP + "\t\tself.t = wx.StaticText(self)\n\t\tself.t.SetLabel('x')\n", WRAP + "\t\tself.t = wx.Button(self)\n\t\tself.t.SetLabel('x')\n",
			WRAP + "\t\tself.t = wx.TextCtrl(self)\n\t\tself.t = wx.StaticText(self)\n\t\tself.t.SetLabel('x')\n", WRAP + "\t\tself.t.SetLabel('x')\n", "print(", ""):
		assert pykeys.valued(other) is None, other


def pause():
	made = pykeys.resumed(TIMER)
	assert '            if getattr(self, "pausedWith", None) != (self.time_input.GetValue(),) or self.count <= 0:\n                self.count = int(self.time_input.GetValue())\n            self.pausedWith = None\n' in made, made
	assert "        self.pausedWith = (self.time_input.GetValue(),)\n        self.is_running = False\n" in made and "        self.pausedWith = None\n        self.count = 0\n        self.time_input.Clear()" in made, made
	assert pykeys.resumed(made) is None
	# How it then goes, without a window: the lines themselves are run.
	space = {}
	exec("class Mine:\n" + made[made.index("    def on_start"):made.index("    def on_speech_settings")], {"speech": None}, space)
	space = vars(space["Mine"])

	class Any:
		value = "10"

		def __getattr__(self, _name):
			return lambda *_a: self.value

	class Me:
		count, update_display = 0, lambda self: None

		def __getattr__(self, name):
			if name == "pausedWith":
				raise AttributeError(name)
			return field if name == "time_input" else Any()

	field, me = Any(), Me()
	space["on_start"](me, None)
	assert me.count == 10
	me.count = 4
	space["on_pause"](me, None)
	space["on_start"](me, None)
	assert me.count == 4
	# Another number typed meanwhile is a new one, and so is one after Reset.
	space["on_pause"](me, None)
	field.value = "20"
	space["on_start"](me, None)
	assert me.count == 20
	space["on_pause"](me, None)
	space["on_reset"](me, None)
	space["on_start"](me, None)
	assert me.count == 20 and me.pausedWith is None
	# With a button to go on, a way of its own, or no Pause at all, nothing is touched.
	for old, new in (('label="Reset"', 'label="Resume"'), ('label="Pause"', 'label="Stop"'), ("            self.is_running = True\n", "            if not self.is_running: self.is_running = True\n"), ("self.count -= 1", "self.count = self.count - 1")):
		assert TIMER.count(old) == 1 and pykeys.resumed(TIMER.replace(old, new)) is None, new


def keyboard():
	assert of(TIMER) == [pykeys.OPENS, pykeys.THROWN]
	made = pykeys.placed(TIMER)
	assert of(made) == [] and pykeys.placed(made) is None
	assert "        self.time_input.SetFocus()\n" in made and "self.display.SetFocus()" not in made
	assert "            self.pause_button.Enable(True)\n            if self.start_button.HasFocus(): self.pause_button.SetFocus()\n            self.start_button.Enable(False)\n" in made, made
	assert "        self.start_button.Enable(True)\n        if self.pause_button.HasFocus(): self.start_button.SetFocus()\n        self.pause_button.Enable(False)\n" in made, made
	# Reset empties the field: that is what is filled in next.
	assert "        if self.reset_button.HasFocus(): self.time_input.SetFocus()\n        self.reset_button.Enable(False)\n" in made, made
	# Windows' line ends stay as they are.
	assert pykeys.placed(TIMER.replace("\n", "\r\n")) == made.replace("\n", "\r\n")
	# A text that is to be read first keeps the focus, as in VisionClaw's own windows; so does one that is filled a moment later, and a window without a field.
	for old, new in (
			('self.display.SetLabel("Countdown: ")\n        self.display.SetFocus()', 'self.display.SetValue("Type a number of seconds and press Start.")\n        self.display.SetFocus()'),
			('self.display.SetLabel("Countdown: ")\n        self.display.SetFocus()', "self.display.SetValue(self.about())\n        self.display.SetFocus()"),
			('self.display.SetLabel("Countdown: ")\n        self.display.SetFocus()', "wx.CallAfter(self.fill)\n        self.display.SetFocus()"),
			("self.time_input = wx.TextCtrl(self.panel)", "self.time_input = wx.TextCtrl(self.panel, style=wx.TE_READONLY)")):
		assert old in TIMER and pykeys.OPENS not in of(TIMER.replace(old, new, 1)), new
	# A list that changes what can be pressed throws nothing: the keyboard is in the list. And one that puts the focus itself is left alone.
	lists = WRAP + (
		"\t\tself.a = wx.Button(self)\n\t\tself.b = wx.Button(self)\n\t\tself.l = wx.ListBox(self)\n\t\tself.%s.Bind(wx.%s, self.show)\n\n\tdef show(self, event):\n\t\tself.a.Disable()\n\t\tself.b.Enable()\n%s")
	assert of(lists % ("l", "EVT_LISTBOX", "")) == [] and of(lists % ("a", "EVT_BUTTON", "")) == [pykeys.THROWN] and of(lists % ("a", "EVT_BUTTON", "\t\tself.b.SetFocus()\n")) == []
	assert "\t\tself.b.Enable(True)\n\t\tif self.a.HasFocus(): self.b.SetFocus()\n\t\tself.a.Disable()\n" in pykeys.placed(lists % ("a", "EVT_BUTTON", ""))


def written():
	"""What VisionClaw does with the file as Goose's model writes it, and with a program that is there already."""
	folder = tempfile.mkdtemp(prefix="vc-pykeys-")
	try:
		path = os.path.join(folder, "timer.py")
		with open(path, "w", encoding="utf-8", newline="") as f:
			f.write(TIMER)
		assert goose.mend(folder, {"path": "timer.py"})
		found = accessible.problems(folder)
		assert {item.plain for item in found} >= {pykeys.OPENS, pykeys.THROWN}, found
		done = accessible.correct(folder, found)
		assert {item.plain for item in done} >= {pykeys.OPENS, pykeys.THROWN} and not accessible.problems(folder), (done, accessible.problems(folder))
		text = accessible.read(path)
		assert "SetLabel" not in text and "pausedWith" in text and "self.time_input.SetFocus()" in text, text
		ast.parse(text)
		said = accessible.report([], [], [], "timer", own=done)
		assert "its window opens on a field nobody can type into" in said and "a button that is pressed throws the keyboard onto another control" in said, said
	finally:
		shutil.rmtree(folder)
	# The two timers of earlier that day: the first one opened in its empty result too, so it is a habit of this model; nothing else is touched in them.
	first, second = read("goosetimer.txt"), read("goosetimer2.txt")
	assert pykeys.placed(first) == first.replace("self.result_text.SetFocus()", "self.time_input.SetFocus()", 1) != first
	assert [make(text) for text in (first, second) for make in (pykeys.valued, pykeys.resumed)] == [None] * 4 and pykeys.placed(second) is None


for part in (values, pause, keyboard, written):
	part()
	print(f"{part.__name__}: OK")
print("OK")
