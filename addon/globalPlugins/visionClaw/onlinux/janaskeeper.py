# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - Janas-LLM, the second engine a model can run in (claw/janas.py). It is built from its own source as
# a part of the package, as llama.cpp is, and is there from the start; so nothing is downloaded, updated or deleted here.
# Everything else is as on Windows (janasupdate.py): it is used only where the user says so, its own check of the graphics
# chip is run before that, and it is tested and timed beside llama.cpp where the user asks for it.

import os
import subprocess

import addonHandler

from .. import engineupdate, net
from ..claw import debuglog, enginekinds, host, janas
from ..engineupdate import TestFailed
from ..janasupdate import Keeper as _Keeper
from ..janasupdate import _short

addonHandler.initTranslation()


class Keeper(_Keeper):
	def all(self):
		"""The one the package brought, as its record; package.nix asked it for its version and its options."""
		here = host.paths().get("janas")
		if not isinstance(here, dict) or not all(os.access(os.path.join(here.get("dir") or "", name), os.X_OK) for name in (janas.EXE, janas.CHIPS_EXE, janas.FILE_EXE)):
			return []
		return [dict(here)]

	def look(self):
		return None

	def checkChip(self):
		"""Whether Janas's own check found the graphics chip to compute rightly: asked once for each version, and again never. Without a yes the processor does all of it."""
		here, state = self.using(), self._state()
		if here is None or state.get("gpuOf") == here["version"]:
			return state.get("gpu") is True
		try:
			chip = janas.chipOk(engineupdate._run(os.path.join(here["dir"], janas.CHIPS_EXE), []))
		except (OSError, subprocess.SubprocessError) as e:
			debuglog.error("engine", "Janas's check of the graphics chip did not run", e)
			chip = None
		self._saveState(gpu=chip is True, gpuOf=here["version"])
		return chip is True

	def testNow(self, ask, request, cancel):
		"""For "get the Janas engine": it is here, and is tested and timed with a model after a question. The sentence for the user."""
		here = self.using()
		if here is None:
			return janas.NOT_HERE
		said = f"{janas.named(here)} came with VisionClaw's package, so nothing needs to be downloaded."
		models = [(entry, path) for entry, path in self.models() if self.askOpens(path) is not False]
		if not models:
			self.checkChip()
			return f"{said} {janas.modelLine([])} {janas.FOR_WHOM}"
		if ask(f"{said} {janas.FOR_WHOM} Test it now with {_short(models[0][0])}, and time it beside llama.cpp? That can take a few minutes. llama.cpp stays the engine in use until you say otherwise.",
				[_("Yes, test it"), _("No")]) != 0:
			return f"{said} You said no, so it was not tested. Say \"switch to Janas\" to use it."
		job = engineupdate._job(self.plugin, _("getting Janas-LLM"), cancel)
		try:
			_flags, test = self._check(here["dir"], here, job, cancel)
			self._saveState(gpuOf=here["version"])
		except net.Cancelled:
			return "You stopped the test. Your models run as before."
		except TestFailed as e:
			return f"{janas.named(here)} did not pass VisionClaw's test: {str(e).rstrip('.')}. It is not used. Your models run in llama.cpp as before."
		finally:
			engineupdate._end(self.plugin, job)
		self.apply()
		return janas.adoptedText(here, janas.timingText(test))

	def setAside(self, request):
		"""For "remove the Janas engine": it is a part of the package, so it is no longer used, and stays."""
		used = self.chosen() and self.choose(enginekinds.LLAMA_ID, request)
		return f"{janas.named(self.using())} is a part of VisionClaw's package and goes only with it. " + (janas.LEFT if used else "It is not in use: your models run in llama.cpp.")

	def remove(self, found):
		if self.chosen():
			self.choose(enginekinds.LLAMA_ID, "")
		self.apply()
		return [], 0, list(found)
