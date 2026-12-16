# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - saved chats, as Markdown files the user owns: one file for each chat in the folder chats of VisionClaw's
# data (data/chats/<date>-<title>.md), saved only where the user said yes (the owner, 2026-12-15, D1 of
# docs/PLAN-chatbot.md: "Ask at close", nothing is kept unless he says yes). Each file says at its top what it is; the
# user's words are kept as they wrote them, and VisionClaw's lines with what looks like a secret replaced by [hidden]
# (claw/scrub.py). A file is written safely (claw/safewrite.py), read back to open the chat again, renamed and deleted
# at the user's word. It goes with a portable copy, as everything in the data folder does. Nothing here writes to
# VisionClaw's log: nothing of a chat is logged (the plan, 4.7). No NVDA imports.

import datetime
import os
import re

from . import chat as chatModule
from . import safewrite, scrub

FOLDER = "chats"
HEAD = "# VisionClaw chat: "
ABOUT = (
	"This is a conversation you had with the VisionClaw chat, saved because you said yes when it closed. VisionClaw keeps "
	"it in the folder chats of its data, and reads it again when you open the chat. You may read it, change it or delete "
	"it. What VisionClaw wrote is kept with anything that looked like a secret replaced by [hidden]; your own words are "
	"kept as you wrote them.")
# A turn begins with a heading of its own, numbered, so that a heading inside an answer is never taken for one.
_TURN = re.compile(r"^### (You|VisionClaw), turn (\d+)$")
_SAVED = re.compile(r"^Saved: (.+)$")
_MODEL = re.compile(r"^Model: (.+)$")
# The longest part of a file's name made from its title.
NAME_CHARS = 50


class Saved:
	"""A saved chat as the list shows it: its file, title, when it was saved, and how many messages it holds."""

	__slots__ = ("path", "title", "saved", "turns")

	def __init__(self, path, title, saved, turns):
		self.path, self.title, self.saved, self.turns = path, title, saved, turns

	def label(self):
		return f"{self.title}, saved {self.saved}, {self.turns} messages"


def slug(title):
	"""A file name's part made from a title: letters, digits and dashes."""
	words = re.findall(r"[^\W_]+", str(title or ""), re.UNICODE)
	name = "-".join(words)[:NAME_CHARS].strip("-").lower()
	return name or "chat"


def text(conversation, when=None):
	"""A conversation as the Markdown file keeps it."""
	when = when or datetime.datetime.now()
	title = " ".join(str(conversation.title or "Chat").split())
	lines = [HEAD + title, "", ABOUT, "", f"Saved: {when.strftime('%Y-%m-%d %H:%M')}"]
	model = getattr(conversation, "modelName", "") or conversation.model
	if model:
		lines.append(f"Model: {model}")
	number = 0
	for turn in conversation.turns:
		if turn.role == chatModule.VISIONCLAW and not turn.shown().strip():
			continue
		number += 1
		who = "You" if turn.role == chatModule.YOU else "VisionClaw"
		body = turn.text if turn.role == chatModule.YOU else scrub.clean(turn.shown())
		if turn.role == chatModule.VISIONCLAW and turn.state == chatModule.STOPPED:
			body += "\n\n(Stopped before the answer was complete.)"
		lines += ["", f"### {who}, turn {number}", "", body.rstrip()]
	return "\n".join(lines) + "\n"


def parse(content):
	"""(title, saved, model, [(role, text)]) of a saved chat's text. A file the user changed is read as it is."""
	title, saved, model, turns = "", "", "", []
	current, body, expected = None, [], 1
	for line in str(content or "").splitlines():
		found = _TURN.match(line)
		if found and int(found.group(2)) == expected:
			if current is not None:
				turns.append((current, "\n".join(body).strip()))
			current = chatModule.YOU if found.group(1) == "You" else chatModule.VISIONCLAW
			body, expected = [], expected + 1
			continue
		if current is not None:
			body.append(line)
			continue
		if line.startswith(HEAD) and not title:
			title = line[len(HEAD):].strip()
		elif _SAVED.match(line) and not saved:
			saved = _SAVED.match(line).group(1).strip()
		elif _MODEL.match(line) and not model:
			model = _MODEL.match(line).group(1).strip()
	if current is not None:
		turns.append((current, "\n".join(body).strip()))
	return title, saved, model, turns


