"""Recover file-backed inspection images across Blender's undo database swaps."""
import bpy
from . import image_info


def alive(image):
    try:
        return image is not None and bool(image.as_pointer()) and bool(image.name)
    except ReferenceError:
        return False


def remove(image):
    if alive(image):
        bpy.data.images.remove(image)


def describe(image):
    if not alive(image):
        return None
    return {'path':bpy.path.abspath(image.filepath), 'name':image.name,
            'alpha':image.alpha_mode,
            'render':image.use_view_as_render, 'space':image.colorspace_settings.name,
            'info':dict(image.get(image_info.INFO,{})), 'note':image.get(image_info.NOTE,'')}


def restore(record):
    if not record:
        return None
    revision=record['info'].get('Image ID')
    image=next((i for i in bpy.data.images
                if revision and i.get(image_info.INFO,{}).get('Image ID')==revision
                and i.name==record['name']),None)
    if image is None:
        image=bpy.data.images.load(record['path'],check_existing=False)
    if min(image.size)<=0:
        raise ValueError('Image buffer is unavailable after Undo/Redo')
    image.name=record['name']
    image.use_view_as_render=record['render']
    image.colorspace_settings.name=record['space']
    image.alpha_mode=record['alpha']
    image[image_info.INFO]=record['info']
    image[image_info.NOTE]=record['note']
    return image
