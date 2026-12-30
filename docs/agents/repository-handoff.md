# Released 0.0.88 - December 30, 2026

Owner reviewed exact ZIP 0.0.88, reported the current build looked good, and issued
#STABLE/#RELEASE. M6 is complete for Cycles/EEVEE only; M7/M8 remain future work.
The exact approved archive was promoted without rebuilding; SHA-256:
938ae29bf41e153f2026dbcb73784c580037c4fac20de15ae5b5f93fba192c80.

Source release: https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.88
Source published: 2026-12-30T19:56:13Z
Central release: https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.88
Central published: 2026-12-30T19:56:44Z
Stable source/tag payload: 31497c1fc219aefb575882b4e22b36bc4555b73b / v0.0.88.
Central catalog main: 8ca1b31a5f02c8e9e373a7154b70ff4d34191bc5, pushed/fetched SHA-verified.
Both public ZIP and checksum downloads matched before updating the catalog; the
public catalog identifies the correct version, URL, SHA and release source.

Fresh isolated Windows Blender 5.2.5 LTS (5f2fd03c4701) release checks passed:
actual Cycles/EEVEE region render/restore, Levels/A-B/wipe/original safety,
Save Displayed and exact-ZIP validation/install/enable/uninstall. Earlier relevant
encoder/native-picker/pass-restart/migration/cleanup/UHD checks were reused where
inputs are unchanged. All 43 package files match committed source (text line
endings normalized only for Git comparison). Registry/catalog/package validators
passed centrally; other five catalog records and prior assets are unchanged.

General manual review is owner-reported; exact manual test date/procedure and
specific physical Cancel coverage were not separately recorded. The native Cancel
X automation did not confirm it; retain that validation limitation alongside other
platform/monitor/OCIO/advanced Live EEVEE limits. Do not claim those checks passed.

Source main and development/m6-production-beta are synchronized to the same
publication records after the final push/fetch checks. Preserve the three untracked user EXRs. No production
profile or unrelated tool/source repository was modified. Final source push/fetch
and tag comparisons are recorded by the release completion audit. Historical
local-only/unapproved notes below are superseded by the current owner approval.

# Historical unified-path development - 0.0.88

The owner's saved scene retained C:/Program Files/Blender/tmp because 0.0.87
recognized only /tmp and RNA defaults. Recognize explicit legacy install tmp
paths (binary parent and ProgramFiles[/x86]/Blender/tmp), case-insensitively.
Initialize before floating-window reuse so reopening Settings repairs the path.
Keep genuine custom output paths/prefixes.

Shared output_paths.directory now seeds all viewer export pickers from scene Save
To, including imported images; imported names/format defaults stay intact. Settings
shows the resolved folder below its portable // field. Picker invocation creates
the chosen folder; drawing/initialization does not. Explicit destinations supplied
to execute and source-protection rules are unchanged.

New storage_paths module and File Locations preferences expose actual default
Unsaved Images/Unsaved Slots paths under system temp/Blender/RenderViewPRO/Images
and Slots. Unsaved slots use unique session children; changing the base does not
move/discard the active session. First-save migration and saved slot libraries are
unchanged. This supersedes 0.0.87's persistent unsaved-render fallback per owner
direction. Installer/first-run storage setup and broader migration remain M8.

Isolated Windows Blender 5.2.5 LTS (5f2fd03c4701): output-defaults-088.json passes
legacy absolute paths, project/Save As/defaults/custom prefixes and native writing.
unified-paths-088.json passes configurable roots, retained current session,
first-save slot migration, all three viewer save routes, native-picker directory
arguments, actual Blender File View, reused Settings legacy correction and source
byte preservation. Initial test compared a now-relative image path directly;
using bpy.path.abspath after Save As fixed that test-only issue. Existing migration
failure/rollback/retry/passes/notes regression passed in m6-088-slots-migration.log.

All work remains local/uncommitted on development/m6-production-beta, base/upstream
16ecbde. Preserve user EXRs. No production profile, approved stable ZIP or other
repository changed; no commit/push/public release authorized.

