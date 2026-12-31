# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A command-line tool from a GitHub releases page, as plain logic: which repository the user's words name, which file of its newest release is the one for this
computer, the question, getting it, keeping it and taking it away again.

The owner on 2026-12-24: "If dependenccies, tools, nvda addons, helpers in any programming language or online through github or winget are needed, visionclaw plus
visionclaw code plus goose must ask the user, then go get it and install it". Asked whether a tool may come from a GitHub releases page where winget does not have
it, he chose "Yes, asked each time (Recommended)" (docs/PLAN-attach-and-get.md). What binds it:
- Only a repository the user's own words name, or one plain code found by the tool's own name and the user then chose. A model never names a download.
- Asked every time, whatever the settings say, in a question whose every fact was read from GitHub at that moment: the repository, what its maker says of it, the
  licence where GitHub states one, the release, the file, its size; and that nobody at VisionClaw checked it.
- Only a file of that repository's own releases page, with the size and SHA-256 GitHub gives. A file GitHub gives no checksum for is not downloaded. The SHA-256
  comes from GitHub like the file: it shows that the file arrived whole, not who made it or what it does.
- Unpacked into VisionClaw's own tools folder and nowhere else: nothing is installed, nothing is put on Windows' PATH, and nothing of it is run to get it there.
  Written to tools.json, listed, and removed in words.

GitHub's REST API was read in its documentation on 2026-12-24 (docs.github.com/en/rest/releases/releases, .../repos/repos, .../search/search): the newest release
that is no draft and no pre-release is GET /repos/{owner}/{repo}/releases/latest; an asset has name, size, browser_download_url and digest ("string or null"; computed
for every file uploaded since June 2025); without signing in a computer may ask 60 times an hour and search 10 times a minute, and a refusal is never tried again.

