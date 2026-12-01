// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw native helper uia-tree: the window it is told, as UI Automation reports it, element by element.
// It only looks. The Windows calls it makes are in ../common/vc.h and ../common/uia.h, each with the Microsoft
// Learn page it was read on (2026-11-21).

#include "../common/uia.h"

static const char* const NAME = "uia-tree";
static const char* const LOOKS =
	"Looks at one window through UI Automation and writes every element it reports: its name, kind, class, framework,\n"
	"automation id, whether the keyboard can reach it, its keys, its help text, which patterns it has, and where it is.";

int wmain(int argc, wchar_t** argv) {
	vc::Options o = vc::parse(argc, argv);
	if (!o.problem.empty()) { vc::fail("usage", o.problem.c_str()); return vc::EXIT_USAGE; }
	if (o.help) return vc::usage(NAME, LOOKS);
	if (o.version) { vc::emit(vc::Line("version").ascii("name", NAME).ascii("version", vc::VERSION)); return vc::EXIT_OK; }
	if (o.selftest) {
		std::vector<std::string> checks;
		bool ok = vc::selftestShared(checks);
		vc::Uia uia;
		bool opened = uia.open(o.timeout);
		checks.push_back(opened ? "UI Automation client: ok" : "UI Automation client: FAILED");
		bool named = std::string(vc::controlTypeName(UIA_ButtonControlTypeId)) == "button";
		checks.push_back(named ? "control type names: ok" : "control type names: FAILED");
		return vc::selftestDone(NAME, ok && opened && named, checks);
	}
	int code = vc::EXIT_OK;
	HWND window = vc::target(o, code);
	if (window == nullptr) return code;
	if (!vc::head(NAME, window)) return vc::EXIT_HUNG;
	vc::Budget budget;
	budget.begin(o);
	vc::Uia uia;
	if (!uia.open(o.timeout)) { vc::fail("no-interface", L"Windows did not give the UI Automation client."); return vc::EXIT_NO_INTERFACE; }
	vc::UiaCount count;
	bool answers = uia.walk(window, budget, true, count);
	vc::uiaSummary(count, answers);
	vc::end(budget);
	return vc::EXIT_OK;
}
