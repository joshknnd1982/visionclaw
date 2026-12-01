---
name: Run a command-line tool on a file
description: Runs one of the command-line tools that only read, such as tac, nl, wc or sha256sum, on one file and says what it wrote.
type: tools
when: run, use, using, with, through, via
wants: tool on file
params:
- tool | one of cat, tac, nl, head, tail, wc, sort, uniq, od, fold, fmt, pr, md5sum, sha1sum, sha224sum, sha256sum, sha384sum, sha512sum, b2sum, cksum, sum, base64, base32, stat, du, realpath, shuf, ptx, tsort, unexpand | the name of the tool
- file | file | the name of the file, with its ending
native: {tool} {file}
none: The tool wrote nothing.
---

The tool is given the file and nothing else, so it reads the file and changes nothing. It is run by its full path, never through a command window. Where the tool is not on this computer, VisionClaw says so and asks before it downloads anything. What the tool writes is said as it is.
