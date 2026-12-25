# Arranca la aplicación con --comprobar-arranque y termina con error si algo falla.
param([Parameter(Mandatory)][string]$Ejecutable, [int]$Segundos = 90)
$ErrorActionPreference = 'Stop'

# Sin las rutas de Python, Node ni los programas externos del equipo.
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
$registro = Join-Path $env:LOCALAPPDATA 'TubosAlCompas\tubos.log'

$proceso = Start-Process (Resolve-Path $Ejecutable) '--comprobar-arranque' -PassThru
# Sin leerlo antes de que termine, PowerShell 5.1 pierde el código de salida.
$null = $proceso.Handle
$aTiempo = $proceso.WaitForExit($Segundos * 1000)
if (-not $aTiempo) { & taskkill.exe /T /F /PID $proceso.Id | Out-Null }
if (Test-Path $registro) { Get-Content $registro -Encoding UTF8 }
if (-not $aTiempo) { throw "No ha terminado en $Segundos segundos." }
if ($proceso.ExitCode -ne 0) { throw "Ha terminado con el código $($proceso.ExitCode)." }
Write-Host 'Arranque correcto.'
