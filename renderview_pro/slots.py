"""Kept-image browsing and overlay UI; current render stays independent."""
import json
import os
import textwrap
import re
from hashlib import sha256
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from time import monotonic

import bpy


from . import image_export, image_info, storage_paths
from . import image_refs, render_passes
from .slot_store import SlotStore, FullError, atomic_json

_in_viewer = _current_source = _refresh = _preferences = None
_store = None
_project = None
_temporary = None
_selected = None
_image = None
_shown = False
drawer_width = 320
_drawer_module = None
_pass_for_image = None
_selected_passes = None
_pass_error = ''
_last_note_check = 0
error = ''


def _settings_path():
    return Path(bpy.utils.user_resource('CONFIG')) / 'renderview_pro' / 'slots-ui.json'


def root_path():
    preferences = _preferences(bpy.context) if _preferences else None
    override = preferences.slot_storage_directory if preferences else ''
    project = bpy.data.filepath
    if not project:
        return None
    if override:
        identity = sha256(os.path.normcase(str(Path(project).resolve())).encode()).hexdigest()[:12]
        return Path(bpy.path.abspath(override)) / (Path(project).name + '-' + identity)
    if project:
        return Path(project).parent / 'RenderViewPRO' / Path(project).name
    return None


def storage_details():
    """Describe intended and active storage without creating folders in draw()."""
    desired=root_path()
    active=_store.root if _store is not None else desired
    mode='Temporary (unsaved project)' if desired is None else 'Automatic project folder'
    preferences=_preferences(bpy.context) if _preferences else None
    if desired is not None and preferences and preferences.slot_storage_directory:
        mode='Custom base / project library'
    if active is None and _temporary is not None:
        active=Path(_temporary.name)
    return mode,active,desired


def path_lines(path,width=64):
    lines=[]
    line=''
    for part in re.split(r'(?<=[\\/])',str(path)):
        if line and len(line+part)>width:
            lines.append(line)
            line=''
        if len(part)>width:
            pieces=textwrap.wrap(part,width=width,break_on_hyphens=False)
            lines.extend(pieces[:-1])
            part=pieces[-1]
        line+=part
    if line:
        lines.append(line)
    return lines


def draw_storage(layout):
    mode,active,desired=storage_details()
    box=layout.box()
    box.label(text='Slot storage: '+mode,icon='FILE_FOLDER')
    for line in path_lines(active if active else 'Created when the viewer first opens'):
        box.label(text=line)
    if desired is None:
        box.label(text='Save the project to retain kept images after closing Blender.')
    elif active!=desired:
        box.label(text='Pending destination (current library retained):',icon='ERROR')
        for line in path_lines(desired):
            box.label(text=line)
    row = box.row()
    row.enabled = _store is not None
    row.operator_context = 'INVOKE_DEFAULT'
    row.operator('renderview_pro.cleanup_recovery', text='Clean Older Recovery Files...', icon='TRASH')
    box.label(text='Cleanup protects active slots and the previous index.')


def ensure():
    global _store, _project, _temporary, error
    desired = root_path()
    key = str(desired) if desired is not None else ''
    if _store is not None and key == _project:
        return _store
    sync_notes()
    if desired is None:
        if _temporary is None:
            base = storage_paths.unsaved_slots_root()
            base.mkdir(parents=True, exist_ok=True)
            _temporary = TemporaryDirectory(prefix='session-', dir=base)
        desired = Path(_temporary.name)
    try:
        destination = SlotStore(desired)
        # An unsaved project's kept images follow its first successful save.
        if _store is not None and _temporary is not None and _store.root == Path(_temporary.name) and _store.data['slots']:
            if destination.data['slots']:
                raise ValueError('The destination already has slots; temporary slots were retained. Choose an empty storage override before closing Blender')
            with destination.locked():
                if destination.data['slots']:
                    raise ValueError('The destination library changed; temporary slots were retained')
                created = []
                created_directories = []
                try:
                    for entry in _store.data['slots']:
                        assets = [_store.path(entry), *[_store.thumb(entry,s) for s in ('','-selected','-b','-selected-b')]]
                        pass_directory = _store.pass_path(entry)
                        if pass_directory.is_dir():
                            assets.extend(path for path in pass_directory.rglob('*') if path.is_file())
                        for source in assets:
                            target = destination.root / source.relative_to(_store.root)
                            if not target.parent.exists():
                                target.parent.mkdir(parents=True)
                                created_directories.append(target.parent)
                            with source.open('rb') as inp, target.open('xb') as out:
                                created.append(target)
                                copyfileobj(inp,out)
                                out.flush()
                                os.fsync(out.fileno())
                    destination.commit(json.loads(json.dumps(_store.data)))
                except Exception:
                    for target in created:
                        target.unlink(missing_ok=True)
                    for directory in reversed(created_directories):
                        try:
                            directory.rmdir()
                        except OSError:
                            pass
                    raise
        current()
        _store, _project = destination, key
        if _drawer_module is not None:
            _drawer_module.clear()
        error = ''
    except (OSError, ValueError, KeyError, TypeError) as failure:
        error = str(failure)
        _project = key
        if _store is None:
            raise
    return _store


