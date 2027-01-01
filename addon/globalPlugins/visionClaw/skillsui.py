# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the skills window (NVDA+Alt+I). A list of every skill, VisionClaw's own and the user's; below it a
# read-only box with everything about the chosen one, which can be read line by line; and buttons to make a new
# skill, change the chosen one, turn it off or on, delete it, take in a skill file someone shared, and open the
# folder where the user's skills are kept. A skill is text, never code, so nobody has to read code here.
# The window that makes or changes a skill has a field for each part, and the steps are chosen from a list of
# what VisionClaw can do, each with the words it is given.
# The skills can be shown by where they apply (claw/scope.py): all of them, those for where the user was when the
# window opened, by kind of job, kind of program, program, window, kind of control, class or NVDA's role, and those
# that need a tool. The first control chooses the view, the second the group within it, the third is the skills.
# The PowerShell abilities can be read here the same way; they are changed as files, not in this window.
# The chains of steps (claw/skillchain.py) are read here too, and turned off or on; they are made and deleted in
# words ("make a chain that ...", "delete the chain ...") or as files.
# Everything is a standard control with a label, worked with Tab, the arrow keys, Enter, Space and Escape.

import os

import addonHandler
import gui
import ui
import wx

from . import checklist
from .claw import planner, scope, skillchain, skills as skillsModule
from .claw import host

# The views of the skills window: (what it sorts by, its label).
ALL, HERE, TOOLS, ABILITIES, CHAINS = "all", "here", "tools", "abilities", "chains"
# What VisionClaw learned by itself (docs/skillschain.md, Part 11): skills and chains it kept from requests that went
# well more than once. Read here; kept, turned off and forgotten in words.
LEARNED = "learned"


def views():
	return [
		# Translators: A way of showing the skills in the skills window.
		(ALL, _("All skills")),
		# Translators: A way of showing the skills in the skills window: those that fit the program, window and control
		# the user was in when the window opened.
		(HERE, _("For where I am now")),
		# Translators: A way of showing the skills in the skills window.
		("type", _("By kind of job")),
		# Translators: A way of showing the skills in the skills window.
		("app type", _("By kind of program")),
		# Translators: A way of showing the skills in the skills window.
		("app", _("By program")),
		# Translators: A way of showing the skills in the skills window.
		("window", _("By window")),
		# Translators: A way of showing the skills in the skills window.
		("control", _("By kind of control")),
		# Translators: A way of showing the skills in the skills window.
		("class", _("By class")),
		# Translators: A way of showing the skills in the skills window.
		("role", _("By NVDA's role")),
		# Translators: A way of showing the skills in the skills window.
		(TOOLS, _("Skills that need a tool")),
		# Translators: A way of showing the skills window's list: VisionClaw's PowerShell abilities instead of skills.
		(ABILITIES, "VisionClaw's abilities, by kind of job" if host.LINUX else _("PowerShell abilities, by kind of job")),
		# Translators: A way of showing the skills window's list: VisionClaw's chains of steps instead of skills.
		(CHAINS, _("Chains of steps")),
		# Translators: A way of showing the skills window's list: the skills and chains VisionClaw learned by itself.
		(LEARNED, _("Learned by VisionClaw itself")),
	]


def hereSaid(here):
	"""Where the user was when the window opened, in a few plain words."""
	if not here:
		# Translators: Said in the skills window when nothing is known about where the user was.
		return _("VisionClaw does not know where you were, so every skill is shown")
	parts = [scope.friendly(here.get("app") or "") or _("a program")]
	kinds = here.get("appTypes") or ()
	if kinds:
		parts.append(_("one of the {kinds}").format(kinds=scope._listed((scope.APP_TYPE_SAID.get(kind, kind) for kind in kinds), "and")))
	if here.get("windowKind"):
		parts.append(_("window: {kind}").format(kind=here["windowKind"]))
	if here.get("controlKind"):
		parts.append(_("focus on: {kind}").format(kind=here["controlKind"]))
	elif here.get("controlRole"):
		parts.append(_("focus on: {kind}").format(kind=str(here["controlRole"]).lower()))
	return ", ".join(parts)


