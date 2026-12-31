# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - command-line tools the user asks for, got through Nix, the package manager of NixOS, where Windows
# has winget (claw/anytool.py); and the tools that take a program apart (claw/revtools.py), which come the same way.
#
# As on Windows: one question each time, whatever the settings say, with what the list of packages says of the tool, how
# much is downloaded and how to remove it; the version that was asked about is the one installed; Nix is run by its full
# path with a list of arguments and no shell; everything installed is in tools.json, and only that is ever removed. A tool
# goes into the profile of the user alone (`nix profile add`), which needs no password and changes nothing of the system.
#
# Read in the manual of Nix 2.3x (nix profile add, remove and list, nix flake metadata, nix eval, nix build --dry-run, nix
# search) and in nixpkgs. No Linda dependencies but what is handed in.

import json
import os
import re

from ..claw import anytool, host, psalike, revtools, toolpacks

NIX = "nix"
LIST = "nixpkgs"
_FEATURES = ["--extra-experimental-features", "nix-command flakes"]
ASK_SECONDS, SEARCH_SECONDS, INSTALL_SECONDS, REMOVE_SECONDS = 300, 300, 3600, 180
_ATTR = re.compile(r"[A-Za-z_][\w'+-]*(?:\.[A-Za-z_][\w'+-]*)*\Z")
NO_NIX = "Nix, the package manager of NixOS, is not on this computer, and it is the only way VisionClaw installs a tool on Linux. Nothing was downloaded."

# What the packages are called there: by the name winget has for the same tool, and by the command where the package is called otherwise.
_BY_SOURCE = {
	"Google.PlatformTools": "android-tools", "Genymobile.scrcpy": "scrcpy", "yt-dlp.yt-dlp": "yt-dlp", "eSpeak-NG.eSpeak-NG": "espeak-ng", "MediaArea.MediaInfo": "mediainfo",
	"OpenJS.NodeJS.LTS": "nodejs", "Microsoft.OpenJDK.21": "jdk21", "GoLang.Go": "go", "Microsoft.DotNet.SDK.10": "dotnet-sdk_10", "Rustlang.Rustup": "cargo", "MartinStorsjo.LLVM-MinGW.UCRT": "clang",
	"JohnMacFarlane.Pandoc": "pandoc", "UB-Mannheim.TesseractOCR": "tesseract", "QPDF.QPDF": "qpdf", "OliverBetz.ExifTool": "exiftool", "7zip.7zip": "p7zip",
	"BurntSushi.ripgrep.MSVC": "ripgrep", "jqlang.jq": "jq", "SQLite.SQLite": "sqlite", "Rclone.Rclone": "rclone", "Git.Git": "git", "GitHub.cli": "gh",
}
_BY_COMMAND = {
	"grep": "gnugrep", "sed": "gnused", "awk": "gawk", "gawk": "gawk", "tar": "gnutar", "find": "findutils", "xargs": "findutils", "make": "gnumake", "patch": "gnupatch", "dig": "dnsutils",
	"nslookup": "dnsutils", "convert": "imagemagick", "magick": "imagemagick", "ssh": "openssh", "scp": "openssh", "ps": "procps", "top": "procps", "node": "nodejs", "npm": "nodejs",
	"npx": "nodejs", "java": "jdk", "javac": "jdk", "dotnet": "dotnet-sdk", "clang++": "clang", "rustc": "cargo", "goose": "goose-cli", "python": "python3", "ffprobe": "ffmpeg",
	"7z": "p7zip", "rg": "ripgrep", "sqlite3": "sqlite", "adb": "android-tools", "fastboot": "android-tools", "http": "httpie", "pdftotext": "poppler-utils", "pdftoppm": "poppler-utils",
	"whois": "whois", "traceroute": "traceroute", "netstat": "nettools", "ifconfig": "nettools", "ip": "iproute2", "fd": "fd", "bat": "bat", "lame": "lame", "sox": "sox",
}
# What has to come with a package for it to be of use: a program in Rust is finished by a C compiler.
_WITH = {"cargo": (("rustc", "rustc"), ("clang", "cc"))}
_COREUTILS = frozenset(toolpacks.COMMANDS)
_LINE = re.compile(r"\bcli\b|\bcommand[- ]line\b|\bterminal\b|\bconsole\b|\btools?\b|\butilit(?:y|ies)\b|\bconverter\b|\bcompiler\b|\binterpreter\b|\bdownloader\b|\bprocessor\b", re.IGNORECASE)

