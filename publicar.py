#!/usr/bin/env python
"""PUBLICA a extensão numa versão nova. Confere tudo antes de publicar.

    python publicar.py 3.10

Passos, na ordem — para no primeiro que falhar:
  1. o HTML embutido está igual ao ListaMateriais.html  (lição da v3.9:
     editei o HTML e publiquei com o embutido velho, e o pacote do usuário
     saiu sem o campo de carregar o JSON)
  2. sintaxe do hidraulica.py
  3. bateria de testes (procura/copia = tests/test_puro.py)
  4. bomba a VERSAO e copia src/ e tests/ para o repositório
  5. commit, push e etiqueta

O passo 1 é o que mais se esquece: rode `sincronizar_html.py` antes.
"""
import io
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PY = RAIZ / "hidraulica_ext" / "hidraulica.py"
REPO = RAIZ / "repo-ithub"


def passo(n, texto):
    print(f"[{n}/5] {texto}")


def falhar(msg):
    print(f"  FALHOU: {msg}")
    sys.exit(1)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    versao = sys.argv[1]

    # 1 — os TRÊS estágios do HTML estão em dia?
    #    fonte -> embutido no .py -> instalado no PC. Publicar com o
    #    estágio 3 velho fez o usuário reportar duas vezes o mesmo bug.
    passo(1, "HTML sincronizado nos três estágios")
    r = subprocess.run([sys.executable, "verificar_estagios.py"],
                       cwd=RAIZ, capture_output=True, text=True)
    for linha in (r.stdout or r.stderr).strip().splitlines():
        if "estágio" in linha or "NAO" in linha or "OK —" in linha \
                or "PENDENTE" in linha:
            print("      " + linha.strip())
    if r.returncode != 0:
        falhar("rode `python verificar_estagios.py --corrigir`")

    # 2 — sintaxe
    passo(2, "sintaxe")
    r = subprocess.run(
        [sys.executable, "-c",
         "import py_compile,sys;"
         "py_compile.compile(sys.argv[1], cfile=None, doraise=True);"
         "print('OK')", str(PY)],
        capture_output=True, text=True)
    print("      " + (r.stdout.strip() or r.stderr.strip()))
    if r.returncode != 0:
        falhar("o hidraulica.py não compila")

    # 3 — testes
    passo(3, "testes")
    r = subprocess.run([sys.executable, str(RAIZ / "tests" / "test_puro.py")],
                       cwd=RAIZ, capture_output=True, text=True)
    ultima = (r.stdout.strip().splitlines() or [""])[-1]
    print("      " + ultima)
    if r.returncode != 0:
        falhar("a bateria de testes falhou")

    # 4 — bomba a versão e sincroniza
    passo(4, f"versão {versao} e cópia para o repositório")
    src = io.open(PY, encoding="utf-8").read()
    novo, n = re.subn(r'^VERSAO = "[^"]+"', f'VERSAO = "{versao}"',
                      src, count=1, flags=re.M)
    if not n:
        falhar("não achei a linha VERSAO")
    io.open(PY, "w", encoding="utf-8", newline="\n").write(novo)
    for par in (("hidraulica_ext/hidraulica.py", "src/hidraulica.py"),
                ("ListaMateriais.html", "src/ListaMateriais.html"),
                ("tests/test_puro.py", "tests/test_puro.py")):
        origem = RAIZ / par[0]
        destino = REPO / par[1]
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(origem.read_bytes())
    print(f"      VERSAO = \"{versao}\" e arquivos copiados")

    # 5 — commit, push e etiqueta
    passo(5, "commit, push e etiqueta")
    cmds = [
        ["git", "add", "-A"],
        ["git", "-c", "user.name=Alexandre Monteiro Silva",
         "-c", "user.email=lexmonteiroGM@users.noreply.github.com",
         "commit", "-m", f"v{versao}"],
        ["git", "push", "origin", "main"],
        ["git", "tag", "-a", f"v{versao}", "-m", f"Hidraulica v{versao}"],
        ["git", "push", "origin", f"v{versao}"],
    ]
    for c in cmds:
        r = subprocess.run(c, cwd=REPO, capture_output=True, text=True)
        if r.returncode != 0 and "nothing to commit" not in (
                r.stdout + r.stderr):
            print("      " + (r.stderr.strip() or r.stdout.strip())[:300])
            falhar(" ".join(c))

    print(f"\nOK — v{versao} publicada.")
    print("Falta o catálogo: confira o sha256 com")
    print("  python -c \"import hashlib,urllib.request as u;"
          f"print(hashlib.sha256(u.urlopen('https://raw.githubusercontent.com/"
          f"lexmonteiroGM/ingetrazo-hidraulica/v{versao}/src/hidraulica.py')"
          ".read()).hexdigest())\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
