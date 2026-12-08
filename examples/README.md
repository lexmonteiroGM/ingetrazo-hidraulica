# Exemplos

Arquivos para experimentar a extensão sem começar do zero.

## `exemplo_simples.py` — gerar um documento por script

O IngeTrazo expõe a extensão ao seu script interno. Este exemplo cria dois
ramais (água fria e esgoto) e materializa as conexões:

```python
# Cole no painel Python do IngeTrazo (AI Bridge), com um documento vazio
import hidraulica as h

# 1. Água fria: desce, corre e sobe — dois joelhos
nos = [[0, 0, 2.5], [0, 2.5, 2.5], [0, 2.5, 0.1]]

# 2. Cria o ramal a partir dos nós
tool = h.TraçarEixoTool()
# ... ou use o painel: «Seguir linha existente»
```

## `orcamento_hidraulico.json` — lista de exemplo

Resultado de `«Salvar lista de materiais»` num documento de teste. Serve
para abrir `ListaMateriais.html` e ver a página funcionando:

1. abra `src/ListaMateriais.html` no navegador;
2. carregue `examples/orcamento_hidraulico.json`;
3. ajuste mão de obra, BDI e frete.

## `precos_modelo.csv` — planilha de preços

Modelo para preencher e reimportar na página de orçamento:

```csv
Codigo;Preco;Origem
joelho90-25-sold;3.45;SINAPI SP Out/2026
te-reducao-100x50-sold;24.00;Tigre Out/2026
```

## `cotacao_hidraulica.csv` — para pedir preço

Gerado pela própria página («Baixar lista de cotação»). Envie junto com o
pedido ao fornecedor ou a uma IA para pesquisa de preços.

---

## Modelo de exemplo (`.igz`)

Não versionamos `.igz` neste repositório (arquivo binário e específico do
IngeTrazo). Para criar o seu:

1. desenhe uma linha em L (dois trechos);
2. selecione-a e clique **«Tubular linhas selecionadas»**;
3. clique **«Materializar juntas»** — nasce o joelho 90°;
4. salve como `meu_teste.igz`.
