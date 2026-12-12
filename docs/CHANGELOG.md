# Histórico de versões — Extensão Hidráulica para IngeTrazo

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Versionamento semântico [SemVer](https://semver.org/lang/pt-BR/).

## [3.7] — 2026-12-12

### Adicionado
- **Interface em português, espanhol e inglês.** O idioma vem do IngeTrazo;
  há `definir_idioma()` para trocar em tempo de execução.
- Nomes de **sistema** («Esgoto» / «Desagüe» / «Drainage»), de **peça**
  («Joelho 90°» / «Codo 90°» / «90° elbow») e de **registro** traduzidos.

### Nota de arquitetura
**Idioma ≠ norma.** O idioma muda só o que o usuário lê; as **chaves dos
dados** (`ramal`, `sistema` «AF», tipo «joelho90») continuam em português,
senão os documentos já feitos deixariam de abrir. A escolha de **perfil
normativo** (NBR, ASTM, EN…) será um recurso separado, na próxima etapa.

Tradução faltando cai no inglês e, se nem lá existir, devolve a própria
chave — uma tradução incompleta nunca quebra o painel.

## [3.6] — 2026-12-10

### Adicionado
- **Caixa sifonada, de gordura e de inspeção** (cotas do fabricante Tigre),
  inseridas pelo eixo como os registros — e detectáveis por um **círculo**
  desenhado em planta: o diâmetro vira a bitola.
- Caixa **sifonada girafável** (modelo do fabricante) e **7 entradas + 1
  saída** a 45° na sifonada.
- **Tampa e ralo** reaproveitados do desenho do usuário e acoplados ao
  grupo da caixa, 22 mm acima, com escalonamento pelo centro.
- **Camada própria por tipo** de caixa e cor igual à do esgoto.
- **Preço das caixas** no orçamento (estimativas: ver a nota).

### Corrigido
- Caixa de gordura: cotas C e B são **medidas do topo** (96 e 217 mm); a
  peça saía com a saída acima das entradas e 12 cm fora do eixo.
- Caixa de gordura tinha só **2 entradas** (a saída caía dentro do laço).
- Altura da caixa de inspeção usava o lado da tampa (388) em vez de H=249.
- Tampas e ralos: `A` (lado da tampa) confundia-se com altura.
- O seletor de bitola não recarregava ao trocar o tipo de caixa.

### Nota sobre preços
Os preços das caixas são **estimativas de mercado** — não há composição
pública para essas bitolas. O item sai com origem «estimativa» e deve ser
sobreposto pela cotação do usuário (planilha de preços do HTML).

## [3.5] — 2026-12-09

### Corrigido
- **A extensão escrevia arquivos ao ser carregada.** `_salvar_estado_referencia()`
  copiava o próprio `hidraulica.py` para `restauracao_versao_<versao>/` a cada
  início do IngeTrazo. Era um recurso de desenvolvimento, não de uso: uma
  extensão instalada só deve gravar o que o usuário mandar salvar.
  Agora a chamada está desligada por padrão e só roda com a variável de
  ambiente `HIDRAULICA_DEV=1`. (Apontado pelo mantenedor do catálogo.)

## [3.4] — 2026-12-08

### Adicionado
- **Curva de transposição** no catálogo (DN 20/25/32) e no orçamento,
  com categoria própria na lista, no PDF e no HTML.
- Regra «Peça nova: as sete etapas» na documentação de desenvolvimento.

### Corrigido
- Curva de transposição sumia da lista de materiais: `lista_de_materiais`
  não reconhecia o tipo e caía no ramo dos ramais.
- Categoria `transposicao` aparecia como `peca` (agrupamento errado).

## [3.3] — 2026-12-08

### Alterado
- Geometria da curva de transposição refeita a partir do **eixo desenhado
  pelo usuário** no IngeTrazo (57 vértices): bocas retas, subida suave,
  coroa arredondada e descida espelhada. Escalada proporcionalmente aos
  demais DN.

## [3.2] — 2026-12-08

### Alterado
- Curva de transposição com dois arcos de 90° e coroa reta (modelo
  deduzido das cotas A e R do fabricante).

## [3.1] — 2026-12-08

### Adicionado
- Seletor **lado da curva de transposição** (0/90/180/270°).
- Perfil em arco para a transposição.

### Removido
- Botão «1b · Traçar livre».
- Numeração dos botões de criação de tubulação.

## [3.0] — 2026-12-08

### Adicionado
- **Curva de transposição** (cota de catálogo) inserida pelo eixo.
- Painel reorganizado em quatro seções dobráveis, instruções no alto.

### Removido
- Seção própria «Juntas detectadas» (virou item do resumo).
- Botão «Atualizar resumo».

## [2.8] — 2026-12-08

### Corrigido
- Rosca do tê e do joelho e bucha de latão ficavam escondidas dentro do
  bocal: agora são rebaixo visível (~0,75× o diâmetro da boca).

## [2.7] — 2026-12-08

### Corrigido
- Rosca fêmea movida para **dentro** do bocal (antes ficava à frente dele).

## [2.6] — 2026-12-08

### Adicionado
- **Tê com rosca** (20×½", 25×½", 25×¾", 32×¾") com cotas de fabricante.
- Regra: tê com ramo de ~10 cm a 90° em AF/AQ vira tê com rosca.

## [2.5] — 2026-12-08

### Corrigido
- `COR_BUCHA` apagada por engano ao inserir `FATOR_RAIO`: o gerador do
  joelho com bucha estourava `NameError` e revertia a materialização toda.

## [2.4] — 2026-12-08

### Corrigido
- Curva 90° passou a usar as cotas **A e R do fabricante** em vez de
  `1,5·DN` fixo.

## [2.3] — 2026-12-08

### Corrigido
- «Alternativas da peça» não funcionava com as peças dentro do grupo do
  ramal; a troca deixava a peça antiga (duplicava).

## [2.2] — 2026-12-08

### Corrigido
- Raio da curva 90° era 0,10·DN; agora 1,5·DN.
- «Alternativas da peça» acha a peça mesmo com ela dentro do ramal.

## [2.1] — 2026-12-08

### Corrigido
- **Desempenho**: `pecas_do_documento` levava 2.290 ms e travava o app ao
  traçar linha. Cruzamento de trechos resolvido por álgebra: **1,7 ms**.

## [2.0] — 2026-12-07

### Corrigido
- Tê entre ramais que pararam a poucos centímetros não era gerado.
- Peças desalinhavam do tubo depois de ajuste manual.

### Adicionado
- Fundir pontas próximas (<10 cm) e partir trechos em cruzamentos.
- Sincronizar no ramal os nós usados pelas peças.

## [1.5] — 2026-12-07

### Corrigido
- Registros não apareciam (`NameError: pai`) — a mutação revertia.
- Registro agora entra dentro do grupo do ramal, como as peças.

## [1.4] — 2026-12-07

### Corrigido
- Suavização de arestas não funcionava: o ângulo era fixo em 30° e as
  tampas ficavam duras. Agora **todas** as arestas ficam suaves.

## [1.0] — 2026-12-07 e anteriores

Versões iniciais: contrato de dados v4, eixo como fonte de verdade,
tubo oco fechado, peças adaptativas, catálogo com cotas Tigre, registro
inline, suavização por ângulo, listas por ramal.
