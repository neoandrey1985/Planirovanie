# Update the Windows Dropbox clone of Planirovanie to origin/main
# and rebuild the stack so a browser can open http://127.0.0.1:8080/
#
# Run from any folder:
#   powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\Dropbox\Planirovanie\scripts\update_windows.ps1"
#
# Steps:
#   1. Find %USERPROFILE%\Dropbox\Planirovanie
#   2. Make that clone identical to origin/main (docs, video, frontend)
#   3. Stop a stack previously started WITH docker-compose.host.yml
#   4. Build and start ONLY docker-compose.yml, which publishes port 8080
#   5. Wait until the page APP_VERSION matches frontend\index.html
#   6. Wait until /api/health answers. nginx serves the page before Java is up.
#
# Never pass docker-compose.host.yml to "up" on Windows. Docker Desktop does
# not expose that host-network port to the Windows browser, so
# http://localhost:8080/ stays unreachable.
#
# Does not delete the database (no "down -v") and does not change .env.
# Windows PowerShell 5.1 or newer. Docker Desktop must already be Running.
# ASCII-only so PowerShell 5.1 parses the file with or without a UTF-8 BOM.

$ErrorActionPreference = 'Stop'
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
  $PSNativeCommandUseErrorActionPreference = $false
}
$ExpectedWaitMin = 5

function Say([string]$Message) {
  Write-Host $Message
}

function Fail([string]$Message) {
  Write-Host ''
  Write-Host "ERROR: $Message" -ForegroundColor Red
  exit 1
}

function Find-Repo {
  $candidates = @()
  if ($env:PLANIROVANIE_ROOT) { $candidates += $env:PLANIROVANIE_ROOT }
  $candidates += (Join-Path $env:USERPROFILE 'Dropbox\Planirovanie')
  foreach ($path in $candidates) {
    if (-not $path) { continue }
    $compose = Join-Path $path 'docker-compose.yml'
    $index = Join-Path $path 'frontend\index.html'
    if ((Test-Path -LiteralPath $compose) -and (Test-Path -LiteralPath $index)) {
      return (Resolve-Path -LiteralPath $path).Path
    }
  }
  Fail "Clone not found. Expected $env:USERPROFILE\Dropbox\Planirovanie with docker-compose.yml. Set PLANIROVANIE_ROOT to the folder and run again."
}

function Assert-Tool([string]$Name) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    Fail "Command '$Name' was not found. Install it, then open a new PowerShell window."
  }
}

function Invoke-Compose([string[]]$ComposeArgs) {
  & docker compose --project-directory $script:RepoRoot -f (Join-Path $script:RepoRoot 'docker-compose.yml') @ComposeArgs
  if ($LASTEXITCODE -ne 0) {
    Fail "docker compose $($ComposeArgs -join ' ') exited with code $LASTEXITCODE"
  }
}

function Read-AppVersion([string]$IndexPath) {
  $raw = Get-Content -LiteralPath $IndexPath -Raw -Encoding UTF8
  if ($raw -match "APP_VERSION='([^']+)'") { return $Matches[1] }
  return $null
}

function Invoke-CurlQuiet([string[]]$CurlArgs) {
  # Windows PowerShell 5.1 turns curl stderr into a terminating error while
  # ErrorActionPreference is Stop, and 2>$null does not stop that. A 502
  # while Java is still starting must not abort the wait.
  $previous = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    $output = & curl.exe @CurlArgs 2>&1
  } catch {
    $output = @()
  } finally {
    $ErrorActionPreference = $previous
  }
  $script:CurlExit = $LASTEXITCODE
  $lines = New-Object System.Collections.Generic.List[string]
  foreach ($item in @($output)) {
    if ($item -is [System.Management.Automation.ErrorRecord]) { continue }
    [void]$lines.Add([string]$item)
  }
  return ($lines -join "`n")
}

function Get-ServedPage {
  $tmp = Join-Path $env:TEMP 'planirovanie-index.html'
  if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
  Invoke-CurlQuiet @('-fsS', '--max-time', '8', '-o', $tmp, 'http://127.0.0.1:8080/') | Out-Null
  if ($script:CurlExit -ne 0) { return $null }
  if (-not (Test-Path -LiteralPath $tmp)) { return $null }
  return (Get-Content -LiteralPath $tmp -Raw -Encoding UTF8)
}

Say '=== Update Planirovanie on Windows ==='
Say 'The stack is started WITHOUT docker-compose.host.yml.'
Say 'On Docker Desktop that override does not publish port 8080 to the browser.'
Say ''

