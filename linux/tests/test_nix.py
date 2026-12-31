# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Command-line tools through Nix (onlinux/nixtools.py), with the real Nix and the real list of packages: what is asked, a no,
an install into the user's own profile, the tool at work, and its removal; and a tool from a GitHub releases page.

  python3 linux/tests/test_nix.py STORE_PATH

STORE_PATH is what package.nix built. It goes online, and installs into the profile of a home folder made for the test.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest

PACKAGE = os.path.abspath(sys.argv.pop(1))
PLUGIN = os.path.join(PACKAGE, "share", "linda", "addons", "visionClaw", "globalPlugins", "visionClaw")
BASE = tempfile.mkdtemp(prefix="vc-nix-")
HOME = os.path.join(BASE, "home")
os.makedirs(HOME)
for name in [name for name in os.environ if name.startswith("XDG_")]:
	del os.environ[name]
os.environ["HOME"] = HOME
os.environ["PATH"] = os.pathsep.join([os.path.join(HOME, ".nix-profile", "bin"), os.path.join(HOME, ".local", "state", "nix", "profile", "bin"), os.environ["PATH"]])
package = types.ModuleType("visionClaw")
package.__path__ = [PLUGIN]
sys.modules["visionClaw"] = package
sys.modules.setdefault("logHandler", types.SimpleNamespace(log=None))
from visionClaw import net, psrun  # noqa: E402
from visionClaw.claw import anytool, gittool, goose, host, languages, revtools, task, toolpacks, tools  # noqa: E402
from visionClaw.onlinux import appnames, archives, nixtools  # noqa: E402

# The package that brings each of appnames.PACKAGES, also where nixpkgs keeps it with its desktop.
_PLACES = """p: let
	l = p.lib;
	tried = path: let found = builtins.tryEval (let one = l.attrByPath (l.splitString "." path) null p; in if one == null then null else (l.getBin one).outPath); in if found.success then found.value else null;
	place = name: l.findFirst (one: one != null) null (map tried [ name "mate.${name}" "xfce.${name}" "gnome.${name}" "lxqt.${name}" ]);
in l.genAttrs [ %s ] place"""


class Plugin:
	"""What the tools use of VisionClaw: its questions, answered here."""

	def __init__(self):
		self.asked, self.answers = [], []

	def clawAsk(self, question, choices):
		self.asked.append((question, list(choices)))
		return self.answers.pop(0)


def job(_what, work):
	return work()


class Names(unittest.TestCase):
	def test_programs(self):
		"""Each program VisionClaw knows by name is a file of that name in its package: read from the lists of files the
		cache of nixpkgs has, so nothing is downloaded but these lists."""
		names = " ".join(f'"{name}"' for name in appnames.PACKAGES)
		done = subprocess.run(
			["nix", "--extra-experimental-features", "nix-command flakes", "eval", "--json", f"github:NixOS/nixpkgs/{os.environ['NIXPKGS_REV']}#legacyPackages.x86_64-linux", "--apply", _PLACES % names],
			capture_output=True, text=True, timeout=600)
		self.assertEqual(done.returncode, 0, done.stderr[-3000:])

		def files(entry):
			for name, inside in entry.get("entries", {}).items():
				yield name
				yield from files(inside)
		wrong = []
		for package, place in json.loads(done.stdout).items():
			listed = subprocess.run(["curl", "-sSfL", "--compressed", f"https://cache.nixos.org/{os.path.basename(place or '-')[:32]}.ls"], capture_output=True, timeout=120)
			try:
				there = set(files(json.loads(listed.stdout)["root"]))
			except (ValueError, KeyError):
				wrong.append(f"{package}: no list of its files ({place}) {listed.stderr[-100:]!r}")
				continue
			for program in appnames.PACKAGES[package]:
				if not {program, f".{program}-wrapped", f"..{program}-wrapped-wrapped"} & there:
					wrong.append(f"{package}: no file {program}")
		listed = {program for programs in appnames.PACKAGES.values() for program in programs}
		wrong += [f"{program}: in no package" for program in appnames.KNOWN if program not in listed and program != "vivaldi-bin"]  # its package is not free, so there is no list; the name is in nixpkgs' own file for it
		self.assertEqual(wrong, [])


