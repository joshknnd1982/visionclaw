# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a coding project turned into the finished thing: an .exe, an Android app's .apk, and an installer where the user asks
# for one, also for an older Windows. Plain logic: which commands build which language, where the finished file is, how far back it
# runs, what the words ask, and every sentence. builder.py runs the commands.
#
# The owner, 2026-12-22: "same with every other coding project. compile code into its respective file types, example: c and c++, .exe,
# android, apk, etcetera."; "visionclaw code plus goose must always give back completed compiled programs, complete with installers when
# user asks"; "and if user wants any program to be backwards compatible for windows 10, 8, 7, vista, xp, etcetera, it must do this too".
# So a finished program is the rule of every task, never something the user has to ask for; and plain code builds it, not the model:
# Goose is only asked where the build fails, with what the compiler said.
#
# Read that day:
#   learn.microsoft.com/dotnet/framework/install/on-windows-and-server: .NET Framework comes with Windows 11 (4.8), 10 (4.6.2 to 4.8),
#     8.1 (4.5.1), 8 (4.5), 7 (3.5), Vista (3.0) and not with XP, which takes up to 4.0.3 with its service pack 3.
#   learn.microsoft.com/dotnet/framework/configure-apps/file-schema/startup/supportedruntime-element, .../deployment/in-process-side-by-side-execution:
#     a program built for .NET 2.0 to 3.5 also runs on 4 where <name>.exe.config beside it lists v2.0.50727 and v4.0.
#   learn.microsoft.com/cpp/overview/supported-platforms-visual-cpp: Microsoft's C++ tools of Visual Studio 2022 build for Windows 7 and
#     later, not for Vista or XP; those of Visual Studio 2026 (14.50 and later) for Windows 10 and later.
#   learn.microsoft.com/dotnet/core/install/windows: .NET 10 runs on Windows 10 and later.
#   nodejs.org/api/single-executable-applications.html (26.15.1): node --build-sea and its configuration file.
#   docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html: --type app-image makes a folder with an .exe, with no other tool.
#   What Python, Go and Rust programs need is each language's own statement: Python 3.13 and later Windows 10, Go 1.21 and later
#     Windows 10, Rust 1.78 and later Windows 10.
import ast
import os
import re
import shutil

from . import accessible, goosehints, gooserun, host, languages, pyorder, trystart

if host.LINUX:
	from ..onlinux import finished as finished_

DIST = "dist"
# The folder of VisionClaw's work folder in which a build puts what nobody needs afterwards.
WORK = "vc-build-"
SETUP = "Setup"
# Where a program of a language runs at least, with the tools of today: (Windows as a number, as it is said).
WINDOWS = {"xp": (5.1, "Windows XP"), "vista": (6.0, "Windows Vista"), "7": (6.1, "Windows 7"), "8": (6.2, "Windows 8"), "8.1": (6.3, "Windows 8.1"), "10": (10.0, "Windows 10"), "11": (10.1, "Windows 11")}
OLD = ("xp", "vista", "7", "8", "8.1")
_LEAST = {
	languages.PYTHON: "10", languages.NODE: "10", languages.GO: "10", languages.RUST: "10", languages.JAVA: "10", languages.C: "7", languages.CPP: "7", languages.CSHARP: "10"}
# C# for the .NET that every Windows since Vista came with: the compiler of 3.5, which knows C# 3.
OLD_CSHARP = "oldnet"


class Step:
	"""One command of a build. program: the full path; args: a list; what: said while it runs; at: the folder it runs in where that is
	not the project's."""

	__slots__ = ("program", "args", "what", "at")

	def __init__(self, program, args, what, at=""):
		self.program, self.args, self.what, self.at = program, [str(arg) for arg in args], what, at


class Plan:
	"""How a project is built. steps: the commands in their order; out: the finished file (or, with folder, the file in a folder that
	belongs to it whole); beside: {file: text} written next to it; writes: {file: text} written first."""

	__slots__ = ("steps", "out", "folder", "beside", "writes", "needs")

	def __init__(self, steps, out, folder="", beside=None, writes=None, needs=""):
		self.steps, self.out, self.folder, self.beside, self.writes, self.needs = steps, out, folder, dict(beside or {}), dict(writes or {}), needs


# --- What the words ask ---

_WINDOWS_SAID = (
	(r"(?:windows\s+)?xp\b", "xp"), (r"(?:windows\s+)?vista\b", "vista"), (r"windows\s+(?:seven|7)\b|win(?:dows)?\s?7\b", "7"), (r"windows\s+8\.1\b|win(?:dows)?\s?8\.1\b", "8.1"),
	(r"windows\s+(?:eight|8)\b(?!\.1)|win(?:dows)?\s?8\b(?!\.1)", "8"), (r"windows\s+(?:ten|10)\b|win(?:dows)?\s?10\b", "10"))
_FOR_WINDOWS = re.compile(
	r"\b(?:for|on|in|with|back to|down to|since|from|under|supports?|supporting|compatible|compatibility|runs?|running|works?|working|older|old|and|or|to)\b[^.!?]{0,60}?\b(?:windows|win ?\d|xp|vista)\b", re.IGNORECASE)
_NAMES_AFTER = re.compile(r"\bwindows\b(?:[^.!?]|\.\d)*", re.IGNORECASE)
_OLDER = re.compile(r"\b(?:older|old|earlier|all|every|any)\s+(?:versions?\s+of\s+)?windows\b|\bold(?:er)?\s+(?:computers?|pcs?|machines?|laptops?)\b|\bbackwards?[ -]?compatib", re.IGNORECASE)


