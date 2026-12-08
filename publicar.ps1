# Script de publicação — roda uma vez, com os seus dados
#
# USO (PowerShell, na pasta de trabalho):
#   .\repo-ithub\publicar.ps1 -Usuario SEU_USUARIO -Email seu@email.com
#
# Pré-requisitos:
#   - git instalado (já está)
#   - o repositório JÁ criado no GitHub (vazio, sem README)
#   - autenticação: o git vai pedir o login na primeira vez
#     (abre o navegador — é o Chrome que você já está logado)

param(
    [Parameter(Mandatory = $true)][string]$Usuario,
    [Parameter(Mandatory = $true)][string]$Email,
    [string]$Repo = "ingetrazo-hidraulica",
    [string]$Versao = "3.4"
)

$ErrorActionPreference = "Stop"
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $aqui

Write-Host "== 1. Identidade do git ==" -ForegroundColor Cyan
git config --global user.name  $Usuario
git config --global user.email $Email
Write-Host "  $Usuario <$Email>"

Write-Host "== 2. Conferindo o que vai subir ==" -ForegroundColor Cyan
if (-not (Test-Path "src\hidraulica.py")) { throw "src\hidraulica.py não existe" }
$hash = (Get-FileHash "src\hidraulica.py" -Algorithm SHA256).Hash.ToLower()
Write-Host "  sha256 do src\hidraulica.py: $hash"
$ficha = Get-Content "publicacao\hidraulica.toml" -Raw
$hashFicha = ([regex]::Match($ficha, 'sha256 = "([0-9a-f]+)"')).Groups[1].Value
if ($hashFicha -ne $hash) {
    Write-Host "  ATENCAO: o sha256 da ficha nao confere com o arquivo!" -ForegroundColor Yellow
    Write-Host "  ficha: $hashFicha" -ForegroundColor Yellow
    Write-Host "  atualizando a ficha..." -ForegroundColor Yellow
    $ficha = $ficha -replace 'sha256 = "[0-9a-f]+"', "sha256 = `"$hash`""
    Set-Content "publicacao\hidraulica.toml" $ficha -NoNewline -Encoding UTF8
}
Write-Host "  sha256 da ficha confere. OK"

Write-Host "== 3. Atualizando a ficha com o seu usuário ==" -ForegroundColor Cyan
$ficha = Get-Content "publicacao\hidraulica.toml" -Raw
$ficha = $ficha -replace 'SEU_USUARIO', $Usuario
Set-Content "publicacao\hidraulica.toml" $ficha -NoNewline -Encoding UTF8
Write-Host "  repository: https://github.com/$Usuario/$Repo"

Write-Host "== 4. Inicializando o repositório ==" -ForegroundColor Cyan
if (-not (Test-Path ".git")) {
    git init | Out-Null
    git branch -M main
    Write-Host "  git init"
} else {
    Write-Host "  .git já existe, reaproveitando"
}
git add .
$alterados = (git status --porcelain).Count
Write-Host "  $alterados arquivo(s) para versionar"

Write-Host "== 5. Commit ==" -ForegroundColor Cyan
git commit -m "Hidraulica v$Versao - primeira versao publica" 2>&1 | Out-Host

Write-Host "== 6. Enviando para o GitHub ==" -ForegroundColor Cyan
Write-Host "  (na primeira vez o git abre o navegador para você autorizar)"
$url = "https://github.com/$Usuario/$Repo.git"
git remote remove origin 2>$null
git remote add origin $url
git push -u origin main 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) {
    throw "O push falhou. Veja a mensagem acima (autenticação ou nome do repositório)."
}

Write-Host "== 7. Criando a etiqueta v$Versao ==" -ForegroundColor Cyan
git tag -a "v$Versao" -m "Hidraulica v$Versao"
git push origin "v$Versao" 2>&1 | Out-Host

Write-Host ""
Write-Host "PUBLICADO:" -ForegroundColor Green
Write-Host "  https://github.com/$Usuario/$Repo"
Write-Host "  https://github.com/$Usuario/$Repo/releases/tag/v$Versao"
Write-Host ""
Write-Host "PROXIMO PASSO - enviar a ficha ao catalogo:" -ForegroundColor Yellow
Write-Host "  1. abra https://github.com/ingelibre/ingetrazo-extensions"
Write-Host "  2. Add file > Create new file"
Write-Host "  3. nome: extensions/hidraulica.toml"
Write-Host "  4. cole o conteudo de: publicacao\hidraulica.toml"
Write-Host "  5. Propose changes > Create pull request"
