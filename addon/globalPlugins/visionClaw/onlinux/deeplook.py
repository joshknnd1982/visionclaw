# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - its native helpers (claw/native.py, claw/nativebuild.py, nativetools.py): small programs that look at
# one window from outside as a last resort, after a question every time. On Windows there are five programs in C++; here one
# program, looker.py, does the work of all five through AT-SPI and the X server, run by the package's own Python. It is run only
# where its SHA-256 is the one the package was built with.
#
# A helper that is written here is C++ too: the frame (filter.cpp) with the few lines of the model for hard cases, built with
# the C++ compiler of this computer. The checks are those of Windows: the model's lines (native.checkBody), what the built
# program uses of the system, read from the program's own file (imports, checkImports), and the three questions.

import dataclasses
import json
import os
import re
import struct

from ..claw import host, lastresort, native

HERE = os.path.dirname(os.path.abspath(__file__))
LOOKER, FRAME = "looker.py", "filter.cpp"
LOOKS = {
	"compare-views": "it looks at one window in two ways, through the accessibility interface AT-SPI and at the windows inside it that the X server knows, and counts for each what it knows",
	"uia-tree": "it looks at one window through AT-SPI and reports every element: its name, kind, identifier, whether the keyboard can reach it, its keys and what can be done with it",
	"msaa-tree": "it looks at one window through AT-SPI and reports of every element its role, states, actions, keyboard shortcut, description and number of parts; a value only where it is a setting such as a slider's",
	"win-controls": "it looks at the windows inside one window, as the X server knows them, and reports each: its class, title, number and whether it is shown",
	"a11y-probe": "it asks one window whether it answers AT-SPI, and with which toolkit, and counts what is near its top",
}


@dataclasses.dataclass(frozen=True)
class Window:
	"""The window that is looked at. It counts as its number where a number is wanted."""
	pid: int
	number: int
	title: str

	def __int__(self):
		return self.number or self.pid

	def __bool__(self):
		return bool(self.number or self.pid)

	def __str__(self):
		return str(int(self))


def front(found):
	"""The window in front, from what Linda knows of it. Linda's main thread."""
	from . import x11
	number = 0
	try:
		number = x11.front()
	except x11.Unavailable:
		pass  # in a Wayland session AT-SPI alone is asked
	return Window(int(getattr(found, "processID", 0) or 0), number, " ".join(str(getattr(found, "name", "") or "").split()))


def _fact():
	found = host.paths().get("looker")
	return found if isinstance(found, dict) else {}


def _python():
	found = host.paths().get("programPython")
	return found.get("path") if isinstance(found, dict) else ""


class Helpers(native.Helpers):
	def __init__(self, _shipped, folder="", store=None, run=None, clock=None):
		super().__init__(HERE, folder, store, run, clock)

	def manifest(self):
		if not _fact() or not _python():
			return None
		return {"helpers": {name: dict(_fact(), file=LOOKER, looks=looks) for name, looks in LOOKS.items()}}

	def start(self, name, path, window, nodes, depth, seconds, **options):
		plan = dict(helper=name if name in LOOKS else "uia-tree", nodes=int(nodes), depth=int(depth), seconds=int(seconds))
		plan.update(pid=window.pid, window=window.number, title=window.title) if isinstance(window, Window) else plan.update(window=int(window))
		done = self.run(_python(), [path if name in LOOKS else super().locate("uia-tree")], text=json.dumps(plan), **options)
		if name in LOOKS or getattr(done, "ended", "") or getattr(done, "exit", None) != 0:
			return done
		records = native.parseLines(done.out)
		elements = [record for record in records if record["kind"] == "node"]
		chosen = self.run(path, [], text="".join(_facts(element) + "\n" for element in elements), **options)
		if getattr(chosen, "ended", "") or getattr(chosen, "exit", None) != 0:
			return chosen
		numbers = str(chosen.out or "").split()
		if not numbers or numbers.pop() != "end":
			return chosen
		wanted = [elements[int(number)] for number in numbers if number.isdigit() and int(number) < len(elements)]
		others = [record for record in records if record["kind"] not in ("node", "end")]
		done.out = "\n".join(map(json.dumps, [*others, *wanted, dict(kind="reported", reported=len(wanted), of=len(elements)), *(record for record in records if record["kind"] == "end")]))
		return done

	def check(self, name, path, **options):
		return self.run(_python(), [path, "--selftest"], **options) if name in LOOKS else self.run(path, ["--selftest"], **options)

	def removeQuestion(self, names):
		if any(name not in LOOKS for name in names):
			return super().removeQuestion(names) + (" Those that came with VisionClaw stay as a file of its package." if len(names) > 1 else "")
		what = lastresort.saidName(names[0]) if len(names) == 1 else f"all {len(names)} native helpers"
		return f"Remove {what}? VisionClaw does not use {'it' if len(names) == 1 else 'them'} any more. The program itself is a part of VisionClaw's package and stays there. It stays turned off until you say: turn the helper back on."

	def remove(self, name):
		if name not in LOOKS:
			return super().remove(name)
		self.record(name, make=True).update({"state": native.REMOVED, "removed": self.today(), "route": native.SHIPPED})
		saved = self._save()
		said = lastresort.saidName(name)
		return f"{said[0].upper()}{said[1:]} is turned off, so it is not used any more." + ("" if saved else " VisionClaw's list of tools could not be written, so it may be used again after Linda starts anew.") + f" To use it again, say: turn the {name} helper back on."


