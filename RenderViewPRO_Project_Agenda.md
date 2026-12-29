# RenderView PRO — Project Agenda
Planning baseline • December 10, 2026 • M4 core accepted • 0.0.74 stable • M5 panel presentation authorized
Target: user's Blender 5.2.5 installations, Windows first; Cycles first, EEVEE validation, V-Ray capability-dependent.

Checkpoint — December 22, 2026: owner-approved stable release 0.0.73. Blender 5.2.5 LTS (`5f2fd03c4701`) checks passed for pass refresh through viewer and Render Settings, Cycles Cryptomatte data passes, EEVEE pass changes, per-scene viewer size/zoom, and package install/uninstall. Known platform and live-preview limitations remain documented below; proceed to M5 work when authorized.

## Mission
An image-first, detached Blender render viewer, installed as a standalone extension with native Render-menu integration and optional Blender Toolbar launch. No separate renderer, Blender fork, or full compositor unless explicitly reconsidered. Preserve original pixels and prioritize fast lighting/material iteration.

## Milestone roadmap
Estimates are focused development sessions, not calendar commitments. Re-estimate after M0. Each milestone ends with a demo, regression tests, changelog and tagged test build.

| Milestone | Deliverable | Sessions | Depends on |
|---|---|---:|---|
| M0 | Feasibility and repository foundation | 2–4 | — |
| M1 | Native viewer and rendering workflow | 4–7 | M0 |
| M2 | Image inspection and file operations | 3–5 | M1 |
| M3 | Persistent Keep buffer and A/B | 4–7 | M2 |
| M4 | Region rendering and passes | 4–8 | M0–M3 |
| M5 | Non-destructive Levels and export | 3–6 | M2–M4 |
| M6 | Production beta and distribution | 3–5 | M1–M5 |
| M7 | Animation sequences and timeline | TBD | M6 |
| M8 | Advanced integrations | TBD | M6/M7 |

## M0 — Feasibility and foundation
Initial prototype and evidence: [M0 feasibility and architecture decision](docs/m0-feasibility.md).
- [x] Confirm the existing RenderViewPRO repository and add the renderview_pro package, extension manifest, README, AGENTS.md, changelog, tests, docs, and dist build script.
- [ ] Confirm actual Blender version and supported Python APIs. Prototype detached window, focus-scoped keymaps, custom header/status/side panels, DPI scaling and cleanup.
- [ ] Prototype Render menu: RenderView PRO > Open RenderView PRO, Use as Default Render Viewer, Viewer Settings. Test F12/F11 and standard menu paths, disabling restores native behavior; background rendering never opens UI. Avoid broad monkey patches.
- [ ] Test live render result access, cancellation, full-resolution float/alpha capture, passes/view layers, native color management, border render output coordinates and crop behavior. Verify whether native result can be read safely during rendering.
- [ ] Test clipboard, window reuse, monitor position, always-on-top and keyboard focus-loss behavior.
- [ ] Choose native Image Editor extension vs custom canvas based on prototypes. Record limitations and supported engine capabilities. If default viewer substitution is not supported robustly, propose native menu/keymap fallback before building.
Exit: working proof of concept in actual Blender; architecture decision record and tested capability matrix. No feature promised solely on an assumed API.

## M1 — Core native viewer
- [ ] Resizable detached window; single compact icon-first toolbar, small text dropdowns, single bottom status bar. Match Blender theme; 30–36 px toolbar, 22–26 px status (logical guidance, respect UI scale). Overflow menu rather than wrapped toolbar. Build 0.0.17 removes native Image Editor header controls from the owned viewer, as requested by the user; normal editors and disable restoration verified on Blender 5.2.5 LTS (`5f2fd03c4701`). Dedicated bottom status and overflow layout remain open.
- [ ] Render/Stop, live progress where available, camera selection and Render Properties popup using native controls when possible.
- [ ] Render menu integration with persistent global default-viewer toggle; reuse window; restore window size, location and monitor when supported. Optional Blender Toolbar operator.
  - December 29: owner approved 0.0.74 after Settings, physical Ctrl+Enter and custom Toolbar testing, and authorized stable synchronization. Isolated Blender 5.2.5 LTS tests passed render-window opening, reuse/unminimize/reopen, saved geometry/zoom, render-sized 100% defaults, scene independence and ZIP installation. Windows retains foreground-stealing control; the synthetic keyboard limitation is covered by owner testing. M5 panel presentation is authorized next, separately from stable.
