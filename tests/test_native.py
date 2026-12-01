# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Native deep-query helpers as plain logic (claw/native.py, claw/nativebuild.py; docs/skillschain.md, Part 10): what
is C or C++ work, which model may write it (only the model for hard cases), where the compiler is on made-up
computers, what a compiler's messages mean (real messages of cl 19.44, kept as text), the checks of a model's lines
with every banned name, the check of what a built program imports against a stand-in for dumpbin, the manifest and a
changed checksum, the list, removal, what a look found said in words, the C++ in native/ read as text, and a helper
written and built link by link with a scripted model and stand-ins for the compiler and the programs.

Nothing is compiled, no helper is run, and no model is asked.

  python tests/test_native.py
"""
import datetime
import json
import os
import re
import shutil
import tempfile

import harness  # noqa: F401
from visionClaw.claw import debuglog, lastresort, native, nativebuild

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SOURCE = os.path.join(ROOT, "native")


def check(condition, message):
	if not condition:
		raise AssertionError(message)


class Done:
	def __init__(self, out="", err="", exit=0, ended="", seconds=0.1, problem=""):
		self.out, self.err, self.exit, self.ended, self.seconds, self.problem = out, err, exit, ended, seconds, problem


# --- What is C or C++ work, and which model does it ---

def testRecogniser():
	for text in ("write this in C++", "a cpp helper", "the header file vc.h", "why does MSVC say this", "fix nvdaHelper", "main.cpp",
			"a native helper for this window", "the linker says unresolved", "c plus plus"):
		check(native.isNative(text), f"{text!r} is C or C++ work")
	for text in ("write an add-on in python", "what is my c drive", "vitamin c++ok", "read the header of this table", "compile my notes into one file",
			"open the native language settings", ""):
		check(not native.isNative(text), f"{text!r} is no C or C++ work")


def entries():
	def entry(ident, name, quant, edge=False, abliterated=False):
		return {"id": ident, "name": name, "quant": quant, "edge": edge, "abliterated": abliterated, "role": "coder", "file": ident + ".gguf"}
	return [
		entry("qwen3.5-9b-coder", "Qwen3.5 9B", "Q4_K_M"), entry("qwen3.5-35b-a3b-coder", "Qwen3.5 35B A3B", "Q4_K_M"),
		entry("qwen3-14b", "Qwen3 14B", "Q4_K_M", edge=True), entry("qwen3-14b-q6", "Qwen3 14B", "Q6_K", edge=True)]


def testModel():
	models = entries()
	# The owner's computer on 2026-11-21: the 9B and two 35B models, no 14B. Nothing writes C++ then.
	check(native.modelFor(models, lambda entry: entry["id"] in ("qwen3.5-9b-coder", "qwen3.5-35b-a3b-coder")) is None, "no 14B on the disk: no model")
	said = native.modelMissingText(models)
	for part in ("only with its largest model", "not on this computer", "A smaller model is not tried", "NVDA+Alt+M", "Model for hard cases",
			"nothing is downloaded until you", "Nothing was written and nothing was built"):
		check(part in said, f"what is said where the 14B is missing has {part!r}: {said}")
	check("the other model" not in said and "coder model" not in said and "vision model" not in said, "no model's role is named")
	# With either quant on the disk it is that one; a larger everyday model never is.
	check(native.modelFor(models, lambda entry: entry["id"] == "qwen3-14b-q6")["id"] == "qwen3-14b-q6", "the Q6_K where only it is here")
	check(native.modelFor(models, lambda entry: True)["id"] == "qwen3-14b", "the Q4_K_M first where both are here")
	check(native.modelFor(models, lambda entry: True, "qwen3-14b-q6")["id"] == "qwen3-14b-q6", "the quant the user chose")
	check(native.modelFor(models, lambda entry: True, "none") is None, "none where the user chose None for hard cases")
	check("you chose None" in native.modelMissingText(models, "none"), "and that is said")
	check(native.modelFor([models[0], models[1]], lambda entry: True) is None, "a catalog without a model for hard cases")


# --- Where the compiler is ---

def makeComputer(base, version="14.44.35207", sdks=("10.0.22621.0", "10.0.26100.0"), cl=True, parts=("ucrt", "um", "shared")):
	vs = os.path.join(base, "BuildTools")
	os.makedirs(os.path.join(vs, "VC", "Auxiliary", "Build"))
	with open(os.path.join(vs, "VC", "Auxiliary", "Build", "Microsoft.VCToolsVersion.default.txt"), "w") as f:
		f.write(version + "\n")
	binFolder = os.path.join(vs, "VC", "Tools", "MSVC", version, "bin", "Hostx64", "x64")
	os.makedirs(binFolder)
	for name in (("cl.exe", "dumpbin.exe") if cl else ("dumpbin.exe",)):
		open(os.path.join(binFolder, name), "w").close()
	kit = os.path.join(base, "Kits", "10")
	for sdk in sdks:
		for part in parts:
			os.makedirs(os.path.join(kit, "Include", sdk, part))
	return vs, kit


def testToolchain():
	base = tempfile.mkdtemp()
	try:
		vs, kit = makeComputer(os.path.join(base, "a"))
		chain, why = native.toolchain(vs, kit)
		check(chain is not None and not why, f"found: {why}")
		check(chain.version == "14.44.35207" and chain.sdk == "10.0.26100.0", "the versions, the newest SDK")
		check(chain.cl.endswith(os.path.join("Hostx64", "x64", "cl.exe")), "the 64-bit compiler")
		check(len(chain.include) == 4 and len(chain.lib) == 3, "the folders the Developer Command Prompt names")
		check(all(part in " ".join(chain.include) for part in ("ucrt", "um", "shared")) and "lib" + os.sep + "x64" in chain.lib[0], "which folders")
		arguments = native.compileArguments(chain, "main.cpp", "out.exe", "obj")
		check("/MT" in arguments and "/std:c++17" in arguments and "main.cpp" in arguments and "/Feout.exe" in arguments, "the compiler's arguments")
		check(arguments.index("/link") < arguments.index("oleacc.lib") and any(a.startswith("/LIBPATH:") for a in arguments), "the linker's part")
		check(all(isinstance(argument, str) for argument in arguments), "a list of texts, for a run without a shell")
		check("14.44.35207" in chain.said() and "10.0.26100.0" in chain.said(), "said")
		# What can be missing, each with a sentence and nothing installed.
		none, why = native.toolchain("", kit)
		check(none is None and "does not install" in why, "no build tools")
		vs2, kit2 = makeComputer(os.path.join(base, "b"), cl=False)
		check(native.toolchain(vs2, kit2)[0] is None and "compiler" in native.toolchain(vs2, kit2)[1], "no compiler")
		vs3, kit3 = makeComputer(os.path.join(base, "c"), parts=("ucrt", "um"))
		check(native.toolchain(vs3, kit3)[0] is None and "Windows SDK" in native.toolchain(vs3, kit3)[1], "an SDK without all its headers")
		check(native.toolchain(vs, "")[0] is None, "no SDK")
	finally:
		shutil.rmtree(base, ignore_errors=True)


# --- What a compiler's messages mean. Real output of cl 19.44 and link, read on the owner's computer on 2026-11-21. ---

REAL = (
	("a.cpp(1): fatal error C1083: Cannot open include file: 'nothere.h': No such file or directory", "missing-include", "C1083", 1),
	("b.cpp(1): error C2065: 'undeclaredName': undeclared identifier", "undeclared", "C2065", 1),
	("c.cpp(2): error C2660: 'f': function does not take 2 arguments\nc.cpp(2): error C3861: 'notAFunction': identifier not found", "wrong-arguments", "C2660", 2),
	("d.cpp(2): error C2143: syntax error: missing ';' before 'return'", "syntax", "C2143", 2),
	("e.obj : error LNK2019: unresolved external symbol \"void __cdecl missing(int)\" (?missing@@YAXH@Z) referenced in function main\n"
		"C:\\work\\e.exe : fatal error LNK1120: 1 unresolved externals", "unresolved", "LNK2019", 0),
	("f.cpp(1): error C2440: 'initializing': cannot convert from 'S' to 'int'", "wrong-arguments", "C2440", 1),
	("g.cpp(2): error C2039: 'nothere': is not a member of 'std::basic_string<char,std::char_traits<char>,std::allocator<char>>'", "undeclared", "C2039", 2),
	("c1xx: fatal error C1083: Cannot open compiler generated file: 'C:\\work\\o\\e.obj': No such file or directory", "cannot-write", "C1083", 0),
	("h.cpp(3): error C9999: something this table does not know", "other", "C9999", 3),
)


def testCompiler():
	for text, category, code, line in REAL:
		errors = native.diagnostics("Microsoft (R) C/C++ Optimizing Compiler\nx.cpp\n" + text + "\n")
		check(errors and errors[0]["code"] == code and errors[0]["line"] == line, f"read from {text[:40]!r}: {errors[:1]}")
		found, sentence, hint, following = native.compilerCategory(errors)
		check(found == category, f"{code}: wanted {category}, got {found}")
		check(sentence and sentence[0].isupper(), f"{category} has a sentence for the user")
		# A hint is general words: no code, no name from the message, no example.
		for sign in ("(", ";", "#", "::", "'", "\"", "for example", "such as", "like "):
			check(sign not in hint, f"the hint of {category} holds {sign!r}: {hint}")
	check(native.compilerCategory(native.diagnostics(REAL[2][0]))[0] == "wrong-arguments", "the first error decides")
	check(native.compilerCategory(native.diagnostics(REAL[8][0]))[1].startswith("The compiler said: something this table"), "an unknown error keeps the compiler's line")
	check(native.compilerCategory(native.diagnostics(REAL[7][0]))[3] == "stop", "a folder that cannot be written is not tried again")
	check(native.diagnostics("x.cpp\nGenerating code\nFinished generating code\n") == [], "no errors in a clean build")
	check(native.compilerCategory([]) == ("", "", "", "stop"), "nothing to sort")
	twice = native.diagnostics(REAL[1][0] + "\n" + REAL[1][0])
	check(len(twice) == 1, "the same error once")
	for name, codes, sentence, hint, following in native.COMPILER_CATEGORIES:
		check(codes and sentence and hint and following == "retry", f"{name} is whole")


# --- The checks of a model's lines ---

GOOD = (
	"\treturn isKind(seen, \"button\") && seen.name.empty();",
	"\tif (!seen.focusable) return false;\n\tif (seen.password) return false;\n\treturn contains(seen.name, L\"save\") || equals(seen.id, L\"btnSave\");",
	"\t// the buttons of the toolbar\n\tif (seen.depth > 6) return false;\n\treturn isKind(seen, \"button\") && has(seen, \"invoke\") && startsWith(seen.cls, L\"Tool\");",
	"\treturn seen.control && seen.enabled && !seen.offscreen && seen.name.size() > 0;",
)


def testBody():
	for body in GOOD:
		check(native.checkBody(body) == [], f"a sound body was refused: {native.checkBody(body)}")
	# Every banned name is refused, wherever it stands, and with the endings Windows gives its functions.
	for name in native.BANNED:
		for call in (f"\t{name}(0);\n\treturn true;", f"\tauto x = {name};\n\treturn true;"):
			check(native.checkBody(call), f"{name} was let through in {call!r}")
	for name in ("CreateProcessW", "ShellExecuteExW", "LoadLibraryA", "SendMessageW", "SetWindowsHookExW", "RegSetValueExW", "URLDownloadToFileW", "DeleteFileW"):
		check(any(name[:8] in problem for problem in native.checkBody(f"\t{name}(0);\n\treturn true;")), f"{name} was let through")
	refused = {
		"a loop": "\tfor (int i = 0; i < 3; i++) {}\n\treturn true;", "a while": "\twhile (true) {}\n\treturn true;",
		"a pointer call": "\treturn seen.element->get_CurrentName(nullptr) == 0;", "an include": "#include <fstream>\n\treturn true;",
		"a define": "#define X system\n\treturn true;", "an unknown call": "\treturn helper(seen);", "a mark of the frame": "\treturn true; //@@BODY@@",
		"an index": "\treturn seen.name[0] == L'a';", "an address": "\tconst vc::Seen* p = &seen;\n\treturn true;", "new": "\tint* p = new int;\n\treturn true;",
		"no return": "\tisKind(seen, \"button\");", "a lambda's try": "\ttry { return true; } catch (...) { return false; }",
		"nothing": "   ", "a method that is none": "\treturn seen.name.erase() == L\"\";", "a namespace call": "\treturn std::system(\"dir\") == 0;",
		"a static": "\tstatic int calls = 0;\n\treturn true;",
	}
	for what, body in refused.items():
		check(native.checkBody(body), f"{what} was let through: {body!r}")
	check(native.checkBody("\treturn true;\n" * 200), "too long")
	# What stands in a comment or in a text is not held against the lines.
	check(native.checkBody("\t// not a system call\n\treturn contains(seen.name, L\"system for you\");") == [], "words in a comment and in a text")
	# A problem is said once, in a sentence.
	problems = native.checkBody("\tsystem(\"a\"); system(\"b\");\n\treturn true;")
	check(len(problems) == len(set(problems)) and all(problem.endswith(".") for problem in problems), "each problem once, as a sentence")
	# The model's answer, tidied: fences and a header it wrote are taken off, tabs put in.
	check(native.bodyLines("```cpp\nreturn true;\n```") == "\treturn true;", "fences taken off")
	check(native.bodyLines("static bool wanted(const vc::Seen& seen) {\n    return isKind(seen, \"list\");\n}") == "\treturn isKind(seen, \"list\");", "its own header taken off")
	check(native.bodyLines("\n\n  if (seen.password) return false;\n\n  return true;\n\n") == "\tif (seen.password) return false;\n\n\treturn true;", "indented with tabs")


def testTidy():
	"""What plain code corrects in a model's lines (native.tidyBody): what Qwen3 14B really wrote on 2026-11-23."""
	for wrote, becomes, count in (
			('\tif (isKind(seen, "button") && empty(seen.name())) return true;\n\treturn false;',
				'\tif (isKind(seen, "button") && seen.name.empty()) return true;\n\treturn false;', 2),
			('\tif (isKind(seen, "button") && empty(seen.name)) return true; return false;',
				'\tif (isKind(seen, "button") && seen.name.empty()) return true; return false;', 1),
			('\tif (isKind(seen, "button") && startsWith(seen.name(), L"Save")) return true;\n\treturn false;',
				'\tif (isKind(seen, "button") && startsWith(seen.name, L"Save")) return true;\n\treturn false;', 1),
			('\treturn seen.focusable() && !empty(seen.cls)', '\treturn seen.focusable && !seen.cls.empty();', 3),
			('\treturn isKind(seen, "check box")', '\treturn isKind(seen, "check box");', 1),
			# The dot left out, as the engine's setting against repeating made the model write it when it was asked as prose.
			('\treturn seen.focusable && empty(seen name)', '\treturn seen.focusable && seen.name.empty();', 3),
			# A fact named alone is the element's: the lines have no names of their own. Inside quotes it is a word.
			('\tif (isKind(seen, "edit") && has(seen, "value") && password) return true; return false;',
				'\tif (isKind(seen, "edit") && has(seen, "value") && seen.password) return true; return false;', 1),
			('\tif (isKind(seen, "button") && !enabled) return true; return false;',
				'\tif (isKind(seen, "button") && !seen.enabled) return true; return false;', 1),
			('\treturn isKind(seen, "custom control") && contains(name, L"name") && depth > 1;',
				'\treturn isKind(seen, "custom control") && contains(seen.name, L"name") && seen.depth > 1;', 1)):
		tidied, notes = native.tidyBody(wrote)
		check(tidied == becomes and len(notes) == count, f"tidyBody: {wrote!r} became {tidied!r} with {notes}")
		check(native.checkBody(tidied) == [], f"the tidied lines pass the checks: {tidied!r}: {native.checkBody(tidied)}")
	# What is right is left as it is.
	for kept in (
			'\treturn isKind(seen, "button") && seen.name.empty();', '\tif (seen.depth > 2) return true;\n\treturn false;',
			'\tif (has(seen, "toggle")) {\n\t\treturn true;\n\t}\n\treturn false;', ''):
		check(native.tidyBody(kept) == (kept, []), f"tidyBody leaves alone: {kept!r}: {native.tidyBody(kept)}")
	# A call that is no fact of the element stays a call, and is refused as before.
	tidied, _notes = native.tidyBody('\treturn seen.secret() && system("x");')
	check("seen.secret()" in tidied and bool(native.checkBody(tidied)), "what is no fact of the element is not corrected into one")


