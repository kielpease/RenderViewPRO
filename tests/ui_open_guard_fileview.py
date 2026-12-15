"""Save & Open continuation through Blender File View, including cancellation."""
from pathlib import Path
from uuid import uuid4
import sys,traceback
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,open_guard
root=ROOT/'dist'/('guard-fileview-'+uuid4().hex[:8]);root.mkdir()
slots.root_path=lambda:root/'library'
slots._settings_path=lambda:root/'ui.json'
viewer.window_size._settings_path=lambda:root/'window.json'
viewer._use_windows_file_dialogs=lambda context:False
stage=case=0


def browser():
    return next(((w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type=='FILE_BROWSER'),None)


def step():
    global stage,case,window,area,region,source,destination
    try:
        if stage==0:
            viewer.register();viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window);region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1;return 1
        if stage==1:
            with bpy.context.temp_override(window=window,area=area,region=region):
                if case==0:
                    bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                    source=viewer._current_source()
                bpy.ops.renderview_pro.open_choice(action='SAVE',expected=open_guard.revision())
            stage=2
        elif stage==2:
            pair=browser()
            assert pair,'Save browser did not open'
            w,a=pair
            op=a.spaces.active.active_operator
            assert op.bl_rna.identifier==viewer.RENDERVIEWPRO_OT_save_image.bl_rna.identifier
            assert op.open_after and op.save_current
            destination=root/f'{case}.png'
            with bpy.context.temp_override(window=w,area=a):
                if case==0:
                    bpy.ops.file.cancel()
                    stage=3
                else:
                    op.file_format='PNG'
                    op.filepath=str(destination)
                    a.spaces.active.params.directory=str(root).encode()
                    a.spaces.active.params.filename=destination.name
                    bpy.ops.file.execute()
                    stage=4
        elif stage==3:
            assert browser() is None,'Cancelled Save continued Open'
            assert viewer._current_source()==source and not destination.exists()
            case=1;stage=1
        elif stage==4:
            pair=browser()
            assert destination.read_bytes()==Path(source.filepath).read_bytes()
            assert pair,'Successful Save did not continue to Open'
            w,a=pair
            op=a.spaces.active.active_operator
            assert op.bl_rna.identifier==viewer.RENDERVIEWPRO_OT_open_image.bl_rna.identifier
            with bpy.context.temp_override(window=w,area=a):
                bpy.ops.file.cancel()
            stage=5
        elif stage==5:
            assert viewer._current_source()==source and browser() is None
            viewer.unregister()
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG, Windows with Blender File View; actual Save cancel stops Open, successful Save opens new file picker, cancelled Open preserves A, original bytes\n')
            return None
        return .8
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-open-guard-fileview.log').write_text(message)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(step,first_interval=1)
