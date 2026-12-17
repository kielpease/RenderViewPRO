"""Optional scene-local camera lock shared with Blender Render Controls."""


def controls_settings(scene):
    settings = getattr(scene, 'blender_render_controls', None)
    return settings if settings is not None and 'camera' in settings.bl_rna.properties else None


def lock(scene):
    settings = controls_settings(scene)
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
