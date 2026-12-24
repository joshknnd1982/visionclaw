# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A command-line tool from a GitHub releases page (claw/gittool.py): the words, which file of a release is the one for this computer, the question, and a tool got,
found, updated and removed, with a stand-in for GitHub. Nothing goes online, nothing is run, and files are made only in a folder of the test's own."""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
from visionClaw.claw import anytool, gittool, planner, revtools, toolpacks  # noqa: E402

base = tempfile.mkdtemp(prefix="vc-gittool-")


def wordings(name):
	with open(os.path.join(harness.ROOT, "tests", "eval", "tools-github.json"), encoding="utf-8") as f:
		return [item for item in json.load(f)["wordings"] if item["set"] == name]


def score(name):
	missed = []
	for item in wordings(name):
		found = toolpacks.wish(item["say"])
		job = found["job"] if found and found.get("github") else "none"
		if job != item["job"] or (found or {}).get("repo", "") != item["repo"] and job != "none" or job == "get_tool" and planner.hint(item["say"]) != toolpacks.GET_TOOL:
			missed.append((item["say"], job, (found or {}).get("repo")))
	return len(wordings(name)) - len(missed), missed


def words():
	right, missed = score("dev")
	assert not missed, missed
	# The held-out wordings as they stood at their first run; nothing was changed from its misses.
	right, missed = score("held")
	assert right >= HELD_AT_FIRST, (right, missed)
	assert gittool.repoOf("install https://github.com/junegunn/fzf.git") == "junegunn/fzf" and gittool.repoOf("see github.com/sharkdp/fd/releases/tag/v10.2.0.") == "sharkdp/fd"
	assert gittool.repoOf("get sharkdp/bat") == "" and gittool.repoOf("turn it on and/or off on github") == "" and gittool.repoOf("github.com/orgs/x") == ""
	found = gittool.wish("update fd from github.com/sharkdp/fd")
	assert found["update"] and found["tool"] == "fd" and found["repo"] == "sharkdp/fd" and found["github"]
	assert gittool.wish("install the command line tool jless from github")["tool"] == "jless"
	for text in ("install the NVDA add-on from github.com/x/y", "download the source code of sharkdp/fd from github", "install the requests library from github", "get the readme of sharkdp/fd on github",
			"install adb", "download grep", "is fd installed", "install github"):
		found = toolpacks.wish(text)
		assert not (found or {}).get("github"), (text, found)
	# Nothing older changes: a tool asked for without GitHub is winget's, as before.
	assert toolpacks.wish("install adb")["job"] == toolpacks.GET_TOOL and not toolpacks.wish("install adb").get("github")


def asset(name, size=60000, digest="a" * 64, repo="sharkdp/fd", tag="v10.2.0", **more):
	return dict({"name": name, "size": size, "digest": digest and "sha256:" + digest, "browser_download_url": f"https://github.com/{repo}/releases/download/{tag}/{name}", "state": "uploaded"}, **more)


