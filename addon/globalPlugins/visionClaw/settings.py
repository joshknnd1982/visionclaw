# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - settings panel in NVDA's Settings dialog.

import os

import addonHandler
import config
import gui
import ui
import wx
from gui import guiHelper

from . import clawui, padtools
from .claw import appaccess, backend, busy, catalog, debuglog, enginekinds, goose, janas, learnrules, llm, memories, modelpick, policy, tune, universal, updates, windowlearn
from .claw import voice as voiceWords
from .claw import host

addonHandler.initTranslation()

CONF_SECTION = "visionClaw"
SEARCH_IDS = ("duckduckgo", "google", "bing")
SEARCH_ENGINES = ["DuckDuckGo", "Google", "Bing"]
# When the VisionClaw chat searches the internet (docs/PLAN-chatbot.md, Phase 5; claw/websearch.py): by itself when it
# needs to (the owner's decision D5, the default), only when the user says to search, never.
CHAT_SEARCH_IDS = ("auto", "asked", "never")


def chatSearchLabels():
	"""The choices of the setting "Search the internet in the chat", in the order of CHAT_SEARCH_IDS."""
	return [
		# Translators: Choices of when the VisionClaw chat searches the internet, in the user's own browser.
		_("When the chat thinks it needs to"),
		_("Only when I say to search"),
		_("Never"),
	]
# The values of the settings for PowerShell, chains and tools, in the order their choices are shown (the same
# values as the add-on's configuration takes; docs/skillschain.md, Part 08, section 10).
PS_ASK = ("every", "changes")
# The engines the models can run in, in the order their choices are shown (claw/enginekinds.py).
ENGINE_KINDS = (enginekinds.LLAMA_ID, enginekinds.JANAS_ID)
PS_ROUNDS = ("3", "6", "10")
PS_TIMEOUTS = ("30", "60", "120", "300")
CHAIN_ASK = ("long", "always", "never")
# How much is asked while a task is worked out step by step (claw/universal.py), and not at all.
GOOSE_ASK = ("task", "every", "free")
WORK_ASK = universal.LEVELS + (universal.OFF,)
TOOLS_BUDGETS = ("250", "500", "1000")


def backendLabels():
	return [
		# Translators: Choices for where the AI models run.
		_("Automatic: dedicated graphics card, then Vulkan, then the processor"),
		_("Dedicated graphics card"),
		_("Vulkan: any graphics chip, leaves a dedicated card free"),
		_("Processor only"),
	]


