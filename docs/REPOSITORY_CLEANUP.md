# Stable repository cleanup — 2026-12-22

The owner approved RenderView PRO 0.0.73 as stable. `stable/` contains only
`renderview_pro-0.0.73.zip`, its SHA-256 checksum, and release instructions.
The ZIP is built with Blender's extension CLI and passes install/enable/uninstall
validation on Blender 5.2.5 LTS. The ignored `dist/` directory contains only the
current build and release validation results after cleanup.

Generated render stores under `RenderViewPRO/` and `tests/RenderViewPRO/`, named
local render outputs, and `.blend1` backup files are removed from Git tracking
and ignored. Original local user scenes and render stores are preserved; this
cleanup does not rewrite remote Git history or remove the canonical test scenes.
BlenderStudioSetup staging and catalog publication is separate. Its release policy
requires an immutable versioned GitHub Release asset before its stable manifest
can be updated.

See [BlenderStudioSetup release handoff](blender-studio-setup-release.md) for the
exact staging files and remaining catalog publication steps.
