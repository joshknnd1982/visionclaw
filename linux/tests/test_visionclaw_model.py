# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw in a real Linda with a real small model, Qwen3.5 2B, on the processor alone: the model is downloaded in
VisionClaw's own window, and then it is asked, looks at the screen, and changes a setting. Needs the internet
(LINDA_RIG_NET=1) and about 2 GB; run on its own."""
import re
import time

import pytest
from visionclawRig import Session

MODEL = "qwen3.5-2b"


@pytest.fixture
def session(desktop, tmp_path):
	# Speech as status and the thinking of a model take long on a processor alone; what is asked stays asked.
	return Session(desktop, tmp_path, {"visionModel": MODEL, "coderModel": MODEL, "debugLog": "detailed", "backend": "cpu"})


def _ask(session, words, *parts, timeout=900):
	"""A request typed into the Ask window, as a user types it; what was spoken until the answer came."""
	mark = session.desktop.mark()
	session.desktop.press("Insert+alt+c")
	session.heard("Ask VisionClaw", since=mark)
	time.sleep(1)
	session.desktop.typeText(words)
	started = time.monotonic()
	mark = session.desktop.mark()
	session.desktop.press("Return")
	try:
		said = session.heard(*parts, since=mark, timeout=timeout)
	finally:
		print(f"=== {words} ({time.monotonic() - started:.0f} s)\n" + "\n".join(session.spoken(mark)), flush=True)
	return said


def test_withAModel(session):
	desktop = session.desktop
	mark = desktop.mark()
	desktop.press("Insert+alt+m")
	session.heard("VisionClaw models", since=mark)
	time.sleep(2)
	started = time.monotonic()
	desktop.press("Return")
	try:
		session.heard("ready to use", since=mark, timeout=1200)
	finally:
		print(f"=== downloading ({time.monotonic() - started:.0f} s)\n" + "\n".join(session.spoken(mark))[:4000], flush=True)
	files = sorted(path.name for path in (session.data / "visionclaw" / "models").rglob("*") if path.is_file())
	print(files)
	assert "Qwen3.5-2B-Q4_K_M.gguf" in files
	desktop.press("Escape")
	time.sleep(1)
	print(session.tool("engine_info", "which engine is VisionClaw using"))
	try:
		# A look at the window in front, by its picture.
		mark = desktop.mark()
		started = time.monotonic()
		desktop.press("Insert+alt+w")
		deadline = time.monotonic() + 900
		while not re.search(r"button|window|text|screen", "\n".join(session.spoken(mark)[2:]), re.IGNORECASE):
			assert time.monotonic() < deadline, session.spoken(mark)
			time.sleep(0.5)
		time.sleep(3)
		print(f"=== the window described ({time.monotonic() - started:.0f} s)\n" + "\n".join(session.spoken(mark)), flush=True)
		desktop.press("Escape")
		time.sleep(1)
		_ask(session, "how many legs does a spider have", "8")
		desktop.press("Escape")
		time.sleep(1)
		before = session.run("import config\nresult = config.conf['keyboard']['speakTypedWords']")
		_ask(session, "turn on speak typed words", "typed words")
		deadline = time.monotonic() + 600
		while session.run("import config\nresult = config.conf['keyboard']['speakTypedWords']") == before:
			assert time.monotonic() < deadline, session.log[-6000:]
			time.sleep(1)
	finally:
		print(session.log[-15000:])