class VisionClawPanel(gui.settingsDialogs.SettingsPanel):
	# Translators: Title of the VisionClaw settings panel.
	title = _("VisionClaw")
	# Set by the global plugin.
	plugin = None

	def makeSettings(self, settingsSizer):
		c = config.conf[CONF_SECTION]
		helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)

		def checkbox(label, key):
			box = helper.addItem(wx.CheckBox(self, label=label))
			box.SetValue(c[key])
			return box

		# Translators: Label of the choice of where the AI models run.
		self.backend = helper.addLabeledControl(_("Run the models on (&graphics):"), wx.Choice, choices=backendLabels())
		self.backend.SetSelection(backend.CHOICES.index(c["backend"]) if c["backend"] in backend.CHOICES else 0)
		if self.plugin is not None:
			# Translators: Shown in settings. {devices} lists the graphics chips that were found.
			found = _("Graphics found: {devices}").format(devices=self.plugin.devicesText())
			helper.addItem(wx.StaticText(self, label=found))
		self.sideBySide = checkbox(
			# Translators: Checkbox in settings.
			_("When both models do not fit on one graphics chip, run the &second one on another chip or the "
				"processor, instead of the two taking turns"), "sideBySide")
		self.reasoning = helper.addLabeledControl(
			# Translators: Label of the choice of how much the models think before they act.
			_("How much the models &think before acting:"), wx.Choice, choices=clawui.reasoningLabels())
		self.reasoning.SetSelection(
			policy.REASONING_CHOICES.index(c["reasoning"]) if c["reasoning"] in policy.REASONING_CHOICES else 0)
		self.gemmaThinking = helper.addLabeledControl(
			# Translators: Label of the choice of how Gemma 4 models think for themselves (claw/llm.py, GEMMA_THINKING).
			_("Gemma 4's own thi&nking:"), wx.Choice, choices=clawui.gemmaThinkingLabels())
		self.gemmaThinking.SetSelection(
			llm.GEMMA_THINKING.index(c["gemmaThinking"]) if c["gemmaThinking"] in llm.GEMMA_THINKING else 0)
		self.oneAtATime = helper.addLabeledControl(
			# Translators: Label of the choice of whether the models are asked one small question at a time.
			_("Ask the models &one small question at a time:"), wx.Choice, choices=clawui.stepwiseLabels())
		self.oneAtATime.SetSelection(
			policy.STEPWISE_CHOICES.index(c["oneAtATime"]) if c["oneAtATime"] in policy.STEPWISE_CHOICES else 0)
		self.modelPick = helper.addLabeledControl(
			# Translators: Label of the choice of who picks the model for each job (claw/modelpick.py).
			_("Which &model does each job:"), wx.Choice, choices=[
				# Translators: A choice of who picks the model for each job: the user, in the models window.
				_("The models I chose in the models window; VisionClaw only suggests"),
				# Translators: A choice of who picks the model for each job: VisionClaw, among the downloaded models.
				_("VisionClaw picks from the models on this computer for each request, without asking"),
			])
		self.modelPick.SetSelection(modelpick.CHOICES.index(c["modelPick"]) if c["modelPick"] in modelpick.CHOICES else 0)
		self.remember = helper.addLabeledControl(
			# Translators: Label of the choice of when VisionClaw keeps something the user said, as a memory.
			_("&Remember things:"), wx.Choice, choices=[
				# Translators: Choices for when VisionClaw keeps a memory.
				_("When I ask, and when I say something lasting about myself or how I like things"),
				_("Only when I ask it to remember"),
				_("Never"),
			])
		self.remember.SetSelection(memories.WHEN.index(c["remember"]) if c["remember"] in memories.WHEN else 0)
		# Translators: Button in settings that opens the window of what VisionClaw remembers, to delete some or all.
		self.memoriesBtn = helper.addItem(wx.Button(self, label=_("What VisionClaw remem&bers, to forget some or all...")))
		self.memoriesBtn.Bind(wx.EVT_BUTTON, lambda e: self._openFolder("memories"))
		self.learnLevel = helper.addLabeledControl(
			# Translators: Label of the choice of how much VisionClaw writes down by itself, without being asked: what it
			# notices about how the user works, instructions for its answers, skills and chains from requests that went well.
			_("How much VisionClaw learns by &itself:"), wx.Choice, choices=[
				# Translators: A choice of how much VisionClaw learns by itself: nothing.
				_("Nothing: only what I ask it to remember"),
				# Translators: A choice of how much VisionClaw learns by itself: it asks before it keeps something.
				_("Ask me first, each time, before it keeps a memory, an instruction or a skill"),
				# Translators: A choice of how much VisionClaw learns by itself: it keeps things and says so in a sentence.
				_("By itself, and tell me in one sentence after the answer"),
				# Translators: A choice of how much VisionClaw learns by itself: it keeps things and says nothing.
				_("By itself and quietly; I ask what it learned when I want to hear it"),
			])
		self.learnLevel.SetSelection(learnrules.LEVELS.index(learnrules.level(c["learnLevel"])))
		# Translators: Button in settings that opens the folder with everything VisionClaw wrote down by itself: the
		# list of it, the instructions it learned, and the list of where it never learns.
		self.learnedBtn = helper.addItem(wx.Button(self, label=_("What VisionClaw learned by itself, to read or delete...")))
		self.learnedBtn.Bind(wx.EVT_BUTTON, lambda e: self._openFolder("learned"))
		self.psAsk = helper.addLabeledControl(
			# Translators: Label of the choice of when VisionClaw asks before it runs a PowerShell script.
			_("PowerShell: before a script runs, VisionClaw says what it does and as&ks:"), wx.Choice, choices=[
				# Translators: A choice of when VisionClaw asks before a PowerShell script: always.
				_("Before every script, also one that only looks"),
				# Translators: A choice of when VisionClaw asks before a PowerShell script: only one that changes something.
				_("Only before a script that changes something; one proven to only look runs without a question"),
			])
		self.psAsk.SetSelection(PS_ASK.index(c["psAsk"]) if c["psAsk"] in PS_ASK else 0)
		self.psRounds = helper.addLabeledControl(
			# Translators: Label of the choice of how often VisionClaw tries again when a script it wrote does not work.
			_("Most tries when a script VisionClaw wrote does not work:"), wx.Choice, choices=list(PS_ROUNDS))
		self.psRounds.SetSelection(PS_ROUNDS.index(c["psRounds"]) if c["psRounds"] in PS_ROUNDS else 1)
		self.psTimeout = helper.addLabeledControl(
			# Translators: Label of the choice of how many seconds a PowerShell script may run before it is ended.
			_("Longest a script may run, in seconds, before VisionClaw ends it:"), wx.Choice, choices=list(PS_TIMEOUTS))
		self.psTimeout.SetSelection(PS_TIMEOUTS.index(c["psTimeout"]) if c["psTimeout"] in PS_TIMEOUTS else 1)
		self.nativeBuild = checkbox(
			# Translators: Checkbox in settings. When on, VisionClaw may have its largest model write a small native
			# program that looks deeper into a window, as a last resort; it asks three times before anything is built or run.
			_("Let VisionClaw write small native helpers as a last resort, after asking each time"),
			"nativeBuild")
		self.psStall = checkbox(
			# Translators: Checkbox in settings. When a model has sent nothing for three minutes while VisionClaw works with
			# PowerShell, that one question is ended and the request goes on.
			_("End a question to a model that has sent nothing for three minutes while VisionClaw works with PowerShell"),
			"psStall")
		self.chainAsk = helper.addLabeledControl(
			# Translators: Label of the choice of when VisionClaw asks before it does a request of several steps as a chain.
			_("Before a request of several steps, say the steps and ask:"), wx.Choice, choices=[
				# Translators: Choices for when VisionClaw asks before a chain of steps.
				_("When there are four steps or more; fewer are only said"),
				_("Also for a shorter one that changes something"),
				_("Never ask about the steps; only say them (each step that changes something still asks for itself)"),
			])
		self.chainAsk.SetSelection(CHAIN_ASK.index(c["chainAsk"]) if c["chainAsk"] in CHAIN_ASK else 0)
		self.workAsk = helper.addLabeledControl(
			# Translators: Label of the choice of how much VisionClaw asks while it works out, one small step at a time,
			# a request that none of its ready-made jobs fits.
			_("When no ready-made job fits a request and VisionClaw works it out step by step, ask:"), wx.Choice, choices=[
				# Translators: Choices for how much VisionClaw asks while it works a task out step by step.
				_("Once for the task; then it goes on and says each step"),
				_("Only before what cannot be taken back; each step is said"),
				_("Before every step"),
				_("Do not work it out step by step; plan it ahead instead"),
			])
		self.workAsk.SetSelection(WORK_ASK.index(c["workAsk"]) if c["workAsk"] in WORK_ASK else 0)
		self.gooseShell = helper.addLabeledControl(
			# Translators: Label of the choice of the command shell Goose, an AI agent that writes programs, works with.
			_("Goose, which writes programs, runs its commands in:"), wx.Choice, choices=[
				# Translators: Choice for the command shell Goose works with, on Linux.
				_("bash; VisionClaw reads each command to you word for word and asks"),
			] if host.LINUX else [
				# Translators: Choices for the command shell Goose works with.
				_("PowerShell; VisionClaw can say what most commands do"),
				_("Git Bash; VisionClaw reads each command to you word for word and asks"),
				_("The Windows command prompt, cmd; VisionClaw reads each command to you word for word and asks"),
			])
		self.gooseShell.SetSelection(goose.SHELLS.index(c["gooseShell"]) if c["gooseShell"] in goose.SHELLS and not host.LINUX else 0)
		self.gooseAsk = helper.addLabeledControl(
			# Translators: Label of the choice of how often VisionClaw asks while Goose works on a task.
			_("While Goose works on a task, ask:"), wx.Choice, choices=[
				# Translators: Choices for how often VisionClaw asks while Goose works on a task.
				_("Once for the task, and before each command; changes of files are said"),
				_("Before every change of a file, and before each command"),
				_("Only before what cannot be put back; Goose writes and runs its commands by itself"),
			])
		self.gooseAsk.SetSelection(GOOSE_ASK.index(c["gooseAsk"]) if c["gooseAsk"] in GOOSE_ASK else 0)
		self.gooseOffer = helper.addLabeledControl(
			# Translators: Label of the choice of whether a request to write a program goes to Goose where the words do not name it.
			_("Hand coding projects to Goose:"), wx.Choice, choices=[
				# Translators: Choices for whether a request to write a program goes to Goose.
				_("Ask me, where I do not name Goose"),
				_("Always; the task itself is still asked about"),
				_("Only when I name Goose"),
			])
		self.gooseOffer.SetSelection(goose.OFFERS.index(c["gooseOffer"]) if c["gooseOffer"] in goose.OFFERS else 0)
		# Translators: Check box in settings: whether VisionClaw tests each program Goose writes or changes, before the user gets it.
		self.gooseTests = helper.addItem(wx.CheckBox(self, label=_("Test every program and every change before I get it")))
		self.gooseTests.SetValue(c["gooseTests"])
		# Translators: Check box in settings: whether the answers of Goose are read out by themselves in Goose's own window.
		self.gooseSpeaks = helper.addItem(wx.CheckBox(self, label=_("Read Goose's answers in its own window as they come")))
		self.gooseSpeaks.SetValue(c["gooseSpeaks"])
		# Translators: Button in settings that installs and sets up Goose, an AI agent that writes programs, after a question.
		self.gooseBtn = helper.addItem(wx.Button(self, label=_("Set up Goose for coding...")))
		self.gooseBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.startClawTask("set up Goose", config.conf[CONF_SECTION]["reasoning"]) if self.plugin else None)
		# Translators: Button in settings that looks on GitHub for a newer Goose, from the fork that puts accessibility first or from the original project, as the user then chooses; it asks first.
		self.gooseUpdateBtn = helper.addItem(wx.Button(self, label=_("Look for a newer Goose now...")))
		self.gooseUpdateBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.startClawTask("update Goose", config.conf[CONF_SECTION]["reasoning"]) if self.plugin else None)
		self.toolsBudget = helper.addLabeledControl(
			# Translators: Label of the choice of how much room, in megabytes, tools VisionClaw downloads may take.
			_("How much room the tools VisionClaw downloads may take, in megabytes:"), wx.Choice, choices=list(TOOLS_BUDGETS))
		self.toolsBudget.SetSelection(TOOLS_BUDGETS.index(c["toolsBudget"]) if c["toolsBudget"] in TOOLS_BUDGETS else 1)
		# Translators: Button in settings that says which command-line tools VisionClaw downloaded and how to remove one.
		self.toolsBtn = helper.addItem(wx.Button(self, label=_("Tools VisionClaw downloaded...")))
		self.toolsBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showTools() if self.plugin else None)
		# Translators: Button in settings that says which guides and lessons VisionClaw can download when asked.
		self.downloadsBtn = helper.addItem(wx.Button(self, label=_("What VisionClaw can download for you...")))
		self.downloadsBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showDownloads() if self.plugin else None)
		# Translators: Button in settings that opens the folder of documents VisionClaw looks things up in.
		self.libraryBtn = helper.addItem(wx.Button(self, label=_("Open your li&brary of documents...")))
		self.libraryBtn.Bind(wx.EVT_BUTTON, lambda e: self._openFolder("library"))
		# Translators: Label of the choice of search engine used when the user asks to search the web.
		self.searchEngine = helper.addLabeledControl(_("Search the &web with:"), wx.Choice, choices=SEARCH_ENGINES)
		self.searchEngine.SetSelection(
			SEARCH_IDS.index(c["searchEngine"]) if c["searchEngine"] in SEARCH_IDS else 0)
		self.chatSearch = helper.addLabeledControl(
			# Translators: Label of the choice of when the VisionClaw chat searches the internet.
			_("Search the internet in the cha&t:"), wx.Choice, choices=chatSearchLabels())
		self.chatSearch.SetSelection(
			CHAT_SEARCH_IDS.index(c["chatSearch"]) if c["chatSearch"] in CHAT_SEARCH_IDS else 0)
		self.controller = helper.addLabeledControl(
			# Translators: Label of the choice of what VisionClaw does with a game controller.
			_("Game controller (NVDA+Alt+&J turns controller mode on and off):"), wx.Choice, choices=[
				# Translators: Choices for what VisionClaw does with a game controller.
				_("Tell me when one is connected, and listen for its View and Menu buttons held together"),
				_("Listen for its buttons, but say nothing when one is connected"),
				_("Do not look for a game controller"),
			])
		self.controller.SetSelection(padtools.CHOICES.index(c["controller"]) if c["controller"] in padtools.CHOICES else 0)
		self.speechModel = helper.addLabeledControl(
			# Translators: Label of the choice of the speech model that listens when the user asks by voice.
			_("Speech model for asking by voice (NVDA+Alt+&V listens; it is downloaded when you first use it, after a question):"),
			wx.Choice, choices=[voiceWords.label(entry) for entry in voiceWords.MODELS])
		speechIds = [entry["id"] for entry in voiceWords.MODELS]
		self.speechModel.SetSelection(
			speechIds.index(c["speechModel"]) if c["speechModel"] in speechIds else speechIds.index(voiceWords.SUGGESTED))
		self.autoFixAddons = checkbox(
			# Translators: Checkbox in settings.
			_("When an add-on VisionClaw wrote fails, have the models debug and correct it b&y themselves"),
			"autoFixAddons")
		self.confirmChanges = checkbox(
			# Translators: Checkbox in settings.
			_("Ask me before VisionClaw &changes a setting, clicks, presses keys or types"), "confirmChanges")
		self.speakProgress = checkbox(
			# Translators: Checkbox in settings.
			_("Say each step while VisionClaw works on a re&quest"), "speakProgress")
		self.streamAnswers = checkbox(
			# Translators: Checkbox in settings. Turned off, an answer or a description is spoken whole when the model
			# has finished writing it.
			_("Speak answers and descriptions a sentence at a &time while the model writes them (turn this off if speech "
				"stutters on a slow computer)"), "streamAnswers")
		self.scratchpads = checkbox(
			# Translators: Checkbox in settings. Turned off, the models do not write down what they find while they work or
			# learn from it, and descriptions are not kept; a task scratchpad the user starts is kept either way.
			_("Let the models keep scratch&pads: write down what they find while they work, learn from it in each program "
				"and website, and keep the last descriptions"), "scratchpads")
		self.useNvdaLog = checkbox(
			# Translators: Checkbox in settings. VisionClaw reads only the errors, warnings and information NVDA logs, never
			# what was typed or spoken.
			_("Read NVDA's &log while VisionClaw works: errors, drivers that fell back and freezes, never what you typed "
				"or what was spoken"), "useNvdaLog")
		self.nvdaLogWatch = checkbox(
			# Translators: Checkbox in settings. When it is on, VisionClaw says one sentence when NVDA logs an error.
			_("Say when NVDA logs an &error"), "nvdaLogWatch")
		self.statusUpdates = helper.addLabeledControl(
			# Translators: Label of the choice of when VisionClaw says by itself how far a long request, description or
			# answer is.
			_("&Status updates while VisionClaw takes long, as with a large model or high thinking (NVDA+Alt+P says one "
				"at any time):"), wx.Choice, choices=clawui.statusLabels())
		self.statusUpdates.SetSelection(
			busy.CHOICES.index(c["statusUpdates"]) if c["statusUpdates"] in busy.CHOICES else busy.CHOICES.index(busy.SUGGESTED))
		self.programFollow = helper.addLabeledControl(
			# Translators: Label of the choice of what VisionClaw does when the user moves to another window of a program
			# they asked it to make accessible.
			_("When you move to another &window of a program VisionClaw is making accessible:"), wx.Choice, choices=[
				# Translators: A choice for another window of a program VisionClaw is making accessible.
				_("Learn it and tell me in one sentence"),
				# Translators: A choice for another window of a program VisionClaw is making accessible.
				_("Learn it quietly"),
				# Translators: A choice for another window of a program VisionClaw is making accessible.
				_("Only when I ask")])
		self.programFollow.SetSelection(
			appaccess.FOLLOW_CHOICES.index(c["programFollow"]) if c["programFollow"] in appaccess.FOLLOW_CHOICES else 0)
		self.learnMode = helper.addLabeledControl(
			# Translators: Label of the choice of how VisionClaw learns how a window is laid out when the user's words
			# name neither a quick look nor a deep look.
			_("How VisionClaw &learns a window, when you name neither a quick nor a deep look:"), wx.Choice, choices=[
				# Translators: A choice for how VisionClaw learns how a window is laid out.
				_("Ask me each time"),
				# Translators: A choice for how VisionClaw learns how a window is laid out.
				_("A quick look, from the window's picture alone"),
				# Translators: A choice for how VisionClaw learns how a window is laid out.
				_("A deep look: NVDA is asked about every control, and the picture is used for the rest")])
		self.learnMode.SetSelection(
			windowlearn.SETTING.index(c["learnMode"]) if c["learnMode"] in windowlearn.SETTING else windowlearn.SETTING.index(windowlearn.DEEP))
		self.offerHelp = checkbox(
			# Translators: Checkbox in settings. VisionClaw offers help in one sentence, and does nothing unless the user
			# presses NVDA+Alt+Y.
			_("Offer &help when a window, dialog or control tells NVDA little (NVDA+Alt+Y takes it)"), "offerHelp")
		self.ownVoice = checkbox(
			# Translators: Checkbox in settings.
			_("Speak with VisionClaw's o&wn voice, once you have set one. To set it, close this window and ask "
				"VisionClaw: customise your voice"), "ownVoice")
		if self.plugin is not None:
			# Translators: Label of the box in settings that lists the models on this computer.
			self.modelsText = helper.addLabeledControl(
				_("&Models on this computer:"), wx.TextCtrl, value=self.plugin.modelsSummary(),
				size=(480, 90), style=wx.TE_MULTILINE | wx.TE_READONLY)
		self.updateCheck = helper.addLabeledControl(
			# Translators: Label of the choice of when VisionClaw looks for a newer version of itself.
			_("Look for a newer version of VisionClaw (&update):"), wx.Choice, choices=[
				# Translators: Choices for when VisionClaw looks for a newer version of itself.
				_("Only when I ask, with NVDA+Alt+U or the button below"),
				_("When NVDA starts, at most once a day, and tell me"),
			])
		self.updateCheck.SetSelection(updates.MODES.index(c["updateCheck"]) if c["updateCheck"] in updates.MODES else 0)
		# Translators: Button in settings that looks for a newer version of VisionClaw now.
		self.updateBtn = helper.addItem(wx.Button(self, label=_("Look for a newer version no&w...")))
		self.updateBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.updater.check() if self.plugin else None)
		if self.plugin is not None and getattr(self.plugin, "engines", None) is not None:
			# Translators: Label of the box in settings that says which engine runs VisionClaw's models.
			self.engineText = helper.addLabeledControl(
				_("The engine that runs the models:"), wx.TextCtrl, value=self._engineText(),
				size=(480, 90), style=wx.TE_MULTILINE | wx.TE_READONLY)
		self.engineCheck = helper.addLabeledControl(
			# Translators: Label of the choice of when VisionClaw looks for a newer build of its engine, llama.cpp.
			_("Look for a newer engine, llama.cpp:"), wx.Choice, choices=[
				# Translators: Choices for when VisionClaw looks for a newer build of its engine.
				_("Only when I ask, with the button below or in words"),
				_("When NVDA starts, at most once a day, and tell me"),
			])
		self.engineCheck.SetSelection(updates.MODES.index(c["engineCheck"]) if c["engineCheck"] in updates.MODES else 0)
		# Translators: Button in settings that looks for a newer build of VisionClaw's engine now, and offers it.
		self.engineBtn = helper.addItem(wx.Button(self, label=_("Look for a newer engine now...")))
		self.engineBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.engines.check() if self.plugin else None)
		self.engineTune = helper.addLabeledControl(
			# Translators: Label of the choice of when VisionClaw finds out which settings of its engine are fastest on this computer.
			_("Tune the engine for this computer:"), wx.Choice, choices=[
				# Translators: Choices for when VisionClaw tunes its engine.
				_("By itself, after an update and while I am away from the keyboard"),
				_("Only when I ask, in words"),
			])
		self.engineTune.SetSelection(tune.MODES.index(c["engineTune"]) if c["engineTune"] in tune.MODES else 0)
		self.engineKind = helper.addLabeledControl(
			# Translators: Label of the choice of the engine VisionClaw's models run in.
			_("Engine the models run in:"), wx.Choice, choices=[
				# Translators: The two engines VisionClaw's models can run in.
				_("llama.cpp: every model, pictures too"),
				_("Janas-LLM: a mixture of experts on a computer with little memory, text only"),
			])
		self.engineKind.SetSelection(ENGINE_KINDS.index(c["engineKind"]) if c["engineKind"] in ENGINE_KINDS else 0)
		self._picturesModels = [None] + self._seeing()
		self.picturesModel = helper.addLabeledControl(
			# Translators: Label of the choice of the model that looks at pictures while the model for planning reads text only.
			_("Model for pictures while the vision model reads text only:"), wx.Choice, choices=[
				# Translators: The first choice of the model for pictures: VisionClaw's own suggestion.
				_("The one VisionClaw suggests")] + [catalog.displayName(entry) for entry in self._picturesModels[1:]])
		at = [entry["id"] if entry else "" for entry in self._picturesModels]
		self.picturesModel.SetSelection(at.index(c["picturesModel"]) if c["picturesModel"] in at else 0)
		self.debugLog = helper.addLabeledControl(
			# Translators: Label of the choice of how much VisionClaw writes into its own log.
			_("VisionClaw's own log, for finding out why something went wrong (debu&g log):"), wx.Choice, choices=[
				# Translators: Choices for how much VisionClaw writes into its own log.
				_("Detailed: every request, step, question to a model, answer and error"),
				_("Brief: requests, steps, results and errors"),
				_("Off"),
			])
		self.debugLog.SetSelection(debuglog.LEVELS.index(c["debugLog"]) if c["debugLog"] in debuglog.LEVELS else 0)
		# Translators: Button in settings that opens VisionClaw's own log.
		self.logBtn = helper.addItem(wx.Button(self, label=_("Open VisionClaw's lo&g...")))
		self.logBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.openLog() if self.plugin else None)
		# Translators: Button in settings that opens the window of VisionClaw's skills.
		self.skillsBtn = helper.addItem(wx.Button(self, label=_("Skills: read, make, change, turn off or delete th&em...")))
		self.skillsBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showSkills(self) if self.plugin else None)
		# Translators: Button in settings that opens the folder where the user's own skills are kept.
		self.skillsFolderBtn = helper.addItem(wx.Button(self, label=_("Open the skills &folder")))
		self.skillsFolderBtn.Bind(wx.EVT_BUTTON, lambda e: self._openSkillsFolder())
		# Translators: Button in settings that opens the window where the user reads and changes how VisionClaw
		# answers, and writes instructions of their own.
		self.answersBtn = helper.addItem(wx.Button(self, label=_("&How VisionClaw answers, and your own instructions...")))
		self.answersBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showAnswers(self) if self.plugin else None)
		# Translators: Button in settings that opens the window for seeing, removing and swapping models.
		self.manageBtn = helper.addItem(wx.Button(self, label=_("See, remove or swa&p models...")))
		self.manageBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showManageModels() if self.plugin else None)
		# Translators: Button in settings that opens the window for choosing and downloading models.
		self.modelsBtn = helper.addItem(wx.Button(self, label=_("Choose or &download models...")))
		self.modelsBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showDataDialog() if self.plugin else None)
		# Translators: Button in settings that makes a portable copy of VisionClaw with all its models and data.
		self.portableBtn = helper.addItem(wx.Button(self, label=_(
			"Make a portable copy of VisionClaw with everything in it, for a flash drive or another computer (e&xport)...")))
		self.portableBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showPortable(self) if self.plugin else None)
		self.autoDescribe = checkbox(
			# Translators: Checkbox in settings.
			_("&Automatically describe images without a label, photos in chats and photos in image viewers (NVDA+Alt+G)"), "autoDescribe")
		self.readAhead = checkbox(
			# Translators: Checkbox in settings.
			_("Describe images further down the page in the bac&kground, so they are ready sooner"), "readAhead")
		self.iconLabeler = checkbox(
			# Translators: Checkbox in settings.
			_("Object &names: name every object without a name or with a vague one, wherever you move (NVDA+Alt+B)"),
			"iconLabeler")
		# Translators: Button in settings that opens the window of saved object names.
		self.namesBtn = helper.addItem(wx.Button(self, label=_("Saved object names: change, forget or share them...")))
		self.namesBtn.Bind(wx.EVT_BUTTON, lambda e: self.plugin.showNames(self) if self.plugin else None)
		self.useOcr = checkbox(
			# Translators: Checkbox in settings.
			_("Use Windows &OCR to read screen text exactly"), "useOcr")
		self.overlayLive = checkbox(
			# Translators: Checkbox in settings.
			_("Keep the o&verlay up to date as the window changes"), "overlayLive")
		self.preload = checkbox(
			# Translators: Checkbox in settings.
			_("Get &ready when NVDA starts (fastest first description, uses memory)"), "preload")
		# Translators: Checkbox in settings.
		self.answerInNvdaLanguage = checkbox(_("Answer in NVDA's &language"), "answerInNvdaLanguage")
		# Translators: Checkbox in settings.
		self.progressBeeps = checkbox(_("Play a soft t&ick while waiting for a description"), "progressBeeps")
		self.chatAttachFocused = checkbox(
			# Translators: Checkbox in settings: opening the VisionClaw chat while on a document attaches it.
			_("Opening the VisionClaw chat on a document in File Explorer or on the desktop attaches it"), "chatAttachFocused")
		self.chatSuggest = checkbox(
			# Translators: A check box in settings: one sentence of examples after a file is attached to the VisionClaw chat.
			_("After a file is attached to the VisionClaw chat, say what you can ask about it"), "chatSuggest")
		if host.LINUX:
			# What is there only on Windows: shown, and not to be changed (onlinux/gate.py says why where it is asked for).
			for control in (self.psAsk, self.psRounds, self.psTimeout, self.psStall, self.nativeBuild, self.gooseTests, self.toolsBudget, self.controller,
					self.updateCheck, self.engineCheck, self.engineKind):
				control.Disable()

	def _openSkillsFolder(self):
		"""Opens the folder of the user's own skills in File Explorer. Each skill is a folder with SKILL.md in it."""
		if self.plugin is None:
			return
		folder = self.plugin.skills.folder
		try:
			self.plugin.skills.prepare()
			host.startfile(folder)
		except OSError as e:
			debuglog.error("settings", "The skills folder could not be opened", e)

	def _openFolder(self, which):
		"""Opens the folder of memories or the library in File Explorer."""
		if self.plugin is None:
			return
		try:
			if which == "library":
				self.plugin.library.prepare()
				host.startfile(self.plugin.library.folder)
			elif which == "learned":
				# Everything VisionClaw wrote down by itself: the list of it is written again first, so that it is there.
				self.plugin.curator.writeInbox()
				host.startfile(self.plugin.curator.folder)
			else:
				from . import memoriesui
				memoriesui.show(self.plugin)
		except OSError as e:
			debuglog.error("settings", f"The folder {which} could not be opened", e)

	def _seeing(self):
		"""The models on this computer that see pictures, for the one that looks at them while another runs in Janas-LLM."""
		try:
			return [e for e in self.plugin.models.installed(catalog.VISION) if catalog.PICTURES in catalog.loadedInputs(e)]
		except Exception:
			return []

	def _saveEngine(self, c):
		"""Keep the engine chosen. Janas-LLM only where it is here: otherwise the user is told how to get it."""
		kind = ENGINE_KINDS[max(0, self.engineKind.GetSelection())]
		if kind == enginekinds.JANAS_ID and kind != c["engineKind"]:
			keeper = getattr(self.plugin, "janas", None)
			if keeper is None or keeper.using() is None:
				wx.CallLater(1500, ui.message, janas.NOT_HERE)
				return
		c["engineKind"] = kind

	def _engineText(self):
		"""Which engine runs the models, in the words the user is told when they ask (claw/engines.py)."""
		try:
			return self.plugin.engines.infoText()
		except Exception as e:
			debuglog.error("engine", "What the engine is could not be said in the settings", e)
			# Translators: Shown in settings where what VisionClaw's engine is could not be read.
			return _("What the engine is could not be read. Ask VisionClaw: which engine do you use.")

	def onSave(self):
		c = config.conf[CONF_SECTION]
		if self.plugin is not None:
			self.plugin.setAutoDescribe(self.autoDescribe.GetValue())
		else:
			c["autoDescribe"] = self.autoDescribe.GetValue()
		c["backend"] = backend.CHOICES[max(0, self.backend.GetSelection())]
		c["reasoning"] = policy.REASONING_CHOICES[max(0, self.reasoning.GetSelection())]
		c["gemmaThinking"] = llm.GEMMA_THINKING[max(0, self.gemmaThinking.GetSelection())]
		c["oneAtATime"] = policy.STEPWISE_CHOICES[max(0, self.oneAtATime.GetSelection())]
		c["modelPick"] = modelpick.CHOICES[max(0, self.modelPick.GetSelection())]
		c["updateCheck"] = updates.MODES[max(0, self.updateCheck.GetSelection())]
		c["engineCheck"] = updates.MODES[max(0, self.engineCheck.GetSelection())]
		c["engineTune"] = tune.MODES[max(0, self.engineTune.GetSelection())]
		self._saveEngine(c)
		picked = self._picturesModels[max(0, self.picturesModel.GetSelection())]
		c["picturesModel"] = picked["id"] if picked else ""
		c["debugLog"] = debuglog.LEVELS[max(0, self.debugLog.GetSelection())]
		c["remember"] = memories.WHEN[max(0, self.remember.GetSelection())]
		c["learnLevel"] = learnrules.LEVELS[max(0, self.learnLevel.GetSelection())]
		c["psAsk"] = PS_ASK[max(0, self.psAsk.GetSelection())]
		c["psRounds"] = PS_ROUNDS[max(0, self.psRounds.GetSelection())]
		c["psTimeout"] = PS_TIMEOUTS[max(0, self.psTimeout.GetSelection())]
		c["psStall"] = self.psStall.GetValue()
		c["nativeBuild"] = self.nativeBuild.GetValue()
		c["chainAsk"] = CHAIN_ASK[max(0, self.chainAsk.GetSelection())]
		if not host.LINUX:
			c["gooseShell"] = goose.SHELLS[max(0, self.gooseShell.GetSelection())]
		c["gooseAsk"] = GOOSE_ASK[max(0, self.gooseAsk.GetSelection())]
		c["gooseOffer"] = goose.OFFERS[max(0, self.gooseOffer.GetSelection())]
		c["gooseTests"] = self.gooseTests.GetValue()
		c["gooseSpeaks"] = self.gooseSpeaks.GetValue()
		c["workAsk"] = WORK_ASK[max(0, self.workAsk.GetSelection())]
		c["toolsBudget"] = TOOLS_BUDGETS[max(0, self.toolsBudget.GetSelection())]
		c["controller"] = padtools.CHOICES[max(0, self.controller.GetSelection())]
		c["speechModel"] = voiceWords.MODELS[max(0, self.speechModel.GetSelection())]["id"]
		c["sideBySide"] = self.sideBySide.GetValue()
		c["autoFixAddons"] = self.autoFixAddons.GetValue()
		c["searchEngine"] = SEARCH_IDS[max(0, self.searchEngine.GetSelection())]
		c["chatSearch"] = CHAT_SEARCH_IDS[max(0, self.chatSearch.GetSelection())]
		c["confirmChanges"] = self.confirmChanges.GetValue()
		c["speakProgress"] = self.speakProgress.GetValue()
		c["streamAnswers"] = self.streamAnswers.GetValue()
		c["scratchpads"] = self.scratchpads.GetValue()
		c["useNvdaLog"] = self.useNvdaLog.GetValue()
		c["nvdaLogWatch"] = self.nvdaLogWatch.GetValue()
		c["statusUpdates"] = busy.CHOICES[max(0, self.statusUpdates.GetSelection())]
		c["programFollow"] = appaccess.FOLLOW_CHOICES[max(0, self.programFollow.GetSelection())]
		c["learnMode"] = windowlearn.SETTING[max(0, self.learnMode.GetSelection())]
		c["offerHelp"] = self.offerHelp.GetValue()
		c["chatAttachFocused"] = self.chatAttachFocused.GetValue()
		c["chatSuggest"] = self.chatSuggest.GetValue()
		c["ownVoice"] = self.ownVoice.GetValue()
		c["readAhead"] = self.readAhead.GetValue()
		c["iconLabeler"] = self.iconLabeler.GetValue()
		c["useOcr"] = self.useOcr.GetValue()
		c["overlayLive"] = self.overlayLive.GetValue()
		c["preload"] = self.preload.GetValue()
		c["answerInNvdaLanguage"] = self.answerInNvdaLanguage.GetValue()
		c["progressBeeps"] = self.progressBeeps.GetValue()
		if self.plugin is not None:
			self.plugin.onSettingsSaved()
