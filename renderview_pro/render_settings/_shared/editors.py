"""Open full native editors from a tool's validated source context."""

import bpy
from . import floating


def open_properties(context, section: str) -> str | None:
    """Duplicate an editor into Properties without modifying the source area."""
    if bpy.app.background:
        return 'Floating editors require an interactive Blender window'
    try:
        with floating.invocation_context(context) as source:
            if section == 'MATERIAL' and source.active_object is None:
                return 'Select an object to open Material Properties'
            area = max(source.screen.areas, key=lambda a: a.width * a.height)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            before = {w.as_pointer() for w in source.window_manager.windows}
            with source.temp_override(area=area, region=region):
                result = bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
            if 'FINISHED' not in result:
                return 'Blender could not create the Properties window'
            window = next(w for w in source.window_manager.windows if w.as_pointer() not in before)
            window.scene = source.scene
            window.view_layer = source.view_layer
            window.screen.areas[0].type = 'PROPERTIES'
            window.screen.areas[0].spaces.active.context = section
        return None
    except (RuntimeError, ValueError, StopIteration) as error:
        return str(error)
