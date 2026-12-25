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
# A dialog, in which Tab moves wherever its controls are made; FRAME is a window in which it does not (tab, below).
WRAP = "import wx\n\nclass W(wx.Dialog):\n\tdef __init__(self):\n\t\tsuper().__init__(None)\n"
FRAME = WRAP.replace("wx.Dialog", "wx.Frame")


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


def tab():
	"""Controls made on the frame itself: Tab does not move there (measured on 2026-12-24 on a desktop nobody sees), so they are put on a panel."""
	made = "\t\ts = wx.BoxSizer(wx.VERTICAL)\n\t\tlabel = wx.StaticText({0}, label='Bill')\n\t\tself.bill = wx.TextCtrl({0}, style=wx.TE_RIGHT)\n\t\tgo = wx.Button(parent={0}, label='Go')\n\t\ts.Add(self.bill)\n\t\t{0}.SetSizer(s)\n\t\tself.t = wx.Timer(self)\n\t\tself.Bind(wx.EVT_BUTTON, self.go, go)\n"
	assert of(FRAME + made.format("self")) == [pykeys.STUCK] and of(FRAME + "\t\tpanel = wx.Panel(self)\n" + made.format("panel")) == []
	# No panel: one is made. One that nobody used is taken, also where the controls are made in another function.
	assert pykeys.panelled(FRAME + made.format("self")) == FRAME + "\t\tself.panel = wx.Panel(self)\n" + made.format("self.panel")
	assert pykeys.panelled(FRAME + "\t\tself.board = wx.Panel(self)\n" + made.format("self")) == FRAME + "\t\tself.board = wx.Panel(self)\n" + made.format("self.board")
	assert pykeys.panelled(FRAME + "\t\tp = wx.Panel(self)\n" + made.format("self")) == FRAME + "\t\tp = wx.Panel(self)\n" + made.format("p")
	later = "\t\tself.build()\n\n\tdef build(self):\n"
	assert pykeys.panelled(FRAME + "\t\tp = wx.Panel(self)\n" + later + made.format("self")) == FRAME + "\t\tself.panel = p = wx.Panel(self)\n" + later + made.format("self.panel")
	assert pykeys.panelled(FRAME + later + made.format("self")) == FRAME + "\t\tself.panel = wx.Panel(self)\n" + later + made.format("self.panel")
	# Found and left to the model where it is not certain; not found where there is nothing to move between, or Tab is handled.
	for more in ("\t\tn = wx.Notebook(self)\n", "\t\ta = wx.Panel(self)\n\t\tb = wx.Panel(self)\n", "\t\tq = wx.Panel(self)\n\t\tw = wx.CheckBox(q)\n", "\t\tm = Mine(self)\n\t\ts.Add(m)\n", "\t\tself.GetSizer()\n"):
		text = FRAME + made.format("self") + more
		assert pykeys.panelled(text) is None and of(text) == [pykeys.STUCK], more
	for text in (FRAME + "\t\tself.t = wx.TextCtrl(self)\n", FRAME + made.format("self") + "\n\tdef key(self, e):\n\t\tif e.GetKeyCode() == wx.WXK_TAB:\n\t\t\tself.go()\n", (FRAME + made.format("self")).replace("wx.Frame", "wx.Dialog")):
		assert pykeys.panelled(text) is None and of(text) == []
	# As VisionClaw corrects a program that is there already, and what the user hears; what it could not correct is not said to be corrected.
	folder = tempfile.mkdtemp(prefix="vc-pykeys-")
	try:
		for more, gone in (("", True), ("\t\tn = wx.Notebook(self)\n", False)):
			with open(os.path.join(folder, "tip.py"), "w", encoding="utf-8", newline="") as f:
				f.write(FRAME + made.format("self") + more)
			done = accessible.correct(folder, accessible.problems(folder))
			assert (pykeys.STUCK in {item.plain for item in done}) == gone and (pykeys.STUCK in {item.plain for item in accessible.problems(folder)}) != gone, (more, done)
	finally:
		shutil.rmtree(folder)
	for given, wanted in (("(10, 5, 0, 5)", "10"), ("[4, 8]", "8"), ("5.0", "5")):
		text = FRAME + "\t\ts.Add(x, flag=wx.ALL, border=%s)\n"
		assert pykeys.bordered(text % given) == text % wanted and pykeys.bordered(text % wanted) is None
	assert pykeys.bordered(FRAME + "\t\ts.Add(x, border=(a, 5))\n\t\tdraw(border=(1, 2))\n") is None


def lists():
	"""A list to choose from has no GetValue: Qwen3.5 9B wrote it on 2026-12-24, and the program stopped at its button."""
	for kind, given, wanted in (("Choice", "GetValue()", "GetStringSelection()"), ("ListBox", "GetValue()", "GetStringSelection()"), ("Choice", "SetValue('15%')", "SetStringSelection('15%')")):
		text = WRAP + f"\t\tself.c = wx.{kind}(self)\n\tdef go(self, event):\n\t\tx = self.c.%s\n"
		assert pykeys.valued(text % given) == text % wanted and pykeys.valued(text % wanted) is None
	for kind in ("ComboBox", "SpinCtrl", "CheckBox", "TextCtrl", "Mine"):
		assert pykeys.valued(WRAP + f"\t\tself.c = wx.{kind}(self)\n\t\tx = self.c.GetValue()\n") is None, kind


