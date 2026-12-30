"""Independent Cycles and EEVEE controls bound to live scene settings."""

import bpy
from ._shared import floating
from ._shared.editors import open_properties
from . import rendering
from .scene_settings import migrate


def _engine_changed(self, context):
    if not self.initializing:
        context.scene.render.engine = self.engine


def _prop_if(layout, owner, name, text=None):
    if owner is not None and name in owner.bl_rna.properties:
        layout.prop(owner, name, **({'text': text} if text is not None else {}))


_SIZE_PRESETS = {
    'HD': (1280, 720),
    'FULL_HD': (1920, 1080),
    'QHD': (2560, 1440),
    'UHD': (3840, 2160),
    'UHD_8K': (7680, 4320),
    'SQUARE': (1080, 1080),
    'PORTRAIT': (1080, 1920),
}
_SIZE_PRESET_NAMES = {
    'HD': 'HD', 'FULL_HD': 'Full HD', 'QHD': 'QHD', 'UHD': '4K UHD',
    'UHD_8K': '8K UHD', 'SQUARE': 'Square', 'PORTRAIT': 'Portrait',
}


class RENDERVIEWPRO_SETTINGS_OT_output_size(bpy.types.Operator):
    bl_idname = 'renderview_pro.settings_output_size'
    bl_label = 'Output Size Preset'
    bl_options = {'UNDO'}

    preset: bpy.props.EnumProperty(items=tuple(
        (key, f'{_SIZE_PRESET_NAMES[key]} {width}x{height}',
         f'Set render resolution to {width}x{height}')
        for key, (width, height) in _SIZE_PRESETS.items()))

    def execute(self, context):
        render = context.scene.render
        render.resolution_x, render.resolution_y = _SIZE_PRESETS[self.preset]
        return {'FINISHED'}


class RENDERVIEWPRO_SETTINGS_MT_passes(bpy.types.Menu):
    bl_idname = 'RENDERVIEWPRO_SETTINGS_MT_passes'
    bl_label = 'Render Passes'

    def draw(self, context):
        layer = context.view_layer
        layout = self.layout
        layout.label(text=layer.name, icon='RENDERLAYERS')
        for names in (
            ('combined', 'z', 'mist', 'normal', 'vector', 'position', 'uv'),
            ('emit', 'environment', 'shadow', 'ambient_occlusion',
             'diffuse_direct', 'diffuse_indirect', 'diffuse_color',
             'glossy_direct', 'glossy_indirect', 'glossy_color',
             'transmission_direct', 'transmission_indirect', 'transmission_color',
             'indexob', 'indexma'),
            ('cryptomatte_object', 'cryptomatte_material', 'cryptomatte_asset'),
        ):
            layout.separator()
            for name in names:
                _prop_if(layout, layer, f'use_pass_{name}')
        cycles = getattr(layer, 'cycles', None)
        if context.scene.render.engine == 'CYCLES':
            _prop_if(layout, cycles, 'denoising_store_passes')


