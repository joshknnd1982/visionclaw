# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Where a skill applies (claw/scope.py, claw/skills.py; docs/skillschain.md, Part 05), with plain Python: every
line of the ladder parsed and refused in plain words where a table does not know it; fitting and how specific a
fit is, for made-up places; a contradiction against a fact that is not known; "not"; stars; the table of
programs and the user's additions; NVDA's roles and the kinds of control; where the user is, and a request that
goes somewhere else first; a scope said in the user's own words; every built-in skill with its type, and the
ones that are narrowed pinned; without a place nothing changes for any known or evaluation request; a narrower
skill before a broader one only where it fits; what a skill needs, with stand-in tools; the file of skills by
where they apply; whole requests with a scripted model; and the two scope evaluation sets, which must not get
worse. Nothing is installed, downloaded or looked for on the real computer.

  python tests/test_scope.py
"""
import glob
import json
import os
import shutil
import tempfile

import harness  # noqa: F401
import eval_scope
from visionClaw.claw import orchestrator, placing, planner, scope, skills, tools
from visionClaw.claw import task as taskModule

HERE = os.path.dirname(os.path.abspath(__file__))
RECIPES = set(planner.RECIPES)
done = []


def check(ok, what):
	assert ok, what
	done.append(what)


def refused(head, word):
	try:
		scope.checked(head)
	except scope.ScopeError as e:
		return word in str(e) and str(e).endswith(".")
	return False


# 1. The lines of the ladder: parsed, written the same way, and refused in plain words.
full = scope.checked({
	"type": "text", "app type": "Browser, text editor", "app": "Chrome, Notepad.exe", "window": "dialog, #32770, \"* - notepad\"",
	"control": "edit field, drop-downs", "class": "Edit, RichEdit*", "role": "editabletext, COMBOBOX"})
check(full.type == "text" and full.lines == {
	"app type": ["browser", "text editor"], "app": ["chrome", "notepad"], "window": ["dialog", "#32770", "* - notepad"],
	"control": ["edit field", "combo box"], "class": ["edit", "richedit*"], "role": ["editabletext", "combobox"]}, full)
check(full.head() == [
	"type: text", "app type: browser, text editor", "app: chrome, notepad", "window: dialog, #32770, * - notepad",
	"control: edit field, combo box", "role: EDITABLETEXT, COMBOBOX", "class: edit, richedit*"], full.head())
again = scope.checked(dict(line.split(": ", 1) for line in full.head()))
check(again == full, "a scope written and read back is the same scope")
check(scope.checked({"apps": "notepad", "roles": "LINK", "controls": "links", "windows": "menu", "classes": "Edit",
	"app types": "game"}).lines == {"app": ["notepad"], "role": ["link"], "control": ["link"], "window": ["menu"],
	"class": ["edit"], "app type": ["game"]}, "the lines may be written as several")
check(scope.checked({"app type": "any", "app": "everywhere", "window": "*"}).everywhere, "any, everywhere and a star narrow nothing")
check(scope.checked({}).everywhere and scope.checked({}).text() == "", "no lines: everywhere")
check(refused({"type": "magic"}, "The type magic is not one of"), "an unknown type is refused in plain words")
check(refused({"app type": "spreadsheet"}, "The type of program spreadsheet is not one of"), "an unknown kind of program")
check(refused({"role": "COMBOBOXX"}, "NVDA has no role called COMBOBOXX"), "a role NVDA does not have")
check(refused({"control": "wheel of fortune"}, "The kind of control wheel of fortune is not one VisionClaw knows"), "an unknown kind of control")
check(scope.checked({"app": "anything.exe", "class": "WhateverClass_7"}).lines == {"app": ["anything"], "class": ["whateverclass_7"]},
	"a program and a class are whatever the computer has")
check(scope.parse({"role": "anything at all"}).lines == {"role": ["anything at all"]}, "without the tables nothing is checked, as for abilities before")
said = full.text()
check(said == (
	"Used in web browsers and text editors. In the programs Google Chrome and Notepad. In dialogs. In windows whose "
	"class or title is #32770 or * - notepad. For edit fields and combo boxes. For controls NVDA calls EDITABLETEXT or "
	"COMBOBOX. For controls of the class edit or richedit*."), said)
check(scope.checked({"app type": "not windows shell, not file manager"}).text() ==
	"Not used in Windows' own desktop, taskbar and Start menu or file managers.", scope.checked({"app type": "not windows shell, not file manager"}).text())

# 2. Fitting, and how specific a fit is.
fits = scope.fits
narrow = scope.checked({"app type": "browser", "role": "EDITABLETEXT", "window": "#32770"})
check(fits(narrow, {}) == (True, 0) and fits(narrow, None) == (True, 0), "where nothing is known, everything fits and nothing is specific")
check(fits(scope.Scope("read"), {"appType": "game"}) == (True, 0), "a skill without lines always fits, with 0")
check(fits(narrow, {"appType": "browser"}) == (True, 1), "one line that fits")
check(fits(narrow, {"appType": "browser", "controlRole": "EDITABLETEXT", "windowClass": "#32770"}) == (True, 7), "the narrower, the more it says")
check(fits(narrow, {"appType": "game"}) == (False, 0), "a line that contradicts a known fact")
check(fits(narrow, {"controlRole": "BUTTON"}) == (False, 0), "one contradiction is enough")
check(fits(narrow, {"app": "notepad", "controlKind": "button"}) == (True, 0), "facts no line is about say nothing")
both = {"appType": "chat or messaging", "appTypes": ("chat or messaging", "browser")}
check(fits(scope.checked({"app type": "browser"}), both) == (True, 1), "a chat program built on a browser is a browser too")
check(fits(scope.checked({"app type": "not browser"}), both) == (False, 0), "and is left out by not browser")
check(fits(scope.checked({"app type": "not game"}), {"appType": "browser"}) == (True, 0), "a not that does not hit fits, and says nothing about the place")
check(fits(scope.checked({"app type": "not game"}), {}) == (True, 0), "a not against an unknown fact fits")
check(fits(scope.checked({"app": "chrome, msedge"}), {"app": "msedge"}) == (True, 2), "any one value of a line may fit")
check(fits(scope.checked({"window": "* - notepad"}), {"windowShape": "* - notepad"}) == (True, 3), "a title with a star")
check(fits(scope.checked({"window": "Chrome_WidgetWin_*"}), {"windowClass": "Chrome_WidgetWin_1"}) == (True, 3), "a class with a star, whatever the case")
check(fits(scope.checked({"window": "dialog"}), {"windowKind": "dialog", "windowClass": "#32770"}) == (True, 3), "a window line is held against the kind, the class and the title")
check(fits(scope.checked({"window": "dialog"}), {"windowKind": "main window"}) == (False, 0), "another kind of window")
check(fits(scope.checked({"class": "RichEdit*"}), {"controlClass": ("Edit", "RichEditD2DPT")}) == (True, 4), "a control may have two classes")
check(fits(scope.checked({"control": "combo box"}), {"controlKind": "combo box"}) == (True, 3)
	and fits(scope.checked({"control": "combo box"}), {"controlKind": "button"}) == (False, 0), "the kind of control")
check(fits(scope.checked({"app": "notepad", "window": "dialog"}), {"app": "notepad", "windowKind": "dialog"}) == (True, 5), "the weights add up")
check([weight for _name, _fact, weight in scope.LINES] == [1, 2, 3, 3, 3, 4], "the weights: the narrower, the more")

# 3. The table of programs, NVDA's roles, the kinds of control.
with open(scope.BUILT_IN_TABLE, encoding="utf-8") as f:
	tableText = f.read()
rows = [line for line in tableText.split("\n") if line.startswith("|") and not line.startswith(("| Program", "|---"))]
check(len(rows) == len(scope.APPS) >= 40, "every row of the table has a kind VisionClaw knows")
check(set(scope.APPS.values()) <= set(scope.APP_TYPES) and set(scope.APP_TYPE_SAID) == set(scope.APP_TYPES), "kinds")
check(scope.APPS["chrome"] == "browser" and scope.APPS["reaper"] == "music software" and scope.APPS["msiexec"] == "installer", "some rows")
check("nvda" not in scope.APPS, "NVDA's own windows say nothing about where the user works")
check(all(name == name.lower() and not name.endswith(".exe") for name in scope.APPS), "names as NVDA reports them")
check(scope.readTable("| My Game | game | mine |\n- synth.exe: music software\nbad: nonsense\n# a: game") ==
	{"my game": "game", "synth": "music software"}, "a table row and a plain line are both read")
folder = tempfile.mkdtemp(prefix="vcscope-test-")
table = scope.AppTable(os.path.join(folder, scope.TABLE))
check(table.get("chrome") == "browser" and table.get("somegame") == "", "the built-in table, before the user added anything")
check(table.add("SomeGame.exe", "game", "learned") and table.get("somegame") == "game", "a row of the user's own")
check(not table.add("somegame", "browser") and table.get("somegame") == "game", "a row that is there is left")
check(not table.add("x", "no such kind") and not table.add("nvda", "game"), "an unknown kind and NVDA are not added")
with open(table.userPath, encoding="utf-8") as f:
	check("| somegame | game | learned |" in f.read(), "the user's file is a table they can open")
with open(table.userPath, "a", encoding="utf-8") as f:
	f.write("| chrome | game | mine |\n")
os.utime(table.userPath, (1, 1))
check(table.get("chrome") == "game" and scope.where("chrome", {}, table)["appType"] == "game", "the user's row wins over VisionClaw's")
with open(os.path.join(HERE, "nvda_objects.json"), encoding="utf-8") as f:
	nvdaRoles = set(json.load(f)["roles"])
check(scope.roles() == nvdaRoles, "the roles a line may name are every role of the NVDA that was read")
check(set(scope.controlKinds()) == set(placing.KIND_SAID.values()) | {"tab"}, "the kinds of control are placing's, and a tab")
check(scope.kindOf("drop-downs") == "combo box" and scope.kindOf("tree") == "tree view" and scope.kindOf("tabs") == "tab"
	and scope.kindOf("wheel") == "", "words that mean a kind")
check(scope.kindOfRole("COMBOBOX") == "combo box" and scope.kindOfRole("TABLECELL") == "table" and scope.kindOfRole("TAB") == "tab"
	and scope.kindOfRole("PANE") == "", "NVDA's role as the kind a person names")
check(all(role in nvdaRoles for role in scope._kindTables()[1]), "every role with a kind is a role NVDA has")

# 4. Where the user is.
here = scope.where("Chrome", {"web": True}, controlRole="COMBOBOX", windowClass="Chrome_WidgetWin_1", windowKind="main window")
check(here == {"app": "chrome", "appType": "browser", "appTypes": ("browser",), "web": True, "controlRole": "COMBOBOX",
	"controlKind": "combo box", "windowClass": "Chrome_WidgetWin_1", "windowKind": "main window"}, here)
check(scope.where("unknownthing", {}) == {"app": "unknownthing"}, "a program in no table has no kind")
check(scope.where("unknownthing", {"web": False}) == {"app": "unknownthing", "web": False}, "no web page makes no kind known")
check(scope.where("discord", {"web": True})["appTypes"] == ("browser",), "a web page in an unknown program")
check(scope.where("explorer", {"shell": True})["appTypes"] == ("windows shell", "file manager"), "a folder window is both")
check(scope.where("somegame", {"direct": True})["appTypes"] == ("game",), "a game that reads the mouse directly")
check("appType" not in scope.where("nvda", {"web": True}) and scope.where("nvda", {})["app"] == "nvda", "NVDA's own window has no kind")
check(scope.where("", {}) == {} and scope.where("", {"web": True})["appType"] == "browser", "only what is known")
check(scope.windowKind("notepad", "#32770", "DIALOG") == "dialog" and scope.windowKind("notepad", "#32770", "") == "dialog", "a dialog by role or by Windows' class")
check(scope.windowKind("notepad", "Notepad", "WINDOW") == "main window", "a main window")
check(scope.windowKind("explorer", "Shell_TrayWnd", "PANE") == "taskbar" and scope.windowKind("explorer", "Progman", "PANE") == "desktop", "the taskbar and the desktop")
check(scope.windowKind("x", "#32768", "") == "menu" and scope.windowKind("x", "", "POPUPMENU") == "menu", "a menu")
check(scope.windowKind("systemsettings", "ApplicationFrameWindow", "WINDOW") == "settings page", "a settings page")
check(scope.windowKind("x", "Something", "") == "", "where the facts do not say, nothing is said")
check(all(kind in scope.WINDOW_KINDS for kind in ("dialog", "main window", "taskbar", "desktop", "menu", "settings page", "popup")), "kinds of window")
for request in ("open example.com and fill in the contact form", "switch to my game and read the score",
		"Please open Notepad and type hello", "first start the game, then read the menu", "go to example.com and log in",
		"read this, then launch the calculator"):
	check(scope.goesElsewhere(request), f"goes somewhere else first: {request}")
for request in ("go to the next tab", "go to the checkout", "reopen the tab I closed", "is the windows update service started",
		"what's my score", "how do I open a file", "the game will not start", "type the search for bluetooth", "read the open dialog"):
	check(not scope.goesElsewhere(request), f"stays where the user is: {request}")
wish = scope.wishOf
check(wish("which skills work in browsers") == {"app type": ["browser"]}, wish("which skills work in browsers"))
check(wish("which skills are for combo boxes") == {"control": ["combo box"]}, "a kind of control, as several of them")
check(wish("what skills are there for Notepad") == {"app": ["notepad"]} and wish("skills for word") == {"app": ["winword"]}, "a program by its name")
check(wish("show me the skills for dialogs") == {"window": ["dialog"]}, "a kind of window")
check(wish("which skills do you have") == {} and wish("show the skills in a list") == {}, "everyday words name no place")
check(wish("make a skill for reading recipes in a list: read the ingredients first", strict=True) == {}, "what a skill is about is not where it applies")
check(wish("make a skill only in Notepad: when I say save, say the file name", strict=True) == {"app": ["notepad"]}, "only in a program")
check(wish("make a skill for web browsers: when I say bookmarks, read them", strict=True) == {"app type": ["browser"]}, "for a kind of program")
check(wish("make a skill just for combo boxes: when I say choices, read them all", strict=True) == {"control": ["combo box"]}, "just for a kind of control")

# 5. The skills: every built-in one has its type; the narrowed ones are these, and no others.
folder2 = tempfile.mkdtemp(prefix="vcscope-skills-")
lib = skills.Skills(folder2, recipes=RECIPES)
every = lib.all()
check(len(every) >= 99 and all(skill.scope.type in scope.TYPES for skill in every),
	[skill.slug for skill in every if skill.scope.type not in scope.TYPES])
check(not any(skill.scopeError for skill in every), "every built-in skill's scope lines are read")
NARROWED = {
	"game": {"app type": ["game", "game launcher", "browser"]},
	"game-direct-mouse": {"app type": ["game"]},
	"music-software": {"app type": ["music software", "media player"]},
	"installer": {"app type": ["installer"]},
	"web-form": {"app type": ["browser"]},
	"long-web-page": {"app type": ["browser"]},
	"custom-web-control": {"app type": ["browser"]},
	"shopping": {"app type": ["browser"]},
	"video-call": {"app type": ["video call", "chat or messaging", "browser"]},
	"chat-and-messages": {"app type": ["chat or messaging", "browser"]},
	"picture-in-a-chat": {"app type": ["chat or messaging", "browser", "email client"]},
	"document-look": {"app type": ["office suite", "text editor", "code editor", "browser", "email client", "pdf reader"]},
	"print-something": {"app type": ["not windows shell", "not file manager"]},
}
# A skill that was measured wide is narrowed only with a measurement (tests/eval_scope.py, tests/eval_all.py): a
# new line on a built-in skill must be put here on purpose.
check({skill.slug: skill.scope.lines for skill in every if not skill.scope.everywhere} == NARROWED,
	{skill.slug: skill.scope.lines for skill in every if not skill.scope.everywhere and skill.scope.lines != NARROWED.get(skill.slug)})
check(not any(skill.needs or skill.risk or skill.confirm for skill in every),
	"no built-in skill needs a tool, and none says its own risk: that is read from its jobs")
# The skills that are a last resort are the five for native helpers (Phase 8b), and no other; tests/test_lastresort.py
# checks that no words start one while the gate is closed.
check({skill.slug for skill in every if skill.lastResort} == {
	"native-helper-last-resort", "native-deep-query-nvda", "native-compile-iterate", "native-helper-safety", "compare-views-for-nvda"},
	{skill.slug for skill in every if skill.lastResort})
for skill in every:
	back = skills.parse(skills.toText(skill))
	assert (back.scope, back.needs, back.risk, back.confirm, back.log, back.lands, back.instead) == (
		skill.scope, skill.needs, skill.risk, skill.confirm, skill.log, skill.lands, skill.instead), skill.slug
done.append("every built-in skill written and read back keeps its type, its scope, its log: and its lands: line")
described = skills.describe(lib.get("web-form"), planner.label, lib)
check("Kind of job: text, which is writing and text." in described and "Where it applies: Used in web browsers." in described, described)
check("Where it applies: everywhere." in skills.describe(lib.get("table"), planner.label, lib), "a skill for everywhere says so")

TEXT = """---
name: My grep habits
when: search my notes
uses: read_text
type: files
app: notepad
window: dialog
control: edit field
class: Edit
role: EDITABLETEXT
needs tools: grep, jq
risk: read
confirm: always
---
Say how many lines were found first.
"""
mine = skills.parse(TEXT)
check(mine.scope.lines == {"app": ["notepad"], "window": ["dialog"], "control": ["edit field"], "class": ["edit"],
	"role": ["editabletext"]} and mine.needs == ("grep", "jq") and mine.risk == "read" and mine.confirm == "always", mine.scope)
check(not skills.check(mine, RECIPES), skills.check(mine, RECIPES))
back = skills.parse(skills.toText(mine))
check((back.scope, back.needs, back.risk, back.confirm) == (mine.scope, mine.needs, mine.risk, mine.confirm), skills.toText(mine))
looks = lambda recipe: recipe in ("read_text", "describe")  # noqa: E731
check(not skills.check(mine, RECIPES, looks), "a skill that says it only reads, and whose jobs only look")
changing = skills.parse(TEXT.replace("uses: read_text", "uses: read_text, type_text"))
wrong = skills.check(changing, RECIPES, looks)
check(len(wrong) == 1 and "It says that it only reads" in wrong[0] and "type_text" in wrong[0], wrong)
check(not skills.check(skills.parse(TEXT.replace("risk: read", "risk: change").replace("uses: read_text", "uses: type_text")), RECIPES, looks),
	"a skill that says it changes may name a job that changes")
for old, new, word in (
		("type: files", "type: nonsense", "The type nonsense is not one of"),
		("role: EDITABLETEXT", "role: NOSUCHROLE", "NVDA has no role called NOSUCHROLE"),
		("control: edit field", "control: gizmo", "The kind of control gizmo"),
		("needs tools: grep, jq", "needs tools: grep; rm -rf", "is not the plain name of a command-line tool"),
		("risk: read", "risk: harmless", "It says its risk is \"harmless\""),
		("confirm: always", "confirm: never", "It says confirm \"never\""),
		("confirm: always", "confirm: always\nlast resort: yes", "it must say its rung"),
		("confirm: always", "confirm: always\nrung: 7", "which only a skill that says last resort: yes has")):
	bad = skills.parse(TEXT.replace(old, new))
	problems = skills.check(bad, RECIPES)
	assert any(word in problem for problem in problems), (new, problems)
	assert all(problem.endswith(".") for problem in problems), problems
done.append("what is wrong with a skill's new lines is said in plain sentences")
broken = lib.importText if False else None
bad = skills.parse(TEXT.replace("role: EDITABLETEXT", "role: NOSUCHROLE"))
check(bad.scopeError and not lib.usable(bad), "a skill whose scope cannot be read is not used")
try:
	lib.save(bad)
	check(False, "a skill with a wrong scope line must not be saved")
except skills.SkillError as e:
	check("NVDA has no role called NOSUCHROLE" in str(e), str(e))

# 6. Without a place nothing changes: the choice for every known and evaluation request is the older one.
def older(request, limit=skills.MAX_CHOSEN):
	"""How skills were chosen before scopes: by the words, then the user's own, then the name."""
	scored = []
	for skill in lib._load().values():
		# A skill that is a last resort was never chosen from its words (Phase 6), and is not while its gate is closed.
		if not lib.usable(skill) or skill.lastResort:
			continue
		# The VisionClaw chat's own skills (Phase 6 of docs/PLAN-chatbot.md) are never chosen for a request outside it.
		if skills.chatOnly(skill):
			continue
		found = skills.score(skill, request)
		if found:
			scored.append((-found, 0 if skill.source == skills.YOURS else 1, skill.name.lower(), skill))
	scored.sort(key=lambda item: item[:3])
	replaced = {slug for item in scored for slug in item[3].instead}
	return [item[3].slug for item in scored if item[3].slug not in replaced][:limit]