- [ ] Fit, 1:1, percentage dropdown, cursor-centered zoom, middle-mouse pan, Reset View.
- [ ] State: empty, rendering, complete, cancelled, failed; clear status and errors; old complete image survives failed render.
Exit: F12 through viewer and F11 behave as configured, cancel works, no duplicate windows; disable/uninstall restores original shortcuts and menu.

## M2 — Image tools
User review, December 14, 2026: approved the 0.0.39 file-dialog workflow and confirmed the current Pixel Inspector and metadata/notes look good. Current M2 workflows are accepted for moving on to Keep and Slots. Remaining capability coverage below is follow-up work, not a claim of full platform or feature validation. The user subsequently authorized the first M3 Keep, Slots and persistence build.

Build 0.0.39 adds Windows Open and one Use Windows File Dialogs preference for Open/Save Original/Save As, preserving the previous saved setting. Blender Open File Type and Save Format now appear below the filename/actions row, with their height correctly included in Blender's native execution panel. Blender's overwrite prompt remains after the browser closes, as accepted by the user. Blender 5.2.5 LTS (`5f2fd03c4701`) factory-startup Cycles tests on Windows cover native Open selection/cancellation, Blender Open/Save, PNG/EXR filtering/output, unchanged originals, cancellation and overwrite. Actual macOS/Linux hardware validation remains pending. Stable untouched; user demo pending.

Build 0.0.38 adds the Windows-only Use Windows Save Dialog preference (default on). Disabling it uses Blender File View; macOS/Linux always use Blender File View without importing Windows dialog code. Blender's Format selector is below the filename/actions row; its separate overwrite prompt appears over the viewer after the browser closes. The package now permits all platforms. Blender 5.2.5 LTS (`5f2fd03c4701`) Windows factory-startup Cycles tests cover actual Blender dialogs, PNG/EXR conversion, original byte copies, cancellation and overwrite; simulated macOS/Linux imports/registration and routing pass. Actual macOS/Linux hardware validation remains pending. Stable untouched.

Build 0.0.37 switches both save actions to Windows Save As, as requested. Save as type (PNG/OpenEXR) sits below File name, and Confirm Save As stays over the open picker. No returns to the picker; Cancel preserves existing files. Original-copy/conversion defaults and atomic replacement remain. Verified on Blender 5.2.5 LTS (`5f2fd03c4701`) with factory-startup Cycles scenes, native dialogs, PNG/EXR exports and failure-preservation regressions. User demo pending; stable untouched.

Build 0.0.36 supports replacing existing PNG/EXR files after an explicit Overwrite confirmation, with Cancel selected by default. Approved replacements use a fully written sibling temporary file and atomic swap. Blender 5.2.5 LTS (`5f2fd03c4701`) tests cover actual Cycles save dialogs, PNG/EXR/original replacement, native confirmation approval and cancellation, direct-call protection, and preservation after simulated encode/copy/replace failures. Pixel Inspector remains off by default; stable is untouched. User demo pending.

Build 0.0.35 adds PNG/OpenEXR selection to both save dialogs, synchronizes filename extensions, and converts when Save Original is switched to a different format. Keeping the source format preserves an unchanged original copy. Pixel Inspector now defaults off. Factory-startup tests on Blender 5.2.5 LTS (`5f2fd03c4701`) verified actual save dialogs after a Cycles render, PNG alpha, EXR HDR, original byte equality and overwrite protection. User demo pending. The stable directory remains untouched.


The user verified that build 0.0.24 reports the expected PNG transparency in the Pixel Inspector. The EXR screenshot shows Raw R = 3.5 in the HDR patch, and the invalid PNG reports an error while leaving the previous image visible. Open Image passed; Save Original, Save As, and clipboard copy remain pending.
Build 0.0.21 adds a crosshair for active inspection and native cursor restoration when inactive. The user reported unexpectedly low red values in Raw mode. Known emission-patch tests on Blender 5.2.5 LTS (`5f2fd03c4701`) confirmed raw R≈0.006, mapped to display R≈0.168 under Standard at +2 EV, with screenshot parity before/after zoom and pan in Cycles and EEVEE. Raw numeric calculations remain unchanged; labels now distinguish Raw linear/encoded and Display sRGB. Cursor API lifecycle and existing readout regressions passed; user visual cursor/demo confirmation remains pending.