def fields():
	"""Three slips of the real Qwen3.5 9B on 2026-12-24: an argument wx.TextCtrl does not have, several results in a field for one line, a label's text in the field."""
	F = WRAP + "\t\tself.r = wx.TextCtrl(self%s)\n\tdef go(self, event):\n\t\ttext = '\\n'.join(self.found)\n\t\tself.r.SetValue(%s)\n"
	for given, shown, wanted in (
			(', value="", readonly=True', "text", ', value="", style=wx.TE_READONLY | wx.TE_MULTILINE'), (", readonly=True", "'3 km'", ", style=wx.TE_READONLY"), (", readonly=False, size=(9, 9)", "text", ", size=(9, 9)"),
			(", style=wx.TE_READONLY", "text", ", style=wx.TE_READONLY | wx.TE_MULTILINE"), (", multiline=True, read_only=True", "'x'", ", style=wx.TE_MULTILINE | wx.TE_READONLY"), (', wx.ID_ANY, "", style=wx.TE_READONLY', "'a\\nb'", ', wx.ID_ANY, "", style=wx.TE_READONLY | wx.TE_MULTILINE')):
		made = pykeys.styled(F % (given, shown))
		assert made == F % (wanted, shown), (given, made)
		assert pykeys.styled(made) is None
	# Over several lines, and with a letter that is no ASCII before it.
	made = pykeys.styled(WRAP + "\t\tself.r = ('\u00e4', wx.TextCtrl(\n\t\t\tself,\n\t\t\treadonly=True,\n\t\t))[1]\n\t\tself.k = 1\n")
	assert "('\u00e4', wx.TextCtrl(self, style=wx.TE_READONLY))[1]\n\t\tself.k = 1\n" in made, made
	# A field to type in, one that is for several lines already, a style nobody can read, a word that is no constant: as they are.
	for given, shown in (("", "text"), (", style=wx.TE_MULTILINE | wx.TE_READONLY", "text"), (", style=STYLE", "text"), (", readonly=locked", "text"), (", **more", "text"), (", style=wx.TE_READONLY", "'x'")):
		assert pykeys.styled(F % (given, shown)) is None, given
	G = WRAP + "\t\tself.label = wx.StaticText(self, label='&Miles:')\n\t\tself.m = wx.TextCtrl(self%s)\n%s\tdef go(self, event):\n\t\tself.out = float(self.m.GetValue())\n"
	assert pykeys.emptied(G % ("", "\t\tself.m.SetValue('Miles:')\n")) == G % ("", '\t\tself.m.SetValue("")\n') and pykeys.emptied(G % (", value='Miles'", "")) == G % (', value=""', "")
	for given in ((", value='10'", ""), ("", "\t\tself.m.SetValue('26.2')\n"), (", style=wx.TE_READONLY", "\t\tself.m.SetValue('Miles:')\n")):
		assert pykeys.emptied(G % given) is None, given
	assert pykeys.styled("print(") is None and pykeys.emptied("wx.TextCtrl StaticText (") is None


def keys():
	"""A handler that swallows every key that is typed passes on those it does nothing with; one that does so already, or may do so elsewhere, stays."""
	K = WRAP + "\t\tself.t = wx.TextCtrl(self)\n\t\tself.t.Bind(wx.EVT_KEY_DOWN, self.onKey)\n\n\tdef onKey(self, event):\n%s\n\tdef go(self, event=None):\n\t\tself.n = 1\n"
	enter = "\t\tif event.GetKeyCode() == wx.WXK_RETURN:\n\t\t\tself.go(event)\n"
	for body, wanted in (
			(enter, enter + "\t\telse:\n\t\t\tevent.Skip()\n"), ("\t\tif a:\n\t\t\tself.go()\n\t\telif b:\n\t\t\tself.go()\n", "\t\tif a:\n\t\t\tself.go()\n\t\telif b:\n\t\t\tself.go()\n\t\telse:\n\t\t\tevent.Skip()\n"),
			("\t\tif a:\n\t\t\tself.go()\n\t\telse:\n\t\t\tself.n = 2\n", "\t\tif a:\n\t\t\tself.go()\n\t\telse:\n\t\t\tself.n = 2\n\t\t\tevent.Skip()\n"), ("\t\tself.n = 3\n", "\t\tself.n = 3\n\t\tevent.Skip()\n")):
		made = pykeys.passing(K % body)
		assert made == K % wanted, made
		assert pykeys.passing(made) is None
	for body in (enter + "\t\telse:\n\t\t\tevent.Skip()\n", "\t\tif a:\n\t\t\treturn\n\t\tevent.Skip()\n", "\t\tother.handle(event)\n", "\t\tevent.DoAllowNextEvent()\n", "\t\tpass\n"):
		assert pykeys.passing(K % body) is None, body
	assert pykeys.passing(K.replace("EVT_KEY_DOWN", "EVT_BUTTON") % enter) is None and pykeys.passing("wx.EVT_CHAR (") is None