def windowsWanted(text):
	"""The oldest Windows the words ask a program to run on, as a key of WINDOWS, or "". "Windows 10, 8, 7, Vista and XP" is XP; "older
	versions of Windows" alone is 7, the oldest one that a program runs on without anything being installed there."""
	said = " ".join(str(text or "").split())
	if re.search(r"\b(?:drop|without|no longer|not)\b[^.]{0,20}\b(?:windows|xp|vista)\b", said, re.IGNORECASE):
		return ""
	found = set()
	if _FOR_WINDOWS.search(said):
		found = {key for pattern, key in _WINDOWS_SAID if re.search(r"\b(?:" + pattern + ")", said, re.IGNORECASE)}
		# "Windows 10, 8 and 7": the numbers after the word belong to it.
		for part in _NAMES_AFTER.findall(said):
			run = re.match(r"windows(?:(?:\s*,\s*|\s+|\s*/\s*)(?:(?:and|or|to|through|back to)\s+)*(?:windows\s+)?(?:11|10|8\.1|8|7|vista|xp)\b)+", part, re.IGNORECASE)
			found |= set(re.findall(r"11|10|8\.1|8|7|vista|xp", run.group(0).lower())) if run else set()
	found.discard("11")
	if found:
		return min(found, key=lambda key: WINDOWS[key][0])
	return "7" if _OLDER.search(said) else ""


_INSTALLER = languages.INSTALLER


def installerWanted(text):
	"""Whether the words ask for an installer of the program that is made: "a dice game with an installer"."""
	said = " ".join(str(text or "").split())
	return bool(
		re.search(rf"\b(?:with|plus|and|into|as|including|include|also|give me|make|build|create|write|want|need)\s+(?:me\s+|also\s+)?(?:an?|its|the|my)?\s*(?:own\s+|proper\s+|real\s+|windows\s+)?{_INSTALLER}\b", said, re.IGNORECASE)
		and not re.search(r"\bwithout\s+(?:an?\s+)?(?:installer|setup)\b|\b(?:installer|setup)\s+that\s+(?:installs|downloads)\b", said, re.IGNORECASE))


# "A command line tool" is worked from a command line, with words after its name and into other programs: it stays as it is. Every other program that
# writes text gets a window (claw/window.cs.txt).
_COMMAND_LINE = re.compile(
	r"\b(?:command[- ]?line|console|terminal|cli|text[- ]mode|headless)[- ]+(?:only[- ]+)?(?:tool|program|app|application|utility|command|interface|version|game|script)s?\b|\b(?:for|from|in|on|at) (?:the|a|my) (?:command[- ]?line|terminal|console|command prompt)\b|"
	r"\b(?:without|with no|no) (?:an? |any )?(?:window|gui|graphical (?:user )?interface)\b", re.IGNORECASE)
_A_WINDOW = re.compile(r"(?<!command )\b(?:with|in|give (?:it|my [^.]{1,60}?)|has|have|having|needs?|wants?|and|into|open(?:s|ing)?) (?:an? |its own |the )?(?:own )?(?:small |little |simple |accessible |graphical )*(?:window|gui|user interface)\b", re.IGNORECASE)


def consoleWanted(text):
	"""Whether the words ask for a program of the command line, without a window: True; for one with a window: False; None where they say neither."""
	said = " ".join(str(text or "").split())
	if _COMMAND_LINE.search(said):
		return True
	return False if _A_WINDOW.search(said) else None


# Words for Linux. "From Linux to Windows" is about Windows, and a command of Linux is no program to be written (claw/cmdline.py).
_LINUX = re.compile(
	r"(?<!from )\b(?:(?:gnu/)?linux|ubuntu|debian|fedora|arch linux|linux mint|raspberry ?pi(?: os)?|raspbian|gnome|kde|at[- ]?spi2?|speech[- ]?dispatcher|gtk ?[34]?)\b(?! commands?\b(?![- ]?line))|"
	r"(?<!\ban )(?<!\bthe )\borca\b(?=\s*(?:screen ?reader|[,.;]|and|or|on|can|$))", re.IGNORECASE)
_ON_WINDOWS = re.compile(r"\b(?:windows(?! manager)|nvda|jaws|sapi)\b", re.IGNORECASE)


def linuxWanted(text):
	"""Whether the words ask for a program for Linux: "only", "too" where they name Windows as well, or ""."""
	said = " ".join(str(text or "").split())
	if not _LINUX.search(said):
		return ""
	return "too" if _ON_WINDOWS.search(re.sub(r"\bfrom windows\b", " ", said, flags=re.IGNORECASE)) else "only"


_NOT_BUILT = re.compile(r"\b(?:do not|don'?t|no need to|without)\s+(?:compil\w+|build\w*|making an? exe|make an? exe)\b", re.IGNORECASE)


def leftAlone(text):
	"""Whether the words say that nothing is to be built this time."""
	return bool(_NOT_BUILT.search(str(text or "")))


# --- What a project needs built ---

def fileName(name):
	"""A project's name as a file's."""
	return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(name or "")).strip(" .") or "Program"


def distOf(folder, name):
	return os.path.join(folder, DIST, fileName(name) + ".exe")


def main(folder, project=""):
	"""The one Python or Node.js program of a project that is started, or None where none is sure."""
	endings = set(gooserun.PYTHON) | set(gooserun.JAVASCRIPT)
	found = [item for item in gooserun.find(folder, project=project) if os.path.splitext(item.path)[1].lower() in endings]
	return found[0] if len(found) == 1 or found and os.path.splitext(os.path.basename(found[0].path))[0].lower() in ("main", "app") else None


