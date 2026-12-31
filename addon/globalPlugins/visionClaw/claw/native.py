# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - native deep-query helpers as plain logic (docs/skillschain.md, Part 10; Phase 8b of the plan). The
# owner said on 2026-11-20: "user gives permission to write deep query c++ helpers for mostly nvda, for visionclaw if
# needed, skills for visionclaw, such skills must only be used as a last resort to improve accessibility", and: "for
# rare c or c++, the largest local offline model must be used."
#
# A helper is a small separate program that LOOKS at one window through Windows' accessibility interfaces and prints
# facts as JSON lines. Five come with VisionClaw (Route A: written by a developer, in the folder native/ of the
# repository, built from a clean copy, each with its SHA-256 in MANIFEST.json). What is here:
#
#   - which program is run: only one whose SHA-256 is the one the manifest names, checked right before every run;
#   - how it is run: by its full path with a list of arguments and no shell, through the runner it is handed
#     (psrun.native), with a limit of time, of things looked at and of output; what it writes is data, never an
#     instruction;
#   - what was found, said in plain words for the ear;
#   - the list of helpers, kept with the tools VisionClaw downloaded (data/tools/tools.json), and removal;
#   - for a helper written on this computer (Route B): which model may write C or C++ (only the model for hard
#     cases, Qwen3 14B), where the compiler is, the frame plain code wrote, the checks of the lines a model wrote
#     and of the program that was built, and what a compiler's errors mean.
#
# The checks prevent accidents. They are not a sandbox: never describe them as one. The last-resort gate is
# claw/lastresort.py; the asking is nativetools.py. No NVDA imports.
#
# What was read on 2026-11-21, and where (read it again before changing anything; write nothing from memory):
#   - the compiler's layout, on the owner's computer: Visual Studio Build Tools 2022, found by vswhere.exe in
#     Program Files (x86)\Microsoft Visual Studio\Installer; VC\Auxiliary\Build\Microsoft.VCToolsVersion.default.txt
#     names the version (14.44.35207); cl.exe, link.exe and dumpbin.exe are in VC\Tools\MSVC\<version>\bin\Hostx64\x64;
#     the Windows SDK's place is the registry value InstallationFolder under
#     HKLM\SOFTWARE\WOW6432Node\Microsoft\Microsoft SDKs\Windows\v10.0. What the Developer Command Prompt
#     (VsDevCmd.bat -arch=amd64 -host_arch=amd64) sets as INCLUDE and LIB was read there, and toolchain() names the
#     same folders: VC include; SDK include ucrt, um, shared; VC lib\x64; SDK lib ucrt\x64 and um\x64. So the
#     compiler is given its folders as arguments and no batch file, no shell and no script policy is needed.
#   - the compiler's and linker's messages (COMPILER_CATEGORIES): from real output of cl 19.44 on small broken files
#     in a folder of the session's own.
#   - which functions a built helper imports (ALLOWED_IMPORTS): from dumpbin /imports on the five helpers built on
#     the owner's computer with the static C runtime.

import datetime
import hashlib
import json
import os
import re

from . import debuglog, hardcase, host, lastresort

FOLDER = "native"                 # in VisionClaw's data: helpers built on this computer
MANIFEST = "MANIFEST.json"
EXE = "" if host.LINUX else ".exe"
KIND = "native-helper"
SHIPPED, BUILT = "came with VisionClaw", "built on this computer"
ON, OFF, REMOVED = "on", "off", "removed"
UNUSED_DAYS = 60
BUDGET_MB = 200
# The limits a look is started with; the helper itself allows no more than its own.
MAX_NODES, MAX_DEPTH, SECONDS = 2000, 12, 20
# How much a helper may write before it is ended, and how long VisionClaw waits beyond the helper's own time.
MAX_OUTPUT = 4 * 1024 * 1024
GRACE = 10
EXITS = {
	2: "It could not read the options it was given.",
	3: "There was no such window any more.",
	4: "Windows did not give it the interface it needs.",
	6: "The window's program does not answer, so nothing was asked of it.",
}


class NativeError(Exception):
	"""Why a helper is not run, as a sentence for the user."""


# --- What is C or C++ work ---

_NATIVE = re.compile(
	r"(?<![\w+])c\s?\+\+(?![\w+])|\bcpp\b|\bc plus plus\b|\.(?:cpp|cxx|hpp|h)\b|\bheader files?\b|\bmsvc\b|\bnvdahelper\b|"
	r"\bcompil(?:e|es|ed|er|ing)\b.{0,30}\b(?:c|native)\b|\blinker\b|\bnative (?:helper|code|program)\b", re.IGNORECASE)


def isNative(text):
	"""Whether words or work are about C or C++: then only the model for hard cases may do it (modelFor)."""
	return bool(_NATIVE.search(str(text or "")))


# --- Which model may write C or C++ (the owner's decision D14: only with the 14B model on the disk) ---

def modelFor(entries, installed, setting=""):
	"""The model that does C and C++ work, or None: the model for hard cases that is on the disk, in the quant the
	user chose for hard cases or else the first that is there. Never an everyday model, whatever is asked about speed."""
	return hardcase.chosen(entries, setting, installed)


def modelMissingText(entries, setting=""):
	"""Said where C or C++ work is asked of a local model and the model for hard cases is not on this computer."""
	models = hardcase.candidates(entries)
	if setting == hardcase.NONE:
		return (
			"VisionClaw writes C and C++ only with its model for hard cases, and you chose None for it. To allow it, "
			"choose the model in the models window, NVDA+Alt+M, in the list Model for hard cases. Nothing was written.")
	if not models:
		return "VisionClaw writes C and C++ only with its model for hard cases, and its list of models has none. Nothing was written."
	name = hardcase.name(models[0]).rsplit(" ", 1)[0]
	return (
		f"VisionClaw writes C and C++ only with its largest model, {name}, the model for hard cases, and that model is "
		"not on this computer. A smaller model is not tried for this. You can download it in the models window, "
		"NVDA+Alt+M, in the list Model for hard cases; it is about 9 gigabytes, and nothing is downloaded until you "
		"choose it there and press Download. Nothing was written and nothing was built.")


# --- Where the compiler is ---

VSWHERE = r"Microsoft Visual Studio\Installer\vswhere.exe"
VSWHERE_ARGUMENTS = (
	"-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath")
SDK_KEY = r"SOFTWARE\WOW6432Node\Microsoft\Microsoft SDKs\Windows\v10.0"
LIBRARIES = ("ole32.lib", "oleaut32.lib", "oleacc.lib", "user32.lib")


class Toolchain:
	"""Where the C++ build tools are on this computer: cl, dumpbin, the folders of headers and libraries, and their
	versions. Found by looking only; nothing is installed or changed."""

	def __init__(self, cl, dumpbin, include, lib, version, sdk):
		self.cl, self.dumpbin, self.include, self.lib, self.version, self.sdk = cl, dumpbin, tuple(include), tuple(lib), version, sdk

	def said(self):
		return f"Microsoft's C++ compiler {self.version} with the Windows SDK {self.sdk}"


def _sdkVersion(folder, isDir, listDir):
	"""The newest version of the Windows SDK in a folder that has the three sets of headers a helper needs."""
	found = []
	for name in listDir(os.path.join(folder, "Include")):
		if re.fullmatch(r"\d+(?:\.\d+){3}", name) and all(isDir(os.path.join(folder, "Include", name, part)) for part in ("ucrt", "um", "shared")):
			found.append(name)
	return max(found, key=lambda name: tuple(int(part) for part in name.split("."))) if found else ""


