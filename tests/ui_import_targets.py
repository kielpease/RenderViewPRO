"""Targeted imports preserve current A and assign B only when requested."""
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import sys,traceback
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,save_dialog
from renderview_pro.slot_store import FullError
root=ROOT/'dist'/('import-targets-'+uuid4().hex[:8]);root.mkdir()
slots.root_path=lambda:root/'library'
slots._settings_path=lambda:root/'ui.json'
viewer.window_size._settings_path=lambda:root/'window.json'
stage=0


def step():
    global stage,window,area,region,current,reference
    try:
        if stage==0:
            viewer.register();viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window);region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1;return 1
        if stage==1:
            with bpy.context.temp_override(window=window,area=area,region=region):
                png=str(ROOT/'tests/images/transparent-patches.png')
                exr=str(ROOT/'tests/images/hdr-patches.exr')
                bpy.ops.renderview_pro.open_image(filepath=png)
                current=viewer._current_source()
                current[viewer.image_info.NOTE]='A retained'
                with patch.object(save_dialog,'choose_open',return_value=None) as choose:
                    assert bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT',target='SLOT')=={'CANCELLED'}
                    assert choose.call_count==1,'Import unexpectedly prompted to replace A'
                assert bpy.ops.renderview_pro.open_image(filepath=exr,target='SLOT')=={'FINISHED'}
                assert viewer._current_source()==current and slots._store.data['reference'] is None
                assert Path(slots.selected_image().filepath).read_bytes()==Path(exr).read_bytes()
                assert bpy.ops.renderview_pro.open_image(filepath=exr,target='B')=={'FINISHED'}
                reference=slots._store.data['reference']
                assert slots._selected==reference and viewer._current_source()==current
                assert bpy.ops.renderview_pro.open_image(filepath=png,target='SLOT')=={'FINISHED'}
                assert slots._store.data['reference']==reference and slots._selected!=reference
                index=(slots._store.root/'index.json').read_bytes()
                selected=slots._selected
                with patch.object(slots,'keep',side_effect=FullError('All eight slots are occupied')):
                    try:
                        result=bpy.ops.renderview_pro.open_image(filepath=png,target='B')
                    except RuntimeError:
                        result={'CANCELLED'}
                    assert result=={'CANCELLED'}
                assert (slots._store.root/'index.json').read_bytes()==index
                assert slots._selected==selected and viewer._current_source()==current
                assert current[viewer.image_info.NOTE]=='A retained'
                viewer._use_windows_file_dialogs=lambda context:False
                bpy.ops.renderview_pro.open_image('INVOKE_DEFAULT',target='SLOT')
            stage=2
        elif stage==2:
            w,a=next((w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type=='FILE_BROWSER')
            assert a.spaces.active.active_operator.target=='SLOT'
            a.spaces.active.params.directory=str(ROOT/'tests/images').encode()
            a.spaces.active.params.filename='transparent-patches.png'
            stage=3
        elif stage==3:
            w,a=next((w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type=='FILE_BROWSER')
            with bpy.context.temp_override(window=w,area=a):
                bpy.ops.file.execute()
            stage=4
        elif stage==4:
            assert len(slots._store.data['slots'])==4
            assert slots._store.data['reference']==reference and viewer._current_source()==current
            viewer.unregister()
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG/EXR, no render; Slot preserves A/B, B import preserves A, original bytes/notes, cancelled/full import preserves state, actual Blender File View target routing and cleanup\n')
            return None
        return .7
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-import-targets.log').write_text(message)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(step,first_interval=1)
