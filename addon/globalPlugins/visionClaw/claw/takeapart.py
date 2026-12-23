# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A program taken apart and written again in another language (docs/PLAN-goose.md, its last part), as plain logic.

Josh said on 2026-12-22: "goose must be able to do what cloud coding models do, read assembly and rewrite in modern programming
languages based on that reverse-engineered code", and "visionclaw must always understand user intent". So: what the words ask (wish) where
they are sure, and the loose words that have the model offered the job where they are not (router.GATES); what kind of file it is, read
from its first bytes; what the tools of claw/revtools.py found, cut into small pieces a local model can read, one function at a time, the
functions that others use first; the files written into the project; what Goose is asked; how the new program is compared with the old one.
A file is only read here. No NVDA imports.
"""
import ast
import builtins
import json
import keyword
import os
import re
import struct
import zipfile

from . import debuglog

JOB = "take_apart"

# --- What the words ask ---

_LANGUAGES = {
	"python": "Python", "c#": "C#", "c sharp": "C#", "csharp": "C#", "c++": "C++", "cpp": "C++", "c": "C", "rust": "Rust", "go": "Go", "golang": "Go",
	"java": "Java", "javascript": "JavaScript", "js": "JavaScript", "typescript": "TypeScript", "html": "HTML and JavaScript", "powershell": "PowerShell",
	"ruby": "Ruby", "kotlin": "Kotlin", "swift": "Swift", "lua": "Lua"}
_LANG = "|".join(re.escape(name) for name in sorted(_LANGUAGES, key=len, reverse=True))
_ENDINGS = r"exe|dll|sys|ocx|scr|com|apk|jar|class|dex|elf|so|bin|msi|cpl|pyc|o|obj|lib|rom|img"
FILE = re.compile(rf"(?:\"([^\"]+\.(?:{_ENDINGS}))\"|([A-Za-z]:\\[^\"<>|?*\n]+?\.(?:{_ENDINGS}))|(?<![\w.])([\w][\w.+-]*\.(?:{_ENDINGS})))(?![\w])", re.IGNORECASE)
_THING = rf"(?:program|app|application|exe|executable|dll|binary|game|software|file|apk|library|driver|machine code|assembly|{_ENDINGS})"
_SURE = re.compile(
	r"\b(?:de-?\s?compil\w*|dis+-?\s?assem\w*|reverse[\s-]?engin\w*|reverse[\s-]?engen\w*)\b", re.IGNORECASE)
_TOOL = re.compile(r"\b(?:use|with|using|in|through|run)\s+(?:ghidra|gh?idra|rizin|ilspy(?:cmd)?|detect it easy)\b", re.IGNORECASE)
_HOW = re.compile(
	r"^\W*(?:how (?:do|does one|can|could|would|should|to)\b(?! .*\b(?:this|" + _ENDINGS + r")\b)|what(?:'s| is| does) (?:reverse|decompil|disassembl|it mean)|why\b|should i\b)", re.IGNORECASE)
_NOT = re.compile(r"\b(?:web ?page|website|web ?site|this page|sentence|paragraph|document|article|with nvda|accessible|source code link|error)\b", re.IGNORECASE)
_SOURCE = r"(?:source(?:\s+code)?|(?:c|java|python|c#|original|readable|modern)\s+code|code)"
_WAYS = [re.compile(pattern, re.IGNORECASE) for pattern in (
	rf"\b(?:take|tear|pull|pick|crack)\b.{{0,60}}\b(?:apart|down|open)\b.*\b{_THING}\b|\b(?:take|tear|pull|pick)\b.{{0,60}}\b{_THING}\b.{{0,20}}\b(?:apart|down)\b|\bcrack open\b.*\b{_THING}\b",
	rf"\b(?:get|give|recover|extract|find|pull|see|show|reconstruct|restore|rebuild|read|need|want)\b.{{0,40}}\b{_SOURCE}\b.{{0,30}}\b(?:of|from|behind|for|in|out of|back)\b.{{0,40}}\b{_THING}\b",
	rf"\b(?:turn|convert|translate|change|go)\b.{{0,50}}\b(?:{_THING}|machine language)\b.{{0,30}}\b(?:back\s+)?(?:in)?to\b.{{0,40}}\b(?:{_SOURCE}|{_LANG}|something i can read)(?!\w)",
	rf"\b(?:rewrite|re-write|port|remake|recreate|rebuild|redo|clone|reimplement|write|translate|convert)\b.{{0,60}}(?:\.(?:{_ENDINGS})\b|\b(?:this|the|that|an?)\s+(?:old\s+|ancient\s+)?(?:exe|executable|binary|dll)\b).{{0,60}}\b(?:in|to|into|as|from)\s+(?:(?:a|the)\s+)?(?:modern\b|binary\b|{_LANG})(?!\w)",
	rf"\bmake\b.{{0,20}}\b(?:{_LANG})\s+version\s+of\b.*\b{_THING}\b",
	rf"\b(?:rebuild|remake|redo|rewrite|recreate)\b.{{0,40}}\b(?:program|app|game|exe|executable|binary)\b.{{0,40}}\b(?:modern|new)\b.{{0,12}}\b(?:language|code)\b|\b(?:remake|rebuild)\b.{{0,20}}\bfrom the (?:exe|binary)\b",
	rf"\b(?:look|see|dig|peek)\b.{{0,16}}\b(?:inside|into)\b.*\b(?:{_ENDINGS}|executable|binary)\b|\bunder the hood of\b.*\b{_THING}\b|\bopen up\b.*\.(?:{_ENDINGS})\b.*\b(?:inside|made)\b",
	rf"\bhow\b.{{0,50}}\b{_THING}\b.{{0,20}}\bwork(?:s)?\b.{{0,20}}\b(?:inside|internally)\b|\bwhat\b.{{0,20}}\b(?:dll|exe|executable|binary)\b.{{0,20}}\b(?:does|do)\b(?:.{{0,20}}\binternally\b)?",
	rf"\b(?:what|which)\b.{{0,14}}\b(?:language|compiler|framework|tool|toolkit|engine)?\b.{{0,14}}\b(?:is|was|were|built|made)\b.{{0,30}}\b(?:program|app|exe|executable|dll|game|{_ENDINGS})\b.{{0,14}}\b(?:made|written|built|compiled|programmed|coded)?\s*(?:with|in)$|\bwhat compiler\b.*\b{_THING}\b",
	rf"\b(?:read|explain|make sense of|understand|translate)\b.{{0,20}}\b(?:assembly|machine code|machine language)\b.*\b{_THING}\b",
	rf"\b(?:lost|no|not|without|don'?t have|do not have)\b.{{0,14}}\b(?:the\s+)?(?:source|code)\b.*\b(?:exe|executable|binary|program|get it|change it)\b|\bonly have the (?:exe|binary)\b",
	rf"\bunpack\b.*\b(?:apk|exe|jar)\b.*\b(?:code|java)\b|\breverse\s+(?:the|this|that|my)\s+(?:exe|executable|binary|dll|apk|program)\b",
)]
# Words that may mean it: the model that chooses is then offered the job, however it is worded (router.GATES).
LOOSE = (
	rf"\b(?:{_ENDINGS}|executables?|binar(?:y|ies)|decompil\w*|dis+assem\w*|reverse\w*|assembly|assembler|machine code|source|opcodes?|ghidra|hex)\b"
	r"|\b(?:code|inside|internals?|rewrite|remake|recreate|rebuild|port|clone|apart|made (?:of|with|in)|written in|built (?:with|in)|work(?:s|ing)? (?:inside|internally)|under the hood)\b")
_QUESTION_ONLY = re.compile(r"\b(?:what|which)\b.*\b(?:made|written|built|compiled|programmed|coded|language|compiler|framework)\b", re.IGNORECASE)
_REWRITE = re.compile(r"\b(?:rewrite|re-write|write|port|remake|recreate|rebuild|redo|clone|reimplement|translate|convert|version of|again|over)\b", re.IGNORECASE)


def maybe(text):
	"""Whether words that plain code is not sure of may ask for a program to be taken apart, so that a model is asked: they name a
	finished program's file or its code, or a program together with its inside."""
	low = str(text or "").lower()
	if _HOW.match(low) or _NOT.search(low):
		return False
	return bool(
		re.search(r"\b(?:decompil\w*|dis+assem\w*|reverse[- ]?eng\w*|machine code|binar(?:y|ies)|executables?|ghidra)\b", low)
		or re.search(rf"\b(?:this|that|the|an?|my|old|\w+\.)\s?(?:exe|dll|apk|jar)\b|\b(?:program|app|game|software)\b", low)
		and re.search(r"\b(?:source|guts|insides?|internals?|innards|assembly|rewrit\w*|remak\w*|recreat\w*|clone|(?:its|the|get|see|read|original|hidden) code|modern language)\b", low))


def language(text):
	"""The language the words want a program written again in, or ""."""
	found = re.search(rf"\b(?:in|to|into|as|a|an)\s+(?:new\s+|modern\s+|plain\s+)?({_LANG})(?![\w#+])", str(text or ""), re.IGNORECASE)
	return _LANGUAGES[found.group(1).lower()] if found else ""


def fileIn(text):
	found = FILE.search(str(text or ""))
	return next((part for part in found.groups() if part), "").strip() if found else ""


def wish(text, chosen=False):
	"""What a request asks of a program to be taken apart: {"job", "file", "language", "rewrite", "kindOnly"}, or None. chosen: a
	model chose the job, so the words need not be sure."""
	said = " ".join(str(text or "").split())
	if not said:
		return None
	sure = bool(_SURE.search(said) or _TOOL.search(said) or any(way.search(said) for way in _WAYS))
	if not chosen and (not sure or _HOW.match(said) or (_NOT.search(said) and not _SURE.search(said) and not fileIn(said))):
		return None
	wanted = language(said)
	rewrite = bool(wanted and _REWRITE.search(said)) or bool(re.search(
		r"\b(?:rewrite|re-write|remake|recreate|clone|reimplement|redo|port)\b|\brebuild\b.*\b(?:modern|new)\b|\bwrite\b.*\bagain\b", said, re.IGNORECASE))
	return {
		"job": JOB, "file": fileIn(said), "language": wanted or ("Python" if rewrite else ""), "rewrite": rewrite,
		"kindOnly": not rewrite and bool(_QUESTION_ONLY.search(said)) and not _SURE.search(said) and not re.search(r"\bcode\b", said, re.IGNORECASE)}


# --- What kind of file it is ---

NATIVE, DOTNET, JAVA, PYTHON, TEXT, UNKNOWN = "native", "dotnet", "java", "python", "text", "unknown"
_SCRIPTS = (".py", ".ps1", ".js", ".bat", ".cmd", ".vbs", ".sh", ".lua", ".rb", ".pl", ".c", ".cpp", ".cs", ".java", ".rs", ".go", ".html")