def toolchain(installation, sdkFolder, isFile=os.path.isfile, isDir=os.path.isdir, listDir=None, readText=None):
	"""The Toolchain from where Visual Studio's build tools are (what vswhere answered) and where the Windows SDK is
	(the registry), or None with why: (Toolchain or None, a sentence where it is None)."""
	listDir = listDir or (lambda path: os.listdir(path) if os.path.isdir(path) else [])

	def read(path):
		with open(path, encoding="utf-8", errors="replace") as f:
			return f.read()

	readText = readText or read
	if not installation or not isDir(installation):
		return None, (
			"Microsoft's C++ build tools were not found on this computer. They are part of Visual Studio Build Tools, "
			"with the part called C++ build tools. VisionClaw does not install them.")
	try:
		version = readText(os.path.join(installation, "VC", "Auxiliary", "Build", "Microsoft.VCToolsVersion.default.txt")).strip()
	except (OSError, ValueError):
		version = ""
	tools = os.path.join(installation, "VC", "Tools", "MSVC", version)
	binFolder = os.path.join(tools, "bin", "Hostx64", "x64")
	cl, dumpbin = os.path.join(binFolder, "cl.exe"), os.path.join(binFolder, "dumpbin.exe")
	if not version or not isFile(cl) or not isFile(dumpbin):
		return None, "Visual Studio's build tools are on this computer, but their C++ compiler for 64-bit programs was not found."
	sdk = _sdkVersion(sdkFolder, isDir, listDir) if sdkFolder else ""
	if not sdk:
		return None, "The C++ compiler is on this computer, but the Windows SDK with its headers was not found."
	include = [os.path.join(tools, "include")] + [os.path.join(sdkFolder, "Include", sdk, part) for part in ("ucrt", "um", "shared")]
	lib = [os.path.join(tools, "lib", "x64")] + [os.path.join(sdkFolder, "Lib", sdk, part, "x64") for part in ("ucrt", "um")]
	return Toolchain(cl, dumpbin, include, lib, version, sdk), ""


def compileArguments(chain, source, exe, objects):
	"""The arguments for cl, as a list made by plain code: one source file, one program, the static C runtime (so
	that the program needs nothing installed), 64 bit. A model never writes any of this."""
	arguments = ["/nologo", "/std:c++17", "/O2", "/MT", "/EHsc", "/W3", "/DUNICODE", "/D_UNICODE", "/DNDEBUG", "/utf-8"]
	arguments += ["/I" + folder for folder in chain.include]
	arguments += [source, "/Fe" + exe, "/Fo" + (objects if objects.endswith(os.sep) else objects + os.sep)]
	arguments += ["/link", "/SUBSYSTEM:CONSOLE", "/Brepro"] + ["/LIBPATH:" + folder for folder in chain.lib] + list(LIBRARIES)
	return arguments


# --- What a compiler's errors mean ---

_DIAGNOSTIC = re.compile(
	r"^(?P<file>.*?)(?:\((?P<line>\d+)(?:,\d+)?\))?\s*:\s*(?:fatal )?error (?P<code>[A-Z]{1,4}\d{3,5}):\s*(?P<message>.*)$")
# category, the codes it is told by, a sentence for the user, a hint for the model in general words (no example, no
# code), and what happens next.
COMPILER_CATEGORIES = (
	("missing-include", ("C1083",), "The code asks for a header file that is not there.",
		"A header that was asked for does not exist here. Use only what the frame already includes.", "retry"),
	("undeclared", ("C2065", "C3861", "C2039", "C2653", "C2061"), "The code uses a name the compiler does not know.",
		"A name is used that was never declared. Use only names that the frame or the included headers declare, written exactly as they are.", "retry"),
	("wrong-arguments", ("C2660", "C2664", "C2440", "C2672", "C2665", "C2197", "C2198"), "The code calls something with the wrong arguments.",
		"A call does not match what it calls: the number or the kind of its arguments is wrong. Compare the call with the declaration.", "retry"),
	("syntax", ("C2143", "C2059", "C1075", "C2146", "C2144", "C2181", "C2447", "C2001", "C1004"), "The code is not written the way C++ must be.",
		"The text does not parse: a bracket, a semicolon or a quote is missing or too many. Count them in the lines around the place named.", "retry"),
	("unresolved", ("LNK2019", "LNK2001", "LNK1120", "LNK1104", "LNK1181"), "The program could not be put together: something it calls was not found.",
		"The linker did not find something that is called. Call only functions of the libraries the frame links.", "retry"),
)
RUN_FAULT = "The program that was built failed while it ran, so it is not used."


def diagnostics(text):
	"""The errors in what cl or link wrote: [{"file", "line", "code", "message"}], in order, each once."""
	found, seen = [], set()
	for line in str(text or "").replace("\r", "\n").split("\n"):
		match = _DIAGNOSTIC.match(line.strip())
		if not match:
			continue
		entry = {
			"file": os.path.basename(match.group("file").strip()), "line": int(match.group("line") or 0),
			"code": match.group("code"), "message": match.group("message").strip()}
		key = (entry["file"], entry["line"], entry["code"], entry["message"])
		if key not in seen:
			seen.add(key)
			found.append(entry)
	return found


def compilerCategory(errors):
	"""What the FIRST error means: (category, sentence for the user, hint for the model, next). The first error
	decides: those after it are often only its echo. One that no category fits keeps the compiler's own line."""
	if not errors:
		return "", "", "", "stop"
	first = errors[0]
	for name, codes, sentence, hint, following in COMPILER_CATEGORIES:
		# C1083 is also what the compiler says where it cannot write one of its own files, which is no fault of the code.
		if first["code"] in codes and not (first["code"] == "C1083" and "include file" not in first["message"]):
			return name, sentence, hint, following
	if first["code"] == "C1083":
		return "cannot-write", "The compiler could not write its own files in the build folder.", "", "stop"
	return "other", f"The compiler said: {first['message']}", "The compiler refused the code. Read its message and change the one thing it names.", "retry"


# --- The checks of what a model wrote (Route B) ---

MAX_BODY_LINES = 120
MAX_BODY_CHARS = 8000
# What the lines a model writes may call by name. Everything else is refused, whatever it is.
ALLOWED_FUNCTIONS = frozenset((
	# the frame's own
	"emit", "Line", "str", "strIf", "ascii", "num", "flag", "rect", "list", "more", "spent", "className", "caption", "lower",
	"taken", "bstr", "utf8", "controlTypeName", "settingRole", "holdsTyped", "depthOf",
	# the language
	"if", "for", "while", "switch", "return", "sizeof", "static_cast", "reinterpret_cast", "const_cast", "catch",
	"size", "empty", "push_back", "c_str", "length", "find", "substr", "begin", "end", "data", "clear", "append",
	"wstring", "string", "vector", "to_string", "to_wstring", "min", "max",
	# COM and Windows calls that only read
	"SUCCEEDED", "FAILED", "VariantInit", "VariantClear", "SysFreeString", "SysStringLen",
	"IsWindow", "IsWindowVisible", "IsWindowEnabled", "GetClassNameW", "GetDlgCtrlID", "GetWindowRect", "GetAncestor",
	"GetWindowLongPtrW", "GetWindowThreadProcessId", "IsHungAppWindow", "GetRoleTextW", "GetStateTextW",
))
# Methods that may be called on an object: those that only get.
_ALLOWED_METHOD = re.compile(
	r"^(?:get_\w+|GetCached\w+|GetCurrent\w+|FindAllBuildCache|FindFirstBuildCache|GetElement|get_Length|Release|AddRef|"
	r"QueryInterface|accLocation|str|strIf|ascii|num|flag|rect|list|more|spent|size|empty|push_back|c_str|length|find|"
	r"substr|begin|end|data|clear|append|done)$")