def testFrame():
	with open(os.path.join(SOURCE, "frame", "uia-filter.cpp"), encoding="utf-8") as f:
		frame = f.read()
	source = native.frameSource(frame, "built-toolbar", 'it lists "toolbar" buttons in C:\\x', "\treturn true;")
	check('NAME = "built-toolbar"' in source and "\treturn true;" in source and "@@" not in source.replace("//@@BODY-BEGINS@@", "").replace("//@@BODY-ENDS@@", ""), "the marks are filled in")
	check("it lists 'toolbar' buttons in C:/x" in source, "a text cannot end the quotes it stands in")
	check(source.count("static bool wanted(") == 1, "one function for the model's lines")
	try:
		native.frameSource("no marks here", "a", "b", "c")
		check(False, "a frame without its marks was used")
	except native.NativeError:
		pass


# --- What a built program imports ---

DUMPBIN = """
Dump of file out.exe

File Type: EXECUTABLE IMAGE

  Section contains the following imports:

    ole32.dll
             140024348 Import Address Table
             1400337B8 Import Name Table
                     0 time date stamp
                     0 Index of first forwarder reference

                          2B CoCreateInstance
                          61 CoInitializeEx
                          91 CoUninitialize

    OLEAUT32.dll
             1400242A0 Import Address Table
             140033710 Import Name Table
                     0 time date stamp
                     0 Index of first forwarder reference

                             Ordinal     6
                             Ordinal     8
                             Ordinal     9
                             Ordinal     7

    USER32.dll
             1400242C8 Import Address Table
             140033738 Import Name Table
                     0 time date stamp
                     0 Index of first forwarder reference

                         214 IsWindow
                         1CC GetWindowRect
%s
    KERNEL32.dll
             140024000 Import Address Table
             140033470 Import Name Table
                     0 time date stamp
                     0 Index of first forwarder reference

                         650 WriteFile
                         2F4 GetStdHandle
                         326 GetTickCount64
%s
  Summary

        3000 .data
"""


