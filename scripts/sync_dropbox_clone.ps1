# Sync the Dropbox git clone of Planirovanie to origin/main
# (binaries + frontend/docs). ASCII-only source so Windows PowerShell 5.1
# parses the file even without UTF-8 BOM.
#
# Run after every release merge:
#   cd C:\Users\<you>\Dropbox\Planirovanie
#   powershell -ExecutionPolicy Bypass -File .\scripts\sync_dropbox_clone.ps1
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

Write-Host 'Fetching origin...'
git fetch origin
$before = (git rev-parse HEAD).Trim()
git checkout main
git reset --hard origin/main
$after = (git rev-parse HEAD).Trim()
Write-Host ("HEAD: {0} -> {1}" -f $before, $after)

function Show-SizedFiles([string]$Pattern) {
  Get-ChildItem -Path $Pattern -File -ErrorAction SilentlyContinue |
    Sort-Object Name |
    ForEach-Object {
      Write-Host ("OK  {0,12:N0}  {1}" -f $_.Length, $_.FullName.Substring((Get-Location).Path.Length + 1))
    }
}

Write-Host '--- frontend/docs ---'
Show-SizedFiles 'frontend\docs\*.docx'
Show-SizedFiles 'frontend\docs\*.pptx'
Show-SizedFiles 'frontend\docs\*.mp4'

Write-Host '--- repo root deliverables ---'
Show-SizedFiles '*.docx'
Show-SizedFiles '*.pptx'
Show-SizedFiles '*.mp4'
Show-SizedFiles '*.xlsx'

$verLine = Select-String -Path 'frontend\index.html' -Pattern "APP_VERSION='([^']+)'" |
  Select-Object -First 1
if ($verLine -and $verLine.Matches.Count -gt 0) {
  Write-Host ('APP_VERSION = {0}' -f $verLine.Matches[0].Groups[1].Value)
}

Write-Host 'Done. To rebuild the local stack and switch the UI to this version, run:'
Write-Host '  powershell -ExecutionPolicy Bypass -File .\scripts\update_windows.ps1'
Write-Host 'or:  docker compose up -d --build   then Ctrl+F5 in the browser'
