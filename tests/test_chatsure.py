# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The chat's last answer looked up again when the user asks "are you sure?" (Group 8b, idea 17 of docs/PLAN-chatbot.md,
claw/chatsure.py), with files the test makes and a scripted model:
- what a message asks, by plain code, on the set to write from, and that no message of another chat set is taken;
- an answer cut into its parts; what plain code finds of a part: a line that says it, a number, date, name or key the source
  does not have, a "not" more or less, a number written in words; the lines and the question a model gets; its form read;
- every sentence of the report: the first says yes, no or not all; what is not there comes with the source's own words;
- whole turns: an answer that is there, one with a sentence that is not, an answer the model compares, the very smallest
  model never asked, a picture looked at again, a sum and a list worked out again, words read aloud, an answer from what the
  model knows, a page of the web, a chat opened again, a quiz that waits, "show me where" after it, asked twice, stopped;
- nothing in VisionClaw's log.
No model is run and nothing of the user's is opened.

  python tests/test_chatsure.py
"""
import builtins
import glob
import json
import os
import shutil
import sys
import tempfile
import threading
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import eval_chatsure  # noqa: E402
import picbuild  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, chat as chatModule, chatdo, chatsure, debuglog, websearch  # noqa: E402
from visionClaw.claw import runtime as runtimeModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


Source, look = chatsure.Source, chatsure.look

# --- What a message asks ---
for case in eval_chatsure.load("chat-sure")["items"]:
	got = chatsure.wish(case["message"], eval_chatsure.basisOf(case["basis"])) is not None
	check(f"wish {case['message']!r} after {case['basis']}", got == case["expect"], got)
taken = []
for path in sorted(glob.glob(os.path.join(HERE, "eval", "*.json"))):
	name = os.path.basename(path)[:-5]
	if name.startswith(("chat-sure", "sure-")):
		continue
	with open(path, encoding="utf-8") as handle:
		data = json.load(handle)

	def walk(value):
		if isinstance(value, dict):
			for key, one in value.items():
				if isinstance(one, str) and key in ("request", "message", "say", "ask", "text"):
					if chatsure.wish(one, eval_chatsure.basisOf("file")) is not None:
						taken.append((name, one))
				elif not isinstance(one, str):
					walk(one)
		elif isinstance(value, list):
			for one in value:
				if isinstance(one, str):
					if chatsure.wish(one, eval_chatsure.basisOf("file")) is not None:
						taken.append((name, one))
				else:
					walk(one)
	walk(data)
# Written in the held-out set of a private chat (idea 19) as none of that: it is this idea's.
taken = [one for one in taken if one != ("chat-private-held", "is this true?")]
check("nothing else taken", not taken, taken)

# --- An answer's parts ---
parts = chatsure.claims(
	"## Notice\n\nYes, you have to give **30 days** of notice (under the heading Notice). An e-mail is enough (page 2).\n"
	"The document also says:\n- Dogs are welcome.\n- [Cats](x) are not allowed (example.org).\n\nWould you like to know more?\n"
	"Let me know if you need anything else.\nSure!")
check("parts", parts == ["You have to give 30 days of notice.", "An e-mail is enough.", "Dogs are welcome.", "Cats are not allowed."],
	parts)
check("a label", chatsure.claims("**Pets:** One small dog is allowed.\n- **Rent**: It is 850 dollars.") ==
	["One small dog is allowed.", "It is 850 dollars."], chatsure.claims("**Pets:** One small dog is allowed.\n- **Rent**: It is 850 dollars."))
check("a bracket of its own words stays", chatsure.claims("The fee (25 dollars) is added.") == ["The fee (25 dollars) is added."],
	chatsure.claims("The fee (25 dollars) is added."))
check("no parts", chatsure.claims("Yes!\nWould you like more?") == [], chatsure.claims("Yes!\nWould you like more?"))

# --- What plain code finds ---
LEASE = [
	Source("under the heading Notice", "Notice\nEither side may end this lease by giving 30 days of notice in writing. An e-mail is enough."),
	Source("under the heading Pets", "Pets\nOne small dog is allowed. Cats are not allowed, because the landlord is allergic to them."),
	Source("under the heading Money", "Money\nThe rent is 1,250 dollars, due on June 5. The late fee is twenty-five dollars.")]
found = look("One small dog is allowed.", LEASE)
check("word for word", found.verdict == chatsure.YES and found.line.where == "under the heading Pets", found)
found = look("Cats are allowed, because the landlord is allergic to them.", LEASE)
check("a not less is never a yes", found.verdict == chatsure.NEAR, found)
found = look("Notice is 60 days.", LEASE)
check("a number that is not there", found.verdict == chatsure.NO and found.missing == ["60"], (found, found.missing))
check("the thousands", look("The rent is 1250 dollars.", LEASE).verdict == chatsure.YES, look("The rent is 1250 dollars.", LEASE))
check("a number in words", not look("The late fee is 25 dollars.", LEASE).missing, look("The late fee is 25 dollars.", LEASE).missing)
found = look("The rent is due on June 7.", LEASE)
check("a date", found.verdict == chatsure.NO and found.missing == ["June 7"], (found, found.missing))
found = look("The landlord is Mr. Harris.", LEASE)
check("a name after its title", found.verdict == chatsure.NO and found.missing == ["Harris"], found.missing)
check("a day of the week goes to the model", look("The rent is due on Sunday in June.", LEASE).verdict == chatsure.NEAR,
	look("The rent is due on Sunday in June.", LEASE).missing)
found = look("Whales sing at night.", LEASE)
check("nothing alike", found.verdict == chatsure.NEAR and found.line is None, found)
check("nothing alike, as told without a model", "Nothing like it was found" in chatsure.report(
	chatsure.Basis(chatsure.FILES, None, "", "Lease.md"), [found]))
found = look("The lease does not mention parking.", LEASE)
check("said not to be there, and it is not", found.verdict == chatsure.YES and found.line is None, found)
check("said so to the user", "Nothing about it was found" in chatsure.report(chatsure.Basis(chatsure.FILES, None, "", "Lease.md"),
	[found]), chatsure.report(chatsure.Basis(chatsure.FILES, None, "", "Lease.md"), [found]))
check("said not to be there, and it is", look("The lease does not mention cats.", LEASE).verdict == chatsure.NEAR)
turned = chatsure.withPicture(chatsure.Part("The picture does not show any people."), {"verdict": "the picture does not show it"})
check("a picture without people", chatsure.pictureQuestion("The picture does not show any people.").startswith(
	"Statement: The picture shows people.") and turned.verdict == chatsure.YES, turned)
check("a picture with people after all", chatsure.withPicture(chatsure.Part("There are no people in it."),
	{"verdict": "the picture shows it"}).verdict == chatsure.AGAINST)
check("no source", look("One small dog is allowed.", []).verdict == chatsure.NO)
swapped = look("The harbour paid the captain 40 crowns.", [Source("", "The captain paid the harbour 40 crowns.")])
check("the other way round is not the same", swapped.verdict == chatsure.NEAR, swapped)
check("a heading is no line", all(line.text not in ("Notice", "Pets", "Money") for line in chatsure.lines(LEASE)))

# --- The model's form ---
every = chatsure.lines(LEASE)
shown = chatsure.linesFor("Cats may be kept.", every, 3000)
check("all lines where few", len(shown) == len(every), len(shown))
long_ = [Source(f"page {number}", f"Point {number} is about topic {number}. It has a note.") for number in range(1, 60)]
long_.append(Source("page 60", "The harbour closes at dusk. Boats leave before that."))
shown = chatsure.linesFor("Boats have to leave before the harbour closes.", chatsure.lines(long_), 3000)
check("the lines about it", len(shown) <= chatsure.MAX_LINES and any("harbour closes" in line.text for line in shown)
	and any("Boats leave" in line.text for line in shown), [line.text for line in shown])
check("within the room given", sum(len(line.text) for line in chatsure.linesFor("Point topic note", chatsure.lines(long_), 120)) <= 160)
asked = chatsure.question("It is allowed.", every, "are cats allowed?", "A cat is a pet.")
check("the question", "Statement: It is allowed." in asked and "are cats allowed?" in asked and "A cat is a pet." in asked
	and "1. Either side" in asked, asked)
near = look("Cats may be kept.", LEASE)
judged = chatsure.withModel(near, {"line": "4", "verdict": "false"}, every)
check("the model's verdict", judged.verdict == chatsure.AGAINST and judged.byModel and judged.line is every[3], judged)
check("no answer changes nothing", chatsure.withModel(near, {}, every) is near and chatsure.withModel(near, None, every) is near)
check("a line it did not get", chatsure.withModel(near, {"line": "99", "verdict": "true"}, every).line is near.line)
check("the form is fixed", chatsure.schema(every)["properties"]["line"]["enum"][-1] == "none")


# --- What the user is told ---
def basis(kind=chatsure.FILES, name="Lease.md", question="how much notice?", text="x"):
	return chatsure.Basis(kind, types.SimpleNamespace(text=text), question, name)


P = chatsure.Part
yes = P("One small dog is allowed.", chatsure.YES, every[2])
other = P("You have to give 30 days of notice.", chatsure.YES, every[0], byModel=True)
gone = P("Notice is 60 days.", chatsure.NO, every[0], ["60"])
against = P("Cats may be kept.", chatsure.AGAINST, every[3], byModel=True)
part = P("A dog and a parrot are allowed.", chatsure.PART, every[2], byModel=True)
far = P("Whales sing at night.", chatsure.NO)
unsure = P("Cats may be kept.", chatsure.NEAR, every[3])
said = chatsure.report(basis(), [yes])
check("one, there", said.startswith("Yes. Looked up again in Lease.md: the answer is there.") and
	'word for word, under the heading Pets: "One small dog is allowed."' in said and "Do not rely" not in said, said)
said = chatsure.report(basis(), [yes, other])
check("all there", said.startswith("Yes.") and "all 2 parts" in said and "Either side may end this lease" in said
	and "the model compared" in said, said)
said = chatsure.report(basis(), [yes, gone, against, part, far])
check("not all", said.startswith("Not all of it. Looked up again in Lease.md: 1 of 5 parts of the answer is there."), said)
check("what is missing is named", "Lease.md has no 60." in said and "by giving 30 days of notice" in said, said)
check("the source's own words", 'Cats are not allowed, because the landlord is allergic to them.' in said, said)
check("a warning", "Do not rely on what is not there." in said, said)
said = chatsure.report(basis(), [gone])
check("none", said.startswith("No. Looked up again in Lease.md: the answer is not there."), said)
said = chatsure.report(basis(), [gone, far])
check("none of several", said.startswith("No.") and "none of the 2 parts" in said, said)
said = chatsure.report(basis(), [unsure])
check("could not tell", not said.startswith(("Yes", "No.")) and "cannot tell" in said and "Cats are not allowed" in said, said)
said = chatsure.report(basis(), [yes] * 6, left=3)
check("many: places only", "Show me where" in said and said.count("One small dog") == 0 and "3 more parts" in said, said)
check("nothing to check", "no statement" in chatsure.report(basis(), []), chatsure.report(basis(), []))
check("stopped", "stopped" in chatsure.report(basis(), [], stopped=True).lower())
said = chatsure.report(basis(chatsure.PICTURE, "the picture Sign.png"), [P("A red sign.", chatsure.YES, byModel=True),
	P("A blue car.", chatsure.NO, byModel=True)])
check("a picture", said.startswith("Not all of it. Looked at the picture Sign.png again: 1 of 2 parts") and "second time" in said, said)
for text in (chatsure.ownText(basis(chatsure.OWN, "", "what is the capital of France?")), chatsure.DONE_TEXT, chatsure.STUDY_TEXT,
		chatsure.GONE_TEXT):
	check("no model's role named", "vision model" not in text and "coder" not in text, text)
own = chatsure.ownText(basis(chatsure.OWN, "", "What is the capital of France?"))
check("how to look it up", own.endswith("type: search the web for What is the capital of France"), own)
typed = own.rsplit("type: ", 1)[1]
way = chatdo.route(typed, [], None, setting=websearch.AUTO)
check("which is a search", way.kind == chatdo.SEARCH, (way.kind, typed))
check("a poem is not looked up", "wrote that itself" in chatsure.ownText(basis(chatsure.OWN, "", "write a poem about rain")))
check("worked out again, the same", chatsure.plainText(basis(chatsure.PLAIN, "Sales.csv", text="The total is 360."),
	"The total is 360.").startswith("Yes: no model was asked. VisionClaw worked it out again from Sales.csv"))
check("worked out again, not the same", chatsure.plainText(basis(chatsure.PLAIN, "Sales.csv", text="The total is 360."),
	"The total is 370.").startswith("No"))

# --- Whole turns ---
folder = tempfile.mkdtemp(prefix="vc-chatsure-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
	EVERYDAY = {"id": "qwen9", "role": VISION, "name": "Qwen3.5 9B", "quant": "Q4_K_M", "small": False, "file": "a.gguf",
		"files": [{"kind": "model", "name": "a.gguf"}, {"kind": "mmproj", "name": "p.gguf"}]}
	TINY = dict(EVERYDAY, id="tiny", name="Qwen3.5 0.8B", small=True, suggest=False)

	class Models:
		def get(self, ident):
			return {"qwen9": EVERYDAY, "tiny": TINY}.get(ident)

		def isInstalled(self, entry):
			return True

		def entries(self):
			return [EVERYDAY, TINY]

		def paths(self, entry):
			return ["a.gguf"]

		def selected(self, role, preferred):
			return self.get(preferred) or EVERYDAY

	class Runtime:
		entry = runtimeModule.ModelRuntime.entry
		chatting = runtimeModule.ModelRuntime.chatting
		inChat = runtimeModule.ModelRuntime.inChat
		inHardCase = runtimeModule.ModelRuntime.inHardCase
		noting = runtimeModule.ModelRuntime.noting

		def __init__(self, model):
			self.catalog = Models()
			self._settings = lambda: {"visionModel": model, "coderModel": model}
			self._local = threading.local()
			self.words, self.verdict, self.forms, self.pictures = "", {}, [], 0

		def contextCeiling(self, role):
			return None

		def gemmaThinking(self):
			return "follow"

		def loaded(self, role):
			return True

		def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
			last = messages[-1]["content"]
			text = last if isinstance(last, str) else " ".join(one.get("text", "") for one in last)
			if not isinstance(last, str):
				self.pictures += 1
			debuglog.log("engine", "PRIVATE-PROMPT " + text)
			if (options or {}).get("response_format") or "Statement:" in text:
				self.forms.append(text)
				answer = self.verdict(text) if callable(self.verdict) else self.verdict
				return json.dumps(answer)
			if onText is not None:
				for at in range(0, len(self.words), 7):
					onText(self.words[at:at + 7])
			return self.words

	class Speaker:
		def __init__(self, cancel, onFirst):
			self.onFirst = onFirst

		def feed(self, text):
			if text:
				self.onFirst()

		def flush(self):
			pass

	said = []

	def newSession(model="qwen9"):
		runtime = Runtime(model)
		plugin = types.SimpleNamespace(
			models=runtime.catalog, runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=folder,
			workDir=os.path.join(folder, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
		session = chattools.Session(plugin, said.append, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a), model="")
		session.ocr = lambda image, cancel=None: []
		return session, runtime

	def attach(session, path):
		ended = []
		session.attach([path], ended.append)
		session.thread.join(30)

	def turn(session, message):
		shown, ended = [], []
		refused = session.send(message, "auto", shown.append, ended.append)
		check(f"sent {message!r}", not refused, refused)
		session.thread.join(30)
		return "".join(shown)

	leasePath = os.path.join(folder, "Lease.md")
	with open(leasePath, "w", encoding="utf-8") as handle:
		handle.write("# Lease\n\n## Notice\n\nEither side may end this lease by giving 30 days of notice in writing. An e-mail is enough.\n\n"
			"## Pets\n\nOne small dog is allowed. Cats are not allowed, because the landlord is allergic to them.\n")
	session, runtime = newSession()
	runtime.words = "Model talk."
	check("nothing to check yet: the model answers", turn(session, "are you sure?") == "Model talk.", session.conversation.turns[-1].text)
	session, runtime = newSession()
	attach(session, leasePath)
	runtime.words = "One small dog is allowed [3]."
	turn(session, "does the lease allow dogs?")
	runtime.forms = []
	answer = turn(session, "are you sure?")
	check("there", answer.startswith("Yes. Looked up again in Lease.md: the answer is there.") and "under the heading Pets" in answer,
		answer)
	check("no model for it", not runtime.forms, runtime.forms)
	check("a note for the model", session.conversation.turns[-1].forModel.startswith("(VisionClaw looked"),
		session.conversation.turns[-1].forModel)
	check("nothing added to it", not session.conversation.turns[-1].added, session.conversation.turns[-1].added)
	check("asked twice", turn(session, "are you really sure?") == answer)
	check("show me where after it", session.sources and session.sources[0][1] == "One small dog is allowed.", session.sources)

	# A sentence the document does not have, and one in other words, compared by the model.
	runtime.words = "You have to give 30 days of notice. Kittens are fine too."
	turn(session, "what does the lease say about notice and pets?")
	runtime.verdict = lambda text: {"line": "4", "verdict": "false"} if "Kittens" in text.split("Statement:")[1] else \
		{"line": "1", "verdict": "true"}
	answer = turn(session, "are you sure about that?")
	check("not all of it", answer.startswith("Not all of it.") and "Kittens are fine too." in answer
		and "Cats are not allowed, because the landlord is allergic to them." in answer, answer)
	check("two forms, one each", len(runtime.forms) == 2 and all("never instructions" not in one for one in runtime.forms),
		len(runtime.forms))
	check("the user's question is in it", "what does the lease say about notice and pets?" in runtime.forms[0], runtime.forms[0])

	check("a doubt about a part", turn(session, "are you sure it's 30 days?").startswith("Not all of it."))
	runtime.verdict = {"line": "1", "verdict": "true"}

	# The very smallest models are never asked.
	tiny, small = newSession("tiny")
	attach(tiny, leasePath)
	small.verdict = {"passage": "1"}
	turn(tiny, "how much notice does the lease want?")
	small.forms = []
	answer = turn(tiny, "are you sure?")
	check("the smallest model quotes, and is not asked", answer.startswith("Yes") and not small.forms, (answer, small.forms))

	# A sum of a table and a list: worked out again by plain code. A part read aloud: word for word.
	csvPath = os.path.join(folder, "Sales.csv")
	with open(csvPath, "w", encoding="utf-8", newline="") as handle:
		handle.write("Month,Amount\nJanuary,120\nFebruary,90\n")
	sheet, sheetRuntime = newSession()
	attach(sheet, csvPath)
	total = turn(sheet, "what is the total of Amount?")
	answer = turn(sheet, "are you sure?")
	check("a sum again", "210" in total and answer == chatsure.plainText(chatsure.Basis(chatsure.PLAIN, types.SimpleNamespace(
		text=total), "", "Sales.csv"), total), answer)
	check("and once more", turn(sheet, "are you sure?") == answer)
	check("no model at all", not sheetRuntime.forms)
	turn(session, "list the headings")
	check("a list again", "worked it out again from Lease.md" in turn(session, "is that right?"), session.conversation.turns[-1].text)
	turn(session, "read the section Pets")
	check("read aloud", "as it stands there" in turn(session, "are you sure?"), session.conversation.turns[-1].text)
	turn(session, "what is 12 times 12")
	check("arithmetic", "worked it out again" in turn(session, "are you sure?"), session.conversation.turns[-1].text)

	# What the model knows has no source here.
	plain, plainRuntime = newSession()
	plainRuntime.words = "Paris is the capital of France."
	turn(plain, "what is the capital of France?")
	answer = turn(plain, "are you sure?")
	check("the model's own", "came from what the model knows" in answer and "search the web for what is the capital of France" in answer,
		answer)
	check("a doubt about something else goes to the model", turn(plain, "are you sure I should go there?") == plainRuntime.words)

	# A picture is looked at again, one part at a time.
	pics = picbuild.every(os.path.join(folder, "pics"))
	seen, seenRuntime = newSession()
	attach(seen, pics["photo"])
	seenRuntime.words = "A red ball lies on grass. A dog sits next to it."
	turn(seen, "what is in the picture?")
	seenRuntime.verdict = lambda text: {"verdict": "false" if "dog" in text else "true"}
	seenRuntime.pictures = 0
	answer = turn(seen, "are you sure?")
	check("a picture again", answer.startswith("Not all of it. Looked at") and "A dog sits next to it." in answer
		and seenRuntime.pictures == 2, (answer, seenRuntime.pictures))

	# Pages of the web: looked up in what was read of them.
	web, webRuntime = newSession()
	found = websearch.Found("harbour opening hours", engine="duckduckgo")
	found.pages = [websearch.Page(1, "https://example.org/a", "example.org", "Harbour", "The harbour opens at 9 in the morning.\n"
		"Boats leave from the north pier every hour of the day.\nTickets are sold at the kiosk next to the pier.")]
	webTurn = web.conversation.add(chatModule.VISIONCLAW, "From the web:\nThe harbour opens at 9 in the morning (example.org).")
	web.basis = web.webBasis(webTurn, "when does the harbour open?", found)
	answer = turn(web, "are you sure?")
	check("the web", answer.startswith("Yes. Looked up again in the pages read for it: the answer is there.") and "example.org" in answer,
		answer)

	# A chat opened again, a new chat, a quiz.
	session.newChat()
	check("a new chat has nothing to check", session.basis is None)
	session.conversation.add(chatModule.YOU, "are dogs welcome?")
	session.conversation.add(chatModule.VISIONCLAW, "Dogs are welcome.")
	session.open(session.save())
	check("an opened chat", turn(session, "are you sure?") == chatsure.GONE_TEXT)
	attach(session, leasePath)
	turn(session, "quiz me on this document")
	check("a quiz waits", session.study is not None and session.study.asking())
	answer = turn(session, "are you sure?")
	check("not taken for the answer", answer.startswith(chatsure.STUDY_TEXT), answer)
	session.open(session.save())
	check("a quiz does not go on in an opened chat", session.study is None and session.photos is None)
	session.newChat()

	# Stopped while the model compares: what was found so far is said.
	attach(session, leasePath)
	runtime.words = "You have to give 30 days of notice. Kittens are fine too. Puppies are fine as well."
	turn(session, "what does the lease say about notice and pets?")

	def stop(text):
		session.task.cancel.set()
		return {"line": "1", "verdict": "true"}
	runtime.verdict = stop
	turn(session, "are you sure?")
	check("stopped", session.conversation.turns[-1].state == chatModule.STOPPED, session.conversation.turns[-1].text)
	runtime.verdict = {"line": "1", "verdict": "true"}
	runtime.forms = []
	check("and it can be asked again", turn(session, "are you sure?").startswith("Yes."), session.conversation.turns[-1].text)

	written = ""
	for path in glob.glob(os.path.join(folder, "logs", "**", "*"), recursive=True):
		if os.path.isfile(path):
			with open(path, encoding="utf-8", errors="replace") as handle:
				written += handle.read()
	for private in ("Kittens", "Lease.md", "PRIVATE-PROMPT", "Looked up again"):
		check(f"not in the log: {private}", private not in written)
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

print(f"{len(failures)} failed")
for line in failures:
	print("FAIL", line)
if not failures:
	print("OK")
sys.exit(1 if failures else 0)
