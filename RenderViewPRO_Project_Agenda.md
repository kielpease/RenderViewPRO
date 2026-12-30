# RenderView PRO Project Agenda

Status updated December 29, 2026. Approved baseline: **0.0.82**, M5 reviewed and closed. Target is Blender 5.2.5 LTS on Windows first; engine and platform claims remain limited to recorded checks.

## Current direction

- RenderView PRO owns rendering and settings functionality. BlenderToolbar is optional launch integration.
- M0–M5 are complete for the currently approved product scope. Render Info, Pixel Inspector, region tools, and Live EEVEE Preview are accepted.
- Custom compositor pass capture is out of scope. Existing unverified engine/platform limitations are recorded in the handoff and release notes, not treated as new feature requests.
- Keep the approved `stable/renderview_pro-0.0.82.zip` and checksum untouched during M6 development.

## Milestones

| Milestone | Scope | State |
|---|---|---|
| M0–M4 | Foundation, viewer, image tools, slots/comparison, render regions and pass capture | Complete in approved baseline |
| M5 | Levels, histogram, linked A/B preview and Save Displayed | Reviewed and approved; 0.0.82 stable |
| M6 | Production beta: export formats, kept-pass persistence, reliability and distribution validation | Active |
| M7 | Animation sequences and timeline; independent A/B Levels recipes remain deferred here | Future |
| M8 | Optional enhancements, including layered PSD export and editable Levels recipe persistence/metadata | Future, optional |

## M6 — Production beta

### Task 1 — Image format support (in progress)

Support PNG, OpenEXR, JPEG/JPG, WebP and TIFF/TIF consistently in Open, Open into Slot, Save Original/Save As and Save Displayed. Keep matching source files byte-for-byte for Save Original; transcode only when the chosen output format differs. Preserve overwrite confirmation, cancel behavior and protected-source safeguards.

Initial output policy: PNG 16-bit RGBA, TIFF 16-bit RGBA, OpenEXR 32-bit float RGBA, JPEG 8-bit RGB (alpha discarded), and WebP 8-bit RGBA. Verify encoded bit depth, color/alpha behavior, suffix aliases, round trips, and actual Windows and Blender picker behavior. JPEG quality and WebP encoding controls are follow-up decisions within this task.

Blender 5.2.5 LTS API discovery confirmed the encoders and format/depth options above. Render saves now default to the `.blend` project filename, falling back to the scene name for unsaved projects; imported images retain their source-based name. Encoder, Save Displayed, Blender File View filter, save-name, and package smoke checks pass. Native Windows picker interaction, JPEG/WebP quality controls, and owner review remain open. This work is local development, not released or owner-approved.

### Task 2 — Kept render pass persistence (in progress)

Initial implementation stores captured auxiliary pass EXRs and a versioned manifest beside the kept Combined image, restores the pass menu when selecting that slot, and leaves Combined usable if pass data is missing or corrupt. Cycles and EEVEE integration checks plus a two-process Blender restart round trip pass; slot transaction tests cover partial-write rollback and unsaved-to-project migration. Capacity replacement now verifies the incoming pass bundle, index replacement, and recovery retention of the displaced assets. A synthetic fixture measured 26,511 bytes for eight visible slots plus one displaced slot; this is a mechanics check, not a representative render-size estimate. Because replacement/removal retains assets, repeated use can grow disk usage without a bound. Define a safe recovery cleanup policy and review real pass sizes before closing the task. Owner review remains open. A pass-sidecar failure must not invalidate Combined or the slot index.

### Production validation and packaging

- Check large images and EXRs, bounded cache/memory behavior, multi-scene switching, restart, and save/load failure recovery.
- Recheck the reported intermittent black line above the detached toolbar on Windows.
- Validate Cycles and EEVEE; probe V-Ray capabilities and label unsupported controls clearly. macOS/Linux and advanced engine cases remain unverified until tested.
- Verify monitor/DPI/window restoration where supported, clean install/disable/uninstall, rollback, documentation, screenshots and release notes.
- Build development archives only under `dist/`. Do not replace the approved stable ZIP without a separate stable/release authorization.

## M7 — Animation and frame ranges (future)

- Add a frame timeline, range/FPS controls, scrubbing, playback/step, and rendered/missing/partial indicators.
- Define still/sequence slot behavior, bounded caching, sequence Keep, missing-frame behavior, and comparison across revisions.
- Consider independent A/B Levels recipes, deferred by owner direction alongside frame-range work. Linked A/B remains the default.

## M8 — Optional enhancements

- **Layered PSD export (optional):** export a multipass render as a PSD with named pass layers where the available pass data and PSD encoder permit it. Keep multilayer OpenEXR as the full-fidelity interchange/master format. Validate layer naming/order, visibility, dimensions, bit depth, alpha, data-pass interpretation, and round-trip behavior before promising supported passes. PSD export is an optional convenience and is not required for M6 or core release readiness.
- **Levels recipe persistence and metadata (optional):** save/restore editable settings beside kept originals; optionally embed metadata where supported or write a companion `.levels.json` with image/revision ID, scene/frame/pass, recipe, formula/version, color spaces, view settings and export details. Save Displayed continues to bake pixels; it does not itself preserve an editable recipe.
- Reconsider Follow Mouse or other advanced integrations only after confirming a useful supported engine workflow.

## Acceptance and handoff

For each M6 task, provide the exact development build, concise test steps, validation evidence and known limits. Owner approval is required before replacing stable artifacts. Keep `docs/agents/repository-handoff.md` aligned with milestone state and test evidence.