def products(folder, name):
	"""The files VisionClaw's own builds put into a project. A folder that belongs together (Java) is not among them: the program may have
	kept something of the user's in it."""
	program, setup = distOf(folder, name), setupOf(folder, name)
	return [path for path in (program, program + ".config", setup, setup + ".config") if os.path.isfile(path)]


def stateOf(folder):
	"""Every file of a project but git's record, the finished programs and what tells Goose about the project: {path: (size, time)}. Two of them
	that are the same say that nothing was written in between."""
	found = {}
	for root, folders, names in os.walk(folder):
		folders[:] = [name for name in folders if name not in (".git", DIST, goosehints.FOLDER, "node_modules", "target", "__pycache__")]
		for name in names[:5000]:
			if name in ("AGENTS.md", goosehints.HINTS, goosehints.LOCAL):
				continue
			try:
				facts = os.stat(os.path.join(root, name))
			except OSError:
				continue
			found[os.path.relpath(os.path.join(root, name), folder)] = (facts.st_size, facts.st_mtime_ns)
	return found


def newest(folder):
	"""When a project's source was changed last, in seconds, or 0.0."""
	times = [0.0]
	for path in gooserun.sourcesOf(folder):
		if os.path.relpath(path, folder).split(os.sep)[0] != DIST:
			try:
				times.append(os.path.getmtime(path))
			except OSError:
				pass
	return max(times)


INNER = " text"  # what the program itself is called where the window stands beside it


def typing(folder, ident, program=None):
	"""(whether a project's program waits for typed lines or keys, whether it waits for single keys and does not tell the console so). program:
	main()'s, for Python and Node.js."""
	if program is not None:
		return program.kind == gooserun.TYPED, False
	text = _text(_files(folder, *sorted(gooserun.SOURCES)))
	keys = ident == languages.CSHARP and _ONLY_KEYS.search(text) is not None and _LINES.search(text) is None
	return keys or gooserun.waits(text), keys


def finished(folder, name, ident):
	"""The finished file of a project that is as new as its source, or ""."""
	path = os.path.join(folder, "build", "app.apk") if ident == languages.ANDROID else os.path.join(folder, START) if host.LINUX else distOf(folder, name)
	if not host.LINUX and (ident == languages.JAVA or ident == languages.CSHARP and not os.path.isfile(path)):
		path = os.path.join(folder, DIST, fileName(name), fileName(name) + ".exe")
	try:
		return path if os.path.getmtime(path) >= newest(folder) else ""
	except OSError:
		return ""


def least(ident, tools=""):
	"""The oldest Windows that programs of a language run on. tools: the version of Microsoft's C++ tools, or OLD_CSHARP."""
	if ident == languages.CSHARP and tools == OLD_CSHARP:
		return "vista"
	if ident in (languages.C, languages.CPP) and re.match(r"14\.[5-9]\d", tools or ""):
		return "10"
	return _LEAST.get(ident, "10")


def reaches(ident, target, tools=""):
	"""Whether a language's programs run on the Windows asked for. XP takes C# once .NET is there, which its user installs."""
	if not target or ident in (languages.WEB, languages.ANDROID):
		return True
	if ident == languages.CSHARP and tools == OLD_CSHARP:
		return True
	return WINDOWS[least(ident, tools)][0] <= WINDOWS[target][0]


IN_CSHARP, NEWER = "Write it in C#", "Go on; it does not have to run there"


def tooOld(name, ident, target, tools=""):
	"""(the question, its answers) where the language asked for does not reach the Windows asked for."""
	return (
		f"You want the program to run on {WINDOWS[target][1]}, and programs in {name} made with the tools on this computer need {WINDOWS[least(ident, tools)][1]} or later. "
		"C# reaches back that far, with the compiler that comes with Windows. What do you want?", [IN_CSHARP, NEWER, languages.STOP])


def oldSays(target):
	"""What Goose is told for a C# program that runs on an old Windows."""
	return (
		f"The program has to run on {WINDOWS[target][1]} and every later Windows. So write it in C# as the language was in version 3, for .NET 2.0: only the namespaces System, System.Collections.Generic, System.Drawing, System.IO, "
		"System.Net, System.Text, System.Threading, System.Diagnostics, System.Globalization, System.Media and System.Windows.Forms; no LINQ, no async, no string interpolation, no expression-bodied members, no null-conditional "
		"operator, no optional parameters, no tuples, no dynamic. Where it calls Windows itself, use only functions that Windows XP had. A window is made with Windows Forms and its standard controls. "
		"Build with csc /nologo /out: and a name that ends in .exe, and the source files; add /target:winexe where it has a window. VisionClaw builds the finished program itself afterwards.")


APP_CONFIG = (
	'<?xml version="1.0"?>\n<configuration>\n\t<startup>\n\t\t<supportedRuntime version="v2.0.50727"/>\n\t\t<supportedRuntime version="v4.0"/>\n\t</startup>\n</configuration>\n')


# --- The commands ---

_LIBS = ("user32", "gdi32", "comctl32", "comdlg32", "shell32", "ole32", "oleaut32", "uuid", "advapi32", "winmm", "ws2_32", "shlwapi")


def _files(folder, *endings):
	return sorted(path for path in gooserun.sourcesOf(folder) if os.path.splitext(path)[1].lower() in endings
		and not {part.lower() for part in os.path.relpath(path, folder).split(os.sep)[:-1]} & {"test", "tests", DIST})


def _text(paths):
	found = []
	for path in paths:
		try:
			with open(path, encoding="utf-8", errors="replace") as f:
				found.append(f.read(200000))
		except OSError:
			pass
	return "\n".join(found)


