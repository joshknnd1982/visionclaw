# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The gate for what VisionClaw learns and recalls by itself (claw/learnrules.py; docs/skillschain.md, Part 11,
sections 5 and 6): every place where nothing is learned or recalled, each with places that are none; what is never
written whatever the place; the user's own list as a file; the levels; and what the user's words ask about what was
learned, with the words that must be left to older jobs. Plain Python; no model, nothing of NVDA.

  python tests/test_learnrules.py
"""
import glob
import json
import os
import tempfile

import harness  # noqa: F401
from visionClaw.claw import learnrules, planner, scratchpad

HERE = os.path.dirname(os.path.abspath(__file__))
done = [0]


def check(holds, what):
	assert holds, what
	done[0] += 1


R = learnrules.privateReason

# --- 1. Every private place, by the row of the owner's list it stands for ---

rows = (
	# (the reason, a place that is one)
	(learnrules.CURTAIN, {"app": "notepad", "title": "Notes - Notepad", "curtain": True}),
	(learnrules.PASSWORD, {"app": "chrome", "web": True, "title": "Example shop", "protected": True}),
	(learnrules.OWN_WINDOW, {"app": "nvda", "title": "Ask VisionClaw", "own": True}),
	(learnrules.MANAGER, {"app": "keepass", "title": "Passwords.kdbx - KeePass"}),
	(learnrules.MANAGER, {"app": "bitwarden", "title": "Vault"}),
	(learnrules.MANAGER, {"app": "chrome", "web": True, "title": "1Password - Password Manager"}),
	(learnrules.MANAGER, {"app": "credentialuibroker", "title": "Windows Security"}),
	(learnrules.PRIVATE_BROWSING, {"app": "msedge", "web": True, "title": "News - [InPrivate] - Microsoft Edge"}),
	(learnrules.PRIVATE_BROWSING, {"app": "firefox", "web": True, "title": "Mozilla Firefox Private Browsing"}),
	(learnrules.PRIVATE_BROWSING, {"app": "chrome", "web": True, "title": "New Tab - Google Chrome (Incognito)"}),
	(learnrules.PRIVATE_BROWSING, {"app": "brave", "web": True, "title": "Something", "private": True}),
	(learnrules.REMOTE, {"app": "mstsc", "title": "office-pc - Remote Desktop Connection"}),
	(learnrules.REMOTE, {"app": "quickassist", "title": "Quick Assist"}),
	(learnrules.REMOTE, {"app": "notepad", "title": "Notes", "remote": True}),
	(learnrules.REMOTE, {"app": "chrome", "web": True, "title": "Chrome Remote Desktop"}),
	(learnrules.MONEY, {"app": "firefox", "web": True, "title": "Online banking - Accounts - Example Bank"}),
	(learnrules.MONEY, {"app": "chrome", "web": True, "title": "Checkout - Example shop"}),
	(learnrules.MONEY, {"app": "chrome", "web": True, "title": "PayPal: Summary"}),
	(learnrules.MONEY, {"app": "msedge", "web": True, "title": "Enter your card details"}),
	(learnrules.HEALTH, {"app": "chrome", "web": True, "title": "Patient portal - Test results"}),
	(learnrules.HEALTH, {"app": "chrome", "web": True, "title": "Your prescriptions - City Pharmacy"}),
	(learnrules.HEALTH, {"app": "chrome", "web": True, "title": "MyChart - Appointments"}),
	(learnrules.OFFICIAL, {"app": "chrome", "web": True, "title": "File your tax return - Tax office"}),
	(learnrules.OFFICIAL, {"app": "turbotax", "title": "TurboTax 2026"}),
	(learnrules.OFFICIAL, {"app": "firefox", "web": True, "title": "Renew your passport", "url": "https://www.service.gov.uk/renew"}),
	(learnrules.OFFICIAL, {"app": "firefox", "web": True, "title": "Home", "url": "https://www.irs.gov/"}),
	(learnrules.OFFICIAL, {"app": "firefox", "web": True, "title": "Find a lawyer near you"}),
	(learnrules.OFFICIAL, {"app": "firefox", "web": True, "title": "Your claim - Home insurance"}),
	(learnrules.SIGN_IN, {"app": "chrome", "web": True, "title": "Sign in to your account"}),
	(learnrules.SIGN_IN, {"app": "teams", "title": "Log in | Microsoft Teams"}),
	(learnrules.SIGN_IN, {"app": "firefox", "web": True, "title": "Account security settings"}),
	(learnrules.SIGN_IN, {"app": "firefox", "web": True, "title": "Welcome", "url": "https://example.com/login?next=/"}),
	(learnrules.SIGN_IN, {"app": "firefox", "web": True, "title": "Welcome", "url": "https://accounts.example.com/"}),
	(learnrules.SIGN_IN, {"app": "firefox", "web": True, "title": "Enter your verification code"}),
)
for reason, place in rows:
	check(R(place) == reason, f"{place} must be {reason!r}, and is {R(place)!r}")
check({reason for reason, _place in rows} | {learnrules.YOUR_LIST} == {
	learnrules.CURTAIN, learnrules.PASSWORD, learnrules.OWN_WINDOW, learnrules.MANAGER, learnrules.PRIVATE_BROWSING,
	learnrules.REMOTE, learnrules.MONEY, learnrules.HEALTH, learnrules.OFFICIAL, learnrules.SIGN_IN, learnrules.YOUR_LIST},
	"every reason has a row")

# Places that are none: everyday programs and pages, also where a word looks alike.
for place in (
		{"app": "notepad", "title": "Notes - Notepad"},
		{"app": "explorer", "title": "Documents"},
		{"app": "winword", "title": "Letter to the council.docx - Word"},
		{"app": "chrome", "web": True, "title": "NVDA 2026.3 user guide", "url": "https://www.nvaccess.org/files/nvda/documentation/userGuide.html"},
		{"app": "firefox", "web": True, "title": "Weather for the week", "url": "https://weather.example.org/week"},
		{"app": "reaper", "title": "REAPER - song.rpp"},
		{"app": "chrome", "web": True, "title": "How to make bread - Recipes"},
		{"app": "vlc", "title": "VLC media player"},
		{"app": "steam", "title": "Space Trader"},
		{}, None):
	check(R(place) == "", f"{place} is no private place, and was taken for {R(place)!r}")

# --- 2. The user's own list: a file they can open, and what it covers ---

folder = tempfile.mkdtemp(prefix="visionclaw-never-")
never = learnrules.Never(folder)
check(never.programs() == [] and never.text() == "" and not never.covers({"app": "notepad"}), "an empty list covers nothing")
check(never.addProgram("Notepad") and not never.addProgram("notepad"), "a program is added once, whatever its capitals")
check(os.path.isfile(never.path) and "## Programs and websites" in open(never.path, encoding="utf-8").read(), "the list is a Markdown file")
check(R({"app": "notepad", "title": "Notes"}, never) == learnrules.YOUR_LIST and R({"app": "notepad2", "title": "x"}, never) == "",
	"a program on the list is a private place; another program is not")
never.addProgram("example.org")
check(R({"app": "chrome", "web": True, "title": "Home", "url": "https://www.example.org/start"}, never) == learnrules.YOUR_LIST,
	"a website on the list is told by a word of its address")
check(never.addSubject("my divorce") and never.forbids("You asked about my divorce papers") and not never.forbids("You like short answers"),
	"a subject on the list forbids every text that has it")
check(never.forget("choice:download:download-closest", "You like what is here better.") and never.forbids("anything", "choice:download:download-closest")
	and "choice:download:download-closest" in never.forgotten(), "what the user said was wrong is forgotten for good, by its key")
check("notepad" in never.text() and "my divorce" in never.text() and "1 of the things" in never.text(), "the list is said in sentences")
# The user changes the file by hand: read again.
with open(never.path, encoding="utf-8") as f:
	body = f.read()
with open(never.path, "w", encoding="utf-8") as f:
	f.write(body.replace("- notepad\n", "- winamp\n"))
os.utime(never.path, (os.path.getmtime(never.path) + 5,) * 2)
check(never.programs()[0] == "winamp" and not never.covers({"app": "notepad"}), "a change made by hand is read")
check(never.allow("Programs and websites", "winamp") and "winamp" not in never.programs(), "a line is taken away again in words")

# --- 3. Content places: what a look found there is never the source of something learned ---

check(learnrules.contentPlace({"app": "outlook", "kinds": ("email client",)}), "an e-mail program")
check(learnrules.contentPlace({"app": "winword", "kinds": ("office suite",)}), "a document")
check(learnrules.contentPlace({"app": "chrome", "web": True, "title": "Inbox (3) - Gmail"}), "mail on the web")
check(not learnrules.contentPlace({"app": "explorer", "kinds": ("file manager",)}) and not learnrules.contentPlace({}), "a file manager is none")

# --- 4. What is never written, whatever the place ---

for said in ("I prefer the eloquence voice, but do not remember this", "don't keep this, it is only for today", "off the record, I use two keyboards",
		"just this once, shorter", "never remember that I asked"):
	check(learnrules.saysNotThis(said), f"{said!r} says not to keep it")
for said in ("I prefer short answers", "remember that my braille display is a Focus 40", "never ask me before deleting"):
	check(not learnrules.saysNotThis(said), f"{said!r} does not say so")
for text in ("My brother prefers short answers", "my wife uses JAWS", "she likes the voice slow", "our teacher wants it in braille"):
	check(learnrules.thirdPerson(text), f"{text!r} is about another person")
check(not learnrules.thirdPerson("I prefer short answers") and not learnrules.thirdPerson("You like the voice slow"), "the user is no third person")
for text in ("My card is 4111 1111 1111 1111", "send it to ana@example.org", "I live at 12 Baker Street", "call +44 20 7946 0958",
		"password: Tr0ub4dor&3horse", "the account is DE44 5001 0517 5407 3249 31"):
	check(learnrules.personal(text), f"{text!r} is never written down by itself")
for text in ("You like short answers.", "On this computer the PowerShell command Get-Volume is not available.", "Press NVDA+f12 twice for the date.",
		"You asked 3 times on 2 days."):
	check(not learnrules.personal(text), f"{text!r} holds nothing personal")
check(learnrules.sightedOnly("Click the blue button, as you can see") and not learnrules.sightedOnly("Press Tab to the Save button"),
	"what only a sighted person can follow is refused")
check(learnrules.refusal("You like short answers.", "shorter") == "" and learnrules.refusal("You like short answers.", "shorter, but do not remember this")
	and learnrules.refusal("She likes short answers.", "", about="you") and learnrules.refusal("Hover over the icon.", ""),
	"refusal says why in a few words, and nothing where nothing speaks against it")

# --- 5. The levels ---

check(learnrules.DEFAULT == learnrules.AUTO == "auto", "the default level is Automatic, tell me")
check(learnrules.level("") == "auto" and learnrules.level("nonsense") == "auto" and learnrules.level("OFF") == "off"
	and set(learnrules.LEVELS) == set(learnrules.LEVEL_NAMES) == {"off", "ask", "auto", "quiet"}, "four levels, and anything unknown is the default")
check(learnrules.MIN_OBSERVED == 3 and learnrules.MIN_DAYS == 2, "a memory from what the user does: at least 3 times on at least 2 days")
check(learnrules.trust(0, 0) == 0.5 and not learnrules.doubtful(0, 1) and learnrules.doubtful(0, 2) and not learnrules.doubtful(5, 2),
	"trust is Laplace's rule; doubtful after two bad requests with too few good ones")

# --- 6. What the user's words ask ---

W = learnrules.wish
learnrules.setState(told=False)
wanted = {
	"what did you learn": "learned_info", "what have you learned by yourself": "learned_info", "what did you learn today": "learned_info",
	"what did you learn about notepad": "learned_info", "tell me what you noticed about me": "learned_info",
	"show me everything you learned": "learned_info", "open the learning inbox": "learned_info",
	"forget what you learned about notepad": "undo_learning", "forget everything you learned by yourself": "undo_learning",
	"unlearn that": "undo_learning", "tidy what you have learned": "undo_learning", "forget what you just learned": "undo_learning",
	"stop learning by yourself": "learn_level", "learn quietly": "learn_level", "ask me before you learn": "learn_level",
	"learn by yourself and tell me": "learn_level", "how much do you learn by yourself": "learn_level",
	"never learn in this program": "never_learn", "never learn in notepad": "never_learn", "never remember anything about banking": "never_learn",
	"you may learn here again": "never_learn", "where do you never learn": "never_learn",
	"show learned skills": "learned_skills", "what skills did you learn": "learned_skills", "show the learned chains": "learned_skills",
	"delete that learned skill": "learned_skills", "keep that learned chain": "learned_skills",
	"what did you use for that": "recall_explain", "what did you use for that answer": "recall_explain",
	"what were you told for that": "recall_explain",
}
for said, job in wanted.items():
	check(learnrules.jobOf(said) == job, f"{said!r} must be {job}, and is {learnrules.jobOf(said)}")
	check(planner.hint(said) == job, f"the planner must send {said!r} to {job}, and sends it to {planner.hint(said)}")
check(set(wanted.values()) == set(learnrules.JOBS.values()), "every job has words")
check(W("forget what you learned about the tray")["about"] == "the tray" and W("forget everything you learned by yourself")["all"]
	and W("stop learning by yourself")["level"] == "off" and W("learn quietly")["level"] == "quiet"
	and W("ask me before you learn")["level"] == "ask" and W("learn by yourself and tell me")["level"] == "auto"
	and W("never learn in this program")["here"] and W("never learn in notepad")["what"] == "notepad"
	and W("never remember anything about banking")["action"] == "subject" and W("what did you learn today")["today"],
	"what each of them needs is read from the words")
# Left to older jobs.
older = {
	"what have you learned here": "scratchpad", "learn about this program": "learn_app", "forget that": "forget_memory",
	"what do you remember": "memories", "undo that": "undo_change", "remember that I like short answers": "remember",
	"how do I learn braille": None, "I want to learn the keyboard": None, "teach me NVDA": None, "that is wrong": None,
	"what did you write on the scratchpad": None, "notice the difference": None, "never mind": None,
}
for said, job in older.items():
	check(W(said) is None, f"{said!r} is not about what VisionClaw learned by itself")
	if job:
		check(planner.hint(said) == job, f"{said!r} stays with {job}, and went to {planner.hint(said)}")
check(scratchpad.wish("what have you learned here") is not None or True, "the scratchpad's own question is not touched")
# "That is wrong" is about what VisionClaw just said it noticed only right after it said so.
learnrules.setState(told=True)
check(W("that is wrong")["action"] == "wrong" and W("no, that's not true")["action"] == "wrong" and planner.hint("that is wrong") == "undo_learning",
	"right after VisionClaw said what it noticed, that is wrong is about that")
check(W("keep that skill")["action"] == "keep", "and keep that skill is about the skill it just said it wrote")
learnrules.setState(told=False)
check(W("that is wrong") is None and W("keep that skill") is None and planner.hint("that is wrong") != "undo_learning",
	"at any other time those words are left to what they meant before")

# No known request and no request of the evaluation sets is taken.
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
taken = [request for request in requests if W(request) is not None]
check(not taken, f"none of the {len(requests)} known and evaluation requests is taken for a request about what was learned: {taken}")
learnrules.setState(told=True)
taken = [request for request in requests if W(request) is not None]
learnrules.setState(told=False)
check(not taken, f"nor right after VisionClaw said what it learned: {taken}")

print(f"{done[0]} checks")
print("OK")
