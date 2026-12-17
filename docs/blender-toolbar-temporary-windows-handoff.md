# Temporary windows and Viewport Focus

RenderView PRO 0.0.63 fixes a window ownership bug reproduced on Windows with Blender 5.2.5 LTS (build `5f2fd03c4701`). A window created with `bpy.ops.wm.window_new()` was a child of the main Blender window. Viewport Focus duplicated or deleted a workspace, and Blender changed the child's screen. The operating-system window and its title survived, but its editor and screen identity changed.

The verified RenderView PRO fix opens Blender's temporary Render window. From the source window, it temporarily sets `preferences.view.render_display_type` to `'WINDOW'`, invokes `bpy.ops.render.view_show('INVOKE_DEFAULT')`, then restores the preference in `finally`. The result had `window.parent is None` and `window.screen.is_temporary is True`. It stayed a single Image Editor when Viewport Focus expanded or restored the main workspace. If the viewer opened while the focus workspace was active, deleting that workspace could still replace the temporary screen. RenderView PRO rebinds the same owned window only when its replacement screen is temporary and contains a single Image Editor.

## Apply the ownership check to the Toolbar panels

- **Render Settings and Rename Objects** use their respective `_shared/floating.py` hosts. The current hosts duplicate an area with `screen.area_dupli` and fullscreen the host editor. Check `window.parent` and `window.screen.is_temporary` on the resulting window before assuming it is isolated. Preserve the captured source window, scene, and view layer for operator execution even if the host is independent.
- **Toolbar Preferences** should undergo the same check in its floating host. If it uses Blender's built-in Preferences window, verify whether opening the real Preferences editor while the Toolbar prompt is present reuses the same native window. Keep unrelated Preferences windows out of the Toolbar's ownership and cleanup logic.

The Render operator is a verified host for the RenderView PRO Image Editor. Treat a temporary host for Properties or Text editors as a separate API probe. Render Settings, Rename Objects, Toolbar Preferences, and RenderView PRO need to coexist without claiming one another's windows. Keep distinct ownership markers and runtime window identities, and validate the expected single editor before reattaching a replaced screen.

To test, open each panel before pressing Space over a viewport, expand and restore, then repeat after opening the panel from inside the focused workspace. Confirm that the same OS window retains its controls and that Apply or Render still targets the source scene or selection. Repeat with RenderView PRO and each panel open together, then close and reopen the panel to check cleanup and reuse.

[Blender window developer documentation](https://developer.blender.org/docs/features/interface/window/)
