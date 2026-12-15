"""Known emission colors -> captured raw -> actual displayed pixel, plus cursor lifecycle."""
from pathlib import Path
from types import SimpleNamespace
import sys
import time
import traceback
import warnings

import bpy

warnings.filterwarnings('ignore', category=DeprecationWarning)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import pixel_inspector as inspector

engine = sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'CYCLES'
stage = 0
deadline = time.monotonic()+60
colors = ((0.006,0.0002,0.0001,1), (0.25,0.001,0.001,1), (0.001,0.4,0.001,1), (0.001,0.001,0.7,1))
points = ((16,16),(48,16),(16,48),(48,48))


def step():
    global stage, window, area, source_before
    try:
        assert time.monotonic() < deadline, (stage,viewer._session.status)
        if stage == 0:
            scene = bpy.context.scene
            for obj in tuple(scene.objects):
                bpy.data.objects.remove(obj,do_unlink=True)
            scene.render.engine = engine
            scene.render.resolution_x = 64
            scene.render.resolution_y = 64
            scene.render.resolution_percentage = 100
            scene.view_settings.view_transform = 'Standard'
            scene.view_settings.look = 'None'
            scene.view_settings.exposure = 2
            scene.view_settings.gamma = 1
            if engine == 'CYCLES':
                scene.cycles.samples = 1
            for index, color in enumerate(colors):
                bpy.ops.mesh.primitive_plane_add(size=1, location=(-0.5+(index%2), -0.5+(index//2), 0))
                mat = bpy.data.materials.new(f'Known color {index}')
                mat.use_nodes = True
                mat.node_tree.nodes.clear()
                emission = mat.node_tree.nodes.new('ShaderNodeEmission')
                emission.inputs['Color'].default_value = color
                output = mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
                mat.node_tree.links.new(emission.outputs[0],output.inputs['Surface'])
                bpy.context.object.data.materials.append(mat)
            camera = bpy.data.cameras.new('Reference camera')
            camera.type = 'ORTHO'
            camera.ortho_scale = 2
            obj = bpy.data.objects.new('Reference camera',camera)
            scene.collection.objects.link(obj)
            obj.location = (0,0,5)
            scene.camera = obj
            viewer.register()
            bpy.context.window_manager.renderview_pro_inspector.show_readout = True
            viewer._viewer_size.remember = lambda zoom=None: None
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            area.spaces.active.show_region_ui = False
            bpy.ops.renderview_pro.render()
            stage = 1
        elif stage == 1:
            if viewer._session.status != 'Complete':
                return 0.1
            assert tuple(viewer._session.image.size) == (64,64)
            source_before = tuple(viewer._session.image.pixels[:])
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.image.view_all(fit_view=True)
                bpy.ops.image.view_zoom_ratio(ratio=8)
            viewer._viewer_size.pending_zoom = None
            stage = 2
        elif stage in (2,3):
            path = ROOT / 'dist' / f'pixel-accuracy-{engine}-{stage}.png'
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(path))
            screenshot = bpy.data.images.load(str(path),check_existing=False)
            screenshot_pixels = screenshot.pixels[:]
            width = screenshot.size[0]
            region = next(r for r in area.regions if r.type == 'WINDOW')
            key = window.as_pointer()
            tracker = inspector._instances[key]
            for (x,y), expected in zip(points,colors):
                rx,ry = region.view2d.view_to_region((x+0.5)/64,(y+0.5)/64,clip=False)
                assert 0 <= rx < region.width and inspector.footer_height(bpy.context) <= ry < region.height
                inspector.update_sample(window,area,rx,ry)
                state = inspector._states[key]
                assert state['position'] == (x,y), state
                # Allow the renderer's numerical variation in emission output;
                # the independent screen comparison below checks the exact capture.
                assert all(abs(a-b) < abs(b)*0.02+0.00002 for a,b in zip(state['raw'],expected)), (state['raw'],expected)
                if expected[0] == 0.006:
                    assert abs(state['raw'][0]-0.006) < 0.0001
                offset = ((region.y+ry)*width+region.x+rx)*4
                actual_screen = screenshot_pixels[offset:offset+3]
                clipped = tuple(max(0,min(1,v)) for v in state['display'][:3])
                assert max(abs(a-b) for a,b in zip(clipped,actual_screen)) < 2.5/255, (state,actual_screen)
                print('PIXEL',engine,stage,(x,y),'raw',state['raw'],'display',state['display'],'screen',actual_screen,flush=True)
            bpy.data.images.remove(screenshot)
            # The cursor follows only valid, active image inspection.
            tracker['pointer'] = (region.x+rx,region.y+ry)
            tracker['cursor_suspended'] = False
            inspector._sync_cursor(key)
            assert tracker['cursor_active']
            settings = bpy.context.window_manager.renderview_pro_inspector
            settings.show_readout = False
            assert not tracker['cursor_active']
            settings.show_readout = True
            inspector._sync_cursor(key)
            assert tracker['cursor_active']
            fake = SimpleNamespace(key=key,window=window)
            assert inspector.RENDERVIEWPRO_OT_inspect.modal(fake,bpy.context,SimpleNamespace(type='MIDDLEMOUSE',value='PRESS')) == {'PASS_THROUGH'}
            assert not tracker['cursor_active']
            inspector.RENDERVIEWPRO_OT_inspect.modal(fake,bpy.context,SimpleNamespace(type='MOUSEMOVE',mouse_x=region.x+rx,mouse_y=region.y+ry))
            assert tracker['cursor_active']
            inspector.update_sample(window,area,-100,-100)
            inspector._sync_cursor(key)
            assert not tracker['cursor_active']
            if stage == 2:
                with bpy.context.temp_override(window=window,area=area,region=region):
                    bpy.ops.image.view_pan(offset=(83,-47))
                    bpy.ops.image.view_zoom_ratio(ratio=4)
                stage = 3
            else:
                assert tuple(viewer._session.image.pixels[:]) == source_before
                viewer.unregister()
                assert not tracker['cursor_active']
                finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; {engine}; known emission raw RGB including R=0.006; displayed screenshot parity before/after zoom and pan; crosshair API activate, toggle, pan yield, leave-image and disable restore; source unchanged\n')
                return None
        area.tag_redraw()
        return 0.5
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT / 'dist' / f'ui-pixel-accuracy-{engine}.log').write_text(message,encoding='utf-8')
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(step,first_interval=1)
