# Released 0.0.82 - 2026-12-29

Owner authorized #STABLE/#RELEASE, selected both RenderViewPRO and
BlenderStudioSetup publication, and confirmed manual testing of the exact ZIP.
The approved bytes are stable/renderview_pro-0.0.82.zip, SHA-256
 d7748570f4bbea8557a48821ebdcc392b14f0bd9a21ae9c7026ea4fa2b18ee12.
All 39 packaged files match current source exactly; no rebuild/version bump.

The prior region-render blocker was a test-window sizing assumption (298x184
canvas at 800% zoom). Only tests/ui_region_render.py changed: use a large saved
viewer layout and assert synthetic points are inside its viewport. Actual EEVEE
and Cycles full/region, outside RGBA/kept B preservation, cancellation and Clear
passed on isolated Blender 5.2.5 LTS (5f2fd03c4701). Logs:
dist/release-082-region-eevee.log, release-082-region-cycles.log and
ui-region-{BLENDER_EEVEE,CYCLES}.log. Reference histogram/Levels checks passed in
release-082-reference.log; exact-ZIP install/uninstall in stable-082-package.log.
Prior M5 screenshot/export/Undo/interaction evidence remains applicable.

Stable 0.0.82 includes Levels/histogram, linked A/B preview, Save Displayed and
wipe/region affordances; current PNG is 8-bit and EXR 32-bit float. M6 JPG/WEBP/
TIFF/16-bit PNG remain planning only. Independent A/B is deferred to M7; editable
recipe persistence/metadata to optional M8. Source remains independent of Toolbar.

Published and publicly verified:
- Source: https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.82 (2026-12-29T21:53:12Z).
- Central: https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.82 (2026-12-29T21:53:16Z).
- Source package revision: 5b086f68e2977b0549a72044a1eed0fca6b31347 (v0.0.82).
- Central main verified at b6b13629ade7d5c4c58cf1ae9908006d2af4bda7.

Both public ZIP/checksum downloads match the approved SHA. The central public
manifest matches version, source revision, asset URL and checksum; its registry,
catalog and package validators passed. Other five tool records and previous
published versions are unchanged. Source feature/m5-levels-panel was pushed and
fast-forwarded into main; subsequent source changes only document publication.
Fetch/compare final source main before completion. No production installations
were modified. User exposure4_01.exr and exposure4_02.exr remain untracked/local
and were deliberately excluded; all intended development/release files are saved.
M6 export-format expansion remains the next authorized plan, not shipped code.

# Save Displayed baseline, 0.0.81

Owner accepted 0.0.80 and deferred independent A/B Levels recipes alongside frame
ranges (M7). M5 now adds Save Displayed in a dropdown next to Save; Ctrl+S and the
main Save button retain their original-source behavior. The new callable API is
bpy.ops.renderview_pro.save_image(displayed=True, filepath=..., file_format=...).
The existing overwrite operator preserves displayed=True through confirmation.

Export contract: full active A/B RGBA with Levels, independent of channel
inspection and wipe/UI/checkerboard. PNG is 8-bit SDR sRGB with the effective scene
view/look/exposure/gamma baked. EXR is 32-bit adjusted scene-linear HDR without a
baked view transform. Native encoders preserve alpha. Output Properties color
management overrides are temporarily bypassed/restored for this export so PNG
follows the viewer. Data passes, failed Levels, loaded original paths and kept-slot
paths are rejected. Display export does not mark the original preserved for the
Open/Clear guard. Original pixels/files, notes, slot index and runtime recipe stay
unchanged. Save Original/Save As/Keep retain original-source semantics.

Windows and Blender file pickers follow the existing preference. Native Windows
format labels and Blender's filename/format footer explain PNG versus EXR.
Saving the pixel result does not serialize an editable Levels recipe. Owner has
deferred kept-image recipes, metadata/sidecars and recipe import/export to optional
M8 work. M5 exit criteria now cover original safety and pixel export; next active
work is M6 production-beta validation, starting with large-EXR responsiveness and
memory if authorized. Current 0.0.81 preview was accepted; no stable promotion.
Independent A/B is deferred to M7 by owner direction; all current Levels stay linked.

