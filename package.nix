# VisionClaw for Linda, the screen reader of Sona Linux (NixOS), which is
# NVDA's own source brought to Linux.
#
#   share/linda/addons/visionClaw   the add-on, as Linda wants it
#   bin/visionclaw-linda-setup      puts it into the add-ons of the user who
#                                   runs it, updates it, or takes it out
#
# The add-on brings no programs for Windows. Its engine is llama.cpp's
# server from nixpkgs, built with Vulkan, so that it uses the graphics chip
# where there is one; the models are downloaded by the user, after a
# question, into ~/.local/share/visionclaw.
#
#   pkgs.callPackage ./package.nix { }
{
  lib,
  stdenv,
  stdenvNoCC,
  fetchFromGitHub,
  python3,
  runCommand,
  writeText,
  makeDesktopItem,
  makeWrapper,
  llama-cpp-vulkan,
  alsa-lib,
  at-spi2-core,
  bash,
  coreutils,
  dbus,
  ffmpeg-headless,
  gdk-pixbuf,
  git,
  glib,
  glslang,
  gnused,
  gobject-introspection-unwrapped,
  graphene,
  gsettings-desktop-schemas,
  gtk3,
  gtk4,
  harfbuzz,
  hunspell,
  libglvnd,
  libpulseaudio,
  libx11,
  libxcursor,
  libxext,
  libxi,
  libxkbcommon,
  libxrandr,
  pango,
  poppler-utils,
  pulseaudio,
  vulkan-headers,
  vulkan-loader,
  wireplumber,
  wl-clipboard,
  xclip,
  xdg-utils,
  xvfb,
  zlib,
}:

let
  # Janas-LLM, the second engine a model can run in where the user chooses it.
  # Of all it builds, VisionClaw uses three programs: the server, the check of
  # the graphics chip, and the one that says whether it can open a model.
  janas = stdenv.mkDerivation (finalAttrs: {
    pname = "janas-llm";
    version = "2026.12.28";
    src = fetchFromGitHub {
      owner = "prabanta-dev";
      repo = "janas";
      tag = "v${finalAttrs.version}";
      hash = "sha256-wNWVv/x1nyZBb6JTYkWwJ+PTGTulSDd04rJmcqQ3cr4=";
    };
    nativeBuildInputs = [
      glslang
      makeWrapper
    ];
    buildInputs = [ vulkan-headers ];
    postPatch = ''
      patchShebangs build.sh
      substituteInPlace build.sh \
        --replace-fail '-Wall -Wextra -Werror -pthread' '-Wall -Wextra -pthread' \
        --replace-fail 'VERSION="$(git describe --tags --always --dirty 2>/dev/null || echo unknown)"' 'VERSION=v${finalAttrs.version}'
    '';
    dontConfigure = true;
    buildPhase = ''
      runHook preBuild
      ./build.sh | tee build.log
      if grep 'without GPU support' build.log; then exit 1; fi
      runHook postBuild
    '';
    installPhase = ''
      runHook preInstall
      for name in janas-server vkcheck jns_check; do
        install -Dm755 bin/*-linux/$name $out/bin/$name
        wrapProgram $out/bin/$name --prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath [ vulkan-loader ]}
      done
      install -Dm644 LICENSE $out/share/licenses/janas-llm/LICENSE
      runHook postInstall
    '';
    meta = {
      description = "Engine that runs large mixture-of-experts language models from an SSD";
      homepage = "https://github.com/prabanta-dev/janas";
      license = lib.licenses.gpl3Plus;
      platforms = [ "x86_64-linux" ];
      mainProgram = "janas-server";
    };
  });
  # The Python that runs the programs Goose writes for the user: with GTK, whose
  # windows a screen reader reads. It also runs VisionClaw's own helpers.
  windowPython = python3.withPackages (packages: [
    packages.pygobject3
    packages.xlib
  ]);
  windowEnvironment = {
    GI_TYPELIB_PATH = lib.makeSearchPathOutput "out" "lib/girepository-1.0" [
      at-spi2-core
      gdk-pixbuf
      glib
      gobject-introspection-unwrapped
      graphene
      gtk3
      gtk4
      harfbuzz
      pango
    ];
    XDG_DATA_DIRS = lib.concatMapStringsSep ":" (package: "${package}/share/gsettings-schemas/${package.name}") [
      gsettings-desktop-schemas
      gtk3
      gtk4
    ];
  };
  programPython = runCommand "visionclaw-program-python" { nativeBuildInputs = [ makeWrapper ]; } ''
    makeWrapper ${windowPython}/bin/python3 $out/bin/python3 ${
      lib.concatStringsSep " " (lib.mapAttrsToList (name: value: "--prefix ${name} : ${value}") windowEnvironment)
    }
    ln -s python3 $out/bin/python
  '';
  # For what pip brings: the libraries with machine code look for these where
  # NixOS has nothing (onlinux/pyenv.py).
  pythonFacts = {
    path = "${programPython}/bin/python3";
    base = lib.getExe python3;
    sites = [ "${windowPython}/${python3.sitePackages}" ];
    environment = windowEnvironment;
    libraries = lib.mapAttrsToList (name: package: "${lib.getLib package}/lib/${name}") {
      "libGL.so.1" = libglvnd;
      "libX11.so.6" = libx11;
      "libXcursor.so.1" = libxcursor;
      "libXext.so.6" = libxext;
      "libXi.so.6" = libxi;
      "libXrandr.so.2" = libxrandr;
      "libasound.so.2" = alsa-lib;
      "libpulse.so.0" = libpulseaudio;
      "libstdc++.so.6" = stdenv.cc.cc;
      "libxkbcommon.so.0" = libxkbcommon;
      "libz.so.1" = zlib;
    };
  };
  # What VisionClaw calls, by the name it asks for (claw/host.py, program).
  programs = {
    Xvfb = lib.getExe' xvfb "Xvfb";
    at-spi2-registryd = "${at-spi2-core}/libexec/at-spi2-registryd";
    bash = lib.getExe bash;
    dbus-daemon = lib.getExe' dbus "dbus-daemon";
    ffmpeg = lib.getExe' ffmpeg-headless "ffmpeg";
    ffprobe = lib.getExe' ffmpeg-headless "ffprobe";
    gio = lib.getExe' glib "gio";
    git = lib.getExe git;
    hunspell = lib.getExe' (hunspell.withDicts (dicts: [
      dicts.en_US
      dicts.en_GB-ise
    ])) "hunspell";
    pactl = lib.getExe' pulseaudio "pactl";
    parec = lib.getExe' pulseaudio "parec";
    pdftoppm = lib.getExe' poppler-utils "pdftoppm";
    python3 = lib.getExe python3;
    wl-paste = lib.getExe' wl-clipboard "wl-paste";
    wpctl = lib.getExe' wireplumber "wpctl";
    xclip = lib.getExe xclip;
    xdg-open = lib.getExe' xdg-utils "xdg-open";
  };
  version = lib.removePrefix "version = " (
    lib.findFirst (lib.hasPrefix "version = ") (throw "addon/manifest.ini names no version") (
      lib.splitString "\n" (builtins.readFile ./addon/manifest.ini)
    )
  );
  setupItem = makeDesktopItem {
    name = "visionclaw-linda-setup";
    desktopName = "VisionClaw for Linda: install or update";
    comment = "Puts the add-on VisionClaw into the screen reader Linda";
    exec = "visionclaw-linda-setup --wait";
    terminal = true;
    categories = [
      "Utility"
      "Accessibility"
    ];
  };
in
stdenvNoCC.mkDerivation {
  pname = "visionclaw-linda";
  inherit version;

  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [
      ./LICENSE
      ./linux
      (lib.fileset.difference ./addon (
        lib.fileset.unions [
          ./addon/engine
          ./addon/appModules
          (lib.fileset.maybeMissing ./addon/native)
          (lib.fileset.maybeMissing ./addon/data)
        ]
      ))
    ];
  };

  nativeBuildInputs = [ python3 ];

  dontConfigure = true;
  dontBuild = true;
  # The add-on is data to be copied into the user's folder as it is.
  dontPatchShebangs = true;

  installPhase = ''
    runHook preInstall
    export HOME=$TMPDIR
    addon=$out/share/linda/addons/visionClaw
    mkdir -p $out/share/linda/addons $out/bin
    python3 linux/make_addon.py $addon --package Nix \
      --engine ${lib.getExe' llama-cpp-vulkan "llama-server"} \
      --janas ${janas}/bin \
      --program-python ${writeText "program-python.json" (builtins.toJSON pythonFacts)} \
      ${lib.concatStringsSep " " (lib.mapAttrsToList (name: path: "--program ${name}=${path}") programs)}
    install -m755 linux/visionclaw-linda-setup.sh $out/bin/visionclaw-linda-setup
    substituteInPlace $out/bin/visionclaw-linda-setup \
      --replace-fail '#!/usr/bin/env bash' '#!${lib.getExe bash}' \
      --replace-fail 'set -euo pipefail' 'set -euo pipefail
    PATH=${
      lib.makeBinPath [
        coreutils
        gnused
      ]
    }:$PATH' \
      --replace-fail '@addon@' "$addon" \
      --replace-fail '@version@' '${version}' \
      --replace-fail '@out@' "$out"
    mkdir -p $out/share/applications
    cp ${setupItem}/share/applications/*.desktop $out/share/applications/
    runHook postInstall
  '';

  doInstallCheck = true;
  installCheckPhase = ''
    runHook preInstallCheck
    addon=$out/share/linda/addons/visionClaw
    grep -qx 'platforms = windows, linux' $addon/manifest.ini
    ${programs.hunspell} -D < /dev/null 2>&1 | tee dictionaries
    grep -q '/en_US$' dictionaries
    grep -q '/en_GB$' dictionaries
    # Installed twice and removed, as a user of the package does it.
    export HOME=$TMPDIR/home
    mkdir -p $HOME
    $out/bin/visionclaw-linda-setup
    cmp $addon/manifest.ini $HOME/.config/linda/addons/visionClaw/manifest.ini
    $out/bin/visionclaw-linda-setup | grep 'again'
    $out/bin/visionclaw-linda-setup --remove
    test ! -e $HOME/.config/linda/addons/visionClaw
    runHook postInstallCheck
  '';

  # What the tests of the programs Goose writes and of the native helpers need of
  # it (linux/tests/test_programs.py, test_helpers.py), without the engines.
  passthru.paths = writeText "linux-paths.json" (
    builtins.toJSON {
      looker = {
        sha256 = builtins.hashFile "sha256" ./addon/globalPlugins/visionClaw/onlinux/looker.py;
        size = builtins.stringLength (
          builtins.readFile ./addon/globalPlugins/visionClaw/onlinux/looker.py
        );
      };
      package = "Nix";
      inherit programs;
      programPython = pythonFacts;
    }
  );

  meta = {
    description = "Add-on for the screen reader Linda that carries out plain-language requests with AI models on your own computer";
    homepage = "https://github.com/joshknnd1982/visionclaw";
    license = lib.licenses.gpl2Plus;
    platforms = [ "x86_64-linux" ];
    mainProgram = "visionclaw-linda-setup";
  };
}
