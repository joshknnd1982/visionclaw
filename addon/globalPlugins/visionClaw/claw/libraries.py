# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The libraries a program needs that are not on the computer, as plain logic: which ones a Python program imports, what pip says it would install for them, the
one question for all of it, the commands, the list of what was installed, and every sentence.

The owner on 2026-12-24: "If dependenccies, tools, nvda addons, helpers in any programming language or online through github or winget are needed, visionclaw plus
visionclaw code plus goose must ask the user, then go get it and install it". Asked about libraries from the languages' own indexes, he chose "Yes, one question per
task" (docs/PLAN-attach-and-get.md). And the same day: "no matter what the user wants to make, accessibility guidelines must be followed at all times, using all
accessibility tools, libs, dependencies for the platform and programming language used": a library that a window needs to be read by a screen reader counts among
what a task needs. What binds it:
- Plain code finds what is missing, from the program's own source and from the Python that runs it; a model never names a library to install. Goose's model is still
  told to install nothing itself: it imports what the program needs, and VisionClaw sees it.
- One question for everything a task needs, asked every time, whatever the settings say. Every fact in it is read at that moment from pip's own look at pypi.org
  (pip install --dry-run --report, which installs nothing): each library with its version, what its makers say of it, its licence, and everything that comes along
  with it; and that nobody at VisionClaw checked any of it.
- Only files from pypi.org's own server for files, each with a SHA-256, and only ready-made packages (--only-binary :all:), so that nothing of a library is built or
  run while it is installed. Exactly the versions that were asked about are installed (each pinned, --no-deps).
- Everything installed is written to tools.json and removed in words.

pip was read in its own documentation on 2026-12-24 (pip.pypa.io: pip install, the installation report), and its report was read once for real on the owner's
computer that day (pip 26.3.1; nothing was installed). PyPI says of itself that the name a program imports need not be the name of the project that brings it
(packaging.python.org, "Distribution package vs. import package"): so a name is only looked up, and the user is told what was found under it.

