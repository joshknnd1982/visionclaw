# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Accessibility in every program that is written, whatever its language (claw/accessible.py): what Goose is told for each language, what
plain code finds in a project's files and what it must leave alone, what goes back to Goose and what the user hears. Plain Python: no model,
nothing is run.

  python tests/test_accessible.py
"""
import os
import shutil
import tempfile

import harness  # noqa: F401
from visionClaw.claw import accessible as A, goose, gooserun, languages as L, microaddons, prompts

folder = tempfile.mkdtemp(prefix="visionclaw-test-accessible-")


def look(**files):
	"""The kinds of problem in a project of these files (name with __ for the dot)."""
	shutil.rmtree(folder, ignore_errors=True)
	for name, text in files.items():
		path = os.path.join(folder, name.replace("__", "."))
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
	return A.problems(folder)


def kinds(**files):
	return [item.kind for item in look(**files)]


def told():
	"""Every language there is gets accessibility first, in its own terms, and only in its own."""
	for ident in list(L.NAMES) + [L.OTHER, ""]:
		text = A.says(ident)
		assert text.startswith("Accessibility comes first") and "screen reader" in text and "keyboard" in text, ident
		assert len(text) < 1700, (ident, len(text))  # it goes with every task to a small model
	for ident, word in ((L.JAVA, "setLabelFor"), (L.CSHARP, "AccessibleName"), (L.C, "IsDialogMessage"), (L.CPP, "STATIC"), (L.ANDROID, "labelFor"), (L.WEB, "role=\"status\""), (L.SHELL, "Label"), (L.RUST, "web page"),
			(L.GO, "web page"), (L.NODE, "web page"), (L.KOTLIN, "setAccessibleName")):
		assert word in A.says(ident), (ident, word)
	assert "wx.StaticText" in A.says(L.PYTHON, wx=True) and "Never use tkinter" in A.says(L.PYTHON, wx=True)
	assert "wxPython is not on this computer" in A.says(L.PYTHON) and "Never use tkinter" in A.says("") and "console" not in A.says(L.WEB)
	text = goose.agentsText("Garden", shell=goose.POWERSHELL)
	assert text.index("Accessibility comes first") < text.index("## What always holds") and "whatever language" in text and "WCAG 2.2" in text


PAGE = "<!DOCTYPE html>\n<html lang=\"en\"><head><title>Dice</title></head><body>{}</body></html>"


def pages():
	assert kinds(index__html="<html><body><p>Hi</p></body></html>") == ["lang", "title"]
	for wrong, kind in (
			("<img src='a.png'>", "alt"), ("<input type='text' id='n'>", "label"), ("<label>Name</label><input id='n'>", "label"), ("<select><option>1</select>", "label"), ("<button></button>", "empty"),
			("<button><img src='x.png' alt=''></button>", "empty"), ("<button>\u00d7</button>", "empty"), ("<a href='b.html'><i class='icon'></i></a>", "empty"), ("<div onclick='go()'>Roll</div>", "click"),
			("<button tabindex='3'>Roll</button>", "tabindex"), ("<iframe src='x'></iframe>", "frame")):
		assert kinds(index__html=PAGE.format(wrong)) == [kind], (wrong, look(index__html=PAGE.format(wrong)))
	for right in (
			"<img src='a.png' alt=''>", "<label for='n'>Name</label><input id='n'>", "<input id='n'><label for='n'>Name</label>", "<label>Name <input></label>", "<input aria-label='Name'>", "<input type='hidden'>",
			"<input type='submit'>", "<button>Roll</button>", "<button aria-label='Close'>\u00d7</button>", "<button><img src='x.png' alt='Roll'></button>", "<button><span>Roll</span></button>",
			"<div onclick='go()' role='button' tabindex='0'>Roll</div>", "<a id='top'></a>", "<button tabindex='-1'>Roll</button>", "<svg aria-hidden='true' onclick='x()'></svg>",
			"<button id='roll'></button><script>document.getElementById('roll').textContent = 'Roll'</script>", "<script>var s = \"<img src='a.png'>\";</script>", "<!-- <img src='a.png'> -->"):
		assert kinds(index__html=PAGE.format(right)) == [], (right, look(index__html=PAGE.format(right)))
	# A piece of a page has no head of its own.
	assert kinds(part__html="<p>Hello</p>") == []
	assert look(index__html=PAGE.format("\n\n<img src='a.png'>"))[0].line == 4


def speech():
	"""What a program says by itself, on every system (the owner, 2026-12-23: "where a program talks by itself with sapi5, it must implement accessible speech controls")."""
	for words, wanted in (
			("write a dice game", True), ("a countdown timer", True), ("make it read the text out loud", True), ("use sapi 5", True), ("a notes program", False), ("write a program that says the days until spring", False),
			("a list of my books", False)):
		assert A.talks(words) is wanted, words
	for ident, wx, linux, wanted in (
			(L.PYTHON, True, "", ("speech.settings(self)", "speech.alert")), (L.CSHARP, False, "", ("Speech.Settings(this)", "Speech.Alert")), (L.C, False, "", ("SAPI 5", "SPI_GETSCREENREADER")), (L.PYTHON, False, "only", ("Speech Dispatcher", "set_output_module")),
			(L.ANDROID, False, "", ("getEngines", "setPitch")), (L.IOS, False, "", ("AVSpeechSynthesizer", "pitchMultiplier")), (L.WEB, False, "", ("speechSynthesis",))):
		text = A.says(ident, wx, linux, True)
		assert all(word in text for word in wanted), (ident, linux, text)
		for control in ("voice", "rate", "pitch", "volume") + (() if ident in (L.WEB, L.IOS) else ("engine", "variant")):
			assert control in text, (ident, linux, control)
	assert "AT-SPI" in A.says(L.C, linux="only") and "Tkinter tells Orca nothing" in A.says(L.PYTHON, linux="only") and "AT-SPI" in A.says(L.PYTHON, linux="too") and "AT-SPI" not in A.says(L.PYTHON)
	assert A.AROUND in A.says(L.C) and A.AROUND not in A.says(L.C, console=True) and A.AROUND not in A.says(L.C, linux="only")
	# A voice of its own without a word for its rate, pitch, volume or voice anywhere.
	talks = "import win32com.client\nv = win32com.client.Dispatch('SAPI.SpVoice')\nv.Speak('ten')\n"
	found = look(app__py=talks)
	assert [item.kind for item in found] == ["voice"] and found[0].line == 2 and "no control for its rate, pitch, volume and voice" in found[0].text and found[0].plain == "the program talks, and its rate, pitch, volume and voice cannot be set", found
	assert "for its pitch:" in look(app__py=talks + "v.Rate = 3\nv.Volume = 90\nv.Voice = one\n")[0].text
	assert kinds(app__py=talks + "v.Rate = rate\nv.Volume = volume\nv.Voice = voice\nsay('<pitch middle=\"3\">')\n") == []
	assert kinds(App__java="import android.speech.tts.TextToSpeech;\nclass A { TextToSpeech t; }") == ["voice"] and kinds(index__html=PAGE.format("<script>speechSynthesis.speak(new SpeechSynthesisUtterance('a'))</script>")) == ["voice"]
	assert kinds(app__py="print('the voice of the people')\n") == []
	# With VisionClaw's part for speech in the project, its window of settings only has to be opened from somewhere; that part itself is judged by nobody.
	for ident, name, file, call, opens in ((L.PYTHON, "speech.py", "app__py", "import speech\nspeech.say('ten')\n", "speech.settings(None)\n"), (L.CSHARP, "Speech.cs", "App__cs", 'class P { void A() { Speech.Say("ten"); } }\n', "// \nclass Q { void B() { Speech.Settings(this); } }\n")):
		given, text = A.speechFile(ident, wx=True)
		assert given == name and gooserun.ours(write(name, text)), name
		both = {name.replace(".", "__"): text}
		assert kinds(**{file: call}, **both) == ["voice"] and kinds(**{file: call + opens}, **both) == [], (name, look(**{file: call}, **both))
	assert A.speechFile(L.PYTHON) == ("", "") and A.speechFile(L.PYTHON, True, "only") == ("", "") and A.speechFile(L.C) == ("", "")
	# Words that ask for a program that talks: with VisionClaw's part for speech there, one way is told and no other. Told of both, the real Qwen3 14B gave a good window up (2026-12-23).
	for words, wanted in (("write a talking countdown timer in python", True), ("a clock that announces the hours", True), ("a game that reads the cards out loud", True), ("write a dice game", False), ("a countdown timer", False)):
		assert A.aloud(words) is wanted, words
	for ident in (L.PYTHON, L.CSHARP):
		one, both = A.says(ident, True, talk=True, window=True), A.says(ident, True, talk=True)
		assert "no package" in one and "every time it changes" in one and A.CONSOLE not in one and A.AROUND not in one and A.CONSOLE in both and A.AROUND in both and "every time it changes" not in both, one
	assert A.CONSOLE in A.says(L.C, talk=True, window=True) and A.AROUND in A.says(L.PYTHON, False, talk=True, window=True) and A.AROUND not in A.says(L.PYTHON, True, talk=True, console=True, window=True)
	# What it shows each second and never says: plain code lets it say that too. The file is the one the model wrote.
	with open(os.path.join(harness.ROOT, "tests", "goosetimer.txt"), encoding="utf-8") as f:
		counts = f.read().replace("self.result_text.SetFocus()", "self.time_input.SetFocus()", 1)  # that is tests/test_pykeys.py's
	home = os.path.dirname(write("timer.py", counts))
	write("speech.py", A.speechFile(L.PYTHON, True)[1])
	try:
		found = A.problems(home, True)
		assert [item.kind for item in found] == ["mute"] and "f'{self.remaining_time} seconds remaining' is only shown" in found[0].text and A.problems(home) == [], found
		assert A.correct(home, found) == found and A.problems(home, True) == []
		shown = "        self.result_text.SetValue(f\"{self.remaining_time} seconds remaining\")\n"
		assert A.read(os.path.join(home, "timer.py")) == counts.replace(shown, shown + "        speech.say(f\"{self.remaining_time} seconds remaining\")\n")
		# Oftener than once in a second, or two texts at once: that is Goose's. What is said already is left alone.
		for text, kind in ((counts.replace("Start(1000)", "Start(100)"), "mute"), (counts.replace(shown, shown + shown.replace("result_text", "time_input")), "mute"), (counts.replace(shown, shown + "        self.tell(str(self.remaining_time))\n"), "")):
			write("timer.py", text)
			found = A.problems(home, True)
			assert [item.kind for item in found] == [kind] * bool(kind) and not A.correct(home, found) and A.read(os.path.join(home, "timer.py")) == text, (kind, found)
		# Speech that comes out of a window, in a program that has none: nobody would hear it, and it needs no button for settings.
		write("timer.py", "import speech\nspeech.say('ten')\n")
		found = A.problems(home, True)
		assert [item.kind for item in found] == ["mute"] and "print each of these lines instead" in found[0].text and "button" not in found[0].text, found
	finally:
		for name in ("timer.py", "speech.py"):
			os.remove(os.path.join(home, name))
	# What VisionClaw's part says is heard: the button that calls it is not silent.
	assert "silent" not in " ".join(kinds(app__py=SILENT)) or kinds(app__py=SILENT) != kinds(app__py=SILENT.replace("import random", "import random\nimport speech").replace("self.score_label.Refresh()", "speech.say(str(self.score))"))


def write(name, text):
	path = os.path.join(folder, name)
	os.makedirs(folder, exist_ok=True)
	with open(path, "w", encoding="utf-8", newline="\n") as f:
		f.write(text)
	return path


def addons():
	"""The same for an NVDA add-on (the owner, 2026-12-23: "this goes for nvda-addon writing, too")."""
	source = 'import globalPluginHandler, wx, gui\nfrom scriptHandler import script\n\n\nclass GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\t@script(gesture="kb:NVDA+alt+z", description="Notes")\n\tdef script_notes(self, gesture):\n\t\twx.CallAfter(self.show)\n\n' \
		'\tdef show(self):\n\t\td = wx.Dialog(gui.mainFrame, title="Notes")\n\t\td.text = wx.TextCtrl(d)\n\t\td.ShowModal()\n'
	assert len(A.addonProblems(source)) == 1 and "no name" in A.addonProblems(source)[0]
	assert any("no name" in text for text in microaddons.checkAgainst(source, "open a window with a text field for notes when I press NVDA+alt+z"))
	made = microaddons.tidy(source, "open a window with a text field for notes when I press NVDA+alt+z")
	assert "wx.StaticText(d" in made and A.addonProblems(made) == [], made
	assert "its rate" in A.addonProblems(source.replace("d.ShowModal()", "CreateObject('SAPI.SpVoice').Speak('x')").replace("wx.TextCtrl(d)", "1"))[0]
	assert A.addonProblems("import ui\nui.message('hello')\n") == []
	for words, part in (("an add-on that opens a window with my notes", "codeWindow"), ("an add-on that speaks with sapi 5", "codeVoice"), ("an add-on that says the time", "")):
		assert (part in prompts.codeKinds(words)) if part else not {"codeWindow", "codeVoice"} & set(prompts.codeKinds(words)), words
	assert "wx.StaticText is made right before" in prompts.addonSays("opens a window") and "ui.message" in prompts.addonSays("speaks with sapi 5")


def output():
	"""What a command or a program without a window wrote, as lines that can be heard: every word and number stays."""
	for text, wanted in (
			("\x1b[32mok\x1b[0m\n", "ok\n"), ("10%\r20%\r100% done\r\n", "100% done\n"), ("\u2502 Name \u2502 Size \u2502\n\u251c\u2500\u2500\u253c\u2500\u2500\u2524\n\u2502 a    \u2502 3    \u2502", "Name  Size\na  3"), ("ab\b\bcd", "cd"),
			("a   b\n\n---\n+1", "a   b\n\n---\n+1"), ("\u280b working\r\u2819 working\rready", "ready"), ("", "")):
		assert gooserun.readable(text) == wanted, (text, gooserun.readable(text))


def programs():
	assert kinds(app__py="import tkinter as tk\nfrom tkinter import ttk\n") == ["toolkit"] and kinds(app__py="from turtle import *\n") == ["toolkit"]
	assert kinds(app__py="# import tkinter\nprint('tkinter')\n") == [] and kinds(app__py="def broken(:\n") == []
	# A game that speaks is played by ear.
	assert kinds(game__py="import pygame\n") == ["toolkit"] and kinds(game__py="import pygame\nimport speech\n", speech__py="import pyttsx3\n") == ["voice"]
	assert kinds(app__py="import wx\nx = wx.TextCtrl(p)\n") == ["label"]
	assert kinds(app__py="import wx\nl = wx.StaticText(p, label='Name')\nx = wx.TextCtrl(p)\n") == [] and kinds(app__py="import wx\nx = wx.Button(p, label='Roll')\n") == []
	# A label made by a helper in another file is a label (found with NVDA's own gui/guiHelper.py on 2026-12-22).
	# A console program: the screen cleared, and dice drawn out of signs, as the real Qwen3 14B wrote them on 2026-12-22.
	dice = "import os\n\ndef clear():\n\tos.system('cls' if os.name == 'nt' else 'clear')\n\nart = {1: '\\n-------\\n|     |\\n|  *  |\\n|     |\\n-------'}\n"
	assert kinds(dice__py=dice) == ["clear", "drawing"], kinds(dice__py=dice)
	assert kinds(dice__py="print('\\033[2J')\n") == ["clear"] and kinds(a__py="print('+-----+')\nprint('| o o |')\nprint('| o o |')\nprint('|  o  |')\n") == ["drawing"]
	assert kinds(P__cs='class P { static void Main() { System.Console.Clear(); } }') == ["clear"] and kinds(m__c='int main(void) { system("cls"); }') == ["clear"]
	assert kinds(m__go='func main() { fmt.Print("\\033[H\\033[2J"); fmt.Println(`\n+---+\n| * |\n| * |\n| * |`) }') == ["clear", "drawing"]
	assert kinds(a__py="print('-----')\nprint('Name | Points')\nprint('a | b')\nx = 'clear the table'\nprint('Press - or +')\n") == [] and kinds(m__c='// system("cls")\nint main(void) { puts("----"); puts("a | b"); }') == []
	assert kinds(a__py="t = '| A | B |\\n|---|---|\\n| 1 | 2 |\\n|---|:-:|\\n|---|---|\\n| --- | --- |'\n") == []
	assert kinds(a__py="scores.clear()\nos.system('clear_scores.exe')\nrows = ['|', '|', '|', ' | ']\n") == []
	assert kinds(app__py="import wx\nx = wx.TextCtrl(p)\n", help__py="import wx\ndef named(p, t):\n\treturn wx.StaticText(p, label=t)\n") == []
	assert kinds(A__cs="var t = new TextBox();", B__cs="Label Make() { return new Label(); }") == []
	assert kinds(App__java="JTextField f = new JTextField(20);") == ["label"] and kinds(App__java="JTextField f = new JTextField(20); l.setLabelFor(f);") == []
	assert kinds(App__java="// new JTextField(20)\nString s = \"new JTextField(\";\nJButton b = new JButton(\"Roll\");") in ([], ["label"])  # a text in quotes may fool it
	assert kinds(App__java="// new JTextField(20)\nJButton b = new JButton(\"Roll\");") == []
	assert kinds(MainActivity__java="import android.widget.EditText;\nEditText e = new EditText(this);") == ["label"]
	assert kinds(MainActivity__java="import android.widget.EditText;\nEditText e = new EditText(this); e.setHint(\"Name\");") == []
	assert kinds(MainActivity__java="import android.widget.ImageButton;\nImageButton b = new ImageButton(this);") == ["alt"]
	assert kinds(MainActivity__java="import android.widget.ImageButton;\nImageButton b = new ImageButton(this); b.setContentDescription(\"Roll\");") == []
	assert kinds(P__cs="var t = new TextBox();") == ["label"] and kinds(P__cs="var l = new Label(); var t = new TextBox();") == [] and kinds(P__cs="Console.WriteLine(\"Hi\");") == []
	assert kinds(p__ps1="$t = New-Object System.Windows.Forms.TextBox") == ["label"] and kinds(p__ps1="$l = New-Object System.Windows.Forms.Label\n$t = New-Object System.Windows.Forms.TextBox") == []
	made = "CreateWindowW(L\"EDIT\", L\"\", WS_CHILD, 0, 0, 9, 9, h, 0, 0, 0);"
	assert kinds(main__c=made) == ["label", "tab"], look(main__c=made)
	assert kinds(main__c="CreateWindowW(L\"STATIC\", L\"Name\", 0);" + made + "while (GetMessage(&m, 0, 0, 0)) if (!IsDialogMessage(h, &m)) DispatchMessage(&m);") == []
	assert kinds(main__c="CreateWindowW(L\"STATIC\", L\"Name\", 0);" + made, loop__c="IsDialogMessage(h, &m);") == [] and kinds(main__c="printf(\"Hi\");") == []
	android = "<LinearLayout xmlns:android=\"http://schemas.android.com/apk/res/android\">{}</LinearLayout>"
	assert kinds(main__xml=android.format("<ImageButton android:id=\"@+id/a\"/>")) == ["alt"] and kinds(main__xml=android.format("<EditText android:id=\"@+id/a\"/>")) == ["label"]
	assert kinds(main__xml=android.format("<TextView android:labelFor=\"@+id/a\" android:text=\"Name\"/><EditText android:id=\"@+id/a\"/><ImageButton android:contentDescription=\"Roll\"/>")) == []
	wpf = "<Window xmlns=\"http://schemas.microsoft.com/winfx/2006/xaml/presentation\">{}</Window>"
	assert kinds(M__xaml=wpf.format("<TextBox Name=\"n\"/>")) == ["label"]
	assert kinds(M__xaml=wpf.format("<Label Target=\"{Binding ElementName=n}\">Name</Label><TextBox Name=\"n\"/>")) == [] and kinds(M__xaml=wpf.format("<TextBox AutomationProperties.Name=\"Name\"/>")) == []
	assert kinds(notes__xml="<notes><ImageButton/><TextBox/></notes>") == []


# As the real Qwen3 14B wrote it inside NVDA on 2026-12-22: rolling changes a text on the window, and NVDA says nothing.
SILENT = """import wx
import random