Assert-Tool 'git'
Assert-Tool 'docker'
Assert-Tool 'curl.exe'

Say 'Checking that Docker Desktop is running...'
& docker info *> $null
if ($LASTEXITCODE -ne 0) {
  Fail 'Docker is not responding. Start Docker Desktop, wait until it says Running, then run this script again.'
}

$script:RepoRoot = Find-Repo
Set-Location -LiteralPath $script:RepoRoot
Say "Folder: $script:RepoRoot"
Say ''

Say '--- 1. Sync the clone to origin/main ---'
& git fetch origin
if ($LASTEXITCODE -ne 0) { Fail 'git fetch origin failed. Check the network and GitHub access.' }
& git checkout -f main
if ($LASTEXITCODE -ne 0) { Fail 'Could not switch to branch main.' }
$dirty = & git status --porcelain
if ($dirty) {
  Say 'The clone has local differences. They will be replaced by origin/main.'
  Say '.env is not in git and is kept. The Docker database volume is kept too.'
}
& git reset --hard origin/main
if ($LASTEXITCODE -ne 0) { Fail 'git reset --hard origin/main failed.' }
$head = (& git rev-parse --short HEAD).Trim()
$version = Read-AppVersion (Join-Path $script:RepoRoot 'frontend\index.html')
if (-not $version) { Fail 'APP_VERSION was not found in frontend\index.html.' }
Say "Commit: $head"
Say "Version in source: $version"
Say ''

Say '--- 2. Stop the previous stack ---'
Say 'If containers were started with docker-compose.host.yml, this stops them.'
Say 'Database volumes are not deleted.'
$hostFile = Join-Path $script:RepoRoot 'docker-compose.host.yml'
if (Test-Path -LiteralPath $hostFile) {
  & docker compose --project-directory $script:RepoRoot -f (Join-Path $script:RepoRoot 'docker-compose.yml') -f $hostFile down
  if ($LASTEXITCODE -ne 0) {
    Fail 'Could not stop the stack that was started with docker-compose.host.yml.'
  }
}
Invoke-Compose @('down')
Say ''

Say '--- 3. Build and start (docker-compose.yml only, port 8080) ---'
Say 'The first build after an update can take several minutes.'
Invoke-Compose @('up', '-d', '--build')
Say ''
Invoke-Compose @('ps')
Say ''

Say "--- 4. Wait for http://127.0.0.1:8080/ (up to $ExpectedWaitMin min) ---"
$deadline = (Get-Date).AddMinutes($ExpectedWaitMin)
$served = $null
do {
  Start-Sleep -Seconds 4
  $page = Get-ServedPage
  if ($page -and $page -match "APP_VERSION='([^']+)'") {
    $served = $Matches[1]
    if ($served -eq $version) { break }
  }
  Say ("  version {0} is not served yet, waiting..." -f $version)
} while ((Get-Date) -lt $deadline)

if ($served -ne $version) {
  Say ''
  Say 'Last log lines from api and web:'
  & docker compose --project-directory $script:RepoRoot -f (Join-Path $script:RepoRoot 'docker-compose.yml') logs --tail 40 api web
  Fail "The page did not serve version $version. See: docker compose logs api"
}

Say '--- 5. Wait for http://127.0.0.1:8080/api/health (up to 3 min) ---'
Say 'The page is static and opens before the Java API finishes starting.'
$healthDeadline = (Get-Date).AddMinutes(3)
$health = $null
do {
  $health = Invoke-CurlQuiet @('-fsS', '--max-time', '8', 'http://127.0.0.1:8080/api/health')
  if ($script:CurlExit -eq 0 -and $health) { break }
  $health = $null
  Say '  API is still starting, waiting...'
  Start-Sleep -Seconds 4
} while ((Get-Date) -lt $healthDeadline)

if (-not $health) {
  Say ''
  Say 'Last log lines from api:'
  & docker compose --project-directory $script:RepoRoot -f (Join-Path $script:RepoRoot 'docker-compose.yml') logs --tail 40 api
  Fail 'The page is already the new version and the stack was left running, but /api/health did not answer within 3 minutes. See: docker compose logs api'
}

Say ''
Say '=== Done ==='
Say "Open:     http://127.0.0.1:8080/"
Say "Version:  $served"
Say "Health:   $health"
Say ''
Say 'In the browser press Ctrl+F5 so the old page is not taken from cache.'
Say "The footer must show v$version."
Say 'http://localhost:8080/ is the same site. Do not add docker-compose.host.yml on Windows.'
