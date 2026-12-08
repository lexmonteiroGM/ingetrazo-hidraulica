# Como fazer a geometria funcionar (lições de 06–07/12/2026)

Estas são as descobertas que levaram a extensão de "peças quebradas" a peças
que encostam no tubo, fecham e suavizam. **Leia antes de mexer em geometria.**

## 1. Toda peça precisa fechar em si (watertight + manifold)

- Casca **oca e fechada**: parede externa + interna (invertida) + **tampas
  anulares** nas pontas. Sem tampa, o Inspetor acusa `open`.
- O **trecho que passa** é UMA peça contínua (não duas hastes): hastes
  opostas geram tampas coincidentes no nó → `over` (não-manifold).
- **Faces invertidas**: construímos de dentro para fora; inverta a ordem dos
  vértices (`list(reversed(f))`) ao adicionar.

Verificar SEMPRE com o Inspetor de Sólidos, inclusive nas peças **filhas**
(ver `verificacao.md`).

## 2. Suavização: o que realmente funciona

O critério de `_suavizar_trecho` (ângulo + comprimento) **deixa as tampas
planas duras** — o usuário quer a peça inteira lisa. Então:

```python
def _suavizar_tudo(mesh):
    for e in list(mesh.edges):
        e.soft = True
```

Chamamos no fim de `gerar_peca`, `gerar_registro` e `gerar_luva_registro`.
Resultado: **100% das arestas suaves**. É o mesmo que o usuário faz à mão
(selecionar a peça e aplicar a suavização).

**Cuidado**: `_suavizar_trecho` tinha o `30°` fixo no corpo e ignorava o
parâmetro `ang_max`. Se mexer nele, confira que o ângulo é o passado.

## 3. O tubo recua até a boca da peça

- O recuo é **por NÓ** (`_cortes_do_inventario` → `_por_tubo(..., cortes)`):
  `T` = `_t_da_peca(dn, tipo)`.
- O inventário **tem de varrer os filhos**: as peças ficam DENTRO do grupo
  do ramal, e olhar só a raiz devolvia vazio → tubo atravessava a peça.
- O recuo é limitado a 45% do trecho (não inverte trechos curtos).

## 4. Só a parede INTERNA avança no ramo (`_cone_oca_in`)

No tê/Y, `pa` é a boca externa e `pa_in` onde a parede interna começa — a
interna avança para dentro do corpo (contrafuro), proporcional ao DN.
A externa fica na boca.

## 5. Peças e registros são FILHOS do grupo do ramal

```python
pai.children.append(g)     # g = peça/registro/luva
```

Regenerar precisa **limpar em todos os níveis** — senão duplica:

```python
def _limpa(grupos, prof=0):
    for g in list(grupos):
        if é peça/luva: grupos.remove(g); continue
        if prof < 6: _limpa(g.children, prof + 1)
```

## 6. Undo: não mute o dict antigo

`SnapshotImport` restaura a composição, **não o conteúdo** de um dict que ele
não criou. Faça `novo = dict(d)` e `group.ext = {KEY: novo}`.

## 7. Armadilhas de API

| Erro | Consequência |
|---|---|
| `QVector3D(*v)` quando `v` já é `QVector3D` | `TypeError` — trate os dois casos |
| `NameError` de variável no `mutate` | a mutação inteira é revertida em silêncio; o registro é gravado mas a peça não |
| `Tool` sem `on_deactivate` | `Can't instantiate abstract class` |
| dicionário mutado fora do undo | dado fantasma no documento |

## 9. Junções que «desaparecem» quando o desenho é ajustado à mão

Três casos, cada um com a sua correção (`derivar_pecas`):

| Caso | Sintoma | Correção |
|---|---|---|
| Ramal fora do encosto | junção some | `_fundir_pontas_proximas`: pontas de ramais **diferentes** a menos de `TOL_ENCONTRO` viram UM nó (ponto médio) |
| Ramal cruza outro no meio | nunca houve nó ali | `_partir_por_cruzamento`: parte os dois trechos no ponto do cruzamento |
| Peça em nó que o tubo não tem | peça «desalinha» | `_sincronizar_nos_das_pecas`: grava no ramal os nós que as peças usaram |

**Três armadilhas que custaram caro:**

1. **`ramais = _ramais_com_bif`** — depois de ajustar a lista, ela tem de ser
   atribuída de volta: `for entrada in ramais` usava a **versão original** e
   todo o ajuste era ignorado sem erro.
2. **Cruzamento exato demais** — exigir distância ≤ 2 mm perdia o caso real
   (4,5 mm). Use **5 mm**.
3. **Partir em cima de um nó que já existe** — cria grau 3 falso (um joelho
   virava tê). `_tem_no_em()` barra isso.
4. **`except Exception: pass` escondia `NameError`** — a sincronização
   falhava calada e a peça ficava fora do tubo. Ao depurar, remova o guarda
   ou registre a exceção.

## 10. Desempenho: a detecção roda a CADA evento

`panel.refresh()` chama `pecas_do_documento` → `derivar_pecas`. Se a
detecção for lenta, **o app trava ao traçar linha**, a cada clique.

**Meça antes de supor** (no documento real):

```python
import time
t0 = time.perf_counter(); mod.pecas_do_documento(scene)
print(round((time.perf_counter()-t0)*1000, 1), "ms")
```

**Medição real (07/12/2026):** `pecas_do_documento` levava **2.290 ms**;
`refresh()` do painel, **4.634 ms**. O culpado: `_cruzamento_trechos` fazia
**101×101 = 10.201** amostras por par de segmentos.

**Correção** — cruzamento por **álgebra** (ponto de menor distância entre
dois segmentos, caso clássico de Ericson), O(1) por par, mais caixa
delimitadora para pular pares que nem se aproximam:

| | antes | depois |
|---|---|---|
| `pecas_do_documento` | 2.290 ms | **1,7 ms** |
| `propor_juntas` | 2.246 ms | **1,9 ms** |

Resultado **idêntico** (0 divergências) — só o método mudou.

**Regra**: amostragem em laço aninhado nunca; se precisar de distância
entre segmentos, resolva por álgebra. Há teste de regressão
(`teste_desempenho`, limite 400 ms para 96 trechos).

## 11. Verificação antes de dizer "pronto"

1. `tests/test_puro.py` (miolo, sem app).
2. Inspetor de Sólidos em **todas** as peças (varrendo filhos) e nos ramais.
3. Medir: boca da peça × ponta do tubo (devem coincidir).
4. `soft == len(edges)` em cada peça.