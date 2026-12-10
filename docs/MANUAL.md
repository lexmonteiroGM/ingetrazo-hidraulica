# Manual de utilização — Extensão Hidráulica para IngeTrazo

Projete tubulações de **água fria, água quente, esgoto e água pluvial**
dentro do IngeTrazo, com conexões detectadas automaticamente pelos ângulos
do eixo, classificação BIM e lista de materiais pronta para orçamento.

> **Versão deste manual:** 3.6 · **IngeTrazo:** 0.6.4.2 ou superior

---

## Sumário

1. [O que a extensão faz](#1-o-que-a-extensão-faz)
2. [Instalação](#2-instalação)
3. [O conceito: o eixo é a verdade](#3-o-conceito-o-eixo-é-a-verdade)
4. [Fluxo de trabalho em quatro etapas](#4-fluxo-de-trabalho-em-quatro-etapas)
5. [O painel, seção por seção](#5-o-painel-seção-por-seção)
6. [As conexões disponíveis](#6-as-conexões-disponíveis)
7. [Regras automáticas](#7-regras-automáticas)
8. [Inserir peças no eixo](#8-inserir-peças-no-eixo)
9. [Lista de materiais e orçamento](#9-lista-de-materiais-e-orçamento)
10. [BIM e IFC](#10-bim-e-ifc)
11. [Problemas comuns](#11-problemas-comuns)
12. [Limitações conhecidas](#12-limitações-conhecidas)

---

## 1. O que a extensão faz

| Recurso | Situação |
|---|---|
| Tubulação por sistema (AF/AQ/EG/PL) | ✅ |
| Conexões detectadas pelos ângulos do eixo | ✅ |
| 125+ peças de catálogo com cotas de fabricante | ✅ |
| Peças adaptativas (mudam com o DN) | ✅ |
| Registros (pressão, esfera, gaveta) inline | ✅ |
| Curva de transposição (o «pulo») | ✅ |
| Lista de materiais em JSON/CSV + PDF | ✅ |
| Página HTML de orçamento | ✅ |
| Classificação IFC | ✅ (16 classes) |
| Plantas baixas e isométricas anotadas | ⬜ ainda não |

---

## 2. Instalação

1. Feche o IngeTrazo.
2. Copie `hidraulica.py` para a pasta de extensões:

   | Sistema | Pasta |
   |---|---|
   | Windows | `%APPDATA%\ingetrazo\plugins\` |
   | Linux/macOS | `~/.local/share/ingetrazo/plugins/` |

3. Abra o IngeTrazo. O painel **«Hidráulica»** aparece na bandeja lateral.
4. Confira a versão no título do painel: **«Tubulação hidráulica · v3.6»**.

> A extensão é carregada **só na inicialização**. Depois de atualizar o
> arquivo, feche e reabra o IngeTrazo — senão roda a versão antiga.

---

## 3. O conceito: o eixo é a verdade

A extensão guarda **dados**, não triângulos:

```json
{
  "sistema": "AF",
  "dn": 25,
  "nos": [[0,0,0], [0,2.5,0], [0,2.5,2.6]],
  "trechos": [{"a":[0,0,0],"b":[0,2.5,0],"dn":25}, ...]
}
```

Toda a geometria — tubo, joelhos, tês, registros — é **gerada a partir
disso**. Três consequências práticas:

- mudar o DN **refaz** tudo, na hora;
- o orçamento lê metro de tubo do eixo, não da malha;
- apagar a malha à mão não perde o dado: «Regenerar peças» refaz.

**Nunca edite a malha esperando que o dado mude.** Mude o dado.

---

## 4. Fluxo de trabalho em quatro etapas

### 4.1 Desenhe as linhas de eixo

Use a ferramenta **Linha** do IngeTrazo. As linhas são o caminho da tubulação.

- **uma linha contínua = um ramal**
- desenhe nos planos XY, XZ ou no espaço — o eixo pode subir
- para uma junção, deixe as linhas **se tocarem** (ou a menos de 10 cm)

### 4.2 Selecione as linhas e tubule

No painel, seção **«1 · Criar tubulação»**:

1. escolha o **sistema** (Água fria, Água quente, Esgoto, Água pluvial);
2. escolha o **DN**;
3. selecione as linhas na viewport;
4. clique **«Tubular linhas selecionadas»**.

Cada caminho vira um grupo `Sistema · Ramal N`, com camada e IFC próprios.

> **Alternativa:** «Seguir linha existente» — clique sobre uma linha
> desenhada e o eixo a segue, ponto de snap por ponto de snap.

### 4.3 Crie as conexões

As conexões são **detectadas automaticamente** pelos ângulos:

- 90° → **joelho** ou **tê**
- 45° → **curva** ou **Y**
- mudança de bitola → **redução**

Na seção **«2 · Conexões e juntas»**, clique **«Materializar juntas»**.

As peças nascem **dentro do grupo do ramal** (na árvore elas aparecem como
filhas), com a cor e a camada do ramal.

### 4.4 Gere a lista

Seção **«4 · Listas e orçamento»**:

- **«Salvar lista de materiais»** → JSON + CSV na pasta do `.igz`;
- **«Gerar PDF»** → `lista_materiais.pdf` na mesma pasta.

---

## 5. O painel, seção por seção

No alto ficam as **instruções**. Abaixo, quatro seções dobráveis:

### 1 · Criar tubulação
Sistema + DN, «Tubular linhas selecionadas», «Seguir linha existente»,
e «Aplicar sistema/DN ao(s) ramal(ns) selecionado(s)» — este último muda
o sistema e o DN de ramais **já criados** e regenera tudo.

### 2 · Conexões e juntas
- **Materializar juntas** — cria as peças detectadas;
- **Regenerar peças** — apaga e refaz com a geometria atual (usar depois de
  atualizar o catálogo);
- **Alternativas da peça** — troca joelho ↔ curva, tê ↔ Y, e adiciona as
  variantes com bucha/rosca. Selecione o **ramal** e o painel pergunta qual
  peça trocar;
- **Bifurcação deste ramal** — Y (padrão em esgoto) ou tê (ventilação).

### 3 · Inserir peça no eixo
- **Registro** — pressão, esfera ou gaveta. Escolha o **lado da manopla**
  (0/90/180/270°), acabamento e fixação;
- **Curva de transposição** — o «pulo» sobre outra tubulação. Escolha a
  bitola e o **lado** (0/90/180/270°);
- **Caixa** — sifonada, de gordura ou de inspeção (ver 5.1).

Clique no botão e depois **clique sobre o eixo** do ramal.

### 5.1 Caixas (sifonada, gordura, inspeção)

As caixas **não** nascem dos ângulos do eixo: elas são objetos próprios,
colocadas num ponto, e a tubulação chega nelas.

**Como inserir**

1. na seção **3**, escolha a **Caixa** (sifonada, gordura ou inspeção);
2. escolha a **bitola** — a lista muda conforme o tipo;
3. clique **«Inserir caixa»**;
4. **clique no local**. A cota vertical vem do **eixo do ramal mais
   próximo** (até 40 cm): a caixa senta exatamente na cota em que o tubo
   chega, e não na cota do cursor.

**O círculo como marcador em planta** ⭐

O jeito mais rápido é **desenhar um CÍRCULO** no local, com a ferramenta
*Círculo* do IngeTrazo, e depois mandar inserir a caixa:

1. desenhe o **círculo** no ponto da caixa, com o diâmetro do **corpo**
   dela (ex.: Ø150 para uma caixa sifonada de 150);
2. escolha o tipo de caixa;
3. clique **«Inserir caixa»** e clique **dentro do círculo**.

O diâmetro do círculo vira a bitola — não é preciso escolher na lista.

| Círculo desenhado | Bitola escolhida |
|---|---|
| Ø 100 mm | caixa sifonada 100×100×50 |
| Ø 150 mm | caixa sifonada 150×150×50 |
| Ø 250 mm | caixa sifonada 250×172×50 |
| Ø 300 mm | caixa de inspeção / gordura (se a lista for dela) |

A tolerância é de 15 mm, para o traço à mão.

**Onde a caixa fica**

- **sifonada** — 8 bocais a 45°: 7 entradas na cota do eixo e a **saída
  abaixo** delas (o desnível que a caixa impõe ao ramal);
- **gordura** — 3 entradas (DN50 no alto, duas DN75 nas laterais) e a
  saída DN100 **217 mm abaixo do topo** (tabela do fabricante);
- **inspeção** — 4 bocais de DN100 a 90°, **perto do fundo** (peça rasa,
  H = 249 mm).

Os bocais são **12% maiores** que o tubo, para abraçar a tubulação.

**Tampa e ralo** — saem do seu desenho

A extensão **usa o componente que você desenhou** e o coloca 22 mm acima
da caixa, **dentro do mesmo grupo**:

| Caixa | Recebe |
|---|---|
| sifonada | **ralo** (`Ralo100x100`, `Ralo150x150`) |
| gordura, inspeção | **tampa** (`Tampa 300x300`, `Tampa 388x388`) |

Se a tampa desenhada for menor que a oficial, ela é **ampliada a partir do
centro** até cobrir o lado da tabela (até 1,5×). Se não houver tampa
desenhada, a caixa é criada sem ela — sem erro.

**Camada e orçamento**

Cada tipo tem a **sua camada** (`Esgoto · Caixas sifonadas`, `Esgoto ·
Caixas de gordura`, `Esgoto · Caixas de inspeção`) e a **cor do esgoto**.
No orçamento entram como categoria **Caixa**, com a bitola e o DN da
saída.

### 4 · Listas e orçamento
JSON/CSV e PDF, sempre gravados **na pasta do arquivo `.igz`**.

---

## 6. As conexões disponíveis

| Peça | Sistemas | Bitolas |
|---|---|---|
| Joelho 90° | todos | DN 20–110 |
| Curva 90° (raio longo) | todos | DN 20–110 |
| Joelho 45° | todos | DN 20–110 |
| Curva 45° | todos | DN 20–110 |
| Tê | todos | DN 20–150 |
| Y | EG, PL | DN 40–150 |
| Tê com redução | todos | 25×20 a 150×100 |
| Y com redução | EG, PL | 100×32 a 150×100 |
| Luva, luva de redução, bucha de redução | todos | DN 20–110 |
| **Joelho com bucha de latão** | AF, AQ | DN 20–50 |
| **Joelho com rosca** | AF, AQ | DN 20–50 |
| **Tê com rosca** | AF, AQ | 20×½", 25×½", 25×¾", 32×¾" |
| **Curva de transposição** | AF, AQ | DN 20, 25, 32 |
| **Joelho com visita** | EG, PL | 100×50, 100×40, 150×100 |
| Cruzeta | todos | DN 20–60 |

**Caixas** (inseridas pelo eixo, ver 5.1):

| Caixa | Bitolas | Cotas (mm) |
|---|---|---|
| Sifonada | 100×100×50 a 250×230×75 | tabela do fabricante |
| Sifonada girafável | 100×140×50, 150×170×75 | F = fecho hídrico |
| Gordura | 388×415×567 | H=567, C=96, B=217 |
| Inspeção | 388×458×249 | H=249, DN=100 |

Todas com **cotas de catálogo de fabricante** (Tigre/Amanco), não inventadas.

---

## 7. Regras automáticas

A extensão aplica três regras sozinha. Elas economizam muito tempo, mas vale
saber que existem:

### 7.1 Joelho com bucha de latão
Um **joelho 90°** em água fria ou quente, com um **trecho de ~10 cm**
(±3 cm) de um dos lados terminando em ponta livre, vira **joelho com bucha
de latão** — a bucha fica do lado do trecho curto, e o trecho **sai** (o
aparelho entra direto na bucha).

É o terminal de torneira, chuveiro, ducha e saída de pia.

### 7.2 Tê com rosca
Um **tê** cujo ramo é um **trecho curto de ~10 cm** a 90° em água fria ou
quente vira **tê com rosca**: os dois lados soldáveis e o ramo roscado.

### 7.3 Joelho com visita
Dois tubos de **maior** diâmetro formando o cotovelo + um **menor** entrando
axialmente vira **joelho com visita**.

---

## 8. Inserir peças no eixo

Registros e curvas de transposição **não são detectados** — você os insere.

1. escolha o tipo, o lado e o acabamento;
2. clique no botão (a ferramenta é ativada);
3. **clique sobre o eixo** do ramal — a peça parte o trecho e ocupa o vão;
4. o tubo recua meia peça de cada lado, automaticamente.

A prévia aparece enquanto você move o mouse.

---

## 9. Lista de materiais e orçamento

### 9.1 O que sai

| Arquivo | Conteúdo |
|---|---|
| `orcamento_hidraulico.json` | **a fonte** — alimenta o HTML e a IA |
| `orcamento_hidraulico.csv` | abre no Excel (`;`, decimal ponto) |
| `lista_materiais.pdf` | impressão A4 paisagem |
| `ListaMateriais.html` | página de orçamento (cópia ao lado) |

Tudo na **pasta do `.igz`**.

> **O que a extensão grava no seu computador**
>
> Só estes quatro arquivos, e **só quando você clica no botão** que os gera.
> O carregamento da extensão **não escreve nada**: sem pedir, ela não cria,
> não copia e não apaga arquivo nenhum. Também não usa rede nem executa
> outros programas.
>
> (Existe um modo de desenvolvimento que faz cópias de segurança do próprio
> código a cada início, para quem trabalha na extensão. Ele só liga com a
> variável de ambiente `HIDRAULICA_DEV=1`; na instalação normal, nunca
> acontece.)

### 9.2 O que a lista traz

- **tubo** por sistema e DN, em metros, **com nº de barras de 6 m** e peso/m;
- **conexões**, **registros**, **luvas** e **transposições** em `un`;
- **por ramal**: comprimento, barras e as peças daquele ramal;
- item sem preço sai como `NC` — **nunca zero inventado**.

### 9.3 A página HTML

Abra `ListaMateriais.html` no navegador (não precisa de servidor):

1. carregue o `orcamento_hidraulico.json`;
2. opcionalmente carregue uma planilha de **preços** (JSON ou CSV);
3. ajuste **mão de obra %**, **BDI %** e **frete %**.

Mostra materiais por tipo com subtotais, por sistema, por ramal e o resumo
financeiro. Clique em qualquer preço para editar (fica guardado no navegador).

### 9.4 Pesquisar preços com uma IA

Na página há dois botões:

| Botão | Arquivo | Uso |
|---|---|---|
| Baixar lista de cotação | `cotacao_hidraulica.csv` | mande junto com o pedido |
| Baixar modelo de preços | `precos_modelo.csv` | volta preenchido e é carregado |

O modelo traz `Codigo;Preco;Origem`. Preencha e devolva — a página importa.

Formato JSON aceito:

```json
{"joelho90-25-sold": 3.45,
 "te-reducao-100x50-sold": {"valor": 24.0, "origem": "Tigre Out/2026"}}
```

---

## 10. BIM e IFC

Cada ramal recebe:

- **camada** própria por sistema (`Água fria`, `Esgoto`…);
- **classificação IFC** — `IfcPipeSegment` para tubo, `IfcPipeFitting` para
  conexão, `IfcValve` para registro;
- **propriedades** por DN, sistema e comprimento.

Exporte com **Arquivo ▸ Exportar ▸ IFC**.

> Limitação: o IngeTrazo exporta 16 classes IFC; as demais saem como
> `IfcBuildingElementProxy`.

---

## 11. Problemas comuns

### «A junção não apareceu»
1. As linhas se tocam? Precisam estar a menos de **10 cm**.
2. Você clicou em **«Materializar juntas»**? A detecção só *propõe*.
3. Selecione só os ramais certos — com seleção ativa, materializa neles.

### «A peça não encosta no tubo»
Clique **«Regenerar peças»**. O tubo recua até a boca de cada peça; se
alguma peça estiver fora do eixo, regenerar corrige.

### «Mudei o DN e a geometria não mudou»
Use **«Aplicar sistema/DN»** (seção 1), não só o seletor. O seletor muda
só o dado; o botão regenera a geometria.

### «O painel parece antigo»
Feche e reabra o IngeTrazo. A extensão só carrega na inicialização.

### «A peça ficou duplicada»
Clique **«Regenerar peças»** — ele apaga em todos os níveis e recria.

---

## 12. Limitações conhecidas

Sejamos honestos sobre o que ainda não está pronto:

- **plantas baixas e isométricas anotadas** — não implementadas;
- **verificação de colisão entre tubos** — não implementada (só a visual);
- **avisos da NBR 5626** (ventilação, pressão, golpe de aríete) — parciais;
- **preços** — muitos marcados `NC` (não confirmados); confira antes de
  entregar ao cliente;
- **dicotomia Y × tê** em bifurcação interna de um mesmo ramal: a regra
  automática do tê com rosca só atua quando as linhas são **ramais
  diferentes**;
- **IFC** limitado a 16 classes.

---

## Licença e créditos

Extensão desenvolvida para uso profissional em projeto hidráulico.
Cotas de catálogo: Tigre/Amanco (catálogos públicos). Normas citadas:
NBR 5626, NBR 5688, NBR 8160.

**Não substitui o projeto de um engenheiro responsável.**