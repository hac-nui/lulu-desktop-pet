param([string]$PetsRoot = '')

$ErrorActionPreference = 'Stop'

function Get-LuluHash([string]$Path) {
    $algorithm = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($Path)
    try {
        [Convert]::ToBase64String($algorithm.ComputeHash($stream))
    } finally {
        $stream.Dispose()
        $algorithm.Dispose()
    }
}

try {
    $source = Join-Path (Split-Path -Parent $PSScriptRoot) 'assets\codex\lulu'
    $manifestPath = Join-Path $source 'pet.json'
    $spritePath = Join-Path $source 'spritesheet.webp'
    $manifest = [IO.File]::ReadAllText($manifestPath, [Text.Encoding]::UTF8) | ConvertFrom-Json
    if ($manifest.id -ne 'lulu' -or $manifest.spritesheetPath -ne 'spritesheet.webp') {
        throw 'The Lulu package manifest is invalid.'
    }
    $spriteBytes = [IO.File]::ReadAllBytes($spritePath)
    if ($spriteBytes.Length -lt 12 -or
        [Text.Encoding]::ASCII.GetString($spriteBytes, 0, 4) -ne 'RIFF' -or
        [Text.Encoding]::ASCII.GetString($spriteBytes, 8, 4) -ne 'WEBP') {
        throw 'The Lulu sprite sheet is not a WebP file.'
    }
    if (-not $PetsRoot) {
        $codexDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE '.codex' }
        $PetsRoot = Join-Path $codexDir 'pets'
    }
    $PetsRoot = [IO.Path]::GetFullPath($PetsRoot)
    $destination = Join-Path $PetsRoot 'lulu'
    if (Test-Path -LiteralPath $destination) {
        $item = Get-Item -LiteralPath $destination -Force
        if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'The destination must be a regular directory, not a file or link.'
        }
    }
    $files = @('pet.json', 'spritesheet.webp')
    $changed = @($files | Where-Object {
        $target = Join-Path $destination $_
        -not (Test-Path -LiteralPath $target -PathType Leaf) -or
            (Get-LuluHash $target) -ne (Get-LuluHash (Join-Path $source $_))
    })
    if ($changed.Count -eq 0) {
        Write-Output "Lulu is already installed: $destination"
        exit 0
    }
    $existing = @($files | Where-Object { Test-Path -LiteralPath (Join-Path $destination $_) })
    if ($existing.Count -gt 0) {
        $backupName = 'lulu-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N')
        $backup = Join-Path (Join-Path (Split-Path -Parent $PetsRoot) 'pet-backups') $backupName
        New-Item -ItemType Directory -Path $backup | Out-Null
        foreach ($name in $existing) {
            Copy-Item -LiteralPath (Join-Path $destination $name) -Destination (Join-Path $backup $name)
        }
        Write-Output "Previous Lulu files backed up: $backup"
    }
    New-Item -ItemType Directory -Path $destination -Force | Out-Null
    foreach ($name in $changed) {
        Copy-Item -LiteralPath (Join-Path $source $name) -Destination (Join-Path $destination $name) -Force
        if ((Get-LuluHash (Join-Path $source $name)) -ne
            (Get-LuluHash (Join-Path $destination $name))) {
            throw "Verification failed for $name."
        }
    }
    Write-Output "Lulu installed: $destination"
    Write-Output 'Open Codex > Settings > Pets > Refresh, then select Lulu.'
} catch {
    Write-Error ("Lulu installation failed: " + $_.Exception.Message)
    exit 1
}