def plan(ident, name, folder, work, look, tools, target="", program=None):
	"""The Plan that builds a project, or None where plain code knows no way (Goose is asked then). name: the project's; work: an empty
	folder for what is only needed meanwhile; look(program): its path or None; tools: {"cl": the C++ compiler, "target": what its tools
	build for, "gcc"/"clang", "csc", "oldcsc"}; target: the oldest Windows asked for; program: main()'s, for Python and Node.js."""
	if host.LINUX and ident != languages.ANDROID:
		# What builds and starts it is one script (linuxStart).
		return Plan([Step(host.program("bash"), [START, "--build"], "building the program", at=folder)], os.path.join(folder, START)) if os.path.isfile(os.path.join(folder, START)) else None
	out = distOf(folder, name)
	stem = fileName(name)
	if ident == languages.PYTHON and program is not None:
		python = look("python") or look("py")
		windows = program.kind == gooserun.WINDOW
		first = os.path.join(work, "vc_home.py")
		return Plan([Step(python, [
			"-m", "PyInstaller", *(["--runtime-hook", first] if windows else []), "--noconfirm", "--clean", "--onefile", "--windowed" if windows else "--console", "--name", stem, "--distpath", os.path.join(folder, DIST),
			"--workpath", os.path.join(work, "work"), "--specpath", work, program.path], "making one program of the Python files", at=work)], out, needs="PyInstaller", writes={first: homeSource(stem)} if windows else None)
	if ident == languages.NODE and program is not None and os.path.splitext(program.path)[1].lower() in (".js", ".cjs", ".mjs"):
		config = os.path.join(work, "sea-config.json")
		return Plan([Step(look("node"), ["--build-sea", config], "making one program of the script and Node.js")], out, writes={config: seaConfig(program.path, out)})
	if ident in (languages.C, languages.CPP):
		sources = _files(folder, ".c", ".cc", ".cpp", ".cxx")
		if not sources or os.path.isfile(os.path.join(folder, "CMakeLists.txt")):
			return None
		text = _text(sources)
		window = bool(re.search(r"\bw?WinMain\s*\(", text))
		plus = ident == languages.CPP
		if tools.get("cl"):
			# The runtime goes into the program, so that nothing has to be installed beside it; 6.01 in its header is Windows 7.
			subsystem = ("WINDOWS" if window else "CONSOLE") + (",6.01" if least(ident, tools.get("target", "")) == "7" else "")
			return Plan([Step(tools["cl"], [
				"/nologo", "/O2", "/MT", "/utf-8", "/W3", *(["/EHsc", "/std:c++17"] if plus else []), *([f"/D_WIN32_WINNT=0x{int(WINDOWS[target][0]):02d}{round(WINDOWS[target][0] * 10) % 10:02d}"] if target in ("7", "8", "8.1") else []),
				"/Fo" + work + os.sep, "/Fe" + out, *sources, "/link", "/SUBSYSTEM:" + subsystem, *(lib + ".lib" for lib in _LIBS)], "compiling the program")], out)
		path = tools.get("clang++" if plus else "clang") or tools.get("g++" if plus else "gcc")
		return Plan([Step(path, ["-O2", "-static", *(["-std=c++17"] if plus else []), *(["-mwindows"] if window else []), "-o", out, *sources, *("-l" + lib for lib in _LIBS)], "compiling the program")], out) if path else None
	if ident == languages.CSHARP:
		sources = _files(folder, ".cs")
		project = next((os.path.join(folder, item) for item in sorted(os.listdir(folder)) if item.lower().endswith(".csproj")), "")
		if project and look("dotnet") and not target:
			if runsMore(folder, languages.CSHARP):
				return None
			made = os.path.join(work, "out")
			# The empty work folder is the only place packages are looked for, so that nothing is downloaded (dotnet build, --source).
			return Plan([Step(look("dotnet"), ["build", project, "-c", "Release", "--nologo", "--source", work, "-o", made], "compiling the program")], made, folder=os.path.join(folder, DIST, stem))
		csc = tools.get("oldcsc") if target else tools.get("csc") or tools.get("oldcsc")
		if not csc or not sources:
			return None
		kind = "winexe" if re.search(r"\bApplication\s*\.\s*Run\s*\(", _text(sources)) else "exe"
		return Plan([Step(csc, ["/nologo", "/optimize+", "/utf8output", "/codepage:65001", f"/target:{kind}", "/out:" + out, "/r:System.dll", "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll", *sources], "compiling the program")],
			out, beside={out + ".config": APP_CONFIG} if csc == tools.get("oldcsc") else {})
	if ident == languages.RUST and os.path.isfile(os.path.join(folder, "Cargo.toml")):
		if runsMore(folder, languages.RUST):
			return None
		return Plan([Step(look("cargo"), ["build", "--release", "--offline", "--target-dir", os.path.join(folder, "target")], "compiling the program")], os.path.join(folder, "target", "release", "*.exe"))
	if ident == languages.GO and os.path.isfile(os.path.join(folder, "go.mod")):
		return Plan([Step(look("go"), ["build", "-trimpath", "-o", out, "."], "compiling the program")], out)
	if ident == languages.JAVA:
		sources = _files(folder, ".java")
		starts = [path for path in sources if re.search(r"\bstatic\s+(?:public\s+)?void\s+main\s*\(", _text([path]))]
		if len(starts) != 1:
			return None
		started = gooserun.programOf(starts[0], folder)
		javac = look("javac")
		tool = lambda word: os.path.join(os.path.dirname(javac), word + ".exe")  # noqa: E731
		classes, jars = os.path.join(work, "classes"), os.path.join(work, "jar")
		# A program without a window of its own gets one beside it, under the project's name (wrap).
		called = stem if started.kind == gooserun.WINDOW else stem + INNER
		return Plan([
			Step(javac, ["-encoding", "UTF-8", "-proc:none", "-cp", classes, "-d", classes, *sources], "compiling the program"),
			Step(tool("jar"), ["--create", "--file", os.path.join(jars, stem + ".jar"), "--main-class", started.main, "-C", classes, "."], "packing the program"),
			# The .exe brings Java with it, and Java's bridge to screen readers is turned on for it (claw/accessible.py).
			Step(tool("jpackage"), ["--type", "app-image", "--name", called, "--input", jars, "--main-jar", stem + ".jar", "--main-class", started.main, "--dest", os.path.join(work, "image"),
				"--java-options", accessible.JAVA_BRIDGE, *([] if started.kind == gooserun.WINDOW else ["--win-console"])], "making a Windows program with Java in it"),
		], os.path.join(work, "image", called), folder=os.path.join(folder, DIST, stem))
	if ident == languages.ANDROID and os.path.isfile(os.path.join(folder, languages.ANDROID_BUILD)):
		if host.LINUX:
			return Plan([Step(host.program("bash"), [languages.ANDROID_BUILD], "building the app")], os.path.join(folder, "build", "app.apk"))
		shell = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "cmd.exe")
		return Plan([Step(shell, ["/d", "/c", "build.cmd"], "building the app")], os.path.join(folder, "build", "app.apk"))
	return None


