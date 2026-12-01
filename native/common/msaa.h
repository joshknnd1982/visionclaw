// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw - one window as MSAA (IAccessible) reports it, read from outside, and whether it answers IAccessible2.
//
// Every call was read on Microsoft Learn on 2026-11-21 and confirmed in oleacc.h, WinUser.h and ServProv.h of the
// Windows SDK 10.0.26100.0. (API = https://learn.microsoft.com/en-us/windows/win32/api,
// WA = https://learn.microsoft.com/en-us/windows/win32/winauto)
//   AccessibleObjectFromWindow(hwnd, OBJID_CLIENT, IID_IAccessible, &p)   API/oleacc/nf-oleacc-accessibleobjectfromwindow
//   AccessibleChildren(parent, 0, count, variants, &obtained)             API/oleacc/nf-oleacc-accessiblechildren:
//       VT_DISPATCH is a child object of its own (QueryInterface for IAccessible, then Release both); VT_I4 is a
//       simple child, read from the PARENT with that number, and it has no children. S_FALSE: fewer than asked.
//   IAccessible::get_accChildCount, get_accName, get_accRole, get_accState, get_accValue, get_accDefaultAction,
//       get_accKeyboardShortcut, get_accDescription, accLocation (left, top, WIDTH, HEIGHT, in screen coordinates)
//       API/oleacc/nf-oleacc-iaccessible-...: S_FALSE and DISP_E_MEMBERNOTFOUND mean there is none; WA/checking-
//       iaccessible-return-values says to check the pointer and the VARIANT's type, not only the result.
//   GetRoleTextW(role, buffer, size), GetStateTextW(ONE state bit, buffer, size)   API/oleacc/nf-oleacc-getroletextw,
//       nf-oleacc-getstatetextw: "accepts only one state bit at a time".
//   STATE_SYSTEM_INVISIBLE: WA/object-state-constants: clients "must not communicate information" about such an
//       object unless STATE_SYSTEM_OFFSCREEN is also set. So it is counted as not shown and not looked into.
//   State and role numbers: WA/object-state-constants and oleacc.h. STATE_SYSTEM_PROTECTED marks a password field
//       (WA/edit-control: its value "returns E_ACCESSDENIED").
//   IServiceProvider::QueryService(service, interface, &p)   WA/using-queryservice-to-expose-a-native-object-model-
//       interface-for-an-iaccessible-object; ServProv.h.
//   IAccessible2's interface id is not Microsoft's: E89F726E-C4F4-4c19-BB19-B647D7FA8478, read on 2026-11-21 in
//       api/Accessible2.idl of the IAccessible2 project (github.com/LinuxA11y/IAccessible2), above "interface
//       IAccessible2 : IAccessible". NVDA 2026.3.1 asks the same way (source/IAccessibleHandler/__init__.py,
//       normalizeIAccessible): QueryService with IAccessible's id as the service and IAccessible2 as the interface.
//       Only the id is used; nothing of that project is copied and none of IAccessible2's methods is called.
//
// A VALUE IS READ ONLY WHERE IT IS A SETTING: a slider, a progress bar, a spin button, a combo box, a scroll bar, a
// dial, an indicator. For text, a document and everything else the value is what someone typed or wrote, and it
// is not asked for at all. A protected object is never asked for its value. Nothing is ever done to an object:
// accDoDefaultAction, accSelect and put_accValue are not called anywhere in this file.
//
// MSAA has no time limit of its own: a call into a program that does not answer waits. So nothing here is called
// for a window whose program is hung (vc::head says so first), and whoever starts the helper ends it at its time.

#pragma once

#include "vc.h"
#include <objbase.h>
#include <oleauto.h>
#include <oleacc.h>
#include <servprov.h>

