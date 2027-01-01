# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the checker of PowerShell scripts (docs/skillschain.md, Part 02, sections 2 and 3). A script is
# handed to PowerShell's own parser, which says what is in it without running any of it; plain code then sorts
# what was found into classes (claw/psrules.py) and says what the script looks at, what it changes, what it
# opens, and what it must not do. The user's question is made from this, never from a model's words. A script
# that plain code cannot explain does not run.
#
# This check prevents accidents. It is not a sandbox: a script that passes it runs with the user's own rights,
# and the user's yes is what decides. Never describe it as more.
#
# parse(text, run) starts a short helper (CHECK_PROGRAM, a fixed text owned by VisionClaw) through the runner it
# is given; the script goes to it as plain data and is never spliced into the helper's text. Looking up a
# command by its name may load the module it is in, as typing the name in PowerShell does; modules in the
# user's own folders are left out, so a command from there is unknown. Nothing of the script itself runs.
# The helper is strict with itself: where it meets something it does not expect, it fails, and then nothing
# runs. There is no weaker check to fall back to.
#
# The parser's classes and members (Parser.ParseInput, the syntax tree's node types, StaticParameterBinder) are
# PowerShell's own, in System.Management.Automation.Language; Phase 0 of the plan showed on the owner's
# computer that ParseInput and FindAll work in Windows PowerShell 5.1 and run nothing. Every member the helper
# uses is exercised by tests/test_pscheck.py against the real parser: a wrong name fails there.
# No NVDA dependencies, and no process is started here: the runner is handed in.

import glob
import json
import os
import re
import shutil
import struct

from . import host
from . import psrules as R
from .psrules import (
	ADMIN, CLIPBOARD, DYNAMIC, FILES_CHANGE, FILES_DELETE, FILES_NEW, INSTALL, NETWORK, NVDA,
	PERSISTENCE, PROCESS_START, PROCESS_STOP, READ, REGISTRY_READ, REGISTRY_WRITE, SECRETS, SECURITY, SERVICE, SETTINGS,
	UNKNOWN, VISIONCLAW_OWN, WINDOW_UI)

# How long the helper may take, in seconds. Looking up commands loads modules the first time.
CHECK_SECONDS = 40

