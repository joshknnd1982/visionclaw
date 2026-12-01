// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw - one window as UI Automation reports it, read from outside: names, kinds and states, never values.
//
// Every call was read on Microsoft Learn on 2026-11-21 and confirmed in UIAutomationClient.h and
// UIAutomationCore.h of the Windows SDK 10.0.26100.0. (API = https://learn.microsoft.com/en-us/windows/win32/api,
// WA = https://learn.microsoft.com/en-us/windows/win32/winauto)
//   Threading       WA/uiauto-threading: a client makes its calls on a thread that owns no windows, in the
//                   multithreaded apartment: CoInitializeEx(NULL, COINIT_MULTITHREADED). This program has no window.
//   Creating        WA/uiauto-creatingcuiautomation: CoCreateInstance(CLSID_CUIAutomation, NULL,
//                   CLSCTX_INPROC_SERVER, IID_IUIAutomation, ...). CUIAutomation8 gives IUIAutomation2, whose
//                   put_ConnectionTimeout and put_TransactionTimeout (milliseconds; 2 and 20 seconds unless set)
//                   let a call to a provider that does not answer end with UIA_E_TIMEOUT:
//                   API/uiautomationclient/nf-uiautomationclient-iuiautomation2-put_connectiontimeout.
//   The window      IUIAutomation::ElementFromHandleBuildCache(UIA_HWND, request, element). Learn warns against
//                   searching the descendants of the desktop root (WA/uiauto-obtainingelements): a helper starts
//                   from the window it was told and never from the root.
//   The cache       WA/uiauto-cachingforclients: CreateCacheRequest, AddProperty, put_TreeFilter. Properties are
//                   fetched with the element in one call across programs. The elements keep their link to the
//                   window (the mode Full, which is the default), because the walk goes on from them.
//   Children        IUIAutomationElement::FindAllBuildCache(TreeScope_Children, condition, request, found), one
//                   level at a time; Learn prefers it to a tree walker. found is NULL where there is none.
//                   IUIAutomationElementArray::get_Length, GetElement (zero-based).
//   Reading         IUIAutomationElement::get_Cached... and GetCachedPropertyValue(PROPERTYID, VARIANT*). The
//                   caller frees each BSTR (SysFreeString) and releases each element.
//   Property ids    WA/uiauto-automation-element-propids and WA/uiauto-control-pattern-availability-propids; the
//                   header has the same numbers. Whether a pattern is there is read as a cached yes or no; no
//                   pattern is ever fetched, so nothing can be pressed, set or changed through this file.
//   Passwords       UIA_IsPasswordPropertyId: "contains protected content or a password". The Value property
//                   (30045) is never requested here, for any element.
//   Errors          WA/uiauto-error-codes: UIA_E_ELEMENTNOTAVAILABLE where an element went away meanwhile; an
//                   element that fails is left out and the walk goes on.

#pragma once

#include "vc.h"
#include <objbase.h>
#include <oleauto.h>
#include <uiautomation.h>