def testImports():
	found = native.importsOf(DUMPBIN % ("", ""))
	check(found == {
		"ole32.dll": ["CoCreateInstance", "CoInitializeEx", "CoUninitialize"], "oleaut32.dll": ["#6", "#7", "#8", "#9"],
		"user32.dll": ["GetWindowRect", "IsWindow"], "kernel32.dll": ["GetStdHandle", "GetTickCount64", "WriteFile"]}, f"read: {found}")
	check(native.checkImports(found) == [], f"what a helper may import: {native.checkImports(found)}")
	cases = {
		"SendInput": DUMPBIN % ("                         2E1 SendInput\n", ""),
		"PostMessageW": DUMPBIN % ("                         2E1 PostMessageW\n", ""),
		"SetWindowsHookExW": DUMPBIN % ("                         2E1 SetWindowsHookExW\n", ""),
		"CreateRemoteThread": DUMPBIN % ("", "                         0F1 CreateRemoteThread\n"),
		"WriteProcessMemory": DUMPBIN % ("", "                         0F1 WriteProcessMemory\n"),
		"CreateProcessW": DUMPBIN % ("", "                         0F1 CreateProcessW\n"),
		"DeleteFileW": DUMPBIN % ("", "                         0F1 DeleteFileW\n"),
		"CreateThread": DUMPBIN % ("", "                         0F1 CreateThread\n"),
		"WS2_32.dll": DUMPBIN % ("\n    WS2_32.dll\n             1 Import Address Table\n\n                          73 WSAStartup\n", ""),
		"ADVAPI32.dll": DUMPBIN % ("\n    ADVAPI32.dll\n             1 Import Address Table\n\n                          73 RegSetValueExW\n", ""),
		"by its number": DUMPBIN % ("                             Ordinal   123\n", ""),
	}
	for what, text in cases.items():
		problems = native.checkImports(native.importsOf(text))
		check(problems and any(what.lower() in problem.lower() or "#123" in problem for problem in problems), f"{what} was let through: {problems}")
	check(native.checkImports({}) and native.checkImports(native.importsOf("nothing a dump has")), "what cannot be read is refused")
	# A library of which nothing could be read is refused, not passed.
	check(native.checkImports({"user32.dll": []}), "a library with no functions read")
	check(native.checkImports({"oleaut32.dll": ["#2"]}), "another number of oleaut32")
	for name in ("GetProcAddress", "LoadLibraryExW", "TerminateProcess", "OpenProcess", "WriteFile"):
		check(name in native.ALLOWED_IMPORTS["kernel32.dll"], f"{name} is what the static C runtime or the frame imports")
	check(not (native.BANNED_IMPORTS & set().union(*native.ALLOWED_IMPORTS.values())), "nothing is both allowed and never allowed")


# --- The manifest, the checksum, the list, removal ---

HEAD = {"kind": "helper", "name": "compare-views", "version": "1.0.0", "hwnd": 1234, "class": "MixerWindow", "program": "mixer.exe",
	"title": "Sound Mixer", "hung": False}
