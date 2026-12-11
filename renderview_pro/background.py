"""Viewer-only backdrop replacement after Blender's color-managed image draw.

Blender 5.2.5 draws the alpha-weighted checkerboard in its overlay framebuffer,
separately from the color-managed image. Recover its coverage and replace only
that contribution, without reading or writing source pixels. This reads the viewport back;
large-window performance remains a production-beta validation item.
"""
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

_shader = None
_handle = None
_error_reported = False


def redraw(_self, context):
    if context.window_manager:
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'IMAGE_EDITOR':
                    area.tag_redraw()


class RENDERVIEWPRO_Background(bpy.types.PropertyGroup):
    mode: bpy.props.EnumProperty(name="Background", items=(
        ('BLACK', 'Black', 'Black canvas'),
        ('CHECKER', 'Checkerboard', 'Native transparency checkerboard'),
        ('WHITE', 'White', 'White canvas'),
        ('GRAY', 'Gray', 'Mid-gray canvas'),
        ('CUSTOM', 'Custom', 'Choose a canvas color'),
    ), default='BLACK', update=redraw)
    color: bpy.props.FloatVectorProperty(name="Color", subtype='COLOR_GAMMA',
        size=3, min=0, max=1, default=(0.2, 0.2, 0.2), update=redraw)


def _get_shader():
    global _shader
    if _shader is None:
        info = gpu.types.GPUShaderCreateInfo()
        info.vertex_in(0, 'VEC2', 'pos')
        info.sampler(0, 'FLOAT_2D', 'screen_image')
        info.push_constant('VEC4', 'bounds')
        info.push_constant('VEC4', 'canvas')
        info.push_constant('VEC4', 'checker_primary')
        info.push_constant('VEC4', 'checker_secondary')
        info.push_constant('VEC2', 'viewport_origin')
        info.push_constant('FLOAT', 'checker_size')
        info.push_constant('FLOAT', 'render_info')
        info.fragment_out(0, 'VEC4', 'fragColor')
        info.vertex_source('void main() { gl_Position = vec4(pos, 0.0, 1.0); }')
        info.fragment_source('''
vec3 display_to_linear(vec3 c) {
    return mix(c / 12.92, pow(max((c + 0.055) / 1.055, vec3(0.0)), vec3(2.4)), greaterThan(c, vec3(0.04045)));
}
vec3 linear_to_display(vec3 c) {
    return mix(c * 12.92, 1.055 * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, greaterThan(c, vec3(0.0031308)));
}
void main() {
    vec2 p = gl_FragCoord.xy - viewport_origin;
    vec4 original = texelFetch(screen_image, ivec2(p), 0);
    bool inside = p.x >= bounds.x && p.y >= bounds.y && p.x < bounds.z && p.y < bounds.w;
    if (!inside) {
        discard;
    }
    bool check = mod(floor(p.x / checker_size), 2.0) == mod(floor(p.y / checker_size), 2.0);
    vec3 old_bg = check ? checker_primary.rgb : checker_secondary.rgb;
    vec3 old_linear = display_to_linear(old_bg);
    vec3 original_linear = display_to_linear(original.rgb);
    float denominator = dot(old_linear, old_linear);
    float coverage = denominator > 0.000001 ? clamp(dot(original_linear, old_linear) / denominator, 0.0, 1.0) : 0.0;
    // Native render info adds a black 25% backing to the checkerboard.
    // Its RGB still contains the alpha-weighted background. Replace that
    // contribution while retaining the backing alpha and foreground text.
    bool info_backing = render_info > 0.5 && abs(original.a - 0.25) < 0.004;
    // An 8-bit overlay quantizes each checker shade differently. When the
    // sample matches a fully transparent image within one code value, use
    // the exact backing coverage so bright backgrounds do not retain a grid.
    if (info_backing) {
        vec3 expected = linear_to_display(old_linear * (1.0 - original.a));
        vec3 error = abs(original.rgb - expected);
        if (max(error.r, max(error.g, error.b)) <= 1.1 / 255.0) {
            coverage = 1.0 - original.a;
        }
    }
    bool foreground = original.a > 0.001 && !info_backing;
    fragColor = foreground ? vec4(original_linear, original.a) : vec4(display_to_linear(canvas.rgb) * coverage, original.a);
}
''')
        _shader = gpu.shader.create_from_info(info)
    return _shader


def draw(in_viewer):
    global _error_reported
    context = bpy.context
    if not in_viewer(context):
        return
    settings = context.window_manager.renderview_pro_background
    if settings.mode == 'CHECKER':
        return
    try:
        region = context.region
        space = context.space_data
        theme = context.preferences.themes[0]
        image = space.image
        if image is None:
            return
        bounds = (0, 0, 0, 0)
        if image is not None:
            x0, y0 = region.view2d.view_to_region(0, 0, clip=False)
            x1, y1 = region.view2d.view_to_region(1, 1, clip=False)
            bounds = (x0, y0, x1, y1)
        color = {'BLACK': (0, 0, 0), 'WHITE': (1, 1, 1), 'GRAY': (0.5, 0.5, 0.5)}.get(settings.mode, settings.color)
        shader = _get_shader()
        vx, vy, _vw, _vh = gpu.state.viewport_get()
        pixels = gpu.state.active_framebuffer_get().read_color(vx, vy, region.width, region.height, 4, 0, 'FLOAT')
        texture = gpu.types.GPUTexture((region.width, region.height), format='RGBA32F', data=pixels)
        batch = batch_for_shader(shader, 'TRI_FAN', {'pos': [(-1, -1), (1, -1), (1, 1), (-1, 1)]})
        shader.bind()
        shader.uniform_sampler('screen_image', texture)
        shader.uniform_float('viewport_origin', (vx, vy))
        shader.uniform_float('bounds', bounds)
        shader.uniform_float('canvas', (*color, 1))
        shader.uniform_float('checker_primary', (*theme.user_interface.transparent_checker_primary, 1))
        shader.uniform_float('checker_secondary', (*theme.user_interface.transparent_checker_secondary, 1))
        shader.uniform_float('checker_size', theme.user_interface.transparent_checker_size * context.preferences.system.pixel_size)
        shader.uniform_float('render_info', float(image.type == 'RENDER_RESULT'))
        blend = gpu.state.blend_get()
        try:
            gpu.state.blend_set('NONE')
            batch.draw(shader)
        finally:
            gpu.state.blend_set(blend)
    except (RuntimeError, ValueError) as error:
        if not _error_reported:
            print(f'RenderView PRO background unavailable: {error}')
            _error_reported = True


def register(in_viewer):
    global _handle, _error_reported
    bpy.utils.register_class(RENDERVIEWPRO_Background)
    bpy.types.WindowManager.renderview_pro_background = bpy.props.PointerProperty(type=RENDERVIEWPRO_Background)
    _error_reported = False
    if not bpy.app.background:
        _handle = bpy.types.SpaceImageEditor.draw_handler_add(draw, (in_viewer,), 'WINDOW', 'POST_PIXEL')


def unregister():
    global _handle, _shader
    if _handle is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(_handle, 'WINDOW')
        _handle = None
    _shader = None
    del bpy.types.WindowManager.renderview_pro_background
    bpy.utils.unregister_class(RENDERVIEWPRO_Background)