# Never, wherever it stands: what changes something, presses something, starts something, goes online or reaches
# into another program.
BANNED = (
	"CreateRemoteThread", "WriteProcessMemory", "ReadProcessMemory", "VirtualAllocEx", "VirtualProtectEx", "SetWindowsHookEx",
	"LoadLibrary", "GetProcAddress", "WinExec", "CreateProcess", "ShellExecute", "system", "_popen", "popen", "_wsystem",
	"socket", "connect", "WSAStartup", "InternetOpen", "WinHttpOpen", "URLDownloadToFile", "RegSetValue", "RegCreateKey",
	"RegDeleteKey", "RegDeleteValue", "DeleteFile", "MoveFile", "CopyFile", "CreateFile", "fopen", "_wfopen", "ofstream",
	"fstream", "SendInput", "keybd_event", "mouse_event", "PostMessage", "PostThreadMessage", "SendMessage", "SendNotifyMessage",
	"SetWindowText", "SetWindowPos", "ShowWindow", "MoveWindow", "DestroyWindow", "EnableWindow", "SetFocus", "SetForegroundWindow",
	"OpenProcess", "TerminateProcess", "DuplicateHandle", "SetWindowLong", "SetClassLong", "CloseWindow", "EndDialog",
	"Invoke", "SetValue", "DoDefaultAction", "accDoDefaultAction", "accSelect", "put_accValue", "put_accName", "Select",
	"AddToSelection", "RemoveFromSelection", "Toggle", "Expand", "Collapse", "ScrollIntoView", "SetScrollPercent", "Move",
	"Resize", "Rotate", "Close", "SetWindowVisualState", "GetCurrentPattern", "GetCachedPattern", "GetCurrentPatternAs",
	"GetCachedPatternAs", "asm", "__asm", "goto",
)
_BANNED = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(name) for name in BANNED) + r")(?:A|W|Ex|ExA|ExW)?(?![A-Za-z0-9_])")
_PREPROCESSOR = re.compile(r"^\s*#", re.MULTILINE)
_CALL = re.compile(r"(?P<before>->|\.|::)?\s*(?P<name>[A-Za-z_]\w*)\s*\(")
_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
_STRING = re.compile(r'L?"(?:[^"\\\n]|\\.)*"|L?\'(?:[^\'\\\n]|\\.)*\'')


# What the lines of the frame's one function may call: comparisons of the element's plain facts, and nothing else.
PREDICATE_FUNCTIONS = frozenset((
	"equals", "contains", "startsWith", "isKind", "has", "if", "return", "empty", "size", "length", "find", "compare"))
_PREDICATE_BANNED = re.compile(
	r"->|\b(?:for|while|do|new|delete|throw|try|catch|static|extern|namespace|using|typedef|struct|class|union|template|operator)\b"
	r"|@@|\[|\*|(?<!&)&(?!&)")


def checkBody(text, predicate=True):
	"""Why the lines a model wrote for a helper are not built: a list of sentences, empty where nothing was found.
	Plain code; it reads names, not meaning, and is no sandbox: the program that is built is checked again by what
	it imports (checkImports), and the user is asked before anything is built or run. predicate: the lines are the
	body of the frame's one function, which only compares the plain facts of one element; then they may hold no
	loop, no pointer and no call beyond the frame's comparisons."""
	body = str(text or "")
	problems = []
	if not body.strip():
		return ["Nothing was written."]
	if "@@" in body:
		problems.append("It holds a mark of the frame, which only the frame may have.")
	if predicate:
		bare = _STRING.sub('""', _COMMENT.sub(" ", body))
		for found in sorted({match.group(0) for match in _PREDICATE_BANNED.finditer(bare)}):
			problems.append(f"It uses {found.strip()}, which the lines that only say yes or no for one element never need.")
		for match in _CALL.finditer(bare):
			name, before = match.group("name"), match.group("before") or ""
			if before == "." and name in ("empty", "size", "length", "find", "compare"):
				continue
			if before or name not in PREDICATE_FUNCTIONS:
				problems.append(f"It calls {name}, which is not among the comparisons a helper's own lines may use.")
		if not re.search(r"\breturn\b", bare):
			problems.append("It never says yes or no: it has no return.")
	if len(body) > MAX_BODY_CHARS or body.count("\n") + 1 > MAX_BODY_LINES:
		problems.append(f"It is longer than a helper's own lines may be ({MAX_BODY_LINES} lines).")
	bare = _STRING.sub('""', _COMMENT.sub(" ", body))
	if _PREPROCESSOR.search(bare):
		problems.append("It has a line for the preprocessor (one that begins with #); the frame has every include a helper may use.")
	for name in sorted({match.group(0) for match in _BANNED.finditer(bare)}):
		problems.append(f"It uses {name}, which a helper that only looks never does.")
	for match in ([] if predicate else _CALL.finditer(bare)):
		name, before = match.group("name"), match.group("before") or ""
		if _BANNED.fullmatch(name):
			continue
		if before in ("->", "."):
			if not _ALLOWED_METHOD.match(name):
				problems.append(f"It calls the method {name}, which is not among those that only read.")
		elif name not in ALLOWED_FUNCTIONS and not (before == "::" and name in ALLOWED_FUNCTIONS):
			problems.append(f"It calls {name}, which is not among what a helper may call.")
	if not predicate and not re.search(r"\b(?:more\s*\(\s*\)|spent\s*\(\s*\))", bare) and re.search(r"\b(?:for|while)\b", bare):
		problems.append("It has a loop that does not ask the limit whether one more thing may be looked at.")
	found = []
	for problem in problems:
		if problem not in found:
			found.append(problem)
	return found


# --- The frame plain code wrote, and the model's lines put into it ---

SOURCE_FOLDER = "source"          # beside the shipped helpers: the shared headers and the frame, as text
FRAME = os.path.join("frame", "uia-filter.cpp")
_MARKS = ("@@NAME@@", "@@LOOKS@@", "@@BODY@@")


def cText(text):
	"""A text as it stands between quotes in C++: one line, nothing that ends the quotes."""
	return " ".join(str(text or "").split()).replace("\\", "/").replace('"', "'")


def bodyLines(text):
	"""The model's lines as they go into the frame: tabs for indentation, no fences of Markdown around them, and no
	function header where the model wrote one (the frame has it)."""
	body = str(text or "").replace("\r\n", "\n").strip("\n")
	fenced = re.match(r"^\s*```[A-Za-z+]*\n(.*?)\n```\s*$", body, re.DOTALL)
	if fenced:
		body = fenced.group(1)
	header = re.match(r"^\s*(?:static\s+)?bool\s+wanted\s*\([^)]*\)\s*\{\n?(.*)\}\s*$", body, re.DOTALL)
	if header:
		body = header.group(1)
	lines = [line.rstrip() for line in body.split("\n")]
	while lines and not lines[0].strip():
		lines.pop(0)
	while lines and not lines[-1].strip():
		lines.pop()
	return "\n".join("\t" + line.strip() if line.strip() else "" for line in lines)


# The facts of one element that the frame hands a model's lines (native/frame/uia-filter.cpp, vc::Seen), and which of
# them are texts.
SEEN_TEXTS = ("name", "cls", "framework", "localized", "id")
SEEN_FACTS = SEEN_TEXTS + ("typeName", "depth", "control", "focusable", "focused", "enabled", "offscreen", "password")