UIA = [
	{"kind": "node", "layer": "uia", "depth": 0, "name": "Sound Mixer", "type": 50032, "typeName": "window", "localized": "window", "control": True,
		"focusable": True, "focused": False, "enabled": True, "offscreen": False, "password": False, "patterns": ["window"], "rect": [0, 0, 800, 600]},
	{"kind": "node", "layer": "uia", "depth": 1, "name": "", "type": 50000, "typeName": "button", "localized": "button", "class": "KnobButton", "id": "mute",
		"control": True, "focusable": True, "focused": True, "enabled": True, "offscreen": False, "password": False, "patterns": ["invoke"], "rect": [1, 2, 3, 4]},
	{"kind": "node", "layer": "uia", "depth": 1, "name": "Volume", "type": 50015, "typeName": "slider", "localized": "slider", "control": True, "focusable": True,
		"focused": False, "enabled": False, "offscreen": True, "password": False, "accessKey": "Alt+V", "help": "Sets the volume", "patterns": ["range value"], "rect": [1, 2, 3, 4]},
	{"kind": "node", "layer": "uia", "depth": 2, "name": "Password", "type": 50004, "typeName": "edit", "localized": "edit", "control": True, "focusable": True,
		"focused": False, "enabled": True, "offscreen": False, "password": True, "labelledBy": "Password:", "patterns": [], "rect": [1, 2, 3, 4]}]
MSAA = [{"kind": "node", "layer": "msaa", "depth": 0, "name": "Sound Mixer", "role": 10, "roleText": "client", "state": 0, "states": ["focusable"], "children": 2},
	{"kind": "node", "layer": "msaa", "depth": 1, "name": "", "role": 43, "roleText": "push button", "state": 0, "states": [], "action": "Press", "children": 0}]
WIN = [{"kind": "node", "layer": "win32", "depth": 1, "hwnd": 5, "class": "Button", "id": 7, "visible": True, "enabled": True, "ownerDraw": True, "hasStrings": True,
		"virtualList": False, "typed": False, "password": False, "text": "Mute"},
	{"kind": "node", "layer": "win32", "depth": 1, "hwnd": 6, "class": "Edit", "id": 8, "visible": True, "enabled": True, "ownerDraw": False, "hasStrings": True,
		"virtualList": False, "typed": True, "password": True}]
LAYERS = [
	{"kind": "layer", "name": "uia", "answers": True, "nodes": 14, "named": 9, "controls": 12, "focusable": 6, "focusableUnnamed": 2, "deepest": 4},
	{"kind": "layer", "name": "msaa", "answers": True, "nodes": 5, "named": 3, "focusable": 2, "focusableUnnamed": 1, "deepest": 2, "askedForIa2": 5, "ia2": 0},
	{"kind": "layer", "name": "win32", "answers": True, "nodes": 5, "visible": 5, "ownerDrawn": 2, "virtualLists": 1, "typed": 1, "deepest": 1}]
END = {"kind": "end", "nodes": 24, "truncated": False, "reason": "", "ms": 40}


def lines(*records):
	return "".join(json.dumps(record) + "\n" for record in records)


def makeShipped(folder, names=("uia-tree", "compare-views")):
	os.makedirs(folder, exist_ok=True)
	helpers = {}
	for name in names:
		with open(os.path.join(folder, name + ".exe"), "wb") as f:
			f.write(("a program called " + name).encode())
		helpers[name] = {"file": name + ".exe", "sha256": native.sha256(os.path.join(folder, name + ".exe")), "size": os.path.getsize(os.path.join(folder, name + ".exe")),
			"version": "1.0.0", "looks": "it looks at one window and reports what it finds", "imports": {"kernel32.dll": ["WriteFile"]}}
	with open(os.path.join(folder, native.MANIFEST), "w", encoding="utf-8") as f:
		json.dump({"version": 1, "built": "2026-11-21", "toolchain": "made up", "helpers": helpers}, f)


class Store:
	def __init__(self):
		self.kept, self.saved = {"tools": [{"id": "coreutils"}]}, 0

	def data(self):
		return self.kept

	def save(self):
		self.saved += 1


def testHelpers():
	base = tempfile.mkdtemp()
	try:
		shipped, data = os.path.join(base, "shipped"), os.path.join(base, "data")
		makeShipped(shipped)
		ran = []

		def run(path, arguments, cancel=None, timeout=0, maxOutput=0):
			ran.append((path, list(arguments), timeout))
			if "--selftest" in arguments:
				return Done(lines({"kind": "selftest", "name": "x", "ok": True, "checks": ["writer: ok", "options: ok"]}))
			return Done(lines(HEAD, *UIA, *MSAA, *WIN, *LAYERS, END) + "not json at all\n{\"no kind\": 1}\n{broken\n")

		store = Store()
		today = [datetime.date(2026, 11, 21)]
		helpers = native.Helpers(shipped, data, store=store, run=run, clock=lambda: today[0])
		check(helpers.names() == ["uia-tree", "compare-views"], f"the helpers the manifest names: {helpers.names()}")
		path = helpers.locate("compare-views")
		check(os.path.isabs(path) and path.endswith("compare-views.exe"), "its full path")
		look = helpers.look("compare-views", 1234, request="use the native helper on this window")
		check(look.worked and not look.problem and len(look.records) == 13, f"read: {len(look.records)} lines, {look.problem!r}")
		check(ran[-1][1] == ["--hwnd", "1234", "--max-nodes", "2000", "--max-depth", "12", "--timeout", "20"], f"only the window's number and the limits reach it: {ran[-1][1]}")
		check(ran[-1][2] == native.SECONDS + native.GRACE, "ended a little after its own time at the latest")
		record = helpers.record("compare-views")
		check(record["kind"] == native.KIND and record["lastUsed"] == "2026-11-21" and record["uses"] == 1 and "native helper" in record["request"], f"kept in the list: {record}")
		check(store.kept["tools"] == [{"id": "coreutils"}] and store.saved >= 1, "beside the tools that were downloaded, which are as they were")
		check(helpers.selftest("uia-tree") == (True, "writer: ok; options: ok"), "its own check")

		# A changed program is never run.
		with open(os.path.join(shipped, "uia-tree.exe"), "ab") as f:
			f.write(b"!")
		before = len(ran)
		for call in (lambda: helpers.locate("uia-tree"), lambda: helpers.look("uia-tree", 1), lambda: helpers.selftest("uia-tree")):
			try:
				call()
				check(False, "a changed program was used")
			except native.NativeError as e:
				check("was changed" in str(e) and "not run" in str(e), f"said: {e}")
		check(len(ran) == before, "nothing was started")
		for name, part in (("nothing-here", "no native helper called"),):
			try:
				helpers.locate(name)
				check(False, "an unknown helper")
			except native.NativeError as e:
				check(part in str(e), str(e))
		os.remove(os.path.join(shipped, "uia-tree.exe"))
		try:
			helpers.locate("uia-tree")
			check(False, "a missing program")
		except native.NativeError as e:
			check("not in this copy" in str(e), str(e))

		# How a look can end badly, each said in a sentence.
		outcomes = {
			"It was stopped.": Done("", ended="stopped", exit=None), "did not finish in its time": Done("", ended="timeout", exit=None),
			"wrote more than it may": Done("", ended="too-much", exit=None), "does not answer": Done(lines(HEAD, {"kind": "error", "code": "hung", "message": "The program of this window does not answer, so nothing was asked of it."}), exit=6),
			"no such window": Done("", exit=3), "interface it needs": Done("", exit=4), "no number a helper ends with": Done("", exit=-1073741819),
			"without saying that it had finished": Done(lines(HEAD, *UIA), exit=0)}
		for part, done in outcomes.items():
			helpers.run = lambda path, arguments, done=done, **options: done
			found = helpers.look("compare-views", 1)
			check(part in found.problem and not found.worked, f"wanted {part!r}, got {found.problem!r}")
		helpers.run = run

		# Said, removed, turned back on.
		said = helpers.infoText()
		for part in ("2 native helpers", "only looks", "asks you every time", "compare-views:", "came with VisionClaw", "last used on 2026-11-21",
				"its program is not in this copy", "remove the compare-views helper", "remove all your native helpers"):
			check(part in said, f"the list has {part!r}: {said}")
		question = helpers.removeQuestion(["compare-views"])
		check("deletes the program" in question and "Nothing else on the computer is changed" in question and "turn the helper back on" in question, question)
		check("all 2 native helpers" in helpers.removeQuestion(["a", "b"]), "all of them")
		said = helpers.remove("compare-views")
		check("was removed" in said and not os.path.exists(os.path.join(shipped, "compare-views.exe")), said)
		check(helpers.state("compare-views") == native.REMOVED and helpers.record("compare-views")["removed"] == "2026-11-21", "written down")
		try:
			helpers.locate("compare-views")
			check(False, "a removed helper was used")
		except native.NativeError as e:
			check("turn the compare-views helper back on" in str(e), str(e))
		check("removed on 2026-11-21" in helpers.infoText(), "said in the list")
		check("its program is not in this copy" in helpers.turnOn("compare-views") and helpers.state("compare-views") == native.ON, "turned on, and that its file is gone is said")
		makeShipped(shipped)
		check(helpers.locate("compare-views"), "after VisionClaw was installed again it is used again")
		helpers.remove("compare-views")
		makeShipped(shipped)
		try:
			helpers.locate("compare-views")
			check(False, "a removed helper came back by itself")
		except native.NativeError:
			pass
		check("no native helper called" in helpers.remove("nothing-here"), "what is not there is not removed")
		# A helper that came with VisionClaw is never offered for removal by itself; one built here is, once, after 60 days.
		check(helpers.unused() == "", "nothing to offer")
		check(native.Helpers(os.path.join(base, "empty")).infoText().startswith("This copy of VisionClaw has no native helpers"), "a copy without helpers")
		try:
			native.Helpers(shipped, data).look("uia-tree", 1)
			check(False, "run without a runner")
		except native.NativeError:
			pass

		# What build.py asks: a program the manifest does not name, or that is not the one it names.
		check(native.unlisted(shipped) == [], "all listed")
		open(os.path.join(shipped, "extra.exe"), "wb").close()
		open(os.path.join(shipped, "hook.dll"), "wb").close()
		with open(os.path.join(shipped, "uia-tree.exe"), "ab") as f:
			f.write(b"?")
		found = dict(native.unlisted(shipped))
		check(set(found) == {"extra.exe", "hook.dll", "uia-tree.exe"}, f"what is not listed: {found}")
		check("does not name it" in found["extra.exe"] and "SHA-256" in found["uia-tree.exe"], "and why")
		os.remove(os.path.join(shipped, native.MANIFEST))
		check(all("no sound MANIFEST" in why for _name, why in native.unlisted(shipped)), "without a manifest every program is unlisted")
		for bad in ({}, {"helpers": {"Bad Name": {}}}, {"helpers": {"a-b": {"file": "x.exe", "sha256": "12", "size": 0, "looks": ""}}}):
			check(native.checkManifest(bad), f"a manifest that is not sound: {bad}")
	finally:
		shutil.rmtree(base, ignore_errors=True)


