# Extensão Hidráulica para IngeTrazo — Documento de Continuidade

Este arquivo existe para que o trabalho continue mesmo que a janela de
contexto do agente se esgote. Leia-o **antes** de tocar em qualquer arquivo:
ele carrega o que está pronto, o que foi decidido e por quê, e as armadilhas
que já custaram tempo.

Última atualização: **03/12/2026** — pesquisa concluída e skill criada (ver §11).

---

## 11. Pesquisa de 03/12/2026 — o que mudou

Três descobertas que **contradizem** suposições anteriores. Leia antes de
prometer IFC ou orçamento.

### 11.1 O IFC do IngeTrazo não tem classe de tubulação

`core/bim.py` define **16 classes** (`IfcWall`, `IfcSlab`, `IfcColumn`,
`IfcBeam`, `IfcFooting`, `IfcRoof`, `IfcStair`, `IfcRamp`, `IfcDoor`,
`IfcWindow`, `IfcRailing`, `IfcCovering`, `IfcPile`, `IfcMember`, `IfcSpace`,
`IfcReinforcingBar`). `formats/ifc.py:480`: classe fora da lista →
**`IfcBuildingElementProxy`**.

Logo, `g.ifc = {"class": "IfcPipeSegment"}` **não** produz `IfcPipeSegment` no
`.ifc`. O dado fica correto no `.igz` e no painel BIM, mas o export é proxy.

### 11.2 O takeoff do core não mede tubo

`core/takeoff.py` (schema `inge-takeoff` v1) usa `class_quantities`
(área/volume/comprimento/peso) e `METRADO_UNIT` não tem tubulação. Um ramal
sairia como volume de casca, não como metros. **O orçamento precisa de schedule
próprio.**

### 11.3 Existe receptor de orçamento GPL

`ingelibre/ingepresupuestos` — GPL-3.0-or-later, PySide6, SQLite. Importa
**IFC**, **BC3 (FIEBDC-3)**, Excel. Tem ACU, árvore de partidas, metrados, 13
relatórios, Gantt com caminho crítico. É o destino natural do schedule.

### 11.4 A skill do Harness

```
.dsh/skills/ingetrazo-hidraulico/
  SKILL.md
  references/api-ingetrazo.md      # API real, nomes verificados
  references/normas-br.md          # NBR 5626/8160/5688 → regras
  references/dados-e-ifc.md        # schema, IFC, schedule
  references/orcamento.md          # SINAPI, IngePresupuestos, CSV
  references/armadilhas.md         # as 15 armadilhas
```

O DSH descobre skills em `<raiz do projeto>/.dsh/skills/<nome>/SKILL.md`.
Já aparece no catálogo desta sessão.

### 11.5 Normas — o que virou regra

| Regra | Valor | Norma |
|---|---|---|
| Caimento esgoto DN ≤ 75 | ≥ 2% | NBR 8160:1999 |
| Caimento esgoto DN ≥ 100 | ≥ 1% | NBR 8160:1999 |
| Caimento máximo | 5% | NBR 8160:1999 |
| Ângulo central horizontal | ≤ 45° | NBR 8160:1999 |
| Dist. máx. entre inspeções | 25 m (15 m do coletor público; 10 m em ramais) | NBR 8160:1999 |
| Zona de sobrepressão | 40 D montante / 10 D jusante | NBR 8160:1999 |
| Velocidade água | 1–3 m/s | NBR 5626:1998 (**não confirmado** na 2020) |

NBR 5688:2018 é **norma de produto**, não de projeto. NBR 7198:1993 está
**incorporada** à 5626:2020.

### 11.6 Decreto 10.306/2020

1ª fase (1/1/2021) já inclui **instalações hidráulicas** e **extração de
quantitativos**; 2ª fase (1/1/2024) acrescenta **orçamentação**. A extensão
está no escopo legal, não é luxo.

### 11.7 Relatório completo

`docs/PESQUISA-METODOLOGIA.md` — metodologias, tabela de projetos abertos,
arquitetura e roadmap em 7 fatias.

---

## 1. O objetivo

Construir uma extensão para o **IngeTrazo** (modelador 3D push/pull, GPL-3.0,
`github.com/ingelibre/ingetrazo`) que permita desenhar tubulações de água
fria, água quente e esgoto seguindo as normas brasileiras (NBR 5626, NBR 8160,
NBR 5688), e que **alimente um orçamento automático** — quantidades de tubo,
conexões e peças, extraídas do modelo em vez de contadas à mão.