class Tools(unittest.TestCase):
	def setUp(self):
		self.tools = toolpacks.Tools(os.path.join(BASE, "tools"), run=psrun.native)
		self.shelf, self.plugin, self.task = anytool.shelf(self.tools), Plugin(), task.Task("install it")

	def get(self, name, *answers, **options):
		self.plugin.answers = list(answers)
		started = time.monotonic()
		try:
			return nixtools.get(self.plugin, self.task, self.shelf, name, f"install {name}", job=job, **options)
		finally:
			print(f"--- {name}: {time.monotonic() - started:.0f} s\n" + "\n".join(question for question, _choices in self.plugin.asked[-1:]), flush=True)

	def test_1_aToolComesAndGoes(self):
		self.assertIsInstance(self.shelf, nixtools.Shelf)
		self.assertIsNone(self.shelf.find("jo"))
		path, said = self.get("jo", 1)
		self.assertEqual((path, said), (None, anytool.SAID_NO))
		question, choices = self.plugin.asked[-1]
		for part in ("Install jo, version ", "VisionClaw's makers have not checked this tool", "Its website is ", "its licence is ", "to download", "into your own profile", "To remove it again, say: remove jo."):
			self.assertIn(part, question)
		self.assertEqual(choices[1], anytool.NO)
		self.assertIsNone(self.shelf.find("jo"), "a no installs nothing")
		self.assertFalse(self.shelf.nix.elements())

		path, said = self.get("jo", 0)
		print(path, said)
		self.assertIn("is installed. Its command is jo.", said)
		self.assertEqual(subprocess.run([path, "a=1"], capture_output=True, text=True).stdout.strip(), '{"a":1}')
		entry = self.shelf.oursOf("jo")
		self.assertEqual((entry["commands"], entry["route"], entry["state"]), (["jo"], "nix", toolpacks.INSTALLED))
		self.assertIn("remove jo", self.shelf.infoText())
		self.assertEqual(self.get("jo")[1], anytool.here("jo", path), "one that is here is not asked about")
		self.assertIn("is up to date", self.get("jo", update=True)[1])

		self.assertIn("Nix takes it out of your profile", self.shelf.removeQuestion(entry))
		self.assertTrue(self.shelf.remove(entry)[0])
		self.assertIsNone(self.shelf.find("jo"))
		self.assertFalse(self.shelf.nix.elements() or self.shelf.ours())

	def test_2_whatIsNotInstalled(self):
		with self.assertRaisesRegex(tools.ToolError, "not free software"):
			self.get("command line tool unrar".split()[-1])
		self.assertFalse(self.plugin.asked, "what Nix would not install is not asked about")
		for name in ("jo;id", "../jo", "$(id)", "jo --impure"):
			self.assertEqual(nixtools.attrOf(name), "", name)
			self.assertIsNone(self.shelf.nix.facts(name))
		ran = subprocess.run(["sh", "-c", "command -v true"], capture_output=True, text=True).stdout.strip()
		path, said = self.get("true")
		self.assertTrue(path and ran and "already" in said, said)

	def test_3_stopping(self):
		cancel = threading.Event()
		cancel.set()
		with self.assertRaisesRegex(nixtools.NixError, "You stopped it"):
			nixtools.Nix(psrun.native).facts("hello", cancel)

	def test_4_theToolsThatTakeAProgramApart(self):
		"""Each is in the list, may be installed, and the smallest one is found after it came."""
		kit = nixtools.Kit(os.path.join(BASE, "apart"), self.tools, psrun.native, net.download)
		for ident, attrs in nixtools._APART.items():
			facts = next((found for found in map(kit.nix.facts, attrs) if found), None)
			self.assertTrue(facts, ident)
			self.assertEqual(nixtools._may(facts), "", ident)
			print(f"{ident}: {facts['id']} {facts['version']}, {nixtools.sizes(facts)}")
		self.assertIn("rizin", revtools.question([revtools.RIZIN], [revtools.JAVA]).lower())
		self.assertFalse(kit.ours(revtools.RIZIN))
		kit.get(revtools.RIZIN, "take it apart")
		self.assertTrue(kit.ours(revtools.RIZIN))
		done = psrun.native(kit.find(revtools.RIZIN), ["-v"])
		self.assertEqual(done.exit, 0, done.err)
		self.assertTrue(kit.remove(revtools.RIZIN)[0])
		self.assertEqual(kit.find(revtools.RIZIN), "")

	def test_5_whatAJobNeeds(self):
		"""What Goose, Git and a language are installed with: the same question, a no that ends the job, and all that a package needs beside it."""
		sys.modules.setdefault("visionClaw.nvdatools", types.SimpleNamespace(UserSaidNo=type("UserSaidNo", (Exception,), {})))
		sys.modules.setdefault("visionClaw.tooltools", types.SimpleNamespace(shelfFor=lambda plugin: anytool.shelf(plugin.tools)))
		self.plugin.tools, self.plugin.board = self.tools, None
		# The computers of GitHub have Node, Java, Go and more of their own, about which nothing would be asked.
		self.addCleanup(os.environ.__setitem__, "PATH", os.environ["PATH"])
		os.environ["PATH"] = os.path.dirname(shutil.which("nix"))
		self.addCleanup(setattr, host, "_folders", host._folders)
		mine = [folder for folder in host._folders() if folder.startswith(HOME)]
		host._folders = lambda: mine
		self.plugin.answers = [1]
		with self.assertRaises(sys.modules["visionClaw.nvdatools"].UserSaidNo):
			nixtools.bring(self.plugin, self.task, goose.PACKAGES[goose.GOOSE], "It writes programs for you.", job)
		question = self.plugin.asked[-1][0]
		print(question, flush=True)
		self.assertIn("Install Goose, version ", question)
		self.assertFalse(self.shelf.nix.elements())
		for ident in (languages.NODE, languages.JAVA, languages.GO, languages.CSHARP, languages.RUST, languages.C):
			self.plugin.answers = [1]
			with self.assertRaises(sys.modules["visionClaw.nvdatools"].UserSaidNo):
				nixtools.bring(self.plugin, self.task, languages.PACKAGES[ident], "", job)
			print(self.plugin.asked[-1][0].splitlines()[0], flush=True)
		self.plugin.answers = [0]
		said = nixtools.bring(self.plugin, self.task, languages.PACKAGES[languages.GO], "", job)
		print(said)
		self.assertIn("go version", subprocess.run([host.program("go"), "version"], capture_output=True, text=True).stdout)
		entry = self.shelf.oursOf("go")
		self.assertTrue(self.shelf.remove(entry)[0])
		self.assertFalse(self.shelf.nix.elements())

	def test_6_fromGitHub(self):
		"""A tool from the maker's releases page: the file for Linux, checked and unpacked, starts; one that needs another system's loader is not kept."""
		def fetch(url, limit):
			return net.fetchText(url, limit=limit, hosts=gittool.HOSTS)
		shelf = gittool.Shelf(self.tools, fetch=fetch, download=net.download, unpack=archives.unpack)
		try:
			files = shelf.look("sharkdp/fd", "x64")
		except gittool.GitError as e:
			self.skipTest(f"GitHub did not answer: {e}")
		self.assertEqual([one["file"] for one in files if "musl" not in one["file"] or "linux" not in one["file"]], [])
		worked, said = shelf.install(files[0], "get fd from GitHub")
		self.assertTrue(worked, said)
		path = gittool.pathOf(self.tools, "fd")
		self.assertIn("fd ", subprocess.run([path, "--version"], capture_output=True, text=True).stdout)
		self.assertTrue(shelf.remove(shelf.oursOf("sharkdp/fd"))[0])
		self.assertFalse(os.path.exists(path))


class Archives(unittest.TestCase):
	def test_loader(self):
		python = os.path.realpath(host.program("python3"))
		self.assertIn("ld-linux", archives.loader(python))
		self.assertEqual(archives.cannotStart(python), "")
		with open(python, "rb") as f:
			data = f.read()
		other = os.path.join(BASE, "other")
		with open(other, "wb") as f:
			f.write(data.replace(archives.loader(python).encode(), b"/lib64/ld-nowhere.so.2".ljust(len(archives.loader(python)), b"\0"), 1))
		self.assertIn("other Linux distributions", archives.cannotStart(other))


if __name__ == "__main__":
	unittest.main(verbosity=2)
