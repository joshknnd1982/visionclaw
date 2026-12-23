# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The window of the tools VisionClaw downloaded (toolsui.py) with the real wxPython and stand-ins for NVDA's gui and
ui and for the tools themselves (claw/toolpacks.Tools): what it says, the list of what VisionClaw installed, and the
Remove button, which asks first and goes through the tools' own removal. Nothing is installed or removed, and winget
is never run. Skipped when wxPython is not installed. Nothing is shown on the screen.

  python tests/test_tools_window.py
"""
import sys
import types

import harness  # noqa: F401

try:
	import wx
except ImportError:
	print("wxPython is not installed; skipped.\nOK")
	sys.exit(0)

said, answers, asked = [], [], []
gui = types.ModuleType("gui")
gui.mainFrame = types.SimpleNamespace(prePopup=lambda: None, postPopup=lambda: None)
gui.messageBox = lambda text, *args, **kwargs: asked.append(text) or (answers.pop(0) if answers else wx.NO)
sys.modules["gui"] = gui
sys.modules["ui"] = types.SimpleNamespace(message=lambda text: said.append(text))
import builtins  # noqa: E402
builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules["addonHandler"] = types.SimpleNamespace(initTranslation=lambda: None)

from visionClaw import toolsui  # noqa: E402
from visionClaw.claw import toolpacks  # noqa: E402

PACK = toolpacks.CATALOG[0]


class Tools:
	"""A stand-in for claw/toolpacks.Tools: one pack installed by VisionClaw, removed only through remove()."""

	def __init__(self):
		self.installed = {PACK["id"]}
		self.removed = []
		self.system = types.SimpleNamespace(env=lambda name: "")
		# One of winget's own tools beside the pack (claw/anytool.py).
		self.kept = {"tools": [{"id": "winget:junegunn.fzf", "source": "junegunn.fzf", "name": "fzf", "version": "1", "when": "2026-12-23", "commands": ["fzf"], "state": "installed"}]}

	def data(self):
		return self.kept

	def resolve(self, name):
		return None

	def winget(self):
		return ""

	def forget(self):
		pass

	def infoText(self, request=""):
		return f"VisionClaw installed {PACK['name']}." if self.installed else "VisionClaw has installed no tools."

	def ours(self, entry):
		return entry["id"] in self.installed

	def removeQuestion(self, entry):
		return f"Remove {entry['name']} from this computer?"

	def remove(self, entry, cancel=None):
		self.removed.append(entry["id"])
		self.installed.discard(entry["id"])
		return True, f"Removed {entry['name']}. The PATH is as before."


jobs = []
board = types.SimpleNamespace(begin=lambda doing, activity, cancel=None: jobs.append(doing) or "job", end=lambda job, said=True: None)
tools = Tools()
plugin = types.SimpleNamespace(tools=tools, board=board)
app = wx.App(False)
dialog = toolsui.ToolsDialog(None, plugin, runner=lambda work: work(), after=lambda fn, *args: fn(*args))
# What the window says, and the one pack VisionClaw installed, chosen, with Remove ready.
assert dialog.text.GetValue().startswith(f"VisionClaw installed {PACK['name']}.") and "adb, to let this computer talk to an Android phone" in dialog.text.GetValue() and "press Remove" in dialog.text.GetValue()
assert dialog.packs.GetCount() == 2 and dialog.packs.GetString(1) == "fzf" and dialog.packs.GetString(0) == PACK["name"] and dialog.packs.GetSelection() == 0
assert dialog.removeBtn.IsEnabled()
# A no to the question removes nothing, and says so.
answers.append(wx.NO)
dialog._remove()
assert asked == [f"Remove {PACK['name']} from this computer?"] and not tools.removed and said == ["Nothing was removed."], (asked, said)
# A yes removes it through the tools' own removal, as a job that says how far it is; what the removal read back is
# said, and the window is read again: nothing is left to remove.
answers.append(wx.YES)
del said[:]
dialog._remove()
assert tools.removed == [PACK["id"]] and jobs == [f"removing {PACK['name']}"], (tools.removed, jobs)
assert said == [f"Removed {PACK['name']}. The PATH is as before."], said
assert dialog.packs.GetCount() == 1 and dialog.text.GetValue().startswith("VisionClaw has installed no tools.") and "VisionClaw installed fzf, version 1" in dialog.text.GetValue()
# winget's own tool goes by winget's own way, which is not here: said, and it stays in the list.
answers.append(wx.YES)
dialog._remove()
assert asked[-1].startswith("Remove fzf from this computer? VisionClaw installed it on 2026-12-23.") and "winget is not on this computer" in said[-1] and dialog.packs.GetCount() == 1, (asked, said)
tools.kept["tools"].clear()
dialog.refresh()
assert dialog.packs.GetCount() == 0 and not dialog.removeBtn.IsEnabled()
# Nothing chosen, nothing asked.
del asked[:]
dialog._remove()
assert not asked
dialog.Destroy()
# Where the list of tools cannot be made, the window says how to ask instead.
broken = types.SimpleNamespace(tools=None, board=None)
other = toolsui.ToolsDialog(None, broken, runner=lambda work: work(), after=lambda fn, *args: fn(*args))
assert other.text.GetValue().startswith("The list of tools could not be made.") and other.packs.GetCount() == 0
other.Destroy()
print("OK")
