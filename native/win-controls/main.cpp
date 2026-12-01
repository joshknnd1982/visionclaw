// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw native helper win-controls: the child windows of the window it is told, as Windows itself has them.
// It only looks. The Windows calls it makes are in ../common/vc.h and ../common/win.h, each with the Microsoft
// Learn page it was read on (2026-11-21).

#include "../common/win.h"

static const char* const NAME = "win-controls";
static const char* const LOOKS =
	"Looks at the child windows of one window and writes each: its class, its number, its styles, whether it is shown\n"
	"and available, whether its program draws it itself, whether it is a list that holds no text of its own, and its\n"
	"label. The text of a field that holds what was typed is never asked for.";

int wmain(int argc, wchar_t** argv) {
	vc::Options o = vc::parse(argc, argv);
	if (!o.problem.empty()) { vc::fail("usage", o.problem.c_str()); return vc::EXIT_USAGE; }
	if (o.help) return vc::usage(NAME, LOOKS);
	if (o.version) { vc::emit(vc::Line("version").ascii("name", NAME).ascii("version", vc::VERSION)); return vc::EXIT_OK; }
	if (o.selftest) {
		std::vector<std::string> checks;
		bool ok = vc::selftestShared(checks);
		bool typed = vc::holdsTyped(L"Edit") && vc::holdsTyped(L"RICHEDIT50W") && vc::holdsTyped(L"Scintilla")
			&& !vc::holdsTyped(L"Button") && !vc::holdsTyped(L"Static") && !vc::holdsTyped(L"SysListView32");
		checks.push_back(typed ? "fields that hold typed text are told apart: ok" : "fields that hold typed text are told apart: FAILED");
		return vc::selftestDone(NAME, ok && typed, checks);
	}
	int code = vc::EXIT_OK;
	HWND window = vc::target(o, code);
	if (window == nullptr) return code;
	if (!vc::head(NAME, window)) return vc::EXIT_HUNG;
	vc::Budget budget;
	budget.begin(o);
	vc::WinCount count;
	vc::winWalk(window, budget, true, count);
	vc::winSummary(count);
	vc::end(budget);
	return vc::EXIT_OK;
}
