# Normas brasileiras — o que vira regra de software

Avisos **informativos, nunca bloqueantes**. A extensão sugere; o arquiteto
decide. Severidade: `informativo` (padrão) | `atencao` (fora do usual) |
`erro` (impossível — só com confirmação do usuário).

## Normas

| Norma | Edição | Título | Natureza |
|---|---|---|---|
| **NBR 5626** | 2020 (2ª ed., ver. corr. 30.09.2020) | Sistemas prediais de água fria e água quente — Projeto, execução, operação e manutenção | **Projeto** |
| **NBR 8160** | 1999 (confirmada 2022) | Sistemas prediais de esgoto sanitário — Projeto e execução | **Projeto** |
| **NBR 5688** | 2018 (3ª ed.) | Tubos e conexões de PVC-U para água pluvial, esgoto e ventilação — Requisitos | **Produto** — não gera regra de projeto |
| NBR 7198 | 1993 | Água quente | **Incorporada à 5626:2020** — não citar como vigente |
| NBR 12266 | 1992 | Valas para assentamento de tubulação | Projeto/execução de vala |
| NBR 12721 | 2006 (corr. 2021) | Avaliação de custos unitários (CUB, rateio) | Orçamento |
| NBR 15965 (série, 7 partes) | -1:2011(2019) … -7:2015(2019) | Classificação da informação da construção | Codificação |
| NBR 16636-1 | 2017 | Projetos arquitetônicos — diretrizes | **Não é BIM** |
| ISO 19650-1…6 | 2018–2025 | Gestão da informação BIM | Entrega/CDE |
| ISO 16739-1 | 2024 | IFC (IFC4.3 Add2) | Formato |

## Regras implementáveis (com origem)

### Esgoto — NBR 8160:1999

| Regra | Valor | Cláusula |
|---|---|---|
| Declividade mínima, DN ≤ 75 | **2%** | 4.2.3.2 / 4.2.5.2 |
| Declividade mínima, DN ≥ 100 | **1%** | 4.2.3.2 / 4.2.5.2 |
| Declividade máxima | **5%** | 4.2.3.2 |
| Ângulo central em trecho horizontal | **≤ 45°** | 4.2.3.3 |
| Ângulo entre horizontal e vertical | **≤ 90°** | 4.2.3.4 |
| Distância máx. entre dispositivos de inspeção | **25 m** | 4.2.6.2 |
| Dist. máx. coletor predial → inspeção mais próxima | **15 m** | 4.2.6.2 |
| Dist. máx. em ramais (bacia, caixa de gordura, sifonada) | **10 m** | 4.2.6.2 |
| Zona de sobrepressão a montante de desvio | **40 diâmetros** | 4.2.4.3 |
| Zona de sobrepressão a jusante de desvio | **10 diâmetros** | 4.2.4.3 |
| Diâmetro de tubo de queda | **50 / 75 / 100 / 150** | Tab. B.5 |
| Ventilação | **método** (Anexo C primária, Anexo D secundária) — não há constante única | Anexos C/D |

Vazões unitárias (Tab. B.4), L/s: bacia c/ caixa **0,96**; válvula de descarga
**1,70**; banheira **0,90**; bidê **0,40**; chuveiro **0,20**; lavatório
**0,15**; pia **0,25**; tanque **0,25**; máquina de lavar **0,30**;
mictório **0,15 / 0,50**.

### Água fria/quente — NBR 5626:2020

| Regra | Valor | Situação |
|---|---|---|
| Velocidade | **1 a 3 m/s** | citado para a 1998; **não confirmado** na 2020 |
| Diâmetro mínimo por aparelho | — | **não confirmado** (texto pago) |
| Distância máx. entre registros | — | **não confirmado** |
| Profundidade mínima de vala | — | **não confirmado** (ver NBR 12266) |

Consequência prática: **não implementar** regra numérica de água fria sem
confirmar o texto da 5626:2020. Deixar a regra como dado configurável, com
a origem preenchível.

### Valas — NBR 12266:1992

Cobrimento = diferença de nível entre terreno e geratriz superior (3.13).
Valores mínimos **não confirmados** → configurável.

## Classificação BIM — NBR 15965

Código = **prefixo da tabela + pares de dígitos**.

| Tabela | Conteúdo |
|---|---|
| 0M / 0P | Materiais / Propriedades |
| 1D / 1F / 1S | Disciplinas / Fases / Serviços |
| 2C / 2N / 2Q | Produtos / Funções / Equipamentos |
| 3E / 3R | Elementos / Resultados |
| 4A / 4U | Espaços / Unidades |
| 5I | Informações |

Exemplos: `1D 21 31 17 11 00 00` = "Engenharia de instalações hidráulicas";
`3E 21 31 17 11 00 00` = elemento correspondente.

A tabela pública para hidráulica **não está confirmada** (consulta ABNT
on-line). Guardar o código como campo livre no ramal
(`group.ext["hidraulica"]["classificacao"]`), não como constante.

## BIM no Brasil — Decreto 10.306/2020

| Fase | Início | Conteúdo |
|---|---|---|
| 1ª | 1/1/2021 | projetos de **instalações hidráulicas**, detecção de interferências, extração de quantitativos, documentação gráfica |
| 2ª | 1/1/2024 | **orçamentação** |
| 3ª | 1/1/2028 | gestão e manutenção |

Art. 6º, II exige **formato aberto (não proprietário)** → IFC/ISO 16739-1:2024.

Leitura: a extensão está exatamente no escopo da 1ª e 2ª fases (quantitativo +
orçamento). Não é luxo, é aderência.

## Regras que NÃO existem (evitar inventar)

- "Comprimento máximo de ramal sem ventilação" — a 8160 usa **método**, não constante.
- "DN mínimo universal por aparelho" — depende do aparelho e da norma de água.
- Código "10 02 10 10" — **não** é formato NBR 15965; origem não confirmada.
- NBR 7198 como norma vigente — incorporada à 5626:2020.
- NBR 16636 como norma de BIM — é projeto arquitetônico.

## Como implementar

Cada regra é um registro de dados, não código espalhado:

```python
REGRA = {
  "id": "esgoto-caimento-min",
  "norma": "NBR 8160:1999",
  "clausula": "4.2.3.2",
  "teste": lambda ramal: cascata_minima(ramal) >= 0.02,
  "severidade": "atencao",
  "texto": "Ramal {ramal}: caimento {v:.1%} abaixo de 2% (DN ≤ 75).",
}
```

Assim a norma pode ser corrigida sem tocar o motor, e cada aviso carrega a
cláusula que o gerou.

## Fontes

- Decreto 10.306/2020 — planalto.gov.br
- NBR 8160:1999 (texto integral) — professor.pucgoias.edu.br (PDF)
- NBR 5626:2020 — buscanormas.com.br (metadados)
- NBR 5688:2018 — normas.com.br / CBIC
- NBR 15965 — cbic.org.br (apresentação do sistema)
- SINAPI — caixa.gov.br / ibge.gov.br (metadados; portal 403)
- ISO 19650 / IFC — wikipedia.org (metadados)

**Atenção:** ABNT Catálogo não pôde ser lido (captcha). Anos e edições vêm de
índices secundários — **confirmar na ABNT** antes de travar uma regra em lei.