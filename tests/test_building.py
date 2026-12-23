# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A coding project turned into the finished thing, as plain logic: what the words ask of an older Windows and an installer, the commands
for each language, where the finished file is and when it is out of date, how far back it runs, what goes back to Goose. Nothing is
compiled here: tests/live_build.py runs the real compilers of a computer."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import harness  # noqa: F401
from visionClaw.claw import building as B
from visionClaw.claw import goose, gooserun
from visionClaw.claw import pyorder
from visionClaw.claw import languages as L

HOME = tempfile.mkdtemp(prefix="vc-building-")
for words, wanted in (
		("write a dice game that runs on windows 10, 8, 7, vista, and xp", "xp"), ("a calculator for Windows 7", "7"), ("make it compatible with Windows 8.1 and 10", "8.1"), ("it must work on Vista", "vista"),
		("a timer for older versions of Windows", "7"), ("a notes program for old computers", "7"), ("a game for windows 10 and 11", "10"), ("write it so that it also runs on win7", "7"), ("backwards compatible, please", "7"),
		("write a dice game", ""), ("a program that lists open windows", ""), ("make a program that shows 7 windows", ""), ("a tool that says which Windows I have", ""), ("a quiz about Windows history", ""),
		("it does not have to run on Windows 7", ""), ("a game for Windows 11", "")):
	assert B.windowsWanted(words) == wanted, (words, B.windowsWanted(words))
for words, wanted in (
		("write a dice game with an installer", True), ("make an installer for my Garden program", True), ("and give me a setup program too", True), ("turn it into an installer", True), ("compile it and make a setup.exe", True),
		("write a dice game", False), ("write a program that sets up my printer", False), ("write a dice game without an installer", False), ("a tool that explains installers", False)):
	assert B.installerWanted(words) is wanted, words
for words, wanted in (
		("write a command line tool that counts words", True), ("a script for the terminal", True), ("a program without a window", True), ("a game with a window", False), ("give my Garden program a window", False),
		("write a dice game", None), ("a program that closes a window", None), ("a tool that lists open windows", None)):
	assert B.consoleWanted(words) is wanted, words
for words, wanted in (
		("write a program for linux that works with orca", "only"), ("a notes app for Ubuntu", "only"), ("write a linux command line tool", "only"), ("a gtk 4 program with speech-dispatcher", "only"), ("make it run on Windows and Linux", "too"),
		("a program that works with NVDA and Orca on Linux", "too"), ("write a dice game", ""), ("a program that explains linux commands", ""), ("bring my program from Linux to Windows", ""), ("a quiz about an orca", "")):
	assert B.linuxWanted(words) == wanted, (words, B.linuxWanted(words))
assert B.leftAlone("add a tune, don't compile it") and B.leftAlone("without building it") and not B.leftAlone("build a birdhouse game")


def project(name, **files):
	folder = os.path.join(HOME, name)
	for file, text in files.items():
		path = os.path.join(folder, *file.replace("__", ".").split("/"))
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "w", encoding="utf-8") as f:
			f.write(text)
	return folder


look = lambda program: rf"C:\tools\{program}.exe"  # noqa: E731
work = os.path.join(HOME, "work")


def plan(ident, folder, tools=None, target="", program=None):
	return B.plan(ident, "My: Game", folder, work, look, tools or {}, target, program)


