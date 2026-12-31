# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A document in LibreOffice Writer, formatted and measured (onlinux/writer.py, writerside.py) by what formats and measures one
in Microsoft Word (doctools.py), with a real LibreOffice on a display of its own.

  xvfb-run python3 linux/tests/test_writer.py ADDON SOFFICE FONTS

ADDON is the add-on's folder, SOFFICE the command that starts LibreOffice, FONTS a folder with the Liberation fonts.
"""
import builtins
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest

ADDON, SOFFICE, FONTS = (os.path.abspath(sys.argv.pop(1)) for _ in range(3))
BASE = tempfile.mkdtemp(prefix="vc-writer-")
package = types.ModuleType("visionClaw")
package.__path__ = [os.path.join(ADDON, "globalPlugins", "visionClaw")]
sys.modules["visionClaw"] = package
builtins._ = lambda text: text
sys.modules["addonHandler"] = types.SimpleNamespace(initTranslation=lambda: None)
sys.modules["api"] = types.SimpleNamespace(getFocusObject=lambda: None, getForegroundObject=lambda: None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paper  # noqa: E402
from visionClaw import doctools  # noqa: E402
from visionClaw.claw import debuglog, docformat  # noqa: E402
from visionClaw.claw.tools import ToolError  # noqa: E402
from visionClaw.onlinux import writer  # noqa: E402


LOG = []
debuglog.log = lambda area, text, *_more: LOG.append(text)
SHEET = """<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet">
 <office:body><office:spreadsheet><table:table table:name="Numbers"><table:table-row><table:table-cell office:value-type="float" office:value="1"><text:p>1</text:p></table:table-cell></table:table-row></table:table></office:spreadsheet></office:body>
