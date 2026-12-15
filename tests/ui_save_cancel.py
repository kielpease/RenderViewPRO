"""Exercise native popup Cancel and direct first/subsequent save dialogs."""
from pathlib import Path
from uuid import uuid4
import sys,traceback
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,open_guard,save_dialog
root=ROOT/'dist'/('save-cancel-'+uuid4().hex[:8]);root.mkdir()
slots.root_path=lambda:root/'library'
slots._settings_path=lambda:root/'ui.json'
viewer.window_size._settings_path=lambda:root/'window.json'
save_calls=[]
open_calls=[]
selection=None
def choose(**kwargs):
    save_calls.append(kwargs)
    return selection
def choose_open(**kwargs):
    open_calls.append(kwargs)
    return None
save_dialog.choose=choose
save_dialog.choose_open=choose_open
stage=0
click_log=[]
old_choice=open_guard.RENDERVIEWPRO_OT_open_choice.execute
def choice_probe(self,context):
    r=getattr(context,'region_popup',None)
    click_log.append(('CHOICE',self.action,(r.x,r.y,r.width,r.height) if r else None,
                      (context.window.width,context.window.height)))
    return old_choice(self,context)
open_guard.RENDERVIEWPRO_OT_open_choice.execute=choice_probe


def event(kind,value,x,y,ctrl=False):
    window.event_simulate(type=kind,value=value,x=round(x),y=round(y),ctrl=ctrl)


def save():
    return bpy.ops.renderview_pro.toolbar(action='SAVE')


def step():
    global stage,window,area,region,current,selection,cancel_point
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
                current=viewer._current_source()
                x,y=region.x+120,region.y+region.height-120
                event('MOUSEMOVE','NOTHING',x,y)
                event('O','PRESS',x,y,True);event('O','RELEASE',x,y,True)
                stage=2
            elif stage==2:
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/open-cancel-0.0.46.png'))
                # Popup regions are temporary and not exposed in screen.areas.
                # Locate this factory-theme menu in the actual screenshot.
                import numpy as np
                shot=bpy.data.images.load(str(ROOT/'dist/open-cancel-0.0.46.png'),check_existing=False)
                width,height=shot.size
                values=np.empty(width*height*4,dtype=np.float32)
                shot.pixels.foreach_get(values)
                colors=values.reshape((height,width,4))[:,:,:3]
                dark=(colors.max(axis=2)<.16)&(colors.min(axis=2)>.025)
                dark[:,int(width*.6):]=False
                dark[:30,:]=False
                dark[height-70:,:]=False
                rows=np.flatnonzero(dark.sum(axis=1)>width*.25)
                assert len(rows)>60,'Native protection menu was not visible'
                bottom=int(rows.min())
                scale=max(1,bpy.context.preferences.system.ui_scale)
                y=round(bottom+12*scale)
                xs=np.flatnonzero(dark[y])
                cancel_point=((int(xs.min())+int(xs.max()))/2,y)
                (ROOT/'dist/cancel-popup-bounds.txt').write_text(str((bottom,cancel_point,(width,height),(window.width,window.height),(region.x,region.y,region.width,region.height))))
                bpy.data.images.remove(shot)
                event('MOUSEMOVE','NOTHING',*cancel_point)
                stage=2.5
            elif stage==2.5:
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/open-cancel-hover-0.0.46.png'))
                event('LEFTMOUSE','PRESS',*cancel_point);event('LEFTMOUSE','RELEASE',*cancel_point)
                stage=3
            elif stage==3:
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/open-cancel-after-0.0.46.png'))
                assert not open_calls and not save_calls and viewer._current_source()==current
                assert click_log and click_log[-1][1]=='CANCEL'
                event('S','PRESS',*cancel_point);event('S','RELEASE',*cancel_point)
                stage=4
            elif stage==4:
                assert slots.visible(area),'Cancel left the menu open: viewer S shortcut did not run'
                assert not open_calls
                assert save()=={'CANCELLED'}
                assert save_calls[-1]['title'].startswith('Save Original')
                assert save_calls[-1]['file_format']=='OPEN_EXR'
                assert not open_guard.saved_once(current),'Cancelled save changed save history'
                selection=(str(root/'first.exr'),'OPEN_EXR')
                assert save()=={'FINISHED'}
                assert (root/'first.exr').read_bytes()==Path(current.filepath).read_bytes()
                assert open_guard.saved_once(current)
                selection=None
                assert save()=={'CANCELLED'}
                assert save_calls[-1]['title'].startswith('Save As')
                x,y=region.x+40,region.y+100
                event('MOUSEMOVE','NOTHING',x,y)
                event('S','PRESS',x,y,True);event('S','RELEASE',x,y,True)
                stage=5
            elif stage==5:
                assert save_calls[-1]['title'].startswith('Save As')
                assert viewer._current_source()==current
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                assert save()=={'CANCELLED'}
                assert save_calls[-1]['title'].startswith('Save Original'),'New revision inherited saved mode'
                viewer.unregister()
                finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG/EXR, no render; native mouse Cancel closes menu and stops Open, viewer hotkey works immediately, direct Save Original EXR byte copy, cancelled save/history, subsequent Save As and Ctrl+S, new image resets mode\n')
                return None
        return .8
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/cancel-click-probe.txt').write_text(str(click_log))
    (ROOT/'dist/ui-save-cancel.log').write_text(message)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(step,first_interval=1)