# C and C++: everything goes into the program, the header asks for no newer Windows than the tools reach.
folder = project("c", main__c="int main(void) { return 0; }", **{"src/more__c": "int x;", "tests/test__c": "int y;"})
made = plan(L.C, folder, {"cl": r"C:\vc\cl.exe", "target": "14.44.35207"}, "7")
args = made.steps[0].args
assert made.out == os.path.join(folder, "dist", "My Game.exe") and "/MT" in args and "/SUBSYSTEM:CONSOLE,6.01" in args and "/D_WIN32_WINNT=0x0601" in args and not any("test.c" in arg for arg in args), args
assert "/SUBSYSTEM:WINDOWS" in plan(L.CPP, project("w", main__cpp="int WINAPI wWinMain(HINSTANCE h) {}"), {"cl": "cl", "target": "14.50.1"}).steps[0].args
assert "-static" in plan(L.CPP, project("g", main__cpp="int main() {}"), {"clang++": "clang++"}).steps[0].args and plan(L.C, folder, {}) is None
assert plan(L.C, project("cm", main__c="int main(void) {}", CMakeLists__txt="x"), {"cl": "cl"}) is None, "a project with a build of its own is Goose's"
# C#: the compiler of Windows, and the older one with the small file beside the program where an older Windows is asked for.
folder = project("cs", Game__cs="class G { static void Main() { Application.Run(new Form()); } }")
tools = {"csc": r"C:\v4\csc.exe", "oldcsc": r"C:\v3.5\csc.exe"}
made = plan(L.CSHARP, folder, tools)
assert made.steps[0].program == tools["csc"] and "/target:winexe" in made.steps[0].args and not made.beside
made = plan(L.CSHARP, folder, tools, "xp")
assert made.steps[0].program == tools["oldcsc"] and list(made.beside) == [made.out + ".config"] and "v4.0" in made.beside[made.out + ".config"]
# Python: one file, with or without a console; what PyInstaller leaves goes into the work folder.
folder = project("py", main__py="import helper\nprint(helper.x)\n", helper__py="x = 1\n")
program = B.main(folder)
made = plan(L.PYTHON, folder, program=program)
args = made.steps[0].args
assert program.path.endswith("main.py") and made.needs == "PyInstaller" and args[:2] == ["-m", "PyInstaller"] and "--console" in args and args[args.index("--specpath") + 1] == work and args[-1] == program.path
assert made.steps[0].at == work, "run in the project's folder, a file there called random.py would be taken for Python's own"
assert plan(L.PYTHON, folder) is None and B.main(project("pair", one__py="print(1)", two__py="print(2)")) is None
# Python reads its files first, and says where one is not valid; nothing of the program runs.
steps = B.checkSteps(L.PYTHON, folder, lambda name: sys.executable)
assert len(steps) == 1 and {os.path.basename(arg) for arg in steps[0].args[2:]} == {"main.py", "helper.py"} and B.checkSteps(L.C, folder, look) == []
broken = project("broken", main__py="print('it ran')\nx = = 1\n")
for where, code in ((folder, 0), (broken, 1)):
	step = B.checkSteps(L.PYTHON, where, lambda name: sys.executable)[0]
	done = subprocess.run([step.program, *step.args], capture_output=True, text=True, timeout=60)
	assert done.returncode == code and "it ran" not in done.stdout and (not code or "main.py, line 2: invalid syntax" in done.stderr), done
	assert not code or "line 2: invalid syntax" in B.failed("Python", done.stderr)
# Node.js, by its own way of making one program.
folder = project("js", main__js="console.log(1)")
made = plan(L.NODE, folder, program=B.main(folder))
assert made.steps[0].args == ["--build-sea", os.path.join(work, "sea-config.json")] and json.loads(list(made.writes.values())[0])["output"] == made.out
# Rust, Go, Java, Android.
assert plan(L.RUST, project("rs", Cargo__toml="[package]")).out.endswith(os.path.join("release", "*.exe")) and plan(L.GO, project("go", go__mod="module x")).steps[0].args[-1] == "."
# A build that would run a program or a command of the project's own is never VisionClaw's, and nothing is downloaded.
assert "--offline" in plan(L.RUST, project("rs2", Cargo__toml='[package]\nname = "x"\n[[bin]]\nname = "x"\npath = "src/main.rs"\n')).steps[0].args
for name, files in (("a", {"build__rs": "fn main() {}"}), ("b", {"Cargo__toml": '[package]\nbuild = "make.rs"'}), ("c", {".cargo/config__toml": "x"}), ("d", {"Cargo__toml": '[dependencies]\nx = { path = "x" }'})):
	assert plan(L.RUST, project("rust-" + name, **dict({"Cargo__toml": "[package]"}, **files))) is None, name
made = plan(L.CSHARP, project("net", net__csproj="<Project><PropertyGroup/></Project>", P__cs="class P {}"))
assert made.steps[0].args[0] == "build" and made.steps[0].args[made.steps[0].args.index("--source") + 1] == work
for text in ('<Project><Target Name="x"><Exec Command="calc"/></Target></Project>', "<Project><PropertyGroup><PostBuildEvent>calc</PostBuildEvent></PropertyGroup></Project>", '<Project><Import Project="x"/></Project>'):
	assert plan(L.CSHARP, project("net", net__csproj=text)) is None, text