Por que isso importa: o projeto real (`AF.igz`) foi desenhado sem os eixos de
tubulação, e os quantitativos tiveram de sair de uma lista digitada à mão
(`Hidráulica.txt`). A extensão existe para acabar com esse retrabalho.

---

## 2. Onde as coisas estão

| Arquivo / pasta | O que é |
|---|---|
| `.dsh/skills/ingetrazo-hidraulico/` | **A skill do Harness** (SKILL.md + 5 referências) |
| `docs/PESQUISA-METODOLOGIA.md` | Pesquisa de metodologias e projetos abertos |
| `research/ingetrazo-src/` | Clone do repositório do IngeTrazo (fonte da API real) |
| `hidraulica_ext/hidraulica.py` | **A extensão.** ~1.700 linhas, arquivo único. É o que se instala. |
| `hidraulica_ext/README.md` | Resumo de uso e funcionalidades |
| `hidraulica_ext/docs/ARQUITETURA.md` | Como funciona por dentro, decisões e armadilhas |
| `orcamento/gera_orcamento.py` | Gerador do orçamento (lê os JSONs, escreve o HTML) |
| `orcamento/dados_obra.json` | Quantitativos da obra (ramais, conexões, acessórios, louças) |
| `orcamento/precos.json` | Tabela de preços (57 itens), com faixa mín–máx e URL de origem |
| `orcamento_hidraulico.html` | **A saída final** — orçamento único, autossuficiente |
| `Hidráulica.txt` | Lista do projetista — **fonte autoritativa** das quantidades |
| `Aguateste.igz` | Modelo de teste com 3 ramais de água fria |
| `Orçamento2/` | Pasta paralela do proprietário (orçado de cerâmicas) — **não mexer** |

### Onde a extensão é instalada

