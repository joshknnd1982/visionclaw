# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The tools that take a program apart (docs/PLAN-goose.md, its last part). Josh said on 2026-12-22 yes to four of them: Ghidra, with
the Java it needs, Detect It Easy, Rizin and ILSpy's command line tool; and that VisionClaw "must detect whether tools are installed, if
not, install tools for user".

What each is and where it is downloaded from is fixed here, with its version, size and SHA-256, all read on 2026-12-22 (GitHub's API; for
ilspycmd the SHA-256 of the package as nuget.org served it that day). Each is one zip that is unpacked into VisionClaw's own data
folder: no installer runs, nothing goes on the PATH or into the registry, and removing one is deleting its folder. A tool that is on the
computer already is used and never downloaded: it is looked for where VisionClaw, winget, their own installers and people put it. Never add
a tool or a server without Josh's yes; tests/test_takeapart.py fails when one changes. No NVDA imports.
"""
import os
import re
import shutil
import zipfile

from . import host

JAVA, GHIDRA, DIE, RIZIN, ILSPY = "java", "ghidra", "detect-it-easy", "rizin", "ilspycmd"
HOSTS = ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com", "api.nuget.org")
FOLDER = "reverse"
INSTALLED, REMOVED = "installed", "removed"
# Room kept free beside a download and what is unpacked from it.
SPARE = 500 * 2 ** 20

CATALOG = {
	JAVA: {
		"name": "Java 25", "what": "what Ghidra needs to run", "version": "25.0.5.1", "publisher": "Eclipse Adoptium",
		"licence": "the GNU General Public License, version 2, with the Classpath Exception",
		"url": "https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2.zip",
		"size": 141295462, "sha256": "849d380ab0a64d9098e7d3a2de28beb73841c3b255c8284f019ccd8748c5eb5b", "unpacked": 304162101,
		"program": r"bin\java.exe", "words": ("java", "java 25", "openjdk", "jdk", "the jdk"),
	},
	GHIDRA: {
		"name": "Ghidra", "what": "it turns the machine code of a program back into C", "version": "12.2",
		"publisher": "the National Security Agency of the United States", "licence": "the Apache License 2.0",
		"url": "https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip",
		"size": 569712708, "sha256": "2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67", "unpacked": 908573269,
		"program": r"Ghidra\Framework\Utility\lib\Utility.jar", "words": ("ghidra", "gidra", "gitra", "ghydra"),
	},
	DIE: {
		"name": "Detect It Easy", "what": "it says what kind of program a file is and what it was made with", "version": "4.0.0",
		"publisher": "horsicq", "licence": "the MIT License",
		"url": "https://github.com/horsicq/DIE-engine/releases/download/4.0.0/die_win64_4.0.0.zip",
		"size": 31415455, "sha256": "522a649e795123ab89bb7963e3b7c0b492af5a1ece8052f1dee04f3d5cd58593", "unpacked": 78291977,
		"program": "diec.exe", "words": ("detect it easy", "detect-it-easy", "detectiteasy", "die engine", "diec"),
	},
	RIZIN: {
		"name": "Rizin", "what": "it reads the machine code of a program quickly", "version": "0.9.1",
		"publisher": "the Rizin organization", "licence": "the GNU Lesser General Public License, version 3",
		"url": "https://github.com/rizinorg/rizin/releases/download/v0.9.1/rizin-windows-shared64-v0.9.1.zip",
		"size": 11731171, "sha256": "45ffa004e26653eaee8d262b8e6eeae09402a7d319c1f20a2ba794bd6af1cc28", "unpacked": 67848862,
		"program": r"bin\rizin.exe", "words": ("rizin",),
	},
	ILSPY: {
		"name": "ILSpy's command line tool", "what": "it turns .NET programs back into C#", "version": "11.3.0.10298",
		"publisher": "the ILSpy team", "licence": "the MIT License",
		"url": "https://api.nuget.org/v3-flatcontainer/ilspycmd.win-x64/11.3.0.10298/ilspycmd.win-x64.11.3.0.10298.nupkg",
		"size": 9185987, "sha256": "c4ba6a51bbf3cea9d5411622b845a5506267e91e8da6ec2620ee3f60fbacb8c9", "unpacked": 22845680,
		"program": r"tools\any\win-x64\ilspycmd.exe", "words": ("ilspy", "ilspycmd", "ilspy's command line tool", "il spy"),
	},
}


def named(text):
	"""Which of the tools a name the user said means, or ""."""
	low = re.sub(r"\s+(?:tool|program|app)$", "", " ".join(str(text or "").lower().split()))
	return next((ident for ident, entry in CATALOG.items() if low == ident or low in entry["words"]), "")


if host.LINUX:
	for _entry in CATALOG.values():
		_entry["program"] = _entry["program"].replace("\\", "/")


def titled(ident):
	"""A tool's name with its version, where the name does not hold it."""
	return CATALOG[ident]["name"] + ("" if ident == JAVA else " " + CATALOG[ident]["version"])


