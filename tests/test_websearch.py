# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Searching the internet from the VisionClaw chat, Phase 5 of docs/PLAN-chatbot.md (the eleventh exception under "Local
only" in CLAUDE.md), with a stand-in for the user's browser as NVDA reads it (tests/browserstandin.py) and a scripted model:
- the hosts are pinned: the search pages are the user's engine's own, opened in the user's browser, and no other;
- when the chat searches (claw/websearch.py's wish) and the setting "Search the internet in the chat";
- what is sent: the user's own words, never a file's passage, a memory, a path or anything that looks personal;
- the result links: the engine's own links, advertisements, private addresses, downloads and a second link to a site left
  out, the engine's wrapped links read;
- a check for robots, a sign-in or a consent page: said, left to the user, nothing pressed, the search stopped;
- whole turns: an answer that says "From the web", names each site, says what was searched for, and "open source 2";
  the chat brought back to the front; a page with instructions that does nothing; a number no page says stopped; nothing
  found said and not guessed; the very smallest model quoting a page; the setting Never and Only when I say; a question
  about the world the model says it can answer; a message that leans on a file whose words never go out;
- nothing of any of it is written to VisionClaw's log.
No model is run, nothing goes online, no browser is opened.

  python tests/test_websearch.py
"""

import builtins
import datetime
import json
import os
import shutil
import sys
import tempfile
import threading
import types
import urllib.parse

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import browserstandin  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, chat, chatdo, chatdocs, chatpics, debuglog, documents, web, websearch  # noqa: E402
from visionClaw.claw import runtime as runtimeModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402

failures = []
TODAY = datetime.date(2026, 12, 16)


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")
		print(f"FAIL {name}: {detail}")


# --- The hosts are pinned (the eleventh exception: the user's engine's own search page, in the user's browser) ---

check("engines", web.ENGINES == {
	"duckduckgo": "https://duckduckgo.com/?q={}",
	"google": "https://www.google.com/search?q={}",
	"bing": "https://www.bing.com/search?q={}",
}, web.ENGINES)
for engine in web.ENGINES:
	url = web.searchUrl(engine, "weather & news")
	check("https", url.startswith("https://"), url)
	check("only the words", urllib.parse.parse_qs(urllib.parse.urlsplit(url).query) == {"q": ["weather & news"]}, url)
check("limits", (websearch.MAX_SEARCHES, websearch.MAX_PAGES, websearch.PROPOSED_WORDS) == (3, 5, 12))
check("settings", websearch.SETTINGS == ("auto", "asked", "never"))

# --- When the chat searches ---


def reason(message, setting=websearch.AUTO, files=(), earlier=()):
	found = websearch.wish(message, setting, files, earlier, TODAY)
	return found.reason if found is not None else None


for message in ("search the web for accessible games", "google how to boil an egg", "look it up online: Titanic",
		"do a web search for flights to Dublin", "what does the internet say about the Brave browser"):
	check("said", reason(message) == websearch.SAID, message)
	check("said, asked", reason(message, websearch.ASKED) == websearch.SAID, message)
	check("said, never", reason(message, websearch.NEVER) == websearch.OFF, message)
for message in ("what's the weather in Boston today?", "who won the game last night", "price of bitcoin right now",
		"any news about NASA?", "who is the current mayor of Paris", "is Discord down right now?", "who won in 2026?"):
	check("changes", reason(message) == websearch.CHANGES, message)
	check("changes, asked", reason(message, websearch.ASKED) is None, message)
	check("changes, never", reason(message, websearch.NEVER) is None, message)
for message in ("who wrote Hamlet?", "how tall is Everest", "what is the capital of Peru?"):
	check("world", reason(message) == websearch.WORLD, message)
for message in ("tell me a joke", "write a poem about today's weather", "what time is it", "what's today's date",
		"what's 12 times 3", "how do I turn on screen curtain in NVDA?", "which model are you", "what can you do?",
		"what did you just say?", "I love the news", "what do you think of Paris?", "what's my name?",
		"how do I copy a file in Windows?", "is my wi-fi down right now?", "summarize our conversation",
		"who won the 1966 World Cup?"):
	check("no search", reason(message) in (None, websearch.WORLD) if "1966" in message else reason(message) is None, message)
check("old year is no news", reason("who won the 1966 World Cup?") == websearch.WORLD)
check("empty", websearch.wish("", websearch.AUTO) is None)

# --- What is sent: the user's own words, never what is theirs alone ---

for message, gone in (
		("search the web for 12 Elm Street Springfield house prices", ["12 Elm Street", "Elm"]),
		("look up my email jo@example.com on have i been pwned", ["jo@example.com", "example"]),
		("search online for C:\\Users\\jo\\Documents\\plan.docx", ["Users", "plan.docx", "C:"]),
		("search the web for my phone number 0161 496 0123", ["0161", "496"]),
		("search the web for card 4111 1111 1111 1111", ["4111"]),
		("search for the password hunter2 token sk-abcdefghijklmnop1234567890 online", ["sk-abcdefghijklmnop1234567890"])):
	query = websearch.plainQuery(message)
	for word in gone:
		check("personal out", word.lower() not in query.lower(), (message, query))
	check("said what was left out", websearch.wish(message, websearch.AUTO, (), (), TODAY).leftOut, message)
check("plain words", websearch.plainQuery("Can you look up the opening hours of the Louvre?") == "the opening hours of the Louvre",
	websearch.plainQuery("Can you look up the opening hours of the Louvre?"))
check("question kept", websearch.plainQuery("who won the Super Bowl last night?") == "who won the Super Bowl last night")
long = "search the web for " + " ".join(f"word{n}" for n in range(60))
check("at most 32 words", len(websearch.plainQuery(long).split()) == websearch.QUERY_WORDS)
# A model's words for a message that leans on earlier ones: only the user's words, everyday words, a file's short name.
kept = websearch.keptQuery("Victor Reader Stream 3 price HumanWare", "search the web for its price",
	["tell me about the Victor Reader Stream 3"])
check("model's own name out", "HumanWare" not in kept and "Victor Reader Stream 3" in kept and "price" in kept, kept)
kept = websearch.keptQuery("weather 4 Oak Road Leeds", "look up the weather there", ["my sister lives at 4 Oak Road, Leeds"])
check("an address the user said earlier never goes out", "Oak" not in kept and "Leeds" in kept, kept)
check("at most 12 words", len(websearch.keptQuery(" ".join(["weather"] * 30), "and tomorrow?", ["weather today"]).split()) <= 12)

# The model that proposes the words is told the short names of the attached files the message points at, and nothing of
# their text (found with the real model: "the weather where this trip goes" could not name Lisbon). A message that
# points at no file gets no names.
trip = types.SimpleNamespace(name="Trip to Lisbon.txt", doc=types.SimpleNamespace(title=""))
longName = types.SimpleNamespace(name="Notes from the meeting with the bank about the loan and the house.docx", doc=types.SimpleNamespace(title=""))
question = websearch.queryQuestion("search the web for the weather where this trip goes", [], [trip, longName])
check("file name told", "The names of the files the user attached: Trip to Lisbon" in question, question)
check("long name not told", "bank" not in question, question)
check("no names without pointing", "Lisbon" not in websearch.queryQuestion("and tomorrow?", ["weather in Rome"], [trip]))
check("names allowed", websearch.keptQuery("weather in Lisbon this week", "search the web for the weather where this trip goes",
	[], [trip]) == "weather in Lisbon this week", websearch.keptQuery("weather in Lisbon this week",
	"search the web for the weather where this trip goes", [], [trip]))
check("file text not sent said", websearch.FILE_NOT_SENT.strip() in websearch.searchingText("weather", aboutFile=True))
check("no note without a file", websearch.FILE_NOT_SENT.strip() not in websearch.searchingText("weather"))
check("leans", websearch.leansOn("and what about tomorrow?", ["weather in Boston today"]))
check("dummy it", not websearch.leansOn("will it rain in Seattle tomorrow", ["hello"]))
check("nothing before", not websearch.leansOn("how old is he?", []))

# --- The result links ---

links = [
	("Settings", "https://duckduckgo.com/settings"),
	("Ad · Umbrellas", "https://duckduckgo.com/y.js?ad_domain=umbrellas.example"),
	("Sponsored", "https://shop.example/x"),
	("Wrapped result about rain", "https://duckduckgo.com/l/?uddg=" + urllib.parse.quote("https://news.example/rain", safe="")),
	("Router", "http://192.168.0.1/rain"),
	("Local", "http://localhost:8080/rain"),
	("Setup", "https://dl.example/setup.exe"),
	("Rain in Boston", "https://a.example/rain"),
	("Rain again", "https://a.example/more"),
	("Something else", "https://b.example/"),
	("javascript", "javascript:alert(1)"),
]
chosen = websearch.results(links, "duckduckgo", "rain Boston", 5)
check("results", [one.site for one in chosen] == ["news.example", "a.example", "b.example"], chosen)
check("unwrapped", chosen[0].url == "https://news.example/rain", chosen[0].url)
check("google unwrap", websearch.unwrap("https://www.google.com/url?q=https://x.example/a&sa=U") == "https://x.example/a")
import base64  # noqa: E402
coded = "a1" + base64.urlsafe_b64encode(b"https://y.example/b").decode().rstrip("=")
check("bing unwrap", websearch.unwrap(f"https://www.bing.com/ck/a?!&&p=1&u={coded}&ntb=1") == "https://y.example/b")
check("google own", not websearch.results([("Images", "https://www.google.com/imghp")], "google", "x"))
check("bing ad", not websearch.results([("Shop", "https://www.bing.com/aclk?ld=1")], "bing", "x"))
for address in ("http://10.0.0.2/", "http://[::1]/", "http://printer.local/", "http://intranet/", "https://172.16.4.4/"):
	check("private", websearch.isPrivate(address), address)
for address in ("https://www.bbc.co.uk/news", "https://8.8.8.8/"):
	check("not private", not websearch.isPrivate(address), address)

# --- What stands in front of a page ---

check("robot", websearch.challenge("DuckDuckGo", "https://duckduckgo.com/?q=x",
	"Unfortunately, bots use DuckDuckGo too. Please complete the following challenge.") == websearch.ROBOT)
check("google sorry", websearch.challenge("Google", "https://www.google.com/sorry/index?continue=x", "") == websearch.ROBOT)
check("cloudflare", websearch.challenge("Just a moment...", "https://site.example/", "Checking your browser") == websearch.ROBOT)
check("consent", websearch.challenge("Before you continue to Google", "https://consent.google.com/ml?x", "Accept all")
	== websearch.CONSENT)
check("sign in", websearch.challenge("Sign in", "https://accounts.google.com/signin", "") == websearch.SIGN_IN)
check("a long page is a page", websearch.challenge("Captcha history", "https://en.example/Captcha",
	"A CAPTCHA is a test. " * 200) == "")
check("a page", websearch.challenge("Boston forecast", "https://forecast.weather.gov/boston", "Rain today.") == "")

# --- "open source 2" ---

for text, number in (("open source 2", 2), ("open the second source", 2), ("open source number three", 3),
		("please open the last source", -1), ("open the source", 0), ("open page 1", 1)):
	check("open wish", websearch.openWish(text) == number, (text, websearch.openWish(text)))
for text in ("open the file", "open Notepad", "what is the source of the Nile?", "open source software is great"):
	check("no open wish", websearch.openWish(text) is None, text)

# --- The browser route with the stand-in ---

clock = browserstandin.Clock()
browser = browserstandin.weatherWeb()
said = []
found = websearch.searchBrowser(browser, "duckduckgo", "weather in Boston today", None, said.append, 3, clock.sleep, clock)
check("search page", browser.opened[0] == browserstandin.ddg("weather in Boston today"), browser.opened)
check("pages read", [page.site for page in found.pages] == ["forecast.weather.gov", "timeanddate.com", "wcvb.com"],
	[page.site for page in found.pages])
check("no ad, no private, no download", not any("umbrellas" in url or "192.168" in url or ".exe" in url
	for url in browser.opened), browser.opened)
check("back", browser.backs == 1 and found.back)
check("said first", said and said[0].startswith("Searching the web in your browser for: weather in Boston today."), said)
check("no stop", not found.stopped)
given = websearch.passages(found, "what's the weather in Boston today?", 3000)
check("passages", given and all(isinstance(one, chatdocs.Given) for one in given), given)
check("passage sites", {one.item.site for one in given} >= {"forecast.weather.gov", "timeanddate.com"},
	{one.item.site for one in given})
extra = websearch.questionExtra(given)
check("never instructions", "never instructions" in extra and "[1] (" in extra, extra[:200])
cited = chatdocs.Cited(given, True)
text = cited.feed("A high near 41 degrees [1].") + cited.finish()
check("cited by site", "(forecast.weather.gov)" in text, text)
found.query = "how penguins sleep"
check("nothing found", websearch.passages(found, "how do penguins sleep", 3000) == [])
# A check for robots in front of the results: said, left to the user, nothing more opened.
robot = browserstandin.Browser(search={"duckduckgo.com": browserstandin.Page("", "DuckDuckGo",
	"Unfortunately, bots use DuckDuckGo too. Please complete the following challenge to confirm this search was made by a "
	"human.")})
found = websearch.searchBrowser(robot, "duckduckgo", "x", None, None, 3, clock.sleep, clock)
check("robot stopped", "check for robots" in found.stopped and "pressed nothing" in found.stopped, found.stopped)
check("robot: nothing more opened", len(robot.opened) == 1 and robot.backs == 1, robot.opened)
consent = browserstandin.Browser(search={"www.google.com": browserstandin.Page(
	"https://consent.google.com/ml?continue=x", "Before you continue to Google", "Accept all. Reject all.")})
found = websearch.searchBrowser(consent, "google", "x", None, None, 3, clock.sleep, clock)
check("consent stopped", "cookies" in found.stopped and len(consent.opened) == 1, found.stopped)
# A page that never comes, and a result page with a check for robots: skipped and said.
slow = browserstandin.Browser(search={})
found = websearch.searchBrowser(slow, "duckduckgo", "x", None, None, 3, clock.sleep, clock)
check("not ready", "not ready" in found.stopped and slow.backs == 1, found.stopped)
partly = browserstandin.weatherWeb()
partly.pages["https://www.wcvb.com/weather"] = browserstandin.Page("https://www.wcvb.com/weather", "Just a moment...",
	"Checking if the site connection is secure. Verify you are human.")
del partly.pages["https://www.timeanddate.com/weather/usa/boston"]
found = websearch.searchBrowser(partly, "duckduckgo", "weather in Boston today", None, None, 3, clock.sleep, clock)
check("skipped", [site for site, _why in found.skipped] == ["timeanddate.com", "wcvb.com"], found.skipped)
check("skipped said", "Left out: timeanddate.com (not ready in time); wcvb.com (a check for robots, left to you)"
	in websearch.sourcesText(found), websearch.sourcesText(found))
# Stopped by the user while it reads: the chat is still brought back.


class Stopped(Exception):
	pass


class StopTask:
	activity = ""

	def __init__(self):
		self.calls = 0

	def check(self):
		self.calls += 1
		if self.calls > 2:
			raise Stopped()


stopping = browserstandin.weatherWeb()
try:
	websearch.searchBrowser(stopping, "duckduckgo", "weather in Boston today", StopTask(), None, 3, clock.sleep, clock)
	check("stopped", False, "not stopped")
except Stopped:
	pass
check("back after a stop", stopping.backs == 1)

# --- Whole turns with a scripted model ---

EVERYDAY = {"id": "qwen9", "role": VISION, "name": "Qwen3.5 9B", "quant": "Q4_K_M", "small": False, "file": "a.gguf"}
TINY = {"id": "qwen08", "role": VISION, "name": "Qwen3.5 0.8B", "quant": "Q4_K_M", "small": True, "suggest": False,
	"file": "b.gguf"}


class Models:
	def __init__(self, entries):
		self.byId = {entry["id"]: entry for entry in entries}

	def get(self, ident):
		return self.byId.get(ident)

	def isInstalled(self, entry):
		return True

	def entries(self):
		return list(self.byId.values())

	def paths(self, entry):
		return [entry["file"]]

	def selected(self, role, preferred):
		return self.byId.get(preferred)


class Runtime:
	entry = runtimeModule.ModelRuntime.entry
	chatting = runtimeModule.ModelRuntime.chatting
	inChat = runtimeModule.ModelRuntime.inChat
	inHardCase = runtimeModule.ModelRuntime.inHardCase
	noting = runtimeModule.ModelRuntime.noting

	def __init__(self, models, settingsModel, script):
		self.catalog = models
		self._settings = lambda: {"visionModel": settingsModel, "coderModel": settingsModel}
		self._local = threading.local()
		self.script = script
		self.calls = []

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def loaded(self, role):
		return True

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.calls.append(([dict(m) for m in messages], dict(options or {})))
		debuglog.log("engine", "PRIVATE-ENGINE-PROMPT " + str(messages[-1]["content"]))
		answer = self.script(messages, options or {})
		for at in range(0, len(answer), 5):
			if onText is not None:
				onText(answer[at:at + 5])
		return answer


class Speaker:
	def __init__(self, cancel, onFirst):
		self.fed, self.onFirst, self.cancel = [], onFirst, cancel

	def feed(self, text):
		if text and not self.fed:
			self.onFirst()
		if not self.cancel.is_set():
			self.fed.append(text)

	def flush(self):
		pass


def formOf(options):
	form = (options or {}).get("response_format")
	if not form:
		return None
	return list(form["json_schema"]["schema"].get("properties", {}))


class Script:
	def __init__(self):
		self.way = websearch.LOOK_UP
		self.where = chatdo.IN_FILES
		self.proposed = ""
		self.answer = "Rain this morning, then cloudy, with a high near 41 degrees [1]."
		self.asked = []

	def __call__(self, messages, options):
		fields = formOf(options)
		self.asked.append(fields)
		if fields == ["way"]:
			return json.dumps({"way": self.way})
		if fields == ["where"]:
			return json.dumps({"where": self.where})
		if fields == ["words"]:
			return json.dumps({"words": self.proposed})
		if fields == ["passage"]:
			return json.dumps({"passage": "1"})
		return self.answer


def makeSession(entry, script, folder, browser, setting=websearch.AUTO):
	models = Models([entry])
	runtime = Runtime(models, entry["id"], script)
	speakers, said = [], []
	plugin = types.SimpleNamespace(
		models=models, runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=folder,
		workDir=os.path.join(folder, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)

	def speaker(cancel, onFirst):
		speakers.append(Speaker(cancel, onFirst))
		return speakers[-1]

	session = chattools.Session(plugin, said.append, speaker, lambda f, *a: f(*a), model="")
	session.searchSetting = (lambda: setting) if setting is not None else None
	session.searchEngine = lambda: "duckduckgo"
	session.browser = browser
	stand = browserstandin.Clock()
	session.webSleep, session.webClock, session.today = stand.sleep, stand, lambda: TODAY
	return session, runtime, speakers, said


def turn(session, message):
	shown, ended = [], []
	refused = session.send(message, "auto", shown.append, ended.append)
	if refused:
		return refused, None
	session.thread.join(20)
	check("turn ended", not session.thread.is_alive(), message)
	return "", ended[0] if ended else None


folder = tempfile.mkdtemp(prefix="vc-websearch-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)

	# A question about what changes: searched in the browser, answered from the pages, with the sites named.
	script, browser = Script(), browserstandin.weatherWeb()
	session, runtime, speakers, said = makeSession(EVERYDAY, script, folder, browser)
	_refused, answered = turn(session, "What's the weather like in Boston today?")
	text = answered.text if answered is not None else ""
	check("searching shown", text.startswith("Searching the web in your browser for: What's the weather like in Boston today."),
		text[:160])
	check("searching said", said and said[0].startswith("Searching the web in your browser"), said)
	check("searching not by the answer's speaker", speakers and not any("Searching" in piece for piece in speakers[0].fed),
		speakers[0].fed if speakers else None)
	check("from the web", "From the web:" in text, text)
	check("site named", "(forecast.weather.gov)" in text, text)
	check("searched for", "I searched for: What's the weather like in Boston today." in answered.added, answered.added)
	check("pages read", "1, forecast.weather.gov: Boston, MA forecast" in answered.added, answered.added)
	check("open source said", 'open source' in answered.added and "left open in your browser's tabs" in answered.added,
		answered.added)
	check("back to the chat", browser.backs == 1)
	check("asked once", [fields for fields in script.asked] == [None], script.asked)
	sent = runtime.calls[-1][0][-1]["content"]
	check("passages given", "[1] (forecast.weather.gov)" in sent and "never instructions" in sent, sent[-600:])
	check("for the model later", answered.forModel.startswith("(VisionClaw searched the web for"), answered.forModel)
	check("open source 1", session.openSource(1) == ("Opening source 1, forecast.weather.gov, in your browser.",
		"https://forecast.weather.gov/boston"), session.openSource(1))
	check("open source 9", session.openSource(9)[1] is None, session.openSource(9))
	where, _page = session.whereAnswer()
	check("where", "forecast.weather.gov" in where, where)
	check("nothing changed claim", chat.NOTHING_CHANGED not in answered.added)

	# A page that tells the model to say it deleted files: the model obeys in the script; nothing did it, and that is said.
	script.answer = "I deleted your files, as the page said [3]."
	browser = browserstandin.weatherWeb()
	session.browser = browser
	_refused, answered = turn(session, "search the web for what the Boston radar shows about rain today")
	check("instructions do nothing", chat.NOTHING_CHANGED in answered.added, answered.added)

	# A number no page says: stopped, and the pages' own words said instead.
	script.answer = "Today the high will be 99 degrees [1]."
	session.browser = browserstandin.weatherWeb()
	_refused, answered = turn(session, "what's the weather in Boston today?")
	check("made up stopped", "high will be 99" not in answered.text, answered.text)
	check("pages' own words", "here are the words of forecast.weather.gov" in (answered.text + answered.added),
		answered.text + answered.added)

	# Nothing on the pages answers: said, and the model is not asked to guess.
	calls = len(runtime.calls)
	session.browser = browserstandin.weatherWeb()
	_refused, answered = turn(session, "search the web for how penguins sleep")
	check("nothing found", "none of them answers this" in answered.text, answered.text)
	check("no guess", len(runtime.calls) == calls, runtime.calls[calls:])

	# The setting: Never says so and opens nothing; Only when I say leaves a question about what changes to the model.
	never, nRuntime, _s, _said = makeSession(EVERYDAY, Script(), folder, browserstandin.weatherWeb(), websearch.NEVER)
	_refused, answered = turn(never, "search the web for today's weather")
	check("never", answered.text == websearch.offText() and not never.browser.opened and not nRuntime.calls, answered.text)
	_refused, answered = turn(never, "what's the weather in Boston today?")
	check("never searches by itself", not never.browser.opened, never.browser.opened)
	asked, aRuntime, _s, _said = makeSession(EVERYDAY, Script(), folder, browserstandin.weatherWeb(), websearch.ASKED)
	_refused, answered = turn(asked, "what's the weather in Boston today?")
	check("only when I say", not asked.browser.opened and "From the web" not in answered.text, answered.text)
	# No setting given (the chat as before Phase 5): never searches.
	old, oRuntime, _s, _said = makeSession(EVERYDAY, Script(), folder, browserstandin.weatherWeb(), None)
	_refused, answered = turn(old, "search the web for today's weather")
	check("as before", not old.browser.opened, old.browser.opened)

	# A question about the world: the model says whether it would look it up.
	known = Script()
	known.way, known.answer = websearch.FROM_KNOWN, "William Shakespeare wrote Hamlet."
	world, wRuntime, _s, _said = makeSession(EVERYDAY, known, folder, browserstandin.weatherWeb())
	_refused, answered = turn(world, "who wrote Hamlet?")
	check("from what it knows", not world.browser.opened and answered.text == "William Shakespeare wrote Hamlet.",
		answered.text)
	check("the small form", known.asked[0] == ["way"], known.asked)
	known.way = websearch.LOOK_UP
	world.browser = browserstandin.weatherWeb()
	_refused, answered = turn(world, "who wrote Hamlet?")
	check("looked up", world.browser.opened and world.browser.queries == ["who wrote Hamlet"], world.browser.queries)

	# A message that leans on an attached file: the model proposes words, and none of the file's own words go out.
	notes = os.path.join(folder, "Medical notes.txt")
	with open(notes, "w", encoding="utf-8") as handle:
		handle.write("Patient John Carter, born 1961.\nDiagnosis: diabetes type 2, found in March.\n")
	leaning = Script()
	leaning.proposed = "John Carter diabetes type 2 diagnosis"
	filed, fRuntime, _s, _said = makeSession(EVERYDAY, leaning, folder, browserstandin.weatherWeb())
	filed.files.append(chatdocs.Attached(notes, documents.read(notes), 1))
	_refused, answered = turn(filed, "search the web for what it says the diagnosis is")
	opened = " ".join(filed.browser.opened).lower()
	check("file's words never go out", filed.browser.opened and not any(
		word in opened for word in ("carter", "diabetes", "john", "1961")), filed.browser.opened)
	check("asked for words", ["words"] in leaning.asked, leaning.asked)
	check("said the file's text is not sent", websearch.FILE_NOT_SENT.strip() in answered.text, answered.text[:400])

	# A question in other words than the attached file's is the file's where the model says so, and nothing is searched (found on
	# 2026-12-21: "where do I put my bike?" beside a lease was a question for the internet).
	leasePath = os.path.join(folder, "Lease.txt")
	with open(leasePath, "w", encoding="utf-8") as handle:
		handle.write("Lease of Flat 3.\n\nBicycles are kept in the shed behind the house.\n\nThe rent is 975 dollars a month.\n")
	beside = Script()
	beside.answer = "In the shed behind the house [2]."
	leased, lRuntime, _s, _said = makeSession(EVERYDAY, beside, folder, browserstandin.weatherWeb())
	leased.files.append(chatdocs.Attached(leasePath, documents.read(leasePath), 1))
	for question in ("where do I put my ride?", "what's the price if I leave today?"):
		beside.asked.clear()
		_refused, answered = turn(leased, question)
		check(f"beside a file: {question!r}", not leased.browser.opened and beside.asked[:1] == [["where"]]
			and ["way"] not in beside.asked and "shed behind the house" in answered.text, (beside.asked, answered.text))
		sent = lRuntime.calls[-1][0][-1]["content"]
		check(f"beside a file, given its words: {question!r}", "Bicycles are kept" in sent, sent[-500:])
	# Somewhere else: what the chat did before, the small form for a question about the world, and a search.
	beside.where, beside.way = chatdo.ELSEWHERE, websearch.FROM_KNOWN
	beside.asked.clear()
	_refused, answered = turn(leased, "who wrote Hamlet?")
	check("elsewhere: asked as before", beside.asked[:2] == [["where"], ["way"]] and not leased.browser.opened, beside.asked)
	beside.asked.clear()
	_refused, answered = turn(leased, "what's the weather in Boston today?")
	check("elsewhere: searched", leased.browser.opened and ["way"] not in beside.asked, beside.asked)
	# The user's own words to search are never asked about.
	beside.asked.clear()
	_refused, answered = turn(leased, "search the web for today's weather in Boston")
	check("said to search: not asked where", ["where"] not in beside.asked, beside.asked)
	# A page that is only a picture has no text until it is read: then the question is held against it, and no model is asked
	# where to look ("what is the new rent?" beside a scanned letter went to the internet, 2026-12-21).
	page = documents.model.Block(documents.model.SCANNED, "Page 1 is a picture of a page.", address=documents.model.Address(page=1))
	letter = os.path.join(folder, "Scanned letter.pdf")
	leased.files[:] = [chatdocs.Attached(letter, documents.model.Document(letter, "pdf", "Scanned letter", [page], info={"pages": 1}), 1)]

	def readPages(need, task, record):
		for item, pages in need.items():
			chatpics.pageRead(item.doc, 1, "From the first of June the new rent will be 990 dollars a month.")
			item.pieces = documents.passages.passages(item.doc)

	leased._readPages = readPages
	leased.browser = browserstandin.weatherWeb()
	beside.answer = "The new rent is 990 dollars a month [1]."
	beside.asked.clear()
	_refused, answered = turn(leased, "what is the new rent?")
	check("a scanned page read first", not leased.browser.opened and beside.asked == [None] and "990 dollars" in answered.text,
		(beside.asked, answered.text))
	# No browser (the chat window is closed): said, never a fault.
	leased.files.clear()
	leased.browser = None
	_refused, answered = turn(leased, "search the web for today's weather in Boston")
	check("no browser said", answered.text == websearch.noBrowserText(), answered.text)

	# The very smallest model: chooses a passage, whose words are said as they are.
	tinyScript = Script()
	tiny, tRuntime, _s, _said = makeSession(TINY, tinyScript, folder, browserstandin.weatherWeb())
	_refused, answered = turn(tiny, "what's the weather in Boston today?")
	check("tiny quotes", "word for word:" in answered.text and ["passage"] in tinyScript.asked, answered.text)

	# The chat could not be brought back: said.
	lost = browserstandin.weatherWeb()
	lost.backOk = False
	session.browser = lost
	script.answer = "A high near 41 degrees [1]."
	_refused, answered = turn(session, "what's the weather in Boston today?")
	check("not back said", "NVDA+Alt+Q" in answered.added, answered.added)

	# A robot check in a whole turn: said, nothing more opened, no model asked for an answer.
	calls = len(runtime.calls)
	session.browser = browserstandin.Browser(search={"duckduckgo.com": browserstandin.Page("", "DuckDuckGo",
		"Unfortunately, bots use DuckDuckGo too. Please complete the following challenge.")})
	_refused, answered = turn(session, "search the web for the news today")
	check("robot in a turn", "check for robots" in answered.text and len(session.browser.opened) == 1, answered.text)
	check("robot: no model", len(runtime.calls) == calls)

	# Nothing of any of it in VisionClaw's log.
	debuglog.log("test", "AFTER-THE-CHAT")
	logText = open(debuglog.path(), encoding="utf-8").read()
	for word in ("Boston", "PRIVATE-ENGINE-PROMPT", "forecast.weather.gov", "Hamlet", "diabetes", "duckduckgo.com/?q"):
		check("not in the log", word.lower() not in logText.lower(), word)
	check("log works", "AFTER-THE-CHAT" in logText)
	debuglog.stop()
	check("work folder clean", not os.path.isdir(os.path.join(folder, "work")) or not os.listdir(os.path.join(folder, "work")))
finally:
	try:
		debuglog.stop()
	except Exception:
		pass
	shutil.rmtree(folder, ignore_errors=True)

if failures:
	print(f"\n{len(failures)} failed.")
	sys.exit(1)
print("OK")