```
%APPDATA%\ingetrazo\plugins\hidraulica.py
```
No Windows do usuário: `C:\Users\Alexandre\AppData\Roaming\ingetrazo\plugins\`.

O IngeTrazo **só carrega extensões ao iniciar**. Depois de copiar o arquivo,
é preciso fechar e reabrir o aplicativo.

---

## 3. Estado atual — o que funciona

| Funcionalidade | Estado |
|---|---|
| Ferramenta «Desenhar eixo de tubulação» (snap, Enter/duplo clique) | ✅ |
| Setas ←↑→ travam a direção em X / Y / Z | ✅ |
| Campo de medida: comprimento **ou** deslocamento `dx;dy;dz` | ✅ |
| Linha de referência do caminho já desenhado durante o traçado | ✅ |
| Arestas suavizadas (`edge.soft`) — o tubo lê como cilindro liso | ✅ |
| Camada própria por sistema («Hidráulica · Água fria») | ✅ |
| Classificação IFC `IfcPipeSegment` em cada tubo | ✅ |
| **Tubular linhas selecionadas** → um grupo por ramal | ✅ |
| **Seguir linha existente** → eixo segue o caminho da linha, com snap | ✅ |
| Derivação de peças pelos ângulos (curva 45°, joelho 90°) | ✅ |
| Bifurcação dentro do ramal → **Y** por padrão, **Tê** opcional | ✅ |
| Painel lateral com metros e peças por ramal | ✅ |
| **DN por trecho** (`versao` 4) — bitola variável no ramal | ✅ v0.2 |
| **Detecção de juntas por nó** (joelho, curva, Y, tê, redução) | ✅ v0.2 |
| **Proposta de juntas no painel** (uma linha por nó, com DN e norma) | ✅ v0.2 |
| Leitura de documentos v2/v3 sem migrar | ✅ v0.2 |
| **Teste do miolo** `tests/test_puro.py` (dados reais do Aguateste) | ✅ v0.2 |
| Catálogo comercial (`.iglib`) + materialização da junta confirmada | ✅ v0.3 (catálogo em dado; `.iglib` ⬜) |
| Painel com rolagem + seção «Juntas» que fecha | ✅ v0.4 |
| Peça encorpada com soquete + arestas suaves + tubo recua | ✅ v0.4 |
| Peça **oca e fechada** (tampas anulares) + botão Regenerar | ✅ v0.5 |
| Sem torção (transporte paralelo) + T 2,9 cm / tê 5,3 cm + parede interna suave | ✅ v0.6 |
| Versão no título do painel («v0.6») para checar o carregado | ✅ v0.6 |
| Catálogo com esgoto DN75–150 + aviso de junta sem peça | ✅ v0.7 |
| Dimensões escaladas por DN (cotas Tigre/Amanco) + anel de batente | ✅ v0.8 |
| Faces invertidas corrigidas + 24 lados + tê até DN75 | ✅ v0.9 |
| Checagem no Inspetor de Sólidos a cada modificação (skill) | ✅ v0.9 |
| Tubo oco fechado (ramais sound) + 40° nas conexões | ✅ v1.0 |
| Catálogo 15 peças + botão «Alternativas da peça» + Y corrigida | ✅ v1.1 |
| Ponta rosqueável (soldável+rosca) + curva com cota de catálogo + cor/camada herdadas | ✅ v1.2 |
| Junção entre ramais com redução (tê/Y com redução) no inventário | ✅ v1.3 |
| «Materializar juntas» lendo a seleção de ramais (nome curto) | ✅ v1.4 |
| Encontro entre ramais vence o detalhe interno + tê/Y com redução 25×20 e 32×25 | ✅ v1.5 |
| Catálogo com cruzeta + registros inline (pressão/esfera/gaveta) | ✅ v1.6 |
| Manopla orientável em passos de 90° (volante com aro/disco/cubo) | ✅ v1.8 |
| Luvas (bucha de latão + rosca) no inventário + acabamento + fixação + prévia | ✅ v1.9 |
| Proporções dos registros medidas dos componentes (pressão 8,5×8,8×10; gaveta 4,5×5,4×7,5) | ✅ v2.0 |
| Volante vermelho na gaveta + suavização 50° nos registros/luvas | ✅ v2.1 |
| Painel reorganizado + aplicar sistema/DN regenera tubo, peças e registros | ✅ v2.5 |
| Peças DENTRO do grupo do ramal + 35° nas conexões + catálogo 24 itens | ✅ v1.3 |
| Exportador de schedule (JSON/CSV) | ⬜ 2 |

### 11.12 Registros: o que estava quebrado (07/12/2026)

Sintoma: o registro aparecia na prévia, mas ao clicar só o tubo era cortado —
o grupo da válvula não nascia.

**Causa**: `NameError: pai não definido` dentro do `mutate`. O
`SnapshotImport` reverteu a mutação **inteira**, então o grupo da válvula
nunca foi adicionado — mas os dados de `group.ext` já tinham sido gravados
antes do erro (dict mutado fora do undo).

**Correção**:

1. `pai = grupo` antes de usar — o registro entra como **filho** do ramal.
2. `gerar_registro` e `gerar_luva_registro` também usam `_suavizar_tudo`.
3. O registro funciona em qualquer sistema (AF, AQ, EG, PL) — o `dn` vem do
   trecho, não do sistema.

Verificado: registro + 2 luvas criados no Ramal 11 (água fria DN32) e no
Ramal 3 (esgoto DN40), todos sound, dentro do grupo.

**Lição**: erro dentro de `mutate` reverte a geometria mas **não** desfaz um
dict que você mutou antes. Sempre criar o dict novo e atribuir por último.

As regras gerais de geometria ficaram em
`.dsh/skills/ingetrazo-hidraulico/references/geometria-licoes.md`.

**São procedurais**, não malhas guardadas. O que fica no documento é o
parâmetro (`group.ext["hidraulica"]` com `nos`, `trechos`, `dn`); a malha é
regerada a cada mudança. Por isso a regeneração é barata e o orçamento lê
dado, não triângulo.

- **Dentro do grupo do ramal**: as peças e as luvas são FILHAS do grupo do
  ramal (`grupo.children`), não grupos soltos na cena.
- **Suavização**: 35° nas conexões (o usuário verificou que 35° já deixa o
  desenho limpo), 40° no tubo, 55°→35° nas peças.
- **Próximo**: plantas baixas e isométricas com anotações e tabela de
  materiais — por isso as conexões precisam estar suavizadas.

### 11.10 Rollback para v2.6 (06/12/2026)

As tentativas v2.7–v3.3 (concordância, recuo, deslocamento, recuo por
direção) melhoraram peças isoladas mas quebraram outras. Voltamos ao ponto
`restauracao/projeto_2026-12-06/` (v2.6, hash `0624BA8A…56881`).

- Estado anterior ao rollback salvo em
  `hidraulica_ext/hidraulica.py.antes-do-rollback` (v3.3, 173.185 bytes).
- **Não repetir** sem isolar a mudança e testar em arquivo novo.

Lições da pesquisa para a próxima tentativa:

- a concordância na raiz do ramo ajuda, mas o recuo come o ramo no DN menor;
- o recuo do tubo tem de ser **por direção** (cada lado da peça termina distinto);
- o soquete precisa de folga para não fechar anéis coincidentes;
- validar SEMPRE com o Inspetor de Sólidos e comparar com o ponto anterior.

### 11.9 Limitação conhecida: tê/Y não-manifold

O ramo do tê/Y encosta na parede do trecho que passa; a interseção cria
arestas usadas 3 vezes (`over` no Inspetor). Os outros tipos (joelho, curva,
luva, redução) saem estanques. Para fechar de verdade é preciso **costurar**
as superfícies (stitching) — a biblioteca de referência (Tigre) também é uma
montagem de partes, não um sólido único.

### 11.8 Extensão só carrega no startup — o erro mais comum

Em 03/12 as peças novas (Ramal 4) saíram com anéis abertos de novo. Causa: o
IngeTrazo tinha a versão **antiga** em memória; só as peças refeitas pelo
módulo recarregado saíram certas. **Depois de copiar o arquivo, feche e reabra
o IngeTrazo.** O título do painel mostra a versão (`v0.6`) — se não bater com o
arquivo instalado, está rodando código velho.

### Metodologia (mudou na v0.7 — leia)

Desenhar eixo à mão respeitando seta e medida mostrou-se difícil na prática.
O fluxo atual é:

1. Desenhe as **linhas de apoio** (ferramenta Linha do IngeTrazo).
2. Organize: uma linha contínua = um ramal.
3. Escolha:
   - **1 · Seguir linha existente** — clique um ponto de snap sobre a linha; o eixo segue o caminho.
   - **2 · Tubular linhas selecionadas** — selecione várias linhas; cada caminho vira um ramal.
   - **1b · Traçar livre** — só quando o caminho ainda não existe.

### Estrutura criada

```
Água fria · Ramal 1 — DN25          ← grupo (malha dentro, sem contentor)
  camada: Hidráulica · Água fria · Ramal 1
  IFC   : IfcPipeSegment
  ext   : {sistema, dn, nos, trechos, comprimento, ramal, peca_bifurcacao, versao:2}
