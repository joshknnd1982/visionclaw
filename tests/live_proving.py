# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The tests of programs (claw/proving.py, prover.py) for real: small programs of several languages are really started, worked and judged, where nobody sees or hears them, in a folder of the script's own that is
deleted. No model: the examples are written here. Needs Python with wxPython and the C# compiler of Windows, and Edge for the page. Nothing goes online.

  python -u tests/live_proving.py [name ...]     about a second for text and pages, five to fifteen for a window"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

import harness  # noqa: F401
from visionClaw import prover
from visionClaw.claw import languages, proving

CSC = os.path.join(os.environ["SystemRoot"], "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
STEPS = '''import wx


def kilometers(steps, stride=0.75):
	return steps * stride / 1000


class Frame(wx.Frame):
	def __init__(self):
		super().__init__(None, title="Walking")
		panel, sizer = wx.Panel(self), wx.BoxSizer(wx.VERTICAL)
		sizer.Add(wx.StaticText(panel, label="Number of steps:"))
		self.steps = wx.TextCtrl(panel)
		sizer.Add(self.steps)
		sizer.Add(wx.StaticText(panel, label="Unit:"))
		self.unit = wx.Choice(panel, choices=["Kilometers", "Miles"])
		self.unit.SetSelection(0)
		sizer.Add(self.unit)
		button = wx.Button(panel, label="&Convert")
		button.Bind(wx.EVT_BUTTON, self.convert)
		sizer.Add(button)
		about = wx.Button(panel, label="About")
		about.Bind(wx.EVT_BUTTON, lambda event: wx.MessageBox("This tells how far you walk.", "About"))
		sizer.Add(about)
		sizer.Add(wx.StaticText(panel, label="Distance:"))
		self.told = wx.TextCtrl(panel, style=wx.TE_READONLY)
		sizer.Add(self.told)
		panel.SetSizer(sizer)
		self.Show()

	def convert(self, event):
%s
		far = kilometers(steps)
		if self.unit.GetStringSelection() == "Miles":
			far /= 1.609344
		self.told.SetValue("%%.2f %%s" %% (far, self.unit.GetStringSelection().lower()))
		self.told.SetFocus()


app = wx.App()
Frame()
app.MainLoop()
'''
CAREFUL = '''		try:
			steps = int(self.steps.GetValue())
			if steps < 0:
				raise ValueError
		except ValueError:
			self.told.SetValue("Type a whole number of steps, such as 5000.")
			self.told.SetFocus()
			return'''
CARELESS = "\t\tsteps = int(self.steps.GetValue())"
TIP = '''using System; using System.Windows.Forms; using System.Drawing;
class F : Form {
	TextBox a = new TextBox { Top = 30, Left = 10 }, r = new TextBox { Top = 120, Left = 10, ReadOnly = true }; NumericUpDown n = new NumericUpDown { Top = 70, Left = 10 }; CheckBox k = new CheckBox { Text = "Twice", Top = 150, Left = 10 };
	F() { Text = "Tip"; Controls.Add(new Label { Text = "&Bill:", Top = 10, Left = 10 }); Controls.Add(a); Controls.Add(new Label { Text = "Percent:", Top = 52, Left = 10 }); Controls.Add(n); Controls.Add(new Label { Text = "Total:", Top = 100, Left = 10 }); Controls.Add(r); Controls.Add(k);
		var b = new Button { Text = "&Work it out", Top = 180, Left = 10, Width = 120 };
		b.Click += (s, e) => { double v = double.Parse(a.Text); double t = v * (double)n.Value / 100; if (k.Checked) t *= 2; r.Text = (v + t).ToString("0.00", System.Globalization.CultureInfo.InvariantCulture); }; Controls.Add(b); }
	[STAThread] static void Main() { Application.EnableVisualStyles(); Application.Run(new F()); } }
'''
PAGE = '''<!DOCTYPE html><html lang="en"><head><title>Tip calculator</title></head><body><main><h1>Tip calculator</h1>
<label for="b">Bill</label><input id="b" type="text"><label for="p">Percent</label><input id="p" type="number" value="10">
<label>People <select id="w"><option>1</option><option>2</option></select></label>
<button onclick="go()">Work it out</button><div id="r" role="status" aria-live="polite"></div></main>
<script>function go() { const v = parseFloat(b.value); if (isNaN(v)) { %s return; } r.textContent = "Each pays " + (v * (1 + p.value / 100) / w.value).toFixed(2); }</script></body></html>
'''
ASKS = '''print("This adds two numbers.")
one = float(input("First number: "))
two = float(input("Second number: "))
print("Together:", one + two)
'''
LOOPS = '''import random


def number(question):
	while True:
		text = input(question)
		try:
			return int(text)
		except ValueError:
			print("Type a whole number.")


sides = number("How many sides? ")
print("You rolled", random.randint(1, sides) if sides > 0 else "nothing")
'''
BEEPS = "import winsound\nprint('It is', 7 * 6)\nwinsound.Beep(500, 3000)\n"
OWN = "import unittest\nimport adding\n\n\nclass Adding(unittest.TestCase):\n\tdef test_adds(self):\n\t\tself.assertEqual(adding.add(2, 3), 5)\n\n\tdef test_negative(self):\n\t\tself.assertEqual(adding.add(-2, -3), -5)\n"


def fill(kind, name, value):
	return {"do": proving.FILL, "kind": kind, "name": name, "nth": 0, "value": value}


def press(name):
	return {"do": proving.PRESS, "kind": "Button", "name": name, "nth": 0}


def example(shows, *steps):
	return {"steps": list(steps), "shows": shows, "by": proving.MODEL}


STEPS_RIGHT = [
	example("7.5", fill("Edit", "Number of steps:", "10000"), press("Convert")), example("4.66 miles", fill("Edit", "Number of steps:", "10000"), fill("ComboBox", "Unit:", "Miles"), press("Convert")),
	example("0.75 km", fill("Edit", "Number of steps:", "1000"), press("Convert"))]
# name: (language, {file: text}, the examples, what is wrong with it: the start of each line, or "why" where it is not tried at all)
PROGRAMS = {
	"window": (languages.PYTHON, {"walking.py": STEPS % CAREFUL}, STEPS_RIGHT, []),
	"careless": (languages.PYTHON, {"walking.py": STEPS % CARELESS}, STEPS_RIGHT, ["With nothing typed, then Convert pressed: the program stops with an error, ValueError", "With letters typed, then Convert pressed: the program stops with an error, ValueError"]),
	"wrong": (languages.PYTHON, {"walking.py": (STEPS % CAREFUL).replace("/ 1000", "/ 100")}, STEPS_RIGHT[:1], ["With 10000 typed into Number of steps, then Convert pressed: it says \"75.00 kilometers\", and it must say 7.5."]),
	"csharp": (languages.CSHARP, {"Tip.cs": TIP}, [
		example("92", fill("Edit", "Bill:", "80"), fill("Spinner", "Percent:", "15"), press("Work it out")), example("104", fill("Edit", "Bill:", "80"), fill("Spinner", "Percent:", "15"), fill("CheckBox", "Twice", "on"), press("Work it out"))],
		["With nothing typed, then Work it out pressed: the program stops with an error, ", "With letters typed, then Work it out pressed: the program stops with an error, "]),
	"page": (languages.WEB, {"index.html": PAGE % "r.textContent = 'Type the bill as a number.';"}, [
		example("88", fill("Edit", "Bill", "80"), press("Work it out")), example("Each pays 44", fill("Edit", "Bill", "80"), fill("ComboBox", "People", "2"), press("Work it out"))], []),
	"pageerror": (languages.WEB, {"index.html": PAGE % "nothingOfThisName();"}, [], [
		"With nothing typed, then Work it out pressed: the program stops with an error, Uncaught ReferenceError: nothingOfThisName is not defined (line %d)" % (PAGE[:PAGE.index("%s")].count("\n") + 1), "With letters typed, then Work it out pressed: the program stops with an error, Uncaught ReferenceError: nothingOfThisName is not defined (line %d)" % (PAGE[:PAGE.index("%s")].count("\n") + 1)]),
	"asks": (languages.PYTHON, {"adding.py": ASKS}, [{"types": ["2", "3"], "shows": "5", "by": proving.MODEL}], [
		"Nothing typed each time it asks: the program stops with an error, ValueError", "Letters typed each time it asks: the program stops with an error, ValueError"]),
	"loops": (languages.PYTHON, {"dice.py": LOOPS}, [{"types": ["6"], "shows": "1 to 6", "by": proving.MODEL}], []),
	"beeps": (languages.PYTHON, {"beeps.py": BEEPS}, [{"types": [], "shows": "42", "by": proving.MODEL}], []),
	"tk": (languages.PYTHON, {"t.py": "import tkinter\nroot = tkinter.Tk()\nroot.mainloop()\n"}, [], "why"),
	"deletes": (languages.PYTHON, {"d.py": "import os\nos.remove('x.txt')\n"}, [], "why"),
	"sound": (languages.CSHARP, {"S.cs": "using System; class S { static void Main() { Console.Beep(400, 2000); } }"}, [], "why"),
}


def main():
	sys.stdout.reconfigure(errors="replace")
	base, bad = tempfile.mkdtemp(prefix="visionclaw-proving-"), []
	look = lambda name: sys.executable if name in ("python", "py") else shutil.which(name)  # noqa: E731
	try:
		for name in sys.argv[1:] or [*PROGRAMS, "own"]:
			began, folder = time.monotonic(), os.path.join(base, name)
			os.makedirs(folder)
			if name == "own":
				for file, text in (("adding.py", "def add(a, b):\n\treturn a + abs(b)\n"), ("test_adding.py", OWN)):
					with open(os.path.join(folder, file), "w", encoding="utf-8") as f:
						f.write(text)
				with prover.Prover(look, lambda: base, lambda version: CSC) as made:
					count, said = made.own(folder, languages.PYTHON)
				print(f"{'as wanted' if count == (2, 1) else 'NOT AS WANTED'}  own: {count}, {time.monotonic() - began:.1f} s")
				bad += [] if count == (2, 1) else [name]
				continue
			ident, files, examples, wanted = PROGRAMS[name]
			for file, text in files.items():
				with open(os.path.join(folder, file), "w", encoding="utf-8") as f:
					f.write(text)
			finished = ""
			if ident == languages.CSHARP:
				os.makedirs(os.path.join(folder, "dist"))
				finished = os.path.join(folder, "dist", name + ".exe")
				subprocess.run([CSC, "/nologo", "/target:" + ("winexe" if name == "csharp" else "exe"), "/out:" + finished, "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", os.path.join(folder, next(iter(files)))], check=True, stdout=subprocess.DEVNULL)
			with prover.Prover(look, lambda: base, lambda version: CSC) as made:
				outcome = proving.Outcome()
				try:
					stage = made.stage(folder, ident, name, finished)
					fault = stage.comes()
					assert not fault, fault
					tries = proving.lines() if stage.text else proving.tries(stage.there)
					for item in stage.run(tries + examples):
						if item.right and not item.check.get("by"):
							outcome.tried += 1
							outcome.kinds += [item.check["said_as"]] if item.check["said_as"] else []
						else:
							(outcome.right if item.right else outcome.wrong).append(item)
				except prover.NotTried as e:
					outcome.why = str(e)
			got = [proving.wrong(item) for item in outcome.wrong]
			fine = bool(outcome.why) if wanted == "why" else not outcome.why and len(got) == len(wanted) and all(line.startswith(start) for line, start in zip(got, wanted)) and len(outcome.right) + len([item for item in outcome.wrong if item.check.get("by")]) == len(examples)
			print(f"{'as wanted' if fine else 'NOT AS WANTED'}  {name}, {time.monotonic() - began:.1f} s: {outcome.text(name)}", flush=True)
			bad += [] if fine else [name]
		left = [name for name in os.listdir(base) if name.startswith(prover.PREFIX)]
		print("nothing left behind" if not left else f"LEFT BEHIND: {left}")
		print("ALL AS WANTED" if not bad and not left else f"NOT AS WANTED: {bad}")
		return 1 if bad or left else 0
	finally:
		shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
	sys.exit(main())