No NVDA imports. What goes online is handed in (fetch, download), so the tests never do."""
import json
import os
import re
import shutil

from . import host, shapes, toolpacks

if host.LINUX:
	from ..onlinux import archives

PREFIX = "github:"
ROUTE = "github"
FOLDER = "github"
API = "https://api.github.com"
HOSTS = ("api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")
LIST_BYTES = 3000000
MIN_BYTES, MAX_BYTES = 10000, 600 * 2 ** 20
# The most a download may hold once it is unpacked.
MAX_UNPACKED = 2 * 2 ** 30
MAX_OFFERED = 5
YES, UPDATE, NO, NONE = "Yes, get it", "Yes, update it", "No", "None of these"
INCOMING, LEAVING = ".incoming", ".leaving"

_OWNER, _NAME = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", r"[A-Za-z0-9._-]{1,100}"
_URL = re.compile(rf"(?:https?://)?(?:www\.)?github\.com/({_OWNER})/({_NAME})", re.IGNORECASE)
_BARE = re.compile(rf"(?<![\w./\\:-])({_OWNER})/({_NAME})(?![\w/\\-])")
_GITHUB = re.compile(r"\bgithub\b", re.IGNORECASE)
# Two everyday words with a slash between them are no repository.
_EVERYDAY = frozenset("and or yes no his her he she him input output on off read write true false up down in out left right before after with without either neither".split())
_LEAD = re.compile(r"^(?:(?:please|hey|ok|okay|now)[ ,]+)*(?:(?:can|could|would|will) you (?:please )?|i(?: would|'d) like you to |i (?:want|need) you to )?", re.IGNORECASE)
_GETS = re.compile(r"^(?P<verb>install|download|get|fetch|grab|update|upgrade)\b(?:\s+me\b)?", re.IGNORECASE)
_NOT_A_TOOL = re.compile(r"\b(?:add-?ons?|plug-?ins?|extensions?|librar(?:y|ies)|packages?|modules?|source(?: code)?|readme|repositor(?:y|ies) list|issues?|pull requests?)\b", re.IGNORECASE)
_TOOL_WORD = re.compile(r"\b(?:command[- ]line\s+)?(?:tool|program|utility)\s+(?:called\s+|named\s+)?(?!from\b|at\b|of\b|in\b|on\b|that\b|which\b)([A-Za-z0-9][\w.+-]{1,40})", re.IGNORECASE)
_AFTER_VERB = re.compile(r"^(?:the\s+|a\s+)?([A-Za-z0-9][\w.+-]{1,40})\s+(?:from|off|on)\b", re.IGNORECASE)


class GitError(Exception):
	"""Something about a repository or its release that ends the job, as a sentence for the user."""


def repoOf(text):
	"""The repository the words name, as "owner/name", or "": an address at github.com, or owner/name where the words speak of GitHub."""
	said = str(text or "")
	found = _URL.search(said)
	if found is None and _GITHUB.search(said):
		found = next((m for m in _BARE.finditer(said) if not (m.group(1).lower() in _EVERYDAY and m.group(2).lower() in _EVERYDAY)), None)
	if found is None:
		return ""
	owner, name = found.group(1), found.group(2).rstrip(".")
	name = name[:-4] if name.lower().endswith(".git") else name
	return f"{owner}/{name}" if name and name not in (".", "..") and owner.lower() not in ("orgs", "users", "topics", "search", "features", "about") else ""


def wish(text):
	"""A tool to be got from a GitHub releases page, as the user's own words ask it, or None: {"job": get_tool, "github": True, "repo": "owner/name" or "", "tool": its
	name, "update": bool, ...}. Kept narrow: the words speak of GitHub, begin with getting something, and are about no add-on, library or source code; a question, a
	page to be opened and a project to be published are none."""
	said = " ".join(str(text or "").split()).rstrip(" .!")
	if not said or said.endswith("?") or not _GITHUB.search(said):
		return None
	rest = said[len(_LEAD.match(said).group(0)):]
	verb = _GETS.match(rest)
	if verb is None or _NOT_A_TOOL.search(rest):
		return None
	repo, after = repoOf(said), rest[verb.end():].strip()
	named = _TOOL_WORD.search(after) or _AFTER_VERB.match(after)
	tool = repo.split("/")[1] if repo else named.group(1) if named else ""
	if not tool or not repo and tool.lower() in ("github", "release", "releases", "latest", "newest", "file", "it", "this", "that"):
		return None
	return {
		"job": toolpacks.GET_TOOL, "tool": tool, "tools": [], "pack": False, "all": False, "github": True, "repo": repo, "guess": False,
		"update": verb.group("verb").lower() in ("update", "upgrade")}


# --- What GitHub says ---

def repoUrl(repo):
	return f"{API}/repos/{repo}"


def latestUrl(repo):
	return f"{API}/repos/{repo}/releases/latest"


def searchUrl(name):
	return f"{API}/search/repositories?q={name}+in:name&per_page=30"


def own(found, name):
	"""Of a search's answer, the repositories that are called exactly as the tool, are no fork and not archived, the most starred first: [{"repo", "description",
	"stars"}]. Plain code never takes one of several by itself: the user chooses."""
	items = [item for item in (found or {}).get("items") or () if isinstance(item, dict)]
	fits = [
		item for item in items if str(item.get("name") or "").lower() == str(name).lower() and not item.get("fork") and not item.get("archived")
		and re.fullmatch(rf"{_OWNER}/{_NAME}", str(item.get("full_name") or ""))]
	fits.sort(key=lambda item: -int(item.get("stargazers_count") or 0))
	return [{"repo": item["full_name"], "description": _line(item.get("description")), "stars": int(item.get("stargazers_count") or 0)} for item in fits[:MAX_OFFERED]]


told = shapes.told


def _line(text, most=200):
	"""The same without the full stop at its end, to stand inside a sentence."""
	return re.sub(r"(?<!\.)\.$", "", told(text, most)[0])


def ended(text):
	"""A text as a sentence: with a full stop, unless it ends with a mark of its own."""
	return text if text.endswith((".", "!", "?")) else text + "."


_WINDOWS = re.compile(r"(?:^|[-_.])(?:windows|win(?:32|64)?|pc-windows|msvc|mingw(?:32|64)?)(?:[-_.]|$)", re.IGNORECASE)
_ELSEWHERE = re.compile(r"linux|darwin|macos|apple|osx|android|freebsd|netbsd|openbsd|illumos|musl|wasm", re.IGNORECASE)
_NO_PROGRAM = re.compile(r"(?:^|[-_.])(?:src|source|debug|dbg|symbols|pdb|completions?|man|docs?|installer|setup)(?:[-_.]|$)", re.IGNORECASE)
_ARCH = {"x64": r"x86[-_]64|x64|amd64|win64", "arm64": r"aarch64|arm64", "x86": r"i[36]86|x86(?![-_]64)|win32|ia32"}
# What a computer runs besides its own kind, after it.
_RUNS = {"x64": ("x64", "x86"), "arm64": ("arm64", "x64", "x86"), "x86": ("x86",)}
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
# With which tools of Windows' or GNU's the maker built a file: the program is the same, so it is nothing a user has to choose.
_BUILT_WITH = re.compile(r"[-_.](?:msvc|gnu(?:llvm)?|mingw(?:32|64)?)(?=[-_.]|$)", re.IGNORECASE)


def archOf(machine):
	"""The kind of processor, from what Windows calls it."""
	low = str(machine or "").lower()
	return "arm64" if low in ("arm64", "aarch64") else "x86" if low in ("x86", "i386", "i686") else "x64"


def assets(release, repo, arch="x64"):
	"""The files of a release that are the tool for this computer, the best first: ([{"name", "url", "size", "sha256"}], why there is none). Only a zip or a program
	for Windows, from this very release, with the size and the SHA-256 GitHub gives; never an installer, source code or a file for another system."""
	tag, system = str((release or {}).get("tag_name") or ""), "Linux" if host.LINUX else "Windows"
	ranked, unchecked, windows = [], 0, 0
	for asset in (release or {}).get("assets") or ():
		name = str(asset.get("name") or "")
		low = name.lower()
		if host.LINUX:
			if not archives.suits(low) or _NO_PROGRAM.search(low) or asset.get("state") not in (None, "uploaded"):
				continue
		elif not low.endswith((".zip", ".exe")) or _ELSEWHERE.search(low) or _NO_PROGRAM.search(low) or asset.get("state") not in (None, "uploaded"):
			continue
		if not host.LINUX and not low.endswith(".exe") and not _WINDOWS.search(low):
			continue
		kinds = [kind for kind, pattern in _ARCH.items() if re.search(rf"(?:^|[-_.])(?:{pattern})(?:[-_.]|$)", low)]
		if kinds and not any(kind in _RUNS[arch] for kind in kinds):
			continue
		windows += 1
		digest = _DIGEST.match(str(asset.get("digest") or ""))
		size = asset.get("size")
		if digest is None or not isinstance(size, int) or not MIN_BYTES <= size <= MAX_BYTES:
			unchecked += 1
			continue
		if asset.get("browser_download_url") != f"https://github.com/{repo}/releases/download/{tag}/{name}":
			continue
		rank = min(_RUNS[arch].index(kind) for kind in kinds if kind in _RUNS[arch]) * 2 if kinds else 1
		ranked.append((rank, "gnu" in low or "mingw" in low or host.LINUX and not archives.STATIC.search(low), low, {"name": name, "url": asset["browser_download_url"], "size": size, "sha256": digest.group(1)}))
	ranked.sort(key=lambda item: item[:3])
	if host.LINUX and ranked and not ranked[0][1]:
		ranked = [item for item in ranked if not item[1]]  # those that need no library of the system, which NixOS keeps elsewhere
	best, seen = [], set()
	for rank, _gnu, low, found in ranked:
		# The one built with Microsoft's tools comes first, as is usual on Windows.
		same = _BUILT_WITH.sub("", low)
		if rank == ranked[0][0] and same not in seen:
			seen.add(same)
			best.append(found)
	if best:
		return best, ""
	if unchecked:
		return [], f"GitHub gives no checksum for its file for {system}, or its size is not one VisionClaw takes, so VisionClaw cannot tell whether it would arrive whole, and does not download it."
	if host.LINUX and not windows:
		return [], "Its newest release has no program for Linux on this kind of computer."
	return [], "Its newest release has no zip file or program for Windows on this kind of computer." if not windows else f"Its file for {system} is not on the release's own page, so it is not downloaded."


def facts(repo, about, release, asset):
	"""Everything the question says, from GitHub's own answers."""
	licence = (about.get("license") or {}) if isinstance(about.get("license"), dict) else {}
	spdx = str(licence.get("spdx_id") or "")
	return {
		"repo": repo, "name": repo.split("/")[1], "description": _line(about.get("description")), "licence": "" if spdx in ("", "NOASSERTION") else spdx,
		"stars": int(about.get("stargazers_count") or 0), "archived": bool(about.get("archived")), "fork": bool(about.get("fork")),
		"version": str(release.get("tag_name") or ""), "published": str(release.get("published_at") or "")[:10], "file": asset["name"], "size": asset["size"],
		"sha256": asset["sha256"], "url": asset["url"]}


