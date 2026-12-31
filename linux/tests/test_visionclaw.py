# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw, as its Nix package has it, in a real Linda on a desktop of its own (X11 with marco, as Sona's MATE)."""
import re
import signal
import time

import pytest
from visionclawRig import Session


@pytest.fixture
def session(desktop, tmp_path):
	return Session(desktop, tmp_path)


def _ended(session, offline=False):
	"""Linda ends by itself, and nothing in its log or VisionClaw's is an error. offline: VisionClaw was asked to go online, and there is no network here."""
	session.nvda.process.send_signal(signal.SIGTERM)
	assert session.nvda.waitForExit(20) == 0, session.nvda.describe()
	session.nvda.assertClean(logNames=("nvda.log",))
	assert offline or not re.search(r"Traceback|\bERROR\b", session.log), session.log[-8000:]


def test_loadsAndEnds(session):
	assert session.run("result = type(visionClaw()).__name__") == "GlobalPlugin"
	print(session.log[:3000])
	assert "started in Linda" in session.log
	_ended(session)


def test_keysAndWindows(session):
	desktop = session.desktop
	mark = desktop.mark()
	desktop.press("Insert+alt+p")
	print(session.heard("VisionClaw", since=mark))
	mark = desktop.mark()
	desktop.press("Insert+alt+c")
	print(session.heard("Ask VisionClaw", since=mark))
	desktop.press("Escape")
	mark = desktop.mark()
	desktop.press("Insert+alt+m")
	print(session.heard("model", since=mark))
	desktop.press("Escape")
	mark = desktop.mark()
	desktop.press("Insert+alt+u")
	print(session.heard("could not look for a newer version", "Nothing was changed", since=mark))
	desktop.press("Escape")
	_ended(session, offline=True)


WINDOWS = (
	("showDataDialog()", "VisionClaw models"),
	("showManageModels()", ""),
	("showSkills()", ""),
	("showTools()", ""),
	("showPortable()", ""),
	("showNames()", ""),
	("script_clawMemories(None)", ""),
	("script_askVisionClaw(None)", "Ask VisionClaw"),
	("showChat()", ""),
)


def test_windowsHaveNames(session):
	"""In every window of VisionClaw, Linda has a name for each list and box; and a question is heard, not only its answers."""
	nameless = []
	for opened, title in WINDOWS:
		mark = session.desktop.mark()
		session.run(f"import wx\nwx.CallAfter(lambda: visionClaw().{opened})")
		session.heard(title or "dialog", since=mark)
		time.sleep(2)
		name, parts = session.run("result = onMain(windowParts)")
		print(f"=== {opened}: {name}\n" + "\n".join(session.spoken(mark)) + "\n" + "\n".join(str(part) for part in parts), flush=True)
		assert parts, opened
		nameless += [(opened, part) for part in parts if not part[1].strip() and not part[2]]
		session.desktop.press("Escape")
		time.sleep(1)
	assert not nameless, nameless
	mark = session.desktop.mark()
	number = session.begin("""
		from globalPlugins.visionClaw import clawui
		result = clawui.choose("The first line of it.\\nShall it be done now?", ["Yes, do it", "No, leave it"])
	""")
	heard = session.heard("first line of it", "Shall it be done now", "Yes, do it", since=mark)
	print(heard)
	session.desktop.press("Down", "Return")
	assert session.result(number) == 1
	_ended(session)


def test_settings(session):
	mark = session.desktop.mark()
	session.run("""
		import wx
		import gui
		from gui.settingsDialogs import NVDASettingsDialog
		from globalPlugins.visionClaw import settings
		panel = [one for one in NVDASettingsDialog.categoryClasses if "VisionClaw" in str(one.title)]
		result = [str(one.title) for one in panel]
		wx.CallAfter(gui.mainFrame.popupSettingsDialog, NVDASettingsDialog, panel[0])
	""")
	print(session.heard("VisionClaw", since=mark))
	names = session.run("""
		import wx

		def names():
			found = []

			def walk(window):
				for child in window.GetChildren():
					found.append((type(child).__name__, child.GetLabel(), child.IsEnabled()))
					walk(child)
			for top in wx.GetTopLevelWindows():
				if top.IsShown():
					walk(top)
			return found
		result = onMain(names)
	""")
	for name in names:
		print(name)
	assert not [label for _kind, label, enabled in names if enabled and re.search(r"\bNVDA\b", label)]
	session.desktop.press("Escape")
	_ended(session)


LOOKS = (
	("engine_info", "which engine is VisionClaw using", {}),
	("version_info", "which version of VisionClaw do I have", {}),
	("version_info", "which version of Linda do I have", {}),
	("nvda_info", "", {"topic": "version"}),
	("computer_info", "", {"topic": "memory"}),
	("computer_info", "", {"topic": "disk"}),
	("computer_info", "", {"topic": "processor"}),
	("computer_info", "", {"topic": "network"}),
	("computer_info", "", {"topic": "windows version"}),
	("model_info", "", {}),
	("model_advice", "which model is best for my computer", {}),
	("list_windows", "", {"about": ""}),
	("read_place", "what is on the desktop", {}),
	("read_place", "what is in the system tray", {}),
	("system_volume", "what is the volume of the computer", {}),
	("goose_info", "is Goose installed", {}),
	("focus_info", "", {}),
	("about_focus", "what is this control", {}),
	("read_text", "", {"target": "window"}),
	("list_items", "", {"about": ""}),
	("list_items", "", {"about": "button"}),
	("page_outline", "", {}),
	("find_setting", "", {"words": "how fast it speaks"}),
	("find_command", "", {"words": "say the title of the window"}),
	("search_help", "", {"words": "input help"}),
	("nvda_log", "read the Linda log and tell me what is wrong", {}),
	("audit_nvda", "do a full audit of Linda", {}),
	("addon_info", "", {"addon": "VisionClaw", "about": ""}),
	("disk_space", "what takes the room on my drive", {}),
	("find_files", "find my file report", {}),
	("recycle_bin", "", {}),
	("windows_part", "open the start menu", {}),
	("ps_run", "run this PowerShell: Get-Process", {}),
	("ps_abilities", "what can you do with commands", {}),
	("ps_history", "which commands did you run", {}),
	("native_info", "which native helpers do you have", {}),
	("get_ffmpeg", "download ffmpeg", {}),
	("check_update", "", {}),
	("tools_info", "which tools did you download", {}),
	("voice_info", "which voices can VisionClaw use", {}),
	("list_skills", "which skills do you have", {}),
	("guides_info", "which guides do you have", {}),
	("chain_info", "which chains do you have", {}),
	("jaws_help", "how do I do this in jaws", {}),
	("classic_speech", "make Linda say less", {}),
)


def test_toolsThatLook(session):
	# Looking for a newer version goes online, so it asks before.
	said = [(name, request or fields, *(session.does if name == "check_update" else session.tool)(name, request, timeout=150, **fields)) for name, request, fields in LOOKS]
	print(session.log[-6000:])
	for name, _request, _worked, text in said:
		# Linda's own user guide, and the names of its files, say NVDA.
		if name not in ("search_help", "addon_info", "nvda_log", "audit_nvda"):
			assert not re.search(r"\bNVDA\b(?! (?:Developer|Add-on Development) Guide)", text), (name, text)
	_ended(session)