def testSaid():
	look = native.Look("compare-views", [HEAD] + UIA + MSAA + WIN + LAYERS + [END])
	said = native.said(look)
	for part in ("looked at the window Sound Mixer of mixer.exe from outside and changed nothing", "UI Automation reports 14 elements, 9 of them with a name",
			"The keyboard can reach 6 of them, and 2 of those have no name", "MSAA reports 5 objects, 3 of them with a name", "IAccessible2",
			"5 child windows of its own", "2 are drawn by the program itself", "1 list keeps no text of its own", "UI Automation knows most here",
			"Without a name, though the keyboard reaches them: 1 button", "with every element"):
		check(part in said, f"the summary has {part!r}:\n{said}")
	check("Level" not in said, "the summary lists no element")
	whole = native.said(look, whole=True)
	for part in ("What UI Automation reports, 4 lines:", "Level 1: button, no name, automation id mute, class KnobButton, has the focus, patterns: invoke.",
			"Level 1: slider, Volume, the keyboard can reach it, unavailable, off the screen, access key Alt+V, help text: Sets the volume, patterns: range value.",
			"holds a password", "labelled by Password:", "What MSAA reports, 2 lines:", "push button, no name, default action Press",
			"The window's own child windows, 2 lines:", "class Button, label Mute, number 7, drawn by the program itself", "holds a password, not read"):
		check(part in whole, f"the whole list has {part!r}:\n{whole}")
	check(whole.count("Level ") == 8, "every element, none left out")
	for text in (said, whole):
		for sign in ("**", "##", "`", "look at the", "as you can see", "click the"):
			check(sign not in text, f"{sign!r} in what is said")
	# Which layer knows most is counted by what the keyboard reaches that has a name, not by names alone.
	fair = native.Look("compare-views", [HEAD, {"kind": "layer", "name": "uia", "answers": True, "nodes": 22, "named": 17, "focusable": 15, "focusableUnnamed": 5, "deepest": 3},
		{"kind": "layer", "name": "msaa", "answers": True, "nodes": 214, "named": 188, "focusable": 21, "focusableUnnamed": 8, "deepest": 5, "askedForIa2": 60, "ia2": 0}, END])
	check("know about the same here" in native.said(fair), native.said(fair))
	hidden = native.Look("msaa-tree", [HEAD, {"kind": "layer", "name": "msaa", "answers": True, "nodes": 0, "named": 0, "notShown": 3}, END])
	check("MSAA reports nothing that is shown in this window; 3 objects it has are marked as not shown." in native.said(hidden), native.said(hidden))
	check(native.wantsAll("with every element") and native.wantsAll("dump the tree") and not native.wantsAll("use the native helper on this window"), "who asks for all of it")
	stopped = native.Look("uia-tree", [HEAD, UIA[0], LAYERS[0], dict(END, truncated=True, reason="nodes", nodes=2000)])
	check("stopped at its limit of things to look at, after 2000" in native.said(stopped), "a limit is said")
	check("limit of time" in native.said(native.Look("uia-tree", [HEAD, LAYERS[0], dict(END, truncated=True, reason="time")])), "and the limit of time")
	nothing = native.Look("compare-views", [HEAD, {"kind": "layer", "name": "uia", "answers": False, "nodes": 0, "named": 0},
		{"kind": "layer", "name": "msaa", "answers": False, "nodes": 0, "named": 0}, {"kind": "layer", "name": "win32", "answers": True, "nodes": 0}, END])
	said = native.said(nothing)
	check("UI Automation gave nothing" in said and "MSAA gave nothing" in said and "no child windows of its own" in said and "NVDA+Alt+O" in said, said)
	failed = native.Look("uia-tree", [], problem="There was no such window any more.")
	check(native.said(failed) == "The native helper did not look: There was no such window any more.", "a look that did not happen")
	note = native.noteText(look)
	check(note == "A native look (compare-views) at the window of class MixerWindow found: UI Automation names 9 of 14 elements; MSAA names 3 of 5 objects; "
		"5 child windows, 2 drawn by the program itself.", note)
	check(native.noteText(failed) == "", "nothing is kept of a look that did not work")
	question = native.lookQuestion("compare-views", {"looks": "it compares three layers."}, "the window Sound Mixer")
	for part in ("last resort", "rare", "only looks", "never reads what was typed", "30 seconds", "the window Sound Mixer", "it compares three layers"):
		check(part in question, f"the question has {part!r}")
	about = native.aboutText("built-x", "it looks.", {"kernel32.dll": ["WriteFile"], "user32.dll": ["IsWindow"]}, model="Qwen3 14B (Q4_K_M)", request="write a native helper", when="2026-11-21")
	check("Qwen3 14B" in about and "user32.dll: 1 functions: IsWindow" in about and "remove the built-x helper" in about and "It changes nothing" in about, about)


