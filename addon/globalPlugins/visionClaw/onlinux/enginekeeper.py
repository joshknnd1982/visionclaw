# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the engine the models run in is llama.cpp's server as the system's packages have it, not a file that
# comes with VisionClaw or that VisionClaw downloads: on NixOS a program from elsewhere does not even start, and the system
# keeps its packages up to date, checked and all together. So VisionClaw looks for no newer build, downloads none and
# removes none; everything else, which engine runs and what it knows, is as on Windows (engineupdate.py).
#
# package.nix writes what the engine says of itself, its build and its options, into linux-paths.json when it is built, so
# that no program is run for it when Linda starts. An engine from elsewhere (the PATH, VISIONCLAW_LLAMA_SERVER) is asked
# once, when it is first needed.

import os
import subprocess

from ..claw import debuglog, engines, host
from ..engineupdate import Keeper as _Keeper
from ..engineupdate import _run

OF_SYSTEM = (
	"The engine, llama.cpp's server, comes with the system's packages here, so VisionClaw does not download, update or remove it itself. "
	"A newer one comes with a newer VisionClaw package or with the system's updates.")


def _library(folder):
	"""libllama.so of an engine: beside its folder bin, as packages have it, or in the same folder, as llama.cpp's own builds."""
	for path in (os.path.join(os.path.dirname(folder), "lib", "libllama.so"), os.path.join(folder, "libllama.so")):
		if os.path.isfile(path):
			return path
	return ""


class Keeper(_Keeper):
	def __init__(self, plugin, bundledDir, dataDir, conf):
		super().__init__(plugin, bundledDir, dataDir, conf)
		self._asked = {}

	def _facts(self, path):
		"""The build and options of the engine at a path: what the package wrote, else what it says itself. {} for nothing."""
		known = host.paths().get("engine")
		if isinstance(known, dict) and known.get("program") == path:
			return known
		if path not in self._asked:
			facts = {}
			try:
				facts = engines.parseVersion(_run(path, ["--version"], 30)) or {}
				facts["flags"] = sorted(engines.flagsIn(_run(path, ["--help"], 30)) & set(engines.RECORDED))
			except (OSError, subprocess.SubprocessError) as e:
				debuglog.error("engine", f"The engine {path} did not say what it is", e)
			self._asked[path] = facts
		return self._asked[path]

	def all(self):
		path = host.program(engines.EXE)
		if not path:
			return []
		facts = self._facts(path)
		return [dict(facts, build=int(facts.get("build") or 0), dir=os.path.dirname(path), bundled=True)]

	def using(self):
		return (self.all() or [None])[0]

	def ffmpegs(self):
		return []

	def ffmpegDir(self):
		return os.path.dirname(host.program("ffmpeg"))

	def knows(self, architecture):
		"""Whether the engine knows a model architecture, from its library libllama.so, as from llama.dll on Windows."""
		using = self.using()
		path = _library(using["dir"]) if using else ""
		if not path:
			return False
		try:
			stamp = os.path.getmtime(path)
			if self._dll[:2] != (path, stamp):
				with open(path, "rb") as f:
					self._dll = (path, stamp, f.read())
		except OSError:
			return False
		return engines.knows(self._dll[2], architecture)

	def olderName(self):
		return ""

	def infoText(self):
		using = self.using()
		if using is None:
			return host.words(_missing())
		tuner = getattr(self.plugin, "tuner", None)
		version = f", version {using['version']}, commit {using['commit']}" if using.get("version") and using.get("commit") else ""
		lines = [
			"VisionClaw runs its models with llama.cpp's server, the engine of the llama.cpp project, under the MIT licence.",
			f"The engine in use is {engines.named(using) if using['build'] else 'llama.cpp'}{version}. It is in {using['dir']}.",
			OF_SYSTEM,
			"FFmpeg, for video, is on this computer." if self.ffmpegDir() else "FFmpeg, which it needs for video, is not on this computer.",
			tuner.infoText() if tuner is not None else ""]
		return " ".join(line for line in lines if line)

	def startLater(self):
		"""No daily look: the system's updates bring a newer engine."""

	def check(self):
		import ui
		ui.message(OF_SYSTEM)

	def lookEngine(self):
		raise OSError(OF_SYSTEM)

	lookFfmpeg = lookEngine

	def removeChecked(self, found):
		return [], 0, list(found)


def _missing():
	from ..claw import runtime
	return runtime.ENGINE_MISSING
