"""Protect A without committing a new image on cancellation or write failure."""
from pathlib import Path
from uuid import uuid4
import sys,traceback
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,open_guard,save_dialog
root=ROOT/'dist'/('guard-'+uuid4().hex[:8]);root.mkdir()
slots.root_path=lambda:root/'library'
slots._settings_path=lambda:root/'ui.json'
viewer.window_size._settings_path=lambda:root/'window.json'
open_calls=[]
save_calls=[]
selected_open=None
selected_save=None
def choose_open(**kwargs):
    open_calls.append(kwargs)
    return selected_open
def choose_save(**kwargs):
    save_calls.append(kwargs)
    return selected_save
save_dialog.choose_open=choose_open
save_dialog.choose=choose_save
stage=0


def choice(action,expected=None,clear_after=False):
    try:
        return bpy.ops.renderview_pro.open_choice(action=action,expected=expected or open_guard.revision(),
                                                  clear_after=clear_after)
    except RuntimeError:
        return {'CANCELLED'}


def step():
    global stage,window,area,region,a_source,selected_open,selected_save
    try:
        if stage==0:
            viewer.register();viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window);region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1;return 1
        with bpy.context.temp_override(window=window,area=area,region=region):
            if stage==1:
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/hdr-patches.exr'))
                bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
                reference=slots._store.data['reference']
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                a_source=viewer._current_source()
                a_source[viewer.image_info.NOTE]='A note stays safe'
                bpy.ops.renderview_pro.slot_select(identity=reference)
                assert open_guard.needed()
                window.event_simulate(type='MOUSEMOVE',value='NOTHING',x=region.x+40,y=region.y+100)
                window.event_simulate(type='O',value='PRESS',ctrl=True,x=region.x+40,y=region.y+100)
                window.event_simulate(type='O',value='RELEASE',ctrl=True,x=region.x+40,y=region.y+100)
                assert not open_calls,'Open picker bypassed protection prompt'
                stage=2
            elif stage==2:
                assert not open_calls,'Ctrl+O bypassed protection'
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/open-protection-0.0.45.png'))
                window.event_simulate(type='ESC',value='PRESS');window.event_simulate(type='ESC',value='RELEASE')
                stage=3
            elif stage==3:
                assert choice('CANCEL')=={'FINISHED'} and not open_calls
                choice('DISCARD')
                assert len(open_calls)==1 and viewer._current_source()==a_source
                selected_open=str(root/'missing.png')
                assert choice('DISCARD')=={'CANCELLED'}
                assert viewer._current_source()==a_source and a_source[viewer.image_info.NOTE]=='A note stays safe'
                selected_open=None
                count=len(open_calls)
                choice('SAVE')
                assert save_calls and len(open_calls)==count,'Cancelled Save continued Open'
                assert viewer._current_source()==a_source
                selected_save=(str(root/'absent-folder/image.png'),'PNG')
                assert choice('SAVE')=={'CANCELLED'}
                assert len(open_calls)==count and viewer._current_source()==a_source
                selected_save=(str(root/'saved-A.png'),'PNG')
                choice('SAVE')
                assert len(open_calls)==count+1
                assert (root/'saved-A.png').read_bytes()==Path(a_source.filepath).read_bytes(),'Save & Open saved selected B instead of A'
                assert viewer._current_source()==a_source and not open_guard.needed()
                a_source[viewer.image_info.NOTE]='New note needs protection'
                assert open_guard.needed()
                count=len(open_calls)
                original_keep=slots.keep
                def failed_keep(*args,**kwargs):
                    raise OSError('Simulated Keep write failure')
                slots.keep=failed_keep
                try:
                    assert choice('KEEP')=={'CANCELLED'}
                    assert len(open_calls)==count and viewer._current_source()==a_source
                finally:
                    slots.keep=original_keep
                choice('KEEP')
                assert len(slots._store.data['slots'])==2 and slots.kept()
                assert viewer._current_source()==a_source and not open_guard.needed()
                count=len(open_calls)
                assert choice('DISCARD','stale-revision')=={'CANCELLED'} and len(open_calls)==count
                selected_open=str(ROOT/'tests/images/hdr-patches.exr')
                choice('DISCARD')
                assert viewer._current_source()!=a_source and viewer._current_source().is_float
                assert any(e['note']=='New note needs protection' for e in slots._store.data['slots'])
                stage=4
            elif stage==4:
                current=viewer._current_source()
                reference=slots._store.data['reference']
                selected_save=None
                assert choice('CANCEL',clear_after=True)=={'FINISHED'}
                choice('SAVE',clear_after=True)
                assert viewer._current_source()==current
                selected_save=(str(root/'absent-folder/clear.png'),'PNG')
                assert choice('SAVE',clear_after=True)=={'CANCELLED'}
                assert viewer._current_source()==current
                assert choice('DISCARD','stale-revision',clear_after=True)=={'CANCELLED'}
                assert viewer._current_source()==current
                selected_save=(str(root/'save-before-clear.exr'),'OPEN_EXR')
                assert choice('SAVE',clear_after=True)=={'FINISHED'}
                assert (root/'save-before-clear.exr').is_file()
                assert viewer._current_source() is None and area.spaces.active.image is None
                assert slots._store.data['reference']==reference
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                count=len(slots._store.data['slots'])
                assert choice('KEEP',clear_after=True)=={'FINISHED'}
                assert len(slots._store.data['slots'])==count+1
                assert slots._store.data['reference']==reference
                assert viewer._current_source() is None and area.spaces.active.image is None
                bpy.ops.renderview_pro.slot_select(identity=reference)
                assert area.spaces.active.image is not None and viewer._current_source() is None
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                assert choice('DISCARD',clear_after=True)=={'FINISHED'}
                assert viewer._current_source() is None and area.spaces.active.image is None
                viewer.unregister()
                finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG/EXR, no render; Open protection, Clear Cancel/failed and cancelled Save/stale revision, Save/Keep/Discard & Clear, slots and B retained\n')
                return None
        return .8
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-open-guard.log').write_text(message)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(step,first_interval=1)
