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
  6. o sha256 da ficha, calculado do arquivo BAIXADO (não do disco)

O passo 1 é o que mais se esquece: rode `sincronizar_html.py` antes.
O passo 6 existe porque o `.py` no disco tem CRLF e o blob servido tem LF:
os dois hashes diferem e a ficha leva o do download.
"""
import io
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PY = RAIZ / "hidraulica_ext" / "hidraulica.py"
REPO = RAIZ / "repo-ithub"


def passo(n, texto):
    print(f"[{n}/6] {texto}")


def falhar(msg):
    print(f"  FALHOU: {msg}")
    sys.exit(1)


def remoto_de_push():
    """O endereço de push, com o token do ambiente quando houver.

    O `credential.helper=manager` do Windows abre um diálogo por um pipe que
    o processo do agente não consegue criar — o push caía em
    «could not read Username». Com GITHUB_TOKEN no ambiente, o token vai na
    URL e nenhum auxiliar de credencial é chamado.
    """
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        return "origin"
    r = subprocess.run(["git", "remote", "get-url", "origin"],
                       cwd=REPO, capture_output=True, text=True)
    url = (r.stdout or "").strip()
    if not url.startswith("https://"):
        return "origin"
    return "https://x-access-token:%s@%s" % (token, url[len("https://"):])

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
    # compila SEM gravar bytecode: `py_compile` com cfile=None escreve em
    # __pycache__, que o sandbox do agente nega — e o passo falhava com
    # PermissionError em vez de dizer a verdade sobre a sintaxe.
    r = subprocess.run(
        [sys.executable, "-c",
         "import io,sys;"
         "src=io.open(sys.argv[1],encoding='utf-8').read();"
         "compile(src,sys.argv[1],'exec');"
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
    # Só grava quando o texto muda de fato: reescrever `hidraulica_ext/` sem
    # necessidade falha quando o sandbox do agente nega escrita nessa pasta
    # (o host grava, os processos filhos não) e não acrescenta nada.
    if novo != src:
        io.open(PY, "w", encoding="utf-8", newline="\n").write(novo)
        print(f"      VERSAO gravada como \"{versao}\"")
    else:
        print(f"      VERSAO já era \"{versao}\" — nada a regravar")
    for par in (("hidraulica_ext/hidraulica.py", "src/hidraulica.py"),
                ("ListaMateriais.html", "src/ListaMateriais.html"),
                ("tests/test_puro.py", "tests/test_puro.py")):
        origem = RAIZ / par[0]
        alvo = REPO / par[1]
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(origem.read_bytes())
    print(f"      VERSAO = \"{versao}\" e arquivos copiados")

    # 5 — commit, push e etiqueta
    passo(5, "commit, push e etiqueta")
    destino = remoto_de_push()
    if destino != "origin":
        print("      push autenticado pelo GITHUB_TOKEN (sem credential helper)")
    sem_auxiliar = ["-c", "credential.helper="]
    cmds = [
        ["git"] + sem_auxiliar + ["add", "-A"],
        ["git"] + sem_auxiliar + ["-c", "user.name=Alexandre Monteiro Silva",
         "-c", "user.email=lexmonteiroGM@users.noreply.github.com",
         "commit", "-m", f"v{versao}"],
        ["git"] + sem_auxiliar + ["push", destino, "main"],
        ["git"] + sem_auxiliar + ["tag", "-a", f"v{versao}",
                                  "-m", f"Hidraulica v{versao}"],
        ["git"] + sem_auxiliar + ["push", destino, f"v{versao}"],
    ]
    for c in cmds:
        r = subprocess.run(c, cwd=REPO, capture_output=True, text=True)
        if r.returncode != 0 and "nothing to commit" not in (
                r.stdout + r.stderr):
            print("      " + (r.stderr.strip() or r.stdout.strip())[:300])
            falhar(" ".join(c))

    # 6 — o sha256 da ficha, do arquivo BAIXADO
    passo(6, f"sha256 da ficha (v{versao})")
    r = subprocess.run([sys.executable, str(RAIZ / "atualizar_sha.py"), versao],
                       cwd=RAIZ, capture_output=True, text=True)
    linhas = [l.strip() for l in (r.stdout or r.stderr).strip().splitlines()
              if l.strip()]
    for linha in linhas[-3:]:
        print("      " + linha)
    if r.returncode != 0:
        print("      AVISO: a ficha ficou com sha inválido — confira à mão.")
        print("      A etiqueta JÁ está publicada; o catálogo recusaria a ficha.")
        return 1
    estado = subprocess.run(
        ["git"] + sem_auxiliar + ["status", "--porcelain",
                                  "publicacao/hidraulica.toml"],
        cwd=REPO, capture_output=True, text=True)
    if (estado.stdout or "").strip():
        for c in (["git"] + sem_auxiliar + ["add", "publicacao/hidraulica.toml"],
                  ["git"] + sem_auxiliar + ["-c",
                   "user.name=Alexandre Monteiro Silva", "-c",
                   "user.email=lexmonteiroGM@users.noreply.github.com",
                   "commit", "-m", f"ficha: sha256 de v{versao}"],
                  ["git"] + sem_auxiliar + ["push", destino, "main"]):
            r = subprocess.run(c, cwd=REPO, capture_output=True, text=True)
            if r.returncode != 0:
                print("      " + (r.stderr.strip() or r.stdout.strip())[:300])
                falhar(" ".join(c))
        print("      ficha com o sha certo, commitada e enviada")
    else:
        print("      a ficha já estava certa")

    print(f"\nOK — v{versao} publicada e a ficha conferida.")
    print("Falta o catálogo: leve `publicacao/hidraulica.toml` para")
    print("`extensions/hidraulica.toml` no seu fork e abra o pull request.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
