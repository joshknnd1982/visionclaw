# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what it learned by itself, as the user meets it (claw/curator.py, claw/learnrules.py, claw/recall.py;
# docs/skillschain.md, Part 11): seeing it, undoing it, forbidding it, and choosing how much is learned, all in
# words from the Ask VisionClaw window. The owner said on 2026-11-20: "visionclaw must be able to write and recall
# memories, prompts, skills, scratchpad info automatically with minimal user intervention when and where appropriate."
#
# What is here, beside the tools: where the user is, as the plain facts the gate needs (placeNow), read from the
# running NVDA and from Windows each time; the curator and the recall facade made and handed what they work with
# (startUp, wire); and how "undo that" takes away exactly what was learned (undoLearned).
#
# What was read, and where:
# - Whether NVDA's screen curtain is on: curtain.isOn(), which this add-on has for taking pictures under the curtain.
#   For NVDA 2026 it reads screenCurtain.screenCurtain.enabled; the module-level object is None until NVDA made it
#   (NVDA's source, tag release-2026.3.1, source/screenCurtain/__init__.py and _screenCurtain.py, read on
#   2026-11-20, and the names in the installed NVDA's library.zip the same day). Read it again for a newer NVDA.
# - A password field: NVDA's state PROTECTED on the object that has the focus (controlTypes.State, as listed in
#   tests/nvda_objects.json, which was written from NVDA 2026.3.1's source).
# - A remote session: GetSystemMetrics(SM_REMOTESESSION), 0x1000: nonzero where the calling process is in a Remote
#   Desktop Services client session (Microsoft Learn, "GetSystemMetrics function (winuser.h)", read on 2026-11-20).
#   Microsoft's page "Detecting the Remote Desktop Services environment" says that a session with RemoteFX vGPU may
#   be reported as a local one; the programs that show another computer are told by their names besides
#   (claw/learnrules.py), and the user's own list is there for what both miss.
# - A browser's private window is told by words of its title (claw/learnrules.py); nothing of the browser is asked.
# Every tool reads what is asked from the user's own words by plain code (learnrules.wish); no model fills in a form.
# None of this has run inside NVDA yet.

import ctypes
import os

import addonHandler
import api
import config
import controlTypes

from . import asktools, curtain, guidetools, scratchtools, webtools
from .claw import changes, curator as curatorModule, debuglog, learned, learnrules, policy, prompts, recall
from .claw import host
from .claw.tools import FILE, STATE, VERBATIM, ToolError

addonHandler.initTranslation()

SM_REMOTESESSION = 0x1000


def _safe(read, default=None):
	try:
		return read()
	except Exception:
		return default


def placeNow(plugin):
	"""Where the user is, as plain facts for the gate (learnrules.privateReason): the program, the title of its
	window, a web page's address, the kinds of program it is, and whether the screen curtain is on, the focus is in
	a password field, the session is a remote one, and the window is one of VisionClaw's own. A fact that cannot be
	read is left out, and then counts as not so. Main thread."""
	found = {}
	now = _safe(asktools.programNow, {}) or {}
	app = str(now.get("app") or "").lower()
	if app and app != "unknown":
		found["app"] = app
	title = _safe(lambda: api.getForegroundObject().name, "") or ""
	if title:
		found["title"] = str(title)
	page = _safe(webtools.page)
	if page is not None:
		found["web"] = True
		address = _safe(lambda: webtools.address(page), "") or ""
		if address:
			found["url"] = address
	focus = _safe(api.getFocusObject)
	if focus is not None and _safe(lambda: controlTypes.State.PROTECTED in focus.states, False):
		found["protected"] = True
	# NVDA's own answer is True or False (ScreenCurtain.enabled is a bool): only a plain True counts.
	if _safe(curtain.isOn, False) is True:
		found["curtain"] = True
	if not host.LINUX and _safe(lambda: bool(ctypes.windll.user32.GetSystemMetrics(SM_REMOTESESSION)), False):
		found["remote"] = True
	if _safe(guidetools.ownWindow, False):
		found["own"] = True
	table = getattr(plugin, "appTypes", None)
	if app and table is not None:
		from .claw import scope
		kinds = _safe(lambda: scope.types(app, {"web": bool(found.get("web"))}, table), None)
		if kinds:
			found["kinds"] = tuple(kinds)
	return found


