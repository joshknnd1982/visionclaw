# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What a key with the Super key, which is the Windows key, does on the Sona desktop (onlinux/deskkeys.py): read from the
desktop's own list, said by plain code, and never pressed when it is only asked about.

  python3 -B linux/tests/test_deskkeys.py

Needs neither Linda nor Linux. In Linda itself: test_visionclaw_tools.py, and with a model test_visionclaw_model.py.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tests"))
import harness  # noqa: E402,F401 - it makes the package visionClaw
from visionClaw.claw import chatdo, host, lookup, orchestrator, planner, policy, tools  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402

host.LINUX = True
from visionClaw.onlinux import deskkeys  # noqa: E402

KEYS = os.path.join(HERE, "keys-as-sona-has-them.txt")
LOCK = "Windows+L does nothing on the Sona desktop. Control+Alt+L locks the screen."
# Every way in which the one question may be asked: typed, and as speech recognition writes it.
WAYS = (
	"what happens when I press Windows+L", "what does Windows+L do", "What does Windows + L do?", "what does Win+L do", "what does win-l do", "what does Windows L do",
	"what does windows l do", "what happens when I press the Windows key and L", "what happens if I hit Windows key plus L", "what does the key Windows+L do",
	"does Windows+L lock the computer", "tell me what Windows+L does", "can you tell me what the Windows key + L does", "what is Windows+L", "what will Windows+L do")


