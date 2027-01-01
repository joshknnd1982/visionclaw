# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What VisionClaw does for its user in a real Linda, without a model: opening a program, typing, clicking, keys, windows,
settings, files and the volume. Each question before a change is heard and answered with the keyboard, and what came of it
is read from the program, the settings or the disk, not from what VisionClaw says."""
import contextlib
import json
import os
import signal
import sys
import tempfile
import time
from pathlib import Path

import desktopSession
import pytest
from pulseFixture import PulseFixture
from visionclawRig import HERE, Session

NOTEBOOK = "Quarterly notebook"
YES, NO, CLOSED = ("Return",), ("Down", "Return"), ("Escape",)


@pytest.fixture
def session(desktop, tmp_path):
	# In the home folder, as it is for a user: the trash takes files only of the drive it is on itself.
	data = Path(tempfile.mkdtemp(prefix=".data-", dir=os.environ["HOME"]))
	programs = data / "applications"
	programs.mkdir(parents=True)
	(programs / "notebook.desktop").write_text(
		f"[Desktop Entry]\nType=Application\nName={NOTEBOOK}\nExec={sys.executable} {HERE / 'notebook.py'} {tmp_path / 'notebook.json'}\n", encoding="utf-8")
	yield Session(desktop, tmp_path, data=data)
	# A program VisionClaw opened goes on when Linda ends, as it should; the next test begins without it.
	if (tmp_path / "notebook.json").exists():
		with contextlib.suppress(ProcessLookupError):
			os.kill(json.loads((tmp_path / "notebook.json").read_text(encoding="utf-8"))["pid"], signal.SIGKILL)


def _until(check, what, session, seconds=15):
	end = time.monotonic() + seconds
	while True:
		try:
			if check():
				return
		except (OSError, ValueError):
			pass
		assert time.monotonic() < end, f"{what}\n{session.log[-6000:]}"
		time.sleep(0.1)


def _setting(session, section, name):
	return session.run(f"import config\nresult = config.conf[{section!r}][{name!r}]")


def _open(session):
	started = time.monotonic()
	worked, said = session.does("open_thing", "open the quarterly notebook", first=("find_thing",), thing="")
	assert worked and NOTEBOOK in said, said
	_until(lambda: NOTEBOOK in desktopSession.activeTopLevelNames(), "The program is not in front", session)
	assert time.monotonic() - started < 14, "Opening a program took too long"


def test_aProgram(session, tmp_path):
	def notebook():
		return json.loads((tmp_path / "notebook.json").read_text(encoding="utf-8"))
	mark = session.desktop.mark()
	_open(session)
	session.heard(NOTEBOOK, "Heading of the note", since=mark)

	# No types nothing; yes types all of it, with letters and signs that are on no key of the layout.
	text = "Zoë: 3 < 4 & 5 日"
	session.ask("type_text", f"type {text}", "type", answer=NO, text=text)
	assert notebook()["text"] == ""
	worked, said = session.ask("type_text", f"type {text}", "type", answer=YES, text=text)
	assert worked, said
	_until(lambda: notebook()["text"] == text, f"In the field: {notebook()['text']!r}", session)

	worked, said = session.does("press_keys", "press control+a, control+c", keys="control+a, control+c")
	assert worked, said
	_until(lambda: session.run("import api\nresult = onMain(api.getClipData)") == text, "The clipboard does not have the text", session)

	for name, check in (("Save the note", lambda: notebook()["saved"] == 1), ("Remind me", lambda: notebook()["loud"])):
		worked, said = session.does("click_item", f"click {name}", first=("list_items",), item=name)
		assert worked, said
		_until(check, f"{name} was not clicked: {notebook()}", session)

	# The slider is set through AT-SPI, to a number, to a share of its range, and by steps.
	for request, value in (("set the loudness to 40", 40), ("set the loudness to 25 percent", 20), ("turn the loudness up 3 steps", None)):
		worked, said = session.does("set_control", request)
		assert worked and "is now" in said, said
		_until(lambda value=value: notebook()["loudness"] == value if value is not None else notebook()["loudness"] > 20, f"{request}: {notebook()}", session)

	# A choice in a combo box by its name, a name that is no choice of it, and a check box on the other page of the window.
	worked, said = session.does("set_control", "set the ink colour to green")
	assert worked and notebook()["colour"] == "Green", said
	worked, said = session.does("set_control", "set the ink colour to purple")
	assert notebook()["colour"] == "Green" and "purple" in said, said
	worked, said = session.does("go_to_control", "go to the ink colour box")
	assert worked and "It shows Green" in said, said
	# The keyboard is really there: the arrow keys choose, as VisionClaw said.
	session.desktop.press("Down")
	_until(lambda: notebook()["colour"] == "Blue", f"The box does not have the keyboard: {notebook()}", session)
	worked, said = session.does("set_control", "turn on wide margins")
	assert worked and "on the page Layout" in said and notebook()["margins"], said


def test_lindasOwnSettings(session):
	"""Her settings window, where an option may be on any of its pages: found, set, saved as she saves it."""
	mark = session.desktop.mark()
	session.desktop.press("Insert+control+g")
	session.heard("Settings: General", since=mark)
	time.sleep(1)
	assert _setting(session, "documentFormatting", "reportFontName") is False
	worked, said = session.does("set_control", "turn on font name in this program", timeout=120)
	assert worked and "on the page Document Formatting" in said, said
	session.desktop.press("Return")
	_until(lambda: _setting(session, "documentFormatting", "reportFontName") is True, "Font name was not turned on", session)


def test_windows(session):
	def front(name):
		return lambda: name in desktopSession.activeTopLevelNames()
	_open(session)
	for request, action, check in (
		("switch to the Fixture window", "switch to", front("Fixture window")),
		("switch to the quarterly notebook window", "switch to", front(NOTEBOOK)),
		("maximize the quarterly notebook window", "maximize", front(NOTEBOOK)),
		("restore the quarterly notebook window", "restore", front(NOTEBOOK)),
		("minimize the quarterly notebook window", "minimize", lambda: not front(NOTEBOOK)()),
		("close the quarterly notebook window", "close", lambda: NOTEBOOK not in desktopSession.topLevelNames()),
	):
		worked, said = session.does("window_action", request, first=("list_windows",), window="", action=action)
		assert worked, said
		_until(check, f"{request}: not so", session)


def test_settings(session):
	assert _setting(session, "keyboard", "speakCommandKeys") is False
	fields = {"setting": "keyboard.speakCommandKeys", "value": "on"}
	session.ask("set_setting", "turn on speak command keys", "command keys", answer=NO, **fields)
	assert _setting(session, "keyboard", "speakCommandKeys") is False
	session.ask("set_setting", "turn on speak command keys", "command keys", answer=YES, **fields)
	assert _setting(session, "keyboard", "speakCommandKeys") is True
	session.ask("undo_change", "undo that", "command keys", answer=YES, what="")
	assert _setting(session, "keyboard", "speakCommandKeys") is False


def test_files(session):
	home = Path(os.environ["HOME"])
	documents = home / "Documents"
	documents.mkdir(exist_ok=True)
	(documents / "budget 2026.txt").write_text("12", encoding="utf-8")
	worked, said = session.tool("find_files", "find my file budget")
	assert worked and "budget 2026.txt" in said, said
	session.ask("change_file", "rename my file budget 2026 to plan 2027", "plan 2027", answer=NO)
	assert (documents / "budget 2026.txt").exists()
	session.ask("change_file", "rename my file budget 2026 to plan 2027", "plan 2027", answer=YES)
	assert (documents / "plan 2027.txt").read_text(encoding="utf-8") == "12"
	# A no, and a question closed with Escape, leave the file; a yes puts it into the trash, from where it can be restored.
	session.ask("change_file", "delete my file plan 2027", "plan 2027", answer=NO)
	session.ask("change_file", "delete my file plan 2027", "plan 2027", answer=CLOSED)
	assert (documents / "plan 2027.txt").exists()
	worked, said = session.ask("change_file", "delete my file plan 2027", "plan 2027", answer=YES)
	assert worked and "trash" in said, said
	assert not (documents / "plan 2027.txt").exists()
	trash = session.data / "Trash"
	assert (trash / "files" / "plan 2027.txt").read_text(encoding="utf-8") == "12"
	assert "plan%202027.txt" in (trash / "info" / "plan 2027.txt.trashinfo").read_text(encoding="utf-8")
	worked, said = session.ask("empty_recycle_bin", "empty the trash", "1", answer=NO)
	assert (trash / "files" / "plan 2027.txt").exists()
	worked, said = session.ask("empty_recycle_bin", "empty the trash", "1", answer=YES)
	assert worked and not (trash / "files" / "plan 2027.txt").exists(), said


# Where the user is, as VisionClaw knows it: the program, what the focus is on, the window's title; the file; the folder; the picture.
WHERE = """
import api
from globalPlugins.visionClaw import chatfiles, explorer
def where():
	focus = api.getFocusObject()
	return [focus.appModule.appName, str(focus.role), focus.name, api.getForegroundObject().name], chatfiles.focusedFile(), explorer.folderOf(0), visionClaw()._explorerImage(focus)