class DiceGame(wx.Frame):
	def __init__(self):
		super().__init__(None)
		panel = wx.Panel(self)
		self.score_label = wx.StaticText(panel, label="Current Score: 0")
		self.roll_button = wx.Button(panel, label="Roll Dice")
		self.roll_button.Bind(wx.EVT_BUTTON, self.on_roll)
		self.score = 0

	def on_roll(self, event):
		self.score += random.randint(1, 6)
		self.score_label.SetLabel(f"Current Score: {self.score}")
		self.score_label.Refresh()
"""


# As the real Qwen3 14B corrected its game inside NVDA on 2026-12-23, in the end: the roll is heard and the score is not, and after a reset the
# focus goes to an empty field.
HALF = """import wx
import random

class DiceGame(wx.Frame):
	def __init__(self, *args, **kwargs):
		super(DiceGame, self).__init__(*args, **kwargs)
		panel = wx.Panel(self)
		self.score_label = wx.StaticText(panel, label="Current Score: 0")
		self.roll_button = wx.Button(panel, label="Roll Dice")
		self.reset_button = wx.Button(panel, label="Reset Game")
		self.result_text = wx.TextCtrl(panel, style=wx.TE_READONLY | wx.TE_CENTER)
		self.roll_button.Bind(wx.EVT_BUTTON, self.on_roll)
		self.reset_button.Bind(wx.EVT_BUTTON, self.on_reset)
		self.current_score = 0

	def on_roll(self, event):
		roll = random.randint(1, 6)
		self.current_score += roll
		self.score_label.SetLabel(f"Current Score: {self.current_score}")
		self.result_text.SetValue(f"You rolled a {roll}!")
		self.result_text.SetFocus()
		self.score_label.Refresh()

	def on_reset(self, event):
		self.current_score = 0
		self.score_label.SetLabel("Current Score: 0")
		self.result_text.SetValue("")
		self.result_text.SetFocus()
