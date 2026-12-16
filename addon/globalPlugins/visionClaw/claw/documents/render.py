# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the pages of a PDF turned into pictures by Windows' own PDF renderer (Windows.Data.Pdf, part of Windows
# 10 and 11), so that a scanned page that is not one stored picture can be read with OCR. Phase 3 of
# docs/PLAN-chatbot.md; the owner's answer to O2 on 2026-12-16: "Yes, no question": VisionClaw's fixed program may do
# this without asking each time.
# The program is fixed text of VisionClaw's own; the file, the pages and the folder reach it only as data (the
# payload), never as part of the program. It only reads the PDF, and writes the pictures only into a folder of its own
# inside VisionClaw's work folder, which is deleted as soon as the pictures are read into memory, however the turn
# ends; a folder left by NVDA closing in the middle is swept at the next start (clean). Nothing goes online.
# Read on Microsoft Learn on 2026-12-16: Windows.Data.Pdf.PdfDocument.LoadFromFileAsync(IStorageFile), PdfDocument
# .PageCount and GetPage(UInt32), PdfPage.Size and RenderToStreamAsync(IRandomAccessStream, PdfPageRenderOptions),
# PdfPageRenderOptions.DestinationWidth and DestinationHeight, Windows.Storage.StorageFile.GetFileFromPathAsync, and
# System.WindowsRuntimeSystemExtensions.AsTask and WindowsRuntimeStreamExtensions.AsStreamForRead, which Windows
# PowerShell 5.1 reaches through System.Runtime.WindowsRuntime. Tried on the owner's computer the same day: two pages
# in 1.6 seconds. No NVDA imports: the runner that starts PowerShell is handed in (psrun.program on NVDA's side).

import json
import os
import shutil
import tempfile

from . import model

PREFIX = "vc-render-"
# The width of a page's picture in pixels: about 200 dots to the inch for a page of A4 or Letter, enough for OCR.
WIDTH = 1700
# The longest a page may take, and the time to start.
PAGE_SECONDS = 8
START_SECONDS = 20
MAX_PAGES = 200

PROGRAM = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$set = ConvertFrom-Json $VCPayload
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
$null = [Windows.Data.Pdf.PdfPageRenderOptions, Windows.Data.Pdf, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
$asOperation = $methods | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$asAction = $methods | Where-Object { $_.Name -eq 'AsTask' -and -not $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | Select-Object -First 1
function Wait-Operation($operation, [Type]$type) {
	$task = $asOperation.MakeGenericMethod($type).Invoke($null, @($operation))
	$null = $task.Wait(-1)
	$task.Result
}
function Wait-Action($action) {
	$task = $asAction.Invoke($null, @($action))
	$null = $task.Wait(-1)
}
try {
	$file = Wait-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync([string]$set.path)) ([Windows.Storage.StorageFile])
	$pdf = Wait-Operation ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
} catch {
	'{"error":' + (ConvertTo-Json ([string]$_.Exception.InnerException.Message + ' ' + [string]$_.Exception.Message)) + '}'
	return
}
'{"pages":' + $pdf.PageCount + '}'
foreach ($number in $set.pages) {
	if ($number -lt 1 -or $number -gt $pdf.PageCount) { continue }
	$page = $pdf.GetPage([uint32]($number - 1))
	$options = New-Object Windows.Data.Pdf.PdfPageRenderOptions
	$size = $page.Size
	$width = [double]$set.width
	if ($size.Width -gt 0) { $options.DestinationWidth = [uint32]$width; $options.DestinationHeight = [uint32]([math]::Round($width * $size.Height / $size.Width)) }
	$stream = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
	Wait-Action ($page.RenderToStreamAsync($stream, $options))
	$out = Join-Path ([string]$set.folder) ('page-' + $number + '.png')
	$reader = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream.GetInputStreamAt(0))
	$target = [System.IO.File]::Create($out)
	try { $reader.CopyTo($target) } finally { $target.Dispose(); $reader.Dispose() }
	$page.Dispose()
	'{"page":' + $number + ',"file":' + (ConvertTo-Json $out) + '}'
}
"""


def clean(work):
	"""Take away what a rendering left in the work folder when NVDA closed in the middle; only VisionClaw's own folders,
	by their prefix. Returns how many were taken away."""
	count = 0
	try:
		names = os.listdir(work)
	except OSError:
		return 0
	for name in names:
		if name.startswith(PREFIX) and os.path.isdir(os.path.join(work, name)):
			shutil.rmtree(os.path.join(work, name), ignore_errors=True)
			count += 1
	return count


class Renderer:
	"""Pages of a PDF made pictures with the fixed program. runner(program, payload, stop, seconds) runs it and returns
	(what it wrote, what it wrote as errors): psrun.program on NVDA's side, a stand-in in tests."""

	def __init__(self, work, runner):
		self.work = work
		self.runner = runner

	def render(self, path, pages, width=WIDTH, stop=None):
		"""The pictures of the pages asked for, as {page number: PIL image}, loaded into memory; the folder they were
		written to is deleted before this returns. Raises model.Stopped, or model.DocumentError with a sentence."""
		from PIL import Image
		model.check(stop)
		name = os.path.basename(path)
		pages = [int(number) for number in pages][:MAX_PAGES]
		os.makedirs(self.work, exist_ok=True)
		folder = tempfile.mkdtemp(prefix=PREFIX, dir=self.work)
		said = "page " + str(pages[0]) if len(pages) == 1 else f"{len(pages)} pages"
		try:
			payload = json.dumps({"path": os.path.abspath(path), "pages": pages, "width": int(width), "folder": folder})
			out, err = self.runner(PROGRAM, payload, stop, START_SECONDS + PAGE_SECONDS * len(pages))
			model.check(stop)
			found, problem = {}, ""
			real = os.path.realpath(folder)
			for line in (out or "").splitlines():
				line = line.strip()
				if not line.startswith("{"):
					continue
				try:
					item = json.loads(line)
				except ValueError:
					continue
				if item.get("error"):
					problem = " ".join(str(item["error"]).split())
				target = item.get("file")
				if not target or item.get("page") not in pages:
					continue
				target = os.path.realpath(target)
				if os.path.dirname(target) != real:
					continue
				with Image.open(target) as image:
					image.load()
					found[item["page"]] = image.convert("RGB")
			if not found:
				reason = problem or " ".join((err or "").split())[:300] or "it gave no picture"
				raise model.DocumentError(f"Windows could not turn {said} of {name} into a picture: {reason}.")
			return found
		except model.DocumentError:
			raise
		except model.Stopped:
			raise
		except OSError as e:
			raise model.DocumentError(f"Windows could not turn {said} of {name} into a picture: {e}.") from e
		finally:
			shutil.rmtree(folder, ignore_errors=True)