def _facts(element):
	"""One element as filter.cpp reads it."""
	def plain(name):
		return " ".join(str(element.get(name) or "").split())
	flags = "".join(str(int(bool(element.get(name)))) for name in ("control", "focusable", "focused", "enabled", "offscreen", "password"))
	return "\t".join([*map(plain, ("name", "class", "framework", "localized", "id", "typeName")), str(element.get("depth", 0)), flags, ",".join(element.get("patterns") or ())])


# --- What a look found, in plain words ---

def _tree(layer):
	if not layer or not layer.get("answers"):
		return "AT-SPI, the interface a screen reader reads on Linux, gave nothing for this window."
	count, focusable, unnamed = native._count, layer.get("focusable", 0), layer.get("focusableUnnamed", 0)
	return f"AT-SPI reports {count(layer.get('nodes', 0), 'element')}, {layer.get('named', 0)} of them with a name, down to level {layer.get('deepest', 0)}." + (
		f" The keyboard can reach {focusable} of them" + (f", and {unnamed} of those have no name." if unnamed else ", and each of those has a name.") if focusable else "")


def _inside(layer):
	if not layer:
		return ""
	if not layer.get("nodes"):
		return "The X server knows no windows inside this one: the program draws whatever it shows itself, as most do on Linux."
	return f"The X server knows {native._count(layer['nodes'], 'window')} inside this one, {layer.get('visible', 0)} of them shown."


def _verdict(tree):
	named = tree and tree.get("answers") and (tree.get("focusable", 0) - tree.get("focusableUnnamed", 0) if tree.get("focusable") else tree.get("named", 0))
	if not named:
		return "Nothing here has a name that a screen reader could say, so no fix can read names from the window: what is shown has to be read from its picture, with NVDA+Alt+O for the overlay or by asking VisionClaw to describe the window."
	if tree.get("focusableUnnamed"):
		return "A fix for this window can read it through AT-SPI, and would have to name what has no name."
	return "What the keyboard reaches has its name, so NVDA's usual way of reading this window is as good as any."