Build 0.0.20 labels X:/Y: and R:/G:/B:/A:, adds an eyedropper toolbar visibility toggle (also in the sidebar), and makes the bottom readout backing 50% transparent. The sidebar remains available when the bar is hidden. User demo pending for these presentation changes.

Build 0.0.19 adds a persistent bottom pixel readout and Pixel Inspector sidebar. Completed matching Combined captures provide raw RGBA, straight display RGBA, SDR sRGB HEX and a swatch; coordinates use a zero-based bottom-left origin. OpenColorIO output matches native PNG references for tested Standard, AgX, Filmic, Raw and ACES 2.0 cases, including exposure/gamma/look changes. Blender 5.2.5 LTS (`5f2fd03c4701`) Cycles/EEVEE integration checks cover captured pixels, stale/slot guards, zoom/pan mapping, HDR/data fixtures, source-pixel preservation, event pass-through, native bindings and cleanup. Live pixels remain available through Blender's native sampler. Curves/white-balance/HDR display conversion, physical hover/sampler coexistence and performance remain open; the full inspection checklist stays pending user demo and remaining capabilities.

Build 0.0.18 fixes the checkerboard left behind Blender's translucent frame/time/memory strip. A factory-startup asynchronous render with transparency zoomed under the strip reproduced the issue; black/white screenshot checks now pass with native text retained on Blender 5.2.5 LTS (`5f2fd03c4701`), Cycles and EEVEE. The outer-canvas and source-pixel regression checks also pass. The user confirmed this correction before authorizing pixel inspection.

Current work: user authorized RGBA channel inspection on December 11, 2026. Build 0.0.14 adds native channel buttons and viewer-scoped shortcuts. Automated selection/toggle, source-pixel preservation and cleanup checks passed on Blender 5.2.5 LTS (`5f2fd03c4701`), Cycles and EEVEE. The user confirmed channel inspection and physical hotkeys work in build 0.0.14.

- [x] RGB/R/G/B/Alpha grayscale channel inspection; press active single channel again to restore RGB.
- [x] Black default canvas, checkerboard, white, gray, custom background; background never alters saved alpha. The user confirmed build 0.0.16 works, including render-rectangle boundaries and dropdown behavior. Factory-startup screenshot and unchanged EXR export checks passed on Blender 5.2.5 LTS (`5f2fd03c4701`), Cycles and EEVEE. Large-window readback performance, HDR and unusual themes remain unverified.
- [x] Current Pixel Inspector: coordinates with documented origin, raw/display RGBA, HEX/HSV, swatch, crosshair and toggleable readout. Reference-fixture checks cover the implemented alpha/data behavior. User approved the current workflow on December 14, 2026.
- [ ] Pixel inspection follow-up: live-render readout, custom curves/white-balance/HDR display conversion, full color-picker scope and large-image performance. Preserve explicit unavailable states for unsupported inputs.
- [x] Open image, Save Original/Save As, copy displayed image to system clipboard (document color/alpha behavior); source pixels unchanged. User confirmed Open Image in 0.0.24, Save As in 0.0.26, and clipboard copy in 0.0.27. Build 0.0.28 adds a direct Copy button and a versioned Windows title.
- [x] Current Render Info metadata and editable session notes, with captured render settings and imported-image details. User approved the current workflow on December 14, 2026.
- [ ] Metadata follow-up: durable revision identity and notes with M3 storage, actual pass/view-layer provenance and detailed hardware fields where available, region provenance with M4, and separate Levels settings with M5. Unknown fields remain explicitly unavailable. Preserve existing project/scene/frame/camera, timestamp/timezone, duration, dimensions, Blender/engine, device/samples, color management and import-source fields.
- [x] Compact status strip with render state, size, duration, engine, scene, frame, cursor coordinates, RGBA, and zoom/channel. The header retains native render progress, and Render Info holds detailed metadata and notes. User confirmed build 0.0.30 works.
Exit: reference PNG/EXR inputs display correctly with transparency and color; opening invalid file preserves current image; exports never silently overwrite.