result = onMain(where)
"""
# Sona's own program for its Desktop and Sona Files. Its name is what Linda names it by.
SONA_FILES = HERE / "sona" / "sona-desktop"
# The Desktop of Sona Linux as Linda meets it (sona-tools/sona-desktop): a list with one column, by a program of this name.
SONA_DESKTOP = """
import gi, os, sys
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
window = Gtk.Window(title="Desktop")
store = Gtk.ListStore(str)
for name in ("Home folder", "Trash", *sorted(os.listdir(sys.argv[1]))):
	store.append((name,))
view = Gtk.TreeView(model=store, headers_visible=False)
view.append_column(Gtk.TreeViewColumn("Name", Gtk.CellRendererText(), text=0))
view.get_accessible().set_name("Desktop")
window.add(view)
window.show_all()
Gtk.main()
"""


def _goTo(session, letter, *said):
	"""The next line of the list that begins with the letter, and what VisionClaw takes it for there."""
	desktop = session.desktop
	time.sleep(1.5)  # the next letter begins a new search, in Linda as in Windows
	mark = desktop.mark()
	desktop.press(letter)
	session.heard(*said, since=mark)
	time.sleep(0.3)
	found = session.run(WHERE)
	print(found)
	return found[1:]


def _attached(session, name, folder):
	"""The chat, opened on a file, attaches it, and knows the folder it came from."""
	mark = session.desktop.mark()
	session.desktop.press("Insert+alt+q")
	print(session.heard(f"Attached {name}", since=mark))
	assert session.run("result = visionClaw()._chatWindowBefore['folder']") == str(folder)


CLIPBOARD_FILES = "from globalPlugins.visionClaw import chatfiles\nresult = onMain(chatfiles.clipboardFiles)"


def test_sonaFiles(session, tmp_path):
	"""The same in Sona Files, the file manager of Sona, with the program itself (sona-tools/sona-desktop, as the workflow fetched
	it). A file of the same name lies on the Desktop, which is a window of the same program."""
	home, desktop = Path(os.environ["HOME"]), session.desktop
	assert SONA_FILES.is_file(), "the workflow puts it beside the tests"
	folder = home / "Documents" / "invoices"
	for place in (folder, home / "Pictures", home / "Desktop"):
		place.mkdir(parents=True, exist_ok=True)
		for name in ("a letter.txt", "beach.png"):
			(place / name).write_text("Dear reader, the oak is green.", encoding="utf-8")
	(folder / "sub").mkdir(exist_ok=True)
	(folder / "sub" / "walnut.txt").write_text("A walnut.", encoding="utf-8")

	desktop.startApp([sys.executable, str(SONA_FILES), "files", str(folder)], title="Invoices - Files", timeout=30)
	desktopSession.activate("Invoices - Files")
	time.sleep(1)
	assert _goTo(session, "b", "beach.png") == [str(folder / "beach.png"), str(folder), str(folder / "beach.png")]
	assert _goTo(session, "s", "sub, folder") == [None, str(folder), None]
	assert _goTo(session, "a", "a letter.txt") == [str(folder / "a letter.txt"), str(folder), None]
	# Picked with Space, its line says so after the name, and it is the same file.
	mark = desktop.mark()
	desktop.press("space")
	session.heard("1 picked", since=mark)
	time.sleep(0.5)
	found = session.run(WHERE)
	assert found[0][2] == "a letter.txt, picked" and found[1:] == [str(folder / "a letter.txt"), str(folder), None], found
	desktop.press("Control+c")
	time.sleep(1)
	assert session.run(CLIPBOARD_FILES) == [str(folder / "a letter.txt")]
	_attached(session, "a letter.txt", folder)
	desktopSession.activate("Invoices - Files")
	desktop.press("Escape")
	# A tab more changes the line that says the folder.
	desktop.press("Control+t")
	time.sleep(1)
	assert _goTo(session, "b", "beach.png")[:2] == [str(folder / "beach.png"), str(folder)]
	# What a search found lies in another folder than the one that is shown.
	desktop.press("Control+f")
	time.sleep(1)
	mark = desktop.mark()
	desktop.typeText("walnut")
	desktop.press("Return")
	session.heard("walnut.txt, in sub", since=mark)
	time.sleep(0.5)
	found = session.run(WHERE)
	assert found[1:] == [str(folder / "sub" / "walnut.txt"), str(folder), None], found
	desktop.press("BackSpace")
	time.sleep(1)
	# VisionClaw lists its window as the file manager, and not as the Desktop.
	listed = session.run("from globalPlugins.visionClaw.onlinux import computerside\nresult = [(w['title'], w['app']) for w in computerside.openWindows()]")
	assert ["Invoices - Files", "sona-files"] in [list(one) for one in listed], listed
	desktop.press("alt+Home")
	assert _goTo(session, "d", "D")[1] == str(home)


def test_theFileManager(session, tmp_path):
	"""The file the user is on in Caja, which Sona had before Sona Files and MATE has elsewhere, is the one VisionClaw takes, and it
	knows the folder; not another file of that name, though it is newer. And the one on Sona's Desktop."""
	home, desktop = Path(os.environ["HOME"]), session.desktop
	folder, other, shown = home / "Documents" / "letters", home / "Pictures", home / "Desktop"
	for place in (folder, other, shown):
		place.mkdir(parents=True, exist_ok=True)
		for name in ("a letter.txt", "beach.png"):
			(place / name).write_text("Dear reader, the oak is green.", encoding="utf-8")
	(folder / "sub").mkdir(exist_ok=True)

	def goTo(letter, *said):
		return _goTo(session, letter, *said)

	desktop.startApp(["caja", "--no-desktop", str(folder)], title="letters", timeout=30)
	desktopSession.activate("letters")
	for view in ("control+1", "control+2"):
		time.sleep(1)
		desktop.press(view)
		assert goTo("b", "beach.png") == [str(folder / "beach.png"), str(folder), str(folder / "beach.png")]
		assert goTo("s", "sub") == [None, str(folder), None]
		assert goTo("a", "a letter.txt") == [str(folder / "a letter.txt"), str(folder), None]
	# The file is copied in Caja, and VisionClaw's chat would attach it with Control+V.
	desktop.press("Control+c")
	time.sleep(1)
	assert session.run(CLIPBOARD_FILES) == [str(folder / "a letter.txt")]
	_attached(session, "a letter.txt", folder)
	desktopSession.activate("letters")
	desktop.press("alt+Home")
	assert goTo("d", "D")[1] == str(home)

	program = tmp_path / "sona-desktop"
	program.write_text(SONA_DESKTOP, encoding="utf-8")
	desktop.startApp([sys.executable, str(program), str(shown)], title="Desktop")
	desktopSession.activate("Desktop")
	assert goTo("b", "beach.png") == [str(shown / "beach.png"), None, str(shown / "beach.png")]


