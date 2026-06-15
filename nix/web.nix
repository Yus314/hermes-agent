# nix/web.nix — STUB (headless overlay): skip the broken vite/tsc build.
{ pkgs, hermesNpmLib, ... }:
pkgs.runCommand "hermes-web-stub" { } ''
  mkdir -p $out
  printf '<!doctype html><title>Hermes</title><body>Web dashboard not built (headless build).</body>' > $out/index.html
''
