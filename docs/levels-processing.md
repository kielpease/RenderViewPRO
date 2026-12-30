# Levels preview processing — stable 0.0.88

This slice changes only the image-viewer preview. Captured/imported originals,
kept originals, their notes and source files stay unchanged. The Live viewport
is not tone-adjusted. One session recipe is shared by A, full-image B and wipe B.
Independent A/B recipes are deferred to M7; durable recipe storage, metadata and
sidecars are optional M8 work. Save Displayed exports adjusted pixels only.

## Defined order and formula

1. Read the original pixel buffer. Blender float buffers are already in the
   current OCIO `scene_linear` working space. Convert byte-buffer RGB from the
   image's assigned input color space to that role using the installed OCIO
   processor. Do not apply the scene display/view transform at this stage.
2. For PREMUL images with positive finite alpha, unpremultiply before color work.
   RGB at nonpositive/undefined alpha is preserved as stored. Other alpha modes
   retain their existing Blender interpretation.
3. Apply exposure, black/white remapping and gamma, in that order:

   ```text
   q = (RGB_linear * 2^exposure_EV - black) / (white - black)
   RGB_adjusted = sign(q) * abs(q)^(1/gamma)
   ```

   Black/white points describe the exposure-adjusted linear range. White must
   exceed black by at least 0.000001; gamma is 0.01–10 and exposure is -32–32 EV.
   No 0–1 clamp is applied: signed values and HDR values above 1 survive. Finite
   input overflow rejects the preview and shows the original with an error.
4. Repremultiply when applicable and preserve alpha exactly. Non-finite source
   components remain unchanged. Color-data images and scalar/data passes bypass
   Levels rather than treating measurements as color.
5. Put the result in an owned float scene-linear preview with the source's alpha
   interpretation and `use_view_as_render` flag. Blender then performs its normal
   display/view transform. Scene exposure/gamma settings are never edited.

Neutral or bypassed settings use the original image directly. Preview defaults ON at neutral settings. Reset enables
the preview and restores EV 0, black 0, gamma 1 and white 1. Invalid recipes are
rejected atomically, without partially updating the active settings.

## Display continuity and endpoint behavior

Blender's Image Editor excludes GENERATED images from its render-view settings
([native display path](https://github.com/blender/blender/blob/main/source/blender/draw/intern/draw_color_management.cc#L67)).
A generated float Levels preview previously dropped the original's scene look,
view transform, exposure and gamma at the first edit. Render-view previews now
use Image.pack(): Blender retains the float pixels and converts the preview to
a packed in-memory FILE image. No temporary EXR is written to disk. Packing adds
memory/compression work; large-image interactive performance is still unverified.
The cache and save/undo/load/disable cleanup own these packed previews as before.
Sources that do not use render-view settings keep an unpacked generated preview;
GENERATED originals retain Blender's default display path even if their flag is
set. Pixel Inspector follows that same exception.

With neutral exposure and gamma, Black +0.01 maps 0.1 to about 0.0909 and leaves
1 at 1. White +0.01 maps 0.1 to about 0.0990 and maps 1 to about 0.9901. Thus both
can darken, but Black changes the shadow offset and White changes the scale.
For gamma above 1, 0..1 values brighten, 1 stays fixed and HDR values above 1
move down toward 1. This HDR compression is intentional; the first-edit change
of display settings was a bug. Signed values remain signed, without clipping.

## Controls and inspection

Open Levels with L or its histogram toolbar button beside Pixel Inspector.
Four numeric fields live directly below the histogram, with mouse -/+ buttons.
Steps: Exposure 0.1 EV, Black/White 0.01, Gamma 0.05. Click/type, wheel or
Up/Down changes valid values immediately through the shared monitor; Enter
confirms, Tab advances, Esc/right-click/window deactivation restores the field
transaction. Invalid/partial values never mutate the recipe; Enter waits for
valid input, clicking away restores the pre-edit value. Preview ON/OFF retains
values. Neutral enabled settings use the original image without processing.
The legacy levels_adjust operator remains available for automation, but the
normal panel workflow no longer opens its dialog. Histogram height adapts to
leave room for the fields; graphs are omitted in very short panels.
The toolbar button remains highlighted and the window title says Levels ON when
an effect is active even if the panel is hidden.

The histogram follows the adjusted scene-linear buffer while Levels is active;
otherwise it shows the original buffer. The space label distinguishes these
states. Existing sampling/transparent/non-finite rules remain in place. Pixel
Inspector's Original Raw values remain untouched; Display + Levels values
describe the adjusted, color-managed, uncomposited color.

Save Original, Save As and Keep still operate on original source images.
Save Displayed (save_image with displayed=True) exports the full active A/B RGBA:
PNG/TIFF are 16-bit SDR sRGB and JPEG/WebP are 8-bit, with Levels and the source's effective scene view baked; JPEG discards alpha;
EXR is 32-bit scene-linear HDR with Levels, without a baked view transform.
The output is encoded through Blender in a staging directory then atomically
copied/replaced using the existing save policy. Output color management follows
the viewer, overriding/restoring any Output Properties color override only for
this export. Channel inspection, wipe, UI and checkerboard are excluded.
Alpha is encoded using Blender's native PNG straight / EXR associated-alpha
conventions. Data passes and failed Levels recipes are rejected. Loaded source
and kept-slot paths cannot be replaced. Existing exported copies still support
the normal explicit overwrite/cancel path. Saving a displayed copy does not mark
the original preserved or change active slots/buffers/notes/recipes.

Recipe values remain session state, not stored in image files, slots or the project. Saving temporarily
detaches/removes derived buffers and resumes the preview afterward. Loading a
project or disabling the extension resets the recipe; scene Undo preserves the
session recipe while rebuilding derived IDs from restored originals.

## Validation and limits

Verified with disposable profiles on Windows Blender 5.2.5 LTS (`5f2fd03c4701`):
formula/order, signed/HDR values, alpha, sRGB byte conversion, invalid recipes,
cache eviction, inline live typing/cancel and invalid-input routing, linked A/B and SDR wipe, original-save
bytes and source checksums, raw/display sampling, bypass/reset, unchanged view
coordinates, saved-file exclusion and actual scene Undo.

Preview math uses 65,536-pixel chunks after reading a full source buffer. The
cache retains two unused previews plus any currently displayed buffers; live
buffers are not evicted. Large-image performance, HDR-display wipe, unusual OCIO
configurations, independent A/B processing and other platforms remain pending.

## M6 cache and encoder follow-up

Native Image Editor switches can leave users==1 on unused owned previews without
an actual ID/space reference. Pruning now checks all editor spaces and real ID
users before eviction and preserves fake-user pins. UHD EXR regression covers
repeat edits, bounded cache, zoom/origin and buffer teardown. PNG/TIFF exports are
now 16-bit in development; JPEG/WebP are 8-bit, with preferences controlling
JPEG quality and WebP lossless/lossy mode. Stable 0.0.82 keeps its prior encoders.
