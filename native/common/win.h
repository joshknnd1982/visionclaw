// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw - the child windows of one window, as Windows itself has them: class, number, styles, and whether a
// control is drawn by its program, which is why a screen reader may get nothing from it.
//
// Every call was read on Microsoft Learn on 2026-11-21 and confirmed in WinUser.h and CommCtrl.h of the Windows SDK
// 10.0.26100.0. (API = https://learn.microsoft.com/en-us/windows/win32/api,
// L = https://learn.microsoft.com/en-us/windows/win32)
//   EnumChildWindows(parent, callback, value)   API/winuser/nf-winuser-enumchildwindows: every descendant, not only
//       the direct children; the callback returns TRUE to go on and FALSE to stop. Learn prefers it to a GetWindow
//       loop, which can meet a window that was destroyed meanwhile.
//   GetAncestor(window, GA_PARENT)              API/winuser/nf-winuser-getancestor: for how deep a child is.
//   GetWindowLongPtrW(window, GWL_STYLE / GWL_EXSTYLE)   API/winuser/nf-winuser-getwindowlongptrw: 0 on failure.
//   GetDlgCtrlID, GetClassNameW, GetWindowRect, IsWindowVisible, IsWindowEnabled    API/winuser/...
//   SendMessageTimeoutW with WM_GETTEXT         through vc::caption: with a time limit, never SendMessage.
//   The style numbers: L/winmsg/window-styles, L/controls/button-styles, static-control-styles, list-box-styles,
//       combo-box-styles, edit-control-styles, list-view-window-styles, tab-control-styles. BS_OWNERDRAW and
//       SS_OWNERDRAW are values of the low bits (BS_TYPEMASK, SS_TYPEMASK), not single bits. A tree view has no
//       style that says it is drawn by its program: that is not seen from outside, and is not claimed.
//
// THE TEXT OF AN EDIT CONTROL IS NEVER ASKED FOR: it is what someone typed. Learn gives no promise that a password
// field withholds its text from another program (edit-control-styles says nothing about it), so a control whose
// class says it holds typed text, or that has ES_PASSWORD, is never sent WM_GETTEXT. Its line says "typed".

#pragma once

#include "vc.h"
#include <commctrl.h>
#include <algorithm>
#include <cwctype>

