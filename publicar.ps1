# R A M L I G H T  -  sube el código y publica la versión en GitHub
# Autor: TheWolf1724
# Uso:  powershell -ExecutionPolicy Bypass -File publicar.ps1 -FicheroToken <ruta>
# El token (fine-grained, solo este repositorio, Contents: lectura y escritura) se
# lee de un fichero temporal que se borra al terminar. No se imprime ni se guarda.
param([Parameter(Mandatory)][string]$FicheroToken)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'
$repo = 'TheWolf1724/RamLight'
$url = "https://github.com/$repo.git"

# Antes de enviar o borrar nada: si no parece un token, es otro fichero.
$token = "$(Get-Content -LiteralPath $FicheroToken -Raw)".Trim()
if ($token -cnotmatch '^(github_pat_|ghp_)[A-Za-z0-9_]{20,}$') {
    throw 'El fichero no contiene un token de GitHub; no se ha enviado ni borrado.'
}

try {
    $version = (Select-String -Path ramlight.py -Pattern '^VERSION = "(.+)"').Matches[0].Groups[1].Value
    $etiqueta = "v$version"
    if (git status --porcelain) { throw 'Hay cambios sin commit.' }
    if ((git branch --show-current) -ne 'main') { throw 'La rama actual no es main.' }

    $cabeceras = @{ Authorization = "Bearer $token"; Accept = 'application/vnd.github+json'
                    'User-Agent' = 'RamLight' }
    $api = "https://api.github.com/repos/$repo"
    $previas = Invoke-RestMethod -Uri "$api/releases?per_page=100" -Headers $cabeceras
    foreach ($previa in @($previas | Where-Object { $_.tag_name -eq $etiqueta })) {
        if (-not $previa.draft) {
            throw "Ya existe la release $etiqueta. Sube VERSION en ramlight.py."
        }
        # Borrador de un intento a medias: se rehace.
        $null = Invoke-RestMethod -Method Delete -Uri "$api/releases/$($previa.id)" -Headers $cabeceras
    }
    # Una etiqueta antigua haría que la release apuntara a otro commit.
    $remota = git -c credential.helper= ls-remote --tags $url "refs/tags/$etiqueta"
    if ($LASTEXITCODE) { throw 'No se han podido consultar las etiquetas de GitHub.' }
    if ($remota) { throw "La etiqueta $etiqueta ya existe en GitHub." }
    if (git remote | Where-Object { $_ -eq 'origin' }) {
        $origen = git remote get-url --push origin
        if ($origen -ne $url) { throw "origin apunta a otro repositorio: $origen" }
    }

    $env:PYTHONDONTWRITEBYTECODE = '1'
    $ErrorActionPreference = 'Continue'
    python -m unittest -q test_ramlight test_actualizaciones
    if ($LASTEXITCODE) { throw 'Las pruebas fallan; no se publica.' }
    powershell -NoProfile -ExecutionPolicy Bypass -File construir.ps1
    if ($LASTEXITCODE) { throw 'La compilación ha fallado.' }
    $exe = Join-Path $PSScriptRoot "dist\RamLight-$version-instalador.exe"

    # La credencial viaja en variables del proceso: ni en la línea de órdenes
    # ni en la configuración de Git ni en el gestor de credenciales.
    $basica = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("x-access-token:$token"))
    $env:GIT_CONFIG_COUNT = '1'
    $env:GIT_CONFIG_KEY_0 = 'http.https://github.com/.extraheader'
    $env:GIT_CONFIG_VALUE_0 = "AUTHORIZATION: basic $basica"
    $env:GIT_TERMINAL_PROMPT = '0'
    if (-not (git remote | Where-Object { $_ -eq 'origin' })) { git remote add origin $url }
    # credential.helper vacío va con -c: PowerShell borra las variables vacías.
    git -c credential.helper= push origin main
    if ($LASTEXITCODE) { throw 'No se ha podido subir el código.' }
    $commit = git rev-parse HEAD
    $ErrorActionPreference = 'Stop'

    # Borrador primero: nadie ve la release hasta que el instalador está subido.
    $cuerpo = @{ tag_name = $etiqueta; target_commitish = $commit; name = "RamLight $version"
                 draft = $true; generate_release_notes = $true } | ConvertTo-Json
    $release = Invoke-RestMethod -Method Post -Uri "$api/releases" -Headers $cabeceras `
        -Body $cuerpo -ContentType 'application/json'
    $nombre = Split-Path $exe -Leaf
    $subida = ($release.upload_url -replace '\{.*\}$', '') + "?name=$nombre"
    $adjunto = Invoke-RestMethod -Method Post -Uri $subida -Headers $cabeceras `
        -InFile $exe -ContentType 'application/octet-stream'
    $huella = 'sha256:' + (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLower()
    if ($adjunto.digest -ne $huella) {
        throw "La huella subida no coincide; la release $etiqueta queda en borrador."
    }
    $null = Invoke-RestMethod -Method Patch -Uri "$api/releases/$($release.id)" -Headers $cabeceras `
        -Body '{"draft": false}' -ContentType 'application/json'
    Write-Host "Publicado: https://github.com/$repo/releases/tag/$etiqueta"
}
finally {
    $token = $basica = $cabeceras = $null
    Remove-Item Env:GIT_CONFIG_* -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $FicheroToken) { Remove-Item -LiteralPath $FicheroToken -Force }
}
