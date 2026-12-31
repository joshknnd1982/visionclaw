// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.

// The windows of Goose Desktop (tests/goosewindow.json) in a program of the same kind, Electron. The test writes the name of
// the window to be shown into the file "show"; what is pressed and focused is written into the file "done".
const { app, BrowserWindow } = require("electron");
const fs = require("node:fs");
const path = require("node:path");

const here = (name) => path.join(__dirname, name);

app.whenReady().then(async () => {
	const window = new BrowserWindow({ width: 1100, height: 900, title: "Goose" });
	window.setMenu(null);
	window.webContents.on("console-message", (event, _level, message) => {
		const text = event.message ?? message;
		if (/^(pressed|focused|shown) /.test(text)) fs.appendFileSync(here("done"), text + "\n");
	});
	await window.loadFile(here("page.html"));
	const windows = fs.readFileSync(here("windows.json"), "utf8");
	let shown = "";
	setInterval(async () => {
		let wanted = "";
		try {
			wanted = fs.readFileSync(here("show"), "utf8");
		} catch {
			return;
		}
		if (!wanted || wanted === shown) return;
		shown = wanted;
		await window.webContents.executeJavaScript(`show(${JSON.stringify(wanted)}, ${JSON.stringify(windows)})`);
	}, 50);
});

app.on("window-all-closed", () => app.quit());