def abilityText(ability):
	"""Everything about a PowerShell ability, as the user reads it."""
	lines = [ability.name + (f": {ability.description}" if ability.description else "")]
	lines.append("Yours." if ability.source == "yours" else "Comes with VisionClaw.")
	if getattr(ability, "isStage", False):
		lines.append("It works on what another ability found; it is not asked for alone.")
	if ability.linux == "windows":
		return f"{ability.name}\n{ability.about}"  # it is only there on Windows, and says so
	lines.append("It only looks and changes nothing." if ability.looks else
		"It changes something: what it would do is said in plain words and asked about first, every time.")
	kind = ability.scope.type
	if kind:
		said = scope.TYPE_SAID.get(kind)
		lines.append(f"Kind of job: {kind}" + (f", which is {said}." if said else "."))
	where = ability.scope.text()
	lines.append("Where it applies: " + (where if where else "everywhere."))
	lines.append("An ability is asked for in plain words; VisionClaw fills in and writes the command itself.")
	return "\n".join(lines)

addonHandler.initTranslation()


def _ask(parent, question, title, style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION):
	gui.mainFrame.prePopup()
	try:
		return gui.messageBox(question, title, style, parent)
	finally:
		gui.mainFrame.postPopup()


def _tell(parent, message, title):
	_ask(parent, message, title, wx.OK | wx.ICON_INFORMATION)


