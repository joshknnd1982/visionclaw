# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what the models can read up on: notes about NVDA and its add-on system, in small sections that
# are found by their words. The notes are the .md files in claw/knowledge; other sources, like NVDA's own user
# guide, can be added while NVDA runs. No NVDA dependencies.

import os
import re

from .llm import clip
from .memory import score, words

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge")
SECTION_CHARS = 900
_HEADING = re.compile(r"^#{1,3}\s+(.*)$", re.MULTILINE)


def sections(text, source=""):
	"""Split a Markdown text into (title, body, source) at its headings."""
	found = []
	marks = list(_HEADING.finditer(text))
	for i, mark in enumerate(marks):
		end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
		body = text[mark.end():end].strip()
		if body:
			found.append((mark.group(1).strip(), body, source))
	return found


# Notes that are searched only where the words name what they are about. The notes on PowerShell speak of scripts
# and commands, which in NVDA's own notes are something else (a script is a command of NVDA): searched for an
# add-on's writer, they came before the passage that was wanted (found by tests/test_nvda_stub.py on 2026-11-20).
ONLY_FOR = {
	"visionclaw-powershell": re.compile(r"\bpower\s?shell\b|\bcmdlets?\b|\babilit(y|ies)\b", re.IGNORECASE),
	# The notes on tools that can be downloaded speak of commands and installing: only where tools are named.
	"visionclaw-tools": re.compile(r"\b(grep|coreutils|winget|command[- ]line tools?)\b", re.IGNORECASE),
	# The notes on the Janas engine speak of models, memory and drives: only where it, or the best fit, is named.
	"visionclaw-engines": re.compile(
		r"\bjanas\b|\blook ?at ?my ?quant\b|\bbest fit for (?:this|my) (?:computer|pc)\b|\bqwen ?-?4\b.{0,40}\b(?:fits?|computer|pc)\b"
		r"|\b(?:tun(?:e|ed|es|ing)|calibrat\w*|optimi[sz]\w*)\b.{0,30}\b(?:the|your|its|visionclaw'?s?) engine\b(?! of)|\bengine\b.{0,30}\b(?:tuned|tuning|usual settings)\b", re.IGNORECASE),
	# The notes on native helpers speak of programs, building and compilers: only where a native helper is named.
	"visionclaw-native": re.compile(r"\b(native|c\s?\+\+) (deep[- ]query )?helpers?\b|\blast resort\b", re.IGNORECASE),
	# The notes on learning how a window is laid out speak of windows, parts, buttons and shortcuts, which a request for
	# an add-on names too: only where the layout of a window, a quick or deep look or a tour is named.
	"visionclaw-layout": re.compile(
		r"\b(laid out|layouts?|quick look|deep look|deep learn\w*|quick learn\w*|tour of (a|this|the) (window|dialog|program))\b",
		re.IGNORECASE),
	# The notes on words typed in a hurry or heard wrongly (claw/spelling.py, 2026-11-25): only where a question names
	# typing mistakes, spelling or a word heard wrongly.
	"visionclaw-typing": re.compile(r"\btypos?\b|\bmis-?typ\w*|\bmis-?spel\w*|\bspelling\b|\bspelled\b|\bspellers?\b|\bspell ?check\w*|\bmis-?heard\b|\bmis-?hear\w*|\bheard (me |it |that |my \w+ )?wrong(ly)?\b|\b(typing|spelling) (mistakes?|errors?)\b|\btyp\w* (too )?(fast|quickly|in a hurry)\b", re.IGNORECASE),
	# The notes on the VisionClaw chat (docs/PLAN-chatbot.md, 2026-12-16) speak of saving, models, logs and keys: only
	# where a question names the VisionClaw chat itself, never a chat in another program.
	"visionclaw-chat": re.compile(
		r"\bvisionclaw('s)? chat( ?bots?)?\b|\b(your|its) chat ?bots?\b|\bnvda\+alt\+q\b|\bsaved chats?\b"
		r"|\b(talk|chat)\w* (with|to) (the|a|my|your) (model|ai|local model)\b", re.IGNORECASE),
	# The notes on chains of steps speak of steps, running and settings: only where a chain is named (2026-11-24).
	"visionclaw-chains": re.compile(r"\bchains?\b(?!\s+(?:saws?|reactions?|stores?|mail|letters?|link fences?))", re.IGNORECASE)}

