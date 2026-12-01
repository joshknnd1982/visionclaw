<!-- Written on 2026-11-21 from Microsoft Learn, read that day, for .NET Framework 4.8: "Obtaining UI Automation
Elements" (learn.microsoft.com/dotnet/framework/ui-automation/obtaining-ui-automation-elements) and the pages of
System.Windows.Automation under learn.microsoft.com/dotnet/api/: AutomationElement.RootElement,
AutomationElement.FromHandle, AutomationElement.FindAll, AutomationElement.Current,
AutomationElement.AutomationElementInformation, TreeScope and Condition.TrueCondition (each with
?view=netframework-4.8). In VisionClaw's own words; only names of classes and members are Microsoft's. No command
line is shown: these are parts of .NET, used from a script. When it is brought up to date, read the pages again;
write nothing from memory. Each section is short on purpose: one section is one answer. Nothing may stand between
this comment and the first heading but the title. -->
# UI Automation from PowerShell: what Windows itself reports about a window

## What UI Automation from PowerShell is, and what it is good for
Windows keeps, for every window, a tree of the things in it, for screen readers. A PowerShell script can read that
tree through .NET's System.Windows.Automation classes, which are in the assembly UIAutomationClient. It gives what
a program tells Windows about its controls, from outside NVDA, to find out why a program is hard to use.

## What an automation element is, and which facts about a control it holds
Every window and control in the tree is an AutomationElement. Its Current values are the facts as they are now:
Name, the kind of control in words as LocalizedControlType, ClassName as the program's maker named it,
AutomationId, whether it is enabled, whether it has the keyboard focus, and its help text.

## What the root element is, and why a search from it looks only at its children
The root element stands for the desktop; every window descends from it. Microsoft says to ask the root only for
its children, the top-level windows, and never for all its descendants: that could go through thousands of things
and fail. To look inside a program, the search starts at that program's own window.

## How a script gets the element of one window: FromHandle
AutomationElement.FromHandle gives the element of a window from its window handle, the number Windows knows the
window by. A running program's main window handle is among what Get-Process reports. From that element the search
goes down into the program's own controls and stays out of every other window.

## How FindAll, TreeScope and the true condition list the controls of a window
FindAll gives every element that fits a condition, in the order they stand in the tree. The scope says how far
down it looks: Children is the level right below, Descendants is everything below. The condition called
TrueCondition fits every element, so FindAll with it lists all of them.

## What UI Automation cannot tell about a control that a program draws itself
The tree holds only what the program reports. A control the program draws itself may be missing from it, or be
there with no name and a kind that says nothing. Then the picture of the window and VisionClaw's model that sees
are the way: ask VisionClaw to check this window, or to name the control.

## Whether reading the tree gives away what is typed into a password field
An element says of itself whether it holds protected content, as a password field does. Its name is its label,
not what was typed into it. A list of names, kinds of control and class names therefore holds no password.
VisionClaw asks for these facts only, never for what a field holds.
