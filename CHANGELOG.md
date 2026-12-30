## 0.0.88 - owner-approved stable/release (2026-12-30)

- Published verified, identical ZIP/checksum assets in [RenderViewPRO](https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.88) and [BlenderStudioSetup](https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.88); the public central catalog points to the approved archive and source tag.

- Owner reviewed the exact 0.0.88 test ZIP and authorized #STABLE/#RELEASE. M6 is accepted for Cycles/EEVEE only; remove other-engine development from the active agenda. Preserve the accepted archive bytes and prior published versions.
- Since 0.0.82: PNG16/TIFF16/EXR32/JPEG/WebP, quality preferences, kept auxiliary passes/recovery cleanup, Levels cache correction, viewer grouping/toolbar/progress polish, anchored file options and shared/configurable save paths.
- Focused release checks use isolated Windows Blender 5.2.5 LTS (5f2fd03c4701). Owner-reported approval is separate from automation. Native Cancel click automation remains unconfirmed; unusual OCIO/monitor setups, other platforms and advanced Live EEVEE behavior remain limitations.

## 0.0.88 - Shared save folders and temporary-folder preferences (2026-12-30)

- Recognize legacy absolute Blender install `tmp` paths, including `%ProgramFiles%/Blender/tmp`, as old defaults. Repair them to the blend folder even when reusing an already-open Settings window. Keep other custom paths/prefixes.
- Render Settings and viewer Save Original/Save As/Save Displayed now share one destination-folder resolver. Saved projects default to `//`; custom Save To directories/prefix parents seed both file-picker routes. Show the resolved folder below Save To.
- Add a File Locations preference group with populated, editable Unsaved Images and Unsaved Slots folders, defaulting to `%TEMP%/Blender/RenderViewPRO/Images/` and `Slots/`. Unsaved slot sessions use unique child folders; changing the base retains the active session until save/close. Saved slot locations and first-save migration remain intact.
- Windows Blender 5.2.5 LTS legacy-path, shared-picker, custom-prefix, configurable-temp, first-save migration and source-preservation checks passed. The initial source-byte check needed Blender's relative-path resolver after Save As; corrected the test only. No production profile or existing saved slot library moved.

## 0.0.87 - Project-relative render output defaults (2026-12-30)

- Initialize Render Settings Save To to the saved blend folder using Blender's portable `//` directory. Unsaved scenes use a persistent per-user central folder: Windows `%LOCALAPPDATA%/Blender/RenderViewPRO/Renders/Unsaved`, macOS Application Support, or Linux XDG data home. No directory is created merely by opening the dialog.
- Replace only blank/factory output or an unchanged previous automatic default. Preserve custom paths and prefixes. First save switches managed unsaved output to `//`; Save As follows the new project folder. Initialize at Settings invocation and queue start, outside drawing.
- Kept slot storage is unchanged. Add installer/first-run storage preferences and migration to optional M8 scope.
- Isolated Blender 5.2.5 LTS path/first-save/Save As/custom preservation and native sequence-write checks passed, as did actual Cycles/EEVEE output-controls and queue regressions. Stable remains 0.0.82.

## 0.0.86 - Anchored file options (2026-12-30)

- Replace cursor-positioned toolbar Open/Save menus with native button-anchored popovers. A single chevron highlights while open; options appear below the header. Clicking the same arrow toggles closed; Escape and outside clicks dismiss the popover.
- Reuse existing Open/Save menu drawing so image targets, export choices and operator invocation stay consistent. Keep the legacy file-menu operator callable for compatibility.
- Actual Blender 5.2.5 LTS UI checks passed for both popup bounds below the toolbar, both same-arrow toggles, Escape and outside dismissal. Synthetic mouse move/press/release must use separate UI ticks to match normal input timing. Development ZIP only; stable 0.0.82 is unchanged.

## 0.0.85 - Paired windows and idle layout (2026-12-30)

- Remove the experimental scene restore/maximize preference and behavior. Activating the viewer or Render Settings raises its partner behind it without changing the main scene window or forcing foreground activation.
- Replace the detailed teapot with a smaller Play/render arrow inside the dotted region box.
- Show the bottom native job strip only during rendering. Remove Ready/checkmark and reclaim the bottom for Inspector, Slots, Levels and wipe after completion.
- Isolated Blender 5.2.5 LTS actual Cycles checks passed for paired native stacking, unchanged main-scene geometry/state, render-only progress and complete removal/reclaimed Inspector space afterward. Physical desktop activation remains owner review. The prior Cancel-click validation issue remains open; this revision does not claim a fix.

## 0.0.84 - Viewer polish development review (2026-12-30)

