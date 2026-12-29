# RenderView PRO 0.0.82

Owner approved stable/release on December 29, 2026 and confirmed manual testing
of this exact ZIP. Install renderview_pro-0.0.82.zip through Blender Preferences,
Get Extensions, Install from Disk. SHA-256 is recorded in SHA256SUMS.

Adds a docked/resizable Levels histogram and inline live Exposure/Black/Gamma/White,
linked A/B/wipe preview, mouse increments, source-safe Save Displayed and clearer
wipe/region handles. Includes the 0.0.74 render-window and Ctrl+Enter improvements.
Save Displayed PNG is 8-bit SDR sRGB with the view baked; EXR is adjusted 32-bit
scene-linear HDR. Save/Keep retain originals; editable recipes are session-only.

Windows Blender 5.2.5 LTS (5f2fd03c4701): isolated screenshot, Levels/histogram math,
A/B/wipe, alpha/HDR, original safety, save/Undo cleanup, native file-picker,
edge/corner/move gestures and extension install/uninstall passed. Actual EEVEE
and Cycles full/region render regressions passed after fixing the test's canvas
size assumption; production source bytes were unchanged.

Known limitations: large-image responsiveness/memory and unusual OCIO settings
need M6 validation. macOS/Linux and V-Ray remain unverified. PNG 16-bit, TIFF,
JPG and WEBP are planned M6 work. Recipe persistence/metadata are optional M8;
independent A/B and frame ranges are future M7. Live EEVEE limitations remain as
documented in the project README. Minimum Blender 5.2.0 is declared, not a test
claim for every 5.2 build.

Release destinations: RenderViewPRO GitHub Releases and BlenderStudioSetup's
versioned assets/catalog. Historical 0.0.74 is preserved in Git history and dist;
prior published central release assets remain available for rollback.
