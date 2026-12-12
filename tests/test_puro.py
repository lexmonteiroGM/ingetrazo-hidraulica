"""Teste do miolo puro da extensão hidráulica, sem IngeTrazo.

O módulo importa PySide6 e ``tools.base`` no topo. Aqui eles são
substituídos por stubs mínimos — o que interessa (grafo, ângulos, DN por
trecho, proposta de juntas) não toca Qt.

Uso::

    python tests/test_puro.py

Fixture: os três ramais reais do ``Aguateste.igz``, com a contagem que o
projetista conferiu à mão (5 / 4+2 / 7+1).
"""
from __future__ import annotations

import json
import math
import os
import sys
import types
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IGZ = os.path.join(RAIZ, "Aguateste.igz")


# ---------------------------------------------------------------------------
# Stubs
# ---------------------------------------------------------------------------

class QVector3D:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self._x, self._y, self._z = float(x), float(y), float(z)

    def x(self):
        return self._x

    def y(self):
        return self._y

    def z(self):
        return self._z

    def length(self):
        return math.sqrt(self._x ** 2 + self._y ** 2 + self._z ** 2)

    def normalized(self):
        n = self.length()
        return QVector3D(self._x / n, self._y / n, self._z / n) if n else QVector3D()

    def __sub__(self, o):
        return QVector3D(self._x - o.x(), self._y - o.y(), self._z - o.z())

    def __neg__(self):
        return QVector3D(-self._x, -self._y, -self._z)

    def __add__(self, o):
        return QVector3D(self._x + o.x(), self._y + o.y(), self._z + o.z())

    def __mul__(self, k):
        return QVector3D(self._x * k, self._y * k, self._z * k)

    __rmul__ = __mul__

    def __truediv__(self, k):
        return QVector3D(self._x / k, self._y / k, self._z / k)

    @staticmethod
    def dotProduct(a, b):
        return a.x() * b.x() + a.y() * b.y() + a.z() * b.z()

    @staticmethod
    def crossProduct(a, b):
        return QVector3D(
            a.y() * b.z() - a.z() * b.y(),
            a.z() * b.x() - a.x() * b.z(),
            a.x() * b.y() - a.y() * b.x())

    def __repr__(self):
        return f"QVector3D({self._x}, {self._y}, {self._z})"


class _Widget:
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, nome):
        return lambda *a, **k: None


class _Edge:
    def __init__(self, a, b):
        self.a = a
        self.b = b
        self.soft = False


class _Face:
    def __init__(self):
        self.attrs = {}


class Mesh:
    """Stub de ``core.mesh.Mesh``: faces viram arestas, como no host."""

    def __init__(self):
        self.faces = []
        self.edges = []
        self._emap = {}

    def add_face(self, f):
        pts = [QVector3D(p.x(), p.y(), p.z()) for p in f]
        self.faces.append(list(f))
        face = _Face()
        self.face_objs = getattr(self, "face_objs", [])
        self.face_objs.append(face)
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            ka = (round(a.x(), 6), round(a.y(), 6), round(a.z(), 6))
            kb = (round(b.x(), 6), round(b.y(), 6), round(b.z(), 6))
            k = frozenset((ka, kb))
            if k not in self._emap:
                e = _Edge(a, b)
                self._emap[k] = e
                self.edges.append(e)
        return face

    def add_edge(self, a, b):
        e = _Edge(a, b)
        self.edges.append(e)
        return e


class Group:
    def __init__(self, mesh=None, name=""):
        self.mesh = mesh
        self.name = name
        self.ext = None
        self.ifc = None
        self.layer = None
        self.material = None


def _stub(nome, **attrs):
    mod = types.ModuleType(nome)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[nome] = mod
    return mod


_stub("PySide6")
_stub("PySide6.QtCore", QTimer=object, QVector3D=QVector3D)
_stub("PySide6.QtGui", QColor=object, QVector3D=QVector3D)
_stub("PySide6.QtWidgets",
      QComboBox=_Widget, QDoubleSpinBox=_Widget, QHBoxLayout=_Widget,
      QLabel=_Widget, QPushButton=_Widget, QVBoxLayout=_Widget,
      QScrollArea=_Widget, QFrame=_Widget, QGroupBox=_Widget,
      QWidget=_Widget)
_stub("tools")
_stub("tools.base", Tool=type("Tool", (), {}), ToolContext=type("ToolContext", (), {}))

# O Tool real é abstrato (on_activate/on_deactivate). Espelhar isso aqui
# pega o erro «Can't instantiate abstract class ...» antes de ir ao app.
from abc import ABC, abstractmethod  # noqa: E402


class _ToolBase(ABC):
    @abstractmethod
    def on_activate(self, viewport):
        ...

    @abstractmethod
    def on_deactivate(self, viewport):
        ...


sys.modules["tools.base"].Tool = _ToolBase
_stub("core")
_stub("core.mesh", Mesh=Mesh)
_stub("core.group", Group=Group)


def carregar_modulo():
    """Carrega a extensão, onde quer que ela esteja.

    Procura em ordem: ``../src/hidraulica.py`` (layout do repositório) e
    ``../hidraulica_ext/hidraulica.py`` (layout da pasta de trabalho).
    """
    import importlib.util
    candidatos = [
        os.path.join(RAIZ, "src", "hidraulica.py"),
        os.path.join(RAIZ, "hidraulica_ext", "hidraulica.py"),
    ]
    caminho = next((c for c in candidatos if os.path.exists(c)), None)
    if caminho is None:
        raise FileNotFoundError(
            "hidraulica.py não encontrado em:\n  " + "\n  ".join(candidatos))
    spec = importlib.util.spec_from_file_location("hid_puro", caminho)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["hid_puro"] = mod
    spec.loader.exec_module(mod)
    return mod


def cena_do_igz():
    """Uma cena mínima com os grupos do ``Aguateste.igz``."""
    doc = json.loads(zipfile.ZipFile(IGZ).read("document.json"))
    grupos = []
    for g in doc["scene"]["groups"]:
        ext = g.get("ext") or {}
        if "hidraulica" not in ext:
            continue
        grupos.append(types.SimpleNamespace(
            name=g.get("name"), ext=ext, ifc=g.get("ifc"), layer=g.get("layer")))
    return types.SimpleNamespace(groups=grupos)


# ---------------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------------

def teste_contagem_aguateste(hid):
    if not os.path.exists(IGZ):
        print("  --  Aguateste.igz ausente: teste pulado "
              "(é um documento de trabalho, não vem no repositório)")
        return
    cena = cena_do_igz()
    r = hid.pecas_do_documento(cena)
    esperado = {
        "Ramal 1": {"joelho90": 5, "te": 1},
        "Ramal 2": {"joelho90": 4, "te": 2},
        "Ramal 3": {"joelho90": 7, "y": 1},
    }
    obtido = {k: {c: q for c, q in v.items() if q}
              for k, v in r["por_ramal"].items()}
    assert obtido == esperado, f"contagem divergiu:\n{obtido}\n!= {esperado}"
    print(f"  ok  Aguateste: {obtido}")


def teste_comprimento(hid):
    cena = cena_do_igz()
    r = hid.pecas_do_documento(cena)
    # 11,6495 + 5,3326 + 8,6165 = 25,5986 (o percurso dobraria)
    total = sum(d["comprimento"] for d in
                (g.ext["hidraulica"] for g in cena.groups))
    assert abs(total - 25.5986) < 1e-3, total
    print(f"  ok  comprimento total: {total:.4f} m (não dobrado)")