def kindOf(path):
	"""(NATIVE, DOTNET, JAVA, PYTHON, TEXT or UNKNOWN; what it is in words), from the file's own first bytes."""
	try:
		with open(path, "rb") as f:
			head = f.read(4096)
			if head[:2] == b"MZ" and len(head) > 64:
				at = struct.unpack_from("<I", head, 60)[0]
				f.seek(at)
				pe = f.read(400)
				if pe[:4] != b"PE\0\0":
					return NATIVE, "a program for DOS or for 16-bit Windows"
				machine, optional = struct.unpack_from("<H", pe, 4)[0], struct.unpack_from("<H", pe, 24)[0]
				bits = {0x14c: "32-bit", 0x8664: "64-bit", 0xaa64: "ARM 64-bit"}.get(machine, "unusual")
				library = "library" if struct.unpack_from("<H", pe, 22)[0] & 0x2000 else "program"
				directories = 24 + (112 if optional == 0x20b else 96)
				clr = struct.unpack_from("<I", pe, directories + 14 * 8)[0] if len(pe) >= directories + 15 * 8 else 0
				if clr:
					return DOTNET, f"a .NET {library} for Windows"
				return NATIVE, f"a {bits} Windows {library} in machine code"
			if head[:4] == b"\x7fELF":
				return NATIVE, "a program for Linux in machine code"
			if head[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe") or head[:4] == b"\xca\xfe\xba\xbe" and struct.unpack_from(">I", head, 4)[0] < 40:
				return NATIVE, "a program for macOS in machine code"
			if head[:4] == b"\xca\xfe\xba\xbe" or head[:3] == b"dex":
				return JAVA, "a Java or Android class file"
		if zipfile.is_zipfile(path):
			with zipfile.ZipFile(path) as z:
				names = set(z.namelist())
			if "AndroidManifest.xml" in names:
				return JAVA, "an Android app"
			if any(name.endswith(".class") for name in names):
				return JAVA, "a Java program"
	except (OSError, struct.error, zipfile.BadZipFile):
		return UNKNOWN, "a file that could not be read"
	if path.lower().endswith(".pyc"):
		return PYTHON, "a compiled Python file"
	if path.lower().endswith(_SCRIPTS) and b"\0" not in head:
		return TEXT, "source code already"
	return UNKNOWN, "a file of a kind VisionClaw does not know"


def madeWith(output):
	"""What Detect It Easy says a file was made with, from its JSON, in words."""
	try:
		found = json.loads(output[output.index("{"):output.rindex("}") + 1])
	except ValueError:
		return ""
	said = []
	for detected in found.get("detects") or ():
		for value in detected.get("values") or ():
			if str(value.get("type")).lower() in ("compiler", "library", "language", "packer", "protector", "installer", "tool", "sfx", "framework"):
				name = " ".join(f"{value.get('name') or ''} {value.get('version') or ''}".split())
				info = str(value.get("info") or "").strip()
				said.append(name + (f" ({info})" if info else ""))
	return ", ".join(dict.fromkeys(said))


# --- The pieces ---

# What one question to a model may hold of a function: its C, its assembly and its tables, as text.
MAX_C, MAX_ASM = 6000, 3000
_STARTUP = re.compile(r"^(?:_+scrt|_*mainCRTStartup|entry$|_start$|_+security_init|_+tmain|_+libc|__do_global|__security_check_cookie$|__GSHandler|__report_\w+$|_RTC_|__chkstk$)", re.IGNORECASE)


class Function:
	__slots__ = ("name", "at", "c", "asm", "calls", "callers", "texts", "data", "library", "instructions", "strings", "note", "fixed", "memory", "start", "led")

	def __init__(self, found):
		self.name, self.at, self.library = str(found.get("name")), str(found.get("at")), bool(found.get("library"))
		self.c, self.asm = str(found.get("c") or "").replace("\r\n", "\n").strip(), str(found.get("asm") or "").strip()
		self.calls, self.callers, self.texts = list(found.get("calls") or ()), list(found.get("callers") or ()), list(found.get("texts") or ())
		self.data, self.instructions = dict(found.get("data") or {}), int(found.get("instructions") or 0)
		self.strings, self.note = dict(found.get("strings") or {}), ""
		self.fixed, self.memory = set(found.get("fixed") or ()), {}
		self.start, self.led = {}, dict(found.get("led") or {})


def readFacts(path):
	"""(the facts of the program, its functions, whether the list is whole) from what VisionClawPieces.java wrote."""
	program, functions, whole = {}, [], False
	with open(path, encoding="utf-8") as f:
		for line in f:
			try:
				found = json.loads(line)
			except ValueError:
				continue
			if found.get("kind") == "program":
				program = found
			elif found.get("kind") == "function":
				functions.append(Function(found))
			whole = whole or found.get("kind") == "end"
	return program, functions, whole


def ownOnes(functions):
	"""(the functions the program's own makers wrote, as far as plain code can tell; whether that is a guess). A linker puts the
	program's own code first and the compiler's libraries after it: what stands before the first function known to be a library's or
	the start-up code's is the program's own, and so is what the user's main function reaches there."""
	known = [f for f in functions if not f.library and not _STARTUP.match(f.name)]
	ends = [int(f.at, 16) for f in functions if (f.library or _STARTUP.match(f.name)) and re.fullmatch(r"[0-9a-fA-F]+", f.at)]
	named = [f for f in known if not re.match(r"^(?:FUN_|thunk_)", f.name)]
	if not ends:
		return known, True
	own = [f for f in known if re.fullmatch(r"[0-9a-fA-F]+", f.at) and int(f.at, 16) < min(ends)]
	# The start-up code's own small helpers stand between the two, without a name in the tool's list: after everything the main
	# function reaches, and using nothing but what comes after the program's own code.
	byName = {f.name: f for f in own}
	reached, look = set(), [f.name for f in own if any(_STARTUP.match(name) for name in f.callers)]
	while look:
		name = look.pop()
		if name in byName and name not in reached:
			reached.add(name)
			look.extend(byName[name].calls)
	if reached:
		last, later = max(int(byName[name].at, 16) for name in reached), {f.name for f in functions} - set(byName)
		own = [f for f in own if int(f.at, 16) <= last or not (set(f.calls) <= later or any(_STARTUP.match(name) for name in f.calls)) or not f.calls or f.texts]
	# The compiler's own handler of an exception, by its form: nobody calls it, it is given four things and gives back 1; what only it uses goes with it.
	handlers = {f.name for f in own if not f.callers and re.search(r"\bundefined8 param_3,longlong param_4\)\s*\{[^{}]*return 1;\s*\}\s*$", f.c)}
	if handlers:
		own = [f for f in own if f.name not in handlers and not (f.callers and set(f.callers) <= handlers)]
	return (own, False) if own else (named or known, True)


def order(functions):
	"""The functions so that each comes after those it uses, as far as they do not use each other in a circle."""
	byName, done, out = {f.name: f for f in functions}, set(), []

	def put(f, above):
		if f.name in done or f.name in above:
			return
		for name in f.calls:
			if name in byName:
				put(byName[name], above | {f.name})
		if f.name not in done:
			done.add(f.name)
			out.append(f)
	for f in sorted(functions, key=lambda f: (len(f.calls), f.at)):
		put(f, frozenset())
	return out


# --- What plain code knows of the pieces, written into them, so that a model has less to work out ---
#
# Measured on 2026-12-22 with Qwen3 14B: given the pieces as Ghidra writes them, it did not see that the program takes its words from
# the command line (param_2 + 8), nor that &DAT_140017350 is the text "%d ", because Ghidra makes no text of fewer than five letters.

_STARTS_MAIN = re.compile(r"^(?:_+scrt_common_main\w*|invoke_main|_+tmainCRTStartup|_*mainCRTStartup|_+libc_start_\w+|_start|entry)$", re.IGNORECASE)
_COOKIE = re.compile(r"^/\* WARNING: [^\n]*\*/\n+|^\s*\w+ = \w+ \^ \(\w+\)\w+;\n|^\s*__security_check_cookie\(.*\);\n", re.MULTILINE)
_CONVERSION = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?(?:ll?|h|z|I64)?[diouxXeEfgGcsp]")
# What a program with windows of its own calls, in C as Ghidra writes it and in C# as ILSpy does.
SHOWS_WINDOWS = re.compile(r"\b(?:CreateWindowEx[AW]?|CreateDialog\w*|DialogBox\w*|InitializeComponent|System\.Windows|Application\s*\.\s*Run)\b")
READS_TYPED = re.compile(r"\b(?:getchar|fgetc|getc|gets|fgets|scanf|fscanf|fread|getline|read_typed\w*|Console\.(?:Read\w*|In))\b")


def shortText(held):
	"""The text that some bytes begin with, where they are one: letters and signs up to a zero byte. None where they are not."""
	raw = bytes.fromhex(held)
	end = raw.find(b"\0")
	if end < 1 or not all(32 <= one < 127 or one in b"\n\r\t" for one in raw[:end]):
		return None
	return raw[:end].decode("ascii")


def _reach(name, byName, deep=2):
	"""The names a tool knows among what a function uses, through functions without a name."""
	found, look = set(), [(name, deep)]
	while look:
		at, left = look.pop()
		for one in byName[at].calls if at in byName else ():
			if not one.startswith(("FUN_", "thunk_")):
				found.add(one)
			elif left:
				look.append((one, left - 1))
	return found


def _arguments(c, name):
	"""What a function is called with everywhere in some C: a list of lists of arguments, written out."""
	found = []
	for match in re.finditer(rf"\b{re.escape(name)}\(", c):
		depth, at, parts, quoted = 1, match.end(), [""], ""
		while at < len(c) and depth:
			letter = c[at]
			if quoted:
				if letter == "\\":
					parts[-1] += letter + c[at + 1:at + 2]
					at += 2
					continue
				quoted = "" if letter == quoted else quoted
			elif letter in "\"'":
				quoted = letter
			elif letter in "([":
				depth += 1
			elif letter in ")]":
				depth -= 1
			if depth == 0:
				break
			if letter == "," and depth == 1 and not quoted:
				parts.append("")
			else:
				parts[-1] += letter
			at += 1
		found.append([part.strip() for part in parts])
	return found


def _letter(number):
	return f"'{chr(number)}'" if 33 <= number < 127 and chr(number) not in "'\\\\" else f"0x{number:x}"


def plainer(c):
	"""What a compiler makes of simple things, written as the simple thing again. Each of these is the same for every value, and nothing else is changed:
	a range of letters asked by one comparison of bytes, a set of letters kept as the bits of a number, and a division by a fixed number."""
	def inside(match, turned=False):
		low = 256 - int(match.group("add"), 16)
		high = low + int(match.group("most"), 16) - (0 if turned else 1)
		if not 0 < low <= high < 256:
			return match.group(0)
		name = match.group("name")
		return f"({name} < {_letter(low)} || {_letter(high)} < {name})" if turned else f"({_letter(low)} <= {name} && {name} <= {_letter(high)})"
	c = re.sub(r"\(int\)\((?:\(int\))?(\w+) (==|!=) 0\)", r"(\1 \2 0)", c)
	c = re.sub(r"\(int\)(uVar\d+|iVar\d+) (==|!=) 0\b", r"\1 \2 0", c)
	c = re.sub(r"\(byte\)\((?P<name>\w+) \+ 0x(?P<add>[0-9a-f]{2})\) < 0x(?P<most>[0-9a-f]{1,2})\b", inside, c)
	c = re.sub(r"\b0x(?P<most>[0-9a-f]{1,2}) < \(byte\)\((?P<name>\w+) \+ 0x(?P<add>[0-9a-f]{2})\)", lambda match: inside(match, True), c)

	def oneOf(match):
		base, limit, mask = int(match.group("base"), 16), int(match.group("limit"), 16), int(match.group("mask"), 16)
		if limit > (64 if match.group("wide") == "0x3f" else 32):
			return match.group(0)
		return "(" + " || ".join(f"{match.group('name')} == {_letter(base + bit)}" for bit in range(limit) if mask >> bit & 1) + ")"
	c = re.sub(
		r"\((?P<name>\w+) - 0x(?P<base>[0-9a-f]{2})U? < 0x(?P<limit>[0-9a-f]{1,2})\) &&\s+\(\(0x(?P<mask>[0-9a-f]+)U?L* >> \((?:\(\w+\))*\(?(?P=name) - 0x(?P=base)U?\)? & (?P<wide>0x[13]f)\) & 1\) != 0\)", oneOf, c)
	# x / n is made with a multiplication, and two terms that take each other away put right what is below zero.
	c = re.sub(
		r"\(\((?P<cast>(?:\(\w+\))?)(?P<whole>\(?(?P<name>\w+) / (?P<by>\w+)\)?) \+\s+(?P=cast)\((?P=name) >> 0x1f\)\) -\s+(?:\(\w+\))?\(\(longlong\)(?P=name) \* 0x[0-9a-f]+ >> 0x3f\)\)",
		lambda match: f"{match.group('cast')}({match.group('name')} / {match.group('by')})", c)
	c = re.sub(
		r"(?P<cast>(?:\(\w+\))?)(?P<name>\b\w+) \+\s+(?P=cast)\((?P=name) / (?P<by>\w+)\) \* -(?P=by)\b", lambda match: f"{match.group('cast')}({match.group('name')} % {match.group('by')})", c)	# x % 4 of a whole number that may be below zero.
	def power(match):
		rest, high = int(match.group("rest"), 16), int(match.group("high"), 16)
		return f"{match.group('name')} = {match.group('of')} % {rest + 1};" if rest + high == 0xFFFFFFFF and rest & (rest + 1) == 0 else match.group(0)
	c = re.sub(
		r"(?P<name>\w+) = (?P<of>\w+) & 0x8(?P<rest>[0-9a-f]{7});\s+if \((?:\(int\))?(?P=name) < 0\) \{\s+(?P=name) = \((?P=name) - 1 \| 0x(?P<high>[0-9a-f]{8})\) \+ 1;\s+\}", power, c)
	if not re.match(r"\s*(?:uint|ulonglong|byte|ushort)\b", c):
		c = re.sub(r"\breturn 0xffffffff;", "return -1;", c)
	# Numbers as people write them: Qwen3 14B read 0x10 as ten and made an array of ten places (2026-12-22). Not in a text, and not what may be an address.
	return re.sub(r"""("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|\b0x([0-9a-f]{1,6})\b""", lambda match: match.group(1) or str(int(match.group(2), 16)), c)



def readable(own, functions, size=8):
	"""The program's own functions with what plain code knows written into their C: texts in place of their addresses, the main function
	and its words from the command line, and library functions named by how they are called. The printing helpers the compiler
	put among them are left out. size: how many bytes an address has (4 in a 32-bit program). Nothing is said that the pieces do not show; a name that is only likely has a note."""
	byName = {f.name: f for f in functions}
	texts, names, notes = {}, {}, {}
	for f in own:
		for at, text in f.strings.items():
			texts[int(at, 16)] = text
		for at, held in f.data.items():
			text = shortText(held)
			if text is not None and re.search(rf"&DAT_0*{int(at, 16):x}\b|\b0x{int(at, 16):x}\b", f.c):
				texts.setdefault(int(at, 16), text)

	arrays = {int(at, 16) for f in own for at in re.findall(r"\(&DAT_([0-9a-f]+)\)\[", f.c)}
	# A table read by its place: its own address, and how many bytes one of it has.
	tables = {int(at, 16): int(wide, 0) for f in own for at, wide in re.findall(r"\*\)\(&DAT_([0-9a-f]+) \+ \(longlong\)\w+ \* (\w+)\)", f.c)}
	arrays |= set(tables)

	def oneOfTable(match):
		at = int(match.group(1), 16)
		base = max((one for one in tables if one < at <= one + 124), default=None)
		return match.group(0) if base is None or (at - base) % tables[base] else f"(&DAT_{base:x})[{(at - base) // tables[base]}]"

	def nearArray(match):
		"""A place in an array reached from another address, as x[i - 1] often is, written as a place in the array."""
		size, add = int(match.group("size"), 0), int(match.group("add") or "0", 0)
		at = int(match.group("at"), 16) + add
		base = min(arrays, key=lambda one: abs(one - at), default=None)
		if base is None or size not in (1, 2, 4, 8) or (at - base) % size or abs(at - base) > 16 * size:
			return match.group(0)
		over = (at - base) // size
		place = match.group("index") + (f" {'-' if over < 0 else '+'} {abs(over)}" if over else "")
		return f"({match.group('kind')})(&DAT_{base:x})[{place}]"

	def withTexts(c):
		c = re.sub(r"(?<![&\w])_?(?:UNK|DAT)_([0-9a-f]{5,16})\b", oneOfTable, c)
		c = re.sub(r"\*\((?P<kind>\w+) \*\)\((?:&DAT|s_\w*?)_(?P<at>[0-9a-f]{5,16}) \+ \(longlong\)(?P<index>\w+) \* (?P<size>\w+)(?: \+ (?P<add>-?\w+))?\)", nearArray, c)
		def put(match):
			at = int(match.group("at"), 16)
			return json.dumps(texts[at], ensure_ascii=False) if at in texts else match.group(0)
		c = re.sub(r"&DAT_(?P<at>[0-9a-f]+)\b", put, c)
		c = re.sub(r"&?\bs_\w*?_(?P<at>[0-9a-f]{8,16})\b", put, c)
		return re.sub(r"\b0x(?P<at>[0-9a-f]{5,16})\b", put, c)

	main = next((f for f in own if f.instructions > 3 and any(_STARTS_MAIN.match(name) for name in f.callers)), None)
	helpers = {f.name for f in own if f is not main and f.instructions <= 3 and not f.calls and re.search(r"return &DAT_\w+;", f.c)}
	inOwn = {f.name for f in own}
	for f in own:
		if f is main or f.texts or not set(f.calls) & helpers or set(f.calls) & inOwn - helpers:
			continue
		stream = re.search(r"= \w+\(([012])\);", f.c)
		names[f.name] = {"1": "printf", "2": "print_to_the_error_output"}.get(stream.group(1) if stream else "", "format_text")
		helpers.add(f.name)
	kept = [f for f in own if f.name not in helpers]
	c = {f.name: plainer(withTexts(_COOKIE.sub("", f.c))) for f in kept}
	for f in kept:
		for name in f.calls:
			if name in names or name in inOwn or not name.startswith("FUN_"):
				continue
			given = [arguments for one in kept for arguments in _arguments(c[one.name], name)]
			first = [arguments[0] for arguments in given if arguments]
			reached = _reach(name, byName)
			steps = byName[name].instructions if name in byName else 0
			if any("strtod" in one for one in reached) and steps <= 5:
				names[name] = "strtod"
			elif any(one.startswith("common_strtol") for one in reached) and steps <= 8:
				names[name] = "strtol"
			elif reached & {"_fgetc_nolock"} and all(arguments == [""] for arguments in given):
				names[name] = "getchar"
			elif first and all(one.startswith("\"") and _CONVERSION.search(one) for one in first):
				names[name] = "printf"
			elif any(one.startswith("\"") for one in first) and all(len(arguments) == 1 for arguments in given) and any("fileno" in one or "guard_dispatch" in one for one in reached):
				names[name] = "puts"
			else:
				tell = sorted(one for one in reached if re.search(r"strto|locale|Locale|file|toupper|tolower|LCMap|time|rand|alloc|qsort|str|mem", one))[:3]
				notes[name] = "a function of the C library that has no name here" + (f" and uses {', '.join(tell)}" if tell else "")
	if main is not None:
		names[main.name] = "main"
	for f in kept:
		text = c[f.name]
		if f is main:
			def word(match):
				number, over = divmod(int(match.group(1), 0), size)
				return f"argv[{number}]" if not over else match.group(0)
			head, brace, body = text.partition("\n{")
			body = re.sub(r"\*\(\w+ \*{1,2}\)\(param_2 \+ (0x[0-9a-f]+|\d+)\)", word, body)
			text = head + brace + re.sub(r"\*param_2\b", "argv[0]", body)
			text = re.sub(r"\bparam_2\b", "argv", re.sub(r"\bparam_1\b", "argc", text))
			# What only happened to stand in the registers for a third and a fourth value, which main does not have.
			text = re.sub(r",\s*(?:\(\w+\)|\w+ \**)?param_[34]\b", "", text)
			if re.search(r"\barg[cv]\b", text.split("\n{", 1)[-1]):
				f.note = (
					"This is where the program starts. argv holds the words of the command line: argv[0] is the program's own name, argv[1] the first word typed "
					"after it. argc counts them, the program's name too, so argc == 2 means one word.")
			else:
				f.note = "This is where the program starts. It uses no words of the command line."
		text = re.sub(r"(?m)^\s+(uStack_\w+) = 0x[0-9a-f]{8,};\n", lambda match: "" if len(re.findall(rf"\b{match.group(1)}\b", text)) == len(re.findall(rf"\b{match.group(1)} = 0x[0-9a-f]{{8,}};", text)) + 1 else match.group(0), text)
		f.c = re.sub(r"\b(?:FUN|thunk_FUN)_[0-9a-f]+\b", lambda match: names.get(match.group(0), match.group(0)), text)
		more = sorted({int(number, 16) for number in re.findall(r"\bMOV EAX,0x([0-9a-f]{1,4})\b", f.asm)} - {0, 1})
		if re.match(r"\s*bool\b", f.c) and more:
			# Ghidra calls a result bool where it is compared with 0 only, and then writes true for every other number.
			f.note += f" The C says it gives back true or false, but its assembly also gives back {' and '.join(str(one) for one in more)}; which one is where the assembly says so, in its order."
		uses = [names.get(name, name) for name in f.calls if name not in ("__security_check_cookie", "__report_rangecheckfailure")]
		f.calls = [name for name in dict.fromkeys(uses)]
		f.note += "".join(f" {name} is {notes[name]}." for name in f.calls if name in notes)
		f.note = f.note.strip()
		f.callers = [names.get(name, name) for name in f.callers]
		f.texts = list(dict.fromkeys(list(f.texts) + [texts[int(at, 16)] for at in f.data if int(at, 16) in texts]))
		f.data = {at: held for at, held in f.data.items() if int(at, 16) not in texts and re.search(rf"_0*{int(at, 16):x}\b|\b0x{int(at, 16):x}\b", f.c)}
	for f in kept:
		f.name = names.get(f.name, f.name)
	_nameTables(kept)
	_nameMemory(kept, texts)
	return kept


def _nameTables(kept):
	"""A table of texts, as C keeps names of months in one, said as what it is: texts_1[number], or the text itself where one place of it is meant."""
	led = {int(at, 16): texts for f in kept for at, texts in f.led.items()}
	names = {}
	for f in kept:
		for at in re.findall(r"\(&PTR_\w*?_?([0-9a-f]{6,})\)\[|&PTR_\w*?_?([0-9a-f]{6,})\b", f.c):
			number = int(at[0] or at[1], 16)
			if number in led and number not in names:
				names[number] = f"texts_{len(names) + 1}"

	for f in kept:
		here = {}

		def table(match):
			number = int(match.group(1), 16)
			if number not in names:
				return match.group(0)
			here[names[number]] = led[number]
			return names[number] + "["

		def one(match):
			number = int(match.group(1), 16)
			return json.dumps(led[number][0]) if number in led else match.group(0)
		f.c = re.sub(r"(?:\(\w+ \*\))?\(&PTR_\w*?_?([0-9a-f]{6,})\)\[", table, f.c)
		f.c = re.sub(r"(?<!&)\bPTR_\w*?_?([0-9a-f]{6,})\b", one, f.c)
		f.start = {name: json.dumps(texts) for name, texts in here.items()}
		f.memory = {name: "a list of texts: " + ", ".join(json.dumps(text) for text in texts[:40]) for name, texts in here.items()}


_WIDE = {"double": 8, "longlong": 8, "ulonglong": 8, "undefined8": 8, "int": 4, "uint": 4, "undefined4": 4, "float": 4, "short": 2, "ushort": 2, "byte": 1, "char": 1, "undefined1": 1}


def _nameMemory(kept, texts):
	"""The memory all functions share, by names in place of addresses: list_1 where the program takes one of several from it, number_1 where it is one
	thing; what it holds when the program starts is f.memory, by name. A fixed number with a point is written into the code. Ghidra writes the
	first place of a list as if it were a thing of its own, and that is what Qwen3 14B stumbled over (2026-12-22)."""
	held, fixed, code = {}, set(), "\n".join(f.c for f in kept)
	for f in kept:
		held.update({int(at, 16): bytes.fromhex(what) for at, what in f.data.items()})
		fixed |= {int(at, 16) for at in f.fixed}
	known = sorted(set(held) | set(texts))
	lists, numbers, names, said, inline, start = 0, 0, {}, {}, {}, {}
	for at in sorted(held):
		address, raw = f"0*{at:x}", held[at]
		kinds = re.findall(rf"\((\w+)\)\(&_?DAT_{address}\)\[", code)
		if re.search(rf"\(&_?DAT_{address}\)\[|&_?DAT_{address}\b", code):
			lists += 1
			names[at] = name = f"list_{lists}"
			wide = next((_WIDE[kind] for kind in kinds if kind in _WIDE), 0)
			after = next((one for one in known if one > at), None)
			places = (after - at) // wide if wide and after is not None and 0 < after - at <= 4096 and (after - at) % wide == 0 else 0
			kind = next((kind for kind in kinds if kind in _WIDE and not kind.startswith("undefined")), "")
			start[name] = _asList(raw, wide, kind, places)
			said[name] = "a list" + (f" of {places} places" if places else "") + (f" of {kind}" if kind else "") + ", " + (
				"all 0 when the program starts" if not any(raw) else "which holds " + (
					"when the program starts " if fixed and at not in fixed else "") + _numbers(raw[:places * wide].hex() if places and wide == 4 else raw.hex()))
		else:
			value = struct.unpack("<d", raw[:8])[0] if len(raw) >= 8 else 0.0
			if at in fixed and 1e-6 < abs(value) < 1e12 and re.search(rf"[-+*/] _?DAT_{address}\b|\b_?DAT_{address} [-+*/]|= _?DAT_{address};", code):
				inline[at] = repr(value)
				continue
			numbers += 1
			names[at] = name = f"number_{numbers}"
			start[name] = json.dumps(shortText(raw.hex())) if len(shortText(raw.hex()) or "") > 2 else (
				repr(value) if 1e-6 < abs(value) < 1e12 else str(struct.unpack("<i", raw[:4].ljust(4, b"\0"))[0]))
			said[name] = "one number, 0 when the program starts" if not any(raw) else "holds " + _numbers((raw if shortText(raw.hex()) else raw[:8]).hex(), False)

	def put(match):
		at = int(match.group("at"), 16)
		if at in inline:
			return inline[at]
		if at not in names:
			return match.group(0)
		name = names[at]
		if match.group("index"):
			return name + "["
		return name if match.group("address") or name.startswith("number") else name + "[0]"
	for f in kept:
		text = re.sub(r"(?:\(\w+\))?\(&_?(?:DAT|UNK)_(?P<at>[0-9a-f]+)\)(?P<index>\[)(?P<address>)|(?P<address2>&?)\b_?(?:DAT|UNK)_(?P<at2>[0-9a-f]+)\b", lambda match: put(_Place(match)), f.c)
		f.c = text
		known = {name: what for name, what in said.items() if re.search(rf"\b{name}\b", text)}
		f.start.update({name: start[name] for name in known})
		f.memory.update(known)


def _asList(raw, wide, kind, places):
	"""What a list holds when the program starts, as Python writes it."""
	wide = wide or 4
	if not any(raw):
		return f"[{'0.0' if kind in ('double', 'float') else '0'}] * {places or 256}"
	form = {"double": "d", "float": "f"}.get(kind) or {8: "q", 4: "i", 2: "h", 1: "B"}[wide]
	count = min(places or len(raw) // wide, len(raw) // wide)
	return repr(list(struct.unpack(f"<{count}{form}", raw[:count * wide])))


class _Place:
	"""The two ways a place is written, read alike."""

	def __init__(self, match):
		self._match = match
		self._found = {"at": match.group("at") or match.group("at2"), "index": match.group("index"), "address": match.group("address2")}

	def group(self, name):
		return self._match.group(0) if name == 0 else self._found[name]


def _numbers(held, table=True):
	"""What the bytes of a table are as numbers, for a model that cannot count bytes. table: the code takes more than one thing from there;
	where it does not, a floating point number is all that is said."""
	raw = bytes.fromhex(held)
	said = []
	if not any(raw):
		return "zeros when the program starts"
	text = shortText(held)
	if text and len(text) > 2:
		said.append(f"the text {json.dumps(text)}")
	if len(raw) >= 8:
		double = struct.unpack("<d", raw[:8])[0]
		if 1e-6 < abs(double) < 1e12:
			said.append(f"the first 8 bytes as a floating point number: {double!r}")
	if len(raw) >= 4:
		single = struct.unpack("<f", raw[:4])[0]
		if 1e-4 < abs(single) < 1e9:
			said.append(f"the first 4 bytes as a floating point number: {single:.7g}")
	if len(raw) >= 4 and (table or not said):
		said.append("as 32-bit whole numbers: " + ", ".join(str(n) for n in struct.unpack(f"<{len(raw) // 4}i", raw[:len(raw) // 4 * 4])[:24]) + (", and what stands after it" if len(raw) > 96 else ""))
	return "; ".join(said) or held


def _short(text, most, what):
	return text if len(text) <= most else text[:text.rfind("\n", 0, most)] + f"\n... {what} goes on; the rest is left out here."


def assemblyText(f, number):
	"""A function's assembly, in a file of its own: it is read only where the C is unclear, so that a small model reads less."""
	return f"Function {number}: {f.name}, at {f.at}. Assembly, {f.instructions} instructions:\n{_short(f.asm, MAX_ASM, 'the assembly')}\n"


def pieceText(f, number):
	"""One function as a file of the project."""
	return (
		f"Function {number}: {f.name}, at {f.at}\n"
		f"Uses: {', '.join(f.calls) or 'no other function'}\nUsed by: {', '.join(f.callers) or 'nothing that was found'}\n"
		+ (f"Texts in it: {'; '.join(json.dumps(text, ensure_ascii=False) for text in f.texts[:20])}\n" if f.texts else "")
		+ "".join(f"{name}, memory all functions share: {what}\n" for name, what in list(f.memory.items())[:12])
		+ (f"{f.note}\n" if f.note else "")
		+ f"\nDecompiled C:\n{_short(f.c, MAX_C, 'the function') or f'The tool could not turn this one into C; read assembly/{number:03d}.txt.'}\n")


def codeOf(functions):
	"""Every function of the program's own as one text, each after those it uses, with what plain code knows of it; the memory they share first."""
	shared = {}
	for f in functions:
		shared.update(f.memory)
	return (("/* Memory that all functions share:\n" + "\n".join(f"{name}: {what}" for name, what in shared.items()) + " */\n\n") if shared else "") + "\n\n".join(
		(f"/* {f.note} */\n" if f.note else "")
		+ (f.c or f"/* {f.name}: the tool could not turn this one into C. Its assembly:\n{_short(f.asm, MAX_ASM, 'the assembly')} */")
		+ (f"\n/* The assembly of {f.name}:\n{_short(f.asm, MAX_ASM, 'the assembly')} */" if "its assembly also gives back" in f.note else "")
		for f in functions)


def overview(name, kind, made, functions, others, guessed):
	"""OVERVIEW.md: what was taken apart, and every function of the program's own in the order to work in."""
	return (
		f"# {name}, taken apart\n\nVisionClaw made this folder with tools on this computer. The program was read, not run.\n\n"
		f"- What it is: {kind}.\n" + (f"- Made with: {made}.\n" if made else "")
		+ f"- Functions of its own: {len(functions)}" + (", as far as could be told" if guessed else "") + f". Of its libraries: {others}.\n- The assembly of function 1 is in assembly/001.txt, and so on.\n\n"
		"## The functions, each after those it uses\n\n"
		+ "\n".join(
			f"{number}. {f.name}, {f.instructions} instructions, in functions/{number:03d}.txt" + (f". Texts: {'; '.join(json.dumps(text, ensure_ascii=False) for text in f.texts[:4])}" if f.texts else "")
			for number, f in enumerate(functions, 1)) + "\n")


def folderName(path):
	return re.sub(r"[^\w.-]+", "-", os.path.basename(path)).strip("-.") + "-taken-apart"


# --- The program written again, a round at a time, each held against the old one by plain code ---
#
# Measured on 2026-12-22: Qwen3 14B, given a tool to compare with, never used it, said that all was well, and had 0 of 7 right. So plain
# code compares: the old program is run first with several inputs, Goose is told what it did, and after every round the new program
# is run with the same inputs and Goose is told what differs.

ROUNDS, MAX_TRIES, SHOWN_TRIES, SHOWN_DIFFERENT, PROPOSALS = 16, 24, 10, 3, 3
# After how many rounds that made nothing better the rewriting ends.
MOST_IDLE, MOST_PARTS = 4, 6
# What C does otherwise than Python, each said only where the old program's code has it. Facts, no examples: what a small model gets wrong
# when it writes C again as Python (measured on 2026-12-22 on the programs of tests/apart).
PYTHON_NOTES = (
	(r"\bmain\(", "The number main gives back is the number the program ends with: hand it to sys.exit."),
	(r"\bgetchar\(", "getchar() gives the next letter that is typed, the line end too, and -1 when nothing more comes. sys.stdin.read(1) does that in Python and gives an empty text at the end; input() does not."),
	(r"\bputs\(", "puts writes the text and a line end, as print does."),
	(r"\bprintf\(", "printf writes no line end of its own: where its text has none, print needs end=\"\"."),
	(r"no name here|\b(?:atoi|atol|strtol|_wtoi)\(", "A function of the C library that is given a text and gives back a whole number takes the digits the text begins with and never fails, where int() of Python does: use c_int(text).",
		"def c_int(text):\n\tfound = re.match(r\"\\s*([-+]?[0-9]+)\", text)\n\treturn max(-2147483648, min(2147483647, int(found.group(1)))) if found else 0"),
	(r"(?s)\A(?=.*\bdouble\b)(?=.*(?:no name here|\b(?:atof|strtod)\())", "A function of the C library that is given a text and gives back a double, as strtod and atof do, reads the number the text begins with: c_float(text) gives that number and what follows it in the text. A text that begins with no number gives 0.0 and all of the text.",
		"def c_float(text):\n\tfound = re.match(r\"\\s*[-+]?(?:[0-9]+\\.?[0-9]*|\\.[0-9]+)(?:[eE][-+]?[0-9]+)?\", text)\n\treturn (float(found.group()), text[found.end():]) if found else (0.0, text)"),
	(r"(?<!\")%[^\"\n]*;|[^/*]/[^/*]", "C cuts a division of whole numbers towards zero, and the rest has the sign of the first number; // and % of Python round down. Where a number can be below zero use c_div(a, b) and c_rest(a, b).",
		"def c_div(a, b):\n\treturn abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)\n\n\ndef c_rest(a, b):\n\treturn a - b * c_div(a, b)"),
	(r"\b(?:int|uint)\b[^;\n]*;(?s:.*)\w \* ", "int and uint have 32 bits: a result that grows larger wraps around, and Python's does not. (byte) and (char) keep the lowest 8 bits. Where a number can grow that large, use c_uint32(n) or c_int32(n) after each step.",
		"def c_uint32(n):\n\treturn n & 0xFFFFFFFF\n\n\ndef c_int32(n):\n\treturn (n & 0xFFFFFFFF) - (0x100000000 if n & 0x80000000 else 0)"),
	(r"\bCONCAT\d\d\(", "CONCAT71(a, b) and its like put the bytes of a above those of b; where only the lowest part is looked at, that is b."),
	(r"\b(?:float|double)\b", "A float of C has only 7 digits; double is as Python's."),
)


# Functions of the C library as Python has them, under their C names, so that a function of the old program can be written line by line. A letter is
# a number here, as in C. Each is put into a program only where the old one uses it.
C_LIBRARY = {
	"Place": (
		"class Place:\n\t\"\"\"Memory for letters, as C has it: p[0] = 65 writes one, p + 1 is the place after it, and str(p) is the text up to its end.\"\"\"\n\n"
		"\tdef __init__(self, size=0, memory=None, at=0):\n\t\tself.memory, self.at = [0] * size if memory is None else memory, at\n\n"
		"\tdef __add__(self, number):\n\t\treturn Place(0, self.memory, self.at + number)\n\n"
		"\tdef __getitem__(self, number):\n\t\treturn self.memory[self.at + number]\n\n"
		"\tdef __setitem__(self, number, letter):\n\t\tself.memory[self.at + number] = letter & 255\n\n"
		"\tdef __str__(self):\n\t\tend = self.at\n\t\twhile end < len(self.memory) and self.memory[end]:\n\t\t\tend += 1\n\t\treturn \"\".join(map(chr, self.memory[self.at:end]))"),
	"strcpy": "def strcpy(place, text):\n\tfor number, letter in enumerate(str(text) + \"\\0\"):\n\t\tplace[number] = ord(letter)\n\treturn place",
	"strcat": "def strcat(place, text):\n\tend = len(str(place))\n\tfor number, letter in enumerate(str(text) + \"\\0\"):\n\t\tplace[end + number] = ord(letter)\n\treturn place",
	"memset": "def memset(place, value, count):\n\tfor number in range(count):\n\t\tplace[number] = value\n\treturn place",
	"letter": "def letter(text):\n\t\"\"\"The number of the first letter of a text, or 0 where the text ends, as C has it.\"\"\"\n\ttext = str(text)\n\treturn ord(text[0]) if text else 0",
	"printf": (
		"def printf(form, *values):\n\tvalues = list(values)\n\n"
		"\tdef one(match):\n\t\tkind = match.group(3)\n\t\tif kind == \"%\":\n\t\t\treturn \"%\"\n\t\tvalue = values.pop(0)\n"
		"\t\tif match.group(2) in (\"\", \"l\", \"h\", \"hh\") and kind in \"diuxX\":\n\t\t\t# C looks at 32 bits here, with a sign for %d and without one for %u.\n"
		"\t\t\tvalue = int(value) & 0xFFFFFFFF\n\t\t\tif kind in \"di\" and value & 0x80000000:\n\t\t\t\tvalue -= 0x100000000\n"
		"\t\telif kind == \"c\" and isinstance(value, int):\n\t\t\tvalue = chr(value & 255)\n\t\treturn (\"%\" + match.group(1) + kind) % (value,)\n"
		"\tsys.stdout.write(re.sub(r\"%([-+ #0]*[0-9]*(?:\\.[0-9]+)?)(hh|h|ll|l|I64|z|t|)([a-zA-Z%])\", one, form))"),
	"puts": "def puts(text):\n\tsys.stdout.write(str(text) + \"\\n\")",
	"getchar": "def getchar():\n\tletter = sys.stdin.read(1)\n\treturn ord(letter) if letter else -1",
	"_fputchar": "def _fputchar(letter):\n\tsys.stdout.write(chr(letter & 255))",
	"putchar": "def putchar(letter):\n\tsys.stdout.write(chr(letter & 255))",
	"strlen": "def strlen(text):\n\treturn len(str(text))",
	"strcmp": "def strcmp(one, other):\n\tone, other = str(one), str(other)\n\treturn (one > other) - (one < other)",
	"atoi": "def atoi(text):\n\tfound = re.match(r\"\\s*([-+]?[0-9]+)\", str(text))\n\treturn max(-2147483648, min(2147483647, int(found.group(1)))) if found else 0",
	"atof": "def atof(text):\n\tfound = re.match(r\"\\s*[-+]?(?:[0-9]+\\.?[0-9]*|\\.[0-9]+)(?:[eE][-+]?[0-9]+)?\", str(text))\n\treturn float(found.group()) if found else 0.0",
	"strchr": "def strchr(text, letter):\n\t\"\"\"The rest of the text from the letter on, or 0.\"\"\"\n\tat = text.find(chr(letter) if isinstance(letter, int) else letter)\n\treturn text[at:] if at >= 0 else 0",
	"strstr": "def strstr(text, part):\n\tat = text.find(part)\n\treturn text[at:] if at >= 0 else 0",
	"strncmp": "def strncmp(one, other, count):\n\tone, other = str(one), str(other)\n\treturn (one[:count] > other[:count]) - (one[:count] < other[:count])",
	"sqrt": "def sqrt(number):\n\treturn number ** 0.5",
	"pow": "def pow(number, times):\n\treturn float(number) ** times",
	"fabs": "def fabs(number):\n\treturn abs(number)",
	"floor": "def floor(number):\n\treturn float(number // 1)",
	"ceil": "def ceil(number):\n\treturn float(-(-number // 1))",
	"exit": "def exit(number):\n\tsys.exit(number)",
	"isalpha": "def isalpha(letter):\n\treturn 65 <= letter <= 90 or 97 <= letter <= 122",
	"isdigit": "def isdigit(letter):\n\treturn 48 <= letter <= 57",
	"isspace": "def isspace(letter):\n\treturn letter == 32 or 9 <= letter <= 13",
	"tolower": "def tolower(letter):\n\treturn letter + 32 if 65 <= letter <= 90 else letter",
	"toupper": "def toupper(letter):\n\treturn letter - 32 if 97 <= letter <= 122 else letter",
}
# How many values the functions of the C library are given: Ghidra writes more where it does not know one, from what stood in the registers.
_TAKES = {"atoi": 1, "atof": 1, "puts": 1, "strlen": 1, "getchar": 0, "putchar": 1, "sqrt": 1, "fabs": 1, "floor": 1, "ceil": 1, "exit": 1, "strchr": 2, "strrchr": 2, "strstr": 2, "strcmp": 2,
	"strcpy": 2, "strcat": 2, "pow": 2, "strncmp": 3, "memset": 3, "memcpy": 3, "rand": 0, "srand": 1, "time": 1, "malloc": 1, "free": 1, "toupper": 1, "tolower": 1, "isalpha": 1,
	"isdigit": 1, "isspace": 1, "fopen": 2, "fclose": 1, "fgets": 3, "fputs": 2, "strtod": 2}
NONE_OF_THESE = "none of these"
LIBRARY_SYSTEM = (
	"You tell which function of the C library an unnamed function is, from the lines of a program that use it. The lines may hand over more values than the function takes: "
	"those at the end are left over from the machine and count for nothing. argv[1] is a text, a word that was typed.")
# What each does, in a few words, for those a program made by a compiler leaves without a name most often.
_DOES = {
	"atoi": "makes a whole number of a text", "atof": "makes a number with a point of a text", "strchr": "looks for one letter in a text and gives the place, or 0",
	"strstr": "looks for a text in a text and gives the place, or 0", "memcpy": "copies a number of bytes from one place to another", "memset": "fills a number of bytes with one value",
	"strncmp": "compares the first letters of two texts", "strcpy": "copies a text", "strcat": "puts a text after another", "rand": "gives a random number", "srand": "sets where random numbers begin",
	"time": "gives the time in seconds", "malloc": "gives memory", "free": "gives memory back", "fopen": "opens a file", "fclose": "closes a file", "fgets": "reads a line of a file into a place",
	"fputs": "writes a text to a file", "exit": "ends the program", "toupper": "makes a letter large", "tolower": "makes a letter small", "pow": "one number to the power of another",
	"sqrt": "the square root", "floor": "cuts a number down to a whole one", "ceil": "takes a number up to a whole one"}


def fitting(first, kind, count):
	"""The library functions that can be the one, by plain code: first is what it is handed first ("text", "number" or ""), kind the kind of its result as Ghidra has it, count how many
	values the lines hand over at least."""
	texts, whole, broken = {"atoi", "atof", "strchr", "strstr", "strncmp", "strcpy", "strcat", "fopen", "fputs"}, {"rand", "srand", "toupper", "tolower", "malloc", "free", "exit", "time"}, {"atof", "pow", "sqrt", "floor", "ceil"}
	fits = [name for name in _DOES if _TAKES[name] <= count and (first != "text" or name in texts) and (first != "number" or name not in texts)]
	if kind in ("int", "uint"):
		fits = [name for name in fits if name not in broken and name not in ("strchr", "strstr", "malloc", "fopen", "memcpy", "memset", "free", "exit", "strcpy", "strcat", "fputs", "fclose", "srand")]
	elif kind in ("char *", "byte *"):
		fits = [name for name in fits if name in ("strchr", "strstr", "strcpy", "strcat", "malloc", "fgets")]
	elif kind in ("undefined8", "longlong", "ulonglong"):
		# Eight bytes: no whole number of C's int, which has four.
		fits = [name for name in fits if name not in ("atoi", "rand", "toupper", "tolower", "strncmp", "fputs", "fclose", "srand", "free", "exit")]
	elif kind in ("double", "float"):
		fits = [name for name in fits if name in broken]
	elif not kind:
		fits = [name for name in fits if name not in broken and name not in ("atoi", "strchr", "strstr", "malloc", "fopen", "rand", "time", "toupper", "tolower", "strncmp")]
	return fits


def librarySchema(names):
	return {"type": "object", "additionalProperties": False, "required": ["function"], "properties": {"function": {"type": "string", "enum": list(names) + [NONE_OF_THESE]}}}


def _callsWith(c, name, change):
	"""Some C with the arguments of every call of name changed: change(arguments) gives those that stay."""
	for match in reversed(list(re.finditer(rf"\b{re.escape(name)}\(", c))):
		arguments = _arguments(c[match.start():], name)[0]
		end, depth, quoted = match.end(), 1, ""
		while end < len(c) and depth:
			letter = c[end]
			if quoted:
				if letter == "\\":
					end += 1
				elif letter == quoted:
					quoted = ""
			elif letter in "\"'":
				quoted = letter
			else:
				depth += (letter in "([") - (letter in ")]")
			end += 1
		c = c[:match.end()] + ",".join(change(arguments)) + ")" + c[end:]
	return c


def nameLibrary(own, choose):
	"""The library functions that have no name here, named: a model chooses each from a fixed list by the lines that use it (choose(user) gives its
	answer), plain code writes it into the pieces. A wrong choice shows when both programs are run."""
	for name in sorted({name for f in own for name in f.calls if f"{name} is a function of the C library that has no name here" in f.note}):
		lines, kinds, after, uses = [], [], [], ""
		for f in own:
			mine = [line.strip() for line in f.c.split("\n") if re.search(rf"\b{name}\(", line)]
			if not mine:
				continue
			lines += mine
			words = set(re.findall(r"\b[A-Za-z_]\w*\b", " ".join(mine)))
			kinds += [line.strip() for line in f.c.split("\n") for one in re.findall(r"^\s+[A-Za-z_]\w* \**(\w+)(?: \[\d+\])?;$", line) if one in words]
			results = set(re.findall(rf"\b(\w+) = {name}\(", " ".join(mine)))
			after += [line.strip() for line in f.c.split("\n") if line.strip() not in mine and not line.strip() in kinds and any(re.search(rf"\b{one}\b(?! = )", line) for one in results)]
			uses = uses or next(iter(re.findall(rf"\b{name} is a function of the C library that has no name here and uses ([^.]*)\.", f.note)), "")
		if not lines:
			continue
		given = [arguments for f in own for arguments in _arguments(f.c, name)]
		first = given[0][0] if given and given[0] else ""
		declared = {one: f"{kind} {star}".strip() for f in own for kind, star, one in re.findall(r"(?:^\s+|[(,]\s*)([A-Za-z_]\w*) (\**)(\w+)(?: \[\d+\])?(?:;$|(?=[,)]))", f.c, re.MULTILINE)}
		result = next(iter(re.findall(rf"\b(\w+) = {name}\(", " ".join(lines))), "")
		texty = re.match(r"argv\[|\"", first) is not None or declared.get(re.sub(r"\W.*", "", first), "") in ("char *", "byte *")
		fits = fitting("text" if texty else "number" if re.fullmatch(r"-?\d+", first) else "", declared.get(result, "?") if result else "", min((len([one for one in arguments if one]) for arguments in given), default=0))
		if not fits:
			continue
		found = fits[0] if len(fits) == 1 else choose(
			f"The unnamed function is {name}." + (f" Inside it uses {uses}." if uses else "") + "\n\nThe lines that use it:\n" + "\n".join(lines[:4])
			+ ("\n\nIts values and its result are:\n" + "\n".join(dict.fromkeys(kinds[:6])) if kinds else "")
			+ ("\n\nWhat becomes of the result:\n" + "\n".join(dict.fromkeys(after[:4])) if after else "")
			+ "\n\nIt may be one of these:\n" + "\n".join(f"{one}: {_DOES[one]}" for one in fits), librarySchema(fits))
		if found not in _TAKES:
			continue
		for f in own:
			f.c = _callsWith(re.sub(rf"\b{name}\b", found, f.c), found, lambda arguments: arguments[:_TAKES[found]])
			f.calls = list(dict.fromkeys(found if one == name else one for one in f.calls))
			f.note = re.sub(rf" ?\b{name} is a function of the C library that has no name here[^.]*\.", "", f.note).strip()


PIECE_SYSTEM = (
	"You write one function of an old C program again in Python. Write that function only, with the name and the parameters you are told, the same steps in the "
	"same order and the same variable names, line by line. Everything it uses is there already: call the functions the C calls, by the same names. Answer with the Python function alone, without any words before or after it.")
PIECE_NOTES = (
	(r"\bord\(|\bletter\(", "A letter is a number everywhere here, as in C: letter(text) gives the number of the first letter of a text, or 0 at its end, and text[1:] is the text from its second letter on."),
	(r"(?m)\bPlace\(|^\s*\w+\[0\] = ", "Memory that letters are written to is a Place: p[0] = 65 writes a letter into it, p + 1 is the place after it, and a function that is given one writes into it, as in C."),
	(r"\*param_\d+ = |\*p\w+ = ", "A function that writes a text into a place it is given builds that text and gives it back with return; the function that calls it takes what comes back."),
	(r"\blocal_\w+\b", "Memory whose places are filled one after the other is a list or a text in Python."),
	(r"\breturn;|^void ", "Where C gives nothing back, Python needs no return."),
)


def _closing(text, at):
	"""Where the bracket that opens at at closes, quoted text left out; -1 where it does not."""
	depth, quoted, place = 0, "", at
	while place < len(text):
		letter = text[place]
		if quoted:
			if letter == "\\":
				place += 1
			elif letter == quoted:
				quoted = ""
		elif letter in "\"'":
			quoted = letter
		elif letter in "([{":
			depth += 1
		elif letter in ")]}":
			depth -= 1
			if not depth:
				return place
		place += 1
	return -1


def _commas(text):
	"""Some C cut at the commas that stand in no bracket and no quotes."""
	return _arguments("f(" + text + ")", "f")[0]


_LETTER = re.compile(r"'(\\x[0-9a-fA-F]{2}|\\.|[^'\\])'")
_TEXT_KINDS = ("char *", "byte *", "uchar *", "undefined *", "undefined1 *")
_LIST_KINDS = ("int *", "uint *", "double *", "float *", "longlong *", "ulonglong *", "undefined8 *", "undefined4 *", "short *", "ushort *")


def _outsideTexts(c, change):
	"""Some C with everything that stands in no double quotes changed."""
	return "".join(part if number % 2 else change(part) for number, part in enumerate(re.split(r"(\"(?:\\.|[^\"\\])*\")", c)))


def pointers(c):
	"""Some C whose places in a text or in the list of words are said as Python has them, exactly: a place in a text is the rest of the text from there,
	so *p is letter(p), p[3] is letter(p[3:]) and p = p + 1 is p = p[1:]; a letter is its number everywhere, as in C; whole numbers are divided as C divides them. A place something is written
	to stays as it is. Left to itself, Qwen3 14B wrote *plVar4 into Python (2026-12-22)."""
	head, brace, body = c.partition("\n{")
	if not brace:
		return c
	# What goes over several lines is one line: Python would end it at the first.
	body = re.sub(r"(?<=[^;{}:/\s])[ \t]*\n[ \t]+(?=\S)", " ", body)
	declared = {one: f"{kind} {star}".strip() for kind, star, one in re.findall(r"(?:^\s+|[(,]\s*)([A-Za-z_]\w*) (\**)(\w+)(?:;$|(?=[,)]))", c, re.MULTILINE)}
	texts = {one for one, kind in declared.items() if kind in _TEXT_KINDS}
	# A list is only read here where no place of it is taken by its address in bytes.
	words = {one for one, kind in declared.items() if kind in _LIST_KINDS and not re.search(rf"\*\)\(\(?(?:\(\w+ ?\**\))?{one} \+", body)}
	lines, opened = body.split("\n"), next((number for number, line in enumerate(body.split("\n")) if line.strip() and not re.match(r"\s+[A-Za-z_]\w* \**\w+(?: ?\[\d+\])?;$", line)), 0)
	body = "\n".join(lines[opened:])
	# A number with a point is read and what follows it is looked at: strtod gives both back here.
	for end in set(re.findall(r"\bstrtod\((?:[^;]*?),(?:\([^()]*\))?&?(\w+)\);", body)) - {"0"}:
		body = re.sub(rf"\b(\w+) = strtod\(([^;]*?),(?:\([^()]*\))?&?{end}\);", rf"\1, {end} = c_float(\2);", body)
		body = re.sub(rf"\*{end}\[0\]|\*{end}\b", f"letter({end})", body)
	written = set(re.findall(r"(?m)^\s*\*(\w+) = ", body)) | set(re.findall(r"(?m)^\s*(\w+)\[[^\]]*\] = ", body))
	# A place something is written to is memory of its own (Place), and so is every place that is taken from it; one that is given a finished text is not.
	# So is one that is handed over as a number, param_2 in *(char *)(lVar5 + param_2) = 0.
	numbers = {one for one, kind in declared.items() if kind in ("longlong", "ulonglong") and one.startswith("param_") and re.search(rf"\*\((?:char|byte|undefined1) \*\)\((?:\w+ \+ {one}|{one} \+ \w+)\) = ", body)}
	for one in numbers:
		body = re.sub(rf"\*\((?:char|byte|undefined1) \*\)\((?:(\w+) \+ {one}|{one} \+ (\w+))\)", lambda match, one=one: f"{one}[{match.group(1) or match.group(2)}]", body)
	places = written & texts
	while True:
		more = {one for one in texts - places for other in places if re.search(rf"(?<!\*)\b(?:{one} = {other}|{other} = {one})\b", body)}
		if not more:
			break
		places |= more
	if any(re.search(rf"(?<!\*)\b{one} = (?!(?:{'|'.join(sorted(places))})\b)", body) for one in places):
		places = set()
	arrays = {one: size for one, size in re.findall(r"(?m)^\s+(?:char|byte|undefined1) (\w+) \[(\d+)\];$", body if not opened else "\n".join(lines[:opened])) if re.search(rf"\w\((?:[^;]*,)?(?:\([\w *]+\))?{one}\b(?!\[)", body)}
	texts, words = texts - written - places, words - written
	unsigned = {one for one, kind in declared.items() if kind == "uint"}

	def change(part):
		# A number without a sign that would go below zero is a large one instead.
		part = re.sub(r"\b(\w+) - (0x[0-9a-fA-F]+|\d+)U\b", lambda match: match.group(0)[:-1] if "long" in declared.get(match.group(1), "") or "size_t" in declared.get(match.group(1), "") else f"c_uint32({match.group(1)} - {match.group(2)})", part)
		for one in sorted(unsigned):
			part = re.sub(rf"\(int\){one}\b", f"c_int32({one})", part)
			part = re.sub(rf"\(int\)\((?={one} := )", "c_int32(", part)
			part = re.sub(rf"\b{one} (=|:=) (atoi|strcmp)\(([^()]*(?:\([^()]*\)[^()]*)*)\)", rf"{one} \1 c_uint32(\2(\3))", part)
			part = re.sub(rf"(?<!\))(?<!c_uint32\()\b{one} (?:- |\+ -)(\w+)\b(?!\()", rf"c_uint32({one} - \1)", part)
		part = _LETTER.sub(lambda match: "0" if match.group(1) == "\\0" else f"ord('{match.group(1)}')", part)
		part = re.sub(r"\b(0x[0-9a-fA-F]+|\d+)[uUlL]+\b", r"\1", part)
		part = re.sub(r"\*\(char \*\)\*(\w+)\b", r"letter(\1[0])", part)
		part = re.sub(r"\*\((?:char|byte) \*\)\(((?:\([^()]*\)|[^()+])+?) \+ (argv\[\d+\]|" + ("|".join(map(re.escape, sorted(texts))) or "argv") + r")\)", r"letter(\2[\1:])", part)
		part = re.sub(r"(?<!\*)\((?:char|byte|longlong|undefined8) \*\)(?=[\w*(])", "", part)
		for one in sorted(texts):
			part = re.sub(rf"\*{one}\b", f"letter({one})", part)
			part = re.sub(rf"\b{one}\[([^\[\]]+)\]", rf"letter({one}[\1:])", part)
			part = re.sub(rf"= {one} \+ (\w+);", rf"= {one}[\1:];", part)
		for one in sorted(places):
			part = re.sub(rf"\*{one}\b", f"{one}[0]", part)
		for one in sorted(words):
			part = re.sub(rf"\*{one}\b", f"{one}[0]", part)
			part = re.sub(rf"= {one} \+ (\w+);", rf"= {one}[\1:];", part)
		if not re.search(r"\b(?:double|float)\b", c):
			part = re.sub(r"(?<![\w)\]] )(?<![\w.])(\w+) / (\w+)\b", r"c_div(\1, \2)", re.sub(r"\((?:int|longlong|uint)\)(?=\w+ / )", "", part))
		for one in sorted(one for one, kind in declared.items() if kind in ("int", "longlong")):
			part = re.sub(rf"(?<!\w )\b{one} % (\d+)\b", rf"c_rest({one}, \1)", part)
		part = re.sub(r"\(byte\)(\w+)\b(?![\[(])", r"(\1 & 255)", part)
		return re.sub(r"\((?:int|longlong|ulonglong|char|size_t)\)(?=[\w(])", "", part)
	while True:
		changed = _outsideTexts(body, change)
		# Two places are compared or taken from each other: that needs numbers, so nothing is changed for these.
		bad = {one for one in texts | words | places if re.search(rf"\b{one} (?:-|<|>|<=|>=) (?!0\b)|(?:-|<|>|<=|>=) {one}\b(?! *[\[(])" + ("" if one in places else rf"|\b{one} \+ "), changed)}
		if not bad:
			break
		texts, words, places = texts - bad, words - bad, places - bad
	return head + brace + "\n".join(lines[:opened] + [f"  {one} = Place({size});" for one, size in arrays.items()] + [""]) + changed


def pythonic(c):
	"""Some C with what Python has no words for said another way that is the same: a loop that is checked at its end, and a value that is set inside
	a condition. Qwen3 14B wrote both into Python as they stand in C, also when told that this is no Python (2026-12-22)."""
	for match in reversed(list(re.finditer(r"\bdo \{", c))):
		end = _closing(c, match.end() - 1)
		after = re.match(r"\}\s*while\s*(?=\()", c[end:]) if end > 0 else None
		if after is None or re.search(r"\bcontinue;", c[match.end():end]):
			continue
		opens = end + after.end()
		closes = _closing(c, opens)
		if closes < 0:
			continue
		indent = re.search(r"[ \t]*$", c[:end]).group(0)
		c = c[:match.start()] + "while (true) {" + c[match.end():end].rstrip() + f"\n{indent}  if (!{c[opens:closes + 1]}) break;\n{indent}}}" + c[closes + 1:].lstrip(";")
	for match in reversed(list(re.finditer(r"\bfor (?=\()", c))):
		closes = _closing(c, match.end())
		parts = [part.strip() for part in c[match.end() + 1:closes].split(";")] if closes > 0 else []
		opens = closes + 2
		end = _closing(c, opens) if c[closes:closes + 3] == ") {" else -1
		if len(parts) != 3 or end < 0 or "\"" in c[match.end():closes] or re.search(r"\bcontinue;", c[opens:end]):
			continue
		indent = re.search(r"[ \t]*$", c[:match.start()]).group(0)
		c = (
			c[:match.start()] + (f"{parts[0]};\n{indent}" if parts[0] else "") + f"while ({parts[1] or 'true'}) " + c[opens:end].rstrip()
			+ (f"\n{indent}  {parts[2]};" if parts[2] else "") + f"\n{indent}}}" + c[end + 1:])
	place = 0
	while True:
		match = re.compile(r"\((?=\w+ = )").search(c, place)
		if match is None:
			return pointers(c)
		place = match.end()
		end = _closing(c, match.start())
		parts = _commas(c[place:end]) if end > 0 else []
		if len(parts) < 2:
			continue
		while len(parts) > 1:
			set_ = re.match(r"(\w+) = (?!=)", parts[0])
			if set_ is None:
				break
			head = re.match(r"\w+ = ", parts[1])
			head = head.group(0) if head else ""
			value = f"({set_.group(1)} := {parts[0][set_.end():]})"
			if not re.search(rf"\b{set_.group(1)}\b", parts[1][len(head):]):
				if head:
					break
				parts[:2] = [f"({value}, {parts[1]})[1]"]
				continue
			parts[:2] = [head + re.sub(rf"\b{set_.group(1)}\b", lambda _match: value, parts[1][len(head):], count=1)]
		if len(parts) == 1:
			c = c[:place] + parts[0] + c[end:]


def parametersOf(f):
	"""The names of a function's parameters, as its C has them."""
	head = f.c.split("{", 1)[0]
	inside = head[head.find("(") + 1:head.rfind(")")]
	return [] if inside.strip() in ("", "void") else [re.sub(r"\W+$", "", part.strip()).split()[-1].lstrip("*") for part in inside.split(",")]


def _onlyFunction(answer, name):
	"""(the one function of a model's answer, what is wrong): the text of the function called name, by itself."""
	text = re.sub(r"^```\w*\n|\n?```\s*$", "", str(answer or "").strip())
	if "```" in text:
		text = max(re.findall(r"```\w*\n(.*?)```", str(answer), re.DOTALL), key=len, default=text)
	try:
		tree = ast.parse(text)
	except (SyntaxError, ValueError) as e:
		# C's kinds in front of a value, as (int)x, are no Python; what they do to a number shows when both programs are run.
		text = re.sub(r"\((?:unsigned |const )?(?:u?int|uint|u?longlong|short|ushort|byte|u?char|size_t|bool|undefined\d?) ?\**\)(?=\s*[\w(*'\"-])", "", text)
		try:
			tree = ast.parse(text)
		except (SyntaxError, ValueError):
			return "", f"That is no Python: {e}."
	found = next((one for one in tree.body if isinstance(one, ast.FunctionDef) and one.name == name), None)
	return ("\n".join(text.split("\n")[found.lineno - 1:found.end_lineno]), "") if found else ("", f"There is no function called {name} in it.")


def _begun(text, c):
	"""A function a model wrote, with what the C does at the very beginning put in where the model left it out: values it gives its variables, the memory
	it takes, and a first check that ends it. Qwen3 14B wrote functions right but for their first line, iVar9 = 0, or for if (argc != 2), also when it
	was told so (2026-12-22). Only the simplest lines are read here, and those mean the same in both languages."""
	lines, first, at = c.split("\n{\n", 1)[-1].split("\n"), [], 0
	gone = set(leftOut(text, c))
	while at < len(lines):
		line = lines[at]
		value = re.match(r"\s+(\w+) = (-?\d+(?:\.\d+)?|Place\(\d+\));$", line)
		check = re.match(r"\s+(if \((\w+ (?:==|!=|<|>|<=|>=) -?\w+|-?\w+ (?:==|!=|<|>|<=|>=) \w+)\)) \{$", line)
		if value:
			first.append((value.group(1), value.group(2), ""))
		elif check:
			inside, at = [], at + 1
			while at < len(lines) and re.match(r"\s+(?:puts\(\"(?:\\.|[^\"\\])*\"\)|printf\(\"(?:\\.|[^\"\\])*\"\)|return -?\d+);$", lines[at]):
				inside.append(lines[at].strip().rstrip(";"))
				at += 1
			if at >= len(lines) or lines[at].strip() != "}" or not inside or not inside[-1].startswith("return"):
				break
			first.append(("", check.group(2), inside) if check.group(1) in gone else ("", "", ""))
		elif line.strip() and not re.match(r"\s+(?!return\b)[A-Za-z_]\w* \**\w+(?: ?\[\d+\])?;$", line):
			break
		at += 1
	for name, value, inside in first:
		if value.startswith("Place(") and not re.search(rf"\b{name}\b", text):
			text = text.replace(value, name)
	made = ast.parse(text).body[0]
	used = {one.id for one in ast.walk(made) if isinstance(one, ast.Name)}
	had = {one.id for line in made.body if isinstance(line, ast.Assign) for target in line.targets for one in ast.walk(target) if isinstance(one, ast.Name)}
	start, told = made.body[0].lineno - 1, text.split("\n")
	indent = re.match(r"\s*", told[start]).group(0)
	step, put = "\t" if "\t" in indent else indent, []
	for name, value, inside in first:
		if inside:
			put += [f"{indent}if {value}:"] + [indent + step + one for one in inside]
		elif name in used and name not in had:
			put.append(f"{indent}{name} = {value}")
	return "\n".join(told[:start] + put + told[start:]) if put and start else text


def _oneLine(f, given):
	"""A function that is nothing but one calculation, written by plain code: brackets in brackets are the same in both languages, and Qwen3 14B lost count
	of them (2026-12-22). "" where it is more than that."""
	body = given.split("\n{\n", 1)[-1]
	found = re.fullmatch(r"(?:\s*[A-Za-z_]\w* \**\w+;\n)*\s*return ([\w()|&^+*\-, ]|<<|>>)+;\s*\}\s*", body)
	said = re.search(r"return (.*);", body).group(1) if found else ""
	if not found or re.search(r"[&*]\w|\)\w|\w \w", said):
		return ""
	text = f"def {f.name}({', '.join(parametersOf(f))}):\n\treturn " + (f"c_uint32({said})" if re.match(r"\s*uint\b", f.c) else said)
	return _onlyFunction(text, f.name)[0]


def leftOut(text, c):
	"""The conditions of a function's C that a model's Python has nothing of, as they stand in the C. Qwen3 14B wrote a function right but for its first
	condition, argc == 4, in some runs and not in others (2026-12-22)."""
	def telling(said):
		return {str(int(one, 0)) if re.match(r"0x|[1-9]\d*$|0$", one) else one for one in re.findall(r"\b(?:0x[0-9a-fA-F]+|\w+)\b", said)} - {"true", "True", "and", "or", "not", "uint", "int", "bool", "longlong", "ulonglong", "char", "byte"}
	tests = [telling(ast.unparse(one.test)) for one in ast.walk(ast.parse(text)) if isinstance(one, (ast.If, ast.While, ast.IfExp))]
	tests += [telling(ast.unparse(one)) for one in ast.walk(ast.parse(text)) if isinstance(one, (ast.Return, ast.Assign, ast.For))]
	missing = []
	for match in re.finditer(r"\b(?:if|while) (?=\()", c):
		end = _closing(c, match.end())
		said = c[match.end():end + 1] if end > 0 else ""
		if telling(said) and not any(telling(said) <= one for one in tests):
			missing.append(" ".join((match.group(0) + said).split()))
	return missing


def _wanted(note, c, python):
	"""Whether a note with its helper belongs to some C, or its helper is used in what was made of it."""
	return re.search(note[0], c) is not None or any(f"{name}(" in python for name in re.findall(r"(?m)^def (\w+)", note[2]))


def frame(name, own, written):
	"""The new Python program: what plain code writes, and the functions a model wrote. written: {name of a function: its text}."""
	code = "\n".join(pythonic(f.c) for f in own) + "\n" + "\n".join(written.values())
	helpers = [one[2] for one in PYTHON_NOTES if len(one) > 2 and _wanted(one, codeOf(own), code)]
	library = [text for called, text in C_LIBRARY.items() if re.search(rf"\b{called}\(", code)]
	start = {}
	for f in own:
		start.update(f.start)
	main = next((f for f in own if f.name == "main"), None)
	parts = [f'"""{name}, written again in Python from its machine code."""\nimport re\nimport sys'] + library + helpers
	if start:
		parts.append("\n".join(f"{one} = {what}" for one, what in start.items()))
	parts += [written[f.name] for f in own]
	if main is not None:
		takes = len(ast.parse(written["main"]).body[0].args.args)
		parts.append('if __name__ == "__main__":\n\tsys.exit(main(' + ", ".join(["len(sys.argv)", "sys.argv"][:takes]) + "))")
	return tidied("\n\n\n".join(parts) + "\n")


def _withoutUnused(text):
	"""A finished program without those of plain code's own helpers that nothing in it uses."""
	known = set(C_LIBRARY) | {name for one in PYTHON_NOTES if len(one) > 2 for name in re.findall(r"(?m)^def (\w+)", one[2])}
	while True:
		tree, lines = ast.parse(text), text.split("\n")
		used = {one.id for one in ast.walk(tree) if isinstance(one, ast.Name)}
		spare = next((one for one in tree.body if isinstance(one, (ast.FunctionDef, ast.ClassDef)) and one.name in known and one.name not in used), None)
		if spare is None:
			return text
		after = spare.end_lineno
		while after < len(lines) and not lines[after].strip():
			after += 1
		text = "\n".join(lines[:spare.lineno - 1] + lines[after:])


def _unwritten(name):
	return f"def {name}(*given):\n\traise NotImplementedError(\"{name} is not written yet\")"


def draft(name, own, write, say=None, keep=None):
	"""The whole program written one function at a time by a model (write(system, user) gives its answer) in a frame of plain code, each after those it
	uses; one that comes to nothing twice is left as a function that says so. Gives (the program, the names of those).
	keep(text) is given the program after each function. Measured on 2026-12-22: asked for the whole program at once, Qwen3 14B mixed
	two functions up in one of three programs and did not find its way out."""
	written, missing, answer = {}, [], ""
	for place, f in enumerate(own, 1):
		if say is not None:
			say(f"Your model writes function {place} of {len(own)}")
		names = parametersOf(f)
		uses = [one for one in own if one.name in f.calls and one.name in written]
		given = pythonic(codeOf([f]))
		notes = [one[1] for one in PYTHON_NOTES if len(one) > 2 and _wanted(one, codeOf([f]), given) and ("def c_int(" not in one[2] or "no name here" in given)] + [text for pattern, text in PIECE_NOTES if re.search(pattern, given)]
		library = [called for called in C_LIBRARY if re.search(rf"\b{called}\(", given)]
		ask = (
			(f"{', '.join(library)} are there in Python and are used as in C; a single letter is a number for them, as in C.\n" if library else "")
			+ "".join(f"{one}\n" for one in notes)
			+ ("\nIt uses these functions, which are written already:\n\n" + "\n\n".join(written[one.name] for one in uses) + "\n" if uses else "")
			+ f"\nThe function in C:\n\n{given}\n\nWrite it as def {f.name}({', '.join(names)}):")
		wrong, usable = "", ""
		text = _oneLine(f, given)
		for number in range(0 if text else 2):
			try:
				answer = write(PIECE_SYSTEM, ask + (f"\n\nYou wrote this before, and it is not right yet. {wrong}\n\n{answer}\n\nWrite the function so that it is right:" if wrong else ""))
			except Exception as e:
				if type(e).__name__ in ("Cancelled", "EngineCancelled"):
					raise
				debuglog.error("tools", f"The model could not write the function {f.name}", e)
				text = ""
				break
			text, wrong = _onlyFunction(answer, f.name)
			gone = leftOut(text, given) if text and not number else []
			if text and not gone:
				break
			if gone:
				text, usable, wrong = "", text, "It leaves out what stands in the C as: " + "; ".join(gone[:4]) + "."
			debuglog.log("tools", f"The function {f.name} a model wrote could not be used: {wrong} It wrote: {answer}")
		text = text or usable
		if not text:
			missing.append(f.name)
		written[f.name] = _begun(text, given) if text else _unwritten(f.name)
		if keep is not None and text:
			# A large program takes long: what is written is in the project folder at once, also where the user stops it.
			keep(frame(name, own, {one.name: written.get(one.name) or _unwritten(one.name) for one in own}))
	return frame(name, own, written), missing


def notesFor(language, code):
	if language != "Python":
		return ""
	said = [one for one in PYTHON_NOTES if re.search(one[0], code)]
	helpers = "\n\n\n".join(one[2] for one in said if len(one) > 2)
	return (
		("What C does otherwise than Python, for what this program uses:\n" + "\n".join("- " + one[1] for one in said) + "\n\n" if said else "")
		+ (f"Put those of these functions that you use into your program, exactly as they are:\n\nimport re\n\n\n{helpers}\n\n" if helpers else ""))
CODE_ROOM, PART_ROOM = 12000, 1800
TRY_SYSTEM = (
	"You plan how an old program is tried out, so that everything it can do is seen. You are given its code. Each try has words, which are what stands "
	"after the program's name on the command line, each word on its own, and typed, which is what is typed while it runs. Use every way the code "
	"has, with usual, very small and very large values, and a few wrong ones. Where the code reads nothing that is typed, typed is empty.")
NAME_SYSTEM = "You give a function of a program a name that says what it does: two to four English words in small letters, joined by _."
NAME_SCHEMA = {
	"type": "object", "additionalProperties": False, "required": ["name"], "properties": {"name": {"type": "string", "maxLength": 40}}}
TRY_SCHEMA = {
	"type": "object", "additionalProperties": False, "required": ["tries"],
	"properties": {"tries": {"type": "array", "minItems": 1, "maxItems": 8, "items": {
		"type": "object", "additionalProperties": False, "required": ["words", "typed"],
		"properties": {"words": {"type": "array", "maxItems": 20, "items": {"type": "string", "maxLength": 80}}, "typed": {"type": "string", "maxLength": 300}}}}}}


def triesFrom(proposed, readsTyped):
	"""The inputs both programs are run with, [(words, typed)]: what a model proposed, and what plain code makes of it, so that also nothing at all,
	a word too few, a word too many and a word that is no number are tried."""
	given = []
	for one in proposed or ():
		if isinstance(one, dict):
			words = [str(word) for word in one.get("words") or () if "\0" not in str(word)][:20]
			typed = str(one.get("typed") or "") if readsTyped else ""
			given.append((words, typed.replace("\r\n", "\n")))
	found = [([], "")]
	if readsTyped:
		found += [([], "Hello World\nA second line, with 12.5 and 7\n"), ([], "one"), ([], "\n")]
	longest = max((words for words, _typed in given), key=len, default=[])
	# Each without its last word: a proposal that asks one thing too much then still shows the one before it.
	more = [(words[:-1], typed) for words, typed in given if len(words) > 1]
	if longest:
		more += [(longest[:-1], ""), (longest + ["more"], "")]
		at = next((number for number, word in enumerate(longest) if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", word)), None)
		if at is not None:
			more += [(longest[:at] + [word] + longest[at + 1:], "") for word in ("0", "-3", "abc")]
	out = []
	# The model's own first after nothing at all: they show what the program is for.
	for one in found[:1] + given[:8] + found[1:] + more:
		if one not in out:
			out.append(one)
	return out


def varied(old):
	"""More inputs by plain code: where the program did what it is for (it ended with 0), one word at a time replaced by another of its kind,
	so that small and capital letters, spaces, signs and other numbers are tried too."""
	rows = []
	for words, typed, _done, _files in sorted((one for one in old if not one[2].exit), key=lambda one: -len(one[0])):
		row = []
		for at in range(len(words) - 1, -1, -1):
			for word in ("0", "37", "-1.5") if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", words[at]) else ("Hello, World 2!", "z") if len(words[at]) > 1 else ():
				row.append((words[:at] + [word] + words[at + 1:], typed))
		rows.append(row)
	# One of each in turn, so that every way the program is used is varied, and not only the first.
	found, had = [], [(words, typed) for words, typed, _done, _files in old]
	for number in range(max(map(len, rows), default=0)):
		for row in rows:
			if number < len(row) and row[number] not in found + had:
				found.append(row[number])
	return found


def unseen(texts, wrote):
	"""The texts of a program that nothing it wrote has: what it can say and has not said yet."""
	found = []
	for text in texts:
		parts = [part.strip() for part in re.split(_CONVERSION, text) for part in part.split("\n")]
		longest = max(parts, key=len, default="")
		if len(longest) > 3 and not any(longest in out for out in wrote):
			found.append(text)
	return found


def _wrote(done, files=None):
	out = str(done.out or "").replace("\r\n", "\n")
	return (
		(f"It wrote:\n{out[:1200].rstrip(chr(10))}" + ("\n(and more)" if len(out) > 1200 else "") if out.strip() else "It wrote nothing.")
		+ f"\nIt ended with the number {done.exit or 0}." + (f" It made the files: {', '.join(sorted(files))}." if files else ""))


def _given(words, typed):
	return (
		("with the words " + json.dumps(list(words), ensure_ascii=False) if words else "with no words") + " after its name"
		+ (f", and this typed: {json.dumps(typed, ensure_ascii=False)}" if typed else ""))


def replacedLoosely(text, before, after):
	"""A change as a model meant it where its old text differs from the file only in the spaces at the ends of its lines: the file with it made, with
	the file's own indents; None where that text is not there exactly once."""
	lines, old = text.split("\n"), before.strip("\n").split("\n")
	if not before.strip():
		return None
	places = [at for at in range(len(lines) - len(old) + 1) if [one.strip() for one in lines[at:at + len(old)]] == [one.strip() for one in old]]
	if len(places) != 1:
		return None
	at = places[0]

	def indent(line):
		return line[:len(line) - len(line.lstrip())]
	known = {}
	for one, other in zip(old, lines[at:]):
		if one.strip():
			known.setdefault(indent(one), indent(other))
	own = "\t" if any(line.startswith("\t") for line in lines) else "    "

	def put(line):
		if not line.strip():
			return ""
		has = indent(line)
		if has in known:
			return known[has] + line.strip()
		start = max((one for one in known if has.startswith(one)), key=len, default="")
		more = has[len(start):]
		return known.get(start, "") + own * (more.count("\t") + more.count(" ") // 4) + line.strip()
	return "\n".join(lines[:at] + [put(line) for line in after.strip("\n").split("\n")] + lines[at + len(old):])


_MODULES = ("sys", "re", "math", "os", "string", "struct", "time", "random", "json", "decimal", "itertools", "functools", "collections")


def tidied(text):
	"""A Python program with what a model forgets put right by plain code: a module it uses and does not import, a number of the whole
	program changed in a function without the line that says so (C needs none), and a main function that gives
	back the number the program should end with, called without handing it on. Text that does not parse is left as it is."""
	try:
		tree = ast.parse(text)
	except (SyntaxError, ValueError):
		return text
	last = tree.body[-1] if tree.body else None
	inner = last.body[-1] if isinstance(last, ast.If) and last.body else last
	if isinstance(inner, ast.Expr) and isinstance(inner.value, ast.Call) and isinstance(inner.value.func, ast.Name) and inner.value.func.id == "main" and inner.lineno == inner.end_lineno:
		gives = next((one for one in tree.body if isinstance(one, ast.FunctionDef) and one.name == "main"), None)
		if gives is not None and any(isinstance(one, ast.Return) and one.value is not None for one in ast.walk(gives)):
			lines = text.split("\n")
			line = lines[inner.lineno - 1]
			call = line.strip()
			if call.startswith("main(") and call.endswith(")"):
				lines[inner.lineno - 1] = line.replace(call, f"sys.exit({call})", 1)
				text = "\n".join(lines)
				tree = ast.parse(text)
	shared = {one.id for part in tree.body if isinstance(part, (ast.Assign, ast.AnnAssign, ast.AugAssign)) for one in ast.walk(part) if isinstance(one, ast.Name) and isinstance(one.ctx, ast.Store)}
	lines = text.split("\n")
	for part in sorted((one for one in ast.walk(tree) if isinstance(one, ast.FunctionDef)), key=lambda one: -one.lineno):
		said = {name for one in ast.walk(part) if isinstance(one, (ast.Global, ast.Nonlocal)) for name in one.names} | {one.arg for one in ast.walk(part) if isinstance(one, ast.arg)}
		stored, loaded = {}, {}
		for one in ast.walk(part):
			if isinstance(one, ast.Name) and one.id in shared - said:
				where = stored if isinstance(one.ctx, ast.Store) else loaded
				where[one.id] = min(where.get(one.id, one.lineno), one.lineno)
			if isinstance(one, ast.AugAssign) and isinstance(one.target, ast.Name) and one.target.id in shared - said:
				loaded[one.target.id] = min(loaded.get(one.target.id, one.lineno), one.lineno)
		# Read before it is set, or in the very line that sets it: Python would end with an error there, so it can only be the program's own.
		wanted = sorted(name for name, line in stored.items() if loaded.get(name, line + 1) <= line)
		if wanted:
			first = next((one for one in part.body if not (isinstance(one, ast.Expr) and isinstance(one.value, ast.Constant))), part.body[-1])
			own = lines[first.lineno - 1]
			if first.lineno > part.lineno:
				lines.insert(first.lineno - 1, own[:len(own) - len(own.lstrip())] + "global " + ", ".join(wanted))
	text = "\n".join(lines)
	try:
		tree = ast.parse(text)
	except SyntaxError:
		return text
	names = {one.id for one in ast.walk(tree) if isinstance(one, ast.Name) and isinstance(one.ctx, ast.Load)}
	bound = {one.id for one in ast.walk(tree) if isinstance(one, ast.Name) and not isinstance(one.ctx, ast.Load)} | {one.arg for one in ast.walk(tree) if isinstance(one, ast.arg)}
	for one in ast.walk(tree):
		if isinstance(one, (ast.Import, ast.ImportFrom)):
			bound |= {(alias.asname or alias.name).split(".")[0] for alias in one.names}
		elif isinstance(one, (ast.FunctionDef, ast.ClassDef)):
			bound.add(one.name)
	missing = [name for name in _MODULES if name in names - bound]
	if not missing:
		return text
	# After what must stand first: a line that starts the program, and the text that describes it.
	at = 0
	if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(tree.body[0].value, ast.Constant) and isinstance(tree.body[0].value.value, str):
		at = tree.body[0].end_lineno
	lines = text.split("\n")
	while at < len(lines) and at < 2 and lines[at].startswith("#"):
		at += 1
	if any(isinstance(one, ast.ImportFrom) and one.module == "__future__" for one in tree.body):
		at = max(one.end_lineno for one in tree.body if isinstance(one, ast.ImportFrom) and one.module == "__future__")
	return "\n".join(lines[:at] + [f"import {name}" for name in missing] + lines[at:])


class Rewriting:
	"""One program written again. run(program, words, typed): runs a program in an empty folder of its own and gives (psrun.Done, {name of a file it
	made: its bytes}); program None is the old one. propose(code, seen): what a model says to try, a list; seen: what was tried already and
	what the program has not said yet, as text. texts: the texts in the program. say(text): a step for the user."""

	def __init__(self, name, language, code, readsTyped, project, run=None, propose=None, say=None, where="", texts=(), dotnet=False, own=(), write=None, called=None, choose=None):
		self.name, self.language, self.code, self.readsTyped, self.project = name, language, code, readsTyped, project
		self.run, self.propose, self.say, self.where, self.texts, self.dotnet = run, propose, say or (lambda text: None), where, list(texts), dotnet
		self.parts, self.part = [], 0
		self.own, self.write, self.called, self.choose = list(own), write, called, choose
		self._split()
		stem = re.sub(r"\W+", "_", os.path.splitext(name)[0]).strip("_") or "program"
		self.file = stem + (".py" if language == "Python" else ".exe")
		self.old, self.rounds, self.best, self.kept, self.idle, self.why, self.differ, self.failed, self.drafted, self.anew = [], 0, -1, None, 0, "", [], 0, False, False

	def _split(self):
		self.parts = []
		for one in (codeOf([one]) for one in self.own):
			# Small functions that stand next to each other are looked at together.
			if self.parts and len(self.parts[-1]) + len(one) <= PART_ROOM:
				self.parts[-1] += "\n\n" + one
			else:
				self.parts.append(one)
		# Right away first, then one function after the other, at last the whole anew.
		self.most = 2 + min(MOST_PARTS, len(self.parts)) if self.parts else MOST_IDLE

	@property
	def drafts(self):
		"""Whether VisionClaw writes the first version itself, one function at a time: Python, from C, by a model."""
		return self.write is not None and self.language == "Python" and bool(self.own) and not self.dotnet

	def begin(self):
		"""Run the old program, where that is allowed, and give what Goose is asked first; "" where VisionClaw writes the first version itself."""
		if self.run is not None:
			self._try(triesFrom(self._proposed(""), self.readsTyped)[:MAX_TRIES - 10])
			for _more in range(PROPOSALS):
				left = unseen(self.texts, [done.out + (done.err or "") for _words, _typed, done, _files in self.old])
				if not self.old or not left or len(self.old) >= MAX_TRIES:
					break
				# What the program can say and has not said yet is a way of using it that nothing tried so far reaches.
				seen = "Tried so far:\n" + "\n".join(
					f"{json.dumps(words, ensure_ascii=False)}" + (f" typed {json.dumps(typed, ensure_ascii=False)}" if typed else "") + f": {json.dumps(str(done.out).strip()[:120], ensure_ascii=False)}"
					for words, typed, done, _files in self.old) + "\n\nIt has not written these yet, so give tries that make it: " + "; ".join(json.dumps(text, ensure_ascii=False) for text in left[:8])
				had = len(self.old)
				self._try(triesFrom(self._proposed(seen), self.readsTyped)[1:][:max(3, (MAX_TRIES - had) // 2)])
				if len(self.old) == had:
					break
			if self.old:
				self._try(varied(self.old)[:max(0, MAX_TRIES - len(self.old))])
				# What it says at last comes before what it says to a wrong word, where only some are shown.
				known, order = set(), []
				for one in self.old:
					said = re.sub(r"[-\d.]+", "0", str(one[2].out))
					(order.insert(len(known), one), known.add(said)) if said not in known else order.append(one)
				self.old = order
			self.why = "" if self.old else "it does not end by itself, or does something else each time"
			if self.old:
				self.say(f"VisionClaw ran the old program with {len(self.old)} different inputs, to see what it does.")
		return "" if self.drafts else self._first()

	def _code(self):
		"""The old program's code in the question itself, so that a small model need not go and read it; where it is too long, where it is."""
		return (
			f"The old program's code, as a tool turned it back:\n\n{self.code}\n\n{'' if self.dotnet else notesFor(self.language, self.code)}" if self.code and len(self.code) <= CODE_ROOM else
			f"The old program was taken apart: read {self.where}/OVERVIEW.md first, then the files it names one at a time, in its order.\n\n")

	def _how(self, file, failed=False):
		"""How the next change is made: right away at first; where that made nothing better, after looking closely; at last the whole anew."""
		if self.idle == 0 and not failed:
			return f"Find the place in the old program's code that does this, and make one change to {file} with your tools so that it does the same. Do that right away and write no explanation: "
		if self.idle < self.most - 1 and not failed:
			if self.parts:
				# One function at a time, the old one beside the new one: told to go through all of it, a model with a program one wrong
				# "return" away from right never came to that line (2026-12-22).
				one = self.parts[self.part % len(self.parts)]
				self.part += 1
				return (
					f"The change before made nothing better. Look at this part of the old program only:\n\n{one}\n\nand at what does its work in {file}. Hold them against each other "
					"line by line: what is compared with what, what is counted up or down and when, and which value each return gives back. Say in one short sentence for each what is "
					f"different. Then correct that in {file} with your tools; where nothing is different, change nothing. ")
			return (
				f"The change before made nothing better. First go through the old program's code with exactly this input, one step after the other, and say in at most ten short sentences what each step "
				f"gives, and at which step {file} does something else. Then make one change to {file} with your tools: ")
		return (
			("The change could not be made, because the text to be replaced does not stand in the file like that. " if failed else "Several changes made nothing better. ") + f"Write {file} again as a whole with the tool write: one function for each function of the old program's code, with the same variables and the same "
			"steps in the same order, line by line. Write no explanation: ")

	def _proposed(self, seen):
		if not self.propose:
			return []
		try:
			return self.propose(self.code, seen)
		except Exception as e:
			if type(e).__name__ in ("Cancelled", "EngineCancelled"):
				raise
			return []

	def _try(self, tries):
		"""Run the old program with each and keep what it did, where it ends by itself and does the same twice."""
		endless, had = 0, [(words, typed) for words, typed, _done, _files in self.old]
		for words, typed in tries:
			if (words, typed) in had:
				continue
			done, files = self.run(None, words, typed)
			if done.ended:
				endless += 1
				if endless > 1 and not self.old:
					break
				continue
			again, filesAgain = self.run(None, words, typed)
			if again.ended or (again.out, again.exit, filesAgain) != (done.out, done.exit, files):
				# The time, chance, or what is on the computer: nothing to hold another program against.
				continue
			self.old.append((words, typed, done, files))

	def _first(self):
		shown = self.old[:SHOWN_TRIES]
		return (
			f"Write the program {self.name} again in {self.language}, so that it does the same as the old one. "
			+ (f"The whole program goes into one file called {self.file}, in the project folder itself. " if self.language == "Python" else
				f"Build it, so that a program called {self.file} is in the project folder itself. ")
			+ "\n\n" + self._code()
			+ "Names such as FUN_140001000 are the tool's; give each function a name that says what it does. Functions of the language's own library, such as printing "
			f"and turning text into a number, are replaced by what {self.language} has for that; where they do something else than those of C, keep what C does."
			+ ("\n\nWhat the old program did when it was run:\n\n" + "\n\n".join(
				f"{number}. Started {_given(words, typed)}. {_wrote(done, files)}" for number, (words, typed, done, files) in enumerate(shown, 1)) if shown else "")
			+ ("\n\nWhat your program writes must be the same, letter for letter, and so must the number it ends with. Write the program; VisionClaw then runs it with these inputs and "
				"others, and tells you what differs. Write no tests." if self.old else "\n\nWrite no tests that only repeat what you believe."))

	def enough(self, tool, given, done=True, said=""):
		"""A round is one change of the new program: then both are run, before the next. Left to itself, Qwen3 14B wrote the same file ten
		times over without a look (2026-12-22). A program that has to be built first is not looked at in between. done: whether Goose made the
		change; where it did not, because the text to be replaced is not in the file letter for letter, plain code makes it, and else a second try ends the round."""
		path = str(given.get("path") or "") if isinstance(given, dict) else ""
		if not self.old or self.language != "Python" or tool not in ("write", "edit") or os.path.basename(path.replace("\\", "/")).lower() != self.file.lower():
			return False
		if done:
			return True
		full = os.path.join(self.project, self.file)
		try:
			with open(full, encoding="utf-8") as f:
				text = f.read()
			better = replacedLoosely(text, str(given.get("before") or ""), str(given.get("after") or ""))
			if better is not None and better != text:
				with open(full, "w", encoding="utf-8", newline="\n") as f:
					f.write(better)
				return True
		except (OSError, UnicodeDecodeError):
			pass
		self.failed += 1
		return self.failed > 1

	def _program(self):
		"""The file of the new program: the one asked for, else the only one of its kind."""
		full = os.path.join(self.project, self.file)
		if os.path.isfile(full):
			return full
		ending = os.path.splitext(self.file)[1]
		found = [name for name in os.listdir(self.project) if name.lower().endswith(ending) and not name.lower().startswith("test") and name != self.name]
		return os.path.join(self.project, found[0]) if len(found) == 1 else ""

	def again(self):
		"""After a round of Goose: the new program held against the old one. What Goose is asked next, or "" where it is done or no use. Before the first
		round the program is written here, where that can be."""
		if self.drafts and not self.drafted:
			self.drafted = True
			if self.choose is not None:
				nameLibrary(self.own, self.choose)
				self.code = codeOf(self.own)
				self._split()
			text, missing = draft(self.name, self.own, self.write, self.say, self._keep)
			if len(missing) == len(self.own):
				# Nothing came of it: Goose writes the whole, as for other languages.
				return self._first()
			self._keep(text)
			if missing and not self.old:
				return (
					f"The program {self.name} is being written again in Python, as {self.file} in the project folder.\n\n" + self._code()
					+ f"{self.file} is there, but these functions of it are not written yet: {', '.join(missing)}. Write them now with your tools, each with the same steps as in the old program's code, and change nothing else.")
		if not self.old:
			return ""
		self.rounds += 1
		failed, self.failed = self.failed > 1, 0
		program = self._program()
		if not program:
			self.idle += 1
			if self.rounds >= ROUNDS or self.idle >= self.most:
				return ""
			return f"There is no file {self.file} in the project folder. " + self._first()
		with open(program, "rb") as f:
			text = f.read()
		if program.endswith(".py"):
			try:
				better = tidied(text.decode("utf-8").replace("\r\n", "\n")).encode("utf-8")
			except UnicodeDecodeError:
				better = text
			if better != text.replace(b"\r\n", b"\n"):
				text = better
				with open(program, "wb") as f:
					f.write(text)
		different = []
		for words, typed, old, files in self.old:
			new, newFiles = self.run(program, words, typed)
			# Without the folders: a model took them for a part of the file's name.
			new.err = str(new.err or "").replace("\r\n", "\n").replace(os.path.join(os.path.realpath(self.project), ""), "").replace(os.path.join(self.project, ""), "")
			same, why = sameOutput(old, new, files, newFiles)
			if not same:
				different.append((words, typed, why))
		# The simplest first: what is wrong with it is easiest to see, and often is what is wrong with the others.
		different.sort(key=lambda one: (len(one[0]), len(" ".join(one[0])) + len(one[1])))
		same, taken = len(self.old) - len(different), ""
		if same > self.best:
			self.best, self.kept, self.idle = same, (program, text), 0
		else:
			self.idle += 1
			if same < self.best:
				taken = "The last change made it worse and was taken back. "
				self._putBest(text)
				text, different = self.kept[1], self.differ
			else:
				self.kept = (program, text)
		self.differ = different
		goesOn = self.rounds < ROUNDS and self.idle < self.most
		# Where it only breaks off with an error, one correction may be all it needs; that is tried once.
		anew = self.drafted and not self.anew and goesOn and 2 * self.best < len(self.old) and (self.rounds > 1 or "reported an error" not in different[0][2] or "is not written yet" in different[0][2])
		self.say(f"VisionClaw ran both programs with {len(self.old)} different inputs: {same} the same" + (
			"." if same == len(self.old) else f", {len(self.old) - same} different." + (" That change is taken back." if taken else "") + (" Goose writes it as a whole." if anew else " Goose corrects it." if goesOn else "")))
		if not different or not goesOn:
			if not different:
				self._names(program)
			return ""
		if anew:
			self.anew, self.idle = True, 0
			# Written one function at a time it is far off, as where a compiler put several things into one; written as a whole it may come out right, and
			# the better of the two is kept. Qwen3 14B had one of the test programs right the one way and another the other way (2026-12-22).
			return self._first()
		shown, file = text.decode("utf-8", "replace") if program.endswith(".py") else "", os.path.basename(program)
		# One kind of difference at a time: told of three at once, Qwen3 14B wrote about them until its room was used up (2026-12-22).
		number = [one for one in different if one[2].startswith("The old program ended with the number") and "\n" not in one[2]]
		if number:
			now, lead = number[:SHOWN_DIFFERENT], (
				f"With {len(number)} of them your program writes the right text, and only the number it ends with is wrong. " + (
					"In Python a program ends with a number by sys.exit(number), and with 0 where nothing is said; what the main function gives back must be handed to sys.exit. "
					if self.language == "Python" else "") + "Correct that first:")
		else:
			now, lead = [different[self.idle % len(different)]], "Correct this one first:" if len(different) > 1 else "Correct this one:"
		# What stays the same comes first, so that the engine need not read it again in every round.
		return (
			f"The program {self.name} is being written again in {self.language}, as {file} in the project folder.\n\n" + ("" if self.parts and 0 < self.idle < self.most - 1 and not failed else self._code())
			+ (f"{file} as it is now:\n\n{shown}\n\n" if shown and len(shown) <= CODE_ROOM else "")
			+ f"It must do the same as the old one, letter for letter. {taken}Both were run with {len(self.old)} inputs: {len(self.old) - len(different)} were the same, {len(different)} were not. {lead}\n\n"
			+ "\n\n".join(f"Started {_given(words, typed)}. {why}" for words, typed, why in now)
			+ f"\n\n{self._how(file, failed)}VisionClaw runs both programs again after it.")

	def _keep(self, text):
		with open(os.path.join(self.project, self.file), "w", encoding="utf-8", newline="\n") as f:
			f.write(text)

	def _names(self, program):
		"""Functions still called by their address get names that say what they do: a model proposes one for each, plain code puts it in, and the
		program is run once more with everything; where anything then differs, the names stay as they were."""
		if self.called is None or not program.endswith(".py"):
			return
		with open(program, encoding="utf-8") as f:
			text = before = f.read()
		taken = {one.id for one in ast.walk(ast.parse(text)) if isinstance(one, ast.Name)} | set(dir(builtins)) | set(keyword.kwlist)
		for f in self.own:
			if not re.match(r"^FUN_[0-9a-f]+$", f.name) or not re.search(rf"\bdef {f.name}\(", text):
				continue
			try:
				name = str(self.called(codeOf([f])) or "").strip().lower()
			except Exception as e:
				if type(e).__name__ in ("Cancelled", "EngineCancelled"):
					raise
				return
			if re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", name) and 2 < len(name) <= 40 and name not in taken:
				taken.add(name)
				text = re.sub(rf"\b{f.name}\b", name, text)
		text = _withoutUnused(text)
		if text == before:
			return
		with open(program, "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
		if not all(sameOutput(old, *self.run(program, words, typed)[:1], files)[0] for words, typed, old, files in self.old if not files):
			with open(program, "w", encoding="utf-8", newline="\n") as f:
				f.write(before)

	def _putBest(self, text):
		"""Where a later round made it worse, the best version is put back."""
		if self.kept and self.kept[1] != text:
			with open(self.kept[0], "wb") as f:
				f.write(self.kept[1])

	def text(self):
		"""Said at the end, by plain code: what a model says about its own work is no proof."""
		if self.run is None:
			return (self.why + " " if self.why else "") + "The two programs were not compared, so whether the new one does the same is not shown."
		if not self.old:
			return f"The new program could not be compared with {self.name}: {self.why}. So whether it does the same is not shown."
		if not self.rounds:
			return "It ended before the new program was compared with the old one."
		if self.best < 0:
			return f"There is no new program that could be compared with {self.name}."
		number = len(self.old)
		return f"VisionClaw ran both programs with {number} different input{'' if number == 1 else 's'}: " + (
			"they did the same every time. That shows it for these, and not for every input." if self.best == number else
			f"they did the same {self.best} time{'' if self.best == 1 else 's'} and something else {number - self.best} time{'' if number - self.best == 1 else 's'}, so the new program is not right yet.")


def sameOutput(old, new, files=None, newFiles=None):
	"""(whether two runs did the same, what differs in words for the model). Line ends and spaces at the end of a line count for nothing."""
	def plain(text):
		return [line.rstrip() for line in str(text or "").replace("\r\n", "\n").strip("\n").split("\n")]
	before, now, differs = plain(old.out), plain(new.out), []
	if before != now:
		at = next((number for number, (one, other) in enumerate(zip(before, now)) if one != other), min(len(before), len(now)))
		one, other = (json.dumps(lines[at], ensure_ascii=False) if at < len(lines) else "nothing more" for lines in (before, now))
		differs.append(
			"The old program wrote:\n" + "\n".join(before)[:900] + "\nYours wrote:\n" + "\n".join(now)[:900]
			+ (f"\nThe first difference is in line {at + 1}: the old one has {one}, yours has {other}." if max(len(before), len(now)) > 1 else ""))
	if (old.exit or 0) != (new.exit or 0):
		differs.append(f"The old program ended with the number {old.exit or 0}, yours with {new.exit or 0}.")
	if (files or {}) != (newFiles or {}):
		differs.append(f"The old program made {', '.join(sorted(files or ())) or 'no files'}, yours {', '.join(sorted(newFiles or ())) or 'none'}" + (", with other contents." if set(files or ()) == set(newFiles or ()) else "."))
	if new.ended:
		differs.append(f"Yours did not end by itself: {new.ended}.")
	if not differs and "Traceback (most recent call last)" in str(new.err or "") and not str(old.err or "").strip():
		differs.append("The old program ended in its own way, and yours broke off with an error.")
	if differs and str(new.err or "").strip():
		differs.append("Yours also reported an error:\n" + "\n".join(line for line in str(new.err).strip().split("\n") if line.strip(" ~^"))[-500:])
	return not differs, "\n".join(differs) or "Both did the same."
