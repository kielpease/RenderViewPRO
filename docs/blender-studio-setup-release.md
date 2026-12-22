# BlenderStudioSetup release handoff — RenderView PRO 0.0.73

The source add-on is owner-approved stable in this repository. BlenderStudioSetup
is a separate distribution repository; do not change its stable manifest until the
versioned GitHub Release asset has been published and verified.

## Package facts

- Add-on ID: `renderview_pro`
- Display name: `RenderView PRO`
- Version: `0.0.73`
- Minimum Blender: `5.2.0`
- Required and optional package dependencies: none
- Exact staged package: `stable/renderview_pro-0.0.73.zip`
- Exact SHA-256: see `stable/SHA256SUMS`
- Source repository: `https://github.com/kielpease/RenderViewPRO`
- Source revision: use the stable release commit printed after the source commit is pushed
- Owner approval: 2026-12-22; manual use reported by the owner
- Repository validation: Windows, Blender 5.2.5 LTS (`5f2fd03c4701`); pass refresh through viewer and Render Settings, Cycles Cryptomatte data passes, EEVEE pass changes, per-scene size/zoom, and extension install/enable/uninstall

## Remaining BlenderStudioSetup steps

1. Copy the exact stable ZIP into `BlenderStudioSetup/addons/`, replacing the
   staged 0.0.71 package so only the current RenderView PRO version is staged.
2. Validate the staged ZIP and confirm its SHA-256 matches `stable/SHA256SUMS`.
3. Publish an immutable GitHub Release asset from the BlenderStudioSetup
   repository, using its established RenderView PRO release naming convention.
   Upload `renderview_pro-0.0.73.zip` and retain the returned asset URL.
4. After the asset is available, update the RenderView PRO entry in
   `manifest.json`: version, filename, download URL, SHA-256, source revision,
   actual release date, release notes, known limitations, and owner/manual-test
   approval record.
5. Run the BlenderStudioSetup catalog validation, update its release readiness
   and status documents, then commit and push that repository separately.

Known limitations to carry into the catalog: Live Preview is EEVEE-only and its
exit image is an opaque window-sized 8-bit viewport capture without Render Result
pass metadata. Toolbar Viewport Focus compatibility, undo/load transitions,
advanced scene features, performance, macOS/Linux and V-Ray remain unverified.

Do not invent the source revision, release URL, or public release date. Fill those
fields from the pushed source commit and the actual GitHub Release.