Exact 0.0.88 CLI build/validation and ZIP install/enable/uninstall passed, including
installed default preference values and customized root lookup (dist/build-0.0.88.log,
validate-0.0.88.log, package-0.0.88.log). All 43 package files match source.
SHA-256: 938ae29bf41e153f2026dbcb73784c580037c4fac20de15ae5b5f93fba192c80. Stable 0.0.82 and prior test ZIP unchanged.

# Previous output-default revision - 0.0.87, local owner-review build

Owner requested storage recommendations, project-folder render-output defaults,
an unsaved central fallback and a future installer setting. Kept slots were not
moved: saved projects remain beside the blend under RenderViewPRO/<file.blend>/;
unsaved slots remain TemporaryDirectory libraries that migrate on first save.
Existing Storage Base Override selects another project library, not automatic
migration of saved libraries. Installer/first-run storage/migration is optional M8.

Render Settings now initializes only blank/factory or unchanged managed defaults.
Saved blend files use `//`; unsaved Windows scenes use LOCALAPPDATA/Blender/
RenderViewPRO/Renders/Unsaved. macOS/Linux providers use their per-user data roots
but have not been runtime-tested. No directory creation during initialization/draw.
Explicit custom paths remain; first save moves the managed fallback to `//`, and
Save As resolves relative to the new blend folder. Hidden auto_output_directory
tracks management; handler is owned and cleaned up by Render Settings registration.

Installed factory output on Blender 5.2.5 LTS is /tmp with Windows separators,
despite the RNA declared default being //. Both are recognized as defaults.
Validation under disposable dist profiles on 5.2.5 LTS (5f2fd03c4701): path defaults,
first save, Save As, custom preservation, blank/fresh scenes and native sequence
write passed (output-defaults-087.json / m6-087-path.log). Existing actual Cycles/
EEVEE output-controls and render-queue regressions passed (m6-087-output-ui.log,
m6-087-queue-ui.log). The first output-controls invocation lacked its required
event-simulation flag; rerun with that flag passed. No product workaround needed.

Local uncommitted work on development/m6-production-beta, base/upstream 16ecbde;
no commit/push/stable replacement, production installation or other repo changes.

Exact 0.0.87 CLI build/validation and ZIP install/enable/uninstall passed (dist/
build-0.0.87.log, validate-0.0.87.log, package-0.0.87.log). All 42 package files
match source. SHA-256: ca7a8b6eed6fff93f02440fa4a69a60ec478eedfa7fd6521a6893933f47dcb22. Stable 0.0.82 and previous test ZIP unchanged.

# Previous file-options revision - 0.0.86, local owner-review build

Owner confirmed 0.0.85 looked good except free-floating Open/Save menu placement.
Toolbar arrows now use native anchored popovers with one chevron and active
highlight, keeping options below the toolbar. Both panels reuse existing Menu.draw
functions and INVOKE_DEFAULT behavior. Retain the callable legacy file_menu
operator for external compatibility; the toolbar no longer invokes it.

Isolated Windows Blender 5.2.5 LTS (5f2fd03c4701) UI checks pass: both popup bounds
below HEADER, same-arrow toggle for both, Escape and outside-click dismissal.
Evidence: dist/file-options-086.json, m6-086-ui.log and screenshots under
dist/file-options-086/. Early synthetic click attempts failed when mouse movement
and button events were queued together; separate native UI ticks resolved the
test-driver timing issue without changing file operations.

Version 0.0.86 is a local test ZIP; development/m6-production-beta is still based
on upstream 16ecbde with prior local work preserved. No commit/push/public release,
stable replacement, production-profile change or other-repository modification.
Scope is only toolbar dropdown presentation; prior pending checks are unchanged.

0.0.86 extension CLI build/validation and exact-ZIP install/enable/uninstall passed
(logs under dist: build-0.0.86.log, validate-0.0.86.log, package-0.0.86.log). All
41 packaged files match source. SHA-256: bddecb7baaa436549da74c124826a889c1ac7e63594487da66aa1b4c1d22e1ce.

