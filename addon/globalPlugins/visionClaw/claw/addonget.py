# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An NVDA add-on that VisionClaw did not write, got for the user from NVDA's Add-on Store or from a GitHub releases page, as plain logic: what the words ask, which
add-on of the Store is meant, which file of a release is the add-on, the question, and every sentence.

The owner on 2026-12-24: "If dependenccies, tools, nvda addons, helpers ... are needed, visionclaw plus visionclaw code plus goose must ask the user, then go get it
and install it". Asked where an add-on VisionClaw did not write may come from, he chose "Store and GitHub releases" (docs/PLAN-attach-and-get.md). What binds it:
- Only where the user's own words ask for an add-on and say where from: the Add-on Store, or a repository at GitHub they name. "Install the add-on ..." without
  that stays what it was, an add-on VisionClaw wrote (the job install_made). A model never names an add-on to get.
- Which add-on of the Store is meant is plain code's: the one whose name or id the words give; where several fit, the user chooses.
- VisionClaw asks first, every time, whatever the settings say. The question says what the Store or GitHub says of the add-on, that nobody at VisionClaw has
  checked it, and that an add-on runs inside NVDA with everything NVDA can do. For one from GitHub it also says that it is not in NVDA's Add-on Store.
- The file is held against the SHA-256 the Store gives, or the size and SHA-256 GitHub gives; a file GitHub gives no checksum for is not downloaded.
- NVDA does the installing, and asks its own question (gui.addonGui.installAddon, read in NVDA's source at release-2026.3.1). VisionClaw never restarts NVDA: NVDA
  asks about that itself. What NVDA answered is read back before anything is said to be installed.
- VisionClaw still never removes, turns on or turns off an add-on it did not write.

No NVDA imports: addongettools.py reads the Store through NVDA's own code and hands the file to NVDA."""
import re

from . import gittool

JOB = "get_addon"
STORE, GITHUB, SEARCH = "store", "github", "search"
ENDING = ".nvda-addon"
MIN_BYTES, MAX_BYTES = 500, 300 * 2 ** 20
MAX_OFFERED = 6
MAX_FOUND = 8
YES, NO, NONE = "Yes, get it", "No", "None of these"

_LEAD = re.compile(r"^(?:(?:please|hey|ok|okay|now)[ ,]+)*(?:(?:can|could|would|will) you (?:please )?|i(?: would|'d) like you to |i (?:want|need) you to )?", re.IGNORECASE)
_ADDON = r"(?:nvda\s+)?add-?ons?"
_GETS = re.compile(r"^(?P<verb>install|download|get|fetch|grab|add|update|upgrade)\b(?:\s+me\b)?", re.IGNORECASE)
_FROM_STORE = re.compile(rf"\s*\b(?:from|in|out of|off)\s+(?:the\s+)?(?:nvda(?:'s)?\s+)?(?:{_ADDON}\s+)?store\b", re.IGNORECASE)
_STORE = re.compile(rf"\b(?:nvda(?:'s)?\s+)?(?:{_ADDON}\s+)?store\b", re.IGNORECASE)
_SEARCHES = re.compile(
	rf"^(?:search|look (?:in|through)|check|browse)\s+(?:the\s+)?(?:nvda(?:'s)?\s+)?(?:{_ADDON}\s+)?store\s+for\s+(?:an?\s+)?(?:{_ADDON}\s+)?(?:for\s+|that\s+\w+\s+|about\s+)?(?P<what>.+)$"
	rf"|^is there (?:an?|any)\s+{_ADDON}\s+(?:for|about)\s+(?P<what2>.+?)\s+in\s+(?:the\s+)?(?:nvda(?:'s)?\s+)?(?:{_ADDON}\s+)?store$", re.IGNORECASE)
_NAME_WORDS = re.compile(rf"\b(?:the|an?|{_ADDON}|called|named|nvda|please|newest|latest|version|of)\b", re.IGNORECASE)


def _said(text):
	return " ".join(str(text or "").split()).rstrip(" .!?")


def wish(text):
	"""An add-on to be got, as the user's own words ask it, or None: {"job": JOB, "from": STORE, GITHUB or SEARCH, "name": the add-on's name or what is looked for,
	"repo": "owner/name" for GitHub, "update": bool}. Kept narrow: the words speak of an add-on and say where it comes from."""
	said = _said(text)
	rest = said[len(_LEAD.match(said).group(0)):]
	if not re.search(rf"\b{_ADDON}\b", rest, re.IGNORECASE):
		return None
	looked = _SEARCHES.match(rest)
	if looked is not None:
		what = (looked.group("what") or looked.group("what2") or "").strip()
		return {"job": JOB, "from": SEARCH, "name": what, "repo": "", "update": False} if what else None
	verb = _GETS.match(rest)
	if verb is None:
		return None
	update = verb.group("verb").lower() in ("update", "upgrade")
	repo = gittool.repoOf(rest)
	if repo:
		return {"job": JOB, "from": GITHUB, "name": repo.split("/")[1], "repo": repo, "update": update}
	where = _FROM_STORE.search(rest)
	if where is None:
		return None
	name = " ".join(_NAME_WORDS.sub(" ", rest[verb.end():where.start()]).split()).strip(" ,\"'")
	return {"job": JOB, "from": STORE, "name": name, "repo": "", "update": update} if name else None


# --- NVDA's Add-on Store ---

def _words(text):
	return [word for word in re.findall(r"[a-z0-9]+", str(text or "").lower())]


def inStore(addons, name):
	"""Which add-ons of the Store a name means: ([the add-ons that are meant], sure). addons: [{"id", "name", ...}], as addongettools.py reads them from NVDA. Sure
	where exactly one has that very name or id; else those whose name or id holds every word of it, the shortest names first."""
	wanted = " ".join(_words(name))
	if not wanted:
		return [], False
	exact = [addon for addon in addons if wanted in (" ".join(_words(addon.get("name"))), " ".join(_words(addon.get("id"))), "".join(_words(addon.get("id"))))]
	if len(exact) == 1:
		return exact, True
	words = wanted.split()
	near = [addon for addon in addons if all(word in _words(addon.get("name")) + _words(addon.get("id")) or word in str(addon.get("id") or "").lower() for word in words)]
	near.sort(key=lambda addon: (len(str(addon.get("name") or "")), str(addon.get("name") or "").lower()))
	return (exact or near)[:MAX_OFFERED], False


def searched(addons, what):
	"""The add-ons of the Store whose name or description is about some words, the best first: for a look that gets nothing."""
	words = [word for word in _words(what) if len(word) > 2 and word not in ("the", "and", "for", "that", "with", "add", "ons", "addon", "nvda", "reads", "does")]
	if not words:
		return []
	scored = []
	for addon in addons:
		name, about = _words(addon.get("name")) + _words(addon.get("id")), _words(addon.get("description"))
		# A name that is made of the words looked for comes before one that only holds them.
		score = sum(3 for word in words if word in name) + sum(1 for word in words if word in about) + (2 if set(_words(addon.get("name"))) <= set(words) else 0)
		if score and all(word in name + about for word in words):
			scored.append((-score, str(addon.get("name") or "").lower(), addon))
	scored.sort(key=lambda item: item[:2])
	return [item[2] for item in scored[:MAX_FOUND]]


def _line(text, most=300):
	return gittool._line(text, most)


def _maker(text):
	"""Who publishes an add-on, without the e-mail addresses that stand beside the names."""
	names = re.sub(r"\s*<[^<>\s]*@[^<>\s,]*>?|(?<!\S)[^\s<>,]+@[^\s<>,]+", "", str(text or ""))
	return re.sub(r"\s+,", ",", _line(names if re.search(r"\w", names) else text)).strip(" ,")


MORE_THERE = "It says more there, which NVDA's Add-on Store reads in full."


def host(url):
	found = re.match(r"https://([^/\s:]+)", str(url or ""))
	return found.group(1).lower() if found else ""


def storeProblem(addon):
	"""Why an add-on of the Store is not got, or "": its file must come over https, with a SHA-256."""
	if not host(addon.get("url")):
		return f"The Add-on Store gives no https address for {addon.get('name')}, so VisionClaw does not download it. Nothing was downloaded."
	if not re.fullmatch(r"[0-9a-fA-F]{64}", str(addon.get("sha256") or "")):
		return f"The Add-on Store gives no checksum for {addon.get('name')}, so VisionClaw cannot tell whether it would arrive whole, and does not download it."
	return ""


RUNS_INSIDE = (
	"An add-on runs inside NVDA and can do whatever NVDA can: it reads what NVDA reads and what you type. Nobody at VisionClaw has checked this add-on or what it does.")
NVDA_ASKS = "After the download NVDA asks its own question before it installs it, and it works once NVDA has been restarted; NVDA asks about that too, and VisionClaw never restarts NVDA by itself."
REMOVED_HOW = "To remove it later: NVDA menu, Tools, Add-on Store, the add-on, Remove. VisionClaw does not remove add-ons it did not write."


def storeQuestion(addon, old=""):
	"""The question before an add-on of the Store is got. Every fact in it is the Store's own."""
	name = addon["name"]
	about, more = gittool.told(addon.get("description"))
	return " ".join(part for part in (
		f"Update the NVDA add-on {name} from version {old} to {addon.get('version')}?" if old else f"Get the NVDA add-on {name}, version {addon.get('version')}, from NVDA's Add-on Store?",
		f"Its publisher is {_maker(addon.get('publisher'))}." if addon.get("publisher") else "",
		f"The Store says of it: {about}" + (f" {MORE_THERE}" if more else "") if about else "",
		f"Its licence is {_line(addon.get('licence'), 60)}." if addon.get("licence") else "The Store states no licence for it.",
		f"It is in the {addon['channel']} channel of the Store." if addon.get("channel") and addon["channel"] != "stable" else "",
		f"Its file comes from {host(addon.get('url'))}, and VisionClaw holds it against the SHA-256 the Store gives: that shows that the file arrived whole, and not what it does.",
		RUNS_INSIDE, NVDA_ASKS, REMOVED_HOW) if part)


def gitQuestion(found):
	"""The question before an add-on is got from a GitHub releases page."""
	return " ".join(part for part in (
		f"Get the NVDA add-on file {found['file']} from GitHub?",
		f"It is {gittool.sizeSaid(found['size'])}, of release {found['version']}" + (f" of {found['published']}" if found["published"] else "") + f" of the repository {found['repo']} at github.com.",
		f"Its maker says of it: {gittool.ended(found['description'])}" if found["description"] else "Its maker says nothing of it on GitHub.",
		f"GitHub states the licence {found['licence']}." if found["licence"] else "GitHub states no licence for it.",
		"This add-on does not come from NVDA's Add-on Store.",
		"VisionClaw holds the file against the size and SHA-256 that GitHub gives: that shows that the file arrived whole, and not who made it or what it does.",
		RUNS_INSIDE, NVDA_ASKS, REMOVED_HOW) if part)


def pick(name, found):
	return (
		f"NVDA's Add-on Store has {len(found)} add-ons that fit {name}. Which one do you mean?",
		[f"{addon['name']}, version {addon.get('version')}" + (f", by {_maker(addon.get('publisher'))}" if addon.get("publisher") else "") for addon in found] + [NONE])


def foundText(what, found):
	"""What a look in the Store found, said whole; nothing is got."""
	if not found:
		return f"NVDA's Add-on Store has no add-on whose name or description is about {what}. Nothing was downloaded."
	lines = [f"NVDA's Add-on Store has {len(found)} add-on{'' if len(found) == 1 else 's'} about {what}:"]
	for addon in found:
		about, more = gittool.told(addon.get("description"), 200)
		lines.append(f"{addon['name']}, version {addon.get('version')}" + (f": {about}" if about else "") + (" There is more in the Store." if more else ""))
	lines.append(f"Nothing was downloaded. To get one, say: install the add-on {found[0]['name']} from the add-on store.")
	return "\n".join(lines)


def assets(release, repo):
	"""The add-on files of a release: ([{"name", "url", "size", "sha256"}], why there is none). Only a file that ends in .nvda-addon, from this very release, with the
	size and the SHA-256 GitHub gives."""
	tag, found, unchecked = str((release or {}).get("tag_name") or ""), [], 0
	for asset in (release or {}).get("assets") or ():
		name = str(asset.get("name") or "")
		if not name.lower().endswith(ENDING) or asset.get("state") not in (None, "uploaded"):
			continue
		digest, size = gittool._DIGEST.match(str(asset.get("digest") or "")), asset.get("size")
		if digest is None or not isinstance(size, int) or not MIN_BYTES <= size <= MAX_BYTES:
			unchecked += 1
			continue
		if asset.get("browser_download_url") == f"https://github.com/{repo}/releases/download/{tag}/{name}":
			found.append({"name": name, "url": asset["browser_download_url"], "size": size, "sha256": digest.group(1)})
	if found:
		return found, ""
	return [], (
		"GitHub gives no checksum for its add-on file, so VisionClaw cannot tell whether it would arrive whole, and does not download it." if unchecked else
		"Its newest release has no file that ends in .nvda-addon.")


LOOKING_STORE = "Looking in NVDA's Add-on Store. Nothing is downloaded before you are asked."
NO_STORE = "NVDA's Add-on Store could not be read just now, so nothing was looked up or downloaded. Try again later, or open it yourself: NVDA menu, Tools, Add-on Store."
NO_ADDONS_HERE = "This copy of NVDA cannot install add-ons: it is the Windows Store version, or it runs where it may not write to the disk. Nothing was downloaded."
SAID_NO = "You said no, so nothing was downloaded."


def notInStore(name):
	return f"NVDA's Add-on Store has no add-on called {name}. To look for one by what it does, say: search the add-on store for, and what you want. Nothing was downloaded."


def sameVersion(name, version):
	return f"The add-on {name} is installed already, in version {version}, which is the one the Add-on Store has. Nothing was downloaded."


def installedText(name, version):
	return (
		f"NVDA took the add-on {name}" + (f", version {version}" if version else "") + ". It works once NVDA has been restarted; NVDA asks you about that itself. "
		"From then on NVDA's Add-on Store lists it, and it is removed there.")


def declinedText(name):
	return (
		f"You said no to NVDA's own question, or NVDA found that the add-on does not fit and told you so: {name} was not installed. The downloaded file was deleted, and nothing was changed.")