Only Python for now: the tools of the other indexes (npm, NuGet, Go) are not on the owner's computer, so their commands could not be tried, and nothing untried is
run for a user. No NVDA imports."""
import ast
import json
import re

from . import shapes, toolpacks

PREFIX, ROUTE = "pypi:", "pip"
FILES_HOST = "files.pythonhosted.org"
LOOK_SECONDS, INSTALL_SECONDS, REMOVE_SECONDS = 180, 1200, 300
MAX_LIBRARIES = 12
YES, NO = "Yes, install", "No"

# What a program imports where its project at pypi.org is called otherwise. Each was read on pypi.org; the other way round it is goosehints._IMPORTED.
_PROJECT = {
	"wx": "wxPython", "pil": "pillow", "bs4": "beautifulsoup4", "yaml": "PyYAML", "cv2": "opencv-python", "sklearn": "scikit-learn", "dateutil": "python-dateutil", "docx": "python-docx",
	"serial": "pyserial", "accessible_output2": "accessible-output2", "crypto": "pycryptodome", "win32api": "pywin32", "win32con": "pywin32", "win32gui": "pywin32", "win32com": "pywin32",
	"pythoncom": "pywin32", "fitz": "PyMuPDF"}
_NAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,80}[A-Za-z0-9])?$")
# What a library that lets a screen reader read a Python window is, by the toolkit: wxPython's windows are read through Windows' own interfaces.
FOR_ACCESS = {"python": ("wx",)}
# Asks the Python that runs a program which of some modules it has: its own library and what is installed. A top-level module is looked up, never imported.
# Or a project of that name that is installed: the user may name one that is imported under another name.
PROBE = (
	"import importlib.metadata as m, importlib.util as u, json, sys\ndef has(n):\n\ttry:\n\t\treturn bool(m.version(n))\n\texcept Exception:\n\t\treturn False\n"
	"print(json.dumps({n: bool(n in sys.stdlib_module_names or u.find_spec(n) is not None or has(n)) for n in sys.argv[1:]}))")


def projectOf(name):
	"""The project at pypi.org that an imported name is looked up under."""
	return _PROJECT.get(str(name).lower(), str(name))


# --- A library the user's own words name ---

_IMPORT = {"pillow": "PIL", "pil": "PIL", "pycryptodome": "Crypto", "pywin32": "win32api", "wxpython": "wx", **{project.lower(): name for name, project in _PROJECT.items() if project not in ("pillow", "pycryptodome", "pywin32", "wxPython")}}
_KINDS = r"(?:librar(?:y|ies)|modules?|packages?)"
_USES = r"\b(?:use|uses|using|with|importing|imports?|(?:based|built) on|by means of|through)\s+"
_ONE = r"[\"'\u201c]?(?P<{0}>[A-Za-z][\w.-]*[\w])[\"'\u201d]?"
_AFTER = re.compile(rf"{_USES}(?:(?P<article>the|an?|these|those|this)\s+)?(?:python(?:'s)?\s+)?{_KINDS}\s+(?P<called>(?:that is |which is )?(?:called|named)\s+)?(?P<names>[^;:!?\n]+)", re.IGNORECASE)
_BEFORE = re.compile(rf"{_USES}(?:the\s+)?(?:python\s+)?{_ONE.format('name')}\s+(?:python\s+)?{_KINDS}\b", re.IGNORECASE)
# Words that stand beside "library", "module" or "package" and name none for Python.
_NO_NAME = frozenset(
	"a all also an and another any as at audio available be best book books built by care city class code delivery digital external extra following food for from full game gift give good help here if in instead into is it its just large local main "
	"many media modern movie music my national new no not of on one only or other our own parcel photo photos picture pictures proper public python python's record records right same school small software some song songs sound standard steam "
	"such suitable that the their them there these third-party this those to tour until update video what when where which while who without you your".split())


def importOf(name):
	"""What a project at pypi.org is imported as."""
	return _IMPORT.get(str(name).lower(), str(name).replace("-", "_"))


def named(words):
	"""The Python libraries the user's own words ask a program to use, as they are imported: "use the library holidays", "with the pandas library". Such a one is asked about before anything is written: then the model tries
	its program with the library itself, and a no is known in time. Found inside NVDA (2026-12-24): asked about afterwards, the model wrote a stand-in for it first, thought for a minute and a half about what it
	could not try, and after the no had to write the program again."""
	text, found = str(words or ""), []
	for hit in _AFTER.finditer(text):
		if str(hit.group("article") or "").lower() in ("a", "an") and not hit.group("called"):
			continue  # "with a library of jokes", "uses a library to read files"
		for part in re.split(r"\s*(?:,|&|\band\b)\s*", hit.group("names")):
			one = re.match(_ONE.format("one"), part.strip())
			if not one or one.group("one").lower() in _NO_NAME:
				break
			found.append(one.group("one"))
			if part.strip()[one.end():].strip(" .\"'\u201d") or not re.match(r"(?i).*\b(?:libraries|modules|packages)\s", hit.group(0)[:hit.start("names") - hit.start()]):
				break  # what comes after a name in its own part is no list of names any more
	found += [hit.group("name") for hit in _BEFORE.finditer(text) if hit.group("name").lower() not in _NO_NAME]
	return list(dict.fromkeys(importOf(name) for name in found if valid(name)))[:MAX_LIBRARIES]


def asIs(names):
	"""What Goose is told where the libraries the words name are here."""
	return f"The {'library' if len(names) == 1 else 'libraries'} {_listed(names)} the person asked for {'is' if len(names) == 1 else 'are'} on this computer now: import {'it' if len(names) == 1 else 'them'} as usual, and try the program with {'it' if len(names) == 1 else 'them'}."


def without(names):
	"""What Goose is told where they are not here and do not come."""
	it = "it" if len(names) == 1 else "them"
	return (
		f"The {'library' if len(names) == 1 else 'libraries'} {_listed(names)} {'is' if len(names) == 1 else 'are'} not on this computer and will not be installed. This counts more than the words above. Write the program without "
		f"{it}, never import {it}, make no stand-in for {it}, and use only what comes with Python and what is on this computer.")


def wrote(names):
	"""The same for the user, at the end."""
	return f"It was written without the {'library' if len(names) == 1 else 'libraries'} {_listed(names)}, which {'is' if len(names) == 1 else 'are'} not on this computer."


def asked(names):
	return f"You asked for the {'library' if len(names) == 1 else 'libraries'} {_listed(projectOf(name) for name in names)}, and {'it is' if len(names) == 1 else 'they are'} not on this computer."


# Which of a program's libraries PyInstaller knows nothing special about: of those everything goes into the finished file. holidays loads each country only when it is asked for, which nobody sees who reads its imports.
UNKNOWN_TO_PYINSTALLER = (
	"import importlib.util as u, json, os, sys\nhooks = set()\nfor n, sub in (('PyInstaller', 'hooks'), ('_pyinstaller_hooks_contrib', 'stdhooks')):\n\ts = u.find_spec(n)\n\tfor at in (s.submodule_search_locations or ()) if s else ():\n"
	"\t\tif os.path.isdir(os.path.join(at, sub)):\n\t\t\thooks |= {f[5:-3] for f in os.listdir(os.path.join(at, sub)) if f.startswith('hook-')}\nfound = []\nfor n in sys.argv[1:]:\n\ts = u.find_spec(n) if n not in sys.stdlib_module_names else None\n"
	"\tif s and s.submodule_search_locations and n not in hooks:\n\t\tfound.append(n)\nprint(json.dumps(found))")
# wxPython is read whole from the imports, and all of it would make every program a hundred megabytes larger.
WHOLE_ALREADY = ("wx",)


def valid(name):
	return bool(_NAME.match(str(name or "")))


_GIVES_WAY = ("ImportError", "ModuleNotFoundError", "Exception", "BaseException")


def imported(texts, optional=False):
	"""The modules a Python program needs, from its source: {top-level name}. texts: {file name: source}. optional: also what it only uses where it is there. Not what is imported inside a try that catches a missing
	module (the program goes on without it), not a relative import, and not the project's own files: those beside the file that imports, and those in the project's folder itself.
	A file of a library's name in another folder is not the library: inside NVDA (2026-12-24) Qwen4 35B A3B made a stand-in, stubtest\\holidays.py, to try its program without the real one."""
	files = {str(name).replace("\\", "/"): str(text) for name, text in texts.items()}
	# Where a program in the project's folder itself says where its modules are, each file of the project may be one.
	anywhere = any("/" not in name and re.search(r"\bsys\.path\b", text) for name, text in files.items())

	def ownFor(name):
		own = set()
		for lead in {"", name.rpartition("/")[0] + "/" if "/" in name else ""}:
			own.update(re.sub(r"\.pyw?$", "", other[len(lead):].split("/")[0]) for other in files if other.startswith(lead))
		return own | {re.sub(r"\.pyw?$", "", other.split("/")[-1]) for other in files} if anywhere else own
	found = set()

	def walk(node, spared, own):
		for child in ast.iter_child_nodes(node):
			inside = spared
			if isinstance(node, ast.Try) and child in node.body:
				caught = [getattr(handler.type, "id", None) if not isinstance(handler.type, ast.Tuple) else [getattr(one, "id", None) for one in handler.type.elts] for handler in node.handlers]
				flat = [name for one in caught for name in (one if isinstance(one, list) else [one])]
				inside = spared or not optional and any(name is None or name in _GIVES_WAY for name in flat)
			if not inside:
				if isinstance(child, ast.Import):
					found.update({item.name.split(".")[0] for item in child.names} - own)
				elif isinstance(child, ast.ImportFrom) and child.module and not child.level:
					found.update({child.module.split(".")[0]} - own)
			walk(child, inside, own)
	for name, text in files.items():
		try:
			walk(ast.parse(text), False, ownFor(name))
		except (SyntaxError, ValueError, RecursionError):
			continue
	return {name for name in found if name.isidentifier() and name not in OURS}