## M3 — Keep, Slots, storage and comparison
Build 0.0.40 begins M3 with Keep/K, eight numbered slots in Blender's scrollable right sidebar, independent Current Render/Home, aspect-preserving framed thumbnails, blue selection and green B marker. Slots/S is hidden initially and remembers its visibility. Kept originals and a versioned atomic JSON index live under //RenderViewPRO/<blend_filename>/, with a global storage override and temporary unsaved-project library that migrates on first save. A fresh Blender process restored three distinct Cycles and EEVEE captures, order, metadata and edited notes on Blender 5.2.5 LTS (`5f2fd03c4701`). Transaction tests cover duplicate Keep, copy/thumbnail/index failures, capacity confirmation, locks, stale confirmation, corruption and migration rollback. Native K/S/Home events and cleanup are verified. Rename, lock, remove and Set B work; removing/replacing visible slots retains original assets for recovery. A/B toggling, wipe, Open protection prompts, Frames and sidebar-width persistence remain pending. Actual Mac/Linux validation remains pending. Stable untouched; user demo pending.

Build 0.0.41 addresses the user review of the first Slots UI: a separate viewer overlay replaces the native N-panel drawer; larger images select slots directly, with translucent B/Name/Lock/remove controls. Drawer wheel scrolling and remembered left-edge width resizing leave header/canvas/footer geometry fixed. Factory-startup tests preserve the source VIEW_3D N-panel visibility, width and zoom; the reported collapse could not be reproduced and the live sidebar was not automatically restored. Existing kept originals/index format remain compatible. Frames, A/B switching, wipe and Open protection remain pending. Stable remains untouched; user demo pending.

Build 0.0.42 follows user approval of 0.0.41 with a larger highlighted left-edge grip, horizontal resize cursor, proportional previews and fresh-process width restoration. Width is 180–600 UI units, limited to 45% of available canvas (temporary narrow-window clamping preserves the preference). User authorized Space comparison: Current/Home alternates with reference B; an unrelated slot returns to Current first, while missing/unassigned B preserves Current. Native event tests verify comparison without playback; native keymaps remain intact. Wipe, further B assignment gestures, Frames and Open protection remain pending. Stable untouched; user demo pending.

Build 0.0.43 fixes the user-reported viewer Undo failure: Ctrl+Z in the inspection canvas/header no longer undoes the source scene. Native Undo/Redo elsewhere snapshots and restores current image descriptors, metadata/notes and selected slot, drops stale thumbnails and refreshes viewer ownership. Stale RNA cleanup is guarded; invalidated Render Result falls back to the retained EXR capture. Factory-startup PNG/Cycles tests cover Undo/Redo and close/reopen on Blender 5.2.5 LTS. Stable untouched; user demo pending.

Build 0.0.44 implements the user-authorized presentation pass: bottom Info/Lock/× slot icons; upper-right B selectors with green active reference; slot info edits name/notes and displays metadata and original location. Toolbar Save/Settings/Info use uniform icon buttons, channel tooltips explain intensity and assigned shortcuts, and Alpha has a white swatch. Preferences and Render/Slot Info display resolved automatic/custom/temporary storage, including retained/pending destination differences. Ctrl+S explicitly routes to viewer Save Original. Factory-startup UI/API tests cover actual popups, icon hits, notes, storage paths, shortcut dispatch/cancel, Undo and comparison regression on Blender 5.2.5 LTS. Stable untouched; user demo pending.

Build 0.0.45 implements the authorized M3 comparison/protection slice. Current Render is A (Home), with A/B toolbar/Space switching and W wipe, draggable divider, vertical/horizontal mode and shared native zoom/pan. Unequal dimensions retain lower-left pixel alignment with clipping/empty-area notice. Native PNG/rendered-EXR screenshot checks validate SDR sRGB preview color, exposure/gamma and channel extraction before view conversion; raw inspection follows the actual A/B source. Open/Ctrl+O offers Keep & Open, Save & Open, Discard/Open and Cancel, preserves A through failed/cancelled operations, and supports both Windows and Blender File View continuation. Routine Render stays unprompted. Note is first and storage last in Render Info. Thumbnail title/control bands are composited against the thumbnail, verified invariant when the main image changes color. Wipe uses a cached 8-bit SDR preview; HDR/data images retain native full-image A/B. Open into Slot/B, clear-current protection, Frames and remaining M3 items stay pending. Stable untouched; user demo pending.

