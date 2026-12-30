"""Measure actual HD EEVEE pass bundles, not a production-scene size estimate."""
from pathlib import Path
from time import monotonic
from uuid import uuid4
import json
import sys
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer
from renderview_pro import levels, slots, window_size
root = ROOT / 'dist' / ('pass-size-' + uuid4().hex[:8])
root.mkdir()
slots.root_path = lambda: root / 'slots'
slots._settings_path = lambda: root / 'slots-ui.json'
levels._settings_path = lambda: root / 'levels-ui.json'
deadline = monotonic() + 120
stage = 0


def finish(error=None):
    report = {'result': 'FAIL' if error else 'PASS', 'error': error,
              'build': bpy.app.version_string, 'hash': bpy.app.build_hash.decode(),
              'engine': 'BLENDER_EEVEE', 'resolution': [1920, 1080],
              'scene': 'factory Cube; measured compressed sizes are not production-scene estimates',
              'fixtures': str(root)}
    if error is None:
        report['files'] = {p.relative_to(slots._store.root).as_posix(): p.stat().st_size
                           for p in slots._store.root.rglob('*') if p.is_file()}
        report['total_bytes'] = sum(report['files'].values())
        report['pass_exr_bytes'] = sum(n for p,n in report['files'].items() if '.passes/pass-' in p)
    (ROOT / 'dist/pass-size-validation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)
    viewer.unregister()
    bpy.ops.wm.quit_blender()


def step():
    global stage, window, area, region
    try:
        assert monotonic() < deadline
        if stage == 0:
            bpy.context.preferences.use_preferences_save = False
            bpy.context.preferences.view.use_save_prompt = False
            viewer.register()
            scene = bpy.context.scene
            scene.render.engine = 'BLENDER_EEVEE'
            scene.eevee.taa_render_samples = 4
            scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1920, 1080, 100
            scene.view_layers[0].use_pass_z = True
            scene.view_layers[0].use_pass_normal = True
            scene.view_layers[0].use_pass_diffuse_color = True
            scene[window_size._SCENE_LAYOUT_KEY] = {'size':[1200,900], 'zoom':50, 'zoom_unit':'PERCENT','position':[30,50]}
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.renderview_pro.render()
        else:
            if viewer._session.scene is not None:
                return .2
            assert viewer._session.status == 'Complete'
            assert len(viewer._session.passes.outputs) >= 3
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.renderview_pro.keep()
            assert slots._store.data['slots'][0]['pass_storage'] == 1
            finish()
            return None
        stage += 1
        return .25
    except Exception:
        finish(traceback.format_exc())
        return None


bpy.app.timers.register(step, first_interval=.5)