def choosing():
	release = {"tag_name": "v10.2.0", "assets": [
		asset("fd-v10.2.0-x86_64-unknown-linux-musl.tar.gz"), asset("fd-v10.2.0-aarch64-apple-darwin.tar.gz"), asset("fd-v10.2.0-x86_64-pc-windows-gnu.zip"),
		asset("fd-v10.2.0-x86_64-pc-windows-msvc.zip"), asset("fd-v10.2.0-i686-pc-windows-msvc.zip"), asset("fd-v10.2.0-aarch64-pc-windows-msvc.zip"), asset("fd_10.2.0_amd64.deb"),
		asset("fd-v10.2.0-x86_64-pc-windows-msvc.zip.sha256"), asset("fd-installer-x64.exe"), asset("fd-v10.2.0-src.zip")]}
	found, why = gittool.assets(release, "sharkdp/fd", "x64")
	# The same tool built two ways is one file for the user: inside NVDA (2026-12-24) the owner was asked to choose between msvc and gnu, which nobody has to know.
	assert [item["name"] for item in found] == ["fd-v10.2.0-x86_64-pc-windows-msvc.zip"] and not why, found
	twins = lambda *names: [item["name"] for item in gittool.assets({"tag_name": "v10.2.0", "assets": [asset(name) for name in names]}, "sharkdp/fd")[0]]  # noqa: E731
	assert twins("a-x86_64-pc-windows-gnu.zip", "a-x86_64-pc-windows-gnullvm.zip") == ["a-x86_64-pc-windows-gnu.zip"]
	assert twins("a-win64-mingw64.zip", "a-win64-msvc.zip") == ["a-win64-msvc.zip"] and twins("a-x86_64-pc-windows-gnu.zip") == ["a-x86_64-pc-windows-gnu.zip"]
	# Files that differ in anything else stay the user's to choose.
	assert twins("gnuplot-win64.zip", "plot-win64.zip") == ["plot-win64.zip", "gnuplot-win64.zip"] and len(twins("a-win64-full.zip", "a-win64-small.zip")) == 2
	assert [item["name"] for item in gittool.assets(release, "sharkdp/fd", "arm64")[0]] == ["fd-v10.2.0-aarch64-pc-windows-msvc.zip"]
	assert [item["name"] for item in gittool.assets(release, "sharkdp/fd", "x86")[0]] == ["fd-v10.2.0-i686-pc-windows-msvc.zip"]
	# A program by itself is one for Windows; a file without a checksum, of a wrong size, or from another address is never taken.
	assert gittool.assets({"tag_name": "1", "assets": [asset("jless.exe", repo="a/jless", tag="1")]}, "a/jless")[0][0]["name"] == "jless.exe"
	for bad in (asset("x-windows-x64.zip", digest=""), asset("x-windows-x64.zip", size=5), asset("x-windows-x64.zip", size=gittool.MAX_BYTES + 1), asset("x-windows-x64.zip", digest="sha1:abc")):
		found, why = gittool.assets({"tag_name": "v10.2.0", "assets": [bad]}, "sharkdp/fd")
		assert not found and "no checksum" in why, (bad, why)
	found, why = gittool.assets({"tag_name": "v10.2.0", "assets": [dict(asset("x-windows-x64.zip"), browser_download_url="https://example.com/x-windows-x64.zip")]}, "sharkdp/fd")
	assert not found and "not on the release's own page" in why, why
	found, why = gittool.assets({"tag_name": "v1", "assets": [asset("x-linux-x64.zip"), asset("x.tar.gz")]}, "sharkdp/fd")
	assert not found and "no zip file or program for Windows" in why
	assert gittool.archOf("AMD64") == "x64" and gittool.archOf("ARM64") == "arm64" and gittool.archOf("x86") == "x86"
	# Of a search, only repositories called exactly so, no fork, not archived; the most starred first.
	found = gittool.own({"items": [
		{"name": "fd", "full_name": "copy/fd", "fork": True, "stargazers_count": 9}, {"name": "fd-find", "full_name": "x/fd-find", "stargazers_count": 99999},
		{"name": "FD", "full_name": "other/FD", "stargazers_count": 3, "description": "A <b>thing</b>\nwith `marks`"}, {"name": "fd", "full_name": "sharkdp/fd", "stargazers_count": 40000, "description": "A simple, fast alternative to find"},
		{"name": "fd", "full_name": "old/fd", "archived": True, "stargazers_count": 7}]}, "fd")
	assert [item["repo"] for item in found] == ["sharkdp/fd", "other/FD"] and found[1]["description"] == "A b thing /b with marks", found
	question, choices = gittool.pick("fd", found)
	assert "2 repositories called fd" in question and "has checked none of them" in question and choices[0].startswith("sharkdp/fd, 40000 stars: A simple") and choices[-1] == gittool.NONE