- Match Open/Save dropdown buttons to their neighboring controls; simplify home A to align with A/B. Replace the region icon with an original dotted-box teapot.
- Suppress Blender's temporary D/Annotate shortcut within the viewer canvas/header, including D+click. Other editors retain their native bindings.
- Add Windows Scene Window Behind Panels preference: Bring Forward (default), Bring Forward and Maximize, or Leave Unchanged. On viewer/settings activation, raise one identifiable main scene window behind the selected panel without permanent topmost flags. Multiple ambiguous main windows are skipped; Windows controls foreground permission.
- Move the native render percentage and Cancel X to an always-reserved bottom tool-header strip. The top toolbar no longer replaces Play with the expanding job widget. Keep native theme rendering; no global theme changes. Pixel Inspector, Slots, Levels and wipe controls reserve the bottom strip.
- Development ZIP only; stable 0.0.82 and existing 0.0.83 test ZIP remain unchanged.
- Validation: package build/validation/install/removal and Levels/A-B regression passed. Actual Cycles progress placement, D handling, scene restore/maximize and native stacking passed. Automated bottom-X clicks did not cancel the render; owner verification and physical focus testing remain open. Stop further Cancel investigation per owner direction.

## 0.0.83 - M6 development review (2026-12-30)

- Integrate the saved M6 PNG16/TIFF16/EXR32/JPEG/WebP routes and kept-pass persistence into a uniquely versioned development ZIP; stable 0.0.82 and published assets stay unchanged.
- Add export quality preferences: JPEG 95 default, WebP lossless default, optional lossy quality 90. Verify actual native encoder modes and restore scene output settings. Same-format originals remain byte-copied.
- Add confirmed older-recovery cleanup with space preview. Protect current/previous indices and loaded image bundles; skip unknown/link/mixed-content paths and reject corrupt indices or stale previews. No automatic deletion or index mutation.
- Fix stale Levels preview retention caused by Image Editor user counts without real references. Preserve all image-editor spaces, fake users and actual datablock references. UHD EXR edits measured 0.51-0.52 s with owned buffers released; peak process working set 1,382.7 MiB on the fixture.
- Actual HD EEVEE multipass bundle measured 2,464,957 bytes total (1,778,972 auxiliary EXRs) on a simple factory scene, not a production-size estimate. Native Windows accept/cancel/overwrite, Blender file-picker, cleanup dialog, migration/restart, Cycles/EEVEE kept passes and render-window checks passed. Client-header hover did not reproduce a new dark row; OS title frame/other monitor layouts need owner review.

## 0.0.82 - owner-approved stable (2026-12-29)

- Published verified assets in both [RenderViewPRO](https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.82) and [BlenderStudioSetup](https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.82); central catalog points to the identical approved ZIP and source revision. Prior releases remain available for rollback.

- Owner approved the exact 0.0.82 ZIP for stable/release and confirmed manual testing. Includes the M5 Levels/histogram and Save Displayed work described in 0.0.75-0.0.81 below, plus wipe/region polish. M6 formats are planned, not included.
- Release validation cleared the prior region-render blocker: the old test window was too small for its 800% zoom gestures. Fix only the test canvas and add an in-bounds event guard; actual EEVEE and Cycles render/cancel/patch preservation checks pass. The approved add-on ZIP remains byte-identical.


- Agenda only: add M6 export-format expansion (JPG, WEBP, TIFF; PNG/TIFF 16-bit defaults; retain EXR 32-bit float). Installed API depths verified; no implementation/version/build change yet.

- Add a three-dash grip inside vertical and horizontal wipe handles.
- Make the existing render-region edge-resize interaction discoverable with four midpoint handles, high-DPI-scaled hit targets and directional resize cursors. Preserve corner resizing, interior movement, image-bound clamping and Esc cancellation. Keep tool cursors stable across timer ticks and restore them when leaving the tool.
- Blender 5.2.5 LTS isolated screenshot/native interaction checks passed for both wipe orientations, all four edges, corners, interior movement, clamp/cancel, cursor restoration and unchanged original buffers/files/slot index. No rendering/merge logic changed. Promoted unchanged as stable 0.0.82; M6 is still pending.

## 0.0.81 - Save Displayed (development only)

- Agenda update: owner deferred editable recipe persistence, metadata and .levels.json sidecars to optional M8 work. M5 exit criteria now focus on original safety and adjusted-pixel exports; next active work is M6 production-beta validation. Documentation only; no new package/version.

- Add Save Displayed to a dropdown beside the existing Save button. Export the full active A/B RGBA with Levels: PNG bakes the SDR sRGB view, EXR preserves adjusted 32-bit scene-linear HDR. Retain alpha and exclude UI, checkerboard, wipe and channel inspection. Windows/Blender pickers follow the current preference; format policy appears in the picker.
- Reuse exclusive creation and explicitly confirmed atomic replacement. Protect loaded original/kept-slot paths; reject failed Levels and data passes. Preserve source pixels/files, slot notes/index, recipe, scene/output settings, Save Original and Keep. Display exports do not mark originals preserved for Open/Clear protection.
- Blender 5.2.5 LTS isolated real PNG/EXR reference comparisons, alpha/HDR, original protection, A/B/wipe/channel exclusion, overwrite/cancel, native Blender file-picker execution/footer, header and ZIP build/validation/install/uninstall checks passed. Windows OS dialog routing used mocks; physical Windows dialog behavior reuses the existing implementation.
- Defer independent A/B Levels recipes to the future frame-range tasks by owner direction. Recipe persistence and metadata remain pending; this slice bakes pixels only. Stable remains 0.0.74.

## 0.0.80 - preserve render-view settings in Levels (development only)

