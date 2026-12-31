# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - chains of skills in words (claw/skillchain.py says what a chain is; docs/skillschain.md, Part 06):
# saying which chains there are and what one does, making one from the user's own words, turning one off or on, and
# deleting one, all from the Ask VisionClaw window. Running a chain is no tool: the orchestrator runs it where the
# user's words start it or name it ("run the chain ...").
# Everything here is read from the user's own words by plain code (skillchain.wish); no model fills in a form. A
# chain made in words holds only the steps the user said, each a job VisionClaw already has, found by the planner's
# own plain rules; a step whose job plain code cannot tell for certain is named, and nothing is saved. A chain is
# text: it holds no code, and every step of it that changes something still asks when it runs.

import os

import addonHandler

from .claw import planner, policy, skillchain
from .claw import host
from .claw.tools import FILE, VERBATIM, ToolError

addonHandler.initTranslation()


def register(plugin, add, text, onMain, confirm):
	"""The chain tools. add, text, onMain and confirm are the helpers of nvdatools.build."""

	def library():
		return plugin.chains

	def oneModel():
		try:
			return bool(policy.isOneModel(plugin.runtime))
		except Exception:
			return False

	def named(words):
		"""The chain the user's words name, or a ToolError that says there is none."""
		lib = library()
		found = lib.find(words) if words else None
		if found is None:
			raise ToolError(
				f"VisionClaw has no chain called {words}. To hear the chains it has, say: what chains do you have."
				if words else "Say which chain you mean, by its name. To hear the chains there are, say: what chains do you have.")
		return found

	def chainInfo(task, asked):
		lib = library()
		# The files are read again, so that a chain the user changed or added by hand is seen without NVDA starting anew.
		try:
			lib.reload()
		except Exception:
			pass
		wished = skillchain.wish(asked) or {}
		low = str(asked or "").lower()
		if "folder" in low and "open" in low:
			folder = lib.folder
			try:
				os.makedirs(folder, exist_ok=True)
				host.startfile(folder)
			except OSError as e:
				raise ToolError(f"The folder could not be opened ({e}). It is {folder}.")
			return f"Your chains folder is open. It is {folder}. Each chain is a folder with a file CHAIN.md in it."
		if wished.get("name"):
			found = named(wished["name"])
			return skillchain.describe(found, planner.label, oneModel(), lib.problems(found))
		return lib.listText()

	add("chain_info",
		"say which chains of steps VisionClaw has, or what one of them does step by step, or open the folder of the "
		"user's chains", chainInfo,
		{"asked": text("what the user asked for, in their own words", maxLength=400, auto=True)},
		looks=True, title="Looking at the chains", tell=VERBATIM)

	def saveChain(task, asked):
		wished = skillchain.wish(asked)
		if wished is None or wished["do"] != skillchain.MAKE:
			raise ToolError("Say: make a chain that, and then the steps one after the other, with then between them.")
		try:
			chain = skillchain.fromWords(wished, plugin.orchestrator.registry, getattr(task, "facts", None))
			problems = library().problems(chain)
		except skillchain.ChainError as e:
			raise ToolError(str(e))
		if problems:
			raise ToolError("The chain was not saved. " + " ".join(problems))
		steps = "\n".join(
			f"{number}. {link.words[:1].upper() + link.words[1:]}: {planner.label(link.recipe)}"
			for number, link in enumerate(chain.links, 1))
		# Translators: Asked before VisionClaw keeps a new chain of steps. {name} is its name, {steps} its steps, one to
		# a line, each in the user's words with the job VisionClaw does for it.
		confirm(_(
			"Save a new chain called {name}? Its steps:\n{steps}\nNothing is run now. To run it, say: run the chain "
			"{name}. Each step that changes something asks you when it runs.").format(name=chain.name, steps=steps))
		try:
			saved = library().save(chain)
		except (skillchain.ChainError, OSError) as e:
			raise ToolError(f"The chain could not be saved: {e}")
		return (
			f"Saved the chain {saved.name}, with {len(saved.links)} steps. Nothing was run. To run it, say: run the chain "
			f"{saved.name}. To hear its steps, say: what does the chain {saved.name} do. To remove it, say: delete the chain "
			f"{saved.name}.")

	add("save_chain",
		"make a new chain: the steps the user says, one after the other, kept under a name; nothing is run now",
		saveChain, {"asked": text("what the user asked for, in their own words", maxLength=1500, auto=True)},
		changes=True, title="Making the chain", tell=VERBATIM, readback=FILE)

	def manageChain(task, asked):
		lib = library()
		wished = skillchain.wish(asked)
		if wished is None or wished["do"] != skillchain.MANAGE:
			raise ToolError("Say what to do with which chain: turn off, turn on or delete, and the chain's name.")
		found = named(wished["name"])
		action = wished["action"]
		def turned(on):
			"""Turn it off or on, and look again: the file of chains turned off is read from the disk."""
			if lib.setOn(found.slug, on) is False:
				raise ToolError(
					f"The chain {found.name} was to be turned {'on' if on else 'off'}, but when the file of chains turned "
					f"off was read again it did not say so, so it may be {'off' if on else 'on'} after NVDA restarts.")

		if action == "turn on":
			turned(True)
			return f"The chain {found.name} is on."
		if action == "delete" and found.source != skillchain.YOURS:
			# Translators: Asked when the user wants to delete a chain that comes with VisionClaw. {name} is its name.
			confirm(_("The chain {name} comes with VisionClaw and cannot be deleted. Turn it off instead?").format(name=found.name))
			turned(False)
			return f"The chain {found.name} comes with VisionClaw, so it was turned off. It can be turned on again."
		if action == "turn off":
			turned(False)
			return f"The chain {found.name} is off. It can be turned on again."
		# Translators: Asked before one of the user's chains is deleted. {name} is its name.
		confirm(_("Delete your chain {name}? Its file is removed from this computer.").format(name=found.name))
		try:
			return lib.remove(found.slug)
		except (skillchain.ChainError, OSError) as e:
			raise ToolError(f"The chain could not be deleted: {e}")

	add("manage_chain", "delete one of the user's chains, or turn a chain off or on", manageChain,
		{"asked": text("what the user asked for, in their own words", maxLength=400, auto=True)},
		changes=True, title="Changing the chain", tell=VERBATIM, readback=FILE)
