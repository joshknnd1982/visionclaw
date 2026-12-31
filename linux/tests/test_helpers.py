# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's native helpers on Linux: they look at a real window from outside, and one is written, built and run.

  python3 linux/tests/test_helpers.py ADDON [C++ COMPILER ...]

ADDON is the add-on's folder with the linux-paths.json of the package in it.
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest

ADDON, COMPILERS = os.path.abspath(sys.argv.pop(1)), sys.argv[1:]
del sys.argv[1:]
BASE = tempfile.mkdtemp(prefix="vc-helpers-")
for name in [name for name in os.environ if name.startswith("XDG_") or name in ("DISPLAY", "WAYLAND_DISPLAY", "PYTHONPATH")]:
	del os.environ[name]
os.environ["HOME"] = BASE
package = types.ModuleType("visionClaw")
package.__path__ = [os.path.join(ADDON, "globalPlugins", "visionClaw")]
sys.modules["visionClaw"] = package
sys.modules.setdefault("logHandler", types.SimpleNamespace(log=None))
from visionClaw import psrun  # noqa: E402
from visionClaw.claw import debuglog, host, lastresort, native, nativebuild  # noqa: E402
from visionClaw.onlinux import deeplook, drive, pyenv  # noqa: E402

native.said, native.noteText = deeplook.said, deeplook.noteText  # as nativetools.py does
LOG = []
debuglog.log = debuglog.detail = lambda area, text, *_more: LOG.append(text)
WINDOW = '''import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


def show(app):
	window = Gtk.ApplicationWindow(application=app, title="Order")
	box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
	label = Gtk.Label(label="Your name")
	name = Gtk.Entry()
	name.set_text("typed in private")
	label.set_mnemonic_widget(name)
	many = Gtk.SpinButton.new_with_range(1, 25, 1)
	many.set_value(7)
	many.update_property([Gtk.AccessibleProperty.LABEL], ["Pieces"])
	bare = Gtk.Button()
	for part in (label, name, many, Gtk.CheckButton(label="As a gift"), Gtk.Button(label="Send"), Gtk.Button(label="Send later"), bare):
		box.append(part)
	window.set_child(box)
	window.present()


app = Gtk.Application(application_id="org.example.Order")
app.connect("activate", show)
app.run()
'''
FIND = "from Xlib import display\nserver = display.Display()\ndef walk(window):\n\tif window.get_wm_name() == 'Order': print(window.id)\n\tfor child in window.query_tree().children: walk(child)\nwalk(server.screen().root)"


def setUpModule():
	global servers, shown, window
	folder = os.path.join(BASE, "desk")
	os.makedirs(folder, 0o700)
	servers = drive.Servers({name: host.program(name) for name in ("Xvfb", "dbus-daemon", "at-spi2-registryd")}, folder)
	os.environ.update(servers.start(), XDG_RUNTIME_DIR=folder, GDK_BACKEND="x11", GSK_RENDERER="cairo", GSETTINGS_BACKEND="memory")
	program = os.path.join(BASE, "order.py")
	with open(program, "w", encoding="utf-8") as f:
		f.write(WINDOW)
	shown = subprocess.Popen([pyenv.python(), program])
	found, end = None, time.monotonic() + 30
	while not (found and found.out.strip()) and time.monotonic() < end and shown.poll() is None:
		time.sleep(0.3)
		found = psrun.native(pyenv.python(), ["-c", FIND])
	assert found and found.out.strip(), ("the window did not come", shown.poll(), found and found.err)
	window = deeplook.Window(shown.pid, int(found.out.split()[0]), "Order")


def tearDownModule():
	shown.kill()
	shown.wait()
	servers.stop()
	shutil.rmtree(BASE, ignore_errors=True)


