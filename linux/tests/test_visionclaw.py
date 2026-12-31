# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw, as its Nix package has it, in a real Linda on a desktop of its own (X11 with marco, as Sona's MATE)."""
import re
import signal

import pytest
from visionclawRig import Session


@pytest.fixture
def session(desktop, tmp_path):
	return Session(desktop, tmp_path)


def _ended(session):
	"""Linda ends by itself, and nothing in its log or VisionClaw's is an error."""
	session.nvda.process.send_signal(signal.SIGTERM)
	assert session.nvda.waitForExit(20) == 0, session.nvda.describe()
	session.nvda.assertClean(logNames=("nvda.log",))
	assert not re.search(r"Traceback|\bERROR\b", session.log), session.log[-8000:]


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
	print(session.heard("package", since=mark))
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
	said = [(name, request or fields, *session.tool(name, request, timeout=150, **fields)) for name, request, fields in LOOKS]
	print(session.log[-6000:])
	for name, _request, _worked, text in said:
		# Linda's own user guide, and the names of its files, say NVDA.
		if name not in ("search_help", "addon_info", "nvda_log", "audit_nvda"):
			assert not re.search(r"\bNVDA\b", text), (name, text)
	_ended(session)