def said(look, whole=False):
	if look.problem and not look.records:
		return f"The native helper did not look: {look.problem}"
	tree, inside = native._layer(look, "uia") or native._layer(look, "msaa"), native._layer(look, "win32")
	lines = [f"A native helper, {look.helper}, looked at {native._window(look)} from outside and changed nothing."]
	if look.problem:
		lines.append(f"It did not finish: {look.problem} What it found until then follows.")
	if look.helper != "win-controls":
		lines.append(_tree(tree))
		if look.head.get("class"):
			lines.append(f"Its program is made with {look.head['class']}.")
	if inside or look.helper == "win-controls":
		lines.append(_inside(inside) or "This is a Wayland session, where no program is told of the windows of another.")
	if look.helper in ("compare-views", "a11y-probe"):
		lines.append(_verdict(tree))
	if look.truncated:
		lines.append("It stopped at its limit of " + ("time" if look.ending.get("reason") == "time" else "things to look at") + f", after {look.ending.get('nodes', 0)}: there is more in this window than was looked at.")
	nodes = look.of("node")
	if look.helper == "a11y-probe":
		lines.append("This helper only counts near the top of the window. For each element, ask for the helper that compares what each layer knows.")
	elif nodes and whole:
		for layer, title in (("uia", "What AT-SPI reports"), ("msaa", "What AT-SPI reports"), ("win32", "The windows inside it")):
			own = [node for node in nodes if node.get("layer") == layer]
			if own:
				lines.append(f"{title}, {native._count(len(own), 'line')}:")
				lines += [native._nodeLine(node) for node in own]
	elif nodes:
		kinds = {}
		for node in nodes:
			if node.get("layer") == "uia" and node.get("focusable") and not node.get("name"):
				kind = str(node.get("localized") or node.get("typeName") or "element")
				kinds[kind] = kinds.get(kind, 0) + 1
		if kinds:
			lines.append("Without a name, though the keyboard reaches them: " + ", ".join(native._count(number, kind) for kind, number in sorted(kinds.items())) + ".")
		lines.append("That is the summary. For every element one by one, ask again and say: with every element.")
	return "\n".join(line for line in lines if line)


def noteText(look):
	if not look.worked:
		return ""
	tree, inside, parts = native._layer(look, "uia") or native._layer(look, "msaa"), native._layer(look, "win32"), []
	if tree is not None:
		parts.append(f"AT-SPI names {tree.get('named', 0)} of {tree.get('nodes', 0)} elements" if tree.get("answers") else "AT-SPI gives nothing")
	if inside is not None:
		parts.append(f"{inside.get('nodes', 0)} windows inside it")
	made = str(look.head.get("class") or "")
	return f"A native look ({look.helper}) at the window" + (f" of a program made with {made}" if made else "") + " found: " + "; ".join(parts) + "." if parts else ""


# --- A helper that is built here ---

class Compiler:
	"""The C++ compiler of this computer, in the place of Microsoft's."""

	def __init__(self, path, version):
		self.cl, self.dumpbin, self.version = path, "", version

	def said(self):
		return f"the C++ compiler {self.version}"


def toolchain(run):
	"""(Compiler or None, why not)"""
	path = next(filter(None, map(host.program, ("g++", "clang++", "c++"))), "")
	if not path:
		return None, "There is no C++ compiler on this computer. To have it brought through Nix, after a question, say: get the tool gcc."
	done = run(path, ["--version"], timeout=30)
	lines = str(getattr(done, "out", "") or "").strip().splitlines()
	return Compiler(path, lines[0].strip() if lines else os.path.basename(path)), ""


def compileArguments(source, exe):
	return ["-std=c++17", "-O2", "-Wall", "-fdiagnostics-color=never", "-o", exe, source]


_ERROR = re.compile(r"^(?P<file>[^:\n]+):(?P<line>\d+):(?:\d+:)? (?:fatal )?error: (?P<message>.+)$", re.MULTILINE)
_LINK = re.compile(r"undefined (?:reference to|symbol:?) .+$", re.MULTILINE)
# What a message of g++ or clang means, by the number Microsoft's compiler has for it (native.COMPILER_CATEGORIES).
_MEANS = (
	("C1083", r"No such file or directory|file not found"), ("C2065", r"was not declared|undeclared|has no member|no member named|does not name|unknown type"),
	("C2664", r"no matching function|cannot convert|could not convert|invalid conversion|too (?:many|few) arguments|no match for|no viable"), ("C2143", r"\bexpected\b|missing terminating|stray"))


def diagnostics(text):
	"""The errors in what the compiler wrote, as native.diagnostics gives those of Microsoft's."""
	found = []
	for match in _ERROR.finditer(str(text or "")):
		message = match.group("message").strip()
		code = next((code for code, pattern in _MEANS if re.search(pattern, message)), "C0000")
		found.append({"file": os.path.basename(match.group("file")), "line": int(match.group("line")), "code": code, "message": "Cannot open include file: " + message if code == "C1083" else message})
	return found or [{"file": "", "line": 0, "code": "LNK2019", "message": match.group(0).strip()} for match in _LINK.finditer(str(text or ""))]


