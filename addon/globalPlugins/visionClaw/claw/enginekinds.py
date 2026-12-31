# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - one way to talk to any engine that runs a model (docs/PLAN-janas-lookatmyquant.md, J2; shared with
# docs/PLAN-magnitude.md, M2). An engine is a program VisionClaw starts, watches and ends as it does llama.cpp's server
# (engine.py: in VisionClaw's job object, below normal priority, its output in a file, one port on this computer only), and
# asks through OpenAI's chat address. What differs between engines is said here as data and small functions, a Kind for
# each: the program and its arguments, what its health answer means, whether it wants a key, what is changed in a request
# before it is sent, and what its own figures are called.
#
# To add an engine: a subclass of Kind with what differs, in the module that knows the engine (claw/janas.py), a line in
# KINDS by its ident, and a case in tests/test_enginekinds.py that asks a stand-in server as that engine's own page says it
# answers. engine.py is not changed for it. Plain code only; no NVDA dependencies.

from . import host

LLAMA_ID, JANAS_ID, MAGNITUDE_ID = "llama", "janas", "magnitude"


class Kind:
	"""llama.cpp's server, and what every other engine is unless it says otherwise."""

	ident = LLAMA_ID
	# As the user hears it.
	name = "llama.cpp"
	exe = "llama-server" if host.LINUX else "vcengine.exe"
	# Whether each start makes a key of its own, sent with every request, so that no other program can use the engine.
	keyed = False
	# Seconds a start may take before it is given up.
	startSeconds = 180

	def arguments(self, port, model, mmproj, choice, context, extra):
		"""The arguments of a start, after the program. choice: what claw/backend.py, or the engine's own module, says of
		where the model runs. extra: what is added to every start (claw/engines.extraArgs)."""
		found = ["-m", model, "--host", "127.0.0.1", "--port", str(port), "-c", str(context), "-np", "1", "--no-webui"]
		if mmproj:
			found += ["--mmproj", mmproj]
		return found + list(choice) + list(extra)

	def environment(self, key):
		"""What is set in the engine's environment besides what the runtime asks for: {name: value}."""
		return {}

	def ready(self, health):
		"""Whether what the health address answered means that a request will be answered."""
		return isinstance(health, dict) and health.get("status") == "ok"

	def headers(self, key):
		return {"Authorization": "Bearer " + key} if key else {}

	def request(self, body):
		"""The request as this engine takes it."""
		return body

	def figures(self, message):
		"""The engine's own figures in one message of the stream, under llama.cpp's names (claw/speed.py), or None:
		prompt_n, prompt_ms, cache_n, predicted_n, predicted_ms, prompt_per_second, predicted_per_second."""
		found = message.get("timings")
		return found if isinstance(found, dict) else None


LLAMA = Kind()


def kinds():
	"""{ident: Kind} of every engine VisionClaw can start a model with."""
	from . import janas
	return {LLAMA_ID: LLAMA, JANAS_ID: janas.KIND}


def kind(ident):
	"""The Kind of this ident; llama.cpp for one that is not known."""
	return kinds().get(ident, LLAMA)
