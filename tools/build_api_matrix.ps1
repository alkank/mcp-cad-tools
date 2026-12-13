# Builds src/solidworks_mcp_tr/data/api_matrix.json: for every SOLIDWORKS API interface member and
# swconst enum value, the SOLIDWORKS versions (major revision numbers) that have it.
#
# Inputs are the primary interop assemblies of each version, which hold only type metadata:
#   2024 (32), 2025 (33), 2026 (34): NuGet package Visiativ.SOLIDWORKS.Interop
#   2027 (35) and newer: <SOLIDWORKS>\api\redist of a local installation
# The assemblies are loaded reflection-only, so no code in them runs.
#
#   powershell -ExecutionPolicy Bypass -File tools\build_api_matrix.ps1 -Cache C:\temp\swinterop

param(
  [string]$Cache = (Join-Path $env:TEMP "swmcp-tr-interop"),
  [string]$LocalRedist = "C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist",
  [string]$Out = (Join-Path $PSScriptRoot "..\src\solidworks_mcp_tr\data\api_matrix.json")
)
$ErrorActionPreference = "Stop"
$nuget = @{ 32 = "32.1.0"; 33 = "33.0.0"; 34 = "34.0.0" }
$dirs = @{}
New-Item -ItemType Directory -Force $Cache | Out-Null
foreach ($major in $nuget.Keys) {
  $v = $nuget[$major]; $d = Join-Path $Cache "v$v"
  if (-not (Test-Path "$d\lib\net48\SolidWorks.Interop.sldworks.dll")) {
    $z = "$d.zip"
    Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/visiativ.solidworks.interop/$v/visiativ.solidworks.interop.$v.nupkg" -OutFile $z
    Expand-Archive $z $d -Force
  }
  $dirs[$major] = "$d\lib\net48"
}
if (Test-Path "$LocalRedist\SolidWorks.Interop.sldworks.dll") {
  $ver = (Get-Item "$LocalRedist\SolidWorks.Interop.sldworks.dll").VersionInfo.FileMajorPart
  if (-not $dirs.ContainsKey($ver)) { $dirs[$ver] = $LocalRedist }
}

$members = @{}   # "IFace.Member" -> sorted set of majors
$ifaces = @{}    # "IFace" -> sorted set of majors
$consts = @{}    # "swEnum_e.swName" -> @{ major = value }
foreach ($major in ($dirs.Keys | Sort-Object)) {
  $dir = $dirs[$major]
  foreach ($lib in "sldworks", "swconst") {
    $asm = [Reflection.Assembly]::ReflectionOnlyLoadFrom((Join-Path $dir "SolidWorks.Interop.$lib.dll"))
    foreach ($t in $asm.GetTypes()) {
      if ($t.IsInterface -and $t.Name.StartsWith("I")) {
        if (-not $ifaces.ContainsKey($t.Name)) { $ifaces[$t.Name] = New-Object 'System.Collections.Generic.SortedSet[int]' }
        [void]$ifaces[$t.Name].Add($major)
        foreach ($m in $t.GetMembers()) {
          $n = $m.Name -replace '^(get_|set_|add_|remove_)', ''
          $k = "$($t.Name).$n"
          if (-not $members.ContainsKey($k)) { $members[$k] = New-Object 'System.Collections.Generic.SortedSet[int]' }
          [void]$members[$k].Add($major)
        }
      } elseif ($t.IsEnum) {
        foreach ($f in $t.GetFields() | Where-Object { $_.IsLiteral }) {
          $k = "$($t.Name).$($f.Name)"
          if (-not $consts.ContainsKey($k)) { $consts[$k] = [ordered]@{} }
          $consts[$k]["$major"] = [int64]$f.GetRawConstantValue()
        }
      }
    }
  }
}
$all = @($dirs.Keys | Sort-Object)
$mOut = [ordered]@{}
foreach ($k in ($members.Keys | Sort-Object)) {
  $s = @($members[$k])
  if ($s.Count -ne $all.Count) { $mOut[$k] = $s }   # only members missing in some version
}
$iOut = [ordered]@{}
foreach ($k in ($ifaces.Keys | Sort-Object)) {
  $s = @($ifaces[$k])
  if ($s.Count -ne $all.Count) { $iOut[$k] = $s }   # only interfaces missing in some version
}
$cOut = [ordered]@{}
foreach ($k in ($consts.Keys | Sort-Object)) {
  $vals = $consts[$k]
  $distinct = @($vals.Values | Sort-Object -Unique)
  if ($vals.Count -ne $all.Count -or $distinct.Count -ne 1) { $cOut[$k] = $vals }
}
$doc = [ordered]@{
  versions = $all
  note = "Members and constants listed here are missing from, or differ between, some versions; anything not listed exists in all versions."
  all_members = $members.Count
  interfaces = $iOut
  members = $mOut
  constants = $cOut
}
# Keep the per-tool levels written by tools/build_capabilities.py (rerun it after adding a version)
if (Test-Path $Out) {
  $old = [IO.File]::ReadAllText([IO.Path]::GetFullPath($Out)) | ConvertFrom-Json
  if ($old.capabilities) { $doc.capabilities = $old.capabilities }
}
New-Item -ItemType Directory -Force (Split-Path $Out) | Out-Null
$json = $doc | ConvertTo-Json -Depth 8 -Compress
[IO.File]::WriteAllText([IO.Path]::GetFullPath($Out), $json, (New-Object Text.UTF8Encoding($false)))
"versions: $($all -join ', ')  members: $($members.Count)  version-dependent interfaces: $($iOut.Count)  members: $($mOut.Count)  constants: $($cOut.Count)"
