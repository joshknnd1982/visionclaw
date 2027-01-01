# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's platform layer for Linux (onlinux, claw/host.py) and its package, without Linda.

  python3 linux/tests/test_layer.py STORE_PATH

STORE_PATH is what package.nix built. The add-on that is tested is the one in it.
"""
import gettext
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

PACKAGE = os.path.abspath(sys.argv.pop(1))
ADDON = os.path.join(PACKAGE, "share", "linda", "addons", "visionClaw")
PLUGIN = os.path.join(ADDON, "globalPlugins", "visionClaw")
SETUP = os.path.join(PACKAGE, "bin", "visionclaw-linda-setup")
BASE = tempfile.mkdtemp(prefix="vc-layer-")
for variable, folder in (("HOME", "home"), ("XDG_DATA_HOME", "data"), ("XDG_CONFIG_HOME", "config"), ("XDG_CACHE_HOME", "cache")):
	os.environ[variable] = os.path.join(BASE, folder)
	os.makedirs(os.environ[variable])
package = types.ModuleType("visionClaw")
package.__path__ = [PLUGIN]
sys.modules["visionClaw"] = package
sys.modules.setdefault("logHandler", types.SimpleNamespace(log=None))
sys.modules.setdefault("api", types.SimpleNamespace())  # Linda's own, which is asked for the window in front
from visionClaw.claw import computer, engines, errors, gamepad, goose, goosewindow, host, janas, namedpath, nvdalog, planner, psabilities, tools  # noqa: E402
from visionClaw.onlinux import appnames, child, commands, computerside, facts, filemanager, gate, joystick, pdfpages, programs, room, runner, sentences, speller, wording  # noqa: E402


def folder():
	return tempfile.mkdtemp(dir=BASE)


def write(path, text="x"):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as f:
		f.write(text)
	return path


def runs(pid):
	try:
		with open(f"/proc/{pid}/stat") as f:
			return f.read().rpartition(")")[2].split()[0] != "Z"
	except OSError:
		return False


def until(check, seconds=8):
	end = time.monotonic() + seconds
	while not check():
		if time.monotonic() > end:
			return False
		time.sleep(0.05)
	return True


class Package(unittest.TestCase):
	def test_noProgramForWindows(self):
		found = [name for _folder, _folders, names in os.walk(ADDON) for name in names if name.lower().endswith((".exe", ".dll", ".pyd"))]
		self.assertEqual(found, [])

	def test_everyProgramRuns(self):
		for name, path in host.paths(ADDON)["programs"].items():
			self.assertTrue(os.access(path, os.X_OK), (name, path))
			self.assertEqual(host.program(name), path)

	def test_engineIsWhatThePackageSays(self):
		known = host.paths(ADDON)["engine"]
		said = subprocess.run([known["program"], "--version"], capture_output=True, text=True, timeout=60)
		self.assertEqual(engines.parseVersion(said.stdout + said.stderr)["build"], known["build"])
		helpText = subprocess.run([known["program"], "--help"], capture_output=True, text=True, timeout=60)
		self.assertEqual(engines.missingFlags(helpText.stdout + helpText.stderr), [])
		self.assertEqual(sorted(engines.flagsIn(helpText.stdout + helpText.stderr) & set(engines.RECORDED)), known["flags"])

	def test_janasIsInThePackage(self):
		"""The second engine: its three programs start, and it knows the options VisionClaw gives it."""
		found = host.paths()["janas"]
		self.assertEqual(janas.missingFlags(subprocess.run([os.path.join(found["dir"], janas.EXE), "--help"], capture_output=True, text=True).stdout), [])
		self.assertTrue(found["version"])
		chip = subprocess.run([os.path.join(found["dir"], janas.CHIPS_EXE)], capture_output=True, text=True, timeout=300)
		print("the check of the graphics chip:", chip.returncode, (chip.stdout + chip.stderr)[-600:])
		self.assertGreaterEqual(chip.returncode, 0, "it crashed")
		opens = subprocess.run([os.path.join(found["dir"], janas.FILE_EXE), os.path.join(BASE, "none.gguf")], capture_output=True, text=True, timeout=60)
		self.assertGreater(opens.returncode, 0, "there is no such model")

	def test_vulkanIsInTheEngine(self):
		beside = os.path.dirname(os.path.realpath(host.program("llama-server")))
		names = {name for place in (beside, os.path.join(os.path.dirname(beside), "lib")) if os.path.isdir(place) for name in os.listdir(place)}
		self.assertTrue([name for name in names if "ggml-vulkan" in name], sorted(names))


class Setup(unittest.TestCase):
	def setUp(self):
		self.config, self.data = folder(), folder()
		self.addon = os.path.join(self.config, "linda", "addons", "visionClaw")

	def run_(self, *options, answer="", code=0):
		done = subprocess.run([SETUP, *options], input=answer, capture_output=True, text=True, env=dict(os.environ, XDG_CONFIG_HOME=self.config, XDG_DATA_HOME=self.data))
		self.assertEqual(done.returncode, code, done.stdout + done.stderr)
		self.assertEqual(done.stderr if not answer else "", "")
		return done.stdout

	def test_installsUpdatesAndRemoves(self):
		self.assertIn("is not installed", self.run_("--status"))
		self.assertIn("was installed in Linda", self.run_())
		self.assertTrue(os.access(os.path.join(self.addon, "manifest.ini"), os.W_OK))
		self.assertIn("by this command", self.run_("--status"))
		# A copy of an older version, which this command had made.
		manifest = os.path.join(self.addon, "manifest.ini")
		with open(manifest, encoding="utf-8") as f:
			text = f.read()
		write(manifest, text.replace("\nversion = ", "\nversion = 0.", 1))
		write(os.path.join(self.addon, "old.py"))
		self.assertIn("was updated in Linda", self.run_())
		self.assertFalse(os.path.exists(os.path.join(self.addon, "old.py")))
		kept = write(os.path.join(self.data, "visionclaw", "models", "model.gguf"))
		self.assertIn("taken out", self.run_("--remove"))
		self.assertFalse(os.path.exists(self.addon))
		self.assertTrue(os.path.exists(kept))
		self.assertIn("nothing to remove", self.run_("--remove"))
		self.assertEqual(os.listdir(os.path.join(self.config, "linda")), ["addons"])

	def test_asksBeforeItReplacesAnother(self):
		mine = write(os.path.join(self.addon, "manifest.ini"), "name = visionClaw\nversion = 1.0\n")
		self.assertIn("Nothing was changed", self.run_(answer="\n", code=1))
		self.assertIn("Nothing was changed", self.run_(code=1))  # nobody there to answer
		self.assertIn("not removed", self.run_("--remove", code=1))
		self.assertTrue(os.path.exists(mine))
		said = self.run_(answer="yes\n")
		self.assertIn("The copy that was there is now in", said)
		kept = said.split("The copy that was there is now in ")[1].split("\n")[0].rstrip(".")
		with open(os.path.join(kept, "manifest.ini"), encoding="utf-8") as f:
			self.assertIn("version = 1.0", f.read())
		self.assertTrue(os.path.exists(os.path.join(self.addon, "globalPlugins", "visionClaw", "__init__.py")))

	def test_unknownOption(self):
		self.assertIn("There is no option", self.run_("--delete-everything", code=2))


class Programs(unittest.TestCase):
	def test_whatTheUserMeans(self):
		"""The names people use lead to the programs of Linux, by the names Linda knows them by."""
		from visionClaw.claw import chatfront, chatsend, codeplan, computer, planning, profiles, scope
		self.assertEqual(profiles.ALIASES["word"], "soffice.bin")
		self.assertEqual(profiles.shown({"app": "soffice.bin", "product": ""}), "LibreOffice")
		self.assertIn(profiles.ALIASES["file manager"], appnames.FILE_MANAGERS)
		self.assertIn(profiles.ALIASES["terminal"], appnames.TERMINALS)
		self.assertEqual(codeplan.APP_NAMES["word"], "soffice.bin")
		self.assertNotIn("terminal", codeplan.APP_NAMES)
		windows = [{"title": "Letters", "app": "caja"}, {"title": "note.txt (~/Documents) - Pluma", "app": "pluma"}, {"title": "me@home: ~", "app": "mate-terminal"}]
		for said, at in (("switch to the file manager", 0), ("close the text editor", 1), ("go to the terminal", 2)):
			self.assertEqual(computer.windowsMeant(said, windows), [windows[at]], said)
		self.assertEqual(chatfront.titleOf("note.txt - Pluma"), "note.txt")
		self.assertEqual(chatfront.appName("soffice.bin"), "LibreOffice")
		self.assertEqual(chatsend.fits(chatsend.WORD, {"app": "soffice.bin", "title": "Letter.odt \u2014 LibreOffice Writer"}), "")
		self.assertEqual(chatsend.fits(chatsend.NOTEPAD, {"app": "pluma", "title": "note.txt - Pluma"}), "")
		self.assertNotEqual(chatsend.fits(chatsend.WORD, {"app": "soffice.bin", "title": "Sums.ods \u2014 LibreOffice Calc"}), "")
		self.assertEqual(planning.place("caja", "Letters"), planning.place("explorer", "Letters", "CabinetWClass"))
		# Sona Files and Sona's Desktop are one program, and the window's title says which of them it is.
		self.assertEqual(planning.place("sona-desktop", "Letters - Files"), planning.place("caja", "Letters"))
		for title in ("Desktop", "Open With"):
			self.assertNotEqual(planning.place("sona-desktop", title), planning.place("caja", "Letters"), title)
		windows = [{"title": title, "app": appnames.filesApp("sona-desktop", title)} for title in ("Letters - Files", "Run")]
		for said in ("switch to the file manager", "go to Sona Files", "close the file manager", "switch to letters"):
			self.assertEqual(computer.windowsMeant(said, windows), windows[:1], said)
		self.assertEqual(computer.windowsMeant("go to the desktop", windows), [])
		self.assertIn(planning.place("mate-panel"), planning.SHELL_PLACES)
		self.assertEqual(planning.place("chromium"), "a web browser")
		self.assertEqual(scope.AppTable().get("mate-terminal"), "terminal")
		self.assertEqual({kind for kind in appnames.KINDS.values()} - set(scope.APP_TYPES), set())


	def test_gooseAmongElectrons(self):
		"""Goose Desktop is known by its command line, also after Chromium wrote that again as one text; no other Electron program is."""
		parts = [types.ModuleType(name) for name in ("nvdaBuiltin", "nvdaBuiltin.appModules", "nvdaBuiltin.appModules.electron")]
		parts[-1].AppModule = object
		for part in parts:
			sys.modules[part.__name__] = part
			self.addCleanup(sys.modules.pop, part.__name__)
		with open(os.path.join(ADDON, "appModules", "electron.py"), encoding="utf-8") as f:
			space = {"__name__": "electron"}
			exec(compile(f.read(), "electron.py", "exec"), space)
		asar = "/nix/store/x-goose-desktop-ui-1.64.0/share/goose-desktop/resources/app.asar"
		for parts, goose in (
				(("electron", asar, "--force-renderer-accessibility"), True), (("electron", "--no-sandbox", "-r", "hook.js", "/tmp/a/goose-desktop"), True),
				(("electron", "/nix/store/x/share/claude-desktop/resources/app.asar", "/home/me/goose-desktop"), False), (("electron",), False), (("electron", "--version"), False)):
			self.assertEqual([space["isGoose"](mark.join(parts).encode() + b"\0") for mark in ("\0", " ")], [goose, goose], parts)
		self.assertRaises(LookupError, space["getAppNameFromHost"], os.getpid())

	def test_theAttachButtonOfSonasGoose(self):
		"""Goose on Sona Linux names the button for attaching a file itself; the microphone beside it is not taken for that one."""
		class Thing(goosewindow.Node):
			def __init__(self, data, up=None):
				super().__init__()
				self.data, self.up = data, up

			def _fact(self, which):
				return id(self.data) if which == "id" else self.data[("role", "name", "value", "states", "attributes").index(which)]

			def _kids(self):
				return [Thing(child, self) for child in self.data[5]]

			def _up(self):
				return self.up
		with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests", "goosewindow.json"), encoding="utf-8") as f:
			windows = json.load(f)
		bar = "class:flex flex-row items-center gap-2 px-3 py-2 relative"
		for window, before in (("home", []), ("answer", ["Diagnostics"])):
			root = Thing(windows[window])
			row = next(part for part in goosewindow._walk(root, 5000) if bar in part.data[4]).data[5]
			attach = [one for one in row if one[0] == goosewindow.BUTTON and not one[1]][-1]
			row.insert(row.index(attach) + 1, [goosewindow.BUTTON, "", "", 0, "tag:button;class:transition-colors;", []])

			def names():
				toolbar = next(part for part in goosewindow._walk(Thing(windows[window]), 5000) if bar in part.data[4])
				return [goosewindow.nameOf(part)[0] for part in toolbar.children if part.role == goosewindow.BUTTON and not part.name]
			self.assertEqual(names(), [*before, "Attach a file", "Dictate"])
			attach[1] = "Joindre un fichier"
			self.assertEqual(names(), [*before, "Dictate"])


class FileManager(unittest.TestCase):
	"""Which folder a file manager shows, as the kernel knows it: a program that is told changes of folders stands for it."""

	def setUp(self):
		self.home = os.path.join(os.environ["HOME"], "Documents")
		self.letters, self.other = os.path.join(self.home, "2026", "letters"), os.path.join(self.home, "2025", "letters")
		for place in (self.letters, self.other):
			write(os.path.join(place, "to Zoë.txt"))
			os.makedirs(os.path.join(place, "old"), exist_ok=True)
		write(os.path.join(self.letters, "a; b.txt"))

	def watching(self, *folders):
		watcher = subprocess.Popen([sys.executable, "-c", (
			"import ctypes, os, sys\nc = ctypes.CDLL(None)\nn = c.inotify_init()\n"
			"for f in sys.argv[1:]:\n assert c.inotify_add_watch(n, os.fsencode(f), 0x3c6) > 0\n"
			"print('ready', flush=True)\nsys.stdin.read()"), *folders], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
		self.addCleanup(watcher.stdout.close)
		self.addCleanup(watcher.wait)
		self.addCleanup(watcher.stdin.close)
		self.assertEqual(watcher.stdout.readline(), b"ready\n")
		return watcher.pid

	def test_theFile(self):
		pid = self.watching(self.letters, os.environ["HOME"])
		began = time.monotonic()
		self.assertEqual(filemanager.file(pid, "letters", "to Zoë.txt"), os.path.join(self.letters, "to Zoë.txt"))
		self.assertLess(time.monotonic() - began, 0.5)
		self.assertEqual(filemanager.file(pid, "letters - File Browser", "to Zoë.txt; Size: 1 byte; Type: plain text"), os.path.join(self.letters, "to Zoë.txt"))
		self.assertEqual(filemanager.file(pid, "letters", "a; b.txt; Size: 1 byte"), os.path.join(self.letters, "a; b.txt"))
		for name in ("old", "nothing.txt", "", "../letters/to Zoë.txt", ".."):
			self.assertIsNone(filemanager.file(pid, "letters", name), name)
		self.assertEqual(filemanager.folder(pid, "letters", "old; Size: 0 items"), self.letters)
		self.assertEqual(filemanager.folder(pid, "letters"), self.letters)
		self.assertEqual(filemanager.folder(pid, "Home", "Documents"), os.environ["HOME"])
		self.assertIsNone(filemanager.folder(pid, "Trash"))

	def window(self, title, line, pid=0):
		"""A window of Sona Files, as far as Linda has it: the menus, the line, the list with its files, and what is said below it."""
		def part(role, name, *parts):
			made = types.SimpleNamespace(role=types.SimpleNamespace(name=role), name=name, firstChild=parts[0] if parts else None, next=None, processID=pid)
			for one, after in zip(parts, parts[1:]):
				one.next = after
			return made
		row = part("TABLECELL", f"{title.removesuffix(' - Files')}: {self.other}")
		return part("FRAME", title, part("FILLER", None, part("MENUBAR", None, part("MENU", "File")), part("FILLER", "", part("LABEL", line), part("SCROLLPANE", "", part("TREEVIEW", "Letters", row)),
			part("LABEL", "Letters, 3 things."))))

	def test_sonaFiles(self):
		"""Sona Files says the folder it shows in the line above its list: no other folder of that name is taken, and nothing is looked for."""
		zoe = os.path.join(self.letters, "to Zoë.txt")
		for line in (f"Letters: {self.letters}", f"Tab 2 of 3. Letters: {self.letters}"):
			window = self.window("Letters - Files", line)
			for said, path in (("to Zoë.txt", zoe), ("to Zoë.txt, picked", zoe), ("to Zoë.txt, shortcut", zoe), ("a; b.txt", os.path.join(self.letters, "a; b.txt")), ("old, folder", os.path.join(self.letters, "old")),
					("old, folder, picked", os.path.join(self.letters, "old")), ("nothing.txt", None), ("", None), ("..", None), ("../letters/to Zoë.txt", None), ("to Zoë.txt, in ../../2025/letters", None)):
				self.assertEqual(filemanager.sona(window, said), (self.letters, path), said)
		# What a search found says where it is.
		window = self.window("Found zoë in 2026 - Files", f"Found zoë in 2026 in {self.home}. Backspace goes back to the folder.")
		for said, path in (("to Zoë.txt, in 2026/letters", zoe), ("to Zoë.txt, in 2026/letters, picked", zoe), ("old, folder, in 2026/letters", os.path.join(self.letters, "old")), ("2026, folder", os.path.join(self.home, "2026")),
				("to Zoë.txt", None), ("to Zoë.txt, in ../Documents/2026/letters", None)):
			self.assertEqual(filemanager.sona(window, said), (self.home, path), said)
		for title, line in (("The trash - Files", "The trash"), ("Letters - Files", "Letters: /nowhere/letters"), ("Letters - Files", None)):
			self.assertEqual(filemanager.sona(self.window(title, line), "to Zoë.txt"), (None, None), (title, line))

	def test_sonaFilesWithAnotherLine(self):
		"""Where the line says something else one day, the kernel is asked, as for the other file managers."""
		pid = self.watching(self.letters)
		window = self.window("Letters - Files", "This is the folder of letters", pid)
		self.assertEqual(filemanager.sona(window, "to Zoë.txt, picked"), (self.letters, os.path.join(self.letters, "to Zoë.txt")))
		self.assertTrue(filemanager.titled(os.environ["HOME"], "Your home folder - Files"))
		self.assertFalse(filemanager.titled(self.letters, "Your home folder - Files"))

	def test_twoThatWouldDo(self):
		"""Two folders of one name are shown, with a file of one name in both: neither is taken for the other."""
		pid = self.watching(self.letters, self.other)
		self.assertIsNone(filemanager.file(pid, "letters", "to Zoë.txt"))
		self.assertEqual(filemanager.file(pid, "letters", "a; b.txt"), os.path.join(self.letters, "a; b.txt"))
		self.assertIsNone(filemanager.file(os.getpid(), "letters", "a; b.txt"))


class HeldKeys(unittest.TestCase):
	"""Keys that are VisionClaw's for a while stand in its plugin's table of keys, where Linda finds which ones to keep from the program."""

	def test_themAndNoOthers(self):
		def order(identifier):
			source, keys = identifier.lower().split(":", 1)
			return source + ":" + "+".join(sorted(keys.split("+")))
		front = types.SimpleNamespace(appModule=types.SimpleNamespace(appName="gedit"))
		for name, module in (("api", types.SimpleNamespace(getForegroundObject=lambda: front)), ("inputCore", types.SimpleNamespace(normalizeGestureIdentifier=order))):
			sys.modules[name] = module
			self.addCleanup(sys.modules.pop, name)
		from visionClaw.claw import dragcontrol, pointer
		from visionClaw.onlinux import heldkeys
		bindings = {"gedit": {"kb:a+control": {}, "pad:x": {}}, "caja": {"kb:f8": {}}}
		def ask(plugin, gesture):
			"""A key VisionClaw always has."""
		plugin = types.SimpleNamespace(
			pointerMode=types.SimpleNamespace(active=False, kept=None), controlKeys=types.SimpleNamespace(active=False),
			helpers=types.SimpleNamespace(hasKeys=lambda: True, keysOf=lambda app: list(bindings.get(app, ()))), _gestureMap={"kb:alt+c+nvda": ask})
		def taken():
			heldkeys.changed(plugin)
			self.assertIs(plugin._gestureMap["kb:alt+c+nvda"], ask)
			self.assertFalse(heldkeys.isMark(ask))
			return {key for key, script in plugin._gestureMap.items() if heldkeys.isMark(script)}
		self.assertEqual(taken(), {"kb:a+control"})
		front.appModule.appName = "caja"
		self.assertEqual(taken(), {"kb:f8"})
		front.appModule.appName = "firefox"
		self.assertEqual(taken(), set())
		plugin.pointerMode.active = True
		self.assertEqual(taken(), {order(key) for key in pointer.KEYS})
		same = plugin._gestureMap
		taken()
		self.assertIs(plugin._gestureMap, same)
		plugin.pointerMode.active, plugin.controlKeys.active = False, True
		self.assertEqual(taken(), {order(key) for key in dragcontrol.KEYS})
		plugin.controlKeys.active, plugin.pointerMode.kept = False, ""
		self.assertEqual(taken(), {"kb:escape"})
		plugin.pointerMode.kept = None
		self.assertEqual(taken(), set())


class LindasLog(unittest.TestCase):
	"""What VisionClaw answers from Linda's log, in the words Linda writes (core.py, linda.py, linuxPlatform/sessionClient.py)."""
	START = """INFO - __main__ (10:00:01.000) - MainThread (12):
Starting NVDA version 2026.3.1 x86_64
INFO - core.main (10:00:01.200) - MainThread (12):
Using Python version 3.13.5 (main, Jun 11 2025, 15:36:57) [GCC 14.3.0]
"""
	DUMP = """Fatal Python error: Segmentation fault

Thread 0x00007f1c2d7fa6c0 [VisionClaw] (most recent call first):
  File "/nix/store/x-python3/lib/python3.13/threading.py", line 359 in wait

Current thread 0x00007f1c5c0b1740 [python3] (most recent call first):
  File "/home/ann/.config/linda/addons/clock/globalPlugins/clock/__init__.py", line 40 in script_time
  File "/nix/store/x-linda/share/linda/source/core.py", line 960 in main

Extension modules: gi._gi, wx._core (total: 2)
"""

	def test_howARunEnded(self):
		def end(text, dump=""):
			entries = nvdalog.parse(self.START + text)
			return nvdalog.ending(entries + nvdalog.crashEntries(dump, 1000.0), names={"clock": "Clock"})
		ended = end("INFO - linuxPlatform.sessionClient (10:05:00.000) - MainThread (12):\nSession manager: the session is ending, so NVDA exits\n")
		self.assertEqual(ended["how"], nvdalog.WINDOWS_ENDED)
		ended = end("", self.DUMP)
		self.assertEqual(ended["how"], nvdalog.CRASHED)
		self.assertIn("working in the add-on Clock.", ended["said"])
		self.assertEqual(end("")["how"], nvdalog.NOT_TOLD)
		self.assertEqual(nvdalog.ending(nvdalog.parse(self.START[:100]))["how"], nvdalog.LOG_OFF)
		self.assertEqual(nvdalog.crashEntries("", 1.0), [])

	def test_factsOfAnObject(self):
		info = nvdalog.devInfos(nvdalog.parse("""INFO - globalCommands.GlobalCommands.script_navigatorObject_devInfo (10:01:00.000) - MainThread (12):
Developer info for navigator object:
name: 'Volume'
role: SLIDER
states: FOCUSABLE
AT-SPI node: :1.42 /org/a11y/atspi/accessible/9
AT-SPI role: slider
AT-SPI states: enabled, focusable
AT-SPI interfaces: Accessible, Component, Value
AT-SPI attributes: {'toolkit': 'gtk'}
toolkit: gtk
"""))[0]
		self.assertIn("AT-SPI, framework gtk", nvdalog.objectText(info))
		self.assertIn("its AT-SPI role is slider", nvdalog.objectText(info, nvdalog.objectField("what is its MSAA role")))
		self.assertIn("Accessible, Component, Value", nvdalog.objectText(info, nvdalog.objectField("which patterns does it have")))


