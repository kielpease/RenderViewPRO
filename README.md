# RenderView PRO

RenderView PRO is a Windows-first Blender extension for detached render inspection. Version 0.0.34 adds a crosshair for active pixel inspection and clearer Raw/Display labels alongside the dedicated viewer toolbar, channel inspection and render backgrounds for Blender 5.2.5 LTS.

For screenshots and an explanation of the two viewer options, open the [Render Viewer Settings guide](docs/render-viewer-settings.html) in a browser.

## Try the prototype

1. In Blender, open Preferences → Get Extensions and choose **Install from Disk**. Select `dist/renderview_pro-0.0.34.zip` and enable RenderView PRO if Blender leaves it disabled.
2. Choose **Render → RenderView PRO → Open Viewer**. The detached Image Editor displays Blender's Render Result. The header provides **Render**, **Fit**, and **1:1**. Click the current zoom percentage for presets from 12.5% to 400% or **Reset View**. **Shift+F** also resets to a centered Fit in the viewer. The gear beside Render opens **Render Settings** for the active camera, width, height, scale, and Cycles or EEVEE samples. During a render, Blender shows its progress bar with a Stop **×** button. Press N in that editor to show its RenderView PRO sidebar.
3. Choose **Render → RenderView PRO → Render in Viewer** to open or reuse the detached viewer while rendering. **Native Blender Render Display** controls native renders started with F12 or the standard Render menu.
4. Close the detached editor using the window close control. Disabling the extension removes its menu, header, sidebar and keymap. If the detached window is still open, it remains available as a regular Blender editor with its native header restored.

The viewer toolbar contains Render/Stop, Render Settings, Fit, 1:1, zoom, channel controls, background selection and render status. Native Image Editor menus, image selection and slot/layer dropdowns are hidden in the owned viewer. Ordinary Image Editors retain Blender's native controls.

Complete a render using **Render in Viewer** before testing cancellation. The viewer shows the native result during rendering and restores the last completed image from this session after Esc. If there is no completed image to restore, the header labels the visible result as a cancelled partial preview.

Ordinary Blender renders open the viewer by default. **Open Viewer on Native Render** in the RenderView PRO menu controls this behavior. Set **Native Blender Render Display** to **None** if you want only the detached viewer. Save Blender Preferences to keep these settings across restarts.

Opening twice reuses the existing editor. Render in Viewer reopens a closed viewer and shows the active render if one is already in progress. The viewer preserves zoom when switching images after cancellation. The viewer saves its image zoom and, on Windows, its normal window size. Both are restored after reopening or restarting Blender. Saved zoom is applied when an image becomes available. If Blender restores a detached render window from a saved layout, the extension closes it on load. Automatic default-viewer substitution is pending. See the [M0 decision and capability matrix](docs/m0-feasibility.md).

Use **RGB / R / G / B / A** in the viewer header to inspect channels with Blender's native display modes. **R**, **G**, **B**, and **A** select individual grayscale channels; selecting the same channel again returns to RGB. **C** returns to RGB directly. RGB includes alpha transparency. Channel inspection changes only the display, leaving original pixels intact. Shortcuts apply in the viewer; sidebar text fields retain their normal behavior.

The background icon beside **A** opens a standard dropdown: Black (default), Checkerboard, White, Gray, and Custom. Choosing an option closes the dropdown. Custom shows a color swatch beside the button; click it to choose a color. The selection lasts for the Blender session and survives closing/reopening the viewer. Background colors apply only inside the render rectangle; the surrounding workspace keeps Blender's theme background. Exports retain their original pixels and alpha. Checkerboard uses Blender's native display. Custom backgrounds currently use viewport readback; large-window performance, HDR displays and unusual themes need further validation. Theme checker colors must be non-black for transparency coverage to be recovered.

## Pixel inspection

