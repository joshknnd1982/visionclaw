# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Builds the documents of the chat's table sets (tests/eval/chat-data.json, chat-data-held.json; Phase 4 of
docs/PLAN-chatbot.md) from what each set says they hold, so that no binary file is kept in git: Excel workbooks and
LibreOffice Calc spreadsheets whose cells carry a number format (money, a percentage, a date, a whole number), a formula
with the value the program kept, or a formula with no value kept; and everything else through tests/chatdocbuild.py (Word,
Writer, Markdown, CSV). A cell in a set is written as:

	12.5                                    a number, General format
	"North"                                 a text
	null                                    nothing
	{"n": 24.5, "fmt": "money"}             a number shown as money ($24.50); "percent" (10%), "int" (1,200)
	{"date": "2026-03-02"}                  a date
	{"f": "F2*G2", "v": 49, "fmt": "money"} a formula with the value kept
	{"f": "IF(C6>1800,\\"Yes\\",\\"No\\")", "s": "Yes"}   a formula whose value is a text
	{"f": "AVERAGE(B2:B5)"}                 a formula with no value kept

	build(spec, folder) -> the file's path
	buildSet(name, folder) -> ({document's key: path}, the set as read)
"""
import datetime
import json
import os
from xml.sax.saxutils import escape

import chatdocbuild
import docbuild
from docbuild import DECL, R, rels, types, writeZip

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
# The style of each format in the workbook's styles below: General, money, percent, a date, a whole number with thousands.
STYLE = {None: 0, "money": 1, "percent": 2, "date": 3, "int": 4}


def _x(text):
	return escape(str(text), {'"': "&quot;"})


def _ref(row, col):
	return chatdocbuild.docbuild_ref(row, col)


def _serial(day):
	"""Excel's serial number of a date (the 1900 system, after 1 March 1900)."""
	return (datetime.date.fromisoformat(day) - datetime.date(1899, 12, 30)).days


def _xlsxCell(ref, value):
	if value is None:
		return ""
	if isinstance(value, bool):
		return f'<c r="{ref}" t="b"><v>{int(value)}</v></c>'
	if isinstance(value, (int, float)):
		return f'<c r="{ref}"><v>{value}</v></c>'
	if isinstance(value, str):
		return f'<c r="{ref}" t="inlineStr"><is><t>{_x(value)}</t></is></c>'
	style = STYLE["date"] if "date" in value else STYLE.get(value.get("fmt"), 0)
	attrs = f' s="{style}"' if style else ""
	if "date" in value:
		return f'<c r="{ref}"{attrs}><v>{_serial(value["date"])}</v></c>'
	if "f" in value:
		formula = f"<f>{_x(value['f'])}</f>"
		if "s" in value:
			return f'<c r="{ref}" t="str"{attrs}>{formula}<v>{_x(value["s"])}</v></c>'
		kept = f"<v>{value['v']}</v>" if "v" in value else ""
		return f'<c r="{ref}"{attrs}>{formula}{kept}</c>'
	return f'<c r="{ref}"{attrs}><v>{value["n"]}</v></c>'


def xlsx(spec, path):
	main = "application/vnd.openxmlformats-officedocument.spreadsheetml"
	parts = {}
	overrides = [("/xl/workbook.xml", f"{main}.sheet.main+xml"), ("/xl/styles.xml", f"{main}.styles+xml")]
	links = [("rIdStyles", "styles", "styles.xml")]
	sheets = ""
	for number, sheet in enumerate(spec["sheets"], 1):
		rows = ""
		for at, row in enumerate(sheet["rows"], 1):
			cells = "".join(_xlsxCell(_ref(at, col), value) for col, value in enumerate(row, 1))
			if cells:
				rows += f'<row r="{at}">{cells}</row>'
		parts[f"xl/worksheets/sheet{number}.xml"] = DECL + f"<worksheet {S}><sheetData>{rows}</sheetData></worksheet>"
		overrides.append((f"/xl/worksheets/sheet{number}.xml", f"{main}.worksheet+xml"))
		links.append((f"rIdSheet{number}", "worksheet", f"worksheets/sheet{number}.xml"))
		sheets += f'<sheet name="{_x(sheet["name"])}" sheetId="{number}" r:id="rIdSheet{number}"/>'
	parts["xl/workbook.xml"] = DECL + f"<workbook {S} {R}><workbookPr/><sheets>{sheets}</sheets></workbook>"
	parts["xl/styles.xml"] = (DECL + f'<styleSheet {S}><numFmts count="1"><numFmt numFmtId="164" formatCode="&quot;$&quot;#,##0.00"/>'
		'</numFmts><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
		'<fills count="1"><fill><patternFill patternType="none"/></fill></fills><borders count="1"><border><left/><right/><top/>'
		'<bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
		'</cellStyleXfs><cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
		'<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
		'<xf numFmtId="10" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
		'<xf numFmtId="14" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
		'<xf numFmtId="3" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs></styleSheet>')
	parts["xl/_rels/workbook.xml.rels"] = rels(*links)
	parts["_rels/.rels"] = rels(("rId1", "officeDocument", "xl/workbook.xml"))
	parts["[Content_Types].xml"] = types(docbuild._DEFAULTS, overrides)
	return writeZip(path, parts)


def _money(number):
	return f"${number:,.2f}"


def _odsFormula(formula):
	"""A formula as LibreOffice writes it: B2*C2 is of:=[.B2]*[.C2], SUM(B2:B5) is of:=SUM([.B2:.B5])."""
	import re
	return "of:=" + re.sub(r"([A-Z]{1,3}\d+)(?::([A-Z]{1,3}\d+))?",
		lambda m: f"[.{m.group(1)}" + (f":.{m.group(2)}" if m.group(2) else "") + "]", formula)


def _odsCell(value):
	if value is None:
		return "<table:table-cell/>"
	if isinstance(value, bool):
		word = "TRUE" if value else "FALSE"
		return f'<table:table-cell office:value-type="boolean" office:boolean-value="{str(value).lower()}"><text:p>{word}</text:p></table:table-cell>'
	if isinstance(value, (int, float)):
		return f'<table:table-cell office:value-type="float" office:value="{value}"><text:p>{value}</text:p></table:table-cell>'
	if isinstance(value, str):
		return f'<table:table-cell office:value-type="string"><text:p>{_x(value)}</text:p></table:table-cell>'
	formula = f' table:formula="{_x(_odsFormula(value["f"]))}"' if "f" in value else ""
	if "date" in value:
		day = datetime.date.fromisoformat(value["date"])
		return (f'<table:table-cell office:value-type="date" office:date-value="{value["date"]}"{formula}>'
			f"<text:p>{day.month:02d}/{day.day:02d}/{day.year}</text:p></table:table-cell>")
	if "s" in value:
		return f'<table:table-cell office:value-type="string"{formula}><text:p>{_x(value["s"])}</text:p></table:table-cell>'
	number = value.get("n", value.get("v"))
	if number is None:
		return f"<table:table-cell{formula}/>"
	fmt = value.get("fmt")
	if fmt == "money":
		return (f'<table:table-cell office:value-type="currency" office:currency="USD" office:value="{number}"{formula}>'
			f"<text:p>{_money(number)}</text:p></table:table-cell>")
	if fmt == "percent":
		return (f'<table:table-cell office:value-type="percentage" office:value="{number}"{formula}>'
			f"<text:p>{number * 100:.2f}%</text:p></table:table-cell>")
	shown = f"{number:,}" if fmt == "int" else f"{number}"
	return f'<table:table-cell office:value-type="float" office:value="{number}"{formula}><text:p>{shown}</text:p></table:table-cell>'


def ods(spec, path):
	mime = "application/vnd.oasis.opendocument.spreadsheet"
	tables = ""
	for sheet in spec["sheets"]:
		rows = "".join("<table:table-row>" + "".join(_odsCell(value) for value in row) + "</table:table-row>"
			for row in sheet["rows"])
		tables += f'<table:table table:name="{_x(sheet["name"])}">{rows}</table:table>'
	content = (DECL + f"<office:document-content {docbuild.ODF_NS}><office:body><office:spreadsheet>{tables}"
		"</office:spreadsheet></office:body></office:document-content>")
	parts = {"content.xml": content, "meta.xml": docbuild._meta(_x(spec.get("title", "")))}
	return docbuild._odfZip(path, mime, parts, [("content.xml", "text/xml"), ("meta.xml", "text/xml")])


def build(spec, folder):
	"""One document of a set, written into folder; its path."""
	path = os.path.join(folder, spec["file"])
	ending = os.path.splitext(path)[1].lower()
	if ending == ".xlsx":
		return xlsx(spec, path)
	if ending == ".ods":
		return ods(spec, path)
	return chatdocbuild.build(spec, folder)


def load(name):
	with open(os.path.join(EVAL, name if name.endswith(".json") else name + ".json"), encoding="utf-8") as handle:
		return json.load(handle)


def buildSet(name, folder):
	"""Every document of a table set, written into folder: ({key: path}, the set as read)."""
	found = load(name)
	os.makedirs(folder, exist_ok=True)
	return {key: build(spec, folder) for key, spec in found["documents"].items()}, found
