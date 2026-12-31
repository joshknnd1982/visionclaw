# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which language a program is to be written in, and what builds it on this computer, as plain logic.

The owner, 2026-12-22: "visionclaw code plus goose must know via user prompt whether user wants to code in python, c, c++, c#, java,
android, rust, etcetera, download needed headless tools or have goose do it, and let user agentically vibe code, all locally, offline
with local models. make it smart." So plain code reads the language from the user's words, looks what of it is here, says what is missing
with the ways there are, and tells Goose exactly which programs to use and how (Kit.says). languagetools.py looks and downloads.

Downloads: only the seven packages of PACKAGES, through winget, which he said yes to that day ("All seven"), and Google's two packages for
Android apps (ANDROID; "Yes, before releasing"), each after a question every time. Everything was read that day with "winget show" and in
Google's own list (dl.google.com/android/repository/repository2-3.xml). Never another without his yes; tests/test_languages.py fails
then. An Android app is built without Gradle, with Java and Google's tools alone, so that nothing goes online while it is built.

None of it was tried with real tools but where the test says so: the owner chose that ("just implement the untested feature itself").
No NVDA imports.
"""
import os
import re

from . import host

PYTHON, NODE, JAVA, KOTLIN, CSHARP, C, CPP, RUST, GO, ANDROID, IOS, WEB, SHELL, OTHER = (
	"python", "node", "java", "kotlin", "csharp", "c", "cpp", "rust", "go", "android", "ios", "web", "shell", "other")
NAMES = {
	PYTHON: "Python", NODE: "JavaScript for Node.js", JAVA: "Java", KOTLIN: "Kotlin", CSHARP: "C#", C: "C", CPP: "C++", RUST: "Rust", GO: "Go", ANDROID: "Java, as an Android app",
	IOS: "an app for iPhone or iPad", WEB: "a web page", SHELL: "PowerShell"}
# Languages VisionClaw has no download for: used where their program is here. (what the words say, the program, the name said)
OTHERS = (
	(r"ruby", "ruby", "Ruby"), (r"php", "php", "PHP"), (r"perl", "perl", "Perl"), (r"lua", "lua", "Lua"), (r"swift", "swift", "Swift"), (r"zig", "zig", "Zig"), (r"haskell", "ghc", "Haskell"),
	(r"pascal|delphi", "fpc", "Pascal"), (r"fortran", "gfortran", "Fortran"), (r"cobol", "cobc", "COBOL"), (r"julia", "julia", "Julia"), (r"dart|flutter", "dart", "Dart"), (r"elixir", "elixir", "Elixir"),
	(r"erlang", "erl", "Erlang"), (r"scala", "scala", "Scala"), (r"lisp|scheme|racket", "racket", "Racket"), (r"ocaml", "ocaml", "OCaml"), (r"nim", "nim", "Nim"), (r"kotlin", "kotlinc", "Kotlin"))

# --- What the words say ---

# Source files that can be built into a finished program, and the language each belongs to.
COMPILED = {".c": C, ".cc": CPP, ".cpp": CPP, ".cxx": CPP, ".cs": CSHARP, ".rs": RUST, ".go": GO, ".java": JAVA, ".kt": KOTLIN, ".py": PYTHON, ".pyw": PYTHON, ".js": NODE, ".ts": NODE, ".zig": OTHER, ".pas": OTHER}
_BY_ENDING = {".zig": "Zig", ".pas": "Pascal"}


def ofFiles(names):
	"""[the language, its name] most of a project's source files are in, or None. names: the files, as paths."""
	count = {}
	for name in names:
		ending = os.path.splitext(name)[1].lower()
		if ending in COMPILED:
			key = (COMPILED[ending], _BY_ENDING.get(ending) or NAMES[COMPILED[ending]])
			count[key] = count.get(key, 0) + 1
	if not count:
		return None
	if any(os.path.basename(name).lower() == "androidmanifest.xml" for name in names):
		return [ANDROID, NAMES[ANDROID]]
	return list(max(count, key=count.get))


_BEFORE = r"(?:in|using|use|with|to|into)\s+(?:plain |pure |modern |the )?"
_AFTER = r"\s+(?:program|app|application|game|script|tool|code|utility|project|library|class|function|console)\b"


def _said(names):
	return re.compile(rf"\b{_BEFORE}(?:{names})(?![\w+#])|\b(?:{names})(?![+#]){_AFTER}|\b(?:{names}) (?:language|programming)\b", re.IGNORECASE)