# The notes of Phase 8 of docs/skillschain.md, written on 2026-11-21 from Microsoft's pages, from NVDA's own user
# guide and from VisionClaw's own code: what a question must name for each to be asked. They speak of commands,
# scripts and the registry, so each is asked only where its own subject is named (claw/lookup.py uses the same
# gates), and none reaches the writer of an add-on unasked.
_PS = r"\bpower\s?shell\b|\bcmdlets?\b"
GATED = {
	"powershell-basics": re.compile(_PS + r"|\bget-(help|command)\b|\bpipelines?\b", re.IGNORECASE),
	"powershell-files": re.compile(
		_PS + r"|\b(get-childitem|select-string|get-content|set-content|add-content|copy-item|move-item)\b|-literalpath\b|-whatif\b",
		re.IGNORECASE),
	"powershell-processes": re.compile(_PS + r"|\b(get|start|stop)-process\b|\bclosemainwindow\b", re.IGNORECASE),
	"powershell-registry": re.compile(
		r"\bregistry\b|\bhkcu\b|\bhklm\b|\bhkey_\w+\b|\bregedit\b|\b(get|set)-itemproperty(value)?\b", re.IGNORECASE),
	"powershell-uia": re.compile(
		r"\b(automation ?elements?|findall|treescope|root element|fromhandle)\b"
		r"|\b(ui ?automation|uia)\b.{0,80}\b(power\s?shell|scripts?|\.net|outside)\b"
		r"|\b(power\s?shell|scripts?|\.net|outside)\b.{0,80}\b(ui ?automation|uia)\b", re.IGNORECASE),
	"coreutils-for-windows": re.compile(
		r"\bcoreutils\b|\b(unix|linux|gnu)[- ](style )?(tools?|commands?|utilit\w+)\b|\b(grep|ls|cat|sort|find|head|tail|wc)\.exe\b",
		re.IGNORECASE),
	"winget": re.compile(r"\bwinget\b|\bwindows package manager\b|\bapp installer\b", re.IGNORECASE),
	"powershell-errors": re.compile(
		_PS + r"|\bnot recogni[sz]ed as the name of\b|\bnull-valued expression\b|\bcannot find path\b|\bunexpected token\b"
		r"|\bblocked by your antivirus\b|\bparameter cannot be found\b", re.IGNORECASE),
	"powershell-nvda": re.compile(
		r"\bnvda\.ini\b|\bmanifest\.ini\b|\buserconfig\b|\bsystemconfig\b|%appdata%|\bapp ?data\b"
		r"|\b(configuration|config|settings|user configuration) (folder|director(y|ies))\b"
		r"|\b(settings|configuration|config) file\b.{0,30}\bnvda\b|\bnvda'?s? (settings|configuration|config) files?\b"
		r"|\bwhere (does|do) (nvda|add-?ons?)\b.{0,30}\b(keep|store|save|put|live)\b"
		r"|\bwhere (is|are)\b.{0,40}\b(nvda|add-?ons?|profiles?)\b.{0,40}\b(kept|stored|saved|installed|on (the|my) (disk|computer|drive))\b"
		r"|\bnvda\b.{0,30}\b(command[- ]line|start(ed|s)? with(out)? (options?|add-?ons?))\b|--disable-addons\b"
		r"|\buninstall\w*\b.{0,20}\bnvda\b.{0,60}\b(settings|add-?ons?|configuration|removed?|kept?)\b", re.IGNORECASE),
	# How a setting of Windows is read and changed through one of VisionClaw's abilities (written from the abilities).
	"powershell-settings": re.compile(
		r"\bfile extensions?\b|\bhidden files?\b|\b(dark|light) mode\b|\btaskbar\b.{0,30}\b(align\w*|left|cent(re|er)|middle)\b"
		r"|\bmouse\b.{0,30}\b(buttons?|speed|swap\w*|left[- ]handed)\b|\b(repeat (rate|delay)|keys? repeat\w*)\b"
		r"|\btime ?zones?\b|\b(regional|region|date) format\b|\bpower (plans?|schemes?)\b", re.IGNORECASE),
}
ONLY_FOR.update(GATED)


class Knowledge:
	def __init__(self, folder=FOLDER):
		self._folder = folder
		self._sections = None
		# Sources read only when first searched: name -> function returning [(title, body, source)].
		self._lazy = {}

	def addSource(self, name, loader):
		self._lazy[name] = loader

	def replaceSource(self, name, loader):
		"""Read a source again, after what it reads from has changed."""
		if self._sections is not None:
			self._sections = [section for section in self._sections if section[2] != name]
		self._lazy[name] = loader

	def _load(self):
		if self._sections is None:
			self._sections = []
			try:
				names = sorted(os.listdir(self._folder))
			except OSError:
				names = []
			for name in names:
				if name.endswith(".md"):
					with open(os.path.join(self._folder, name), encoding="utf-8") as f:
						self._sections += sections(f.read(), name[:-3])
		for name, loader in list(self._lazy.items()):
			del self._lazy[name]
			try:
				self._sections += loader()
			except Exception:
				pass  # a source that cannot be read is simply not searched
		return self._sections

	def search(self, query, limit=3, least=0.2, sources=None):
		"""The sections that best match, as (title, body, source), best first."""
		scored = []
		for title, body, source in self._load():
			if sources and source not in sources:
				continue
			if source in ONLY_FOR and not ONLY_FOR[source].search(query or ""):
				continue
			# A match in the title counts for more than one in the body.
			s = score(query, body) + 1.5 * score(query, title)
			if source == "guides":
				# The downloaded guides are long and written for programmers; VisionClaw's own short notes,
				# written for small models, win where both fit equally well.
				s *= 0.8
			if s >= least:
				scored.append((s, title, body, source))
		scored.sort(key=lambda x: -x[0])
		return [(title, body, source) for _s, title, body, source in scored[:limit]]

	def text(self, query, limit=3, chars=SECTION_CHARS, sources=None):
		"""The best matching sections as one text for a prompt, or "" if nothing matches."""
		return "\n\n".join(
			f"[{title}]\n{clip(body, chars)}" for title, body, _source in self.search(query, limit, sources=sources))

	def count(self):
		return len(self._load())

	def everything(self, exclude=()):
		"""Every section as (title, body, source), without those of the sources named."""
		return [section for section in self._load() if section[2] not in exclude]


__all__ = ["Knowledge", "sections", "words"]
