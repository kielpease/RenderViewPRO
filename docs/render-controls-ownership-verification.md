# Render Settings ownership verification

**Status: CONDITIONAL.** RenderView PRO 0.0.71 owns an independent Settings implementation and has no runtime import or operator dependency on BlenderToolbar. Before deleting the Toolbar fallback, finish the phase-4 render lifecycle work, address the detached viewer's immediate-close crash, and verify the phase-5 route against real Toolbar layouts. Keep the standalone Render Controls package available until saved-project migration has been exercised on representative projects.

## Ownership and dependencies

| Surface | Owner and findings |
|---|---|
| Python and UI | The ported Settings controls, window host, native Properties launcher, frame parser and filename policy ship inside `renderview_pro/render_settings/`. The `_shared` name denotes bundled modules. They import local code, Blender APIs and standard-library Win32 helpers. The viewer continues to own its temporary Image Editor, header, sidebars, image buffers and slots. |
| Operators and assets | Both launchers, Settings queue/preset operators, and viewer tools register in RenderView PRO. The Settings controls use Blender's icons. Viewer PNG icons ship inside the extension. The Toolbar launch icon and layout entries belong to Toolbar. |
| Legacy bridge | `blender_render_controls` occurs in the RenderView PRO source as a stored scene-property name for migration and as an optional compatibility lookup. No import, registered legacy operator, legacy preference or runtime package is required to read the legacy saved data on the tested Blender build. |
| Lifecycle | RenderView PRO registers and tears down its own classes, callbacks, keymaps, preview assets and timers. Settings has its own queue and floating-host maintenance. The viewer has native observation, capture and viewer-monitor paths. The two complete and two cancel callbacks are distinct, not duplicate registrations. The standalone legacy add-on would add separate callbacks if enabled. Cross-ownership behavior under overlapping starts, file load and disable during a job needs the shared coordinator acceptance tests. |
| Current Toolbar route | Toolbar 1.0.11 already resolves `OPEN_RENDERVIEW` to `renderview_pro.open`. Its Render Settings action still resolves to `blender_render_controls.open` when that provider is enabled and otherwise uses its bundled `blender_toolbar.render_controls` panel. Installing 0.0.71 alone does not redirect that action. |

Future rendering work belongs in RenderView PRO. Toolbar owns button definitions, bindings and optional operator dispatch. Keep both action IDs and their saved aliases to preserve layouts. Any previously saved direct call to `blender_toolbar.render_controls` needs a thin forwarding shim or an explicit migration if that operator is removed.

## Settings and persistence

| Storage | Contents and migration |
|---|---|
| Native Blender scene and view layers | Render engine, scene camera, frame/current/range/step, output resolution/scale/path and format/media type, view-layer pass flags and native render options. Data lives in the blend file. Presets write native width/height, while the preset table is compiled into the Settings UI. |
| Native engine settings | Cycles scene device, sampling, adaptive sampling, denoise and tile size. EEVEE sampling and available ray tracing/reprojection/shadow fields. Blender's global Cycles backend and selected hardware devices are Cycles preferences. They do not belong to Toolbar or RenderView PRO. Save Blender Preferences to retain global device choices. |
| RenderView PRO scene group | `Scene.renderview_pro_settings` stores frame mode/list, filename separator, explicit camera lock, material override toggle/pointer and an import marker. This group persists with the blend file and does not reset when either window closes. First use can initialize a camera lock if none was selected. |
| Legacy per-scene group | `Scene.blender_render_controls` is the standalone provider's old property group, not a Toolbar preference. Migration reads saved values even without the provider, skips values already set in RenderView PRO and validates camera/material references. It leaves the original data intact. Migration is lazy on Settings open/queue start and viewer render. Open the new Settings on relevant scenes, review the lock and overrides, then save the blend. A new choice written only by the old tool after migration will not automatically update the migrated scene. |
| RenderView PRO preferences | Native-viewer policy, previous native display bookkeeping, Windows file-dialog choice and slot storage override live in Blender's add-on preferences. Keep the same extension ID and repository/module identity when upgrading. |
| Toolbar preferences and external files | Toolbar layout, action IDs/icons, shortcuts and preferences stay in Toolbar. No render-setting values were found in Toolbar preferences that need copying. RenderView PRO stores viewer geometry/zoom in `window.json`, Slots UI in `slots-ui.json`, and kept images/notes in the project library. These are viewer data, not frame queue presets. |

## Public launcher contract

| Interface | Call | Context |
|---|---|---|
| Full Render Settings | `bpy.ops.renderview_pro.open_render_settings('INVOKE_DEFAULT')` | Interactive Blender window. Dispatch from the intended source window/scene, preferably its 3D Viewport. A temporary viewer can resolve a non-temporary window with the same scene. No arguments required. This operator has no custom poll and rejects unsupported background invocations in its window host. Use invoke to open it. |
| RenderView PRO | `bpy.ops.renderview_pro.open('INVOKE_DEFAULT')` | Interactive window. Poll requires a window and a non-background Blender session. No arguments required. Opens or focuses the viewer without starting a render. EXEC_DEFAULT also works for this operator. |