</office:document>"""


def running():
	"""The number of the process that is LibreOffice, or 0."""
	for name in os.listdir("/proc"):
		if name.isdigit():
			try:
				if os.path.basename(os.readlink(f"/proc/{name}/exe")) == "soffice.bin":
					return int(name)
			except OSError:
				continue
	return 0


class Office:
	"""A LibreOffice with one file open."""

	def __init__(self, path):
		fonts = os.path.join(BASE, "fonts.conf")
		with open(fonts, "w", encoding="utf-8") as f:
			f.write(f'<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>{FONTS}</dir><cachedir>{BASE}/fontcache</cachedir></fontconfig>')
		self.pid = 0
		self.process = subprocess.Popen(
			[SOFFICE, "--norestore", "--nologo", "--nofirststartwizard", f"-env:UserInstallation=file://{BASE}/profile", path],
			env={**os.environ, "HOME": BASE, "FONTCONFIG_FILE": fonts, "SAL_USE_VCLPLUGIN": "gtk3"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
		try:
			self._wait(path)
		except BaseException:
			self.end()
			raise

	def _wait(self, path):
		begun, end = time.monotonic(), time.monotonic() + 120
		while True:
			self.pid = running()
			try:
				if self.pid:
					with writer.inFront(doctools._direct, doctools.front, self.screen()) as found:
						if found[0] == doctools.WORD or not path.endswith(".fodt"):
							return
			except ToolError as fault:
				print(f"after {time.monotonic() - begun:.0f} s: {str(fault)[:60]} {LOG[-1:]}", flush=True)
				if time.monotonic() > end:
					raise AssertionError(f"LibreOffice was not reached: {fault} {self.pid}") from fault
			if time.monotonic() > end:
				raise AssertionError(f"There is no document. LibreOffice is process {self.pid}")
			time.sleep(1)

	def screen(self, app="soffice.bin"):
		return types.SimpleNamespace(where=lambda: (app, "", types.SimpleNamespace(processID=self.pid), types.SimpleNamespace(processID=self.pid)))

	def end(self):
		for name in filter(None, (self.pid, self.process.pid)):
			try:
				os.kill(name, signal.SIGKILL)
			except ProcessLookupError:
				pass
		self.process.wait()
		while running():
			time.sleep(0.1)


def tools(screen, asked):
	"""The two tools, as nvdatools.build gives them what they need. asked: what the user is asked."""
	found = {}
	doctools.register(
		lambda name, _what, fn, _fields, **_more: found.setdefault(name, fn), None, lambda *_a, **_k: None, lambda fn, *args: fn(*args), asked, lambda *_a: None, screen)
	return lambda name, request: found[name](types.SimpleNamespace(request=request, check=lambda: None), "")


class Writer(unittest.TestCase):
	def setUp(self):
		self.path = os.path.join(BASE, "paper.fodt")
		paper.write(self.path)
		self.office = Office(self.path)
		self.addCleanup(self.office.end)
		self.asked = []
		self.tool = tools(self.office.screen(), self.asked.append)

	def test_layout(self):
		said = self.tool("check_layout", "does this fit on one page and do any text boxes overlap")
		print("--- the layout\n" + said)
		self.assertIn("LibreOffice Writer" if "LibreOffice" in said else "Word", said)
		with writer.inFront(doctools._direct, doctools.front, self.office.screen()) as (_kind, title, document, _application):
			facts = doctools.layoutOf(document)
			print(facts)
			self.assertEqual(title, "paper.fodt")
		self.assertGreaterEqual(facts["pages"], 2)
		self.assertGreater(facts["lastLines"], 1)
		self.assertEqual([(shape["name"], shape["kind"], shape["page"]) for shape in facts["shapes"]], [("Note", "text box", 1), ("Remark", "text box", 1)])
		self.assertEqual([names[:2] for names in facts["overlaps"]], [("Note", "Remark")])
		self.assertFalse(any(shape["outside"] for shape in facts["shapes"]))
		note = facts["shapes"][0]["box"]
		self.assertAlmostEqual(note[0], 0.75 * 72 + 72, delta=2)
		self.assertEqual([table["number"] for table in facts["wide"]], [1])
		self.assertAlmostEqual(facts["wide"][0]["over"], 1, delta=0.1)
		self.assertEqual(self.asked, [])

	def test_theWholeText(self):
		"""What the chat reads of the document in front: every paragraph, with its headings, its list and its table."""
		chunks, why = writer.pieces(self.office.pid, "", 10 ** 6)
		self.assertIsNone(why)
		items = [item for chunk in chunks for item in chunk]
		text = "".join(item for item in items if isinstance(item, str))
		for part in ("Foxes and Dogs\n", "Introduction\n", "Sam Example\n", "A point of the list", "Cell 2 says something", *paper.SOURCES):
			self.assertIn(part, text)
		self.assertEqual([item["start"]["level"] for item in items if isinstance(item, dict) and (item.get("start") or {}).get("role") == "heading"], [1, 1])
		self.assertEqual([(item["start"]["table-rownumber"], item["start"]["table-columnnumber"]) for item in items if isinstance(item, dict) and (item.get("start") or {}).get("role") == "tablecell"], [(1, 1), (1, 2)])
		chunks, why = writer.pieces(self.office.pid, "", 100)
		self.assertIsNone(why)

	def test_apa(self):
		said = self.tool("format_document", "format this document in APA style")
		print("--- asked\n" + "\n".join(self.asked) + "\n--- said\n" + said)
		self.assertEqual(len(self.asked), 1)
		self.assertIn("paper.fodt", self.asked[0])
		self.assertIn(docformat.UNDO, said)
		self.assertNotIn("refused", said)
		self.assertNotIn(docformat.NO_SUCH_FONT, said)
		with writer.inFront(doctools._direct, doctools.front, self.office.screen()) as (_kind, _title, document, application):
			whole, setup = document.Content, document.PageSetup
			self.assertEqual((whole.Font.Name, whole.Font.Size, whole.ParagraphFormat.LineSpacingRule), ("Times New Roman", 12, 2))
			self.assertEqual([round(side, 1) for side in (setup.TopMargin, setup.BottomMargin, setup.LeftMargin, setup.RightMargin)], [72] * 4)
			self.assertEqual((round(setup.PageWidth), round(setup.PageHeight)), (612, 792))
			found = doctools._paragraphs(document, True, doctools._direct, lambda: None)
			indents = {}
			for number, facts in enumerate(found, 1):
				one = document.Range(facts["start"], facts["end"]).ParagraphFormat
				indents[facts["text"][:20]] = (round(one.LeftIndent), round(one.FirstLineIndent), facts["level"], facts["table"], facts["list"])
				self.assertEqual(document.Paragraphs.Item(number).Range.Text.strip(), facts["text"])
			print(indents)
			self.assertEqual(indents["Introduction"][:3], (0, 0, 1))
			self.assertEqual(indents[paper.BODY[:20]][:3], (0, 0, 10))  # VisionClaw's sources for APA do not say it, and it tells the user
			self.assertEqual(indents["Sam Example"][:2], (0, 0))
			self.assertTrue(indents["Cell 1 says somethin"][3] and indents["Cell 1 says somethin"][1] == 0)
			self.assertTrue(indents["A point of the list,"][4])
			for source in paper.SOURCES:
				self.assertEqual(indents[source[:20]][:2], (36, -36))
			self.assertFalse(doctools.hasSelection(application))
			self.assertIn("Times New Roman", doctools.fontNames(application))

	def test_firstLines(self):
		said = self.tool("format_document", "indent the first line of each paragraph by half an inch")
		self.assertIn(docformat.UNDO, said)
		self.assertNotIn("refused", said)
		with writer.inFront(doctools._direct, doctools.front, self.office.screen()) as (_kind, _title, document, _application):
			lines = {facts["text"][:20]: round(document.Range(facts["start"], facts["end"]).ParagraphFormat.FirstLineIndent) for facts in doctools._paragraphs(document, True, doctools._direct, lambda: None)}
		print(lines)
		self.assertEqual(lines[paper.BODY[:20]], 36)
		self.assertEqual(lines["Introduction"], 0)
		self.assertEqual(lines["Cell 1 says somethin"], 0)

	def test_nothingChangesWithoutAYes(self):
		def no(_question):
			raise ToolError("You said no.")
		before = self._look()
		with self.assertRaisesRegex(ToolError, "You said no"):
			tools(self.office.screen(), no)("format_document", "double-space all paragraphs")
		self.assertEqual(self._look(), before)
		with self.assertRaises(ToolError) as raised:
			self.tool("format_document", "double-space the selected text")
		self.assertEqual(str(raised.exception), docformat.NO_SELECTION)
		with writer.inFront(doctools._direct, doctools.front, self.office.screen()) as (_kind, _title, _document, application):
			missing = next(name for name in ("Georgia", "Calibri", "Garamond") if name not in doctools.fontNames(application))
		said = self.tool("format_document", f"use the font {missing} for this document")
		self.assertIn("Nothing was changed", said)
		self.assertIn(docformat.NO_SUCH_FONT, said)
		self.assertEqual(self._look(), before)

	def _look(self):
		with writer.inFront(doctools._direct, doctools.front, self.office.screen()) as (_kind, _title, document, _application):
			form = document.Content.ParagraphFormat
			return form.LineSpacingRule, form.SpaceAfter, document.Content.Font.Name

	def test_onlyWhatIsOffered(self):
		"""The program between gives the parts Word has, and nothing of LibreOffice's own."""
		with writer.inFront(doctools._direct, doctools.front, self.office.screen()) as (_kind, _title, document, _application):
			for wrong in (lambda: document.Save, lambda: document.PageSetup.PageColour, lambda: document.Range("x", "y")):
				self.assertRaises(writer.Refused, wrong)
			with self.assertRaises(writer.Refused):
				document.Name = "other"
			self.assertRaises(AttributeError, lambda: document._writer)
			side = document._side
			for name in ("_writer", "__class__"):
				self.assertRaises(writer.Refused, side.ask, {"on": 0, "do": "get", "name": name})
			process = side.process
		self.assertIsNotNone(process.poll(), "the program between ends with the work")


class Other(unittest.TestCase):
	def test_aSpreadsheet(self):
		path = os.path.join(BASE, "numbers.fods")  # a file with commas would ask how to read it first
		with open(path, "w", encoding="utf-8") as f:
			f.write(SHEET)
		office = Office(path)
		self.addCleanup(office.end)
		with self.assertRaises(ToolError) as raised:
			tools(office.screen(), self.fail)("check_layout", "does this fit on one page")
		self.assertEqual(str(raised.exception), docformat.NOT_A_DOCUMENT)

	def test_anotherProgram(self):
		screen = types.SimpleNamespace(where=lambda: ("notepad", "x", types.SimpleNamespace(processID=os.getpid()), None))
		with self.assertRaises(ToolError) as raised:
			tools(screen, self.fail)("format_document", "format this document in APA style")
		self.assertEqual(str(raised.exception), docformat.NOT_A_DOCUMENT)
		with self.assertRaises(ToolError) as raised:
			writer.Office(os.getpid())
		self.assertEqual(str(raised.exception), writer.NOT_REACHED)


if __name__ == "__main__":
	try:
		unittest.main(verbosity=2)
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
