# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A program taken apart (claw/takeapart.py), the tools for it (claw/revtools.py) and the whole from the words to the answer
(taketools.py), with stand-ins for Ghidra, ILSpy, Detect It Easy, Java, the download, Goose and the model. Nothing is downloaded, no
tool runs, and no program but this computer's Python, in the test's own folder."""
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import types
import zipfile

import harness
import eval_apart
from visionClaw import psrun
from visionClaw.claw import goose, goosetask, planner, reading, revtools, router, takeapart, toolpacks, tools
from visionClaw.claw import task as taskModule

folder = os.path.realpath(tempfile.mkdtemp(prefix="visionclaw-test-apart-"))
documents = os.path.join(folder, "Documents")
os.makedirs(documents)


def put(*parts, data=b""):
	path = os.path.join(folder, *parts)
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "wb") as f:
		f.write(data)
	return path


def program(dotnet=False, library=False):
	"""The head of a Windows program's file."""
	pe = bytearray(400)
	pe[0:4] = b"PE\0\0"
	struct.pack_into("<H", pe, 4, 0x8664)
	struct.pack_into("<H", pe, 22, 0x2000 if library else 2)
	struct.pack_into("<H", pe, 24, 0x20b)
	struct.pack_into("<I", pe, 24 + 112 + 14 * 8, 0x2008 if dotnet else 0)
	head = bytearray(128)
	head[0:2] = b"MZ"
	struct.pack_into("<I", head, 60, 128)
	return bytes(head + pe)


def words():
	for name, least in (("requests-apart", 55), ("requests-apart2", 40)):
		right, count, missed, offered, wanted = eval_apart.score(name)
		assert right >= least and offered == wanted, (name, right, count, missed, offered, wanted)
	found = takeapart.wish("rewrite C:\\Old Tools\\calc.exe in Python")
	assert found["file"] == "C:\\Old Tools\\calc.exe" and found["language"] == "Python" and found["rewrite"] and not found["kindOnly"], found
	assert not takeapart.wish("decompile notes.exe")["rewrite"] and takeapart.wish("port shapes.exe to c#")["language"] == "C#"
	assert takeapart.wish("what was notes.exe written in")["kindOnly"] and takeapart.wish("read the assembly of shapes.exe and write it again in rust")["language"] == "Rust"
	assert planner.hint("how does shapes.exe work on the inside") == takeapart.JOB and planner.hint("decompile notes.exe") == takeapart.JOB
	assert takeapart.JOB in planner._SURE and takeapart.JOB in planner._WHOLE
	# However it is worded, a model is offered the job where the words may mean it, and not where they cannot.
	offered = router.route("i want the guts of that binary laid bare", [takeapart.JOB, "describe"], {})
	assert takeapart.JOB in offered and takeapart.JOB not in router.route("read this line", [takeapart.JOB, "describe"], {})
	# In the chat too: sure words are done there, and words that may mean it are put to the model.
	from visionClaw.claw import chatdo
	import live_orchestrator
	registry = live_orchestrator.makeRegistry(None, {})
	for name in ("requests-apart", "requests-apart2"):
		with open(os.path.join(harness.ROOT, "tests", "eval", name + ".json"), encoding="utf-8") as f:
			for item in json.load(f)["requests"]:
				way = chatdo.route(item["request"], (), registry, "auto")
				if item["apart"]:
					assert way.kind == chatdo.DO and way.recipe == takeapart.JOB or way.kind == chatdo.FORM, (item["request"], way.kind, way.why)
				else:
					assert way.recipe != takeapart.JOB or way.kind == chatdo.FORM, (item["request"], way.kind, way.why)
	assert chatdo.route("i want the guts of that program laid bare", (), registry, "auto").kind == chatdo.FORM
	assert chatdo.route("tell me a story about a program", (), registry, "auto").kind == chatdo.TALK
	# Nothing that was asked of VisionClaw before is taken.
	taken, looked = [], 0
	sets = os.path.join(harness.ROOT, "tests", "eval")

	def texts(found):
		if isinstance(found, str):
			yield found
		elif isinstance(found, (dict, list)):
			for value in found.values() if isinstance(found, dict) else found:
				yield from texts(value)
	for name in sorted(os.listdir(sets)):
		if name.endswith(".json") and not name.startswith("results") and "apart" not in name and not name.startswith(("requests-cmd", "requests-intent", "requests-mean", "attach-ways")):
			with open(os.path.join(sets, name), encoding="utf-8") as f:
				for text in texts(json.load(f)):
					looked += 1
					if takeapart.wish(text):
						taken.append((name, text))
	assert looked > 3000 and not taken, (looked, taken[:12])
	for text, job, tool in (("download ghidra", toolpacks.GET_TOOL, revtools.GHIDRA), ("is ghidra installed", toolpacks.TOOLS_INFO, revtools.GHIDRA), ("remove rizin", toolpacks.REMOVE_TOOL, revtools.RIZIN)):
		found = toolpacks.wish(text)
		assert found and found["job"] == job and found["tool"] == tool, (text, found)
	assert toolpacks.wish("is the kettle here") is None
	for text in ("who made this program", "write a program in python", "ask goose to write a dice game", "remove ghidra", "fix my garden program", "how big is shapes.exe", "is ghidra installed"):
		assert takeapart.wish(text) is None, text
	assert planner.hint("install ghidra") == toolpacks.GET_TOOL and planner.hint("is ghidra installed") == toolpacks.TOOLS_INFO, (planner.hint("install ghidra"), planner.hint("is ghidra installed"))
	# The user's own words for it are read as they were typed.
	from visionClaw.claw import understand
	assert understand.Grammar().read("dis-assemble shapes.exe").text == "dis-assemble shapes.exe"


def kinds():
	for name, data, kind, said in (
			("a.exe", program(), takeapart.NATIVE, "64-bit Windows program"), ("b.exe", program(dotnet=True), takeapart.DOTNET, ".NET program"),
			("c.dll", program(library=True), takeapart.NATIVE, "library"), ("d.so", b"\x7fELF" + bytes(60), takeapart.NATIVE, "Linux"),
			("e.py", b"print(1)", takeapart.TEXT, "source"), ("f.bin", b"\0\1\2", takeapart.UNKNOWN, "does not know"), ("empty.exe", b"", takeapart.UNKNOWN, "")):
		found = takeapart.kindOf(put("kinds", name, data=data))
		assert found[0] == kind and said in found[1], (name, found)
	held = io.BytesIO()
	with zipfile.ZipFile(held, "w") as z:
		z.writestr("AndroidManifest.xml", "x")
	assert takeapart.kindOf(put("kinds", "g.apk", data=held.getvalue())) == (takeapart.JAVA, "an Android app")
	assert takeapart.kindOf(os.path.join(folder, "nothere.exe"))[0] == takeapart.UNKNOWN
	assert takeapart.madeWith('x {"detects":[{"values":[{"type":"compiler","name":"MSVC","version":"19","info":"C"},{"type":"debug data","name":"R"}]}]}') == "MSVC 19 (C)"
	assert takeapart.madeWith("nothing") == ""


FACTS = [
	{"kind": "program", "language": "x86"},
	{"kind": "function", "name": "FUN_1000", "at": "1000", "library": False, "instructions": 9, "calls": ["FUN_1100", "printf"], "callers": ["__scrt_common_main_seh"], "texts": ["%d days\n"], "data": {}, "c": "int FUN_1000(void) { return FUN_1100(2); }", "asm": "1000  MOV EAX,2"},
	{"kind": "function", "name": "FUN_1100", "at": "1100", "library": False, "instructions": 5, "calls": [], "callers": ["FUN_1000"], "texts": [], "data": {"2000": struct.pack("<3i", 31, 28, 31).hex()}, "c": "int FUN_1100(int a) { return (int)(&DAT_2000)[a]; }", "asm": "1100  MOV EAX,[0x2000]"},
	{"kind": "function", "name": "FUN_1200", "at": "1200", "library": False, "instructions": 3, "calls": ["__scrt_common_main_seh"], "callers": [], "texts": [], "data": {}, "c": "void FUN_1200(void) {}", "asm": "1200  RET"},
	{"kind": "function", "name": "__scrt_common_main_seh", "at": "1300", "library": True, "instructions": 40, "calls": ["FUN_1000"], "callers": [], "texts": [], "data": {}, "c": "", "asm": ""},
	{"kind": "function", "name": "FUN_1400", "at": "1400", "library": False, "instructions": 40, "calls": [], "callers": [], "texts": [], "data": {}, "c": "void FUN_1400(void) {}", "asm": "1400  RET"},
	{"kind": "end"}]


