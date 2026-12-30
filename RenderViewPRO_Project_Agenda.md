# RenderView PRO Project Agenda

Status updated December 30, 2026. Approved baseline: **0.0.88**, M6 reviewed and closed. Target is Blender 5.2.5 LTS on Windows first; engine and platform claims remain limited to recorded checks.

## Current direction

- RenderView PRO owns rendering and settings functionality. BlenderToolbar is optional launch integration.
- M0–M6 are complete for the currently approved product scope. Render Info, Pixel Inspector, region tools, and Live EEVEE Preview are accepted.
- Custom compositor pass capture is out of scope. Existing unverified engine/platform limitations are recorded in the handoff and release notes, not treated as new feature requests.
- Keep only the approved `stable/renderview_pro-0.0.88.zip` and checksum in stable during future development.
- Rendering scope is Cycles and EEVEE only. Other render-engine development is outside the current agenda.

## Milestones

| Milestone | Scope | State |
|---|---|---|
| M0–M4 | Foundation, viewer, image tools, slots/comparison, render regions and pass capture | Complete in approved baseline |
| M5 | Levels, histogram, linked A/B preview and Save Displayed | Reviewed and approved; 0.0.82 stable |
| M6 | Production beta: export formats, kept-pass persistence, reliability and distribution validation | Complete; approved stable 0.0.88 |
| M7 | Animation sequences and timeline; independent A/B Levels recipes remain deferred here | Future |
| M8 | Optional enhancements, including layered PSD export and editable Levels recipe persistence/metadata | Future, optional |

## M6 — Production beta

### Task 1 — Image format support (complete; owner approved 0.0.88)

Support PNG, OpenEXR, JPEG/JPG, WebP and TIFF/TIF consistently in Open, Open into Slot, Save Original/Save As and Save Displayed. Keep matching source files byte-for-byte for Save Original; transcode only when the chosen output format differs. Preserve overwrite confirmation, cancel behavior and protected-source safeguards.

Initial output policy: PNG 16-bit RGBA, TIFF 16-bit RGBA, OpenEXR 32-bit float RGBA, JPEG 8-bit RGB (alpha discarded), and WebP 8-bit RGBA. Verify encoded bit depth, color/alpha behavior, suffix aliases, round trips, and actual Windows and Blender picker behavior. Add-on preferences provide JPEG quality (default 95), WebP lossless (default on), and lossy WebP quality (default 90). These apply to both save dialog routes; same-format Save Original still copies bytes unchanged.

Blender 5.2.5 LTS API discovery confirmed the encoders and format/depth options above. Render saves now default to the `.blend` project filename, falling back to the scene name for unsaved projects; imported images retain their source-based name. Encoder, Save Displayed, Blender File View filter, save-name, and package smoke checks pass. Actual native Windows Save dialogs for all five formats, Open accept/cancel and overwrite accept/reject passed with an isolated-process driver. JPEG quality and WebP lossy/lossless encoder checks passed. Owner reviewed 0.0.88 and authorized stable promotion and release on December 30, 2026.

### Task 2 — Kept render pass persistence (complete; owner approved 0.0.88)

Initial implementation stores captured auxiliary pass EXRs and a versioned manifest beside the kept Combined image, restores the pass menu when selecting that slot, and leaves Combined usable if pass data is missing or corrupt. Cycles and EEVEE integration checks plus a two-process Blender restart round trip pass; slot transaction tests cover partial-write rollback and unsaved-to-project migration. Capacity replacement now verifies the incoming pass bundle, index replacement, and recovery retention of the displaced assets. A synthetic fixture measured 26,511 bytes for eight visible slots plus one displaced slot; this is a mechanics check, not a representative render-size estimate. Recovery cleanup is now explicit and confirmed: preserve current and previous-index references plus loaded image bundles, preview reclaimable space, and delete only older canonical managed assets. Unknown files, links/junctions, and mixed-content folders are skipped; invalid indices or stale confirmation tokens block deletion. Cleanup is manual, so disk use can still grow until it is run. Actual 1920x1080 EEVEE factory-Cube capture measured 2,464,957 total bytes, including 1,778,972 bytes of auxiliary EXRs; this is not a production-scene estimate. Owner approved 0.0.88 on December 30, 2026. A pass-sidecar failure must not invalidate Combined or the slot index.

