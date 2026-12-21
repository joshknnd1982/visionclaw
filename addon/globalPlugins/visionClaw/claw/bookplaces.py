# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - where the reader was in each book read aloud in the VisionClaw chat, kept between chats ("where was I", Group
# 8b, idea 10 of docs/PLAN-chatbot.md). The owner chose on 2026-12-17, asked where it should be kept (O7 of the plan): "A
# file of its own". So it is one file in VisionClaw's data folder (FILE), which a portable copy carries with the rest, and it
# holds for each book only:
# - where the reader was: the index of the block the next part read aloud begins at and the character of its line, and how
#   many blocks the book has (to say how far through it is);
# - the day;
# - what tells the book again: its file's name, its size and its SHA-256, never its path;
# never what the book says, not even a chapter's title: those are said from the book itself when it is attached. The user
# hears what it holds and forgets one place or all of them in words (claw/chatkinds.py). Nothing of it is written to
# VisionClaw's log, and it is no memory, so that the memories stay the user's own words. Only a book whose kind is in
# BOOK_KINDS has its place kept. No NVDA imports.

import datetime
import hashlib
import json
import os

from . import safewrite

FILE = "bookplaces.json"
# The kinds of document whose place is kept: an EPUB book. A place in any other kind of document is not kept.
BOOK_KINDS = ("epub",)
# At most this many books' places are kept, the newest; the oldest goes first.
MAX_BOOKS = 200
ABOUT = ("Where you were in each book you read aloud in the VisionClaw chat: for each book only its place (a block's number "
	"and a character in it), the day, and its file's name, size and SHA-256, never its words or where it is kept. In the "
	"chat, say \"which books have you kept my place in\", \"forget my place in\" and the book's name, or \"forget all my "
	"places\".")
# How a book attached is the book a place was kept for: the very same file; the same file under another name; a file of the
# same name that changed since.
SAME, RENAMED, CHANGED = "same", "renamed", "changed"
_PIECE = 1024 * 1024


def isBook(item):
	"""Whether an attached file is a book whose place is kept."""
	doc = getattr(item, "doc", None)
	return doc is not None and getattr(doc, "kind", "") in BOOK_KINDS and bool(getattr(item, "path", ""))


def identity(path, stop=None):
	"""What tells a book again: {"name", "size", "sha256"} of its file, read a piece at a time. None where it cannot be read."""
	try:
		digest = hashlib.sha256()
		with open(path, "rb") as handle:
			while True:
				if stop is not None and (stop.is_set() if hasattr(stop, "is_set") else stop()):
					return None
				piece = handle.read(_PIECE)
				if not piece:
					break
				digest.update(piece)
		return {"name": os.path.basename(path), "size": os.path.getsize(path), "sha256": digest.hexdigest()}
	except OSError:
		return None


class Place:
	"""Where the reader was in one book."""

	__slots__ = ("name", "size", "sha256", "block", "char", "blocks", "day")

	def __init__(self, name, size, sha256, block, char, blocks, day):
		self.name = str(name)
		self.size = int(size)
		self.sha256 = str(sha256)
		self.block = int(block)
		self.char = int(char)
		self.blocks = int(blocks)
		self.day = str(day)

	def data(self):
		return {"name": self.name, "size": self.size, "sha256": self.sha256, "block": self.block, "char": self.char,
			"blocks": self.blocks, "day": self.day}

	def percent(self):
		"""How far through the book, in whole percent."""
		if self.blocks <= 0:
			return 0
		return max(0, min(100, int(round(100 * self.block / self.blocks))))

	def finished(self):
		return self.blocks > 0 and self.block >= self.blocks

	def dayWords(self):
		"""The day in words: "December 15, 2026"."""
		try:
			day = datetime.date.fromisoformat(self.day)
		except ValueError:
			return self.day
		months = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
			"November", "December")
		return f"{months[day.month - 1]} {day.day}, {day.year}"

	def __repr__(self):
		return f"Place({self.name!r}, {self.block}, {self.char}, {self.day})"


