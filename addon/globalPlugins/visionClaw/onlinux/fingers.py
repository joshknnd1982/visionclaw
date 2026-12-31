# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - one finger or a pen on the screen, done with the mouse: it goes down where the finger would, passes
# through the same places and comes up. Linux lets no program put several fingers on the screen, or a pen that is pressed
# harder and lighter: that takes a made-up device, which only the administrator may make. touchtools.py uses the mouse
# wheel in the place of a pinch, a spread and a swipe with two fingers, as on Windows where a program takes no touch.

from . import mouse

_DOWN, _UP = 0x0002, 0x0004
SEVERAL = (
	"Linux lets no program touch the screen with several fingers at once. One finger works, with the mouse in its place; and for a pinch, a spread or a "
	"swipe with two fingers the mouse wheel is used.")
NO_PRESSURE = " The mouse did it, which has no pressure, so how hard it was pressed is not felt."


def frame(points, down, up):
	"""One moment of a touch: where the finger is, and whether it goes down or comes up."""
	if len(points) != 1:
		raise ValueError(SEVERAL)
	mouse.setPosition(*points[0])
	if down:
		mouse.event(_DOWN)
	elif up:
		mouse.event(_UP)
