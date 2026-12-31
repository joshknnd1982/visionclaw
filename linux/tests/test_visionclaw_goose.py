# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw and the real Goose, of the system's packages, in a real Linda with a real small model: Goose is found, set up
with one small job, given a task in a project of its own, and its settings are put back. Needs the internet for the model
(LINDA_RIG_NET=1); VISIONCLAW_TEST_GOOSE names Goose's program."""
import os
from pathlib import Path

import pytest
from test_visionclaw_actions import NO
from visionclawRig import Session, getModel

# One file for both jobs. The smaller models do not get Goose's first small job done: they answer in words and write no file.
MODEL, CODER, FILE = "qwen3.5-4b", "qwen3.5-4b-coder", "Qwen3.5-4B-Q4_K_M.gguf"
GOOSE = os.environ.get("VISIONCLAW_TEST_GOOSE", "")


@pytest.fixture
def session(desktop, tmp_path):
	return Session(desktop, tmp_path, {"visionModel": MODEL, "coderModel": CODER, "debugLog": "detailed", "backend": "cpu", "engineTune": "asked"}, env={"VISIONCLAW_GOOSE": GOOSE})


def _settings():
	folder = Path(os.environ.get("XDG_CONFIG_HOME") or Path(os.environ["HOME"], ".config"), "goose")
	return {path.name: path.read_text(encoding="utf-8", errors="replace") for path in folder.glob("*") if path.is_file()}


def test_goose(session):
	assert os.access(GOOSE, os.X_OK), f"No Goose at {GOOSE!r}"
	getModel(session, FILE)
	try:
		worked, said = session.tool("goose_info", "is Goose installed")
		assert worked and "1." in said, said
		worked, said = session.does("goose_setup", "set up Goose", timeout=2400)
		assert worked and "Goose is ready" in said, said
		assert "visionclaw-local" in "".join(_settings().values()), _settings()
		worked, said = session.does("goose_project", "start a coding project called spoken greeting", timeout=120)
		assert worked, said
		# Whether two billion numbers write the program well is the model's matter; it is said, and nothing in VisionClaw fails.
		worked, said = session.does("goose_task", "ask Goose to write a Python program that prints hello from Sona", timeout=2400)
		assert "fault inside VisionClaw" not in said, said
		worked, said = session.does("goose_changes", "what did Goose change", timeout=120)
		assert "fault inside VisionClaw" not in said, said
		# What can be done with a project and its program afterwards. Goose Desktop is not there, and nothing is put on GitHub.
		for name, request, answer in (
				("goose_hint", "tell Goose to always use short sentences in my spoken greeting project", ("Return",)),
				("goose_hints", "read the hints for Goose in my spoken greeting project", ("Return",)),
				("goose_run", "run my spoken greeting program", ("Return",)),
				("goose_test", "test my spoken greeting program", ("Return",)),
				("goose_keep", "keep the work in my spoken greeting project", ("Return",)),
				("goose_undo", "undo what Goose did in my spoken greeting project", ("Return",)),
				("goose_undo", "bring back what I undid in my spoken greeting project", ("Return",)),
				("goose_update", "is there a newer Goose", NO),
				("goose_open", "open Goose's own window", NO),
				("goose_publish", "publish my spoken greeting project to GitHub", NO)):
			worked, said = session.does(name, request, timeout=600, answer=answer)
			assert said.strip() and "fault inside VisionClaw" not in said, (name, said)
		worked, said = session.does("goose_remove", "remove Goose", timeout=120)
		assert worked and "still here" in said, said
		assert "visionclaw-local" not in "".join(_settings().values()), _settings()
	finally:
		print(session.log[-25000:])