Complete a render through the viewer, then hover over the image. The bottom readout labels **X:**, **Y:**, **R:**, **G:**, **B:** and **A:** and groups Display sRGB RGBA, HSV, HEX with a swatch, and Raw RGBA in a compact strip. The strip uses two lines in narrower windows. The native click sampler is suppressed inside the detached viewer. Coordinates are zero based, with the origin at the bottom left. Click the **eyedropper button beside the background control** to hide/show the readout; it starts enabled and remembers the choice for the session. Its black backing is 50% transparent.

Press **N**, select **RenderView PRO**, and expand **Pixel Inspector** for both Raw and Display values, HSV, a HEX swatch and a matching **Pixel Readout** checkbox. Details remain available with the bottom bar hidden. Leaving the image retains a labeled last sample so you can open the sidebar.

With the readout enabled, the pointer becomes a **crosshair** over inspectable image pixels. Leaving the image, switching the readout off, deactivating the window or disabling the extension restores the native cursor. Mouse clicks yield cursor control to native sampling, panning and UI controls; hover resumes on ordinary pointer movement.

Choose **Display** for the visible sRGB color. **Raw linear** is the source's lighting/color data, and premultiplied raw RGB also includes alpha weighting; these values can be much smaller than displayed RGB. They are floats, not 0–255 channel values. For example, the tested Standard view at +2 EV maps a red patch with raw R≈0.006 to display R≈0.168 (about 43/255). Display floats can exceed the screen range; HEX and the swatch clamp to the visible SDR range. The raw calculations remain unchanged.

Raw values preserve the original buffer, including negative/HDR float values and premultiplied alpha. Byte-image raw values are normalized encoded input values; float buffers are scene linear. Display RGBA uses straight RGB and Blender's current OpenColorIO config, view, look, exposure and gamma, without the chosen background or channel isolation. HEX is **#RRGGBBAA**, clipped and rounded to 8-bit sRGB; the swatch shows that display color with transparency. Changing the readout never edits image pixels.

The native Render Result's Python buffer is unavailable, so hover reads the matching captured Combined image after completion. Live renders, uncaptured slots/layers/views, multilayer images, and unmatched renders explicitly show unavailable; keep using Blender's native sampler for those. Native sampling and middle-mouse pan bindings are preserved. Data images report raw values without a color transform or HEX. Display/HEX conversion is currently verified for SDR sRGB with curves and white balance disabled; unsupported settings retain raw values and direct you to the native sampler. Physical hover/sampler coexistence and large-image performance remain user-demo checks.

Use **Open** or **Ctrl+O** in the detached viewer to inspect a PNG or single-layer EXR. Fixtures are in tests/images. A failed open leaves the current image visible.

The **Save** menu offers **Save Original** for a byte-for-byte PNG or EXR copy and **Save As** for 8-bit RGBA PNG or 32-bit float RGBA EXR. Completed renders have an EXR original. The export excludes viewer overlays, background, and channel isolation. Existing destinations are refused.

The toolbar **Copy** button, **Save → Copy Displayed Image**, or **Ctrl+C** copies the full image through Blender's native 8-bit clipboard conversion. The copy excludes zoom, pan, viewer overlays, background and channel isolation. Transparency on paste depends on the receiving application.

The **Render Info** button shows recorded settings for the completed render or file details for an opened image. Its editable note belongs to the current viewer image and is kept for that image in the session.

The bottom status row shows render state, zoom, channel, and available image metadata above the pixel readout. The eyedropper toggle hides or shows both rows.

The native toolbar groups Render, Open/Save/Copy, channels, utilities, view, and Render Info from left to right. Hover an icon for its label.

Enable **Use as Default Render Viewer** in the viewer's Render Settings or extension preferences to replace Blender's automatic render display. Turning it off restores the prior display mode. Blender's native View Render shortcut remains available.

For a custom toolbar, use the operator identifier `renderview_pro.open` with `layout.operator`, or call `bpy.ops.renderview_pro.open()` from Blender's Python console.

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