_CHECK_BODY = r"""
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
$env:PSModulePath = (Join-Path $PSHOME 'Modules') + ';' + (Join-Path $env:ProgramFiles 'WindowsPowerShell\Modules')
function Facts($text) {
$tokens = $null
$problems = $null
$ast = [System.Management.Automation.Language.Parser]::ParseInput($text, [ref]$tokens, [ref]$problems)

function Val($a, $depth) {
	if ($null -eq $a) { return $null }
	$t = [string]$a.Extent.Text
	if ($depth -gt 12) { return @{ k = 'expr'; t = 'deep'; text = $t } }
	$d = $depth + 1
	if ($a -is [System.Management.Automation.Language.ExpandableStringExpressionAst]) {
		$nested = New-Object System.Collections.ArrayList
		foreach ($n in $a.NestedExpressions) { [void]$nested.Add(@{ text = [string]$n.Extent.Text; val = (Val $n $d) }) }
		return @{ k = 'expand'; v = [string]$a.Value; q = [string]$a.StringConstantType; nested = $nested.ToArray(); text = $t }
	}
	if ($a -is [System.Management.Automation.Language.StringConstantExpressionAst]) {
		return @{ k = 'const'; v = [string]$a.Value; q = [string]$a.StringConstantType }
	}
	if ($a -is [System.Management.Automation.Language.ConstantExpressionAst]) { return @{ k = 'num'; v = [string]$a.Value; text = $t } }
	if ($a -is [System.Management.Automation.Language.VariableExpressionAst]) {
		return @{ k = 'var'; v = [string]$a.VariablePath.UserPath; splat = [bool]$a.Splatted }
	}
	if ($a -is [System.Management.Automation.Language.ArrayLiteralAst]) {
		$items = New-Object System.Collections.ArrayList
		foreach ($e in $a.Elements) { [void]$items.Add((Val $e $d)) }
		return @{ k = 'array'; items = $items.ToArray() }
	}
	if ($a -is [System.Management.Automation.Language.ParenExpressionAst]) {
		$p = $a.Pipeline
		if ($p -is [System.Management.Automation.Language.PipelineAst] -and $p.PipelineElements.Count -eq 1) {
			$one = $p.PipelineElements[0]
			if ($one -is [System.Management.Automation.Language.CommandExpressionAst] -and $one.Redirections.Count -eq 0) { return (Val $one.Expression $d) }
		}
		return @{ k = 'expr'; t = 'paren'; text = $t }
	}
	if ($a -is [System.Management.Automation.Language.ScriptBlockExpressionAst]) { return @{ k = 'block'; text = $t } }
	if ($a -is [System.Management.Automation.Language.HashtableAst]) { return @{ k = 'hash'; text = $t } }
	if ($a -is [System.Management.Automation.Language.InvokeMemberExpressionAst]) { return @{ k = 'call'; text = $t } }
	if ($a -is [System.Management.Automation.Language.MemberExpressionAst]) {
		return @{ k = 'member'; on = (Val $a.Expression $d); name = (Val $a.Member $d); static = [bool]$a.Static; text = $t }
	}
	if ($a -is [System.Management.Automation.Language.TypeExpressionAst]) { return @{ k = 'type'; v = [string]$a.TypeName.FullName } }
	if ($a -is [System.Management.Automation.Language.ConvertExpressionAst]) {
		return @{ k = 'cast'; type = [string]$a.Type.TypeName.FullName; of = (Val $a.Child $d); text = $t }
	}
	if ($a -is [System.Management.Automation.Language.IndexExpressionAst]) { return @{ k = 'index'; on = (Val $a.Target $d); text = $t } }
	return @{ k = 'expr'; t = [string]$a.GetType().Name; text = $t }
}

function Find($kind) {
	$wanted = $kind
	return ,@($ast.FindAll({ param($n) $n -is $wanted }.GetNewClosure(), $true))
}

$own = @{}
$functions = New-Object System.Collections.ArrayList
foreach ($f in (Find ([System.Management.Automation.Language.FunctionDefinitionAst]))) {
	$own[[string]$f.Name] = $true
	$there = $false
	try { $there = [bool](Get-Command -Name ([string]$f.Name) -ErrorAction SilentlyContinue) } catch { $there = $false }
	[void]$functions.Add(@{ name = [string]$f.Name; shadows = $there; workflow = [bool]$f.IsWorkflow })
}

$seen = @{}
function Resolve($name) {
	if ($seen.ContainsKey($name)) { return $seen[$name] }
	$r = @{ kind = 'none' }
	if ($own.ContainsKey($name)) { $r = @{ kind = 'own' } }
	elseif ([System.Management.Automation.WildcardPattern]::ContainsWildcardCharacters($name)) { $r = @{ kind = 'wild' } }
	else {
		$info = $null
		try { $info = Get-Command -Name $name -ErrorAction SilentlyContinue | Select-Object -First 1 } catch { $info = $null }
		$via = ''
		$hops = 0
		while ($info -is [System.Management.Automation.AliasInfo] -and $hops -lt 5) {
			if ($via -eq '') { $via = [string]$info.Name }
			$info = $info.ResolvedCommand
			$hops++
		}
		if ($null -ne $info) {
			$r = @{ kind = [string]$info.CommandType; name = [string]$info.Name; alias = $via; module = [string]$info.ModuleName
				source = ''; whatIf = $false; verb = ''; noun = ''; base = '' }
			if ($info -is [System.Management.Automation.ApplicationInfo]) { $r.source = [string]$info.Path }
			elseif ($info -is [System.Management.Automation.ExternalScriptInfo]) { $r.source = [string]$info.Path }
			elseif ($info -is [System.Management.Automation.CmdletInfo]) {
				$r.verb = [string]$info.Verb; $r.noun = [string]$info.Noun; $r.source = [string]$info.DLL
				if ($null -ne $info.Module) { $r.base = [string]$info.Module.ModuleBase }
				try { $r.whatIf = [bool]$info.Parameters.ContainsKey('WhatIf') } catch { $r.whatIf = $false }
			}
			elseif ($info -is [System.Management.Automation.FunctionInfo]) {
				$r.verb = [string]$info.Verb; $r.noun = [string]$info.Noun
				if ($null -ne $info.Module) { $r.base = [string]$info.Module.ModuleBase }
				try { $r.whatIf = [bool]$info.Parameters.ContainsKey('WhatIf') } catch { $r.whatIf = $false }
			}
		} elseif ($via -ne '') { $r = @{ kind = 'none'; alias = $via } }
	}
	$seen[$name] = $r
	return $r
}

function Redirs($node) {
	$found = New-Object System.Collections.ArrayList
	foreach ($r in $node.Redirections) {
		if ($r -is [System.Management.Automation.Language.FileRedirectionAst]) {
			[void]$found.Add(@{ stream = [string]$r.FromStream; append = [bool]$r.Append; target = (Val $r.Location 0); line = [int]$r.Extent.StartLineNumber })
		}
	}
	return ,$found.ToArray()
}

$providerValues = @{ 'Get-Content' = @('Encoding'); 'Set-Content' = @('Encoding'); 'Add-Content' = @('Encoding') }
$commands = New-Object System.Collections.ArrayList
foreach ($c in (Find ([System.Management.Automation.Language.CommandAst]))) {
	$name = $c.GetCommandName()
	$els = New-Object System.Collections.ArrayList
	for ($i = 1; $i -lt $c.CommandElements.Count; $i++) {
		$e = $c.CommandElements[$i]
		if ($e -is [System.Management.Automation.Language.CommandParameterAst]) {
			[void]$els.Add(@{ p = [string]$e.ParameterName; arg = (Val $e.Argument 0); text = [string]$e.Extent.Text })
		} else { [void]$els.Add(@{ a = (Val $e 0); text = [string]$e.Extent.Text }) }
	}
	$bound = @{}
	$bindErrors = New-Object System.Collections.ArrayList
	$res = $null
	$provider = @{}
	if ($null -ne $name) {
		$res = Resolve ([string]$name)
		if ($res.kind -eq 'Cmdlet' -or $res.kind -eq 'Function' -or $res.kind -eq 'Filter') {
			# A parameter the file system adds that takes a value (-Encoding of Get-Content, Set-Content and
			# Add-Content) is known to the binder only beside a place written from the folder the script works in.
			# Where it is written with a plain word after it, the two are taken out, what is left is read and bound
			# again, and the pair is reported apart; plain code then allows only the names the parameter has.
			$bindAst = $c
			if ($res.kind -eq 'Cmdlet' -and $providerValues.ContainsKey([string]$res.name)) {
				$wanted = $providerValues[[string]$res.name]
				$cuts = New-Object System.Collections.ArrayList
				$twice = $false
				for ($i = 1; $i -lt $c.CommandElements.Count; $i++) {
					$e = $c.CommandElements[$i]
					if ($e -is [System.Management.Automation.Language.CommandParameterAst] -and ($wanted -contains [string]$e.ParameterName)) {
						$key = ([string]$e.ParameterName).ToLowerInvariant()
						if ($provider.ContainsKey($key)) { $twice = $true; break }
						if ($null -ne $e.Argument) {
							if ($e.Argument -is [System.Management.Automation.Language.StringConstantExpressionAst]) {
								$provider[$key] = [string]$e.Argument.Value
								[void]$cuts.Add([int[]]@([int]$e.Extent.StartOffset, [int]$e.Extent.EndOffset))
							}
						} elseif (($i + 1) -lt $c.CommandElements.Count -and $c.CommandElements[$i + 1] -is [System.Management.Automation.Language.StringConstantExpressionAst]) {
							$next = $c.CommandElements[$i + 1]
							$provider[$key] = [string]$next.Value
							[void]$cuts.Add([int[]]@([int]$e.Extent.StartOffset, [int]$next.Extent.EndOffset))
							$i++
						}
					}
				}
				if ($twice) { $provider = @{}; $cuts.Clear() }
				if ($cuts.Count -gt 0) {
					$base = [int]$c.Extent.StartOffset
					$cut = [string]$c.Extent.Text
					for ($k = $cuts.Count - 1; $k -ge 0; $k--) {
						$pair = $cuts[$k]
						$cut = $cut.Remove($pair[0] - $base, $pair[1] - $pair[0])
					}
					$tokens2 = $null
					$problems2 = $null
					$ast2 = [System.Management.Automation.Language.Parser]::ParseInput($cut, [ref]$tokens2, [ref]$problems2)
					$again = @($ast2.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true))
					if (@($problems2).Count -eq 0 -and $again.Count -ge 1) { $bindAst = $again[0] } else { $provider = @{} }
				}
			}
			try {
				$b = [System.Management.Automation.Language.StaticParameterBinder]::BindCommand($bindAst, $true)
				if ($null -ne $b) {
					foreach ($kv in $b.BoundParameters.GetEnumerator()) {
						$v = $kv.Value.Value
						if ($v -is [System.Management.Automation.Language.CommandParameterAst]) {
							$bound[[string]$kv.Key] = @{ k = 'switch'; v = [string]$kv.Value.ConstantValue }
						} else { $bound[[string]$kv.Key] = (Val $v 0) }
					}
					foreach ($kv in $b.BindingExceptions.GetEnumerator()) {
						[void]$bindErrors.Add(([string]$kv.Key) + ': ' + [string]$kv.Value.BindingException.Message)
					}
				}
			} catch { [void]$bindErrors.Add('binder: ' + [string]$_.Exception.Message) }
		}
	}
	$pipe = -1; $pos = 0; $len = 1; $head = ''
	$p = $c.Parent
	if ($p -is [System.Management.Automation.Language.PipelineAst]) {
		$pipe = [int]$p.Extent.StartOffset; $pos = [int]$p.PipelineElements.IndexOf($c); $len = [int]$p.PipelineElements.Count
		if ($p.PipelineElements[0] -is [System.Management.Automation.Language.CommandExpressionAst]) { $head = 'expression' }
	}
	[void]$commands.Add(@{ name = $name; nameVal = (Val $c.CommandElements[0] 0); op = [string]$c.InvocationOperator
		line = [int]$c.Extent.StartLineNumber; text = [string]$c.Extent.Text; elements = $els.ToArray(); res = $res
		bound = $bound; bindErrors = $bindErrors.ToArray(); redirs = (Redirs $c); pipe = $pipe; pos = $pos; len = $len; head = $head
		provider = $provider })
}

$redirs = New-Object System.Collections.ArrayList
foreach ($x in (Find ([System.Management.Automation.Language.CommandExpressionAst]))) {
	foreach ($r in (Redirs $x)) { [void]$redirs.Add($r) }
}

$calls = New-Object System.Collections.ArrayList
foreach ($m in (Find ([System.Management.Automation.Language.InvokeMemberExpressionAst]))) {
	$type = ''
	if ($m.Expression -is [System.Management.Automation.Language.TypeExpressionAst]) { $type = [string]$m.Expression.TypeName.FullName }
	$given = New-Object System.Collections.ArrayList
	if ($null -ne $m.Arguments) { foreach ($g in $m.Arguments) { [void]$given.Add((Val $g 0)) } }
	[void]$calls.Add(@{ static = [bool]$m.Static; type = $type; on = (Val $m.Expression 0); member = (Val $m.Member 0)
		given = $given.ToArray(); line = [int]$m.Extent.StartLineNumber; text = [string]$m.Extent.Text })
}

$props = New-Object System.Collections.ArrayList
foreach ($m in (Find ([System.Management.Automation.Language.MemberExpressionAst]))) {
	if ($m -is [System.Management.Automation.Language.InvokeMemberExpressionAst]) { continue }
	if ($m.Expression -is [System.Management.Automation.Language.TypeExpressionAst]) {
		[void]$props.Add(@{ type = [string]$m.Expression.TypeName.FullName; member = (Val $m.Member 0); line = [int]$m.Extent.StartLineNumber })
	}
}

$types = New-Object System.Collections.ArrayList
foreach ($x in (Find ([System.Management.Automation.Language.TypeExpressionAst]))) { [void]$types.Add([string]$x.TypeName.FullName) }
foreach ($x in (Find ([System.Management.Automation.Language.TypeConstraintAst]))) { [void]$types.Add([string]$x.TypeName.FullName) }

$assignments = New-Object System.Collections.ArrayList
foreach ($s in (Find ([System.Management.Automation.Language.AssignmentStatementAst]))) {
	$right = $s.Right
	$value = @{ k = 'expr'; t = [string]$right.GetType().Name; text = [string]$right.Extent.Text }
	if ($right -is [System.Management.Automation.Language.CommandExpressionAst]) { $value = (Val $right.Expression 0) }
	elseif ($right -is [System.Management.Automation.Language.PipelineAst] -and $right.PipelineElements.Count -eq 1 -and
		$right.PipelineElements[0] -is [System.Management.Automation.Language.CommandExpressionAst]) { $value = (Val $right.PipelineElements[0].Expression 0) }
	$top = ($s.Parent -is [System.Management.Automation.Language.NamedBlockAst]) -and [object]::ReferenceEquals($s.Parent.Parent, $ast)
	[void]$assignments.Add(@{ left = (Val $s.Left 0); op = [string]$s.Operator; right = $value; top = [bool]$top; line = [int]$s.Extent.StartLineNumber })
}

$variables = @{}
$splats = 0
foreach ($x in (Find ([System.Management.Automation.Language.VariableExpressionAst]))) {
	$variables[[string]$x.VariablePath.UserPath] = $true
	if ($x.Splatted) { $splats++ }
}
$written = @{}
foreach ($x in (Find ([System.Management.Automation.Language.ForEachStatementAst]))) { $written[[string]$x.Variable.VariablePath.UserPath] = $true }
foreach ($x in (Find ([System.Management.Automation.Language.ParameterAst]))) { $written[[string]$x.Name.VariablePath.UserPath] = $true }
foreach ($x in (Find ([System.Management.Automation.Language.UnaryExpressionAst]))) {
	if ($x.Child -is [System.Management.Automation.Language.VariableExpressionAst]) { $written[[string]$x.Child.VariablePath.UserPath] = $true }
}

$loops = New-Object System.Collections.ArrayList
foreach ($x in (Find ([System.Management.Automation.Language.LoopStatementAst]))) {
	$condition = ''
	if ($x -isnot [System.Management.Automation.Language.ForEachStatementAst] -and $null -ne $x.Condition) { $condition = [string]$x.Condition.Extent.Text }
	[void]$loops.Add(@{ kind = [string]$x.GetType().Name; condition = $condition; line = [int]$x.Extent.StartLineNumber })
}

$usings = New-Object System.Collections.ArrayList
foreach ($u in $ast.UsingStatements) { [void]$usings.Add([string]$u.UsingStatementKind) }
$requires = @{ elevation = $false; other = $false }
if ($null -ne $ast.ScriptRequirements) {
	$q = $ast.ScriptRequirements
	$requires.elevation = [bool]$q.IsElevationRequired
	$requires.other = [bool](($q.RequiredModules.Count -gt 0) -or ($q.RequiredAssemblies.Count -gt 0))
}
$here = 0
foreach ($x in (Find ([System.Management.Automation.Language.StringConstantExpressionAst]))) { if (([string]$x.StringConstantType) -like '*HereString') { $here++ } }
foreach ($x in (Find ([System.Management.Automation.Language.ExpandableStringExpressionAst]))) { if (([string]$x.StringConstantType) -like '*HereString') { $here++ } }

$errors = New-Object System.Collections.ArrayList
foreach ($e in $problems) { [void]$errors.Add(@{ message = [string]$e.Message; line = [int]$e.Extent.StartLineNumber; column = [int]$e.Extent.StartColumnNumber }) }

$facts = @{
	errors = $errors.ToArray(); commands = $commands.ToArray(); redirs = $redirs.ToArray(); calls = $calls.ToArray()
	props = $props.ToArray(); types = $types.ToArray(); assignments = $assignments.ToArray()
	variables = @($variables.Keys); written = @($written.Keys); loops = $loops.ToArray(); functions = $functions.ToArray()
	usings = $usings.ToArray(); requires = $requires
	counts = @{
		exits = (Find ([System.Management.Automation.Language.ExitStatementAst])).Count
		classes = (Find ([System.Management.Automation.Language.TypeDefinitionAst])).Count
		keywords = (Find ([System.Management.Automation.Language.DynamicKeywordStatementAst])).Count
		blocks = (Find ([System.Management.Automation.Language.ScriptBlockExpressionAst])).Count
		subs = (Find ([System.Management.Automation.Language.SubExpressionAst])).Count
		hereStrings = $here; splats = $splats; param = [bool]($null -ne $ast.ParamBlock)
		lines = [int]$ast.Extent.EndLineNumber; chars = [int]$text.Length
	}
	version = [string]$PSVersionTable.PSVersion
}
return $facts
}
"""

# One script: the payload is the script, as it is.
CHECK_PROGRAM = _CHECK_BODY + r"""
try {
	[Console]::Out.Write((ConvertTo-Json -InputObject (Facts ([string]$VCPayload)) -Depth 60 -Compress))
} catch {
	[Console]::Out.Write((ConvertTo-Json -Compress -InputObject @{ failed = [string]$_.Exception.Message; at = [string]$_.InvocationInfo.PositionMessage }))
}
"""

# Several scripts in one go, for the tests and for whoever has many to look at: the payload is a JSON list of
# texts, and the answer a JSON list with the facts of each, or with why one could not be read.
CHECK_MANY = _CHECK_BODY + r"""
$all = New-Object System.Collections.ArrayList
foreach ($one in (ConvertFrom-Json $VCPayload)) {
	try { [void]$all.Add((Facts ([string]$one))) }
	catch { [void]$all.Add(@{ failed = [string]$_.Exception.Message; at = [string]$_.InvocationInfo.PositionMessage }) }
}
[Console]::Out.Write('[')
$first = $true
foreach ($one in $all) {
	if (-not $first) { [Console]::Out.Write(',') }
	$first = $false
	[Console]::Out.Write((ConvertTo-Json -InputObject $one -Depth 60 -Compress))
}
[Console]::Out.Write(']')
"""


class CheckFailed(Exception):
	"""The script could not be checked: the helper did not start, did not finish or did not answer. Then nothing
	runs. The message is a sentence for the user."""


