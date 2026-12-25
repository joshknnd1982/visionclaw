# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The tests VisionClaw does of a program, as plain logic (claw/proving.py), and prover.py with small real programs that ask in text, a project's own tests, and one window worked by the driver where nobody sees it.
Whole requests are in tests/test_goose_tested.py; more programs, in more languages, in tests/live_proving.py."""
import os
import shutil
import sys
import tempfile

import harness  # noqa: F401
from visionClaw import prover
from visionClaw.claw import languages, proving

# As the driver read a window of wxPython on 2026-12-24.
WALKING = [
	{"kind": "Pane", "name": ""}, {"kind": "Window", "name": "Walking"}, {"kind": "Pane", "name": "panel"}, {"kind": "Text", "name": "Number of steps:"}, {"kind": "Edit", "name": "Number of steps:", "value": ""},
	{"kind": "Text", "name": "Unit:"}, {"kind": "ComboBox", "name": "Unit:"}, {"kind": "List", "name": "Unit:"}, {"kind": "ListItem", "name": "Kilometers", "chosen": True}, {"kind": "ListItem", "name": "Miles", "chosen": False},
	{"kind": "Button", "name": "Drop Down Button"}, {"kind": "CheckBox", "name": "Round it", "checked": False}, {"kind": "Button", "name": "&Convert"}, {"kind": "Button", "name": "Save..."}, {"kind": "Button", "name": "Pause", "off": True},
	{"kind": "Text", "name": "Result:"}, {"kind": "Edit", "name": "Result:", "value": "", "fixed": True}, {"kind": "Edit", "name": "Password:", "secret": True}]


def window():
	there = proving.window(WALKING)
	assert [(field.kind, field.label, field.options, field.value) for field in there.fields] == [
		("Edit", "Number of steps", (), ""), ("ComboBox", "Unit", ("Kilometers", "Miles"), "Kilometers"), ("CheckBox", "Round it", (), "off")], [(field.label, field.options) for field in there.fields]
	assert [button.label for button in there.buttons] == ["Convert"], "a button that saves, one that is not available and the parts of a list are left out"
	twice = proving.window([{"kind": "Edit", "name": "Name"}, {"kind": "Edit", "name": "Name"}, {"kind": "Button", "name": "Go"}])
	assert [field.label for field in twice.fields] == ["Name", "Name (2)"] and twice.fields[1].step("x")["nth"] == 1 and not proving.window([{"kind": "Text", "name": "Hi"}])
	# What people do wrong: five ways for the one button; letters are not typed where only numbers go.
	tries = proving.tries(there)
	assert [item["said_as"] for item in tries] == [said for _value, said in proving.WRONG] and all(item["steps"][-1]["do"] == proving.PRESS and len(item["steps"]) == 2 for item in tries)
	number = proving.window([{"kind": "Spinner", "name": "Percent", "number": 0}, {"kind": "Button", "name": "Go"}])
	assert [item["said_as"] for item in proving.tries(number)] == ["nothing typed", "0 typed", "-5 typed", "a very large number typed"] and number.fields[0].value == "0"
	assert len(proving.tries(proving.window([{"kind": "Button", "name": "Roll"}]))) == 1


def steps():
	"""Every check begins with the fields as they were; what does not fit in one start is left for the next."""
	there = proving.window(WALKING)
	unit, convert = there.fields[1], there.buttons[0]
	checks = [{"steps": [there.fields[0].step("10"), unit.step("Miles"), convert.step()]}, {"steps": [there.fields[0].step("5"), convert.step()]}]
	flat, ends = proving.plan(checks, there)
	assert ends == [3, 6] and flat[3] == unit.step("Kilometers") and [step.get("value") for step in flat] == ["10", "Miles", None, "Kilometers", "5", None], flat
	assert proving.plan(checks, there, most=4)[1] == [3] and len(proving.plan([checks[0]] * 30, there)[1]) == 16


def look(result="", errors=0, problem="", more=()):
	return {"problem": problem, "errors": errors, "things": [dict(thing, value=result) if thing["name"] == "Result:" and thing["kind"] == "Edit" else thing for thing in WALKING] + list(more)}


def came():
	there = proving.window(WALKING)
	checks = [{"steps": [there.fields[0].step(value), there.buttons[0].step()], "shows": shows, "by": proving.MODEL} for value, shows in (("10000", "7.5"), ("abc", "a number"), ("4", "0.003"))]
	trace = "Traceback (most recent call last):\r\n  File \"C:\\t\\vc_quiet.py\", line 15, in <module>\r\n  File \"C:\\work\\walking.py\", line 32, in convert\r\n    steps = int(x)\r\nValueError: invalid literal for int() with base 10: 'abc'\r\n"
	warned = "..\\..\\src\\msw\\window.cpp(557): 'SetFocus' failed with error 0x00000057 (The parameter is incorrect.).\r\n"
	report = {"looks": [look(), look(), look("7.50 kilometers", len(warned)), look("7.50 kilometers", len(warned)), look("7.50 kilometers", len(warned + trace)), look("7.50 kilometers", len(warned + trace))], "errors": warned + trace, "ended": 1}
	flat, ends = proving.plan(checks, there)
	found = proving.results(report, checks, ends)
	assert found[0].right and found[0].came == ["7.50 kilometers"] and not found[0].fault, vars
	assert not found[1].right and found[1].fault == "ValueError: invalid literal for int() with base 10: 'abc' (walking.py, line 32)", found[1].fault
	assert not found[2].right and found[2].fault == "it was over and Windows gave the number 1", "the program was gone before the last one was done"
	assert proving.wrong(found[1]) == "With abc typed into Number of steps, then Convert pressed: the program stops with an error, ValueError: invalid literal for int() with base 10: 'abc' (walking.py, line 32).", proving.wrong(found[1])
	# What was not got to at all is no fault of its own.
	short = proving.results({"looks": report["looks"][:2], "errors": "", "ended": 3221225477}, checks, ends)
	assert short[0].fault.endswith("3221225477") and not short[1].reached and not short[2].reached
	# .NET's own box about an error, and a box that only tells something.
	net = {"kind": "Text", "name": "Unhandled exception has occurred in your application. If you click Continue, the application will ignore this error.\r\n\r\nInput string was not in a correct format."}
	found = proving.results({"looks": [look(), look(), look("", 0, "", [net])], "errors": ""}, checks[:1], [2])
	assert found[0].fault == "Input string was not in a correct format", found[0].fault
	found = proving.results({"looks": [look(), look(), look("", 0, "", [{"kind": "Window", "name": "About"}, {"kind": "Text", "name": "You walked 7.5 km."}])], "errors": ""}, checks[:1], [2])
	assert found[0].right and "You walked 7.5 km." in found[0].came


def compared():
	for shows, said, wanted in (
			("7.5", ["7.50 kilometers"], True), ("0.81", ["0.8077"], True), ("7.5 km", ["7.50 kilometers"], True), ("7.5", ["75.00"], False), ("5", ["15"], False), ("5", ["5.0"], True), ("1250", ["1,250.00 dollars"], True), ("-3", ["It is -3 degrees"], True),
			("3", ["-3"], False), ("1 to 6", ["You rolled 4."], True), ("1 to 6", ["You rolled 7."], False), ("too young", ["You are TOO young!"], True), ("yes", ["yesterday"], False), ("Monday", ["Monday, 3 March"], True), ("8", [], False),
			("2 and 3", ["3 then 2"], True), ("0.33", ["0.3333333"], True), ("100", ["100%"], True)):
		assert proving.fits(shows, said) is wanted, (shows, said)
	for text, typed, wanted in (
			("Traceback (most recent call last):\n  File \"a.py\", line 2, in <module>\nEOFError: EOF when reading a line\n", True, ""), ("thread 'main' panicked at src/main.rs:4:10:\ncalled Unwrap", False, "src/main.rs:4:10: called Unwrap"),
			("panic: runtime error: index out of range", False, "runtime error: index out of range"), ("error: Uncaught ReferenceError: x is not defined (line 9)\n", False, "Uncaught ReferenceError: x is not defined (line 9)"),
			("Exception in thread \"main\" java.util.NoSuchElementException: No line found", True, ""), ("DeprecationWarning: this is old", False, ""), ("Type a number, such as 12. An error would stop it.", False, "")):
		assert proving.fault(text, typed) == wanted, (text, proving.fault(text, typed))


def asked():
	"""The form's answers are only what the window has; what the model gives that is not there, or says nothing, is left out."""
	there = proving.window(WALKING)
	system, user, schema, _room = proving.form(there, "say how far I walk", "source", "steps times 0.75")
	item = schema["properties"]["tests"]["items"]["properties"]
	assert item["press"]["enum"] == ["Convert"] and item["fields"]["items"]["properties"]["field"]["enum"] == ["Number of steps", "Unit", "Round it"] and "one of Kilometers, Miles" in user and "steps times 0.75" in user
	answer = {"tests": [
		{"fields": [{"field": "Number of steps", "value": "10000"}, {"field": "Unit", "value": "miles"}, {"field": "Round it", "value": "yes"}], "press": "Convert", "shows": "\"5\""},
		{"fields": [{"field": "Unit", "value": "Leagues"}], "press": "Convert", "shows": "1"}, {"fields": [], "press": "Explode", "shows": "1"}, {"fields": [], "press": "Convert", "shows": " "}, {"fields": [], "press": "Convert", "shows": "2"}]}
	found = proving.checks(answer, there)
	assert [item["shows"] for item in found] == ["5", "1"] and [step.get("value") for step in found[0]["steps"]] == ["10000", "miles", "on", None] and len(found[1]["steps"]) == 1, found
	assert proving.asDone(found[0]) == "10000 typed into Number of steps, miles chosen in Unit, on for Round it, then Convert pressed", proving.asDone(found[0])
	assert proving.checks({"tests": [{"types": ["2", "3"], "shows": "5"}]}, None) == [{"types": ["2", "3"], "shows": "5", "by": proving.MODEL}]
	assert proving.form(None, "add", "")[0] == proving.CONSOLE and proving.checks(None, there) == []


