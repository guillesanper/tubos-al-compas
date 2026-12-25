# Instala el MSI, arranca la aplicación, la desinstala y mira que no queden restos.
# Es para Actions: si ya estuviera instalada en el equipo, la quitaría.
param([string]$Msi = 'build\TubosAlCompas.msi')
$ErrorActionPreference = 'Stop'
$Msi = (Resolve-Path $Msi).Path
$carpeta = Join-Path $env:LOCALAPPDATA 'Programs\TubosAlCompas'
$datos = Join-Path $env:LOCALAPPDATA 'TubosAlCompas'
$acceso = Join-Path ([Environment]::GetFolderPath('Programs')) 'Tubos al compás.lnk'
$clave = 'HKCU:\Software\TubosAlCompas'
$entradas = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'

function Invoke-Msi($opcion) {
    $registro = Join-Path (Split-Path $Msi) "msi$($opcion.Replace('/', '-')).log"
    $proceso = Start-Process msiexec.exe "$opcion `"$Msi`" /qn /norestart /l*v `"$registro`"" -PassThru
    $null = $proceso.Handle
    $aTiempo = $proceso.WaitForExit(180000)
    if (-not $aTiempo) { $proceso.Kill() }
    if (-not $aTiempo -or $proceso.ExitCode -ne 0) {
        Get-Content $registro -Tail 60
        throw "msiexec $opcion ha fallado con el código $($proceso.ExitCode)."
    }
}

function Get-Instaladas {
    # PowerShell 5.1 no sabe contar un solo resultado si no está en una lista.
    $encontradas = @(Get-ItemProperty $entradas -ErrorAction SilentlyContinue | Where-Object DisplayName -eq 'Tubos al compás')
    Write-Host "Aplicaciones instaladas con este nombre: $($encontradas.Count)"
    $encontradas.Count
}

function Assert($condicion, $mensaje) {
    if (-not $condicion) { throw $mensaje }
    Write-Host "Bien: $mensaje"
}

# El octavo valor de la propiedad 15 dice que no hacen falta permisos de administrador.
$instalador = New-Object -ComObject WindowsInstaller.Installer
$resumen = $instalador.GetType().InvokeMember('SummaryInformation', 'GetProperty', $null, $instalador, @($Msi, 0))
$marcas = $resumen.GetType().InvokeMember('Property', 'GetProperty', $null, $resumen, @(15))
Assert ($marcas -band 8) 'El MSI no pide permisos de administrador'
$null = [Runtime.InteropServices.Marshal]::FinalReleaseComObject($resumen)

Invoke-Msi '/i'
Assert (Test-Path "$carpeta\TubosAlCompas.exe") 'La aplicación está en la carpeta del usuario'
Assert (Test-Path "$carpeta\licencias\LEEME.txt") 'Están las licencias'
Assert (Test-Path $acceso) 'El acceso directo está en el menú Inicio'
$destino = (New-Object -ComObject WScript.Shell).CreateShortcut($acceso).TargetPath
Assert ($destino -eq "$carpeta\TubosAlCompas.exe") 'El acceso directo abre la aplicación'
Assert ((Get-Instaladas) -eq 1) 'Aparece una vez en las aplicaciones instaladas'

& "$PSScriptRoot\comprobar.ps1" "$carpeta\TubosAlCompas.exe"
Assert (Test-Path $datos) 'La aplicación ha creado su carpeta de datos'

# El trabajo que no se llegó a guardar no se borra al desinstalar.
$copia = Join-Path $datos 'copias\copia-prueba\copia.json'
New-Item $copia -ItemType File -Force -Value 'trabajo' | Out-Null
Invoke-Msi '/x'
Assert (-not (Test-Path $carpeta)) 'No queda nada en la carpeta del programa'
Assert (-not (Test-Path $acceso)) 'No queda el acceso directo'
Assert (-not (Test-Path $clave)) 'No queda nada en el registro de Windows'
Assert ((Get-Instaladas) -eq 0) 'Ya no aparece en las aplicaciones instaladas'
Assert (Test-Path $copia) 'Se conserva la copia automática'
Assert ((Get-ChildItem $datos).Name -eq 'copias') 'No queda nada más en la carpeta de datos'
Remove-Item $datos -Recurse