_NAMED = (
	(IOS, re.compile(r"\b(?:iphone|ipad|ios|apple watch)\b", re.IGNORECASE)),
	(ANDROID, re.compile(r"\bandroid\b(?=.*\b(?:apps?|application|game|widget|program|project)\b)|\bapps?\b.*\b(?:for|on) (?:my |an? |the )?android\b|\bapk\b", re.IGNORECASE)),
	(CPP, re.compile(r"\bc ?(?:\+\+|plus ?plus)|\bcpp\b", re.IGNORECASE)),
	(CSHARP, re.compile(r"\bc ?(?:#|sharp)(?!\w)|\b(?:dot ?net|\.net|wpf|winforms|windows forms)\b", re.IGNORECASE)),
	(NODE, re.compile(r"\bnode(?:\.?js)?\b(?= (?:program|app|script|tool|server|project))|\b(?:in|using|with|for) node(?:\.?js)?\b|\bnode\.js\b|\b(?:type ?script|java ?script|js)(?=" + _AFTER + r")|\b" + _BEFORE + r"(?:type ?script|java ?script|js)\b", re.IGNORECASE)),
	(PYTHON, re.compile(r"\bpython3?\b", re.IGNORECASE)),
	(JAVA, _said("java")),
	(KOTLIN, re.compile(r"\bkotlin\b", re.IGNORECASE)),
	(RUST, _said("rust")),
	(GO, re.compile(r"\bgo ?lang\b|\b(?:in|using) go\b(?!\s+(?:to|on|back|away|for))|\bgo (?:program|app|code|project)\b", re.IGNORECASE)),
	(C, re.compile(r"\b(?:in|using|with|to|into) (?:plain |ansi )?c\b(?![\w+#'-]| (?:sharp|plus|major|minor|drive))|\bc (?:program|code|project|compiler)\b", re.IGNORECASE)),
	(SHELL, re.compile(r"\bpower ?shell\b|\bbatch file\b", re.IGNORECASE)),
	(WEB, re.compile(r"\b(?:web ?page|web ?site|html|web ?app|in (?:the|a|my) browser)\b", re.IGNORECASE)),
)


def named(text):
	"""(the language the words ask for, its name as it is said), or ("", "") where they name none."""
	words = " ".join(str(text or "").split())
	# "from Java to Rust", "my C program in Python": what it is to become counts.
	into = re.search(r"\b(?:to|into|in)\s+([\w+#. ]{1,20}?)\s*(?:instead)?$", words)
	for part in ([into.group(0)] if into else []) + [words]:
		for ident, pattern in _NAMED:
			if pattern.search(part):
				return ident, NAMES[ident]
		for says, _program, name in OTHERS:
			if _said(says).search(part):
				return OTHER, name
	return "", ""


def _mention(text):
	"""Where the words name a language: (start, end, whether a word such as "in" leads to it, the word for a program after it), or None."""
	words = str(text or "")
	ident, name = named(words)
	if not ident:
		return None
	patterns = [pattern for found, pattern in _NAMED if found == ident] if ident != OTHER else [_said(says) for says, _program, said in OTHERS if said == name]
	found = next((match for match in (pattern.search(words) for pattern in patterns) if match), None)
	if found is None:
		return None
	start, end = found.span()
	after = re.search(_AFTER + "$", words[start:end], re.IGNORECASE)
	if after:
		end = start + after.start()
	before = re.search(r"(?:\b(?:written|coded|made)\s+)?\b" + _BEFORE + "$", words[:start], re.IGNORECASE)
	inside = re.match(_BEFORE, words[start:end], re.IGNORECASE)
	return (before.start() if before else start), end, bool(before or inside)


def instead(text, name):
	"""The words with another language in place of the one they name: what a model is told where the user chose another one. Found inside
	NVDA on 2026-12-22: told "in Go" and, further down, that Python was chosen, Qwen3 14B wrote Go."""
	place = _mention(text)
	if place is None:
		return str(text or "")
	return text[:place[0]] + ("in " if place[2] else "") + name + text[place[1]:]


def without(text):
	"""The words without the language they name, for a project's name."""
	place = _mention(text)
	return str(text or "") if place is None else " ".join((text[:place[0]] + " " + text[place[1]:]).split())


# What a finished program that is put on a computer by itself is called: for the words of claw/goose.py and claw/building.py.
INSTALLER = r"(?:installers?|setup(?:\s+(?:program|file|wizard))?|install(?:ation)?\s+(?:program|file|package|wizard)|msi)"

# --- What may be downloaded ---

