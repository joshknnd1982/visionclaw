# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The programs Goose writes for the user, on Linux: the Python with windows that runs them, the libraries VisionClaw brings
for them, the finished program and its installer, and the tests that work a program where nobody sees it.

  python3 linux/tests/test_programs.py ADDON

ADDON is the add-on's folder with the linux-paths.json of the package in it. It goes online for one library.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import types
import unittest

ADDON = os.path.abspath(sys.argv.pop(1))
BASE = tempfile.mkdtemp(prefix="vc-programs-")
HOME = os.path.join(BASE, "home")
for name in [name for name in os.environ if name.startswith("XDG_") or name in ("DISPLAY", "WAYLAND_DISPLAY", "PYTHONPATH")]:
	del os.environ[name]
os.makedirs(HOME)
os.environ["HOME"] = HOME
package = types.ModuleType("visionClaw")
package.__path__ = [os.path.join(ADDON, "globalPlugins", "visionClaw")]
sys.modules["visionClaw"] = package
sys.modules.setdefault("logHandler", types.SimpleNamespace(log=None))
from visionClaw import builder, prover, psrun  # noqa: E402
from visionClaw.claw import building, debuglog, gooserun, host, languages, proving, toolpacks  # noqa: E402
from visionClaw.onlinux import finished, pyenv  # noqa: E402

LOG = []  # what VisionClaw's log would say, for a test that fails
debuglog.log = debuglog.detail = lambda area, text, *_more: LOG.append(text)
WINDOW = '''import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


class Twice(Gtk.ApplicationWindow):
	def __init__(self, app):
		super().__init__(application=app, title="Twice")
		box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
		label = Gtk.Label(label="_Number", use_underline=True)
		self.number = Gtk.Entry()
		label.set_mnemonic_widget(self.number)
		self.number.update_relation([Gtk.AccessibleRelation.LABELLED_BY], [label])
		self.many = Gtk.SpinButton.new_with_range(1, 25, 1)
		self.many.update_property([Gtk.AccessibleProperty.LABEL], ["Times"])
		self.loud = Gtk.CheckButton(label="Loud")
		button = Gtk.Button(label="_Double", use_underline=True)
		button.connect("clicked", self.double)
		leave = Gtk.Button(label="Quit")
		self.told = Gtk.Label(label="Nothing yet")
		for part in (label, self.number, self.many, self.loud, button, leave, self.told):
			box.append(part)
		self.set_child(box)

	def double(self, _button):
		said = "Twice is %d" % (2 * int(self.number.get_text()) * int(self.many.get_value()))
		self.told.set_label(said.upper() if self.loud.get_active() else said)


app = Gtk.Application(application_id="org.example.Twice")
app.connect("activate", lambda app: Twice(app).present())
app.run()
'''


def project(name, **files):
	folder = tempfile.mkdtemp(prefix=name + "-", dir=HOME)
	for file, text in files.items():
		with open(os.path.join(folder, file.replace("_dot_", ".")), "w", encoding="utf-8") as f:
			f.write(text)
	return folder


def look(name):
	return pyenv.python() if name in ("python", "python3", "py") else host.program(name) or None


class Python(unittest.TestCase):
	def test_1_itHasWindows(self):
		self.assertEqual(pyenv.own(), "")
		self.assertEqual(pyenv.python(), host.paths()["programPython"]["path"])
		done = psrun.native(pyenv.python(), ["-c", "import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Atspi', '2.0'); from gi.repository import Gtk, Atspi; print(Gtk.MAJOR_VERSION)"])
		self.assertEqual((done.exit, done.out.strip()), (0, "4"), done.err)

	def test_2_aLibraryComes(self):
		"""A library with machine code, from pip after one question; the windows stay, and it can be removed again."""
		answers, asked, said = [1, 0], [], []
		plugin = types.SimpleNamespace(dataDir=os.path.join(HOME, "data"), clawAsk=lambda question, choices: asked.append(question) or answers.pop(0), board=None)
		plugin.tools = toolpacks.Tools(os.path.join(HOME, "tools"), run=psrun.native)
		shelf = pyenv.Libraries(plugin)
		python = pyenv.python()
		self.assertEqual(shelf.lacks(python, ["json", "gi"]), [])
		self.assertEqual(shelf.lacks(python, ["numpy"]), ["numpy"])
		self.assertIn("numpy", shelf.need(python, ["numpy"], say=said.append))  # a no
		self.assertEqual(shelf.lacks(pyenv.python(), ["numpy"]), ["numpy"])
		shelf.newTask()
		self.assertEqual(shelf.need(python, ["numpy"], say=said.append), "", said)
		print(asked[-1], *said, sep="\n", flush=True)
		self.assertTrue(pyenv.own().startswith(host.dataDir()))
		self.assertEqual(pyenv.python(), pyenv.own())
		done = psrun.native(pyenv.python(), ["-c", "import gi, numpy; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk; print(numpy.arange(4).sum())"])
		self.assertEqual((done.exit, done.out.strip()), (0, "6"), done.err)
		self.assertEqual(shelf.lacks(python, ["numpy"]), [], "the package's Python means the one with the libraries now")


