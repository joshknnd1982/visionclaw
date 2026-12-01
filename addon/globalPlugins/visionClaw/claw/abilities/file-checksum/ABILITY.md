---
name: Work out the checksum of a file
description: Works out a file's checksum, such as SHA256, to compare with the one a download page gives.
type: files
when: checksum, check sum, the checksum of, checksum of, hash of, file hash, sha256, sha1, sha512, sha384, md5, sha256sum, sha1sum, md5sum, sha384sum, sha512sum
wants: file
params:
- file | file | the name of the file, with its ending
- algorithm | one of SHA256, SHA1, MD5, SHA384, SHA512 | which checksum | default SHA256
pocket: checksum
native: {algorithm}sum {file}
native lead: The checksum comes first, then the file's name.
powershell: Get-FileHash -LiteralPath {file} -Algorithm {algorithm}
shows: Algorithm, Hash
one: The {Algorithm} checksum of {file:name} is {Hash}.
---

The checksum is said letter by letter as it is; compare it with the one you were given.