class Words(unittest.TestCase):
	def test_sentences(self):
		for before, after in (
				("NVDA does not say it, so press NVDA+Alt+M in NVDA's own window.", "Linda does not say it, so press Linda+Alt+M in Linda's own window."),
				("Windows itself lists them.", "The system itself lists them."),
				("It goes to the Recycle Bin of Windows.", "It goes to the trash of the system."),
				("This needs Windows 11.", "This needs Windows 11."),
				("Open the Start menu.", "Open the main menu."),
				("NVDA Coach is open. Ask NVDA.", "NVDA Coach is open. Ask Linda."), ("a free add-on, NVDA Coach, that teaches NVDA's keys", "a free add-on, NVDA Coach, that teaches NVDA's keys"),
				("From the NVDA wiki: Switching from JAWS to NVDA", "From the NVDA wiki: Switching from JAWS to NVDA"), ("Learn NVDA as a beginner", "Learn Linda as a beginner"), ("Learn NVDA", "Learn NVDA"), ("AFB's Learn NVDA lessons, and Hadley's NVDA workshops", "AFB's Learn NVDA lessons, and Hadley's NVDA workshops"),
				("by NV Access, who make NVDA", "by NV Access, who make NVDA")):
			self.assertEqual(host.asOnLinux(before), after)

	def test_requests(self):
		for before, after in (
				("make Linda's voice faster", "make NVDA's voice faster"), ("restart Linda", "restart NVDA"),
				("which version of Linda do I have", "which version of NVDA do I have"),
				("write a letter to Linda", "write a letter to Linda"), ("open Linda's folder", "open Linda's folder"),
				("press Linda+T", "press NVDA+T"), ("where does Linda keep its settings", "where does NVDA keep its settings"), ("where does Linda write its log file", "where does NVDA write its log file"),
				("Linda keeps my files safe", "Linda keeps my files safe"),
				("did Linda crash", "did NVDA crash"), ("how long has Linda been running", "how long has NVDA been running"),
				("why does Linda keep freezing", "why does NVDA keep freezing"), ("what just happened in Linda", "what just happened in NVDA"),
				("Linda crashed her car", "Linda crashed her car"), ("type Linda is frozen", "type Linda is frozen")):
			self.assertEqual(host.asked(before), after)

	def test_onlySentencesOfTheCodeAreChanged(self):
		source = b'"""NVDA"""\nimport re\nA = re.compile("NVDA on Windows")\nB = "NVDA on Windows"\nC = "Windows"\nD = _("NVDA on Windows")\n'
		names = {"_": lambda text: text}
		exec(sentences.compiled(source, "x.py"), names)
		self.assertEqual((names["A"].pattern, names["B"], names["C"], names["D"]), ("NVDA on Windows", "Linda on the system", "Windows", "NVDA on Windows"))

	def test_writerInTheModulesAboutDocuments(self):
		source = b'A = "Word refused it, or choose Enable Editing if Word offers it"\nB = "a Word file, open it in Word"\n'
		names = {}
		exec(sentences.compiled(source, "claw/docformat.py"), names)
		self.assertEqual((names["A"], names["B"]), ("LibreOffice Writer refused it, or choose Edit Mode in the Edit menu", "a Word file, open it in LibreOffice Writer"))
		exec(sentences.compiled(source, "claw/other.py"), names)
		self.assertEqual(names["B"], "a Word file, open it in Word")

	def test_translations(self):
		said = wording.Translations(gettext.NullTranslations())
		self.assertEqual(said.gettext("Restart NVDA now"), "Restart Linda now")
		self.assertEqual(said.ngettext("one NVDA window", "more NVDA windows", 2), "more Linda windows")

	def test_whatIsOnlyOnWindowsSaysSo(self):
		for name in gate.WINDOWS_ONLY:
			with self.assertRaises(tools.ToolError) as raised:
				gate.gated(name, None)(None)
			said = str(raised.exception)
			self.assertTrue(said.endswith((".", "?")), said)
			if said.startswith("VisionClaw does not do this on Linux: "):
				self.assertEqual(errors.sort(said).category, "refused", said)