requests = []
with open(os.path.join(HERE, "eval", "known.json"), encoding="utf-8") as f:
	for found in json.load(f)["jobs"].values():
		requests += [item if isinstance(item, str) else item.get("request", "") for item in found]
for path in sorted(glob.glob(os.path.join(HERE, "eval", "requests*.json"))) + sorted(glob.glob(os.path.join(HERE, "eval", "answers*.json"))):
	with open(path, encoding="utf-8") as f:
		data = json.load(f)
	requests += [row["request"] for row in data.get("requests") or data.get("rows") or ()]
requests = [request for request in dict.fromkeys(requests) if request]
assert len(requests) > 1200, len(requests)
chosenSome = 0
for request in requests:
	was = older(request)
	assert [skill.slug for skill in lib.choose(request)] == was, request
	assert [skill.slug for skill in lib.choose(request, where=None)] == was, request
	assert [skill.slug for skill in lib.choose(request, where={})] == was, request
	# A place whose kind is not known leaves nothing out either.
	assert [skill.slug for skill in lib.choose(request, where=scope.where("someprogram", {"web": False}))] == was, request
	chosenSome += bool(was)
check(chosenSome > 300, f"without a place, the same skills as before for all {len(requests)} known and evaluation requests")

# 7. A scope never starts a skill, and a narrower skill comes before a broader one only where it fits.
notepad = scope.where("notepad", {}, windowKind="dialog", controlRole="EDITABLETEXT")
check(not lib.choose("tell me a story about dragons", where=scope.where("somegame", {"direct": True}))
	or "game" not in [s.slug for s in lib.choose("tell me a story about dragons", where=scope.where("somegame", {"direct": True}))],
	"being in a game does not start the game skill")