def told():
	good = proving.Result({"types": ["2", "3"], "shows": "5", "by": proving.MODEL}, ["Together: 5.0"])
	bad = proving.Result({"types": ["9"], "shows": "10", "by": proving.MODEL}, ["11"])
	outcome = proving.Outcome()
	outcome.started, outcome.tried, outcome.kinds, outcome.right, outcome.wrong = True, 5, ["nothing typed", "letters typed"], [good], [bad]
	text = outcome.text("Adding")
	assert "5 tries went through without an error, also with nothing typed and letters typed" in text and "1 of 2 examples came out right, such as: Typed: 2, then 3, and it says \"Together: 5.0\"" in text, text
	assert "One thing is still not right. Typed: 9: it says \"11\", and it must say 10. To have that corrected, say: correct what the test found in my Adding program." in text, text
	assert "change nothing else" in proving.task([bad]) and "never stops with an error" not in proving.task([bad]) and "never stops with an error" in proving.task([proving.Result(bad.check, [], "ValueError: x")])
	outcome = proving.Outcome()
	outcome.why = "it makes sounds of its own, which you would hear in the middle of your work"
	assert outcome.text("Adding") == "VisionClaw did not test what this program does: it makes sounds of its own, which you would hear in the middle of your work. So try it yourself."


def left():
	"""What could do something for real, be heard, or be worked by nobody is not tried."""
	for text, quiet, start in (
			("import os\nos.remove('a')", True, "it can reach"), ("Process.Start(\"x\")", False, "it can reach"), ("fetch = require('child_process')", False, "it can reach"), ("Console.Beep();", False, "it makes sounds"), ("winsound.Beep(1, 2)", True, ""),
			("import tkinter", True, "its window tells"), ("print(1)", True, ""), ("items.remove(item)", True, ""), ("open('scores.txt', 'w')", True, ""),
			# Words that are no module and a list's own remove stopped the test for nothing, and two ways to delete got through (2026-12-24).
			('items.remove("milk")', True, ""), ('print("You have 3 requests, and the socket is on the wall.")', True, ""), ("import wx, os\nimport json  # no requests", True, ""), ("from shutil import copy, rmtree\nrmtree(a)", True, "it can reach"),
			("def tidy():\n\tfrom os import remove", True, "it can reach"), ("import os, subprocess", True, "it can reach"), ("from urllib.request import urlopen", True, "it can reach"), ("pathlib.Path(a).unlink()", True, "it can reach"),
			("remove(\"a.txt\");", False, "it can reach"), ("list.Remove(\"a\");", False, ""), ("system(\"cls\");", False, "it can reach"), ("path = 'C:\\\\Users\\\\me\\\\a.txt'", True, "it names a folder"), ("Environment.GetFolderPath(x)", False, "it names a folder"),
			("os.path.join(os.path.expanduser('~'), 'Documents')", True, "")):
		assert proving.notTried(text, quiet).startswith(start) and bool(proving.notTried(text, quiet)) == bool(start), (text, proving.notTried(text, quiet))
	for name, wanted in ((["test_a.py"], "python"), (["src/a_test.go"], "go"), (["a.test.js"], "node"), (["tests/one.rs"], "rust"), (["main.py", "contest.py"], "")):
		assert proving.ownTests(name) == wanted, name
	for text, wanted in (
			("..\nRan 2 tests in 0.001s\n\nOK", (2, 0)), ("Ran 5 tests in 0.1s\n\nFAILED (failures=1, errors=2)", (5, 3)), ("# tests 3\n# suites 0\n# pass 2\n# fail 1\n", (3, 1)), ("test result: ok. 3 passed; 0 failed; 0 ignored\ntest result: FAILED. 1 passed; 1 failed;", (5, 1)),
			("--- PASS: TestA (0.00s)\n--- FAIL: TestB (0.00s)\nFAIL", (2, 1)), ("no such thing", None)):
		assert proving.ownRead(text) == wanted, (text, proving.ownRead(text))
	for text, wanted in (("test my walking program", ("test", "my walking program")), ("Check whether my dice game still works.", ("test", "my dice game")), ("correct what the test found", ("fix", "")), ("fix the bugs the tests found in my dice game", ("fix", "my dice game")), ("tell me a story", None)):
		assert proving.wish(text) == wanted, (text, proving.wish(text))


