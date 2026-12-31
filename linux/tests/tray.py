# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A system tray with one program in it, and a list of notifications, on the message bus of the tests: what Sona's sona-tray and
sona-notify answer (github.com/sona-linux/Sona, sona-tools, read on 2026-12-31). The clicks on the icon are written to the file
named on the command line."""
import json
import sys

from gi.repository import Gio, GLib

XML = """<node>
<interface name="org.kde.StatusNotifierWatcher"><property name="RegisteredStatusNotifierItems" type="as" access="read"/></interface>
<interface name="org.kde.StatusNotifierItem">
<property name="Id" type="s" access="read"/><property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
<property name="ToolTip" type="(sa(iiay)ss)" access="read"/><property name="ItemIsMenu" type="b" access="read"/>
<method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
</interface>
<interface name="org.sona.Notifications"><method name="List"><arg type="s" direction="out"/></method></interface>
</node>"""
LIST = [{"id": 2, "app": "Mail", "summary": "New mail", "body": "From Ann", "time": 20}, {"id": 1, "app": "Clock", "summary": "Tea is ready", "body": "", "time": 10}]
FACTS = {
	"Id": GLib.Variant("s", "zoom"), "Title": GLib.Variant("s", "zoom"), "Status": GLib.Variant("s", "Active"),
	"ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], "Zoom Workplace", "")), "ItemIsMenu": GLib.Variant("b", False)}


def called(_bus, _sender, _path, _interface, method, arguments, answer):
	if method == "List":
		answer.return_value(GLib.Variant("(s)", (json.dumps(LIST),)))
		return
	with open(sys.argv[1], "a", encoding="utf-8") as f:
		f.write(method + "\n")
	answer.return_value(None)


def asked(bus, _sender, _path, _interface, name):
	return GLib.Variant("as", [bus.get_unique_name() + "/StatusNotifierItem"]) if name == "RegisteredStatusNotifierItems" else FACTS[name]


bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
node = Gio.DBusNodeInfo.new_for_xml(XML)
for path, interface in (("/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher"), ("/StatusNotifierItem", "org.kde.StatusNotifierItem"), ("/org/freedesktop/Notifications", "org.sona.Notifications")):
	bus.register_object(path, node.lookup_interface(interface), called, asked, None)
for name in ("org.kde.StatusNotifierWatcher", "org.freedesktop.Notifications"):
	Gio.bus_own_name_on_connection(bus, name, Gio.BusNameOwnerFlags.REPLACE, None, None)
GLib.timeout_add(500, lambda: print("ready", flush=True))
GLib.MainLoop().run()