- Fix the brightness discontinuity on the first non-neutral Levels edit. Blender's generated-image display path ignores View as Render; preview float buffers are now packed in memory as FILE images when the source uses render-view settings. Keep the source's scene transform/look/exposure/gamma without disk writes or original changes. Directly assigning FILE would discard the buffer and is not used.
- Match the native generated-source exception in Pixel Inspector display calculations. Generated originals continue to use their original default display path.
- Add actual screenshot regressions for AgX/Filmic with scene look/exposure/gamma, render-view disabled and generated-source cases; add explicit gamma/HDR and distinct Black/White endpoint checks. Gamma above 1 brightens values between 0 and 1 and compresses values above 1. Increasing either input Black or White can darken midtones, with different anchored endpoints.
- Blender 5.2.5 LTS screenshot continuity (zero measured neutral delta), formula/endpoint, linked A/B/wipe, original safety, save/reopen, actual Undo and disable checks passed; extension CLI build/validation passed. Development only; stable remains owner-approved 0.0.74. Adjusted exports and recipe persistence remain pending.

## 0.0.79 - mouse Levels increments (development only)

- Add -/+ buttons beside all four inline Levels values, using the same validated live-preview path as wheel/arrow editing: Exposure 0.1 EV, Black/White 0.01, Gamma 0.05. Invalid steps retain the previous value. Clicking a step completes it without leaving a text edit open.
- Blender 5.2.5 LTS isolated mouse +/- hit-region/live pixel checks, keyboard edit/cancel, original safety and linked A/B/wipe passed; extension CLI build/validation passed.
- Save/Keep remain original-only and Levels recipes remain session-only; adjusted export and durable recipe storage are still later M5 steps. Stable remains 0.0.74.

## 0.0.78 - inline live Levels controls (development only)

- Move Exposure, Black, Gamma and White directly into the Levels dock; no separate adjustment popup is needed. Shorten the histogram as space decreases. Add click/type, wheel/arrow steps, Tab, Enter and Esc/right-click cancellation with keyboard capture while editing.
- Enable preview by default at neutral values. Valid edits update the image immediately; invalid or partial numeric input cannot mutate the active recipe. Reset returns to neutral with preview enabled; Preview ON/OFF retains values. Originals, scene settings, linked A/B and original-only exports retain their existing behavior.
- Blender 5.2.5 LTS (5f2fd03c4701) isolated native typing/live pixel update, cancellation/invalid input, compact layout, A/B/wipe, original safety, saved-file cleanup, math and ZIP install/uninstall passed. Development ZIP only; stable remains owner-approved 0.0.74.

## 0.0.77 — non-destructive Levels preview (development only)

- Add native numeric exposure EV, black point, gamma and white point controls through Adjust or the panel's numeric rows, with enable/bypass and reset. One session recipe is linked across A/B and SDR wipe; independent recipes remain later work.
- Process scene-linear RGB before Blender's view transform: exposure, black/white remap, signed gamma. Preserve signed/HDR values, alpha and originals. PREMUL is unpremultiplied/repremultiplied for color work; data passes bypass Levels. See `docs/levels-processing.md` for the exact formula and limits.
- Histogram labels distinguish original and adjusted buffers. Pixel Inspector keeps Original Raw separate from Display + Levels. Active effects remain indicated when the panel is hidden. Save Original, Save As and Keep remain source-based; adjusted exports and durable recipes are not added yet.
- Own/clean derived preview buffers, protect live and newly returned buffers from cache eviction, exclude derived assets from project saves, and rebuild after actual scene Undo. Native/reference checks passed on Blender 5.2.5 LTS (`5f2fd03c4701`), including original file checksums, all four controls, alpha, A/B/wipe, bypass/reset and lifecycle cleanup. Stable remains 0.0.74.

## 0.0.76 — M5 source histogram (development only)

- Move Levels directly beside Pixel Inspector in the utilities group. Add an explicit Render Settings operator description so its tooltip no longer says undocumented operator.
- Add a read-only source-value histogram with independent RGB/R/G/B/A selection, common linear count scale, Auto HDR or fixed 0–1 range, out-of-range component counts and refresh. Alpha always uses 0–1. Source color space is labeled; no display transform, checkerboard, unpremultiplication or tone adjustment is applied.
- Ignore non-finite components; exclude fully transparent pixels from RGB counts and include them for Alpha. Large buffers use a regular grid capped at 262,144 samples. Cache only while expanded/visible; update on image/revision changes or explicit refresh for in-place edits. Read buffers outside draw callbacks.
- Blender 5.2.5 LTS (`5f2fd03c4701`) reference count/HDR/alpha/non-finite/sampling checks, native panel/channel/range/refresh/source-switch tests, unchanged pixel/view checks, toolbar ordering and tooltip/header-cleanup regression passed. Tone adjustments, recipes and export remain later M5 work. Not approved for stable; stable remains 0.0.74.

## 0.0.75 — M5 panel presentation (development only)

