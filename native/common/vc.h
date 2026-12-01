// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw - what every native deep-query helper shares: its options, its limits, the one JSON writer, and the
// plain facts about the window it was told to look at (docs/skillschain.md, Part 10; Phase 8b of the plan).
//
// A helper is a small separate program. It LOOKS at one window and prints facts as JSON lines (UTF-8) on standard
// output, then ends. It changes nothing: no input is sent, no window is changed, no file is written, nothing is
// started, nothing goes online, and it never reads another program's memory. It never asks for what was typed
// into a field: no Value of UI Automation, no value of an MSAA text or document, no text of an edit control.
//
// Every Windows call below was read on Microsoft Learn on 2026-11-21 and its signature confirmed in the Windows
// SDK 10.0.26100.0 headers on the owner's computer. Read the page again before changing a call; write none from
// memory. (API = https://learn.microsoft.com/en-us/windows/win32/api)
//   GetTickCount64            API/sysinfoapi/nf-sysinfoapi-gettickcount64: ULONGLONG, milliseconds since the start.
//   GetStdHandle, WriteFile   learn.microsoft.com/en-us/windows/console/getstdhandle; fileapi.h: bytes written to a
//                             pipe arrive as they are; WriteConsole fails on a redirected handle, so WriteFile.
//   WideCharToMultiByte       API/stringapiset/nf-stringapiset-widechartomultibyte: with CP_UTF8 the last two
//                             arguments must be NULL; flags 0 turns an invalid character into U+FFFD.
//   IsWindow                  API/winuser/nf-winuser-iswindow: the window may be gone right after the call.
//   GetForegroundWindow       API/winuser/nf-winuser-getforegroundwindow: can be NULL.
//   GetClassNameW             API/winuser/nf-winuser-getclassnamew: characters copied, 0 on failure.
//   GetWindowThreadProcessId  API/winuser/nf-winuser-getwindowthreadprocessid: the thread id, 0 for a bad handle.
//   IsHungAppWindow           API/winuser/nf-winuser-ishungappwindow: TRUE when the program took no message for
//                             five seconds; "not intended for general use", used here only to refuse to wait.
//   IsWindowUnicode, IsWindowVisible, IsWindowEnabled, GetWindowRect (screen coordinates)   API/winuser/...
//   GetWindowDisplayAffinity  API/winuser/nf-winuser-getwindowdisplayaffinity: works "from any process".
//   OpenProcess with PROCESS_QUERY_LIMITED_INFORMATION, QueryFullProcessImageNameW, CloseHandle
//                             API/processthreadsapi/nf-processthreadsapi-openprocess,
//                             API/winbase/nf-winbase-queryfullprocessimagenamew: the program's file name; this right
//                             does not allow reading the program's memory (PROCESS_VM_READ is a right of its own).
//   SendMessageTimeoutW       API/winuser/nf-winuser-sendmessagetimeoutw: never SendMessage, which waits for ever on
//                             a program that does not answer. 0 means it failed or its time was up.
//   WM_GETTEXT                learn.microsoft.com/en-us/windows/win32/winmsg/wm-gettext: used for a caption or a
//                             label only, never for an edit control (win.h decides which is which).

#pragma once

#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <string>
#include <vector>
#include <cwchar>
#include <cstdlib>