Build 0.0.46 addresses the user-reported protection Cancel behavior with a transient menu: actual mouse Cancel dismisses it, leaves A intact, and starts no Open/Save action. Save and Ctrl+S now go straight to the file picker, using Save Original for the first successful save of each image revision and Save As afterward. Cancelled/failed saves do not change this session state; new revisions start fresh. Native UI tests cover Cancel plus immediate viewer interaction, EXR byte copying, save history and File View continuation on Blender 5.2.5 LTS. Stable untouched; user demo pending.

Build 0.0.47 adds Open into Slot and Open as B through the Open options arrow. Both preserve A; plain slot import preserves B and explicit B import assigns it in the same atomic index commit. Imports require a free slot, with cancellation/full-library refusal preserving existing state. Storage and factory-startup PNG/EXR File View checks pass on Blender 5.2.5 LTS (`5f2fd03c4701`). Clear-current protection and remaining M3 items stay pending. Stable untouched; user demo pending.

User approved 0.0.47 for stable on December 15, 2026. The stable directory now contains only renderview_pro-0.0.47.zip, copied byte-for-byte from the validated test archive.

- [x] Current Render is independent of slots; initial eight slots in a vertical scrollable viewer overlay, framed aspect-preserving thumbnails, numbered 01–08, blue selected border, green B reference marker. Current Render is also fixed in the viewer toolbar; Home returns to current.
- [ ] Slots and Frames toolbar buttons; both hidden on first launch, remember previous state and dimensions. Slots/S and visibility persistence are implemented in 0.0.40; 0.0.41 adds overlay width persistence. Frames remains pending. Do not imply a working timeline.
- [x] Keep/K inserts the current original revision at slot 01 and shifts older entries; B becomes newest kept. Repeated Keep for the same revision is a no-op (button Kept/disabled). Keep reports success after original/thumbnail writes and atomic index commit. New captures/imports have new revision IDs; notes and display changes do not duplicate a revision. M4 region merges must create a new revision when implemented.
- [x] Slot selection previews without replacing current or changing B. Build 0.0.54 adds thumbnail double-click and right-click **Set as B**. Home returns to current. Space from unrelated slot returns to current; subsequent Space alternates current and reference (implemented in 0.0.42). A/B labels confined to comparison; A key remains Alpha, B key Blue. Slot drawer event tests passed on Blender 5.2.5 LTS (`5f2fd03c4701`) with PNG/EXR fixtures. The user confirmed the slot gestures work in 0.0.54.
- [x] Wipe divider, vertical/horizontal modes, synchronized zoom/pan and full-image toggle implemented in 0.0.45 for SDR sRGB color images. Mismatched dimensions align at a common pixel scale with explicit clipping/empty-area notice. Missing B is harmless. HDR/data display uses native full-image A/B.
- [ ] Unequal-size A/B follow-up. Build 0.0.51 retains the viewport zoom and waits for the destination image layout before restoring its pan origin. Factory-startup PNG tests on Blender 5.2.5 LTS (`5f2fd03c4701`) verified wipe, full-image switching, and repeated unequal-size switches before redraw. User confirmation on the reported images is pending.
- [x] Spacebar A/B shortcut follow-up. Build 0.0.52 supports Space over the toolbar and restores canvas shortcut access after dismissing Render Settings. The user confirmed Space works and approved this fix.
- Build 0.0.52 verification on Blender 5.2.5 LTS (`5f2fd03c4701`). With differently sized PNG fixtures, Fit on either side set a shared zoom, and Space and wipe preserved that zoom and the lower-left pan origin. The separate Cycles render-to-wipe color check also passed.
- Build 0.0.53 addresses a reproduced pan jump with 1280×720 A and 1920×1080 B when the drawable area changed by four pixels during the switch. A factory-startup PNG probe retained the same lower-left origin and measured 640×360 and 960×540 at 50% on Blender 5.2.5 LTS (`5f2fd03c4701`).
- [x] Open safeguards: Keep & Open, Save & Open, Discard/Open, Cancel and buffer preservation implemented in 0.0.45. Routine Render remains unprompted. Open into Slot/as B implemented in 0.0.47. Build 0.0.48 adds Clear Current protection with Keep, Save, Discard and Cancel. Keep & Clear uses a free slot and preserves B. Factory-startup PNG/EXR checks passed on Blender 5.2.5 LTS (`5f2fd03c4701`).
- [ ] Slots: rename, notes, info, export, lock, delete, assign B; optional reorder later. Full buffer asks before eviction by default; alternate rolling/unlimited preference, locked slots protected. Undo removal desirable.
- [ ] Storage: default //RenderViewPRO/<blend_filename>/; global directory, project-specific override or temporary mode. Isolate same-name projects and scenes; unsaved file uses temporary storage with migration on save; portable relocation and missing paths handled gracefully.
- [ ] EXR default, multilayer EXR where proven, PNG/TIFF alternatives; thumbnails plus versioned JSON manifest. Stable UUID filenames, slot order stored in index; atomic writes and recovery; do not rename large images when slots shift. Archive only kept renders by default; optional auto-archive.
Exit: keep 3 distinct images, repeat Keep, verify order and no duplicate; compare slot 4 vs latest, restart and restore, test full/locked slots and simulated write failure.