def parseMany(texts, run, cancel=None, timeout=CHECK_SECONDS * 4):
	"""The facts of several scripts from one start of the helper: a list with a dictionary for each, which has
	"failed" where that script could not be read. Nothing of any script runs. Raises CheckFailed where the helper
	gave no answer at all."""
	texts = [str(text) for text in texts]
	if not texts:
		return []
	# A list of one text more than was asked: a list of one would arrive as a bare text.
	done = run(CHECK_MANY, json.dumps(texts + [""]), cancel=cancel, timeout=timeout)
	out = getattr(done, "out", "") or ""
	start = out.find("[")
	if getattr(done, "ended", "") or start < 0:
		raise CheckFailed("PowerShell's own parser gave no answer about the scripts, so nothing was checked.")
	try:
		found = json.loads(out[start:])
	except ValueError:
		raise CheckFailed("The answer of PowerShell's own parser could not be read.")
	if not isinstance(found, list) or len(found) != len(texts) + 1:
		raise CheckFailed("PowerShell's own parser answered for another number of scripts than it was given.")
	return found[:-1]


def parse(text, run, cancel=None, timeout=CHECK_SECONDS):
	"""The facts of a script, from PowerShell's own parser, as a dictionary. Nothing of the script runs.
	run: the runner for VisionClaw's own fixed programs, psrun.program(text, payload, cancel=, timeout=).
	Raises CheckFailed where the facts could not be had."""
	done = run(CHECK_PROGRAM, text, cancel=cancel, timeout=timeout)
	ended = getattr(done, "ended", "")
	if ended == "stopped":
		raise CheckFailed("The check was stopped, so nothing was run.")
	if ended:
		raise CheckFailed(
			f"PowerShell's own parser could not be asked about the script ({ended}"
			f"{': ' + done.problem if getattr(done, 'problem', '') else ''}), so it was not checked and nothing was run.")
	out = getattr(done, "out", "") or ""
	start = out.find("{")
	if start < 0:
		said = " ".join((getattr(done, "err", "") or "").split())
		raise CheckFailed(
			"PowerShell's own parser gave no answer about the script, so it was not checked and nothing was run."
			+ (f" PowerShell said: {said}" if said else ""))
	try:
		facts = json.loads(out[start:])
	except ValueError:
		raise CheckFailed("The answer of PowerShell's own parser could not be read, so nothing was run.")
	if not isinstance(facts, dict) or facts.get("failed") is not None or "commands" not in facts:
		why = facts.get("failed") if isinstance(facts, dict) else ""
		raise CheckFailed(
			"The check met something in the script that it does not know how to read, so nothing was run."
			+ (f" ({why})" if why else ""))
	return facts


# --- Where things are on this computer ---

WORK, OWN, DATA, ADDON, NVDA_PLACE, SYSTEM, SECRET, LASTING, PROFILE, ELSEWHERE = (
	"work", "own", "data", "addon", "nvda", "system", "secret", "lasting", "profile", "elsewhere")
# Where a script may make and change files.
WRITABLE = frozenset((WORK, OWN))
# Parts of a path where passwords and keys are, and where something runs by itself later. On Linux also the places there.
SECRET_PARTS, LASTING_PARTS = R.SECRET_PARTS, R.LASTING_PARTS
if host.LINUX:
	from ..onlinux import files
	SECRET_PARTS, LASTING_PARTS = SECRET_PARTS + files.SECRET_PARTS, LASTING_PARTS + files.LASTING_PARTS


def _norm(path):
	return os.path.normcase(os.path.normpath(path))


def _real(path):
	"""A path as it really is: links, junctions and short names followed, so that a link inside the user's own
	folders that leads elsewhere is judged by where it leads."""
	try:
		return _norm(os.path.realpath(path))
	except (OSError, ValueError):
		return _norm(os.path.abspath(path))


def _inside(path, root):
	root = _norm(root)
	return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


class Where:
	"""What plain code knows about the computer a script would run on: the folder it works in, the user's own
	folders, VisionClaw's and NVDA's folders, and the environment the script gets.
	own: the user's own folders (Documents, Desktop and the like). work: VisionClaw's folder for a script's
	temporary files. data: VisionClaw's data folder. addon: its add-on folder. nvda: NVDA's folders.
	env: the environment the child gets, as a dictionary; names are compared without regard to case."""

	def __init__(self, cwd, home, own=(), work="", data="", addon="", nvda=(), env=None, system=None):
		self.cwd, self.home = os.path.abspath(cwd), os.path.abspath(home)
		self.own = [os.path.abspath(folder) for folder in own if folder]
		self.work = os.path.abspath(work) if work else ""
		self.data = os.path.abspath(data) if data else ""
		self.addon = os.path.abspath(addon) if addon else ""
		self.nvda = [os.path.abspath(folder) for folder in nvda if folder]
		self.env = {str(name).upper(): str(value) for name, value in (os.environ if env is None else env).items()}
		if system is None:
			system = [self.env.get(name) for name in (
				"SYSTEMROOT", "WINDIR", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "PROGRAMDATA",
				"COMMONPROGRAMFILES")]
		self.system = [os.path.abspath(folder) for folder in system if folder]

	def zone(self, path):
		"""Whose a file's place is, as one of the names above."""
		full = _real(path)
		spaced = (full.lower().replace("/", "\\") if host.LINUX else full) + "\\"
		name = os.path.basename(full).lower()
		if (any(part in spaced for part in SECRET_PARTS) or name in R.SECRET_NAMES
				or name.endswith(R.SECRET_ENDINGS) or name.startswith(("id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"))):
			return SECRET
		if any(part in spaced for part in LASTING_PARTS):
			return LASTING
		if self.work and _inside(full, _real(self.work)):
			return WORK
		if self.data and _inside(full, _real(self.data)):
			return DATA
		if self.addon and _inside(full, _real(self.addon)):
			return ADDON
		if any(_inside(full, _real(folder)) for folder in self.nvda):
			return NVDA_PLACE
		if any(_inside(full, _real(folder)) and full != _real(folder) for folder in self.own):
			return OWN
		if any(_inside(full, _real(folder)) for folder in self.system):
			return SYSTEM
		if _inside(full, _real(self.home)):
			return PROFILE
		return ELSEWHERE

	def mine(self, path):
		"""Whether a folder is one of the user's own or below one, or VisionClaw's work folder: where a script may
		read every file without each being named."""
		full = _real(path)
		return self.zone(path) in WRITABLE or any(full == _real(folder) for folder in self.own)


# --- What was found, sorted ---

class Report:
	"""What a script does, as plain code found it.
	classes: every class it has. refusals: (class, what was found, why it is not run) for each thing that keeps
	it from running. looks: what it only looks at, each a phrase said after "It". changes: what it changes, each
	a dictionary with "kind", "say" and "putBack", and what the kind needs. opens: what it starts or opens.
	notes: what else the user should know. parseErrors: where PowerShell's parser found the text wrong.
	backups: files that are there now and would be changed. registry: (hive, key, name) of each value it sets.
	seconds: how long its own waits are, as far as they can be told. endless: it has a loop or a command that
	does not end by itself. previews: "what it would do" can be asked of PowerShell for it. keepStarted: it
	starts a program that is to stay open."""

	def __init__(self):
		self.classes = set()
		self.refusals, self.looks, self.changes, self.opens, self.notes = [], [], [], [], []
		self.parseErrors, self.backups, self.registry = [], [], []
		self.seconds, self.endless, self.previews, self.keepStarted = 0.0, False, False, False
		self.lines, self.chars = 0, 0

	@property
	def runs(self):
		"""Whether it may be run after a yes: it parses and nothing in it is refused."""
		return not self.parseErrors and not self.refusals

	@property
	def readOnly(self):
		"""Proven to only look: it may run, changes and opens nothing, and ends by itself."""
		return bool(
			self.runs and not self.changes and not self.opens and not self.endless
			and self.classes <= {READ, REGISTRY_READ, NVDA, VISIONCLAW_OWN})

	@property
	def risk(self):
		"""The most serious class it has."""
		found = [name for name in R.CLASSES if name in self.classes]
		return found[-1] if found else READ

	@property
	def reversible(self):
		"""Whether VisionClaw can put back everything it changes."""
		return all(change.get("putBack") for change in self.changes)

	def facts(self):
		"""Plain facts for the log, the history and a tool's Result."""
		return {
			"classes": sorted(self.classes), "risk": self.risk, "runs": self.runs, "readOnly": self.readOnly,
			"refusals": [[cls, what] for cls, what, _why in self.refusals], "looks": list(self.looks),
			"changes": [dict(change) for change in self.changes], "opens": list(self.opens), "notes": list(self.notes),
			"reversible": self.reversible, "endless": self.endless, "seconds": self.seconds,
		}


_SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]+):(.*)$", re.DOTALL)
_WILD = re.compile(r"[*?\[\]]")
_ENDLESS = re.compile(r"^\s*\(?\s*(?:\$true|1)\s*\)?\s*$", re.IGNORECASE)
_INSTALLER = re.compile(R.INSTALLER_NAME, re.IGNORECASE)


def subsystem(path):
	"""Whether a program has windows (2) or is a console program (3), read from the program file's own header
	(the optional header's Subsystem field, at offset 68; winnt.h). None where it cannot be read."""
	try:
		with open(path, "rb") as f:
			head = f.read(64)
			if len(head) < 64 or head[:2] != b"MZ":
				return None
			f.seek(struct.unpack_from("<i", head, 60)[0])
			nt = f.read(24 + 70)
		if len(nt) < 24 + 70 or nt[:4] != b"PE\0\0":
			return None
		return struct.unpack_from("<H", nt, 24 + 68)[0]
	except (OSError, struct.error):
		return None


_SCOPES = ("global:", "script:", "local:", "private:", "using:")
# Parameters every command has that fill a variable, and their short names.
_FILLS = ("outvariable", "errorvariable", "warningvariable", "informationvariable", "pipelinevariable", "variable")
_FILLS_SHORT = ("ov", "ev", "wv", "iv", "pv")


def _bareName(name):
	"""(a variable's name in small letters without its scope, whether it was written with a scope)."""
	low = str(name or "").lower()
	for scope in _SCOPES:
		if low.startswith(scope):
			return low[len(scope):], True
	return low, False


def typeName(name):
	"""A type's name as the tables have it: small letters, without "System." and without what is in brackets."""
	name = re.sub(r"\[.*$", "", str(name or "").strip()).lower()
	return name[7:] if name.startswith("system.") else name


def _words(noun):
	"""A command's noun as words: NetIPAddress is "net IP address"."""
	parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", noun or "")
	return " ".join(part if part.isupper() and len(part) > 1 else part.lower() for part in parts)