def scaffolded(folder):
	"""Whether what a language's own tool begins a project with is there: its own file about how the program is built."""
	return any(item.lower().endswith((".csproj", ".sln")) or item.lower() in ("cargo.toml", "go.mod") for item in os.listdir(folder))


def stops(folder):
	"""What stops a Python program of a project as soon as it is started, or has it do nothing, though its files are valid (claw/pyorder.py), for Goose, or ""."""
	for path in _files(folder, ".py", ".pyw"):
		said = pyorder.stops(_text([path])) or pyorder.idle(_text([path]))
		if said:
			return f"{os.path.relpath(path, folder).replace(os.sep, '/')}: error: {said}"
	return ""


# --- A program that wants something typed after its name ---

# The test for that in the languages with braces: how many words came with the program's name.
_WORDS_GIVEN = re.compile(
	r"\bif\s*\(?\s*(?:args\s*\.\s*[Ll]ength|argc|len\(\s*os\.Args\s*\)|args\s*\.\s*len\(\)|(?:process\.argv|args|argv)\.length)\s*(?:<=?|!==?|===?)\s*\d\s*\)?\s*(?=\{|return\b|throw\b)")
_ENDS = re.compile(r"\breturn\b|\b(?:[Ee]xit|panic|throw|ExitProcess)\b")
_ASKS_THEN = re.compile(r"\bRead(?:Line|Key)?\b|\bscanf|\bgets\b|\bgetline\b|\bcin\b|\bnextLine\b|\bread_line\b|\bScan\w*\b|\bstdin\b|\bquestion\s*\(")


def _pythonGiven(text):
	"""The line in which a Python program ends because nothing was typed after its name, or 0."""
	try:
		tree = ast.parse(text)
	except (SyntaxError, ValueError, RecursionError):
		return 0
	many = lambda node: isinstance(node, ast.Call) and ast.unparse(node.func) == "len" and node.args and ast.unparse(node.args[0]) in ("sys.argv", "argv", "sys.argv[1:]", "args")  # noqa: E731
	if "argv" not in text and "ArgumentParser" not in text:
		return 0
	for node in ast.walk(tree):
		if isinstance(node, ast.If) and isinstance(node.test, (ast.Compare, ast.UnaryOp)) and "argv" in ast.unparse(node.test):
			test = node.test
			few = isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not) or many(getattr(test, "left", None)) and isinstance(test.ops[0], (ast.Lt, ast.LtE, ast.Eq, ast.NotEq))
			inside = [item for part in node.body for item in ast.walk(part)]
			if few and not any(isinstance(item, ast.Call) and ast.unparse(item.func) == "input" for item in inside) and any(
					isinstance(item, (ast.Return, ast.Raise)) or isinstance(item, ast.Call) and re.search(r"(?:^|\.)_?exit$|^quit$", ast.unparse(item.func)) for item in inside):
				return node.lineno
		if isinstance(node, ast.Call) and ast.unparse(node.func).endswith(".add_argument") and node.args and "ArgumentParser" in text:
			words = {word.arg: ast.unparse(word.value) for word in node.keywords}
			named = isinstance(node.args[0], ast.Constant) and str(node.args[0].value).startswith("-")
			if words.get("required") == "True" or not named and "default" not in words and words.get("nargs", "").strip("'\"") not in ("?", "*"):
				return node.lineno
	if re.search(r"len\(\s*sys\.argv", text):
		return 0
	# Taken without a look whether it is there: then it stops with an error.
	guarded = {id(item) for node in ast.walk(tree) if isinstance(node, (ast.If, ast.IfExp, ast.Try, ast.While)) for item in ast.walk(node)}
	taken = (node for node in ast.walk(tree) if isinstance(node, ast.Subscript) and ast.unparse(node.value) == "sys.argv" and isinstance(node.slice, ast.Constant) and id(node) not in guarded)
	return next((node.lineno for node in taken if isinstance(node.slice.value, int) and node.slice.value > 0), 0)


