# Current checkpoint — owner-approved 0.0.74, M5 panel next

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
