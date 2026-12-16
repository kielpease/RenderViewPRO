"""Native events: image selection, translucent controls, scrolling and width drag."""
from pathlib import Path
from uuid import uuid4
import json
import sys
import time
import traceback
import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,slot_drawer,pixel_inspector

root=ROOT/'dist'/('drawer-events-'+uuid4().hex[:8])
slots.root_path=lambda:root
slots._settings_path=lambda:root.parent/(root.name+'-ui.json')
viewer.window_size._settings_path=lambda:root.parent/(root.name+'-window.json')
stage=0
opened_menus=[]
deadline=time.monotonic()+75


def geometry():
    header=next(r for r in area.regions if r.type=='HEADER')
    return (region.x,region.y,region.width,region.height,header.x,header.y,header.width,header.height,
            tuple(region.view2d.region_to_view(0,0)),tuple(header.view2d.region_to_view(0,0)),
            pixel_inspector.footer_height(bpy.context,area))


def layout():
    with bpy.context.temp_override(window=window,area=area,region=region):
        return slot_drawer.layout(bpy.context,area,region)


def event(kind,value,x,y):
    window.event_simulate(type=kind,value=value,x=round(region.x+x),y=round(region.y+y))


def click(rect):
    x,y=(rect[0]+rect[2])/2,(rect[1]+rect[3])/2
    event('MOUSEMOVE','NOTHING',x,y)
    event('LEFTMOUSE','PRESS',x,y)
    event('LEFTMOUSE','RELEASE',x,y)


