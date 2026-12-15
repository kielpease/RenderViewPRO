"""Restore the prior mouse-drag width in a fresh Blender process."""
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import json
import sys
import traceback
import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,slot_drawer

settings=Path((ROOT/'dist/slot-width-test-settings.txt').read_text())
expected=json.loads(settings.read_text())['width']
slots._settings_path=lambda:settings
slots.root_path=lambda:ROOT/'dist'/('width-restore-'+uuid4().hex)
# Keep the library identity stable throughout the probe.
library=slots.root_path()
slots.root_path=lambda:library
viewer.window_size._settings_path=lambda:library.parent/(library.name+'-window.json')
stage=0


def step():
    global stage,window,area,region
    try:
        if stage==0:
            viewer.register()
            assert slots.drawer_width==expected,(slots.drawer_width,expected)
            viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window)
            region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1
            return 1
        with bpy.context.temp_override(window=window,area=area,region=region):
            def layout(r=region):
                return slot_drawer.layout(bpy.context,area,r)
            data=layout()
            low,high=data['width_limits']
            assert abs((data['bounds'][2]-data['bounds'][0])/data['scale']-max(low,min(expected,high)))<.01,(data,slots.drawer_width,expected)
            slots.drawer_width=10000
            data=layout()
            assert abs((data['bounds'][2]-data['bounds'][0])/data['scale']-data['width_limits'][1])<.01
            huge=layout(SimpleNamespace(x=region.x,y=region.y,width=5000,height=region.height))
            assert huge['width_limits'][1]==600
            slots.drawer_width=1
            data=layout()
            assert abs((data['bounds'][2]-data['bounds'][0])/data['scale']-180)<.01
            slots.drawer_width=expected
            narrow=layout(SimpleNamespace(x=region.x,y=region.y,width=320,height=region.height))
            assert 0<narrow['bounds'][2]-narrow['bounds'][0]<=320*.45
            assert slots.drawer_width==expected,'Window constraints overwrote saved preference'
            assert json.loads(settings.read_text())['width']==expected
        viewer.unregister()
        finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup, no render; fresh-process width {expected}, minimum 180, maximum 600/45% canvas, narrow-window clamp retains preference\n')
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-slot-width-restore.log').write_text(message)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(step,first_interval=1)
