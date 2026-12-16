# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Libraries that come with VisionClaw because NVDA's Python does not have them. Each keeps its own licence.

pypdf 7.4.0 (folder pypdf), by the pypdf project (github.com/py-pdf/pypdf), under the BSD 3-Clause licence, whose text
is pypdf/LICENSE. The owner said yes to it on 2026-12-16 (docs/PLAN-chatbot.md, D2), the one exception to "only Python's
standard library", to read PDF files in the VisionClaw chat and the library. From PyPI:
pypdf-7.4.0-py3-none-any.whl, 439,721 bytes, SHA-256
3a424a03c8eb7fee05a7224b74db97f117b2fadb1627bfdee0cf5b27561492e9, checked when it was taken in. Put here by
tools/vendor_pypdf.py, never by hand. Modified for VisionClaw in three ways, by that tool:

1. Every import of pypdf by its own name is relative, so that this copy is imported and nothing is put on sys.path.
2. xmp.py imports xml.dom only where it is there: NVDA's Python does not ship it, and without it XMP metadata is not read.
3. pypdf never looks for, and so never starts, the program jbig2dec (_configuration.py, filters.py).

Nothing else of pypdf is changed. VisionClaw only reads PDF files with it; it writes none.
"""
