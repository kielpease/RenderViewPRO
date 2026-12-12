# RenderView PRO — Project Agenda
Planning baseline • December 10, 2026 • All milestones pending
Target: user's Blender 5.2.5 installations, Windows first; Cycles first, EEVEE validation, V-Ray capability-dependent.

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
- [ ] Test clipboard, window reuse, monitor position, always-on-top and keyboard focus-loss behavior. Evaluate Follow Mouse engine support; never fake tile prioritization.
- [ ] Choose native Image Editor extension vs custom canvas based on prototypes. Record limitations and supported engine capabilities. If default viewer substitution is not supported robustly, propose native menu/keymap fallback before building.
Exit: working proof of concept in actual Blender; architecture decision record and tested capability matrix. No feature promised solely on an assumed API.

## M1 — Core native viewer
- [ ] Resizable detached window; single compact icon-first toolbar, small text dropdowns, single bottom status bar. Match Blender theme; 30–36 px toolbar, 22–26 px status (logical guidance, respect UI scale). Overflow menu rather than wrapped toolbar. Build 0.0.17 removes native Image Editor header controls from the owned viewer, as requested by the user; normal editors and disable restoration verified on Blender 5.2.5 LTS (`5f2fd03c4701`). Dedicated bottom status and overflow layout remain open.
- [ ] Render/Stop, live progress where available, camera selection and Render Properties popup using native controls when possible.
- [ ] Render menu integration with persistent global default-viewer toggle; reuse window; restore window size, location and monitor when supported. Optional Blender Toolbar operator.
- [ ] Fit, 1:1, percentage dropdown, cursor-centered zoom, middle-mouse pan, Reset View.
- [ ] State: empty, rendering, complete, cancelled, failed; clear status and errors; old complete image survives failed render.
Exit: F12 through viewer and F11 behave as configured, cancel works, no duplicate windows; disable/uninstall restores original shortcuts and menu.

## M2 — Image tools

The user verified that build 0.0.24 reports the expected PNG transparency in the Pixel Inspector. The EXR screenshot shows Raw R = 3.5 in the HDR patch, and the invalid PNG reports an error while leaving the previous image visible. Open Image passed; Save Original, Save As, and clipboard copy remain pending.
Build 0.0.21 adds a crosshair for active inspection and native cursor restoration when inactive. The user reported unexpectedly low red values in Raw mode. Known emission-patch tests on Blender 5.2.5 LTS (`5f2fd03c4701`) confirmed raw R≈0.006, mapped to display R≈0.168 under Standard at +2 EV, with screenshot parity before/after zoom and pan in Cycles and EEVEE. Raw numeric calculations remain unchanged; labels now distinguish Raw linear/encoded and Display sRGB. Cursor API lifecycle and existing readout regressions passed; user visual cursor/demo confirmation remains pending.

Build 0.0.20 labels X:/Y: and R:/G:/B:/A:, adds an eyedropper toolbar visibility toggle (also in the sidebar), and makes the bottom readout backing 50% transparent. The sidebar remains available when the bar is hidden. User demo pending for these presentation changes.

Build 0.0.19 adds a persistent bottom pixel readout and Pixel Inspector sidebar. Completed matching Combined captures provide raw RGBA, straight display RGBA, SDR sRGB HEX and a swatch; coordinates use a zero-based bottom-left origin. OpenColorIO output matches native PNG references for tested Standard, AgX, Filmic, Raw and ACES 2.0 cases, including exposure/gamma/look changes. Blender 5.2.5 LTS (`5f2fd03c4701`) Cycles/EEVEE integration checks cover captured pixels, stale/slot guards, zoom/pan mapping, HDR/data fixtures, source-pixel preservation, event pass-through, native bindings and cleanup. Live pixels remain available through Blender's native sampler. Curves/white-balance/HDR display conversion, physical hover/sampler coexistence and performance remain open; the full inspection checklist stays pending user demo and remaining capabilities.

Build 0.0.18 fixes the checkerboard left behind Blender's translucent frame/time/memory strip. A factory-startup asynchronous render with transparency zoomed under the strip reproduced the issue; black/white screenshot checks now pass with native text retained on Blender 5.2.5 LTS (`5f2fd03c4701`), Cycles and EEVEE. The outer-canvas and source-pixel regression checks also pass. The user confirmed this correction before authorizing pixel inspection.

