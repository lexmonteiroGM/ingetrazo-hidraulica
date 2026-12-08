# Publicar — agora o repositório só precisa EXISTIR no GitHub
#
# USO (PowerShell, na pasta de trabalho):
#   .\repo-ithub\publicar.ps1
#
# ANTES (uma vez, no navegador):
#   1. abra https://github.com/new
#   2. nome: ingetrazo-hidraulica
#   3. NÃO marque "Add a README file", .gitignore nem license
#   4. Create repository
#
# O login do Git já está salvo (usuário lexmonteiro), então o push não
# deve pedir nada.

param(
    [string]$Usuario = "lexmonteiro",
    [string]$Email   = "lexmonteiro@users.noreply.github.com",
    [string]$Repo    = "ingetrazo-hidraulica",
    [string]$Versao  = "3.4"
)

$ErrorActionPreference = "Stop"
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $aqui

Write-Host "== 1. Identidade do git ==" -ForegroundColor Cyan
git config user.name  $Usuario
git config user.email $Email
Write-Host "  $Usuario <$Email>"

Write-Host "== 2. Conferindo o hash do arquivo instalado ==" -ForegroundColor Cyan
if (-not (Test-Path "src\hidraulica.py")) { throw "src\hidraulica.py nao existe" }
$hash = (Get-FileHash "src\hidraulica.py" -Algorithm SHA256).Hash.ToLower()
$ficha = Get-Content "publicacao\hidraulica.toml" -Raw
$hashFicha = ([regex]::Match($ficha, 'sha256 = "([0-9a-f]+)"')).Groups[1].Value
if ($hashFicha -ne $hash) {
    Write-Host "  a ficha nao confere; corrigindo para $hash" -ForegroundColor Yellow
    $ficha = $ficha -replace 'sha256 = "[0-9a-f]+"', "sha256 = `"$hash`""
    Set-Content "publicacao\hidraulica.toml" $ficha -NoNewline -Encoding UTF8
    git add -A
    git commit -m "sha256 corrigido" | Out-Host
}
Write-Host "  sha256 OK: $hash"

Write-Host "== 3. Conferindo o repositorio remoto ==" -ForegroundColor Cyan
$url = "https://github.com/$Usuario/$Repo.git"
$resp = $null
try {
    $resp = Invoke-WebRequest "https://api.github.com/repos/$Usuario/$Repo" `
        -UseBasicParsing -SkipHttpErrorCheck
} catch { }
if (-not $resp -or $resp.StatusCode -eq 404) {
    Write-Host ""
    Write-Host "  O repositorio AINDA NAO EXISTE." -ForegroundColor Yellow
    Write-Host "  Abra https://github.com/new e crie:" -ForegroundColor Yellow
    Write-Host "     nome: $Repo" -ForegroundColor Yellow
    Write-Host "     (sem README, sem .gitignore, sem licenca)" -ForegroundColor Yellow
    Write-Host "  Depois rode este script de novo." -ForegroundColor Yellow
    exit 1
}
Write-Host "  existe: $url"

Write-Host "== 4. Enviando ==" -ForegroundColor Cyan
git remote remove origin 2>$null
git remote add origin $url
git push -u origin main
if ($LASTEXITCODE -ne 0) { throw "O push falhou (veja a mensagem acima)." }

Write-Host "== 5. Criando a etiqueta v$Versao ==" -ForegroundColor Cyan
git tag -f -a "v$Versao" -m "Hidraulica v$Versao"
git push -f origin "v$Versao"

Write-Host ""
Write-Host "PUBLICADO" -ForegroundColor Green
Write-Host "  https://github.com/$Usuario/$Repo"
Write-Host "  https://github.com/$Usuario/$Repo/releases/tag/v$Versao"
Write-Host ""
Write-Host "TESTE o link que o catalogo vai baixar:" -ForegroundColor Yellow
Write-Host "  https://raw.githubusercontent.com/$Usuario/$Repo/v$Versao/src/hidraulica.py"
Write-Host ""
Write-Host "DEPOIS: envie a ficha ao catalogo" -ForegroundColor Yellow
Write-Host "  1. https://github.com/ingelibre/ingetrazo-extensions"
Write-Host "  2. Add file > Create new file"
Write-Host "  3. nome: extensions/hidraulica.toml"
Write-Host "  4. cole o conteudo de: publicacao\hidraulica.toml"
Write-Host "  5. Propose changes > Create pull request"
