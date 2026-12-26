# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's help files explain every feature, and say what is new in the version they come with.

The owner said on 2026-11-18: "all help files should always reflect all visionclaw features, explain them,
including what is new in the very latest addon and how to use the new features." The help files are the page
NVDA opens from the Add-on Store (addon/doc/en/readme.html) and the README. This test fails when:
- the part on what is new is not the one tools/write_help.py writes from the manifest's changelog;
- a key of VisionClaw, of pointer mode, of a held dial or of the overlay is not in the help;
- a setting in VisionClaw's settings panel is not in the help, by its own label;
- a kind of request (planner.RECIPES) has no words in HELP below, or those words are not in both files.
A new recipe needs a line in HELP: words a user would say for it, written into both files with what it does.
"""
import html
import os
import re
import sys

import harness  # noqa: F401
from visionClaw.claw import dragcontrol, planner, pointer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLUGIN = os.path.join(ROOT, "addon", "globalPlugins", "visionClaw")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import write_help  # noqa: E402

# For every kind of request, words that must be in both help files.
HELP = {
	"change_setting": "speak a little faster",
	"do_command": "what time is it",
	"explain_keys": "how do i read the title of this window",
	"disk_space": "why is my drive so full",
	"disk_clean": "clean up my drive",
	"nvda_question": "what does nvda+t do",
	"describe": "what is on my screen",
	"read_text": "read the text in this window",
	"click": "press the play button in this window",
	"press_keys": "press control+s",
	"type_text": "type garden gloves into the search box",
	"make_hotkey": "give this program a hotkey that clicks send",
	"name_button": "call this button play",
	"write_addon": "write an add-on that beeps when a link gets the focus",
	"list_made": "list what you have made",
	"remove_made": "remove the add-on",
	"open_website": "open bbc.co.uk",
	"search_web": "search the web for the weather in boston",
	"web_page": "what does this page say about refunds",
	"explore_page": "explore this page",
	"page_outline": "the headings of the page",
	"go_to": "read on from there",
	"page_navigate": "go back, forward or reload",
	"fill_field": "type into a field",
	"form_trouble": "why won't this form submit",
	"nvda_info": "which speech synthesizer am i using",
	"visionclaw_models": "what model is installed",
	"version_info": "which version of visionclaw do i have",
	"answer_speed": "how fast was the last answer",
	"scratchpad": "start a scratchpad for setting up my game",
	"ask_scratchpad": "what did you write on the scratchpad about the vocals",
	"own_errors": "what errors are in your log",
	"nvda_log": "check nvda's log",
	"fix_self": "fix that bug in your code",
	"own_fixes": "which fixes did you make to your own code",
	"switch_driver": "switch my speech synthesizer to espeak",
	"fix_addon": "fix the add-on",
	"undo_change": "undo that",
	"teach_words": "when i say shh, i mean stop talking",
	"list_changes": "what did you change",
	"program_settings": "only in this program",
	"remove_program_settings": "remove the settings for this program",
	"save_addon": "as a file",
	"install_made": "install the add-on time announcer",
	"get_addon": "install the add-on clock from the add-on store",
	"check_access": "do a deep inspection of this website",
	"fix_access": "fix all of it",
	"add_fix": "give this site keys to move between posts",
	"addon_question": "what does the clock add-on do",
	"coach": "give me a hint about browse mode",
	"drag": "drag the file onto the trash",
	"work_control": "let the arrow keys work the volume dial",
	"update_visionclaw": "check for a new version of visionclaw",
	"update_guides": "get the latest nvda developer guides",
	"guides_info": "which developer guides do i have",
	"remove_guides": "delete the developer guides",
	"downloads_info": "what can you download for me",
	"update_training": "get the free nvda training material",
	"training_info": "which training material do i have",
	"remove_training": "delete the training material",
	"scroll": "scroll down a page",
	"gesture": "draw a circle",
	"timed_click": "click the go button as soon as it changes",
	"touch": "pinch the map",
	"pressure": "press hard on the drum pad",
	"turn_view": "look up a little",
	"mouse_way": "this game has its own mouse pointer",
	"controller_info": "is a controller connected",
	"controller_mode": "controller mode",
	"keyboard_mouse": "make this control keyboard navigable",
	"where_am_i": "what can i do here",
	"about_focus": "what does this button do",
	"object_facts": "tell me everything nvda knows about this control",
	"inside_nvda": "what does the function api.getfocusobject do",
	"audit_nvda": "do a full audit of nvda",
	"add_skill": "make a new skill",
	"list_skills": "which skills do you have",
	"show_skill": "what does the email skill say",
	"manage_skill": "turn off the game skill",
	"learn_app": "learn about this program",
	"note_page": "add this page to the notes on",
	"app_notes": "which notes do you have",
	"forget_notes": "delete the notes on this program",
	"visionclaw_log": "open the visionclaw log",
	"remember": "remember that i use a braille display with 40 cells",
	"memories": "what do you remember",
	"forget_memory": "forget that",
	"library": "what is in my library",
	"open_thing": "open notepad",
	"windows_part": "open the start menu",
	"read_place": "what is in my system tray",
	"model_advice": "which model should i use for describing pictures",
	"recycle_bin": "check and see if my recycle bin needs to be emptied",
	"empty_bin": "empty the recycle bin",
	"system_volume": "turn down my system volume",
	"window": "switch to firefox",
	"files": "what is in my downloads folder",
	"computer_info": "how much disk space do i have left",
	"set_control": "in this dialog, turn on my nvidia gpu for this program",
	"go_to_control": "put me on page two of the advanced dialog, in the proxy",
	# PowerShell with the user's final say, and VisionClaw's abilities (docs/skillschain.md, Phase 3).
	"ps_look": "find the lines that mention budget in my notes folder",
	"run_powershell": "zip up my recipes folder into recipes.zip",
	"ps_script": "run this powershell: get-date",
	# A script written for something no ability does, one piece at a time, and tried again where it fails (Phase 4).
	"ps_write": "write a powershell command that lists the files in my downloads folder that are older than a year",
	"ps_history": "what powershell did you run",
	"ps_forget": "forget the powershell history",
	"ps_keep": "keep that last powershell script and call it folder sizes",
	"ability_info": "what can you do with powershell",
	# Tools that can be downloaded, always after a question (Phase 5).
	"tools_info": "what tools did you download",
	"get_tool": "download grep",
	"remove_tool": "remove grep",
	# Native helpers, the last resort, always after a question (Phase 8b).
	"native_look": "use the native helper on this window",
	"native_info": "what native helpers do you have",
	"native_remove": "remove the uia tree helper",
	"native_build": "write a native helper that lists the buttons without a name",
	# Goose, the AI agent for programs (docs/PLAN-goose.md).
	"goose_setup": "set up goose",
	"goose_info": "is goose installed",
	"goose_update": "update goose",
	"goose_remove": "remove goose",
	"goose_open": "open goose",
	"goose_project": "start a coding project called garden",
	"goose_task": "ask goose to write a dice game",
	"goose_changes": "what did goose change",
	"goose_run": "run my garden program",
	"goose_test": "test my garden program",
	"take_apart": "decompile notes.exe",
	# The command line, whatever the tool, and plain talk (claw/cmdline.py, claw/talk.py).
	"command_line": "use ffmpeg to turn interview.wav into an mp3",
	"command_help": "how do i list my devices with adb",
	"just_talk": "tell me a joke",
	"goose_hints": "which hints does goose have",
	"goose_hint": "tell goose to always use metric units",
	"goose_undo": "undo what goose did",
	"goose_keep": "keep what goose did",
	"goose_publish": "publish my garden project to github",
	"file_task": "create a folder called taxes in my documents",
	"pick_date": "pick 14 march 2027 in this calendar",
	"classic_speech": "set classicspeech to advanced",
	"jaws_help": "what is jaws's insert+f7 in nvda",
	"work_through": "i'm stuck, i want to attach a file to this email",
	"work_out": "make the long lines fold at the edge of this window",
	"own_voice": "customise visionclaw's voice",
	"voice_info": "can i ask you by voice",
	"get_voice": "download the speech model",
	"remove_voice": "delete the speech model",
	"power": "shut down the computer",
	# The ten things that used to need sighted help (docs/PLAN-ten-scenarios.md).
	"look_picture": "what does the latest picture in this chat say",
	"fill_blank": "click the line next to full name and type my name",
	"step_through": "click next until the installation starts",
	"format_document": "format this document in apa style",
	"check_layout": "does my resume fit on one page",
	"human_check": "click the verify you are human box",
	"pick_option": "select the dark blue colour option",
	"pick_seat": "find a free window seat near the front",
	# Chains of skills (docs/skillschain.md, Phase 7): which there are and what one does, one made in words, one
	# turned off, on or deleted. Running a chain is no kind of request of its own.
	"chain_info": "what chains do you have",
	"add_chain": "make a chain that checks the recycle bin, then reads the system tray",
	"manage_chain": "turn off the chain tidy a folder",
	# What VisionClaw learned by itself (docs/skillschain.md, Phase 7b): seeing it, undoing it, how much, where never,
	# its learned skills, and what it used for an answer.
	"learned_info": "what did you learn",
	"undo_learning": "forget what you learned about",
	"learn_level": "stop learning by yourself",
	"never_learn": "never learn in this program",
	"learned_skills": "show learned skills",
	"recall_explain": "what did you use for that",
	"program_access": "learn this window too",
	# How a window is laid out, learned quick or deep (windowlearntools.py, claw/windowlearn.py).
	"learn_layout": "how is this window laid out",
	"fix_program": "make every window of this program accessible",
	# The engine that runs the models, llama.cpp, kept up to date, and FFmpeg for it (engineupdate.py, claw/engines.py).
	"engine_info": "which engine do you use",
	"update_engine": "update the engine",
	"engine_back": "switch back to the older engine",
	"get_ffmpeg": "get ffmpeg for video",
	"remove_engine": "remove the old engines",
	"tune_engine": "tune the engine",
	# The Janas-LLM engine and the set-up of Qwen 4 (janasupdate.py, claw/janas.py, bestfit.py).
	"janas_info": "is the janas engine here",
	"get_janas": "get the janas engine",
	"use_janas": "switch to janas",
	"use_llama": "use llama.cpp again",
	"calibrate_janas": "calibrate janas",
	"remove_janas": "remove janas",
	"best_fit": "set up qwen 4 for this computer",
}


def plain(text):
	"""A help file as plain lower-case words: no tags, no Markdown marks, one space between words."""
	text = re.sub(r"<[^>]+>", " ", text)
	text = html.unescape(text)
	text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
	text = re.sub(r"\*\*|\*|`", "", text)
	return re.sub(r"\s+", " ", text).lower()


def read(path):
	with open(path, encoding="utf-8") as f:
		return f.read()


def section(text, heading):
	"""The part of readme.html under the heading (of level 2, 3 or 4) that begins with heading, up to the next heading
	of the same or a higher level, as plain words with their case kept."""
	found = re.search(r"<h([2-4])[^>]*>" + re.escape(heading) + r".*?</h\1>", text, re.S)
	assert found, f"readme.html has no part {heading!r}"
	rest = text[found.end():]
	end = re.search(r"<h[1-%d][ >]|</body>" % int(found.group(1)), rest)
	body = rest[:end.start()] if end else rest
	return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))


def settingLabels():
	"""Every label of VisionClaw's settings panel, as the user hears it, without its accelerator and what is in
	brackets."""
	source = read(os.path.join(PLUGIN, "settings.py"))
	labels = re.findall(r"(?:addLabeledControl|checkbox)\(\s*(?:#[^\n]*\n\s*)*_\(\s*\"([^\"]+)\"", source)
	labels += re.findall(r"label=_\(\s*\"([^\"]+)\"", source)
	result = []
	for label in labels:
		label = label.replace("&", "")
		label = re.split(r"\s*\(|\.\.\.|\. ", label)[0].strip().rstrip(":").strip()
		if label:
			result.append(label)
	return result


import write_help_html  # noqa: E402

htmlText = read(write_help.HTML)
readmeText = read(write_help.README)
files = {"readme.html": plain(htmlText), "README.md": plain(readmeText)}

# README.md is the one document: the add-on's help page is written from it (tools/write_help_html.py), so that the two
# have the same parts in the same order.
assert write_help_html.wanted() == htmlText, "addon/doc/en/readme.html is not what README.md gives. Run python tools/write_help_html.py."

# The help is a user guide, not a brochure (the add-on store's reviewer rejected a README that read like one, 2026-11-25):
# nothing that sells, no countdown, and no exclamation marks.
for words in ("powerful", "amazing", "outdo", "outdoes", "supercharge", "effortless", "revolution", "game-changing",
		"cutting-edge", "ten things that used to", "more than jaws", "than any other", "state of the art"):
	for name, text in files.items():
		assert words not in text, f"{name} reads like a brochure: it says {words!r}"
for name, text in files.items():
	assert "!" not in re.sub(r"<!--.*?-->", "", text), f"{name} has an exclamation mark"
assert not re.search(r"^#{2,4} +\d+\. ", readmeText, re.M), "a heading of README.md is numbered like a countdown"

# What is new: the part written from the changelog, for the version in the manifest.
problems = write_help.stale()
assert not problems, " ".join(problems) + ". Run python tools/write_help.py."
current = write_help.version()
newest = write_help.sections()[0]
assert newest[0] == current, f"the changelog's newest part is for {newest[0]}, the manifest says {current}"
assert newest[1], f"the changelog says nothing new for {current}"
for name, text in files.items():
	assert f"what is new in {current}" in text, name
	assert f"visionclaw {current}" in text, name
	for kind, words in newest[1]:
		assert plain(words)[:80] in text, (name, words[:80])
# The part is written fresh from a made-up changelog, so a new version is put in by the tool alone.
made = 'version = 9.1.0\nchangelog = """X\nNew in 9.1.0:\n* A & B "here".\nStated plainly: C.\nNew in 9.0.0:\n* D.\nIn 8.0.0:\n* E.\n"""'
block = write_help.htmlNews(made)
assert "VisionClaw 9.1.0" in block and "What is new in 9.1.0" in block and "What was new in 9.0.0" in block, block
assert "<li>A &amp; B \"here\".</li>" in block and "<p>Stated plainly: C.</p>" in block and "8.0.0" not in block, block
block = write_help.markdownNews(made)
assert "## What is new in 9.1.0" in block and "- A & B \"here\"." in block and "8.0.0" not in block, block
assert write_help.replaced("a" + write_help.NEWS_START + "old" + write_help.NEWS_END + "b", "new") == "anewb"
assert write_help.replaced("no markers", "new") is None
# Nothing in the help may still say an old version is the one it is for.
for name, text in files.items():
	for old in re.findall(r"this is version (\d+(?:\.\d+)+)|status: version (\d+(?:\.\d+)+)", text):
		number = old[0] or old[1]
		assert number == current, f"{name} says it is version {number}"

# Every key VisionClaw gives NVDA.
keys = sorted(set(re.findall(r'gesture="kb:NVDA\+alt\+(\w)"', read(os.path.join(PLUGIN, "__init__.py")))))
assert len(keys) >= 17, keys
for key in keys:
	for name, text in files.items():
		assert f"nvda+alt+{key}" in text, (name, key)
# The read-only box "How to use VisionClaw" in the models window names every key too.
usage = re.search(r"\nUSAGE = _\((.*?)\n\)", read(os.path.join(PLUGIN, "dialogs.py")), re.S)
assert usage, "USAGE was not found in dialogs.py"
usage = usage.group(1).lower()
for key in keys:
	assert f"nvda+alt+{key}" in usage, f"the models window's How to use VisionClaw does not name NVDA+Alt+{key.upper()}"
# The commands without a key are named there, with where a key is given.
assert "input gestures" in usage and "own voice" in usage and "remembers" in usage, usage


def letters(table, extra=()):
	"""The letter keys of a mode, upper case, as the help names them."""
	found = set()
	for gesture in table:
		if gesture in extra:
			continue
		key = gesture.split(":", 1)[1].split("+")[-1]
		if len(key) == 1 and key.isalpha():
			found.add(key.upper())
	return found


def named(part, letter):
	return re.search(r"(?<![\w+])" + letter + r"(?![\w'])", part)


pointerPart = section(htmlText, "Working the mouse from the keyboard")
for letter in letters(pointer.KEYS, pointer.EXTRA_KEYS):
	assert named(pointerPart, letter), f"pointer mode's key {letter} is not in the help"
dialPart = section(htmlText, "Dials, knobs and sliders")
for letter in letters(dragcontrol.KEYS, dragcontrol.EXTRA_KEYS):
	assert named(dialPart, letter), f"the key {letter} of a held dial is not in the help"
overlayKeys = re.findall(r'"(kb:[^"]+)":\s*"\w+"', read(os.path.join(PLUGIN, "overlay.py")))
assert "kb:g" in overlayKeys and "kb:h" in overlayKeys, overlayKeys
overlayPart = section(htmlText, "Programs and games NVDA cannot read")
for letter in letters(overlayKeys):
	assert named(overlayPart, letter), f"the overlay's key {letter} is not in the help"

# Every setting, by its own label.
labels = settingLabels()
assert len(labels) >= 30, labels
for label in labels:
	for name, text in files.items():
		assert plain(label) in text, (name, label)

# Every kind of request.
missing = sorted(set(planner.RECIPES) - set(HELP))
assert not missing, f"these kinds of request have no words in HELP: {missing}"
assert not set(HELP) - set(planner.RECIPES), sorted(set(HELP) - set(planner.RECIPES))
for recipe, words in HELP.items():
	for name, text in files.items():
		assert words in text, f"{name} does not explain {recipe}: no {words!r}"

# Where a skill applies (docs/skillschain.md, Phase 6): both files explain it, name every view of the skills window
# by its own label, and say the words that ask for the skills by place.
viewLabels = re.findall(r'_\("([^"]+)"\)\),', read(os.path.join(PLUGIN, "skillsui.py")).split("def views():", 1)[1].split("def hereSaid", 1)[0])
# The last view shows the chains of steps (Phase 7), read there and turned off or on.
assert len(viewLabels) == 13 and viewLabels[0] == "All skills" and viewLabels[-3:] == [
	"PowerShell abilities, by kind of job", "Chains of steps", "Learned by VisionClaw itself"], viewLabels
for name, text in files.items():
	assert plain("Where a skill applies") in text, name
	for label in viewLabels:
		assert plain(label) in text, f"{name} does not name the view {label!r} of the skills window"
	for words in ("which skills work in browsers", "which skills are for combo boxes", "which skills work here",
			"list the skills by type", "which skills need a tool", "only in Notepad", "SKILLS-BY-SCOPE.md", "apptypes.md",
			"needs setup"):
		assert plain(words) in text, f"{name} does not say: {words}"

# The use cases of Phase 8 (docs/skillschain.md, Part 08): both files give the words that ask for each, name the
# chains made for them, and say where what VisionClaw learned by itself is read.
for words in ("show file extensions", "turn on dark mode", "is dark mode on", "open report.txt with notepad", "force close",
		"what controls does Windows itself report", "ask Windows about NVDA itself", "check the syntax of", "how big are your own log files",
		"Change a Windows setting safely", "Look at NVDA inside and out", "check my add-on code in", "Learned by VisionClaw itself",
		"Instructions VisionClaw learned by itself", "A question never changes anything"):
	for name, text in files.items():
		assert plain(words) in text, (name, words)

print("OK")
