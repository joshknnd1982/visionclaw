# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Lays out VisionClaw as an add-on for Linda, the screen reader of Sona Linux (NVDA's own source, brought to Linux).

Used by package.nix, and by the tests:
  python linux/make_addon.py OUT --program NAME=PATH ... [--engine PATH]

OUT becomes the add-on's folder: the add-on as it is on Windows, without what is made for Windows alone (LEFT_OUT), with
"platforms = windows, linux" in its manifest, which Linda needs to load it, and with linux-paths.json, which tells VisionClaw
where the package's own programs are (claw/host.py). The engine, llama.cpp's server, is started once and asked for its version
and its options; where it lacks an option VisionClaw gives it, nothing is made.
"""
import argparse
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "addon")
PLUGIN = os.path.join(SOURCE, "globalPlugins", "visionClaw")
# The engine and the helpers in these folders are programs for Windows (the package has its own), "data" is a user's.
LEFT_OUT = ("engine", "native", "data", "__pycache__")
# Linda looks for the module of a program by the program's name: Goose Desktop is goose.exe on Windows and goose-desktop here.
SAME_PROGRAM = {"goose-desktop": "goose"}
PLATFORMS = "platforms = windows, linux"


def plain(name):
	"""One of VisionClaw's plain modules (claw), without the screen reader."""
	if "visionClaw" not in sys.modules:
		package = types.ModuleType("visionClaw")
		package.__path__ = [PLUGIN]
		sys.modules["visionClaw"] = package
	return importlib.import_module("visionClaw.claw." + name)


def manifest(text):
	"""The manifest with the platforms the add-on is for, set where the version is. The rest stays as it is."""
	if re.search(r"^platforms\s*=", text, re.MULTILINE):
		return text
	changed, count = re.subn(r"^version = .*$", lambda found: found.group(0) + "\n" + PLATFORMS, text, count=1, flags=re.MULTILINE)
	if count != 1:
		sys.exit("The manifest has no line that begins with: version =")
	return changed


def engineFacts(path):
	"""What the engine says of itself, as claw/engines.py reads it on Windows. Ends the build where an option is missing."""
	engines = plain("engines")

	def said(option):
		done = subprocess.run([path, option], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
		return done.stdout + "\n" + done.stderr

	facts, helpText = engines.parseVersion(said("--version")), said("--help")
	if facts is None:
		sys.exit(f"The engine {path} did not say which version it is:\n{said('--version')}")
	missing = engines.missingFlags(helpText)
	if missing:
		sys.exit(f"The engine {path} does not know the options VisionClaw starts it with: {', '.join(missing)}")
	return dict(facts, program=path, flags=sorted(engines.flagsIn(helpText) & set(engines.RECORDED)))


def janasFacts(folder):
	"""What Janas-LLM, the second engine, says of itself (claw/janas.py). Ends the build where VisionClaw cannot use it."""
	def said(path, option):
		done = subprocess.run([path, option], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
		return done.stdout + "\n" + done.stderr
	try:
		return plain("janas").packaged(folder, said)
	except ValueError as e:
		sys.exit(str(e))


def pythonFacts(path):
	"""What package.nix says of the Python for the user's own programs (onlinux/pyenv.py), each part of it seen to be there."""
	with open(path, encoding="utf-8") as f:
		facts = json.load(f)
	gone = [name for name in [facts["path"], facts["base"], *facts["sites"], *facts["libraries"], *(part for value in facts["environment"].values() for part in value.split(":"))] if not os.path.exists(name)]
	if gone:
		sys.exit("Not there: " + ", ".join(gone))
	return facts


def make(out, programs, engine="", package="", janas="", python=""):
	if os.path.exists(out):
		sys.exit(f"{out} is there already.")
	for name, path in programs.items():
		if not (os.path.isabs(path) and os.access(path, os.X_OK)):
			sys.exit(f"{name}: there is no program at {path}")
	shutil.copytree(SOURCE, out, ignore=lambda folder, names: [
		name for name in names if name.endswith(".pyc") or name == "__pycache__" or (folder == SOURCE and name in LEFT_OUT)])
	left = [os.path.join(folder, name) for folder, _folders, names in os.walk(out) for name in names if name.lower().endswith((".exe", ".dll", ".pyd"))]
	if left:
		sys.exit("Programs for Windows are in the add-on: " + ", ".join(left))
	for name, module in SAME_PROGRAM.items():
		with open(os.path.join(out, "appModules", name + ".py"), "w", encoding="utf-8", newline="\n") as f:
			f.write(f"from .{module} import *  # noqa: F401,F403\n")
	shutil.copyfile(os.path.join(ROOT, "linux", "electron.py"), os.path.join(out, "appModules", "electron.py"))
	path = os.path.join(out, "manifest.ini")
	with open(path, encoding="utf-8") as f:
		text = f.read()
	with open(path, "w", encoding="utf-8", newline="\n") as f:
		f.write(manifest(text))
	# Each of the native helpers is run only where it is the one that was packed (onlinux/deeplook.py).
	with open(os.path.join(out, "globalPlugins", "visionClaw", "onlinux", "looker.py"), "rb") as f:
		looker = f.read()
	paths = {"programs": dict(sorted(programs.items())), "looker": {"sha256": hashlib.sha256(looker).hexdigest(), "size": len(looker), "version": "1.0.0"}}
	if package:
		paths["package"] = package
	if engine:
		paths["programs"][plain("engines").EXE if sys.platform.startswith("linux") else "llama-server"] = engine
		paths["engine"] = engineFacts(engine)
	if janas:
		paths["janas"] = janasFacts(janas)
	if python:
		paths["programPython"] = pythonFacts(python)
	with open(os.path.join(out, plain("host").PATHS_FILE), "w", encoding="utf-8", newline="\n") as f:
		f.write(json.dumps(paths, indent=1, sort_keys=True) + "\n")


def main():
	parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	parser.add_argument("out")
	parser.add_argument("--program", action="append", default=[], metavar="NAME=PATH")
	parser.add_argument("--engine", default="")
	parser.add_argument("--janas", default="", help="the folder of janas-server, vkcheck and jns_check")
	parser.add_argument("--program-python", default="", help="a file of JSON: the Python for the user's own programs")
	parser.add_argument("--package", default="")
	asked = parser.parse_args()
	make(asked.out, dict(one.split("=", 1) for one in asked.program), asked.engine, asked.package, asked.janas, asked.program_python)


if __name__ == "__main__":
	main()
