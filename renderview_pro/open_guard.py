"""Continue Open only after explicit protection of an unkept current revision."""
import bpy
from . import image_info

_source=_in_viewer=_area_for_window=None
_saved={}
_enabled=False


def revision():
    image=_source() if _source else None
    return image.get(image_info.INFO,{}).get('Image ID','') if image is not None else ''


def needed():
    from . import slots
    value=revision()
    image=_source() if _source else None
    return bool(value and _saved.get(value)!=image.get(image_info.NOTE,'') and not slots.kept())


def saved(image):
    value=image.get(image_info.INFO,{}).get('Image ID')
    if value:
        _saved[value]=image.get(image_info.NOTE,'')


def saved_once(image):
    return image.get(image_info.INFO,{}).get('Image ID') in _saved


def draw_choices(layout,expected):
    layout.label(text='Keep or save A before opening another image?',icon='QUESTION')
    layout.label(text='A is replaced only after a new image opens successfully.')
    layout.label(text='Keep preserves notes; Save exports the image pixels.')
    for action,label,icon in (('KEEP','Keep & Open','PINNED'),('SAVE','Save & Open','FILE_TICK'),
                              ('DISCARD','Discard / Open','FILE_FOLDER'),('CANCEL','Cancel','CANCEL')):
        op=layout.operator('renderview_pro.open_choice',text=label,icon=icon)
        op.action=action
        op.expected=expected


def resume(context,expected):
    if expected!=revision():
        raise ValueError('Current image A changed; choose Open again to protect the new image')
    if _in_viewer(context):
        return bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT',approved=True)
    # File View can still own the execution region until its save callback
    # returns. Wait for it to close, then continue in the original viewer.
    attempts=0
    def later():
        nonlocal attempts
        attempts+=1
        if not _enabled or expected!=revision():
            return None
        for window in bpy.context.window_manager.windows:
            area=_area_for_window(window)
            if area is not None:
                region=next((r for r in area.regions if r.type=='WINDOW'),None)
                with bpy.context.temp_override(window=window,area=area,region=region):
                    bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT',approved=True)
                return None
        return .1 if attempts<20 else None
    bpy.app.timers.register(later,first_interval=.1)
    return {'FINISHED'}


class RENDERVIEWPRO_OT_open_guard(bpy.types.Operator):
    bl_idname='renderview_pro.open_guard'
    bl_label='Protect Current Image A'
    expected:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})

    def invoke(self,context,event):
        self.expected=revision()
        expected=self.expected
        def draw(menu,context):
            draw_choices(menu.layout,expected)
        # A transient menu closes when an action is chosen, including Cancel.
        # invoke_popup creates a persistent editing popup instead.
        context.window_manager.popup_menu(draw,title=self.bl_label,icon='QUESTION')
        return {'FINISHED'}

    def draw(self,context):
        draw_choices(self.layout,self.expected)

    def execute(self,context):
        return {'FINISHED'}


class RENDERVIEWPRO_OT_open_choice(bpy.types.Operator):
    bl_idname='renderview_pro.open_choice'
    bl_label='Protect and Open'
    action:bpy.props.EnumProperty(items=(('KEEP','Keep & Open',''),('SAVE','Save & Open',''),('DISCARD','Discard / Open',''),('CANCEL','Cancel','')))
    expected:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})

    @classmethod
    def description(cls,context,properties):
        return {'KEEP':'Keep A in the slot library, then choose a file to open',
                'SAVE':'Save A, then choose a file; cancelling or failed saving stops Open',
                'DISCARD':'Choose a new file without keeping A; cancelled or failed Open retains A',
                'CANCEL':'Keep the current image and close this prompt'}[properties.action]

    def execute(self,context):
        if self.action=='CANCEL':
            return {'FINISHED'}
        if self.expected!=revision():
            self.report({'ERROR'},'Current A changed; choose Open again')
            return {'CANCELLED'}
        try:
            if self.action=='KEEP':
                return bpy.ops.renderview_pro.keep('INVOKE_DEFAULT',open_after=True)
            if self.action=='SAVE':
                return bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT',original=True,save_current=True,open_after=True,expected_current=self.expected)
            return resume(context,self.expected)
        except (RuntimeError,ValueError) as failure:
            self.report({'ERROR'},str(failure))
            return {'CANCELLED'}


def register(in_viewer,source,area_for_window):
    global _source,_in_viewer,_area_for_window,_enabled
    _enabled=True
    _source,_in_viewer,_area_for_window=source,in_viewer,area_for_window
    for cls in (RENDERVIEWPRO_OT_open_guard,RENDERVIEWPRO_OT_open_choice):
        bpy.utils.register_class(cls)


def unregister():
    global _enabled
    _enabled=False
    _saved.clear()
    for cls in (RENDERVIEWPRO_OT_open_choice,RENDERVIEWPRO_OT_open_guard):
        bpy.utils.unregister_class(cls)
