# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Tests the abilities and chains of the use cases (docs/skillschain.md, Part 08; Phase 8): settings of Windows read
and changed, programs opened with a file or an argument, a program and NVDA from outside, an add-on's code, and
VisionClaw's own files. Plain Python with a stand-in for the flow: nothing is run, and nothing on this computer is
changed. That every ability's text is of the class it says is checked with PowerShell's own parser by
tests/test_psabilities.py; that the looking ones run is tried for real by tests/live_abilities.py.

Run:  python tests/test_usecases.py
"""
import json
import os
import shutil
import sys
import tempfile

import harness  # noqa: F401
import test_psabilities as T
from visionClaw.claw import planner, pocket, psabilities, psforms, skillchain
from visionClaw.claw import psrules as R

check = T.check
ABILITIES = T.ABILITIES
passed = []

# --- 1. Every use case has its abilities ---
USE_CASES = {
	"settings of Windows, read": (
		"file-extensions-shown", "hidden-files-shown", "colour-mode", "taskbar-alignment", "mouse-settings", "keyboard-repeat",
		"time-zones-list", "power-plans-list"),
	"settings of Windows, changed": (
		"show-file-extensions", "hide-file-extensions", "show-hidden-files", "dark-mode-on", "light-mode-on", "swap-mouse-buttons",
		"unswap-mouse-buttons", "mouse-pointer-speed", "keyboard-repeat-speed", "keyboard-repeat-delay", "set-time-zone",
		"set-region-format"),
	"programs": ("open-file-with", "start-with-arguments", "programs-with-windows", "program-facts", "end-program", "installed-programs"),
	"a program from outside NVDA": (
		"this-program-facts", "this-program-signature", "window-controls-outside", "this-program-settings-folders"),
	"NVDA from outside": (
		"nvda-program-facts", "nvda-addon-folders", "nvda-config-sections", "nvda-profiles-list", "nvda-addon-files",
		"nvda-addon-code-search"),
	"an add-on's code": ("python-syntax-check",),
	"VisionClaw itself": ("visionclaw-log-files", "visionclaw-files-facts", "visionclaw-data-size"),
	"and more": ("clipboard-text", "network-connections", "changed-since"),
}
for use, slugs in USE_CASES.items():
	for slug in slugs:
		ability = ABILITIES.get(slug)
		check(ability is not None, f"{use}: the ability {slug} is missing")
		check(not psabilities.check(ability), f"{slug}: {psabilities.check(ability)}")
for slug in USE_CASES["settings of Windows, changed"]:
	ability = ABILITIES.get(slug)
	check(not ability.looks and ability.scope.type == "change" and ability.risk in (R.REGISTRY_WRITE, R.SETTINGS), f"{slug} changes a setting")
	# Only the user's own part of the registry: nothing that needs administrator rights.
	check("HKLM" not in ability.powershell and "hkey_local_machine" not in ability.powershell.lower(), f"{slug} must not write the computer's part of the registry")
	# Where the value was read, and on which day, is said under the header; and what is said afterwards.
	check(("2026-11-21" in ability.about) and ability.none, f"{slug}: where it was read, and its sentence")
for slug in ("file-extensions-shown", "hidden-files-shown", "colour-mode", "taskbar-alignment", "mouse-settings", "keyboard-repeat"):
	check("2026-11-21" in ABILITIES.get(slug).about and ABILITIES.get(slug).looks, f"{slug}: where it was read")
# Nothing here ends NVDA, writes in NVDA's folders, or reads what is in a file of NVDA's configuration beside
# the manifests' version lines and the settings file's section names.
for slug in USE_CASES["NVDA from outside"] + USE_CASES["VisionClaw itself"]:
	ability = ABILITIES.get(slug)
	check(ability.looks and not any(word in ability.powershell for word in ("Set-", "Stop-", "Remove-", "Out-File", "Add-Content")), f"{slug} only looks")
check("version" in ABILITIES.get("nvda-addon-folders").powershell and "[^\\]]" in ABILITIES.get("nvda-config-sections").powershell,
	"only the version line of a manifest and the section names of the settings file are read")
passed.append(f"{sum(len(slugs) for slugs in USE_CASES.values())} abilities for the use cases: each loads, the changing ones say where their value was read, none writes the computer's part of the registry")

# The add-on folders said as a person says them. Found inside NVDA on 2026-11-25: each line was said raw,
# "Access8Math: version = 5.0" and 'reloqC: version = "2.1.0"'. Now the folder's name, then its version, without the quotes.
import re  # noqa: E402

folders = ABILITIES.get("nvda-addon-folders")
pattern = re.search(r"-Pattern '([^']+)'", folders.powershell)
check(pattern is not None and folders.looks and list(folders.shows) == ["Path", "Version"], f"{folders.shows} {folders.powershell}")
# Select-String matches without regard to case, as PowerShell's own help says; the pattern's group is the version alone.
for line, version in (("version = 5.0", "5.0"), ('version = "2.1.0"', "2.1.0"), ("  version=1.6.0  ", "1.6.0"),
		('Version = "2026.1.0-beta"', "2026.1.0-beta")):
	found = re.match(pattern.group(1), line, re.IGNORECASE)
	check(found is not None and found.group(1) == version, f"{line!r} gives {found.group(1) if found else None!r}, not {version!r}")
check(re.match(pattern.group(1), "minimumNVDAVersion = 2024.1", re.IGNORECASE) is None, "only the line of the add-on's own version")
for path, version, said in (
		(r"C:\Users\x\AppData\Roaming\nvda\addons\Access8Math\manifest.ini", "5.0", "Access8Math, version 5.0"),
		(r"C:\Users\x\AppData\Roaming\nvda\addons\reloqC\manifest.ini", "2.1.0", "reloqC, version 2.1.0")):
	check(psabilities.formatted(folders.each, {"Path": path, "Version": version}) == said,
		psabilities.formatted(folders.each, {"Path": path, "Version": version}))
passed.append("the add-on folders are said as the folder's name and its version, without the manifest's quotes and equals sign")

# --- 2. A question never changes anything; an instruction does ---
W = psabilities.wish
for request, job, slug in (
		("show hidden files", psabilities.DO, "show-hidden-files"),
		("does explorer show hidden files right now", psabilities.LOOK, "hidden-files-shown"),
		("turn on dark mode", psabilities.DO, "dark-mode-on"),
		# With the full stop a sentence ends with (found inside NVDA on 2026-12-01: "turn on dark mode." matched no
		# ability and went to NVDA's own settings; on the code before it, None).
		("Turn on dark mode.", psabilities.DO, "dark-mode-on"),
		("force close notepad.", psabilities.DO, "end-program"),
		("is dark mode on", psabilities.LOOK, "colour-mode"),
		("switch windows to light mode", psabilities.DO, "light-mode-on"),
		("show file extensions", psabilities.DO, "show-file-extensions"),
		("are file extensions shown in file explorer", psabilities.LOOK, "file-extensions-shown"),
		("swap my mouse buttons, i'm left handed", psabilities.DO, "swap-mouse-buttons"),
		("are my mouse buttons swapped", psabilities.LOOK, "mouse-settings"),
		("set the mouse pointer speed to 12", psabilities.DO, "mouse-pointer-speed"),
		("check the syntax of myAddon.py", psabilities.LOOK, "python-syntax-check"),
		("what programs are installed on this computer", psabilities.LOOK, "installed-programs"),
		("how big are your own log files", psabilities.LOOK, "visionclaw-log-files")):
	found = W(request)
	check(found and found["job"] == job and found["ability"] == slug, f"{request!r}: {found}")
	check(planner.hint(request) == job, f"{request!r}: the planner's first pattern is {planner.hint(request)}")
# A request of several sentences is several things, each read on its own once it is split: on the code before 2026-12-01,
# the second sentence's ability took the whole request.
for request in ("Look through my folders for plan. Then tell me how big it is.", "Look through my folders for plan. Then tell me how big it is"):
	check(W(request) is None, f"{request!r}: {W(request)}")
check(W("Is dark mode on? Tell me.") is None and W("open notes.txt in notepad.")["ability"] == "open-file-with", "a full stop inside a name ends no sentence")
# Left to the jobs VisionClaw had before: a program's own control, a page of Windows Settings, a web address, a box.
for request in (
		"Turn on dark mode in this program.", "turn on dark mode on this website", "open the dark mode settings page",
		"open amazon.com in firefox", "check the box", "what model is installed", "which version of visionclaw is installed here",
		"Which programs are running?", "open notepad", "close notepad", "what time zone is this in nvda"):
	found = W(request)
	check(found is None or found["ability"] in ("time-zone",), f"{request!r} is no use-case ability: {found}")
check(psabilities.asks("is dark mode on") and psabilities.asks("how fast do keys repeat") and not psabilities.asks("show hidden files"), "what asks and what instructs")
passed.append("a question gets the ability that only looks and an instruction the one that changes; a program's own control, a settings page and a web address are left alone")

# --- 3. A looking job is given only abilities that look: the link that reads a setting before it is changed ---
flow = T.Flow(out="\"AppsUseLightTheme\",\"SystemUsesLightTheme\"\r\n\"1\",\"1\"\r\n")
text, data, changed, made = T.runner(flow).run(T.Task(), "turn on dark mode", lookOnly=True)
check(data["ability"] == "colour-mode" and "Get-ItemProperty" in flow.scripts[0] and "Set-ItemProperty" not in flow.scripts[0], f"{data} {flow.scripts}")
check("Programs are set to the light mode and Windows itself to the light mode." in text, text)
# A question gets the ability that looks also where it was sent on as something to do (found with the real model's
# set on 2026-11-21: "is windows in light mode or dark mode" has the words of the ability that switches to light mode).
flow = T.Flow(out="\"AppsUseLightTheme\",\"SystemUsesLightTheme\"\r\n\"0\",\"0\"\r\n")
text, data, changed, made = T.runner(flow).run(T.Task(), "is windows in light mode or dark mode")
check(data["ability"] == "colour-mode" and "Set-ItemProperty" not in flow.scripts[0] and "dark mode" in text, f"{data} {text}")
# The change itself: two values, nothing else; what is said afterwards is the ability's own sentence, then what changed.
flow = T.Flow(changed=("It set the value AppsUseLightTheme.",))
text, data, changed, made = T.runner(flow).run(T.Task(), "turn on dark mode")
check(flow.scripts[0].count("Set-ItemProperty") == 2 and "-Value 0" in flow.scripts[0] and "HKCU:" in flow.scripts[0], flow.scripts[0])
check(text.startswith("Programs and Windows are now set to the dark mode.") and "What changed" in text and "Nothing was found" not in text, text)
# A number is read from the words and written as text, because the value is kept as text.
flow = T.Flow(changed=("x",))
text, data, changed, made = T.runner(flow).run(T.Task(), "set the keyboard repeat rate to 31")
check("-Name 'KeyboardSpeed' -Value ([string]31)" in flow.scripts[0] and "signed out and in again" in text, f"{flow.scripts[0]} {text}")
try:
	T.runner(T.Flow()).run(T.Task(), "set the mouse pointer speed to 99")
	check(False, "a speed out of range must be refused")
except psabilities.AbilityError as e:
	check("Nothing was run" in str(e), str(e))
passed.append("a looking job reads the setting where the words name a change; a change writes only its own values and says its own sentence")

# --- 4. How a value is said ---
F = psabilities.formatted
check(F("{HideFileExt:showhide}", {"HideFileExt": "0"}) == "shown" and F("{HideFileExt:showhide}", {"HideFileExt": "1"}) == "hidden", "0 is shown")
check(F("{Hidden:showonly}", {"Hidden": "1"}) == "shown" and F("{Hidden:showonly}", {"Hidden": "2"}) == "not shown", "1 is shown")
check(F("{A:lightdark}", {"A": "0"}) == "dark" and F("{A:lightdark}", {"A": "1"}) == "light", "0 is dark")
check(F("{T:align}", {"T": ""}).startswith("not set") and "no words for" in F("{A:lightdark}", {"A": "7"}), "a value that is not known is said as it is, never guessed")
passed.append("a setting's value is said in words; one that is not known is said as it is")

# --- 5. A program is found by its name, never taken as a path; a file is one quoted argument ---
fake = tempfile.mkdtemp(prefix="visionclaw-usecases-")
try:
	open(os.path.join(fake, "wordy.exe"), "w").close()
	check(psabilities.programPath("wordy", {"PATH": fake}) == os.path.join(fake, "wordy.exe"), "a program on the PATH is found by its name")
	check(psabilities.programPath("wordy.exe", {"PATH": fake}) == os.path.join(fake, "wordy.exe"), "with or without .exe")
	for name in ("..\\wordy", "C:\\Windows\\notepad", "wordy; calc", "", "no-such-program-here-xyz"):
		check(psabilities.programPath(name, {"PATH": fake}) is None, f"{name!r} finds nothing")
	runner = T.runner(T.Flow(changed=("x",)))
	planner_ = runner.planner(T.Task())
	planner_.findProgram = lambda name: os.path.join(fake, "wordy.exe") if name == "wordy" else None
	links = planner_.plan("open report.txt with wordy")
	script = psabilities.render(links)
	check(links[0].ability.slug == "open-file-with" and script == f"Start-Process -FilePath '{os.path.join(fake, 'wordy.exe')}' -ArgumentList '\"{os.path.join(T.DOCS, 'report.txt')}\"'", script)
	try:
		planner_.plan("open report.txt with nosuchprogram")
		check(False, "a program that is not found must be said")
	except psabilities.AbilityError as e:
		check("could not find a program file called nosuchprogram" in str(e) and "Nothing was run" in str(e), str(e))
	links = planner_.plan("start wordy with the argument --quiet")
	check(psabilities.render(links).endswith("-ArgumentList '--quiet'"), psabilities.render(links))
	# The hole for a program's argument takes a place only.
	param = psforms.parseParam("text | string | words")
	try:
		psforms.render("x {text:arg}", {"text": param}, {"text": "a"})
		check(False, "only a file or folder is a program's argument")
	except psforms.FormError:
		pass
finally:
	shutil.rmtree(fake, ignore_errors=True)
passed.append("a program is found by its name where Windows looks, a path or a made-up name finds nothing; a file handed to it is one quoted argument")

# --- 6. Facts of this computer for a field, and a field of words that may be left out ---
base = tempfile.mkdtemp(prefix="visionclaw-usecases-")
try:
	config = os.path.join(base, "nvda")
	os.makedirs(os.path.join(config, "addons", "demo"))
	os.makedirs(os.path.join(config, "profiles"))
	open(os.path.join(config, "nvda.ini"), "w").close()
	data = os.path.join(base, "data")
	os.makedirs(os.path.join(data, "logs"))
	facts = psabilities.computerFacts(config, data, base, {"APPDATA": base, "LOCALAPPDATA": os.path.join(base, "missing")})
	check(facts["nvda addons"] == os.path.join(config, "addons") and facts["nvda settings file"].endswith("nvda.ini") and facts["own logs"] == os.path.join(data, "logs"), facts)
	check(facts["app settings"] == (base,) and len(facts["nvda addon code"]) == 5 and all(path.endswith("*.py") for path in facts["nvda addon code"]), facts)
	none = psabilities.computerFacts("", "", "", {})
	check(set(none) == {"nvda program"}, f"what is not there is not in it: {none}")
	planner_ = T.runner(T.Flow()).planner(T.Task())
	links = planner_.plan("list the sections of nvda's settings file", facts)
	check("Select-String -LiteralPath '" + facts["nvda settings file"] + "'" in psabilities.render(links), psabilities.render(links))
	links = planner_.plan("search the code of my installed add-ons for speech.speak", facts)
	script = psabilities.render(links)
	check(script.startswith("Select-String -Path '") and script.count("*.py'") == 5 and "-Pattern 'speech.speak' -SimpleMatch" in script, script)
	try:
		planner_.plan("how big are your own log files", {})
		check(False, "a fact that is missing must be said")
	except psabilities.AbilityError as e:
		check("could not be found out" in str(e) and "Nothing was run" in str(e), str(e))
	links = planner_.plan("what programs are installed on this computer", facts)
	check("-like '*' }" in psabilities.render(links), psabilities.render(links))
	links = planner_.plan("which installed programs have office in the name", facts)
	check("-like '*office*' }" in psabilities.render(links), psabilities.render(links))
finally:
	shutil.rmtree(base, ignore_errors=True)
passed.append("NVDA's and VisionClaw's folders are facts plain code gives a field; a missing one is said; words that narrow a list may be left out")

# --- 7. VisionClaw's own tools: a syntax check that runs nothing, and what changed in the last days ---
good, bad = os.path.join(T.DOCS, "goodAddon.py"), os.path.join(T.DOCS, "badAddon.py")
T.write(good, "import ui\nfrom scriptHandler import script\n\n\nclass A:\n\tdef f(self):\n\t\tui.message('x')\n")
T.write(bad, "def f(:\n\tpass\n")
found = pocket.python_syntax(good).text
check("has no syntax error" in found and "1 functions and 1 classes" in found and "imports ui, scriptHandler" in found and "nothing of it was run" in found, found)
found = pocket.python_syntax(bad).text
check("syntax error at line 1" in found and "def f(:" in found and "Nothing was run" in found, found)
text, data, _c, _m = T.runner(None).run(T.Task(), "check the syntax of goodAddon.py")
check(data["how"] == "pocket" and "has no syntax error" in text, f"no PowerShell and no question for it: {data}")
rows = pocket.changed_since(T.DOCS, 1).rows
check(any(row["FullName"] == good for row in rows) and all(os.path.isfile(row["FullName"]) for row in rows), rows)
os.utime(good, (1000000000, 1000000000))
check(not any(row["FullName"] == good for row in pocket.changed_since(T.DOCS, 1).rows), "a file last written long ago is not among them")
passed.append("VisionClaw's own tool checks a Python file's syntax without running it, and finds what changed in the last days")

# --- 8. The chains: a setting of Windows read, changed and read back; NVDA inside and out; an add-on's code ---
lib = skillchain.Chains("")
for request, slug in (
		("turn on dark mode and read it back to me", "change-a-windows-setting-safely"),
		("show file extensions and check that it changed", "change-a-windows-setting-safely"),
		("make nvda speak faster and read it back", "change-a-setting-safely"),
		("look at nvda inside and out", "nvda-inside-and-out"),
		("check my add-on code in goodAddon.py", "check-add-on-code")):
	chain = lib.choose(request)[0]
	check(chain is not None and chain.slug == slug, f"{request!r} starts {chain.slug if chain else None}, not {slug}")
for request in ("turn on dark mode", "check the syntax of goodAddon.py", "is dark mode on"):
	check(lib.choose(request)[0] is None, f"{request!r} starts no chain")
check(skillchain.windowsSetting("turn on dark mode and read it back") == "dark-mode-on" and skillchain.windowsSetting("make nvda speak faster") == ""
	and skillchain.windowsSetting("is dark mode on") == "", "which setting of Windows the words name")
safe = lib.get("change-a-windows-setting-safely")
check([link.recipe for link in safe.links] == ["ps_look", "run_powershell", "ps_look"] and safe.links[2].verify == ("differs", "old"), "read, change, read back and compare")
check("which controls does windows itself report" in lib.get("make-this-program-usable").links[1].words, "the chain for a program asks Windows which controls it reports")
passed.append("three chains for the use cases start on their own words; the one for Windows needs a setting of Windows in the request")

# --- 8b. Guards and checks on VisionClaw's own skills: names of plain-code rules, which only forbid, ask or judge ---
from visionClaw.claw import skills as skillsModule  # noqa: E402

library = skillsModule.Skills("")
rules = skillchain.guardNames(["online-banking-safely", "fix-visionclaw", "powershell-fix-visionclaw"], library)
check(rules == [
	("no secrets", "Banking and accounts online, safely"), ("no buying", "Banking and accounts online, safely"),
	("ask every change", "Find and fix VisionClaw's own bugs"), ("ask every change", "VisionClaw's own files, when it fixes itself")], rules)
settingsSkill = library.get("powershell-os-settings")
check(settingsSkill.verifies == ("run_powershell",) and settingsSkill.check == "changed" and settingsSkill.lands == "stay", "a change of a setting is checked as changed")
for skill in library.all():
	check(all(rule in skillsModule.GUARD_NAMES for rule in skill.guards) and (not skill.check or skill.check in skillsModule.CHECKS), f"{skill.slug}: a guard or check that is no rule")
	# No line of a skill takes a question away or widens what may run: a guard forbids or asks, a check judges.
	check(not any(word in " ".join(skill.guards) for word in ("allow", "skip", "without asking")), skill.slug)
guarded = sorted(skill.slug for skill in library.all() if skill.guards or skill.check)
check(guarded == ["fix-visionclaw", "online-banking-safely", "powershell-fix-visionclaw", "powershell-os-settings"], guarded)
passed.append(f"four of VisionClaw's own skills name a guard or a check for the link of a chain they guide: {', '.join(guarded)}")

# --- 9. The development set, by plain code ---
with open(os.path.join(T.EVAL, "requests-use.json"), encoding="utf-8") as f:
	items = json.load(f)["requests"]
right = 0
for item in items:
	request = item["request"]
	if "chain" in item:
		chain = lib.choose(request)[0]
		right += (chain.slug if chain else False) == item["chain"]
	elif item["ability"]:
		found = W(request)
		right += bool(found) and found["ability"] == item["ability"] and planner.hint(request) in item["expect"][0]
	else:
		right += planner.hint(request) not in psabilities.JOBS or planner.hint(request) in item["expect"][0]
check(right >= 65, f"the development set by plain code: {right} of {len(items)}; it was 65 of 66 on 2026-11-21")
passed.append(f"the development set of Phase 8: {right} of {len(items)} by plain code")

shutil.rmtree(T.BASE, ignore_errors=True)
for line in passed:
	print("  " + line)
print("OK")
