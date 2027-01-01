# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A web page in a real Linda, in Chromium: what the page's own code says of its controls, inspecting it, a name and a key for
a button without a label, a name the user gives, and a slider that is set. What came of a press or a new value is told by the
page itself, to the small web server of this test."""
import http.server
import os
import shutil
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

import chromiumSession
import pytest
import webSession
from test_visionclaw import _ended
from visionclawRig import Session

TITLE = "Music shop"
PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Music shop</title>
<script>function tell(what) { fetch("/told?" + encodeURIComponent(what)); }</script></head><body>
<h1>Music shop &#127925;</h1>
<button id="mute-song" class="icon mute" onclick="tell('mute')"><svg width="24" height="24" aria-hidden="true"><circle cx="12" cy="12" r="9"/></svg></button>
<button id="shuffle" class="icon" onclick="tell('shuffle')"><svg width="24" height="24" aria-hidden="true"><rect width="20" height="20"/></svg></button>
<p><label for="volume">Volume</label> <input id="volume" type="range" min="0" max="50" step="5" value="10" oninput="tell('volume ' + this.value)"></p>
<p><input id="song" class="find" placeholder="Title to find"></p>
<p><a href="/basket" id="basket"><img src="/pictures/basket.svg?size=30" width="30" height="30"></a></p>
<p id="news" role="status" aria-live="polite">Nothing is playing.</p>
</body></html>"""
# What a search in the chat reads: a page of results, and the pages of two sites. The browser of these tests is told that every
# name under .example is this computer, so nothing goes out.
RESULTS = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>how many legs does a spider have at Search</title></head><body>
<h1>Results</h1><ol><li><a href="http://spiders.example:{port}/legs">The legs of a spider</a><p>All about spiders.</p></li>
<li><a href="http://insects.example:{port}/">Insects and spiders told apart</a><p>Six legs or eight.</p></li></ol></body></html>"""
READ = {"spiders.example": """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>The legs of a spider</title></head><body>
<h1>The legs of a spider</h1><p>Every spider has eight legs, in four pairs, and no wings at all.</p></body></html>""",
	"insects.example": """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Insects and spiders</title></head><body>
<h1>Told apart</h1><p>An insect has six legs, and a spider has eight of them.</p></body></html>"""}
# A page with what shopping and booking have: a product's options, a calendar, seats, and a form that will not send.
ORDERS = "Order a jacket"
DAYS = "".join("<tr>" + "".join(f'<td><button aria-label="{day} March 2027" onclick="choose(this, \'day\')">{day}</button></td>' for day in range(week, week + 7) if day < 32) + "</tr>"
	for week in range(1, 32, 7))
SEATS = "".join(f'<button aria-label="Seat {row}{letter}, {kind}, {free}" onclick="choose(this, \'seat\')"{"" if free == "available" else " disabled"}>{row}{letter}</button> '
	for row in (11, 12) for letter, kind, free in (("A", "window", "taken" if row == 11 else "available"), ("B", "middle", "available"), ("C", "aisle", "available")))
READ["order.localhost"] = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{ORDERS}</title>
<script>function tell(what) {{ fetch("/told?" + encodeURIComponent(what)); }}
function choose(one, kind) {{ for (const other of one.closest("section").querySelectorAll("button")) other.setAttribute("aria-pressed", other === one);
tell(kind + " " + (one.getAttribute("aria-label") || one.textContent)); }}</script></head><body>
<nav aria-label="Main"><a href="/">Home</a> <a href="/help">Help</a></nav><main><h1>{ORDERS}</h1><p>Delivery takes four days.</p>
<section aria-label="Size"><h2>Size</h2><button onclick="choose(this, 'size')" aria-pressed="false">Small</button> <button onclick="choose(this, 'size')" aria-pressed="false">Medium</button>
<button onclick="choose(this, 'size')" aria-pressed="false">Large</button></section>
<section aria-label="Calendar"><h2>March 2027</h2><button aria-label="Previous month">&lt;</button> <button aria-label="Next month">&gt;</button><table>{DAYS}</table></section>
<section aria-label="Seat map"><h2>Your seat on the train</h2>{SEATS}</section>
<h2>Your address</h2><form action="/sent" onsubmit="tell('sent')"><p><label for="who">Your name</label> <input id="who" required aria-invalid="true" aria-describedby="wrong" oninput="tell('name ' + this.value)"></p>
<p id="wrong" role="alert">Please enter your name.</p><button>Send the form</button></form></main></body></html>"""
PICTURE = '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30"><rect width="28" height="20"/></svg>'
NODES = """
	from globalPlugins.visionClaw import fixruntime

	def read():
		import api
		page = api.getFocusObject().treeInterceptor
		return [{key: node[key] for key in ("role", "name", "tag", "cls", "ident", "src", "xml", "live")} for node in fixruntime.pageNodes(page)]
	result = onMain(read)
"""


