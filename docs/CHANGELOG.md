# Histórico de versões — Extensão Hidráulica para IngeTrazo

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Versionamento semântico [SemVer](https://semver.org/lang/pt-BR/).

## [3.11] — 2026-12-14

### Corrigido
- **Registros saíam SEM PREÇO e ficavam fora do orçamento.** O código
  gerado é `registro-<tipo>` (sem o DN), que nunca existe no `CATALOGO` — o
  registro é detectado do eixo, não é item de catálogo. Faltava o ramo de
  busca em `lista_de_materiais`. Agora há `PRECO_REGISTRO` indexado por
  **(tipo, DN)**. Num projeto real, R$ 290,00 de um registro de gaveta × 5
  não estavam entrando no total.
- **«Total por ramal» maior que «Materiais»** no HTML. O laço usava
  `totaisItem(it)`, que multiplica `it.quantidade` — o total **da obra** —
  somando o preço de TODAS as peças do orçamento em **cada** ramal. Agora
  usa `r.pecas[cod]`, a quantidade **daquele** ramal. Com MO = BDI =
  frete = 0, a soma dos ramais passou a bater exatamente com o total de
  materiais.

### Adicionado
- **27 preços cotados** pelo usuário (origem «cotação 12/2026»): curva 135°,
  joelhos com visita e com bucha, tês e Ys de DN150, 8 tês e 11 Ys com
  redução. Zero itens «NC» no catálogo.
- **`verificar_estagios.py`**: confere o HTML nos **três** estágios (fonte →
  embutido no `.py` → instalado no PC) e o `.py` entre trabalho e
  instalado. `--corrigir` faz os dois últimos. Integrado ao `publicar.py`
  como passo 1 — ele **recusa publicar** com estágio defasado.
- **CSV de cotação serve para reimportar.** Ganhou `PrecoAtual` e `Origem`,
  com as **estimativas primeiro** (é o que precisa de cotação). O leitor
  agora localiza as colunas **pelo cabeçalho**, então o mesmo arquivo que
  se baixa, se preenche e se devolve é aceito — antes, reimportar a lista
  de cotação lia a **descrição** como preço.

### Nota sobre a origem dos preços
Três origens, e o usuário precisa distinguir:

| Origem | Itens | Significa |
|---|---|---|
| `SINAPI SP Out/2026` | 94 | composição oficial |
| `cotação 12/2026` | 27 | cotação do usuário |
| `estimativa` / `a confirmar` | 22 | faixa de mercado, **não** cotação |

## [3.10] — 2026-12-12

### Corrigido
- **CI quebrado em Python 3.11** (e 3.10): havia *f-string com aspas duplas
  aninhadas*, sintaxe liberada só no **3.12** (PEP 701). Agora
  `verificar_ci.py` confere a sintaxe nas três versões **antes** da
  bateria, e o CI roda esse passo primeiro — a falha diz a linha exata.
- **A resposta ao inserir uma caixa não era traduzida**: as chaves
  existiam (`m_caixa_ok`, `m_caixa_sem_bitola`, `m_caixa_falhou`), mas o
  código ainda usava texto fixo. O mesmo em 20 outras mensagens do painel.
- **O repositório estava desatualizado**: os assets das tampas e o HTML
  embutido estavam na pasta de trabalho, mas não no `src/`. Entraram.

### Adicionado
- Passo no CI conferindo que o **HTML embutido** e os **5 assets**
  (tampas e ralos) viajam no `.py` — é o que garante o pacote completo
  para quem instala pelo catálogo.
- Seção **Idiomas** no README, com a nota «idioma ≠ norma».
- `fail-fast: false` no CI: uma versão quebrada não cancela as outras,
  e dá para ver o erro realmente.

### Geometria
- Redução e luva de redução com o perfil medido no sólido do usuário
  («resolvido 100x75»): bolsa → corpo maior → angulação → corpo menor →
  bolsa, com os raios de fábrica (1,126 / 1,184 / 1,356 / 1,429).

## [3.9] — 2026-12-12

### Adicionado
- **Tampas e ralos embutidos** como assets da extensão (5 peças, 33,6 KB
  comprimidos): um projeto novo já nasce com a cobertura certa, sem
  depender de o usuário ter o componente na cena.
- **Cotas reais** de comprimento e de bolsa para reduções, buchas e luvas
  (tabelas do fabricante), no lugar do comprimento por fórmula.
- Reduções **excêntricas de esgoto** (50x40 a 150x100) e **buchas de
  redução** completas — antes bucha e luva tinham o mesmo preço.
- Tê com redução **100x40** (ramal DN40 em coletor DN100).

### Corrigido
- O HTML embutido podia ficar **desatualizado**: agora
  `sincronizar_html.py --check` acusa, e `publicar.py` recusa publicar.

## [3.8] — 2026-12-12

### Adicionado
- **Seletor de idioma no painel** (Português / Español / English), que
  troca na hora, sem reiniciar; segue o idioma do IngeTrazo por padrão.
- Nomes de **caixa**, de **camada** e de **ramal** traduzidos.
- **Nomes de arquivo** acompanham o idioma (`presupuesto_hidraulico`,
  `ListaMateriales.html`, `lista_materiales.pdf`) — e não duplicam o
  pacote se a pasta já tiver um de outro idioma.
- PDF e HTML da lista de materiais traduzidos (119 chaves em cada idioma).

### Corrigido
- **O campo de carregar o JSON sumia do HTML**: `data-i18n` num `<label>`
  que continha o `<input>` apagava o próprio campo ao traduzir.
- O PDF não listava **caixas** nem **curvas de transposição**.
- Uma função de tradução chamada `t()` sombreava a variável `t` dos laços.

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
