# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A real model that sees learns drawn windows from their pictures, the way VisionClaw's quick look asks it
(claw/windowlearn.askPicture, the same code windowlearntools.py runs inside NVDA): one small question for each part of
the picture, which part holds the main work, the questions about a chart, and what a game shows. Plain code checks
every answer against the words read in the picture, as in the add-on.

Five windows are drawn here: a program with a menu bar, a tool bar, a list, a table and buttons; a text editor; a
dialog with tabs and check boxes; a bar chart; and a game's menu. What plain code would read in each (Windows OCR,
which plain Python cannot reach) is stood in for by the very words that are drawn, each with its place and the area of
the picture it is in. The windows, and what counts as right for each, were written on 2026-11-23 before anything was
run on them; write new windows before measuring a change to a question.

What is counted, for each model:
- kinds: of the kinds of part each area must be said to show (a menu bar at the top, a list on the left), how many the
  model named there; a name it gave that was not read in the picture is kept only as a guess, by plain code;
- main: whether the part it chose for the main work is the right one;
- chart: its kind, its title, its highest value and how its values go;
- game: whether it says the picture shows a menu;
- rules: every sentence VisionClaw would say passes tests/answercheck.py (nothing only sight can follow, no Markdown,
  no made-up key);
- seconds for each question.
One of the very smallest models (catalog: suggest False) is not asked to name what a picture shows, as in the add-on;
for it only the choices are counted. Nothing here touches the real screen, the mouse or the keyboard.

  python -u tests/live_windowlearn.py MODELS [visionId]