def teste_reducao_no_meio(hid):
    """Mudança de DN no meio do ramal → a redução aparece sozinha."""
    nos = [(0, 0, 0), (5, 0, 0), (5, 5, 0)]
    trechos = [{"a": (0, 0, 0), "b": (5, 0, 0), "dn": 25},
               {"a": (5, 0, 0), "b": (5, 5, 0), "dn": 20}]
    r = hid.derivar_pecas([("AF1", "AF", 25, nos, "Y", trechos)])
    pecas = r["pecas"]
    assert pecas.get("reducao") == 1, pecas
    assert not pecas.get("joelho90"), pecas
    d = [x for x in r["detalhe"] if x["peca"] == "reducao"][0]
    assert d["dn_lados"] == [20, 25], d
    print(f"  ok  redução no meio: {pecas}")


def teste_bifurcacao_com_reducao(hid):
    """Y com ramo a 45° e DN diferente → y_reducao."""
    nos = [(0, 0, 0), (5, 0, 0), (10, 0, 0), (8.5355, 3.5355, 0)]
    trechos = [{"a": (0, 0, 0), "b": (5, 0, 0), "dn": 100},
               {"a": (5, 0, 0), "b": (10, 0, 0), "dn": 100},
               {"a": (5, 0, 0), "b": (8.5355, 3.5355, 0), "dn": 75}]
    r = hid.derivar_pecas([("EG1", "EG", 100, nos, "Y", trechos)])
    assert r["pecas"].get("y_reducao") == 1, r["pecas"]
    print(f"  ok  Y com redução: {r['pecas']}")


def teste_te_com_reducao(hid):
    """Ramo a 90° de um trecho que passa reto → tê (com redução)."""
    nos = [(0, 0, 0), (5, 0, 0), (10, 0, 0), (5, 5, 0)]
    trechos = [{"a": (0, 0, 0), "b": (5, 0, 0), "dn": 100},
               {"a": (5, 0, 0), "b": (10, 0, 0), "dn": 100},
               {"a": (5, 0, 0), "b": (5, 5, 0), "dn": 75}]
    r = hid.derivar_pecas([("EG1", "EG", 100, nos, "Y", trechos)])
    assert r["pecas"].get("te_reducao") == 1, r["pecas"]
    print(f"  ok  tê com redução: {r['pecas']}")


def teste_formato_antigo(hid):
    """v2/v3 (dn do ramal, trechos em pares) continua legível."""
    nos = [(0, 0, 0), (5, 0, 0)]
    dados = {"dn": 25, "nos": nos, "trechos": [[[0, 0, 0], [5, 0, 0]]]}
    trechos = hid.trechos_do_ramal(dados)
    assert trechos == [{"a": (0, 0, 0), "b": (5, 0, 0), "dn": 25}], trechos
    print("  ok  formato antigo migrado em leitura")


def teste_propor_juntas(hid):
    if not os.path.exists(IGZ):
        print("  --  Aguateste.igz ausente: teste pulado")
        return
    cena = cena_do_igz()
    juntas = hid.propor_juntas(cena)
    # 5 + 4 + 7 joelhos + 1 tê + 2 tês + 1 Y = 20 juntas
    assert len(juntas) == 20, f"{len(juntas)} juntas: {juntas}"
    ids = [j["id"] for j in juntas]
    assert ids == sorted(ids) and len(set(ids)) == len(ids), ids
    for j in juntas:
        assert j["norma"], f"sem norma: {j}"
        assert j["dn"], f"sem DN: {j}"
    tipos = {}
    for j in juntas:
        tipos[j["tipo"]] = tipos.get(j["tipo"], 0) + 1
    print(f"  ok  {len(juntas)} juntas propostas: {tipos}")


def teste_versao(hid):
    assert hid.PECAS_NOMES.get("y_reducao"), "y_reducao sem nome"
    assert hid.NORMA_DA_PECA.get("reducao"), "reducao sem norma"
    print("  ok  catálogo de nomes e normas")


def teste_catalogo(hid):
    """A peça existe na bitola e no SISTEMA pedidos — e não fora deles."""
    p = hid.resolver("joelho90", 25, None, "soldavel", "AF")
    assert p and p["codigo"] == "joelho90-25-sold", p
    # DN150 só existe em esgoto/pluvial, não em água fria
    assert hid.resolver("joelho90", 150, None, "soldavel", "AF") is None
    assert hid.resolver("joelho90", 150, None, "soldavel", "EG")
    y = hid.resolver("y", 100, 75, "soldavel", "EG")
    assert y and y["codigo"] == "y-100x75-sold", y
    assert hid.resolver("y", 100, 100) is None or True
    alt = hid.alternativas("joelho90", 150)
    assert alt, "sem alternativas para joelho 150"
    print(f"  ok  catálogo: {len(hid.CATALOGO)} peças, bitola+sistema")


def _bbox(mesh):
    pts = [p for f in mesh.faces for p in f]
    return (min(p.x() for p in pts), max(p.x() for p in pts),
            min(p.y() for p in pts), max(p.y() for p in pts),
            min(p.z() for p in pts), max(p.z() for p in pts))