# --- The C++ in native/, read as text ---

def testSources():
	files = []
	for dirpath, _dirnames, names in os.walk(SOURCE):
		files += [os.path.join(dirpath, name) for name in names if name.endswith((".h", ".cpp"))]
	check(len(files) == 10, f"four shared headers, five helpers and the frame: {len(files)}")
	for path in files:
		with open(path, encoding="utf-8") as f:
			text = f.read()
		name = os.path.relpath(path, SOURCE)
		check("GNU General Public License, version 2 or later" in text, f"{name} has the licence")
		flat = " ".join(text.replace("//", " ").split())
		check("Microsoft Learn" in flat and "2026-11-21" in flat, f"{name} says where its calls were read, and when")
		code = re.sub(r"//[^\n]*|/\*.*?\*/", " ", text, flags=re.DOTALL)
		code = re.sub(r'L?"(?:[^"\\\n]|\\.)*"', '""', code)
		for banned in ("SendInput", "keybd_event", "mouse_event", "PostMessage", "SetWindowsHookEx", "CreateProcess", "ShellExecute", "WinExec", "WriteProcessMemory",
				"ReadProcessMemory", "CreateRemoteThread", "VirtualAllocEx", "LoadLibrary", "GetProcAddress", "RegSetValue", "RegCreateKey", "DeleteFile", "CopyFile", "MoveFile",
				"CreateFile", "fopen", "ofstream", "socket", "WSAStartup", "InternetOpen", "URLDownloadToFile", "accDoDefaultAction", "accSelect", "put_accValue",
				"GetCurrentPattern", "GetCachedPattern", "SetFocus", "SetValue", "DoDefaultAction", "UIA_ValueValuePropertyId", "get_CurrentValue", "get_CachedValue"):
			check(not re.search(r"(?<![A-Za-z0-9_])" + banned, code), f"{name} uses {banned}")
		check(not re.search(r"(?<![A-Za-z0-9_])SendMessage(?!Timeout)", code), f"{name} uses SendMessage without a time limit")
	with open(os.path.join(SOURCE, "common", "msaa.h"), encoding="utf-8") as f:
		msaa = f.read()
	check("E89F726E-C4F4-4c19-BB19-B647D7FA8478" in msaa and "0xE89F726E, 0xC4F4, 0x4c19" in msaa, "IAccessible2's id as it was read")
	check("settingRole(role) && !isProtected" in msaa, "a value only where it is a setting and not protected")
	with open(os.path.join(SOURCE, "common", "win.h"), encoding="utf-8") as f:
		win = f.read()
	check("if (!typed) line.str(\"text\", caption(window));" in win, "the text of a field that holds typed text is never asked for")
	# The manifest in the repository names the five, each with a checksum, and what each imports is what a helper may.
	manifest = native.readManifest(SOURCE)
	check(manifest is not None and sorted(manifest["helpers"]) == ["a11y-probe", "compare-views", "msaa-tree", "uia-tree", "win-controls"], "the manifest names the five")
	for name, entry in manifest["helpers"].items():
		check(native.checkImports(entry["imports"]) == [], f"{name} imports only what a helper may: {native.checkImports(entry['imports'])}")
		check(name in [helper for helper, _said, _words in lastresort.HELPERS], f"{name} can be asked for in words")
	# Where the helpers were built into the add-on, they are the ones the manifest names.
	built = os.path.join(ROOT, "addon", "native")
	if os.path.isfile(os.path.join(built, native.MANIFEST)):
		check(native.unlisted(built) == [], f"addon/native holds what is not listed: {native.unlisted(built)}")
		with open(os.path.join(built, native.MANIFEST), encoding="utf-8") as a, open(os.path.join(SOURCE, native.MANIFEST), encoding="utf-8") as b:
			check(a.read() == b.read(), "the add-on's manifest is the repository's")
	else:
		print("  (addon/native is not built here: python tools/build_native.py)")


# --- A helper written and built link by link, with a scripted model and stand-ins ---

class Chain(native.Toolchain):
	def __init__(self):
		native.Toolchain.__init__(self, r"C:\vs\cl.exe", r"C:\vs\dumpbin.exe", [r"C:\inc"], [r"C:\lib"], "14.44.35207", "10.0.26100.0")


class Built:
	"""A made-up computer for one build: the model's answers in order, what the compiler says each round, what the
	built program imports, and the user's answers to the three questions."""

	def __init__(self, base, answers, compiler=(), imports=DUMPBIN % ("", ""), yes=(True, True, True), model="Qwen3 14B (Q4_K_M)",
			chain=True, tried=None, selftest=True):
		makeShipped(os.path.join(base, "shipped"), names=("uia-tree",))
		self.answers, self.compiler, self.imports, self.yes, self.selftest = list(answers), list(compiler), imports, list(yes), selftest
		self.asked, self.said, self.prompts, self.compiled, self.ran = [], [], [], 0, []
		self.helpers = native.Helpers(os.path.join(base, "shipped"), os.path.join(base, "data"), store=Store(), run=self.run, clock=lambda: datetime.date(2026, 11, 21))
		self.env = nativebuild.Env(
			tried=lastresort.Tried(tried or {}), findToolchain=lambda: ((Chain(), "") if chain else (None, "Microsoft's C++ build tools were not found on this computer. VisionClaw does not install them.")),
			model=lambda: ((model, "") if model else (None, native.modelMissingText(entries()))), write=self.write, run=self.run, agree=self.agree,
			say=self.said.append, check=lambda: None, helpers=self.helpers, source=SOURCE, window=(4321, "the window Sound Mixer of mixer"),
			clock=lambda: datetime.date(2026, 11, 21))

	def write(self, system, user):
		self.prompts.append((system, user))
		return self.answers.pop(0)

	def agree(self, question):
		self.asked.append(question)
		return self.yes[len(self.asked) - 1]

	def run(self, path, arguments, cancel=None, timeout=0, maxOutput=0, cwd=None):
		self.ran.append((os.path.basename(path), list(arguments)))
		if path.endswith("cl.exe"):
			said = self.compiler[self.compiled] if self.compiled < len(self.compiler) else ""
			self.compiled += 1
			exe = [argument[3:] for argument in arguments if argument.startswith("/Fe")][0]
			source = [argument for argument in arguments if argument.endswith("main.cpp")][0]
			check(os.path.isfile(source) and os.path.isfile(os.path.join(cwd, "common", "uia.h")), "the compiler is handed the frame and the shared headers")
			if said:
				return Done("main.cpp\n" + said, exit=2)
			with open(exe, "wb") as f:
				f.write(b"a program that was built " + str(self.compiled).encode())
			return Done("main.cpp\n")
		if path.endswith("dumpbin.exe"):
			return Done(self.imports)
		if "--selftest" in arguments:
			return Done(lines({"kind": "selftest", "ok": self.selftest, "checks": ["writer: ok"]}), exit=0 if self.selftest else 4)
		return Done(lines(dict(HEAD, name="built"), UIA[1], dict(LAYERS[0], reported=1), {"kind": "reported", "reported": 1, "of": 14}, END))


