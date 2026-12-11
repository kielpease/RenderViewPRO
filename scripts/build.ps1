param(
    [string]$Blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$output = Join-Path $root 'dist'
New-Item -ItemType Directory -Path $output -Force | Out-Null
$Blender = (Get-Command $Blender -CommandType Application -ErrorAction Stop).Source
Push-Location -LiteralPath $output
try {
    & $Blender --background --factory-startup --command extension build --source-dir (Join-Path $root 'renderview_pro') --output-dir $output
    if ($LASTEXITCODE -ne 0) { throw "Blender extension build failed ($LASTEXITCODE)" }
} finally {
    Pop-Location
}
