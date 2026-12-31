# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the computer's volume and the microphone, through the sound server's own programs: wpctl and
# pw-record of PipeWire (wpctl(1), pw-cat(1)), or pactl and parec of PulseAudio (pactl(1), pacat(1)). Whichever is there is
# used. Nothing is recorded unless the user asked by voice.

import re
import select
import subprocess
import time

from ..claw import host, voice

SECONDS = 5
SILENT_SECONDS = 3
_PERCENT = re.compile(r"(\d+)\s*%")
_WPCTL = re.compile(r"Volume:\s*([0-9.]+)\s*(\[MUTED\])?")


class NoSound(OSError):
	"""The sound server did not answer; the message says so in a whole sentence."""


def _said(name, *arguments):
	path = host.program(name)
	if not path:
		return None
	try:
		done = subprocess.run([path] + list(arguments), stdin=subprocess.DEVNULL, capture_output=True, timeout=SECONDS)
	except (OSError, subprocess.SubprocessError):
		return None
	return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def _none():
	return NoSound("The sound server did not answer: neither wpctl nor pactl could reach it.")


def volume():
	"""(the volume from 0 to 100, whether the sound is muted). Only asks."""
	text = _said("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
	found = _WPCTL.search(text or "")
	if found:
		return max(0, min(100, round(float(found.group(1)) * 100))), bool(found.group(2))
	level = _PERCENT.search(_said("pactl", "get-sink-volume", "@DEFAULT_SINK@") or "")
	muted = _said("pactl", "get-sink-mute", "@DEFAULT_SINK@")
	if level and muted is not None:
		return max(0, min(100, int(level.group(1)))), "yes" in muted.lower()
	raise _none()


def setVolume(level):
	level = max(0, min(100, int(level)))
	if _said("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{level / 100:.2f}") is None and (
			_said("pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{level}%") is None):
		raise _none()
	return volume()[0]


def setMute(muted):
	if _said("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if muted else "0") is None and (
			_said("pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if muted else "0") is None):
		raise _none()


def recorder():
	"""The command that writes the microphone's sound to its output as 16-bit samples, one channel, at voice.RATE; or []."""
	path = host.program("parec")
	if path:
		return [path, "--raw", "--format=s16le", f"--rate={voice.RATE}", "--channels=1", "--latency-msec=50",
			"--client-name=VisionClaw"]
	path = host.program("pw-record")
	if path:
		return [path, "--raw", "--format=s16", f"--rate={voice.RATE}", "--channels=1", "--latency=50ms", "-"]
	path = host.program("arecord")
	if path:
		return [path, "-q", "-t", "raw", "-f", "S16_LE", "-r", str(voice.RATE), "-c", "1", "-"]
	return []


def microphones():
	"""How many microphones there are; 0 where there is none or nobody says. What a sound card plays is offered as something
	to record from too ("monitor"), and is not counted."""
	if not recorder():
		return 0
	text = _said("pactl", "list", "short", "sources")
	if text is not None:
		return sum(1 for line in text.splitlines() if line.strip() and ".monitor" not in line)
	return 1 if _said("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@") else 0


def chunks(stop, seconds):
	"""The microphone's sound, a tenth of a second at a time, until stop is set or the time is over. Raises NoSound."""
	from . import child
	command = recorder()
	if not command:
		raise NoSound("No program that records sound was found.")
	proc = child.start(command, niceness=0, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
	held, deadline, heard = b"", time.monotonic() + seconds, time.monotonic()
	try:
		while not stop.is_set() and time.monotonic() < deadline:
			ready, _w, _x = select.select([proc.stdout], [], [], 0.1)
			if not ready:
				if time.monotonic() - heard > SILENT_SECONDS:
					raise NoSound("The microphone gave no sound for three seconds.")
				continue
			data = proc.stdout.read(voice.CHUNK_BYTES)
			if not data:
				raise NoSound("The recording ended by itself.")
			heard = time.monotonic()
			held += data
			while len(held) >= voice.CHUNK_BYTES:
				yield held[:voice.CHUNK_BYTES]
				held = held[voice.CHUNK_BYTES:]
	finally:
		proc.kill()
		proc.stdout.close()