class RENDERVIEWPRO_SETTINGS_OT_render_controls(bpy.types.Operator):
    bl_idname = 'renderview_pro.open_render_settings'
    bl_label = 'Render Settings'
    bl_description = 'Open Render Settings: choose the render camera, frames, engine, sampling, passes and output'
    initializing: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})
    engine: bpy.props.EnumProperty(name='Engine', items=(('CYCLES', 'Cycles', ''),
                                                        ('BLENDER_EEVEE', 'EEVEE', '')),
                                    update=_engine_changed)
    viewport_id: bpy.props.StringProperty(options={'HIDDEN'})

    cancel = floating.cancel_window
    modal = floating.modal

    def invoke(self, context, event):
        # Also initialize when focusing an already-open Settings window.
        try:
            rendering.output_paths.initialize(context.scene)
        except (OSError, ValueError) as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        if context.window is not None and context.window.screen.is_temporary:
            source = next((window for window in context.window_manager.windows
                           if not window.screen.is_temporary and window.scene == context.scene), None)
            if source is None:
                self.report({'WARNING'}, 'Open Render Settings from a main window in this scene')
                return {'CANCELLED'}
            area = max(source.screen.areas, key=lambda item: item.width * item.height)
            with context.temp_override(window=source, area=area, region=None):
                return floating.begin(self, context)
        opening = floating.begin(self, context)
        if opening is not None:
            return opening
        self.initializing = True
        self.engine = context.scene.render.engine if context.scene.render.engine in {
            'CYCLES', 'BLENDER_EEVEE'} else 'CYCLES'
        self.initializing = False
        self.viewport_id = floating.source_area_id(context)
        migrate(context.scene)
        rendering.initialize_camera(context.scene)
        return floating.show(self, context, width=480, confirm_text='Close')

    def draw(self, context):
        layout, scene = self.layout, context.scene
        settings = getattr(scene, rendering.SETTINGS)
        row = layout.row()
        row.scale_y = 2.0
        row.enabled = not rendering.busy()
        row.operator('renderview_pro.start_render_queue', text='RENDER', icon='RENDER_STILL')
        layout.operator('renderview_pro.open', text='Open RenderView PRO', icon='IMAGE_DATA')
        if rendering.busy():
            layout.operator('renderview_pro.stop_render_queue', icon='CANCEL')
        layout.label(text=rendering.status())
        controls = layout.column()
        controls.enabled = not rendering.busy()
        controls.row(align=True).prop(settings, 'mode', expand=True)
        if settings.mode == 'CUSTOM':
            controls.prop(settings, 'frames', text='Frames (e.g. 1-4,5,8)')
        elif settings.mode == 'SINGLE':
            controls.prop(scene, 'frame_current', text='Frame')
        else:
            row = controls.row(align=True)
            row.prop(scene, 'frame_start', text='Start')
            row.prop(scene, 'frame_end', text='End')
            controls.prop(scene, 'frame_step', text='Step')
        controls.prop_search(settings, 'camera', scene, 'objects', text='Render Camera')
        camera = rendering.effective_camera(scene)
        if camera is None:
            controls.label(text='Add or choose a camera in this scene.', icon='ERROR')
        else:
            controls.label(text=f'Locked to: {camera.name}', icon='LOCKED')
        controls.separator(factor=0.7)
        override = controls.box()
        override.prop(settings, 'use_material_override')
        if settings.use_material_override:
            override.prop_search(settings, 'override_material', bpy.data, 'materials')
        controls.separator(factor=0.7)
        controls.label(text='Single: Render Result. Custom / All: save image sequence.')
        layout = controls
        layout.prop(self.properties, 'engine')
        box = layout.box()
        engine = scene.render.engine
        if engine == 'CYCLES':
            cycles = scene.cycles
            box.label(text='Cycles Sampling')
            for name in ('device', 'preview_samples', 'samples', 'use_adaptive_sampling',
                         'adaptive_threshold', 'use_denoising', 'use_preview_denoising'):
                row = box.row()
                if name == 'adaptive_threshold':
                    row.enabled = cycles.use_adaptive_sampling
                _prop_if(row, cycles, name, 'Render Samples' if name == 'samples' else None)
            memory = layout.box()
            memory.label(text='Cycles Memory')
            _prop_if(memory, cycles, 'tile_size', 'Render Tile Size')
        elif engine == 'BLENDER_EEVEE':
            eevee = getattr(scene, 'eevee', None)
            box.label(text='EEVEE Sampling')
            for name in ('taa_samples', 'taa_render_samples', 'use_taa_reprojection',
                         'use_raytracing', 'use_shadow_jitter_viewport'):
                _prop_if(box, eevee, name)
        else:
            box.label(text='Select Cycles or EEVEE to show its controls')
        layout.separator(factor=1.2)
        pass_row = layout.row()
        pass_row.scale_y = 1.15
        pass_row.menu(RENDERVIEWPRO_SETTINGS_MT_passes.bl_idname,
                      text='Render Passes', icon='RENDERLAYERS')
        layout.separator(factor=1.0)
        output = layout.box()
        output.label(text='Output')
        output.operator_menu_enum(RENDERVIEWPRO_SETTINGS_OT_output_size.bl_idname, 'preset',
                                  text='Size Presets', icon='PRESET')
        row = output.row(align=True)
        row.prop(scene.render, 'resolution_x', text='Width')
        row.prop(scene.render, 'resolution_y', text='Height')
        output.prop(scene.render, 'resolution_percentage')
        output.prop(scene.render, 'filepath', text='Save To')
        output.label(text=rendering.output_paths.directory(scene, initialize_defaults=False), icon='FILE_FOLDER')
        if settings.mode != 'SINGLE':
            output.prop(settings, 'separator')
        _prop_if(output, scene.render.image_settings, 'media_type')
        output.prop(scene.render.image_settings, 'file_format')
        output.label(text='Output format and separator save with this scene.')
        command = layout.operator('renderview_pro.settings_full_properties', text='Full Render Properties')

        layout.label(text='Changes apply directly to this scene.')

    @floating.close_on_finish
    def execute(self, context):
        return {'FINISHED'}



class RENDERVIEWPRO_SETTINGS_OT_full_properties(bpy.types.Operator):
    bl_idname = 'renderview_pro.settings_full_properties'
    bl_label = 'Open Full Render Properties'

    def execute(self, context):
        error = open_properties(context, 'RENDER')
        if error:
            self.report({'WARNING'}, error)
            return {'CANCELLED'}
        return {'FINISHED'}


CLASSES = (RENDERVIEWPRO_SETTINGS_OT_output_size, RENDERVIEWPRO_SETTINGS_MT_passes,
           RENDERVIEWPRO_SETTINGS_OT_render_controls, RENDERVIEWPRO_SETTINGS_OT_full_properties)