made = plan(L.JAVA, project("java", **{"src/app/Game__java": "package app;\npublic class Game { public static void main(String[] a) {} }"}))
assert [os.path.basename(step.program) for step in made.steps] == ["javac.exe", "jar.exe", "jpackage.exe"] and "app.Game" in made.steps[2].args and "--win-console" in made.steps[2].args and made.folder.endswith(os.path.join("dist", "My Game"))
assert "-proc:none" in made.steps[0].args and any("AccessBridge" in arg for arg in made.steps[2].args), "a Java program brings the bridge to screen readers"
assert plan(L.ANDROID, project("apk", build__cmd="x")).out.endswith(os.path.join("build", "app.apk")) and plan(L.WEB, folder) is None

# A window that uses a button before it is made: valid Python that stops as soon as it is started, as the real Qwen3 14B wrote it on 2026-12-23 (claw/pyorder.py).
TIMER = '''import wx

class Timer(wx.Frame):
	def __init__(self, *args):
		super().__init__(*args)
		self.InitUI()
		self.count = 10
		self.text = wx.TextCtrl(self)
		self.go = wx.Button(self, label="Go")
		self.go.Bind(wx.EVT_BUTTON, self.OnGo)

	def InitUI(self):
		box = wx.BoxSizer(wx.VERTICAL)
		box.Add(self.text)
		self.Fill(box)
		self.SetSizer(box)

	def Fill(self, box):
		box.Add(self.go)

	def OnGo(self, event):
		self.done = self.count
'''
said = pyorder.stops(TIMER)
assert "In line 6, the class Timer calls self.InitUI() before self.go and self.text are made" in said and "make them first" in said, said
better = pyorder.ordered(TIMER)
assert better.index("self.InitUI()") > better.index("self.go = ") and better.index("self.InitUI()") < better.index("self.go.Bind") and sorted(better.split("\n")) == sorted(TIMER.split("\n")) and not pyorder.stops(better), better
assert "main.py: error: In line 6" in B.stops(project("stops", main__py=TIMER)) and B.stops(project("goes", main__py=better)) == ""
assert "In line 6" in B.failed("Python", B.stops(os.path.join(HOME, "stops")))
for right in (
		TIMER.replace("		self.InitUI()\n", "").replace("		self.go.Bind", "		self.InitUI()\n		self.go.Bind"),  # in the right order
		TIMER.replace("wx.Frame)", "Base)"),  # what another class makes is not known
		TIMER.replace("box.Add(self.text)\n		self.Fill(box)", "wx.CallAfter(self.Fill, box)"),  # named only, runs later
		TIMER.replace("box.Add(self.text)\n		self.Fill(box)", "if self.IsShown():\n			box.Add(self.text)"),  # perhaps never
		TIMER.replace("class Timer(wx.Frame):\n", "class Timer(wx.Frame):\n	text = go = None\n"), TIMER.replace("		super()", "		self.text = self.go = None\n		super()"),
		"def broken(:\n", "print(1)\n"):
	assert pyorder.stops(right) == "" and pyorder.ordered(right) is None, right
# What is made in between with something the call makes: it is told, and never moved.
needs = TIMER.replace("wx.TextCtrl(self)", "wx.TextCtrl(self.panel)").replace("		box = wx", "		self.panel = wx.Panel(self)\n		box = wx")
assert pyorder.stops(needs) and pyorder.ordered(needs) is None

