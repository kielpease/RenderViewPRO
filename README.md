# RenderView PRO

RenderView PRO is a Windows-first Blender extension for detached render inspection and integrated render settings. Owner-approved stable version **0.0.88** includes persistent slots and A/B comparison, protected file operations, region rendering, captured render passes, per-scene viewer layout, optional EEVEE live preview, Levels/histogram previews and Save Displayed exports. Double-click the canvas to fit; hold the right mouse button to inspect pixels temporarily. Pixel Inspector starts off by default. Current engine scope is Cycles and EEVEE. macOS/Linux hardware validation remains pending.

For screenshots and an explanation of the two viewer options, open the [Render Viewer Settings guide](docs/render-viewer-settings.html) in a browser.

Stable package: **0.0.88**, owner-approved December 30, 2026 after review of the exact test ZIP. Install `stable/renderview_pro-0.0.88.zip`; SHA-256 is in `stable/SHA256SUMS`. The accepted archive was not rebuilt.

Downloads: [RenderViewPRO 0.0.88](https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.88) or [BlenderStudioSetup 0.0.88](https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.88). Both public ZIP/checksum downloads were verified against the exact owner-approved package. Previous releases remain available for rollback.

## Stable 0.0.88: shared save folders

Render Settings and viewer exports share **Save To** as their starting folder. Saved blends default to `//` (the blend file's folder), with its resolved full path shown below the field. A custom output prefix such as `D:/Renders/beauty_####` uses `D:/Renders/` as the viewer export folder. Imported-image names and format defaults are preserved. Legacy Blender install `tmp` paths are corrected to the project folder; normal custom paths remain.

Add-on Preferences now groups **File Locations** together, including populated, editable **Unsaved Images** and **Unsaved Slots** fields. Defaults are `%TEMP%\Blender\RenderViewPRO\Images\` and `%TEMP%\Blender\RenderViewPRO\Slots\` on Windows (the system temp folder on other platforms). The Images folder is used for unsaved-scene render output and viewer exports. Save pickers create the destination folder when invoked so it can be selected reliably; merely drawing Settings or Preferences creates no folders.

Unsaved slots use unique `session-...` subfolders under the configured Slots base. An active session stays in its current folder if the preference changes; new sessions use the new base. These slots remain temporary until the blend is saved. First-save migration and saved-project slot locations are unchanged. Existing saved libraries are not moved. Installer/first-run setup and broader storage migration remain optional M8 work.

## Previous test build 0.0.87: output directories

Render Settings defaults **Save To** to `//` for a saved blend file: Blender resolves this to the folder containing that file, including after Save As. An unsaved scene defaults to `%LOCALAPPDATA%\Blender\RenderViewPRO\Renders\Unsaved\` on Windows. macOS uses `~/Library/Application Support/Blender/RenderViewPRO/Renders/Unsaved/`; Linux uses `$XDG_DATA_HOME/blender/renderview_pro/renders/unsaved/` (default `~/.local/share/...`). The first successful blend save switches the unchanged automatic fallback to `//`. Explicit custom output paths/prefixes are preserved. Folders are not created merely by opening Settings.

These are render-output defaults, independent of the kept-slot library. Kept slots still use `<blend folder>/RenderViewPRO/<filename.blend>/`, or the existing Storage Base Override for a per-project central library. Unsaved kept slots remain temporary until the blend is saved. Changing the storage override selects a different library; existing saved libraries are not moved. Installer/first-run storage choices and explicit migration are deferred to optional M8.

## Previous viewer test build 0.0.86

Open/Save options now use native popovers anchored below their toolbar arrows. The active arrow highlights; click it again, press Escape or click outside to close. Existing Open as A/Slot/B and Save Original/Save As/Save Displayed/Copy actions are shared with the existing menu code. This local test ZIP includes the 0.0.85 paired-window and idle-layout changes below. Stable remains 0.0.82.

## Previous viewer polish test build 0.0.85

0.0.85 removes the experimental scene-focus/maximize option from 0.0.84. On Windows, activating Render Settings or RenderView raises the partner window behind the selected one, leaving the main scene window unchanged. Physical desktop activation still needs owner review.

Render Region now uses a small Play arrow inside a dotted box. The bottom job strip appears only while rendering; after completion there is no Ready/checkmark or reserved strip, and Inspector and docked panels reclaim the bottom. The prior native Cancel-click check remains unresolved; this build does not claim to fix it. Stable remains 0.0.82.

## Previous viewer polish test build 0.0.84

Development 0.0.84 includes the M6 work below plus matching file-arrow buttons, a compact A/A-B group and a dotted-box teapot Render Region icon. D is Blender's temporary Annotate shortcut; it is suppressed in the RenderView PRO canvas/header, while normal Blender editors retain it.

On Windows, **Scene Window Behind Panels** in add-on preferences offers **Bring Forward** (default), **Bring Forward and Maximize**, or **Leave Unchanged**. Selecting the viewer or Render Settings raises a single identifiable main scene window behind the selected panel. This does not set permanent Always on Top. Ambiguous multiple main windows are skipped. Windows may deny programmatic foreground activation; review physical selection behavior on your desktop.

Render percentage and the native Cancel X now live in a reserved bottom strip, preserving the top toolbar layout. The strip uses Blender's native theme/overlay rendering rather than a forced custom transparency or global theme edit. Pixel Inspector and the docked panels sit above it. Stable remains 0.0.82; 0.0.84 is a local test ZIP awaiting owner review.

The automated bottom-X click check did not confirm cancellation (the render completed); manual verification is required. Physical foreground activation also needs owner testing because Windows denied timer-driven focus in the disposable harness. These are pending checks, not verified compatibility claims.

## M6 development test build 0.0.83

The local `dist/renderview_pro-0.0.83.zip` is for owner review; approved stable remains 0.0.82. Development adds PNG16, TIFF16, EXR32-float, JPG8 RGB and WebP8 RGBA across Open/slot import and save routes, plus kept auxiliary pass bundles that survive restart. Same-format Save Original copies the source bytes. JPEG discards transparency; it does not bake the viewer background/checkerboard.

In add-on preferences, **Export Quality** provides JPEG quality (95 by default), lossless WebP (on by default), and lossy WebP quality (90). PNG/TIFF remain 16-bit lossless formats. WebP lossless refers to the encoded 8-bit result, not HDR preservation.

The Slot storage box offers **Clean Older Recovery Files...**. It previews eligible space and requires confirmation. Active slots, the previous index and loaded image bundles are protected. Unknown files, links and mixed-content directories are skipped. Invalid indices or library changes stop cleanup. Older managed originals, thumbnails and pass bundles may be permanently removed only after confirmation. Cleanup is manual; disk usage grows until it is run. Do not treat it as unlimited undo/history. Use your own rendered scene to assess real storage needs.

Windows Blender 5.2.5 LTS checks cover native dialogs, format precision, pass persistence, recovery, exports and UHD Levels. A stale-preview memory issue was fixed. The 4K fixture updated in roughly 0.51 seconds per edit and released owned buffers afterward; performance varies with image data/hardware. Other monitor/DPI setups and the intermittent native title-frame line need your visual review. No V-Ray/macOS/Linux validation is claimed.

## Install the stable release

Stable **0.0.82** adds non-destructive Levels controls. In the image viewer, press **L** or click the histogram icon beside Pixel Inspector. Levels docks immediately left of Slots and works independently: drag its left edge to resize, click its header chevron to fold the body, or use ×/L to hide it. Visibility, collapsed state, width and histogram choices are remembered. These controls are included in stable 0.0.82.

The wipe handle has a three-dash grip in either orientation. Render Region shows corner and midpoint handles: drag an edge to resize one side, a corner to resize two sides, or inside the box to move it. Edges use high-DPI-aware hit targets and directional resize cursors; Esc cancels a drag.

Choose **RGB**, **R**, **G**, **B** or **A** inside Levels without changing the viewer's image-channel display. **Auto HDR** extends the source-value axis to include negative values and values above 1; click it for a fixed **0–1** range. Alpha always uses 0–1. Counts share one linear vertical scale in RGB mode. Below/above counts refer to components, so RGB counts can exceed the number of sampled pixels. Fully transparent pixels are omitted from RGB and included in Alpha; non-finite components are ignored. Values are read from the original buffer as stored, including premultiplied values, in the labeled source color space. Blender's display transform and checkerboard are not included.

Edit **Exposure (EV)**, **Black point**, **Gamma** and **White point** directly below the histogram. Use the -/+ buttons beside each value, click a field and type, or use its mouse wheel / Up and Down arrows for small steps. Each click changes Exposure by 0.1 EV, Black/White by 0.01, or Gamma by 0.05. Valid values update the preview immediately; Enter confirms, Esc or right-click restores the field's previous setting, and Tab moves between fields. Invalid values show a message and cannot change the recipe; clicking away restores the previous setting. Preview starts **ON** at neutral values, so opening Levels does not change the image. **Preview ON/OFF** bypasses the effect while retaining settings; **Reset** restores neutral values with preview ON. The histogram shortens in smaller windows to keep controls visible (very short panels omit the graph).

Exposure changes brightness in stops (+1 doubles scene-linear RGB). Black/White remap the input range to 0/1; Gamma above 1 brightens values between 0 and 1 and reduces HDR values above 1. Increasing Black darkens shadows while anchoring the White endpoint; increasing White scales brightness down while anchoring the Black endpoint. They can look similar on midtones but change the range differently. The first adjustment preserves the source's render-view transform, look, exposure and gamma rather than switching display paths. The same session recipe applies to A, B and SDR wipe; alpha and original pixels/files remain unchanged. The effect stays active when hidden, with a highlighted toolbar button and Levels ON in the window title. Data passes bypass color adjustments.

The histogram follows the adjusted scene-linear buffer when Levels is active and labels original versus adjusted values. Pixel Inspector retains **Original Raw** and shows **Display + Levels** separately. It updates when the selected image/revision or settings change; click **↻** after editing the same source buffer in place. Large histograms use at most 262,144 regular-grid samples. [Processing order and validation](docs/levels-processing.md) define the signed gamma/HDR/alpha behavior.

Use the dropdown beside Save and choose **Save Displayed...** to export the full active A/B image with Levels. **PNG** is 8-bit RGBA SDR sRGB with the current view transform/look/exposure/gamma baked in. **EXR** is 32-bit float RGBA scene-linear HDR with Levels baked, leaving the view transform for the viewing application. Transparency is retained; UI, checkerboard, wipe and single-channel inspection are excluded. Choose a new output path: loaded originals and kept-slot files are protected. Windows and Blender file pickers follow the existing add-on preference. Save Displayed does not mark the original as preserved for Open/Clear protection.

Save Original, Save As and Keep still use originals. Tone recipes remain session-only and reset on project load or add-on disable; Save Displayed bakes pixels and does not store an editable recipe. Derived previews stay excluded from project saves. Durable recipes, metadata and .levels.json sidecars are optional M8 work; independent A/B recipes are deferred alongside frame ranges in M7. M6 is owner-approved in 0.0.88. The next planned milestone is M7; M8 items remain optional.

1. In Blender, open Preferences → Get Extensions and choose **Install from Disk**. Select `stable/renderview_pro-0.0.82.zip` and enable RenderView PRO if Blender leaves it disabled.
2. Choose **Render → RenderView PRO → Open Viewer**. The detached Image Editor displays Blender's Render Result. The header provides **Render**, **Fit**, and **1:1**. Click the current zoom percentage for presets from 12.5% to 400% or **Reset View**. **Shift+F** also resets to a centered Fit in the viewer. The gear beside Render opens **Render Settings** for the active camera, width, height, scale, and Cycles or EEVEE samples. During a render, Blender shows its progress bar with a Stop **×** button. Press N in that editor to show its RenderView PRO sidebar.
3. Choose **Render → RenderView PRO → Render in Viewer** to open or reuse the detached viewer while rendering. **Native Blender Render Display** controls native renders started with F12 or the standard Render menu.
4. Close the detached editor using the window close control. Disabling the extension removes its menu, header, sidebar and keymap. If the detached window is still open, it remains available as a regular Blender editor with its native header restored.

The viewer toolbar contains Render/Stop, Render Settings, Fit, 1:1, zoom, channel controls, background selection and render status. Fit uses the available image canvas, then the button immediately after the zoom percentage resizes the detached window to the displayed image at its current zoom. It accounts for the actual toolbar and visible side panels; if the image would exceed the available monitor area, the view zoom is reduced to fit. Native Image Editor menus, image selection and slot/layer dropdowns are hidden in the owned viewer. Ordinary Image Editors retain Blender's native controls.

Render Settings places the Render Passes menu on its own larger row. Size Presets include their pixel dimensions in the menu labels, such as **Full HD 1920x1080**.

Complete a render using **Render in Viewer** before testing cancellation. The viewer shows the native result during rendering and restores the last completed image from this session after Esc. If there is no completed image to restore, the header labels the visible result as a cancelled partial preview.

Ordinary Blender renders open the viewer by default. **Open Viewer on Native Render** in the RenderView PRO menu controls this behavior. Set **Native Blender Render Display** to **None** if you want only the detached viewer. Save Blender Preferences to keep these settings across restarts.

Opening twice reuses the existing editor. Render Settings, Ctrl+Enter (including numpad Enter), and the public render commands open or focus the frame buffer. For custom Toolbar buttons use `renderview_pro.start_render_queue`. The viewer stores normal window position/size and image zoom per scene; save the project to retain these across restarts. Fresh layouts use the effective render dimensions (including resolution percentage) at 100% zoom. The normal window is constrained to the monitor work area while keeping 100% image zoom. The separate resize-to-image toolbar command still fits oversized images by reducing zoom. Windows may restrict background foreground-focus requests. Restored native render windows are closed on file load; default-viewer substitution remains optional.

Use **RGB / R / G / B / A** in the viewer header to inspect channels with Blender's native display modes. **R**, **G**, **B**, and **A** select individual grayscale channels; selecting the same channel again returns to RGB. **C** returns to RGB directly. RGB includes alpha transparency. Channel inspection changes only the display, leaving original pixels intact. Shortcuts apply in the viewer; sidebar text fields retain their normal behavior.

The background icon beside **A** opens a standard dropdown: Black (default), Checkerboard, White, Gray, and Custom. Choosing an option closes the dropdown. Custom shows a color swatch beside the button; click it to choose a color. The selection lasts for the Blender session and survives closing/reopening the viewer. Background colors apply only inside the render rectangle; the surrounding workspace keeps Blender's theme background. Exports retain their original pixels and alpha. Checkerboard uses Blender's native display. Custom backgrounds currently use viewport readback; large-window performance, HDR displays and unusual themes need further validation. Theme checker colors must be non-black for transparency coverage to be recovered.

## Live Preview — stable in 0.0.73

The viewer toolbar shows the rendered-shading icon and **Live** when the active scene uses EEVEE, and hides it for Cycles and other render engines. It displays the selected render camera while object, lighting and material edits update. The temporary preview scene uses EEVEE and preserves the source scene and camera. Live Preview uses EEVEE viewport samples (`taa_samples`). The sample control in Render Settings remains the still-render sample count. Live Preview is separate from a completed still render.

**Space** toggles Play/Pause in live mode; in image mode it retains its A/B behavior. **Exit Live View** captures only the camera viewport, closes live mode and returns to the normal RenderView toolbar. A small **Live frame saved as image on exit** note sits beside the button. The scene remains set to EEVEE. Keep, Save, pixel inspection and A/B can then use the captured image. This is an opaque, window-sized 8-bit preview capture, not a full-resolution Render Result: alpha is 1, and render passes and raw render-buffer metadata are unavailable. RenderView records scene, camera, frame and viewport sample information. Saving the project leaves live mode so its temporary scene is not saved.

Render Settings opens as one floating window. Clicking its toolbar or menu button again restores and brings that window forward instead of opening a duplicate.

The owner approved 0.0.73 after manual use. Disposable factory-startup checks on Blender 5.2.5 LTS cover live material/light/object updates, pause/resume, camera selection, image/slot preservation, and save/window-close cleanup. Toolbar Viewport Focus compatibility, undo/load transitions, advanced scene features, performance, macOS/Linux and V-Ray remain unverified.

## Pixel inspection

### Render passes in the 0.0.61 test build

Enable a pass such as **Z** in View Layer Properties, then start a full render with the viewer's Play button. Open **Combined** in the viewer toolbar and choose a captured layer and pass. With the eyedropper on, **Depth** reports the original distance while the preview shows nearer pixels in lighter gray. Click the same menu to return to Combined.

Pass capture supports single-view Cycles and EEVEE still renders started through RenderView PRO, or through Blender's Render Image command when RenderView PRO is open or set to open on native render. It reads the current pass settings in memory and refreshes the dropdown from each render's current enabled passes. This requires compositing enabled and no custom compositor graph or sequencer output. Cycles Cryptomatte Object and Material layers appear as raw data passes; auxiliary Alpha, Motion Vector and Noisy Image outputs are not listed. A region render patches Combined and any pass with compatible full-frame and cropped buffers. Other known passes appear as **Stale** and are disabled. Turn off Render Region and start a full render to rebuild the pass catalog. Keep stores the Combined image.

Pixel Inspector starts **off**. Complete a render through the viewer, enable the **eyedropper button**, then hover over the image. The bottom readout labels **X:**, **Y:**, **R:**, **G:**, **B:** and **A:** and groups Display sRGB RGBA, HSV, HEX with a swatch, and Raw RGBA in a compact strip. The strip uses two lines in narrower windows. The native click sampler is suppressed inside the detached viewer. Coordinates are zero based, with the origin at the bottom left. The eyedropper hides/shows the readout and remembers your choice for the session. Its black backing is 50% transparent.

Press **N**, select **RenderView PRO**, and expand **Pixel Inspector** for both Raw and Display values, HSV, a HEX swatch and a matching **Pixel Readout** checkbox. Details remain available with the bottom bar hidden. Leaving the image retains a labeled last sample so you can open the sidebar.

With the readout enabled, the pointer becomes a **crosshair** over inspectable image pixels. Leaving the image, switching the readout off, deactivating the window or disabling the extension restores the native cursor. Mouse clicks yield cursor control to native sampling, panning and UI controls; hover resumes on ordinary pointer movement.

Choose **Display** for the visible sRGB color. **Raw linear** is the source's lighting/color data, and premultiplied raw RGB also includes alpha weighting; these values can be much smaller than displayed RGB. They are floats, not 0–255 channel values. For example, the tested Standard view at +2 EV maps a red patch with raw R≈0.006 to display R≈0.168 (about 43/255). Display floats can exceed the screen range; HEX and the swatch clamp to the visible SDR range. The raw calculations remain unchanged.

Raw values preserve the original buffer, including negative/HDR float values and premultiplied alpha. Byte-image raw values are normalized encoded input values; float buffers are scene linear. Display RGBA uses straight RGB and Blender's current OpenColorIO config, view, look, exposure and gamma, without the chosen background or channel isolation. HEX is **#RRGGBBAA**, clipped and rounded to 8-bit sRGB; the swatch shows that display color with transparency. Changing the readout never edits image pixels.

The native Render Result's Python buffer is unavailable, so hover reads the matching captured Combined image after completion. Live renders, uncaptured slots/layers/views, multilayer images, and unmatched renders explicitly show unavailable; keep using Blender's native sampler for those. Native sampling and middle-mouse pan bindings are preserved. Data images report raw values without a color transform or HEX. Display/HEX conversion is currently verified for SDR sRGB with curves and white balance disabled; unsupported settings retain raw values and direct you to the native sampler. Physical hover/sampler coexistence and large-image performance remain user-demo checks.

Use **Open** or **Ctrl+O** in the detached viewer to inspect a PNG or single-layer EXR. Fixtures are in tests/images. Cancelling or failing to open leaves the current image visible. Windows Open offers PNG and OpenEXR together, PNG only, or OpenEXR only in its file-type dropdown.

On Windows, **Preferences → Add-ons → RenderView PRO → Use Windows File Dialogs** is on by default and controls **Open**, **Save Original**, and **Save As** together. Your previous save-dialog choice is retained on upgrade. Windows Save As offers **PNG (*.png)** or **OpenEXR (*.exr)** in **Save as type**, directly below **File name**. Windows supplies an omitted extension; an explicitly typed PNG or EXR extension determines the output format. Save Blender Preferences to retain the checkbox setting.

Turn that checkbox off to use **Blender File View** for both opening and saving. macOS and Linux always use Blender File View and do not show the Windows-only checkbox. **File Type** in Open and **Format** in Save appear below the filename/actions row. Open filters the file list without changing the selected filename; Save synchronizes the PNG/EXR extension. OS routing and these Blender dialogs were tested on Windows; actual macOS/Linux rendering, GPU drawing, clipboard and window behavior remain unverified.

**Save Original** initially selects the source format (EXR for completed renders) and makes a byte-for-byte copy when that format is kept. Choosing a different format converts the image. To save a render as PNG, select **PNG** in either dialog. **Save As** exports 8-bit RGBA PNG or 32-bit float RGBA EXR. Export excludes viewer overlays, background, and channel isolation.

When the destination exists, Windows shows **Confirm Save As** over the still-open file picker. Choose **Yes** to replace it or **No** to return to the picker and change the name or format. **Cancel** closes the picker without saving. With Blender File View, Blender closes the picker before the separate **Replace existing image?** confirmation opens over the viewer; choose **Overwrite** or **Cancel** (default). In either mode the replacement is fully written to a temporary file in that folder before an atomic swap; a failed encode/write/replacement leaves the previous file intact. Direct Python EXEC calls refuse existing destinations unless `overwrite=True` is explicitly supplied.

The toolbar **Copy** button, **Save → Copy Displayed Image**, or **Ctrl+C** copies the full image through Blender's native 8-bit clipboard conversion. The copy excludes zoom, pan, viewer overlays, background and channel isolation. Transparency on paste depends on the receiving application.

The **Render Info** button places the editable **Note** at the top, recorded settings/file details in the middle, and the resolved storage box at the bottom. Its editable note belongs to that image. Notes for kept images are saved with their slot library, including edits made while browsing a kept slot.

The bottom status row shows render state, zoom, channel, and available image metadata above the pixel readout. The eyedropper toggle hides or shows both rows.

The toolbar groups Render, Open/Save/Copy, channels, utilities, view, and Render Info from left to right. Save, Render Settings and Render Info use matching icon buttons. Save and Ctrl+S open the file picker immediately, with no intermediate menu. The first save of an image uses Save Original; after a successful save, later presses use Save As. Cancelled/failed saves leave the first-save mode unchanged; a new image starts fresh. This choice is tracked per image revision during the session. Alpha has a white intensity swatch alongside the R/G/B color swatches. Hover a control for its purpose and assigned shortcut: F12 render, Ctrl+O open, Ctrl+S viewer Save Original, Ctrl+C copy, K keep, S slots, Home current, Space compare, R/G/B/A individual channels, C RGB, F or Shift+F fit/reset, and Numpad 1 for 1:1. RGB displays full color; individual channel tooltips describe intensity as grayscale.

Enable **Use as Default Render Viewer** in the viewer's Render Settings or extension preferences to replace Blender's automatic render display. Turning it off restores the prior display mode. Blender's native View Render shortcut remains available.

For a custom toolbar, use the operator identifier `renderview_pro.open` with `layout.operator`, or call `bpy.ops.renderview_pro.open()` from Blender's Python console.

Undo shortcuts (**Ctrl+Z**, **Ctrl+Shift+Z**, **Ctrl+Y**) over the viewer canvas/header are ignored because inspection has no scene undo history. Undo/Redo from the main Blender window remains native. The viewer reloads file-backed current/kept images, metadata and notes after Blender rebuilds its image datablocks. If a source file is missing, recovery reports it and leaves the viewer usable for another open/render. Text fields retain native editing behavior.

## Keep and Slots

1. Complete a render or open an image, then click **Keep** or press **K** over the viewer. The unchanged original is stored in slot **01**, older slots move down, and the newest kept image becomes the green **B** reference. The button changes to **Kept**; repeating K does not create another copy of the same revision.
2. Click the **Slots** toolbar icon or press **S** to show the right-side Slots overlay. It starts hidden and remembers visibility and width. Drag its highlighted left edge (horizontal resize cursor) to resize; previews grow proportionally. Width restores after restarting Blender. The normal range is 180–600 UI units, capped at 45% of available canvas width; narrow windows temporarily reduce the effective size while preserving your saved preference. Scroll over the drawer to browse eight numbered positions. Click an image to preview its slot. Translucent bottom controls provide **Info**, **Lock/Unlock**, and **×** removal icons. Each thumbnail has a **B** selector at its upper right; the active reference is green. Hover a control for its purpose and any assigned shortcut. A blue thumbnail border marks the selected slot. Opening or closing Slots leaves the canvas, toolbar and pixel footer in place and does not resize Blender's N sidebar.
3. Click **A / Current Render** or press **Home** over the image, to return to the independent current image. Browsing slots never replaces that image or changes the B reference. Keep always keeps the current image, even when an older slot is being previewed.
4. Each slot has an upper-right **B** selector and bottom **Info**, **Lock/Unlock**, and **Remove** icons. **Info** opens metadata and the original file location, with editable name and note; **More Metadata** reveals additional recorded fields. Locked slots cannot be removed or evicted. When all eight positions are occupied, Keep asks before replacing the oldest unlocked slot; Cancel is the default. If all are locked, Keep refuses to replace one.

For a saved project, the default library is `//RenderViewPRO/<blend_filename>/` (for example, `RenderViewPRO/MyScene.blend/`). The library contains UUID-named original PNG/EXR files, small thumbnails, metadata/notes, and `index.json`. Render captures remain 32-bit EXR originals; imported PNGs remain PNG originals. Keep finishes after the image/thumbnail writes and atomic index commit succeed. Full-resolution kept images load when selected or used as wipe B; thumbnail browsing does not decode every original.

Reopen the same project and open Slots to restore its library. **Preferences → Add-ons → RenderView PRO → Storage Base Override** optionally supplies another base folder; project-specific subfolders isolate same-name projects. Changing that setting or saving an already-saved project under a new name selects another library; the prior library stays in its original location. The storage box below the preference shows the actual resolved library path, even in Automatic mode. The same information appears in **Render Info** and **Slot Info**, alongside the displayed/kept original path. Unsaved projects show their active temporary folder and save requirement. A pending destination is distinguished from the retained active library.

**Unsaved projects use temporary storage.** Save the project before closing Blender or disabling the extension to retain those slots. The first save copies and commits the temporary library to the project folder. A failed migration retains the temporary originals and shows an error in Slots. If the destination already contains another library, choose an empty storage override before closing Blender.

This continues M3. **A/B** in the toolbar or **Space** alternates **A (Current Render/Home)** and the slot marked **B**. From an unrelated slot, the first Space returns to Current; the next shows B. The current image and B assignment stay intact. With no B, Space leaves Current visible. A missing/unreadable B reports an error while retaining Current. Space applies over the viewer canvas, leaving text fields, dialogs, other editors and modified Space shortcuts to Blender. **W** or the wipe icon enables a draggable split between A and B. Drag the divider; the adjacent rotate icon switches vertical/horizontal. Wheel zoom and middle-mouse pan apply to both. A/B or Space returns to full images; Home returns to A. Different dimensions use a common pixel scale and lower-left origin, with a visible size notice; B is clipped to A's frame and uncovered pixels show the background. Wipe uses a cached 8-bit SDR sRGB display preview; original PNG/EXR data and raw pixel values remain intact. HDR displays and data images use native full-image A/B instead. The pixel readout identifies the A or B source under the pointer. Keep before routine rendering when you want to preserve A; Render still replaces A without prompting. Frames remains pending. Removing/replacing a visible slot retains its original files for recovery, so eight visible slots are not a disk-space cap; archive cleanup is future work. A prior index is retained as `index.previous.json`. Corrupt indexes are reported rather than silently reset. A write-lock left by a crashed process requires recovery after confirming no other Blender instance is writing that library. Large-image performance and real macOS/Linux behavior remain unverified.

Use the arrow beside **Open** for **Open as A**, **Open into Slot**, or **Open as B**. Slot imports preview the new slot while preserving A and the existing B reference; Open as B assigns the import as B. Both preserve original PNG/EXR bytes in the library and skip A's replacement prompt. Imports require a free slot; a full library is left intact. The folder button and Ctrl+O retain protected Open as A.

In test build 0.0.49, use the **×** button or **Ctrl+Shift+Delete** to clear the current image A. An unprotected image offers **Keep & Clear**, **Save & Clear**, **Discard / Clear**, and **Cancel**. Kept slots and reference B stay available. Keep & Clear requires a free slot.

## Protect A when opening

Open and Ctrl+O ask before replacing an A revision that has not been kept or exported:

- **Keep & Open** stores A, including metadata and notes, then opens the file picker. A full slot library keeps its existing replacement confirmation; cancelled/failed Keep stops Open.
- **Save & Open** saves A through the selected Windows/Blender dialog, then opens the picker. This saves A even when a kept B is being viewed. Cancelled or failed saving stops the flow. Keep is the option that preserves library notes.
- **Discard / Open** chooses a replacement without archiving A.
- **Cancel** closes the protection menu, stops Open, and leaves the current image and view intact. Escape or clicking outside also dismisses the menu.

A is replaced only when the chosen file loads successfully. Cancelling either file picker or choosing an invalid file preserves A. Already kept/exported revisions skip the prompt; editing an unkept exported image's note asks again. Routine Render remains uninterrupted. Save and Copy use the active full image, excluding the wipe divider and viewer overlays.

## Build and test

From the workspace root, set the Blender executable path:

```powershell
$rvBlender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
.\scripts\build.ps1 -Blender $rvBlender
$rvTests = (Resolve-Path tests).Path
Push-Location dist
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'render_probe.py') -- CYCLES
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'render_probe.py') -- BLENDER_EEVEE
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'pass_export_probe.py') -- CYCLES
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'pass_export_probe.py') -- BLENDER_EEVEE
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_smoke.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_header.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_open_image.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_save_dialog.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_open_dialog.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_save_fallback.py')
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'slot_store_probe.py')
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'slots_migration_probe.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_slots.py')
$rvSlotLibrary = (Get-Content (Join-Path (Get-Location).Path 'slots-test-library-path.txt') -Raw).Trim()
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_slots.py') -- --restore $rvSlotLibrary
& $rvBlender --factory-startup --enable-event-simulate --python (Join-Path $rvTests 'ui_slots_hotkeys.py')
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'overwrite_probe.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_channels.py')
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'pixel_values_probe.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_pixel_inspector.py') -- CYCLES
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_pixel_inspector.py') -- BLENDER_EEVEE
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_pixel_accuracy.py') -- CYCLES
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_pixel_accuracy.py') -- BLENDER_EEVEE
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_backgrounds.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_background_render.py') -- CYCLES
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_background_render.py') -- BLENDER_EEVEE
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_render_info_background.py') -- CYCLES
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_render_info_background.py') -- BLENDER_EEVEE
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_shortcuts.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'render_failure_smoke.py')
$env:BLENDER_USER_EXTENSIONS = Join-Path (Get-Location).Path 'test-extensions'
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'package_smoke.py')
Remove-Item Env:BLENDER_USER_EXTENSIONS
Pop-Location
```

The build script creates `dist` and runs Blender from there. The UI tests write their results under `dist`.