"""


def halfHeard():
	"""Something is said after the button, and not what counts: both buttons are told of at once, and only what is certain."""
	# Its field is made after a button, so NVDA has no name for it ("1 control in it has no name", inside NVDA the same day).
	found = look(main__py=HALF)
	assert [(item.kind, item.line) for item in found] == [("label", 11), ("unheard", 19), ("unheard", 26)] and found[0].text.startswith("self.result_text is made right after a wx.Button"), found
	field = "\t\tself.result_text = wx.TextCtrl"
	labelled = HALF.replace(field, "\t\twx.StaticText(panel, label=\"Result\")\n" + field)
	found = look(main__py=labelled)
	assert [(item.kind, item.line) for item in found] == [("unheard", 20), ("unheard", 27)], found
	assert "self.score_label changes in on_roll" in found[0].text and "give it to self.result_text in a single SetValue" in found[0].text, found[0].text
	assert "on_reset" in found[1].text and "while that is empty" in found[1].text, found[1].text
	assert A.report(found, [], [], "Dice").count("never spoken, 2 times in main.py") == 1
	roll, reset = 'f"You rolled a {roll}!"', 'self.result_text.SetValue("")'
	right = labelled.replace(reset, 'self.result_text.SetValue("Current Score: 0")')
	# Every way that says the score: in the text itself, through a name, through the label, in a message, in a text made elsewhere.
	for text in ('f"You rolled a {roll}! Score {self.current_score}"', 'f"You rolled a {roll}. " + self.score_label.GetLabel()', '"You rolled a {}, {}".format(roll, self.current_score)', "self.told()", 'str(self.current_score)'):
		assert kinds(main__py=right.replace(roll, text)) == [], text
	named = right.replace("\t\tself.score_label.SetLabel(f", "\t\ttext = f\"Score {self.current_score}\"\n\t\tself.score_label.SetLabel(f")
	assert kinds(main__py=named.replace(roll, "text")) == [] and kinds(main__py=named) == ["unheard"]
	copied = right.replace("self.current_score += roll", "total = self.total + roll\n\t\tself.current_score = total")
	assert kinds(main__py=copied.replace(roll, 'f"Total {total}"')) == [] and kinds(main__py=copied) == ["unheard"]
	box = right.replace('self.result_text.SetFocus()\n\t\tself.score_label.Refresh()', 'wx.MessageBox(f"%s")')
	assert kinds(main__py=box % "{roll}, score {self.current_score}") == [] and "self.result_text changes in on_roll" in look(main__py=box % "Score {self.current_score}")[0].text
	helper = right.replace("self.result_text.SetValue(" + roll + ")\n\t\tself.result_text.SetFocus()", "self.tell(f'{roll}, {self.current_score}')") + "\n\tdef tell(self, text):\n\t\tself.result_text.SetValue(text)\n\t\tself.result_text.SetFocus()\n"
	assert kinds(main__py=helper) == []
	# The same in the languages with braces, for a read-only field that is only emptied.
	java = "JTextField out = new JTextField();\nout.setEditable(false);\nJLabel score = new JLabel();\nscore.setLabelFor(out);\nbutton.addActionListener(e -> { score.setText(\"Score: 0\"); %s out.requestFocusInWindow(); });\n"
	assert kinds(A__java=java % "out.setText(\"\");") == ["unheard"] and "out while that is empty" in look(A__java=java % "out.setText(\"\");")[0].text
	assert kinds(A__java=java % "out.setText(\"Score: 0\");") == [] and kinds(A__java=(java % "out.setText(\"\");").replace("out.setEditable(false);", "")) == []
	sharp = "Label score = new Label();\nTextBox result = new TextBox { Left = 5, ReadOnly = true };\nvoid Reset(object sender, EventArgs e) { points = 0; score.Text = $\"Score {points}\"; %s result.Focus(); }\n"
	assert kinds(P__cs=sharp % "result.Clear();") == ["unheard"] and kinds(P__cs=sharp % "result.Text = \"\";") == ["unheard"] and kinds(P__cs=sharp % "result.Text = string.Empty;") == ["unheard"]
	assert kinds(P__cs=sharp % "result.Text = score.Text;") == [] and kinds(P__cs=sharp % "result.Clear(); result.AppendText(score.Text);") == [] and kinds(P__cs=(sharp % "result.Clear();").replace(", ReadOnly = true", "")) == []
	shell = "$score = New-Object System.Windows.Forms.Label\n$out = New-Object System.Windows.Forms.TextBox\n$out.ReadOnly = $true\n$reset.Add_Click({ $score.Text = \"Score $n\"; %s; $out.Focus() })\n"
	assert kinds(p__ps1=shell % "$out.Text = ''") == ["unheard"] and kinds(p__ps1=shell % "$out.Text = \"Score $n\"") == []
	# A request for this and nothing else, and one for more.
	for words in ("make my Dice game project accessible.", "Ask Goose to make my dice game accessible with NVDA", "fix the accessibility problems in my Dice game", "please make it work better with a screen reader"):
		assert A.only(words, "Dice game"), words
	for words in ("make my Dice game accessible and add a second die", "make an accessible calculator", "add a sound to my Dice game", "make my Dice game project"):
		assert not A.only(words, "Dice game"), words
	# A field that is emptied to be typed into again, or filled somewhere else, is no fault of this kind.
	assert kinds(main__py=right.replace("style=wx.TE_READONLY | wx.TE_CENTER", "value='1'").replace('self.result_text.SetValue("Current Score: 0")', 'self.result_text.SetValue("")')) == []
	assert kinds(main__py=labelled.replace(roll, "self.told()").replace("\t\t" + reset + "\n", "")) == []
	assert kinds(main__py=labelled.replace(roll, "self.told()").replace(reset, 'self.result_text.SetValue("" if self.quiet else "Reset")')) == []


# As the real Qwen4 35B A3B left the walking program inside NVDA on 2026-12-24, asked to "make it say the kilometers too": the meters were heard, the kilometers were one Tab further.
WALK = """import wx