namespace vc {

struct ControlTypeName { CONTROLTYPEID id; const char* name; };
// The control types of WA/uiauto-controltype-ids, in plain words.
inline const char* controlTypeName(CONTROLTYPEID id) {
	static const ControlTypeName NAMES[] = {
		{UIA_ButtonControlTypeId, "button"}, {UIA_CalendarControlTypeId, "calendar"}, {UIA_CheckBoxControlTypeId, "check box"},
		{UIA_ComboBoxControlTypeId, "combo box"}, {UIA_EditControlTypeId, "edit"}, {UIA_HyperlinkControlTypeId, "link"},
		{UIA_ImageControlTypeId, "image"}, {UIA_ListItemControlTypeId, "list item"}, {UIA_ListControlTypeId, "list"},
		{UIA_MenuControlTypeId, "menu"}, {UIA_MenuBarControlTypeId, "menu bar"}, {UIA_MenuItemControlTypeId, "menu item"},
		{UIA_ProgressBarControlTypeId, "progress bar"}, {UIA_RadioButtonControlTypeId, "radio button"},
		{UIA_ScrollBarControlTypeId, "scroll bar"}, {UIA_SliderControlTypeId, "slider"}, {UIA_SpinnerControlTypeId, "spinner"},
		{UIA_StatusBarControlTypeId, "status bar"}, {UIA_TabControlTypeId, "tab control"}, {UIA_TabItemControlTypeId, "tab"},
		{UIA_TextControlTypeId, "text"}, {UIA_ToolBarControlTypeId, "toolbar"}, {UIA_ToolTipControlTypeId, "tooltip"},
		{UIA_TreeControlTypeId, "tree"}, {UIA_TreeItemControlTypeId, "tree item"}, {UIA_CustomControlTypeId, "custom control"},
		{UIA_GroupControlTypeId, "group"}, {UIA_ThumbControlTypeId, "thumb"}, {UIA_DataGridControlTypeId, "data grid"},
		{UIA_DataItemControlTypeId, "data item"}, {UIA_DocumentControlTypeId, "document"}, {UIA_SplitButtonControlTypeId, "split button"},
		{UIA_WindowControlTypeId, "window"}, {UIA_PaneControlTypeId, "pane"}, {UIA_HeaderControlTypeId, "header"},
		{UIA_HeaderItemControlTypeId, "header item"}, {UIA_TableControlTypeId, "table"}, {UIA_TitleBarControlTypeId, "title bar"},
		{UIA_SeparatorControlTypeId, "separator"}, {UIA_SemanticZoomControlTypeId, "semantic zoom"}, {UIA_AppBarControlTypeId, "app bar"},
	};
	for (const ControlTypeName& entry : NAMES) if (entry.id == id) return entry.name;
	return "unknown";
}

struct PatternName { PROPERTYID available; const char* name; };
// Which patterns an element says it has, each read as a cached yes or no. The pattern itself is never fetched.
static const PatternName PATTERNS[] = {
	{UIA_IsInvokePatternAvailablePropertyId, "invoke"}, {UIA_IsValuePatternAvailablePropertyId, "value"},
	{UIA_IsRangeValuePatternAvailablePropertyId, "range value"}, {UIA_IsTogglePatternAvailablePropertyId, "toggle"},
	{UIA_IsExpandCollapsePatternAvailablePropertyId, "expand collapse"}, {UIA_IsSelectionItemPatternAvailablePropertyId, "selection item"},
	{UIA_IsSelectionPatternAvailablePropertyId, "selection"}, {UIA_IsScrollPatternAvailablePropertyId, "scroll"},
	{UIA_IsGridPatternAvailablePropertyId, "grid"}, {UIA_IsTablePatternAvailablePropertyId, "table"},
	{UIA_IsTextPatternAvailablePropertyId, "text"}, {UIA_IsLegacyIAccessiblePatternAvailablePropertyId, "legacy accessible"},
	{UIA_IsWindowPatternAvailablePropertyId, "window"}, {UIA_IsTransformPatternAvailablePropertyId, "transform"},
};

static const PROPERTYID PROPERTIES[] = {
	UIA_NamePropertyId, UIA_ClassNamePropertyId, UIA_FrameworkIdPropertyId, UIA_ControlTypePropertyId,
	UIA_LocalizedControlTypePropertyId, UIA_AutomationIdPropertyId, UIA_IsKeyboardFocusablePropertyId,
	UIA_HasKeyboardFocusPropertyId, UIA_BoundingRectanglePropertyId, UIA_IsOffscreenPropertyId, UIA_AccessKeyPropertyId,
	UIA_AcceleratorKeyPropertyId, UIA_HelpTextPropertyId, UIA_ItemStatusPropertyId, UIA_IsPasswordPropertyId,
	UIA_IsEnabledPropertyId, UIA_IsControlElementPropertyId, UIA_LabeledByPropertyId, UIA_NativeWindowHandlePropertyId,
};

inline std::wstring taken(BSTR text) {
	std::wstring found;
	if (text != nullptr) { found.assign(text, SysStringLen(text)); SysFreeString(text); }
	return found;
}

// The plain facts of one element, as a helper that was built on this computer is handed them: its own lines say
// only which elements are wanted, and never touch Windows themselves (native/frame/uia-filter.cpp).
struct Seen {
	std::wstring name, cls, framework, localized, id;
	const char* typeName = "";
	int type = 0, depth = 0;
	bool control = false, focusable = false, focused = false, enabled = true, offscreen = false, password = false;
	std::vector<std::string> patterns;
};

// What one walk through UI Automation counted.
struct UiaCount { int nodes = 0, named = 0, controls = 0, focusable = 0, focusableUnnamed = 0, deepest = 0, reported = 0; };

class Uia {
public:
	~Uia() { close(); }

