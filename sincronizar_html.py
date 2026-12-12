"""Regera o HTML EMBUTIDO no hidraulica.py a partir do ListaMateriais.html.

RODE ISTO SEMPRE QUE EDITAR O ListaMateriais.html. O embutido é o que o
usuário recebe (a extensão é um .py só); se ele ficar velho, o pacote sai
com a página de orçamento antiga — foi o que aconteceu na v3.9, quando o
HTML editado depois do embutimento perdia a tela de carga do JSON.

    python sincronizar_html.py          grava
    python sincronizar_html.py --check  só confere (sai 1 se estiver velho)
"""
import base64
import io
import re
import sys
import zlib

PY = "hidraulica_ext/hidraulica.py"
HTML = "ListaMateriais.html"

MARCA_INI = "#: O ListaMateriais.html, EMBUTIDO na extensão"
INI = "HTML_EMBUTIDO_B64 = ("
FIM = "\n)\n"


def _trecho() -> str:
    """O bloco Python com o HTML comprimido."""
    cru = io.open(HTML, encoding="utf-8").read().encode("utf-8")
    b64 = base64.b64encode(zlib.compress(cru, 9)).decode("ascii")
    linhas = [b64[i:i + 76] for i in range(0, len(b64), 76)]
    corpo = "\n".join(f'    "{l}"' for l in linhas)
    return (
        "\n#: O ListaMateriais.html, EMBUTIDO na extensão (comprimido em "
        "zlib e em\n#: base64). A extensão é UM arquivo .py: quem instala "
        "pelo catálogo não\n#: recebe o HTML ao lado, e sem ele o pacote "
        "saía sem a página de\n#: orçamento. Agora ele é escrito na pasta "
        "do projeto junto com o JSON.\n"
        f"{INI}\n{corpo}\n)\n")


def _b64_atual(src: str) -> str:
    i = src.find(INI)
    if i < 0:
        return ""
    j = src.find(FIM, i)
    if j < 0:
        return ""
    return src[i:j]


def main() -> int:
    so_confere = "--check" in sys.argv
    src = io.open(PY, encoding="utf-8").read()
    novo = _trecho()
    atual = _b64_atual(src)
    if not atual:
        print("ERRO: bloco HTML_EMBUTIDO_B64 não encontrado em " + PY)
        return 1
    # compara SÓ o bloco (o comentário em volta pode ter sido reescrito)
    novo_bloco = _b64_atual(novo)
    if atual.strip() == novo_bloco.strip():
        print("OK: o embutido está igual ao ListaMateriais.html")
        return 0
    if so_confere:
        print("VELHO: o HTML mudou e o embutido não foi regerado.")
        print("      rode: python sincronizar_html.py")
        return 1
    # troca só o bloco (de INI até o ")" que fecha)
    i = src.find(INI)
    j = src.find(FIM, i) + len(FIM) - 1
    # recua até a marca de comentário, se houver
    k = src.rfind(MARCA_INI, 0, i)
    ini = k - 1 if k > 0 else i
    novo_src = src[:ini] + novo + src[j + 1:]
    io.open(PY, "w", encoding="utf-8").write(novo_src)
    print("embutido regerado:", len(novo), "caracteres")
    return 0


if __name__ == "__main__":
    sys.exit(main())
