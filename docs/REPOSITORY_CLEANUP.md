# Stable repository cleanup — 2026-12-17

The owner requested publishing the saved project updates and keeping stable
installers current. The existing accepted `renderview_pro-0.0.69.zip` is retained,
with a stable README and SHA256 checksum. Its extension manifest validates on
Blender 5.2.5 LTS. Toolbar coexistence and frame-buffer launch checks passed with
the current 0.0.69 source.

Generated render stores under `RenderViewPRO/` and `tests/RenderViewPRO/`, named
local render outputs, and `.blend1` backup files are removed from Git tracking
and ignored. Original local user scenes and render stores are preserved; this
cleanup does not rewrite remote Git history or remove the canonical test scenes.
Earlier local commits are retained in the published history.
