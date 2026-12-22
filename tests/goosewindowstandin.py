# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Goose's window as it was read from the running Goose (tests/goosewindow.json), as things tests can ask."""
import json
import os

import harness  # noqa: F401
from visionClaw.claw import goosewindow as W

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "goosewindow.json")


class Kept(W.Node):
	"""A thing of a kept window: [role, name, value, states, attributes, children]."""

	def __init__(self, data, up=None, place=()):
		super().__init__()
		self.data, self.up, self.place, self.did, self.number = data, up, place, [], None

	def _fact(self, which):
		if which == "id":
			# A message keeps its id while the page around it changes; which one it is, tells it here.
			return ("message", self.number) if self.number is not None else self.place
		return self.data[("role", "name", "value", "states", "attributes").index(which)]

	def _kids(self):
		made = [Kept(child, self, self.place + (number,)) for number, child in enumerate(self.data[5])]
		for number, child in enumerate(made):
			if W.whose(child.klass):
				child.number = number - len([c for c in made[:number] if not W.whose(c.klass)])
		return made

	def _up(self):
		return self.up

	def press(self):
		self.did.append("pressed")

	def focus(self):
		self.did.append("focused")


def windows():
	with open(FILE, encoding="utf-8") as f:
		return {name: Kept(data) for name, data in json.load(f).items()}


def every(node):
	return W._walk(node, 100000)


def show(name, node):
	for part in every(node):
		if part.role in W.ENTRIES + W.TOGGLES + (W.BUTTON, W.MENUBUTTON):
			new, more = W.nameOf(part)
			mark = "" if part.name or new else "   <<< NO NAME"
			print(f"  {part.role} {part.name!r} -> {new!r}" + (f" + {more!r}" if more else "") + (f" value {W.valueOf(part)!r}" if W.valueOf(part) else "") + mark)


if __name__ == "__main__":
	import sys
	for name, root in windows().items():
		if len(sys.argv) < 2 or name in sys.argv[1:]:
			print("===", name)
			show(name, root)
