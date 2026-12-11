# RenderView PRO

RenderView PRO is a Windows-first Blender extension for detached render inspection. Version 0.0.13 is an M1 test build for Blender 5.2.5 LTS.

## Try the prototype

1. In Blender, open Preferences → Get Extensions and choose **Install from Disk**. Select `dist/renderview_pro-0.0.13.zip` and enable RenderView PRO if Blender leaves it disabled.
2. Choose **Render → RenderView PRO → Open Viewer**. The detached Image Editor displays Blender's Render Result. The header provides **Render**, **Fit**, and **1:1**. Click the current zoom percentage for presets from 12.5% to 400% or **Reset View**. **Shift+F** also resets to a centered Fit in the viewer. The gear beside Render opens **Render Settings** for the active camera, width, height, scale, and Cycles or EEVEE samples. During a render, Blender shows its progress bar with a Stop **×** button. Press N in that editor to show its RenderView PRO sidebar.
3. Choose **Render → RenderView PRO → Render in Viewer** to open or reuse the detached viewer while rendering. **Native Blender Render Display** controls native renders started with F12 or the standard Render menu.
4. Close the detached editor using the window close control. Disabling the extension removes its menu, header, sidebar and keymap. If the detached window is still open, it remains available as a regular Blender editor.

Complete a render using **Render in Viewer** before testing cancellation. The viewer shows the native result during rendering and restores the last completed image from this session after Esc. If there is no completed image to restore, the header labels the visible result as a cancelled partial preview.

Ordinary Blender renders open the viewer by default. **Open Viewer on Native Render** in the RenderView PRO menu controls this behavior. Set **Native Blender Render Display** to **None** if you want only the detached viewer. Save Blender Preferences to keep these settings across restarts.

Opening twice reuses the existing editor. Render in Viewer reopens a closed viewer and shows the active render if one is already in progress. The viewer preserves zoom when switching images after cancellation. The viewer saves its image zoom and, on Windows, its normal window size. Both are restored after reopening or restarting Blender. Saved zoom is applied when an image becomes available. If Blender restores a detached render window from a saved layout, the extension closes it on load. Automatic default-viewer substitution is pending. See the [M0 decision and capability matrix](docs/m0-feasibility.md).

## Build and test

From the workspace root, set the Blender executable path:

```powershell
$rvBlender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
.\scripts\build.ps1 -Blender $rvBlender
$rvTests = (Resolve-Path tests).Path
Push-Location dist
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'render_probe.py') -- CYCLES
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'render_probe.py') -- BLENDER_EEVEE
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'pass_export_probe.py') -- CYCLES
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'pass_export_probe.py') -- BLENDER_EEVEE
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_smoke.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'ui_shortcuts.py')
& $rvBlender --factory-startup --python (Join-Path $rvTests 'render_failure_smoke.py')
$env:BLENDER_USER_EXTENSIONS = Join-Path (Get-Location).Path 'test-extensions'
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'package_smoke.py')
Remove-Item Env:BLENDER_USER_EXTENSIONS
Pop-Location
```

The build script creates `dist` and runs Blender from there. The UI tests write their results under `dist`.