def given(folder, ident):
	"""What Goose is asked where a program does nothing unless something is typed after its name on a command line, or "". The person opens it from the Start menu or by
	saying its name, and has nothing to type it into. Found inside NVDA on 2026-12-23: a countdown timer that only said "Please provide a duration in seconds as
	a command line argument"."""
	for path in _files(folder, ".py", ".pyw") if ident == languages.PYTHON else _files(folder, *sorted(gooserun.SOURCES), *gooserun.JAVASCRIPT):
		text = _text([path])
		line = _pythonGiven(text) if ident == languages.PYTHON else 0
		if ident != languages.PYTHON:
			found = _WORDS_GIVEN.search(text)
			brace = found is not None and text[found.end():found.end() + 1] == "{"
			body = accessible._block(text, found.end()) if brace else text[found.end():].split("\n")[0] if found else ""
			line = text.count("\n", 0, found.start()) + 1 if found and _ENDS.search(body) and not _ASKS_THEN.search(body) else 0
		if line:
			return (
				f"The program in this folder does nothing unless something is typed after its name on a command line ({os.path.relpath(path, folder).replace(os.sep, '/')}, line {line}). The person who uses it opens it by its name alone and "
				"cannot type anything there. Let the program itself ask for what it needs while it runs: with a labelled field where it has a window, else by reading a typed line, one question at a time. "
				"Change nothing else of what it does. Then stop.")
	return ""


def homeSource(name):
	"""What a Python program with a window of its own does first: it works beside its file as long as it may write there, else in a folder of its own in the
	user's data. Installed in C:\\Program Files it may not, and its scores would be lost."""
	return (
		"import os, sys, tempfile\n"
		"def home():\n"
		"	beside = os.path.dirname(sys.executable)\n"
		"	try:\n"
		"		with tempfile.TemporaryFile(dir=beside):\n"
		"			return beside\n"
		"	except OSError:\n"
		f"		own = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), {name!r})\n"
		"		os.makedirs(own, exist_ok=True)\n"
		"		return own\n"
		"if len(sys.argv) < 2:\n"
		"	os.chdir(home())\n")


def runsMore(folder, ident):
	"""Whether building this project would run a program or a command of its own: a build script of Rust, a step a C# project file adds.
	Such a build is never VisionClaw's, which asks nobody before it builds: Goose does it, and what it runs is judged and asked about."""
	if ident == languages.RUST:
		if os.path.exists(os.path.join(folder, "build.rs")) or os.path.isdir(os.path.join(folder, ".cargo")):
			return True
		return re.search(r"^\s*(?:build|proc-macro|workspace)\s*=|^\s*\[(?:workspace|build-dependencies)|\{[^}\n]*\bpath\s*=", _text([os.path.join(folder, "Cargo.toml")]), re.MULTILINE) is not None
	names = [item for item in os.listdir(folder) if item.lower().endswith((".csproj", ".props", ".targets", ".rsp"))]
	return len(names) != 1 or re.search(r"<\s*(?:Target|Import|UsingTask|Exec|Analyzer|PackageReference|ProjectReference)\b|(?:Pre|Post)BuildEvent", _text([os.path.join(folder, names[0])])) is not None


def seaConfig(script, out):
	import json
	return json.dumps({"main": script, "mainFormat": "module" if script.lower().endswith(".mjs") else "commonjs", "output": out, "disableExperimentalSEAWarning": True}, indent=1)


# --- What went wrong, for Goose ---

MAX_SAID = 1500


def failed(name, said):
	"""What Goose is asked where the program could not be built. said: what the compiler wrote."""
	lines = [line.rstrip() for line in str(said or "").splitlines() if line.strip()]
	telling = [line for line in lines if re.search(r"\berror\b|\bfehler\b|cannot|undefined|not found|missing|Traceback|Error:", line, re.IGNORECASE)] or lines[-12:]
	text = "\n".join(telling)[:MAX_SAID]
	if trystart.STARTED in str(said or ""):
		# It was built or may be, and it stops when it is used (claw/trystart.py): the whole of what Python said, with its lines.
		return (
			f"The program in this folder, which is written in {name}, does not work yet. {said[said.index(trystart.STARTED) + len('error: '):][:MAX_SAID]}\n"
			"Correct in the source files what causes this, everywhere it occurs, and change nothing else of what the program does. Then stop; VisionClaw starts it again.")
	return (
		f"VisionClaw built the program in this folder, which is written in {name}, into a finished one, and that failed. This is what the tool said:\n{text}\n"
		"Correct in the source files only what keeps it from being built, and change nothing else of what the program does. Then stop; VisionClaw builds it again.")


# --- What the user hears ---

def size(path):
	count = os.path.getsize(path)
	return f"{count / 1048576:.1f} MB" if count >= 1048576 else f"{max(1, round(count / 1024))} KB"


def ready(path, folder=""):
	"""Said when the finished program is there. folder: where the program is a folder that belongs together, that folder."""
	return f"The finished program is {path}" + (f", {size(path)}." if not folder else f". It belongs together with the rest of the folder {folder}, so pass on the whole folder.")


def inWindow(name):
	"""Said of a program that got VisionClaw's window."""
	return (
		"It opens in a small window: a text field with all that it says, which the arrow keys read, and the buttons Run it again, Copy all of it, Speech settings and Close. Your screen reader says every new line by itself; "
		"where none is running, a SAPI 5 voice does. Escape closes it.")


def onCommandLine(name):
	return f"It is a program for the command line, so it has no window. To give it one, say: give my {name} program a window."