check(not lib.choose("what time is it", where=notepad), "a place alone starts nothing")
wide = lib.importText("---\nname: Saving anywhere\nwhen: save this\nuses: press_keys\n---\nSay that it was saved.\n")
inNotepad = lib.importText("---\nname: Saving in Notepad\nwhen: save this\nuses: press_keys\napp: notepad\n---\nSay the file name.\n")
inDialog = lib.importText("---\nname: Saving in a Notepad dialog\nwhen: save this\nuses: press_keys\napp: notepad\nwindow: dialog\n---\nSay the folder.\n")
slugs = lambda where: [skill.slug for skill in lib.choose("save this", limit=5, where=where)]  # noqa: E731
check(slugs(notepad) == [inDialog.slug, inNotepad.slug, wide.slug], slugs(notepad))
check(slugs(scope.where("notepad", {}, windowKind="main window")) == [inNotepad.slug, wide.slug], "the dialog's skill is left out in the main window")
check(slugs(scope.where("winword", {})) == [wide.slug], "in another program only the skill for everywhere")
check(set(slugs(None)) == {wide.slug, inNotepad.slug, inDialog.slug} and slugs(None) == older("save this", 5), "without a place all three, in the older order")
check([skill.slug for skill in lib.choose("save this", where=notepad)] == [inDialog.slug, inNotepad.slug], "at most two, the most specific first")
# The user's own skill is still before VisionClaw's among equals, and the better words before the weaker.
check(lib.choose("print this and save this", limit=5, where=scope.where("winword", {}))[0].slug in (wide.slug, "print-something"), "the words still rank")

