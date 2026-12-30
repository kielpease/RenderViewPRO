# Primary checkout and retired Render Controls coverage

Use this repository's primary checkout. No source imports from Toolbar/projects/
or dependency on a standalone Render Controls installation is permitted. Preserve
legacy scene-property migration compatibility; it is data compatibility, not an
installation dependency. Tests ui_output_controls.py, window_settings_reload.py,
and saved_settings_cleanup.py retain relevant retired-tool coverage. Run in an
isolated factory-startup profile through Toolbar scripts/run_blender_check.py or
equivalent documented isolation. Do not change approved stable ZIPs for test-only
maintenance. Local preserved test artifacts remain ignored under
dist/consolidation-preservation/retired-render-controls/.

# Repository instructions

- Follow RenderViewPRO_Project_Agenda.md and work within the milestone the user authorizes.
- Verify Blender API behavior on the installed build before treating features as supported.
- Keep native render shortcuts intact while default-viewer substitution is unverified.
- Use disposable factory-startup scenes for integration tests and record the tested engine and Blender build.
- Build local test archives with Blender's extension CLI. Keep generated archives and logs under dist/.
- Keep only the user-approved ZIP in the stable directory. The owner-approved version is 0.0.88. Leave the stable directory untouched unless the user explicitly authorizes a replacement.
- Launch Blender builds and test processes from dist/ using absolute source and test paths. Blender on Windows can leave stray thumbnail directories in its working directory.


# RenderView PRO â€” Agent Instructions

## Project Objective

RenderView PRO is a Blender add-on designed to provide a streamlined, professional rendering workflow inspired by the 3ds Max Render Setup dialog and V-Ray Frame Buffer.

The current project objective is to consolidate the existing RenderView PRO add-on with the Render Controls and Render Settings functionality currently implemented in the BlenderToolbar add-on.

The resulting add-on must operate independently of BlenderToolbar while maintaining optional integration with it.

## Development Environment

- Windows
- Blender Python API
- Target the Blender version currently used by the existing projects.
- Current rendering scope is Cycles and EEVEE only. Other-engine development requires new owner direction.
- GitHub-based source control and distribution.
- Installable ZIP packages for development testing and stable releases.

Verify actual Blender versions, repository locations, packaging conventions, and dependencies before implementation.

## Core Architecture

Maintain clear separation between:

- Render viewer
- Render controls and settings
- Render buffer management
- Render engine integration
- Render event handling
- Preferences
- Toolbar integration
- Shared utilities

RenderView PRO must be the authoritative owner of rendering-related functionality.

BlenderToolbar must act only as an optional access point for RenderView PRO.

Do not create circular dependencies between the two add-ons.

## Development Principles

- Preserve existing working functionality.
- Prefer migrating and refactoring existing code over rewriting it.
- Maintain existing user workflows and keyboard shortcuts.
- Keep UI layouts compact and prioritize the rendered image.
- Avoid unnecessary external dependencies.
- Avoid modifying unrelated BlenderToolbar functionality.
- Do not introduce breaking changes without discussing them first.
- Use Blender's supported Python APIs wherever practical.
- Clearly distinguish verified functionality from experimental functionality.

## Agent Accessibility

Where practical, expose rendering operations through callable Blender operators or reusable Python functions.

Separate business logic from UI drawing code.

Rendering operations should be accessible to both human users and future Blender automation agents.

Avoid requiring simulated mouse clicks or keyboard input for programmatic operations.

Operations should return useful status information and actionable errors.

## User Interface Requirements

Provide two independently accessible interfaces:

1. Render Settings
2. RenderView PRO

Render Settings must be accessible without opening the render viewer.

RenderView PRO must provide direct access to Render Settings.

Both interfaces must share the same underlying Blender scene properties and rendering functionality.

## Repository Safety

Before modifying code:

- Inspect existing AGENTS.md files and repository documentation.
- Inspect Git status and preserve uncommitted user changes.
- Identify current working versions and build procedures.
- Audit both add-ons.
- Document migration dependencies.
- Establish a baseline for regression testing.

Do not delete legacy implementations until their replacements have been validated.

Do not commit, push, publish releases, or modify production installations without authorization.

## Testing and Distribution

Maintain a repeatable development build process.

Generate installable test ZIP packages using the existing distribution conventions where possible.

Test registration, unregistration, installation, removal, and coexistence with BlenderToolbar.

Distinguish development builds from approved stable releases.

Stable releases will eventually be distributed through the BlenderStudioSetup repository.

## Documentation

Maintain documentation covering:

- Architecture
- Migration progress
- Supported render engines
- Public operators and automation interfaces
- Known limitations
- Testing procedures
- Release notes

Update documentation when architectural or functional changes are introduced.


## Stable checkpoint — December 22, 2026

- Version 0.0.73 is owner-approved stable. Keep the stable directory to its one approved ZIP and matching SHA-256 file.
- Blender 5.2.5 LTS (5f2fd03c4701) checks include independent Render Settings, pass refresh from both render entry points, Cycles Cryptomatte Object/Material capture, EEVEE pass refresh, per-scene viewer sizing, live EEVEE updates, and ZIP install/uninstall.
- Live Preview Toolbar Viewport Focus compatibility, undo/load transitions, advanced scene features, macOS/Linux and V-Ray remain unverified; preserve these as known limitations rather than broadening compatibility claims.

## Stable checkpoint — December 29, 2026

- Owner-approved 0.0.74 adds shared render-window opening/focus, Ctrl+Enter, saved per-scene position/size and consistent zoom, and render-sized 100% defaults. The owner confirmed Settings, Ctrl+Enter and the replacement custom command `renderview_pro.start_render_queue`.
- Isolated Blender 5.2.5 LTS (`5f2fd03c4701`) layout, actual EEVEE render/window restoration and package install/uninstall checks passed. Physical keyboard/focus is covered by owner validation; Windows may deny timer-driven foreground stealing.
- M5 panel presentation is authorized next. Keep new M5 development separate from this approved package; histogram and Levels processing are not included in the initial panel-only slice.

## Stable checkpoint - December 29, 2026, M5 / 0.0.82

- Owner authorized #STABLE/#RELEASE for exact ZIP 0.0.82 and confirmed testing it.
- Stable main includes Levels/histogram, linked A/B previews, Save Displayed and
  wipe/region handle polish. Keep stable to its one approved ZIP and checksum.
- EEVEE/Cycles region regression failure was a test-canvas size assumption; fixed
  only the test layout and coordinate guard. Both actual-render checks now pass.
- M6 format expansion remains planning: current PNG is 8-bit; EXR is 32-bit float.
  Recipe persistence/metadata are optional M8; independent A/B remains future M7.
- Release destination is both this repository and BlenderStudioSetup. Publish
  immutable versioned assets, verify public hashes, then update the central
  catalog. Do not change unrelated suite packages or production installations.

## Stable checkpoint - December 30, 2026, M6 / 0.0.88

- Owner reviewed 0.0.88 and authorized #STABLE/#RELEASE. Promote the exact tested ZIP without rebuilding; SHA-256 938ae29bf41e153f2026dbcb73784c580037c4fac20de15ae5b5f93fba192c80.
- M6 formats/quality, kept passes/recovery, Levels cache and viewer/path polish are accepted. Active engine scope is Cycles/EEVEE; M7/M8 remain future work.
- Preserve the documented native-Cancel automation limitation and platform/advanced-configuration limits. Do not claim specific physical Cancel coverage from general owner approval.
- Release destinations remain this repository and BlenderStudioSetup. Prior versioned assets stay available; only the current approved ZIP belongs in stable/.
