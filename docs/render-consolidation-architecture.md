# RenderView PRO consolidation architecture

Phase 2 proposal. The approved order is consolidation, Live EEVEE Preview, then Levels. The approved migration imports legacy scene settings, keeps the independent Render Controls add-on available during validation, and publishes the last successfully completed queue frame to A once when the queue ends. B is preserved. The [Phase 1 audit](render-consolidation-audit.md) records the source baseline.

## Package layout

Use the proposed folder names inside the existing `renderview_pro/` extension package. Keep the manifest, registration entry point and bundled icons inside that package. Keep AGENTS, README, CHANGELOG, scripts, tests, docs and dist at repository root. This preserves the source directory used by Blender's extension CLI and the `renderview_pro` operator namespace.

| Proposed package | Responsibility and starting point |
|---|---|
| `core/` | Render manager owns job launch, queue advancement and restoration. Render events adapts Blender's native callbacks. Render state holds job identity, status and results. Use the current Render Controls queue and RenderView render tracking as the baseline. |
| `render_settings/` | Independent Settings UI, operators and size presets from standalone Render Controls 0.1.15. Migrate the frame parser and output-name helpers with their tests. Preserve the existing UI workflow. |
| `render_viewer/` | Existing detached viewer, compact settings, navigation, toolbar and viewer-scoped shortcuts. Keep the existing modules in place until the relevant behavior is being changed and can be tested. |
| `render_buffer/` | Completed image and pass capture, region merge, slots, comparison and metadata. Reuse the existing image and slot implementations. Levels adjustments belong here when that milestone begins. |
| `engines/` | Engine detection and capability boundaries. Use native Blender operators for Cycles and EEVEE. Introduce engine modules when behavior actually differs. V-Ray remains an unverified integration. |
| `integration/` | Optional integration code only where RenderView PRO has a distinct responsibility. Toolbar-side lookup stays in BlenderToolbar's existing resolver. RenderView PRO exposes public operators without importing BlenderToolbar. |
| `preferences/` | Add-on preferences and their registration. Keep scene render settings and legacy scene-data migration separate from user preferences. |

These are ownership boundaries. Move code incrementally as part of the relevant migration, with no scaffold modules or unrelated file reshuffling.

## Render and data contracts

- Keep a separate full Settings window and detached viewer. Settings can open and render with the viewer closed. Viewer Play remains a still or region action. Opening or closing Settings never clears A, B or the queue.
- Use one native event bridge and one owned render job. Distinguish viewer still/region, Settings still/queue and observed native renders. Validate scene/window/view layer before launch, match callbacks to the expected job and frame, and advance only after Blender releases the job. Preserve native render shortcuts and distinguish a request to stop after the current frame from active native cancellation.
- Keep Blender's native scene RNA authoritative for engine, sampling, resolution, output and pass flags. Own the camera lock, material override, frame mode/list and filename separator in one RenderView PRO scene property. Import legacy settings once without overwriting newer values, and validate saved camera/material pointers with the standalone add-on enabled and disabled.
- Stage a successful frame before the next frame can replace Blender's Render Result. Publish only the latest successful capture when the queue finishes or stops, including cancellation of a later frame. If no frame was captured successfully, retain A. Report image-sequence output and viewer capture failures separately.
- Keep the existing capture, region and pass restrictions until separately verified. A pass enabled in Settings may be unavailable in the viewer. The Windows host choices, legacy data migration and coexistence with the old add-on are runtime acceptance checks.

## Proposed operator contract

Preserve `renderview_pro.open` for opening or focusing the viewer and `renderview_pro.render` for still/region renders. Add `renderview_pro.open_render_settings`, `renderview_pro.start_render_queue` and `renderview_pro.stop_render_queue` for the independent Settings workflow. Keep both Toolbar action IDs stable. Prefer the consolidated operators at cutover and show a clear availability message if RenderView PRO is disabled or absent.

## First implementation slice

Freeze a reviewed snapshot of the private 0.1.15 working tree, including its local UI and floating-host changes. Confirm source provenance and distribution permission before packaging migrated private code. Port the Settings UI and frame/output helpers first, preserving their behavior. Verify independent windows, persistence and coexistence before consolidating handlers or switching Toolbar routing.

### Phase 3 development baseline

The port uses the local BlenderRenderControls 0.1.15 working tree based on commit `3f0b2ad`, including its independent window host, size presets and pass menu. RenderView PRO registers separate RNA and ownership identifiers so the original tool can remain enabled. The standalone provider and Toolbar source are unchanged. This development build keeps Settings queue output separate from viewer A. Shared callback ownership and publishing the last completed queue frame are Phase 4 work.