# 8. What a skill needs, with stand-in tools; the marks; the groups; the file of skills by where they apply.
class Tools:
	"""Stands in for claw/toolpacks.Tools: only grep is on this computer."""

	def __init__(self, here=("grep",)):
		self.here, self.asked = set(here), []

	def resolve(self, name):
		self.asked.append(name)
		return object() if name in self.here else None


needy = lib.importText(TEXT)
check(lib.requirements(needy) == (skills.READY, ()), "where nothing can look for tools, a skill counts as ready")
lib.tools = Tools()
check(lib.requirements(needy) == (skills.BLOCKED, ("jq",)), "jq is in no pack VisionClaw may download")
lib.tools = Tools(("grep", "jq"))
check(lib.requirements(needy) == (skills.READY, ()), "every tool is here")
lib.tools = Tools(())
grepOnly = lib.importText(TEXT.replace("My grep habits", "Only grep").replace("grep, jq", "grep"))
check(lib.requirements(grepOnly) == (skills.NEEDS_SETUP, ("grep",)), "grep can be downloaded, so the skill needs setup")
check(lib.requirements(lib.get("table")) == (skills.READY, ()), "a skill that needs nothing is ready")
check(lib.marks(grepOnly) == ["yours", "needs setup: grep"] and lib.marks(needy)[1].startswith("needs a tool that is not here: grep, jq"), lib.marks(needy))
check(lib.marks(lib.get("table")) == [], "nothing to say of a built-in skill that is on and ready")
groups = lib.groups("type")
check(set(groups) <= set(scope.TYPES) | {"no type", skills.LAST_RESORT} and sum(len(found) for found in groups.values()) == len(lib.all()),
	"every skill under its kind of job, and those that are a last resort in a group of their own")
