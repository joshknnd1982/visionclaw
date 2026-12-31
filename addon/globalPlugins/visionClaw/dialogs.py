# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the models window (welcome, choosing and downloading models) and the description window.

import re
import threading

import addonHandler
import api
import gui
import ui
import wx
from .vclog import log

from . import checklist, net, sounds, speedui
from .claw import advice, catalog, chatfrom, fitcheck, hardcase, host, janas

addonHandler.initTranslation()

# Translators: Usage guide shown after the vision data is installed.
USAGE = _(
	"How to use VisionClaw:\n"
	"NVDA+Alt+C: ask VisionClaw to do something, in plain language. For example: make NVDA speak faster, "
	"what is on my screen, how do I read the window title, press the Play button in this window, "
	"or write an add-on that beeps when a link gets the focus. "
	"Your request is planned in small steps and carried out one at a time. With two different models, the two "
	"must agree on the steps first; with one model for both jobs, that model chooses and checks its own work.\n"
	"NVDA+Alt+V: speak your request instead of typing it. The Ask VisionClaw window opens and listens after a "
	"high beep; when you stop speaking, what was heard is put into the box and read to you. Only Enter sends it, "
	"so you can correct a word that was heard wrongly first. In the Ask VisionClaw window, Alt+V does the same. "
	"The first time, VisionClaw asks before it downloads the speech model. Nothing you say leaves your computer.\n"
	"NVDA+Alt+Q: the VisionClaw chat, a conversation about anything with the model you choose. Enter sends a "
	"message, Escape stops an answer, Control+B shows the last answer as a page. Nothing of a chat is written to "
	"VisionClaw's log, and a chat is saved only if you say yes when you close it.\n"
	"NVDA+Alt+P: hear how far VisionClaw is with what it is working on: a request, a description, an answer about "
	"a picture, the words you spoke, or the icons of the overlay. NVDA+Alt+X: stop it.\n"
	"NVDA+Alt+A: describe the current element.\n"
	"NVDA+Alt+W: describe the current window.\n"
	"NVDA+Alt+F: describe the whole screen.\n"
	"NVDA+Alt+D: describe the image or image file on the clipboard.\n"
	"Press a command once to hear a quick description. "
	"Press it twice quickly to get a detailed description in a window you can read, copy and close, "
	"and where you can ask questions about the image.\n"
	"Press Control to stop speaking.\n"
	"NVDA+Alt+O: open or close the overlay, which makes a window NVDA cannot read into a list of its texts and "
	"icons. On an item, Enter or Space clicks it, Shift+Enter double-clicks, A right-clicks, and G picks it up; "
	"G on another item drops it there. H, B, E, X, K and D move to the next heading, button, field, check box, "
	"link or area, and with Shift to the one before. Escape closes the overlay.\n"
	"NVDA+Alt+G: turn automatic descriptions on or off. When on, images that have no label "
	"are described as you read web pages and documents.\n"
	"NVDA+Alt+B: turn object names on or off. When on, every object without a name, or with a vague one, is named by "
	"the local model as you reach it, however you move, in browse mode too. A short beep says a name is on its way. "
	"A name the model is not sure of is said with probably before it. Names are saved, and NVDA says them from then on.\n"
	"NVDA+Alt+N: give your own name to the object where you are, in browse mode to the control or picture at the "
	"cursor, or to the current item in the overlay. Press it twice for the window of saved object names, where you can "
	"change, forget and share them.\n"
	"NVDA+Alt+K: pointer mode, to work a control NVDA cannot reach: the arrow keys move the mouse pointer, "
	"Enter clicks, A right-clicks, G holds and lets go for dragging, H says all its keys, Escape leaves. "
	"Every key of pointer mode is one that every keyboard has.\n"
	"NVDA+Alt+J: controller mode, to work the mouse pointer with a connected game controller. Holding the "
	"controller's View and Menu buttons together for a second does the same. In controller mode, the Menu button "
	"says what every button does, and the View button turns it off.\n"
	"NVDA+Alt+M: see, choose, download or remove models.\n"
	"NVDA+Alt+I: the skills window, to read, make, change, turn off, delete or import skills.\n"
	"NVDA+Alt+U: look for a newer version of VisionClaw. Nothing is downloaded unless you say yes.\n"
	"NVDA+Alt+Y: take the help VisionClaw offers where a window, dialog or control tells NVDA little. Do nothing to say no; "
	"press it twice for no more offers in that program.\n"
	"Two commands have no key until you give them one: VisionClaw's own voice, which opens NVDA's Speech settings "
	"for the voice VisionClaw speaks with, and what VisionClaw remembers, to forget some or all of it. "
	"Every command can be given a key, or a different key, in NVDA's Input Gestures dialog, under VisionClaw.\n"
	"VisionClaw uses AI, and AI can make mistakes, so please double-check anything important.\n"
	"Everything runs on your computer. Images are never sent to the internet."
)


def _mb(n):
	return round(n / 1048576)


def quantWords(quant):
	"""What a quant means for the user, in a few plain words, or "" for one VisionClaw has no words for."""
	return {
		# Translators: Said of Unsloth's dynamic 2-bit quant (UD-Q2_K_XL) of a model in the models window.
		"UD-Q2_K_XL": _("Unsloth Dynamic 2-bit: the smallest, for little memory, the least exact"),
		# Translators: Said of Unsloth's dynamic 3-bit quant (UD-Q3_K_XL) of a model in the models window.
		"UD-Q3_K_XL": _("Unsloth Dynamic 3-bit: small, for less memory"),
		# Translators: Said of the Q4_K_M quant of a model in the models window.
		catalog.Q4: _("standard 4-bit: smaller and faster, the quant VisionClaw was measured with"),
		# Translators: Said of Unsloth's dynamic 4-bit quant (UD-Q4_K_XL) of a model in the models window.
		"UD-Q4_K_XL": _("Unsloth Dynamic 4-bit: a little larger than Q4_K_M, more exact by Unsloth's measurements"),
		# Translators: Said of Unsloth's dynamic 5-bit quant (UD-Q5_K_XL) of a model in the models window.
		"UD-Q5_K_XL": _("Unsloth Dynamic 5-bit: larger and more exact"),
		# Translators: Said of the Q6_K quant of a model in the models window.
		catalog.Q6: _("standard 6-bit: larger and more exact, best for writing add-ons"),
		# Translators: Said of Unsloth's dynamic 6-bit quant (UD-Q6_K_XL) of a model in the models window.
		"UD-Q6_K_XL": _("Unsloth Dynamic 6-bit: larger still, close to the model as it was trained"),
		# Translators: Said of Unsloth's dynamic 8-bit quant (UD-Q8_K_XL) of a model in the models window.
		"UD-Q8_K_XL": _("Unsloth Dynamic 8-bit: the largest and slowest, nearly the model as it was trained"),
	}.get(quant, "")