class Locking(unittest.TestCase):
	"""Somebody who hears that the computer is locked walks away from it, so it is said only where it is so."""

	def lock(self, desktop, here, hint="no", child="xsecurelock", ends=None, wait=0.6):
		"""desktop: what runs; here: the programs there are; hint: what logind knows; child: what Sona's lock started; ends: with what it ended."""
		ran = []

		def run(command, **_options):
			ran.append(command)
			return types.SimpleNamespace(returncode=0, stdout=hint + "\n" if "show-session" in command else "", stderr="")

		def start(command, **_options):
			ran.append(command)
			return types.SimpleNamespace(pid=7, poll=lambda: ends)
		with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": desktop}), \
				mock.patch.object(computerside.host, "program", lambda name: name if name in here else ""), \
				mock.patch.object(computerside, "_children", lambda pid: {child} if child else set()):
			try:
				computerside._lock(run, start, wait)
			except OSError as e:
				return ran, str(e)
		return ran, None

	def test_sonasOwnLock(self):
		self.assertEqual(self.lock("Sona", ("sona-settings", "loginctl")), ([["sona-settings", "lock"]], None))

	def test_sonaOnlySpeaks(self):
		_ran, said = self.lock("Sona", ("sona-settings", "loginctl"), child="spd-say")
		self.assertIn("nothing shows that it is locked", said)

	def test_whereSonasLockIsNotUsed(self):
		ran, said = self.lock("Sona", ("sona-settings", "loginctl"), child="", ends=1)
		self.assertEqual(ran[:2], [["sona-settings", "lock"], ["loginctl", "lock-session"]])
		self.assertIn("nothing shows that it is locked", said)

	def test_anotherDesktop(self):
		ran, said = self.lock("KDE", ("sona-settings", "loginctl"), hint="yes")
		self.assertEqual((ran[0], said), (["loginctl", "lock-session"], None))

	def test_nothingThatLocks(self):
		self.assertIn("nothing shows that it is locked", self.lock("KDE", ())[1])

	def test_signingOut(self):
		for desktop, here, wanted in (
			("Sona", ("sona-session", "mate-session-save", "loginctl"), ["sona-session", "logout"]),
			("MATE", ("sona-session", "mate-session-save", "loginctl"), ["mate-session-save", "--logout"]),
			("GNOME", ("sona-session", "gnome-session-quit", "loginctl"), ["gnome-session-quit", "--logout", "--no-prompt"])):
			ran = []
			with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": desktop}), \
					mock.patch.object(computerside.host, "program", lambda name, here=here: name if name in here else ""):
				computerside.power(computer.SIGN_OUT, lambda command, ran=ran, **_options: ran.append(command) or types.SimpleNamespace(returncode=0))
			self.assertEqual(ran, [wanted])


