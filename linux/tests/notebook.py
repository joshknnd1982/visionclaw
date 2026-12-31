# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A small GTK window for the tests of what VisionClaw does in a program: a field, a button, a check box, a slider, a
list of colours to choose from and a second page. What is in them is written to the file named on the command line after each change, so that a test reads what really arrived."""
import json
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

state = {"text": "", "saved": 0, "loud": False, "loudness": 10, "colour": "Red", "margins": False, "pid": os.getpid()}


def write():
	with open(sys.argv[1] + ".part", "w", encoding="utf-8") as f:
		json.dump(state, f)
	os.replace(sys.argv[1] + ".part", sys.argv[1])


def typed(field):
	state["text"] = field.get_text()
	write()


def saved(_button):
	state["saved"] += 1
	status.set_text(f"Saved {state['saved']}")
	write()


def loud(box):
	state["loud"] = box.get_active()
	write()


def turned(scale):
	state["loudness"] = scale.get_value()
	write()


def coloured(colours):
	state["colour"] = colours.get_active_text()
	write()


def widened(box):
	state["margins"] = box.get_active()
	write()


window = Gtk.Window(title="Quarterly notebook")
window.set_default_size(420, 240)
window.connect("destroy", Gtk.main_quit)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
pages = Gtk.Notebook()
pages.append_page(box, Gtk.Label(label="Note"))
window.add(pages)
label = Gtk.Label(label="Heading of the note")
box.add(label)
field = Gtk.Entry()
label.set_mnemonic_widget(field)
field.get_accessible().set_name("Heading of the note")
field.connect("changed", typed)
box.add(field)
button = Gtk.Button(label="Save the note")
button.connect("clicked", saved)
box.add(button)
check = Gtk.CheckButton(label="Remind me")
check.connect("toggled", loud)
box.add(check)
scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 80, 5)
scale.set_value(10)
scale.get_accessible().set_name("Loudness")
scale.connect("value-changed", turned)
box.add(scale)
colours = Gtk.ComboBoxText()
for name in ("Red", "Orange", "Green", "Blue"):
	colours.append_text(name)
colours.set_active(0)
colours.connect("changed", coloured)
colourLabel = Gtk.Label(label="Ink colour")
colourLabel.set_mnemonic_widget(colours)
box.add(colourLabel)
box.add(colours)
status = Gtk.Label(label="Not saved")
box.add(status)
layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
margins = Gtk.CheckButton(label="Wide margins")
margins.connect("toggled", widened)
layout.add(margins)
pages.append_page(layout, Gtk.Label(label="Layout"))
write()
window.show_all()
field.grab_focus()
window.present()
Gtk.main()