ALLOWED_LIBRARIES = re.compile(r"(?:libstdc\+\+|libgcc_s|libc|libm|libc\+\+|libc\+\+abi|ld-linux[\w-]*)\.so(?:\.\d+)*")
# What a helper uses of them: letters and lists in memory, its own input and output, and what every program in C++ begins and ends with.
_ALLOWED = re.compile(
	r"__libc_start_main|__cxa_(?:finalize|atexit|begin_catch|end_catch|rethrow|throw_bad_array_new_length|call_terminate)|__stack_chk_fail|__gmon_start__|_ITM_(?:de)?registerTMCloneTable|_Unwind_Resume|__gxx_personality_v0"
	r"|(?:__)?(?:w?mem(?:cpy|move|set|cmp|chr)|strlen|strcmp|wcslen|towlower|fread|fwrite|puts|putchar|printf|stdin|stdout|setlocale|abort)(?:_chk)?"
	r"|_Zn[wa]m\w*|_Zd[la]Pv\w*|_ZSt\d+__(?:throw_|glibcxx_assert_fail)\w+|_ZSt9terminatev|_ZNK?St(?:7__cxx11|3__1)?12basic_string\w*")


def dynamic(path):
	"""(the libraries a program or a library needs, the folders it looks for them in), from its dynamic section (elf(5))."""
	try:
		with open(path, "rb") as f:
			data = f.read()
		if data[:6] != b"\x7fELF\x02\x01":
			return [], []
		libraries, folders = [], []
		at, size, many = struct.unpack_from("<Q", data, 40)[0], *struct.unpack_from("<HH", data, 58)
		sections = [struct.unpack_from("<IIQQQQIIQQ", data, at + number * size) for number in range(many)]
		for section in sections:
			if section[1] != 6:  # SHT_DYNAMIC
				continue
			for place in range(section[4], section[4] + section[5], section[9] or 16):
				tag, value = struct.unpack_from("<qQ", data, place)
				if tag == 0:
					break
				if tag in (1, 15, 29):  # DT_NEEDED, DT_RPATH, DT_RUNPATH
					begins = sections[section[6]][4] + value
					said = data[begins:data.index(b"\0", begins)].decode("utf-8", "replace")
					libraries += [said] if tag == 1 else []
					folders += said.replace("$ORIGIN", os.path.dirname(path)).split(":") if tag != 1 else []
	except (OSError, struct.error, ValueError, IndexError):
		return [], []
	return libraries, folders


def imports(path):
	"""{library: [what the program uses that is not in it]}, read from the program itself: its dynamic section and symbols
	(elf(5)). The names are not told apart by library in such a file, so all of them stand with the first."""
	try:
		with open(path, "rb") as f:
			data = f.read()
		if data[:6] != b"\x7fELF\x02\x01":
			return {}
		at, size, many = struct.unpack_from("<Q", data, 40)[0], *struct.unpack_from("<HH", data, 58)
		sections = [struct.unpack_from("<IIQQQQIIQQ", data, at + number * size) for number in range(many)]

		def text(section, offset):
			begins = section[4] + offset
			return data[begins:data.index(b"\0", begins)].decode("ascii", "replace")
		libraries, names = [], []
		for section in sections:
			kind, offset, length, link, step = section[1], section[4], section[5], section[6], section[9]
			if kind == 6:  # SHT_DYNAMIC
				for place in range(offset, offset + length, step or 16):
					tag, value = struct.unpack_from("<qQ", data, place)
					if tag == 0:
						break
					if tag == 1:  # DT_NEEDED
						libraries.append(text(sections[link], value))
			if kind == 11:  # SHT_DYNSYM
				for place in range(offset + step, offset + length, step):
					name, _info, _other, where = struct.unpack_from("<IBBH", data, place)
					if where == 0 and name:
						names.append(text(sections[link], name))
	except (OSError, struct.error, ValueError, IndexError):
		return {}
	return {library: sorted(set(names)) if number == 0 else [] for number, library in enumerate(libraries)}


def checkImports(found):
	"""Why a built program is not run, from what it uses of the system: [] where nothing was found."""
	if not found or not any(found.values()):
		return ["What the program uses of the system could not be read, so it is not run."]
	return [f"It uses the library {library}, which a helper that only looks does not need." for library in found if not ALLOWED_LIBRARIES.fullmatch(library)] + [
		f"It uses {name}, which is not among the calls a helper may make." for names in found.values() for name in names if not _ALLOWED.fullmatch(name)]