class Shop:
	def __init__(self, session, address, told, title=TITLE):
		self.session, self.desktop, self.told = session, session.desktop, told
		mark = self.desktop.mark()
		chromiumSession.startChromium(self.desktop, address)
		session.heard(title, since=mark, timeout=30)
		time.sleep(3)

	def key(self, key, *parts, timeout=10):
		mark = self.desktop.mark()
		self.desktop.press(key)
		self.session.heard(*parts, since=mark, timeout=timeout)
		time.sleep(0.5)
		print(f"--- {key}\n" + "\n".join(self.desktop.spokenSince(mark)))
		return "\n".join(self.desktop.spokenSince(mark))

	def fix(self, asked, **fields):
		"""One fix for this page, as VisionClaw makes it for a request: the page is inspected, then it asks."""
		mark = self.desktop.mark()
		number = self.session.begin(f"""
			from globalPlugins.visionClaw.claw import task
			registry, job = visionClaw().orchestrator.registry, task.Task({asked!r})
			result = registry.call(job, "check_access", {{"target": "page", "depth": "quick"}})
			if result[0]:
				result = registry.call(job, "add_fix", {{"asked": {asked!r}, **{fields!r}}})
		""")
		print(f"--- {asked}\n" + self.session.heard("VisionClaw asks", "music.localhost", "Mute song", since=mark, timeout=60))
		time.sleep(0.5)
		self.desktop.press("Return")
		worked, said = self.session.result(number, 90)
		print("worked" if worked else "did not work", said)
		return worked, said

	def was(self, what, timeout=10):
		deadline = time.monotonic() + timeout
		while what not in self.told:
			assert time.monotonic() < deadline, f"the page never told {what!r}, only {self.told}\n{self.session.nvda.describe()}"
			time.sleep(0.05)


@pytest.fixture
def server():
	webSession.requireBrowseLibraries()
	told = []

	class Page(http.server.BaseHTTPRequestHandler):
		def do_GET(self):
			where = urllib.parse.urlsplit(self.path)
			if where.path == "/told":
				told.append(urllib.parse.unquote(where.query))
			name = self.headers.get("Host", "").partition(":")[0]
			kind, text = "text/html; charset=utf-8", READ.get(name, PAGE)
			if name == "search.example" and where.query:  # not for the page's icon
				told.append("search " + where.query)
				text = RESULTS.replace("{port}", str(self.server.server_address[1]))
			elif where.path.endswith(".svg"):
				kind, text = "image/svg+xml", PICTURE
			self.send_response(200)
			self.send_header("Content-Type", kind)
			self.end_headers()
			self.wfile.write(text.encode("utf-8"))

		def log_message(self, *_args):
			pass

	server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
	server.daemon_threads = True
	threading.Thread(target=server.serve_forever, daemon=True).start()
	try:
		yield server.server_address[1], told
	finally:
		server.shutdown()
		server.server_close()


@pytest.fixture
def shop(desktop, tmp_path, monkeypatch, server):
	monkeypatch.setattr(webSession, "_pageTitle", lambda _page: TITLE)
	# Object names are on, as Insert+Alt+B turns them on. Chromium takes every name under localhost to this computer.
	return Shop(Session(desktop, tmp_path, {"iconLabeler": True}), f"http://music.localhost:{server[0]}/", server[1])