class DeskKeys(unittest.TestCase):
	def setUp(self):
		self.folder = tempfile.mkdtemp(prefix="vc-deskkeys-")
		self.environ = {"XDG_CURRENT_DESKTOP": "Sona", "SONA_KEYS": KEYS, "XDG_CONFIG_HOME": self.folder, "XDG_RUNTIME_DIR": os.path.join(self.folder, "run")}
		os.makedirs(os.path.join(self.folder, "sona"))
		os.makedirs(self.environ["XDG_RUNTIME_DIR"])

	def own(self, text, merged=None):
		for path, words in ((os.path.join(self.folder, "sona", "keys"), text), (os.path.join(self.environ["XDG_RUNTIME_DIR"], "sona-keys"), merged)):
			if words is not None:
				with open(path, "w", encoding="utf-8") as f:
					f.write(words)

	def said(self, question):
		found = deskkeys.answer(question, self.environ)
		return found and found[0]

	def test_aKeyOfWindowsAlone(self):
		for words in WAYS:
			self.assertEqual(deskkeys.answer(words, self.environ), (LOCK, True), words)
		self.assertEqual(self.said("what does Super+L do"), LOCK.replace("Windows", "Super"))
		for key, other in (("Windows+R", "Alt+F2 opens"), ("Windows+X", "Super+Space opens the Sona Main Menu"), ("Windows+Shift+S", "Print Screen saves a picture"), ("shift + windows + s", "Print Screen saves"),
				("Windows+I", "The settings are in Sona Manager"), ("Windows+V", "no history of the clipboard"), ("Windows+Ctrl+Enter", "Control+Alt+N starts Linda"), ("Windows+plus", "Super+Alt+M turns the magnifier on or off"),
				("Windows+A", "Super+B opens the System Tray"), ("Windows+Control+Right Arrow", "Super+Page Down goes to the next workspace")):
			said = self.said(f"what does {key} do")
			self.assertIn("does nothing on the Sona desktop. ", said, key)
			self.assertIn(other, said, key)
		# One that Sona has nothing for.
		self.assertEqual(self.said("what does Windows+G do"), "Windows+G does nothing on the Sona desktop. You can give Windows+G a job in Sona Manager, Keyboard Shortcuts.")
		self.assertTrue(self.said("how do I make Windows+L lock the screen").endswith("locks the screen. You can give Windows+L a job in Sona Manager, Keyboard Shortcuts."))

	def test_aKeyOfSona(self):
		for key, does in (("Windows+E", "Windows+E opens Sona Files, the file manager, on your home folder."), ("Super+D", "Super+D hides all windows and shows the Desktop, and brings them back when you press it again."),
				("Windows+Tab", "Windows+Tab goes to the next open window."), ("Super+Page Up", "Super+Page Up goes to the previous workspace."), ("Super+J", "Super+J does this: Something Sona may add one day."),
				("Super+Alt+plus", "Super+Alt+Plus makes the magnifier show things larger.")):
			self.assertEqual(deskkeys.answer(f"what does {key} do", self.environ), (does, True), key)
		# More is asked than what the key does: that is no whole answer.
		self.assertEqual(deskkeys.answer("why does Super+D not bring my windows back", self.environ)[1], False)
		self.assertEqual(deskkeys.answer("how do I change what Super+D does", self.environ)[1], False)
		self.assertEqual(deskkeys.answer("what do Super+D and Control+Alt+L do", self.environ)[1], False)

	def test_theUsersOwnKeys(self):
		mine = "# My lock\nsuper + l\n    sona-settings lock\n# My radio\nsuper + r\n    radio --play\n# sona: instead of super + e\n# Sona Files\nsuper + g\n    sona-files\n# sona: off super + b\n"
		answers = (("Windows+L", "Windows+L locks the screen. You set this key yourself."), ("Windows+R", "Windows+R does this: My radio. You set this key yourself."),
			("Windows+G", "Windows+G opens Sona Files, the file manager, on your home folder. You set this key yourself."),
			("Windows+E", "Windows+E does nothing on the Sona desktop. Super+G opens Sona Files, the file manager, on your home folder."), ("Windows+D", "Windows+D hides all windows and shows the Desktop, and brings them back when you press it again."))
		self.own(mine)
		for key, does in answers:
			self.assertEqual(self.said(f"what does {key} do"), does, key)
		self.assertNotIn("System Tray", self.said("what does Windows+B do"))
		# What the keys program was started with counts, where it is there: here without Super+R, which was written down later.
		with open(KEYS, encoding="utf-8") as f:
			sona = f.read()
		self.own(mine, merged="super + l\n    sona-settings lock\n" + sona)
		self.assertEqual(self.said("what does Windows+L do"), "Windows+L locks the screen. You set this key yourself.")
		self.assertIn("Windows+R does nothing on the Sona desktop", self.said("what does Windows+R do"))

	def test_whereNothingIsKnown(self):
		for desktop in ("MATE", "LinDeckClassic", "KDE", "", "Sonata"):
			self.assertIsNone(deskkeys.answer("what does Windows+L do", {**self.environ, "XDG_CURRENT_DESKTOP": desktop}), desktop)
		self.assertIsNone(deskkeys.answer("what does Windows+L do", {**self.environ, "SONA_KEYS": os.path.join(self.folder, "none")}))
		# A list written in a way that is not read here is no list: better nothing than something wrong.
		self.own("super + {1-9}\n    something {1-9}\n")
		self.assertIsNone(deskkeys.answer("what does Windows+L do", self.environ))

	def test_whatIsNoSuchKey(self):
		for words in ("what is new in Windows 11", "which windows are open", "close the windows I opened", "is Windows-7 any good", "what does the Windows key do", "what does the Windows key and a letter do",
				"what does Control+S do", "what does NVDA+Windows+X do", "what does Insert+F7 do", "is Windows a good system", "my super A grade", "what is a superb book", "what does window+ mean"):
			self.assertIsNone(deskkeys.answer(words, self.environ), words)
			self.assertFalse(deskkeys.isQuestion(words), words)
		# A key that Linda or an add-on of hers has is theirs to explain.
		self.assertIsNone(deskkeys.answer("what does Windows+L do", self.environ, taken=["super+l"]))

	def test_onlyAskedAbout(self):
		"""A question presses nothing and locks nothing, whatever a model would make of it; a wish to press a key stays one."""
		registry = self.registry()
		for words in WAYS + ("why does Super+D not work", "how do I make Windows+L lock the screen", "does win+l lock it"):
			self.assertTrue(deskkeys.isQuestion(words), words)
			self.assertEqual((planner.hint(words), planner.decided(words, registry)), ("nvda_question", "nvda_question"), words)
			self.assertNotIn(chatdo.route(words, registry=registry).kind, (chatdo.DO, chatdo.TALK), words)
		for words in ("press Windows+L", "can you press Windows+D", "Windows+L"):
			self.assertFalse(deskkeys.isQuestion(words), words)
			self.assertEqual(planner.hint(words), "press_keys", words)
		self.assertEqual(planner.decided("lock the computer", registry), "power")
		# The "and" of "the Windows key and L" joins no two requests, and another one still does.
		self.assertEqual(deskkeys.asOne("what does the Windows key and L do and who made Linda"), "what does the Windows+L do and who made Linda")
		self.assertEqual(deskkeys.asOne("press Control plus Shift plus Escape, and then wait plus a day"), "press Control+Shift+Escape, and then wait plus a day")
		# On Windows the question is looked up as well, and no list of Sona's is asked.
		host.LINUX = False
		try:
			self.assertEqual(planner.hint("what does Windows+L do"), "nvda_question")
			self.assertFalse(planner.asksDeskKey("what does Windows+L do"))
		finally:
			host.LINUX = True

	def registry(self):
		def lookUp(task, question):
			found = deskkeys.answer(question, self.environ)
			return tools.Result(found[0], {"wholeAnswer": True}) if found and found[1] else "From Sona: Keys. Control+Alt+L locks the screen."
		registry = tools.Registry()
		registry.add(tools.Tool(lookup.TOOL, "answer a question", lookUp, {"question": {"type": "string", "description": "the question", "maxLength": 300, "auto": True}}, looks=True, title="Asking Sona"))
		registry.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
		for name in ("press_keys", "power"):
			registry.add(tools.Tool(name, name, lambda task, name=name, **fields: self.fail(f"{name} was done for a question"), changes=True))
		return registry

	def test_noModelPutsItIntoWords(self):
		"""The whole request, with a model that says what the small one said on 2027-01-01."""
		asked = []

		class Model:
			def oneModel(self):
				return True

			def hasModel(self, role):
				return True

			def entry(self, role):
				return {"id": "m", "name": "Model", "suggest": self.large}

			def chat(self, role, messages, *args, **options):
				asked.append(messages[-1]["content"])
				return "It locks the screen."
		for large in (False, True):
			for words in WAYS:
				model = Model()
				model.large = large
				runner = orchestrator.Orchestrator(model, self.registry(), lambda question, choices: 0)
				runner.stepwise = lambda: policy.AUTO
				task = runner.run(taskModule.Task(words))
				self.assertEqual((task.state, task.answer, asked), (taskModule.DONE, LOCK, []), words)


if __name__ == "__main__":
	unittest.main()
