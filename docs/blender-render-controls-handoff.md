# RenderView PRO integration for Blender Render Controls

Add an **Open RenderView PRO** button to the Render Settings prompt. The existing Blender operator `renderview_pro.open` opens or focuses the viewer without starting a render. Keep the button available while a render is running so users can inspect the result.

```python
open_viewer = bpy.ops.renderview_pro.open
try:
    open_viewer.get_rna_type()
except KeyError:
    pass  # RenderView PRO is not registered.
else:
    row = layout.row()
    row.enabled = open_viewer.poll()
    row.operator("renderview_pro.open", text="Open RenderView PRO", icon='IMAGE_DATA')
```

The viewer's camera picker shares the registered `Scene.blender_render_controls.camera` selection when Render Controls is available. A viewer render honors that camera lock, temporarily suppresses camera markers, and restores the scene camera and marker bindings after the render. If the lock is empty, the viewer follows Blender's scene camera. Render Controls can keep its existing queue and camera restoration logic.

To verify, open both prompts in one scene with two cameras, change the render camera in either prompt, and check that the other shows the same camera. Start a render from each prompt and check the camera in RenderView PRO's Render Info. Use the open button again and confirm that it focuses the existing viewer.
