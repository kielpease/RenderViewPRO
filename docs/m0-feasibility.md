# M0 feasibility and architecture decision

Tested on Windows with Blender 5.2.5 LTS, build `5f2fd03c4701`. The agenda listed 5.2.4.

## Decision

Use a detached native Image Editor for the initial viewer. The prototype creates an independent Blender window with `wm.window_new`, assigns Render Result, and scopes a Fit operator, header and sidebar to the owned editor. This retains Blender's display pipeline and leaves the public Render and View Render operators available. An independent pixel buffer remains necessary for Keep, A/B and region merging.

Offer an explicit Render menu command as the fallback for opening RenderView PRO. Blender exposes a global render display preference with None, Screen, Area and Window modes. The prototype has no replacement backend for Blender's native viewer. Its Native Blender Render Display menu exposes the native preference so users can choose None while using the detached editor. The Render in Viewer command opens or reuses the detached viewer, suppresses the automatic display during invocation, and restores the native preference. Foreground tests passed with the native display set to Screen and Window. [Blender Image API](https://docs.blender.org/api/current/bpy.types.Image.html)

## Capability matrix

| Capability | Evidence and remaining validation |
|---|---|
| Window and editor | UI smoke passed creation, existing-window reuse, close and reopen. UI ownership is scoped to the recorded window, screen and area. Reuse does not raise the window. |
| Header, sidebar and shortcuts | Prototype uses native header and sidebar layouts. Scoped Fit poll passed in the viewer and failed in the main editor as expected. Its keymap entry was removed on unregister. Physical key dispatch, text focus, DPI changes and dedicated bottom status remain open. |
| Native F12 and F11 paths | Factory keymap contained both bindings. Invoking the bound operators completed a Cycles render and opened a native render window. Synthetic key events did not trigger a render in this test environment. Physical shortcuts and menu click-through remain open. |
| Disable and background | Unregister removes extension UI hooks and the shortcut. An open detached window becomes a regular Blender editor. Background registration blocks the viewer operator, and both background engine tests kept the original window count. |
| Render lifecycle and pixels | Cycles and EEVEE reported init, pre, post and complete. Render Result reported size `(0, 0)` and zero direct pixels at each background callback and during a foreground Cycles render sampled by a main-thread timer. That render completed with the detached editor open and Blender's automatic render display set to None. In TempScene01.blend (Cycles GPU, 1920 × 1080, 512 samples), the user observed the image sharpening while rendering and confirmed Esc stopped the job. Their screenshots show the completed render at 7.23 s and the noisier partial result still visible after cancellation at 2.30 s. The native status displayed elapsed time in both screenshots. Keyboard focus at cancellation remains unverified. |
| Completed float and alpha | Both engines saved and reloaded 32-bit float RGBA EXRs through `Image.save_render`. Alpha extrema were 0 and 1 in the transparent test scene. Scene settings and file-backed capture costs require additional validation before building a persistent buffer. |
| Border and crop | For a 64×48 render with nonintegral border bounds, both engines produced a 37×29 crop at bottom-left pixel origin (12, 9). Bounds matched truncation for this fixture. The crop matched the corresponding uncropped pixels exactly in all four channels, with zero uncropped alpha outside the border. |
| Passes and view layers | Both `Image.save_render` with interleave and direct `write_still` produced only RGBA in the tested scene. A disposable compositor graph with explicit Render Layers and File Output nodes exported separate Combined and Z EXRs from both view layers in Cycles and EEVEE. Header checks confirmed 32-bit float RGBA and scalar depth channels. Numeric depth round-tripping and integration with an existing compositor graph remain unverified. |
| View transform | Native Image Editor owns display color management. In both engines, increasing exposure by 2 EV changed exported PNG RGB while keeping PNG alpha and the 32-bit float EXR buffer identical. On-screen numerical parity, HDR display and raw/display readouts remain open. |
| Windows integration | Window position and dimensions are exposed as read-only RNA. The installed M1 0.0.9 build restored an 850×620 window and 50% zoom on native render after close and reopen, file load, and Blender restart. The user confirmed that renders from their workflow reopen the viewer and that window size and zoom survive Blender restart. Clipboard image transfer, monitor restoration, always-on-top and focus loss remain open. |
| Follow Mouse and V-Ray | No engine support demonstrated. The prototype has no Follow Mouse control or V-Ray-specific path. |

## Test build and demo

The user confirmed that M1 build 0.0.10 leaves the detached viewer closed on Blender startup, opens it on render, and restores its saved window size and image zoom.

The user confirmed Render, Stop, 1:1, and Fit in M1 build 0.0.11 with their existing viewer settings.

The user confirmed that M1 build 0.0.12 renders through the alternate camera selected in Render Settings and that the camera selection survives reopening Blender.
The user also verified the resolution, scale, and sample controls in the popup.

The user confirmed viewer resizing and Reset View in M1 build 0.0.13. The foreground smoke test also verified the zoom menu, recentering after panning without resizing the window, and restoring the saved zoom after reopening.

The M1 failure-recovery smoke test on Blender 5.2.5 confirmed that clearing the active camera field lets Blender select an available camera, as observed by the user. After removing the camera object and clearing the field in the disposable scene, the viewer reported Render failed and retained the previous image, window size, and render settings. Restoring the camera allowed the next render to complete in the same window.

The Blender extension CLI built and validated `dist/renderview_pro-0.0.3.zip`. The headless package smoke test installed, enabled and removed it through Blender's extension operators using a temporary repository and an isolated extension cache. The GUI smoke test ran against source registration. Install and demo steps are in the [README](../README.md).

M0 stays open for the remaining physical shortcut checks. Live visual refresh is confirmed for Cycles GPU. For M1, retain the last successful image independently of Blender's mutable Render Result and label any displayed partial result as cancelled.
