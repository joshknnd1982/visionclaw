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
import json
import os
import re
import struct
import zipfile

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
_STARTUP = re.compile(r"^(?:_+scrt|_*mainCRTStartup|entry$|_start$|_+security_init|_+tmain|_+libc|__do_global)", re.IGNORECASE)


class Function:
	__slots__ = ("name", "at", "c", "asm", "calls", "callers", "texts", "data", "library", "instructions")

	def __init__(self, found):
		self.name, self.at, self.library = str(found.get("name")), str(found.get("at")), bool(found.get("library"))
		self.c, self.asm = str(found.get("c") or "").replace("\r\n", "\n").strip(), str(found.get("asm") or "").strip()
		self.calls, self.callers, self.texts = list(found.get("calls") or ()), list(found.get("callers") or ()), list(found.get("texts") or ())
		self.data, self.instructions = dict(found.get("data") or {}), int(found.get("instructions") or 0)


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


def _numbers(held):
	"""What the bytes of a table are as numbers, for a model that cannot count bytes."""
	raw = bytes.fromhex(held)
	said = []
	if len(raw) >= 4:
		said.append("as 32-bit whole numbers: " + ", ".join(str(n) for n in struct.unpack(f"<{len(raw) // 4}i", raw[:len(raw) // 4 * 4])[:32]))
	if len(raw) >= 8:
		double = struct.unpack("<d", raw[:8])[0]
		if 1e-6 < abs(double) < 1e12:
			said.append(f"the first 8 bytes as a floating point number: {double!r}")
	if len(raw) >= 4:
		single = struct.unpack("<f", raw[:4])[0]
		if 1e-4 < abs(single) < 1e9:
			said.append(f"the first 4 bytes as a floating point number: {single:.7g}")
	return "; ".join(said) or held


def _short(text, most, what):
	return text if len(text) <= most else text[:text.rfind("\n", 0, most)] + f"\n... {what} goes on; the rest is left out here."


def pieceText(f, number):
	"""One function as a file of the project."""
	return (
		f"Function {number}: {f.name}, at {f.at}\n"
		f"Uses: {', '.join(f.calls) or 'no other function'}\nUsed by: {', '.join(f.callers) or 'nothing that was found'}\n"
		+ (f"Texts in it: {'; '.join(json.dumps(text, ensure_ascii=False) for text in f.texts[:20])}\n" if f.texts else "")
		+ "".join(f"Memory at {at} (DAT_{at}) holds {_numbers(held)}\n" for at, held in list(f.data.items())[:12])
		+ f"\nDecompiled C:\n{_short(f.c, MAX_C, 'the function') or 'The tool could not turn this one into C; read the assembly.'}\n"
		+ f"\nAssembly, {f.instructions} instructions:\n{_short(f.asm, MAX_ASM, 'the assembly')}\n")


def overview(name, kind, made, functions, others, guessed):
	"""OVERVIEW.md: what was taken apart, and every function of the program's own in the order to work in."""
	return (
		f"# {name}, taken apart\n\nVisionClaw made this folder with tools on this computer. The program was read, not run.\n\n"
		f"- What it is: {kind}.\n" + (f"- Made with: {made}.\n" if made else "")
		+ f"- Functions of its own: {len(functions)}" + (", as far as could be told" if guessed else "") + f". Of its libraries: {others}.\n\n"
		"## The functions, each after those it uses\n\n"
		+ "\n".join(
			f"{number}. {f.name}, {f.instructions} instructions, in functions/{number:03d}.txt" + (f". Texts: {'; '.join(json.dumps(text, ensure_ascii=False) for text in f.texts[:4])}" if f.texts else "")
			for number, f in enumerate(functions, 1)) + "\n")


def folderName(path):
	return re.sub(r"[^\w.-]+", "-", os.path.basename(path)).strip("-.") + "-taken-apart"


# --- What Goose is asked ---

def rewriteTask(name, folder, wanted, count, dotnet=False):
	"""What Goose is handed to write the program again. No example: a small model copies one."""
	return (
		f"Write the program {name} again in {wanted}, so that it does the same as the old one. "
		+ (f"Its source, turned back into C#, is in {folder}/source. " if dotnet else
			f"The old program was taken apart: read {folder}/OVERVIEW.md first. It lists {count} functions in the order to work in, each in a file of its own in {folder}/functions "
			"with the C a tool made of it, its assembly and what its tables hold. Names such as FUN_140001000 are the tool's; give each function a name that says what it does. "
			"Where the C is unclear, the assembly is right. ")
		+ "Work on one function at a time: read its file, write it, go on to the next. Functions that come from the language's own library, such as printing and "
		f"turning text into a number, are replaced by what {wanted} has for that. Write no test that only repeats what you believe. "
		"When the whole program is there, use the tool compare_with_original with the command that runs yours and with different words after it, for every way the program can be "
		"used and for wrong use too. Correct what differs and compare again. At the end say what the program does, and how many comparisons were the same.")


# --- The new program held against the old one ---

class Compared:
	"""Every comparison of a task, counted by plain code: what a model says about its own work is no proof."""

	def __init__(self):
		self.last = {}

	def add(self, arguments, given, same):
		self.last[json.dumps([list(arguments), given])] = bool(same)

	def text(self, name):
		if not self.last:
			return f"The new program was not compared with {name}, so whether it does the same is not shown."
		same = sum(self.last.values())
		return (
			f"VisionClaw ran both programs with {len(self.last)} different input{'' if len(self.last) == 1 else 's'}: "
			+ ("the answers were the same every time. That shows it for these, and not for every input." if same == len(self.last) else f"the answers were the same {same} times and different {len(self.last) - same} times."))


def sameOutput(old, new):
	"""(whether two runs did the same, what differs in words for the model). Line ends and spaces at the end of a line count for nothing."""
	def plain(text):
		return "\n".join(line.rstrip() for line in str(text or "").replace("\r\n", "\n").strip("\n").split("\n"))
	differs = []
	if plain(old.out) != plain(new.out):
		differs.append(f"The old program wrote:\n{plain(old.out)[:1500]}\nYours wrote:\n{plain(new.out)[:1500]}")
	if (old.exit or 0) != (new.exit or 0):
		differs.append(f"The old program ended with the number {old.exit}, yours with {new.exit}.")
	if new.ended:
		differs.append(f"Yours did not end by itself: {new.ended}.")
	return not differs, "\n".join(differs) or "Both did the same."