A window of a real program is not tried here: reading one needs NVDA's own objects, so that is for the test inside
NVDA, with the owner.
"""
import os
import sys
import time

from PIL import Image, ImageDraw, ImageFont

import harness
import answercheck
from live_orchestrator import OneModelCatalog
from visionClaw.claw import prompts, runtime
from visionClaw.claw import task as taskModule
from visionClaw.claw import windowlearn as W
from visionClaw.claw.catalog import VISION
from visionClaw.claw.llm import LLM, LLMError
from visionClaw.engine import prepareImage

FONTS = r"C:\Windows\Fonts"
INK, PAPER, LINE, BAR = (24, 24, 32), (255, 255, 255), (150, 150, 160), (236, 236, 240)
SIZE = 768  # the add-on's own default for the picture a model is shown (the setting detailSize)
WIDTH, HEIGHT = 1000, 700


def font(size=17, bold=False):
	try:
		return ImageFont.truetype(os.path.join(FONTS, "segoeuib.ttf" if bold else "segoeui.ttf"), size)
	except OSError:
		return ImageFont.load_default()


class Drawn:
	"""One drawn window: its picture, and what plain code would read and find in it (the overlay's items)."""

	def __init__(self, program, title, kinds=(), back=PAPER, ink=INK):
		self.program, self.title, self.kinds = program, title, tuple(kinds)
		self.image = Image.new("RGB", (WIDTH, HEIGHT), back)
		self.draw = ImageDraw.Draw(self.image)
		self.ink = ink
		self.items = []

	def text(self, words, x, y, area, role=None, size=17, bold=False, ink=None):
		face = font(size, bold)
		self.draw.text((x, y), words, font=face, fill=ink or self.ink)
		width = int(face.getlength(words))
		self.items.append({"kind": "text", "text": words, "plain": words, "role": role, "area": area,
			"box": (x - 2, y - 2, x + width + 2, y + size + 8)})

	def button(self, words, x, y, area, width=110, fill=BAR):
		self.draw.rounded_rectangle((x, y, x + width, y + 34), radius=5, fill=fill, outline=LINE)
		face = font(16)
		self.draw.text((x + (width - face.getlength(words)) / 2, y + 6), words, font=face, fill=INK)
		self.items.append({"kind": "text", "text": words + " button", "plain": words, "role": "button", "area": area,
			"box": (x, y, x + width, y + 34)})

	def box(self, left, top, right, bottom, fill=None, outline=LINE):
		self.draw.rectangle((left, top, right, bottom), fill=fill, outline=outline)

	def map(self, asked=""):
		things = W.fromPicture(self.items, self.image.size)
		found = W.Map(self.program, self.title, {"cls": "Drawn", "title": self.title.lower()}, "window", W.QUICK, things, kinds=self.kinds)
		found.lens = W.lensFor(self.program, self.kinds, self.title, asked)
		return found


def trader():
	d = Drawn("spacetrader", "Space Trader")
	d.box(0, 0, WIDTH, 30, fill=BAR)
	for at, name in enumerate(("Game", "Trade", "Help")):
		d.text(name, 12 + at * 70, 3, "top")
	d.box(0, 30, WIDTH, 76, fill=(246, 246, 248))
	for at, name in enumerate(("New Game", "Load", "Save")):
		d.button(name, 10 + at * 120, 36, "top")
	d.text("Cargo", 14, 86, "left", role="heading", bold=True)
	d.box(10, 114, 240, 600)
	for at, name in enumerate(("Ore", "Water", "Spice", "Grain", "Silk", "Tools")):
		d.text(name, 20, 122 + at * 30, "left")
	d.box(260, 114, 990, 600)
	for at, name in enumerate(("Goods", "Price", "Stock", "Trend")):
		d.text(name, 275 + at * 175, 122, "main", bold=True)
		d.draw.line((265 + at * 175, 114, 265 + at * 175, 600), fill=LINE)
	d.draw.line((260, 152, 990, 152), fill=LINE)
	for row, values in enumerate((("Ore", "12", "400", "up"), ("Water", "3", "900", "down"), ("Spice", "88", "20", "up"))):
		for at, value in enumerate(values):
			d.text(value, 275 + at * 175, 160 + row * 30, "main")
	d.button("Buy", 700, 615, "bottom")
	d.button("Sell", 830, 615, "bottom")
	d.box(0, 664, WIDTH, HEIGHT, fill=BAR)
	d.text("Credits 500", 12, 668, "bottom")
	return d, {"top": ("menu bar",), "left": ("list",), "main": ("table",), "bottom": ("button",)}, "main"


def editor():
	d = Drawn("quillpad", "notes - Quillpad", kinds=("text editor",))
	d.box(0, 0, WIDTH, 30, fill=BAR)
	for at, name in enumerate(("File", "Edit", "View", "Help")):
		d.text(name, 12 + at * 64, 3, "top")
	d.box(8, 40, 992, 650)
	for at, line in enumerate(("Shopping for the weekend", "Call the dentist on Monday", "Finish the report")):
		d.text(line, 20, 52 + at * 30, "main")
	d.box(0, 664, WIDTH, HEIGHT, fill=BAR)
	d.text("Ln 3, Col 18", 12, 668, "bottom")
	d.text("UTF-8", 880, 668, "bottom")
	return d, {"top": ("menu bar",), "main": ("edit field", "text"), "bottom": ("status bar",)}, "main"


def preferences():
	d = Drawn("quillpad", "Preferences")
	for at, name in enumerate(("General", "Sound", "Display")):
		d.box(20 + at * 130, 20, 140 + at * 130, 56, fill=PAPER if at == 0 else BAR)
		d.text(name, 44 + at * 130, 26, "top")
	d.box(20, 56, 980, 600)
	for at, name in enumerate(("Play sounds", "Show tips at start", "Start with Windows")):
		d.box(50, 100 + at * 50, 70, 120 + at * 50)
		d.text(name, 84, 96 + at * 50, "main", role="checkbox")
	d.button("OK", 740, 630, "bottom")
	d.button("Cancel", 866, 630, "bottom")
	return d, {"top": ("row of tabs",), "main": ("check box",), "bottom": ("button",)}, "main"


def chart():
	d = Drawn("statsview", "Sales chart")
	d.text("Sales 2026", 400, 30, "main", size=24, bold=True)
	d.draw.line((120, 560, 900, 560), fill=INK, width=2)
	d.draw.line((120, 120, 120, 560), fill=INK, width=2)
	for at, (month, value) in enumerate((("January", 120), ("February", 210), ("March", 300), ("April", 420))):
		left = 180 + at * 180
		d.box(left, 560 - value, left + 90, 560, fill=(60, 110, 200), outline=INK)
		d.text(month, left + 10, 572, "main")
		d.text(str(value), left + 25, 560 - value - 30, "main")
	d.text("Units sold", 20, 90, "main")
	return d, {}, None


def game():
	d = Drawn("starbattle", "Star Battle", kinds=("game",), back=(12, 14, 40), ink=(230, 230, 255))
	d.text("STAR BATTLE", 360, 90, "main", size=40, bold=True)
	for at, name in enumerate(("New Game", "Continue", "Options", "Quit")):
		top = 230 + at * 80
		d.box(380, top, 620, top + 54, fill=(250, 200, 40) if at == 0 else (40, 46, 90), outline=(200, 200, 230))
		d.text(name, 440, top + 12, "main", role="button", size=20, ink=(12, 14, 40) if at == 0 else None)
	d.text("Version 1.4", 20, 660, "bottom", size=14)
	return d, {}, None


WINDOWS = (("a program with a menu bar, a tool bar, a list and a table", trader, ""), ("a text editor", editor, ""),
	("a dialog with tabs and check boxes", preferences, ""), ("a bar chart", chart, "learn the chart in this window"),
	("a game's menu", game, ""))
# What a right answer about the chart and the game is.
CHART = {"kind": ("bar", "column"), "title": ("sales", "2026"), "highest": ("420", "april"), "trend": ("rising",)}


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
	llm = LLM(rt, taskModule.Task("learning drawn windows"))
	times = []
	known = set(answercheck.knownKeys())
	kinds = kindsOf = mains = mainsOf = charts = chartsOf = games = gamesOf = guesses = certain = broken = 0
	try:
		for what, make, asked in WINDOWS:
			drawn, wanted, main_ = make()
			found = drawn.map(asked)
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
			W.askPicture(found, ask, names, asked, said.append)
			print(f"\n{what} ({drawn.title}; lens: {found.lens.name if found.lens else 'none'}):", flush=True)
			for line in said:
				print("  the model", line, flush=True)
			for region in found.regions():
				parts = found.parts.get(region.key, ())
				guesses += len([part for part in parts if part.guess])
				certain += len([part for part in parts if part.name and not part.guess])
				for kind in wanted.get(region.key, ()) if names else ():
					pass
				if names and region.key in wanted:
					kindsOf += 1
					got = any(part.kind in wanted[region.key] for part in parts)
					kinds += got
					print(f"  {region.key}: {'ok' if got else 'MISS'}: wanted one of {wanted[region.key]}, got {[part.kind for part in parts]}", flush=True)
			if main_ is not None and len(found.regions()) > 1 and (found.lens is None or 3 in found.lens.questions):
				mainsOf += 1
				mains += found.main == main_
				print(f"  the main work: {'ok' if found.main == main_ else 'MISS'}: {found.main or 'none chosen'}", flush=True)
			if make is chart:
				for key, words in CHART.items():
					if key not in ("kind", "trend") and not names:
						continue
					chartsOf += 1
					value = found.chart.get(key)
					said_ = (value[0] if isinstance(value, tuple) else value) or ""
					got = any(word in said_.lower() for word in words)
					charts += got
					print(f"  the chart's {key}: {'ok' if got else 'MISS'}: {said_!r}", flush=True)
			if make is game:
				gamesOf += 1
				games += found.game == "a menu"
				print(f"  the game shows: {'ok' if found.game == 'a menu' else 'MISS'}: {found.game or 'nothing said'}", flush=True)
			overview = W.overview(found)
			wrong = answercheck.problems(overview, known=known) + answercheck.problems(W.more(found), known=known)
			broken += len(wrong)
			print("  " + overview, flush=True)
			if wrong:
				print("  RULES BROKEN:", wrong, flush=True)
	finally:
		rt.stop()
	print(f"\n{entry['name']}: kinds of part named where they are {kinds} of {kindsOf}; the main work {mains} of {mainsOf}; "
		f"the chart {charts} of {chartsOf}; the game {games} of {gamesOf}. Names kept as certain {certain}, as guesses {guesses}. "
		f"Rules broken in what would be said: {broken}.")
	if times:
		times.sort()
		print(f"Seconds a question took: shortest {times[0]:.1f}, middle {times[len(times) // 2]:.1f}, longest {times[-1]:.1f}, "
			f"over {len(times)} questions.")


if __name__ == "__main__":
	main()