- Add a hidden-by-default Levels overlay immediately left of Slots, or against the right edge when Slots is hidden. Toggle it with the histogram toolbar button or L in the viewer canvas/header.
- Drag the left edge to resize, use the header chevron to collapse its body, or close it independently. Remember visibility, collapsed state and preferred width. Esc cancels a resize; narrow windows clamp effective widths without changing the stored preference. Both docks share a maximum 60% of available canvas width.
- This slice provides panel presentation only: histogram and tone controls are explicitly marked as coming next. No image processing, A/B adjustments or export behavior changes are included.
- Isolated factory-startup Blender 5.2.5 LTS (`5f2fd03c4701`, EEVEE scene, no render required) passed native canvas L, header shortcut routing, docking, footer clearance, resize/cancel/collapse, settings reload, narrow limits and unchanged pixel checksum/zoom/view coordinates. Awaiting owner UI review; stable remains 0.0.74.

## 0.0.74 — owner-approved stable

- Share viewer opening/focus across render entry points; add Ctrl+Enter/numpad Enter; remember per-scene window position and use effective render dimensions at 100% for fresh layouts. Correct mixed ratio/percentage zoom persistence.
- Owner approved after manual Settings, physical Ctrl+Enter and custom Toolbar command testing. The supported custom command is `renderview_pro.start_render_queue`.
- Blender 5.2.5 LTS (`5f2fd03c4701`) isolated layout, four actual EEVEE render routes, window reuse/unminimize/reopen, saved position/size/50% zoom, large-frame 100% defaults, independent scenes and package install/uninstall checks passed. Synthetic cross-window key delivery is not used as evidence of physical keyboard behavior; Windows foreground-stealing restrictions still apply.

## Unreleased development consolidation

- Resolve primary source checkouts and retire standalone Render Controls build/test dependencies; preserve relevant rendering coverage in RenderView PRO. No software release or version change.

# Changelog

## 0.0.73 — Owner-approved stable release

- Approved by the owner on December 22, 2026 after manual use. Development and stable ZIPs contain the same package.
- Add an optional Live EEVEE camera viewport in the RenderView PRO window using a temporary scene with shared objects, lights and materials, while retaining the source render engine and camera.
- Show one contextual Live Preview toolbar button only when the selected scene uses EEVEE. It uses EEVEE viewport samples; still-render samples remain independent.
- Add one Exit Live View control. It captures only the camera viewport, closes live mode, and returns to the normal image toolbar without changing the scene's EEVEE engine. The capture is opaque 8-bit viewport output without Render Result passes. Increase the live camera frame zoom so it fills more of the viewer canvas.
- Shorten the viewer toggle label to **Live**, add an image-buffer note beside Exit Live View, and reuse/restore an existing Render Settings window on repeated opens.
- Give the Render Passes menu its own taller row in Render Settings and show pixel dimensions in Size Presets (for example, **Full HD 1920x1080**).
- Add a viewer toolbar control beside the zoom percentage to resize the window around the current image and zoom, preserving room for its controls and reducing zoom if the image exceeds monitor bounds.
- Fit now uses the full available image canvas, so resizing the window immediately after Fit keeps the image and frame dimensions in sync.
- Refresh the pass catalog from the currently enabled render-layer sockets on every render, including Cycles Cryptomatte Object and Material buffers. Display Cryptomatte buffers as non-color data.
- Route single-frame renders from Render Settings through the same viewer pass capture and completion lifecycle as viewer renders. Add a little separation between Render Passes and Output in the settings UI.
- Store viewer window dimensions and zoom per scene. Scenes without a saved layout default to a 1920×1080 frame at 100% zoom, reduced when required by monitor bounds.
- Play/Pause (Space in live mode) freezes the displayed preview and stops viewport rendering, then resumes with current scene edits. Image Viewer returns to the original images, A/B and slots. The preview itself is not a captured render or slot.
- Disposable factory-startup validation passed on Blender 5.2.5 LTS (`5f2fd03c4701`): visible material, light and object updates; frozen pause and resumed edits; render-camera selection; unchanged Cycles source engine; image/slot/zoom round trips; save and window-close cleanup. The earlier black readings came from the GPU probe; final-window screenshots verify the displayed result.
- Verified on Blender 5.2.5 LTS (`5f2fd03c4701`): viewer and Render Settings renders refresh pass captures, Cycles Cryptomatte Object/Material buffers are selectable as raw data, EEVEE pass toggles refresh, per-scene window layout restores, and a fresh scene defaults to a 1920×1080 frame at 100% where monitor space permits. Package install/enable/uninstall passed.
- Known limitations: Live Preview is EEVEE-only; its exit image is an opaque window-sized 8-bit viewport capture without Render Result pass metadata. Toolbar Viewport Focus compatibility, undo/load transitions, advanced scene features, performance, macOS/Linux and V-Ray remain unverified.

## 0.0.72

- Base this development build on the supplied 0.0.71 archive, including its independent Render Settings window.
- Separate the full-width Render Settings controls from Blender's Output Properties with additional space, a divider, and a labeled heading above the native Format panel. Sidebar layouts are unchanged.
- Verified the native Properties host and sidebar in a disposable factory-startup profile on Blender 5.2.5 LTS (`5f2fd03c4701`), with Cycles selected.

## 0.0.71

- Owner-approved stable release.
- Add an independent Render Settings window for Cycles and EEVEE, including legacy scene-settings import and direct access from the viewer toolbar gear.
- Keep the full settings queue writing its normal outputs; publishing the last successful queue frame to viewer A remained planned.