def test_commandLine(session):
	"""A command the user wrote themselves runs in bash after its question; a no leaves everything as it is."""
	folder = Path(os.environ["HOME"], "command line")
	folder.mkdir(exist_ok=True)
	(folder / "kept.txt").write_text("kept", encoding="utf-8")
	worked, said = session.does("command_line", "run the command git --version")
	assert worked and "git version" in said, said
	worked, said = session.ask("command_line", f"run the command rm -r '{folder}'", "rm -r", answer=NO)
	assert (folder / "kept.txt").exists(), said
	worked, said = session.ask("command_line", f"run the command rm -r '{folder}'", "rm -r", answer=YES)
	assert not folder.exists(), said


def test_volume(desktop, tmp_path):
	with PulseFixture(tmp_path / "pulse") as pulse:
		session = Session(desktop, tmp_path, env=pulse.childEnv())
		said = [session.does("system_volume", request) for request in (
			"set the volume of the computer to 40 percent", "what is the volume of the computer", "turn the volume of the computer up", "mute the computer", "unmute the computer")]
		assert all(worked for worked, _text in said), said
		assert "40 percent" in said[1][1], said
		# Asking by voice records with the system's sound: here from what the one sink plays, which is silence.
		sizes = session.run("""
			import threading
			from globalPlugins.visionClaw import voiceinput
			result = [len(chunk) for chunk in voiceinput.chunks(threading.Event(), 1.5)]
		""")
		assert len(sizes) >= 5 and set(sizes) == {session.run("from globalPlugins.visionClaw.claw import voice\nresult = voice.CHUNK_BYTES")}, sizes


def test_textInAPicture(session, desktop):
	"""Linda's own text recognition, through VisionClaw, on a picture of the screen."""
	desktop.startApp(desktop.fixture("ocrWindow"), title="Recognition window")
	desktopSession.activate("Recognition window")
	time.sleep(1)
	worked, said = session.tool("read_text", "", target="screen", timeout=120)
	assert worked and "quarterly report" in said.lower(), said