# What is asked of a package, as one JSON object. Fixed text: nothing of the user's or a model's is put into it.
_FACTS = """p: let m = p.meta or {}; l = m.license or []; ls = if builtins.isList l then l else [ l ]; in {
  name = p.pname or p.name or ""; version = p.version or ""; about = m.description or "";
  homepage = if builtins.isList (m.homepage or "") then builtins.head m.homepage else m.homepage or "";
  licence = builtins.concatStringsSep ", " (map (x: if builtins.isString x then x else x.fullName or x.shortName or "one without a name") ls);
  unfree = m.unfree or false; broken = m.broken or false; insecure = (m.knownVulnerabilities or []) != [];
  main = m.mainProgram or ""; }"""


class NixError(Exception):
	"""Nix gave no answer. The text says why, for the user."""


def attrOf(name, tool=None):
	"""What a tool is called in nixpkgs, or "" where the name can be none."""
	if tool is not None and tool.source in _BY_SOURCE:
		return _BY_SOURCE[tool.source]
	low = str(tool.commands[0] if tool is not None and tool.commands else name or "").strip()
	if anytool.isIdent(low):
		low = low.split(".")[-1]  # winget's name for it, as in jqlang.jq
	found = _BY_COMMAND.get(low.lower()) or ("coreutils" if low.lower() in _COREUTILS else low.lower())
	return found if _ATTR.match(found) else ""


def _last(done):
	"""What Nix wrote last that says something."""
	lines = [" ".join(line.split()) for line in str(getattr(done, "err", "") or "").splitlines()]
	errors = [line for line in lines if line.startswith("error:") and len(line) > 8]
	found = errors[-1][6:].strip() if errors else next((line for line in reversed(lines) if re.search(r"[A-Za-z]{3}", line)), "")
	return re.sub(r"\x1b\[[0-9;]*m", "", found)[:300]