## 0.0.69

- Fit the image on two quick canvas clicks even when Blender delivers separate presses.
- Hold the right mouse button over the image to show the pixel readout temporarily. Release it to dismiss the temporary readout.

## 0.0.68

- Double-click the viewer canvas to fit and center the image. Increase the toolbar button size.

## 0.0.67

- Open Render Settings and Render Info in the viewer's sidebar below the toolbar. Each panel has a Close button, and clicking its toolbar icon again also closes it.

## 0.0.66

- Give toolbar buttons and section gaps more space. Show the render pass picker as a framed dropdown with a chevron beside the channel controls.

## 0.0.65

- Group the viewer toolbar into Render, Image, Slots and Compare, Channels and Pass, View, and Utilities. Keep the native eyedropper for Pixel Inspector.
- Show camera, frame, render status, time, and available memory figures in the Windows title bar. Keep status in the toolbar when a native title cannot be set.

## 0.0.64

- Region rendering asks for confirmation when the frame or camera changes. Render Anyway patches the rectangle and records the override in Render Info. Cancel keeps the current image.

## 0.0.63

- Keep RenderView PRO in its own temporary render window while Blender Toolbar expands or restores a viewport workspace. Restore the viewer editor when the workspace it opened in is removed.

## 0.0.62

- Render Settings shares Blender Render Controls' camera lock when that add-on is enabled. Viewer renders honor the lock and restore the scene camera and marker bindings afterward.
- Completed renders display without Blender's legacy stats strip. The Windows title bar shows the frame, elapsed time, and memory statistics when Blender reports them.

## 0.0.61

- Refresh enabled render passes immediately before rendering, including changes made since the last project save.
- Capture passes from native still renders tracked by RenderView PRO as well as from the viewer's Play button. The pass menu explains when a full render or a different output setting is needed.

## 0.0.60

- Region renders merge compatible pass pixels into their previously captured full-frame buffers. Passes without compatible data are labeled Stale in the Combined menu until a full render refreshes the catalog.

## 0.0.59

- The Combined menu lists captured passes by view layer after a full render started through RenderView PRO. Depth shows a grayscale preview with a separate raw distance readout.
- A region render updates Combined and removes earlier pass choices until the next full render. Pass capture currently supports single-view Cycles and EEVEE scenes without a custom compositor or sequencer output.

## 0.0.58

- Clear Frame Buffer resets A to transparent at the current render resolution. The region and reference B stay available, and the next region render fills only the selected rectangle.
- A cleared buffer can accept a region render after the camera moves. Existing rendered pixels still require compatible camera, frame, and render settings.

## 0.0.57

- Use the Render Region toolbar button to switch between region and full-frame rendering. Turning it back on restores the last rectangle for the current file session.

## 0.0.56

- Drag inside a render region to move it, or drag an edge or corner to resize it. Escape during the drag restores the previous rectangle.

## 0.0.55

- Draw a region on A and use the viewer's Render button to merge a Combined RGBA patch. Pixels outside the rectangle and kept originals are preserved. Each merge records its bounds and base revision.
- Clear Region removes the selection so the viewer's Render button returns to full renders.

## 0.0.54

- Double-click a slot thumbnail to set it as B. Right-click a kept slot for Preview Slot, Set as B, Slot Info, Lock, and Remove.

## 0.0.53

- Preserve the A/B pan origin when the drawable canvas changes size during an image switch.

## 0.0.52

- Route Space to A/B over the viewer toolbar as well as the canvas. Dismiss Render Settings when clicking outside so the viewer can receive shortcuts again.

## 0.0.51

- Preserve the zoom percentage across A/B switches and restore the shared pan origin after the destination image draws. Carry the origin through repeated switches before redraw.

## 0.0.50

- Route middle-mouse drags over the detached canvas to Blender's image pan, including when the native pixel sampler is bound to the same button.

## 0.0.49

- Restore the full toolbar by using Blender's X icon for Clear Current. Validate toolbar icons against the installed Blender API.

## 0.0.48

- Add Clear Current Image with Keep, Save, Discard and Cancel protection. Preserve kept slots and reference B. Keep & Clear requires a free slot.

## 0.0.47

- Add an Open options arrow with Open as A, Open into Slot and Open as B. Imports preserve A, archive original PNG/EXR bytes and preview the imported slot; plain slot import preserves the existing B reference.
- Make B assignment part of the atomic slot insertion, retaining existing Keep behavior. Cancelled/full imports preserve current images and the library; imports require a free slot.
- Verify storage transactions and actual Blender File View target routing on Blender 5.2.5 LTS (`5f2fd03c4701`) using disposable PNG/EXR fixtures. Stable untouched.

## 0.0.46

- Replace the persistent Open protection editing popup with a transient choice menu. Cancel dismisses it without continuing Open or Save; native popup regions take priority over viewer tracking.
- Open the save file picker directly from the Save icon and Ctrl+S, removing the intermediate Save menu. Use Save Original until that image revision has a successful export, then Save As. Cancellation/failure does not change the mode, and a new revision starts fresh.
- Disable the toolbar Save action while saving is unavailable.
- Verify the actual Cancel mouse click, immediate viewer shortcut response, first EXR byte-copy save, subsequent Save As, save cancellation/history, new-image mode, protection and Blender File View continuation on Blender 5.2.5 LTS (`5f2fd03c4701`) using disposable PNG/EXR fixtures. Stable untouched.