def modelLabel(models, entry, suggestedId):
	"""One model in the list of models, in words: its name, each of its quants on this computer or with what is
	left to download, whether it is suggested, and whether it is one of the very smallest.
	models: the catalog. entry: any entry of the model, or None for no coder model."""
	if entry is None:
		# Translators: A choice in the list of coder models.
		return _("No coder model now: image descriptions and the overlay only")
	kinds = catalog.variants(models.entries(entry["role"]), entry)
	name = catalog.modelName(entry)
	if len(kinds) == 1 and not catalog.quantOf(entry):
		if models.isInstalled(entry):
			# Translators: A model in the list that needs no download. {name} is the model.
			label = _("{name}, on this computer").format(name=name)
		else:
			# Translators: A model in the list. {name} is the model, {size} its download size in megabytes.
			label = _("{name}, {size} MB to download").format(name=name, size=_mb(models.missingBytes(entry)))
	else:
		parts = []
		# Unsloth's dynamic quants not on this computer are said together, so that a model is quick to hear in the list;
		# the quant list under it says each one. A single one is said by its name, like the others.
		dynamic = [kind for kind in kinds if catalog.isDynamic(kind) and not models.isInstalled(kind)]
		if len(dynamic) == 1:
			dynamic = []
		for kind in kinds:
			if kind in dynamic:
				continue
			if models.isInstalled(kind):
				# Translators: Part of a model in the list. {quant} is a quant such as Q4_K_M.
				parts.append(_("{quant} on this computer").format(quant=catalog.quantOf(kind)))
			else:
				# Translators: Part of a model in the list. {quant} is a quant such as Q6_K, {size} megabytes.
				parts.append(_("{quant} {size} MB to download").format(
					quant=catalog.quantOf(kind), size=_mb(models.missingBytes(kind))))
		if dynamic:
			sizes = sorted(_mb(models.missingBytes(kind)) for kind in dynamic)
			# Translators: Part of a model in the list. {count} is how many of Unsloth's dynamic quants of it are offered and
			# not on this computer, {smallest} and {largest} the megabytes to download for the smallest and the largest.
			if sizes[0] == sizes[-1]:
				# Translators: Part of a model in the list. {count} is how many of Unsloth's dynamic quants of it are offered
				# and not on this computer, {size} the megabytes to download for each of them.
				parts.append(_("{count} of Unsloth's dynamic quants, {size} MB each to download").format(
					count=len(dynamic), size=sizes[0]))
			else:
				parts.append(_("{count} of Unsloth's dynamic quants, {smallest} to {largest} MB to download").format(
					count=len(dynamic), smallest=sizes[0], largest=sizes[-1]))
		label = ", ".join([name] + parts)
		others = sorted({catalog.byOthers(kind) for kind in kinds} - {""})
		if others and not any(publisher in name for publisher in others):
			# Translators: Added to an abliterated model in the list whose dynamic quants another publisher made. {publisher} is
			# its name on Hugging Face, like groxaxo.
			label += _(", its dynamic quants are {publisher}'s").format(publisher=", ".join(others))
		# An abliterated model has no dynamic quants (Unsloth converts no abliterations): where the model it was made from has
		# them, that is said here, so that the user knows where they are without looking through the list.
		standard = catalog.standardOf(models.entries(entry["role"]), entry)
		if (standard is not None and not any(catalog.isDynamic(kind) for kind in kinds)
				and any(catalog.isDynamic(kind) for kind in catalog.variants(models.entries(entry["role"]), standard))):
			# Translators: Added to an abliterated model in the list. {name} is the model it was made from, which comes in
			# Unsloth's dynamic quants.
			label += _(", no dynamic quants: Unsloth makes none of abliterated models; {name} has them").format(
				name=catalog.modelName(standard).partition(", ")[0])
	label += inputsLabel(entry)
	if any(kind["id"] == suggestedId for kind in kinds):
		# Translators: Added to the model that is suggested for this computer.
		label += _(", suggested")
	if entry.get("suggest") is False:
		# Translators: Added to the very smallest models in the list, which are offered but never suggested.
		label += _(", very small: fast, less accurate")
	if catalog.isEdge(entry):
		# Translators: Added to the larger model in the list that VisionClaw keeps for hard cases.
		label += _(", for hard cases: larger and slower")
	if catalog.isPlanner(entry):
		# Translators: Added to a model in the list Vision model that reads text only. Another model is then asked about pictures.
		label += _(", pictures go to another model that sees them, not measured for planning")
	if catalog.isMoe(entry):
		# Translators: Added to a mixture-of-experts model in the list. {total} and {active} are billions of parameters.
		label += _(", mixture of experts: {total}B in all, {active}B at a time").format(
			total=_billions(entry.get("totalB")), active=_billions(entry.get("activeB")))
	if catalog.isJns(entry):
		# Translators: Added to a model in the list that only the Janas-LLM engine can run. LookAtMyQuant and Janas-LLM are names.
		label += _(", needs the Janas-LLM engine, quantized with LookAtMyQuant, not measured with VisionClaw, not suggested")
	if catalog.isAbliterated(entry):
		# Translators: Added to a model in the list whose habit of refusing was taken out.
		label += _(", abliterated: refusals taken out, not suggested")
	if catalog.isFound(entry):
		# Translators: Added to a model that "Look for newer models" found on Hugging Face's own lists.
		label += _(", found on Hugging Face, not tried by VisionClaw's makers")
	if catalog.isOtherFamily(entry):
		# Translators: Added to a model of another family than Qwen, such as Gemma by Google, in the list of models.
		label += _(", by Google, not yet measured with VisionClaw, not suggested")
	return label


def inputsLabel(entry):
	"""What a model in the list takes in, said after its name and sizes (catalog.makersInputs, loadedInputs; the owner,
	2026-12-12: "verify to the user in visionclaw whether each model chosen is multimodal or not and what multimodal
	features it supports"): ", multimodal: pictures, sound and video", ", text only", or, for a multimodal model used for
	coding without its picture file, that it reads text only here. Asking VisionClaw which models it uses says it in
	sentences, with what the picture file on this computer says (runtime.aboutText)."""
	words = {
		# Translators: A kind of input a model takes in, in the list of models: "multimodal: pictures, sound and video".
		catalog.PICTURES: _("pictures"),
		# Translators: A kind of input a model takes in, in the list of models: "multimodal: pictures, sound and video".
		catalog.SOUND: _("sound"),
		# Translators: A kind of input a model takes in, in the list of models: "multimodal: pictures, sound and video".
		catalog.VIDEO: _("video"),
	}
	makers, loaded = catalog.makersInputs(entry), catalog.loadedInputs(entry)
	if catalog.isJns(entry):
		# Translators: Added to a model in the list that reads and writes text only.
		return _(", text only")
	if makers is None:
		# Translators: Added to a model in the list that has a picture file, where what else it takes in was not read.
		return _(", takes in pictures") if catalog.PICTURES in loaded else ""
	if not catalog.isMultimodal(entry):
		# Translators: Added to a model in the list that reads and writes text only.
		return _(", text only")
	if catalog.PICTURES not in loaded:
		# Translators: Added to a multimodal model in the coder list, which VisionClaw loads without its picture file.
		return _(", multimodal model, used here for text only")
	kinds = [words[kind] for kind in makers if kind in words]
	# Translators: Joins the last two kinds of input a model takes in: "pictures, sound and video".
	listed = kinds[0] if len(kinds) == 1 else ", ".join(kinds[:-1]) + _(" and ") + kinds[-1]
	# Translators: Added to a multimodal model in the list. {inputs} is like "pictures, sound and video".
	return _(", multimodal: {inputs}").format(inputs=listed)


def _billions(value):
	"""Billions of parameters as a short number: 35, 30.5, 3."""
	value = float(value or 0)
	return str(int(value)) if value == int(value) else f"{value:.1f}"


def hardLabel(models, entry):
	"""One choice of the list Model for hard cases: none, or one quant of the model for hard cases with its size."""
	if entry is None:
		# Translators: The first choice of the list of models for hard cases.
		return _("None: never use a larger model for hard cases")
	if models.isInstalled(entry):
		# Translators: A model for hard cases that is on this computer. {name} is like "Qwen3 14B Q4_K_M".
		label = _("{name}, on this computer").format(name=catalog.displayName(entry))
	else:
		# Translators: A model for hard cases that is not downloaded yet. {name} is like "Qwen3 14B Q4_K_M", {size} megabytes.
		label = _("{name}, {size} MB to download").format(name=catalog.displayName(entry), size=_mb(models.missingBytes(entry)))
	if catalog.isAbliterated(entry):
		# Translators: Added to the abliterated model for hard cases, whose habit of refusing was taken out.
		label += _(", abliterated: refusals taken out, not suggested")
	elif catalog.quantOf(entry) == catalog.suggestedQuant(entry):
		# Translators: Added to the quant of the model for hard cases that is suggested. The owner, 2026-11-19: Q4_K_M
		# "should be plenty good".
		label += _(", suggested")
	return label


def quantLabel(models, entry, suggestedQuant, fit=None, why=""):
	"""One quant of the chosen model in the list of quants: what it means, how large its model file is, whether
	it is on this computer or what is left to download, whether it is the suggested one and why (fitcheck.suggestQuant's
	words), and, with fit (a fitcheck.Fit), about how fast it would write on this computer."""
	if entry is None:
		# Translators: The only item of the quant list when no coder model is chosen.
		return _("No coder model, so there is no quant to choose")
	quant = catalog.quantOf(entry)
	if not quant:
		# Translators: The only item of the quant list for a model that is offered in one file only.
		return _("This model is offered in one file only")
	# A model split into parts is the size of all its parts together.
	size = _mb(sum(f["size"] for f in entry["files"] if f["kind"] == "model"))
	words = quantWords(quant)
	named = f"{quant}, {words}" if words else quant
	if models.isInstalled(entry):
		# Translators: A quant in the list. {quant} is like "Q6_K, larger and more exact", {size} the file in megabytes.
		label = _("{quant}, {size} MB, on this computer").format(quant=named, size=size)
	else:
		# Translators: A quant in the list. {quant} is like "Q6_K, larger and more exact", {size} the file in
		# megabytes, {missing} what is left to download in megabytes.
		label = _("{quant}, {size} MB, {missing} MB to download").format(
			quant=named, size=size, missing=_mb(models.missingBytes(entry)))
	publisher = catalog.byOthers(entry)
	if publisher and publisher not in catalog.modelName(entry):
		# Translators: Added to a quant of an abliterated model that another publisher made in Unsloth's dynamic quants, not
		# the publisher of the model's other quants. {publisher} is its name on Hugging Face, like groxaxo.
		label += _(", this abliterated file is {publisher}'s").format(publisher=publisher)
	if quant == suggestedQuant and why:
		# Translators: Added to the quant suggested for the chosen model on this computer. {why} is VisionClaw's own words,
		# like "Unsloth's first choice for this model, and it is whole on your graphics card".
		label += _(", suggested for this computer: {why}").format(why=why)
	elif quant == suggestedQuant:
		# Translators: Added to the quant that is suggested for the chosen model.
		label += _(", suggested")
	if fit is not None:
		# fitcheck's own words: "here about 5 to 12 words a second, a guess".
		label += ", " + fitcheck.label(fit, fit.words[0] == fit.words[1] and fit.words[0] > 0)
	return label