Validation: Windows Blender 5.2.5 LTS (5f2fd03c4701), isolated EEVEE image fixtures,
no scene render required. Actual PNG/EXR encoders match independent OCIO/Levels
references, including HDR and partial/zero alpha. A/B/wipe/channel exclusion,
source/slot path protection, explicit overwrite routing, original byte copy,
Windows chooser cancel/confirm routing (mocked OS boundary), real Blender picker
PNG/EXR execution/footer/cancel and source/slot/recipe preservation passed.
Header regression (Cycles) passed; prior 0.0.80 screenshot/Undo checks are reused.
Evidence: dist/save-displayed-validation.json, save-displayed-081.log,
save-displayed-picker-validation.json, save-displayed-picker-081.log, ui-header.log.
Blender picker review image: dist/save-displayed-picker.png.

Blender extension CLI built/validated dist/renderview_pro-0.0.81.zip. Isolated
package install/enable/uninstall evidence: dist/package-0.0.81.log. Artifacts are
local/ignored. No production profile or other repository was modified.

Baseline M5: bounded source/adjusted histogram; inline live EV/Black/Gamma/White,
mouse +/- and keyboard/wheel steps, bypass/reset and transactional cancellation;
shared A/B/wipe recipe, original Raw versus adjusted Display readouts. 0.0.80 fixed
first-edit display discontinuity by packing render-view previews in memory while
preserving generated-source display semantics. Preview assets are removed before
save/load/disable and rebuilt after Undo. See docs/levels-processing.md and the
changelog for processing/display contracts and evidence. Large-image performance,
unusual OCIO configurations and other platforms remain unverified.

Branch feature/m5-levels-panel remains local/uncommitted with no upstream,
based on main/origin/main 5bf6095 (0/0 after fetch). No unmerged remote branch work
was found. Existing changes and tests/exposure4_01.exr were preserved. Stable ZIP
0.0.74 remains untouched; no commit, push or promotion was authorized. Owner review
of 0.0.81 is accepted; production-beta validation remains pending.

# Stable 0.0.74 checkpoint and historical validation notes

The owner confirmed Settings Render, physical Ctrl+Enter and the replacement
custom Toolbar command `renderview_pro.start_render_queue`, then authorized
`#STABLE`. Promote the unchanged tested 0.0.74 package into stable and integrate
on main. No new release version, tag, GitHub Release or installer manifest change
is authorized by this checkpoint. BlenderStudioSetup's published 0.0.73 remains
unchanged until a separate release task.

Blender 5.2.5 LTS (`5f2fd03c4701`), disposable profiles: per-scene layout checks,
four actual EEVEE render routes, reuse/unminimize/reopen, saved position/size/50%
zoom, independent scenes, large-frame 100% default, and ZIP install/uninstall
passed. The owner supplies physical keyboard/focus acceptance. Automated tests
invoke the registered shortcut operator and verify focus requests rather than
require Windows to permit a timer-driven process to steal foreground focus.
Older timeout notes below are historical, not current product failures.

After stable synchronization, begin only the authorized M5 presentation slice:
an independently collapsible/resizable Levels panel immediately left of Slots,
hidden initially with remembered visibility/width, plus a viewer-scoped hotkey.
Histogram, processing, A/B adjustment recipes and export are separate later work.
Keep this M5 prototype on a development branch and out of stable.

# Historical 0.0.74 preapproval test notes

Uncommitted work on main changes Settings/viewer/native render entry points to
open or focus one shared viewer, adds Ctrl+Enter/numpad Enter on Blender's Screen
keymap, records normal window position per scene, and defaults fresh layouts to
effective render dimensions at 100% zoom. Zoom persistence now uses percentages;
common legacy ratio values are converted on read. Stable 0.0.73 and
previous ZIPs remain untouched. The user requested an unapproved 0.0.74 test ZIP
under dist for manual review, without committing or pushing. Built
`dist/renderview_pro-0.0.74.zip` with Blender's extension CLI; package validation
passed on Blender 5.2.5 LTS. This request explicitly permits packaging despite
the GUI blocker. No additional runtime validation was claimed or performed.

Blender 5.2.5 LTS (`5f2fd03c4701`), isolated factory startup: per-scene layout
unit check passed. The focused EEVEE GUI check passed Settings auto-open, a normal
render-sized window at 100%, and recording 50% zoom with explicit position/size.
It then timed out at stage 4: Ctrl+Enter was present in the user Screen keymap,
but simulated events did not start a second render. Keyboard dispatch remains
unverified/failing; minimized-window focus, closed-window restoration, the direct
viewer render route and large-frame/scene-switch checks were not reached.