### Production validation and packaging

- [x] 3840x2160 EXR live Levels test: three edits measured 0.524/0.510/0.508 s. Fixed stale preview retention caused by native user counts without actual references; preserve visible/hidden image-editor spaces, real datablock users and explicit fake users. Owned previews and histogram samples clear after teardown. Peak process working set was 1,382.7 MiB; hardware/content dependent, GPU VRAM not measured.
- [x] Pass-sidecar transactions, migration failure/retry, two-process restart, and actual Cycles/EEVEE pass capture/kept selection passed. Cleanup safety and dialog cancel/confirm checks passed.
- [x] Render-window launch/reuse/reopen, saved size/zoom and per-scene restoration passed at the current Windows display configuration. Other monitor/DPI combinations still require owner review.
- [x] Client-header hover screenshots showed no newly appearing full-width dark row. Native OS title-frame decorations are not covered; watch the intermittent line during owner review.
- [x] Native Windows dialogs and Blender Open filters, full-format Save Displayed, JPEG/WebP modes and original/slot safeguards passed on Blender 5.2.5 LTS.
- [x] Exact approved 0.0.88 ZIP built and validated with Blender's extension CLI; exact-ZIP install/enable/uninstall passed in a disposable Blender 5.2.5 LTS profile.
- [x] Owner approved the exact 0.0.88 test ZIP and authorized #STABLE/#RELEASE on December 30, 2026.
- macOS/Linux and unusual/advanced configurations remain unverified limitations, not new feature scope. No production profile/plugin was loaded for testing.

## M7 — Animation and frame ranges (future)

- Add a frame timeline, range/FPS controls, scrubbing, playback/step, and rendered/missing/partial indicators.
- Define still/sequence slot behavior, bounded caching, sequence Keep, missing-frame behavior, and comparison across revisions.
- Consider independent A/B Levels recipes, deferred by owner direction alongside frame-range work. Linked A/B remains the default.

## M8 — Optional enhancements

- **Layered PSD export (optional):** export a multipass render as a PSD with named pass layers where the available pass data and PSD encoder permit it. Keep multilayer OpenEXR as the full-fidelity interchange/master format. Validate layer naming/order, visibility, dimensions, bit depth, alpha, data-pass interpretation, and round-trip behavior before promising supported passes. PSD export is an optional convenience and is not required for M6 or core release readiness.
- **Levels recipe persistence and metadata (optional):** save/restore editable settings beside kept originals; optionally embed metadata where supported or write a companion `.levels.json` with image/revision ID, scene/frame/pass, recipe, formula/version, color spaces, view settings and export details. Save Displayed continues to bake pixels; it does not itself preserve an editable recipe.
- Reconsider Follow Mouse or other advanced integrations only after confirming a useful supported engine workflow.
- **Installer / first-run storage configuration (optional):** choose project-local or persistent per-user central kept-slot storage and an unsaved-render fallback folder. Offer a custom base and show resolved paths; keep disposable caches separate from kept originals. Include explicit existing-library migration with verified images, passes and notes, plus retention/disk-use controls. Prefer user-writable data locations over the extension/program install directory; shared ProgramData storage requires deliberate permissions/setup. Do not silently move or delete existing libraries.

## Acceptance and handoff

Owner approved 0.0.88 on December 30, 2026 after reviewing the successive test ZIPs and reporting the current build looked good. M6 is complete for the accepted Cycles/EEVEE scope. Use the exact approved ZIP without rebuilding; preserve prior published versions for rollback.

0.0.88 includes M6 formats/quality, kept-pass persistence/recovery cleanup, bounded Levels previews, paired Settings/viewer activation, simplified region icon, render-only bottom progress, anchored file popovers, shared save folders and configurable unsaved temp paths. M7 frame ranges/independent A/B recipes and optional M8 storage setup/recipe/PSD enhancements remain future work.

Validation is Windows Blender 5.2.5 LTS (5f2fd03c4701). Other platforms, monitor/DPI combinations, unusual OCIO and advanced Live EEVEE workflows remain unverified. The native Cancel X is present, but the prior automated click reproducer did not confirm cancellation; specific physical Cancel testing was not separately recorded. Retain this validation limitation in release notes rather than claiming it passed.

Keep docs/agents/repository-handoff.md and release records aligned with published assets and source/catalog SHAs.