def tidyBody(body):
	"""What plain code corrects in the lines a model wrote for a helper, before they are checked: (the lines, what was
	corrected, in plain words). Each is a habit the real model showed (Qwen3 14B, 2026-11-23, tests/live_native.py),
	and each has one meaning only, so nothing is guessed: a fact of the element written as a call (seen.name() for
	seen.name); a fact written without the element it is a fact of (password for seen.password: the lines have no
	other names of their own); empty(seen.name) for seen.name.empty(); and a last line that returns without its
	semicolon. What a small model once wrote it writes again however often it is told, so plain code corrects it."""
	text, notes = str(body or ""), []
	# The dot between the element and its fact left out ("seen name"): two names side by side mean nothing else.
	fixed = re.sub(r"\bseen[ \t]+(%s)\b" % "|".join(SEEN_FACTS), r"seen.\1", text)
	if fixed != text:
		text = fixed
		notes.append("the dot between the element and its fact was missing")
	# A fact named alone, outside quotes: the function has one element and no names of its own, so it is that element's.
	pieces = re.split(r'(L?"(?:[^"\\\n]|\\.)*")', text)
	bare = re.compile(r"(?<![\w.>])(%s)(?![\w(])" % "|".join(SEEN_FACTS))
	fixed = "".join(piece if index % 2 else bare.sub(r"seen.\1", piece) for index, piece in enumerate(pieces))
	if fixed != text:
		text = fixed
		notes.append("a fact was written without the element it is a fact of")
	fixed = re.sub(r"\bseen\.(%s)\s*\(\s*\)" % "|".join(SEEN_FACTS), r"seen.\1", text)
	if fixed != text:
		text = fixed
		notes.append("a fact of the element was written as a call")
	fixed = re.sub(r"(?<![\w.])empty\s*\(\s*seen\.(%s)\s*\)" % "|".join(SEEN_TEXTS), r"seen.\1.empty()", text)
	if fixed != text:
		text = fixed
		notes.append("empty was written before the text and not after it")
	lines = text.split("\n")
	last = next((index for index in range(len(lines) - 1, -1, -1) if lines[index].strip()), None)
	if last is not None and re.match(r"\s*return\b", lines[last]) and not lines[last].rstrip().endswith((";", "}")):
		lines[last] = lines[last].rstrip() + ";"
		text = "\n".join(lines)
		notes.append("the last line had no semicolon")
	return text, notes


def frameSource(frame, name, looks, body):
	"""The whole source of a helper built here: the frame with its name, what it looks at, and the model's lines.
	The marks are replaced once each; a body that holds a mark is refused by checkBody before this is called."""
	if any(mark not in frame for mark in _MARKS):
		raise NativeError("The frame for a new helper is not whole, so nothing is built.")
	return frame.replace("@@NAME@@", cText(name)).replace("@@LOOKS@@", cText(looks)).replace("@@BODY@@", body)


# --- The check of the program that was built: what it imports ---

# The libraries a helper may import from. With the static C runtime a helper needs no other.
ALLOWED_DLLS = ("kernel32.dll", "user32.dll", "ole32.dll", "oleaut32.dll", "oleacc.dll")
# What a helper imports from the libraries of windows and of COM: read calls only. Written from dumpbin /imports of
# the five helpers built on 2026-11-21, and each call is named with its Microsoft Learn page in native/common.
ALLOWED_IMPORTS = {
	"user32.dll": frozenset((
		"EnumChildWindows", "GetAncestor", "GetClassNameW", "GetDlgCtrlID", "GetForegroundWindow", "GetWindowDisplayAffinity",
		"GetWindowLongPtrW", "GetWindowRect", "GetWindowThreadProcessId", "IsHungAppWindow", "IsWindow", "IsWindowEnabled",
		"IsWindowUnicode", "IsWindowVisible", "SendMessageTimeoutW")),
	"ole32.dll": frozenset(("CoCreateInstance", "CoInitializeEx", "CoUninitialize")),
	# oleaut32 is imported by number. Which function each number is was read from the export table of
	# C:\Windows\System32\oleaut32.dll with dumpbin /exports on 2026-11-21: 6 SysFreeString, 7 SysStringLen,
	# 8 VariantInit, 9 VariantClear.
	"oleaut32.dll": frozenset(("#6", "#7", "#8", "#9", "SysFreeString", "SysStringLen", "VariantClear", "VariantInit")),
	"oleacc.dll": frozenset(("AccessibleChildren", "AccessibleObjectFromWindow", "GetRoleTextW", "GetStateTextW")),
	# From kernel32 a program built with the static C runtime imports what that runtime needs: these 78 functions are
	# what the five helpers import, each the same list. Among them are names that sound like more than a helper does
	# (the runtime looks functions up by name, opens the console as a file, and ends the process on a fault); they
	# are the runtime's. A helper built on this computer may import no kernel32 function beyond these.
	"kernel32.dll": frozenset((
		"CloseHandle", "CompareStringW", "CreateFileW", "DeleteCriticalSection", "EncodePointer", "EnterCriticalSection",
		"ExitProcess", "FindClose", "FindFirstFileExW", "FindNextFileW", "FlsAlloc", "FlsFree", "FlsGetValue",
		"FlsSetValue", "FlushFileBuffers", "FreeEnvironmentStringsW", "FreeLibrary", "GetACP", "GetCPInfo",
		"GetCommandLineA", "GetCommandLineW", "GetConsoleMode", "GetConsoleOutputCP", "GetCurrentProcess",
		"GetCurrentProcessId", "GetCurrentThreadId", "GetEnvironmentStringsW", "GetFileType", "GetLastError",
		"GetModuleFileNameW", "GetModuleHandleExW", "GetModuleHandleW", "GetOEMCP", "GetProcAddress", "GetProcessHeap",
		"GetStartupInfoW", "GetStdHandle", "GetStringTypeW", "GetSystemTimeAsFileTime", "GetTickCount64", "HeapAlloc",
		"HeapFree", "HeapReAlloc", "HeapSize", "InitializeCriticalSectionAndSpinCount", "InitializeCriticalSectionEx",
		"InitializeSListHead", "IsDebuggerPresent", "IsProcessorFeaturePresent", "IsValidCodePage", "LCMapStringW",
		"LeaveCriticalSection", "LoadLibraryExW", "MultiByteToWideChar", "OpenProcess", "QueryFullProcessImageNameW",
		"QueryPerformanceCounter", "RaiseException", "RtlCaptureContext", "RtlLookupFunctionEntry", "RtlPcToFileHeader",
		"RtlUnwindEx", "RtlVirtualUnwind", "SetEnvironmentVariableW", "SetFilePointerEx", "SetLastError", "SetStdHandle",
		"SetUnhandledExceptionFilter", "TerminateProcess", "TlsAlloc", "TlsFree", "TlsGetValue", "TlsSetValue",
		"UnhandledExceptionFilter", "VirtualProtect", "WideCharToMultiByte", "WriteConsoleW", "WriteFile")),
}
# Never imported, from whichever library and whatever a list above says.
BANNED_IMPORTS = frozenset((
	"CreateRemoteThread", "CreateRemoteThreadEx", "WriteProcessMemory", "ReadProcessMemory", "VirtualAllocEx", "VirtualProtectEx",
	"CreateProcessA", "CreateProcessW", "CreateProcessAsUserW", "WinExec", "DeleteFileA", "DeleteFileW", "MoveFileA", "MoveFileW",
	"MoveFileExA", "MoveFileExW", "CopyFileA", "CopyFileW", "CopyFileExW", "CreateDirectoryW", "RemoveDirectoryW", "SetFileAttributesW",
	"DuplicateHandle", "OpenThread", "SuspendThread", "QueueUserAPC", "SetThreadContext", "DebugActiveProcess",
	"CreateToolhelp32Snapshot", "DeviceIoControl", "CreateNamedPipeW", "CreateMailslotW"))
_DLL_LINE = re.compile(r"^\s{4}(?P<dll>[A-Za-z0-9_.+-]+\.(?:dll|DLL|drv|exe))\s*$")
_IMPORT_LINE = re.compile(r"^\s+(?:[0-9A-Fa-f]+\s+)?(?P<name>[A-Za-z_?@$][\w?@$]*)\s*$")
_ORDINAL_LINE = re.compile(r"^\s+Ordinal\s+(?P<number>\d+)\s*$")


