#!/usr/bin/env python3
"""Põe na ficha o sha256 do arquivo COMO ELE É BAIXADO.

    python atualizar_sha.py 3.11

Por que existe: o `.py` no disco tem CRLF (448.192 bytes na v3.11) e o blob
que o Git guarda — e que o `raw.githubusercontent.com` serve — tem LF
(438.740 bytes). O sha destes dois NÃO é o mesmo. A ficha tem de levar o sha
do arquivo que o usuário baixa, senão a revisão do catálogo reprova.

O download é feito da etiqueta já publicada, então o valor é o real e não
uma conta de papel: se a etiqueta não existir, o script falha e diz.

    python atualizar_sha.py 3.11 --conferir   # só compara, não escreve
"""
import hashlib
import io
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
FICHA = RAIZ / "repo-ithub" / "publicacao" / "hidraulica.toml"
BASE = ("https://raw.githubusercontent.com/lexmonteiroGM/"
        "ingetrazo-hidraulica/v{v}/src/hidraulica.py")


def sha_da_etiqueta(versao):
    url = BASE.format(v=versao)
    with urllib.request.urlopen(url, timeout=60) as r:
        dados = r.read()
    return hashlib.sha256(dados).hexdigest(), len(dados)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    versao = sys.argv[1]
    conferir = "--conferir" in sys.argv[2:]
    try:
        sha, tamanho = sha_da_etiqueta(versao)
    except urllib.error.HTTPError as e:
        print(f"FALHOU: a etiqueta v{versao} não serve o arquivo ({e.code}).")
        print("        Publique a etiqueta antes de calcular o sha.")
        return 1
    texto = io.open(FICHA, encoding="utf-8").read()
    atual = re.search(r'^sha256 = "([^"]*)"', texto, flags=re.M)
    if not atual:
        print("FALHOU: não achei a linha sha256 na ficha.")
        return 1
    print(f"etiqueta v{versao}: {tamanho} bytes")
    print(f"  sha256 no arquivo baixado : {sha}")
    print(f"  sha256 já na ficha        : {atual.group(1)}")
    if conferir:
        print("CONFERE" if atual.group(1) == sha else "DIFERENTE")
        return 0 if atual.group(1) == sha else 1
    if atual.group(1) == sha:
        print("nada a fazer — a ficha já está certa.")
        return 0
    novo = re.sub(r'^sha256 = "[^"]*"', f'sha256 = "{sha}"',
                  texto, count=1, flags=re.M)
    io.open(FICHA, "w", encoding="utf-8", newline="\n").write(novo)
    print("ficha atualizada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