byProgram = lib.groups("app type")
check([skill.slug for skill in byProgram["installer"]] == ["installer"] and "web-form" in [s.slug for s in byProgram["browser"]]
	and "table" in [s.slug for s in byProgram["everywhere"]], "by kind of program")
check({skill.slug for skill in lib.groups("app")["notepad"]} >= {inNotepad.slug, inDialog.slug, needy.slug}, "by program")
check(set(lib.groups("tools")) == {skills.NEEDS_SETUP, skills.BLOCKED}, "by what they still need")
hereGroup = [skill.slug for skill in lib.groups("here", notepad)[""]]
check(hereGroup[0] in (needy.slug, grepOnly.slug) and "installer" not in hereGroup and "table" in hereGroup and "game" not in hereGroup,
	"for where the user is: the most specific first, and what is for another place left out")
index = lib.indexText()
check(index.startswith("# VisionClaw's skills, by where they apply") and "## By type of job" in index and "## By type of program" in index
	and "### browser" in index and "## By program" in index and "### notepad" in index and "## By window" in index and "## By kind of control" in index
	and "## By NVDA's role" in index and "## By class" in index and "## Everywhere" in index and "## Skills that need a tool" in index, index[:300])
check("- Only grep: needs grep. Not on this computer: grep." in index and "(yours; needs setup: grep)" in index, "what a skill needs is in the file")
path = lib.writeIndex()
check(path == os.path.join(folder2, skills.INDEX) and os.path.isfile(path), "the file is written into the user's skills folder")
stamp = os.path.getmtime(path)
os.utime(path, (1, 1))
check(lib.writeIndex() == path and os.path.getmtime(path) == 1, "and not written again while nothing changed")
lib.onChange = lib.writeIndex
lib.setOn("table", False)
with open(path, encoding="utf-8") as f:
	check("Read a table or spreadsheet (off)" in f.read() and os.path.getmtime(path) != 1, "written again when a skill is turned off")
