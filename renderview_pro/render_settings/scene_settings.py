"""Import the standalone Render Controls scene data without rewriting it."""

import bpy

SETTINGS = 'renderview_pro_settings'
LEGACY = 'blender_render_controls'
_ENUMS = {
    'mode': ('SINGLE', 'CUSTOM', 'ALL'),
    'separator': ('UNDERSCORE', 'DOT', 'NONE'),
}


def migrate(scene):
    settings = getattr(scene, SETTINGS)
    if settings.legacy_imported:
        return settings
    legacy = scene.get(LEGACY)
    if legacy is None and hasattr(scene, 'bl_system_properties_get'):
        system = scene.bl_system_properties_get()
        legacy = system.get(LEGACY) if system is not None else None
    if legacy is None:
        return settings
    for name in ('mode', 'frames', 'separator', 'camera', 'use_material_override', 'override_material'):
        if settings.is_property_set(name) or name not in legacy:
            continue
        value = legacy[name]
        if name in _ENUMS and isinstance(value, int):
            options = _ENUMS[name]
            if not 0 <= value < len(options):
                continue
            value = options[value]
        if name == 'camera' and not (isinstance(value, bpy.types.Object)
                and value.type == 'CAMERA' and scene.objects.get(value.name) == value):
            continue
        if name == 'override_material' and not isinstance(value, bpy.types.Material):
            continue
        try:
            setattr(settings, name, value)
        except (TypeError, ValueError) as error:
            print(f'RenderView PRO skipped legacy setting {name}: {error}')
    settings.legacy_imported = True
    return settings