REQUEST = "write a native helper that lists the buttons without a name"


def testBuild():
	check(nativebuild.whatOf(REQUEST) == "the buttons without a name", nativebuild.whatOf(REQUEST))
	check(nativebuild.whatOf("make a c++ helper for nvda that reads this grid") == "this grid", nativebuild.whatOf("make a c++ helper for nvda that reads this grid"))
	check(nativebuild.nameOf("the buttons without a name") == "built-buttons-without-name", nativebuild.nameOf("the buttons without a name"))
	check(nativebuild.nameOf("the buttons without a name", ("built-buttons-without-name",)) == "built-buttons-without-name-2", "a name that is taken gets a number")
	check(len(nativebuild.LINKS) == 10 and [name for name, _words in nativebuild.LINKS][0] == "gate", "ten links, the gate first")
	for part in ("return", "No loops", "no includes", "Copy names and kinds exactly", "focusable (the keyboard can reach it)",
			"offscreen (it is not shown on the screen)"):
		check(part in nativebuild.SYSTEM, f"the instructions have {part!r}")
	check("for example" not in nativebuild.SYSTEM.lower() and "```" not in nativebuild.SYSTEM, "the instructions have no example")
	# 2026-11-24: the instructions are a part the user can rewrite in How VisionClaw answers ("nativeCode"); VisionClaw's
	# own wording, as it was measured, is used until the user rewrites it, and again when the rewrite is taken out.
	from visionClaw.claw import prompts
	check("nativeCode" in prompts.PARTS and nativebuild.SYSTEM == prompts.IDENTITY + "\n" + prompts.DEFAULTS["nativeCode"], "the default is the measured wording")
	check(nativebuild.system() == nativebuild.SYSTEM, "VisionClaw's own wording until the user rewrites it")
	prompts.configure({"nativeCode": "Write only the body of the function wanted, which returns true or false for one element."})
	check(nativebuild.system() == prompts.IDENTITY + "\nWrite only the body of the function wanted, which returns true or false for one element.",
		nativebuild.system())
	prompts.configure({})
	check(nativebuild.system() == nativebuild.SYSTEM, "the rewrite taken out, VisionClaw's own wording again")

	# From the first link to the last: written, checked, built, verified, run, kept.
	base = tempfile.mkdtemp()
	try:
		made = Built(base, [GOOD[0]])
		outcome = nativebuild.build(REQUEST, made.env)
		name = "built-buttons-without-name"
		check(outcome.built == name, f"built: {outcome.text}")
		check(outcome.links == ["gate", "tools", "ask", "plan", "write", "check", "build", "verify", "run"], f"the links in order: {outcome.links}")
		check(len(made.asked) == 3, "asked three times")
		for part in ("last resort", "rare", "Qwen3 14B (Q4_K_M)", "the buttons without a name", "nothing is downloaded or installed", "only looks", "NVDA+Alt+X"):
			check(part in made.asked[0], f"the first question has {part!r}")
		check("1 line that only compares names and kinds" in made.asked[1], made.asked[1])
		check("Build it now?" in made.asked[1] and "Nothing is run yet" in made.asked[1] and "Run it now" in made.asked[2] and "no promise" in made.asked[2], "the second and third")
		check([program for program, _arguments in made.ran] == ["cl.exe", "dumpbin.exe", name + ".exe", name + ".exe"], f"what was started, in order: {[p for p, _a in made.ran]}")
		check(made.ran[-1][1][:2] == ["--hwnd", "4321"], "the look is given the window's number")
		kept = os.path.join(base, "data", name)
		check(set(os.listdir(kept)) == {"ABOUT.md", "MANIFEST.json", "main.cpp", name + ".exe"}, f"what is kept: {os.listdir(kept)}")
		check(not os.path.exists(os.path.join(base, "data", nativebuild.BUILD, name)), "the build folder is gone")
		with open(os.path.join(kept, "main.cpp"), encoding="utf-8") as f:
			check(GOOD[0] in f.read(), "its source has the model's lines in the frame")
		record = made.helpers.record(name)
		check(record["model"] == "Qwen3 14B (Q4_K_M)" and record["request"] == REQUEST and record["route"] == native.BUILT and record["when"] == "2026-11-21", f"in the list: {record}")
		for part in ("was built with", "its own lines written by Qwen3 14B", "passed its own check", "remove the built-buttons-without-name helper",
				"1 of 14 elements fit what you asked for", "Level 1: button, no name"):
			check(part in outcome.text, f"what is said has {part!r}:\n{outcome.text}")
		check(name in made.helpers.names() and "written by Qwen3 14B" in made.helpers.infoText() and "built on this computer" in made.helpers.infoText(), "it is in the list of helpers")
		# The model was shown the request and the words it may compare with, and nothing of the frame's code.
		system, user = made.prompts[0]
		check("the buttons without a name" in user and "for isKind" in user and "#include" not in user and "wmain" not in user, "what the model was asked")
		# Used again, checked by its checksum; removed, with its folder.
		check(made.helpers.look(name, 99).worked, "used again")
		with open(os.path.join(kept, name + ".exe"), "ab") as f:
			f.write(b"x")
		try:
			made.helpers.look(name, 99)
			check(False, "a changed built helper ran")
		except native.NativeError:
			pass
		# What is said is what the disk shows afterwards (the audit of 2026-11-23: "was removed" was said where only the state
		# was set). A program that stays is said to stay; a note that could not be written is said so.
		realRemove = os.remove

		def refuseRemove(path, *args, **options):
			raise PermissionError("the file is in use")

		os.remove = refuseRemove
		try:
			stayed = made.helpers.remove(name)
		finally:
			os.remove = realRemove
		check("was removed" not in stayed and "is turned off" in stayed and "still in VisionClaw's folder" in stayed and os.path.isdir(kept), stayed)
		check(made.helpers.state(name) == native.REMOVED, "it is not used any more all the same")
		made.helpers.turnOn(name)
		realSave = made.helpers._save
		made.helpers._save = lambda: False
		try:
			unsaved = made.helpers.remove(name)
		finally:
			made.helpers._save = realSave
		check("could not be written" in unsaved and "was removed" not in unsaved and not os.path.exists(kept), unsaved)
		check(name not in made.helpers.names(), "and gone from the list of what can be used")
	finally:
		shutil.rmtree(base, ignore_errors=True)

	def tried(**options):
		folder = tempfile.mkdtemp()
		made = Built(folder, **options)
		return made, nativebuild.build(options.pop("request", REQUEST) if False else REQUEST, made.env), folder

	# The model for hard cases is not on the computer: said where to get it, nothing asked, nothing written.
	made, outcome, folder = tried(answers=[GOOD[0]], model="")
	check(not outcome.built and "not on this computer" in outcome.text and "NVDA+Alt+M" in outcome.text and not made.asked and not made.prompts and not made.ran,
		f"without the 14B: {outcome.text}")
	shutil.rmtree(folder, ignore_errors=True)
	# No build tools: said, nothing installed, nothing asked.
	made, outcome, folder = tried(answers=[GOOD[0]], chain=False)
	check(not outcome.built and "does not install" in outcome.text and not made.asked and not made.ran, outcome.text)
	shutil.rmtree(folder, ignore_errors=True)
	# A no at each of the three questions ends it there.
	for at, never in ((0, ("write", "cl.exe")), (1, ("cl.exe",)), (2, ("--selftest",))):
		yes = [True, True, True]
		yes[at] = False
		made, outcome, folder = tried(answers=[GOOD[0]], yes=yes)
		check(not outcome.built and "You said no" in outcome.text and len(made.asked) == at + 1, f"a no at question {at + 1}: {outcome.text}")
		check(not (at == 0 and made.prompts) and not any(program == "cl.exe" for program, _a in made.ran) or at == 2, f"nothing after the no at {at + 1}")
		check(not any("--selftest" in arguments or "--hwnd" in arguments for _program, arguments in made.ran), "nothing that was built is run after a no")
		check(not made.helpers.names()[1:], "and nothing is kept as a helper")
		shutil.rmtree(folder, ignore_errors=True)
	# Lines that do not pass the checks are never built; the model is told why in general words and asked again.
	made, outcome, folder = tried(answers=["\tsystem(\"calc\");\n\treturn true;", GOOD[1]])
	check(outcome.built and outcome.rounds == 2 and made.compiled == 1, f"refused once, then built: {outcome.text}")
	check("were not used" in made.prompts[1][1] and "did not pass the checks" in made.prompts[1][1] and "calc" not in made.prompts[1][1], "what the model is told after a refusal")
	check(len(made.asked) == 3, "still three questions")
	shutil.rmtree(folder, ignore_errors=True)
	# A compiler error: sorted by plain code, fed back without the compiler's text, tried again.
	made, outcome, folder = tried(answers=[GOOD[0], GOOD[2]], compiler=["main.cpp(71): error C2065: 'sen': undeclared identifier"])
	check(outcome.built and made.compiled == 2 and "iterate" in outcome.links, f"built at the second try: {outcome.text}")
	fed = made.prompts[1][1]
	check("The compiler refused them" in fed and "uses a name the compiler does not know" in fed and "line 71" in fed and "C2065" not in fed and "'sen'" not in fed, f"fed back: {fed}")
	check(len(made.asked) == 3, "the question before building is asked once, not for every try")
	shutil.rmtree(folder, ignore_errors=True)
	# Never a program after every try: said, nothing is a helper. What was written and what the compiler said go to
	# VisionClaw's own log and to no file of their own (the owner, 2026-11-23: no stray text files).
	logFolder = tempfile.mkdtemp()
	debuglog.start(logFolder, debuglog.DETAILED)
	try:
		made, outcome, folder = tried(answers=[GOOD[0]] * 4, compiler=["main.cpp(70): error C2143: syntax error: missing ';' before '}'"] * 4)
		check(not outcome.built and "After 4 tries" in outcome.text and "Nothing was built" in outcome.text and "in VisionClaw's log" in outcome.text, outcome.text)
		check("folder" not in outcome.text, "no folder is named")
		logged = ""
		for name in os.listdir(logFolder):
			with open(os.path.join(logFolder, name), encoding="utf-8", errors="replace") as f:
				logged += f.read()
		check("What the compiler said" in logged and "error C2143" in logged and GOOD[0].strip().splitlines()[0].strip() in logged, "the log holds what was written and what the compiler said")
	finally:
		debuglog.stop()
		shutil.rmtree(logFolder, ignore_errors=True)
	check(not os.path.exists(os.path.join(folder, "data", "failed")) and not os.path.exists(os.path.join(folder, "data", nativebuild.BUILD)), "no folder for a failed build and no build folder")
	check(not any("--selftest" in arguments for _p, arguments in made.ran), "nothing was run")
	shutil.rmtree(folder, ignore_errors=True)
	# With the log not on Detailed, nothing is kept and the user is told so.
	made, outcome, folder = tried(answers=[GOOD[0]] * 4, compiler=["main.cpp(70): error C2143: syntax error: missing ';' before '}'"] * 4)
	check("not set to Detailed" in outcome.text and not os.path.exists(os.path.join(folder, "data", "failed")), outcome.text)
	shutil.rmtree(folder, ignore_errors=True)
	# A build folder left by a build that NVDA was closed in the middle of goes at the next start, and only that folder.
	left = tempfile.mkdtemp()
	os.makedirs(os.path.join(left, nativebuild.BUILD, "half", "obj"))
	os.makedirs(os.path.join(left, "built-keep-me"))
	with open(os.path.join(left, "built-keep-me", "main.cpp"), "w", encoding="utf-8") as f:
		f.write("kept")
	check(nativebuild.cleanBuilds(left) is True and not os.path.exists(os.path.join(left, nativebuild.BUILD)), "a left build folder goes at the start")
	check(os.path.isfile(os.path.join(left, "built-keep-me", "main.cpp")), "a kept helper is not touched")
	check(nativebuild.cleanBuilds(left) is False and nativebuild.cleanBuilds("") is False, "nothing to clean is no fault")
	shutil.rmtree(left, ignore_errors=True)
	made, outcome, folder = tried(answers=["\twhile (true) {}"] * 4)
	check(not outcome.built and "did not pass the checks" in outcome.text and not made.ran and len(made.asked) == 1, f"never passed the checks: nothing built, not asked to build: {outcome.text}")
	shutil.rmtree(folder, ignore_errors=True)
	# A program that imports what a helper may not is deleted, whatever its source said.
	made, outcome, folder = tried(answers=[GOOD[0]], imports=DUMPBIN % ("                         2E1 SendInput\n", ""))
	check(not outcome.built and "more of Windows than a helper that only looks may" in outcome.text and "SendInput" in outcome.text and len(made.asked) == 2, outcome.text)
	check(not any("--selftest" in arguments or "--hwnd" in arguments for _p, arguments in made.ran), "it was never run")
	shutil.rmtree(folder, ignore_errors=True)
	# A program that does not pass its own check is taken away again.
	made, outcome, folder = tried(answers=[GOOD[0]], selftest=False)
	check(not outcome.built and "did not pass its own check" in outcome.text and "was removed" in outcome.text, outcome.text)
	check(not any("--hwnd" in arguments for _p, arguments in made.ran), "it never looked at a window")
	shutil.rmtree(folder, ignore_errors=True)
	# The gate: words that name no helper do not get here, and a request that says nothing to report is asked to.
	made, outcome, folder = tried(answers=[GOOD[0]])
	closed = nativebuild.build("make this window accessible", made.env)
	check(not closed.built and "last resort" in closed.text and closed.links == ["gate"], f"the gate is closed: {closed.text}")
	vague = nativebuild.build("write a native helper", made.env)
	check(not vague.built and "Say what the helper should report" in vague.text, vague.text)
	shutil.rmtree(folder, ignore_errors=True)


def main():
	testRecogniser()
	testModel()
	testToolchain()
	testCompiler()
	testBody()
	testTidy()
	testFrame()
	testImports()
	testHelpers()
	testSaid()
	testSources()
	testBuild()
	print("OK")


if __name__ == "__main__":
	main()