lib.setOn("table", True)
check(all(skill.slug != "SKILLS-BY-SCOPE" for skill in lib.reload()), "the file is no skill")

# 9. A last resort is never chosen from its words alone.
last = lib.importText("---\nname: Deep look\nwhen: deep look\nuses: describe\nlast resort: yes\nrung: 7\n---\nOnly after everything else.\n")
check(last.lastResort and last.rung == 7 and not skills.check(last, RECIPES), "a last-resort skill with its rung")
check(not lib.choose("take a deep look"), "its words alone do not choose it")
check("A last resort: used only after simpler ways were tried." in skills.describe(last, planner.label, lib), "and it says so")
lib.lastResort = lambda skill, request, where: True
check([skill.slug for skill in lib.choose("take a deep look")] == [last.slug], "only an open gate does")
lib.lastResort = None


# 10. Whole requests with a scripted model: the place reaches the choice, a skill that needs a tool is asked about once.
class FakeRuntime:
	def __init__(self, script):
		self.script, self.calls = script, []

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False}

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		system, user = messages[0]["content"], messages[1]["content"]
		self.calls.append((role, system, user))
		answer = self.script(role, system, user)
		return answer if isinstance(answer, str) else json.dumps(answer)


def text(description, **extra):
	return dict({"type": "string", "description": description}, **extra)


