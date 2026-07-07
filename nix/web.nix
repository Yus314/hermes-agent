# nix/web.nix — Hermes Web Dashboard (Vite/React) frontend build
{ pkgs, hermesNpmLib, ... }:
let
  npm = hermesNpmLib.mkNpmPassthru { folder = "web"; attr = "web"; pname = "hermes-web"; };

  packageJson = builtins.fromJSON (builtins.readFile (npm.src + "/web/package.json"));
  version = packageJson.version;
in
pkgs.buildNpmPackage (npm // {
  pname = "hermes-web";
  inherit version;

  doCheck = false;

  # Preserve the authoring lockfile before npmConfigHook applies its cache
  # fixups.  npm 11 + workspace lockfiles can otherwise no-op successfully
  # in this buildNpmPackage hook path, leaving no node_modules for Vite/TS.
  prePatch = ''
    cp package-lock.json package-lock.hermes-web-source.json
  '';

  # The workspace root package has almost no build-time tooling of its own;
  # TypeScript/Vite live in workspace devDependencies.  Ask npmConfigHook to
  # install workspace dev dependencies so web/ has the toolchain it builds with.
  npmInstallFlags = [
    "--workspaces"
    "--include=dev"
  ];

  buildPhase = ''
    # Re-run the workspace install from the original lockfile against the
    # offline cache.  This is intentionally in buildPhase because the generic
    # hook may complete without materializing node_modules for workspaces.
    cp package-lock.hermes-web-source.json package-lock.json
    unset NIX_NODEJS_BUILDNPMPACKAGE
    ${pkgs.nodejs_24}/bin/npm ci --ignore-scripts --workspaces --include=dev --offline

    # Build from web/ so vite.config.ts and tsconfig resolve correctly.
    cd web
    ${pkgs.nodejs_24}/bin/node node_modules/typescript/bin/tsc -b
    # outDir in vite.config.ts points to ../hermes_cli/web_dist for the
    # monorepo layout.  Override with --outDir dist for the nix build. Vite is
    # hoisted to the workspace root by npm.
    ${pkgs.nodejs_24}/bin/node ../node_modules/vite/bin/vite.js build --outDir dist

    # Return to source root so installPhase paths are correct.
    cd ..
  '';

  installPhase = ''
    runHook preInstall
    # vite writes to web/dist/ (we cd'd there, overrode outDir, then cd'd back).
    cp -r web/dist $out
    runHook postInstall
  '';
})