def _place(data):
	try:
		return Place(data["name"], data["size"], data["sha256"], data["block"], data.get("char", 0), data.get("blocks", 0),
			data.get("day", ""))
	except (KeyError, TypeError, ValueError):
		return None


class Places:
	"""The file of places. Read when made; every change is written at once, safely. A damaged file is read as empty and is
	written over by the next place kept."""

	def __init__(self, path):
		self.path = path
		self.places = []
		try:
			with open(path, encoding="utf-8") as handle:
				data = json.load(handle)
			for one in data.get("books", []) if isinstance(data, dict) else []:
				place = _place(one)
				if place is not None:
					self.places.append(place)
		except (OSError, ValueError, AttributeError):
			self.places = []

	def _write(self):
		if self.path is None:
			# A private chat's places (chatmore.bookPlaces): in memory only.
			return
		folder = os.path.dirname(self.path)
		if folder:
			os.makedirs(folder, exist_ok=True)
		text = json.dumps({"about": ABOUT, "books": [place.data() for place in self.places]}, ensure_ascii=False, indent="\t")
		safewrite.writeText(self.path, text, encoding="utf-8")

	def all(self):
		"""Every place kept, the newest first."""
		return list(self.places)

	def names(self):
		return [place.name for place in self.places]

	def find(self, book):
		"""(the place kept for a book, how it is that book: SAME, RENAMED or CHANGED), or (None, None)."""
		if not book:
			return None, None
		for place in self.places:
			if place.sha256 == book.get("sha256"):
				return place, (SAME if place.name.lower() == str(book.get("name", "")).lower() else RENAMED)
		for place in self.places:
			if place.name.lower() == str(book.get("name", "")).lower():
				return place, CHANGED
		return None, None

	def named(self, words):
		"""The places of books whose names hold the telling words given (a name with or without its ending)."""
		want = [word for word in _words(words) if word not in _SMALL]
		if not want:
			return []
		found = []
		for place in self.places:
			own = set(_words(os.path.splitext(place.name)[0]))
			if all(word in own for word in want):
				found.append(place)
		return found

	def keep(self, book, block, char, blocks, day):
		"""Keep where the reader is in a book, the newest first; at most MAX_BOOKS. Returns the place."""
		place = Place(book["name"], book["size"], book["sha256"], block, char, blocks,
			day.isoformat() if hasattr(day, "isoformat") else str(day))
		self.places = [one for one in self.places if one.sha256 != place.sha256 and one.name.lower() != place.name.lower()]
		self.places.insert(0, place)
		del self.places[MAX_BOOKS:]
		self._write()
		return place

	def of(self, book):
		"""The place that keep() would take the place of: the same file's, or one of the same name; or None."""
		return next((one for one in self.places if one.sha256 == book["sha256"] or one.name.lower() == book["name"].lower()), None)

	def putBack(self, book, former):
		"""A book's place as it was before a chat that became private: former, or none."""
		self.places = [one for one in self.places if one.sha256 != book["sha256"] and one.name.lower() != book["name"].lower()]
		if former is not None:
			self.places.insert(0, former)
		self._write()

	def forget(self, place):
		"""Forget one place. Whether it was kept."""
		before = len(self.places)
		self.places = [one for one in self.places if not (one.sha256 == place.sha256 and one.name == place.name)]
		if len(self.places) == before:
			return False
		self._write()
		return True

	def forgetAll(self):
		"""Forget every place; how many there were."""
		count = len(self.places)
		self.places = []
		self._write()
		return count


class Private(Places):
	"""The places as a private chat sees them (claw/chatprivate.py): the kept ones, and its own in memory only. Forgetting is
	at the user's own word, so it is done in the file too."""

	def __init__(self, real):
		self.path, self.real, self.places = None, real, list(real.places)

	def forget(self, place):
		gone = Places.forget(self, place)
		return self.real.forget(place) or gone

	def forgetAll(self):
		count = Places.forgetAll(self)
		self.real.forgetAll()
		return count


_SMALL = frozenset(("the", "a", "an", "of", "and", "my", "this", "that", "book", "epub", "in"))


def _words(text):
	import re
	return re.findall(r"[a-z0-9]+", str(text or "").lower())
