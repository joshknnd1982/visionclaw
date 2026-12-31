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
  stdenvNoCC,
  python3,
  makeDesktopItem,
  llama-cpp-vulkan,
  bash,
  coreutils,
  ffmpeg-headless,
  git,
  glib,
  gnused,
  hunspell,
  poppler-utils,
  pulseaudio,
  wireplumber,
  wl-clipboard,
  xclip,
  xdg-utils,
}:

let
  # What VisionClaw calls, by the name it asks for (claw/host.py, program).
  programs = {
    bash = lib.getExe bash;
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

  meta = {
    description = "Add-on for the screen reader Linda that carries out plain-language requests with AI models on your own computer";
    homepage = "https://github.com/joshknnd1982/visionclaw";
    license = lib.licenses.gpl2Plus;
    platforms = [ "x86_64-linux" ];
    mainProgram = "visionclaw-linda-setup";
  };
}