# Previous viewer revision - 0.0.85, local owner-review build

Owner requested rollback of buggy scene focus, paired Settings/viewer activation,
a simpler dotted-box Play icon, and no idle bottom strip. Implemented locally on
development/m6-production-beta, base/upstream 16ecbde. No commits or pushes.

Removed scene_window_focus preference and scene-window enumeration/maximization.
window_focus now handles only current-process viewer + Render Settings native
frames, placing the partner behind the selected window without foreground calls,
main-scene changes or permanent topmost flags. Native/non-Windows behavior is
otherwise unchanged; physical desktop activation is for owner review.

Job TOOL_HEADER visibility follows actual RENDER activity. It is flipped to the
bottom when shown and fully hidden when idle; no Ready/checkmark. Overlay bottom
reservation ignores hidden strips so Inspector/Slots/Levels/wipe reclaim space.
Region icon is now an original dotted box with a smaller Play triangle.

Isolated factory Blender 5.2.5 LTS (5f2fd03c4701), actual CPU Cycles test passed:
paired native stacking both directions, untouched main scene position/size/state,
D handling, bottom progress while rendering, complete idle-strip removal, and
Inspector/Levels bottom reservation. Evidence: dist/viewer-polish-085.json,
m6-085-ui.log and screenshots under dist/viewer-polish-085/.
Geometry check permits Blender's 3-pixel native area-border refresh; header height
remains unchanged. No production setup, stable artifact or other repo modified.

Prior native Cancel-click issue is still unresolved, not fixed or newly validated.
The focused script retains its reproducer behind --check-cancel; the default
0.0.85 check covers only this revision's changes. Owner review remains required.

Exact 0.0.85 extension CLI validation and install/enable/uninstall passed. Logs:
dist/build-0.0.85.log, validate-0.0.85.log, package-0.0.85.log. All 41
packaged files match source bytes. SHA-256: 26f13c9d08e3af5cf121ac9718133be1c21b25b194d28a5479ef214e33fedaa5.

# Previous viewer polish - 0.0.84, local owner-review build

Owner requested UI/window polish on top of the preserved 0.0.83 development work.
Branch/upstream remain development/m6-production-beta at 16ecbde; all changes are
local and uncommitted. No push/public release/stable replacement is authorized.
Preserve the user's untracked EXRs, including tests/TempScene_01.exr.

0.0.84 adds consistent file-dropdown buttons, compact A beside A/B, a dotted-box
teapot region icon, viewer-only D/Annotate suppression, and Windows preferences
for bringing the scene forward/restoring or maximizing behind the selected viewer
or Render Settings. Only current-process frames are considered; ambiguous multiple
main windows are skipped. No permanent topmost flag is set. Physical focus remains
OS controlled; timer-driven foreground activation was denied in the test harness.

Native percentage/Cancel moves to a reserved bottom TOOL_HEADER, flipped using
Blender's supported region operator. Native theme/overlay rendering is retained;
no global theme changes. Inspector, Slots, Levels and wipe reserve its overlap.

Blender 5.2.5 LTS (5f2fd03c4701), factory/disposable profiles under dist:
- Actual Cycles render: bottom native progress visible; invariant top-header
  geometry; D/D+click routing; actual scene restore/maximize and selected-panel
  native stacking passed. Evidence: viewer-polish-084.json and screenshots under
  dist/viewer-polish-084/.
- UNRESOLVED: the added native Cancel click check failed (render completed).
  Both simulated events and own-window native messages failed to confirm it.
  Cause is not established; do not claim cancellation works. Per owner instruction,
  stop further investigation and request manual X verification with this test ZIP.
  tests/ui_viewer_polish.py intentionally retains the failing assertion.
- Levels/A-B/wipe/inspector/Keep/Save Original/typing/bypass/cleanup regression
  passed (m6-084-levels-ui.log). Its short-window geometry assertions now respect
  the existing 340-unit threshold where controls are neither drawn nor hit-tested.