namespace vc {

const char* const VERSION = "1.0.0";

// How a helper ends. 0 is the only success.
enum Exit {
	EXIT_OK = 0,
	EXIT_USAGE = 2,       // its options could not be read
	EXIT_NO_WINDOW = 3,   // there is no such window
	EXIT_NO_INTERFACE = 4,// Windows did not give the interface it needs
	EXIT_HUNG = 6         // the window's program does not answer, so nothing was asked of it
};

const int MAX_NODES = 2000, MAX_NODES_MOST = 20000;
const int MAX_DEPTH = 12, MAX_DEPTH_MOST = 40;
const int TIMEOUT = 20, TIMEOUT_MOST = 120;
// One text is never longer than this many characters; a longer one is cut and the line says so.
const size_t MAX_TEXT = 400;
// How long one message to another program may take, in milliseconds.
const UINT MESSAGE_MS = 300;

struct Options {
	HWND window = nullptr;
	bool foreground = false, help = false, version = false, selftest = false;
	int maxNodes = MAX_NODES, maxDepth = MAX_DEPTH, timeout = TIMEOUT;
	std::wstring problem;
};

inline bool number(const wchar_t* text, unsigned long long& value) {
	if (text == nullptr || *text == 0) return false;
	wchar_t* end = nullptr;
	value = std::wcstoull(text, &end, 0);
	return end != nullptr && *end == 0;
}

inline int within(unsigned long long value, int least, int most) {
	if (value < static_cast<unsigned long long>(least)) return least;
	if (value > static_cast<unsigned long long>(most)) return most;
	return static_cast<int>(value);
}

inline Options parse(int argc, wchar_t** argv) {
	Options o;
	for (int i = 1; i < argc; i++) {
		std::wstring a = argv[i];
		const wchar_t* next = (i + 1 < argc) ? argv[i + 1] : nullptr;
		unsigned long long n = 0;
		if (a == L"--help" || a == L"-h" || a == L"/?") o.help = true;
		else if (a == L"--version") o.version = true;
		else if (a == L"--selftest") o.selftest = true;
		else if (a == L"--foreground") o.foreground = true;
		else if (a == L"--hwnd" && number(next, n)) { o.window = reinterpret_cast<HWND>(static_cast<ULONG_PTR>(n)); i++; }
		else if (a == L"--max-nodes" && number(next, n)) { o.maxNodes = within(n, 1, MAX_NODES_MOST); i++; }
		else if (a == L"--max-depth" && number(next, n)) { o.maxDepth = within(n, 0, MAX_DEPTH_MOST); i++; }
		else if (a == L"--timeout" && number(next, n)) { o.timeout = within(n, 1, TIMEOUT_MOST); i++; }
		else { o.problem = L"This option is not known, or its number is missing: " + a; break; }
	}
	return o;
}

// --- The one JSON writer ---

inline std::string utf8(const wchar_t* text, size_t length) {
	if (text == nullptr || length == 0) return std::string();
	int need = WideCharToMultiByte(CP_UTF8, 0, text, static_cast<int>(length), nullptr, 0, nullptr, nullptr);
	if (need <= 0) return std::string();
	std::string out(static_cast<size_t>(need), '\0');
	WideCharToMultiByte(CP_UTF8, 0, text, static_cast<int>(length), &out[0], need, nullptr, nullptr);
	return out;
}

inline std::string escaped(const std::string& text) {
	static const char* const HEX = "0123456789abcdef";
	std::string out;
	out.reserve(text.size() + 8);
	for (unsigned char c : text) {
		if (c == '"') out += "\\\"";
		else if (c == '\\') out += "\\\\";
		else if (c == '\n') out += "\\n";
		else if (c == '\r') out += "\\r";
		else if (c == '\t') out += "\\t";
		else if (c < 0x20) { out += "\\u00"; out += HEX[c >> 4]; out += HEX[c & 15]; }
		else out += static_cast<char>(c);
	}
	return out;
}

// One line of JSON: an object whose fields are added one by one, and written as one line.
class Line {
public:
	explicit Line(const char* kind) { text_ = "{\"kind\":\""; text_ += kind; text_ += "\""; }
	Line& str(const char* key, const std::wstring& value) {
		size_t length = value.size();
		bool cut = length > MAX_TEXT;
		if (cut) {
			length = MAX_TEXT;
			// Never cut between the two halves of one character.
			if (value[length - 1] >= 0xD800 && value[length - 1] <= 0xDBFF) length--;
		}
		key_(key); text_ += "\""; text_ += escaped(utf8(value.c_str(), length)); text_ += "\"";
		if (cut) { std::string name = std::string(key) + "Cut"; flag(name.c_str(), true); }
		return *this;
	}
	Line& strIf(const char* key, const std::wstring& value) { if (!value.empty()) str(key, value); return *this; }
	Line& ascii(const char* key, const char* value) { key_(key); text_ += "\""; text_ += escaped(value); text_ += "\""; return *this; }
	Line& num(const char* key, long long value) { key_(key); text_ += std::to_string(value); return *this; }
	Line& flag(const char* key, bool value) { key_(key); text_ += value ? "true" : "false"; return *this; }
	Line& rect(const char* key, long left, long top, long right, long bottom) {
		key_(key);
		text_ += "[" + std::to_string(left) + "," + std::to_string(top) + "," + std::to_string(right) + "," + std::to_string(bottom) + "]";
		return *this;
	}
	Line& list(const char* key, const std::vector<std::string>& values) {
		key_(key); text_ += "[";
		for (size_t i = 0; i < values.size(); i++) { if (i) text_ += ","; text_ += "\""; text_ += escaped(values[i]); text_ += "\""; }
		text_ += "]";
		return *this;
	}
	std::string done() const { return text_ + "}\n"; }
private:
	void key_(const char* key) { text_ += ",\""; text_ += key; text_ += "\":"; }
	std::string text_;
};

inline void write(const std::string& bytes) {
	HANDLE out = GetStdHandle(STD_OUTPUT_HANDLE);
	if (out == nullptr || out == INVALID_HANDLE_VALUE) return;
	const char* at = bytes.data();
	size_t left = bytes.size();
	while (left > 0) {
		DWORD wrote = 0;
		if (!WriteFile(out, at, static_cast<DWORD>(left), &wrote, nullptr) || wrote == 0) return;
		at += wrote; left -= wrote;
	}
}

inline void emit(const Line& line) { write(line.done()); }

inline void fail(const char* code, const wchar_t* message) { emit(Line("error").ascii("code", code).str("message", message)); }

// --- The limits of one look ---

struct Budget {
	int nodes = 0, maxNodes = MAX_NODES, maxDepth = MAX_DEPTH;
	ULONGLONG started = 0, deadline = 0;
	bool truncated = false;
	const char* reason = "";