Resume with `tests/ui_render_window_launch.py`, `dist/render-window-launch.json`
and its log. Diagnose the shortcut dispatch before claiming the whole
launch/restore behavior is fixed. Stopped per the user's request to defer
when issues occur. Earlier consolidation evidence below remains historical and
does not validate these new production changes.

# Consolidation validation cleared for stable integration

Material Browser primary main is repaired at 0d48167 and matches the approved published 0.1.8 payload. No 0.1.9 release is needed or requested. Previously blocked combined registration/routing, three-tool GUI, scene-reload popups and actual Space-key companion focus checks now pass on Windows Blender 5.2.5 LTS build 5f2fd03c4701 in isolated profiles. Earlier successful checks were reused; no comprehensive suite rerun was needed.

The scene-popup regression had an obsolete expectation when the RenderView provider is disabled; it now tests the explicit missing-provider message and direct bundled saved-layout compatibility separately. No production behavior was changed for that adjustment. Integrate the existing consolidation branch into main, push and fetch/SHA-verify before reporting STABLE. No version bumps, releases or repository deletions. Historical blocked/local statuses below are superseded by these results.

# Consolidation stable attempt - blocked

Owner requested #STABLE. Preserve intended consolidation changes on development branch consolidation/primary-checkouts; do not integrate them into main while Material Browser source conflicts prevent required combined workflows. Existing isolated test evidence remains valid; the latest pure suites passed. No version bump, tag, release, stable-archive replacement or repository deletion occurred. Fetch and compare the pushed development SHA before reporting SAVED; do not claim suite STABLE. Earlier uncommitted/LOCAL statements below are historical preparation notes.

# Render Controls coverage consolidation - local work

No rendering implementation or stable ZIP changed. Relevant legacy output menus,
source-scene/layer isolation, all size presets, percentage/unrelated-scene
preservation, and cleanup are covered by tests/ui_output_controls.py. Existing
ui_render_passes.py and ui_output_footer.py retain pass-capture and footer checks.
tests/window_settings_reload.py and tests/saved_settings_cleanup.py preserve
save/load and startup popup recovery coverage without Toolbar or nested clones.
Use a disposable factory-startup Blender profile. The saved-cleanup check requires
the fixture written by the reload check; do not use production scenes/profiles.

Preserved output-controls-verification.json and scene-settings-test.blend are in
ignored dist/consolidation-preservation/retired-render-controls/. They are historic
test artifacts, not distributable product assets. Checksums are recorded in
Studio Setup docs/agents/consolidation.md. Prior release records remain unchanged.


## Completed coverage validation

On Windows Blender 5.2.5 LTS build 5f2fd03c4701, disposable-profile output-controls
(Cycles/EEVEE), settings save/load, saved-popup recovery, independent native window
lifecycle/title/source preservation, settings runtime persistence, and synthetic
legacy-data migration passed. Six pure frame/output tests passed. Queue regression
passed actual tiny renders, camera locking, stop, cancellation handler, state
restoration and cleanup. Native interactive Escape cancellation remains manual.

All six legacy test files were evaluated: test_frames/test_output are ported to
test_settings_frames/test_settings_output; blender_runtime to settings_runtime;
blender_gui to ui_settings_lifecycle; blender_output_controls_gui to
ui_output_controls; blender_render_queue_gui to ui_settings_queue. Existing pass
capture and footer checks remain. The migration probe no longer imports a retired
provider; it persists equivalent legacy ID properties and verifies reload/migration.

Example from Toolbar's checkout, with an explicit relative path to this checkout:

```powershell
python scripts/run_blender_check.py <RenderView-checkout>/tests/ui_output_controls.py --blender <blender-executable>
python scripts/run_blender_check.py <RenderView-checkout>/tests/window_settings_reload.py --blender <blender-executable>
python scripts/run_blender_check.py <RenderView-checkout>/tests/saved_settings_cleanup.py --blender <blender-executable>
```

The helper isolates configuration/scripts/datafiles/temp paths and disables saving
preferences. Relative checkout location is supplied by the user; no drive is fixed.
The preserved retired .blend scene was copied, not used as a production fixture.
No primary rendering package code or approved stable archive changed.