	// Starts COM and the UI Automation client. False where Windows does not give it.
	bool open(int timeoutSeconds) {
		HRESULT hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
		if (FAILED(hr)) return false;
		com_ = true;
		IUIAutomation2* newer = nullptr;
		hr = CoCreateInstance(CLSID_CUIAutomation8, nullptr, CLSCTX_INPROC_SERVER, IID_IUIAutomation2, reinterpret_cast<void**>(&newer));
		if (SUCCEEDED(hr) && newer != nullptr) {
			// A provider that does not answer ends the call instead of holding this program.
			DWORD most = static_cast<DWORD>(timeoutSeconds) * 1000;
			newer->put_ConnectionTimeout(most < 2000 ? most : 2000);
			newer->put_TransactionTimeout(most < 5000 ? most : 5000);
			automation_ = newer;
		} else {
			hr = CoCreateInstance(CLSID_CUIAutomation, nullptr, CLSCTX_INPROC_SERVER, IID_IUIAutomation, reinterpret_cast<void**>(&automation_));
			if (FAILED(hr) || automation_ == nullptr) return false;
		}
		if (FAILED(automation_->CreateCacheRequest(&request_)) || request_ == nullptr) return false;
		for (PROPERTYID id : PROPERTIES) request_->AddProperty(id);
		for (const PatternName& pattern : PATTERNS) request_->AddProperty(pattern.available);
		// Every element is cached, not only those of the control view, so that what a program hides from the control
		// view is seen too; each line says whether the element is a control.
		IUIAutomationCondition* raw = nullptr;
		if (SUCCEEDED(automation_->get_RawViewCondition(&raw)) && raw != nullptr) { request_->put_TreeFilter(raw); raw->Release(); }
		if (FAILED(automation_->CreateTrueCondition(&all_)) || all_ == nullptr) return false;
		return true;
	}

	void close() {
		if (all_) { all_->Release(); all_ = nullptr; }
		if (request_) { request_->Release(); request_ = nullptr; }
		if (automation_) { automation_->Release(); automation_ = nullptr; }
		if (com_) { CoUninitialize(); com_ = false; }
	}

	// Where set, only the elements it says yes to are written; every element is still walked and counted.
	bool (*wanted)(const Seen&) = nullptr;

	// Walks the window. With print, every element is written as a line. Returns false where UI Automation gave no
	// element for the window at all.
	bool walk(HWND window, Budget& budget, bool print, UiaCount& count) {
		IUIAutomationElement* root = nullptr;
		HRESULT hr = automation_->ElementFromHandleBuildCache(static_cast<UIA_HWND>(window), request_, &root);
		if (FAILED(hr) || root == nullptr) return false;
		visit(root, 0, budget, print, count);
		root->Release();
		return true;
	}

private:
	static bool yes(IUIAutomationElement* element, PROPERTYID id) {
		VARIANT value;
		VariantInit(&value);
		bool found = SUCCEEDED(element->GetCachedPropertyValue(id, &value)) && value.vt == VT_BOOL && value.boolVal != VARIANT_FALSE;
		VariantClear(&value);
		return found;
	}

