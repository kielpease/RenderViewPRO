# Repository instructions

- Follow RenderViewPRO_Project_Agenda.md and work within the milestone the user authorizes.
- Verify Blender API behavior on the installed build before treating features as supported.
- Keep native render shortcuts intact while default-viewer substitution is unverified.
- Use disposable factory-startup scenes for integration tests and record the tested engine and Blender build.
- Build local test archives with Blender's extension CLI. Keep generated archives and logs under dist/.
- Keep only the user-approved ZIP in the stable directory. The approved version is 0.0.69. Leave the stable directory untouched unless the user explicitly authorizes a replacement.
- Launch Blender builds and test processes from dist/ using absolute source and test paths. Blender on Windows can leave stray thumbnail directories in its working directory.

## Development checkpoint — December 21, 2026

- Current development version is 0.0.73: imported 0.0.71 Render Settings, Properties-window footer, and Live EEVEE Play/Pause prototype.
- The user has not approved 0.0.73 for stable. Continue development and validation before requesting release approval; stable remains 0.0.69.
- Resume Live EEVEE work before M5. Toolbar Viewport Focus compatibility, undo/load transitions, advanced scene features and performance remain unverified.
- Disposable Blender 5.2.5 LTS (`5f2fd03c4701`) validation passed live material/light/object changes, frozen Pause and Space resume, camera selection, preserved source Cycles engine, image/slot/zoom round trips, save/close cleanup, and ZIP installation/uninstallation. See the agenda, changelog and `tests/ui_live_preview.py`.