class Processes(unittest.TestCase):
	def test_theEngineEndsWithLinda(self):
		"""Killed in the middle, as nothing else is: what the guard started ends too."""
		code = (
			f"import sys, types, time\npackage = types.ModuleType('visionClaw')\npackage.__path__ = [{PLUGIN!r}]\nsys.modules['visionClaw'] = package\n"
			"from visionClaw.onlinux import child\nprocess = child.start(['sleep', '300'])\nprint(process.pid, flush=True)\ntime.sleep(300)\n")
		parent = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
		guard = int(parent.stdout.readline())

		def started():
			with open(f"/proc/{guard}/task/{guard}/children") as f:
				return f.read().split()
		self.assertTrue(until(started))
		inner = int(started()[0])
		self.assertEqual(os.getpriority(os.PRIO_PROCESS, inner), os.getpriority(os.PRIO_PROCESS, 0) + child.BELOW_NORMAL)
		parent.kill()
		parent.wait()
		parent.stdout.close()
		self.assertTrue(until(lambda: not runs(inner) and not runs(guard)))

	def test_killEndsTheProgram(self):
		process = child.start(["sleep", "300"])
		self.assertIsNone(process.poll())
		process.kill()
		self.assertTrue(until(lambda: process.poll() is not None))

	def test_jobEndsTheWholeGroup(self):
		process = subprocess.Popen(["sh", "-c", "sleep 300 & echo $!; wait"], stdout=subprocess.PIPE, text=True, start_new_session=True)
		inner = int(process.stdout.readline())
		job = runner.Job()
		job.assign(process)
		self.assertTrue(job.end())
		process.wait(5)
		process.stdout.close()
		self.assertTrue(until(lambda: not runs(inner)))