def pieces():
	path = put("facts.jsonl", data="\n".join(json.dumps(line) for line in FACTS).encode())
	_program, functions, whole = takeapart.readFacts(path)
	assert whole and len(functions) == 5
	own, guessed = takeapart.ownOnes(functions)
	assert [f.name for f in own] == ["FUN_1000", "FUN_1100"] and not guessed, [f.name for f in own]
	own = takeapart.order(takeapart.readable(own, functions))
	assert [f.name for f in own] == ["FUN_1100", "main"], "a function comes after what it uses"
	text = takeapart.pieceText(own[0], 1)
	assert "31, 28, 31" in text and "Used by: main" in text and "return list_1[a]" in text and "MOV EAX" in takeapart.assemblyText(own[0], 1), text
	assert "\"%d days\\n\"" in takeapart.overview("a.exe", "a program", "MSVC", own, 3, guessed)
	# Two that use each other end, and a function that is too long is cut at a line and says so.
	ring = [takeapart.Function({"name": name, "at": at, "calls": [other], "c": "x\n" * 9000}) for name, at, other in (("A", "1", "B"), ("B", "2", "A"))]
	assert sorted(f.name for f in takeapart.order(ring)) == ["A", "B"] and "goes on" in takeapart.pieceText(ring[0], 1)
	done = lambda out, exit=0, ended="": types.SimpleNamespace(out=out, err="", exit=exit, ended=ended)  # noqa: E731
	assert takeapart.sameOutput(done("a \r\nb\r\n"), done("a\nb"))[0] and not takeapart.sameOutput(done("a"), done("b"))[0] and not takeapart.sameOutput(done("a"), done("a", 2))[0]
	why = takeapart.sameOutput(done("a\nb"), done("a\nc", 1, ""), {"x": b"1"}, {})[1]
	assert 'line 2: the old one has "b", yours has "c"' in why and "ended with the number 0, yours with 1" in why and "made x, yours none" in why, why


def readable():
	"""What Ghidra gave for a small program of tests/apart, shortened: a model reads texts, printf and argv, not their addresses."""
	def function(name, at, c, calls=(), callers=(), instructions=20, **more):
		return takeapart.Function(dict({"name": name, "at": at, "c": c, "calls": list(calls), "callers": list(callers), "instructions": instructions}, **more))
	text = lambda said: (said.encode() + b"\0" * 8).hex()  # noqa: E731
	functions = [
		function("FUN_140001000", "140001000", "undefined * FUN_140001000(void)\n\n{\n  return &DAT_140023bc0;\n}", callers=["FUN_140001140", "FUN_14000172c"], instructions=2),
		function("FUN_140001010", "140001010", "bool FUN_140001010(int param_1,longlong param_2)\n\n{\n  local_38 = DAT_140023000 ^ (ulonglong)auStack_e8;\n  if (param_1 == 2) {\n"
			"    iVar1 = FUN_140006d7c(*(longlong *)(param_2 + 8));\n    dVar2 = FUN_14000a08c(*(char **)(param_2 + 0x10));\n    FUN_140001140((longlong)&DAT_140017350,iVar1);\n    FUN_140001140(0x140017358,2);\n"
			"    return FUN_140001100(DAT_140017400);\n  }\n  FUN_140004728(0x140017330);\n  FUN_140004728(local_10);\n  return true;\n}",
			["FUN_140001100", "FUN_140001140", "FUN_140004728", "FUN_140006d7c", "FUN_14000a08c"], ["__scrt_common_main_seh"], 60, asm="1  MOV EAX,0x2\n2  RET\n3  MOV EAX,0x1\n4  RET",
			strings={"140017358": "\n%d primes\n", "140017330": "Give one number."}, texts=["\n%d primes\n", "Give one number."],
			data={"140017350": text("%d "), "140017400": struct.pack("<d", 1.25).hex() + "ff" * 8}),
		function("FUN_140001100", "140001100", "bool FUN_140001100(double param_1)\n\n{\n  return true;\n}", callers=["FUN_140001010"], asm="1  MOV EAX,0x3\n2  RET"),
		function("FUN_140001140", "140001140", "void FUN_140001140(longlong param_1)\n\n{\n  puVar1 = FUN_140004550(1);\n  puVar2 = FUN_140001000();\n}", ["FUN_140001000", "FUN_140004550", "FUN_140006904"], ["FUN_140001010"], 25)]
	library = [
		function("__scrt_common_main_seh", "140001400", "", ["FUN_140001010"], library=True), function("FUN_140004728", "140004728", "", ["_fileno"], instructions=118),
		function("FUN_140006d7c", "140006d7c", "", ["GetLastError"], instructions=46), function("FUN_14000a08c", "14000a08c", "", ["common_strtod_l<>"], instructions=2)]
	kept = takeapart.order(takeapart.readable(functions, functions + library))
	assert [f.name for f in kept] == ["FUN_140001100", "main"], [f.name for f in kept]
	main, code = kept[-1].c, takeapart.codeOf(kept)
	for part in ('main(int argc,longlong argv)', "argc == 2", "FUN_140006d7c(argv[1])", "strtod(argv[2])", 'printf((longlong)"%d ",iVar1)', 'printf("\\n%d primes\\n",2)', 'puts("Give one number.")'):
		assert part in main, (part, main)
	assert "auStack" not in main and "param_" not in main, main
	assert "argv[1] the first word typed after it" in kept[-1].note and "FUN_140006d7c is a function of the C library" in kept[-1].note
	assert "also gives back 3" in kept[0].note and "MOV EAX,0x3" in code and "also gives back 2" in kept[-1].note, kept[0].note
	assert "FUN_140001100(number_1)" in code and "number_1: holds the first 8 bytes as a floating point number: 1.25" in code and "1.25" in takeapart.pieceText(kept[-1], 2), code
	assert "MOV EAX" in takeapart.assemblyText(kept[0], 1) and "MOV EAX" not in takeapart.pieceText(kept[0], 1)
	# The place before the last one of an array, which Ghidra reaches from whatever stands before the array.
	stack = function("FUN_1", "140001000", "int FUN_1(void)\n\n{\n  dVar1 = (double)(&DAT_140025b10)[iVar2];\n  dVar4 = *(double *)(s___AVtype_info___140025b00 + (longlong)iVar2 * 8 + 8);\n  DAT_140025b90 = DAT_140025b90 + -2;\n  dVar1 = DAT_140025b10;\n  dVar1 = dVar1 * DAT_140017400;\n}",
		data={"140025b10": "00" * 128, "140025b90": "00" * 8, "140017400": struct.pack("<d", 0.9).hex()}, fixed=["140017400"])
	assert "dVar4 = list_1[iVar2 - 1];" in takeapart.readable([stack], [stack])[0].c, stack.c
	assert "dVar1 = list_1[0];" in stack.c and "dVar1 * 0.9;" in stack.c and "number_1 = number_1 + -2;" in stack.c, stack.c
	assert stack.memory == {"list_1": "a list of 16 places of double, all 0 when the program starts", "number_1": "one number, 0 when the program starts"}, stack.memory
	table = function("FUN_2", "140001100", "/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */\n\nint FUN_2(int param_1)\n\n{\n  if (param_1 == 2) {\n    return _UNK_14001a334 + 1;\n  }\n  return *(undefined4 *)(&DAT_14001a32c + (longlong)param_1 * 4);\n}",
		data={"14001a32c": struct.pack("<4i", 0, 31, 28, 31).hex()})
	said = takeapart.readable([table], [table])[0]
	assert "return list_1[2] + 1;" in said.c and "return list_1[param_1];" in said.c and "WARNING" not in said.c and "0, 31, 28, 31" in takeapart.codeOf([said]), said.c
	# What a compiler made of simple things is written as the simple thing, and is the same for every value.
	for given, wanted in (
			("if ((byte)(param_1 + 0x9f) < 0x1a) {", "if (('a' <= param_1 && param_1 <= 'z')) {"), ("if (0x19 < (byte)(param_1 + 0xbf)) {", "if ((param_1 < 'A' || 'Z' < param_1)) {"),
			("if ((iVar1 - 0x61U < 0x15) && ((0x104111U >> (iVar1 - 0x61U & 0x1f) & 1) != 0)) {", "if ((iVar1 == 'a' || iVar1 == 'e' || iVar1 == 'i' || iVar1 == 'o' || iVar1 == 'u')) {"),
			("return (int)(char)((char)iVar1 +\n   (((char)(iVar1 / 0x1a) + (char)(iVar1 >> 0x1f)) -\n   (char)((longlong)iVar1 * 0x4ec4ec4f >> 0x3f)) * -0x1a + bVar2);", "return (int)(char)((char)(iVar1 % 26) + bVar2);"),
			("return (int)((int)uVar3 == 0);", "return (uVar3 == 0);"), ("if ((int)uVar2 != 0) {", "if (uVar2 != 0) {"),
			("  uVar1 = param_1 & 0x80000003;\n  if ((int)uVar1 < 0) {\n    uVar1 = (uVar1 - 1 | 0xfffffffc) + 1;\n  }\n  return 0xffffffff;", "  uVar1 = param_1 % 4;\n  return -1;"),
			("uVar2 = iVar1 / 0x1a + -0x61;", "uVar2 = iVar1 / 26 + -97;"), ('x("0x10\\n", 0x140017358, 0x10);', 'x("0x10\\n", 0x140017358, 16);')):
		assert takeapart.plainer(given) == wanted, takeapart.plainer(given)
	for byte in range(256):
		assert ((byte + 0x9f) % 256 < 0x1a) == (ord("a") <= byte <= ord("z")) and (0x19 < (byte + 0xbf) % 256) == (byte < ord("A") or ord("Z") < byte)
	for number in (0, 5, 25, 26, 700, -1, -26, -27, -700):
		cut = int(number / 26)
		assert (cut + (number >> 31)) - (number * 0x4ec4ec4f >> 63) == cut
	# A 32-bit program's addresses have four bytes.
	small = function("FUN_401000", "401000", "int FUN_401000(int param_1,int param_2)\n\n{\n  FUN_401100(*(char **)(param_2 + 8));\n}", callers=["entry"])
	assert "argv[2]" in takeapart.readable([small], [small], 4)[0].c
	assert takeapart.shortText("0100000002") is None and takeapart.shortText("1f000000") is None and takeapart.shortText(text("%d\n")) == "%d\n"