def long():
	"""A result that is selected whole although it can be longer than a screen reader reads of a selection: only the number of its characters was heard of 16 holidays (inside NVDA, 2026-12-24)."""
	L = WRAP + "\t\tself.out = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY)\n\n\tdef show(self, event):\n\t\tself.out.SetValue(told())\n%s"
	line = "\t\tself.out.SelectAll()\n\t\tself.out.SetFocus()\n"
	made = pykeys.selected(L % line)
	assert made == L % "\t\tif len(self.out.GetValue()) < 500 - self.out.GetNumberOfLines():\n\t\t\tself.out.SelectAll()\n\t\tself.out.SetFocus()\n", made
	assert pykeys.selected(made) is None and [item[3] for item in pykeys.found(ast.parse(L % line))] == [pykeys.LONG] and pykeys.placed(L % line) == made and pykeys.found(ast.parse(made)) == []
	# After the focus, with SetSelection, and where the text is added to, which leaves the cursor at its end.
	assert "GetNumberOfLines():\n\t\t\tself.out.SetSelection(-1, -1)\n" in pykeys.selected(L % "\t\tself.out.SetFocus()\n\t\tself.out.SetSelection(-1, -1)\n")
	assert "\t\t\tself.out.SelectAll()\n\t\telse:\n\t\t\tself.out.SetInsertionPoint(0)\n" in pykeys.selected(L.replace("SetValue", "AppendText") % line)
	# Filled in a function that is called.
	assert pykeys.selected(L % "\t\tself.end()\n\n\tdef end(self):\n\t\tself.show(None)\n" + line)
	# Left alone: one that looks how long it is, a button Select all, a field that is typed into or holds one line, and a program without wxPython.
	for right in (
			L % ("\t\tif len(self.out.GetValue()) < 400:\n\t\t\tself.out.SelectAll()\n\t\tself.out.SetFocus()\n"), L % "\n\tdef everything(self, event):\n\t\tself.out.SetFocus()\n\t\tself.out.SelectAll()\n",
			(L % line).replace(" | wx.TE_READONLY", ""), (L % line).replace("wx.TE_MULTILINE | ", ""), (L % line).replace("wx", "tk"), L % "\t\tself.out.SelectAll()\n"):
		assert pykeys.selected(right) is None, right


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


def made():
	"""A window that is made with nothing at all never comes up: it gets None as its parent, and a title where it has none."""
	walk = read("goosewalk.txt")
	assert pykeys.created(walk) == walk.replace("frame = StepDistanceCalculator()", "frame = StepDistanceCalculator(None)") != walk
	assert pykeys.created(pykeys.created(walk)) is None
	begin = "import wx\nclass TripCostFrame(wx.Frame):\n\tdef __init__(self):\n\t\t"
	end = "\n\t\twx.Panel(self)\napp = wx.App()\nTripCostFrame().Show()\napp.MainLoop()\n"
	for was, now in (
			("super().__init__()", 'super().__init__(None, title="Trip cost")'), ("wx.Frame.__init__(self)", 'wx.Frame.__init__(self, None, title="Trip cost")'),
			('super().__init__(title="Trip")', "super().__init__(None, title='Trip')"), ("super(TripCostFrame, self).__init__()", 'super(TripCostFrame, self).__init__(None, title="Trip cost")')):
		assert pykeys.created(begin + was + end) == begin + now + end, (was, pykeys.created(begin + was + end))
	assert pykeys.created("import wx\napp = wx.App()\nframe = wx.Frame()\nframe.Show()\n") == "import wx\napp = wx.App()\nframe = wx.Frame(None)\nframe.Show()\n"
	assert pykeys.created("import wx\nclass MainFrame(wx.Frame):\n\tpass\nMainFrame().Show()\n") == "import wx\nclass MainFrame(wx.Frame):\n\tpass\nMainFrame(None).Show()\n"
	# Left alone: a parent that is given, handed on or not known, a window made in two steps or from a file, and what is no window of its own.
	for right in (
			begin + "super().__init__(None)" + end, begin + 'super().__init__(parent=None, title="A")' + end, begin + "super().__init__(*parts)" + end, begin + "super().__init__(**facts)" + end,
			begin + "super().__init__()\n\t\tself.Create(None)" + end, walk.replace("StepDistanceCalculator()\n", "StepDistanceCalculator(*given)\n"), walk.replace("StepDistanceCalculator()\n", "StepDistanceCalculator(parent=None)\n"),
			"import wx\nclass Part(wx.Panel):\n\tpass\nPart()\n", "print('wx.Frame()')\n", "class A(wx.Frame:\n"):
		assert pykeys.created(right) is None, right


for part in (values, tab, lists, fields, keys, long, made, pause, keyboard, written):
	part()
	print(f"{part.__name__}: OK")
print("OK")