def sizeSaid(size):
	return f"{round(size / 1024)} KB" if size < 2 ** 20 else f"{size / 2 ** 20:.1f} MB"


def question(found, old="", folder=""):
	"""The question before a tool is got from GitHub. Every fact in it is GitHub's."""
	name = found["name"]
	return " ".join(part for part in (
		f"Update {name} from release {old} to {found['version']}?" if old else f"Get the command-line tool {name} from GitHub?",
		f"It is the file {found['file']}, {sizeSaid(found['size'])}, of release {found['version']}" + (f" of {found['published']}" if found["published"] else "") + f" of the repository {found['repo']} at github.com.",
		f"Its maker says of it: {ended(found['description'])}" if found["description"] else "Its maker says nothing of it on GitHub.",
		f"GitHub states the licence {found['licence']}." if found["licence"] else "GitHub states no licence for it.",
		f"{found['stars']} people have marked it with a star on GitHub." if found["stars"] else "",
		"It is a copy of another repository." if found["fork"] else "", "Its maker has archived the repository: it is no longer worked on." if found["archived"] else "",
		"Nobody at VisionClaw has checked this tool or what it does. VisionClaw holds the file against the size and SHA-256 that GitHub gives: that shows that the file arrived whole, and not who made it or what it does.",
		f"It is unpacked into VisionClaw's own tools folder{', ' + folder if folder else ''}. Nothing is installed, Windows' PATH is not changed, and nothing of it is run now.",
		f"To take it away again, say: remove {name}.") if part)