def drafts():
	"""A program written one function at a time in a frame of plain code, run for real with this computer's Python, and its functions named."""
	project = os.path.join(folder, "drafts")
	os.makedirs(project)

	def function(name, c, calls=(), **more):
		return takeapart.Function(dict({"name": name, "at": name[-3:], "c": c, "calls": list(calls), "instructions": 9}, **more))
	own = [
		function("FUN_140001240", "undefined8 FUN_140001240(int param_1)\n\n{\n  number_1 = number_1 + param_1;\n  return number_1;\n}"),
		function("main", "int main(int argc,longlong *argv)\n\n{\n  iVar1 = FUN_140006d7c(argv[1]);\n  printf(\"%d\\n\",FUN_140001240(iVar1));\n  return 2;\n}", ["FUN_140001240", "printf"], callers=["entry"])]
	own[0].start = own[1].start = {"number_1": "5"}
	own[0].memory = {"number_1": "holds 5"}
	own[1].note = "FUN_140006d7c is a function of the C library that has no name here."
	asked = []

	def write(system, user):
		asked.append(user)
		if "Write it as def FUN" in user:
			# The first answer is no Python, the second has a fence and forgets the line Python needs.
			return "def FUN_140001240(param_1:" if len(asked) == 1 else "```python\ndef FUN_140001240(param_1):\n\tnumber_1 = number_1 + param_1\n\treturn number_1\n```"
		return "def main(argc, argv):\n\tiVar1 = c_int(argv[1])\n\tprintf(\"%d\\n\", FUN_140001240(iVar1), 77)\n\treturn 2\n"
	kept = []
	text, missing = takeapart.draft("a.exe", own, write, None, kept.append)
	assert not missing and len(kept) == 2 and "main is not written yet" in kept[0] and kept[1] == text, kept
	assert len(asked) == 3 and "That is no Python" in asked[1] and "number_1: holds 5" in asked[0] and "written already:\n\ndef FUN_140001240(param_1)" in asked[2] and "printf are there in Python" in asked[2] and "c_int(text)" in asked[2], asked
	assert "global number_1" in text and "def printf(" in text and "def puts(" not in text and "number_1 = 5" in text and "sys.exit(main(len(sys.argv), sys.argv))" in text, text

	number = lambda word: int((re.match(r"[-+]?[0-9]+", word) or ["0"])[0])  # noqa: E731

	def run(program, words, typed):
		if program is None:
			return types.SimpleNamespace(out=f"{5 + number(words[0])}\n" if words else "", err="", exit=2 if words else 1, ended=""), {}
		return realNative(sys.executable, [program] + words, cwd=folder, text=typed), {}
	made = takeapart.Rewriting(
		"a.exe", "Python", takeapart.codeOf(own), False, project, run, lambda code, seen: [{"words": ["12"]}], own=own, write=write, called=lambda code: "Add To Total" if len(asked) > 99 else "add_to_total")
	assert made.begin() == "", "the first version is VisionClaw's own"
	more = made.again()
	assert "IndexError" in more and "with no words" in more and made.best == len(made.old) - 1, (more, made.best)
	own[1].c = own[1].c.replace("return 2;", "return 2; ")
	write2 = lambda system, user: write(system, user).replace("\tiVar1", "\tif argc < 2:\n\t\treturn 1\n\tiVar1", 1) if "Write it as def main" in user else write(system, user)  # noqa: E731
	made = takeapart.Rewriting("a.exe", "Python", takeapart.codeOf(own), False, project, run, lambda code, seen: [{"words": ["12"]}], own=own, write=write2, called=lambda code: "add_to_total")
	made.begin()
	# Nothing left for Goose: it is never started, and the functions have names.
	out = goosetask.rounds(None, "", made.again)
	assert out.reason == "drafted" and "nothing left to do" in goose.ended(out.reason) and "the same every time" in made.text(), made.text()
	with open(os.path.join(project, "a.py"), encoding="utf-8") as f:
		assert "def add_to_total(param_1):" in f.read()
	# A function that comes to nothing twice says so, and the C library's functions do what C's do.
	text, missing = takeapart.draft("a.exe", own[:1], lambda system, user: "no")
	assert takeapart._onlyFunction("def f(a):\n\treturn (int)a + (uint)(a)", "f") == ("def f(a):\n\treturn a + (a)", "")
	assert "is not written yet" in text and missing == ["FUN_140001240"]
	made = takeapart.Rewriting("b.exe", "Python", takeapart.codeOf(own), False, project, own=own, write=lambda system, user: "no")
	assert made.begin() == "" and "Write the program" in made.again() or "b.py" in made._first() and not os.path.exists(os.path.join(project, "b.py")), "nothing came of it: Goose writes the whole"
	made = takeapart.Rewriting("b.exe", "Python", takeapart.codeOf(own), False, project, own=own, write=lambda system, user: "no" if "Write it as def main" in user else write(system, user))
	assert made.begin() == "" and "not written yet: main." in made.again() and os.path.isfile(os.path.join(project, "b.py")) and made.again() == ""
	# What Python has no words for, said another way that is the same.
	assert takeapart.pythonic("  do {\n    i = i + 1;\n  } while (i * i <= n);\n  return i;") == "  while (true) {\n    i = i + 1;\n    if (!(i * i <= n)) break;\n  }\n  return i;"
	assert takeapart.pythonic("do {\n  do {\n    a();\n  } while (b);\n} while (c);") == "while (true) {\n  while (true) {\n    a();\n    if (!(b)) break;\n  }\n  if (!(c)) break;\n}"
	assert takeapart.pythonic("  if ((argc == 2) && (u = f(argv[1],\",(\"), 0 < (int)u)) {") == "  if ((argc == 2) && (0 < (int)(u := f(argv[1],\",(\")))) {"
	assert takeapart.pythonic("if ((a = f(x), b = g(a), b != 0)) {") == "if (((b := g((a := f(x)))) != 0)) {"
	assert takeapart.pythonic("if ((a = f(x), c != 0)) {") == "if ((((a := f(x)), c != 0)[1])) {"
	for same in ("g(a = 1);", "do {\n  if (a) continue;\n} while (b);", "f(a,b);"):
		assert takeapart.pythonic(same) == same, same
	assert takeapart.pythonic("  for (; n != 0; n = n >> 1) {\n    a = a + n;\n  }\n  return a;") == "  while (n != 0) {\n    a = a + n;\n    n = n >> 1;\n  }\n  return a;"
	assert takeapart.pythonic("  for (i = 0; i < 3; i = i + 1) {\n    for (;;) {\n      g(i);\n    }\n  }") == "  i = 0;\n  while (i < 3) {\n    while (true) {\n      g(i);\n    }\n    i = i + 1;\n  }"
	c = "uint f(uint param_1,int b)\n\n{\n  int unused;\n  return (param_1 >> 6 & 1 |\n         (param_1 & 1) * 2) * 2 | c_div(b, 3);\n}"
	one = function("f", c)
	assert takeapart._oneLine(one, takeapart.pythonic(c)) == "def f(param_1, b):\n\treturn c_uint32((param_1 >> 6 & 1 | (param_1 & 1) * 2) * 2 | c_div(b, 3))"
	for more in ("int f(int a)\n\n{\n  a = 1;\n  return a;\n}", "int f(int *a)\n\n{\n  return *a;\n}", "int f(int a)\n\n{\n  return a / 2;\n}", "int f(int a)\n\n{\n  return a < 2;\n}", "int f(int a)\n\n{\n  return (short)a;\n}"):
		assert takeapart._oneLine(function("f", more), more) == "", more
	# Places in a text and in the words of the command line, letters, and whole numbers divided.
	said = takeapart.pythonic(
		"int f(byte *param_1,longlong *argv,int n)\n\n{\n  longlong *plVar4;\n  char *end [2];\n  byte bVar1;\n  double *pdVar2;\n  \n  plVar4 = argv;\n  bVar1 = *param_1;\n  while ((bVar1 != 0) && (bVar1 != '\\0')) {\n"
		"    param_1 = param_1 + 1;\n    n = n + (uint)*param_1 * param_1[2];\n  }\n  plVar4 = plVar4 + 1;\n  g(*(char *)*plVar4,(char *)*plVar4,'x',\"a 'b' *plVar4\",*(char *)((longlong)n + argv[2]));\n}".replace("  double *pdVar2;\n", ""))
	for part in ("bVar1 = letter(param_1);", "(bVar1 != 0) && (bVar1 != 0)", "param_1 = param_1[1:];", "n + (uint)letter(param_1) * letter(param_1[2:])", "plVar4 = plVar4[1:];",
		"g(letter(plVar4[0]),plVar4[0],ord('x'),\"a 'b' *plVar4\",letter(argv[2][n:]));", "  byte bVar1;"):
		assert part in said, (part, said)
	said = takeapart.pythonic("int f(int n,uint u)\n\n{\n  n = n / 10 + n % 10 + u % 7 + (byte)n;\n  return a * b;\n}")
	assert "n = c_div(n, 10) + c_rest(n, 10) + u % 7 + (n & 255);" in said and "a * b" in said, said
	assert "x = y / 2;" in takeapart.pythonic("double f(double y)\n\n{\n  x = y / 2;\n}")
	said = takeapart.pythonic("int f(char *s)\n\n{\n  char *end;\n  double d;\n  \n  d = strtod(s,(longlong *)&end);\n  if (*end != '\\0') {\n    return 1;\n  }\n}")
	assert "d, end = c_float(s);" in said and "if (letter(end) != 0)" in said, said
	# Something is written to a place, or two places are compared: that stays as it is.
	said = takeapart.pythonic("void f(char *param_1,char *param_2)\n\n{\n  char *pcVar3;\n  \n  *param_1 = *param_2;\n  pcVar3 = param_1 + 1;\n  *pcVar3 = '\\0';\n}")
	assert "param_1[0] = letter(param_2);" in said and "pcVar3 = param_1 + 1;" in said and "pcVar3[0] = 0;" in said, said
	assert "*p = 0;" in takeapart.pythonic("void f(longlong *argv)\n\n{\n  char *p;\n  \n  p = argv[1];\n  *p = '\\0';\n}")
	said = takeapart.pythonic("int main(int argc,longlong *argv)\n\n{\n  char local_208 [512];\n  char other [4];\n  \n  FUN_1(local_208,argv[1]);\n  puts((longlong)local_208);\n  other[0] = 'a';\n}")
	assert "local_208 = Place(512);" in said and "puts(local_208);" in said and "Place(4)" not in said, said
	assert "*p < *q" not in takeapart.pythonic("int f(char *p,char *q)\n\n{\n  return *p < *q;\n}") and "while (p < q)" in takeapart.pythonic("int f(char *p,char *q)\n\n{\n  while (p < q) {\n    p = p + 1;\n  }\n}")
	# A number without a sign, a list that is read, a place that is handed over as a number, a text by its place.
	said = takeapart.pythonic("int f(int *param_1,longlong param_2,uint u,longlong l)\n\n{\n  undefined *puVar1;\n  longlong lVar5;\n  \n  puVar1 = \"CM\";\n  *(char *)(lVar5 + param_2) = *puVar1;\n"
		"  if ((u - 1 < 9) && (n - 0x30U < 10) && ((int)u - 1 < 0) && (l - 4U < 2)) {\n    return *param_1 + param_1[2];\n  }\n}")
	for part in ("param_2[lVar5] = letter(puVar1);", "(c_uint32(u - 1) < 9)", "(c_uint32(n - 0x30) < 10)", "(c_int32(u) - 1 < 0)", "(l - 4 < 2)", "return param_1[0] + param_1[2];"):
		assert part in said, (part, said)
	assert "*(int *)(p + -1) * *p" in takeapart.pythonic("double f(double *p)\n\n{\n  return (double)*(int *)(p + -1) * *p;\n}"), "a place taken in bytes stays as it is"
	said = takeapart.pythonic("int f(longlong argv,uint uVar1)\n\n{\n  uVar1 = atoi(argv[1]);\n  if ((0 < (int)uVar1) &&\n     (uVar1 < 9)) {\n    return (uVar1 >> 6 & 1 |\n         (uVar1 & 1) * 2) * 2 |\n         1;\n  }\n  return 0;\n}")
	assert "if ((0 < c_int32(u := c_uint32(atoi(a))))) {" in takeapart.pythonic("int f(char *a,uint u)\n\n{\n  if ((u = atoi(a), 0 < (int)u)) {\n    return 1;\n  }\n}")
	for part in ("uVar1 = c_uint32(atoi(argv[1]));", "if ((0 < c_int32(uVar1)) && (uVar1 < 9)) {", "return (uVar1 >> 6 & 1 | (uVar1 & 1) * 2) * 2 | 1;\n  }\n  return 0;"):
		assert part in said, (part, said)
	# A table of texts, a return address on the stack, and the compiler's own handler of an exception.
	table = function("FUN_9", "int FUN_9(int param_1)\n\n{\n  char *pcVar1;\n  undefined8 uStack_d0;\n  uStack_d0 = 0x14000109e;\n  pcVar1 = (&PTR_DAT_140022000)[param_1];\n  puts(PTR_s_Two_140022008);\n  return 1;\n}")
	table.led = {"140022000": ["One", "Two"], "140022008": ["Two"]}
	said = takeapart.readable([table], [table])[0]
	assert "pcVar1 = texts_1[param_1];" in said.c and "puts(\"Two\");" in said.c and "uStack_d0 =" not in said.c and said.start == {"texts_1": '["One", "Two"]'} and '"One", "Two"' in said.memory["texts_1"], (said.c, said.start)
	own = [function("FUN_1", "int FUN_1(void)\n\n{\n}", at="1000", callers=["__scrt_common_main_seh"]), function("FUN_2", "undefined8 FUN_2(undefined8 param_1,undefined8 param_2,undefined8 param_3,longlong param_4)\n\n{\n  FUN_3(param_2,param_4);\n  return 1;\n}", ["FUN_3"], at="1100"),
		function("FUN_3", "void FUN_3(void)\n\n{\n}", at="1200", callers=["FUN_2"]), function("FUN_4", "int FUN_4(int *a,int *b)\n\n{\n}", at="0900"), function("__security_check_cookie", "", at="1300", callers=["FUN_1"])]
	assert [f.name for f in takeapart.ownOnes(own)[0]] == ["FUN_1", "FUN_4"] or {f.name for f in takeapart.ownOnes(own)[0]} == {"FUN_1", "FUN_4"}, [f.name for f in takeapart.ownOnes(own)[0]]
	# A library function without a name gets one from a fixed list, with only the values it takes; what Ghidra wrote besides stood in the registers.
	told, schemas, lines = [], [], function("main", "int main(int argc,longlong *argv)\n\n{\n  int iVar1;\n  char *pcVar2;\n  \n  iVar1 = FUN_140006d7c(argv[1],argv,\"a,(b\");\n  pcVar2 = FUN_140006d7c(argv[2]);\n  if (iVar1 < 2) {\n    return 1;\n  }\n}", ["FUN_140006d7c", "puts"])
	lines.note = "This is where the program starts. FUN_140006d7c is a function of the C library that has no name here and uses strtoxl."
	takeapart.nameLibrary([lines], lambda user, schema: (told.append(user), schemas.append(schema), "atoi")[2])
	assert "iVar1 = atoi(argv[1]);" in lines.c and "pcVar2 = atoi(argv[2]);" in lines.c and lines.calls == ["atoi", "puts"] and lines.note == "This is where the program starts.", (lines.c, lines.note)
	assert not told, "only one of the list takes a text and gives a whole number: no model is asked"
	lines = function("FUN_1", "int FUN_1(char *param_1)\n\n{\n  char *pcVar2;\n  \n  pcVar2 = FUN_140001d80(param_1,*param_1,param_1);\n  if (pcVar2 != (char *)0) {\n    return 1;\n  }\n}", ["FUN_140001d80"])
	lines.note = "FUN_140001d80 is a function of the C library that has no name here and uses locale."
	takeapart.nameLibrary([lines], lambda user, schema: (told.append(user), schemas.append(schema), "strchr")[2])
	names = schemas[0]["properties"]["function"]["enum"]
	assert "pcVar2 = strchr(param_1,*param_1);" in lines.c and names == ["strchr", "strstr", "strcpy", "strcat", takeapart.NONE_OF_THESE], (lines.c, names)
	assert "char *pcVar2;" in told[0] and "if (pcVar2 != (char *)0) {" in told[0] and "Inside it uses locale." in told[0] and "strchr: looks for one letter" in told[0], told
	assert set(takeapart._DOES) <= set(takeapart._TAKES) and takeapart.fitting("text", "char *", 2) == ["strchr", "strstr", "strcpy", "strcat"] and "memcpy" in takeapart.fitting("", "", 3)
	assert takeapart.fitting("text", "undefined8", 1) == ["atof"] and takeapart.fitting("text", "?", 1) == ["atoi", "atof"] and takeapart.fitting("", "", 0) == [] and "exit" in takeapart.fitting("number", "", 1)
	assert takeapart._withoutUnused("import re\n\n\ndef strlen(text):\n\treturn 1\n\n\ndef mine():\n\treturn 2\n\n\ndef letter(text):\n\treturn 3\n\n\nprint(letter(''))\n") == (
		"import re\n\n\ndef mine():\n\treturn 2\n\n\ndef letter(text):\n\treturn 3\n\n\nprint(letter(''))\n")
	assert takeapart._begun("def f(a):\n\tif a:\n\t\tn = n + 1\n\treturn n", "int f(int a)\n\n{\n  int n;\n  int m;\n  \n  n = 0;\n  m = 2;\n  if (a) {\n    n = 9;") == "def f(a):\n\tn = 0\n\tif a:\n\t\tn = n + 1\n\treturn n"
	assert takeapart._begun("def f(a):\n\tn = 0\n\treturn n", "int f(int a)\n\n{\n  int n;\n  n = 0;\n  return n;\n}") == "def f(a):\n\tn = 0\n\treturn n"
	assert "x = 32 + 7 - n;" in takeapart.pythonic("int f(int n)\n\n{\n  x = 32U + 7UL - n;\n}")
	c = "int main(int argc,longlong argv)\n\n{\n  int n;\n  undefined1 local_58 [64];\n  local_58 = Place(64);\n  if (argc != 2) {\n    puts(\"Give one; number.\");\n    return 1;\n  }\n  n = 0;\n  g(n,local_58);\n  puts(local_58);\n}"
	assert takeapart._begun("def main(argc, argv):\n    g(n, Place(64))\n    puts(Place(64))\n    return 0", c) == (
		"def main(argc, argv):\n    local_58 = Place(64)\n    if argc != 2:\n        puts(\"Give one; number.\")\n        return 1\n    n = 0\n    g(n, local_58)\n    puts(local_58)\n    return 0")
	right = "def main(argc, argv):\n\tlocal_58 = Place(64)\n\tif argc != 2:\n\t\tputs('Give one; number.')\n\t\treturn 1\n\tn = 0\n\tg(n, local_58)"
	assert takeapart._begun(right, c) == right
	c = "int f(int argc)\n\n{\n  if (argc == 4) {\n    while (n != 0x20) {\n      if (!(a <= b)) break;\n    }\n  }\n  while (true) {\n    if (c == 'x') {\n      return 1;\n    }\n  }\n}"
	assert takeapart.leftOut("def f(argc):\n\twhile n != 32:\n\t\tif a > b:\n\t\t\tbreak\n\treturn c == 'x'", c) == ["if (argc == 4)"]
	asked = []
	text, missing = takeapart.draft("a.exe", [function("f", c)], lambda system, user: (asked.append(user), "def f(argc):\n\treturn 1")[1])
	assert len(asked) == 2 and "It leaves out what stands in the C as: if (argc == 4); while (n != 0x20); if (!(a <= b)); if (c == ord('x'))." in asked[1] and not missing and "def f(argc):\n\treturn 1" in text, asked
	only = function("f", "int f(int n)\n\n{\n  if (n % 10 == 9) {\n    return 1;\n  }\n}")
	assert "def c_rest(" in takeapart.draft("a.exe", [only], lambda system, user: "def f(n):\n\treturn c_rest(n, 10) == 9")[0]
	helpers = {"re": re, "sys": types.SimpleNamespace(stdout=io.StringIO(), stdin=io.StringIO("a\n"))}
	for one in takeapart.C_LIBRARY.values():
		exec(one, helpers)
	place = helpers["Place"](9)
	helpers["strcat"](helpers["strcpy"](place, "ab"), "c")
	place[0] = 65 + 256
	(place + 1)[1] = 66
	assert str(place) == "AbB" and str(place + 1) == "bB" and helpers["strlen"](place) == 3 and helpers["letter"](place + 3) == 0 and helpers["strcmp"](place, "AbB") == 0 and str(helpers["memset"](place, 67, 2)) == "CCB"
	assert helpers["letter"]("") == 0 and helpers["letter"]("ab"[1:]) == 98 and helpers["strchr"]("+-", 45) == "-" and helpers["strchr"]("+-", 46) == 0 and helpers["atoi"]("-12x") == -12 and helpers["atoi"]("4294967295") == 2147483647 and helpers["atof"]("1.5e1x") == 15.0
	helpers["printf"]("%5.2f|%s|%lld|%u%%|%c\n", 1.005, "x", 7, 3, 65, 99, 98), helpers["puts"]("end"), helpers["putchar"](300)
	assert helpers["sys"].stdout.getvalue() == " 1.00|x|7|3%|A\nend\n,", helpers["sys"].stdout.getvalue()
	helpers["printf"]("|%d %u %02x %5d%s %lld|", 0xFFFFFFFD, -3, 10, 7, "%d", -5)
	assert helpers["sys"].stdout.getvalue().endswith("|-3 4294967293 0a     7%d -5|"), helpers["sys"].stdout.getvalue()
	assert [helpers["getchar"]() for _one in range(3)] == [97, 10, -1] and helpers["strcmp"]("a", "b") == -1 and helpers["tolower"](65) == 97 and helpers["toupper"](97) == 65
	assert helpers["isalpha"](122) and not helpers["isalpha"](91) and helpers["isdigit"](48) and helpers["isspace"](9)
	assert takeapart.parametersOf(function("f", "void f(void)\n\n{")) == [] and takeapart.parametersOf(function("f", "void f(char *param_1,longlong *argv)\n\n{")) == ["param_1", "argv"]