class Nix:
	"""run(path, arguments, cancel=, timeout=): psrun.native."""

	def __init__(self, run):
		self.run = run
		self._locked = ""

	def path(self):
		return host.program(NIX)

	def ask(self, arguments, cancel=None, seconds=ASK_SECONDS):
		path = self.path()
		if not path or self.run is None:
			raise NixError(NO_NIX)
		return self.run(path, _FEATURES + list(arguments), cancel=cancel, timeout=seconds)

	def _json(self, arguments, cancel=None, seconds=ASK_SECONDS):
		done = self.ask(arguments, cancel, seconds)
		if getattr(done, "exit", 1) != 0 or getattr(done, "ended", ""):
			raise NixError({"stopped": "You stopped it.", "timeout": "Nix did not answer in time."}.get(getattr(done, "ended", ""), "") or _last(done) or "Nix gave no answer.")
		try:
			return json.loads(done.out)
		except ValueError:
			raise NixError("What Nix answered could not be read.")

	def locked(self, cancel=None):
		"""The list of packages exactly as it is now, so that what is asked about is what is installed. Goes online where the system has none of its own."""
		if not self._locked:
			found = self._json(["flake", "metadata", LIST, "--json"], cancel)
			self._locked = str(found.get("url") or found.get("lockedUrl") or LIST)
		return self._locked

	def facts(self, attr, cancel=None):
		"""What nixpkgs says of a package, in the form of anytool.readShow with "ref", "download", "unpacked" and "built"; None where it has none of that name."""
		if not _ATTR.match(attr or ""):
			return None
		ref = f"{self.locked(cancel)}#{attr}"
		more = [name for name, command in _WITH.get(attr, ()) if not host.program(command)]
		try:
			said = self._json(["eval", "--json", ref, "--apply", _FACTS], cancel)
		except NixError as e:
			if re.search(r"does not provide attribute|attribute '[^']*' (?:missing|in selection path)|is not a derivation", str(e)):
				return None
			raise
		if not said.get("name") or not said.get("version"):
			return None
		found = {
			"id": attr, "name": said["name"], "version": str(said["version"]), "publisher": "", "licence": str(said.get("licence") or ""), "homepage": str(said.get("homepage") or ""),
			"about": str(said.get("about") or ""), "type": "nix", "url": "", "sha256": "", "brings": more, "refs": [ref] + [f"{self.locked()}#{name}" for name in more], "main": str(said.get("main") or ""),
			"unfree": bool(said.get("unfree")), "broken": bool(said.get("broken")), "insecure": bool(said.get("insecure")), "download": 0.0, "unpacked": 0.0, "built": 0}
		found["line"] = _LINE.search(found["about"]) is not None
		if not (found["unfree"] or found["broken"] or found["insecure"]):
			done = self.ask(["build", "--dry-run", "--no-link", *found["refs"]], cancel)
			if getattr(done, "exit", 1) != 0:
				raise NixError(_last(done) or "Nix could not say what it would download.")
			found.update(readDry(done.err))
		return found

	def search(self, name, cancel=None):
		"""The packages whose name or description has these words, those called so first: anytool.readSearch's rows."""
		found = self._json(["search", self.locked(cancel), re.sub(r"([^\w\s-])", r"\\\1", str(name)), "--json"], cancel, SEARCH_SECONDS)
		rows = [{"id": key.split(".", 2)[-1], "name": str(entry.get("pname") or key), "version": str(entry.get("version") or ""), "match": ""} for key, entry in (found or {}).items()]
		low = str(name).lower()
		return sorted((row for row in rows if _ATTR.match(row["id"])), key=lambda row: (low not in (row["id"].lower(), row["name"].lower()), "." in row["id"], low not in row["name"].lower(), len(row["id"])))

	def elements(self, cancel=None):
		"""What is in the user's profile: {name: {"storePaths": [...], ...}}."""
		found = self._json(["profile", "list", "--json"], cancel).get("elements")
		return found if isinstance(found, dict) else {str(number): one for number, one in enumerate(found or ())}

	def add(self, refs, cancel=None):
		"""Install packages. (their names in the profile, the folders they are in). Raises NixError."""
		before = self.elements(cancel)
		done = self.ask(["profile", "add", *refs], cancel, INSTALL_SECONDS)
		if getattr(done, "exit", 1) != 0 and re.search(r"'?add'? is not a recognised command|unrecognised", str(done.err)):
			done = self.ask(["profile", "install", *refs], cancel, INSTALL_SECONDS)  # its name until Nix 2.31
		if getattr(done, "ended", "") or getattr(done, "exit", 1) != 0:
			raise NixError({"stopped": "You stopped it.", "timeout": "It did not finish in time and was ended."}.get(getattr(done, "ended", ""), "") or _last(done) or "Nix did not say why.")
		after = self.elements()
		names = [one for one in after if one not in before]
		return names, [path for name in names for path in after[name].get("storePaths") or ()]

	def remove(self, names, cancel=None):
		there = [name for name in names if name in self.elements(cancel)]
		if not there:
			return
		done = self.ask(["profile", "remove", *there], cancel, REMOVE_SECONDS)
		if set(there) & set(self.elements()):
			raise NixError(_last(done) or "It is still in your profile.")


def readDry(text):
	"""How much `nix build --dry-run` says is downloaded and unpacked, in MiB, and how many parts are built on this computer."""
	size = re.search(r"\(([\d.]+) ([KMG])iB download, ([\d.]+) ([KMG])iB unpacked\)", str(text or ""))
	times = {"K": 1 / 1024, "M": 1.0, "G": 1024.0}
	built = re.search(r"these (\d+) derivations will be built|(this derivation) will be built", str(text or ""))
	return {
		"download": float(size.group(1)) * times[size.group(2)] if size else 0.0, "unpacked": float(size.group(3)) * times[size.group(4)] if size else 0.0,
		"built": 0 if built is None else int(built.group(1) or 1)}


def sizes(facts):
	"""How much comes, as a part of a sentence."""
	parts = []
	if facts["download"] or facts["unpacked"]:
		parts.append(f"{max(1, round(facts['download']))} MB to download and {max(1, round(facts['unpacked']))} MB on the drive")
	if facts["built"]:
		parts.append(f"{facts['built']} {'part' if facts['built'] == 1 else 'parts'} of it built on this computer, which can take long")
	return ", and ".join(parts) or "nothing to download, because all of it is on this computer already"