def pick(name, found):
	"""(the question which of several repositories is meant, the choices)."""
	return (
		f"GitHub has {len(found)} repositories called {name}. Which one do you mean? VisionClaw has checked none of them.",
		[f"{item['repo']}, {item['stars']} stars" + (f": {item['description']}" if item["description"] else "") for item in found] + [NONE])


def looking(what):
	return f"Looking on GitHub for {what}. Nothing is downloaded before you are asked."


def nothing(name):
	return f"GitHub has no repository that is called exactly {name}. Say the repository as well, as owner and name, as in: install {name} from github.com/owner/{name}. Nothing was downloaded."


def notHere(repo):
	return f"GitHub has no repository {repo}, or it has no release. Nothing was downloaded."


def refusedNow():
	return "GitHub answers no more questions from this computer for now. It allows 60 an hour to a program that is not signed in. Try again in an hour. Nothing was downloaded."


def newest(name, version):
	return f"{name} is here in its newest release, {version}. Nothing was downloaded."


def programIn(folder, tool):
	"""The tool's program in an unpacked download: the one called as the tool, else the only program there; or ""."""
	found = []
	for at, folders, names in os.walk(folder):
		if os.path.relpath(at, folder).count(os.sep) >= 3:
			folders[:] = []
		found += [os.path.join(at, name) for name in sorted(names) if (archives.isProgram(os.path.join(at, name)) if host.LINUX else name.lower().endswith(".exe"))]
	named = [path for path in found if os.path.splitext(os.path.basename(path))[0].lower() == str(tool).lower()]
	return named[0] if named else found[0] if len(found) == 1 else ""


def pathOf(tools, name):
	"""Where a tool that came from GitHub is, by the name it is typed with, or None (anytool.Shelf.find asks this last)."""
	low = str(name or "").lower()
	low = low[:-4] if low.endswith(".exe") else low
	for entry in Shelf(tools).ours():
		if low in [str(command).lower() for command in entry.get("commands") or ()] and os.path.isfile(str(entry.get("path") or "")):
			return entry["path"]
	return None


def commands(tools):
	return [str(command).lower() for entry in Shelf(tools).ours() for command in entry.get("commands") or ()]


