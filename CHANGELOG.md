# Changelog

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