namespace vc {

// E89F726E-C4F4-4c19-BB19-B647D7FA8478 (see above for where it was read).
static const IID IID_IAccessible2_ = {0xE89F726E, 0xC4F4, 0x4c19, {0xBB, 0x19, 0xB6, 0x47, 0xD7, 0xFA, 0x84, 0x78}};

// At most this many children of one object are asked for: a list may have thousands of items.
const long MAX_CHILDREN = 1000;

struct MsaaCount { int nodes = 0, named = 0, focusable = 0, focusableUnnamed = 0, deepest = 0, ia2 = 0, asked = 0, notShown = 0; };

inline bool settingRole(long role) {
	return role == ROLE_SYSTEM_SLIDER || role == ROLE_SYSTEM_PROGRESSBAR || role == ROLE_SYSTEM_SPINBUTTON
		|| role == ROLE_SYSTEM_COMBOBOX || role == ROLE_SYSTEM_SCROLLBAR || role == ROLE_SYSTEM_DIAL || role == ROLE_SYSTEM_INDICATOR;
}

inline std::wstring bstr(BSTR text) {
	std::wstring found;
	if (text != nullptr) { found.assign(text, SysStringLen(text)); SysFreeString(text); }
	return found;
}

class Msaa {
public:
	~Msaa() { if (com_) CoUninitialize(); }

	bool open() {
		if (com_) return true;
		com_ = SUCCEEDED(CoInitializeEx(nullptr, COINIT_MULTITHREADED));
		return com_;
	}

	// Walks the window's client object. With print, every object is written as a line. probe: how many objects are
	// asked whether they answer IAccessible2. False where MSAA gave no object for the window.
	bool walk(HWND window, Budget& budget, bool print, MsaaCount& count, int probe) {
		IAccessible* root = nullptr;
		HRESULT hr = AccessibleObjectFromWindow(window, static_cast<DWORD>(OBJID_CLIENT), IID_IAccessible, reinterpret_cast<void**>(&root));
		if (FAILED(hr) || root == nullptr) return false;
		probe_ = probe;
		visit(root, CHILDID_SELF, 0, budget, print, count);
		root->Release();
		return true;
	}

private:
	static bool answersIa2(IAccessible* object) {
		IServiceProvider* provider = nullptr;
		if (FAILED(object->QueryInterface(IID_IServiceProvider, reinterpret_cast<void**>(&provider))) || provider == nullptr) return false;
		IUnknown* found = nullptr;
		HRESULT hr = provider->QueryService(IID_IAccessible, IID_IAccessible2_, reinterpret_cast<void**>(&found));
		provider->Release();
		if (SUCCEEDED(hr) && found != nullptr) { found->Release(); return true; }
		return false;
	}