class GitHub:
	"""What GitHub would answer, and what was asked of it."""

	def __init__(self):
		self.asked, self.downloads, self.fail, self.data = [], [], None, b""
		self.release = {"tag_name": "v10.2.0", "published_at": "2026-11-02T10:00:00Z", "assets": []}
		self.about = {"full_name": "sharkdp/fd", "description": "A simple, fast and user-friendly alternative to 'find'", "license": {"spdx_id": "Apache-2.0"}, "stargazers_count": 40000}

	def pack(self, files, tag="v10.2.0", name=None):
		# Something large beside the program, in the same top folder, so that the file is of a size VisionClaw takes.
		first = next(iter(files))
		top = first.split("/")[0] + "/" if "/" in first and not first.startswith("..") else ""
		made = io.BytesIO()
		with zipfile.ZipFile(made, "w") as z:
			for path, data in files.items():
				z.writestr(path, data)
			z.writestr(top + "README.md", b"read me " * 2000)
		self.data = made.getvalue()
		name = name or f"fd-{tag}-x86_64-pc-windows-msvc.zip"
		self.release = {"tag_name": tag, "published_at": "2026-11-02T10:00:00Z", "assets": [asset(name, size=len(self.data), digest=hashlib.sha256(self.data).hexdigest(), tag=tag)]}

	def fetch(self, url, limit):
		self.asked.append(url)
		if self.fail is not None:
			error = OSError("HTTP Error")
			error.code = self.fail
			raise error
		if "/search/repositories" in url:
			return json.dumps({"items": [{"name": "fd", "full_name": "sharkdp/fd", "stargazers_count": 40000, "description": "A simple, fast alternative to find"}]})
		if url.endswith("/releases/latest"):
			return json.dumps(self.release)
		return json.dumps(self.about)

	def download(self, url, dest, size=None, sha256=None, onProgress=None, cancel=None, hosts=None):
		assert hosts == gittool.HOSTS and url.startswith("https://github.com/sharkdp/fd/releases/download/"), (url, hosts)
		self.downloads.append(url)
		if len(self.data) != size or hashlib.sha256(self.data).hexdigest() != sha256:
			raise ValueError("The file did not arrive whole")
		with open(dest, "wb") as f:
			f.write(self.data)


def shelfOf(github, name="data"):
	tools = toolpacks.Tools(os.path.join(base, name, "tools"), run=None)
	return gittool.Shelf(tools, fetch=github.fetch, download=github.download, unpack=revtools._unpack)