def importsOf(text):
	"""{library in small letters: [function names]} from what `dumpbin /imports` wrote."""
	found, dll, inTable = {}, None, False
	for line in str(text or "").replace("\r", "").split("\n"):
		match = _DLL_LINE.match(line)
		if match:
			dll, inTable = match.group("dll").lower(), False
			found.setdefault(dll, [])
			continue
		if dll is None:
			continue
		if not line.strip():
			# The table of names begins after the empty line that follows the header numbers.
			inTable = True if not inTable else inTable
			continue
		if line.strip().startswith("Summary"):
			break
		match = _ORDINAL_LINE.match(line)
		if match and inTable:
			# Imported by its number, not by its name.
			found[dll].append("#" + match.group("number"))
			continue
		match = _IMPORT_LINE.match(line)
		if match and inTable and not re.fullmatch(r"[0-9A-Fa-f]+", match.group("name")):
			found[dll].append(match.group("name"))
	# A library of which no function could be read is kept, with nothing: checkImports refuses it.
	return {name: sorted(set(names)) for name, names in found.items()}


def checkImports(imports):
	"""Why a built program is not run, from what it imports: a list of sentences, empty where nothing was found.
	This check does not depend on reading the source: an import that is not allowed fails the build whatever the
	source says."""
	problems = []
	if not imports:
		return ["What the program imports could not be read, so it is not run."]
	for dll, names in sorted(imports.items()):
		low = dll.lower()
		if low not in ALLOWED_DLLS:
			problems.append(f"It uses the library {dll}, which a helper that only looks does not need.")
			continue
		if not names:
			problems.append(f"What it imports from {dll} could not be read, so it is not run.")
			continue
		for name in names:
			if name.startswith("#") and low not in ALLOWED_IMPORTS:
				problems.append(f"It imports a function of {dll} by its number ({name[1:]}), so that it cannot be told which it is.")
			elif name in BANNED_IMPORTS:
				problems.append(f"It imports {name} from {dll}, which a helper that only looks never calls.")
			elif low in ALLOWED_IMPORTS and name not in ALLOWED_IMPORTS[low]:
				problems.append(f"It imports {name} from {dll}, which is not among the calls a helper may make.")
	return problems


# --- The manifest, and which program is run ---

def sha256(path):
	digest = hashlib.sha256()
	with open(path, "rb") as f:
		for block in iter(lambda: f.read(1 << 20), b""):
			digest.update(block)
	return digest.hexdigest()


def checkManifest(data):
	"""Why a manifest is not used: a list of sentences, empty where it is sound."""
	if not isinstance(data, dict) or not isinstance(data.get("helpers"), dict):
		return ["It is no list of helpers."]
	problems = []
	for name, entry in data["helpers"].items():
		if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", str(name)):
			problems.append(f"{name!r} is no name for a helper.")
			continue
		if not isinstance(entry, dict):
			problems.append(f"{name} has no facts.")
			continue
		if entry.get("file") != name + EXE:
			problems.append(f"{name} must be the file {name}{EXE}.")
		if not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256", ""))):
			problems.append(f"{name} has no SHA-256.")
		if not isinstance(entry.get("size"), int) or entry["size"] <= 0:
			problems.append(f"{name} has no size.")
		if not str(entry.get("looks", "")).strip():
			problems.append(f"{name} does not say what it looks at.")
	return problems


def readManifest(folder):
	"""The manifest of a folder of helpers, or None where there is none or it is not sound."""
	try:
		with open(os.path.join(folder, MANIFEST), encoding="utf-8") as f:
			data = json.load(f)
	except (OSError, ValueError):
		return None
	problems = checkManifest(data)
	if problems:
		debuglog.error("native", "The list of native helpers is not sound: " + " ".join(problems))
		return None
	return data


def unlisted(folder):
	"""For build.py: the programs in a folder of helpers that the manifest there does not name, or whose SHA-256 is
	not the one it names: [(file name, why)]. A build that carries one is refused."""
	found = []
	if not os.path.isdir(folder):
		return found
	manifest = readManifest(folder)
	helpers = (manifest or {}).get("helpers", {})
	byFile = {entry["file"].lower(): (name, entry) for name, entry in helpers.items()}
	for name in sorted(os.listdir(folder)):
		path = os.path.join(folder, name)
		if os.path.isdir(path):
			continue
		ending = os.path.splitext(name)[1].lower()
		if ending not in (".exe", ".dll", ".com", ".sys", ".scr", ".pyd"):
			continue
		if manifest is None:
			found.append((name, "there is no sound MANIFEST.json beside it"))
		elif name.lower() not in byFile:
			found.append((name, "MANIFEST.json does not name it"))
		elif sha256(path) != byFile[name.lower()][1]["sha256"]:
			found.append((name, "its SHA-256 is not the one MANIFEST.json names"))
	return found


class Look:
	"""What one run of a helper gave. records: the JSON lines it wrote, as dictionaries. problem: a sentence where
	it did not work, else "". exit: the number it ended with, or None. truncated: it stopped at a limit."""

	def __init__(self, helper, records=(), problem="", exit=None, seconds=0.0):
		self.helper, self.records, self.problem, self.exit, self.seconds = helper, list(records), problem, exit, seconds

	def of(self, kind):
		return [record for record in self.records if record.get("kind") == kind]

	@property
	def head(self):
		found = self.of("helper")
		return found[0] if found else {}

	@property
	def ending(self):
		found = self.of("end")
		return found[0] if found else {}

	@property
	def truncated(self):
		return bool(self.ending.get("truncated"))

	@property
	def worked(self):
		return not self.problem and bool(self.ending)


def parseLines(text):
	"""The JSON lines a helper wrote. A line that is no JSON object with a kind is left out: what a helper writes is
	data, and nothing in it is ever run or taken as an instruction."""
	records = []
	for line in str(text or "").split("\n"):
		line = line.strip()
		if not line.startswith("{"):
			continue
		try:
			record = json.loads(line)
		except ValueError:
			continue
		if isinstance(record, dict) and isinstance(record.get("kind"), str):
			records.append(record)
	return records