def startUp(plugin, dataDir):
	"""The curator for the data folder, with nothing read or written yet (before the tools are made)."""
	plugin.curator = curatorModule.Curator(dataDir)
	return plugin.curator


def wire(plugin, onMain):
	"""Hand the curator and the recall facade what they work with, once the tools and the orchestrator are made."""
	cur = plugin.curator
	orchestrator = plugin.orchestrator
	cur.memories, cur.pads, cur.skills, cur.chains = plugin.memories, plugin.pads, plugin.skills, plugin.chains
	cur.changes, cur.lessons, cur.registry = plugin.changes, plugin.memory, orchestrator.registry
	cur.level = lambda: config.conf["visionClaw"]["learnLevel"]
	cur.place = lambda: onMain(lambda: placeNow(plugin))
	cur.small = orchestrator._smallLead
	cur.own = prompts.own
	orchestrator.curator = cur
	orchestrator.recall = recall.Recall(plugin.memories, plugin.pads, plugin.memory, cur)
	# The learned instructions for answers: a third layer of the prompts, below the user's own instructions.
	prompts.setLearned(cur.promptLines)
	# The spellings learned of the user's own: a layer of the grammar below the user's own words (claw/spelling.py).
	if getattr(plugin, "understanding", None) is not None:
		plugin.understanding.learned = cur.spellings
	plugin.undoers[changes.LEARN] = undoLearned


def undoLearned(plugin, change, confirm):
	"""Take away what VisionClaw wrote down by itself (registered in plugin.undoers for claw/changes.LEARN): exactly
	the thing the recorded change names. confirm raises where the user says no."""
	cur = getattr(plugin, "curator", None)
	if cur is None:
		raise ToolError("The part of VisionClaw that learns by itself is not ready, so nothing was taken away.")
	# Translators: Asked before something VisionClaw wrote down by itself is taken away again. {text} is what it wrote.
	confirm(_("Forget this, which VisionClaw wrote down by itself? {text}").format(text=change.get("text") or change.get("newShown") or ""))
	said = cur.undo(change.get("id") or "")
	plugin.changes.markUndone(change)
	return said


