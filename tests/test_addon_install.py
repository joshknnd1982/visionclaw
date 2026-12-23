# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The add-ons VisionClaw writes, installed in NVDA like any other (the owner, 2026-12-22): packed, handed to NVDA, working at once and
once after a restart, corrected, turned off, removed, and what the user does with them in NVDA's Add-on Store. NVDA is
tests/nvdaaddons.py, in a folder of the test's own."""
import importlib
import json
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401
import nvdaaddons

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = tempfile.mkdtemp(prefix="vc-addons-")
said, running, failed = [], set(), []


class GlobalPlugin:
	def terminate(self):
		said.append("stopped")


def stub(name, **values):
	module = sys.modules[name] = types.ModuleType(name)
	module.__dict__.update(values)
	return module


handler = nvdaaddons.Handler(os.path.join(HOME, "nvda", "addons"), running)
addonHandler = sys.modules["addonHandler"] = handler
stub("globalVars", appArgs=types.SimpleNamespace(configPath=os.path.join(HOME, "nvda"), secure=False))
stub("globalPluginHandler", GlobalPlugin=GlobalPlugin, runningPlugins=running)
stub("NVDAState", shouldWriteToDisk=lambda: writes[0])
stub("buildVersion", version_year=2026, version_major=3)
stub("ui", message=said.append)
stub("scriptHandler", script=lambda **_facts: lambda fn: fn)
stub("keyboardHandler", KeyboardInputGesture=types.SimpleNamespace(fromName=lambda name: (_ for _ in ()).throw(LookupError(name))))
stub("api"), stub("wx", CallAfter=lambda fn, *args: fn(*args))
stub("inputCore", normalizeGestureIdentifier=lambda name: name.lower())
stub("logHandler", log=types.SimpleNamespace(**{name: lambda *a, **k: None for name in ("error", "warning", "info", "debug", "debugWarning")}, isEnabledFor=lambda level: False))
writes = [True]
helpersModule = importlib.import_module("visionClaw.helpers")
from visionClaw import addoninstall  # noqa: E402
from visionClaw.claw import microaddons  # noqa: E402

CODE = (
	"import globalPluginHandler\nimport ui\nfrom scriptHandler import script\n\n\nclass GlobalPlugin(globalPluginHandler.GlobalPlugin):\n\n"
	"\t@script(description=\"Says it\", gesture=\"kb:NVDA+shift+t\")\n\tdef script_say(self, gesture):\n\t\tui.message(\"%s\")\n")
data = os.path.join(HOME, "nvda", "addons-data")


def begin():
	"""VisionClaw as it starts with NVDA."""
	made = helpersModule.Helpers(types.SimpleNamespace(onAddonFailed=failed.append), data)
	made.loadEnabled()
	return made


def press(helpers):
	said.clear()
	assert len(running) == 1, running
	next(iter(running)).script_say(None)
	return said[-1:]


def packs():
	return sorted(name for name in os.listdir(handler.folder))


helpers = begin()
helpers.store.save("Time Announcer", CODE % "one", 'says the "time" with 100%(x)s luck')
helpers.loadAddon("Time Announcer")
assert helpers.installer.where("time_announcer") == "own" and "say: install the add-on Time Announcer." in helpers.listText()
# Packed, handed to NVDA, seen there; it works now, and NVDA is not told to restart.
assert helpers.install("Time Announcer") == "" and packs() == ["visionClaw_time_announcer.pendingInstall"]
assert handler.names() == {"visionClaw_time_announcer": "1.0"} and press(helpers) == ["one"]
assert helpers.installer.where("time_announcer") == "waiting" and "after NVDA restarts" in helpers.listText()
package = os.path.join(data, "addons", "time_announcer", "visionClaw_time_announcer.nvda-addon")
assert os.path.isfile(package) and handler.AddonBundle(package).manifest["lastTestedNVDAVersion"] == "2026.3"
assert handler.AddonBundle(package).manifest["summary"] == "Time Announcer"

# After a restart NVDA runs it itself, and VisionClaw does not run it a second time but puts its guard around it.
handler.restart()
assert packs() == ["visionClaw_time_announcer"] and len(running) == 1
helpers = begin()
assert press(helpers) == ["one"] and helpers.runningNow("time_announcer") == (True, True) and helpers.installer.where("time_announcer") == "installed"
real = type(next(iter(running))).script_say
assert hasattr(real, "__wrapped__") and type(next(iter(running))) is sys.modules["globalPlugins.visionClaw_time_announcer"].GlobalPlugin

