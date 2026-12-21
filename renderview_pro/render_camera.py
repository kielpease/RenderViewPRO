"""Scene-local render camera selection shared by the two viewer interfaces."""

from .render_settings.scene_settings import LEGACY, SETTINGS, migrate


def controls_settings(scene):
    settings = getattr(scene, SETTINGS, None)
    if settings is not None:
        return settings
    return getattr(scene, LEGACY, None)


def lock(scene):
    settings = migrate(scene) if hasattr(scene, SETTINGS) else controls_settings(scene)
    camera = settings.camera if settings is not None else None
    if camera is None:
        return None
    if camera.type != 'CAMERA' or scene.objects.get(camera.name) != camera:
        raise ValueError('Choose a render camera that belongs to this scene')
    previous = scene.camera
    markers = [(marker, marker.camera) for marker in scene.timeline_markers if marker.camera]

    def restore():
        for marker, original in markers:
            try:
                if marker.camera is None:
                    marker.camera = original
            except ReferenceError:
                continue
        try:
            if scene.camera == camera:
                scene.camera = previous
        except ReferenceError:
            pass

    try:
        for marker, _ in markers:
            marker.camera = None
        scene.camera = camera
    except (RuntimeError, ReferenceError):
        restore()
        raise
    return restore