class Helpers(unittest.TestCase):
	def setUp(self):
		self.helpers = deeplook.Helpers("", os.path.join(BASE, "built"), run=psrun.native, clock=lambda: datetime.date(2026, 12, 31))

	def test_theirOwnCheck(self):
		self.assertEqual(sorted(self.helpers.names()), sorted(name for name, _said, _words in lastresort.HELPERS))
		self.assertEqual(self.helpers.selftest("compare-views"), (True, "AT-SPI: ok; the X library: ok"))

	def test_eachLooks(self):
		looks = {}
		for name in self.helpers.names():
			look = looks[name] = self.helpers.look(name, window)
			self.assertTrue(look.worked, (name, look.problem, look.records))
			self.assertNotIn("typed in private", json.dumps(look.records), "what was typed is never read")
			for whole in (False, True):
				said = native.said(look, whole=whole)
				self.assertIn("looked at the window Order", said)
				self.assertNotIn("UI Automation", said)
				self.assertNotIn("MSAA", said)
				print(said, end="\n\n", flush=True)
		nodes = [(node.get("typeName"), node.get("name")) for node in looks["uia-tree"].of("node")]
		for there in (("button", "Send"), ("check box", "As a gift"), ("edit", "Your name"), ("spinner", "Pieces"), ("button", None), ("text", "Your name")):
			self.assertIn(there, nodes)
		send = next(node for node in looks["uia-tree"].of("node") if node.get("name") == "Send" and node["typeName"] == "button")
		self.assertTrue(send["focusable"] and send["enabled"] and "invoke" in send["patterns"] and not send["password"], send)
		pieces = next(node for node in looks["msaa-tree"].of("node") if node.get("name") == "Pieces")
		self.assertEqual(pieces.get("value"), "7", pieces)
		self.assertIn("Without a name, though the keyboard reaches them: ", native.said(looks["compare-views"]))
		self.assertIn("AT-SPI names", native.noteText(looks["compare-views"]))
		self.assertFalse(looks["a11y-probe"].of("node"))

	def test_byItsProcessAlone(self):
		"""As in a Wayland session, where there is no number of a window."""
		self.assertTrue(self.helpers.look("compare-views", deeplook.Window(window.pid, 0, "")).worked)
		gone = self.helpers.look("uia-tree", deeplook.Window(1, 0, "Nothing here"))
		self.assertIn("no such window", gone.problem)

	def test_removed(self):
		self.assertIn("turned off", self.helpers.remove("uia-tree"))
		with self.assertRaisesRegex(native.NativeError, "turned off"):
			self.helpers.look("uia-tree", window)
		self.assertTrue(self.helpers.look("compare-views", window).worked, "the others stay")
		self.helpers.turnOn("uia-tree")
		self.assertTrue(self.helpers.look("uia-tree", window).worked)

	def test_changed(self):
		facts = host.paths()["looker"]
		kept, facts["sha256"] = facts["sha256"], "0" * 64
		try:
			with self.assertRaisesRegex(native.NativeError, "its file was changed"):
				self.helpers.look("uia-tree", window)
		finally:
			facts["sha256"] = kept


class Built(unittest.TestCase):
	def test_built(self):
		for number, compiler in enumerate(COMPILERS):
			with self.subTest(compiler):
				self.built(compiler, os.path.join(BASE, f"made-{number}"))

	def built(self, compiler, folder):
		helpers = deeplook.Helpers("", folder, run=psrun.native)
		program, host.program = host.program, lambda name: compiler if name == "g++" else program(name)
		self.addCleanup(setattr, host, "program", program)
		lines = ['return isknown(seen);', 'return seen.nme.empty();', '```cpp\nreturn isKind(seen, "button") && startsWith(seen.name, L"SEND");\n```']
		written, asked, told = [], [], []

		def write(_system, user):
			written.append(user)
			return lines.pop(0)
		env = nativebuild.Env(
			tried=lastresort.Tried(), findToolchain=lambda: deeplook.toolchain(psrun.native), model=lambda: ("Qwen3 14B", ""), write=write, run=lambda path, arguments, **options: psrun.native(path, arguments, **options),
			agree=lambda question: asked.append(question) or True, say=told.append, check=lambda: None, helpers=helpers, source=deeplook.HERE, window=(window, "the window Order"))
		done = nativebuild.build("write a native helper that lists the buttons that begin with send", env)
		print(*asked, done.text, sep="\n\n", flush=True)
		self.assertTrue(done.built, (done.text, LOG[-3:]))
		self.assertEqual((len(asked), done.rounds), (3, 3))
		self.assertIn("They did not pass the checks", written[1])
		self.assertIn("a name the compiler does not know", written[2])
		self.assertEqual([node["name"] for node in done.look.of("node")], ["Send", "Send later"])
		self.assertNotIn("Windows", host.words(done.text + "".join(asked)))
		self.assertEqual(helpers.look(done.built, window).of("reported")[0]["reported"], 2)
		self.assertFalse(os.path.exists(os.path.join(folder, nativebuild.BUILD)))
		self.assertIn("was removed", helpers.remove(done.built))
		self.assertFalse(os.path.exists(os.path.join(folder, done.built)))

	def test_whatIsNotRun(self):
		"""A program that uses more of the system than a helper may is not run, whatever its source says."""
		for compiler in COMPILERS:
			for number, (text, name) in enumerate((("#include <cstdlib>\nint main() { return system(\"true\"); }", "system"), ("#include <cstdio>\nint main() { return fopen(\"/tmp/x\", \"w\") == nullptr; }", "fopen"),
					("#include <fstream>\nint main() { std::ofstream f(\"/tmp/x\"); f << 1; }", "ofstream"), ("#include <sys/socket.h>\nint main() { return socket(2, 1, 0); }", "socket"))):
				source, made = os.path.join(BASE, f"bad{number}.cpp"), os.path.join(BASE, f"bad{number}")
				with open(source, "w", encoding="utf-8") as f:
					f.write(text)
				subprocess.run([compiler, *deeplook.compileArguments(source, made)], check=True)
				self.assertIn(name, " ".join(deeplook.checkImports(deeplook.imports(made))))
		self.assertTrue(deeplook.checkImports(deeplook.imports(__file__)))


if __name__ == "__main__":
	unittest.main(verbosity=2)