	void visit(IUIAutomationElement* element, int depth, Budget& budget, bool print, UiaCount& count) {
		if (!budget.more()) return;
		budget.spent();
		BSTR text = nullptr;
		std::wstring name, cls, framework, localized, id, accessKey, accelerator, help, status;
		if (SUCCEEDED(element->get_CachedName(&text))) name = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedClassName(&text))) cls = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedFrameworkId(&text))) framework = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedLocalizedControlType(&text))) localized = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedAutomationId(&text))) id = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedAccessKey(&text))) accessKey = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedAcceleratorKey(&text))) accelerator = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedHelpText(&text))) help = taken(text);
		text = nullptr; if (SUCCEEDED(element->get_CachedItemStatus(&text))) status = taken(text);
		CONTROLTYPEID type = 0;
		element->get_CachedControlType(&type);
		BOOL focusable = FALSE, focused = FALSE, offscreen = FALSE, password = FALSE, enabled = TRUE, control = TRUE;
		element->get_CachedIsKeyboardFocusable(&focusable);
		element->get_CachedHasKeyboardFocus(&focused);
		element->get_CachedIsOffscreen(&offscreen);
		element->get_CachedIsPassword(&password);
		element->get_CachedIsEnabled(&enabled);
		element->get_CachedIsControlElement(&control);
		RECT r = {0, 0, 0, 0};
		element->get_CachedBoundingRectangle(&r);
		UIA_HWND native = nullptr;
		element->get_CachedNativeWindowHandle(&native);
		// The element that labels this one, by its name. It is asked for only where there is one.
		std::wstring labelledBy;
		IUIAutomationElement* label = nullptr;
		if (SUCCEEDED(element->get_CachedLabeledBy(&label)) && label != nullptr) {
			BSTR labelName = nullptr;
			if (SUCCEEDED(label->get_CurrentName(&labelName))) labelledBy = taken(labelName);
			label->Release();
		}
		std::vector<std::string> patterns;
		for (const PatternName& pattern : PATTERNS) if (yes(element, pattern.available)) patterns.push_back(pattern.name);

		count.nodes++;
		if (!name.empty()) count.named++;
		if (control) count.controls++;
		if (focusable) { count.focusable++; if (name.empty()) count.focusableUnnamed++; }
		if (depth > count.deepest) count.deepest = depth;

		bool write = print;
		if (write && wanted != nullptr) {
			Seen seen;
			seen.name = name; seen.cls = cls; seen.framework = framework; seen.localized = localized; seen.id = id;
			seen.typeName = controlTypeName(type); seen.type = type; seen.depth = depth;
			seen.control = control != FALSE; seen.focusable = focusable != FALSE; seen.focused = focused != FALSE;
			seen.enabled = enabled != FALSE; seen.offscreen = offscreen != FALSE; seen.password = password != FALSE;
			seen.patterns = patterns;
			write = wanted(seen);
			if (write) count.reported++;
		}
		if (write) {
			Line line("node");
			line.ascii("layer", "uia").num("depth", depth).str("name", name).num("type", type).ascii("typeName", controlTypeName(type))
				.strIf("localized", localized).strIf("class", cls).strIf("framework", framework).strIf("id", id)
				.flag("control", control != FALSE).flag("focusable", focusable != FALSE).flag("focused", focused != FALSE)
				.flag("enabled", enabled != FALSE).flag("offscreen", offscreen != FALSE).flag("password", password != FALSE)
				.strIf("accessKey", accessKey).strIf("accelerator", accelerator).strIf("help", help).strIf("status", status)
				.strIf("labelledBy", labelledBy).list("patterns", patterns).rect("rect", r.left, r.top, r.right, r.bottom);
			if (native != nullptr) line.num("hwnd", static_cast<long long>(reinterpret_cast<ULONG_PTR>(native)));
			emit(line);
		}

		if (depth >= budget.maxDepth) return;
		IUIAutomationElementArray* children = nullptr;
		if (FAILED(element->FindAllBuildCache(TreeScope_Children, all_, request_, &children)) || children == nullptr) return;
		int length = 0;
		children->get_Length(&length);
		for (int i = 0; i < length && budget.more(); i++) {
			IUIAutomationElement* child = nullptr;
			if (SUCCEEDED(children->GetElement(i, &child)) && child != nullptr) {
				visit(child, depth + 1, budget, print, count);
				child->Release();
			}
		}
		children->Release();
	}

	bool com_ = false;
	IUIAutomation* automation_ = nullptr;
	IUIAutomationCacheRequest* request_ = nullptr;
	IUIAutomationCondition* all_ = nullptr;
};

inline void uiaSummary(const UiaCount& count, bool answers) {
	emit(Line("layer").ascii("name", "uia").flag("answers", answers).num("nodes", count.nodes).num("named", count.named)
		.num("controls", count.controls).num("focusable", count.focusable).num("focusableUnnamed", count.focusableUnnamed)
		.num("deepest", count.deepest));
}

}  // namespace vc
