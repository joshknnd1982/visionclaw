# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real Janas-LLM engine through VisionClaw's own code, outside NVDA (docs/PLAN-janas-lookatmyquant.md, phase J8):
got, checked, tested and timed by janasupdate.Keeper, used by claw/runtime.py as in NVDA, and removed again. Unlike
tests/live_janas.py, which starts Janas in its own way, nothing here takes the place of the add-on's code. get goes
online and downloads about 78 MB: only with the owner's yes at that moment. Never while another session measures on the
graphics card, never part of run_all.py.

  python -u tests/live_janas_own.py look   DATA MODELS VISION CODER
  python -u tests/live_janas_own.py get    DATA MODELS VISION CODER
  python -u tests/live_janas_own.py run    DATA MODELS VISION CODER SCRIPT [arguments of the script ...]
  python -u tests/live_janas_own.py remove DATA MODELS VISION CODER

DATA is a scratch folder that stands for VisionClaw's data; never the real one. MODELS is the folder of the models,
which is only read. SCRIPT is another live script, as tests/eval_routing.py; its models run in Janas, a mixture of
experts only, as VisionClaw decides it. VC_ENGINE names a folder with llama.cpp for the comparison get makes; the engine
in addon/engine where it is not set.
"""
import builtins
import logging
import os
import runpy
import sys
import threading
import types

import harness

builtins._ = lambda text: text
_log = logging.getLogger("visionClaw-live")
_log.debugWarning = _log.warning
conf = {"visionModel": "", "coderModel": "", "backend": "auto", "engineKind": "janas", "picturesModel": ""}
for name, attributes in (
		("addonHandler", {"initTranslation": lambda: None}),
		("config", {"conf": {"visionClaw": conf}}),
		("globalVars", {"appArgs": types.SimpleNamespace(secure=False)}),
		("ui", {"message": print}),
		("wx", {"CallAfter": lambda fn, *a, **k: fn(*a, **k), "CallLater": lambda ms, fn, *a: None}),
		("logHandler", {"log": _log})):
	module = types.ModuleType(name)
	module.__dict__.update(attributes)
	sys.modules.setdefault(name, module)

from visionClaw import engineupdate, hardware, janasupdate  # noqa: E402
from visionClaw.claw import catalog, changes, debuglog, enginekinds, janas, runtime  # noqa: E402

ENGINE = os.environ.get("VC_ENGINE") or harness.ENGINE_DIR


class Job:
	def __init__(self):
		self.last = ""

	def setActivity(self, text):
		# A download says every percent; here every tenth is enough.
		if text != self.last and ("percent" not in text or text.split(" percent")[0].endswith("0")):
			print("  " + text, flush=True)
		self.last = text


class Plugin:
	"""The few parts of the add-on that janasupdate.Keeper works with, each the add-on's own class."""

	def __init__(self, data, models):
		self.engineDir = ENGINE
		self.runtime = runtime.ModelRuntime(ENGINE, catalog.Catalog(models), lambda: conf, hardware.freeMemoryGb)
		self.changes = changes.ChangeLog(os.path.join(data, "changes.json"))
		self.engines = engineupdate.Keeper(self, ENGINE, data, conf)
		self.janas = janasupdate.Keeper(self, data)


def runScript(plugin, script, args):
	"""Another live script with VisionClaw's own runtime told what the add-on tells it: that the user chose Janas."""
	keeper = plugin.janas
	if keeper.using() is None:
		raise SystemExit("Janas is not in this folder: run get first.")

	class JanasRuntime(runtime.ModelRuntime):
		def __init__(self, engineDir, models, settings, *_more, **_named):
			super().__init__(engineDir, models, lambda: dict(settings(), engineKind=enginekinds.JANAS_ID), hardware.freeMemoryGb)
			self.useJanas(keeper.using(), keeper.root, keeper._state().get("gpu") is not False, keeper.opens)

		def stop(self, *args, **named):
			running = [slot for slot in self.slots() if runtime._isJanas(self.engines[slot]) and self.engines[slot].running]
			print(f"Ran in Janas at the end: {', '.join(running) or 'NOTHING, so this run did not measure Janas'}", flush=True)
			return super().stop(*args, **named)

	runtime.ModelRuntime = JanasRuntime
	sys.argv = [script] + args
	runpy.run_path(script, run_name="__main__")


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 6 or sys.argv[1] not in ("look", "get", "run", "remove"):
		sys.exit(__doc__)
	what, data, models, conf["visionModel"], conf["coderModel"] = sys.argv[1:6]
	data = os.path.abspath(data)
	if os.path.exists(os.path.join(os.path.dirname(data), "manifest.ini")):
		sys.exit("DATA is the data folder of an add-on. Give a scratch folder.")
	os.makedirs(data, exist_ok=True)
	debuglog.start(os.path.join(data, "logs"))
	plugin = Plugin(data, models)
	keeper = plugin.janas
	keeper.start()
	try:
		if what == "run":
			runScript(plugin, sys.argv[6], sys.argv[7:])
		elif what == "remove":
			gone, freed, stayed = keeper.remove(keeper.all())
			print(f"Removed {[item['version'] for item in gone]}, {freed // 2 ** 20} MB; still there: {[item['version'] for item in stayed]}")
		else:
			found = keeper.look()
			print(janas.question(found, keeper.using(), "") if found else janas.newestText(keeper.using()))
			if found and what == "get":
				said, here = keeper.get(found, "live test", Job(), threading.Event())
				print(said)
				print("It is here now." if here else "It is NOT here.")
				print(keeper.infoText())
	finally:
		plugin.runtime.stop()


if __name__ == "__main__":
	main()