## 0.0.45

- Label Current Render as A, add an A/B toolbar button alongside Space, and retain A as the Alpha-channel shortcut.
- Add W / wipe control, draggable divider, vertical/horizontal orientation and shared native zoom/pan. Align unequal image dimensions at a common lower-left pixel origin and show a size notice, without stretching images.
- Match B's SDR display preview to native view transforms, exposure/gamma and channel intensity. Extract R/G/B before the view transform. Pixel inspection reads the actual A/B source beneath the cursor; originals remain unchanged.
- Add Keep & Open, Save & Open, Discard/Open and Cancel for an unprotected A revision. Guard Ctrl+O, preserve A through cancelled/failed picks, saves and Keep, and save A even while B is selected. Continue through both Windows and Blender File View dialogs; routine Render remains unprompted.
- Put Render Info's Note first and storage last. Composite thumbnail title/control strips into their own thumbnail colors, preventing the main render showing through them.
- Verify native screenshot comparisons, divider events, unequal-size A/B pan, protection failure/cancellation, real Blender File View continuation, thumbnail backdrop independence, Undo/Redo and packaging on Blender 5.2.5 LTS (`5f2fd03c4701`). Wipe is an 8-bit SDR sRGB preview; HDR/data displays retain native full-image A/B. Stable untouched.

## 0.0.44

- Replace slot Name/Lock text with Info and lock/unlock icons; retain × removal. Move B selectors to the upper-right corner and highlight the active reference green. Add overlay hover tooltips.
- Add Slot Info with editable name/note, compact metadata, expandable details and the kept original path. Keep note edits synchronized with current/selected images.
- Explain each channel's intensity in its own tooltip; RGB describes full color and Alpha explains transparency/opacity. Include assigned shortcuts and add a white Alpha swatch matching R/G/B.
- Use consistent icon buttons for Save, Render Settings and Render Info. Route Ctrl+S to the viewer Save Original dialog instead of native scene/image save handling.
- Show automatic/custom/temporary active storage paths in preferences, Render Info and Slot Info; distinguish a retained active library from a pending destination.
- Verify actual popup drawing, slot icon/B clicks, Ctrl+S dispatch and cancellation, metadata/note edits, storage resolution, header restoration, Undo recovery and comparison hotkeys on Blender 5.2.5 LTS (`5f2fd03c4701`), using disposable PNG/EXR scenes. macOS/Linux hardware validation remains pending; stable untouched.

## 0.0.43

- Reproduce and fix viewer Ctrl+Z undoing the source scene and leaving removed Image RNA references that break drawing and reopening.
- Ignore scene undo/redo shortcuts over the owned viewer canvas/header, while retaining native text editing and other editors' shortcuts.
- Preserve current image descriptors, metadata/notes and selected slot across native scene Undo/Redo; rebind or reload images, rebuild thumbnail caches and refresh viewer ownership afterward.
- Fall back to the retained EXR capture after scene Undo invalidates Render Result, while keeping live renders native. Guard stale image cleanup and source access.
- Verify factory-startup PNG and Cycles EXR Undo/Redo, selected slots, thumbnail caches, close/reopen, source-scene undo, comparison shortcuts and package installation on Blender 5.2.5 LTS (`5f2fd03c4701`). Stable remains untouched.

## 0.0.42

- Make the Slots left-edge resize target wider, highlight it on hover and show a horizontal resize cursor. Scale thumbnail height with width while preserving image proportions.
- Restore the dragged width across Blender restarts. Limit the drawer to 180–600 UI units and 45% of available canvas width; temporarily clamp smaller windows without replacing the saved preference.
- Add viewer-only Space comparison between Current Render/Home and reference B. From an unrelated slot, return to Current first. Preserve native keymaps, text/dialog input, current images and reference identity; missing or unassigned B leaves Current intact.
- Verify native drawer and comparison events, fresh-process width restoration, min/max/narrow-window constraints and the Cycles Pixel Inspector regression on Blender 5.2.5 LTS (`5f2fd03c4701`). Wipe and macOS/Linux hardware validation remain pending.

## 0.0.41

- Replace the native Slots sidebar with a viewer-local overlay, keeping toolbar, render canvas and pixel footer geometry fixed across open/close.
- Enlarge previews, select slots by clicking images, and put B, rename, lock and remove controls on translucent strips over thumbnails.
- Add overlay scrolling and left-edge resizing with width persistence. Suppress pixel sampling/crosshair over the drawer and keep wheel events from zooming the render.
- Generate larger thumbnails while continuing to read existing libraries. Full-resolution originals remain lazy-loaded.
- Verify native mouse events, geometry and main-viewport N-panel preservation on Blender 5.2.5 LTS. The previously collapsed live sidebar was not automatically restored; macOS/Linux hardware testing remains pending.

## 0.0.40

