# RenderView PRO 0.0.88

Owner-approved December 30, 2026 after review of the exact test ZIP. Current scope
is Cycles and EEVEE. Install through Blender Preferences > Install from Disk.
The declared minimum is Blender 5.2.0; automated checks used Windows Blender
5.2.5 LTS (5f2fd03c4701), not every declared compatible build.

Changes since 0.0.82:
- PNG/TIFF 16-bit RGBA, EXR 32-bit float RGBA, JPEG 8-bit RGB and WebP 8-bit RGBA
  across imports and exports; JPEG quality and WebP lossless/lossy preferences.
- Kept auxiliary passes survive restart, with Combined fallback and confirmed
  managed-only recovery cleanup protecting active/previous/loaded assets.
- Bounded UHD Levels preview retention, preserved originals and linked A/B/wipe.
- Paired viewer/Settings activation, simplified region icon, bottom render-only
  progress and anchored, togglable Open/Save options.
- Shared Render Settings/viewer save folders; legacy install-temp correction;
  editable unsaved Images/Slots folders under the system temp directory.

Kept slots in unsaved projects remain temporary until the blend is saved. Existing
saved libraries are not moved automatically. Save Displayed bakes pixels; recipes
remain session-only. M7 sequences/independent A/B and optional M8 setup/recipes/PSD
work remain deferred.

Validation: actual Cycles/EEVEE region renders, Levels/A-B/wipe/export references,
file/path/source safety, kept-pass restart/migration/cleanup, UHD memory/latency
fixture and exact-ZIP install/enable/uninstall. Detailed evidence is recorded in
the source handoff; no production profiles were modified.

Known limits: native Cancel X click automation did not confirm cancellation;
specific physical Cancel coverage was not separately recorded. Other platforms,
monitor/DPI combinations, unusual OCIO/HDR-display behavior and advanced Live EEVEE
focus/undo/load/scenes remain unverified. Live Preview has opaque window-sized
8-bit exit capture and no Render Result passes. Fixture performance is not a
general guarantee. Owner approval does not expand these claims.

SHA-256: 938ae29bf41e153f2026dbcb73784c580037c4fac20de15ae5b5f93fba192c80
Release destinations: RenderViewPRO and BlenderStudioSetup versioned assets.
Earlier published versions remain available for rollback. No archive rebuild.

Published source: https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.88
Published central: https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.88
Source revision/tag: 31497c1fc219aefb575882b4e22b36bc4555b73b / v0.0.88
Central catalog revision: 8ca1b31a5f02c8e9e373a7154b70ff4d34191bc5
Both public ZIP/checksum downloads and the catalog were verified.