PACKAGES = {
	NODE: {"id": "node", "name": "Node.js", "source": "OpenJS.NodeJS.LTS", "version": "26.15.1", "publisher": "the OpenJS Foundation", "licence": "the MIT License", "size": 36802560,
		"url": "https://nodejs.org/dist/v26.15.1/node-v26.15.1-x64.msi", "sha256": "23756b66f3818ec4a8eeb205eb7088c9559b126444cb1f63351bbe9dce78ff82", "scope": "", "why": "It runs programs written in JavaScript and TypeScript."},
	JAVA: {"id": "java", "name": "Microsoft's build of OpenJDK 21", "source": "Microsoft.OpenJDK.21", "version": "21.0.13.103", "publisher": "Microsoft",
		"licence": "the GNU General Public License, version 2, with the Classpath Exception", "size": 180072448, "url": "https://aka.ms/download-jdk/microsoft-jdk-21.0.13.1-1-windows-x64.msi",
		"sha256": "31ac22ac46b5f64266a5e09903d678093db3a2942d057413ce18cbdac46aafdc", "scope": "", "why": "It turns Java into programs and runs them."},
	GO: {"id": "go", "name": "Go", "source": "GoLang.Go", "version": "1.27.5", "publisher": "the Go project at go.dev", "licence": "the BSD 3-Clause License", "size": 66338816,
		"url": "https://go.dev/dl/go1.27.5.windows-amd64.msi", "sha256": "aa4ca18ae9a33bf7b2ef598cd761df627b8b20f1eca38b9e45ea57e65fd3d164", "scope": "", "why": "It turns Go into programs."},
	CSHARP: {"id": "dotnet", "name": "Microsoft's .NET 10 kit", "source": "Microsoft.DotNet.SDK.10", "version": "10.0.405", "publisher": "Microsoft", "licence": "the MIT License", "size": 218404272,
		"url": "https://download.microsoft.com/download/d871daa4-5ee4-453a-b150-5375c0598960/2545a28a-0af9-4340-b2a6-b48af4523d7e/dotnet-sdk-10.0.405-win-x64.exe",
		"sha256": "b639ee719d2131c4fcf14b6a23113274ea77dc314b6067ecfe605628bdc64047", "scope": "", "why": "It turns today's C# into programs."},
	RUST: {"id": "rust", "name": "Rust's installer, rustup", "source": "Rustlang.Rustup", "version": "1.29.3", "publisher": "the Rust project", "licence": "the Apache License 2.0 or the MIT License", "size": 12839424,
		"url": "https://static.rust-lang.org/rustup/archive/1.29.3/x86_64-pc-windows-msvc/rustup-init.exe", "sha256": "38027d51d69a5d05493627a0634dbea52d6cd793c8f072d2373d3f4163eec7db", "scope": "",
		"why": "It then fetches Rust's compiler from static.rust-lang.org, several hundred MB more."},
	C: {"id": "llvm-mingw", "name": "LLVM-MinGW", "source": "MartinStorsjo.LLVM-MinGW.UCRT", "version": "23.1.8-20261215", "publisher": "Martin Storsj\u00f6", "licence": "the ISC License", "size": 190743735,
		"url": "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-x86_64.zip",
		"sha256": "3a8a99a53ba23f48e8f9c41214e3170a97aeb1b0b7d9dd2eb4e2c514669a2797", "scope": "", "why": "It turns C and C++ into programs."},
	"adb": {"id": "adb", "name": "Android's platform tools, with adb", "source": "Google.PlatformTools", "version": "37.0.4", "publisher": "Google", "licence": "the Apache License 2.0", "size": 8186951,
		"url": "https://dl.google.com/android/repository/platform-tools_r37.0.4-win.zip", "sha256": "03970b47fa3fa4115287c1ed1a47226bbee4d7af467abf42b31ddcdbac02722a", "scope": "",
		"why": "They let this computer talk to an Android phone."},
}
PACKAGES[CPP] = PACKAGES[C]
if host.LINUX:
	# As nixpkgs has them (onlinux/nixtools.py).
	PACKAGES[JAVA]["name"] = "OpenJDK 21"
	PACKAGES[RUST].update(name="Rust", why="It turns Rust into programs.")
	PACKAGES[C]["name"] = "Clang"