class Finished(unittest.TestCase):
	def build(self, folder, name, ident):
		text = building.linuxStart(folder, ident, name)
		self.assertTrue(text)
		with open(os.path.join(folder, building.START), "w", encoding="utf-8") as f:
			f.write(text)
		tongues = types.SimpleNamespace(look=look, compiler=lambda: None)
		return builder.Builder(tongues, lambda question: self.fail(question), lambda: os.path.join(BASE, "work"))

	def test_python(self):
		folder = project("greeting", main_dot_py="import sys\nprint('Hello', *sys.argv[1:])\n")
		made = self.build(folder, "My greeting", languages.PYTHON)
		path, whole, why, own = made.build(languages.PYTHON, "My greeting", folder)
		self.assertEqual((path, whole, why, own), (os.path.join(folder, building.START), "", "", False))
		self.assertEqual(subprocess.run(["sh", path, "you"], capture_output=True, text=True).stdout, "Hello you\n")
		self.assertEqual(subprocess.run(["sh", path, "--build"], capture_output=True, text=True).stdout, "")
		self.assertEqual(gooserun.find(folder)[0].name, "main.py")
		# Installed, started from the menu's entry, and removed; each only after a yes.
		setup, why = made.installer("My greeting", folder, path)
		self.assertEqual((setup, why), (os.path.join(folder, finished.INSTALL), ""))
		place, entry = os.path.join(HOME, ".local/share/visionclaw-programs/My greeting"), os.path.join(HOME, ".local/share/applications/visionclaw-My greeting.desktop")

		def run(answer, *given, script=setup):
			return subprocess.run(["sh", script, *given], input=answer, capture_output=True, text=True).stdout
		self.assertIn("Nothing was changed.", run("\n"))
		self.assertFalse(os.path.exists(place) or os.path.exists(entry))
		self.assertIn("My greeting is installed.", run("y\n"))
		with open(entry, encoding="utf-8") as f:
			said = dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line)
		self.assertEqual((said["Name"], said["Terminal"]), ("My greeting", "true"))
		self.assertEqual(subprocess.run(["sh", "-c", said["Exec"]], capture_output=True, text=True, cwd=said["Path"]).stdout, "Hello\n")
		self.assertIn("Nothing was changed.", run("n\n", "--remove", script=os.path.join(place, finished.INSTALL)))
		self.assertTrue(os.path.exists(entry))
		self.assertIn("My greeting was removed.", run("y\n", "--remove", script=os.path.join(place, finished.INSTALL)))
		self.assertFalse(os.path.exists(place) or os.path.exists(entry))
		self.assertTrue(os.path.isfile(path), "the project itself stays")

	def test_aNameThatIsNoCommand(self):
		name = "It's $(touch bad) `x`; \"q\""
		folder = project("odd", main_dot_py="print(1)\n")
		setup, _why = self.build(folder, name, languages.PYTHON).installer(name, folder, "")
		done = subprocess.run(["sh", setup], input="y\n", capture_output=True, text=True)
		self.assertIn(f"{name} is installed.", done.stdout, done.stderr)
		self.assertFalse(os.path.exists(os.path.join(folder, "bad")))

	def test_c(self):
		if not host.program("cc"):
			self.skipTest("no C compiler here")
		folder = project("sum", main_dot_c='#include <stdio.h>\nint main(void) { int a, b; if (scanf("%d %d", &a, &b) != 2) return 3; printf("Sum: %d\\n", a + b); return 0; }\n')
		path, _whole, why, _own = self.build(folder, "sum", languages.C).build(languages.C, "sum", folder)
		self.assertTrue(path, why)
		program = gooserun.find(folder)[0]
		self.assertEqual((program.path, program.kind), (path, gooserun.TYPED))
		with prover.Prover(look, lambda: os.path.join(BASE, "work"), lambda version: "") as made:
			stage = made.stage(folder, languages.C, "sum", path)
			self.assertEqual(stage.comes(), "")
			right = stage.run([{"types": ["2", "3"], "shows": "5"}])[0]
			self.assertTrue(right.right, (right.came, right.fault))
		with open(os.path.join(folder, "main.c"), "a") as f:
			f.write("nonsense\n")
		_path, _whole, why, own = self.build(folder, "sum", languages.C).build(languages.C, "sum", folder)
		self.assertTrue(own and "error" in why, why)