## M4 — Region and engine capabilities
- 0.0.55 starts M4 with draw and clear selection, Combined RGBA patch merging, and base revision metadata. Single view and one enabled view layer in Cycles or EEVEE, with compositor and sequencer output excluded.
- 0.0.56 adds dragging inside the region to move it and dragging edges or corners to resize it. Esc during a drag restores the previous rectangle. Transparent buffer clearing and pass support remain open.
- 0.0.57 makes Render Region a toggle. It remembers the rectangle through full-frame renders in the current file session. Dragging outside the outline draws a replacement.
- [x] Draw, move, resize and toggle the region independently of Clear Frame Buffer. Merge into the owned full-frame buffer and preserve outside pixels and kept images. Verified crop coordinates, rounding, float RGBA and alpha in Cycles and EEVEE.
- [x] 0.0.58 Clear Frame Buffer clears A to transparent and keeps the region and B. Keep/Save/Discard/Cancel protects unsaved A. A full render can still replace the cleared buffer.
- [x] Cancel/failure preserves the previous committed buffer. Warn on incompatible camera, frame or resolution. Record base revision and patch bounds. Tests compare outside-region pixels exactly.
- [x] List captured passes by view layer. Keep raw values distinct from the display preview, merge compatible pass regions, and flag stale passes.
  - 0.0.59 lists verified full-frame EXR captures by view layer for Cycles and EEVEE, including raw Depth and a grayscale preview.
  - 0.0.60 merges compatible pass regions and labels incompatible or missing captures Stale. Capture with custom compositor graphs remains open.
  - 0.0.61 refreshes pass settings from memory and captures tracked native still renders. The user confirmed region rendering with passes.
- 0.0.62 shares the Blender Render Controls camera lock and moves available completed-render stats to the Windows title. Native side arrows remain a UI limitation.
- 0.0.63 isolates the viewer from Blender Toolbar Viewport Focus. The user confirmed the fix. The Toolbar project has the temporary-window handoff for Render Settings, Rename Objects and Toolbar Preferences. Render Controls also has the Open RenderView PRO button handoff. Those panel changes remain in the Toolbar projects.
- 0.0.64 prompts before a region render that mixes camera or frame content. Render Anyway applies the patch and records the override. Incompatible resolution and other render settings still block the patch.
- Region rerender, hide outline, crop/export region and clipboard region remain later enhancements.
- Follow Mouse is deferred to M8 consideration and is outside the M4 exit criteria.
- Kept slots currently store Combined. Persistent pass storage and capture with custom compositor graphs are follow-up work outside the M4 exit criteria.
- [x] Add an optional Live EEVEE Preview before M5 Levels. 0.0.73 switches the owned viewer area to a rendered camera viewport using a temporary linked scene. Play/Pause (Space) freezes the preview and stops viewport rendering; Exit Live View returns to captured images. Disposable factory-startup validation on Blender 5.2.5 LTS (`5f2fd03c4701`) passed material/light/object updates, pause/resume, camera selection, image/slot/zoom preservation, and save/window-close cleanup. The owner approved 0.0.73 after manual use. Toolbar Viewport Focus compatibility, undo/load transitions, advanced scene features, performance and other platforms remain known limitations; see `tests/ui_live_preview.py` and the 0.0.73 changelog.
Exit: render full, Keep, change material, render region, verify unchanged outside pixels and A/B difference; Clear + region leaves transparent outside; test cancelled region and pass consistency.