# A correction works at once and takes the older one's place at the next start, with a higher version.
helpers.store.save("time_announcer", CODE % "two", "says the time", repairs=1)
helpers.loadAddon("time_announcer")
assert press(helpers) == ["two"] and helpers.install("time_announcer") == "" and helpers.store.meta("time_announcer")["title"] == "Time Announcer"
handler.restart()
assert handler.names() == {"visionClaw_time_announcer": "1.1"} and packs() == ["visionClaw_time_announcer"]
helpers = begin()
assert press(helpers) == ["two"]
# Corrected twice before NVDA restarts: the newest is what NVDA starts.
for number, word in ((2, "three"), (3, "four")):
	helpers.store.save("time_announcer", CODE % word, "says the time", repairs=number)
	helpers.loadAddon("time_announcer")
	assert helpers.install("time_announcer") == ""
handler.restart()
helpers = begin()
assert press(helpers) == ["four"] and handler.names() == {"visionClaw_time_announcer": "1.3"}

# Turned off because it kept failing: NVDA does not start it either; installed again, it is on again.
helpers.turnOff("time_announcer")
assert not running
handler.restart()
helpers = begin()
assert not running and helpers.store.meta("time_announcer")["enabled"] is False and "(off)" in helpers.listText()
helpers.loadAddon("time_announcer")
assert helpers.install("time_announcer") == "" and len(running) == 1
handler.restart()
helpers = begin()
assert press(helpers) == ["four"], "an add-on that was off and is installed again is on after the restart"

# Turned off by the user in NVDA's Add-on Store: it stays off. Turned on there: it is on, behind the guard.
next(iter(handler.available.values())).enable(False)
handler.restart()
helpers = begin()
assert not running and helpers.store.meta("time_announcer")["enabled"] is False
next(iter(handler.available.values())).enable(True)
handler.restart()
helpers = begin()
assert press(helpers) == ["four"] and helpers.store.meta("time_announcer")["enabled"] is True
# Removed by the user in the Add-on Store: VisionClaw does not bring it back.
next(iter(handler.available.values())).requestRemove()
handler.restart()
helpers = begin()
assert not running and not packs() and "It is not installed in NVDA." in helpers.listText()

# Removed through VisionClaw: gone now, and gone from NVDA, also where a correction was waiting beside it.
helpers.loadAddon("time_announcer")
assert helpers.install("time_announcer") == ""
assert helpers.remove("Time Announcer") and not running and not packs() and not handler.names(), "one that only waited is gone at once"
helpers.store.save("Time Announcer", CODE % "five", "says the time")
helpers.loadAddon("time_announcer")
helpers.install("time_announcer")
handler.restart()
helpers = begin()
helpers.store.save("time_announcer", CODE % "six", "says the time")
helpers.loadAddon("time_announcer")
helpers.install("time_announcer")
assert len(packs()) == 2 and helpers.remove("time_announcer") and not running and not helpers.stillThere("time_announcer")
assert not os.path.isdir(os.path.join(data, "addons", "time_announcer")), "nothing of it stays in VisionClaw's folder"
handler.restart()
helpers = begin()
assert not running and not packs()

# An error in one that NVDA has installed is still caught, and VisionClaw is told.
helpers.store.save("Broken", (CODE % "x").replace('ui.message("x")', "ui.message(nothing)"), "breaks")
helpers.loadAddon("Broken")
helpers.install("Broken")
handler.restart()
helpers = begin()
failed.clear()
next(iter(running)).script_say(None)
assert failed == ["broken"] and helpers.errors["broken"][0]["error"].startswith("NameError")
helpers.remove("Broken")
handler.restart()

# Where NVDA keeps nothing, on a secure screen, or where NVDA refuses the file: said, and VisionClaw runs it as before.
helpers = begin()
helpers.store.save("Kept", CODE % "kept", "says kept")
helpers.loadAddon("Kept")
writes[0] = False
assert "keeps nothing on the disk" in helpers.install("Kept") and press(helpers) == ["kept"]
writes[0] = True
realInstall, handler.installAddonBundle = handler.installAddonBundle, lambda bundle: bundle._installExceptions.append(OSError("the disk is full"))
assert helpers.install("Kept") == "OSError: the disk is full" and not packs() and "version" not in helpers.store.meta("kept")
handler.installAddonBundle = realInstall
text = microaddons.installedText("Kept", "OSError: the disk is full")
assert "the disk is full. So VisionClaw runs it itself" in text and "say: install the add-on Kept." in text
handler.restart()
helpers = begin()
assert press(helpers) == ["kept"], "one that only VisionClaw runs comes back after a restart, as before"
# Carried to another NVDA in a portable copy: that NVDA never had it, so VisionClaw runs it there.
assert helpers.install("Kept") == ""
shutil.rmtree(os.path.join(handler.folder, packs()[0]))
handler.restart()
sys.modules["globalVars"].appArgs.configPath = os.path.join(HOME, "portable")
helpers = begin()
assert press(helpers) == ["kept"] and json.load(open(os.path.join(data, "addons", "kept", "meta.json"), encoding="utf-8"))["enabled"]
shutil.rmtree(HOME, ignore_errors=True)
print("OK")
