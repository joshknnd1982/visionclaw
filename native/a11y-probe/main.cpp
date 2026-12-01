// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw native helper a11y-probe: which accessibility interfaces the window it is told answers.
// It only looks. The Windows calls it makes are in ../common/vc.h, uia.h, msaa.h and win.h, each with the
// Microsoft Learn page it was read on (2026-11-21).

#include "../common/uia.h"
#include "../common/msaa.h"
#include "../common/win.h"

static const char* const NAME = "a11y-probe";
static const char* const LOOKS =
	"Asks one window which accessibility interfaces it answers: UI Automation, MSAA, and IAccessible2; how many things\n"
	"each reports near the top of the window, and how many child windows there are.";

// How many MSAA objects are asked whether they answer IAccessible2: a browser answers it on the document, not on
// the window's own object.
static const int ASKED_FOR_IA2 = 60;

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
		return vc::selftestDone(NAME, ok && opened, checks);
	}
	int code = vc::EXIT_OK;
	HWND window = vc::target(o, code);
	if (window == nullptr) return code;
	if (!vc::head(NAME, window)) return vc::EXIT_HUNG;
	// A probe stays near the top: a few levels and a few hundred things of each layer are enough to say who answers.
	if (o.maxDepth > 6) o.maxDepth = 6;
	if (o.maxNodes > 300) o.maxNodes = 300;
	vc::Budget budget;
	budget.begin(o);
	ULONGLONG deadline = budget.deadline, started = budget.started;
	bool truncated = false;
	const char* reason = "";
	int looked = 0;

	vc::Uia uia;
	vc::UiaCount uiaCount;
	bool uiaAnswers = uia.open(o.timeout) && uia.walk(window, budget, false, uiaCount);
	vc::uiaSummary(uiaCount, uiaAnswers);
	looked += budget.nodes; if (budget.truncated) { truncated = true; reason = budget.reason; }

	budget.begin(o); budget.deadline = deadline; budget.started = started;
	vc::Msaa msaa;
	vc::MsaaCount msaaCount;
	bool msaaAnswers = msaa.open() && msaa.walk(window, budget, false, msaaCount, ASKED_FOR_IA2);
	vc::msaaSummary(msaaCount, msaaAnswers);
	looked += budget.nodes; if (budget.truncated) { truncated = true; reason = budget.reason; }

	budget.begin(o); budget.deadline = deadline; budget.started = started;
	vc::WinCount winCount;
	vc::winWalk(window, budget, false, winCount);
	vc::winSummary(winCount);
	looked += budget.nodes; if (budget.truncated) { truncated = true; reason = budget.reason; }

	budget.nodes = looked; budget.truncated = truncated; budget.reason = reason;
	vc::end(budget);
	return vc::EXIT_OK;
}