def megabytes(size):
	return f"{max(1, round(float(size or 0) / 2 ** 20))} MB"


def _version(text):
	return tuple(int(part) for part in re.findall(r"\d+", str(text or ""))[:3])


class Kit:
	"""root: the folder the tools are unpacked into (data/reverse). tools: claw/toolpacks.Tools, whose list tools.json these
	are written into too. run(path, arguments, cancel=, timeout=): psrun.native. fetch(url, dest, size, sha256, onProgress,
	cancel, hosts): net.download."""

	def __init__(self, root, tools, run, fetch, environ=None):
		self.root, self.tools, self.run, self.fetch = root, tools, run, fetch
		self.environ = os.environ if environ is None else environ
		self._java = {}

	# --- What is here ---

	def own(self, ident):
		return os.path.join(self.root, f"{ident}-{CATALOG[ident]['version']}")

	def ours(self, ident):
		"""Whether VisionClaw unpacked this one, and it is whole: its program is there."""
		return os.path.isfile(os.path.join(self.own(ident), CATALOG[ident]["program"]))

	def _places(self, ident):
		"""Folders a tool may be in that VisionClaw did not put there: where winget, installers and people unpack it."""
		env = self.environ
		local, programs = env.get("LOCALAPPDATA", ""), [env.get(name, "") for name in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
		home = env.get("USERPROFILE", "")
		above = [os.path.join(local, "Programs") if local else ""] + programs + [
			os.path.join(home, name) if home else "" for name in ("", "Downloads", "Desktop", "Documents", "Tools", os.path.join("scoop", "apps"))]
		above += [os.path.join(env["OneDrive"], name) for name in ("Desktop", "Documents")] if env.get("OneDrive") else []
		drive = env.get("SystemDrive", "")
		above += [drive + os.sep, os.path.join(drive + os.sep, "Tools")] if drive else []
		above += [os.path.join(local, "Microsoft", "WinGet", "Packages")] if local else []
		wanted = {
			GHIDRA: r"ghidra", JAVA: r"java|jdk|jre|adoptium|temurin|openjdk|zulu|corretto|microsoft$", DIE: r"\bdie\b|die[-_ ]engine|die_win|detect[-_ ]?it[-_ ]?easy",
			RIZIN: r"rizin", ILSPY: r"ilspy"}[ident]
		seen, found = set(), []
		for folder in above:
			if not folder or os.path.normcase(folder) in seen:
				continue
			seen.add(os.path.normcase(folder))
			for name in _folders(folder):
				if re.search(wanted, name, re.IGNORECASE):
					inside = os.path.join(folder, name)
					found.append(inside)
					# One and two folders deeper: Programs\Ghidra\ghidra_12.1.4_PUBLIC, Eclipse Adoptium\jdk-21.
					for deeper in _folders(inside):
						found.append(os.path.join(inside, deeper))
						found.extend(os.path.join(inside, deeper, last) for last in _folders(os.path.join(inside, deeper)))
		return found

	def _onPath(self, name):
		found = shutil.which(name, path=self.environ.get("PATH", ""))
		return found if found and os.path.isabs(found) else ""

	def find(self, ident, cancel=None, need=0):
		"""The full path of a tool on this computer now, or "". For Ghidra its folder. For Java one of at least version need."""
		entry = CATALOG[ident]
		if ident == JAVA:
			ways = [os.path.join(self.own(ident), entry["program"])] if self.ours(ident) else []
			ways += [os.path.join(self.environ["JAVA_HOME"], "bin", "java.exe")] if self.environ.get("JAVA_HOME") else []
			ways += [self._onPath("java.exe")] + [os.path.join(folder, "bin", "java.exe") for folder in self._places(ident)]
			best = max((way for way in ways if way and os.path.isfile(way) and self.javaVersion(way, cancel) >= need), key=self.javaVersion, default="")
			return best if best and self.javaVersion(best) else ""
		if self.ours(ident):
			return self.own(ident) if ident == GHIDRA else os.path.join(self.own(ident), entry["program"])
		if ident == GHIDRA:
			homes = [folder for folder in self._places(ident) if os.path.isfile(os.path.join(folder, entry["program"]))]
			return max(homes, key=ghidraVersion, default="")
		name = os.path.basename(entry["program"])
		found = self._onPath(name)
		if found:
			return found
		return next((path for folder in self._places(ident) for path in (os.path.join(folder, name), os.path.join(folder, "bin", name)) if os.path.isfile(path)), "")

	def javaVersion(self, path, cancel=None):
		"""The main version a java.exe says, a full development kit only (Ghidra compiles VisionClaw's script); 0 where none."""
		if path not in self._java:
			said = ""
			if os.path.isfile(os.path.join(os.path.dirname(os.path.realpath(path)), "javac" if host.LINUX else "javac.exe")):
				done = self.run(path, ["-version"], cancel=cancel, timeout=30)
				said = f"{done.err}\n{done.out}"
			found = re.search(r"version \"(?:1\.)?(\d+)", said)
			self._java[path] = int(found.group(1)) if found else 0
		return self._java[path]

	def missing(self, wanted, cancel=None):
		"""Which of these tools are not on this computer. Ghidra says which Java it needs."""
		found = []
		for ident in wanted:
			if ident == JAVA:
				home = self.find(GHIDRA, cancel) if GHIDRA in wanted else ""
				if not self.find(JAVA, cancel, javaNeeded(home) if home else 25):
					found.append(ident)
			elif not self.find(ident, cancel):
				found.append(ident)
		return found

	# --- Getting them, after the user's yes ---

	def room(self, idents):
		"""Why there is not enough room, as a sentence, or ""."""
		above = self.root
		while above and not os.path.isdir(above):
			above = os.path.dirname(above)
		need = sum(CATALOG[ident]["size"] + CATALOG[ident]["unpacked"] for ident in idents) + SPARE
		free = shutil.disk_usage(above).free
		return "" if free >= need else f"The drive has {megabytes(free)} free, and this needs about {megabytes(need)}. Nothing was downloaded."

	def get(self, ident, request="", say=None, cancel=None):
		"""Download, check and unpack one tool. Raises OSError, ValueError or net.Cancelled; then nothing of it stays but an
		unfinished download, which is gone on with. say(sentence): how far it is."""
		entry = CATALOG[ident]
		os.makedirs(self.root, exist_ok=True)
		archive = os.path.join(self.root, f"{ident}-{entry['version']}.zip")
		coming = self.own(ident) + ".incoming"

		def progress(done, total):
			if say is not None:
				say(f"Downloading {entry['name']}, {done * 100 // (total or entry['size'])} percent of {megabytes(entry['size'])}")
		self.fetch(entry["url"], archive, entry["size"], entry["sha256"], progress, cancel, HOSTS)
		try:
			if say is not None:
				say(f"Unpacking {entry['name']}")
			shutil.rmtree(coming, ignore_errors=True)
			_unpack(archive, coming, entry["unpacked"] * 2, cancel)
			if not os.path.isfile(os.path.join(coming, entry["program"])):
				raise ValueError(f"what was downloaded for {entry['name']} does not hold its program")
			shutil.rmtree(self.own(ident), ignore_errors=True)
			os.replace(coming, self.own(ident))
		finally:
			shutil.rmtree(coming, ignore_errors=True)
			try:
				os.remove(archive)
			except OSError:
				pass
		self._java.clear()
		data = self.tools.data()
		data["tools"] = [item for item in data["tools"] if item.get("id") != ident]
		data["tools"].append({
			"id": ident, "name": entry["name"], "version": entry["version"], "route": "zip", "source": entry["url"], "when": self.tools.today(),
			"request": request, "size": entry["unpacked"], "commands": [], "lastUsed": "", "state": INSTALLED, "folder": self.own(ident)})
		self.tools.save()

	def used(self, ident):
		found = self.tools.record(ident)
		if found and found.get("state") == INSTALLED and found.get("lastUsed") != self.tools.today():
			found["lastUsed"] = self.tools.today()
			self.tools.save()

	def remove(self, ident):
		"""Delete a tool VisionClaw unpacked. (worked, sentence)."""
		entry = CATALOG[ident]
		if not self.ours(ident):
			here = self.find(ident)
			return False, (
				f"{entry['name']} is on this computer, at {here}, but VisionClaw did not put it there, so it does not remove it." if here
				else f"{entry['name']} is not on this computer.") + " Nothing was removed."
		aside = self.own(ident) + ".leaving"
		try:
			os.replace(self.own(ident), aside)
		except OSError as e:
			return False, f"{entry['name']} could not be removed, because something is using it: {e.strerror}. Nothing was removed."
		shutil.rmtree(aside, ignore_errors=True)
		found = self.tools.record(ident)
		if found is not None:
			found["state"], found["removed"] = REMOVED, self.tools.today()
			self.tools.save()
		return True, f"{entry['name']} was removed. {megabytes(entry['unpacked'])} came free." + (" A few of its files are still in use and go at the next start." if os.path.isdir(aside) else "")

	def clean(self):
		"""When VisionClaw starts: what a stopped unpacking or removal left is taken away; an unfinished download is kept."""
		for name in _folders(self.root):
			if name.endswith((".incoming", ".leaving")):
				shutil.rmtree(os.path.join(self.root, name), ignore_errors=True)

	# --- Sentences ---

	def infoText(self):
		lines = []
		for ident, entry in CATALOG.items():
			if self.ours(ident):
				lines.append(f"{titled(ident)}, downloaded by VisionClaw, takes {megabytes(entry['unpacked'])}: {entry['what']}. To remove it, say: remove {entry['words'][0]}.")
			else:
				here = self.find(ident)
				if ident == JAVA and here:
					version, need = self.javaVersion(here), javaNeeded(self.find(GHIDRA)) if self.find(GHIDRA) else 25
					lines.append(f"Java {version} is on this computer, at {here}" + ("; VisionClaw did not put it there." if version >= need else f", but Ghidra needs Java {need} or newer. VisionClaw offers it when a program is taken apart."))
					continue
				lines.append(
					f"{entry['name']} is on this computer, at {here}: {entry['what']}. VisionClaw did not put it there." if here
					else f"{entry['name']} is not here: {entry['what']}. The download is {megabytes(entry['size'])}. To get it, say: download {entry['words'][0]}.")
		return "For taking programs apart:\n" + "\n".join(lines)


def question(idents, here=(), lead=""):
	"""What is asked before tools are downloaded: one question for all that a request needs."""
	if host.LINUX:
		from ..onlinux import nixtools
		return nixtools.apartQuestion(idents, here, lead)
	entries = [CATALOG[ident] for ident in idents]
	names = _and([entry["name"] for entry in entries])
	return (
		(lead.rstrip() + " " if lead else "") + (f"{_and([CATALOG[ident]['name'] for ident in here])} {'is' if len(here) == 1 else 'are'} on this computer already. " if here else "")
		+ f"May VisionClaw download {names}? "
		+ " ".join(
			f"{titled(ident)}: {entry['what']}; {megabytes(entry['size'])}, free, under {entry['licence']}, by {entry['publisher']}, from {re.match(r'https://([^/]+)/', entry['url']).group(1).replace('api.', '')}."
			for ident, entry in zip(idents, entries))
		+ f" Together {megabytes(sum(entry['size'] for entry in entries))} to download and {megabytes(sum(entry['unpacked'] for entry in entries))} on the disk, in VisionClaw's own folder. "
		"Nothing is installed into Windows and no setting of it is changed. Each file is checked against the size and the checksum VisionClaw knows. "
		+ f"To remove {'it' if len(entries) == 1 else 'one'} later, say: remove {entries[0]['words'][0]}.")


def _and(names):
	names = list(names)
	return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def _folders(path):
	try:
		with os.scandir(path) as found:
			return sorted(item.name for item in found if item.is_dir())
	except OSError:
		return []


def _property(home, name):
	try:
		with open(os.path.join(home, "Ghidra", "application.properties"), encoding="utf-8", errors="replace") as f:
			return next((line.split("=", 1)[1].strip() for line in f if line.startswith(name + "=")), "")
	except OSError:
		return ""


def ghidraVersion(home):
	return _version(_property(home, "application.version"))


def javaNeeded(home):
	"""The oldest Java this Ghidra runs with, as its own settings say."""
	found = _property(home, "application.java.min")
	return int(found) if found.isdigit() else 21


def _unpack(archive, folder, most, cancel):
	"""A zip into a new folder, its one top folder left out where everything is in one. A name that leads outside, or more
	than was expected, is refused."""
	from .. import net
	with zipfile.ZipFile(archive) as z:
		infos = [info for info in z.infolist() if not info.is_dir()]
		tops = {info.filename.split("/")[0] for info in infos}
		cut = len(next(iter(tops))) + 1 if len(tops) == 1 and all("/" in info.filename for info in infos) else 0
		if sum(info.file_size for info in infos) > most:
			raise ValueError("the download holds more than it should")
		root = os.path.realpath(folder)
		for info in infos:
			if cancel is not None and cancel.is_set():
				raise net.Cancelled()
			path = os.path.realpath(os.path.join(folder, info.filename[cut:]))
			if not path.startswith(root + os.sep):
				raise ValueError("the download holds a file that leads outside its folder")
			os.makedirs(os.path.dirname(path), exist_ok=True)
			with z.open(info) as source, open(path, "wb") as target:
				shutil.copyfileobj(source, target, 1 << 20)
