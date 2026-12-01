# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Builds VisionClaw's native deep-query helpers (docs/skillschain.md, Part 10; Route A): the C++ in native/ is
copied to a clean folder, each helper is compiled there with the C++ build tools that are on this computer, what
each program imports is read with dumpbin and held against what a helper may import, and the programs go to
addon/native with their SHA-256 in MANIFEST.json (a copy is kept in native/MANIFEST.json, which is in git; the
programs are not).

  python tools/build_native.py              build, check, hash, write the manifest
  python tools/build_native.py --selftest   also run each program's own check, which looks at no window
  python tools/build_native.py --check      build nothing: say whether addon/native is what the manifest names

Nothing is installed and nothing is changed outside this repository and a temporary folder. Building does not run a
helper. --selftest runs the built programs: ask the owner first, the first time.
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import winreg

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import harness  # noqa: E402,F401
from visionClaw.claw import native  # noqa: E402

SOURCE = os.path.join(ROOT, "native")
OUT = os.path.join(ROOT, "addon", "native")
# What each helper looks at, in one plain sentence: said to the user in the question before it is run.
LOOKS = {
	"uia-tree": "it looks at one window through UI Automation and reports every element: its name, kind, class, automation "
		"id, whether the keyboard can reach it, its keys, which patterns it has and where it is",
	"msaa-tree": "it looks at one window through MSAA and reports every object: its name, role, states, default action, "
		"keyboard shortcut and where it is; a value only where it is a setting such as a slider's",
	"win-controls": "it looks at the child windows of one window and reports each: its class, number, styles, label, and "
		"whether the program draws it itself",
	"a11y-probe": "it asks one window which accessibility interfaces it answers, UI Automation, MSAA and IAccessible2, "
		"and counts what each reports near the top of the window",
	"compare-views": "it looks at one window three ways, through UI Automation, through MSAA and at its own child windows, "
		"and counts for each what it knows, so that it can be said which layer knows what",
}


def findToolchain():
	base = os.environ.get("ProgramFiles(x86)") or r"C:\Program Files (x86)"
	vswhere = os.path.join(base, native.VSWHERE)
	installation = ""
	if os.path.isfile(vswhere):
		done = subprocess.run([vswhere] + list(native.VSWHERE_ARGUMENTS), capture_output=True, text=True)
		installation = (done.stdout or "").strip().splitlines()[0] if (done.stdout or "").strip() else ""
	sdk = ""
	try:
		with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, native.SDK_KEY) as key:
			sdk = winreg.QueryValueEx(key, "InstallationFolder")[0]
	except OSError:
		pass
	return native.toolchain(installation, sdk)


def check():
	found = native.unlisted(OUT)
	manifest = native.readManifest(OUT)
	if manifest is None:
		print("addon/native has no sound MANIFEST.json." + ("" if os.path.isdir(OUT) else " The folder is not there: the helpers were not built."))
		return 1
	missing = [name for name, entry in manifest["helpers"].items() if not os.path.isfile(os.path.join(OUT, entry["file"]))]
	for name, why in found:
		print(f"NOT LISTED: {name}: {why}")
	for name in missing:
		print(f"MISSING: {name}.exe is named by the manifest and is not there.")
	if not found and not missing:
		print(f"addon/native holds the {len(manifest['helpers'])} helpers the manifest names, each with the SHA-256 it names.")
	return 1 if found or missing else 0