def step():
    global stage,window,area,region,current,before,entries,selected,width,point,zoom,old_height,previous_reference
    try:
        assert time.monotonic()<deadline,stage
        if stage==0:
            viewer.register()
            viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window)
            region=next(r for r in area.regions if r.type=='WINDOW')
            stage=.5
            return 1
        if stage==.5:
            with bpy.context.temp_override(window=window,area=area,region=region):
                for name in ('transparent-patches.png','hdr-patches.exr','transparent-patches.png'):
                    bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images'/name))
                    bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
                current=viewer._opened_image
                bpy.context.window_manager.renderview_pro_inspector.show_readout=True
            entries=list(slots._store.data['slots'])
            stage=1
            return 1
        if stage==1:
            before=geometry()
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.renderview_pro.slots_toggle()
            stage=2
            return 1
        if stage==2:
            assert geometry()==before,(before,geometry())
            data=layout()
            x,y=(data['bounds'][0]+data['bounds'][2])/2,(data['content'][1]+data['content'][3])/2
            for _ in range(5):
                event('WHEELDOWNMOUSE','PRESS',x,y)
            stage=2.5
            return .6
        if stage==2.5:
            data=layout()
            card=next(c for c in data['cards'] if c['entry'] and c['index']==1)
            assert card['rect'][2]-card['rect'][0]>=300,card
            click(card['rect'])
            selected=card['entry']['id']
            stage=3
        elif stage==3:
            assert slots._selected==selected,('Clicking the image did not select its slot',layout(),slot_drawer._pointer,slots._selected)
            assert viewer._opened_image==current,'Slot click replaced current image'
            tracker=pixel_inspector._instances[window.as_pointer()]
            assert tracker['pointer'] is None and not tracker['cursor_active'],'Drawer leaked into pixel sampling'
            card=next(c for c in layout()['cards'] if c['entry'] and c['entry']['id']==selected)
            button=next(b for b in card['buttons'] if b['action']=='REFERENCE')
            assert button['rect'][0]>card['rect'][2]-30*layout()['scale']
            assert button['rect'][1]>card['rect'][3]-26*layout()['scale'],'B is not top right'
            assert {b['action'] for b in card['buttons']}=={'REFERENCE','INFO','LOCK','REMOVE'}
            click(button['rect'])
            stage=4
        elif stage==4:
            assert slots._store.data['reference']==selected,'Overlay B control did not respond'
            assert geometry()==before,'Overlay interaction moved canvas/header/footer'
            card=next(c for c in layout()['cards'] if c['entry'] and c['entry']['id']==selected)
            click(next(b['rect'] for b in card['buttons'] if b['action']=='LOCK'))
            stage=4.1
        elif stage==4.1:
            assert next(e for e in slots._store.data['slots'] if e['id']==selected)['locked']
            card=next(c for c in layout()['cards'] if c['entry'] and c['entry']['id']==selected)
            click(next(b['rect'] for b in card['buttons'] if b['action']=='LOCK'))
            stage=4.2
        elif stage==4.2:
            assert not next(e for e in slots._store.data['slots'] if e['id']==selected)['locked']
            previous_reference = slots._store.data['reference']
            data = layout()
            card = next(c for c in reversed(data['cards']) if c['entry'] and c['entry']['id'] != previous_reference)
            x = (card['rect'][0]+card['rect'][2])/2
            y = (max(card['rect'][1], data['content'][1])+min(card['rect'][3], data['content'][3]))/2
            event('MOUSEMOVE', 'NOTHING', x, y)
            for _ in range(2):
                event('LEFTMOUSE', 'PRESS', x, y)
                event('LEFTMOUSE', 'RELEASE', x, y)
            stage=4.3
        elif stage==4.3:
            assert slots._store.data['reference'] != previous_reference, 'Double-click did not assign B'
            assert viewer._opened_image == current
            original_menu = slot_drawer._show_slot_menu
            def record_menu(context, entry):
                opened_menus.append(entry['id'])
                original_menu(context, entry)
            slot_drawer._show_slot_menu = record_menu
            card = next(c for c in layout()['cards'] if c['entry'] and c['entry']['id'] == previous_reference)
            x, y = (card['rect'][0]+card['rect'][2])/2, (card['rect'][1]+card['rect'][3])/2
            event('MOUSEMOVE', 'NOTHING', x, y)
            event('RIGHTMOUSE', 'PRESS', x, y)
            event('RIGHTMOUSE', 'RELEASE', x, y)
            stage=4.4
        elif stage==4.4:
            assert opened_menus == [previous_reference], opened_menus
            assert slots._store.data['reference'] != previous_reference, 'Opening the menu changed B'
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/slot-context-menu.png'))
            window.event_simulate(type='ESC',value='PRESS')
            window.event_simulate(type='ESC',value='RELEASE')
            stage=4.5
        elif stage==4.5:
            data=layout()
            width=slots.drawer_width
            old_height=next(c['height'] for c in data['cards'] if c['entry'] and c['entry']['id']==selected)
            x,y=data['bounds'][0]+1,(data['bounds'][1]+data['bounds'][3])/2
            point=(x-50*data['scale'],y)
            event('LEFTMOUSE','PRESS',x,y)
            event('MOUSEMOVE','NOTHING',*point)
            event('LEFTMOUSE','RELEASE',*point)
            stage=5
        elif stage==5:
            assert slots.drawer_width>width,'Overlay grip did not resize'
            assert json.loads(slots._settings_path().read_text())['width']==slots.drawer_width
            assert geometry()==before,'Drawer width changed a Blender region'
            data=layout()
            card=next(c for c in data['cards'] if c['entry'] and c['entry']['id']==selected)
            assert card['height']>old_height,'Image did not grow with drawer'
            assert abs(card['height']-(card['rect'][2]-card['rect'][0]))<.01,'Square image ratio changed'
            assert data['bounds'][2]-data['bounds'][0]<=region.width*.45
            x,y=(data['bounds'][0]+data['bounds'][2])/2,(data['content'][1]+data['content'][3])/2
            zoom=tuple(area.spaces.active.zoom)
            event('WHEELDOWNMOUSE','PRESS',x,y)
            stage=6
        elif stage==6:
            assert slot_drawer._scroll>0,'Drawer wheel scrolling did not respond'
            assert tuple(area.spaces.active.zoom)==zoom,'Drawer wheel zoomed the render'
            assert geometry()==before
            with bpy.context.temp_override(window=window,area=area,region=region):
                bpy.ops.screen.screenshot(filepath=str(ROOT/'dist/slots-drawer-0.0.44.png'))
            click(layout()['header_close'])
            stage=7
        elif stage==7:
            assert not slots.visible(area),'Overlay close did not respond'
            assert geometry()==before
            settings=slots._settings_path()
            (ROOT/'dist/slot-width-test-settings.txt').write_text(str(settings))
            viewer.unregister()
            assert slot_drawer._handle is None and not slot_drawer._images
            finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG/EXR fixtures, no render; actual thumbnail click, overlay B, cursor/sample isolation, width drag/persistence, wheel scrolling without render zoom, close, fixed header/canvas/footer and cleanup\n')
            return None
        return .6
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-slot-drawer.log').write_text(message,encoding='utf-8')
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(step,first_interval=1)
