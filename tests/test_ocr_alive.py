# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A text recognition stays in memory until Windows has given its result (ocr.py). Windows calls a function that belongs to NVDA's
recognizer, from a thread of its own; nothing but a circle of references held that recognizer, so Python's tidying could free it
before, and Windows then called into freed memory: NVDA crashed at 20:15 on 2026-12-22, when the screen was described (read in the
crash file: Windows.Media.Ocr, NVDA's nvdaHelperLocalWin10.dll, an address in no module). The stand-in has the references that NVDA's
contentRecog/uwpOcr.py has (release-2026.3.1). No real recognition is run.

  python tests/test_ocr_alive.py
"""
import gc
import sys
import types
import weakref

import harness  # noqa: F401
from PIL import Image

made, given = [], []


class UwpOcr:
	fails = ""

	def recognize(self, pixels, info, onResult):
		self._onResult = onResult

		def callback(result):
			self._onResult(result)
			self._callback = None

		self._callback = callback
		if UwpOcr.fails == "start":
			raise OSError("no recognition")
		if UwpOcr.fails == "first":
			onResult(RuntimeError("UWP OCR initialization failed"))
			return
		# Windows holds only the address of the function, never the object.
		made.append(weakref.ref(self))


recog = types.ModuleType("contentRecog")
recog.uwpOcr, recog.RecogImageInfo = types.SimpleNamespace(UwpOcr=UwpOcr), lambda *args: args
sys.modules["contentRecog"] = recog
sys.modules.setdefault("wx", types.SimpleNamespace(CallAfter=lambda call, *args: call(*args)))
quiet = types.ModuleType("visionClaw.vclog")
quiet.log = types.SimpleNamespace(debugWarning=lambda *args, **more: None, error=lambda *args, **more: None)
sys.modules["visionClaw.vclog"] = quiet
from visionClaw import ocr  # noqa: E402

PICTURE = Image.new("RGB", (40, 20))
WORDS = [[{"x": 4, "y": 2, "width": 20, "height": 8, "text": "Hi"}]]
gc.disable()
try:
	# Two at once, as when a key is pressed twice quickly.
	ocr.recognizeAsync(PICTURE, given.append)
	ocr.recognizeAsync(PICTURE, given.append)
	gc.collect()
	assert len(made) == 2 and all(one() is not None for one in made), "freed while Windows was still reading"
	made[1]()._callback(types.SimpleNamespace(data=WORDS))
	assert given == [[[{"x": 2, "y": 1, "width": 10, "height": 4, "text": "Hi"}]]], given
	gc.collect()
	assert made[0]() is not None, "the other one is still at work"
	made[0]()._callback(RuntimeError("failed"))
	assert given[1] is None
	# What has given its result is let go with the next one, so nothing gathers.
	for _number in range(5):
		ocr.recognizeAsync(PICTURE, given.append)
		made[-1]()._callback(types.SimpleNamespace(data=WORDS))
	gc.collect()
	assert sum(one() is not None for one in made) <= 1, [one() for one in made]
	# One that cannot start is not kept either.
	for UwpOcr.fails in ("start", "first"):
		ocr.recognizeAsync(PICTURE, given.append)
		assert given[-1] is None
	UwpOcr.fails = ""
	ocr.recognizeAsync(PICTURE, given.append)
	assert len(ocr._working) == 1, ocr._working
finally:
	gc.enable()
print("OK")
