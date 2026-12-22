# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Takes real programs apart with the real tools through VisionClaw's own code (taketools.py), outside NVDA, with stand-ins for NVDA.

  python -u tests/live_apart.py FOLDER PROGRAM ...                       only the tools: what was found, no model
  VC_APART=FOLDER python -u tests/live_goose.py MODELS ID LABEL ...        the real Goose with a real model then writes them again

FOLDER: a folder of its own for the tools and what is made; archives in FOLDER/dl are used in place of a download, held against the
same checksum. Nothing is downloaded by this script. No program is run here."""
import hashlib
import os
import shutil
import sys
import time
import types

import harness  # noqa: F401


def stand(name, **what):
	module = types.ModuleType(name)
	module.__dict__.update(what)
	sys.modules[name] = module
	setattr(sys.modules["visionClaw"], name.split(".", 1)[1], module)


def standIns():
	stand("visionClaw.chatfiles", focusedFile=lambda: None)
	stand("visionClaw.computertools")
	stand("visionClaw.goosebridge", bridgeFor=lambda plugin: None)
	stand("visionClaw.goosetools", pythonFor=lambda project: sys.executable)
	stand("visionClaw.tooltools", toolsFor=lambda plugin: plugin.tools)


def main():
	base = os.path.realpath(sys.argv[1])
	from visionClaw import psrun
	from visionClaw.claw import revtools, takeapart, toolpacks
	from visionClaw.claw import task as taskModule
	standIns()
	from visionClaw import taketools
	plugin = types.SimpleNamespace(dataDir=os.path.join(base, "data"), psKeep=types.SimpleNamespace(workFolder=lambda: os.path.join(base, "work")))
	plugin.tools = toolpacks.Tools(os.path.join(base, "data", "tools"))

	def fetch(url, dest, size, sha256, progress, cancel, hosts):
		for name in os.listdir(os.path.join(base, "dl")):
			path = os.path.join(base, "dl", name)
			if os.path.getsize(path) == size:
				with open(path, "rb") as f:
					if hashlib.file_digest(f, "sha256").hexdigest() == sha256:
						shutil.copyfile(path, dest)
						return dest
		raise OSError("it is not in FOLDER/dl")
	kit = plugin.revtools = revtools.Kit(os.path.join(base, "data", "reverse"), plugin.tools, lambda path, arguments, **options: psrun.native(path, arguments, **options), fetch)
	print(kit.infoText())
	facts, out = os.environ.get("VC_FACTS"), os.environ.get("VC_OUT") or os.path.join(base, "apart")
	for path in sys.argv[2:]:
		path, task = os.path.realpath(path), taskModule.Task("take it apart")
		kind, said = takeapart.kindOf(path)
		needs = [revtools.ILSPY] if kind == takeapart.DOTNET else [revtools.GHIDRA, revtools.JAVA]
		missing = kit.missing(needs)
		print(f"\n{path}: {kind}, {said}. Missing: {missing}")
		for ident in missing:
			started = time.monotonic()
			kit.get(ident, "live test")
			print(f"  {ident} unpacked in {time.monotonic() - started:.0f} s; whole: {kit.ours(ident)}")
		folder = os.path.join(out, takeapart.folderName(path))
		if facts:
			# What Ghidra found, kept so that a change to the pieces can be tried without Ghidra (tests/live_pieces.py).
			real = getattr(takeapart, "realFacts", takeapart.readFacts)
			takeapart.realFacts = real

			def kept(found, name=os.path.basename(path)):
				shutil.copyfile(found, os.path.join(facts, name + ".jsonl"))
				return real(found)
			takeapart.readFacts = kept
		shutil.rmtree(folder, ignore_errors=True)
		os.makedirs(folder)
		started = time.monotonic()
		found = taketools.pieces(plugin, task, path, kind, folder, lambda step: print("  " + step))
		with open(os.path.join(folder, "OVERVIEW.md"), "w", encoding="utf-8", newline="\n") as f:
			f.write(taketools.overviewOf(os.path.basename(path), kind, said, found))
		print(f"  {time.monotonic() - started:.0f} s; made with {found['made']}; {found['functions']} functions of its own, {found.get('others')} others, guessed {found.get('guessed')}")
		for one in found.get("own") or ():
			print(f"    {one.name} {one.instructions} uses {one.calls}")
		print("  left in the work folder:", os.listdir(os.path.join(base, "work")) if os.path.isdir(os.path.join(base, "work")) else [])


if __name__ == "__main__":
	main()