# Controls on another window than the sizer they are put into: wxPython stops at that; the same timer, a second time.
MIXED = '''import wx

class Timer(wx.Frame):
	def __init__(self):
		super().__init__(None)
		panel = wx.Panel(self)
		rows, buttons = 1, 2
		box = wx.BoxSizer(wx.VERTICAL)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.label = wx.StaticText(panel, label="\u00e9 Text:")
		box.Add(self.label)
		self.text = wx.TextCtrl(self)
		box.Add(self.text, 1)
		go = wx.Button(panel, label="Go")
		row.Add(go)
		box.Add(row)
		self.SetSizer(box)
'''
better = pyorder.parented(MIXED)
assert better == MIXED.replace("wx.StaticText(panel", "wx.StaticText(self").replace("wx.Button(panel", "wx.Button(self"), better
# All of them on the panel, and the sizer given to the window: it is given to the panel.
assert pyorder.parented(MIXED.replace("wx.TextCtrl(self)", "wx.TextCtrl(panel)")) == MIXED.replace("wx.TextCtrl(self)", "wx.TextCtrl(panel)").replace("self.SetSizer", "panel.SetSizer")
assert pyorder.parented(MIXED.replace("self.SetSizer", "panel.SetSizer")) == MIXED.replace("self.SetSizer", "panel.SetSizer").replace("wx.TextCtrl(self)", "wx.TextCtrl(panel)")
for right in (better, MIXED.replace("wx.TextCtrl(self)", "wx.TextCtrl(panel)").replace("self.SetSizer", "panel.SetSizer"), MIXED.replace("wx.BoxSizer(wx.VERTICAL)", "wx.StaticBoxSizer(wx.VERTICAL, self)"), MIXED.replace("self.SetSizer(box)", "return box"), "x = (\n", "print(1)\n"):
	assert pyorder.parented(right) is None, right
assert goose.mend(project("mixed", main__py=TIMER.replace("wx.TextCtrl(self)", "wx.TextCtrl(self)\n		self.panel = 1") + MIXED.replace("class Timer", "class Other").replace("import wx\n", "")), {"path": "main.py"})

# A timer whose event is bound on itself, though it was made with an owner: it starts without an error and never counts. The file is the one the real Qwen3 14B wrote inside NVDA on 2026-12-23.
with open(os.path.join(harness.ROOT, "tests", "goosetimer.txt"), encoding="utf-8") as f:
	COUNTS = f.read()
better = pyorder.timed(COUNTS)
assert better == COUNTS.replace("self.timer.Bind(wx.EVT_TIMER, self.on_timer)", "self.Bind(wx.EVT_TIMER, self.on_timer, source=self.timer)") and pyorder.timed(better) is None, better
SMALL = "import wx\nclass A(wx.Frame):\n\tdef __init__(self):\n\t\tself.p = wx.Panel(self)\n\t\tself.t = wx.Timer(%s)\n\t\t%s\n\t\tself.t.Start(5)\n\tdef go(self, event):\n\t\tpass\n"
for owner, bound, wanted in (
		("self", "self.p.Bind(wx.EVT_TIMER, self.go, self.t)", "self.Bind(wx.EVT_TIMER, self.go, self.t)"),  # it goes no further than its owner
		("self.p", "self.Bind(wx.EVT_TIMER, self.go)", "self.p.Bind(wx.EVT_TIMER, self.go)"), ("owner=self", "self.t.Bind(wx.EVT_TIMER, handler=self.go)", "self.Bind(wx.EVT_TIMER, handler=self.go, source=self.t)")):
	assert pyorder.timed(SMALL % (owner, bound)) == SMALL % (owner, wanted), (owner, bound, pyorder.timed(SMALL % (owner, bound)))
assert pyorder.timed(SMALL % ("", "self.Bind(wx.EVT_TIMER, self.go, self.t)")) == SMALL % ("self", "self.Bind(wx.EVT_TIMER, self.go, self.t)"), "one without an owner sends its event to itself"
for owner, bound in (
		("self", "self.Bind(wx.EVT_TIMER, self.go, self.t)"), ("self", "self.Bind(wx.EVT_TIMER, self.go)"), ("", "self.t.Bind(wx.EVT_TIMER, self.go)"), ("self.p", "self.p.Bind(wx.EVT_TIMER, self.go)"),
		("self", "self.Bind(wx.EVT_TIMER, self.go, id=self.t.GetId())"), ("window(self)", "self.t.Bind(wx.EVT_TIMER, self.go)"), ("self", "self.t.SetOwner(self.t); self.t.Bind(wx.EVT_TIMER, self.go)"),
		("self", "self.q = self; self.q.Bind(wx.EVT_TIMER, self.go, self.t)"), ("self", "wx.EVT_TIMER(self, -1, self.go)")):
	assert pyorder.timed(SMALL % (owner, bound)) is None and not pyorder.idle(SMALL % (owner, bound)), (owner, bound, pyorder.timed(SMALL % (owner, bound)))