- Extension CLI build/validation and exact-ZIP install/enable/uninstall passed:
  build-0.0.84.log, validate-0.0.84.log, package-0.0.84.log under dist.

0.0.84 remains a local test build with the Cancel validation issue, physical focus
and owner visual acceptance pending. Stable 0.0.82 and the 0.0.83 test ZIP remain
unchanged. No production Blender profile or other repository was modified.

# Prior M6 development - 0.0.83, local owner-review build

Branch development/m6-production-beta, base/upstream 16ecbde. This turn adds local
quality settings, confirmed recovery cleanup and a cache-retention fix; no commit,
push, stable replacement or public release is authorized. User test EXRs remain
untracked/preserved. Stable/catalog 0.0.82 is unchanged. Development manifest is
now 0.0.83 to avoid reusing the published version for different payload bytes.

JPEG quality defaults 95; WebP defaults lossless with optional lossy quality 90.
Preferences apply to both picker routes; same-format originals stay byte-copied.
Windows common-dialog tests exercise actual Save accept/cancel for five formats,
Open accept/cancel and overwrite Yes/No, targeting only their own process. The
native test driver required task-dialog button clicks rather than command IDs;
no add-on change was needed for native dialogs. All final native checks pass.

Cleanup is explicit/manual, never automatic. Slot storage exposes a preview and
confirmation. Current/previous indices and loaded image bundles are protected;
only canonical orphan assets are eligible. Unknown/link/junction/mixed folders
are skipped; corrupt indices and stale token/library changes stop deletion. Disk
use can grow until the user runs cleanup. UI cancel/execute and transaction safety
checks pass. No current/previous index is rewritten by cleanup.

UHD testing found stale preview IDs retained by native users==1 counts without
real users. Eviction now protects all editor spaces, actual datablock references
and fake users, removing unused stale previews. Actual 3840x2160 EXR edits measured
0.524/0.510/0.508 s; peak process working set 1,382.7 MiB and ~605.8 MiB after
teardown; owned cache/sample buffers clear. This is hardware/image dependent and
does not measure GPU VRAM. Actual 1920x1080 EEVEE factory scene with three auxiliary
passes stored 2,464,957 bytes total, 1,778,972 pass EXR bytes. Not a production size
estimate. Evidence: large-levels-validation.json and pass-size-validation.json.

Other fresh passing evidence under dist: m6-083-reference.log, m6-083-storage-
reference.log, native-file-dialogs-validation.json, cleanup-ui-validation.json,
save-displayed-validation.json, levels-adjustments-validation.json,
render-window-launch.json, pass-storage-restart-{create,verify}.log and
ui-passes-{CYCLES,BLENDER_EEVEE}.log. Blender File View Open and client-header hover
passed. Header test excludes OS decorations; other monitor/DPI layouts and the
intermittent native title-frame line remain owner visual checks. V-Ray/macOS/Linux
and unusual configurations are unverified; no production profile/plugin loaded.

Blender extension CLI build/validation and exact-ZIP install/enable/uninstall
passed in a disposable Blender 5.2.5 LTS profile. Evidence under dist:
build-0.0.83.log, validate-0.0.83.log and package-0.0.83.log.
Development ZIP: dist/renderview_pro-0.0.83.zip; SHA-256:
0e9c69bca6d64fb7c5fd7af7f209a89df7a107e8cff3b1c675a2fd88c4ce4e1a.
Owner review is the remaining M6 acceptance gate; do not promote/release this ZIP
without separate approval. M7/M8 deferred scope remains unchanged.

