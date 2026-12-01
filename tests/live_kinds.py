# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Question 2 of VisionClaw's quick look at a window (claw/windowlearn.askKinds), with a real model that sees.

Question 2 is asked about a mark in a picture whose kind plain code could not tell (the overlay found something there
but no words on it: an icon, a drawn box, a photo). Six windows are drawn here, new on 2026-11-24 and written before
anything was run on them, with four such marks each (the add-on asks at most four for one window): toolbars of icon
buttons drawn with Windows' own icon font, a pane with a check box, a ticked check box, a slider and a radio button
that have their labels beside them, a photo viewer with a photo, a logo and two arrows, and a mail window with an
avatar. Each mark has the kinds that are right for it. Without question 2 every one of them stays "a picture", so a
mark that is turned into a right kind is a gain, and a mark that is turned into a wrong kind is a harm; a mark left
as it was is neither.

What is counted:
- right: the mark was given a kind that is right for it (a photo that stays a picture counts as right too);
- wrong: it was given a kind that is not;
- left: it stays as it was (the model said picture or text with no name, or gave no usable answer);
- names: of the marks that got a name, how many say what the mark is (a name that was not read in the picture is a
  guess, and is said as one) and how many are made up;
- rules: every sentence VisionClaw would say passes tests/answercheck.py;
- seconds for each question.
Nothing here touches the real screen, the mouse or the keyboard.

  python -u tests/live_kinds.py MODELS [visionId]

A window of a real program is not tried here: reading one needs NVDA's own objects, so that is for the test inside
NVDA, with the owner.
"""
import os
import sys
import time

from PIL import ImageFont

import harness
import answercheck
from live_orchestrator import OneModelCatalog
from live_windowlearn import Drawn, font, INK, PAPER, LINE, BAR, SIZE
from visionClaw.claw import prompts, runtime
from visionClaw.claw import task as taskModule
from visionClaw.claw import windowlearn as W
from visionClaw.claw.catalog import VISION
from visionClaw.claw.llm import LLM, LLMError
from visionClaw.engine import prepareImage

ICONS = os.path.join(r"C:\Windows\Fonts", "segmdl2.ttf")
BLUE, GREEN, GREY, PEACH = (60, 110, 200), (60, 160, 90), (120, 120, 130), (240, 190, 150)


def iconFont(size):
	try:
		return ImageFont.truetype(ICONS, size)
	except OSError:
		return ImageFont.load_default()


class Marked(Drawn):
	"""A drawn window whose marks plain code could not sort: each is an item with no words on it, as the overlay finds
	an icon, a drawn box or a photo, and each has what is right for it."""

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self.truth = {}

	def mark(self, box, area, kinds, names=()):
		self.truth[len(self.items)] = (tuple(kinds), tuple(names))
		self.items.append({"kind": "icon", "box": box, "area": area})

	def glyph(self, code, x, y, area, names, size=44, kinds=("button",)):
		"""An icon button: a square with a glyph of Windows' icon font in it."""
		self.draw.rounded_rectangle((x, y, x + size, y + size), radius=6, fill=BAR, outline=LINE)
		face = iconFont(int(size * 0.55))
		width = face.getlength(chr(code))
		self.draw.text((x + (size - width) / 2, y + size * 0.2), chr(code), font=face, fill=INK)
		self.mark((x, y, x + size, y + size), area, kinds, names)


def toolbarOne():
	d = Marked("notes", "Notes")
	d.box(0, 0, 1000, 30, fill=BAR)
	d.text("File", 12, 3, "top")
	d.text("Edit", 76, 3, "top")
	for at, (code, names) in enumerate(((0xE74E, ("save", "disk", "floppy")), (0xE721, ("search", "find", "magnif")),
			(0xE713, ("settings", "gear", "options")), (0xE74D, ("delete", "trash", "bin", "remove")))):
		d.glyph(code, 10 + at * 56, 40, "top", names)
	d.text("Shopping for the weekend", 20, 120, "main")
	d.text("Call the dentist on Monday", 20, 150, "main")
	return d


