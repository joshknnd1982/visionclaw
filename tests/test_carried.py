# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A copy with everything in it on Linux, where the data is not in the add-on's folder (claw/portable.py, claw/host.py,
onlinux/carried.py). Plain Python, in folders of the test's own; the same on every system.

  python tests/test_carried.py
"""
import json
import os
import shutil
import sys
import tempfile

import harness  # noqa: F401
from visionClaw.claw import host, portable
from visionClaw.onlinux import carried

WORK = tempfile.mkdtemp()


def write(path, text="x"):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as f:
		f.write(text)


def read(path):
	with open(path, encoding="utf-8") as f:
		return f.read()


def test_whatIsInIt():
	config, data = os.path.join(WORK, "config"), os.path.join(WORK, "share", "visionclaw")
	addon = os.path.join(config, "addons", "visionClaw")
	write(os.path.join(addon, "manifest.ini"), "name = visionClaw")
	write(os.path.join(addon, ".visionclaw-linda-setup"), "/nix/store/x")
	write(os.path.join(addon, "globalPlugins", "visionClaw", "__pycache__", "a.pyc"))
	write(os.path.join(addon, host.PATHS_FILE), json.dumps({"programs": {"llama-server": "/nowhere/llama-server"}, "looker": {"sha256": "own"}}))
	write(os.path.join(data, "models", "a", "model.gguf"), "model")
	write(os.path.join(data, "memories", "one.md"), "remembered")
	write(os.path.join(config, "nvda.ini"), "[speech]")
	write(os.path.join(config, "speechDicts", "default.dic"), "x")
	write(os.path.join(config, "addons", "other", "manifest.ini"), "name = other")
	write(os.path.join(config, "addons", "gone.delete", "manifest.ini"), "name = gone")
	found = portable.files(addon, data)
	assert {name for _full, name, _size in found} == {"manifest.ini", host.PATHS_FILE, "data/models/a/model.gguf", "data/memories/one.md"}, found
	own = carried.settings(config)
	assert {name for _full, name, _size in own} == {"nvda.ini", "speechDicts/default.dic", "addons/other/manifest.ini"}, own
	files, extras = carried.into(found, {f"{portable.DATA}/{portable.SETTINGS_FILE}": b"{}"})
	flash = os.path.join(WORK, "flash")
	os.makedirs(flash)
	assert carried.find(flash) == (None, None)
	made = os.path.join(flash, carried.NAME)
	copied, skipped = portable.copyTo(own + files, made, extras)
	assert (copied, skipped) == (10, 0), (copied, skipped)
	assert carried.find(flash) == (made, portable.PORTABLE) == carried.find(made)
	assert read(os.path.join(made, "addons", "visionClaw", "data", "models", "a", "model.gguf")) == "model"
	assert "--config-path" in read(os.path.join(made, carried.STARTER)) and "\r" not in read(os.path.join(made, carried.STARTER))
	assert portable.copyTo(files, made, extras)[1] == 4  # the second time only what is new
	return made


def test_itsDataStaysThere(made):
	"""In a Linda folder to carry around the data is in there, elsewhere where Linux keeps it."""
	before, there = host._ADDON_DIR, os.path.join(made, "addons", "visionClaw")
	try:
		host._ADDON_DIR = there
		assert host.dataDir() == os.path.join(there, "data")
		os.remove(os.path.join(there, "data", host.STAYS))
		assert os.path.basename(host.dataDir()) == "visionclaw"
	finally:
		host._ADDON_DIR = before


def test_theProgramsOfThisComputer(made):
	"""A copy names programs of the computer it was made on. Here they are those of the package on this one."""
	there = os.path.join(made, "addons", "visionClaw")
	package = os.path.join(WORK, "package", "share", "linda", "addons", "visionClaw")
	write(os.path.join(package, host.PATHS_FILE), json.dumps({"programs": {"llama-server": sys.executable}, "looker": {"sha256": "other"}, "engine": {"build": 1}}))
	linux, packages, runs = host.LINUX, host._packages, host._runs
	try:
		host._runs = lambda path: bool(path) and os.path.isfile(path)
		host._packages = lambda: (os.path.join(WORK, "no"), package)
		host.LINUX = True
		host._paths.clear()
		found = host.paths(there)
		assert found["programs"]["llama-server"] == sys.executable and found["engine"] == {"build": 1} and found["looker"] == {"sha256": "own"}, found
		assert host.paths(os.path.join(WORK, "no")) == {}
		host._packages = lambda: ()
		host._paths.clear()
		assert host.paths(there)["programs"] == {"llama-server": "/nowhere/llama-server"}
	finally:
		host.LINUX, host._packages, host._runs = linux, packages, runs
		host._paths.clear()


def test_whatThisComputerHasIsKept():
	"""What came inside an add-on moves to where the data is; a file this computer has already stays as it is."""
	came, here = os.path.join(WORK, "came"), os.path.join(WORK, "here")
	write(os.path.join(came, "models", "a", "model.gguf"), "theirs")
	write(os.path.join(came, "models", "b", "model.gguf"), "new")
	write(os.path.join(came, "lessons.json"), "theirs")
	write(os.path.join(here, "models", "a", "model.gguf"), "mine")
	write(os.path.join(here, "lessons.json"), "mine")
	assert portable.moveIn(came, here, mine=False) == (1, [])
	assert not os.path.exists(came)
	assert [read(os.path.join(here, *name)) for name in (("models", "a", "model.gguf"), ("models", "b", "model.gguf"), ("lessons.json",))] == ["mine", "new", "mine"]


def main():
	try:
		made = test_whatIsInIt()
		test_theProgramsOfThisComputer(made)
		test_itsDataStaysThere(made)
		test_whatThisComputerHasIsKept()
		assert portable.check(True, [portable.FAT_LIMIT + 1], None, "vfat")[0] == portable.TOO_BIG_FOR_FAT
	finally:
		shutil.rmtree(WORK, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	main()