def question(facts, tool=None, why="", old=""):
	"""What is asked before a tool is installed or updated: as anytool.question, with what Nix says."""
	name = tool.name if tool is not None else facts["name"]
	what = (anytool._WHY.get(tool.source) or f"It is there to {tool.what}.") if tool is not None else ""
	lines = [
		(why + " " if why else "") + (f"Update {name} from version {old} to {facts['version']}?" if old else f"Install {name}, version {facts['version']}?") + (" " + what if what else ""),
		("" if tool is not None else "VisionClaw's makers have not checked this tool; all that is known of it is what nixpkgs, the list of NixOS's packages, says. "
			+ (f"There it is described so: {anytool._begin(facts['about']).rstrip('.')}. " if facts["about"] else ""))
		+ (f"Its website is {anytool._site(facts['homepage'])}, and " if facts["homepage"] else "") + (f"its licence is {facts['licence']}." if facts["licence"] else "the list names no licence."),
		f"Nix, the package manager of NixOS, gets it from the servers its settings name, and checks the signature: {sizes(facts)}. That shows where it comes from, and not what it does.",
		f"With it {'comes' if len(facts['brings']) == 1 else 'come'} {' and '.join(facts['brings'])}, which it needs." if facts["brings"] else "",
		"It goes into your own profile: no password is needed, and nothing of the system or of other users is changed.",
	]
	if tool is not None and tool.online:
		lines.append(tool.online)
	lines.append(f"To remove it again, say: remove {called(facts, tool)}.")
	text = "\n".join(" ".join(line.split()) for line in lines if line)
	return text.replace("\nits licence", "\nIts licence").replace("\nthe list names", "\nThe list names")


def called(facts, tool=None):
	return tool.commands[0] if tool is not None else facts.get("main") or facts["id"].split(".")[-1]


def commandsIn(folders):
	"""What a package brought to type, from its folders bin."""
	found = []
	for folder in folders:
		try:
			found += [name for name in sorted(os.listdir(os.path.join(folder, "bin"))) if not name.startswith(".") and os.access(os.path.join(folder, "bin", name), os.X_OK)]
		except OSError:
			continue
	return list(dict.fromkeys(found))


