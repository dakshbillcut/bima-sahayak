# Activate the project environment.
#   . .\activate.ps1
#
# The Anaconda install on this machine ships its OpenSSL DLLs in Library\bin.
# When python.exe is launched without that directory on PATH the ssl module
# fails to import and every https request dies with "unknown url type: https",
# which looks like a network outage rather than a PATH problem. Prepending the
# directories below is what makes pip, conda and httpx work at all.

$Env:BIMA_ENV = "C:\Users\dc163\.conda\envs\bima"
$env:PATH = "$Env:BIMA_ENV;$Env:BIMA_ENV\Library\bin;$Env:BIMA_ENV\Library\mingw-w64\bin;$Env:BIMA_ENV\Library\usr\bin;$Env:BIMA_ENV\Scripts;$env:PATH"
$env:PYTHONPATH = "$PSScriptRoot\src;$env:PYTHONPATH"

Write-Host "bima env active" -ForegroundColor Green
python --version