class Unseen(unittest.TestCase):
	def setUp(self):
		self.prover = prover.Prover(look, lambda: os.path.join(BASE, "work"), lambda version: "")

	def test_whatIsNotTried(self):
		for text in ("open('/home/me/a.txt')", 'path = "/etc/passwd"', "open('~/a.txt')", "Gio.Subprocess.new(['ls'], 0)", "GLib.spawn_command_line_async('ls')", "Gtk.show_uri(None, uri, 0)", "from gi.repository import WebKit"):
			self.assertTrue(proving.notTried(text, True), text)
		for text in ("print('a/b')", "print('yes / no')", "open('scores.txt')", "label = 'km/h'", "app = Gtk.Application(application_id='org.example.A')"):
			self.assertEqual(proving.notTried(text, True), "", text)

	def test_typed(self):
		folder = project("adding", adding_dot_py=(
			"import os\nprint('Sum:', int(input('One: ')) + int(input('Two: ')))\n"
			"open(os.path.join(os.path.expanduser('~'), 'Documents', 'kept.txt'), 'w').write(os.environ.get('DISPLAY', 'no display'))\n"))
		with self.prover as made:
			stage = made.stage(folder, languages.PYTHON, "adding")
			self.assertEqual(stage.comes(), "")
			good, bad = stage.run([{"types": ["2", "3"], "shows": "5"}, {"types": ["a", "b"], "shows": ""}])
			self.assertTrue(good.right, (good.came, good.fault))
			self.assertTrue(bad.fault.startswith("ValueError") and "adding.py, line 2" in bad.fault, bad.fault)
			with open(os.path.join(made.folder, "home", "Documents", "kept.txt"), encoding="utf-8") as f:
				self.assertEqual(f.read(), "no display")
		self.assertFalse(os.path.exists(os.path.join(HOME, "Documents")), "nothing lands in the real home folder")
		self.assertEqual(os.listdir(folder), ["adding.py"])
		self.assertEqual(os.listdir(os.path.join(BASE, "work")), [])

	def test_window(self):
		folder = project("twice", twice_dot_py=WINDOW)
		self.assertEqual(gooserun.find(folder)[0].kind, gooserun.WINDOW)
		with self.prover as made:
			stage = made.stage(folder, languages.PYTHON, "twice")
			fault = stage.comes()
			self.assertEqual(fault, "")
			fields = {field.label: field for field in stage.there.fields}
			self.assertEqual({label: field.kind for label, field in fields.items()}, {"Number": "Edit", "Times": "Spinner", "Loud": "CheckBox"}, LOG[-3:])
			self.assertEqual([button.label for button in stage.there.buttons], ["Double"], "Quit is not pressed")
			number, times, loud, double = fields["Number"], fields["Times"], fields["Loud"], stage.there.buttons[0]
			good, bad, more, up = stage.run([
				{"steps": [number.step("21"), double.step()], "shows": "42", "by": proving.MODEL}, {"steps": [number.step("abc"), double.step()], "said_as": "letters typed", "shows": ""},
				{"steps": [number.step("5"), times.step("3"), double.step()], "shows": "30", "by": proving.MODEL}, {"steps": [number.step("5"), loud.step("on"), double.step()], "shows": "TWICE IS 10", "by": proving.MODEL}])
			self.assertTrue(good.right and good.came == ["Twice is 42"], (good.came, good.fault, good.held))
			self.assertTrue(bad.fault.startswith("ValueError") and "twice.py, line " in bad.fault, bad.fault)
			self.assertTrue(more.right, (more.came, more.fault, more.held))
			self.assertTrue(up.right, (up.came, up.fault, up.held))
		self.assertEqual(os.listdir(os.path.join(BASE, "work")), [])
		self.nothingLeft()

	def test_aWindowThatStops(self):
		folder = project("broken", broken_dot_py=WINDOW.replace("self.set_child(box)", "self.set_child(bax)"))
		with self.prover as made:
			fault = made.stage(folder, languages.PYTHON, "broken").comes()
		self.assertTrue("NameError" in fault and "broken.py, line " in fault, fault)

	def test_stopping(self):
		folder, cancel = project("long", long_dot_py=WINDOW), threading.Event()
		threading.Timer(0.5, cancel.set).start()
		with self.prover as made, self.assertRaises(prover.NotTried):
			made.stage(folder, languages.PYTHON, "long").comes(cancel)
		self.nothingLeft()

	def nothingLeft(self):
		left = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout.splitlines()
		self.assertEqual([line for line in left if BASE in line and "ps -eo" not in line and "test_programs" not in line or "vc-drive-" in line], [])

	def test_page(self):
		if not self.prover.browser():
			self.skipTest("no browser here")
		folder = project("page", index_dot_html=(
			"<!DOCTYPE html><html lang='en'><head><title>Twice</title></head><body><label for='n'>Number</label><input id='n'><button onclick=\"document.getElementById('t').textContent = 'Twice is ' + 2 * document.getElementById('n').value\">Double</button><p id='t'></p></body></html>"))
		with self.prover as made:
			stage = made.stage(folder, languages.WEB, "page")
			try:
				self.assertEqual(stage.comes(), "")
			except prover.NotTried as e:
				self.fail(f"{e}: {LOG[-3:]}")
			number, double = stage.there.fields[0], stage.there.buttons[0]
			good = stage.run([{"steps": [number.step("21"), double.step()], "shows": "42", "by": proving.MODEL}])[0]
			self.assertTrue(good.right, (good.came, good.fault, good.held))


if __name__ == "__main__":
	try:
		unittest.main(verbosity=2)
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