def register(plugin, add, text, onMain, confirm, mustAgree):
	"""The tools for what VisionClaw learned by itself. add, text, onMain, confirm and mustAgree are the helpers of
	nvdatools.build."""

	def cur():
		found = getattr(plugin, "curator", None)
		if found is None:
			raise ToolError("The part of VisionClaw that learns by itself is not ready.")
		return found

	asked = text("what the user asked for, in their own words", maxLength=400, auto=True)

	def learnedInfo(task, asked):
		wished = learnrules.wish(asked) or {"do": learnrules.INFO, "about": "", "today": False}
		low = str(asked or "").lower()
		if "inbox" in low or ("open" in low and "list" in low):
			cur().writeInbox()
			path = os.path.join(cur().folder, learned.INBOX_FILE)
			try:
				host.startfile(path)
			except OSError as e:
				raise ToolError(f"The file could not be opened ({e}). It is {path}.")
			return f"The list of what VisionClaw learned by itself is open. It is the file {path}."
		return cur().infoText(wished.get("about", ""), bool(wished.get("today")))

	add("learned_info",
		"say what VisionClaw learned by itself: memories from what the user did, instructions for its answers, skills "
		"and chains it kept, and lines it wrote down; or open the file that lists all of it",
		learnedInfo, {"asked": asked}, looks=True, title="Looking at what was learned", tell=VERBATIM)

	def undoLearning(task, asked):
		wished = learnrules.wish(asked)
		if wished is None or wished["do"] != learnrules.UNDO:
			raise ToolError("Say what to forget: forget what you learned about, and a word of it; or: forget everything you learned by yourself.")
		action = wished["action"]
		if action == "wrong":
			said = cur().wrong()
			if not said:
				raise ToolError("VisionClaw did not just tell you that it noticed something, so it does not know what is wrong. "
					"To hear what it learned, say: what did you learn.")
			return said
		if action == "tidy":
			return cur().tidy() or "Nothing needed tidying: nothing is double, and nothing is over what is kept."
		if action == "all":
			count = len(cur().journal.all())
			if not count and not cur().lines.all():
				return "VisionClaw has learned nothing by itself, so there is nothing to forget."
			# Translators: Asked before everything VisionClaw wrote down by itself is deleted. {count} is how many things.
			mustAgree(_(
				"Forget everything VisionClaw learned by itself? That is {count} things: memories it wrote from what you did, "
				"instructions for its answers, skills and chains it kept, and lines it wrote down by itself. What you asked "
				"it to remember, and your own skills, chains and scratchpad lines, stay. This cannot be undone.").format(count=count))
			gone = cur().forgetAll()
			if cur().stuck:
				# Looked at again afterwards: what is still where it was written is not said to be forgotten.
				return (f"VisionClaw forgot {gone} of the {count} things it had learned by itself. "
					+ cur()._stuckText(cur().stuck))
			return (f"VisionClaw forgot everything it had learned by itself: {gone} thing{'' if gone == 1 else 's'}. What you asked it to "
				"remember is still there. It goes on learning by itself; to stop that, say: stop learning by yourself.")
		if action == "about":
			items = cur().about(wished["about"])
			if not items:
				raise ToolError(f"VisionClaw learned nothing by itself about {wished['about']}. To hear what it learned, say: what did you learn.")
		else:
			last = cur().last()
			if last is None:
				return "VisionClaw has learned nothing by itself, so there is nothing to forget."
			items = [last]
		listed = "\n".join(learned.itemText(item, short=True) for item in items)
		# Translators: Asked before things VisionClaw wrote down by itself are forgotten. {listed}: one to a line.
		confirm(_("Forget this, which VisionClaw wrote down by itself?\n{listed}").format(listed=listed))
		gone = cur().forget(items)
		if cur().stuck:
			# Looked at again afterwards: what is still where it was written is not said to be forgotten.
			return ((f"VisionClaw forgot {gone} of the {len(items)} things. " if gone else "") + cur()._stuckText(cur().stuck))
		return ("VisionClaw forgot " + ("this" if len(items) == 1 else f"these {len(items)} things") + ", which it had written by itself:\n"
			+ listed + "\nIf it was wrong and should never be written again, say that is wrong right after VisionClaw tells you what it noticed.")

	add("undo_learning",
		"forget something VisionClaw learned by itself, all of it, or what it just said it noticed because that is wrong; "
		"or tidy what it learned", undoLearning, {"asked": asked}, changes=True, title="Forgetting what was learned", tell=VERBATIM, readback=FILE)

	def learnLevel(task, asked):
		wished = learnrules.wish(asked)
		if wished is None or wished["do"] != learnrules.LEVEL:
			raise ToolError("Say how much VisionClaw may learn by itself: learn quietly, ask me before you learn, stop learning by yourself, "
				"or learn by yourself and tell me.")
		level = wished["level"]
		if not level:
			return cur().levelText()
		now = cur().levelNow()
		if level == now:
			return f"That is how it is set already: {learnrules.LEVEL_NAMES[now]}."
		# Translators: Asked before the setting for how much VisionClaw learns by itself is changed. {new}: the new choice.
		confirm(_("Change how much VisionClaw learns by itself to this? {new}").format(new=learnrules.LEVEL_NAMES[level]))
		config.conf["visionClaw"]["learnLevel"] = level
		debuglog.log("learning", f"The user changed how much is learned by itself from {now} to {level}.")
		# Looked at again: the level as the curator reads it when it decides what to learn.
		reads = cur().levelNow()
		if reads != level:
			raise ToolError(f"The setting was changed, but when it was read again VisionClaw still learns by this level: "
				f"{learnrules.LEVEL_NAMES.get(reads, reads)}. It is in VisionClaw's settings, under How much VisionClaw learns by itself.")
		return (f"How much VisionClaw learns by itself is now: {learnrules.LEVEL_NAMES[level]}. What it learned so far is kept; "
			"to hear it, say: what did you learn. It is also in VisionClaw's settings, under How much VisionClaw learns by itself.")

	add("learn_level",
		"say or change how much VisionClaw learns by itself: off, ask first, automatic and tell me, or quiet",
		learnLevel, {"asked": asked}, changes=True, title="How much is learned", tell=VERBATIM, readback=STATE)

	def here():
		"""What this place is called on the list: a web site's own name on a web page, else the program's file name."""
		place = onMain(lambda: placeNow(plugin))
		if place.get("web"):
			site = onMain(scratchtools.subjectNow)
			if site and "." in site:
				return site.lower()
		return place.get("app", "")

	def neverLearn(task, asked):
		wished = learnrules.wish(asked)
		if wished is None or wished["do"] != learnrules.NEVER:
			raise ToolError("Say where or about what VisionClaw should never learn: never learn in this program; or: never remember "
				"anything about, and the subject.")
		never = cur().never
		action = wished["action"]

		def onList():
			"""Looked at again: the programs and subjects on the user's list, read from its file on the disk."""
			again = learnrules.Never(never.folder)
			return again.programs() + again.subjects()

		def notListed(where):
			return (f"When your list was read again, {where} was not on it, so VisionClaw may still learn there. The list is the "
				f"file {never.path}.")
		if action == "list":
			return never.text() or ("You have not forbidden any place or subject. VisionClaw itself never learns in password fields "
				"and password managers, banking and payment places, private browsing, health, tax, government, legal and insurance "
				"places, remote sessions, sign-in and account pages, or while the screen curtain is on.")
		where = here() if wished.get("here") else wished.get("what", "")
		if not where:
			raise ToolError("VisionClaw could not tell which program or website this is, so nothing was changed. Say its name.")
		if action == "allow":
			gone = never.allow("Programs and websites", where) or never.allow("Subjects", where)
			if gone and where.lower() in onList():
				raise ToolError(f"{where} was taken off your list, but when the list was read again it was still there. The list "
					f"is the file {never.path}.")
			return (f"VisionClaw may learn in {where} again." if gone else f"{where} was not on your list, so nothing was changed.")
		if action == "subject":
			# Translators: Asked before a subject is put on the list of what VisionClaw never learns about. {what}: the subject.
			confirm(_("Never write anything down by itself that is about {what}?").format(what=where))
			never.addSubject(where)
			if where.lower() not in onList():
				raise ToolError(notListed(where))
			return (f"VisionClaw will not write anything down by itself that is about {where}. What it learned about it before is still "
				f"there; to forget that, say: forget what you learned about {where}. To allow it again, say: you may learn about {where} again.")
		# Translators: Asked before a program or website is put on the list of where VisionClaw never learns. {where}: its name.
		confirm(_("Never learn anything by itself in {where}, and never use there what was learned elsewhere?").format(where=where))
		never.addProgram(where)
		if where.lower() not in onList():
			raise ToolError(notListed(where))
		return (f"VisionClaw will not learn anything by itself in {where}, and will not use there what it learned elsewhere. "
			f"To allow it again, say: you may learn in {where} again.")

	add("never_learn",
		"forbid VisionClaw to learn by itself in a program or website, or about a subject; allow it again; or say what is forbidden",
		neverLearn, {"asked": asked}, changes=True, title="Where nothing is learned", tell=VERBATIM, readback=FILE)

	def learnedSkills(task, asked):
		wished = learnrules.wish(asked) or {"do": learnrules.SKILLS, "action": "list", "kind": "skill", "name": ""}
		kind = learned.CHAIN if wished.get("kind") == "chain" else learned.SKILL
		library = plugin.chains if kind == learned.CHAIN else plugin.skills
		if wished.get("action", "list") == "list":
			return cur().learnedText(kind)
		things = library.learned()
		if not things:
			raise ToolError(f"VisionClaw has learned no {kind}s by itself.")
		name = " ".join(str(wished.get("name") or "").lower().split())
		found = None
		if name:
			wanted = learnrules.words(name)
			found = next((thing for thing in things if wanted and wanted <= learnrules.words(thing.name + " " + " ".join(thing.said))), None)
		if found is None:
			# "That skill": the one learned last.
			item = cur().journal.find(kind=kind)
			found = next((thing for thing in things if item is not None and thing.slug == item.get("ident")), things[-1] if len(things) == 1 else None)
		if found is None:
			raise ToolError(f"Say which learned {kind} you mean, with a few of its words. To hear them, say: show learned {kind}s.")
		words = "; ".join(found.said) or found.name
		action = wished["action"]
		item = cur().journal.find(kind=kind, ident=found.slug)
		if action == "keep":
			# Translators: Asked before a learned skill or chain becomes the user's own. {kind}: skill or chain. {words}: its words.
			confirm(_("Make the learned {kind} for \"{words}\" your own? It is then started by those words like your other {kind}s, "
				"and VisionClaw no longer sets it aside by itself.").format(kind=kind, words=words))
			saved = library.keepLearned(found.slug)
			# Looked at again: the user's copy is on the disk, and the learned one is gone from it.
			if not os.path.isfile(saved.path or "") or library.getLearned(found.slug) is not None:
				raise ToolError(f"When the {kind}s were read again from the disk, the learned {kind} was not made your own: "
					f"{'your copy is there, and the learned one is still there too' if os.path.isfile(saved.path or '') else 'your copy is not there'}.")
			if item is not None:
				cur().journal.remove(item["id"])
				cur().writeInbox()
			return f"The {kind} is yours now, called {saved.name}. It is in your {kind}s folder, and you can change or delete it there."
		if action in ("off", "on"):
			# Looked at again: the file of what is turned off is read from the disk.
			if library.setLearnedOn(found.slug, action == "on") is False:
				raise ToolError(f"The learned {kind} for \"{words}\" was to be turned {action}, but when the file of what is "
					"turned off was read again it did not say so.")
			return f"The learned {kind} for \"{words}\" is {'on' if action == 'on' else 'off: it is not used'}."
		# Translators: Asked before a learned skill or chain is deleted. {kind}: skill or chain. {words}: its words.
		confirm(_("Delete the learned {kind} for \"{words}\"?").format(kind=kind, words=words))
		if item is not None:
			cur().forget([item])
		else:
			library.removeLearned(found.slug)
		# Looked at again: the learned folder is read from the disk.
		if library.getLearned(found.slug) is not None:
			raise ToolError(f"When the learned {kind}s were read again, the one for \"{words}\" was still there, so it was not "
				"deleted. A program may have its file open.")
		return f"The learned {kind} for \"{words}\" was deleted. Those words are planned again as any other request."

	add("learned_skills",
		"say which skills or chains VisionClaw learned by itself, make one the user's own, turn one off or on, or delete one",
		learnedSkills, {"asked": asked}, changes=True, title="Looking at the learned skills", tell=VERBATIM, readback=FILE)

	def recallExplain(task, asked):
		facade = getattr(plugin.orchestrator, "recall", None)
		if facade is None:
			raise ToolError("The part of VisionClaw that keeps track of what it used is not ready.")
		try:
			one = bool(policy.isOneModel(plugin.runtime))
		except Exception:
			one = False
		return facade.explainText(one)

	add("recall_explain",
		"say what VisionClaw used for its last answer of what it remembers, wrote down or learned",
		recallExplain, {"asked": asked}, looks=True, title="Looking at what was used", tell=VERBATIM)