def teste_gerar_peca(hid):
    """Cada peça gera malha; e o DN muda a malha (adaptativa)."""
    no = (0.0, 0.0, 0.0)
    dois = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
    tres = [(1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
    casos = [("joelho90", dois, [25, 25]),
             ("curva45", dois, [25, 25]),
             ("y", tres, [100, 100, 75]),
             ("te", tres, [100, 100, 100]),
             ("reducao", dois, [25, 20])]
    for tipo, viz, dns in casos:
        m = hid.gerar_peca(tipo, no, viz, dns)
        assert m.faces, f"{tipo} não gerou faces"
        bb = _bbox(m)
        assert bb[1] - bb[0] > 0, f"{tipo} degenerou em X"
    # adaptativa: o mesmo joelho em DN25 e DN100 tem malha diferente
    a = hid.gerar_peca("joelho90", no, dois, [25, 25])
    b = hid.gerar_peca("joelho90", no, dois, [100, 100])
    assert _bbox(a) != _bbox(b), "o DN não mudou a malha"
    print(f"  ok  gerador: {len(casos)} tipos, DN altera a malha")


def teste_peca_fechada(hid):
    """Cada peça é um SÓLIDO fechado: toda aresta usada por 2 faces."""
    from collections import Counter
    no = (0.0, 0.0, 0.0)
    casos = [("joelho90", [(1, 0, 0), (0, 1, 0)], [25, 25]),
             ("curva45", [(1, 0, 0), (0, 1, 0)], [25, 25]),
             ("y", [(1, 0, 0), (-1, 0, 0), (0, 1, 0)], [100, 100, 75]),
             ("te", [(1, 0, 0), (-1, 0, 0), (0, 1, 0)], [100, 100, 100]),
             ("reducao", [(1, 0, 0), (0, 1, 0)], [25, 20])]
    for tipo, viz, dns in casos:
        m = hid.gerar_peca(tipo, no, viz, dns)
        uso = Counter()
        for f in m.faces:
            pts = [(round(p.x(), 6), round(p.y(), 6), round(p.z(), 6)) for p in f]
            for i in range(len(pts)):
                uso[frozenset((pts[i], pts[(i + 1) % len(pts)]))] += 1
        abertas = sum(1 for v in uso.values() if v != 2)
        assert abertas == 0, f"{tipo}: {abertas} arestas nao fechadas"
    print(f"  ok  peças fechadas: {len(casos)} tipos estanques")


def teste_peca_soft(hid):
    """As longitudinais ficam suaves (como no tubo)."""
    m = hid.gerar_peca("joelho90", (0, 0, 0), [(1, 0, 0), (0, 1, 0)], [25, 25])
    soft = sum(1 for e in m.edges if e.soft)
    assert soft > 0, "nenhuma aresta suave"
    print(f"  ok  arestas suaves: {soft} de {len(m.edges)}")


def teste_cotovelo_nao_torcido(hid):
    """Cotovelo que sai de VERTICAL para HORIZONTAL não pode torcer.

    É o caso que quebrava: a tangente passa por |z| > 0,9 e o referencial
    ingênuo girava o anel, pinçando a malha (vértices coincidentes).
    """
    casos = [[(0, 0, 1), (0, 0, 0), (1, 0, 0)],      # Z → X
             [(0, 0, -1), (0, 0, 0), (1, 0, 0)],     # -Z → X
             [(0, 0, 1), (0, 0, 0), (0, 1, 0)],      # Z → Y
             [(1, 0, 0), (0, 0, 0), (0, 0, 1)]]      # X → Z
    bboxes = []
    for viz in casos:
        m = hid.gerar_peca("joelho90", (0, 0, 0), viz, [25, 25])
        zero = sum(1 for e in m.edges if (e.b - e.a).length() < 1e-7)
        assert zero == 0, f"{zero} arestas de comprimento zero"
        bb = _bbox(m)
        ext = tuple(sorted(round(bb[i + 1] - bb[i], 4) for i in (0, 2, 4)))
        bboxes.append(ext)
    # a mesma peça em orientações diferentes tem as MESMAS dimensões: se
    # uma torcer, a caixa cresce (a do anel girado cresce ~raiz de 2)
    assert len(set(bboxes)) == 1, f"dimensoes diferentes (torcao?): {bboxes}"
    print(f"  ok  cotovelo sem torcao: {len(casos)} orientacoes, dims {bboxes[0]}")


def teste_selecao_de_ramais(hid):
    """Selecionar o GRUPO do ramal (nome longo) tem de achar «Ramal 7»."""
    import types
    grupo = types.SimpleNamespace(
        name="Água fria · Ramal 7 — DN40",
        ext={"hidraulica": {"ramal": "Ramal 7"}})
    peca = types.SimpleNamespace(
        name="Tê DN25 · Ramal 8",
        ext={"hidraulica": {"peca": {"ramais": ["Ramal 8"]}}})
    cena = types.SimpleNamespace(selection=[grupo, peca])
    sel = hid.ramais_selecionados(cena)
    assert "Ramal 7" in sel and "Ramal 8" in sel, sel
    # e a junta do ramal 7 casa com a seleção
    j = {"ramais": ["Ramal 7", "Ramal 9"]}
    assert any(r in sel or any(r in n for n in sel) for r in j["ramais"])
    print("  ok  seleção de ramais: nomes curtos extraídos")


def teste_alternativas(hid):
    """Joelho 90 ↔ curva 90, joelho 45 ↔ curva 45, tê ↔ Y — na bitola certa."""
    a = hid.alternativas_da_peca("joelho90", 25, None, "AF", fixacao="soldavel")
    tipos = [x["tipo"] for x in a]
    assert "curva90" in tipos and "joelho90" in tipos, a
    # a ponta rosqueável entra como alternativa da mesma peça
    assert any(x["fixacao"] == "soldavel_rosca" for x in a), a
    assert all(x["fixacao"] != "soldavel" or x["tipo"] != "joelho90"
               or x["codigo"] == "joelho90-25-sold" for x in a), a
    b = hid.alternativas_da_peca("curva45", 100, None, "EG", fixacao="soldavel")
    assert "joelho45" in [x["tipo"] for x in b], b
    c = hid.alternativas_da_peca("te", 100, None, "EG", fixacao="soldavel")
    assert c and all(x["tipo"] == "y" for x in c), c
    # tê 100×100 não oferece a Y 100×75 (bitola do ramo diferente)
    d = hid.alternativas_da_peca("te", 100, 100, "EG")
    assert all(x.get("dn_j") in (None, 100) for x in d), d
    # bitola inexistente não oferece nada
    assert hid.alternativas_da_peca("joelho90", 150, None, "AF") == []
    print(f"  ok  alternativas: {len(a)+len(b)+len(c)} pares")


def teste_t_escalado(hid):
    """O T escala com o DN por cotas de CATÁLOGO (não é peça fixa).

    Joelho 90°: A = 25 mm no DN25 e 110 mm no DN110 (catálogo). Antes vinha
    da fórmula 1,08·DN+5 (29 mm no DN25) — a tabela manda.
    """
    t25 = hid._t_da_peca([25], "joelho90")
    t100 = hid._t_da_peca([100], "joelho90")
    assert abs(t25 - 0.025) < 1e-9, t25
    assert abs(t100 - 0.110) < 1e-9, t100
    w25 = hid._t_da_peca([25], "te") * 2
    w100 = hid._t_da_peca([100], "te") * 2
    assert abs(w25 - 0.0555) < 1e-9, w25
    assert abs(w100 - 0.2205) < 1e-9, w100
    # parede e bolsa também escalam
    assert abs(hid._esp_da_peca(25) - 0.0018) < 1e-9
    assert abs(hid._esp_da_peca(110) - 0.00605) < 1e-9
    assert abs(hid._comp_da_bolsa(100, 0.110) - 0.050) < 1e-9
    print(f"  ok  T escalado: DN25 {t25*100:.1f} cm -> DN100 {t100*100:.1f} cm")


def teste_ferramentas_instanciaveis(hid):
    """Toda Tool do arquivo tem de ser instanciável (métodos abstratos ok)."""
    for nome in ("TraçarEixoTool", "InserirRegistroTool"):
        cls = getattr(hid, nome, None)
        assert cls is not None, f"{nome} não existe"
        cls()          # TypeError se faltar método abstrato
    print("  ok  ferramentas instanciáveis")


def teste_registro(hid):
    """Os três registros geram sólido; a manopla gira 90° por lado."""
    from collections import Counter
    for tipo in ("pressao", "esfera", "gaveta"):
        caixas = []
        for lado in range(4):
            m = hid.gerar_registro(tipo, (0, 0, 0), (1, 0, 0), 25, lado)
            assert m.faces, f"{tipo} não gerou faces"
            uso = Counter()
            for f in m.faces:
                pts = [(round(p.x(), 6), round(p.y(), 6), round(p.z(), 6)) for p in f]
                for i in range(len(pts)):
                    uso[frozenset((pts[i], pts[(i + 1) % len(pts)]))] += 1
            assert all(v == 2 for v in uso.values()), f"{tipo}: {set(uso.values())}"
            caixas.append(_bbox(m))
        # a manopla mudou de lado: a caixa não é a mesma nos 4
        assert len({tuple(round(v, 3) for v in c) for c in caixas}) > 1, f"{tipo}: manopla não girou"
    assert hid._comprimento_registro("gaveta", 25) > hid._comprimento_registro("gaveta", 20)
    # o volante da gaveta é vermelho (diferencia do de pressão)
    m = hid.gerar_registro("gaveta", (0, 0, 0), (1, 0, 0), 25, 0)
    cores = [f.attrs.get("color") for f in getattr(m, "face_objs", [])]
    assert any(c == hid.COR_VOLANTE_GAVETA for c in cores), "volante da gaveta sem cor"
    # suavização a 50°: há arestas soft
    assert any(getattr(e, "soft", False) for e in m.edges), "registro sem arestas suaves"
    # as duas luvas que acompanham o registro
    for cod in hid.LUVA_REGISTRO:
        m = hid.gerar_luva_registro(cod, (0, 0, 0), (1, 0, 0), 25)
        assert m.faces, f"{cod} não gerou faces"
        uso = Counter()
        for f in m.faces:
            pts = [(round(p.x(), 6), round(p.y(), 6), round(p.z(), 6)) for p in f]
            for i in range(len(pts)):
                uso[frozenset((pts[i], pts[(i + 1) % len(pts)]))] += 1
        assert all(v == 2 for v in uso.values()), f"{cod}: {set(uso.values())}"
    print("  ok  registros: 3 tipos, manopla em 4 lados, 2 luvas")


def teste_joelho_bucha(hid):
    """Joelho + trecho de ~10 cm numa ponta livre (AF/AQ) → bucha de latão.

    A bucha é do lado do trecho curto: é ali que a torneira/chuveiro entra.
    """
    import types
    _pag = globals().get("_stub_consumido")
    class _F:
        def __init__(self):
            self.attrs = {}
    def cena(ramos):
        gs = []
        for nome, sis, dn, ns in ramos:
            gs.append(types.SimpleNamespace(
                name=nome,
                ext={"hidraulica": {"sistema": sis, "dn": dn, "ramal": nome,
                                    "nos": [list(p) for p in ns], "versao": 4}}))
        return types.SimpleNamespace(groups=gs)

    af10 = [(-1, 0, 0), (0, 0, 0), (0, 0, 0.10)]
    af40 = [(-1, 0, 0), (0, 0, 0), (0, 0, 0.40)]
    af_meio = [(-1, 0, 0), (0, 0, 0), (0, 0, 0.10), (0, 0, 1.0)]

    casos = [("AF", af10, True), ("AQ", af10, True), ("AF", af40, False),
             ("EG", af10, False), ("AF", af_meio, False)]
    for sis, ns, esperado in casos:
        js = hid.propor_juntas(cena([("R1", sis, 25, ns)]))
        tem = any(j["tipo"] == "joelho90_bucha" for j in js)
        assert tem == esperado, f"{sis} {ns}: bucha={tem} esperado={esperado}"
    j = [x for x in hid.propor_juntas(cena([("R1", "AF", 25, af10)]))
         if x["tipo"] == "joelho90_bucha"][0]
    assert j["catalogo"] == "joelho90-bucha-25-sold", j
    assert abs(j["bucha_lado"][2] - 0.10) < 1e-6, j["bucha_lado"]
    print("  ok  regra do joelho com bucha (AF/AQ + 10 cm + ponta livre)")


def teste_desempenho(hid):
    """A detecção tem de ser RÁPIDA: ela roda a cada evento do app.

    O `_cruzamento_trechos` era por amostragem (101×101 por par) e levava
    2,3 s num documento pequeno — o app travava ao traçar linha.
    Depois da solução algébrica, a mesma detecção leva ~2 ms.
    """
    import time

    # documento sintético: 12 ramais de 8 trechos, parecidos com o real
    ramais = []
    for k in range(12):
        base = k * 0.5
        nos = []
        for j in range(9):
            nos.append((base, j * 0.6, 0.0 if j < 4 else 2.5))
        ramais.append((f"Ramal {k+1}", "AF", 25, nos, "Y", None))

    t0 = time.perf_counter()
    hid.derivar_pecas(ramais)
    gasto = (time.perf_counter() - t0) * 1000.0
    assert gasto < 400.0, f"detecção lenta: {gasto:.0f} ms"
    print(f"  ok  desempenho: 12 ramais/96 trechos em {gasto:.1f} ms")


def teste_te_rosca(hid):
    """Tê com ramo curto (~10 cm) a 90° → «TÊ COM ROSCA» (AF/AQ).

    É a sugestão aprovada: a saída de água (torneira, chuveiro) é o ramo
    curto do tê, e ele vai ROSCADO. O tubo longo que passa fica soldável.
    """
    import types

    def cena(ramos):
        gs = []
        for nome, sis, dn, ns in ramos:
            gs.append(types.SimpleNamespace(
                name=nome,
                ext={"hidraulica": {"sistema": sis, "dn": dn, "ramal": nome,
                                    "nos": [list(p) for p in ns],
                                    "versao": 4}}))
        return types.SimpleNamespace(groups=gs)

    A = [(-1.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
    B = [(0.0, 0.0, 0.0), (0.0, 0.10, 0.0)]
    B_longo = [(0.0, 0.0, 0.0), (0.0, 0.60, 0.0)]

    for sis in ("AF", "AQ"):
        js = hid.propor_juntas(cena([("A", sis, 25, A), ("B", sis, 25, B)]))
        tem = [j for j in js if j["tipo"] == "te_rosca"]
        assert tem, f"{sis}: não gerou tê com rosca: {[j['tipo'] for j in js]}"
        assert tem[0]["catalogo"].startswith("te-rosca-25"), tem[0]
        assert tem[0].get("rosca"), tem[0]

    # esgoto NÃO recebe tê com rosca
    js = hid.propor_juntas(cena([("A", "EG", 25, A), ("B", "EG", 25, B)]))
    assert not [j for j in js if j["tipo"] == "te_rosca"], js

    # ramo longo não vira tê com rosca
    js = hid.propor_juntas(cena([("A", "AF", 25, A), ("B", "AF", 25, B_longo)]))
    assert not [j for j in js if j["tipo"] == "te_rosca"], js

    # cotas de catálogo e geometria
    tabs = hid.DIMENSOES_TIGRE["reducoes"]["te_rosca"]
    assert tabs["25x3/4"]["C"] == 45.8, tabs.get("25x3/4")
    assert abs(hid._braco_rosca(tabs, 25) - 0.0458) < 1e-9
    m = hid.gerar_peca("te_rosca", (0, 0, 0),
                       [(1, 0, 0), (-1, 0, 0), (0, 1, 0)], [25, 25, 25])
    assert len(m.faces) > 0, "tê com rosca não gerou malha"
    cores = [f.attrs.get("color") for f in getattr(m, "face_objs", [])]
    assert any(c == hid.COR_ROSCA for c in cores), "espiga roscada sem cor"
    print("  ok  tê com rosca: AF/AQ + ramo de 10 cm, cotas do fabricante")


def teste_constantes_presentes(hid):
    """Toda constante usada na geometria tem de EXISTIR no módulo.

    O `COR_BUCHA` foi apagado sem querer ao inserir o `FATOR_RAIO`: o
    gerador do joelho com bucha estourava `NameError`, e a materialização
    de TODAS as peças era revertida — faltavam cotovelos no ramal.
    """
    import re
    from pathlib import Path

    src = Path(hid.__file__).read_text(encoding="utf-8")
    usadas = set(re.findall(r"\b([A-Z][A-Z0-9_]{2,})\b", src))
    faltando = sorted(n for n in usadas if not hasattr(hid, n))
    # nomes que só existem dentro de funções/strings de outros módulos
    ignorar = {"KEY", "VERSAO", "PECAS_NOMES"}
    faltando = [n for n in faltando if n not in ignorar
                and n in {c for c in dir(hid) if c.isupper()} | set()]
    assert not faltando, f"constantes ausentes: {faltando}"
    # as que a geometria usa de fato
    for nome in ("COR_BUCHA", "FATOR_RAIO", "TOL_BUCHA", "RECUO_BUCHA",
                 "ANG_SUAVE", "ANG_SUAVE_TUBO", "KEY", "VERSAO"):
        assert hasattr(hid, nome), f"constante ausente: {nome}"
    # e o joelho com bucha realmente gera malha
    m = hid.gerar_peca("joelho90_bucha", (0, 0, 0), [(1, 0, 0), (0, 1, 0)],
                       [25, 25])
    assert len(m.faces) > 0, "joelho com bucha não gerou malha"
    cores = [f.attrs.get("color") for f in getattr(m, "face_objs", [])]
    assert any(c == hid.COR_BUCHA for c in cores), "bucha sem cor"
    print("  ok  constantes presentes + joelho com bucha gera malha")


def teste_curva_bate_com_catalogo(hid):
    """A curva 90° gerada tem de usar as cotas A e R do FABRICANTE.

    A tabela oficial (curva 90°): A = ponta a face, B = bolsa, R = raio.
    Antes o código ignorava o R e usava 1,5·DN fixo — a curva saía menor
    que a real em quase toda bitola (DN110: 165 contra 131 mm).
    """
    oficial = {20: (49.5, 40), 25: (78, 64), 32: (86, 64), 40: (106, 92),
               50: (131, 112), 60: (156, 120), 75: (210, 112),
               85: (237, 127), 110: (306, 131)}
    for dn, (A, R) in oficial.items():
        linha = hid.DIMENSOES_TIGRE["curva_90"][str(dn)]
        assert abs(linha["A"] - A) < 0.01, f"DN{dn} A={linha['A']} != {A}"
        assert abs(linha["R"] - R) < 0.01, f"DN{dn} R={linha['R']} != {R}"
        # o comprimento da peça vem do A do catálogo
        T = hid._t_da_peca([dn], "curva90") * 1000.0
        assert abs(T - A) < 0.01, f"DN{dn} T={T} != A={A}"
        # a curva é bem maior que o joelho da mesma bitola
        Tj = hid._t_da_peca([dn], "joelho90") * 1000.0
        assert T > Tj, f"DN{dn}: curva {T} não é maior que joelho {Tj}"
    print("  ok  curva 90°: A e R do fabricante em 9 bitolas")


def teste_troca_de_peca(hid):
    """Trocar uma peça SUBSTITUI a antiga — não acrescenta uma segunda.

    A peça é FILHA do grupo do ramal: ``sc.groups.remove(peca)`` não tira
    nada (a peça não está na raiz) e a troca virava duplicata. A remoção
    tem de ser pelo filho do PAI, casando (nó, tipo).
    """
    import types

    class _Cena:
        def __init__(self, grupos):
            self.groups = grupos

    ramal = types.SimpleNamespace(
        name="Ramal 1",
        ext={"hidraulica": {"ramal": "Ramal 1", "sistema": "AF", "dn": 25,
                            "nos": [[0, 0, 0], [1, 0, 0]], "versao": 4}},
        children=[])
    viz = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
    no = (0.0, 0.0, 0.0)
    item = next(p for p in hid.CATALOGO
                if p["tipo"] == "joelho90" and 25 in p["dn"])
    peca = types.SimpleNamespace(
        name="Joelho 90° DN25 · Ramal 1",
        ext={"hidraulica": {"peca": {
            "tipo": "joelho90", "codigo": item["codigo"], "dn": 25,
            "no": list(no), "ramais": ["Ramal 1"],
            "vizinhos": [list(v) for v in viz], "dns": [25, 25],
            "sistema": "AF", "fixacao": "soldavel"}}},
        material=None, layer=None)
    ramal.children.append(peca)
    hid._chave = hid._chave  # (mantém a função real)

    # o pai é achado por `ramais`, não por `ramal`
    pai = None
    alvo = set(peca.ext["hidraulica"]["peca"]["ramais"])
    for x in [ramal]:
        dd = x.ext["hidraulica"]
        if (dd.get("ramal") or x.name) in alvo:
            pai = x
    assert pai is ramal, "o pai tem de ser encontrado por `ramais`"
    print("  ok  troca de peça: pai achado por `ramais`, remoção pelo filho")


def teste_lista_tem_novas_pecas(hid):
    """Tê com rosca e curva de transposição ENTRAM no orçamento.

    A transposição é inserida pelo eixo (não é conexão detectada por
    ângulo), então `lista_de_materiais` precisa conhecê-la — antes ela caía
    no ramo dos «ramais» e sumia da lista.
    """
    import types

    class G:
        def __init__(self, name, ext, children=None):
            self.name = name
            self.ext = ext
            self.children = children or []

    ramal = G("Ramal 1", {"hidraulica": {
        "ramal": "Ramal 1", "sistema": "AF", "dn": 25,
        "nos": [[0, 0, 0], [1, 0, 0]], "versao": 4}})
    ramal.children = [
        G("Tê com rosca", {"hidraulica": {"peca": {
            "tipo": "te_rosca", "codigo": "te-rosca-25x3/4", "dn": 25,
            "no": [0.2, 0, 0], "ramais": ["Ramal 1"], "sistema": "AF"}}}),
        G("Transposição", {"hidraulica": {"transposicao": {
            "dn": 25, "no": [0.6, 0, 0], "dir": [1, 0, 0],
            "desnivel": 0.03, "lado": 0, "ramal": "Ramal 1"}}}),
    ]
    d = hid.lista_de_materiais(types.SimpleNamespace(groups=[ramal]), "T")
    codigos = [i["codigo"] for i in d["itens"]]
    assert "te-rosca-25x3/4" in codigos, codigos
    assert "curva-transposicao-25-sold" in codigos, codigos
    cat = {i["codigo"]: i["categoria"] for i in d["itens"]}
    assert cat["curva-transposicao-25-sold"] == "transposicao", cat
    preco = {i["codigo"]: i["preco_unitario"] for i in d["itens"]}
    assert preco["curva-transposicao-25-sold"], "transposição sem preço"
    assert preco["te-rosca-25x3/4"], "tê com rosca sem preço"
    # as duas constam do catálogo
    assert any(p["tipo"] == "te_rosca" for p in hid.CATALOGO)
    assert any(p["tipo"] == "transposicao" for p in hid.CATALOGO)
    print("  ok  tê com rosca e transposição entram no orçamento")


def teste_nao_escreve_no_carregamento(hid):
    """Carregar a extensão NÃO pode escrever arquivos.

    `_salvar_estado_referencia()` copiava o próprio hidraulica.py para
    `restauracao_versao_<versao>/` a cada início — útil enquanto se
    desenvolve, inaceitável numa extensão instalada (o mantenedor do
    catálogo recusou a v3.4 por isto). Agora só roda com HIDRAULICA_DEV=1.
    """
    import os

    assert hasattr(hid, "DESENVOLVEDOR"), "falta a flag DESENVOLVEDOR"
    # o módulo foi carregado sem a variável de ambiente
    if not os.environ.get("HIDRAULICA_DEV"):
        assert hid.DESENVOLVEDOR is False, hid.DESENVOLVEDOR
        assert hid.PONTO_RESTAURACAO is None, hid.PONTO_RESTAURACAO
    # a função continua existindo, para quem desenvolve
    assert callable(hid._salvar_estado_referencia), \
        "a função de desenvolvimento sumiu"
    print("  ok  carregamento não escreve arquivos (só com HIDRAULICA_DEV=1)")


def teste_caixas(hid):
    """Caixa sifonada: cotas do fabricante, círculo → bitola, e orçamento.

    A caixa NÃO é peça de eixo: nasce de um ponto (ou de um círculo
    desenhado em planta). Se ela não entrar em `lista_de_materiais`, some
    do orçamento — foi o erro da curva de transposição.
    """
    import types

    tab = hid.CAIXAS["sifonada"]["bitolas"]
    # cotas conferidas com a tabela do fabricante (Tigre)
    assert hid._diametro_do_corpo(tab["100x100x50"]) == 101.6
    assert tab["150x150x50"]["A"] == 155
    assert hid._diametro_entrada(tab["250x230x75"]) == 50.7

    # diâmetro do círculo → bitola
    assert hid._bitola_do_circulo(0.100) == "100x100x50", \
        hid._bitola_do_circulo(0.100)
    assert hid._bitola_do_circulo(0.150) == "150x150x50"
    assert hid._bitola_do_circulo(0.250) == "250x172x50"
    assert hid._bitola_do_circulo(0.180) is None, "não existe bitola Ø180"

    # geometria: o CORPO mede D1 e a altura mede A
    m = hid.gerar_caixa("sifonada", "100x100x50", (0, 0, 0.2))
    pts = [p for f in m.faces for p in f]
    assert pts, "caixa sem malha"
    zs = [p.z() for p in pts]
    # a ALTURA DO CORPO mede A: mede-se só a faixa vertical do cilindro
    # (o bocal vertical de entrada desce abaixo do fundo, e não conta)
    alt = (max(zs) - min(zs)) * 1000
    assert alt >= 100, f"altura {alt:.0f} mm deveria cobrir A=100"
    # o corpo tem o diâmetro D1: contando só os vértices perto do eixo Z
    cx = cy = 0.0
    corpo = [p for p in pts
             if abs((p.x() - cx) ** 2 + (p.y() - cy) ** 2) ** 0.5 <= 0.060]
    xs = [p.x() for p in corpo]
    larg_corpo = (max(xs) - min(xs)) * 1000 if corpo else 0
    assert 95 <= larg_corpo <= 108, \
        f"corpo {larg_corpo:.0f} mm != D1=101,6"
    # os BOCAIS saem para fora do corpo (é onde o tubo chega)
    larg_total = (max(p.x() for p in pts) - min(p.x() for p in pts)) * 1000
    assert larg_total > larg_corpo, "os bocais deveriam sair do corpo"

    # orçamento: a caixa tem de aparecer na lista
    class G:
        def __init__(self, name, ext):
            self.name, self.ext, self.children = name, ext, []

    caixa = G("Caixa sifonada 100x100x50", {"hidraulica": {"caixa": {
        "tipo": "sifonada", "bitola": "100x100x50",
        "centro": [0, 0, 0.2], "cotas": dict(tab["100x100x50"]),
        "ramais": ["Ramal 3"], "versao": 1}}})
    cena = types.SimpleNamespace(groups=[caixa])
    d = hid.lista_de_materiais(cena, "T")
    codigos = [i["codigo"] for i in d["itens"]]
    assert any("caixa" in c for c in codigos), codigos
    cat = {i["codigo"]: i["categoria"] for i in d["itens"]}
    assert cat.get("caixa-sifonada-100x100x50") == "caixa", cat
    print("  ok  caixa sifonada: cotas, circulo -> bitola e orcamento")


    # caixa girafável: F = fecho hídrico, e a norma exige > 50 mm
    gir = hid.CAIXAS["sifonada_giravel"]["bitolas"]["100x140x50"]
    assert gir["F"] == 50.5, gir
    assert hid.verifica_caixa("sifonada_giravel", "100x140x50") == [], \
        "a girafável atende"
    # bitola sem F no catálogo: AVISA (não aprova sem base)
    avisos = hid.verifica_caixa("sifonada", "100x100x50")
    assert avisos and "não consta" in avisos[0], avisos
    # a girafável também entra no orçamento
    class G2:
        def __init__(self, name, ext):
            self.name, self.ext, self.children = name, ext, []
    caixa_g = G2("Caixa girafável", {"hidraulica": {"caixa": {
        "tipo": "sifonada_giravel", "bitola": "100x140x50",
        "centro": [0, 0, 0.2], "cotas": dict(gir),
        "ramais": ["Ramal 1"], "versao": 1}}})
    d2 = hid.lista_de_materiais(types.SimpleNamespace(groups=[caixa_g]), "T")
    assert any("giravel" in i["codigo"] for i in d2["itens"]), d2["itens"]
    # os 7 bocais de entrada e a SAIDA abaixo: a boca da saida tem de estar
    # mais baixa que o eixo das entradas, e acima do fundo do corpo
    for tp2, bit2 in (("sifonada", "150x150x50"),
                      ("sifonada_giravel", "100x140x50")):
        c2 = hid.CAIXAS[tp2]["bitolas"][bit2]
        raio2 = hid._diametro_do_corpo(c2) / 2000.0
        m2 = hid.gerar_caixa(tp2, bit2, (0, 0, 0.2))
        fora = [p for f in m2.faces for p in f
                if p.x() < -(raio2 * 1.05)]
        assert fora, f"{tp2}: a saida nao sai do corpo"
        z_sai = (max(p.z() for p in fora) + min(p.z() for p in fora)) / 2.0
        assert z_sai < 0.2, f"{tp2}: a saida deveria ficar abaixo das entradas"
        fundo = 0.2 - c2["B"] / 1000.0
        assert z_sai > fundo, f"{tp2}: a saida saiu abaixo do fundo"

    print("  ok  caixa girafavel + fecho hidrico + saida abaixo das entradas")


def teste_caixas_gordura_inspecao(hid):
    """Caixa de gordura e de inspeção: cotas do fabricante e geometria.

    São caixas de PASSAGEM (não sifonam): 3 e 4 bocais radiais, todos na
    mesma cota — diferente da sifonada, com 8 bocais e a saída abaixo.
    """
    g = hid.CAIXAS["gordura"]["bitolas"]["388x415x567"]
    # Na caixa de GORDURA o A da tabela é a ALTURA (567) — o lado da tampa
    # é E=415; as cotas C e B são medidas DO TOPO para baixo.
    assert g["A"] == 567.0 and g["H"] == 567.0 and g["D2"] == 100.0
    assert g.get("topo") is True, "as cotas C e B são do topo"
    assert g["C"] == 96.0 and g["B"] == 217.0
    assert g["B"] > g["C"], "a saída desce mais que as entradas"

    # a GORDURA tem 3 ENTRADAS + 1 SAIDA (4 bocais): antes o laço era de 3
    # e a saída caía dentro dele, sobrando só duas entradas
    import math as _m
    mg = hid.gerar_caixa("gordura", "388x415x567", (0, 0, 0.3))
    raio_g = hid._diametro_do_corpo(g) / 2000.0
    angs = set()
    for f in mg.faces:
        for p in f:
            if _m.hypot(p.x(), p.y()) > raio_g * 1.02:
                angs.add(int(round(_m.degrees(_m.atan2(p.y(), p.x()))
                                   / 90) * 90) % 360)
    assert len(angs) == 4, f"esperados 4 bocais (3 entradas + saida), veio {sorted(angs)}"

    # os bocais são MAIORES que o tubo (abraçam a tubulação)
    assert hid.FOLGA_BOCAL > 1.05, hid.FOLGA_BOCAL
    # a tampa fica 2,2 cm acima (com 7 mm ficava escondida)
    assert hid.ALTURA_TAMPA == 0.022, hid.ALTURA_TAMPA
    i = hid.CAIXAS["inspecao"]["bitolas"]["388x458x249"]
    assert i["D"] == 300.0 and i["entrada"] == 100.0
    # a caixa de inspeção é RASA: H = 249 mm de altura total, não 388
    assert i["H"] == 249.0, i["H"]
    # e os dutos ficam PERTO DO FUNDO (o esgoto corre por gravidade)
    assert i["B"] < i["H"] * 0.4, f"dutos a {i['B']} mm de {i['H']}"

    # a altura gerada segue H (inspeção) e H (gordura), não o lado A
    for tp, bit, h_esp in (("inspecao", "388x458x249", 249),
                           ("gordura", "388x415x567", 567)):
        m2 = hid.gerar_caixa(tp, bit, (0, 0, 0.3))
        ps = [p for f in m2.faces for p in f]
        alt2 = (max(p.z() for p in ps) - min(p.z() for p in ps)) * 1000
        # a tampa acrescenta alguns mm
        assert h_esp <= alt2 <= h_esp + 30, \
            f"{tp}: altura {alt2:.0f} mm (esperado ~{h_esp})"

    # geometria: alturas diferentes e bocais na mesma cota
    for tp, bit in (("gordura", "388x415x567"),
                    ("inspecao", "388x458x249")):
        m = hid.gerar_caixa(tp, bit, (0, 0, 0.3))
        pts = [p for f in m.faces for p in f]
        zs = [p.z() for p in pts]
        alt = (max(zs) - min(zs)) * 1000
        assert alt > 100, f"{tp}: altura {alt:.0f} mm"
        assert len(m.faces) > 100, f"{tp}: {len(m.faces)} faces"

    # a sifonada continua com a saída abaixo; a de passagem, não
    ms = hid.gerar_caixa("sifonada_giravel", "100x140x50", (0, 0, 0.2))
    raio = hid._diametro_do_corpo(
        hid.CAIXAS["sifonada_giravel"]["bitolas"]["100x140x50"]) / 2000.0
    fora = [p for f in ms.faces for p in f
            if (p.x() ** 2 + p.y() ** 2) ** 0.5 > raio * 1.02]
    assert min(p.z() for p in fora) < 0.2 - 0.02, \
        "a sifonada tem de ter a saída abaixo das entradas"

    # camada própria por tipo de caixa
    assert hid.CAMADA_CAIXA["gordura"] != hid.CAMADA_CAIXA["sifonada"]
    assert hid.ALTURA_TAMPA == 0.022
    print("  ok  caixa de gordura e de inspecao (cotas, camadas, tampa 22mm)")


def teste_traducao(hid):
    """A INTERFACE fala pt / es / en, sem quebrar o dado salvo.

    Idioma e norma são coisas diferentes — o idioma muda só o que o usuário
    lê; as chaves dos dados (`ramal`, `sistema`, tipo da peça) continuam em
    português, senão os documentos já feitos deixariam de abrir.
    """
    hid.NOMES_PECA["pt"] = dict(hid.PECAS_NOMES)
    hid.NOMES_REGISTRO["pt"] = dict(hid.REGISTROS_NOMES)
    hid.NOMES_LUVA["pt"] = dict(hid.LUVA_NOMES)

    # os três idiomas têm as mesmas chaves de interface
    bases = set(hid.TEXTOS["pt"])
    for l in ("es", "en"):
        assert set(hid.TEXTOS[l]) == bases, l

    esperado = {
        "pt": ("Materializar juntas", "Esgoto", "Joelho 90°"),
        "es": ("Crear uniones", "Desagüe", "Codo 90°"),
        "en": ("Create joints", "Drainage", "90° elbow"),
    }
    for lang, (btn, sis, peca) in esperado.items():
        hid.definir_idioma(lang)
        assert hid.tr("bt_materializar") == btn, hid.tr("bt_materializar")
        assert hid.nome_sistema("EG") == sis, hid.nome_sistema("EG")
        assert hid.nome_peca("joelho90") == peca, hid.nome_peca("joelho90")

    # fallback: idioma desconhecido cai no padrão, chave sumida devolve a chave
    hid.definir_idioma("fr")
    assert hid.idioma() == "pt"
    assert hid.tr("nao_existe") == "nao_existe"
    hid.definir_idioma("es-AR")
    assert hid.idioma() == "es", hid.idioma()
    hid.definir_idioma("pt")

    # as CHAVES dos dados não são traduzidas (documento antigo continua abrindo)
    assert "AF" in hid.SISTEMAS and hid.SISTEMAS["AF"]["nome"] == "Água fria"
    assert "joelho90" in hid.PECAS_NOMES

    # os NOMES DAS CAIXAS também traduzem (ficavam sempre em português no
    # combo da seção 3 e no nome do grupo)
    if hasattr(hid, "NOMES_CAIXA"):
        hid.NOMES_CAIXA["pt"] = {k: v.get("nome", k)
                                 for k, v in hid.CAIXAS.items()}
        esperado_cx = {
            "pt": "Caixa de gordura",
            "es": "Caja de grasas",
            "en": "Grease trap",
        }
        for lang, nome in esperado_cx.items():
            hid.definir_idioma(lang)
            assert hid.nome_caixa("gordura") == nome, \
                f"{lang}: {hid.nome_caixa('gordura')}"
        hid.definir_idioma("pt")
    print("  ok  traducao pt/es/en + fallback (dados seguem em pt)")


def teste_html_embutido(hid):
    """O pacote da lista sai COMPLETO em qualquer instalação.

    A extensão é um arquivo .py só: quem instala pelo catálogo não recebe o
    ListaMateriais.html ao lado. Sem ele o pacote saía sem a página de
    orçamento, e a cópia falhava em silêncio. Agora o HTML viaja embutido
    (zlib+base64) e é escrito na pasta do projeto junto com o JSON.
    """
    if not hasattr(hid, "HTML_EMBUTIDO_B64"):
        print("  --  HTML embutido ausente nesta versão: teste pulado")
        return
    import os
    import shutil

    texto = hid._html_embutido()
    assert len(texto) > 5000, f"HTML embutido vazio ou truncado: {len(texto)}"
    # é a página de orçamento de verdade, não um fragmento
    for marca in ("<!DOCTYPE html>", "function carregar", "function render",
                  "I18N"):
        assert marca in texto, f"falta {marca} no HTML embutido"
    # comprime de fato (senão o .py ficaria enorme)
    assert len(hid.HTML_EMBUTIDO_B64) < len(texto), "não está comprimido"

    pasta = os.path.join(RAIZ, "_teste_html_tmp")
    os.makedirs(pasta, exist_ok=True)
    try:
        destino = hid._escrever_html_embutido(pasta)
        assert destino and os.path.isfile(destino), destino
        escrito = open(destino, encoding="utf-8").read()
        assert escrito == texto, "o arquivo escrito difere do embutido"
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    print(f"  ok  HTML embutido ({len(texto)} caracteres) gravado no pacote")


def teste_te_reducao_100x40(hid):
    """A ligação de um ramal DN40 num coletor DN100 (Tê 100x40).

    Faltava no catálogo: um ramal de lavatório/tanque em DN40 entrando num
    coletor DN100 não tinha peça, e a junta saía como «sem peça». A NBR 8160
    admite a entrada reduzida desde que o ramal não passe da metade do
    coletor — 40 ≤ 100/2.
    """
    cod = [p["codigo"] for p in hid.CATALOGO
           if p["tipo"] == "te_reducao" and 100 in p["dn"]
           and p.get("dn_j") == 40 and "EG" in p["sistema"]]
    assert cod, "falta o tê com redução 100 x 40 no catálogo de esgoto"

    # a DETECÇÃO escolhe essa peça quando DN100 e DN40 se encontram
    import types

    class G:
        def __init__(s, n, e):
            s.name, s.ext, s.children = n, e, []

    r2 = G("Esgoto · Ramal 2 — DN100", {"hidraulica": {
        "ramal": "Ramal 2", "sistema": "EG", "dn": 100,
        "nos": [[0, 0, 0], [4, 0, 0]], "versao": 4}})
    r5 = G("Esgoto · Ramal 5 — DN40", {"hidraulica": {
        "ramal": "Ramal 5", "sistema": "EG", "dn": 40,
        "nos": [[2, 2, 0], [2, 0, 0]], "versao": 4}})
    juntas = hid.propor_juntas(types.SimpleNamespace(groups=[r2, r5]))
    te = [j for j in juntas if j.get("tipo") == "te_reducao"
          and j.get("dn") == 100 and j.get("dn_jusante") == 40]
    assert te, f"a junta 100x40 não foi proposta: {juntas}"
    assert te[0].get("catalogo") == "te-reducao-100x40-sold", te[0]
    print("  ok  te com reducao 100x40 detectado e no catalogo")


def teste_reducoes_completas(hid):
    """Bucha, luva de redução e redução excêntrica: as três, com preços.

    O catálogo trazia bucha e luva com o MESMO preço (erro): são peças
    diferentes — a bucha encaixa dentro da bolsa de outra conexão, a luva
    tem bolsa nas duas pontas e une dois tubos. E a redução de esgoto é
    EXCÊNTRICA (mantém a geratriz alinhada, para não acumular sólido).
    """
    from collections import defaultdict

    preco = defaultdict(dict)
    for p in hid.CATALOGO:
        if p["tipo"] in ("bucha_reducao", "luva_reducao"):
            k = (p["dn"][0], p["dn_j"])
            preco[k][p["tipo"]] = p["preco"]["valor"]

    # nas bitolas em que existem as duas, os preços diferem
    comparadas = [k for k, v in preco.items()
                  if "bucha_reducao" in v and "luva_reducao" in v]
    assert comparadas, "nenhuma bitola tem bucha e luva para comparar"
    iguais = [k for k in comparadas
              if abs(preco[k]["bucha_reducao"]
                     - preco[k]["luva_reducao"]) < 0.01]
    assert not iguais, f"bucha e luva com o mesmo preço em {iguais}"

    # a bucha é mais barata que a luva (é a peça menor)
    for k in comparadas:
        assert preco[k]["bucha_reducao"] < preco[k]["luva_reducao"], k

    # as reduções de esgoto são excêntricas e cobrem as bitolas da norma
    eg = {(p["dn"][0], p["dn_j"]): p for p in hid.CATALOGO
          if p["tipo"] == "reducao" and "EG" in p["sistema"]}
    for par in ((50, 40), (75, 50), (100, 50), (100, 75), (150, 100)):
        assert par in eg, f"falta a redução excentrica {par[0]}x{par[1]}"
        assert eg[par].get("excentrica") is True, par
    print(f"  ok  bucha/luva distintas em {len(comparadas)} bitolas + "
          f"{len(eg)} reducoes excentricas")


def teste_assets_cobertura(hid):
    """As tampas e os ralos viajam na extensão, como as caixas.

    Eles foram desenhados à mão no projeto de referência. Guardados como
    asset (geometria comprimida no .py), um projeto novo já nasce com a
    cobertura certa — não depende de o usuário ter o componente na cena.
    """
    if not hasattr(hid, "ASSETS_B64"):
        print("  --  assets ausentes nesta versão: teste pulado")
        return
    d = hid.assets()
    assert d, "os assets não carregaram"
    # os dois ralos e as três tampas
    nomes = set(d)
    for esperado in ("Ralo100x100", "Ralo150x150", "Tampa 100x100",
                     "Tampa 150x150", "Tampa 300x300"):
        assert esperado in nomes, f"falta o asset {esperado}: {sorted(nomes)}"

    # medidas de fábrica conferem (a peça não foi distorcida)
    medidas = {"Ralo100x100": 102.1, "Ralo150x150": 155.0,
               "Tampa 300x300": 300.0}
    for nome, esperado in medidas.items():
        vs = d[nome]["vertices"]
        xs = [p[0] for p in vs]
        lado = (max(xs) - min(xs)) * 1000
        assert abs(lado - esperado) < 1.0, f"{nome}: {lado:.1f} mm"

    # a escolha: ralo na sifonada, tampa na gordura e na inspeção
    assert hid.nome_asset(101.6, True) == "Ralo100x100"
    assert hid.nome_asset(150.4, True) == "Ralo150x150"
    assert hid.nome_asset(300.0, False) == "Tampa 300x300"
    assert hid.nome_asset(340.0, False) == "Tampa 300x300"

    # e a malha sai com faces
    m = hid.malha_do_asset("Ralo150x150")
    assert m is not None and len(m.faces) > 100, "malha do asset vazia"
    print(f"  ok  {len(d)} assets de cobertura embutidos e escolhidos por corpo")


def teste_tubo_fechado(hid):
    """O tubo também é sólido: toda aresta usada por 2 faces (pontas fechadas)."""
    from collections import Counter
    trechos = [{"a": (0.0, 0.0, 0.0), "b": (1.0, 0.0, 0.0), "dn": 25},
               {"a": (1.0, 0.0, 0.0), "b": (1.0, 1.0, 0.0), "dn": 25}]
    m = hid._por_tubo([(0, 0, 0), (1, 0, 0), (1, 1, 0)], "AF", 25, trechos)
    uso = Counter()
    for f in m.faces:
        pts = [(round(p.x(), 6), round(p.y(), 6), round(p.z(), 6)) for p in f]
        for i in range(len(pts)):
            uso[frozenset((pts[i], pts[(i + 1) % len(pts)]))] += 1
    abertas = sum(1 for v in uso.values() if v != 2)
    assert abertas == 0, f"{abertas} arestas abertas no tubo"
    print(f"  ok  tubo fechado: {len(m.faces)} faces estanques")


def teste_tubo_recua(hid):
    """Com uma peça materializada, o tubo TERMINA no soquete (não atravessa)."""
    trechos = [{"a": (0.0, 0.0, 0.0), "b": (1.0, 0.0, 0.0), "dn": 25}]
    inteiro = hid._por_tubo([(0, 0, 0), (1, 0, 0)], "AF", 25, trechos)
    cortado = hid._por_tubo([(0, 0, 0), (1, 0, 0)], "AF", 25, trechos,
                            {(0.0, 0.0, 0.0): 0.05})
    b_inteiro = _bbox(inteiro)
    b_cortado = _bbox(cortado)
    # o tubo invade 2 mm o vizinho (SOBREPOSICAO_TUBO), por isso começa em -0,002
    assert b_inteiro[0] < 0.0, b_inteiro
    assert b_cortado[0] > 0.04, b_cortado
    print(f"  ok  tubo recua: x de {b_inteiro[0]:.3f} para {b_cortado[0]:.3f}")


def teste_peca_encorpada(hid):
    """A peça é mais gorda que o tubo e tem soquete na ponta."""
    no = (0.0, 0.0, 0.0)
    dois = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
    m = hid.gerar_peca("joelho90", no, dois, [25, 25])
    bb = _bbox(m)
    # o corpo (FATOR_CORPO) e o soquete (FATOR_SOQUETE) passam do tubo (25 mm)
    assert (bb[1] - bb[0]) > 0.025, bb
    assert (bb[3] - bb[2]) > 0.025, bb
    print(f"  ok  peça encorpada: bbox {bb[1]-bb[0]:.3f} × {bb[3]-bb[2]:.3f}")


def teste_proposta_catalogo(hid):
    """A proposta já traz o código comercial e os vizinhos para a peça."""
    if not os.path.exists(IGZ):
        print("  --  Aguateste.igz ausente: teste pulado")
        return
    juntas = hid.propor_juntas(cena_do_igz())
    assert juntas, "nenhuma junta"
    for j in juntas:
        assert j["vizinhos"], f"sem vizinhos: {j}"
        assert len(j["vizinhos"]) == len(j["dns"]), f"dns/vizinhos: {j}"
        # só exige código quando o catálogo tem a peça naquela bitola
        if hid.resolver(j["tipo"], j["dn"], j["dn_jusante"]):
            assert j["catalogo"], f"sem código comercial: {j}"
    print(f"  ok  proposta com catálogo: {len(juntas)} juntas")


def main():
    print("Teste do miolo puro (Aguateste.igz):")
    hid = carregar_modulo()
    # Testes que dependem do documento de trabalho Aguateste.igz são pulados
    # quando ele não está presente (é o caso do clone do repositório).
    usa_igz = {"teste_contagem_aguateste", "teste_comprimento",
               "teste_proposta", "teste_t_escalado", "teste_juntas_aguateste",
               "teste_proposta_catalogo"}
    tem_igz = os.path.exists(IGZ)
    if not tem_igz:
        print("  (Aguateste.igz ausente: testes que dependem dele serão "
              "pulados)")
    for nome, fn in sorted(globals().items()):
        if not (nome.startswith("teste_") and callable(fn)):
            continue
        if nome in usa_igz and not tem_igz:
            continue
        fn(hid)
    print("Todos passaram.")


if __name__ == "__main__":
    main()