- Begin M3 with Keep/K, eight numbered kept-image slots, a scrollable sidebar toggled by Slots/S, and independent Current Render/Home.
- Preserve unchanged PNG/EXR originals, metadata and notes in a project-local versioned library. Keep commits originals and thumbnails before the atomic index; repeated Keep does not duplicate a revision.
- Add aspect-preserving thumbnails with blue selection and a green B reference marker; Set B, rename, lock, confirmed removal and confirmed replacement of the oldest unlocked slot.
- Restore kept images after restarting Blender, lazily load selected full-resolution images, remember sidebar visibility and migrate an unsaved temporary library on first project save.
- Protect existing libraries on copy/thumbnail/index failures, identity collisions, corrupt indexes, concurrent writers and changed eviction confirmations. Retain removed slot assets and a previous index for recovery.
- Verify three distinct factory-startup Cycles and EEVEE captures, fresh-process restoration, original checksums, metadata/notes, missing-file protection, native K/S/Home events, transactions and migration on Blender 5.2.5 LTS (`5f2fd03c4701`). A/B toggling, wipe, Open protection, Frames and sidebar width persistence remain pending; macOS/Linux hardware validation remains pending.

## 0.0.39

- Add Windows Open for PNG/single-layer EXR images, with combined and individual file-type filters.
- Rename the preference to Use Windows File Dialogs and apply it to Open and both Save actions, preserving the existing saved choice.
- Put Blender Open File Type and Save Format below the filename/actions row. Parent them to the native execution panel so Blender includes both rows in its height instead of clipping the selector.
- Keep Blender overwrite confirmation after its browser closes. Cancelled/failed opens preserve the current image.
- Verify native Windows Open selection/cancellation, actual Blender Open/Save dialogs and screenshots, PNG/EXR output and simulated platform routing on Blender 5.2.5 LTS using factory-startup Cycles scenes.

## 0.0.38

- Add Use Windows Save Dialog to extension preferences on Windows, enabled by default; turning it off restores Blender File View.
- Always use Blender File View on macOS/Linux, with PNG/EXR Format below the filename/actions row and explicit overwrite confirmation.
- Load Windows dialog code only when selected on Windows; remove the package's Windows-only platform restriction.
- Verify installed preference properties, Blender dialogs, PNG/EXR exports and cancellation on Blender 5.2.5 LTS with factory-startup Cycles scenes. Simulated macOS/Linux imports and routing pass; hardware validation remains pending.

## 0.0.37

- Use Windows Save As for both save actions, with PNG/OpenEXR in Save as type below the filename.
- Keep native overwrite confirmation over the open picker; No returns to the picker and Cancel preserves existing files.
- Preserve the exact path approved by Windows, original-copy/conversion defaults, atomic replacement and direct-call overwrite protection.
- Verify on Blender 5.2.5 LTS using disposable Cycles scenes, native dialogs and PNG/EXR regressions.

## 0.0.36

- Replace the existing-file error with an explicit Overwrite/Cancel confirmation in Save Original and Save As; Cancel is the default.
- Write approved replacements to a sibling temporary file and atomically swap after writing succeeds, preserving the old destination on encoding/copy/replacement failures.
- Keep direct EXEC saves protected unless overwrite is explicitly approved. Reset approval on every new save dialog.
- Verify PNG/EXR replacement, original byte copies, actual popup approval/cancellation and simulated failures on Blender 5.2.5 LTS.

## 0.0.35

- Add PNG/OpenEXR format dropdowns to Save Original and Save As, keeping filename extensions and file filters synchronized.
- Allow PNG conversion from Save Original for an EXR render; keep byte-for-byte copying when the original format is selected. Clearly show whether the dialog will copy or convert.
- Default Pixel Inspector off; keep the eyedropper toggle available to enable it.
- Verify actual Blender save dialogs after a disposable Cycles render, PNG transparency, EXR HDR values, unchanged original copies and overwrite protection on Blender 5.2.5 LTS.

## 0.0.34

- Add Use as Default Render Viewer to Render Settings and extension preferences.
- Document the Open Viewer Python operator for custom toolbars.

## 0.0.33

- Apply approved floppy-disk Save and frame-with-image Fit icons.
- Give the zoom percentage a button face and dropdown arrow.

## 0.0.32

- Hide the native pan and zoom gizmos in the detached viewer.

## 0.0.31

- Group the existing toolbar controls by task and use compact icon buttons and channel color accents.

## 0.0.30

- Add image metadata and live view state above the compact pixel readout.

## 0.0.29

- Add Render Info with render-time metadata, opened image details, and editable per-image notes.

## 0.0.28

- Add a toolbar Copy button and show the installed version in the Windows viewer title.

## 0.0.27

- Add Copy Displayed Image and Ctrl+C in the detached viewer.

## 0.0.26

- Keep Save As in export mode after using Save Original.

## 0.0.25

- Add Save Original and Save As for PNG and EXR, with overwrite protection.

## 0.0.24

- Add Open Image for PNG and single-layer EXR, with transparent and HDR test fixtures.

## 0.0.23

- Compact the pixel readout into one line or two in narrower windows.
- Suppress the native click sampler on the detached viewer canvas.

## 0.0.22

- Show Display RGBA, HSV, a HEX swatch and Raw RGBA together in spaced rows.

## 0.0.21