## M5 — Levels inspection
- [x] Panel presentation implemented in 0.0.75 development: Levels immediately left of Slots, independent hide/header-collapse and left-edge resize, hidden initially, remembered visibility/collapsed state/width. Viewer-scoped L shortcut. Owner accepted the presentation and requested the toolbar button beside Pixel Inspector; moved there in 0.0.76. Not promoted to stable.
- [x] Read-only source histogram in 0.0.76 development: RGB/R/G/B/A selection, Auto HDR or 0–1 range, transparent/non-finite rules, bounded sampling and refresh. Source space is labeled and the view transform is excluded. Reference counts and native controls/source switching passed on Blender 5.2.5 LTS; unchanged image data/view verified. Owner testing of this new slice is pending.
- [x] 0.0.77 development: numeric exposure EV, black point, gamma and white point through native Adjust dialog; enable/bypass/reset. Scene-linear exposure → black/white remap → signed gamma → Blender view transform. Signed/HDR values and alpha/originals preserved; data passes bypassed. Reference/native tests passed; owner review pending.
- [x] 0.0.78 development: four inline Levels fields under an adaptive histogram, live valid edits, preview enabled at neutral defaults, bypass/reset and transactional Esc/right-click cancel; awaiting owner review.
- [x] 0.0.79 development: mouse -/+ controls for each inline Levels value; same validated live steps as wheel/arrows. Owner review pending.
- [x] 0.0.80 development: preserve render-view settings across the first Levels edit using owned in-memory packed float previews; screenshot continuity and gamma/Black/White endpoint checks. Owner review pending.
- [x] Linked A/B preview by default, including SDR wipe, with active toolbar/title indicators while hidden and Original Raw versus Display + Levels readouts. Exact formula, color/alpha behavior and reference validation are in `docs/levels-processing.md`.
- [x] 0.0.81 development: Save Displayed from the Save dropdown exports full active A/B RGBA with Levels. PNG is 8-bit SDR sRGB with the view transform baked; EXR is 32-bit adjusted scene-linear HDR without a baked view transform. Alpha retained; channel-inspection, wipe, UI and checkerboard excluded. Protect source/kept paths and preserve existing Save/Keep behavior. Owner review pending.
Exit: original pixel checksum unchanged; exported adjusted preview matches the reference within format tolerance. Durable recipe round-trip is deferred to optional M8 work.
- [x] 0.0.82 development: pre-M6 interaction polish requested by owner: three-dash wipe grips in both orientations; visible region midpoint handles, scaled edge hit targets and resize cursors; keep corner/interior/clamp/cancel gestures. Owner approved the exact 0.0.82 package with #STABLE/#RELEASE and confirmed manual testing.
Scope checkpoint: owner accepted the current Levels and Save Displayed preview. Recipe persistence/metadata are optional M8 work; independent A/B recipes remain deferred to M7. M5 is integrated into stable 0.0.82 under explicit owner authorization. Next: M6 production-beta validation and the planned format expansion.

## M6 — Production beta

- [ ] Expanded image formats, requested by owner for M6: add JPG/JPEG, WEBP and TIFF/TIF throughout Open, Save As and Save Displayed pickers/filters and extension handling. Default PNG exports to 16-bit/channel (PNG maximum); TIFF to 16-bit/channel; retain 32-bit float/channel EXR. JPG and WEBP are 8-bit/channel in the installed Blender build. Preserve existing Save Original byte-copy semantics.
- [ ] Define/test format controls and alpha/color policy: JPG RGB with explicit transparency/background handling; JPEG/WebP quality and supported lossless/compression controls; PNG/TIFF alpha and 16-bit precision; EXR signed/HDR preservation. Verify actual encoded bit depths, round-trip appearance, suffix aliases, overwrite/cancel and Windows/Blender picker parity. Blender 5.2.5 LTS (5f2fd03c4701) API probe confirms JPEG/WebP 8, PNG/TIFF 8/16 and EXR 16/32; writer/UI implementation and validation remain pending (dist/export-depth-capabilities.json).