class Shelf(anytool.Shelf):
	"""The tools that came through Nix. The names of the functions are those of the shelf for winget."""

	def __init__(self, tools):
		super().__init__(tools)
		self.nix = Nix(tools.run)

	def facts(self, ident, cancel=None):
		return self.nix.facts(ident, cancel)

	def search(self, name, cancel=None):
		return self.nix.search(name, cancel)

	def find(self, name, tool=None):
		bare = psalike._bare(name)
		if not anytool.mayBe(bare):
			return None
		from ..claw import gittool
		return next((path for path in (host.program(one) for one in dict.fromkeys((str(name), bare))) if path), None) or gittool.pathOf(self.tools, bare)

	def install(self, facts, tool=None, request="", cancel=None, update=False):
		name, old = tool.name if tool is not None else facts["name"], self.oursOf(facts["id"]) if update else None
		try:
			if old is not None:
				self.nix.remove(old["elements"], cancel)
			elements, folders = self.nix.add(facts["refs"], cancel)
		except NixError as e:
			if old is not None:
				try:
					old["elements"] = self.nix.add(old["refs"])[0]
				except (NixError, KeyError):
					return False, f"{name} was not updated, and version {old.get('version')} is no longer here. Nix said: {e}"
				self.tools.save()
				return False, f"{name} was not updated; version {old.get('version')} is still here. Nix said: {e}"
			return False, f"{name} was not installed. Nix said: {e}"
		self.tools.forget()
		commands, own = commandsIn(folders), called(facts, tool)
		commands = ([own] if own in commands else []) + [one for one in commands if one != own][:8]
		path = self.find(commands[0], tool) if commands else ""
		self.tools.data()["tools"].append({
			"id": anytool.PREFIX + facts["id"], "name": name, "version": facts["version"], "route": NIX, "source": tool.source if tool is not None else facts["id"], "when": self.tools.today(),
			"request": request, "commands": commands, "path": path or "", "elements": elements, "refs": facts["refs"], "size": round(facts["unpacked"] * 1048576), "state": toolpacks.INSTALLED})
		self.tools.save()
		self.tell()
		if update:
			return True, f"{name} is now version {facts['version']}."
		if not commands:
			return True, f"{name} {facts['version']} is installed, but it brought no command to type."
		return True, anytool.installed(facts, tool, commands, path or "").replace("winget", "Nix")

	def oursOf(self, what):
		found = super().oursOf(what)
		if found is None:
			attr = attrOf(what, anytool.known(what))
			found = next((entry for entry in self.ours() if attr and entry.get("id") == anytool.PREFIX + attr), None)
		return found

	def removeQuestion(self, entry):
		return (
			f"Remove {entry['name']} from this computer? VisionClaw installed it on {entry.get('when', 'an earlier day')}. Nix takes it out of your profile; the room comes free when the system next clears "
			"what nobody uses. You can have it installed again any time.")

	def remove(self, entry, cancel=None):
		try:
			self.nix.remove(entry.get("elements") or [], cancel)
		except NixError as e:
			return False, f"{entry['name']} is still on this computer. {e}"
		self.tools.forget()
		entry["state"], entry["removed"] = toolpacks.REMOVED, self.tools.today()
		self.tools.save()
		self.tell()
		return True, f"{entry['name']} was removed from this computer."

	def infoText(self):
		lines = []
		for entry in self.ours():
			commands = ", ".join(entry.get("commands") or ()) or "none"
			lines.append(
				f"VisionClaw installed {entry['name']}, version {entry.get('version')}, through Nix on {entry.get('when')}" + (f", because you asked: \"{entry['request']}\"" if entry.get("request") else "")
				+ f". What you type: {commands}. " + (f"Last used on {entry['lastUsed']}. " if entry.get("lastUsed") else "") + f"To remove it, say: remove {(entry.get('commands') or [entry['name']])[0]}.")
		if not lines:
			lines.append("VisionClaw has not installed any tool on this computer.")
		free = [tool for tool in anytool.KNOWN if tool.what and not self.find(tool.commands[0], tool)]
		if free:
			lines.append("VisionClaw can install these when you ask, each after a question: " + "; ".join(f"{tool.commands[0]}, to {tool.what}" for tool in free) + ".")
		lines.append("Any other command-line tool that nixpkgs, the list of NixOS's packages, has can be installed too: say install, the words command line tool, and its name. Such a tool was not checked by VisionClaw's makers, and the question says so.")
		return "\n".join(lines)


def _may(facts):
	"""Why Nix would not install a package as it is set up now, or ""."""
	name = facts["name"]
	if facts["unfree"]:
		return f"{name} is not free software (its licence: {facts['licence'] or 'not named'}), and Nix installs such a program only where the settings of the system allow it. Nothing was downloaded."
	if facts["insecure"]:
		return f"{name} has known security holes, so Nix does not install it. Nothing was downloaded."
	return f"The package {name} does not work now, as nixpkgs itself says. Nothing was downloaded." if facts["broken"] else ""


