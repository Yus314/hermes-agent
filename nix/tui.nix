# nix/tui.nix — STUB (headless overlay): skip the broken npm/esbuild build.
{ pkgs, hermesNpmLib, ... }:
let
  npm = hermesNpmLib.mkNpmPassthru { folder = "ui-tui"; attr = "tui"; pname = "hermes-tui"; };
  packageJson = builtins.fromJSON (builtins.readFile (npm.src + "/ui-tui/package.json"));
  version = packageJson.version;
in
pkgs.runCommand "hermes-tui-${version}" { } ''
  mkdir -p $out/lib/hermes-tui/dist
  echo "console.error('hermes TUI not built in this headless build; use the gateway / non-TUI commands.'); process.exit(1);" > $out/lib/hermes-tui/dist/entry.js
  printf '{"type":"module","name":"hermes-tui","version":"%s"}' "${version}" > $out/lib/hermes-tui/package.json
''