# VisionClaw's own parts that it puts into a project (claw/accessible.py): never looked up as a library, also where the file is not there yet.
OURS = ("speech", "gamesound")


def missing(probed):
	"""Of what the Python answered to PROBE, the modules it does not have, in order."""
	try:
		answer = json.loads(str(probed).strip().splitlines()[-1])
	except (ValueError, IndexError):
		return []
	return sorted(name for name, there in answer.items() if not there and valid(projectOf(name)))


def dryArgs(projects):
	"""pip asked what it would install for some projects: nothing is installed, and no package is built or run."""
	return ["-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--dry-run", "--quiet", "--only-binary", ":all:", "--report", "-", *projects]


def _line(text, most=160):
	said = " ".join(re.sub(r"[\x00-\x1f<>`*_#\[\]]", " ", str(text or "")).split())
	return said if len(said) <= most else said[:most].rsplit(" ", 1)[0] + " ..."


def readReport(text):
	"""What pip's report says it would install: [{"name", "version", "asked", "summary", "by", "licence", "url", "sha256"}], what was asked for first. Raises ValueError
	where the text is no report, or a file would come from another server than pypi.org's or has no SHA-256."""
	said = str(text or "")
	data = json.loads(said[said.index("{"):])
	found = []
	for item in data["install"]:
		facts, where = item["metadata"], item["download_info"]
		url, sha256 = str(where.get("url") or ""), str(((where.get("archive_info") or {}).get("hashes") or {}).get("sha256") or "")
		if not re.match(rf"https://{re.escape(FILES_HOST)}/", url) or not re.fullmatch(r"[0-9a-f]{64}", sha256) or not valid(facts.get("name")):
			raise ValueError(f"{facts.get('name')} would not come from pypi.org's own files with a checksum")
		licence = str(facts.get("license_expression") or "")
		if not licence:
			named = [line.split("::")[-1].strip() for line in facts.get("classifier") or () if str(line).startswith("License ::")]
			licence = named[0] if named else _line(str(facts.get("license") or "").splitlines()[0] if facts.get("license") else "", 40)
		by = str(facts.get("author") or facts.get("maintainer") or "") or re.sub(r"\s*<[^>]*>", "", str(facts.get("author_email") or facts.get("maintainer_email") or ""))
		found.append({
			"name": str(facts["name"]), "version": str(facts["version"]), "asked": bool(item.get("requested")), "summary": shapes.told(facts.get("summary"), 160)[0], "by": _line(by, 60),
			"licence": _line(licence, 60), "url": url, "sha256": sha256})
	found.sort(key=lambda one: (not one["asked"], one["name"].lower()))
	return found