def sync_notes():
    if _store is None:
        return
    image = selected_image() if _selected else (_current_source() if _current_source else None)
    if image is None:
        return
    revision = image.get(image_info.INFO, {}).get('Image ID')
    entry = next((e for e in _store.data['slots'] if e['revision'] == revision), None)
    if entry is not None and entry['note'] != image.get(image_info.NOTE, ''):
        _store.update(entry['id'], note=image.get(image_info.NOTE, ''))
        current_image = _current_source() if _current_source else None
        if current_image is not None and current_image.get(image_info.INFO, {}).get('Image ID') == revision:
            current_image[image_info.NOTE] = image.get(image_info.NOTE, '')


def tick():
    global _last_note_check, error
    if monotonic() - _last_note_check < .5:
        return
    _last_note_check = monotonic()
    if _store is not None:
        try:
            sync_notes()
        except (OSError, ValueError) as failure:
            error = f'Note not saved: {failure}'
        if _shown and _drawer_module is not None:
            _drawer_module.prepare()


def selected_image():
    global _selected,_image
    if _image is not None and not image_refs.alive(_image):
        _selected,_image=None,None
    return _image if _selected else None


def visible(area):
    return _shown


def handle_event(context,window,area,event):
    return _drawer_module is not None and _drawer_module.handle_event(context,window,area,event)


def current(flush=True):
    global _selected, _image, _selected_passes, _pass_error
    if flush:
        sync_notes()
    if _selected_passes is not None:
        _selected_passes.close()
        _selected_passes = None
    _pass_error = ''
    _selected = None
    previous, _image = _image, None
    if previous is not None:
        # Detach before removing the owned preview datablock.
        if _refresh:
            _refresh(preserve_origin=True)
        image_refs.remove(previous)


def select(identity):
    global _selected, _image, _selected_passes, _pass_error
    store = ensure()
    sync_notes()
    entry = next((e for e in store.data['slots'] if e['id'] == identity), None)
    if entry is None:
        raise ValueError('This slot is empty or no longer available')
    # Load/validate before releasing the image currently on screen.
    image = bpy.data.images.load(str(store.path(entry)), check_existing=False)
    try:
        if min(image.size) <= 0 or not image.has_data:
            raise ValueError('Kept image is missing or unreadable')
        image.name = 'RenderView PRO Slot — ' + entry['name']
        image.use_view_as_render = entry['view_as_render']
        image.colorspace_settings.name = entry['color_space']
        image[image_info.INFO] = entry['metadata']
        image[image_info.NOTE] = entry['note']
        index = next(i for i,e in enumerate(store.data['slots']) if e['id'] == identity)
        image['renderview_slot_label'] = f'Slot {index+1:02d} · {entry["name"]}'
    except Exception:
        bpy.data.images.remove(image)
        raise
    capture = None
    capture_error = ''
    if entry.get('pass_storage', 0):
        try:
            capture = render_passes.PassCapture.from_persisted(store.pass_path(entry))
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as failure:
            capture_error = f'Kept pass data unavailable: {failure}'
    previous = _image
    previous_passes = _selected_passes
    _selected, _image = identity, image
    _selected_passes, _pass_error = capture, capture_error
    _refresh(preserve_origin=True)
    if previous is not None:
        image_refs.remove(previous)
    if previous_passes is not None:
        previous_passes.close()


def selected_passes():
    return _selected_passes


def selected_pass_error():
    return _pass_error


def _update_selected_label():
    if _image is None or _store is None:
        return
    for index,entry in enumerate(_store.data['slots']):
        if entry['id'] == _selected:
            _image.name = 'RenderView PRO Slot — '+entry['name']
            _image['renderview_slot_label'] = f'Slot {index+1:02d} · {entry["name"]}'
            return