- Show a crosshair over inspectable pixels while the readout is enabled; restore the native cursor on leaving, toggling off, deactivation and disable.
- Yield cursor control to native sampling/panning and UI clicks before resuming hover tracking.
- Clarify Raw linear/Raw encoded versus Display sRGB labels and premultiplied alpha; retain the existing numeric calculations.
- Verify known emission colors, including raw red ≈0.006, against actual displayed screenshot pixels before/after zoom and pan in Cycles and EEVEE.

## 0.0.20

- Label pixel coordinates X:/Y: and each RGBA component R:/G:/B:/A: in the footer and sidebar.
- Add an eyedropper toolbar toggle and matching Pixel Readout checkbox to hide/show the bottom bar; sidebar details stay available.
- Use a 50% transparent black footer backing, verified against screenshots with the bar hidden.
- Stop hidden readout work when the sidebar is closed and allow pixel sampling down to the bottom edge while the bar is hidden.

## 0.0.19

- Add a viewer-only bottom hover readout with zero-based bottom-left pixel coordinates, raw RGBA and #RRGGBBAA display HEX.
- Add a Pixel Inspector sidebar with Raw/Display selection, straight display RGBA, a swatch, source precision and alpha mode.
- Use Blender's current OpenColorIO configuration for view/look/exposure/gamma; validate against native PNG exports with Standard, AgX, Filmic, Raw and ACES 2.0 reference cases.
- Read matching completed float captures without editing pixels. Suppress stale/uncaptured slots, layers and views; retain native sampling during live renders.
- Keep HDR raw values unbounded; exclude background/channel isolation from color readouts and avoid applying display transforms to data images.
- Preserve native sampling/pan bindings and pass events through. Custom curves, white balance and HDR display conversion remain unsupported by the hover display readout; raw values stay available.

## 0.0.18

- Apply the selected background behind Blender's translucent render-info backing, removing the leftover checkerboard while retaining native text.
- Handle overlay quantization so bright backgrounds do not retain a faint checker pattern.
- Add an asynchronous-render screenshot regression with a transparent render zoomed under the frame/time/memory strip.

## 0.0.17

- Show only the RenderView PRO toolbar in its detached viewer, removing the native Image Editor menus, image selector, slots/layers and duplicate display controls.
- Keep native headers in ordinary Image Editors and restore the original header when disabling the extension.
- Verify header routing, existing and newly appended extension callbacks, and repeated enable/disable on Blender 5.2.5 LTS.

## 0.0.16

- Restrict background changes to the render rectangle and preserve the surrounding workspace.
- Replace the persistent background popover with a standard dropdown that closes after selection; show the Custom color swatch in the header.
- Add a screenshot regression check that the outer workspace stays unchanged across background choices. Physical resize confirmation remains pending.

## 0.0.15

- Add a viewer-only Canvas Background popup: Black by default, Checkerboard, White, Gray, and Custom color.
- Replace the native backdrop overlay while retaining Blender's image display and original RGBA data; no global theme changes.
- Verify screenshots against premultiplied float RGBA fixtures and Cycles/EEVEE Render Result; exported float RGBA pixels remain identical.
- Background selection is session-scoped. Large-window readback performance, HDR display and unusual theme colors remain validation items.

## 0.0.14

- Add RGB/R/G/B/Alpha channel buttons using native Image Editor display modes.
- Add viewer-scoped R/G/B/A shortcuts; repeat the active channel to return to RGB, or press C.
- Verify channel selection on Cycles and EEVEE Render Result, unchanged float RGBA fixture pixels, sidebar scope and keymap cleanup on Blender 5.2.5 LTS.

## 0.0.13

- Add a live zoom percentage menu with zoom presets and Reset View.
- Bind Shift+F to a centered Fit in the detached viewer.

## 0.0.12

- Add a Render Settings popup with camera, resolution, and Cycles or EEVEE sample controls.

## 0.0.11

- Add Render, native progress and Stop, Fit, and 1:1 to the detached viewer header.
- Show elapsed time and identify the last completed image after cancellation.

## 0.0.10

- Close idle detached render viewers that Blender restores from a saved startup or file layout.

## 0.0.9

- Keep native render callbacks active after loading a Blender file.
- Save image zoom alongside the detached window size and restore both on reopen.

## 0.0.8

- Open the viewer by default for ordinary Blender renders and handle render launches without an active editor context.
- Restore the detached window size on Windows after closing the viewer or restarting Blender.

## 0.0.7

- Add an opt-in menu setting to open the viewer when a native Blender render starts.

## 0.0.6

- Reopen a closed viewer from Render in Viewer while a render is running or before starting the next render.

## 0.0.5

- Preserve viewer zoom when switching between the live render and the last completed image.

## 0.0.4

- Retain the last completed render and restore it after cancellation. Show render lifecycle status in the viewer header.

## 0.0.3

- Clarify the menu actions and list Blender display modes directly.

## 0.0.2

- Render Image opens or reuses the detached viewer without launching a second Blender render display.

## 0.0.1

- Prototype a detached Image Editor showing Blender's Render Result.
- Add the RenderView PRO menu, scoped Fit operator, header status and sidebar.
- Add Windows packaging and Blender integration probes for viewer lifecycle, native shortcuts, and Cycles and EEVEE render capture.
