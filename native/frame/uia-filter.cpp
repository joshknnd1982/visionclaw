// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw - the frame of a native helper that is built on the user's own computer (docs/skillschain.md, Part 10,
// Route B). Plain code wrote everything here: the options, the limits, the walk through UI Automation, the JSON
// writer. A local model writes only the lines between the two marks below: the body of ONE function that says, for
// one element, whether the helper reports it. Those lines are handed the element's plain facts and touch nothing of
// Windows; claw/native.py checks them (checkBody) before anything is built, and checks what the built program
// imports (checkImports) before it is run.
//
// The Windows calls are in ../common/vc.h and ../common/uia.h, each with the Microsoft Learn page it was read on
// (2026-11-21). This file itself calls nothing of Windows but what those two headers wrap.

#include "../common/uia.h"
#include <cwctype>

namespace vc {

// What the model's lines may use besides the facts of `seen`: comparisons that ignore capital and small letters.
inline bool equals(const std::wstring& text, const wchar_t* other) {
	std::wstring a = text, b = other;
	for (wchar_t& c : a) c = static_cast<wchar_t>(towlower(c));
	for (wchar_t& c : b) c = static_cast<wchar_t>(towlower(c));
	return a == b;
}

inline bool contains(const std::wstring& text, const wchar_t* part) {
	std::wstring a = text, b = part;
	for (wchar_t& c : a) c = static_cast<wchar_t>(towlower(c));
	for (wchar_t& c : b) c = static_cast<wchar_t>(towlower(c));
	return a.find(b) != std::wstring::npos;
}

inline bool startsWith(const std::wstring& text, const wchar_t* part) {
	std::wstring a = text, b = part;
	for (wchar_t& c : a) c = static_cast<wchar_t>(towlower(c));
	for (wchar_t& c : b) c = static_cast<wchar_t>(towlower(c));
	return a.compare(0, b.size(), b) == 0;
}

// Whether the element is of a kind, by the plain words of controlTypeName: "button", "list item", "edit".
inline bool isKind(const Seen& seen, const char* kind) { return std::string(seen.typeName) == kind; }

// Whether the element says it has a pattern, by its plain name: "invoke", "toggle", "value".
inline bool has(const Seen& seen, const char* pattern) {
	for (const std::string& name : seen.patterns) if (name == pattern) return true;
	return false;
}

}  // namespace vc

using vc::equals; using vc::contains; using vc::startsWith; using vc::isKind; using vc::has;

static const char* const NAME = "@@NAME@@";
static const char* const LOOKS = "@@LOOKS@@";

// Whether the helper reports this element.
static bool wanted(const vc::Seen& seen) {
//@@BODY-BEGINS@@
@@BODY@@
//@@BODY-ENDS@@
}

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
		// Its own lines are tried on a made-up element: they must answer, whatever they answer.
		vc::Seen made;
		made.name = L"Save"; made.typeName = "button"; made.type = UIA_ButtonControlTypeId; made.focusable = true;
		made.patterns.push_back("invoke");
		bool answered = wanted(made) || !wanted(made);
		checks.push_back(answered ? "its own lines answer for a made-up element: ok" : "its own lines: FAILED");
		return vc::selftestDone(NAME, ok && opened && answered, checks);
	}
	int code = vc::EXIT_OK;
	HWND window = vc::target(o, code);
	if (window == nullptr) return code;
	if (!vc::head(NAME, window)) return vc::EXIT_HUNG;
	vc::Budget budget;
	budget.begin(o);
	vc::Uia uia;
	if (!uia.open(o.timeout)) { vc::fail("no-interface", L"Windows did not give the UI Automation client."); return vc::EXIT_NO_INTERFACE; }
	uia.wanted = wanted;
	vc::UiaCount count;
	bool answers = uia.walk(window, budget, true, count);
	vc::uiaSummary(count, answers);
	vc::emit(vc::Line("reported").num("reported", count.reported).num("of", count.nodes));
	vc::end(budget);
	return vc::EXIT_OK;
}