def test_fixes(shop):
	session = shop.session
	nodes = session.run(NODES)
	for node in nodes:
		print(node)
	by = {node["ident"]: node for node in nodes if node["ident"]}
	assert {"mute-song", "shuffle", "volume", "song", "basket"} <= set(by), sorted(by)
	mute = by["mute-song"]
	assert (mute["role"], mute["name"], mute["tag"], mute["cls"]) == ("BUTTON", "", "button", ["icon", "mute"]), mute
	assert by["song"]["cls"] == ["find"], by["song"]
	assert "basket.svg" in [node["src"] for node in nodes], nodes
	assert "polite" in [node["live"] for node in nodes], nodes

	worked, said = session.tool("check_access", "check this page for accessibility problems", target="page", depth="quick", timeout=120)
	assert worked and "2 buttons" in said and "no name" in said, said
	# The button that has the focus gets a name, as an add-on for this website, after the question.
	shop.key("Control+Home", TITLE)
	assert "Mute" not in shop.key("Tab", "button")
	worked, said = shop.fix("call the focused control Mute song", kind="name", item="the focused control", key="", name="Mute song")
	assert worked and "Mute song" in said, said
	time.sleep(1)
	# It is said in browse mode and by the control itself, there only.
	shop.key("Control+Home", TITLE)
	shop.key("b", "Mute song", "button")
	assert "Mute song" not in shop.key("b", "button")
	names = session.run("""
		from globalPlugins.visionClaw import fixruntime

		def names():
			import api
			page = api.getFocusObject().treeInterceptor
			return {node["ident"]: page.getNVDAObjectFromIdentifier(*map(int, node["key"])).name or "" for node in fixruntime.pageNodes(page) if node["ident"]}
		result = onMain(names)
	""")
	assert names["mute-song"] == "Mute song" and not names["shuffle"], names
	# A key that presses it from anywhere on the page.
	worked, said = shop.fix("make Control+Shift+F9 press Mute song", kind="press", item="Mute song", key="control+shift+f9", name="")
	assert worked, said
	time.sleep(1)
	assert "mute" not in shop.told
	shop.desktop.press("Control+Shift+F9")
	shop.was("mute")
	_ended(session)


def test_nameAndSlider(shop):
	session = shop.session
	shop.key("Control+Home", TITLE)
	shop.key("b", "button")
	shop.key("b", "button")
	# The user's own name for the button at the cursor.
	shop.key("Insert+alt+n", "VisionClaw name")
	shop.desktop.typeText("Shuffle songs")
	shop.key("Return", "Name saved")
	time.sleep(1)
	shop.key("Control+Home", TITLE)
	assert "Shuffle songs" not in shop.key("b", "button")
	shop.key("b", "Shuffle songs", "button")
	mark = len(shop.told)
	shop.desktop.press("Return")
	shop.was("shuffle")
	assert len(shop.told) == mark + 1, shop.told

	for request, value in (("set the volume to 40", "volume 40"), ("set the volume to 50 percent", "volume 25")):
		worked, said = session.does("set_control", request)
		assert worked and "is now" in said, said
		shop.was(value)
	worked, said = session.does("set_control", "turn the volume up")
	assert worked and "is now" in said, said
	shop.was("volume 35")
	worked, said = session.tool("check_access", "check the focused control", target="control", depth="quick", timeout=120)
	assert "AT-SPI" in said, said
	_ended(session)


def test_anOrder(desktop, tmp_path, monkeypatch, server):
	"""What VisionClaw says of a page and does on it for a request: its layout, a question about it, places, a product's size, a
	date, a seat, why the form will not send, going back and reloading. Each choice is told by the page itself."""
	monkeypatch.setattr(webSession, "_pageTitle", lambda _page: ORDERS)
	shop = Shop(Session(desktop, tmp_path), f"http://order.localhost:{server[0]}/", server[1], ORDERS)
	session, wrong = shop.session, []

	def does(name, request, *parts, told="", **fields):
		mark = session.desktop.mark()
		worked, said = session.does(name, request, timeout=120, **fields)
		end = time.monotonic() + 5
		while told and told not in shop.told and time.monotonic() < end:
			time.sleep(0.1)
		if not worked or [part for part in parts if part.lower() not in said.lower()] or told and told not in shop.told or "NVDA" in said:
			wrong.append((name, request, said, list(shop.told)))
			# Where the user is in Linda then, and what Linda said since the step began.
			focus = session.run("""
				import api
				result = onMain(lambda: [(thing.role.name, thing.name, str(getattr(thing, "states", "")), repr(thing.treeInterceptor), str(getattr(thing, "node", None))) for thing in (api.getFocusObject(), api.getForegroundObject())])
			""")
			print("NOT AS EXPECTED:", focus, session.spoken(mark), session.nvda.describe(), sep="\n")
	# Each block of the page is a line of its own: a heading does not run into the paragraph after it.
	took, (named, text) = session.run("""
		import time
		from globalPlugins.visionClaw import webtools
		began = time.monotonic()
		page = onMain(webtools.pageText)
		result = [time.monotonic() - began, page]
	""")
	print(f"--- the text of the page, read in {took:.3f} seconds\n{named}\n{text}")
	assert {ORDERS, "Delivery takes four days.", "Your address"} <= {line.strip() for line in text.splitlines()} and took < 2, (took, text)
	does("explore_page", "", "heading")
	does("page_outline", "", "Your address")
	does("read_page", "how long does delivery take", "four days")
	does("list_items", "", "Medium", about="button")
	does("go_to_item", "go to the heading Your address", "Your address", first=("list_items",), item="Your address")
	does("go_to_control", "go to the field Your name", "Your name")
	does("form_trouble", "", "your name")
	does("pick_option", "choose the medium size", "Medium", told="size Medium")
	does("pick_option", "is the medium size selected", "Medium")
	does("pick_date", "choose 14 March 2027 in the calendar", "14 March 2027", told="day 14 March 2027")
	does("pick_seat", "pick a free window seat", "12A", told="seat Seat 12A, window, available")
	does("scroll_view", "scroll down a page")
	does("human_check", "is this a check whether I am a person")
	does("fill_field", "type Ann into the field Your name", first=("list_items",), told="name Ann", field="Your name", text="Ann")
	does("click_item", "click Help", first=("list_items",), item="Help")
	time.sleep(2)
	does("page_navigate", "go back one page", ORDERS)
	print("Linda had lost the page:", "told where the focus is" in session.log)
	time.sleep(2)
	does("page_navigate", "reload this page")
	assert not wrong, wrong
	_ended(session)