state = {}


def registry():
	reg = tools.Registry()

	def look(task, target, question):
		state["guide"] = skills.stepGuide(task)
		state["always"] = getattr(task, "confirmAlways", None)
		return "A photo of two people on a beach."

	reg.add(tools.Tool("look", "look at the screen", look, {
		"target": text("what", enum=["window", "screen"], auto=lambda part: "screen"),
		"question": text("what to find out", auto=True)}, looks=True, tell=tools.VERBATIM))
	reg.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
	return reg


def script(role, system, user):
	if system.startswith("You choose how VisionClaw"):
		return {"choice": "describe"}
	if "Answer the user from the information given" in system:
		return "Done."
	raise AssertionError("unexpected prompt: " + system[:80])


folder3 = tempfile.mkdtemp(prefix="vcscope-run-")
lib = skills.Skills(folder3, recipes=RECIPES)
lib.importText("---\nname: Photos in Notepad\nwhen: photo\nuses: describe\napp: notepad\nconfirm: always\n---\nSay the file name of the photo first.\n")
orch = orchestrator.Orchestrator(FakeRuntime(script), registry(), lambda q, o: 0, lambda: "", None)
orch.skills = lib
seen = []


def run(request, here, facts=None):
	state.clear()
	orch.facts = lambda: dict(facts or {})
	orch.here = (lambda given: seen.append(dict(given)) or here) if here is not None else None
	task = taskModule.Task(request)
	orch.run(task)
	assert task.state == taskModule.DONE, task.log
	return task


task = run("Describe this photo", scope.where("notepad", {}), {"web": False})
check(seen[-1] == {"web": False}, "the add-on is given the router's facts to make the place from")
check('Follow the skill "Photos in Notepad"' in state["guide"] and 'Follow the skill "Describe a photo or picture"' in state["guide"]
	and state["guide"].index("Photos in Notepad") < state["guide"].index("Describe a photo"), state["guide"])
