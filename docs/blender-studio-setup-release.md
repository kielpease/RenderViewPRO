# RenderView PRO 0.0.88 - published and verified

Source release: https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.88
Source publication: 2026-12-30T19:56:13Z
Central release: https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.88
Central publication: 2026-12-30T19:56:44Z
Source revision/tag: 31497c1fc219aefb575882b4e22b36bc4555b73b / v0.0.88
Central catalog commit: 8ca1b31a5f02c8e9e373a7154b70ff4d34191bc5
ZIP SHA-256: 938ae29bf41e153f2026dbcb73784c580037c4fac20de15ae5b5f93fba192c80

Owner approved the exact current test ZIP and authorized #STABLE/#RELEASE on
December 30, 2026. Both public ZIP/checksum downloads match, and the central
catalog was updated only after verification. Registry/catalog/package checks
passed; source main and central main are integrated and remotely verified.
M6 is accepted for Cycles/EEVEE only. Other five tool records, previous versioned
assets and production profiles remain unchanged. The approved ZIP was not rebuilt.

Owner-reported review is distinct from automated coverage. Known limits include
unconfirmed native Cancel click automation, no separately recorded physical Cancel
test, other platforms/monitor/OCIO configurations and advanced Live EEVEE workflows.
M7 frame ranges/independent A/B and optional M8 setup/recipes/PSD remain deferred.
See stable/README.md and the central docs/renderview_pro_0.0.88_release.md record.

# RenderView PRO 0.0.82 - published and verified

Source release: https://github.com/kielpease/RenderViewPRO/releases/tag/v0.0.82
Source publication: 2026-12-29T21:53:12Z
Central release: https://github.com/kielpease/BlenderStudioSetup/releases/tag/renderview-pro-v0.0.82
Central publication: 2026-12-29T21:53:16Z
Source revision/tag: 5b086f68e2977b0549a72044a1eed0fca6b31347 / v0.0.82
Central catalog commit: b6b13629ade7d5c4c58cf1ae9908006d2af4bda7
ZIP SHA-256: d7748570f4bbea8557a48821ebdcc392b14f0bd9a21ae9c7026ea4fa2b18ee12

Owner confirmed testing the exact ZIP and authorized both destinations. Both
public downloads and SHA256SUMS assets matched before updating the catalog. The
public central manifest now identifies 0.0.82, the verified asset URL/hash and
stable source revision. Registry/catalog/package validators passed. Other five
catalog records and all previous versioned release assets remain unchanged.
No add-on payload rebuild or version increment was performed.

Manual test date is not recorded; approval was confirmed on 2026-12-29. Automated
validation and known limits are in stable/README.md and the central release record
at docs/renderview_pro_0.0.82_release.md. M6 formats remain planned, not included.

# Historical 0.0.74/0.0.73 handoff

# Pending distribution handoff — RenderView PRO 0.0.74

The owner approved 0.0.74 on December 29, 2026 for source/stable synchronization.
The exact package is `stable/renderview_pro-0.0.74.zip`; SHA-256:
`7f9194f62f51ad150108f858fa9b5f6d17246094773472be9f4de136917afe0e`.
It contains render-window opening/focus, Ctrl+Enter, position/size persistence
and corrected zoom defaults. Owner interaction checks plus isolated Blender
5.2.5 LTS (`5f2fd03c4701`) window/render routes and install/uninstall passed.

No new release tag, GitHub Release asset or BlenderStudioSetup manifest change
was requested by `#STABLE`. The published installer catalog remains 0.0.73.
Use a separately authorized release task to publish 0.0.74 and then update the
consumer URL/hash/source revision. Do not invent an asset URL or release date.
M5 work must stay separate and is not part of the approved 0.0.74 package.

# Historical 0.0.73 distribution handoff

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
- Source revision containing the approved package code: `6c312a2bf2438241a57d68ad9b6a1749cee02634`
- SHA-256: `ea3f1cdd93e62ab33f137f6c81b72e0a1177b13e0016dfbda74bd44a0bba7539`
- Owner approval: 2026-12-22; manual use reported by the owner
- Repository validation: Windows, Blender 5.2.5 LTS (`5f2fd03c4701`); pass refresh through viewer and Render Settings, Cycles Cryptomatte data passes, EEVEE pass changes, per-scene size/zoom, and extension install/enable/uninstall

## Remaining BlenderStudioSetup steps

1. The staged 0.0.73 ZIP has been copied to the local BlenderStudioSetup
   `addons/` folder; the staged 0.0.71 ZIP was removed and SHA-256 verified.
   This staging change has not been committed or pushed there.
2. Publish an immutable GitHub Release asset from the BlenderStudioSetup
   repository, using its established RenderView PRO release naming convention.
   Upload `renderview_pro-0.0.73.zip` and retain the returned asset URL.
3. After the asset is available, update the RenderView PRO entry in
   `manifest.json`: version, filename, download URL, SHA-256, source revision,
   actual release date, release notes, known limitations, and owner/manual-test
   approval record.
4. Run the BlenderStudioSetup catalog validation, update its release readiness
   and status documents, then commit and push that repository separately.

Known limitations to carry into the catalog: Live Preview is EEVEE-only and its
exit image is an opaque window-sized 8-bit viewport capture without Render Result
pass metadata. Toolbar Viewport Focus compatibility, undo/load transitions,
advanced scene features, performance, macOS/Linux and V-Ray remain unverified.

Do not invent the release URL or public release date. Fill those fields from the
actual GitHub Release.
