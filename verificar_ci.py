"""Confere que o código compila nas versões que o CI testa (3.10/3.11/3.12).

O CI falhou em 3.11 e passou em 3.12: o motivo era aspas duplas dentro de
f-string delimitada por aspas duplas — sintaxe liberada só no Python 3.12
(PEP 701). O código é de 3.10+, mas tinha essas duas linhas.

Rode isto antes de publicar:
    python verificar_ci.py
"""
import ast
import io
import sys

ARQUIVOS = ("src/hidraulica.py", "tests/test_puro.py")


def compila(arquivo: str, versao: tuple) -> str | None:
    src = io.open(arquivo, encoding="utf-8").read()
    try:
        ast.parse(src, feature_version=versao)
        return None
    except SyntaxError as e:
        trecho = (e.text or "").strip()
        return f"linha {e.lineno}: {trecho}  ({e.msg})"


def main() -> int:
    print("Python local:", sys.version.split()[0])
    falhou = False
    for versao in ((3, 10), (3, 11), (3, 12)):
        rotulo = f"{versao[0]}.{versao[1]}"
        print(f"\n=== sintaxe {rotulo} ===")
        for arquivo in ARQUIVOS:
            erro = compila(arquivo, versao)
            if erro:
                print(f"  FALHA {arquivo}: {erro}")
                falhou = True
            else:
                print(f"  ok   {arquivo}")

    # o JSON de cotas tem de carregar
    print("\n=== json de cotas ===")
    try:
        import json
        with io.open("data/dimensoes_tigre.json", encoding="utf-8") as f:
            d = json.load(f)
        print("  ok  ", len(d), "chaves")
    except Exception as e:  # noqa: BLE001
        print("  FALHA:", e)
        falhou = True

    if falhou:
        print("\nHA PROBLEMA — não publique.")
        return 1
    print("\nOK para 3.10, 3.11 e 3.12.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