# What starts a program on Linux, by its language: (what has to be there, how it is called there, the lines that start it).
_ON_LINUX = {
	languages.PYTHON: ("python3", "Python 3", 'exec python3 "{file}" "$@"'), languages.NODE: ("node", "Node.js", 'exec node "{file}" "$@"'),
	languages.JAVA: ("javac", "Java's development kit, JDK", 'mkdir -p build && find src . -maxdepth 6 -name "*.java" -not -path "./build/*" | sort -u > build/sources.txt && javac -encoding UTF-8 -d build @build/sources.txt || exit 1\nexec java -cp build {file} "$@"'),
	**({languages.CSHARP: ("dotnet", "Microsoft's .NET kit", 'dotnet build -c Release --nologo -v quiet || exit 1\nexec dotnet run -c Release --no-build -- "$@"')} if host.LINUX else {}),
	languages.GO: ("go", "Go", 'go build -o build/program . || exit 1\nexec ./build/program "$@"'), languages.RUST: ("cargo", "Rust", 'cargo build --release || exit 1\nexec cargo run --release --quiet -- "$@"'),
	languages.C: ("cc", "a C compiler, such as gcc", 'mkdir -p build && if [ -f Makefile ]; then make || exit 1; exec make run; fi\ncc -O2 -o build/program {files} || exit 1\nexec ./build/program "$@"'),
	languages.CPP: ("c++", "a C++ compiler, such as g++", 'mkdir -p build && if [ -f Makefile ]; then make || exit 1; exec make run; fi\nc++ -O2 -std=c++17 -o build/program {files} || exit 1\nexec ./build/program "$@"')}
START = "start.sh"


def linuxStart(folder, ident, name):
	"""The text of a file that starts a project's program on Linux, building it first where it has to be, or "" where plain code cannot tell what is started. It says in
	plain words what is missing, and stays until Enter where its window would close with it."""
	if ident not in _ON_LINUX:
		return ""
	needs, called, lines = _ON_LINUX[ident]
	program = main(folder, name) if ident in (languages.PYTHON, languages.NODE) else None
	if ident in (languages.PYTHON, languages.NODE):
		if program is None:
			return ""
		lines = lines.format(file=os.path.relpath(program.path, folder).replace(os.sep, "/"))
	elif ident == languages.JAVA:
		starts = [path for path in _files(folder, ".java") if re.search(r"\bstatic\s+(?:public\s+)?void\s+main\s*\(", _text([path]))]
		if len(starts) != 1:
			return ""
		lines = lines.format(file=gooserun.programOf(starts[0], folder).main)
	else:
		lines = lines.replace("{files}", " ".join('"' + os.path.relpath(path, folder).replace(os.sep, "/") + '"' for path in _files(folder, ".c", ".cc", ".cpp", ".cxx")))
	if host.LINUX:
		lines = finished_.buildsToo(lines)
	return (
		"#!/bin/sh\n# Written by VisionClaw. It starts this program on Linux.\n"
		'cd "$(dirname "$0")" || exit 1\n' + (finished_.paths(host.languageFolders()) if host.LINUX else "") +
		f'if ! command -v {needs} >/dev/null 2>&1; then\n	echo "This program needs {called}, and it is not on this computer. Install it with the software manager of your Linux, then start this again."\n'
		'	printf "Press Enter to close. "; read -r _ignored\n	exit 1\nfi\n' + lines + "\n")


def onLinux(folder, there):
	"""Said of a program for Linux, which cannot be started or tried here."""
	if host.LINUX:
		return (
			f"The program is in the folder {folder}. " + (f"The file {START} in it starts it. " if there else "")
			+ f"To start it now, say: run my {os.path.basename(folder)} program.")
	return (
		f"The program for Linux is ready in the folder {folder}. " + (
			f"Copy the whole folder to the Linux computer and start the file {START} in it; it says in plain words what is still missing there. " if there else "Copy the whole folder to the Linux computer. ")
		+ "VisionClaw could not start it or try it with Orca, because this computer runs Windows.")


def asked(target="", installer=False):
	"""What is made afterwards, for the question before a task: no word of the user's is needed for it."""
	return (
		"VisionClaw then builds the finished program by itself" + (", with an installer" if installer else "")
		+ (f", for {WINDOWS[target][1]} and later." if target else "."))


def runsOn(ident, target="", tools="", beside=False):
	"""How far back a finished program runs, said where the user asked for an older Windows."""
	if not target:
		return ""
	if ident == languages.CSHARP and tools == OLD_CSHARP:
		said = "It is made for Windows 7, 8, 8.1, 10 and 11 as they come, 32-bit and 64-bit, and for Vista."
		if target == "xp":
			said += " On Windows XP it needs Microsoft's .NET Framework 2.0 or later to be installed there first, because XP came without it."
	else:
		said = f"It is made for {WINDOWS[least(ident, tools)][1]} and later" + (", 64-bit." if ident in (languages.C, languages.CPP) else ".")
	return said + (" Keep the small file that ends in .config beside it." if beside else "") + " VisionClaw could only try it on this computer, not on an older Windows."


def notBuilt(name, why=""):
	return f"There is no finished program of {name} yet: " + (str(why).strip().rstrip(".") or "it could not be built") + "."


# --- PyInstaller, for Python ---

# Python reads its own files, and runs none of them: what is no valid Python is Goose's next task before anything is packed.
CHECK = (
	"import ast, sys\n"
	"for path in sys.argv[1:]:\n"
	"	try:\n"
	"		ast.parse(open(path, 'rb').read(), path)\n"
	"	except (SyntaxError, ValueError) as e:\n"
	"		sys.exit('error: %s, line %s: %s' % (path, getattr(e, 'lineno', '?'), getattr(e, 'msg', None) or e))\n")


def checkSteps(ident, folder, look):
	"""What is done before a project is built, and before anything is asked for it."""
	files = _files(folder, ".py", ".pyw")[:200] if ident == languages.PYTHON else []
	python = look("python") or look("py")
	return [Step(python, ["-c", CHECK, *files], "reading the program")] if files and python else []

