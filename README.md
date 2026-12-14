# Extensão Hidráulica para IngeTrazo

Projete tubulações de **água fria, água quente, esgoto e água pluvial**
dentro do [IngeTrazo](https://github.com/ingelibre/ingetrazo), com:

- conexões **detectadas automaticamente** pelos ângulos do eixo;
- **130 peças** com cotas reais de fabricante (Tigre/Amanco);
- peças **adaptativas** — mudam com o diâmetro, não há malha congelada;
- registros e curvas de transposição **inseridos no eixo**;
- classificação **BIM/IFC** e camadas por sistema;
- **lista de materiais** em JSON/CSV/PDF + página HTML de orçamento.

---

## Instalação

### Pelo catálogo (recomendado, a partir da v3.6)

**Extensões ▸ Gerenciar extensões…** → procure «Hidráulica» → *Instalar* →
reinicie o IngeTrazo.

### Manual

1. Feche o IngeTrazo.
2. Copie `src/hidraulica.py` para a pasta de extensões:

   | Sistema | Pasta |
   |---|---|
   | Windows | `%APPDATA%\ingetrazo\plugins\` |
   | Linux | `~/.local/share/ingetrazo/plugins/` |
   | macOS | `~/Library/Application Support/ingetrazo/plugins/` |

3. Abra o IngeTrazo. O painel **«Hidráulica»** aparece na bandeja lateral.

> A extensão carrega **só na inicialização**. Depois de atualizar, feche e
> reabra o IngeTrazo.

> **Publicando no catálogo:** ver [publicacao/COMO-PUBLICAR.md](publicacao/COMO-PUBLICAR.md)
> e a ficha pronta em [publicacao/hidraulica.toml](publicacao/hidraulica.toml).

---

## Uso rápido

```
1. Desenhe as LINHAS de eixo (ferramenta Linha)
2. Selecione-as → «Tubular linhas selecionadas»
3. «Materializar juntas»  → as conexões nascem pelos ângulos
4. «Salvar lista de materiais» + «Gerar PDF»
```

**Manual completo:** [docs/MANUAL.md](docs/MANUAL.md)

---

## O conceito: o eixo é a verdade

```
dados (eixo, DN, sistema)  →  geometria (tubo, peças)  →  orçamento
```

A extensão guarda `group.ext["hidraulica"]` com nós, trechos e bitolas.
Toda a malha é gerada a partir disso:

- mudar o DN refaz tudo na hora;
- o orçamento mede metro do **eixo**, nunca da malha;
- apagar a malha à mão não perde o dado.

---

## Conexões

| Peça | Sistemas | Bitolas |
|---|---|---|
| Joelho / Curva 90° e 45° | todos | DN 20–110 |
| Tê | todos | DN 20–150 |
| Y | EG, PL | DN 40–150 |
| Tê e Y com redução | todos | 25×20 a 150×100 |
| Luva, luva e bucha de redução | todos | DN 20–110 |
| Joelho com bucha de latão | AF, AQ | DN 20–50 |
| Joelho com rosca | AF, AQ | DN 20–50 |
| Tê com rosca | AF, AQ | 20×½" a 32×¾" |
| Curva de transposição | AF, AQ | DN 20, 25, 32 |
| Joelho com visita | EG, PL | 100×50, 100×40, 150×100 |
| Registro pressão / esfera / gaveta | todos | DN 20–100 |

## Caixas

Inseridas pelo eixo — ou **detectadas por um círculo** desenhado em planta
(o diâmetro vira a bitola).

| Caixa | Bitolas | Cotas do fabricante |
|---|---|---|
| Sifonada | 100×100×50 a 250×230×75 | 8 bocais a 45° (7 entradas + saída abaixo) |
| Sifonada girafável | 100×140×50, 150×170×75 | fecho hídrico F = 50,5 / 65,6 mm |
| Caixa de gordura | 388×415×567 | entradas a 96 mm do topo, saída a 217 mm |
| Caixa de inspeção | 388×458×249 | 4 bocais DN100 perto do fundo |

### Desenhe um círculo para marcar a caixa

```
1. ferramenta Círculo → desenhe Ø150 no local da caixa
2. painel Hidráulica → «Inserir caixa» → clique DENTRO do círculo
   → a bitola sai do diâmetro (Ø150 → sifonada 150x150x50)
```

A cota vertical vem do **eixo do ramal mais próximo**, não do cursor: a
caixa senta onde o tubo chega.

### Tampa e ralo

A extensão **usa o componente que você desenhou** (ex.: `Tampa 300x300`,
`Ralo150x150`) e o acopla **dentro do mesmo grupo**, 22 mm acima. Se a
tampa desenhada for menor que a oficial, é ampliada a partir do centro.

Detalhes: [docs/MANUAL.md § 5.1](docs/MANUAL.md).

---

## Idiomas

A interface fala **português, espanhol e inglês**. O idioma vem do IngeTrazo
e pode ser trocado no seletor do próprio painel, sem reiniciar.

Também acompanham o idioma:

- os **nomes de grupo e de camada** («Drainage · Run 1» / «Desagüe · Ramal 1»);
- os **nomes dos arquivos** (`presupuesto_hidraulico.json`,
  `lista_materiales.pdf`, `ListaMateriales.html`);
- a **página de orçamento** (HTML) e o **PDF**.

> **Idioma ≠ norma.** O idioma muda só o que o usuário lê. As **chaves dos
> dados** continuam em português, para os documentos já feitos abrirem nas
> versões novas. A escolha de **perfil normativo** (NBR / ASTM / EN) é um
> recurso separado, ainda por vir.

---

## Regras automáticas

| Regra | Quando | Resultado |
|---|---|---|
| **Bucha de latão** | joelho AF/AQ + trecho de ~10 cm em ponta livre | joelho com bucha, o trecho sai |
| **Tê com rosca** | tê AF/AQ com ramo de ~10 cm a 90° | ramo roscado |
| **Joelho com visita** | dois DN maiores + um menor axial | joelho com visita |

---

## Estrutura do repositório

```
src/hidraulica.py          a extensão (arquivo único, sem dependências)
src/ListaMateriais.html    página de orçamento (abre no navegador)
data/dimensoes_tigre.json  cotas de catálogo
docs/MANUAL.md             manual de utilização
docs/GEOMETRIA.md          como a geometria foi construída
docs/ORCAMENTO.md          fluxo da lista de materiais
docs/NORMAS.md             referências normativas brasileiras
docs/DESENVOLVIMENTO.md    decisões e armadilhas
tests/test_puro.py         testes do miolo (sem o IngeTrazo aberto)
examples/                  modelo de exemplo
```

---

## Testes

```bash
python tests/test_puro.py
```

Roda sem o IngeTrazo: usa stubs de PySide6 e testa a lógica pura —
detecção de juntas, geometria, catálogo, regras e lista de materiais.

---

## Avisos normativos aplicados

- **NBR 5626** — instalação predial de água fria e quente
- **NBR 5688** — PVC soldável para água
- **NBR 8160** — esgoto e ventilação (ângulo ≤ 45° em horizontal)
- **NBR 10844** — instalações de águas pluviais

---

## Limitações conhecidas

- plantas baixas e isométricas **anotadas** — ainda não;
- verificação de **colisão** entre tubos — só visual;
- avisos da NBR 5626 (pressão, ventilação) — parciais;
- **preços de duas naturezas** — 121 são composição SINAPI ou cotação do
  autor; **50 são estimativa** (faixa de mercado), e a lista **diz a origem
  de cada um**. Confira antes de entregar ao cliente:

  | Origem | Itens | Onde |
  |---|---|---|
  | `SINAPI SP Out/2026` | 94 | catalogo |
  | `cotação 12/2026` | 27 | catalogo |
  | `estimativa` | 10 | caixas |
  | `estimativa` | 18 | registros (tipo × DN) |
  | `a confirmar` | 22 | reduções, buchas, luvas de redução |

- IFC limitado às 16 classes que o IngeTrazo exporta.

**Esta extensão não substitui o projeto de um engenheiro responsável.**

---

## Contribuindo

Sugestões e correções são bem-vindas — abra uma *issue* ou um *pull request*.
Antes de enviar uma peça nova, leia a seção «Peça nova: as sete etapas» em
[docs/GEOMETRIA.md](docs/GEOMETRIA.md).

---

## Licença

GPL-3.0-or-later, a mesma do IngeTrazo.

Cotas de catálogo obtidas de catálogos públicos de fabricante.
Normas citadas são propriedade da ABNT — aqui constam apenas as referências.
