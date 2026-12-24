# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A new Python program with a window started once where nobody sees it (claw/trystart.py): which programs are, which never, what is made of what
they report, and small real programs with the wxPython of this computer, on a desktop of their own. Nothing is seen or spoken.

  python tests/test_trystart.py
"""
import importlib.util
import os
import shutil
import sys
import tempfile

import harness
from visionClaw import psrun
from visionClaw.claw import accessible, building, gooserun, languages, pykeys, pyorder, trystart as T

HOME = tempfile.mkdtemp(prefix="visionclaw-test-trystart-")
# The talking timer the real Qwen3 14B wrote inside NVDA on 2026-12-23: it starts without an error, and its timer does nothing.
with open(os.path.join(harness.ROOT, "tests", "goosetimer.txt"), encoding="utf-8") as f:
	COUNTS = f.read()
GOOD = '''import wx, speech
class Window(wx.Frame):
	def __init__(self):
		super().__init__(None, title="Dice")
		panel, rows = wx.Panel(self), wx.BoxSizer(wx.VERTICAL)
		self.label = wx.StaticText(panel, label="Result")
		self.text = wx.TextCtrl(panel, style=wx.TE_READONLY)
		self.go = wx.Button(panel, label="Roll")
		self.go.Bind(wx.EVT_BUTTON, self.roll)
		self.about = wx.Button(panel, label="About")
		self.about.Bind(wx.EVT_BUTTON, lambda event: wx.MessageBox("Dice"))
		self.bye = wx.Button(panel, label="Close")
		self.bye.Bind(wx.EVT_BUTTON, lambda event: 1 / 0)
		for one in (self.label, self.text, self.go, self.about, self.bye):
			rows.Add(one)
		panel.SetSizer(rows)
	def roll(self, event):
		self.text.SetValue("4")
		speech.alert("four")
		with open("scores.txt", "w") as f:
			f.write("4")
app = wx.App()
Window().Show()
app.MainLoop()
'''


def project(name, text):
	folder = os.path.join(HOME, name)
	os.makedirs(os.path.join(folder, "dist"))
	for file, source in (("main.py", text), ("speech.py", accessible.speechFile(languages.PYTHON, True)[1]), (os.path.join("dist", "big.exe"), "x" * 100)):
		with open(os.path.join(folder, file), "w", encoding="utf-8", newline="\n") as f:
			f.write(source)
	return folder, gooserun.programOf(os.path.join(folder, "main.py"), folder)


def tried(name, text):
	"""(what is said to Goose, how it ended) of a real program, as builder.py starts it."""
	folder, program = project(name, text)
	assert T.mayTry(folder, program), name
	target, launcher = os.path.join(HOME, name + " try"), os.path.join(HOME, name + ".launch.py")
	assert T.copy(folder, target) and sorted(os.listdir(target)) == ["main.py", "speech.py"]
	with open(launcher, "w", encoding="utf-8") as f:
		f.write(T.launcher())
	done = psrun.native(sys.executable, [launcher, os.path.join(target, "main.py")], timeout=20, cwd=target, env=dict(psrun.childEnvironment(), VISIONCLAW_TRY="1", PYTHONDONTWRITEBYTECODE="1"))
	assert sorted(os.listdir(folder)) == ["dist", "main.py", "speech.py"], "what it writes stays in the copy"
	return T.wrong(done.err, done.exit, target), done.exit, os.path.exists(os.path.join(target, "scores.txt"))


try:
	compile(T.launcher(), "launcher", "exec")
	assert not [part for part in ("@STILL@", "@SECONDS@", "@NOT@", "@NOTHING@", "@IDLE@", "@GONE@", "@HIDDEN@") if part in T.launcher()]
	# Never: no window, another toolkit, what reaches outside its folder, deletes, sends, starts another program, or talks with a voice of its own.
	for number, (text, wanted) in enumerate((
			(GOOD, True), ("print(1)\n", False), ("import tkinter\ntkinter.Tk().mainloop()\n", False), (GOOD + "import shutil\nshutil.rmtree('x')\n", False), (GOOD + "import os\nos.remove('a')\n", False),
			(GOOD + "import subprocess\n", False), (GOOD + "import requests\n", False), (GOOD + "import smtplib\n", False), (GOOD + "import pyttsx3\n", False), (GOOD + "import webbrowser\n", False))):
		folder, program = project(f"may {number}", text)
		assert T.mayTry(folder, program) is wanted, text[-60:]
	assert not T.mayTry(HOME, None)
	# What is said: nothing where nothing went wrong; the first error with the program's own lines, and no folder of the trial's.
	target = os.path.join(HOME, "copy")
	trace = 'Traceback (most recent call last):\n  File "C:\\\\launch.py", line 9, in <module>\n    runpy.run_path(path)\n  File "<frozen runpy>", line 287, in run_path\n  File "' + os.path.join(target, "main.py") + '", line 15, in roll\n    self.txt.SetValue("4")\nAttributeError: no txt\n'
	assert T.wrong("", T.STILL, target) == "" and T.wrong("a warning\n", 0, target) == "" and T.wrong("libpng error: x\n", T.STILL, target) == ""
	said = T.wrong(trace + trace.replace("txt", "other"), T.STILL, target)
	assert said.startswith(T.STARTED) and 'File "main.py", line 15, in roll' in said and "AttributeError: no txt" in said and "runpy" not in said and "other" not in said and HOME not in said, said
	assert "app.MainLoop()" in T.wrong("", T.NOTHING, target)
	assert "nothing happens" in T.wrong("a warning\n", T.IDLE, target) and "KeyError" in T.wrong(trace.replace("AttributeError", "KeyError"), T.IDLE, target)
	asked = building.failed("Python", said)
	assert 'File "main.py", line 15' in asked and "does not work yet" in asked and "error: VisionClaw" not in asked, asked
	if importlib.util.find_spec("wx"):
		said, ended, wrote = tried("good", GOOD)
		assert said == "" and ended == T.STILL and wrote, (said, ended, wrote)  # Roll was pressed, About's box stops nothing, Close was left alone
		said, ended, _wrote = tried("bad button", GOOD.replace('self.text.SetValue("4")', 'self.txt.SetValue("4")'))
		assert "AttributeError" in said and "line 18, in roll" in said, said
		said, ended, _wrote = tried("bad start", GOOD.replace("wx.StaticText(panel", "wx.StaticText(self"))
		assert "wxAssertionError" in said and ended == 1, (said, ended)
		said, ended, _wrote = tried("over at once", GOOD.replace("app.MainLoop()\n", ""))
		assert "over at once" in said and ended == T.NOTHING, (said, ended)
		# Made with nothing at all, a window never comes up, and the program ends without an error (inside NVDA, 2026-12-24); and one that is never shown.
		with open(os.path.join(harness.ROOT, "tests", "goosewalk.txt"), encoding="utf-8") as f:
			walk = f.read()
		said, ended, _wrote = tried("no window", walk)
		assert "no window of it came up" in said and "None as its parent" in said and ended == T.GONE, (said, ended)
		said, ended, _wrote = tried("window", pykeys.created(walk))
		assert said == "" and ended == T.STILL, (said, ended)
		said, ended, _wrote = tried("never shown", GOOD.replace("Window().Show()", "window = Window()"))
		assert "call Show() on the main window" in said and ended == T.HIDDEN, (said, ended)
		# Told of a number, the timer runs: nothing answers it as it was written; bound where its event arrives, it counts to the end; and an error in what it does each second is noticed.
		right = pyorder.timed(COUNTS)
		for name, text, wanted, code in (("silent timer", COUNTS, "a timer of it runs out and nothing happens", T.IDLE), ("right timer", right, "", T.STILL), ("bad timer", right.replace("self.remaining_time -= 1", "self.remaining -= 1"), "AttributeError", T.STILL),
				("bad end", right.replace("self.timer.Stop()", "self.timer.Halt()"), "AttributeError", T.STILL)):
			said, ended, _wrote = tried(name, text)
			assert (wanted in said and (bool(said) is bool(wanted))) and ended == code, (name, said, ended)
	else:
		print("wxPython is not here, so no real program was started.")
finally:
	shutil.rmtree(HOME, ignore_errors=True)
print("OK")
