# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Builds small programs with the real compilers of this computer, as VisionClaw does after each coding task, and runs each: Python with
PyInstaller, C and C++, C# with both compilers of Windows, Rust. Then an installer around one of them, whose places are changed to a
folder of this script's own, installed and removed again. Nothing is downloaded or installed, and everything is in one folder that is
deleted at the end. Not part of run_all.py.

	python -u tests/live_build.py [python] [c] [cpp] [csharp] [csharp-old] [rust] [setup]"""
import ctypes
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import types

import harness  # noqa: F401
from visionClaw import builder, languagetools, psrun
from visionClaw.claw import accessible, building, languages

HOME = tempfile.mkdtemp(prefix="vc-build-live-")
_FORMS = {"Program.cs": "using System;\nusing System.Windows.Forms;\nclass P { [STAThread] static void Main(string[] given) { Form f = new Form(); if (given.Length > 0) Application.Run(f); System.IO.File.WriteAllText(\"said.txt\", \"Hello from a form, \" + Speech.InFront); } }\n",
	"Speech.cs": accessible.speechFile(languages.CSHARP)[1]}
PROGRAMS = {
	"python": (languages.PYTHON, "", {"main.py": "import sys\nprint('Hello from', 'Python', *sys.argv[1:])\n", "helper.py": "x = 1\n",
		# Names of Python's own modules, as people give them: what builds the program must not take them for its own.
		"random.py": "raise SystemExit('the wrong random')\n", "calendar.py": "raise SystemExit('the wrong calendar')\n"}),
	# Programs with a window of their own, which open none here: they say into a file that VisionClaw's part for speech came along and knows the voices.
	"python-window": (languages.PYTHON, "", {"main.py": "import wx\nimport speech\nwith open('said.txt', 'w') as f:\n\tf.write(f'Hello from wx {wx.VERSION[0]}, voices {len(speech._known()) > 0}, {speech.PROGRAM}')\n",
		"speech.py": accessible.speechFile(languages.PYTHON, True)[1]}),
	"csharp-window": (languages.CSHARP, "", dict(_FORMS)), "csharp-window-old": (languages.CSHARP, "xp", dict(_FORMS)),
	"c": (languages.C, "7", {"main.c": "#include <stdio.h>\nint main(void) { printf(\"Hello from C\\n\"); return 0; }\n"}),
	"cpp": (languages.CPP, "", {"src/main.cpp": "#include <iostream>\nint main() { std::cout << \"Hello from C++\" << std::endl; }\n"}),
	"csharp": (languages.CSHARP, "", {"Program.cs": "using System;\nclass P { static void Main() { Console.WriteLine(\"Hello from C#\"); } }\n"}),
	"csharp-old": (languages.CSHARP, "xp", {"Program.cs": "using System;\nclass P { static void Main() { Console.WriteLine(\"Hello from old C#\"); } }\n"}),
	"rust": (languages.RUST, "", {"Cargo.toml": "[package]\nname = \"hello\"\nversion = \"0.1.0\"\nedition = \"2021\"\n", "src/main.rs": "fn main() { println!(\"Hello from Rust\"); }\n"}),
}


def compiler():
	"""As languagetools.compiler does, without NVDA."""
	import winreg
	from visionClaw.claw import native
	done = subprocess.run([os.path.join(os.environ["ProgramFiles(x86)"], native.VSWHERE), *native.VSWHERE_ARGUMENTS], capture_output=True, text=True)
	with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, native.SDK_KEY) as key:
		found, why = native.toolchain((done.stdout.strip().splitlines() or [""])[0], winreg.QueryValueEx(key, "InstallationFolder")[0])
	print("C++ tools:", found.version if found else why)
	return (os.path.dirname(found.cl), {"INCLUDE": ";".join(found.include), "LIB": ";".join(found.lib)}) if found else None


def called(path):
	"""What a program tells Windows of itself: its description, its product and its version."""
	version = ctypes.WinDLL("version")
	size = version.GetFileVersionInfoSizeW(path, None)
	data = ctypes.create_string_buffer(size or 1)
	found = []
	for key in ("FileDescription", "ProductName", "FileVersion"):
		text, length = ctypes.c_wchar_p(), ctypes.c_uint()
		there = size and version.GetFileVersionInfoW(path, 0, size, data) and version.VerQueryValueW(data, "\\StringFileInfo\\000004b0\\" + key, ctypes.byref(text), ctypes.byref(length))
		found.append(text.value if there else "")
	return tuple(found)


def header(path):
	"""(32 or 64 bit, the Windows its header asks for)."""
	with open(path, "rb") as f:
		data = f.read(4096)
	at = struct.unpack_from("<I", data, 60)[0]
	return struct.unpack_from("<H", data, at + 4)[0], ".".join(map(str, struct.unpack_from("<HH", data, at + 24 + 48)))


def agree(question):
	raise SystemExit("It would ask now, and this script never installs anything: " + question)


tongues = languagetools.Languages(types.SimpleNamespace(dataDir=HOME))
found = []
tongues.compiler = lambda: found[0] if found else found.append(compiler()) or found[0]
built = builder.Builder(tongues, agree, lambda: os.path.join(HOME, "work"))
wanted = sys.argv[1:] or [*PROGRAMS, "setup"]
bad, last = 0, None
try:
	for which in [name for name in PROGRAMS if name in wanted]:
		ident, target, files = PROGRAMS[which]
		folder = os.path.join(HOME, which + " project")
		for name, text in files.items():
			path = os.path.join(folder, name)
			os.makedirs(os.path.dirname(path), exist_ok=True)
			with open(path, "w", encoding="utf-8") as f:
				f.write(text)
		started = time.monotonic()
		path, whole, why, own = built.build(ident, "Hello " + which, folder, target=target, say=lambda text: None)
		took = time.monotonic() - started
		if not path:
			bad += 1
			print(f"{which}: NOT BUILT in {took:.1f} s: {why[-600:]}")
			continue
		said = subprocess.run([path], capture_output=True, text=True, timeout=60, cwd=os.path.dirname(path)).stdout.strip()
		beside = os.path.join(os.path.dirname(path), "said.txt")
		if "window" in which:
			until = time.monotonic() + 20
			while not os.path.isfile(beside) and time.monotonic() < until:
				time.sleep(0.2)
			with open(beside, encoding="utf-8") as f:
				said = f.read()
			bad += "voices False" in said
		bad += not said.startswith("Hello from") or building.wrapped(path) != ("window" not in which)
		tools = built.tools(ident, target)[0].get("target", "")
		print(f"{which}: {took:.1f} s, says {said!r}, {building.size(path)}, header {header(path)}, left in dist: {sorted(os.listdir(os.path.dirname(path)))}, as new as its source: "
			f"{building.finished(folder, 'Hello ' + which, ident) == path}\n  {building.runsOn(ident, target, tools, os.path.isfile(path + '.config'))}")
		if building.wrapped(path):
			print("  Windows calls it", called(path))
			bad += called(path)[:2] != ("Hello " + which, "Hello " + which)
		last = (which, folder, path, target)
	if os.path.isdir(os.path.join(HOME, "work")) and os.listdir(os.path.join(HOME, "work")):
		bad += 1
		print("LEFT in the work folder:", os.listdir(os.path.join(HOME, "work")))
	if "setup" in wanted and last:
		which, folder, path, target = last
		place = os.path.join(HOME, "installed here")
		os.makedirs(place)
		real = building.setupSource

		def moved(name, start, version, window=True):
			"""The installer with every place of the computer's changed to one in this script's folder, and nothing it would ask Windows for."""
			text = real(name, start, version, window)
			for getter, there in (("string Folder", building.csharpText(place + "\\App")), ("string Menu", building.csharpText(place)), ("string Data", building.csharpText(place + "\\Data")),
					("RegistryKey Hive", "Registry.CurrentUser"), ("bool Allowed", "true")):
				text, count = re.subn(r"static " + getter + r" \{ get \{.*\} \}\n", lambda _m: f"static {getter} {{ get {{ return {there}; }} }}\n", text)
				assert count == 1, getter
			assert "LocalApplicationData), \"Programs\"), Name), Remover)" in text
			return text.replace(r"CurrentVersion\Uninstall", r"CurrentVersion\VisionClawTest").replace("SpecialFolder.LocalApplicationData), \"Programs\"), Name)", "SpecialFolder.LocalApplicationData), \"no such folder\"), Name)")
		building.setupSource = moved
		for old in ("", "7"):
			setup, why = built.installer("Hello " + which, folder, path, target=old)
			assert setup, why
			print("  Windows calls the installer", called(setup))
			bad += called(setup)[:2] != ("Install Hello " + which, "Hello " + which)
			first = subprocess.run([setup, "/quiet"], timeout=60).returncode
			there = sorted(os.path.relpath(os.path.join(at, name), place) for at, _f, names in os.walk(place) for name in names)
			said = subprocess.run([os.path.join(place, "App", os.path.basename(path))], capture_output=True, text=True).stdout.strip()
			with open(os.path.join(place, "App", "scores.txt"), "w") as f:
				f.write("the user's own")
			again = subprocess.run([setup, "/quiet"], timeout=60).returncode
			gone = subprocess.run([os.path.join(place, "App", "uninstall.exe"), "/uninstall", "/quiet"], timeout=60).returncode
			time.sleep(5)
			left = sorted(os.path.relpath(os.path.join(at, name), place) for at, _f, names in os.walk(place) for name in names)
			key = subprocess.run(["reg", "query", r"HKCU\Software\Microsoft\Windows\CurrentVersion\VisionClawTest", "/s"], capture_output=True, text=True).stdout.strip()
			print(f"setup{' for Windows 7' if old else ''}: {building.size(setup)}, header {header(setup)}, ends {first}, {again}, {gone}; there: {there}; the program says {said!r}; after removing: {left}; registry left: {key!r}")
			bad += not (first == again == gone == 0 and said.startswith("Hello") and left == ["App\\scores.txt"])
			shutil.rmtree(os.path.join(place, "App"), ignore_errors=True)
		# What is installed for this person only, with the same places.
		only = [subprocess.run([*command, "/quiet", "/me"], timeout=60).returncode for command in ([setup], [os.path.join(place, "App", "uninstall.exe"), "/uninstall"])]
		time.sleep(3)
		print("for one person only:", only, "left:", os.listdir(place))
		bad += only != [0, 0] or os.listdir(place) != []
		subprocess.run(["reg", "delete", r"HKCU\Software\Microsoft\Windows\CurrentVersion\VisionClawTest", "/f"], capture_output=True)
finally:
	shutil.rmtree(HOME, ignore_errors=True)
print("ALL AS WANTED" if not bad else f"{bad} NOT AS WANTED")