def toolbarTwo():
	d = Marked("gallery", "Recipes")
	d.box(0, 0, 1000, 30, fill=BAR)
	d.text("Recipes", 12, 3, "top")
	for at, (code, names) in enumerate(((0xE710, ("add", "new", "plus", "create")), (0xE749, ("print", "printer")),
			(0xE80F, ("home", "house")), (0xE715, ("mail", "email", "envelope", "message")))):
		d.glyph(code, 10 + at * 56, 40, "top", names)
	d.text("Lentil soup", 20, 120, "main", role="heading", bold=True)
	d.text("Cook for twenty minutes", 20, 160, "main")
	return d


def controls():
	d = Marked("settingsview", "Preferences")
	d.text("Notifications", 80, 80, "main")
	d.box(40, 80, 64, 104)
	d.mark((40, 80, 64, 104), "main", ("check box",), ("notifications", "notify"))
	d.text("Dark theme", 80, 140, "main")
	d.box(40, 140, 64, 164)
	d.draw.line((45, 153, 51, 160), fill=INK, width=3)
	d.draw.line((51, 160, 60, 144), fill=INK, width=3)
	d.mark((40, 140, 64, 164), "main", ("check box",), ("dark", "theme"))
	d.text("Volume", 80, 200, "main")
	d.draw.line((200, 212, 400, 212), fill=GREY, width=4)
	d.draw.ellipse((290, 202, 310, 222), fill=BLUE, outline=INK)
	d.mark((196, 200, 404, 224), "main", ("slider",), ("volume",))
	d.text("Wi-Fi", 80, 260, "main")
	d.draw.ellipse((40, 260, 64, 284), outline=INK, width=2)
	d.draw.ellipse((47, 267, 57, 277), fill=INK)
	d.mark((40, 260, 64, 284), "main", ("radio button",), ("wi-fi", "wifi"))
	return d


def photos():
	d = Marked("photoview", "Holiday photos")
	d.box(0, 0, 1000, 30, fill=BAR)
	d.text("Holiday photos", 12, 3, "top")
	d.draw.rectangle((200, 60, 800, 420), fill=(120, 180, 235))
	d.draw.ellipse((650, 80, 730, 160), fill=(255, 220, 80))
	d.draw.polygon(((200, 420), (400, 220), (560, 420)), fill=(90, 120, 90))
	d.draw.polygon(((420, 420), (620, 250), (800, 420)), fill=(70, 100, 70))
	d.mark((200, 60, 800, 420), "main", ("picture",), ())
	d.draw.rectangle((20, 40, 80, 100), fill=(200, 60, 60))
	d.draw.polygon(((50, 50), (70, 90), (30, 90)), fill=PAPER)
	d.mark((20, 40, 80, 100), "top", ("picture",), ())
	d.glyph(0xE72B, 100, 500, "bottom", ("back", "previous", "left"))
	d.glyph(0xE72A, 850, 500, "bottom", ("next", "forward", "right"))
	return d


def mail():
	d = Marked("mailbox", "Inbox")
	d.box(0, 0, 1000, 30, fill=BAR)
	d.text("Inbox", 12, 3, "top")
	d.text("Message from Sam", 120, 60, "main", role="heading", bold=True)
	d.draw.ellipse((30, 50, 90, 110), fill=PEACH, outline=INK)
	d.draw.ellipse((48, 60, 72, 84), fill=(150, 90, 60))
	d.draw.ellipse((40, 86, 80, 130), fill=(150, 90, 60))
	d.mark((30, 50, 90, 110), "main", ("picture",), ())
	d.text("Lunch on Friday?", 120, 100, "main")
	d.glyph(0xE723, 10, 600, "bottom", ("attach", "paperclip", "clip", "file"))
	d.glyph(0xE734, 70, 600, "bottom", ("star", "favorite", "favourite", "flag"))
	d.glyph(0xE72D, 130, 600, "bottom", ("share", "send", "forward"))
	return d


