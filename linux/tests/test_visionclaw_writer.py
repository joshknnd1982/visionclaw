# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A paper in LibreOffice Writer, formatted by VisionClaw in a real Linda: the question is heard and answered by keys, and what
came of it is read from the file LibreOffice then saves. VISIONCLAW_TEST_WRITER is the command that starts LibreOffice,
VISIONCLAW_TEST_FONTS a folder with the Liberation fonts."""
import contextlib
import os
import signal
import subprocess
import time

import desktopSession
import paper
import pytest
from visionclawRig import Session

WRITER = os.environ.get("VISIONCLAW_TEST_WRITER", "")


@pytest.mark.skipif(not WRITER, reason="there is no LibreOffice")
def test_aPaper(desktop, tmp_path):
	path = tmp_path / "paper.fodt"
	paper.write(path)
	fonts = tmp_path / "fonts.conf"
	fonts.write_text(
		f'<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>{os.environ["VISIONCLAW_TEST_FONTS"]}</dir><cachedir>{tmp_path}/fontcache</cachedir></fontconfig>', encoding="utf-8")
	session = Session(desktop, tmp_path)

	def front(name, seconds):
		end = time.monotonic() + seconds
		while not any(name in title for title in desktopSession.activeTopLevelNames()):
			for title in desktopSession.topLevelNames():
				if name in title:
					desktopSession.activate(title)
			assert time.monotonic() < end, f"{name} is not in front: {desktopSession.topLevelNames()}"
			time.sleep(0.5)
	# On Sona Linux's desktop, MATE, LibreOffice takes GTK for its windows by itself.
	program = subprocess.Popen(
		[WRITER, "--norestore", "--nologo", "--nofirststartwizard", f"-env:UserInstallation=file://{tmp_path}/profile", str(path)],
		env={**os.environ, "FONTCONFIG_FILE": str(fonts), "SAL_USE_VCLPLUGIN": "gtk3"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
	try:
		_work(desktop, session, path, front)
	finally:
		with contextlib.suppress(ProcessLookupError):
			os.killpg(program.pid, signal.SIGKILL)


def _work(desktop, session, path, front):
	front("paper.fodt", 120)
	time.sleep(5)
	for _ in range(3):
		# A tip of the day, or a greeting of a new version, is closed first.
		if not any("paper.fodt" in title for title in desktopSession.activeTopLevelNames()):
			desktop.press("Escape")
			time.sleep(1)
	front("paper.fodt", 30)
	print("in front:", session.run("import api\nresult = [api.getForegroundObject().name, api.getFocusObject().name, api.getFocusObject().appModule.appName]"))

	def saved():
		before = path.stat().st_mtime_ns
		desktop.press("Control+s")
		end = time.monotonic() + 30
		while path.stat().st_mtime_ns == before:
			assert time.monotonic() < end, f"LibreOffice did not save: {desktopSession.topLevelNames()}"
			time.sleep(0.2)
		time.sleep(1)
		return paper.formats(path)

	# The document in front is what the chat reads, the whole of it.
	kind, title, text, why = session.run("""
		from globalPlugins.visionClaw import frontreader
		front = onMain(frontreader.remember)
		chunks, why = frontreader.read(front, None)
		result = [front["kind"], front["title"], "".join(item for chunk in chunks for item in chunk if isinstance(item, str)), why]
	""", timeout=120)
	assert (kind, title, why) == ("writer", "paper.fodt", None) and "Introduction" in text and all(source in text for source in paper.SOURCES), (kind, title, why, text[:500])
	worked, said = session.tool("check_layout", "does this paper fit on one page and do any text boxes overlap")
	assert worked and "Note" in said and "Remark" in said and "LibreOffice Writer" in said, said
	worked, said = session.ask("format_document", "format this document in APA style", "paper dot fodt", "Times New Roman", timeout=120)
	assert worked and "In LibreOffice Writer, Control+Z undoes all of it in one step." in said, said
	front("paper.fodt", 10)
	found = saved()
	assert "Times New Roman" in found["style:font-name"] and "200%" in found["fo:line-height"] and "0.5in" in found["fo:text-indent"] | found["fo:margin-left"], found
	# All of it goes with one Control+Z.
	desktop.press("Control+z")
	time.sleep(1)
	found = saved()
	assert "Times New Roman" not in found["style:font-name"] and "200%" not in found["fo:line-height"], found
	worked, said = session.ask("format_document", "double-space all paragraphs", "paper dot fodt", answer=("Down", "Return"))
	assert "You said no" in said, said
