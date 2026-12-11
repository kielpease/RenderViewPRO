"""Factory-startup GUI integration: native channel inspection without pixel edits."""
import sys
import traceback
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import renderview_pro as viewer


def test():
    print('BUILD', bpy.app.version_string, bpy.app.build_hash)
    viewer.register()
    original = bpy.context.window
    bpy.ops.renderview_pro.open()
    window = next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
    area = viewer._viewer_area(window)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    fixture = bpy.data.images.new('Channel fixture', width=2, height=2, alpha=True, float_buffer=True)
    fixture.pixels[:] = [0.1, 0.4, 0.8, 0.25, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 2, 0.5]
    pixels = tuple(fixture.pixels[:])
    area.spaces.active.image = fixture
    with bpy.context.temp_override(window=window, area=area, region=region):
        for channel in ('RED', 'GREEN', 'BLUE', 'ALPHA'):
            assert bpy.ops.renderview_pro.channel(channel=channel) == {'FINISHED'}
            assert area.spaces.active.display_channels == channel
            assert tuple(fixture.pixels[:]) == pixels
            bpy.ops.renderview_pro.channel(channel=channel)
            assert area.spaces.active.display_channels == 'COLOR_ALPHA'
        bpy.ops.renderview_pro.channel(channel='RED')
        bpy.ops.renderview_pro.channel(channel='GREEN')
        assert area.spaces.active.display_channels == 'GREEN'
        bpy.ops.renderview_pro.channel(channel='COLOR_ALPHA')
        assert area.spaces.active.display_channels == 'COLOR_ALPHA'
        # The sidebar's text controls must not invoke channel shortcuts.
        sidebar = next(r for r in area.regions if r.type == 'UI')
        with bpy.context.temp_override(region=sidebar):
            assert not bpy.ops.renderview_pro.channel.poll()
    main_area = next(a for a in original.screen.areas if a.type == 'VIEW_3D')
    with bpy.context.temp_override(window=original, area=main_area):
        assert not bpy.ops.renderview_pro.channel.poll()
    scene = original.scene
    scene.render.resolution_x = 16
    scene.render.resolution_y = 16
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    for engine in ('CYCLES', 'BLENDER_EEVEE'):
        scene.render.engine = engine
        if engine == 'CYCLES':
            scene.cycles.samples = 1
        with bpy.context.temp_override(window=original):
            bpy.ops.render.render()
        with bpy.context.temp_override(window=window, area=area, region=region):
            area.spaces.active.image = bpy.data.images['Render Result']
            for channel in ('RED', 'GREEN', 'BLUE', 'ALPHA', 'COLOR_ALPHA'):
                bpy.ops.renderview_pro.channel(channel=channel)
                assert area.spaces.active.display_channels == channel
        print('PASS', engine, 'Render Result channel selection')
    keymap = bpy.context.window_manager.keyconfigs.addon.keymaps['Image']
    assert {i.type for i in keymap.keymap_items if i.idname == 'renderview_pro.channel'} == {'R', 'G', 'B', 'A', 'C'}
    viewer.unregister()
    assert not any(i.idname == 'renderview_pro.channel' for i in keymap.keymap_items)
    assert tuple(fixture.pixels[:]) == pixels


def run():
    log = ROOT / 'dist' / 'ui-channels.log'
    try:
        test()
        log.write_text(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; Cycles and EEVEE; channel toggles, RGB reset, unchanged float RGBA fixture, viewer/sidebar scope, keymap cleanup\n', encoding='utf-8')
    except Exception:
        log.write_text(traceback.format_exc(), encoding='utf-8')
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
