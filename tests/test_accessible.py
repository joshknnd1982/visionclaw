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
from visionClaw.claw import accessible as A, goose, languages as L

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


def programs():
	assert kinds(app__py="import tkinter as tk\nfrom tkinter import ttk\n") == ["toolkit"] and kinds(app__py="from turtle import *\n") == ["toolkit"]
	assert kinds(app__py="# import tkinter\nprint('tkinter')\n") == [] and kinds(app__py="def broken(:\n") == []
	# A game that speaks is played by ear.
	assert kinds(game__py="import pygame\n") == ["toolkit"] and kinds(game__py="import pygame\nimport speech\n", speech__py="import pyttsx3\n") == []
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
	found = look(main__py=HALF)
	assert [(item.kind, item.line) for item in found] == [("unheard", 19), ("unheard", 26)], found
	assert "self.score_label changes in on_roll" in found[0].text and "give it to self.result_text in a single SetValue" in found[0].text, found[0].text
	assert "on_reset" in found[1].text and "while that is empty" in found[1].text, found[1].text
	assert A.report(found, [], [], "Dice").count("never spoken, 2 times in main.py") == 1
	roll, reset = 'f"You rolled a {roll}!"', 'self.result_text.SetValue("")'
	right = HALF.replace(reset, 'self.result_text.SetValue("Current Score: 0")')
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
	assert kinds(main__py=HALF.replace(roll, "self.told()").replace("\t\t" + reset + "\n", "")) == []
	assert kinds(main__py=HALF.replace(roll, "self.told()").replace(reset, 'self.result_text.SetValue("" if self.quiet else "Reset")')) == []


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
	pages()
	programs()
	unheard()
	goesBack()
finally:
	shutil.rmtree(folder, ignore_errors=True)
print("OK")