class Store:
	"""The saved chats in a folder."""

	def __init__(self, folder):
		self.folder = folder

	def _free(self, title, when):
		base = f"{when.strftime('%Y-%m-%d')}-{slug(title)}"
		path = os.path.join(self.folder, base + ".md")
		number = 2
		while os.path.exists(path):
			path = os.path.join(self.folder, f"{base}-{number}.md")
			number += 1
		return path

	def save(self, conversation, when=None):
		"""Write a chat to its file, a new one the first time, its own after that; returns the path. The file is read
		back, and an error is raised where it does not hold the chat (OSError, ValueError)."""
		when = when or datetime.datetime.now()
		os.makedirs(self.folder, exist_ok=True)
		path = conversation.path if conversation.path and os.path.dirname(conversation.path) == self.folder else None
		path = path or self._free(conversation.title or "Chat", when)
		content = text(conversation, when)
		safewrite.writeText(path, content, encoding="utf-8", newline="\n")
		with open(path, encoding="utf-8") as f:
			if f.read() != content:
				raise ValueError("The saved chat could not be read back as it was written.")
		conversation.path = path
		conversation.saved = True
		return path

	def list(self):
		"""Every saved chat, the newest first."""
		found = []
		try:
			names = os.listdir(self.folder)
		except OSError:
			return []
		for name in names:
			if not name.lower().endswith(".md"):
				continue
			path = os.path.join(self.folder, name)
			try:
				with open(path, encoding="utf-8", errors="replace") as f:
					title, saved, _model, turns = parse(f.read())
			except OSError:
				continue
			found.append(Saved(path, title or os.path.splitext(name)[0], saved, len(turns)))
		found.sort(key=lambda item: (item.saved, os.path.basename(item.path)), reverse=True)
		return found

	def load(self, path):
		"""The saved chat as a conversation, ready to go on with."""
		with open(path, encoding="utf-8", errors="replace") as f:
			title, _saved, model, turns = parse(f.read())
		conversation = chatModule.Conversation()
		for role, body in turns:
			conversation.add(role, body)
		conversation.title = title or conversation.title
		conversation.path = path
		conversation.saved = True
		conversation.savedModel = model
		return conversation

	def rename(self, path, title):
		"""Give a saved chat another title: in the file and in its name. Returns the new path. Nothing is written over."""
		title = " ".join(str(title or "").split())
		if not title:
			raise ValueError("A title is needed.")
		with open(path, encoding="utf-8") as f:
			content = f.read()
		lines = content.splitlines()
		for index, line in enumerate(lines):
			if line.startswith(HEAD):
				lines[index] = HEAD + title
				break
		else:
			lines.insert(0, HEAD + title)
		name = os.path.basename(path)
		datePart = name[:10] if re.match(r"\d{4}-\d{2}-\d{2}", name) else datetime.date.today().strftime("%Y-%m-%d")
		target = os.path.join(self.folder, f"{datePart}-{slug(title)}.md")
		number = 2
		while os.path.exists(target) and os.path.normcase(target) != os.path.normcase(path):
			target = os.path.join(self.folder, f"{datePart}-{slug(title)}-{number}.md")
			number += 1
		safewrite.writeText(path, "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
		if os.path.normcase(target) != os.path.normcase(path):
			os.rename(path, target)
		return target

	def find(self, words):
		"""The saved chats that the user's words name, the best first: the most of their telling words in the title,
		then in the chat itself."""
		asked = [word for word in re.findall(r"[^\W_]+", str(words or "").lower()) if word not in _SMALL]
		if not asked:
			return []
		scored = []
		for item in self.list():
			title = set(re.findall(r"[^\W_]+", item.title.lower()))
			inTitle = sum(1 for word in asked if word in title)
			inText = 0
			if inTitle < len(asked):
				try:
					with open(item.path, encoding="utf-8", errors="replace") as f:
						body = set(re.findall(r"[^\W_]+", f.read().lower()))
					inText = sum(1 for word in asked if word in body)
				except OSError:
					pass
			if inTitle or inText:
				scored.append((inTitle * 10 + inText, item))
		scored.sort(key=lambda pair: -pair[0])
		if not scored:
			return []
		best = scored[0][0]
		return [item for score, item in scored if score == best]


_SMALL = frozenset(("the", "a", "an", "my", "our", "about", "on", "of", "and", "chat", "conversation", "saved", "called",
	"named", "titled", "with", "to", "in"))