def lookResult(found):
	"""What looking for newer models found, in sentences. found is what catalog.Catalog.look returns."""
	lines = []
	if found["new"]:
		# Translators: Shown after looking for newer models. {count} is how many, {names} their names.
		lines.append((_("{count} model was added to the lists: {names}.") if len(found["new"]) == 1
			# Translators: Shown after looking for newer models. {count} is how many, {names} their names.
			else _("{count} models were added to the lists: {names}.")).format(
			count=len(found["new"]), names=", ".join(found["new"])))
	else:
		# Translators: Shown after looking for newer models when there are none.
		lines.append(_("There are no newer models. The lists here already offer every model on VisionClaw's list."))
	if found.get("updated"):
		# Translators: Says how old the list of models is. {date} is a date like 2026-11-17.
		lines.append(_("The list was last brought up to date on {date}.").format(date=found["updated"]))
	if found.get("tooNew"):
		# Translators: Shown when some newer models cannot be used by this version of the add-on.
		lines.append((_("{count} newer model needs a newer version of VisionClaw and is not offered here.")
			if found["tooNew"] == 1
			# Translators: Shown when some newer models cannot be used by this version of the add-on.
			else _("{count} newer models need a newer version of VisionClaw and are not offered here.")
		).format(count=found["tooNew"]))
	if found.get("refused"):
		# Translators: Shown when entries of the list were not accepted.
		lines.append((_("{count} entry of the list was left out, because it did not pass VisionClaw's checks.")
			if found["refused"] == 1
			# Translators: Shown when entries of the list were not accepted.
			else _("{count} entries of the list were left out, because they did not pass VisionClaw's checks.")
		).format(count=found["refused"]))
	return " ".join(lines)


def moeResult(found, error=""):
	"""What looking on Hugging Face's own lists found, in sentences. found is what catalog.Catalog.lookMoe returns, or
	None with error when Hugging Face could not be read."""
	if found is None:
		# Translators: Shown when Hugging Face's lists could not be read. {error} is the reason.
		return _("Hugging Face's lists of models could not be read: {error}").format(error=error)
	lines = []
	if found["names"]:
		# Translators: Shown after looking on Hugging Face. {count} is how many models, {names} their names.
		lines.append((_(
			"On Hugging Face, {count} new model was found and added to the lists: {names}. "
			"VisionClaw's makers have not tried it; it says so in the list."
		) if len(found["names"]) == 1 else _(
			# Translators: Shown after looking on Hugging Face. {count} is how many models, {names} their names.
			"On Hugging Face, {count} new models were found and added to the lists: {names}. "
			"VisionClaw's makers have not tried them; each says so in the list."
		)).format(count=len(found["names"]), names=", ".join(found["names"])))
	elif not found.get("dynamic"):
		# Translators: Shown after looking on Hugging Face when nothing new was found.
		lines.append(_("On Hugging Face, no new Qwen or Gemma models were found."))
	if found.get("dynamic"):
		# Translators: Shown after looking on Hugging Face, when models found before now also come in Unsloth's dynamic quants.
		# {names} are the models.
		lines.append(_(
			"Unsloth's dynamic quants were added to models found before: {names}. Choose the model, then its quant in the "
			"list under it."
		).format(names=", ".join(found["dynamic"])))
	if found.get("tooNew"):
		# Translators: Shown when found models need a newer engine. {count} is how many.
		lines.append((_(
			"{count} more needs a newer engine, which knows it, and is not offered yet. Say \"update the engine\" to "
			"VisionClaw; once a newer engine is here, press Look for newer models again."
		) if found["tooNew"] == 1 else _(
			# Translators: Shown when found models need a newer engine. {count} is how many.
			"{count} more need a newer engine, which knows them, and are not offered yet. Say \"update the engine\" to "
			"VisionClaw; once a newer engine is here, press Look for newer models again."
		)).format(count=found["tooNew"]))
	if found.get("tooLarge"):
		# Translators: Shown when found models are larger than the everyday models VisionClaw offers. {names} are
		# their names.
		lines.append(_(
			"These are larger than the everyday models VisionClaw offers, 9 billion parameters or fewer, and are not "
			"offered: {names}. VisionClaw's makers decide about them."
		).format(names=", ".join(found["tooLarge"])))
	if found.get("refused"):
		# Translators: Shown when found models could not be offered. {count} is how many.
		lines.append((_(
			"{count} more was left out, because it did not pass VisionClaw's checks, such as having both quants."
		) if found["refused"] == 1 else _(
			# Translators: Shown when found models could not be offered. {count} is how many.
			"{count} more were left out, because they did not pass VisionClaw's checks, such as having both quants."
		)).format(count=found["refused"]))
	if found.get("more"):
		# Translators: Shown when there were more models than VisionClaw reads at once.
		lines.append(_("There are more to look at: press Look for newer models again to read the next ones."))
	return " ".join(lines)


