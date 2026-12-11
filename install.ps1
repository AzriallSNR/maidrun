# MAIDRUN installer for Windows.
#
#   irm https://raw.githubusercontent.com/AzriallSNR/maidrun/main/install.ps1 | iex
#
# Downloads the latest MAIDRUN setup (NSIS installer) from GitHub Releases into
# %TEMP%, checks its sha512 against latest.yml, and runs it. The installed app
# updates itself from GitHub Releases.
# https://github.com/AzriallSNR/maidrun  -  MIT (code) / CC BY 4.0 (art), (c) 2026 AzriallSNR

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$repo = 'AzriallSNR/maidrun'
$headers = @{ 'User-Agent' = 'maidrun-install' }

function Get-MaidrunSha512Base64([string]$Path) {
    $sha = [System.Security.Cryptography.SHA512]::Create()
    try {
        $stream = [System.IO.File]::OpenRead($Path)
        try { return [Convert]::ToBase64String($sha.ComputeHash($stream)) }
        finally { $stream.Dispose() }
    }
    finally { $sha.Dispose() }
}

try {
    Write-Host 'MAIDRUN: looking up the latest release...'
    $release = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases/latest" -Headers $headers
    $tag = $release.tag_name
    Write-Host "MAIDRUN: latest release: $tag"

    $setup = $release.assets | Where-Object { $_.name -like '*-setup.exe' } | Select-Object -First 1
    if (-not $setup) { throw "Release $tag has no Windows setup exe." }

    $dest = Join-Path $env:TEMP $setup.name
    Write-Host "MAIDRUN: downloading $($setup.name) to $dest ..."
    $oldProgress = $ProgressPreference
    $ProgressPreference = 'SilentlyContinue'   # much faster downloads in Windows PowerShell 5.1
    try {
        Invoke-WebRequest -Uri $setup.browser_download_url -OutFile $dest -UseBasicParsing -Headers $headers
    }
    finally { $ProgressPreference = $oldProgress }

    # Verify the sha512 checksum published in latest.yml.
    $latest = $release.assets | Where-Object { $_.name -eq 'latest.yml' } | Select-Object -First 1
    $expected = $null
    if ($latest) {
        try {
            $ymlPath = Join-Path $env:TEMP 'maidrun-latest.yml'
            Invoke-WebRequest -Uri $latest.browser_download_url -OutFile $ymlPath -UseBasicParsing -Headers $headers
            $inFile = $false
            foreach ($line in Get-Content -LiteralPath $ymlPath) {
                if ($line -match '^\s*-\s*url:\s*(.+?)\s*$') { $inFile = ($Matches[1] -eq $setup.name) }
                elseif ($inFile -and $line -match '^\s*sha512:\s*(\S+)\s*$') { $expected = $Matches[1]; break }
            }
            Remove-Item -LiteralPath $ymlPath -ErrorAction SilentlyContinue
        }
        catch { $expected = $null }
    }
    if ($expected) {
        $actual = Get-MaidrunSha512Base64 $dest
        if ($actual -ne $expected) {
            Remove-Item -LiteralPath $dest -ErrorAction SilentlyContinue
            throw "Checksum mismatch for $($setup.name); the download may be corrupt. Nothing was installed."
        }
        Write-Host 'MAIDRUN: checksum OK (sha512 matches latest.yml).'
    }
    else {
        Write-Warning 'MAIDRUN: could not verify the download''s sha512 checksum.'
    }

    Write-Host ''
    Write-Host 'MAIDRUN builds are not code-signed, so Windows SmartScreen may show' -ForegroundColor Yellow
    Write-Host '"Windows protected your PC". If it does, click "More info", then "Run anyway".' -ForegroundColor Yellow
    Write-Host ''
    Write-Host 'MAIDRUN: starting the installer...'
    $proc = Start-Process -FilePath $dest -Wait -PassThru
    if ($proc.ExitCode -eq 0) {
        Write-Host "MAIDRUN ${tag}: installer finished. The installed game updates itself from GitHub Releases."
    }
    else {
        Write-Warning "MAIDRUN: the installer exited with code $($proc.ExitCode) (it may have been cancelled)."
    }
    Write-Host "MAIDRUN: the downloaded installer is kept at $dest and can be deleted."
    Write-Host 'MAIDRUN: to uninstall later, use Settings > Apps > Installed apps > MAIDRUN.'
}
catch {
    Write-Host "MAIDRUN: installation failed: $($_.Exception.Message)" -ForegroundColor Red
}
