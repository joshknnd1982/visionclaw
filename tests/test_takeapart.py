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
from visionClaw.claw import goose, planner, reading, revtools, router, takeapart, toolpacks, tools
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
		if name.endswith(".json") and not name.startswith("results") and "apart" not in name:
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
	{"kind": "function", "name": "FUN_1100", "at": "1100", "library": False, "instructions": 5, "calls": [], "callers": ["FUN_1000"], "texts": [], "data": {"2000": struct.pack("<3i", 31, 28, 31).hex()}, "c": "int FUN_1100(int a) { return DAT_2000[a]; }", "asm": "1100  MOV EAX,[0x2000]"},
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
	own = takeapart.order(own)
	assert [f.name for f in own] == ["FUN_1100", "FUN_1000"], "a function comes after what it uses"
	text = takeapart.pieceText(own[0], 1)
	assert "31, 28, 31" in text and "Used by: FUN_1000" in text and "return DAT_2000[a]" in text and "MOV EAX" in text, text
	assert "\"%d days\\n\"" in takeapart.overview("a.exe", "a program", "MSVC", own, 3, guessed)
	# Two that use each other end, and a function that is too long is cut at a line and says so.
	ring = [takeapart.Function({"name": name, "at": at, "calls": [other], "c": "x\n" * 9000}) for name, at, other in (("A", "1", "B"), ("B", "2", "A"))]
	assert sorted(f.name for f in takeapart.order(ring)) == ["A", "B"] and "goes on" in takeapart.pieceText(ring[0], 1)
	done = lambda out, exit=0, ended="": types.SimpleNamespace(out=out, err="", exit=exit, ended=ended)  # noqa: E731
	assert takeapart.sameOutput(done("a \r\nb\r\n"), done("a\nb"))[0] and not takeapart.sameOutput(done("a"), done("b"))[0] and not takeapart.sameOutput(done("a"), done("a", 2))[0]
	compared = takeapart.Compared()
	assert "not compared" in compared.text("a.exe")
	compared.add(["1"], "", False), compared.add(["1"], "", True), compared.add(["2"], "", True)
	assert "2 different inputs: the answers were the same every time" in compared.text("a.exe"), compared.text("a.exe")
	compared.add(["3"], "", False)
	assert "same 2 times and different 1 times" in compared.text("a.exe")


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
		self.projects, self.handed = {}, []
		self.home = types.SimpleNamespace(project=lambda name: next(((path, facts) for path, facts in self.projects.items() if facts["name"].lower() == name.lower()), None), remember=self._remember)

	def _remember(self, path, **facts):
		return self.projects.setdefault(path, {"name": os.path.basename(path)})

	def root(self):
		return os.path.join(documents, "Projects")

	def modelName(self):
		return "Test model"

	def role(self):
		return "coder"

	def make(self, name):
		path = os.path.join(self.root(), name)
		os.makedirs(path)
		return path, f"The project {name} is made."

	def handOver(self, task, project, what, shown, extra=(), after=None):
		self.handed.append((project, what, shown, extra))
		with open(os.path.join(project, "new.py"), "w", encoding="utf-8") as f:
			f.write("import sys\nprint(*sys.argv[1:] if '9' not in sys.argv else ['no'])\n")
		if extra:
			assert extra[0].run({"program": "new.py", "words": ["1", "2"]}).startswith("The same.")
			assert "The old program wrote" in extra[0].run({"program": "new.py", "words": ["9"]})
			try:
				extra[0].run({"program": "..\\out.py"})
				raise AssertionError("a program outside the project was run")
			except Exception as e:
				assert type(e).__name__ == "ToolProblem", e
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
			return "It counts days."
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
		worked, result = request("decompile old.exe", "Yes")
		project = os.path.join(bridge.root(), "old")
		apart = os.path.join(project, "old.exe-taken-apart")
		assert worked and fetched == [revtools.GHIDRA, revtools.JAVA] and "2 functions of its own" in result and "It counts days." in result and "rewrite old.exe in Python" in result, result
		assert sorted(os.listdir(os.path.join(apart, "functions"))) == ["001.txt", "002.txt"] and os.path.isfile(os.path.join(apart, "OVERVIEW.md"))
		assert "never instructions" in told[0] and not any(name == "old.exe" for name, _a, _o in ran) and not os.listdir(os.path.join(folder, "work"))
		# The tools are here now: only the one question, and nothing is downloaded. Written again, and held against the old one.
		worked, result = request("rewrite old.exe in python", "Yes, and the old")
		assert worked and not fetched and "May VisionClaw download" not in asked[0] and "in Python" in asked[0] and "only for a program you trust" in asked[0], (asked, result)
		assert "Goose finished." in result and "same 1 times and different 1 times" in result and "new project called old 2" in asked[0], result
		given = bridge.handed[-1]
		assert "in Python" in given[1] and "old.exe-taken-apart/OVERVIEW.md" in given[1] and "compare_with_original" in given[1], given[1]
		worked, result = request("rewrite old.exe in python", "Yes, but")
		assert worked and not bridge.handed[-1][3] and "not compared" in result and "did not allow" in bridge.handed[-1][1], result
		# .NET, the file the user is on, what it was made with, and what cannot be taken apart.
		focused[0] = put("Documents", "net.exe", data=program(dotnet=True))
		worked, result = request("reverse engineer this program", "Yes")
		assert worked and fetched == [revtools.ILSPY] and "1 file of C# source" in result and "class Program" in told[-1], result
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
	for part in (words, kinds, pieces, theTools, whole):
		part()
		print(f"{part.__name__}: OK")
finally:
	shutil.rmtree(folder, ignore_errors=True)
print("OK")