	void visit(IAccessible* object, long childId, int depth, Budget& budget, bool print, MsaaCount& count) {
		if (!budget.more()) return;
		budget.spent();
		VARIANT self;
		VariantInit(&self);
		self.vt = VT_I4;
		self.lVal = childId;

		BSTR text = nullptr;
		std::wstring name, action, shortcut, description, value, roleText;
		if (object->get_accName(self, &text) == S_OK) name = bstr(text);
		long role = 0;
		VARIANT found;
		VariantInit(&found);
		if (object->get_accRole(self, &found) == S_OK) {
			if (found.vt == VT_I4) {
				role = found.lVal;
				wchar_t words[128] = {0};
				UINT length = GetRoleTextW(static_cast<DWORD>(role), words, 128);
				roleText.assign(words, length);
			} else if (found.vt == VT_BSTR && found.bstrVal != nullptr) {
				roleText.assign(found.bstrVal, SysStringLen(found.bstrVal));
			}
		}
		VariantClear(&found);
		long state = 0;
		VariantInit(&found);
		if (object->get_accState(self, &found) == S_OK && found.vt == VT_I4) state = found.lVal;
		VariantClear(&found);
		std::vector<std::string> states;
		for (int bit = 0; bit < 31; bit++) {
			DWORD one = static_cast<DWORD>(1) << bit;
			if ((static_cast<DWORD>(state) & one) == 0) continue;
			wchar_t words[128] = {0};
			UINT length = GetStateTextW(one, words, 128);
			if (length > 0) states.push_back(utf8(words, length));
		}
		// What is marked as not shown is counted and nothing more: Learn says a client must not pass on information
		// about an invisible object unless it is only off the screen, and that MSAA shows no children of one. Without
		// this, the scroll bars and title bars Windows adds to every control are counted as if a person met them
		// (seen on 2026-11-21: 214 objects in a window of nine controls).
		if ((state & STATE_SYSTEM_INVISIBLE) != 0 && (state & STATE_SYSTEM_OFFSCREEN) == 0) { count.notShown++; return; }
		bool isProtected = (state & STATE_SYSTEM_PROTECTED) != 0;
		bool hasValue = false;
		if (settingRole(role) && !isProtected) {
			text = nullptr;
			if (object->get_accValue(self, &text) == S_OK && text != nullptr) { value = bstr(text); hasValue = true; }
		}
		text = nullptr; if (object->get_accDefaultAction(self, &text) == S_OK) action = bstr(text);
		text = nullptr; if (object->get_accKeyboardShortcut(self, &text) == S_OK) shortcut = bstr(text);
		text = nullptr; if (object->get_accDescription(self, &text) == S_OK) description = bstr(text);
		long left = 0, top = 0, width = 0, height = 0;
		bool placed = object->accLocation(&left, &top, &width, &height, self) == S_OK;

		long children = 0;
		if (childId == CHILDID_SELF) object->get_accChildCount(&children);
		bool ia2 = false;
		if (childId == CHILDID_SELF && count.asked < probe_) { count.asked++; ia2 = answersIa2(object); if (ia2) count.ia2++; }

		bool focusable = (state & STATE_SYSTEM_FOCUSABLE) != 0;
		count.nodes++;
		if (!name.empty()) count.named++;
		if (focusable) { count.focusable++; if (name.empty()) count.focusableUnnamed++; }
		if (depth > count.deepest) count.deepest = depth;

		if (print) {
			Line line("node");
			line.ascii("layer", "msaa").num("depth", depth).str("name", name).num("role", role).str("roleText", roleText)
				.num("state", state).list("states", states).flag("simple", childId != CHILDID_SELF).num("children", children)
				.flag("protected", isProtected).strIf("action", action).strIf("shortcut", shortcut).strIf("description", description);
			if (hasValue) line.str("value", value);
			if (placed) line.rect("rect", left, top, left + width, top + height);
			if (ia2) line.flag("ia2", true);
			emit(line);
		}

		if (childId != CHILDID_SELF || children <= 0 || depth >= budget.maxDepth) return;
		long ask = children > MAX_CHILDREN ? MAX_CHILDREN : children;
		std::vector<VARIANT> items(static_cast<size_t>(ask));
		for (VARIANT& item : items) VariantInit(&item);
		long obtained = 0;
		HRESULT hr = AccessibleChildren(object, 0, ask, items.data(), &obtained);
		if (FAILED(hr)) obtained = 0;
		if (obtained > ask) obtained = ask;
		for (long i = 0; i < obtained; i++) {
			VARIANT& item = items[static_cast<size_t>(i)];
			if (item.vt == VT_DISPATCH && item.pdispVal != nullptr) {
				IAccessible* child = nullptr;
				if (SUCCEEDED(item.pdispVal->QueryInterface(IID_IAccessible, reinterpret_cast<void**>(&child))) && child != nullptr) {
					if (budget.more()) visit(child, CHILDID_SELF, depth + 1, budget, print, count);
					child->Release();
				}
			} else if (item.vt == VT_I4) {
				if (budget.more()) visit(object, item.lVal, depth + 1, budget, print, count);
			}
			VariantClear(&item);
		}
	}

	bool com_ = false;
	int probe_ = 0;
};

inline void msaaSummary(const MsaaCount& count, bool answers) {
	emit(Line("layer").ascii("name", "msaa").flag("answers", answers).num("nodes", count.nodes).num("named", count.named)
		.num("focusable", count.focusable).num("focusableUnnamed", count.focusableUnnamed).num("deepest", count.deepest)
		.num("askedForIa2", count.asked).num("ia2", count.ia2).num("notShown", count.notShown));
}

}  // namespace vc