	void begin(const Options& o) {
		maxNodes = o.maxNodes; maxDepth = o.maxDepth; nodes = 0; truncated = false; reason = "";
		started = GetTickCount64();
		deadline = started + static_cast<ULONGLONG>(o.timeout) * 1000ULL;
	}
	// Whether one more thing may be looked at. Once it says no, it says why, and keeps saying no.
	bool more() {
		if (truncated) return false;
		if (nodes >= maxNodes) { truncated = true; reason = "nodes"; return false; }
		if (GetTickCount64() >= deadline) { truncated = true; reason = "time"; return false; }
		return true;
	}
	void spent() { nodes++; }
	long long ms() const { return static_cast<long long>(GetTickCount64() - started); }
};

inline void end(const Budget& budget) {
	emit(Line("end").num("nodes", budget.nodes).flag("truncated", budget.truncated).ascii("reason", budget.reason).num("ms", budget.ms()));
}

// --- Plain facts about the window ---

inline std::wstring className(HWND window) {
	wchar_t name[256] = {0};
	int length = GetClassNameW(window, name, 256);
	return std::wstring(name, length > 0 ? static_cast<size_t>(length) : 0);
}

// The file name of the program a window belongs to, without its folder; empty where Windows does not say.
inline std::wstring processName(HWND window, DWORD* processId) {
	DWORD pid = 0;
	GetWindowThreadProcessId(window, &pid);
	if (processId != nullptr) *processId = pid;
	if (pid == 0) return std::wstring();
	std::wstring found;
	HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
	if (process != nullptr) {
		wchar_t path[1024] = {0};
		DWORD size = 1024;
		if (QueryFullProcessImageNameW(process, 0, path, &size) && size > 0) {
			found.assign(path, size);
			size_t slash = found.find_last_of(L"\\/");
			if (slash != std::wstring::npos) found = found.substr(slash + 1);
		}
		CloseHandle(process);
	}
	return found;
}

// A caption or a label, asked with a time limit. Never used for a control that holds what was typed.
inline std::wstring caption(HWND window) {
	wchar_t text[512] = {0};
	DWORD_PTR copied = 0;
	SetLastError(ERROR_SUCCESS);
	if (SendMessageTimeoutW(window, WM_GETTEXT, 512, reinterpret_cast<LPARAM>(text), SMTO_ABORTIFHUNG, MESSAGE_MS, &copied) == 0)
		return std::wstring();
	if (copied > 511) copied = 511;
	return std::wstring(text, static_cast<size_t>(copied));
}

// The window a helper was told, checked. Says why not where there is none.
inline HWND target(const Options& o, int& exitCode) {
	HWND window = o.foreground ? GetForegroundWindow() : o.window;
	if (window == nullptr) {
		fail("no-window", o.foreground ? L"No window is in front." : L"No window was named. Give --hwnd with the window's number, or --foreground.");
		exitCode = o.foreground ? EXIT_NO_WINDOW : EXIT_USAGE;
		return nullptr;
	}
	if (!IsWindow(window)) {
		fail("no-window", L"There is no window with that number any more.");
		exitCode = EXIT_NO_WINDOW;
		return nullptr;
	}
	return window;
}

// The first line of every look: which helper, and the plain facts of the window. Returns whether the window's
// program answers; where it does not, nothing more is asked of it.
inline bool head(const char* helper, HWND window) {
	DWORD pid = 0;
	std::wstring program = processName(window, &pid);
	bool hung = IsHungAppWindow(window) != FALSE;
	DWORD affinity = 0;
	bool affinityKnown = GetWindowDisplayAffinity(window, &affinity) != FALSE;
	RECT r = {0, 0, 0, 0};
	GetWindowRect(window, &r);
	Line line("helper");
	line.ascii("name", helper).ascii("version", VERSION)
		.num("hwnd", static_cast<long long>(reinterpret_cast<ULONG_PTR>(window)))
		.str("class", className(window)).str("program", program).num("processId", pid)
		.flag("hung", hung).flag("visible", IsWindowVisible(window) != FALSE).flag("enabled", IsWindowEnabled(window) != FALSE)
		.flag("unicode", IsWindowUnicode(window) != FALSE).rect("rect", r.left, r.top, r.right, r.bottom);
	if (!hung) line.str("title", caption(window));
	if (affinityKnown) line.flag("hiddenFromCapture", affinity != 0);
	emit(line);
	if (hung) fail("hung", L"The program of this window does not answer, so nothing was asked of it.");
	return !hung;
}

inline int usage(const char* helper, const char* looks) {
	std::string text = std::string("VisionClaw native helper ") + helper + " " + VERSION + "\n" + looks + "\n"
		"It only looks: it changes nothing, sends no keys or clicks, writes no file, starts nothing and goes nowhere online.\n"
		"It never reads what was typed into a field.\n\n"
		"Options:\n"
		"  --hwnd N        the window to look at, by its number (decimal, or 0x and hexadecimal)\n"
		"  --foreground    the window that is in front\n"
		"  --max-nodes N   look at no more than N things (2000 unless said; at most 20000)\n"
		"  --max-depth N   go no deeper than N levels (12 unless said; at most 40)\n"
		"  --timeout N     stop looking after N seconds (20 unless said; at most 120)\n"
		"  --selftest      check that this program works, without looking at any window\n"
		"  --version       say the version\n"
		"  --help          say this\n\n"
		"It writes JSON lines in UTF-8. It ends with 0 when it looked, 2 for options it could not read, 3 where there is no\n"
		"such window, 4 where Windows did not give the interface it needs, 6 where the window's program does not answer.\n";
	write(text);
	return EXIT_OK;
}

// What every helper's self-test checks of the shared parts: the writer and the options. No window is looked at.
inline bool selftestShared(std::vector<std::string>& checks) {
	bool ok = true;
	const wchar_t tricky[] = L"a\"b\\c\né中\U0001F600";
	std::string line = Line("t").str("s", tricky).done();
	bool writer = line.find("a\\\"b\\\\c\\n") != std::string::npos && line.find("\xC3\xA9") != std::string::npos
		&& line.find("\xF0\x9F\x98\x80") != std::string::npos && line.back() == '\n';
	checks.push_back(writer ? "writer: ok" : "writer: FAILED"); ok = ok && writer;
	std::wstring longText(MAX_TEXT + 50, L'x');
	std::string cut = Line("t").str("s", longText).done();
	bool cutOk = cut.find("\"sCut\":true") != std::string::npos && cut.size() < MAX_TEXT + 60;
	checks.push_back(cutOk ? "long text: ok" : "long text: FAILED"); ok = ok && cutOk;
	wchar_t a0[] = L"x", a1[] = L"--hwnd", a2[] = L"0x1F", a3[] = L"--max-nodes", a4[] = L"999999", a5[] = L"--max-depth", a6[] = L"3";
	wchar_t* argv[] = {a0, a1, a2, a3, a4, a5, a6};
	Options o = parse(7, argv);
	bool options = o.problem.empty() && reinterpret_cast<ULONG_PTR>(o.window) == 0x1F && o.maxNodes == MAX_NODES_MOST && o.maxDepth == 3;
	checks.push_back(options ? "options: ok" : "options: FAILED"); ok = ok && options;
	wchar_t b1[] = L"--press";
	wchar_t* bad[] = {a0, b1};
	bool refused = !parse(2, bad).problem.empty();
	checks.push_back(refused ? "unknown option refused: ok" : "unknown option refused: FAILED"); ok = ok && refused;
	return ok;
}

inline int selftestDone(const char* helper, bool ok, const std::vector<std::string>& checks) {
	emit(Line("selftest").ascii("name", helper).ascii("version", VERSION).flag("ok", ok).list("checks", checks));
	return ok ? EXIT_OK : EXIT_NO_INTERFACE;
}

}  // namespace vc