# The program that shows that a language's package is here.
PROGRAMS = {NODE: "node", JAVA: "javac", GO: "go", CSHARP: "dotnet", RUST: "cargo", C: "clang", CPP: "clang"}
# Google's own packages for building an Android app: size and SHA-1 as Google's list gives them.
ANDROID_HOST = "dl.google.com"
ANDROID_LIST = "https://dl.google.com/android/repository/repository2-3.xml"
ANDROID_API, ANDROID_LEAST = 36, 24
ANDROID_PARTS = (
	{"id": "platform", "name": "Android's platform 36", "file": "platform-36_r02.zip", "size": 65878410, "sha1": "2c1a80dd4d9f7d0e6dd336ec603d9b5c55a6f576", "holds": "android.jar"},
	{"id": "build-tools", "name": "Android's build tools 36", "file": "build-tools_r36_windows.zip", "size": 58699878, "sha1": "f16ccffd34de8790dede813a6c7d8e2c11a27b50", "holds": "aapt2.exe"},
)
if host.LINUX:
	from ..onlinux import android as _android
	ANDROID_PARTS = (ANDROID_PARTS[0], _android.BUILD_TOOLS)
ANDROID_BUILD = _android.SCRIPT if host.LINUX else "build.cmd"
ANDROID_LICENCE = "android-sdk-license"
ANDROID_MB = 120


def androidQuestion(javaToo, where):
	return "\n".join((
		"Get what builds an Android app? " + ("Java comes first, with a question of its own. Then " if javaToo else "") + f"VisionClaw downloads two packages of Google's, Android's platform 36 and build tools 36, about "
		f"{ANDROID_MB} MB together, from {ANDROID_HOST}, and checks each against the checksum in Google's own list.",
		f"They are unpacked into VisionClaw's own folder, {where}. Nothing is installed and no setting of Windows changes. To remove them, delete that folder.",
		"They are under Google's Android Software Development Kit License Agreement, which only you can accept. Choose \"Read the licence\" to have the whole text, or accept it here."))


ACCEPT, READ, NO = "I accept Google's licence, download them", "Read the licence", "No"


def licenceText(xml, ident=ANDROID_LICENCE):
	"""The licence as Google's list holds it, whole, or ""."""
	found = re.search(rf"<license id=\"{re.escape(ident)}\"[^>]*>(.*?)</license>", str(xml or ""), re.DOTALL)
	if not found:
		return ""
	import html
	return html.unescape(found.group(1)).strip()


# --- What is here ---

class Kit:
	"""What builds and runs a language here. ident, name: the language. says: what Goose is told, in plain sentences; path: folders put before the
	PATH of Goose's commands; env: more of its environment; what: for the user, in a few words."""

	__slots__ = ("ident", "name", "says", "path", "env", "what", "files")

	def __init__(self, ident, name, says, what, path=(), env=None, files=None):
		self.ident, self.name, self.says, self.what, self.path, self.env, self.files = ident, name, says, what, tuple(path), dict(env or {}), dict(files or {})


# Where installers put these programs, for the time until Windows' new PATH reaches NVDA; {programs} and the like are filled in by plain code.
PLACES = {
	"node": (r"{programs}\nodejs",), "npm": (r"{programs}\nodejs",), "npx": (r"{programs}\nodejs",), "rustup": (r"{home}\.cargo\bin",),
	"java": (r"{programs}\Microsoft\jdk-*\bin", r"{programs}\Java\jdk*\bin", r"{programs}\Eclipse Adoptium\jdk-*\bin"), "go": (r"{programs}\Go\bin",), "dotnet": (r"{programs}\dotnet",), "cargo": (r"{home}\.cargo\bin",), "rustc": (r"{home}\.cargo\bin",),
	"javac": (r"{programs}\Microsoft\jdk-*\bin", r"{programs}\Java\jdk*\bin", r"{programs}\Eclipse Adoptium\jdk-*\bin"),
	"clang": (r"{local}\Microsoft\WinGet\Packages\MartinStorsjo.LLVM-MinGW*\*\bin", r"{programs}\LLVM\bin"),
	"adb": (r"{local}\Microsoft\WinGet\Packages\Google.PlatformTools*\platform-tools", r"{local}\Android\Sdk\platform-tools"),
	"fastboot": (r"{local}\Microsoft\WinGet\Packages\Google.PlatformTools*\platform-tools", r"{local}\Android\Sdk\platform-tools"),
	"csc": (r"{windows}\Microsoft.NET\Framework64\v4.0.30319",),
}


def places(program, environ):
	"""The folder patterns a program may lie in besides the PATH."""
	parts = {"programs": environ.get("ProgramFiles", ""), "home": environ.get("USERPROFILE", ""), "local": environ.get("LOCALAPPDATA", ""), "windows": environ.get("SystemRoot", "")}
	return [pattern.format(**parts) for pattern in PLACES.get(program, ()) if parts[re.search(r"{(\w+)}", pattern).group(1)]]