Treat these existing identifiers as stable. For Toolbar, resolve lazily in the target context and do not import or enable RenderView PRO. This helper is intended for Toolbar's existing action-resolution path:

```python
def render_view_launcher(action):
    name = {
        "RENDER_SETTINGS": "open_render_settings",
        "OPEN_RENDERVIEW": "open",
    }[action]
    op = getattr(bpy.ops.renderview_pro, name)
    try:
        op.get_rna_type()
    except (AttributeError, KeyError, RuntimeError):
        return None, "Install and enable RenderView PRO to use this action."
    return op, None
```

Preserve `RENDER_CONTROLS` as the existing alias for `RENDER_SETTINGS`. After resolving the invoking window/area/region, check `op.poll()` and call `op('INVOKE_DEFAULT')`. Keep missing-provider handling confined to these actions. For layouts that call the old Toolbar operator directly, the forwarder should use the same resolver.

## Removal conditions and remaining verification

1. Fix the immediate-close race. In a disposable GUI, opening and closing the viewer in the same event-loop turn caused Blender 5.2.5 to crash. The backtrace points to the delayed `initialize_sidebar` callback dereferencing the closed window in `_viewer_area`. Retest rapid close/reopen, disable and file load before cutover.
2. Complete shared job event ownership and publication of the last successful Settings queue frame to A, preserving B. In 0.0.71, the observer deliberately skips owned Settings renders. They produce native results/sequence files and do not update viewer A. This is an approved consolidation deliverable still outstanding.
3. Verify the replacement Toolbar actions on a copy of a user layout, including the legacy alias and custom direct operator bindings. The old Toolbar fallback also exposes Blender's native **Render Animation** button. The port's **All Frames** is an image-sequence queue and rejects movie output. Native Blender Render Animation remains available through Blender's Render menu and shortcuts. Confirm the Toolbar workflow is acceptable before removing the fallback button path.
4. Dry-run migration on representative older projects, save a copy and reopen with legacy Render Controls absent. Verify native preferences and layout persistence on the user's production installation before retiring the legacy installer. Confirm private-source release provenance before public or stable distribution.
5. V-Ray is unsupported by the Settings queue's engine allowlist. No V-Ray rendering/UI compatibility is claimed. Cycles and EEVEE are the tested scope. Manual coverage still includes physical Esc cancellation during production renders, multi-monitor and high-DPI windows, other Blender builds/platforms, and interruption of an active queue by file load or add-on disable.

## Test results

Windows, Blender 5.2.5 LTS, build `5f2fd03c4701`. The tests used isolated Blender user directories and disposable scenes. The current extension ZIP was installed from disk for the compatibility matrix.

| Check | Result |
|---|---|
| Toolbar installed and enabled, installed and disabled, and absent from the add-on search path | Both windows opened in all three configurations. Settings opened without the viewer. Viewer launcher reuse, closing each window, and two RenderView PRO disable/enable cycles passed when the window was allowed to initialize. |
| Handler cleanup | Each mode registered one render-init, one render-pre, two render-complete and two render-cancel handlers under RenderView PRO. Disabling removed all of them. Re-enabling restored the same counts. |
| Scene reopen, restart and upgrade | Saved a 0.0.70 scene and isolated preferences, restarted Blender and installed 0.0.71 in the same extension repository. Verified explicit camera, material override, frame mode/list, separator, resolution/scale, EXR format, Cycles/EEVEE samples and two viewer preferences. Verified configured scene values again after the window cycle and repeated enable/disable. |
| Removing Toolbar | Saved scene and preferences with Toolbar enabled, removed only the disposable Toolbar copy from Blender's add-on path, then restarted. Its operator was unavailable and the RenderView PRO scene settings and tested preferences survived. Blender logged a missing module for its stale enabled-Toolbar preference entry. |
| Legacy migration | Saved a legacy scene, disabled the standalone add-on, reopened and migrated. Verified frame settings, camera and material pointers, untouched native output format and preservation of later edits on another save/reopen. |
| Native engines | Factory GUI queue ran current source without Toolbar. Actual Cycles/EEVEE renders, Custom/Single/All modes, file naming and output, fixed camera despite markers, source-scene restore, close while queued, stop-pending and cancellation callback passed. Toolbar compatibility matrix exercised both windows and registration, not every engine/Toolbar combination. |
| Immediate close | Failed when the viewer was opened and closed before the deferred sidebar initialization. The standard matrix passed with an event-loop delay between open and close. |

Logs are under `dist/ownership-audit-*.log`; the migration probe recorded its result in `dist/consolidation-phase3-migration.log`. The audit did not change the shipped code, production installations or stable ZIP.
