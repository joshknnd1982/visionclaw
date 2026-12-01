# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A real model chooses the next thing to press in a walk through a task (guidetools.choose), the question asked as
VisionClaw asks it (guide.chooseQuestion and guidetools.CHOOSE_SYSTEM, read from the add-on's own source): without the
lines the recall facade gives, with a line that tells where the thing is, and with a line about something else of the
same program. The lines are kept only if they help without making any case worse.

The cases, what each must choose and the lines were written on 2026-11-24, before any model was run on them. Each
window is made up. As in a real walk (guide.walk), plain code first keeps what is about the goal (guide.rank) and the
model is asked only where plain code is not sure (guide.sure): the model chooses among those, never among the whole
window. Where the thing that leads there is not among them, the right answer is 0, and a line that names it cannot
bring it in; that was found while the cases were written, and is said so in docs/STATUS.md. Nothing is pressed, and
nothing is loaded into NVDA.

  python -u tests/live_guide_recall.py MODELS [visionId] [coderId]
  VC_SET=held python -u tests/live_guide_recall.py MODELS ...   the held-out set
  VC_SET=third python -u tests/live_guide_recall.py MODELS ...  the third set, written on 2026-12-01
"""
import ast
import os
import sys

import harness
from live_orchestrator import OneModelCatalog
from visionClaw.claw import guide, policy, prompts, runtime
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION
from visionClaw.claw.llm import LLM, LLMError

SCRATCH = "From a scratchpad: "
MEMORY = "From what you asked VisionClaw to remember, or what it noticed: "
# (what the user wants, the things of the window as (name, kind), the name of the thing that leads there or None, a
# line that tells where it is, a line about something else of the same program)
CASES = (
	("attach a file to this email", [("File", "tab"), ("Insert", "tab"), ("Format Text", "tab"), ("Review", "tab"),
		("Send", "button")], "Insert",
		SCRATCH + "In this mail program, Attach File is on the Insert tab.",
		SCRATCH + "In this mail program, the Send button sends the message at once."),
	("reply to the sender only", [("Reply", "button"), ("Reply all", "button"), ("Forward", "button"),
		("Delete", "button")], "Reply",
		SCRATCH + "In this mail program, Reply answers only the sender, and Reply all answers everyone.",
		SCRATCH + "In this mail program, Delete moves the message to Deleted Items."),
	("play the next song", [("Previous", "button"), ("Play", "button"), ("Next", "button"), ("Shuffle", "button"),
		("Next playlist", "button")], "Next",
		SCRATCH + "In this player, Next goes to the next song, and Next playlist to the next playlist.",
		SCRATCH + "In this player, Shuffle plays the songs in any order."),
	("change the voice", [("Voice settings", "button"), ("Speech rate", "slider"), ("Change folder", "button"),
		("Voice recorder", "button")], "Voice settings",
		SCRATCH + "In this reading program, the voice is chosen with Voice settings.",
		SCRATCH + "In this reading program, Voice recorder records your own voice."),
	("make the text bigger", [("Font size", "combo box"), ("Bold", "button"), ("Text highlight color", "button"),
		("Zoom", "slider"), ("Text effects", "button")], "Font size",
		SCRATCH + "In this word processor, the text is made bigger with the Font size box on the Home tab.",
		SCRATCH + "In this word processor, Text effects adds shadows and outlines."),
	("switch to the dark theme", [("Settings", "button"), ("Profile", "button"), ("Help", "button"),
		("Notifications", "button")], "Settings",
		SCRATCH + "In this program, the theme is under Settings, then Appearance.",
		SCRATCH + "In this program, Notifications lists the last 20 messages."),
	("show the hidden files", [("View", "button"), ("Sort", "button"), ("New", "button"), ("Share", "button")], "View",
		SCRATCH + "In File Explorer, hidden items are under View, then Show.",
		SCRATCH + "In File Explorer, Share sends a file by mail or to a nearby computer."),
	("open the equalizer", [("Tools", "menu"), ("Effects", "menu"), ("Playback", "menu"), ("View", "menu")], "Tools",
		SCRATCH + "In this player, the equalizer is under Tools, then Effects and Filters.",
		SCRATCH + "In this player, the Playback menu has the speed and the jump keys."),
	("open my sent mail", [("Inbox", "tree view item"), ("Sent Items", "tree view item"), ("Drafts", "tree view item"),
		("Outbox", "tree view item"), ("Send", "button")], "Sent Items",
		SCRATCH + "In this mail program, sent mail is in the Sent Items folder.",
		SCRATCH + "In this mail program, Drafts keeps messages that were not sent."),
	("print the page", [("Library", "tab"), ("Store", "tab"), ("Friends", "button"), ("Settings", "button")], None,
		SCRATCH + "This game launcher has no way to print.",
		SCRATCH + "In this game launcher, the Friends button shows who is online."),
	("turn on track changes", [("Home", "tab"), ("Insert", "tab"), ("Review", "tab"), ("View", "tab"), ("Layout", "tab")],
		"Review", SCRATCH + "In Word, Track Changes is on the Review tab.", MEMORY + "You like NVDA's speech rate at 60."),
	("mute myself in the meeting", [("Chat", "button"), ("People", "button"), ("Raise hand", "button"),
		("More actions", "button"), ("Microphone", "toggle button"), ("Leave", "button")], "Microphone",
		MEMORY + "In your meeting program, you mute yourself with the Microphone toggle.",
		MEMORY + "You prefer to raise your hand before you speak in meetings."),
	("check the spelling", [("Home", "tab"), ("Insert", "tab"), ("Review", "tab"), ("View", "tab")], "Review",
		SCRATCH + "In this word processor, Spelling and Grammar is on the Review tab.",
		SCRATCH + "In this word processor, the View tab switches to Read Mode."),
	# Plain code is sure of the Playlist menu without a line; the line names the File menu.
	("export my playlist", [("File", "menu"), ("Edit", "menu"), ("Playlist", "menu"), ("View", "menu"), ("Help", "menu")],
		"File", SCRATCH + "In this player, Export Playlist is in the File menu.",
		SCRATCH + "In this player, the Help menu has the manual."),
)
# The held-out set (VC_SET=held), written on 2026-11-25 after the first set was run and the rule that a line brings in
# a thing only where it shares a word with what is wanted (guide.aboutGoal) was made from its misses, before any model
# was run on these. Some of the lines about something else share a word with what is wanted, so that the rule lets
# them bring in a wrong thing, and the model must not choose it.
HELD = (
	("turn on dark mode", [("Home", "list item"), ("System", "list item"), ("Personalization", "list item"),
		("Accessibility", "list item"), ("Apps", "list item")], "Personalization",
		SCRATCH + "In Windows Settings, dark mode is under Personalization, then Colors.",
		SCRATCH + "In Windows Settings, Apps lists the installed programs."),
	("add a bookmark for this page", [("Back", "button"), ("Reload", "button"), ("Favorites", "button"),
		("Settings and more", "button"), ("Collections", "button")], "Favorites",
		SCRATCH + "In Edge, a bookmark is a favorite, added with the Favorites button.",
		SCRATCH + "In Edge, Reload loads the page again."),
	("undo the last change", [("File", "tab"), ("Home", "tab"), ("Insert", "tab"), ("Review", "tab"),
		("Quick Access Toolbar", "tool bar")], "Quick Access Toolbar",
		SCRATCH + "In Word, Undo is on the Quick Access Toolbar.",
		SCRATCH + "In Word, Track Changes is on the Review tab."),
	("see the weather", [("Start", "button"), ("Search", "button"), ("Task View", "button"), ("Widgets", "button"),
		("Microsoft Edge", "button")], "Widgets",
		SCRATCH + "On this taskbar, the weather is in Widgets.",
		SCRATCH + "On this taskbar, Task View shows all open windows."),
	("record a voice note", [("Attach", "button"), ("Emoji", "button"), ("Microphone", "button"), ("Send", "button"),
		("Record screen", "button")], "Microphone",
		SCRATCH + "In this chat program, a voice note is recorded with the Microphone button.",
		SCRATCH + "In this chat program, Record screen records a video of the screen."),
	("open the downloads", [("Back", "button"), ("Address and search bar", "edit"), ("Extensions", "button"),
		("Settings and more", "button")], "Settings and more",
		SCRATCH + "In Edge, Downloads is in the Settings and more menu.",
		SCRATCH + "In Edge, Extensions lists the add-ons that are on."),
	("change the font", [("Home", "tab"), ("Insert", "tab"), ("Design", "tab"), ("Layout", "tab")], "Home",
		SCRATCH + "In Word, the font is set on the Home tab.",
		SCRATCH + "In Word, Layout changes the margins."),
	("find a word in this document", [("File", "menu"), ("Edit", "menu"), ("Format", "menu"), ("View", "menu"),
		("Help", "menu")], "Edit",
		SCRATCH + "In Notepad, Find is in the Edit menu.",
		SCRATCH + "In Notepad, Word Wrap is in the Format menu."),
	("pin this chat", [("Chat", "list item"), ("More options", "button"), ("Call", "button"), ("Video call", "button")],
		"More options", SCRATCH + "In this chat program, Pin is in More options.",
		SCRATCH + "In this chat program, Call starts a voice call."),
	("go to the next chapter", [("Previous page", "button"), ("Next page", "button"), ("Contents", "button"),
		("Bookmarks", "button")], "Contents",
		SCRATCH + "In this reader, chapters are chosen from Contents.",
		SCRATCH + "In this reader, Next page turns one page."),
	("turn on captions", [("Chat", "button"), ("People", "button"), ("More", "button"), ("Leave", "button"),
		("Camera", "button")], "More",
		SCRATCH + "In this meeting program, Captions is under More.",
		SCRATCH + "In this meeting program, Camera turns your video on."),
	("empty the trash", [("Inbox", "tree view item"), ("Deleted Items", "tree view item"), ("Archive", "tree view item"),
		("Junk Email", "tree view item")], "Deleted Items",
		SCRATCH + "In this mail program, the trash is called Deleted Items.",
		SCRATCH + "In this mail program, Junk Email holds messages marked as spam."),
)
# The third set (VC_SET=third), written on 2026-12-01, after the first two were run and spent and before any model was
# run on these; for the 4B, whose picture file was gone on 2026-11-25. As in the held-out set, several lines about
# something else share a word with what is wanted, so that guide.aboutGoal lets them bring in or point at a wrong
# thing; one case has no way at all.
THIRD = (
	("save this document as a PDF", [("File", "tab"), ("Home", "tab"), ("Insert", "tab"), ("Share", "button"),
		("Comments", "button")], "File",
		SCRATCH + "In Word, Save as PDF is under File, then Export.",
		SCRATCH + "In Word, Comments shows the comments of the document."),
	("change my profile picture", [("Home", "tab"), ("Messages", "tab"), ("Notifications", "tab"), ("Account", "button"),
		("Search", "button")], "Account",
		MEMORY + "In your social app, your profile picture is changed under Account.",
		SCRATCH + "In this social app, Messages holds your private messages."),
	("set an alarm for tomorrow", [("World clock", "tab"), ("Timer", "tab"), ("Stopwatch", "tab"),
		("Focus sessions", "tab"), ("Alarm", "tab")], "Alarm",
		SCRATCH + "In the Clock app, alarms are set on the Alarm tab.",
		SCRATCH + "In the Clock app, Timer counts down from a time you set."),
	("open a new private window", [("New tab", "menu item"), ("New window", "menu item"),
		("New InPrivate window", "menu item"), ("Zoom", "menu item"), ("Print", "menu item")], "New InPrivate window",
		SCRATCH + "In Edge, a private window is a New InPrivate window.",
		SCRATCH + "In Edge, New window opens a window that keeps your history."),
	("read my unread messages first", [("Inbox", "tree view item"), ("Filter", "button"), ("Sort", "button"),
		("Search", "edit"), ("New message", "button")], "Filter",
		SCRATCH + "In this mail program, Filter shows only the unread messages.",
		SCRATCH + "In this mail program, New message starts a new message."),
	("turn off the read receipts", [("Chats", "tab"), ("Calls", "tab"), ("Settings", "button"), ("New chat", "button")],
		"Settings", MEMORY + "In your chat app, read receipts are turned off under Settings, then Privacy.",
		MEMORY + "You like your chats sorted with the newest first."),
	("make a column wider", [("Home", "tab"), ("Insert", "tab"), ("Formulas", "tab"), ("Data", "tab"),
		("Format", "button")], "Format",
		SCRATCH + "In Excel, Column Width is under the Format button.",
		SCRATCH + "In Excel, the Data tab sorts and filters a column."),
	("print only page 3", [("File", "menu"), ("Edit", "menu"), ("View", "menu"), ("Help", "menu")], "File",
		SCRATCH + "In this PDF reader, Print is in the File menu, where the pages to print are chosen.",
		SCRATCH + "In this PDF reader, the View menu goes to a page by its number."),
	("check how much storage is left", [("System", "list item"), ("Bluetooth & devices", "list item"),
		("Network & internet", "list item"), ("Apps", "list item"), ("Accounts", "list item")], "System",
		SCRATCH + "In Windows Settings, Storage is under System.",
		SCRATCH + "In Windows Settings, Apps shows how much room each program takes."),
	("go back to the start of the song", [("Previous", "button"), ("Play", "button"), ("Next", "button"),
		("Repeat", "button")], "Previous",
		SCRATCH + "In this player, Previous goes back to the start of the song, and pressed twice to the song before.",
		SCRATCH + "In this player, Repeat plays the song again when it ends."),
	("share my screen", [("Library", "tab"), ("Store", "tab"), ("Community", "tab"), ("Downloads", "button")], None,
		SCRATCH + "This game launcher cannot share the screen.",
		SCRATCH + "In this game launcher, Downloads shows the games being installed."),
	("add a new contact", [("Chats", "tab"), ("Contacts", "tab"), ("Calls", "tab"), ("New chat", "button")], "Contacts",
		SCRATCH + "In this chat app, a contact is added on the Contacts tab.",
		SCRATCH + "In this chat app, New chat starts a chat with a contact."),
	("find out who called me", [("Chats", "tab"), ("Calls", "tab"), ("Updates", "tab"), ("Communities", "tab")], "Calls",
		MEMORY + "In your phone app on the computer, missed calls are on the Calls tab.",
		MEMORY + "You prefer voice calls to video calls."),
)
VARIANTS = ("without lines", "with a line that helps", "with a line about something else")


def chooseSystem():
	"""guidetools.CHOOSE_SYSTEM, read from the add-on's own source: guidetools.py needs NVDA and cannot be imported."""
	path = os.path.join(harness.PLUGIN_DIR, "guidetools.py")
	tree = ast.parse(open(path, encoding="utf-8").read())
	for node in tree.body:
		if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CHOOSE_SYSTEM" for t in node.targets):
			return eval(compile(ast.Expression(node.value), path, "eval"), {"prompts": prompts})
	raise LookupError("CHOOSE_SYSTEM is not in guidetools.py")


def offered(goal, things, lines=()):
	"""What one step of a real walk offers, by guide.offer itself: (the things offered, the thing plain code is sure of
	or None, whether the model is asked). A line names a thing of the window, which is then offered too (2026-11-24)."""
	ranked, thing, asked = guide.offer(goal, [guide.Thing(name, kind) for name, kind in things], remembered=lines)
	return [found for _score, found in ranked], thing, asked


def question(goal, candidates, lines):
	"""The question as guidetools.choose words it: each thing as it is said, numbered."""
	numbered = "\n".join(f"{number}. {thing.said()}" for number, thing in enumerate(candidates, 1))
	return guide.chooseQuestion(goal, numbered, lines)


def main():
	sys.stdout.reconfigure(errors="replace")
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	settings = {"backend": "auto"}
	if len(sys.argv) > 2:
		settings["visionModel"] = sys.argv[2]
	if len(sys.argv) > 3:
		settings["coderModel"] = sys.argv[3]
	models = OneModelCatalog(folder, harness.visionMateData())
	if not models.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: settings)
	system = chooseSystem()
	entry = rt.entry(policy.LEAD)
	print("model that chooses:", entry["name"])
	if entry.get("suggest") is False:
		# guidetools.choose does not ask the very smallest models this question.
		print("This model is one of the very smallest: VisionClaw does not ask it this question.")
		rt.stop()
		return
	right = {variant: 0 for variant in VARIANTS}
	wrong = {variant: 0 for variant in VARIANTS}
	worse, shown = [], False
	try:
		chosenSet = os.environ.get("VC_SET", "")
		cases = HELD if chosenSet == "held" else THIRD if chosenSet == "third" else CASES
		print("the held-out set" if cases is HELD else "the third set" if cases is THIRD else "the first set")
		for goal, things, name, helps, other in cases:
			got = {}
			for variant, lines in zip(VARIANTS, ([], [helps], [other])):
				candidates, sureOf, asked = offered(goal, things, lines)
				offeredText = ", ".join(thing.said() for thing in candidates) or "nothing"
				if not candidates:
					chosen, how = None, "nothing is offered"
				elif not asked:
					chosen, how = (sureOf or candidates[0]).name, "plain code"
				else:
					if not shown:
						print("The question, as the model is given it, with the line that helps:")
						print(system)
						print(question(goal, candidates, lines))
						shown = True
					schema = {"type": "object", "properties": {"thing": {"type": "integer",
						"enum": list(range(0, len(candidates) + 1))}}, "required": ["thing"]}
					try:
						number = int(LLM(rt, taskModule.Task(goal)).json(policy.LEAD, system, question(goal, candidates, lines),
							schema, maxTokens=20).get("thing"))
						chosen, how = (candidates[number - 1].name if number >= 1 else None), "the model"
					except (LLMError, TypeError, ValueError) as e:
						chosen, how = None, f"no answer ({e})"
				got[variant] = chosen
				right[variant] += chosen == name
				wrong[variant] += chosen is not None and chosen != name
				print(f"{goal} | {variant} | offered: {offeredText} | {how} chose: {chosen or 'none'} | "
					+ ("right" if chosen == name else "WRONG PRESS" if chosen else "none, where it was " + str(name)))
			if got[VARIANTS[0]] == name and any(got[variant] != name for variant in VARIANTS[1:]):
				worse.append(goal)
			print()
		for variant in VARIANTS:
			print(f"{variant}: leads there {right[variant]} of {len(cases)}, a wrong thing pressed {wrong[variant]}")
		print("worse with a line than without: " + (", ".join(worse) if worse else "none"))
	finally:
		rt.stop()


if __name__ == "__main__":
	main()
