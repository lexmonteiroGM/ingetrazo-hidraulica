# Orçamento hidráulico — como funciona

Três peças soltas que se ligam:

```
IngeTrazo (extensão)  →  orcamento_hidraulico.json  →  ListaMateriais.html
                         orcamento_hidraulico.csv        (apresentação)
```

## 1. Gerar os dados (dentro do IngeTrazo)

Painel **Hidráulica** → **«Salvar lista de materiais (JSON/CSV)»** e
**«Gerar PDF da lista de materiais»**.

Tudo é gravado **na mesma pasta do arquivo `.igz`**:

| Arquivo | Para quê |
|---|---|
| `orcamento_hidraulico.json` | **a fonte** — o HTML lê, a IA consulta |
| `orcamento_hidraulico.csv` | abrir no Excel (`;`, decimal ponto) |
| `lista_materiais.pdf` | impressão (A4 paisagem) |
| `ListaMateriais.html` | copiado ao lado, para abrir com um duplo clique |

> O caminho vem de `app.window._current_path` (a janela), que pode ser um
> `pathlib.Path` — trate com `os.fspath`. `scene.path` **não existe** e
> `viewport.windowFilePath()` vem vazio. Documento nunca salvo → vai para
> `Documentos`.

### O que sai

- **Tubo** por sistema e DN, em metros + **nº de barras de 6 m** + peso/m.
- **Conexões**, **registros** e **luvas** contados em `un`, com código
  comercial e preço de origem.
- **Por ramal**: comprimento, barras e as peças daquele ramal.
- Itens sem preço saem `"NC"` (não confirmado) — nunca zero inventado.

## 2. Apresentar (`ListaMateriais.html`)

Arquivo **único**, sem servidor e sem internet. Abre no navegador e:

1. **Carregue** o `orcamento_hidraulico.json`;
2. opcionalmente, carregue uma **planilha de preços** (JSON ou CSV);
3. ajuste **mão de obra %**, **BDI %** e **frete %**.

Mostra: materiais por tipo (com subtotais), por sistema, por ramal e o
resumo financeiro — com **Imprimir/PDF**.

- Clique num **preço** para editá-lo; fica guardado no navegador.
- O botão **«Ver exemplo»** funciona sem o IngeTrazo.

## 3. Deixar a IA pesquisar preços

O HTML gera dois arquivos para isso:

| Botão | Arquivo | Uso |
|---|---|---|
| Baixar lista de cotação | `cotacao_hidraulica.csv` | mande junto com o pedido de preço |
| Baixar modelo de preços | `precos_modelo.csv` | volta preenchido e é carregado no HTML |

O `cotacao_hidraulica.csv` traz `Codigo;Descricao;Sistema;DN;Unidade;Quantidade`
— o mínimo para pesquisar. O `precos_modelo.csv` traz
`Codigo;Preco;Origem`: preencha e devolva; o HTML aceita JSON **ou** CSV.

Formato JSON de preços aceito:

```json
{"joelho90-25-sold": 3.45,
 "te-reducao-100x50-sold": {"valor": 24.0, "origem": "Tigre Out/2026"}}
```

## 4. Onde mexer nos valores

| O quê | Onde |
|---|---|
| Preço de uma conexão | `CATALOGO` → `preco.valor` e `preco.origem` |
| Preço do tubo por DN | `PRECO_TUBO` (`(sistema, dn)` → R$/m) |
| Tamanho da barra | `BARRA_LEN` (6 m) |
| Peso por metro | `PESO_TUBO_KGM` |

## 5. Regras que não se quebram

- O comprimento vem do **eixo** (`trechos`), nunca da malha.
- Peça que não tem preço **não** entra no total — aparece `SEM PREÇO`.
- Compor não soma duas vezes: a luva do registro conta **uma** vez, junto
  com o registro.
- O JSON é versionado (`"schema": "inge-hidraulica-schedule", "versao": 1`);
  mudou o formato, sobe a versão e o HTML aprende a ler as duas.