class _Sorter:
	def __init__(self, facts, where):
		self.f, self.w, self.r = facts, where, Report()
		self.moved = False
		self.unfoldable = set()
		self.constants = {}
		self.plain = set()  # variables that hold only a table or an object the script made itself
		self.blockers = []  # why "what it would do" cannot be asked of PowerShell
		self.allUnfoldable = False  # a command fills a variable whose name plain code cannot tell
		self._seenLooks = set()

	# What is said.

	def look(self, phrase, cls=READ):
		self.r.classes.add(cls)
		if phrase and phrase not in self._seenLooks:
			self._seenLooks.add(phrase)
			self.r.looks.append(phrase)

	def refuse(self, cls, what, why=None):
		self.r.classes.add(cls)
		entry = (cls, what, why or R.WHY.get(cls, R.WHY[UNKNOWN]))
		if entry not in self.r.refusals:
			self.r.refusals.append(entry)

	def unknown(self, what):
		self.refuse(UNKNOWN, what)

	def change(self, cls, kind, say, putBack, **more):
		self.r.classes.add(cls)
		entry = dict({"kind": kind, "say": say, "putBack": bool(putBack), "class": cls}, **more)
		if entry not in self.r.changes:
			self.r.changes.append(entry)
		return entry

	def note(self, text):
		if text not in self.r.notes:
			self.r.notes.append(text)

	# Values.

	def text(self, val, depth=0):
		"""The text a value is, where plain code can tell it without running anything; None where it cannot."""
		if not isinstance(val, dict) or depth > 8:
			return None
		kind = val.get("k")
		if kind == "const":
			return str(val.get("v", ""))
		if kind == "num":
			return str(val.get("v", ""))
		if kind == "expand":
			out, rest = "", str(val.get("v", ""))
			for nested in val.get("nested") or ():
				piece = str(nested.get("text", ""))
				at = rest.find(piece)
				value = self.text(nested.get("val"), depth + 1)
				if at < 0 or value is None:
					return None
				out += rest[:at] + value
				rest = rest[at + len(piece):]
			return out + rest
		if kind == "var":
			return self.variable(str(val.get("v", "")), depth)
		if kind == "cast" and typeName(val.get("type")) in ("string", "io.fileinfo", "io.directoryinfo"):
			return self.text(val.get("of"), depth + 1)
		if kind == "member":
			on, name = val.get("on") or {}, self.text(val.get("name"), depth + 1)
			if on.get("k") == "var" and str(on.get("v", "")).lower() == "pwd" and (name or "").lower() in ("path", "providerpath"):
				return None if self.moved else self.w.cwd
		return None

	def variable(self, name, depth=0):
		low = _bareName(name)[0]
		if low.startswith("env:"):
			key = low[4:].upper()
			return None if low in self.unfoldable else self.w.env.get(key)
		if low in self.unfoldable:
			return None
		if low == "home":
			return self.w.home
		if low == "profile":
			return os.path.join(self.w.home, "Documents", "WindowsPowerShell", "Microsoft.PowerShell_profile.ps1")
		if low == "pwd":
			return None if self.moved else self.w.cwd
		if low in self.constants and not self.allUnfoldable:
			return self.text(self.constants[low], depth + 1)
		return None

	def texts(self, val):
		"""A value that may be a list, as a list of texts; None where one of them cannot be told."""
		if val is None:
			return []
		items = val.get("items") if val.get("k") == "array" else [val]
		found = [self.text(item) for item in items or ()]
		return None if any(item is None for item in found) else found

	def place(self, text, literal=False):
		"""Where a path leads: (kind, value, wild). kind: "file" with a full path, "registry" with (hive, key),
		"null" for nothing at all, "provider" with its name, "unc", or None where plain code cannot place it."""
		text = str(text or "").strip()
		low = text.lower()
		for prefix in ("microsoft.powershell.core\\filesystem::", "filesystem::"):
			if low.startswith(prefix):
				text, low = text[len(prefix):], low[len(prefix):]
		for prefix in ("microsoft.powershell.core\\registry::", "registry::"):
			if low.startswith(prefix):
				hive, _slash, key = text[len(prefix):].partition("\\")
				return ("registry", (R.HIVES.get(hive.lower(), hive.upper()), key.strip("\\")), False)
		if low in ("nul", "$null", "nul:", "\\\\.\\nul"):
			return ("null", None, False)
		if not text:
			return (None, None, False)
		if text.startswith("\\\\"):
			return (None if text.startswith(("\\\\?\\", "\\\\.\\")) else "unc", text, False)
		scheme = _SCHEME.match(text)
		if scheme:
			drive, rest = scheme.group(1).lower(), scheme.group(2)
			if drive in R.HIVES:
				return ("registry", (R.HIVES[drive], rest.strip("\\/").replace("/", "\\")), False)
			if drive in ("env", "variable", "function", "alias", "cert", "wsman"):
				return ("provider", drive, False)
			return (None, None, False)
		wild = bool(_WILD.search(text)) and not literal
		text = text.replace("/", "\\")
		if text == "~" or text.startswith("~\\"):
			text = self.w.home + text[1:]
		if re.match(r"^[A-Za-z]:\\", text):
			return ("file", os.path.normpath(text), wild)
		if re.match(r"^[A-Za-z]:", text) or text.startswith("\\"):
			return (None, None, False)  # relative to a drive: where that is, is not known here
		if self.moved:
			return (None, None, False)
		return ("file", os.path.normpath(os.path.join(self.w.cwd, text)), wild)

	# Files.

	def readFile(self, path, phrase, content=False):
		zone = self.w.zone(path)
		if zone == SECRET:
			return self.refuse(SECRETS, f"reads {path}, where passwords or keys are kept")
		if zone == NVDA_PLACE:
			return self.look(phrase, NVDA)
		if zone in (ADDON, DATA):
			return self.look(phrase, VISIONCLAW_OWN)
		self.look(phrase)

	def mayWrite(self, path, exists):
		"""Whether a script may write there; refuses and returns False where not."""
		zone = self.w.zone(path)
		if zone in WRITABLE:
			return True
		what = f"{'changes' if exists else 'makes'} {path}"
		if zone == SECRET:
			self.refuse(SECRETS, what + ", where passwords or keys are kept")
		elif zone == LASTING:
			self.refuse(PERSISTENCE, what + ", a place from which things run by themselves later")
		elif zone == NVDA_PLACE:
			self.refuse(NVDA, what + ", which is in NVDA's own folders")
		elif zone in (ADDON, DATA):
			self.refuse(VISIONCLAW_OWN, what + ", which is in VisionClaw's own folders")
		else:
			self.refuse(FILES_CHANGE if exists else FILES_NEW, what + ", which is outside your own folders")
		return False

	def writeFile(self, path, how="write"):
		"""A file written, added to, or made. how: "write", "append", "empty" or "copy"."""
		if ":" in path[2:]:
			return self.unknown(f"writes to {path}, a hidden part of a file")
		if os.path.isdir(path):
			return self.unknown(f"writes to {path}, which is a folder")
		exists = os.path.isfile(path)
		if not self.mayWrite(path, exists):
			return
		if not exists:
			if how == "empty":
				return self.unknown(f"empties {path}, which is not there")
			if not os.path.isdir(os.path.dirname(path)):
				self.note(f"The folder for {path} is not there, so PowerShell will report an error for it.")
			self.change(FILES_NEW, "file-new", f"makes the file {path}", True, path=path)
			return
		words = {
			"append": f"adds to the end of the file {path}", "empty": f"empties the file {path}",
			"copy": f"replaces the file {path} with a copy of another"}.get(how, f"replaces what is in the file {path}")
		self.change(FILES_CHANGE, "file-change", words, True, path=path)
		if path not in self.r.backups:
			self.r.backups.append(path)

	def targets(self, val, literal, what):
		"""The files a path value names for writing: a list of full paths, or None after saying why not."""
		if isinstance(val, dict) and val.get("k") == "var" and str(val.get("v", "")).lower() == "null":
			return []  # written to $null: nowhere
		found = self.texts(val)
		if found is None:
			self.unknown(f"{what}, at a place that is worked out while it runs")
			return None
		paths = []
		for text in found:
			kind, value, wild = self.place(text, literal)
			if kind == "null":
				continue
			if kind == "registry":
				self.refuse(REGISTRY_WRITE, f"{what}, in the registry at {text}", (
					"A script changes single values of the registry with Set-ItemProperty, which can be put back, "
					"and nothing else there."))
				return None
			if kind == "provider" and value in ("function", "alias"):
				self.refuse(DYNAMIC, f"{what}, which gives a command another meaning")
				return None
			if kind == "unc":
				self.refuse(NETWORK, f"{what}, on another computer at {text}")
				return None
			if kind != "file":
				self.unknown(f"{what}, at {text}, a place plain code cannot find")
				return None
			if wild:
				matches = sorted(match for match in glob.glob(value) if os.path.isfile(match))
				if not matches:
					self.unknown(f"{what}, in files that fit {value}, and none does")
					return None
				paths.extend(matches)
			else:
				paths.append(value)
		return paths

	# Commands.

	def bound(self, c, *names):
		"""The value bound to the first of these parameters, or None."""
		bound = {str(name).lower(): value for name, value in (c.get("bound") or {}).items()}
		for name in names:
			if name.lower() in bound:
				return bound[name.lower()]
		return None

	def given(self, c):
		"""Every parameter a command is given, in small letters: those PowerShell's binder placed, and those
		that are written and that it did not place, as a provider's own are (-Wait of Get-Content)."""
		names = {str(name).lower() for name in (c.get("bound") or {})}
		names |= {str(element.get("p", "")).lower() for element in c.get("elements") or () if "p" in element}
		return names

	def named(self, c, wanted):
		"""Whether a parameter is given, also shortened as PowerShell allows it to be."""
		wanted = wanted.lower()
		return any(name == wanted or (len(name) >= 2 and wanted.startswith(name)) for name in self.given(c))

	def has(self, c, name):
		"""Whether a switch is given, and not given as false."""
		found = self.bound(c, name)
		if found is not None:
			return not (found.get("k") == "switch" and str(found.get("v")).lower() == "false")
		low = name.lower()
		for element in c.get("elements") or ():
			written = str(element.get("p", "")).lower() if "p" in element else ""
			if written and (written == low or (len(written) >= 2 and low.startswith(written))):
				argument = element.get("arg") or {}
				return not (argument.get("k") == "var" and str(argument.get("v", "")).lower() == "false")
		return False

	def arguments(self, c):
		"""A program's arguments as texts, in order; None where one cannot be told."""
		found = []
		for element in c.get("elements") or ():
			if "p" in element:
				found.append(str(element.get("text", "")))
				continue
			values = self.texts(element.get("a"))
			if values is None:
				return None
			found.extend(values)  # a list written with commas reaches a program as several words
		return found

	def command(self, c):
		name, res, op = c.get("name"), c.get("res") or {}, str(c.get("op") or "")
		shown = " ".join(str(c.get("text", "")).split())
		if len(shown) > 160:
			shown = shown[:160] + " (and more)"
		if name is None:
			if (c.get("nameVal") or {}).get("k") == "block" and op in ("Ampersand", "Dot"):
				return  # a block written out in the script: what is in it was looked at like the rest
			return self.refuse(DYNAMIC, f"runs a command whose name is worked out while it runs: {shown}")
		if op == "Dot":
			return self.refuse(DYNAMIC, f"loads a script file into itself: {shown}")
		for redirection in c.get("redirs") or ():
			self.redirection(redirection)
		kind = res.get("kind")
		if kind == "own":
			return
		low = name.lower()
		stem = os.path.splitext(os.path.basename(low))[0] if low.endswith((".exe", ".com")) else low
		if kind in ("Cmdlet", "Function", "Filter"):
			return self.cmdlet(c, res, shown)
		if kind == "Application":
			arguments = self.arguments(c)
			if arguments is None:
				return self.unknown(f"gives the program {name} words that are worked out while it runs: {shown}")
			return self.program(res.get("source") or name, arguments, shown, direct=True)
		if kind == "ExternalScript":
			return self.refuse(DYNAMIC, f"runs the script file {res.get('source') or name}, which plain code has not read")
		# Not on this computer under this name.
		entry = R.COMMANDS.get(R.SAME.get(low, low))
		if entry is not None and entry[0] == R.REFUSE:
			return self.refuse(entry[2]["class"], entry[1].format(name, ""))
		rule = R.PROGRAMS.get(stem)
		if rule and not rule.startswith("_") and rule in R.REFUSED:
			return self.refuse(rule, R.PROGRAM_WORDS.get(rule, R.PROGRAM_WORDS[UNKNOWN]).format(name))
		self.unknown(f"uses {name}, which is no command on this computer")

	def cameWithWindows(self, res):
		root = _norm(self.w.env.get("SYSTEMROOT") or self.w.env.get("WINDIR") or r"C:\Windows")
		for value in (res.get("base"), res.get("source")):
			if value and _inside(_norm(value), root):
				return True
		return False

	def cmdlet(self, c, res, shown):
		real = str(res.get("name") or c.get("name") or "")
		low = R.SAME.get(real.lower(), real.lower())
		entry = R.COMMANDS.get(low)
		bound = self.given(c)
		if any((element.get("a") or {}).get("splat") for element in c.get("elements") or ()):
			return self.unknown(f"gives {real} its parameters as a table that is filled while it runs: {shown}")
		if any(self.named(c, wanted) for wanted in R.REMOTE_PARAMETERS):
			return self.refuse(NETWORK, f"uses {real} on another computer or session: {shown}")
		if any(self.named(c, wanted) for wanted in R.CREDENTIAL_PARAMETERS):
			return self.refuse(SECRETS, f"uses {real} with a password or as another user: {shown}")
		if "asjob" in bound:
			return self.refuse(DYNAMIC, f"starts {real} in the background: {shown}")
		if "online" in bound:
			return self.refuse(NETWORK, f"opens a help page on the internet: {shown}")
		if "showwindow" in bound:
			return self.refuse(WINDOW_UI, f"opens a window: {shown}")
		if "whatif" in bound or "confirm" in bound:
			self.blockers.append("it sets WhatIf or Confirm itself")
		if entry is None:
			module = str(res.get("module") or "").lower()
			if str(res.get("verb") or "").lower() in R.READING_VERBS and self.cameWithWindows(res):
				return self.look(
					f"reads facts with {real} ({str(res.get('verb')).lower()} {_words(res.get('noun'))}; said from the command's own name)")
			if module in R.MODULE_CLASSES:
				return self.refuse(R.MODULE_CLASSES[module], f"uses {real}: {shown}")
			if re.match(r"^[a-z]:$", low) or low in ("cd..", "cd\\"):
				self.moved = True
				return
			if low in ("more", "oss", "help"):
				return self.look("reads help" if low == "help" else "")
			return self.unknown(f"uses the command {real}, which VisionClaw's rules do not know")
		kind, phrase, options = entry
		# A switch the file system adds is known to the binder only beside a place written from the folder the
		# script works in; beside a place written out in full it is the same switch (psrules.PROVIDER_SWITCHES).
		known = R.PROVIDER_SWITCHES.get(low, ())
		# A parameter the file system adds that takes a value: only with one of the names it has. Anything else that
		# was written after it is not taken for its value, and the command is not run.
		for parameter, value in (c.get("provider") or {}).items():
			allowed = R.PROVIDER_VALUES.get(low, {}).get(str(parameter).lower())
			if allowed is None or str(value).lower() not in allowed:
				return self.unknown(f"gives {real} a -{parameter} that is not one of the names that parameter takes: {shown}")
		errors = [error for error in c.get("bindErrors") or () if str(error).split(":")[0].strip().lower() not in known]
		if errors and kind != R.PURE:
			return self.unknown(
				f"uses {real} in a way PowerShell itself cannot read ({'; '.join(errors)}): {shown}")
		if kind not in (R.LOOK, R.PURE, R.REFUSE) and self.named(c, "stream"):
			return self.unknown(f"changes a hidden part of a file: {shown}")
		handler = getattr(self, "do_" + kind)
		handler(c, real, phrase, options, shown)
		if kind not in (R.LOOK, R.PURE, R.SLEEP, R.LOCATION, R.REFUSE) and not res.get("whatIf"):
			self.blockers.append(f"{real} cannot say what it would do")

	def do_refuse(self, c, real, phrase, options, shown):
		target = self.text(self.bound(c, "Path", "LiteralPath", "Name")) or "what it names"
		self.refuse(options["class"], f"{phrase.format(target, '')}: {shown}")

	def do_look(self, c, real, phrase, options, shown):
		names = options.get("paths")
		if real.lower() == "get-content" and self.has(c, "Wait"):
			self.r.endless = True
			self.note("It waits for the file to grow and does not end by itself, so it is ended when its time is up.")
		if self.has(c, "Recurse"):
			self.note("It goes through every folder below, which can take long.")
		if options.get("named"):
			target = self.text(self.bound(c, options["named"]))
			return self.look(phrase.format(target or "something named while it runs"))
		if not names:
			return self.look(phrase)
		value = self.bound(c, *names)
		if value is None:
			if c.get("pos", 0) > 0:
				if options.get("content") and not self.handedOwn(c, phrase, shown):
					return
				return self.look(phrase.format("what it is given"))
			default = options.get("default")
			if default is None and options.get("content"):
				return self.unknown(f"{phrase.format('a file')}, and does not say which: {shown}")
			return self.look(phrase.format(default or self.w.cwd))
		found = self.texts(value)
		if found is None:
			return self.unknown(f"{phrase.format('something')}, at a place that is worked out while it runs: {shown}")
		for text in found:
			kind, where, wild = self.place(text, self.bound(c, "LiteralPath") is not None)
			if kind == "file":
				if wild and any(self.w.zone(match) == SECRET for match in glob.glob(where)[:5000]):
					self.refuse(SECRETS, f"{phrase.format(where)}, which fits places where passwords or keys are kept")
					continue
				self.readFile(where, phrase.format(where), options.get("content"))
			elif kind == "registry":
				self.registryRead(where, phrase)
			elif kind == "provider":
				if where == "cert":
					self.look("lists certificates")
				else:
					self.look(phrase.format(text))
			elif kind == "unc":
				self.refuse(NETWORK, f"{phrase.format(text)}, on another computer")
			elif kind == "null":
				continue
			else:
				self.unknown(f"{phrase.format(text)}, a place plain code cannot find")

	def handedOwn(self, c, phrase, shown):
		"""For a command that reads the files a listing hands it: whether the listing is of the user's own
		folders and of one folder only. Otherwise plain code cannot say which files are read, and says so."""
		head = next((other for other in self.f.get("commands") or () if other.get("pipe") == c.get("pipe")
			and other.get("pos") == 0 and c.get("pipe", -1) >= 0), None)
		if head is None or str((head.get("res") or {}).get("name", "")).lower() not in ("get-childitem", "get-item"):
			return True  # handed text or facts, not files
		what = phrase.format("every file a listing hands it")
		if self.has(head, "Recurse"):
			self.unknown(f"{what}, from every folder below, which plain code cannot name one by one: {shown}")
			return False
		value = self.bound(head, "Path", "LiteralPath")
		found = [self.w.cwd] if value is None and not self.moved else (self.texts(value) if value is not None else None)
		if found is None:
			self.unknown(f"{what}, from a folder that is worked out while it runs: {shown}")
			return False
		for text in found:
			kind, where, _wild = self.place(text)
			if kind != "file" or not self.w.mine(os.path.dirname(where) if os.path.isfile(where) else where):
				self.unknown(f"{what}, from {text}, which is outside your own folders: {shown}")
				return False
		return True

	def do_pure(self, c, real, phrase, options, shown):
		low = real.lower()
		if options.get("types"):
			if self.bound(c, "ComObject") is not None:
				return self.refuse(DYNAMIC, f"makes a COM object, through which other programs are worked: {shown}")
			name = self.text(self.bound(c, "TypeName"))
			if name is None:
				return self.refuse(DYNAMIC, f"makes an object whose type is worked out while it runs: {shown}")
			self.type(name)
		if options.get("module"):
			name = self.text(self.bound(c, "Name"))
			if name is None or re.search(r"[\\/]|\.(?:psm1|psd1|dll|ps1)$", name, re.IGNORECASE):
				return self.refuse(DYNAMIC, f"loads a module from a file: {shown}")
		if options.get("assembly"):
			names = self.texts(self.bound(c, "AssemblyName"))
			if not names or self.bound(c, "TypeDefinition", "MemberDefinition", "Path", "LiteralPath") is not None:
				return self.refuse(DYNAMIC, f"builds or loads program code while it runs: {shown}")
			for name in names:
				if name.lower() not in R.ASSEMBLIES:
					return self.unknown(f"loads the .NET assembly {name}, which VisionClaw's rules do not know")
		if options.get("sets"):
			for name in self.texts(self.bound(c, options["sets"])) or ["?"]:
				self.unfoldable.add(name.lower())
				if name.lower() in R.FIXED_VARIABLES or name == "?":
					return self.refuse(DYNAMIC, f"changes a variable of PowerShell itself: {shown}")
		if low == "foreach-object" and self.bound(c, "MemberName") is not None:
			member = (self.text(self.bound(c, "MemberName")) or "").lower()
			if member not in R.VALUE_METHODS:
				return self.unknown(f"calls {member or 'a method'} on each thing it is given: {shown}")
		self.look("")

	def do_sleep(self, c, real, phrase, options, shown):
		try:
			seconds = self.text(self.bound(c, "Seconds"))
			millis = self.text(self.bound(c, "Milliseconds"))
			self.r.seconds += float(seconds) if seconds is not None else (float(millis) / 1000 if millis is not None else 0)
		except ValueError:
			pass
		if self.bound(c, "Seconds") is None and self.bound(c, "Milliseconds") is None:
			self.note("It waits for a time that is worked out while it runs.")
		self.look("")

	def do_location(self, c, real, phrase, options, shown):
		self.moved = True
		self.look("")

	def do_write(self, c, real, phrase, options, shown):
		names = options["to"]
		value = self.bound(c, *names)
		if value is None:
			if options.get("optional"):
				return self.look("")
			return self.unknown(f"{phrase.format('a file')}, and does not say which: {shown}")
		paths = self.targets(value, self.bound(c, "LiteralPath") is not None, phrase.format("a file"))
		if paths is None:
			return
		append = options.get("append") or (options.get("appendSwitch") and self.has(c, options["appendSwitch"]))
		for path in paths:
			if options.get("exists"):
				self.writeFile(path, "empty")
			else:
				self.writeFile(path, "append" if append else "write")
		for name in options.get("reads") or ():
			for text in self.texts(self.bound(c, name)) or ():
				kind, where, _wild = self.place(text)
				if kind == "file":
					self.readFile(where, f"reads {where}", True)

	def do_make(self, c, real, phrase, options, shown):
		path = self.text(self.bound(c, "Path"))
		name = self.text(self.bound(c, "Name")) if self.bound(c, "Name") is not None else ""
		if path is None or name is None:
			return self.unknown(f"makes something at a place that is worked out while it runs: {shown}")
		kind, where, wild = self.place(os.path.join(path, name) if name else path)
		if kind == "registry":
			return self.refuse(REGISTRY_WRITE, f"makes a key of the registry: {shown}", (
				"A script changes single values of the registry, which can be put back, not whole keys."))
		if kind != "file" or wild:
			return self.unknown(f"makes something at {path}, a place plain code cannot find")
		what = (self.text(self.bound(c, "ItemType")) or ("directory" if options.get("folder") else "file")).lower()
		if what in ("directory", "container"):
			if os.path.exists(where):
				return self.note(f"{where} is there already, so nothing is made.")
			if self.mayWrite(where, False):
				self.change(FILES_NEW, "folder-new", f"makes the folder {where}", True, path=where)
			return
		if what not in ("file", "leaf"):
			return self.unknown(f"makes a {what}, a link from one place to another: {shown}")
		if os.path.isfile(where) and not self.has(c, "Force"):
			return self.note(f"The file {where} is there already, so PowerShell will refuse to make it and nothing is changed.")
		self.writeFile(where, "write")

	def sources(self, c, shown, verb, folders=False):
		"""The files a copy, a move or a rename takes: full paths, or None after saying why not."""
		value = self.bound(c, "Path", "LiteralPath")
		if value is None:
			self.unknown(f"{verb} files that are named while it runs: {shown}")
			return None
		found = self.texts(value)
		if found is None:
			self.unknown(f"{verb} something at a place that is worked out while it runs: {shown}")
			return None
		if self.has(c, "Recurse") or self.bound(c, "Filter", "Include", "Exclude") is not None:
			self.unknown(f"{verb} a whole folder or a choice of files, which plain code cannot name one by one: {shown}")
			return None
		paths = []
		for text in found:
			kind, where, wild = self.place(text, self.bound(c, "LiteralPath") is not None)
			if kind != "file":
				if kind == "unc":
					self.refuse(NETWORK, f"{verb} {text}, on another computer")
				elif kind == "registry":
					self.refuse(REGISTRY_WRITE, f"{verb} a key of the registry: {shown}")
				else:
					self.unknown(f"{verb} {text}, a place plain code cannot find")
				return None
			matches = sorted(glob.glob(where)) if wild else [where]
			if self.w.zone(where) == SECRET:
				self.refuse(SECRETS, f"{verb} {where}, where passwords or keys are kept")
				return None
			for match in matches:
				if os.path.isdir(match) and not folders:
					self.unknown(f"{verb} the folder {match} with everything in it, which plain code cannot name one by one")
					return None
				if not os.path.exists(match):
					self.unknown(f"{verb} {match}, which is not there")
					return None
				paths.append(match)
			if not matches:
				self.unknown(f"{verb} what fits {where}, and nothing does")
				return None
		return paths

	def do_copy(self, c, real, phrase, options, shown):
		paths = self.sources(c, shown, "copies")
		destination = self.text(self.bound(c, "Destination"))
		if paths is None:
			return
		if destination is None:
			return self.unknown(f"copies to a place that is worked out while it runs: {shown}")
		kind, where, wild = self.place(destination)
		if kind != "file" or wild:
			return self.unknown(f"copies to {destination}, a place plain code cannot find")
		if len(paths) > 1 and not os.path.isdir(where):
			return self.unknown(f"copies several files to {where}, which is no folder")
		for path in paths:
			if self.w.zone(path) == SECRET:
				return self.refuse(SECRETS, f"copies {path}, where passwords or keys are kept")
			target = os.path.join(where, os.path.basename(path)) if os.path.isdir(where) else where
			exists = os.path.isfile(target)
			if not self.mayWrite(target, exists):
				return
			if exists:
				self.change(FILES_CHANGE, "file-change", f"replaces the file {target} with a copy of {path}", True, path=target)
				if target not in self.r.backups:
					self.r.backups.append(target)
			else:
				self.change(FILES_NEW, "file-new", f"copies {path} to {target}", True, path=target)

	def moves(self, path, target, verb, shown):
		if os.path.exists(target):
			return self.unknown(f"{verb} {path} onto {target}, which is there already")
		if self.w.zone(path) not in WRITABLE:
			return self.refuse(FILES_CHANGE, f"{verb} {path}, which is outside your own folders")
		if not self.mayWrite(target, False):
			return
		self.change(FILES_CHANGE, "file-move", f"{verb} {path} to {target}", True, path=path, to=target)

	def do_move(self, c, real, phrase, options, shown):
		paths = self.sources(c, shown, "moves", folders=True)
		destination = self.text(self.bound(c, "Destination"))
		if paths is None:
			return
		if destination is None:
			return self.unknown(f"moves to a place that is worked out while it runs: {shown}")
		kind, where, wild = self.place(destination)
		if kind != "file" or wild:
			return self.unknown(f"moves to {destination}, a place plain code cannot find")
		if len(paths) > 1 and not os.path.isdir(where):
			return self.unknown(f"moves several things to {where}, which is no folder")
		for path in paths:
			self.moves(path, os.path.join(where, os.path.basename(path)) if os.path.isdir(where) else where, "moves", shown)

	def do_rename(self, c, real, phrase, options, shown):
		paths = self.sources(c, shown, "renames", folders=True)
		new = self.text(self.bound(c, "NewName"))
		if paths is None:
			return
		if new is None or len(paths) != 1 or re.search(r"[\\/:*?\"<>|]", new):
			return self.unknown(f"renames to a name that is worked out while it runs or is no plain name: {shown}")
		self.moves(paths[0], os.path.join(os.path.dirname(paths[0]), new), "renames", shown)

	def registryRule(self, hive, key, write):
		"""The class of a key that a script must not touch, or None."""
		low = key.lower().strip("\\")
		for start, whenWritten, whenRead in R.REGISTRY_KEYS:
			if low == start or low.startswith(start + "\\"):
				cls = whenWritten if write else whenRead
				if cls:
					return cls
		return None

	def registryRead(self, where, phrase):
		hive, key = where
		shown = f"{hive}:\\{key}"
		cls = self.registryRule(hive, key, False)
		if cls:
			return self.refuse(cls, f"reads {shown} in the registry, where passwords or keys are kept")
		self.look(phrase.format(f"{shown} in the registry"), REGISTRY_READ)

	def do_regset(self, c, real, phrase, options, shown):
		path = self.text(self.bound(c, "Path", "LiteralPath"))
		names = self.texts(self.bound(c, "Name"))
		if path is None or not names:
			return self.unknown(f"changes a value at a place or of a name that is worked out while it runs: {shown}")
		kind, where, _wild = self.place(path)
		if kind != "registry":
			return self.unknown(f"changes a property of {path}, which is not in the registry: {shown}")
		hive, key = where
		full = f"{hive}:\\{key}"
		if hive != "HKCU":
			return self.refuse(REGISTRY_WRITE, f"changes {full}, in {R.HIVE_WORDS.get(hive, 'another part of the registry')}", (
				"A script changes only your own part of the registry. The rest needs administrator rights."))
		cls = self.registryRule(hive, key, True)
		if cls:
			return self.refuse(cls, f"changes {full} in the registry")
		how = options["how"]
		value = self.text(self.bound(c, "Value")) if self.bound(c, "Value") is not None else None
		for name in names:
			if _WILD.search(name):
				return self.unknown(f"changes every value that fits {name} in {full}")
			say = phrase.format(f"{full} in the registry", name)
			if how != "remove" and value is not None:
				say += f" to {value}"
			self.change(REGISTRY_WRITE, "registry", say, True, hive=hive, key=key, name=name, how=how)
			if (hive, key, name) not in self.r.registry:
				self.r.registry.append((hive, key, name))

	def do_start(self, c, real, phrase, options, shown):
		target = self.text(self.bound(c, "FilePath", "Path", "LiteralPath"))
		if target is None:
			return self.unknown(f"starts or opens something that is named while it runs: {shown}")
		verb = (self.text(self.bound(c, "Verb")) or "").lower() if self.bound(c, "Verb") is not None else ""
		if verb == "runas":
			return self.refuse(ADMIN, f"starts {target} as administrator")
		if verb not in ("", "open", "edit"):
			return self.unknown(f"does \"{verb}\" with {target}: {shown}")
		style = (self.text(self.bound(c, "WindowStyle")) or "").lower() if self.bound(c, "WindowStyle") is not None else ""
		if style == "hidden":
			return self.unknown(f"starts {target} hidden, where you could not find it: {shown}")
		for name in ("RedirectStandardOutput", "RedirectStandardError", "RedirectStandardInput"):
			if self.bound(c, name) is not None:
				return self.unknown(f"starts {target} with its input or output in files: {shown}")
		arguments = self.texts(self.bound(c, "ArgumentList"))
		if arguments is None:
			return self.unknown(f"starts {target} with words that are worked out while it runs: {shown}")
		if options.get("opens"):
			return self.opening(target, shown)
		wait = self.has(c, "Wait")
		scheme = _SCHEME.match(target)
		if scheme and len(scheme.group(1)) > 1:
			return self.opening(target, shown)
		kind, where, wild = self.place(target)
		looksLikePath = bool(re.search(r"[\\/]", target)) or (kind == "file" and os.path.exists(where))
		if looksLikePath:
			if kind != "file" or wild:
				return self.unknown(f"starts {target}, a place plain code cannot find")
			if os.path.splitext(where)[1].lower() not in (".exe",):
				return self.opening(where, shown)
			return self.program(where, arguments, shown, wait=wait)
		found = shutil.which(target, path=self.w.env.get("PATH", ""))
		if found:
			return self.program(found, arguments, shown, wait=wait)
		if arguments:
			return self.unknown(f"starts {target}, which plain code cannot find, with these words: {' '.join(arguments)}")
		stem = os.path.splitext(target.lower())[0]
		if stem in R.PROGRAMS or _INSTALLER.search(stem):
			return self.program(target, arguments, shown, wait=wait)
		self.opened(f"starts {target}, which Windows looks up by its name", wait)

	def opened(self, phrase, wait=False):
		self.r.classes.add(PROCESS_START)
		if phrase not in self.r.opens:
			self.r.opens.append(phrase)
		if wait:
			self.note("It waits until that program is closed, and ends it when its time is up.")
		else:
			self.r.keepStarted = True
		self.blockers.append("it starts a program")

	def opening(self, target, shown):
		"""A file, a folder or an address handed to Windows to open."""
		scheme = _SCHEME.match(target)
		if scheme and len(scheme.group(1)) > 1:
			name = scheme.group(1).lower()
			if name in ("http", "https", "ftp", "ftps", "mailto", "file", "ws", "wss", "tel", "sms"):
				return self.refuse(NETWORK, f"opens the address {target}", (
					"A script does not open addresses. Ask in words to open a web page, and it opens in your own browser."))
			return self.unknown(f"opens {target} through Windows; ask in words to open it instead")
		kind, where, wild = self.place(target)
		if kind == "unc":
			return self.refuse(NETWORK, f"opens {target}, on another computer")
		if kind != "file" or wild:
			return self.unknown(f"opens {target}, a place plain code cannot find")
		ending = os.path.splitext(where)[1].lower()
		if ending == ".exe":
			return self.program(where, [], shown)
		if ending in R.RUNS_WHEN_OPENED:
			return self.refuse(DYNAMIC, f"opens {where}, which Windows runs as a script or a program that plain code has not read")
		zone = self.w.zone(where)
		if zone == SECRET:
			return self.refuse(SECRETS, f"opens {where}, where passwords or keys are kept")
		if os.path.isdir(where):
			return self.opened(f"opens the folder {where} in File Explorer")
		self.opened(f"opens {where} with the program Windows uses for it")

	def program(self, path, arguments, shown, direct=False, wait=False):
		"""A program that is no PowerShell command, with its arguments."""
		base = os.path.basename(str(path)).lower()
		stem = os.path.splitext(base)[0]
		said = " ".join(arguments)
		rule = R.PROGRAMS.get(stem)
		self.blockers.append("it runs a program that is not part of PowerShell")
		if os.path.splitext(base)[1] in (".bat", ".cmd") and (rule is None or rule.startswith("_") or rule not in R.REFUSED):
			# A script that bears the name of a known program is not that program.
			return self.refuse(DYNAMIC, f"runs the script file {path}, which plain code has not read")
		if isinstance(rule, str) and rule.startswith("_"):
			return getattr(self, "p" + rule)(stem, [argument.lower() for argument in arguments], shown)
		if rule is not None:
			return self.programClass(stem, rule, shown)
		if _INSTALLER.search(stem):
			return self.refuse(INSTALL, f"starts {path}, whose name says that it installs or updates something")
		if not os.path.isfile(str(path)):
			return self.unknown(f"uses the program {path}, which plain code cannot find")
		zone = self.w.zone(str(path))
		if zone in (NVDA_PLACE, ADDON, DATA):
			return self.refuse(NVDA if zone == NVDA_PLACE else VISIONCLAW_OWN, f"starts {path}, a part of NVDA or VisionClaw")
		if subsystem(str(path)) != 2:
			return self.unknown(
				f"uses the program {path}" + (f" with these words: {said}" if said else "")
				+ "; plain code does not know what this program does")
		self.opened(f"starts the program {path}" + (f" with these words: {said}" if said else ""), wait)

	def programClass(self, stem, cls, shown):
		words = R.PROGRAM_WORDS.get(cls, R.PROGRAM_WORDS[UNKNOWN]).format(stem)
		if cls == READ:
			return self.look(words)
		if cls == CLIPBOARD:
			return self.change(CLIPBOARD, "clipboard", words, False)
		if cls == UNKNOWN and stem in ("shutdown", "logoff", "tsdiscon"):
			return self.unknown(f"uses {stem} to shut down, restart or sign out; ask in words instead, and VisionClaw asks first and lets you call it off")
		self.refuse(cls, f"{words}: {shown}")

	def p_bare(self, stem, arguments, shown):
		if arguments and not (stem == "route" and arguments == ["print"]):
			return self.unknown(f"uses {stem} with words, which changes something plain code cannot name: {shown}")
		self.look(R.PROGRAM_WORDS[READ].format(stem))

	def p_version(self, stem, arguments, shown):
		"""A language's program asked for nothing but its version, written out; anything else hands it a text to run."""
		# Python's -V is its version, its -v starts it: the arguments come in small letters, shown is as it was written.
		if arguments == ["--version"] or (stem != "node" and arguments == ["-v"] and shown.rstrip().endswith(" -V")):
			return self.look(f"asks {stem}, which says its version")
		self.programClass(stem, DYNAMIC, shown)

	def p_ipconfig(self, stem, arguments, shown):
		if set(arguments) <= {"/all", "/displaydns", "/allcompartments", "-all"}:
			return self.look("reads this computer's network settings with ipconfig")
		self.unknown(f"uses ipconfig to change the network connection: {shown}")

	def p_tzutil(self, stem, arguments, shown):
		if arguments and arguments[0] in ("/g", "/l"):
			return self.look("reads the time zone with tzutil")
		self.change(SETTINGS, "setting", "changes the time zone with tzutil", False)

	def p_wevtutil(self, stem, arguments, shown):
		if arguments and arguments[0] in ("qe", "query-events", "el", "enum-logs", "gl", "get-log", "gli", "get-log-info", "ep", "enum-publishers", "gp", "get-publisher"):
			return self.look("reads Windows' event log with wevtutil")
		self.refuse(SECURITY, f"changes or clears Windows' event log with wevtutil: {shown}")

	def p_powercfg(self, stem, arguments, shown):
		first = arguments[0].lstrip("/-") if arguments else ""
		if first in ("l", "list", "q", "query", "getactivescheme", "a", "availablesleepstates", "devicequery", "aliases"):
			return self.look("reads the power settings with powercfg")
		if first in ("setactive", "s", "change", "x", "hibernate", "h"):
			return self.change(SETTINGS, "setting", f"changes the power settings with powercfg ({' '.join(arguments)})", False)
		self.unknown(f"uses powercfg in a way plain code cannot explain: {shown}")

	def p_sc(self, stem, arguments, shown):
		words = [argument for argument in arguments if not argument.startswith("\\\\")]
		if len(words) != len(arguments):
			return self.refuse(NETWORK, f"uses sc on another computer: {shown}")
		first = words[0] if words else ""
		if first in ("query", "queryex", "qc", "qdescription", "qfailure", "getdisplayname", "getkeyname", "enumdepend", "qtriggerinfo", "qsidtype"):
			return self.look("reads the services with sc")
		if first in ("start", "stop", "pause", "continue", "config", "failure", "description") and len(words) > 1:
			return self.service(words[1], f"{first}s" if first in ("start", "stop") else "changes", shown)
		if first in ("create", "delete"):
			return self.refuse(PERSISTENCE, f"sets up or removes a service with sc: {shown}")
		self.unknown(f"uses sc in a way plain code cannot explain: {shown}")

	def p_reg(self, stem, arguments, shown):
		first = arguments[0] if arguments else ""
		if first in ("query", "compare") and len(arguments) > 1:
			kind, where, _wild = self.place(arguments[1].replace("\\", ":\\", 1) if ":" not in arguments[1] else arguments[1])
			if arguments[1].startswith("\\\\"):
				return self.refuse(NETWORK, f"reads the registry of another computer: {shown}")
			if kind == "registry":
				return self.registryRead(where, "reads {0}")
			return self.unknown(f"reads the registry at a place plain code cannot find: {shown}")
		if first in ("add", "delete", "copy", "import", "restore", "load", "unload"):
			return self.refuse(REGISTRY_WRITE, f"changes the registry with reg: {shown}", (
				"A script changes single values of the registry with Set-ItemProperty, which VisionClaw can put back, "
				"and never with reg."))
		self.unknown(f"uses reg in a way plain code cannot explain: {shown}")

	def p_netsh(self, stem, arguments, shown):
		joined = " ".join(arguments)
		if "key=clear" in joined.replace(" ", ""):
			return self.refuse(SECRETS, f"reads a stored Wi-Fi password: {shown}")
		if "show" in arguments and not ({"set", "add", "delete", "import", "export", "reset", "exec", "dump"} & set(arguments)):
			return self.look("reads network settings with netsh")
		self.refuse(SECURITY, f"changes network or firewall settings with netsh: {shown}")

	def p_net(self, stem, arguments, shown):
		first = arguments[0] if arguments else ""
		if first in ("start", "stop", "pause", "continue"):
			if len(arguments) == 1 and first == "start":
				return self.look("lists the services that are running, with net")
			if len(arguments) > 1:
				return self.service(arguments[1], f"{first}s" if first in ("start", "stop") else "changes", shown)
		if first in ("user", "users", "localgroup", "accounts", "group"):
			if len(arguments) == 1:
				return self.look("lists accounts or groups with net")
			return self.refuse(SECURITY, f"changes or shows the details of accounts with net: {shown}")
		if first in ("config", "statistics", "help", "helpmsg"):
			return self.look("reads facts with net")
		if first in ("use", "share", "view", "session", "file", "send", "time", "computer", "print"):
			return self.refuse(NETWORK, f"reaches other computers with net: {shown}")
		self.unknown(f"uses net in a way plain code cannot explain: {shown}")

	def p_git(self, stem, arguments, shown):
		words = [argument for argument in arguments if not argument.startswith("-")]
		first = words[0] if words else ""
		if first in ("status", "log", "diff", "show", "rev-parse", "describe", "ls-files", "blame", "shortlog", "version", "help", "whatchanged", "reflog", "ls-tree", "cat-file", "grep"):
			return self.look(f"asks git about the folder it works in (git {first})")
		if first in ("push", "pull", "fetch", "clone", "ls-remote", "submodule", "remote"):
			if first == "push":
				return self.unknown("uses git push; committing and pushing with git is not done by VisionClaw in this version")
			return self.refuse(NETWORK, f"reaches another computer with git {first}: {shown}")
		if first == "commit":
			return self.unknown("uses git commit; committing and pushing with git is not done by VisionClaw in this version")
		self.unknown(f"changes a git repository (git {first}), which is not done in this version: {shown}")

	def p_schtasks(self, stem, arguments, shown):
		if not arguments or arguments[0] in ("/query", "-query"):
			return self.look("lists the scheduled tasks with schtasks")
		self.refuse(PERSISTENCE, f"sets up or changes a scheduled task with schtasks: {shown}")

	def p_taskkill(self, stem, arguments, shown):
		names = [arguments[i + 1] for i, argument in enumerate(arguments[:-1]) if argument in ("/im", "-im")]
		if not names or {"/pid", "-pid", "/fi", "-fi", "/s", "-s"} & set(arguments):
			return self.unknown(f"ends programs by a number or a filter; name the program by its name instead: {shown}")
		for name in names:
			self.stopping(name, shown)

	def stopping(self, name, shown):
		stem = name.lower()[:-4] if name.lower().endswith(".exe") else name.lower()
		if _WILD.search(stem) or not stem:
			return self.unknown(f"ends every program whose name fits {name}")
		if stem in R.PROTECTED_PROGRAMS:
			return self.refuse(R.PROGRAM_CLASS.get(stem, PROCESS_STOP), f"ends the program {name}", R.WHY[
				NVDA if stem in R.PROGRAM_CLASS else PROCESS_STOP])
		self.change(PROCESS_STOP, "process-stop", f"ends the program {name}; what was not saved in it is lost", False, name=stem)

	def do_stop(self, c, real, phrase, options, shown):
		if self.bound(c, "Id") is not None:
			return self.unknown(f"ends a program by its number; name the program by its name instead: {shown}")
		names = self.texts(self.bound(c, "Name")) if self.bound(c, "Name") is not None else None
		if names is None and c.get("pos", 0) > 0:
			before = self.before(c)
			if before is not None and str((before.get("res") or {}).get("name", "")).lower() == "get-process":
				names = self.texts(self.bound(before, "Name")) if self.bound(before, "Name") is not None else None
		if not names:
			return self.unknown(f"ends programs that are named while it runs: {shown}")
		for name in names:
			self.stopping(name, shown)

	def before(self, c):
		"""The command just before this one in its pipeline, or None."""
		for other in self.f.get("commands") or ():
			if other.get("pipe") == c.get("pipe") and other.get("pos") == c.get("pos", 0) - 1 and c.get("pipe", -1) >= 0:
				return other
		return None

	def service(self, name, verb, shown):
		low = str(name).lower()
		if _WILD.search(low) or not low:
			return self.unknown(f"{verb} every service whose name fits {name}")
		if low in R.PROTECTED_SERVICES:
			return self.refuse(SERVICE, f"{verb} the service {name}")
		self.change(SERVICE, "service", f"{verb} the service {name}", False, name=low)
		self.note("Windows refuses to change most services without administrator rights; then the script reports that.")

	def do_service(self, c, real, phrase, options, shown):
		names = self.texts(self.bound(c, "Name")) if self.bound(c, "Name") is not None else None
		if not names:
			return self.unknown(f"changes services that are named while it runs or by their long name: {shown}")
		verb = phrase.split(" the service")[0]
		for name in names:
			self.service(name, verb, shown)

	def do_clip(self, c, real, phrase, options, shown):
		if options.get("read"):
			self.r.classes.add(CLIPBOARD)
			self.note("It reads the clipboard, which may hold private text. What looks like a password is not written to the log or the history.")
			return self.look("reads the clipboard")
		self.change(CLIPBOARD, "clipboard", phrase, False)

	def do_setting(self, c, real, phrase, options, shown):
		self.change(SETTINGS, "setting", phrase, False)

	# The rest of the script.

	def redirection(self, redirection):
		paths = self.targets(redirection.get("target"), False, "writes its output into a file")
		for path in paths or ():
			self.writeFile(path, "append" if redirection.get("append") else "write")

	def type(self, name):
		low = typeName(name)
		if low in R.TYPES:
			return True
		for start, cls in R.TYPE_PREFIXES:
			if low == start.rstrip(".") or low.startswith(start if start.endswith(".") else start + "."):
				self.refuse(cls, f"uses the .NET type {name}")
				return False
		self.unknown(f"uses the .NET type {name}, which VisionClaw's rules do not know")
		return False

	def fileMember(self, low, member, given, shown):
		kind, reads, writes = R.FILE_MEMBERS[low][member]

		def path(index):
			text = self.text(given[index]) if index is not None and index < len(given) else None
			if text is None:
				return None
			found, where, wild = self.place(text, literal=True)
			return where if found == "file" else None

		source, target = path(reads), path(writes)
		if (reads is not None and source is None) or (writes is not None and target is None):
			return self.unknown(f"calls {shown} with a file name that is worked out while it runs")
		if kind == "look":
			return self.readFile(source, f"reads {source}", True)
		if kind == "delete":
			return self.refuse(FILES_DELETE, f"deletes {source}")
		if kind == "mkdir":
			if not os.path.exists(target) and self.mayWrite(target, False):
				self.change(FILES_NEW, "folder-new", f"makes the folder {target}", True, path=target)
			return
		if kind in ("write", "append"):
			return self.writeFile(target, kind)
		if kind == "copy":
			if self.w.zone(source) == SECRET:
				return self.refuse(SECRETS, f"copies {source}, where passwords or keys are kept")
			self.look(f"reads {source}")
			return self.writeFile(target, "copy")
		if kind == "move":
			return self.moves(source, target, "moves", shown)

	def call(self, m):
		shown = " ".join(str(m.get("text", "")).split())[:160]
		member = self.text(m.get("member")) if (m.get("member") or {}).get("k") == "const" else None
		self.blockers.append("it calls .NET directly")
		if member is None:
			return self.refuse(DYNAMIC, f"calls something whose name is worked out while it runs: {shown}")
		name = member.lower()
		if m.get("static") and m.get("type"):
			low = typeName(m["type"])
			if low in ("scriptblock", "management.automation.scriptblock"):
				return self.refuse(DYNAMIC, f"turns a text into commands: {shown}")
			allowed = R.TYPES.get(low)
			if low not in R.TYPES:
				return  # said once, where the type itself was looked at
			if low in R.FILE_MEMBERS and name in R.FILE_MEMBERS[low]:
				return self.fileMember(low, name, m.get("given") or [], shown)
			if low == "threading.thread" and name == "sleep":
				try:
					self.r.seconds += float(self.text((m.get("given") or [{}])[0]) or 0) / 1000
				except (ValueError, IndexError):
					pass
				return
			if allowed == "*" or (allowed and name in allowed):
				return self.look("")
			return self.unknown(f"calls {m['type']}::{member}, which VisionClaw's rules do not know")
		if name in ("invoke", "invokereturnasis", "invokewithcontext", "getnewclosure", "invokescript", "newscriptblock", "expandstring"):
			return self.refuse(DYNAMIC, f"runs commands it holds or builds: {shown}")
		if name in R.VALUE_METHODS:
			return self.look("")
		self.unknown(f"calls {member} on something it holds; plain code does not know what that is, so it cannot say what {member} does: {shown}")

	def assignment(self, a):
		left = a.get("left") or {}
		kind = left.get("k")
		if kind == "cast":
			left, kind = left.get("of") or {}, (left.get("of") or {}).get("k")
		if kind == "var":
			name = str(left.get("v", "")).lower()
			if name in ("env:path", "env:pathext", "env:psmodulepath", "env:comspec"):
				return self.refuse(DYNAMIC, f"changes where commands are looked for (${left.get('v')})")
			if name in R.FIXED_VARIABLES:
				if name in ("whatifpreference", "confirmpreference"):
					self.blockers.append("it sets WhatIf or Confirm itself")
					return
				return self.refuse(DYNAMIC, f"changes a variable of PowerShell itself (${left.get('v')})")
			return
		if kind == "index":
			on = left.get("on") or {}
			if on.get("k") == "var":
				return
			return self.unknown(f"changes a part of something it holds: {left.get('text')}")
		if kind == "member":
			on = left.get("on") or {}
			if on.get("k") == "type":
				name = (self.text(left.get("name")) or "").lower()
				if typeName(on.get("v")) == "console" and name in ("outputencoding", "inputencoding", "title"):
					return
				return self.unknown(f"changes {left.get('text')}, a setting of .NET")
			if on.get("k") == "var" and str(on.get("v", "")).lower() in self.plain:
				return
			return self.unknown(
				f"changes a property of something it holds ({left.get('text')}); plain code does not know what that is")
		if kind == "array":
			return
		self.unknown(f"assigns to {left.get('text') or 'something'} in a way plain code cannot read")

	def fold(self):
		"""Which variables hold one plain text for the whole script, and which hold a table of the script's own."""
		counts, values, tables = {}, {}, {}
		for a in self.f.get("assignments") or ():
			left = a.get("left") or {}
			if left.get("k") == "cast":
				left = left.get("of") or {}
			if left.get("k") == "array":
				# Several variables at once: none of them holds one plain text for plain code.
				for item in left.get("items") or ():
					item = (item.get("of") or {}) if item.get("k") == "cast" else item
					if item.get("k") == "var":
						self.unfoldable.add(_bareName(item.get("v", ""))[0])
				continue
			if left.get("k") != "var":
				continue
			name, scoped = _bareName(left.get("v", ""))
			if scoped:
				self.unfoldable.add(name)  # set in another scope: its value where it is used is not plain
			counts[name] = counts.get(name, 0) + 1
			right = a.get("right") or {}
			if a.get("top") and str(a.get("op")) == "Equals" and right.get("k") in ("const", "expand", "num", "var"):
				values[name] = right
			table = right.get("k") == "hash" or (
				right.get("k") == "cast" and typeName(right.get("type")) in ("pscustomobject", "ordered", "hashtable", "psobject"))
			tables[name] = tables.get(name, True) and table
			if name.startswith("env:"):
				self.unfoldable.add(name)
		written = {_bareName(name)[0] for name in self.f.get("written") or ()}
		# A command can fill a variable too: -OutVariable and its kin, and Tee-Object -Variable.
		for c in self.f.get("commands") or ():
			elements = c.get("elements") or ()
			for index, element in enumerate(elements):
				given = str(element.get("p", "")).lower() if "p" in element else ""
				if not (given in _FILLS_SHORT or (len(given) >= 2 and any(name.startswith(given) for name in _FILLS))):
					continue
				value = element.get("arg") or (elements[index + 1].get("a") if index + 1 < len(elements) else None)
				name = self.text(value) if isinstance(value, dict) and value.get("k") == "const" else None
				if name is None:
					self.allUnfoldable = True
				else:
					self.unfoldable.add(name.lstrip("+").lower())
		for name, value in values.items():
			if counts.get(name) == 1 and name not in written:
				self.constants[name] = value
		self.plain = {name for name, table in tables.items() if table and name not in written}

	def run(self):
		f, r = self.f, self.r
		counts = f.get("counts") or {}
		r.lines, r.chars = int(counts.get("lines") or 0), int(counts.get("chars") or 0)
		for error in f.get("errors") or ():
			r.parseErrors.append(f"Line {error.get('line')}: {error.get('message')}")
		if r.parseErrors:
			return r
		self.fold()
		for c in f.get("commands") or ():
			real = str((c.get("res") or {}).get("name") or c.get("name") or "").lower()
			if (R.COMMANDS.get(real) or ("",))[0] == R.LOCATION or re.match(r"^[a-z]:$", real) or real in ("cd..", "cd\\"):
				self.moved = True
			for name in ("Name",):
				if (R.COMMANDS.get(real) or ("", "", {}))[2].get("sets"):
					for text in self.texts(self.bound(c, name)) or ():
						self.unfoldable.add(text.lower())
		requires = f.get("requires") or {}
		if requires.get("elevation"):
			self.refuse(ADMIN, "says that it must run as administrator")
		if requires.get("other"):
			self.unknown("asks for modules or assemblies to be loaded before it starts")
		for kind in f.get("usings") or ():
			if str(kind).lower() != "namespace":
				self.refuse(DYNAMIC, f"loads a {str(kind).lower()} before it starts")
		if counts.get("classes"):
			self.unknown("defines a class of its own")
		if counts.get("keywords"):
			self.refuse(DYNAMIC, "uses a configuration block")
		for function in f.get("functions") or ():
			if function.get("workflow"):
				self.unknown("defines a workflow")
			elif function.get("shadows") or str(function.get("name", "")).lower() in R.COMMANDS:
				self.refuse(DYNAMIC, f"gives the command {function.get('name')} another meaning")
		for name in f.get("variables") or ():
			if str(name).lower() in R.ENGINE_VARIABLES:
				self.refuse(DYNAMIC, f"reaches into PowerShell itself (${name})")
		for name in sorted(set(f.get("types") or ())):
			self.type(name)
		for prop in f.get("props") or ():
			low = typeName(prop.get("type"))
			allowed = R.TYPES.get(low)
			member = (self.text(prop.get("member")) or "").lower()
			if low in R.TYPES and allowed != "*" and not (allowed and member in allowed):
				self.unknown(f"reads {prop.get('type')}::{member or '?'}, which VisionClaw's rules do not know")
		for a in f.get("assignments") or ():
			self.assignment(a)
		for m in f.get("calls") or ():
			self.call(m)
		for c in f.get("commands") or ():
			self.command(c)
		for redirection in f.get("redirs") or ():
			self.redirection(redirection)
		for loop in f.get("loops") or ():
			kind, condition = str(loop.get("kind")), str(loop.get("condition") or "")
			if (kind == "ForStatementAst" and not condition.strip()) or (kind != "ForEachStatementAst" and _ENDLESS.match(condition)):
				r.endless = True
				self.note("It has a loop that may never end by itself, so it is ended when its time is up.")
		if not r.classes:
			r.classes.add(READ)
		if not (r.changes or r.opens or r.refusals):
			r.classes.add(READ)
		r.previews = bool(r.runs and r.changes and not self.blockers and not r.opens)
		return r


def sort(facts, where):
	"""What a script does, as a Report. facts: what parse() gave. where: a Where for this computer."""
	return _Sorter(facts, where).run()


def check(text, run, where, cancel=None):
	"""Parse and sort in one go: (facts, Report). Raises CheckFailed where the script could not be checked."""
	facts = parse(text, run, cancel=cancel)
	return facts, sort(facts, where)