```

---

## 3b. Regra do joelho com bucha de latão (07/12/2026)

**Quando**: joelho 90° (ou curva 90) em tubulação de **água fria ou água
quente** com um **trecho de ~10 cm** (±3 cm) de um dos lados, terminando numa
**ponta livre** (grau 1).

**O que muda**: a peça passa a ser `joelho90_bucha` — a bucha de latão (fêmea)
fica do lado do trecho curto, onde entram torneira, chuveiro, ducha higiênica
e saídas de pia.

**O trecho de 10 cm SAI**: o tubo daquele lado é eliminado (pedaço menor que
o recuo = trecho não existe), e o aparelho conecta direto na bucha.

- Constantes: `TRECHO_BUCHA = 0.10`, `TOL_BUCHA = 0.03`.
- Catálogo: `joelho90-bucha-{20,25,32,40,50}-sold` (PVC + latão, NBR 5648).
- Geometria: joelho normal + anel de latão (dourado, `COR_BUCHA`) na boca.
- **Não vale** para esgoto/pluvial, nem quando o trecho de 10 cm não é ponta.
- `_aplicar_joelho_bucha`, chamado no fim de `propor_juntas`.
- Coberto por `tests/test_puro.py::teste_joelho_bucha` (6 casos).

---

### 11.14 Ajustes manuais no desenho (07/12/2026)

Ao descer ramais ~10 cm à mão, dois problemas apareceram:

1. **Peças desalinhadas dos tubos** (ramais 1 e 3) — a detecção funde/parte
   trechos **em memória**, mas o `nos`/`trechos` gravado no ramal continuava
   o do desenho. A peça nascia num nó que o tubo não tinha.
   → `_sincronizar_nos_das_pecas` grava os nós usados pelas peças no ramal,
   partindo o trecho no ponto certo (o nó da **peça** é canônico).

2. **Tê entre ramais 4 e 5 não gerado** — eles pararam a 4,5 mm um do outro
   e no meio de trechos (não numa ponta).
   → `_fundir_pontas_proximas` (pontas a <10 cm viram nó) e
   `_partir_por_cruzamento` (parte os trechos no cruzamento, ≤5 mm).

**Três bugs que apareceram no caminho** (todos corrigidos):

| Bug | Efeito |
|---|---|
| `for entrada in ramais` em vez de `_ramais_com_bif` | ajuste ignorado sem erro |
| `_peca_pelos_pontos` devolvia `joelho90_visita` sem olhar DN | tê virou visita |
| `except Exception: pass` escondendo `NameError` (`x` vs `t`) | sincronização falhava calada |

`TOL_ENCONTRO` subiu de 1 cm para 10 cm (ajuste manual), e o cruzamento exige
≤5 mm (não é «passar perto»).

**Estado verificado** no `Hidraulica.igz`: 21 peças, 0 não-sólidas,
**0 peças fora do tubo**, encontros Ramal 1×2 (visita), 1×3 (tê redução),
4×5 (tê).

### 11.15 Travamento ao traçar linha (08/12/2026)

**Sintoma**: ao traçar uma linha o IngeTrazo travava alguns segundos.
**Causa**: nossa. `panel.refresh()` (chamado pelo `on_document_changed`)
chama `propor_juntas` → `derivar_pecas`, e a detecção de cruzamento
amostrava **101×101 pontos por par de segmentos**.

| Função | Antes | Depois |
|---|---|---|
| `pecas_do_documento` | 2.290 ms | **1,7 ms** |
| `propor_juntas` | 2.246 ms | **1,9 ms** |
| `painel.refresh()` | 4.634 ms | **~4 ms** |

**Correção**: `_cruzamento_trechos` por álgebra (menor distância entre dois
segmentos), mais caixa delimitadora por par de ramais e por par de trechos.
Resultado idêntico ao anterior (0 divergências nas 50 comparações).

**Não era geometria**: o tubo (`_por_tubo`) leva 73 ms e só roda em ação
explicita, não no laço de desenho.

Regressão coberta por `tests/test_puro.py::teste_desempenho`.

### 11.16 Curva 90° com as cotas do FABRICANTE (08/12/2026)

A curva gerada saía **menor que a real**: o código ignorava o `R` da tabela
e usava `1,5·DN` fixo. No DN110 dava 165 mm de raio contra **131 mm** de
catálogo.

**Tabela oficial (curva 90° soldável)**, mm:

| DN | A | B | D | R |
|---|---|---|---|---|
| 20 | 49,5 | 28 | 20 | 40 |
| 25 | 78 | 34 | 25 | 64 |
| 32 | 86 | 43 | 32 | 64 |
| 40 | 106 | 52 | 40 | 92 |
| 50 | 131 | 63 | 50 | 112 |
| 60 | 156 | 78 | 60 | 120 |
| 75 | 210 | 85,5 | 75 | 112 |
| 85 | 237 | 97 | 85 | 127 |
| 110 | 306 | 125,5 | 110 | 131 |

**Correção**: `_t_da_peca` e o raio do arco leem `DIMENSOES_TIGRE` primeiro;
a fórmula (`FATOR_RAIO`) fica só como fallback para bitola fora da tabela.
As 9 bitolas batem exatamente com o fabricante (teste
`teste_curva_bate_com_catalogo`).

**Atenção**: `data/dimensoes_tigre.json` é gerado a partir de
`DIMENSOES_TIGRE` (a fonte é o Python). Não edite o JSON à mão nem com
`ConvertFrom-Json`/`ConvertTo-Json` do PowerShell — ele mistura maiúsculas
e minúsculas das chaves (`D`/`d`) e grava `null`.

## 4. Decisões tomadas — não refazer sem motivo

| Decisão | Por quê |
|---|---|
| **Grupo simples, nunca `adopt()`** | `adopt()` torna o grupo uma instância de componente com malha compartilhada — errado para tubulação. Foi a causa de o ramal «não aparecer». |
| **A peça sai do ÂNGULO do ramo, não de preferência** | Ramo a ~90° de um trecho que passa reto = **tê**; ramo a ~45° = **Y**. O corte é 67,5°. A preferência do ramal só desempata Y simétrica (sem par colinear). |
| **Y em esgoto por gravidade** | NBR 8160: a Y conduz o fluxo no sentido do escoamento. É o default quando a geometria não decide. |
| **Tê na ventilação** | Sobe a 90° do coletor — e a geometria já diz tê; a preferência «TE» do ramal fica como reforço. |
| **Ramal é árvore conexa, não caminho linear** | Um ramal que sai para lavatório e caixa acoplada é UM ramal com bifurcação. |
| **Só arestas sem face viram eixo** | Bordas de face na seleção geravam laços falsos de 15 m. |
| **Diâmetros normalizados para DN comercial** | As espessuras do desenho estão fora do padrão ABNT; o orçamento usa DN 20–150. |
| **Avisos da norma não bloqueiam** | O projetista decide. |
| **Orçamento com BDI 30% e frete 5%** | Configuráveis no HTML. |
| **Assento sanitário em linha própria e opcional** | O cliente decide incluir (ver §6). |

---

## 5. Armadilhas já descobertas (não repita)

Cada uma destas custou um ciclo de erro. Todas estão documentadas em
`docs/ARQUITETURA.md`.

1. **`start_point` deve ser `QVector3D`, nunca tupla.** O viewport faz
   aritmética de vetor (`snap.point - start_point`) dentro do laço de eventos
   do Qt. Uma tupla levanta `NotImplementedError` e **travava o aplicativo
   inteiro**.
2. **Não silenciar a ferramenta em `on_value` sem soltar `start_point`.** Se
   `_tool_busy` continuar verdadeiro, o eixo fica travado e o campo de medida
   só responde à primeira medida.
3. **`on_key` deve consumir só Enter.** Setas, Shift, Alt e Esc precisam cair
   para o viewport. Declare `axis_source = True` na classe.
4. **O percurso DFS de ida-e-volta não é o eixo.** Gravar o percurso dobra o
   comprimento (23,3 m em vez de 11,6 m) e infla o grau de cada nó — tudo
   virava «Y». Use `trechos_unicos()` para dados e o percurso só para a
   geometria.
5. **A peça do encontro pertence ao ramal que PASSA (grau ≥ 2), não ao que
   termina.**
6. **O mapeamento de itens do orçamento casa por substring.** Item que não
   casa com nenhum `elif` cai no `else` (ramo da bancada 70x45) e herda preço
   e nota errados. Ao acrescentar item novo, acrescente o ramo dele **antes**
   dos demais.
7. **O IngeTrazo não roda dentro do sandbox de arquivos.** Copiar para
   `%APPDATA%` e gerar PDF exigem aprovação de acesso total. `cmd /c "… > arquivo"`
   funciona onde pipe direto falha.

---

## 6. O orçamento — estado atual

`orcamento_hidraulico.html`, revisão atual:

| Seção | Conteúdo |
|---|---|
| A · Água fria | Tubos DN25, cotovelos, tês, registros, torneiras, cavalete |
| B · Esgoto e pluvial | Tubos DN100/75/50/40, conexões, caixas, ralos |
| C · Serviços e mão de obra | Assentamento, testes, instalação de pontos |
| D · Louças, cubas e bancadas | Vasos, cubas, tanque, bancadas de granito |

### Pontos em aberto do orçamento (o cliente decide)

- **Assento sanitário (D57)** — linha **OPCIONAL**, R$ 95,00 × 4 = R$ 380,00.
  Único item sem lastro em tabela pública: a SINAPI não tem composição avulsa
  de assento. Cotar em loja. O vaso (D50, SINAPI 86888) vem **sem** assento.
- **Bancadas de cozinha** — sem testada, orçadas por m² (R$ 520/m²).
  A bancada em L tem 2,82 m² e **exige emenda de chapa** (chapa usual ~3,00 m).
- **Engate flexível do vaso** (SINAPI 86887, R$ 50,24) — não orçado.

### Regra de lastro (importante)

O orçamento foi construído sobre **SINAPI SP Out/2026** (desonerado) com
complemento de varejo regional. Ao ajustar qualquer preço, **diga a origem**
na observação do item. Item estimado leva a marca `NC` (não confirmado).
Nunca some composição com item que ela já contém (ex.: anel e parafusos dentro
de uma bacia) — foi a origem da dupla contagem que precisou ser desfeita.

### Como regenerar

```powershell
cd D:\projetos\Roney\harness\orcamento
python .\gera_orcamento.py
```
Escreve `../orcamento_hidraulico.html`. Valide sempre procurando `NaN`,
`>None<` e conferindo o balanceamento de `<div>`, `<tr>` e `<td>`.

---

## 7. O que falta fazer (ordem da pesquisa de 03/12 — ver §11)

| Fatia | Entrega | Critério de pronto |
|---|---|---|
| 1 ✅ | Eixo + tubo + ramal + peças por ângulo | `Aguateste.igz` = 5 / 4+2 / 7+1 |
| **2** | **Exportador de schedule** (JSON + CSV) — *próximo passo* | mesmos números do painel, sem digitação |
| 3a ✅ | DN por trecho (`versao` 4) + migração em leitura | `tests/test_puro.py` |
| 3b ✅ | `propor_juntas` + fila de resolução no painel | 20 juntas, com DN e norma |
| 3c ✅ | Catálogo (6 peças) + gerador procedural + materialização | 2 grupos, `IfcPipeFitting`, 96 faces |
| **2** | **Exportador de schedule** (JSON + CSV) — *próximo passo* | mesmos números do painel |
| 3d | Catálogo exportável `.iglib` (compartilhar a biblioteca) | `.iglib` lido e escrito |
| 4 | Regras NBR (esgoto primeiro: caimento, ângulo, inspeção) | aviso com cláusula, não bloqueante |
| 5 | Geometria sólida em bifurcação + redução por DN no ramal | 3D watertight |
| 6 | Reclassificação IFC MEP (opcional, IfcOpenShell) + IDS | `ifctester` sem achado |
| 7 | Pranchas hidráulicas (cotas, marcas, legendas) | PDF por sistema |

Base técnica: `pecas_do_documento(scene)` já devolve tudo o que a fatia 2
precisa; o schedule é a serialização disso, com `GlobalId` e `versao`.

---

## 8. Como testar

### 1) Carregar a extensão no modelo vivo

```python
import sys, importlib.util
path = r"C:\Users\Alexandre\AppData\Roaming\ingetrazo\plugins\hidraulica.py"
spec = importlib.util.spec_from_file_location("hid_chk", path)
mod = importlib.util.module_from_spec(spec); sys.modules["hid_chk"] = mod
spec.loader.exec_module(mod)
r = mod.pecas_do_documento(viewport.scene)
print(r["pecas"], r["por_ramal"])
```
Use **nome de módulo novo a cada execução** (senão fica em cache).

### 2) O que o `Aguateste.igz` deve devolver

| Ramal | Joelhos | Derivações |
|---|---|---|
| 1 | 5 | 1 (tê) |
| 2 | 4 | 2 |
| 3 | 7 | 1 (Y) |

Se os joelhos baterem mas as derivações não, o problema está na contagem de
grau (armadilha 4) ou no dono do encontro (armadilha 5).

---

## 9. Protocolo para retomar

1. Leia este arquivo e `docs/ARQUITETURA.md`.
2. Confirme o estado: `list_documents` (o IngeTrazo está aberto e conectado
   via MCP? A ponte precisa estar ativa em **AI ▸ Bridge**).
3. Confira se o instalado é igual ao do workspace:
   ```powershell
   (Get-FileHash "$env:APPDATA\ingetrazo\plugins\hidraulica.py").Hash -eq |
   (Get-FileHash "hidraulica_ext\hidraulica.py").Hash
   ```
4. **Antes de editar, leia o código real.** Várias falhas nesta história
   vieram de supor nomes de API em vez de ler o fonte do IngeTrazo.
5. Depois de qualquer mudança: rode os testes, copie para `%APPDATA%` e peça
   ao usuário para **reiniciar o IngeTrazo**.

---

## 10. Notas sobre o usuário e o projeto

- O usuário é **Alexandre Monteiro Silva**, Arquiteto Urbanista (CAU
  nº A254804-6), do interior de São Paulo. Os dados dele vão no cabeçalho e no
  bloco técnico do orçamento.
- Ele acompanha tecnicamente e corrige bem: apontou Y-vs-tê na ventilação,
  o travamento das setas, a dupla contagem de peças e o corte da coluna
  «Fonte» na impressão.
- Prefere respostas **honestas sobre limitações** a promessas otimistas.
- Obra: residência unifamiliar, 4 banheiros, 3 pontos de ventilação,
  entrada cavalete SABESP e saída caixa coletora SABESP.
