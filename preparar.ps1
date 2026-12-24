# Prepara el equipo de desarrollo en Windows. Se puede repetir sin problema.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location $PSScriptRoot

function Test-Programa($nombre, $paquete) {
    if (-not (Get-Command $nombre -ErrorAction SilentlyContinue)) {
        throw "Falta $nombre. Instálalo con «winget install $paquete», abre otra terminal y repite."
    }
}

function Invoke-Paso($titulo, [scriptblock]$orden) {
    Write-Host "== $titulo"
    & $orden
    if ($LASTEXITCODE -ne 0) { throw "Ha fallado el paso «$titulo». Revisa el mensaje anterior." }
}

function Install-Externo($programa) {
    $destino = Join-Path $PSScriptRoot "externos\$($programa.nombre)"
    $marca = Join-Path $destino '.sha256'
    if ((Test-Path $marca) -and ((Get-Content $marca -Raw).Trim() -eq $programa.sha256)) {
        Write-Host "== $($programa.nombre) $($programa.version) ya está descargado"
        return
    }
    Write-Host "== Descargar $($programa.nombre) $($programa.version)"
    $temporal = Join-Path ([IO.Path]::GetTempPath()) "tubos-$([guid]::NewGuid())"
    New-Item -ItemType Directory $temporal | Out-Null
    try {
        $zip = Join-Path $temporal 'descarga.zip'
        Invoke-WebRequest $programa.url -OutFile $zip -UseBasicParsing
        $suma = (Get-FileHash $zip -Algorithm SHA256).Hash
        if ($suma -ne $programa.sha256) {
            throw "El SHA-256 de $($programa.nombre) no coincide: se esperaba $($programa.sha256) y es $suma. No se ha instalado."
        }
        $contenido = Join-Path $temporal 'contenido'
        Expand-Archive $zip $contenido
        if (Test-Path $destino) { Remove-Item $destino -Recurse -Force }
        New-Item -ItemType Directory $destino -Force | Out-Null
        foreach ($nombre in $programa.archivos) {
            $archivo = Get-ChildItem $contenido -Recurse -File -Filter $nombre | Select-Object -First 1
            if (-not $archivo) { throw "La descarga de $($programa.nombre) no contiene $nombre." }
            Copy-Item $archivo.FullName $destino
        }
        # La marca se escribe al final: si algo falla antes, se vuelve a descargar.
        Set-Content $marca $programa.sha256
    }
    finally {
        Remove-Item $temporal -Recurse -Force
    }
}

Test-Programa 'uv' 'astral-sh.uv'
Test-Programa 'npm.cmd' 'OpenJS.NodeJS.LTS'

$externos = Get-Content 'herramientas\externas.json' -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($programa in $externos) { Install-Externo $programa }

Invoke-Paso 'Instalar Python y sus dependencias' { uv sync --locked }
Invoke-Paso 'Instalar las dependencias de la interfaz' { npm.cmd --prefix frontend ci }
Invoke-Paso 'Compilar la interfaz' { npm.cmd --prefix frontend run build }

Write-Host ''
Write-Host 'Todo listo. Abre la aplicación con: uv run tubos'
