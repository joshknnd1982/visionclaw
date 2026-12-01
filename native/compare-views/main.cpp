// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw native helper compare-views: the same window through UI Automation, MSAA and its own child windows,
// one after the other, so that it can be said which layer knows what. It starts no other program: the three looks
// are part of it. It only looks. The Windows calls it makes are in ../common/vc.h, uia.h, msaa.h and win.h, each
// with the Microsoft Learn page it was read on (2026-11-21).

#include "../common/uia.h"
#include "../common/msaa.h"
#include "../common/win.h"

static const char* const NAME = "compare-views";
static const char* const LOOKS =
	"Looks at one window three ways, through UI Automation, through MSAA and at its own child windows, writes what each\n"
	"reports, and counts for each how many things it has, how many have a name, and how many the keyboard can reach\n"
	"that have none: which layer knows what.";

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
		wchar_t words[64] = {0};
		bool roles = GetRoleTextW(ROLE_SYSTEM_PUSHBUTTON, words, 64) > 0;
		checks.push_back(roles ? "role names from Windows: ok" : "role names from Windows: FAILED");
		return vc::selftestDone(NAME, ok && opened && roles, checks);
	}
	int code = vc::EXIT_OK;
	HWND window = vc::target(o, code);
	if (window == nullptr) return code;
	if (!vc::head(NAME, window)) return vc::EXIT_HUNG;
	// Each layer gets the whole limit of things for itself, and the time is shared.
	vc::Budget budget;
	budget.begin(o);
	ULONGLONG deadline = budget.deadline, started = budget.started;
	bool truncated = false;
	const char* reason = "";
	int looked = 0;

	vc::Uia uia;
	vc::UiaCount uiaCount;
	bool uiaAnswers = uia.open(o.timeout) && uia.walk(window, budget, true, uiaCount);
	vc::uiaSummary(uiaCount, uiaAnswers);
	looked += budget.nodes; if (budget.truncated) { truncated = true; reason = budget.reason; }

	budget.begin(o); budget.deadline = deadline; budget.started = started;
	vc::Msaa msaa;
	vc::MsaaCount msaaCount;
	bool msaaAnswers = msaa.open() && msaa.walk(window, budget, true, msaaCount, 60);
	vc::msaaSummary(msaaCount, msaaAnswers);
	looked += budget.nodes; if (budget.truncated) { truncated = true; reason = budget.reason; }

	budget.begin(o); budget.deadline = deadline; budget.started = started;
	vc::WinCount winCount;
	vc::winWalk(window, budget, true, winCount);
	vc::winSummary(winCount);
	looked += budget.nodes; if (budget.truncated) { truncated = true; reason = budget.reason; }

	budget.nodes = looked; budget.truncated = truncated; budget.reason = reason;
	vc::end(budget);
	return vc::EXIT_OK;
}