# Python: what the program really needs and is not here is imported all the same, and VisionClaw gets it after a question (claw/libraries.py; the owner, 2026-12-24).
_PYTHON_ALWAYS = (
	" Use what comes with Python and what you are told is here already. Where the program really needs a library that is not here, import it as usual and never install anything yourself: "
	"VisionClaw sees it, asks the person, and installs it before the program is built. An error that such a library is missing is then no fault of the program: leave the import as it is. "
	"Build it, run it and correct what fails before you stop; one with a window you do not run, because VisionClaw starts it itself afterwards.")
_ALWAYS = (
	" Use only what comes with the language and what you are told is here already: no packages from the internet, because this computer works offline. Build it, run it and correct what fails before you stop; "
	"one with a window you do not run, because VisionClaw starts it itself afterwards.")


if host.LINUX:
	_PYTHON_ALWAYS = _ALWAYS


def kit(ident, name, look, sdks=lambda: False, compiler=lambda: None, android=lambda: None):
	"""The Kit for a language, or None where something it needs is missing. look(program): the program's path or None; sdks(): whether .NET has a kit
	and not only its runtime; compiler(): (folder of cl, its environment) of Microsoft's C++ tools, or None; android(): the folder with android.jar and the folder with
	aapt2.exe, or None."""
	if ident in (WEB, SHELL):
		return Kit(ident, name, "", name)
	if ident == PYTHON:
		path = look("python") or look("py")
		return Kit(ident, name, f"Write it in Python. Python is started with the word {'python3' if host.LINUX else 'python' if look('python') else 'py'}." + _PYTHON_ALWAYS, "Python") if path else None
	if ident == NODE:
		path = look("node")
		return Kit(ident, name, "Write it in JavaScript for Node.js. A program is run with node and its file's name; node runs a .ts file too." + _ALWAYS, "Node.js", [os.path.dirname(path)]) if path else None
	if ident == JAVA:
		path = look("javac")
		return Kit(ident, name, "Write it in Java, in the folder src. Build it with javac -encoding UTF-8 -d build and the source files; run it with java -cp build and the main class. A window is made with Swing, "
			"whose standard controls a screen reader reads." + _ALWAYS, "Java", [os.path.dirname(path)]) if path else None
	if ident == GO:
		path = look("go")
		return Kit(ident, name, "Write it in Go. Begin with go mod init and one word, build with go build, and run the program that comes of it." + _ALWAYS, "Go", [os.path.dirname(path)], {"GOFLAGS": "-mod=mod", "GOPROXY": "off"}) if path else None
	if ident == RUST:
		path = look("cargo")
		return Kit(ident, name, "Write it in Rust. Begin with cargo init in this folder, build with cargo build and run with cargo run. Name no crates in Cargo.toml: they would have to be downloaded." + _ALWAYS,
			"Rust", [os.path.dirname(path)], {"CARGO_NET_OFFLINE": "true"}) if path else None
	if ident == CSHARP:
		path = look("dotnet")
		if path and sdks():
			return Kit(ident, name, "Write it in C# for .NET. Begin with dotnet new console, or dotnet new winforms where it has a window, build with dotnet build and run with dotnet run. Name no NuGet packages." + _ALWAYS,
				"the .NET kit", [os.path.dirname(path)], {"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"})
		return None
	if ident in (C, CPP):
		word = "C++" if ident == CPP else "C"
		found = compiler()
		if found:
			folder, env = found
			return Kit(ident, name, f"Write it in {word}. Microsoft's compiler is ready to use: build with cl /nologo /W3 /utf-8{' /EHsc /std:c++17' if ident == CPP else ''} and the source files; the program that comes of it ends in .exe." + _ALWAYS,
				"Microsoft's C and C++ compiler", [folder], env)
		for program, plus in (("clang", "clang++"), ("gcc", "g++")):
			path = look(program)
			if path:
				return Kit(ident, name, f"Write it in {word}. Build with {plus if ident == CPP else program} {'-O2 -Wall -o and a name' if host.LINUX else '-O2 -Wall -static -o and a name that ends in .exe'}, and the source files." + _ALWAYS, program, [os.path.dirname(path)])
		return None
	if ident == ANDROID:
		javac, parts = look("javac"), android()
		if not javac or not parts:
			return None
		return Kit(ident, name, (_android.said(ANDROID_SAYS) if host.LINUX else ANDROID_SAYS) + _ALWAYS, "Java and Google's build tools", [os.path.dirname(javac)], files=androidFiles(os.path.dirname(javac), parts[0], parts[1]))
	if ident in (OTHER, KOTLIN):
		program = next((item[1] for item in OTHERS if item[2] == name), "")
		path = look(program) if program else None
		return Kit(ident, name, f"Write it in {name}. The program {program} is on this computer." + _ALWAYS, name, [os.path.dirname(path)]) if path else None
	return None


