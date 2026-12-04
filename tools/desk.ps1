$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = "C:\Users\zachw\AppData\Local\Python\pythoncore-3.14-64\python.exe"
if (-not (Test-Path $py)) {
    $py = (Get-Command python -ErrorAction Stop).Source
}
& $py "$root\tools\desk.py" @args
exit $LASTEXITCODE
