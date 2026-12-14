"""Confere se uma mudança chegou aos TRÊS estágios — antes de dizer «pronto».

O HTML da lista percorre três cópias antes de chegar ao usuário:

    1. ListaMateriais.html            (fonte, onde se edita)
    2. HTML_EMBUTIDO_B64 no .py       (via sincronizar_html.py)
    3. %APPDATA%\\ingetrazo\\plugins\\hidraulica.py  (via Copy-Item)

Esquecer o passo 2 publica uma página velha DENTRO do .py novo; esquecer o
passo 3 deixa o usuário com o arquivo antigo mesmo depois de eu «corrigir».
Já aconteceu duas vezes: o usuário reportava o mesmo bug porque o estágio 3
nunca tinha sido atualizado.

    python verificar_estagios.py            confere e diz o que falta
    python verificar_estagios.py --corrigir faz os três passos em ordem
"""
import base64
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import zlib

RAIZ = os.path.dirname(os.path.abspath(__file__))
FONTE = os.path.join(RAIZ, "ListaMateriais.html")
PY = os.path.join(RAIZ, "hidraulica_ext", "hidraulica.py")
SINC = os.path.join(RAIZ, "sincronizar_html.py")
DST = os.path.join(os.environ.get("APPDATA", ""), "ingetrazo", "plugins",
                   "hidraulica.py")


def ler(caminho: str) -> str:
    if not os.path.isfile(caminho):
        return ""
    return io.open(caminho, encoding="utf-8").read()


def html_embutido(py_src: str) -> str:
    """O HTML que está DENTRO do .py (descomprime)."""
    m = re.search(r'HTML_EMBUTIDO_B64 = \((.*?)\n\)', py_src, re.S)
    if not m:
        return ""
    b64 = "".join(re.findall(r'"([^"]+)"', m.group(1)))
    try:
        return zlib.decompress(base64.b64decode(b64)).decode("utf-8")
    except Exception:  # noqa: BLE001
        return ""


def sha(txt: str) -> str:
    return hashlib.sha256(txt.encode()).hexdigest()[:12] if txt else "-"


def estado() -> dict:
    fonte = ler(FONTE)
    py = ler(PY)
    dst = ler(DST)
    return {
        "fonte": fonte,
        "py": py,
        "dst": dst,
        "emb_fonte": fonte,
        "emb_py": html_embutido(py),
        "emb_dst": html_embutido(dst),
    }


def relatar(e: dict) -> bool:
    print("=" * 68)
    print(f"{'estágio':30s} {'sha do HTML':14s} igual?")
    print("=" * 68)
    estagios = (
        ("1. ListaMateriais.html", e["emb_fonte"]),
        ("2. embutido no .py", e["emb_py"]),
        ("3. instalado no PC", e["emb_dst"]),
    )
    ok = True
    for nome, txt in estagios:
        if not txt:
            print(f"{nome:30s} {'-':14s} AUSENTE")
            ok = False
            continue
        igual = txt == e["fonte"]
        if not igual:
            ok = False
        print(f"{nome:30s} {sha(txt):14s} "
              f"{'sim' if igual else 'NAO — DIFERENTE'}")

    print()
    print(f"  sha256 do .py (trabalho): {sha(e['py'])}")
    print(f"  sha256 do .py (instalado): {sha(e['dst'])}")
    mesmo = e["py"] == e["dst"]
    if not mesmo:
        ok = False
    print(f"  .py igual nos dois       : {'sim' if mesmo else 'NAO'}")

    print()
    if ok:
        print("OK — os três estágios estão sincronizados.")
    else:
        print("PENDENTE — falta sincronizar:")
        if e["emb_py"] != e["fonte"]:
            print("   -> python sincronizar_html.py   (estágio 2)")
        if e["py"] != e["dst"]:
            print("   -> Copy-Item hidraulica_ext\\hidraulica.py "
                  "$env:APPDATA\\ingetrazo\\plugins\\ (estágio 3)")
    return ok


def corrigir(e: dict) -> bool:
    if e["emb_py"] != e["fonte"]:
        print("\n[2] sincronizar_html.py ...")
        r = subprocess.run([sys.executable, SINC], cwd=RAIZ,
                           capture_output=True, text=True)
        print("   ", (r.stdout or r.stderr).strip()[:200])
    e = estado()
    if e["py"] != e["dst"]:
        print("\n[3] copiando para o IngeTrazo ...")
        os.makedirs(os.path.dirname(DST), exist_ok=True)
        shutil.copy2(PY, DST)
        print("    instalado:", os.path.getsize(DST), "bytes")
        e = estado()
    return relatar(e)


def main() -> int:
    e = estado()
    if "--corrigir" in sys.argv:
        return 0 if corrigir(e) else 1
    return 0 if relatar(e) else 1


if __name__ == "__main__":
    sys.exit(main())