SEARCH = """
	import wx
	from globalPlugins.visionClaw import chatweb
	from globalPlugins.visionClaw.claw import web, websearch
	web.searchUrl = lambda engine, words: "http://search.example:{port}/?q=" + words.replace(" ", "+")
	dialog = next(one for one in wx.GetTopLevelWindows() if type(one).__name__ == "ChatDialog")
	found = websearch.searchBrowser(chatweb.NvdaBrowser(dialog), "duckduckgo", "how many legs does a spider have", pages=2)
	result = {{"stopped": found.stopped, "pages": [[page.site, page.title, page.text] for page in found.pages], "skipped": found.skipped, "back": found.back}}
"""


def test_aSearchInTheChat(desktop, tmp_path, server):
	"""What the chat does for a question it looks up: the user's own browser opens the search page and two results, Linda reads
	them, and the chat is in front again. Once with the browser closed before, and once with it open behind the chat."""
	port, told = server
	data = Path(tempfile.mkdtemp(prefix=".data-", dir=os.environ["HOME"]))
	(data / "applications").mkdir()
	session = Session(desktop, tmp_path, data=data)
	session.run("onMain(visionClaw().showChat)")
	time.sleep(3)
	# No browser is set to open web addresses here.
	found = session.run(SEARCH.format(port=port), timeout=120)
	print(found)
	assert found["back"] and not found["pages"] and "browser" in found["stopped"], found
	switches = ["--host-resolver-rules=MAP *.example 127.0.0.1", f"--user-data-dir={tmp_path / 'browser'}", *chromiumSession.CHROMIUM_SWITCHES]
	command = " ".join(f'"{part}"' for part in [shutil.which("chromium"), *switches])
	(data / "applications" / "browser.desktop").write_text(
		f"[Desktop Entry]\nType=Application\nName=Browser\nMimeType=x-scheme-handler/http;x-scheme-handler/https;\nExec={command} %U\n", encoding="utf-8")
	chosen = Path(os.environ["XDG_CONFIG_HOME"]) / "mimeapps.list"
	chosen.parent.mkdir(parents=True, exist_ok=True)
	chosen.write_text("[Default Applications]\nx-scheme-handler/http=browser.desktop\nx-scheme-handler/https=browser.desktop\n", encoding="utf-8")
	try:
		for number in range(2):
			started = time.monotonic()
			found = session.run(SEARCH.format(port=port), timeout=180)
			print(f"{time.monotonic() - started:.0f} s: {found}")
			assert not found["stopped"] and found["back"], found
			assert [page[0] for page in found["pages"]] == ["spiders.example", "insects.example"], found
			assert "Every spider has eight legs" in found["pages"][0][2] and "a spider has eight of them" in found["pages"][1][2], found
			assert [one for one in told if one.startswith("search")] == ["search q=how+many+legs+does+a+spider+have"] * (number + 1), told
			time.sleep(2)
		# A page and a search in the user's own browser, for a request.
		mark = desktop.mark()
		worked, said = session.does("web_open", f"open http://spiders.example:{port}/legs", address=f"http://spiders.example:{port}/legs")
		assert worked, said
		session.heard("The legs of a spider", since=mark, timeout=30)
		mark = desktop.mark()
		worked, said = session.does("web_search", "search the web for how many legs does a spider have")
		assert worked, said
		session.heard("have at Search", since=mark, timeout=30)
	finally:
		chosen.unlink()
	_ended(session)