class SkillsDialog(wx.Dialog):
	"""Every skill, and what can be done with the chosen one. skills: a claw.skills.Skills. where: gives where the
	user is, asked once while the window is made, before it comes to the front. abilities: the PowerShell
	abilities (claw/psabilities.Abilities), to be read here by kind of job."""

	def __init__(self, parent, skills, where=None, abilities=None, chains=None):
		# Translators: Title of the window that lists VisionClaw's skills.
		super().__init__(parent, title=_("VisionClaw: skills"))
		self._skills = skills
		self._abilities = abilities
		# The chains of steps (claw/skillchain.Chains), to be read here and turned off or on; None to leave them out.
		self._chains = chains
		self._shown = []
		try:
			self._here = dict((where() if callable(where) else where) or {})
		except Exception:
			self._here = {}
		self._views = [view for view in views()
			if (view[0] != ABILITIES or abilities is not None) and (view[0] != CHAINS or chains is not None)]
		self._groups = []
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the choice of how the skills are shown in the skills window.
		main.Add(wx.StaticText(self, label=_("Sho&w:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.view = wx.Choice(self, choices=[label for _by, label in self._views])
		self.view.SetSelection(0)
		main.Add(self.view, flag=wx.LEFT | wx.RIGHT | wx.EXPAND, border=10)
		# Translators: Label of the list of groups within the chosen way of showing the skills.
		main.Add(wx.StaticText(self, label=_("&Group:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.group = wx.ListBox(self, size=(560, 90))
		main.Add(self.group, flag=wx.LEFT | wx.RIGHT | wx.EXPAND, border=10)
		# Translators: Label of the list of skills.
		main.Add(wx.StaticText(self, label=_("&Skills:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.list = wx.ListBox(self, size=(560, 220))
		main.Add(self.list, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		# Translators: Label of the box that shows everything about the chosen skill.
		main.Add(wx.StaticText(self, label=_("&About this skill:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.about = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(560, 200))
		main.Add(self.about, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		self.total = wx.StaticText(self, label="")
		main.Add(self.total, flag=wx.LEFT | wx.RIGHT, border=10)
		buttons = wx.GridSizer(cols=4, hgap=8, vgap=8)
		# Translators: Button that makes a new skill.
		self.newBtn = wx.Button(self, label=_("&New skill..."))
		# Translators: Button that changes the chosen skill.
		self.changeBtn = wx.Button(self, label=_("C&hange..."))
		# Translators: Button that turns the chosen skill off, or on when it is off.
		self.onBtn = wx.Button(self, label=_("&Turn off"))
		# Translators: Button that deletes the chosen skill.
		self.deleteBtn = wx.Button(self, label=_("&Delete"))
		# Translators: Button that takes in a skill file someone shared.
		self.importBtn = wx.Button(self, label=_("&Import a skill file..."))
		# Translators: Button that opens the folder where the user's skills are kept.
		self.folderBtn = wx.Button(self, label=_("Open the skills &folder"))
		# Translators: Button that reads the skills again from the disk, after files were changed by hand.
		self.reloadBtn = wx.Button(self, label=_("&Read the skills again"))
		# Translators: Button that closes the window.
		closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		for button in (self.newBtn, self.changeBtn, self.onBtn, self.deleteBtn, self.importBtn, self.folderBtn,
				self.reloadBtn, closeBtn):
			buttons.Add(button, flag=wx.EXPAND)
		main.Add(buttons, flag=wx.ALL | wx.EXPAND, border=10)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()
		self.view.Bind(wx.EVT_CHOICE, lambda e: self._viewChanged())
		self.group.Bind(wx.EVT_LISTBOX, lambda e: self._fill())
		self.list.Bind(wx.EVT_LISTBOX, lambda e: self._showChosen())
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self._change())
		self.newBtn.Bind(wx.EVT_BUTTON, lambda e: self._new())
		self.changeBtn.Bind(wx.EVT_BUTTON, lambda e: self._change())
		self.onBtn.Bind(wx.EVT_BUTTON, lambda e: self._toggle())
		self.deleteBtn.Bind(wx.EVT_BUTTON, lambda e: self._delete())
		self.importBtn.Bind(wx.EVT_BUTTON, lambda e: self._import())
		self.folderBtn.Bind(wx.EVT_BUTTON, lambda e: self._folder())
		self.reloadBtn.Bind(wx.EVT_BUTTON, lambda e: self.refresh(reload=True))
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.Destroy())
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.refresh()
		self.list.SetFocus()

	# Showing

	def _line(self, item):
		"""A skill or an ability as its line in the list: its name, and what is to be said of it besides (yours, off,
		a tool it still needs, something wrong with it)."""
		if isinstance(item, skillchain.Chain):
			marks = (["yours"] if item.source == skillchain.YOURS else []) + ([] if item.on else ["off"])
			if item.on and self._chains.problems(item):
				marks.append("not used, something is wrong with it")
			return f"{item.name} ({', '.join(marks)})" if marks else item.name
		if not isinstance(item, skillsModule.Skill):
			marks = [] if item.looks else ["changes something"]
			if item.source == "yours":
				marks.insert(0, "yours")
			return f"{item.name} ({', '.join(marks)})" if marks else item.name
		marks = self._skills.marks(item)
		return f"{item.name} ({', '.join(marks)})" if marks else item.name

	def _by(self):
		index = self.view.GetSelection()
		return self._views[index if index != wx.NOT_FOUND else 0][0]

	def _viewChanged(self):
		self._showGroups()
		self._fill()

	def _showGroups(self, keep=None):
		"""Fill the list of groups for the chosen view. keep: the group to stay on, where it is still there."""
		by = self._by()
		groups = []
		if by == ALL:
			# Translators: The one entry of the groups list when every skill is shown.
			groups = [("", _("Every skill, in order of its name"), self._skills.all())]
		elif by == HERE:
			found = self._skills.groups(HERE, self._here)[""]
			# Translators: The one entry of the groups list when the skills for where the user is are shown.
			# {where} says where that is.
			groups = [("", _("Where you were when this window opened: {where}").format(where=hereSaid(self._here)), found)]
		elif by == CHAINS:
			every = self._chains.all()
			yours = [chain for chain in every if chain.source == skillchain.YOURS]
			ours = [chain for chain in every if chain.source != skillchain.YOURS]
			# Translators: A group in the skills window when chains are shown: the chains the user made. {count} of them.
			groups = [("yours", _("Your chains ({count})").format(count=len(yours)), yours),
				# Translators: A group in the skills window when chains are shown: VisionClaw's own chains. {count} of them.
				("ours", _("Chains that come with VisionClaw ({count})").format(count=len(ours)), ours)]
			groups = [group for group in groups if group[2]] or groups[1:]
		elif by == LEARNED:
			learnedSkills = list(self._skills.learned()) if hasattr(self._skills, "learned") else []
			learnedChains = list(self._chains.learned()) if self._chains is not None and hasattr(self._chains, "learned") else []
			# Translators: Groups in the skills window when what VisionClaw learned by itself is shown. {count} of them.
			groups = [("skills", _("Skills VisionClaw learned by itself ({count})").format(count=len(learnedSkills)), learnedSkills),
				("chains", _("Chains VisionClaw learned by itself ({count})").format(count=len(learnedChains)), learnedChains)]
		elif by == ABILITIES:
			byType = {}
			for ability in sorted(self._abilities.all(), key=lambda item: item.name.lower()):
				byType.setdefault(ability.scope.type or "other", []).append(ability)
			for kind in sorted(byType):
				said = scope.TYPE_SAID.get(kind)
				groups.append((kind, f"{kind}" + (f": {said}" if said else "") + f" ({len(byType[kind])})", byType[kind]))
		else:
			found = self._skills.groups(by)
			# Everywhere comes last: what is made for a place is what this view is for.
			for key in sorted(found, key=lambda key: (key == skillsModule.LAST_RESORT, key == "everywhere", key)):
				label = key
				if key == skillsModule.LAST_RESORT:
					# Translators: A group in the skills window: skills that are a last resort, such as those for native helpers.
					label = _("last resort: used only when you ask for it, or after every simpler way was tried")
				elif by == "type":
					said = scope.TYPE_SAID.get(key)
					label = f"{key}" + (f": {said}" if said else "")
				elif by == "app type":
					label = scope.APP_TYPE_SAID.get(key[4:] if key.startswith("not ") else key, key)
					if key.startswith("not "):
						# Translators: A group in the skills window: skills that are not used in a kind of program.
						label = _("not in {kinds}").format(kinds=label)
				elif by == "app" and key != "everywhere":
					label = scope.friendly(key)
				elif by == TOOLS:
					label = {
						# Translators: A group in the skills window: skills whose tools are all on this computer.
						skillsModule.READY: _("Ready: every tool is on this computer"),
						# Translators: A group in the skills window: skills that need a tool VisionClaw can download.
						skillsModule.NEEDS_SETUP: _("Needs setup: a tool is missing that VisionClaw can download after asking"),
						# Translators: A group in the skills window: skills that need a tool that cannot be downloaded.
						skillsModule.BLOCKED: _("Not usable: a tool is missing that VisionClaw cannot download"),
					}.get(key, key)
				if key == "everywhere":
					# Translators: A group in the skills window: skills that apply in every place.
					label = _("everywhere")
				groups.append((key, f"{label} ({len(found[key])})", found[key]))
			if not groups:
				# Translators: The one entry of the groups list when no skill needs a tool.
				groups = [("", _("No skill needs a tool that has to be downloaded"), [])]
		self._groups = groups
		self.group.Set([label for _key, label, _items in groups])
		index = next((i for i, (key, _label, _items) in enumerate(groups) if key == keep), 0)
		if groups:
			self.group.SetSelection(index)

	def _fill(self, select=None):
		"""Show the skills of the chosen group; select: the folder name of the one to choose."""
		index = self.group.GetSelection()
		items = self._groups[index][2] if self._groups and index != wx.NOT_FOUND else []
		self._shown = list(items)
		self.list.Set([self._line(item) for item in self._shown])
		at = next((i for i, item in enumerate(self._shown) if item.slug == select), 0)
		if self._shown:
			self.list.SetSelection(at)
		every = self._skills.all()
		yours = sum(1 for skill in every if skill.source == skillsModule.YOURS)
		off = sum(1 for skill in every if not skill.on)
		if self._by() == LEARNED:
			# Translators: Under the list when what VisionClaw learned by itself is shown. {shown} is how many.
			self.total.SetLabel(_(
				"{shown} shown. VisionClaw kept these from requests of yours that went well more than once; each is "
				"used only for the very same words. They are read here. To hear them, say: show learned skills. To "
				"take the newest away, say: undo that.").format(shown=len(self._shown)))
		elif self._by() == CHAINS:
			# Translators: The count under the list when chains of steps are shown. {shown} of {count}.
			self.total.SetLabel(_(
				"{shown} of {count} chains shown. A chain does several small steps in order; each step that changes "
				"something asks you first. To run one, close this window and say: run the chain, and its name.").format(
					shown=len(self._shown), count=len(self._chains.all())))
		elif self._by() == ABILITIES:
			# Translators: The count under the list when PowerShell abilities are shown. {shown} of {count}.
			self.total.SetLabel(_("{shown} of {count} abilities shown. They are read here; they are not changed in this window.").format(
				shown=len(self._shown), count=len(self._abilities.all())))
		elif self._by() == ALL:
			# Translators: The count of skills under the list. {count} skills, {yours} of the user's, {off} turned off.
			self.total.SetLabel(_("{count} skills, {yours} of them yours, {off} turned off.").format(
				count=len(every), yours=yours, off=off))
		else:
			# Translators: The count under the list when only some skills are shown. {shown} of {count} skills.
			self.total.SetLabel(_("{shown} of {count} skills shown; {yours} of all are yours, {off} turned off.").format(
				shown=len(self._shown), count=len(every), yours=yours, off=off))
		self._showChosen()

	def refresh(self, reload=False, select=None):
		"""Read the skills again and show them; select: the folder name of the skill to choose."""
		chosen = select or (self._chosen().slug if self._chosen() else None)
		if reload:
			self._skills.reload()
		index = self.group.GetSelection()
		keep = self._groups[index][0] if self._groups and index != wx.NOT_FOUND else None
		self._showGroups(keep)
		self._fill(chosen)
		if select and not any(item.slug == select for item in self._shown):
			# What was just made or changed is in no group of this view: show every skill, with it chosen.
			self.view.SetSelection(0)
			self._showGroups()
			self._fill(select)

	def _chosen(self):
		index = self.list.GetSelection() if self._shown else wx.NOT_FOUND
		return self._shown[index] if index != wx.NOT_FOUND and index < len(self._shown) else None

	def _showChosen(self):
		skill = self._chosen()
		if skill is not None and getattr(skill, "source", "") == skillsModule.LEARNED:
			# Something VisionClaw learned by itself: read here; kept, turned off and forgotten in words.
			if isinstance(skill, skillchain.Chain):
				text = skillchain.describe(skill, planner.label, False, self._chains.problems(skill))
			else:
				text = skillsModule.describe(skill, planner.label, self._skills)
			# Translators: Added under a learned skill or chain in the skills window.
			self.about.SetValue(text + "\n" + _(
				"VisionClaw learned this by itself. It is read here and not changed in this window: say show learned "
				"skills to hear them, keep that skill to make one your own, or forget the learned skill and its name."))
			for button in (self.changeBtn, self.onBtn, self.deleteBtn):
				button.Enable(False)
			return
		if isinstance(skill, skillchain.Chain):
			# A chain of steps: read here, and turned off or on; made and deleted in words or as a file.
			self.about.SetValue(skillchain.describe(skill, planner.label, False, self._chains.problems(skill)))
			self.changeBtn.Enable(False)
			self.deleteBtn.Enable(False)
			self.onBtn.Enable(True)
			self.onBtn.SetLabel(_("&Turn on") if not skill.on else _("&Turn off"))
			return
		if skill is not None and not isinstance(skill, skillsModule.Skill):
			# A PowerShell ability: read here, changed nowhere in this window.
			self.about.SetValue(abilityText(skill))
			for button in (self.changeBtn, self.onBtn, self.deleteBtn):
				button.Enable(False)
			return
		self.about.SetValue(skillsModule.describe(skill, planner.label, self._skills) if skill else "")
		self.changeBtn.Enable(skill is not None)
		self.onBtn.Enable(skill is not None)
		# Translators: Button that turns the chosen skill on, shown when it is off.
		self.onBtn.SetLabel(_("&Turn on") if skill is not None and not skill.on else _("&Turn off"))
		self.deleteBtn.Enable(skill is not None and skill.source == skillsModule.YOURS)
		if skill is not None and skill.replaces:
			# Translators: Button that deletes the user's copy of a built-in skill, so that VisionClaw's own is used.
			self.deleteBtn.SetLabel(_("&Delete your copy"))
		else:
			self.deleteBtn.SetLabel(_("&Delete"))

	# Doing

	def _new(self):
		self._edit(None)

	def _change(self):
		skill = self._chosen()
		if isinstance(skill, skillsModule.Skill):
			self._edit(skill)

	def _edit(self, skill):
		dialog = EditSkillDialog(self, skill)
		try:
			while dialog.ShowModal() == wx.ID_OK:
				made = dialog.skill()
				# A skill that comes with VisionClaw is changed by keeping the user's copy in its place.
				replace = skill.slug if skill is not None else ""
				try:
					saved = self._skills.save(made, replace=replace)
				except (skillsModule.SkillError, OSError) as e:
					# Translators: Title of the message when a skill cannot be saved.
					_tell(self, str(e), _("The skill was not saved"))
					continue
				self.refresh(select=saved.slug)
				# Translators: Reported when a skill was saved. {name} is its name.
				ui.message(_("Saved the skill {name}.").format(name=saved.name))
				break
		finally:
			dialog.Destroy()
		self.list.SetFocus()

	def _toggle(self):
		skill = self._chosen()
		if isinstance(skill, skillchain.Chain):
			wasOn = skill.on
			self._chains.setOn(skill.slug, not wasOn)
			self.refresh(select=skill.slug)
			# Translators: Reported when a chain of steps was turned off or on. {name} is its name.
			ui.message((_("{name} is off.") if wasOn else _("{name} is on.")).format(name=skill.name))
			return
		if not isinstance(skill, skillsModule.Skill):
			return
		wasOn = skill.on
		self._skills.setOn(skill.slug, not wasOn)
		self.refresh(select=skill.slug)
		if wasOn:
			# Translators: Reported when a skill was turned off. {name} is its name.
			ui.message(_("{name} is off.").format(name=skill.name))
		else:
			# Translators: Reported when a skill was turned on. {name} is its name.
			ui.message(_("{name} is on.").format(name=skill.name))

	def _delete(self):
		skill = self._chosen()
		if not isinstance(skill, skillsModule.Skill) or skill.source != skillsModule.YOURS:
			return
		if skill.replaces:
			# Translators: Asked before the user's copy of a built-in skill is deleted. {name} is its name.
			question = _("Delete your copy of {name}? VisionClaw's own skill of that name is used again.").format(name=skill.name)
		else:
			# Translators: Asked before one of the user's skills is deleted. {name} is its name.
			question = _("Delete your skill {name}? Its file is removed from this computer.").format(name=skill.name)
		# Translators: Title of the question asked before a skill is deleted.
		if _ask(self, question, _("Delete the skill")) != wx.YES:
			return
		try:
			said = self._skills.remove(skill.slug)
		except (skillsModule.SkillError, OSError) as e:
			# Translators: Title of the message when a skill cannot be deleted.
			_tell(self, str(e), _("The skill was not deleted"))
			return
		self.refresh(select=skill.slug)
		ui.message(said)

	def _import(self):
		# Translators: Title of the window for choosing a skill file to take in.
		with wx.FileDialog(self, _("Choose a skill file"),
				# Translators: The kinds of file shown when choosing a skill file.
				wildcard=_("Skill files (*.md)|*.md|All files (*.*)|*.*"),
				style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as chooser:
			if chooser.ShowModal() != wx.ID_OK:
				return
			path = chooser.GetPath()
		try:
			with open(path, encoding="utf-8") as f:
				text = f.read(200000)
			skill = skillsModule.parse(text)
		except (OSError, UnicodeDecodeError, skillsModule.SkillError) as e:
			# Translators: Title of the message when a skill file cannot be read.
			_tell(self, str(e), _("The skill file was not taken in"))
			return
		# What a shared file tells VisionClaw is shown before it is kept, in its own words.
		# Translators: Asked before a skill from a file is kept. {about} is everything about it.
		question = _("Take in this skill?\n\n{about}").format(about=skillsModule.describe(skill, planner.label, self._skills))
		# Translators: Title of the question asked before a skill from a file is kept.
		if _ask(self, question, _("Import a skill")) != wx.YES:
			return
		try:
			saved = self._skills.save(skill)
		except (skillsModule.SkillError, OSError) as e:
			_tell(self, str(e), _("The skill file was not taken in"))
			return
		self.refresh(select=saved.slug)
		# Translators: Reported when a skill from a file was kept. {name} is its name.
		ui.message(_("Took in the skill {name}.").format(name=saved.name))

	def _folder(self):
		folder = self._skills.folder
		try:
			self._skills.prepare()
			host.startfile(folder)
		except OSError as e:
			# Translators: Title of the message when the skills folder cannot be opened.
			_tell(self, f"{e}\n{folder}", _("The folder could not be opened"))


class EditSkillDialog(wx.Dialog):
	"""Makes a new skill, or changes one. Every part has its own field; the steps are chosen from a list."""

	def __init__(self, parent, skill=None):
		if skill is None:
			# Translators: Title of the window that makes a new skill.
			title = _("New skill")
		else:
			# Translators: Title of the window that changes a skill. {name} is its name.
			title = _("Change the skill {name}").format(name=skill.name)
		super().__init__(parent, title=title)
		self._recipes = list(planner.RECIPES)
		# The jobs a skill can be for: every recipe, and answering in the VisionClaw chat (skills.CHAT), which is no step.
		self._jobs = self._recipes + [skillsModule.CHAT]
		self._steps = list(skill.steps) if skill else []
		# What this window has no field for is kept as the skill had it.
		self._kept = skill
		self._types = list(scope.TYPES)
		main = wx.BoxSizer(wx.VERTICAL)
		helper = gui.guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: Label of the field for a skill's name.
		self.name = helper.addLabeledControl(_("&Name:"), wx.TextCtrl)
		# Translators: Label of the field that says in one line what a skill is for.
		self.description = helper.addLabeledControl(_("What it is &for, in one line:"), wx.TextCtrl)
		# Translators: Label of the field with the words that start a skill.
		self.when = helper.addLabeledControl(_("&Words in a request that start it, separated by commas:"), wx.TextCtrl)
		# Translators: Label of the list of the kinds of job a skill is for.
		self.uses = helper.addLabeledControl(
			_("&Jobs it is for (check none for every job):"), checklist.checkListClass(),
			choices=[planner.label(name) for name in self._recipes] + [
				# Translators: In the list of the jobs a skill is for: the skill is for answers in the VisionClaw chat.
				_("answer in the VisionClaw chat")])
		# Translators: Label of the field with what a skill tells VisionClaw.
		self.instructions = helper.addLabeledControl(
			_("What it tells &VisionClaw, in plain sentences:"), wx.TextCtrl, style=wx.TE_MULTILINE, size=(520, 140))
		# Translators: Label of the choice of a skill's kind of job.
		self.type = helper.addLabeledControl(_("&Kind of job:"), wx.Choice, choices=[
			# Translators: The choice for a skill that names no kind of job.
			_("not said")] + [f"{kind}: {scope.TYPE_SAID[kind]}" for kind in self._types])
		# Where the skill applies. Every field may stay empty: then the skill applies everywhere. A skill is still
		# started only by its words; these fields only leave it out where it does not belong.
		# Translators: Label of the field for the kinds of program a skill is for.
		self.appTypes = helper.addLabeledControl(
			_("Only in these kinds of &program, separated by commas (empty for every program):"), wx.TextCtrl)
		# Translators: Label of the field for the programs a skill is for.
		self.apps = helper.addLabeledControl(_("Only in these pro&grams, by the names NVDA reports, such as notepad:"), wx.TextCtrl)
		# Translators: Label of the field for the windows a skill is for.
		self.windows = helper.addLabeledControl(
			_("Only in these win&dows: dialog, main window, menu, a window class, or a title with a star:"), wx.TextCtrl)
		# Translators: Label of the field for the kinds of control a skill is for.
		self.controls = helper.addLabeledControl(_("Only for these kinds of &control, such as combo box, edit field:"), wx.TextCtrl)
		# Translators: Label of the field for the classes of control a skill is for.
		self.classes = helper.addLabeledControl(_("Only for controls of these c&lasses:"), wx.TextCtrl)
		# Translators: Label of the field for NVDA's roles a skill is for.
		self.roles = helper.addLabeledControl(_("Only for controls with these NVDA r&oles, such as COMBOBOX:"), wx.TextCtrl)
		# Translators: Label of the field for the command-line tools a skill needs.
		self.needs = helper.addLabeledControl(_("Command-line &tools it cannot do without, separated by commas:"), wx.TextCtrl)
		# Translators: Label of a check box: every change is asked about while the skill is used.
		self.confirm = helper.addItem(wx.CheckBox(self, label=_(
			"Always ask &before anything is changed while this skill is used, whatever my settings say")))
		# Translators: Label of the list of a skill's steps.
		self.stepList = helper.addLabeledControl(
			_("&Steps, run as they are when a request has its words exactly (may be empty):"), wx.ListBox, size=(520, 100))
		stepButtons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Button that adds a step to a skill.
		self.addStepBtn = wx.Button(self, label=_("&Add a step..."))
		# Translators: Button that removes the chosen step of a skill.
		self.removeStepBtn = wx.Button(self, label=_("&Remove the step"))
		# Translators: Button that moves the chosen step one place earlier.
		self.upBtn = wx.Button(self, label=_("Move &up"))
		# Translators: Button that moves the chosen step one place later.
		self.downBtn = wx.Button(self, label=_("Move do&wn"))
		for button in (self.addStepBtn, self.removeStepBtn, self.upBtn, self.downBtn):
			stepButtons.Add(button, flag=wx.RIGHT, border=8)
		helper.addItem(stepButtons)
		helper.addDialogDismissButtons(self.CreateButtonSizer(wx.OK | wx.CANCEL))
		main.Add(helper.sizer, flag=wx.ALL | wx.EXPAND, border=10)
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		if skill is not None:
			self.name.SetValue(skill.name)
			self.description.SetValue(skill.description)
			self.when.SetValue(", ".join(skill.when))
			self.instructions.SetValue(skill.instructions)
			for name in skill.uses:
				if name in self._jobs:
					self.uses.Check(self._jobs.index(name))
			lines = skill.scope.lines
			for field, line in ((self.appTypes, "app type"), (self.apps, "app"), (self.windows, "window"),
					(self.controls, "control"), (self.classes, "class"), (self.roles, "role")):
				values = lines.get(line) or ()
				field.SetValue(", ".join(value.upper() if line == "role" else value for value in values))
			self.needs.SetValue(", ".join(skill.needs))
			self.confirm.SetValue(skill.confirm == "always")
		kind = skill.scope.type if skill is not None else ""
		self.type.SetSelection(self._types.index(kind) + 1 if kind in self._types else 0)
		self._showSteps()
		self.addStepBtn.Bind(wx.EVT_BUTTON, lambda e: self._addStep())
		self.removeStepBtn.Bind(wx.EVT_BUTTON, lambda e: self._removeStep())
		self.upBtn.Bind(wx.EVT_BUTTON, lambda e: self._move(-1))
		self.downBtn.Bind(wx.EVT_BUTTON, lambda e: self._move(1))
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self.name.SetFocus()

	def _showSteps(self, select=None):
		self.stepList.Set([
			f"{number}. {planner.label(recipe)}" + (f": {words}" if words else "")
			for number, (recipe, words) in enumerate(self._steps, 1)])
		if self._steps:
			self.stepList.SetSelection(min(select if select is not None else 0, len(self._steps) - 1))
		for button in (self.removeStepBtn, self.upBtn, self.downBtn):
			button.Enable(bool(self._steps))
		self.addStepBtn.Enable(len(self._steps) < skillsModule.MAX_STEPS)

	def _addStep(self):
		# Translators: Asked when a step is added to a skill: what the step does.
		with wx.SingleChoiceDialog(self, _("What should this step do?"), _("Add a step"),
				[planner.label(name) for name in self._recipes]) as chooser:
			if host.LINUX:
				from .onlinux import labels
				labels.watch(chooser, _("What should this step do?"))
			if chooser.ShowModal() != wx.ID_OK:
				return
			recipe = self._recipes[chooser.GetSelection()]
		# Translators: Asked when a step is added to a skill: the words the step is given.
		with wx.TextEntryDialog(self, _(
				"The words this step is given, as you would ask for it alone. Leave it empty to give it your "
				"whole request."), _("Add a step")) as entry:
			if entry.ShowModal() != wx.ID_OK:
				return
			words = " ".join(entry.GetValue().split())
		self._steps.append((recipe, words))
		self._showSteps(select=len(self._steps) - 1)
		self.stepList.SetFocus()

	def _removeStep(self):
		index = self.stepList.GetSelection()
		if index != wx.NOT_FOUND:
			del self._steps[index]
			self._showSteps(select=index)

	def _move(self, by):
		index = self.stepList.GetSelection()
		other = index + by
		if index == wx.NOT_FOUND or not 0 <= other < len(self._steps):
			return
		self._steps[index], self._steps[other] = self._steps[other], self._steps[index]
		self._showSteps(select=other)

	def skill(self):
		kept = self._kept
		chosen = self.type.GetSelection()
		head = {
			"type": self._types[chosen - 1] if chosen and chosen != wx.NOT_FOUND else "",
			"app type": self.appTypes.GetValue(), "app": self.apps.GetValue(), "window": self.windows.GetValue(),
			"control": self.controls.GetValue(), "class": self.classes.GetValue(), "role": self.roles.GetValue()}
		problem = ""
		try:
			where = scope.checked(head)
		except scope.ScopeError as e:
			where, problem = scope.Scope(head["type"]), str(e)
		confirm = "always" if self.confirm.GetValue() else ("" if kept is None or kept.confirm == "always" else kept.confirm)
		made = skillsModule.Skill(
			self.name.GetValue(), self.description.GetValue(), self.when.GetValue(),
			[self._jobs[i] for i in self.uses.GetCheckedItems()], self._steps, self.instructions.GetValue(),
			instead=kept.instead if kept is not None else (), log=kept.log if kept is not None else (),
			lands=kept.lands if kept is not None else "", scope=where, needs=self.needs.GetValue(),
			risk=kept.risk if kept is not None else "", confirm=confirm,
			lastResort=kept.lastResort if kept is not None else False, rung=kept.rung if kept is not None else 0)
		made.scopeError = problem
		return made

	def _onOk(self, event):
		problems = skillsModule.check(self.skill(), planner.RECIPES)
		if problems:
			# Translators: Title of the message that says what is missing or wrong in a skill.
			_tell(self, "\n".join(problems), _("The skill is not complete"))
			return
		event.Skip()