class Shelf:
	"""The tools that came from GitHub releases on one computer. tools: toolpacks.Tools, whose list tools.json it shares. fetch(url, limit): the text GitHub's API
	answers with, from HOSTS only. download(url, dest, size, sha256, onProgress, cancel, hosts): net.download. unpack(archive, folder, most, cancel): a zip into a new
	folder, with nothing leading outside it."""

	def __init__(self, tools, fetch=None, download=None, unpack=None):
		self.tools, self.fetch, self.download, self.unpack = tools, fetch, download, unpack
		folder = getattr(tools, "folder", "")
		self.root = os.path.join(folder, FOLDER) if folder else ""

	# What is here.

	def ours(self):
		seen, found = set(), []
		for entry in reversed(self.tools.data()["tools"]):
			ident = str(entry.get("id") or "")
			if ident.startswith(PREFIX) and ident not in seen:
				seen.add(ident)
				if entry.get("state") == toolpacks.INSTALLED:
					found.insert(0, entry)
		return found

	def oursOf(self, what):
		low = " ".join(str(what or "").lower().split())
		low = low[:-4] if low.endswith(".exe") else low
		for entry in self.ours():
			if low in [str(entry.get("source", "")).lower(), str(entry.get("name", "")).lower()] + [str(name).lower() for name in entry.get("commands") or ()]:
				return entry
		return None

	def folderOf(self, repo):
		return os.path.join(self.root, re.sub(r"[^A-Za-z0-9._-]", "-", repo.replace("/", "-")))

	def infoText(self):
		lines = []
		for entry in self.ours():
			lines.append(
				f"VisionClaw got {entry['name']}, release {entry.get('version')}, from the repository {entry.get('source')} at github.com on {entry.get('when')}"
				+ (f", because you asked: \"{entry['request']}\"" if entry.get("request") else "") + f". It is in VisionClaw's own tools folder, at {entry.get('path')}, and takes {sizeSaid(int(entry.get('size') or 0))}. "
				+ (f"Last used on {entry['lastUsed']}. " if entry.get("lastUsed") else "") + f"To remove it, say: remove {entry['name']}.")
		lines.append(
			"A command-line tool that winget does not have can come from its own GitHub releases page: say install, its name, and from github, with the repository where you know it. "
			"Such a tool was not checked by VisionClaw's makers, and the question says so.")
		return "\n".join(lines)

	# What GitHub says.

	def _ask(self, url):
		try:
			return json.loads(self.fetch(url, LIST_BYTES))
		except Exception as e:
			code = getattr(e, "code", None)
			if code in (403, 429):
				raise GitError(refusedNow())
			if code == 404:
				return None
			raise GitError(f"GitHub could not be asked: {str(e).splitlines()[0] if str(e) else type(e).__name__}. Nothing was downloaded.")

	def search(self, name):
		"""The repositories called exactly as a tool."""
		return own(self._ask(searchUrl(re.sub(r"[^A-Za-z0-9._+-]", "", str(name)))), name)

	def releaseOf(self, repo):
		"""(the repository as GitHub itself writes it, what GitHub says of it, its newest release that is no draft and no pre-release). Raises GitError with the
		sentence where there is none."""
		about = self._ask(repoUrl(repo))
		release = self._ask(latestUrl(repo)) if about is not None else None
		if not isinstance(about, dict) or not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
			raise GitError(notHere(repo))
		# The repository as GitHub itself writes it, so that a name typed in another case is the same one.
		repo = str(about.get("full_name") or repo)
		if not re.fullmatch(rf"{_OWNER}/{_NAME}", repo):
			raise GitError(notHere(repo))
		return repo, about, release

	def look(self, repo, arch="x64"):
		"""(what the question says for each file that fits this computer: [facts]). Raises GitError with the sentence where there is none."""
		repo, about, release = self.releaseOf(repo)
		found, why = assets(release, repo, arch)
		if not found:
			raise GitError(f"{repo.split('/')[1]} was not downloaded. {why}")
		return [facts(repo, about, release, asset) for asset in found]

	# Getting it.

	def install(self, found, request="", cancel=None, progress=None):
		"""Download the file the user said yes to, hold it against GitHub's size and SHA-256, unpack it into VisionClaw's own folder, and look. (worked, sentences)."""
		name, folder = found["name"], self.folderOf(found["repo"])
		incoming, leaving, archive = folder + INCOMING, folder + LEAVING, os.path.join(self.root, "download-" + re.sub(r"[^A-Za-z0-9._-]", "-", found["file"]))
		os.makedirs(self.root, exist_ok=True)
		try:
			for left in (incoming, leaving):
				shutil.rmtree(left, ignore_errors=True)
			self.download(found["url"], archive, size=found["size"], sha256=found["sha256"], onProgress=progress, cancel=cancel, hosts=HOSTS)
			if found["file"].lower().endswith(archives.ENDINGS if host.LINUX else ".zip"):
				self.unpack(archive, incoming, MAX_UNPACKED, cancel)
			else:
				os.makedirs(incoming)
				shutil.move(archive, os.path.join(incoming, name + ("" if host.LINUX else ".exe")))
			program = programIn(incoming, name)
			if not program:
				shutil.rmtree(incoming, ignore_errors=True)
				return False, f"The download holds no program for {'Linux' if host.LINUX else 'Windows'} called {name}, so it was not kept. Nothing was changed."
			if host.LINUX:
				os.chmod(program, 0o755)
				why = archives.cannotStart(program)
				if why:
					shutil.rmtree(incoming, ignore_errors=True)
					return False, f"{name} was downloaded and not kept: {why}."
			inside = os.path.relpath(program, incoming)
			if os.path.isdir(folder):
				os.replace(folder, leaving)
			os.replace(incoming, folder)
			shutil.rmtree(leaving, ignore_errors=True)
		except BaseException as e:
			shutil.rmtree(incoming, ignore_errors=True)
			if os.path.isdir(leaving) and not os.path.isdir(folder):
				os.replace(leaving, folder)  # the release that was here stays
			if not isinstance(e, Exception) or type(e).__name__ in ("Cancelled", "EngineCancelled"):
				raise
			return False, f"{name} could not be got: {str(e).splitlines()[0] if str(e) else type(e).__name__}. Nothing was kept."
		finally:
			if os.path.isfile(archive):
				os.remove(archive)
		path = os.path.join(folder, inside)
		size = sum(os.path.getsize(os.path.join(at, one)) for at, _folders, names in os.walk(folder) for one in names)
		self.tools.data()["tools"].append({
			"id": PREFIX + found["repo"].lower(), "name": name, "version": found["version"], "route": ROUTE, "source": found["repo"], "when": self.tools.today(), "request": request,
			"commands": [os.path.splitext(os.path.basename(path))[0].lower()], "path": path, "folder": folder, "size": size, "file": found["file"], "sha256": found["sha256"],
			"state": toolpacks.INSTALLED})
		self.tools.save()
		typed = os.path.splitext(os.path.basename(path))[0]
		return True, (
			f"{name}, release {found['version']}, is in VisionClaw's own tools folder now, at {path}; it takes {sizeSaid(size)}. It arrived whole, by the size and SHA-256 GitHub gives. "
			f"Nothing of it was run, and Windows' PATH is as it was. To use it, say what you want done with {typed}; to take it away, say: remove {name}.")

	# Taking it away.

	def removeQuestion(self, entry):
		return (
			f"Remove {entry['name']} from this computer? VisionClaw got it from the repository {entry.get('source')} at github.com on {entry.get('when', 'an earlier day')}. "
			f"Its folder {entry.get('folder')} is deleted. Nothing else on the computer was changed by it. You can have it got again any time.")

	def remove(self, entry, cancel=None):
		"""Delete the folder VisionClaw unpacked, only where it lies in VisionClaw's own tools folder, and look. (worked, sentences)."""
		folder = str(entry.get("folder") or "")
		inside = bool(folder) and bool(self.root) and os.path.normcase(os.path.dirname(os.path.realpath(folder))) == os.path.normcase(os.path.realpath(self.root))
		if not inside:
			return False, f"{entry['name']} is not in VisionClaw's own tools folder, so VisionClaw does not delete it."
		if os.path.isdir(folder):
			leaving = folder + LEAVING
			try:
				shutil.rmtree(leaving, ignore_errors=True)
				os.replace(folder, leaving)
			except OSError as e:
				return False, f"{entry['name']} is still on this computer: Windows did not let its folder go, perhaps because the tool is running. {e}"
			shutil.rmtree(leaving, ignore_errors=True)
		entry["state"], entry["removed"] = toolpacks.REMOVED, self.tools.today()
		self.tools.save()
		return True, f"{entry['name']} was removed from this computer." + (f" What is left of its folder, {folder + LEAVING}, is deleted when NVDA starts next." if os.path.isdir(folder + LEAVING) else "")

	def clean(self):
		"""When VisionClaw starts: what a download that was cut short, or a removal Windows did not finish, left in VisionClaw's own folder."""
		try:
			for name in os.listdir(self.root):
				if name.endswith((INCOMING, LEAVING)) and os.path.isdir(os.path.join(self.root, name)):
					shutil.rmtree(os.path.join(self.root, name), ignore_errors=True)
				elif name.startswith("download-") and os.path.isfile(os.path.join(self.root, name)) and not name.endswith(".part"):
					os.remove(os.path.join(self.root, name))
		except OSError:
			pass

	def used(self, name):
		entry = self.oursOf(name)
		if entry is not None and entry.get("lastUsed") != self.tools.today():
			entry["lastUsed"] = self.tools.today()
			self.tools.save()
