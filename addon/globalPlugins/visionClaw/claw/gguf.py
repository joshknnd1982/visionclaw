# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a model file's own facts, read from the head of its GGUF file: its architecture, how many layers it has,
# how many attention heads and how long each is. claw/reading.py works out from them how much memory each token of a
# question takes, so that a question never needs more context than this computer can hold for that model.
# Only the head of the file is read, never the model itself, and nothing is written. The layout was read on 2026-12-04
# in ggml's own description of the format (docs/gguf.md in github.com/ggml-org/ggml): the bytes "GGUF", a version
# (uint32), the number of tensors and of key-value pairs (uint64 each, little-endian), then each pair as a string key
# (uint64 length, then UTF-8), a value type (uint32) and the value; an array is its element type (uint32), its count
# (uint64), then the elements. The same day it was tried on the four model files on the owner's computer.
# No NVDA imports.

import os
import struct
import threading

MAGIC = b"GGUF"
# The value types of the format, with how plain code reads each one; 8 is a string, 9 an array.
_SCALARS = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
STRING, ARRAY = 8, 9
# Limits that only stop a broken or strange file from being read on for ever: a real model file is far inside them.
MAX_PAIRS = 100000
MAX_STRING = 1 << 24
MAX_COUNT = 1 << 26
# An array of numbers is kept only up to this many: a value for each layer is no longer than this.
KEPT_ARRAY = 1024
# The keys whose values are kept: the architecture, and the architecture's own keys (a key that begins with its name).
ARCHITECTURE = "general.architecture"

_cache = {}
_lock = threading.Lock()


class _Broken(Exception):
	pass


def _read(f, size):
	data = f.read(size)
	if len(data) != size:
		raise _Broken("the file ends too early")
	return data


def _string(f, keep=True):
	length, = struct.unpack("<Q", _read(f, 8))
	if length > MAX_STRING:
		raise _Broken("a text is too long")
	if not keep:
		f.seek(length, os.SEEK_CUR)
		return None
	return _read(f, length).decode("utf-8", "replace")


def _value(f, kind, keep):
	if kind == STRING:
		return _string(f, keep)
	if kind == ARRAY:
		inner, count = struct.unpack("<IQ", _read(f, 12))
		if count > MAX_COUNT:
			raise _Broken("an array is too long")
		if inner == STRING:
			for _ in range(count):
				_string(f, False)
			return None
		if inner == ARRAY or inner not in _SCALARS:
			raise _Broken("an array of a kind this reader does not keep")
		fmt = _SCALARS[inner]
		size = struct.calcsize(fmt)
		if not keep or count > KEPT_ARRAY:
			f.seek(size * count, os.SEEK_CUR)
			return None
		data = _read(f, size * count)
		return [struct.unpack_from(fmt, data, i * size)[0] for i in range(count)]
	if kind not in _SCALARS:
		raise _Broken("a value of an unknown kind")
	fmt = _SCALARS[kind]
	return struct.unpack(fmt, _read(f, struct.calcsize(fmt)))[0]


def read(path):
	"""The facts at the head of a GGUF file: the architecture and every value of the architecture's own keys, as a
	dictionary. {} where the file is not there, is no GGUF file of version 2 or 3, or cannot be read. Never raises."""
	try:
		with open(path, "rb") as f:
			magic, version = struct.unpack("<4sI", _read(f, 8))
			if magic != MAGIC or version not in (2, 3):
				return {}
			_tensors, pairs = struct.unpack("<QQ", _read(f, 16))
			if pairs > MAX_PAIRS:
				return {}
			found = {}
			architecture = ""
			for _ in range(pairs):
				key = _string(f)
				kind, = struct.unpack("<I", _read(f, 4))
				keep = key == ARCHITECTURE or bool(architecture and key.startswith(architecture + "."))
				value = _value(f, kind, keep)
				if keep and value is not None:
					found[key] = value
					if key == ARCHITECTURE:
						architecture = str(value)
			return found
	except (OSError, _Broken, struct.error, ValueError):
		return {}


def facts(path):
	"""read(path), kept while the file stays the same (its size and the time it was written), so that the head of a
	large file is read once. Never raises."""
	try:
		stat = os.stat(path)
		key = (os.path.normcase(os.path.abspath(path)), stat.st_size, stat.st_mtime)
	except (OSError, TypeError, ValueError):
		return {}
	with _lock:
		if key in _cache:
			return _cache[key]
	found = read(path)
	with _lock:
		_cache[key] = found
	return found


def number(found, name, default=None):
	"""The value of the architecture's own key name ("block_count", "attention.head_count_kv"), or default."""
	architecture = str(found.get(ARCHITECTURE) or "")
	if not architecture:
		return default
	value = found.get(f"{architecture}.{name}", default)
	return value


# The tensors of a mixture of experts whose rows are the experts themselves: blk.N.ffn_gate_exps, ffn_up_exps,
# ffn_down_exps (llama.cpp's own names for them).
_EXPERTS = "_exps."
_expertCache = {}


def _expertBytes(path):
	with open(path, "rb") as f:
		magic, version = struct.unpack("<4sI", _read(f, 8))
		if magic != MAGIC or version not in (2, 3):
			return None
		tensors, pairs = struct.unpack("<QQ", _read(f, 16))
		if pairs > MAX_PAIRS or tensors > MAX_PAIRS:
			return None
		alignment = 32
		for _ in range(pairs):
			key = _string(f)
			kind, = struct.unpack("<I", _read(f, 4))
			value = _value(f, kind, key == "general.alignment")
			if key == "general.alignment" and isinstance(value, int) and 8 <= value <= 65536:
				alignment = value
		places = []
		for _ in range(tensors):
			name = _string(f)
			dims, = struct.unpack("<I", _read(f, 4))
			if dims > 8:
				raise _Broken("a tensor has too many dimensions")
			_read(f, 8 * dims + 4)
			offset, = struct.unpack("<Q", _read(f, 8))
			places.append((offset, name))
		begins = (f.tell() + alignment - 1) // alignment * alignment
		end = os.path.getsize(path) - begins
	places.sort()
	total = 0
	for at, (offset, name) in enumerate(places):
		after = places[at + 1][0] if at + 1 < len(places) else end
		if _EXPERTS in name:
			total += max(0, after - offset)
	return total


def expertBytes(path):
	"""How many bytes of a GGUF file are the experts of a mixture of experts: from where each tensor begins and the next
	one begins, as the file's own list of tensors says. 0 for a dense model, None where the file cannot be read. Kept
	while the file stays the same. Never raises."""
	try:
		stat = os.stat(path)
		key = (os.path.normcase(os.path.abspath(path)), stat.st_size, stat.st_mtime)
		with _lock:
			if key in _expertCache:
				return _expertCache[key]
		found = _expertBytes(path)
	except (OSError, TypeError, ValueError, _Broken, struct.error):
		return None
	with _lock:
		_expertCache[key] = found
	return found