def real():
	"""Programs that ask in text, a project's own tests, and one window, really run."""
	base = tempfile.mkdtemp(prefix="visionclaw-test-proving-")
	csc = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
	try:
		def project(name, **files):
			folder = os.path.join(base, name)
			os.makedirs(folder)
			for file, text in files.items():
				with open(os.path.join(folder, file.replace("_dot_", ".")), "w", encoding="utf-8") as f:
					f.write(text)
			return folder
		look_ = lambda name: sys.executable if name in ("python", "py") else None  # noqa: E731
		work = os.path.join(base, "work")
		with prover.Prover(look_, lambda: work, lambda version: csc if os.path.isfile(csc) else "") as made:
			folder = project("adding", adding_dot_py="import winsound\nwinsound.Beep(400, 5000)\nprint('Sum:', int(input('One: ')) + int(input('Two: ')))\nopen('kept.txt', 'w').write('x')\n")
			stage = made.stage(folder, languages.PYTHON, "adding")
			assert stage.text and stage.comes() == ""
			good, bad = stage.run([{"types": ["2", "3"], "shows": "5"}, {"types": ["a", "b"], "shows": ""}])
			assert good.right and "Sum: 5" in good.came[-1] and bad.fault.startswith("ValueError") and "adding.py, line 3" in bad.fault, (good.came, bad.fault)
			assert os.listdir(folder) == ["adding.py"], "only the copy was run"
			# What it keeps in the user's own folders lands in a made-up home, never in the real one.
			folder = project("home", keeps_dot_py="import os\nplace = os.path.join(os.path.expanduser('~'), 'Documents', 'vc-test-kept.txt')\nopen(place, 'w').write(input('Word: '))\nprint(open(place).read().upper(), os.environ['APPDATA'])\n")
			stage = made.stage(folder, languages.PYTHON, "home")
			one = stage.run([{"types": ["milk"], "shows": "MILK"}])[0]
			assert one.right and work in " ".join(one.came) and not os.path.exists(os.path.join(os.path.expanduser("~"), "Documents", "vc-test-kept.txt")), (one.came, one.fault)
			folder = project("own", adding_dot_py="def add(a, b):\n\treturn a - b\n", test_adding_dot_py="import unittest\nimport adding\n\n\nclass T(unittest.TestCase):\n\tdef test_one(self):\n\t\tself.assertEqual(adding.add(1, 1), 2)\n\n\tdef test_none(self):\n\t\tself.assertEqual(adding.add(0, 0), 0)\n")
			count, said = made.own(folder, languages.PYTHON)
			assert count == (2, 1) and "AssertionError: 0 != 2" in said and base not in said, (count, said)
			for text, why in (("import tkinter\n", "its window tells"), ("import subprocess\n", "it can reach")):
				folder = project("no" + str(len(text)), a_dot_py=text)
				try:
					made.stage(folder, languages.PYTHON, "a")
					raise AssertionError("it was to be left alone")
				except prover.NotTried as e:
					assert str(e).startswith(why), e
			try:
				made.stage(folder, languages.ANDROID, "a")
				raise AssertionError("a phone's app runs on the phone")
			except prover.NotTried:
				pass
			if os.path.isfile(csc):
				# The driver, with a window of .NET: compiled by what every Windows has, started on a desktop of its own, filled in, pressed and read.
				folder = project("window", W_dot_cs=(
					"using System; using System.Windows.Forms;\nclass W : Form { static void Main() { var w = new W { Text = \"Twice\" }; var a = new TextBox { Top = 20, AccessibleName = \"Number\" }; var r = new TextBox { Top = 60, ReadOnly = true, AccessibleName = \"Told\" };"
					" var b = new Button { Top = 90, Text = \"&Double\" }; b.Click += (s, e) => r.Text = \"Twice is \" + 2 * int.Parse(a.Text); w.Controls.AddRange(new Control[] { a, r, b }); Application.Run(w); } }"))
				from visionClaw import psrun
				finished = os.path.join(folder, "dist", "window.exe")
				os.makedirs(os.path.dirname(finished))
				done = psrun.native(csc, ["/nologo", "/target:winexe", "/out:" + finished, "/r:System.Windows.Forms.dll", os.path.join(folder, "W.cs")], timeout=60)
				assert os.path.isfile(finished), done.out
				stage = made.stage(folder, languages.CSHARP, "window", finished)
				assert not stage.text and stage.comes() == "" and [field.label for field in stage.there.fields] == ["Number"] and [button.label for button in stage.there.buttons] == ["Double"], [field.label for field in stage.there.fields]
				number, double = stage.there.fields[0], stage.there.buttons[0]
				good, bad = stage.run([{"steps": [number.step("21"), double.step()], "shows": "42", "by": proving.MODEL}, {"steps": [number.step("abc"), double.step()], "said_as": "letters typed", "shows": ""}])
				assert good.right and good.came == ["Twice is 42"] and "correct format" in bad.fault, (good.came, bad.fault)
		assert os.listdir(work) == [], "nothing is left behind"
		os.makedirs(os.path.join(work, prover.PREFIX + "old"))
		prover.clean(work)
		assert os.listdir(work) == []
	finally:
		shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
	for part in (window, steps, came, compared, asked, told, left, real):
		if not sys.argv[1:] or part.__name__ in sys.argv[1:]:
			part()
			print(f"{part.__name__}: OK")
	print("OK")
