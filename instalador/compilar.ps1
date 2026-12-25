# Crea el paquete en build\paquete\TubosAlCompas. Antes hay que ejecutar preparar.ps1.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)

function Invoke-Paso($titulo, [scriptblock]$orden) {
    Write-Host "== $titulo"
    & $orden
    if ($LASTEXITCODE -ne 0) { throw "Ha fallado el paso «$titulo». Revisa el mensaje anterior." }
}

$paquete = 'build\paquete\TubosAlCompas'

Invoke-Paso 'Compilar la interfaz' { npm.cmd --prefix frontend run build }
Invoke-Paso 'Crear el paquete' {
    uv run pyinstaller instalador/tubos.spec --noconfirm --log-level WARN --distpath build/paquete --workpath build/pyinstaller
}
Invoke-Paso 'Reunir las licencias' { uv run python instalador/licencias.py "$paquete\licencias" }

$tamano = (Get-ChildItem $paquete -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
Write-Host ("Paquete en {0}, {1:N0} MB" -f $paquete, $tamano)
