# nix/tui.nix — Hermes TUI (Ink/React) compiled with tsc and bundled
{ pkgs, hermesNpmLib, ... }:
let
  npm = hermesNpmLib.mkNpmPassthru { folder = "ui-tui"; attr = "tui"; pname = "hermes-tui"; };

  packageJson = builtins.fromJSON (builtins.readFile (npm.src + "/ui-tui/package.json"));
  version = packageJson.version;
in
pkgs.buildNpmPackage (npm // {
  pname = "hermes-tui";
  inherit version;

  doCheck = false;

  # Preserve the source lockfile before npmConfigHook cache fixups; with the
  # current Node 22 npm in nixpkgs the hook can no-op for workspaces, leaving no
  # node_modules for workspace-local build tools like esbuild.
  prePatch = ''
    cp package-lock.json package-lock.hermes-tui-source.json
  '';

  npmInstallFlags = [
    "--workspaces"
    "--include=dev"
  ];

  buildPhase = ''
    # esbuild bundles everything.  Re-materialize workspace deps with a working
    # npm before running the TUI build script.
    cp package-lock.hermes-tui-source.json package-lock.json
    unset NIX_NODEJS_BUILDNPMPACKAGE
    ${pkgs.nodejs_24}/bin/npm ci --ignore-scripts --workspaces --include=dev --offline
    ${pkgs.nodejs_24}/bin/node ui-tui/scripts/build.mjs
  '';

  installPhase = ''
    runHook preInstall

    mkdir -p $out/lib/hermes-tui
    # esbuild writes to ui-tui/dist/ from the source root (no cd).
    cp -r ui-tui/dist $out/lib/hermes-tui/dist

    # package.json kept for "type": "module" resolution on `node dist/entry.js`.
    cp ui-tui/package.json $out/lib/hermes-tui/

    runHook postInstall
  '';
})
