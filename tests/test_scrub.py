# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What looks like a secret is replaced by [hidden] before a text is written to VisionClaw's log, a work sheet or a
scratchpad (claw/scrub.py), and what is no secret is left exactly as it is: the keys of the keyboard, how much a
model may write, the SHA-256 of a model file, file names, NVDA's own key names. Plain Python.

Every secret in this file is made up.

  python tests/test_scrub.py
"""
import glob
import json
import os

import harness
from visionClaw.claw import scrub

H = scrub.HIDDEN
assert H == "[hidden]"

# --- What is hidden: (text, text as it is written) ---
HIDES = (
	# A name that says it is a secret, with its value written as a value.
	("password=hunter2", f"password={H}"),
	("Password = hunter2", f"Password = {H}"),
	("password: Tr0ub4dor&3", f"password: {H}"),
	("pwd: 12345678", f"pwd: {H}"),
	("passcode: 4821", f"passcode: {H}"),
	('{"password": "correct horse battery staple"}', '{"password": "' + H + '"}'),
	("the passphrase 'open sesame' was shown", f"the passphrase '{H}' was shown"),
	("my wifi password is: Sunny-Day-42", f"my wifi password is: {H}"),
	("api_key=abcd1234efgh5678", f"api_key={H}"),
	("API key: Zx9-Qw3-Lm7", f"API key: {H}"),
	("client_secret = 'k3epThisS4fe'", f"client_secret = '{H}'"),
	("token=abc123def456", f"token={H}"),
	("access_token: aB3dE5gH7jK9", f"access_token: {H}"),
	("secret = plainword", f"secret = {H}"),
	("?user=sam&token=abc123&mode=1", f"?user=sam&token={H}&mode=1"),
	# As a command is given it.
	("Connect-Thing -Password hunter2 -Server x", f"Connect-Thing -Password {H} -Server x"),
	("tool --token=abc123def456 run", f"tool --token={H} run"),
	("ConvertTo-SecureString 'P@ssw0rd' -AsPlainText -Force", f"ConvertTo-SecureString '{H}' -AsPlainText -Force"),
	("ConvertTo-SecureString -String \"P@ssw0rd\" -AsPlainText", f"ConvertTo-SecureString -String \"{H}\" -AsPlainText"),
	# What an address or a header carries.
	("Authorization: Bearer abcdefghijklmnop1234", f"Authorization: Bearer {H}"),
	("'Authorization' = 'Basic dXNlcjpwYXNz'", f"'Authorization' = 'Basic {H}'"),
	("curl -H \"Bearer abcdefghijklmnopqrstuvwx\"", f"curl -H \"Bearer {H}\""),
	("https://sam:s3cret@example.org/files", f"https://sam:{H}@example.org/files"),
	# NVDA Remote, as NVDA 2026.3.1 writes its key (read from its source).
	("nvdaremote://example.org?key=1234567&mode=leader", f"nvdaremote://example.org?key={H}&mode=leader"),
	("nvdaremote://example.org:6837?mode=follower&key=7654321", f"nvdaremote://example.org:6837?mode=follower&key={H}"),
	("[remote]\n\tenabled = True\n\t[[controlServer]]\n\t\thost = example.org\n\t\tport = 6837\n\t\tkey = 7654321",
		f"[remote]\n\tenabled = True\n\t[[controlServer]]\n\t\thost = example.org\n\t\tport = 6837\n\t\tkey = {H}"),
	# Tokens that say by their beginning what they are.
	("ghp_abcdefghijklmnopqrstuvwxyz0123456789", H),
	("the key sk-abcdefghijklmnopqrstuvwx is used", f"the key {H} is used"),
	("hf_abcdefghijklmnopqrstuvwxyzABCDEF12", H),
	("AKIAIOSFODNN7EXAMPLE", H),
	("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcDEF123456ghiJKL", H),
	# A private key written out.
	("before\n-----BEGIN RSA PRIVATE KEY-----\nMIIEow\nIBAAKC\n-----END RSA PRIVATE KEY-----\nafter", f"before\n{H}\nafter"),
	# A long run of hexadecimal digits or of base64 that nothing says is a hash or a path.
	("the value 5600CAF3EA219274FEB3E8F8B626A80263EB5C41D531E36A0ACBC72CC670A229 was printed", f"the value {H} was printed"),
	("dGhpcyBpcyBhIHNlY3JldCB0b2tlbiB2YWx1ZSAxMjM0NTY3ODkw", H),
	# A number as it stands on a payment card (a test number that passes the cards' own check).
	("card 4111 1111 1111 1111 expires 12/30", f"card {H} expires 12/30"),
	("4111-1111-1111-1111", H),
	("number 5555555555554444 here", f"number {H} here"),
	("card 3782 822463 10005 on file", f"card {H} on file"),
)
for said, written in HIDES:
	got, count = scrub.scrub(said)
	assert got == written and count >= 1, (said, got, count)
	assert scrub.has(said) and scrub.clean(said) == written
	# What was hidden once is not hidden again, and nothing else changes when it is written a second time.
	assert scrub.scrub(written) == (written, 0), (written, scrub.scrub(written))

# --- What is left exactly as it is ---
LEAVES = (
	# Keys of the keyboard: the word "key" hides nothing.
	"Press the key NVDA+T to hear the title.", "key: NVDA+Alt+P", "The key for this is Control+Escape.",
	"keys = NVDA+control+f", "Shortcut key: Alt+F4", "gesture kb:NVDA+shift+alt+b",
	"space+dot1+dot2+dot3+dot4+dot5+dot6+dot7+dot8+leftAdvanceBar+rightAdvanceBar2",
	"NVDA+control+shift+alt+windows+numpad5+numpadEnter+numLock+scrollLock+f12",
	# How much a model may write, and what the engine counts.
	"maxTokens=120", "tokens = 380", '"max_tokens": maxTokens,', '"prompt_tokens": 512, "completion_tokens": 97',
	"load: control-looking token: 128247 '</s>' was not control-type", "formTokens=180 answerTokens=220", "token: none",
	# Words about secrets that give none.
	"Password: edit, protected", "the password field is empty", "password: required", "Type your password into the field.",
	"secret: the user said no", "password = getPassword()", "token = tokens[0]", "password = self.password.",
	"-Credential $cred", "password=$env:DB_PASSWORD", "password: <your password>", "Enter the token: (none yet)",
	"ConvertTo-SecureString -AsPlainText", "The -Password parameter takes a secure string.",
	"fill_field refuses a card number, a security code and a password", "password is hidden", f"password={H}",
	# Hashes of files and places in a history, where the text says what they are.
	"SHA-256: 5600CAF3EA219274FEB3E8F8B626A80263EB5C41D531E36A0ACBC72CC670A229",
	'"sha256": "5600caf3ea219274feb3e8f8b626a80263eb5c41d531e36a0acbc72cc670a229"',
	"SHA256 hash of C:\\file.exe:\n5600caf3ea219274feb3e8f8b626a80263eb5c41d531e36a0acbc72cc670a229\nCertUtil: -hashfile command completed successfully.",
	"SHA256          5600CAF3EA219274FEB3E8F8B626A80263EB5C41D531E36A0ACBC72CC670A229       C:\\file.exe",
	"commit 0123456789abcdef0123456789abcdef01234567", "revision: 0123456789abcdef0123456789abcdef01234567",
	"https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/0123456789abcdef0123456789abcdef01234567/model.gguf",
	# Paths, dates, sizes, versions.
	"C:/Users/someone/AppData/Local/Temp/claude/b6178848cb40b3f4/602a8350-82d5-4a95-bc2a-d04b211ef1e2/scratchpad",
	r"C:\Users\someone\AppData\Roaming\nvda\addons\visionClaw\data\models\qwen3.5-9b\Qwen3.5-9B-Q4_K_M.gguf",
	"2026-11-20 08:25:59.123 [MainThread] tool: find_setting starts.", "Qwen3.5-9B-Q4_K_M.gguf, 5680522464 bytes",
	"Windows 11 24H2, build 26100", "the phone number 555 0100 and the year 2026", "1234 5678 9012 3456",
	# Digits that merely follow each other are no card number, though some rows of them would pass the cards' check.
	"1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0", "4 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1", "rows 12 34 56 78 90 12 34 56 78",
	"https://example.org:8080/path@section", "{2A1B3C4D-5E6F-7081-92A3-B4C5D6E7F809}",
	"", "Speech rate was 50 and is now 70.",
)
for said in LEAVES:
	assert scrub.scrub(said) == (said, 0), (said, scrub.scrub(said))
	assert not scrub.has(said) and scrub.clean(said) == said

# --- Counting, and saying so ---
both, count = scrub.scrub("first password=hunter2 then token=abc123def456 and the key NVDA+T")
assert count == 2 and both == f"first password={H} then token={H} and the key NVDA+T", (both, count)
# Two rules that find the same thing count it once.
once, count = scrub.scrub("api_key=ghp_abcdefghijklmnopqrstuvwxyz0123456789")
assert count == 1 and once == f"api_key={H}", (once, count)
assert scrub.said(0) == "" and scrub.said(None) == ""
assert scrub.said(1) == "VisionClaw hid one thing here that looked like a secret, such as a password or a token, and wrote [hidden] instead."
assert scrub.said(3).startswith("VisionClaw hid 3 things here that looked like a secret")
# Only the secret goes: everything around it is there, however long.
long = "x " * 20000
whole, count = scrub.scrub(f"{long}password=hunter2 {long}")
assert count == 1 and whole == f"{long}password={H} {long}"
# Nothing here raises, whatever it is given.
for odd in (None, 0, 12, b"password=hunter2", ["password=hunter2"], object()):
	text, count = scrub.scrub(odd)
	assert count in (0, 1)
assert scrub.scrub(None) == (None, 0) and scrub.scrub("") == ("", 0)

# --- VisionClaw's own texts hold nothing that would be hidden ---
# A log with holes in it is of no use: what VisionClaw itself says and reads from must come through whole. Every
# NVDA command, VisionClaw's notes and skills, and the evaluation requests are written as they are.
HERE = os.path.dirname(os.path.abspath(__file__))
claw = os.path.join(harness.PLUGIN_DIR, "claw")
texts = glob.glob(os.path.join(claw, "knowledge", "*.md")) + glob.glob(os.path.join(claw, "skills", "*", "SKILL.md"))
texts += glob.glob(os.path.join(claw, "shipped", "*.md")) + [os.path.join(claw, "understanding.md")]
texts += [os.path.join(HERE, "nvda_commands.json")] + glob.glob(os.path.join(HERE, "eval", "requests*.json"))
texts += glob.glob(os.path.join(HERE, "eval", "answers*.json")) + [os.path.join(HERE, "eval", "known.json")]
assert len(texts) > 120, len(texts)
for path in texts:
	with open(path, encoding="utf-8") as f:
		body = f.read()
	cleaned, count = scrub.scrub(body)
	if count:
		at = cleaned.find(H)
		raise AssertionError(f"{os.path.relpath(path, HERE)}: {count} hidden, near: {cleaned[max(0, at - 80):at + 40]!r}")
with open(os.path.join(HERE, "nvda_commands.json"), encoding="utf-8") as f:
	for command in json.load(f):
		for gesture in command.get("gestures") or ():
			assert scrub.scrub(gesture) == (gesture, 0), gesture

print("OK")
