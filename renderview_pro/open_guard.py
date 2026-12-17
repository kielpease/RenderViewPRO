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
    return bool(value and image[image_info.INFO].get('Type') != 'Cleared frame buffer'
                and _saved.get(value)!=image.get(image_info.NOTE,'') and not slots.kept())


def saved(image):
    value=image.get(image_info.INFO,{}).get('Image ID')
    if value:
        _saved[value]=image.get(image_info.NOTE,'')


def saved_once(image):
    return image.get(image_info.INFO,{}).get('Image ID') in _saved


def draw_choices(layout,expected,clear_after=False):
    layout.label(text='Keep or save A before clearing it?' if clear_after else 'Keep or save A before opening another image?',icon='QUESTION')
    if not clear_after:
        layout.label(text='A is replaced only after a new image opens successfully.')
    layout.label(text='Keep preserves notes; Save exports the image pixels.')
    verb = 'Clear' if clear_after else 'Open'
    for action,label,icon in (('KEEP',f'Keep & {verb}','PINNED'),('SAVE',f'Save & {verb}','FILE_TICK'),
                              ('DISCARD',f'Discard / {verb}','FILE_FOLDER'),('CANCEL','Cancel','CANCEL')):
        op=layout.operator('renderview_pro.open_choice',text=label,icon=icon)
        op.action=action
        op.expected=expected
        op.clear_after=clear_after


def resume(context,expected,clear_after=False):
    if expected!=revision():
        raise ValueError('Current image A changed; start the action again to protect the new image')
    def continue_action():
        if clear_after:
            return bpy.ops.renderview_pro.clear_current('EXEC_DEFAULT', approved=True, expected=expected)
        return bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT',approved=True)
    if _in_viewer(context):
        return continue_action()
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
                    continue_action()
                return None
        return .1 if attempts<20 else None
    bpy.app.timers.register(later,first_interval=.1)
    return {'FINISHED'}


class RENDERVIEWPRO_OT_open_guard(bpy.types.Operator):
    bl_idname='renderview_pro.open_guard'
    bl_label='Protect Current Image A'
    expected:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    clear_after:bpy.props.BoolProperty(options={'HIDDEN','SKIP_SAVE'})

    def invoke(self,context,event):
        self.expected=revision()
        expected=self.expected
        clear_after=self.clear_after
        def draw(menu,context):
            draw_choices(menu.layout,expected,clear_after)
        # A transient menu closes when an action is chosen, including Cancel.
        # invoke_popup creates a persistent editing popup instead.
        context.window_manager.popup_menu(draw,title=self.bl_label,icon='QUESTION')
        return {'FINISHED'}

    def draw(self,context):
        draw_choices(self.layout,self.expected,self.clear_after)

    def execute(self,context):
        return {'FINISHED'}


class RENDERVIEWPRO_OT_open_choice(bpy.types.Operator):
    bl_idname='renderview_pro.open_choice'
    bl_label='Protect and Open'
    action:bpy.props.EnumProperty(items=(('KEEP','Keep & Open',''),('SAVE','Save & Open',''),('DISCARD','Discard / Open',''),('CANCEL','Cancel','')))
    expected:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    clear_after:bpy.props.BoolProperty(options={'HIDDEN','SKIP_SAVE'})

    @classmethod
    def description(cls,context,properties):
        if properties.clear_after:
            return {'KEEP':'Keep A in a free slot, then clear A',
                    'SAVE':'Save A, then clear it after a successful export',
                    'DISCARD':'Clear A without keeping or saving it',
                    'CANCEL':'Keep the current image and close this prompt'}[properties.action]
        return {'KEEP':'Keep A in the slot library, then choose a file to open',
                'SAVE':'Save A, then choose a file; cancelling or failed saving stops Open',
                'DISCARD':'Choose a new file without keeping A; cancelled or failed Open retains A',
                'CANCEL':'Keep the current image and close this prompt'}[properties.action]

    def execute(self,context):
        if self.action=='CANCEL':
            return {'FINISHED'}
        if self.expected!=revision():
            self.report({'ERROR'},'Current A changed; start the action again')
            return {'CANCELLED'}
        try:
            if self.action=='KEEP':
                return bpy.ops.renderview_pro.keep('INVOKE_DEFAULT',open_after=not self.clear_after,clear_after=self.clear_after)
            if self.action=='SAVE':
                return bpy.ops.renderview_pro.save_image('INVOKE_DEFAULT',original=True,save_current=True,
                    open_after=not self.clear_after,clear_after=self.clear_after,expected_current=self.expected)
            return resume(context,self.expected,self.clear_after)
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