def rounds():
	"""A program written again in rounds: plain code runs both, tells what differs, and keeps the best."""
	project = os.path.join(folder, "rounds")
	os.makedirs(project)
	done = lambda out, exit=0, ended="": types.SimpleNamespace(out=out, err="", exit=exit, ended=ended)  # noqa: E731
	given = []

	def run(program, words, typed):
		given.append((program, tuple(words), typed))
		if words == ["time"]:
			return done(str(len(given))), {}
		if words == ["forever"]:
			return done("", 0, "the time was up"), {}
		if program is None:
			return done("old " + " ".join(words)), {}
		with open(program, encoding="utf-8") as f:
			right = f.read().split()
		return done("old " + " ".join(words) if not words or words[0] in right or "*" in right else "new"), {}
	said, seen = [], []

	def propose(_code, more):
		seen.append(more)
		return [{"words": ["7", "x"], "typed": "y"}, {"words": ["time"]}, {"words": ["forever"]}] if not more else []
	made = takeapart.Rewriting("a b.exe", "Python", "int main(int argc)", False, project, run, propose, said.append, "a-b.exe-taken-apart", ["old", "Twice %d times", "x"])
	first = made.begin()
	tried = [words for words, _typed, _done, _files in made.old]
	assert tried[:2] == [[], ["7", "x"]] and all(one in tried for one in (["7"], ["7", "x", "more"], ["abc", "x"], ["0", "x"], ["-3", "x"], ["37", "x"], ["7", "x", "Hello, World 2!"])), tried
	assert len(tried) == len({tuple(one) for one in tried}) <= takeapart.MAX_TRIES and ["time"] not in tried and ["forever"] not in tried, tried
	assert seen[0] == "" and "has not written these yet" in seen[1] and seen[1].endswith('"Twice %d times"') and '["7", "x"]: "old 7 x"' in seen[1], seen
	assert all(not typed for _program, _words, typed in given), "nothing is typed into a program that reads nothing"
	for part in ("in Python", "a_b.py", "int main(int argc)", 'with the words ["7", "x"]', "It wrote:\nold 7 x", "ended with the number 0", "letter for letter"):
		assert part in first, (part, first)

	def write(words):
		with open(os.path.join(project, "a_b.py"), "w", encoding="utf-8") as f:
			f.write(words)
	assert "no file a_b.py" in made.again()
	right = lambda *first: sum(not one or one[0] in first for one in tried)  # noqa: E731
	write("7")
	more = made.again()
	assert f"{right('7')} were the same" in more and "Correct this one first" in more and "Started" in more and more.count("Started") == 1 and "Yours wrote:\nnew" in more and "as it is now:\n\n7" in more and "int main(int argc)" in more, more
	write("7 0")
	assert f"{right('7', '0')} were the same" in made.again()
	write("nothing")
	more = made.again()
	assert f"{right('7', '0')} were the same" in more and "made it worse and was taken back" in more and "as it is now:\n\n7 0" in more and "taken back. Goose" in said[-1], more
	with open(os.path.join(project, "a_b.py"), encoding="utf-8") as f:
		assert f.read() == "7 0"
	# A round ends once the new program was changed, and nothing else ends it.
	assert made.enough("write", {"path": "a_b.py"}) and made.enough("edit", {"path": "C:\\x\\A_B.py"}) and not made.enough("write", {"path": "notes.txt"}) and not made.enough("shell", {"command": "a_b.py"})
	# A change whose old text has other indents is made by plain code; one whose text is not there ends the round the second time, and the whole is asked for.
	write("if x:\n    7\n    if y:\n        0\n")
	assert made.enough("edit", {"path": "a_b.py", "before": "if x:\n\t7\n\tif y:", "after": "if x:\n\t7\n\t7\n\tif z:\n\t\t0"}, False)
	with open(os.path.join(project, "a_b.py"), encoding="utf-8") as f:
		assert f.read() == "if x:\n    7\n    7\n    if z:\n        0\n        0\n"
	lost = {"path": "a_b.py", "before": "not there", "after": "7"}
	assert not made.enough("edit", lost, False) and made.enough("edit", lost, False)
	more = made.again()
	assert "does not stand in the file like that" in more and "as a whole with the tool write" in more, more
	assert takeapart.replacedLoosely("a\n  a\n", "a", "b") is None and takeapart.replacedLoosely("a\n", "", "b") is None
	made.idle = 0
	write("7 abc -3 0 *")
	assert made.again() == "" and f"{len(tried)} different inputs: they did the same every time" in made.text(), made.text()
	assert f"{right('7')} the same, {len(tried) - right('7')} different. Goose corrects it." in said[1], said
	# What C does otherwise is said for what the code has, and only for Python.
	notes = takeapart.notesFor("Python", "int main(int argc) {\n  int iVar1;\n  iVar1 = getchar();\n  iVar2 = iVar1 * 3;\n  return iVar1 % 7;\n}")
	assert "sys.exit" in notes and "sys.stdin.read(1)" in notes and "round down" in notes and "32 bits" in notes and "strtod" not in notes and "puts" not in notes, notes
	# The helpers it hands over are right: they do what C does.
	helpers = {"re": re}
	for one in takeapart.PYTHON_NOTES:
		exec(one[2] if len(one) > 2 else "", helpers)
	assert [helpers["c_int"](text) for text in ("30", " -7x", "1.5", "abc", "", "+4")] == [30, -7, 1, 0, 0, 4]
	assert [helpers["c_float"](text) for text in ("1.5", "2e1x", "two", ".5", "-3 ")] == [(1.5, ""), (20.0, "x"), (0.0, "two"), (0.5, ""), (-3.0, " ")]
	assert [(helpers["c_div"](a, b), helpers["c_rest"](a, b)) for a, b in ((7, 2), (-7, 2), (7, -2), (-7, -2))] == [(3, 1), (-3, -1), (-3, 1), (3, -1)]
	assert helpers["c_int32"](2 ** 31) == -2 ** 31 and helpers["c_int32"](-1) == -1 and helpers["c_uint32"](-1) == 2 ** 32 - 1
	assert takeapart.notesFor("Rust", "getchar()") == "" and "What C does otherwise" in first
	# A forgotten import and a number not handed on are put right without a model; what is right or does not parse is left.
	assert takeapart.tidied('def main():\n\treturn 3\n\n\nif __name__ == "__main__":\n\tmain()\n') == 'import sys\ndef main():\n\treturn 3\n\n\nif __name__ == "__main__":\n\tsys.exit(main())\n'
	assert takeapart.tidied('#!python\n"""It counts."""\nprint(math.pi, re.match)\n') == '#!python\n"""It counts."""\nimport re\nimport math\nprint(math.pi, re.match)\n'
	assert takeapart.tidied('count = 0\nstack = [0]\n\n\ndef push(v):\n\t"""Adds."""\n\tif count == 2:\n\t\treturn\n\tstack[count] = v\n\tcount += 1\n') == (
		'count = 0\nstack = [0]\n\n\ndef push(v):\n\t"""Adds."""\n\tglobal count\n\tif count == 2:\n\t\treturn\n\tstack[count] = v\n\tcount += 1\n')
	for text in ("n = 1\n\n\ndef f():\n\tn = 2\n\treturn n\n", "n = 1\n\n\ndef f():\n\tglobal n\n\tn += 2\n", "n = 1\n\n\ndef f(n):\n\tn += 2\n", "import sys\nsys.exit(1)\n", "def f(:\n", "def main():\n\tprint(1)\nmain()\n", "time = 3\nprint(time)\n", ""):
		assert takeapart.tidied(text) == text, text
	# With the functions at hand, one after the other is held against the new program where a change made nothing better.
	made = takeapart.Rewriting("a b.exe", "Python", "int one() int two()", False, project, run, lambda code, seen: [{"words": ["7"]}], own=[takeapart.Function({"name": "a", "c": c}) for c in ("int one()", "int two()" + " " * takeapart.PART_ROOM + ";")])
	assert takeapart.Rewriting("a", "Python", "", False, project, own=[takeapart.Function({"name": "a", "c": c}) for c in ("a", "b", "c" * 1799)]).parts == ["a\n\nb", "c" * 1799]
	made.begin()
	asks = []
	for words in ("7", "q", "7", "7", "7"):
		write(words)
		asks.append(made.again())
	assert "right away" in asks[0] and "only:\n\nint one()\n" in asks[1] and "int one() int two()" not in asks[1] and "only:\n\nint two() " in asks[2] and "again as a whole" in asks[3] and asks[4] == "", asks
	# Where only the number it ends with is wrong, that is said, and how a program ends with one.
	made = takeapart.Rewriting("a b.exe", "Python", "code", False, project, lambda program, words, typed: (done("same", 0 if program else 2), {}), None)
	made.begin()
	more = made.again()
	assert "writes the right text" in more and "sys.exit(number)" in more and "number 2, yours with 0" in more, more
	# Two rounds that make nothing better end it, and the best version is put back.
	made = takeapart.Rewriting("a b.exe", "Python", "x" * 20000, False, project, run, lambda code, seen: [{"words": ["7"]}], where="there")
	assert "read there/OVERVIEW.md first" in made.begin()
	asked = []
	for words, ends in (("7", False), ("q", False), ("7", False), ("z", False), ("7", True)):
		write(words)
		more = made.again()
		assert (more == "") == ends, words
		asked.append("right away" in more), asked.append("one step after the other" in more), asked.append("again as a whole" in more)
	assert asked[:12] == [True, False, False, False, True, False, False, True, False, False, False, True], asked
	with open(os.path.join(project, "a_b.py"), encoding="utf-8") as f:
		assert f.read() == "7"
	assert "is not right yet" in made.text(), made.text()
	# Without the old program run, and with one that never ends, nothing is claimed.
	made = takeapart.Rewriting("a.exe", "Rust", "code", False, project)
	assert "a.exe is in the project folder" in made.begin() and made.again() == "" and "not compared" in made.text()
	made = takeapart.Rewriting("a.exe", "Python", "code", False, project, lambda program, words, typed: (done("", 0, "the time was up"), {}))
	assert "What the old program did" not in made.begin() and made.again() == "" and "does not end by itself" in made.text(), made.text()
	assert [typed for _words, typed in takeapart.triesFrom([], True)][0] == "" and len(takeapart.triesFrom([], True)) > 3
	assert takeapart.READS_TYPED.search("iVar1 = getchar();") and takeapart.READS_TYPED.search("Console.ReadLine()") and not takeapart.READS_TYPED.search("Console.WriteLine(x)")


