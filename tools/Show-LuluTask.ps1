# Forward Codex JSONL unchanged. Send only phase names to the running local pet.
[CmdletBinding()]
param([Parameter(ValueFromPipeline)] [AllowEmptyString()] [string] $EventLine)

begin {
    $profilePath = Join-Path $env:LOCALAPPDATA 'LuluPet-Motion-Preview'
    $inbox = Join-Path $profilePath 'task-events'
    $sessionId = [Guid]::NewGuid().ToString('N')
    $counter = [ref]0
    $lastPhase = ''
    $lastSignalMs = 0L
    $turnPending = $false
    function Write-LuluPhase([string] $phaseName) {
        if (-not [IO.Directory]::Exists($inbox)) { return }
        $nowMs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
        $counter.Value++
        $name = '{0:D13}-{1}-{2:D8}-{3}.evt' -f $nowMs, $sessionId, $counter.Value, $phaseName
        try {
            # An exclusive read succeeds only when the desktop app has no open instance lock.
            $lockFile = Join-Path $profilePath 'run.lock'
            if (-not [IO.File]::Exists($lockFile)) { return }
            try {
                $probe = [IO.File]::Open($lockFile, 'Open', 'Read', 'None')
                $probe.Dispose()
                return
            } catch [System.IO.IOException] { }
            $marker = [IO.File]::Open((Join-Path $inbox $name), 'CreateNew', 'Write', 'Read')
            $marker.Dispose()
        } catch [System.IO.IOException] { }
        catch [System.UnauthorizedAccessException] { }
    }
}
process {
    $phase = $null
    try {
        $item = ConvertFrom-Json -InputObject $EventLine -ErrorAction Stop
        switch ($item.type) {
            'turn.started'   { $phase = 'thinking' }
            'turn.completed' { $phase = 'done' }
            'turn.failed'    { $phase = 'failed' }
            'item.started'   {
                $phase = if ($item.item.type -eq 'agent_message') { 'talking' } else { 'thinking' }
            }
            'item.completed' { if ($item.item.type -eq 'agent_message') { $phase = 'talking' } }
            'item.updated'   { if ($item.item.type -eq 'agent_message') { $phase = 'talking' } }
        }
    } catch { }
    if ($phase) {
        $turnPending = $phase -in 'thinking','talking'
        $nowMs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
        if ($lastPhase -ne $phase -or $nowMs - $lastSignalMs -gt 30000) {
            Write-LuluPhase $phase
            $lastPhase = $phase
            $lastSignalMs = $nowMs
        }
    }
    $EventLine
}
end {
    if ($turnPending) { Write-LuluPhase 'failed' }
}