# Prior synchronized M6 checkpoint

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
wipe/region affordances; its PNG export is 8-bit and EXR is 32-bit float. M6
format expansion is now the active first task: source code supports PNG 16-bit,
TIFF 16-bit, EXR 32-bit, JPEG 8-bit RGB, and WebP 8-bit RGBA for Open/slot import
and save routes. Blender 5.2.5 LTS API/encoder probes confirmed available format
settings and actual PNG/TIFF bit depths. Render save dialogs now suggest the
current `.blend` basename, falling back to the scene name for unsaved projects;
imported images retain their source filename. The focused `tests/ui_save_dialog.py`
check passes Save Original, format conversion and Save As with this filename.
`tests/export_formats.py` and
`tests/ui_save_displayed.py` pass, including encoded-bit-depth headers, color/alpha
checks, suffix aliases, selector enums, source protection, overwrite behavior and
byte-copy preservation. `tests/ui_open_dialog.py` passes after making its mocked
Windows/Blender dialog routing explicit; the Blender File View exercised PNG,
EXR, JPEG, WebP, TIFF, All filters, selection, cancel and preservation. The
development ZIP passes extension validation and isolated install/enable/uninstall
smoke testing. Native Windows picker interaction still needs manual verification.
This local work is not in the approved stable ZIP. M6 kept-pass persistence is
also in progress: Keep stages pass EXRs and a manifest beside the slot, selection
restores the pass menu, and missing/corrupt pass data leaves Combined available.
Cycles and EEVEE integration, partial-write rollback, temporary-to-project
migration, slot-removal recovery and a two-process Blender restart round trip
pass. Capacity replacement also passes with pass-sidecar restore and displaced
asset retention. A synthetic eight-visible-plus-one-displaced fixture totals
26,511 bytes; it is not representative of production render sizes. Since
replacement/removal retains assets, repeated use can grow storage without a
bound. A cleanup/recovery policy and real pass-size review remain open.
Independent A/B remains M7. Optional layered PSD export is now recorded under M8,
with multilayer EXR retained as the fidelity format. Source remains independent of
Toolbar.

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
M6 export-format expansion is in progress locally; no M6 code is shipped or stable.
Local Blender 5.2.5 LTS (`5f2fd03c4701`) checks: `tests/export_formats.py` passed
PNG16/TIFF16/JPEG/WebP/EXR encoders, suffix aliases and registered format selectors;
`tests/ui_save_dialog.py` passed `.blend` basename defaults for Save Original,
conversion and Save As. `tests/ui_save_displayed.py` passed all five output formats and existing protection
checks; `tests/ui_open_dialog.py` passed the Blender File View filter stage,
selection, cancel and preservation checks. Extension validation and
`tests/package_smoke.py` passed. `tests/slot_store_probe.py` passed pass EXR/
manifest round-trip, missing-pass recovery and transaction rollback.
`tests/ui_render_passes.py` passed kept-pass selection/reload in Cycles and EEVEE.
`tests/slots_migration_probe.py` passed pass-sidecar migration and rollback.
`tests/pass_storage_restart.py` passed create/verify in separate Blender
processes. `tests/slot_store_probe.py` passed pass-aware capacity replacement;
the synthetic library fixture totals 26,511 bytes, with displaced assets
retained for recovery. Native Windows picker interaction and a real-render
storage review remain open. Development archive:
`dist/renderview_pro-0.0.82.zip`; stable/renderview_pro-0.0.82.zip was not touched.
M8 optional enhancement now includes layered PSD export for multipass renders,
subject to validating the available encoder and each pass's data/bit-depth limits.

# Owner review before M6 â€” 2026-12-29

The owner reviewed and approved M5, including Levels, histogram, linked A/B,
Save Displayed and the 0.0.82 interaction polish. Current Render Info, Pixel
Inspector, region tools and Live EEVEE Preview are accepted; their old follow-up
items are closed. Existing platform/engine limitations remain documented as
unverified behavior, not active feature requests. Custom compositor pass capture
is out of scope. The owner requested persistent captured auxiliary passes in
kept slots; add that work to M6 alongside format expansion and production-beta
validation. The approved stable ZIP remains unchanged. M6 source, test and agenda
changes are preserved on development/m6-production-beta. They are not a stable
promotion; the pre-existing tests/TempScene01.blend edit remains local and is
excluded from the commit.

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
