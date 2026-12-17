"""Real toolbar popups, slot info edit and resolved storage on installed Blender."""
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import sys
import traceback
import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots
root=ROOT/'dist'/('presentation-'+uuid4().hex[:8])
root.mkdir()
slots._settings_path=lambda:root/'slots-ui.json'
viewer.window_size._settings_path=lambda:root/'window.json'
stage=0
save_calls=[]


def esc():
    window.event_simulate(type='ESC',value='PRESS')
    window.event_simulate(type='ESC',value='RELEASE')


def run(action):
    with bpy.context.temp_override(window=window,area=area,region=region):
        assert bpy.ops.renderview_pro.toolbar(action=action)=={'FINISHED'}


def step():
    global stage,window,area,region,identity,save_choose,sidebar_before
    try:
        if stage==0:
            bpy.context.preferences.view.use_save_prompt=False
            viewer.register()
            print('NATIVE_IMAGE_SHORTCUTS',[(i.idname,i.type,i.ctrl,i.shift,i.properties.ratio if i.idname=='image.view_zoom_ratio' else '')
                  for i in bpy.context.window_manager.keyconfigs.user.keymaps['Image'].keymap_items
                  if i.idname in {'image.view_all','image.view_zoom_ratio','image.save'}])
            assert slots.storage_details()[0].startswith('Temporary')
            bpy.ops.wm.save_as_mainfile(filepath=str(root/'project.blend'))
            assert slots.storage_details()[1]==root/'RenderViewPRO/project.blend'
            viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window)
            region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1
            return 1
        if stage==1:
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
                identity=slots._store.data['slots'][0]['id']
                bpy.ops.renderview_pro.slot_select(identity=identity)
                bpy.ops.renderview_pro.slot_action(identity=identity,action='INFO',name='Info edit',note='Saved in info dialog')
                assert slots._store.data['slots'][0]['name']=='Info edit'
                assert slots.selected_image()[viewer.image_info.NOTE]=='Saved in info dialog'
                assert viewer._current_source()[viewer.image_info.NOTE]=='Saved in info dialog'
            for channel in ('COLOR_ALPHA','RED','GREEN','BLUE','ALPHA'):
                description=viewer.RENDERVIEWPRO_OT_channel.description(bpy.context,SimpleNamespace(channel=channel))
                assert 'grayscale' not in description if channel=='COLOR_ALPHA' else 'intensity' in description
                assert '(' in description
            sidebar_before = area.spaces.active.show_region_ui
            run('SETTINGS')
            stage=2
        elif stage==2:
            assert area.spaces.active.show_region_ui and viewer._tool_panel == 'SETTINGS'
            sidebar = next(r for r in area.regions if r.type == 'UI')
            assert sidebar.active_panel_category == 'RenderView PRO'
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/toolbar-settings-0.0.44.png'))
            with bpy.context.temp_override(window=window,area=area,region=sidebar):
                assert bpy.ops.renderview_pro.close_panel() == {'FINISHED'}
            assert viewer._tool_panel is None
            stage=3
        elif stage==3:
            assert area.spaces.active.show_region_ui == sidebar_before
            run('INFO')
            stage=4
        elif stage==4:
            assert area.spaces.active.show_region_ui and viewer._tool_panel == 'INFO'
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/render-info-storage-0.0.44.png'))
            run('INFO')
            assert viewer._tool_panel is None
            stage=5
        elif stage==5:
            assert area.spaces.active.show_region_ui == sidebar_before
            from renderview_pro import save_dialog
            original_choose=save_dialog.choose
            direct_calls=[]
            def cancel_direct(**kwargs):
                direct_calls.append(kwargs)
                return None
            save_dialog.choose=cancel_direct
            try:
                with bpy.context.temp_override(window=window,area=area,region=region):
                    assert bpy.ops.renderview_pro.toolbar(action='SAVE')=={'CANCELLED'}
                assert direct_calls and direct_calls[0]['title'].startswith('Save Original')
            finally:
                save_dialog.choose=original_choose
            stage=6
        elif stage==6:
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/toolbar-save-0.0.44.png'))
            stage=7
        elif stage==7:
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.slot_action('INVOKE_DEFAULT',identity=identity,action='INFO')
            stage=8
        elif stage==8:
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/slot-info-0.0.44.png'))
            esc()
            stage=9
        elif stage==9:
            assert slots.storage_details()[1]==slots._store.root
            saved_preferences=slots._preferences
            slots._preferences=lambda context:SimpleNamespace(slot_storage_directory=str(root/'custom'))
            mode,actual,desired=slots.storage_details()
            assert 'Custom' in mode and actual==slots._store.root and desired.parent==root/'custom'
            slots._preferences=saved_preferences
            from renderview_pro import save_dialog
            save_choose=save_dialog.choose
            def cancel_save(**kwargs):
                save_calls.append(kwargs)
                return None
            save_dialog.choose=cancel_save
            window.event_simulate(type='MOUSEMOVE',value='NOTHING',x=region.x+50,y=region.y+100)
            window.event_simulate(type='S',value='PRESS',ctrl=True,x=region.x+50,y=region.y+100)
            window.event_simulate(type='S',value='RELEASE',ctrl=True,x=region.x+50,y=region.y+100)
            stage=10
        elif stage==10:
            from renderview_pro import save_dialog
            save_dialog.choose=save_choose
            assert save_calls and save_calls[0]['title'].startswith('Save Original'),'Ctrl+S did not use viewer Save Original'
            assert slots._selected==identity
            viewer.unregister()
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG, no render; Settings and Info sidebar controls and close, Ctrl+S dispatch/cancel, slot info edit/cancel, note synchronization, channel descriptions, automatic/custom/temporary resolved storage\n')
            return None
        return .7
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-presentation.log').write_text(message)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(step,first_interval=1)
