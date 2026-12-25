# Crea el MSI en build\TubosAlCompas.msi. Antes hay que ejecutar compilar.ps1.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)

function Invoke-Paso($titulo, [scriptblock]$orden) {
    Write-Host "== $titulo"
    & $orden
    if ($LASTEXITCODE -ne 0) { throw "Ha fallado el paso «$titulo». Revisa el mensaje anterior." }
}

# No se cambia sin revisar su licencia: desde la 6 hay una cuota de mantenimiento.
$version = '5.0.2'
$wix = "build\wix-$version\wix.exe"
$paquete = 'build\paquete\TubosAlCompas'
$msi = 'build\TubosAlCompas.msi'

if (-not (Test-Path "$paquete\TubosAlCompas.exe")) { throw 'Falta el paquete. Ejecuta antes instalador\compilar.ps1.' }
if (-not (Test-Path $wix)) {
    if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
        throw 'Falta .NET. Instálalo con «winget install Microsoft.DotNet.SDK.8», abre otra terminal y repite.'
    }
    Invoke-Paso "Descargar WiX $version" { dotnet tool install wix --version $version --tool-path "build\wix-$version" }
}
# WiX 5 está hecho para .NET 6, que puede no estar.
$env:DOTNET_ROLL_FORWARD = 'Major'
$aplicacion = uv run python -c 'import tubos; print(tubos.__version__)'
if ($LASTEXITCODE -ne 0) { throw 'No se ha podido leer la versión de la aplicación.' }

Invoke-Paso "Crear el MSI de la versión $aplicacion" {
    & $wix build instalador\Package.wxs -arch x64 -pdbtype none -d "Version=$aplicacion" -d "Paquete=$(Resolve-Path $paquete)" -o $msi
}
Write-Host ('MSI en {0}, {1:N0} MB' -f $msi, ((Get-Item $msi).Length / 1MB))
