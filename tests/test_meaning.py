# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Search by meaning in the chat's attached files (Group 8c, idea 21 of docs/PLAN-chatbot.md, claw/meaning.py,
meaningfinder.py), with a stand-in for the small model and its engine:
- the one model is pinned (publisher, revision, size, SHA-256) and no fetched list can add another;
- what the words ask; no message of another evaluation set and no known request is taken;
- which passages are chosen: other words found, an exact word not lost, nothing for a message about something else, a short
  file given whole, a file not read yet not put last;
- whole turns: a short file read inside the turn, a long one between turns on a thread of its own that waits while the chat
  answers, stopped, a model that fails, a file taken away; without the model everything as before; nothing in the log;
- the download and the deletion, against a stand-in for the internet, in words in the chat's window (the real wxPython).
What the real model finds is measured with tests/live_embedding.py.

  python tests/test_meaning.py
"""
import array
import builtins
import contextlib
import glob
import json
import os
import shutil
import sys
import tempfile
import time
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools, meaningfinder, net  # noqa: E402
from visionClaw.claw import busy, catalog, chatdocs, debuglog, documents, engines, meaning, offers  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


# --- The model, pinned ---
one = meaning.MODEL["files"][0]
check("one model", (one["size"], one["sha256"], len(meaning.MODEL["files"])) == (
	639150592, "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439", 1), one)
check("its address", one["url"] == "https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/"
	"370f27d7550e0def9b39c1f16d3fbaa13aa67728/Qwen3-Embedding-0.6B-Q8_0.gguf", one["url"])
check("no part of the catalog", not any("mbedding" in str(entry) for entry in catalog.CATALOG))
check("its options are known", all(flag in engines.RECORDED for flag in meaningfinder.ARGS if flag.startswith("--")
	and flag not in engines.FLAGS))
check("the question names all of it", all(word in meaning.question(one["size"]) for word in (
	"610 MB", "Qwen team", "huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF", "Apache 2.0", "delete search by meaning")), meaning.question(1))
state = dict.fromkeys(("devGuide", "addonGuide", "training", "speech", "tools", "meaning"), False)
check("said among what can be downloaded", meaning.ASK in offers.overview(state) and "610 MB" in offers.overview(state))

# --- What the words ask ---
for text, kind in (
		(meaning.ASK, meaning.GET), ("Please download the model for searching by meaning", meaning.GET),
		("can you turn on search by meaning?", meaning.GET), ("I want to use meaning search", meaning.GET),
		("install the embedding model", meaning.GET), ("delete search by meaning", meaning.REMOVE),
		("remove the model that searches by meaning from my computer", meaning.REMOVE), ("turn off search by meaning", meaning.REMOVE),
		("what is search by meaning?", meaning.INFO), ("do I have search by meaning", meaning.INFO),
		("how does search by meaning work?", meaning.INFO), ("is search by meaning on?", meaning.INFO),
		("search the file for its meaning", None), ("what is the meaning of life?", None), ("search by name", None),
		("write a story about a search for meaning", None), ("find the meaning of ubiquitous", None),
		("delete the paragraph about search by meaning", None)):
	check(f"wish {text!r}", meaning.wish(text) == kind, meaning.wish(text))
taken = []


def walk(name, value):
	if isinstance(value, (dict, list)):
		for one in value.values() if isinstance(value, dict) else value:
			walk(name, one)
	elif isinstance(value, str) and meaning.wish(value) is not None:
		taken.append((name, value))


for path in sorted(glob.glob(os.path.join(HERE, "eval", "*.json"))):
	with open(path, encoding="utf-8") as handle:
		walk(os.path.basename(path), json.load(handle))
check("nothing else taken", not taken, taken)

root = tempfile.mkdtemp(prefix="vc-meaning-")
KINDS = (("cat", "animal", "pet", "dog"), ("rent", "month", "dollars"), ("caretaker", "okafor", "repairs"), ("filler", "line", "part"))


def numbers(text):
	"""The stand-in model: how much a text is about each of a few things, of length one."""
	low = text.lower()
	found = [float(sum(low.count(word) for word in kind)) for kind in KINDS] + [0.01]
	length = sum(value * value for value in found) ** 0.5
	return array.array("f", [value / length for value in found])


class Finder(meaningfinder.Finder):
	"""The real one, its engine stood in for."""
	fail = False

	def __init__(self, store):
		super().__init__(lambda: "", store)
		self.asked, self.here, self.slow = [], True, 0

	def ready(self):
		return self.here

	def numbers(self, texts, stop=None):
		if self.fail:
			raise meaningfinder.EngineError("no such option")
		for at in range(0, len(texts), meaningfinder.BATCH):
			if stop is not None and stop():
				return
			time.sleep(self.slow)
			batch = texts[at:at + meaningfinder.BATCH]
			self.asked += batch
			yield [numbers(text) for text in batch]


try:
	def write(name, text):
		path = os.path.join(root, name)
		with open(path, "w", encoding="utf-8", newline="\n") as handle:
			handle.write(text)
		return path

	LEASE = "# Animals\n\nNo animals may be kept at the premises.\n\n# Rent\n\nIt is 850 dollars a month.\n\n# Repairs\n\nCall Mr Okafor.\n"
	lease = write("lease.md", LEASE)
	filler = "\n\n".join(f"# Part {at}\n\nFiller line {at} of the ordinary kind, which says very little that is new to anybody at all {at}. "
		+ "More words of filler follow here. " * 20 for at in range(60))
	long = write("long.md", filler + "\n\n# Animals\n\nNo animals may be kept at the premises.\n")

	# --- Which passages are chosen ---
	item, big = chatdocs.Attached(lease, documents.read(lease)), chatdocs.Attached(long, documents.read(long))

	def near(question, *items):
		pieces = [piece for one in items for piece in one.pieces]
		return dict(zip(map(id, pieces), meaning.nearness(numbers(question), [numbers(meaning.passageText(piece)) for piece in pieces])))

	def has(given, text):
		return any(text in one.piece.text for one in given)

	cat = "can I have a cat?"
	check("in other words: not found by words", not has(chatdocs.relevant([big], cat, 3000, fallback=False), "No animals"))
	check("in other words: found by meaning", has(chatdocs.relevant([big], cat, 3000, fallback=False, near=near(cat, big)), "No animals"))
	check("three passages", has(chatdocs.relevant([big], cat, 9000, limit=3, near=near(cat, big)), "No animals"))
	check("an exact word", has(chatdocs.relevant([big, item], "Okafor", 1500, limit=1, near={id(p): 0.5 for o in (big, item) for p in o.pieces}),
		"Okafor"))
	check("something else: nothing", chatdocs.relevant([big], "zzz qqq?", 3000, fallback=False, near=near("zzz qqq?", big)) == [])
	check("a short file whole", len(chatdocs.relevant([item], "is my hamster allowed?", 9000, fallback=False)) == len(item.pieces))
	check("a short file, but no question", chatdocs.relevant([item], "good evening", 9000, fallback=False) == []
		and chatdocs.relevant([item], "write a poem about zebras", 9000, fallback=False) == [])
	check("not read yet: not last", has(chatdocs.relevant([big, item], "how much rent?", 1200, limit=2, near=near("how much rent?", big)), "850"))

	# --- Whole turns ---
	class Runtime:
		def __init__(self):
			self.sent = []

		@contextlib.contextmanager
		def chatting(self, entry):
			yield

		@contextlib.contextmanager
		def noting(self, speeds):
			yield

		def entry(self, role):
			return {"id": "qwen9", "role": "vision", "name": "Qwen3.5 9B", "quant": "Q4_K_M", "file": "a.gguf", "thinking": False}

		def contextCeiling(self, role):
			return None

		def gemmaThinking(self):
			return "follow"

		def inChat(self):
			return False

		def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
			self.sent.append(messages[-1]["content"])
			if onText is not None:
				onText("No animals.")
			return "No animals."

	class Speaker:
		def __init__(self, cancel, onFirst):
			self.onFirst = onFirst

		def feed(self, text):
			if text:
				self.onFirst()

		def flush(self):
			pass

	debuglog.start(os.path.join(root, "logs"), debuglog.DETAILED)
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True), runtime=Runtime(),
		board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root, clawTask=None, skills=None, _speakingCancel=None)

	def fresh(finder=True):
		session = chattools.Session(plugin, lambda text: None, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a))
		session.finder = Finder(meaning.Store(os.path.join(root, "none"))) if finder else None
		return session

	def attach(session, *paths):
		check("attach", not session.attach(list(paths)))
		session.thread.join(20)

	def ask(session, message):
		check(f"sent {message!r}", not session.send(message, "auto", None, lambda one: None))
		session.thread.join(20)
		return plugin.runtime.sent[-1]

	def settled(session, seconds=10):
		thread = session._meaningThread
		if thread is not None:
			thread.join(seconds)
		return all(not meaningfinder._missing(one) for one in session.files)

	session = fresh()
	attach(session, long)
	check("read in the background", settled(session) and len(session.finder.asked) == len(session.files[0].pieces), len(session.finder.asked))
	check("found in the chat", "No animals may be kept" in ask(session, cat))
	check("only the question more", session.finder.asked[-1] == meaning.INSTRUCT + cat and len(session.finder.asked) == len(session.files[0].pieces) + 1)
	attach(session, lease)
	settled(session)
	ask(session, cat)
	session.detach([session.files[0]])
	check("taken away", "No animals" in ask(session, cat) and len(session.files) == 1)

	without = fresh(finder=False)
	attach(without, long)
	check("without it: as before", "No animals may be kept" not in ask(without, cat) and without._meaningThread is None)

	# A short file asked about at once is read in the turn; a long one is not waited for, and goes on between turns.
	session = fresh()
	session.meaningSoon = lambda: None
	attach(session, lease, long)
	ask(session, "what about a cat and the rent?")
	check("short in the turn, long not", not meaningfinder._missing(session.files[0]) and len(meaningfinder._missing(session.files[1])) == len(
		session.files[1].pieces))
	del session.meaningSoon
	session.finder.slow = 0.05
	session.meaningSoon()
	time.sleep(0.12)
	part = len(session.finder.asked)
	ask(session, "hello there")
	check("goes on after the turn", settled(session) and len(session.finder.asked) > part)

	# A model that fails: said nowhere but the log, without the user's words, and the words' own search goes on.
	session = fresh()
	session.finder.fail = True
	attach(session, lease)
	settled(session, 5)
	check("a failure is no failure of the chat", "850 dollars" in ask(session, "what is the rent a month?") and session._meaningBroken)
	check("not tried again", session.nearnessOf("x", session.files, session.task) is None)

	debuglog.log("test", "AFTER")
	logged = open(debuglog.path(), encoding="utf-8").read()
	check("the failure is in the log, or left out with the chat", "AFTER" in logged)
	for word in ("animals", "okafor", "cat?", "lease.md", "dollars"):
		check("not in the log", word not in logged.lower(), word)

	# --- The download and the deletion ---
	real = net.download
	small = dict(meaning.MODEL, files=(dict(one, size=10),))
	content = b"0123456789"
	finder = meaningfinder.Finder(lambda: "", meaning.Store(os.path.join(root, "meaning")))
	came, held = [], meaning.MODEL
	try:
		meaning.MODEL = small

		def arrive(url, path, size, sha256, progress=None, cancel=None):
			came.append((url, sha256))
			for done in range(0, size + 1):
				progress(done, size)
			if cancel is not None and cancel.is_set():
				raise net.Cancelled()
			with open(path, "wb") as handle:
				handle.write(content)
		net.download = arrive
		percents = []
		check("downloaded", finder.download(percents.append) == meaning.READY and finder.ready() and came == [(one["url"], one["sha256"])], came)
		check("said on the way", percents == [10, 20, 30, 40, 50, 60, 70, 80, 90], percents)
		check("removed", finder.store.remove(small) == 10 and not finder.ready() and finder.store.stored() == [])

		def failing(*args):
			raise ValueError("its contents are not what was expected")
		net.download = failing
		check("a damaged file is said", "not what was expected" in finder.download() and not finder.downloading() and not finder.ready())
		net.download = lambda *args: (_ for _ in ()).throw(net.Cancelled())
		check("stopped", finder.download() == meaning.STOPPED)

		# In words, in the window.
		try:
			import wx
		except ImportError:
			wx = None
		if wx is not None:
			gui = types.ModuleType("gui")
			gui.mainFrame, gui.messageBox = None, lambda *args, **kwargs: wx.NO
			sys.modules["gui"] = gui
			sys.modules["ui"] = types.SimpleNamespace(message=lambda text: None, browseableMessage=lambda *a, **k: None)
			from visionClaw import chatui
			app = wx.App(False)
			wx.CallAfter = lambda function, *args: function(*args)
			net.download = arrive
			said, asked, answers = [], [], []
			session = fresh()
			session.finder = finder
			plugin.models.entries, plugin.models.selected = (lambda: []), (lambda role, preferred: None)

			def answer(parent, question, title):
				asked.append(question)
				return answers.pop(0)
			window = chatui.ChatDialog(
				None, session, message=said.append, projectAsk=answer, background=lambda work, then: then(work()), askSave=lambda parent: "no",
				openPage=lambda *a: None, copy=lambda *a: None, recycle=lambda path: None)

			def send(text):
				window.message.SetValue(text)
				window.send()
				return said[-1]
			check("asked about", "is not on this computer" in send("is search by meaning on?") and not asked)
			answers[:] = [False]
			check("a no", send("get search by meaning") == meaning.NO and len(came) == 1 and "Download it now?" in asked[-1])
			answers[:] = [True]
			check("a yes", send("get search by meaning") == meaning.READY and finder.ready(), said)
			check("there already", "It is on" in send("get search by meaning") and len(asked) == 2)
			answers[:] = [False]
			check("deleted: a no", send("delete search by meaning") == "All right, it stays." and finder.ready())
			answers[:] = [True]
			check("deleted", send("delete search by meaning") == meaning.DELETED and not finder.ready())
			check("nothing to delete", send("delete search by meaning") == meaning.NOTHING)
			check("no turn made of it", session.conversation.empty())
			window._closing = True
			window.Destroy()
	finally:
		net.download, meaning.MODEL = real, held
finally:
	debuglog.stop()
	shutil.rmtree(root, ignore_errors=True)

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
