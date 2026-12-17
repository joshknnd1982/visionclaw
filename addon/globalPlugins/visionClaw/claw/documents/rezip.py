# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an Office or LibreOffice file (a zip) written again with some of its parts changed, and every other part
# copied exactly as it was packed: its local record and its data byte for byte, and its record in the zip's directory
# with only the place of its local record moved (Phase 7b of docs/PLAN-chatbot.md, 4: "copy every other zip entry
# unchanged"). A changed part is packed as the part was (stored or deflated), under its own name, time and flags, without
# a data descriptor. Python's zipfile only lists the parts; the bytes are copied by plain code from the file itself, as the
# zip format lays them out (PKWARE's APPNOTE.TXT, sections 4.3.7, 4.3.12 and 4.3.16). A zip VisionClaw does not rewrite
# safely (zip64, a part locked with a password, parts that overlap or share bytes, a method other than stored or deflated)
# is refused. No NVDA imports.

import io
import struct
import zipfile
import zlib

from . import model

_LOCAL = b"PK\x03\x04"
_CENTRAL = b"PK\x01\x02"
_END = b"PK\x05\x06"
_END64_LOCATOR = b"PK\x06\x07"
STORED, DEFLATED = 0, 8


class ZipRefused(Exception):
	"""A zip VisionClaw does not rewrite, with the reason in words."""


