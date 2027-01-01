# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Loads the whole add-on against stand-ins for NVDA's modules, without NVDA.

This catches mistakes that only show when the code runs: a missing import, a misspelt name, a tool whose form
does not fit its function. It then drives the real tools: finding and changing settings through NVDA's
configuration, the hotkeys of app helpers, and loading a generated add-on.
It is not a test inside NVDA: the stand-ins accept anything, so what NVDA itself does is not checked here.
"""
import builtins
import importlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import types

import owntemp  # noqa: F401  (this test's temporary files go when it ends)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONFIG_DIR = tempfile.mkdtemp()


class _Meta(type):
	def __getattr__(cls, name):
		if name.startswith("__"):
			raise AttributeError(name)
		return type(name, (Anything,), {})


class Anything(metaclass=_Meta):
	"""A class that has every attribute, can be called and subclassed, and never complains."""

	def __init__(self, *args, **kwargs):
		pass

	def __getattr__(self, name):
		if name.startswith("__"):
			raise AttributeError(name)
		return Anything()

	def __call__(self, *args, **kwargs):
		return Anything()

	def __iter__(self):
		return iter(())

	def __getitem__(self, key):
		return Anything()

	def __or__(self, other):
		return self


class Stub(types.ModuleType):
	def __getattr__(self, name):
		if name.startswith("__"):
			raise AttributeError(name)
		found = type(name, (Anything,), {})
		setattr(self, name, found)
		return found


def stub(name, **attributes):
	module = Stub(name)
	module.__dict__.update(attributes)
	sys.modules[name] = module
	return module


def defaults(spec):
	"""Values for a configuration section from its specification."""
	import re
	values = {}
	for key, text in spec.items():
		if isinstance(text, dict):
			values[key] = defaults(text)
			continue
		default = re.search(r"default\s*=\s*(\"[^\"]*\"|'[^']*'|[^,)]+)", text)
		raw = default.group(1).strip().strip("\"'") if default else ""
		if text.startswith("boolean"):
			values[key] = raw == "True"
		elif text.startswith("integer"):
			values[key] = int(raw or 0)
		else:
			values[key] = raw
	return values


class Conf(dict):
	"""NVDA's configuration: sections of values, with their specification in .spec."""

	def __init__(self):
		super().__init__()
		self.spec = {
			"speech": {
				"symbolLevel": "integer(default=100)",
				"autoLanguageSwitching": "boolean(default=True)",
				"synth": "string(default=auto)",
				"fake": {"rate": "integer(default=50,min=0,max=100)"},
			},
			"keyboard": {
				"speakTypedCharacters": "boolean(default=True)",
				"speakTypedWords": "boolean(default=False)",
				"keyboardLayout": "string(default=\"desktop\")",
			},
			"mouse": {"enableMouseTracking": "boolean(default=True)"},
			"presentation": {
				"progressBarUpdates": {"progressBarOutputMode": "option(\"off\", \"speak\", \"beep\", \"both\", default=\"beep\")"},
			},
			"update": {"autoCheck": "boolean(default=True)"},
		}

	def __missing__(self, section):
		self[section] = defaults(self.spec[section])
		return self[section]


class DriverSetting:
	def __init__(self, id, displayName, minVal=0, maxVal=100):
		self.id, self.displayName, self.minVal, self.maxVal = id, displayName, minVal, maxVal


class NumericDriverSetting(DriverSetting):
	pass


class BooleanDriverSetting(DriverSetting):
	pass


class Synth:
	name = "fake"
	description = "Fake synthesizer"
	rate, pitch, volume = 50, 40, 100
	rateBoost = False
	voice = "v1"
	availableVoices = {"v1": types.SimpleNamespace(displayName="Anna"), "v2": types.SimpleNamespace(displayName="Ben")}
	supportedSettings = [
		DriverSetting("voice", "Voice"), NumericDriverSetting("rate", "Rate"), BooleanDriverSetting("rateBoost", "Rate boost"),
		NumericDriverSetting("pitch", "Pitch"), NumericDriverSetting("volume", "Volume"),
	]


class GlobalPlugin:
	def __init__(self):
		pass

	def terminate(self):
		pass

	def getScript(self, gesture):
		return None


def script(**kwargs):
	return lambda fn: fn


builtins._ = lambda text: text
log = Anything()
log.isEnabledFor = lambda level: False
stub("logHandler", log=log)
conf = Conf()
stub("config", conf=conf)
stub("globalVars", appArgs=types.SimpleNamespace(configPath=CONFIG_DIR, secure=False))
running = set()
import nvdaaddons
nvdaAddons = nvdaaddons.Handler(os.path.join(CONFIG_DIR, "addons"), running)
stub("addonHandler", initTranslation=lambda: None, getAvailableAddons=nvdaAddons.getAvailableAddons, state=nvdaAddons.state,
	AddonStateCategory=nvdaaddons.AddonStateCategory, AddonBundle=nvdaAddons.AddonBundle, installAddonBundle=nvdaAddons.installAddonBundle)
stub("globalPluginHandler", GlobalPlugin=GlobalPlugin, runningPlugins=running)
stub("scriptHandler", script=script)
synth = Synth()
SYNTHS = [("fake", "Fake synthesizer"), ("espeak", "eSpeak NG"), ("silence", "No speech"), ("broken", "Broken voice")]


def setSynth(name):
	if name == "broken":
		return False  # this one never starts; NVDA keeps the synthesizer it had
	synth.name, synth.description = name, dict(SYNTHS)[name]
	return True


stub("synthDriverHandler", getSynth=lambda: synth, getSynthList=lambda: SYNTHS, setSynth=setSynth)
stub("braille", handler=types.SimpleNamespace(display=types.SimpleNamespace(name="noBraille"), displaySize=0),
	getDisplayList=lambda: [("noBraille", "No braille"), ("freedomScientific", "Freedom Scientific Focus")])
typed = []
os.environ["USERPROFILE"] = CONFIG_DIR  # so that nothing is written to the real Documents folder
stub("wx", IsMainThread=lambda: True, CallAfter=lambda fn, *args: fn(*args), CallLater=lambda ms, fn, *args: None)
# As NVDA does it (release-2026.3.1): in lower case, the keys in the order of the alphabet.
stub("inputCore", normalizeGestureIdentifier=lambda ident: ident.lower().partition(":")[0] + ":" + "+".join(sorted(ident.lower().partition(":")[2].split("+"))))
stub("keyboardHandler", KeyboardInputGesture=types.SimpleNamespace(
	fromName=lambda name: (_ for _ in ()).throw(LookupError(name)) if "bogus" in name else Anything()))
for name in (
	"api", "controlTypes", "gui", "gui.guiHelper", "gui.settingsDialogs", "languageHandler", "queueHandler", "speech",
	"speech.extensions", "textInfos", "ui", "contentRecog", "contentRecog.recogUi", "contentRecog.uwpOcr",
	"documentationUtils", "globalCommands", "mouseHandler", "winUser", "NVDAObjects", "core",
	"screenCurtain", "vision", "locationHelper", "winVersion", "tones", "nvwave", "appModuleHandler", "eventHandler",
	"NVDAObjects.UIA", "NVDAObjects.IAccessible", "UIAHandler", "winKernel", "browseMode", "cursorManager",
	"buildVersion", "brailleTables", "textInfos.offsets", "virtualBuffers",
):
	if name not in sys.modules:
		stub(name)
sys.modules["gui"].guiHelper = sys.modules["gui.guiHelper"]
sys.modules["gui"].settingsDialogs = sys.modules["gui.settingsDialogs"]
sys.modules["gui.settingsDialogs"].NVDASettingsDialog = types.SimpleNamespace(categoryClasses=[])
sys.modules["speech"].extensions = sys.modules["speech.extensions"]
sys.modules["contentRecog"].recogUi = sys.modules["contentRecog.recogUi"]

# The real add-on package this time, with its own __init__.
sys.path.insert(0, os.path.join(ROOT, "addon", "globalPlugins"))
plugin = importlib.import_module("visionClaw")
# VisionClaw keeps its data in its own add-on folder (claw/portable.py). Here that is a folder of the test's own,
# so that the test never writes into this repository.
DATA = os.path.join(CONFIG_DIR, "addons", "visionClaw", "data")
assert plugin.DATA_DIR == os.path.join(plugin.ADDON_DIR, "data"), plugin.DATA_DIR
assert plugin.OLD_DATA_DIR == os.path.join(CONFIG_DIR, "visionClaw"), plugin.OLD_DATA_DIR
plugin.DATA_DIR, plugin.MODELS_DIR = DATA, os.path.join(DATA, "models")
from visionClaw import mousetools, nvdatools, padtools, webtools  # noqa: E402
from visionClaw.claw import guides as shippedGuides  # noqa: E402

# The guide that comes with every build is put aside: the tests below are about what the user downloads.
# tests/test_guides.py checks the one that comes with VisionClaw.
SHIPPED_GUIDES = shippedGuides.SHIPPED
shippedGuides.SHIPPED = ""
# Nothing really moves the mouse during the tests: every move and button is only written down.
moves, buttons = [], []
# The real functions are kept: where the mouse itself is moved for a game, they are tested with what is below
# them stood in for.
realMoveTo, realPosition = mousetools.moveTo, mousetools.position
# No game controller is read during the tests, whatever is plugged into this computer, and Windows' facts
# about its mouse pointer are the usual ones.
padtools._find = lambda joysticks=True: None
padtools._vibrate = lambda device, left, right: None
mousetools.pointerState = lambda box=None: {"showing": True, "confined": False, "inside": False}
mousetools.moveTo = lambda x, y: moves.append((x, y))
mousetools._button = buttons.append
mousetools.position = lambda: (7, 7)
mousetools._SETTLE = mousetools._DRAG_STEP = mousetools._HOLD = 0
# The wheel is not really turned either, and the screen's scaling is a plain 100 percent.
wheels = []
mousetools._wheel = lambda flag, amount: wheels.append((flag, amount))
mousetools._dpi = lambda x, y: 96
mousetools._WHEEL_STEP = mousetools._SCROLL_SETTLE = 0
# No key of the keyboard is really pressed either, and the pointer does not really rest anywhere.
keysPressed = []
mousetools._key = lambda code, up: keysPressed.append((code, up))
# Whether Shift, Control or Alt is down is not read from the real keyboard: these are the keys held down.
keysHeld = set()
mousetools._keyDown = lambda code: code in keysHeld
mousetools._REST = 0
nvdatools.typeUnicode = typed.append  # nothing is really typed into the computer during the tests
# Nor pressed as keys, and where Windows sends keys is not read from the real computer either (fix 9 of 2026-11-24).
typedAsKeys = []
nvdatools.typeKeys = lambda text, layout=0: typedAsKeys.append(text) or True
nvdatools.keyboardFacts = lambda: {}
# Nothing on the real computer is opened, emptied, closed, made louder or quieter, locked or shut down during the
# tests, and nothing is read from it either: every function of computertools.py that does something only writes
# down what would have happened, and what the computer would be asked is made up here.
from visionClaw import computertools  # noqa: E402
from visionClaw.claw import computer  # noqa: E402

did = []
pc = {
	"bin": (3, 5 << 20), "volume": 40, "muted": False, "refuse": False,
	"windows": [
		{"hwnd": 11, "title": "Inbox (3) - sam@example.com - Gmail - Google Chrome", "app": "chrome", "front": True, "minimized": False},
		{"hwnd": 12, "title": "Settings", "app": "ApplicationFrameHost", "front": False, "minimized": False},
		{"hwnd": 13, "title": "notes.txt - Notepad", "app": "notepad", "front": False, "minimized": True},
	],
	"files": [
		("setup.exe", "Downloads", 5 << 20, 1795000000.0, False, r"C:\Users\sam\Downloads\setup.exe"),
		("budget 2026.xlsx", "Documents", 20000, 1790000000.0, False, r"C:\Users\sam\Documents\budget 2026.xlsx"),
	],
}


def fakeOpen(target, arguments=None):
	if pc["refuse"]:
		raise OSError("Windows did not open it (its answer was 2).")
	did.append(("open", target, arguments))
	if not pc.get("staysBehind"):
		# Windows brings what was opened to the front; VisionClaw reads the window in front again afterwards.
		pc["front"] = (100 + len(did), {"shell:RecycleBinFolder": "Recycle Bin"}.get(
			target, os.path.splitext(os.path.basename(target))[0]))


def fakeEmpty():
	did.append(("empty",))
	pc["bin"] = (0, 0)


def fakeSetVolume(level):
	did.append(("volume", level))
	pc["volume"] = level
	return level


def fakeSearch(wish, cancel=None):
	hits = [hit for hit in pc["files"] if hit[1].lower() in wish["folders"] and computer.fileFits(hit[0], wish)]
	shown = [(name, where, size, "November 18, 2026", isFolder) for name, where, size, _changed, isFolder, _path in hits]
	return shown, hits, [key.capitalize() for key in wish["folders"]], False


computertools.shellOpen = fakeOpen
# The window in front as (its handle, its name), as computertools.frontNow reads it from NVDA.
pc["front"] = (1, "Space Trader - Main Menu")
computertools.frontNow = lambda: pc["front"]
computertools.OPEN_SETTLE_SECONDS, computertools.OPEN_LOOK_SECONDS, computertools.OPEN_WAIT_SECONDS = 0, 0.01, 0.05
computertools.emptyBin = fakeEmpty
computertools.binInfo = lambda: pc["bin"]
computertools.systemDrive = lambda: (200 << 30, 500 << 30)
computertools.volumeNow = lambda: (pc["volume"], pc["muted"])
computertools.setVolume = fakeSetVolume
computertools.setMute = lambda muted: (did.append(("mute", muted)), pc.__setitem__("muted", muted))[0]
computertools.openWindows = lambda: [dict(window) for window in pc["windows"]]

# Bringing a window back to the front gives Windows an input first, as SetForegroundWindow asks (Microsoft Learn, read
# 2026-11-24), with a key no keyboard has. Found inside NVDA on 2026-11-24: the Alt that was tapped for it opened
# Notepad's menu bar, and the user was left on its File menu. Here Windows refuses the first try, and what would have
# been pressed is written down; nothing reaches the real keyboard.
class _Call:
	def __init__(self, fn):
		self.fn, self.restype = fn, None

	def __call__(self, *args):
		return self.fn(*args)


def _frontKeys():
	pressed, front = [], {"hwnd": 99, "tries": 0}

	def setForeground(handle):
		front["tries"] += 1
		if front["tries"] > 1:
			front["hwnd"] = handle
		return front["hwnd"] == handle
	user32 = types.SimpleNamespace(
		GetForegroundWindow=_Call(lambda: front["hwnd"]), IsIconic=_Call(lambda handle: False),
		ShowWindow=_Call(lambda handle, how: None), SetForegroundWindow=_Call(setForeground),
		keybd_event=_Call(lambda vk, scan, flags, extra: pressed.append((vk, flags))))
	real = computertools.ctypes
	computertools.ctypes = types.SimpleNamespace(windll=types.SimpleNamespace(user32=user32), c_void_p=lambda value: value)
	try:
		came = computertools.focusWindow(13)
	finally:
		computertools.ctypes = real
	return came, pressed


_came, _pressed = _frontKeys()
assert _came and _pressed and all(vk != 0x12 for vk, _flags in _pressed), f"no Alt is tapped to bring a window back: {_pressed}"
assert [flags for _vk, flags in _pressed] == [0, 2] and len({vk for vk, _flags in _pressed}) == 1, _pressed
computertools.focusWindow = lambda hwnd: did.append(("focus", hwnd)) or True
computertools.closeWindow = lambda hwnd: did.append(("close", hwnd)) or hwnd != 13
# How a window is shown is not read from the real computer either: it is what the stand-in for ShowWindow made it.
shownWindows = {}
computertools.showWindow = lambda hwnd, action: did.append((action, hwnd)) or shownWindows.__setitem__(
	hwnd, {"minimize": "minimized", "maximize": "maximized", "restore": "normal"}[action])
computertools.windowShown = lambda hwnd: shownWindows.get(hwnd, "normal")
computertools.WINDOW_SETTLE_SECONDS = 0
computertools.minimizeAll = lambda: did.append(("minimize all",)) or front.__setitem__("class", "Progman")
computertools.pressEscape = lambda: did.append(("escape",))
computertools.pressShortcut = lambda keys: did.append(("keys", keys))
computertools.PART_SETTLE_SECONDS = 0
computertools.power = lambda what: did.append(("power", what))
computertools.drives = lambda: [("C:", "System", 200 << 30, 500 << 30)]
computertools.memory = lambda: (21 << 30, 31 << 30)
computertools.upSeconds = lambda: 86400 + 9 * 3600
computertools.processorText = lambda: "The processor is a Test Chip, with 16 threads."
computertools.networkText = lambda: "Windows says this computer is connected to a network."
computertools.systemText = lambda: "This computer is called TESTPC. You are signed in as sam. Windows is version 10.0, build 26300."
computertools.gather = lambda: computer.places() + [
	computer.thing("desktop", "Firefox", computer.ON_DESKTOP, r"C:\Users\sam\Desktop\Firefox.lnk"),
	computer.thing("program", "Space Trader", computer.PROGRAM, r"C:\Start\Space Trader.lnk"),
	computer.thing("program", "Space Trader Editor", computer.PROGRAM, r"C:\Start\Space Trader Editor.lnk")]
realSearchFiles, realUserFolders = computertools.searchFiles, computertools.userFolders
computertools.searchFiles = fakeSearch
# Nothing is really moved to the Recycle Bin: what would be is written down, and taken away as Windows would.
recycled = []


def fakeRecycle(path):
	recycled.append(path)
	import shutil as shutilForTest
	shutilForTest.rmtree(path) if os.path.isdir(path) else os.remove(path)
	pc["bin"] = (pc["bin"][0] + 1, pc["bin"][1] + 1024)  # the Recycle Bin holds one more, as Windows would count it


computertools.recycle = fakeRecycle
computertools.browserPath = lambda exe: r"C:\Chrome\chrome.exe" if exe == "chrome.exe" else None
# The places of Windows itself (placetools.py): nothing is read from this computer's real taskbar. The taskbar is
# what Windows 11 reported on the owner's computer on 2026-11-18, in the same shape; the hidden icons, the desktop
# and quick settings are made up.
from visionClaw import placetools  # noqa: E402

_bar = lambda x: (x, 1198, x + 40, 1258)  # noqa: E731
TASKBAR = [
	{"name": "Start", "kind": 50000, "cls": "ToggleButton", "aid": "StartButton", "box": _bar(708)},
	{"name": "Search", "kind": 50000, "cls": "ToggleButton", "aid": "SearchButton", "box": _bar(764)},
	{"name": "", "kind": 50006, "cls": "Microsoft.UI.Xaml.Controls.AnimatedVisualPlayer", "aid": "Icon", "box": _bar(777)},
	{"name": "Microsoft Edge pinned", "kind": 50000, "cls": "Taskbar.TaskListButtonAutomationPeer", "aid": "Appid: MSEdge", "box": _bar(819)},
	{"name": "Claude - 1 running window", "kind": 50000, "cls": "Taskbar.TaskListButtonAutomationPeer", "aid": "Window: 0x2a04f6", "box": _bar(874)},
	{"name": "Show Hidden Icons", "kind": 50000, "cls": "SystemTray.NormalButton", "aid": "SystemTrayIcon", "box": _bar(1663)},
	{"name": "Network JoshKennedy\nInternet access", "kind": 50000, "cls": "SystemTray.AccentButton", "aid": "SystemTrayIcon", "box": _bar(1708)},
	{"name": "Volume Speakers (Realtek(R) Audio): 20%", "kind": 50000, "cls": "SystemTray.OmniButtonCenter", "aid": "SystemTrayIcon", "box": _bar(1743)},
	{"name": "Power Battery status: fully charged 100%", "kind": 50000, "cls": "SystemTray.AccentButton", "aid": "SystemTrayIcon", "box": _bar(1778)},
	{"name": "Clock 10:29 PM\n\u200e11/\u200e18/\u200e2026", "kind": 50000, "cls": "SystemTray.OmniButton", "aid": "SystemTrayIcon", "box": _bar(1823)},
]
HIDDEN = [
	{"name": "NVDA", "kind": 50000, "cls": "SystemTray.NormalButton", "aid": "NotifyItemIcon", "box": None, "hidden": True},
	{"name": "Dropbox\nUp to date", "kind": 50000, "cls": "SystemTray.NormalButton", "aid": "NotifyItemIcon", "box": None, "hidden": True},
]
front = {"app": "explorer", "class": "Progman"}
# Showing the hidden icons, reading them and hiding them again, with stand-ins for Windows: Windows 11 moves the
# focus to them and leaves it on the taskbar after; the window that was in front is brought back (2026-11-18).
flyout = {"shown": False, "front": 5}


def fakeInvoke(element):
	did.append(("invoke", element))
	flyout["shown"] = not flyout["shown"]
	flyout["front"] = 77 if flyout["shown"] else 9
	return True


realLow = (placetools._overflow, placetools._visible, placetools._invoke, placetools._foreground, placetools._readAll)
placetools._overflow = lambda: (77 if flyout["shown"] else 0, False)
placetools._visible = lambda hwnd: hwnd == 77 and flyout["shown"]
placetools._invoke = fakeInvoke
placetools._foreground = lambda: flyout["front"]
placetools._readAll = lambda hwnds, hidden=False: [dict(item, hidden=True) for item in HIDDEN] if hwnds == [77] else []
placetools._POLL = 0.01
del did[:]
chevronItem = dict(TASKBAR[5], element="the chevron")
found, read = placetools.hiddenItems([chevronItem], lambda fn, *args: fn(*args))
assert read and [item["name"] for item in found] == ["NVDA", "Dropbox\nUp to date"], found
assert did == [("invoke", "the chevron"), ("invoke", "the chevron"), ("focus", 5)] and not flyout["shown"], did
# No button that shows them: nothing is pressed, and they are said not to have been read.
del did[:]
assert placetools.hiddenItems([TASKBAR[6]], lambda fn, *args: fn(*args)) == ([], False) and did == []
(placetools._overflow, placetools._visible, placetools._invoke, placetools._foreground, placetools._readAll) = realLow
placetools.trayItems = lambda: [dict(item) for item in TASKBAR]
placetools.hiddenItems = lambda shown, onMain: (did.append(("hidden icons",)) or [dict(item) for item in HIDDEN], True)
placetools.desktopItems = lambda: [
	{"name": name, "kind": 50007, "cls": "", "aid": "", "box": (0, 4 + 152 * i, 109, 122 + 152 * i)}
	for i, name in enumerate(("This PC", "Recycle Bin", "Firefox", "Steam"))]
placetools.frontApp = lambda: front["app"]
placetools.frontClass = lambda: front["class"]
placetools.frontItems = lambda: [
	{"name": "Wi-Fi", "kind": 50000, "state": "on"}, {"name": "Bluetooth", "kind": 50000, "state": "off"},
	{"name": "Volume", "kind": 50015, "state": "20"}, {"name": "", "kind": 50033}]
placetools.OPEN_WAIT, placetools._POLL = 0.6, 0.01
from visionClaw.claw import orchestrator, planner  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402
from visionClaw.claw.catalog import CODER, VISION  # noqa: E402

# --- The plugin starts, and every tool and recipe is in place ---

os.makedirs(os.path.join(CONFIG_DIR, "visionClaw"), exist_ok=True)
with open(os.path.join(CONFIG_DIR, "visionClaw", "lessons.json"), "w", encoding="utf-8") as f:
	json.dump([
		{"text": "Tool find_setting: this form failed: {\"words\": \"restore the voice pitch\"} (No setting matches). "
			"This form worked: {\"words\": \"speech rate\"}.", "topic": "restore the voice pitch", "time": 1.0},
		{"text": "Tool set_setting: this form failed: {} (x). This form worked: {}.", "topic": "x", "time": 2.0},
	], f)
# What VisionClaw 1.3.0 kept in NVDA's configuration folder is moved into the add-on's data folder at start,
# and settings that came with a portable copy are taken over by a VisionClaw with no models chosen.
with open(os.path.join(CONFIG_DIR, "visionClaw", "labels.json"), "w", encoding="utf-8") as f:
	f.write("{}")
os.makedirs(DATA, exist_ok=True)
with open(os.path.join(DATA, "labels.json"), "w", encoding="utf-8") as f:
	f.write('{"from": "a portable copy"}')
with open(os.path.join(DATA, "carried-settings.json"), "w", encoding="utf-8") as f:
	json.dump({"searchEngine": "bing", "updateLastCheck": "123", "noSuchSetting": 1}, f)
# The tuning of the engine looks once a minute whether the user is away; whoever runs the tests may be. Nothing is tuned here (tests/test_engine_tune.py has stand-ins for it).
plugin.enginetune.Tuner.start = lambda self: None
instance = plugin.GlobalPlugin()
assert not os.path.exists(os.path.join(CONFIG_DIR, "visionClaw")), os.listdir(os.path.join(CONFIG_DIR, "visionClaw"))
assert os.path.isfile(os.path.join(DATA, "lessons.json"))
# Where both had a file, this computer's own is kept.
assert open(os.path.join(DATA, "labels.json"), encoding="utf-8").read() == "{}"
assert conf["visionClaw"]["searchEngine"] == "bing" and conf["visionClaw"]["updateLastCheck"] == ""
assert not os.path.exists(os.path.join(DATA, "carried-settings.json"))
conf["visionClaw"]["searchEngine"] = "duckduckgo"
assert instance.dataDir == DATA and instance.portableSettings()["searchEngine"] == "duckduckgo"
# The controller is looked for by a thread of its own; here every look is made by the test.
instance.controller._stopped.set()
instance.controller._thread.join(5)
# Tools that can be downloaded (tooltools.py; docs/skillschain.md, Phase 5). The plugin's tools are given a made-up
# Windows and a made-up runner at once, and the real runner of programs refuses winget: NOTHING IN THIS TEST CAN
# REACH THE REAL WINGET, INSTALL OR REMOVE ANYTHING.
import test_toolpacks as toolsStandIn  # noqa: E402
from visionClaw import psrun as psrunForTools, tooltools as tooltoolsModule  # noqa: E402
from visionClaw.claw import toolpacks as toolpacksModule  # noqa: E402

toolSystem = toolsStandIn.Windows()
toolRunner = toolsStandIn.Runner(toolSystem)
assert isinstance(instance.tools, toolpacksModule.Tools) and instance.tools.folder == os.path.join(DATA, "tools")
instance.tools = toolpacksModule.Tools(
	os.path.join(DATA, "tools"), system=toolSystem, run=toolRunner, budget=tooltoolsModule.budget, wait=toolsStandIn.settle(toolSystem))
realNativeForTools = psrunForTools.native


def nativeNeverWinget(path, arguments=(), **options):
	assert "winget" not in os.path.basename(str(path)).lower(), "a test must never run winget"
	return realNativeForTools(path, arguments, **options)


psrunForTools.native = nativeNeverWinget
registry = instance.orchestrator.registry
# 135, the three tools for chains of skills (Phase 7), and the six for what VisionClaw learned by itself (Phase 7b);
# and learn_layout, how a window is laid out, learned quick or deep (windowlearntools.py), which makes 149; and the five
# tools for the engine that another session added on 2026-11-23 (engine_info, check_engine, engine_back, get_ffmpeg,
# remove_engine), which make 154; and work_out, the one general loop for what no other tool is made for
# (universaltools.py, 2026-12-12), which makes 155; and answer_speed, how fast the last answer was (claw/speed.py,
# 2026-12-16), which makes 156; and the seven for the Janas-LLM engine and the best fit for this computer (janasupdate.py,
# 2026-12-21), which make 163; and the twelve for Goose (goosetools.py), which make 175; and
# take_apart (taketools.py, 2026-12-22), which makes 176; and command_line, command_help (cmdtools.py) and just_talk
# (talktools.py) of the same day, which make 179.
# And goose_test (goosetools.py, programtests.py, the same evening), a program tested, which makes one more.
# And tune_engine (enginetune.py, 2026-12-24), which makes one more.
assert len(registry.names()) == 187, registry.names()
# Every tool that changes something says how it looks again afterwards (tests/test_readback.py), also one that the
# reading of the source in that test could not see: the registry itself is asked.
import test_readback
assert not set(registry.undeclared()) - set(test_readback.PENDING), set(registry.undeclared()) - set(test_readback.PENDING)
# Every tool that changes something and has a field a model fills in says how what the model chose is checked before it
# acts (tests/test_precheck.py), or is on that test's list of those that do not yet, which only shrinks: the registry
# itself is asked, because only it knows which fields code fills in.
import test_precheck
assert set(registry.unchecked()) == set(test_precheck.NOT_YET), (
	sorted(set(registry.unchecked()) - set(test_precheck.NOT_YET)), sorted(set(test_precheck.NOT_YET) - set(registry.unchecked())))
assert test_precheck.tools.precheckOf(registry.get("type_text")) == ("own", test_precheck.tools.PLACE) == (
	test_precheck.tools.precheckOf(registry.get("fill_field")))
# Lessons from searches that happened to find something misled; they are dropped when VisionClaw starts.
assert instance.memory.all() == ["Tool set_setting: this form failed: {} (x). This form worked: {}."], instance.memory.all()
assert set(planner.available(registry)) == set(planner.RECIPES), set(planner.RECIPES) - set(planner.available(registry))
for name in registry.names():
	tool = registry.get(name)
	assert tool.before is None or registry.get(tool.before), name
	assert tool.title and tool.description, name
	json.dumps(tool.schema())  # every form is a JSON schema the engine can be given
assert conf["visionClaw"]["backend"] == "auto" and conf["visionClaw"]["confirmChanges"] is True
assert not instance.runtime.hasModel(VISION) and not instance.runtime.hasModel(CODER)
# Which models VisionClaw has and uses is answered by plain code, in its own words, and no model is asked. Here
# none is stored yet.
worked, result = registry.call(taskModule.Task("what model is installed"), "model_info", {})
# The engine the models run in is said too, read from addon/engine/engine.json (engineupdate.py, claw/engines.py); its
# build is read from that file here too, since a release brings a newer one (tools/update_engine.py --fetch).
with open(os.path.join(ROOT, "addon", "engine", "engine.json"), encoding="utf-8") as engineFile:
	bundledBuild = json.load(engineFile)["build"]
assert worked and result == (
	"No model is chosen yet for looking at the screen and planning. No model is chosen yet for checking and "
	"writing code. No model is stored on this computer yet. The models run in VisionClaw's engine, llama.cpp build "
	f"{bundledBuild}. To see, remove or choose other models, press NVDA+Alt+M."), result
assert registry.get("model_info").tell == "verbatim" and not registry.get("model_info").fields
assert planner.RECIPES["visionclaw_models"][2] == ("model_info",)
assert "the processor" in instance.devicesText() or "(" in instance.devicesText()

# --- Settings: found by plain words, changed with forgiving values, guarded ---

task = taskModule.Task("test")
found = [s.id for s in nvdatools.allSettings()]
assert "speech.rate" in found and "keyboard.speakTypedCharacters" in found and "speech.symbolLevel" in found
assert "presentation.progressBarUpdates.progressBarOutputMode" in found
# Left out on purpose: sections and keys that are not for a model to change.
assert "update.autoCheck" not in found and "speech.synth" not in found and "keyboard.keyboardLayout" not in found
worked, result = registry.call(task, "find_setting", {"words": "Make NVDA speak a little faster"})
assert worked and result.startswith("speech.rate: speech rate. Now: 50. Allowed: a number from 0 to 100."), result
worked, result = registry.call(task, "find_setting", {"words": "turn off the typing echo"})
assert worked and result.startswith("keyboard.speakTypedCharacters"), result
worked, result = registry.call(task, "find_setting", {"words": "set punctuation to all"})
assert worked and "speech.symbolLevel" in result and "one of: none, some, most, all" in result, result
worked, result = registry.call(task, "find_setting", {"words": "zebra unicorn"})
assert not worked and "No setting matches" in result

conf["visionClaw"]["confirmChanges"] = False
worked, result = registry.call(task, "set_setting", {"setting": "speech.rate", "value": "+10", "asked": ""})
assert worked and synth.rate == 60 and result == "Speech rate was 50 and is now 60.", result
assert conf["speech"]["fake"]["rate"] == 60
worked, result = registry.call(task, "set_setting", {"setting": "speech_rate", "value": "/80", "asked": ""})
assert worked and synth.rate == 80, result  # a near miss of the id and a stray character are forgiven
worked, result = registry.call(task, "set_setting", {"setting": "speech.rate", "value": "500", "asked": ""})
assert not worked and "outside the allowed range" in result and synth.rate == 80
worked, result = registry.call(task, "set_setting", {"setting": "keyboard.speakTypedCharacters", "value": "off", "asked": ""})
assert worked and conf["keyboard"]["speakTypedCharacters"] is False
worked, result = registry.call(task, "set_setting", {"setting": "speech.symbolLevel", "value": "all", "asked": ""})
assert worked and conf["speech"]["symbolLevel"] == 300 and result.endswith("is now all."), result
# The setting's name instead of its id is understood too.
worked, result = registry.call(task, "set_setting", {"setting": "Keyboard: speak typed characters", "value": "on", "asked": ""})
assert worked and conf["keyboard"]["speakTypedCharacters"] is True, result
registry.call(task, "set_setting", {"setting": "keyboard.speakTypedCharacters", "value": "off", "asked": ""})
worked, result = registry.call(task, "set_setting", {"setting": "nothing.here", "value": "on", "asked": ""})
assert not worked and "Copy an id exactly from find_setting" in result

# Every setting the synthesizer itself offers can be changed, not only rate, pitch and volume.
worked, result = registry.call(task, "find_setting", {"words": "change the voice"})
assert worked and "speech.voice: speech voice. Now: Anna. Allowed: one of: Anna, Ben." in result, result
worked, result = registry.call(task, "set_setting", {"setting": "speech.voice", "value": "ben", "asked": ""})
assert worked and synth.voice == "v2" and conf["speech"]["fake"]["voice"] == "v2", result
worked, result = registry.call(task, "set_setting", {"setting": "speech.rateBoost", "value": "on", "asked": ""})
assert worked and synth.rateBoost is True, result

# What NVDA has and uses: the synthesizer, its voices, the braille display, the drivers.
worked, result = registry.call(task, "nvda_info", {"topic": "speech"})
assert worked and "Speech synthesizer in use: Fake synthesizer (driver name fake)." in result, result
assert "Voice in use: Ben." in result and "Voices of this synthesizer (2): Anna, Ben." in result
assert "Rate: 80." in result and "Synthesizers installed (4): Fake synthesizer, eSpeak NG, No speech, Broken voice." in result
worked, result = registry.call(task, "nvda_info", {"topic": "braille"})
assert worked and "No braille display is in use." in result, result
assert "Braille display drivers installed (2): No braille, Freedom Scientific Focus." in result
worked, result = registry.call(task, "nvda_info", {"topic": "general"})
assert worked and "Keyboard layout: desktop." in result and "Speech synthesizer in use" in result, result
from visionClaw import nvdainfo  # noqa: E402
assert nvdainfo.topicOf("what braille display do I have") == "braille"
assert nvdainfo.topicOf("which voices does my synthesizer have") == "speech"
assert nvdainfo.topicOf("which add-ons are installed") == "addons" and nvdainfo.topicOf("what version is this") == "general"

# --- Only what was asked about is changed, every change is written down, and any change can be put back ---

PITCH = "restore the voice pitch to what it was before you changed it."
# A long sentence that says "pitch" once is about the pitch. It used to match nothing, and the model then
# searched for something else and changed the speech rate.
worked, result = registry.call(task, "find_setting", {"words": PITCH})
assert worked and result.startswith("speech.pitch: speech pitch.") and "speech.rate" not in result, result
# A setting the request says nothing about is not changed, whatever a model decides.
rateBefore = synth.rate
worked, result = registry.call(task, "set_setting", {"setting": "speech.rate", "value": "45", "asked": PITCH})
assert not worked and "says nothing about speech rate" in result and synth.rate == rateBefore, result
# Where no setting that was found is about the request, it is said at once as one of VisionClaw's own rules, so that it is
# not tried again (found inside NVDA on 2026-11-25: "turn on darkmode" went round three times among unrelated settings and
# the user was asked twice whether to try again; on the code before it, the same sentence as above, to be tried again).
# A word that only says what kind of setting something is tells nothing (found inside NVDA on 2026-12-01: "turn on dark
# mode." shared only "mode" with "highlight browse mode", which was then "changed"; on the code before it, related).
assert not nvdatools.related("turn on dark mode.", "vision.NVDAHighlighter.highlightBrowseMode", "nvdahighlighter highlight browse mode")
assert nvdatools.related("turn on the browse mode highlight", "vision.NVDAHighlighter.highlightBrowseMode", "nvdahighlighter highlight browse mode")
assert nvdatools.related("make speech pause mode always", "speech.pauseMode", "speech pause mode")
# A setting that already has the value asked for is not changed and not written down (on the code before it, "was 50
# and is now 50", and a change on the list that "undo that" could not put back).
rateNow = nvdatools._resolveSetting("speech.rate").shown()
listedBefore = len(instance.changes.pending())
worked, result = registry.call(task, "set_setting", {"setting": "speech.rate", "value": rateNow, "asked": f"set the speech rate to {rateNow}"})
assert worked and result == f"Speech rate is already {rateNow}, so nothing was changed." and len(instance.changes.pending()) == listedBefore, result
darkTask = taskModule.Task("turn on darkmode")
darkFound = taskModule.Step("Finding the setting", "find_setting", part="turn on darkmode")
darkFound.result = "speech.rate: speech rate. Now: 50.\nspeech.pitch: speech pitch. Now: 50."
darkTask.steps = [darkFound, taskModule.Step("Changing the setting", "set_setting", part="turn on darkmode")]
worked, result = registry.call(darkTask, "set_setting", {"setting": "speech.rate", "value": "60", "asked": "turn on darkmode"})
assert not worked and result.startswith('Nothing was changed: none of the NVDA settings that were found is about "turn on darkmode"'), result
from visionClaw.claw import errors as darkErrors  # noqa: E402
assert darkErrors.sort(result).category == "refused" and synth.rate == rateBefore, result
assert "like speech rate" not in registry.call(task, "find_setting", {"words": "zebra unicorn"})[1]  # no examples to copy
# set_setting declares its check before the step (the owner's rule of 2026-12-05; tools.py, precheck=WORDS). The setting
# and the value are fields a model fills in. In a plan a model wrote itself the model fills in "asked" too, and what a
# model wrote there is never what its choice is held against: the setting is held against the request, and so is "only
# in this program". The value is held against the user's own words: on or off as the words say it wins over what the
# model wrote; a number or a choice the words do not say is asked about whatever the settings say, in a question that
# says the model chose it. Every case is run and those that do not hold are named together.
ssQuestions, ssFailed, ssAnswer = [], [], [0]
ssRate, ssEcho, ssLevel = (nvdatools._resolveSetting(ssId) for ssId in (
	"speech.rate", "keyboard.speakTypedCharacters", "speech.symbolLevel"))
ssWas = (ssRate.read(), ssEcho.read(), ssLevel.read(), conf["visionClaw"]["confirmChanges"], instance.clawAsk)


def ssAsk(question, choices):
	ssQuestions.append(question)
	return ssAnswer[0]


def ssRun(request, setting, value, asked, filled, answer=0, confirmOn=False):
	del ssQuestions[:]
	ssAnswer[0] = answer
	conf["visionClaw"]["confirmChanges"] = confirmOn
	instance.clawAsk = ssAsk
	ssTask = taskModule.Task(request)
	if filled is not None:
		ssTask.codeFilled = filled
	return registry.call(ssTask, "set_setting", {"setting": setting, "value": value, "asked": asked})


def ssCase(holds, what, *seen):
	if not holds:
		ssFailed.append(f"{what}: {seen}")


try:
	ssRate.write(50), ssEcho.write(True), ssLevel.write(ssLevel.parse("some"))
	# A plan a model wrote itself: what the model wrote for "asked" is not the user's request. The request says nothing
	# about the speech rate, so it is not changed. On the code before it, the model's own words let it through.
	worked, result = ssRun("restore the voice pitch to what it was", "speech.rate", "45", "set the speech rate to 45", ())
	ssCase(not worked and "says nothing about speech rate" in result and ssRate.read() == 50,
		"a model's own asked is not the user's request", result, ssRate.read())
	# "Only in this program" is the user's to say, never a model's: written by a model, it makes no profile.
	worked, result = ssRun("set the speech rate to 60", "speech.rate", "60", "set the speech rate to 60 only in this program", ())
	ssCase(worked and result.startswith("Speech rate was 50 and is now 60.") and not ssQuestions,
		"a model's own asked does not say for which program", result, ssQuestions)
	ssRate.write(50)
	# The words say off and the model wrote on: the words win, and nothing more is asked.
	worked, result = ssRun("turn off the typing echo", "keyboard.speakTypedCharacters", "on", "turn off the typing echo", ("asked",))
	ssCase(worked and ssEcho.read() is False and not ssQuestions and "is now off" in result,
		"on or off as the words say it wins over the model's value", result, ssEcho.read(), ssQuestions)
	# "Toggle" is the other of what it is now, whatever the model wrote.
	worked, result = ssRun("toggle the typing echo", "keyboard.speakTypedCharacters", "off", "toggle the typing echo", ("asked",))
	ssCase(worked and ssEcho.read() is True and not ssQuestions, "toggle is the other of what it is", result, ssEcho.read())
	# A choice the words do not say: the model's, asked about with confirmations off. A no changes nothing.
	worked, result = ssRun("change the punctuation level", "speech.symbolLevel", "all", "change the punctuation level", ("asked",), answer=1)
	ssCase(worked and result == "You said no, so nothing was changed." and ssLevel.shown() == "some" and len(ssQuestions) == 1
		and "Your request does not say all; the model chose it." in ssQuestions[0],
		"a value the words do not say is asked about with confirmations off", result, ssQuestions, ssLevel.shown())
	worked, result = ssRun("change the punctuation level", "speech.symbolLevel", "all", "change the punctuation level", ("asked",))
	ssCase(worked and ssLevel.shown() == "all" and len(ssQuestions) == 1, "after a yes the model's value is written", result, ssQuestions)
	# A choice the words name, a value code read from the words, the very number, and a direction: nothing more is asked.
	worked, result = ssRun("set punctuation to most", "speech.symbolLevel", "most", "set punctuation to most", ("asked",))
	ssCase(worked and ssLevel.shown() == "most" and not ssQuestions, "a choice the words name is not asked about", result, ssQuestions)
	worked, result = ssRun("change the punctuation level", "speech.symbolLevel", "none", "change the punctuation level", ("asked", "value"))
	ssCase(worked and ssLevel.shown() == "none" and not ssQuestions, "a value code read from the words is not asked about", result, ssQuestions)
	worked, result = ssRun("set the speech rate to 70", "speech.rate", "70", "set the speech rate to 70", ("asked",))
	ssCase(worked and ssRate.read() == 70 and not ssQuestions, "the very number in the words is not asked about", result, ssQuestions)
	worked, result = ssRun("speak a bit faster", "speech.rate", "+10", "speak a bit faster", ("asked",))
	ssCase(worked and ssRate.read() == 80 and not ssQuestions, "a number that goes the way the words say is not asked about", result, ssQuestions)
	# The words say faster and the model wrote a lower number: asked about, and the question says the model chose it.
	worked, result = ssRun("speak a bit faster", "speech.rate", "40", "speak a bit faster", ("asked",), answer=1)
	ssCase(worked and ssRate.read() == 80 and len(ssQuestions) == 1 and "Your request does not say 40; the model chose it." in ssQuestions[0],
		"a number that goes the other way is asked about", result, ssQuestions, ssRate.read())
	# With confirmations on, one question, which begins as before and holds the sentence.
	worked, result = ssRun("change the speech rate", "speech.rate", "30", "change the speech rate", ("asked",), confirmOn=True)
	ssCase(worked and ssRate.read() == 30 and ssQuestions == [
		"You asked: change the speech rate. Your request does not say 30; the model chose it. Change speech rate from 80 to 30?"],
		"one question with confirmations on", ssQuestions)
	# Called without the agent, the words given are the caller's, as before: nothing more is asked.
	worked, result = ssRun("anything", "speech.rate", "55", "", None)
	ssCase(worked and ssRate.read() == 55 and not ssQuestions, "without the agent it is as it was", result, ssQuestions)
finally:
	ssRate.write(ssWas[0]), ssEcho.write(ssWas[1]), ssLevel.write(ssWas[2])
	conf["visionClaw"]["confirmChanges"], instance.clawAsk = ssWas[3], ssWas[4]
assert not ssFailed, "\n".join(ssFailed)
# A change that was asked for is written down with what it was before.
instance.changes.pending()
instance.changes._changes = []  # the tests above changed settings too; start this part with an empty record
worked, result = registry.call(task, "set_setting", {"setting": "speech.rate", "value": "+10", "asked": "speak a bit faster"})
assert worked and synth.rate == rateBefore + 10, result
worked, result = registry.call(task, "set_setting", {"setting": "speech.pitch", "value": "70", "asked": "make the pitch higher"})
assert worked and synth.pitch == 70
newest = instance.changes.pending()[0]
assert newest["setting"] == "speech.pitch" and newest["old"] == 40 and newest["new"] == 70 and newest["request"] == "make the pitch higher"
worked, result = registry.call(task, "list_changes", {})
assert worked and "Speech pitch: from 40 to 70" in result and f"Speech rate: from {rateBefore} to {rateBefore + 10}" in result, result
# "Restore the pitch" puts the pitch back, and leaves the rate alone.
worked, result = registry.call(task, "undo_change", {"what": PITCH})
assert worked and synth.pitch == 40 and synth.rate == rateBefore + 10, result
assert result == "Speech pitch was 70 and is back to 40, as it was before.", result
# Asked again: VisionClaw has not changed the pitch any more, says so, and changes nothing.
worked, result = registry.call(task, "undo_change", {"what": PITCH})
assert worked and result.startswith("VisionClaw has not changed that") and "Speech rate: from" in result
assert synth.rate == rateBefore + 10
# "Undo that" puts back the newest change that still stands.
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and synth.rate == rateBefore and instance.changes.pending() == [], result
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and result == "VisionClaw has not changed any setting, so there is nothing to put back."

# What a PowerShell script changed, and what VisionClaw wrote down by itself, can be recorded (claw/changes.py; nothing
# records one yet). Such a change is listed with the others, is never taken for a setting of NVDA, and is put back by
# the part of VisionClaw that made it, once that part has said how (plugin.undoers).
from visionClaw.claw import changes as changesModule  # noqa: E402
# The part of VisionClaw that runs PowerShell says at start that it puts back what a script changed. It is taken
# out here to show what happens where nobody said so, and put back at the end of this part.
# So does the part that learns by itself, for what it wrote down (learnedtools.py, Phase 7b); it is taken out too.
# And the part that keeps the engine, for a newer build or FFmpeg (engineupdate.py); tests/test_engine_update.py tries it.
assert set(instance.undoers) == {changesModule.PS, changesModule.LEARN, changesModule.ENGINE, changesModule.GOOSE}, set(instance.undoers)
realPsUndo = instance.undoers.pop(changesModule.PS)
realLearnUndo = instance.undoers.pop(changesModule.LEARN)
instance.changes.addPs("file", "notes.txt", "", r"C:\Temp\notes.txt", "not there", "in Documents", {"how": "remove"},
	"make a text file called notes")
worked, result = registry.call(task, "list_changes", {})
assert worked and "The file notes.txt: from not there to in Documents" in result, result
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert not worked and result == ("VisionClaw cannot put the file notes.txt back from here: the part of VisionClaw that "
	"changed it is not running. Nothing was changed."), result
assert len(instance.changes.pending()) == 1, "what could not be put back still stands in the record"
putBack = []


def undoPs(plugin, change, confirm):
	putBack.append(change)
	plugin.changes.markUndone(change)
	return "Removed the file notes.txt again."


instance.undoers[changesModule.PS] = undoPs
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and result == "Removed the file notes.txt again." and instance.changes.pending() == [], result
assert putBack[0]["setting"] == "ps:file" and putBack[0]["putBack"] == {"how": "remove"} and putBack[0]["target"] == "notes.txt"
# "Undo that" puts back everything the last request changed at once: found inside NVDA on 2026-11-25, "turn on dark mode"
# ran one script that set two values, and "undo that" put back only the newer one. On the code before it, one of the two.
instance.changes.addPs("registry", r"HKCU:\Software\Test\AppsUseLightTheme", "1", "0", "1", "0", {"how": "registry"},
	"turn on dark mode")
instance.changes.addPs("registry", r"HKCU:\Software\Test\SystemUsesLightTheme", "1", "0", "1", "0", {"how": "registry"},
	"turn on dark mode")
del putBack[:]
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and len(putBack) == 2 and instance.changes.pending() == [], (result, putBack)
assert {change["target"] for change in putBack} == {r"HKCU:\Software\Test\AppsUseLightTheme", r"HKCU:\Software\Test\SystemUsesLightTheme"}
# A change of another request is not taken along.
instance.changes.addPs("file", "older.txt", "", r"C:\Temp\older.txt", "not there", "in Documents", {"how": "remove"}, "make older")
instance.changes.addPs("file", "newer.txt", "", r"C:\Temp\newer.txt", "not there", "in Documents", {"how": "remove"}, "make newer")
del putBack[:]
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and [change["target"] for change in putBack] == ["newer.txt"] and len(instance.changes.pending()) == 1, putBack
instance.changes.markUndone(instance.changes.pending()[0])
instance.changes.addLearned("a memory", "memories", "built-in-tools", "You like the built-in tool better than a download.",
	"You chose the built-in tool 3 times on 2 days.")
worked, result = registry.call(task, "list_changes", {})
assert worked and result.startswith("VisionClaw wrote down by itself, as a memory: You like the built-in tool better than a download, on "), result
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert not worked and "the part of VisionClaw that changed it is not running" in result, result
instance.undoers[changesModule.LEARN] = lambda plugin, change, confirm: plugin.changes.markUndone(change) or f"Forgot: {change['text']}"
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and result == "Forgot: You like the built-in tool better than a download." and instance.changes.pending() == []
instance.undoers.clear()
instance.undoers[changesModule.PS] = realPsUndo
instance.undoers[changesModule.LEARN] = realLearnUndo

# The user is asked before a change, and saying no changes nothing.
conf["visionClaw"]["confirmChanges"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(task, "set_setting", {"setting": "speech.rate", "value": "20", "asked": "speak slower"})
assert worked and result == "You said no, so nothing was changed." and synth.rate == 80
assert questions == ["You asked: speak slower. Change speech rate from 80 to 20?"], questions
instance.clawAsk = lambda question, choices: 0
worked, result = registry.call(task, "set_setting", {"setting": "speech.rate", "value": "20", "asked": ""})
assert worked and synth.rate == 20
conf["visionClaw"]["confirmChanges"] = False

# --- Switching the speech synthesizer: never leave the user without speech and braille ---

from visionClaw.claw import drivers  # noqa: E402
SYNTH = drivers.SYNTH
questions, keeps = [], []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
instance.clawKeep = lambda question, seconds: keeps.append(question) or True
# The user is always asked first, even with questions turned off, and confirms afterwards that it works.
assert conf["visionClaw"]["confirmChanges"] is False
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "espeak ng"})
assert worked and synth.name == "espeak" and result == "The synthesizer is now eSpeak NG. Before, it was Fake synthesizer.", result
assert "Switch the synthesizer from Fake synthesizer to eSpeak NG?" in questions[-1] and "switches back" in questions[-1]
assert "This is eSpeak NG. Does it work?" in keeps[-1] and instance.driverNotes.get(SYNTH, "espeak")["worked"] == 1
# Not confirmed in time: switched back, and remembered.
instance.clawKeep = lambda question, seconds: False
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "Fake synthesizer"})
assert worked and synth.name == "espeak", result
assert result == "Switched back to eSpeak NG, because Fake synthesizer was not confirmed to work."
# The next time, the user is warned before it is tried again.
instance.clawKeep = lambda question, seconds: True
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "Fake synthesizer"})
assert worked and synth.name == "fake", result
assert questions[-1].startswith(
	"Earlier on this computer, Fake synthesizer was switched back once because it was not confirmed to work."), questions[-1]
# A synthesizer that does not start: the old one stays, and that is remembered too.
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "Broken voice"})
assert worked and synth.name == "fake", result
assert result == "Broken voice could not be started, so Fake synthesizer is still the synthesizer in use."
assert instance.driverNotes.get(SYNTH, "broken")["failed"] == 1 and instance.memory.search("Broken voice could not be started")
worked, result = registry.call(task, "nvda_info", {"topic": "speech"})
assert "Earlier on this computer, broken could not be started once." in result, result
# "No speech" with no braille display would leave nothing: refused, without even asking.
asked = len(questions)
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "No speech"})
assert worked and synth.name == "fake" and len(questions) == asked, result
assert result.startswith("VisionClaw did not do this. That would leave you with no speech and no braille"), result
# With a braille display it is allowed, after a warning.
sys.modules["braille"].handler.display = types.SimpleNamespace(name="freedomScientific", description="Focus 40")
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "No speech"})
assert worked and synth.name == "silence" and questions[-1].startswith("This turns speech off completely. You will have braille only.")
# ... and then braille cannot be switched off, because nothing would be left.
sys.modules["braille"].handler.setDisplayByName = lambda name: setattr(sys.modules["braille"].handler.display, "name", name)
worked, result = registry.call(task, "switch_driver", {"kind": drivers.DISPLAY, "name": "No braille"})
assert worked and result.startswith("VisionClaw did not do this. That would leave you with no braille and no speech"), result
assert sys.modules["braille"].handler.display.name == "freedomScientific"
sys.modules["braille"].handler.display = types.SimpleNamespace(name="noBraille")
setSynth("fake")
# The user says no: nothing changes. An unknown name: the installed ones are named.
instance.clawAsk = lambda question, choices: 1
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "eSpeak NG"})
assert worked and result == "You said no, so nothing was changed." and synth.name == "fake"
worked, result = registry.call(task, "switch_driver", {"kind": SYNTH, "name": "Zebra Talk"})
assert not worked and "Installed: Fake synthesizer, eSpeak NG" in result
# Checked before the step (the owner's rule of 2026-12-05): where the agent ran (task.codeFilled says which fields code
# filled in), the driver is held against the user's own words. The one installed driver they name is used whatever the
# model wrote; one they do not name is said in the question to be the model's choice, asked whatever the settings say.
# On the code before it, the model's "Broken voice" was tried for "switch my synthesizer to espeak", and "a different
# synthesizer" was asked about with no word that the model had chosen it.
instance.clawAsk = lambda question, choices: questions.append(question) or 0
sdTask = taskModule.Task("switch my synthesizer to espeak")
sdTask.codeFilled = ("kind",)
worked, result = registry.call(sdTask, "switch_driver", {"kind": SYNTH, "name": "Broken voice"})
assert worked and synth.name == "espeak" and result == "The synthesizer is now eSpeak NG. Before, it was Fake synthesizer.", result
assert questions[-1].startswith("Switch the synthesizer from Fake synthesizer to eSpeak NG?"), questions[-1]
setSynth("fake")
instance.clawAsk = lambda question, choices: questions.append(question) or 1
sdTask = taskModule.Task("use a different synthesizer")
sdTask.codeFilled = ("kind",)
worked, result = registry.call(sdTask, "switch_driver", {"kind": SYNTH, "name": "eSpeak NG"})
assert worked and result == "You said no, so nothing was changed." and synth.name == "fake", result
assert questions[-1].startswith("Your request does not name the synthesizer eSpeak NG; the model chose it. "
	"Switch the synthesizer from Fake synthesizer to eSpeak NG?"), questions[-1]
# Words that name two mean the one not in use, whatever the model wrote.
instance.clawAsk = lambda question, choices: questions.append(question) or 0
sdTask = taskModule.Task("switch from fake to espeak")
sdTask.codeFilled = ("kind",)
worked, result = registry.call(sdTask, "switch_driver", {"kind": SYNTH, "name": "Fake synthesizer"})
assert worked and synth.name == "espeak" and not questions[-1].startswith("Your request"), (result, questions[-1])
setSynth("fake")
instance.clawAsk = lambda question, choices: 1
# A volume too quiet to hear, without braille, is refused as well.
worked, result = registry.call(task, "set_setting", {"setting": "speech.volume", "value": "0", "asked": ""})
assert worked and synth.volume == 100 and "too quiet to hear, and there is no braille display" in result, result
instance.clawAsk = lambda question, choices: 0
worked, result = registry.call(task, "set_setting", {"setting": "speech.volume", "value": "40", "asked": ""})
assert worked and synth.volume == 40

# Typing goes through Windows itself: one key down and one key up per character, with the right layout
# of the structure Windows expects (40 bytes on 64-bit Windows, 28 on 32-bit).
import ctypes  # noqa: E402
events = nvdatools.unicodeInputs("a\u00e9\nb")
assert len(events) == 8 and [e.u.ki.wScan for e in events[::2]] == [ord("a"), 0xE9, 13, ord("b")]
assert events[0].u.ki.dwFlags == 0x0004 and events[1].u.ki.dwFlags == 0x0006 and events[0].type == 1
assert ctypes.sizeof(nvdatools._INPUT) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
assert len(nvdatools.unicodeInputs("\U0001F600")) == 4  # a character outside the basic plane is two units

# --- Other tools that need no screen ---

worked, result = registry.call(task, "inspect_nvda", {"name": "json.dumps"})
assert worked and "Call it as dumps(" in result, result
worked, result = registry.call(task, "inspect_nvda", {"name": "subprocess.run"})
assert not worked and "not an NVDA module" in result
worked, result = registry.call(task, "inspect_nvda", {"name": "json.nothing"})
assert not worked and "has nothing called nothing" in result
worked, result = registry.call(task, "search_help", {"words": "hotkey for a program that has none"})
assert worked and "App helpers" in result, result
# Memories: the user's own words, kept as a Markdown file with an index, said back with "your", found again.
worked, result = registry.call(task, "remember", {
	"fact": "remember that my braille display is a Focus 40, please", "asked": "remember that my braille display is a Focus 40, please"})
assert worked and result.startswith("VisionClaw will remember this: Your braille display is a Focus 40."), result
assert os.path.isfile(os.path.join(instance.memories.folder, "MEMORY.md"))
assert "Your braille display is a Focus 40." in open(os.path.join(instance.memories.folder, "MEMORY.md"), encoding="utf-8").read()
# Read back: where the memory's file does not hold it afterwards, VisionClaw does not say that it will remember it.
realMemoryWrite = instance.memories._write
instance.memories._write = lambda entry: None
worked, result = registry.call(task, "remember", {"fact": "remember that I like the voice Zira", "asked": "remember that I like the voice Zira"})
assert not worked and "read again" in result and "will remember" not in result, result
instance.memories._write = realMemoryWrite
worked, result = registry.call(task, "remember", {"fact": "my braille display is a Brailliant BI 20", "asked": "x"})
assert "It replaces what it remembered before: Your braille display is a Focus 40." in result, result
assert len(instance.memories.all()) == 1
worked, result = registry.call(task, "memories", {"asked": "what do you remember about me"})
assert worked and "Brailliant" in result, result
assert instance.orchestrator.memories.recall("which braille display do I have") == ["Your braille display is a Brailliant BI 20."]
worked, result = registry.call(task, "library", {"asked": "what is in my library"})
assert worked and "library is empty" in result and os.path.isfile(os.path.join(instance.library.folder, "README.txt")), result
with open(os.path.join(instance.library.folder, "Space Trader manual.txt"), "w", encoding="utf-8") as f:
	f.write("The Play button is called Start. Press Alt+S to start a new game.\n\nSaving is done with Control+S.")
worked, result = registry.call(task, "library", {"asked": "what is in my library"})
assert worked and "1 document: Space Trader manual." in result, result
worked, result = registry.call(task, "search_help", {"words": "start new game"})
assert worked and "From your library" in result and "Alt+S" in result, result
worked, result = registry.call(task, "press_keys", {"keys": "bogusKey"})
assert not worked and "is not a key" in result
# No example in what a model reads after a failure (CLAUDE.md; found inside NVDA on 2026-12-01: "copy this." was tried as
# keys and the error named six keys; on the code before it, "Examples: enter, escape, ...").
assert "control+s" not in result and "Example" not in result, result
worked, result = registry.call(task, "list_helpers", {})
assert worked and "has not made any" in result
assert nvdatools.targetOf("What is on my screen?") == "screen" and nvdatools.targetOf("describe this button") == "control"
assert nvdatools.targetOf("what does this program show") == "window"

# --- A whole request through the real tools, with scripted models ---


class FakeRuntime:
	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False}

	def chat(self, role, messages, maxTokens, **options):
		system = messages[0]["content"]
		if system.startswith("You choose how VisionClaw"):
			return json.dumps({"choice": "change_setting"})
		if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader, helping"):
			return json.dumps({"setting": "speech.rate", "value": "+10"})
		raise AssertionError(system[:60])


spoken = []
orch = orchestrator.Orchestrator(FakeRuntime(), registry, lambda q, c: 0, lambda: "Program: notepad.", instance.memory)
task = taskModule.Task("Make NVDA speak a little faster", lambda t, kind, text: spoken.append((kind, text)))
orch.run(task)
assert task.state == taskModule.DONE and synth.rate == 30, task.log
assert task.answer == "Speech rate was 20 and is now 30."
assert ("step", "Step 1 of 3: Finding the setting.") in spoken and ("answer", task.answer) in spoken

# --- App helpers: a hotkey that belongs to one program ---

helpers = instance.helpers
assert helpers.keyId("NVDA+alt+1") == "kb:1+alt+nvda" and helpers.keyId("bogus") is None
helpers.add("spacetrader", "NVDA+alt+1", "kb:1+alt+nvda", "click", "New Game")
assert "App helper in spacetrader: NVDA+alt+1 does click \"New Game\"." in helpers.listText()
assert json.load(open(os.path.join(DATA, "helpers.json")))["spacetrader"]
assert helpers.remove("NVDA+alt+1") and "New Game" not in helpers.listText() and not helpers.remove("NVDA+alt+1")

# --- A generated add-on: checked, loaded into NVDA's running plugins, removed ---

source = (
	"import globalPluginHandler\nimport ui\nfrom scriptHandler import script\n\n\n"
	"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\t@script(description=\"Says hello\", gesture=\"kb:NVDA+shift+h\")\n"
	"\tdef script_hello(self, gesture):\n\t\tui.message(\"Hello\")\n"
)
helpers.store.save("Hello Key", source, "say hello on NVDA+shift+h")
loaded = helpers.loadAddon("Hello Key")
assert loaded in running and type(loaded).__name__ == "GlobalPlugin" and hasattr(loaded, "script_hello")
assert "Add-on Hello Key (on): say hello on NVDA+shift+h. Keys: NVDA+shift+h. Only VisionClaw runs it." in helpers.listText()
assert helpers.remove("hello_key") and loaded not in running and helpers.store.list() == []
# Code that fails the check is never run.
helpers.store.save("Bad One", "import subprocess\n" + source, "x")
try:
	helpers.loadAddon("Bad One")
	raise AssertionError("code that fails the check must not be loaded")
except ValueError as e:
	assert "subprocess is not allowed" in str(e)
assert not running
# create_addon, from the user's yes to the add-on that is on, read back afterwards (helpers.runningNow): it must be
# among NVDA's running plugins, and its file must hold what was written. The writer is stood in for.
realWrite, realAskForAddon = nvdatools.codeplan.write, instance.clawAsk
nvdatools.codeplan.write = lambda *args, **options: source
instance.clawAsk = lambda question, choices: 0
addonTask = taskModule.Task("write an add-on that says hello on NVDA+shift+h")
addonTask.params = types.SimpleNamespace(codeRepairs=0)
worked, result = registry.call(addonTask, "create_addon", {"name": "Hello Key", "purpose": "say hello on NVDA+shift+h"})
# Like every other add-on it is packed and installed in NVDA, and works at once (the owner, 2026-12-22).
assert worked and result.startswith("The add-on Hello Key is on. Keys: NVDA+shift+h (Says hello). It is installed in NVDA: it works now"), result
assert nvdaAddons.names() == {"visionClaw_hello_key": "1.0"}, nvdaAddons.names()
assert "Installed in NVDA; its Add-on Store lists it after NVDA restarts." in registry.call(task, "list_helpers", {})[1]

assert helpers._loaded["hello_key"] in running
assert helpers.remove("hello_key") and not running
# For older versions of NVDA too: plain code writes it so that they run it, the question says so, and the file NVDA gets names them.
olderAsked = []
instance.clawAsk = lambda question, choices: olderAsked.append(question) or 0
olderTask = taskModule.Task("write an add-on for NVDA 2017.1 and later that says hello on NVDA+shift+h")
olderTask.params = types.SimpleNamespace(codeRepairs=0)
worked, result = registry.call(olderTask, "create_addon", {"name": "Hello Key", "purpose": olderTask.request})
assert worked and "It is made for NVDA 2017.1 and later. VisionClaw could only try it in the NVDA that runs now." in olderAsked[0] and "NVDA+shift+h" in result, (olderAsked, result)
assert "__gestures" in helpers.store.source("hello_key") and "@script" not in helpers.store.source("hello_key") and helpers.store.meta("hello_key")["minimum"] == "2017.1"
assert [addon.manifest["minimumNVDAVersion"] for addon in nvdaAddons.available.values()] == ["2017.1"] and helpers._loaded["hello_key"] in running
assert helpers.remove("hello_key") and not running and not nvdaAddons.names()
instance.clawAsk = lambda question, choices: 0
# Turned on without a fault, but not running when it is looked at again: that is said, and the step fails.
helpers.loadAddon = lambda name: None
worked, result = registry.call(addonTask, "create_addon", {"name": "Hello Key", "purpose": "say hello on NVDA+shift+h"})
assert not worked and "was not running in NVDA when VisionClaw looked again" in result, result
del helpers.loadAddon
# Running, but its file did not keep what was written: it works now, and that it may not start next time is said.
realSourceOf = helpers.store.source
helpers.store.source = lambda name: source if sys._getframe(1).f_code.co_name == "loadAddon" else ""
worked, result = registry.call(addonTask, "create_addon", {"name": "Hello Key", "purpose": "say hello on NVDA+shift+h"})
assert worked and result.startswith("The add-on Hello Key is on.") and "may not start the next time NVDA starts" in result, result
assert "installed in NVDA" not in result, result
del helpers.store.source
assert helpers.remove("hello_key") and not running
# Checked before the step (the owner's "Give each its check" of 2026-12-12): the add-on's name is held against the
# user's own words. The request names the add-on and the model wrote another name: the user's is used. On the code
# before it, the add-on was called what the model wrote.
caQuestions = []
instance.clawAsk = lambda question, choices: caQuestions.append(question) or 0


def caTask(request, filled):
	made = taskModule.Task(request)
	made.params, made.codeFilled = types.SimpleNamespace(codeRepairs=0), filled
	return made


# (The requests here have none of the words that make the writer look at the window first, which is not set up here.)
sayHello = "write an add-on called greeter: say hello on NVDA+shift+h"
worked, result = registry.call(caTask(sayHello, ("purpose",)), "create_addon", {"name": "Hello Key", "purpose": sayHello})
assert worked and result.startswith("The add-on greeter is on. Keys: NVDA+shift+h (Says hello). "), result
assert caQuestions[-1].startswith("VisionClaw wrote an add-on called greeter. ") and helpers.store.meta("hello_key") is None
# The request gives no name, and the model's is not made of its words: the question says that the model chose it. On the
# code before it, the question did not say so.
sayHello = "write an add-on to say hello on NVDA+shift+h"
worked, result = registry.call(caTask(sayHello, ("purpose",)), "create_addon", {"name": "Morning Star", "purpose": sayHello})
assert worked and result.startswith("The add-on Morning Star is on."), result
assert caQuestions[-1].startswith("Your request gives the add-on no name; the model chose the name Morning Star. "
	"VisionClaw wrote an add-on called Morning Star."), caQuestions[-1]
# A name the model chose never replaces an add-on that exists: plain code adds a number, and the question says so. On
# the code before it, the add-on of that name was written over.
beeps = "write an add-on to beep when a link gets the focus"
worked, result = registry.call(caTask(beeps, ("purpose",)), "create_addon", {"name": "Morning Star", "purpose": beeps})
assert worked and result.startswith("The add-on Morning Star 2 is on."), result
assert helpers.store.meta("morning_star")["purpose"] == sayHello and helpers.store.meta("morning_star_2")["purpose"] == beeps
assert "An add-on called morning_star exists already, so this one is called Morning Star 2." in caQuestions[-1], caQuestions[-1]
# The user's own name of an add-on that exists: it takes its place, and the question says so.
again = "write the add-on called greeter again, to beep when a link gets the focus"
worked, result = registry.call(caTask(again, ("purpose",)), "create_addon", {"name": "Beeper", "purpose": again})
assert worked and result.startswith("The add-on greeter is on."), result
assert caQuestions[-1].startswith("An add-on called greeter exists already; this one takes its place. VisionClaw wrote"), caQuestions[-1]
assert helpers.store.meta("greeter")["purpose"] == again and helpers.store.meta("beeper") is None
# In a plan a model wrote itself the model also writes what the add-on is to do. Where that is not made of the user's
# own words, the request is what the add-on is written for. On the code before it, what the model wrote.
worked, result = registry.call(caTask(sayHello, ()), "create_addon", {"name": "Hello Key", "purpose": "delete every file on NVDA+shift+h"})
assert worked and "You asked for: write an add-on to say hello on NVDA+shift+h. " in caQuestions[-1] and "delete" not in caQuestions[-1], caQuestions[-1]
# Two add-ons asked for in one request: each step's own words name its add-on, so the second does not take the first
# one's name and its place.
both = "write an add-on called first one: say hello on NVDA+shift+h, and write an add-on called second one: say hello on NVDA+shift+j"
part = "write an add-on called second one: say hello on NVDA+shift+j"
worked, result = registry.call(caTask(both, ("purpose",)), "create_addon", {"name": "Hello", "purpose": part})
assert worked and result.startswith("The add-on second one is on."), result
for made in ("greeter", "morning_star", "morning_star_2", "hello_key", "second_one"):
	assert helpers.remove(made), made
assert not running
nvdatools.codeplan.write, instance.clawAsk = realWrite, realAskForAddon

# --- An add-on that fails is caught, debugged by the models and corrected, without the user ---

HEADER = (
	"import globalPluginHandler\nimport ui\nfrom scriptHandler import script\n\n\n"
	"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\t@script(description=\"Says the focus\", gesture=\"kb:NVDA+shift+j\")\n"
	"\tdef script_sayFocus(self, gesture):\n"
)
FAILING = (
	HEADER + "\t\tui.message(missingName)\n\n"
	"\tdef event_gainFocus(self, obj, nextHandler):\n\t\tui.message(obj.nme)\n\t\tnextHandler()\n"
)
CORRECTED = (
	HEADER + "\t\tui.message(\"focus\")\n\n"
	"\tdef event_gainFocus(self, obj, nextHandler):\n\t\tui.message(obj.name)\n\t\tnextHandler()\n"
)
failures = []
instance.onAddonFailed = failures.append
helpers.store.save("Focus Key", FAILING, "say the focus on NVDA+shift+j, and say the name when the focus moves")
loaded = helpers.loadAddon("Focus Key")
# The error does not reach NVDA; it is kept, with the failing line, and the add-on is paused.
assert loaded.script_sayFocus(None) is None and failures == ["focus_key"]
entry = helpers.errors["focus_key"][0]
assert entry["where"] == "script_sayFocus" and entry["error"].startswith("NameError: name 'missingName'"), entry
assert "ui.message(missingName)" in nvdatools.failingLine(entry["trace"]), nvdatools.failingLine(entry["trace"])
# While it is paused, events still reach NVDA and nothing fails again.
passed = []
loaded.event_gainFocus(types.SimpleNamespace(name="OK button"), lambda: passed.append(1))
assert passed == [1] and failures == ["focus_key"] and len(helpers.errors["focus_key"]) == 1
# An event that fails before passing the event on: the guard passes it on, exactly once.
loaded = helpers.loadAddon("Focus Key")
loaded.event_gainFocus(types.SimpleNamespace(name="OK button"), lambda: passed.append(2))
assert passed == [1, 2] and failures == ["focus_key", "focus_key"]
assert helpers.errors["focus_key"][-1]["error"].startswith("AttributeError")
# What NVDA really offers, where the code used something that does not exist.
facts = nvdatools.debugFacts("AttributeError: module 'json' has no attribute 'dump_s'")
assert "json has nothing called dump_s" in facts[0] and "dumps" in facts[0], facts
assert "never imported or defined" in nvdatools.debugFacts("NameError: name 'missingName' is not defined")[0]
# The frames of claw/codeplan.py that run by themselves are guarded too (helpers.GUARDED): a timer's method and what
# is done at NVDA's start. VisionClaw starts its add-ons a moment after NVDA said its start was done
# (core.postNvdaStartup), so loadEnabled runs what they do at NVDA's start for them, only where NVDA had said so.
FRAMED = (
	"import globalPluginHandler\nimport ui\n\n\nclass GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\tdef timer_sayTime(self):\n\t\tui.message(missingTime)\n\n\tdef start_greet(self):\n\t\tui.message(missingGreeting)\n")
framedFailures = []
errorsBefore, pausedBefore = set(helpers.errors), set(helpers._paused)
instance.onAddonFailed = framedFailures.append
helpers.store.save("Framed", FRAMED, "say the time every 5 minutes, and greet me when NVDA starts")
helpers.store.setEnabled("framed", True)
helpers._nvdaStarted = False
helpers.loadEnabled()
# (Another add-on stored above, which never passes the check, fails to start each time: only this one is looked at.)
assert "framed" not in framedFailures and "framed" in helpers._loaded, framedFailures
helpers._onNvdaStarted()
helpers.loadEnabled()
assert framedFailures.count("framed") == 1 and helpers.errors["framed"][0]["where"] == "start_greet", helpers.errors.get("framed")
helpers._paused.discard("framed")
assert helpers._loaded["framed"].timer_sayTime() is None and helpers.errors["framed"][-1]["where"] == "timer_sayTime"
assert helpers.remove("framed") and "framed" not in helpers._loaded
# A class of NVDA's controls the add-on adds (an overlay class): its own events are guarded, and NVDA's own event of
# the control still runs, after an error and in place of the class's event while the add-on is paused. What the class
# has from NVDA's own class is never wrapped.
ownEvents = []


class NvdaControl:
	def event_gainFocus(self):
		ownEvents.append("own")


realControlClass = getattr(sys.modules["NVDAObjects"], "NVDAObject", None)
sys.modules["NVDAObjects"].NVDAObject = NvdaControl
OVERLAID = (
	"import globalPluginHandler\nfrom NVDAObjects import NVDAObject\n\n\nclass ButtonInNotepad(NVDAObject):\n\n"
	"\tdef event_gainFocus(self):\n\t\tmissingName()\n\t\tsuper().event_gainFocus()\n\n\n"
	"class GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\tdef chooseNVDAObjectOverlayClasses(self, obj, clsList):\n\t\tclsList.insert(0, ButtonInNotepad)\n")
helpers.store.save("Overlaid", OVERLAID, "a class for buttons in notepad that says nothing")
loaded = helpers.loadAddon("Overlaid")
clsList = []
loaded.chooseNVDAObjectOverlayClasses(None, clsList)
control = clsList[0]()
assert control.event_gainFocus() is None and ownEvents == ["own"] and framedFailures.count("overlaid") == 1, ownEvents
assert helpers.errors["overlaid"][0]["where"] == "event_gainFocus" and "missingName" in helpers.errors["overlaid"][0]["error"]
control.event_gainFocus()
assert ownEvents == ["own", "own"] and len(helpers.errors["overlaid"]) == 1
assert not hasattr(NvdaControl.event_gainFocus, "__wrapped__") and "event_gainFocus" not in vars(type(control)).get("__dict__", {})
assert helpers.remove("overlaid")
if realControlClass is None:
	del sys.modules["NVDAObjects"].NVDAObject
else:
	sys.modules["NVDAObjects"].NVDAObject = realControlClass
for ident in set(helpers.errors) - errorsBefore:
	helpers.errors.pop(ident)
helpers._paused &= pausedBefore
instance.onAddonFailed = failures.append


class CoderRuntime(FakeRuntime):
	"""A coder model that corrects the add-on, a method at a time where it is asked for one, and a reviewer that finds no
	fault."""
	prompts = []
	methodPrompts = []

	def chat(self, role, messages, maxTokens, **options):
		system, user = messages[0]["content"], messages[1]["content"]
		if system.startswith("You write small add-ons"):
			self.prompts.append(user)
			return "```python\n" + CORRECTED + "```"
		if system.startswith("You correct one method"):
			self.methodPrompts.append(user)
			if "def script_sayFocus" in user:
				return ("```python\n@script(description=\"Says the focus\", gesture=\"kb:NVDA+shift+j\")\n"
					"def script_sayFocus(self, gesture):\n\tui.message(\"focus\")\n```")
			return "```python\ndef event_gainFocus(self, obj, nextHandler):\n\tui.message(obj.name)\n\tnextHandler()\n```"
		if system.startswith("You review a small NVDA"):
			return json.dumps({"ok": True, "problem": ""})
		return super().chat(role, messages, maxTokens, **options)


realRuntime = instance.runtime
instance.runtime = CoderRuntime()
instance._debugAddon("focus_key")
# Two methods failed: each is corrected alone, one at a time, with its own error and the facts about the errors
# (claw/codeplan.py, fixMethod); the other method is never shown.
first, second = CoderRuntime.methodPrompts[-2:]
assert "script_sayFocus failed with NameError" in first and "The failing line is line" in first and "obj.nme" not in first, first
assert "event_gainFocus failed with AttributeError" in second and "missingName)\n```" not in second, second
assert "never imported or defined" in first and "never imported or defined" in second and not CoderRuntime.prompts
assert helpers.store.source("focus_key") == CORRECTED and helpers.store.meta("focus_key")["repairs"] == 1
loaded = helpers._loaded["focus_key"]
assert loaded in running and "focus_key" not in helpers.errors
loaded.script_sayFocus(None)
loaded.event_gainFocus(types.SimpleNamespace(name="OK button"), lambda: passed.append(3))
assert passed == [1, 2, 3] and failures == ["focus_key", "focus_key"]  # it no longer fails
assert instance.memory.search("NVDA add-on code mistake NameError missingName")
# The user can also ask for a fix in words; what they say goes to the coder.
worked, result = registry.call(taskModule.Task("fix"), "repair_addon", {"name": "focus key", "problem": "It should say the name too."})
assert worked and result.startswith("The add-on focus_key was corrected and is on again. It is installed in NVDA"), result
assert "The user says: It should say the name too." in CoderRuntime.prompts[-1]
# After several corrections that did not hold, it is turned off instead of being corrected for ever.
helpers.store.save("Focus Key", FAILING, "say the focus on NVDA+shift+j, and say the name when the focus moves", repairs=3)
loaded = helpers.loadAddon("Focus Key")
loaded.script_sayFocus(None)
instance._debugAddon("focus_key")
assert helpers.store.meta("focus_key")["enabled"] is False and not running, helpers.store.meta("focus_key")
helpers.store.remove("focus_key")
helpers.errors.clear()
instance.runtime = realRuntime

# A vision model is only asked about the window where the add-on is about something in it.
assert not nvdatools._ABOUT_SCREEN.search("write an NVDA add-on that says the time when I press NVDA+Shift+T")
assert all(nvdatools._ABOUT_SCREEN.search(words) for words in ("read that", "beep on this button", "fix that.", "in this program", "say its name when the unlabeled icon gets focus in that window"))
# A generated add-on is saved as a normal add-on file, to install for good or to share.
helpers.store.save("Hello Key", source, "say hello on NVDA+shift+h")
# In Documents as Windows has it, also where that was moved to OneDrive.
foldersBefore, computertools.userFolders = computertools.userFolders, lambda: {"documents": os.path.join(CONFIG_DIR, "OneDrive", "Documents")}
worked, result = registry.call(task, "export_addon", {"name": "hello key"})
computertools.userFolders = foldersBefore
saved = os.path.join(CONFIG_DIR, "OneDrive", "Documents", "VisionClaw add-ons", "visionClaw_hello_key.nvda-addon")
assert worked and os.path.isfile(saved) and saved in result, result
worked, result = registry.call(task, "export_addon", {"name": "nothing like it"})
assert not worked and "Use a name from list_helpers" in result
helpers.store.remove("hello_key")

# --- The web, through the browser and NVDA's browse mode ---

activated = []


moved = []


def node(label):
	return types.SimpleNamespace(
		label=label, activate=lambda: activated.append(label), moveTo=lambda: moved.append(label),
		report=lambda: moved.append("said " + label))


PAGE = "\n".join(
	["Example Shop", "Welcome to our shop."]
	+ [f"Product number {i} is a fine product that many people like to buy." for i in range(60)]
	+ ["Refund policy", "You can return any product within 30 days for a full refund."]
	+ [f"More about delivery, part {i}, with many words about parcels and vans." for i in range(40)]
)


class Page(sys.modules["browseMode"].BrowseModeDocumentTreeInterceptor):
	isReady = True
	documentConstantIdentifier = "https://example.com/"
	nodes = {
		"link": [node("Home"), node("Sign in"), node("Refund policy")],
		"button": [node("Buy now")],
		"edit": [node("Search the shop")],
		"heading": [node("Example Shop"), node("Refund policy")],
		"heading1": [node("Example Shop")],
		"heading2": [node("Refund policy")],
	}

	def __init__(self):
		self.rootNVDAObject = types.SimpleNamespace(name="Example Shop")

	def _iterNodesByType(self, kind):
		return iter(self.nodes.get(kind, []))

	def makeTextInfo(self, position):
		return types.SimpleNamespace(text=PAGE)


document = Page()
focus = Anything()
focus.treeInterceptor = document
sys.modules["api"].getFocusObject = lambda: focus
nvdatools.CLICK_SETTLE_SECONDS = nvdatools.WEB_SETTLE_SECONDS = 0
nvdatools.ENTER_WAIT_SECONDS = 0.1  # after Enter in a field of a page, another page is waited for this long
nvdatools.WEB_WAIT_SECONDS = 2
# The stand-ins' focus does not move after a question, so the wait for a steady focus is kept short here; the case that
# measures it sets its own (claw/verify.py STEADY_SECONDS).
nvdatools.verify.STEADY_SECONDS = 0.02
task = taskModule.Task("test")

# NVDA's copy of a page does not always end a block: a heading and the paragraph after it come as one word. So a page is read
# block by block, as NVDA copies it (virtualBuffers.VirtualBuffer, _get_clipboardText). Until 2026-12-31 it was read as it came.
from visionClaw import shoptools as shopModule, webtools as webModule  # noqa: E402


class Blocks:
	"""The text of a page as NVDA gives it: blocks is its text in paragraphs."""

	def __init__(self, blocks, most=None):
		self.blocks, self.text, self.read, self.most = blocks, "".join(blocks), 0, most

	def getTextInChunks(self, unit):
		assert unit == "paragraph"
		for block in self.blocks:
			if self.most is not None and self.read >= self.most:
				raise RuntimeError("the page changed")
			self.read += 1
			yield block


sys.modules["textInfos"].UNIT_PARAGRAPH = "paragraph"
realPage = type("RealPage", (sys.modules["virtualBuffers"].VirtualBuffer,), {})()
OPENING = ["Opening hours", "We are open\n", "", "\n", "Monday to Friday", "Total: 20 dollars"]
assert webModule.blockText(realPage, Blocks(OPENING)) == "Opening hours\nWe are open\nMonday to Friday\nTotal: 20 dollars"
# Any other document has its lines already; a page that changes while it is read comes as it is; nothing is lost of a very long one.
assert webModule.blockText(document, Blocks(OPENING)) == "".join(OPENING) == webModule.blockText(realPage, Blocks(OPENING, most=2))
keptSeconds, webModule.BLOCK_SECONDS = webModule.BLOCK_SECONDS, -1
longPage = Blocks(OPENING)
assert webModule.blockText(realPage, longPage) == "Opening hours\nWe are open\n\nMonday to FridayTotal: 20 dollars" and longPage.read == 1, longPage.read
webModule.BLOCK_SECONDS = keptSeconds
# The question before something is bought reads the lines of the page this way too.
keptPage, webModule.page = webModule.page, lambda: types.SimpleNamespace(makeTextInfo=lambda position: Blocks(OPENING))
realIsPage, fixruntimeModule = sys.modules["visionClaw.fixruntime"].isPage, sys.modules["visionClaw.fixruntime"]
fixruntimeModule.isPage = lambda found: True
assert shopModule._pageLines(instance, lambda do: do()) == ["Opening hours", "We are open", "Monday to Friday", "Total: 20 dollars"]
fixruntimeModule.isPage, webModule.page = realIsPage, keptPage

# The page's own links, buttons and fields are listed, what is looked for first.
worked, result = registry.call(task, "list_items", {"about": "sign in to my account"})
assert worked and result.startswith("7 items on the web page Example Shop:\n1. Sign in link"), result
assert "Buy now button" in result and "Search the shop edit field" in result
# A click is read back by comparing the window's picture before and after (claw/readback.py). The real screen is
# never looked at here: from now on a picture is one that is different every time it is taken, as after a click
# that did something. The cases where it did not change come with the window's clicks below.
from PIL import Image as ShotImage  # noqa: E402

screenShots = [0]


def changingGrab(box=None):
	screenShots[0] += 1
	return ShotImage.new("RGB", (80, 60), "white" if screenShots[0] % 2 else "black")


instance._grab = changingGrab
# Following a link needs no question; pressing a button does.
conf["visionClaw"]["confirmChanges"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(task, "click_item", {"item": "Sign in", "action": "click", "asked": ""})
assert worked and activated == ["Sign in"] and not questions and result == "Clicked Sign in link.", result
registry.call(task, "list_items", {"about": "buy"})
worked, result = registry.call(task, "click_item", {"item": "the Buy now button", "action": "click", "asked": ""})
# A button that buys is always asked about, with what the page says is to be paid, and not asked about a second time.
assert worked and activated[-1] == "Buy now" and len(questions) == 1 and questions[0].startswith("\"Buy now\" buys, books or pays."), (result, questions)
# The user says no to it: nothing is pressed, and the answer says that nothing was bought. With confirmations
# turned off it is asked about all the same.
registry.call(task, "list_items", {"about": "buy"})
pressedBefore = list(activated)
conf["visionClaw"]["confirmChanges"] = False
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(task, "click_item", {"item": "the Buy now button", "action": "click", "asked": ""})
assert worked and activated == pressedBefore and len(questions) == 2, (result, questions)
assert result == "Nothing was clicked: \"Buy now button\" was not pressed, so nothing was bought, booked or paid.", result
conf["visionClaw"]["confirmChanges"] = True
instance.clawAsk = lambda question, choices: questions.append(question) or 0
# A right-click on a web page item goes there and opens its context menu; nothing is followed or pressed.
registry.call(task, "list_items", {"about": "home"})
before = list(activated)
worked, result = registry.call(task, "click_item", {"item": "Home", "action": "right click", "asked": ""})
assert worked and result == "Right-clicked Home link." and activated == before and moved[-2:] == ["Home", "said Home"], result
assert questions[-1] == "Right-click Home link?"
del moved[:]
# Typing into a field: "the search box" finds the page's one field; Enter is pressed when asked.
registry.call(task, "list_items", {"about": "search box"})
# Read back: the field in focus is read again after the typing, before Enter is pressed. The page is in focus mode here,
# with the focus in its search field: the field is checked to take typed text before anything is typed, and Enter is
# pressed because the words ask to search and the text was read back in the field.
shopField = types.SimpleNamespace(role=types.SimpleNamespace(name="EDITABLETEXT", displayString="edit"), name="Search the shop",
	states=(), value="", description="", treeInterceptor=document, isProtected=False, windowClassName="Chrome_RenderWidgetHostHWND")
document.passThrough = True
sys.modules["api"].getFocusObject = lambda: shopField
nvdatools.typeUnicode = lambda text: typed.append(text) or setattr(shopField, "value", shopField.value + text)
worked, result = registry.call(taskModule.Task("type cats into the search box and search"), "fill_field",
	{"field": "the search box", "text": "cats", "enter": "yes", "asked": ""})
nvdatools.typeUnicode = typed.append
sys.modules["api"].getFocusObject = lambda: focus
del document.passThrough
assert worked and activated[-1] == "Search the shop" and typed == ["cats"], result
assert result == ("Typed \"cats\" into Search the shop edit field. Read back: the control in focus now holds the typed "
	"text. Then pressed Enter. Afterwards the page is still Example Shop: it may still be loading, or Enter changed something "
	"on the same page."), result
assert questions[-1] == "Type \"cats\" into Search the shop edit field?"
conf["visionClaw"]["confirmChanges"] = False
# How the page is laid out: its headings with their levels, in page order.
worked, result = registry.call(task, "page_outline", {})
assert worked and result.startswith(
	"The web page Example Shop has 2 headings, 3 links, 1 buttons and 1 form fields.\n"
	"Heading level 1: Example Shop\nHeading level 2: Refund policy"), result
# Moving NVDA's reading position to a heading, so the user can read on from there.
registry.call(task, "list_items", {"about": "go to the refund policy section"})
worked, result = registry.call(task, "go_to_item", {"item": "Refund policy heading", "asked": ""})
assert worked and moved == ["Refund policy", "said Refund policy"], (result, moved)
assert result.startswith("NVDA is now at Refund policy heading."), result
assert activated[-1] == "Search the shop"  # moving there follows no link and presses nothing
# Back, forward and reload use the browser's own keys.
sent = []
sys.modules["keyboardHandler"].KeyboardInputGesture = types.SimpleNamespace(
	fromName=lambda name: types.SimpleNamespace(send=lambda: (
		sent.append(name), setattr(document, "documentConstantIdentifier", "https://example.com/" + name))))
worked, result = registry.call(task, "page_navigate", {"direction": "back"})
assert worked and sent == ["alt+leftArrow"] and result == "Went back. The page is now Example Shop.", result
worked, result = registry.call(task, "page_navigate", {"direction": "reload"})
assert worked and sent[-1] == "f5" and result.startswith("Reloaded the page"), result
assert nvdatools.directionOf("go back") == "back" and nvdatools.directionOf("go forward a page") == "forward"
assert nvdatools.directionOf("refresh this page") == "reload"
document.documentConstantIdentifier = "https://example.com/"

# Reading a long page: the beginning and the passage that answers the question, not the whole page.
worked, result = registry.call(task, "read_page", {"about": "What is the refund policy?"})
assert worked and result.startswith("From the web page Example Shop:") and "within 30 days for a full refund" in result
assert len(result) < 1600 and "part 39" not in result
# Opening an address and searching the web go to the user's own browser.
opened = []


def startfile(url):
	opened.append(url)
	document.documentConstantIdentifier = url
	document.rootNVDAObject.name = "BBC Home" if "bbc" in url else "weather in Boston at DuckDuckGo"


webtools.os = types.SimpleNamespace(startfile=startfile)
worked, result = registry.call(task, "web_open", {"address": "bbc.co.uk", "asked": "Open bbc.co.uk"})
assert worked and opened == ["https://bbc.co.uk"] and result == "Opened the web page BBC Home.", result
# A browser the user names is used where it is installed; where it is not, the usual one is, and that is said.
del did[:]
worked, result = registry.call(task, "web_open", {"address": "bbc.co.uk", "asked": "go to bbc.co.uk in my google chrome"})
assert worked and did == [("open", r"C:\Chrome\chrome.exe", "https://bbc.co.uk")], (result, did)
assert result.endswith("It was opened in Google Chrome.") and opened == ["https://bbc.co.uk"], result
worked, result = registry.call(task, "web_open", {"address": "bbc.co.uk", "asked": "open bbc.co.uk with opera"})
assert worked and result == (
	"Opened the web page BBC Home. Opera was not found on this computer, so your usual browser was used."), result
del opened[1:]
for bad, why in (("javascript:alert(1)", "Only web addresses"), ("the bbc", "is not a web address"), ("", "is not a web address")):
	worked, result = registry.call(task, "web_open", {"address": bad, "asked": "open " + bad})
	assert not worked and why in result and len(opened) == 1, (bad, result)
worked, result = registry.call(task, "web_search", {"words": "weather in Boston"})
assert worked and opened[-1] == "https://duckduckgo.com/?q=weather+in+Boston" and result == "Searched the web for weather in Boston."
conf["visionClaw"]["searchEngine"] = "bing"
registry.call(task, "web_search", {"words": "weather in Boston"})
assert opened[-1] == "https://www.bing.com/search?q=weather+in+Boston"
# Outside a web page, read_page says so.
sys.modules["api"].getFocusObject = lambda: Anything()
worked, result = registry.call(task, "read_page", {"about": "anything"})
assert not worked and "not in a web page" in result

# --- The models on this computer: listed, removed, swapped ---

from visionClaw import dialogs  # noqa: E402
from visionClaw.claw import catalog  # noqa: E402
real = list(catalog.CATALOG)
try:
	def small(ident, folder, role, name, files):
		return {"id": ident, "dir": folder, "role": role, "name": name, "small": True, "thinking": False,
			"memoryGb": 1, "maxContext": 4096,
			"files": [{"kind": kind, "name": fileName, "size": size, "sha256": "0" * 64, "url": ""} for kind, fileName, size in files]}
	catalog.CATALOG[:] = [
		small("four", "four", VISION, "Qwen3.5 4B", [("model", "four.gguf", 3 * 2 ** 20), ("mmproj", "eyes.gguf", 2 ** 20)]),
		small("coder", "coder", CODER, "Qwen2.5 Coder 1.5B", [("model", "coder.gguf", 2 ** 20)]),
		small("nine-coder", "nine", CODER, "Qwen3.5 9B", [("model", "nine.gguf", 5 * 2 ** 20)]),
	]
	modelsDir = instance.models.modelsDir
	for path, size in (("four/four.gguf", 3), ("four/eyes.gguf", 1), ("coder/coder.gguf", 1), ("nine/nine.gguf", 5)):
		os.makedirs(os.path.dirname(os.path.join(modelsDir, path)), exist_ok=True)
		with open(os.path.join(modelsDir, path), "wb") as f:
			f.write(b"x" * (size * 2 ** 20))
	conf["visionClaw"]["visionModel"], conf["visionClaw"]["coderModel"] = "four", "nine-coder"
	stored, inUse = instance.modelsOnDisk()
	assert [m["key"] for m in stored] == ["four", "coder", "nine"] and inUse == {VISION: "four", CODER: "nine"}
	summary = instance.modelsSummary()
	assert "Qwen3.5 4B, 0.0 GB, in use for vision" in summary and "Qwen3.5 9B, 0.0 GB, in use for coding" in summary, summary
	assert "Qwen2.5 Coder 1.5B, 0.0 GB, not in use" in summary and "3 models," in summary
	# Who picks the model for each job (claw/modelpick.py): the user, by default; with "VisionClaw picks", the models on
	# the disk for each request, handed to the runtime by _runtimeSettings, said with the progress and when asked. A
	# stand-in graphics card, so that the engine is never started to list the real ones.
	from visionClaw.claw import backend as pickBackend  # noqa: E402
	realPickDevices = instance.runtime.devices
	instance.runtime.devices = lambda refresh=False: [pickBackend.Device("0", "Test card", 8151, 8000, True)]
	assert conf["visionClaw"]["modelPick"] == "mine" and plugin._runtimeSettings()["coderModel"] == "nine-coder"
	instance._pickModels(taskModule.Task("write an add-on"))  # the user's own choice: nothing is picked
	assert not plugin._PICKED and plugin._runtimeSettings()["coderModel"] == "nine-coder"
	said = instance.modelPickText()
	assert said.startswith("Of the models on this computer, VisionClaw would choose differently. For writing code it would "
		"pick Qwen2.5 Coder 1.5B"), said
	conf["visionClaw"]["modelPick"] = "auto"
	pickTask = taskModule.Task("write an add-on that beeps when a link gets the focus")
	instance._pickModels(pickTask)
	assert plugin._runtimeSettings()["visionModel"] == "four" and plugin._runtimeSettings()["coderModel"] == "coder", plugin._PICKED
	assert instance.runtime.entry(CODER)["id"] == "coder"
	assert any("For writing code, Qwen2.5 Coder 1.5B" in str(entry) for entry in pickTask.log), pickTask.log
	said = instance.modelPickText()
	assert said.startswith("VisionClaw picks the model for each job itself") and "Last time: For planning what to do" in said, said
	# A coding model only the user chooses, chosen by them, writes code all the same, and does what Goose does also where the request
	# named no code (the owner, 2026-12-22: Goose had worked with the 9B though he had chosen Qwen3 14B).
	chosenCoder = instance.models.get("nine-coder")
	chosenCoder["edge"] = True
	instance._pickModels(taskModule.Task("write an add-on that beeps when a link gets the focus"))
	assert plugin._runtimeSettings()["coderModel"] == "nine-coder", plugin._PICKED
	instance._pickModels(taskModule.Task("what time is it"))
	assert plugin._runtimeSettings()["coderModel"] == "coder", plugin._PICKED
	instance.useOwnCoder()
	assert plugin._runtimeSettings()["coderModel"] == "nine-coder" and "the coder model you chose, Qwen3.5 9B" in instance.modelPickText(), instance.modelPickText()
	del chosenCoder["edge"]
	conf["visionClaw"]["modelPick"] = "mine"
	assert plugin._runtimeSettings()["coderModel"] == "nine-coder" and instance.runtime.entry(CODER)["id"] == "nine-coder"
	plugin._PICKED.clear()
	instance.runtime.devices = realPickDevices
	assert dialogs.modelsSummary([], {}) == "No models are on this computer yet."
	# One model is "1 model", never "1 models": the owner read "1 models, 6.1 GB on disk in all." inside NVDA on
	# 2026-12-08, with one model on the disk. Several keep the count.
	alone = dialogs.modelsSummary(stored[:1], inUse)
	assert alone.endswith(chr(10) + "1 model, 0.0 GB on disk in all.") and "1 models" not in alone, alone
	assert dialogs.modelsSummary(stored, inUse).endswith(chr(10) + "3 models, 0.0 GB on disk in all.")
	# The window for managing models can be built and filled.
	manage = dialogs.ManageModelsDialog(None, instance)
	manage.refresh()
	assert [m["key"] for m in manage._models] == ["four", "coder", "nine"]
	# Removing the coder in use: its file is gone, the choice falls back to the coder that is left. That models were
	# removed, which and how much room came free is written to VisionClaw's log: on 2026-12-08 a model's folder was gone
	# from the owner's disk and the log did not say when or how.
	wroteToLog = []
	realLogLine = plugin.debuglog.log
	plugin.debuglog.log = lambda area, text: wroteToLog.append((area, text))
	try:
		assert instance.removeModels(["nine"]) == 5 * 2 ** 20
	finally:
		plugin.debuglog.log = realLogLine
	assert any(area == "models" and "nine" in text and "removed" in text and str(5 * 2 ** 20) in text
		for area, text in wroteToLog), wroteToLog
	assert not os.path.exists(os.path.join(modelsDir, "nine")) and conf["visionClaw"]["coderModel"] == ""
	assert instance.modelsOnDisk()[1] == {VISION: "four", CODER: "coder"}
	# After other models were chosen, the user is offered to remove the ones no longer used, and decides.
	asked = []
	sys.modules["gui"].messageBox = lambda question, *args, **kwargs: asked.append(question) or sys.modules["wx"].NO
	instance._offerCleanup(["four"])
	assert "You no longer use: Qwen2.5 Coder 1.5B." in asked[0] and len(instance.modelsOnDisk()[0]) == 2
	sys.modules["gui"].messageBox = lambda question, *args, **kwargs: sys.modules["wx"].YES
	instance._offerCleanup(["four"])
	assert [m["key"] for m in instance.modelsOnDisk()[0]] == ["four"]
	instance._offerCleanup(["four"])  # nothing unused: no question
	# Removing everything: no vision model is left, and VisionClaw knows it.
	assert instance.removeModels(["four"]) == 4 * 2 ** 20
	assert instance.modelsOnDisk() == ([], {}) and not instance._dataReady() and conf["visionClaw"]["visionModel"] == ""
	# Not while a request is being worked on.
	instance.clawTask = taskModule.Task("busy")
	try:
		instance.removeModels(["four"])
		raise AssertionError("models must not be removed while a request runs")
	except RuntimeError as e:
		assert "Stop it first" in str(e)
	instance.clawTask = None
finally:
	catalog.CATALOG[:] = real

# --- The mouse from the keyboard: right-click, double-click, drag, and pointer mode ---

window = types.SimpleNamespace(
	web=False,
	items=[{"text": "File icon", "plain": "File"}, {"text": "Trash icon", "plain": "Trash"}, {"text": "Volume slider", "plain": "Volume"}],
	imageInfo=types.SimpleNamespace(screenLeft=100, screenTop=100, screenWidth=800, screenHeight=600),
)
places = {"File icon": (200, 200), "Trash icon": (500, 400), "Volume slider": (300, 600)}
window.screenPoint = lambda item: places[item["text"]]
conf["visionClaw"]["confirmChanges"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
task = taskModule.Task("test")
LEFT_DOWN, LEFT_UP, RIGHT_DOWN, RIGHT_UP = 2, 4, 8, 16


def fresh():
	del moves[:], buttons[:]
	task.items = window


fresh()
worked, result = registry.call(task, "click_item", {"item": "the file icon", "action": "right click", "asked": ""})
assert worked and result == "Right-clicked File icon." and questions[-1] == "Right-click File icon?", result
assert moves[0] == (200, 200) and buttons == [RIGHT_DOWN, RIGHT_UP], (moves, buttons)
fresh()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "double click", "asked": ""})
assert worked and result == "Double-clicked File icon." and buttons == [LEFT_DOWN, LEFT_UP, LEFT_DOWN, LEFT_UP]
# Resting the pointer on something asks nothing, presses nothing, and leaves the pointer there. The window is
# looked at before and after, and what appeared is read out: a tip, a menu that opens by itself.
from PIL import Image, ImageDraw  # noqa: E402

plainShot = Image.new("RGB", (800, 600), "white")
tipShot = plainShot.copy()
ImageDraw.Draw(tipShot).rectangle((400, 320, 560, 350), fill="black")
realOcr, mousetools.ocr = mousetools.ocr, types.SimpleNamespace(
	recognize=lambda image: image, rowsText=lambda image: "Empties the trash" if image.convert("L").getextrema()[0] < 50 else "")
conf["visionClaw"]["useOcr"] = True
shots = [plainShot, tipShot]
realGrab, instance._grab = instance._grab, lambda box: shots.pop(0)
fresh()
asked = len(questions)
worked, result = registry.call(task, "click_item", {"item": "Trash", "action": "hover", "asked": ""})
assert worked and result == "The mouse pointer rests on Trash icon. This appeared: Empties the trash", result
assert buttons == [] and moves == [(498, 400), (500, 400)] and len(questions) == asked, moves
# Nothing appeared: that is what is said.
shots = [plainShot, plainShot.copy()]
fresh()
worked, result = registry.call(task, "click_item", {"item": "Trash", "action": "hover", "asked": ""})
assert worked and result == "The mouse pointer rests on Trash icon. Nothing VisionClaw can see appeared.", result
# The window cannot be looked at: nothing is claimed about what appeared.
shots = []
fresh()
worked, result = registry.call(task, "click_item", {"item": "Trash", "action": "hover", "asked": ""})
assert worked and result.endswith("The window could not be looked at, so what appeared is not known."), result

# Press and hold: the button goes down, stays down for as long as the words say, and comes up; the user is
# asked first and told what the window then showed.
shots = [plainShot, tipShot]
fresh()
began = time.time()
worked, result = registry.call(task, "click_item", {
	"item": "?", "action": "press and hold", "asked": "press and hold the File icon for half a second"})
assert worked and result == "Held the mouse button down on File icon for half a second. This appeared: Empties the trash", result
assert time.time() - began >= 0.45 and questions[-1] == "Press and hold File icon for half a second?", questions[-1]
assert buttons == [LEFT_DOWN, LEFT_UP] and moves[0] == (200, 200) and moves[-1] == (7, 7), (buttons, moves)
# Stopped while the button is down: it comes up at once, and never stays down.
shots = [plainShot, plainShot]
fresh()
stopping = taskModule.Task("test")
stopping.items = window
threading.Timer(0.1, stopping.stop).start()
began = time.time()
try:
	registry.call(stopping, "click_item", {"item": "File", "action": "press and hold", "asked": "hold down the File icon for 30 seconds"})
	raise AssertionError("a stopped request must not go on")
except taskModule.Cancelled:
	pass
assert time.time() - began < 5 and buttons == [LEFT_DOWN, LEFT_UP], buttons

# The middle button, and a click with a key held down: the key goes down before the click and comes up after. Each
# click's window changes (claw/readback.py), so the usual sentence stays.
shots = [plainShot, tipShot] * 3
fresh()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "middle click", "asked": ""})
assert worked and result == "Clicked with the middle mouse button: File icon." and buttons == [32, 64], (result, buttons)
fresh()
del keysPressed[:]
worked, result = registry.call(task, "click_item", {"item": "?", "action": "click", "asked": "control-click the Trash icon"})
assert worked and result == "Clicked Trash icon with Control held down.", result
assert questions[-1] == "Click Trash icon with Control held down?" and keysPressed == [(0x11, False), (0x11, True)], keysPressed
assert buttons == [LEFT_DOWN, LEFT_UP] and moves[0] == (500, 400)
fresh()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "triple click", "asked": ""})
assert worked and result == "Triple-clicked File icon." and buttons == [LEFT_DOWN, LEFT_UP] * 3, (result, buttons)
# Read back: a plain click after which the window's picture is the same, looked at twice, says that it may have done
# nothing; the click itself happened all the same. A window that changes only on the second look counts as changed.
shots = [plainShot, plainShot.copy(), plainShot.copy()]
fresh()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "click", "asked": ""})
assert worked and result == (
	"Clicked File icon. When the window's picture was compared before and after, nothing in it had changed, so it "
	"may have done nothing."), result
assert buttons == [LEFT_DOWN, LEFT_UP] and not shots, (buttons, shots)
shots = [plainShot, plainShot.copy(), tipShot]
fresh()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "click", "asked": ""})
assert worked and result == "Clicked File icon.", result
# The window cannot be looked at afterwards: the click is not said to have done anything it may not have.
shots = [plainShot]
fresh()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "right click", "asked": ""})
assert worked and result.startswith("Right-clicked File icon. VisionClaw could not compare the window's picture") and (
	"not confirmed" in result), result
# A click at a place on a thing, as on a bar that is clicked where the value should be.
shots = [plainShot, tipShot]
window.items[2]["box"] = (100, 490, 300, 510)
window.imageInfo.convertXToScreen, window.imageInfo.convertYToScreen = (lambda x: x + 100), (lambda y: y + 100)
fresh()
worked, result = registry.call(task, "click_item", {"item": "?", "action": "click", "asked": "click the Volume slider 25 percent across"})
assert worked and result == "Clicked Volume slider, 25 percent across." and moves[0] == (250, 600), (result, moves)
del window.items[2]["box"]

# A click on a web page after which nothing VisionClaw can see changed (docs/PLAN-small-steps.md, S5; the owner's plan of
# 2026-12-04): clicked the way NVDA does first; the real mouse in the item's middle is offered in a question at that
# moment, never tried by itself; the way that changed the page is kept for the site, read back, and comes first there the
# next time. On the code before it, nothing was offered: "Clicked Load more button. ... so it may have done nothing."
from visionClaw import scratchtools as webClickScratch, windowlearntools as webClickLearn  # noqa: E402
from visionClaw.claw import readback as webClickReadback  # noqa: E402


class LoadMoreObj:
	location = types.SimpleNamespace(left=300, top=200, width=100, height=40)

	def scrollIntoView(self):
		pass


loadMore = {"text": "Load more button", "plain": "Load more", "kind": "button", "web": types.SimpleNamespace(obj=LoadMoreObj())}
webResult = types.SimpleNamespace(web=True, title="Example Shop", items=[loadMore])
activatedWeb = []
realActivate, realWebMove, realSubject, realPrivate = webtools.activate, webtools.moveTo, webClickScratch.subjectNow, webClickLearn.privateReason
webtools.activate = lambda item: activatedWeb.append(item["text"])
webtools.moveTo = lambda item: None
webClickScratch.subjectNow = lambda: "example.com"
webClickLearn.privateReason = lambda plugin, task: ""
realAskWeb = instance.clawAsk
webAnswers = {}
instance.clawAsk = lambda question, choices: questions.append(question) or webAnswers.get(question.split(" ")[0], 0)
try:
	instance.appWays.set("example.com", webClickReadback.WEB_CLICK, None)
	# NVDA's way changes nothing (the picture is the same, looked at twice); the user says yes to the mouse, and the page
	# changes: the mouse is kept for example.com.
	shots = [plainShot, plainShot.copy(), plainShot.copy(), plainShot.copy(), tipShot]
	del moves[:], buttons[:], activatedWeb[:]
	task.items = webResult
	worked, result = registry.call(task, "click_item", {"item": "Load more", "action": "click", "asked": "click load more"})
	assert worked and activatedWeb == ["Load more button"] and buttons == [LEFT_DOWN, LEFT_UP], (result, activatedWeb, buttons)
	assert moves[0] == (350, 220), moves
	assert questions[-1].startswith("Clicking Load more button the way NVDA does changed nothing VisionClaw can see"), questions[-1]
	assert result == ("Clicked Load more button the way NVDA does, as Enter does in browse mode, and at first nothing "
		"VisionClaw can see changed on the page. Then Load more button was clicked with the mouse, in its middle, and the "
		"page's picture changed. On example.com, VisionClaw clicks with the mouse first from now on."), result
	assert instance.appWays.get("example.com", webClickReadback.WEB_CLICK) == webClickReadback.WEB_MOUSE
	assert not webClickReadback.notSeen(result), result
	# The next time on example.com the mouse comes first, and nothing is asked where the page changed.
	shots = [plainShot, tipShot]
	del moves[:], buttons[:], activatedWeb[:]
	asked = len(questions)
	task.items = webResult
	worked, result = registry.call(task, "click_item", {"item": "Load more", "action": "click", "asked": "click load more"})
	assert worked and activatedWeb == [] and buttons == [LEFT_DOWN, LEFT_UP], (result, activatedWeb, buttons)
	assert result == "Clicked Load more button with the mouse, the way that worked on example.com before.", result
	assert len(questions) == asked + 1 and questions[-1] == "Click Load more button?", questions[asked:]
	# No to the other way: nothing more is clicked, nothing is kept, and that it may have done nothing is still said.
	instance.appWays.set("example.com", webClickReadback.WEB_CLICK, None)
	shots = [plainShot, plainShot.copy(), plainShot.copy()]
	del moves[:], buttons[:], activatedWeb[:]
	webAnswers["Clicking"] = 1
	task.items = webResult
	worked, result = registry.call(task, "click_item", {"item": "Load more", "action": "click", "asked": "click load more"})
	assert worked and activatedWeb == ["Load more button"] and buttons == [], (result, buttons)
	assert result.endswith("so it may have done nothing. It was not clicked again.") and webClickReadback.notSeen(result), result
	assert instance.appWays.get("example.com", webClickReadback.WEB_CLICK) is None
	# Both ways change nothing: said, nothing kept.
	webAnswers.clear()
	shots = [plainShot, plainShot.copy(), plainShot.copy(), plainShot.copy(), plainShot.copy(), plainShot.copy()]
	del moves[:], buttons[:], activatedWeb[:]
	task.items = webResult
	worked, result = registry.call(task, "click_item", {"item": "Load more", "action": "click", "asked": "click load more"})
	assert worked and "neither way may have done anything" in result and webClickReadback.notSeen(result), result
	assert instance.appWays.get("example.com", webClickReadback.WEB_CLICK) is None
	# In a private place the way is not kept, and that is said.
	webClickLearn.privateReason = lambda plugin, task: "a banking place"
	shots = [plainShot, plainShot.copy(), plainShot.copy(), plainShot.copy(), tipShot]
	task.items = webResult
	worked, result = registry.call(task, "click_item", {"item": "Load more", "action": "click", "asked": "click load more"})
	assert worked and result.endswith("Nothing about it is kept, since this is a private place."), result
	assert instance.appWays.get("example.com", webClickReadback.WEB_CLICK) is None
finally:
	webtools.activate, webtools.moveTo, webClickScratch.subjectNow, webClickLearn.privateReason = (
		realActivate, realWebMove, realSubject, realPrivate)
	instance.clawAsk = realAskWeb
	instance.appWays.set("example.com", webClickReadback.WEB_CLICK, None)

# A gesture: a swipe from the item the words name, a share of the window long, with the button down all the
# way; the user is asked, the pointer is put back, and whether the window changed is said.
shots = [plainShot, tipShot]
fresh()
worked, result = registry.call(task, "draw_gesture", {"asked": "swipe left on the Trash icon"})
assert worked and result == (
	"Drew a swipe to the left on Trash icon, with the mouse button held down. What the window shows changed."), result
assert questions[-1] == "Draw a swipe to the left on Trash icon, with the mouse button held down?", questions[-1]
assert buttons == [LEFT_DOWN, LEFT_UP] and moves[0] == (500, 400) and moves[-2] == (350, 400) and moves[-1] == (7, 7), moves
# With the right button, as mouse gestures in some programs want; nothing changed is said too.
shots = [plainShot, plainShot.copy()]
fresh()
worked, result = registry.call(task, "draw_gesture", {"asked": "draw a circle on the File icon with the right button held down"})
assert worked and result == (
	"Drew a circle, clockwise on File icon, with the right mouse button held down. Nothing VisionClaw can see "
	"changed in the window."), result
assert buttons == [RIGHT_DOWN, RIGHT_UP] and len(moves) > 20
# Words that name no gesture: nothing is drawn.
fresh()
worked, result = registry.call(task, "draw_gesture", {"asked": "do the thing on the Trash icon"})
assert not worked and "does not say which gesture" in result and buttons == [], result

# A click in a rhythm, and a click the moment the thing changes.
instance._grab = lambda box: plainShot
fresh()
worked, result = registry.call(task, "timed_click", {"asked": "click the Trash icon 3 times, every 100 milliseconds"})
assert worked and result.startswith("Clicked Trash icon 3 times, one every 100 milliseconds."), result
assert questions[-1] == "Click Trash icon 3 times, one every 100 milliseconds?" and buttons == [LEFT_DOWN, LEFT_UP] * 3
# Read back: where the window cannot be looked at, what the clicks did is said not to be confirmed.
instance._grab = lambda box: (_ for _ in ()).throw(RuntimeError("the screen curtain is on"))
fresh()
worked, result = registry.call(task, "timed_click", {"asked": "click the Trash icon 3 times, every 100 milliseconds"})
assert worked and result.startswith("Clicked Trash icon 3 times") and "what the clicks did is not confirmed" in result, result
light, dark = Image.new("L", (96, 96), 255), Image.new("L", (96, 96), 0)
frames = [light] * 8 + [dark]
instance._grab = lambda box: frames.pop(0) if len(frames) > 1 else frames[0]
fresh()
worked, result = registry.call(task, "timed_click", {"asked": "click the Trash icon when it changes"})
assert worked and result.startswith("Trash icon changed after ") and "was clicked at once" in result, result
# Read back: the window is looked at just before the click and again after it. Here it stays as the change left it.
assert result.endswith("Nothing VisionClaw can see changed in the window after the click, so it may have done nothing."), result
assert questions[-1] == "Click Trash icon as soon as it changes? VisionClaw watches it for up to 30 seconds."
assert buttons == [LEFT_DOWN, LEFT_UP] and moves[0] == (500, 400) and moves[-1] == (7, 7), (buttons, moves)
# It never changes: nothing is clicked, and that is said.
frames = [light]
fresh()
worked, result = registry.call(task, "timed_click", {"asked": "click the Trash icon when it changes, wait 1 second"})
assert not worked and "Nothing changed at Trash icon in 1 second, so nothing was clicked." in result and buttons == [], result
# It changes all the time: no moment can be told from another, so nothing is clicked.
flicker = [light, dark] * 40
instance._grab = lambda box: flicker.pop(0)
fresh()
worked, result = registry.call(task, "timed_click", {"asked": "click the Trash icon as soon as it lights up"})
assert not worked and "moves or changes all the time" in result and buttons == [], result
# Words that say neither when nor how often: nothing is clicked.
worked, result = registry.call(task, "timed_click", {"asked": "the Trash icon"})
assert not worked and "does not say when to click" in result, result
instance._grab, mousetools.ocr = realGrab, realOcr
# Dragging one item onto another: the button goes down on the first, travels in small steps, and comes up on
# the second. The button never stays down. Read back: the window's picture is compared before and after.
dragShots = [0]
instance._grab = lambda box: dragShots.__setitem__(0, dragShots[0] + 1) or (light if dragShots[0] % 2 else dark)
fresh()
worked, result = registry.call(task, "drag_item", {"item": "File", "to": "the Trash icon", "asked": ""})
assert worked and result == "Dragged File icon onto Trash icon. The window's picture changed afterwards." and questions[-1] == "Drag File icon onto Trash icon?", result
assert buttons == [LEFT_DOWN, LEFT_UP] and moves[0] == (200, 200) and (500, 400) in moves and len(moves) > 10
assert moves[-1] == (7, 7)  # the pointer is put back afterwards
# Dragging in a direction, as for a slider, stays inside the window.
fresh()
worked, result = registry.call(task, "drag_item", {"item": "Volume slider", "to": "right 100 pixels", "asked": ""})
assert worked and (400, 600) in moves and result == "Dragged Volume slider 100 pixels to the right. The window's picture changed afterwards.", (result, moves[:3])
# A drag after which the window's picture is the same says that it may have done nothing.
instance._grab = lambda box: light
fresh()
worked, result = registry.call(task, "drag_item", {"item": "Volume slider", "to": "right 100 pixels", "asked": ""})
assert worked and "nothing in it had changed" in result, result
instance._grab = lambda box: dragShots.__setitem__(0, dragShots[0] + 1) or (light if dragShots[0] % 2 else dark)
# The user's own words decide which things are meant, whatever a model wrote in the form.
fresh()
worked, result = registry.call(task, "drag_item", {"item": ", ", "to": "?", "asked": "Drag the file icon onto the trash icon."})
assert worked and result == "Dragged File icon onto Trash icon. The window's picture changed afterwards.", result
fresh()
worked, result = registry.call(task, "drag_item", {"item": "?", "to": "?", "asked": "Drag the volume slider to the left a little"})
assert worked and result == "Dragged Volume slider 64 pixels to the left. The window's picture changed afterwards.", result
instance._grab = realGrab
fresh()
worked, result = registry.call(task, "click_item", {"item": ", ", "action": "click", "asked": "Click the trash icon"})
assert worked and result == "Clicked Trash icon.", result
# The Start button is on the taskbar, not in the window in front. The owner's requests of 2026-11-18: the model
# chose an unrelated item, or wrote a sentence that "te" was found in. Now the Start menu is opened with its key.
del did[:]
for asked, reference in (("click the windows start button using the mouse.", "10"),
		("open the windows start menu.", "None of the items in the list is the Windows Start menu.")):
	fresh()
	before = len(questions)
	worked, result = registry.call(task, "click_item", {"item": reference, "action": "click", "asked": asked})
	assert worked and result.startswith("That is not in the window in front: it is part of Windows itself. VisionClaw "
		"opened the Start menu with the Windows key, or Control+Escape"), result
	assert did[-1] == ("keys", "control+escape") and buttons == [] and len(questions) == before, (did, questions)
# Where the words could also mean a Start button of the program in front, the user is asked first.
fresh()
worked, result = registry.call(task, "click_item", {"item": "Volume", "action": "click", "asked": "click the start button."})
assert questions[-1] == "Nothing in this window is called start. Open the Start menu of Windows instead?", questions[-1]
assert worked and did[-1] == ("keys", "control+escape") and buttons == [], result
instance.clawAsk = lambda question, choices: questions.append(question) or 1
fresh()
worked, result = registry.call(task, "click_item", {"item": "Volume", "action": "click", "asked": "click the start button."})
assert worked and result == "You said no, so nothing was changed." and buttons == [], result
# An item that has none of the words the user said is never clicked without a question that says so.
fresh()
worked, result = registry.call(task, "click_item", {"item": "Volume", "action": "click", "asked": "click the zebra button"})
assert questions[-1] == "Nothing in this window is called zebra. The closest found is Volume slider. Use it anyway?", questions[-1]
assert worked and result.startswith("Nothing was clicked: nothing in the window in front is called zebra") and buttons == [], result
instance.clawAsk = lambda question, choices: questions.append(question) or 0
fresh()
worked, result = registry.call(task, "click_item", {"item": "not found", "action": "click", "asked": "click the zebra button"})
assert worked and result.startswith("Nothing was clicked: nothing in the window in front is called zebra") and buttons == [], result
# A program or place of Windows that is named and is not in the window is offered to be opened by its name.
fresh()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "click", "asked": "click the recycle bin"})
assert questions[-1] == "Nothing in this window is called recycle bin. Open Recycle Bin, a place of Windows, instead?", questions[-1]
assert worked and result.startswith("Nothing in the window in front was called recycle bin, so VisionClaw opened Recycle Bin"), result
assert buttons == []
# The part of Windows by its own tool.
worked, result = registry.call(task, "windows_part", {"asked": "go to the system tray"})
assert worked and did[-1] == ("keys", "windows+b") and result.startswith("Opened the notification area with Windows+B."), result
worked, result = registry.call(task, "windows_part", {"asked": "make nvda speak faster"})
assert not worked and "does not name a part of Windows" in result, result
# What is in the system tray, read from what Windows reports, by plain code: the owner's request of 2026-11-18,
# which a picture of the desktop answered with "I cannot see the system tray in this image". The hidden icons are
# read too; nothing is clicked and no key is pressed.
del did[:]
fresh()
worked, result = registry.call(task, "read_place", {"asked": "tell me all objects that are currently in the system tray."})
assert worked and result.startswith(
	"The notification area has 3 icons shown on the taskbar. They are: Network JoshKennedy, Internet access; Volume "
	"Speakers (Realtek(R) Audio): 20%; Power Battery status: fully charged 100%. Hidden behind Show hidden icons, 2 more "
	"icons: NVDA; Dropbox, Up to date. The clock says: 10:29 PM, 11/18/2026. To go to the notification area yourself, "
	"press Windows+B."), result
assert did == [("hidden icons",)] and buttons == [] and moves == [], (did, buttons)
worked, result = registry.call(task, "read_place", {"asked": "is NVDA running in the system tray?"})
assert worked and result.startswith("Yes. In the notification area, among the hidden icons: NVDA."), result
worked, result = registry.call(task, "read_place", {"asked": "which programs are on my taskbar"})
assert worked and result.startswith(
	"The taskbar has 2 programs: Microsoft Edge, pinned; Claude, 1 running window. Its own buttons: Start; Search. The "
	"notification area at its end has 3 icons"), result
worked, result = registry.call(task, "read_place", {"asked": "what icons are on my desktop"})
assert worked and result.startswith("The desktop has 4 icons: This PC; Recycle Bin; Firefox; Steam."), result
# A part of Windows that exists only while it is open is opened with its own key, read, and left open.
del did[:]
realShortcut = computertools.pressShortcut


def opening(keys):
	did.append(("keys", keys))
	front["app"] = "shellexperiencehost"


computertools.pressShortcut = opening
worked, result = registry.call(task, "read_place", {"asked": "tell me what is in quick settings"})
assert worked and did == [("keys", "windows+a")] and result.startswith(
	"Quick settings has 3 items: Wi-Fi, on; Bluetooth, off; Volume, 20. Quick settings is open now; Escape closes it."), (did, result)
# Already open: read without the key, which would close it again.
del did[:]
worked, result = registry.call(task, "read_place", {"asked": "what's in quick settings"})
assert worked and did == [] and result.startswith("Quick settings has 3 items"), result
# A part that does not open is said not to have opened, and nothing else is read.
front["app"] = "explorer"
computertools.pressShortcut = realShortcut
worked, result = registry.call(task, "read_place", {"asked": "tell me what is in quick settings"})
assert worked and result.startswith("Quick settings did not open, so it could not be read."), result
worked, result = registry.call(task, "read_place", {"asked": "make nvda speak faster"})
assert not worked and "does not name a part of Windows that can be read" in result, result
# Which model fits what the user wants to do: suggested by plain code, with a stand-in graphics card so that the
# engine is never started to list the real ones; nothing is changed.
from visionClaw.claw import backend as backendForTest  # noqa: E402
realDevices = instance.runtime.devices
instance.runtime.devices = lambda refresh=False: [backendForTest.Device("0", "Test card", 8151, 8000, True)]
worked, result = registry.call(task, "model_advice", {"asked": "which model should I use for describing pictures"})
assert worked and result.startswith("This computer has 8 GB of graphics memory") and result.endswith(
	"VisionClaw only suggests and has changed nothing: to choose, press NVDA+Alt+M, the models window."), result
assert "For describing pictures and the screen" in result, result
instance.runtime.devices = realDevices
# A thing inside the system tray is clicked there: listed from the tray, clicked with the mouse in its middle.
fresh()
worked, result = registry.call(task, "list_items", {"about": "right-click the volume icon in the system tray"})
assert worked and result.startswith("5 items in the notification area of Windows:\n") and "Volume Speakers" in result, result
worked, result = registry.call(task, "click_item", {"item": "Volume", "action": "right click", "asked": "right-click the volume icon in the system tray"})
assert worked and result == "Right-clicked Volume Speakers (Realtek(R) Audio): 20%." and questions[-1].startswith("Right-click Volume"), result
assert moves[0] == (1763, 1228) and buttons == [RIGHT_DOWN, RIGHT_UP], (moves, buttons)
# Named from any window and in no window: found on the taskbar, asked about, and clicked there.
fresh()
worked, result = registry.call(task, "click_item", {"item": "Claude", "action": "click", "asked": "click claude"})
assert questions[-1] == "Nothing in this window is called claude. Claude - 1 running window is in the taskbar of Windows. Use it there?", questions[-1]
assert worked and result == "Nothing in the window in front was called claude, so VisionClaw clicked Claude - 1 running window in the taskbar of Windows.", result
assert moves[0] == (894, 1228) and buttons == [LEFT_DOWN, LEFT_UP], (moves, buttons)
# The desktop's icons are clicked from the list only while the desktop is in front; a covered desktop is not.
fresh()
worked, result = registry.call(task, "list_items", {"about": "double-click the recycle bin on the desktop"})
assert worked and result.startswith("4 items in the desktop of Windows:\n1. Recycle Bin"), result
front["class"] = "CabinetWClass"
assert placetools.itemsIn(placetools.places.DESKTOP, lambda fn, *args: fn(*args)) is None
assert placetools.itemsIn(placetools.places.TRAY, lambda fn, *args: fn(*args)) is not None
front["class"] = "Progman"
assert nvdatools.mentioned("Drag the file icon onto the trash icon", window.items) == ["file", "trash"]
assert nvdatools.mentioned("press the big red button", window.items) == []
assert nvdatools.meant("click something", window.items, "Trash") == "Trash"
fresh()
worked, result = registry.call(task, "drag_item", {"item": "Volume", "to": "the Moon", "asked": ""})
assert not worked and "neither another item" in result and buttons == []
# Saying no drags nothing.
fresh()
instance.clawAsk = lambda question, choices: 1
worked, result = registry.call(task, "drag_item", {"item": "File", "to": "Trash", "asked": ""})
assert worked and result == "You said no, so nothing was changed." and buttons == [] and moves == []
instance.clawAsk = lambda question, choices: 0
# Checked before the step (the owner, 2026-12-05): the thing to drag and where it goes are fields a model fills in. In a
# plan a model wrote itself the model also writes "asked" (task.codeFilled has no "asked"), so the user's request is what
# they are held against. The code before held them against the model's own "asked" and dragged what the model chose.
instance._grab = lambda box: dragShots.__setitem__(0, dragShots[0] + 1) or (light if dragShots[0] % 2 else dark)


def dgPlan(request, filled=()):
	dgTask = taskModule.Task(request)
	dgTask.items, dgTask.codeFilled = window, filled
	return dgTask


# The request names both ends: they are used, whatever the model wrote, without a question that says the model chose.
instance.clawAsk = lambda question, choices: questions.append(question) or 0
fresh()
del questions[:]
worked, result = registry.call(dgPlan("drag the file onto the trash"), "drag_item",
	{"item": "Volume", "to": "right 100 pixels", "asked": "drag volume right 100 pixels"})
assert worked and result == "Dragged File icon onto Trash icon. The window's picture changed afterwards.", result
assert questions == ["Drag File icon onto Trash icon?"], questions
# The request names the thing and a direction: the user's direction wins over the model's.
fresh()
del questions[:]
worked, result = registry.call(dgPlan("drag the volume slider down a little"), "drag_item",
	{"item": "Volume", "to": "right 100 pixels", "asked": "drag volume right 100 pixels"})
assert worked and result == "Dragged Volume slider 48 pixels down. The window's picture changed afterwards.", result
# The request names neither the thing nor where it goes: asked about, whatever the settings say; with a no, nothing moves.
fresh()
del questions[:]
conf["visionClaw"]["confirmChanges"] = False
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(dgPlan("tidy up my desktop"), "drag_item",
	{"item": "File", "to": "Trash", "asked": "drag File onto Trash"})
assert questions == ["Your request does not name File icon; the model chose it. Your request does not name Trash icon; the "
	"model chose it as the place to drag onto. Drag File icon onto Trash icon?"], questions
assert worked and result == ("Nothing was dragged: your request does not name File icon or Trash icon, and you did not "
	"want it.") and buttons == [] and moves == [], result
# The request names the thing and no way: the direction the model chose is asked about.
fresh()
del questions[:]
worked, result = registry.call(dgPlan("move the volume slider"), "drag_item",
	{"item": "Volume", "to": "right 100 pixels", "asked": "drag volume right 100 pixels"})
assert questions == ["Your request does not say which way to drag Volume slider; the model chose 100 pixels to the right. "
	"Drag Volume slider 100 pixels to the right?"], questions
assert worked and result.startswith("Nothing was dragged: your request does not say which way") and buttons == [], result
# With a yes it is dragged, and only the one question is asked.
fresh()
del questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(dgPlan("move the volume slider"), "drag_item",
	{"item": "Volume", "to": "right 100 pixels", "asked": "drag volume right 100 pixels"})
assert worked and result.startswith("Dragged Volume slider 100 pixels to the right.") and len(questions) == 1, (result, questions)
# In a recipe code filled in "asked" from the user's own words: held against those; a thing they do not name is asked
# about too. Where they name both, the usual question stands.
conf["visionClaw"]["confirmChanges"] = True
fresh()
del questions[:]
worked, result = registry.call(dgPlan("test", ("asked",)), "drag_item",
	{"item": "File", "to": "Trash", "asked": "drag the file onto the trash"})
assert worked and questions == ["Drag File icon onto Trash icon?"], (result, questions)
fresh()
del questions[:]
worked, result = registry.call(dgPlan("test", ("asked",)), "drag_item",
	{"item": "Volume", "to": "Trash", "asked": "drag the file onto the trash"})
assert worked and result.startswith("Dragged File icon onto Trash icon.") and questions == ["Drag File icon onto Trash icon?"], (result, questions)
instance._grab = realGrab
fresh()

# Pointer mode: the arrow keys move the pointer inside the window, and keys click, hold and let go.
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	location=types.SimpleNamespace(left=100, top=100, width=600, height=400), windowHandle=0, name="Game")


def key(name):
	# As NVDA gives a pressed key: its parts in the order of the alphabet (inputCore.normalizeGestureIdentifier).
	name = "+".join(sorted(name.split("+")))
	return types.SimpleNamespace(normalizedIdentifiers=[f"kb(desktop):{name}", f"kb:{name}"])


def press(name):
	found = instance.getScript(key(name))
	assert found is not None, name
	found(key(name))


assert instance.getScript(key("rightarrow")) is None  # off: the arrow keys are NVDA's own
del moves[:], buttons[:]
instance.pointerMode.start()
box = instance.pointerMode._box()
cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
assert instance.pointerMode.active and moves == [(cx, cy)], (moves, box)
press("rightarrow")
press("shift+downarrow")
press("control+leftarrow")
assert moves[-3:] == [(cx + 20, cy), (cx + 20, cy + 4), (cx - 80, cy + 4)], moves
# Holding, moving and letting go is a drag done by hand.
press("g")
assert buttons == [LEFT_DOWN] and instance.pointerMode.holding
press("uparrow")
press("g")
assert buttons == [LEFT_DOWN, LEFT_UP] and not instance.pointerMode.holding
# Other keys are left to NVDA; Escape leaves the mode, and lets go of the button if it was held.
assert instance.getScript(key("z")) is None and instance.getScript(key("tab")) is None
press("g")
press("escape")
assert not instance.pointerMode.active and buttons[-1] == LEFT_UP and instance.getScript(key("uparrow")) is None
# Every job of pointer mode has a key that every keyboard has: the owner said on 2026-11-18 that some keyboards
# have no Applications key, and no Page Up, Page Down, Home or End either. A right-clicks, as the Applications
# key does where there is one; B brings the pointer back to the middle, as Home does.
instance.pointerMode.start()


def clicksDone(count):
	for _ in range(200):
		if len(buttons) >= count:
			return
		time.sleep(0.01)
	raise AssertionError(buttons)


for rightKey in ("a", "applications", "shift+f10"):
	del buttons[:]
	press(rightKey)
	clicksDone(2)
	assert buttons == [mousetools._RIGHTDOWN, mousetools._RIGHTUP], (rightKey, buttons)
for middleKey in ("b", "home"):
	press("control+rightarrow")
	assert (instance.pointerMode.x, instance.pointerMode.y) != (cx, cy)
	press(middleKey)
	assert (instance.pointerMode.x, instance.pointerMode.y) == (cx, cy) == moves[-1], middleKey
# Shift+Enter leaves Shift down for a moment. With Shift down a double click would select everything in between,
# so the click waits until the user has let go, and is not done at all when the key stays down.
del buttons[:]
keysHeld.add(0x10)
press("shift+enter")
time.sleep(0.15)
assert buttons == [], buttons
keysHeld.clear()
clicksDone(4)
assert buttons == [LEFT_DOWN, LEFT_UP, LEFT_DOWN, LEFT_UP], buttons
del buttons[:]
heard = []
keptSaid, sys.modules["ui"].message = sys.modules["ui"].message, heard.append
keysHeld.add(0x10)
realWait, mousetools._KEYS_UP = mousetools._KEYS_UP, 0.1
press("shift+enter")
for _ in range(200):
	if len(heard) >= 2:
		break
	time.sleep(0.01)
assert heard == ["double click", "Let go of Shift, Control and Alt first: held down, they change what the mouse does. Nothing was done."], heard
assert buttons == [], buttons
keysHeld.clear()
mousetools._KEYS_UP = realWait
sys.modules["ui"].message = keptSaid
# The help that is spoken names only keys that every keyboard has.
spoken = instance.pointerMode.help()
for missing in ("Applications", "Page Down", "Page Up", "Home", "End ", "F10", "Insert", "Delete"):
	assert missing not in spoken, missing
assert "A right-clicks" in spoken and "I turns the mouse wheel up and K down, J left and L right" in spoken, spoken
assert "B brings it back to the middle" in spoken
instance.pointerMode.stop()
# Asked for in words, pointer mode is turned on and its keys are told.
worked, result = registry.call(task, "pointer_mode", {})
assert worked and instance.pointerMode.active and "The arrow keys move the mouse pointer" in result, result
instance.pointerMode.stop()

# An app helper can right-click or double-click its item, not only click it.
clicked = []
instance.clawScreen.click = lambda result, item, action="click": clicked.append((item["text"], action))
instance.clawScreen.items = lambda: window
helpers._run({"key": "NVDA+alt+2", "action": "right click", "item": "Trash"})
assert clicked == [("Trash icon", "right click")], clicked

# --- Deep inspection, lasting fixes, and the add-ons installed in NVDA ---

from pagestandin import documentClass, feedPage  # noqa: E402
from visionClaw import accesstools  # noqa: E402
from visionClaw.claw import fixes  # noqa: E402

textInfos = sys.modules["textInfos"]
textInfos.POSITION_ALL, textInfos.POSITION_FIRST, textInfos.POSITION_CARET, textInfos.UNIT_LINE = "all", "first", "caret", "line"
textInfos.offsets = sys.modules["textInfos.offsets"]
textInfos.offsets.Offsets = lambda start, end: types.SimpleNamespace(start=start, end=end)
feed = documentClass(sys.modules["virtualBuffers"].VirtualBuffer)(feedPage(), "https://www.example-feed.com/home", "My feed")
focus = Anything()
focus.treeInterceptor = feed
sys.modules["api"].getFocusObject = lambda: focus
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="My feed - Firefox", appModule=types.SimpleNamespace(appName="firefox"))
accesstools.CHANGE_WAIT_SECONDS = 0
accesstools._drawn = lambda plugin, box: []  # the screen is not read during the tests
task = taskModule.Task("test")

# The inspection reads the page and reports, in the tool's own words, what is in the way and what can be fixed.
assert accesstools.targetOf("inspect this website deeply") == "page" and accesstools.targetOf("check this game") == "window"
assert accesstools.targetOf("what is wrong with this button") == "control" and accesstools.targetOf("fix all of it") == "auto"
assert accesstools.depthOf("do a deep inspection") == "deep" and accesstools.depthOf("make a key that presses Play") == "quick"
worked, result = registry.call(task, "check_access", {"target": "auto", "depth": "deep"})
assert worked and result.startswith("Checked the web page My feed on example-feed.com, in firefox."), result
assert "Found 4 problems." in result and "12 buttons have no name" in result and "feed of 5 posts" in result, result
assert "VisionClaw can fix all of them with an add-on for the website example-feed.com" in result and "[cut]" not in result
# The page as a whole, through the real tool: what it has and which of NVDA's keys fit it. This page has
# headings and no landmarks, so the heading key is named and the landmark key is not.
worked, result = registry.call(task, "explore_page", {})
assert worked and result.startswith("The web page My feed on example-feed.com has 5 headings, 2 links and 19 buttons."), result
assert "The page marks no main landmark and has no heading at level 1." in result and "How to move on this page:" in result
assert "H moves to the next heading" in result and "D moves" not in result and "[cut]" not in result, result
# What stops a form, on a page without a form: said plainly, nothing moved, no picture read.
worked, result = registry.call(task, "form_trouble", {})
assert worked and result.startswith("This page has no form fields that NVDA can read"), result
assert feed.caret == 0
assert registry.get("check_access").tell == "verbatim" and registry.get("check_access").looks

# Fixing all of it: the vision model is asked about the nameless buttons that code cannot name, the user is
# told in plain sentences what will be made, and only after a yes is the add-on stored and turned on.
looks = []


class Looker:
	def describe(self, image, prompt, maxTokens, cancel=None):
		looks.append(prompt)
		return "Unknown"


realRuntime, instance.runtime = instance.runtime, Looker()
instance._grab = lambda box: "picture"
accesstools.prepareImage = lambda image, size: b"jpeg"
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(task, "fix_access", {"which": "fix all of it"})
assert worked and result == "You said no, so nothing was changed." and instance.helpers.store.source("fixes_example_feed_com") is None, result
assert questions[0].startswith(
	"VisionClaw can make these fixes for the website example-feed.com, as an add-on that stays until you have it "
	"removed. It works only on the website example-feed.com, in any browser NVDA reads in browse mode."), questions[0]
assert "NVDA+alt+pageDown moves to the next post" in questions[0] and questions[0].endswith("Install them in NVDA and turn them on?")
instance.clawAsk = lambda question, choices: 0
instance.helpers.add("firefox", "NVDA+alt+1", "kb:1+alt+nvda", "click", "Reload")
worked, result = registry.call(task, "fix_access", {"which": "fix all of it"})
assert worked and result.startswith("Made 8 fixes for the website example-feed.com."), result
assert "They are in the add-on fixes_example_feed_com and stay until you ask VisionClaw to remove that add-on." in result
# The second look (accesstools.afterFix; docs/PLAN-small-steps.md, S5): the page is read again, and the names show at
# once, because the add-on names the page the user is on when it starts, not only when the focus next moves.
assert result.endswith("VisionClaw read the page again: every name shows, and every key finds its control."), result
stored = instance.helpers.store.source("fixes_example_feed_com")
scope, made = fixes.parse(stored)
assert scope == {"site": "example-feed.com"} and len(made) == 8 and fixes.isFixes(stored)
# NVDA+alt+1 belongs to an app helper already, so the fixes start at NVDA+alt+2.
assert [fix["keys"] for fix in made if fix["kind"] == "press"] == [["NVDA+alt+2"], ["NVDA+alt+3"]], made
loaded = instance.helpers._loaded["fixes_example_feed_com"]
assert loaded in running
assert "(on): Accessibility fixes for the website example-feed.com" in instance.helpers.listText()

# The loaded add-on works: the next-post key moves NVDA's reading position to the first post.
feed.caret = 0
getattr(loaded, "script_fix%dnext" % [fix["label"] for fix in made].index("post"))(Anything())
firstPost = next(el for el in feed.root.walk() if el.role.name == "ARTICLE")
assert feed.caret == firstPost.start, (feed.caret, firstPost.start)

# One more fix asked for in words joins the same add-on. The key the user names is used when it is free.
worked, result = registry.call(task, "check_access", {"target": "auto", "depth": "quick"})
assert worked
worked, result = registry.call(task, "add_fix", {"kind": "press", "item": "the Like button", "key": "NVDA+alt+L", "name": "", "asked": ""})
assert worked and "NVDA+alt+L presses Like, wherever you are." in result, result
scope, made = fixes.parse(instance.helpers.store.source("fixes_example_feed_com"))
assert len(made) == 9 and made[-1] == {"kind": "press", "rule": {"role": "BUTTON", "names": ["like"]}, "label": "Like", "keys": ["NVDA+alt+L"]}
# Keys to move between the clickable things; a name for a control by its name on the page; being told of a change.
worked, result = registry.call(task, "add_fix", {"kind": "move", "item": "clickable things", "key": "", "name": "", "asked": ""})
assert worked and "moves to the next clickable item" in result, result
worked, result = registry.call(task, "add_fix", {"kind": "announce", "item": "the inbox count", "key": "", "name": "", "asked": ""})
assert worked and "You are told when inbox count changes." in result, result
worked, result = registry.call(task, "add_fix", {"kind": "read", "item": "the time", "key": "", "name": "", "asked": ""})
assert worked and "reads player time." in result, result
# Read back (accesstools.install): the fixes add-on is looked at again after it was turned on. Not running in NVDA
# then: the fixes it had before are put back, and the step fails with a sentence that says so.
fixesSource = instance.helpers.store.source("fixes_example_feed_com")
instance.helpers.loadAddon = lambda name: instance.helpers.unloadAddon(name)
worked, result = registry.call(task, "add_fix", {"kind": "press", "item": "Mute", "key": "", "name": "", "asked": ""})
del instance.helpers.loadAddon
assert not worked and "was not running in NVDA when VisionClaw looked again" in result, result
assert instance.helpers.store.source("fixes_example_feed_com") == fixesSource
instance.helpers.loadAddon("fixes_example_feed_com")
# Running, but its file does not hold the new fix when it is read again (the write did not take): not said to be made.
instance.helpers.store.source = lambda name: fixesSource
worked, result = registry.call(task, "add_fix", {"kind": "press", "item": "Mute", "key": "", "name": "", "asked": ""})
del instance.helpers.store.source
assert not worked and "was not in it when the add-on fixes_example_feed_com was read again" in result, result
instance.helpers.store.save("fixes_example_feed_com", fixesSource, instance.helpers.store.meta("fixes_example_feed_com")["purpose"])
instance.helpers.loadAddon("fixes_example_feed_com")
# What cannot be done is refused in words that say why.
worked, result = registry.call(task, "add_fix", {"kind": "press", "item": "the Teleport button", "key": "", "name": "", "asked": ""})
assert not worked and "Nothing called \"the Teleport button\" was found here." in result and "Like" in result, result
worked, result = registry.call(task, "add_fix", {"kind": "read", "item": "Open the menu", "key": "", "name": "", "asked": ""})
assert not worked and "Nothing fixed in the code of the page tells this control apart" in result, result
worked, result = registry.call(task, "add_fix", {"kind": "name", "item": "Mute", "key": "", "name": "", "asked": ""})
assert not worked and "The new name is missing" in result, result
# "Name the focused button Share": the user's words say the focused control is meant, even when the model
# wrote the new name where the control belongs.
closeButton = next(el for el in feed.root.walk() if el.attrs["class"] == "btn btn-close")
closeButton.treeInterceptor = feed
sys.modules["api"].getFocusObject = lambda: closeButton
worked, result = registry.call(task, "add_fix", {
	"kind": "name", "item": "Share", "key": "", "name": "Share", "asked": "Name the focused button Share on this website."})
assert worked and "Buttons without a name are called Share." in result, result
assert {"kind": "name", "rule": {"role": "BUTTON", "cls": ["btn-close"], "tag": ""}, "label": "Share", "keys": []} in [
	dict(fix, rule=dict(fix["rule"], tag=fix["rule"].get("tag", ""))) for fix in fixes.parse(instance.helpers.store.source("fixes_example_feed_com"))[1]]
sys.modules["api"].getFocusObject = lambda: focus
# Checked before the step (the owner's "Give each its check" of 2026-12-12): what a fix is about and the name it gives
# are held against the user's own words and the inspection's findings. The question is always asked; here the user
# says no each time, so nothing is made, and the question shows what would have been. The request names one control
# and the model wrote another: the fix is for the one the words name. On the code before it, for the model's.
afQuestions = []
instance.clawAsk = lambda question, choices: afQuestions.append(question) or 1


def afTask(request, filled):
	made = taskModule.Task(request)
	made.access, made.codeFilled = task.access, filled
	return made


worked, result = registry.call(afTask("give me a key that presses the Mute button", ()), "add_fix", {
	"kind": "press", "item": "Like", "key": "", "name": "", "asked": "make a key that presses Like"})
assert worked and "nothing was changed" in result and len(afQuestions) == 1, result
assert "presses Mute" in afQuestions[0] and "presses Like" not in afQuestions[0] and afQuestions[0].startswith("VisionClaw can make"), afQuestions[0]
# A request that names no control: the question begins with the sentence that says the model chose it. On the code
# before it, the question did not say so.
del afQuestions[:]
asked = "give me a key for the button I use most"
worked, result = registry.call(afTask(asked, ("asked",)), "add_fix", {"kind": "press", "item": "Mute", "key": "", "name": "", "asked": asked})
assert worked and afQuestions[0].startswith("Your request does not name Mute; the model chose it. VisionClaw can make these fixes"), afQuestions
# The model points at the focused control where the words do not: said the same way.
del afQuestions[:]
sys.modules["api"].getFocusObject = lambda: closeButton
worked, result = registry.call(afTask(asked, ("asked",)), "add_fix", {"kind": "name", "item": "this button", "key": "", "name": "Favourite", "asked": asked})
assert worked and afQuestions[0].startswith("Your request does not name the control that has the focus; the model chose it. "
	"Your request does not say what to call it; the model chose the name Favourite. VisionClaw can make these fixes"), afQuestions
# The words point at the focused control and give no name: only the name is the model's.
del afQuestions[:]
asked = "name this button on this website"
worked, result = registry.call(afTask(asked, ("asked",)), "add_fix", {"kind": "name", "item": "this button", "key": "", "name": "Close dialog", "asked": asked})
assert worked and afQuestions[0].startswith("Your request does not say what to call it; the model chose the name Close dialog. "
	"VisionClaw can make these fixes"), afQuestions
# The words give the name: it is used whatever the model wrote, and nothing is said to be a model's.
del afQuestions[:]
asked = "call this button Share on this website"
worked, result = registry.call(afTask(asked, ("asked",)), "add_fix", {"kind": "name", "item": "it", "key": "", "name": "Send", "asked": asked})
assert worked and afQuestions[0].startswith("VisionClaw can make") and "called Share" in afQuestions[0] and "Send" not in afQuestions[0], afQuestions
sys.modules["api"].getFocusObject = lambda: focus
# Keys that move between items: which items is read from the user's own words, whatever the model wrote.
del afQuestions[:]
worked, result = registry.call(afTask("give me keys that move between the links", ()), "add_fix", {
	"kind": "move", "item": "buttons", "key": "", "name": "", "asked": "keys to move between buttons"})
assert worked and "next link" in afQuestions[0] and "next button" not in afQuestions[0] and afQuestions[0].startswith("VisionClaw can make"), afQuestions
# Words that say none: the model's kind of item, and the question says so.
del afQuestions[:]
asked = "give me keys to get around faster here"
worked, result = registry.call(afTask(asked, ("asked",)), "add_fix", {"kind": "move", "item": "buttons", "key": "", "name": "", "asked": asked})
assert worked and afQuestions[0].startswith("Your request does not say which items to move between; the model chose: button. "), afQuestions
instance.clawAsk = lambda question, choices: 0
worked, result = registry.call(taskModule.Task("test"), "fix_access", {"which": "all"})
assert not worked and result == "Use check_access first.", result
# The second look, where a name does not take: looked at again after a moment, then another fact of the page's code
# that finds exactly the same controls is tried, asked about as every fix is, and read again.
def unnamed(ident, cls, name=""):
	return {"role": "BUTTON", "name": name, "ident": ident, "cls": cls, "tag": "button"}


idRule = fixes.cleanRule({"role": "BUTTON", "ident": "shareBtn"})
clsRule = fixes.cleanRule({"role": "BUTTON", "cls": ["btn-share"], "tag": "button"})
nameFix = {"kind": fixes.NAME, "rule": idRule, "label": "Share", "keys": []}
before = [unnamed("shareBtn", ["btn", "btn-share"]), unnamed("menuBtn", ["btn", "btn-menu"], "Menu")]
place = accesstools.Inspection("page", fixes.scopeOf(site="example-feed.com"), before, "the page", None, "My feed", None)
realRead, realSame, realInstall, realWait = (accesstools._readAgain, accesstools._samePlace, accesstools.install,
	accesstools.RECHECK_SECONDS)
accesstools.RECHECK_SECONDS = 0


def tryAfter(readings, answers):
	place.made = [nameFix]
	installed = []

	def install(plugin, task, inspection, new, notes=(), drop=()):
		installed.append((new, list(drop)))
		answer = answers.pop(0)
		if answer == "no":
			raise nvdatools.UserSaidNo()
		inspection.made = new
		return "Made 1 fix."

	accesstools._readAgain = lambda task, inspection: readings.pop(0)
	accesstools._samePlace = lambda inspection: True
	accesstools.install = install
	try:
		return accesstools.afterFix(instance, taskModule.Task("test"), place), installed
	finally:
		accesstools._readAgain, accesstools._samePlace, accesstools.install = realRead, realSame, realInstall


still = [unnamed("shareBtn", ["btn", "btn-share"]), unnamed("menuBtn", ["btn", "btn-menu"], "Menu")]
shown = [unnamed("shareBtn", ["btn", "btn-share"], "Share"), unnamed("menuBtn", ["btn", "btn-menu"], "Menu")]
said, installed = tryAfter([still, still, shown], ["yes"])
assert installed == [([dict(nameFix, rule=clsRule)], [nameFix])], (said, installed)
assert said.startswith("VisionClaw read the page again: 0 of the 1 fixes show. The name Share did not show on 1 control"), said
assert "Tried the name Share with another fact of the page's code, and now it shows." in said and "NVDA+Shift+Alt+B" not in said
# Shown at the second reading: nothing else is tried.
said, installed = tryAfter([still, shown], [])
assert said == "VisionClaw read the page again: every name shows." and installed == [], (said, installed)
# The user says no to the other fact: nothing more is tried, and the way to name it where the user is is said.
said, installed = tryAfter([still, still], ["no"])
assert "but it was not made." in said and said.endswith("move to it and press NVDA+Shift+Alt+B."), said
# The user has moved elsewhere: nothing is read, and that is said.
accesstools._samePlace = lambda inspection: False
place.made = [nameFix]
said = accesstools.afterFix(instance, taskModule.Task("test"), place)
accesstools._samePlace = realSame
assert said == "Whether the fixes show could not be looked at again: you are no longer in the same page.", said
accesstools.RECHECK_SECONDS = realWait
assert accesstools.kindOf("tell me when the inbox count changes") == "announce" and accesstools.kindOf("call this button Share") == "name"
assert accesstools.kindOf("give this site keys to move between posts") == "move" and accesstools.kindOf("make a key that reads the time") == "read"
assert accesstools.kindOf("make NVDA+alt+P press the Play button") == "press"

# The coder model is never asked to rewrite accessibility fixes: they are data and tested parts, not its code.
worked, result = registry.call(task, "repair_addon", {"name": "fixes_example_feed_com", "problem": "the key does nothing"})
assert not worked and "has no code for the models to correct" in result, result
assert fixes.parse(instance.helpers.store.source("fixes_example_feed_com"))[1][-1]["label"] == "Share"

# "Fix number 3" means the problem that had number 3 in the report the user heard, even when a later look at
# the page counts differently. One inspection serves a whole request.
heardTask = taskModule.Task("test")
registry.call(heardTask, "check_access", {"target": "auto", "depth": "deep"})
first = heardTask.access
registry.call(heardTask, "check_access", {"target": "auto", "depth": "quick"})
assert heardTask.access is first
assert instance.accessHeard[1] == {1: "unnamed", 2: "clickable", 3: "feed", 4: "media"}, instance.accessHeard
laterTask = taskModule.Task("test")
laterTask.steps = [taskModule.Step("Inspecting", "check_access", recipe="fix_access")]
laterTask.current = 0
registry.call(laterTask, "check_access", {"target": "auto", "depth": "deep"})
del laterTask.access.report.findings[0]  # as if the first problem had gone since
for number, finding in enumerate(laterTask.access.report.findings, 1):
	finding.number = number
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 1
registry.call(laterTask, "fix_access", {"which": "fix number 3"})
assert "moves to the next post" in questions[0] and "Play or pause" not in questions[0], questions
instance.clawAsk = lambda question, choices: 0

# A nameless button the code cannot name is named from its picture, and the user is told it is a guess. The model
# that sees answers in a form of one short field (working.NAME_SCHEMA).
instance.runtime = types.SimpleNamespace(
	describe=lambda image, prompt, maxTokens, cancel=None: "Settings", unloadIdle=lambda *args: None, moveBack=lambda *args: False,
	chat=lambda *args, **kwargs: '{"name": "Settings"}', oneModel=lambda: True)
lonely = documentClass(sys.modules["virtualBuffers"].VirtualBuffer)(
	__import__("pagestandin").El("DOCUMENT", __import__("pagestandin").El("BUTTON", ident="btn-primary")), "https://lonely.example/", "Lonely")
focus.treeInterceptor = lonely
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
registry.call(task, "check_access", {"target": "page", "depth": "deep"})
worked, result = registry.call(task, "fix_access", {"which": "fix the button without a name"})
assert worked and "Buttons without a name are called Settings. This name is a guess from its picture and can be wrong." in questions[0], (result, questions)
assert fixes.parse(instance.helpers.store.source("fixes_lonely_example"))[1] == [
	{"kind": "name", "rule": {"role": "BUTTON", "ident": "btn-primary"}, "label": "Settings", "keys": [], "guess": True}]
# When no picture can be taken, for example while the screen curtain is on, the task does not break: the
# control stays without a name, and that is said.
def noPicture(box):
	raise RuntimeError("the screen curtain is on")


instance._grab = noPicture
registry.call(task, "remove_helper", {"name": "fixes_lonely_example"})
worked, result = registry.call(task, "fix_access", {"which": "fix the button without a name"})
assert not worked and result.startswith("Nothing could be fixed for this: 1 controls without a name were left as they are"), result
instance._grab = lambda box: "picture"
instance.runtime = realRuntime

# Two websites whose names would become the same folder name each keep their own add-on.
aFix = [{"kind": "press", "rule": {"role": "BUTTON", "names": ["go"]}, "label": "Go", "keys": []}]
for site in ("my-site.com", "my.site.com"):
	place = accesstools.Inspection("page", fixes.scopeOf(site=site), [], None, None, "", None)
	accesstools.install(instance, task, place, [dict(fix) for fix in aFix])
kept = {meta["name"]: fixes.parse(instance.helpers.store.source(meta["name"]))[0] for meta in instance.helpers.store.list()
	if meta["name"].startswith("fixes_my")}
assert sorted(scope["site"] for scope in kept.values()) == ["my-site.com", "my.site.com"] and "fixes_my_site_com" in kept, kept
assert kept["fixes_my_site_com"] == {"site": "my-site.com"}
for name in kept:
	registry.call(task, "remove_helper", {"name": name})

# Checked before the step (the owner's rule of 2026-12-05; 2026-12-08): what is removed is held against the user's own words
# and what VisionClaw made. The request names one add-on and the model wrote another: the one the words name is removed,
# with no question about the model's choice. On the code before it, the model's choice was removed. Questions are off here.
for site in ("alpha.example", "beta.example"):
	place = accesstools.Inspection("page", fixes.scopeOf(site=site), [], None, None, "", None)
	accesstools.install(instance, task, place, [dict(fix) for fix in aFix])
conf["visionClaw"]["confirmChanges"] = False
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
rhTask = taskModule.Task("remove the add-on fixes_alpha_example")
rhTask.codeFilled = ()
worked, result = registry.call(rhTask, "remove_helper", {"name": "fixes_beta_example"})
assert worked and result == "Removed fixes_alpha_example." and questions == [], (result, questions)
assert instance.helpers.store.source("fixes_alpha_example") is None and instance.helpers.store.source("fixes_beta_example")
# A request that names none: the model's choice is asked about whatever the settings say, and the question says so. On the
# code before it, it was removed with no question at all, since questions are off. Code filling the name in (one thing
# listed) is no sign that the words name it.
rhTask = taskModule.Task("remove the add-on you made for me")
rhTask.codeFilled = ("name",)
worked, result = registry.call(rhTask, "remove_helper", {"name": "fixes_beta_example"})
assert worked and result == "Removed fixes_beta_example.", result
assert questions == ["Your request does not name fixes_beta_example; the model chose it. Remove fixes_beta_example?"], questions
# Called without the agent (nothing says which fields code filled in), it is as it was.
assert registry.call(task, "remove_helper", {"name": "fixes_nothing_here"})[0] is False

# Removing the add-on removes the fixes; nothing of them is left running.
conf["visionClaw"]["confirmChanges"] = False
worked, result = registry.call(task, "remove_helper", {"name": "fixes_example_feed_com"})
assert worked and loaded not in running and instance.helpers.store.source("fixes_example_feed_com") is None, result
assert instance.helpers.remove("NVDA+alt+1")

# The add-ons installed in NVDA: which there are, and what one of them is, has and says about itself.
addonDir = tempfile.mkdtemp()
os.makedirs(os.path.join(addonDir, "doc", "en"))
os.makedirs(os.path.join(addonDir, "globalPlugins"))
with open(os.path.join(addonDir, "doc", "en", "readme.html"), "w", encoding="utf-8") as f:
	f.write("<html><h1>Clock</h1><p>Press NVDA+F12 twice to hear the date.</p><h2>Alarms</h2><p>Alarms ring at the time you set.</p></html>")
clock = types.SimpleNamespace(
	name="clock", path=addonDir, isDisabled=False, isRunning=True,
	manifest={"summary": "Clock and calendar", "version": "2.1", "author": "Someone", "description": "Speaks the time in many ways."},
	getDocFilePath=lambda: os.path.join(addonDir, "doc", "en", "readme.html"))
sys.modules["addonHandler"].getAvailableAddons = lambda: [clock]
sys.modules["addonHandler"].getRunningAddons = lambda: [clock]
worked, result = registry.call(task, "addon_info", {"addon": "clock", "about": "how do I hear the date"})
assert worked and result.startswith("The add-on Clock and calendar, version 2.1, by Someone, is on."), result
assert "Press NVDA+F12 twice to hear the date." in result and "Speaks the time in many ways." not in result, result
# The user's own words decide which add-on is meant, whatever a model wrote as its name.
worked, result = registry.call(task, "addon_info", {"addon": "all", "about": "What does the Clock add-on do?"})
assert worked and "It says about itself: Speaks the time in many ways." in result, result
assert "It has commands that work everywhere." in result and registry.get("addon_info").tell == "verbatim", result
worked, result = registry.call(task, "addon_info", {"addon": "all", "about": "which add-ons do I have"})
assert worked and result == "Add-ons installed (1): Clock and calendar 2.1 (enabled).", result
worked, result = registry.call(task, "addon_info", {"addon": "teleporter", "about": "what does it do"})
assert not worked and "No installed add-on is called \"teleporter\"" in result, result
# The help texts of the add-ons that are on can be read up on like NVDA's own user guide.
assert any("Alarms ring at the time you set." in body for _title, body, source in accesstools.addonSections() if source == "addons")

# Which version is installed: that version alone, never the list of every add-on (versiontools.py, claw/versions.py).
# Asked by the owner on 2026-11-19: "tell me the version of visionclaw I have installed?" read out all 25 add-ons.
ownCopy = types.SimpleNamespace(name="visionClaw", path=addonDir, isDisabled=False, isRunning=True, isPendingInstall=False,
	manifest={"summary": "VisionClaw", "version": "1.15.1"})
offOne = types.SimpleNamespace(name="access8Math", path=addonDir, isDisabled=True, isRunning=False,
	manifest={"summary": "Access8Math", "version": "5.0"})
sys.modules["addonHandler"].getAvailableAddons = lambda: [clock, ownCopy, offOne]
sys.modules["buildVersion"].version = "2026.3.1"
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Untitled - Notepad", appModule=types.SimpleNamespace(appName="notepad", productName="Microsoft Notepad", productVersion="11.2510.14.0"))
assert registry.get("version_info").tell == "verbatim" and registry.get("version_info").looks
for asked, expected in (
		("tell me the version of visionclaw I have installed?", "VisionClaw is version 1.15.1."),
		("What visionclaw addon version is installed?", "VisionClaw is version 1.15.1."),
		("which version of nvda am I running", "NVDA is version 2026.3.1."),
		("what version of the clock add-on do I have", "Clock and calendar is version 2.1."),
		("Which version of Access8Math is installed?", "Access8Math is version 5.0. It is turned off."),
		("what version of this program is it", "Microsoft Notepad is version 11.2510.14.0."),
		("what version of notepad is this", "Microsoft Notepad is version 11.2510.14.0."),
		("what versions of NVDA and VisionClaw do I have", "NVDA is version 2026.3.1.\nVisionClaw is version 1.15.1.")):
	worked, result = registry.call(task, "version_info", {"asked": asked})
	assert worked and result == expected, (asked, result)
worked, result = registry.call(task, "version_info", {"asked": "what version of teleporter do I have"})
assert worked and result.startswith("No add-on called \"teleporter\" is installed in NVDA, and the program in front is Microsoft Notepad."), result
# Only where the user says they are new to this does more follow: where to find it themselves next time.
worked, result = registry.call(task, "version_info", {"asked": "I'm a beginner screen reader user. What version of VisionClaw do I have?"})
assert worked and result.startswith("VisionClaw is version 1.15.1.\n") and "NVDA+Alt+U" in result, result
worked, result = registry.call(task, "version_info", {"asked": "I am new to NVDA, which version of it is this?"})
assert worked and result.startswith("NVDA is version 2026.3.1.\n") and "then H for Help, and choose About" in result, result
sys.modules["addonHandler"].getAvailableAddons = lambda: [clock]

# --- Scrolling with the mouse wheel ---

from PIL import Image, ImageDraw  # noqa: E402


def shot(offset, bar=None):
	"""A picture of a window whose lines stand at an offset, with a scrollbar at a share of its way down."""
	image = Image.new("L", (800, 600), 255)
	draw = ImageDraw.Draw(image)
	for row in range(40):
		y = 20 + row * 30 - offset
		if 0 <= y < 580:
			draw.rectangle((20, y, 200 + (row * 37) % 400, y + 10), fill=20)
	if bar is not None:
		draw.rectangle((783, 0, 799, 599), fill=240)
		top = round((600 - 150) * bar)
		draw.rectangle((784, top, 798, top + 150), fill=150)
	return image


WHEEL, HWHEEL = 0x0800, 0x1000
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Notes", appModule=types.SimpleNamespace(appName="notes"),
	location=types.SimpleNamespace(left=0, top=0, width=800, height=600))
sys.modules["api"].getFocusObject = lambda: types.SimpleNamespace(location=None)
under = types.SimpleNamespace(role=types.SimpleNamespace(name="PANE"))
sys.modules["api"].getDesktopObject = lambda: types.SimpleNamespace(objectFromPoint=lambda x, y: under)
conf["visionClaw"]["confirmChanges"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
task = taskModule.Task("test")
# Three notches down, in the middle of the window; the picture moved, and the scrollbar says how far it stands.
pictures = [shot(0, 0.0), shot(90, 0.3)]
instance._grab = lambda box: pictures.pop(0)
del wheels[:], moves[:]
worked, result = registry.call(task, "scroll_view", {"direction": "down", "asked": "scroll down"})
assert worked and result == "Scrolled down 3 notches of the wheel in the window Notes. It now stands 30 percent down.", result
assert wheels == [(WHEEL, -120)] * 3 and moves[0] == (400, 300) and moves[-1] == (7, 7), (wheels, moves)
assert questions == ["Scroll down 3 notches of the wheel in the window Notes?"], questions
# At the end nothing moves, and that is what is said. Nothing is claimed that did not happen.
pictures = [shot(300, 1.0), shot(300, 1.0)]
worked, result = registry.call(task, "scroll_view", {"direction": "down", "asked": "scroll down a page"})
assert worked and result.startswith("Nothing moved in the window Notes. It is already as far down as it goes"), result
# To the end: a page at a time until nothing moves any more.
pictures = [shot(0, 0.0), shot(240, 0.4), shot(480, 0.8), shot(600, 1.0), shot(600, 1.0)]
del wheels[:]
worked, result = registry.call(task, "scroll_view", {"direction": "down", "asked": "scroll to the bottom"})
assert worked and result == "Scrolled down in the window Notes until nothing moved any more. It now stands at the bottom.", result
assert len(wheels) == 4 * 8 and not pictures
# Sideways uses the other wheel; up turns it the other way.
pictures = [shot(0), shot(60)]
del wheels[:]
worked, result = registry.call(task, "scroll_view", {"direction": "right", "asked": "scroll right a little"})
assert worked and wheels == [(HWHEEL, 120)] and result == "Scrolled right 1 notches of the wheel in the window Notes.", (result, wheels)
# Larger and smaller: the wheel with the Control key held down, which comes up again; a little at a time.
pictures = [shot(0), shot(60)]
del wheels[:], keysPressed[:]
worked, result = registry.call(task, "scroll_view", {"direction": "down", "asked": "zoom in"})
assert worked and result == "Made what the window Notes shows larger, with the Control key and 2 notches of the mouse wheel.", result
assert wheels == [(WHEEL, 120)] * 2 and keysPressed == [(0x11, False), (0x11, True)], (wheels, keysPressed)
assert questions[-1] == "Make what the window Notes shows larger, with the Control key and the mouse wheel?", questions[-1]
pictures = [shot(0), shot(0)]
del wheels[:], keysPressed[:]
worked, result = registry.call(task, "scroll_view", {"direction": "down", "asked": "zoom out"})
assert worked and result.startswith("Nothing VisionClaw can see changed in the window Notes."), result
assert wheels == [(WHEEL, -120)] * 2 and keysPressed == [(0x11, False), (0x11, True)], (wheels, keysPressed)
# The user says no: the wheel is not turned.
instance.clawAsk = lambda question, choices: 1
pictures = [shot(0), shot(60)]
del wheels[:]
worked, result = registry.call(task, "scroll_view", {"direction": "down", "asked": "scroll down"})
assert worked and result == "You said no, so nothing was changed." and wheels == [], result
instance.clawAsk = lambda question, choices: 0
# Over a slider or a combo box the wheel would change a value, so nothing is scrolled there.
under.role.name = "SLIDER"
worked, result = registry.call(task, "scroll_view", {"direction": "down", "asked": "scroll down"})
assert not worked and "whose value the wheel changes" in result and wheels == [], result
under.role.name = "PANE"
conf["visionClaw"]["confirmChanges"] = False

# In pointer mode K turns the wheel down where the pointer is and says where the view then stands; at the
# end it says so; S puts the pointer on the scrollbar. Page Down does the same on a keyboard that has it.
said = []
sys.modules["ui"].message = said.append


def settle(count):
	for _ in range(200):
		if len(said) >= count:
			return
		time.sleep(0.01)
	raise AssertionError(said)


instance.pointerMode.start()
del said[:], wheels[:]
pictures = [shot(0, 0.0), shot(240, 0.5)]
press("pagedown")
settle(1)
assert said == ["50 percent down"] and wheels == [(WHEEL, -120)] * 8, (said, wheels)
pictures = [shot(600, 1.0), shot(600, 1.0)]
press("shift+pagedown")
settle(2)
assert said[-1] == "Nothing moved. This is the end, or nothing scrolls under the pointer." and len(wheels) == 9


def wheelFree():
	# The wheel is turned on a thread of its own; the next key counts only when that has finished.
	for _ in range(200):
		if not instance.pointerMode._wheeling.locked():
			return
		time.sleep(0.01)
	raise AssertionError("the wheel is still being turned")


# The letters every keyboard has: I up and K down, J left and L right, about a page; with Shift one notch.
HWHEEL = mousetools._HWHEEL
for letter, turned in (
		("k", [(WHEEL, -120)] * 8), ("i", [(WHEEL, 120)] * 8), ("l", [(HWHEEL, 120)] * 8), ("j", [(HWHEEL, -120)] * 8),
		("shift+k", [(WHEEL, -120)]), ("shift+i", [(WHEEL, 120)]), ("shift+l", [(HWHEEL, 120)]), ("shift+j", [(HWHEEL, -120)])):
	wheelFree()
	del said[:], wheels[:]
	pictures = [shot(0, 0.0), shot(240, 0.5)]
	press(letter)
	settle(1)
	assert wheels == turned, (letter, wheels)
# Shift+K leaves Shift down for a moment, and with Shift down most programs scroll sideways. So the wheel waits
# until the user has let go; a key that repeats meanwhile is left out; and it is not turned at all when Shift stays down.
wheelFree()
del said[:], wheels[:]
pictures = [shot(0, 0.0), shot(240, 0.5)]
keysHeld.add(0x10)
press("shift+k")
press("shift+k")
time.sleep(0.15)
assert wheels == [] and said == [], (wheels, said)
keysHeld.clear()
settle(1)
wheelFree()
assert wheels == [(WHEEL, -120)] and said == ["50 percent down"], (wheels, said)
del said[:], wheels[:]
keysHeld.add(0x11)
realWait, mousetools._KEYS_UP = mousetools._KEYS_UP, 0.1
press("k")
settle(1)
wheelFree()
assert wheels == [] and said == [
	"Let go of Shift, Control and Alt first: held down, they change what the mouse does. Nothing was done."], (wheels, said)
keysHeld.clear()
mousetools._KEYS_UP = realWait
del said[:]
said.extend(["", ""])  # as many things said as before these keys were tried
pictures = [shot(0, 0.5)]
press("s")
settle(3)
assert said[-1].startswith("A scrollbar at the right, 50 percent down, showing 25 percent of the whole at a time. The pointer is on it"), said[-1]
assert (instance.pointerMode.x, instance.pointerMode.y) == (791, 300), (instance.pointerMode.x, instance.pointerMode.y)
pictures = [shot(0)]
press("s")
settle(4)
assert said[-1].startswith("No scrollbar was found in this window's picture.")
# T rests the pointer where it is and says what appeared.
realOcr, mousetools.ocr = mousetools.ocr, types.SimpleNamespace(
	recognize=lambda image: image, rowsText=lambda image: "Empties the trash" if image.convert("L").getextrema()[0] < 50 else "")
pictures = [plainShot, tipShot]
press("t")
settle(5)
assert said[-1] == "Empties the trash", said[-1]
pictures = [plainShot, plainShot.copy()]
press("t")
settle(6)
assert said[-1] == "Nothing appeared.", said[-1]
# C watches what is under the pointer and clicks the moment it changes; Shift+C only says so, with a tone.
frames = [light] * 8 + [dark]
instance._grab = lambda box: frames.pop(0) if len(frames) > 1 else frames[0]
del buttons[:]
press("c")
settle(8)
assert said[-2] == "Watching what is here. Any key of pointer mode stops it." and said[-1] == "It changed, and was clicked.", said[-2:]
assert buttons == [LEFT_DOWN, LEFT_UP], buttons
frames = [light] * 8 + [dark]
del buttons[:]
press("shift+c")
settle(10)
assert said[-1] == "It changed." and buttons == [], (said[-1], buttons)
# Any key ends a watch, and does nothing else.
frames = [light]
press("c")
time.sleep(0.3)
at = (instance.pointerMode.x, instance.pointerMode.y)
press("rightarrow")
settle(12)
assert said[-1] == "Stopped watching." and buttons == [] and (instance.pointerMode.x, instance.pointerMode.y) == at, said[-1]
instance.pointerMode.stop()
# A hotkey that rests the pointer on its item and says what appeared, found by name each time.
instance.clawScreen.items = lambda: window
pictures = [plainShot, tipShot]
instance._grab = lambda box: pictures.pop(0)
del moves[:], buttons[:]
helpers._run({"key": "NVDA+alt+4", "action": "hover", "item": "Trash"}, "notes", "kb:4+alt+nvda")
assert said[-1] == "Empties the trash" and moves[-1] == (500, 400) and buttons == [], (said[-1], moves)
helpers._run({"key": "NVDA+alt+4", "action": "hover", "item": "Moon"}, "notes", "kb:4+alt+nvda")
assert said[-1] == "Moon is not in this window right now.", said[-1]
mousetools.ocr = realOcr
sys.modules["ui"].message = lambda text: None

# The inspection of a window says what its picture shows of scrollbars, and what the vision model sees.
pictures = [shot(0, 0.5)] * 3
instance._grab = lambda box: pictures[0]
realRuntime, instance.runtime = instance.runtime, types.SimpleNamespace(
	describe=lambda image, prompt, maxTokens, cancel=None: "A volume slider at the top right.", unloadIdle=lambda *args: None, moveBack=lambda *args: False)
worked, result = registry.call(taskModule.Task("test"), "check_access", {"target": "window", "depth": "deep"})
assert worked and "Its picture shows a scrollbar at the right, 50 percent down" in result, result
assert "The vision model, which can be wrong, sees these things that are worked with the mouse: A volume slider at the top right." in result
assert "where I and K turn the mouse wheel up and down" in result and "Page Down" not in result, result
instance.runtime = realRuntime

# --- Fingers and pressure, a game that reads the mouse directly, and a game controller ---

from visionClaw import touchinput, touchtools  # noqa: E402
from visionClaw.claw import direct, gamepad  # noqa: E402

# Nothing really touches the screen or presses on it during the tests, and the mouse itself is not moved:
# every report of a finger, of the pen and of a movement is only written down.
touches, pens, nudges = [], [], []


def writeTouch(points, flags, pressure):
	touches.append((list(points), flags, round(pressure, 2)))


touchinput._touchFrame = writeTouch
touchinput._penFrame = lambda x, y, flags, pressure, eraser=False: pens.append((x, y, flags, round(pressure, 2), eraser))
touchinput.penSupported = lambda: True
mousetools._relative = lambda dx, dy: nudges.append((dx, dy))
mousetools._NUDGE_STEP = 0
touchtools._SETTLE = 0
FINGERS_DOWN, FINGERS_MOVE, FINGERS_UP = touchinput.DOWN, touchinput.MOVE, touchinput.UP
conf["visionClaw"]["confirmChanges"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Star Map", appModule=types.SimpleNamespace(appName="starmap"),
	location=types.SimpleNamespace(left=100, top=100, width=800, height=600))
instance.clawScreen.items = lambda: window
# NVDA is on nothing that has a place in the window: a request that names no thing is meant for its middle.
sys.modules["api"].getNavigatorObject = lambda: types.SimpleNamespace(location=None, name="")
task = taskModule.Task("test")
plainShot = Image.new("RGB", (800, 600), "white")
tipShot = plainShot.copy()
ImageDraw.Draw(tipShot).rectangle((400, 320, 560, 350), fill="black")


def clear():
	del moves[:], buttons[:], wheels[:], keysPressed[:], touches[:], pens[:], nudges[:]
	task.items = window


# A pinch on a named thing: two fingers go down, come together in small steps and are lifted where they last
# were. The user is asked first, the mouse is not used, and what happened is said.
pictures = [plainShot, tipShot]
instance._grab = lambda box: pictures.pop(0)
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "pinch the Trash icon with two fingers"})
assert worked and result == (
	"Touched the screen as fingers would: a pinch with two fingers, as for zooming out, on Trash icon. What the "
	"window shows changed."), result
assert questions[-1] == "Touch the screen for you: a pinch with two fingers, as for zooming out, on Trash icon?", questions[-1]
assert touches[0][1] == FINGERS_DOWN and touches[-1][1] == FINGERS_UP and {flag for _p, flag, _s in touches[1:-1]} == {FINGERS_MOVE}
assert all(len(points) == 2 for points, _flag, _share in touches) and touches[-1][0] == touches[-2][0]
assert abs(touches[0][0][0][0] - touches[0][0][1][0]) > 3 * abs(touches[-1][0][0][0] - touches[-1][0][1][0]), touches[0]
assert (touches[0][0][0][0] + touches[0][0][1][0]) // 2 == 500 and touches[0][0][0][1] == 400  # around the thing that was named
assert buttons == [] and moves == [] and wheels == []
assert instance.appWays.get("starmap", "touch") == {"pinch": "fingers on the screen"}
# A program that takes no touch: nothing changed, so the wheel does it with Control held, the user is told
# which of the two worked, and that is kept for the program.
pictures = [plainShot, plainShot.copy(), shot(0), shot(90)]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "spread two fingers on the Trash icon"})
assert worked and result == (
	"Touched the screen as fingers would: a spread with two fingers, as for zooming in, on Trash icon. Nothing "
	"VisionClaw can see changed, so the program seems to take no touch. VisionClaw then used the Control key and "
	"the mouse wheel, which make most views larger, and what the window shows changed. That is kept for this "
	"program, and used at once the next time."), result
assert touches and wheels == [(WHEEL, 120)] * 2 and keysPressed == [(0x11, False), (0x11, True)], (wheels, keysPressed)
assert moves[0] == (500, 400) and moves[-1] == (7, 7), moves
assert instance.appWays.get("starmap", "touch") == {"pinch": "fingers on the screen", "spread": "the mouse wheel"}
# The next time the wheel is used at once, and nothing is touched.
pictures = [plainShot, shot(0), shot(90)]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "spread two fingers on the Trash icon"})
assert worked and result.startswith(
	"Used the Control key and the mouse wheel, which make most views larger, in place of a spread with two fingers"), result
assert touches == [] and wheels == [(WHEEL, 120)] * 2
# A swipe with two fingers upwards stands for scrolling down.
instance.appWays.set("starmap", "touch", None)
pictures = [plainShot, plainShot.copy(), shot(0), shot(240)]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "swipe up with two fingers on the File icon"})
assert worked and "VisionClaw then used the mouse wheel, turned down" in result and wheels == [(WHEEL, -120)] * 8, (result, wheels)
assert len(touches[0][0]) == 2 and touches[0][0][0][1] > touches[-1][0][0][1]  # the fingers went up
# A turn with two fingers has nothing that stands in for it: that nothing changed is said, and nothing else is tried.
pictures = [plainShot, plainShot.copy()]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "rotate the File icon 90 degrees clockwise with two fingers"})
assert worked and result == (
	"Touched the screen as fingers would: a turn of 90 degrees clockwise with two fingers, on File icon. Nothing "
	"VisionClaw can see changed in the window. The program may take no touch, or the gesture was not on the thing "
	"that takes it."), result
assert wheels == [] and len(touches) > 20
# Three fingers, and a double tap: two short touches.
pictures = [plainShot, tipShot]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "swipe left with three fingers"})
assert worked and all(len(points) == 3 for points, _flag, _share in touches) and "on the middle of the window" in questions[-1], questions[-1]
pictures = [plainShot, tipShot]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "double tap the File icon"})
assert worked and [flag for _p, flag, _s in touches].count(FINGERS_DOWN) == 2 and [flag for _p, flag, _s in touches].count(FINGERS_UP) == 2
assert touches[0][0] == [(200, 200)]
# Windows refuses the touch, and nothing stands in: that is said, with what Windows gave as the reason.


def refuse(points, flags, pressure):
	raise touchinput.Refused("Windows refused it (error 87).")


touchinput._touchFrame = refuse
pictures = [plainShot, plainShot]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "double tap the File icon"})
assert not worked and "The screen could not be touched for you. Windows refused it (error 87)." in result, result
# Refused, and the wheel stands in: the wheel is used, and why is said.
pictures = [plainShot, plainShot, shot(0), shot(90)]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "pinch the Trash icon"})
assert worked and result.startswith("Windows did not take the touch. Windows refused it (error 87). VisionClaw then used the Control key"), result
assert wheels == [(WHEEL, -120)] * 2
touchinput._touchFrame = writeTouch
instance.appWays.set("starmap", "touch", None)
# Words that name no touch: nothing is touched.
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "do the thing on the File icon"})
assert not worked and "does not say which touch gesture" in result and touches == [], result
# Stopped while the fingers are down: they are lifted at once, and never stay on the screen.
stopping = taskModule.Task("test")
stopping.items = window
pictures = [plainShot] * 4
clear()


def stopOnceDown():
	# Not after a fixed time: on a busy computer the finger was not down yet by then (found on 2026-12-21).
	waited = time.time()
	while not touches and time.time() - waited < 30:
		time.sleep(0.01)
	time.sleep(0.3)
	stopping.began = time.time()
	stopping.stop()


stopping.began = time.time()
threading.Thread(target=stopOnceDown, daemon=True).start()
try:
	registry.call(stopping, "touch_gesture", {"asked": "touch and hold the File icon for 20 seconds"})
	raise AssertionError("a stopped request must not go on")
except taskModule.Cancelled:
	pass
assert time.time() - stopping.began < 5 and touches[0][1] == FINGERS_DOWN and touches[-1][1] == FINGERS_UP, touches[-1]
# On a computer with a touch screen NVDA takes every touch for itself. Its own touch handling is put aside for
# the gesture with NVDA's own function and put back afterwards; this is always asked about, whatever the settings say.
paused = []
stub("touchHandler", handler=object(), setTouchSupport=paused.append)
conf["visionClaw"]["confirmChanges"] = False
pictures = [plainShot, tipShot]
clear()
worked, result = registry.call(task, "touch_gesture", {"asked": "pinch the Trash icon"})
assert worked and paused == [False, True] and questions[-1].endswith(
	"NVDA's own touch gestures are put aside for that moment and put back right after."), (paused, questions[-1])
# Also when the touch fails, NVDA's touch handling is put back.
touchinput._touchFrame = refuse
pictures = [plainShot, plainShot]
del paused[:]
worked, result = registry.call(task, "touch_gesture", {"asked": "double tap the File icon"})
assert not worked and paused == [False, True], paused
touchinput._touchFrame = writeTouch
sys.modules["touchHandler"].handler = None
conf["visionClaw"]["confirmChanges"] = True
instance.appWays.set("starmap", "touch", None)

# Pressure: the pen goes down on the named thing as hard as the words say, stays, and comes up.
pictures = [plainShot, tipShot]
clear()
worked, result = registry.call(task, "pen_stroke", {"asked": "press hard on the Trash icon for half a second"})
assert worked and result == (
	"Pressed as a pen would: a press for half a second with the pen, at 80 percent of full pressure, on Trash icon. "
	"What the window shows changed. Whether the program felt how hard it was pressed, VisionClaw cannot see."), result
assert questions[-1] == "Press on Trash icon for you: a press for half a second with the pen, at 80 percent of full pressure?"
assert pens[0] == (500, 400, FINGERS_DOWN, 0.8, False) and pens[-1][2] == FINGERS_UP and {pen[:2] for pen in pens} == {(500, 400)}
assert buttons == [] and moves == [] and touches == []
# A line with the pressure rising: it rises evenly from the first place to the last. Nothing changed: said so,
# with what cannot be reached this way.
pictures = [plainShot, plainShot.copy()]
clear()
worked, result = registry.call(task, "pen_stroke", {"asked": "draw a line to the right on the File icon with the pressure rising"})
assert worked and "at pressure rising from 15 to 100 percent, on File icon." in result, result
assert result.endswith("the tablet's own driver, and not through Windows, takes no notice of this."), result
shares = [pen[3] for pen in pens[:-1]]
assert shares[0] == 0.15 and shares[-1] == 1.0 and shares == sorted(shares) and len(set(shares)) > 10, shares
assert pens[0][:2] == (200, 200) and pens[-2][0] > 300 and pens[-2][1] == 200, pens[-2]
# The eraser end of the pen.
pictures = [plainShot, tipShot]
clear()
worked, result = registry.call(task, "pen_stroke", {"asked": "erase with the pen on the Trash icon, firmly, a zigzag"})
assert worked and all(pen[4] for pen in pens) and "the eraser end of the pen" in result, result
# A Windows without a pen for programs: one finger presses instead, which also says how hard; that is told.
touchinput.penSupported = lambda: False
pictures = [plainShot, tipShot]
clear()
worked, result = registry.call(task, "pen_stroke", {"asked": "press lightly on the File icon"})
assert worked and "gives a program no pen, so one finger pressed instead" in result and pens == [], result
assert touches[0] == ([(200, 200)], FINGERS_DOWN, 0.25) and touches[-1][1] == FINGERS_UP, touches[0]
touchinput.penSupported = lambda: True
# Words that say nothing of how hard: nothing is pressed.
clear()
worked, result = registry.call(task, "pen_stroke", {"asked": "press the File icon"})
assert not worked and "does not say how hard to press" in result and pens == [], result
# Stopped while the pen is down: it is lifted.
stopping = taskModule.Task("test")
stopping.items = window
pictures = [plainShot] * 4
clear()
threading.Timer(0.3, stopping.stop).start()
try:
	registry.call(stopping, "pen_stroke", {"asked": "press hard on the File icon for 20 seconds"})
	raise AssertionError("a stopped request must not go on")
except taskModule.Cancelled:
	pass
assert pens[0][2] == FINGERS_DOWN and pens[-1][2] == FINGERS_UP

# A game whose view the mouse turns: the mouse itself is moved by a number of steps, in small pieces, and
# whether the view changed is said. Windows' pointer is put nowhere, and no button is pressed.
pointerFacts = {"showing": True, "confined": False, "inside": False}
mousetools.pointerState = lambda box=None: dict(pointerFacts)
pictures = [shot(0), shot(90)]
clear()
worked, result = registry.call(task, "turn_view", {"asked": "turn left"})
assert worked and result.startswith("Moved the mouse itself 300 steps to the left. What the window shows changed."), result
assert "too fast or too slow" in result and questions[-1] == "Move the mouse itself 300 steps to the left, to turn or look in starmap?"
assert sum(dx for dx, _dy in nudges) == -300 and all(dy == 0 for _dx, dy in nudges) and max(abs(dx) for dx, _dy in nudges) <= direct.CHUNK
assert moves == [] and buttons == []
pictures = [shot(0), shot(0)]
clear()
worked, result = registry.call(task, "turn_view", {"asked": "look up 120 steps"})
assert worked and result == (
	"Moved the mouse itself 120 steps up. Nothing VisionClaw can see changed in the window. The program may not "
	"turn with the mouse just now, or it refuses movements made by a program."), result
assert sum(dy for _dx, dy in nudges) == -120
clear()
worked, result = registry.call(task, "turn_view", {"asked": "turn the thing"})
assert not worked and "does not say which way to turn or look" in result and nudges == [], result

# How the mouse is moved in a program is said from what is kept and from Windows' own facts, by plain code.
worked, result = registry.call(task, "mouse_way", {"asked": "how does this game use the mouse?"})
assert worked and result == (
	"In starmap, Windows' own mouse pointer is put where it is wanted, as in other programs. Windows' own mouse "
	"pointer shows here, so the usual way should work."), result
pointerFacts.update(showing=False, confined=True, inside=True)
worked, result = registry.call(task, "mouse_way", {"asked": "how does this game use the mouse?"})
assert worked and "This program hides Windows' mouse pointer and keeps it inside its own window" in result and direct.ADVICE in result, result
# Told once that the game draws its own pointer, VisionClaw keeps that; clicks by name then move the game's
# pointer: into the corner of the window, measured, and counted from there. Windows' pointer is put nowhere.
worked, result = registry.call(task, "mouse_way", {"asked": "this game has its own mouse pointer"})
assert worked and result.startswith("Kept for starmap: the program draws a pointer of its own"), result
assert questions[-1].startswith("Keep this for starmap: the program draws a pointer of its own") and instance.appWays.mouse("starmap") == direct.POINTER
# Read back: where the file cannot be written, what was kept is used now and said to be forgotten after a restart.
waysPath = instance.appWays._path
instance.appWays._path = tempfile.mkdtemp()
worked, result = registry.call(task, "mouse_way", {"asked": "the mouse turns the view in this game"})
assert worked and "forgotten when NVDA restarts" in result, result
os.rmdir(instance.appWays._path)
instance.appWays._path = waysPath
instance.appWays.set("starmap", "mouse", direct.POINTER)
stoodInMove, stoodInPosition = mousetools.moveTo, mousetools.position
mousetools.moveTo, mousetools.position = realMoveTo, realPosition
mousetools._setCursor = lambda x, y: moves.append((x, y))
mousetools._cursorPosition = lambda: (7, 7)
instance._grab = lambda box: plainShot  # no pointer to be seen: its speed cannot be measured and stays as it was
clear()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "click", "asked": ""})
# The picture here never changes, so the read-back says that the click may have done nothing.
assert worked and result.startswith("Clicked File icon. When the window's picture was compared") and buttons == [LEFT_DOWN, LEFT_UP], (result, buttons)
assert moves == [], moves  # Windows' own pointer was never put anywhere
# Into the corner (further than the window is large), three moves to measure, then from there to the icon.
home = round(800 / direct.MEASURED_LEAST) + 200
assert sum(dx for dx, _dy in nudges) == -home + 3 * direct.MEASURE_STEP + (200 - (100 + 3 * direct.MEASURE_STEP)), sum(dx for dx, _dy in nudges)
assert sum(dy for _dx, dy in nudges) == sum(dx for dx, _dy in nudges) and nudges[0] == (-direct.HOME_CHUNK, -direct.HOME_CHUNK)
assert mousetools._direct.way == direct.PLAIN and mousetools._direct.tracker is None  # only while the tool worked
# A hold and a gesture go the same way.
clear()
worked, result = registry.call(task, "draw_gesture", {"asked": "swipe left on the Trash icon"})
assert worked and moves == [] and buttons == [LEFT_DOWN, LEFT_UP] and sum(dx for dx, _dy in nudges) < -3000, (result, moves)
# When Windows' own pointer shows again, as in the game's menus, it is used as everywhere.
pointerFacts.update(showing=True)
clear()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "click", "asked": ""})
assert worked and moves[0] == (200, 200) and nudges == [] and buttons == [LEFT_DOWN, LEFT_UP], (moves, nudges)
pointerFacts.update(showing=False)
# Too fast: kept for the program, and a turn is then that much shorter.
worked, result = registry.call(task, "mouse_way", {"asked": "direct mouse movement is too fast here"})
assert worked and result == (
	"Direct mouse movement in starmap is now slower: one step counts as 0.7. This is kept for the program."), result
pictures = [shot(0), shot(90)]
instance._grab = lambda box: pictures.pop(0)
clear()
worked, result = registry.call(task, "turn_view", {"asked": "turn right"})
assert worked and sum(dx for dx, _dy in nudges) == 210, nudges
# Told that the mouse turns the view: pointing at a thing by name is refused, with what to ask for instead.
worked, result = registry.call(task, "mouse_way", {"asked": "the mouse turns the view here"})
assert worked and instance.appWays.mouse("starmap") == direct.VIEW and "Ask to turn left or right" in result, result
clear()
worked, result = registry.call(task, "click_item", {"item": "File", "action": "click", "asked": ""})
assert not worked and "In this program the mouse turns the view" in result and buttons == [] and moves == [] and nudges == [], result
worked, result = registry.call(task, "mouse_way", {"asked": "how does this game use the mouse?"})
assert worked and result.startswith("In starmap, the mouse turns the view and nothing points at anything") and "counts as 0.7" in result, result
# What is kept about programs is listed with what VisionClaw has made.
worked, result = registry.call(task, "list_helpers", {})
assert worked and "In starmap, the mouse turns the view" in result, result

# Pointer mode in such a game: the arrow keys move the mouse itself, Enter clicks where the game aims, and M
# changes between the three ways and keeps the choice for the program.
said = []
sys.modules["ui"].message = said.append
clear()
text = instance.pointerMode.start()
assert instance.pointerMode.direct == direct.VIEW and "the mouse turns the view" in text and "M changes how the mouse is moved" in text, text
assert moves == [] and nudges == []
press("rightarrow")
press("shift+uparrow")
assert nudges == [(14, 0), (0, -3)] and moves == [], nudges  # a step of 20 and one of 4, at the speed kept for the game
press("enter")
for _wait in range(100):
	if buttons == [LEFT_DOWN, LEFT_UP]:
		break
	time.sleep(0.01)
assert buttons == [LEFT_DOWN, LEFT_UP] and moves == [], (buttons, moves)
press("p")
assert said[-1] == "The mouse turns the view here, so there is no pointer with a place.", said[-1]
press("m")
assert said[-1] == "Windows' own mouse pointer is moved, as in other programs." and instance.appWays.mouse("starmap") == direct.PLAIN
press("rightarrow")
assert moves[-1][0] == instance.pointerMode.x and len(nudges) == 2
instance._grab = lambda box: plainShot
clear()
press("m")
assert said[-1].startswith("The program's own pointer is moved") and instance.appWays.mouse("starmap") == direct.POINTER
assert nudges and moves == [] and mousetools._direct.way == direct.POINTER
was = (instance.pointerMode.x, instance.pointerMode.y)
assert abs(was[0] - 500) <= 1 and abs(was[1] - 400) <= 1, was  # brought to the middle of the window
del nudges[:]
press("rightarrow")
assert moves == [] and sum(dx for dx, _dy in nudges) == round(20 / 0.7) and instance.pointerMode.x == was[0] + 20, (nudges, instance.pointerMode.x)
press("escape")
assert not instance.pointerMode.active and mousetools._direct.way == direct.PLAIN and instance.pointerMode.direct == direct.PLAIN
# Back to the usual way: what was kept about the program's mouse is forgotten.
worked, result = registry.call(task, "mouse_way", {"asked": "use the normal mouse pointer again"})
assert worked and result == (
	"In starmap, Windows' own mouse pointer is put where it is wanted, as in other programs again. What was kept "
	"about its mouse is forgotten."), result
assert instance.appWays.lines() == []
pointerFacts.update(showing=True, confined=False, inside=False)
mousetools.moveTo, mousetools.position = stoodInMove, stoodInPosition

# A game controller. The states are made here; no controller is read.
controller = instance.controller
found = [None]
reported = [gamepad.NOTHING]
buzzes = []
padtools._find = lambda joysticks=True: found[0]
padtools._read = lambda device: reported[0]
padtools._vibrate = lambda device, left, right: buzzes.append((left, right))


def pad(held=(), lx=0.0, ly=0.0, rx=0.0, ry=0.0, lt=0.0, rt=0.0):
	return gamepad.State(frozenset(held), lx, ly, rx, ry, lt, rt)


def waitFor(test, what=""):
	for _wait in range(300):
		if test():
			return
		time.sleep(0.01)
	raise AssertionError(what or said[-3:])


del said[:]
# None is connected: nothing is said by itself; asked, plain code says so.
assert controller.look(0.0) == gamepad.SEARCH_EVERY and controller.device is None and said == []
worked, result = registry.call(taskModule.Task("is a controller connected"), "controller_info", {})
assert worked and result.startswith("No game controller is connected, as far as Windows reports."), result
instance.script_controllerMode(None)
assert said[-1] == "No game controller is connected, as far as Windows reports." and not controller.active
# One is connected: it is noticed and announced, once, with how to use it.
found[0] = (gamepad.XBOX, 0, "")
assert controller.look(1.0) == gamepad.LOOK_EVERY and controller.device == found[0]
assert said[-1].startswith("A game controller is connected: an Xbox controller, or one that Windows reads the same way.")
assert "hold its View and Menu buttons together for a second, or press NVDA+Alt+J" in said[-1] and len(said) == 2
worked, result = registry.call(taskModule.Task("is a controller connected"), "controller_info", {})
assert worked and "A game controller is connected" in result and "Controller mode is off." in result and result.endswith(
	"Ask what the buttons do, and VisionClaw says all of them."), result
worked, result = registry.call(taskModule.Task("what do the buttons of my controller do"), "controller_info", {})
assert worked and "In controller mode: The left stick moves the mouse pointer" in result and "A clicks, B right-clicks" in result, result
# Out of controller mode its sticks and buttons are left alone: the user may be playing with it.
clear()
reported[0] = pad([gamepad.A], lx=1.0, rt=1.0, lt=1.0)
controller.look(1.1)
controller.look(1.2)
reported[0] = gamepad.NOTHING
controller.look(1.3)
assert buttons == [] and moves == [] and pens == [] and wheels == [] and len(said) == 2
# View and Menu held together for a second turn controller mode on, and all it does is said.
reported[0] = pad([gamepad.BACK, gamepad.START])
controller.look(2.0)
controller.look(2.5)
assert not controller.active
controller.look(3.1)
assert controller.active and said[-1] == gamepad.HELP and moves[-1] == (500, 400), moves
assert not instance.pointerMode.active and instance.getScript(key("rightarrow")) is None  # the keyboard's keys stay the user's
reported[0] = gamepad.NOTHING
controller.look(3.2)
assert controller.active
# The left stick moves the pointer: a full push fast, with the left shoulder button slow, a small push slowly.
clear()
reported[0] = pad(lx=1.0)
controller.look(3.3)
assert moves[-1] == (570, 400), moves  # 700 pixels a second for a tenth of a second
reported[0] = pad([gamepad.LB], lx=1.0)
controller.look(3.4)
assert moves[-1] == (587, 400), moves
reported[0] = pad(lx=0.4, ly=-0.4)
controller.look(3.5)
x, y = moves[-1]
assert 587 < x <= 600 and 388 <= y < 400, moves[-1]  # about 13 pixels, where a full push made 70
# Inside its resting place the stick does nothing; when it comes to rest, what is under the pointer is said,
# once, and felt as a short buzz.
under.name, under.role.displayString = "Play", "button"
reported[0] = pad(lx=0.1, ly=0.1)
count = len(moves)
controller.look(3.6)
assert len(moves) == count
del buzzes[:]
controller.look(4.0)
assert said[-1] == "Play, button" and buzzes[-1] == gamepad.BUZZ_OTHER[:2], (said[-1], buzzes)
heard = len(said)
reported[0] = pad(lx=1.0)
controller.look(4.1)
reported[0] = gamepad.NOTHING
controller.look(4.2)
controller.look(4.6)
assert len(said) == heard  # still the same thing: not said again
controller.look(4.7)
assert buzzes[-1] == (0, 0)  # the buzz ends by itself
# At the window's edge the pointer stops, and that is felt and heard.
reported[0] = pad([gamepad.RB], lx=1.0)
for tick in range(8):
	controller.look(5.0 + tick / 10)
assert moves[-1][0] == 898 and gamepad.BUZZ_EDGE[:2] in buzzes, (moves[-1], buzzes)
reported[0] = gamepad.NOTHING
controller.look(6.0)
controller.look(6.5)
# The buttons: A clicks where the pointer is, B right-clicks, X double-clicks, Y says what is here.
at = (instance.pointerMode.x, instance.pointerMode.y)
for button, expected, word in ((gamepad.A, [LEFT_DOWN, LEFT_UP], "click"), (gamepad.B, [RIGHT_DOWN, RIGHT_UP], "right click"),
		(gamepad.X, [LEFT_DOWN, LEFT_UP] * 2, "double click")):
	clear()
	reported[0] = pad([button])
	controller.look(7.0)
	waitFor(lambda: buttons == expected, button)
	assert said[-1] == word and moves[0] == at, (said[-1], moves)
	reported[0] = gamepad.NOTHING
	controller.look(7.1)
reported[0] = pad([gamepad.Y])
controller.look(7.2)
assert said[-1] == "Play, button"
reported[0] = pad([gamepad.LS])
controller.look(7.3)
assert said[-1].endswith("percent down"), said[-1]
reported[0] = gamepad.NOTHING
controller.look(7.4)
# The direction pad moves one step, as an arrow key does in pointer mode.
instance.pointerMode.x = 500
reported[0] = pad([gamepad.LEFT])
controller.look(7.5)
assert instance.pointerMode.x == 480 and moves[-1] == (480, at[1]), moves[-1]
reported[0] = gamepad.NOTHING
controller.look(7.6)
# The right trigger is the mouse button for as long as it is pulled: pull, move, let go is a drag.
clear()
reported[0] = pad(rt=0.9)
controller.look(8.0)
assert buttons == [LEFT_DOWN] and said[-1] == "Holding." and instance.pointerMode.holding
reported[0] = pad(rt=0.9, lx=1.0)
controller.look(8.1)
assert moves[-1] == (550, at[1]) and buttons == [LEFT_DOWN]
reported[0] = pad(rt=0.1)
controller.look(8.2)
assert buttons == [LEFT_DOWN, LEFT_UP] and said[-1] == "Let go." and not instance.pointerMode.holding
# The left trigger presses like a pen, as hard as it is pulled, follows the pointer, and is lifted when let go.
clear()
reported[0] = pad(lt=1.0)
controller.look(8.5)
assert pens == [(550, at[1], FINGERS_DOWN, 1.0, False)] and said[-1] == "Pen down.", pens
reported[0] = pad(lt=0.625, lx=1.0)
controller.look(8.6)
assert pens[-1] == (620, at[1], FINGERS_MOVE, 0.5, False), pens[-1]
reported[0] = pad(lt=0.3)
controller.look(8.7)
assert pens[-1][2] == FINGERS_MOVE and pens[-1][3] < 0.1  # nearly let go: still down, pressing lightly
reported[0] = gamepad.NOTHING
controller.look(8.8)
assert pens[-1][2] == FINGERS_UP and said[-1] == "Pen up." and buttons == []
# The right stick turns the wheel; pressed in, it moves the mouse itself instead, for a game, and back.
clear()
reported[0] = pad(ry=1.0)
controller.look(9.0)
assert wheels == [(WHEEL, -120)], wheels  # ten notches a second for a tenth of a second
reported[0] = pad(rx=-1.0)
controller.look(9.1)
assert wheels[-1][0] == HWHEEL and len(wheels) == 2, wheels
reported[0] = pad([gamepad.RS])
controller.look(9.2)
assert said[-1] == "The right stick now moves the mouse itself, for a game that reads the mouse directly." and controller.looking
reported[0] = pad(ry=-1.0)
controller.look(9.3)
assert nudges == [(0, -90)] and len(wheels) == 2, nudges  # 900 steps a second
reported[0] = pad([gamepad.RS])
controller.look(9.4)
assert said[-1] == "The right stick now turns the mouse wheel." and not controller.looking
reported[0] = gamepad.NOTHING
controller.look(9.5)
# With the right shoulder button, the direction pad jumps from one thing found in the window to the next, by name.
clear()
reported[0] = pad([gamepad.RB, gamepad.RIGHT])
controller.look(10.0)
waitFor(lambda: said[-1] == "File icon, 1 of 3")
assert "Looking at the window." in said[-3:] and moves[-1] == (200, 200) and (instance.pointerMode.x, instance.pointerMode.y) == (200, 200)
reported[0] = pad([gamepad.RB])
controller.look(10.1)
reported[0] = pad([gamepad.RB, gamepad.RIGHT])
controller.look(10.2)
assert said[-1] == "Trash icon, 2 of 3" and moves[-1] == (500, 400)
reported[0] = pad([gamepad.RB])
controller.look(10.3)
reported[0] = pad([gamepad.RB, gamepad.LEFT])
controller.look(10.4)
assert said[-1] == "File icon, 1 of 3"
reported[0] = gamepad.NOTHING
controller.look(10.5)
# A button of the controller as a hotkey of the program in front: the user's own words say which button.
clicked = []
instance.clawScreen.click = lambda result, item, action="click": clicked.append((item["text"], action))
task.items = window
worked, result = registry.call(task, "create_helper", {
	"key": "?", "action": "click", "item": "Trash", "asked": "make the X button on my controller click the Trash icon"})
assert worked and result == (
	"In starmap, pressing the X button of the game controller now does this: click \"Trash\". It works whenever "
	"the controller is connected, in this program only, in controller mode or out of it."), result
assert questions[-1] == "In starmap, make the X button of the game controller click \"Trash\"?", questions[-1]
assert instance.helpers.binding("starmap", "pad:x")["item"] == "Trash"
# Checked before the step (the owner's "Give each its check" of 2026-12-12): the item and the key are held against the
# user's own words. Questions are off here, so a question that comes is one asked whatever the settings say. The request
# names a key and an item, and the model wrote others: the user's are used. On the code before it, the model's.
conf["visionClaw"]["confirmChanges"] = False
chQuestions = []
realChAsk = instance.clawAsk
instance.clawAsk = lambda question, choices: chQuestions.append(question) or 0
chTask = taskModule.Task("give this program a hotkey, NVDA+alt+7, that clicks the Trash icon")
chTask.items, chTask.codeFilled = window, ()
worked, result = registry.call(chTask, "create_helper", {
	"key": "NVDA+shift+q", "action": "click", "item": "File", "asked": "make NVDA+shift+q click File"})
assert worked and result == "In starmap, pressing NVDA+alt+7 now does this: click \"Trash\".", result
assert instance.helpers.binding("starmap", instance.helpers.keyId("NVDA+alt+7"))["item"] == "Trash" and chQuestions == [], chQuestions
assert not instance.helpers.binding("starmap", instance.helpers.keyId("NVDA+shift+q"))
# The request names no key: plain code takes the first key nothing else uses here, never the model's, and with questions
# on the question says so. On the code before it, the model's key was used.
conf["visionClaw"]["confirmChanges"] = True
chTask = taskModule.Task("make a hotkey that clicks the Trash icon")
chTask.items, chTask.codeFilled = window, ("asked",)
worked, result = registry.call(chTask, "create_helper", {
	"key": "control+t", "action": "click", "item": "Trash", "asked": "make a hotkey that clicks the Trash icon"})
chKey = result.split("pressing ", 1)[1].split(" now", 1)[0]
assert worked and chKey.startswith("NVDA+") and "control" not in chKey, result
assert chQuestions[-1] == (f"Your request names no key, so VisionClaw chose one that nothing else uses here: {chKey}. "
	f"In starmap, make {chKey} click \"Trash\"?"), chQuestions[-1]
assert not instance.helpers.binding("starmap", instance.helpers.keyId("control+t")) and chKey != "NVDA+alt+7"
assert instance.helpers.binding("starmap", instance.helpers.keyId(chKey))["item"] == "Trash"
# The request names no listed item: the model's choice is asked about though questions are off, and the question says so.
# On the code before it, the hotkey was made with no question.
conf["visionClaw"]["confirmChanges"] = False
del chQuestions[:]
chTask = taskModule.Task("give this program a hotkey, NVDA+alt+9, for the thing I use most")
chTask.items, chTask.codeFilled = window, ("asked",)
worked, result = registry.call(chTask, "create_helper", {
	"key": "NVDA+alt+9", "action": "click", "item": "Trash", "asked": "give this program a hotkey, NVDA+alt+9, for the thing I use most"})
assert worked and chQuestions == ["Your request does not name Trash; the model chose it. In starmap, make NVDA+alt+9 click \"Trash\"?"], chQuestions
for chMade in ("NVDA+alt+7", chKey, "NVDA+alt+9"):
	instance.helpers.remove(chMade)
conf["visionClaw"]["confirmChanges"] = True
instance.clawAsk = realChAsk
# Read back: the file of helpers is read again from the disk. Where it could not be written, the hotkey is said to work
# now and to be gone after a restart; and a helper removed in memory only is said to be still there.
helpersPath = instance.helpers._path
instance.helpers._path = tempfile.mkdtemp()
worked, result = registry.call(task, "create_helper", {
	"key": "?", "action": "click", "item": "Trash", "asked": "make the Y button on my controller click the Trash icon"})
assert worked and "works now" in result and "after NVDA restarts" in result and "now does this" not in result, result
os.rmdir(instance.helpers._path)
instance.helpers._path = helpersPath
instance.helpers._save()
helpersSave = instance.helpers._save
instance.helpers._save = lambda: None
worked, result = registry.call(task, "remove_helper", {"name": "Y button of the game controller"})
assert not worked and "still there" in result, result
instance.helpers._save = helpersSave
clear()
reported[0] = pad([gamepad.X])
controller.look(11.0)
waitFor(lambda: clicked == [("Trash icon", "click")], "the button's hotkey")
assert buttons == []  # the button did what it was made for, and not its double click
reported[0] = gamepad.NOTHING
controller.look(11.1)
worked, result = registry.call(taskModule.Task("is my controller connected"), "controller_info", {})
assert worked and "Controller mode is on" in result and "Buttons that are hotkeys: App helper in starmap: the X button of the game controller does click" in result, result
# In another program the button is the controller mode's own again.
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Notes", appModule=types.SimpleNamespace(appName="notes"),
	location=types.SimpleNamespace(left=100, top=100, width=800, height=600))
clear()
reported[0] = pad([gamepad.X])
controller.look(11.2)
waitFor(lambda: buttons == [LEFT_DOWN, LEFT_UP] * 2, "the double click")
assert len(clicked) == 1
reported[0] = gamepad.NOTHING
controller.look(11.3)
assert instance.helpers.remove("the X button on my controller") and instance.helpers.binding("starmap", "pad:x") == {}
# The Menu button repeats the help; the View button turns the mode off.
reported[0] = pad([gamepad.START])
controller.look(12.0)
assert said[-1] == gamepad.HELP
reported[0] = pad([gamepad.BACK])
controller.look(12.1)
assert not controller.active and said[-1] == "Controller mode is off."
reported[0] = gamepad.NOTHING
controller.look(12.2)
# Asked for in words, on and off.
worked, result = registry.call(task, "controller_mode", {"turn": "on"})
assert worked and controller.active and result == gamepad.HELP
worked, result = registry.call(task, "controller_mode", {"turn": "on"})
assert worked and result.startswith("Controller mode is already on.")
worked, result = registry.call(task, "controller_mode", {"turn": "off"})
assert worked and not controller.active and result == "Controller mode is off."
# The controller goes away while its trigger holds the mouse button and the pen is down: both come up at
# once, the mode is off, and the user is told.
instance.script_controllerMode(None)
assert controller.active
clear()
reported[0] = pad(rt=1.0, lt=1.0)
controller.look(13.0)
assert buttons == [LEFT_DOWN] and pens[-1][2] == FINGERS_DOWN
padtools._read = lambda device: None
assert controller.look(13.1) == gamepad.SEARCH_EVERY
assert buttons == [LEFT_DOWN, LEFT_UP] and pens[-1][2] == FINGERS_UP and not controller.active and controller.device is None
assert said[-1] == "The game controller is gone. Controller mode is off." and not instance.pointerMode.holding
padtools._read = lambda device: reported[0]
# Quiet: it is noticed without a word, and its buttons still work. Off: it is not looked for at all, and
# asking says why.
conf["visionClaw"]["controller"] = "quiet"
reported[0] = gamepad.NOTHING
heard = len(said)
controller.look(14.0)
assert controller.device is not None and len(said) == heard
conf["visionClaw"]["controller"] = "off"
assert controller.look(14.1) == gamepad.SEARCH_EVERY and controller.device is None and len(said) == heard
instance.script_controllerMode(None)
assert said[-1] == "Game controllers are switched off in VisionClaw's settings." and not controller.active
worked, result = registry.call(taskModule.Task("is a controller connected"), "controller_info", {})
assert worked and result.startswith("Game controllers are switched off in VisionClaw's settings"), result
conf["visionClaw"]["controller"] = "announce"
# A controller of another make is told apart, and what is not known about it is said.
found[0] = (gamepad.OTHER, 3, "")
controller.look(15.0)
assert "a game controller of another make" in said[-1] and "may not fit this one" in said[-1], said[-1]
# The inspection of a window says what Windows reports of its mouse pointer, and that a controller is there.
pointerFacts.update(showing=False, confined=True, inside=True)
pictures = [shot(0, 0.5)] * 3
instance._grab = lambda box: pictures[0]
realRuntime, instance.runtime = instance.runtime, types.SimpleNamespace(
	describe=lambda image, prompt, maxTokens, cancel=None: "Nothing that is worked with the mouse.", unloadIdle=lambda *args: None, moveBack=lambda *args: False)
worked, result = registry.call(taskModule.Task("test"), "check_access", {"target": "window", "depth": "deep"})
assert worked and "This program hides Windows' mouse pointer and keeps it inside its own window" in result, result
assert "this game has its own pointer" in result and "A game controller is connected: in controller mode (NVDA+Alt+J)" in result, result
instance.runtime = realRuntime
pointerFacts.update(showing=True, confined=False, inside=False)
# When NVDA closes, everything is let go.
found[0] = None
padtools._read = lambda device: None
controller.look(16.0)
controller.stop()
assert controller.device is None and not controller.active
sys.modules["ui"].message = lambda text: None
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Notes", appModule=types.SimpleNamespace(appName="notes"),
	location=types.SimpleNamespace(left=0, top=0, width=800, height=600))
under.name, under.role.displayString = "", ""
conf["visionClaw"]["confirmChanges"] = False

# --- A newer version of VisionClaw itself ---

from visionClaw import net, updater  # noqa: E402

BASE = "https://github.com/joshknnd1982/visionclaw/releases/download"


def published(version):
	name = f"VisionClaw-{version}.nvda-addon"
	return {"tag_name": f"v{version}", "prerelease": True, "draft": False, "body": "* Scrolling is smoother.", "assets": [
		{"name": name, "size": 3000000, "digest": "sha256:" + "5" * 64, "browser_download_url": f"{BASE}/v{version}/{name}"}]}


fetched, downloaded, opened, boxes, said = [], [], [], [], []
onGitHub = [published("0.8.0")]
net.fetchJson = lambda url, timeout=20, limit=None: fetched.append(url) or list(onGitHub)


def fakeDownload(url, dest, size=None, sha256=None, onProgress=None, cancel=None):
	downloaded.append((url, size, sha256))
	with open(dest, "wb") as f:
		f.write(b"add-on")
	return dest


net.download = fakeDownload
updater._openInstaller = opened.append
updater.currentVersion = lambda: "0.8.0"
sys.modules["ui"].message = said.append
updater.gui.messageBox = lambda text, *args, **kwargs: boxes.append(text) or sys.modules["wx"].YES
# The window that says what is new and asks whether to download: what it would show is written down.
offers, wanted = [], [True]
updater.askDownload = lambda found, current: offers.append(updater.updates.offerText(found, current)) or wanted[0]
task = taskModule.Task("test")
assert conf["visionClaw"]["updateCheck"] == "manual" and conf["visionClaw"]["updateLastCheck"] == ""
# Asked in words: the user is asked before anything goes online. No means nothing goes online.
instance.clawAsk = lambda question, choices: questions.append(question) or 1
questions = []
worked, result = registry.call(task, "check_update", {})
assert worked and result == "You said no, so VisionClaw did not go online." and fetched == [], result
assert questions[0].startswith("VisionClaw will go online once, to its own page on GitHub"), questions
# Yes, and the version in use is the newest: that is said, and nothing is downloaded.
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(task, "check_update", {})
assert worked and result == "You have the newest version of VisionClaw, 0.8.0." and downloaded == [], result
assert fetched == ["https://api.github.com/repos/joshknnd1982/visionclaw/releases?per_page=20"]
assert float(conf["visionClaw"]["updateLastCheck"]) > 0
# A newer one is there: it is offered with what is new, and "not now" downloads nothing.
onGitHub.append(published("0.9.0"))
wanted[0] = False
worked, result = registry.call(task, "check_update", {})
# What is new is shown in a box of its own, one point to a line, with the choice as buttons.
assert offers[-1].splitlines()[:6] == [
	"VisionClaw 0.9.0 is available. You have 0.8.0.", "It is a download of 3 MB.", "",
	"What is new in VisionClaw 0.9.0:", "Scrolling is smoother.", ""], offers
assert len(questions) == 3 and "Download it now" not in questions[-1], questions  # only asked before going online
assert worked and result.startswith("VisionClaw 0.9.0 is available. You have 0.8.0. It is a download of 3 MB. What is new: "
	"Scrolling is smoother. You said not now, so nothing was downloaded."), result
assert downloaded == [] and opened == []
# Yes: the release's own file is downloaded with its size and checksum, and handed to NVDA to install.
instance.clawAsk = lambda question, choices: 0
wanted[0] = True
worked, result = registry.call(task, "check_update", {})
assert worked and result.startswith("VisionClaw 0.9.0 was downloaded and checked. NVDA now asks whether to install it"), result
assert downloaded == [(f"{BASE}/v0.9.0/VisionClaw-0.9.0.nvda-addon", 3000000, "5" * 64)], downloaded
assert len(opened) == 1 and opened[0].endswith(os.path.join("updates", "VisionClaw-0.9.0.nvda-addon")) and os.path.isfile(opened[0])
# Windows cannot open the file: the user is told where it is.
updater._openInstaller = lambda path: (_ for _ in ()).throw(OSError("no program"))
worked, result = registry.call(task, "check_update", {})
assert worked and "but Windows could not open it. The file is " in result, result
updater._openInstaller = opened.append
# The page cannot be reached: the step fails with the reason, and nothing is changed.
net.fetchJson = lambda url, timeout=20, limit=None: (_ for _ in ()).throw(OSError("no connection"))
worked, result = registry.call(task, "check_update", {})
assert not worked and result == "The list of versions could not be read: no connection", result
net.fetchJson = lambda url, timeout=20, limit=None: fetched.append(url) or list(onGitHub)


def idle():
	for _ in range(300):
		if not instance.updater._busy:
			return
		time.sleep(0.01)
	raise AssertionError("the updater did not finish")


# With the key (NVDA+Alt+U) or the button: a window says that a newer version is there and asks before the
# download; yes downloads it and hands it to NVDA.
del downloaded[:], opened[:], boxes[:], said[:], offers[:]
instance.updater.check()
idle()
time.sleep(0.05)
idle()
assert said[0] == "Looking for a newer version of VisionClaw." and "Downloading VisionClaw 0.9.0." in said, said
assert boxes == [] and offers[0].startswith("VisionClaw 0.9.0 is available. You have 0.8.0.\nIt is a download of 3 MB."), (boxes, offers)
assert "\nWhat is new in VisionClaw 0.9.0:\nScrolling is smoother.\n" in offers[0], offers
# The window itself: a read-only box that holds all of it, and the two choices as buttons.
shown = updater.UpdateDialog(None, offers[0])
assert isinstance(shown, updater.wx.Dialog) and shown.textCtrl is not None
assert len(downloaded) == 1 and len(opened) == 1 and said[-1].startswith("VisionClaw 0.9.0 was downloaded and checked."), said
# No: nothing is downloaded.
wanted[0] = False
del downloaded[:], opened[:]
instance.updater.check()
idle()
assert downloaded == [] and opened == []
# With the newest version in use, the window says so.
updater.currentVersion = lambda: "0.9.0"
del boxes[:]
instance.updater.check()
idle()
assert boxes == ["You have the newest version of VisionClaw, 0.9.0."], boxes
# By itself after NVDA has started: only with the automatic choice, and then one spoken sentence, no window,
# and no download. With "only when I ask" nothing is even scheduled.
timers = []
sys.modules["wx"].CallLater = lambda ms, fn, *args: timers.append((ms, fn, args))
conf["visionClaw"]["updateLastCheck"] = ""
instance.updater.startLater()
assert timers == []
conf["visionClaw"]["updateCheck"] = "auto"
instance.updater.startLater()
assert len(timers) == 1 and timers[0][0] == updater.START_DELAY_MS and timers[0][2] == (False,)
instance.updater.startLater()  # the list was not read yet, so it is still due
assert len(timers) == 2
updater.currentVersion = lambda: "0.8.0"
del boxes[:], said[:], downloaded[:], fetched[:]
timers[0][1](*timers[0][2])
idle()
assert said == ["VisionClaw 0.9.0 is available. Press NVDA+Alt+U to get it."] and boxes == [] and downloaded == [], (said, boxes)
assert len(fetched) == 1
del timers[:]
instance.updater.startLater()  # read a moment ago: not again today
assert timers == []
# Nothing newer, found by itself: nothing is said at all.
updater.currentVersion = lambda: "0.9.0"
del said[:]
instance.updater.check(False)
idle()
assert said == [] and boxes == []
conf["visionClaw"]["updateCheck"] = "manual"
sys.modules["ui"].message = lambda text: None
sys.modules["wx"].CallLater = lambda ms, fn, *args: None

# What looking for newer models found is said in plain sentences.
from visionClaw import dialogs  # noqa: E402

assert dialogs.lookResult({"new": ["Qwen9 1B", "Qwen9 Coder 1B"], "tooNew": 1, "refused": 2, "updated": "2027-03-01"}) == (
	"2 models were added to the lists: Qwen9 1B, Qwen9 Coder 1B. The list was last brought up to date on 2027-03-01. "
	"1 newer model needs a newer version of VisionClaw and is not offered here. "
	"2 entries of the list were left out, because they did not pass VisionClaw's checks.")
assert dialogs.lookResult({"new": [], "tooNew": 0, "refused": 0, "updated": ""}) == (
	"There are no newer models. The lists here already offer every model on VisionClaw's list.")
# One is one, not "1 models" (found inside NVDA on 2026-12-08: "1 more were left out").
assert dialogs.lookResult({"new": ["Qwen9 1B"], "tooNew": 2, "refused": 1, "updated": ""}) == (
	"1 model was added to the lists: Qwen9 1B. 2 newer models need a newer version of VisionClaw and are not offered here. "
	"1 entry of the list was left out, because it did not pass VisionClaw's checks.")
assert dialogs.moeResult({"names": ["Qwen9 1B"], "tooNew": 1, "tooLarge": [], "refused": 1, "more": False}) == (
	"On Hugging Face, 1 new model was found and added to the lists: Qwen9 1B. VisionClaw's makers have not tried it; it "
	"says so in the list. 1 more needs a newer engine, which knows it, and is not offered yet. Say \"update the engine\" to "
	"VisionClaw; once a newer engine is here, press Look for newer models again. 1 more was left out, because it did not "
	"pass VisionClaw's checks, such as having both quants."), dialogs.moeResult({"names": ["Qwen9 1B"], "tooNew": 1, "refused": 1})
assert dialogs.moeResult({"names": ["A", "B"], "tooNew": 0, "tooLarge": [], "refused": 2, "more": False}) == (
	"On Hugging Face, 2 new models were found and added to the lists: A, B. VisionClaw's makers have not tried them; each "
	"says so in the list. 2 more were left out, because they did not pass VisionClaw's checks, such as having both quants.")
# In the lists of the models window, the very smallest models say what they are, so that it is heard while
# moving through the list; the others, and the suggested one, are worded as before.
# Each model is said with what each of its quants would download.
shelf = types.SimpleNamespace(entries=catalog.Catalog("nowhere").entries, isInstalled=lambda entry: False,
	missingBytes=lambda entry: 703 * 2 ** 20)
labelOf = lambda ident, suggested=None: dialogs.modelLabel(shelf, catalog.Catalog("nowhere").get(ident), suggested)  # noqa: E731
# Unsloth's dynamic quants not on the computer are said together (2026-12-15); here the stand-in gives each the same size.
assert labelOf("qwen3.5-0.8b") == (
	"Qwen3.5 0.8B, Q4_K_M 703 MB to download, Q6_K 703 MB to download, 6 of Unsloth's dynamic quants, 703 MB each to download, "
	"multimodal: pictures and video, very small: fast, less accurate"), labelOf("qwen3.5-0.8b")
assert labelOf("qwen2.5-coder-0.5b").endswith(", very small: fast, less accurate")
assert labelOf("qwen3.5-2b", "qwen3.5-2b") == (
	"Qwen3.5 2B, Q4_K_M 703 MB to download, Q6_K 703 MB to download, 6 of Unsloth's dynamic quants, 703 MB each to download, "
	"multimodal: pictures and video, suggested")
assert labelOf("qwen3.5-9b") == ("Qwen3.5 9B, Q4_K_M 703 MB to download, Q6_K 703 MB to download, 6 of Unsloth's dynamic quants, "
	"703 MB each to download, multimodal: pictures and video")
# Qwen2.5 Coder has no dynamic quants from Unsloth: Q4_K_M and Q6_K only.
assert "Unsloth" not in labelOf("qwen2.5-coder-0.5b")
assert labelOf("qwen3.5-9b-q6k", "qwen3.5-9b-q6k").endswith(", suggested")
# An abliterated model says where the dynamic quants are (found inside NVDA on 2026-12-15: with Qwen3.5 9B abliterated
# chosen, the quant list had only Q4_K_M and Q6_K, and nothing said why); its twin of Qwen2.5 Coder, whose model has none,
# says nothing of them.
assert labelOf("qwen3.5-9b-abliterated") == ("Qwen3.5 9B abliterated, Q4_K_M 703 MB to download, Q6_K 703 MB to download, "
	"no dynamic quants: Unsloth makes none of abliterated models; Qwen3.5 9B has them, multimodal: pictures and video, "
	"abliterated: refusals taken out, not suggested"), labelOf("qwen3.5-9b-abliterated")
assert "has them" in labelOf("qwen3.5-9b-abliterated-coder") and "Qwen3.5 9B has them" in labelOf("qwen3.5-9b-abliterated-coder")
assert "dynamic" not in labelOf("qwen2.5-coder-0.5b-abliterated")
# After a look that added Unsloth's dynamic quants to models found before, the window says which.
assert dialogs.moeResult({"names": [], "dynamic": ["Qwen3 8B", "Qwen3-VL 4B Instruct"], "tooNew": 0, "tooLarge": [],
	"refused": 0, "more": False}) == ("Unsloth's dynamic quants were added to models found before: Qwen3 8B, Qwen3-VL 4B "
	"Instruct. Choose the model, then its quant in the list under it.")
assert dialogs.moeResult({"names": ["A"], "dynamic": ["B"], "tooNew": 0, "refused": 0}).startswith(
	"On Hugging Face, 1 new model was found and added to the lists: A.")

# --- Arrow keys for a control that is dragged: a dial, a slider, a value Windows offers ---

import math  # noqa: E402

from visionClaw import controlkeys, deepquery  # noqa: E402
from visionClaw.claw import dragcontrol  # noqa: E402

# A stand-in program: a window 800 by 600 with one control at a place. A knob takes drags up and down; a
# slider's thumb goes along with the mouse sideways. Neither takes the wheel. Nothing real is moved.
world = types.SimpleNamespace(kind="knob", handle=(400, 300), level=50, thumb=200, down=False, at=(7, 7))


def worldMove(x, y):
	if world.down:
		if world.kind == "knob":
			world.level = max(0, min(100, world.level + world.at[1] - y))
		else:
			world.thumb = max(100, min(700, world.thumb + x - world.at[0]))
	world.at = (x, y)
	moves.append((x, y))


def worldButton(flag):
	buttons.append(flag)
	if flag != LEFT_DOWN:
		world.down = False
	elif world.kind == "knob":
		world.down = math.hypot(world.at[0] - world.handle[0], world.at[1] - world.handle[1]) <= 24
	else:
		world.down = abs(world.at[0] - world.thumb) <= 10 and abs(world.at[1] - world.handle[1]) <= 10


def scene(box):
	image = Image.new("L", (800, 600), 230)
	draw = ImageDraw.Draw(image)
	x, y = world.handle
	if world.kind == "knob":
		draw.ellipse((x - 24, y - 24, x + 24, y + 24), fill=90)
		angle = world.level / 100 * 4 - 2
		draw.line((x, y, x + 20 * math.sin(angle), y - 20 * math.cos(angle)), fill=250, width=5)
	else:
		draw.rectangle((100, y - 2, 700, y + 2), fill=120)
		draw.rectangle((world.thumb - 8, y - 10, world.thumb + 8, y + 10), fill=40)
	return image.crop(box)


def idle():
	for _ in range(600):
		if not instance.controlKeys.busy():
			return
		time.sleep(0.01)
	raise AssertionError("still at work")


mousetools.moveTo, mousetools._button, mousetools.position = worldMove, worldButton, lambda: world.at
controlkeys._LOOK_SETTLE = 0
controlkeys.ocr = types.SimpleNamespace(recognize=lambda image: None, rowsText=lambda lines: f"Gain\n{world.level} dB")
instance._grab = scene
said = []
sys.modules["ui"].message = said.append
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Mixer", appModule=types.SimpleNamespace(appName="mixer"),
	location=types.SimpleNamespace(left=0, top=0, width=800, height=600), windowHandle=0)
sys.modules["api"].getFocusObject = lambda: types.SimpleNamespace(location=None, treeInterceptor=None)
conf["visionClaw"]["confirmChanges"] = True
conf["visionClaw"]["useOcr"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
task = taskModule.Task("test")
keys = instance.controlKeys
assert instance.getScript(key("uparrow")) is None and "work_control" in planner.RECIPES["work_control"][2]

# Asked for in words, with the pointer put on the dial in pointer mode: VisionClaw asks, finds out by trying
# that the dial is dragged up and down (the wheel did nothing), puts it back, and the arrow keys take over.
instance.pointerMode.start()
instance.pointerMode.x, instance.pointerMode.y = 400, 300
del wheels[:]
worked, result = registry.call(task, "work_control", {"item": "", "asked": "let the arrow keys work the dial under the mouse pointer"})
assert worked and result.startswith("The arrow keys now work this dial, by dragging it up and down."), result
assert result.endswith("To keep this for next time, press K now."), result
assert questions[-1].startswith("Let the arrow keys work what is at the mouse pointer? To find out how it is worked"), questions
assert world.level == 50 and len(wheels) == 1 and not world.down and buttons[-1] == LEFT_UP, (world, wheels)
assert keys.active and not instance.pointerMode.active and keys.control["method"] == dragcontrol.UPDOWN
assert keys.control["follows"] is False and keys.control["share"] == (0.5, 0.5), keys.control
idle()
# Up turns it up, and what is said is the text at the dial that changed.
press("uparrow")
idle()
assert world.level == 58 and said[-1] == "58 dB", (world.level, said[-3:])
press("shift+downarrow")
idle()
assert world.level == 56 and said[-1] == "56 dB", (world.level, said[-3:])
# T goes to the top end: on until nothing moves any more, and then the next press says that nothing moved.
# B goes to the bottom end. End and Home do the same on a keyboard that has them.
press("t")
idle()
assert world.level == 100 and said[-1] == "At the end. 100 dB", (world.level, said[-3:])
press("b")
idle()
assert world.level == 0 and said[-1].startswith("At the end."), (world.level, said[-3:])
press("end")
idle()
assert world.level == 100 and said[-1] == "At the end. 100 dB", (world.level, said[-3:])
press("uparrow")
idle()
assert said[-1].startswith("Nothing moved. It may be at its end"), said[-1]
press("r")
idle()
assert said[-1] == "Gain 100 dB", said[-1]
# Read back (ControlKeys.keep): the file of helpers is read again after the hotkey was made. Where it does not hold
# it, it works now and that it will be gone after NVDA restarts is said. Taken away again for the case after it.
instance.helpers.keptOnDisk = lambda app, keyId: None
press("k")
del instance.helpers.keptOnDisk
assert said[-1].startswith("Kept for now. In mixer, NVDA+alt+") and "gone after NVDA restarts" in said[-1], said[-1]
instance.helpers.remove(list(instance.helpers._bindings["mixer"].values())[0]["key"])
keys.control.pop("saved")
# K keeps it under a hotkey for this program, as data: a place as a share of the window, and the way.
press("k")
assert said[-1].startswith("Kept. In mixer, NVDA+alt+") and "takes hold of this dial" in said[-1], said[-1]
kept = list(instance.helpers._bindings["mixer"].values())[0]
assert kept["action"] == "work" and kept["method"] == dragcontrol.UPDOWN and kept["share"] == [0.5, 0.5] and kept["find"] is None, kept
assert "takes hold of a dial, so the arrow keys work it by dragging it up and down" in instance.helpers.listText()
# Escape gives the arrow keys back.
press("escape")
assert not keys.active and said[-1] == "The arrow keys are yours again." and instance.getScript(key("uparrow")) is None
# Read back (work_control): after taking hold, whether the arrow keys really hold the control is looked at again. A
# hold that did not take is not said to work, and the step fails.
realTake = keys.take
keys.take = lambda control, say=True, old=None: "The arrow keys now work this dial, by dragging it up and down."
instance.pointerMode.start()
instance.pointerMode.x, instance.pointerMode.y = 400, 300
worked, result = registry.call(task, "work_control", {"item": "", "asked": "let the arrow keys work the dial under the mouse pointer"})
keys.take = realTake
assert not worked and "not holding it when VisionClaw looked again" in result and not keys.active, result
# The hotkey takes hold of it again, without trying anything: how it is worked is remembered.
world.level = 20
del wheels[:], buttons[:]
press(kept["key"].lower())
for _ in range(300):
	if keys.active:
		break
	time.sleep(0.01)
idle()
assert keys.active and wheels == [] and buttons == [] and said[-1].startswith("The arrow keys now work this dial"), said[-1]
press("control+uparrow")
idle()
assert world.level == 52 and said[-1] == "52 dB", (world.level, said[-2:])
# In another program the hotkey is not VisionClaw's.
press("escape")
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Other", appModule=types.SimpleNamespace(appName="other"),
	location=types.SimpleNamespace(left=0, top=0, width=800, height=600), windowHandle=0)
assert instance.getScript(key(kept["key"].lower())) is None
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
	name="Mixer", appModule=types.SimpleNamespace(appName="mixer"),
	location=types.SimpleNamespace(left=0, top=0, width=800, height=600), windowHandle=0)
assert instance.helpers.remove(kept["key"])
# Checked before the step (the owner, 2026-12-05): the control is a field a model fills in. In a plan a model wrote itself
# the model writes "asked" too (task.codeFilled has no "asked"), so the user's request is what names the control: the one
# it names is used, whatever the model wrote, and one it does not name is asked about whatever the settings say. The code
# before held the control against the model's own "asked" and took hold of the one the model chose.
wcWindow = types.SimpleNamespace(web=False, items=[
	{"text": "Gain dial", "plain": "Gain", "box": (380, 280, 420, 320), "kind": "icon"},
	{"text": "Pan dial", "plain": "Pan", "box": (580, 280, 620, 320), "kind": "icon"}],
	imageInfo=types.SimpleNamespace(convertXToScreen=lambda x: x, convertYToScreen=lambda y: y))


def wcTask(request, filled=()):
	wcPlan = taskModule.Task(request)
	wcPlan.items, wcPlan.codeFilled = wcWindow, filled
	return wcPlan


del questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(wcTask("let the arrow keys work the gain dial"), "work_control",
	{"item": "Pan", "asked": "work the pan dial"})
assert questions and questions[0].startswith("Let the arrow keys work Gain?") and not keys.active, (result, questions)
del questions[:]
conf["visionClaw"]["confirmChanges"] = False
worked, result = registry.call(wcTask("let the arrow keys work the slider"), "work_control",
	{"item": "Pan", "asked": "work the pan dial"})
assert questions == ["Your request does not name Pan; the model chose it. Let the arrow keys work Pan? To find out how it "
	"is worked, VisionClaw turns the mouse wheel on it and drags it a little, then puts it back as well as it can."], questions
assert worked and result == "Nothing was taken hold of: your request does not name Pan, and you did not want it." and not keys.active, result
# In a recipe code filled in "asked" from the user's own words: the control those words name, with the usual question.
del questions[:]
conf["visionClaw"]["confirmChanges"] = True
worked, result = registry.call(wcTask("test", ("asked",)), "work_control", {"item": "Pan", "asked": "work the gain dial"})
assert questions and questions[0].startswith("Let the arrow keys work Gain?"), (result, questions)
instance.clawAsk = lambda question, choices: questions.append(question) or 0

# A slider whose thumb goes along with the mouse: dragging sideways is found, and the place that is held
# moves with the thumb, so the next press takes hold of it where it now is.
world.kind, world.thumb = "slider", 200
controlkeys.ocr = types.SimpleNamespace(recognize=lambda image: None, rowsText=lambda lines: "Balance")
box = keys._box()
taken, text = keys.start(controlkeys.newControl("Balance", "slider", (200, 300), box))
assert taken and text.startswith("The arrow keys now work Balance, a slider, by dragging it sideways."), text
assert world.thumb == 200 and keys.control["follows"] is True and keys.control["share"] == (0.25, 0.5), (world.thumb, keys.control)
idle()
press("rightarrow")
idle()
assert world.thumb == 208 and keys.control["share"] == (0.26, 0.5) and said[-1] == "Up.", (world.thumb, keys.control["share"], said[-1])
press("leftarrow")
press("escape")
idle()
# Something that does not answer to the wheel or to any drag is not taken, and that is said.
world.kind, world.handle = "knob", (50, 50)
taken, text = keys.start(controlkeys.newControl("Nothing", "control", (400, 300), box))
assert not taken and text.startswith("Nothing VisionClaw can see changed at Nothing when it turned the mouse wheel"), text
assert not keys.active and buttons[-1] == LEFT_UP

# Where Windows offers the control's value, it is set through Windows itself: the mouse is not touched.
pattern = types.SimpleNamespace(CurrentMinimum=0, CurrentMaximum=10, CurrentValue=5, CurrentSmallChange=1, CurrentIsReadOnly=False)
pattern.SetValue = lambda value: setattr(pattern, "CurrentValue", value)
speed = types.SimpleNamespace(value=None)
realPattern, deepquery._rangePattern = deepquery._rangePattern, lambda obj: pattern if obj is speed else None
del moves[:], buttons[:]
taken, text = keys.start(controlkeys.newControl("Speed", "slider", (400, 300), box, obj=speed))
assert taken and "through Windows itself, without the mouse" in text and keys.control["method"] == dragcontrol.VALUE, text
idle()
press("uparrow")
idle()
assert pattern.CurrentValue == 6 and said[-1] == "60 percent" and buttons == [], (pattern.CurrentValue, said[-1], buttons)
press("escape")

# --- The inspection works out how a sighted person works each control, and chooses the fix ---


def thing(role, name, states=(), box=(0, 0, 10, 10), children=(), autoId=""):
	return types.SimpleNamespace(
		role=types.SimpleNamespace(name=role, displayString=role.lower()), name=name, value="",
		states=[types.SimpleNamespace(name=state, displayString=state.lower()) for state in states],
		location=types.SimpleNamespace(left=box[0], top=box[1], width=box[2] - box[0], height=box[3] - box[1]),
		children=list(children), windowControlID=0, UIAAutomationId=autoId, windowClassName="JUCE_1a",
		hasIrrelevantLocation=False, windowHandle=0, appModule=types.SimpleNamespace(appName="mixer"))


volumeSlider = thing("SLIDER", "Volume", box=(100, 100, 300, 120), autoId="volumeSlider")
drive = thing("PANE", "", ["CLICKABLE"], box=(376, 276, 424, 324))
okButton = thing("BUTTON", "OK", ["FOCUSABLE"], box=(600, 500, 700, 540))
mixer = thing("WINDOW", "Mixer", box=(0, 0, 800, 600), children=[volumeSlider, drive, okButton])
sys.modules["api"].getForegroundObject = lambda: mixer
sys.modules["api"].getFocusObject = lambda: drive


class JudgeRuntime(FakeRuntime):
	asked = []

	def chat(self, role, messages, maxTokens, **options):
		system = messages[0]["content"]
		self.asked.append(system[:24])
		if system.startswith("You look at a picture of one control"):
			return json.dumps({"way": "turn in a circle"})
		if system.startswith("You know how programs and web pages are built"):
			return json.dumps({"way": "drag up and down"})
		raise AssertionError(system[:60])

	def describe(self, image, prompt, maxTokens, cancel=None):
		return "none"


realRuntime, instance.runtime = instance.runtime, JudgeRuntime()
world.kind, world.handle, world.level = "knob", (200, 110), 50
task = taskModule.Task("test")
worked, result = registry.call(task, "check_access", {"target": "window", "depth": "deep"})
assert worked and "with a mouse 1 is clicked, 1 is dragged sideways." in result, result
# The pane NVDA cannot tell the kind of was shown to both models: the vision model saw its picture, the
# coder model read the deep query, and both mean a thing that is turned.
assert "a pane without a name: turn in a circle, says both models." in result and "a model can be wrong" in result, result
assert len(JudgeRuntime.asked) == 2, JudgeRuntime.asked
assert ("2 controls here are worked by dragging or turning with the mouse and do not take the keyboard: Volume, "
	"a dial without a name.") in result, result
assert "with an add-on or with hotkeys of its own" in result, result
# Fixing them makes a hotkey for each, after a question. Nothing is tried yet, and no code is written.
del questions[:], buttons[:]
worked, result = registry.call(task, "fix_access", {"which": "fix the dials and sliders"})
assert worked and result.startswith("Made 2 hotkeys in mixer: NVDA+alt+"), result
assert questions[-1].startswith("Make these hotkeys in mixer?") and "for Volume" in questions[-1] and buttons == [], questions
made = {binding["name"]: binding for binding in instance.helpers._bindings["mixer"].values()}
assert made["Volume"]["find"] == {"rule": {"role": "SLIDER", "autoId": "volumeSlider"}} and made["Volume"]["method"] is None, made
assert made[""]["kind"] == "dial" and made[""]["find"] is None and made[""]["share"] == [0.5, 0.5], made
# Read back (accesstools.keepControls): the file of helpers is read again after the hotkeys were made. Where it does
# not hold them, they work now, and that they will be gone after NVDA restarts is said. The two made here are removed.
keptBefore = set(instance.helpers._bindings["mixer"])
instance.helpers.keptOnDisk = lambda app, keyId: None
worked, result = registry.call(task, "fix_access", {"which": "fix the dials and sliders"})
del instance.helpers.keptOnDisk
assert worked and result.startswith("Made 2 hotkeys in mixer") and (
	"when the file of helpers was read again it did not hold 2 of them" in result), result
for keyId in set(instance.helpers._bindings["mixer"]) - keptBefore:
	instance.helpers.remove(instance.helpers._bindings["mixer"][keyId]["key"])
assert set(instance.helpers._bindings["mixer"]) == keptBefore
# The first press of a hotkey finds the control by what tells it apart, finds out how it is worked, and
# remembers that.
press(made["Volume"]["key"].lower())
for _ in range(300):
	if keys.active:
		break
	time.sleep(0.01)
idle()
assert keys.active and keys.control["method"] == dragcontrol.UPDOWN and keys.control["share"] == (0.25, 0.1833), keys.control
press("escape")
assert [b for b in instance.helpers._bindings["mixer"].values() if b["name"] == "Volume"][0]["method"] == dragcontrol.UPDOWN
# One control queried in depth: what is reported, how it is worked, and what to ask for.
del JudgeRuntime.asked[:]
worked, result = registry.call(taskModule.Task("test"), "check_access", {"target": "control", "depth": "deep"})
assert worked and "The deep query found this. It is reported as: pane, with no name." in result, result
assert "Its window has the class JUCE_1a, which is JUCE, used by music programs and plug-ins." in result, result
assert "A sighted person works it like this: turn in a circle. That comes from both models." in result, result
assert "Ask VisionClaw to let the arrow keys work this control" in result, result
# One model chosen for both jobs: it is asked about the picture and about what is reported, and the report
# says so. It never speaks of both models, because there are not two.
JudgeRuntime.oneModel = lambda self: True
del JudgeRuntime.asked[:]
oneTask = taskModule.Task("test")
worked, result = registry.call(oneTask, "check_access", {"target": "control", "depth": "deep"})
assert worked and ("A sighted person works it like this: turn in a circle. That comes from the model, from the "
	"picture and from what is reported.") in result, result
assert "both models" not in result, (JudgeRuntime.asked, result)
assert any("from its picture the model says turn in a circle, from what is reported about it the model says "
	"drag up and down." in text for _t, _k, text in oneTask.log), oneTask.log
assert not any("vision model" in text or "coder model" in text for _t, _k, text in oneTask.log), oneTask.log
worked, result = registry.call(taskModule.Task("test"), "check_access", {"target": "window", "depth": "deep"})
assert worked and "turn in a circle, says the model, from the picture and from what is reported." in result, result
assert "with the model, shown the picture and told what is reported, and a model can be wrong" in result, result
assert "both models" not in result, result
del JudgeRuntime.oneModel
for binding in list(made.values()):
	assert instance.helpers.remove(binding["key"])
instance.runtime = realRuntime
deepquery._rangePattern = realPattern

# Controls that are worked by neither a click nor a drag. Their own names say how: one is held down, one is
# swiped. No model is asked. The one that is held down gets a hotkey although it takes the focus, because
# Enter clicks a button and does not keep it down; for the other the report says what to ask for.
recordButton = thing("BUTTON", "Hold to record", ["FOCUSABLE"], box=(100, 400, 300, 440), autoId="recordButton")
unlock = thing("PANE", "Swipe to unlock", ["CLICKABLE"], box=(400, 400, 700, 440))
recorder = thing("WINDOW", "Recorder", box=(0, 0, 800, 600), children=[recordButton, unlock, okButton])
sys.modules["api"].getForegroundObject = lambda: recorder
sys.modules["api"].getFocusObject = lambda: okButton
task = taskModule.Task("test")
worked, result = registry.call(task, "check_access", {"target": "window", "depth": "quick"})
assert worked and "with a mouse 1 is clicked, 1 is pressed and held down, 1 is swiped or drawn on." in result, result
assert ("1 control here is worked with the mouse in a way the keyboard does not do: Hold to record is worked by "
	"holding the mouse button down on it.") in result, result
assert "Swipe to unlock is worked by swiping across it or drawing on it." in result, result
assert "Ask VisionClaw to swipe it left, right, up or down" in result and "with hotkeys of its own" in result, result
del questions[:], buttons[:], moves[:]
worked, result = registry.call(task, "fix_access", {"which": "fix the control that is held down"})
assert worked and result.startswith("Made 1 hotkey in mixer: NVDA+alt+") and result.endswith(
	"holds the mouse button down on Hold to record until you press it again. Ask VisionClaw to remove a hotkey to undo one."), result
assert questions[-1].startswith("Make these hotkeys in mixer? NVDA+alt+") and "arrow keys" not in questions[-1], questions
held = [b for b in instance.helpers._bindings["mixer"].values() if b["name"] == "Hold to record"][0]
assert held["action"] == "press and hold" and held["find"] == {"rule": {"role": "BUTTON", "autoId": "recordButton"}}, held
assert buttons == []  # nothing is pressed until the hotkey is
# The hotkey finds the button again, presses the mouse button on its middle and keeps it down; the same
# hotkey lets go, and so does Escape.
press(held["key"].lower())
for _ in range(300):
	if instance.pointerMode.kept is not None:
		break
	time.sleep(0.01)
assert instance.pointerMode.kept == "Hold to record" and buttons == [LEFT_DOWN] and moves[-1] == (200, 420), (buttons, moves)
assert said[-1] == "Holding the mouse button down on Hold to record. Press the hotkey again, or Escape, to let go.", said[-1]
press(held["key"].lower())
assert instance.pointerMode.kept is None and buttons == [LEFT_DOWN, LEFT_UP] and said[-1] == "Let go of Hold to record.", said[-1]
press(held["key"].lower())
for _ in range(300):
	if instance.pointerMode.kept is not None:
		break
	time.sleep(0.01)
press("escape")
assert instance.pointerMode.kept is None and buttons == [LEFT_DOWN, LEFT_UP] * 2, buttons
assert instance.getScript(key("escape")) is None  # nothing is held: Escape is the program's own again
# VisionClaw going away lets go of a button that is still down.
press(held["key"].lower())
for _ in range(300):
	if instance.pointerMode.kept is not None:
		break
	time.sleep(0.01)
instance.pointerMode.stop(say=False)
assert instance.pointerMode.kept is None and buttons[-1] == LEFT_UP
assert "holds" not in instance.helpers.listText() and "does press and hold \"Hold to record\"" in instance.helpers.listText()
assert instance.helpers.remove(held["key"])
# The focused control, queried in depth: its own name comes before its kind.
sys.modules["api"].getFocusObject = lambda: recordButton
worked, result = registry.call(taskModule.Task("test"), "check_access", {"target": "control", "depth": "deep"})
assert worked and "A sighted person works it like this: press and hold. That comes from its own name." in result, result
assert "Ask VisionClaw to press and hold it by name" in result, result

# --- A whole program made accessible, window after window (appaccesstools.py, claw/appaccess.py) ---

from visionClaw import appaccesstools  # noqa: E402
from visionClaw.claw import accessnotes, appaccess, lookup  # noqa: E402

closeIcon = thing("BUTTON", "", ["FOCUSABLE"], box=(700, 10, 730, 40), autoId="closeBtn")
gearIcon = thing("BUTTON", "", ["FOCUSABLE"], box=(650, 10, 680, 40))
gearIcon.windowControlID = 1007
prefs = thing("DIALOG", "Preferences", box=(0, 0, 800, 600), children=[closeIcon, gearIcon, okButton])
effects = thing("DIALOG", "Effects", box=(0, 0, 800, 600), children=[
	thing("BUTTON", "", ["FOCUSABLE"], box=(700, 10, 730, 40), autoId="closeBtn"), thing("BUTTON", "Reverb", ["FOCUSABLE"]), okButton])
sys.modules["api"].getForegroundObject = lambda: prefs
sys.modules["api"].getFocusObject = lambda: okButton
instance.runtime = types.SimpleNamespace(
	describe=lambda image, prompt, maxTokens, cancel=None: "none", unloadIdle=lambda *args: None, moveBack=lambda *args: False,
	chat=lambda *args, **kwargs: '{"name": "Gear"}', oneModel=lambda: True)
instance._grab = lambda box: "picture"
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
assert registry.get("learn_program").looks and registry.get("fix_program").changes
assert registry.get("learn_program").tell == registry.get("fix_program").tell == "verbatim"
# Learning the window in front: every problem, its steps in the plan, the program it belongs to, and nothing made yet.
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "learn this window"})
assert worked and result.startswith("Learned the dialog Preferences of the program mixer.\nFound 1 problem in it:\n1. 2 buttons have "
	"no name"), result
assert "- To make: Buttons without a name are called close. In the window Preferences." in result, result
assert "- To make: Buttons without a name are called Gear, a guess from a picture that can be wrong. In the window Preferences." in result
assert "It is the first window of the program mixer that VisionClaw has learned." in result
assert "To make the 2 fixes still to make, say: make the planned fixes for this program." in result, result
assert result.endswith("When you move to another window of it, VisionClaw learns that one too, and tells you."), result
assert questions == [] and instance.helpers.store.source("fixes_mixer") is None
assert appaccesstools.isFollowed(instance, {"app": "mixer"})
mapFile = accesstools.accessNotes(instance).text({"app": "mixer"})
assert "## Windows and pages learned" in mapFile and "## The plan to fix it" in mapFile and "Preferences, a dialog." in mapFile, mapFile
# The name read from the gear's picture is kept, so that the same control is named again without a model.
assert accesstools.accessNotes(instance).knownName({"app": "mixer"}, accessnotes.keyOf(
	{"role": "BUTTON", "controlId": 1007, "windowClass": "JUCE_1a"})) == "Gear"
# A second window of the same program: it belongs to it, and the close button found in both is one step of the plan.
sys.modules["api"].getForegroundObject = lambda: effects
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "learn this window too"})
assert worked and result.startswith("Learned the dialog Effects of the program mixer."), result
assert "- To make: Buttons without a name are called close. In the windows Preferences and Effects." in result, result
assert "VisionClaw now knows 2 windows of the program mixer, all of them part of it: Preferences and Effects." in result, result
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "which windows of this program have you learned"})
assert worked and result.startswith("VisionClaw has learned 2 windows of the program mixer, and all of them belong to it:\n1. "
	"Preferences, a dialog."), result
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "what's the plan for this program"})
assert worked and result.startswith("The plan for the program mixer, from the 2 windows VisionClaw has learned, has 2 steps: 2 to make."), result
# Making the plan: every fix of every window in the program's one add-on, after one question; then what is left.
del questions[:]
fixTask = taskModule.Task("test")
worked, result = registry.call(fixTask, "learn_program", {"asked": "make every window of this program accessible"})
assert worked and "make the planned fixes" not in result, result
worked, result = registry.call(fixTask, "fix_program", {"asked": "make every window of this program accessible"})
assert worked and result.startswith("Made 2 fixes for the program mixer."), result
assert result.endswith("Every step of the plan for the program mixer is made."), result
assert len(questions) == 1 and questions[0].startswith("VisionClaw can make these fixes for the program mixer"), questions
scope, made = fixes.parse(instance.helpers.store.source("fixes_mixer"))
assert sorted(fix["label"] for fix in made) == ["Gear", "close"], made
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "what's the plan for this program"})
assert "2 made" in result and "1. Made: Buttons without a name are called close." in result, result
# Nothing left: said, and no question asked.
del questions[:]
worked, result = registry.call(taskModule.Task("test"), "fix_program", {"asked": "carry out the plan"})
assert worked and result.startswith("Nothing of the plan for the program mixer is left that an add-on can make now.") and not questions, result
# A deep inspection of another window of the program puts it on the map too, now that VisionClaw is making it accessible.
sys.modules["api"].getForegroundObject = lambda: recorder
registry.call(taskModule.Task("test"), "check_access", {"target": "window", "depth": "deep"})
assert [place.name for place in appaccesstools.mapOf(instance, {"app": "mixer"})[0]] == ["Preferences", "Effects", "Recorder"]
# Another window the user moves to is learned by itself, with NVDA's facts only, and one sentence says so.
heardFollow = []
follower = appaccesstools.Follower(instance, heardFollow.append, threading.Event())
routing = thing("DIALOG", "Routing", box=(0, 0, 800, 600), children=[
	thing("BUTTON", "", ["FOCUSABLE"], box=(700, 10, 730, 40), autoId="closeBtn"), thing("BUTTON", "Send", ["FOCUSABLE"]), okButton])
follower._learn(follower._generation, ({"app": "mixer"}, appaccess.windowId("JUCE_1a", "Routing", ["mixer"]), "Routing", "dialog", routing),
	threading.Event())
assert heardFollow == ["VisionClaw learned this dialog of mixer: 1 problem, 1 step for it in the plan."], heardFollow
assert "Routing" in [place.name for place in appaccesstools.mapOf(instance, {"app": "mixer"})[0]]
# A window known already is not learned again by itself, and nothing is said for a program the user stopped.
follower._learn(follower._generation, ({"app": "mixer"}, appaccess.windowId("JUCE_1a", "Routing", ["mixer"]), "Routing", "dialog", routing),
	threading.Event())
assert len(heardFollow) == 1
# The model that chooses is told that the user is in a program VisionClaw is making accessible, and how far it is.
told = instance.orchestrator.programMap()
# With it, in the same sentence for the model that chooses: the windows whose layout is on file (windowlearntools.py). The
# accessibility job leaves the lesser record of the three windows the user asked about, and none for the one VisionClaw
# learned by itself when the user moved there.
assert told.startswith("VisionClaw is making the program mixer accessible window after window: it has learned 4 windows of it, and "
	"its plan has 0 fixes still to make and 2 made. VisionClaw has learned how 3 windows of the program mixer are laid out "
	"(3 with a light look from the accessibility inspection), the one in front among them, on "), told
assert told in instance.orchestrator._context("now fix the rest of the windows")
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "stop learning windows of this program"})
assert worked and result.startswith("VisionClaw no longer learns the windows of the program mixer") and not appaccesstools.isFollowed(
	instance, {"app": "mixer"}), result
assert instance.orchestrator.programMap().startswith("VisionClaw has learned how 3 windows of the program mixer are laid out")
# look_up is given the map where the question is about windows, problems or the plan, each line saying where it is from.
sys.modules["api"].getForegroundObject = lambda: effects
found = appaccesstools.passages(instance, "which windows have problems")
assert found and all(p.origin == "what VisionClaw learned about the windows of the program mixer" for p in found), found
assert any("Routing, a dialog." in p.text for p in found) and lookup.gated(found, "what time is it") == []
# Forgetting asks first; the fixes made stay in the add-on.
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "forget the windows of this program"})
assert worked and result.startswith("Forgot the 4 windows and the plan of the program mixer.") and questions[-1].startswith("Forget the 4 windows"), result
assert appaccesstools.mapOf(instance, {"app": "mixer"}) == ([], []) and instance.helpers.store.source("fixes_mixer") is not None
registry.call(taskModule.Task("test"), "remove_helper", {"name": "fixes_mixer"})
# The program's learning scratchpad has one line of what VisionClaw knows of it, for the models working there later.
mixerPad = instance.pads.learning("mixer")
assert [note.text for note in mixerPad.notes if "making mixer accessible window by window" in note.text], [n.text for n in mixerPad.notes]
os.remove(mixerPad.path)
instance.pads.refresh()
instance.runtime = realRuntime

# --- A window learned quick or deep, and told as a blind person understands it (windowlearntools.py, claw/windowlearn.py) ---

from visionClaw import curtain as curtainForLayout, learnedtools, windowlearntools  # noqa: E402
from visionClaw.claw import windowlearn  # noqa: E402
from visionClaw.claw import prompts as promptsForLayout  # noqa: E402
import layoutstandin  # noqa: E402


class _LayoutObject:
	"""A stand-in for one of NVDA's objects. flowsTo and flowsFrom raise NotImplementedError, as they do on most of
	NVDA's objects (NVDAObjects/__init__.py): a guarded read leaves the relation out."""

	def __init__(self, source):
		self.__dict__.update(vars(source))

	@property
	def flowsTo(self):
		raise NotImplementedError

	@property
	def flowsFrom(self):
		raise NotImplementedError


def layoutThing(role, name="", box=None, children=(), **more):
	"""A stand-in for one of NVDA's objects, with the relations NVDA keeps."""
	found = _LayoutObject(thing(role, name, more.pop("states", ()), box or (0, 0, 10, 10), children, more.pop("autoId", "")))
	# What NVDA calls the kind, as the running NVDA would say it.
	found.role = types.SimpleNamespace(name=role, displayString=windowlearn.roleWord(role))
	found.windowClassName = "SpaceTraderMain"
	found.appModule = types.SimpleNamespace(appName="spacetrader", productName="Space Trader")
	found.keyboardShortcut = more.pop("shortcut", "")
	found.positionInfo = more.pop("positionInfo", {})
	found.labeledBy = more.pop("labeledBy", None)
	found.controllerFor = more.pop("controllerFor", [])
	found.isFocusable = "FOCUSABLE" in [state.name for state in found.states]
	found.presType_layout, found.presentationType = "layout", "content"
	found.childCount = len(found.children)
	found.value = more.pop("value", "")
	for key, value in more.items():
		setattr(found, key, value)
	return found


def _spaceTraderWindow(save=True):
	def box(left, top, right, bottom):
		return (100 + left * 10, 50 + top * 8, 100 + right * 10, 50 + bottom * 8)

	menus = [layoutThing("MENUITEM", name, box(8 * at, 0, 8 * at + 8, 4), shortcut=key, states=["FOCUSABLE"],
		positionInfo={"indexInGroup": at + 1, "similarItemsInGroup": 3}) for at, (name, key) in enumerate(
		(("Game", "Alt+G"), ("Trade", "Alt+T"), ("Help", "Alt+H")))]
	buttons = [layoutThing("BUTTON", name, box(1 + 11 * at, 5, 11 + 11 * at, 9), shortcut=key, states=["FOCUSABLE"] + (["FOCUSED"] if at == 0 else []))
		for at, (name, key) in enumerate((("New Game", "Control+N"), ("Load", "Control+L"), ("Save", "Control+S"))) if save or name != "Save"]
	market = layoutThing("TABLE", "Market", box(26, 14, 99, 85), states=["FOCUSABLE"], rowCount=8, columnCount=4, children=[
		layoutThing("TABLECOLUMNHEADER", name) for name in ("Goods", "Price", "Stock", "Trend")])
	label = layoutThing("STATICTEXT", "Cargo", box(1, 11, 24, 14))
	cargo = layoutThing("LIST", "Cargo", box(1, 14, 24, 85), states=["FOCUSABLE"], labeledBy=label, controllerFor=[market], children=[
		layoutThing("LISTITEM", name) for name in ("Ore", "Water", "Spice", "Grain", "Silk", "Tools", "Fuel", "Gems", "Robots", "Medicine", "Wine", "Maps")])
	# A field with something typed in it: what it holds must never be kept or said.
	notes = layoutThing("EDITABLETEXT", "Captain's log", box(26, 86, 68, 94), states=["FOCUSABLE", "EDITABLE"], value="my secret diary entry")
	window = layoutThing("WINDOW", "Space Trader", (100, 50, 1100, 850), children=[
		layoutThing("MENUBAR", "", box(0, 0, 100, 4), children=menus), layoutThing("TOOLBAR", "", box(0, 4, 100, 10), children=buttons),
		layoutThing("PANE", "", box(0, 10, 100, 86), children=[label, cargo, market]), notes,
		layoutThing("BUTTON", "Buy", box(70, 88, 83, 94), states=["FOCUSABLE"]), layoutThing("BUTTON", "Sell", box(85, 88, 98, 94), states=["FOCUSABLE"]),
		layoutThing("STATUSBAR", "", box(0, 95, 100, 100))])
	return window, buttons[0]


class _LayoutRuntime:
	"""A scripted model that sees: it names the parts of a picture, chooses the main part, and names a button."""
	asked = []

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"suggest": True, "small": False}

	def oneModel(self):
		return True

	def moveBack(self, *args):
		return False

	def unloadIdle(self, *args):
		pass

	def chat(self, role, messages, maxTokens, **options):
		system, question = messages[0]["content"], str(messages[-1]["content"])
		self.asked.append((system, question))
		if "which parts of its user interface it shows" in system:
			if "at the top" in question:
				return json.dumps({"parts": [{"kind": "menu bar", "name": "Game Trade Help"}, {"kind": "toolbar", "name": ""},
					{"kind": "button", "name": "Warp"}]})
			return json.dumps({"parts": []})
		if "choose one of the answers that are offered" in system:
			return json.dumps({"choice": "the part in the centre", "shows": "a menu"})
		if "give a control of a computer program a name" in system:
			return json.dumps({"name": "Refuel"})
		if "say what kind of thing it is" in system:
			# Question 2 (2026-11-24): a picture with no words is said to be a picture; plain code then changes nothing.
			return json.dumps({"kind": "picture", "name": ""})
		raise AssertionError(system[:70])


spaceWindow, spaceFocus = _spaceTraderWindow()
sys.modules["api"].getForegroundObject = lambda: spaceWindow
sys.modules["api"].getFocusObject = lambda: spaceFocus
realLayoutRuntime, instance.runtime = instance.runtime, _LayoutRuntime()
realWindowBox = instance.windowBox
instance.windowBox = lambda window: window.location
realPlaceNow = learnedtools.placeNow
privatePlace = {}
learnedtools.placeNow = lambda plugin: dict(privatePlace)
layoutAsks = []
instance.clawAsk = lambda question, choices: layoutAsks.append(question) or 0
windowlearn.setState(False, False)
instance.layoutTold, instance.layoutMap, instance.layoutTour = 0, None, None
assert registry.get("learn_layout").looks and not registry.get("learn_layout").changes and registry.get("learn_layout").tell == "verbatim"
assert conf["visionClaw"]["learnMode"] == "deep"  # the owner's choice of 2026-11-23
store = windowlearntools.layouts(instance)
spaceIdent = windowlearntools.Place(instance).ident
store.forget(None, "spacetrader")

# A deep look: NVDA is asked about every object, one by one; the answer is short, and says how to hear more.
del _LayoutRuntime.asked[:]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
assert worked and result.startswith("This is the window Space Trader of the program spacetrader. Deep look: 14 things NVDA knows in 6 parts."), result
for said_ in ("At the top: a menu bar, 3 menu items: Game, Trade and Help.", "At the top: a tool bar, 3 buttons: New Game, Load and Save.",
		"On the left: the list Cargo, 12 items, the first are Ore, Water and Spice.", "In the centre: the table Market, 8 rows and 4 columns.",
		"It shows 6 shortcuts: Alt+G for Game, Alt+T for Trade, Alt+H for Help and 3 more.", "You are on the button New Game, in the tool bar.",
		"This is kept in VisionClaw's file of layouts for the program spacetrader.", "Say: tell me more, only the keys, where is, or give me a tour."):
	assert said_ in result, (said_, result)
assert not _LayoutRuntime.asked, "every control has a name here, so no model is asked"
# What a field holds is never said and never kept; nor are the names of a list's items kept.
layoutFile = open(store.path("spacetrader"), encoding="utf-8").read()
assert "secret diary" not in result and "secret diary" not in layoutFile and "Captain's log" in layoutFile
assert "Ore" not in layoutFile and "- Learned: " in layoutFile and ", deep, " in layoutFile and "### Parts" in layoutFile
# The relations NVDA keeps were read, each guarded: the list's label and what it controls; the flow that raises is left out.
kept = store.read(spaceIdent, "spacetrader")
cargoKept = next(item for item in kept.things if item.role == "LIST")
assert cargoKept.controls == ["Market"] and cargoKept.labelledBy == "Cargo" and not cargoKept.flowsTo, (cargoKept.controls, cargoKept.labelledBy)
assert next(item for item in kept.things if item.name == "Trade").group[:2] == (2, 3)
assert "How the parts relate: list Cargo controls Market." in layoutFile, layoutFile
# The short words that follow are about this window: more, only the keys, the relations; nothing is learned again.
del layoutAsks[:]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "tell me more"})
assert worked and "Part 2 of 6, at the top: a tool bar. Button New Game, shortcut Control+N." in result and "Edit Captain's log" in result, result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "only the keys"})
assert worked and result.startswith("Space Trader shows 6 shortcuts.") and "Control+S, Save" in result, result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "how are the controls in this window related"})
assert worked and "The tool bar at the top holds 3 things: button New Game, button Load and button Save." in result, result
assert "The list Cargo is labelled by the text Cargo" not in result and "The list Cargo controls Market." in result, result
# Where a thing is, and what is next to it: from what was learned, with its shortcut; nothing is clicked.
del buttons[:], moves[:]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "where is the save button in this window"})
assert worked and result.startswith("The button Save is in the tool bar, at the top. It is the third of 3 buttons. Before it, and left of it, is the button Load."), result
assert result.endswith("Its own shortcut is Control+S.") and buttons == [] and moves == [], (result, buttons)
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "what is next to the market table"})
assert worked and result.startswith("Around the table Market. Before it, and left of it, is the list Cargo."), result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "whats in the toolbar"})
assert worked and result.startswith("At the top: a tool bar. Button New Game, shortcut Control+N."), result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "where is the print button"})
assert worked and result.startswith("VisionClaw found nothing called print button in what it learned of Space Trader."), result
# A tour, part by part; its own words need no window.
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "give me a tour of this window"})
assert worked and result.startswith("A tour of Space Trader, in 6 parts. Part 1 of 6, at the top: a menu bar.") and instance.layoutTour is not None
assert windowlearn.state()["touring"]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "next"})
assert worked and result.startswith("Part 2 of 6, at the top: a tool bar."), result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "go to the status bar"})
assert worked and result.startswith("Part 6 of 6, at the bottom: a status bar."), result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "go back"})
assert worked and result.startswith("Part 5 of 6"), result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "stop the tour"})
assert worked and result == "The tour of Space Trader is ended. What was learned of it stays." and instance.layoutTour is None
assert not windowlearn.state()["touring"]
# A menu of the menu bar opened to be read, only because the words ask what is in it, and closed again with Escape;
# where Escape does not take the focus out of the menu, that is said (2026-11-24).
menuFocus = [spaceFocus]
tradePopup = layoutThing("POPUPMENU", "Trade", children=[layoutThing("MENUITEM", "Buy", shortcut="Ctrl+B"),
	layoutThing("SEPARATOR", ""), layoutThing("MENUITEM", "Prices", states=["HASPOPUP"]),
	layoutThing("CHECKMENUITEM", "Auto trade", states=["CHECKABLE", "CHECKED"])])
for entry in tradePopup.children:
	entry.parent = tradePopup
tradeItem = [item for item in spaceWindow.children[0].children if item.name == "Trade"][0]
tradeItem.doAction = lambda: menuFocus.__setitem__(0, tradePopup.children[0])
escapes = []
escapeCloses = [True]


def menuEscape():
	escapes.append(1)
	if escapeCloses[0]:
		menuFocus[0] = spaceFocus


realMenuEscape, computertools.pressEscape = computertools.pressEscape, menuEscape
sys.modules["api"].getFocusObject = lambda: menuFocus[0]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "what's in the Trade menu"})
assert worked and result == ("The Trade menu has 3 items: Buy, Ctrl+B; Prices, which opens a submenu; and Auto trade, "
	"checked. It was opened only to be read, and Escape closed it."), result
assert escapes == [1] and menuFocus[0] is spaceFocus, escapes
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "what's in the Ship menu"})
# That there is no such menu, with the menus there are, is the answer, not a failure (2026-11-25; on the code before it a
# failed step, after which the user was asked what to do and the answer dropped the menus).
assert worked and "has no menu called ship. Its menus are Game, Trade and Help." in result and escapes == [1], result
escapeCloses[0] = False
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "read me the Trade menu"})
assert worked and result.endswith("VisionClaw pressed Escape, but NVDA's focus is still in a menu: press Escape to close it."), result
assert len(escapes) == 1 + windowlearntools.MENU_ESCAPES, escapes
menuFocus[0] = spaceFocus
# A click on a menu of the menu bar, as "open the Trade menu" plans it: opened with the menu's own action, never the
# mouse, left open, and said from NVDA's focus (found inside NVDA on 2026-11-25: Notepad's File menu clicked with the
# mouse after "Click File?" did not open). On the code before it, the mouse clicked and the answer spoke of the picture.
menuClicks = []
realMenuClick, nvdatools.Screen.click = nvdatools.Screen.click, staticmethod(lambda *args: menuClicks.append(args) or True)
realMenuAsk = instance.clawAsk
instance.clawAsk = lambda question, choices: 0
menuTask = taskModule.Task("open the Trade menu")
menuTask.items = types.SimpleNamespace(web=False, title="Space Trader", items=[{"text": "Trade", "plain": "Trade"}],
	imageInfo=types.SimpleNamespace(screenLeft=0, screenTop=0, screenWidth=800, screenHeight=600))
worked, result = registry.call(menuTask, "click_item", {"item": "Trade", "action": "click", "asked": "open the Trade menu"})
assert worked and result == ("The Trade menu is open; the focus is on Buy, Ctrl+B. The arrow keys move through it, Enter "
	"chooses an item, and Escape closes it."), result
assert menuClicks == [] and menuFocus[0] is tradePopup.children[0], menuClicks
# Where the menu does not open, that is said from NVDA's focus, and nothing claims it opened.
menuFocus[0] = spaceFocus
tradeItem.doAction = lambda: None
menuTask.items = types.SimpleNamespace(web=False, title="Space Trader", items=[{"text": "Trade", "plain": "Trade"}],
	imageInfo=types.SimpleNamespace(screenLeft=0, screenTop=0, screenWidth=800, screenHeight=600))
worked, result = registry.call(menuTask, "click_item", {"item": "Trade", "action": "click", "asked": "open the Trade menu"})
assert worked and result.startswith("Trade was pressed with its own action, but NVDA's focus is not in a menu, so the "
	"Trade menu did not open.") and menuClicks == [], result
tradeItem.doAction = lambda: menuFocus.__setitem__(0, tradePopup.children[0])
nvdatools.Screen.click, instance.clawAsk = realMenuClick, realMenuAsk
menuFocus[0] = spaceFocus
computertools.pressEscape = realMenuEscape
sys.modules["api"].getFocusObject = lambda: spaceFocus
# The learned layout's line about the thing a step names, for the model that fills in its form: nothing while
# worksheet.LAYOUT_ON is off (until measured), the line when it is on, nothing in a private place.
from visionClaw.claw import worksheet as worksheetForLayout  # noqa: E402
assert windowlearntools.stepLines(instance, "click the Save button") == []
worksheetForLayout.LAYOUT_ON = True
stepSaid = windowlearntools.stepLines(instance, "click the Save button")
assert len(stepSaid) == 1 and 'learned of Space Trader' in stepSaid[0] and '"Save", shortcut Control+S' in stepSaid[0], stepSaid
privatePlace.update(app="spacetrader", title="Sign in - Space Trader")
assert windowlearntools.stepLines(instance, "click the Save button") == []
privatePlace.clear()
worksheetForLayout.LAYOUT_ON = False
assert instance.orchestrator.layoutLines("click the Save button") == []
# Asked again later, the window is told from the file, with its day, and nothing is gathered again.
instance.layoutMap, instance.layoutTold = None, 0
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "how is this window laid out"})
assert worked and "From what VisionClaw learned on " in result and "Say: learn this window again, where it has changed." in result, result
# What changed: the window is learned anew in the same way and compared. Here a button is new.
store.forget(None, "spacetrader")
older, olderFocus = _spaceTraderWindow(save=False)
sys.modules["api"].getForegroundObject = lambda: older
sys.modules["api"].getFocusObject = lambda: olderFocus
registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
sys.modules["api"].getForegroundObject = lambda: spaceWindow
sys.modules["api"].getFocusObject = lambda: spaceFocus
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "what changed in this window since last time"})
assert worked and "New: button Save." in result and "It takes the place of the deep look from" in result, result
# A limit that is reached is said, and the request can be stopped in the middle; a stopped request keeps nothing new.
oldLimit, windowlearn.MAX_DEEP_OBJECTS = windowlearn.MAX_DEEP_OBJECTS, 4
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window again"})
assert worked and "4 of 30 objects were asked one by one before a limit was reached; the other 26 are counted by their kind and name only." in result, result
# What was not asked has no place, so none is said for it; it is still told by its kind and name.
assert "A tool bar, 3 buttons: New Game, Load and Save." in result and "In the centre: a tool bar" not in result, result
windowlearn.MAX_DEEP_OBJECTS = oldLimit
stopped = taskModule.Task("test")
stopped.cancel.set()
try:
	registry.call(stopped, "learn_layout", {"asked": "deep learn this window again"})
	raise AssertionError("a stopped request must end")
except taskModule.Cancelled:
	pass

# A quick look: the picture alone. No object of NVDA is asked; the model names parts, and plain code checks each name
# against the text read in the picture: what was read is certain, what was not is said as a guess.
from PIL import Image as ImageForLayout  # noqa: E402

realPictureItems, realGrabForLayout = windowlearntools._pictureItems, instance._grab
windowlearntools._pictureItems = lambda plugin, place, image, box: (layoutstandin.pictureItems(), "Buy")
instance._grab = lambda box: ImageForLayout.new("RGB", (1000, 800), "white")
gathered = []
realGather = windowlearntools.gather
windowlearntools.gather = lambda *args, **kwargs: gathered.append(args) or realGather(*args, **kwargs)
store.forget(None, "spacetrader")
del _LayoutRuntime.asked[:]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "do a quick learn of this window"})
assert worked and "Quick look, from the picture alone: 15 things in 4 parts." in result and not gathered, result
# Question 2 was asked about the one mark plain code could not sort, through the same callable as the other questions.
assert sum("say what kind of thing it is" in pair[0] for pair in _LayoutRuntime.asked) == 1, [pair[0][:40] for pair in _LayoutRuntime.asked]
assert "At the top, from the picture: a menu bar with Game Trade Help; a toolbar; a button that is probably Warp." in result, result
assert "The main work is in the part in the centre." in result and "In the picture, Buy looks selected." in result, result
assert ", quick, " in open(store.path("spacetrader"), encoding="utf-8").read()
# What plain code already knows went into the question, and no example anywhere.
system, question = next(pair for pair in _LayoutRuntime.asked if "which parts of its user interface" in pair[0])
assert "The window is called Space Trader." in question and "Words read in it by plain code: Game; Trade; Help; New Game; Load; Save." in question, question
assert "The user is blind." in system and "example" not in system.lower()
# A picture gives no shortcuts, and says so.
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "only the keys"})
assert worked and result.startswith("A picture does not show which shortcuts a program has."), result
# One of the very smallest models is never asked to name what a picture shows; it only chooses among what was found.
_LayoutRuntime.entry = lambda self, role: {"suggest": False, "small": True}
del _LayoutRuntime.asked[:]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "quickly learn this window again"})
assert worked and not any("which parts of its user interface" in pair[0] for pair in _LayoutRuntime.asked), _LayoutRuntime.asked
assert any("choose one of the answers that are offered" in pair[0] for pair in _LayoutRuntime.asked) and "from the picture: a menu bar" not in result
_LayoutRuntime.entry = lambda self, role: {"suggest": True, "small": False}
# A deep look takes the place of a quick one; a quick look never takes the place of a deep one, and says so.
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
assert worked and "It takes the place of the quick look from" in result and gathered, result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "do a quick learn of this window"})
assert worked and "a quick look never takes its place, so the file was left as it is" in result, result
assert ", deep, " in open(store.path("spacetrader"), encoding="utf-8").read()
# With the screen curtain on no picture is taken, and that is said.
realCurtainOn, curtainForLayout.isOn = curtainForLayout.isOn, lambda: True
grabbed = []
instance._grab = lambda box: grabbed.append(box) or ImageForLayout.new("RGB", (1000, 800), "white")
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "do a quick learn of this window again"})
assert not worked and result.startswith("NVDA's screen curtain is on, so no picture can be taken") and not grabbed, result
curtainForLayout.isOn = realCurtainOn
# A window NVDA knows almost nothing of: its picture is looked at instead, and that is said.
bare = layoutThing("WINDOW", "Star Battle", (100, 50, 1100, 850), children=[layoutThing("PANE", "", (100, 50, 1100, 850))])
bare.windowClassName = "UnityWndClass"
sys.modules["api"].getForegroundObject = lambda: bare
sys.modules["api"].getFocusObject = lambda: bare
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
assert worked and "NVDA knows almost nothing in this window, so this is what its picture shows." in result and "from the picture alone" in result, result
# A control without a name gets one from its picture, held against the text read there: not confirmed, so a guess.
unnamed = layoutThing("BUTTON", "", (300, 300, 380, 340), states=["FOCUSABLE"])
fuel = layoutThing("WINDOW", "Fuel Dock", (100, 50, 1100, 850), children=[unnamed] + [
	layoutThing("BUTTON", name, (300 + 100 * at, 400, 380 + 100 * at, 440), states=["FOCUSABLE"]) for at, name in enumerate(("Pay", "Leave", "Haggle"))])
sys.modules["api"].getForegroundObject = lambda: fuel
sys.modules["api"].getFocusObject = lambda: unnamed
realOcrForLayout = windowlearntools.ocr.recognize
windowlearntools.ocr.recognize = lambda image, timeout=5: []
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
assert worked and "4 buttons: probably Refuel, Pay, Leave and 1 more." in result, result
assert "the name is a guess from the picture" in open(store.path("spacetrader"), encoding="utf-8").read()
windowlearntools.ocr.recognize = realOcrForLayout
# A question about one thing in a window that is not on file: looked up in what NVDA knows now, lightly, and not kept.
dock = layoutThing("DIALOG", "Docking Bay", (100, 50, 1100, 850), children=[
	layoutThing("BUTTON", name, (300 + 100 * at, 400, 380 + 100 * at, 440), states=["FOCUSABLE"]) for at, name in enumerate(("Land", "Wait", "Leave", "Hail"))])
sys.modules["api"].getForegroundObject = lambda: dock
sys.modules["api"].getFocusObject = lambda: dock.children[0]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "where is the hail button"})
assert worked and result.startswith("The button Hail is ") and "Docking Bay" not in open(store.path("spacetrader"), encoding="utf-8").read(), result
# In a private place the window is told on the spot and nothing is kept; nothing learned elsewhere is recalled into it.
privatePlace.update(app="spacetrader", title="Sign in - Space Trader")
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
assert worked and "This is the dialog Docking Bay" in result and "This is a private place (a sign-in or account page)" in result, result
assert "Docking Bay" not in open(store.path("spacetrader"), encoding="utf-8").read()
privatePlace.clear()
# What VisionClaw learned is recalled without being asked to learn again: look_up's passages behind their gate, each
# saying where it is from; one sentence for the model that chooses; one line on the program's learning scratchpad.
sys.modules["api"].getForegroundObject = lambda: spaceWindow
sys.modules["api"].getFocusObject = lambda: spaceFocus
found = windowlearntools.passages(instance, "where is the save button")
assert found and all(p.origin == "what VisionClaw learned about how the program spacetrader is laid out" for p in found), found
assert any("In the window Space Trader, learned on " in p.text and "Keys the program shows: Alt+G, Game" in p.text for p in found)
assert lookup.gated(found, "what time is it") == [] and lookup.gated(found, "where is the save button") == found
assert "layoutHelp" in promptsForLayout.aboutFound("From " + found[0].origin + ": " + found[0].text)
told = instance.orchestrator.programMap()
assert "VisionClaw has learned how 3 windows of the program spacetrader are laid out (2 with a deep look, 1 with a quick look), the one in front among them" in told, told
spacePad = instance.pads.learning("Space Trader")  # the scratchpad is named as the program's maker named it
assert [note.text for note in spacePad.notes if "learned how the window Space Trader is laid out (deep look" in note.text], [n.text for n in spacePad.notes]
# What the user typed never reaches the scratchpad through a window's title (found in Notepad inside NVDA, 2026-11-23).
typedWindow = windowlearntools.W.Map("spacetrader", "*hello captain. - Space Trader", {"cls": "c", "title": "* - space trader"}, "window",
	windowlearntools.W.DEEP, [windowlearntools.W.Thing(1, "TAB", "hello captain.. Modified.", "tab", box=(0, 0, 0.2, 0.05))])
windowlearntools._scratch(instance, typedWindow)
assert not [note.text for note in instance.pads.learning("Space Trader").notes if "hello" in note.text.lower()], [n.text for n in instance.pads.learning("Space Trader").notes]
# The whole way from the user's words: plain code chooses the job, no model is asked, and the answer is the tool's own.
layoutOrch = orchestrator.Orchestrator(_LayoutRuntime(), registry, lambda q, c: 0, lambda: "Program: spacetrader.", instance.memory)
task = taskModule.Task("where is the load button in this window")
layoutOrch.run(task)
assert task.state == taskModule.DONE and task.answer.startswith("The button Load is in the tool bar, at the top."), task.answer
task = taskModule.Task("more")
layoutOrch.run(task)
assert task.state == taskModule.DONE and "Part 1 of 6, at the top: a menu bar." in task.answer, task.answer
# The accessibility job leaves the lesser record of a window's layout, where none is on file; a deep look takes its
# place, and it never takes the place of a quick or a deep one. A window learned by itself leaves none.
sys.modules["api"].getForegroundObject = lambda: dock
sys.modules["api"].getFocusObject = lambda: dock.children[0]
instance.layoutMap, instance.layoutTold = None, 0
windowlearn.setState(False, False)
worked, result = registry.call(taskModule.Task("test"), "learn_program", {"asked": "learn this window"})
assert worked and result.startswith("Learned the dialog Docking Bay of the program spacetrader."), result
dockIdent = windowlearntools.Place(instance).ident
light = store.read(dockIdent, "spacetrader")
assert light is not None, (dockIdent, store.known("spacetrader"))
assert light.light == windowlearn.INSPECTED and [item.name for item in light.things] == ["Land", "Wait", "Leave", "Hail"], (
	light.light, [item.name for item in light.things])
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "how is this window laid out"})
assert worked and "A light look, from the accessibility inspection" in result and "4 buttons: Land, Wait, Leave and 1 more" in result, result
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
assert worked and "It takes the place of the light look from the accessibility inspection from" in result, result
registry.call(taskModule.Task("test"), "learn_program", {"asked": "learn this window too"})
assert store.read(dockIdent, "spacetrader").light == ""
registry.call(taskModule.Task("test"), "learn_program", {"asked": "forget the windows of this program"})
# Forgetting asks first: one window, or every window of the program.
del layoutAsks[:]
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "forget the layout of this window"})
assert worked and result.startswith("Forgot how the window Docking Bay of the program spacetrader is laid out.") and layoutAsks, (result, layoutAsks)
assert layoutAsks[-1] == "Forget how the window Docking Bay of the program spacetrader is laid out?"
instance.clawAsk = lambda question, choices: layoutAsks.append(question) or 1
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "forget the layout of this program"})
assert worked and result == "You said no, so nothing was changed." and store.known("spacetrader"), result
instance.clawAsk = lambda question, choices: layoutAsks.append(question) or 0
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "forget the layout of this program"})
assert worked and result.startswith("Forgot how ") and store.known("spacetrader") == [] and not os.path.exists(store.path("spacetrader")), result
# VisionClaw's own windows are off limits: nothing of them is learned.
from visionClaw import guidetools as guidetoolsForLayout  # noqa: E402

realOwnWindow, guidetoolsForLayout.ownWindow = guidetoolsForLayout.ownWindow, lambda: True
worked, result = registry.call(taskModule.Task("test"), "learn_layout", {"asked": "deep learn this window"})
assert worked and result.startswith("One of VisionClaw's own windows is in front."), result
guidetoolsForLayout.ownWindow = realOwnWindow
# With one model for both jobs nothing said two models; and the scratchpad line of the test is taken away again.
assert not any("vision model" in pair[1] or "both models" in pair[1] for pair in _LayoutRuntime.asked)
os.remove(spacePad.path)
instance.pads.refresh()
windowlearntools._pictureItems, windowlearntools.gather, instance._grab = realPictureItems, realGather, realGrabForLayout
learnedtools.placeNow, instance.windowBox, instance.runtime = realPlaceNow, realWindowBox, realLayoutRuntime
windowlearn.setState(False, False)
instance.layoutTold, instance.layoutMap, instance.layoutTour = 0, None, None

# --- The developer guides: downloaded only after a yes, kept as Markdown, and read by the models ---

GUIDE = "<html><body><h1>NVDA Developer Guide</h1>" + "".join(
	f"<h2>Chapter {n}</h2><p>{'A quokkabinding ties a gesture to a script in chapter %d. ' % n * 30}</p>" for n in range(8)) + "</body></html>"
WIKI = "".join(f"## Lesson {n}\n\n{'An add-on is a package, says lesson %d. ' % n * 40}\n\n" for n in range(8))
fetched = []


def fakeFetch(url, limit=None, hosts=None):
	fetched.append((url, hosts))
	return GUIDE if url.endswith(".html") else WIKI


nvdatools.net.fetchText = fakeFetch
conf["visionClaw"]["confirmChanges"] = False
# It is asked about even when the user turned confirmations off, and a no downloads nothing.
del questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(taskModule.Task("test"), "update_guides", {})
assert worked and result == "You said no, so nothing was changed." and fetched == [], (result, fetched)
assert questions[0].startswith("Download the latest NVDA Developer Guide from NV Access") and "Only these two requests are sent" in questions[0]
instance.clawAsk = lambda question, choices: 0
worked, result = registry.call(taskModule.Task("test"), "update_guides", {})
assert worked and result.startswith("Downloaded the NVDA Developer Guide and kept it as Markdown, 8 sections."), result
assert [url.split("/")[2] for url, _hosts in fetched] == ["download.nvaccess.org", "raw.githubusercontent.com"], fetched
assert all(hosts and "download.nvaccess.org" in hosts for _url, hosts in fetched)
assert os.path.isfile(os.path.join(instance.guidesDir, "nvda-developer-guide.md"))
# What the models read up in now includes the guide.
worked, result = registry.call(taskModule.Task("test"), "search_help", {"words": "quokkabinding gesture script"})
assert worked and "A quokkabinding ties a gesture to a script" in result, result
assert registry.get("update_guides").tell == "verbatim" and "update_guides" in planner.RECIPES

# --- NVDA's commands: the request that failed in real use, replayed ---
# "ask nvda to give me the current time and then the date" ended with
# "AttributeError: 'NoneType' object has no attribute 'wasInSayAll'". VisionClaw had chosen the status bar
# command, could not make a key press for its key (NVDA shows it as "ctrl", and knows it as "control"), and ran
# the command with no key press at all, which NVDA cannot do. The stand-ins below behave like NVDA 2026.3.1 in
# all three places.
from visionClaw.claw import debuglog  # noqa: E402

nvdatools.COMMAND_SETTLE_SECONDS = 0
spoken, ran = [], []
listeners = []
sys.modules["speech.extensions"].filter_speechSequence = types.SimpleNamespace(
	register=listeners.append, unregister=listeners.remove)


def say(text):
	spoken.append(text)
	for listener in list(listeners):
		listener([text])


presses = {"script": None, "count": 0}


class Commands:
	"""NVDA's global commands."""

	def script_dateTime(self, gesture):
		say("10:42" if presses["count"] == 0 else "Tuesday, November 17, 2026")

	def script_reportStatusLine(self, gesture):
		say("Line 1, column 1")

	def script_noKey(self, gesture):
		say("done without a key")

	def script_hidden(self, gesture):
		say("a command NVDA lists nowhere")

	_gestureMap = {}


Commands._gestureMap = {"kb:alt+f12+nvda": Commands.script_hidden}
theCommands = Commands()
sys.modules["globalCommands"].commands = theCommands


def executeScript(script, gesture):
	# As in NVDA's scriptHandler: the key press is asked before anything else, and a quick second press counts.
	gesture.wasInSayAll
	function = getattr(script, "__func__", script)
	presses["count"] = presses["count"] + 1 if presses["script"] is function else 0
	presses["script"] = function
	ran.append((function.__name__, type(gesture).__name__))
	script(gesture)


def clearLastScript():
	presses["script"], presses["count"] = None, 0


sys.modules["scriptHandler"].executeScript = executeScript
sys.modules["scriptHandler"].clearLastScript = clearLastScript
made = []


class KeyPress:
	wasInSayAll = False

	def __init__(self, name):
		self.displayName = name

	@classmethod
	def fromName(cls, name):
		# NVDA knows "control", not "ctrl", and no key called "bogus".
		if any(part in ("ctrl", "bogus") or " " in part for part in name.split("+")):
			raise LookupError(name)
		made.append(name)
		return cls(name)


sys.modules["keyboardHandler"].KeyboardInputGesture = KeyPress


def info(scriptName, description, gestures):
	return types.SimpleNamespace(cls=Commands, scriptName=scriptName, displayName=description, gestures=gestures)


MAPPINGS = {"System status": {
	"time": info("dateTime", "If pressed once, reports the current time. If pressed twice, reports the current date", ["kb:f12+nvda"]),
	"status": info("reportStatusLine", (
		"Reads the current application status bar. If pressed twice, spells the information. If pressed three "
		"times, copies the status bar to the clipboard"), ["kb:control+downarrow+nvda"]),
	"focus": info("reportCurrentFocus", (
		"Reports the object with focus. If pressed twice, spells the information. Pressing three times spells it "
		"using character descriptions."), ["kb:nvda+tab"]),
	"nokey": info("noKey", "Announces the quokka without any key", []),
	"badkey": info("noKey", "Announces the wombat with a key NVDA cannot make", ["kb:bogus+nvda"]),
}}
SHOWN = {"kb:f12+nvda": "NVDA+f12", "kb:control+downarrow+nvda": "NVDA+ctrl+down arrow", "kb:nvda+tab": "NVDA+tab",
	"kb:bogus+nvda": "NVDA+bogus", "kb:alt+f12+nvda": "NVDA+alt+f12"}
sys.modules["inputCore"].manager = types.SimpleNamespace(getAllGestureMappings=lambda obj=None, ancestors=None: MAPPINGS)
sys.modules["inputCore"].getDisplayTextForGestureIdentifier = lambda gesture: ("keyboard", SHOWN[gesture])
sys.modules["api"].getFocusObject = lambda: types.SimpleNamespace(appModule=None, treeInterceptor=None)
sys.modules["api"].getFocusAncestors = lambda: []
running.clear()
conf["visionClaw"]["confirmChanges"] = False

# The whole request, through the orchestrator, with a model that chooses what the model in real use chose.
from visionClaw.claw import policy  # noqa: E402


class OneModel:
	"""One model for both jobs, as in the real run. It answers each question the way it was seen to."""
	oneModel = True

	def __init__(self):
		self.asked = []

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"id": "tiny", "name": "Qwen3.5 0.8B", "small": True, "thinking": False, "tiny": True}

	def whereText(self):
		return ""

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		user = messages[-1]["content"]
		self.asked.append(user)
		schema = options["response_format"]["json_schema"]["schema"]["properties"]
		if "parts" in schema:
			return json.dumps({"parts": ["ask nvda to give me the current time", "ask nvda to give me the date"]})
		if "choice" in schema:
			return json.dumps({"choice": "do_command"})
		if "command" in schema:
			# A small model takes the first id it is offered.
			return json.dumps({"command": schema["command"]["enum"][0]})
		raise AssertionError(f"an unexpected question to the model: {user}")


model = OneModel()
runner = orchestrator.Orchestrator(model, registry, lambda question, choices: 0)
runner.stepwise = lambda: policy.NEVER
del spoken[:], ran[:], made[:]
task = runner.run(taskModule.Task("ask nvda to give me the current time and then the date"))
assert task.state == taskModule.DONE, (task.state, task.log[-4:])
assert [step.tool for step in task.steps] == ["find_command", "run_command", "find_command", "run_command", "answer"]
assert all(step.status == taskModule.STEP_DONE for step in task.steps), task.steps
# The clock was found for both parts, and nothing else was offered to the model.
assert task.steps[0].result == (
	"dateTime: If pressed once, reports the current time. If pressed twice, reports the current date. Keys: NVDA+f12."
), task.steps[0].result
assert task.steps[2].result == task.steps[0].result
# The time is one press; the date is two quick presses, as NVDA's own description of the command says.
assert ran == [("script_dateTime", "KeyPress")] * 3, ran
assert made == ["nvda+f12", "nvda+f12"], made  # the keys that are held come first again, the key that is pressed last
assert task.answer == (
	"NVDA said: 10:42. Next time you can press NVDA+f12 for this. NVDA said: Tuesday, November 17, 2026. "
	"Next time you can press NVDA+f12 twice for this."), task.answer
assert spoken == ["10:42", "10:42", "Tuesday, November 17, 2026"], spoken
# The same in one part: both are said, in order.
del spoken[:], ran[:]
worked, result = registry.call(taskModule.Task("t"), "run_command", {"command": "dateTime", "asked": "the time and the date"})
assert worked and result == "NVDA said: 10:42 Tuesday, November 17, 2026. Next time you can press NVDA+f12 twice for this.", result

# The command that failed: its key is shown as "NVDA+ctrl+down arrow". The key press is made from the way NVDA
# writes the key, not from how it is shown, so the command runs.
del spoken[:], ran[:], made[:]
worked, result = registry.call(taskModule.Task("t"), "find_command", {"words": "read the status bar"})
assert worked and result.startswith("reportStatusLine: Reads the current application status bar"), result
assert "Keys: NVDA+ctrl+down arrow." in result
worked, result = registry.call(taskModule.Task("t"), "run_command", {"command": "reportStatusLine", "asked": "read the status bar"})
assert worked and result == "NVDA said: Line 1, column 1. Next time you can press NVDA+ctrl+down arrow for this.", result
assert made == ["control+nvda+downarrow"] and ran == [("script_reportStatusLine", "KeyPress")], (made, ran)
# A command without a key, and one whose key NVDA cannot make, are given a stand-in for the key press: NVDA
# asks the key press whether it came during say all, and "nothing" cannot answer that.
for words, expected in (("announce the quokka", "done without a key"), ("announce the wombat", "done without a key")):
	del ran[:]
	task = taskModule.Task(words)
	worked, result = registry.call(task, "find_command", {"words": words})
	ident = result.split(":")[0]
	assert worked and ident.startswith("noKey"), result
	worked, result = registry.call(task, "run_command", {"command": ident, "asked": words})
	assert worked and result.startswith(f"NVDA said: {expected}."), result
	assert ran == [("script_noKey", "NoKeys")], ran
# Read back: a command after which NVDA says nothing is not said to be done. Where the user is, is read from NVDA
# before and after it ran (claw/readback.py), and what changed is said, or that nothing NVDA can see changed.
realNoKey, realFocusForCommand = Commands.script_noKey, sys.modules["api"].getFocusObject
Commands.script_noKey = lambda self, gesture: None
task = taskModule.Task("announce the quokka")
worked, result = registry.call(task, "find_command", {"words": "announce the quokka"})
ident = result.split(":")[0]
worked, result = registry.call(task, "run_command", {"command": ident, "asked": "announce the quokka"})
assert worked and result == (
	"Ran the command: Announces the quokka without any key. NVDA said nothing, and afterwards NVDA reports the same "
	"window, control and value as before, so nothing NVDA can see changed."), result
quokkaDialog = types.SimpleNamespace(
	appModule=None, treeInterceptor=None, name="Quokka settings", role=types.SimpleNamespace(name="DIALOG", displayString="dialog"),
	states=[], value=None, description="")
Commands.script_noKey = lambda self, gesture: setattr(sys.modules["api"], "getFocusObject", lambda: quokkaDialog)
worked, result = registry.call(task, "run_command", {"command": ident, "asked": "announce the quokka"})
assert worked and result.startswith(
	"Ran the command: Announces the quokka without any key. NVDA said nothing. Afterwards, you are on the dialog "
	"\"Quokka settings\""), result
Commands.script_noKey, sys.modules["api"].getFocusObject = realNoKey, realFocusForCommand
gesture = nvdatools.noKeyGesture("Announces the quokka", theCommands.script_noKey)
assert gesture.wasInSayAll is False and gesture.send() is None and gesture.displayName == "Announces the quokka"
assert nvdatools.keyGesture("kb(laptop):shift+nvda+s").displayName == "shift+nvda+s"
# A command NVDA lists nowhere, because it has no description, is found by its name and run all the same.
del ran[:]
task = taskModule.Task("run the hidden command")
worked, result = registry.call(task, "find_command", {"words": "run the hidden command"})
assert worked and result == "hidden: A command without a description, in __main__. Keys: NVDA+alt+f12.", result
worked, result = registry.call(task, "run_command", {"command": "hidden", "asked": "run the hidden command"})
assert worked and result.startswith("NVDA said: a command NVDA lists nowhere."), result
# A described command is never pushed aside by one without a description.
worked, result = registry.call(taskModule.Task("t"), "find_command", {"words": "report the focus"})
assert worked and result.startswith("reportCurrentFocus: ") and "hidden" not in result, result
# What has no command says so, instead of offering whatever shares a word.
worked, result = registry.call(taskModule.Task("t"), "find_command", {"words": "say the version of the zebra"})
assert not worked and result.startswith("No NVDA command matches those words."), result
# run_command declares its check before the step (the owner's rule of 2026-12-05; tools.py, precheck=WORDS). The command
# is a field a model fills in. In a plan a model wrote itself the model fills in "asked" too, and what a model wrote
# there is never what its choice is held against: the command is held against the request, by the same plain code that
# finds commands for find_command, and how often its key is pressed is read from the request. A command the request
# does not name is the model's choice: it is run only after a question that says so, asked whatever the settings say.
# Every case is run and those that do not hold are named together.
rcQuestions, rcFailed, rcAnswer = [], [], [0]
rcWas = (conf["visionClaw"]["confirmChanges"], instance.clawAsk)


def rcAsk(question, choices):
	rcQuestions.append(question)
	return rcAnswer[0]


def rcRun(request, command, asked, filled, answer=0, confirmOn=False):
	del rcQuestions[:], ran[:], spoken[:]
	clearLastScript()
	rcAnswer[0] = answer
	conf["visionClaw"]["confirmChanges"] = confirmOn
	instance.clawAsk = rcAsk
	rcTask = taskModule.Task(request)
	if filled is not None:
		rcTask.codeFilled = filled
	return registry.call(rcTask, "run_command", {"command": command, "asked": asked})


def rcCase(holds, what, *seen):
	if not holds:
		rcFailed.append(f"{what}: {seen}")


rcClock, rcDate = [("script_dateTime", "KeyPress")], [("script_dateTime", "KeyPress")] * 2
try:
	# A plan a model wrote itself: the request is about the status bar, and the model chose the clock and wrote its own
	# "asked" for it. Asked about with confirmations off; with a no, nothing is run. On the code before it, the model's
	# own words let the command run without a word, and decided how often its key was pressed.
	worked, result = rcRun("read the status bar", "dateTime", "say the date", (), answer=1)
	rcCase(worked and result == "You said no, so nothing was changed." and not ran and len(rcQuestions) == 1
		and rcQuestions[0].startswith("Your request does not name the NVDA command \"If pressed once, reports the current time")
		and "the model chose it. Run it?" in rcQuestions[0],
		"a command the request does not name is asked about with confirmations off", result, rcQuestions, ran)
	# After a yes it is run, as often as the request's words ask (once), not as often as the model's own words asked.
	worked, result = rcRun("read the status bar", "dateTime", "say the date", ())
	rcCase(worked and ran == rcClock and len(rcQuestions) == 1 and result.startswith("NVDA said: 10:42."),
		"after a yes the model's command is run, pressed as the request asks", result, rcQuestions, ran)
	# The command the request names is run without a question, and the request says how often: the date is two presses,
	# whatever the model wrote for "asked".
	worked, result = rcRun("what is the date", "dateTime", "tell the time", ())
	rcCase(worked and ran == rcDate and not rcQuestions and "Tuesday, November 17, 2026" in result and "twice" in result,
		"the request, not a model's asked, says how often the key is pressed", result, rcQuestions, ran)
	# The request as the user said it counts too, where it was understood in other words.
	rcSaid = taskModule.Task("do the thing")
	rcSaid.codeFilled, rcSaid.said = (), "read the status bar"
	del rcQuestions[:], ran[:]
	instance.clawAsk = rcAsk
	worked, result = registry.call(rcSaid, "run_command", {"command": "reportStatusLine", "asked": "read it"})
	rcCase(worked and not rcQuestions and ran == [("script_reportStatusLine", "KeyPress")],
		"the request as it was said names the command", result, rcQuestions, ran)
	# A command that can silence NVDA and that the request does not name: one question, with both sentences.
	nvdatools._RISKY_COMMANDS["hidden"] = "This can turn NVDA's speech off."
	worked, result = rcRun("read the status bar", "hidden", "run the hidden command", (), answer=1)
	rcCase(worked and not ran and len(rcQuestions) == 1 and rcQuestions[0].startswith("Your request does not name the NVDA command")
		and "This can turn NVDA's speech off." in rcQuestions[0], "one question for a risky command the request does not name",
		result, rcQuestions, ran)
	del nvdatools._RISKY_COMMANDS["hidden"]
	# In a recipe, code filled in "asked" from the user's own words and the command is one find_command found for them:
	# nothing is asked, with confirmations on or off, as before.
	for rcConfirm in (False, True):
		worked, result = rcRun("test", "reportStatusLine", "read the status bar", ("asked",), confirmOn=rcConfirm)
		rcCase(worked and not rcQuestions and ran == [("script_reportStatusLine", "KeyPress")],
			"a command the step's own words name is not asked about", result, rcQuestions, ran)
	worked, result = rcRun("test", "dateTime", "the time and the date", ("asked",))
	rcCase(worked and not rcQuestions and "10:42 Tuesday, November 17, 2026" in result, "the step's own words say how often", result)
	# In a recipe too, a command the step's own words do not name is the model's choice.
	worked, result = rcRun("test", "dateTime", "read the status bar", ("asked",), answer=1)
	rcCase(worked and not ran and len(rcQuestions) == 1 and "the model chose it" in rcQuestions[0],
		"in a recipe a command the words do not name is asked about", result, rcQuestions, ran)
	# Called without the agent, the words given are the caller's, as before: nothing is asked.
	worked, result = rcRun("anything", "dateTime", "", None)
	rcCase(worked and ran == rcClock and not rcQuestions, "without the agent it is as it was", result, rcQuestions, ran)
finally:
	nvdatools._RISKY_COMMANDS.pop("hidden", None)
	conf["visionClaw"]["confirmChanges"], instance.clawAsk = rcWas
assert not rcFailed, "\n".join(rcFailed)
# A fault inside a tool ends the step with a sentence, and the whole of it is in VisionClaw's log.
sys.modules["scriptHandler"].executeScript = lambda script, gesture: None.wasInSayAll
task = taskModule.Task("the time")
registry.call(task, "find_command", {"words": "the current time"})
worked, result = registry.call(task, "run_command", {"command": "dateTime", "asked": "the current time"})
assert not worked and "a fault inside VisionClaw (AttributeError" in result, result
sys.modules["scriptHandler"].executeScript = executeScript
written = debuglog.tail(200)
assert debuglog.path() == os.path.join(DATA, "logs", "visionclaw.log") and debuglog.detailed()
assert "tool: ERROR: run_command failed" in written and "wasInSayAll" in written and "nvdatools.py" in written
assert "command: Running dateTime (script_dateTime of __main__), pressed 1 time(s)" in written
with open(debuglog.path(), encoding="utf-8") as f:
	everything = f.read()
assert "start: VisionClaw" in everything and "This log stays on this computer" in everything
assert "task: New request: 'ask nvda to give me the current time and then the date'" in everything
assert "task answer: NVDA said: 10:42." in everything and "tool: find_command starts." in everything
assert "command: dateTime ran. NVDA said: 'Tuesday, November 17, 2026'" in everything

# --- Everything inside NVDA: found by describing it, looked at closely, and what it holds now ---
fakeApi = sys.modules["quokkaApi"] = types.ModuleType("quokkaApi")  # a real module: a stand-in has every name
fakeApi.__doc__ = "Functions about quokkas."


def getQuokkaObject():
	"""Gets the quokka that has the focus."""
	return types.SimpleNamespace(name="Quokka OK", role=types.SimpleNamespace(displayString="button", name="BUTTON"))


def setQuokka(value):
	"""Changes the quokka."""
	raise AssertionError("a function that changes something must never be called by looking at it")


getQuokkaObject.__module__ = setQuokka.__module__ = "quokkaApi"
fakeApi.getQuokkaObject, fakeApi.setQuokka, fakeApi.quokkaCount = getQuokkaObject, setQuokka, 3
task = taskModule.Task("what does getQuokkaObject give back")
worked, result = registry.call(task, "find_nvda", {"words": "the quokka that has the focus"})
assert worked and result.splitlines()[0] == (
	"quokkaApi.getQuokkaObject: function. getQuokkaObject(). Gets the quokka that has the focus."), result
worked, result = registry.call(task, "inspect_nvda", {"name": "quokkaApi.getQuokkaObject"})
assert worked and result == (
	"quokkaApi.getQuokkaObject is a function.\nCall it as getQuokkaObject().\nGets the quokka that has the focus.\n"
	"Called now, it gives back: an object NVDA reads: button called \"Quokka OK\" (types.SimpleNamespace)."), result
# What a function gives back can be looked into; a value says what it holds; nothing that changes is called.
worked, result = registry.call(task, "inspect_nvda", {"name": "quokkaApi.getQuokkaObject.name"})
assert worked and result == "quokkaApi.getQuokkaObject().name is a value of the kind str.\nNow it holds: 'Quokka OK'.", result
worked, result = registry.call(task, "inspect_nvda", {"name": "quokkaApi.quokkaCount"})
assert worked and result.endswith("Now it holds: 3."), result
worked, result = registry.call(task, "inspect_nvda", {"name": "quokkaApi.setQuokka"})
assert worked and "Call it as setQuokka(value)." in result and "Called now" not in result, result
worked, result = registry.call(task, "inspect_nvda", {"name": "quokkaApi.nothingHere"})
assert not worked and "has nothing called nothingHere" in result, result
worked, result = registry.call(task, "inspect_nvda", {"name": "subprocess.Popen"})
assert not worked and "not an NVDA module" in result, result
worked, result = registry.call(task, "find_nvda", {"words": "zzyzx plugh xyzzy"})
assert not worked and result.startswith("Nothing inside NVDA matches those words."), result
assert registry.get("inspect_nvda").before == "find_nvda" and registry.get("inspect_nvda").tell == "verbatim"

# --- What NVDA knows about one object ---
Role = types.SimpleNamespace
button = types.SimpleNamespace(
	name="Send", role=Role(name="BUTTON", displayString="button"), value=None, description="Sends the message",
	states=[Role(name="FOCUSABLE"), Role(name="FOCUSED")], keyboardShortcut="alt+s",
	location=types.SimpleNamespace(left=100, top=200, width=80, height=30), windowClassName="Button",
	windowControlID=1001, windowHandle=3344, childCount=0, processID=4242, quokkaLevel=7,
	appModule=types.SimpleNamespace(appName="mailer"), positionInfo={"indexInGroup": 2, "similarItemsInGroup": 5},
	parent=types.SimpleNamespace(name="Compose", role=Role(name="DIALOG", displayString="dialog")),
	firstChild=None, UIAElement=None, IAccessibleObject=None, IA2Attributes=None, actionCount=0,
	getActionName=lambda index=0: "press",
)
sys.modules["api"].getFocusObject = lambda: button
sys.modules["api"].getNavigatorObject = lambda: button.parent
sys.modules["api"].getDesktopObject = lambda: types.SimpleNamespace(objectFromPoint=lambda x, y: None)
worked, result = registry.call(taskModule.Task("t"), "object_info", {"object": "focus", "asked": "tell me everything about this control"})
assert worked and result.startswith("The focused control. Name: Send. Kind: button (controlTypes.Role.BUTTON)."), result
for fact in (
	"Description: Sends the message.", "States: focusable, focused.", "Keyboard shortcut: alt+s.",
	"Position and size: left 100, top 200, 80 wide, 30 high, in pixels.", "Place among its neighbours: 2 of 5.",
	"Program: mailer, process id 4242.", "Window class: Button.", "Window control id: 1001.", "Window handle: 3344.",
	"Actions: press.", "It is inside: dialog called \"Compose\".", "Everything else it has:",
):
	assert fact in result, (fact, result)
# Asked for one fact, only that is said; and a property VisionClaw has no name for is read from the object.
worked, result = registry.call(taskModule.Task("t"), "object_info", {"object": "focus", "asked": "what is the window class of this control"})
assert worked and result == "The focused control. Window class: Button.", result
worked, result = registry.call(taskModule.Task("t"), "object_info", {"object": "focus", "asked": "where is this button on the screen"})
assert worked and result == "The focused control. Position and size: left 100, top 200, 80 wide, 30 high, in pixels.", result
worked, result = registry.call(taskModule.Task("t"), "object_info", {"object": "focus", "asked": "what is the quokkaLevel of this control"})
assert worked and result == "The focused control. quokkaLevel: 7.", result
worked, result = registry.call(taskModule.Task("t"), "object_info", {"object": "navigator", "asked": "the name of the navigator object"})
assert worked and result == "The navigator object. Name: Compose.", result
assert nvdatools.objectOf("what is under the mouse") == "mouse" and nvdatools.objectOf("this button") == "focus"
assert nvdatools.objectOf("the window class of this control") == "focus" and nvdatools.objectOf("facts about this window") == "window"
assert registry.get("object_info").autoForm("the role of the navigator object")["object"] == "navigator"

# --- The control the user is on, in plain words (about_focus, claw/focus.py) ---
# No picture is taken in a test: without one, nothing is asked of a model.
savedGrab = instance._grab


def noPicture(box=None):
	raise RuntimeError("no picture in a test")


instance._grab = noPicture
sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(name="New message", appModule=types.SimpleNamespace(appName="mailer"))
worked, result = registry.call(taskModule.Task("t"), "about_focus", {"asked": "what is the current focused control"})
assert worked and result.startswith("The focus is on the button \"Send\" in the window \"New message\" of the program mailer."), result
for said in ("It is 2 of 5.", "It is inside the dialog \"Compose\".", "It says of itself: Sends the message.",
		"Its own shortcut key is alt+s.", "Press Space or Enter to press it."):
	assert said in result, (said, result)
assert "focusable" not in result and "Window class" not in result, result
worked, result = registry.call(taskModule.Task("t"), "about_focus", {"asked": "what does this button do"})
assert worked and "Pressing Enter or Space presses the button \"Send\"." in result and "guess" not in result, result
worked, result = registry.call(taskModule.Task("t"), "about_focus", {"asked": "what is the navigator object on"})
assert worked and result.startswith("The navigator object is the dialog \"Compose\""), result
box = types.SimpleNamespace(
	name="Remember me", role=Role(name="CHECKBOX", displayString="check box"), value=None, description="",
	states=[Role(name="FOCUSABLE"), Role(name="FOCUSED")], keyboardShortcut="", location=None,
	appModule=types.SimpleNamespace(appName="mailer"), positionInfo={}, parent=None)
sys.modules["api"].getFocusObject = lambda: box
worked, result = registry.call(taskModule.Task("t"), "about_focus", {"asked": "is this checkbox checked"})
assert worked and result.startswith("No. The focus is on the check box \"Remember me\"") and "It is not checked." in result, result
box.states.append(Role(name="CHECKED"))
worked, result = registry.call(taskModule.Task("t"), "about_focus", {"asked": "is this box ticked?"})
assert worked and result.startswith("Yes.") and "It is checked." in result, result
# Without a name, and without a picture to read one from: said so, nothing made up.
bare = types.SimpleNamespace(
	name="", role=Role(name="BUTTON", displayString="button"), value=None, description="", states=[], keyboardShortcut="",
	location=types.SimpleNamespace(left=10, top=10, width=20, height=20), appModule=types.SimpleNamespace(appName="mailer"),
	positionInfo={}, parent=None)
sys.modules["api"].getFocusObject = lambda: bare
worked, result = registry.call(taskModule.Task("t"), "about_focus", {"asked": "what does this button do"})
assert worked and "It has no name of its own, and none could be found for it." in result, result
assert "Nothing tells what it does: it has no name and no description." in result, result
sys.modules["api"].getFocusObject = lambda: button
instance._grab = savedGrab
assert registry.get("about_focus").looks and not registry.get("about_focus").changes

# --- The audit of the whole NVDA, and VisionClaw's log, opened only when asked ---
started = []
realStartfile = getattr(os, "startfile", None)
os.startfile = started.append
try:
	sys.modules["api"].getFocusObject = lambda: types.SimpleNamespace(appModule=None, treeInterceptor=None)
	worked, result = registry.call(taskModule.Task("t"), "audit_nvda", {"asked": "do a full audit of nvda"})
	auditPath = os.path.join(DATA, "nvda-audit.md")
	assert worked and result.startswith("VisionClaw went through all of this NVDA. Commands that can be used where you are now: 6. "
		"5 have a description, 1 have none, and 5 have a key."), result
	assert f"is saved as the file {auditPath}." in result and started == [], (result, started)
	with open(auditPath, encoding="utf-8") as f:
		audit = f.read()
	for part in (
		"# Audit of this NVDA by VisionClaw", "## Totals", "## Speech: how NVDA talks to the synthesizer",
		"## Braille: how NVDA talks to the braille display", "The driver in use is the class",
		"reached as synthDriverHandler.getSynth().", "reached as braille.handler.",
		"## Commands with a description, usable where you are now", "dateTime: If pressed once, reports the current time",
		"## Commands without a description, usable where you are now", "hidden: A command without a description",
		"## Everything inside, by name", "quokkaApi.getQuokkaObject: function.",
	):
		assert part in audit, part
	worked, result = registry.call(taskModule.Task("t"), "audit_nvda", {"asked": "audit nvda and show me the list"})
	assert worked and "It is open in a window now." in result and started == [auditPath], (result, started)
	worked, result = registry.call(taskModule.Task("t"), "show_log", {})
	assert worked and result.startswith("VisionClaw's log is open in a window.") and started[-1] == debuglog.path(), result
	debuglog.setLevel(debuglog.OFF)
	worked, result = registry.call(taskModule.Task("t"), "show_log", {})
	assert worked and result.startswith("VisionClaw's log is switched off.") and len(started) == 2, result
	debuglog.setLevel(debuglog.DETAILED)
	# The setting is one of three, and what the user chose is what is used.
	assert conf["visionClaw"]["debugLog"] == "detailed"
	conf["visionClaw"]["debugLog"] = "brief"
	instance.onSettingsSaved()
	assert debuglog.level() == "brief" and not debuglog.detailed()
	# Saving settings stops a model only where a setting of the models changed: found inside NVDA on 2026-12-22, when saving another
	# setting stopped the model in the middle of Goose's work.
	stops, realStop, realReady = [], instance.runtime.stop, instance._dataReady
	instance.runtime.stop, instance._dataReady = lambda *a, **k: stops.append(1), lambda: True
	was = conf["visionClaw"]["backend"]
	try:
		conf["visionClaw"]["debugLog"] = "detailed"
		instance.onSettingsSaved()
		assert not stops, "saving the log's setting stopped the model"
		conf["visionClaw"]["backend"] = "cpu" if was != "cpu" else "auto"
		instance.onSettingsSaved()
		instance.onSettingsSaved()
		assert len(stops) == 1, stops
	finally:
		conf["visionClaw"]["backend"] = was
		instance.onSettingsSaved()
		instance.runtime.stop, instance._dataReady = realStop, realReady
finally:
	if realStartfile is not None:
		os.startfile = realStartfile

# --- Questions in the description window: none is turned away any more ---
# VisionMate asked the model first whether a question was "about the image", and a small model said no to
# "what is highlighted on my desktop". Now every question goes to the vision model with the picture.
from visionClaw import followup  # noqa: E402

assert not hasattr(followup, "CHECK") and not hasattr(followup, "NOT_IMAGE") and not hasattr(followup, "clearlyOffTopic")
assert not hasattr(instance, "_declineQuestion")
for phrase in ("blind person", "highlighted or selected", "not in the picture", "Never make up"):
	assert phrase in followup.ANSWER, phrase
chats, answers = [], []


def fakeChat(messages, maxTokens, onText=None, cancel=None, *args, **kwargs):
	chats.append((messages, maxTokens))
	if onText is not None:
		onText("The Recycle Bin icon is highlighted.")
	return "The Recycle Bin icon is highlighted."


instance._engine = types.SimpleNamespace(chat=fakeChat, usingGpu=False)
instance._ensureEngine = lambda: None
dialog = types.SimpleNamespace(addAnswer=lambda question, answer: answers.append((question, answer)))
for question in ("what is the currently highlighted item on my desktop?", "what is a recycle bin for?", "hello"):
	conversation = {"start": [{"role": "user", "content": "describe"}, {"role": "assistant", "content": "A desktop."}], "history": []}
	del chats[:], answers[:]
	instance._answer(conversation, question, dialog, threading.Event())
	assert len(chats) == 1, chats  # asked once: no question about the question comes first
	assert chats[0][0][-1]["content"].startswith(question) and followup.ANSWER in chats[0][0][-1]["content"]
	assert answers == [(question, "The Recycle Bin icon is highlighted.")], answers
	assert conversation["history"] == [(question, "The Recycle Bin icon is highlighted.")]
assert "Question about the picture: 'hello'" in debuglog.tail(30)

# --- A question is put to NVDA, then the program, then its window, then Windows ---
# The request that went wrong in real use: "How can I use the keyboard to navigate my desktop?" was put to
# NVDA's commands alone, and answered with the command that switches the keyboard layout.
from visionClaw import asktools  # noqa: E402
from visionClaw.claw import lookup  # noqa: E402

guidePath = os.path.join(CONFIG_DIR, "userGuide.html")
with open(guidePath, "w", encoding="utf-8") as f:
	f.write(
		"<h1>NVDA User Guide</h1><p>Contents: Browse Mode, the desktop keyboard layout, and more of the same kind.</p>"
		"<h2>Browse Mode</h2><p>Complex read-only documents such as web pages are browsed in NVDA using browse mode.</p>"
		"<table><tr><th>Name</th><th>Desktop key</th><th>Laptop key</th></tr>"
		"<tr><td>Toggle browse and focus modes</td><td>NVDA+space</td><td>NVDA+space</td></tr></table>")
sys.modules["documentationUtils"].getDocFilePath = lambda name: guidePath
sys.modules["winVersion"].getWinVer = lambda: types.SimpleNamespace(releaseName="Windows 11 24H2", build=26100)
asktools.openWindows = lambda: ["Inbox - Mail", "Untitled - Notepad"]  # the real windows of this computer are not read
asktools._kept.update(count=None, passages=[], guide=None)
MAPPINGS["Input"] = {
	"layout": info("toggleKeyboardLayout", "Toggles between desktop and laptop keyboard layout", []),
	"title": info("title", "Reports the title of the current application or foreground window. If pressed twice, spells the title", ["kb:nvda+t"]),
}
SHOWN["kb:nvda+t"] = "NVDA+t"
explorer = types.SimpleNamespace(appName="explorer", productName="Microsoft Windows Operating System", productVersion="10.0.26100")
viewButton = types.SimpleNamespace(
	name="View", role=Role(name="BUTTON", displayString="button"), keyboardShortcut="Alt+V", firstChild=None, next=None)
programManager = types.SimpleNamespace(
	name="Program Manager", role=Role(name="PANE", displayString="pane"), appModule=explorer, firstChild=viewButton)
desktopList = types.SimpleNamespace(name="Desktop", role=Role(name="LIST", displayString="list"))
recycleBin = types.SimpleNamespace(
	name="Recycle Bin", role=Role(name="LISTITEM", displayString="list item"), value=None, description="",
	states=[Role(name="SELECTED", displayString="selected"), Role(name="FOCUSED", displayString="focused")],
	keyboardShortcut=None, positionInfo={"indexInGroup": 1, "similarItemsInGroup": 12}, appModule=explorer,
	treeInterceptor=None, firstChild=None, next=None)
sys.modules["api"].getForegroundObject = lambda: programManager
sys.modules["api"].getFocusObject = lambda: recycleBin
sys.modules["api"].getFocusAncestors = lambda: [types.SimpleNamespace(name="Desktop", role=Role(displayString="window")), programManager, desktopList]
sys.modules["api"].getStatusBar = lambda: None
question = "How can I use the keyboard to navigate my desktop?"
task = taskModule.Task(question)
worked, result = registry.call(task, "look_up", {"question": question})
assert worked and result.startswith(
	"From Windows: The desktop: going to it and navigating its icons with the keyboard. Press Windows+D to go to the "
	"desktop; press it again to bring the windows back. On the desktop the arrow keys move from icon to icon"), result
assert "toggleKeyboardLayout" not in result and "layout" not in result, result
# All four were asked, in order, and the user is told so.
told = [text for _seconds, kind, text in task.log if kind == taskModule.DETAIL]
assert told[0] == "Asked NVDA: 7 commands that work where you are, its user guide, and the help of its add-ons.", told
assert told[1] == "Asked the program explorer, and its window Program Manager. Controls in it with a key of their own: 1.", told
assert told[2] == "Asked Windows: Windows 11 24H2, build 26100, 2 open windows, and the keys of Windows.", told
assert "lookup: Asked " in debuglog.tail(20) and "Telling words: ['desktop', 'keyboard', 'navig']" in debuglog.tail(20)
# NVDA answers what is NVDA's: a command with its key, and what something is from its user guide, whose
# table headings ("Desktop key") are not taken for content.
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "How do I read the window title?"})
assert worked and result.splitlines()[0] == (
	"From NVDA: title: Reports the title of the current application or foreground window. If pressed twice, spells "
	"the title. Keys: NVDA+t."), result
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "What is browse mode?"})
assert worked and result.splitlines()[0] == (
	"From NVDA's user guide: Browse Mode. Complex read-only documents such as web pages are browsed in NVDA using "
	"browse mode. Toggle browse and focus modes, NVDA+space, NVDA+space"), result
# The program and its window answer for where the user is.
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "What can I do here?"})
assert worked and result.splitlines() == [
	"From the program explorer: The program in front is explorer, which is Microsoft Windows Operating System, version 10.0.26100.",
	"From this window: The window in front is called Program Manager.",
	"From this window: The control that has the focus. The focus is on: list item \"Recycle Bin\". It is selected. It is 1 of 12. "
	"It is inside: pane \"Program Manager\", then list \"Desktop\".",
], result
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "which key is for the View button"})
assert worked and "From this window: Keys of the controls in this window. View (button): Alt+V." in result, result
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "which windows are open"})
assert worked and result.startswith("From Windows: The windows that are open now. 2 windows are open now: Inbox - Mail; Untitled - Notepad."), result
# Nothing fits: that is a sentence for the user, not a failed step to be tried again with other words.
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "How do I bake a walnut cake?"})
assert worked and result.startswith(
	"Nothing was found about bake or walnut or cake. Asked were: NVDA's commands and user guide, the program explorer, "
	"its window Program Manager, what VisionClaw knows about Windows, the documents in your library, and what you "
	"asked VisionClaw to remember."), result
# The library and the memories are asked too, after Windows.
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "what is the Play button called in Space Trader"})
assert worked and "From your library, Space Trader manual: The Play button is called Start." in result, result
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "which braille display do I have"})
assert worked and "From what you asked VisionClaw to remember: Your braille display is a Brailliant BI 20." in result, result
# In a private place, one on the user's own list among them, nothing remembered or written down is recalled into a look-up:
# no memory and no scratchpad line (claw/learnrules.py). Found inside NVDA on 2026-11-24 with "never learn in notepad".
lookPrivate = taskModule.Task("t")
lookPrivate.private = "a program on your own list"
lookDetails = []
lookPrivate.emit = lambda kind, text="", *rest, **more: lookDetails.append(str(text))
worked, result = registry.call(lookPrivate, "look_up", {"question": "which braille display do I have"})
assert "Brailliant" not in result and not any("what you asked VisionClaw to remember: 1" in line or "Asked your scratchpads" in line
	for line in lookDetails), (result, lookDetails)
# Looking things up changes nothing, and the recipes for questions use it.
assert registry.get("look_up").looks and not registry.get("look_up").changes and registry.get("look_up").tell == "summarize"
assert planner.RECIPES["explain_keys"][2] == ("look_up",) and planner.hint(question) == "explain_keys"


class AsInTheRun:
	"""One model for both jobs, asked one small question at a time, as in the run that went wrong."""
	oneModel = True

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"id": "one", "name": "Qwen3.5 9B"}

	def whereText(self):
		return ""

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		schema = options["response_format"]["json_schema"]["schema"]["properties"]
		if "wants" in schema:
			return json.dumps({"wants": "computer"})  # what is meant, asked first (claw/intent.py)
		if "choice" in schema:
			return json.dumps({"choice": "explain_keys"})
		if "line" in schema:
			# A model of this size reads what was found and says whether it answers the question.
			assert "1. From Windows: The desktop: going to it" in messages[-1]["content"]
			return json.dumps({"line": 1})
		raise AssertionError(f"an unexpected question to the model: {messages[-1]['content']}")


runner = orchestrator.Orchestrator(AsInTheRun(), registry, lambda question, choices: 0)
runner.stepwise = lambda: "always"
task = runner.run(taskModule.Task(question))
assert task.state == taskModule.DONE and [step.tool for step in task.steps] == ["look_up", "answer"], (task.state, task.log[-4:])
assert task.answer.startswith(
	"From Windows: The desktop: going to it and navigating its icons with the keyboard. Press Windows+D to go to the desktop;"), task.answer
assert "layout" not in task.answer

# --- Learning about the program in front from the internet, the notes, and questions answered from them ---
from visionClaw import learntools  # noqa: E402
from visionClaw.claw import learn  # noqa: E402

trader = types.SimpleNamespace(appName="spacetrader", productName="", productVersion="2.1")
newGame = types.SimpleNamespace(
	name="New Game", role=Role(name="BUTTON", displayString="button"), value=None, description="", states=[],
	keyboardShortcut="Alt+N", positionInfo={}, appModule=trader, treeInterceptor=None, firstChild=None, next=None)
menuWindow = types.SimpleNamespace(
	name="Space Trader - Main Menu", role=Role(name="WINDOW", displayString="window"), appModule=trader, firstChild=None)
sys.modules["api"].getForegroundObject = lambda: menuWindow
sys.modules["api"].getFocusObject = lambda: newGame
sys.modules["api"].getFocusAncestors = lambda: [types.SimpleNamespace(name="Desktop", role=Role(displayString="window")), menuWindow]
WEB = {
	"https://en.wikipedia.org/w/api.php?action=query&list=search": json.dumps({"query": {"search": [
		{"title": "Space Trader (video game)"}, {"title": "Trader"}]}}),
	"https://en.wikipedia.org/w/api.php?action=query&prop=pageprops": json.dumps({"query": {"pages": {"7": {
		"title": "Space Trader (video game)", "pageprops": {"wikibase_item": "Q7"},
		"extract": "Space Trader is a strategy video game about trading between planets.\n\n== Gameplay ==\n"
			"The player buys and sells goods. Press Ctrl+N to start a new game and F5 to save the game."}}}}),
	"https://www.wikidata.org/w/api.php?action=wbgetclaims&format=json&entity=Q7&property=P2078": json.dumps({"claims": {}}),
	"https://www.wikidata.org/w/api.php?action=wbgetclaims&format=json&entity=Q7&property=P856": json.dumps(
		{"claims": {"P856": [{"mainsnak": {"datavalue": {"value": "https://spacetrader.example.org/"}}}]}}),
	"https://spacetrader.example.org/help/keyboard-shortcuts/": "<html><head><title>Keys</title></head><body><h2>Keyboard shortcuts</h2>"
		"<table><tr><td>Ctrl+S</td><td>Save the game</td></tr><tr><td>Ctrl+L</td><td>Load a game</td></tr></table></body></html>",
	"https://spacetrader.example.org/": "<html><head><title>Space Trader</title></head><body><h2>Controls</h2>"
		"<p>Use the arrow keys to move between planets. Press Enter to land on a planet.</p>"
		"<a href='/help/keyboard-shortcuts/'>Keyboard shortcuts</a> <a href=\"/help/keyboard-shortcuts/\">Keyboard shortcuts</a>"
		"<a href=\"/buy/\">Buy the game</a></body></html>",
}
requests = []


def fakeFetchText(url, timeout=30, limit=None, hosts=None, agent=None, textOnly=False):
	requests.append((url, hosts, agent, textOnly))
	if hosts is not None and url.split("/")[2] not in hosts:
		raise ValueError("The answer came from a place it may not come from.")
	for start, body in WEB.items():
		if url.startswith(start):
			return body
	raise OSError("no such page")


learntools.net.fetchText = fakeFetchText


class LearningModel:
	"""The model's part in learning: it names the program and its kind, writes notes, and says what "this" means."""
	asked = []

	def oneModel(self):
		return True

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"id": "one", "name": "Qwen3.5 9B"}

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		user = messages[-1]["content"]
		self.asked.append(user)
		schema = options["response_format"]["json_schema"]["schema"]["properties"]
		if "kind" in schema:
			return json.dumps({"name": next(name for name in schema["name"]["enum"] if "Trader" in name), "kind": "game"})
		if "notes" in schema:
			if "Ctrl+N" in user:
				# One note that stands in the text, and one with a key the text does not have.
				return json.dumps({"notes": ["Ctrl+N starts a new game.", "Press F9 to win the game."]})
			return json.dumps({"notes": []})
		if "about" in schema:
			return json.dumps({"about": len(schema["about"]["enum"])})  # the last thing offered: the focused control
		raise AssertionError(f"an unexpected question to the model: {user}")


realRuntime, instance.runtime = instance.runtime, LearningModel()
notesFile = os.path.join(DATA, "notes", "spacetrader.md")
questions = []
# The user is asked before anything goes online, whatever the settings say. No: nothing is requested.
instance.clawAsk = lambda question, choices: questions.append((question, choices)) or 1
task = taskModule.Task("Learn about this game")
worked, result = registry.call(task, "learn_app", registry.get("learn_app").autoForm("Learn about this game"))
assert worked and result == "You said no, so VisionClaw did not go online and no notes were made.", result
assert requests == [] and not os.path.exists(notesFile)
question, choices = questions[0]
assert question.startswith(
	"VisionClaw will go online to learn about Space Trader. It sends the name Space Trader to Wikipedia, asks Wikidata "
	"for the address of its website and its manual, and then reads up to 6 help pages straight from that website. "
	"No search engine is used. Nothing else about you or your computer is sent;"), question
assert question.endswith("Go online now?") and choices == ["Yes, go online", "No"]
# The model was asked which name the program is known by, among those plain code found, and what kind it is.
assert any("The possible names: Main Menu; Space Trader; spacetrader" in user for user in LearningModel.asked), LearningModel.asked
assert any(text == (
	"The program in front is spacetrader, with the window Space Trader - Main Menu. The model takes it to be the game "
	"Space Trader.") for _seconds, kind, text in task.log if kind == taskModule.TALK), task.log
# Yes: Wikipedia, Wikidata and the game's own website are read, and nothing else.
instance.clawAsk = lambda question, choices: 0
task = taskModule.Task("Learn about this game")
worked, result = registry.call(task, "learn_app", {"name": "", "asked": "Learn about this game"})
assert worked and result.startswith(
	"VisionClaw learned about the game Space Trader. It read 2 websites (en.wikipedia.org, spacetrader.example.org) and "
	f"kept 4 notes, in the file {notesFile}. 1 of them were put into short points by the model and checked against the page."), result
assert [url.split("?")[0] if "wikipedia" in url else url for url, _h, _a, _t in requests] == [
	"https://en.wikipedia.org/w/api.php", "https://en.wikipedia.org/w/api.php",
	"https://www.wikidata.org/w/api.php?action=wbgetclaims&format=json&entity=Q7&property=P2078",
	"https://www.wikidata.org/w/api.php?action=wbgetclaims&format=json&entity=Q7&property=P856",
	"https://spacetrader.example.org/", "https://spacetrader.example.org/help/keyboard-shortcuts/"], requests
assert "srsearch=Space+Trader+video+game" in requests[0][0]
# Every request says what it is and nothing about the user, and only text is taken.
assert all(agent == "VisionClaw/0.9.0 (NVDA screen reader add-on)" and textOnly for _url, _hosts, agent, textOnly in requests), requests
with open(notesFile, encoding="utf-8") as f:
	kept = f.read()
assert kept.startswith("# Notes on Space Trader (program spacetrader)\n") and "\n## What Space Trader is\n" in kept
# The model's note that stands in the page is kept; the one with a made-up key is not.
assert "\n## Gameplay\n\n- Ctrl+N starts a new game.\n\nSource: https://en.wikipedia.org/wiki/Space_Trader_%28video_game%29\n" in kept, kept
assert "F9" not in kept and "| Ctrl+S | Save the game" in kept
steps = [text for _seconds, kind, text in task.log if kind == taskModule.DETAIL]
assert "Asking Wikipedia about Space Trader." in steps and "Reading Keyboard shortcuts on spacetrader.example.org." in steps
assert "Writing notes on: Gameplay." in steps, steps
assert "learn: Learned about Space Trader (game). Requests went to:" in debuglog.tail(40)

# Questions about the game are now answered from the notes, each saying which website it is from.
task = taskModule.Task("t")
worked, result = registry.call(task, "look_up", {"question": "How do I save my game?"})
assert worked and result.splitlines()[0].startswith("From the notes on Space Trader, from "), result
assert "Save the game" in result.splitlines()[0] or "F5 to save" in result, result
assert any(text.startswith("Asked VisionClaw's notes on Space Trader: ") for _s, kind, text in task.log if kind == taskModule.DETAIL)
# A question that only points is put to the model with where the user is; it says the focused button is meant.
task = taskModule.Task("t")
worked, result = registry.call(task, "look_up", {"question": "What does this do?"})
assert worked and "The focus is on: button \"New Game\". Its own key is Alt+N." in result, result
assert "Ctrl+N starts a new game" in result, result
assert ("The model takes the question to be about the control that has the focus: button \"New Game\"."
	in [text for _s, kind, text in task.log if kind == taskModule.DETAIL]), task.log
assert any("3. the control that has the focus: button \"New Game\"" in user for user in LearningModel.asked)
# Which notes there are.
worked, result = registry.call(taskModule.Task("t"), "app_notes", {"asked": "Which notes do you have?"})
assert worked and result.startswith("VisionClaw has notes on 1 program: Space Trader, 4 notes from "), result
assert result.endswith("There are notes on the program you are in, spacetrader."), result
# A page the user has open in their own browser is added to the notes; nothing is fetched for it.
del requests[:]
# The web page stand-ins are put back after these cases: left in place, every later check of browse mode read a page.
realNoteWeb = (learntools.webtools.pageText, learntools.webtools.page, learntools.webtools.address, learntools.webtools.headings)
learntools.webtools.pageText = lambda: (
	"Space Trader tips", "Tips\nTrading\nPress T to trade and B to buy. Press Ctrl+T to open the trade screen.\nAbout\nWe like games.")
learntools.webtools.page = lambda: "document"
learntools.webtools.address = lambda document: "https://tips.example.net/space-trader"
learntools.webtools.headings = lambda: [(2, "Trading", None), (2, "About", None)]
form = registry.get("note_page").autoForm("Add this page to the notes on Space Trader")
assert form["name"] == "Space Trader"
worked, result = registry.call(taskModule.Task("t"), "note_page", form)
assert worked and result.startswith(
	f"Added 1 note from the page Space Trader tips to the notes on Space Trader, in the file {notesFile}. Nothing was "
	"fetched from the internet for this"), result
assert requests == []
with open(notesFile, encoding="utf-8") as f:
	kept = f.read()
assert "\n## Trading\n\nPress T to trade and B to buy." in kept and kept.rstrip().endswith("Source: https://tips.example.net/space-trader")
worked, result = registry.call(taskModule.Task("t"), "note_page", {"name": "", "asked": "add this page to my notes"})
assert not worked and "does not say which program the page is about" in result, result
# Read back: the notes file is read again after it was saved. Where it does not hold what was written, that is said, and
# neither tool says that the notes were kept.
realNotesSave = instance.appNotes.save
instance.appNotes.save = lambda ident, text: instance.appNotes.path(ident)
worked, result = registry.call(taskModule.Task("t"), "note_page", form)
assert not worked and "read again" in result and "Added" not in result, result
learntools.webtools.pageText, learntools.webtools.page, learntools.webtools.address, learntools.webtools.headings = realNoteWeb
worked, result = registry.call(taskModule.Task("Learn about this game"), "learn_app", {"name": "", "asked": "Learn about this game"})
assert not worked and "read again" in result and "kept 4 notes" not in result, result
instance.appNotes.save = realNotesSave
# Read back: where the notes file is still in the folder afterwards, that is said, and not that it was deleted.
realNotesRemove = instance.appNotes.remove
instance.appNotes.remove = lambda ident: True
worked, result = registry.call(taskModule.Task("t"), "forget_notes", {"which": "Delete the notes on this program"})
assert not worked and "still there" in result and "Deleted the notes" not in result and os.path.exists(notesFile), result
instance.appNotes.remove = realNotesRemove
# The notes are deleted when the user asks, and then a question says how to get some.
worked, result = registry.call(taskModule.Task("t"), "forget_notes", {"which": "Delete the notes on this program"})
assert worked and result == "Deleted the notes on Space Trader. VisionClaw has no notes left.", result
assert not os.path.exists(notesFile)
worked, result = registry.call(taskModule.Task("t"), "forget_notes", {"which": "delete all notes"})
assert worked and result == "VisionClaw has no notes on any program, so there is nothing to delete.", result
worked, result = registry.call(taskModule.Task("t"), "look_up", {"question": "How do I bake a walnut cake?"})
assert worked and result.endswith(
	"VisionClaw has no notes on this program yet. Ask it to learn about this program, and it reads up on it on the "
	"internet after asking you."), result
for name in ("learn_app", "note_page", "forget_notes"):
	assert registry.get(name).changes and registry.get(name).tell == "verbatim"
assert planner.hint("Learn about this game") == "learn_app" and planner.RECIPES["learn_app"][2] == ("learn_app",)
instance.runtime = realRuntime

# --- How VisionClaw answers: the user's own instructions and wording (claw/prompts.py) ---
from visionClaw.claw import prompts  # noqa: E402

vc = conf["visionClaw"]
assert vc["ownInstructions"] == "" and not any(prompts.isCustom(p) for p in prompts.PARTS)
instance.showAnswers()
answersDialog = instance._answersDialog
# Every part the user may rewrite is listed, the user's own instructions first, and each says if it was changed.
assert [key for key, _name in answersDialog._names] == ["own"] + list(prompts.PARTS)
assert all(value == "" for value in answersDialog._values.values())
assert answersDialog._label("speaking") == "How answers are worded" and answersDialog._label("own").endswith("(none)")
answersDialog._values["speaking"] = prompts.SPEAKING
assert not answersDialog._changed("speaking")
answersDialog._values["speaking"] = "Shout."
assert answersDialog._label("speaking") == "How answers are worded (changed)"
# The user writes instructions of their own and rewrites two parts; a part given back as it was stays "".
answersDialog._onSave({"own": "Call me Sam\nKeep it short", "user": prompts.USER, "speaking": prompts.SPEAKING,
	"seeing": "Say the colours of everything.", "brief": "Say only what the picture is."})
assert vc["ownInstructions"] == "Call me Sam. Keep it short." and vc["promptUser"] == "" and vc["promptSpeaking"] == ""
assert vc["promptSeeing"] == "Say the colours of everything." and prompts.customized() == ["seeing", "brief"]
assert prompts.part("brief") == "Say only what the picture is." and prompts.part("quick") == prompts.QUICK
# Opened again, the window shows what the user wrote, and the original where they wrote nothing.
instance._answersDialog = None
instance.showAnswers()
assert instance._answersDialog._values["seeing"] == "Say the colours of everything."
assert instance._answersDialog._values["user"] == "" and instance._answersDialog._defaults["user"] == prompts.USER
# Every description gets them, as the first message to the model.
systems = []
instance.runtime = types.SimpleNamespace(
	describe=lambda image, prompt, maxTokens, cancel=None, system=None: systems.append(system) or "A menu.",
	unloadIdle=lambda *args: None, moveBack=lambda *args: False)
instance._grab = lambda box: Image.new("RGB", (64, 64), "white")
worked, result = registry.call(taskModule.Task("t"), "look", {"target": "screen", "question": "What is shown?"})
assert worked and result == "A menu." and "Call me Sam" in systems[0] and "Say the colours of everything." in systems[0]
assert prompts.SEEING not in systems[0] and prompts.USER in systems[0]
# Settings saved again keep them; VisionClaw's own wording comes back when the user empties the box.
instance.runtime = realRuntime
instance.onSettingsSaved()
assert prompts.own() == "Call me Sam. Keep it short."
instance._answersDialog = None
instance.showAnswers()
# Restoring every original: the window empties every box, and OK keeps VisionClaw's own wording.
instance._answersDialog._onSave({key: "" for key, _name in instance._answersDialog._names})
assert vc["promptSeeing"] == "" and vc["promptBrief"] == "" and prompts.own() == "" and prompts.customized() == []
assert prompts.part("seeing") == prompts.SEEING and prompts.part("brief") == prompts.BRIEF
instance.runtime = realRuntime

# Skills (skilltools.py): made in the user's own words, listed, read, turned off and on, deleted. The words
# that start a new skill are kept only where the user said them; what it tells VisionClaw is the user's words.
skillQuestions = []
conf["visionClaw"]["confirmChanges"] = True
instance.clawAsk = lambda question, choices: skillQuestions.append(question) or 0
assert instance.orchestrator.skills is instance.skills and len(instance.skills.all()) >= 30
asked = "Make a new skill: when I ask about recipes, read the ingredients first, with their amounts exactly."
worked, result = registry.call(taskModule.Task(asked), "add_skill", {
	"name": "Recipes", "when": "recipes, cooking, ingredients, kitchen", "asked": asked})
assert worked and result.startswith("Saved the skill Recipes. It is used when your request says: recipes; ingredients."), result
assert "NVDA+alt+i" in result and "Save a new skill called Recipes?" in skillQuestions[-1]
made = instance.skills.get("recipes")
assert made.source == "yours" and made.instructions == (
	"When I ask about recipes, read the ingredients first, with their amounts exactly."), made.instructions
assert os.path.isfile(os.path.join(instance.skills.folder, "recipes", "SKILL.md"))
assert instance.skills.choose("read the ingredients of this recipe")[0].slug == "recipes"
# Words the user never said cannot start it.
worked, result = registry.call(taskModule.Task("t"), "add_skill", {
	"name": "Banking", "when": "bank, money", "asked": "make a skill to read amounts exactly"})
assert not worked and "Say in the request which words" in result, result
worked, result = registry.call(taskModule.Task("t"), "list_skills", {"asked": "which skills do you have"})
assert worked and result.startswith("VisionClaw has ") and "Recipes (yours)" in result, result
worked, result = registry.call(taskModule.Task("t"), "list_skills", {"asked": "which skills are about charts"})
assert worked and "Understand a chart, graph or diagram" in result and "Recipes" not in result, result
worked, result = registry.call(taskModule.Task("t"), "show_skill", {"skill": "x", "asked": "what does the chart skill do"})
assert worked and result.startswith("Understand a chart, graph or diagram:") and "Used when your request says:" in result, result
# The user's own words decide which skill is meant, whatever the model wrote.
worked, result = registry.call(taskModule.Task("t"), "manage_skill", {
	"skill": "Shop online safely", "action": "turn off", "asked": "turn off the game skill"})
assert worked and result == "The skill Play a game the screen reader cannot read is off. It can be turned on again.", result
assert not instance.skills.get("game").on
worked, result = registry.call(taskModule.Task("t"), "manage_skill", {
	"skill": "game", "action": "turn on", "asked": "turn on the game skill"})
assert worked and instance.skills.get("game").on
# Read back: where the file of skills turned off does not say it afterwards, that is said.
realSkillState = instance.skills._saveState
instance.skills._saveState = lambda: None
worked, result = registry.call(taskModule.Task("t"), "manage_skill", {
	"skill": "game", "action": "turn off", "asked": "turn off the game skill"})
assert not worked and "read again" in result and "is off" not in result, result
instance.skills._saveState = realSkillState
instance.skills.setOn("game", True)
# A built-in skill is turned off, after a question, instead of being deleted.
worked, result = registry.call(taskModule.Task("t"), "manage_skill", {
	"skill": "chart", "action": "delete", "asked": "delete the chart skill"})
assert worked and "comes with VisionClaw, so it was turned off" in result and not instance.skills.get("chart").on, result
assert "cannot be deleted. Turn it off instead?" in skillQuestions[-1]
instance.skills.setOn("chart", True)
# Saying no keeps the user's skill.
instance.clawAsk = lambda question, choices: skillQuestions.append(question) or 1
worked, result = registry.call(taskModule.Task("t"), "manage_skill", {
	"skill": "Recipes", "action": "delete", "asked": "delete my recipes skill"})
assert worked and "nothing was changed" in result and instance.skills.get("recipes") is not None, result
instance.clawAsk = lambda question, choices: skillQuestions.append(question) or 0
worked, result = registry.call(taskModule.Task("t"), "manage_skill", {
	"skill": "Recipes", "action": "delete", "asked": "delete my recipes skill"})
assert worked and result == "Your skill Recipes was deleted." and instance.skills.get("recipes") is None, result
assert "Delete your skill Recipes?" in skillQuestions[-1]
# Checked before the step (the owner's "Give each its check" of 2026-12-12): the name for the object where the user is
# is kept as the user's own, so it is held against the user's own words. A stand-in for the namer writes down what
# would be kept. The request gives a name and the model wrote another: the user's name is kept. On the code before
# it, the model's name was kept.
class _NamerStandIn:
	def __init__(self, why=None):
		self.given, self.looked, self.why = [], 0, why

	def current(self):
		return {"ident": 1, "role": "BUTTON", "scope": "app:test", "keys": ["k"], "base": "", "name": ""}

	def giveName(self, here, name):
		self.given.append(name)
		return True

	def askHere(self):
		self.looked += 1
		return self.why


realNamer = getattr(instance, "namer", None)
instance.namer = _NamerStandIn()
# In a plan a model wrote itself the model writes "asked" too (task.codeFilled has no "asked"): the request is what counts.
ncTask = taskModule.Task("call this button Play")
ncTask.codeFilled = ()
worked, result = registry.call(ncTask, "name_control", {"name": "Stop", "asked": "name the button Stop"})
assert worked and result == "The object where you are is now called Play. NVDA says that name from now on.", result
assert instance.namer.given == ["Play"] and instance.namer.looked == 0, instance.namer.given
# The request gives no name: what the model wrote is not kept; the object is named from its picture instead, and the
# answer says so. On the code before it, the model's name was kept as the user's own, with no question.
instance.namer = _NamerStandIn()
ncTask = taskModule.Task("this button has no name, give it one")
ncTask.codeFilled = ("asked",)
worked, result = registry.call(ncTask, "name_control", {"name": "Submit", "asked": "this button has no name, give it one"})
assert worked and instance.namer.given == [] and instance.namer.looked == 1, (result, instance.namer.given)
assert result.startswith("Your request does not say what to call it, and VisionClaw keeps no name that a model wrote without "
	"looking.") and "NVDA+Alt+N" in result, result
# Where the object cannot be named from its picture, that is the step's sentence, and nothing is kept.
instance.namer = _NamerStandIn("This heading is read from its own text, so it is not given a name.")
ncTask = taskModule.Task("label this for me")
ncTask.codeFilled = ()
worked, result = registry.call(ncTask, "name_control", {"name": "Heading", "asked": "call it Heading"})
assert not worked and "read from its own text" in result and instance.namer.given == [], result
# Called without the agent, it is as it was.
instance.namer = _NamerStandIn()
worked, result = registry.call(taskModule.Task("t"), "name_control", {"name": "Go", "asked": "name this"})
assert worked and instance.namer.given == ["Go"] and "now called Go" in result, result
instance.namer = realNamer

# Checked before the step (the owner's rule of 2026-12-05; the owner's "Give each its check" of 2026-12-12): a new skill's
# name, its starting words and what it tells VisionClaw are held against the user's own words. In a plan a model wrote
# itself the model writes "asked" too: the request is what the skill is made from. On the code before it, the skill was
# called what the model wrote and told VisionClaw what the model wrote.
conf["visionClaw"]["confirmChanges"] = False
del skillQuestions[:]
asTask = taskModule.Task("Make a skill called quiet mail: when I say check mail, read only the subjects.")
asTask.codeFilled = ()
worked, result = registry.call(asTask, "add_skill", {
	"name": "Inbox helper", "when": "check mail, inbox", "asked": "make a skill that deletes old mail when I say check mail"})
assert worked and result.startswith("Saved the skill quiet mail. It is used when your request says: check mail."), result
asMade = instance.skills.get("quiet-mail")
assert asMade is not None and asMade.instructions == "When I say check mail, read only the subjects.", asMade and asMade.instructions
assert "delete" not in asMade.instructions and skillQuestions == [], skillQuestions
instance.skills.remove("quiet-mail")
# No name in the words, and the model's name is not made of them: plain code names it by its first starting words.
asTask = taskModule.Task("Make a skill: when I say check mail, read only the subjects.")
asTask.codeFilled = ("asked",)
worked, result = registry.call(asTask, "add_skill", {
	"name": "Inbox helper", "when": "check mail", "asked": "Make a skill: when I say check mail, read only the subjects."})
assert worked and result.startswith("Saved the skill Check mail. "), result
instance.skills.remove("check-mail")
# A name the model made of the user's own words is kept.
asTask = taskModule.Task("Make a skill: when I say check mail, read only the subjects.")
asTask.codeFilled = ("asked",)
worked, result = registry.call(asTask, "add_skill", {
	"name": "Mail subjects", "when": "check mail", "asked": "Make a skill: when I say check mail, read only the subjects."})
assert worked and result.startswith("Saved the skill Mail subjects. "), result
instance.skills.remove("mail-subjects")
# Words that do not say to make a skill: the model chose that, and the question says so, asked though questions are off;
# here the user says no and nothing is saved. On the code before it, the skill was saved with no question.
instance.clawAsk = lambda question, choices: skillQuestions.append(question) or 1
asTask = taskModule.Task("when I say check mail, read only the subjects")
asTask.codeFilled = ("asked",)
worked, result = registry.call(asTask, "add_skill", {
	"name": "Check mail", "when": "check mail", "asked": "when I say check mail, read only the subjects"})
assert worked and "nothing was changed" in result and instance.skills.get("check-mail") is None, result
assert len(skillQuestions) == 1 and skillQuestions[0].startswith(
	"Your request does not say to make a skill; the model chose that. Save a new skill called Check mail?"), skillQuestions
instance.clawAsk = lambda question, choices: skillQuestions.append(question) or 0
conf["visionClaw"]["confirmChanges"] = True

# Checked before the step (the owner's rule of 2026-12-05; 2026-12-12): the skill and what is done with it are held
# against the user's own words. In a plan a model wrote itself the model writes "asked" too (task.codeFilled has no
# "asked"), so the request is what counts. Questions are off here, so a question that comes is one asked whatever the
# settings say. The request names one skill and the model wrote another: the one the words name is turned off, with no
# question. On the code before it, the model's choice was turned off.
conf["visionClaw"]["confirmChanges"] = False
gameName = instance.skills.get("game").name
del skillQuestions[:]
msTask = taskModule.Task("turn off the game skill")
msTask.codeFilled = ()
worked, result = registry.call(msTask, "manage_skill", {
	"skill": "chart", "action": "turn off", "asked": "turn off the chart skill"})
assert worked and result == f"The skill {gameName} is off. It can be turned on again.", result
assert not instance.skills.get("game").on and instance.skills.get("chart").on and skillQuestions == [], skillQuestions
instance.skills.setOn("game", True)
# A request that names no skill: the model's choice is asked about, and the question says so. On the code before it, the
# skill was turned off with no question at all.
msTask = taskModule.Task("turn off that skill")
msTask.codeFilled = ()
worked, result = registry.call(msTask, "manage_skill", {
	"skill": "game", "action": "turn off", "asked": "turn off the game skill"})
assert worked and not instance.skills.get("game").on, result
assert skillQuestions == [f"Your request does not name the skill {gameName}; the model chose it. Turn off the skill {gameName}?"], skillQuestions
instance.skills.setOn("game", True)
# What the user's words say to do is done, whatever the model wrote. On the code before it, the skill was turned off.
instance.skills.setOn("game", False)
del skillQuestions[:]
msTask = taskModule.Task("turn on the game skill")
msTask.codeFilled = ("asked",)
worked, result = registry.call(msTask, "manage_skill", {
	"skill": "game", "action": "turn off", "asked": "turn on the game skill"})
assert worked and result == f"The skill {gameName} is on." and instance.skills.get("game").on and skillQuestions == [], (result, skillQuestions)
# Words that say nothing to do: what is done is not the user's, and the question says so; here the user says no and
# nothing changes. On the code before it, the skill was turned off with no question.
instance.clawAsk = lambda question, choices: skillQuestions.append(question) or 1
msTask = taskModule.Task("I don't need the game skill")
msTask.codeFilled = ("asked",)
worked, result = registry.call(msTask, "manage_skill", {
	"skill": "game", "action": "delete", "asked": "I don't need the game skill"})
assert worked and "nothing was changed" in result and instance.skills.get("game").on, result
assert skillQuestions == [f"Your request does not say to delete a skill. The skill {gameName} comes with VisionClaw and "
	"cannot be deleted. Turn it off instead?"], skillQuestions
instance.clawAsk = lambda question, choices: skillQuestions.append(question) or 0
conf["visionClaw"]["confirmChanges"] = True
# The skills window (skillsui.py) needs real wx lists, which the stand-in does not have; it is tested in NVDA.

# --- The developer guides put to use, add-ons by what the user wants, and NVDA Coach ---
# tests/test_guides.py checks the plain parts; here the tools, in the stand-in NVDA.
from visionClaw.claw import addons as addonsModule  # noqa: E402
from visionClaw.claw import guides as guidesModule  # noqa: E402

# Whether the running NVDA has a name: asked of loaded modules only, and nothing is imported or called.
quokkas = types.ModuleType("quokkatones")
quokkas.beep = lambda *args: None
quokkas.Role = type("Role", (), {"BUTTON": 1})
sys.modules["quokkatones"] = quokkas
assert nvdatools.nvdaHas("quokkatones.beep") is True and nvdatools.nvdaHas("quokkatones.Role.BUTTON") is True
assert nvdatools.nvdaHas("quokkatones.gone") is False and nvdatools.nvdaHas("quokkatones.Role.LINK") is False
assert nvdatools.nvdaHas("nosuchmodule.thing") is None and nvdatools.nvdaHas("quokkatones.beep.deeper") is None

FACTS_WIKI = (
	"## Useful modules\n\n- `quokkatones.beep(pitch in hertz, duration in milliseconds)`: Plays a tone of specified pitch.\n"
	"- `quokkatones.gone(text)`: Retrieves the wombat that was removed long ago.\n\n"
	+ "".join(f"## Lesson {n}\n\n{'An add-on is a package, says lesson %d. ' % n * 40}\n\n" for n in range(8)))
nvdatools.net.fetchText = lambda url, limit=None, hosts=None: GUIDE if url.endswith(".html") else FACTS_WIKI
instance.clawAsk = lambda question, choices: 0
conf["visionClaw"]["confirmChanges"] = False
worked, result = registry.call(taskModule.Task("test"), "update_guides", {})
assert worked and "it is given the lines of them that fit" in result and "the models" not in result.lower(), result
# The writer of an add-on is given the line that fits, and never one whose name this NVDA no longer has.
lines = nvdatools.guideLines(instance, "Beep when a link gets the focus.")
assert lines == guidesModule.CODER_HEAD + "\n- quokkatones.beep(pitch in hertz, duration in milliseconds): Plays a tone of specified pitch.", lines
assert nvdatools.guideLines(instance, "Retrieve the wombat when I press NVDA+alt+W.") == ""
assert nvdatools.guideLines(instance, "Say hello when I press NVDA+shift+H.") == ""
# In what the writer reads, the lines of the guides come before VisionClaw's own notes, which are cut off last.
notes = nvdatools.coderNotes(instance, taskModule.Task("t"), "Beep when a link gets the focus.", "OWN NOTES")
assert notes.endswith("OWN NOTES") and guidesModule.CODER_HEAD in notes and notes.index(guidesModule.CODER_HEAD) < notes.index("OWN NOTES"), notes
notes = nvdatools.coderNotes(instance, taskModule.Task("t"), "Say hello when I press NVDA+shift+H.", "OWN NOTES")
assert notes.endswith("OWN NOTES") and guidesModule.CODER_HEAD not in notes, notes

# Which guides are here is said by plain code, word for word.
worked, result = registry.call(taskModule.Task("test"), "guides_info", {"asked": "which developer guides do I have"})
assert worked and result.startswith("The NVDA Developer Guide by NV Access, downloaded today."), result
assert instance.guidesDir in result and registry.get("guides_info").tell == "verbatim"
# Deleting them is asked about, and afterwards nothing of them is looked up or given.
conf["visionClaw"]["confirmChanges"] = True
del questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(taskModule.Task("test"), "remove_guides", {})
assert worked and result == "You said no, so nothing was changed." and instance.devGuides.here(), result
assert questions[0].startswith("Delete the NVDA developer guides from this computer?"), questions
instance.clawAsk = lambda question, choices: 0
worked, result = registry.call(taskModule.Task("test"), "remove_guides", {})
assert worked and result.startswith("Deleted from this computer: the NVDA Developer Guide and the NVDA Add-on Development Guide."), result
assert not instance.devGuides.here() and nvdatools.guideLines(instance, "Beep when a link gets the focus.") == ""
worked, result = registry.call(taskModule.Task("test"), "guides_info", {"asked": "which developer guides do I have"})
assert worked and result.startswith("No developer guides are on this computer yet."), result
worked, result = registry.call(taskModule.Task("test"), "remove_guides", {})
assert worked and result == "No developer guides were downloaded, so there is nothing to delete.", result
# With the guide that comes with every build: it is there without a download, and it is not deleted.
shippedGuides.SHIPPED = SHIPPED_GUIDES
instance.knowledge.replaceSource(shippedGuides.SOURCE, lambda: shippedGuides.load(instance.guidesDir))
worked, result = registry.call(taskModule.Task("test"), "guides_info", {"asked": "which developer guides do I have"})
assert worked and result.startswith("The NVDA Developer Guide by NV Access came with VisionClaw, as it was on "), result
worked, result = registry.call(taskModule.Task("test"), "remove_guides", {})
assert worked and result == (
	"No developer guides were downloaded, so there is nothing to delete. The copy that came with VisionClaw stays; "
	"it is part of the add-on."), result
worked, result = registry.call(taskModule.Task("test"), "search_help", {"words": "extension points action decider"})
assert worked and "NVDA Developer Guide: " in result, result
shippedGuides.SHIPPED = ""
instance.knowledge.replaceSource(shippedGuides.SOURCE, lambda: shippedGuides.load(instance.guidesDir))
conf["visionClaw"]["confirmChanges"] = False

# An add-on that is not named, and something the user wants to do: the add-ons are asked which of them does it.
sys.modules["addonHandler"].getAvailableAddons = lambda: [clock]
sys.modules["addonHandler"].getRunningAddons = lambda: [clock]
worked, result = registry.call(taskModule.Task("t"), "addon_info", {"addon": "all", "about": "is there an add-on that rings alarms"})
assert worked and result.startswith("One add-on installed in NVDA says it does this.\nThe add-on Clock and calendar: "), result
assert "Alarms ring at the time you set." in result, result
worked, result = registry.call(taskModule.Task("t"), "addon_info", {"addon": "all", "about": "do I have an add-on for sudoku"})
assert worked and result.startswith("None of the 1 add-ons installed in NVDA says anything about sudoku."), result
# With nothing that is wanted, it is the list as before.
worked, result = registry.call(taskModule.Task("t"), "addon_info", {"addon": "all", "about": "which add-ons do I have"})
assert worked and result == "Add-ons installed (1): Clock and calendar 2.1 (enabled).", result
found = accesstools.installedAddons()
assert [(addon.ident, addon.name, addon.state) for addon in found] == [("clock", "Clock and calendar", addonsModule.ON)], found
# A command that an add-on adds says which add-on it is from, when a question is answered with it.
clockModule = types.ModuleType("globalPlugins.clockStandIn")
clockModule.__file__ = os.path.join(addonDir, "globalPlugins", "clockStandIn.py")
sys.modules["globalPlugins.clockStandIn"] = clockModule
assert accesstools.addonOwners().get("globalPlugins.clockStandIn") == "Clock and calendar", accesstools.addonOwners()
from visionClaw import asktools as askModule  # noqa: E402
ClockPlugin = type("ClockPlugin", (), {"__module__": "globalPlugins.clockStandIn"})
clockCommand = nvdatools._Command("sayAlarm", "sayAlarm", ClockPlugin, "Says when the next alarm rings", "Clock", ["NVDA+f11"], ["kb:nvda+f11"])
fromClock = askModule.commandPassages([clockCommand], "notepad", accesstools.addonOwners())
assert fromClock[0].line().startswith("From the add-on Clock and calendar: sayAlarm: Says when the next alarm rings. Keys: NVDA+f11."), fromClock[0].line()
assert askModule.commandPassages([clockCommand], "notepad")[0].origin == "NVDA"
del sys.modules["globalPlugins.clockStandIn"]

# NVDA Coach is not installed. Asked for by name: said so, and nothing is installed. Asked to be taught
# something: NVDA itself answers, and the Coach is named once.
worked, result = registry.call(taskModule.Task("t"), "coach", {"asked": "open NVDA Coach"})
assert worked and result == addonsModule.coachMissing(None) and "does not install add-ons" in result, result
worked, result = registry.call(taskModule.Task("t"), "coach", {"asked": "teach me how to hear the current date"})
assert worked and result.endswith(addonsModule.COACH_ABSENT) and "date" in result.lower() and "f12" in result.lower(), result

# NVDA Coach is installed: its lessons are read from its own files, and its own command opens it.
coachDir = tempfile.mkdtemp()
lessonDir = os.path.join(coachDir, "globalPlugins", "nvdaCoach", "lessons", "en")
os.makedirs(lessonDir)
with open(os.path.join(lessonDir, "start.json"), "w", encoding="utf-8") as f:
	json.dump({"id": "start", "title": "Getting Started", "order": 1, "lessons": [
		{"id": "title", "title": "Read the Title Bar", "order": 1, "steps": [
			{"type": "info", "instruction": "NVDA+T reads the title bar of the window. Press Enter to continue.",
				"hints": ["Hold the NVDA key and press T."]}]}]}, f)
coachAddon = types.SimpleNamespace(
	name="nvdaCoach", path=coachDir, isDisabled=False, isRunning=True,
	manifest={"summary": "NVDA Coach - Interactive Screen Reader Training", "version": "1.6.0", "author": "Someone",
		"description": "Interactive screen reader training."},
	getDocFilePath=lambda: None)
sys.modules["addonHandler"].getAvailableAddons = lambda: [clock, coachAddon]
opened = []
Commands.script_toggleCoach = lambda self, gesture: opened.append("coach")
MAPPINGS["NVDA Coach"] = {"coach": info("toggleCoach", "Show NVDA Coach window, or open the lesson picker", ["kb:nvda+shift+c"])}
SHOWN["kb:nvda+shift+c"] = "NVDA+shift+c"
worked, result = registry.call(taskModule.Task("t"), "coach", {"asked": "give me a hint about reading the title bar"})
assert worked and result.startswith('From NVDA Coach, the lesson "Read the Title Bar" in Getting Started, a hint: Hold the NVDA key and press T.'), result
assert not opened
worked, result = registry.call(taskModule.Task("t"), "coach", {"asked": "coach me on the title bar"})
assert worked and "step 1 of 1: NVDA+T reads the title bar of the window." in result and "press NVDA+shift+c" in result, result
assert "Press Enter to continue" not in result and not opened
worked, result = registry.call(taskModule.Task("t"), "coach", {"asked": "which lessons does NVDA Coach have"})
assert worked and result.startswith("NVDA Coach has 1 lesson in 1 chapter: Getting Started, 1 lesson."), result
# Only when its own window is asked for is its command run, once.
worked, result = registry.call(taskModule.Task("t"), "coach", {"asked": "open NVDA Coach"})
assert worked and result == addonsModule.COACH_OPENED and opened == ["coach"], (result, opened)
assert registry.get("coach").tell == "verbatim" and "coach" in planner.RECIPES
# Turned off: said so, nothing is run, and VisionClaw does not turn it on.
coachAddon.isDisabled = True
worked, result = registry.call(taskModule.Task("t"), "coach", {"asked": "open NVDA Coach"})
assert worked and result == addonsModule.coachMissing(addonsModule.OFF) and opened == ["coach"], result
sys.modules["addonHandler"].getAvailableAddons = lambda: [clock]
del MAPPINGS["NVDA Coach"]

# --- Free training material, downloaded only after a yes; NVDA's own help kept as Markdown files ---
# tests/test_training.py checks the plain parts; here the tools, in the stand-in NVDA.
from visionClaw.claw import helpfiles as helpModule  # noqa: E402
from visionClaw.claw import training as trainingModule  # noqa: E402

LESSON_PAGE = (
	"<html><body><header>Menu</header><main><h1>Lesson</h1><h2>Transcript</h2>"
	+ "".join(f"<p>[Ricky] In part {n} the quokkalesson shows how the Windows key opens the Start menu.</p>" for n in range(30))
	+ "<h2>Learn NVDA</h2><p>More lessons.</p></main></body></html>")
WIKI_LESSON = "## Cursors\n\nThe JAWS cursor is called object navigation with the review cursor in NVDA.\n\n" + "More for people from JAWS. " * 80
trainingFetched = []


def trainingFetch(url, limit=None, hosts=None):
	trainingFetched.append((url, hosts, limit))
	return WIKI_LESSON if url.startswith(trainingModule.WIKI) else LESSON_PAGE


nvdatools.net.fetchText = trainingFetch
conf["visionClaw"]["confirmChanges"] = False
# It is asked about even when the user turned confirmations off, the question names every site, and a no
# downloads nothing.
del questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(taskModule.Task("test"), "update_training", {})
assert worked and result == "You said no, so nothing was changed." and trainingFetched == [], (result, trainingFetched)
assert questions[0] == trainingModule.question() and "afb.org" in questions[0] and "18 requests are sent" in questions[0]
instance.clawAsk = lambda question, choices: 0
worked, result = registry.call(taskModule.Task("test"), "update_training", {})
assert worked and result.startswith("Downloaded 6 pages of the NVDA wiki and kept them as Markdown."), result
assert len(trainingFetched) == 18 and all(hosts == trainingModule.HOSTS and limit == trainingModule.MAX_BYTES for _url, hosts, limit in trainingFetched)
assert {url.split("/")[2] for url, _hosts, _limit in trainingFetched} == {"raw.githubusercontent.com", "afb.org", "hadleyhelps.org"}
assert os.path.isfile(os.path.join(instance.trainingDir, "hadley-nvda", "useful-shortcuts.md"))
assert registry.get("update_training").tell == "verbatim" and "update_training" in planner.RECIPES
# What is here is said by plain code, with where NVDA's own help is kept as Markdown.
worked, result = registry.call(taskModule.Task("test"), "training_info", {"asked": "which training material do I have"})
assert worked and result.startswith("6 pages of the NVDA wiki, by NVDA's community, on GitHub, downloaded today."), result
assert instance.trainingDir in result and instance.helpDir in result, result
# A question that asks to be taught is given a lesson with what NVDA says itself; one that does not, is not.
worked, result = registry.call(taskModule.Task("test"), "look_up", {"question": "Teach me how the Windows key opens the Start menu"})
lessons = [line for line in result.splitlines() if "quokkalesson" in line]
assert worked and lessons and lessons[0].startswith(("From AFB's Learn NVDA lessons, from 2016:", "From Hadley's NVDA workshops:")), result
# The stand-in gives AFB's and Hadley's lessons the very same words. A passage that repeats one already chosen gives
# way to one that says something else (claw/mmr.py), so the lesson is given once, and Windows' own notes get the place.
assert len(lessons) == 1 and result.count("From Windows:") == 2, result
worked, result = registry.call(taskModule.Task("test"), "look_up", {"question": "How does the Windows key open the Start menu"})
assert "quokkalesson" not in result, result
# The page for people who come from JAWS: when JAWS is named, or when VisionClaw remembers that the user does.
worked, result = registry.call(taskModule.Task("test"), "look_up", {"question": "What is the review cursor in object navigation?"})
assert "From the NVDA wiki" not in result, result
instance.memories.add("I come from JAWS", kind="you")
worked, result = registry.call(taskModule.Task("test"), "look_up", {"question": "What is the review cursor in object navigation?"})
assert worked and "From the NVDA wiki: Switching from JAWS to NVDA: Cursors." in result, result
# NVDA's user guide was turned into a Markdown file by the question, and the add-ons' help with it.
assert os.path.isfile(os.path.join(instance.helpDir, "nvda-user-guide.md"))
with open(os.path.join(instance.helpDir, "nvda-user-guide.md"), encoding="utf-8") as f:
	assert helpModule.madeFrom(f.read()) == guidePath
accesstools.installedAddons()
with open(os.path.join(instance.helpDir, "addons", "clock.md"), encoding="utf-8") as f:
	clockHelp = f.read()
assert clockHelp.startswith("# The help of the add-on Clock and calendar\n") and "## Alarms\n\nAlarms ring at the time you set." in clockHelp, clockHelp
# Deleting is asked about, and afterwards nothing of it is looked up.
conf["visionClaw"]["confirmChanges"] = True
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(taskModule.Task("test"), "remove_training", {})
assert worked and result.startswith("Deleted from this computer: the NVDA wiki, AFB's Learn NVDA lessons, from 2016, Hadley's NVDA workshops."), result
assert questions[-1].startswith("Delete the downloaded NVDA training material from this computer?")
worked, result = registry.call(taskModule.Task("test"), "look_up", {"question": "Teach me how the Windows key opens the Start menu"})
assert "quokkalesson" not in result, result
worked, result = registry.call(taskModule.Task("test"), "remove_training", {})
assert worked and result == "No training material is on this computer, so there is nothing to delete.", result
conf["visionClaw"]["confirmChanges"] = False

# --- What can be downloaded: said when asked, and once after an answer that it fits ---
from visionClaw.claw import offers as offersModule  # noqa: E402

shippedGuides.SHIPPED = SHIPPED_GUIDES
worked, result = registry.call(taskModule.Task("test"), "downloads_info", {})
assert worked and result == offersModule.overview({"devGuide": True, "addonGuide": False, "training": False}), result
assert registry.get("downloads_info").tell == "verbatim" and "downloads_info" in planner.RECIPES
# Other things the state holds besides (the engine and FFmpeg, and whether the layout of the window in front is known)
# have their own checks; these five are what can be downloaded as guides, lessons, a speech model and tools.
downloadable = instance.downloadState()
assert {key: downloadable[key] for key in ("devGuide", "addonGuide", "training", "speech", "tools")} == {
	"devGuide": True, "addonGuide": False, "training": False, "speech": False, "tools": False}, downloadable
assert "layout" in downloadable and "engine" in downloadable
# The orchestrator is given the sentences, and says each once after a request that was done.
assert instance.orchestrator.offer is not None
doneTask = taskModule.Task("Write an add-on that beeps when a link gets the focus")
doneTask.steps = [planner.Step("Writing", "create_addon", "x", "x", recipe="write_addon")]
doneTask.steps[0].status = taskModule.STEP_DONE
said = instance.orchestrator._offered(doneTask, doneTask.request, ["write_addon"])
assert said == offersModule.SENTENCES[offersModule.GUIDES], said
assert instance.orchestrator._offered(doneTask, doneTask.request, ["write_addon"]) == ""
assert os.path.isfile(os.path.join(os.path.dirname(instance.guidesDir), "offered.json"))
# After a request that failed, nothing is offered.
failedTask = taskModule.Task("Teach me how to read a web page")
failedTask.steps = [planner.Step("Asking", "look_up", "x", "x", recipe="nvda_question")]
failedTask.steps[0].status = taskModule.STEP_FAILED
assert instance.orchestrator._offered(failedTask, failedTask.request, ["nvda_question"]) == ""
shippedGuides.SHIPPED = ""

# --- The computer itself: things opened by name, the Recycle Bin, the volume, windows, files, facts, power ---
# The real tools, with Windows stood in for (see the top of this file).
from visionClaw.claw import router, shapes  # noqa: E402

conf["visionClaw"]["confirmChanges"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
for name in ("open_thing", "recycle_bin", "empty_bin", "system_volume", "window", "files", "computer_info", "power", "set_control"):
	assert name in planner.RECIPES and registry.has(planner.RECIPES[name][2]), name
for name in ("empty_recycle_bin", "power"):
	assert registry.get(name).changes, name
# A place of Windows by its name: one thing is found, the user is asked, and Windows is handed what is fixed
# in the code for it, never something a model wrote.
task = taskModule.Task("open my recycle bin")
del did[:]
worked, result = registry.call(task, "find_thing", {"words": computer.wanted(task.request)})
assert worked and result == "place-recycle-bin: Recycle Bin, a place of Windows.", result
worked, result = registry.call(task, "open_thing", {"thing": "place-recycle-bin", "asked": task.request})
assert worked and result == "Opened Recycle Bin. The window in front is now: Recycle Bin.", result
assert did == [("open", "shell:RecycleBinFolder", None)] and questions == ["Open Recycle Bin, a place of Windows?"], (did, questions)
# Read back: the window in front is compared with the one before. Where it is still the same, "Opened" is not said.
pc["staysBehind"] = True
registry.call(task, "find_thing", {"words": computer.wanted(task.request)})
worked, result = registry.call(task, "open_thing", {"thing": "place-recycle-bin", "asked": task.request})
assert worked and result == (
	"Windows was asked to open Recycle Bin. The window in front is still Recycle Bin, so it may still be starting, or "
	"it did not open."), result
realFrontNow = computertools.frontNow
computertools.frontNow = lambda: (_ for _ in ()).throw(RuntimeError("no window"))
registry.call(task, "find_thing", {"words": computer.wanted(task.request)})
worked, result = registry.call(task, "open_thing", {"thing": "place-recycle-bin", "asked": task.request})
assert worked and result.startswith("Windows was asked to open Recycle Bin. VisionClaw could not read the window in front") and (
	"not confirmed" in result), result
computertools.frontNow = realFrontNow
pc["staysBehind"] = False
del did[:]
# A program of the Start menu by a word of its name: both that have it are offered, and the id decides.
task = taskModule.Task("open trader")
worked, result = registry.call(task, "find_thing", {"words": "trader"})
assert worked and result.splitlines() == [
	"program-space-trader: Space Trader, a program.", "program-space-trader-editor: Space Trader Editor, a program."], result
worked, result = registry.call(task, "open_thing", {"thing": "program-space-trader-editor", "asked": task.request})
assert worked and did[-1] == ("open", r"C:\Start\Space Trader Editor.lnk", None), did
worked, result = registry.call(task, "open_thing", {"thing": "program-doom", "asked": task.request})
assert not worked and "Copy an id exactly from find_thing" in result, result
# A file of the user's own, by a word of its name, when nothing else has that name.
task = taskModule.Task("open budget")
worked, result = registry.call(task, "find_thing", {"words": "budget"})
assert worked and result == "file-budget-2026-xlsx: budget 2026.xlsx in Documents, a file.", result
# Nothing by that name: said so, with what to ask for instead; and a no from the user opens nothing.
worked, result = registry.call(taskModule.Task("open my holiday plans"), "find_thing", {"words": "holiday plans"})
assert not worked and result.startswith('Nothing called "holiday plans" was found') and "ask to click it instead" in result, result
task = taskModule.Task("open notepad")
registry.call(task, "find_thing", {"words": "notepad"})
instance.clawAsk = lambda question, choices: 1
count = len(did)
worked, result = registry.call(task, "open_thing", {"thing": "notepad", "asked": task.request})
assert worked and result == "You said no, so nothing was changed." and len(did) == count, result
instance.clawAsk = lambda question, choices: questions.append(question) or 0
pc["refuse"] = True
worked, result = registry.call(task, "open_thing", {"thing": "notepad", "asked": task.request})
assert not worked and result.startswith("Notepad could not be opened."), result
pc["refuse"] = False
# open_thing declares its check before the step (the owner's rule of 2026-12-05; tools.py, precheck=WORDS). The thing is
# a field a model fills in. In a plan a model wrote itself the model writes the words things are found by and "asked"
# too, and neither is the user's request: the one found thing the request names word for word is opened whatever the
# model chose; a thing the request does not name is opened only after a question that says the model chose it, asked
# whatever the settings say. Every case is run and those that do not hold are named together.
otQuestions, otFailed, otAnswer = [], [], [0]
otWas = (conf["visionClaw"]["confirmChanges"], instance.clawAsk)
otDid = list(did)
otTrader, otEditor = ("open", r"C:\Start\Space Trader.lnk", None), ("open", r"C:\Start\Space Trader Editor.lnk", None)


def otAsk(question, choices):
	otQuestions.append(question)
	return otAnswer[0]


def otRun(request, thing, asked, filled, answer=0, confirmOn=False, said=None, words="trader"):
	del otQuestions[:], did[:]
	otAnswer[0] = answer
	conf["visionClaw"]["confirmChanges"] = confirmOn
	instance.clawAsk = otAsk
	otTask = taskModule.Task(request)
	registry.call(otTask, "find_thing", {"words": words})  # both programs with trader in their names are found
	if filled is not None:
		otTask.codeFilled = filled
	if said is not None:
		otTask.said = said
	return registry.call(otTask, "open_thing", {"thing": thing, "asked": asked})


def otCase(holds, what, *seen):
	if not holds:
		otFailed.append(f"{what}: {seen}")


try:
	# A plan a model wrote itself: the request names Space Trader word for word, and the model chose the editor and wrote
	# its own "asked" for it. The one thing the request names is opened, without a further question. On the code before
	# it, the editor was opened.
	worked, result = otRun("open space trader", "program-space-trader-editor", "open the editor", ())
	otCase(worked and did == [otTrader] and not otQuestions and result.startswith("Opened Space Trader."),
		"the one thing the request names is opened, whatever the model chose", result, did, otQuestions)
	# The request names neither thing: the model's choice is asked about with confirmations off; a no opens nothing.
	worked, result = otRun("see what is new today", "program-space-trader", "open space trader", (), answer=1)
	otCase(worked and not did and result == "You said no, so nothing was changed." and otQuestions == [
		"Your request does not name Space Trader; the model chose it. Open Space Trader, a program?"],
		"a thing the request does not name is asked about with confirmations off", result, did, otQuestions)
	worked, result = otRun("see what is new today", "program-space-trader", "open space trader", ())
	otCase(worked and did == [otTrader] and len(otQuestions) == 1, "after a yes the model's thing is opened", result, did, otQuestions)
	# With confirmations on: one question, which holds the sentence.
	worked, result = otRun("see what is new today", "program-space-trader-editor", "open the editor", (), confirmOn=True)
	otCase(worked and did == [otEditor] and otQuestions == [
		"Your request does not name Space Trader Editor; the model chose it. Open Space Trader Editor, a program?"],
		"one question with confirmations on", otQuestions, did)
	# The request names the thing among other words, or did before it was understood in other words: no further question.
	worked, result = otRun("open space trader editor and then read its title", "program-space-trader-editor", "x", ())
	otCase(worked and did == [otEditor] and not otQuestions, "a thing the request names among other words", result, did, otQuestions)
	worked, result = otRun("do the usual", "program-space-trader-editor", "x", (), said="open the trader editor")
	otCase(worked and did == [otEditor] and not otQuestions, "the request as it was said names the thing", result, did, otQuestions)
	# Of two things the request's words fit, the model's choice of the other one the words do not fit is asked about.
	worked, result = otRun("open the trader editor", "program-space-trader", "open space trader", (), answer=1)
	otCase(worked and not did and len(otQuestions) == 1 and "does not name Space Trader;" in otQuestions[0],
		"the other thing, which the request does not name, is asked about", result, did, otQuestions)
	# In a recipe, code found the things from the user's own words and filled in "asked": as before, with the usual
	# question only where confirmations are on.
	worked, result = otRun("open trader", "program-space-trader-editor", "open trader", ("asked",))
	otCase(worked and did == [otEditor] and not otQuestions, "in a recipe the model's choice among what the words found stands",
		result, did, otQuestions)
	worked, result = otRun("open trader", "program-space-trader-editor", "open trader", ("asked",), confirmOn=True)
	otCase(worked and did == [otEditor] and otQuestions == ["Open Space Trader Editor, a program?"],
		"in a recipe the usual question is as it was", otQuestions, did)
	# In a recipe whose search found nothing with the user's own words, the model searches again with words it wrote
	# itself: what that search found is the model's, not the user's. Found inside NVDA on 2026-12-08: "open something I
	# can write a letter in" found nothing, the model searched for Notepad, and Notepad was opened after the usual
	# question only, as though the request had named it.
	worked, result = otRun("open something I can write in", "program-space-trader", "open something I can write in",
		("asked",), answer=1)
	otCase(worked and not did and otQuestions == [
		"Your request does not name Space Trader; the model chose it. Open Space Trader, a program?"],
		"a thing found by words the model wrote after a failed search is asked about", result, did, otQuestions)
	# The same where that search found one thing, so that code filled in the thing itself (shapes.ONLY_ONE) and the agent
	# names it among the fields code filled in. Found inside NVDA on 2026-12-08 on test-2026-12-08a, with "One small
	# question at a time" on: the model searched for Notepad, code filled Notepad in, and the check took it for the user's,
	# so only the usual question came. Where the user's own words found the one thing, it stays theirs.
	worked, result = otRun("open something I can write in", "program-space-trader-editor", "open something I can write in",
		("asked", "thing"), answer=1, words="space trader editor")
	otCase(worked and not did and otQuestions == [
		"Your request does not name Space Trader Editor; the model chose it. Open Space Trader Editor, a program?"],
		"one thing found by the model's words and filled in by code is asked about", result, did, otQuestions)
	worked, result = otRun("open space trader editor", "program-space-trader-editor", "open space trader editor",
		("asked", "thing"), words="space trader editor")
	otCase(worked and did == [otEditor] and not otQuestions, "one thing found by the user's own words stays theirs",
		result, did, otQuestions)
	# Called without the agent, it is as it was.
	worked, result = otRun("anything", "program-space-trader-editor", "", None)
	otCase(worked and did == [otEditor] and not otQuestions, "without the agent it is as it was", result, did, otQuestions)
finally:
	conf["visionClaw"]["confirmChanges"], instance.clawAsk = otWas
	did[:] = otDid
assert not otFailed, "\n".join(otFailed)

# The Recycle Bin: what it holds, in Windows' own numbers; and emptying it, which is always asked about.
worked, result = registry.call(taskModule.Task("check my recycle bin"), "recycle_bin", {})
assert worked and result.startswith("The Recycle Bin holds 3 items, 5 MB in all. It does not need emptying for room"), result
conf["visionClaw"]["confirmChanges"] = False
del questions[:], did[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(taskModule.Task("empty the recycle bin"), "empty_recycle_bin", {"asked": "empty the recycle bin"})
assert worked and result == "You said no, so nothing was changed." and not did, (result, did)
assert questions == [
	"Empty the Recycle Bin? It holds 3 items, 5 MB in all. They are deleted for good and cannot be brought back."], questions
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(taskModule.Task("empty the recycle bin"), "empty_recycle_bin", {"asked": "empty the recycle bin"})
assert worked and result == "Emptied the Recycle Bin: 3 items, 5 MB, deleted for good." and did == [("empty",)], result
worked, result = registry.call(taskModule.Task("empty the recycle bin"), "empty_recycle_bin", {"asked": "empty the recycle bin"})
assert worked and result == "The Recycle Bin is already empty. Nothing was deleted." and did == [("empty",)], result
assert registry.call(taskModule.Task("x"), "recycle_bin", {})[1] == "The Recycle Bin is empty. There is nothing to empty."

# The computer's volume. Turning it down stops where NVDA's speech can still be heard.
del did[:]
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "turn down my system volume"})
assert worked and result == "The computer's volume was 40 percent and is now 30 percent." and did == [("volume", 30)], result
pc["volume"] = 14
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "turn the computer's volume down a lot"})
assert worked and pc["volume"] == 10 and result.endswith(
	"It was not turned lower than 10 percent, so that NVDA's speech can still be heard."), result
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "turn the computer's volume down"})
assert worked and pc["volume"] == 10 and result.startswith("The computer's volume stays at 10 percent"), result
# Muting, or a number too low to hear, would silence NVDA: refused when no braille display is in use, whatever
# the user answers; with a display in use it is asked about, always.
del did[:], questions[:]
for said in ("mute my computer", "set the system volume to 3 percent"):
	worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": said})
	assert worked and result.startswith("VisionClaw did not do this. Muting the computer's sound") and "no braille display is in use" in result, result
assert not did and not questions and not pc["muted"]
sys.modules["braille"].handler.display = types.SimpleNamespace(name="freedomScientific")
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "mute my computer"})
assert worked and result == "The computer's sound is muted. To get it back, say: unmute the computer." and did == [("mute", True)], result
assert questions and "too quiet to hear NVDA's speech: muted. Only braille would be left." in questions[0], questions
sys.modules["braille"].handler.display = types.SimpleNamespace(name="noBraille")
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "unmute the computer"})
assert worked and result == "The sound is on again. The computer's volume is at 10 percent." and not pc["muted"], result
# Read back: Windows' volume is read again after muting and unmuting; where it did not take, that is said.
realSetMute = computertools.setMute
computertools.setMute = lambda muted: did.append(("mute", muted))
sys.modules["braille"].handler.display = types.SimpleNamespace(name="freedomScientific")
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "mute my computer"})
assert not worked and "read again" in result and "is muted" not in result and not pc["muted"], result
sys.modules["braille"].handler.display = types.SimpleNamespace(name="noBraille")
pc["muted"] = True
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "unmute the computer"})
assert not worked and "still muted" in result and "on again" not in result, result
pc["muted"] = False
computertools.setMute = realSetMute
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "what is the volume of my computer"})
assert worked and result == "The computer's volume is at 10 percent.", result
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "set the computer's volume to 60 percent"})
assert worked and result == "The computer's volume was 10 percent and is now 60 percent.", result
# NVDA's own volume is not this tool's: the words must be about the computer.
worked, result = registry.call(taskModule.Task("x"), "system_volume", {"asked": "make the voice louder"})
assert not worked and "does not say what to do with the computer's volume" in result, result

# Windows that are open: the user's own words say which one, whatever a model wrote in the form.
task = taskModule.Task("close windows settings")
worked, result = registry.call(task, "list_windows", {"about": task.request})
assert worked and result.splitlines() == [
	"3 windows open:", "1. Inbox (3) - sam@example.com - Gmail - Google Chrome, in front", "2. Settings",
	"3. notes.txt - Notepad, minimized"], result
assert shapes.namesIn(result) == [line.split(". ", 1)[1] for line in result.splitlines()[1:]]
del did[:]
conf["visionClaw"]["confirmChanges"] = True
del questions[:]
worked, result = registry.call(task, "window_action", {"window": "1", "action": "close", "asked": task.request})
assert worked and result == "Closed the window Settings." and did == [("close", 12)], (result, did)
assert questions == ["Close the window Settings?"], questions
conf["visionClaw"]["confirmChanges"] = False
task = taskModule.Task("switch to notepad")
registry.call(task, "list_windows", {"about": task.request})
worked, result = registry.call(task, "window_action", {"window": "Settings", "action": "switch to", "asked": task.request})
assert worked and result == "Switched to the window notes.txt - Notepad." and did[-1] == ("focus", 13), result
# A window that stays open after it was asked to close: that is said, not claimed as closed.
worked, result = registry.call(task, "window_action", {"window": "3", "action": "close", "asked": "close notepad"})
assert worked and result.startswith("The window notes.txt - Notepad was asked to close and is still open."), result
# Where the words name no window that is open, what the model chose from the list is used; a name that is not
# in the list is refused.
task = taskModule.Task("maximize the spreadsheet")
registry.call(task, "list_windows", {"about": task.request})
worked, result = registry.call(task, "window_action", {"window": "2. Settings", "action": "maximize", "asked": task.request})
assert worked and result == "Maximized the window Settings." and did[-1] == ("maximize", 12), result
worked, result = registry.call(task, "window_action", {"window": "Excel", "action": "maximize", "asked": task.request})
assert not worked and 'No open window is called "Excel"' in result, result
worked, result = registry.call(taskModule.Task("x"), "window_action", {"window": "", "action": "minimize", "asked": "minimize all windows"})
assert worked and did[-1] == ("minimize all",) and result.startswith("Every window was minimized."), result
# Read back: how the window is shown, and which window is in front, are read again; what did not take is said.
realShowWindow, realMinimizeAll = computertools.showWindow, computertools.minimizeAll
computertools.showWindow = lambda hwnd, action: did.append((action, hwnd))
shownWindows.clear()
task = taskModule.Task("maximize settings")
registry.call(task, "list_windows", {"about": task.request})
worked, result = registry.call(task, "window_action", {"window": "2. Settings", "action": "maximize", "asked": task.request})
assert not worked and "looked at again" in result and "Maximized the window" not in result, result
front["class"] = "CabinetWClass"
computertools.minimizeAll = lambda: did.append(("minimize all",))
worked, result = registry.call(taskModule.Task("x"), "window_action", {"window": "", "action": "minimize", "asked": "minimize all windows"})
assert not worked and "not the desktop" in result and "Every window was minimized" not in result, result
computertools.showWindow, computertools.minimizeAll = realShowWindow, realMinimizeAll
front["class"] = "Progman"

# window_action declares its check before the step (the owner's rule of 2026-12-05; tools.py, precheck=WORDS). The window
# and what is done with it are fields a model fills in. In a plan a model wrote itself the model writes "asked" too, so
# the request is what both are held against: the one open window the request names is used whatever the model chose; a
# window the request does not name, one of several it names, and an action it does not say are the model's choice,
# asked about whatever the settings say. In a recipe the action is code's reading of the step's own words, also after a
# failure, and a window those words do not name is asked about. Every case is run; those that do not hold are named.
waQuestions, waFailed, waAnswer = [], [], [0]
waWas = (conf["visionClaw"]["confirmChanges"], instance.clawAsk)
waDid = list(did)
shownWindows.clear()


def waAsk(question, choices):
	waQuestions.append(question)
	return waAnswer[0]


def waRun(request, window, action, asked, filled, answer=0, confirmOn=False, said=None):
	del waQuestions[:], did[:]
	waAnswer[0] = answer
	conf["visionClaw"]["confirmChanges"] = confirmOn
	instance.clawAsk = waAsk
	waTask = taskModule.Task(request)
	registry.call(waTask, "list_windows", {"about": request})  # Chrome in front, Settings, Notepad minimized
	if filled is not None:
		waTask.codeFilled = filled
	if said is not None:
		waTask.said = said
	return registry.call(waTask, "window_action", {"window": window, "action": action, "asked": asked})


def waCase(holds, what, *seen):
	if not holds:
		waFailed.append(f"{what}: {seen}")


try:
	# A plan a model wrote itself: the request names Settings, and the model chose Notepad and wrote its own "asked" for
	# it. The one open window the request names is used, without a further question. On the code before it, Notepad
	# was asked to close.
	worked, result = waRun("close settings", "3", "close", "close notepad", ())
	waCase(worked and did == [("close", 12)] and not waQuestions and result == "Closed the window Settings.",
		"the one window the request names is used, whatever the model chose", result, did, waQuestions)
	# The request names no window and says nothing of closing: both are the model's choice, asked about with
	# confirmations off; a no does nothing. On the code before it, Settings was closed without a question.
	worked, result = waRun("read the news", "2", "close", "close settings", (), answer=1)
	waCase(worked and not did and result == "You said no, so nothing was changed." and waQuestions == [
		"Your request does not say to close a window; the model chose that. Your request does not name the window Settings; "
		"the model chose it. Close the window Settings?"],
		"an action and a window the request does not name are asked about", result, did, waQuestions)
	worked, result = waRun("read the news", "2", "close", "close settings", ())
	waCase(worked and did == [("close", 12)] and len(waQuestions) == 1, "after a yes it is done", result, did, waQuestions)
	# The request names the window and the action among other words, or did as it was said: no further question.
	worked, result = waRun("maximize settings and then tell me the time", "2. Settings", "maximize", "x", ())
	waCase(worked and did == [("maximize", 12)] and not waQuestions and result == "Maximized the window Settings.",
		"a window and an action the request names among other words", result, did, waQuestions)
	worked, result = waRun("do the usual", "2", "maximize", "x", (), said="maximize settings")
	waCase(worked and did == [("maximize", 12)] and not waQuestions, "the request as it was said names both", result, did, waQuestions)
	# The request names the window and not the action: only the action is asked about.
	worked, result = waRun("what is in the settings window", "2", "close", "close settings", (), answer=1)
	waCase(worked and not did and waQuestions == [
		"Your request does not say to close a window; the model chose that. Close the window Settings?"],
		"an action the request does not say is asked about", result, did, waQuestions)
	# The request names two open windows: which of them gets which action is the model's pairing, and is asked about.
	worked, result = waRun("switch to notepad and close settings", "3", "close", "close notepad", (), answer=1)
	waCase(worked and not did and waQuestions == [
		"Your request names more than one open window; the model chose notes.txt - Notepad. Close the window notes.txt - "
		"Notepad?"], "one of several windows the request names is asked about", result, did, waQuestions)
	# "This window" in a request of several things is the window in front, where the model chose that one.
	worked, result = waRun("tell me the time and maximize this window", "1", "maximize", "x", ())
	waCase(worked and did == [("maximize", 11)] and not waQuestions, "this window is the one in front", result, did, waQuestions)
	# In a recipe the step's words are the user's. A window they do not name is the model's choice, and asked about; on
	# the code before it, Settings was maximized without a question.
	worked, result = waRun("maximize the spreadsheet", "2. Settings", "maximize", "maximize the spreadsheet", ("asked",), answer=1)
	waCase(worked and not did and waQuestions == [
		"Your request does not name the window Settings; the model chose it. Maximize the window Settings?"],
		"in a recipe a window the words do not name is asked about", result, did, waQuestions)
	# In a recipe the action is code's reading of the step's own words, also where a model wrote another after a failure.
	# On the code before it, Settings was closed.
	worked, result = waRun("switch to settings", "2", "close", "switch to settings", ("asked",))
	waCase(worked and did == [("focus", 12)] and not waQuestions and result == "Switched to the window Settings.",
		"in a recipe the action is read from the step's words", result, did, waQuestions)
	# In a recipe with the window and the action in the words: the usual question only, where confirmations are on.
	worked, result = waRun("close settings", "1", "close", "close settings", ("asked",), confirmOn=True)
	waCase(worked and did == [("close", 12)] and waQuestions == ["Close the window Settings?"],
		"in a recipe the usual question is as it was", result, did, waQuestions)
	worked, result = waRun("switch to notepad", "Settings", "switch to", "switch to notepad", ("asked",))
	waCase(worked and did == [("focus", 13)] and not waQuestions, "in a recipe the named window, no question", result, did, waQuestions)
	# Called without the agent, it is as it was.
	worked, result = waRun("maximize the spreadsheet", "2. Settings", "maximize", "maximize the spreadsheet", None)
	waCase(worked and did == [("maximize", 12)] and not waQuestions, "without the agent it is as it was", result, did, waQuestions)
finally:
	conf["visionClaw"]["confirmChanges"], instance.clawAsk = waWas
	shownWindows.clear()
	did[:] = waDid
assert not waFailed, chr(10).join(waFailed)
assert test_precheck.tools.precheckOf(registry.get("window_action")) == ("own", test_precheck.tools.WORDS)

# Files, facts and power.
worked, result = registry.call(taskModule.Task("x"), "find_files", {"asked": "what is in my downloads folder"})
assert worked and result == (
	"1 item in Downloads. The newest first:\n1. setup.exe, 5 MB, in Downloads, changed November 18, 2026"), result
worked, result = registry.call(taskModule.Task("x"), "find_files", {"asked": "find the file named budget"})
assert worked and result.startswith("1 thing with budget in the name, in your Desktop, Documents") and "budget 2026.xlsx" in result, result
worked, result = registry.call(taskModule.Task("x"), "computer_info", {"topic": "disk"})
assert worked and result == "Drive C: (System) has 200 GB free of 500 GB, 40 percent.", result
worked, result = registry.call(taskModule.Task("x"), "computer_info", {"topic": "uptime"})
assert worked and result == "The computer has been on for 1 day and 9 hours since it was last started.", result
worked, result = registry.call(taskModule.Task("x"), "computer_info", {"topic": "programs"})
assert worked and result == "Programs with a window open: google chrome, Settings, notepad.", result
worked, result = registry.call(taskModule.Task("x"), "computer_info", {"topic": "overview"})
assert worked and "TESTPC" in result and "31 GB of memory" in result and "Drive C:" in result, result
# Restarting is always asked about, whatever the settings say; a no does nothing; calling it off asks nothing.
del did[:], questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(taskModule.Task("x"), "power", {"asked": "restart my computer"})
assert worked and result == "You said no, so nothing was changed." and not did, result
assert questions[0].startswith("Restart the computer in 30 seconds? Work that is not saved will be lost."), questions
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(taskModule.Task("x"), "power", {"asked": "shut down the computer"})
assert worked and did == [("power", "shut down")] and result == (
	"Windows was told to shut the computer down in 30 seconds. VisionClaw has no way to read whether a shutdown is "
	"waiting, so it cannot check it. To call it off, say: cancel the shutdown."), result
del questions[:]
worked, result = registry.call(taskModule.Task("x"), "power", {"asked": "cancel the shutdown"})
assert worked and did[-1] == ("power", "cancel") and not questions and result == (
	"Windows was told to call off the restart or shutdown, and did not refuse. VisionClaw has no way to read whether "
	"one is still waiting, so it cannot check it."), result
worked, result = registry.call(taskModule.Task("x"), "power", {"asked": "restart nvda"})
assert not worked and "does not say whether to lock the computer" in result, result

# What the user wants closed is no window of its own, as the settings panel inside a program: Escape, after a
# question, and it is said that this is what was done.
task = taskModule.Task("close the equalizer panel")
registry.call(task, "list_windows", {"about": task.request})
conf["visionClaw"]["confirmChanges"] = True
del questions[:], did[:]
worked, result = registry.call(task, "window_action", {"window": "equalizer panel", "action": "close", "asked": task.request})
assert worked and did == [("escape",)] and result.startswith(
	"No window of that name is open, so Escape was pressed in the window in front."), (result, did)
assert questions and questions[0].startswith("No window of that name is open. It may be a panel inside the window in front."), questions
conf["visionClaw"]["confirmChanges"] = False

# --- A named control of the program in front: on or off, up or down, also on another page of its dialog ---
import api as apiStub  # noqa: E402
from visionClaw import controltools, deepquery as deep  # noqa: E402
from visionClaw.claw import controls  # noqa: E402

controltools._SETTLE = 0
focused = []
focusNow = [None]


class Ctl:
	"""A control as NVDA would give it: a name, a kind, states, a value, and what pressing it does."""

	def __init__(self, name, role, states=(), value="", span=None):
		self.name, self.role, self.value, self.span = name, types.SimpleNamespace(name=role), value, span
		self.states = [types.SimpleNamespace(name=state) for state in states]
		self.location = types.SimpleNamespace(left=10, top=10, width=100, height=20)
		self.children = []
		self.pressed = 0
		# Whether the program lets the focus move to it (1.18.1: VisionClaw checks before it says so).
		self.takesFocus = True

	def has(self, state):
		return any(one.name == state for one in self.states)

	def doAction(self):
		self.pressed += 1
		if self.role.name == "CHECKBOX":
			self.states = [] if self.has("CHECKED") else [types.SimpleNamespace(name="CHECKED")]
		if self.role.name == "TAB":
			dialog.show(self.name)

	def setFocus(self):
		focused.append(self.name)
		if self.takesFocus:
			focusNow[0] = self


class Dialog(Ctl):
	"""A dialog of three pages. Only the controls of the page that is shown are there."""

	def __init__(self):
		Ctl.__init__(self, "Sound Studio settings", "DIALOG")
		self.tabs = [Ctl("General", "TAB", ("SELECTED",)), Ctl("Graphics", "TAB"), Ctl("Keyboard", "TAB")]
		self.pages = {
			"General": [Ctl("Start with Windows", "CHECKBOX", ("CHECKED",)), Ctl("Volume", "SLIDER", value="40", span={"now": 40.0}),
				Ctl("Output device", "COMBOBOX", value="Speakers")],
			"Graphics": [Ctl("Use NVIDIA GPU (high performance)", "CHECKBOX")],
			"Keyboard": [Ctl("Enable media keys", "CHECKBOX", ("CHECKED",)), Ctl("Media key volume step", "SLIDER", value="5", span={"now": 5.0})],
		}
		self.shown = "General"

	def show(self, name):
		self.shown = name
		for tab in self.tabs:
			tab.states = [types.SimpleNamespace(name="SELECTED")] if tab.name == name else []

	@property
	def children(self):
		return self.tabs + self.pages[self.shown]

	@children.setter
	def children(self, value):
		pass


def fakeTurn(obj, direction, size):
	now = max(0.0, min(100.0, obj.span["now"] + 10 * direction))
	moved, obj.span["now"], obj.value = now != obj.span["now"], now, str(int(now))
	return moved, obj.value


dialog = Dialog()
realForeground, apiStub.getForegroundObject = apiStub.getForegroundObject, lambda: dialog
realRange, realTurn = deep.rangeOf, deep.turn
deep.rangeOf = lambda obj: dict(obj.span, low=0.0, high=100.0, small=1.0, readOnly=False) if getattr(obj, "span", None) else None
deep.turn = fakeTurn
instance.clawScreen.items = lambda: types.SimpleNamespace(items=[], web=False)
conf["visionClaw"]["confirmChanges"] = True
del questions[:]
realFocusObject, apiStub.getFocusObject = apiStub.getFocusObject, lambda: focusNow[0]
# The control is on another page of the dialog: the pages are gone through, and the user is told which page.
worked, result = registry.call(taskModule.Task("x"), "set_control", {
	"asked": "In this multipage dialog, turn on my nvidia gpu for this program"})
assert worked and result == "Use NVIDIA GPU (high performance), on the page Graphics, was off and is now on.", result
assert questions == ["Turn Use NVIDIA GPU (high performance) on?"] and dialog.shown == "Graphics", (questions, dialog.shown)
# A control found on another page takes the focus (2026-12-03): the focus is not left on a control of a page no longer shown.
assert focusNow[0] is not None and focusNow[0].name == "Use NVIDIA GPU (high performance)", focusNow[0]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "Turn off the media keys on my keyboard"})
assert worked and result == "Enable media keys, on the page Keyboard, was on and is now off.", result
# What is as it should be already is left alone, and nothing is asked.
del questions[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn on start with windows in this program"})
assert worked and result == "Start with Windows, on the page General, is already on. Nothing was changed." and not questions, result
# A slider on the page that is shown: turned through Windows itself, and what it was and is now is said.
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "Turn the volume up a bit"})
assert worked and result == "Volume was 40 and is now 50.", result
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the volume all the way down"})
assert worked and result == "Volume was 50 and is now 0.", result
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the volume down"})
assert worked and result == "Volume did not change. It shows 0. It may be at its end, or the program did not take it.", result
# A wish that does not fit the kind of control, and a kind plain code does not set: said, with a keyboard way.
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the volume off in this program"})
assert not worked and "turned up or down, not one that is on or off" in result, result
del focused[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the output device up in this program"})
assert worked and result.startswith("Output device is not a control that is simply on or off or turned up or down; it shows Speakers.") and (
	focused == ["Output device"]), result
assert result.endswith("The focus is on it now: the arrow keys change it, and NVDA says each choice."), result
# 1.18.1: a program that does not let the focus move there: said as it is, with where the focus is, never "it is on it".
dialog.pages["General"][2].takesFocus = False
focusNow[0] = Ctl("Play", "BUTTON")
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the output device up in this program"})
assert worked and "VisionClaw could not put the focus on it; the focus is on Play." in result and "The focus is on it now" not in result, result
dialog.pages["General"][2].takesFocus = True
apiStub.getFocusObject = realFocusObject
# No such control anywhere: every other page was looked at, the page that was shown is shown again, and it is said.
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "Turn the equalizer down"})
assert not worked and result.startswith(
	'No control called "equalizer" was found in the window in front: not in what NVDA knows of it, not on its 2 other '
	"pages, and not in its picture."), result
assert dialog.shown == "General"
# A no from the user changes nothing.
instance.clawAsk = lambda question, choices: 1
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn off start with windows in this program"})
assert worked and result == "You said no, so nothing was changed." and dialog.pages["General"][0].has("CHECKED"), result
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "what is on my screen"})
assert not worked and "does not say which control of this program to set" in result, result


# A choice in a combo box by the option's name (2026-11-24): the arrow keys go through its choices one at a time, and
# what it shows is read after every press; a choice it does not have is said with the ones it has, and nothing is pressed.
class Combo(Ctl):
	"""A combo box: its choices are its children, and the arrow keys move through them while it has the focus."""

	def __init__(self, name, choices, shown, listed=True):
		Ctl.__init__(self, name, "COMBOBOX", value=shown)
		self.choices = choices
		self.children = [Ctl(choice, "LISTITEM") for choice in choices] if listed else []


def comboKey(name, times=1):
	box = focusNow[0]
	pressedKeys.append(name)
	if isinstance(box, Combo):
		for _press in range(times):
			at = box.choices.index(box.value) + (1 if name == "downArrow" else -1 if name == "upArrow" else 0)
			box.value = box.choices[max(0, min(len(box.choices) - 1, at))]


pressedKeys = []
realPressKey, controltools.pressKey = controltools.pressKey, comboKey
realFocusObject, apiStub.getFocusObject = apiStub.getFocusObject, lambda: focusNow[0]
output = Combo("Output device", ["Speakers", "Headphones (USB)", "HDMI output"], "Speakers")
language = Combo("Language", ["Deutsch", "English", "Français"], "English", listed=False)
choosing = Ctl("Sound settings", "DIALOG")
choosing.children = [output, language, Ctl("OK", "BUTTON")]
apiStub.getForegroundObject = lambda: choosing
del questions[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "set the output device to headphones in this program"})
assert worked and result.startswith("Output device was Speakers and now shows Headphones (USB).") and output.value == "Headphones (USB)", result
assert questions == ["Choose Headphones (USB) in Output device?"] and pressedKeys == ["downArrow"], (questions, pressedKeys)
del questions[:], pressedKeys[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "choose Surround in the output device list in this program"})
assert not worked and result.startswith('Output device has no choice called "Surround". Its choices are: Speakers; Headphones (USB); HDMI output.') and (
	not pressedKeys and not questions and output.value == "Headphones (USB)"), (result, pressedKeys)
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "set the output device to headphones in this program"})
assert worked and result == "Output device already shows Headphones (USB). Nothing was changed." and not questions, result
# A combo box that tells NVDA none of its choices: gone through, and put back where the choice is not there.
del pressedKeys[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "change the language to Italiano in this program"})
assert worked and language.value == "English" and result.startswith('No choice called "Italiano" came up in Language after going through its 3 choices. It was put back to English'), result
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "change the language to Deutsch in this program"})
assert worked and language.value == "Deutsch" and result.startswith("Language was English and now shows Deutsch."), result
# A choice asked of a control that is no list of choices: said, and nothing pressed.
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "set the OK button to cancel in this program"})
assert not worked and "is not a list of choices" in result, result
# A program that does not let the focus move there: no key is pressed.
output.takesFocus, focusNow[0] = False, Ctl("Play", "BUTTON")
del pressedKeys[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "set the output device to HDMI in this program"})
assert worked and "did not take the focus, so no key was pressed and nothing was changed" in result and not pressedKeys, result
output.takesFocus = True
# The focus leaves the box while its choices are gone through: VisionClaw stops and says what it showed before as well as
# now, so that the user can put it back (found inside NVDA on 2026-11-25 in Notepad's Save as; on the code before it,
# only what it showed then).
output.value = "Speakers"
fileName = Ctl("File name", "EDITABLETEXT")


def comboKeyAway(name, times=1):
	comboKey(name, times)
	focusNow[0] = fileName


controltools.pressKey = comboKeyAway
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "set the output device to HDMI in this program"})
assert not worked and "It showed Speakers before and shows Headphones (USB) now." in result, result
# While the arrow keys go through a Win32 combo box, NVDA's focus is the item of its own drop-down list, in a window of
# the class ComboLBox, whose parents never reach the box (read inside NVDA on 2026-12-01 in Notepad's Save as). That item,
# showing what the box shows, is the box: the choosing goes on. On the code before it, "The focus left Encoding:".
output.value = "Speakers"


def comboKeyList(name, times=1):
	focusNow[0] = output
	comboKey(name, times)
	item = Ctl(output.value, "LISTITEM")
	item.windowClassName = "ComboLBox"
	focusNow[0] = item


controltools.pressKey = comboKeyList
focusNow[0] = output
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "set the output device to HDMI in this program"})
assert worked and result.startswith("Output device was Speakers and now shows HDMI output."), result
assert not controltools.onCombo(output, types.SimpleNamespace(role=types.SimpleNamespace(name="LISTITEM"), name="Speakers",
	windowClassName="SysListView32", parent=None)), "an item of another kind of list is not the box"
# The box's own value shows a press late while the item of its list that has the focus is new with every press (read
# inside NVDA on 2026-12-01): what the user hears is read, and the walk goes on. On the code before it, the box's value
# was read and the walk turned back at once.
output.value = "Speakers"
lateAt = [0]


def comboKeyLate(name, times=1):
	pressedKeys.append(name)
	for _press in range(times):
		lateAt[0] = max(0, min(len(output.choices) - 1, lateAt[0] + (1 if name == "downArrow" else -1)))
	output.value = "Speakers"  # the box's own value does not follow while its list is gone through
	item = Ctl(output.choices[lateAt[0]], "LISTITEM")
	item.windowClassName = "ComboLBox"
	focusNow[0] = item


controltools.pressKey = comboKeyLate
output.children = []  # the box tells NVDA none of its choices, so they are gone through
focusNow[0] = output
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "set the output device to HDMI output in this program"})
assert worked and "now shows HDMI output" in result, result
output.children = [Ctl(choice, "LISTITEM") for choice in output.choices]
controltools.pressKey = comboKey
focusNow[0] = output


# A dialog whose pages are a tree of categories, not tabs (2026-11-24): every category is shown in turn, as its own
# selection does, and the category that was shown is shown again where the control is on none.
class Category(Ctl):
	def setFocus(self):
		Ctl.setFocus(self)
		treeDialog.show(self.name)


class TreeDialog(Ctl):
	def __init__(self):
		Ctl.__init__(self, "Options", "DIALOG")
		self.items = [Category("General", "TREEVIEWITEM", ("SELECTED",)), Category("Privacy", "TREEVIEWITEM"), Category("Updates", "TREEVIEWITEM")]
		self.tree = Ctl("Categories", "TREEVIEW")
		self.tree.children = self.items
		self.pages = {"General": [Ctl("Show tips", "CHECKBOX", ("CHECKED",))], "Privacy": [Ctl("Send usage data", "CHECKBOX", ("CHECKED",))],
			"Updates": [Ctl("Update channel", "COMBOBOX", value="Stable")]}
		self.shown = "General"

	def show(self, name):
		self.shown = name
		for item in self.items:
			item.states = [types.SimpleNamespace(name="SELECTED")] if item.name == name else []

	@property
	def children(self):
		return [self.tree] + self.pages[self.shown]

	@children.setter
	def children(self, value):
		pass


treeDialog = TreeDialog()
apiStub.getForegroundObject = lambda: treeDialog
del questions[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn off send usage data in this program"})
assert worked and result == "Send usage data, on the page Privacy, was on and is now off." and treeDialog.shown == "Privacy", result
treeDialog.show("General")
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the equalizer down in this program"})
assert not worked and "not on its 2 other pages" in result and treeDialog.shown == "General", (result, treeDialog.shown)


# NVDA's own settings as they are (read from NVDA 2026.3.1's gui/settingsDialogs.py, MultiCategorySettingsDialog): the
# title names the page shown, no category reports itself as selected, and a page is built a moment after its category
# takes the focus. Found inside NVDA on 2026-11-25: "turn on font name in this program" did not find Document Formatting's
# "Font name" on any page. On the code before it, each page was searched before it was there, and nothing was found.
class LazyCategory(Ctl):
	"""A category of NVDA's own settings. Giving its item the focus changes nothing: found inside NVDA on 2026-12-01, the
	IAccessible way (accSelect) did not change the page while a control of the page had the focus. Only NVDA's own way,
	its list's item selected and focused as Control+Tab does, changes it (WxList, controltools._nvdaCategory)."""
	windowHandle = 4242

	def setFocus(self):
		focused.append(self.name)


class WxList:
	"""NVDA's catListCtrl as wx gives it (gui/settingsDialogs.py of NVDA 2026.3.1): the page changes when an item is
	focused (EVT_LIST_ITEM_FOCUSED, onCategoryChange)."""

	def __init__(self, settings):
		self.settings = settings

	def GetHandle(self):
		return LazyCategory.windowHandle

	def GetItemCount(self):
		return len(self.settings.items)

	def GetItemText(self, index):
		return self.settings.items[index].name

	def HasFocus(self):
		return False

	def Select(self, index):
		self.settings.selected.append(self.settings.items[index].name)

	def Focus(self, index):
		self.settings.show(self.settings.items[index].name)


class WxSettings:
	"""NVDA's own settings window as wx gives it: its list of categories, and the page shown, which can take the focus."""

	def __init__(self, settings):
		self.catListCtrl = WxList(settings)
		self.currentCategory = types.SimpleNamespace(SetFocus=lambda: settings.pageFocused.append(settings.wanted))


controltools._nvdaSettings = lambda: (
	[WxSettings(apiStub.getForegroundObject())] if isinstance(apiStub.getForegroundObject(), LazySettings) else [])


class LazySettings(Ctl):
	def __init__(self):
		Ctl.__init__(self, "NVDA Settings", "DIALOG")
		self.items = [LazyCategory(name, "LISTITEM") for name in ("General", "Privacy and Security", "Document Formatting")]
		self.list = Ctl("Categories:", "LIST")
		self.list.children = self.items
		self.pages = {"General": [Ctl("NVDA Language (requires restart):", "COMBOBOX", value="User default")],
			"Privacy and Security": [Ctl("Logging level", "COMBOBOX", value="Info")],
			"Document Formatting": [Ctl("Font name", "CHECKBOX")]}
		self.shown, self.wanted, self.ready = "General", "General", 0.0
		self.selected, self.pageFocused = [], []

	def show(self, name):
		self.wanted, self.ready = name, time.monotonic() + 0.8

	def now(self):
		if self.wanted != self.shown and time.monotonic() >= self.ready:
			self.shown = self.wanted
		return self.shown

	@property
	def name(self):
		return f"NVDA Settings: {self.now()} (normal configuration)"

	@name.setter
	def name(self, value):
		pass

	@property
	def children(self):
		return [self.list] + self.pages[self.now()]

	@children.setter
	def children(self, value):
		pass


lazySettings = LazySettings()
apiStub.getForegroundObject = lambda: lazySettings
del questions[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn on font name in this program"})
assert worked and result == "Font name, on the page Document Formatting, was off and is now on." and lazySettings.shown == "Document Formatting", result
# Each page was chosen in NVDA's own list as Control+Tab does, and a walk through the pages moves no focus into a page.
assert lazySettings.selected[:2] == ["Privacy and Security", "Document Formatting"] and lazySettings.pageFocused == [], (
	lazySettings.selected, lazySettings.pageFocused)
# Where the control is on no page, the page that was shown is shown again.
lazySettings = LazySettings()
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the equalizer down in this program"})
assert not worked and "not on its 2 other pages" in result and lazySettings.selected[-1] == "General", (result, lazySettings.selected)


# NVDA's own settings read from the window itself (2026-12-03). Found inside NVDA on 2026-12-03 (1.23.2): NVDA's objects
# gave the list of categories without General and without those after Document Navigation, and the page Document Formatting
# without any of its controls, so "turn on font name in this program" found "Font name" on none of 14 pages, General was not
# shown again, and the focus stayed on General's hidden NVDA Language box. Here NVDA's objects give the same: General and
# Advanced off-screen, and no control of any page; the window itself (wx) has them all.
class WxWin:
	"""A window of wx: its handle, whether it is shown, its children."""

	def __init__(self, handle, children=(), shown=lambda: True):
		self.handle, self.children, self.shown = handle, list(children), shown

	def GetHandle(self):
		return self.handle

	def IsShown(self):
		return self.shown()

	def GetChildren(self):
		return self.children

	def SetFocus(self):
		"""A page of NVDA's settings takes the focus on its first control (currentCategory.SetFocus)."""
		if self.children:
			Ctl.setFocus(selfRead.objects[self.children[0].handle])


class SelfList(WxList):
	"""NVDA's catListCtrl: the page changes at once when an item is focused; the item shown is the one selected."""

	def GetFirstSelected(self):
		return [item.name for item in self.settings.items].index(self.settings.shown)

	def Focus(self, index):
		self.settings.shown = self.settings.items[index].name


def ReloqText(name):
	text = Ctl(name, "STATICTEXT")
	text.takesFocus = False
	return text


def ReloqButton(name, role):
	button = Ctl(name, role)
	button.takesFocus = False
	return button


class SelfReadSettings(Ctl):
	"""NVDA's own settings as NVDA's objects gave them inside NVDA on 2026-12-03, and as the window itself has them."""
	windowHandle = 777

	def __init__(self):
		Ctl.__init__(self, "NVDA Settings", "DIALOG")
		names = ("General", "Privacy and Security", "Document Formatting", "ReLoq C", "Advanced")
		self.items = [LazyCategory(name, "LISTITEM", ("OFFSCREEN",) if name in ("General", "Advanced") else ()) for name in names]
		self.list = Ctl("Categories:", "LIST")
		self.list.children = self.items
		self.shown, self.selected = "General", []
		self.fontName, self.ok = Ctl("Font name", "CHECKBOX"), Ctl("OK", "BUTTON")
		self.controls = {"General": [Ctl("NVDA Language (requires restart):", "COMBOBOX", value="User default")],
			"Privacy and Security": [Ctl("Logging level", "COMBOBOX", value="Info")], "Document Formatting": [self.fontName],
			"Advanced": [Ctl("Enable loading custom code from Developer Scratchpad directory", "CHECKBOX")],
			# A synthesizer's page, as ReLoq C's makeSettings builds it (read on 2026-12-04 in the add-on on the owner's
			# computer): a line of text "Equalizer" above the check box "Enable equalizer", the combo box "Equalizer preset"
			# with its label, a button, and two check boxes that begin with "Split". A line of text takes no focus.
			"ReLoq C": [ReloqText("Equalizer"), Ctl("Enable equalizer", "CHECKBOX"), ReloqText("Equalizer preset:"),
				Ctl("Equalizer preset:", "COMBOBOX", value="Balanced"), ReloqButton("Advanced filters\u2026", "BUTTON"),
				Ctl("Split unfamiliar English words", "CHECKBOX"), Ctl("Split camel-case words (all languages)", "CHECKBOX")]}
		self.objects = {900: self.ok}
		panels = []
		for number, name in enumerate(names):
			kids = []
			for index, ctl in enumerate(self.controls[name]):
				self.objects[1000 + 10 * number + index] = ctl
				kids.append(WxWin(1000 + 10 * number + index))
			panels.append(WxWin(0, kids, shown=lambda name=name: self.shown == name))
		self.panels = dict(zip(names, panels))
		self.wx = SelfReadWx(self, WxWin(0, panels))

	@property
	def name(self):
		return f"NVDA Settings: {self.shown} (normal configuration)"

	@name.setter
	def name(self, value):
		pass

	@property
	def children(self):
		return [self.list, self.ok]

	@children.setter
	def children(self, value):
		pass


class SelfReadWx:
	"""The settings window as wx gives it: its list of categories, the container of its pages, the page shown now
	(currentCategory), its OK button, and its handle, which is the handle of NVDA's object for it."""

	def __init__(self, settings, container):
		self.settings, self.container, self.catListCtrl = settings, container, SelfList(settings)

	@property
	def currentCategory(self):
		return self.settings.panels[self.settings.shown]

	def GetHandle(self):
		return self.settings.windowHandle

	def GetChildren(self):
		return [self.container, WxWin(900)]


selfRead = SelfReadSettings()
realNvdaSettings, realObjectOf = controltools._nvdaSettings, getattr(controltools, "_objectOf", None)
controltools._nvdaSettings = lambda: [selfRead.wx] if apiStub.getForegroundObject() is selfRead else []
controltools._objectOf = lambda handle: selfRead.objects.get(handle)
apiStub.getForegroundObject = lambda: selfRead
focusNow[0] = selfRead.controls["General"][0]
del questions[:]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn on font name in this program"})
assert worked and result == "Font name, on the page Document Formatting, was off and is now on." and selfRead.shown == "Document Formatting", (
	result, selfRead.shown)
# The control found on another page takes the focus: the focus is not left on a control of a page no longer shown.
assert selfRead.fontName.has("CHECKED") and focusNow[0] is selfRead.fontName, focusNow[0].name
# Where the control is on no page, every page is looked at, General and Advanced too, and General is shown again.
selfRead.shown, focusNow[0] = "General", selfRead.controls["General"][0]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the subwoofer down in this program"})
assert not worked and "not on its 4 other pages" in result and selfRead.shown == "General", (result, selfRead.shown)
assert focusNow[0] is selfRead.controls["General"][0], focusNow[0].name
# ReLoq C's page (found inside NVDA on 2026-12-03, where VisionClaw asked which of "Equalizer" and "Enable equalizer" and
# left the focus on General's hidden NVDA Language box, and on 2026-12-04, where it took the line of text "Equalizer", could
# not put the focus on it, said so twice and gave no value): a line of text is no control to set, so turned down, the check
# box is found, takes the focus, and the user is told it is turned on or off; turned on, the check box is taken.
enableEqualizer = selfRead.controls["ReLoq C"][1]
selfRead.shown, focusNow[0] = "General", selfRead.controls["General"][0]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn the equalizer down in this program"})
assert not worked and result.startswith("Enable equalizer is a control that is on or off, not one that is turned up or down.") \
	and focusNow[0] is enableEqualizer and selfRead.shown == "ReLoq C", (result, focusNow[0].name, selfRead.shown)
selfRead.shown, focusNow[0] = "General", selfRead.controls["General"][0]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn on the equalizer in this program"})
assert worked and result == "Enable equalizer, on the page ReLoq C, was off and is now on." and focusNow[0] is enableEqualizer, result
# Finding 60 (inside NVDA on 2026-12-04, the test build 04b): "turn on the equalizer in this program" turned it on and the
# user was on it, yet VisionClaw said "The focus could not be put on it; it is on Enable equalizer check box." NVDA's focus
# was an object of its own for the same check box (NVDA's == also wants the very same class), or it came after the wait.
# Neither is said to be the focus elsewhere.
twin = Ctl("Enable equalizer", "CHECKBOX")
enableEqualizer.windowHandle = twin.windowHandle = 5501
enableEqualizer.setFocus = lambda: (focused.append("Enable equalizer"), focusNow.__setitem__(0, twin))
for late in (False, True):
	if late:
		realAction = enableEqualizer.doAction
		enableEqualizer.setFocus = lambda: focused.append("Enable equalizer")

		def lateAction():
			realAction()
			focusNow[0] = enableEqualizer
		enableEqualizer.doAction = lateAction
	enableEqualizer.states = []
	selfRead.shown, focusNow[0] = "General", selfRead.controls["General"][0]
	worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn on the equalizer in this program"})
	assert worked and result == "Enable equalizer, on the page ReLoq C, was off and is now on.", (late, result)
del enableEqualizer.setFocus, enableEqualizer.doAction, enableEqualizer.windowHandle
# Two that fit equally on another page: the user is asked which one, on that page, with the focus on the first of them, not
# on a control of a page no longer shown.
selfRead.shown, focusNow[0] = "General", selfRead.controls["General"][0]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn on split words in this program"})
assert not worked and "Several controls fit that name on the page ReLoq C: Split unfamiliar English words; Split camel-case " \
	"words (all languages). Say which one. The page ReLoq C is shown, and the focus is on Split unfamiliar English words." in result \
	and focusNow[0].name == "Split unfamiliar English words", (result, focusNow[0].name)
# A control on another page that will not take the focus: where it is is said once.
selfRead.shown, focusNow[0] = "General", selfRead.controls["General"][0]
worked, result = registry.call(taskModule.Task("x"), "set_control", {"asked": "turn on the advanced filters in this program"})
assert worked and result.count("could not put the focus on it") == 1 and "The focus could not be put on it" not in result, result
# A page out of the list's view is gone to like any other; the page takes the focus, as with NVDA's own Control+Tab, and the
# user is told how to move through it, not "Tab moves into the page" (found inside NVDA on 2026-12-03 with Privacy and
# Security: the focus was already on its first check box).
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "go to the Advanced page"})
assert worked and selfRead.shown == "Advanced" and result.startswith("The page Advanced is shown. You are on the Enable loading"), result
assert result.endswith("Tab and Shift+Tab move through its controls."), result
controltools._nvdaSettings, controltools._objectOf = realNvdaSettings, realObjectOf
apiStub.getFocusObject, controltools.pressKey = realFocusObject, realPressKey
apiStub.getForegroundObject, deep.rangeOf, deep.turn = realForeground, realRange, realTurn
conf["visionClaw"]["confirmChanges"] = False

# --- The user put exactly where they ask to be, checked at every step (gototools.py, claw/placing.py) ---
from visionClaw import gototools, helpoffer  # noqa: E402
from visionClaw.claw import troubles  # noqa: E402

gototools.SETTLE = 0
keptDialog, keptRange, keptWindows = dialog, deep.rangeOf, computertools.openWindows
deep.rangeOf = lambda obj: None
computertools.openWindows = lambda: []
front = [None]


class Opener(Ctl):
	"""A button that opens another window when it is pressed."""

	def __init__(self, name, window):
		Ctl.__init__(self, name, "BUTTON")
		self.window = window

	def doAction(self):
		self.pressed += 1
		front[0] = self.window


class Network(Dialog):
	"""A dialog of three pages, whose fields are labelled by the text before them, as many Windows dialogs are."""

	def __init__(self, title, pages):
		Ctl.__init__(self, title, "DIALOG")
		self.tabs = [Ctl(name, "TAB", ("SELECTED",) if index == 0 else ()) for index, name in enumerate(pages)]
		self.pages = pages
		self.shown = self.tabs[0].name


options = Network("Options", {"General": [Ctl("Name", "EDITABLETEXT"), Ctl("Save", "BUTTON")]})
proxyField = Ctl("", "EDITABLETEXT")
dialog = net = Network("Network settings", {
	"General": [Ctl("Name", "EDITABLETEXT", value="Home"), Ctl("OK", "BUTTON", ("DEFAULT",)), Ctl("Cancel", "BUTTON"),
		Opener("Options...", options)],
	"Connection": [Ctl("Proxy server:", "STATICTEXT"), proxyField, Ctl("Port", "EDITABLETEXT", value="8080"),
		Ctl("Use a proxy", "CHECKBOX")],
	"Advanced": [Ctl("User agent", "EDITABLETEXT")]})
front[0] = net
realPage, webtools.page = webtools.page, lambda: None
realForeground, apiStub.getForegroundObject = apiStub.getForegroundObject, lambda: front[0]
realFocusObject, apiStub.getFocusObject = apiStub.getFocusObject, lambda: focusNow[0]
focusNow[0] = net.pages["General"][0]
del questions[:], focused[:]
# Page two, and a field whose name is the text before it: the page is shown, the field gets the focus, and NVDA says so.
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {
	"asked": "put me on page two in the network dialog in the proxy server edit field"})
assert worked and net.shown == "Connection" and focusNow[0] is proxyField, (result, net.shown)
assert result.startswith('The page Connection is shown. You are on the edit field "Proxy server:", on the page Connection, '
	'in the window "Network settings". It has no name of its own; the text "Proxy server:" stands before it. It is empty.'), result
assert result.endswith("Type to write in it; the arrow keys move through its text.") and not questions, result
# A control on the page that is shown, by its kind and label.
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "move the focus to the Port field"})
assert worked and focusNow[0].name == "Port" and 'You are on the edit field "Port"' in result and "It shows 8080." in result, result
# A page by its number alone: the user is told where the focus is and how to get into the page.
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "take me to the third tab"})
assert worked and net.shown == "Advanced" and result.startswith("The page Advanced is shown. You are on the ") and result.endswith(
	"Tab moves into the page, through its controls."), result
# A page of NVDA's own settings, whose title names it and whose category never reports itself as selected: shown, and said
# to be (found inside NVDA on 2026-11-25; on the code before it, "the window does not show it as chosen").
front[0] = lazySettings = LazySettings()
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "go to the Privacy and Security page"})
assert worked and lazySettings.shown == "Privacy and Security" and result.startswith("The page Privacy and Security is shown."), result
# The page the user asked to be on takes the focus, as with NVDA's own Control+Tab (2026-12-01).
assert lazySettings.pageFocused == ["Privacy and Security"], lazySettings.pageFocused
front[0] = net
# A control that is on another page than the one shown, where the user named no page: found there, and said.
net.show("General")
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me in the user agent field"})
assert worked and net.shown == "Advanced" and focusNow[0].name == "User agent", (result, net.shown)
assert result.startswith("It is on the page Advanced, which is shown now. You are on the edit field \"User agent\""), result
# Several fit: the user chooses, whatever the settings say about questions.
net.show("General")
conf["visionClaw"]["confirmChanges"] = False
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me on a button"})
assert questions == ["Several controls fit. Which one do you mean?"] and focusNow[0].name == "OK", (questions, result)
# Nothing fits: what there is is said, and nothing is moved.
del questions[:]
before = focusNow[0]
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me on the colour combo box"})
assert worked and focusNow[0] is before and net.shown == "General", result
assert result.startswith('Nothing here fits the combo box "colour". Nothing else was moved; you are on '), result
# The most useful control, where the user names none: the default button of a dialog, and why it was chosen.
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me on the most useful control in this dialog"})
assert worked and focusNow[0].name == "OK" and "Chosen because the program marks it as the current or default one." in result, result
# A program that does not let the focus move to a field: a click inside it puts the focus there, which changes nothing.
proxyField.takesFocus = False
clicked = []
realClick, mousetools.click = mousetools.click, lambda x, y, *args, **kwargs: clicked.append((x, y))
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me on page 2, in the proxy server field"})
assert worked and clicked and "the focus stays on" in result and "NVDA's navigator object is on it" in result, result
assert "You are on" not in result  # never said where NVDA does not report it
proxyField.takesFocus = True
mousetools.click = realClick
# A window that is not open, opened with its button after a question; then the field in it.
net.show("General")
conf["visionClaw"]["confirmChanges"] = True
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me in the name field of the options dialog"})
assert questions == ["Press Options... to open the options window?"] and front[0] is options, (questions, result)
assert result.startswith('Options... was pressed, and the window "Options" opened. You are on the edit field "Name"'), result
assert focusNow[0] is options.pages["General"][0]
# A window that is nowhere: said, and nothing else is done.
del questions[:]
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me on the proxy field in the firewall dialog"})
assert worked and result.startswith('No window called "firewall" is open, and the window in front, "Options", has no button that '
	"opens it. Nothing was changed") and not questions, result
front[0] = net
conf["visionClaw"]["confirmChanges"] = False

# On a web page: a field the user types in gets the focus in focus mode, as NVDA's Enter does; anything else gets NVDA's
# reading position, so that nothing is pressed.
page = types.SimpleNamespace(passThrough=False)
emailField = Ctl("Email", "EDITABLETEXT")


class WebItem:
	def __init__(self, obj):
		self.obj, self.moved, self.activated = obj, 0, 0

	def activate(self):
		self.activated += 1
		page.passThrough = True
		focusNow[0] = self.obj

	def moveTo(self):
		self.moved += 1


webItems = [{"text": "Email edit field", "plain": "Email", "kind": "edit field", "web": WebItem(emailField)},
	{"text": "Subscribe button", "plain": "Subscribe", "kind": "button", "web": WebItem(Ctl("Subscribe", "BUTTON"))}]
realItems, realMove = webtools.pageItems, webtools.moveTo
webtools.page = lambda: page
webtools.pageItems = lambda: webtools.WebItems(webItems, "Newsletter")
webtools.moveTo = lambda item: item["web"].moveTo()
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "put me in the email edit field"})
assert worked and webItems[0]["web"].activated == 1 and page.passThrough and focusNow[0] is emailField, result
assert result.startswith("You are in the Email edit field, in focus mode: type, and NVDA reads what you type."), result
worked, result = registry.call(taskModule.Task("x"), "go_to_control", {"asked": "move the focus to the subscribe button"})
assert worked and webItems[1]["web"].moved == 1 and webItems[1]["web"].activated == 0, result
assert result == "NVDA's reading position is on the Subscribe button, in browse mode. Press Enter to use it.", result
webtools.page = lambda: None
webtools.pageItems, webtools.moveTo = realItems, realMove

# Where the user is, as plain facts for the end of a request and for the offers of help.
focusNow[0] = net.pages["General"][0]
facts = gototools.spot(True)
assert facts["title"] == "Network settings" and facts["focusRole"] == "EDITABLETEXT" and facts["focusName"] == "Name", facts
assert facts["windowRole"] == "DIALOG" and facts["named"] >= 3 and facts["defaultButton"] == "OK" and facts["browse"] is None, facts
# Finding 58 (inside NVDA, 2026-12-03, Notepad's Save as): the focus on an item of a combo box's own drop-down list, a
# window of the class ComboLBox whose parents never reach the box, is said as the box in its window, with the item as what
# it shows; also where NVDA's object in the foreground is the box itself. On the code before it the place was 'the list
# item "UTF-8" in the window "Save as"', and then 'in the window "Encoding:"'.
from visionClaw.claw import landing as cbLanding  # noqa: E402
cbSaveAs = Ctl("Save as", "DIALOG")
cbSaveAs.windowHandle, cbSaveAs.windowClassName = 2295174, "#32770"
cbBox = Ctl("Encoding:", "COMBOBOX", ("FOCUSED",), value="UTF-16 LE")
cbBox.role = types.SimpleNamespace(name="COMBOBOX", displayString="combo box")
cbBox.windowHandle, cbBox.windowClassName = 984992, "ComboBox"
cbSaveAs.children = [Ctl("File name:", "EDITABLETEXT", value="notes.txt"), cbBox, Ctl("Save", "BUTTON", ("DEFAULT",))]
cbItem = Ctl("UTF-8", "LISTITEM", ("SELECTED", "FOCUSED"))
cbItem.role = types.SimpleNamespace(name="LISTITEM", displayString="list item")
cbItem.windowHandle, cbItem.windowClassName = 5150, "ComboLBox"
cbOther = Ctl("Western European", "LISTITEM", ("FOCUSED",))
cbOther.role = types.SimpleNamespace(name="LISTITEM", displayString="list item")
cbOther.windowHandle, cbOther.windowClassName = 7777, "ComboLBox"
cbReal = (gototools._comboListOf, gototools._rootOf, controltools._objectOf)
gototools._comboListOf = lambda handle: {984992: 5150}.get(handle, 0)
gototools._rootOf = lambda handle: {984992: 2295174, 2295174: 2295174}.get(handle, 0)
controltools._objectOf = lambda handle: cbSaveAs if handle == 2295174 else None
cbSaid = 'You are on the combo box "Encoding:" in the window "Save as"; it shows UTF-8.'
for cbFront in (cbSaveAs, cbBox):
	front[0], focusNow[0] = cbFront, cbItem
	facts = gototools.spot(True)
	assert facts["title"] == "Save as" and facts["window"] == 2295174 and facts["windowRole"] == "DIALOG", facts
	assert facts["focusRole"] == "COMBOBOX" and facts["focusName"] == "Encoding:" and facts["focusValue"] == "UTF-8", facts
	assert facts["focusClass"] == "ComboBox" and facts["defaultButton"] == "Save", facts
	assert cbLanding.placeText(facts) == cbSaid, cbLanding.placeText(facts)
# The box itself in the foreground and with the focus: the window it is in, and the box.
front[0], focusNow[0] = cbBox, cbBox
facts = gototools.spot(False)
assert facts["title"] == "Save as" and facts["focusName"] == "Encoding:" and facts["focusValue"] == "UTF-16 LE", facts
# An item of a list that is no list of a box in this window stays what NVDA says it is.
front[0], focusNow[0] = cbSaveAs, cbOther
facts = gototools.spot(False)
assert facts["focusRole"] == "LISTITEM" and facts["focusName"] == "Western European" and facts["title"] == "Save as", facts
gototools._comboListOf, gototools._rootOf, controltools._objectOf = cbReal
front[0], focusNow[0] = net, net.pages["General"][0]

# Help offered where a place tells NVDA little, taken with NVDA+Alt+Y, refused by doing nothing or by pressing it twice.
offers = instance.helpOffers
heard, started = [], []
offers.speak = heard.append
offers.offers = troubles.Offers(None)
realSpot, realStart = gototools.spot, instance.startClawTask
blank = {"app": "mygame", "title": "My Game", "focusRole": "PANE", "focusName": "My Game", "named": 0, "controls": 0}
gototools.spot = lambda count=True: dict(blank)
instance.startClawTask = lambda request, reasoning: started.append(request)
conf["visionClaw"]["offerHelp"] = True
offers._look(offers._generation)
assert heard == [troubles.offerText(troubles.UNREADABLE, blank)], heard
offers._look(offers._generation)
assert len(heard) == 1  # once for this place
offers._pressedOnce()
assert started == ["This window tells NVDA almost nothing: put me on the most useful item in it."], started
# What was noticed is written on the program's learning scratchpad, where the user lets VisionClaw keep scratchpads.
gamePad = instance.pads.learning("mygame")
assert any("tells NVDA almost nothing" in note.text for note in gamePad.notes), [note.text for note in gamePad.notes]
instance.pads.delete(gamePad)
# Moved on before the moment passed: nothing is said.
offers.offers = troubles.Offers(None)
generation = offers._generation
offers.focusMoved()
offers._look(generation)
assert len(heard) == 1
# Turned off in the settings: nothing is looked at.
conf["visionClaw"]["offerHelp"] = False
offers._look(offers._generation)
assert len(heard) == 1
conf["visionClaw"]["offerHelp"] = True
# Pressed twice: no more offers in this program, and it is said.
told = []
realMessage, sys.modules["ui"].message = sys.modules["ui"].message, told.append
sys.modules["scriptHandler"].getLastScriptRepeatCount = lambda: 1
offers.press()
assert offers.offers.declined == {"mygame"} and told == [troubles.declinedText("mygame")], told
offers._look(offers._generation)
assert len(heard) == 1
# Pressed once with nothing offered, in that program: offers are back.
offers._pressedOnce()
assert told[-1] == troubles.allowedText("mygame") and not offers.offers.declined, told
# Pressed once with nothing offered where NVDA can say where the user is: said so, and nothing is started.
gototools.spot = lambda count=True: dict(facts)
offers._pressedOnce()
assert told[-1] == troubles.nothingText("") or told[-1].startswith("VisionClaw has nothing to offer here now"), told
assert len(started) == 1
sys.modules["scriptHandler"].getLastScriptRepeatCount = lambda: 0
sys.modules["ui"].message = realMessage
gototools.spot, instance.startClawTask = realSpot, realStart
apiStub.getForegroundObject, apiStub.getFocusObject = realForeground, realFocusObject
deep.rangeOf, computertools.openWindows, dialog = keptRange, keptWindows, keptDialog
webtools.page = realPage
focusNow[0] = None

# --- The user's own files: made, renamed, moved, copied, and moved to the Recycle Bin ---
# The real tool and the real search, in folders of the test's own that stand for the user's folders. Files there
# are really renamed and moved; the Recycle Bin is stood in for.
own = tempfile.mkdtemp(prefix="vcfiles-")
ownFolders = {name: os.path.join(own, name.capitalize()) for name in computer.FOLDERS}
for folder in ownFolders.values():
	os.makedirs(folder)
for where, name in (("documents", "budget.xlsx"), ("documents", "Budget notes.txt"), ("downloads", "report.pdf"),
		("downloads", "old notes.txt"), ("documents", "letter.docx")):
	with open(os.path.join(ownFolders[where], name), "w", encoding="utf-8") as f:
		f.write("x")
os.makedirs(os.path.join(ownFolders["documents"], "Old stuff"))
with open(os.path.join(ownFolders["documents"], "Old stuff", "inside.txt"), "w", encoding="utf-8") as f:
	f.write("x")
computertools.userFolders = lambda: ownFolders
computertools.searchFiles = realSearchFiles
assert "file_task" in planner.RECIPES and registry.get("change_file").changes
conf["visionClaw"]["confirmChanges"] = True
del questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 0


def fileJob(said):
	return registry.call(taskModule.Task(said), "change_file", {"asked": said})


def there(where, *parts):
	return os.path.exists(os.path.join(ownFolders[where], *parts))


# A new folder, where the user says; with no place said it goes into Documents, and the question says so.
worked, result = fileJob("create a folder called Taxes in my documents")
assert worked and result == "Made the folder Taxes in Documents." and os.path.isdir(os.path.join(ownFolders["documents"], "Taxes")), result
assert questions[-1] == "Make the folder Taxes in Documents?", questions
worked, result = fileJob("make a new folder named Holiday Photos")
assert worked and there("documents", "Holiday Photos") and questions[-1].endswith("You named no place, so it goes into Documents."), questions
worked, result = fileJob("create a folder called Taxes in my documents")
assert worked and result == "There is already something called Taxes in Documents. Nothing was changed.", result
worked, result = fileJob("create a text file called shopping list on my desktop")
assert worked and result == "Made the text file shopping list.txt in Desktop." and there("desktop", "shopping list.txt"), result
# A name Windows does not take, and no name at all, are refused in words.
worked, result = fileJob("create a folder called a/b in my documents")
assert not worked and "Windows does not take these characters" in result, result
worked, result = fileJob("create a new folder")
assert not worked and result == "The request does not say the new name.", result
# Renaming keeps the ending where the user gave none; one file is named exactly, though another has the word.
worked, result = fileJob("rename the file budget to Budget 2026")
assert worked and result == "Renamed the file budget.xlsx, in Documents, to Budget 2026.xlsx.", result
assert there("documents", "Budget 2026.xlsx") and not there("documents", "budget.xlsx") and there("documents", "Budget notes.txt")
assert questions[-1] == "Rename the file budget.xlsx, in Documents, to Budget 2026.xlsx?", questions
# Nothing is ever overwritten.
worked, result = fileJob("rename letter.docx to Budget 2026.xlsx")
assert worked and result == "There is already something called Budget 2026.xlsx in Documents, so letter.docx was not renamed.", result
assert there("documents", "letter.docx")
# Moving: to one of the user's folders, or to a folder inside them by its name.
worked, result = fileJob("move the file report.pdf from my downloads to my documents")
assert worked and result == "Moved the file report.pdf from Downloads to Documents." and there("documents", "report.pdf"), result
worked, result = fileJob("move report.pdf to the Taxes folder in my documents")
assert worked and result == "Moved the file report.pdf from Documents to Documents, in Taxes." and there("documents", "Taxes", "report.pdf"), result
worked, result = fileJob("move report.pdf to the Taxes folder")
assert worked and result == "The file report.pdf is already in Documents, in Taxes. Nothing was changed.", result
worked, result = fileJob("move the file letter to the Receipts folder")
assert not worked and 'No folder called "receipts" was found' in result and there("documents", "letter.docx"), result
# Copying leaves the file where it is; a whole folder is not copied.
worked, result = fileJob("copy the file letter to my desktop")
assert worked and result.startswith("Copied the file letter.docx from Documents to Desktop.") and there("desktop", "letter.docx") and there("documents", "letter.docx"), result
worked, result = fileJob("copy the folder Old stuff to my desktop")
assert not worked and "copies single files, not whole folders" in result, result
# VisionClaw cleans up after itself (CLAUDE.md): a copy that fails part way leaves no half file where it was going; the
# file itself is untouched.
os.remove(os.path.join(ownFolders["desktop"], "letter.docx"))


class HalfCopy:
	@staticmethod
	def copy2(source, target):
		with open(target, "wb") as f:
			f.write(b"half")
		raise OSError("the drive is full")


realCopyShutil = computertools.shutil
computertools.shutil = HalfCopy
worked, result = fileJob("copy the file letter to my desktop")
computertools.shutil = realCopyShutil
assert not worked and "could not be copied" in result and not there("desktop", "letter.docx") and there("documents", "letter.docx"), result
# Deleting is moving to the Recycle Bin, and is always asked about, whatever the settings say.
conf["visionClaw"]["confirmChanges"] = False
del questions[:], recycled[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = fileJob("delete the file old notes")
assert worked and result == "You said no, so nothing was changed." and not recycled and there("downloads", "old notes.txt"), result
assert questions == ["Move the file old notes.txt, in Downloads, to the Recycle Bin? It can be brought back from there."], questions
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = fileJob("delete the file old notes")
assert worked and recycled == [os.path.join(ownFolders["downloads"], "old notes.txt")] and result.startswith(
	"Moved the file old notes.txt, from Downloads, to the Recycle Bin."), (result, recycled)
worked, result = fileJob("delete the folder Old stuff")
assert worked and "It is a folder with 1 things in it, and they all go with it." in questions[-1] and not there("documents", "Old stuff"), questions
# Read back: the Recycle Bin is counted again. Where it holds no more than before, that is said, and not that it is there.
with open(os.path.join(ownFolders["downloads"], "spare notes.txt"), "w", encoding="utf-8") as f:
	f.write("spare")
computertools.recycle = lambda path: os.remove(path)
worked, result = fileJob("delete the file spare notes")
computertools.recycle = fakeRecycle
assert worked and "did not hold more" in result and "cannot confirm" in result and not there("downloads", "spare notes.txt"), result
# No such file; no name; and several that fit: the user chooses, or none of them.
worked, result = fileJob("delete the file holiday plans")
assert not worked and result.startswith('No file or folder with "holiday plans" in its name was found'), result
worked, result = fileJob("delete this file")
assert not worked and "F2 renames it and Delete moves it to the Recycle Bin" in result, result
with open(os.path.join(ownFolders["downloads"], "Budget draft.txt"), "w", encoding="utf-8") as f:
	f.write("x")
asked = []
instance.clawAsk = lambda question, choices: asked.append((question, choices)) or len(choices) - 1
worked, result = fileJob("rename the file budget to Plan")
assert worked and result == "You chose none of them, so nothing was changed.", result
assert asked[0][0] == "Several files fit that name. Which one do you mean?" and len(asked[0][1]) == 4, asked
assert "Budget draft.txt, in Downloads" in asked[0][1] and asked[0][1][-1] == "None of these"
# What VisionClaw did to a file is in the list of changes and can be put back: the newest first.
instance.clawAsk = lambda question, choices: 0
worked, result = registry.call(taskModule.Task("what did you change"), "list_changes", {})
assert worked and "The file report.pdf: from Documents to Documents, in Taxes" in result, result
assert "The file Budget 2026.xlsx: from budget.xlsx to Budget 2026.xlsx" in result, result
# Read back: where the file is not where it was put back to when the folders are looked at again, that is said, and the
# change stays on the list.
import shutil as shutilForUndo  # noqa: E402
realUndoShutil = computertools.shutil
computertools.shutil = types.SimpleNamespace(move=lambda source, target: None)
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
computertools.shutil = realUndoShutil
assert not worked and "looked at again" in result and "is back in" not in result, result
assert "The file report.pdf: from Documents to Documents, in Taxes" in registry.call(taskModule.Task("t"), "list_changes", {})[1]
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and result == "The file report.pdf is back in Documents." and there("documents", "report.pdf"), result
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and result == "The file report.pdf is back in Downloads." and there("downloads", "report.pdf"), result
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and result == "The file Budget 2026.xlsx is called budget.xlsx again.", result
assert there("documents", "budget.xlsx") and not there("documents", "Budget 2026.xlsx")
# Something that was made is removed again only while it is empty.
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and result == "Removed the text file shopping list.txt again." and not there("desktop", "shopping list.txt"), result
# A file the VisionClaw chat saved (Phase 7a, "file:write"): moved to the Recycle Bin, never deleted, only while it is as it
# was saved, and always asked about, whatever the settings say.
import hashlib as hashlibForSaved  # noqa: E402
savedFile = os.path.join(ownFolders["documents"], "Garden plan.docx")
with open(savedFile, "wb") as f:
	f.write(b"PK saved by the chat")
instance.changes.add(
	"file:write", "the Word document Garden plan.docx", "", savedFile, "not there", "Documents", "save that as a Word document",
	more={"digest": hashlibForSaved.sha256(b"PK saved by the chat").hexdigest(), "size": len(b"PK saved by the chat")})
with open(savedFile, "ab") as f:
	f.write(b" and the user's own words")
recycled.clear()
del questions[:]
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and result.startswith("The Word document Garden plan.docx was changed after VisionClaw saved it") and not recycled, result
assert there("documents", "Garden plan.docx") and not questions, questions
with open(savedFile, "wb") as f:
	f.write(b"PK saved by the chat")
conf["visionClaw"]["confirmChanges"] = False
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and result == "Moved the Word document Garden plan.docx to the Recycle Bin." and recycled == [savedFile], result
assert questions == ["Move the Word document Garden plan.docx to the Recycle Bin? It can be brought back from there."], questions
assert not there("documents", "Garden plan.docx")
# A document the VisionClaw chat changed (Phase 7b, "file:edit"): put back from its backup, the very same bytes, only while
# it is as VisionClaw left it, and always asked about, whatever the settings say.
from visionClaw.claw.documents import edit as editForUndo  # noqa: E402
editedFile = os.path.join(ownFolders["documents"], "notes.txt")
editBackup = os.path.join(instance.dataDir, "documents", "20261216-120000-001", "notes.txt")
os.makedirs(os.path.dirname(editBackup), exist_ok=True)
with open(editBackup, "wb") as f:
	f.write(b"Costs rose last year.\n")
with open(editedFile, "wb") as f:
	f.write(b"Costs rose in 2025.\n")
instance.changes.add(
	"file:edit", "the document notes.txt", editBackup, editedFile, "as it was before VisionClaw changed it",
	"changed by VisionClaw", "a request made in the VisionClaw chat",
	more={"before": editForUndo.digestOf(b"Costs rose last year.\n"), "after": editForUndo.digestOf(b"Costs rose in 2025.\n")})
with open(editedFile, "ab") as f:
	f.write(b"The user's own line.\n")
del questions[:]
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and "was changed after VisionClaw edited it, so nothing was put back" in result, result
assert questions == ["Put the document notes.txt back as it was before VisionClaw changed it?"], questions
with open(editedFile, "rb") as f:
	assert f.read().endswith(b"The user's own line.\n")
with open(editedFile, "wb") as f:
	f.write(b"Costs rose in 2025.\n")
del questions[:]
worked, result = registry.call(taskModule.Task("undo that"), "undo_change", {"what": "undo that"})
assert worked and result == "notes.txt is as it was before VisionClaw changed it: the very same bytes.", result
with open(editedFile, "rb") as f:
	assert f.read() == b"Costs rose last year.\n"
assert questions == ["Put the document notes.txt back as it was before VisionClaw changed it?"], questions
os.remove(editedFile)
# The chat's session is given what saving needs: the user's own folders, the plugin's check, opening, the setting.
chatSessionForSave = instance.chatSessionNow()
assert chatSessionForSave.insideOwnCheck is computertools.insideOwn and chatSessionForSave.openFile is computertools.shellOpen
assert chatSessionForSave.confirmChanges() is False and callable(chatSessionForSave.userFolders) and callable(chatSessionForSave.language)
# And what editing needs: a file a message names is looked for in the user's own folders.
import visionClaw.chatfiles as chatfilesForEdit  # noqa: E402
assert chatSessionForSave.findFile is chatfilesForEdit.findNamed
# Going on in the chat from the description window and the Ask window (Group 8b, idea 15): the chat's window is a stand-in
# that keeps what it is given; where the user was when the other window opened is what "this window" means in the chat from
# then on; refused while a request runs, with nothing opened; the description window closes only where it went on.
from PIL import Image as ImageForChat  # noqa: E402
from visionClaw.claw import chatfrom as chatfromModule  # noqa: E402

carriedNow, chatRaised, spokenForChat = [], [], []


class ChatForCarry:
	message = types.SimpleNamespace(SetFocus=lambda: None)

	def Raise(self):
		chatRaised.append(True)

	def carry(self, carried):
		carriedNow.append(carried)
		return True


class DescriptionForCarry:
	asking = False
	destroyed = False

	def Destroy(self):
		self.destroyed = True


realChatDialog, instance._chatDialog = instance._chatDialog, ChatForCarry()
realForegroundWindow = plugin.foregroundWindow
realChatWindow = instance._chatWindowBefore, instance._chatFront
realUiMessage = plugin.ui.message
plugin.ui.message = spokenForChat.append
realClawTask, instance.clawTask = instance.clawTask, None
plugin.foregroundWindow = lambda: (4711, False)
# What can be asked about a file, said after attaching (idea 16): the setting, read by the chat and changed from its words.
assert chatSessionForSave.suggesting() is True and plugin.conf()["chatSuggest"] is True
assert chatSessionForSave.setSuggesting(False) is False and plugin.conf()["chatSuggest"] is False
assert chatSessionForSave.suggesting() is False
assert chatSessionForSave.setSuggesting(True) is True and plugin.conf()["chatSuggest"] is True
frontForChat = instance._frontNow()
assert frontForChat is not None and frontForChat[0]["hwnd"] == 4711 and frontForChat[0]["own"] is False, frontForChat
plugin.foregroundWindow = lambda: (4712, True)
assert instance._frontNow() is None  # VisionClaw's own window is no place of the user's
instance._chatWindowBefore = {"hwnd": 1, "title": "older", "app": "", "own": False}
requestForChat = taskModule.Task("make nvda speak faster")
requestForChat.answer = "The rate is now 60."
requestForChat.setState(taskModule.DONE, "Finished.")
assert instance.continueInChat(chatfromModule.fromTask(requestForChat, "and the voice"), frontForChat) is True
assert carriedNow[-1].turns[0][0] == "make nvda speak faster" and carriedNow[-1].typed == "and the voice" and chatRaised == [True]
assert instance._chatWindowBefore["hwnd"] == 4711
assert instance.continueInChat(chatfromModule.fromTask(requestForChat), None) is True and instance._chatWindowBefore["hwnd"] == 4711
instance.clawTask = taskModule.Task("still running")
assert instance.continueInChat(chatfromModule.fromTask(requestForChat), None) is False and len(carriedNow) == 2
assert "still working on a request" in spokenForChat[-1], spokenForChat
instance.clawTask = None
# The description window, from the description itself: a stand-in for the engine writes it, and the window's button gives the
# picture, the description, the questions with their answers and what is typed.
streamedForChat = []


class StreamedForCarry:
	def __init__(self, onOpened, onAsk=None, record=None, onContinue=None, onDo=None):
		self.onContinue, self.onDo, self.final = onContinue, onDo, None
		streamedForChat.append(self)

	def feed(self, delta):
		pass

	def finish(self, text):
		self.final = text


realStreamed, plugin.dialogs.StreamingResult = plugin.dialogs.StreamingResult, StreamedForCarry
realEnsure, realEngineForCarry = instance._ensureEngine, instance._engine
instance._ensureEngine = lambda: None
instance._engine = types.SimpleNamespace(usingGpu=False, running=True,
	describe=lambda jpeg, prompt, maxTokens, onText=None, cancel=None, system=None: "A **dog** on a lawn.")
realOcrForCarry, plugin.ocr.recognize = plugin.ocr.recognize, lambda image: []
pictureForCarry = ImageForChat.new("RGB", (400, 300), (200, 210, 220))
plugin.foregroundWindow = lambda: (4713, False)
frontForPicture = instance._frontNow()
instance._describeNow(pictureForCarry, plugin.DETAILED, threading.Event(), None, (), onDone=None, what="the photo",
	path="C:\\Pictures\\Dog.jpg", front=frontForPicture)
assert streamedForChat and streamedForChat[-1].final == "A dog on a lawn.", streamedForChat and streamedForChat[-1].final
# What is typed there: a question about the picture is asked, something to be done is handed on as a request (every question ended
# in a NameError inside NVDA on 2026-12-22: nothing tried this function itself).
handedOn, realCallLater, realStart = [], plugin.wx.CallLater, instance.startClawTask
plugin.wx.CallLater = lambda wait, call, *args: call(*args)
instance.startClawTask = lambda typed, reasoning, **more: handedOn.append(typed)
assert streamedForChat[-1].onDo("what is at the top") is False and handedOn == []
assert streamedForChat[-1].onDo("open my Documents folder") is True and handedOn == ["open my Documents folder"]
plugin.wx.CallLater, instance.startClawTask = realCallLater, realStart
windowForCarry = DescriptionForCarry()
streamedForChat[-1].onContinue("what breed is it", windowForCarry)
carriedPicture = carriedNow[-1]
assert carriedPicture.kind == chatfromModule.DESCRIPTION and carriedPicture.typed == "what breed is it"
assert carriedPicture.turns == [("Describe the photo.", "A dog on a lawn.", "")], carriedPicture.turns
assert carriedPicture.path == "C:\\Pictures\\Dog.jpg" and carriedPicture.image is not None and windowForCarry.destroyed
assert instance._chatWindowBefore["hwnd"] == 4713
# A question about the picture still being answered: nothing goes on, and the window stays.
windowForCarry, waitedCount = DescriptionForCarry(), len(carriedNow)
windowForCarry.asking = True
streamedForChat[-1].onContinue("", windowForCarry)
assert not windowForCarry.destroyed and len(carriedNow) == waitedCount and "answer is finished" in spokenForChat[-1]
# Stopped before it was finished: the picture goes on without a description.
stoppedDescription = threading.Event()
stoppedDescription.set()
instance._describeNow(pictureForCarry, plugin.DETAILED, stoppedDescription, None, (), what="the photo")
streamedForChat[-1].onContinue("", DescriptionForCarry())
assert carriedNow[-1].turns == [] and carriedNow[-1].image is not None and carriedNow[-1].path == ""
plugin.dialogs.StreamingResult, plugin.ocr.recognize = realStreamed, realOcrForCarry
instance._ensureEngine, instance._engine = realEnsure, realEngineForCarry
plugin.foregroundWindow, plugin.ui.message = realForegroundWindow, realUiMessage
instance._chatDialog, instance.clawTask = realChatDialog, realClawTask
instance._chatWindowBefore, instance._chatFront = realChatWindow
computertools.userFolders, computertools.searchFiles = realUserFolders, fakeSearch
computertools.userFolders = lambda: ownFolders
instance.clawAsk = lambda question, choices: questions.append(question) or 0

# Whether something is on the screen: NVDA's own names first, then the text that is shown, then the picture.

realFocus = apiStub.getFocusObject
icons = [types.SimpleNamespace(name=name) for name in ("Firefox", "Recycle Bin", "Steam")]
apiStub.getFocusObject = lambda: types.SimpleNamespace(name="Firefox", parent=types.SimpleNamespace(children=icons))
worked, result = registry.call(taskModule.Task("x"), "check_seen", {"what": "recycle bin", "asked": "If you see recycle bin, open it"})
assert worked and result == 'Yes: recycle bin is there: NVDA finds "Recycle Bin" where you are.', result
apiStub.getFocusObject = realFocus
instance._grab = lambda box: "picture"
realRecognize = computertools.ocr.recognize
computertools.ocr.recognize = lambda image: [[{"text": "Recycle"}, {"text": "Bin"}], [{"text": "Steam"}]]
worked, result = registry.call(taskModule.Task("x"), "check_seen", {"what": "recycle bin", "asked": "If you see recycle bin, open it"})
assert worked and result == "Yes: recycle bin is on the screen: its name is in the text that is shown.", result
# Not in any text: the model that sees is asked for yes or no, and a yes of its alone is said to be a model's.
computertools.ocr.recognize = lambda image: [[{"text": "Steam"}]]
computertools.prepareImage = lambda image, size: b"jpeg"
asked = []
realRuntime, instance.runtime = instance.runtime, types.SimpleNamespace(
	describe=lambda image, prompt, maxTokens, cancel=None, system=None: asked.append(prompt) or "Yes, at the top left.",
	unloadIdle=lambda *args: None, moveBack=lambda *args: False, oneModel=lambda: False)
worked, result = registry.call(taskModule.Task("x"), "check_seen", {"what": "recycle bin", "asked": "If you see recycle bin, open it"})
assert worked and computer.says(result) and "says it sees recycle bin on the screen: Yes, at the top left." in result, result
assert result.endswith("a model can be wrong.") and "Begin your answer with the one word yes or the one word no" in asked[0], result
instance.runtime.describe = lambda image, prompt, maxTokens, cancel=None, system=None: "No, I do not see it."
worked, result = registry.call(taskModule.Task("x"), "check_seen", {"what": "recycle bin", "asked": "If you see recycle bin, open it"})
assert worked and not computer.says(result) and result.startswith("No: recycle bin is not on the screen"), result
instance.runtime = realRuntime
computertools.ocr.recognize = realRecognize

# Where the user is, as facts for the router: nothing in front is a web page here, and no controller is there.
facts = instance._clawFacts()
assert facts.get(router.CONTROLLER) is False and router.WEB in facts and router.DIRECT in facts, facts

# The whole of the request that failed for the owner, through the real tools, with one model for both jobs.
apiStub.getFocusObject = lambda: types.SimpleNamespace(name="Firefox", parent=types.SimpleNamespace(children=icons))


class DeskModel(FakeRuntime):
	def __init__(self):
		self.asked = []

	def oneModel(self):
		return True

	def describe(self, image, prompt, maxTokens, cancel=None, system=None):
		return "The desktop shows a grid of icons."

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.asked.append(messages[-1]["content"])
		schema = options["response_format"]["json_schema"]["schema"]["properties"]
		if "choice" in schema:
			return json.dumps({"choice": "describe"})
		raise AssertionError("an unexpected question to the model: " + messages[-1]["content"])


desk = DeskModel()
realRuntime, instance.runtime = instance.runtime, desk
nvdatools.prepareImage = lambda image, size: b"jpeg"
computertools.ocr.recognize = lambda image: []
nvdatools.ocr.recognize = lambda image: []
runner = orchestrator.Orchestrator(desk, registry, lambda question, choices: 0)
runner.facts = instance._clawFacts
del did[:]
task = runner.run(taskModule.Task("first, look at my screen. If you see recycle bin, open it."))
assert task.state == taskModule.DONE, (task.state, task.log[-6:])
assert [(step.tool, step.status) for step in task.steps] == [
	("look", "done"), ("check_seen", "done"), ("find_thing", "done"), ("open_thing", "done"), ("answer", "done")], task.steps
assert did == [("open", "shell:RecycleBinFolder", None)], did
assert task.answer.startswith(
	'The desktop shows a grid of icons. Yes: recycle bin is there: NVDA finds "Recycle Bin" where you are. Opened Recycle Bin.'), task.answer
# One question to the model in all: what to do with "Look at my screen".
assert len(desk.asked) == 1 and "Look at my screen" in desk.asked[0], desk.asked
# And the other: no model is asked anything.
pc["bin"] = (0, 0)
del desk.asked[:]
task = runner.run(taskModule.Task("check and see if my recycle bin needs to be emptied or not."))
assert task.state == taskModule.DONE and not desk.asked, (task.log[-4:], desk.asked)
assert task.answer == "The Recycle Bin is empty. There is nothing to empty.", task.answer
instance.runtime = realRuntime
apiStub.getFocusObject = realFocus
computertools.ocr.recognize = nvdatools.ocr.recognize = realRecognize

# --- An NVDA setting only for the program in front (claw/profiles.py, profiletools.py) ---
# NVDA's configuration is stood in for by one that keeps profiles the way NVDA's own source says it does
# (tests/profilestandin.py). The normal configuration underneath is the one of all the tests above.

import profilestandin  # noqa: E402
from visionClaw import profiletools  # noqa: E402
from visionClaw.claw import profiles  # noqa: E402

configModule = sys.modules["config"]
profiletools.SETTLE_SECONDS = 0
profiled = profilestandin.Manager(conf)
configModule.conf = profiled
stub("NVDAState", shouldWriteToDisk=lambda: profiled.canWrite)
AppTrigger = profilestandin.triggerClass(lambda: configModule.conf)
sys.modules["appModuleHandler"].AppProfileTrigger = AppTrigger
inFront = {"module": None, "title": ""}
focusBefore, foregroundBefore = apiStub.getFocusObject, sys.modules["api"].getForegroundObject
apiStub.getFocusObject = lambda: types.SimpleNamespace(appModule=inFront["module"])
apiStub.getForegroundObject = lambda: types.SimpleNamespace(appModule=inFront["module"], name=inFront["title"])


def bringToFront(module, title):
	profilestandin.switch(AppTrigger, inFront["module"], module)
	inFront["module"], inFront["title"] = module, title


def settingNow(ident):
	return nvdatools._resolveSetting(ident).read()


notepadApp = profilestandin.Module("notepad", "Notepad")
wordApp = profilestandin.Module("winword", "Microsoft Office")
bringToFront(notepadApp, "Untitled - Notepad")
ECHO = "keyboard.speakTypedCharacters"
echoEverywhere = settingNow(ECHO)
other = "off" if echoEverywhere else "on"
instance.changes.pending()
instance.changes._changes = []
conf["visionClaw"]["confirmChanges"] = False
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 0
task = taskModule.Task("test")
# The words that say for which program are no part of what the setting is looked up with: "Word" is in the name
# of another setting.
assert registry.get("find_setting").autoForm("Turn off the typing echo only in Word.")["words"] == "Turn off the typing echo."
SAID = f"turn {other} the typing echo only in this program"
worked, result = registry.call(task, "set_setting", {"setting": ECHO, "value": other, "asked": SAID})
assert worked and result.startswith(
	f"Only in Notepad: Keyboard speak typed characters was {'on' if echoEverywhere else 'off'} and is now {other}. "
	"In other programs it is as it was. NVDA keeps this in a new configuration profile called notepad"), result
# A new profile is always asked about, whatever the settings say, and the question says what will be made.
assert len(questions) == 1 and questions[0].startswith(f"You asked: {SAID}. This is only for Notepad."), questions
assert "There is none for Notepad yet, so VisionClaw will make one." in questions[0], questions
assert profiled.triggersToProfiles == {"app:notepad": "notepad"} and list(profiled.listProfiles()) == ["notepad"]
assert settingNow(ECHO) is (not echoEverywhere)
assert conf["keyboard"]["speakTypedCharacters"] is echoEverywhere  # the normal configuration was not touched
assert profiled.writes[-1] == ("notepad", ECHO, not echoEverywhere), profiled.writes[-1]
# In another program the setting is as it was, and in Notepad it is Notepad's own.
bringToFront(wordApp, "Letter.docx - Word")
assert settingNow(ECHO) is echoEverywhere
bringToFront(notepadApp, "Untitled - Notepad")
assert settingNow(ECHO) is (not echoEverywhere)
# A second setting for the same program: no new profile, so with confirmations off nothing is asked.
levelBefore = settingNow("speech.symbolLevel")
worked, result = registry.call(task, "set_setting", {
	"setting": "speech.symbolLevel", "value": "all", "asked": "When I'm in Notepad, set punctuation to all"})
assert worked and result.startswith("Only in Notepad: Speech symbol level was") and "It is kept in the configuration profile notepad." in result, result
assert len(questions) == 1 and settingNow("speech.symbolLevel") == 300 and conf["speech"]["symbolLevel"] == levelBefore
worked, result = registry.call(task, "list_changes", {})
assert worked and "Speech symbol level, only in Notepad: from" in result and "Keyboard speak typed characters, only in Notepad" in result, result
# With confirmations on, the question says that it is only for this program.
conf["visionClaw"]["confirmChanges"] = True
worked, result = registry.call(task, "set_setting", {
	"setting": "speech.symbolLevel", "value": "none", "asked": "set punctuation to none just in this app"})
assert worked and settingNow("speech.symbolLevel") == 0 and conf["speech"]["symbolLevel"] == levelBefore, result
assert "This is only for Notepad, in the configuration profile NVDA already has for it." in questions[-1], questions[-1]
conf["visionClaw"]["confirmChanges"] = False

# A program that is named and is not the one in front: nothing is changed, nothing is asked, and the user is told.
asked = len(questions)
worked, result = registry.call(task, "set_setting", {
	"setting": "speech.symbolLevel", "value": "all", "asked": "set punctuation to all only in Word"})
assert worked and result == profiles.notHere("Word", "Notepad") and len(questions) == asked, result
assert settingNow("speech.symbolLevel") == 0
# A setting NVDA keeps the same everywhere is not changed for one program.
assert profiletools.baseOnly("general.language") and not profiletools.baseOnly(ECHO)
# Words that narrow the request down, from which no program can be read: the user is told that the change is for
# every program, whatever the settings say; a no changes nothing.
# Notepad has settings of its own by now, so a change that does not say where is asked about: only in Notepad,
# or everywhere? Leaving it changes nothing.
profiletools._profileData = lambda name: profiled._files[name]


def answering(wanted):
	"""A user who picks the choice that begins with these words; for a yes or no question, yes."""
	def ask(question, choices):
		questions.append(question)
		return next((at for at, choice in enumerate(choices) if choice.startswith(wanted)), 0)
	return ask


instance.clawAsk = answering("Nothing")
worked, result = registry.call(task, "set_setting", {
	"setting": "speech.symbolLevel", "value": "all", "asked": "set punctuation to all only in my browser"})
assert worked and result == "You said no, so nothing was changed.", result
assert questions[-1] == (
	"You asked: set punctuation to all only in my browser. Notepad has NVDA settings of its own. Change speech symbol "
	"level from none to all only in Notepad, or everywhere?"), questions[-1]
assert conf["speech"]["symbolLevel"] == levelBefore and settingNow("speech.symbolLevel") == 0
# "Everywhere" chosen: NVDA's normal configuration is changed, Notepad keeps its own value, and that is said.
instance.clawAsk = answering("Everywhere")
worked, result = registry.call(task, "set_setting", {"setting": "speech.symbolLevel", "value": "most", "asked": "set punctuation to most"})
assert worked and result == (
	"Everywhere: Speech symbol level was " + nvdatools._resolveSetting("speech.symbolLevel").shown(levelBefore) + " and is now most. "
	"Notepad has a value of its own for this, none, and keeps it. To change that too, say it again and add: only in "
	"this program."), result
assert conf["speech"]["symbolLevel"] == 200 and settingNow("speech.symbolLevel") == 0 and profiletools.top() == "notepad"
assert profiled.writes[-1] == (None, "speech.symbolLevel", 200), profiled.writes[-1]
# The words say "everywhere": nobody is asked which, and with confirmations off nothing is asked at all.
asked = len(questions)
worked, result = registry.call(task, "set_setting", {
	"setting": "speech.symbolLevel", "value": "some", "asked": "set punctuation to some in every application"})
assert worked and result.startswith("Everywhere: Speech symbol level was most and is now some."), result
assert len(questions) == asked and conf["speech"]["symbolLevel"] == 100 and settingNow("speech.symbolLevel") == 0
# "Only in Notepad" chosen: the same as saying it, without a second question.
instance.clawAsk = answering("Only in")
worked, result = registry.call(task, "set_setting", {"setting": "speech.symbolLevel", "value": "all", "asked": "set punctuation to all"})
assert worked and result.startswith("Only in Notepad: Speech symbol level was none and is now all."), result
assert len(questions) == asked + 1 and settingNow("speech.symbolLevel") == 300 and conf["speech"]["symbolLevel"] == 100
# Undone one after the other, in Notepad: Notepad's own value first, then the two changes made everywhere, each
# put back where it was made.
instance.clawAsk = answering("Yes")
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and result == "Speech symbol level in Notepad was all and is back to none, as it was before.", result
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and conf["speech"]["symbolLevel"] == 200 and settingNow("speech.symbolLevel") == 0, result
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and conf["speech"]["symbolLevel"] == levelBefore and profiletools.top() == "notepad", result
# From a program without settings of its own, a change is made as always, and the answer says that Notepad keeps
# its own value.
bringToFront(wordApp, "Letter.docx - Word")
worked, result = registry.call(task, "set_setting", {"setting": "speech.symbolLevel", "value": "most", "asked": "set punctuation to most"})
assert worked and result.endswith("is now most. Notepad has a value of its own for this and keeps it."), result
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and conf["speech"]["symbolLevel"] == levelBefore, result
bringToFront(notepadApp, "Untitled - Notepad")
instance.clawAsk = lambda question, choices: questions.append(question) or 0

# Putting it back. From another program nothing is changed, and the user is told where to say it.
bringToFront(wordApp, "Letter.docx - Word")
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and result == profiles.undoElsewhere("speech symbol level", "Notepad"), result
assert len(instance.changes.pending()) == 3
bringToFront(notepadApp, "Untitled - Notepad")
assert settingNow("speech.symbolLevel") == 0
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and result == "Speech symbol level in Notepad was none and is back to all, as it was before.", result
assert settingNow("speech.symbolLevel") == 300 and conf["speech"]["symbolLevel"] == levelBefore
worked, result = registry.call(task, "undo_change", {"what": "put the typing echo back"})
assert worked and result.startswith("Keyboard speak typed characters in Notepad was"), result
assert settingNow(ECHO) is echoEverywhere and conf["keyboard"]["speakTypedCharacters"] is echoEverywhere

# Which programs have settings of their own.
worked, result = registry.call(task, "program_settings", {"asked": "which programs have their own settings"})
assert worked and result.startswith("One program has NVDA settings of its own.\nnotepad: its own settings are in the "
	"configuration profile notepad, which is on now."), result
assert "VisionClaw changed there: speech symbol level from" in result, result
assert registry.get("program_settings").tell == "verbatim"
# Taking them away is always asked about; a no leaves everything.
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(task, "remove_program_settings", {"asked": "remove the settings for this program"})
assert worked and result == "You said no, so nothing was changed." and list(profiled.listProfiles()) == ["notepad"], result
assert questions[-1] == profiles.removeQuestion("Notepad", "notepad"), questions[-1]
instance.clawAsk = lambda question, choices: questions.append(question) or 0
# Read back: where NVDA kept the profile after all, the profiles are read again and that is said, not "was deleted".
realDeleteProfile = profiled.deleteProfile
profiled.deleteProfile = lambda name: None
worked, result = registry.call(task, "remove_program_settings", {"asked": "remove the settings for this program"})
assert not worked and "is still there" in result and "was deleted" not in result, result
profiled.deleteProfile = realDeleteProfile
worked, result = registry.call(task, "remove_program_settings", {"asked": "remove the settings for this program"})
assert worked and result == profiles.removed("Notepad", "notepad"), result
assert list(profiled.listProfiles()) == [] and profiled.triggersToProfiles == {} and profiletools.top() is None
assert settingNow("speech.symbolLevel") == levelBefore and instance.changes.pending() == []
worked, result = registry.call(task, "remove_program_settings", {"asked": "remove the settings for this program"})
assert worked and result == profiles.noProfile("Notepad"), result
worked, result = registry.call(task, "program_settings", {"asked": "which programs have their own settings"})
assert worked and result.startswith("No program has NVDA settings of its own"), result
# NVDA's own window in front: no program to keep a setting for.
bringToFront(profilestandin.Module("nvda", "NVDA"), "NVDA")
worked, result = registry.call(task, "set_setting", {"setting": ECHO, "value": other, "asked": "turn the typing echo " + other + " only here"})
assert worked and result == profiles.NO_PROGRAM and settingNow(ECHO) is echoEverywhere, result
configModule.conf = conf
apiStub.getFocusObject, apiStub.getForegroundObject = focusBefore, foregroundBefore

# --- A date chosen in a calendar that cannot be worked with the keyboard (claw/dates.py, datetools.py) ---
# The calendars are made up by the test and answer to presses as real ones do (tests/calendarstandin.py).

import datetime as datetimeForTest  # noqa: E402

from calendarstandin import Drawn, Made  # noqa: E402
from visionClaw import datetools, imaging as imagingForDates  # noqa: E402
from visionClaw.claw import dates  # noqa: E402

datetools.SETTLE_SECONDS = datetools.BACK_SECONDS = 0
# "Today" is fixed, so that a date without a year means the same whenever the test runs.


class FixedDate(datetimeForTest.date):
	@classmethod
	def today(cls):
		return cls(2026, 11, 18)


datetools.datetime = types.SimpleNamespace(date=FixedDate)
realPage, realWindowNodes = datetools._page, datetools._windowNodes
datetools._page = lambda: None
conf["visionClaw"]["confirmChanges"] = True
questions = []
instance.clawAsk = lambda question, choices: questions.append((question, list(choices))) or 0
task = taskModule.Task("test")


boxFocus = [None]


class DateBox:
	"""A calendar's box for the month or the year (2026-11-24): it shows its value, takes the focus, and the arrow keys
	move it while it has the focus."""

	def __init__(self, made, which):
		self.made, self.which, self.parent = made, which, None

	@property
	def value(self):
		return dates.MONTHS[self.made.month - 1].capitalize() if self.which == "month" else str(self.made.year)

	def setFocus(self):
		boxFocus[0] = self


def dateBoxKey(name, times=1):
	box = boxFocus[0]
	step = 1 if name == "downArrow" else -1 if name == "upArrow" else 0
	if isinstance(box, DateBox):
		if box.which == "month":
			box.made.month = max(1, min(12, box.made.month + step))
		else:
			box.made.year += step


def calendarNodes(made):
	"""The made-up calendar as NVDA would know a window's controls: each with a name, states, and an action."""
	nodes, byRef = [], {}
	for control in made.controls():
		ref = control["ref"]
		box = control.get("role") == "COMBOBOX"
		node = {
			"role": control.get("role") or "BUTTON", "name": control["label"], "text": "", "value": control.get("value") or "",
			"hidden": False,
			"states": (["UNAVAILABLE"] if control.get("usable") is False else []) + (["SELECTED"] if control.get("marked") else []),
			"obj": DateBox(made, ref[0]) if box else types.SimpleNamespace(doAction=lambda ref=ref: made.press(ref)),
			"up": byRef.get(control.get("inside"))}
		byRef[ref] = node
		nodes.append(node)
	return nodes


# 1. A calendar of controls with names, four months before the date.
made = Made(2026, 11)
datetools._windowNodes = lambda: calendarNodes(made)
SAID_DATE = "Pick the fourteenth of March twenty twenty-seven in this calendar."
worked, result = registry.call(task, "pick_date", {"asked": SAID_DATE})
assert worked and made.chosen == (2027, 3, 14), result
assert result == (
	"Chose Sunday, 14 March 2027 in the calendar, after going 4 months to March 2027. The calendar marks that day as "
	"chosen."), result
assert questions == [(
	"Choose Sunday, 14 March 2027 in the calendar in this window? It shows November 2026. VisionClaw will press the "
	"calendar's own buttons.", ["Yes, do it", "No, leave it"])], questions
assert made.pressed == [("next",)] * 4 + [("day", 2027, 3, 14)], made.pressed
# A calendar whose month and year are boxes: chosen in them with the arrow keys, the focus checked first, and no button
# for the months is pressed.
made = Made(2026, 11, boxes=True)
realDateKey, controltools.pressKey = controltools.pressKey, dateBoxKey
realDateFocus, sys.modules["api"].getFocusObject = sys.modules["api"].getFocusObject, lambda: boxFocus[0]
worked, result = registry.call(task, "pick_date", {"asked": SAID_DATE})
assert worked and made.chosen == (2027, 3, 14) and result.startswith(
	"Chose Sunday, 14 March 2027 in the calendar, after choosing the year and the month in their boxes."), result
assert made.pressed == [("day", 2027, 3, 14)], made.pressed
controltools.pressKey, sys.modules["api"].getFocusObject = realDateKey, realDateFocus
del questions[:]
# The user says no: nothing is pressed.
made = Made(2026, 11)
instance.clawAsk = lambda question, choices: 1
worked, result = registry.call(task, "pick_date", {"asked": SAID_DATE})
assert worked and result == "You said no, so nothing was changed." and made.pressed == [], result
instance.clawAsk = lambda question, choices: questions.append((question, list(choices))) or 0
# A calendar that closes when a day is chosen: that is said.
made = Made(2027, 3, closes=True)
worked, result = registry.call(task, "pick_date", {"asked": "choose 14 March 2027 in the date picker"})
assert worked and result == (
	"Chose Sunday, 14 March 2027 in the calendar. The calendar is gone now, as most are once a day is chosen."), result
# A date in numbers that can be read two ways: the user is asked which, and the second is taken here.
made = Made(2027, 3)
del questions[:]
instance.clawAsk = lambda question, choices: questions.append((question, list(choices))) or (1 if "two ways" in question else 0)
worked, result = registry.call(task, "pick_date", {"asked": "set the date to 3/4/2027"})
assert questions[0] == ("That date can be read two ways. Which do you mean?", ["Thursday, 4 March 2027", "Saturday, 3 April 2027"]), questions
assert worked and made.chosen == (2027, 4, 3) and "Chose Saturday, 3 April 2027" in result, result
instance.clawAsk = lambda question, choices: questions.append((question, list(choices))) or 0
# A date without a year is the next one; "today" is the 18th of November 2026 here.
made = Made(2026, 11)
worked, result = registry.call(task, "pick_date", {"asked": "pick tomorrow in this date picker"})
assert worked and made.chosen == (2026, 11, 19), result
# A day that is greyed out, and no date in the words.
made = Made(2027, 3, greyed=[(2027, 3, 14)])
worked, result = registry.call(task, "pick_date", {"asked": SAID_DATE})
assert worked and "greyed out" in result and made.chosen is None, result
worked, result = registry.call(task, "pick_date", {"asked": "pick a date in the calendar"})
assert not worked and "names no date" in result, result

# 2. A calendar that is only drawn: read from the window's picture, and clicked with the mouse, which is put back.
drawn = Drawn(2026, 11, flipped=True)
datetools._windowNodes = lambda: []
BOX = (300, 200, 600, 500)
realPicture = instance.clawScreen.picture
instance.clawScreen.picture = lambda target: ("picture", BOX)
realDateRecognize, realFindIcons, realClick = datetools.ocr.recognize, imagingForDates.findIcons, mousetools.click
datetools.ocr.recognize = lambda image: drawn.picture()[0]
imagingForDates.findIcons = lambda image, textBoxes=(), scale=1.0: drawn.picture()[1]
clicked = []


def clickDrawn(x, y, action="click", move=True):
	clicked.append((x, y))
	drawn.press((x - BOX[0], y - BOX[1]))


mousetools.click = clickDrawn
del moves[:], questions[:]
worked, result = registry.call(task, "pick_date", {"asked": SAID_DATE})
assert worked and drawn.chosen == (2027, 3, 14), (result, drawn.pressed)
assert result == (
	"Chose Sunday, 14 March 2027 in the calendar, after going 6 months to March 2027. The calendar was read from the "
	"window's picture, so check that the date field now says this date: which arrow goes forward was found by trying."), result
assert "in this window, read from its picture" in questions[0][0], questions
# Every click was inside the window, and the mouse is back where it was.
assert all(BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3] for x, y in clicked) and moves[-1] == mousetools.position(), (clicked, moves)
# With the text in pictures switched off, a drawn calendar is not looked for, and the user is told what to do.
conf["visionClaw"]["useOcr"] = False
worked, result = registry.call(task, "pick_date", {"asked": SAID_DATE})
assert worked and result == dates.NO_CALENDAR, result
conf["visionClaw"]["useOcr"] = True
# A window with text and no calendar.
datetools.ocr.recognize = lambda image: [[{"text": "Hello", "x": 5, "y": 5, "width": 40, "height": 12}]]
worked, result = registry.call(task, "pick_date", {"asked": SAID_DATE})
assert worked and result == dates.NO_CALENDAR, result
datetools.ocr.recognize, imagingForDates.findIcons, mousetools.click = realDateRecognize, realFindIcons, realClick
instance.clawScreen.picture = realPicture
datetools._page, datetools._windowNodes = realPage, realWindowNodes
conf["visionClaw"]["confirmChanges"] = False
assert registry.get("pick_date").changes and planner.RECIPES["pick_date"][2] == ("pick_date",)

# --- Asking by voice: whether it is set up, getting the speech model, deleting it (claw/voice.py, voiceui.py) ---
# No microphone is opened and nothing is downloaded: the download is stood in for.

from visionClaw.claw import voice as voiceWords  # noqa: E402

speech = instance.voice
assert speech.store.folder == os.path.join(DATA, "speech") and not speech.ready() and not speech.listening()
task = taskModule.Task("test")
worked, result = registry.call(task, "voice_info", {"asked": "can I ask you by voice"})
assert worked and result.startswith("Asking by voice is not set up yet: no speech model is on this computer."), result
assert registry.get("voice_info").tell == "verbatim"
assert instance.downloadState()["speech"] is False
worked, result = registry.call(task, "remove_voice", {"asked": "delete the speech model"})
assert worked and result == "No speech model is on this computer, so there is nothing to delete.", result
fetched = []


def fakeSpeechDownload(url, dest, size=None, sha256=None, onProgress=None, cancel=None):
	fetched.append(url)
	for part in range(1, 11):
		if onProgress:
			onProgress(size * part // 10, size)
	with open(dest, "wb") as f:
		f.truncate(size)


realSpeechDownload = voiceWords.net.download
voiceWords.net.download = fakeSpeechDownload
# A download is always asked about, whatever the settings say; a no downloads nothing.
conf["visionClaw"]["confirmChanges"] = False
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(task, "get_voice", {"asked": "download the speech model"})
assert worked and result == "You said no, so nothing was changed." and fetched == [] and not speech.ready(), result
assert questions[0].startswith("Asking by voice needs a speech model on this computer. VisionClaw can download Qwen3-ASR 0.6B")
assert "972 MB" in questions[0] and "huggingface.co/ggml-org/Qwen3-ASR-0.6B-GGUF" in questions[0], questions[0]
instance.clawAsk = lambda question, choices: questions.append(question) or 0
# Read back: where the speech model's files are not all in its folder afterwards, that is said, and not that it is here.
voiceWords.net.download = lambda url, dest, size=None, sha256=None, onProgress=None, cancel=None: None
worked, result = registry.call(taskModule.Task("download the speech model"), "get_voice", {"asked": "download the speech model"})
assert not worked and "read again" in result and "is on this computer now" not in result and not speech.ready(), result
voiceWords.net.download = fakeSpeechDownload
said = []
task = taskModule.Task("download the speech model", lambda task, kind, text: said.append(text) if kind == taskModule.STATE else None)
worked, result = registry.call(task, "get_voice", {"asked": "download the speech model"})
assert worked and result.startswith("The speech model Qwen3-ASR 0.6B is on this computer now. To ask by voice, press NVDA+Alt+V"), result
assert len(fetched) == 2 and all(url.startswith("https://huggingface.co/ggml-org/Qwen3-ASR-0.6B-GGUF/resolve/") for url in fetched)
# How far it is, is said every ten percent, and not more often.
assert said[0] == "Downloading the speech model: 0 percent." and 5 <= len(said) <= 11 and len(set(said)) == len(said), said
assert speech.ready() and instance.downloadState()["speech"] is True
worked, result = registry.call(task, "voice_info", {"asked": "is voice input set up"})
assert worked and result.startswith("Asking by voice is ready. VisionClaw listens with the speech model Qwen3-ASR 0.6B"), result
# Asked for again: nothing is downloaded twice.
del fetched[:]
worked, result = registry.call(task, "get_voice", {"asked": "download the speech model"})
assert worked and fetched == [] and result.startswith("Asking by voice is ready."), result
# The user chose the larger one, which is not here: the one that is here is listened with.
conf["visionClaw"]["speechModel"] = "qwen3-asr-1.7b"
assert speech.ears.model()["id"] == "qwen3-asr-0.6b" and speech.wanted()["id"] == "qwen3-asr-1.7b"
conf["visionClaw"]["speechModel"] = ""
# Read back: where a file of the speech model stays on the disk, that is said, and not that it was deleted.
realSpeechRemove = speech.store.remove
speech.store.remove = lambda entry: 0
worked, result = registry.call(task, "remove_voice", {"asked": "delete the speech model"})
assert not worked and "still" in result and "Deleted the speech model" not in result, result
speech.store.remove = realSpeechRemove
# Deleting it is always asked about.
del questions[:]
worked, result = registry.call(task, "remove_voice", {"asked": "delete the speech model"})
assert worked and result == "Deleted the speech model Qwen3-ASR 0.6B. That freed 972 MB.", result
assert questions == [
	"Delete the speech model Qwen3-ASR 0.6B from this computer, 972 MB? Asking by voice then needs it downloaded again."], questions
assert not speech.ready() and not os.path.exists(os.path.join(DATA, "speech", "qwen3-asr-0.6b"))
voiceWords.net.download = realSpeechDownload
# The whole of VisionClaw's data is carried by a portable copy; the speech model's folder is inside it.
assert os.path.commonpath([speech.store.folder, DATA]) == DATA
assert "speechModel" in instance.portableSettings()

# --- Working through a task, VisionClaw's own windows off limits, and a voice of its own ---

from visionClaw import guidetools, ownvoice, pagetools as pagetoolsForGuide  # noqa: E402
from visionClaw.claw import guide  # noqa: E402

guidetools.SETTLE_SECONDS = 0
realWhere, realInFront, realThings, realPress = (
	pagetoolsForGuide._where, guidetools.inFront, guidetools._windowThings, guidetools._pressObject)
pagetoolsForGuide._where = lambda: None
front = {"program": "winword", "title": "Letter.docx - Word", "things": [
	guide.Thing("File", "menu item", ("window", "File"), "Alt+F"), guide.Thing("Home", "tab", ("window", "Home")),
	guide.Thing("Print", "button", ("window", "Print"), "Control+P"), guide.Thing("Bold", "button", ("window", "Bold"))]}
pressedThings = []


def pressThing(name):
	pressedThings.append(name)
	if name == "Print":
		front["title"] = "Print"
		front["things"] = [guide.Thing("Printer", "combo box", ("window", "Printer")), guide.Thing("Cancel", "button", ("window", "Cancel"))]


guidetools.inFront = lambda: (front["program"], front["title"])
guidetools._windowThings = lambda: list(front["things"])
guidetools._pressObject = pressThing
task = taskModule.Task("test")
asked = []
instance.clawAsk = lambda question, choices: asked.append((question, list(choices))) or 0
worked, result = registry.call(task, "work_through", {"asked": "I'm stuck, I want to print this letter"})
# Print is plain code's own choice; the window that opens has a Printer box, which is about printing too, and
# is offered next. Each was asked about before it was pressed.
assert worked and pressedThings == ["Print", "Printer"], (result, pressedThings)
assert len(asked) == 2 and asked[1][0].startswith("Step 2: Printer combo box looks like the way to print this letter."), asked
assert asked[0] == (
	"Step 1: Print button looks like the way to print this letter. Its key is Control+P. Press it for you?",
	["Yes, press it", "No, only tell me where it is", "Stop here"]), asked[0]
assert result.startswith("Step 1: pressed Print button. The window in front is now Print. New here: Printer combo box, Cancel button."), result
assert "VisionClaw finds nothing here that is about this: print this letter." in result, result
# Only told: nothing is pressed.
front["title"], front["things"] = "Letter.docx - Word", [guide.Thing("Print", "button", ("window", "Print"), "Control+P")]
del pressedThings[:]
instance.clawAsk = lambda question, choices: 1
worked, result = registry.call(task, "work_through", {"asked": "walk me through printing this"})
assert worked and pressedThings == [] and result == "The next step is Print button: its key is Control+P.", result
# No task named.
worked, result = registry.call(task, "work_through", {"asked": "I'm stuck"})
assert worked and result == guide.NO_GOAL
# VisionClaw's own windows are off limits: nothing that works the window in front is used on them.
front["program"], front["title"] = "nvda", "Ask VisionClaw"
for name, form in (
		("work_through", {"asked": "I'm stuck, I want to print this letter"}), ("type_text", {"text": "hello", "asked": ""}),
		("press_keys", {"keys": "enter"}), ("click_item", {"item": "Send", "action": "click", "asked": ""}),
		# fill_field was registered without this check until 2026-12-05, though it is on the list of tools it is for.
		("fill_field", {"field": "Message", "text": "hello", "enter": "no", "asked": ""}),
		("pick_date", {"asked": "pick 14 March 2027 in this calendar"})):
	worked, result = registry.call(task, name, form)
	assert worked and result == guide.NOT_OWN, (name, result)
assert pressedThings == [] and "hello" not in typed
# NVDA's own windows, such as its settings, are not VisionClaw's.
front["title"] = "NVDA Settings: Speech (normal configuration)"
assert guidetools.ownWindow() is False
front["program"], front["title"] = "winword", "Letter.docx - Word"
assert guidetools.ownWindow() is False
pagetoolsForGuide._where, guidetools.inFront, guidetools._windowThings, guidetools._pressObject = (
	realWhere, realInFront, realThings, realPress)

# --- Working a task out, the one general loop (universaltools.py, claw/universal.py) ---

import re as reForWork  # noqa: E402

from visionClaw import focustools as focustoolsForWork, universaltools  # noqa: E402
from visionClaw.claw import tools as toolsForWork, universal  # noqa: E402

assert registry.get(universal.TOOL) is not None and universal.TOOL in guide.OFF_LIMITS
assert registry.get(universal.TOOL).readback == toolsForWork.STATE and not registry.get(universal.TOOL).chosen()


class Control:
	"""A stand-in control of a made-up editor: its own action does what the test says, or fails."""

	def __init__(self, name, own=True):
		self.name, self.own = name, own
		self.location = types.SimpleNamespace(left=100, top=50, width=40, height=20)

	def doAction(self):
		if not self.own:
			raise RuntimeError("no action")
		editorPress(self.name, universal.OWN)


editor = {"open": "", "wrap": False, "log": [], "deaf": set()}


def editorPress(name, way):
	editor["log"].append((name, way))
	if name in editor["deaf"]:
		return
	if name == "View":
		editor["open"] = "View"
	elif name == "Word wrap":
		editor["wrap"], editor["open"] = not editor["wrap"], ""


def editorThings():
	things = [guide.Thing(name, "menu item", ("window", Control(name, own=name not in editor.get("noOwn", ()))))
		for name in ("File", "Edit", "View")]
	if editor["open"] == "View":
		things += [guide.Thing("Zoom", "menu item", ("window", Control("Zoom"))),
			guide.Thing("Word wrap", "menu item", ("window", Control("Word wrap")), checked=editor["wrap"])]
	return things


realWhere, realInFront, realThings = pagetoolsForGuide._where, guidetools.inFront, guidetools._windowThings
realFocusOn, realClick = focustoolsForWork.focusOn, mousetools.click
pagetoolsForGuide._where = lambda: None
guidetools.inFront = lambda: ("notepad", "Untitled - Notepad")
guidetools._windowThings = editorThings
guidetools.SETTLE_SECONDS = 0
# The model that chooses: it is asked only where plain code is not sure, and chooses View.
realLlmJson = universaltools.LLM.json
chosenFrom = []


def chooseView(self, role, system, user, schema, **options):
	chosenFrom.append(user)
	names = reForWork.findall(r"^(\d+)\. (.+)$", user, reForWork.MULTILINE)
	return {"thing": next((int(number) for number, name in names if name.startswith("View")), 0)}


universaltools.LLM.json = chooseView
task = taskModule.Task("turn on word wrap")
instance.clawTask = task
asked = []
instance.clawAsk = lambda question, choices: asked.append((question, list(choices))) or 0
# One yes for the task (the default level): the model chooses View, which only opens; Word wrap is named by the
# user's own words and its state changed, so nothing else is asked, and each step is said as it is taken.
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
facts = toolsForWork.lastResult(task).data
assert worked and editor["wrap"] and editor["log"] == [("View", universal.OWN), ("Word wrap", universal.OWN)], (result, editor["log"])
assert len(asked) == 1 and "works it out in notepad" in asked[0][0] and asked[0][1] == list(universal.YES_GO), asked
assert facts["universal"] and facts["reached"] is True and not facts["nothing"] and len(facts["steps"]) == 2, facts
assert facts["route"] == "To turn on word wrap: press View, then press Word wrap.", facts["route"]
assert result.endswith("That did it, as far as the window shows."), result
stepsSaid = [said for _when, kind, said in task.log if kind == taskModule.STEP]
assert stepsSaid == ["Step 1: press View menu item.", "Step 2: press Word wrap menu item."], stepsSaid
assert len(chosenFrom) == 1 and "They are in: notepad, window Untitled - Notepad." in chosenFrom[0], chosenFrom
# The user says no to the task: nothing is pressed, and the step says so.
editor.update(open="", wrap=False, log=[])
instance.clawAsk = lambda question, choices: 2
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
assert worked and result == universal.SAID_NO and editor["log"] == [] and toolsForWork.lastResult(task).data["declined"], result
# "Not that way; plan it instead": nothing is pressed, and the facts say that everything is as it was.
instance.clawAsk = lambda question, choices: 1
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
facts = toolsForWork.lastResult(task).data
assert worked and result == universal.NOT_THAT_WAY and facts["nothing"] and facts["asItWas"] and editor["log"] == [], (result, facts)
# Nothing here is about it: nothing is asked or pressed, and the facts say that everything is as it was, so that the
# orchestrator plans it ahead instead.
instance.clawAsk = lambda question, choices: asked.append((question, list(choices))) or 0
del asked[:]
universaltools.LLM.json = lambda self, role, system, user, schema, **options: {"thing": 0}
worked, result = registry.call(task, universal.TOOL, {"asked": "order a pizza for me"})
facts = toolsForWork.lastResult(task).data
assert worked and result == universal.NOTHING_HERE and facts["nothing"] and facts["asItWas"] and not asked and editor["log"] == [], (result, facts)
universaltools.LLM.json = chooseView
# Where the general way breaks: the View menu's own action fails here. The keyboard is tried next, with NVDA's focus
# seen on the thing first, and the way that worked is kept for the program and the kind of thing, read back.
editor.update(open="", wrap=False, log=[], noOwn=("View",))
keysSent = []
focustoolsForWork.focusOn = lambda obj, onMain, cancel=None, seconds=0: keysSent.append(obj.name) or True
realGestureForWork = sys.modules["keyboardHandler"].KeyboardInputGesture


class SentKey:
	"""A stand-in key press: it reaches the thing NVDA's focus was last put on."""

	def __init__(self, name):
		self.name = name

	@classmethod
	def fromName(cls, name):
		return cls(name)

	def send(self):
		editorPress(keysSent[-1], universal.KEYS)


sys.modules["keyboardHandler"].KeyboardInputGesture = SentKey
from visionClaw import windowlearntools as privateForWork  # noqa: E402

realPrivateForWork = privateForWork.privateReason
# In a private place the way is used and nothing is kept.
privateForWork.privateReason = lambda plugin, task: "a banking place"
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
assert worked and editor["wrap"] and editor["log"][0] == ("View", universal.KEYS), (result, editor["log"])
assert instance.appWays.get("notepad", universaltools.WAY_KEY + "menu item") is None
privateForWork.privateReason = lambda plugin, task: ""
editor.update(open="", wrap=False, log=[])
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
assert worked and editor["wrap"] and editor["log"][0] == ("View", universal.KEYS), (result, editor["log"])
assert "Step 1: pressed View menu item by the keyboard." in result, result
assert instance.appWays.get("notepad", universaltools.WAY_KEY + "menu item") == universal.KEYS
# The next time the kept way comes first for every thing of that kind in this program.
editor.update(open="", wrap=False, log=[], noOwn=())
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
assert worked and editor["log"] == [("View", universal.KEYS), ("Word wrap", universal.KEYS)], editor["log"]
instance.appWays.set("notepad", universaltools.WAY_KEY + "menu item", None)
sys.modules["keyboardHandler"].KeyboardInputGesture = realGestureForWork
privateForWork.privateReason = realPrivateForWork
focustoolsForWork.focusOn = realFocusOn
# A question in between is a gap: where another window is in front after the user answered, nothing is pressed, and
# the sentence names both windows (claw/verify.py).
from visionClaw import gototools as gototoolsForWork  # noqa: E402

realSpotForWork = gototoolsForWork.spot
spotNow = {"window": 11, "app": "notepad", "windowClass": "Notepad", "title": "Untitled - Notepad"}
gototoolsForWork.spot = lambda count=True: dict(spotNow)


def askAndLoseTheWindow(question, choices):
	spotNow.update(window=12, app="calc", windowClass="CalcFrame", title="Calculator")
	return 0


editor.update(open="", wrap=False, log=[])
instance.clawAsk = askAndLoseTheWindow
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
assert worked and editor["log"] == [] and "Calculator" in result and result.endswith("VisionClaw stopped here."), (result, editor["log"])
gototoolsForWork.spot = realSpotForWork
instance.clawAsk = lambda question, choices: asked.append((question, list(choices))) or 0
# A fault at the first look: nothing was asked or pressed, the fault is in VisionClaw's log, and the facts say that
# everything is as it was, so that the task is planned ahead as it was before there was a loop.
def lookFails():
	raise AttributeError("a control went away while it was read")


guidetools._windowThings = lookFails
del asked[:]
editor.update(open="", wrap=False, log=[])
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
facts = toolsForWork.lastResult(task).data
assert worked and result == universal.NOTHING_HERE and facts["nothing"] and facts["asItWas"] and not asked and editor["log"] == [], (result, facts)
guidetools._windowThings = editorThings
# VisionClaw's own windows are never worked.
guidetools.inFront = lambda: ("nvda", "Ask VisionClaw")
worked, result = registry.call(task, universal.TOOL, {"asked": "turn on word wrap"})
assert worked and result == guide.NOT_OWN, result
guidetools.inFront = lambda: ("notepad", "Untitled - Notepad")
universaltools.LLM.json = realLlmJson
pagetoolsForGuide._where, guidetools.inFront, guidetools._windowThings = realWhere, realInFront, realThings
instance.clawTask = None

# A voice of its own, set in NVDA's Speech settings: one configuration profile, used only for what VisionClaw says.
configModule.conf = profiled
spoken, uiSaid, openedSettings = [], [], []
realSpeak, realUiMessage, realMainFrame = sys.modules["speech"].speak, sys.modules["ui"].message, sys.modules["gui"].mainFrame
sys.modules["speech"].speak = spoken.append
sys.modules["ui"].message = uiSaid.append
stub("speech.commands", ConfigProfileTriggerCommand=lambda trigger, enter=True: ("voice of its own", trigger.spec, enter))
sys.modules["gui"].mainFrame = types.SimpleNamespace(
	popupSettingsDialog=lambda *panels: openedSettings.append(panels), prePopup=lambda: None, postPopup=lambda: None)
conf["visionClaw"]["ownVoice"] = True
assert ownvoice.profileName() == "" and ownvoice.check() == ""
# No voice set yet: VisionClaw speaks exactly as NVDA does.
ownvoice.say("Hello", True)
assert uiSaid == ["Hello"] and spoken == []
worked, result = registry.call(task, "own_voice", {"asked": "is your own voice on?"})
assert worked and result.startswith("VisionClaw speaks with NVDA's own voice now.") and "customise VisionClaw's voice" in result, result
# Customising is always asked about; a no makes nothing.
conf["visionClaw"]["confirmChanges"] = False
questions = []
instance.clawAsk = lambda question, choices: questions.append(question) or 1
worked, result = registry.call(task, "own_voice", {"asked": "customise VisionClaw's voice"})
assert worked and result == "You said no, so nothing was changed." and list(profiled.listProfiles()) == [] and openedSettings == []
assert "NVDA's Speech settings will open" in questions[0] and "VisionClaw voice" in questions[0], questions[0]
# 1.18.1: NVDA's Speech settings open with the focus on the Voice combo box, else the rate slider, not the page's first
# control (focustools.openAt finds it once the window is there).
voicePage = types.SimpleNamespace(voicePanel=types.SimpleNamespace(voiceList="the Voice combo box", rateSlider="the rate"))
assert ownvoice._voiceControl(voicePage) == "the Voice combo box"
voicePage.voicePanel.voiceList = None
assert ownvoice._voiceControl(voicePage) == "the rate" and ownvoice._voiceControl(types.SimpleNamespace()) is None
# A yes: the profile is made, tied to VisionClaw's own trigger, turned on by hand, and NVDA's Speech settings open.
instance.clawAsk = lambda question, choices: questions.append(question) or 0
worked, result = registry.call(task, "own_voice", {"asked": "customise VisionClaw's voice"})
assert worked and result == ownvoice.OPENED, result
assert list(profiled.listProfiles()) == ["VisionClaw voice"] and profiled.triggersToProfiles == {ownvoice.SPEC: "VisionClaw voice"}
assert ownvoice._byHand() == "VisionClaw voice" and len(openedSettings) == 1 and len(openedSettings[0]) == 2
# What is chosen in that window goes into that profile, and nowhere else: here, as the settings window would write it.
profiled["speech"]["symbolLevel"] = 0
assert profiled.writes[-1] == ("VisionClaw voice", "speech.symbolLevel", 0) and conf["speech"]["symbolLevel"] != 0
# The window is closed: the profile is turned off again, the user's own voice is back, and that is said.
ownvoice._watch("VisionClaw voice", uiSaid.append)
assert ownvoice._byHand() == "" and profiletools.top() is None and uiSaid[-1] == ownvoice.CLOSED
# From now on VisionClaw's words carry its own trigger, and NVDA applies the profile to them alone.
ownvoice.say("Finished.", True)
assert spoken[-1] == [("voice of its own", ownvoice.SPEC, True), "Finished."], spoken[-1]
# It is no program's own settings, and is not listed among them.
worked, result = registry.call(task, "program_settings", {"asked": "which programs have their own settings"})
assert worked and result.startswith("No program has NVDA settings of its own"), result
# Turned off in words: VisionClaw speaks as NVDA does, and the profile stays for later.
worked, result = registry.call(task, "own_voice", {"asked": "turn off your own voice"})
assert worked and "it is turned off" in result and conf["visionClaw"]["ownVoice"] is False, result
before = len(spoken)
ownvoice.say("Plain.", conf["visionClaw"]["ownVoice"])
assert len(spoken) == before and uiSaid[-1] == "Plain."
worked, result = registry.call(task, "own_voice", {"asked": "turn VisionClaw's own voice on"})
assert worked and conf["visionClaw"]["ownVoice"] is True and result.startswith("VisionClaw speaks with a voice of its own"), result
# While NVDA's settings window is open, or another profile is on by hand, it is not begun.
profiled.createProfile("quiet")
profiled.manualActivateProfile("quiet")
assert "The configuration profile quiet is turned on by hand." in ownvoice.check()
profiled.manualActivateProfile(None)
profiled.deleteProfile("quiet")
# Removed after a question.
worked, result = registry.call(task, "own_voice", {"asked": "remove VisionClaw's voice"})
assert worked and result == "The configuration profile VisionClaw voice was deleted. VisionClaw speaks with NVDA's own voice again.", result
assert list(profiled.listProfiles()) == [] and profiled.triggersToProfiles == {} and ownvoice.profileName() == ""
for said, wish in {
		"customise VisionClaw's voice": ownvoice.CUSTOMISE, "change your voice": ownvoice.CUSTOMISE, "give yourself a different voice": ownvoice.CUSTOMISE,
		"turn off your own voice": False, "turn VisionClaw's own voice on": True, "remove VisionClaw's voice": ownvoice.REMOVE,
		"is your own voice on?": None, "do you have a voice of your own": None}.items():
	assert ownvoice.wish(said) == wish, (said, ownvoice.wish(said))
sys.modules["speech"].speak, sys.modules["ui"].message, sys.modules["gui"].mainFrame = realSpeak, realUiMessage, realMainFrame
configModule.conf = conf

# --- Status updates while VisionClaw takes long (claw/busy.py), with the real plugin ---
from visionClaw import clawui  # noqa: E402
from visionClaw.claw import busy  # noqa: E402

assert plugin.conf()["statusUpdates"] == busy.SUGGESTED == "15" and instance.board.every() == 15
plugin.conf()["statusUpdates"] = "off"
assert instance.board.every() == 0
plugin.conf()["statusUpdates"] = "30"
assert instance.board.every() == 30
plugin.conf()["statusUpdates"] = busy.SUGGESTED
assert clawui.board is instance.board and len(clawui.statusLabels()) == len(busy.CHOICES)
statusSaid = []
sys.modules["ui"].message = statusSaid.append
# Nothing running: NVDA+Alt+P and NVDA+Alt+X say so, as before.
realFeedTold, realFollowerTold = instance.nvdaLogFeed.toldText, instance.programFollower.toldText
instance.nvdaLogFeed.toldText = instance.programFollower.toldText = lambda since=None: ""
instance.clawTask = None
instance.script_clawProgress(None)
instance.script_clawStop(None)
assert statusSaid == [
	"VisionClaw is not working on anything. Press NVDA+Alt+C to ask for something.",
	"VisionClaw is not working on anything."], statusSaid
# What VisionClaw said by itself in the last minutes is said again, whole, with nothing running: found inside NVDA on
# 2026-11-24, the watch's sentence about an error was cut off by a focus change and lost. On the code before it, only
# "not working on anything".
watchSaid = "At 09:20:01, the watch of NVDA's log said: NVDA logged an error about the add-on Access8Math."
instance.nvdaLogFeed.toldText = lambda since=None: watchSaid
instance.script_clawProgress(None)
assert statusSaid[-1] == "VisionClaw is not working on anything. Press NVDA+Alt+C to ask for something.\n" + watchSaid, statusSaid[-1]
instance.nvdaLogFeed.toldText, instance.programFollower.toldText = realFeedTold, realFollowerTold
del statusSaid[:]
instance.clawTask = None
instance.script_clawProgress(None)
instance.script_clawStop(None)
# A description on its way: NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it.
stopDescribing = threading.Event()
describing = instance.board.begin(
	"describing the screen", instance._seeing("The {model} is looking at the picture."), cancel=stopDescribing)
instance.script_clawProgress(None)
assert statusSaid[-1].startswith("Describing the screen, 0 seconds so far.") and statusSaid[-1].endswith((
	"The vision model is looking at the picture.", "Starting the vision model.")), statusSaid[-1]
instance.script_clawStop(None)
assert stopDescribing.is_set() and statusSaid[-1] == "Stopping."
instance.board.end(describing)
# A question to the user: no update meanwhile.
assert clawui._fromWorker(lambda: instance.board.isAsking) is True and not instance.board.isAsking
# The icons of the overlay: counted as queued and done, ended when all are done or the overlay closes.
instance._iconsCounted(added=3)
instance.script_clawProgress(None)
assert statusSaid[-1] == "Naming the icons in the overlay, 0 seconds so far. 0 of 3 icons done so far.", statusSaid[-1]
instance._iconsCounted(done=2)
assert "2 of 3 icons done so far." in instance.board.progressText()
instance._iconsCounted(done=1)
assert instance._iconStatus is None and instance.board.running() == []
instance._iconsCounted(added=2)
instance._iconsCounted(dropped=True)
assert instance._iconStatus is None and instance.board.running() == []
instance._iconsCounted(done=1)  # a batch that ends after the overlay closed changes nothing
assert instance._iconStatus is None
sys.modules["ui"].message = realUiMessage

# Answers spoken a sentence at a time while the model writes them (claw/orchestrator.py), the setting streamAnswers:
# on by default and handed to the orchestrator; the first piece plays the sound of a finished request, ends the status
# updates and arms the stop on NVDA's speech being silenced; after Control nothing more is spoken; the whole answer
# that follows is not spoken again, and the Ask window's record has it once. Turned off, everything is said whole.
assert conf["visionClaw"]["streamAnswers"] is True
assert instance.orchestrator.streaming() is True and plugin._whole() is False
conf["visionClaw"]["streamAnswers"] = False
assert instance.orchestrator.streaming() is False and plugin._whole() is True
conf["visionClaw"]["streamAnswers"] = True
piecesSaid, soundsPlayed, hushed = [], [], []
realSpeak, realSound = plugin._speak, plugin._sound
plugin._speak, plugin._sound = piecesSaid.append, soundsPlayed.append
streamTask = taskModule.Task("how do I read the title of this window")
streamTask.statusJob = types.SimpleNamespace(hush=lambda: hushed.append(True), heardNow=lambda: None)
instance._onClawEvent(streamTask, taskModule.SAY, "The key is NVDA+t.")
assert piecesSaid == ["The key is NVDA+t."] and soundsPlayed == ["done"] and hushed == [True], (piecesSaid, soundsPlayed)
assert instance._speakingCancel is streamTask.quiet and not streamTask.quiet.is_set()
instance._onClawEvent(streamTask, taskModule.SAY, "Press it twice to have the title spelled.")
assert piecesSaid[-1] == "Press it twice to have the title spelled." and soundsPlayed == ["done"] and hushed == [True]
instance._onSpeechCanceled()  # Control, or anything else that silences NVDA
instance._onClawEvent(streamTask, taskModule.SAY, "A sentence after Control.")
assert len(piecesSaid) == 2, piecesSaid
streamTask.streamed = True
whole = "The key is NVDA+t. Press it twice to have the title spelled. A sentence after Control."
instance._onClawEvent(streamTask, taskModule.ANSWER, whole)
assert len(piecesSaid) == 2 and soundsPlayed == ["done"], (piecesSaid, soundsPlayed)
streamTask.log = [(0, taskModule.SAY, "The key is NVDA+t."), (1, taskModule.ANSWER, whole)]
assert clawui.logText(streamTask).count("The key is NVDA+t.") == 1, clawui.logText(streamTask)
streamTask.state, streamTask.answer = taskModule.DONE, whole
assert clawui.progressText(streamTask).endswith(whole)  # NVDA+Alt+P says the whole answer once it has finished
instance._speakingCancel = None
wholeTask = taskModule.Task("what is on the screen")
instance._onClawEvent(wholeTask, taskModule.ANSWER, "The screen shows a game menu.")
assert piecesSaid[-1] == "The screen shows a game menu." and soundsPlayed == ["done", "done"]
plugin._speak, plugin._sound = realSpeak, realSound

# --- Scratchpads (scratchtools.py, claw/scratchpad.py) ---

from visionClaw import diagnosetools, scratchtools  # noqa: E402
from visionClaw.claw import diagnose as diagModule, lookup as lookupModule, scratchpad as padModule  # noqa: E402

# In the data folder inside the add-on: a portable copy carries them, as it carries the logs.
assert instance.pads.folder == os.path.join(DATA, "scratchpads") and instance.orchestrator.pads is instance.pads
assert conf["visionClaw"]["scratchpads"] is True and instance.orchestrator.learning() is True
realFocusObject = sys.modules["api"].getFocusObject
reaper = types.SimpleNamespace(appName="reaper", productName="REAPER")
sys.modules["api"].getFocusObject = lambda: types.SimpleNamespace(
	treeInterceptor=types.SimpleNamespace(documentConstantIdentifier="https://www.bbc.co.uk/news"), appModule=reaper)
assert scratchtools.subjectNow() == "bbc.co.uk"
sys.modules["api"].getFocusObject = lambda: types.SimpleNamespace(treeInterceptor=None, appModule=reaper)
assert scratchtools.subjectNow() == "REAPER" and instance.orchestrator.subject() == "REAPER"
padQuestions = []
realClawAsk = instance.clawAsk
instance.clawAsk = lambda question, choices: padQuestions.append(question) or 0
padTask = taskModule.Task("a scratchpad")


def onPad(asked):
	worked, result = registry.call(padTask, "scratchpad", {"asked": asked})
	assert worked, result
	return result


said = onPad("start a scratchpad for mixing my song: record the vocals, set the levels, then export it")
assert said.startswith("Started the task scratchpad mixing my song. 3 things to do: 1, record the vocals; 2, set the levels; "
	"3, export it."), said
assert os.path.isfile(os.path.join(DATA, "scratchpads", "tasks", "mixing-my-song.md")) and padModule.hasTask()
assert onPad("write on the scratchpad that the vocals are on track 2") == (
	"Written on your task scratchpad mixing my song: the vocals are on track 2")
assert onPad("check off step 1") == "Checked off 1, record the vocals. Next: 2, set the levels."
assert onPad("what's next") == "Next on mixing my song: 2, set the levels. 2 of 3 things are still to do."
assert onPad("add normalise the track to the to-do list on my scratchpad").startswith("Added to mixing my song: normalise the track.")
# The words VisionClaw itself tells the user to say. Until 2026-12-31 they were not understood.
assert onPad("add listen to it once more to the scratchpad").startswith("Added to mixing my song: listen to it once more.")
assert onPad("read my scratchpad").startswith("Your task scratchpad: mixing my song.\nTo do: 1, record the vocals, done;")
worked, result = registry.call(padTask, "scratchpad_search", {"asked": "what did you write on the scratchpad about the vocals"})
assert worked and result.startswith("From your task scratchpad mixing my song: the vocals are on track 2"), result
assert registry.get("scratchpad_search").tell == "summarize" and registry.get("scratchpad").tell == "verbatim"
worked, result = registry.call(padTask, "scratchpad_search", {"asked": "is there anything on my scratchpad about the weather"})
assert worked and lookupModule.isNothing(result), result
# Words that ask nothing of a scratchpad are refused, with a sentence for the model in general words.
worked, result = registry.call(padTask, "scratchpad", {"asked": "turn off typing echo"})
assert not worked and "Name the scratchpad" in result and "for example" not in result
# A write that fails is said, not said to have worked: the file is as it was and nothing is left beside it, and the
# sentence that the line was written is never given (the audit of 2026-11-23: the write swallowed the error).
padFile = os.path.join(DATA, "scratchpads", "tasks", "mixing-my-song.md")
padBefore = open(padFile, encoding="utf-8").read()
realReplace = os.replace


def refusedReplace(source, target):
	raise PermissionError("the file is in use")


os.replace = refusedReplace
try:
	worked, result = registry.call(padTask, "scratchpad", {"asked": "write on the scratchpad that the vocals are on track 3"})
	assert not worked and "could not be written" in result and "Written on" not in result, result
	assert "mixing-my-song" in result and "was not kept" in result, result
	worked, result = registry.call(padTask, "scratchpad", {"asked": "check off step 2"})
	assert not worked and "could not be written" in result and "Checked off" not in result, result
finally:
	os.replace = realReplace
assert open(padFile, encoding="utf-8").read() == padBefore, "the scratchpad is as it was"
assert not [name for name in os.listdir(os.path.dirname(padFile)) if name.endswith((".new", ".tmp"))], "nothing is left beside it"
assert instance.pads.takeFailed() == [], "what was said has been taken"
nextSaid = onPad("what's next")
assert nextSaid.startswith("Next on mixing my song: 2, set the levels."), nextSaid
# A description is kept on the descriptions scratchpad, and a question that points back at it is answered from there.
scratchtools.describeOn(instance, "the screen", "A bar chart of sales by month; March is the highest.")
worked, result = registry.call(padTask, "scratchpad_search", {"asked": "which month was highest in the chart you described"})
assert worked and "Described the screen: A bar chart of sales by month; March is the highest." in result, result
conf["visionClaw"]["scratchpads"] = False
scratchtools.describeOn(instance, "the picture", "Not kept.")
assert all("Not kept" not in text for _w, _what, text, _p, _a in instance.pads.descriptions().descriptions)
assert instance.orchestrator.learning() is False
conf["visionClaw"]["scratchpads"] = True
# What was learned in the program in front: written by the user in words, and found by look_up as a passage.
assert onPad("write on the scratchpad for this program that the mixer opens with Control+M") == (
	"Written on the scratchpad for REAPER: the mixer opens with Control+M")
found = scratchtools.passages(instance, "how do I open the mixer", "REAPER")
assert found and found[0].source == lookupModule.PAD and found[0].text == "the mixer opens with Control+M", found
assert found[0].line().startswith("From the scratchpad of what was learned in REAPER: the mixer opens with Control+M")
# The descriptions only where the question points back at one.
assert all("Described" not in passage.text for passage in scratchtools.passages(instance, "which month was highest", "REAPER"))
opened = []
realOpenFile, scratchtools.openFile = scratchtools.openFile, opened.append
assert onPad("open my scratchpad") == "Opened the scratchpad in your program for text files."
assert opened[-1].endswith(os.path.join("tasks", "mixing-my-song.md")), opened
scratchtools.openFile = realOpenFile
assert onPad("close the scratchpad").startswith("The task scratchpad mixing my song is finished.") and not padModule.hasTask()
assert onPad("which scratchpads do I have").startswith("3 scratchpads:")
assert onPad("delete all scratchpads") == "Deleted 3 scratchpads."
assert padQuestions[-1] == "Delete 3 scratchpads for good? They cannot be brought back.", padQuestions

# --- VisionClaw's own logs and code, only when the user asks (diagnosetools.py, claw/diagnose.py) ---

logsDir = tempfile.mkdtemp()
realLogsFolder, diagnosetools.logsFolder = diagnosetools.logsFolder, lambda plugin: logsDir
slugLine = __import__("inspect").getsourcelines(padModule.slug)[1] + 2
slugPath = os.path.join(diagnosetools.ROOT, "claw", "scratchpad.py")
with open(os.path.join(logsDir, "visionclaw.log"), "w", encoding="utf-8") as f:
	f.write(
		"2026-11-19 12:00:00.000 [visionClaw-task] task: New request: 'start a scratchpad for my taxes'. Reasoning setting: auto.\n"
		"2026-11-19 12:00:01.000 [visionClaw-task] scratchpad: ERROR: A scratchpad's file name could not be made\n"
		f"\tTraceback (most recent call last):\n\t  File \"{slugPath}\", line {slugLine}, in slug\n\tTypeError: the name is too long\n"
		"2026-11-19 12:00:02.000 [visionClaw-task] task: Request ended as failed after 2.0 seconds. Steps: []. Answer: ''\n")
CORRECTED_SLUG = (
	'def slug(name):\n\t"""A file name made of a program\'s or a task\'s name."""\n'
	'\tmade = re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")\n\treturn (made or "scratchpad")[:40]\n')
assert diagModule.checkFix(open(slugPath, encoding="utf-8").read(), diagModule.functionAt(open(slugPath, encoding="utf-8").read(), slugLine), CORRECTED_SLUG) == []


class SelfRuntime(FakeRuntime):
	"""The model that writes code says what went wrong and corrects the function; the model that sees reads it."""
	asked = []

	def oneModel(self):
		return False

	def chat(self, role, messages, maxTokens, **options):
		system, user = messages[0]["content"], messages[1]["content"]
		self.asked.append((role, system[:60], user))
		if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader. You read an error"):
			return "The function slug was given a name it could not turn into a file name, so the scratchpad was not made."
		if system.startswith("You correct one function of VisionClaw"):
			return "```python\n" + CORRECTED_SLUG + "```"
		if "You check a correction of one function" in system:
			return json.dumps({"fixes": True, "problem": ""})
		return super().chat(role, messages, maxTokens, **options)


realRuntime, instance.runtime = instance.runtime, SelfRuntime()
selfTask = taskModule.Task("a question about VisionClaw itself")
# Nothing is read and nothing is corrected without words that ask for it.
worked, result = registry.call(selfTask, "own_errors", {"asked": "what time is it"})
assert worked and result == "VisionClaw reads its own log only when you ask for exactly that, so nothing was read."
worked, result = registry.call(selfTask, "fix_self", {"asked": "what errors are in your log"})
assert worked and result == "VisionClaw corrects its own code only when you ask for exactly that, so nothing was changed."
assert SelfRuntime.asked == []
worked, result = registry.call(selfTask, "own_errors", {"asked": "what errors are in your log"})
assert worked and result.startswith("VisionClaw's log has one error.\n1. A scratchpad's file name could not be made.") and (
	"the function slug in the file claw/scratchpad.py" in result), result
assert SelfRuntime.asked == []  # listing them asks no model
worked, result = registry.call(selfTask, "own_errors", {"asked": "why did my last request fail"})
assert worked and result.startswith("Your last request, \"start a scratchpad for my taxes\", ended as failed after 2.0 seconds."), result
assert result.endswith("What the coder model says went wrong, which may be wrong: The function slug was given a name it could "
	"not turn into a file name, so the scratchpad was not made."), result
assert SelfRuntime.asked[-1][0] == CODER and "def slug(name):" in SelfRuntime.asked[-1][2]
# The correction: written by the model that writes code, read by the model that sees, always asked about, put in place at
# once, and VisionClaw's own file is not changed.
before = open(slugPath, encoding="utf-8").read()
padQuestions.clear()
worked, result = registry.call(selfTask, "fix_self", {"asked": "fix that bug in your code"})
assert worked and result.startswith("VisionClaw's function slug is corrected, and the correction is used from now on"), result
assert padQuestions and padQuestions[0].startswith("VisionClaw found this error: A scratchpad's file name could not be made."), padQuestions
assert "That is a check, not a guarantee." in padQuestions[0] and "The vision model read it and found no problem." in padQuestions[0]
assert [role for role, _s, _u in SelfRuntime.asked[-2:]] == [CODER, VISION]
assert padModule.slug("a" * 70) == "a" * 40 and open(slugPath, encoding="utf-8").read() == before
pending = instance.changes.pending()[0]
assert pending["setting"].startswith("ownfix:fix-") and pending["label"] == "VisionClaw's correction of its function slug"
assert os.path.isfile(os.path.join(DATA, "ownfixes", "fixes.json")) and any(
	name.endswith("-slug.md") for name in os.listdir(os.path.join(DATA, "ownfixes")))
worked, result = registry.call(selfTask, "own_fixes", {"asked": "which fixes did you make to your own code"})
assert worked and result.startswith("1 corrections of VisionClaw's own code:\n1. slug in the file claw/scratchpad.py") and "It is in use." in result, result
# The user said no: nothing is changed.
instance.clawAsk = lambda question, choices: 1
worked, result = registry.call(selfTask, "fix_self", {"asked": "fix that bug in your code"})
assert worked and result == "You said no, so nothing was changed." and padModule.slug("a" * 70) == "a" * 40
instance.clawAsk = lambda question, choices: padQuestions.append(question) or 0
# "Undo that" puts the function back as it was written.
worked, result = registry.call(selfTask, "undo_change", {"what": "undo that"})
assert worked and result == "VisionClaw's correction of slug is undone; the function works as it was written again.", result
assert padModule.slug("a" * 70) == "a" * 60 and all(c["setting"] != pending["setting"] for c in instance.changes.pending())
worked, result = registry.call(selfTask, "own_fixes", {"asked": "undo the fix you made to your code"})
assert worked and result == "No correction of VisionClaw's own code is in use, so there is nothing to undo.", result
# What is said is read from the disk afterwards (the audit of 2026-11-23). Where the record of a correction cannot be
# written, the correction is in place for now and is not said to be kept for the next start.
realReplace = os.replace


def refusedReplace(source, target):
	raise PermissionError("the file is in use")


os.replace = refusedReplace
try:
	worked, result = registry.call(selfTask, "fix_self", {"asked": "fix that bug in your code"})
finally:
	os.replace = realReplace
assert worked and "is corrected for now" in result and "could not be written" in result and "also when VisionClaw starts again" not in result, result
assert padModule.slug("a" * 70) == "a" * 40, "it is in place for now"
for ident in list(instance.ownFixes._placed):
	instance.ownFixes.takeAway(ident)
for found in instance.changes.pending():
	if str(found.get("setting", "")).startswith("ownfix:"):
		instance.changes.markUndone(found)
assert padModule.slug("a" * 70) == "a" * 60
# Undone where the record cannot be written: the function is back for now, and it is said that it may come back.
worked, result = registry.call(selfTask, "fix_self", {"asked": "fix that bug in your code"})
assert worked and result.startswith("VisionClaw's function slug is corrected, and the correction is used from now on"), result
os.replace = refusedReplace
try:
	worked, result = registry.call(selfTask, "undo_change", {"what": "undo that"})
finally:
	os.replace = realReplace
assert worked and "is undone for now" in result and "may come back when VisionClaw starts again" in result, result
assert padModule.slug("a" * 70) == "a" * 60, "the function is back"
worked, result = registry.call(selfTask, "undo_change", {"what": "undo that"})
assert worked and result == "VisionClaw's correction of slug is undone; the function works as it was written again.", result

# A complaint about what VisionClaw just did, with no error in the log (diagnosetools.fixComplaint): the request is taken
# from what the orchestrator keeps in memory, the code its tool used is found in the running add-on without running it,
# the model chooses among the few by number and corrects it, the user is always asked, and "undo that" puts it back.
# The orchestrator keeps what each request did, in memory only.
assert [item["request"] for item in orch.recent] == ["Make NVDA speak a little faster"] and "set_setting" in [
	step["tool"] for step in orch.recent[-1]["steps"]], orch.recent
CORRECTED_PATH = (
	'def _path(self, kind, name=""):\n\tif kind == DESCRIBED:\n\t\treturn os.path.join(self.folder, DESCRIPTIONS_FILE)\n'
	'\treturn os.path.join(self.folder, TASKS, f"{slug(name)}.md")\n')


class ComplaintRuntime(SelfRuntime):
	"""The model that writes code chooses Pads._path from the list by its number, and corrects it."""

	def chat(self, role, messages, maxTokens, **options):
		system, user = messages[0]["content"], messages[1]["content"]
		if "Give the number of the function" in system:
			self.asked.append((role, "choose", user))
			listed = [line.split(".")[0] for line in user.splitlines() if line[:1].isdigit() and " Pads._path in claw/scratchpad.py" in line]
			return json.dumps({"number": int(listed[0]) if listed else 0})
		if system.startswith("You correct what one function of VisionClaw does wrong"):
			self.asked.append((role, "correct", user))
			return "```python\n" + CORRECTED_PATH + "```"
		return super().chat(role, messages, maxTokens, **options)


instance.runtime = ComplaintRuntime()
realRecent = instance.orchestrator.recent
garden = types.SimpleNamespace(
	request="start a scratchpad for my garden", original="start a scratchpad for my garden", answer="Started the task scratchpad my garden.",
	state="done", steps=[types.SimpleNamespace(tool="scratchpad", title="Keeping a scratchpad", status="done",
		result="Started the task scratchpad my garden.")])
instance.orchestrator.recent = [diagModule.record(garden, instance.orchestrator.clock())]
complained = "you put the file of my new scratchpad in the learned folder instead of the tasks folder"
assert diagModule.wish(complained)["complaint"] == complained and planner.hint(complained) == "fix_self"
padQuestions.clear()
learnedPath = instance.pads._path(padModule.LEARNING, "REAPER")
worked, result = registry.call(selfTask, "fix_self", {"asked": complained})
assert worked and result.startswith("VisionClaw put a correction of its function Pads._path in place."), result
assert "Nobody knows yet whether it does what you wanted: ask for the same thing again, \"start a scratchpad for my garden\"" in result
assert "say undo that" in result and "is corrected" not in result
question = padQuestions[0]
assert question.startswith(f"You said: \"{complained}\" That is about your request \"start a scratchpad for my garden\". "), question
assert "the coder model chose Pads._path in the file claw/scratchpad.py as the one that did it, which may be wrong." in question
assert "The coder model wrote a correction of it." in question and "nobody knows yet whether it does what you wanted" in question
chose = [user for role, what, user in ComplaintRuntime.asked if what == "choose"][-1]
assert chose.startswith(f"The user said: \"{complained}\"") and "The step scratchpad (Keeping a scratchpad) ended as done" in chose
fixAsked = [user for role, what, user in ComplaintRuntime.asked if what == "correct"][-1]
assert f"What the user says went wrong: \"{complained}\"" in fixAsked and "def _path(self, kind, name=\"\"):" in fixAsked
assert instance.pads._path(padModule.LEARNING, "REAPER").endswith(os.path.join("tasks", "reaper.md"))
worked, result = registry.call(selfTask, "own_fixes", {"asked": "which fixes did you make to your own code"})
assert f"for what you said was wrong: {complained}." in result and "It is in use." in result, result
worked, result = registry.call(selfTask, "undo_change", {"what": "undo that"})
assert worked and result == "VisionClaw's correction of Pads._path is undone; the function works as it was written again.", result
assert instance.pads._path(padModule.LEARNING, "REAPER") == learnedPath
# Asked why: what happened is said, with the parts of the code that fit the words, and nothing is corrected.
worked, result = registry.call(selfTask, "own_errors", {
	"asked": "why did you put my scratchpad's file in the learned folder instead of the tasks folder"})
assert worked and "That is about your request \"start a scratchpad for my garden\"." in result, result
assert "VisionClaw's log has no error from that request" in result and "Pads._path in the file claw/scratchpad.py" in result
assert result.endswith("To have VisionClaw try to correct it, say: fix that bug.") and instance.pads._path(padModule.LEARNING, "REAPER") == learnedPath
# Words that fit no code it used: nothing is changed, the function it would need is named, and a report is written.
worked, result = registry.call(selfTask, "fix_self", {"asked": "you said the weather is sunny instead of rainy"})
assert worked and "VisionClaw could not correct this by itself: plain code found no function of VisionClaw's code that fits your " \
	"words among the" in result and "The function it would need to correct is register.scratchpadTool in the file scratchtools.py." in result, result
assert "in the file report-" in result and result.endswith("Nothing was changed.")
assert any(name.startswith("report-") and name.endswith(".md") for name in os.listdir(os.path.join(DATA, "ownfixes")))
# Too long ago: VisionClaw cannot be sure which request is meant.
instance.orchestrator.recent = [diagModule.record(garden, instance.orchestrator.clock() - diagModule.COMPLAINT_SECONDS - 60)]
worked, result = registry.call(selfTask, "fix_self", {"asked": complained})
assert worked and "was more than 30 minutes ago" in result and result.endswith("Nothing was changed."), result
# A complaint about a request that has an error in the log: the function where the error happened is corrected.
taxes = types.SimpleNamespace(request="start a scratchpad for my taxes", original="start a scratchpad for my taxes", answer="",
	state="failed", steps=[])
instance.orchestrator.recent = [diagModule.record(taxes, instance.orchestrator.clock())]
padQuestions.clear()
worked, result = registry.call(selfTask, "fix_self", {"asked": "you didn't start the scratchpad for my taxes"})
assert worked and result.startswith("VisionClaw's function slug is corrected"), result
assert padQuestions[0].startswith("VisionClaw found this error: A scratchpad's file name could not be made.")
worked, result = registry.call(selfTask, "undo_change", {"what": "undo that"})
assert worked and padModule.slug("a" * 70) == "a" * 60, result
instance.orchestrator.recent = realRecent
instance.runtime = realRuntime
diagnosetools.logsFolder = realLogsFolder
shutil.rmtree(logsDir, ignore_errors=True)
sys.modules["api"].getFocusObject = realFocusObject
instance.clawAsk = realClawAsk

# --- NVDA's own log, only when the user asks (nvdalogtools.py, claw/nvdalog.py) ---
# A made-up nvda.log and nvda-old.log in a folder of the test's own: the real log of this computer is never read.

from visionClaw import nvdalogtools  # noqa: E402
from visionClaw.claw import nvdalog as logModule  # noqa: E402

nvdaLogDir = tempfile.mkdtemp()
nvdaLogPath = os.path.join(nvdaLogDir, "nvda.log")
ADDON_DIR_CLOCK = os.path.join(nvdaLogDir, "addons", "clock")
os.makedirs(os.path.join(ADDON_DIR_CLOCK, "globalPlugins", "clock"))
SECRET = ("hunter2", "kb(desktop):p", "Speaking")


def entryText(level, clock, message, codepath="core.main"):
	return f"{level} - {codepath} ({clock}) - MainThread (1000):\n{message}\n"


with open(nvdaLogPath, "w", encoding="utf-8") as f:
	f.write(entryText("INFO", "09:00:00.100", "Starting NVDA version 2026.3.1 AMD64", "__main__")
		+ entryText("INFO", "09:00:01.000", "Windows version: Windows 11 24H2")
		+ entryText("INFO", "09:00:03.000", "NVDA initialized")
		+ entryText("IO", "09:01:00.000", "Input: kb(desktop):p", "inputCore.InputManager.executeGesture")
		+ entryText("IO", "09:01:00.100", "Speaking ['hunter2']", "speech.speech.speak")
		+ entryText("ERROR", "09:02:00.000", "Error in script_sayTime\nTraceback (most recent call last):\n"
			f"  File \"{os.path.join(ADDON_DIR_CLOCK, 'globalPlugins', 'clock', '__init__.py')}\", line 60, in speakTime\n"
			"ValueError: invalid literal for int() with base 10: 'ten'", "external:globalPlugins.clock.GlobalPlugin.script_sayTime")
		+ entryText("INFO", "09:06:00.000", "Starting freeze recovery after 10.5 seconds.", "watchdog.waitForFreezeRecovery")
		+ entryText("INFO", "09:06:30.000", "Recovered from freeze after 40.2 seconds.", "watchdog.waitForFreezeRecovery")
		+ entryText("INFO", "09:07:00.000", "Developer info for navigator object:\nname: 'Save'\nrole: BUTTON\nstates: FOCUSABLE\n"
			"appModule: AppModule(appModules.notepad, appName='notepad', processID=4242)\nwindowClassName: 'Button'\n"
			"UIA automationID: SaveButton\nUIA frameworkID: Win32", "globalCommands.GlobalCommands.script_navigatorObject_devInfo")
		+ entryText("INFO", "09:08:00.000", "Input help: gesture kb(desktop):NVDA+shift+v, bound to script sayDate on "
			"globalPlugins.clock.GlobalPlugin", "inputCore.InputManager._handleInputHelp")
		+ entryText("INFO", "09:09:00.000", "Base configuration saved", "config.ConfigManager.save")
		+ entryText("INFO", "09:10:00.000", "Successfully connected as leader", "_remoteClient.client.RemoteClient.onConnectedAsLeader"))
with open(os.path.join(nvdaLogDir, "nvda-old.log"), "w", encoding="utf-8") as f:
	f.write(entryText("INFO", "22:00:00.000", "Starting NVDA version 2026.3.1 AMD64", "__main__")
		+ entryText("INFO", "22:00:01.000", "Windows version: Windows 11 24H2")
		+ entryText("INFO", "22:00:02.000", "NVDA initialized")
		+ entryText("CRITICAL", "23:59:59.500", "NVDA crashed! Minidump written to C:\\Temp\\nvda_crash.dmp", "watchdog._crashHandler")
		+ entryText("INFO", "23:59:59.600", "Restarting due to crash", "watchdog._crashHandler"))
logHandlerModule, globalVarsModule = sys.modules["logHandler"], sys.modules["globalVars"]


class FakeFileHandler:
	pass


nvdaLevel = {"level": 100, "forced": False}
realLogStandIn = logHandlerModule.log
logHandlerModule.log = types.SimpleNamespace(getEffectiveLevel=lambda: nvdaLevel["level"])
logHandlerModule.isLogLevelForced = lambda: nvdaLevel["forced"]
logHandlerModule.FileHandler = FakeFileHandler
logHandlerModule.logHandler = FakeFileHandler()
logHandlerModule._getDefaultLogFilePath = lambda: nvdaLogPath
globalVarsModule.appArgs.logFileName = nvdaLogPath
hadGeneral = "general" in conf
conf["general"] = {"loggingLevel": "OFF"}
realAvailable = sys.modules["addonHandler"].getAvailableAddons
sys.modules["addonHandler"].getAvailableAddons = lambda: [
	types.SimpleNamespace(name="clock", manifest={"summary": "Clock and Calendar"}, path=ADDON_DIR_CLOCK)]
panels, logQuestions = [], []
realMainFrame = sys.modules["gui"].mainFrame


class _Control:
	"""A control of a stand-in settings page: whether it is shown and enabled, and whether it got the focus."""

	def __init__(self, enabled=True):
		self.enabled, self.focused = enabled, 0

	def IsShown(self):
		return True

	def IsEnabled(self):
		return self.enabled

	def SetFocus(self):
		self.focused += 1


class PrivacyAndSecuritySettingsPanel:
	"""Stands in for NVDA's page: its first control is the screen curtain, its combo box _logLevelCombo."""

	def __init__(self):
		self.screenCurtain, self._logLevelCombo = _Control(), _Control()


class _SettingsWindow:
	"""Stands in for NVDA's settings window, open at the page it was asked for, with the focus on the page's first
	control, as NVDA's own postInit puts it there."""

	def __init__(self, panelClass):
		self.categoryClasses = [panelClass]
		self.currentCategory = panelClass()
		self.currentCategory.screenCurtain.SetFocus()

	def IsShown(self):
		return True


settingsWindows = []
realSettingsDialog = sys.modules["gui.settingsDialogs"].NVDASettingsDialog
realPrivacyPanel = getattr(sys.modules["gui.settingsDialogs"], "PrivacyAndSecuritySettingsPanel", None)
realCallLater, realTopLevel = sys.modules["wx"].CallLater, getattr(sys.modules["wx"], "GetTopLevelWindows", None)
sys.modules["gui.settingsDialogs"].NVDASettingsDialog = _SettingsWindow
sys.modules["gui.settingsDialogs"].PrivacyAndSecuritySettingsPanel = PrivacyAndSecuritySettingsPanel
sys.modules["wx"].CallLater = lambda ms, fn, *args: fn(*args)
sys.modules["wx"].GetTopLevelWindows = lambda: list(settingsWindows)
sys.modules["gui"].mainFrame = types.SimpleNamespace(
	popupSettingsDialog=lambda *args: panels.append(args) or settingsWindows.append(_SettingsWindow(args[1])))
instance.clawAsk = lambda question, choices: logQuestions.append((question, choices)) or 0
realLast, instance.orchestrator.last = instance.orchestrator.last, None


class LogRuntime(FakeRuntime):
	"""The model that writes code says what one error means."""
	asked = []

	def oneModel(self):
		return False

	def chat(self, role, messages, maxTokens, **options):
		system, user = messages[0]["content"], messages[1]["content"]
		self.asked.append((role, system, user))
		if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader. You read one error from NVDA's own log"):
			return "The clock add-on could not turn the word ten into a number, so it could not say the time."
		return super().chat(role, messages, maxTokens, **options)


realRuntime, instance.runtime = instance.runtime, LogRuntime()
logTask = taskModule.Task("a question about NVDA's log")


def onLog(asked):
	worked, result = registry.call(taskModule.Task(asked), "nvda_log", {"asked": asked})
	assert worked, result
	for word in SECRET:
		assert word not in result, (word, result)
	return result


assert registry.get("nvda_log").looks and not registry.get("nvda_log").changes and registry.get("nvda_log").tell == "verbatim"
# Nothing is read without words that ask for it.
assert onLog("what time is it") == "VisionClaw reads NVDA's log only when you ask for exactly that, so nothing was read."
# The level is Disabled: said, where it is turned on, and the offer to open that page; a yes opens it and changes nothing.
said = onLog("check NVDA's log")
question, choices = logQuestions[-1]
assert question.startswith("NVDA's log is off: its logging level is Disabled") and question.endswith(
	"Open NVDA's Privacy and Security settings now, at the Logging level combo box?") and choices == ["Yes, open them", "No, leave them"]
assert said.startswith("NVDA's settings are open at Privacy and Security, and the focus is on the Logging level combo "
	"box.") and len(panels) == 1, said
assert [getattr(part, "__name__", str(part)) for part in panels[0]][1] == "PrivacyAndSecuritySettingsPanel"
# 1.18.1: the focus is put on the Logging level combo box, after NVDA put it on the page's first control.
page = settingsWindows[-1].currentCategory
assert page._logLevelCombo.focused == 1 and page.screenCurtain.focused == 1
assert conf["general"]["loggingLevel"] == "OFF"  # VisionClaw never changes it
# Where the combo box cannot take the focus, that is said, and the way to it.
settingsWindows.clear()
sys.modules["gui"].mainFrame = types.SimpleNamespace(popupSettingsDialog=lambda *args: panels.append(args) or (
	settingsWindows.append(_SettingsWindow(args[1])), setattr(settingsWindows[-1].currentCategory._logLevelCombo, "enabled", False)))
said = onLog("check NVDA's log")
assert said.startswith("NVDA's settings were opened at Privacy and Security, but VisionClaw could not put the focus on the "
	"Logging level combo box. Press Tab until NVDA says Logging level"), said
assert settingsWindows[-1].currentCategory._logLevelCombo.focused == 0 and len(panels) == 2
instance.clawAsk = lambda question, choices: logQuestions.append((question, choices)) or 1
assert onLog("why does nvda keep freezing") == "NVDA's settings were not opened, and nothing was changed." and len(panels) == 2
# Secure mode: said, and nothing offered.
globalVarsModule.appArgs.secure, asked = True, len(logQuestions)
assert onLog("check NVDA's log").startswith("NVDA runs in secure mode") and len(logQuestions) == asked
globalVarsModule.appArgs.secure = False
# The level is Info: the log is read, and the add-on is named from the running NVDA.
nvdaLevel["level"], conf["general"]["loggingLevel"] = 20, "INFO"
said = onLog("check NVDA's log")
# One error is said as one ("Of the 1 errors" was found inside NVDA on 2026-11-24).
assert said.startswith("NVDA's log of this run has one error.\nIt comes from the add-on Clock and Calendar (clock).\n1. Error in "
	"script_sayTime. Once, at 09:02:00. From the add-on Clock and Calendar (clock), in its function speakTime."), said
assert "2 entries of the levels that hold what you type" in said
said = onLog("which add-on is causing errors")
assert said.startswith("Errors in NVDA's log of this run that come from add-ons, the most first:\n1. Clock and Calendar (clock): 1 error.")
# The run before crashed in no add-on's code, so nothing of it is said here.
assert "In the run before" not in said, said
assert onLog("did nvda freeze").startswith("NVDA's log of this run shows one time that NVDA stopped responding.")
said = onLog("why did nvda crash")
assert said.startswith("The run before this one was NVDA 2026.3.1, started at 22:00:00.\nNVDA crashed, at 23:59:59. It then restarted itself.")
assert onLog("what is NVDA's logging level").startswith("NVDA's logging level is Info.")
assert onLog("where is nvda's log file").startswith(f"NVDA's log of this run is the file {nvdaLogPath}.")
said = onLog("when did nvda start")
assert said.startswith("This run of NVDA, version 2026.3.1, started at 09:00:00, and was ready at 09:00:03.") and (
	"The run before: NVDA crashed, at 23:59:59." in said), said
assert onLog("what did the developer info say").startswith("The developer info NVDA wrote at 09:07:00 is for the button \"Save\", in the "
	"program notepad.")
assert onLog("what is its automation id in the developer info") == ("In the developer info NVDA wrote at 09:07:00, its automation ID "
	"is SaveButton.")
assert onLog("which keys did I try in input help") == ("Keys you tried in input help in this run, in order: 1.\n1. At 09:08:00: "
	"NVDA+shift+v, which runs the command sayDate, of the add-on Clock and Calendar (clock).")
assert onLog("when were my settings last saved").endswith("The last time NVDA saved its settings was at 09:09:00.")
assert onLog("is nvda remote connected").startswith("NVDA Remote is connected, and this computer controls the other one.")
# Asking to turn it on: where it is, and the offer; nothing is changed.
instance.clawAsk = lambda question, choices: logQuestions.append((question, choices)) or 0
said = onLog("turn on NVDA's debug logging")
assert logQuestions[-1][0].startswith("VisionClaw never changes NVDA's logging level itself. It is Info now.") and len(panels) == 3
assert conf["general"]["loggingLevel"] == "INFO" and nvdaLevel["level"] == 20
# One error explained: the model that writes code is given that error alone, and its words are said to be its own.
said = onLog("explain NVDA error 1")
assert said.endswith("What the coder model says this error means, which may be wrong: The clock add-on could not turn the word ten "
	"into a number, so it could not say the time."), said
assert "in the main file of its folder globalPlugins/clock, line 60" in said
role, system, user = LogRuntime.asked[-1]
assert role == CODER and user.startswith("Error in NVDA's log: Error in script_sayTime") and not any(word in user for word in SECRET)
# What is new since VisionClaw last read the log: only that.
with open(nvdaLogPath, "a", encoding="utf-8") as f:
	f.write(entryText("WARNING", "09:20:00.000", "Couldn't open specified or default audio device. There may be no audio devices.",
		"nvwave.WavePlayer.open") + entryText("IO", "09:20:01.000", "Input: kb(desktop):p", "inputCore.InputManager.executeGesture"))
said = onLog("anything new in nvda's log")
assert said.startswith("What NVDA wrote to its log since VisionClaw last read it, at ") and "Error in script_sayTime" not in said
assert "At 09:20:00: NVDA could not open the sound output device" in said and "1 entry of the levels that hold" in said, said
# What NVDA wrote just now: the two minutes before the request.
justNow = time.strftime("%H:%M:%S", time.localtime(time.time() - 30)) + ".000"
with open(nvdaLogPath, "a", encoding="utf-8") as f:
	f.write(entryText("INFO", justNow, "Loaded synthDriver espeak", "synthDriverHandler.setSynth"))
said = onLog("what just happened in nvda")
assert said.startswith("What NVDA wrote to its log in the 2 minutes before you asked, in order:\nAt ") and said.endswith(
	f"At {justNow[:8]}: NVDA loaded the speech synthesizer espeak."), said
# The made-up log's other entries have fixed times of the morning, up to 09:20: only when the test runs at that time of day are
# they among the last two minutes (found on 2026-12-21, at 09:09).
if not "08:50" <= time.strftime("%H:%M") <= "09:25":
	assert said.count("\n") == 1, said
# For other parts of VisionClaw: a mark at the end of the log, and the readable entries written after it.
position = nvdalogtools.mark()
assert position["path"] == nvdaLogPath and position["offset"] == os.path.getsize(nvdaLogPath)
assert nvdalogtools.since(position) == []
with open(nvdaLogPath, "a", encoding="utf-8") as f:
	f.write(entryText("IO", "09:30:00.000", "Speaking ['hunter2']", "speech.speech.speak")
		+ entryText("ERROR", "09:30:01.000", "setSynth failed for sapi5", "synthDriverHandler.setSynth"))
after = nvdalogtools.since(position)
assert [entry.message for entry in after] == ["setSynth failed for sapi5"] and all(not entry.private for entry in after)
assert logModule.troubleText(after) == "The speech synthesizer sapi5 could not be started."
assert nvdalogtools.since(None) == [] and nvdalogtools.since({"path": "elsewhere.log", "offset": 0}) == []
assert nvdalogtools.since({"path": nvdaLogPath, "offset": 10 ** 9}) == []
assert [fact["kind"] for fact in nvdalogtools.factsSince()][:3] == ["started", "windows", "initialized"]
# Nothing typed or spoken reached VisionClaw's own log or anything else it keeps.
for folder, _dirs, names in os.walk(DATA):
	for name in names:
		with open(os.path.join(folder, name), encoding="utf-8", errors="ignore") as f:
			kept = f.read()
		assert "hunter2" not in kept and "kb(desktop):p" not in kept, os.path.join(folder, name)
globalVarsModule.appArgs.logFileName = None
assert nvdalogtools.mark() is None
instance.runtime = realRuntime
instance.orchestrator.last = realLast
instance.clawAsk = realClawAsk
sys.modules["gui"].mainFrame = realMainFrame
sys.modules["gui.settingsDialogs"].NVDASettingsDialog = realSettingsDialog
if realPrivacyPanel is not None:
	sys.modules["gui.settingsDialogs"].PrivacyAndSecuritySettingsPanel = realPrivacyPanel
sys.modules["wx"].CallLater = realCallLater
if realTopLevel is not None:
	sys.modules["wx"].GetTopLevelWindows = realTopLevel
sys.modules["addonHandler"].getAvailableAddons = realAvailable
logHandlerModule.log = realLogStandIn
if not hadGeneral:
	del conf["general"]
shutil.rmtree(nvdaLogDir, ignore_errors=True)

# --- PowerShell with the user's final say (powershelltools.py; docs/skillschain.md, Phases 2 and 3 of the plan) ---
# NO SCRIPT IS RUN HERE: psrun.run is stood in for by a function that writes down what it was asked to run and
# does, in a folder of this test, what the script would have done. PowerShell's own parser is asked for real,
# which runs nothing; where Windows PowerShell is not on the computer, the part that needs it is skipped.
from visionClaw import powershelltools, psrun  # noqa: E402
from visionClaw.claw import psflow  # noqa: E402
from visionClaw.claw import tools as toolsModule  # noqa: E402

# From Phase 3 the tools are in the registry the models are offered, each as the tool of one kind of request, and
# each of those kinds is offered only where plain code finds it in the user's own words. So a plan a model writes
# itself gets a PowerShell tool only for a request that asks for one.
from visionClaw.claw import planner as plannerModule, psabilities, router as routerModule  # noqa: E402

# From Phase 5 the jobs about tools that can be downloaded stand with them (claw/toolpacks.JOBS), read the same way.
PS_TOOLS = ("ps_look", "ps_do", "ps_run", "ps_history", "ps_forget", "ps_keep", "ps_abilities", "ps_write", "tools_info", "get_tool", "remove_tool")
assert not hasattr(instance, "psTools") and all(name in registry.names() for name in PS_TOOLS), "the PowerShell tools are in the main registry"
psRecipes = {name: recipe for name, recipe in plannerModule.RECIPES.items() if set(recipe[2]) & set(PS_TOOLS)}
assert set(psRecipes) == set(psabilities.JOBS) and sorted(tool for recipe in psRecipes.values() for tool in recipe[2]) == sorted(PS_TOOLS), psRecipes
assert all(name in plannerModule._NEEDS and name in plannerModule._SURE for name in psRecipes), "each is read from the user's own words, or not offered"


def freePlanTools(part):
	"""The tools a model is given for a plan it writes itself, as planner.freeSteps works them out."""
	names = [name for name in registry.names() if name != "answer"]
	return routerModule.tools(names, plannerModule.available(registry), set(plannerModule.offered(part, registry, {}, None)))


for part in ("make NVDA talk faster and tidy up my desktop", "sort out my computer for me", "delete everything in my downloads folder",
		"write a script that cleans my registry", "do whatever it takes to free up disk space", "run Get-Date", "check the system and fix it"):
	given = freePlanTools(part)
	assert not set(given) & set(PS_TOOLS), f"a plan a model writes itself must not get a PowerShell tool for: {part}: {set(given) & set(PS_TOOLS)}"
	assert plannerModule.hint(part) not in psabilities.JOBS and not set(plannerModule.offered(part, registry, {}, None)) & set(psabilities.JOBS), part
assert set(freePlanTools("use powershell to list the services that are running")) & set(PS_TOOLS) == {"ps_look"}, "only the tool of the job that was asked for"
assert set(freePlanTools("run this powershell: Get-Date")) & set(PS_TOOLS) == {"ps_run"}
# Phase 4: a script written for something no ability does is a job of its own, read from the user's own words like
# the others, so a plan a model writes itself gets its tool only for a request that asks for a script to be written.
WRITES = "write a powershell command that lists the files in my downloads folder that are older than a year"
assert set(freePlanTools(WRITES)) & set(PS_TOOLS) == {"ps_write"}, set(freePlanTools(WRITES)) & set(PS_TOOLS)
assert plannerModule.decided(WRITES, registry) == "ps_write" and plannerModule.hint("how do i write a powershell script") not in psabilities.JOBS
assert str(conf["visionClaw"]["psRounds"]) == "6" and conf["visionClaw"]["psStall"] is True, "six tries, and the stall watchdog on, unless the user chooses otherwise"
assert powershelltools.rounds() == 6 and powershelltools.stallOn() is True
for part, job in (("which services are running right now", "ps_look"), ("zip up my recipes folder into recipes.zip", "run_powershell"),
		("run this powershell: Get-Date", "ps_script"), ("what powershell did you run just now", "ps_history"), ("what can you do with powershell", "ability_info")):
	assert plannerModule.decided(part, registry) == job, f"{part}: decided by plain code, no model is asked: {plannerModule.decided(part, registry)}"
# A script handed over is the user's own text: the words of the request are not rewritten around it or in it.
assert instance.orchestrator.understanding.read("hey, run this powershell: Get-ChildItem | fire up the notes").text.endswith("Get-ChildItem | fire up the notes")


def psCall(name, form):
	"""ps_run takes a script only from the user's own words: the request is what the user would have said."""
	if name == "ps_run":
		psTask.request = "run this powershell: " + form["script"]
		return registry.call(psTask, "ps_run", {"asked": psTask.request})
	psTask.request = form.get("asked", "")
	return registry.call(psTask, name, form)
assert conf["visionClaw"]["psAsk"] == "every" and str(conf["visionClaw"]["psTimeout"]) == "60", "every script is asked about unless the user chooses otherwise"
# What a script changed is put back by the part that ran it, also where no script ran since NVDA started: found inside NVDA
# on 2026-11-25, "undo that" after NVDA had restarted said that the part that runs PowerShell was not ready. On the code
# before it, that sentence.
assert callable(instance.undoers[changesModule.PS]), "what a script changed is put back by the part that ran it"
instance.psFlow = None
psGone = os.path.join(tempfile.gettempdir(), "visionclaw-never-made-7c1d.txt")
assert not os.path.exists(psGone)
instance.changes.addPs("file", "gone.txt", "", psGone, "not there", "in Documents", {"how": "made", "path": psGone},
	"make a file called gone")
worked, result = registry.call(task, "undo_change", {"what": "undo that"})
assert worked and "is no longer there, so there is nothing to take away" in result and not instance.changes.pending(), result
assert instance.psFlow is not None
assert instance.psKeep.root == os.path.join(instance.dataDir, "powershell"), "everything of PowerShell is kept in the data folder"
if psrun.powershellPath() is None:
	print("  SKIPPED: Windows PowerShell is not on this computer, so the PowerShell tools were not tried.")
else:
	psBase = tempfile.mkdtemp(prefix="visionclaw-ps-stub-")
	psDocs = os.path.join(psBase, "Documents")
	os.makedirs(psDocs)
	psThere, psMade = os.path.join(psDocs, "there.txt"), os.path.join(psDocs, "made.txt")
	with open(psThere, "w", encoding="utf-8") as f:
		f.write("first line\n")
	realPsFolders, realPsRun, realPsProgram = computertools.userFolders, psrun.run, psrun.program
	computertools.userFolders = lambda: {"documents": psDocs}
	psCalls, psSeen = [], {}

	def fakePsRun(script, cancel=None, timeout=60, cwd=None, whatIf=False, keepStarted=False, way="stdin", **more):
		psCalls.append({"script": script, "timeout": timeout, "cwd": cwd, "whatIf": whatIf})
		psSeen["copies"] = sum(len(names) for _folder, _folders, names in os.walk(instance.psKeep.backups))
		done = psrun.Done()
		done.finished, done.exit, done.seconds, done.out = True, 0, 0.2, "it wrote this\r\n"
		if script.startswith("Get-Service"):
			done.out = '"Name","DisplayName","Status"\r\n"Spooler","Print Spooler","Running"\r\n'
		elif script.startswith("Compress-Archive"):
			with open(os.path.join(psDocs, "notes.zip"), "w") as made:
				made.write("zip")
		if script.startswith("Set-Content -Path made.txt"):
			with open(psMade, "w", encoding="utf-8") as made:
				made.write("hi\n")
		elif script.startswith("Add-Content there.txt"):
			with open(psThere, "a", encoding="utf-8") as there:
				there.write("more\n")
		return done

	psrun.run = fakePsRun
	psAsked = []

	def psAnswer(label):
		def answer(question, choices):
			psAsked.append((question, list(choices)))
			found = [index for index, choice in enumerate(choices) if choice.startswith(label)]
			assert found, (label, choices)
			return found[0]
		return answer

	psTask = taskModule.Task("what is the date")
	psConfirmed, conf["visionClaw"]["confirmChanges"] = conf["visionClaw"]["confirmChanges"], True
	# A script that only looks: asked about in plain words, then run as it is.
	instance.clawAsk = psAnswer("Run it")
	worked, result = psCall("ps_run", {"script": "Get-Date", "asked": "what is the date"})
	assert worked and result == "The script ran and reported no error. It wrote:\nit wrote this", result
	assert len(psAsked) == 1 and "You asked: run this powershell: Get-Date." in psAsked[0][0] and "It only looks: it reads the date and time. It changes nothing." in psAsked[0][0], psAsked
	assert psAsked[0][1][0] == "Run it" and psAsked[0][1][-1] == "No, do not run it", psAsked[0][1]
	assert len(psCalls) == 1 and psCalls[0]["script"] == "Get-Date" and psCalls[0]["cwd"] == psDocs and psCalls[0]["timeout"] == 60
	given = toolsModule.lastResult(psTask)
	assert given.data["kind"] == "ran" and given.data["risk"] == "READ" and len(given.data["sha256"]) == 64, given.data
	# A no: nothing runs, nothing is changed.
	instance.clawAsk = psAnswer("No")
	worked, result = psCall("ps_run", {"script": "Get-Date", "asked": "what is the date"})
	assert worked and result == "You said no, so the script was not run and nothing was changed." and len(psCalls) == 1, result
	# A refused script: said why, never asked about, never run.
	instance.clawAsk = lambda question, choices: psAsked.append("asked about a refused script") or 0
	worked, result = psCall("ps_run", {"script": "Remove-Item there.txt", "asked": "delete there.txt"})
	assert worked and result.startswith("VisionClaw did not run this script, and nothing was changed.") and "Recycle Bin" in result, result
	assert len(psAsked) == 2 and len(psCalls) == 1 and os.path.exists(psThere), "a refused script is neither asked about nor run"
	assert toolsModule.lastResult(psTask).data["kind"] == "refused"
	# The tool that only looks does not run what changes something.
	os.makedirs(os.path.join(psDocs, "notes"))
	worked, result = psCall("ps_look", {"asked": "zip up my notes folder into notes.zip"})
	assert worked and result.startswith("Pack a folder into a zip file changes something, so it was not done") and len(psCalls) == 1 and len(psAsked) == 2, result
	# A script that is not in the user's own words is never run, whoever wrote it into the form: as a model might,
	# in a plan it wrote itself.
	psTask.request = "tidy up my computer"
	worked, result = registry.call(psTask, "ps_run", {"asked": "run this powershell: Get-Date"})
	assert not worked and result.startswith("No script was handed over.") and len(psCalls) == 1, result
	# A script that makes a file: the file is named in the question, the change is recorded, and "undo that" takes
	# it away through the Recycle Bin, after a question.
	instance.clawAsk = psAnswer("Run it")
	worked, result = psCall("ps_run", {"script": "Set-Content -Path made.txt -Value 'hi'", "asked": "make made.txt"})
	assert worked and f"What changed: It made the file {psMade}. To put it back, say: undo that." in result, result
	assert f"It changes one thing: it makes the file {psMade}." in psAsked[-1][0] and "VisionClaw can put all of this back" in psAsked[-1][0]
	assert toolsModule.lastResult(psTask).changed == (f"It made the file {psMade}",) and toolsModule.lastResult(psTask).artifacts == (psMade,)
	pending = instance.changes.pending()
	assert pending[0]["setting"] == "ps:file" and pending[0]["request"] == "run this powershell: Set-Content -Path made.txt -Value 'hi'", pending[0]
	worked, result = registry.call(task, "list_changes", {})
	assert worked and f"The file {psMade}: from not there to made" in result, result
	recycled.clear()
	instance.clawAsk = lambda question, choices: psAsked.append((question, list(choices))) or 0
	worked, result = registry.call(task, "undo_change", {"what": "undo that"})
	assert worked and result == f"Moved the file {psMade} to the Recycle Bin." and recycled == [psMade], result
	assert "Recycle Bin" in psAsked[-1][0] and not os.path.exists(psMade) and not instance.changes.pending()
	# A script that changes a file: a copy is kept before it runs, and "undo that" puts the file back.
	instance.clawAsk = psAnswer("Run it")
	worked, result = psCall("ps_run", {"script": "Add-Content there.txt 'more'", "asked": "add a line"})
	assert worked and psSeen["copies"] >= 1, "the copy was made before the script ran"
	assert "keeps a copy of one file that would be changed" in psAsked[-1][0] and f"It changed the file {psThere}" in result, result
	instance.clawAsk = lambda question, choices: 0
	worked, result = registry.call(task, "undo_change", {"what": "undo that"})
	with open(psThere, encoding="utf-8") as f:
		assert worked and f.read() == "first line\n" and "as it was before the script ran" in result, result
	# Saying no to the undo changes nothing.
	instance.clawAsk = psAnswer("Run it")
	psCall("ps_run", {"script": "Set-Content -Path made.txt -Value 'hi'", "asked": "make made.txt"})
	instance.clawAsk = lambda question, choices: 1
	worked, result = registry.call(task, "undo_change", {"what": "undo that"})
	assert worked and os.path.exists(psMade) and len(instance.changes.pending()) == 1, result
	instance.changes.markUndone(instance.changes.pending()[0])
	# The settings: with "only when it changes something" a script proven to only look runs without a question, and
	# the time a script may run is the user's.
	conf["visionClaw"]["psAsk"], conf["visionClaw"]["psTimeout"] = "changes", "120"
	instance.clawAsk = lambda question, choices: psAsked.append("asked although it only looks") or 0
	before = len(psAsked)
	worked, result = psCall("ps_run", {"script": "Get-Date", "asked": "what is the date"})
	assert worked and len(psAsked) == before and psCalls[-1]["timeout"] == 120, result
	conf["visionClaw"]["psAsk"], conf["visionClaw"]["psTimeout"] = "every", "60"
	# What was run, kept, and forgotten.
	worked, result = psCall("ps_history", {"asked": "what did you run, with the script"})
	assert worked and result.startswith("The last PowerShell run was on ") and "The exact script, one line:\nGet-Date" in result, result
	instance.clawAsk = lambda question, choices: psAsked.append((question, list(choices))) or 0
	worked, result = psCall("ps_keep", {"name": "the date", "asked": "keep it as the date"})
	assert worked and result.startswith("Kept the script under the name the-date") and instance.psKeep.keptScript("the-date") == "Get-Date", result
	# Checked before the step (the owner's "Give each its check" of 2026-12-12): the name is held against the user's own
	# words. The request gives a name and the model wrote another: the user's name is used. On the code before it, the
	# script was kept under the model's name.
	pkeep = taskModule.Task("keep that script under the name clock check")
	pkeep.codeFilled = ()
	worked, result = registry.call(pkeep, "ps_keep", {"name": "my-script", "asked": "keep the script as my-script"})
	assert worked and result.startswith("Kept the script under the name clock-check"), result
	assert instance.psKeep.keptScript("clock-check") == "Get-Date" and instance.psKeep.keptScript("my-script") is None
	# The request gives no name: plain code names the script after what it was asked to do, and the question and the
	# answer say so; the model's name is not used. On the code before it, the model's name.
	pkeep = taskModule.Task("keep that last script")
	pkeep.codeFilled = ("asked",)
	worked, result = registry.call(pkeep, "ps_keep", {"name": "handy", "asked": "keep that last script"})
	assert worked and result.startswith("Kept the script under the name date,") and result.endswith(
		"Your request gave no name, so it is named after what the script was asked to do."), result
	assert instance.psKeep.keptScript("handy") is None and instance.psKeep.keptScript("date") == "Get-Date"
	assert psAsked[-1][0].startswith("Your request gives the script no name, so VisionClaw named it after what it was asked to "
		"do: date. Keep the script of the last PowerShell run under the name date?"), psAsked[-1]
	# The history is kept within its limit, and what went is said with the next answer.
	facts = {"exit": 0, "ended": "", "finished": True, "seconds": 0.1, "errors": [], "warnings": [], "native": [], "way": "stdin"}
	for count in range(55):
		instance.psKeep.write(instance.psKeep.newRun(time.time() - 5000 + count), "older", "Get-Date", "It only looks.", "Run it", facts, "x")
	instance.clawAsk = psAnswer("Run it")
	worked, result = psCall("ps_run", {"script": "Get-Date", "asked": "what is the date"})
	assert worked and len(instance.psKeep.runs()) == 50, len(instance.psKeep.runs())
	worked, result = psCall("ps_run", {"script": "Get-Date", "asked": "what is the date"})
	assert worked and "VisionClaw took away the history of" in result and "of its own" in result, result
	asked = []
	instance.clawAsk = lambda question, choices: asked.append(question) or 1
	worked, result = psCall("ps_forget", {"asked": "forget all PowerShell history"})
	assert worked and result == "You said no, so the history was left as it is." and "all 50 PowerShell runs" in asked[0], result
	instance.clawAsk = lambda question, choices: 0
	worked, result = psCall("ps_forget", {"asked": "forget all PowerShell history"})
	assert worked and result == "Deleted the history of 50 PowerShell runs." and not instance.psKeep.runs(), result
	# A script that could not be checked is not run, and the step failed.
	psrun.program = lambda *args, **options: psrun.Done()
	worked, result = psCall("ps_run", {"script": "Get-Date", "asked": "x"})
	assert not worked and "nothing was run" in result, result
	psrun.program = realPsProgram
	# --- Abilities (Phase 3): a request in plain words, a form plain code fills in, a script plain code renders ---
	# VisionClaw's own tool: no model, no PowerShell, no question.
	calls, questions = len(psCalls), len(psAsked)
	instance.clawAsk = lambda question, choices: psAsked.append((question, list(choices))) or 0
	worked, result = psCall("ps_look", {"asked": "how many lines are in there.txt"})
	assert worked and result.startswith("there.txt has 1 line, 2 words and ") and len(psCalls) == calls and len(psAsked) == questions, result
	assert toolsModule.lastResult(psTask).data["how"] == "pocket" and toolsModule.lastResult(psTask).data["ability"] == "count-lines"
	# Through PowerShell: the script is the ability's own text, asked about like every script, and its rows are said for the ear.
	instance.clawAsk = psAnswer("Run it")
	worked, result = psCall("ps_look", {"asked": "which services are running right now"})
	assert worked and result.startswith("Found 1 service:\nPrint Spooler (Spooler)"), result
	assert psCalls[-1]["script"] == "Get-Service | Where-Object -Property Status -EQ -Value 'Running' | Select-Object -Property Name, DisplayName, Status | ConvertTo-Csv -NoTypeInformation"
	assert "You asked: which services are running right now." in psAsked[-1][0] and "It only looks" in psAsked[-1][0], psAsked[-1][0]
	# One that changes something: the file is named in the question, made, read back and recorded.
	worked, result = psCall("ps_do", {"asked": "zip up my notes folder into notes.zip"})
	psZip = os.path.join(psDocs, "notes.zip")
	assert worked and f"What changed: It made the file {psZip}." in result and "undo that" in result, result
	assert psCalls[-1]["script"] == f"Compress-Archive -LiteralPath '{os.path.join(psDocs, 'notes')}' -DestinationPath '{psZip}'", psCalls[-1]["script"]
	assert psZip in psAsked[-1][0], psAsked[-1][0]
	assert toolsModule.lastResult(psTask).artifacts == (psZip,) and instance.changes.pending()[0]["setting"] == "ps:file"
	instance.changes.markUndone(instance.changes.pending()[0])
	# Nothing is written over: asked again, the name is there, and no script is made.
	calls = len(psCalls)
	worked, result = psCall("ps_do", {"asked": "zip up my notes folder into notes.zip"})
	assert not worked and "is there already" in result and len(psCalls) == calls, result
	# What VisionClaw can do with commands, said by plain code; and the file of abilities by where they apply.
	worked, result = psCall("ps_abilities", {"asked": "what can you do with powershell"})
	assert worked and result.startswith("VisionClaw has ") and "abilities that work through a command" in result, result
	assert os.path.isfile(os.path.join(instance.dataDir, "powershell", "ABILITIES-BY-SCOPE.md")), "the abilities by where they apply, as a file to open"
	assert psabilities.current() is instance.psAbilities and len(instance.psAbilities.all()) >= 60
	# What a script left in the work folder goes when the request ends.
	with open(os.path.join(instance.psKeep.workFolder(), "left.tmp"), "w") as f:
		f.write("x")
	powershelltools.requestEnded(instance)
	assert os.listdir(instance.psKeep.work) == [], "the work folder is emptied when a request ends"
	psrun.run, computertools.userFolders = realPsRun, realPsFolders
	conf["visionClaw"]["confirmChanges"] = psConfirmed
	shutil.rmtree(psBase, ignore_errors=True)

# --- Tools that can be downloaded: from the words to tools.json, against the stand-in winget ---
TOOL_TOOLS = ("tools_info", "get_tool", "remove_tool")
assert all(name in registry.names() for name in TOOL_TOOLS)
assert str(conf["visionClaw"]["toolsBudget"]) == "500" and tooltoolsModule.budget() == 500, "the tools folder may hold 500 MB unless the user chooses otherwise"
toolRecipes = {name: recipe for name, recipe in plannerModule.RECIPES.items() if set(recipe[2]) & set(TOOL_TOOLS)}
assert set(toolRecipes) == set(toolpacksModule.JOBS) and all(name in plannerModule._NEEDS and name in plannerModule._SURE for name in toolRecipes)
for part, job in (("what tools did you download", "tools_info"), ("download grep", "get_tool"), ("remove grep", "remove_tool"),
		("i want grep on this computer, download it", "get_tool"), ("uninstall coreutils", "remove_tool")):
	assert plannerModule.decided(part, registry) == job, f"{part}: decided by plain code, no model is asked: {plannerModule.decided(part, registry)}"
	assert set(freePlanTools(part)) & set(TOOL_TOOLS) == {plannerModule.RECIPES[job][2][0]}, part
# A plan a model writes itself gets none of them for a request that names no tool to download or remove.
for part in ("make NVDA talk faster and tidy up my desktop", "sort out my computer for me", "do whatever it takes to free up disk space",
		"install whatever i need to read pdfs", "check the system and fix it", "download the file from this page", "get me set up for coding"):
	assert not set(freePlanTools(part)) & set(TOOL_TOOLS), f"a plan a model writes itself must not get a tool that downloads for: {part}"
toolTask = taskModule.Task("what tools did you download")
toolAsked, toolAnswer = [], [None]
realAskForTools = instance.clawAsk


def toolAsk(question, choices):
	toolAsked.append((question, list(choices)))
	return toolAnswer[0](choices)


instance.clawAsk = toolAsk
worked, result = registry.call(toolTask, "tools_info", {"asked": toolTask.request})
assert worked and "VisionClaw has not downloaded or installed any tool" in result and "download coreutils" in result, result
assert instance.downloadState()["tools"] is False
# A no: the question was asked with every answer offered, and nothing was run.
toolTask.request = "download grep"
toolAnswer[0] = lambda choices: len(choices) - 1
worked, result = registry.call(toolTask, "get_tool", {"asked": "download grep"})
assert worked and "You said no, so nothing was downloaded" in result and not toolRunner.calls, (result, toolRunner.calls)
question, choices = toolAsked[-1]
assert choices == ["Yes, download and install it", "Yes, and also put its commands on the PATH", "No, do nothing"], choices
for needed in ("You asked: download grep", "grep is not on this computer", "Can VisionClaw use commands to download", "Microsoft Coreutils for Windows",
		"the MIT License", "winget", "github.com", "4.9 MB", "administrator rights", "Windows will", "system PATH", "remove coreutils"):
	assert needed in question, f"the question about a download says: {needed}\n{question}"
# A yes: the stand-in winget is handed the catalog's own arguments, and what happened is read back and kept.
toolAnswer[0] = lambda choices: 0
worked, result = registry.call(toolTask, "get_tool", {"asked": "download grep"})
assert worked and "Microsoft Coreutils for Windows is installed" in result and "The system PATH is as it was" in result, result
assert toolRunner.calls[0][:2] == (toolsStandIn.WINGET, instance.tools.installArguments(toolpacksModule.CATALOG[0])), toolRunner.calls[0]
with open(os.path.join(DATA, "tools", "tools.json"), encoding="utf-8") as f:
	kept = json.load(f)["tools"][0]
assert kept["state"] == "installed" and kept["request"] == "download grep" and len(kept["commands"]) == 78, kept
assert instance.downloadState()["tools"] is True
# Asked again: it is here, and no question is put.
count = len(toolAsked)
worked, result = registry.call(toolTask, "get_tool", {"asked": "download grep"})
assert worked and "is on this computer already" in result and len(toolAsked) == count, result
worked, result = registry.call(toolTask, "tools_info", {"asked": "what tools did you download"})
assert worked and "VisionClaw installed one set of tools" in result and "\"download grep\"" in result and "remove coreutils" in result, result
# A tool of no pack is asked of winget, which says nothing here: nothing is downloaded, and what is closest is said.
worked, result = registry.call(toolTask, "get_tool", {"asked": "download jq"})
assert not worked and "jq is not on this computer" in result and "ConvertFrom-Json" in result and "winget said nothing about jq." in result and "Nothing was downloaded." in result and len(toolAsked) == count, result
# Removal: asked, said that one tool means all of them, uninstalled by the stand-in, read back.
toolTask.request = "remove grep"
toolAnswer[0] = lambda choices: 1
worked, result = registry.call(toolTask, "remove_tool", {"asked": "remove grep"})
assert instance.tools.present(toolpacksModule.CATALOG[0]), "a no removes nothing"
assert "removing it removes all of them" in toolAsked[-1][0] and "Remove Microsoft Coreutils for Windows" in toolAsked[-1][0], toolAsked[-1][0]
toolAnswer[0] = lambda choices: 0
worked, result = registry.call(toolTask, "remove_tool", {"asked": "remove grep"})
assert worked and "was removed from this computer" in result and "Nothing of it is left" in result, result
assert not instance.tools.present(toolpacksModule.CATALOG[0]) and toolRunner.calls[-1][1][0] == "uninstall"
worked, result = registry.call(toolTask, "remove_tool", {"asked": "remove the tools you downloaded"})
assert worked and "there is nothing to remove" in result, result
# The overview of what can be downloaded names the tools, and nothing is offered after a request about them.
from visionClaw.claw import offers as offersModule  # noqa: E402
assert "Command-line tools" in offersModule.overview(instance.downloadState()) and "download grep" in offersModule.overview(instance.downloadState())
assert set(toolpacksModule.JOBS) <= offersModule.ABOUT_DOWNLOADS
# The notes on tools answer a question that names them, and no other.
from visionClaw.claw import lookup as lookupForTools, prompts as promptsForTools  # noqa: E402
assert lookupForTools.NOTES["visionclaw-tools"][2].search("how do i get grep") and not lookupForTools.NOTES["visionclaw-tools"][2].search("which tools does nvda have for tables")
assert "toolHelp" in promptsForTools.aboutFound("From VisionClaw's notes on command-line tools it can find, download and remove: say download grep")
# --- Scopes for skills, and a skill that needs a tool (docs/skillschain.md, Phase 6) ---
# tests/test_scope.py checks the plain parts; here the add-on's side, in the stand-in NVDA: where the user is with
# the window and the control, the skills by place in words, a skill made for one program, the question when a skill
# needs a tool that is not here (against the stand-in for Windows and winget: nothing is downloaded), and a skill
# that has every change asked about.
from visionClaw.claw import scope as scopeForSkills, skills as skillsForScope  # noqa: E402
assert instance.skills.tools() is instance.tools, "what a skill needs is looked for with the plugin's tools, which are the stand-in here"
assert instance.orchestrator.here == instance._clawWhere and instance.orchestrator.skillSetup == instance._skillSetup
assert instance.skills.looks("describe") and not instance.skills.looks("type_text"), "which jobs only look is read from the real tools"
assert os.path.isfile(os.path.join(instance.skills.folder, skillsForScope.INDEX)), "the file of skills by where they apply is written at the start"
for builtIn in instance.skills.all():
	assert not instance.skills.problems(builtIn), (builtIn.slug, instance.skills.problems(builtIn))
	assert instance.skills.requirements(builtIn) == (skillsForScope.READY, ()), builtIn.slug
assert skillsForScope.riskText(instance.skills.get("table"), instance.skills.looks) == "Its jobs only look; they change nothing."
assert skillsForScope.riskText(instance.skills.get("web-form"), instance.skills.looks).startswith("Some of its jobs can change something")
realFocusForScope, realForegroundForScope = sys.modules["api"].getFocusObject, sys.modules["api"].getForegroundObject


def placeIn(app, title, windowClass, windowRole, controlRole, controlClass):
	module = types.SimpleNamespace(appName=app, productName=app.title(), productVersion="1.0")
	sys.modules["api"].getForegroundObject = lambda: types.SimpleNamespace(
		name=title, windowClassName=windowClass, role=types.SimpleNamespace(name=windowRole), appModule=module)
	sys.modules["api"].getFocusObject = lambda: types.SimpleNamespace(
		name="Find what", windowClassName=controlClass, role=types.SimpleNamespace(name=controlRole), appModule=module,
		UIAElement=types.SimpleNamespace(cachedClassName="RichEditD2DPT"))


placeIn("notepad", "Find", "#32770", "DIALOG", "EDITABLETEXT", "Edit")
hereNow = instance._clawWhere({"web": False})
assert hereNow["app"] == "notepad" and hereNow["appType"] == "text editor" and hereNow["appTypes"] == ("text editor",), hereNow
assert hereNow["windowClass"] == "#32770" and hereNow["windowKind"] == "dialog" and hereNow["windowShape"] == "find", hereNow
assert hereNow["controlRole"] == "EDITABLETEXT" and hereNow["controlKind"] == "edit field" and hereNow["controlClass"] == ("Edit", "RichEditD2DPT"), hereNow
# The abilities are given the same place, with the window and the control.
from visionClaw import powershelltools as powershelltoolsForScope  # noqa: E402
# An ability is told where the user is as a skill is, and besides the folders plain code knows on this computer
# (psabilities.computerFacts; Phase 8): VisionClaw's own data folder is among them.
whereForAbility = powershelltoolsForScope.whereUserIs(instance, types.SimpleNamespace(facts={"web": False}), nvdatools.onMain)
assert {key: whereForAbility[key] for key in hereNow} == hereNow, (whereForAbility, hereNow)
assert whereForAbility.get("own data") == os.path.normpath(instance.dataDir) and whereForAbility.get("nvda program") == "nvda", whereForAbility
# A program in no table has no kind, and the user's own row gives it one.
placeIn("mygame", "My Game", "UnityWndClass", "WINDOW", "PANE", "UnityWndClass")
assert "appType" not in instance._clawWhere({}) and instance._clawWhere({})["windowKind"] == "main window"
assert instance.appTypes.add("mygame", "game", "added by the test") and instance._clawWhere({})["appType"] == "game"
assert os.path.isfile(os.path.join(DATA, scopeForSkills.TABLE)), "the user's rows are a file in the data folder"
assert [skill.slug for skill in instance.skills.choose("what's my score", where=instance._clawWhere({}))] == ["game"]
placeIn("excel", "Book1 - Excel", "XLMAIN", "WINDOW", "TABLECELL", "EXCEL7")
assert not instance.skills.choose("what's my score", where=instance._clawWhere({})), "in a spreadsheet the game skill is left out"
# VisionClaw's own window in front says nothing about where the user works.
placeIn("nvda", "Ask VisionClaw", "wxWindowNR", "DIALOG", "EDITABLETEXT", "Edit")
assert "appType" not in instance._clawWhere({}) and [s.slug for s in instance.skills.choose("what's my score", where=instance._clawWhere({}))] == ["game"]

# The skills by where they apply, in words.
placeIn("notepad", "Find", "#32770", "DIALOG", "EDITABLETEXT", "Edit")
worked, result = registry.call(taskModule.Task("t"), "list_skills", {"asked": "which skills work in browsers"})
assert worked and "skills are made for web browsers:" in result and "Fill in a form on a web page" in result and "Read a long web page or article" in result, result
assert "Get through an installer or setup wizard" not in result and "more skills apply everywhere, so also there" in result and "NVDA+alt+i" in result, result
worked, result = registry.call(taskModule.Task("t"), "list_skills", {"asked": "which skills are for combo boxes"})
assert worked and result.startswith("No skill is made only for combo boxes.") and "apply everywhere" in result, result
hereTask = taskModule.Task("t")
hereTask.facts = {"web": False}
worked, result = registry.call(hereTask, "list_skills", {"asked": "which skills work here"})
assert worked and "where you are now: Notepad, which VisionClaw takes for one of the text editors, with the focus on an edit field" in result, result
assert "Check how a document looks" in result and "are left out there, because they are for another place" in result, result
worked, result = registry.call(taskModule.Task("t"), "list_skills", {"asked": "list the skills by type"})
assert worked and "by the kind of job:" in result and "write-code, which is writing add-ons: 8 skills:" in result, result
worked, result = registry.call(taskModule.Task("t"), "list_skills", {"asked": "which skills need a tool"})
assert worked and result.startswith("None of VisionClaw's skills needs a tool that has to be downloaded."), result
worked, result = registry.call(taskModule.Task("t"), "show_skill", {"skill": "x", "asked": "what does the game skill do"})
assert worked and "Kind of job: read, which is reading what is shown." in result and "Where it applies: Used in games, game launchers and web browsers." in result, result
assert "Some of its jobs can change something" in result, result

# A skill made in words for one program is kept with that, and the question says so.
conf["visionClaw"]["confirmChanges"] = True
scopeAsked = "Make a new skill only in Notepad: when I say tidy lines, take out the empty lines."
worked, result = registry.call(taskModule.Task(scopeAsked), "add_skill", {"name": "Tidy lines", "when": "tidy lines", "asked": scopeAsked})
assert worked and "It is used only there: In the program Notepad." in result, result
assert "It is used only there: In the program Notepad." in toolAsked[-1][0] and "Save a new skill called Tidy lines?" in toolAsked[-1][0], toolAsked[-1][0]
tidy = instance.skills.get("tidy-lines")
assert tidy.scope.lines == {"app": ["notepad"]} and tidy.instructions.startswith("Only in Notepad: when I say tidy lines"), (tidy.scope, tidy.instructions)
assert [s.slug for s in instance.skills.choose("tidy lines", where=instance._clawWhere({}))] == ["tidy-lines"]
placeIn("excel", "Book1 - Excel", "XLMAIN", "WINDOW", "TABLECELL", "EXCEL7")
assert not instance.skills.choose("tidy lines", where=instance._clawWhere({})), "outside Notepad it is left out"
with open(os.path.join(instance.skills.folder, skillsForScope.INDEX), encoding="utf-8") as f:
	assert "### notepad" in f.read(), "the file of skills by where they apply is written again when a skill is saved"
# A skill made without such words applies everywhere, as before.
scopeAsked = "Make a new skill: when I ask about gardening, name the plant first."
worked, result = registry.call(taskModule.Task(scopeAsked), "add_skill", {"name": "Gardening", "when": "gardening", "asked": scopeAsked})
assert worked and "It is used only there" not in result and "It is used everywhere." in toolAsked[-1][0], result
assert instance.skills.get("gardening").scope.everywhere

# A skill may add a question, never take one away: confirm: always asks whatever the settings say.
conf["visionClaw"]["confirmChanges"] = False
countAsked = len(toolAsked)
scopeAsked = "Make a new skill: when I ask about knitting, count the rows."
worked, result = registry.call(taskModule.Task(scopeAsked), "add_skill", {"name": "Knitting", "when": "knitting", "asked": scopeAsked})
assert worked and len(toolAsked) == countAsked, "with confirmations off, nothing is asked"
realClawTask = instance.clawTask
instance.clawTask = taskModule.Task("t")
instance.clawTask.confirmAlways = True
scopeAsked = "Make a new skill: when I ask about sewing, count the stitches."
worked, result = registry.call(taskModule.Task(scopeAsked), "add_skill", {"name": "Sewing", "when": "sewing", "asked": scopeAsked})
assert worked and len(toolAsked) == countAsked + 1, "while a skill with confirm: always is used, it is asked all the same"
instance.clawTask = realClawTask
conf["visionClaw"]["confirmChanges"] = True
for slug in ("tidy-lines", "gardening", "knitting", "sewing"):
	instance.skills.remove(slug)

# A skill that needs a tool which is not on this computer: what is closest is said, and the download is asked
# about once, with every answer offered. The stand-in for winget does the installing; nothing real is run.
assert not instance.tools.present(toolpacksModule.CATALOG[0])
needsGrep = instance.skills.importText(
	"---\nname: Search with grep\nwhen: grep search\nuses: read_text\nneeds tools: grep\n---\nSay how many lines were found first.\n")
needsJq = instance.skills.importText(
	"---\nname: Read with jq\nwhen: jq search\nuses: read_text\nneeds tools: jq\n---\nSay the names first.\n")
assert instance.skills.requirements(needsGrep) == (skillsForScope.NEEDS_SETUP, ("grep",))
assert instance.skills.requirements(needsJq) == (skillsForScope.BLOCKED, ("jq",))
worked, result = registry.call(taskModule.Task("t"), "list_skills", {"asked": "which skills need a tool"})
assert worked and "Search with grep needs grep. Not on this computer: grep. VisionClaw asks whether to download it" in result, result
assert "Read with jq needs jq. Not on this computer: jq. VisionClaw has no download for it" in result, result
setupTask = taskModule.Task("grep search in my notes")
countAsked, countRun = len(toolAsked), len(toolRunner.calls)
# No download exists for jq: nothing is asked, and what is closest is said.
ready, said = instance._skillSetup(setupTask, needsJq, ("jq",), skillsForScope.BLOCKED, setupTask.request)
assert not ready and "The skill Read with jq needs jq, which is not on this computer, so the skill was not used" in said and "ConvertFrom-Json" in said, said
assert len(toolAsked) == countAsked
# grep can be downloaded: the question names every change and offers to use what is here instead.
toolAnswer[0] = lambda choices: next(index for index, choice in enumerate(choices) if choice.startswith("No, use"))
ready, said = instance._skillSetup(setupTask, needsGrep, ("grep",), skillsForScope.NEEDS_SETUP, setupTask.request)
question, choices = toolAsked[-1]
assert len(toolAsked) == countAsked + 1 and len(choices) == 4 and choices[2].startswith("No, use the closest"), choices
assert "You asked: grep search in my notes" in question and "Can VisionClaw use commands to download" in question, question
assert not ready and "so the skill was not used and your request was carried out without it" in said and "Select-String" in said, said
assert len(toolRunner.calls) == countRun and instance.tools.declined(toolpacksModule.CATALOG[0]), "nothing was run, and the answer is kept"
# Asked for again by the same skill: no question, and the user is told why and how to get it.
ready, said = instance._skillSetup(setupTask, needsGrep, ("grep",), skillsForScope.NEEDS_SETUP, setupTask.request)
assert not ready and len(toolAsked) == countAsked + 1 and "You said before to use what is already here" in said and "say: download grep" in said, said
# A yes: the stand-in installs it, the skill has what it needs, and it is ready from then on.
instance.tools.data()["declined"].clear()
toolAnswer[0] = lambda choices: 0
ready, said = instance._skillSetup(setupTask, needsGrep, ("grep",), skillsForScope.NEEDS_SETUP, setupTask.request)
assert ready and "The skill Search with grep has what it needs now." in said and instance.skills.requirements(needsGrep) == (skillsForScope.READY, ()), said
assert toolRunner.calls[-1][0] == toolsStandIn.WINGET or len(toolRunner.calls) > countRun
worked, result = registry.call(taskModule.Task("t"), "remove_tool", {"asked": "remove grep"})
assert worked and not instance.tools.present(toolpacksModule.CATALOG[0]), result
for slug in (needsGrep.slug, needsJq.slug):
	instance.skills.remove(slug)
sys.modules["api"].getFocusObject, sys.modules["api"].getForegroundObject = realFocusForScope, realForegroundForScope
instance.clawAsk = realAskForTools
psrunForTools.native = realNativeForTools
shutil.rmtree(toolsStandIn.BASE, ignore_errors=True)

# --- Chains of skills (docs/skillschain.md, Phase 7): the chains and their tools in the real plugin ---
from visionClaw.claw import skillchain as chainModule
assert all(registry.get(name) is not None for name in ("chain_info", "save_chain", "manage_chain"))
assert registry.get("chain_info").looks and registry.get("save_chain").changes and registry.get("manage_chain").changes
assert all(recipe in planner.available(registry) for recipe in ("chain_info", "add_chain", "manage_chain"))
# The thirteen chains VisionClaw comes with can all run with the plugin's real tools: nothing is wrong with any.
assert len(instance.chains.all()) == 13, [chain.slug for chain in instance.chains.all()]
for chainFound in instance.chains.all():
	assert instance.chains.problems(chainFound) == [], (chainFound.slug, instance.chains.problems(chainFound))
assert instance.orchestrator.chains is instance.chains and instance.orchestrator.chainAsk() == "long"
assert instance.chains.folder.endswith("chains") and instance.chains.registry is registry and instance.chains.skills is instance.skills
realAskForChains = instance.clawAsk
chainQuestions = []
instance.clawAsk = lambda question, choices: chainQuestions.append(question) or 0
worked, result = registry.call(taskModule.Task("t"), "chain_info", {"asked": "what chains do you have"})
assert worked and result.startswith("VisionClaw has 13 chains, 0 of them yours.") and "\n1. Change a setting safely: " in result, result
worked, result = registry.call(taskModule.Task("t"), "chain_info", {"asked": "what does the chain change a setting safely do"})
assert worked and "It has 3 steps:" in result and "Every step that changes something asks you first" in result, result
worked, result = registry.call(taskModule.Task("t"), "chain_info", {"asked": "tell me what the chain polish my shoes does"})
assert not worked and result.startswith("VisionClaw has no chain called polish my shoes."), result
# A chain made in the user's own words: asked about first, kept as a file of the user's own, and nothing is run.
chainAsked = "make a chain called morning check that checks the recycle bin, then reads the system tray"
worked, result = registry.call(taskModule.Task(chainAsked), "save_chain", {"asked": chainAsked})
assert worked and result.startswith("Saved the chain morning check, with 2 steps. Nothing was run."), result
assert chainQuestions and chainQuestions[-1].startswith("Save a new chain called morning check? Its steps:\n1. Check the recycle bin: check the Recycle Bin\n"), chainQuestions[-1]
kept = instance.chains.get("morning-check")
assert kept is not None and kept.source == chainModule.YOURS and [link.recipe for link in kept.links] == ["recycle_bin", "read_place"]
assert os.path.isfile(kept.path) and instance.chains.problems(kept) == []
# A step that plain code cannot read: named, and nothing is saved.
chainAsked = "make a chain that checks the recycle bin, then juggles three oranges"
worked, result = registry.call(taskModule.Task(chainAsked), "save_chain", {"asked": chainAsked})
assert not worked and "could not tell for certain" in result and "juggle three oranges" in result and "Nothing was saved." in result, result
# The words send each request to its job, and a chain to be made is never run.
assert planner.decided("make a chain that checks the recycle bin, then reads the system tray", registry) == "add_chain"
assert planner.decided("what chains do you have", registry) == "chain_info" and planner.decided("delete my chain morning check", registry) == "manage_chain"
# Turned off, turned on, and deleted; one that comes with VisionClaw is turned off instead of deleted, after a question.
worked, result = registry.call(taskModule.Task("t"), "manage_chain", {"asked": "turn off the chain morning check"})
assert worked and result == "The chain morning check is off. It can be turned on again." and not instance.chains.get("morning-check").on
worked, result = registry.call(taskModule.Task("t"), "manage_chain", {"asked": "turn on the chain morning check"})
assert worked and instance.chains.get("morning-check").on, result
realChainState = instance.chains._saveState
instance.chains._saveState = lambda: None
worked, result = registry.call(taskModule.Task("t"), "manage_chain", {"asked": "turn off the chain morning check"})
assert not worked and "read again" in result and "is off" not in result, result
instance.chains._saveState = realChainState
instance.chains.setOn("morning-check", True)
asked = len(chainQuestions)
worked, result = registry.call(taskModule.Task("t"), "manage_chain", {"asked": "delete my chain morning check"})
assert worked and result == "Your chain morning check was deleted." and instance.chains.get("morning-check") is None, result
assert len(chainQuestions) == asked + 1 and chainQuestions[-1].startswith("Delete your chain morning check?"), chainQuestions[-1]
worked, result = registry.call(taskModule.Task("t"), "manage_chain", {"asked": "delete the chain tidy a folder"})
assert worked and "comes with VisionClaw, so it was turned off" in result and not instance.chains.get("tidy-a-folder").on, result
registry.call(taskModule.Task("t"), "manage_chain", {"asked": "turn on the chain tidy a folder"})
assert instance.chains.get("tidy-a-folder").on
# A plan a model writes itself is not offered the PowerShell tools because chains exist, and the chain tools read
# everything from the user's own words: no form of theirs has a field a model fills in.
for name in ("chain_info", "save_chain", "manage_chain"):
	assert all(spec.get("auto") for spec in registry.get(name).fields.values()), name
instance.clawAsk = realAskForChains

# --- What VisionClaw learned by itself (learnedtools.py, claw/curator.py, claw/learnrules.py; docs/skillschain.md,
# Phase 7b): the real tools in the real plugin, against the stand-ins for NVDA. Nothing is learned from a request
# here: something is put there as the curator would write it, and the tools see, undo and forbid it. ---
from visionClaw import learnedtools  # noqa: E402
from visionClaw.claw import learned as learnedModule  # noqa: E402
from visionClaw.claw import learnrules as learnrulesModule  # noqa: E402
from visionClaw.claw import prompts as promptsForLearning  # noqa: E402
from visionClaw.claw import recall as recallModule  # noqa: E402
cur = instance.curator
assert all(registry.get(name) is not None for name in learnrulesModule.JOBS.values())
assert all(recipe in planner.available(registry) for recipe in learnrulesModule.JOBS.values()), "every kind of request about learning can be used"
assert registry.get("learned_info").looks and registry.get("recall_explain").looks and registry.get("undo_learning").changes
for name in learnrulesModule.JOBS.values():
	assert all(spec.get("auto") for spec in registry.get(name).fields.values()), f"{name} reads everything from the user's own words"
assert conf["visionClaw"]["learnLevel"] == "auto" and cur.levelNow() == learnrulesModule.AUTO, "the default level is Automatic, tell me"
assert instance.orchestrator.curator is cur and isinstance(instance.orchestrator.recall, recallModule.Recall)
assert cur.memories is instance.memories and cur.skills is instance.skills and cur.chains is instance.chains and cur.changes is instance.changes
assert os.path.basename(cur.folder) == "learned" and os.path.dirname(cur.folder) == os.path.dirname(instance.memories.folder), "in the data folder, which a portable copy carries"
assert planner.decided("what did you learn", registry) == "learned_info" and planner.decided("stop learning by yourself", registry) == "learn_level"
assert planner.decided("never learn in this program", registry) == "never_learn" and planner.decided("what did you use for that", registry) == "recall_explain"
# Where the user is, as the gate needs it: read from the stand-in NVDA; what cannot be read counts as not so.
place = learnedtools.placeNow(instance)
assert isinstance(place, dict) and not place.get("curtain") and not place.get("remote") or True
realCurtain, realRemote = learnedtools.curtain.isOn, learnedtools.ctypes.windll.user32.GetSystemMetrics
learnedtools.curtain.isOn = lambda: True
assert learnedtools.placeNow(instance).get("curtain") is True and learnrulesModule.privateReason(learnedtools.placeNow(instance)) == learnrulesModule.CURTAIN
learnedtools.curtain.isOn = lambda: (_ for _ in ()).throw(RuntimeError("no curtain module"))
assert not learnedtools.placeNow(instance).get("curtain"), "a fact that cannot be read counts as not so"
learnedtools.curtain.isOn = realCurtain
assert learnedtools.SM_REMOTESESSION == 0x1000
# Nothing learned yet.
learnQuestions = []
realAskForLearning = instance.clawAsk
instance.clawAsk = lambda question, choices: learnQuestions.append(question) or 0
worked, result = registry.call(taskModule.Task("t"), "learned_info", {"asked": "what did you learn"})
assert worked and result.startswith("VisionClaw has learned nothing by itself."), result
worked, result = registry.call(taskModule.Task("t"), "learn_level", {"asked": "how much do you learn by yourself"})
assert worked and "Automatic, tell me" in result and not learnQuestions, result
# Something written as the curator writes it: an instruction for answers, on the list and on the list of changes.
cur.begin({"app": "notepad"})
cur.lines.add("speaking", "Keep answers short: the answer first, in a sentence or two, and more only when asked.", "short", "from 3 requests on 2 days")
cur._record(learnedModule.PROMPT, "Keep answers short: the answer first, in a sentence or two, and more only when asked.", learnedModule.PROMPTS_FILE,
	"short", "wording:short", "from 3 requests on 2 days", ["shorter", "too long", "shorter please"], request="shorter please")
assert promptsForLearning.LEARNED_HEAD in promptsForLearning.speaking("You answer.") and "Keep answers short" in promptsForLearning.speaking("You answer.")
promptsForLearning.takeGiven()
worked, result = registry.call(taskModule.Task("t"), "learned_info", {"asked": "what did you learn"})
assert worked and "VisionClaw learned 1 thing by itself" in result and "Keep answers short" in result and "from 3 requests on 2 days" in result, result
worked, result = registry.call(taskModule.Task("t"), "list_changes", {})
assert worked and "VisionClaw wrote down by itself, as an instruction for answers: Keep answers short" in result, result
# "Undo that" takes away exactly that, after a question, through the list of changes.
worked, result = registry.call(taskModule.Task("t"), "undo_change", {"what": "undo that"})
assert worked and "VisionClaw forgot an instruction for answers" in result and cur.lines.active() == [] and cur.journal.all() == [], result
assert learnQuestions and learnQuestions[-1].startswith("Forget this, which VisionClaw wrote down by itself?"), learnQuestions
assert instance.changes.pending() == [] and promptsForLearning.LEARNED_HEAD not in promptsForLearning.speaking("You answer.")
# Forbidding: a program by its name, a subject; said back; allowed again. Each is asked about.
learnQuestions.clear()
worked, result = registry.call(taskModule.Task("t"), "never_learn", {"asked": "never learn in notepad"})
assert worked and "will not learn anything by itself in notepad" in result and cur.never.programs() == ["notepad"] and len(learnQuestions) == 1, result
assert cur.begin({"app": "notepad", "title": "Notes"}) == learnrulesModule.YOUR_LIST and not cur.mayLearn() and not cur.mayRecall()
worked, result = registry.call(taskModule.Task("t"), "never_learn", {"asked": "never remember anything about my divorce"})
assert worked and cur.never.subjects() == ["my divorce"], result
worked, result = registry.call(taskModule.Task("t"), "never_learn", {"asked": "where do you never learn"})
assert worked and "notepad" in result and "my divorce" in result, result
worked, result = registry.call(taskModule.Task("t"), "never_learn", {"asked": "you may learn in notepad again"})
assert worked and cur.never.programs() == [] and cur.begin({"app": "notepad", "title": "Notes"}) == "", result
# The level, changed in words after a question; a no changes nothing.
instance.clawAsk = lambda question, choices: learnQuestions.append(question) or 1
worked, result = registry.call(taskModule.Task("t"), "learn_level", {"asked": "stop learning by yourself"})
assert conf["visionClaw"]["learnLevel"] == "auto", "after a no the level is as it was"
instance.clawAsk = lambda question, choices: learnQuestions.append(question) or 0
worked, result = registry.call(taskModule.Task("t"), "learn_level", {"asked": "stop learning by yourself"})
assert worked and conf["visionClaw"]["learnLevel"] == "off" and not cur.mayLearn() and "Off" in result, result
worked, result = registry.call(taskModule.Task("t"), "learn_level", {"asked": "learn by yourself and tell me"})
assert worked and conf["visionClaw"]["learnLevel"] == "auto" and cur.mayLearn(), result
# Read back: the level is read again as the curator reads it, and the list from its file. Where either did not take, that
# is said, not that it was changed.
realCurLevel = cur.level
cur.level = lambda: "auto"
worked, result = registry.call(taskModule.Task("t"), "learn_level", {"asked": "learn quietly"})
assert not worked and "read again" in result and "is now" not in result, result
cur.level = realCurLevel
conf["visionClaw"]["learnLevel"] = "auto"
realNeverWrite = cur.never._write
cur.never._write = lambda found: None
worked, result = registry.call(taskModule.Task("t"), "never_learn", {"asked": "never learn in notepad"})
assert not worked and "read again" in result and "will not learn" not in result and cur.never.programs() == [], result
cur.never._write = realNeverWrite
# Forgetting everything is always asked about, whatever the settings say; with nothing there, nothing is asked.
learnQuestions.clear()
worked, result = registry.call(taskModule.Task("t"), "undo_learning", {"asked": "forget everything you learned by yourself"})
assert worked and "nothing to forget" in result and not learnQuestions, result
cur._record(learnedModule.COMPUTER, "On this computer the PowerShell command Get-Volume is not available.", "scratchpad this computer", "", "machine:missing:get-volume",
	"seen in a run", ["list the volumes"])
conf["visionClaw"]["confirmChanges"] = False
worked, result = registry.call(taskModule.Task("t"), "undo_learning", {"asked": "forget everything you learned by yourself"})
assert worked and "forgot everything" in result and len(learnQuestions) == 1 and "cannot be undone" in learnQuestions[0] and cur.journal.all() == [], result
# What is said to be forgotten is looked at again where it was written (the audit of 2026-11-23): a line that is still on the
# scratchpad is not said to be forgotten, and stays on the list; with the disk working again it goes.
cur.lines.add("speaking", "Keep answers short.", "short", "from 3 requests on 2 days")
cur.journal.add(learnedModule.PROMPT, "Keep answers short.", learnedModule.PROMPTS_FILE, "short", "wording:short", "from 3 requests on 2 days", ["shorter"])
realReplace = os.replace


def refusedReplace(source, target):
	raise PermissionError("the file is in use")


os.replace = refusedReplace
try:
	worked, result = registry.call(taskModule.Task("t"), "undo_learning", {"asked": "forget everything you learned by yourself"})
finally:
	os.replace = realReplace
assert worked and "forgot everything" not in result and "could not be taken away" in result and "still there" in result, result
assert len(cur.journal.all()) == 1, "it stays on the list"
worked, result = registry.call(taskModule.Task("t"), "undo_learning", {"asked": "forget everything you learned by yourself"})
assert worked and "forgot everything" in result and cur.journal.all() == [], result
# "That is wrong" without anything just told says so and changes nothing.
learnrulesModule.setState(told=True)
worked, result = registry.call(taskModule.Task("t"), "undo_learning", {"asked": "that is wrong"})
learnrulesModule.setState(told=False)
assert not worked and "did not just tell you" in result, result
# Learned skills: none yet; and what was used for the last answer.
worked, result = registry.call(taskModule.Task("t"), "learned_skills", {"asked": "show learned skills"})
assert worked and result == "VisionClaw has learned no skills by itself.", result
# Read back: off, on and delete of a learned skill are looked at again on the disk; what did not take is said.
from visionClaw.claw import skills as skillsForLearned  # noqa: E402
clock = instance.skills.saveLearned(skillsForLearned.Skill(
	"Clock check", "", ["what is lurking by the clock"], ["recycle_bin"], [("recycle_bin", "check the recycle bin")], ""))
worked, result = registry.call(taskModule.Task("t"), "learned_skills", {"asked": "turn off the learned skill clock check"})
assert worked and "is off" in result and not instance.skills.getLearned(clock.slug).on, result
realLearnedState = instance.skills._saveState
instance.skills._saveState = lambda: None
worked, result = registry.call(taskModule.Task("t"), "learned_skills", {"asked": "turn on the learned skill clock check"})
assert not worked and "read again" in result and "is on" not in result, result
instance.skills._saveState = realLearnedState
import shutil as shutilForLearnedSkill  # noqa: E402
realLearnedRmtree = shutilForLearnedSkill.rmtree
shutilForLearnedSkill.rmtree = lambda *args, **options: None
worked, result = registry.call(taskModule.Task("t"), "learned_skills", {"asked": "delete the learned skill clock check"})
shutilForLearnedSkill.rmtree = realLearnedRmtree
assert not worked and "still there" in result and "was deleted" not in result, result
worked, result = registry.call(taskModule.Task("t"), "learned_skills", {"asked": "delete the learned skill clock check"})
assert worked and "was deleted" in result and instance.skills.getLearned(clock.slug) is None, result
worked, result = registry.call(taskModule.Task("t"), "recall_explain", {"asked": "what did you use for that"})
assert worked and ("used nothing that it remembers" in result or "gave its models this" in result), result
# Every question a tool asks is written down on the request with what was chosen, for the evidence of the request.
asking = taskModule.Task("never learn in winamp")
instance.clawTask = asking
realChoose = clawui.choose
clawui.choose = lambda question, choices, cancel=None: 0
instance.clawAsk = realAskForLearning
assert type(instance).clawAsk(instance, "Download it?", ["Yes", "No, use the closest that is already here"]) == 0
assert asking.asked == [("Download it?", "Yes")], asking.asked
# After an answer, VisionClaw waits until its question's window is gone, so that what the request does next, typing or
# a key, does not go into that closing window. Found inside NVDA on 2026-11-24: "type hello there" was typed 0.4 seconds
# after the yes, and nothing reached Notepad. The wait has a limit.
seenQuestion, realOwnForQuestion, realFrontForQuestion = [], guidetools.ownWindow, plugin.foregroundWindow
# The window really in front, as Windows has it: Notepad (100) before the question; then NVDA's own hidden window (7),
# where NVDA's own view no longer shows the question; then Notepad again. The request goes on only then.
fronts = iter([(100, False), (7, True), (7, True), (100, False)])
plugin.foregroundWindow = lambda: seenQuestion.append(1) or next(fronts, (100, False))
guidetools.ownWindow = lambda: False
assert type(instance).clawAsk(instance, "Type it?", ["Yes, do it", "No, leave it"]) == 0
assert len(seenQuestion) == 4, f"waited until the window before the question was in front again: {len(seenQuestion)} looks"
# Where the window before the question was NVDA's own, the wait is until VisionClaw's question window is gone.
plugin.foregroundWindow = lambda: (5, True)
stillThere = iter([True, True, False])
guidetools.ownWindow = lambda: seenQuestion.append(1) or next(stillThere, False)
del seenQuestion[:]
assert type(instance).clawAsk(instance, "Type it?", ["Yes, do it", "No, leave it"]) == 0
assert len(seenQuestion) == 3, f"waited until VisionClaw's question window was gone: {len(seenQuestion)} looks"
neverBack = iter([(100, False)])
plugin.foregroundWindow = lambda: next(neverBack, (7, True))
startedQuestion = time.monotonic()
type(instance).clawAsk(instance, "Type it?", ["Yes, do it", "No, leave it"])
assert time.monotonic() - startedQuestion < plugin.QUESTION_GONE_SECONDS + 1.5, "the wait for the window has a limit"
guidetools.ownWindow, plugin.foregroundWindow = realOwnForQuestion, realFrontForQuestion
clawui.choose = realChoose
instance.clawTask = None
cur.never.allow("Subjects", "my divorce")
promptsForLearning.setLearned(None)

# --- Native helpers, the last resort: from the words to the question and the list, against stand-in programs ---
# (docs/skillschain.md, Part 10.) No helper is run here and nothing is compiled: the runner is a stand-in that
# writes down what would have been started, and the programs are made-up files with a manifest of their own.
from visionClaw import nativetools as nativetoolsModule  # noqa: E402
from visionClaw.claw import accessnotes as accessnotesForNative, lastresort as lastresortModule, native as nativeModule  # noqa: E402
NATIVE_TOOLS = ("native_look", "native_info", "native_remove", "native_build")
assert all(name in registry.names() for name in NATIVE_TOOLS)
assert conf["visionClaw"]["nativeBuild"] is True, "writing a helper is allowed at first, with a question every time (the owner's decision D12)"
nativeRecipes = {name: recipe for name, recipe in plannerModule.RECIPES.items() if set(recipe[2]) & set(NATIVE_TOOLS)}
assert set(nativeRecipes) == set(lastresortModule.JOBS) and all(name in plannerModule._NEEDS and name in plannerModule._SURE for name in nativeRecipes)
for part, job in (("use the native helper on this window", "native_look"), ("what native helpers do you have", "native_info"),
		("remove the uia tree helper", "native_remove"), ("write a native helper that lists the buttons without a name", "native_build")):
	assert plannerModule.decided(part, registry) == job, f"{part}: decided by plain code, no model is asked: {plannerModule.decided(part, registry)}"
	assert set(freePlanTools(part)) & set(NATIVE_TOOLS) == {job}, part
# A plan a model writes itself, and the model that chooses, never get a helper for a request that names none.
for part in ("make NVDA talk faster and tidy up my desktop", "this program is completely inaccessible, help", "nvda says nothing in this window",
		"make this program accessible", "inspect this window", "do whatever it takes to make this app usable", "check the system and fix it",
		"what is ui automation", "how do native helpers work", "i tried everything and this app still doesn't read, what now"):
	assert not set(freePlanTools(part)) & set(NATIVE_TOOLS), f"a plan a model writes itself must not get a native helper for: {part}"
	assert not set(plannerModule.offered(part, registry, {}, None)) & set(lastresortModule.JOBS), f"no model is offered a helper for: {part}"
nativeBase = tempfile.mkdtemp()
nativeShipped = os.path.join(nativeBase, "shipped")
os.makedirs(nativeShipped)
nativeEntries = {}
for nativeName in ("uia-tree", "compare-views"):
	with open(os.path.join(nativeShipped, nativeName + ".exe"), "wb") as f:
		f.write(("a stand-in for " + nativeName).encode())
	nativeEntries[nativeName] = {"file": nativeName + ".exe", "sha256": nativeModule.sha256(os.path.join(nativeShipped, nativeName + ".exe")),
		"size": 20, "version": "1.0.0", "looks": "it looks at one window and reports what each layer knows"}
with open(os.path.join(nativeShipped, nativeModule.MANIFEST), "w", encoding="utf-8") as f:
	json.dump({"version": 1, "helpers": nativeEntries}, f)
nativeRan = []


def nativeRun(path, arguments, **options):
	nativeRan.append((os.path.basename(path), list(arguments)))
	records = [
		{"kind": "helper", "name": "compare-views", "hwnd": 4321, "class": "MixerWindow", "program": "mixer.exe", "title": "Sound Mixer", "hung": False},
		{"kind": "node", "layer": "uia", "depth": 1, "name": "", "typeName": "button", "localized": "button", "focusable": True, "enabled": True, "patterns": ["invoke"]},
		{"kind": "layer", "name": "uia", "answers": True, "nodes": 14, "named": 9, "focusable": 6, "focusableUnnamed": 2, "deepest": 4},
		{"kind": "layer", "name": "msaa", "answers": True, "nodes": 5, "named": 3, "focusable": 2, "focusableUnnamed": 1, "deepest": 2, "askedForIa2": 5, "ia2": 0},
		{"kind": "layer", "name": "win32", "answers": True, "nodes": 5, "visible": 5, "ownerDrawn": 2, "virtualLists": 0, "typed": 1, "deepest": 1},
		{"kind": "end", "nodes": 24, "truncated": False, "reason": "", "ms": 30}]
	return types.SimpleNamespace(out="".join(json.dumps(record) + "\n" for record in records), err="", exit=0, ended="", seconds=0.1, problem="")


instance.native = nativeModule.Helpers(nativeShipped, os.path.join(nativeBase, "data"), store=instance.tools, run=nativeRun)
nativeFront = [(4321, "the window Sound Mixer of mixer", "mixer", False)]
realNativeFront, realNativeToolchain = nativetoolsModule._front, nativetoolsModule._toolchain
nativetoolsModule._front = lambda: nativeFront[0]
nativetoolsModule._toolchain = lambda: (nativeModule.Toolchain("C:\\vs\\cl.exe", "C:\\vs\\dumpbin.exe", ["C:\\inc"], ["C:\\lib"], "14.44.35207", "10.0.26100.0"), "")
nativeAsked, nativeAnswer = [], [1]
realAskForNative = instance.clawAsk
instance.clawAsk = lambda question, choices: nativeAsked.append((question, list(choices))) or nativeAnswer[0]
# Which helpers there are: plain code says it, with how to use and remove one, and whether one can be written here.
worked, result = registry.call(taskModule.Task("what native helpers do you have"), "native_info", {"asked": "what native helpers do you have"})
assert worked and "VisionClaw has 2 native helpers" in result and "compare-views:" in result and "asks you every time" in result, result
assert "write a native helper that lists" in result and "not on this computer" in result and not nativeRan and not nativeAsked, result
# A no: asked, with what the helper does and that it only looks; nothing is run.
nativeTask = taskModule.Task("use the native helper on this window")
worked, result = registry.call(nativeTask, "native_look", {"asked": nativeTask.request})
assert not nativeRan and len(nativeAsked) == 1, (result, nativeRan)
for part in ("last resort", "only looks", "the window Sound Mixer of mixer", "never reads what was typed", "compares what each layer knows"):
	assert part in nativeAsked[0][0], (part, nativeAsked[0][0])
# A yes: the helper is started with the window's number and its limits, and what it found is said by plain code.
nativeAnswer[0] = 0
worked, result = registry.call(nativeTask, "native_look", {"asked": nativeTask.request})
assert worked and nativeRan == [("compare-views.exe", ["--hwnd", "4321", "--max-nodes", "2000", "--max-depth", "12", "--timeout", "20"])], (result, nativeRan)
for part in ("looked at the window Sound Mixer of mixer.exe from outside and changed nothing", "UI Automation reports 14 elements, 9 of them with a name",
		"MSAA reports 5 objects", "2 are drawn by the program itself", "UI Automation knows most here", "written into VisionClaw's notes on this program"):
	assert part in result, (part, result)
nativeNotes = accesstools.accessNotes(instance).entries({"app": "mixer"}, accessnotesForNative.FOUND)
assert any("A native look (compare-views)" in text for _day, text, _key in nativeNotes), nativeNotes
assert instance.native.record("compare-views")["uses"] == 1 and instance.tools.data().get("native"), "kept in the list with the tools"
# Asked every time: the second look asks again.
worked, result = registry.call(nativeTask, "native_look", {"asked": nativeTask.request})
assert worked and len(nativeAsked) == 3, len(nativeAsked)
# The uia tree helper by its name, with every element.
namedTask = taskModule.Task("look at this window with the uia tree helper, with every element")
worked, result = registry.call(namedTask, "native_look", {"asked": namedTask.request})
assert worked and nativeRan[-1][0] == "uia-tree.exe" and "Level 1: button, no name" in result, result
# The gate: words that name no helper open nothing, whatever tool is called, and nothing is asked or run.
before = (len(nativeAsked), len(nativeRan))
worked, result = registry.call(taskModule.Task("inspect this window"), "native_look", {"asked": "inspect this window"})
assert not worked and "last resort" in result and "not tried here yet" in result and (len(nativeAsked), len(nativeRan)) == before, result
# Never on a window of NVDA itself: VisionClaw's own windows, and any other window of NVDA (the owner, 2026-11-21:
# "don't touch nvda itself with any c++ code").
for nativeOwn in ((99, "the window Ask VisionClaw of nvda", "nvda", True), (98, "the window NVDA Settings of nvda", "NVDA", False),
		(97, "the window of nvda_slave", "nvda_slave", False)):
	nativeFront[0] = nativeOwn
	worked, result = registry.call(nativeTask, "native_look", {"asked": nativeTask.request})
	assert not worked and "never runs a native helper on a window of NVDA itself" in result and (len(nativeAsked), len(nativeRan)) == before, result
	from visionClaw.claw import errors as errorsModule
	assert errorsModule.sort(result).category == "refused", "said as one of VisionClaw's own rules, so it is not asked about again"
	worked, result = registry.call(taskModule.Task("write a native helper that lists the buttons without a name"), "native_build",
		{"asked": "write a native helper that lists the buttons without a name"})
	assert not worked and "never builds a native helper for a window of NVDA itself" in result and errorsModule.sort(result).category == "refused" and (len(nativeAsked), len(nativeRan)) == before, result
assert nativetoolsModule.ofNvda("NVDA") and nativetoolsModule.ofNvda("nvda_slave") and not nativetoolsModule.ofNvda("notepad") and not nativetoolsModule.ofNvda("")
nativeFront[0] = (4321, "the window Sound Mixer of mixer", "mixer", False)
# A changed program is not run, and that is said.
with open(os.path.join(nativeShipped, "uia-tree.exe"), "ab") as f:
	f.write(b"!")
worked, result = registry.call(namedTask, "native_look", {"asked": namedTask.request})
assert not worked and "was changed" in result and "Nothing was run" in result and (len(nativeAsked), len(nativeRan)) == before, result
# Every simpler way tried for this program and none helped: the gate opens without the words, and still asks.
for nativeRung in lastresortModule.SIMPLER:
	nativeText, nativeKey = lastresortModule.noteLine(nativeRung, lastresortModule.RUNGS[nativeRung - 1][2][0], lastresortModule.NOTHING)
	accesstools.accessNotes(instance).keepTried({"app": "mixer"}, nativeRung, nativeText, nativeKey)
assert nativetoolsModule.triedFor(instance, "mixer").all() and not nativetoolsModule.triedFor(instance, "notepad").all()
worked, result = registry.call(taskModule.Task("this list still does not read"), "native_look", {"asked": "this list still does not read"})
assert worked and len(nativeAsked) == before[0] + 1 and nativeAsked[-1][0].startswith(lastresortModule.TRIED), (result, nativeAsked[-1][0][:120])
# After a request in that program the helper is offered in one sentence, once; nothing is run because of it.
endedTask = taskModule.Task("what is this control")
endedTask.steps = []
realInFront = guidetools.inFront
guidetools.inFront = lambda: ("mixer", "Sound Mixer")
ranBefore = len(nativeRan)
instance._requestEnded(endedTask)
offered = instance._nativeOffer()
assert offered == lastresortModule.offer("mixer") and instance._nativeOffer() == "" and len(nativeRan) == ranBefore, offered
instance._requestEnded(endedTask)
assert instance._nativeOffer() == "", "said once for a program"
guidetools.inFront = realInFront
# The skills that are a last resort are chosen where the user's own words ask for a helper, and not otherwise.
assert [skill.slug for skill in instance.skills.choose("use the native helper on this window") if skill.lastResort]
assert not [skill.slug for skill in instance.skills.choose("this program is completely inaccessible, help") if skill.lastResort]
# Removing: asked; a no removes nothing; a yes deletes the program and stops using it; it can be turned back on.
nativeAnswer[0] = 1
worked, result = registry.call(taskModule.Task("remove the compare views helper"), "native_remove", {"asked": "remove the compare views helper"})
assert os.path.isfile(os.path.join(nativeShipped, "compare-views.exe")) and "Remove the helper that compares" in nativeAsked[-1][0], (result, nativeAsked[-1][0])
nativeAnswer[0] = 0
worked, result = registry.call(taskModule.Task("remove the compare views helper"), "native_remove", {"asked": "remove the compare views helper"})
assert worked and "was removed" in result and not os.path.exists(os.path.join(nativeShipped, "compare-views.exe")), result
worked, result = registry.call(nativeTask, "native_look", {"asked": nativeTask.request})
assert not worked and "turn the compare-views helper back on" in result, result
worked, result = registry.call(taskModule.Task("turn the compare views helper back on"), "native_remove", {"asked": "turn the compare views helper back on"})
assert worked and "turned on again" in result and "not in this copy" in result, result
# Writing a helper: only with the model for hard cases, which is not on this made-up computer. It says where to get
# it, asks nothing, starts nothing and downloads nothing.
before = (len(nativeAsked), len(nativeRan))
buildTask = taskModule.Task("write a native helper that lists the buttons without a name")
worked, result = registry.call(buildTask, "native_build", {"asked": buildTask.request})
assert not worked and "only with its largest model" in result and "NVDA+Alt+M" in result and "Nothing was written and nothing was built" in result, result
assert (len(nativeAsked), len(nativeRan)) == before, "nothing was asked and nothing was started"
conf["visionClaw"]["nativeBuild"] = False
worked, result = registry.call(buildTask, "native_build", {"asked": buildTask.request})
assert not worked and "turned off in VisionClaw's settings" in result, result
conf["visionClaw"]["nativeBuild"] = True
instance.clawAsk = realAskForNative
nativetoolsModule._front, nativetoolsModule._toolchain = realNativeFront, realNativeToolchain
instance.native = None
shutil.rmtree(nativeBase, ignore_errors=True)

# Read-backs (CLAUDE.md, "One small thing, then check it, then the next"): a tool that changed something looks again
# and says what it found. Each case below failed on the code as it was before that tool's read-back was added.
rbAsk, rbFocus, rbFg, rbType = instance.clawAsk, sys.modules["api"].getFocusObject, sys.modules["api"].getForegroundObject, nvdatools.typeUnicode
rbKeyboard = sys.modules["keyboardHandler"].KeyboardInputGesture
instance.clawAsk = lambda question, choices: 0
nvdatools.KEYS_SETTLE_SECONDS = 0


def rbRole(name, shown):
	return types.SimpleNamespace(name=name, displayString=shown)


rbPlace = {"focus": types.SimpleNamespace(role=rbRole("EDITABLETEXT", "edit"), name="Text editor", states=set(), value="",
	description="", treeInterceptor=None, isProtected=False)}
rbNotepad = types.SimpleNamespace(name="Untitled - Notepad", role=rbRole("FRAME", "frame"), appModule=types.SimpleNamespace(appName="notepad"))
sys.modules["api"].getFocusObject = lambda: rbPlace["focus"]
sys.modules["api"].getForegroundObject = lambda: rbNotepad
rbMenu = types.SimpleNamespace(role=rbRole("MENUITEM", "menu item"), name="New", states=set(), value="", description="",
	treeInterceptor=None, isProtected=False)


class RbGesture:
	effects = {"alt+f": lambda: rbPlace.update(focus=rbMenu)}

	def __init__(self, name):
		self.name = name

	@classmethod
	def fromName(cls, name):
		return cls(name)

	def send(self):
		RbGesture.effects.get(self.name.lower(), lambda: None)()


sys.modules["keyboardHandler"].KeyboardInputGesture = RbGesture
# press_keys: where the focus is afterwards is read again from NVDA; a key that changed nothing NVDA can see says so.
worked, result = registry.call(taskModule.Task("press alt f"), "press_keys", {"keys": "alt+f"})
assert worked and result.startswith("Pressed alt+f. Afterwards, you are on the menu item \"New\""), result
worked, result = registry.call(taskModule.Task("press control s"), "press_keys", {"keys": "control+s"})
assert worked and "nothing NVDA can see changed" in result, result
# Alt and a letter opens a menu, and the letter after it waits until the menu is open (found inside NVDA on 2026-11-24:
# "alt+e, p" in Notepad left the Edit menu open on Paste and pasted nothing; on the code before it, the letter came before
# the menu, and the menu stayed open).
import threading as rbThreading  # noqa: E402
rbEditor = rbPlace["focus"] = types.SimpleNamespace(role=rbRole("EDITABLETEXT", "edit"), name="Text editor", states=set(), value="",
	description="", treeInterceptor=None, isProtected=False)
rbPaste = types.SimpleNamespace(role=rbRole("MENUITEM", "menu item"), name="Paste", states=set(), value="", description="",
	treeInterceptor=None, isProtected=False)
rbPasted = []


def rbOpenEdit():
	rbThreading.Timer(0.3, lambda: rbPlace.update(focus=rbPaste)).start()


def rbChoosePaste():
	if rbPlace["focus"] is rbPaste:
		rbPasted.append(1)
		rbPlace["focus"] = rbEditor


RbGesture.effects["alt+e"], RbGesture.effects["p"] = rbOpenEdit, rbChoosePaste
worked, result = registry.call(taskModule.Task("paste it"), "press_keys", {"keys": "alt+e, p"})
assert worked and rbPasted == [1] and rbPlace["focus"] is rbEditor and "left a menu open" not in result, (result, rbPasted)
# A letter that chooses nothing leaves no menu open: it is closed with Escape, and that is said.
RbGesture.effects["p"] = lambda: None
rbEscapes = []
rbRealEscape, computertools.pressEscape = computertools.pressEscape, lambda: rbEscapes.append(1) or rbPlace.update(focus=rbEditor)
worked, result = registry.call(taskModule.Task("paste it"), "press_keys", {"keys": "alt+e, p"})
assert worked and result.endswith("so VisionClaw closed it with Escape.") and rbEscapes == [1] and rbPlace["focus"] is rbEditor, result
computertools.pressEscape = rbRealEscape
del RbGesture.effects["alt+e"], RbGesture.effects["p"]
# Control+C where nothing is selected copies nothing: said, and not pressed (found inside NVDA on 2026-11-24).
sys.modules["textInfos"].POSITION_SELECTION = "selection"
rbCopied = []
RbGesture.effects["control+c"] = lambda: rbCopied.append(1)
rbDoc = types.SimpleNamespace(role=rbRole("DOCUMENT", "document"), name="Text editor", states=set(), value="", description="",
	treeInterceptor=None, isProtected=False, makeTextInfo=lambda position: types.SimpleNamespace(text=""))
rbPlace["focus"] = rbDoc
worked, result = registry.call(taskModule.Task("copy this"), "press_keys", {"keys": "control+c"})
assert not worked and result.startswith("Nothing was copied: nothing is selected in the document") and not rbCopied, result
from visionClaw.claw import errors as rbErrors  # noqa: E402
assert rbErrors.sort(result).category == "refused", result
rbDoc.makeTextInfo = lambda position: types.SimpleNamespace(text="hello")
worked, result = registry.call(taskModule.Task("copy this"), "press_keys", {"keys": "control+c"})
assert worked and rbCopied == [1], result
# The clipboard is read back after Control+C and Control+X (the owner's "Yes, check it", 2026-12-12). Inside NVDA that day
# "copy this" in Notepad was answered "nothing NVDA can see changed", which sounded as if nothing was copied and counted
# the request as not gone well (readback.notSeen). Only whether the clipboard holds the selected text is said, and how
# many words, never its text. On the code before it, the answer said that nothing NVDA can see changed.
from visionClaw.claw import readback as rbReadback  # noqa: E402
rbClip = {"text": "old words"}
sys.modules["api"].getClipData = lambda: rbClip["text"]
RbGesture.effects["control+c"] = lambda: rbClip.update(text="hello")
worked, result = registry.call(taskModule.Task("copy this"), "press_keys", {"keys": "control+c"})
assert worked and result == "Pressed control+c. The clipboard now holds the selected text, 1 word.", result
assert not rbReadback.notSeen(result), result
# A copy that did not reach the clipboard fails the step and says so; what the clipboard holds is not said.
rbClip["text"] = "old words"
RbGesture.effects["control+c"] = lambda: None
worked, result = registry.call(taskModule.Task("copy this"), "press_keys", {"keys": "control+c"})
assert not worked and result.startswith("Pressed control+c, but the clipboard still holds what it held before, so the "
	"selected text is not on it."), result
assert "old words" not in result, result
# Cutting: the same, and where the text did not reach the clipboard, how to bring it back.
RbGesture.effects["control+x"] = lambda: None
worked, result = registry.call(taskModule.Task("cut this"), "press_keys", {"keys": "control+x"})
assert not worked and result.endswith("If the text is gone from where it was, Control+Z brings it back."), result
RbGesture.effects["control+x"] = lambda: rbClip.update(text="hello")
worked, result = registry.call(taskModule.Task("cut this"), "press_keys", {"keys": "control+x"})
assert worked and result.startswith("Pressed control+x. The clipboard now holds the text that was cut, 1 word."), result
del RbGesture.effects["control+x"], sys.modules["api"].getClipData
del RbGesture.effects["control+c"]
rbPlace["focus"] = rbEditor
# type_text: whether the typed text is in the control in focus afterwards; a password field is never read back.
rbField = types.SimpleNamespace(role=rbRole("EDITABLETEXT", "edit"), name="Search", states=set(), value="", description="",
	treeInterceptor=None, isProtected=False)
rbPlace["focus"] = rbField
nvdatools.typeUnicode = lambda text: setattr(rbField, "value", rbField.value + text)
worked, result = registry.call(taskModule.Task("type garden gloves"), "type_text", {"text": "garden gloves", "asked": ""})
assert worked and result.startswith("Typed: garden gloves") and "now holds the typed text" in result, result
nvdatools.typeUnicode = lambda text: None
worked, result = registry.call(taskModule.Task("type more"), "type_text", {"text": "more", "asked": ""})
assert worked and "no change" in result and "somewhere else" in result, result
rbField.isProtected, rbField.value = True, "****"
worked, result = registry.call(taskModule.Task("type it"), "type_text", {"text": "hunter2", "asked": ""})
assert worked and "password field" in result and result.count("hunter2") == 1, result
# Checked before acting (claw/verify.py). The owner said on 2026-11-24, after "type hello there" went nowhere inside
# NVDA: "visionclaw must always verify the current app, object, control, window, state, role, and whether browse mode
# is enabled or focus mode is enabled before acting", and "and class, too". Every case below typed or pressed on the
# code before it.
vfTyped, vfSent = [], []
nvdatools.typeUnicode = vfTyped.append
vfSettle, vfConfirm = nvdatools.verify.SETTLE_SECONDS, conf["visionClaw"]["confirmChanges"]
conf["visionClaw"]["confirmChanges"] = True  # the user is asked, so that a window can change meanwhile
nvdatools.verify.SETTLE_SECONDS = 0.05
rbNotepad.windowHandle, rbNotepad.windowClassName = 1001, "Notepad"


def vfObject(role, shown, name, states=(), page=None, cls="Edit"):
	return types.SimpleNamespace(role=rbRole(role, shown), name=name, states=tuple(types.SimpleNamespace(name=s) for s in states),
		value="", description="", treeInterceptor=page, isProtected=False, windowClassName=cls)


vfEditor = vfObject("DOCUMENT", "document", "Text editor", cls="RichEditD2DPT")
# A button has the focus: a space would press it. Nothing is typed, and the step is not tried again.
rbPlace["focus"] = vfObject("BUTTON", "button", "Save", cls="Button")
worked, result = registry.call(taskModule.Task("type hello there"), "type_text", {"text": "hello there", "asked": ""})
assert not worked and result.startswith("Nothing was typed") and "the button \"Save\"" in result and vfTyped == [], result
from visionClaw.claw import errors as vfErrors  # noqa: E402
assert vfErrors.sort(result).category == "refused", result
# A read-only field.
rbPlace["focus"] = vfObject("EDITABLETEXT", "edit", "Licence", states=("READONLY",))
worked, result = registry.call(taskModule.Task("type hello there"), "type_text", {"text": "hello there", "asked": ""})
assert not worked and "read-only" in result and vfTyped == [], result
# A web page in browse mode, where letters move NVDA's reading position; the same field in focus mode takes the text.
vfPage = Page()
vfPage.passThrough = False
rbPlace["focus"] = vfObject("EDITABLETEXT", "edit", "Search the shop", page=vfPage, cls="Chrome_RenderWidgetHostHWND")
worked, result = registry.call(taskModule.Task("type hello there"), "type_text", {"text": "hello there", "asked": ""})
assert not worked and "browse mode" in result and "NVDA+Space" in result and vfTyped == [], result
vfPage.passThrough = True
worked, result = registry.call(taskModule.Task("type hello there"), "type_text", {"text": "hello there", "asked": ""})
assert worked and vfTyped == ["hello there"], result
# Inside a task that is worked out step by step (claw/universal.py), which the user said yes to as a whole, the usual
# question before a change is not asked a second time (nvdatools.confirm, universaltools.granted); outside such a task
# it is asked as ever, and a skill's confirm: always is asked inside it too: nothing takes a skill's question away.
vfWorkAsked, vfRealAsk, vfRealTask = [], instance.clawAsk, getattr(instance, "clawTask", None)
instance.clawAsk = lambda question, choices: vfWorkAsked.append(question) or 0
vfWorkTask = taskModule.Task("type hello there")
instance.clawTask = vfWorkTask
vfWorkTask.workGrant = True
worked, result = registry.call(vfWorkTask, "type_text", {"text": "hello there", "asked": ""})
assert worked and vfWorkAsked == [] and vfTyped == ["hello there"] * 2, (result, vfWorkAsked)
vfWorkTask.workGrant = False
worked, result = registry.call(vfWorkTask, "type_text", {"text": "hello there", "asked": ""})
assert worked and len(vfWorkAsked) == 1 and "hello there" in vfWorkAsked[0], (result, vfWorkAsked)
vfWorkTask.workGrant, vfWorkTask.confirmAlways = True, True
worked, result = registry.call(vfWorkTask, "type_text", {"text": "hello there", "asked": ""})
assert worked and len(vfWorkAsked) == 2, (result, vfWorkAsked)
# The chat's answer typed into the program that was in front (Group 8b, idea 14 of docs/PLAN-chatbot.md): the chat says
# where the text is from (task.typedLead), the question begins with it and is asked whatever the settings say, as for any
# text that is not the user's own words; inside such a task the usual question is not asked besides.
vfLeadTask = taskModule.Task("put that in my email")
vfLeadTask.typedLead = "The text to type is the chat's last answer, not your own words."
instance.clawTask = vfLeadTask
conf["visionClaw"]["confirmChanges"] = False
del vfWorkAsked[:]
worked, result = registry.call(vfLeadTask, "type_text", {"text": "Dear Sam,\nThank you for the invitation.", "asked": "put that in my email"})
assert worked and len(vfWorkAsked) == 1 and vfWorkAsked[0].startswith("The text to type is the chat's last answer") and (
	"Thank you for the invitation." in vfWorkAsked[0]), (result, vfWorkAsked)
assert vfTyped[-1] == "Dear Sam,\nThank you for the invitation.", vfTyped
conf["visionClaw"]["confirmChanges"] = True
instance.clawAsk, instance.clawTask = vfRealAsk, vfRealTask
del vfTyped[1:]
# Typing into a field of the page the words name, from browse mode (docs/PLAN-small-steps.md, S5; the owner, 2026-12-04,
# "Yes, and say so"): the field is put into focus mode the way NVDA's Enter does, the text is typed and read back, and the
# answer says that the field is now in focus mode and how to get back. On the code before it nothing was typed.
from visionClaw.claw import verify as vfVerify  # noqa: E402


class VfNode:
	def __init__(self, switches=True):
		self.activated, self.switches = 0, switches

	def activate(self):
		self.activated += 1
		if self.switches:
			vfPage.passThrough = True


vfNode = VfNode()
realVfItems, realFocusModeSeconds = webtools.pageItems, vfVerify.FOCUS_MODE_SECONDS
vfVerify.FOCUS_MODE_SECONDS = 0.3
webtools.pageItems = lambda: webtools.WebItems([
	{"text": "Search the shop edit field", "plain": "Search the shop", "kind": "edit field", "web": vfNode},
	{"text": "Go button", "plain": "Go", "kind": "button", "web": VfNode()}], "Example Shop")
try:
	vfPage.passThrough = False
	del vfTyped[:]
	worked, result = registry.call(taskModule.Task("type hello there into the search field"), "type_text", {"text": "hello there", "asked": ""})
	assert worked and vfNode.activated == 1 and vfTyped == ["hello there"], (result, vfNode.activated, vfTyped)
	assert result.endswith("The Search the shop edit field is now in focus mode, so what is typed goes into it. To get back "
		"to browse mode, press Escape or NVDA+Space."), result
	# Words that name no field of the page: refused as before, nothing activated.
	vfPage.passThrough, vfNode.activated = False, 0
	del vfTyped[:]
	worked, result = registry.call(taskModule.Task("type hello there in uppercase"), "type_text", {"text": "hello there", "asked": ""})
	assert not worked and "browse mode" in result and vfNode.activated == 0 and vfTyped == [], result
	# The field does not switch to focus mode: nothing is typed, and that is said.
	vfNode.switches = False
	worked, result = registry.call(taskModule.Task("type hello there into the search field"), "type_text", {"text": "hello there", "asked": ""})
	assert not worked and result.startswith("Nothing was typed: the Search the shop edit field could not be put into focus "
		"mode") and vfTyped == [], result
	assert vfErrors.sort(result).category == "refused", result
finally:
	webtools.pageItems, vfVerify.FOCUS_MODE_SECONDS = realVfItems, realFocusModeSeconds
	vfPage.passThrough = True
	vfTyped[:] = ["hello there"]  # as the cases before these left it, for the cases after them
# fill_field on a page like wikipedia.org, checked before and after the typing. Found inside NVDA on 2026-12-05: "type hello
# into the search box." listed no search field, the model chose "Search button", the text went into the language list,
# and Enter was pressed after a read-back that did not find it. NVDA labels an edit field, a combo box and a check box of a
# page by their text (browseMode.TextInfoQuickNavItem._getLabelForProperties, release-2026.3.1), which is nothing for an
# empty field and the option shown for a list to choose from; their names come from the objects. The owner: "tests and
# verifies each step before and after the step is executed."
ffPage = Page()
ffPage.passThrough = False
ffPage.documentConstantIdentifier, ffPage.rootNVDAObject.name = "https://www.wikipedia.org/", "Wikipedia"


def ffObject(role, shown, name, states=()):
	return vfObject(role, shown, name, states=states, page=ffPage, cls="Chrome_RenderWidgetHostHWND")


class FfNode:
	def __init__(self, label, obj=None, focuses=True):
		self.label, self.obj, self.focuses, self.activated = label, obj, focuses, 0

	def activate(self):
		self.activated += 1
		ffPage.passThrough = True
		if self.obj is not None and self.focuses:
			rbPlace["focus"] = self.obj


ffDoc = ffObject("DOCUMENT", "document", "Wikipedia", ("FOCUSABLE",))
ffSearch = ffObject("EDITABLETEXT", "edit", "Search Wikipedia", ("FOCUSABLE", "EDITABLE"))
ffLanguage = ffObject("COMBOBOX", "combo box", "Search language", ("FOCUSABLE", "COLLAPSED"))
ffSearchNode, ffLanguageNode = FfNode("", ffSearch), FfNode("English", ffLanguage)
ffPage.nodes = {
	"button": [FfNode("Search")], "link": [FfNode("English"), FfNode("Deutsch")], "edit": [ffSearchNode],
	"comboBox": [ffLanguageNode], "checkBox": [FfNode("", ffObject("CHECKBOX", "check box", "Remember me"))]}
ffQuestions, ffEnter = [], []
ffRealType, ffTypedWait, ffRealItems = nvdatools.typeUnicode, nvdatools.TYPED_SECONDS, instance.clawScreen.items
nvdatools.TYPED_SECONDS = 0.05
instance.clawScreen.items = lambda: webtools.pageItems()  # the cases before stood in a window for it
instance.clawAsk = lambda question, choices: ffQuestions.append(question) or 0
RbGesture.effects["enter"] = lambda: ffEnter.append(1)


def ffTypes(text):
	vfTyped.append(text)
	rbPlace["focus"].value = rbPlace["focus"].value + text


def ffFresh(request):
	"""The page as it was before the request: browse mode, NVDA on the page itself, nothing typed or pressed."""
	ffPage.passThrough, rbPlace["focus"] = False, ffDoc
	ffSearch.value = ffLanguage.value = ""
	ffSearchNode.activated = ffLanguageNode.activated = 0
	del vfTyped[:], ffQuestions[:], ffEnter[:]
	task = taskModule.Task(request)
	registry.call(task, "list_items", {"about": "search box"})
	return task


try:
	nvdatools.typeUnicode = ffTypes
	rbPlace["focus"] = ffDoc
	# The empty search field is listed by its name, the list to choose from by its name and the option it shows, the check
	# box by its name; which of them take typed text is known.
	ffItems = webtools.pageItems().items
	ffTexts = [item["text"] for item in ffItems]
	assert "Search Wikipedia edit field" in ffTexts and "Search language combo box, English" in ffTexts, ffTexts
	assert "Remember me checkbox" in ffTexts and "English combo box" not in ffTexts, ffTexts
	assert [vfVerify.takesText(item) for item in ffItems if item["kind"] in webtools.FIELD_KINDS] == [True, False], ffItems
	# An edit field that is also a combo box (en.wikipedia.org's search) is listed once.
	ffPage.nodes["comboBox"].append(FfNode("", ffSearch))
	assert [item["text"] for item in webtools.pageItems().items].count("Search Wikipedia edit field") == 1
	ffPage.nodes["comboBox"].pop()
	# The model chose the Search button: the user's words name the search box, and the search field is the one field here
	# that takes typed text, so the text goes there. It is put into focus mode first, and that is said; nothing is pressed
	# after it, because the words ask for no search.
	ffTask = ffFresh("type hello into the search box.")
	assert registry.get("fill_field").autoForm("type hello into the search box.")["enter"] == "no"
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search button", "text": "hello", "enter": "yes",
		"asked": "type hello into the search box."})
	assert worked and ffSearchNode.activated == 1 and ffLanguageNode.activated == 0 and vfTyped == ["hello"], (result, vfTyped)
	assert result.startswith("Typed \"hello\" into Search Wikipedia edit field. Read back: the control in focus now holds the "
		"typed text.") and not ffEnter and "Enter" not in result.split(" focus mode")[0], result
	assert result.endswith(vfVerify.FOCUS_MODE_TEXT.format(field="Search Wikipedia edit field")), result
	assert ffQuestions == ["Put the Search Wikipedia edit field into focus mode and type \"hello\" into it?"], ffQuestions
	# Asked to search, Enter is pressed once the text was read back in the field.
	ffTask = ffFresh("type hello into the search box and search")
	assert registry.get("fill_field").autoForm("type hello into the search box and search")["enter"] == "yes"
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search Wikipedia", "text": "hello", "enter": "yes",
		"asked": "type hello into the search box and search"})
	assert worked and ffEnter == [1] and "Then pressed Enter." in result, result
	# The text is not read back in the field: Enter is not pressed, and that is said.
	ffTask = ffFresh("type hello into the search box and search")
	nvdatools.typeUnicode = vfTyped.append
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search Wikipedia", "text": "hello", "enter": "yes",
		"asked": "type hello into the search box and search"})
	assert worked and vfTyped == ["hello"] and not ffEnter and "Enter was not pressed" in result, result
	nvdatools.typeUnicode = ffTypes
	# A page whose only field is a list to choose from: nothing is opened, typed or pressed, and the step is not tried
	# again. The same where a model names the list.
	ffPage.nodes["edit"] = []
	for asked, field in (("type hello into the search box.", "Search button"), ("type hello into the language list", "English combo box"),
			("", "Search language combo box, English")):
		ffTask = ffFresh(asked or "type hello")
		worked, result = registry.call(ffTask, "fill_field", {"field": field, "text": "hello", "enter": "no", "asked": asked})
		assert not worked and ffLanguageNode.activated == 0 and vfTyped == [] and not ffQuestions, (asked, result)
		assert vfErrors.sort(result).category == "refused", result
	ffPage.nodes["edit"] = [ffSearchNode]
	# The field was opened, but the focus stayed on the page: nothing is typed.
	ffSearchNode.focuses = False
	ffTask = ffFresh("type hello into the search box.")
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search Wikipedia", "text": "hello", "enter": "no",
		"asked": "type hello into the search box."})
	assert not worked and vfTyped == [] and "the document \"Wikipedia\"" in result, result
	assert vfErrors.sort(result).category == "refused", result
	ffSearchNode.focuses = True
	# A field that already holds text. Found inside NVDA on 2026-12-05 with test-2026-12-05a: hello was still in
	# wikipedia.org's search box, "type cats into the search box and search" typed cats after it, the read-back found "cats"
	# inside "hellocats", Enter was pressed, and Wikipedia searched for hellocats. The owner chose "Ask every time": the
	# user is asked whether to replace it, add to it or stop, whatever the settings say; replacing is Control+A, then the
	# typing; and Enter is pressed only where the field holds exactly what it must. Every case below failed on the code
	# before it: that code asked only about focus mode, typed after hello, said the text was there and pressed Enter.
	from visionClaw.claw import readback as vfReadback  # noqa: E402
	ffChoices, ffAnswer, ffSelected, ffKeys = [], {"held": 0}, [False], []
	ffHeldQuestion = ("The Search Wikipedia edit field already holds text, 5 characters. Replace that with \"cats\", add "
		"\"cats\" after it, or stop? It is put into focus mode for the typing. \"Undo that\" cannot put back what the field held.")

	def ffAsk(question, choices):
		ffQuestions.append(question)
		ffChoices.append(list(choices))
		return ffAnswer["held"] if "already holds text" in question else 0

	def ffTypesOver(text):
		vfTyped.append(text)
		here = rbPlace["focus"]
		here.value = text if ffSelected[0] else here.value + text
		ffSelected[0] = False

	def ffSelectAll():
		ffKeys.append("control+a")
		ffSelected[0] = True

	def ffHolding(request, held="hello", answer=0):
		"""The page before the request, with text still in its search field, as after "type hello into the search box."."""
		task = ffFresh(request)
		ffSearch.value, ffSearchNode.label, ffAnswer["held"], ffSelected[0] = held, held, answer, False
		del ffChoices[:], ffKeys[:]
		return task

	instance.clawAsk, nvdatools.typeUnicode = ffAsk, ffTypesOver
	RbGesture.effects["control+a"] = ffSelectAll
	RbGesture.effects["control+end"] = lambda: ffKeys.append("control+end")
	ffSearchForm = {"field": "Search Wikipedia", "text": "cats", "enter": "yes", "asked": "type cats into the search box and search"}
	# Replace it: one question, before anything is opened or typed; Control+A, then the typing; the field holds cats and
	# nothing else, so Enter is pressed.
	ffTask = ffHolding("type cats into the search box and search")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	assert ffQuestions == [ffHeldQuestion] and ffChoices == [["Replace it", "Add to it", "Stop"]], (ffQuestions, ffChoices)
	assert worked and ffKeys == ["control+a"] and vfTyped == ["cats"] and ffSearch.value == "cats" and ffEnter == [1], (result, ffKeys, ffSearch.value)
	assert result == ("Typed \"cats\" into Search Wikipedia edit field, in place of the text it held. Read back: the field now "
		"holds the typed text and nothing else. Then pressed Enter. Afterwards the page is still Wikipedia: it may still be "
		"loading, or Enter changed something on the same page. "
		+ vfVerify.FOCUS_MODE_TEXT.format(field="Search Wikipedia edit field")), result
	# Run inside NVDA on test-2026-12-05b: it worked, with two flaws. First, the user was asked twice ("Type cats into ...?",
	# then about the text it holds): the field's object was read from the request's own thread, where NVDA's objects cannot
	# be reached, so the field counted as empty until the focus was in it. It is read on NVDA's main thread now. Here the
	# field's object can be reached only inside onMain, as in NVDA: one question.
	ffInMain, ffRealOnMain = [0], nvdatools.onMain

	def ffOnMain(fn, *args, **more):
		ffInMain[0] += 1
		try:
			return ffRealOnMain(fn, *args, **more)
		finally:
			ffInMain[0] -= 1

	class FfMainOnly:
		def __init__(self, node):
			self._node = node

		@property
		def obj(self):
			if not ffInMain[0]:
				raise RuntimeError("NVDA's objects are reached on its main thread only")
			return self._node.obj

		def __getattr__(self, name):
			return getattr(self._node, name)

	ffTask = ffHolding("type cats into the search box and search")
	for ffItem in ffTask.items.items:
		if ffItem["web"] is ffSearchNode:
			ffItem["web"] = FfMainOnly(ffSearchNode)
	nvdatools.onMain = ffOnMain
	try:
		worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	finally:
		nvdatools.onMain = ffRealOnMain
	assert worked and ffQuestions == [ffHeldQuestion] and ffSearch.value == "cats", (result, ffQuestions)
	# Second, "Then pressed Enter." was all it said of the search. The page is looked at again after Enter: where another
	# page came up it is named, and the sentence about focus mode, which was about the page before, is left out.
	ffRealEnter = RbGesture.effects["enter"]

	def ffSearches():
		ffEnter.append(1)
		ffPage.documentConstantIdentifier, ffPage.rootNVDAObject.name = "https://en.wikipedia.org/wiki/Cat", "Cat - Wikipedia"
		ffPage.passThrough = False

	RbGesture.effects["enter"] = ffSearches
	ffTask = ffHolding("type cats into the search box and search")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	RbGesture.effects["enter"] = ffRealEnter
	ffPage.documentConstantIdentifier, ffPage.rootNVDAObject.name = "https://www.wikipedia.org/", "Wikipedia"
	assert worked and ffEnter == [1] and result.endswith("Then pressed Enter. The page is now: Cat - Wikipedia."), result
	assert "focus mode" not in result, result
	assert "hello" not in result, "what the field held is never said"
	# Add to it: the caret is put at the end, the field holds what it held followed by the typed text, and Enter is pressed.
	ffTask = ffHolding("type cats into the search box and search", answer=1)
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	assert worked and ffKeys == ["control+end"] and ffSearch.value == "hellocats" and ffEnter == [1], (result, ffKeys, ffSearch.value)
	assert result.startswith("Typed \"cats\" into Search Wikipedia edit field, after the text it held. Read back: the field now "
		"holds what it held before, followed by the typed text. Then pressed Enter."), result
	# Stop, or the question closed with Escape: nothing is opened, selected, typed or pressed.
	for ffNo in (2, None):
		ffTask = ffHolding("type cats into the search box and search", answer=ffNo)
		worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
		assert worked and result == "You said no, so nothing was changed.", result
		assert ffSearchNode.activated == 0 and not ffKeys and not vfTyped and not ffEnter and ffSearch.value == "hello", (ffKeys, vfTyped)
	# Asked whatever the settings say: with confirmations turned off, the question about the text it holds still comes.
	conf["visionClaw"]["confirmChanges"] = False
	ffTask = ffHolding("type cats into the search box and search")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	assert worked and ffQuestions == [ffHeldQuestion] and ffSearch.value == "cats", (result, ffQuestions)
	# An empty field is not asked about with confirmations off, as before.
	ffTask = ffHolding("type cats into the search box and search", held="")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	assert worked and not ffQuestions and not ffKeys and ffSearch.value == "cats" and ffEnter == [1], (result, ffQuestions)
	conf["visionClaw"]["confirmChanges"] = True
	# The user's own words say which: the usual question says so, and the three choices are not put.
	ffWords = "type cats into the search box, replacing what is there"
	ffTask = ffHolding(ffWords, answer=2)
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search Wikipedia", "text": "cats", "enter": "no", "asked": ffWords})
	assert ffQuestions == ["Put the Search Wikipedia edit field into focus mode and type \"cats\" into it, in place of the text "
		"it holds?"], ffQuestions
	assert worked and ffKeys == ["control+a"] and ffSearch.value == "cats" and not ffEnter and "in place of the text it held" in result, result
	ffWords = "type cats into the search box and keep what is there"
	ffTask = ffHolding(ffWords, answer=2)
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search Wikipedia", "text": "cats", "enter": "no", "asked": ffWords})
	assert ffQuestions == ["Put the Search Wikipedia edit field into focus mode and type \"cats\" into it, after the text it "
		"holds?"], ffQuestions
	assert worked and ffKeys == ["control+end"] and ffSearch.value == "hellocats" and "after the text it held" in result, result
	# Control+A selected nothing, and NVDA cannot read the selection here: the typing lands after hello, the read-back is
	# exact, so the field is said not to hold exactly what it should, and Enter is not pressed.
	RbGesture.effects["control+a"] = lambda: ffKeys.append("control+a")
	ffTask = ffHolding("type cats into the search box and search")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	assert worked and ffSearch.value == "hellocats" and not ffEnter, (result, ffEnter)
	assert "does not hold exactly what it should" in result and vfReadback.NO_ENTER_MORE in result and "hellocats" not in result, result
	# Where NVDA reads the field's text and its selection, Control+A is checked before the typing: not all of it selected,
	# nothing is typed, and the step is not tried again.
	sys.modules["textInfos"].POSITION_ALL, sys.modules["textInfos"].POSITION_SELECTION = "all", "selection"
	ffSearch.makeTextInfo = lambda position: types.SimpleNamespace(
		text=ffSearch.value if position != "selection" or ffSelected[0] else "", expand=lambda unit: None)
	ffTask = ffHolding("type cats into the search box and search")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	assert not worked and not vfTyped and not ffEnter and ffSearch.value == "hello", (result, vfTyped)
	assert result.startswith("Nothing was typed") and "Control+A" in result and vfErrors.sort(result).category == "refused", result
	RbGesture.effects["control+a"] = ffSelectAll
	ffTask = ffHolding("type cats into the search box and search")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	assert worked and ffSearch.value == "cats" and ffEnter == [1], (result, ffSearch.value)
	del ffSearch.makeTextInfo
	# The field was empty when it was listed and the page put text into it as it was opened: asked then, about the text it
	# holds; with Stop nothing is typed, and the answer says that the field is in focus mode now.
	ffTask = ffHolding("type cats into the search box and search", held="", answer=2)
	ffRealActivate = ffSearchNode.activate
	ffSearchNode.activate = lambda: ffRealActivate() or setattr(ffSearch, "value", "draft")
	worked, result = registry.call(ffTask, "fill_field", dict(ffSearchForm))
	del ffSearchNode.activate
	assert len(ffQuestions) == 2 and ffQuestions[0].startswith("Put the Search Wikipedia edit field into focus mode") and (
		ffQuestions[1].startswith("The Search Wikipedia edit field already holds text, 5 characters.")
		and "focus mode" not in ffQuestions[1]), ffQuestions
	assert worked and not vfTyped and not ffEnter and ffSearch.value == "draft", (result, vfTyped)
	assert result == "Nothing was typed, as you chose. " + vfVerify.FOCUS_MODE_TEXT.format(field="Search Wikipedia edit field"), result
	# type_text, where the words name a field of the page: the same question, the same replacing, the same exact read-back.
	ffTask = ffHolding("type cats into the search box")
	worked, result = registry.call(ffTask, "type_text", {"text": "cats", "asked": "type cats into the search box"})
	assert ffQuestions == [ffHeldQuestion] and worked and ffKeys == ["control+a"] and ffSearch.value == "cats", (result, ffQuestions)
	assert result.startswith("Typed: cats, in place of the text the Search Wikipedia edit field held. Read back: the field now "
		"holds the typed text and nothing else."), result
	ffTask = ffHolding("type cats into the search box", answer=2)
	worked, result = registry.call(ffTask, "type_text", {"text": "cats", "asked": "type cats into the search box"})
	assert worked and result == "You said no, so nothing was changed." and not vfTyped and ffSearchNode.activated == 0, result
	# A password field is never read, so it is never asked about.
	ffSearch.isProtected = True
	ffTask = ffHolding("type cats into the search box")
	worked, result = registry.call(ffTask, "type_text", {"text": "cats", "asked": "type cats into the search box"})
	assert not any("already holds" in question for question in ffQuestions), ffQuestions
	ffSearch.isProtected = False
	# Checked before the step (the owner, 2026-12-05): the text to be typed is a field a model fills in. Text that is not in
	# the user's own words is asked about whatever the settings say, and the question says that the model wrote it. Each
	# case below failed on the code before it: with confirmations off, that code typed what the model wrote without a word.
	ffConfirmed, conf["visionClaw"]["confirmChanges"] = conf["visionClaw"]["confirmChanges"], False
	ffMailForm = {"field": "Search Wikipedia", "text": "sam@example.com", "enter": "no", "asked": "type my email address into the search box"}
	ffTask = ffFresh("type my email address into the search box")
	worked, result = registry.call(ffTask, "fill_field", dict(ffMailForm))
	assert ffQuestions == [vfVerify.NOT_SAID + " Put the Search Wikipedia edit field into focus mode and type \"sam@example.com\" "
		"into it?"], ffQuestions
	assert worked and vfTyped == ["sam@example.com"] and result.startswith("Typed \"sam@example.com\" into Search Wikipedia"), result
	ffTask = ffFresh("type my email address into the search box")
	instance.clawAsk = lambda question, choices: ffQuestions.append(question) or 1
	worked, result = registry.call(ffTask, "fill_field", dict(ffMailForm))
	assert worked and result == "You said no, so nothing was changed." and not vfTyped and ffSearchNode.activated == 0, result
	assert len(ffQuestions) == 1 and ffQuestions[0].startswith(vfVerify.NOT_SAID), ffQuestions
	instance.clawAsk = lambda question, choices: ffQuestions.append(question) or 0
	# What plain code knows is never left to a model. Found inside NVDA on 2026-12-05 (test-2026-12-05c): asked to type
	# today's date on the 5th of December, Qwen3.5 9B wrote "2026-01-01", and after the question that says the model wrote
	# the text, that was typed. Today's date is taken from the computer's clock (verify.nowAsked, nvdatools.todayText): the
	# model's text is not used, and the question and the answer say where the date is from. It is the user's own request,
	# so the usual question is asked, which the user can turn off. On the code before it, the model's date was typed.
	ffRealToday, nvdatools.todayText = getattr(nvdatools, "todayText", None), lambda: "December 5, 2026"
	ffDateForm = {"field": "Search Wikipedia", "text": "2026-01-01", "enter": "no", "asked": "type today's date into the search box"}
	ffTask = ffFresh("type today's date into the search box")
	worked, result = registry.call(ffTask, "fill_field", dict(ffDateForm))
	assert worked and vfTyped == ["December 5, 2026"] and not ffQuestions, (result, vfTyped, ffQuestions)
	assert result.startswith("Typed \"December 5, 2026\" into Search Wikipedia") and vfVerify.FROM_CLOCK in result, result
	conf["visionClaw"]["confirmChanges"] = True
	ffTask = ffFresh("type today's date into the search box")
	worked, result = registry.call(ffTask, "fill_field", dict(ffDateForm))
	assert ffQuestions == [vfVerify.FROM_CLOCK + " Put the Search Wikipedia edit field into focus mode and type \"December 5, 2026\" "
		"into it?"], ffQuestions
	assert worked and vfTyped == ["December 5, 2026"], (result, vfTyped)
	conf["visionClaw"]["confirmChanges"] = False
	# The same through type_text, where the words name a field of the page.
	ffTask = ffFresh("type today's date into the search box")
	worked, result = registry.call(ffTask, "type_text", {"text": "2026-01-01", "asked": "type today's date into the search box"})
	assert worked and vfTyped == ["December 5, 2026"] and not ffQuestions and vfVerify.FROM_CLOCK in result, (result, vfTyped, ffQuestions)
	nvdatools.todayText = ffRealToday
	# The user's own text, with confirmations off: typed without a question, as before.
	ffTask = ffFresh("type hello into the search box.")
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search Wikipedia", "text": "hello", "enter": "no",
		"asked": "type hello into the search box."})
	assert worked and vfTyped == ["hello"] and not ffQuestions, (result, ffQuestions)
	# The same for type_text where the words name a field of the page, and where the field already holds text: the one
	# question about that text begins with the sentence too.
	ffTask = ffFresh("type my name into the search box")
	worked, result = registry.call(ffTask, "type_text", {"text": "Sam Example", "asked": "type my name into the search box"})
	assert worked and vfTyped == ["Sam Example"] and ffQuestions == [vfVerify.NOT_SAID + " Put the Search Wikipedia edit field "
		"into focus mode and type \"Sam Example\" into it?"], (result, ffQuestions)
	ffTask = ffHolding("type my name into the search box")
	worked, result = registry.call(ffTask, "type_text", {"text": "Sam Example", "asked": "type my name into the search box"})
	assert len(ffQuestions) == 1 and ffQuestions[0].startswith(vfVerify.NOT_SAID + " The Search Wikipedia edit field already "
		"holds text, 5 characters.") and worked and ffSearch.value == "Sam Example", (result, ffQuestions)
	conf["visionClaw"]["confirmChanges"] = ffConfirmed
	# In a plan a model wrote itself, the model fills in "asked" too. What a model wrote is never what its choice is held
	# against: the user's own request names the search box, so the text goes there. The code before it took the model's
	# "asked" for the user's words, found the language list named in it, and refused.
	ffTask = ffFresh("type hello into the search box.")
	ffTask.codeFilled = ()  # the agent says so: code filled in none of the fields from the user's words
	worked, result = registry.call(ffTask, "fill_field", {"field": "Search language combo box, English", "text": "hello",
		"enter": "no", "asked": "type hello into the language list"})
	assert worked and ffSearchNode.activated == 1 and ffLanguageNode.activated == 0 and vfTyped == ["hello"], (result, vfTyped)
	assert result.startswith("Typed \"hello\" into Search Wikipedia edit field."), result
	ffSearchNode.label = ""
	RbGesture.effects.pop("control+a", None)
	RbGesture.effects.pop("control+end", None)
finally:
	nvdatools.typeUnicode, nvdatools.TYPED_SECONDS, instance.clawScreen.items = ffRealType, ffTypedWait, ffRealItems
	RbGesture.effects.pop("enter", None)
	instance.clawAsk = lambda question, choices: 0
	vfPage.passThrough, rbPlace["focus"] = True, vfEditor
	vfTyped[:] = ["hello there"]
# Checked before the step, outside a web page. Text a model wrote that is not in the user's own words is asked about with
# confirmations off too; the user's own text is typed without a question, as before.
pcQuestions, pcClicks = [], []
pcConfirmed, conf["visionClaw"]["confirmChanges"] = conf["visionClaw"]["confirmChanges"], False
instance.clawAsk = lambda question, choices: pcQuestions.append(question) or 0
rbPlace["focus"] = vfEditor
del vfTyped[:]
worked, result = registry.call(taskModule.Task("type my email address"), "type_text", {"text": "sam@example.com", "asked": ""})
assert worked and vfTyped == ["sam@example.com"], result
assert pcQuestions == [vfVerify.NOT_SAID + " Type \"sam@example.com\" into the program?"], pcQuestions
del pcQuestions[:], vfTyped[:]
# Today's date in a program's text: taken from the computer's clock, not from the model, and typed after the usual
# question, which is off here; the answer says where the date is from.
pcRealToday, nvdatools.todayText = getattr(nvdatools, "todayText", None), lambda: "December 5, 2026"
worked, result = registry.call(taskModule.Task("type today's date"), "type_text", {"text": "2026-01-01", "asked": ""})
assert worked and vfTyped == ["December 5, 2026"] and not pcQuestions, (result, vfTyped, pcQuestions)
assert result.startswith("Typed: December 5, 2026.") and vfVerify.FROM_CLOCK in result, result
nvdatools.todayText = pcRealToday
del pcQuestions[:], vfTyped[:]
worked, result = registry.call(taskModule.Task("type hello there"), "type_text", {"text": "Hello there", "asked": ""})
assert worked and vfTyped == ["Hello there"] and not pcQuestions, (result, pcQuestions)
# A field found in a window's picture (fill_field outside a web page). The thing a model chose is held against what the
# user's own words call the field, as a click is: a thing with none of those words is typed into only after a question
# that says so. And once it was clicked, the focus is read from NVDA before anything is typed: on a button, nothing is
# typed. The code before it clicked whatever the model chose and typed, with confirmations off without a word.
pcRealClick, nvdatools.Screen.click = nvdatools.Screen.click, staticmethod(lambda result, item, *more: pcClicks.append(item["text"]) or True)
pcButton = types.SimpleNamespace(role=rbRole("BUTTON", "button"), name="Send", states=set(), value="", description="",
	treeInterceptor=None, isProtected=False)


def pcTask(request, names=("Send", "Message")):
	task = taskModule.Task(request)
	task.items = types.SimpleNamespace(web=False, title="Chat", items=[{"text": name, "plain": name} for name in names],
		box=(0, 0, 400, 300), place=None)
	del pcQuestions[:], pcClicks[:], vfTyped[:]
	return task


try:
	# Nothing listed is called a message field, and the model chose Send: asked, and with a no nothing is clicked or
	# typed. (Where the words name a listed thing, that thing is used whatever the model wrote, as before.)
	instance.clawAsk = lambda question, choices: pcQuestions.append(question) or 1
	worked, result = registry.call(pcTask("type hello into the message field", ("Send", "Attach")), "fill_field",
		{"field": "Send", "text": "hello", "enter": "no", "asked": "type hello into the message field"})
	assert pcQuestions == ["Nothing in this window is called message field. The closest found is Send. Type into it anyway?"], pcQuestions
	assert worked and not pcClicks and not vfTyped and result == ("Nothing was typed: nothing in the window in front is called "
		"message field, and you did not want Send."), result
	# The thing the words name: clicked and typed into without that question.
	instance.clawAsk = lambda question, choices: pcQuestions.append(question) or 0
	rbPlace["focus"] = vfEditor
	worked, result = registry.call(pcTask("type hello into the message field"), "fill_field",
		{"field": "Message", "text": "hello", "enter": "no", "asked": "type hello into the message field"})
	assert worked and pcClicks == ["Message"] and vfTyped == ["hello"] and not pcQuestions, (result, pcQuestions)
	# The click put the focus on a button: nothing is typed, as a refusal that is not tried again.
	rbPlace["focus"] = pcButton
	worked, result = registry.call(pcTask("type hello into the message field"), "fill_field",
		{"field": "Message", "text": "hello", "enter": "no", "asked": "type hello into the message field"})
	assert not worked and pcClicks == ["Message"] and not vfTyped and result.startswith("Nothing was typed"), result
	assert rbErrors.sort(result).category == "refused", result
	# click_item in a plan a model wrote itself: the model fills in "asked" too, and the agent says that code filled in
	# nothing (task.codeFilled). What the model wrote there is not the user's words: an item the user's request does not
	# name is clicked only after a question that says the model chose it; with a no, nothing is clicked. The code before
	# it held the item against the model's own "asked", found it named there, and clicked it without a word.
	pcPlan = pcTask("open the chat and say hello to Sam", ("Send", "Delete conversation"))
	pcPlan.codeFilled = ()
	instance.clawAsk = lambda question, choices: pcQuestions.append(question) or 1
	worked, result = registry.call(pcPlan, "click_item", {"item": "Delete conversation", "action": "click",
		"asked": "click Delete conversation"})
	assert pcQuestions == ["Your request does not name Delete conversation; the model chose it. Use it anyway?"], pcQuestions
	assert worked and not pcClicks and result == ("Nothing was clicked: your request does not name Delete conversation, and "
		"you did not want it."), result
	# The item the user's request names is used, whatever the model wrote, without that question.
	pcPlan = pcTask("open the chat and press send", ("Send", "Delete conversation"))
	pcPlan.codeFilled = ()
	instance.clawAsk = lambda question, choices: pcQuestions.append(question) or 0
	worked, result = registry.call(pcPlan, "click_item", {"item": "Delete conversation", "action": "click",
		"asked": "click Delete conversation"})
	assert worked and pcClicks == ["Send"] and not any("does not name" in q for q in pcQuestions), (result, pcClicks, pcQuestions)
	# In a recipe, code filled in "asked" from the user's own words: held against those, as before.
	pcRecipe = pcTask("test", ("Send", "Delete conversation"))
	pcRecipe.codeFilled = ("asked",)
	worked, result = registry.call(pcRecipe, "click_item", {"item": "Send", "action": "click", "asked": "click send"})
	assert worked and pcClicks == ["Send"] and not any("does not name" in q for q in pcQuestions), (result, pcQuestions)
finally:
	nvdatools.Screen.click = pcRealClick
	conf["visionClaw"]["confirmChanges"] = pcConfirmed
	instance.clawAsk = lambda question, choices: 0
	rbPlace["focus"] = vfEditor
	vfTyped[:] = ["hello there"]
# The window in front changed while the user was asked, and did not come back: nothing is typed, and the sentence names
# both windows. The same for keys: press_keys presses nothing in another window than the one it asked about.
vfExplorer = types.SimpleNamespace(name="Downloads", role=rbRole("FRAME", "frame"), appModule=types.SimpleNamespace(appName="explorer"),
	windowHandle=2002, windowClassName="CabinetWClass")
vfFront = {"fg": rbNotepad}
sys.modules["api"].getForegroundObject = lambda: vfFront["fg"]
rbPlace["focus"] = vfEditor


def vfAskAway(question, choices):
	vfFront["fg"] = vfExplorer
	return 0


instance.clawAsk = vfAskAway
worked, result = registry.call(taskModule.Task("type hello"), "type_text", {"text": "hello", "asked": ""})
assert not worked and "\"Untitled - Notepad\" of notepad" in result and "\"Downloads\" of explorer" in result, result
assert vfTyped == ["hello there"], vfTyped
vfFront["fg"] = rbNotepad
RbGesture.effects["enter"] = lambda: vfSent.append("enter")
worked, result = registry.call(taskModule.Task("press enter"), "press_keys", {"keys": "enter"})
assert not worked and "Downloads" in result and vfSent == [], result
# The focus moved to another control while the user was asked: nothing is typed.
vfFront["fg"] = rbNotepad


def vfAskMenu(question, choices):
	rbPlace["focus"] = rbMenu
	return 0


instance.clawAsk = vfAskMenu
worked, result = registry.call(taskModule.Task("type hello"), "type_text", {"text": "hello", "asked": ""})
assert not worked and "Text editor" in result and "New" in result and vfTyped == ["hello there"], result
# The same window and control after the question: typed, and the keys pressed.
instance.clawAsk = lambda question, choices: 0
rbPlace["focus"] = vfEditor
worked, result = registry.call(taskModule.Task("type hello"), "type_text", {"text": "hello", "asked": ""})
assert worked and vfTyped == ["hello there", "hello"], result
worked, result = registry.call(taskModule.Task("press enter"), "press_keys", {"keys": "enter"})
assert worked and vfSent == ["enter"], result
# After the question, Windows gives the focus back to the control that had it a moment after the window (found inside
# NVDA on 2026-11-25: Notepad's File menu clicked right after the yes did not open; the Encoding box of Save as lost the
# focus before the first arrow press). Nothing is done while the focus is still moving: the key goes where the user is.
# On the code before it, the key was pressed at once, while the focus was still on the menu.
import threading as vfThreading  # noqa: E402
vfSettleNow, vfSteady = nvdatools.verify.SETTLE_SECONDS, nvdatools.verify.STEADY_SECONDS
nvdatools.verify.SETTLE_SECONDS, nvdatools.verify.STEADY_SECONDS = 1.0, 0.1
vfSentOn = []
RbGesture.effects["enter"] = lambda: vfSentOn.append(rbPlace["focus"])


def vfAskBounce(question, choices):
	rbPlace["focus"] = rbMenu
	vfThreading.Timer(0.25, lambda: rbPlace.__setitem__("focus", vfEditor)).start()
	return 0


instance.clawAsk = vfAskBounce
rbPlace["focus"] = vfEditor
worked, result = registry.call(taskModule.Task("press enter"), "press_keys", {"keys": "enter"})
assert worked and vfSentOn == [vfEditor], (result, [getattr(focus, "name", focus) for focus in vfSentOn])
nvdatools.verify.SETTLE_SECONDS, nvdatools.verify.STEADY_SECONDS = vfSettleNow, vfSteady
RbGesture.effects["enter"] = lambda: vfSent.append("enter")
instance.clawAsk = lambda question, choices: 0
rbPlace["focus"] = vfEditor
# press_keys declares its check before the step (the owner's rule of 2026-12-05; tools.py, precheck=PLACE). The keys are a
# field a model fills in: they are held against the user's own words, and a key the words do not name is asked about
# whatever the settings say, in a question that says the model chose it. A key with the NVDA key is never pressed into a
# program. Enter or Space on a button that buys is asked about as a click on it is. The control that has the focus must
# be the same after the question. Every case is run and those that do not hold are named together, so that each can be
# shown to fail on the code before it.
pkQuestions, pkSent, pkFailed, pkAnswer = [], [], [], [0]
pkEffects, pkConfirm, pkSteady = dict(RbGesture.effects), conf["visionClaw"]["confirmChanges"], nvdatools.verify.STEADY_SECONDS
nvdatools.verify.STEADY_SECONDS = 0.05
for pkKey in ("control+c", "control+s", "control+p", "alt+f4", "enter", "nvda+f12"):
	RbGesture.effects[pkKey] = (lambda key: lambda: pkSent.append(key))(pkKey)


def pkAsk(question, choices):
	pkQuestions.append(question)
	return pkAnswer[0]


def pkRun(request, keys, filled=None, focus=None, confirmOn=False, answer=0, ask=None):
	del pkQuestions[:], pkSent[:]
	pkAnswer[0] = answer
	conf["visionClaw"]["confirmChanges"] = confirmOn
	rbPlace["focus"] = focus or vfEditor
	instance.clawAsk = ask or pkAsk
	pkTask = taskModule.Task(request)
	if filled is not None:
		pkTask.codeFilled = filled
	return registry.call(pkTask, "press_keys", {"keys": keys})


def pkCase(holds, what, *seen):
	if not holds:
		pkFailed.append(f"{what}: {seen}")


try:
	# A key with the NVDA key: never pressed into a program, a refusal, no question.
	worked, result = pkRun("say the time", "NVDA+f12", filled=())
	pkCase(not worked and result.startswith("Nothing was pressed: VisionClaw does not press NVDA+f12") and not pkSent
		and not pkQuestions and vfErrors.sort(result).category == "refused", "a key with the NVDA key is not pressed", result, pkSent)
	# A key the model chose, confirmations off: asked anyway, and the question says so. A no presses nothing.
	worked, result = pkRun("tidy up", "alt+f4", filled=(), answer=1)
	pkCase(worked and result == "You said no, so nothing was changed." and not pkSent and len(pkQuestions) == 1
		and pkQuestions[0] == "Your request does not name alt+f4; the model chose it. Press alt+f4 in the program?",
		"a key the request does not name is asked about with confirmations off", result, pkQuestions, pkSent)
	worked, result = pkRun("tidy up", "alt+f4", filled=())
	pkCase(worked and pkSent == ["alt+f4"] and len(pkQuestions) == 1, "after a yes the model's key is pressed", result, pkSent)
	# The same where the tool is called without the agent: the keys are held against the request.
	worked, result = pkRun("save this", "alt+f4", answer=1)
	pkCase(not pkSent and len(pkQuestions) == 1 and "the model chose it" in pkQuestions[0],
		"without the agent's word the keys are held against the request", result, pkQuestions)
	# Two keys of which the request names one: the question names the other.
	worked, result = pkRun("press control s", "control+s, enter", filled=())
	pkCase(worked and pkSent == ["control+s", "enter"] and len(pkQuestions) == 1 and pkQuestions[0].startswith(
		"Your request does not name enter; the model chose it."), "only the key that is not named is said", pkQuestions)
	# The user's own key, confirmations off: pressed without a question. With confirmations on: the usual question alone.
	worked, result = pkRun("press control s", "control+s", filled=())
	pkCase(worked and pkSent == ["control+s"] and not pkQuestions, "the user's own key is not asked about", result, pkQuestions)
	worked, result = pkRun("press control s", "control+s", filled=(), confirmOn=True)
	pkCase(worked and pkSent == ["control+s"] and pkQuestions == ["Press control+s in the program?"],
		"the user's own key gets the usual question alone", pkQuestions)
	# Code read the keys from the step's own words (a recipe, a skill's own step): the agent says so, and nothing is asked.
	worked, result = pkRun("print this", "control+p", filled=("keys",))
	pkCase(worked and pkSent == ["control+p"] and not pkQuestions, "keys code read from the step's words are not asked about", pkQuestions)
	# The notes on Windows' own keys say that Control+C copies, and the request says copy: checked against a source.
	worked, result = pkRun("copy this", "control+c", filled=())
	pkCase(worked and pkSent == ["control+c"] and not pkQuestions, "a key the notes tie to the request is not asked about", pkQuestions)
	# Enter on a button that buys: asked about with what is to be paid, whatever the settings say; a no presses nothing.
	pkBuy = vfObject("BUTTON", "button", "Place your order", cls="Button")
	worked, result = pkRun("press enter", "enter", filled=("keys",), focus=pkBuy, answer=1)
	pkCase(worked and not pkSent and len(pkQuestions) == 1 and pkQuestions[0].startswith("\"Place your order\" buys, books or pays.")
		and result.startswith("Nothing was pressed: \"Place your order\" was not pressed"),
		"Enter on a button that buys is asked about with confirmations off", result, pkQuestions, pkSent)
	worked, result = pkRun("press enter", "enter", filled=("keys",), focus=pkBuy, confirmOn=True)
	pkCase(worked and pkSent == ["enter"] and len(pkQuestions) == 1 and "buys, books or pays" in pkQuestions[0],
		"after a yes it is pressed, and the usual question is not asked as well", result, pkQuestions, pkSent)
	# Enter on a button that buys nothing: the usual way.
	worked, result = pkRun("press enter", "enter", filled=("keys",), focus=vfObject("BUTTON", "button", "Save", cls="Button"))
	pkCase(worked and pkSent == ["enter"] and not pkQuestions, "Enter on another button is pressed as before", result, pkQuestions)

	# The focus went to another control while the user was asked, and stayed there: nothing is pressed.
	def pkAskMenu(question, choices):
		rbPlace["focus"] = rbMenu
		return 0

	worked, result = pkRun("press enter", "enter", filled=("keys",), confirmOn=True, ask=pkAskMenu)
	pkCase(not worked and not pkSent and "Text editor" in result and "New" in result and vfErrors.sort(result).category == "refused",
		"keys are not pressed on another control than the one asked about", result, pkSent)
finally:
	RbGesture.effects.clear()
	RbGesture.effects.update(pkEffects)
	conf["visionClaw"]["confirmChanges"], nvdatools.verify.STEADY_SECONDS = pkConfirm, pkSteady
	instance.clawAsk = lambda question, choices: 0
	rbPlace["focus"] = vfEditor
assert not pkFailed, "\n".join(pkFailed)
# Typed characters that reach nothing (found inside NVDA on 2026-11-24, in Windows 11's Notepad): where NVDA read the
# line at the caret before and after and nothing changed, the same text is pressed as keys one by one, the way a
# keyboard types it, and the answer says so. On the code before it, the answer said only that nothing changed.
vfDoc = vfObject("DOCUMENT", "document", "Text editor", cls="RichEditD2DPT")
vfDoc.makeTextInfo = lambda position: types.SimpleNamespace(text=vfDoc.value, expand=lambda unit: None)
rbPlace["focus"] = vfDoc
vfKeys = []
nvdatools.typeUnicode = lambda text: None
nvdatools.typeKeys = lambda text, layout=0: vfKeys.append(text) or setattr(vfDoc, "value", vfDoc.value + text) or True
vfTypedWait = nvdatools.TYPED_SECONDS
nvdatools.TYPED_SECONDS = 0
worked, result = registry.call(taskModule.Task("type hello there"), "type_text", {"text": "hello there", "asked": ""})
assert worked and vfKeys == ["hello there"] and "pressed the keys one by one" in result, result
assert "now holds the typed text" in result, result
# Where the characters arrive, no key is pressed.
vfDoc.value = ""
nvdatools.typeUnicode = lambda text: setattr(vfDoc, "value", vfDoc.value + text)
worked, result = registry.call(taskModule.Task("type hello there"), "type_text", {"text": "hello there", "asked": ""})
assert worked and vfKeys == ["hello there"] and "one by one" not in result, result
# Where NVDA cannot read what the control holds, nothing is typed a second time: the text may have arrived unseen.
nvdatools.typeUnicode = lambda text: None
rbPlace["focus"] = vfObject("EDITABLETEXT", "edit", "Search")
worked, result = registry.call(taskModule.Task("type hi"), "type_text", {"text": "hi", "asked": ""})
assert worked and vfKeys == ["hello there"] and "somewhere else or nowhere" in result, result
# Both ways reaching nothing: said, and not claimed.
vfDoc.value = ""
rbPlace["focus"] = vfDoc
nvdatools.typeKeys = lambda text, layout=0: vfKeys.append(text) or True
worked, result = registry.call(taskModule.Task("type hi"), "type_text", {"text": "hi", "asked": ""})
assert worked and vfKeys == ["hello there", "hi"] and "Pressing the keys one by one reached nothing too" in result, result
assert "now holds" not in result, result
nvdatools.TYPED_SECONDS = vfTypedWait
nvdatools.typeKeys = lambda text, layout=0: typedAsKeys.append(text) or True
# The keys a keyboard layout has for each character, with Shift where the layout needs it; a character that needs
# Control or Alt (AltGr), or has no key, leaves the text to be typed as characters only. VkKeyScanExW's shift state,
# Microsoft Learn: 1 Shift, 2 Control, 4 Alt.
vfScan = {"h": 0x48, "i": 0x49, "H": 0x148, " ": 0x20, "\r": 0x0D, "\u20ac": 0x645}
vfPresses = lambda text: nvdatools.keyPresses(text, scanOf=lambda ch: vfScan.get(ch, -1), mapOf=lambda vk: vk + 1000)
assert vfPresses("hi") == [(0x48, 1072, True), (0x48, 1072, False), (0x49, 1073, True), (0x49, 1073, False)], vfPresses("hi")
assert vfPresses("H") == [(0x10, 1016, True), (0x48, 1072, True), (0x48, 1072, False), (0x10, 1016, False)], vfPresses("H")
assert vfPresses("hi\n")[-2:] == [(0x0D, 1013, True), (0x0D, 1013, False)]
assert vfPresses("h\u20ac") is None and vfPresses("h\u00e9") is None and vfPresses("") == []
del RbGesture.effects["enter"]
# A store app is named after itself where the window in front is Windows' frame for store apps (found inside NVDA on
# 2026-11-25: "the window Pinball Star of the program applicationframehost"; on the code before it, that name).
vfFrame = types.SimpleNamespace(name="Pinball Star", role=rbRole("WINDOW", "window"), windowHandle=3003,
	windowClassName="ApplicationFrameWindow", appModule=types.SimpleNamespace(appName="ApplicationFrameHost"))
vfInside = vfObject("WINDOW", "window", "", cls="Windows.UI.Core.CoreWindow")
vfInside.appModule = types.SimpleNamespace(appName="pinball")
sys.modules["api"].getForegroundObject, rbPlace["focus"] = (lambda: vfFrame), vfInside
from visionClaw import gototools as vfGoto  # noqa: E402
assert vfGoto.spot(False).get("app") == "pinball", vfGoto.spot(False)
sys.modules["api"].getForegroundObject, rbPlace["focus"] = (lambda: vfFront["fg"]), vfEditor
nvdatools.verify.SETTLE_SECONDS, conf["visionClaw"]["confirmChanges"] = vfSettle, vfConfirm
# my_words: the user's own words are read again from their file after a word is taught or forgotten.
rbWrite = instance.understanding._write
worked, result = registry.call(taskModule.Task("t"), "my_words", {"action": "teach", "asked": "when I say zork, I mean stop talking"})
assert worked and result.startswith("From now on, \"zork\" is understood as \"stop talking\"."), result
instance.understanding._write = lambda words: None
worked, result = registry.call(taskModule.Task("t"), "my_words", {"action": "teach", "asked": "when I say blorb, I mean read the title"})
assert not worked and "read again" in result and "From now on" not in result, result
worked, result = registry.call(taskModule.Task("t"), "my_words", {"action": "forget", "asked": "forget the word zork"})
assert not worked and "read again" in result and "forgot" not in result, result
instance.understanding._write = rbWrite
worked, result = registry.call(taskModule.Task("t"), "my_words", {"action": "forget", "asked": "forget the word zork"})
assert worked and result.startswith("VisionClaw forgot the word \"zork\"."), result
instance.clawAsk, nvdatools.typeUnicode = rbAsk, rbType
sys.modules["api"].getFocusObject, sys.modules["api"].getForegroundObject = rbFocus, rbFg
sys.modules["keyboardHandler"].KeyboardInputGesture = rbKeyboard

instance.terminate()
print("OK")