def windowsCsharp(look):
	"""The C# compiler that comes with every Windows, for C# as it was in version 5."""
	path = look("csc")
	return Kit(CSHARP, NAMES[CSHARP], "Write it in C#, but only as the language was in version 5, because the compiler that comes with Windows knows no more: no string interpolation with a dollar sign, no expression-bodied members, no null-conditional "
		"operator, no tuples. Build with csc /nologo /out: and a name that ends in .exe, and the source files; add /target:winexe where it has a window, which is made with Windows Forms." + _ALWAYS,
		"the C# compiler that comes with Windows", [os.path.dirname(path)]) if path else None


# --- Android ---

ANDROID_SAYS = (
	"This is an Android app, written in Java without Gradle and without AndroidX or any other library: only what the Android platform itself has (android.app.Activity, android.widget). The folder already holds "
	"AndroidManifest.xml, src, res and build.cmd, which VisionClaw wrote; do not change build.cmd. The first activity is MainActivity in the package that the manifest names. Give every control a text or an "
	"android:contentDescription, so that TalkBack, the screen reader of the phone, says it. Build it with .\\build.cmd, which says each step and ends with the finished file build\\app.apk; correct what it reports until it does. "
	"It cannot be run on this computer; do not look for an emulator.")


def androidFiles(java, jar, tools):
	"""What plain code writes into the folder of an Android app: {file: text}, where it is not there yet. java: the folder of javac; jar: android.jar; tools: the folder of aapt2.exe."""
	return {
		"AndroidManifest.xml": (
			"<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<manifest xmlns:android=\"http://schemas.android.com/apk/res/android\" package=\"app.mine\" android:versionCode=\"1\" android:versionName=\"1.0\">\n"
			f"\t<uses-sdk android:minSdkVersion=\"{ANDROID_LEAST}\" android:targetSdkVersion=\"{ANDROID_API}\"/>\n"
			"\t<application android:label=\"@string/app_name\" android:theme=\"@android:style/Theme.Material.Light\">\n"
			"\t\t<activity android:name=\".MainActivity\" android:exported=\"true\">\n\t\t\t<intent-filter>\n\t\t\t\t<action android:name=\"android.intent.action.MAIN\"/>\n"
			"\t\t\t\t<category android:name=\"android.intent.category.LAUNCHER\"/>\n\t\t\t</intent-filter>\n\t\t</activity>\n\t</application>\n</manifest>\n"),
		"res/values/strings.xml": "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<resources>\n\t<string name=\"app_name\">My app</string>\n</resources>\n",
		"src/app/mine/MainActivity.java": (
			"package app.mine;\n\nimport android.app.Activity;\nimport android.os.Bundle;\nimport android.widget.TextView;\n\npublic class MainActivity extends Activity {\n\t@Override\n"
			"\tprotected void onCreate(Bundle state) {\n\t\tsuper.onCreate(state);\n\t\tTextView text = new TextView(this);\n\t\ttext.setText(R.string.app_name);\n\t\tsetContentView(text);\n\t}\n}\n"),
		ANDROID_BUILD: buildScript(java, jar, tools)}


