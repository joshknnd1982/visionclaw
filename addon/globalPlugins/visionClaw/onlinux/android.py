# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - building an Android app: Google's own packages for Linux in the place of those for Windows, and the
# build as a shell script with the same six steps (claw/languages.py, buildScript). Google's programs name a loader that
# NixOS does not have in that place, so they are started through the one VisionClaw's own Python has.

import os
import shlex

from ..claw import host
from . import archives

# As https://dl.google.com/android/repository/repository2-3.xml gave it on 2026-12-31.
BUILD_TOOLS = {"id": "build-tools", "name": "Android's build tools 36", "file": "build-tools_r36_linux.zip", "size": 63737259, "sha1": "b0b6376977657e8ad9b969bacf4093601da2c6fb", "holds": "aapt2"}
SCRIPT = "build.sh"


def said(text):
	"""What Goose is told of such an app, with the script of this system."""
	return text.replace(".\\build.cmd", "sh build.sh").replace("build.cmd", SCRIPT).replace("build\\app.apk", "build/app.apk")


def script(java, jar, tools, least, api):
	"""The build as a shell script: a fixed text with the places plain code found. Each step is said, and the first that fails ends it."""
	python = host.program("python3")
	loader = archives.loader(os.path.realpath(python)) if python else ""
	start = (f"{shlex.quote(loader)} --library-path \"$TOOLS/lib64:\"{shlex.quote(os.path.dirname(loader))} " if loader else "") + "\"$TOOLS/$name\" \"$@\""
	return "\n".join((
		"#!/bin/sh", "# Written by VisionClaw. It builds this Android app without Gradle and without the internet.", 'cd "$(dirname "$0")" || exit 1',
		f"JAVA={shlex.quote(java)}", f"PLATFORM={shlex.quote(jar)}", f"TOOLS={shlex.quote(tools)}",
		'failed() { echo "The build stopped at this step."; exit 1; }', f"google() {{ name=$1; shift; {start}; }}",
		"rm -rf build && mkdir -p build/gen build/classes || failed",
		'echo "Step 1 of 6: the resources."', "google aapt2 compile --dir res -o build/res.zip || failed",
		f'google aapt2 link -I "$PLATFORM" --manifest AndroidManifest.xml --java build/gen --min-sdk-version {least} --target-sdk-version {api} -o build/raw.apk build/res.zip || failed',
		'echo "Step 2 of 6: the Java files."', "find src build/gen -name '*.java' | sed 's/.*/\"&\"/' > build/sources.txt",
		'"$JAVA/javac" -encoding UTF-8 -source 17 -target 17 -Xlint:-options -classpath "$PLATFORM" -d build/classes @build/sources.txt || failed',
		'echo "Step 3 of 6: the code for the phone."', '"$JAVA/jar" cf build/classes.jar -C build/classes . || failed',
		f'"$JAVA/java" -cp "$TOOLS/lib/d8.jar" com.android.tools.r8.D8 --lib "$PLATFORM" --min-api {least} --output build build/classes.jar || failed',
		'echo "Step 4 of 6: put together."', '"$JAVA/jar" uf build/raw.apk -C build classes.dex || failed', "google zipalign -f 4 build/raw.apk build/aligned.apk || failed",
		'echo "Step 5 of 6: a key of its own for trying it, made once."',
		'[ -f debug.keystore ] || "$JAVA/keytool" -genkeypair -keystore debug.keystore -storepass android -keypass android -alias debug -keyalg RSA -keysize 2048 -validity 10000 -dname CN=Debug || failed',
		'echo "Step 6 of 6: signed."', '"$JAVA/java" -jar "$TOOLS/lib/apksigner.jar" sign --ks debug.keystore --ks-pass pass:android --out build/app.apk build/aligned.apk || failed',
		"rm -f build/raw.apk build/aligned.apk", 'echo "Built: build/app.apk"', ""))