class Package:
	"""The parts of a zip, read from its bytes, ready to be written again with some parts changed."""

	def __init__(self, data):
		self.data = data
		try:
			archive = zipfile.ZipFile(io.BytesIO(data))
		except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, EOFError) as e:
			raise ZipRefused("it is not a whole zip file") from e
		self.archive = archive
		self.infos = archive.infolist()
		self.byName = {}
		for info in self.infos:
			if info.filename in self.byName:
				raise ZipRefused("it has two parts of the same name")
			if info.flag_bits & 0x1:
				raise ZipRefused("a part of it is locked with a password")
			if info.compress_type not in (STORED, DEFLATED):
				raise ZipRefused("a part of it is packed in a way VisionClaw does not write")
			if info.file_size >= 0xFFFFFFFF or info.compress_size >= 0xFFFFFFFF or info.header_offset >= 0xFFFFFFFF:
				raise ZipRefused("it is a zip of the large kind (zip64), which VisionClaw does not write")
			self.byName[info.filename] = info
		end = data.rfind(_END)
		if end < 0:
			raise ZipRefused("it is not a whole zip file")
		# A zip64 file has its own locator in the 20 bytes right before the end of its directory.
		if end >= 20 and data[end - 20:end - 16] == _END64_LOCATOR:
			raise ZipRefused("it is a zip of the large kind (zip64), which VisionClaw does not write")
		self.end = end
		_sig, _disk, _diskStart, _here, total, size, offset, commentLength = struct.unpack("<4sHHHHIIH", data[end:end + 22])
		if total != len(self.infos) or offset + size > end:
			raise ZipRefused("its list of parts does not agree with itself")
		self.directory = (offset, size)
		# The local records, in the order they are in the file; each runs to where the next begins.
		ordered = sorted(self.infos, key=lambda info: info.header_offset)
		starts = [info.header_offset for info in ordered] + [offset]
		if ordered and ordered[0].header_offset != 0:
			raise ZipRefused("something comes before its first part")
		self.spans = {}
		for at, info in enumerate(ordered):
			begin, stop = starts[at], starts[at + 1]
			if stop <= begin or data[begin:begin + 4] != _LOCAL:
				raise ZipRefused("its parts overlap or are not where its list says")
			nameLength, extraLength = struct.unpack("<HH", data[begin + 26:begin + 30])
			dataStart = begin + 30 + nameLength + extraLength
			if dataStart + info.compress_size > stop:
				raise ZipRefused("a part is longer than the room it has")
			self.spans[info.filename] = (begin, stop, dataStart)
		self.order = [info.filename for info in ordered]
		# The directory's own records, in their order.
		self.central = []
		at = offset
		while at < offset + size:
			if data[at:at + 4] != _CENTRAL:
				raise ZipRefused("its list of parts is damaged")
			nameLength, extraLength, commentLength = struct.unpack("<HHH", data[at + 28:at + 34])
			length = 46 + nameLength + extraLength + commentLength
			name = data[at + 46:at + 46 + nameLength]
			self.central.append((at, length, name))
			at += length
		if len(self.central) != len(self.infos):
			raise ZipRefused("its list of parts does not agree with itself")

	def names(self):
		return [info.filename for info in self.infos]

	def has(self, name):
		return name in self.byName

	def read(self, name, limit=model.MAX_ENTRY_BYTES):
		"""A part's bytes, unpacked, up to limit; ZipRefused where it is larger."""
		info = self.byName.get(name)
		if info is None:
			raise ZipRefused(f"it has no part {name}")
		if info.file_size > limit:
			raise ZipRefused("a part of it is too large to edit")
		with self.archive.open(info) as handle:
			data = handle.read(limit + 1)
		if len(data) > limit:
			raise ZipRefused("a part of it is too large to edit")
		return data

	def _local(self, info, data):
		"""A changed part's local record and its packed data."""
		begin, _stop, _dataStart = self.spans[info.filename]
		head = self.data[begin:begin + 30]
		nameLength, extraLength = struct.unpack("<HH", head[26:30])
		name = self.data[begin + 30:begin + 30 + nameLength]
		extra = self.data[begin + 30 + nameLength:begin + 30 + nameLength + extraLength]
		if info.compress_type == DEFLATED:
			packer = zlib.compressobj(6, zlib.DEFLATED, -15)
			packed = packer.compress(data) + packer.flush()
		else:
			packed = data
		crc = zlib.crc32(data) & 0xFFFFFFFF
		version, flags, method, time, date = struct.unpack("<HHHHH", head[4:14])
		flags &= ~0x0008
		local = (_LOCAL + struct.pack("<HHHHHIIIHH", version, flags, method, time, date, crc, len(packed), len(data),
			nameLength, extraLength) + name + extra)
		return local + packed, (flags, crc, len(packed), len(data))

	def rebuild(self, changed):
		"""The zip's bytes with the parts in changed ({name: new bytes}) changed and every other part as it was."""
		for name in changed:
			if name not in self.byName:
				raise ZipRefused(f"it has no part {name}")
		out = bytearray()
		offsets, facts = {}, {}
		for name in self.order:
			offsets[name] = len(out)
			begin, stop, _dataStart = self.spans[name]
			if name in changed:
				record, facts[name] = self._local(self.byName[name], changed[name])
				out += record
			else:
				out += self.data[begin:stop]
		directory = len(out)
		for at, length, rawName in self.central:
			record = bytearray(self.data[at:at + length])
			# A part's name as zipfile reads it: UTF-8 where its flags say so, else the old code page.
			name = rawName.decode("utf-8" if struct.unpack("<H", record[8:10])[0] & 0x800 else "cp437", "replace")
			if name not in offsets:
				raise ZipRefused("its list of parts names a part that is not there")
			struct.pack_into("<I", record, 42, offsets[name])
			if name in facts:
				flags, crc, packedSize, size = facts[name]
				struct.pack_into("<H", record, 8, flags)
				struct.pack_into("<III", record, 16, crc, packedSize, size)
			out += record
		size = len(out) - directory
		ending = bytearray(self.data[self.end:])
		struct.pack_into("<II", ending, 12, size, directory)
		out += ending
		return bytes(out)


def sameExcept(old, new, changed):
	"""The names of the parts that differ in their packed bytes between two zips, besides the changed ones; [] where every
	other part is the very same, in the same order."""
	before, after = Package(old), Package(new)
	if before.order != after.order:
		return ["the order of the parts"]
	differ = []
	for name in before.order:
		if name in changed:
			continue
		begin, stop, _d = before.spans[name]
		begin2, stop2, _d2 = after.spans[name]
		if old[begin:stop] != new[begin2:stop2]:
			differ.append(name)
	return differ