check(state["always"] is True, "a skill with confirm: always has every change asked about while it is used")
check(any("Skills used: Photos in Notepad; Describe a photo or picture" in logged for _t, _k, logged in task.log), "the more specific skill is named first")
task = run("Describe this photo", scope.where("winword", {}))
check("Photos in Notepad" not in state["guide"] and "Describe a photo or picture" in state["guide"], "in Word the Notepad skill is left out")
check(state["always"] is False, "and nothing more is asked about than the settings say")
task = run("Open my pictures folder, then describe this photo", scope.where("winword", {}))
check(task.here is None, "a request that goes somewhere else first is not held against where the user is now")
task = run("Describe this photo", None, {"web": True})
check(task.here == {"appType": "browser", "appTypes": ("browser",), "web": True}, "without the add-on, the place is what the router's facts say")
orch.here = lambda given: (_ for _ in ()).throw(RuntimeError("no place"))
task = taskModule.Task("Describe this photo")
orch.run(task)
check(task.state == taskModule.DONE and task.here is None, "a fault in finding the place is no fault of the request")

# A skill that needs a tool which is not here: the ladder runs once, and the skill is used only when it is ready.
lib.importText("---\nname: Photo lists\nwhen: photo\nuses: describe\nneeds tools: grep\n---\nList the photos with grep first.\n")
lib.importText("---\nname: Photo words\nwhen: photo\nuses: describe\nneeds tools: grep\n---\nCount the words with grep.\n")
lib.tools = Tools(())
orch.here = None
asked = []


def setUp(ready, sentence):
	def hook(task, skill, missing, status, request):
		asked.append((skill.slug, missing, status, request))
		if ready:
			lib.tools.here.add("grep")
		return ready, sentence
	return hook


orch.skillSetup = None
task = run("Describe this photo", None)
check("Photo lists" not in state["guide"] and "Photo words" not in state["guide"] and "Describe a photo or picture" in state["guide"], state["guide"])
check("The skill Photo lists was not used: it needs grep, which is not on this computer." in task.answer
	and "The skill Photo words was not used" in task.answer, task.answer)
orch.skillSetup = setUp(False, "The skill Photo lists needs grep. The closest here is Select-String. You said no, so nothing was downloaded.")
task = run("Describe this photo", None)
check(len(asked) == 1 and asked[0][1:] == (("grep",), skills.NEEDS_SETUP, "Describe this photo"), asked)
check("You said no, so nothing was downloaded." in task.answer and task.answer.count("Select-String") == 1, task.answer)
check("The skill Photo words was not used: it needs grep" in task.answer or "The skill Photo lists was not used" in task.answer,
	"the second skill is not asked about again; the answer says that it was not used")
check("Photo lists" not in state["guide"] and "Photo words" not in state["guide"], "a skill that is not ready is not given to the models")
del asked[:]
orch.skillSetup = setUp(True, "Microsoft Coreutils for Windows was installed. The skill Photo lists has what it needs now.")
task = run("Describe this photo", None)
check(len(asked) == 1 and "has what it needs now" in task.answer, task.answer)
check("Photo" in state["guide"] and "grep" in state["guide"], "once the tool is here the skill is used")
del asked[:]
task = run("Describe this photo", None)
check(not asked and "was not used" not in task.answer, "with the tool on the computer nothing is asked and nothing is said")
# Its own steps are not run while it lacks its tool.
lib.tools = Tools(())
lib.importText("---\nname: Photo round\nwhen: photo round\nuses: describe\nneeds tools: grep\nsteps:\n- describe: say what this window shows\n- describe: say it again\n---\nTwice.\n")
orch.skillSetup = setUp(False, "Photo round needs grep, which is not here.")
task = run("photo round", None)
check([step.tool for step in task.steps].count("look") == 1 and "Photo round needs grep" in task.answer, [step.tool for step in task.steps])


# A stand-in for the skills that knows nothing of places is still asked the older way.
class Older:
	def choose(self, request):
		return []


orch.skills = Older()
task = taskModule.Task("Describe this photo")
orch.run(task)
check(task.state == taskModule.DONE, "skills without a place are asked without one")

# 11. The scope evaluation sets, measured by plain code: better with the place than without, and not worse than
# on 2026-11-20, when both were first run (54 of 54 with the place; 29 and 30 of 54 without it).
LEAST = {"requests-scope": 54, "requests-scope2": 54}
for name, least in LEAST.items():
	withPlace, without, rows = eval_scope.measure(name)
	check(withPlace >= least and withPlace > without and rows == 54, f"{name}: {withPlace} of {rows} with the place, {without} without it")

for path in (folder, folder2, folder3):
	shutil.rmtree(path, ignore_errors=True)
print(f"{len(done)} checks")
print("OK")