def tools():
	d = Marked("drawtool", "Sketch")
	d.box(0, 0, 1000, 30, fill=BAR)
	d.text("Sketch", 12, 3, "top")
	for at, (code, names) in enumerate(((0xE70F, ("edit", "pen", "pencil", "write", "draw")), (0xE7A7, ("undo", "back")),
			(0xE7A6, ("redo", "forward")), (0xE74E, ("save", "disk", "floppy")))):
		d.glyph(code, 10 + at * 56, 40, "top", names)
	d.box(10, 110, 990, 640)
	return d


WINDOWS = (("a notes toolbar of four icon buttons", toolbarOne), ("a recipes toolbar of four icon buttons", toolbarTwo),
	("a preferences pane with a check box, a ticked check box, a slider and a radio button", controls),
	("a photo viewer with a photo, a logo and two arrows", photos), ("a mail window with an avatar and three icon buttons", mail),
	("a sketch toolbar of four icon buttons", tools))


def main():
	sys.stdout.reconfigure(errors="replace")
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	cat = OneModelCatalog(folder, harness.visionMateData())
	chosen = {"backend": "auto", "visionModel": sys.argv[2] if len(sys.argv) > 2 else "", "coderModel": ""}
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	entry = rt.entry(VISION)
	if entry is None:
		sys.exit("No model found.")
	names = W.mayName(entry)
	print("the model that sees:", entry["name"], "- asked to name what a picture shows:", names, flush=True)
	llm = LLM(rt, taskModule.Task("question 2"))
	times = []
	known = set(answercheck.knownKeys())
	marks = right = wrong = left = named = rightName = madeUp = asked = broken = 0
	try:
		for what, make in WINDOWS:
			drawn = make()
			found = drawn.map("")
			image = drawn.image

			def ask(system, question, form, maxTokens, box=None, image=image):
				started = time.monotonic()
				crop = image
				if box:
					width, height = image.size
					crop = image.crop((int(box[0] * width), int(box[1] * height), int(box[2] * width) + 1, int(box[3] * height) + 1))
				try:
					return llm.json(VISION, prompts.seeing(system), question, form, maxTokens=maxTokens, image=prepareImage(crop, SIZE))
				except LLMError as e:
					print("    the model could not be asked:", e, flush=True)
					return None
				finally:
					times.append(time.monotonic() - started)

			said = []
			W.askPicture(found, ask, names, "", said.append)
			print(f"\n{what} ({drawn.title}):", flush=True)
			for line in said:
				print("  the model", line, flush=True)
				broken += len(answercheck.problems(line, known=known))
			byId = {thing.id: thing for thing in found.things}
			for index, (kinds, words) in sorted(drawn.truth.items()):
				thing = byId.get(index + 1)
				if thing is None:
					continue
				marks += 1
				kind = thing.roleText or "picture"
				changed = thing.role != "GRAPHIC"
				good = kind in kinds
				if changed and good:
					right += 1
				elif changed:
					wrong += 1
				elif "picture" in kinds:
					right += 1
				else:
					left += 1
				verdict = ("RIGHT" if good and (changed or "picture" in kinds) else "WRONG" if changed else "left")
				label = thing.name
				if label and changed:
					named += 1
					ok = any(word in label.lower() for word in words)
					rightName += ok
					madeUp += not ok and bool(words)
				print(f"  mark {index}: wanted {kinds}; now {kind}{' called ' + repr(label) if label else ''}"
					f"{' (a guess)' if thing.guess and label else ''}: {verdict}", flush=True)
	finally:
		rt.stop()
	print(f"\n{entry['name']}: of {marks} marks: right {right}, wrong {wrong}, left as they were {left}. "
		f"Marks given a name {named}: it says what the mark is {rightName}, made up {madeUp}. "
		f"Sentences breaking a rule: {broken}.")
	if times:
		times.sort()
		print(f"Seconds a question took: shortest {times[0]:.1f}, middle {times[len(times) // 2]:.1f}, longest {times[-1]:.1f}, "
			f"over {len(times)} questions.")


if __name__ == "__main__":
	main()