def main():
	if "--check" in sys.argv[1:]:
		return check()
	chain, why = findToolchain()
	if chain is None:
		print(why)
		return 1
	print(f"Building with {chain.said()}.")
	work = tempfile.mkdtemp(prefix="visionclaw-native-")
	try:
		clean = os.path.join(work, "native")
		shutil.copytree(SOURCE, clean, ignore=shutil.ignore_patterns("MANIFEST.json", "*.exe", "*.obj", "*.md"))
		built = os.path.join(work, "out")
		os.makedirs(built)
		helpers = {}
		for name in sorted(LOOKS):
			source = os.path.join(clean, name, "main.cpp")
			exe = os.path.join(built, name + ".exe")
			objects = os.path.join(work, "obj", name)
			os.makedirs(objects)
			done = subprocess.run([chain.cl] + native.compileArguments(chain, source, exe, objects), capture_output=True, text=True, cwd=clean)
			text = (done.stdout or "") + (done.stderr or "")
			if done.returncode != 0 or not os.path.isfile(exe):
				print(f"{name}: did not build.\n{text}")
				return 1
			warnings = [line for line in text.splitlines() if "warning" in line.lower()]
			for line in warnings:
				print(f"{name}: {line}")
			dumped = subprocess.run([chain.dumpbin, "/nologo", "/imports", exe], capture_output=True, text=True)
			imports = native.importsOf(dumped.stdout)
			problems = native.checkImports(imports)
			if problems:
				print(f"{name}: what it imports is not allowed:\n  " + "\n  ".join(problems))
				return 1
			helpers[name] = {
				"file": name + ".exe", "sha256": native.sha256(exe), "size": os.path.getsize(exe), "version": "1.0.0",
				"looks": LOOKS[name], "imports": imports}
			print(f"{name}: built, {os.path.getsize(exe)} bytes, imports from {', '.join(sorted(imports))}.")
		# The frame of a helper that is built on a user's computer must compile too: tried with the shortest body.
		frame = os.path.join(clean, "frame", "uia-filter.cpp")
		with open(frame, encoding="utf-8") as f:
			text = f.read()
		tried = os.path.join(clean, "frame", "tried.cpp")
		with open(tried, "w", encoding="utf-8", newline="\n") as f:
			f.write(native.frameSource(text, "tried", "it is the frame, tried", "\treturn true;"))
		os.makedirs(os.path.join(work, "obj", "frame"))
		done = subprocess.run(
			[chain.cl] + native.compileArguments(chain, tried, os.path.join(work, "tried.exe"), os.path.join(work, "obj", "frame")),
			capture_output=True, text=True, cwd=clean)
		if done.returncode != 0:
			print("The frame for helpers built on a user's computer did not build.\n" + (done.stdout or "") + (done.stderr or ""))
			return 1
		problems = native.checkImports(native.importsOf(subprocess.run(
			[chain.dumpbin, "/nologo", "/imports", os.path.join(work, "tried.exe")], capture_output=True, text=True).stdout))
		if problems:
			print("The frame imports what is not allowed:\n  " + "\n  ".join(problems))
			return 1
		print("The frame for helpers built on a user's computer builds, and imports only what a helper may.")
		manifest = {
			"version": 1, "built": datetime.date.today().isoformat(),
			"toolchain": f"MSVC {chain.version}, Windows SDK {chain.sdk}, x64, static C runtime (/MT), /O2",
			"source": "native/ of the VisionClaw repository, GNU General Public License version 2 or later",
			"helpers": helpers}
		problems = native.checkManifest(manifest)
		if problems:
			print("The manifest is not sound: " + " ".join(problems))
			return 1
		os.makedirs(OUT, exist_ok=True)
		for name in os.listdir(OUT):
			if name.lower().endswith(".exe") or name == native.MANIFEST:
				os.remove(os.path.join(OUT, name))
		for name, entry in helpers.items():
			shutil.copy2(os.path.join(built, entry["file"]), os.path.join(OUT, entry["file"]))
		# The source a helper is built from on a user's computer goes along as text: the shared headers and the frame.
		carried = os.path.join(OUT, native.SOURCE_FOLDER)
		shutil.rmtree(carried, ignore_errors=True)
		os.makedirs(os.path.join(carried, "common"))
		os.makedirs(os.path.join(carried, "frame"))
		for name in sorted(os.listdir(os.path.join(SOURCE, "common"))):
			shutil.copy2(os.path.join(SOURCE, "common", name), os.path.join(carried, "common", name))
		shutil.copy2(os.path.join(SOURCE, "frame", "uia-filter.cpp"), os.path.join(carried, "frame", "uia-filter.cpp"))
		text = json.dumps(manifest, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
		for path in (os.path.join(OUT, native.MANIFEST), os.path.join(SOURCE, native.MANIFEST)):
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(text)
		print(f"Wrote {len(helpers)} helpers and MANIFEST.json to addon/native, and a copy of the manifest to native/.")
		if "--selftest" in sys.argv[1:]:
			failed = 0
			for name, entry in helpers.items():
				done = subprocess.run([os.path.join(OUT, entry["file"]), "--selftest"], capture_output=True, timeout=30)
				line = done.stdout.decode("utf-8", "replace").strip()
				print(f"{name} --selftest: exit {done.returncode}: {line}")
				failed += done.returncode != 0
			return 1 if failed else 0
		return 0
	finally:
		shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	sys.exit(main())
