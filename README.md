# RenderView PRO

RenderView PRO is a Windows-first Blender extension for detached render inspection. Version 0.0.3 is the M0 feasibility prototype for Blender 5.2.5 LTS.

## Try the prototype

1. In Blender, open Preferences → Get Extensions and choose **Install from Disk**. Select `dist/renderview_pro-0.0.3.zip` and enable RenderView PRO if Blender leaves it disabled.
2. Choose **Render → RenderView PRO → Open Viewer**. The detached Image Editor displays Blender's Render Result. Use the zoom icon in its header to fit the image. Press N in that editor to show its RenderView PRO sidebar.
3. Choose **Render → RenderView PRO → Render in Viewer** to open or reuse the detached viewer while rendering. **Native Blender Render Display** controls native renders started with F12 or the standard Render menu.
4. Close the detached editor using the window close control. Disabling the extension removes its menu, header, sidebar and keymap. If the detached window is still open, it remains available as a regular Blender editor.

Opening twice reuses an existing prototype editor without raising it. Automatic default-viewer substitution is pending. See the [M0 decision and capability matrix](docs/m0-feasibility.md).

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
$env:BLENDER_USER_EXTENSIONS = Join-Path (Get-Location).Path 'test-extensions'
& $rvBlender --background --factory-startup --python-exit-code 1 --python (Join-Path $rvTests 'package_smoke.py')
Remove-Item Env:BLENDER_USER_EXTENSIONS
Pop-Location
```

The build script creates `dist` and runs Blender from there. The UI tests write their results under `dist`.
