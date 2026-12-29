# RenderView PRO 0.0.74

Owner-approved stable package, approved December 29, 2026.

Install `renderview_pro-0.0.74.zip` in Blender Preferences → Get Extensions →
Install from Disk. The exact package SHA-256 is in [SHA256SUMS](SHA256SUMS).

Verified on Windows with Blender 5.2.5 LTS (`5f2fd03c4701`): RenderView and
independent Render Settings, render/cancel, pass updates from both render
buttons, Cycles Cryptomatte Object/Material data, EEVEE pass changes, per-scene
window position/size and zoom, EEVEE live preview, and extension install/enable/uninstall.

0.0.74 opens or focuses the viewer from Render Settings, the public render
operators and Ctrl+Enter. Fresh layouts use the effective render dimensions at
100% zoom; oversized windows fit the monitor while retaining 100% image zoom.
The owner confirmed physical Ctrl+Enter and the custom Toolbar command
`renderview_pro.start_render_queue`. Automated isolated EEVEE tests checked the
shortcut-bound operator, restoration and focus requests; Windows controls whether
a background process may actually steal foreground focus.

Known limitations: Live Preview is EEVEE-only; its exit image is an opaque,
window-sized 8-bit viewport capture without Render Result pass metadata. Toolbar
Viewport Focus compatibility, undo/load transitions, advanced scene features,
performance, macOS/Linux and V-Ray remain unverified. See the [project README](../README.md)
and [changelog](../CHANGELOG.md) for usage and full release notes.