def get(plugin, task, shelf, name, request="", why="", update=False, guess=False, job=None, tool=None):
	"""tooltools.getAny on Linux: the same questions and refusals, with Nix. Returns (the path of its program or None, what is said). tool: what plain code knows of it, where it is none of anytool.KNOWN."""
	from ..claw import scrub
	from ..claw.task import TALK
	from ..claw.tools import ToolError
	tool = tool or anytool.known(name)
	said = tool.name if tool is not None else name
	path, entry = shelf.find(tool.commands[0] if tool is not None else name, tool), shelf.oursOf(name)
	if path and not update:
		return path, anytool.here(said, path)
	if path and entry is None:
		return path, f"{said} is on this computer, at {path}, but VisionClaw did not install it, so VisionClaw does not change it. The system's updates bring a newer one."
	if not shelf.nix.path():
		raise ToolError(NO_NIX)
	task.emit(TALK, f"VisionClaw asks Nix, the package manager of NixOS, about {said}. The first time that can take a few minutes.")
	try:
		attr = attrOf(name, tool)
		facts = shelf.facts(attr, task.cancel) if attr else None
		task.check()
		if facts is None and tool is None:
			rows = shelf.search(name, task.cancel)
			task.check()
			low = str(name).lower()
			sure = [row for row in rows if low in (row["name"].lower(), row["id"].lower())]
			if not rows or guess and not sure:
				raise ToolError(f"nixpkgs, the list of NixOS's packages, knows no tool called {name}, so nothing was downloaded. To look for it yourself, say: search the web for {name} download.")
			row = sure[0] if len(sure) == 1 else None
			if row is None:
				shown = (sure or rows)[:anytool.MAX_OFFERED]
				index = plugin.clawAsk(
					f"nixpkgs has {len(sure)} packages called {name}. Which one do you mean?" if sure else f"nixpkgs has no package called {name}. These are near it. Do you mean one of them?",
					[f"{one['name']}, {one['id']}, version {one['version']}" for one in shown] + [anytool.NONE])
				if index is None or not 0 <= index < len(shown):
					return None, "You chose none of them, so nothing was downloaded."
				row = shown[index]
			facts = shelf.facts(row["id"], task.cancel)
	except NixError as e:
		task.check()
		raise ToolError(f"Nix could not say anything about {said}: {str(e).rstrip('.')}. Nothing was downloaded.")
	task.check()
	if facts is None:
		raise ToolError(f"nixpkgs, the list of NixOS's packages, has no package for {said}. Nothing was downloaded.")
	if _may(facts):
		raise ToolError(_may(facts))
	if guess and not facts["line"]:
		raise ToolError(
			f"nixpkgs has {facts['name']}, but nothing in its list says that this is a command-line tool, and VisionClaw installs only those. Nothing was downloaded. In Sona Manager, All Software, you can install "
			f"any program. If it is a command-line tool all the same, say: install the command line tool {called(facts)}.")
	old = str((entry or {}).get("version") or "") if path else ""
	if old and old == facts["version"]:
		return path, f"{said} is up to date: the newest in nixpkgs is version {old}, which is the one that is here."
	free = shelf.tools.system.diskFree("/nix/store")
	if free is not None and free < (toolpacks.NEEDS_FREE_MB + facts["unpacked"]) * 1048576:
		raise ToolError(f"The drive the programs are on has only {toolpacks.megabytes(free)} free, so nothing was downloaded.")
	if plugin.clawAsk(question(facts, tool, why, old), [anytool.UPDATE if old else anytool.YES, anytool.NO]) != 0:
		return None, anytool.SAID_NO
	worked, told = job(said, lambda: shelf.install(facts, tool, scrub.request(request), task.cancel, bool(old)))
	if not worked:
		raise ToolError(told)
	entry = shelf.oursOf(facts["id"]) or {}
	return entry.get("path") or shelf.find(called(facts, tool), tool), told


# --- The tools that take a program apart ---

_APART = {revtools.GHIDRA: ("ghidra",), revtools.JAVA: ("jdk25", "jdk21", "jdk"), revtools.DIE: ("detect-it-easy",), revtools.RIZIN: ("rizin",), revtools.ILSPY: ("ilspycmd",)}
_PROGRAMS = {revtools.GHIDRA: "ghidra", revtools.JAVA: "java", revtools.DIE: "diec", revtools.RIZIN: "rizin", revtools.ILSPY: "ilspycmd"}