Current work: user authorized RGBA channel inspection on December 11, 2026. Build 0.0.14 adds native channel buttons and viewer-scoped shortcuts. Automated selection/toggle, source-pixel preservation and cleanup checks passed on Blender 5.2.5 LTS (`5f2fd03c4701`), Cycles and EEVEE. The user confirmed channel inspection and physical hotkeys work in build 0.0.14.

- [x] RGB/R/G/B/Alpha grayscale channel inspection; press active single channel again to restore RGB.
- [x] Black default canvas, checkerboard, white, gray, custom background; background never alters saved alpha. The user confirmed build 0.0.16 works, including render-rectangle boundaries and dropdown behavior. Factory-startup screenshot and unchanged EXR export checks passed on Blender 5.2.5 LTS (`5f2fd03c4701`), Cycles and EEVEE. Large-window readback performance, HDR and unusual themes remain unverified.
- [ ] Pixel coordinates (document origin), RGBA raw and display-transformed values, 8-bit/float/HDR, HEX, swatch and color picker; live status readout. Correct premultiplied/straight alpha and data-pass treatment; validate against reference fixtures.
- [x] Open image, Save Original/Save As, copy displayed image to system clipboard (document color/alpha behavior); source pixels unchanged. User confirmed Open Image in 0.0.24, Save As in 0.0.26, and clipboard copy in 0.0.27. Build 0.0.28 adds a direct Copy button and a versioned Windows title.
- [ ] Metadata and editable notes: captured at render time, not current scene settings. Fields: image UUID/revision, file/project, scene name, frame number, camera, view layer, timestamp/timezone, duration, actual image dimensions, Blender/engine/version if available, CPU/GPU, samples, pass list, render type, color management, source path for imports, region provenance, notes, Levels settings separately. Unknown fields explicitly unavailable.
- [x] Compact status strip with render state, size, duration, engine, scene, frame, cursor coordinates, RGBA, and zoom/channel. The header retains native render progress, and Render Info holds detailed metadata and notes. User confirmed build 0.0.30 works.
Exit: reference PNG/EXR inputs display correctly with transparency and color; opening invalid file preserves current image; exports never silently overwrite.

## M3 — Keep, Slots, storage and comparison
- [ ] Current Render is independent of slots; initial eight slots in vertical scrollable right panel, framed aspect-preserving thumbnails, numbered 01–08, blue selected border, green B reference marker. Current Render control fixed above scrolling list; Home and status control return to current.
- [ ] Slots and Frames toolbar buttons; both hidden on first launch, remember previous state and dimensions. Frames is reserved/disabled until sequence functionality exists; do not imply working timeline.
- [ ] Keep/K inserts current original revision at slot 01, shifts older entries; B becomes newest kept. Repeated Keep for same revision is a no-op (button Kept/disabled), including concurrent clicks. New render or successful merged region creates new revision. Keep succeeds only after durable storage/index commit. Notes/channel/pass/Levels changes do not create duplicate slots.
- [ ] Slot selection previews without replacing current or changing B. Double-click or context menu sets B. Home returns to current. Space from unrelated slot returns to current; subsequent Space alternates current and reference. A/B labels confined to comparison; A key remains Alpha, B key Blue.
- [ ] Wipe slider, vertical/horizontal modes, synchronized zoom/pan, full-image toggle. Handle mismatched dimensions explicitly, no silent resampling. Missing B is harmless.
- [ ] Open safeguards: Keep & Open, Save & Open, Discard/Open, Cancel for unprotected current image. Cancelled file dialogs and failed saves preserve buffer. Open into Slot or as B without replacing current. Routine Render replaces current without prompting. Clear current requires protection prompt when appropriate.
- [ ] Slots: rename, notes, info, export, lock, delete, assign B; optional reorder later. Full buffer asks before eviction by default; alternate rolling/unlimited preference, locked slots protected. Undo removal desirable.
- [ ] Storage: default //RenderViewPRO/<blend_filename>/; global directory, project-specific override or temporary mode. Isolate same-name projects and scenes; unsaved file uses temporary storage with migration on save; portable relocation and missing paths handled gracefully.
- [ ] EXR default, multilayer EXR where proven, PNG/TIFF alternatives; thumbnails plus versioned JSON manifest. Stable UUID filenames, slot order stored in index; atomic writes and recovery; do not rename large images when slots shift. Archive only kept renders by default; optional auto-archive.
Exit: keep 3 distinct images, repeat Keep, verify order and no duplicate; compare slot 4 vs latest, restart and restore, test full/locked slots and simulated write failure.