PYINSTALLER = {"name": "PyInstaller", "version": "6.22.3", "module": "PyInstaller"}


def pyInstallerQuestion(python):
	return (
		f"To make one .exe of a Python program, Python needs PyInstaller, and it is not there. Install PyInstaller, version {PYINSTALLER['version']}? Python's own installer, pip, fetches it from pypi.org with five small packages "
		f"it needs, about 5 MB in all. It is free, under the GNU General Public License, version 2 or later, with an exception that lets you pass on what you make with it. It goes into the Python at {python}, and nothing else is changed. "
		"To remove it later with everything that came along, say: remove the library PyInstaller.")


# --- A window around a program that writes text ---

WINDOW_MARK = b"VisionClawWindow"
_ONLY_KEYS = re.compile(r"\bConsole\s*\.\s*ReadKey\b")
_LINES = re.compile(r"\bConsole\s*\.\s*Read(?:Line)?\s*\(")


def _own(name):
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding="utf-8") as f:
		return f.read()


def _called(title, product, version):
	"""What a program tells Windows of itself, as C#: Task Manager shows it, and NVDA reads it. Without it both only have the file's name."""
	facts = [("Title", title), ("Product", product), ("Description", "Made with VisionClaw")]
	if re.fullmatch(r"\d{1,4}(?:\.\d{1,4}){1,3}", version or ""):
		facts += [("Version", version), ("FileVersion", version)]
	return "\n".join(f"[assembly: System.Reflection.Assembly{fact}({csharpText(text)})]" for fact, text in facts) + "\n"


def windowSource(name, typed, keys=False, version=""):
	"""The window as one C# file: claw/window.cs.txt with its speech, claw/speech.cs.txt. typed: whether the program waits for typed lines;
	keys: whether it only waits for single keys and does not tell the console so."""
	window, speech = _own("window.cs.txt"), _own("speech.cs.txt")
	# C# wants what both use named once, at the top.
	uses = sorted(set(re.findall(r"^using [\w.]+;$", window + "\n" + speech, re.MULTILINE)))
	bodies = [re.sub(r"^using [\w.]+;\n", "", text, flags=re.MULTILINE) for text in (window, speech)]
	return "\n".join(uses + ["", _called(name, name, version)] + bodies).replace('"@NAME@"', csharpText(name)).replace("@TYPED@", "true" if typed else "false").replace("@KEYS@", "true" if keys else "false")


def windowSteps(csc, source, out):
	# 32-bit, because many a SAPI 5 voice is only there for such programs; what the window starts can be either.
	return [Step(csc, [
		"/nologo", "/optimize+", "/utf8output", "/codepage:65001", "/nowarn:162,429", "/target:winexe", "/platform:x86", "/out:" + out, "/r:System.dll", "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll", source],
		"putting a window around the program")]


def wrap(window, program="", beside=""):
	"""A compiled window made complete: the program behind it in the same file, or the name of the program that stands beside it."""
	with open(window, "ab") as f:
		if beside:
			data = beside.encode("utf-8")
			f.write(data)
			size = len(data)
		else:
			size = os.path.getsize(program)
			with open(program, "rb") as g:
				shutil.copyfileobj(g, f)
		f.write(size.to_bytes(8, "little") + (b"\1" if beside else b"\0") + WINDOW_MARK)


def wrapped(path):
	"""Whether a finished program has VisionClaw's window around it."""
	try:
		with open(path, "rb") as f:
			f.seek(-len(WINDOW_MARK), os.SEEK_END)
			return f.read() == WINDOW_MARK
	except OSError:
		return False


# --- An installer ---

def setupOf(folder, name):
	return os.path.join(folder, DIST, f"{fileName(name)} {SETUP}.exe")


def installed(path, target=""):
	if host.LINUX:
		return finished_.installed(path)
	return (
		f"The installer is {path}, {size(path)}. Whoever opens it is asked whether to install the program. It goes into C:\\Program Files, for everyone who uses that computer, so Windows may ask for permission; it is then in the Start menu "
		"and in Windows' list of installed apps, where it is also removed. Because it is not signed, Windows may warn about an unknown publisher the first time.")


def csharpText(text):
	"""A text as a C# string between quotes: plain letters and numbers as they are, everything else as its number."""
	return '"' + "".join(char if char.isalnum() and ord(char) < 128 or char in " .,-_()" else "\\u%04x" % unit for char in str(text) for unit in _units(char)) + '"'


def _units(char):
	data = char.encode("utf-16-le")
	return [data[at] | data[at + 1] << 8 for at in range(0, len(data), 2)] if ord(char) > 0xFFFF else [ord(char)]


def setupSource(name, start, version, window=True):
	"""The installer as C# 2 for .NET 2.0 and later, with the files of the program inside it as one resource. name: the program's;
	start: the file that is started, inside the folder it is installed into."""
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "setup.cs.txt"), encoding="utf-8") as f:
		text = f.read()
	return text.replace("\nstatic class Setup\n", "\n" + _called(f"Install {name}", name, version) + "\nstatic class Setup\n", 1).replace('"@NAME@"', csharpText(name)).replace('"@START@"', csharpText(start)).replace(
		'"@VERSION@"', csharpText(version))


def setupSteps(csc, source, pack, out, icon=""):
	return [Step(csc, [
		"/nologo", "/optimize+", "/utf8output", "/codepage:65001", "/target:winexe", "/out:" + out, "/r:System.dll", "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll", f"/resource:{pack},pack", source], "making the installer")]