assert "In line 7, self.t is started and nothing happens" in pyorder.idle(SMALL % ("self", "pass")) and "main.py: error: In line 7" in B.stops(project("idle", main__py=SMALL % ("self", "pass")))
assert not pyorder.idle((SMALL % ("self", "pass")).replace("self.t.Start(5)", "pass")) and pyorder.timed("x = (") is None and not pyorder.idle("x = (wx.Timer")
assert goose.mend(project("counts", main__py=COUNTS), {"path": "main.py"})

# A program that only works with something typed after its name on a command line: whoever opens it by its name gets nothing.
BY_WORD = "import sys\n\ndef main():\n\ttry:\n\t\tif len(sys.argv) < 2:\n\t\t\tprint('Please provide a duration in seconds as a command line argument.')\n\t\t\tsys.exit(1)\n\t\tduration = int(sys.argv[1])\n\texcept KeyboardInterrupt:\n\t\tpass\n\nmain()\n"
for number, (ident, name, text, wanted) in enumerate((
		(L.PYTHON, "main__py", BY_WORD, True), (L.PYTHON, "main__py", "import sys\nprint(int(sys.argv[1]) * 2)\n", True), (L.PYTHON, "main__py", "import sys\nif not sys.argv[1:]:\n\traise SystemExit('how many?')\n", True),
		(L.PYTHON, "main__py", "import argparse\np = argparse.ArgumentParser()\np.add_argument('seconds', type=int)\np.parse_args()\n", True),
		(L.PYTHON, "main__py", "import argparse\np = argparse.ArgumentParser()\np.add_argument('--loud', action='store_true')\np.add_argument('seconds', nargs='?', default=10)\np.parse_args()\n", False),
		(L.PYTHON, "main__py", BY_WORD.replace("sys.exit(1)", "sys.argv.append(input('How long? '))"), False), (L.PYTHON, "main__py", "import sys\nif len(sys.argv) > 1:\n\tn = int(sys.argv[1])\nelse:\n\tn = int(input())\n", False),
		(L.PYTHON, "main__py", "import sys\nn = int(sys.argv[1]) if len(sys.argv) > 1 else 10\nprint(n)\n", False), (L.PYTHON, "main__py", "print(1)\n", False),
		(L.CSHARP, "App__cs", "class A { static void Main(string[] args) { if (args.Length < 1) { System.Console.WriteLine(\"how many?\"); return; } } }", True),
		(L.CSHARP, "App__cs", "class A { static void Main(string[] args) { if (args.Length == 0) { args = new [] { System.Console.ReadLine() }; return; } } }", False),
		(L.C, "main__c", "int main(int argc, char **argv) { if (argc != 2) { puts(\"how many?\"); return 1; } return 0; }", True), (L.GO, "main__go", "func main() {\n\tif len(os.Args) < 2 {\n\t\tos.Exit(1)\n\t}\n}\n", True),
		(L.RUST, "main__rs", "fn main() { let args: Vec<String> = env::args().collect(); if args.len() < 2 { std::process::exit(1); } }", True), (L.NODE, "main__js", "if (process.argv.length < 3) { console.log('how many?'); process.exit(1); }", True),
		(L.JAVA, "App__java", "class App { public static void main(String[] args) { if (args.length > 0) { return; } } }", False))):
	said = B.given(project(f"given{number}", **{name: text}), ident)
	assert bool(said) is wanted and (not wanted or "opens it by its name alone" in said and "line " in said), (name, text, said)

# When a finished program is one, and which program is run.
folder = project("fresh", main__c="int main(void) { return 0; }")
out = B.distOf(folder, "fresh")
os.makedirs(os.path.dirname(out))
for path in (out, os.path.join(folder, "old.exe"), B.setupOf(folder, "fresh")):
	with open(path, "wb") as f:
		f.write(b"MZ" + bytes(100))
now = time.time()
os.utime(os.path.join(folder, "main.c"), (now - 100, now - 100))
assert B.finished(folder, "fresh", L.C) == out and [item.path for item in gooserun.find(folder)] == [out], "the finished program stands for the others, and an installer is no program"
assert B.products(folder, "fresh") == [out, B.setupOf(folder, "fresh")]
os.utime(os.path.join(folder, "main.c"), (now + 100, now + 100))
assert B.finished(folder, "fresh", L.C) == "" and [os.path.basename(item.path) for item in gooserun.find(folder)] == ["old.exe"], "one that is older than its source is not run"

