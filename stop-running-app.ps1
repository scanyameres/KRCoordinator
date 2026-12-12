# Stops a KRCoordinator that is still running from THIS folder, so start.bat
# can start it fresh. Called by start.bat; it can also be run on its own.
#
# Safety rules (an earlier version closed windows by title and could hit the
# browser and Windows itself):
#   1. Only look at the two app ports: 5173 (interface) and 8000 (API).
#   2. The process listening there must be node.exe or python.exe AND its
#      command line must contain this folder. Anything else is left alone.
#   3. From there, walk up to the window that started it, but only through
#      the app's own programs (see Test-AppProcess). The walk stops at
#      anything else, such as Explorer, a terminal or a code editor.
#   4. Stop that top process and the programs it started (taskkill /T).

$folder = $PSScriptRoot   # the folder this script is in
$ports = 5173, 8000
function Get-Proc($id) {
    Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
}

# Is this one of the programs start.bat starts for the app? Each kind must
# also show the app's own command, so a code editor or a coding assistant
# (often node.exe or python.exe too) never matches.
function Test-AppProcess($p) {
    if ($null -eq $p -or -not $p.CommandLine) { return $false }
    $cmd = $p.CommandLine
    switch ($p.Name) {
        'python.exe'  { return $cmd.Contains($folder) }                 # the API
        'uvicorn.exe' { return $cmd.Contains($folder) }                 # the API starter
        'uv.exe'      { return $cmd.Contains('uvicorn app.api:app') }   # "uv run uvicorn ..."
        'node.exe'    { return $cmd.Contains($folder) -or
                               ($cmd.Contains('npm-cli.js') -and $cmd.Contains('run dev')) }
        'cmd.exe'     { return $cmd.Contains('npm run dev') -or
                               $cmd.Contains('uvicorn app.api:app') -or
                               $cmd.TrimEnd().EndsWith('/c vite') }     # npm's helper
    }
    return $false
}

$listeners = Get-NetTCPConnection -State Listen -LocalPort $ports -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique

foreach ($id in $listeners) {
    $p = Get-Proc $id
    # Rule 2: only our own interface or API.
    if ($null -eq $p -or $p.Name -notin 'node.exe', 'python.exe') { continue }
    if (-not $p.CommandLine -or -not $p.CommandLine.Contains($folder)) { continue }

    # Rule 3: walk up through the app's own programs only.
    $top = $p
    while ($true) {
        $parent = Get-Proc $top.ParentProcessId
        if (-not (Test-AppProcess $parent)) { break }
        $top = $parent
    }

    # Rule 4: stop it and what it started.
    Write-Host "Stopping the earlier copy: $($top.Name) (PID $($top.ProcessId))"
    taskkill /PID $top.ProcessId /T /F | Out-Null
}