def gettingAndRemoving():
	github = GitHub()
	github.pack({"fd-x/fd.exe": b"MZ" + bytes(500), "fd-x/LICENSE": b"Apache"})
	shelf = shelfOf(github)
	files = shelf.look("SHARKDP/FD")
	assert len(files) == 1 and files[0]["repo"] == "sharkdp/fd" and files[0]["licence"] == "Apache-2.0" and files[0]["version"] == "v10.2.0" and github.asked == [
		"https://api.github.com/repos/SHARKDP/FD", "https://api.github.com/repos/SHARKDP/FD/releases/latest"], (files, github.asked)
	found = files[0]
	question = gittool.question(found, folder=shelf.folderOf(found["repo"]))
	for part in ("Get the command-line tool fd from GitHub?", "fd-v10.2.0-x86_64-pc-windows-msvc.zip", "of release v10.2.0 of 2026-11-02 of the repository sharkdp/fd at github.com", "Its maker says of it: A simple, fast",
			"GitHub states the licence Apache-2.0.", "40000 people have marked it with a star", "Nobody at VisionClaw has checked this tool", "arrived whole, and not who made it or what it does",
			"Nothing is installed, Windows' PATH is not changed, and nothing of it is run now.", "To take it away again, say: remove fd."):
		assert part in question, (part, question)
	assert not github.downloads and not os.path.exists(shelf.root), "nothing is downloaded or made before the yes"
	worked, told = shelf.install(found, request="install fd from github.com/sharkdp/fd")
	path = os.path.join(shelf.root, "sharkdp-fd", "fd.exe")
	assert worked and os.path.isfile(path) and path in told and "Nothing of it was run" in told and sorted(os.listdir(shelf.root)) == ["sharkdp-fd"], (told, os.listdir(shelf.root))
	entry = shelf.oursOf("fd")
	assert entry["id"] == "github:sharkdp/fd" and entry["route"] == "github" and entry["path"] == path and entry["commands"] == ["fd"] and entry["version"] == "v10.2.0" and entry["sha256"] == found["sha256"]
	assert shelf.oursOf("sharkdp/fd") is entry and shelf.oursOf("FD.exe") is entry and shelf.oursOf("grep") is None
	# It is found by the name that is typed, by whoever looks for a tool; and the reading of the words knows it is here.
	shared = anytool.Shelf(shelf.tools)
	assert gittool.pathOf(shelf.tools, "fd") == path and shared.find("fd") == path and gittool.pathOf(shelf.tools, "bat") is None
	shared.tell()
	assert anytool.mine("fd")
	assert "VisionClaw got fd, release v10.2.0, from the repository sharkdp/fd at github.com" in shelf.infoText() and "install fd from github.com/sharkdp/fd" in shelf.infoText()
	# A newer release takes the older one's place, and the list keeps one tool.
	github.pack({"fd-y/fd.exe": b"MZ" + bytes(700)}, tag="v10.3.0")
	newer = shelf.look("sharkdp/fd")[0]
	assert gittool.question(newer, "v10.2.0").startswith("Update fd from release v10.2.0 to v10.3.0?")
	worked, told = shelf.install(newer)
	assert worked and os.path.getsize(path) == 702 and len(shelf.ours()) == 1 and shelf.oursOf("fd")["version"] == "v10.3.0" and sorted(os.listdir(shelf.root)) == ["sharkdp-fd"], told
	# A file that does not arrive whole, or holds no program, is not kept; the release that was here stays.
	github.data = github.data[:-1] + b"x"
	worked, told = shelf.install(newer)
	assert not worked and "Nothing was kept" in told and os.path.getsize(path) == 702 and sorted(os.listdir(shelf.root)) == ["sharkdp-fd"], (told, os.listdir(shelf.root))
	github.pack({"fd-z/readme.txt": b"no program"}, tag="v10.4.0")
	worked, told = shelf.install(shelf.look("sharkdp/fd")[0])
	assert not worked and "holds no program for Windows called fd" in told and os.path.getsize(path) == 702 and sorted(os.listdir(shelf.root)) == ["sharkdp-fd"], told
	# A zip whose names lead outside its folder is refused.
	github.pack({"../../out.exe": b"MZ", "fd.exe": b"MZ"}, tag="v10.5.0")
	worked, told = shelf.install(shelf.look("sharkdp/fd")[0])
	assert not worked and not os.path.exists(os.path.join(base, "out.exe")) and not os.path.exists(os.path.join(base, "data", "out.exe")) and sorted(os.listdir(shelf.root)) == ["sharkdp-fd"], told
	# What GitHub refuses is said and never tried again; a repository that is not there, or has no release, too.
	github.fail = 403
	for call in (lambda: shelf.look("sharkdp/fd"), lambda: shelf.search("fd")):
		asked = len(github.asked)
		try:
			call()
			raise AssertionError("not refused")
		except gittool.GitError as e:
			assert "60 an hour" in str(e) and len(github.asked) == asked + 1, str(e)
	github.fail = 404
	try:
		shelf.look("nobody/nothing")
		raise AssertionError("found")
	except gittool.GitError as e:
		assert str(e) == gittool.notHere("nobody/nothing")
	github.fail = None
	assert [item["repo"] for item in shelf.search("fd")] == ["sharkdp/fd"] and github.asked[-1] == "https://api.github.com/search/repositories?q=fd+in:name&per_page=30"
	# Removed: its folder is gone, the list says so, and it is no longer found. A folder elsewhere is never deleted.
	assert "Its folder " + os.path.join(shelf.root, "sharkdp-fd") + " is deleted." in shelf.removeQuestion(entry)
	entry = shelf.oursOf("fd")
	worked, told = shelf.remove(entry)
	assert worked and told == "fd was removed from this computer." and not os.path.exists(os.path.join(shelf.root, "sharkdp-fd")) and shelf.oursOf("fd") is None and shared.find("fd") is None
	assert shelf.tools.record("github:sharkdp/fd")["state"] == toolpacks.REMOVED
	outside = os.path.join(base, "Mine")
	os.makedirs(outside)
	worked, told = shelf.remove({"name": "x", "folder": outside})
	assert not worked and os.path.isdir(outside) and "does not delete it" in told
	# What a download that was cut short left is swept when VisionClaw starts, and nothing else.
	for name in ("a-b.incoming", "c-d.leaving", "kept-tool"):
		os.makedirs(os.path.join(shelf.root, name))
	with open(os.path.join(shelf.root, "download-x.zip"), "wb") as f:
		f.write(b"x")
	shelf.clean()
	assert sorted(os.listdir(shelf.root)) == ["kept-tool"], os.listdir(shelf.root)