class Walk(wx.Frame):
	def __init__(self):
		super().__init__(None, title="Walk")
		pnl = wx.Panel(self)
		self.steps_label = wx.StaticText(pnl, label="Enter number of steps:")
		self.steps_input = wx.TextCtrl(pnl)
		self.distance_label = wx.StaticText(pnl, label="Distance walked (&meters):")
		self.distance_result = wx.TextCtrl(pnl, style=wx.TE_READONLY)
		self.km_label = wx.StaticText(pnl, label="Distance walked (&kilometers):")
		self.km_result = wx.TextCtrl(pnl, style=wx.TE_READONLY)
		calculate = wx.Button(pnl, label="Calculate")
		calculate.Bind(wx.EVT_BUTTON, self.OnCalculate)

	def OnCalculate(self, event):
		try:
			steps = int(self.steps_input.GetValue())
			distance = steps * 0.762
			self.distance_result.SetValue(str(distance))
			self.km_result.SetValue(str(distance / 1000))
			self.distance_result.SetFocus()
		except ValueError:
			wx.MessageBox("Please enter a valid number of steps.", "Error")
"""


def allHeard():
	"""Every result of a button is heard, not only the first ("Say them all", the owner on 2026-12-24): plain code puts them together, and leaves alone what is told already."""
	found = look(main__py=WALK)
	assert [(item.kind, item.line) for item in found] == [("unheard", 21)] and "self.km_result changes in OnCalculate" in found[0].text, found
	made = A.heard(WALK)
	joined = '\t\t\tself.distance_result.SetValue(self.distance_result.GetValue() + ", Distance walked (kilometers): " + self.km_result.GetValue())\n'
	assert made == WALK.replace("\t\t\tself.distance_result.SetFocus()\n", joined + "\t\t\tself.distance_result.SetFocus()\n"), made
	assert kinds(main__py=made) == [] and A.heard(made) is None and A.heard(WALK.replace("\n", "\r\n")) == made.replace("\n", "\r\n")
	assert A.correct(folder, look(main__py=WALK)) and kinds(main__py=open(os.path.join(folder, "main.py"), encoding="utf-8").read()) == []
	# A third result the model adds later, after plain code was there, is said too, and no other twice.
	third = made.replace("\t\tcalculate = ", "\t\twx.StaticText(pnl, label=\"Calories:\")\n\t\tself.food = wx.TextCtrl(pnl, style=wx.TE_READONLY)\n\t\tcalculate = ").replace(joined, "\t\t\tself.food.SetValue(f\"{steps * 0.04:.0f}\")\n" + joined)
	assert kinds(main__py=third) == ["unheard"] and A.heard(third).count("self.km_result.GetValue()") == 1 and '+ ", Calories: " + self.food.GetValue())' in A.heard(third), A.heard(third)
	# Told already: in the text itself, through a name, or the same value again.
	first, second = "self.distance_result.SetValue(str(distance))", "self.km_result.SetValue(str(distance / 1000))"
	for text in ('f"{distance} meters, {distance / 1000} kilometers"', '"{} m, {} km".format(distance, distance / 1000)', 'str(distance) + " m, " + str(distance / 1000) + " km"', "self.told(distance)"):
		assert kinds(main__py=WALK.replace(first, f"self.distance_result.SetValue({text})")) == [], text
	assert kinds(main__py=WALK.replace(second, "self.km_result.SetValue(f'{distance:.1f} meters')")) == []
	named = WALK.replace(second, "km = round(distance / 1000, 2)\n\t\t\tself.km_result.SetValue(str(km))")
	assert kinds(main__py=named) == ["unheard"] and kinds(main__py=named.replace("str(distance))", "str(distance))").replace(first, "self.distance_result.SetValue(f'{distance}, {distance / 1000}')")) == [] and joined in A.heard(named)
	assert kinds(main__py=WALK.replace("self.distance_result.SetFocus()", "wx.MessageBox(f'{distance}, {distance / 1000}')")) == []
	# Where it is not certain how, nothing is changed: the text is read again elsewhere, or the result is filled under a condition. A long text of several lines of its own is no second result.
	assert A.heard(WALK + "\n\tdef save(self):\n\t\treturn self.distance_result.GetValue()\n") is None
	assert A.heard(WALK.replace(second, "if steps:\n\t\t\t\t" + second)) is None
	assert kinds(main__py=WALK.replace("self.km_result = wx.TextCtrl(pnl, style=wx.TE_READONLY)", "self.km_result = wx.TextCtrl(pnl, style=wx.TE_READONLY | wx.TE_MULTILINE)")) == []
	# The score that only a label shows is said without a model too, where it is set before the focus is given.
	labelled = HALF.replace("\t\tself.result_text = wx.TextCtrl", "\t\twx.StaticText(panel, label=\"Result\")\n\t\tself.result_text = wx.TextCtrl")
	assert '\t\tself.result_text.SetValue(self.result_text.GetValue() + ", " + self.score_label.GetLabel())\n\t\tself.result_text.SetFocus()\n\t\tself.score_label.Refresh()' in A.heard(labelled), A.heard(labelled)
	# Of a field with several lines NVDA reads the line of the caret, the first, unless its text is selected.
	lines = WALK.replace("self.distance_result = wx.TextCtrl(pnl, style=wx.TE_READONLY)", "self.distance_result = wx.TextCtrl(pnl, style=wx.TE_READONLY | wx.TE_MULTILINE)").replace("\t\t\t" + second + "\n", "")
	two = lines.replace(first, 'self.distance_result.SetValue(f"Meters: {distance}\\nKilometers: {distance / 1000}")')
	assert [item.plain for item in look(main__py=two)] == ["of a result with several lines only the first is spoken"] and kinds(main__py=lines) == []
	whole = A.heard(two)
	assert "\t\t\tif self.distance_result.GetNumberOfLines() > 1 and len(self.distance_result.GetValue()) < 500 - self.distance_result.GetNumberOfLines():\n\t\t\t\tself.distance_result.SelectAll()\n\t\t\tself.distance_result.SetFocus()\n" in whole and kinds(main__py=whole) == [], whole
	for text in ('"\\n".join(rows)', "text", '"You are in a dark wood. The wind is cold, and somewhere to the north a bell rings twice, then nothing more is heard."'):
		assert kinds(main__py=lines.replace(first, "text = f'{distance}\\n{steps}'\n\t\t\tself.distance_result.SetValue(" + text + ")")) == ["unheard"], text
	for text in ("f'{distance}\\n'", "str(distance)", "self.told()"):
		assert kinds(main__py=lines.replace(first, f"self.distance_result.SetValue({text})")) == [], text
	# Both at once: a second result, and several lines.
	both = two.replace("\t\t\tself.distance_result.SetFocus()", "\t\t\tself.km_result.SetValue(str(steps * 3))\n\t\t\tself.distance_result.SetFocus()")
	# The cursor put at the beginning of a result with several lines: its first line alone is heard. As Qwen4 35B A3B wrote it inside NVDA on 2026-12-24.
	begins = (
		"import wx\n\n\nclass F(wx.Frame):\n    def __init__(self):\n        super().__init__(None)\n        panel = wx.Panel(self)\n        button = wx.Button(panel, label='&Show')\n        label = wx.StaticText(panel, label='Next:')\n"
		"        self.told = wx.TextCtrl(panel, style=wx.TE_MULTILINE | wx.TE_READONLY)\n        button.Bind(wx.EVT_BUTTON, self.on_show)\n\n    def on_show(self, event):\n        lines = ['Next 2 holidays:', 'Friday', 'Monday']\n"
		"        text = '\\r\\n'.join(lines)\n        self.told.SetValue(text)\n        self.told.SetFocus()\n        self.told.SetInsertionPoint(0)\n")
	better = A.heard(begins)
	assert kinds(main__py=begins) == ["unheard"] and better and kinds(main__py=better) == [] and "self.told.SelectAll()\n        self.told.SetFocus()\n" in better and "SetInsertionPoint" not in better, better
	assert kinds(main__py=begins.replace("SetInsertionPoint(0)", "SetInsertionPointEnd()")) == []
	# The text put there in both halves of an "if", and the focus after it: 36 seconds of a round of Goose's went into this one line (the same evening, with the library holidays). And in a function that is called.
	halves = begins.replace("        self.told.SetValue(text)\n        self.told.SetFocus()\n        self.told.SetInsertionPoint(0)\n", "        if not lines:\n            self.told.SetValue('None')\n        else:\n            self.told.SetValue(text)\n        self.told.SetFocus()\n")
	called = begins.replace("        self.told.SetFocus()\n        self.told.SetInsertionPoint(0)\n", "").replace("def on_show(self, event)", "def fill(self)") + "\n    def on_show(self, event):\n        self.fill()\n        self.told.SetFocus()\n"
	for source in (halves, called):
		better = A.heard(source)
		assert kinds(main__py=source) == ["unheard"] and better and kinds(main__py=better) == [] and "            self.told.SelectAll()\n        self.told.SetFocus()\n" in better, better
	assert kinds(main__py=both) == ["unheard"] and kinds(main__py=A.heard(both)) == [] and "SelectAll" in A.heard(both) and "+ self.km_result.GetValue()" in A.heard(both), A.heard(both)


def unlabelled():
	"""A field made with something else than a label right before it, in a window that has labels: as measured on 2026-12-23."""
	start = "import wx\n\nclass W(wx.Frame):\n\tdef __init__(self):\n\t\tsuper().__init__(None)\n\t\tpanel = wx.Panel(self)\n\t\twx.StaticText(panel, label='Name')\n"

	def made(*lines):
		return look(main__py=start + "".join(f"\t\t{line}\n" for line in lines))

	for before in ("wx.Button(panel, label='Go')", "wx.CheckBox(panel, label='On')", "wx.TextCtrl(panel)", "wx.StaticLine(panel)", "wx.Choice(panel, choices=[])"):
		found = made(before, "self.list = wx.ListBox(panel)")
		assert [(item.kind, item.line, item.plain) for item in found] == [("label", 9, "a field has no name")] and "self.list" in found[0].text and before.split("(")[0] in found[0].text, (before, found)
	assert len(made("a = wx.TextCtrl(panel)", "b = wx.TextCtrl(panel)", "c = wx.TextCtrl(panel)")) == 2
	assert "the wx.TextCtrl" in made("wx.Button(panel)", "row.Add(wx.TextCtrl(panel), 0, wx.ALL)")[0].text
	# Every one of these has a name, or it is not certain that it has none.
	for right in (
		("a = wx.TextCtrl(panel)",), ("wx.Button(panel)", "wx.StaticText(panel, label='B')", "b = wx.TextCtrl(panel)"), ("wx.Button(panel)", "wx.StaticBox(panel, label='B')", "b = wx.ListBox(panel)"),
		("wx.StaticText(panel)", "wx.Gauge(panel)", "b = wx.Slider(panel)"), ("wx.Button(panel)", "row.Add(wx.StaticText(panel, label='B'))", "row.Add(wx.TextCtrl(panel))"),
		("wx.Button(other)", "b = wx.TextCtrl(panel)"), ("wx.Button(panel)", "self.label('B')", "b = wx.TextCtrl(panel)", "", "\tdef label(self, text):", "\t\twx.StaticText(self.panel, label=text)"),
		("wx.Button(panel)", "Label(panel, 'B')", "b = wx.TextCtrl(panel)"), ("wx.Button(panel)", "for text in names:", "\twx.StaticText(panel, label=text)", "\twx.TextCtrl(panel)"),
		("wx.Button(panel)", "if self.old:", "\twx.StaticText(panel, label='B')", "b = wx.TextCtrl(panel)"), ("wx.Button(panel)", "b = wx.TextCtrl(panel)", "b.MoveAfterInTabOrder(label)"),
		("wx.Button(panel)", "b = wx.SpinCtrl(panel)"), ("wx.Button(panel)", "b = wx.SearchCtrl(panel)"), ("sHelper = guiHelper.BoxSizerHelper(panel)", "wx.Button(panel)", "b = wx.TextCtrl(panel)")):
		assert made(*right) == [], (right, made(*right))
	assert [item.line for item in made("if self.old:", "\twx.Button(panel)", "\twx.TextCtrl(panel)")] == [10]


def byItself():
	"""A label put before a field by plain code: shown in a plain row, of no size elsewhere, named after what the code calls the field."""
	start = "import wx\n\nclass W(wx.Frame):\n\tdef __init__(self):\n\t\tpanel = wx.Panel(self)\n\t\twx.StaticText(panel, label='A')\n\t\twx.Button(panel)\n"
	half = A.labelled(HALF)
	assert "\t\tself.result_text_label = wx.StaticText(panel, label=\"Result\", size=(0, 0))\n\t\tself.result_text = wx.TextCtrl(" in half and [item.kind for item in look(main__py=half)] == ["unheard", "unheard"], half
	row = start + "\t\tself.userNames = wx.ListBox(panel, choices=[\n\t\t\t'a'])\n\t\trow = wx.BoxSizer(wx.HORIZONTAL)\n\t\trow.Add(self.userNames, 1, wx.EXPAND)\n"
	made = A.labelled(row)
	assert "label=\"User names\")\n\t\tself.userNames = " in made and "\t\trow.Add(self.userNames_label, 0, wx.LEFT | wx.TOP, 5)\n\t\trow.Add(self.userNames, 1" in made, made
	assert "size=(0, 0)" in A.labelled(row.replace("wx.BoxSizer(wx.HORIZONTAL)", "wx.GridSizer(2)")) and "GridSizer" in A.labelled(row.replace("wx.BoxSizer(wx.HORIZONTAL)", "wx.GridSizer(2)"))
	for name, kind, label in (("self.tc2", "TextCtrl(panel)", "Text"), ("self.output_text", "TextCtrl(panel, style=wx.TE_READONLY)", "Output"), ("box", "TextCtrl(panel, style=wx.TE_READONLY)", "Result"), ("self.lst", "ListCtrl(panel)", "List"), ("self.difficulty_choice", "Choice(panel)", "Difficulty")):
		assert f"label=\"{label}\"" in A.labelled(f"{start}\t\t{name} = wx.{kind}\n"), (name, A.labelled(f"{start}\t\t{name} = wx.{kind}\n"))
	# Not certain how, or nothing to do: the file stays as it is.
	for source in (start, start + "\t\trow.Add(wx.TextCtrl(panel))\n", start + "\t\ta = 1; b = wx.TextCtrl(panel)\n", start + "\t\ta = b = wx.TextCtrl(panel)\n", "x = = 1\n"):
		assert A.labelled(source) is None, source
	assert A.labelled(HALF, {"something else"}) is None
	# In the project's file, with its own line ends; what was there before the task and is not told of stays.
	path = os.path.join(folder, "main.py")
	two = (start + "\t\ta_box = wx.TextCtrl(panel)\n\t\tnew_box = wx.TextCtrl(panel)\n").replace("\n", "\r\n")
	look(main__py="")
	with open(path, "w", encoding="utf-8", newline="") as f:
		f.write(two)
	found = A.problems(folder)
	done = A.correct(folder, found[1:])
	with open(path, encoding="utf-8", newline="") as f:
		text = f.read()
	assert done == found[1:] and len(A.problems(folder)) == 1 and text.replace("\r\n", "").count("\n") == 0 and text.count("_label") == 1, text
	assert A.report([], [], [], "Garden", own=done) == "VisionClaw found this in a screen reader's way and corrected it itself: a field has no name in main.py."


def seenRunning():
	"""What NVDA counted when a program ran is known to the next task: the words the user was given for it lead to something, in every language."""
	noticed = A.seen([2, 9], "App.java")
	assert noticed.file == "App.java" and "2 of the controls in its window had no name" in A.task([noticed]) and A.seen([0, 5], "App.java") is None and A.seen(None, "") is None and A.seen([1, 5], "") is None
	assert "told a screen reader nothing" in A.seen([0, 0], "App.java").text
	said = A.report([noticed], [], [], "Garden")
	assert said == "When it ran last, 2 controls in its window had no name, and Goose was asked to correct that. Run it again: VisionClaw then says whether it is still so.", said
	both = A.report([noticed] + look(main__py=HALF), [], [], "Garden")
	assert "Goose corrected it: a field has no name in main.py; what a button does" in both and "When it ran last" in both and "had no name in App.java" not in both, both


def unheard():
	"""What a button does is heard: found where it certainly is not, and every way that is heard is left alone."""
	found = look(main__py=SILENT)
	assert [(item.kind, item.line) for item in found] == [("unheard", 15)] and "only self.score_label changes in on_roll" in found[0].text and "SetFocus" in found[0].text and "shown but never spoken" in found[0].plain, found
	refresh = "\t\tself.score_label.Refresh()\n"
	field = SILENT.replace("self.score_label = wx.StaticText(panel, label=\"Current Score: 0\")", "label = wx.StaticText(panel, label=\"Score\")\n\t\tself.score_label = wx.TextCtrl(panel, style=wx.TE_READONLY)").replace(".SetLabel(", ".SetValue(")
	assert kinds(main__py=field) == ["unheard"] and kinds(main__py=field.replace(refresh, "\t\tself.score_label.SetFocus()\n")) == []  # half corrected, corrected
	helper = SILENT.replace(refresh, "") .replace("self.score_label.SetLabel(f\"Current Score: {self.score}\")", "self.show()\n\n\tdef show(self):\n\t\tself.score_label.SetLabel(str(self.score))")
	assert kinds(main__py=helper) == ["unheard"] and kinds(main__py=helper + "\t\twx.MessageBox(str(self.score))\n") == []
	for line in ("wx.MessageBox(str(self.score))", "self.result.SetFocus()", "self.roll_button.SetLabel('Roll again, 4')", "self.sound.Play()", "speech.speak('4')", "say('4')", "self._say('4')", "ui.message('4')", "announce('4')"):
		assert kinds(main__py=SILENT.replace(refresh, f"\t\t{line}\n")) == [], line
	assert kinds(main__py=SILENT, voice__py="import accessible_output2\n") == [] and kinds(main__py=SILENT.replace("EVT_BUTTON", "EVT_TIMER")) == []
	assert kinds(main__py=SILENT.replace("self.score_label.SetLabel(f\"Current Score: {self.score}\")", "self.SetStatusText('4')")) == ["unheard"]
	clear = SILENT.replace("self.score_label.SetLabel(f\"Current Score: {self.score}\")", "self.name.SetValue('')").replace(refresh, "")
	assert kinds(main__py=clear) == []
	halfHeard()
	# Java, C#, PowerShell, Android: the same, by name.
	java = "JLabel score = new JLabel(\"0\");\nbutton.addActionListener(e -> { points += 1; %s });\n"
	assert kinds(A__java=java % "score.setText(\"Score: \" + points);") == ["unheard"] and kinds(A__java=java % "roll();" + "void roll() { score.setText(text()); }") == ["unheard"]
	for right in ("score.setText(\"Rolled\");", "score.setText(\"\" + points); JOptionPane.showMessageDialog(this, points);", "field.setText(\"\" + points);", "score.setText(\"\" + points); field.requestFocusInWindow();"):
		assert kinds(A__java=java % right) == [], right
	sharp = "Label score = new Label();\nvoid Roll(object sender, EventArgs e) { points++; %s }\n"
	assert kinds(P__cs=sharp % "score.Text = $\"Score {points}\";") == ["unheard"] and look(P__cs=sharp % "score.Text = \"Score \" + points;")[0].line == 2
	assert kinds(P__cs="var score = new Label();\nroll.Click += (s, e) => { score.Text = points.ToString(); };") == ["unheard"]
	for right in ("score.Text = \"Rolled\";", "score.Text = points.ToString(); MessageBox.Show(score.Text);", "result.Text = points.ToString(); result.Focus();", "if (score.Text == name) return;"):
		assert kinds(P__cs="Label Make(string text) { var label = new Label(); label.Text = text; return label; }\n" + sharp % right) == [], right
	shell = "$score = New-Object System.Windows.Forms.Label\n$roll.Add_Click({ $n = Get-Random -Min 1 -Max 7; %s })\n"
	assert kinds(p__ps1=shell % "$score.Text = \"Score $n\"") == ["unheard"] and kinds(p__ps1=shell % "$score.Text = 'Rolled'") == [] and kinds(p__ps1=shell % "$score.Text = \"$n\"; $field.Focus()") == []
	droid = "import android.widget.TextView;\nTextView score = new TextView(this);\nroll.setOnClickListener(v -> { score.setText(\"Score \" + n); });\n"
	assert kinds(M__java=droid) == ["unheard"] and kinds(M__java=droid + "score.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);") == []
	assert kinds(M__java=droid, main__xml="<TextView xmlns:android=\"http://schemas.android.com/apk/res/android\" android:accessibilityLiveRegion=\"polite\"/>") == []
	# A web page and its script, also in a file of its own.
	page = PAGE.format("<button id='roll'>Roll</button><p id='score'%s>0</p><script>document.getElementById('roll').addEventListener('click', () => { %s });</script>")
	assert kinds(index__html=page % ("", "document.getElementById('score').textContent = 'Score ' + n;")) == ["unheard"] and kinds(index__html=page % ("", "const s = document.querySelector('#score'); s.innerText = `You rolled ${n}`;")) == ["unheard"]
	for at, right in ((" role='status'", "document.getElementById('score').textContent = 'Score ' + n;"), (" aria-live=polite", "document.getElementById('score').textContent = n;"), ("", "document.getElementById('score').textContent = 'Rolled';"),
			("", "document.getElementById('score').textContent = n; document.getElementById('score').focus();"), ("", "item.textContent = n; list.append(item);"), ("", "alert(n);")):
		assert kinds(index__html=page % (at, right)) == [], (at, right)
	assert kinds(index__html=PAGE.format("<button id='roll'>Roll</button><p id='score'>0</p><script src='a.js'></script>"), a__js="roll.addEventListener('click', () => { document.getElementById('score').textContent = n; });") == ["unheard"]
	assert kinds(index__html=PAGE.format("<button id='roll'>Roll</button><p id='score' role='status'>0</p><script src='a.js'></script>"), a__js="roll.addEventListener('click', () => { document.getElementById('score').textContent = n; });") == []
	for ident, word in ((L.CSHARP, "MessageBox.Show"), (L.SHELL, "read-only TextBox"), (L.JAVA, "requestFocusInWindow"), (L.C, "read-only EDIT")):
		assert "must be heard" in A.says(ident) and word in A.says(ident), ident
	assert "read-only wx.TextCtrl" in A.says(L.PYTHON, wx=True) and "must be heard" not in A.says(L.WEB)


def goesBack():
	before = look(app__py="print(1)\n", old__html=PAGE.format("<img src='a.png'>"))
	after = look(app__py="import tkinter\n", old__html="\n\n" + PAGE.format("<img src='a.png'>"))
	new = A.more(after, before)
	assert [item.kind for item in new] == ["toolkit"], new  # the old one moved two lines and is still the old one
	assert A.more(look(old__html=PAGE.format("<img src='a.png'><img src='a.png'>")), before)[0].kind == "alt"
	asked = A.task(new)
	assert "app.py, line 1: Tkinter draws its controls itself" in asked and "keep everything else" in asked
	# What the user named themself stays, and they are told.
	assert A.wanted(new, "write a dice game with tkinter") == [] and A.wanted(new, "write a dice game") == new
	assert A.asks("make my Garden project accessible") and A.asks("the buttons are unlabelled") and A.asks("fix it for NVDA") and not A.asks("write a dice game")
	said = A.report(new, new, [], "Garden")
	assert "still there: its window is drawn in a way that tells a screen reader nothing in app.py" in said and "ask Goose to make my Garden project accessible" in said, said
	assert A.report(new, [], [], "Garden").endswith("Goose corrected it: its window is drawn in a way that tells a screen reader nothing in app.py.")
	assert "left as it was: a picture has no description in old.html." in A.report([], [], before, "Garden")
	assert "no proof" in A.report([], [], [], "Garden") and A.report([], [], [], "Garden", looked=False) == ""
	# The words the user is told to say reach Goose, and count as a wish for accessibility.
	goose.setState(True, projects=("Garden",))
	wish = goose.wish("ask Goose to make my Garden project accessible")
	assert wish and wish["job"] == goose.TASK and wish["project"] == "Garden" and A.asks(wish["what"]), wish
	goose.setState(False)
	for text in (said, A.report(new, [], before, "Garden"), A.windowText(3, 9, "Garden"), A.windowText(0, 0, "Garden")):
		for code in ("tkinter", "Tkinter", "alt attribute", "wx.", "aria", "onclick"):
			assert code not in text, (code, text)  # the user is never told of code
	assert A.windowText(0, 5, "Garden") == "" and A.windowText(1, 5, "").startswith("1 control in it has no name for NVDA.")
	look(app__py="import wx\n")
	assert A.shows(folder)
	look(app__py="print(1)\n")
	assert not A.shows(folder)


try:
	told()
	speech()
	addons()
	output()
	pages()
	programs()
	unlabelled()
	byItself()
	seenRunning()
	unheard()
	allHeard()
	goesBack()
finally:
	shutil.rmtree(folder, ignore_errors=True)
print("OK")