class Helpers:
	"""The native helpers on this computer. shipped: the folder of those that came with VisionClaw (the add-on's
	native folder, with MANIFEST.json). folder: data/native, for those built here. store: what keeps the list, with
	data() and save() (claw/toolpacks.Tools, so that helpers are in tools.json with the tools), or None to keep it
	in memory. run(path, arguments, cancel=, timeout=, maxOutput=): psrun.native, or None where nothing can be run."""

	def __init__(self, shipped, folder="", store=None, run=None, clock=None):
		self.shipped, self.folder, self.store, self.run = shipped, folder, store, run
		self.clock = clock or datetime.date.today
		self._memory = {"native": []}

	# The list.

	def _data(self):
		data = self.store.data() if self.store is not None else self._memory
		if not isinstance(data.get("native"), list):
			data["native"] = []
		return data

	def _save(self):
		"""Write the list. Returns whether it was written; without a store there is nothing to write."""
		if self.store is not None:
			return self.store.save() is not False
		return True

	def record(self, name, make=False):
		for entry in self._data()["native"]:
			if entry.get("name") == name:
				return entry
		if not make:
			return None
		entry = {"kind": KIND, "name": name, "state": ON}
		self._data()["native"].append(entry)
		return entry

	def today(self):
		return self.clock().isoformat()

	# What is here.

	def manifest(self):
		return readManifest(self.shipped) if self.shipped else None

	def builtFolder(self, name):
		return os.path.join(self.folder, name) if self.folder else ""

	def names(self):
		"""Every helper VisionClaw knows of: those the manifest names, then those built here."""
		found = list(((self.manifest() or {}).get("helpers") or {}).keys())
		if self.folder and os.path.isdir(self.folder):
			for name in sorted(os.listdir(self.folder)):
				if name not in found and name not in ("build", "failed") and os.path.isfile(os.path.join(self.folder, name, MANIFEST)):
					found.append(name)
		return found

	def entry(self, name):
		"""(the manifest's facts about a helper, the folder its program is in, SHIPPED or BUILT), or (None, "", "")."""
		shipped = ((self.manifest() or {}).get("helpers") or {}).get(name)
		if shipped is not None:
			return shipped, self.shipped, SHIPPED
		folder = self.builtFolder(name)
		if folder:
			own = ((readManifest(folder) or {}).get("helpers") or {}).get(name)
			if own is not None:
				return own, folder, BUILT
		return None, "", ""

	def state(self, name):
		found = self.record(name)
		return (found or {}).get("state", ON)

	def locate(self, name):
		"""The full path of a helper's program, after every check: it is known, it is not turned off, its file is
		there, and its SHA-256 is the one the manifest names. Raises NativeError with why not."""
		said = lastresort.saidName(name)
		entry, folder, _route = self.entry(name)
		if entry is None:
			raise NativeError(f"VisionClaw has no native helper called {name}.")
		if self.state(name) != ON:
			raise NativeError(f"{said.capitalize()} was removed or turned off. To use it again, say: turn the {name} helper back on.")
		path = os.path.join(folder, entry["file"])
		if not os.path.isfile(path):
			raise NativeError(
				f"The program of {said} is not in this copy of VisionClaw, so it cannot be used. It comes with a build of "
				"VisionClaw that carries the native helpers.")
		try:
			found = sha256(path)
		except OSError as e:
			raise NativeError(f"The program of {said} could not be read ({e}), so it is not run.")
		if found != entry["sha256"]:
			debuglog.error("native", f"{path} has the SHA-256 {found}, and the manifest names {entry['sha256']}; it is not run.")
			raise NativeError(
				f"The program of {said} is not the one VisionClaw was built with: its file was changed. It is not run. "
				"Installing VisionClaw again brings the right one back.")
		return path

	# Running one.

	def arguments(self, window, nodes=MAX_NODES, depth=MAX_DEPTH, seconds=SECONDS):
		return ["--hwnd", str(int(window)), "--max-nodes", str(int(nodes)), "--max-depth", str(int(depth)), "--timeout", str(int(seconds))]

	def start(self, name, path, window, nodes, depth, seconds, **options):
		"""Run a helper on a window. On Linux: onlinux/deeplook.py."""
		return self.run(path, self.arguments(window, nodes, depth, seconds), **options)

	def check(self, name, path, **options):
		return self.run(path, ["--selftest"], **options)

	def look(self, name, window, cancel=None, request="", nodes=MAX_NODES, depth=MAX_DEPTH, seconds=SECONDS):
		"""Run a helper on one window and read what it wrote. Returns a Look; a Look with a problem where it did not
		work. Raises NativeError where it may not be run at all. The window is a number; nothing else of the request
		reaches the helper."""
		if self.run is None:
			raise NativeError("Nothing can be run here, so the helper was not started.")
		path = self.locate(name)
		done = self.start(name, path, window, nodes, depth, seconds, cancel=cancel, timeout=seconds + GRACE, maxOutput=MAX_OUTPUT)
		records = parseLines(getattr(done, "out", ""))
		look = Look(name, records, exit=getattr(done, "exit", None), seconds=float(getattr(done, "seconds", 0.0) or 0.0))
		ended = str(getattr(done, "ended", "") or "")
		errors = look.of("error")
		if ended:
			look.problem = {
				"stopped": "It was stopped.", "timeout": "It did not finish in its time and was ended.",
				"too-much": "It wrote more than it may and was ended.",
			}.get(ended, str(getattr(done, "problem", "") or "Windows did not start it."))
		elif errors:
			look.problem = str(errors[0].get("message") or EXITS.get(look.exit, "It reported an error."))
		elif look.exit not in (0, None):
			look.problem = EXITS.get(look.exit, f"It ended with the number {look.exit}, which is no number a helper ends with: " + RUN_FAULT)
		elif not look.ending:
			look.problem = "It ended without saying that it had finished, so what it wrote is not used."
		found = self.record(name, make=True)
		found.update({"lastUsed": self.today(), "uses": int(found.get("uses", 0)) + 1})
		if request and not found.get("request"):
			found["request"] = str(request)
		self._save()
		debuglog.log("native", f"The helper {name} looked at the window {window}: {len(records)} lines, exit {look.exit}"
			+ (f", {look.problem}" if look.problem else "") + ".")
		return look

	def selftest(self, name, cancel=None):
		"""Run a helper's own check, which looks at no window. (whether it passed, what it checked or why not)."""
		if self.run is None:
			return False, "Nothing can be run here."
		path = self.locate(name)
		done = self.check(name, path, cancel=cancel, timeout=SECONDS, maxOutput=MAX_OUTPUT)
		found = [record for record in parseLines(getattr(done, "out", "")) if record.get("kind") == "selftest"]
		if getattr(done, "exit", None) == 0 and found and found[0].get("ok") is True:
			return True, "; ".join(str(check) for check in found[0].get("checks") or ())
		return False, "; ".join(str(check) for check in (found[0].get("checks") if found else ()) or ()) or "It did not answer its own check."

	# Said, removed, turned on again.

	def infoText(self):
		"""Every native helper VisionClaw has, what each looks at, where it is from, when it was last used and how
		to remove it. The whole list, said by plain code."""
		names = self.names()
		if not names:
			return (
				"This copy of VisionClaw has no native helpers. They are small programs that look deeper into a window as a "
				"last resort, and they come with a build of VisionClaw that carries them.")
		lines = [("VisionClaw has one native helper." if len(names) == 1 else f"VisionClaw has {len(names)} native helpers.")
			+ " Each is a small program that only looks at one window and changes nothing; each is a last resort, used "
			"only when you ask for it, and VisionClaw asks you every time before it runs one."]
		for name in names:
			entry, folder, route = self.entry(name)
			found = self.record(name) or {}
			path = os.path.join(folder, entry["file"])
			here = os.path.isfile(path)
			line = f"{name}: {str(entry['looks']).rstrip('.')}. It {route}"
			line += f", takes {max(1, round(entry['size'] / 1024))} KB" if here else ", but its program is not in this copy"
			if found.get("model"):
				line += f", and was written by {found['model']}"
			line += ". "
			state = found.get("state", ON)
			if state != ON:
				line += f"It was removed on {found.get('removed', 'a day that was not written down')}. To use it again, say: turn the {name} helper back on. "
			else:
				line += (f"It was last used on {found['lastUsed']}. " if found.get("lastUsed") else "It has not been used yet. ")
				line += f"To remove it, say: remove the {name} helper."
			lines.append(line.strip())
		lines.append("To use one, say: use the native helper on this window. To remove all of them, say: remove all your native helpers.")
		return "\n".join(lines)

	def removeQuestion(self, names):
		what = lastresort.saidName(names[0]) if len(names) == 1 else f"all {len(names)} native helpers"
		return (
			f"Remove {what}? VisionClaw deletes the program" + ("" if len(names) == 1 else "s") + " from its own folder and "
			"does not use " + ("it" if len(names) == 1 else "them") + " any more. Nothing else on the computer is changed. "
			"A helper that came with VisionClaw comes back as a file when VisionClaw is installed again or updated, and "
			"stays turned off until you say: turn the helper back on.")

	def remove(self, name):
		"""Take a helper away: its program is deleted from VisionClaw's own folder and it is not used any more.
		Returns a sentence. Only VisionClaw's own files are touched."""
		entry, folder, route = self.entry(name)
		if entry is None:
			return f"VisionClaw has no native helper called {name}. Nothing was removed."
		path = os.path.join(folder, entry["file"])
		left = ""
		try:
			if os.path.isfile(path):
				os.remove(path)
			if route == BUILT:
				for other in os.listdir(folder):
					os.remove(os.path.join(folder, other))
				os.rmdir(folder)
		except OSError as e:
			left = f" Its file could not be deleted ({e}); it is not used all the same."
		found = self.record(name, make=True)
		found.update({"state": REMOVED, "removed": self.today(), "route": route})
		saved = self._save()
		back = "" if route == BUILT else f" To use it again after VisionClaw was installed again, say: turn the {name} helper back on."
		said = lastresort.saidName(name).capitalize()
		# Said from what the disk shows afterwards, not from what was asked: only a program that is gone is removed.
		if os.path.exists(path) or (route == BUILT and os.path.isdir(folder)):
			return (f"{said} is turned off, so it is not used any more, but its program could not be deleted and is still in "
				f"VisionClaw's folder.{left}{back}")
		if not saved:
			return (f"{said}'s program was deleted, but VisionClaw's list of tools could not be written, so the helper may be "
				f"listed again.{back}")
		return f"{said} was removed.{left}{back}"

	def turnOn(self, name):
		entry, folder, _route = self.entry(name)
		if entry is None:
			return f"VisionClaw has no native helper called {name}."
		found = self.record(name, make=True)
		found["state"] = ON
		found.pop("removed", None)
		self._save()
		if not os.path.isfile(os.path.join(folder, entry["file"])):
			return (
				f"{lastresort.saidName(name).capitalize()} is turned on again, but its program is not in this copy of "
				"VisionClaw: it comes back when VisionClaw is installed again or updated.")
		return f"{lastresort.saidName(name).capitalize()} is turned on again."

	def unused(self):
		"""One sentence, said once, where a helper built on this computer was not used for UNUSED_DAYS; else "".
		Nothing is ever removed by itself."""
		today = self.clock()
		for name in self.names():
			_entry, _folder, route = self.entry(name)
			found = self.record(name) or {}
			if route != BUILT or found.get("state", ON) != ON or found.get("offered"):
				continue
			try:
				last = datetime.date.fromisoformat(str(found.get("lastUsed") or found.get("when") or ""))
			except ValueError:
				continue
			if (today - last).days >= UNUSED_DAYS:
				found["offered"] = self.today()
				self._save()
				return (
					f"This is said once: the native helper {name}, which was built on this computer, has not been used for "
					f"{(today - last).days} days. To remove it, say: remove the {name} helper. It asks you first.")
		return ""