def lookFailed(said, projects):
	"""Why pip could not say what it would install, as a sentence."""
	text = str(said or "")
	named = re.search(r"(?:No matching distribution found for|Could not find a version that satisfies the requirement)\s+([A-Za-z0-9._-]+)", text)
	if named:
		return f"pypi.org has no library called {named.group(1)} that fits this computer's Python as a ready-made package, so it cannot be installed this way."
	if re.search(r"(?i)connection|timed out|temporary failure|getaddrinfo|ssl", text):
		return "pypi.org could not be reached, so nothing was looked up or installed."
	return f"pip could not say what it would install for {_listed(projects)}, so nothing was installed."


def _listed(names):
	names = list(names)
	return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def question(python, found, imports=(), why=""):
	"""The one question for everything a task needs. found: readReport's answer. imports: {what the program imports: the project it was looked up under}, where they
	differ. why: what it is for, where it is not the program's own import."""
	asked, along = [one for one in found if one["asked"]], [one for one in found if not one["asked"]]
	many = len(asked) != 1
	parts = [
		why or f"This program needs {'libraries' if many else 'a library'} for Python that {'are' if many else 'is'} not on this computer.",
		f"Install {'them' if many or along else 'it'} now? " + ("These are" if many else "It is") + ":"]
	for one in asked:
		under = next((f" (the program imports {name})" for name, project in dict(imports).items() if project.lower().replace("_", "-") == one["name"].lower().replace("_", "-") and name.lower() != one["name"].lower()), "")
		parts.append(
			f"{one['name']}{under}, version {one['version']}" + (f", by {one['by']}" if one["by"] else "") + (f", licence {one['licence']}" if one["licence"] else ", no licence stated")
			+ (f": {one['summary']}" if one["summary"] else "") + ("" if one["summary"].endswith((".", "!", "?")) else ".")
			# What makes the program work with a screen reader counts among what it needs, and is said to be that.
			+ (" A screen reader reads the program's window through it." if one["name"].lower().replace("_", "-") in {projectOf(name).lower() for name in FOR_ACCESS["python"]} else ""))
	if along:
		parts.append(f"With {'them come' if many else 'it comes'} what {'they need' if many else 'it needs'}: " + ", ".join(f"{one['name']} {one['version']}" for one in along) + ".")
	parts.append(
		"pip downloads them from pypi.org as ready-made packages and compares each with its SHA-256: that shows that a file arrived whole, and not what it does. "
		"Nothing of them is built or run while they are installed. Nobody at VisionClaw has checked these libraries or what they do; a library runs as part of the program that uses it.")
	parts.append(f"They go into the Python at {python}. To remove {'it' if not many else 'one'} later with everything that came along, say: remove the library {asked[0]['name'] if asked else found[0]['name']}.")
	return " ".join(parts)


