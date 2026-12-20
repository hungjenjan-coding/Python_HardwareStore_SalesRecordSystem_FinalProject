# ============================================================
# scripts\update.ps1 - the real work of update.bat.  Do not double-click this file;
# double-click update.bat (next to main.py) instead.
#
# What it does:
#   1. downloads the latest program (a ZIP from GitHub) to a temp folder
#   2. deletes the old "previous" folder
#   3. moves EVERYTHING in the program folder into "previous"
#      (so "previous" is a full copy of the version before this update)
#   4. puts the new version in the program folder
#   5. copies the user's own data back from "previous": the whole "local" folder
#        (shop.db, backup\, local_config.json - anything the user owns lives there)
#   6. runs pip install -r requirements.txt
# If anything fails in steps 3-5, the old version is put back.
#
# macOS counterpart: scripts/update.command (same steps; keep the two in sync).
#
# Keep this file pure ASCII (English only), same reason as start.bat:
# Windows PowerShell 5.1 reads a script without BOM in the system code page.
#
# Test switches (not used by normal double-click):
#   -ZipPath <file>  use a local zip instead of downloading
#   -ZipUrl <url>    download from this address instead of GitHub
#   -Yes             do not ask for confirmation
#   -NoPause         do not wait for Enter at the end
#   -SkipPip         do not run pip
#   -AllowNoDb       do not ask when local\shop.db is missing
# ============================================================
param(
    [Parameter(Mandatory = $true)][string]$AppDir,
    [string]$ZipUrl = 'https://github.com/hungjenjan-coding/Python_HardwareStore_SalesRecordSystem_FinalProject/archive/refs/heads/main.zip',
    [string]$ZipPath = '',
    [switch]$Yes,
    [switch]$NoPause,
    [switch]$SkipPip,
    [switch]$AllowNoDb
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # PowerShell's own progress bars (Expand-Archive...) are very slow

# Folders in the program folder that belong to the user, not to the program.
# They are copied back from "previous" after the new version is in place.
# New user data files must be put inside "local" so nothing here has to change.
$KeepDirs = @('local')

function Format-Mb([long]$Bytes) {
    '{0:N1}' -f ($Bytes / 1MB)
}

# One line that is redrawn in place (`r = back to the start of the line).
# $Total is -1 when the server does not say how big the file is (GitHub often does not).
function Show-DownloadProgress([long]$Done, [long]$Total) {
    if ($Total -gt 0) {
        $pct = [int][Math]::Min(100, [Math]::Floor(100.0 * $Done / $Total))
        $filled = [int][Math]::Floor($pct * 30 / 100)
        $bar = ('#' * $filled) + ('-' * (30 - $filled))
        $line = '[{0}] {1,3}%  {2} / {3} MB' -f $bar, $pct, (Format-Mb $Done), (Format-Mb $Total)
    }
    else {
        $line = 'Downloaded {0} MB' -f (Format-Mb $Done)
    }
    Write-Host ("`r" + $line.PadRight(60)) -NoNewline
}

# Invoke-WebRequest cannot show progress without becoming very slow, so read the stream ourselves.
function Save-WithProgress([string]$Url, [string]$OutFile) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $req = [Net.HttpWebRequest]::Create($Url)
    $req.UserAgent = 'HardwareStoreUpdater'
    $req.Timeout = 30000            # ms to get the first answer
    $req.ReadWriteTimeout = 30000   # ms without any data = give up
    $resp = $req.GetResponse()      # follows redirects (GitHub -> codeload)
    try {
        $total = $resp.ContentLength
        $in = $resp.GetResponseStream()
        $out = [IO.File]::Create($OutFile)
        try {
            $buf = New-Object byte[] 65536
            $done = [long]0
            $last = [DateTime]::MinValue
            while (($n = $in.Read($buf, 0, $buf.Length)) -gt 0) {
                $out.Write($buf, 0, $n)
                $done += $n
                if (([DateTime]::Now - $last).TotalMilliseconds -ge 100) {
                    Show-DownloadProgress $done $total
                    $last = [DateTime]::Now
                }
            }
            Show-DownloadProgress $done $total
            Write-Host ''
        }
        finally { $out.Close() }
    }
    finally { $resp.Close() }
}