def _thumbnails(image, scene, store, entry):
    scaled = image.copy()
    sample = None
    try:
        width, height = image.size
        canvas_width,canvas_height=512,320
        ratio = min(488 / width, 296 / height)
        scaled.scale(max(1,round(width*ratio)), max(1,round(height*ratio)))
        with TemporaryDirectory(dir=store.root) as temporary:
            path = Path(temporary) / 'thumbnail.png'
            image_export.save_as(scaled, scene, path)
            sample = bpy.data.images.load(str(path), check_existing=False)
            w,h = sample.size
            pixels = list(sample.pixels[:])
            for state in ('','-selected','-b','-selected-b'):
                border = (.15,.43,.85,1) if 'selected' in state else (.22,.22,.22,1)
                output = list(border) * (canvas_width*canvas_height)
                for y in range(8,canvas_height-8):
                    for x in range(8,canvas_width-8):
                        offset = (y*canvas_width+x)*4
                        grey = .12 if ((x//24+y//24)%2) else .18
                        output[offset:offset+4] = [grey,grey,grey,1]
                for y in range(h):
                    for x in range(w):
                        src = (y*w+x)*4
                        dst = ((y+(canvas_height-h)//2)*canvas_width+x+(canvas_width-w)//2)*4
                        alpha = pixels[src+3]
                        output[dst:dst+3] = [pixels[src+c]*alpha+output[dst+c]*(1-alpha) for c in range(3)]
                if state.endswith('-b'):
                    for y in range(264,308):
                        for x in range(456,500):
                            offset = (y*canvas_width+x)*4
                            output[offset:offset+4] = [.12,.7,.28,1]
                    glyph = ('1110','1001','1001','1110','1001','1001','1110')
                    for gy,row in enumerate(glyph):
                        for gx,bit in enumerate(row):
                            if bit == '1':
                                for dy in range(4):
                                    for dx in range(4):
                                        offset = ((298-gy*4-dy)*canvas_width+468+gx*4+dx)*4
                                        output[offset:offset+4] = [1,1,1,1]
                framed = bpy.data.images.new('RenderView PRO thumbnail',width=canvas_width,height=canvas_height,alpha=True)
                try:
                    framed.pixels.foreach_set(output)
                    framed.filepath_raw = str(store.thumb(entry,state))
                    framed.file_format = 'PNG'
                    framed.save()
                    with store.thumb(entry,state).open('r+b') as stream:
                        os.fsync(stream.fileno())
                finally:
                    bpy.data.images.remove(framed)
    finally:
        if sample is not None:
            bpy.data.images.remove(sample)
        bpy.data.images.remove(scaled)


def kept(image=None):
    image = image or (_current_source() if _current_source else None)
    if image is None or _store is None:
        return False
    revision = image.get(image_info.INFO, {}).get('Image ID')
    return any(e['revision'] == revision for e in _store.data['slots'])


def keep(context, replace_oldest=False, expected_victim=None, *, image=None, assign_reference=True):
    store = ensure()
    image = image if image is not None else _current_source()
    if image is None:
        raise ValueError('Complete a render or open an image before using Keep')
    metadata = dict(image.get(image_info.INFO, {}))
    revision = metadata.get('Image ID')
    if not revision:
        raise ValueError('This image has no captured revision identity')
    metadata.update(_view_as_render=image.use_view_as_render, _color_space=image.colorspace_settings.name)
    source = bpy.path.abspath(image.filepath, library=image.library)
    pass_capture = _pass_for_image(image) if _pass_for_image is not None else None
    entry, added = store.keep(source, revision, metadata, image.get(image_info.NOTE, ''),
        lambda entry: _thumbnails(image, context.scene, store, entry),
        replace_oldest=replace_oldest,expected_victim=expected_victim,assign_reference=assign_reference,
        write_passes=pass_capture.persist if pass_capture is not None and pass_capture.outputs else None)
    if _drawer_module is not None:
        _drawer_module.clear()
        if _shown:
            _drawer_module.prepare()
    _update_selected_label()
    _refresh()
    return entry, added


class RENDERVIEWPRO_OT_keep(bpy.types.Operator):
    bl_idname = 'renderview_pro.keep'
    bl_label = 'Keep Current Render'
    bl_description = 'Store the current original in slot 01; repeating Keep does not duplicate it (K)'
    replace_oldest: bpy.props.BoolProperty(default=False, options={'HIDDEN','SKIP_SAVE'})
    expected_revision: bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    expected_victim: bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    open_after: bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    clear_after: bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return (_in_viewer is not None and _in_viewer(context) and _current_source() is not None
                and not bpy.app.is_job_running('RENDER'))

    def invoke(self, context, event):
        self.replace_oldest = False
        self.expected_revision = _current_source().get(image_info.INFO,{}).get('Image ID','')
        self.expected_victim = ''
        try:
            store = ensure()
        except (OSError,ValueError) as failure:
            self.report({'ERROR'}, str(failure))
            return {'CANCELLED'}
        if len(store.data['slots']) == 8 and not kept():
            if self.clear_after:
                self.report({'ERROR'}, 'Free a slot before choosing Keep & Clear')
                return {'CANCELLED'}
            if all(e.get('locked') for e in store.data['slots']):
                self.report({'ERROR'}, 'All eight slots are locked')
                return {'CANCELLED'}
            self.replace_oldest = True
            self.expected_victim = next(e['id'] for e in reversed(store.data['slots']) if not e.get('locked'))
            return context.window_manager.invoke_props_dialog(self, width=440,
                title='Replace oldest unlocked slot?', confirm_text='Replace', cancel_default=True)
        return self.execute(context)

    def draw(self, context):
        self.layout.label(text='All eight slots are occupied.')
        victim = next((e for e in reversed(_store.data['slots']) if not e.get('locked')),None)
        if victim:
            self.layout.label(text='Replace: '+victim['name'])
        self.layout.label(text='Original files remain in the library for recovery.')

    def execute(self, context):
        if not self.poll(context):
            self.report({'ERROR'}, 'Wait for a completed image before using Keep')
            return {'CANCELLED'}
        if self.expected_revision and self.expected_revision != _current_source().get(image_info.INFO,{}).get('Image ID'):
            self.report({'ERROR'}, 'The current image changed; try Keep again')
            return {'CANCELLED'}
        try:
            _entry, added = keep(context,self.replace_oldest and not self.clear_after,
                                 self.expected_victim or None,assign_reference=not self.clear_after)
        except (OSError, ValueError, RuntimeError, KeyError) as failure:
            self.report({'ERROR'}, f'Could not Keep: {failure}')
            return {'CANCELLED'}
        self.report({'INFO'}, 'Kept in slot 01' if added else 'This revision is already kept')
        if self.open_after or self.clear_after:
            from . import open_guard
            try:
                return open_guard.resume(context,self.expected_revision or open_guard.revision(),self.clear_after)
            except (ValueError,RuntimeError) as failure:
                self.report({'ERROR'},str(failure))
                return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_OT_slot_select(bpy.types.Operator):
    bl_idname = 'renderview_pro.slot_select'
    bl_label = 'View Kept Slot'
    bl_description = 'Preview this kept image without changing A or B'
    identity: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return _in_viewer is not None and _in_viewer(context) and not bpy.app.is_job_running('RENDER')

    def execute(self, context):
        from . import comparison
        comparison.disable()
        try:
            select(self.identity)
        except (OSError,ValueError,RuntimeError,KeyError) as failure:
            self.report({'ERROR'}, str(failure))
            return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_OT_current(bpy.types.Operator):
    bl_idname = 'renderview_pro.current'
    bl_label = 'A — Current Render'
    bl_description = 'Return to A, the independent current image (Home); the A key still inspects Alpha'

    @classmethod
    def poll(cls, context):
        return _in_viewer is not None and _in_viewer(context)

    def execute(self, context):
        from . import comparison
        comparison.disable()
        try:
            current()
        except (OSError,ValueError) as failure:
            self.report({'ERROR'}, str(failure))
            return {'CANCELLED'}
        _refresh()
        return {'FINISHED'}


def apply_visibility(area):
    if _drawer_module is not None:
        if _shown:
            _drawer_module.prepare()
        else:
            _drawer_module.deactivate()
    area.tag_redraw()


def save_settings():
    path = _settings_path()
    path.parent.mkdir(parents=True,exist_ok=True)
    atomic_json(path,{'shown':_shown,'width':drawer_width})


class RENDERVIEWPRO_OT_compare(bpy.types.Operator):
    bl_idname = 'renderview_pro.compare'
    bl_label = 'Compare Current / B'
    bl_description = 'Alternate Current Render and the B reference (Space); another slot returns to Current first'

    @classmethod
    def poll(cls, context):
        return RENDERVIEWPRO_OT_slot_select.poll(context)

    def execute(self, context):
        from . import comparison
        comparison.disable()
        try:
            store=ensure()
            if _selected is not None:
                current()
                _refresh()
            elif store.data.get('reference') and _current_source() is not None:
                select(store.data['reference'])
            else:
                self.report({'INFO'},'Keep an image and assign B before comparing')
        except (OSError,ValueError,RuntimeError,KeyError) as failure:
            self.report({'ERROR'},str(failure))
            return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_OT_slots_toggle(bpy.types.Operator):
    bl_idname = 'renderview_pro.slots_toggle'
    bl_label = 'Slots'
    bl_description = 'Show or hide the kept-image overlay drawer (S)'

    @classmethod
    def poll(cls, context):
        return _in_viewer is not None and _in_viewer(context)

    def execute(self, context):
        global _shown
        try:
            ensure()
            _shown = not visible(context.area)
            apply_visibility(context.area)
            save_settings()
        except (OSError,ValueError) as failure:
            self.report({'ERROR'}, str(failure))
            return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_OT_slot_action(bpy.types.Operator):
    bl_idname = 'renderview_pro.slot_action'
    bl_label = 'Kept Slot'
    identity: bpy.props.StringProperty()
    action: bpy.props.EnumProperty(items=(('LOCK','Lock',''),('REFERENCE','Set B',''),('REMOVE','Remove',''),('RENAME','Rename',''),('INFO','Slot Info','')))
    name: bpy.props.StringProperty(name='Name')
    note: bpy.props.StringProperty(name='Note')
    show_details: bpy.props.BoolProperty(name='More Metadata',default=False,options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        return {'LOCK':'Protect this slot from removal or replacement',
                'REFERENCE':'Use this kept image as the B reference',
                'REMOVE':'Remove this visible slot; its original stays archived for recovery',
                'RENAME':'Rename this kept slot','INFO':'View slot information and storage; edit its name and note'}.get(properties.action,'Kept slot')

    @classmethod
    def poll(cls, context):
        return RENDERVIEWPRO_OT_slot_select.poll(context)

    def invoke(self, context, event):
        if self.action == 'REMOVE':
            return context.window_manager.invoke_confirm(self,event,title='Remove kept slot?',message='The slot will be removed. Its original file stays archived for recovery.',confirm_text='Remove')
        if self.action in {'RENAME','INFO'}:
            sync_notes()
            entry = next(e for e in ensure().data['slots'] if e['id'] == self.identity)
            self.name = entry['name']
            self.note = entry['note']
            return context.window_manager.invoke_props_dialog(self,title='Slot Info' if self.action=='INFO' else 'Rename Slot',width=560)
        return self.execute(context)

    def draw(self, context):
        self.layout.prop(self,'name')
        if self.action=='INFO':
            entry=next((e for e in ensure().data['slots'] if e['id']==self.identity),None)
            if entry is None:
                return
            self.layout.prop(self,'note')
            for label,value in entry['metadata'].items():
                if not self.show_details and label not in {'Type','Scene','Frame','Engine','Dimensions','Precision','Color space','Duration'}:
                    continue
                row=self.layout.split(factor=.3)
                row.label(text=label)
                row.label(text=str(value))
            self.layout.prop(self,'show_details')
            self.layout.separator()
            self.layout.label(text='Kept original:')
            for line in path_lines(_store.path(entry)):
                self.layout.label(text=line)
            draw_storage(self.layout)

    def execute(self, context):
        try:
            store = ensure()
            entry = next(e for e in store.data['slots'] if e['id'] == self.identity)
            sync_notes()
            if self.action == 'LOCK':
                store.update(self.identity,locked=not entry.get('locked',False))
            elif self.action == 'REFERENCE':
                store.reference(self.identity)
            elif self.action in {'RENAME','INFO'}:
                changes={'name':self.name.strip() or 'Kept image'}
                if self.action=='INFO':
                    changes['note']=self.note
                store.update(self.identity,**changes)
                if self.action=='INFO':
                    for image in (selected_image(),_current_source()):
                        if image is not None and image.get(image_info.INFO,{}).get('Image ID')==entry['revision']:
                            image[image_info.NOTE]=self.note
            else:
                store.remove(self.identity)
                if _selected == self.identity:
                    current()
            _update_selected_label()
            _refresh()
        except (OSError,ValueError,StopIteration) as failure:
            self.report({'ERROR'}, str(failure))
            return {'CANCELLED'}
        return {'FINISHED'}


class RENDERVIEWPRO_OT_cleanup_recovery(bpy.types.Operator):
    bl_idname = 'renderview_pro.cleanup_recovery'
    bl_label = 'Clean Older Recovery Files'
    bl_description = 'Preview and remove unused managed files; retain active slots and the previous recovery index'
    token: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    library: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    reclaim_size: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    assets: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _store is not None

    def invoke(self, context, event):
        if not (_store.root / 'index.json').is_file():
            self.report({'INFO'}, 'No saved slot index is available for cleanup')
            return {'CANCELLED'}
        try:
            plan = _store.cleanup_plan(_cleanup_protected_paths())
            self.library = str(_store.root.resolve())
            self.token = plan['token']
            self.reclaim_size = f"{plan['bytes'] / 1048576:.1f} MiB"
            self.assets = len(plan['assets'])
        except (OSError, ValueError) as failure:
            self.report({'ERROR'}, f'Cleanup preview stopped: {failure}')
            return {'CANCELLED'}
        if not self.assets:
            self.report({'INFO'}, 'No older managed recovery files are eligible for cleanup')
            return {'CANCELLED'}
        return context.window_manager.invoke_props_dialog(self, width=480, confirm_text='Delete Older Files', cancel_default=True)

    def draw(self, context):
        self.layout.label(text=f'{self.assets} unused assets; approximately {self.reclaim_size}')
        self.layout.label(text='Active/previous slots and loaded images are protected.')
        self.layout.label(text='Older recovery data will be permanently deleted.', icon='ERROR')

    def execute(self, context):
        if _store is None or str(_store.root.resolve()) != self.library:
            self.report({'ERROR'}, 'The active library changed; preview cleanup again')
            return {'CANCELLED'}
        try:
            result = _store.cleanup_recovery(self.token, _cleanup_protected_paths())
        except (OSError, ValueError) as failure:
            self.report({'ERROR'}, str(failure))
            return {'CANCELLED'}
        self.report({'WARNING'} if result['errors'] else {'INFO'},
                    f"Cleaned {result['removed']} assets ({result['bytes'] / 1048576:.1f} MiB)" +
                    ('; some files could not be removed' if result['errors'] else ''))
        return {'FINISHED'}


def _cleanup_protected_paths():
    return [bpy.path.abspath(image.filepath, library=image.library)
            for image in bpy.data.images if image.source == 'FILE' and image.filepath]


CLASSES = (RENDERVIEWPRO_OT_keep, RENDERVIEWPRO_OT_slot_select, RENDERVIEWPRO_OT_current,
           RENDERVIEWPRO_OT_compare, RENDERVIEWPRO_OT_slots_toggle, RENDERVIEWPRO_OT_slot_action,
           RENDERVIEWPRO_OT_cleanup_recovery)


def register(in_viewer, current_source, refresh, preferences, pass_for_image=None):
    global _in_viewer, _current_source, _refresh, _preferences, _shown, drawer_width, _drawer_module
    global _pass_for_image
    _in_viewer, _current_source, _refresh, _preferences = in_viewer,current_source,refresh,preferences
    _pass_for_image = pass_for_image
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    from . import slot_drawer
    _drawer_module = slot_drawer
    slot_drawer.register(in_viewer)
    try:
        settings = json.loads(_settings_path().read_text(encoding='utf-8'))
        _shown = bool(settings.get('shown',False))
        drawer_width = max(180,min(600,float(settings.get('width',320))))
    except (OSError,ValueError,TypeError):
        _shown = False
        drawer_width = 320


def reset(flush=True):
    global _store, _project, error
    current(flush=flush)
    _store = None
    _project = None
    error = ''
    if _drawer_module is not None:
        _drawer_module.clear()


def unregister():
    global _temporary, _drawer_module, _pass_for_image
    if _drawer_module is not None:
        _drawer_module.unregister()
        _drawer_module = None
    try:
        reset()
    except (OSError,ValueError,ReferenceError) as failure:
        print(f'RenderView PRO could not persist the latest slot note: {failure}')
        reset(flush=False)
    if _temporary is not None:
        _temporary.cleanup()
        _temporary = None
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    _pass_for_image = None