namespace vc {

struct WinCount { int nodes = 0, visible = 0, ownerDrawn = 0, virtualLists = 0, typed = 0, deepest = 0; };

inline std::wstring lower(std::wstring text) {
	std::transform(text.begin(), text.end(), text.begin(), [](wchar_t c) { return static_cast<wchar_t>(std::towlower(c)); });
	return text;
}

// Whether a window class holds what someone typed or wrote: its text is then never asked for.
inline bool holdsTyped(const std::wstring& cls) {
	std::wstring low = lower(cls);
	static const wchar_t* const WORDS[] = {L"edit", L"richedit", L"scintilla", L"memo", L"textbox", L"textarea", L"password", L"consolewindowclass"};
	for (const wchar_t* word : WORDS) if (low.find(word) != std::wstring::npos) return true;
	return false;
}

struct WinWalk { HWND root; Budget* budget; bool print; WinCount* count; };

inline int depthOf(HWND root, HWND window) {
	int depth = 0;
	HWND at = window;
	while (at != nullptr && at != root && depth < 64) { at = GetAncestor(at, GA_PARENT); depth++; }
	return depth;
}

inline BOOL CALLBACK winChild(HWND window, LPARAM value) {
	WinWalk* walk = reinterpret_cast<WinWalk*>(value);
	if (!walk->budget->more()) return FALSE;
	int depth = depthOf(walk->root, window);
	if (depth > walk->budget->maxDepth) return TRUE;
	walk->budget->spent();
	std::wstring cls = className(window);
	std::wstring low = lower(cls);
	LONG_PTR style = GetWindowLongPtrW(window, GWL_STYLE);
	LONG_PTR exStyle = GetWindowLongPtrW(window, GWL_EXSTYLE);
	int id = GetDlgCtrlID(window);
	bool visible = IsWindowVisible(window) != FALSE, enabled = IsWindowEnabled(window) != FALSE;
	RECT r = {0, 0, 0, 0};
	GetWindowRect(window, &r);

	bool ownerDraw = false, virtualList = false, hasStrings = true, password = false;
	if (low == L"button") ownerDraw = (style & BS_TYPEMASK) == BS_OWNERDRAW;
	else if (low == L"static") ownerDraw = (style & SS_TYPEMASK) == SS_OWNERDRAW;
	else if (low == L"listbox" || low == L"combolbox") {
		ownerDraw = (style & (LBS_OWNERDRAWFIXED | LBS_OWNERDRAWVARIABLE)) != 0;
		hasStrings = !ownerDraw || (style & LBS_HASSTRINGS) != 0;
		virtualList = (style & LBS_NODATA) != 0;
	} else if (low == L"combobox") {
		ownerDraw = (style & (CBS_OWNERDRAWFIXED | CBS_OWNERDRAWVARIABLE)) != 0;
		hasStrings = !ownerDraw || (style & CBS_HASSTRINGS) != 0;
	} else if (low == L"syslistview32") {
		ownerDraw = (style & LVS_OWNERDRAWFIXED) != 0;
		virtualList = (style & LVS_OWNERDATA) != 0;
	} else if (low == L"systabcontrol32") {
		ownerDraw = (style & TCS_OWNERDRAWFIXED) != 0;
	}
	bool typed = holdsTyped(cls);
	if (typed && (style & ES_PASSWORD) != 0) password = true;

	WinCount& count = *walk->count;
	count.nodes++;
	if (visible) count.visible++;
	if (ownerDraw) count.ownerDrawn++;
	if (virtualList) count.virtualLists++;
	if (typed) count.typed++;
	if (depth > count.deepest) count.deepest = depth;

	if (walk->print) {
		wchar_t styleText[32] = {0}, exText[32] = {0};
		swprintf(styleText, 32, L"0x%08llX", static_cast<unsigned long long>(static_cast<ULONG_PTR>(style)) & 0xFFFFFFFFULL);
		swprintf(exText, 32, L"0x%08llX", static_cast<unsigned long long>(static_cast<ULONG_PTR>(exStyle)) & 0xFFFFFFFFULL);
		Line line("node");
		line.ascii("layer", "win32").num("depth", depth).num("hwnd", static_cast<long long>(reinterpret_cast<ULONG_PTR>(window)))
			.str("class", cls).num("id", id).flag("visible", visible).flag("enabled", enabled)
			.flag("tabStop", (style & WS_TABSTOP) != 0).str("style", styleText).str("exStyle", exText)
			.flag("ownerDraw", ownerDraw).flag("hasStrings", hasStrings).flag("virtualList", virtualList)
			.flag("typed", typed).flag("password", password).rect("rect", r.left, r.top, r.right, r.bottom);
		// A label or a caption only; never what was typed.
		if (!typed) line.str("text", caption(window));
		emit(line);
	}
	return TRUE;
}

// Walks every child window. Always true: a window without child windows is a finding, not a failure.
inline bool winWalk(HWND window, Budget& budget, bool print, WinCount& count) {
	WinWalk walk = {window, &budget, print, &count};
	EnumChildWindows(window, winChild, reinterpret_cast<LPARAM>(&walk));
	return true;
}

inline void winSummary(const WinCount& count) {
	emit(Line("layer").ascii("name", "win32").flag("answers", true).num("nodes", count.nodes).num("visible", count.visible)
		.num("ownerDrawn", count.ownerDrawn).num("virtualLists", count.virtualLists).num("typed", count.typed)
		.num("deepest", count.deepest));
}

}  // namespace vc