- [ ] Track the intermittent black line above the detached toolbar. The user saw it during pointer movement in 0.0.49 and reported that clicking away and back cleared it temporarily. Disposable Windows tests did not reproduce it.
- [ ] Windows test on user's machines; Cycles/EEVEE matrix, V-Ray capability probe with unsupported controls clearly marked.
- [ ] Performance/stability: 4K/large EXRs, cache limits, memory release, no eager decoding of all slots, responsive UI, save/load failure recovery, restart, multi-scene switching, multiple windows, high DPI.
- [ ] Always on top/monitor persistence where supported; optional hold-to-inspect mode (lower priority), restore layout on release/focus loss; choose a safe configurable key, avoid Windows Alt+Space system menu. Space toggles A/B while inspecting.
- [ ] Package installable ZIP, documentation, screenshots, keyboard reference, tests and release notes; clean install/uninstall and rollback.
Exit: user approves actual production test; v1.0 release only after core regression suite passes and limitations documented.

## M7 — Animation / frame ranges (future)
- [ ] Optional independent A/B Levels recipes, deferred by owner alongside frame-range work. Linked A/B remains the default.
- [ ] Frame timeline bottom, horizontal scrolling/zoom, scrubbing, range/FPS, frame number and rendered/missing/partial indicators, playback/step, image sequence import and caching.
- [ ] Slot model supports still or sequence; Keep sequence snapshots without duplicate or unbounded memory. Compare same frame across revisions, independent frame numbers, fixed still vs sequence, external sequences; define missing-frame behavior.
- [ ] Render missing/selected frames where feasible. Shift+Space playback; Space stays comparison. Do not alter Blender scene frame merely by browsing cached frames unless explicit sync enabled.

## M8 — Optional enhancements

- [ ] Optional Levels recipe persistence: store/restore editable settings beside kept originals. Save Displayed continues to bake pixels only; session recipes remain temporary. Deferred by owner.
- [ ] Optional Levels metadata: embed adjustment metadata where supported; default companion .levels.json with image/revision ID, scene/frame/pass, recipe values, enabled state, operation order, formula/version, color spaces, view transform/look, notes and export settings. Import/export/copy recipe; display in Render Info. Warn if metadata cannot be embedded.

Difference/side-by-side modes, drag and drop, render notifications, compositor node group generation for Levels recipe, additional V-Ray adapters, advanced image adjustments only if needed.

- Reconsider Follow Mouse if prioritizing pixels around the pointer would improve Cycles or EEVEE workflows. Verify that the engine can reprioritize an active render before exposing the control.

## Keymap (viewer focus only; configurable)
| Key | Action |
|---|---|
| Space / W | A/B toggle / wipe |
| R G B A / C | Individual channels / RGB |
| K / Home | Keep / Current Render |
| Left Right | Browse slots (frame timeline focus uses frame steps) |
| F / 1 / Shift+F | Fit / 1:1 / reset view |
| Wheel / MMB drag | Zoom / pan (slot wheel scrolls) |
| Ctrl+O / Ctrl+S / Ctrl+C | Open / save original / copy displayed |
| F12 / Esc | Render / stop active render |
| Shift+R / Ctrl+Shift+R | Define / clear region |
| Ctrl+Shift+Delete | Clear buffer with safeguards |
| S / T / L | Slots / Frames / Levels |
| Shift+L / Ctrl+Shift+L | Bypass / reset Levels |
| Hold key TBD + Space | Temporary inspection and A/B (optional) |
Text entry and dialogs take priority; no conflict with user's main Blender Spacebar maximize. Restore keymaps on disable.

## Suggested architecture (subject to M0)
- ui: detached window lifecycle, toolbar/status, panels, scoped events
- core: immutable image revisions, current buffer, selection, comparison state, metadata
- engines: capability-driven Blender render adapters and lifecycle; region merge
- storage: manifests, stable IDs, atomic writes, thumbnails, cache and migration
- display: color management, channels, backgrounds, Levels, pixel inspection
- io: import/export/clipboard and recipe serialization
- tests: pure Python state/manifest tests plus Blender integration and manual UI checklist
Separate current revision, displayed selection, reference ID, and channel; slot number is a position not an identity. All UI mutations on supported main-thread paths.

## Working agreement
Start with M0 only. Do not implement speculative engine APIs or replace core features with placeholders without labeling them. Keep image-first UX and agreed defaults stable. At each milestone provide installable test build, checklist evidence, known limitations, and next milestone recommendation. No external publishing or repository changes without user direction.