def buildScript(java, jar, tools):
	"""The build of an Android app as a batch file: a fixed text with three places plain code found. Each step is said, and the first that fails ends it."""
	if host.LINUX:
		return _android.script(java, jar, tools, ANDROID_LEAST, ANDROID_API)
	return "\r\n".join((
		"@echo off", "rem Written by VisionClaw. It builds this Android app without Gradle and without the internet.", "setlocal EnableDelayedExpansion", "cd /d \"%~dp0\"",
		f"set \"JAVA={java}\"", f"set \"PLATFORM={jar}\"", f"set \"TOOLS={tools}\"",
		"if exist build rmdir /s /q build", "mkdir build\\gen build\\classes",
		"echo Step 1 of 6: the resources.", "\"%TOOLS%\\aapt2.exe\" compile --dir res -o build\\res.zip || goto failed",
		f"\"%TOOLS%\\aapt2.exe\" link -I \"%PLATFORM%\" --manifest AndroidManifest.xml --java build\\gen --min-sdk-version {ANDROID_LEAST} --target-sdk-version {ANDROID_API} -o build\\raw.apk build\\res.zip || goto failed",
		"echo Step 2 of 6: the Java files.", "(for /r src %%f in (*.java) do @(set \"p=%%f\"& echo \"!p:\\=/!\")) > build\\sources.txt", "(for /r build\\gen %%f in (*.java) do @(set \"p=%%f\"& echo \"!p:\\=/!\")) >> build\\sources.txt",
		"\"%JAVA%\\javac.exe\" -encoding UTF-8 -source 17 -target 17 -Xlint:-options -classpath \"%PLATFORM%\" -d build\\classes @build\\sources.txt || goto failed",
		"echo Step 3 of 6: the code for the phone.", "\"%JAVA%\\jar.exe\" cf build\\classes.jar -C build\\classes . || goto failed",
		f"\"%JAVA%\\java.exe\" -cp \"%TOOLS%\\lib\\d8.jar\" com.android.tools.r8.D8 --lib \"%PLATFORM%\" --min-api {ANDROID_LEAST} --output build build\\classes.jar || goto failed",
		"echo Step 4 of 6: put together.", "\"%JAVA%\\jar.exe\" uf build\\raw.apk -C build classes.dex || goto failed", "\"%TOOLS%\\zipalign.exe\" -f 4 build\\raw.apk build\\aligned.apk || goto failed",
		"echo Step 5 of 6: a key of its own for trying it, made once.",
		"if not exist debug.keystore \"%JAVA%\\keytool.exe\" -genkeypair -keystore debug.keystore -storepass android -keypass android -alias debug -keyalg RSA -keysize 2048 -validity 10000 -dname \"CN=Debug\" || goto failed",
		"echo Step 6 of 6: signed.", "\"%JAVA%\\java.exe\" -jar \"%TOOLS%\\lib\\apksigner.jar\" sign --ks debug.keystore --ks-pass pass:android --out build\\app.apk build\\aligned.apk || goto failed",
		"del /q build\\raw.apk build\\aligned.apk 2>nul", "echo Built: build\\app.apk", "exit /b 0", ":failed", "echo The build stopped at this step.", "exit /b 1", ""))


# --- iPhone and iPad ---

IPHONE_SAYS = (
	"This is an app for iPhone and iPad, written in Swift with SwiftUI and with nothing but what Apple's own system has. It is built on a Mac and not on this computer, so do not try to build or run it: read your files again carefully instead. "
	"Put every Swift file into one folder with the app's name; the first is the one with @main. Write a file README.md that says in plain sentences how the app is made on the Mac: in Xcode a new project of the kind App with the same name, "
	"then these files in place of the ones it made, then Run.")


def onMac(folder):
	"""Said after an app for iPhone was written: what is missing, and where it goes on."""
	return (
		f"The app for iPhone is written in Swift, in the folder {folder}. It is no finished app yet: only a Mac with Apple's Xcode can build it, so VisionClaw could not try it with VoiceOver. Copy the folder to the Mac; "
		"the file README.md in it says in plain words what to do there.")


def onPhone(folder):
	"""Said after an Android app was built: how it gets on the phone."""
	apk = os.path.join(folder, "build", "app.apk")
	return f"The app is built, in {apk}. To put it on your phone, connect the phone by USB with USB debugging turned on, and say: adb install -r \"{apk}\"."


# --- What is asked and said where something is missing ---

IN_SWIFT = "Write the app; it is built on a Mac later"
GET, OLDER, IN_PYTHON, ANYWAY, AS_PAGE, STOP = "Download it and go on", "Use the C# compiler that comes with Windows", "Write it in Python instead", "Write it all the same; it cannot be tried here", "Make it a web page", "Stop"


def missing(ident, name, older=False, python=True):
	"""(the question, its answers) where what builds a language is not on this computer. older: Windows' own C# compiler is here."""
	if ident == IOS:
		return (
			"An app for iPhone or iPad can be written here, but only a Mac can build the finished app, so it cannot be tried on this computer. A web page is ready at once and works on a phone too. What do you want?",
			[IN_SWIFT, AS_PAGE] + ([IN_PYTHON] if python else []) + [STOP])
	package = PACKAGES.get(ident) or (PACKAGES[JAVA] if ident == ANDROID else None)
	needs = "An Android app needs Java and two packages of Google's to be built" if ident == ANDROID else f"A program in {name} needs a tool that builds and runs it"
	what = (f"{needs}, and that is not all on this computer." if ident == ANDROID else f"{needs}, and it is not on this computer.") + (
		f" VisionClaw can download {package['name']}, with a question first that says what it is." if package and ident != ANDROID else " VisionClaw can download them, with a question first that says what they are." if ident == ANDROID else
		f" VisionClaw has no download for {name}.")
	return what + " What do you want?", ([GET] if package else []) + ([OLDER] if older else []) + ([IN_PYTHON] if python else []) + [ANYWAY, STOP]


