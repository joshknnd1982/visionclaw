# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The skills window (skillsui.py) with the real wxPython and stand-ins for NVDA's gui and ui: the list shows
every skill, the chosen one is shown whole, turning off and on, making a skill with a step, changing a built-in
skill keeps the user's copy, deleting asks first and only the user's own, a skill file is shown before it is
taken in; the skills shown by where they apply (kind of job, kind of program, program, window, control, class,
NVDA's role), for where the user was when the window opened, and by the tools they need; the PowerShell abilities
read in the same window; and the fields for where a skill applies in the window that makes or changes one. Every
control is a standard one with a label. Skipped when wxPython is not installed. Nothing is shown on the screen.

  python tests/test_skills_window.py
"""
import os
import sys
import tempfile
import types

import harness  # noqa: F401

try:
	import wx
except ImportError:
	print("wxPython is not installed; skipped.\nOK")
	sys.exit(0)

said, answers = [], []


class BoxSizerHelper:
	"""Stands in for NVDA's gui.guiHelper.BoxSizerHelper: a label, then the control, one under the other."""

	def __init__(self, parent, orientation=wx.VERTICAL):
		self.parent = parent
		self.sizer = wx.BoxSizer(orientation)

	def addLabeledControl(self, label, cls, **kwargs):
		self.sizer.Add(wx.StaticText(self.parent, label=label))
		control = cls(self.parent, **kwargs)
		self.sizer.Add(control)
		return control

	def addItem(self, item):
		self.sizer.Add(item)
		return item

	def addDialogDismissButtons(self, buttons):
		self.sizer.Add(buttons)


gui = types.ModuleType("gui")
gui.mainFrame = types.SimpleNamespace(prePopup=lambda: None, postPopup=lambda: None)
gui.messageBox = lambda question, *args, **kwargs: said.append(question) or answers.pop(0)
gui.guiHelper = types.SimpleNamespace(BoxSizerHelper=BoxSizerHelper)
sys.modules["gui"] = gui
sys.modules["ui"] = types.SimpleNamespace(message=lambda text: said.append(text))
import builtins  # noqa: E402
builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import skillsui  # noqa: E402
from visionClaw.claw import planner, psabilities, scope, skills  # noqa: E402

app = wx.App(False)
folder = os.path.join(tempfile.mkdtemp(), "skills")
lib = skills.Skills(folder, recipes=set(planner.RECIPES))
dialog = skillsui.SkillsDialog(None, lib)


def choose(slug):
	dialog.list.SetSelection(next(i for i, skill in enumerate(dialog._shown) if skill.slug == slug))
	dialog._showChosen()


# Every skill is listed, in order of its name, and the chosen one is shown whole.
items = [dialog.list.GetString(at) for at in range(dialog.list.GetCount())]
assert len(items) == len(lib.all()) >= 30 and items == sorted(items, key=str.lower), items
assert dialog.total.GetLabel().startswith(f"{len(items)} skills, 0 of them yours, 0 turned off"), dialog.total.GetLabel()
choose("chart")
about = dialog.about.GetValue()
assert about.startswith("Understand a chart, graph or diagram:") and "Comes with VisionClaw. On." in about, about
assert "Used when your request says: chart;" in about and "What it tells VisionClaw:" in about
# A built-in skill cannot be deleted.
assert not dialog.deleteBtn.IsEnabled()

# Turned off, then on: the list and the button say so.
dialog._toggle()
assert said[-1] == "Understand a chart, graph or diagram is off." and not lib.get("chart").on
assert "Understand a chart, graph or diagram (off)" in dialog.list.GetString(dialog.list.GetSelection())
assert dialog.onBtn.GetLabel() == "&Turn on"
dialog._toggle()
assert lib.get("chart").on and dialog.onBtn.GetLabel() == "&Turn off"

# The window that makes a skill: every part has a field; the steps come from a list of jobs.
edit = skillsui.EditSkillDialog(dialog)
edit.name.SetValue("Morning")
edit.when.SetValue("good morning")
edit.instructions.SetValue("Say each thing in a few words.")
edit._steps.append(("do_command", "what time is it"))
edit._steps.append(("where_am_i", ""))
edit._showSteps()
assert edit.stepList.GetString(0) == "1. run an NVDA command now: what time is it", edit.stepList.GetString(0)
edit.stepList.SetSelection(1)
edit._move(-1)
assert edit._steps[0] == ("where_am_i", "")
edit.uses.Check(edit._recipes.index("do_command"))
made = edit.skill()
assert made.when == ("good morning",) and made.uses == ("do_command",) and len(made.steps) == 2
assert not skills.check(made, planner.RECIPES)
# Without starting words it is not complete, and the window says why.
edit.when.SetValue("")
answers.append(wx.OK)
edit._onOk(types.SimpleNamespace(Skip=lambda: said.append("closed")))
assert said[-1] == "It has no words that start it." and "closed" not in said
edit.Destroy()
saved = lib.save(made)
dialog.refresh(select=saved.slug)
assert dialog._chosen().slug == "morning" and "Morning (yours)" in dialog.list.GetString(dialog.list.GetSelection())
assert dialog.deleteBtn.IsEnabled() and dialog.deleteBtn.GetLabel() == "&Delete"

# A built-in skill changed is kept as the user's copy; deleting the copy brings VisionClaw's own back.
copy = lib.save(skills.Skill("Understand a chart, graph or diagram", "", "chart", ("describe",), (), "Highest first."),
	replace="chart")
dialog.refresh(select="chart")
assert dialog.deleteBtn.IsEnabled() and dialog.deleteBtn.GetLabel() == "&Delete your copy"
assert "in place of VisionClaw's own" in dialog.about.GetValue()
answers.append(wx.YES)
dialog._delete()
assert said[-2].startswith("Delete your copy of Understand a chart") and "used again" in said[-1]
assert lib.get("chart").source == skills.OURS

# Deleting asks first; a no keeps the skill.
choose("morning")
answers.append(wx.NO)
dialog._delete()
assert said[-1].startswith("Delete your skill Morning?") and lib.get("morning") is not None
answers.append(wx.YES)
dialog._delete()
assert lib.get("morning") is None and said[-1] == "Your skill Morning was deleted."

# The folder the button opens is made, with a note on writing skills in it.
assert os.path.isfile(os.path.join(lib.prepare(), skills.README))

# --- The skills by where they apply (docs/skillschain.md, Part 05) ---
# Without abilities and without a place the window has every view but the abilities.
labels = [dialog.view.GetString(at) for at in range(dialog.view.GetCount())]
assert labels == ["All skills", "For where I am now", "By kind of job", "By kind of program", "By program", "By window",
	"By kind of control", "By class", "By NVDA's role", "Skills that need a tool", "Learned by VisionClaw itself"], labels
assert dialog.group.GetCount() == 1 and dialog.group.GetString(0) == "Every skill, in order of its name"
dialog.Destroy()


class Tools:
	"""Stands in for claw/toolpacks.Tools: no tool is on this computer."""

	def resolve(self, name):
		return None


lib.tools = Tools()
lib.importText("---\nname: Only grep\nwhen: grep search\nuses: read_text\nneeds tools: grep\napp: notepad\nwindow: dialog\n---\nSay the count first.\n")
abilities = psabilities.Abilities([(psabilities.BUILT_IN, psabilities.OURS)])
asked = []
here = scope.where("notepad", {}, windowKind="dialog", controlRole="EDITABLETEXT")
# The chains of steps (docs/skillschain.md, Phase 7) are read in this window too, and turned off or on.
from visionClaw.claw import skillchain
chains = skillchain.Chains(tempfile.mkdtemp(), recipes=set(planner.RECIPES))
dialog = skillsui.SkillsDialog(None, lib, where=lambda: asked.append(1) or here, abilities=abilities, chains=chains)
assert asked == [1], "where the user is, is asked once, while the window is made"
labels = [dialog.view.GetString(at) for at in range(dialog.view.GetCount())]
assert labels[-3:] == ["PowerShell abilities, by kind of job", "Chains of steps", "Learned by VisionClaw itself"] and len(labels) == 13, labels
# Without chains handed over, the window has no such view.
assert "Chains of steps" not in [skillsui.SkillsDialog(None, lib).view.GetString(at) for at in range(10)]


def show(label, group=None):
	"""Choose a view by its label, and a group in it by the start of its label; returns the groups' labels."""
	dialog.view.SetSelection(labels.index(label))
	dialog._viewChanged()
	groups = [dialog.group.GetString(at) for at in range(dialog.group.GetCount())]
	if group is not None:
		dialog.group.SetSelection(next(at for at, text in enumerate(groups) if text.startswith(group)))
		dialog._fill()
	return groups


def listed():
	return [dialog.list.GetString(at) for at in range(dialog.list.GetCount())]


# For where the user was: said in plain words, the most specific skill first, what is for another place left out.
groups = show("For where I am now")
assert groups == ["Where you were when this window opened: Notepad, one of the text editors, window: dialog, focus on: edit field"], groups
names = listed()
assert names[0] == "Only grep (yours, needs setup: grep)", names[:3]
assert "Read a table or spreadsheet" in names and "Check how a document looks" in names, "what applies everywhere, and what is for text editors"
assert "Fill in a form on a web page" not in names and "Get through an installer or setup wizard" not in names, "what is for another kind of program"
assert dialog.total.GetLabel().startswith(f"{len(names)} of {len(lib.all())} skills shown;"), dialog.total.GetLabel()
about = dialog.about.GetValue()
assert "Where it applies: In the program Notepad. In dialogs." in about and "It needs the tool grep. Not on this computer: grep." in about, about
assert "VisionClaw can download it after asking you; until then the skill is not ready." in about, about

# By kind of job: each kind says what it is, and the skills are under it.
groups = show("By kind of job", "write-code")
assert any(text.startswith("accessibility: making something usable with NVDA (") for text in groups), groups
assert len(listed()) == 8 and all("add-on" in name.lower() for name in listed()), listed()
# By kind of program: the groups are said as a person says them; everywhere comes last.
groups = show("By kind of program", "web browsers")
# The skills that are a last resort have a group of their own after it, at the end of every list.
assert groups[-2].startswith("everywhere (") and groups[-1].startswith("last resort: used only when you ask for it") and any(
	text.startswith("installers (1)") for text in groups), groups
assert any(text.startswith("not in Windows' own desktop, taskbar and Start menu (1)") for text in groups), groups
assert "Fill in a form on a web page" in listed() and "Shop online safely" in listed() and "Read a table or spreadsheet" not in listed(), listed()
groups = show("By program", "Notepad")
assert listed() == ["Only grep (yours, needs setup: grep)"] and groups[-2].startswith("everywhere (") and groups[-1].startswith("last resort"), (groups, listed())
groups = show("By window", "dialog")
assert listed() == ["Only grep (yours, needs setup: grep)"], listed()
for label in ("By kind of control", "By class", "By NVDA's role"):
	groups = show(label)
	# No built-in skill is narrowed by these: everything is under everywhere, but for the group of the last resort.
	assert len(groups) == 2 and groups[0] == f"everywhere ({len(lib.all()) - 5})" and groups[1].startswith("last resort") and groups[1].endswith("(5)"), (label, groups)
	assert len(listed()) == len(lib.all()) - 5, (label, len(listed()))
# By what they still need.
groups = show("Skills that need a tool")
assert groups == ["Needs setup: a tool is missing that VisionClaw can download after asking (1)"] and listed() == ["Only grep (yours, needs setup: grep)"], groups
# The skill's own buttons work in every view, and the view stays.
assert dialog.changeBtn.IsEnabled() and dialog.onBtn.IsEnabled() and dialog.deleteBtn.IsEnabled()
dialog._toggle()
assert said[-1] == "Only grep is off." and listed() == ["Only grep (yours, off, needs setup: grep)"] and dialog._by() == "tools", listed()
dialog._toggle()

# The PowerShell abilities are read in the same window, by kind of job; they are not changed here.
groups = show("PowerShell abilities, by kind of job")
assert sum(int(text.rsplit("(", 1)[1].rstrip(")")) for text in groups) == len(abilities.all()), groups
assert dialog.total.GetLabel().endswith("They are read here; they are not changed in this window."), dialog.total.GetLabel()
about = dialog.about.GetValue()
assert "Comes with VisionClaw." in about and "Kind of job: " in about and "Where it applies: " in about, about
assert ("It only looks and changes nothing." in about) != ("It changes something:" in about), about
assert not dialog.changeBtn.IsEnabled() and not dialog.onBtn.IsEnabled() and not dialog.deleteBtn.IsEnabled(), "an ability is not changed here"
dialog._toggle()
dialog._delete()
dialog._change()
# Back to every skill: all of them again, in order of their names.
show("All skills")
assert len(listed()) == len(lib.all()) and dialog.total.GetLabel().startswith(f"{len(lib.all())} skills, "), dialog.total.GetLabel()
# Every control a person meets has a label of its own, so that nothing needs sight: the three lists and the box.
texts = [child.GetLabel() for child in dialog.GetChildren() if isinstance(child, wx.StaticText)]
assert texts[:4] == ["Sho&w:", "&Group:", "&Skills:", "&About this skill:"], texts

# The window that changes a skill shows where it applies, and keeps what it has no field for.
form = lib.get("web-form")
edit = skillsui.EditSkillDialog(dialog, form)
assert edit.type.GetStringSelection() == "text: writing and text" and edit.appTypes.GetValue() == "browser", edit.type.GetStringSelection()
assert edit.apps.GetValue() == edit.windows.GetValue() == edit.controls.GetValue() == edit.classes.GetValue() == edit.roles.GetValue() == ""
made = edit.skill()
assert (made.scope, made.log, made.lands, set(made.uses), made.when) == (form.scope, form.log, form.lands, set(form.uses), form.when), "nothing is lost by opening and saving"
edit.apps.SetValue("Chrome, msedge")
edit.controls.SetValue("text fields, drop-downs")
edit.roles.SetValue("editabletext")
edit.needs.SetValue("grep")
edit.confirm.SetValue(True)
made = edit.skill()
assert made.scope.lines == {"app type": ["browser"], "app": ["chrome", "msedge"], "control": ["edit field", "combo box"],
	"role": ["editabletext"]} and made.needs == ("grep",) and made.confirm == "always", made.scope
assert not skills.check(made, planner.RECIPES)
# A kind of control VisionClaw does not know is said in a plain sentence, and the window stays open.
edit.controls.SetValue("wobble")
answers.append(wx.OK)
edit._onOk(types.SimpleNamespace(Skip=lambda: said.append("closed")))
assert "The kind of control wobble is not one VisionClaw knows" in said[-1] and "closed" not in said, said[-1]
edit.Destroy()
# A new skill starts with no kind of job said and every field of where it applies empty: it applies everywhere.
edit = skillsui.EditSkillDialog(dialog)
assert edit.type.GetSelection() == 0 and edit.appTypes.GetValue() == "" and not edit.confirm.GetValue()
edit.name.SetValue("Evening")
edit.when.SetValue("good evening")
edit.instructions.SetValue("Say each thing in a few words.")
assert edit.skill().scope.everywhere and not skills.check(edit.skill(), planner.RECIPES)
edit.Destroy()

# Chains of steps: the chains that come with VisionClaw, each said step by step; turned off and on here, and made
# and deleted in words.
groups = show("Chains of steps")
assert groups == ["Chains that come with VisionClaw (13)"], groups
assert "Find and read" in listed() and "Change a setting safely" in listed() and len(listed()) == 13, listed()
assert dialog.total.GetLabel().startswith("13 of 13 chains shown. A chain does several small steps in order"), dialog.total.GetLabel()
dialog.list.SetSelection(listed().index("Change a setting safely"))
dialog._showChosen()
about = dialog.about.GetValue()
assert about.startswith("Change a setting safely: Reads an NVDA setting as it is") and "It has 3 steps:" in about, about
assert "Every step that changes something asks you first" in about and "Or say: run the chain Change a setting safely." in about, about
assert not dialog.changeBtn.IsEnabled() and not dialog.deleteBtn.IsEnabled() and dialog.onBtn.IsEnabled()
assert dialog.onBtn.GetLabel() == "&Turn off", dialog.onBtn.GetLabel()
dialog._toggle()
assert not chains.get("change-a-setting-safely").on and "Change a setting safely (off)" in listed(), listed()
dialog.list.SetSelection(listed().index("Change a setting safely (off)"))
dialog._showChosen()
assert dialog.onBtn.GetLabel() == "&Turn on" and "Comes with VisionClaw. Off." in dialog.about.GetValue()
dialog._toggle()
assert chains.get("change-a-setting-safely").on and "Change a setting safely" in listed()
# Changing and deleting do nothing to a chain here.
dialog._change()
dialog._delete()
assert len(chains.all()) == 13
dialog.Destroy()
print("OK")


# What VisionClaw learned by itself is a view of its own (Phase 8): its groups say how many skills and chains there
# are, and nothing of it is changed in this window.
dialog = skillsui.SkillsDialog(None, lib, abilities=abilities, chains=chains)
if dialog is not None:
	names = [dialog.view.GetString(i) for i in range(dialog.view.GetCount())]
	dialog.view.SetSelection(names.index("Learned by VisionClaw itself"))
	dialog._viewChanged()
	learnedGroups = [dialog.group.GetString(i) for i in range(dialog.group.GetCount())]
	assert learnedGroups[0].startswith("Skills VisionClaw learned by itself (") and learnedGroups[1].startswith("Chains VisionClaw learned by itself ("), learnedGroups
	assert "used only for the very same words" in dialog.total.GetLabel(), dialog.total.GetLabel()
	dialog.Destroy()
# The runner looks for a last line that is OK.
print("The view of what VisionClaw learned by itself: OK")
