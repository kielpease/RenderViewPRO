"""Three real renders, Keep, independent browsing and a second-process restore."""
from pathlib import Path
from uuid import uuid4
from hashlib import sha256
import json
import sys
import time
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots, image_info, pixel_inspector

restore = '--restore' in sys.argv
engine = sys.argv[sys.argv.index('--engine')+1] if '--engine' in sys.argv else 'CYCLES'
root = Path(sys.argv[sys.argv.index('--restore')+1]) if restore else ROOT / 'dist' / ('slots-ui-' + uuid4().hex[:8])
slots.root_path = lambda: root
slots._settings_path = lambda: root.parent / ('slots-ui-settings-' + root.name + '.json')
viewer.window_size._settings_path = lambda: root.parent / (root.name+'-window.json')
stage = count = 0
deadline = time.monotonic()+100
colors = ((1,.03,.03,1),(.03,1,.03,1),(.03,.03,1,1))


def render():
    scene = bpy.context.scene
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = colors[count]
    scene.frame_set(count+1)
    with bpy.context.temp_override(window=window,area=area,region=region):
        assert bpy.ops.renderview_pro.render() == {'FINISHED'}


def step():
    global stage,count,window,area,region,current_image,original,expected
    try:
        assert time.monotonic() < deadline, (stage,count)
        if stage == 0:
            viewer.register()
            viewer._viewer_size.remember = lambda zoom=None: None
            scene = bpy.context.scene
            scene.render.engine = engine
            scene.cycles.samples = 1
            scene.render.resolution_x = 96
            scene.render.resolution_y = 54
            scene.render.resolution_percentage = 100
            bpy.ops.renderview_pro.open()
            window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area = viewer._viewer_area(window)
            region = next(r for r in area.regions if r.type == 'WINDOW')
            if restore:
                expected = json.loads((root / 'expected.json').read_text())
                assert [e['id'] for e in slots._store.data['slots']] == expected['order']
                assert slots._store.data['reference'] == expected['reference']
                assert slots._image is None, 'Eagerly loaded full slot image'
                for entry in slots._store.data['slots']:
                    assert sha256(slots._store.path(entry).read_bytes()).hexdigest() == expected['hashes'][entry['id']]
                    with bpy.context.temp_override(window=window,area=area,region=region):
                        assert bpy.ops.renderview_pro.slot_select(identity=entry['id']) == {'FINISHED'}
                    assert tuple(slots._image.size) == (96,54)
                    assert slots._image.get(image_info.NOTE) == entry['note']
                    assert dict(slots._image[image_info.INFO]) == expected['metadata'][entry['id']]
                    assert entry['name'] == expected['names'][entry['id']]
                    assert entry['locked'] == expected['locks'][entry['id']]
                    assert pixel_inspector.source_image(area.spaces.active)[0] == slots._image
                entry = slots._store.data['slots'][0]
                path = slots._store.path(entry)
                missing = path.with_suffix('.missing')
                before = slots._image
                path.rename(missing)
                try:
                    with bpy.context.temp_override(window=window,area=area,region=region):
                        try:
                            result = bpy.ops.renderview_pro.slot_select(identity=entry['id'])
                        except RuntimeError:
                            pass
                        else:
                            assert result == {'CANCELLED'}
                    assert slots._image == before and area.spaces.active.image == before
                finally:
                    missing.rename(path)
                stage = 3
            else:
                render()
                stage = 1
        elif stage == 1:
            if viewer._session.status != 'Complete':
                return .1
            assert not area.spaces.active.show_region_ui
            image = viewer._session.image
            image[image_info.NOTE] = 'Render note '+str(count+1)
            original = Path(image.filepath).read_bytes()
            with bpy.context.temp_override(window=window,area=area,region=region):
                assert bpy.ops.renderview_pro.keep('EXEC_DEFAULT') == {'FINISHED'}
                entries = slots._store.data['slots']
                assert len(entries) == count+1
                assert slots._store.path(entries[0]).read_bytes() == original
                assert entries[0]['metadata']['Frame'] == str(count+1)
                assert entries[0]['metadata']['Engine'] == engine
                files = sorted(p.name for p in root.iterdir())
                assert bpy.ops.renderview_pro.keep('EXEC_DEFAULT') == {'FINISHED'}
                assert len(slots._store.data['slots']) == count+1
                assert files == sorted(p.name for p in root.iterdir())
            assert Path(image.filepath).read_bytes() == original
            count += 1
            if count < 3:
                render()
            else:
                entries = slots._store.data['slots']
                assert len({sha256(slots._store.path(e).read_bytes()).hexdigest() for e in entries}) == 3
                current_image = viewer._session.image
                with bpy.context.temp_override(window=window,area=area,region=region):
                    assert bpy.ops.renderview_pro.slot_select(identity=entries[1]['id']) == {'FINISHED'}
                    assert viewer._session.image == current_image
                    assert slots._image != current_image
                    assert slots._store.data['reference'] == entries[0]['id']
                    slots._image[image_info.NOTE] = 'Edited kept note'
                    assert bpy.ops.renderview_pro.slot_select(identity=entries[1]['id']) == {'FINISHED'}
                    assert slots._image[image_info.NOTE] == 'Edited kept note', 'Reselect lost an unflushed note'
                    assert bpy.ops.renderview_pro.current() == {'FINISHED'}
                    assert slots._image is None and area.spaces.active.image.type == 'RENDER_RESULT'
                    assert bpy.ops.renderview_pro.slot_select(identity=entries[1]['id']) == {'FINISHED'}
                    assert slots._image[image_info.NOTE] == 'Edited kept note'
                    assert bpy.ops.renderview_pro.slot_action(identity=entries[0]['id'],action='LOCK') == {'FINISHED'}
                    assert bpy.ops.renderview_pro.slot_action(identity=entries[1]['id'],action='RENAME',name='Second lighting') == {'FINISHED'}
                    assert bpy.ops.renderview_pro.slots_toggle() == {'FINISHED'}
                entries = slots._store.data['slots']
                expected = {'order':[e['id'] for e in entries], 'reference':slots._store.data['reference'],
                            'hashes':{e['id']:sha256(slots._store.path(e).read_bytes()).hexdigest() for e in entries},
                            'metadata':{e['id']:e['metadata'] for e in entries},
                            'names':{e['id']:e['name'] for e in entries},'locks':{e['id']:e['locked'] for e in entries}}
                (root / 'expected.json').write_text(json.dumps(expected))
                (ROOT / 'dist/slots-test-library-path.txt').write_text(str(root))
                stage = 2
                return 1
        elif stage == 2:
            assert slots.visible(area)
            assert not area.spaces.active.show_region_ui
            assert all(e['id'] in slots._drawer_module._images for e in slots._store.data['slots'])
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.screen.screenshot(filepath=str(ROOT / 'dist/slots-0.0.41.png'))
            stage = 3
        elif stage == 3:
            viewer.unregister()
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup {engine}; restore={restore}; original bytes/metadata/notes, independent current, lazy full-image loading, thumbnails, deduplicated Keep, sidebar visibility, lock/name, missing-file protection and cleanup; library={root}\n')
            return None
        return .3
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT / 'dist' / ('ui-slots-restore.log' if restore else 'ui-slots-eevee.log' if engine == 'BLENDER_EEVEE' else 'ui-slots.log')).write_text(message,encoding='utf-8')
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(step,first_interval=1)