class Things(unittest.TestCase):
	def entry(self, data, name, text):
		return write(os.path.join(data, "applications", name + ".desktop"), "[Desktop Entry]\nType=Application\n" + text)

	def test_programsOfTheMenu(self):
		data = folder()
		self.entry(data, "editor", "Name=Text Editor\nName[de]=Texteditor\nGenericName=Notes\nExec=editor --name %c %U\n")
		self.entry(data, "hidden", "Name=Hidden\nHidden=true\nExec=x\n")
		self.entry(data, "quiet", "Name=Quiet\nNoDisplay=true\nExec=x\n")
		self.entry(data, "gone", "Name=Gone\nTryExec=/no/such/program\nExec=x\n")
		self.assertEqual([(name, words) for name, _path, words in programs.programs([data])], [("Text Editor", ("Notes",))])
		path, entry = programs.entries([data])["editor"]
		self.assertEqual(programs.commandOf(path, entry), ["editor", "--name", "Text Editor"])

	def test_foldersOfTheUser(self):
		write(os.path.join(os.environ["XDG_CONFIG_HOME"], "user-dirs.dirs"), 'XDG_DOWNLOAD_DIR="$HOME/Geladen"\nXDG_MUSIC_DIR="$HOME"\n')
		found = programs.userFolders()
		self.assertEqual(found["downloads"], os.path.join(os.environ["HOME"], "Geladen"))
		self.assertEqual(found["music"], os.path.join(os.environ["HOME"], "Music"))
		self.assertEqual(set(found), set(computer.FOLDERS) & set(found) | set(found))

	def test_trash(self):
		path = write(os.path.join(os.environ["HOME"], "a letter.txt"), "12345")
		programs.trash(path)
		self.assertFalse(os.path.exists(path))
		self.assertEqual(programs.trashInfo(), (1, 5))
		# A folder that may not be written, and a link: what the link leads to stays.
		kept = write(os.path.join(os.environ["HOME"], "kept", "kept.txt"))
		inside = os.path.dirname(write(os.path.join(os.environ["HOME"], "old", "inside", "b.txt")))
		os.symlink(os.path.dirname(kept), os.path.join(os.path.dirname(inside), "link"))
		programs.trash(os.path.dirname(inside))
		os.chmod(os.path.join(programs.trashDirs()[0], "files", "old", "inside"), 0o500)
		self.assertEqual(programs.trashInfo()[0], 2)
		programs.emptyTrash()
		self.assertEqual(programs.trashInfo(), (0, 0))
		self.assertEqual(os.listdir(os.path.join(programs.trashDirs()[0], "info")), [])
		self.assertTrue(os.path.exists(kept))

	def test_factsOfThisComputer(self):
		free, total = facts.memory()
		self.assertGreater(total, 1 << 28)
		self.assertTrue(0 < free <= total)
		self.assertGreater(facts.upSeconds(), 0)
		self.assertTrue(facts.processorName())
		self.assertTrue(facts.system())
		self.assertTrue([one for one in facts.drives() if one[3] > 0])

	def test_roomReport(self):
		home = folder()
		write(os.path.join(home, "Videos", "film.mkv"), "x" * 300000)
		said = room.report(home)
		print(said)
		self.assertIn("The largest things in it", said)
		self.assertIn("folder Videos", said)

	def test_whatMayBeDeleted(self):
		"""Old files in the fixed places, and nothing that is new, in use, a way programs talk, or a link to somewhere else."""
		cache = os.path.join(os.environ["XDG_CACHE_HOME"], "thumbnails", "normal")
		# Nobody can set the moment a file was made, so it is looked at from a month later.
		later = time.time() + 30 * 86400
		paths = {name: write(os.path.join(cache, name), "x" * 5000) for name in ("old.png", "new.png", "open.png")}
		kept = write(os.path.join(folder(), "mine.txt"), "x" * 5000)
		os.symlink(kept, os.path.join(cache, "link.png"))
		os.mkfifo(os.path.join(cache, "pipe"))
		os.utime(paths["new.png"], (later, later))
		with open(paths["open.png"], "rb"):
			self.assertEqual([group for group in room.leftovers(room.places(), BASE) if group.place.path == cache], [], "what was just made is not old")
			found = room.leftovers(room.places(), BASE, now=later)
		listed = [path for group in found for path, _size in group.items]
		self.assertIn(paths["old.png"], listed)
		for path in (paths["new.png"], paths["open.png"], kept, os.path.join(cache, "link.png"), os.path.join(cache, "pipe")):
			self.assertNotIn(path, listed)
		for path in listed:
			self.assertTrue(any(path.startswith(place.path + os.sep) for place in room.places()), path)

	def test_whatPowerShellDoesOnWindows(self):
		"""Its jobs go to the command line with the user's own words, and the history is that of the commands that worked."""
		given, asked = [], []
		tools_ = types.SimpleNamespace(get=lambda name: types.SimpleNamespace(fn=lambda task, asked: given.append((name, asked)) or "done"))
		task = types.SimpleNamespace(request="how many files are in Downloads")
		def noAbility(task, asked=""):
			raise psabilities.NoAbility("None does that.")
		for name in ("ps_look", "ps_do", "ps_write"):
			self.assertEqual(gate.gated(name, noAbility, None, tools_)(task, asked=""), "done")
		self.assertEqual(given, [("command_line", task.request)] * 3)
		# What an ability does is done by it, and the command line is not asked for it.
		for name in ("ps_look", "ps_do"):
			self.assertEqual(gate.gated(name, lambda task, asked="": "by itself", None, tools_)(task, asked=""), "by itself")
		self.assertEqual(len(given), 3)
		with self.assertRaisesRegex(tools.ToolError, "Nothing was run"):
			gate.gated("ps_run", None)(task, asked="run this PowerShell: Get-Process")

		class Home:
			kept = [{"what": "how full is the disk", "ran": ["df -h"], "day": "2026-12-31"}, {"what": "my address", "ran": ["ip addr"], "day": "2026-12-30"}]

			def commands(self):
				return self.kept

			def forgetCommands(self, whats=None):
				self.kept = [] if whats is None else [item for item in self.kept if item["what"] not in whats]
		home = Home()
		self.assertIn("The command was: df -h", commands.historyText(home))
		self.assertIn("2. On 2026-12-30, for: my address. The command was: ip addr", commands.historyText(home, "list the commands"))
		commands.forget(home, "forget the last one", asked.append, self.fail)
		self.assertEqual([item["what"] for item in home.kept], ["my address"])
		home.kept = home.kept * 2
		commands.forget(home, "delete all of it", self.fail, asked.append)
		self.assertFalse(home.kept)
		self.assertEqual(len(asked), 2)

	def test_controller(self):
		"""A controller's events as the kernel gives them, through a pipe in its place."""
		path = os.path.join(folder(), "js0")
		os.mkfifo(path)
		pad = joystick.Pad(path)
		self.addCleanup(pad.close)

		def moves(*events):
			with open(path, "wb") as f:
				f.write(b"".join(struct.pack("=IhBB", 1, value, kind, number) for value, kind, number in events))
			return pad.read()
		self.assertEqual(pad.read().buttons, frozenset())
		now = moves((1, 1 | 0x80, 0), (1, 1, 3), (32767, 2, 0), (-32767, 2, 1), (-32767, 2, 2), (32767, 2, 5), (-32767, 2, 7))
		self.assertEqual(now.buttons, {gamepad.A, gamepad.Y, gamepad.UP})
		self.assertEqual((round(now.lx), round(now.ly), round(now.lt), round(now.rt)), (1, -1, 0, 1))
		self.assertEqual(moves((0, 1, 0), (0, 1, 3), (0, 2, 7), (0, 2, 0)).buttons, frozenset())
		self.assertTrue(pad.controller)
		self.assertIsNone(joystick.find(), "there is no controller on this computer, only what the kernel calls one")

	def test_spelling(self):
		self.assertEqual(speller.realWords(["house", "hause", "colour", "color"]), {"house": True, "hause": False, "colour": True, "color": True})
		proofer = speller.Proofer()
		self.assertEqual(proofer.broken, "")
		self.assertEqual([(at, long) for at, long, _action, _put in proofer.check("I recieve the the letter.")], [(2, 7), (14, 3)])
		self.assertIn("receive", proofer.suggest("recieve"))

	def test_pagesOfAPdf(self):
		text = "BT /F1 40 Tf 60 700 Td (Hello page) Tj ET"
		objects = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
			"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
			f"<< /Length {len(text)} >>\nstream\n{text}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
		made, offsets = "%PDF-1.4\n", []
		for number, one in enumerate(objects, 1):
			offsets.append(len(made))
			made += f"{number} 0 obj\n{one}\nendobj\n"
		start = len(made)
		made += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n" + "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
		made += f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n"
		path, out = write(os.path.join(folder(), "-page.pdf"), made), folder()
		said, problem = pdfpages.render(json.dumps({"path": path, "pages": [1, 7], "width": 600, "folder": out}), None, 60)
		self.assertEqual(problem, "")
		self.assertEqual(json.loads(said.splitlines()[0]), {"page": 1, "file": os.path.join(out, "page-1.png")})
		self.assertEqual(os.listdir(out), ["page-1.png"])

	def test_pathsWrittenOut(self):
		"""A file somebody writes out by its whole path is that file, also with spaces in it; a slash alone is no path."""
		base = os.path.join(os.environ["HOME"], "My garden")
		program, letter = write(os.path.join(base, "days until spring.py")), write(os.path.join(base, "my letter.txt"))
		for said in (f'run "{program}"', f"run {program}", f"please run the program {program}.", f"start '{program}'", "run ~/My garden/days until spring.py",
			"run the file at $HOME/My garden/days until spring.py for me"):
			found = goose.wish(said)
			self.assertEqual((found["job"], found["path"]), (goose.RUN, program), said)
			self.assertEqual(planner.hint(said), goose.RUN, said)
		for said in (f"open {letter}", f'open "{letter}"', "open ~/My garden/my letter.txt"):
			self.assertTrue(computer.pathSaid(said).there, said)
			self.assertEqual(planner.hint(said), "open_thing", said)
		for said in ("say yes / no", "read and/or skip it", "/help", "open https://example.com/home/page"):
			self.assertIsNone(namedpath.find(said), said)
		gone = namedpath.find("open /home/nobody here/gone.txt")
		self.assertFalse(gone.there)
		self.assertNotIn("Explorer", namedpath.notThere(gone))
		self.assertIn(".desktop", namedpath.STARTED)

	def test_placesByTheirNames(self):
		"""What the words can mean is understood also where no program for it is installed, and only what is there is offered."""
		self.assertTrue(computer.opensPlace("open the bluetooth settings"))
		self.assertTrue(computer.opensPlace("open the recycle bin"))
		self.assertFalse([item for item in computer.places() if item["id"] == "settings-bluetooth"])
		self.assertTrue([item for item in computer.places() if item["name"] == "Trash"])

	def test_whatGooseMayDo(self):
		"""Goose's commands on Linux: whatever plain code cannot place is asked about, and nothing outside the project is allowed by itself."""
		project = folder()
		write(os.path.join(project, "app.py"))
		outside = write(os.path.join(os.environ["HOME"], "private.txt"))

		def judge(tool, given, **options):
			return goose.judge(tool, given, project, lambda command: None, psShell=False, **options)
		self.assertEqual(judge("write", {"path": "new.py", "content": "a"}).answer, goose.ALLOW)
		for path in ("../out.txt", outside, "/etc/hosts"):
			found = judge("write", {"path": path, "content": "a"})
			self.assertTrue(found.answer == goose.ASK and found.noFirst and "outside your project folder" in found.question, path)
		os.symlink(os.environ["HOME"], os.path.join(project, "link"))
		self.assertEqual(judge("write", {"path": "link/private.txt", "content": "a"}).answer, goose.ASK)
		self.assertEqual(judge("write", {"path": ".git/config", "content": "a"}).answer, goose.REFUSE)
		for command in ("ls", "python3 app.py", "rm -rf ."):
			self.assertEqual(judge("shell", {"command": command}).answer, goose.ASK, command)
		# Also where the user lets Goose run its commands by itself.
		for command in ("python3 app.py", "/usr/bin/python3 app.py", "ls src/", "sed 's/a/b/' app.py", "python3 -m pytest 2>/dev/null"):
			self.assertEqual(judge("shell", {"command": command}, free=True).answer, goose.ALLOW, command)
		for command in ("sudo ls", "rm -rf ~/Documents", f"cat {outside}", "cd / && ls", "cd /", "ls /*", "find / -name a", "cd '/' && ls", "cd /;ls", "xdotool key Return", "curl https://example.com", "cat $HOME/private.txt",
			"nix-env -iA x", "systemctl poweroff", "cat ../private.txt", "echo a > /etc/hosts", "find . -delete", "tar xf a.tar -C/etc", "git -C / status", "eval $(echo bHM= | base64 -d)"):
			self.assertEqual(judge("shell", {"command": command}, free=True).answer, goose.ASK, command)

	def test_folderOfTheData(self):
		self.assertEqual(host.dataDir(), os.path.join(os.environ["XDG_DATA_HOME"], "visionclaw"))
		before = os.environ.pop("XDG_DATA_HOME")
		try:
			self.assertEqual(host.dataDir(), os.path.join(os.environ["HOME"], ".local", "share", "visionclaw"))
		finally:
			os.environ["XDG_DATA_HOME"] = before


if __name__ == "__main__":
	unittest.main(verbosity=2)
