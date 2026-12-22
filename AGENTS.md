# Repository instructions

- Follow RenderViewPRO_Project_Agenda.md and work within the milestone the user authorizes.
- Verify Blender API behavior on the installed build before treating features as supported.
- Keep native render shortcuts intact while default-viewer substitution is unverified.
- Use disposable factory-startup scenes for integration tests and record the tested engine and Blender build.
- Build local test archives with Blender's extension CLI. Keep generated archives and logs under dist/.
- Keep only the user-approved ZIP in the stable directory. The owner-approved version is 0.0.73. Leave stable untouched unless the user explicitly authorizes a replacement.
- Launch Blender builds and test processes from dist/ using absolute source and test paths. Blender on Windows can leave stray thumbnail directories in its working directory.

## Stable checkpoint — December 22, 2026

- Version 0.0.73 is owner-approved stable. Keep the stable directory to its one approved ZIP and matching SHA-256 file.
- Blender 5.2.5 LTS (`5f2fd03c4701`) checks include independent Render Settings, pass refresh from both render entry points, Cycles Cryptomatte Object/Material capture, EEVEE pass refresh, per-scene viewer sizing, live EEVEE updates, and ZIP install/uninstall.
- Live preview Toolbar Viewport Focus compatibility, undo/load transitions, advanced scene features, macOS/Linux and V-Ray remain unverified; preserve these as known limitations rather than broadening compatibility claims.
- The development and stable package are built with `scripts/build.ps1`; generated test builds/logs stay in ignored `dist/`. Never include local scene files or runtime output in the release ZIP.