class ModelsDialog(wx.Dialog):
	"""Lets the user choose a vision model and a coder model, and downloads what is missing.
	Enter starts, Space reads the progress while working. Every model is always offered: the computer only
	decides which one is suggested."""

	def __init__(self, parent, models, conf, suggested, onInstalled, notes=(), onChosen=None, machine=None, here=None,
			bestFit=None, janasHere=None):
		"""models: the catalog. conf: the add-on's settings. suggested: {role: model id}.
		notes: sentences about this computer, shown under the welcome text.
		onChosen(keys) is called with the stored models the new choice uses, once they are ready.
		machine() gives (dedicated graphics memory in MB, memory in GB), for the suggestion by what the user wants to
		do; without it that button is not shown.
		here: what VisionClaw found about this computer (fitcheck.Machine): with it, each quant says about how fast it
		would write here, and a model too heavy for this computer is asked about before it is downloaded or used.
		bestFit(): opens the window that finds the best fit for this computer; janasHere(): whether the Janas-LLM engine is
		on this computer."""
		self._suggested = suggested
		self._machine = machine
		self._here = here
		self._janasHere = janasHere
		self._looking = False
		# Translators: Title of the window for choosing and downloading the models.
		super().__init__(parent, title=_("VisionClaw models"))
		self._models = models
		self._conf = conf
		self._onInstalled = onInstalled
		self._onChosen = onChosen
		self._cancel = threading.Event()
		self._working = False
		self._progress = ""
		self._entries = {}
		self._shown = {}
		self._kinds = {}
		self._lastQuant = {}
		# Translators: Welcome text of the models window.
		intro = _(
			"VisionClaw works with two AI models that run on your own computer: a vision model that looks at the "
			"screen, and a coder model that checks plans and writes add-ons. Together they carry out what you ask "
			"in plain language. Nothing you do is sent to the internet.\n\n"
			"Choose the models below. Larger models are more accurate and slower, and need more memory. "
			"All of them are offered whatever your computer is; the suggested ones are the safe choice. "
			"Every model comes in two quants, chosen in the list under it: Q4_K_M is smaller and faster, Q6_K is "
			"larger, slower and more exact, which helps most when add-ons are written for you. Models from Unsloth also "
			"come in Unsloth's dynamic quants, from 2-bit to 8-bit, named UD: each layer is kept at a precision of its "
			"own, so that a quant is more exact for its size by Unsloth's own measurements; VisionClaw has not measured "
			"them yet. The quant list is smallest first, and the quant suggested for this computer says why. Unsloth makes "
			"no dynamic quants of abliterated models; where another publisher made some, the list names that publisher: "
			"Qwen4 35B A3B abliterated by gbuzhf and by Qwara, and the dynamic quants of Gemma 4 31B abliterated, "
			"which are groxaxo's. A model "
			"that Look for newer models found before VisionClaw 1.24.0 gets its dynamic quants when you press that button "
			"again. The choice is yours. "
			"The very small ones are for a computer that can run nothing larger: they make more mistakes, so "
			"VisionClaw asks them one small question at a time. "
			"A mixture of experts has many parameters in all and only a few at work for each word: about as fast as a "
			"small model, with the memory of a large one, best chosen for both jobs. An abliterated model is the same "
			"model with its refusals taken out. Neither is suggested; each says so in the list. Each quant says about "
			"how fast it would write on this computer, a rough guess, and a model too heavy for it is asked about first. "
			"A model is downloaded only once, and you can change your choice here at any time.\n\n"
			"The model for hard cases, under the two lists, is larger and slower. It is never used every day: only "
			"when the chosen models could not write or correct an add-on, or could not tell how a stubborn control is "
			"worked, and only after you say yes, unless you uncheck the box under it. It reads and writes text only, "
			"and may share the work between the graphics card and the processor."
		)
		if notes:
			intro += "\n\n" + "\n".join(notes)
		main = wx.BoxSizer(wx.VERTICAL)
		self.text = wx.TextCtrl(self, value=intro, size=(560, 170), style=wx.TE_MULTILINE | wx.TE_READONLY)
		main.Add(self.text, flag=wx.ALL | wx.EXPAND, border=10)
		self._choices = {}
		self._quantChoices = {}
		for role, label, quantLabelText in (
			(
				catalog.VISION,
				# Translators: Label of the list of vision models.
				_("&Vision model:"),
				# Translators: Label of the list of quants of the chosen vision model.
				_("Vision model &quant:"),
			),
			(
				catalog.CODER,
				# Translators: Label of the list of coder models.
				_("C&oder model:"),
				# Translators: Label of the list of quants of the chosen coder model.
				_("Coder model qu&ant:"),
			),
		):
			main.Add(wx.StaticText(self, label=label), flag=wx.LEFT | wx.RIGHT, border=10)
			choice = wx.Choice(self, choices=[])
			choice.Bind(wx.EVT_CHOICE, lambda e, role=role: self._modelChanged(role))
			main.Add(choice, flag=wx.ALL | wx.EXPAND, border=10)
			self._choices[role] = choice
			main.Add(wx.StaticText(self, label=quantLabelText), flag=wx.LEFT | wx.RIGHT, border=10)
			quants = wx.Choice(self, choices=[])
			quants.Bind(wx.EVT_CHOICE, lambda e: self._updateButton())
			main.Add(quants, flag=wx.ALL | wx.EXPAND, border=10)
			self._quantChoices[role] = quants
			chosen = self._conf["visionModel" if role == catalog.VISION else "coderModel"]
			self._fill(role, self._wanted(role, chosen) or self._wanted(role, suggested.get(role)))
		# Translators: Label of the list of larger models kept for hard cases.
		main.Add(wx.StaticText(self, label=_("Model for &hard cases:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self._hardEntries = [None] + hardcase.candidates(self._models.entries(catalog.CODER))
		self.hardChoice = wx.Choice(self, choices=[hardLabel(self._models, e) for e in self._hardEntries])
		self.hardChoice.SetSelection(self._hardAt(self._conf.get("hardModel", "")))
		self._hardTouched = False
		self.hardChoice.Bind(wx.EVT_CHOICE, lambda e: self._hardChanged())
		main.Add(self.hardChoice, flag=wx.ALL | wx.EXPAND, border=10)
		# Translators: A check box under the list of models for hard cases.
		self.hardAsk = wx.CheckBox(self, label=_("As&k me before the model for hard cases is used"))
		self.hardAsk.SetValue(self._conf.get("hardCases", hardcase.ASK) != hardcase.ALWAYS)
		main.Add(self.hardAsk, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
		self.gauge = wx.Gauge(self, range=100)
		self.gauge.Hide()
		main.Add(self.gauge, flag=wx.LEFT | wx.RIGHT | wx.EXPAND, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.startBtn = wx.Button(self, label="")
		# Translators: Button that asks, and then looks on VisionClaw's page for models that are not offered yet.
		self.lookBtn = wx.Button(self, label=_("Look for &newer models..."))
		# Translators: Button that closes the window without downloading.
		self.closeBtn = wx.Button(self, wx.ID_CANCEL, label=_("&Later"))
		buttons.Add(self.startBtn)
		self.suggestBtn = None
		if machine is not None:
			# Translators: Button that asks what the user wants VisionClaw for, and puts the models suggested for it into
			# the lists without downloading anything.
			self.suggestBtn = wx.Button(self, label=_("&Suggest models for what I want to do..."))
			buttons.Add(self.suggestBtn, flag=wx.LEFT, border=10)
			self.suggestBtn.Bind(wx.EVT_BUTTON, lambda e: self._suggest())
		self.fitBtn = None
		if bestFit is not None:
			# Translators: Button that looks at this computer and opens a window with the build of Qwen 4 and the engine
			# suggested for it, and every other choice.
			self.fitBtn = wx.Button(self, label=_("&Find the best fit for this computer..."))
			buttons.Add(self.fitBtn, flag=wx.LEFT, border=10)
			# This window closes first: both choose the models.
			self.fitBtn.Bind(wx.EVT_BUTTON, lambda e: (self.Close(), bestFit()))
		buttons.Add(self.lookBtn, flag=wx.LEFT, border=10)
		buttons.Add(self.closeBtn, flag=wx.LEFT, border=10)
		main.Add(buttons, flag=wx.ALL | wx.ALIGN_RIGHT, border=10)
		self._updateButton()
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		self.startBtn.SetDefault()
		self.startBtn.Bind(wx.EVT_BUTTON, lambda e: self._start())
		self.lookBtn.Bind(wx.EVT_BUTTON, lambda e: self._look())
		self.closeBtn.Bind(wx.EVT_BUTTON, self._onClose)
		self.Bind(wx.EVT_CLOSE, self._onClose)
		self.Bind(wx.EVT_CHAR_HOOK, self._onKey)
		self.text.SetFocus()

	def _otherButtons(self, shown):
		"""Show or hide the buttons besides Download and Close: hidden while something is downloaded, and when it is done."""
		for button in (self.lookBtn, self.suggestBtn, self.fitBtn):
			if button is not None:
				button.Show(shown)

	def _janasOk(self, chosen):
		"""Whether the engine the chosen models need is here: a model in Janas-LLM's own format runs in that engine only, so
		without it the user is told which button gets both, and nothing is downloaded."""
		needs = [entry for entry in chosen if entry is not None and catalog.isJns(entry)]
		if not needs or self._janasHere is None or self._janasHere():
			return True
		self._setText(janas.needsText(catalog.displayName(needs[0])))
		return False

	def _hardAt(self, setting):
		"""Where the list of models for hard cases starts: the one chosen before, else the first on this computer when
		none was chosen yet, else None. Nothing large is chosen for download unless the user chooses it."""
		if setting == hardcase.NONE:
			return 0
		for at, entry in enumerate(self._hardEntries):
			if entry is not None and entry["id"] == setting:
				return at
		for at, entry in enumerate(self._hardEntries):
			if entry is not None and not setting and self._models.isInstalled(entry):
				return at
		return 0

	def _hardChanged(self):
		self._hardTouched = True
		self._updateButton()

	def _hardSelected(self):
		return self._hardEntries[min(max(0, self.hardChoice.GetSelection()), len(self._hardEntries) - 1)]

	def _wanted(self, role, modelId):
		"""The entry of a role's list with this id, or None. An older setting names a Q4_K_M entry by its id."""
		for entry in self._models.entries(role):
			if entry["id"] == modelId:
				return entry
		return None

	def _fill(self, role, chosen):
		"""Fill a role's two lists from the catalog, with this entry chosen (any quant of a model), or the first."""
		self._entries[role] = self._models.entries(role) + ([None] if role == catalog.CODER else [])
		# The models on this computer first: among 47 the owner did not find the one he had (2026-12-22).
		here = lambda model: model is not None and any(self._models.isInstalled(kind) for kind in catalog.variants(self._entries[role], model))
		self._shown[role] = sorted(catalog.models(self._entries[role]), key=lambda model: not here(model))
		suggestedId = self._suggested.get(role)
		self._choices[role].Set([modelLabel(self._models, e, suggestedId) for e in self._shown[role]])
		at = 0
		for i, entry in enumerate(self._shown[role]):
			kinds = catalog.variants(self._entries[role], entry) if entry is not None else []
			if chosen is not None and any(kind["id"] == chosen["id"] for kind in kinds):
				at = i
		self._choices[role].SetSelection(at)
		self._fillQuants(role, catalog.quantOf(chosen) if chosen is not None else None)

	def _fillQuants(self, role, quant=None):
		"""Fill the list of quants for the model chosen now, with this quant chosen if the model has it, else the
		one suggested for the model."""
		model = self._shown[role][max(0, self._choices[role].GetSelection())]
		kinds = catalog.variants(self._entries[role], model) if model is not None else [None]
		self._kinds[role] = kinds
		suggestedQuant, why = catalog.suggestedQuant(model), ""
		if model is not None and self._here is not None:
			# Unsloth's dynamic quant that runs well on this computer (docs/PLAN-unsloth.md), else the suggestion as before.
			try:
				entry, why = fitcheck.suggestQuant(kinds, self._here)
				suggestedQuant = catalog.quantOf(entry) or suggestedQuant
			except Exception:
				log.debugWarning("VisionClaw: which quant to suggest could not be worked out", exc_info=True)
				why = ""
		choice = self._quantChoices[role]
		choice.Set([quantLabel(self._models, kind, suggestedQuant, self._fit(kind), why) for kind in kinds])
		names = [catalog.quantOf(kind) for kind in kinds]
		for wanted in (quant, suggestedQuant):
			if wanted in names:
				choice.SetSelection(names.index(wanted))
				break
		else:
			choice.SetSelection(0)
		self._updateButton()

	def _fit(self, entry, missing=None):
		"""What this model is likely to be like here (fitcheck.Fit), or None without the facts of this computer."""
		if self._here is None or entry is None or entry["id"] == catalog.VISIONMATE_ID:
			return None
		try:
			return fitcheck.check(entry, self._here, self._models.missingBytes(entry) if missing is None else missing)
		except Exception:
			log.debugWarning("VisionClaw: how a model fits this computer could not be worked out", exc_info=True)
			return None

	def _heavyOk(self, chosen, missing):
		"""Whether the chosen models may be tried: the drive must have room for what is left to download, and a model too
		heavy for this computer (fitcheck.heavy) is asked about first, No being the default. A model in use already is
		not asked about again. Says why not in the box at the top. chosen: the entries; missing: bytes to download."""
		if self._here is None:
			return True
		if fitcheck.diskOk(missing, self._here) is False:
			self._setText(fitcheck.roomText(missing, self._here))
			return False
		inUse = {self._conf.get("visionModel"), self._conf.get("coderModel"), self._conf.get("hardModel")}
		heavy, seen = [], set()
		for entry in chosen:
			if entry is None or entry["id"] in inUse or (entry["dir"], catalog.quantOf(entry)) in seen:
				continue
			seen.add((entry["dir"], catalog.quantOf(entry)))
			fit = self._fit(entry)
			if fit is not None and fit.heavy:
				heavy.append((entry, fit))
		if not heavy:
			return True
		# Translators: Title of the question asked before a model that is heavy for this computer is tried.
		title = _("Really try this model?")
		# The question is fitcheck's own words, from plain facts about this computer.
		return gui.messageBox(fitcheck.question(heavy, self._here), title,
			wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self) == wx.YES

	def _modelChanged(self, role):
		"""Another model was chosen: its quants are listed, the quant chosen before kept where the model has it."""
		before = self._kinds.get(role) or [None]
		at = max(0, self._quantChoices[role].GetSelection())
		quant = catalog.quantOf(before[min(at, len(before) - 1)])
		if quant:
			self._lastQuant[role] = quant
		# Passing over "no coder model", or a model with one file only, does not forget the quant chosen before.
		self._fillQuants(role, quant or self._lastQuant.get(role))

	def _selected(self):
		return {
			role: self._kinds[role][min(max(0, choice.GetSelection()), len(self._kinds[role]) - 1)]
			for role, choice in self._quantChoices.items()
		}

	def _toDownload(self):
		"""The chosen models that are not here yet, the model for hard cases last."""
		chosen = list(self._selected().values())
		if getattr(self, "hardChoice", None) is not None:
			chosen.append(self._hardSelected())
		found = []
		for e in chosen:
			if e is not None and not self._models.isInstalled(e) and all(e["id"] != other["id"] for other in found):
				found.append(e)
		return found

	def _missingBytes(self, entries):
		"""Bytes still to download for these models, counting a file two of them share only once."""
		seen, size = set(), 0
		for entry in entries:
			for f in entry["files"]:
				key = (entry["dir"], f["name"])
				if key not in seen:
					seen.add(key)
					only = dict(entry, files=[f])
					size += self._models.missingBytes(only)
		return size

	def _updateButton(self):
		if getattr(self, "startBtn", None) is None:
			return  # the lists are filled before the buttons are made; __init__ calls this again after them
		size =self._missingBytes(self._toDownload())
		if size:
			# Translators: Button that starts the download. {size} is in megabytes.
			self.startBtn.SetLabel(_("&Download ({size} MB)").format(size=_mb(size)))
		else:
			# Translators: Button that saves the choice of models when nothing needs downloading.
			self.startBtn.SetLabel(_("&Use these models"))

	def _after(self, fn, *args):
		# The window may be closed while the worker thread is still reporting progress.
		wx.CallAfter(lambda: fn(*args) if self else None)

	def _onKey(self, evt):
		key = evt.GetKeyCode()
		if self._working and key == wx.WXK_SPACE:
			ui.message(self._progress)
			return
		if not self._working and key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and self.startBtn.IsShown() \
				and self.FindFocus() not in (self.closeBtn, self.lookBtn) and not isinstance(self.FindFocus(), wx.Choice):
			self._start()
			return
		evt.Skip()

	def _purposeLabels(self):
		return {
			# Translators: A choice of what the user wants VisionClaw for, when models are suggested.
			advice.PLAN: _("Planning and carrying out what I ask"),
			# Translators: A choice of what the user wants VisionClaw for, when models are suggested.
			advice.SEE: _("Describing pictures and the screen"),
			# Translators: A choice of what the user wants VisionClaw for, when models are suggested.
			advice.CODE: _("Writing and fixing add-ons"),
			# Translators: A choice of what the user wants VisionClaw for, when models are suggested.
			advice.FAST: _("Quick answers more than exact ones"),
			# Translators: A choice of what the user wants VisionClaw for, when models are suggested.
			advice.ACCESS: _("Making stubborn programs, controls and web pages usable"),
			# Translators: A choice of what the user wants VisionClaw for, when models are suggested.
			advice.HARD: _("A larger model for hard cases"),
			# Translators: A choice of what the user wants VisionClaw for, when models are suggested.
			advice.VOICE: _("Asking by voice"),
		}

	def _suggest(self, picked=None):
		"""Ask what the user wants VisionClaw for, say what fits this computer and why in the box at the top, and choose
		the suggested models in the lists. Nothing is downloaded or kept until the user presses the first button.
		picked: the purposes, without asking (for tests)."""
		if self._working or self._machine is None:
			return
		labels = self._purposeLabels()
		order = [ident for ident, _words, _role, _pattern in advice.PURPOSES]
		if picked is None:
			# A list of check boxes NVDA reads (checklist.py); wxPython's own question of this kind tells NVDA nothing of
			# its check boxes, so Space seemed to do nothing.
			dialog = checklist.ChecksDialog(
				self,
				# Translators: Asked before models are suggested. The user checks one or more choices.
				_("What do you want VisionClaw for most? Check one or more with Space, then press Enter."),
				# Translators: Title of the question asked before models are suggested.
				_("Suggest models"), [labels[ident] for ident in order])
			try:
				if dialog.ShowModal() != wx.ID_OK:
					return
				picked = [order[at] for at in dialog.checked()]
			finally:
				dialog.Destroy()
		dedicated, ram = self._machine()
		selected = self._selected()
		chosen = {role: entry["id"] for role, entry in selected.items() if entry is not None}
		stored = {ident for model in self._models.stored() if not model["partial"] for ident in model["ids"]}
		one = bool(selected.get(catalog.VISION) and selected.get(catalog.CODER)
			and selected[catalog.VISION].get("dir") == selected[catalog.CODER].get("dir"))
		entries = self._models.entries()
		text = advice.advise(picked or [], entries, chosen, stored, dedicated, ram, oneModel=one)
		found = advice.choices(picked or [], entries, dedicated, ram, chosen, one)
		for role in (catalog.VISION, catalog.CODER):
			if found[role] is not None:
				self._fill(role, found[role])
		if found[advice.HARD] is not None:
			self.hardChoice.SetSelection(self._hardEntries.index(found[advice.HARD]))
			self._hardTouched = True
		self._updateButton()
		self._setText(text + "\n\n" + _(
			# Translators: Said after models were suggested in the models window.
			"The lists below now show the suggested models. Nothing is downloaded or changed until you press the first "
			"button; you can still choose others."))

	def _look(self):
		"""Look for newer models, but only after the user has said yes: this is the one time VisionClaw goes
		online other than to download a model."""
		if self._working or self._looking:
			return
		# Translators: Asked before VisionClaw goes online to read the list of models.
		question = _(
			"VisionClaw will go online once, to its own page on GitHub, and read the list of Qwen models it can "
			"offer. Then it reads Hugging Face's own lists of models, where the Qwen team, Unsloth and mradermacher "
			"publish them, and gbuzhf, Qwara and groxaxo publish abliterated models in Unsloth's dynamic quants, to find "
			"new Qwen and Gemma models of every generation, and Unsloth's dynamic quants of models "
			"found before: {lists} lists and the facts of at most {count} models. Nothing about you, your computer or what "
			"you do is sent; GitHub and Hugging Face see your internet address, as any website does. Nothing is downloaded "
			"or changed except the lists in this window."
			"\n\nLook now?"
		).format(lists=len(catalog.HF_LISTINGS), count=catalog.HF_MAX_REPOS + catalog.HF_MAX_DYNAMIC)
		# Translators: Title of the question asked before VisionClaw goes online to read the list of models.
		if gui.messageBox(question, _("Look for newer models"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self) != wx.YES:
			return
		self._looking = True
		self.lookBtn.Disable()
		# Translators: Shown while the list of models is being read from the internet.
		self._setText(_("Looking for newer models."))
		version = ""
		try:
			version = str(addonHandler.getCodeAddon().manifest["version"])
		except Exception:
			log.debugWarning("VisionClaw: the add-on's own version could not be read", exc_info=True)
		threading.Thread(target=self._lookWork, args=(version,), name="visionClaw-look", daemon=True).start()

	def _lookWork(self, version):
		found = error = moe = moeError = None
		try:
			found = self._models.look(version)
		except Exception as e:
			log.warning("VisionClaw: the list of models could not be read", exc_info=True)
			error = str(e)
		try:
			moe = self._models.lookMoe()
		except Exception as e:
			log.warning("VisionClaw: Hugging Face's lists of models could not be read", exc_info=True)
			moeError = str(e)
		self._after(self._looked, found, error or "", moe, moeError or "")

	def _looked(self, found, error, moe=None, moeError=""):
		# Why each model of Hugging Face's lists was left out goes to VisionClaw's log, so that "were left out" can be told.
		for why in (moe or {}).get("reasons") or ():
			log.info(f"VisionClaw: a model found on Hugging Face was left out: {why}")
		self._looking = False
		self.lookBtn.Enable()
		if found is None and moe is None:
			# Translators: Shown when the list of models could not be read. {error} is the reason.
			self._setText(_(
				"The list of models could not be read: {error}\n\nNothing was changed. Check your internet "
				"connection and try again later."
			).format(error=error or moeError))
			return
		if (found and found["new"]) or (moe and (moe["names"] or moe.get("dynamic"))):
			# The new models join the lists; what was selected stays selected.
			chosen = self._selected()
			for role in self._choices:
				self._fill(role, chosen[role])
			self._updateButton()
		if found is None:
			# Translators: Shown when VisionClaw's own list could not be read but Hugging Face's could. {error} is why.
			text = _("VisionClaw's own list of models could not be read: {error}").format(error=error)
		else:
			text = lookResult(found)
		self._setText(text + "\n\n" + moeResult(moe, moeError))

	def _setText(self, text, focus=True):
		already = host.LINUX and self.text.HasFocus()
		self.text.SetValue(text)
		if focus:
			self.text.SetFocus()
			self.text.SetInsertionPoint(0)
			if already:
				# Linda speaks a box the focus comes to, not new words in the one that has it: a finished download would be silent.
				ui.message(text.split("\n\n")[0])

	def _start(self):
		if self._working:
			return
		wanted = self._toDownload()
		chosen = list(self._selected().values()) + [self._hardSelected()]
		if not self._janasOk(chosen) or not self._heavyOk(chosen, self._missingBytes(wanted)):
			return
		if not wanted:
			self._finished()
			return
		self._working = True
		self._cancel.clear()
		self.startBtn.Hide()
		self._otherButtons(False)
		for choice in list(self._choices.values()) + list(self._quantChoices.values()) + [self.hardChoice, self.hardAsk]:
			choice.Disable()
		# Translators: Button that cancels the download.
		self.closeBtn.SetLabel(_("&Cancel"))
		self.gauge.SetValue(0)
		self.gauge.Show()
		# Translators: Reported when the download begins.
		self._progress = _("Starting download.")
		# Translators: Shown while downloading.
		self._setText(_("Downloading the models. Press Space to hear the progress."))
		self.Layout()
		self.Fit()
		threading.Thread(target=self._work, args=(wanted,), name="visionClaw-models", daemon=True).start()

	def _work(self, wanted):
		total = self._missingBytes(wanted) or 1
		state = {"before": 0}
		try:
			for entry in wanted:
				start = self._models.missingBytes(entry)
				offset = catalog.entrySize(entry) - start

				def downloaded(done, _total, entry=entry, offset=offset):
					got = state["before"] + max(0, done - offset)
					pct = min(100, got * 100 // total)
					# Translators: Download progress. {name} is the model, {pct} percent, {done} of {total} megabytes.
					self._progress = _("Downloading {name}, {pct} percent, {done} of {total} MB.").format(
						name=catalog.displayName(entry), pct=pct, done=_mb(got), total=_mb(total))
					self._after(lambda v: self.gauge.SetValue(v), pct)

				self._models.download(entry, downloaded, self._cancel)
				state["before"] += start
		except net.Cancelled:
			return
		except (OSError, ValueError) as e:
			log.error("VisionClaw: model download failed", exc_info=True)
			self._after(self._failed, str(e))
			return
		self._after(self._finished)

	def _finished(self):
		self._working = False
		chosen = self._selected()
		self._conf["visionModel"] = chosen[catalog.VISION]["id"] if chosen[catalog.VISION] else ""
		self._conf["coderModel"] = chosen[catalog.CODER]["id"] if chosen[catalog.CODER] else "none"
		hard = self._hardSelected()
		if hard is not None:
			self._conf["hardModel"] = hard["id"]
		elif self._hardTouched or self._conf.get("hardModel"):
			# Only a choice the user made says never; untouched, any model for hard cases put on the disk is used.
			self._conf["hardModel"] = hardcase.NONE
		self._conf["hardCases"] = hardcase.ASK if self.hardAsk.GetValue() else hardcase.ALWAYS
		self.gauge.Hide()
		self.startBtn.Hide()
		self._otherButtons(False)
		for choice in list(self._choices.values()) + list(self._quantChoices.values()) + [self.hardChoice, self.hardAsk]:
			choice.Disable()
		self.closeBtn.SetLabel(_("&Close"))
		# Translators: Shown when the models are ready, followed by the usage guide.
		self._setText(_("VisionClaw is ready to use.") + "\n\n" + USAGE)
		self.Layout()
		self._onInstalled()
		if self._onChosen is not None:
			keep = [catalog.storeKey(entry) for entry in list(chosen.values()) + [hard] if entry is not None]
			wx.CallAfter(self._onChosen, keep)

	def _failed(self, error):
		self._working = False
		self.gauge.Hide()
		for choice in list(self._choices.values()) + list(self._quantChoices.values()) + [self.hardChoice, self.hardAsk]:
			choice.Enable()
		# Translators: Button to retry a failed download.
		self.startBtn.SetLabel(_("&Try again"))
		self.startBtn.Show()
		self._otherButtons(True)
		self.closeBtn.SetLabel(_("&Close"))
		if "CERTIFICATE_VERIFY_FAILED" in error:
			# Translators: Shown when the download fails because the secure connection can't be checked.
			self._setText(_(
				"The download did not finish because Windows could not confirm the secure connection "
				"to the download server.\n\n"
				"This usually happens when the PC's date and time are wrong, when Windows Update hasn't run "
				"for a while, or when antivirus or a company network checks secure connections. "
				"Fix the date and time or run Windows Update, then press Enter to try again. "
				"The download continues from where it stopped."
			))
		else:
			# Translators: Shown when the download fails. {error} is the reason.
			self._setText(_(
				"The download did not finish: {error}\n\n"
				"Check your internet connection and press Enter to try again. "
				"The download continues from where it stopped."
			).format(error=error))
		self.Layout()

	def _onClose(self, evt):
		if self._working:
			# Keep the partial download so the next attempt resumes.
			self._cancel.set()
			# Translators: Reported when the download is cancelled.
			ui.message(_("Download cancelled."))
		self.Destroy()


def _gb(n):
	return f"{n / 1073741824:.1f}"


def modelLine(model, inUse):
	"""One stored model in words: its name, its size, and what it is used for."""
	uses = []
	if model["partial"] and not model["roles"]:
		# Translators: Said of a model whose download was not finished.
		uses.append(_("unfinished download"))
	for role, text in (
		# Translators: Said of a stored model that is the one in use for looking at the screen.
		(catalog.VISION, _("in use for vision")),
		# Translators: Said of a stored model that is the one in use for coding.
		(catalog.CODER, _("in use for coding")),
	):
		if inUse.get(role) == model["key"]:
			uses.append(text)
	if not uses:
		# Translators: Said of a stored model that VisionClaw is not using at the moment.
		uses.append(_("not in use"))
	# Translators: A model on this computer. {name} is the model, {size} its size in gigabytes, {uses} what it is used for.
	return _("{name}, {size} GB, {uses}").format(name=model["name"], size=_gb(model["bytes"]), uses=" and ".join(uses))


def modelsSummary(models, inUse):
	"""All stored models in a few lines, for the settings panel and the top of the models window."""
	if not models:
		# Translators: Shown when no model is on the computer.
		return _("No models are on this computer yet.")
	lines = [modelLine(m, inUse) for m in models]
	lines.append(modelsTotal(models))
	return "\n".join(lines)


def modelsTotal(models):
	"""How many models are on this computer and what they take together, in one sentence. One model is "1 model": the
	owner read "1 models, 6.1 GB on disk in all." inside NVDA on 2026-12-08."""
	size = _gb(sum(m["bytes"] for m in models))
	if len(models) == 1:
		# Translators: The total of the models on this computer when there is exactly one. {size} is gigabytes.
		return _("1 model, {size} GB on disk in all.").format(size=size)
	# Translators: The total of the models on this computer. {count} models, {size} gigabytes.
	return _("{count} models, {size} GB on disk in all.").format(count=len(models), size=size)


class ManageModelsDialog(wx.Dialog):
	"""Shows the models on this computer, and lets the user remove some or all of them and choose others."""

	def __init__(self, parent, plugin):
		# Translators: Title of the window that shows the models on this computer.
		super().__init__(parent, title=_("VisionClaw: models on this computer"))
		self._plugin = plugin
		self._models = []
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the list of models on this computer.
		main.Add(wx.StaticText(self, label=_("&Models on this computer. Check the ones you want to remove:")),
			flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.list = checklist.checkList(self)
		main.Add(self.list, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		self.total = wx.StaticText(self, label="")
		main.Add(self.total, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Button that removes the checked models from the computer.
		self.removeBtn = wx.Button(self, label=_("&Remove checked models"))
		# Translators: Button that removes every model from the computer.
		self.removeAllBtn = wx.Button(self, label=_("Remove &all models"))
		# Translators: Button that opens the window for choosing and downloading models.
		self.chooseBtn = wx.Button(self, label=_("&Choose or download other models..."))
		# Translators: Button that closes the window.
		closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		for button in (self.removeBtn, self.removeAllBtn, self.chooseBtn, closeBtn):
			buttons.Add(button, flag=wx.RIGHT, border=10)
		main.Add(buttons, flag=wx.ALL, border=10)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()
		self.removeBtn.Bind(wx.EVT_BUTTON, lambda e: self._remove(checkedOnly=True))
		self.removeAllBtn.Bind(wx.EVT_BUTTON, lambda e: self._remove(checkedOnly=False))
		self.chooseBtn.Bind(wx.EVT_BUTTON, self._choose)
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.Destroy())
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.Bind(wx.EVT_ACTIVATE, lambda e: (self.refresh() if e.GetActive() else None, e.Skip()))
		self.refresh()
		self.list.SetFocus()

	def refresh(self):
		"""Read again what is on the disk; it changes when models are removed or downloaded."""
		self._models, inUse = self._plugin.modelsOnDisk()
		self.list.Set([modelLine(m, inUse) for m in self._models])
		if self._models:
			self.list.SetSelection(0)
			self.total.SetLabel(modelsTotal(self._models))
		else:
			# Translators: Shown when no model is on the computer.
			self.total.SetLabel(_("No models are on this computer yet."))
		self.removeBtn.Enable(bool(self._models))
		self.removeAllBtn.Enable(bool(self._models))

	def _remove(self, checkedOnly):
		if checkedOnly:
			chosen = [self._models[i] for i in self.list.GetCheckedItems() if i < len(self._models)]
			if not chosen:
				# Translators: Reported when Remove is pressed and no model is checked.
				ui.message(_("No model is checked. Press Space on a model to check it."))
				return
		else:
			chosen = list(self._models)
		names = ", ".join(m["name"] for m in chosen)
		size = _gb(self._plugin.models.freedBy([m["key"] for m in chosen]))
		# Translators: Asked before models are removed from the computer.
		question = _(
			"Remove {names}? This frees {size} GB. A removed model can be downloaded again at any time."
		).format(names=names, size=size)
		left = len(self._models) - len(chosen)
		if not any(catalog.VISION in m["roles"] for m in self._models if m not in chosen):
			# Translators: Added to the question when no vision model would be left.
			question += " " + _("No vision model will be left, so VisionClaw cannot describe anything until you download one.")
		elif not left:
			question += ""
		gui.mainFrame.prePopup()
		try:
			# Translators: Title of the question asked before models are removed.
			answer = gui.messageBox(question, _("Remove models"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self)
		finally:
			gui.mainFrame.postPopup()
		if answer != wx.YES:
			return
		try:
			freed = self._plugin.removeModels([m["key"] for m in chosen])
		except (OSError, RuntimeError) as e:
			log.error("VisionClaw: could not remove models", exc_info=True)
			# Translators: Reported when models could not be removed. {error} is the reason.
			ui.message(_("The models could not be removed: {error}").format(error=e))
			self.refresh()
			return
		self.refresh()
		# Translators: Reported after models were removed. {size} is the space freed in gigabytes.
		ui.message(_("Removed. {size} GB freed.").format(size=_gb(freed)))

	def _choose(self, evt):
		self._plugin.showDataDialog()


class ResultDialog(wx.Dialog):
	"""Shows a description so it can be read line by line, copied and closed.
	With onAsk, it also has a box for questions about the image: onAsk(question, dialog).
	record: how fast the model wrote the description (claw/speed.Record), shown in the read-only box "Tokens per second
	of the last answer" once it is complete; then the same for each answer to a question about the picture (watchSpeed).
	onDo(typed): whether what was typed is something to be done and was handed on as a request; the window then closes.
	onContinue(typed, dialog): goes on in the VisionClaw chat with the picture, the description and the questions, and closes
	this window where it did (Group 8b, idea 15 of docs/PLAN-chatbot.md); None for a window without the button."""

	def __init__(self, parent, text, onAsk=None, record=None, onContinue=None, onDo=None):
		# Translators: Title of the window showing a detailed description.
		super().__init__(parent, title=_("VisionClaw description"))
		self._text = text
		self._onAsk = onAsk
		self._onContinue, self._onDo = onContinue, onDo
		self.asking = False
		main = wx.BoxSizer(wx.VERTICAL)
		self.textCtrl = wx.TextCtrl(self, value=text, size=(600, 320), style=wx.TE_MULTILINE | wx.TE_READONLY)
		main.Add(self.textCtrl, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		self.question = None
		if onAsk is not None:
			ask = wx.BoxSizer(wx.HORIZONTAL)
			# Translators: Label of the box for questions about the described image.
			ask.Add(wx.StaticText(self, label=_("&Question about this image:")), flag=wx.ALIGN_CENTER_VERTICAL)
			self.question = wx.TextCtrl(self, size=(380, -1), style=wx.TE_PROCESS_ENTER)
			ask.Add(self.question, proportion=1, flag=wx.LEFT, border=8)
			# Translators: Button that asks the typed question about the image.
			askBtn = wx.Button(self, label=_("As&k"))
			ask.Add(askBtn, flag=wx.LEFT, border=8)
			main.Add(ask, flag=wx.LEFT | wx.RIGHT | wx.EXPAND, border=10)
			self.question.Bind(wx.EVT_TEXT_ENTER, lambda e: self.ask())
			askBtn.Bind(wx.EVT_BUTTON, lambda e: self.ask())
		# How fast the model wrote the description, and then each answer about the picture (speedui.py).
		self.speedBox = speedui.SpeedBox(self, main, record, size=(600, 110))
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Button that copies the description to the clipboard.
		copyBtn = wx.Button(self, label=_("&Copy"))
		buttons.Add(copyBtn)
		if onContinue is not None:
			from .clawui import continueLabel
			continueBtn = wx.Button(self, label=continueLabel())
			continueBtn.Bind(wx.EVT_BUTTON, lambda e: self.continueInChat())
			buttons.Add(continueBtn, flag=wx.LEFT, border=10)
		# Translators: Button that closes the description window.
		closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		buttons.Add(closeBtn, flag=wx.LEFT, border=10)
		main.Add(buttons, flag=wx.ALL | wx.ALIGN_RIGHT, border=10)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()
		copyBtn.Bind(wx.EVT_BUTTON, lambda e: api.copyToClip(self.textCtrl.GetValue(), notify=True))
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.Destroy())
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.textCtrl.SetFocus()
		self.textCtrl.SetInsertionPoint(0)

	def ask(self):
		question = self.question.GetValue().strip() if self.question else ""
		if question and self._onContinue is not None and chatfrom.wish(question):
			# "Let's talk about this in the chat", typed here, means the button.
			self.continueInChat("")
			return
		if not question or self.asking or self._onAsk is None:
			return
		if self._onDo is not None and self._onDo(question):
			# "Open my Documents folder", typed here, is something to do: it goes the way a request of the Ask window goes.
			self.Close()
			return
		self.question.Clear()
		self.asking = True
		self._onAsk(question, self)

	def continueInChat(self, typed=None):
		"""Go on in the VisionClaw chat; what is typed in the question box, and not asked, goes along."""
		if self._onContinue is not None:
			if typed is None:
				typed = self.question.GetValue().strip() if self.question else ""
			self._onContinue(typed, self)

	def watchSpeed(self, record):
		"""The box of tokens per second shows this answer from now on, filled in once it is complete."""
		if self:
			self.speedBox.watch(record)

	def addAnswer(self, question, answer):
		"""Called on the GUI thread when an answer is complete."""
		self.asking = False
		if answer:
			# Translators: A question and its answer, added to the description window.
			self.appendText(_("\n\nQuestion: {question}\nAnswer: {answer}").format(question=question, answer=answer))

	def appendText(self, text):
		"""Add streamed text without moving the reading position."""
		pos = self.textCtrl.GetInsertionPoint()
		self.textCtrl.AppendText(text)
		self.textCtrl.SetInsertionPoint(pos)

	def setFinalText(self, text):
		pos = self.textCtrl.GetInsertionPoint()
		self.textCtrl.SetValue(text)
		self.textCtrl.SetInsertionPoint(min(pos, self.textCtrl.GetLastPosition()))


class StreamingResult:
	"""Opens a ResultDialog as soon as the first sentence arrives and keeps adding the rest.
	feed() and finish() are called from the worker thread."""

	_FIRST = re.compile(r"[.!?。！？]\s")

	def __init__(self, onOpened, onAsk=None, record=None, onContinue=None, onDo=None):
		self._text = ""
		self._shown = 0
		self._requested = False
		self._dialog = None
		self._onOpened = onOpened
		self._onAsk = onAsk
		self._onContinue, self._onDo = onContinue, onDo
		# How fast the model wrote the description (claw/speed.Record), for the window's box of tokens per second.
		self._record = record

	def feed(self, delta):
		self._text += delta
		if not self._requested:
			if self._FIRST.search(self._text) or len(self._text) > 160:
				self._requested = True
				wx.CallAfter(self._open)
		else:
			wx.CallAfter(self._sync)

	def finish(self, finalText):
		wx.CallAfter(self._finish, finalText)

	def _open(self):
		self._dialog = ResultDialog(
			gui.mainFrame, _streamClean(self._text), self._onAsk, self._record, self._onContinue, self._onDo)
		self._shown = len(self._text)
		show(self._dialog)
		self._onOpened()

	def _sync(self):
		if self._dialog and self._shown < len(self._text):
			self._dialog.appendText(_streamClean(self._text[self._shown:]))
			self._shown = len(self._text)

	def _finish(self, finalText):
		if self._dialog is None:
			self._open()
		if self._dialog:
			self._dialog.setFinalText(finalText)
			sounds.play("done")


def _streamClean(text):
	return text.replace("**", "").replace("`", "").replace("##", "")


def show(dialog):
	"""Show a modeless dialog in front, the way NVDA's own windows appear."""
	gui.mainFrame.prePopup()
	dialog.Show()
	dialog.Raise()
	gui.mainFrame.postPopup()


class LearnedLinesDialog(wx.Dialog):
	"""The instructions for answers that VisionClaw learned by itself (docs/skillschain.md, Part 11): a list of
	them, each read whole, and a button that forgets the chosen one. They stand below the user's own instructions
	and never take their place. lines(): the texts now; forget(text): take one away, True where it was there."""

	def __init__(self, parent, lines, forget):
		# Translators: Title of the window that lists the instructions VisionClaw learned by itself.
		super().__init__(parent, title=_("Instructions VisionClaw learned by itself"))
		self._lines, self._forget = lines, forget
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the list of instructions VisionClaw learned by itself.
		main.Add(wx.StaticText(self, label=_("&Learned instructions, which go with VisionClaw's answers after its own wording and before yours:")),
			flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.list = wx.ListBox(self, choices=[], size=(600, 160))
		main.Add(self.list, flag=wx.LEFT | wx.RIGHT | wx.EXPAND, border=10)
		row = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Button that forgets the learned instruction chosen in the list.
		self.forgetBtn = wx.Button(self, label=_("&Forget this line"))
		closeBtn = wx.Button(self, wx.ID_CLOSE)
		row.Add(self.forgetBtn)
		row.Add(closeBtn, flag=wx.LEFT, border=10)
		main.Add(row, flag=wx.ALL, border=10)
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		self.forgetBtn.Bind(wx.EVT_BUTTON, lambda e: self.forget())
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.Destroy())
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.SetEscapeId(wx.ID_CLOSE)
		self.fill()
		self.list.SetFocus()

	def fill(self):
		texts = list(self._lines() or [])
		self._texts = texts
		# Translators: The one line of the list of learned instructions when there is none.
		self.list.Set(texts or [_("VisionClaw has learned no instruction for its answers.")])
		self.list.SetSelection(0)
		self.forgetBtn.Enable(bool(texts) and self._forget is not None)

	def forget(self):
		index = self.list.GetSelection()
		if not self._texts or index < 0 or index >= len(self._texts) or self._forget is None:
			return
		text = self._texts[index]
		done = self._forget(text)
		self.fill()
		# Translators: Said after a learned instruction was forgotten, or could not be.
		ui.message(_("Forgotten: {text}").format(text=text) if done else _("That line could not be forgotten."))
		self.list.SetFocus()


class AnswersDialog(wx.Dialog):
	"""How VisionClaw answers: the user's own instructions and every part of claw/prompts.py the user may rewrite.
	A list of them, and one edit box with the chosen one's text, which can be read line by line and rewritten.
	Each can be put back to VisionClaw's original wording, and all of them at once; nothing is kept before OK.
	names: (key, name) in the order shown, the user's own instructions first under "own"; values maps each key
	to its text now; defaults maps each key to the original ("" for "own"); onSave(values) keeps them."""

	def __init__(self, parent, names, values, defaults, onSave, learnedLines=None, forgetLine=None):
		# Translators: Title of the window where the user reads and changes how VisionClaw answers.
		super().__init__(parent, title=_("How VisionClaw answers"))
		# learnedLines(): the instructions VisionClaw learned by itself, as texts; forgetLine(text): take one away.
		self._learnedLines, self._forgetLine = learnedLines, forgetLine
		self._names = list(names)
		self._values = dict(values)
		self._defaults = dict(defaults)
		self._onSave = onSave
		self._shown = None
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the list of instructions VisionClaw follows, which the user can change.
		main.Add(wx.StaticText(self, label=_("&Instructions:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.list = wx.ListBox(self, choices=[self._label(key) for key, _name in self._names], size=(600, 140))
		main.Add(self.list, flag=wx.LEFT | wx.RIGHT | wx.EXPAND, border=10)
		# Translators: Label of the box with the words of the instruction chosen in the list.
		main.Add(wx.StaticText(self, label=_("&Words of this instruction (an empty box is the original):")),
			flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.text = wx.TextCtrl(self, size=(600, 150), style=wx.TE_MULTILINE)
		main.Add(self.text, flag=wx.LEFT | wx.RIGHT | wx.EXPAND, border=10)
		row = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Button that puts back VisionClaw's original wording of the instruction chosen in the list.
		self.restoreOneBtn = wx.Button(self, label=_("&Restore the original of this instruction"))
		# Translators: Button that puts back VisionClaw's original wording of every instruction, and empties the
		# user's own instructions.
		self.restoreAllBtn = wx.Button(self, label=_("Restore &all originals"))
		row.Add(self.restoreOneBtn)
		row.Add(self.restoreAllBtn, flag=wx.LEFT, border=10)
		# Translators: Button in the window "How VisionClaw answers" that opens the list of instructions VisionClaw
		# learned by itself from what the user asked for more than once; each can be forgotten there.
		self.learnedBtn = wx.Button(self, label=_("Instructions VisionClaw &learned by itself..."))
		row.Add(self.learnedBtn, flag=wx.LEFT, border=10)
		self.learnedBtn.Bind(wx.EVT_BUTTON, lambda e: self.showLearned())
		self.learnedBtn.Enable(learnedLines is not None)
		main.Add(row, flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		okBtn = wx.Button(self, wx.ID_OK)
		cancelBtn = wx.Button(self, wx.ID_CANCEL)
		buttons.Add(okBtn)
		buttons.Add(cancelBtn, flag=wx.LEFT, border=10)
		main.Add(buttons, flag=wx.ALL | wx.ALIGN_RIGHT, border=10)
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		self.list.Bind(wx.EVT_LISTBOX, lambda e: self.show(self.list.GetSelection()))
		self.text.Bind(wx.EVT_TEXT, lambda e: self._edited())
		self.restoreOneBtn.Bind(wx.EVT_BUTTON, lambda e: self.restoreOne())
		self.restoreAllBtn.Bind(wx.EVT_BUTTON, lambda e: self.restoreAll())
		okBtn.Bind(wx.EVT_BUTTON, lambda e: self.save())
		cancelBtn.Bind(wx.EVT_BUTTON, lambda e: self.Destroy())
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.list.SetSelection(0)
		self.show(0)
		self.list.SetFocus()

	def showLearned(self):
		"""The instructions VisionClaw learned by itself, in a list; one can be forgotten."""
		if self._learnedLines is None:
			return
		self._learnedDialog = LearnedLinesDialog(self, self._learnedLines, self._forgetLine)
		self._learnedDialog.Show()

	def _changed(self, key):
		text = " ".join(str(self._values.get(key) or "").split())
		return bool(text) and text != " ".join(self._defaults.get(key, "").split())

	def _label(self, key):
		name = dict(self._names)[key]
		if key == "own":
			# Translators: How the user's own instructions are listed when they wrote none, or wrote some.
			return name + (_(" (written by you)") if self._changed(key) else _(" (none)"))
		# Translators: Added to an instruction in the list when the user changed VisionClaw's original wording.
		return name + (_(" (changed)") if self._changed(key) else "")

	def show(self, index):
		"""Show the instruction at index in the edit box."""
		if index < 0:
			return
		self._shown = None  # the box is being filled, not edited
		key = self._names[index][0]
		self.text.SetValue(self._values.get(key) or self._defaults.get(key, ""))
		self._shown = key

	def _edited(self):
		if self._shown is None:
			return
		self._values[self._shown] = self.text.GetValue()
		index = [key for key, _name in self._names].index(self._shown)
		label = self._label(self._shown)
		if self.list.GetString(index) != label:
			self.list.SetString(index, label)

	def restoreOne(self):
		index = self.list.GetSelection()
		if index < 0:
			return
		key, name = self._names[index]
		self._values[key] = ""
		self.list.SetString(index, self._label(key))
		self.show(index)
		# Translators: Said after one instruction was put back to VisionClaw's original wording. {name} is it.
		ui.message(_("{name}: the original is back. Press OK to keep it.").format(name=name))

	def restoreAll(self):
		for index, (key, _name) in enumerate(self._names):
			self._values[key] = ""
			self.list.SetString(index, self._label(key))
		self.show(max(0, self.list.GetSelection()))
		# Translators: Said after every instruction was put back to VisionClaw's original wording.
		ui.message(_("Every instruction is back to the original, and your own instructions are empty. Press OK to keep it."))

	def save(self):
		values = dict(self._values)
		self.Destroy()
		self._onSave(values)
