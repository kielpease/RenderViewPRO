"""Slot strip pixels must be independent of the image behind the drawer."""
from pathlib import Path
from uuid import uuid4
import sys,traceback
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import renderview_pro as viewer
from renderview_pro import slots,slot_drawer
root=ROOT/'dist'/('thumb-blend-'+uuid4().hex[:8]);root.mkdir()
slots.root_path=lambda:root/'library'
slots._settings_path=lambda:root/'ui.json'
viewer.window_size._settings_path=lambda:root/'window.json'
stage=0


def fixture(name,color):
    image=bpy.data.images.new(name,width=64,height=64,alpha=True)
    image.pixels.foreach_set(list(color)*4096)
    image.filepath_raw=str(root/name);image.file_format='PNG';image.save()
    bpy.data.images.remove(image)
    return root/name


def sample():
    bpy.ops.screen.screenshot(filepath=str(root/f'{stage}.png'))
    shot=bpy.data.images.load(str(root/f'{stage}.png'),check_existing=False)
    data=slot_drawer.layout(bpy.context,area,region)
    rect=data['cards'][0]['rect'];scale=data['scale']
    points=((rect[0]+(rect[2]-rect[0])*.55,rect[3]-4*scale),
            (rect[0]+(rect[2]-rect[0])*.25,rect[1]+4*scale),(100,region.height/2))
    values=[]
    for x,y in points:
        index=((round(y)+region.y)*shot.size[0]+round(x)+region.x)*4
        values.append(tuple(shot.pixels[index:index+3]))
    bpy.data.images.remove(shot)
    return values


def step():
    global stage,window,area,region,red,blue,before
    try:
        if stage==0:
            red=fixture('red.png',(.8,.02,.02,1));blue=fixture('blue.png',(.02,.02,.8,1))
            viewer.register();viewer._viewer_size.remember=lambda zoom=None:None
            bpy.ops.renderview_pro.open()
            window=next(w for w in bpy.context.window_manager.windows if viewer._viewer_area(w))
            area=viewer._viewer_area(window);region=next(r for r in area.regions if r.type=='WINDOW')
            stage=1;return 1
        with bpy.context.temp_override(window=window,area=area,region=region):
            if stage==1:
                bpy.ops.renderview_pro.open_image(filepath=str(ROOT/'tests/images/transparent-patches.png'))
                bpy.ops.renderview_pro.keep('EXEC_DEFAULT')
                bpy.ops.renderview_pro.slots_toggle()
                bpy.ops.renderview_pro.open_image(filepath=str(red))
                bpy.ops.image.view_zoom_ratio(ratio=32)
                stage=2
            elif stage==2:
                before=sample()
                bpy.ops.renderview_pro.open_image(filepath=str(blue))
                stage=3
            elif stage==3:
                after=sample()
                assert max(abs(a-b) for a,b in zip(before[2],after[2]))>.5,'Backdrop did not change'
                for index in (0,1):
                    assert max(abs(a-b) for a,b in zip(before[index],after[index]))<.006,(before,after)
                viewer.unregister()
                finish(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; factory-startup PNG, no render; top/bottom thumbnail strip pixels unchanged over red versus blue main image: {before[:2]}\n')
                return None
        return .8
    except Exception:
        finish(traceback.format_exc())


def finish(message):
    (ROOT/'dist/ui-thumbnail-composite.log').write_text(message)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(step,first_interval=1)
