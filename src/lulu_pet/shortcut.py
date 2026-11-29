"""Create a user-requested shortcut without overwriting unrelated links."""

import base64
import json
import os
from pathlib import Path
import subprocess
import sys


SCRIPT = r'''
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$shell = New-Object -ComObject WScript.Shell
$folder = $env:LULU_LINK_FOLDER
if (!$folder) { $folder = $shell.SpecialFolders.Item('Desktop') }
$target = $env:LULU_LINK_TARGET
$index = 1
while ($true) {
    $name = if ($index -eq 1) { 'Lulu.lnk' } else { "Lulu-$index.lnk" }
    $path = Join-Path $folder $name
    if (!(Test-Path -LiteralPath $path)) { break }
    $matches = $false
    try {
        $old = $shell.CreateShortcut($path)
        $matches = ($old.TargetPath -eq $target -and !$old.Arguments)
    } catch { $matches = $false }
    if ($matches) {
        @{path=$path; created=$false} | ConvertTo-Json -Compress
        exit 0
    }
    $index++
    if ($index -gt 100) { throw 'Too many existing Lulu shortcuts' }
}
$temp = Join-Path $folder (([guid]::NewGuid().ToString()) + '.lnk')
try {
    $link = $shell.CreateShortcut($temp)
    $link.TargetPath = $target
    $link.WorkingDirectory = [IO.Path]::GetDirectoryName($target)
    $link.Description = 'Lulu desktop companion'
    $link.Save()
    [IO.File]::Move($temp, $path)
} finally {
    if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp }
}
@{path=$path; created=$true} | ConvertTo-Json -Compress
'''


def create_shortcut(target: Path | None = None, folder: Path | None = None) -> Path:
    if target is None:
        target = Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2] / "Start-Lulu.cmd"
    target = target.resolve(strict=True)
    environment = os.environ.copy()
    environment["LULU_LINK_TARGET"] = str(target)
    environment["LULU_LINK_FOLDER"] = str(folder.resolve(strict=True)) if folder else ""
    command = base64.b64encode(SCRIPT.encode("utf-16-le")).decode("ascii")
    powershell = Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        result = subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
                                env=environment, capture_output=True, timeout=20,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired as error:
        raise OSError("Windows shortcut creation timed out") from error
    if result.returncode:
        raise OSError("Windows could not create the desktop shortcut")
    data = json.loads(result.stdout.decode("utf-8-sig"))
    return Path(data["path"])
