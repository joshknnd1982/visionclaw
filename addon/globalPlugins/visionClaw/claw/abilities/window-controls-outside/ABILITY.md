---
name: List the controls Windows itself reports in this program
description: Lists what UI Automation, Windows' own interface for screen readers, reports in the window of the program in front, three levels deep.
type: accessibility
app type: not windows shell
when: controls windows reports, controls does windows report, windows itself report, from outside nvda, ui automation tree, ui automation report, controls windows itself
params:
- app | name | which program is in front | here: app
powershell: Add-Type -AssemblyName UIAutomationClient; Add-Type -AssemblyName UIAutomationTypes; $all = [System.Windows.Automation.Condition]::TrueCondition; $near = [System.Windows.Automation.TreeScope]::Children; $window = Get-Process -Name {app} -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1; [System.Windows.Automation.AutomationElement]::FromHandle($window.MainWindowHandle).FindAll($near, $all) | ForEach-Object { $_; $_.FindAll($near, $all) | ForEach-Object { $_; $_.FindAll($near, $all) } } | Select-Object -First 300 | ForEach-Object { $_.Current }
shows: LocalizedControlType, Name, ClassName, AutomationId
each: {LocalizedControlType:or}: {Name:or}; class {ClassName:or}; id {AutomationId:or}
count: control | controls
none: Windows reported no controls for this program's window. A program that draws its window itself often tells Windows nothing.
---

UI Automation from PowerShell: AutomationElement.FromHandle, FindAll with TreeScope.Children and Condition.TrueCondition, and the Current properties (Microsoft Learn, "Obtaining UI Automation Elements" and AutomationElement.FindAll, read on 2026-11-21; Learn warns against searching every descendant, so three levels are walked and at most 300 controls are named). It reads the program's main window as it is open now; a window that is minimized or held back by Windows reports nothing. Only names and kinds are read, never what is typed in a field. Controls without a name are the ones NVDA cannot name either; a window that reports almost nothing is one to read from its picture. Nothing is pressed or changed.