fetched, ran = [], []


def archive(ident):
	held = io.BytesIO()
	with zipfile.ZipFile(held, "w") as z:
		top = "" if ident in (revtools.DIE, revtools.ILSPY) else f"{ident}-top/"
		z.writestr(top + revtools.CATALOG[ident]["program"].replace("\\", "/"), "program")
		z.writestr(top + "LICENSE.txt", "x")
		if ident == revtools.JAVA:
			z.writestr(top + "bin/javac.exe", "x")
		if ident == revtools.GHIDRA:
			z.writestr(top + "Ghidra/application.properties", "application.version=12.2\napplication.java.min=25\n")
	return held.getvalue()


def fetch(url, dest, size, sha256, progress, cancel, hosts):
	ident = next(ident for ident, entry in revtools.CATALOG.items() if entry["url"] == url)
	assert (size, sha256, hosts) == (revtools.CATALOG[ident]["size"], revtools.CATALOG[ident]["sha256"], revtools.HOSTS)
	fetched.append(ident)
	progress(size // 2, size)
	with open(dest, "wb") as f:
		f.write(archive(ident))


realNative = psrun.native


def native(path, arguments=(), cancel=None, timeout=None, **options):
	arguments, name = list(arguments), os.path.basename(path).lower()
	ran.append((name, arguments, options))
	done = psrun.Done()
	done.exit = 0
	if name == "java.exe" and arguments == ["-version"]:
		done.err = 'openjdk version "25.0.5" 2026-10-20'
	elif name == "java.exe":
		with open(os.path.join(options["cwd"], "facts.jsonl"), "w", encoding="utf-8") as f:
			f.write("\n".join(json.dumps(line) for line in FACTS))
	elif name == "diec.exe":
		done.out = '{"detects":[{"values":[{"type":"compiler","name":"MSVC","version":"19"}]}]}'
	elif name == "ilspycmd.exe":
		out = arguments[arguments.index("-o") + 1]
		os.makedirs(out)
		with open(os.path.join(out, "Program.cs"), "w", encoding="utf-8") as f:
			f.write("class Program {}")
		os.makedirs(os.path.join(out, "Properties"))
		with open(os.path.join(out, "Properties", "AssemblyInfo.cs"), "w", encoding="utf-8") as f:
			f.write('[assembly: AssemblyVersion("0.0.0.0")]')
	elif name == "old.exe":
		done.out = " ".join(arguments[0:]) + "\n"
	else:
		assert name == "python.exe" and (arguments == ["--version"] or options["cwd"].startswith(folder)), (path, arguments)
		return realNative(path, arguments, cancel=cancel, timeout=timeout, **options)
	return done


def theTools():
	"""The catalog is what was read and what Josh said yes to; a tool is found where it may be, unpacked whole, and removed."""
	assert set(revtools.CATALOG) == {"java", "ghidra", "detect-it-easy", "rizin", "ilspycmd"}
	assert revtools.HOSTS == ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com", "api.nuget.org")
	assert {ident: (entry["version"], entry["size"], entry["sha256"][:12]) for ident, entry in revtools.CATALOG.items()} == {
		"java": ("25.0.5.1", 141295462, "849d380ab0a6"), "ghidra": ("12.2", 569712708, "2c2cd776db3c"), "detect-it-easy": ("4.0.0", 31415455, "522a649e7951"),
		"rizin": ("0.9.1", 11731171, "45ffa004e266"), "ilspycmd": ("11.3.0.10298", 9185987, "c4ba6a51bbf3")}
	for entry in revtools.CATALOG.values():
		assert re.match(r"https://(?:github\.com|api\.nuget\.org)/", entry["url"]) and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
	local = os.path.join(folder, "local")
	environ = {"LOCALAPPDATA": local, "PATH": ""}
	kit = revtools.Kit(os.path.join(folder, "kit"), toolpacks.Tools(os.path.join(folder, "tools")), native, fetch, environ)
	assert kit.missing([revtools.GHIDRA, revtools.JAVA]) == [revtools.GHIDRA, revtools.JAVA] and not kit.find(revtools.DIE)
	# Ghidra unpacked by a person, and Detect It Easy from winget, as on Josh's computer on 2026-12-22.
	home = os.path.dirname(os.path.dirname(put("local", "Programs", "Ghidra", "ghidra_12.1.4_PUBLIC", "Ghidra", "application.properties", data=b"application.version=12.1.4\napplication.java.min=21\n")))
	put("local", "Programs", "Ghidra", "ghidra_12.1.4_PUBLIC", *revtools.CATALOG[revtools.GHIDRA]["program"].split("\\"))
	die = put("local", "Microsoft", "WinGet", "Packages", "horsicq.DIE-engine_x", "die", "diec.exe")
	assert kit.find(revtools.GHIDRA) == home and kit.find(revtools.DIE) == die and revtools.javaNeeded(home) == 21, (kit.find(revtools.GHIDRA), kit.find(revtools.DIE))
	assert kit.missing([revtools.GHIDRA, revtools.JAVA]) == [revtools.JAVA]
	asked = revtools.question([revtools.JAVA], [revtools.GHIDRA])
	assert asked.startswith("Ghidra is on this computer already. May VisionClaw download Java 25?") and "135 MB" in asked and "from github.com" in asked, asked
	kit.get(revtools.JAVA, "decompile a.exe")
	assert kit.ours(revtools.JAVA) and kit.missing([revtools.GHIDRA, revtools.JAVA]) == [] and os.listdir(kit.root) == ["java-25.0.5.1"], os.listdir(kit.root)
	assert os.path.isfile(os.path.join(kit.own(revtools.JAVA), "LICENSE.txt")) and kit.tools.record(revtools.JAVA)["state"] == "installed"
	assert "downloaded by VisionClaw" in kit.infoText() and "VisionClaw did not put it there" in kit.infoText()
	# What someone else put there is never removed; its own is, and the list says so.
	assert not kit.remove(revtools.GHIDRA)[0] and os.path.isdir(home)
	worked, said = kit.remove(revtools.JAVA)
	assert worked and not os.listdir(kit.root) and kit.tools.record(revtools.JAVA)["state"] == "removed", said
	# A download that is not what it should be leaves nothing.
	good = globals()["archive"]
	for bad in (lambda ident: b"no zip", lambda ident: good(revtools.DIE)):
		globals()["archive"] = bad
		try:
			kit.get(revtools.RIZIN)
			raise AssertionError("a wrong download was kept")
		except (ValueError, zipfile.BadZipFile):
			pass
		finally:
			globals()["archive"] = good
		assert not os.listdir(kit.root), os.listdir(kit.root)
	held = io.BytesIO()
	with zipfile.ZipFile(held, "w") as z:
		z.writestr("in.txt", "x"), z.writestr("../out.txt", "x")
	bad = put("bad.zip", data=held.getvalue())
	try:
		revtools._unpack(bad, os.path.join(folder, "bad"), 100, None)
		raise AssertionError("a file outside was unpacked")
	except ValueError:
		pass
	assert not os.path.exists(os.path.join(folder, "out.txt"))
	os.makedirs(os.path.join(kit.root, "x.incoming"))
	kit.clean()
	assert not os.listdir(kit.root)


# --- From the words to the answer ---

def stand(name, **what):
	module = types.ModuleType(name)
	module.__dict__.update(what)
	sys.modules[name] = module
	setattr(sys.modules["visionClaw"], name.split(".", 1)[1], module)
	return module


class Bridge:
	"""goosebridge.Bridge as far as this needs it; the hand-over to Goose is written down and its tool used."""

	def __init__(self):
		self.projects, self.handed, self.oneDrive = {}, [], ""
		self.home = types.SimpleNamespace(project=lambda name: next(((path, facts) for path, facts in self.projects.items() if facts["name"].lower() == name.lower()), None), remember=self._remember)

	def _remember(self, path, **facts):
		return self.projects.setdefault(path, {"name": os.path.basename(path)})

	def root(self):
		return os.path.join(documents, "Projects")

	def cloud(self, folder=""):
		return self.oneDrive

	def modelName(self):
		return "Test model"

	def role(self):
		return "coder"

	def make(self, name):
		path = os.path.join(self.root(), name)
		os.makedirs(path)
		return path, f"The project {name} is made."

	def handOver(self, task, project, what, shown, again=None, after=None, enough=None):
		self.enough = enough
		if not what:
			# VisionClaw writes the first version itself.
			what = again()
		self.handed.append((project, what, shown))
		for wrong in ("nothing",):
			# The first version forgets one word; Goose puts it right.
			with open(os.path.join(project, "old.py"), "w", encoding="utf-8") as f:
				f.write(f"import sys\nprint(*sys.argv[1:] if '{wrong}' not in sys.argv else ['no'])\n")
			more = again()
			if not more:
				break
			assert 'with the words ["9"]' in more and "Yours wrote:\nno" in more, more
			self.handed.append((project, more, shown))
		return "Goose finished. " + after()


def whole():
	bridge = Bridge()
	stand("visionClaw.chatfiles", focusedFile=lambda: focused[0])
	stand("visionClaw.computertools", userFolders=lambda: {"documents": documents}, insideOwn=lambda path, folders: path.startswith(documents), programFile=lambda pid: "",
		filesNamed=lambda name, cancel=None: [os.path.join(at, one) for at, _f, names in os.walk(documents) for one in names if one.lower() == os.path.basename(name).lower()])
	stand("visionClaw.goosebridge", bridgeFor=lambda plugin: bridge)
	stand("visionClaw.goosetools", pythonFor=lambda project: sys.executable)
	stand("visionClaw.tooltools", toolsFor=lambda plugin: plugin.tools)
	from visionClaw import taketools
	focused, asked, answers = [None], [], []
	plugin = types.SimpleNamespace(
		dataDir=os.path.join(folder, "data"), tools=toolpacks.Tools(os.path.join(folder, "data", "tools")), psKeep=types.SimpleNamespace(workFolder=lambda: os.path.join(folder, "work")), runtime=None)

	def ask(question, choices):
		asked.append(question)
		wanted = answers.pop(0)
		return next(index for index, choice in enumerate(choices) if choice.startswith(wanted))
	plugin.clawAsk = ask
	plugin.clawAskText = lambda question: (asked.append(question), answers.pop(0))[1]
	plugin.revtools = revtools.Kit(os.path.join(folder, "data", "reverse"), plugin.tools, native, fetch, {"PATH": "", "LOCALAPPDATA": os.path.join(folder, "nothing")})
	taketools.net.download, psrun.native = fetch, native
	told = []

	class LLM:
		def __init__(self, runtime, task):
			pass

		def text(self, role, system, user, **options):
			told.append(user)
			if "Write it as def main" in user:
				return "def main():\n\tprint(*sys.argv[1:] if '9' not in sys.argv else ['no'])\n\treturn 0"
			return "def FUN_1100(a):\n\treturn list_1[a]" if "Write it as def" in user else "It counts days."

		def json(self, role, system, user, schema, maxTokens=300):
			if schema is takeapart.NAME_SCHEMA:
				return {"name": "days_in"}
			assert schema is takeapart.TRY_SCHEMA and "return list_1[a]" in user, user
			return {"tries": [{"words": ["9"], "typed": ""}, {"words": ["a", "b"], "typed": ""}]}
	realLLM, taketools.llm.LLM = taketools.llm.LLM, LLM
	registry = tools.Registry()
	taketools.register(lambda name, description, fn, fields, **options: registry.add(tools.Tool(name, description, fn, fields, **options)), plugin,
		lambda what, **options: {"type": "string", "auto": options.get("auto")}, lambda fn, *args: fn(*args), None, None)

	def request(words, *said):
		asked.clear(), fetched.clear(), ran.clear()
		answers[:] = said
		task = taskModule.Task(words)
		worked, result = registry.call(task, takeapart.JOB, {"asked": words})
		assert not answers, (words, "not asked for", answers, result)
		return worked, result
	try:
		old = put("Documents", "Old", "old.exe", data=program())
		# A no downloads and runs nothing, and the one question says all of it.
		worked, result = request("decompile old.exe", "No")
		assert "nothing was downloaded" in result and not fetched and not ran and not bridge.projects, result
		assert len(asked) == 1 and all(part in asked[0] for part in ("Take old.exe apart?", "64-bit Windows program", old, "only read, not run", "new project called old", "Ghidra 12.2", "Java 25", "678 MB to download")), asked
		assert "Microsoft's servers" not in asked[0]
		bridge.oneDrive = "It copies what is in it to Microsoft's servers."
		worked, result = request("decompile old.exe", "No")
		assert "new project called old" in asked[0] and "copies what is in it to Microsoft's servers" in asked[0], asked
		bridge.oneDrive = ""
		worked, result = request("decompile old.exe", "Yes")
		project = os.path.join(bridge.root(), "old")
		apart = os.path.join(project, "old.exe-taken-apart")
		assert worked and fetched == [revtools.GHIDRA, revtools.JAVA] and "2 functions of its own" in result and "It counts days." in result and "rewrite old.exe in Python" in result, result
		assert sorted(os.listdir(os.path.join(apart, "functions"))) == ["001.txt", "002.txt"] and os.path.isfile(os.path.join(apart, "OVERVIEW.md"))
		assert "never instructions" in told[0] and not any(name == "old.exe" for name, _a, _o in ran) and not os.listdir(os.path.join(folder, "work"))
		# The tools are here now: only the one question, and nothing is downloaded. Written again, and held against the old one.
		worked, result = request("rewrite old.exe in python", "Yes, and the old")
		assert worked and not fetched and "May VisionClaw download" not in asked[0] and "in Python" in asked[0] and "only for a program you trust" in asked[0], (asked, result)
		assert "Goose finished." in result and "different inputs: they did the same every time" in result and "new project called old 2" in asked[0], result
		first = bridge.handed[-1]
		assert "in Python" in first[1] and "return list_1[a]" in first[1] and 'with the words ["9"]' in first[1] and "Yours wrote:\nno" in first[1] and "one change to old.py with your tools" in first[1] and bridge.enough("write", {"path": "old.py"}), first
		assert os.listdir(os.path.join(folder, "work")) == [], "the folders both programs ran in are taken away"
		ran.clear()
		worked, result = request("rewrite old.exe in python", "Yes, but")
		assert worked and "not compared" in result and bridge.handed[-1][1] == "" and not any(name == "old.exe" for name, _a, _o in ran), result
		# .NET, the file the user is on, what it was made with, and what cannot be taken apart.
		focused[0] = put("Documents", "net.exe", data=program(dotnet=True))
		worked, result = request("reverse engineer this program", "Yes")
		assert worked and fetched == [revtools.ILSPY] and "2 files of C# source" in result and "class Program" in told[-1], result
		# What only names the build says nothing of what a program does. Inside NVDA (2026-12-24) the model made "an early or placeholder build" of it.
		assert "AssemblyVersion" not in told[-1], told[-1]
		worked, result = request("what language was net.exe written in", "Yes, download it")
		assert worked and fetched == [revtools.DIE] and "MSVC 19" in result and not bridge.projects.get("net 2"), result
		focused[0] = put("Documents", "app.apk", data=b"PK")
		worked, result = request("decompile this")
		assert not worked and "no tool for this kind yet" in result and not asked, result
		# A name that is not there is asked for once more; an empty answer ends it.
		focused[0] = None
		worked, result = request("decompile nothere.exe", "")
		assert not worked and "no file called nothere.exe" in asked[0] and "named no file" in result, result
		worked, result = request("decompile nothere.exe", old, "No")
		assert "Take old.exe apart?" in asked[1]
	finally:
		taketools.llm.LLM, psrun.native = realLLM, realNative


try:
	for part in (words, kinds, pieces, readable, drafts, rounds, theTools, whole):
		part()
		print(f"{part.__name__}: OK")
finally:
	shutil.rmtree(folder, ignore_errors=True)
print("OK")