# --- What a look found, in plain words ---

def _count(number, one, many=None):
	return f"{number} {one if number == 1 else (many or one + 's')}"


def _layer(look, name):
	for record in look.of("layer"):
		if record.get("name") == name:
			return record
	return None


def _window(look):
	head = look.head
	title, program = str(head.get("title") or "").strip(), str(head.get("program") or "").strip()
	if title and program:
		return f"the window {title} of {program}"
	return f"the window {title}" if title else (f"a window of {program}" if program else "the window")


def _uiaWords(layer):
	if not layer or not layer.get("answers"):
		return "UI Automation gave nothing for this window."
	text = (
		f"UI Automation reports {_count(layer.get('nodes', 0), 'element')}, {_count(layer.get('named', 0), 'of them with a name', 'of them with a name')}, "
		f"down to level {layer.get('deepest', 0)}.")
	focusable, unnamed = layer.get("focusable", 0), layer.get("focusableUnnamed", 0)
	if focusable:
		text += f" The keyboard can reach {focusable} of them" + (f", and {unnamed} of those have no name." if unnamed else ", and each of those has a name.")
	return text


def _msaaWords(layer):
	if not layer or not layer.get("answers"):
		return "MSAA gave nothing for this window."
	if not layer.get("nodes"):
		return "MSAA reports nothing that is shown in this window" + (
			f"; {_count(layer['notShown'], 'object')} it has are marked as not shown." if layer.get("notShown") else ".")
	text = f"MSAA reports {_count(layer.get('nodes', 0), 'object')}, {layer.get('named', 0)} of them with a name."
	focusable, unnamed = layer.get("focusable", 0), layer.get("focusableUnnamed", 0)
	if focusable:
		text += f" The keyboard can reach {focusable} of them" + (f", and {unnamed} of those have no name." if unnamed else ", and each of those has a name.")
	if layer.get("askedForIa2"):
		text += (f" {layer.get('ia2')} of the {layer.get('askedForIa2')} objects that were asked answer IAccessible2, the interface browsers use."
			if layer.get("ia2") else " None of the objects that were asked answers IAccessible2, the interface browsers use.")
	return text


def _winWords(layer):
	if not layer:
		return ""
	nodes = layer.get("nodes", 0)
	if not nodes:
		return "The window has no child windows of its own: whatever it shows, it draws itself or keeps in one piece."
	text = f"The window has {_count(nodes, 'child window')} of its own, {layer.get('visible', 0)} of them shown."
	if layer.get("ownerDrawn"):
		text += f" {_count(layer['ownerDrawn'], 'is', 'are')} drawn by the program itself, which is why a screen reader may get no text from " + ("it." if layer["ownerDrawn"] == 1 else "them.")
	if layer.get("virtualLists"):
		text += f" {_count(layer['virtualLists'], 'list keeps', 'lists keep')} no text of its own and asks the program for each line."
	return text


def _verdict(uia, msaa, win):
	"""Which layer knows most, and what follows for a fix: one or two sentences by plain rules."""
	def knows(layer):
		# What counts for someone at the keyboard: the things the keyboard reaches that have a name. Where a layer
		# says of nothing that the keyboard reaches it, the things with a name. (Seen on 2026-11-21: counted by
		# names alone, MSAA "knew most" of a window because it also names the parts Windows adds to every control.)
		if not layer or not layer.get("answers"):
			return 0
		reached = layer.get("focusable", 0) - layer.get("focusableUnnamed", 0)
		return reached if layer.get("focusable", 0) else layer.get("named", 0)

	u, m = knows(uia), knows(msaa)
	if not u and not m:
		return (
			"Neither interface names anything here, so no fix can read names from the window: what is shown has to be "
			"read from its picture, with NVDA+Alt+O for the overlay or by asking VisionClaw to describe the window.")
	if u >= m * 2 and u - m >= 3:
		return "UI Automation knows most here: a fix or an add-on for this window should read its controls through UI Automation."
	if m >= u * 2 and m - u >= 3:
		return "MSAA knows most here: a fix or an add-on for this window should read its controls through MSAA."
	return "UI Automation and MSAA know about the same here, so NVDA's usual way of reading this window is as good as any."


