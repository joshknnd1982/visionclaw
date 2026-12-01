// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw native helper msaa-tree: the window it is told, as MSAA (IAccessible) reports it, object by object.
// It only looks. The Windows calls it makes are in ../common/vc.h and ../common/msaa.h, each with the Microsoft
// Learn page it was read on (2026-11-21).

#include "../common/msaa.h"

static const char* const NAME = "msaa-tree";
static const char* const LOOKS =
	"Looks at one window through MSAA and writes every object it reports: its name, role, states, default action,\n"
	"keyboard shortcut, description, how many children it has, and where it is. A value is read only where it is a\n"
	"setting, such as a slider's; the value of a text field or a document is never asked for.";

int wmain(int argc, wchar_t** argv) {
	vc::Options o = vc::parse(argc, argv);
	if (!o.problem.empty()) { vc::fail("usage", o.problem.c_str()); return vc::EXIT_USAGE; }
	if (o.help) return vc::usage(NAME, LOOKS);
	if (o.version) { vc::emit(vc::Line("version").ascii("name", NAME).ascii("version", vc::VERSION)); return vc::EXIT_OK; }
	if (o.selftest) {
		std::vector<std::string> checks;
		bool ok = vc::selftestShared(checks);
		vc::Msaa msaa;
		bool opened = msaa.open();
		checks.push_back(opened ? "COM: ok" : "COM: FAILED");
		wchar_t words[64] = {0};
		bool roles = GetRoleTextW(ROLE_SYSTEM_PUSHBUTTON, words, 64) > 0;
		checks.push_back(roles ? "role names from Windows: ok" : "role names from Windows: FAILED");
		bool settings = vc::settingRole(ROLE_SYSTEM_SLIDER) && !vc::settingRole(ROLE_SYSTEM_TEXT) && !vc::settingRole(ROLE_SYSTEM_DOCUMENT);
		checks.push_back(settings ? "a text's value is never asked for: ok" : "a text's value is never asked for: FAILED");
		return vc::selftestDone(NAME, ok && opened && roles && settings, checks);
	}
	int code = vc::EXIT_OK;
	HWND window = vc::target(o, code);
	if (window == nullptr) return code;
	if (!vc::head(NAME, window)) return vc::EXIT_HUNG;
	vc::Budget budget;
	budget.begin(o);
	vc::Msaa msaa;
	if (!msaa.open()) { vc::fail("no-interface", L"Windows did not start COM, which MSAA needs."); return vc::EXIT_NO_INTERFACE; }
	vc::MsaaCount count;
	bool answers = msaa.walk(window, budget, true, count, 0);
	vc::msaaSummary(count, answers);
	vc::end(budget);
	return vc::EXIT_OK;
}