def packageQuestion(package):
	return "\n".join((
		f"Install {package['name']}, version {package['version']}? {package['why']}",
		f"Windows' own package manager, winget, fetches it from {package['publisher']}, {package['size'] / 1048576:.0f} MB, and checks it against the checksum in its list. It is free, under {package['licence']}.",
		"It is installed on this computer, takes more room there than the download, and may add its folder to the PATH. Windows may ask for permission. To remove it later: Windows Settings, Apps, Installed apps."))


def untried(name):
	return f"Write it in {name}. What builds and runs {name} is not on this computer, so do not try to build or run it: read your files again carefully instead, and say at the end that it was not tried."


def overview(found):
	"""Which languages programs can be written in here. found: [(name, what of it is here or "")]."""
	here = [f"{name}, with {what}" if what and what != name else name for name, what in found if what]
	gone = [name for name, what in found if not what]
	return ("Programs can be written, built and tried here in " + "; ".join(here) + "; and as web pages. " if here else "Programs can be written as web pages here. ") + (
		"For " + ", ".join(gone[:-1]) + (" and " if len(gone) > 1 else "") + gone[-1] + " something is missing; ask for a program in that language, and VisionClaw offers to download it." if gone else "")


# --- An NVDA add-on for Goose ---

def addonTask(file, purpose, rules, facts="", notes="", key="", user=""):
	"""What Goose is asked for an NVDA add-on. rules: what every small add-on keeps to (microaddons.rules)."""
	return "\n".join(part for part in (
		f"Write one small add-on for the NVDA screen reader: the single Python file {file} in this folder, and nothing else. It does this: {purpose}",
		rules, user,
		f"Where the request names no key and the add-on needs one, use {key}." if key else "",
		f"What is known:\n{facts}" if facts else "", f"Notes about NVDA that may help:\n{notes}" if notes else "",
		"NVDA's modules are only there inside NVDA, so do not try to run or import the file. Read it again when it is written, and stop when it does what was asked. "
		"VisionClaw checks it then and turns it on in NVDA; do not install or package anything.") if part)


def addonChange(file, purpose, said, rules, facts="", notes="", user=""):
	"""What Goose is asked where an NVDA add-on that is there already is to be corrected or changed. said: what the user wants or what went wrong."""
	return "\n".join(part for part in (
		f"The single Python file {file} in this folder is a small add-on for the NVDA screen reader. It does this: {purpose}", f"Change it so: {said}", "Read the file first. Change only what that needs, and leave everything else in it as it is.",
		rules, user, f"What is known:\n{facts}" if facts else "", f"Notes about NVDA that may help:\n{notes}" if notes else "",
		"NVDA's modules are only there inside NVDA, so do not try to run or import the file. Read it again when it is changed, and stop then. VisionClaw checks it and turns it on in NVDA; do not install or package anything.") if part)


def addonAgain(file, problems):
	return f"VisionClaw checked {file}. This must be corrected in the file, and nothing else changed: " + " ".join(str(problem) for problem in problems[:4])


# --- A finished program of what is there already ---

def compileTask(ident, name):
	"""What Goose is asked where the user wants a program compiled; they say no more than that."""
	how = {
		PYTHON: "Make one .exe of it with PyInstaller: python -m PyInstaller --onefile, and --windowed where it only has windows. Where PyInstaller is not on this computer, install it with "
			"python -m pip install pyinstaller; the person is asked first. If they say no, stop and say that a Python program needs PyInstaller to become an .exe.",
		NODE: "Make one .exe of it with Node.js's own single executable applications, as far as this version of Node.js can without a download; if it cannot, say so and stop.",
		JAVA: "Build it, make a .jar file that starts by itself with jar --create --main-class, and then a Windows program of it with jpackage --type app-image in the folder dist.",
		RUST: "Build it with cargo build --release.", GO: "Build it with go build -o and a name that ends in .exe.",
		CSHARP: "Build one .exe of it that needs nothing else, where this computer's tools can do that without a download; else the usual build.",
		ANDROID: "Build it with .\\build.cmd.",
	}.get(ident, "Build it as an .exe, made for speed, with nothing beside it that it needs.")
	return (
		f"Compile the program in this folder into a finished one that can be started by itself. It is written in {name}. {how} Correct in the source only what keeps it from being built, and change nothing it does. "
		"Go on until it is built, then look that the finished file is there, and say in one sentence which file it is.")


def finished(path):
	"""Said after a program was built. path: the finished file."""
	return f"The finished program is {path}."