def choices(found):
	return [YES + (" them" if len(found) != 1 else " it"), NO]


def installArgs(found):
	"""Exactly what was asked about, each pinned, and nothing else: no package is built, and pip looks up nothing more."""
	return ["-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--only-binary", ":all:", "--no-deps", *[f"{one['name']}=={one['version']}" for one in found]]


def removeArgs(*names):
	return ["-m", "pip", "uninstall", "--disable-pip-version-check", "--yes", *names]


def lacking(names):
	"""Told where what a program imports is not here and was not installed: to Goose's model, which then writes it another way, and to the user."""
	names = list(names)
	return (
		f"The program imports {_listed(names)}, which {'is' if len(names) == 1 else 'are'} not on this computer and {'was' if len(names) == 1 else 'were'} not installed, so it cannot run as it is written. "
		f"Write it without {'it' if len(names) == 1 else 'them'}: use only what comes with Python and what is on this computer."
		+ (" A window is then not possible in a way a screen reader can read: make a console program, or one web page that opens in the browser, and never use tkinter, pygame or turtle." if "wx" in names else ""))


def installedText(found, python):
	asked = [one for one in found if one["asked"]]
	named = _listed(one["name"] + " " + one["version"] for one in asked)
	return (
		f"VisionClaw installed {named}" + (f", and {len(found) - len(asked)} more that came along" if len(found) > len(asked) else "")
		+ f", into the Python at {python}. To remove {'it' if len(asked) == 1 else 'one'} again with everything that came along, say: remove the library {(asked or found)[0]['name']}.")


LOOKING = "Looking on pypi.org for what the program needs. Nothing is installed before you are asked."
SAID_NO = "You said no, so no library was installed."