## M4 — Region and engine capabilities
- [ ] Region draw/move/resize, clear region separate from clear buffer; preserve outside pixels by default; merge patch into owned full-frame buffer with correct coordinates, resolution, alpha and color. Validate crop and border rounding. Never modify kept images.
- [ ] Clear Frame Buffer eraser clears only current to transparent, leaves region and B intact; prompt Keep/Save/Discard/Cancel if needed. No-region full render remains normal.
- [ ] Cancel/failure preserves previous committed buffer; partial preview only if clearly marked. Incompatible camera/frame/resolution/pass context: warn or require deliberate reset; metadata records base and patch render provenance. Tests compare outside-region pixels exactly.
- [ ] Render pass dropdown lists actual available passes/layers, not hard-coded options; raw vs display color treatment. Preserve/merge compatible passes only; indicate missing or stale pass data.
- [ ] Follow Mouse only if genuine engine support proven; otherwise disable and document. Region rerender, hide outline, crop/export region and clipboard region as later enhancements.
Exit: render full, Keep, change material, render region, verify unchanged outside pixels and A/B difference; Clear + region leaves transparent outside; test cancelled region and pass consistency.

## M5 — Levels inspection
- [ ] Levels panel immediately left of Slots; independent collapse/resize; hidden initially, remember state. Histogram, RGB/channel selection, exposure EV, black point, gamma, white point, enable/bypass, reset. HDR range above 1.0, meaningful numeric input, no destructive edits.
- [ ] Linked A/B adjustment default; independent optional. Active adjustment indicator even when panel closed; distinguish original and displayed pixel values. Define exact processing order, alpha handling, gamma formula, working/display color spaces and transforms. Test real reference pixels.
- [ ] Keep originals with Levels recipe stored separately. Save Original unaffected by preview; Save Displayed bakes the explicitly selected display adjustments into a new output, not into current buffer or kept slot. Define export color space/alpha and exclusions (UI, wipe overlays, checkerboard).
- [ ] Embed adjustment metadata where supported; default companion .levels.json with image/revision ID, scene/frame/pass, recipe values, enabled state, operation order, formula/version, color spaces, view transform/look, notes and export settings. Import/export/copy recipe; display in Render Info. Warn if metadata cannot be embedded.
Exit: adjusted preview round-trips recipe, original pixel checksum unchanged, exported preview matches reference transformation within format tolerance.

## M6 — Production beta
- [ ] Windows test on user's machines; Cycles/EEVEE matrix, V-Ray capability probe with unsupported controls clearly marked.
- [ ] Performance/stability: 4K/large EXRs, cache limits, memory release, no eager decoding of all slots, responsive UI, save/load failure recovery, restart, multi-scene switching, multiple windows, high DPI.
- [ ] Always on top/monitor persistence where supported; optional hold-to-inspect mode (lower priority), restore layout on release/focus loss; choose a safe configurable key, avoid Windows Alt+Space system menu. Space toggles A/B while inspecting.
- [ ] Package installable ZIP, documentation, screenshots, keyboard reference, tests and release notes; clean install/uninstall and rollback.
Exit: user approves actual production test; v1.0 release only after core regression suite passes and limitations documented.

## M7 — Animation / frame ranges (future)
- [ ] Frame timeline bottom, horizontal scrolling/zoom, scrubbing, range/FPS, frame number and rendered/missing/partial indicators, playback/step, image sequence import and caching.
- [ ] Slot model supports still or sequence; Keep sequence snapshots without duplicate or unbounded memory. Compare same frame across revisions, independent frame numbers, fixed still vs sequence, external sequences; define missing-frame behavior.
- [ ] Render missing/selected frames where feasible. Shift+Space playback; Space stays comparison. Do not alter Blender scene frame merely by browsing cached frames unless explicit sync enabled.

## M8 — Optional enhancements
Difference/side-by-side modes, drag and drop, render notifications, compositor node group generation for Levels recipe, additional V-Ray adapters, advanced image adjustments only if needed.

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
