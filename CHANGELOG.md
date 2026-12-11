# Changelog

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