function Wait-End {
    if (-not $NoPause) { Read-Host 'Press Enter to close this window' | Out-Null }
}

function Stop-With([string]$Message, [int]$Code = 1) {
    Write-Host ''
    Write-Host $Message -ForegroundColor Red
    Wait-End
    exit $Code
}

# ---------- 0. checks ----------
$AppDir = (Resolve-Path -LiteralPath $AppDir).Path.TrimEnd('\')
if (-not (Test-Path -LiteralPath (Join-Path $AppDir 'main.py'))) {
    Stop-With "main.py was not found in $AppDir. update.bat must stay in the program folder."
}

if (-not $Yes) {
    Write-Host 'This replaces the program with the latest version.'
    Write-Host 'Your data (the "local" folder: shop.db, backups, settings) is kept.'
    Write-Host 'The current version is saved in the "previous" folder.'
    $answer = Read-Host 'Continue? (Y/N)'
    if ($answer -notmatch '^[Yy]') {
        Write-Host 'Cancelled. Nothing was changed.'
        Wait-End
        exit 0
    }
}

# If the program is still open it holds shop.db, and the files cannot be moved.
$dbPath = Join-Path $AppDir 'local\shop.db'
if (Test-Path -LiteralPath $dbPath) {
    try {
        $fs = [IO.File]::Open($dbPath, 'Open', 'ReadWrite', 'None')
        $fs.Close()
    }
    catch {
        Stop-With 'shop.db is in use. Please close the program first, then run update.bat again.'
    }
}
elseif (-not $AllowNoDb) {
    # The data must be in local\shop.db. If it is somewhere else, the update would leave the new
    # version with an EMPTY database (the old one stays in "previous" until the next update).
    Write-Host ''
    Write-Host 'WARNING: local\shop.db was not found.' -ForegroundColor Yellow
    Write-Host 'If you have used the program on this computer, your data is somewhere else,'
    Write-Host 'and after the update the program will start with an EMPTY database.'
    Write-Host 'If you have never opened the program here, it is safe to continue.'
    $answer = Read-Host 'Continue anyway? (Y/N)'
    if ($answer -notmatch '^[Yy]') {
        Write-Host 'Cancelled. Nothing was changed.'
        Wait-End
        exit 0
    }
}

# ---------- main ----------
$work = Join-Path ([IO.Path]::GetTempPath()) ('hw_update_' + [guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $work | Out-Null

    # ---------- 1. download and unzip into the temp folder ----------
    $zip = Join-Path $work 'src.zip'
    if ($ZipPath) {
        Write-Host "Using local file $ZipPath"
        Copy-Item -LiteralPath $ZipPath -Destination $zip
    }
    else {
        Write-Host 'Downloading the latest version...'
        try { Save-WithProgress $ZipUrl $zip }
        catch { throw ('Download failed. Check the internet connection and try again. (' + $_.Exception.Message + ')') }
    }

    Write-Host 'Unpacking...'
    $extract = Join-Path $work 'x'
    Expand-Archive -LiteralPath $zip -DestinationPath $extract -Force

    # The zip holds one top folder (<repo>-main); the program is in its HardwareStoreSalesSystem subfolder.
    $src = $null
    foreach ($d in Get-ChildItem -LiteralPath $extract -Directory) {
        $candidate = Join-Path $d.FullName 'HardwareStoreSalesSystem'
        if (Test-Path -LiteralPath (Join-Path $candidate 'main.py')) { $src = $candidate; break }
    }
    if (-not $src) { throw 'The downloaded file does not look like this program (main.py not found).' }

    # If the new version had no updater, the user could never update again. Refuse.
    foreach ($must in 'update.bat', 'scripts\update.ps1') {
        if (-not (Test-Path -LiteralPath (Join-Path $src $must))) {
            throw "The new version has no $must, so updating would remove the updater. Nothing was changed."
        }
    }

    # ---------- 2-5. swap the versions ----------
    $prev = Join-Path $AppDir 'previous'
    if (Test-Path -LiteralPath $prev) { Remove-Item -LiteralPath $prev -Recurse -Force }
    New-Item -ItemType Directory -Path $prev | Out-Null

    $phase = 'move'
    try {
        Write-Host 'Saving the current version to "previous"...'
        foreach ($item in Get-ChildItem -LiteralPath $AppDir -Force) {
            if ($item.Name -eq 'previous') { continue }
            Move-Item -LiteralPath $item.FullName -Destination $prev
        }

        Write-Host 'Installing the new version...'
        $phase = 'copy'
        foreach ($item in Get-ChildItem -LiteralPath $src -Force) {
            Copy-Item -LiteralPath $item.FullName -Destination $AppDir -Recurse -Force
        }

        Write-Host 'Restoring your data...'
        foreach ($rel in $KeepDirs) {
            $from = Join-Path $prev $rel
            if (Test-Path -LiteralPath $from) {
                $to = Join-Path $AppDir $rel
                New-Item -ItemType Directory -Force -Path $to | Out-Null
                foreach ($item in Get-ChildItem -LiteralPath $from -Force) {
                    Copy-Item -LiteralPath $item.FullName -Destination $to -Recurse -Force
                }
            }
        }
    }
    catch {
        Write-Host 'Update failed. Putting the old version back...' -ForegroundColor Yellow
        if ($phase -eq 'copy') {
            # every original item is already inside "previous"; clear out the half-installed new files
            foreach ($item in Get-ChildItem -LiteralPath $AppDir -Force) {
                if ($item.Name -ne 'previous') { Remove-Item -LiteralPath $item.FullName -Recurse -Force }
            }
        }
        foreach ($item in Get-ChildItem -LiteralPath $prev -Force) {
            Move-Item -LiteralPath $item.FullName -Destination $AppDir
        }
        Remove-Item -LiteralPath $prev -Recurse -Force
        throw
    }

    Write-Host 'Program files updated.' -ForegroundColor Green

    # ---------- 6. packages ----------
    if (-not $SkipPip) {
        $req = Join-Path $AppDir 'requirements.txt'
        $py = $null
        $ErrorActionPreference = 'Continue'   # native commands write to stderr; do not treat that as an error
        if (Get-Command py -ErrorAction SilentlyContinue) {
            & py -3 --version *> $null
            if ($LASTEXITCODE -eq 0) { $py = @('py', '-3') }
        }
        if (-not $py -and (Get-Command python -ErrorAction SilentlyContinue)) {
            & python --version *> $null
            if ($LASTEXITCODE -eq 0) { $py = @('python') }
        }
        if ($py) {
            Write-Host 'Checking packages...'
            $pipArgs = @()
            if ($py.Count -gt 1) { $pipArgs += $py[1..($py.Count - 1)] }
            $pipArgs += @('-m', 'pip', 'install', '-r', $req)
            & $py[0] @pipArgs
            if ($LASTEXITCODE -ne 0) {
                Write-Host 'Package install failed. Check the internet connection, then double-click setup.bat.' -ForegroundColor Yellow
            }
        }
        else {
            Write-Host 'Python was not found. Please double-click setup.bat.' -ForegroundColor Yellow
        }
        $ErrorActionPreference = 'Stop'
    }

    Write-Host ''
    Write-Host 'Update complete. Double-click start.bat to open the program.' -ForegroundColor Green
    Write-Host 'The old version is in the "previous" folder (it is replaced at the next update).'
    Wait-End
}
catch {
    Stop-With ("Update did not finish: " + $_.Exception.Message)
}
finally {
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue }
}