def _nodeLine(node):
	layer = node.get("layer")
	depth = f"Level {node.get('depth', 0)}: "
	if layer == "uia":
		parts = [str(node.get("localized") or node.get("typeName") or "element")]
		parts.append(str(node.get("name")) if node.get("name") else "no name")
		if node.get("id"):
			parts.append(f"automation id {node['id']}")
		if node.get("class"):
			parts.append(f"class {node['class']}")
		if node.get("focused"):
			parts.append("has the focus")
		elif node.get("focusable"):
			parts.append("the keyboard can reach it")
		if not node.get("enabled", True):
			parts.append("unavailable")
		if node.get("offscreen"):
			parts.append("off the screen")
		if node.get("password"):
			parts.append("holds a password")
		if node.get("accessKey"):
			parts.append(f"access key {node['accessKey']}")
		if node.get("accelerator"):
			parts.append(f"shortcut {node['accelerator']}")
		if node.get("labelledBy"):
			parts.append(f"labelled by {node['labelledBy']}")
		if node.get("help"):
			parts.append(f"help text: {node['help']}")
		if node.get("patterns"):
			parts.append("patterns: " + ", ".join(node["patterns"]))
		return depth + ", ".join(parts) + "."
	if layer == "msaa":
		parts = [str(node.get("roleText") or f"role {node.get('role', 0)}"), str(node.get("name")) if node.get("name") else "no name"]
		if node.get("states"):
			parts.append("states: " + ", ".join(node["states"]))
		if "value" in node:
			parts.append(f"value {node['value']}")
		if node.get("action"):
			parts.append(f"default action {node['action']}")
		if node.get("shortcut"):
			parts.append(f"shortcut {node['shortcut']}")
		if node.get("description"):
			parts.append(f"description: {node['description']}")
		if node.get("children"):
			parts.append(_count(node["children"], "child", "children"))
		if node.get("ia2"):
			parts.append("answers IAccessible2")
		return depth + ", ".join(parts) + "."
	parts = [f"class {node.get('class') or 'unknown'}"]
	if node.get("typed"):
		parts.append("holds a password, not read" if node.get("password") else "holds typed text, not read")
	else:
		parts.append(f"label {node['text']}" if node.get("text") else "no label")
	if node.get("id"):
		parts.append(f"number {node['id']}")
	if not node.get("visible", True):
		parts.append("not shown")
	if not node.get("enabled", True):
		parts.append("unavailable")
	if node.get("ownerDraw"):
		parts.append("drawn by the program itself" + ("" if node.get("hasStrings", True) else ", and keeps no text"))
	if node.get("virtualList"):
		parts.append("a list that asks the program for each line")
	return depth + ", ".join(parts) + "."


_WHOLE = re.compile(
	r"\b(?:every|each|all|whole|entire|complete|full|dump|list|tree|everything|one by one|in detail|detailed)\b", re.IGNORECASE)


def wantsAll(request):
	"""Whether the user's words ask for every element, not the summary."""
	return bool(_WHOLE.search(str(request or "")))


def said(look, whole=False):
	"""What a helper found, in plain sentences: the summary first; with whole, every element after it, each on a
	line, none left out. Where the helper stopped at a limit, that is said."""
	if look.problem and not look.records:
		return f"The native helper did not look: {look.problem}"
	uia, msaa, win = _layer(look, "uia"), _layer(look, "msaa"), _layer(look, "win32")
	lines = [f"A native helper, {look.helper}, looked at {_window(look)} from outside and changed nothing."]
	if look.problem:
		lines.append(f"It did not finish: {look.problem} What it found until then follows.")
	if look.helper == "uia-tree":
		lines.append(_uiaWords(uia))
	elif look.helper == "msaa-tree":
		lines.append(_msaaWords(msaa))
	elif look.helper == "win-controls":
		lines.append(_winWords(win))
	else:
		lines += [text for text in (_uiaWords(uia), _msaaWords(msaa), _winWords(win)) if text]
		lines.append(_verdict(uia, msaa, win))
	if look.truncated:
		reason = look.ending.get("reason")
		lines.append(
			"It stopped at its limit of " + ("time" if reason == "time" else "things to look at") + f", after {look.ending.get('nodes', 0)}: there is more in this window than was looked at.")
	nodes = look.of("node")
	if look.helper == "a11y-probe":
		lines.append("This helper only counts near the top of the window. For each element, ask for the helper that compares what each layer knows.")
	elif nodes and whole:
		names = {"uia": "What UI Automation reports", "msaa": "What MSAA reports", "win32": "The window's own child windows"}
		for layer in ("uia", "msaa", "win32"):
			own = [node for node in nodes if node.get("layer") == layer]
			if own:
				lines.append(f"{names[layer]}, {_count(len(own), 'line')}:")
				lines += [_nodeLine(node) for node in own]
	elif nodes:
		unnamed = [node for node in nodes if node.get("layer") == "uia" and node.get("focusable") and not node.get("name")]
		if unnamed:
			kinds = {}
			for node in unnamed:
				kind = str(node.get("localized") or node.get("typeName") or "element")
				kinds[kind] = kinds.get(kind, 0) + 1
			lines.append("Without a name, though the keyboard reaches them: " + ", ".join(_count(number, kind) for kind, number in sorted(kinds.items())) + ".")
		lines.append("That is the summary. For every element one by one, ask again and say: with every element.")
	return "\n".join(line for line in lines if line)


def noteText(look):
	"""One line for the program's access notes: what the look found, for the next inspection and for whoever writes
	a fix. "" where there is nothing to keep."""
	if not look.worked:
		return ""
	uia, msaa, win = _layer(look, "uia"), _layer(look, "msaa"), _layer(look, "win32")
	parts = []
	if uia is not None:
		parts.append(f"UI Automation names {uia.get('named', 0)} of {uia.get('nodes', 0)} elements" if uia.get("answers") else "UI Automation gives nothing")
	if msaa is not None:
		parts.append(f"MSAA names {msaa.get('named', 0)} of {msaa.get('nodes', 0)} objects" if msaa.get("answers") else "MSAA gives nothing")
		if msaa.get("ia2"):
			parts.append("it answers IAccessible2")
	if win is not None:
		parts.append(f"{win.get('nodes', 0)} child windows, {win.get('ownerDrawn', 0)} drawn by the program itself")
	if not parts:
		return ""
	cls = str(look.head.get("class") or "")
	return f"A native look ({look.helper}) at the window" + (f" of class {cls}" if cls else "") + " found: " + "; ".join(parts) + "."


# --- The question before a helper is run, and the file that says what a built helper is ---

def lookQuestion(name, entry, window="", why=""):
	"""What the user is asked before a helper is run. Always asked, whatever the settings say."""
	said = lastresort.saidName(name)
	return (
		(why + " " if why else "")
		+ f"Run {said} on {window or 'the window in front'}? This is VisionClaw's last resort, and rare. It is a small "
		f"separate program that came with VisionClaw. What it does: {str(entry.get('looks', '')).rstrip('.')}. It only looks: it "
		"presses nothing, changes nothing, writes no file and goes nowhere online, and it never reads what was typed "
		"into a field. VisionClaw checks first that the program is the one it was built with, and ends it after "
		f"{SECONDS + GRACE} seconds at the latest. What it finds is said to you and one line of it is written into "
		"VisionClaw's notes on this program.")


def aboutText(name, looks, imports, model="", reviewer="", request="", chain=None, when=""):
	"""ABOUT.md of a helper built on this computer, written by plain code from what the program imports."""
	lines = [f"# The native helper {name}", ""]
	lines.append(f"VisionClaw built this small program on this computer on {when}." if when else "VisionClaw built this small program on this computer.")
	if request:
		lines.append(f"You had asked: \"{request}\"")
	lines += ["", f"What it does: {looks}", "", "It only looks at one window and writes what it found as text. It changes nothing."]
	if model:
		lines.append(f"Its own lines were written by {model}" + (f" and read once more by {reviewer}" if reviewer else "") + "; the rest is a frame VisionClaw wrote.")
	if chain is not None:
		lines.append(f"It was built with {chain.said()}.")
	lines += ["", "What it imports from Windows, read from the program itself:"]
	for dll, names in sorted((imports or {}).items()):
		lines.append(f"- {dll}: {len(names)} functions" + ("" if dll.lower() == "kernel32.dll" else ": " + ", ".join(names)))
	lines += ["", f"To remove it, say: remove the {name} helper.", ""]
	return "\n".join(lines)
