# ReelCraft installer for Windows.
# Run from the ReelCraft folder:  powershell -ExecutionPolicy Bypass -File setup\install.ps1
# Safe to run again: it only installs what is missing. It never signs in to anything for you.

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$HomeDir = [Environment]::GetFolderPath('UserProfile')
function Step($t) { Write-Host "`n== $t" -ForegroundColor Cyan }
function Ok($t) { Write-Host "   OK  $t" -ForegroundColor Green }
function Warn($t) { Write-Host "   !!  $t" -ForegroundColor Yellow }
function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
$todo = @()

Step 'Checking the tools ReelCraft needs'
if (-not (Have python)) { throw 'Python 3.11-3.13 is not installed. Install it from python.org (tick "Add python.exe to PATH"), then run this again.' }
$pyver = (python -c "import sys;print('%d.%d'%sys.version_info[:2])").Trim()
if ([version]$pyver -lt [version]'3.11') { throw "Python $pyver is too old: install Python 3.11, 3.12 or 3.13." }
Ok "Python $pyver"
if (-not (Have git)) { throw 'Git is not installed. Install it from git-scm.com, then run this again.' }
Ok 'Git'
if (-not (Have node)) { Warn 'Node.js is missing: the Antigravity side panel needs it (nodejs.org, LTS). The main app works without it.'; $todo += 'Install Node.js, then run setup\install.ps1 again for the side panel.' } else { Ok "Node.js $(node --version)" }
if (-not (Have ffmpeg)) {
  if (Have winget) {
    Write-Host '   Installing FFmpeg with winget...'
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements | Out-Null
    Warn 'FFmpeg installed. Close and reopen the terminal (or Antigravity) so it is found.'
  } else { Warn 'FFmpeg is missing. Install it (winget install Gyan.FFmpeg) and reopen the terminal.'; $todo += 'Install FFmpeg.' }
} else { Ok 'FFmpeg' }
$agy = (Get-Command agy -ErrorAction SilentlyContinue).Source
if (-not $agy) { foreach ($c in @("$HomeDir\AppData\Local\agy\bin\agy.exe", "$HomeDir\.local\bin\agy.exe")) { if (Test-Path $c) { $agy = $c } } }
if ($agy) { Ok "Antigravity CLI (agy): $agy" } else { Warn 'The Antigravity CLI (agy) is not installed. ReelCraft writes every script with it.'; $todo += 'Install the Antigravity CLI (agy), see INSTALL.md step 2.' }

Step 'Installing Python packages (a few minutes the first time)'
python -m pip install --upgrade pip --quiet
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu --quiet
python -m pip install -r (Join-Path $Root 'requirements.txt') --quiet
python -m playwright install chromium
Ok 'Python packages and Chromium'

Step 'Getting the free animation libraries'
$skills = Join-Path $HomeDir 'claude-animation-skills'
if (-not (Test-Path $skills)) { git clone --depth 1 https://github.com/artemnovitckii/claude-animation-skills $skills }
Ok "Quick styles: $skills"
$plugins = Join-Path $HomeDir '.gemini\config\plugins'
$plugin = Join-Path $plugins 'antigravity-animation-skill'
New-Item -ItemType Directory -Force $plugins | Out-Null
if (-not (Test-Path $plugin)) { git clone --depth 1 https://github.com/omnieditxstudio-IT/antigravity-animation-skill $plugin }
Ok "Animation plugin: $plugin"
python (Join-Path $Root 'setup\patch_plugin.py')

Step 'Getting the free offline voice (Kokoro-82M, about 330 MB, once)'
$separate = Join-Path $HomeDir '.gemini\antigravity\scratch\yt-animation-studio'
$studio = if (Test-Path (Join-Path $separate 'app_server.py')) { $separate } else { Join-Path $Root 'studio' }
$models = Join-Path $studio '.models\kokoro'
New-Item -ItemType Directory -Force $models | Out-Null
$base = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
foreach ($f in @('kokoro-v1.0.onnx', 'voices-v1.0.bin')) {
  $dest = Join-Path $models $f
  if (-not (Test-Path $dest) -or (Get-Item $dest).Length -lt 1000000) {
    Write-Host "   Downloading $f..."
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest "$base/$f" -OutFile $dest
  }
}
Ok "Voice model: $models"

if (Have node) {
  Step 'Setting up the Antigravity side panel'
  Push-Location (Join-Path $Root 'mcp-app')
  npm install --no-audit --no-fund --loglevel=error
  if (-not (Test-Path 'dist\server\server.js')) { npm run build }
  Pop-Location
  $panel = Join-Path $plugins 'reelcraft'
  New-Item -ItemType Directory -Force $panel | Out-Null
  Copy-Item (Join-Path $Root 'setup\antigravity-plugin\*') $panel -Recurse -Force
  $server = Join-Path $Root 'mcp-app\dist\server\server.js'
  @{ mcpServers = @{ studio = @{ command = 'node'; args = @($server) } } } | ConvertTo-Json -Depth 5 |
    Set-Content -Encoding utf8 (Join-Path $panel 'mcp_config.json')
  if ($agy) { try { & $agy plugin enable reelcraft 2>$null | Out-Null } catch {} }
  Ok "Side panel plugin: $panel (restart Antigravity to see it)"
}

Step 'Adding a ReelCraft shortcut to the Desktop'
$pyw = Join-Path (Split-Path (Get-Command python).Source) 'pythonw.exe'
if (-not (Test-Path $pyw)) { $pyw = (Get-Command python).Source }
$desk = [Environment]::GetFolderPath('Desktop')
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path $desk 'ReelCraft.lnk'))
$lnk.TargetPath = $pyw
$lnk.Arguments = '"' + (Join-Path $Root 'ReelCraft.pyw') + '"'
$lnk.WorkingDirectory = $Root
$lnk.IconLocation = (Join-Path $Root 'icon.ico')
$lnk.Save()
Ok 'Desktop shortcut: ReelCraft'

Step 'Done'
if ($todo.Count) { Write-Host 'Still to do:' -ForegroundColor Yellow; $todo | ForEach-Object { Write-Host "  - $_" } }
Write-Host @"
Next (you do these yourself, they use YOUR accounts):
  1. Sign in to Antigravity on this PC:   agy login
     ReelCraft uses your Antigravity quota for ideas and scripts. Check it any time with:  agy usage
  2. Open ReelCraft from the Desktop shortcut.
  3. For weekly uploads, sign in to YouTube Studio and Facebook in Chrome yourself.
"@