def fromWordsToAnswer():
	"""tooltools.py with stand-ins for NVDA and for GitHub: looked for, the repository chosen by the user, asked, got, found, removed; a no downloads nothing."""
	import types
	sys.modules["config"] = types.SimpleNamespace(conf={"visionClaw": {}})
	import visionClaw
	visionClaw.taketools = sys.modules["visionClaw.taketools"] = types.SimpleNamespace(kitFor=lambda plugin: types.SimpleNamespace(infoText=lambda: "", ours=lambda ident: False))
	from visionClaw import tooltools
	from visionClaw.claw import task as taskModule
	github = GitHub()
	github.pack({"fd-x/fd.exe": b"MZ" + bytes(500)})
	shelf = shelfOf(github, "words")
	tooltools.gitShelfFor = lambda plugin: shelf
	asked, answers, agreed = [], [], []

	def ask(question, choices):
		asked.append((question, list(choices)))
		return answers.pop(0)
	plugin = types.SimpleNamespace(tools=shelf.tools, dataDir=os.path.join(base, "words"), clawAsk=ask)
	made = {}
	tooltools.register(lambda name, description, fn, fields, **options: made.update({name: fn}), plugin, lambda *a, **k: None, None, None, lambda question: agreed.append(question))

	def say(words, *said):
		asked.clear()
		answers[:] = said
		found = toolpacks.wish(words)
		task = taskModule.Task(words)
		try:
			return made[found["job"]](task, words), task
		except Exception as e:
			if type(e).__name__ != "ToolError":
				raise
			return str(e), task
		finally:
			assert not answers, (words, answers)
	# The tool named without its repository: plain code finds the repositories called so, and the user says which; then the question, and a no downloads nothing.
	told, task = say("install the command line tool fd from github", 0, 1)
	assert told == "You said no, so nothing was downloaded." and not github.downloads and "repositories called fd" in asked[0][0] and asked[1][0].startswith("Get the command-line tool fd from GitHub?") and asked[1][1] == ["Yes, get it", "No"], (told, asked)
	assert any("Looking on GitHub for fd. Nothing is downloaded before you are asked." in text for _at, _kind, text in task.log)
	told, task = say("install the command line tool fd from github", 1)
	assert told == "You chose none, so nothing was downloaded." and not github.downloads
	# The repository named: one question, then it is here, found by its name, and in the list.
	told, task = say("install fd from github.com/sharkdp/fd", 0)
	path = os.path.join(shelf.root, "sharkdp-fd", "fd.exe")
	assert len(asked) == 1 and os.path.isfile(path) and path in told and len(github.downloads) == 1 and anytool.mine("fd"), (told, asked)
	assert shelf.oursOf("fd")["request"] == "install fd from github.com/sharkdp/fd"
	told, task = say("is fd installed")
	assert told == f"Yes, fd is on this computer, at {path}.", told
	# Asked for again: it is here in its newest release, and nothing is asked or downloaded.
	told, task = say("update fd from github.com/sharkdp/fd")
	assert told == "fd is here in its newest release, v10.2.0. Nothing was downloaded." and not asked and len(github.downloads) == 1
	# Removed in words, after a question that is always asked.
	told, task = say("remove fd")
	assert told == "fd was removed from this computer." and len(agreed) == 1 and "Its folder" in agreed[0] and not os.path.exists(path) and not anytool.mine("fd"), (told, agreed)
	# What GitHub says no to is said, and nothing is asked of the user.
	github.fail = 403
	told, task = say("install fd from github.com/sharkdp/fd")
	assert "60 an hour" in told and not asked


# How many of the 14 held-out wordings were read as written at their first run, on 2026-12-24.
HELD_AT_FIRST = 12


def olderRequests():
	"""No request that was asked of VisionClaw before is taken."""
	import oldersets
	older = oldersets.texts(("tools-github",))
	taken = [(name, text) for text, name in older.items() if gittool.wish(text) is not None]
	assert len(older) > 3000 and not taken, (len(older), taken[:10])


def main():
	try:
		olderRequests()
		choosing()
		gettingAndRemoving()
		words()
		fromWordsToAnswer()
	finally:
		shutil.rmtree(base, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	if "--held" in sys.argv:
		print(score("held"))
	else:
		main()
