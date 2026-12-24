# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which language a program is wanted in, what builds it, what is offered where it is missing, compiling, and finished programs of any
language found. Plain Python with stand-ins: nothing is downloaded, installed or built, and no Android app or real compiler is tried."""
import os
import struct
import tempfile

import harness  # noqa: F401
from visionClaw.claw import goose, gooserun, languages as L

WORDS = (
	("write a dice game in rust", L.RUST), ("make a tip calculator in c", L.C), ("in c# please", L.CSHARP), ("port my c++ game to python", L.PYTHON), ("make me an android app that counts steps", L.ANDROID),
	("an app for my iphone", L.IOS), ("write a go program", L.GO), ("go to the shop", ""), ("make a java program", L.JAVA), ("a javascript game", L.NODE), ("translate my C program into Rust", L.RUST), ("code it in kotlin", L.KOTLIN),
	("write me a program that rolls dice", ""), ("a small web page", L.WEB), ("write a ruby script", L.OTHER), ("i want to go", ""), ("play it in c major", ""), ("a windows forms app", L.CSHARP))


def words():
	for text, wanted in WORDS:
		assert L.named(text)[0] == wanted, (text, L.named(text))
	assert L.named("write a ruby script")[1] == "Ruby"


def packages():
	"""The owner's yes of 2026-12-22 is for these seven through winget and Google's two, at these versions."""
	assert {package["source"]: package["version"] for package in L.PACKAGES.values()} == {
		"OpenJS.NodeJS.LTS": "26.15.1", "Microsoft.OpenJDK.21": "21.0.13.103", "GoLang.Go": "1.27.5", "Microsoft.DotNet.SDK.10": "10.0.405", "Rustlang.Rustup": "1.29.3",
		"MartinStorsjo.LLVM-MinGW.UCRT": "23.1.8-20261215", "Google.PlatformTools": "37.0.4"}
	hosts = {package["url"].split("/")[2] for package in L.PACKAGES.values()}
	assert hosts == {"nodejs.org", "aka.ms", "go.dev", "download.microsoft.com", "static.rust-lang.org", "github.com", "dl.google.com"}, hosts
	assert L.ANDROID_HOST == "dl.google.com" and [part["id"] for part in L.ANDROID_PARTS] == ["platform", "build-tools"]
	for package in L.PACKAGES.values():
		assert len(package["sha256"]) == 64
		asked = L.packageQuestion(package)
		assert package["name"] in asked and package["licence"] in asked and "MB" in asked and "To remove it later" in asked
	assert L.licenceText('<license id="android-sdk-license" type="text">Terms &amp; more</license>') == "Terms & more"


def kits():
	everything = lambda program: rf"C:\tools\{program}\{program}.exe"
	nothing = lambda program: None
	for ident in (L.PYTHON, L.NODE, L.JAVA, L.GO, L.RUST, L.CSHARP, L.C, L.CPP):
		kit = L.kit(ident, L.NAMES[ident], everything, sdks=lambda: True)
		# Python imports what a program really needs, and VisionClaw gets it after a question (claw/libraries.py); every other language works with what is here.
		assert kit and kit.says and ("never install anything yourself" in kit.says if ident == L.PYTHON else "offline" in kit.says) and L.kit(ident, L.NAMES[ident], nothing) is None, ident
	assert L.kit(L.CSHARP, "C#", everything, sdks=lambda: False) is None  # only the part that runs programs is here
	kit = L.kit(L.CPP, "C++", nothing, compiler=lambda: (r"C:\vc", {"INCLUDE": "a", "LIB": "b"}))
	assert "cl " in kit.says and kit.env["LIB"] == "b" and kit.path == (r"C:\vc",)
	android = L.kit(L.ANDROID, L.NAMES[L.ANDROID], everything, android=lambda: (r"C:\a\android.jar", r"C:\a\tools"))
	assert "TalkBack" in android.says and {"AndroidManifest.xml", "build.cmd", "res/values/strings.xml", "src/app/mine/MainActivity.java"} == set(android.files)
	assert all(name in android.files["build.cmd"] for name in ("aapt2.exe", "javac.exe", "d8.jar", "zipalign.exe", "apksigner.jar", r"C:\a\android.jar"))
	assert "version 5" in L.windowsCsharp(everything).says
	asked, choices = L.missing(L.RUST, "Rust")
	assert choices == [L.GET, L.IN_PYTHON, L.ANYWAY, L.STOP] and "Rust" in asked
	assert L.missing(L.CSHARP, "C#", older=True)[1][1] == L.OLDER and L.GET not in L.missing(L.OTHER, "Ruby")[1] and L.AS_PAGE in L.missing(L.IOS, "x")[1]
	said = L.overview([("Python", "Python"), ("Go", "")])
	assert "Python" in said and "For Go something is missing" in said, said


def compiling():
	goose.setState(True, goose.ASK_ME, ["Garden", "Dice"])
	for text, project, last in (
			("compile my Garden program", "Garden", False), ("make this an exe", "", True), ("turn my dice game into an exe", "dice", False), ("compile it", "", True), ("make an exe of my garden program please", "garden", False),
			("rebuild the project", "", True), ("package my garden program as a standalone program so my sister can use it", "garden", False), ("i want an exe of this", "", True)):
		got = goose.wish(text)
		assert got and got.get("compile") and got["project"].lower() == project.lower() and bool(got.get("last")) == last, (text, got)
	assert goose.wish(r"compile C:\code\hello.c")["path"] == r"C:\code\hello.c" and goose.wish("compile hello.rs")["file"] == "hello.rs"
	for text in ("compile a list of my add-ons", "compile a summary of this page", "make it louder", "build it", "turn this into a table", "make this window bigger", "turn it off"):
		assert not (goose.wish(text) or {}).get("compile"), text
	goose.setState(False)
	for ident, name in L.NAMES.items():
		assert "finished" in L.compileTask(ident, name)
	assert L.ofFiles(["a.rs", "b.rs", "c.py"]) == [L.RUST, "Rust"] and L.ofFiles(["index.html"]) is None


def phones():
	"""An app for iPhone is written here and built on a Mac: offered, and said (the owner, 2026-12-23)."""
	question, choices = L.missing(L.IOS, L.NAMES[L.IOS], python=True)[:2]
	assert "only a Mac" in question and choices[0] == L.IN_SWIFT and choices[-1] == L.STOP, (question, choices)
	assert "VoiceOver" in L.onMac("x") and "README.md" in L.onMac("x") and "Xcode" in L.IPHONE_SAYS


def exe(path, windowed):
	head = bytearray(400)
	head[60:64] = struct.pack("<I", 128)
	head[128:132] = b"PE\0\0"
	head[128 + 24 + 68:128 + 24 + 70] = struct.pack("<H", 2 if windowed else 3)
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "wb") as f:
		f.write(head)


def write(path, text):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as f:
		f.write(text)


def programs():
	with tempfile.TemporaryDirectory() as folder:
		write(os.path.join(folder, "src", "main.rs"), "fn main(){ let mut s=String::new(); std::io::stdin().read_line(&mut s); }")
		exe(os.path.join(folder, "target", "debug", "garden.exe"), False)
		exe(os.path.join(folder, "target", "debug", "deps", "garden-1.exe"), False)
		found = gooserun.find(folder, project="Garden")
		assert [(item.name, item.kind) for item in found] == [("target/debug/garden.exe", gooserun.TYPED)], found
		assert gooserun.kept([found[0].path], ["-x"], "py.exe") == ["py.exe", "-c", gooserun.HOLDER, found[0].path, "-x"]
		before = gooserun.mark(folder)
		exe(os.path.join(folder, "target", "release", "garden.exe"), True)
		os.utime(os.path.join(folder, "target", "release", "garden.exe"), (4e9, 4e9))
		assert gooserun.find(folder)[0].kind == gooserun.WINDOW and gooserun.mark(folder) != before
	with tempfile.TemporaryDirectory() as folder:
		write(os.path.join(folder, "src", "app", "Dice.java"), "package app;\npublic class Dice { public static void main(String[] a){} }")
		assert not gooserun.find(folder)
		write(os.path.join(folder, "build", "app", "Dice.class"), "x")
		assert [(item.main, item.kind) for item in gooserun.find(folder)] == [("app.Dice", gooserun.SAYS)]


def addons():
	task = L.addonTask("addon.py", "beep on every link", "Rules:\n- x", key="NVDA+shift+f9")
	assert "beep on every link" in task and "NVDA+shift+f9" in task and "do not try to run" in task
	assert "a; b" not in L.addonAgain("addon.py", ["a", "b"]) and "a b" in L.addonAgain("addon.py", ["a", "b"])


for part in (words, packages, kits, phones, compiling, programs, addons):
	part()
	print("ok", part.__name__)
for words, other, less in (
		("write a dice game in Go", "write a dice game in Python", "write a dice game"), ("make a Go program that counts", "make a Python program that counts", "make a program that counts"),
		("write a C# window with a button", "write a Python window with a button", "write a window with a button"), ("build a timer in plain C", "build a timer in Python", "build a timer"),
		("a game written in Java with cards", "a game written in Python with cards", "a game written with cards"), ("write a dice game", "write a dice game", "write a dice game"), ("go to the shop", "go to the shop", "go to the shop")):
	assert L.instead(words, "Python") == other and L.without(words) == less, (words, L.instead(words, "Python"), L.without(words))
print("OK")
