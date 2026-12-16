# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Stand-ins for what NVDA gives the chat inside NVDA, made of the same parts of Windows and NVDA, for live scripts that run
outside NVDA (tests/live_chatpics.py):
- lines(image): the words Windows' own OCR (Windows.Media.Ocr, the engine NVDA's contentRecog.uwpOcr asks) reads in a
  picture, in the form VisionClaw's ocr.py gives them: lines of words with their place in the picture's pixels. Run through
  a fixed PowerShell program with psrun.program, as the chat's PDF renderer is. A picture smaller than ocr.py's
  UPSCALE_BELOW_PIXELS is made twice as large first, as ocr.py does.
- mathSpeech(mathml): the words MathCAT, the math speech NVDA 2026.3.1 comes with, says for MathML: NVDA's own
  libmathcat_py.pyd and its Rules folder, loaded from NVDA's folder, read only (source/mathPres/MathCAT/MathCAT.py: SetRulesDir
  first, then SetMathML and GetSpokenText).
Nothing of NVDA is changed. A picture is written for a moment into a folder of the caller's own and deleted again."""
import json
import os
import shutil
import sys
import tempfile

import harness  # noqa: F401

from visionClaw import psrun  # noqa: E402

UPSCALE_BELOW_PIXELS = 1500000
NVDA_FOLDER = r"C:\Program Files\NVDA"

PROGRAM = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$set = ConvertFrom-Json $VCPayload
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
$asOperation = $methods | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Wait-Operation($operation, [Type]$type) {
	$task = $asOperation.MakeGenericMethod($type).Invoke($null, @($operation))
	$null = $task.Wait(-1)
	$task.Result
}
$file = Wait-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync([string]$set.path)) ([Windows.Storage.StorageFile])
$stream = Wait-Operation ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Wait-Operation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Wait-Operation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) { '{"error":"no OCR language"}'; return }
$result = Wait-Operation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
foreach ($line in $result.Lines) {
	$words = @()
	foreach ($word in $line.Words) {
		$r = $word.BoundingRect
		$words += @{ text = $word.Text; x = [int]$r.X; y = [int]$r.Y; width = [int]$r.Width; height = [int]$r.Height }
	}
	ConvertTo-Json -Compress -Depth 4 @{ line = $words }
}
$stream.Dispose()
"""


def lines(image, cancel=None):
	"""Windows' own OCR's lines of words in a picture, as ocr.py gives NVDA's. None where it could not be run."""
	width, height = image.size
	factor = 2 if width * height < UPSCALE_BELOW_PIXELS else 1
	if factor > 1:
		image = image.resize((width * factor, height * factor))
	folder = tempfile.mkdtemp(prefix="vc-winocr-")
	try:
		path = os.path.join(folder, "picture.png")
		image.convert("RGB").save(path)
		done = psrun.program(PROGRAM, json.dumps({"path": path}), timeout=60)
		found = []
		for text in (done.out or "").splitlines():
			text = text.strip()
			if not text.startswith("{"):
				continue
			one = json.loads(text)
			if "error" in one:
				return None
			words = one.get("line") or []
			if isinstance(words, dict):
				words = [words]
			found.append([{"text": word["text"], "x": word["x"] // factor, "y": word["y"] // factor,
				"width": word["width"] // factor, "height": word["height"] // factor} for word in words])
		if done.ended:
			return None
		return found
	finally:
		shutil.rmtree(folder, ignore_errors=True)


_mathcat = None


def mathSpeech(mathml):
	"""MathCAT's words for MathML, from NVDA's own libmathcat_py.pyd; None where it is not here."""
	global _mathcat
	if _mathcat is None:
		if not os.path.isfile(os.path.join(NVDA_FOLDER, "libmathcat_py.pyd")):
			return None
		sys.path.append(NVDA_FOLDER)
		try:
			import libmathcat_py as mathcat
		finally:
			sys.path.remove(NVDA_FOLDER)
		mathcat.SetRulesDir(os.path.join(NVDA_FOLDER, "include", "nvda-mathcat", "assets", "Rules"))
		mathcat.SetPreference("Language", "en")
		_mathcat = mathcat
	try:
		_mathcat.SetMathML(mathml)
		return " ".join(_mathcat.GetSpokenText().split())
	except Exception:
		return None


if __name__ == "__main__":
	from PIL import Image, ImageDraw, ImageFont
	picture = Image.new("RGB", (900, 300), "white")
	draw = ImageDraw.Draw(picture)
	font = ImageFont.truetype("arial.ttf", 48)
	draw.text((40, 40), "PLATFORM 4", fill="black", font=font)
	draw.text((40, 140), "TRAINS TO OXFORD", fill="black", font=font)
	print(lines(picture))
	print(mathSpeech("<math><mi>x</mi><mo>=</mo><mfrac><mn>1</mn><mn>2</mn></mfrac></math>"))