_REMOVES = re.compile(r"^(?:please\s+)?(?:remove|uninstall|delete|get rid of)\s+(?:the\s+)?(?:python\s+)?(?:librar(?:y|ies)|package|module)s?\s+(?:called\s+|named\s+)?([A-Za-z0-9][A-Za-z0-9._-]{0,80})$", re.IGNORECASE)
_LISTS = re.compile(r"^(?:which|what)\s+(?:python\s+)?(?:librar(?:y|ies)|packages?)\s+(?:did|have)\s+(?:you|visionclaw)\s+(?:install(?:ed)?|download(?:ed)?|g[eo]t(?:ten)?)$", re.IGNORECASE)


def wish(text):
	"""What the user's words ask about libraries VisionClaw installed: {"job": remove_tool, "library": name} or {"job": tools_info, "libraries": True}; else None."""
	said = " ".join(str(text or "").split()).rstrip(" .!?")
	found = _REMOVES.match(said)
	if found and found.group(1).lower() not in _NO_NAME and found.group(1).lower() not in ("folder", "file", "card", "window", "add-on", "page", "leaflet"):
		return {"job": toolpacks.REMOVE_TOOL, "library": found.group(1), "tool": found.group(1), "tools": [], "pack": False, "all": False, "update": False, "guess": False}
	if _LISTS.match(said):
		return {"job": toolpacks.TOOLS_INFO, "libraries": True, "tool": "", "tools": [], "pack": False, "all": False, "update": False, "guess": False}
	return None


def usedBy(texts, items):
	"""Of the Items that go, the names of those a program's source imports. texts: {file name: source}."""
	names = imported(texts, optional=True)
	return [item.name for item in items if importOf(item.name) in names or item.name.replace("-", "_") in names]


class Shelf:
	"""The libraries VisionClaw installed with pip on one computer, in the list tools.json (toolpacks.Tools)."""

	def __init__(self, tools):
		self.tools = tools

	def ours(self):
		seen, found = set(), []
		for entry in reversed(self.tools.data()["tools"]):
			ident = str(entry.get("id") or "")
			if ident.startswith(PREFIX) and ident not in seen:
				seen.add(ident)
				if entry.get("state") == toolpacks.INSTALLED:
					found.insert(0, entry)
		return found

	def oursOf(self, name):
		low = str(name or "").lower().replace("_", "-")
		# By the project's name at pypi.org, or by the name a program imports it with.
		wanted = {low, projectOf(low).lower().replace("_", "-")}
		return next((entry for entry in self.ours() if str(entry.get("name", "")).lower().replace("_", "-") in wanted), None)

	def record(self, found, python, request=""):
		"""Write what was installed, each library an entry of its own."""
		for one in found:
			self.tools.data()["tools"].append({
				"id": PREFIX + one["name"].lower() + "|" + python.lower(), "name": one["name"], "version": one["version"], "route": ROUTE, "source": "pypi.org", "python": python,
				"when": self.tools.today(), "request": request, "commands": [], "along": not one["asked"], "sha256": one["sha256"], "state": toolpacks.INSTALLED})
		self.tools.save()

	def removed(self, entry):
		entry["state"], entry["removed"] = toolpacks.REMOVED, self.tools.today()
		self.tools.save()

	def infoText(self):
		lines = []
		ours = self.ours()
		if ours:
			asked = [entry for entry in ours if not entry.get("along")]
			lines.append(
				"VisionClaw installed these libraries for Python with pip, from pypi.org: " + "; ".join(f"{entry['name']} {entry.get('version')}, on {entry.get('when')}" for entry in asked)
				+ (f"; and {len(ours) - len(asked)} that came along with them" if len(ours) > len(asked) else "") + "."
				+ (f" To remove one with everything that came along with it, say: remove the library {(asked or ours)[0]['name']}." if len(asked) != 1 else "") + " To remove all of them, say: remove the libraries. VisionClaw asks once and names everything that goes.")
		lines.append(
			"Where a Python program that is written for you needs a library that is not on this computer, VisionClaw asks once, with everything it needs named, and installs it with pip after a yes.")
		return "\n".join(lines)