# VisionClaw's window around a program that only writes text: the program is in the same file, or beside it.
inner, window = os.path.join(HOME, "inner.exe"), os.path.join(HOME, "window.exe")
for path, size in ((inner, 500), (window, 300)):
	with open(path, "wb") as f:
		f.write(b"MZ" + bytes(size))
assert not B.wrapped(window) and not B.wrapped(os.path.join(HOME, "nothere.exe"))
B.wrap(window, inner)
with open(window, "rb") as f:
	whole = f.read()
with open(inner, "rb") as f:
	assert B.wrapped(window) and f.read() in whole and int.from_bytes(whole[-len(B.WINDOW_MARK) - 9:-len(B.WINDOW_MARK) - 1], "little") == 502
source = B.windowSource('Say "hi"', True, False)
# What it tells Windows of itself (found in NVDA's log on 2026-12-23: the installer had no product name): after what is used, before the first type.
assert '[assembly: System.Reflection.AssemblyTitle("Say \\u0022hi\\u0022")]' in source and '[assembly: System.Reflection.AssemblyProduct("Say \\u0022hi\\u0022")]' in source, source[:900]
assert source.rindex("\nusing ") < source.index("[assembly:") < source.rindex("[assembly:") < source.index("static class Program")
assert "@NAME@" not in source and "@TYPED@" not in source and "@KEYS@" not in source and B.csharpText('Say "hi"') in source
for button in ("Run it again", "Copy all of it", "Speech settings", "Close"):
	assert button in B.inWindow("Garden") and button.split(" ")[0] in source.replace("&", ""), button
assert "give my Garden program a window" in B.onCommandLine("Garden") and "Orca" in B.onLinux("x", True)
start = B.linuxStart(project("tux", main__py="print(1)\n"), L.PYTHON, "tux")
assert start.startswith("#!") and 'exec python3 "main.py"' in start and "\r" not in start and B.linuxStart(HOME, L.CSHARP, "x") == ""
# Installed programs go where Windows keeps programs, for everyone (the owner, 2026-12-23).
assert "C:\\Program Files" in B.installed(inner) and "SpecialFolder.ProgramFiles" in B.setupSource("Game", "Game.exe", "1")

# How far back.
assert B.reaches(L.C, "7", "14.44.1") and not B.reaches(L.C, "7", "14.50.1") and not B.reaches(L.C, "xp", "14.44.1") and not B.reaches(L.PYTHON, "8.1") and B.reaches(L.PYTHON, "10") and B.reaches(L.CSHARP, "xp", B.OLD_CSHARP)
assert "Windows XP it needs" in B.runsOn(L.CSHARP, "xp", B.OLD_CSHARP, True) and "Windows XP" not in B.runsOn(L.CSHARP, "7", B.OLD_CSHARP) and B.runsOn(L.C, "") == ""
question, choices = B.tooOld("Rust", L.RUST, "vista")
assert "run on Windows Vista, and programs in Rust made with the tools on this computer need Windows 10 or later" in question and len(choices) == 3
# What goes back to Goose: the lines that tell, never all of it.
said = B.failed("C", "x.c\n" + "noise\n" * 900 + "main.c(3): error C2065: 'foo': undeclared identifier\n")
assert "C2065" in said and len(said) < 900 and "change nothing else" in said
# The installer's own source: names are texts of C#, whatever is in them.
source = B.setupSource('Say "hi" \\ {0} é', "My Game.exe", "2026.12.22")
assert '[assembly: System.Reflection.AssemblyTitle("Install Say ' in source and '[assembly: System.Reflection.AssemblyProduct("Say ' in source and '[assembly: System.Reflection.AssemblyFileVersion("2026.12.22")]' in source
assert source.rindex("\nusing ") < source.index("[assembly:") < source.rindex("[assembly:") < source.index("static class Setup")
assert '"Say \\u0022hi\\u0022 \\u005c \\u007b0\\u007d \\u00e9"' in source and "@NAME@" not in source and "@START@" not in source and "@VERSION@" not in source
assert B.csharpText("\U0001f600") == '"\\ud83d\\ude00"'
for name, wanted in (("Game", "Game"), ('a<b>:"c"/d', "abcd"), (" . ", "Program")):
	assert B.fileName(name) == wanted, B.fileName(name)
shutil.rmtree(HOME, ignore_errors=True)
print("OK")