class Kit(revtools.Kit):
	"""revtools.Kit, with each tool from nixpkgs in the place of a download from its maker's page."""

	def __init__(self, root, tools, run, fetch, environ=None):
		super().__init__(root, tools, run, fetch, environ)
		self.nix = Nix(run)

	def ours(self, ident):
		found = self.tools.record(ident)
		return bool(found and found.get("state") == toolpacks.INSTALLED and self.find(ident))

	def find(self, ident, cancel=None, need=0):
		path = host.program(_PROGRAMS[ident])
		if not path:
			return ""
		if ident == revtools.JAVA:
			return path if self.javaVersion(path, cancel) >= max(need, 1) else ""
		if ident != revtools.GHIDRA:
			return path
		folder = os.path.dirname(os.path.realpath(path))
		for _above in range(4):
			for home in (folder, os.path.join(folder, "lib", "ghidra")):
				if os.path.isfile(os.path.join(home, revtools.CATALOG[ident]["program"])):
					return home
			folder = os.path.dirname(folder)
		return ""

	def get(self, ident, request="", say=None, cancel=None):
		entry = revtools.CATALOG[ident]
		if say is not None:
			say(f"Nix downloads {entry['name']}")
		facts = None
		try:
			for attr in _APART[ident]:
				facts = facts or self.nix.facts(attr, cancel)
			if facts is None:
				raise ValueError(f"nixpkgs has no {entry['name']}")
			if _may(facts):
				raise ValueError(_may(facts))
			elements, _folders = self.nix.add(facts["refs"], cancel)
		except NixError as e:
			raise OSError(str(e))
		self._java.clear()
		data = self.tools.data()
		data["tools"] = [item for item in data["tools"] if item.get("id") != ident]
		data["tools"].append({
			"id": ident, "name": entry["name"], "version": facts["version"], "route": NIX, "source": facts["id"], "when": self.tools.today(), "request": request,
			"size": round(facts["unpacked"] * 1048576), "commands": [], "lastUsed": "", "state": toolpacks.INSTALLED, "elements": elements, "refs": facts["refs"]})
		self.tools.save()

	def remove(self, ident):
		entry, found = revtools.CATALOG[ident], self.tools.record(ident)
		if not self.ours(ident):
			here = self.find(ident)
			return False, (f"{entry['name']} is on this computer, at {here}, but VisionClaw did not put it there, so it does not remove it." if here else f"{entry['name']} is not on this computer.") + " Nothing was removed."
		try:
			self.nix.remove(found.get("elements") or [])
		except NixError as e:
			return False, f"{entry['name']} could not be removed. {e}"
		found["state"], found["removed"] = toolpacks.REMOVED, self.tools.today()
		self.tools.save()
		return True, f"{entry['name']} was removed. The room comes free when the system next clears what nobody uses."

	def infoText(self):
		lines = []
		for ident, entry in revtools.CATALOG.items():
			here = self.find(ident)
			if self.ours(ident):
				lines.append(f"{entry['name']} {self.tools.record(ident).get('version')}, installed by VisionClaw through Nix: {entry['what']}. To remove it, say: remove {entry['words'][0]}.")
			elif here:
				lines.append(f"{entry['name'] if ident != revtools.JAVA else 'Java ' + str(self.javaVersion(here))} is on this computer, at {here}: {entry['what']}. VisionClaw did not put it there.")
			else:
				lines.append(f"{entry['name'] if ident != revtools.JAVA else 'Java'} is not here: {entry['what']}. To get it, say: download {entry['words'][0]}.")
		return "For taking programs apart:\n" + "\n".join(lines)


def apartQuestion(idents, here=(), lead=""):
	"""revtools.question: one question for all the tools a request needs."""
	entries = [revtools.CATALOG[ident] for ident in idents]
	name = lambda ident: "Java" if ident == revtools.JAVA else revtools.CATALOG[ident]["name"]  # noqa: E731
	return (
		(lead.rstrip() + " " if lead else "") + (f"{revtools._and([name(ident) for ident in here])} {'is' if len(here) == 1 else 'are'} on this computer already. " if here else "")
		+ f"May VisionClaw download {revtools._and([name(ident) for ident in idents])}? "
		+ " ".join(f"{name(ident)}: {entry['what']}; free, under {entry['licence']}." for ident, entry in zip(idents, entries))
		+ f" Nix, the package manager of NixOS, gets {'it' if len(entries) == 1 else 'them'} as packages, about {revtools.megabytes(sum(entry['size'] for entry in entries))} to download and "
		f"{revtools.megabytes(sum(entry['unpacked'] for entry in entries))} on the drive or more, and checks their signatures. They go into your own profile; nothing of the system is changed. "
		f"To remove {'it' if len(entries) == 1 else 'one'} later, say: remove {entries[0]['words'][0]}.")


# --- What a job of VisionClaw's needs ---

_JOBS = {
	"AgenticAIFoundation.gooseDesktop": anytool.Tool("AgenticAIFoundation.gooseDesktop", "Goose", ("goose",), "write and change programs in a folder of yours, with your own model"),
}


def bring(plugin, task, package, why, job, update=False):
	"""A program that a job of VisionClaw's needs, such as Goose or a language (goosetools.install), after the same question. What is said; raises what a no raises."""
	from ..nvdatools import UserSaidNo
	from .. import tooltools
	tool = _JOBS.get(package["source"]) or anytool.known(package["source"])
	path, said = get(plugin, task, tooltools.shelfFor(plugin), tool.commands[0], str(getattr(task, "request", "") or ""), why, update, job=job, tool=tool)
	if path is None and said == anytool.SAID_NO and not update:
		raise UserSaidNo()
	return said
