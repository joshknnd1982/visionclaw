// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw on Linux - the frame of a native helper that is built on the user's own computer, as native/frame/uia-filter.cpp
// is on Windows. looker.py reads the window through AT-SPI and hands this program the plain facts of each element on standard
// input, one element a line; it answers with the numbers of the elements that fit. A local model writes only the lines between
// the two marks below: the body of ONE function that says, for one element, whether the helper reports it. onlinux/deeplook.py
// checks those lines before anything is built, and what the built program uses of the system before it is run.

#include <clocale>
#include <cstdio>
#include <cstring>
#include <cwctype>
#include <string>
#include <vector>

namespace vc {

struct Seen {
	std::wstring name, cls, framework, localized, id;
	std::string typeName;
	int depth = 0;
	bool control = false, focusable = false, focused = false, enabled = true, offscreen = false, password = false;
	std::vector<std::string> patterns;
};

inline std::wstring small(std::wstring text) {
	for (wchar_t& c : text) c = static_cast<wchar_t>(towlower(static_cast<wint_t>(c)));
	return text;
}

// What the model's lines may use besides the facts of `seen`: comparisons that ignore capital and small letters.
inline bool equals(const std::wstring& text, const wchar_t* other) { return small(text) == small(other); }
inline bool contains(const std::wstring& text, const wchar_t* part) { return small(text).find(small(part)) != std::wstring::npos; }
inline bool startsWith(const std::wstring& text, const wchar_t* part) {
	std::wstring b = small(part);
	return small(text).compare(0, b.size(), b) == 0;
}
inline bool isKind(const Seen& seen, const char* kind) { return seen.typeName == kind; }
inline bool has(const Seen& seen, const char* pattern) {
	for (const std::string& name : seen.patterns) if (name == pattern) return true;
	return false;
}

inline std::wstring wide(const std::string& text) {
	std::wstring found;
	for (size_t at = 0; at < text.size();) {
		unsigned char first = static_cast<unsigned char>(text[at++]);
		int more = first >= 0xF0 ? 3 : first >= 0xE0 ? 2 : first >= 0xC0 ? 1 : 0;
		unsigned long code = more == 3 ? first & 0x07 : more == 2 ? first & 0x0F : more == 1 ? first & 0x1F : first;
		while (more-- > 0 && at < text.size()) code = (code << 6) | (static_cast<unsigned char>(text[at++]) & 0x3F);
		found.push_back(static_cast<wchar_t>(code));
	}
	return found;
}

inline std::vector<std::string> cut(const std::string& text, char mark) {
	std::vector<std::string> parts(1);
	for (char c : text) if (c == mark) parts.push_back(""); else parts.back().push_back(c);
	return parts;
}

// name, class, framework, kind in the user's language, id, plain kind, depth, the six facts as 0 and 1, the patterns.
inline bool read(const std::string& line, Seen& seen) {
	std::vector<std::string> parts = cut(line, '\t');
	if (parts.size() != 9 || parts[7].size() != 6) return false;
	seen.name = wide(parts[0]); seen.cls = wide(parts[1]); seen.framework = wide(parts[2]); seen.localized = wide(parts[3]); seen.id = wide(parts[4]);
	seen.typeName = parts[5];
	for (char c : parts[6]) if (c >= '0' && c <= '9') seen.depth = seen.depth * 10 + (c - '0');
	seen.control = parts[7][0] == '1'; seen.focusable = parts[7][1] == '1'; seen.focused = parts[7][2] == '1';
	seen.enabled = parts[7][3] == '1'; seen.offscreen = parts[7][4] == '1'; seen.password = parts[7][5] == '1';
	seen.patterns = cut(parts[8], ',');
	return true;
}

}  // namespace vc

using vc::equals; using vc::contains; using vc::startsWith; using vc::isKind; using vc::has;

// @@NAME@@: @@LOOKS@@

// Whether the helper reports this element.
static bool wanted(const vc::Seen& seen) {
//@@BODY-BEGINS@@
@@BODY@@
//@@BODY-ENDS@@
}

int main(int argc, char** argv) {
	setlocale(LC_CTYPE, "C.UTF-8");
	if (argc == 2 && std::strcmp(argv[1], "--selftest") == 0) {
		// Its own lines are tried on a made-up element: they must answer, whatever they answer.
		vc::Seen made;
		bool read = vc::read("Save\t\t\tpush button\t\tbutton\t3\t110100\tinvoke,text", made) && made.name == L"Save" && made.depth == 3 && has(made, "invoke");
		bool answered = wanted(made) || !wanted(made);
		std::puts(read && answered ? "{\"kind\": \"selftest\", \"ok\": true, \"checks\": [\"its own lines answer for a made-up element: ok\"]}"
			: "{\"kind\": \"selftest\", \"ok\": false, \"checks\": [\"its own lines: FAILED\"]}");
		return read && answered ? 0 : 4;
	}
	std::string text;
	char piece[4096];
	size_t count;
	while ((count = std::fread(piece, 1, sizeof piece, stdin)) > 0) text.append(piece, count);
	int number = 0;
	for (const std::string& line : vc::cut(text, '\n')) {
		vc::Seen seen;
		if (vc::read(line, seen) && wanted(seen)) std::printf("%d\n", number);
		number++;
	}
	std::puts("end");
	return 0;
}
